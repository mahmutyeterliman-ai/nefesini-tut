# Nefesini Tut - Kurulum (sifirdan yeni kanal + yeni GitHub)

Kanal adi `zombi_config.json` icindeki `kanal_adi` alanindan gelir ("Nefesini Tut"): aciklama imzasi, etiket, #NefesiniTut hashtag'i ve Shorts kapanisi bunu kullanir.

Bu proje her gun **yeni ve bagimsiz** bir "30 gun zombi salginda hayatta kalabilir misin?" videosu uretir
(konu, mekan ve erkek kahraman her gun degisir), basligini / kapagini / aciklamasini / etiketlerini yazar ve YouTube'a yukler.

## 1) Yeni YouTube kanali
1. Yeni Google hesabiyla (ya da mevcut hesapta yeni marka hesabiyla) kanali ac.
2. Ozel kapak (thumbnail) yuklemek icin kanalda telefon dogrulamasi yap (youtube.com/verify).

## 2) YouTube API izni (token.json)
1. console.cloud.google.com -> **yeni proje** -> "YouTube Data API v3"u etkinlestir.
2. OAuth consent screen -> External -> kaydet. **Publishing status'u "In production" yap.**
   (Testing'de kalirsa refresh token 7 gunde olur ve yukleme durur!)
3. Credentials -> Create credentials -> OAuth client ID -> **Desktop app** -> JSON'u indir, `client_secret.json` adiyla bu klasore koy.
4. Kendi bilgisayarinda: `pip install google-auth-oauthlib` ve `python token_olustur.py`. Giriste **yeni kanali** sec. (Token artik `youtube` kapsamiyla uretilir: Shorts linkini uzun videonun aciklamasina ekleyebilmek icin `youtube.upload` yetmez.)
5. Olusan `token.json` dosyasinin tamami = GitHub secret `TOKEN_JSON`.
6. ONEMLI: Google, *dogrulanmamis* API projelerinden yuklenen videolari **kilitli/ozel** birakir. Videolarin herkese acik olmasi icin
   projeyi YouTube'un "API Services Audit" formuyla (support.google.com/youtube/contact/yt_api_form) onaylatman gerekir.
   Onay gelene kadar `zombi_config.json` icinde `"gizlilik": "private"` birakabilir, videolari Studio'dan elle acabilirsin.

## 3) Diger anahtarlar (yeni hesaptan almani oneririm; kotalar hesap basina)
| Secret | Nereden |
|---|---|
| `GEMINI_API_KEY` | aistudio.google.com -> Get API key (senaryo/konu) |
| `CF_ACCOUNT_ID`, `CF_API_TOKEN` | Cloudflare -> Workers AI (FLUX gorsel). Token'a "Workers AI" yetkisi ver |
| `HF_TOKEN` | huggingface.co -> Settings -> Access Tokens (yedek gorsel saglayici, istege bagli) |
| `TOKEN_JSON` | 2. adimdaki token.json icerigi |

Ses icin anahtar GEREKMEZ (yazgi-tts-1 GitHub makinesinde yerelde calisir). Eski repodaki `CF_ACCOUNT_ID` dosyasi bu projede YOK; ID'yi sadece secret olarak sakla.

## 4) GitHub
1. Yeni (bos) repo ac; bu klasorun icindekileri yukle (`.github/workflows/zombi.yml` dahil).
2. Settings -> Secrets and variables -> Actions -> yukaridaki secret'lari ekle.
3. Actions -> "Nefesini Tut - Gunluk Video" -> Run workflow:
   - Once `yukle=hayir` (sadece uretir; Artifacts'tan `zombi-video`yu indirip izle),
   - sonra `yukle=evet` (gercek yukleme testi).

## 5) Yayin saati mantigi (Turkiye saati)
- Ana calisma her gun **14:00**, yedek calisma **18:00** (ana basarisiz olduysa; bugun yuklendiyse kendini atlar).
- Video **20:00'den once** hazirsa: ozel yuklenir ve YouTube **tam 20:00'de** herkese acar (publishAt).
- **20:00-22:00** arasi hazirsa: hemen yayinlanir.
- **22:00'yi gecerse**: o gun YUKLENMEZ, saat atlanir; ertesi gun yeni konuyla devam eder. (Video 3 gun Actions > Artifacts'ta kalir.)
- Uretim baslamadan once de kontrol edilir: pencere zaten kacacaksa kota harcanmaz.
- Ayarlar `zombi_config.json`: `yayin_saati`, `son_saat`, `bolum_sayisi` x `sahne_per_bolum` (video uzunlugu), `fon_ses` (0 = ortam sesi kapali).

## 6) Konu tekrari
`zombi_hafiza.json` her yuklemeden sonra otomatik guncellenir (mekan, baslik, kahraman adi/gorunumu). Gemini bu listeyi gorur ve ayni mekan/isim/gorunumu tekrarlamaz.

## 7) Shorts tanitimi (her uzun videodan sonra otomatik)
- Uzun video yuklenip hafizaya yazildiktan **sonra** devreye girer.
- Gemini, videonun en carpici sahnelerini secer (finali spoiler vermez); yedek olarak duygu yogunluguna gore secim yapilir.
- 15-20 sn, dikey 1080x1920: ustte kanca yazisi, buyuk altyazi, sonda "TAM VIDEO KANALDA". Baslik, aciklama ve etiketleri ayri uretilir.
- Shorts aciklamasina **uzun video linki**, uzun videonun aciklamasinin basina da **Shorts linki** eklenir.
- Uzun video 20:00'de planliysa Shorts 20:10'da acilir (uzun video once yayinda olur); hemen yayinlandiysa Shorts da hemen yuklenir.
- Shorts basarisiz olursa uzun video ve hafiza etkilenmez (log'da "[shorts] atlandi" yazar).
- Not: Shorts'taki "Ilgili video" kutusu YouTube API'sinde YOK, sadece Studio'dan elle baglanabiliyor. Onun yerine aciklama linki kullanilir.
