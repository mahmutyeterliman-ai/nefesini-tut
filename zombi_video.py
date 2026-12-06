"""Hayatta Kal: senaryo -> ses -> gorsel -> video -> kapak -> (YouTube) -> hafiza. YUKLE=evet ise yukler."""
from ortak import *
import zombi_icerik, ses, gorsel_uret, video_yap, kapak, shorts

YUKLE = os.environ.get("YUKLE", "hayir") == "evet" and not KURU


def pencere_kacti():
    """Yukleme modunda, 22:00 gectiyse kalan adimlara bosuna kota/sure harcama."""
    if YUKLE and yayin_karari()[0] == "atla":
        log(f"[saat] simdi {simdi():%H:%M} TR: yayin penceresi gecti, uretim durduruldu. Bugunun saati atlandi.")
        return True
    return False


def icerik_uret():
    """1. adim: Gemini ile konu+senaryo. Gemini coker (503/zaman asimi) ise yedek havuza gec."""
    try:
        zombi_icerik.uret()
    except (Exception, SystemExit) as e:
        log("[icerik] Gemini basarisiz:", str(e)[:200])
        yedek = getattr(zombi_icerik, "yedek_uret", None)
        if yedek is None:
            log("[icerik] yedek_uret() tanimli degil, video uretilemedi. Isi sonra tekrar calistir.")
            raise SystemExit(1)
        log("[icerik] yedek konu/senaryo havuzuna geciliyor")
        yedek()


def main():
    adimlar = [("1/5 Bugunun konusu + senaryo", icerik_uret), ("2/5 Seslendirme (duygulu)", ses.uret),
               ("3/5 Gorseller", gorsel_uret.uret), ("4/5 Montaj", video_yap.uret), ("5/5 Kapak", kapak.uret)]
    for ad, f in adimlar:
        if pencere_kacti():
            return
        log("=" * 50); log(ad); log("=" * 50)
        f()
    if YUKLE:
        import yukle
        uzun = yukle.yukle()
        if uzun:
            zombi_icerik.hafiza_isle()
            # Uzun video paylasildi -> simdi Shorts tanitimi. Basarisiz olsa bile uzun video etkilenmez.
            try:
                log("=" * 50); log("Shorts tanitimi"); log("=" * 50)
                shorts.uret()
                if yukle.short_yukle(uzun):
                    zombi_icerik.hafiza_short()
            except (Exception, SystemExit) as e:
                log("[shorts] atlandi (uzun video yayinda, etkilenmedi):", str(e)[:200])
    else:
        log("Yukleme yapilmadi (test modu). Video: cikti/video.mp4")


if __name__ == "__main__":
    main()
