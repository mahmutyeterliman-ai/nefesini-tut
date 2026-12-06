"""Montaj (CEKIM BAZLI): her cumle/olay icin uretilen gorsel, o cumlenin SESTEKI baslangic-bitis anina gore gosterilir
(storyboard.cizelge_yap() -> cizelge.json). Uzun cekimler 3-5 sn'lik kesimlere bolunur (farkli kadraj + hareket).
Sol ustte 'GUN N' rozeti, altta altyazi (tek ASS dosyasi, cumle bazli zamanlama) yakilir; sese hafif ortam sesi (ruzgar/oda gurultusu) karisir."""
import math, shutil
from PIL import Image
from ortak import *
import storyboard

FPS, W, H = 25, 2000, 1125


def kadraj(src, dst, k):
    im = Image.open(src).convert("RGB"); w, h = im.size
    s = max(W / w, H / h); im = im.resize((math.ceil(w * s), math.ceil(h * s)), Image.LANCZOS)
    w, h = im.size
    x = (w - W) // 2; y = (h - H) // 2  # her zaman merkez: ozne (karakter/zombi) ust-alt kirpilmasin
    im.crop((x, y, x + W, y + H)).save(dst, quality=90)


def filtre(k, N, kam=None):
    e = {"genis": 1, "ust": 1, "yakin": 0, "pov": 0, "detay": 0, "takip": 2 + k % 2}.get(kam, k % 4)  # yakin=zoom-in, genis=zoom-out, takip=yana kayma
    if e == 0:
        z, x, y = "min(zoom+0.0009,1.15)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif e == 1:
        z, x, y = "if(eq(on,1),1.15,max(zoom-0.0009,1.0))", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif e == 2:
        z, x, y = "1.12", f"(iw-iw/zoom)*on/{N}", "ih/2-(ih/zoom/2)"
    else:
        z, x, y = "1.12", f"(iw-iw/zoom)*(1-on/{N})", "ih/2-(ih/zoom/2)"
    return f"zoompan=z='{z}':x='{x}':y='{y}':d={N}:s=1920x1080:fps={FPS},format=yuv420p"


def srt_zaman(t):
    t = max(0, t); h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"


def ass_zaman(t):
    t = max(0, t); h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{int((s % 1) * 100):02d}"


ASS_BASLIK = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Alt,DejaVu Sans,54,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,4,0,2,80,80,60,1
Style: Gun,DejaVu Sans,66,&H0000CDFF,&H000000FF,&HC8000000,&HC8000000,-1,0,0,0,100,100,0,0,3,14,0,7,70,70,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def altyazi_yaz(sahneler, sureler, srt_yol, ass_yol, cumle_s=None):
    """Altyazi (SRT + ASS) ve 'GUN N' rozeti (ASS). Ayni gunun ardisik sahneleri tek rozet olur.
    cumle_s varsa altyazi CUMLE sureleriyle zamanlanir (sesle kesin uyum); yoksa eski sahne bazli zamanlama."""
    if cumle_s and abs(sum(c["sure"] for c in cumle_s) - sum(sureler)) < 1.0:
        birimler = [(sahneler[c["sahne"] - 1], c["metin"], c["sure"]) for c in cumle_s]
    else:
        birimler = [(sh, sh["anlatim"], d) for sh, d in zip(sahneler, sureler)]
    srt, ass, t0, n = [], [], 0.0, 1
    gun_basla, gun_son = None, None
    for sh, metin, d in birimler:
        w = metin.split(); parca = [w[i:i + 7] for i in range(0, len(w), 7)]
        toplam, konus, t = len(w), max(0.5, d - 0.3), t0
        for p in parca:
            dd = konus * len(p) / toplam
            srt.append(f"{n}\n{srt_zaman(t)} --> {srt_zaman(t + dd)}\n{' '.join(p)}\n"); n += 1
            ass.append(f"Dialogue: 1,{ass_zaman(t)},{ass_zaman(t + dd)},Alt,,0,0,0,,{' '.join(p)}")
            t += dd
        g = sh.get("gun")
        if g is not None:
            if gun_son != g:
                if gun_son is not None:
                    ass.append(f"Dialogue: 0,{ass_zaman(gun_basla)},{ass_zaman(t0)},Gun,,0,0,0,,GÜN {gun_son}")
                gun_basla, gun_son = t0, g
        t0 += d
    if gun_son is not None:
        ass.append(f"Dialogue: 0,{ass_zaman(gun_basla)},{ass_zaman(t0)},Gun,,0,0,0,,GÜN {gun_son}")
    pathlib.Path(srt_yol).write_text("\n".join(srt), encoding="utf-8")
    pathlib.Path(ass_yol).write_text(ASS_BASLIK + "\n".join(ass) + "\n", encoding="utf-8")


def uret():
    s = oku(OUT / "senaryo.json", None); sahneler = s["sahneler"]
    sureler = oku(OUT / "sureler.json", None)
    cz = storyboard.cizelge_oku()  # her cumle/olay icin: gorsel dosyasi, ses baslangici, suresi, kamera
    if cz:
        birimler = [(OUT / "gorseller" / c["gorsel"], c["sure"], c.get("kamera")) for c in cz]
    else:  # cizelge yoksa (eski akis): sahne bazli
        birimler = [(OUT / "gorseller" / f"g_{i:03d}.jpg", d, None) for i, d in enumerate(sureler, 1)]
    tmp = OUT / "video_tmp"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(exist_ok=True)
    klipler, k, cum, basla = [], 0, 0.0, 0
    kesim = float(CFG["kesim_saniye"])
    for i, (yol, d, kam) in enumerate(birimler, 1):
        n = max(1, round(d / kesim)); parca = d / n
        for j in range(n):
            cum += parca; bitis = round(cum * FPS); N = max(1, bitis - basla); basla = bitis
            kadraj(yol, tmp / "kare.jpg", k)
            klip = tmp / f"k{k:04d}.mp4"
            calistir(["ffmpeg", "-y", "-i", str(tmp / "kare.jpg"), "-vf", filtre(k, N, kam), "-frames:v", str(N),
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-an", str(klip)])
            klipler.append(klip); k += 1
        if i % 10 == 0:
            log(f"[video] cekim {i}/{len(birimler)} ({k} klip)")
    (tmp / "liste.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in klipler), encoding="utf-8")
    sessiz = OUT / "video_sessiz.mp4"
    calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "liste.txt"), "-c", "copy", str(sessiz)])
    altyazi_yaz(sahneler, sureler, OUT / "altyazi.srt", OUT / "altyazi.ass", oku(OUT / "cumle_sureler.json", None))

    fon = float(CFG.get("fon_ses", 0.10))
    v264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"]
    son = ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    LN = "loudnorm=I=-14:TP=-1.5:LRA=11"
    # Denemeler: (aciklama, komut). Biri basarisiz olursa bir sonrakine dusulur (video her halde cikar).
    bed = ["-f", "lavfi", "-i", "anoisesrc=color=brown:amplitude=0.5:sample_rate=44100"]
    fc = f"[2:a]lowpass=f=300,volume={fon}[bed];[1:a][bed]amix=inputs=2:duration=first,{LN}[a]"
    ana = ["ffmpeg", "-y", "-i", "video_sessiz.mp4", "-i", "ses.wav"]
    denemeler = []
    if fon > 0:
        denemeler += [("altyazi + gun rozeti + ortam sesi", ana + bed + ["-filter_complex", fc, "-map", "0:v:0", "-map", "[a]", "-vf", "ass=altyazi.ass", *v264, *son, "-shortest", "video.mp4"]),
                      ("ortam sesi (altyazisiz)", ana + bed + ["-filter_complex", fc, "-map", "0:v:0", "-map", "[a]", *v264, *son, "-shortest", "video.mp4"])]
    denemeler += [("altyazi + gun rozeti", ana + ["-vf", "ass=altyazi.ass", "-map", "0:v:0", "-map", "1:a:0", "-af", LN, *v264, *son, "-shortest", "video.mp4"]),
                  ("sade", ana + ["-map", "0:v:0", "-map", "1:a:0", "-af", LN, "-c:v", "copy", *son, "-shortest", "video.mp4"])]
    for ad, cmd in denemeler:
        try:
            calistir(cmd, cwd=str(OUT)); log(f"[video] birlestirildi: {ad}"); break
        except RuntimeError as e:
            log(f"[video] '{ad}' basarisiz, bir sonraki deneniyor:", str(e)[-200:])
    else:
        raise SystemExit("Video birlestirilemedi.")
    shutil.rmtree(tmp, ignore_errors=True)
    sessiz.unlink(missing_ok=True)
    log(f"[video] hazir: {sure(OUT / 'video.mp4')/60:.1f} dk, {(OUT / 'video.mp4').stat().st_size/1e6:.0f} MB")
