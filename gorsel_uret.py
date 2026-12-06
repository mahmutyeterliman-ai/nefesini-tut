"""Gorsel uretim (CEKIM BAZLI): Cloudflare FLUX -> HuggingFace -> Pollinations. Kotasi biten saglayici atlanir.
Her CEKIM (= seslendirmedeki bir cumle ya da birlestirilmis kisa cumleler) icin storyboard'daki eylem/kamera/mekana gore AYRI gorsel uretilir.
Karakter devamliligi: kahramanin gorunum tarifi her istemde AYNEN tekrarlanir + videoya ozgu sabit 'seed' kullanilir.
Ayni/benzer gorsel tekrar uretilirse (dhash) farkli tohumla yeniden denenir.
NSFW hatasinda istem yumusatilip yeniden denenir; saglayici sadece gercek kota/yetki hatalarinda (401/402/403/429) kapatilir."""
import base64, io, random, re, shutil, time, urllib.parse, requests
from PIL import Image, ImageDraw
from ortak import *
import storyboard

CF_ID, CF_TOKEN, HF = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", ""), os.environ.get("HF_TOKEN", "")
_seed_ok = {"Cloudflare": True, "HuggingFace": True}  # saglayici 'seed' parametresini reddederse seedsiz devam edilir


class SagHata(Exception):
    """kod: HTTP durum kodu (int), 'nsfw' ya da 0 (bilinmeyen)"""
    def __init__(self, kod, mesaj):
        super().__init__(mesaj)
        self.kod = kod


def cf(p, seed=None):
    govde = {"prompt": p, "steps": 4}
    if seed is not None and _seed_ok["Cloudflare"]:
        govde["seed"] = seed
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{CF_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                      headers={"Authorization": f"Bearer {CF_TOKEN}"}, json=govde, timeout=120)
    if r.status_code != 200 and "nsfw" in r.text.lower():
        raise SagHata("nsfw", f"HTTP {r.status_code}: NSFW")
    if r.status_code in (400, 422) and "seed" in govde and "seed" in r.text.lower():
        _seed_ok["Cloudflare"] = False; log("   [Cloudflare] seed desteklenmiyor, seedsiz devam"); return cf(p, None)
    if r.status_code != 200:
        raise SagHata(r.status_code, f"HTTP {r.status_code}: {r.text[:150]}")
    if r.headers.get("content-type", "").startswith("image/"):
        return r.content
    return base64.b64decode(r.json()["result"]["image"])


def hf(p, seed=None):
    from huggingface_hub import InferenceClient
    kw = {"model": "black-forest-labs/FLUX.1-schnell"}
    if seed is not None and _seed_ok["HuggingFace"]:
        kw["seed"] = seed
    try:
        im = InferenceClient(provider="auto", api_key=HF, timeout=180).text_to_image(p, **kw)
    except Exception as e:
        m = str(e).lower()
        if "seed" in kw and "seed" in m and "nsfw" not in m:
            _seed_ok["HuggingFace"] = False; log("   [HuggingFace] seed desteklenmiyor, seedsiz devam"); return hf(p, None)
        if "nsfw" in m:
            raise SagHata("nsfw", "NSFW")
        kod = getattr(getattr(e, "response", None), "status_code", None) or 0
        raise SagHata(kod, f"HTTP {kod}: {str(e)[:150]}")
    buf = io.BytesIO(); im.convert("RGB").save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def pol(p, seed=None):
    prm = {"width": 1280, "height": 720, "model": "flux", "nologo": "true"}
    if seed is not None:
        prm["seed"] = seed
    r = requests.get("https://image.pollinations.ai/prompt/" + urllib.parse.quote(p), params=prm, timeout=180)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        raise SagHata(r.status_code, f"HTTP {r.status_code}")
    return r.content


SAG = [("Cloudflare", cf, bool(CF_ID and CF_TOKEN)), ("HuggingFace", hf, bool(HF)), ("Pollinations", pol, True)]
kapali = set()
KOTA_KODLARI = (401, 402, 403, 429)

# ---------------- NSFW istem yumusatma ----------------
_SOZLUK = {
    "bloody": "grimy", "blood": "dark stains", "gory": "grim", "gore": "mess", "corpses": "fallen figures",
    "corpse": "fallen figure", "dead bodies": "fallen figures", "dead body": "fallen figure", "bleeding": "hurt",
    "severed": "broken", "wounds": "scratches", "wound": "scratch", "bitten": "grabbed", "biting": "grabbing",
    "bite": "grab", "flesh": "skin", "guts": "mess", "naked": "clothed", "killing": "stopping", "kill": "stop",
    "murder": "attack", "decapitated": "knocked down", "dismembered": "knocked down", "screaming": "shouting",
    "torn": "ragged", "brutal": "tense", "violent": "tense", "slaughter": "chaos", "massacre": "chaos",
}
_SOZLUK2 = {"zombies": "pale infected strangers", "zombie": "pale infected stranger", "undead": "pale strangers",
            "drooping open mouths": "tired faces", "arms stretched forward": "walking slowly"}


def _degistir(p, sozluk):
    for k in sorted(sozluk, key=len, reverse=True):
        p = re.sub(r"\b" + re.escape(k) + r"\b", sozluk[k], p, flags=re.IGNORECASE)
    return p


def yumusat(p, seviye):
    p = _degistir(p, _SOZLUK)
    if seviye >= 2:
        p = _degistir(p, _SOZLUK2) + " Family-friendly, kid-safe cartoon scene, spooky mood only through shadows and light."
    return p


def gorsel_bytes(prompt, seed=None):
    prompt = prompt[:1800]
    for ad, fn, var in SAG:
        if not var or ad in kapali:
            continue
        p, nsfw_sayac = prompt, 0
        for d in range(4):
            try:
                return fn(p, seed), ad
            except SagHata as e:
                log(f"   [{ad}] hata: {str(e)[:120]}")
                if e.kod == "nsfw":
                    nsfw_sayac += 1
                    if nsfw_sayac > 2:
                        break  # bu cekim icin siradaki saglayici; saglayici kapatilmaz
                    p = yumusat(prompt, nsfw_sayac)
                    log(f"   [{ad}] istem yumusatildi (seviye {nsfw_sayac}), yeniden deneniyor")
                    continue
                if e.kod in KOTA_KODLARI:
                    kapali.add(ad); log(f"   -> {ad} bu calismada kapatildi, siradaki saglayiciya gecildi"); break
                time.sleep(3)
            except Exception as e:
                log(f"   [{ad}] hata: {str(e)[:120]}")
                time.sleep(3)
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
