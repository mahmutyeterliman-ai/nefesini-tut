
"""Hayatta Kal: senaryo -> storyboard -> ses -> gorseller -> montaj
-> kalite kontrol -> kapak -> YouTube -> hafiza.
YUKLE=evet ise YouTube'a yukler.
"""

from ortak import *

import zombi_icerik
import storyboard
import ses
import gorsel_uret
import video_yap
import kalite
import kapak
import shorts


YUKLE = os.environ.get("YUKLE", "hayir") == "evet" and not KURU


def pencere_kacti():
    """Yukleme modunda yayin penceresi gectiyse uretimi durdur."""
    if YUKLE and yayin_karari()[0] == "atla":
        log(
            f"[saat] Simdi {simdi():%H:%M} TR: "
            "Yayin penceresi gecti. Uretim durduruldu."
        )
        return True

    return False


def icerik_uret():
    """
    1. adim: Konu ve senaryo uretimi.
    Yedek model secimini zombi_icerik.py kendi icinde yapar.
    """
    try:
        zombi_icerik.uret()

    except (Exception, SystemExit) as e:
        log("[icerik] Konu/senaryo uretilemedi:", str(e)[:300])
        raise SystemExit(1)


def kalite_kontrol():
    """
    Yuklemeden once kalite kontrolu.
    Kontrolun kendi hatasi videoyu durdurmaz.
    Ancak kalite modulu videoyu bilerek engellerse durdurur.
    """
    try:
        kalite.kontrol()

    except SystemExit:
        raise

    except Exception as e:
        log(
            "[kalite] Kontrol calisamadi. "
            "Video etkilenmedi, yukleme devam edecek:",
            str(e)[:200]
        )


def main():

    adimlar = [
        ("1/7 Bugunun konusu + senaryo", icerik_uret),
        ("2/7 Storyboard (her cumle icin gorsel plani)", storyboard.uret),
        ("3/7 Seslendirme (duygulu)", ses.uret),
        ("4/7 Her olay icin ozel gorseller", gorsel_uret.uret),
        ("5/7 Montaj (gorsel-ses senkron)", video_yap.uret),
        ("6/7 Kalite kontrol", kalite_kontrol),
        ("7/7 Kapak", kapak.uret),
    ]

    for ad, fonksiyon in adimlar:

        if pencere_kacti():
            return

        log("=" * 50)
        log(ad)
        log("=" * 50)

        fonksiyon()

    if YUKLE:

        import yukle

        uzun = yukle.yukle()

        if uzun:

            # Uzun video basariyla paylasildi.
            try:
                zombi_icerik.hafiza_isle()
            except Exception as e:
                log("[hafiza] Uzun video hafizasi kaydedilemedi:", str(e)[:200])

            # Shorts tanitimi.
            # Shorts basarisiz olsa bile uzun video etkilenmez.
            try:
                log("=" * 50)
                log("Shorts tanitimi")
                log("=" * 50)

                shorts.uret()

                if yukle.short_yukle(uzun):
                    try:
                        zombi_icerik.hafiza_short()
                    except Exception as e:
                        log("[hafiza] Shorts hafizasi kaydedilemedi:", str(e)[:200])

            except (Exception, SystemExit) as e:
                log(
                    "[shorts] Atlandi. Uzun video yayinda, etkilenmedi:",
                    str(e)[:200]
                )

    else:

        log("Yukleme yapilmadi (test modu). Video: cikti/video.mp4")


if __name__ == "__main__":
    main()
    
