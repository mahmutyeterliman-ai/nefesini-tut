
"""Hayatta Kal: 30 gunluk zombi senaryosu uretim motoru.
Gemini kota hatasinda yedek yapay zeka saglayicilarina gecer.
"""
import re
import time
import random
import requests
from ortak import *

GK = os.environ.get("GEMINI_API_KEY", "")
HF_TOKEN = os.environ.get("HF_TOKEN", "")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GH_MODELLER = [
    "openai/gpt-4.1-mini",
    "openai/gpt-4o-mini",
    "meta/Llama-3.3-70B-Instruct"
]
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODELLER = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant"
]
OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
BASE = "https://generativelanguage.googleapis.com/v1beta"
_model = os.environ.get("GEMINI_MODEL", "")
GEMINI_SURE = int(os.environ.get("GEMINI_SURE", "420"))
HF_MODELLER = [
    "Qwen/Qwen2.5-72B-Instruct",
    "meta-llama/Llama-3.3-70B-Instruct"
]

DUYGULAR = [
    "sakin", "korku", "gerilim", "huzun", "umut",
    "heyecan", "saskinlik", "kararlilik", "espri"
]

MEKANLAR = [
    "yuksek bir apartman binasi", "karavan",
    "ormanin ortasinda doga", "buyuk bir alisveris merkezi",
    "bir sahil kasabasi", "terk edilmis bir hastane",
    "bir lise binasi", "havalimani terminali",
    "yolcu gemisi", "balikci teknesi",
    "dag evi (kar firtinasinda)", "cifflik ve ahir",
    "metro istasyonu", "uzun mesafe yolcu treni",
    "hapishane", "buyuk bir kutuphane", "otel (20 katli)",
    "futbol stadyumu", "fabrika",
    "petrol platformu (acik denizde)", "deniz feneri",
    "issiz bir ada", "col ortasinda benzin istasyonu",
    "magara", "yeralti siginagi", "tarihi bir kale",
    "cami ve kulliyesi", "buyuk bir market deposu",
    "itfaiye istasyonu", "polis karakolu", "radyo kulesi",
    "baraj ve santral", "bir koy evi", "yayla evi",
    "tir ve karayolu", "luna park", "sinema salonu",
    "universite yurdu", "askeri depo", "maden ocagi",
    "sera ve tarla", "kamp alani", "gokdelenin catisi",
    "kopru uzerinde mahsur kalmak", "gece otobusu",
    "feribot", "tersane", "kayak merkezi",
    "bilim istasyonu (kutupta)", "su aritma tesisi",
    "tren garinin deposu", "buyuk bir pazar yeri",
    "kule ve gozlem kulesi", "tarihi han",
    "sarnic (yeralti sarnici)", "kutuphane degil muze",
    "oyuncak fabrikasi", "bowling salonu ve spor kompleksi",
    "pansiyon ve kucuk otel", "bir kamyon kasasi",
    "hamam", "hastane yerine veteriner klinigi",
    "ucak hangari", "dag zirvesi telesiyej istasyonu",
    "nehir kenarinda kulube", "gemi kontrol odasi",
    "bir kiraz bahcesi ve koy"
]

KURALLAR = """- Dil: Turkce, konusma diliyle, kisa ve vurucu cumleler.
- Anlatici ucuncu sahis olsun, kahramanin adini kullansin.
- TUM karakterler ERKEK olsun. Zombiler dahil.
- Hicbir kadin ya da kiz karakter olmasin.
- Siddet cizgi film tonunda, kansiz ve grafik olmayan sekilde anlatilsin.
- Video tek parca ve bagimsiz olsun.
- Bastan sona tek kahramanin 30 gunluk hayatta kalma hikayesi olsun.
- 30. gunun sonunda net bir final olsun.
- Her kisimda su, yemek, isik, gurultu, uyku, hijyen ve moral gibi sorunlar olsun.
- Ilk cumle en fazla 8-12 kelime olsun.
- Merhaba veya bu videoda gibi sakin girisler yasak.
- Dogrudan tehlike veya sasirtici bir olayla basla.
- Duygulu anlatim kullan.
- Korkuda kisa ve nefes nefese cumleler kur.
- Huzunde yavas ve sessiz cumleler kullan.
- Umutta sicak, heyecanda hizli cumleler kullan.
- Her kisimda hedef, engel ve beklenmedik donus olsun.
- Her kisim sonunda merak uyandiran bir olay olsun.
- Karakterin ruh hali zamanla degissin."""


def model_listesi():
    """Gemini modellerini bulur."""
    r = requests.get(
        f"{BASE}/models",
        params={"pageSize": 200, "key": GK},
        timeout=60
    )
    r.raise_for_status()

    modeller = [
        m["name"].split("/")[-1]
        for m in r.json().get("models", [])
        if "generateContent" in m.get("supportedGenerationMethods", [])
        and re.search(r"gemini-[\d.]+-flash", m["name"])
        and not re.search(
            r"lite|image|tts|live|audio|embed|thinking|robotics|computer",
            m["name"]
        )
    ]

    if not modeller:
        raise RuntimeError("Uygun Gemini modeli bulunamadi.")

    modeller.sort(
        key=lambda n: float(
            re.search(r"gemini-([\d.]+)", n).group(1)
        ) * 10 - (
            3 if re.search("preview|exp", n) else 0
        ),
        reverse=True
    )

    modeller = modeller[:5]

    if _model and _model not in modeller:
        modeller.insert(0, _model)

    return modeller


def _normalize(j, anahtar=None):
    if isinstance(j, list):
        if len(j) == 1 and isinstance(j[0], dict):
            j = j[0]
        elif anahtar:
            j = {anahtar: j}

    return j if isinstance(j, dict) else {}


def _json_ayikla(t):
    t = re.sub(
        r"^```(?:json)?|```$",
        "",
        (t or "").strip(),
        flags=re.M
    ).strip()

    try:
        return json.loads(t)
    except Exception:
        a = t.find("{")
        b = t.rfind("}")

        if a >= 0 and b > a:
            return json.loads(t[a:b + 1])

        raise


def github_metin(prompt):
    """GitHub Models yedegi."""
    son = None

    for m in GH_MODELLER:
        for _ in range(2):
            r = requests.post(
                "https://models.github.ai/inference/chat/completions",
                headers={
                    "Authorization": f"Bearer {GH_TOKEN}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28"
                },
                json={
                    "model": m,
                    "temperature": 0.9,
                    "max_tokens": 4000,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": "Sadece gecerli JSON dondur."
                        },
                        {"role": "user", "content": prompt}
                    ]
                },
                timeout=120
            )

            if r.status_code == 200:
                return _json_ayikla(
                    r.json()["choices"][0]["message"]["content"]
                )

            son = f"{m}: HTTP {r.status_code} {r.text[:100]}"

            if r.status_code == 429:
                try:
                    bekle = float(r.headers.get("retry-after", 20))
                except ValueError:
                    bekle = 20

                if bekle > 60:
                    break

                time.sleep(bekle + 1)
                continue

            if r.status_code in (500, 502, 503):
                time.sleep(5)
                continue

            if r.status_code in (401, 403):
                raise RuntimeError(
                    f"{son} (models: read iznini kontrol et)"
                )

            break

    raise RuntimeError(son or "GitHub Models basarisiz")


def groq_metin(prompt):
    """Groq yedegi."""
    son = None

    for m in GROQ_MODELLER:
        for _ in range(3):
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_KEY}"
                },
                json={
                    "model": m,
                    "temperature": 0.9,
                    "max_tokens": 6000,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": "Sadece gecerli JSON dondur."
                        },
                        {"role": "user", "content": prompt}
                    ]
                },
                timeout=120
            )

            if r.status_code == 200:
                return _json_ayikla(
                    r.json()["choices"][0]["message"]["content"]
                )

            son = f"{m}: HTTP {r.status_code} {r.text[:100]}"

            if r.status_code == 429:
                w = re.search(
                    r"try again in (?:(\d+)m)?(?:([\d.]+)s)?",
                    r.text
                )

                bekle = (
                    int(w.group(1) or 0) * 60
                    + float(w.group(2) or 0)
                ) if w else 15

                if bekle > 45:
                    break

                time.sleep(bekle + 1)
                continue

            if r.status_code in (500, 502, 503):
                time.sleep(5)
                continue

            break

    raise RuntimeError(son or "Groq basarisiz")


def openai_metin(prompt):
    """OpenAI yedegi."""
    r = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {OPENAI_KEY}"
        },
        json={
            "model": OPENAI_MODEL,
            "temperature": 0.9,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {"role": "user", "content": prompt}
            ]
        },
        timeout=180
    )

    if r.status_code != 200:
        raise RuntimeError(
            f"HTTP {r.status_code}: {r.text[:120]}"
        )

    return _json_ayikla(
        r.json()["choices"][0]["message"]["content"]
    )


def hf_metin(prompt):
    """Hugging Face yedegi."""
    if not HF_TOKEN:
        raise RuntimeError("HF_TOKEN tanimli degil.")

    from huggingface_hub import InferenceClient

    son = None

    for m in HF_MODELLER:
        for _ in range(2):
            try:
                r = InferenceClient(
                    provider="auto",
                    api_key=HF_TOKEN,
                    timeout=150
                ).chat_completion(
                    model=m,
                    max_tokens=8000,
                    temperature=0.9,
                    messages=[
                        {
                            "role": "system",
                            "content": "Sadece gecerli JSON dondur."
                        },
                        {"role": "user", "content": prompt}
                    ]
                )

                return _json_ayikla(
                    r.choices[0].message.content
                )

            except Exception as e:
                son = f"{m}: {str(e)[:120]}"
                log(f"   [HF-metin] {son}")

                if any(x in str(e) for x in ("401", "402", "403")):
                    break

                time.sleep(5)

    raise RuntimeError(f"Hugging Face basarisiz: {son}")


def yedek_metin(prompt):
    """Yedek yapay zeka servislerini sirayla dener."""

    if GH_TOKEN:
        try:
            return github_metin(prompt)
        except Exception as e:
            log("[GitHub Models] hata:", str(e)[:150])

    if GROQ_KEY:
        try:
            return groq_metin(prompt)
        except Exception as e:
            log("[Groq] hata:", str(e)[:150])

    if OPENAI_KEY:
        try:
            return openai_metin(prompt)
        except Exception as e:
            log("[OpenAI] hata:", str(e)[:120])

    return hf_metin(prompt)


_modeller = []
_idx = 0
_yedek_modu = False


def gemini(prompt, deneme=14):
    """Gemini hata yonetimi. 429 durumunda donguyu keser."""

    global _idx, _yedek_modu

    if _yedek_modu:
        return yedek_metin(prompt)

    if not GK:
        log("[gemini] API anahtari yok, yedek modele geciliyor.")
        _yedek_modu = True
        return yedek_metin(prompt)

    if not _modeller:
        try:
            _modeller.extend(model_listesi())
            log(
                "Gemini modelleri:",
                ", ".join(_modeller)
            )
        except (Exception, SystemExit) as e:
            log("[gemini] Model listesi alinamadi:", str(e)[:120])
            _yedek_modu = True
            return yedek_metin(prompt)

    govde = {
        "contents": [
            {"parts": [{"text": prompt}]}
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.95
        }
    }

    son = None
    bitis = time.time() + max(30, min(GEMINI_SURE, 180))
    adet = min(len(_modeller), max(1, deneme))

    for _ in range(adet):
        kalan = bitis - time.time()

        if kalan <= 3:
            son = son or "Gemini sure siniri doldu"
            break

        m = _modeller[_idx % len(_modeller)]

        try:
            r = requests.post(
                f"{BASE}/models/{m}:generateContent",
                params={"key": GK},
                json=govde,
                timeout=max(5, min(45, kalan))
            )

            if r.status_code == 200:
                try:
                    veri = r.json()
                    metin = veri["candidates"][0]["content"]["parts"][0]["text"]
                    return _json_ayikla(metin)

                except (KeyError, IndexError, TypeError, ValueError) as e:
                    son = f"{m}: JSON okunamadi: {str(e)[:100]}"
                    log(f"[{m}] Yanit okunamadi.")
                    _idx += 1
                    continue

            son = f"{m}: HTTP {r.status_code} {r.text[:160]}"

            if r.status_code == 429:
                log(f"[{m}] HTTP 429: Gemini kotasi sinirlandi.")
                log("[gemini] Diger Gemini modelleri atlandi.")
                break

            if r.status_code in (500, 502, 503, 504):
                log(f"[{m}] HTTP {r.status_code}, diger model deneniyor.")
                _idx += 1
                continue

            if r.status_code == 404:
                log(f"[{m}] Model bulunamadi.")
                _idx += 1
                continue

            log(f"[{m}] HTTP {r.status_code}, Gemini durduruldu.")
            break

        except requests.exceptions.Timeout:
            son = f"{m}: zaman asimi"
            log(f"[{m}] Zaman asimi, siradaki model deneniyor.")
            _idx += 1

        except requests.exceptions.RequestException as e:
            son = f"{m}: baglanti hatasi: {str(e)[:100]}"
            log(f"[{m}] Baglanti hatasi.")
            _idx += 1

        except Exception as e:
            son = f"{m}: {str(e)[:120]}"
            log(f"[{m}] Beklenmeyen hata.")
            break

    yedek_adi = (
        "GitHub Models" if GH_TOKEN else
        "Groq" if GROQ_KEY else
        "OpenAI" if OPENAI_KEY else
        "Hugging Face"
    )

    log(
        f"[gemini] Gemini basarisiz ({son}), "
        f"{yedek_adi} yedegine geciliyor."
    )

    _yedek_modu = True
    return yedek_metin(prompt)


def gun_araliklari(n):
    """30 gunu kisimlara boler."""
    n = max(3, n)
    orta = n - 2
    sinir = [
        2 + round(28 * i / orta)
        for i in range(orta + 1)
    ]

    return (
        [(1, 1)]
        + [
            (sinir[i], sinir[i + 1] - 1)
            for i in range(orta)
        ]
        + [(30, 30)]
    )


def _gun_yazi(a, b):
    return f"Gun {a}" if a == b else f"Gun {a}-{b}"


def _norm(s):
    return re.sub(
        r"[^a-z0-9 ]",
        "",
        (s or "").lower().translate(
            str.maketrans("çğıöşüİâî", "cgiosuiai")
        )
    ).strip()


def kuru_senaryo():
    kah = {
        "ad": "Deneme",
        "gorunum": "round white head, red cap, green jacket, small black dot eyes, expressive eyebrows"
    }

    sh = lambda i: {
        "anlatim": f"Bu deneme sahnesi {i}. Deneme sokakta kosuyor... Korkuyor!",
        "gorsel": f"Deneme running on a street, scene {i}",
        "karakterler": ["Deneme"],
        "gun": min(30, 1 + i * 4),
        "duygu": DUYGULAR[i % len(DUYGULAR)]
    }

    return {
        "baslik": "Deneme: 30 Gun Hayatta Kalabilir misin?",
        "mekan": "deneme mekani",
        "kapak_metni": "30 GUN",
        "kapak_prompt": "Deneme looking scared, zombies behind",
        "aciklama": "Deneme aciklama",
        "etiketler": ["zombi", "deneme"],
        "kahraman": kah,
        "karakterler": [kah],
        "sahneler": [sh(i) for i in range(1, 8)]
    }


def konu_bul(haf):
    """Yeni konu, mekan ve kahraman bulur."""

    gecmis = haf.get("konular", [])

    yasak = "\n".join(
        f"- {k.get('mekan')} | {k.get('baslik')}"
        for k in gecmis[-120:]
    ) or "(henuz yok)"

    gorunumler = "\n".join(
        f"- {k.get('kahraman')}: {k.get('gorunum')}"
        for k in gecmis[-15:]
    ) or "(henuz yok)"

    kullanilan = [
        _norm(k.get("mekan"))
        for k in gecmis
    ]

    kullanilan_adlar = {
        _norm(k.get("kahraman"))
        for k in gecmis
    }

    uyari = ""

    for deneme in range(4):
        havuz = [
            m for m in MEKANLAR
            if not any(
                _norm(m) in u or (u and u in _norm(m))
                for u in kullanilan
            )
        ]

        ilham = (
            ", ".join(
                random.sample(havuz, min(6, len(havuz)))
            )
            if havuz else
            "Daha once kullanilmamis farkli bir mekan bul."
        )

        k = _normalize(gemini(f"""Sen, '{CFG['kanal_adi']}' adli YouTube kanalinin yaratici yonetmenisin.
Kanalin konusu: 30 gun zombi salginda hayatta kalma.

Bugunun videosu icin yeni ve bagimsiz bir konu bul.

Daha once islenen konular:
{yasak}

Son kahramanlarin gorunumleri:
{gorunumler}

Ilham havuzu:
{ilham}

{uyari}

Kurallar:
{KURALLAR}

Kahraman erkek olsun. Kendine ozgu Turkce bir isim kullan.
Yan karakter 0-2 tane olabilir. Erkek ya da hayvan olabilir.

'gorunum' alani INGILIZCE olsun.
Yuvarlak beyaz kafa, sapka veya sac, renkli kiyafet ve aksesuar belirt.

'baslik' en fazla 85 karakter olsun ve 30 Gun icersin.
'Bolum' kelimesini kullanma.

'kapak_metni' en fazla 4 kelime ve buyuk harf olsun.
'kapak_prompt' Ingilizce gorsel tarifi olsun, yazi icermesin.
'aciklama' YouTube aciklamasi olsun. 3-4 cumle, yorum cagrisi ve hashtag ekle.

SADECE JSON dondur:
{{"mekan":"","konu_ozeti":"","baslik":"",
"kahraman":{{"ad":"","gorunum":"","kisilik":"","duygusal_cekirdek":""}},
"yan_karakterler":[{{"ad":"","gorunum":""}}],
"kapak_metni":"","kapak_prompt":"","aciklama":"","etiketler":[]}}
"""))

        kh = (
            k.get("kahraman")
            if isinstance(k.get("kahraman"), dict)
            else {}
        )

        ok = bool(
            k.get("baslik")
            and k.get("mekan")
            and kh.get("ad")
            and kh.get("gorunum")
        )

        mk = _norm(k.get("mekan"))

        if ok and any(
            mk == u or (len(mk) > 5 and mk in u)
            for u in kullanilan
        ):
            ok = False
            uyari = (
                f"'{k.get('mekan')}' daha once islendi. "
                "Tamamen farkli mekan sec."
            )

        elif ok and _norm(kh["ad"]) in kullanilan_adlar:
            ok = False
            uyari = (
                f"'{kh['ad']}' daha once kullanildi. "
                "Baska isim sec."
            )

        if ok:
            return k

        log("Konu eksik veya tekrar, yeniden deneniyor.")
        time.sleep(5)

    raise SystemExit("Yeni konu uretilemedi.")


def uret():
    """Senaryoyu olusturur ve JSON dosyasina kaydeder."""

    haf = oku(HAFIZA, None) or {"konular": []}

    if KURU:
        yaz(OUT / "senaryo.json", kuru_senaryo())
        return

    n = int(CFG["bolum_sayisi"])
    per = int(CFG["sahne_per_bolum"])

    log("[icerik] Bugunun konusu araniyor.")
    konu = konu_bul(haf)

    kahraman = {
        "ad": konu["kahraman"]["ad"].strip(),
        "gorunum": konu["kahraman"]["gorunum"].strip()
    }

    kar = [kahraman] + [
        {
            "ad": y["ad"].strip(),
            "gorunum": y["gorunum"].strip()
        }
        for y in (konu.get("yan_karakterler") or [])
        if isinstance(y, dict)
        and y.get("ad")
        and y.get("gorunum")
    ][:2]

    adlar = {k["ad"] for k in kar}

    log(
        f"[icerik] KONU: {konu['baslik']} | "
        f"mekan: {konu['mekan']} | "
        f"kahraman: {kahraman['ad']}"
    )

    karj = json.dumps(kar, ensure_ascii=False)

    konuj = json.dumps(
        {
            x: konu.get(x)
            for x in (
                "mekan",
                "konu_ozeti",
                "kahraman",
                "yan_karakterler"
            )
        },
        ensure_ascii=False
    )

    araliklar = gun_araliklari(n)
    n = len(araliklar)

    plan_prompt = f"""30 gunluk zombi hayatta kalma videosunun kisim planini yaz.

Konu: {konuj}

Tam {n} kisim yaz.
Gun araliklari sabit:
{', '.join(_gun_yazi(a, b) for a, b in araliklar)}

Son kisim Gun 30 finalidir.

Kurallar:
{KURALLAR}

Her kisim bir oncekinden daha zor olsun.
Kaynaklar giderek azalsin.
Ortada buyuk bir kayip veya hata, sonda buyuk bir atilim olsun.

SADECE JSON dondur:
{{"kisimlar":[{{"gunler":"Gun 1","baslik":"",
"ozet":"2 cumle","ana_sorun":"",
"duygu_ani":"","kisim_sonu_surprizi":""}}]}}
"""

    plan = {}

    for _ in range(3):
        plan = _normalize(
            gemini(plan_prompt),
            "kisimlar"
        )

        kisimlar = [
            b for b in plan.get("kisimlar", [])
            if isinstance(b, dict)
        ]

        if len(kisimlar) >= n:
            plan["kisimlar"] = kisimlar[:n]
            break

        log("Kisim plani eksik, yeniden deneniyor.")
        time.sleep(5)

    else:
        raise SystemExit("Kisim plani uretilemedi.")

    sahneler = []
    son_satirlar = ""
    durum = "Henuz baslamadi."

    for i, (b, (g1, g2)) in enumerate(
        zip(plan["kisimlar"], araliklar),
        1
    ):
        log(
            f"[icerik] kisim {i}/{n} "
            f"({_gun_yazi(g1, g2)}): {b.get('baslik', '')}"
        )

        kisim_prompt = f"""30 gunluk zombi hayatta kalma videosunun
KISIM {i}/{n} icin tam {per} sahne yaz.

Gun araligi: {_gun_yazi(g1, g2)}
Konu: {konuj}

Tum plan:
{json.dumps(plan['kisimlar'], ensure_ascii=False)}

Bu kisim:
{json.dumps(b, ensure_ascii=False)}

Karakterler:
{karj}

Simdiye kadarki durum:
{durum}

Onceki kisimdan son satirlar:
{son_satirlar or 'Yok. Ilk cumle 8-12 kelimelik guclu bir kanca olsun.'}

Kurallar:
{KURALLAR}

Her sahne 22-30 kelimelik seslendirme metni olsun.
2-3 kisa cumle kullan.
Sahneler birbirine akici baglansin.

'gun': {g1} ile {g2} arasinda tam sayi olsun.
'duygu': {', '.join(DUYGULAR)} listesinden sec.

'gorsel' Ingilizce olsun.
Kim, nerede, ne yapiyor, ruh hali belirtilsin.
Yuz ifadesi ve arka plandaki tehlike anlatilsin.
Karakter gorunumunu tekrar yazma.
Zombiler gorunuyorsa 'male zombies' ifadesini kullan.

'karakterler': sadece yukaridaki karakter listesinden sec.
Zombileri karakter listesine ekleme.

{'Bu son kisim. Hikayeyi duygusal ve net bir finalle bitir. Izleyiciden yorum ve yeni mekan onerisi iste.' if i == n else 'Kisim sonunda merak uyandiran bir olay olsun.'}

SADECE JSON dondur:
{{"sahneler":[{{"anlatim":"","gorsel":"",
"karakterler":["{kahraman['ad']}"],
"gun":{g1},"duygu":"korku"}}],
"durum_notu":"Yemek, su, yara, ruh hali ve mekan durumu."}}
"""

        sh = []
        j = {}

        for _ in range(3):
            j = _normalize(
                gemini(kisim_prompt),
                "sahneler"
            )

            sh = [
                s for s in j.get("sahneler", [])
                if isinstance(s, dict)
                and s.get("anlatim")
                and s.get("gorsel")
            ]

            if len(sh) >= max(4, per // 2):
                break

            log(
                f"Kisim {i} eksik ({len(sh)} sahne), "
                "yeniden deneniyor."
            )
            time.sleep(5)

        else:
            raise SystemExit(
                f"Kisim {i} cok kisa geldi ({len(sh)} sahne)."
            )

        for s in sh:
            try:
                g = int(s.get("gun"))
            except (TypeError, ValueError):
                g = g1

            s["gun"] = min(max(g, g1), g2)

            d = _norm(s.get("duygu"))

            s["duygu"] = (
                d if d in DUYGULAR else "sakin"
            )

            s["karakterler"] = [
                a for a in (s.get("karakterler") or [])
                if a in adlar
            ] or [kahraman["ad"]]

        sahneler += sh

        son_satirlar = " ".join(
            s["anlatim"] for s in sh[-3:]
        )

        durum = j.get("durum_notu") or durum

        time.sleep(5)

    senaryo = {
        k: konu.get(k)
        for k in (
            "baslik",
            "mekan",
            "konu_ozeti",
            "kapak_metni",
            "kapak_prompt",
            "aciklama",
            "etiketler"
        )
    }

    senaryo.update({
        "kahraman": kahraman,
        "karakterler": kar,
        "sahneler": sahneler
    })

    yaz(OUT / "senaryo.json", senaryo)

    log(
        f"[icerik] {len(sahneler)} sahne, "
        f"~{sum(len(s['anlatim'].split()) for s in sahneler)} kelime"
    )


def hafiza_isle():
    """Yayinlanan videonun konusunu hafizaya kaydeder."""

    s = oku(OUT / "senaryo.json", None)

    if not s:
        return

    haf = oku(HAFIZA, None) or {"konular": []}
    y = oku(OUT / "yuklenen.json", None) or {}

    bugun = simdi().date().isoformat()

    haf.setdefault("konular", []).append({
        "tarih": bugun,
        "baslik": s.get("baslik"),
        "mekan": s.get("mekan"),
        "kahraman": (s.get("kahraman") or {}).get("ad"),
        "gorunum": (s.get("kahraman") or {}).get("gorunum"),
        "video_id": y.get("video_id"),
        "yayin": y.get("yayin")
    })

    haf["konular"] = haf["konular"][-400:]
    haf["son_yayin_gunu"] = bugun

    yaz(HAFIZA, haf)

    log(
        f"[hafiza] '{s.get('baslik')}' hafizaya eklendi "
        f"(toplam {len(haf['konular'])} konu)"
    )


def hafiza_short():
    """Shorts videosunun kimligini hafizaya ekler."""

    y = oku(OUT / "short_yuklenen.json", None)
    haf = oku(HAFIZA, None)

    if y and haf and haf.get("konular"):
        haf["konular"][-1]["short_id"] = y.get("short_id")
        yaz(HAFIZA, haf)
    
