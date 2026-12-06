"""Otomatik kalite kontrol: video YouTube'a yuklenmeden ONCE calisir.
  1) Ses-gorsel ZAMANLAMA: cekim sureleri toplami = ses suresi, her cekimin gorseli var, final video suresi = ses suresi
  2) KOPYA: ayni/cok benzer gorsel gereksiz tekrar edilmis mi (dhash)  -> farkli tohumla yeniden uretilir
  3) ANLAM: Gemini (gorsel okuma) her gorseli, o an okunan cumleyle karsilastirir; anlatilan olayi gostermeyenler (puan < esik)
     ve kahramani tutarsiz olanlar duzeltme notuyla yeniden uretilir
  4) Eksik/uretilemeyen (gecici yedek) gorseller yeniden uretilir
Duzeltme sonrasi video yeniden birlestirilir. Sonuc: cikti/kalite_raporu.json. Cok fazla sorun kalirsa YUKLEME YAPILMAZ.
zombi_config.json (opsiyonel): kk_esik=6, kk_tur=2, kk_engel_orani=0.35"""
import base64, io, re, time, requests
from PIL import Image
from ortak import *
import storyboard, gorsel_uret, video_yap

GK = os.environ.get("GEMINI_API_KEY", "")
BASE = "https://generativelanguage.googleapis.com/v1beta"
_modeller = []
TALIMAT = """Sen bir cizgi film KALITE KONTROLCUSUsun. Asagida her GORSEL icin, o sirada okunan SESLENDIRME cumlesi ve planlanan eylem var.
Gorselin, seslendirmede anlatilan olayi ekranda GERCEKTEN gosterip gostermedigini degerlendir.
- puan (0-10): 10 = anlatilan olay birebir gorunuyor. 5 = konu benzer ama olay/nesne/zombi/mekan eksik. 0-3 = alakasiz ya da baska bir olay.
- tutarli: kahraman REFERANS gorseldeki kisiyle ayni mi (kafa, sapka/sac, kiyafet renkleri)? Karede kahraman yoksa true.
- duzeltme: puan 7'nin altindaysa, gorselde EKSIK olani duzeltecek kisa INGILIZCE ifade (ornek: 'three grey zombies pounding on the wooden door'); degilse "".
SADECE su JSON'u dondur: {"sonuclar":[{"no":1,"puan":8,"tutarli":true,"duzeltme":""}]}"""


def _istek(parcalar, deneme=6):
    """Gemini (gorsel + metin). Model yogun/kotasi doluysa siradaki modele gecer. Olmazsa None."""
    import zombi_icerik as zi
    if not _modeller:
        _modeller.extend(zi.model_listesi())
    govde = {"contents": [{"parts": parcalar}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}
    for i in range(deneme):
        m = _modeller[i % len(_modeller)]
        try:
            r = requests.post(f"{BASE}/models/{m}:generateContent", params={"key": GK}, json=govde, timeout=120)
            if r.status_code in (404, 429, 500, 503):
                log(f"   [kalite] {m}: HTTP {r.status_code}, siradaki model"); time.sleep(min(6 * (i + 1), 40)); continue
            r.raise_for_status()
            t = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(re.sub(r"^```(?:json)?|```$", "", t.strip(), flags=re.M).strip())
        except requests.exceptions.Timeout:
            log(f"   [kalite] {m}: zaman asimi")
        except Exception as e:
            log(f"   [kalite] {m}: {str(e)[:100]}"); time.sleep(5)
    return None


def _kucuk(yol):
    im = Image.open(yol).convert("RGB"); im.thumbnail((512, 512))
    b = io.BytesIO(); im.save(b, "JPEG", quality=75)
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}


def anlam_kontrol(cz, s, nolar, puanlar):
    """Gemini ile gorsel-cumle karsilastirmasi. puanlar[no] = {puan, tutarli, duzeltme}. Donus: degerlendirilen cekim sayisi."""
    if KURU or not GK or not nolar:
        return 0
    hero = s["kahraman"]
    ref = next((c for c in cz if hero["ad"] in (c.get("karakterler") or []) and c.get("kamera") in ("yakin", "orta", "omuz", "alt")), cz[0])
    hedef = [c for c in cz if c["no"] in nolar]
    yapilan = 0
    for i in range(0, len(hedef), 6):
        grup = hedef[i:i + 6]
        parcalar = [{"text": TALIMAT}, {"text": f"REFERANS KAHRAMAN ({hero['ad']}): {hero['gorunum']}"}, _kucuk(OUT / "gorseller" / ref["gorsel"])]
        for c in grup:
            parcalar.append({"text": f"GORSEL NO {c['no']} | Seslendirme: {c['metin']} | Planlanan eylem: {c.get('eylem')}"})
            parcalar.append(_kucuk(OUT / "gorseller" / c["gorsel"]))
        j = _istek(parcalar)
        if j is None:
            log("[kalite] Gemini gorsel kontrolu yapamadi (kota/yogunluk), kalan cekimler anlam kontrolunden gecmedi")
            break
        for x in (j.get("sonuclar") if isinstance(j, dict) else j) or []:
            try:
                no = int(x.get("no")); puanlar[no] = {"puan": float(x.get("puan")), "tutarli": x.get("tutarli") is not False, "duzeltme": str(x.get("duzeltme") or "")[:200]}
                yapilan += 1
            except (TypeError, ValueError, AttributeError):
                pass
        time.sleep(4)
    return yapilan


def kopyalar(cz):
    """Birbirine cok benzeyen gorseller: {sonraki_cekim_no: onceki_cekim_no}"""
    esik, h, out = int(CFG.get("kopya_esik", 12)), {}, {}
    for c in cz:
        try:
            h[c["no"]] = c["hash"] = gorsel_uret.dosya_hash(OUT / "gorseller" / c["gorsel"])
        except Exception:
            continue
    for c in cz:
        for p in cz[:c["no"] - 1]:
            if c["no"] in h and p["no"] in h and gorsel_uret.uzaklik(h[c["no"]], h[p["no"]]) <= esik:
                out[c["no"]] = p["no"]; break
    return out


def zamanlama(cz):
    """Ses-gorsel zaman uyumu (gorsel uretmeden once yapilabilen kontroller). Donus: sorun metinleri listesi"""
    sorun, ses_s = [], sure(OUT / "ses.wav")
    toplam = sum(c["sure"] for c in cz)
    if abs(toplam - ses_s) > 0.6:
        sorun.append(f"cekim sureleri toplami {toplam:.1f} sn, ses {ses_s:.1f} sn")
    t = 0.0
    for c in cz:
        if abs(c["bas"] - t) > 0.05:
            sorun.append(f"cekim {c['no']} baslangici {c['bas']} sn, olmasi gereken {t:.2f} sn")
        if c["sure"] < 0.8:
            sorun.append(f"cekim {c['no']} cok kisa ({c['sure']} sn)")
        if not (OUT / "gorseller" / c["gorsel"]).exists():
            sorun.append(f"cekim {c['no']} gorseli yok")
        t += c["sure"]
    return sorun


def video_zamani():
    v, a = sure(OUT / "video.mp4"), sure(OUT / "ses.wav")
    srt = (OUT / "altyazi.srt").read_text(encoding="utf-8") if (OUT / "altyazi.srt").exists() else ""
    z = re.findall(r"--> (\d+):(\d+):(\d+),(\d+)", srt)
    son_alt = (int(z[-1][0]) * 3600 + int(z[-1][1]) * 60 + int(z[-1][2]) + int(z[-1][3]) / 1000) if z else a
    return v, a, son_alt


def kontrol():
    s = oku(OUT / "senaryo.json", None)
    cz = storyboard.cizelge_oku()
    if not cz:
        log("[kalite] cizelge yok (eski akis), kontrol atlandi"); return
    esik, tur_max, engel = float(CFG.get("kk_esik", 6)), int(CFG.get("kk_tur", 2)), float(CFG.get("kk_engel_orani", 0.35))
    puanlar, rapor, degisti, anlam_yapildi, hedef = {}, {"cekim": len(cz), "turlar": []}, False, 0, {c["no"] for c in cz}
    sorun = {}
    for tur in range(tur_max + 1):
        zs = zamanlama(cz)
        anlam_yapildi += anlam_kontrol(cz, s, hedef, puanlar)
        kopya = kopyalar(cz)
        sorun = {}
        for c in cz:
            n = []
            if c.get("yedek"):
                n.append("gorsel uretilememisti (gecici yedek)")
            if c["no"] in kopya:
                n.append(f"cekim {kopya[c['no']]} ile ayni/cok benzer gorsel")
            p = puanlar.get(c["no"])
            if p and p["puan"] < esik:
                n.append(f"anlatilan olayi gostermiyor (puan {p['puan']:.0f}/10)")
            if p and not p["tutarli"] and c.get("kamera") != "pov":
                n.append("kahraman referansla tutarsiz")
            if n:
                sorun[c["no"]] = n
        for c in cz:
            if c["no"] in puanlar:
                c["puan"] = puanlar[c["no"]]["puan"]
        rapor["turlar"].append({"tur": tur, "zaman_sorunlari": zs, "sorunlu_cekim": len(sorun), "detay": {str(k): v for k, v in sorun.items()}})
        log(f"[kalite] tur {tur}: {len(cz)} cekim | zaman sorunu {len(zs)} | sorunlu gorsel {len(sorun)} (anlam kontrolu: {anlam_yapildi} cekim degerlendirildi)")
        if not sorun or tur == tur_max:
            break
        hedef = set()
        storyboard.cizelge_yaz(cz)  # guncel hash'ler: yeniden uretilen gorsel baskalariyla karsilastirilir
        for no, nedenler in sorun.items():
            c, p = cz[no - 1], puanlar.get(no) or {}
            ek = "; ".join(x for x in (f"must clearly show: {p['duzeltme']}" if p.get("duzeltme") else "",
                                       f"the {s['kahraman']['ad']} hero must look exactly like: {s['kahraman']['gorunum']}" if not p.get("tutarli", True) else "") if x)
            log(f"   cekim {no} yeniden uretiliyor: {'; '.join(nedenler)}")
            if gorsel_uret.yeniden_uret(c, tur + 1, ek):
                hedef.add(no); puanlar.pop(no, None); c["ek"] = ek
        if not hedef:
            break
        degisti = True
        storyboard.cizelge_yaz(cz)
    if degisti:
        storyboard.cizelge_yaz(cz); gorsel_uret.sahne_gorselleri_yaz(cz)
        log("[kalite] duzeltilen gorsellerle video yeniden birlestiriliyor")
        video_yap.uret()
    v, a, alt = video_zamani()
    zaman_ok = abs(v - a) <= 1.0 and abs(alt - a) <= 1.5
    ort = sum(x["puan"] for x in puanlar.values()) / len(puanlar) if puanlar else None
    oran = len(sorun) / len(cz)
    rapor.update({"video_sn": round(v, 2), "ses_sn": round(a, 2), "son_altyazi_sn": round(alt, 2), "zaman_ok": zaman_ok,
                  "anlam_kontrolu_yapilan_cekim": len(puanlar), "ortalama_puan": round(ort, 2) if ort is not None else None,
                  "kalan_sorunlu_cekim": sorted(sorun), "kamera_dagilimi": {k: sum(1 for c in cz if c.get("kamera") == k) for k in sorted({c.get("kamera") for c in cz if c.get("kamera")})}})
    yaz(OUT / "kalite_raporu.json", rapor)
    log(f"[kalite] SONUC: video {v:.1f} sn / ses {a:.1f} sn ({'uyumlu' if zaman_ok else 'FARKLI'}) | ortalama puan {ort if ort is None else round(ort, 1)} | kalan sorunlu gorsel {len(sorun)}/{len(cz)}")
    if not zaman_ok and abs(v - a) > 3:
        raise SystemExit(f"Kalite kontrol: video ({v:.1f} sn) ile ses ({a:.1f} sn) suresi uyusmuyor, YUKLENMEDI.")
    if oran > engel:
        raise SystemExit(f"Kalite kontrol: {len(sorun)}/{len(cz)} gorsel hala sorunlu (esik %{int(engel * 100)}), YUKLENMEDI. Rapor: kalite_raporu.json")
