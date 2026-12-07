"""Senaryo motoru: her gun BAGIMSIZ yeni bir '30 gun zombi salginda hayatta kal' videosu.
Konu, mekan ve kahraman Gemini tarafindan bulunur; daha once islenenler hafizada tutulur ve tekrarlanmaz.
Gemini coker/kotasi dolarsa once GitHub Models'a (ucretsiz, ekstra anahtar gerekmez), sonra Groq / OpenAI (anahtar varsa), en son Hugging Face'e gecilir."""
import re, time, random, requests
from ortak import *

GK = os.environ.get("GEMINI_API_KEY", "")
HF_TOKEN = os.environ.get("HF_TOKEN", "")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")  # Actions icinde otomatik (workflow'da models: read izni gerekir)
GH_MODELLER = ["openai/gpt-4.1-mini", "openai/gpt-4o-mini", "meta/Llama-3.3-70B-Instruct"]
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODELLER = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]  # 70b gunluk limiti dolarsa 8b
OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
BASE = "https://generativelanguage.googleapis.com/v1beta"
_model = os.environ.get("GEMINI_MODEL", "")
GEMINI_SURE = int(os.environ.get("GEMINI_SURE", "420"))  # tek bir gemini() cagrisi icin toplam saniye siniri
HF_MODELLER = ["Qwen/Qwen2.5-72B-Instruct", "meta-llama/Llama-3.3-70B-Instruct"]  # son yedek

DUYGULAR = ["sakin", "korku", "gerilim", "huzun", "umut", "heyecan", "saskinlik", "kararlilik", "espri"]

# Konu fikri havuzu: Gemini'ye ilham verir, tukenirse Gemini kendi bulur. Kullanilanlar tekrar onerilmez.
MEKANLAR = [
    "yuksek bir apartman binasi", "karavan", "ormanin ortasinda doga", "buyuk bir alisveris merkezi", "bir sahil kasabasi",
    "terk edilmis bir hastane", "bir lise binasi", "havalimani terminali", "yolcu gemisi", "balikci teknesi",
    "dag evi (kar firtinasinda)", "cifflik ve ahir", "metro istasyonu", "uzun mesafe yolcu treni", "hapishane",
    "buyuk bir kutuphane", "otel (20 katli)", "futbol stadyumu", "fabrika", "petrol platformu (acik denizde)",
    "deniz feneri", "issiz bir ada", "col ortasinda benzin istasyonu", "magara", "yeralti siginagi",
    "tarihi bir kale", "cami ve kulliyesi", "buyuk bir market deposu", "itfaiye istasyonu", "polis karakolu",
    "radyo kulesi", "baraj ve santral", "bir koy evi", "yayla evi", "tir ve karayolu", "luna park",
    "sinema salonu", "universite yurdu", "askeri depo", "maden ocagi", "sera ve tarla", "kamp alani",
    "gokdelenin catisi", "kopru uzerinde mahsur kalmak", "gece otobusu", "feribot", "tersane", "kayak merkezi",
    "bilim istasyonu (kutupta)", "su aritma tesisi", "tren garinin deposu", "buyuk bir pazar yeri", "kule ve gozlem kulesi",
    "tarihi han", "sarnic (yeralti sarnici)", "kutuphane degil muze", "oyuncak fabrikasi", "bowling salonu ve spor kompleksi",
    "pansiyon ve kucuk otel", "bir kamyon kasasi", "hamam", "hastane yerine veteriner klinigi", "ucak hangari",
    "dag zirvesi telesiyej istasyonu", "nehir kenarinda kulube", "gemi kontrol odasi", "bir kiraz bahcesi ve koy",
]

KURALLAR = """- Dil: Turkce, konusma diliyle, kisa ve vurucu cumleler; seslendirilecek metin olarak yaz. Anlatici ucuncu sahis (kahramanin adini kullan), ara sira izleyiciye 'Sen olsan ne yapardin?' gibi dogrudan soru sorabilir.
- TUM karakterler ERKEK olsun (zombiler dahil). Hicbir kadin ya da kiz karakter olmasin. Yan karakter olarak erkekler ya da hayvan (kedi, kopek) olabilir.
- Siddet cizgi film tonunda, kansiz ve grafik olmayan sekilde anlatilsin.
- Video TEK PARCA ve BAGIMSIZ: baska bir videonun devami degil. Bastan sona tek bir kahramanin (ve varsa 1-2 yan karakterin) 30 GUNLUK hayatta kalma hikayesi. 30. gunun sonunda net bir son olsun (kurtulus, kacis ya da acili/tatli bir final).
- GERCEKCI HAYATTA KALMA: her kisimda somut sorunlar (su, yemek, isik, gurultu, uyku, hijyen, moral, yaralanma) ve kahramanin akilli cozumleri olsun. Izleyici 'ben olsam ne yapardim' diye dusunsun.
- ILK 3 SANIYE KANCASI: videonun ilk cumlesi en fazla 8-12 kelime olsun. 'Merhaba', 'Bu videoda' gibi sakin girisler YASAK. Dogrudan bir tehlike, bir sir ya da sok edici bir iddia ile basla.
- DUYGULU ANLATIM: anlatici hikayeyi DUYGUYLA anlatsin. Korku aninda kisa ve nefes nefese cumleler, huzun aninda yavas ve sessiz cumleler, umut aninda sicak cumleler, heyecanda hizli cumleler. Noktalama ile ritim ver: duraklama icin '...' , heyecan icin '!' , merak icin '?' kullan (abartmadan). Duygu olayin icinden gelsin: bir esyaya bakis, cevapsiz bir telefon, kendi kendine konusma, 'dayan' demesi gibi.
- Her kisimda bir hedef, bir engel ve beklenmedik bir donus olsun. Her kisim sonunda mini cliffhanger, her ~60 saniyede bir beklenmedik donus. Gerilim ve nefes alma anlari dalgali ilerlesin.
- Karakterin ruh hali zamanla degissin: korku -> alisma -> yorgunluk -> umutsuzluk -> son atilim."""


def model_listesi():
    """Uygun Gemini flash modelleri, en yeniden eskiye (en fazla 5). GEMINI_MODEL verilirse basa konur."""
    r = requests.get(f"{BASE}/models", params={"pageSize": 200, "key": GK}, timeout=60)
    r.raise_for_status()
    l = [m["name"].split("/")[-1] for m in r.json().get("models", [])
         if "generateContent" in m.get("supportedGenerationMethods", [])
         and re.search(r"gemini-[\d.]+-flash", m["name"])
         and not re.search(r"lite|image|tts|live|audio|embed|thinking|robotics|computer", m["name"])]
    if not l:
        raise SystemExit("Uygun Gemini modeli bulunamadi (anahtari kontrol et).")
    l.sort(key=lambda n: float(re.search(r"gemini-([\d.]+)", n).group(1)) * 10 - (3 if re.search("preview|exp", n) else 0), reverse=True)
    l = l[:5]
    if _model and _model not in l:
        l.insert(0, _model)
    return l


def _normalize(j, anahtar=None):
    """Gemini bazen sozluk yerine liste dondurur. Her durumda sozluge cevirir."""
    if isinstance(j, list):
        if len(j) == 1 and isinstance(j[0], dict):
            j = j[0]
        elif anahtar:
            j = {anahtar: j}
    return j if isinstance(j, dict) else {}


def _json_ayikla(t):
    """Model JSON'un etrafina yazi/kod blogu koyarsa ilk { ... son } arasini alir."""
    t = re.sub(r"^```(?:json)?|```$", "", (t or "").strip(), flags=re.M).strip()
    try:
        return json.loads(t)
    except Exception:
        a, b = t.find("{"), t.rfind("}")
        if a >= 0 and b > a:
            return json.loads(t[a:b + 1])
        raise


def github_metin(prompt):
    """Gemini calismazsa ilk yedek: GitHub Models (ucretsiz, Actions'taki GITHUB_TOKEN ile). JSON dondurur."""
    son = None
    for m in GH_MODELLER:
        for d in range(2):
            r = requests.post("https://models.github.ai/inference/chat/completions",
                              headers={"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json",
                                       "X-GitHub-Api-Version": "2022-11-28"},
                              json={"model": m, "temperature": 0.9, "max_tokens": 4000,
                                    "response_format": {"type": "json_object"},
                                    "messages": [{"role": "system", "content": "Sadece gecerli JSON dondur. JSON disinda hicbir sey yazma."},
                                                 {"role": "user", "content": prompt}]},
                              timeout=150)
            if r.status_code == 200:
                return _json_ayikla(r.json()["choices"][0]["message"]["content"])
            son = f"{m}: HTTP {r.status_code} {r.text[:100]}"
            if r.status_code == 429:
                try:
                    bekle = float(r.headers.get("retry-after", 20))
                except ValueError:
                    bekle = 20
                if bekle > 60:
                    break  # gunluk limit dolmus gibi: siradaki modele gec
                time.sleep(bekle + 1); continue
            if r.status_code in (500, 502, 503):
                time.sleep(5); continue
            if r.status_code in (401, 403):
                raise RuntimeError(f"{son} (workflow'da 'models: read' izni var mi?)")
            break  # 400/404/413: bu model olmadi, siradaki
    raise RuntimeError(son or "GitHub Models basarisiz")


def groq_metin(prompt):
    """Gemini calismazsa ilk yedek: Groq (ucretsiz, OpenAI uyumlu). JSON dondurur. 429'da kisa bekler, olmazsa siradaki modele gecer."""
    son = None
    for m in GROQ_MODELLER:
        for d in range(3):
            r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                              headers={"Authorization": f"Bearer {GROQ_KEY}"},
                              json={"model": m, "temperature": 0.9, "max_tokens": 6000,
                                    "response_format": {"type": "json_object"},
                                    "messages": [{"role": "system", "content": "Sadece gecerli JSON dondur. JSON disinda hicbir sey yazma."},
                                                 {"role": "user", "content": prompt}]},
                              timeout=120)
            if r.status_code == 200:
                return _json_ayikla(r.json()["choices"][0]["message"]["content"])
            son = f"{m}: HTTP {r.status_code} {r.text[:100]}"
            if r.status_code == 429:
                w = re.search(r"try again in (?:(\d+)m)?(?:([\d.]+)s)?", r.text)
                bekle = (int(w.group(1) or 0) * 60 + float(w.group(2) or 0)) if w else 15
                if bekle > 45:
                    break  # gunluk limit dolmus gibi: siradaki modele gec
                time.sleep(bekle + 1); continue
            if r.status_code in (500, 502, 503):
                time.sleep(5); continue
            break
    raise RuntimeError(son or "Groq basarisiz")


def openai_metin(prompt):
    """Gemini calismazsa ilk yedek: OpenAI GPT. JSON dondurur."""
    r = requests.post("https://api.openai.com/v1/chat/completions",
                      headers={"Authorization": f"Bearer {OPENAI_KEY}"},
                      json={"model": OPENAI_MODEL, "temperature": 0.9,
                            "response_format": {"type": "json_object"},
                            "messages": [{"role": "system", "content": "Sadece gecerli JSON dondur. JSON disinda hicbir sey yazma."},
                                         {"role": "user", "content": prompt}]},
                      timeout=180)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:120]}")
    return _json_ayikla(r.json()["choices"][0]["message"]["content"])


def hf_metin(prompt):
    """Son yedek: Hugging Face metin modelleri (HF_TOKEN gerekir). JSON dondurur."""
    if not HF_TOKEN:
        raise SystemExit("Gemini, Groq ve OpenAI basarisiz, HF_TOKEN da yok, yedek model kullanilamadi.")
    from huggingface_hub import InferenceClient
    son = None
    for m in HF_MODELLER:
        for d in range(2):
            try:
                r = InferenceClient(provider="auto", api_key=HF_TOKEN, timeout=150).chat_completion(
                    model=m, max_tokens=8000, temperature=0.9,
                    messages=[{"role": "system", "content": "Sadece gecerli JSON dondur. JSON disinda hicbir sey yazma."},
                              {"role": "user", "content": prompt}])
                return _json_ayikla(r.choices[0].message.content)
            except Exception as e:
                son = f"{m}: {str(e)[:120]}"
                log(f"   [HF-metin] {son}")
                if any(x in str(e) for x in ("401", "402", "403")):
                    break  # yetki/kredi sorunu: ayni modeli tekrar denemenin anlami yok
                time.sleep(5)
    raise SystemExit(f"Gemini, OpenAI ve Hugging Face yedegi basarisiz: {son}")


def yedek_metin(prompt):
    """Once GitHub Models, sonra Groq / OpenAI (anahtar varsa), en son Hugging Face."""
    if GH_TOKEN:
        try:
            return github_metin(prompt)
        except Exception as e:
            log(f"   [GitHub Models] hata: {str(e)[:150]}, siradaki yedek deneniyor")
    if GROQ_KEY:
        try:
            return groq_metin(prompt)
        except Exception as e:
            log(f"   [Groq] hata: {str(e)[:150]}, siradaki yedek deneniyor")
    if OPENAI_KEY:
        try:
            return openai_metin(prompt)
        except Exception as e:
            log(f"   [OpenAI] hata: {str(e)[:120]}, Hugging Face deneniyor")
    return hf_metin(prompt)


_modeller, _idx, _yedek_modu = [], 0, False


def gemini(prompt, deneme=14):
    """Model yogunsa (503/500), kota dolarsa (429), zaman asimina ugrarsa ya da bulunamazsa HEMEN siradaki modele gecer.
    Calisan model sonraki cagrilarda da kullanilir. Sure (GEMINI_SURE) asilirsa yedege (GPT, sonra Hugging Face) gecer.
    Bir kez yedege gecildiyse sonraki cagrilarda Gemini'ye sadece 25 sn sans verilir."""
    global _idx, _yedek_modu
    bitis = time.time() + (25 if _yedek_modu else GEMINI_SURE)
    if not _modeller:
        try:
            _modeller.extend(model_listesi()); log("Gemini modelleri (sirayla denenir):", ", ".join(_modeller))
        except (Exception, SystemExit) as e:
            log(f"[gemini] model listesi alinamadi ({str(e)[:100]}), yedek modele geciliyor")
            _yedek_modu = True
            return yedek_metin(prompt)
    govde = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.95}}
    son = None
    for i in range(deneme):
        kalan = bitis - time.time()
        if kalan <= 5:
            son = son or "sure doldu"
            break
        m = _modeller[_idx % len(_modeller)]
        try:
            r = requests.post(f"{BASE}/models/{m}:generateContent", params={"key": GK}, json=govde, timeout=min(90, kalan))
            if r.status_code == 404:
                son = f"{m}: HTTP 404"; _idx += 1; log(f"   [{m}] bulunamadi, siradaki model"); continue
            if r.status_code in (429, 500, 503):
                son = f"{m}: HTTP {r.status_code}"
                bekle = min(15 * (i + 1), 60) if r.status_code == 429 else min(5 * (i + 1), 30)
                bekle = max(0, min(bekle, bitis - time.time() - 5))
                _idx += 1
                log(f"   [{m}] HTTP {r.status_code}, {int(bekle)}s bekleniyor, siradaki model: {_modeller[_idx % len(_modeller)]}")
                time.sleep(bekle); continue
            r.raise_for_status()
            t = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(re.sub(r"^```(?:json)?|```$", "", t.strip(), flags=re.M).strip())
        except requests.exceptions.Timeout:
            son = f"{m}: zaman asimi"; _idx += 1; log(f"   [{m}] zaman asimi, siradaki model deneniyor")
        except Exception as e:
            son = f"{m}: {e}"; time.sleep(5)
    log(f"[gemini] basarisiz ({son}), yedek modele geciliyor ({'GitHub Models' if GH_TOKEN else 'Groq' if GROQ_KEY else 'GPT' if OPENAI_KEY else 'Hugging Face'})")
    _yedek_modu = True
    return yedek_metin(prompt)


def gun_araliklari(n):
    """30 gunu n kisima boler: ilk kisim Gun 1, son kisim Gun 30 (final), ortadakiler esit paylasilir."""
    n = max(3, n)
    orta = n - 2
    sinir = [2 + round(28 * i / orta) for i in range(orta + 1)]
    return [(1, 1)] + [(sinir[i], sinir[i + 1] - 1) for i in range(orta)] + [(30, 30)]


def _gun_yazi(a, b):
    return f"Gun {a}" if a == b else f"Gun {a}-{b}"


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", (s or "").lower().translate(str.maketrans("çğıöşüİâî", "cgiosuiai"))).strip()


def kuru_senaryo():
    kah = {"ad": "Deneme", "gorunum": "round white head, red cap, green jacket, small black dot eyes, expressive eyebrows"}
    sh = lambda i: {"anlatim": f"Bu deneme sahnesi {i}. Deneme sokakta kosuyor... Korkuyor!", "gorsel": f"Deneme running on a street, scene {i}",
                    "karakterler": ["Deneme"], "gun": min(30, 1 + i * 4), "duygu": DUYGULAR[i % len(DUYGULAR)]}
    return {"baslik": "Deneme: 30 Gun Hayatta Kalabilir misin?", "mekan": "deneme mekani", "kapak_metni": "30 GUN", "kapak_prompt": "Deneme looking scared, zombies behind",
            "aciklama": "Deneme aciklama", "etiketler": ["zombi", "deneme"], "kahraman": kah, "karakterler": [kah], "sahneler": [sh(i) for i in range(1, 8)]}


def konu_bul(haf):
    """Gemini'den yepyeni konu + mekan + kahraman ister. Tekrar eden mekan/isim gelirse yeniden dener."""
    gecmis = haf.get("konular", [])
    yasak = "\n".join(f"- {k.get('mekan')} | {k.get('baslik')}" for k in gecmis[-120:]) or "(henuz yok)"
    gorunumler = "\n".join(f"- {k.get('kahraman')}: {k.get('gorunum')}" for k in gecmis[-15:]) or "(henuz yok)"
    kullanilan = [_norm(k.get("mekan")) for k in gecmis]
    kullanilan_adlar = {_norm(k.get("kahraman")) for k in gecmis}
    uyari = ""
    for deneme in range(4):
        havuz = [m for m in MEKANLAR if not any(_norm(m) in u or (u and u in _norm(m)) for u in kullanilan)]
        ilham = ", ".join(random.sample(havuz, min(6, len(havuz)))) if havuz else "(havuz bitti, tamamen kendi yaraticiligini kullan: dunyada hayatta kalinabilecek ilginc, gorsel olarak cesitli, daha once kullanilmamis bir yer bul)"
        k = _normalize(gemini(f"""Sen, '{CFG['kanal_adi']}' adli, '30 gun zombi salginda hayatta kalabilir misin?' temali bir YouTube cizgi film kanalinin yaratici yonetmenisin. Kanal HER GUN yeni, bagimsiz bir video yayinlar. Bugunun videosu icin YENI bir konu bul.
Format ornekleri (kopyalama, sadece ruhunu al): '30 Gun Karavanda Zombi Salgininden Hayatta Kalabilir misin?', 'Ormanin Ortasinda 30 Gun: Zombi Salgininda Doga Seni Kurtarir mi?', '30 Gun Apartmanda Mahsur Kaldin: Zombi Salgini'.
DAHA ONCE ISLENEN KONULAR (bunlara benzeyen mekan/fikir YASAK):
{yasak}
Son kahramanlarin gorunumleri (yeni kahraman bunlardan GORSEL olarak belirgin sekilde farkli olsun: farkli sapka/sac rengi, kiyafet rengi, aksesuar):
{gorunumler}
Ilham havuzu (istersen birini sec, istersen tamamen kendi fikrini kullan): {ilham}
{uyari}
Kurallar:
{KURALLAR}
Kahraman: erkek, kendine ozgu adi (Turkce, siradan bir isim; yasak listedeki adlari kullanma), kisa kisiligi ve duygusal cekirdegi (ornek: kardesini bulmak, babasina verilmis bir soz, bir pismanlik). Yan karakter 0-2 tane (erkek ya da hayvan).
'gorunum' alani INGILIZCE ve su kaliptan olsun: round white head, <hair or hat or helmet>, <clothes with colors>, <accessory>, small black dot eyes, expressive eyebrows.
'baslik' en fazla 85 karakter, '30 Gun' icermeli, merak uyandirmali, 'Bolum' kelimesi OLMASIN.
'kapak_metni' en fazla 4 kelime BUYUK HARF (ornek: '30 GUN KARAVAN').
'kapak_prompt' kapak sahnesinin INGILIZCE gorsel tarifi (yazi icermesin; kahramanin korkmus yuzu ve mekanin ikonik tehlikesi).
'aciklama': YouTube aciklamasi, 3-4 cumle + yorum cagrisi ('Sence siradaki mekan ne olsun?') + en altta 3-4 hashtag (biri #{CFG['kanal_adi'].replace(' ', '')}). Aciklamada kanal adini ({CFG['kanal_adi']}) an.
SADECE su JSON'u dondur: {{"mekan":"kisa mekan adi","konu_ozeti":"2 cumle","baslik":"","kahraman":{{"ad":"","gorunum":"","kisilik":"","duygusal_cekirdek":""}},"yan_karakterler":[{{"ad":"","gorunum":""}}],"kapak_metni":"","kapak_prompt":"","aciklama":"","etiketler":["10-15 etiket"]}}"""))
        kh = k.get("kahraman") if isinstance(k.get("kahraman"), dict) else {}
        ok = bool(k.get("baslik") and k.get("mekan") and kh.get("ad") and kh.get("gorunum"))
        mk = _norm(k.get("mekan"))
        if ok and any(mk == u or (len(mk) > 5 and mk in u) for u in kullanilan):
            ok, uyari = False, f"ONEMLI: '{k.get('mekan')}' daha once islendi, tamamen FARKLI bir mekan sec."
        elif ok and _norm(kh["ad"]) in kullanilan_adlar:
            ok, uyari = False, f"ONEMLI: '{kh['ad']}' ismi daha once kullanildi, baska bir isim sec."
        if ok:
            return k
        log("   konu eksik/tekrar, yeniden deneniyor")
        time.sleep(10)
    raise SystemExit("Yeni konu uretilemedi.")


def uret():
    haf = oku(HAFIZA, None) or {"konular": []}
    if KURU:
        yaz(OUT / "senaryo.json", kuru_senaryo()); return
    n, per = int(CFG["bolum_sayisi"]), int(CFG["sahne_per_bolum"])

    log("[icerik] bugunun konusu araniyor")
    konu = konu_bul(haf)
    kahraman = {"ad": konu["kahraman"]["ad"].strip(), "gorunum": konu["kahraman"]["gorunum"].strip()}
    kar = [kahraman] + [{"ad": y["ad"].strip(), "gorunum": y["gorunum"].strip()} for y in (konu.get("yan_karakterler") or [])
                        if isinstance(y, dict) and y.get("ad") and y.get("gorunum")][:2]
    adlar = {k["ad"] for k in kar}
    log(f"[icerik] KONU: {konu['baslik']} | mekan: {konu['mekan']} | kahraman: {kahraman['ad']}")
    karj = json.dumps(kar, ensure_ascii=False)
    konuj = json.dumps({x: konu.get(x) for x in ("mekan", "konu_ozeti", "kahraman", "yan_karakterler")}, ensure_ascii=False)

    araliklar = gun_araliklari(n)
    n = len(araliklar)
    plan_prompt = f"""Sen bir YouTube cizgi film senaristisin. Asagidaki konu icin 30 gunluk hayatta kalma videosunun kisim planini yaz.
Konu: {konuj}
Tam {n} kisim yaz; kisimlarin gun araliklari SABIT: {', '.join(_gun_yazi(a, b) for a, b in araliklar)}. Son kisim (Gun 30) finaldir.
Kurallar:
{KURALLAR}
Her kisim bir oncekinden daha zor/duygusal olsun; kaynaklar (yemek, su, guc, moral) giderek azalsin; ortada buyuk bir kayip ya da hata, sonda buyuk bir atilim olsun.
SADECE su JSON'u dondur: {{"kisimlar":[{{"gunler":"Gun 1","baslik":"","ozet":"2 cumle","ana_sorun":"bu kisimdaki hayatta kalma sorunu","duygu_ani":"kisa duygusal an","kisim_sonu_surprizi":""}}]}}"""
    plan = {}
    for _ in range(3):
        plan = _normalize(gemini(plan_prompt), "kisimlar")
        kisimlar = [b for b in plan.get("kisimlar", []) if isinstance(b, dict)]
        if len(kisimlar) >= n:
            plan["kisimlar"] = kisimlar[:n]
            break
        log("   kisim plani eksik/yanlis format, yeniden deneniyor")
        time.sleep(10)
    else:
        raise SystemExit("Kisim plani uretilemedi.")

    sahneler, son_satirlar, durum = [], "", "Henuz baslamadi."
    for i, (b, (g1, g2)) in enumerate(zip(plan["kisimlar"], araliklar), 1):
        log(f"[icerik] kisim {i}/{n} ({_gun_yazi(g1, g2)}): {b.get('baslik','')}")
        kisim_prompt = f"""30 gunluk zombi hayatta kalma videosunun KISIM {i}/{n} ({_gun_yazi(g1, g2)}) icin tam {per} sahne yaz.
Konu: {konuj}
Tum plan: {json.dumps(plan['kisimlar'], ensure_ascii=False)}
Bu kisim: {json.dumps(b, ensure_ascii=False)}
Karakterler: {karj}
Simdiye kadarki durum (yemek, su, yaralar, ruh hali, mekan): {durum}
Bir onceki kisimdan son satirlar (akici devam et): {son_satirlar or 'Yok, videonun acilisi: ilk cumle 3 saniyelik kanca olsun (8-12 kelime, sok edici ya da tehlikeli).'}
Kurallar:
{KURALLAR}
- Her sahne 22-30 kelimelik seslendirme metni (anlatim) olsun, 2-3 kisa cumle. Sahneler birbirine akici baglansin.
- 'gun': sahnenin gectigi gun numarasi (tam sayi, {g1} ile {g2} arasinda, kucukten buyuge).
- 'duygu': su listeden biri: {', '.join(DUYGULAR)}. Sahnenin anlatim tonuna uysun.
- 'gorsel' alani: sahneyi INGILIZCE ve gorsel olarak anlat (kim, nerede, ne yapiyor, ruh hali). Karakterin YUZ IFADESINI (korku, saskinlik, ter damlasi, kararlilik, huzun) ve arka plandaki tehlikeyi (zombiler, atmosfer, isik) mutlaka belirt; kadraj dramatik olsun. Karakter gorunumunu YAZMA. Zombiler gorunuyorsa 'male zombies' de.
- 'karakterler': sahnede gorunen karakter adlari (sadece yukaridaki listeden; zombiler eklenmez).
{'- Bu SON kisim (Gun 30): hikayeyi duygusal ve net bir finalle bitir, sonra izleyiciden yorum yapmasini ve siradaki mekani onermesini iste.' if i == n else '- Kisim sonu mini cliffhanger olsun.'}
SADECE su JSON'u dondur: {{"sahneler":[{{"anlatim":"","gorsel":"","karakterler":["{kahraman['ad']}"],"gun":{g1},"duygu":"korku"}}],"durum_notu":"bu kisim sonunda yemek/su/yara/ruh hali/mekan durumu, 1-2 cumle"}}"""
        sh, j = [], {}
        for _ in range(3):
            j = _normalize(gemini(kisim_prompt), "sahneler")
            sh = [s for s in j.get("sahneler", []) if isinstance(s, dict) and s.get("anlatim") and s.get("gorsel")]
            if len(sh) >= max(4, per // 2):
                break
            log(f"   kisim {i} eksik/yanlis format ({len(sh)} sahne), yeniden deneniyor")
            time.sleep(10)
        else:
            raise SystemExit(f"Kisim {i} cok kisa geldi ({len(sh)} sahne).")
        for s in sh:
            try:
                g = int(s.get("gun"))
            except (TypeError, ValueError):
                g = g1
            s["gun"] = min(max(g, g1), g2)
            d = _norm(s.get("duygu"))
            s["duygu"] = d if d in DUYGULAR else "sakin"
            s["karakterler"] = [a for a in (s.get("karakterler") or []) if a in adlar] or [kahraman["ad"]]
        sahneler += sh
        son_satirlar = " ".join(s["anlatim"] for s in sh[-3:])
        durum = j.get("durum_notu") or durum
        time.sleep(12)

    senaryo = {k: konu.get(k) for k in ("baslik", "mekan", "konu_ozeti", "kapak_metni", "kapak_prompt", "aciklama", "etiketler")}
    senaryo.update({"kahraman": kahraman, "karakterler": kar, "sahneler": sahneler})
    yaz(OUT / "senaryo.json", senaryo)
    log(f"[icerik] {len(sahneler)} sahne, ~{sum(len(s['anlatim'].split()) for s in sahneler)} kelime")


def hafiza_isle():
    """Video yuklendikten (ya da yayin icin planlandiktan) sonra cagrilir: konuyu hafizaya ekler, tekrarlanmasin."""
    s = oku(OUT / "senaryo.json", None)
    if not s:
        return
    haf = oku(HAFIZA, None) or {"konular": []}
    y = oku(OUT / "yuklenen.json", None) or {}
    bugun = simdi().date().isoformat()
    haf.setdefault("konular", []).append({
        "tarih": bugun, "baslik": s.get("baslik"), "mekan": s.get("mekan"), "kahraman": (s.get("kahraman") or {}).get("ad"),
        "gorunum": (s.get("kahraman") or {}).get("gorunum"), "video_id": y.get("video_id"), "yayin": y.get("yayin")})
    haf["konular"] = haf["konular"][-400:]
    haf["son_yayin_gunu"] = bugun
    yaz(HAFIZA, haf)
    log(f"[hafiza] '{s.get('baslik')}' hafizaya eklendi (toplam {len(haf['konular'])} konu)")


def hafiza_short():
    """Shorts yuklendikten sonra: son konu kaydina short_id ekler."""
    y = oku(OUT / "short_yuklenen.json", None)
    haf = oku(HAFIZA, None)
    if y and haf and haf.get("konular"):
        haf["konular"][-1]["short_id"] = y.get("short_id")
        yaz(HAFIZA, haf)
