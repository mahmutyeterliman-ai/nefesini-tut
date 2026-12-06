"""Kapak (thumbnail): kapak promptundan gorsel + buyuk yazi. Olmazsa ilk sahne gorselini kullanir."""
import io
from PIL import Image, ImageDraw, ImageFont
from ortak import *
import gorsel_uret

FONTLAR = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"]


def font(boyut):
    for f in FONTLAR:
        if os.path.exists(f):
            return ImageFont.truetype(f, boyut)
    return ImageFont.load_default()


def uret():
    s = oku(OUT / "senaryo.json", None)
    kar = (s.get("karakterler") or [])[:2]  # bu videonun kahramani (+ yan karakter)
    im = None
    try:
        if KURU:
            raise RuntimeError("kuru")
        g = "; ".join(f"{k['ad']}: {k['gorunum']}" for k in kar)
        b, ad = gorsel_uret.gorsel_bytes(f"{STIL}. Characters: {g}. Extreme close-up of the main male character on the RIGHT side with a terrified expression and sweat drops, male zombies and the location's iconic danger behind him, empty dark space on the upper left for text, vibrant high contrast, no women. {s.get('kapak_prompt','')}")
        im = Image.open(io.BytesIO(b)).convert("RGB"); log("[kapak] gorsel:", ad)
    except Exception as e:
        log("[kapak] ozel gorsel uretilemedi, ilk sahne kullaniliyor:", str(e)[:80])
        im = Image.open(OUT / "gorseller" / "g_001.jpg").convert("RGB")
    w, h = im.size
    sc = max(1280 / w, 720 / h); im = im.resize((int(w * sc) + 1, int(h * sc) + 1))
    w, h = im.size; im = im.crop(((w - 1280) // 2, (h - 720) // 2, (w - 1280) // 2 + 1280, (h - 720) // 2 + 720))
    d = ImageDraw.Draw(im)
    kelimeler = tr_buyuk(s.get("kapak_metni") or "30 GÜN").split()  # Turkce buyuk harf
    satirlar = [x for x in ([" ".join(kelimeler[:2]), " ".join(kelimeler[2:])] if len(kelimeler) > 2 else [" ".join(kelimeler)]) if x]
    fs = 120 if max(len(x) for x in satirlar) <= 9 else 96
    en = max(d.textlength(x, font=font(fs)) for x in satirlar)
    kutu = (40, 40, int(40 + en + 70), int(40 + (fs + 30) * len(satirlar) + 40))
    ov = Image.new("RGBA", (1280, 720), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.rounded_rectangle(kutu, radius=22, fill=(15, 12, 8, 215), outline=(255, 190, 0, 255), width=6)
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB"); d = ImageDraw.Draw(im)
    y = 40 + 30
    for t in satirlar:
        d.text((75, y), t, font=font(fs), fill=(255, 205, 0), stroke_width=4, stroke_fill=(0, 0, 0)); y += fs + 30
    for q in (88, 80, 70, 60):
        im.save(OUT / "kapak.jpg", quality=q)
        if (OUT / "kapak.jpg").stat().st_size < 1900000:
            break
    log("[kapak] hazir")
