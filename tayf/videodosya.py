# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün dosya işleri: yeri değişen videoları bulup projeye yeniden bağlama, projeyi kullandığı dosyalarla tek klasörde toplama."""
import json
import os
import shutil
from pathlib import Path

import islem
import video
import videodizi
import videogrup

PARCA = 4 << 20  # kopyalarken bir kerede okunan bayt


def dosyalar(p):
    """Projenin medya listesindeki gerçek dosyalar."""
    return [y for y, b in p["medya"].items() if not b.get("dizi") and not b.get("ayar")]


def eksikler(p):
    return [y for y in dosyalar(p) if not Path(y).is_file()]


def uyar_mi(yol, b):
    """Bulunan dosya, projenin tanıdığı videodan kısaysa ya da başka türdense nedeni; uyuyorsa None."""
    if b.get("muzik"):
        return None if Path(yol).suffix.lower() in video.SESLER else "ses dosyası değil"
    try:
        y = videodizi.bilgi(yol, b["fps"]) if b.get("sira") else video.bilgi(yol)
    except (OSError, ValueError) as e:
        return str(e)
    if bool(y.get("resim")) != bool(b.get("resim")):
        return "biri video, öbürü fotoğraf"
    if y["sure"] < b["sure"] - 0.5 and not b.get("resim"):
        return f"projedekinden {b['sure'] - y['sure']:.0f} saniye kısa"
    return None


def ara(klasor, p, yollar, dur=lambda: False, ilerle=lambda klasor: None):
    """Eksik dosyaları adıyla klasörde ve alt klasörlerinde arar; {eski yol: bulunan yol}. Aynı adda birkaç dosya varsa süresi tutan alınır."""
    aranan, adaylar = {}, {}
    for y in yollar:
        aranan.setdefault(adi(y).lower(), []).append(y)
    for kok, alt, adlar in os.walk(klasor):
        if dur():
            break
        ilerle(kok)
        alt[:] = [a for a in alt if not a.startswith(("$", "."))]
        for ad in adlar:
            for y in aranan.get(ad.lower(), ()):
                adaylar.setdefault(y, []).append(str(Path(kok, ad)))
    return {y: f for y, L in adaylar.items() if (f := next((f for f in L if not uyar_mi(f, p["medya"][y])), None))}


def adi(yol):
    return str(yol).replace("\\", "/").rsplit("/", 1)[-1]


def bagla(p, yeni):
    """Yeni yerlerine bağlanmış proje; yeni: {eski yol: yeni yol}. Grupların içi de değişir."""
    return video.proje_coz({**json.loads(json.dumps(p)), "tayf": "video"}, lambda ad: str(yeni.get(ad, ad)))


def kullanilan(p):
    """Zaman çizgisinde, grupların içinde ve çok kamerada geçen medya; projedeki sırasıyla."""
    L = videogrup.hepsi(p["medya"], videogrup.yollari(p))
    return [y for y in p["medya"] if y in L]


def boy(p):
    """Paketlenince tutacağı yer, bayt; bulunamayan dosyalar sayılmaz."""
    return sum(os.path.getsize(f) for y in kullanilan(p) for f in videodizi.yollari(y, p["medya"][y]) if f.is_file())


def _lutlar(p):
    L = [p, *(b["dizi"] for b in p["medya"].values() if b.get("dizi"))]
    return {k["lut"] for q in L for a in ("klipler", "ustler") for k in q[a] if k["lut"]} | {b["renk"]["lut"] for b in p["medya"].values() if b.get("renk", {}).get("lut")}


def paketle(klasor, p, ad, ilerle=lambda i, n: True):
    """Projeyi ve kullandığı dosyaları yeni klasöre kopyalar; özgünler yerinde kalır. Proje dosyasının yolu, vazgeçilirse None.

    Listede duran ama kullanılmayan videolar pakete girmez. Başka bilgisayarda açılınca dosyalar projenin yanından bulunur."""
    klasor, p = Path(klasor), json.loads(json.dumps(p))
    if yok := eksikler({"medya": {y: p["medya"][y] for y in kullanilan(p)}}):
        raise OSError(f"{adi(yok[0])} bulunamadı. Önce Dosya menüsünden kayıp dosyaları bul.")
    p["medya"] = {y: p["medya"][y] for y in kullanilan(p)}
    n, i = max(1, boy(p)), 0
    if shutil.disk_usage(klasor.parent).free < n * 1.02:
        raise OSError(f"Bu diskte yer yok: {n / 1e9:.1f} GB gerekiyor.")
    klasor.mkdir()
    try:
        medya = klasor / video.PAKET
        medya.mkdir()
        yeni, alinmis = {}, set()
        for y in dosyalar(p):
            f, j = Path(y), 1
            dizi = videodizi.yollari(y, p["medya"][y])
            hedef = medya / f.name if len(dizi) < 2 else medya / f.stem / f.name  # dizinin resimleri kendi klasöründe
            while str(hedef.relative_to(medya)).lower() in alinmis:
                j += 1
                hedef = medya / f"{f.stem} ({j}){f.suffix}" if len(dizi) < 2 else medya / f"{f.stem} ({j})" / f.name
            alinmis.add(str(hedef.relative_to(medya)).lower())
            hedef.parent.mkdir(exist_ok=True)
            for f in dizi:
                with open(f, "rb") as a, open(hedef.parent / f.name if len(dizi) > 1 else hedef, "wb") as b:
                    while x := a.read(PARCA):
                        b.write(x)
                        i += len(x)
                        if not ilerle(min(i, n), n):
                            raise video._Vazgecildi
                    yazilan = b.name
                shutil.copystat(f, yazilan)
            yeni[y] = str(hedef)
        for ad_ in _lutlar(p):
            if islem.LUT_KLASOR and (islem.LUT_KLASOR / ad_).is_file():
                shutil.copy2(islem.LUT_KLASOR / ad_, medya / ad_)
        yol = klasor / f"{ad}{video.UZANTI}"
        video.proje_yaz(yol, bagla(p, yeni))
        return yol
    except video._Vazgecildi:  # açık dosyalar artık kapandı
        shutil.rmtree(klasor, ignore_errors=True)
        return None
    except BaseException:
        shutil.rmtree(klasor, ignore_errors=True)
        raise
