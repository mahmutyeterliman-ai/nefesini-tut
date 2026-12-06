"""Kapi kontrolu: uretime baslamadan once calisir (sadece standart kutuphane).
Bugun zaten video yuklendiyse ya da yayin penceresi (20:00-22:00) kacirildiysa uretimi baslatmaz.
GitHub Actions'a DEVAM=evet/hayir yazar."""
from ortak import *

yukle = os.environ.get("YUKLE", "hayir") == "evet"
zorla = os.environ.get("ZORLA", "hayir") == "evet"
devam, neden = "evet", "uretim baslayacak"

if yukle and not zorla:
    haf = oku(HAFIZA, {})
    bugun = simdi().date().isoformat()
    if haf.get("son_yayin_gunu") == bugun:
        devam, neden = "hayir", f"bugun ({bugun}) icin video zaten yuklendi/planlandi"
    else:
        mod, _ = yayin_karari(ek_dk=int(CFG["uretim_tahmin_dk"]))
        if mod == "atla":
            devam, neden = "hayir", (f"yayin penceresi ({CFG['yayin_saati']}:00-{CFG['son_saat']}:00) kacirilir "
                                     f"(simdi {simdi():%H:%M}, uretim ~{CFG['uretim_tahmin_dk']} dk) -> bugun atlandi")

log(f"[kapi] simdi {simdi():%Y-%m-%d %H:%M} TR | karar: {devam} | {neden}")
if os.environ.get("GITHUB_ENV"):
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.write(f"DEVAM={devam}\n")
