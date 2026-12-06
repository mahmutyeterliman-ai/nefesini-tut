"""Storyboard: seslendirmedeki HER CUMLE icin ayri bir gorsel (mekan + kamera + eylem) planlar; ses sureleriyle
birlestirip KESIN zaman cizelgesi (cizelge.json) uretir. Boylece ekranda, o an okunan cumlenin anlattigi olay gorunur.
  uret()         -> cikti/storyboard.json  (Gemini; olmazsa anahtar-kelime tabanli yedek plan)
  cizelge_yap()  -> cikti/cizelge.json     (ses bittikten sonra: cumle sureleri + gorsel plani; cok kisa cekimler birlestirilir)
  cizelge_oku() / cizelge_yaz() / sahne_cekimleri()  -> diger moduller icin yardimcilar"""
import re, time
from ortak import *
from ses import cumlelere_bol

KAMERA = {
    "yakin": "extreme close-up of the face, emotion clearly readable",
    "genis": "wide establishing shot showing the whole place",
    "pov": "first-person POV shot through the hero's eyes, only his hands visible in the foreground, his face NOT visible",
    "omuz": "over-the-shoulder shot from behind the hero",
    "alt": "dramatic low-angle shot looking up",
    "ust": "high-angle top-down shot looking down on the scene",
    "orta": "medium shot, characters from the waist up",
    "detay": "close-up detail shot of the important object",
    "takip": "dynamic side tracking shot of running, speed lines",
}
DONGU = ["genis", "orta", "yakin", "omuz", "pov", "alt", "takip", "detay", "ust"]

# (regex [sade Turkce, ascii], eylem [Ingilizce], kamera, zombi) -- Gemini calismazsa yedek plan bunlardan kurulur
YEDEK_KURALLAR = [
    (r"yuklen|darbe|sars|saldir|vurmaya|kapiy\w* (kir|zorla)", "male grey-green zombies pounding and slamming against a heavy wooden door, the door shaking and cracking, splinters flying", "genis", True),
    (r"barikat|masa|dolap|surukle|ittir|canta|esya", "the hero dragging a heavy table across the floor to block the door as a barricade, straining", "orta", False),
    (r"pencere", "the hero climbing through an open window, one leg over the sill, looking back in fear", "omuz", False),
    (r"\batla|\bsicra", "the hero leaping through the air, arms spread, jumping away from danger", "takip", False),
    (r"deniz|sahil|dalga|kiyi|iskele|yuzm", "dark sea with big waves and a rocky shore, the hero at the water's edge", "genis", False),
    (r"\bkos|\bkac|firar|arka kapi", "the hero running away at full speed, motion lines, zombies chasing far behind", "takip", True),
    (r"sakla|gizlen|sessiz|nefes", "the hero crouching hidden behind furniture, hand over mouth, peeking out", "orta", False),
    (r"orman|agac|patika", "the hero walking through a dark misty forest between tall trees", "genis", False),
    (r"zombi|yuruyen|olu|surusu|kalabalik", "a horde of male grey-green zombies shambling forward with arms stretched out", "genis", True),
    (r"yarali|\byara|\bkan\b|agri|bandaj", "the hero holding his bandaged arm, face twisted in pain", "yakin", False),
    (r"yemek|su |susuz|konserve|ac |aclik|erzak", "the hero holding an almost empty water bottle and a small can of food, hungry tired face", "detay", False),
    (r"fener|isik|karanlik|gece|elektrik", "the hero sweeping a flashlight beam through a dark room", "pov", False),
    (r"radyo|telsiz|telefon|sinyal|cagri", "the hero holding a crackling radio close to his ear, listening hopefully", "yakin", False),
    (r"\bbak|gordu|fark|duydu|\bses", "the hero looking at something terrifying off-screen, wide eyes", "pov", False),
    (r"kork|titr|ter |kalbi|panik", "extreme close-up of the hero's terrified face with sweat drops", "yakin", False),
    (r"umut|kurtul|sabah|gun dogd|hayatta", "the hero smiling tiredly at the sunrise, relief on his face", "orta", False),
    (r"kapi", "a closed wooden door in a dim room, the hero standing next to it listening", "orta", False),
]


def _sade(t):
    return re.sub(r"[^a-z0-9 ]", " ", (t or "").translate(str.maketrans("çğıöşüİâîÇĞÖŞÜÂÎ", "cgiosuiaicgosuai")).lower()) + " "


def cumleler(s):
    """Senaryodaki tum seslendirme cumleleri (ses.py ile AYNI bolme fonksiyonu: sure eslesmesi garanti)."""
    out = []
    for i, sh in enumerate(s["sahneler"], 1):
        for j, c in enumerate(cumlelere_bol(sh["anlatim"])):
            out.append({"no": len(out) + 1, "sahne": i, "j": j, "metin": c})
    return out


def yedek_plan(s, cl):
    """Gemini yoksa: cumledeki anahtar kelimelerden eylem/kamera cikarir. {cumle_no: plan}"""
    kar = {k["ad"] for k in (s.get("karakterler") or [])}
    out = {}
    for c in cl:
        sh = s["sahneler"][c["sahne"] - 1]
        t = _sade(c["metin"])
        esl = [k for k in YEDEK_KURALLAR if re.search(k[0], t)][:2]
        eylem = " while ".join(k[1] for k in esl) if esl else (sh.get("gorsel") or "the hero in the middle of the story")[:240]
        kam = esl[0][2] if esl else DONGU[(c["no"] - 1) % len(DONGU)]
        out[c["no"]] = {"eylem": eylem, "mekan": (s.get("mekan") or "")[:100], "kamera": kam,
                        "karakterler": [a for a in (sh.get("karakterler") or []) if a in kar] or [s["kahraman"]["ad"]],
                        "zombi": any(k[3] for k in esl) or "zombi" in t, "esya": ""}
    return out


def _gemini_plan(s, cl):
    """Cumleleri sahne gruplari halinde Gemini'ye verir. {cumle_no: plan}. Eksik/hatali donenler yedek planla doldurulur."""
    import zombi_icerik as zi
    kar = s.get("karakterler") or []
    adlar = {k["ad"] for k in kar}
    yedek = yedek_plan(s, cl)
    gruplar, g = [], []
    for c in cl:
        if len(g) >= 14 and c["j"] == 0:
            gruplar.append(g); g = []
        g.append(c)
    if g:
        gruplar.append(g)
    sonuc, onceki = {}, "(videonun basi)"
    for gi, grup in enumerate(gruplar, 1):
        satirlar = "\n".join(f"{c['no']}| sahne {c['sahne']} | {c['metin']}" for c in grup)
        ipucu = "\n".join(f"sahne {i}: {(s['sahneler'][i - 1].get('gorsel') or '')[:220]}" for i in sorted({c['sahne'] for c in grup}))
        p = f"""Sen bir cizgi film STORYBOARD sanatcisisin. Asagida bir zombi hayatta kalma videosunun SESLENDIRME cumleleri var. Her cumle icin, o cumle okunurken ekranda gorunecek TEK bir kareyi planla.
EN ONEMLI KURAL: Gorsel, cumlede anlatilan olayi BIREBIR gostermeli. Ornekler:
- 'Zombiler kapiya yuklenmeye basladi.' -> zombilerin bir kapiya yuklendigi, kapinin sarsildigi kare.
- 'Karakter masayi kapinin onune cekerek barikat kurdu.' -> karakterin masayi surukleyip kapiyi kapattigi kare.
- 'Karakter arka kapidan kacmaya karar verdi.' -> karakterin arka kapidan disari kostugu kare.
- 'Denize atlayarak zombilerden kurtulmaya calisti.' -> karakterin havada denize dogru atladigi, arkada zombilerin kaldigi kare.
Video: {s.get('baslik')} | Ana mekan: {s.get('mekan')}
Karakterler: {', '.join(k['ad'] for k in kar)} (kahraman: {s['kahraman']['ad']})
Sahne ipuclari (genel baglam, cumle bundan farkli bir an olabilir):
{ipucu}
Bir onceki cekim: {onceki}
Kurallar:
- GORSEL GUVENLIGI (cok onemli, gorsel uretici bu kelimelere takiliyor): 'eylem', 'mekan' ve 'esya' alanlarinda KAN, YARA, KESIK, CESET, OLU BEDEN, ISIRIK, KOPMUS UZUV, ic organ, silahla siddet, iskence gibi seyler ASLA yazma. Zombiler isirmaz, parcalamaz, kimseyi yaralamaz; sadece yaklasir, kapiyi zorlar, kovalar, uzanir. Cumle siddet iceriyorsa bile kareyi korkmus yuz ifadesi, golge, siluet, karanlik, mesafe ve kapali kapi gibi dolayli yollarla goster. Korkuyu ISIK ve ATMOSFERLE ver, gore ile degil. Karakter yaralandiysa sadece yorgun/aci ceken yuz ifadesini goster, yarayi ya da kani gosterme.
- 'eylem': INGILIZCE, tek karenin somut tarifi: kim ne yapiyor, hangi nesne nerede, zombiler kac tane ve nerede, yuz ifadesi. En fazla 35 kelime. Karakterin kiyafetini/gorunumunu YAZMA.
- Her cumle bir oncekinden FARKLI bir an olsun, ayni kareyi tekrar etme. Cumle ic ses/dusunce/soru ise karakterin o anki yuz ifadesini ya da baktigi seyi goster.
- 'mekan': INGILIZCE kisa mekan tarifi (ornek: 'dim apartment hallway', 'rocky beach at night'). Hikaye baska yere gectiyse mekan degissin; ayni yerdeysek ayni mekani AYNEN yaz.
- 'kamera': sadece su kodlardan biri: yakin (yuz yakin plan), genis (genis aci), pov (karakterin gozunden), omuz (omuz ustu), alt (alt aci), ust (kus bakisi), orta (orta plan), detay (nesne yakin plani), takip (kosu/kacis takibi). Ardisik cumlelerde ayni kamerayi kullanma.
- 'karakterler': karede gorunen karakter adlari (sadece listeden). 'zombi': karede zombi varsa true. 'esya': INGILIZCE, karakterin elindeki onemli esya (yoksa ""). Yara, kan ya da sakatlik yazma.
Cumleler (no| sahne | metin):
{satirlar}
SADECE su JSON'u dondur: {{"cekimler":[{{"no":1,"mekan":"","kamera":"orta","eylem":"","karakterler":[""],"zombi":false,"esya":""}}]}}"""
        try:
            j = zi._normalize(zi.gemini(p, deneme=5), "cekimler")
            liste = [x for x in (j.get("cekimler") or []) if isinstance(x, dict)]
        except (Exception, SystemExit) as e:
            log(f"[storyboard] grup {gi}/{len(gruplar)} Gemini basarisiz, yedek plan: {str(e)[:120]}")
            liste = []
        gelen = {}
        for x in liste:
            try:
                gelen[int(x.get("no"))] = x
            except (TypeError, ValueError):
                pass
        for c in grup:
            x, v = gelen.get(c["no"]), yedek[c["no"]]
            if not x or len(str(x.get("eylem") or "").split()) < 3:
                continue
            kam = str(x.get("kamera") or "").strip().lower()
            sonuc[c["no"]] = {"eylem": str(x["eylem"]).strip()[:300], "mekan": str(x.get("mekan") or v["mekan"]).strip()[:120],
                              "kamera": kam if kam in KAMERA else v["kamera"],
                              "karakterler": [a for a in (x.get("karakterler") or []) if a in adlar] or v["karakterler"],
                              "zombi": bool(x.get("zombi")), "esya": str(x.get("esya") or "").strip()[:120]}
        if grup[-1]["no"] in sonuc:
            son = sonuc[grup[-1]["no"]]; onceki = f"{son['mekan']} | {son['eylem']}"
        log(f"[storyboard] grup {gi}/{len(gruplar)}: {sum(1 for c in grup if c['no'] in sonuc)}/{len(grup)} cumle planlandi")
        time.sleep(5)
    return sonuc


def _cesitlendir(plan):
    """Ardisik cekimlerde ayni kamera olmasin."""
    for i in range(1, len(plan)):
        son = [p["kamera"] for p in plan[max(0, i - 3):i]]
        if plan[i]["kamera"] == plan[i - 1]["kamera"]:
            plan[i]["kamera"] = next((k for k in DONGU if k not in son), DONGU[i % len(DONGU)])


def uret():
    s = oku(OUT / "senaryo.json", None)
    cl = cumleler(s)
    plan = {}
    if not KURU:
        try:
            plan = _gemini_plan(s, cl)
        except (Exception, SystemExit) as e:
            log("[storyboard] Gemini planlayamadi, tamami yedek plan:", str(e)[:150])
    yedek = yedek_plan(s, cl)
    out = [{**c, **(plan.get(c["no"]) or yedek[c["no"]]), "kaynak": "gemini" if c["no"] in plan else "yedek"} for c in cl]
    _cesitlendir(out)
    yaz(OUT / "storyboard.json", {"cumleler": out})
    log(f"[storyboard] {len(out)} cumle -> {len(out)} gorsel plani ({sum(1 for o in out if o['kaynak'] == 'gemini')} Gemini, {sum(1 for o in out if o['kaynak'] != 'gemini')} yedek)")


# ---------------- zaman cizelgesi ----------------
def _bir(a, b):
    """a ve b (ardisik, ayni sahne) tek cekim olur; gorsel plani UZUN olanda kalir."""
    uzun = b if b["sure"] > a["sure"] else a
    r = dict(a)
    for k in ("mekan", "kamera", "eylem", "karakterler", "zombi", "esya", "kaynak"):
        r[k] = uzun.get(k)
    r["sure"] = a["sure"] + b["sure"]; r["metin"] = f"{a['metin']} {b['metin']}"; r["cumleler"] = a["cumleler"] + b["cumleler"]
    return r


def cizelge_yap():
    """Ses uretildikten sonra cagrilir. Cumle sureleri + storyboard -> cekim listesi (her cekim: bas, sure, metin, plan, gorsel dosyasi)."""
    s = oku(OUT / "senaryo.json", None)
    sb = (oku(OUT / "storyboard.json", None) or {}).get("cumleler")
    cs = oku(OUT / "cumle_sureler.json", None)
    sureler = oku(OUT / "sureler.json", None)
    if not sb:
        cl = cumleler(s); yp = yedek_plan(s, cl); sb = [{**c, **yp[c["no"]], "kaynak": "yedek"} for c in cl]
    if cs and len(cs) == len(sb) and all(a["sahne"] == b["sahne"] for a, b in zip(cs, sb)):
        ham = [{**b, "sure": float(a["sure"]), "cumleler": [b["no"]]} for a, b in zip(cs, sb)]
    else:  # cumle sureleri yok/uyumsuz: sahne basina tek cekim (eski davranis)
        log("[cizelge] cumle sureleri bulunamadi/uyusmadi -> sahne bazli cekimler")
        ham = []
        for i, d in enumerate(sureler, 1):
            ilk = next(b for b in sb if b["sahne"] == i)
            ham.append({**ilk, "metin": s["sahneler"][i - 1]["anlatim"], "sure": float(d), "cumleler": [b["no"] for b in sb if b["sahne"] == i]})
    min_sn, butce = float(CFG.get("min_cekim_sn", 1.6)), int(CFG.get("gorsel_butce", 170))
    out, i = [], 0
    while i < len(ham):  # 1) cok kisa cekimleri komsu cumleyle birlestir (ayni sahne icinde)
        h = ham[i]
        if h["sure"] < min_sn:
            if out and out[-1]["sahne"] == h["sahne"]:
                out[-1] = _bir(out[-1], h); i += 1; continue
            if i + 1 < len(ham) and ham[i + 1]["sahne"] == h["sahne"]:
                ham[i + 1] = _bir(h, ham[i + 1]); i += 1; continue
        out.append(h); i += 1
    while len(out) > butce:  # 2) gorsel butcesi asildiysa en kisa komsu ciftleri birlestir
        adaylar = [(out[j - 1]["sure"] + out[j]["sure"], j) for j in range(1, len(out)) if out[j]["sahne"] == out[j - 1]["sahne"]]
        if not adaylar:
            break
        _, j = min(adaylar)
        out[j - 1:j + 1] = [_bir(out[j - 1], out[j])]
    t = 0.0
    for k, h in enumerate(out, 1):
        h["no"] = k; h["bas"] = round(t, 3); h["gorsel"] = f"c_{k:03d}.jpg"; t += h["sure"]
        h["sure"] = round(h["sure"], 3)
    cizelge_yaz(out)
    log(f"[cizelge] {len(ham)} cumle -> {len(out)} cekim, toplam {t:.1f} sn (ort. cekim {t / max(1, len(out)):.1f} sn)")
    return out


def cizelge_yaz(cz):
    yaz(OUT / "cizelge.json", {"cekimler": cz, "toplam": round(sum(c["sure"] for c in cz), 3)})


def cizelge_oku():
    j = oku(OUT / "cizelge.json", None)
    return (j or {}).get("cekimler") or None


def sahne_cekimleri(cz, i):
    return [c for c in (cz or []) if c["sahne"] == i]
