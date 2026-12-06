"""YouTube'a yukle: uzun video + kapak, sonra Shorts tanitimi. Baslik/aciklama/etiket senaryo.json ve short.json'dan.
token.json GitHub Secret'tan olusturulur.

Yayin saati (Turkiye saati, zombi_config.json: yayin_saati=20, son_saat=22):
  - 20:00'den once hazirsa  -> OZEL yuklenir + publishAt=20:00 (YouTube tam 20:00'de kendisi yayinlar)
  - 20:00-22:00 arasi hazirsa -> hemen herkese acik yuklenir
  - 22:00'den sonra hazirsa -> YUKLENMEZ, o gunun saati atlanir (yarin yeni konuyla devam)
Shorts: uzun videodan SONRA yuklenir. Uzun video 20:00'de planliysa Shorts 10 dk sonrasina planlanir (uzun video once yayinda olsun)."""
import datetime
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from ortak import *

# 'youtube' kapsami: yukleme + yayinlanmis videonun aciklamasini guncelleme (Shorts linkini eklemek icin)
SCOPES = ["https://www.googleapis.com/auth/youtube"]
ZF = "%Y-%m-%dT%H:%M:%S.000Z"


def baglan():
    if not os.path.exists("token.json"):
        raise SystemExit("token.json yok (TOKEN_JSON secret'i eksik).")
    creds = Credentials.from_authorized_user_info(oku("token.json", {}), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                raise SystemExit(f"YouTube izni yenilenemedi ({e}). Yeni token olusturup TOKEN_JSON secret'ini guncelle.")
        else:
            raise SystemExit("YouTube token gecersiz. Yeni token olusturup TOKEN_JSON secret'ini guncelle.")
    return build("youtube", "v3", credentials=creds)


def _yukle_dosya(yt, govde, yol):
    req = yt.videos().insert(part="snippet,status", body=govde, media_body=MediaFileUpload(str(yol), mimetype="video/mp4", resumable=True))
    cevap = None
    while cevap is None:
        durum_, cevap = req.next_chunk()
        if durum_:
            log(f"[yukle] %{int(durum_.progress() * 100)}")
    return cevap["id"]


def yukle(yt=None):
    mod, publish_at = yayin_karari()
    if mod == "atla":
        log(f"[yukle] simdi {simdi():%H:%M} TR: yayin penceresi ({CFG['yayin_saati']}:00-{CFG['son_saat']}:00) gecti -> bugun YUKLENMEDI, saat atlandi. "
            "Video 'zombi-video' artifact'inda 3 gun durur.")
        return None
    yt = yt or baglan()
    s = oku(OUT / "senaryo.json", None)
    gizlilik = CFG.get("gizlilik", "public")
    durum = {"privacyStatus": gizlilik, "selfDeclaredMadeForKids": False}
    if gizlilik == "public" and mod == "planla":
        durum.update({"privacyStatus": "private", "publishAt": publish_at})  # 20:00'de otomatik herkese acilir
    govde = {"snippet": {"title": s["baslik"][:100], "description": ((s.get("aciklama") or "") + "\n\n" + kanal_imza())[:4900], "tags": ([CFG["kanal_adi"]] + (s.get("etiketler") or []))[:15],
                         "categoryId": str(CFG.get("kategori", "24")), "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
             "status": durum}
    vid = _yukle_dosya(yt, govde, OUT / "video.mp4")
    yayin = f"{CFG['yayin_saati']}:00'de yayinlanacak" if "publishAt" in durum else ("hemen yayinda" if gizlilik == "public" else gizlilik)
    log(f"[yukle] yuklendi: https://www.youtube.com/watch?v={vid} ({yayin})")
    try:
        yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(OUT / "kapak.jpg"), mimetype="image/jpeg")).execute()
        log("[yukle] kapak yuklendi")
    except Exception as e:
        log("[yukle] kapak yuklenemedi (kanalin telefon dogrulamasi gerekebilir):", str(e)[:150])
    sonuc = {"video_id": vid, "baslik": s["baslik"], "yayin": yayin, "publish_at": durum.get("publishAt"), "gizlilik": gizlilik}
    yaz(OUT / "yuklenen.json", sonuc)
    return sonuc


def short_yukle(uzun, yt=None):
    """Shorts'u yukler (aciklamada uzun video linki), sonra uzun videonun aciklamasina Shorts linkini ekler."""
    yt = yt or baglan()
    sj = oku(OUT / "short.json", None)
    if not sj or not (OUT / "short.mp4").exists():
        log("[shorts] short.mp4/short.json yok, atlandi."); return None
    link = f"https://www.youtube.com/watch?v={uzun['video_id']}"
    etiketler = [e for e in (sj.get("etiketler") or []) if isinstance(e, str)][:12]
    aciklama = f"{sj.get('aciklama', '')}\n\n▶ Tam video (30 gün hayatta kalma): {link}\n\n{kanal_imza()}\n\n#Shorts #zombi #hayattakalma #" + CFG["kanal_adi"].replace(" ", "")
    baslik = (sj["baslik"].replace("#Shorts", "").strip()[:88] + " #Shorts")
    durum = {"privacyStatus": uzun.get("gizlilik", "public"), "selfDeclaredMadeForKids": False}
    if uzun.get("publish_at"):  # uzun video 20:00'de aciliyor -> Shorts 10 dk sonra (uzun video once yayinda olsun)
        t = datetime.datetime.strptime(uzun["publish_at"], ZF) + datetime.timedelta(minutes=10)
        durum.update({"privacyStatus": "private", "publishAt": t.strftime(ZF)})
    govde = {"snippet": {"title": baslik, "description": aciklama[:4900], "tags": (etiketler + ["shorts"])[:15],
                         "categoryId": str(CFG.get("kategori", "24")), "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
             "status": durum}
    sid = _yukle_dosya(yt, govde, OUT / "short.mp4")
    log(f"[shorts] yuklendi: https://www.youtube.com/shorts/{sid} ({'planli ' + durum['publishAt'] if 'publishAt' in durum else durum['privacyStatus']})")
    try:  # uzun videonun aciklamasina Shorts linki
        sn = yt.videos().list(part="snippet", id=uzun["video_id"]).execute()["items"][0]["snippet"]
        yeni = {k: sn[k] for k in ("title", "categoryId", "tags", "defaultLanguage") if k in sn}
        yeni["description"] = f"▶ 15 saniyelik tanıtım (Shorts): https://www.youtube.com/shorts/{sid}\n\n{sn.get('description', '')}"[:4900]
        yt.videos().update(part="snippet", body={"id": uzun["video_id"], "snippet": yeni}).execute()
        log("[shorts] uzun videonun aciklamasina Shorts linki eklendi")
    except Exception as e:
        log("[shorts] uzun video aciklamasi guncellenemedi:", str(e)[:150])
    sonuc = {"short_id": sid}
    yaz(OUT / "short_yuklenen.json", sonuc)
    return sonuc
