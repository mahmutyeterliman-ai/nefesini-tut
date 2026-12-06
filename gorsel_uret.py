"""Gorsel uretim (CEKIM BAZLI): Cloudflare FLUX -> (HuggingFace) -> Pollinations. Kotasi biten saglayici atlanir.
Her CEKIM (= seslendirmedeki bir cumle ya da birlestirilmis kisa cumleler) icin storyboard'daki eylem/kamera/mekana gore AYRI gorsel uretilir.
Karakter devamliligi: kahramanin gorunum tarifi her istemde AYNEN tekrarlanir + videoya ozgu sabit 'seed' kullanilir.
Ayni/benzer gorsel tekrar uretilirse (dhash) farkli tohumla yeniden denenir."""
import base64, io, random, shutil, time, urllib.parse, requests
from PIL import Image, ImageDraw
from ortak import *
import storyboard

CF_ID, CF_TOKEN, HF = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", ""), os.environ.get("HF_TOKEN", "")
_seed_ok = {"Cloudflare": True, "HuggingFace": True}  # saglayici 'seed' parametresini reddederse seedsiz devam edilir


def cf(p, seed=None):
    govde = {"prompt": p, "steps": 4}
    if seed is not None and _seed_ok["Cloudflare"]:
        govde["seed"] = seed
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{CF_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                      headers={"Authorization": f"Bearer {CF_TOKEN}"}, json=govde, timeout=120)
    if r.status_code in (400, 422) and "seed" in govde:
        _seed_ok["Cloudflare"] = False; log("   [Cloudflare] seed desteklenmiyor, seedsiz devam"); return cf(p, None)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:150]}")
    if r.headers.get("content-type", "").startswith("image/"):
        return r.content
    return base64.b64decode(r.json()["result"]["image"])


def hf(p, seed=None):
    govde = {"inputs": p}
    if seed is not None and _seed_ok["HuggingFace"]:
        govde["parameters"] = {"seed": seed}
    r = requests.post("https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                      headers={"Authorization": f"Bearer {HF}"}, json=govde, timeout=180)
    if r.status_code in (400, 422) and "parameters" in govde:
        _seed_ok["HuggingFace"] = False; log("   [HuggingFace] seed desteklenmiyor, seedsiz devam"); return hf(p, None)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:150]}")
    return r.content


def pol(p, seed=None):
    prm = {"width": 1280, "height": 720, "model": "flux", "nologo": "true"}
    if seed is not None:
        prm["seed"] = seed
    r = requests.get("https://image.pollinations.ai/prompt/" + urllib.parse.quote(p), params=prm, timeout=180)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        raise RuntimeError(f"HTTP {r.status_code}")
    return r.content


SAG = [("Cloudflare", cf, bool(CF_ID and CF_TOKEN)), ("HuggingFace", hf, bool(HF)), ("Pollinations", pol, True)]
kapali = set()


def gorsel_bytes(prompt, seed=None):
    prompt = prompt[:1800]
    for ad, fn, var in SAG:
        if not var or ad in kapali:
            continue
        for d in range(2):
            try:
                return fn(prompt, seed), ad
            except Exception as e:
                m = str(e).lower()
                log(f"   [{ad}] hata: {str(e)[:120]}")
                if any(x in m for x in ("429", "402", "403", "401", "limit", "quota", "neuron", "allocation")):
                    kapali.add(ad); log(f"   -> {ad} bu calismada kapatildi, siradaki saglayiciya gecildi"); break
                time.sleep(3)
        else:
            continue
    raise RuntimeError("Hicbir gorsel saglayicisi calismadi")


def jpg_kaydet(b, yol):
    im = Image.open(io.BytesIO(b)); im.load()
    im.convert("RGB").save(yol, quality=92)


def kuru_gorsel(i, yol):
    r = random.Random(i)
    im = Image.new("RGB", (1024, 1024), (r.randrange(30, 230), r.randrange(30, 230), r.randrange(30, 230)))
    d = ImageDraw.Draw(im)
    for _ in range(14):
        x, y = r.randrange(0, 900), r.randrange(0, 900)
        d.rectangle((x, y, x + r.randrange(40, 300), y + r.randrange(40, 300)), fill=(r.randrange(256), r.randrange(256), r.randrange(256)))
    d.text((40, 40), f"kuru {i}", fill="white")
    im.save(yol, quality=90)


# ---------------- istem (prompt) ----------------
# NOT: FLUX-schnell istemin yalnizca ilk ~256 token'ini okur. Eskiden uzun STIL basta, sahne tarifi en sondaydi -> sahne KESILIYORDU.
# Simdi sirasi: kamera -> EYLEM -> mekan -> karakterler -> kisa stil. Uzun 'stil' sadece kapakta kullanilir.
STIL_KISA = CFG.get("stil_kisa") or ("2D cartoon, hand-painted painterly background, soft cinematic light, thick dark outlines. "
                                     "Minimalist stick-figure humans: round plain white head, black dot eyes, expressive eyebrows, thin black limbs. All male.")
ZOMBI_TARIF = "Zombies (same stick-figure style): grey-green skin, wide ringed eyes, drooping open mouths, tattered shirts, arms stretched forward."


def tohum(s):
    """Videoya ozgu sabit tohum: tum cekimlerde ayni -> karakterin gorunumu/renk paleti tutarli kalir."""
    return sum(ord(ch) * (i + 1) for i, ch in enumerate((s.get("baslik") or "x")[:40])) % 2000000000


def cekim_prompt(c, kar, s, ek=""):
    kam = storyboard.KAMERA.get(c.get("kamera")) or storyboard.KAMERA["orta"]
    hero = (s.get("kahraman") or {}).get("ad")
    adlar = c.get("karakterler") or [hero]
    kt = []
    for k in kar:
        if k["ad"] in adlar and not (c.get("kamera") == "pov" and k["ad"] == hero):
            kt.append(f"{'Hero' if k['ad'] == hero else 'Side character'} (same design in every shot): {k['gorunum']}.")
    parca = [f"{kam}.", f"{(c.get('eylem') or '').strip().rstrip('.')}.",
             f"Setting: {c['mekan']}." if c.get("mekan") else "",
             f"{c['esya']}." if c.get("esya") else "",
             f"IMPORTANT: {ek}." if ek else "",
             " ".join(kt), ZOMBI_TARIF if c.get("zombi") else "", STIL_KISA,
             "Subject centered in the frame, no text, no watermark."]
    return " ".join(p for p in parca if p)


# ---------------- benzerlik (ayni gorselin tekrarini yakalar) ----------------
def dhash(im, n=12):
    g = im.convert("L").resize((n + 1, n), Image.LANCZOS)
    px, h = list(g.getdata()), 0
    for r in range(n):
        for k in range(n):
            h = (h << 1) | (px[r * (n + 1) + k] > px[r * (n + 1) + k + 1])
    return h


def uzaklik(a, b):
    return bin(a ^ b).count("1")


def dosya_hash(yol):
    with Image.open(yol) as im:
        return dhash(im)


def benzer_var(h, hashler, haric=None):
    """h'ye cok benzeyen baska bir cekim var mi? (esik zombi_config.json'da 'kopya_esik', varsayilan 12/144 bit)"""
    esik = int(CFG.get("kopya_esik", 12))
    return next((no for no, x in hashler.items() if no != haric and uzaklik(h, x) <= esik), None)


def _uret_bir(c, kar, s, yol, hashler, deneme=0, ek=""):
    """Tek cekimin gorselini uretip kaydeder; kopya cikarsa farkli tohum/kompozisyonla (en fazla 3 kez) tekrar dener. Donus: hash"""
    h = None
    for t in range(3):
        if KURU:
            kuru_gorsel(c["no"] + 100 * deneme, yol); return dosya_hash(yol)
        e = ek if t == 0 else (ek + "; " if ek else "") + "completely different composition, camera distance and pose than the neighbouring shots"
        b, ad = gorsel_bytes(cekim_prompt(c, kar, s, e), tohum(s) + 7919 * (deneme * 3 + t) + (c["no"] * 31 if (deneme or t) else 0))
        jpg_kaydet(b, yol)
        h = dosya_hash(yol)
        k = benzer_var(h, hashler, haric=c["no"])
        if k is None:
            return h
        log(f"   cekim {c['no']}: cekim {k} ile cok benzer, yeniden uretiliyor ({t + 1}/3)")
    return h


def yeniden_uret(c, deneme, ek=""):
    """Kalite kontrol icin: tek cekimin gorselini farkli tohumla / duzeltme notuyla yeniden uretir. True/False"""
    s = oku(OUT / "senaryo.json", None); kar = s.get("karakterler", [])
    yol = OUT / "gorseller" / c["gorsel"]
    hashler = {x["no"]: x["hash"] for x in (storyboard.cizelge_oku() or []) if x.get("hash") is not None and x["no"] != c["no"]}
    try:
        c["hash"] = _uret_bir(c, kar, s, yol, hashler, deneme=deneme, ek=ek)
        c["yedek"] = False
        return True
    except Exception as e:
        log(f"   cekim {c['no']}: yeniden uretilemedi: {str(e)[:120]}")
        return False


def sahne_gorselleri_yaz(cz):
    """Eski modullerle uyum: g_<sahne>.jpg = o sahnenin ilk cekimi (kapak yedegi vb. icin)."""
    d = OUT / "gorseller"
    for i in sorted({c["sahne"] for c in cz}):
        ilk = next(c for c in cz if c["sahne"] == i)
        shutil.copy(d / ilk["gorsel"], d / f"g_{i:03d}.jpg")


def uret():
    s = oku(OUT / "senaryo.json", None)
    kar = s.get("karakterler", [])  # bu videonun kahramani + yan karakterleri
    cz = storyboard.cizelge_yap()   # cumle sureleri + storyboard -> kesin cekim listesi (her cekim: bas, sure, eylem, kamera...)
    d = OUT / "gorseller"; d.mkdir(exist_ok=True)
    n = len(cz); hashler = {}
    onceki, yedek, uretilen = None, 0, 0
    for c in cz:
        yol = d / c["gorsel"]
        if yol.exists():  # yarim kalan calismadan devam
            c["hash"] = dosya_hash(yol); hashler[c["no"]] = c["hash"]; onceki = yol; continue
        try:
            c["hash"] = _uret_bir(c, kar, s, yol, hashler); hashler[c["no"]] = c["hash"]; uretilen += 1
        except Exception as e:
            if onceki is None:
                raise SystemExit(f"Ilk gorsel uretilemedi: {e}")
            shutil.copy(onceki, yol); c["yedek"] = True; yedek += 1
            log(f"   cekim {c['no']}: gorsel uretilemedi, onceki gorsel gecici kullanildi (kalite kontrol yeniden deneyecek)")
        onceki = yol
        if c["no"] % 10 == 0:
            log(f"[gorsel] {c['no']}/{n}")
    if yedek > n * 0.3:
        raise SystemExit(f"{n} gorselden {yedek} tanesi uretilemedi (cok fazla). Kotalari/anahtarlari kontrol et.")
    storyboard.cizelge_yaz(cz)
    sahne_gorselleri_yaz(cz)
    log(f"[gorsel] tamam: {uretilen}/{n} yeni gorsel (her cumle/olay icin ayri), gecici yedek: {yedek}")
