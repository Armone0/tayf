# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün (video modülü) kontrolleri. Çalıştır: python testler/test_video.py [ekran görüntüsü klasörü]"""
import faulthandler
import json
import os
import struct
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import video as V
from ses import BLOK, HIZ

WIN = sys.platform == "win32"
cikti = None
RENK = (200, 90, 40)  # BGR


def sayili(i, en, boy, renk=RENK):
    """Sol üstünde kare numarası ikili yazan kare: sekiz kutu, beyaz 1. Sol alt köşesi yeşil."""
    im = np.zeros((boy, en, 4), np.uint8)
    im[..., :3] = renk
    b = en // 8
    for j in range(8):
        im[:boy // 4, j * b:(j + 1) * b, :3] = 255 if i >> j & 1 else 0
    im[-boy // 4:, :en // 4, :3] = (0, 200, 0)
    return im


def sayi(im):
    h, w = im.shape[:2]
    b = w // 8
    return sum((im[h // 16:h // 6, j * b + b // 4:(j + 1) * b - b // 4, :3].mean() > 127) << j for j in range(8))


def ton(hz, n, guc=0.5):
    t = np.arange(n) / HIZ
    return np.repeat((np.sin(2 * np.pi * hz * t) * guc * 32767).astype("<i2")[:, None], 2, 1)


def baskin(x):
    """Sesin en güçlü frekansı."""
    f = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.argmax(f) * HIZ / len(x)


def video_uret(yol, en=640, boy=360, fps=30, n=60, hz=440, renk=RENK):
    if WIN:
        from videomf import Yazici
    else:
        Yazici = V._CvYazici
    y = Yazici(yol, en, boy, fps, bool(hz), 4_000_000)
    for i in range(n):
        if hz:
            a, b = round(i * HIZ / fps), round((i + 1) * HIZ / fps)
            y.ses_ver(ton(hz, round(n * HIZ / fps))[a:b])
        y.kare(sayili(i, en, boy, renk))
    y.bitir()
    return yol


def cevir(yol, yeni, derece):
    """MP4'ün görüntü izine döndürme bilgisi yazar; telefonların dik videosu böyledir."""
    a = bytearray(yol.read_bytes())
    m = {90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}[derece]
    yer = -1
    while (yer := a.find(b"tkhd", yer + 1)) > 0:
        s = yer + 4
        g = s + (4 + 32 if a[s] == 1 else 4 + 20) + 16  # sürüm ve bayrak, tarih, iz, süre; sonra ayrılmış, katman, grup, ses
        if struct.unpack(">I", a[g + 36:g + 40])[0]:  # eni olan iz: görüntü
            a[g:g + 36] = struct.pack(">9i", m[0] << 16, m[1] << 16, 0, m[2] << 16, m[3] << 16, 0, 0, 0, 1 << 30)
            break
    yeni.write_bytes(a)
    return yeni


def test_oku_yaz(d):
    """Yazılan video aynı karelerle, renkle ve sesle geri okunur."""
    d = d / "Klasör ğüşİ"
    d.mkdir()
    yol = video_uret(d / "birinci ş.mp4")
    b = V.bilgi(yol)
    print(b)
    assert (b["en"], b["boy"], b["donus"], b["ses"]) == (640, 360, 0, WIN) and abs(b["fps"] - 30) < 0.1 and abs(b["sure"] - 2) < 0.1
    o = V.Okuyucu(yol, b, 640, 360)
    sira = [sayi(o.kare(i / 30)) for i in range(60)]
    assert sira == list(range(60)), sira
    for i in (45, 3, 59, 0, 31):  # sarma
        assert sayi(o.kare(i / 30)) == i, (i, sayi(o.kare(i / 30)))
    assert sayi(o.kare(9)) == 59, "sonundan ötesinde son kare durur"
    im = o.kare(1.0)
    print("renk", im[180, 320, :3], "köşe", im[-20, 20, :3])
    assert abs(im[180, 320, :3].astype(int) - RENK).max() <= 6 and abs(im[-20, 20, :3].astype(int) - (0, 200, 0)).max() <= 6
    o.kapat()
    o = V.Okuyucu(yol, b, 320, 180)
    t = time.perf_counter()
    assert o.kare(0.5).shape == (180, 320, 4) and sayi(o.kare(0.5)) == 15
    print("küçük kare", round((time.perf_counter() - t) * 1000), "ms")
    o.kapat()
    if WIN:
        assert b"avc1" in yol.read_bytes() and b"mp4a" in yol.read_bytes()
        s = V.SesDeposu()
        x = s.coz(yol)
        print("ses", x.shape, baskin(x[HIZ // 2:HIZ, 0]), abs(x).max())
        assert abs(len(x) - 2 * HIZ) < HIZ // 10 and abs(baskin(x[HIZ // 2:HIZ, 0]) - 440) < 4 and 14000 < abs(x[5000:80000]).max() < 19000
        klasor = s.klasor
        del x
        s.kapat()
        assert not klasor.exists(), "geçici ses silinir"
    else:
        print("ATLANDI: ses yalnız Windows'ta çözülür")


def test_donuk(d):
    """Telefonun dik çektiği video dik gelir."""
    if not WIN:
        print("ATLANDI: Windows'un okuyucusu denenir")
        return
    yol = video_uret(d / "yatay.mp4", hz=0)
    for derece in (90, 180, 270):
        y = cevir(yol, d / f"donuk{derece}.mp4", derece)
        b = V.bilgi(y)
        o = V.Okuyucu(y, b, *V.sigdir(b["en"], b["boy"], 640, 640))
        im = o.kare(0.5)
        o.kapat()
        print(derece, b, im.shape)
        h, w = im.shape[:2]
        kose = {90: (20, 20), 180: (20, w - 20), 270: (h - 20, w - 20)}[derece]  # sol alttaki yeşil, saat yönünde dönünce buraya gelir
        assert (h > w) == (derece != 180) == (b["boy"] > b["en"]) and abs(im[kose][:3].astype(int) - (0, 200, 0)).max() < 12, (derece, im[kose], im[20, 20], im[-20, 20], im[20, -20], im[-20, -20])


def test_proje(d):
    """Klipler art arda gelir, ses ve görüntü kesim yerinde birlikte değişir; proje dosyası geri açılır."""
    a, b = video_uret(d / "a.mp4", hz=440), video_uret(d / "b.mp4", 360, 640, 25, 50, 880, (40, 60, 210))
    p = V.bos()
    V.klip_ekle(p, a, V.bilgi(a))
    V.klip_ekle(p, b, V.bilgi(b))
    assert (p["en"], p["boy"], p["fps"]) == (640, 360, 30) and [k["kare"] for k in p["klipler"]] == [60, 60]
    p["klipler"][0].update(bas=0.5, kare=30)  # ortası
    assert V.toplam(p) == 90 and V.bul(p, 29)[0]["no"] == 1 and V.bul(p, 30)[0]["no"] == 2 and V.bul(p, 90) is None
    c = V.Cizer(640, 360)
    assert [sayi(c.kare(p, i)) for i in (0, 29)] == [15, 44]
    im = c.kare(p, 30)
    assert not im[:, :200].any() and not im[:, -200:].any() and im[180, 320, 2] > 180, "dik video ortada, yanları siyah"
    c.kapat()
    yol = d / "p.tvd"
    V.proje_yaz(yol, p)
    assert V.proje_oku(yol) == (p, [])
    (d / "tasindi").mkdir()
    for f in ("p.tvd", "a.mp4"):
        (d / "tasindi" / f).write_bytes((d / f).read_bytes())
    b.rename(d / "gitti.mp4")
    q, eksik = V.proje_oku(d / "tasindi" / "p.tvd")
    (d / "gitti.mp4").rename(b)
    assert eksik == ["b.mp4"] and q["klipler"][0]["yol"] == str(a)
    for bozuk in ("{}", "[]", "x", json.dumps({"tayf": "video", "surum": 1, "en": 5}), json.dumps({"tayf": "video", "surum": 99})):
        yol.write_text(bozuk, encoding="utf-8")
        try:
            V.proje_oku(yol)
            raise AssertionError(bozuk)
        except ValueError as e:
            assert "Tayf" in str(e)

    depo = V.SesDeposu()
    if WIN:
        depo.coz(a), depo.coz(b)
    hedef = d / "Çıktı.mp4"
    assert V.yaz(hedef, p, depo.sesler)
    c = V.bilgi(hedef)
    assert (c["en"], c["boy"]) == (640, 360) and abs(c["sure"] - 3) < 0.1, c
    o = V.Okuyucu(hedef, c, 640, 360)
    assert [sayi(o.kare(i / 30)) for i in (0, 14, 29)] == [15, 29, 44] and not o.kare(1.0)[:, :200, :3].max() > 20
    o.kapat()
    if WIN:
        x = depo.coz(hedef)
        assert abs(baskin(x[HIZ // 4:HIZ * 3 // 4, 0]) - 440) < 5 and abs(baskin(x[HIZ * 5 // 4:HIZ * 2, 0]) - 880) < 5
        del x
    depo.kapat()
    assert V.yaz(hedef, p, {}, 240) and V.bilgi(hedef)["boy"] == 240
    eski = hedef.read_bytes()
    assert not V.yaz(hedef, p, {}, ilerle=lambda i, n: i < 5) and hedef.read_bytes() == eski, "vazgeçince eski dosya durur"
    p["klipler"][0]["yol"] = "yok.mp4"
    p["medya"]["yok.mp4"] = c
    try:
        V.yaz(hedef, p, {})
        raise AssertionError
    except OSError as e:
        assert "yok.mp4" in str(e)
    assert not [f for f in d.iterdir() if "yaziliyor" in f.name]


def test_hiz(d):
    """1080p önizleme karesi ve dışa aktarma ne kadar sürüyor (yalnız yazar)."""
    yol = video_uret(d / "buyuk.mp4", 1920, 1080, 30, 90, 440 if WIN else 0)
    b = V.bilgi(yol)
    for en, boy in ((960, 540), (1920, 1080)):
        o = V.Okuyucu(yol, b, en, boy)
        o.kare(0)
        t = time.perf_counter()
        for i in range(1, 80):
            o.kare(i / 30)
        print(f"{en}x{boy} okuma: kare başına {(time.perf_counter() - t) / 79 * 1000:.1f} ms")
        o.kapat()
    p = V.bos()
    V.klip_ekle(p, yol, b)
    t = time.perf_counter()
    V.yaz(d / "c.mp4", p, {})
    print(f"1080p yazma: kare başına {(time.perf_counter() - t) / 90 * 1000:.1f} ms, {(d / 'c.mp4').stat().st_size // 1024} KB")


def test_calinan():
    p = V.bos()
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 30, "ses": 0.5}, {"no": 2, "yol": "b", "bas": 1.0, "kare": 30, "ses": 1.0}]
    sesler = {"a": np.full((HIZ, 2), 16384, np.int16), "b": np.r_[np.zeros((HIZ, 2), np.int16), np.full((HIZ // 2, 2), -16384, np.int16)]}
    x = V.karistir(p, sesler, HIZ - 10, 20)
    assert np.allclose(x[:, :10], 0.25) and np.allclose(x[:, 10:], -0.5)
    assert not V.karistir(p, sesler, HIZ + HIZ // 2, 100).any(), "sesi videodan kısa klip susar"
    c = V.Calinan()
    c.p, c.sesler = p, sesler
    c.git(HIZ - BLOK, True)
    assert c.uret().max() == 0.25 and c.uret().min() == -0.5 and c.tik == HIZ + BLOK


if __name__ == "__main__":
    faulthandler.dump_traceback_later(600, exit=True)  # takılırsa yeri görünsün
    sys.excepthook = lambda *a: (sys.__excepthook__(*a), os._exit(1))
    gecici = Path(tempfile.mkdtemp())
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if cikti:
        cikti.mkdir(parents=True, exist_ok=True)
    for ad, f in list(globals().items()):
        if ad.startswith("test_") and callable(f):
            k = gecici / ad
            k.mkdir()
            f(k) if f.__code__.co_argcount else f()
            print("tamam", ad, flush=True)
