
"""Ortak yardımcılar: yapılandırma, dosya işlemleri, video ve hayatta kalma hesapları."""

import os
import json
import subprocess
import pathlib
import datetime
from zoneinfo import ZoneInfo

# --------------------------------------------------
# TEMEL AYARLAR
# --------------------------------------------------

KURU = os.environ.get("KURU") == "1"

OUT = pathlib.Path(os.environ.get("CIKTI", "cikti"))
OUT.mkdir(parents=True, exist_ok=True)

HAFIZA = pathlib.Path(
    os.environ.get("HAFIZA_DOSYA", "zombi_hafiza.json")
)

TR = ZoneInfo("Europe/Istanbul")

VARSAYILAN_CFG = {
    "kanal_adi": "Nefesini Tut",
    "gizlilik": "public",
    "kategori": "24",
    "bolum_sayisi": 8,
    "sahne_per_bolum": 9,
    "hedef_video_suresi_sn": 900,
    "minimum_video_suresi_sn": 870,
    "maksimum_video_suresi_sn": 930,
    "gorsel_butce": 70,
    "min_cekim_sn": 2.0,
    "kesim_saniye": 4.5,
    "ses_hizi": 0.95,
    "fon_ses": 0.10,
    "yayin_saati": 20,
    "son_saat": 22,
    "planla_pay_dk": 20,
    "uretim_tahmin_dk": 180,
    "shorts_min_sure_sn": 15,
    "shorts_max_sure_sn": 20,
    "hayatta_kalma": {
        "aktif": True,
        "baslangic_su_litre": 20,
        "gunluk_su_ihtiyaci_litre": 2.5
    }
}


# --------------------------------------------------
# LOG VE DOSYA İŞLEMLERİ
# --------------------------------------------------

def log(*a):
    print(*a, flush=True)


def oku(p, v=None):
    try:
        yol = pathlib.Path(p)
        if not yol.exists():
            return v
        return json.loads(yol.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"JSON okuma hatası ({p}): {e}")
        return v


def yaz(p, v):
    yol = pathlib.Path(p)
    yol.parent.mkdir(parents=True, exist_ok=True)

    gecici = yol.with_suffix(yol.suffix + ".tmp")

    gecici.write_text(
        json.dumps(v, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    gecici.replace(yol)


def calistir(cmd, cwd=None, timeout=None):
    p = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=cwd,
        timeout=timeout
    )

    if p.returncode:
        raise RuntimeError(
            f"{cmd[0]} hata verdi: {p.stderr[-1200:]}"
        )

    return p.stdout


def sure(path):
    sonuc = calistir([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        str(path)
    ])

    try:
        return float(sonuc.strip())
    except (ValueError, TypeError):
        raise RuntimeError(
            f"Video süresi okunamadı: {path}"
        )


# --------------------------------------------------
# YAPILANDIRMA
# --------------------------------------------------

def _ayar_birlestir(varsayılan, gelen):
    sonuc = dict(varsayılan)

    if isinstance(gelen, dict):
        for anahtar, deger in gelen.items():
            if (
                isinstance(deger, dict)
                and isinstance(sonuc.get(anahtar), dict)
            ):
                sonuc[anahtar] = _ayar_birlestir(
                    sonuc[anahtar],
                    deger
                )
            else:
                sonuc[anahtar] = deger

    return sonuc


CFG_DOSYA = oku("zombi_config.json", {})

CFG = _ayar_birlestir(
    VARSAYILAN_CFG,
    CFG_DOSYA
)

STIL = CFG.get("stil") or (
    "Original high quality 2D cartoon animation, "
    "cinematic hand-painted backgrounds, "
    "clean dark outlines, expressive male characters, "
    "consistent character design, dramatic lighting, "
    "detailed environments, no text, no watermark."
)


# --------------------------------------------------
# GENEL YARDIMCILAR
# --------------------------------------------------

def tr_buyuk(s):
    return (
        (s or "")
        .replace("i", "İ")
        .replace("ı", "I")
        .upper()
    )


def kanal_imza():
    return (
        f"🔔 {CFG['kanal_adi']} kanalına abone ol, "
        f"her akşam {CFG['yayin_saati']}:00'de "
        "yeni bir hayatta kalma videosu!"
    )


# --------------------------------------------------
# TARİH VE YAYIN SAATİ
# --------------------------------------------------

def simdi():
    return datetime.datetime.now(TR)


def _bugun_saat(saat):
    n = simdi()

    return n.replace(
        hour=int(saat),
        minute=0,
        second=0,
        microsecond=0
    )


def yayin_karari(ek_dk=0):
    """
    Dönüş:
    planla: YouTube özel yükleme ve zamanlanmış yayın.
    hemen: Yayını hemen herkese aç.
    atla: Bugünkü yayın saatini geç.
    """

    n = simdi() + datetime.timedelta(minutes=ek_dk)

    slot = _bugun_saat(CFG["yayin_saati"])
    son = _bugun_saat(CFG["son_saat"])

    if n < slot - datetime.timedelta(
        minutes=int(CFG["planla_pay_dk"])
    ):
        return (
            "planla",
            slot.astimezone(
                datetime.timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        )

    if n <= son:
        return "hemen", None

    return "atla", None


# --------------------------------------------------
# HAYATTA KALMA SİSTEMİ
# --------------------------------------------------

def yeni_hayatta_kalma(
    su_litre=None,
    yemek_gun=None,
    saglik=100,
    enerji=100
):
    """
    Yeni bölüm için başlangıç kaynaklarını oluşturur.
    """

    ayar = CFG.get("hayatta_kalma", {})

    if su_litre is None:
        su_litre = ayar.get(
            "baslangic_su_litre", 20
        )

    return {
        "gun": 1,
        "toplam_gun": 30,
        "su_litre": float(su_litre),
        "yemek_gun": float(
            yemek_gun if yemek_gun is not None else 30
        ),
        "saglik": float(saglik),
        "enerji": float(enerji),
        "moral": 100,
        "pil": 100,
        "yakit": 0,
        "ilac": 0,
        "barinak_guvenligi": 100
    }


def gunluk_tuketim_uygula(
    durum,
    su_tuketimi=None,
    yemek_tuketimi=1
):
    """
    Günlük su ve yemek tüketimini hesaplar.
    Negatif stok oluşmasına izin vermez.
    """

    ayar = CFG.get("hayatta_kalma", {})

    if su_tuketimi is None:
        su_tuketimi = ayar.get(
            "gunluk_su_ihtiyaci_litre", 2.5
        )

    durum["su_litre"] = max(
        0,
        round(
            float(durum.get("su_litre", 0))
            - float(su_tuketimi),
            2
        )
    )

    durum["yemek_gun"] = max(
        0,
        round(
            float(durum.get("yemek_gun", 0))
            - float(yemek_tuketimi),
            2
        )
    )

    durum["gun"] = int(
        durum.get("gun", 1)
    ) + 1

    return durum


def hayatta_kalma_paneli(durum):
    """
    Video göstergesi için okunabilir durum bilgisi üretir.
    """

    return {
        "gun": durum.get("gun", 1),
        "toplam_gun": durum.get("toplam_gun", 30),
        "su": f"{durum.get('su_litre', 0):.1f} L",
        "yemek": f"{durum.get('yemek_gun', 0):.1f} gün",
        "saglik": f"%{int(durum.get('saglik', 100))}",
        "enerji": f"%{int(durum.get('enerji', 100))}",
        "moral": f"%{int(durum.get('moral', 100))}"
    }


# --------------------------------------------------
# VİDEO SÜRESİ KONTROLÜ
# --------------------------------------------------

def hedef_video_suresi():
    return int(
        CFG.get("hedef_video_suresi_sn", 900)
    )


def video_suresi_gecerli(saniye):
    minimum = float(
        CFG.get("minimum_video_suresi_sn", 870)
    )

    maksimum = float(
        CFG.get("maksimum_video_suresi_sn", 930)
    )

    return minimum <= float(saniye) <= maksimum


def gorsel_limiti():
    return int(
        CFG.get("gorsel_butce", 70)
    )


def shorts_sure_limiti():
    return (
        int(CFG.get("shorts_min_sure_sn", 15)),
        int(CFG.get("shorts_max_sure_sn", 20))
    )


# --------------------------------------------------
# HAFIZA
# --------------------------------------------------

def hafiza_oku():
    veri = oku(HAFIZA, {})

    if not isinstance(veri, dict):
        return {}

    return veri


def hafiza_yaz(veri):
    yaz(HAFIZA, veri)
  
