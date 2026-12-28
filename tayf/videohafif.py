# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ağır videonun önizlemede kullanılan küçük kopyası. Dışa aktarma her zaman özgün dosyayı okur.

Kopyalar özgün dosyanın yeri, boyu ve tarihiyle adlanır; dosya değişince yenisi yapılır. Klasör SINIR'ı aşınca en eski kullanılan silinir."""
import hashlib
import os
import sys
from pathlib import Path

KISA = 540  # kopyanın kısa kenarı
AGIR = 1920 * 1080 * 61  # saniyede bundan çok pikseli olan videonun kopyası hazırlanır
SINIR = 5 * 1024 ** 3


def agir(b):
    return not any(b.get(a) for a in ("resim", "muzik", "ayar", "sira")) and b["en"] * b["boy"] * b["fps"] > AGIR


def yeri(klasor, yol):
    s = os.stat(yol)
    return Path(klasor) / f"{hashlib.sha1(f'{Path(yol).resolve()}|{s.st_size}|{s.st_mtime_ns}'.encode()).hexdigest()[:20]}.mp4"


def bilgisi(b):
    """Kopyanın medya kaydı: yatırılmış videonun kopyası dik yazılır."""
    o = min(1, KISA / min(b["en"], b["boy"]))
    en, boy = (max(64, round(x * o / 2) * 2) for x in (b["en"], b["boy"]))
    return {**b, "en": en, "boy": boy, "donus": 0, "fps": min(b["fps"], 60)}


def hazirla(klasor, yol, b, ilerle=lambda o: True):
    """(kopyanın yolu, medya kaydı); hazırsa yalnız bulur. Vazgeçilirse None. Uzun sürer, arka planda çağrılır."""
    import video
    hedef, y = yeri(klasor, yol), bilgisi(b)
    if hedef.exists():
        os.utime(hedef)
        return str(hedef), y
    if sys.platform == "win32":
        from videomf import Yazici
    else:
        Yazici = video._CvYazici
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(hedef.stem + ".yaziliyor.mp4")
    n, o, w = max(1, round(b["sure"] * y["fps"])), video.Okuyucu(yol, b, y["en"], y["boy"]), None
    try:
        w = Yazici(gecici, y["en"], y["boy"], y["fps"], False, video.bit_hizi(y["en"], y["boy"], y["fps"]) * 2, sik=True)
        for i in range(n):
            if not ilerle(i / n):
                return None
            im = o.kare(i / y["fps"])
            if im is None:
                raise OSError("Videonun kareleri okunamadı.")
            w.kare(im)
        w.bitir()
        os.replace(gecici, hedef)
    finally:
        o.kapat()
        if w:
            w.kapat()
        gecici.unlink(missing_ok=True)
    temizle(klasor, hedef)
    return str(hedef), y


def temizle(klasor, kalsin=None, sinir=SINIR):
    """Yer sınırını aşan en eski kopyaları siler."""
    L = sorted(((f.stat().st_mtime, f.stat().st_size, f) for f in Path(klasor).glob("*.mp4") if ".yaziliyor" not in f.name), reverse=True)
    dolu = 0
    for _, boy, f in L:
        dolu += boy
        if dolu > sinir and f != kalsin:
            try:
                f.unlink()
            except OSError:
                pass  # şu an önizlemede açık
