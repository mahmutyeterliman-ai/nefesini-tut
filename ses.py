"""Seslendirme, sahne sahne. Motor: yazgi-tts-1 (acik kaynak, yerel, ucretsiz, kotasiz), ses: male-01 (anlatici).

Model karti: modelin duygusal araligi dusuk (sakin okur). Bu yuzden DUYGUYU uc yoldan ekliyoruz:
  1) Senaryo duygulu yazilir (kisa nefes nefese cumleler, '...' duraklamalari, '!' ve '?').
  2) Her sahnenin 'duygu' etiketine gore ses cumle cumle ayri uretilir ve ffmpeg ile tempo / perde / ses seviyesi /
     cumle sonu duraklamasi ayarlanir (korku = hizli ve ince, huzun = yavas ve alcak ve sessiz...).
  3) Videoda hafif bir ortam sesi (ruzgar/oda gurultusu) karisir (video_yap.py)."""
import re
from ortak import *

SES = os.environ.get("TTS_VOICE") or "male-01"
HAM_HZ = 24000

# duygu: (tempo, perde, ses_dB, duraklama_carpani)
PROZODI = {
    "sakin":      (1.00, 1.00, 0.0, 1.0),
    "korku":      (1.07, 1.06, 0.5, 0.75),
    "gerilim":    (1.03, 0.98, 0.5, 1.2),
    "huzun":      (0.87, 0.95, -2.0, 1.5),
    "umut":       (0.98, 1.02, 0.0, 1.1),
    "heyecan":    (1.09, 1.04, 1.5, 0.7),
    "saskinlik":  (1.00, 1.06, 1.0, 1.3),
    "kararlilik": (0.95, 0.97, 1.0, 1.1),
    "espri":      (1.04, 1.03, 0.5, 0.9),
}

_YAZGI = None


def yazgi_wav(metin, wav):
    """yazgi-tts-1: modeli bir kez yukler, 24 kHz float32 sesi wav'a yazar."""
    global _YAZGI
    try:
        import soundfile as sf
        from yazgi_tts import YazgiTTS, RATE
    except ImportError as e:
        raise SystemExit(f"yazgi-tts kurulu degil ({e}). Workflow'daki 'Paketleri kur' adimina bakin.")
    if _YAZGI is None:
        log("[ses] yazgi-tts-1 modeli yukleniyor (ilk seferde indirilir)...")
        _YAZGI = YazgiTTS(pronunciations=CFG.get("telaffuz") or {})
    for deneme in range(2):
        audio = _YAZGI.say(metin, voice=SES)
        if audio is not None and len(audio) >= 2400:
            sf.write(str(wav), audio, RATE)
            return
    raise SystemExit(f"yazgi-tts bos ses uretti: {metin[:60]!r}")


def sentezle(metin, wav):
    if KURU:  # test: kelime sayisiyla orantili sahte ses
        d = 0.4 + 0.12 * len(metin.split())
        calistir(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=220:duration={d:.2f}", "-ar", str(HAM_HZ), "-ac", "1", str(wav)])
    else:
        yazgi_wav(metin, wav)


def cumlelere_bol(metin):
    """Cumlelere boler; cok kisa parcalar (tek kelime) sonrakiyle birlestirilir (model kisa parcayi kotu okur)."""
    ham = [c.strip() for c in re.split(r"(?<=[.!?…])\s+", metin.strip()) if c.strip()]
    out, tampon = [], ""
    for c in ham:
        tampon = f"{tampon} {c}".strip()
        if len(tampon.split()) >= 2:
            out.append(tampon); tampon = ""
    if tampon:
        if out:
            out[-1] = f"{out[-1]} {tampon}"
        else:
            out.append(tampon)
    return out


def prozodi(duygu, cumle):
    """Duygu etiketi + cumle sonu isaretinden (tempo, perde, dB, sonraki duraklama sn) hesaplar."""
    t, p, db, dur = PROZODI.get(duygu, PROZODI["sakin"])
    t *= float(CFG["ses_hizi"])
    son = cumle.rstrip()[-1:] if cumle.strip() else "."
    bekle = 0.28
    if son == "!":
        t *= 1.04; db += 1.5; bekle = 0.30
    elif son == "?":
        p *= 1.03; bekle = 0.35
    elif son == "…" or cumle.rstrip().endswith("..."):
        t *= 0.92; bekle = 0.55
    p = min(max(p, 0.90), 1.10)
    t = min(max(t, 0.75), 1.25)
    return t, p, db, bekle * dur


def isle(ham, cikti, duygu, cumle, ekstra_pad=0.0):
    t, p, db, bekle = prozodi(duygu, cumle)
    # asetrate: perdeyi p kadar yukseltir (sure 1/p kisalir), atempo=t/p ile sure net olarak 1/t olur.
    af = (f"asetrate={HAM_HZ * p:.0f},aresample=44100,atempo={t / p:.4f},volume={db:.1f}dB,"
          f"apad=pad_dur={bekle + ekstra_pad:.2f}")
    calistir(["ffmpeg", "-y", "-i", str(ham), "-af", af, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(cikti)])


def sahne_ses(sh, tmp, i):
    """Bir sahneyi cumle cumle uretip duyguyla isler, tek wav'a birlestirir.
    Donus: (sahne wav, [(cumle, sure_sn), ...]) -- cumle sureleri gorsel-ses senkronu icin kullanilir."""
    duygu = sh.get("duygu", "sakin")
    cumleler = cumlelere_bol(sh["anlatim"])
    parcalar = []
    for j, c in enumerate(cumleler):
        ham, son = tmp / f"s{i:03d}_{j}_ham.wav", tmp / f"s{i:03d}_{j}.wav"
        sentezle(c, ham)
        isle(ham, son, duygu, c, ekstra_pad=0.2 if j == len(cumleler) - 1 else 0.0)
        parcalar.append(son)
    cumle_sureleri = [(c, sure(p)) for c, p in zip(cumleler, parcalar)]
    hedef = tmp / f"s{i:03d}.wav"
    if len(parcalar) == 1:
        parcalar[0].replace(hedef)
    else:
        liste = tmp / f"l{i:03d}.txt"
        liste.write_text("".join(f"file '{p.resolve()}'\n" for p in parcalar), encoding="utf-8")
        calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy", str(hedef)])
    return hedef, cumle_sureleri


def uret():
    s = oku(OUT / "senaryo.json", None)
    sahneler = s["sahneler"]
    tmp = OUT / "ses_tmp"; tmp.mkdir(exist_ok=True)
    log(f"[ses] motor: yazgi-tts-1 (yerel, ucretsiz, kotasiz) | ses: {SES} | duygu: cumle bazli prozodi")
    parcalar, sureler, cumle_s = [], [], []
    for i, sh in enumerate(sahneler, 1):
        wav, cs = sahne_ses(sh, tmp, i)
        parcalar.append(wav); sureler.append(sure(wav))
        cumle_s += [{"sahne": i, "metin": m, "sure": round(d, 3)} for m, d in cs]
        if i % 10 == 0:
            log(f"[ses] {i}/{len(sahneler)}")
    liste = tmp / "liste.txt"
    liste.write_text("".join(f"file '{p.resolve()}'\n" for p in parcalar), encoding="utf-8")
    calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy", str(OUT / "ses.wav")])
    yaz(OUT / "sureler.json", sureler)
    yaz(OUT / "cumle_sureler.json", cumle_s)  # her cumlenin kesin suresi: storyboard.cizelge_yap() bununla gorsel zamanlar
    log(f"[ses] toplam {sum(sureler)/60:.1f} dk")
