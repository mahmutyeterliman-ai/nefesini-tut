"""Ortak yardimcilar. KURU=1 ise dis servis cagirmadan (sahte verilerle) test modunda calisir.
Bu dosya sadece standart kutuphane kullanir (kapi kontrolu de buna dayanir).

Icerik:
  dosya/komut      : log, oku, yaz (atomik), calistir, sure, medya_bilgi
  ayarlar          : CFG (zombi_config.json uzerine varsayilanlar), KARAKTER (karakter.json), STIL, GORSEL_MAX
  yayin saati      : simdi, yayin_karari
  dayaniklilik     : yeniden_dene, hata_kaydet (cikti/hatalar.jsonl), gh_not, ozet_ekle
  zaman takibi     : asama() (her adimin suresi), kalan_dk(), gecen_dk()
  bolum durumu     : durum_oku, durum_yaz (cikti/durum.json)
"""
import os, json, subprocess, pathlib, datetime, time, hashlib
from contextlib import contextmanager
from zoneinfo import ZoneInfo

KURU = os.environ.get("KURU") == "1"
OUT = pathlib.Path(os.environ.get("CIKTI", "cikti")); OUT.mkdir(parents=True, exist_ok=True)
HAFIZA = pathlib.Path(os.environ.get("HAFIZA_DOSYA", "zombi_hafiza.json"))
TR = ZoneInfo("Europe/Istanbul")
GORSEL_MAX = 70  # KESIN ust sinir: uzun videoda en fazla 70 farkli gorsel (ayardan asilamaz)


def log(*a):
    print(*a, flush=True)


def oku(p, v):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return v


def yaz(p, v):
    """Atomik yazim: yarim kalan calisma dosyayi bozmaz."""
    p = pathlib.Path(p)
    gecici = p.with_name(p.name + ".tmp")
    gecici.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
    gecici.replace(p)


def calistir(cmd, cwd=None, zaman_asimi=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=zaman_asimi)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{cmd[0]} zaman asimi ({zaman_asimi} sn)")
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} hata: {p.stderr[-600:]}")
    return p.stdout


def sure(path):
    return float(calistir(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).strip())


def medya_bilgi(path):
    """Video/ses dosyasinin sure, akis ve cozunurluk bilgisi (ffprobe)."""
    j = json.loads(calistir(["ffprobe", "-v", "error", "-show_entries",
                             "format=duration:stream=codec_type,codec_name,width,height", "-of", "json", str(path)]))
    akislar = j.get("streams") or []
    v = next((s for s in akislar if s.get("codec_type") == "video"), None)
    a = next((s for s in akislar if s.get("codec_type") == "audio"), None)
    return {"sure": float((j.get("format") or {}).get("duration") or 0), "video": bool(v), "ses": bool(a),
            "w": int((v or {}).get("width") or 0), "h": int((v or {}).get("height") or 0),
            "vcodec": (v or {}).get("codec_name"), "acodec": (a or {}).get("codec_name")}


def kisa_hash(s, n=10):
    return hashlib.sha1(str(s).encode("utf-8")).hexdigest()[:n]


# ---------- Ayarlar ----------
VARSAYILAN = {
    "kanal_adi": "Nefesini Tut", "gizlilik": "public", "kategori": "24",
    # hikaye yapisi: bolum_sayisi = perde sayisi, sahne_per_bolum = perde basina sahne -> toplam sahne
    "toplam_gun": 30, "bolum_sayisi": 10, "sahne_per_bolum": 6, "anlatim_kisi": "birinci",
    "sahne_kelime": 30, "kelime_per_sn": 2.1,
    # video suresi (saniye): hedef 900, kabul penceresi min_sn..max_sn
    "hedef_sn": 900, "min_sn": 870, "max_sn": 990, "sure_tur_max": 4,
    # gorsel
    "gorsel_butce": 66, "bol_esik_sn": 24, "min_cekim_sn": 4.0, "kesim_saniye": 5.0,
    # ses
    "ses_hizi": 0.95, "fon_ses": 0.10, "ses_efekt": True,
    # yayin
    "yayin_saati": 20, "son_saat": 22, "planla_pay_dk": 20, "uretim_tahmin_dk": 110, "aralik_gun": 1,
    # is suresi (GitHub Actions timeout-minutes ile ayni olmali)
    "is_zaman_asimi_dk": 240, "guvenli_pay_dk": 25,
}
CFG = {**VARSAYILAN, **oku("zombi_config.json", {})}
CFG["gorsel_butce"] = max(10, min(int(CFG["gorsel_butce"]), GORSEL_MAX))  # 70'i asamaz
KARAKTER = oku("karakter.json", {})

STIL = CFG.get("stil") or KARAKTER.get("stil") or (
    "2D cartoon illustration, minimalist characters, hand-painted backgrounds, cinematic lighting, no text")


def tr_buyuk(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def kanal_imza():
    if int(CFG.get("aralik_gun", 1)) == 1:
        return f"🔔 {CFG['kanal_adi']} kanalına abone ol, her akşam {CFG['yayin_saati']}:00'de yeni bir hayatta kalma videosu!"
    return f"🔔 {CFG['kanal_adi']} kanalına abone ol, yeni hayatta kalma videolarını kaçırma!"


# ---------- Yayin saati mantigi (Turkiye saati) ----------
def simdi():
    return datetime.datetime.now(TR)


def bugun_str():
    return simdi().date().isoformat()


def _bugun_saat(saat):
    n = simdi()
    return n.replace(hour=int(saat), minute=0, second=0, microsecond=0)


def yayin_karari(ek_dk=0):
    """Donus: (mod, publishAt)
    planla: yayin saatinden once hazir -> ozel yukle, YouTube tam 20:00'de yayinlasin (publishAt, UTC ISO)
    hemen : 20:00-22:00 arasi -> hemen herkese acik yukle
    atla  : 22:00'yi gectiyse bugun yayinlanmaz, saat atlanir
    ek_dk: bundan sonra tahmini kalan uretim suresi (dk)"""
    n = simdi() + datetime.timedelta(minutes=ek_dk)
    slot, son = _bugun_saat(CFG["yayin_saati"]), _bugun_saat(CFG["son_saat"])
    if n < slot - datetime.timedelta(minutes=int(CFG["planla_pay_dk"])):
        return "planla", slot.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    if n <= son:
        return "hemen", None
    return "atla", None


# ---------- Dayaniklilik: hata kaydi, yeniden deneme, GitHub bildirimleri ----------
def hata_kaydet(yer, hata, **ek):
    """Hatayi cikti/hatalar.jsonl dosyasina ekler (artifact ile birlikte saklanir). Kendisi asla hata vermez."""
    try:
        satir = {"zaman": simdi().isoformat(timespec="seconds"), "yer": yer, "hata": str(hata)[:500], **ek}
        with open(OUT / "hatalar.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(satir, ensure_ascii=False) + "\n")
    except Exception:
        pass


def yeniden_dene(fn, deneme=3, bekle=(5, 15, 40), ad="islem", vazgec=None):
    """fn() (parametresiz) basarisiz olursa bekleyip tekrar dener; her hata kaydedilir.
    vazgec(hata) True donerse (kalici hata: yanlis anahtar vb.) tekrar denenmez."""
    son = None
    for i in range(1, deneme + 1):
        try:
            return fn()
        except Exception as e:
            son = e
            hata_kaydet(ad, e, deneme=i)
            if i == deneme or (vazgec and vazgec(e)):
                break
            b = bekle[min(i - 1, len(bekle) - 1)]
            log(f"[tekrar] {ad}: {str(e)[:150]} -> {b} sn sonra {i + 1}/{deneme}. deneme")
            time.sleep(b)
    raise son


def gh_not(seviye, mesaj):
    """GitHub Actions'ta sari/kirmizi bildirim satiri yazar (seviye: notice | warning | error)."""
    mesaj = str(mesaj).replace("\n", " ")[:400]
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::{seviye}::{mesaj}", flush=True)
    else:
        print(f"[{seviye.upper()}] {mesaj}", flush=True)


def ozet_ekle(metin):
    """Actions calisma ozetine (Summary sekmesi) satir ekler."""
    yol = os.environ.get("GITHUB_STEP_SUMMARY")
    if yol:
        try:
            with open(yol, "a", encoding="utf-8") as f:
                f.write(metin + "\n")
        except Exception:
            pass


# ---------- Zaman takibi: asama sureleri ve kalan is suresi ----------
_BASLA = float(os.environ.get("IS_BASLANGIC") or time.time())  # workflow IS_BASLANGIC (epoch) verirse job basindan sayar
_ASAMALAR = []


def gecen_dk():
    return (time.time() - _BASLA) / 60


def kalan_dk():
    """Job zaman asimina kalan guvenli dakika (guvenli_pay_dk dusulmus)."""
    return float(CFG["is_zaman_asimi_dk"]) - float(CFG["guvenli_pay_dk"]) - gecen_dk()


def _asama_yaz(ad, t0, sonuc, ayrinti=""):
    _ASAMALAR.append({"asama": ad, "sure_dk": round((time.time() - t0) / 60, 2), "sonuc": sonuc, "ayrinti": ayrinti[:200],
                      "toplam_gecen_dk": round(gecen_dk(), 2)})
    yaz(OUT / "asama_sureleri.json", _ASAMALAR)


@contextmanager
def asama(ad):
    """with asama('ses'): ...  -> adimin suresini ve sonucunu cikti/asama_sureleri.json'a yazar."""
    t0 = time.time()
    log("=" * 50)
    log(f"{ad}  (gecen {gecen_dk():.1f} dk, kalan {kalan_dk():.0f} dk)")
    log("=" * 50)
    try:
        yield
    except BaseException as e:
        _asama_yaz(ad, t0, "hata", repr(e))
        raise
    else:
        _asama_yaz(ad, t0, "tamam")


# ---------- Bolum durumu (hangi adimlar bitti) ----------
def durum_oku():
    return oku(OUT / "durum.json", {})


def durum_yaz(**kw):
    d = durum_oku()
    d.update(kw)
    yaz(OUT / "durum.json", d)
    return d
