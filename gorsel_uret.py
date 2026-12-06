"""Gorsel uretim: Cloudflare FLUX -> (HuggingFace) -> Pollinations. Kotasi biten saglayici atlanir, uretim kesintisiz surer.
Her videonun kahramani senaryo.json icindeki 'karakterler' listesinden gelir (her gun farkli)."""
import base64, io, shutil, time, urllib.parse, requests
from PIL import Image, ImageDraw
from ortak import *

CF_ID, CF_TOKEN, HF = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", ""), os.environ.get("HF_TOKEN", "")


def cf(p):
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{CF_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                      headers={"Authorization": f"Bearer {CF_TOKEN}"}, json={"prompt": p, "steps": 4}, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:150]}")
    if r.headers.get("content-type", "").startswith("image/"):
        return r.content
    return base64.b64decode(r.json()["result"]["image"])


def hf(p):
    r = requests.post("https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                      headers={"Authorization": f"Bearer {HF}"}, json={"inputs": p}, timeout=180)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:150]}")
    return r.content


def pol(p):
    r = requests.get("https://image.pollinations.ai/prompt/" + urllib.parse.quote(p),
                     params={"width": 1280, "height": 720, "model": "flux", "nologo": "true"}, timeout=180)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        raise RuntimeError(f"HTTP {r.status_code}")
    return r.content


SAG = [("Cloudflare", cf, bool(CF_ID and CF_TOKEN)), ("HuggingFace", hf, bool(HF)), ("Pollinations", pol, True)]
kapali = set()


def gorsel_bytes(prompt):
    prompt = prompt[:1800]
    for ad, fn, var in SAG:
        if not var or ad in kapali:
            continue
        for d in range(2):
            try:
                return fn(prompt), ad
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
    im = Image.new("RGB", (1024, 1024), ((i * 47) % 200 + 30, (i * 91) % 200 + 30, (i * 23) % 200 + 30))
    ImageDraw.Draw(im).rectangle((300, 300, 700, 700), outline="white", width=12)
    im.save(yol, quality=90)


def prompt_yap(sh, kar):
    adlar = sh.get("karakterler") or []
    g = "; ".join(f"{k['ad']}: {k['gorunum']}" for k in kar if k["ad"] in adlar) or "; ".join(f"{k['ad']}: {k['gorunum']}" for k in kar[:1])
    return f"{STIL}. Characters: {g}. Scene: {sh['gorsel']}. Remember: only male characters, no women."


def uret():
    s = oku(OUT / "senaryo.json", None)
    kar = s.get("karakterler", [])  # bu videonun kahramani + yan karakterleri (her videoda farkli)
    d = OUT / "gorseller"; d.mkdir(exist_ok=True)
    GRUP = max(1, int(CFG.get("gorsel_grup", 2)))  # kac sahnede bir yeni gorsel uretilsin
    n = len(s["sahneler"]); hedef = -(-n // GRUP)
    onceki, yedek, uretilen = None, 0, 0
    for i, sh in enumerate(s["sahneler"], 1):
        yol = d / f"g_{i:03d}.jpg"
        if not yol.exists():
            if (i - 1) % GRUP != 0 and onceki is not None:
                shutil.copy(onceki, yol)  # grup ici sahne: ayni gorsel kullanilir (kota harcamaz)
            else:
                try:
                    if KURU:
                        kuru_gorsel(i, yol)
                    else:
                        b, ad = gorsel_bytes(prompt_yap(sh, kar)); jpg_kaydet(b, yol)
                    uretilen += 1
                except Exception as e:
                    if onceki is None:
                        raise SystemExit(f"Ilk gorsel uretilemedi: {e}")
                    shutil.copy(onceki, yol); yedek += 1
                    log(f"   sahne {i}: gorsel uretilemedi, onceki gorsel tekrar kullanildi")
        onceki = yol
        if i % 10 == 0:
            log(f"[gorsel] {i}/{n}")
    if yedek > hedef * 0.3:
        raise SystemExit(f"{hedef} gorselden {yedek} tanesi uretilemedi (cok fazla). Kotalari/anahtarlari kontrol et.")
    log(f"[gorsel] tamam: {uretilen}/{hedef} yeni gorsel, basarisiz: {yedek} (her {GRUP} sahnede bir gorsel)")
