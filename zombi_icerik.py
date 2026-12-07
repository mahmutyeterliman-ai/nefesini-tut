
"""Hayatta Kal: 30 gunluk zombi senaryosu uretim motoru.
Gemini tek model dener; basarisizsa yedek servislere gecer.
"""

import os
import re
import json
import time
import random
import requests
from ortak import *

# ============================================================
# API AYARLARI
# ============================================================

GK = os.environ.get("GEMINI_API_KEY", "").strip()
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()
OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip()

BASE = "https://generativelanguage.googleapis.com/v1beta"

GEMINI_MODEL = os.environ.get(
    "GEMINI_MODEL", "gemini-3.8-flash"
).strip()

GEMINI_SURE = 45

# GitHub Models: tek model, gereksiz model denemesi yok.
GH_MODEL = os.environ.get(
    "GH_MODEL", "openai/gpt-4.1-mini"
).strip()

# Groq anahtari varsa kullanilir.
GROQ_MODEL = os.environ.get(
    "GROQ_MODEL", "llama-3.3-70b-versatile"
).strip()

# Kredisi bitmis servisleri varsayilan olarak kapali tut.
OPENAI_ENABLED = (
    os.environ.get("OPENAI_ENABLED", "false").lower() == "true"
)

HF_ENABLED = (
    os.environ.get("HF_ENABLED", "false").lower() == "true"
)

OPENAI_MODEL = os.environ.get(
    "OPENAI_MODEL", "gpt-4o-mini"
).strip()

# Bir Gemini hatasindan sonra ayni calisma boyunca Gemini'ye donme.
_yedek_modu = False

# Son secilen model.
_model = GEMINI_MODEL


# ============================================================
# HIKAYE AYARLARI
# ============================================================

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
    "sarnic (yeralti sarnici)", "muzе",
    "oyuncak fabrikasi", "bowling salonu ve spor kompleksi",
    "pansiyon ve kucuk otel", "bir kamyon kasasi",
    "hamam", "veteriner klinigi",
    "ucak hangari", "dag zirvesi telesiyej istasyonu",
    "nehir kenarinda kulube", "gemi kontrol odasi",
    "bir kiraz bahcesi ve koy"
]

KURALLAR = """- Dil Turkce, konusma diliyle, kisa ve vurucu cumleler.
- Anlatici ucuncu sahis olsun, kahramanin adini kullansin.
- Tum insan karakterler erkek olsun. Zombiler dahil.
- Kadin veya kiz insan karakter bulunmasin.
- Siddet kansiz ve grafik olmayan sekilde anlatilsin.
- Video tek parca ve bagimsiz olsun.
- Tek kahramanin 30 gunluk hayatta kalma hikayesi olsun.
- 30. gunun sonunda net bir final olsun.
- Su, yemek, isik, gurultu, uyku, hijyen ve moral sorunlari olsun.
- Ilk cumle en fazla 8-12 kelime olsun.
- Merhaba veya bu videoda gibi sakin girisler yasak.
- Dogrudan tehlike veya sasirtici olayla basla.
- Her kisimda hedef, engel ve beklenmedik donus olsun.
- Her kisim sonunda merak uyandiran olay olsun.
- Kahramanin ruh hali zamanla degissin."""


# ============================================================
# ORTAK YARDIMCI FONKSIYONLAR
# ============================================================

def _normalize(j, anahtar=None):
    if isinstance(j, list):
        if len(j) == 1 and isinstance(j[0], dict):
            j = j[0]
        elif anahtar:
            j = {anahtar: j}

    return j if isinstance(j, dict) else {}


def _json_ayikla(metin):
    metin = (metin or "").strip()

    metin = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        metin,
        flags=re.I
    ).strip()

    try:
        return json.loads(metin)
    except Exception:
        bas = metin.find("{")
        son = metin.rfind("}")

        if bas >= 0 and son > bas:
            return json.loads(metin[bas:son + 1])

        raise ValueError(
            "Yapay zeka gecerli JSON dondurmedi: "
            + metin[:180]
        )


def _yanit_metni(veri):
    """OpenAI uyumlu API yanitindan metni alir."""

    try:
        metin = veri["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ValueError(
            "API yanitinda choices/message/content bulunamadi."
        )

    if isinstance(metin, list):
        metin = " ".join(
            x.get("text", "")
            for x in metin
            if isinstance(x, dict)
        )

    if not isinstance(metin, str) or not metin.strip():
        raise ValueError("API bos metin dondurdu.")

    return metin


def _post_json(url, headers, govde, timeout=60):
    """HTTP hatalarini okunabilir sekilde bildirir."""

    r = requests.post(
        url,
        headers=headers,
        json=govde,
        timeout=timeout
    )

    if r.status_code != 200:
        raise RuntimeError(
            f"HTTP {r.status_code}: {r.text[:350]}"
        )

    try:
        return r.json()
    except ValueError:
        raise RuntimeError(
            "API JSON yerine baska yanit dondurdu: "
            + r.text[:250]
        )


# ============================================================
# GEMINI
# ============================================================

def model_listesi():
    """Yalnizca ayarlanmis tek Gemini modelini dondurur."""

    if not GEMINI_MODEL:
        raise RuntimeError("GEMINI_MODEL ayarlanmamis.")

    log(f"[gemini] Tek model: {GEMINI_MODEL}")
    return [GEMINI_MODEL]


def gemini_metin(prompt):
    """Gemini'ye tek istek gonderir."""

    if not GK:
        raise RuntimeError("GEMINI_API_KEY bulunamadi.")

    govde = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.9
        }
    }

    url = (
        f"{BASE}/models/{GEMINI_MODEL}:generateContent"
    )

    r = requests.post(
        url,
        params={"key": GK},
        json=govde,
        timeout=GEMINI_SURE
    )

    if r.status_code != 200:
        raise RuntimeError(
            f"Gemini HTTP {r.status_code}: {r.text[:250]}"
        )

    try:
        veri = r.json()
        metin = (
            veri["candidates"][0]["content"]["parts"][0]["text"]
        )
    except (ValueError, KeyError, IndexError, TypeError):
        raise RuntimeError(
            "Gemini yanit yapisi beklenenden farkli: "
            + r.text[:250]
        )

    if not metin:
        raise RuntimeError("Gemini bos yanit dondurdu.")

    return _json_ayikla(metin)


# ============================================================
# YEDEK SERVISLER
# ============================================================

def github_metin(prompt):
    """GitHub Models tek model yedegi."""

    if not GH_TOKEN:
        raise RuntimeError("GITHUB_TOKEN bulunamadi.")

    veri = _post_json(
        "https://models.github.ai/inference/chat/completions",
        {
            "Authorization": f"Bearer {GH_TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        },
        {
            "model": GH_MODEL,
            "temperature": 0.8,
            "max_tokens": 6000,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=60
    )

    return _json_ayikla(_yanit_metni(veri))


def groq_metin(prompt):
    """Groq yedegi."""

    if not GROQ_KEY:
        raise RuntimeError("GROQ_API_KEY bulunamadi.")

    veri = _post_json(
        "https://api.groq.com/openai/v1/chat/completions",
        {
            "Authorization": f"Bearer {GROQ_KEY}"
        },
        {
            "model": GROQ_MODEL,
            "temperature": 0.8,
            "max_tokens": 6000,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=60
    )

    return _json_ayikla(_yanit_metni(veri))


def openai_metin(prompt):
    """Istenirse etkinlestirilebilen OpenAI yedegi."""

    if not OPENAI_KEY:
        raise RuntimeError("OPENAI_API_KEY bulunamadi.")

    veri = _post_json(
        "https://api.openai.com/v1/chat/completions",
        {
            "Authorization": f"Bearer {OPENAI_KEY}"
        },
        {
            "model": OPENAI_MODEL,
            "temperature": 0.8,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=60
    )

    return _json_ayikla(_yanit_metni(veri))


def hf_metin(prompt):
    """Istenirse etkinlestirilebilen Hugging Face yedegi."""

    if not HF_TOKEN:
        raise RuntimeError("HF_TOKEN bulunamadi.")

    from huggingface_hub import InferenceClient

    client = InferenceClient(
        provider="auto",
        api_key=HF_TOKEN,
        timeout=60
    )

    cevap = client.chat_completion(
        model="Qwen/Qwen2.5-72B-Instruct",
        max_tokens=6000,
        temperature=0.8,
        messages=[
            {
                "role": "system",
                "content": "Sadece gecerli JSON dondur."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

# ============================================================
# YEDEK SERVISLER
# ============================================================

SAMBANOVA_KEY = os.environ.get("SAMBANOVA_API_KEY", "").strip()


def sambanova_metin(prompt):
    """SambaNova API yedegi."""

    if not SAMBANOVA_KEY:
        raise RuntimeError("SAMBANOVA_API_KEY bulunamadi.")

    base_url = "https://api.sambanova.ai/v1"
    headers = {
        "Authorization": f"Bearer {SAMBANOVA_KEY}",
        "Content-Type": "application/json"
    }

    # Hesabin destekledigi modelleri al.
    r = requests.get(
        f"{base_url}/models",
        headers=headers,
        timeout=30
    )

    if r.status_code != 200:
        raise RuntimeError(
            f"SambaNova model listesi HTTP {r.status_code}: "
            f"{r.text[:300]}"
        )

    modeller = r.json().get("data", [])
    model_ids = [
        m.get("id")
        for m in modeller
        if isinstance(m, dict) and m.get("id")
    ]

    if not model_ids:
        raise RuntimeError("SambaNova kullanilabilir model dondurmedi.")

    tercih = [
        "GLM-5.3",
        "Meta-Llama-3.3-70B-Instruct",
        "gpt-oss-120b",
        "DeepSeek-V3.1"
    ]

    model = next(
        (m for m in tercih if m in model_ids),
        model_ids[0]
    )

    log(f"[SambaNova] Model: {model}")

    veri = _post_json(
        f"{base_url}/chat/completions",
        headers,
        {
            "model": model,
            "temperature": 0.7,
            "max_tokens": 7000,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Sen profesyonel bir senaryo yazarisin. "
                        "Sadece gecerli JSON dondur. "
                        "Markdown veya aciklama ekleme."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=150
    )

    return _json_ayikla(_yanit_metni(veri))


def github_metin(prompt):
    """GitHub Models yedegi."""

    if not GH_TOKEN:
        raise RuntimeError("GITHUB_TOKEN bulunamadi.")

    veri = _post_json(
        "https://models.github.ai/inference/chat/completions",
        {
            "Authorization": f"Bearer {GH_TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        },
        {
            "model": GH_MODEL,
            "temperature": 0.8,
            "max_tokens": 6000,
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=90
    )

    return _json_ayikla(_yanit_metni(veri))


def groq_metin(prompt):
    """Groq yedegi."""

    if not GROQ_KEY:
        raise RuntimeError("GROQ_API_KEY bulunamadi.")

    veri = _post_json(
        "https://api.groq.com/openai/v1/chat/completions",
        {
            "Authorization": f"Bearer {GROQ_KEY}"
        },
        {
            "model": GROQ_MODEL,
            "temperature": 0.8,
            "max_tokens": 6000,
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=90
    )

    return _json_ayikla(_yanit_metni(veri))


def openai_metin(prompt):
    """OpenAI yedegi."""

    if not OPENAI_KEY:
        raise RuntimeError("OPENAI_API_KEY bulunamadi.")

    veri = _post_json(
        "https://api.openai.com/v1/chat/completions",
        {
            "Authorization": f"Bearer {OPENAI_KEY}"
        },
        {
            "model": OPENAI_MODEL,
            "temperature": 0.8,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Sadece gecerli JSON dondur."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        },
        timeout=90
    )

    return _json_ayikla(_yanit_metni(veri))


def hf_metin(prompt):
    """Hugging Face yedegi."""

    if not HF_TOKEN:
        raise RuntimeError("HF_TOKEN bulunamadi.")

    from huggingface_hub import InferenceClient

    client = InferenceClient(
        provider="auto",
        api_key=HF_TOKEN,
        timeout=90
    )

    cevap = client.chat_completion(
        model="Qwen/Qwen2.5-72B-Instruct",
        max_tokens=6000,
        temperature=0.8,
        messages=[
            {
                "role": "system",
                "content": "Sadece gecerli JSON dondur."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    metin = cevap.choices[0].message.content

    if not metin:
        raise RuntimeError("Hugging Face bos yanit dondurdu.")

    return _json_ayikla(metin)


def yedek_metin(prompt):
    """Yedek servisleri belirlenen sirayla dener."""

    servisler = []

    # 1. SambaNova
    if SAMBANOVA_KEY:
        servisler.append(("SambaNova", sambanova_metin))

    # 2. OpenAI (etkinlestirilmisse)
    if OPENAI_ENABLED and OPENAI_KEY:
        servisler.append(("OpenAI", openai_metin))

    # 3. Groq
    if GROQ_KEY:
        servisler.append(("Groq", groq_metin))

    # 4. Hugging Face (etkinlestirilmisse)
    if HF_ENABLED and HF_TOKEN:
        servisler.append(("Hugging Face", hf_metin))

    # 5. GitHub Models
    if GH_TOKEN:
        servisler.append(("GitHub Models", github_metin))

    if not servisler:
        raise RuntimeError(
            "Kullanilabilir yedek servis bulunamadi. "
            "API anahtarlarini kontrol et."
        )

    hatalar = []

    for ad, fonksiyon in servisler:
        log(f"[yedek] {ad} deneniyor.")

        try:
            sonuc = fonksiyon(prompt)
            log(f"[yedek] {ad} basarili.")
            return sonuc

        except Exception as e:
            hata = str(e)[:300]
            hatalar.append(f"{ad}: {hata}")
            log(f"[yedek] {ad} basarisiz: {hata}")

    raise RuntimeError(
        "Tum yedek servisler basarisiz: "
        + " | ".join(hatalar)
    )


# ============================================================
# ANA YAPAY ZEKA GIRISI
# ============================================================

def gemini(prompt, deneme=1):
    """Gemini tek istek dener, hata olursa yedek moduna gecer."""

    global _yedek_modu

    if _yedek_modu:
        return yedek_metin(prompt)

    try:
        log(f"[gemini] Tek deneme: {GEMINI_MODEL}")

        sonuc = gemini_metin(prompt)

        log("[gemini] Basarili.")
        return sonuc

    except Exception as e:
        log(f"[gemini] Basarisiz: {str(e)[:250]}")
        log("[gemini] Baska Gemini modeli denenmeyecek.")
        log("[gemini] Yedek servise geciliyor.")

        _yedek_modu = True

        return yedek_metin(prompt)


# ============================================================
# 30 GUNLUK HIKAYE PLANLAMA
# ============================================================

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
            str.maketrans(
                "çğıöşüİâî",
                "cgiosuiai"
            )
        )
    ).strip()


# ============================================================
# TEST SENARYOSU
# ============================================================

def kuru_senaryo():

    kah = {
        "ad": "Deneme",
        "gorunum": (
            "round white head, red cap, green jacket, "
            "small black dot eyes, expressive eyebrows"
        )
    }

    sahneler = []

    for i in range(1, 8):
        sahneler.append({
            "anlatim": (
                f"Bu deneme sahnesi {i}. "
                "Deneme sokakta kosuyor... Korkuyor!"
            ),
            "gorsel": (
                f"Deneme running on a street, scene {i}"
            ),
            "karakterler": ["Deneme"],
            "gun": min(30, 1 + i * 4),
            "duygu": DUYGULAR[i % len(DUYGULAR)]
        })

    return {
        "baslik": "Deneme: 30 Gun Hayatta Kalabilir misin?",
        "mekan": "deneme mekani",
        "kapak_metni": "30 GUN",
        "kapak_prompt": "Deneme looking scared, zombies behind",
        "aciklama": "Deneme aciklama",
        "etiketler": ["zombi", "deneme"],
        "kahraman": kah,
        "karakterler": [kah],
        "sahneler": sahneler
    }


# ============================================================
# YENI KONU BULMA
# ============================================================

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

    havuz = [
        m for m in MEKANLAR
        if not any(
            _norm(m) in u or (u and u in _norm(m))
            for u in kullanilan
        )
    ]

    if not havuz:
        havuz = MEKANLAR[:]

    ilham = ", ".join(
        random.sample(havuz, min(6, len(havuz)))
    )

    prompt = f"""Sen, '{CFG['kanal_adi']}' adli YouTube kanalinin yaratici yonetmenisin.

Kanalin konusu: 30 gun zombi salginda hayatta kalma.

Bugunun videosu icin yeni ve bagimsiz bir konu bul.

Daha once islenen konular:
{yasak}

Son kahramanlarin gorunumleri:
{gorunumler}

Ilham havuzu:
{ilham}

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
"""

    # Ayni promptu gereksiz yere tekrar tekrar gonderme.
    k = _normalize(gemini(prompt))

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

    if not ok:
        raise RuntimeError(
            "Konu yaniti eksik. Baslik, mekan veya kahraman yok."
        )

    mk = _norm(k.get("mekan"))

    if any(
        mk == u or (len(mk) > 5 and mk in u)
        for u in kullanilan
    ):
        raise RuntimeError(
            f"Onceki mekan tekrarlandi: {k.get('mekan')}"
        )

    if _norm(kh["ad"]) in kullanilan_adlar:
        raise RuntimeError(
            f"Onceki kahraman tekrarlandi: {kh['ad']}"
        )

    return k


# ============================================================
# VIDEO SENARYOSU URETME
# ============================================================

def uret():
    """Senaryoyu olusturur ve JSON dosyasina kaydeder."""

    global _yedek_modu

    haf = oku(HAFIZA, None) or {"konular": []}

    if KURU:
        yaz(OUT / "senaryo.json", kuru_senaryo())
        log("[icerik] Kuru test senaryosu kaydedildi.")
        return

    n = int(CFG["bolum_sayisi"])
    per = int(CFG["sahne_per_bolum"])

    log("[icerik] Bugunun konusu araniyor.")

    konu = konu_bul(haf)

    kahraman = {
        "ad": konu["kahraman"]["ad"].strip(),
        "gorunum": konu["kahraman"]["gorunum"].strip()
    }

    kar = [kahraman]

    for y in (konu.get("yan_karakterler") or [])[:2]:
        if (
            isinstance(y, dict)
            and y.get("ad")
            and y.get("gorunum")
        ):
            kar.append({
                "ad": y["ad"].strip(),
                "gorunum": y["gorunum"].strip()
            })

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

    # --------------------------------------------------------
    # KISIM PLANI
    # --------------------------------------------------------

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

    plan = _normalize(
        gemini(plan_prompt),
        "kisimlar"
    )

    kisimlar = [
        b for b in plan.get("kisimlar", [])
        if isinstance(b, dict)
    ]

    if len(kisimlar) < n:
        raise RuntimeError(
            f"Kisim plani eksik: {len(kisimlar)}/{n}"
        )

    plan["kisimlar"] = kisimlar[:n]

    sahneler = []
    son_satirlar = ""
    durum = "Henuz baslamadi."

    for i, (b, (g1, g2)) in enumerate(
        zip(plan["kisimlar"], araliklar),
        1
    ):
        log(
            f"[icerik] Kisim {i}/{n} "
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
{KURALLER}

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

        gereken = max(4, per // 2)

        if len(sh) < gereken:
            raise RuntimeError(
                f"Kisim {i} eksik sahne: {len(sh)}/{gereken}"
            )

        for s in sh:
            try:
                g = int(s.get("gun"))
            except (TypeError, ValueError):
                g = g1

            s["gun"] = min(max(g, g1), g2)

            d = _norm(s.get("duygu"))
            s["duygu"] = d if d in DUYGULAR else "sakin"

            s["karakterler"] = [
                a for a in (s.get("karakterler") or [])
                if a in adlar
            ] or [kahraman["ad"]]

        sahneler.extend(sh)

        son_satirlar = " ".join(
            s["anlatim"] for s in sh[-3:]
        )

        durum = j.get("durum_notu") or durum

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
        
