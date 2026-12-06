"""Ortak yardimcilar. KURU=1 ise dis servis cagirmadan (sahte verilerle) test modunda calisir.
Bu dosya sadece standart kutuphane kullanir (kapi kontrolu de buna dayanir)."""
import os, json, subprocess, pathlib, datetime
from zoneinfo import ZoneInfo

KURU = os.environ.get("KURU") == "1"
OUT = pathlib.Path(os.environ.get("CIKTI", "cikti")); OUT.mkdir(parents=True, exist_ok=True)
HAFIZA = pathlib.Path(os.environ.get("HAFIZA_DOSYA", "zombi_hafiza.json"))
TR = ZoneInfo("Europe/Istanbul")


def log(*a):
    print(*a, flush=True)


def oku(p, v):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return v


def yaz(p, v):
    pathlib.Path(p).write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")


def calistir(cmd, cwd=None):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} hata: {p.stderr[-600:]}")
    return p.stdout


def sure(path):
    return float(calistir(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).strip())


CFG = {"kanal_adi": "Nefesini Tut", "gizlilik": "public", "bolum_sayisi": 8, "sahne_per_bolum": 9, "kesim_saniye": 4.5, "ses_hizi": 0.95,
       "yayin_saati": 20, "son_saat": 22, "planla_pay_dk": 20, "uretim_tahmin_dk": 80, "fon_ses": 0.10,
       **oku("zombi_config.json", {})}

STIL = CFG.get("stil") or ("2D cartoon illustration, minimalist stick-figure characters with round white heads, "
                           "all characters male, hand-painted backgrounds, cinematic lighting, no text")


def tr_buyuk(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def kanal_imza():
    return f"🔔 {CFG['kanal_adi']} kanalına abone ol, her akşam {CFG['yayin_saati']}:00'de yeni bir hayatta kalma videosu!"


# ---------- Yayin saati mantigi (Turkiye saati) ----------
def simdi():
    return datetime.datetime.now(TR)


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
