"""Shorts tanitim videosu: uzun video yuklendikten sonra, o videonun en carpici (finali bozmayan) sahnelerinden
15-20 saniyelik DIKEY (1080x1920) bir tanitim uretir. Ekranda kanca yazisi, buyuk altyazi ve 'TAM VIDEO KANALDA' kapanisi olur.
Goruntu cekim bazlidir: her cumle icin o cumlenin kendi gorseli gosterilir (ses-goruntu uyumu)."""
import math, shutil
from PIL import Image, ImageFilter
from ortak import *
import zombi_icerik, storyboard

FPS, SW, SH = 25, 1080, 1920
HEDEF_MIN, HEDEF_MAX = 15.0, 20.0
YOGUNLUK = {"korku": 3, "gerilim": 3, "heyecan": 3, "saskinlik": 3, "huzun": 2, "kararlilik": 1, "umut": 1, "espri": 1, "sakin": 0}


def baslangiclar(sureler):
    t, out = 0.0, []
    for d in sureler:
        out.append(t); t += d
    return out


def sec_yedek(s, sureler):
    """Gemini yoksa: en yogun duygulu sahneler (finale yakin olanlar elenir, spoiler olmasin)."""
    n = len(s["sahneler"])
    aday = [(YOGUNLUK.get(sh.get("duygu"), 0) + (0.5 if len(sh["anlatim"]) > 60 else 0), i + 1)
            for i, sh in enumerate(s["sahneler"]) if i < max(2, int(n * 0.85))]
    aday.sort(key=lambda x: (-x[0], x[1]))
    secim = []
    for _, i in aday:
        if all(abs(i - j) > 1 for j in secim):
            secim.append(i)
        if len(secim) == 3:
            break
    return {"secimler": secim, "kanca": "30 GÜN HAYATTA KAL", "baslik": s["baslik"][:70],
            "aciklama": "Zombi salgınında 30 gün hayatta kalabilir misin? Sen olsan ne yapardın? Yorumlara yaz!", "etiketler": s.get("etiketler") or []}


def sec_gemini(s):
    satirlar = "\n".join(f"{i}|gun {sh.get('gun')}|{sh.get('duygu')}|{' '.join(sh['anlatim'].split()[:14])}" for i, sh in enumerate(s["sahneler"], 1))
    p = f"""Asagida bir zombi hayatta kalma videosunun sahneleri var (no|gun|duygu|metin). Videonun basligi: {s['baslik']}
Bu videoyu tanitan 15-20 saniyelik YouTube SHORTS icin EN DIKKAT CEKICI 3 sahne sec (her biri ~8-10 sn). Kurallar: en carpici/gerilimli/merak uyandiran sahne ILK sirada olsun; videonun finalini ve sonunu SPOILER verme (son %15'ten secme); sahneler birbirinden uzak olsun.
{satirlar}
SADECE su JSON'u dondur: {{"secimler":[no,no,no],"kanca":"ekranin ustunde ilk saniyelerde gorunen yazi, en fazla 5 kelime, BUYUK HARF, merak uyandirici","baslik":"en fazla 70 karakter, cok dikkat cekici Shorts basligi (#Shorts yazma)","aciklama":"1-2 cumle, merak uyandirici + yorum cagrisi","etiketler":["8-12 etiket"]}}"""
    return zombi_icerik._normalize(zombi_icerik.gemini(p, deneme=3))


def planla(s, sureler):
    try:
        if KURU:
            raise RuntimeError("kuru")
        g = sec_gemini(s)
        n = len(sureler)
        sec = []
        for x in g.get("secimler") or []:
            try:
                x = int(x)
            except (TypeError, ValueError):
                continue
            if 1 <= x <= n and x not in sec:
                sec.append(x)
        if len(sec) < 2 or not g.get("baslik"):
            raise RuntimeError("gecersiz secim")
        g["secimler"] = sec
        return g
    except (Exception, SystemExit) as e:
        if not KURU:
            log("[shorts] Gemini secimi olmadi, yedek secim kullaniliyor:", str(e)[:100])
        return sec_yedek(s, sureler)


def parcala(secimler, sureler):
    """Secilen sahnelerden toplam 15-20 sn tutacak (sahne_no, sure) listesi."""
    out, toplam = [], 0.0
    for i in secimler:
        d = sureler[i - 1]
        if toplam + d > HEDEF_MAX:
            if toplam >= HEDEF_MIN:
                break
            d = HEDEF_MAX - toplam
        out.append((i, d)); toplam += d
        if toplam >= HEDEF_MIN:
            break
    return out


def dikey_kare(src, dst):
    """Bulaniklastirilmis arka plan + ortada keskin sahne gorseli (1350x2400, zoompan icin pay birakir)."""
    TW, TH = 1350, 2400
    im = Image.open(src).convert("RGB"); w, h = im.size
    s = max(TW / w, TH / h)
    bg = im.resize((math.ceil(w * s), math.ceil(h * s)), Image.LANCZOS)
    x, y = (bg.width - TW) // 2, (bg.height - TH) // 2
    bg = bg.crop((x, y, x + TW, y + TH)).filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * 0.55))
    fw = TW; fh = round(h * fw / w)
    fg = im.resize((fw, fh), Image.LANCZOS)
    bg.paste(fg, (0, (TH - fh) // 2 - 150))
    bg.save(dst, quality=92)


ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Alt,DejaVu Sans,78,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,2,70,70,330,1
Style: Kanca,DejaVu Sans,88,&H0000CDFF,&H000000FF,&HC8000000,&HC8000000,-1,0,0,0,100,100,0,0,3,18,0,8,60,60,140,1
Style: Son,DejaVu Sans,66,&H00FFFFFF,&H000000FF,&H000000D8,&H000000D8,-1,0,0,0,100,100,0,0,3,16,0,2,60,60,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def zaman(t):
    h, r = divmod(max(0, t), 3600); m, sn = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{int(sn):02d}.{int((sn % 1) * 100):02d}"


def uret():
    s = oku(OUT / "senaryo.json", None); sureler = oku(OUT / "sureler.json", None)
    plan = planla(s, sureler)
    parcalar = parcala(plan["secimler"], sureler)
    bas = baslangiclar(sureler)
    toplam = sum(d for _, d in parcalar)
    log(f"[shorts] sahneler {[i for i, _ in parcalar]}, {toplam:.1f} sn | kanca: {plan.get('kanca')}")
    tmp = OUT / "shorts_tmp"; tmp.mkdir(exist_ok=True)
    klipler, sesler, olaylar, t0 = [], [], [], 0.0
    cz = storyboard.cizelge_oku()  # her cumle/olay icin ayri gorsel: Shorts'ta da goruntu, o an okunan cumleyle ayni olsun
    kare_say, gecen, vk = 0, 0.0, 0
    for k, (i, d) in enumerate(parcalar):
        son = k == len(parcalar) - 1
        wav = tmp / f"a{k}.wav"
        af = f"afade=t=out:st={max(0, d - 0.3):.2f}:d=0.3" if son else "anull"
        calistir(["ffmpeg", "-y", "-ss", f"{bas[i - 1]:.3f}", "-t", f"{d:.3f}", "-i", str(OUT / "ses.wav"), "-af", af,
                  "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
        sesler.append(wav)
        # bu sahnenin cekimleri (gorsel, sure, metin); secilen sure d'yi asmaz
        birim, kalan = [], d
        for c in storyboard.sahne_cekimleri(cz, i):
            dd = min(c["sure"], kalan)
            if dd >= 0.3:
                birim.append((OUT / "gorseller" / c["gorsel"], dd, c["metin"])); kalan -= dd
        if not birim:
            birim = [(OUT / "gorseller" / f"g_{i:03d}.jpg", d, s["sahneler"][i - 1]["anlatim"])]
        elif kalan > 0.05:  # yuvarlama artigi: son cekime eklenir
            y, dd, m = birim[-1]; birim[-1] = (y, dd + kalan, m)
        for yol, dd, metin in birim:
            gecen += dd; N = max(1, round(gecen * FPS) - kare_say); kare_say += N
            dikey_kare(yol, tmp / "kare.jpg")
            z = "min(zoom+0.0007,1.12)" if vk % 2 == 0 else "if(eq(on,1),1.12,max(zoom-0.0007,1.0))"
            klip = tmp / f"v{vk}.mp4"; vk += 1
            calistir(["ffmpeg", "-y", "-i", str(tmp / "kare.jpg"), "-vf",
                      f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={N}:s={SW}x{SH}:fps={FPS},format=yuv420p",
                      "-frames:v", str(N), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-an", str(klip)])
            klipler.append(klip)
            w = metin.split(); gruplar = [w[j:j + 4] for j in range(0, len(w), 4)]
            konus, t = max(0.5, dd - 0.3), t0
            for g in gruplar:
                dg = konus * len(g) / len(w)
                olaylar.append(f"Dialogue: 1,{zaman(t)},{zaman(t + dg)},Alt,,0,0,0,,{' '.join(g)}"); t += dg
            t0 += dd
    kanca = tr_buyuk(plan.get("kanca") or "30 GÜN HAYATTA KAL")
    olaylar.append(f"Dialogue: 2,{zaman(0)},{zaman(min(2.8, toplam))},Kanca,,0,0,0,,{kanca}")
    olaylar.append(f"Dialogue: 2,{zaman(max(0, toplam - 2.4))},{zaman(toplam)},Son,,0,0,0,,TAM VİDEO: {tr_buyuk(CFG['kanal_adi'])}")
    (OUT / "short.ass").write_text(ASS + "\n".join(olaylar) + "\n", encoding="utf-8")
    for ad, liste, cikis in (("v", klipler, "short_v.mp4"), ("a", sesler, "short_a.wav")):
        (tmp / f"{ad}.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in liste), encoding="utf-8")
        calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / f"{ad}.txt"), "-c", "copy", str(OUT / cikis)])
    son_komut = ["ffmpeg", "-y", "-i", "short_v.mp4", "-i", "short_a.wav", "-map", "0:v:0", "-map", "1:a:0", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", "short.mp4"]
    try:
        i_v = son_komut.index("-map"); calistir(son_komut[:i_v] + ["-vf", "ass=short.ass"] + son_komut[i_v:], cwd=str(OUT))
    except RuntimeError as e:
        log("[shorts] altyazi yakilamadi, altyazisiz:", str(e)[-150:]); calistir(son_komut, cwd=str(OUT))
    for f in ("short_v.mp4", "short_a.wav"):
        (OUT / f).unlink(missing_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)
    yaz(OUT / "short.json", {"baslik": plan.get("baslik") or s["baslik"], "aciklama": plan.get("aciklama") or "",
                              "etiketler": plan.get("etiketler") or s.get("etiketler") or []})
    log(f"[shorts] hazir: {sure(OUT / 'short.mp4'):.1f} sn")
