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

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import calisma  # noqa: F401  PyQt5'ten önce kalmalı
import cv2
import numpy as np
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QColor, QKeyEvent, QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMessageBox

import uygulama
import video as V
import videociz
import videodosya as D
import videopencere
import videodizi
import videodosya
import videoefekt
import videoesit
import videosahne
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
    o.kapat()
    o = V.Okuyucu(yol, b, 320, 180)
    t = time.perf_counter()
    assert o.kare(0.5).shape == (180, 320, 4) and sayi(o.kare(0.5)) == 15
    print("küçük kare", round((time.perf_counter() - t) * 1000), "ms")
    o.kapat()
    yol.rename(d / "x.mp4")  # kapatılan okuyucu dosyayı bırakır
    (d / "x.mp4").rename(yol)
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
        kaynak = V.karistir(p, depo.sesler, 0, 3 * HIZ)[0]
        kesim = lambda y: next(i for i in range(HIZ // 2, 2 * HIZ, 32) if abs(baskin(y[i:i + 2048]) - 880) < 40)  # ses 440'tan 880'e nerede geçiyor
        kayma = (kesim(x[:, 0]) - kesim(kaynak)) / HIZ
        print("sesin görüntüye göre kayması", round(kayma * 1000, 1), "ms")
        assert abs(kayma) < 0.03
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


def test_sahne(d):
    """Kesimler karesi karesine bulunur; kayan kamera, flaş ve yavaş kararma kesim sayılmaz."""
    if WIN:
        from videomf import Yazici
    else:
        Yazici = V._CvYazici
    r = np.random.default_rng(3)
    zemin = [cv2.GaussianBlur(cv2.resize(r.integers(0, 255, (9, 20, 3), np.uint8), (1600, 360), interpolation=cv2.INTER_CUBIC), (0, 0), 3) for _ in range(3)]
    zemin[2] = zemin[2] // 3 + np.uint8([90, 20, 5])
    y = Yazici(d / "s.mp4", 640, 360, 30, False, 4_000_000)
    for i in range(150):
        im = np.full((360, 640, 4), 255, np.uint8)
        k = 0 if i < 40 else 1 if i < 97 else 2
        im[..., :3] = zemin[k][:, 6 * i:][:, :640]  # hızla kayan kamera
        if i == 70:
            im[:] = 250
        if i > 120:
            im[..., :3] = im[..., :3] * ((150 - i) / 30)
        y.kare(im)
    y.bitir()
    b = V.bilgi(d / "s.mp4")
    L = videosahne.kesimler(d / "s.mp4", b, 0, b["sure"])
    assert [round(t * 30) for t in L] == [40, 97], L
    assert videosahne.kesimler(d / "s.mp4", b, 0, 5, dur=lambda: True) is None
    p = V.bos()
    V.klip_ekle(p, d / "s.mp4", b)
    k = p["klipler"][0]
    assert videosahne.bol(p, k["no"], L) == [1, 3, 2] and [x["kare"] for x in p["klipler"]] == [40, 57, 53]
    p["klipler"] = [{**k, "kare": 150, "bas": 0.0, "ters": True}]
    videosahne.bol(p, k["no"], L)
    assert [x["kare"] for x in p["klipler"]] == [53, 57, 40] and abs(p["klipler"][0]["bas"] * 30 - 97) < 0.5
    p["klipler"] = [{**k, "kare": 75, "bas": 0.0, "hiz": 2.0, "ters": False}]
    videosahne.bol(p, k["no"], L)
    assert [x["kare"] for x in p["klipler"]] in ([20, 29, 26], [20, 28, 27]), [x["kare"] for x in p["klipler"]]


def test_araya(d):
    """Kaynaktan seçilen parça araya girer ya da alttakinin yerine geçer; üzerine yazınca kalan yerinden oynamaz."""
    def yeni():
        p = V.bos()
        p["medya"] = {"a": {"en": 640, "boy": 360, "fps": 30, "sure": 10.0, "ses": True}, "b": {"en": 640, "boy": 360, "fps": 30, "sure": 10.0, "ses": True}}
        for i in range(3):
            p["klipler"].append({"no": i + 1, "yol": "a", "bas": 1.0 + 3 * i, "kare": 60, **V.KLIP})
        return p
    ozet = lambda p: [(k["yol"], round(k["bas"] * 30), k["kare"]) for k in p["klipler"]]
    p = yeni()
    k = V.araya_koy(p, 60, "b", 2.0, 30)
    assert ozet(p) == [("a", 30, 60), ("b", 60, 30), ("a", 120, 60), ("a", 210, 60)] and k["no"] == 4
    V.araya_koy(p, 10, "b", 0, 5)
    assert ozet(p)[:3] == [("a", 30, 10), ("b", 0, 5), ("a", 40, 50)] and V.toplam(p) == 215
    V.araya_koy(p, 215, "b", 0, 5)
    assert ozet(p)[-1] == ("b", 0, 5)
    p = yeni()
    V.uzerine_yaz(p, 20, "b", 0, 20)  # klibin içine
    assert ozet(p) == [("a", 30, 20), ("b", 0, 20), ("a", 70, 20), ("a", 120, 60), ("a", 210, 60)] and V.toplam(p) == 180
    V.uzerine_yaz(p, 50, "b", 0, 90)  # birkaç klibin üstüne
    assert ozet(p)[2:] == [("a", 70, 10), ("b", 0, 90), ("a", 230, 40)] and V.toplam(p) == 180
    V.uzerine_yaz(p, 170, "b", 0, 50)  # sonundan taşan
    assert V.toplam(p) == 220
    p = yeni()
    p["klipler"][0].update(gecis="erime", gecis_sure=0.5)
    p["klipler"][1].update(gecis="erime", gecis_sure=0.5)  # 45. karede başlar
    p["klipler"][2].update(gecis="erime", gecis_sure=0.5)  # 90. karede başlar
    once = json.dumps(p)
    assert V.uzerine_yaz(p, 95, "b", 0, 10) is None and json.dumps(p) == once, "geçişin ortası"
    V.uzerine_yaz(p, 45, "b", 0, 45)
    assert ozet(p) == [("a", 30, 45), ("b", 0, 45), ("a", 210, 60)] and V.toplam(p) == 150
    V.araya_koy(p, 0, "b", 0, 5)
    assert [k["gecis"] for k in p["klipler"][:2]] == ["erime", "yok"]
    p["medya"]["a"].update(donus=0, etiket="plaj")
    p["medya"]["b"]["donus"] = 0
    V.proje_yaz(d / "e.tvd", p)
    assert [b.get("etiket") for b in V.proje_oku(d / "e.tvd")[0]["medya"].values()] == ["plaj", None]


def test_dosya(d):
    """Taşınan dosyalar klasörde bulunup bağlanır, grupların içi de; paket başka yere taşınınca kendi dosyalarıyla açılır."""
    a, b = video_uret(d / "a.mp4", n=30), video_uret(d / "b.mp4", 360, 640, 25, 50, renk=(40, 60, 210))
    p = V.bos()
    for y in (a, b, a):
        V.klip_ekle(p, y, V.bilgi(y))
    import dosya
    import islem
    import videogrup
    islem.LUT_KLASOR = d / "lut"
    videogrup.grupla(p, {2})
    p["klipler"][0]["lut"] = dosya.lut_sakla("deneme", "LUT_3D_SIZE 2\n" + "\n".join(f"{r} {g} {b_}" for b_ in (0, 1) for g in (0, 1) for r in (0, 1)))
    p["medya"]["kullanilmayan.mp4"] = V.bilgi(a)
    (d / "yeni" / "alt").mkdir(parents=True)
    (d / "yeni" / "yanlis").mkdir()
    a.rename(d / "yeni" / "alt" / "A.mp4")  # Windows büyük küçük harf ayırmaz
    b.rename(d / "yeni" / "b.mp4")
    video_uret(d / "yeni" / "yanlis" / "b.mp4", n=6)  # aynı adda, daha kısa
    assert D.eksikler(p) == [str(a), str(b), "kullanilmayan.mp4"]
    L = D.ara(d / "yeni", p, D.eksikler(p))
    assert L == {str(a): str(d / "yeni" / "alt" / "A.mp4"), str(b): str(d / "yeni" / "b.mp4")}, L
    q = D.bagla(p, L)
    assert D.eksikler(q) == ["kullanilmayan.mp4"] and [k["kare"] for k in q["klipler"]] == [k["kare"] for k in p["klipler"]]
    c = V.Cizer(q["en"], q["boy"])
    assert sayi(c.kare(q, 3)) == 3 and c.kare(q, 40)[180, 320, 2] > 180 and not c.bozuk
    c.kapat()

    a2 = d / "yeni" / "a.mp4"  # başka klasörde aynı adlı ikinci video
    video_uret(a2, n=12)
    V.klip_ekle(q, a2, V.bilgi(a2))
    ilerleme = []
    yol = D.paketle(d / "paket", q, "İşim", lambda i, n: ilerleme.append((i, n)) or True)
    assert yol.name == "İşim.tvd" and ilerleme[-1][0] == ilerleme[-1][1] and Path(L[str(a)]).is_file()
    (d / "paket").rename(d / "tasindi")
    (d / "yeni").rename(d / "saklandi")
    lut = islem.LUT_KLASOR / p["klipler"][0]["lut"]
    lut.unlink()
    r, eksik = V.proje_oku(d / "tasindi" / "İşim.tvd")
    assert not eksik and lut.is_file() and sorted(Path(y).name.lower() for y in D.dosyalar(r)) == ["a (2).mp4", "a.mp4", "b.mp4"]
    assert all(str(d / "tasindi") in y for y in D.dosyalar(r))
    assert D.paketle(d / "yarim", r, "x", lambda i, n: False) is None and not (d / "yarim").exists()
    try:
        D.paketle(d / "olmaz", q, "x")
        raise AssertionError
    except OSError as e:
        assert "bulunamadı" in str(e) and not (d / "olmaz").exists()


def test_grup(d):
    """Gruplama görüntüyü ve sesi değiştirmez; içini değiştirme, dağıtma, kaydetme, iç içe gruplar."""
    import videogrup as G
    p = V.bos()
    for i, ad in enumerate("abc"):
        y = video_uret(d / f"{ad}.mp4", 640, 360, 30, 60, i * 60)
        V.klip_ekle(p, y, {**V.bilgi(y), "ses": True})
    p["klipler"][1].update(gecis="erime", gecis_sure=0.4)
    p["klipler"][2].update(gecis="kay", gecis_sure=0.4)
    p["klipler"][1]["isik"] = 30
    ic = V.yazi_ekle(p, 70, "İçeride", kare=20, zemin="yok")
    dis = V.yazi_ekle(p, 0, "Dışarıda", kare=170)
    depo = V.SesDeposu()
    for k, f in zip(p["klipler"], (300, 500, 900)):
        depo.sesler[k["yol"]] = np.repeat((np.sin(np.arange(2 * HIZ) * 2 * np.pi * f / HIZ) * 9000).astype(np.int16)[:, None], 2, 1)
    kopya = lambda q: json.loads(json.dumps(q))
    c = V.Cizer(640, 360)
    kareler = lambda q: [c.kare(q, i)[..., :3].astype(int).copy() for i in (5, 55, 80, 108, 115, 160)]
    once, ilk, n = kareler(p), kopya(p), V.toplam(p)
    sesi = V.karistir(p, depo.sesler, 0, n * HIZ // 30)

    k = G.grupla(p, {p["klipler"][1]["no"], p["klipler"][2]["no"], ic["no"], dis["no"]})
    assert V.toplam(p) == n and [x["no"] for x in p["yazilar"]] == [dis["no"]] and len(p["klipler"]) == 2 and k["gecis"] == "erime"
    b = p["medya"][k["yol"]]
    assert b["ad"] == "Grup 1" and len(b["dizi"]["klipler"]) == 2 and b["dizi"]["yazilar"][0]["yer"] == 70 - 48 and V.adi(p["medya"], k["yol"]) == "Grup 1"
    assert max(abs(x - y).max() for x, y in zip(once, kareler(p))) <= 2
    depo.medya.update(p["medya"])
    assert depo.hepsini_coz(p)
    x = V.karistir(p, depo.sesler, 0, n * HIZ // 30)
    fark = abs(x - sesi).max()
    print("grubun sesinin farkı", round(float(fark), 5))
    assert fark < 0.02 and abs(baskin(x[0][5 * HIZ:5 * HIZ + 8192]) - 900) < 10

    V.proje_yaz(d / "g.tvd", p)
    q = V.proje_oku(d / "g.tvd")[0]
    assert max(abs(x - y).max() for x, y in zip(once, kareler(q))) <= 2 and list(q["medya"])[-1].startswith(G.ON)
    r = G.coz(q, q["klipler"][1]["no"])
    assert len(r) == 3 and len(q["klipler"]) == 3 and V.toplam(q) == n and max(abs(x - y).max() for x, y in zip(once, kareler(q))) <= 2

    m = G.grupla(p, {x["no"] for x in p["klipler"]})  # grup içinde grup
    assert p["medya"][m["yol"]]["ad"] == "Grup 2" and max(abs(x - y).max() for x, y in zip(once, kareler(p))) <= 2
    pano = V.kopyala(p, [m["no"]])
    assert len(pano["medya"]) == 5
    yeni = V.bos()
    V.yapistir(yeni, pano, 0)
    assert max(abs(x - y).max() for x, y in zip(once[:4], kareler(yeni)[:4])) > 0 and V.toplam(yeni) == n
    m2 = V.yapistir(p, V.kopyala(p, [m["no"]]), n)
    assert V.toplam(p) == 2 * n and len(m2) == 1
    eski, q = k["yol"], G.ac(p["medya"], k["yol"])
    q["klipler"][1]["isik"] = -60
    V.kisalt(q, q["klipler"][1]["no"], 1, -20)
    sira = list(p["medya"])
    ad = G.degistir(p, eski, G.icerik(q))
    assert ad != eski and ad in p["medya"] and eski not in p["medya"] and len(p["medya"]) == len(sira) and len({x["yol"] for x in p["klipler"]}) == 1
    assert V.toplam(p) == 2 * (n - 20) and [i for i, y in enumerate(p["medya"]) if y == ad] == [sira.index(eski)], (V.toplam(p), n)
    y = kareler(p)
    assert abs(y[0] - once[0]).max() <= 2 and y[4].mean() < once[4].mean() - 5
    p["medya"][ad]["dizi"]["klipler"][0]["yol"] = "yok.mp4"
    p["medya"]["yok.mp4"] = {**b, "dizi": None}
    try:
        V.yaz(d / "h.mp4", p, {})
        raise AssertionError
    except OSError as e:
        assert "yok.mp4" in str(e)
    c.kapat()
    for a in list(depo.sesler):
        if not hasattr(depo.sesler[a], "filename"):
            del depo.sesler[a]
    assert depo.birak(set()) and not depo.sesler
    del x
    depo.kapat()


def konusma(sure, tohum=5):
    """Aralıklı, gürültülü bir ses; (n,) float."""
    r = np.random.default_rng(tohum)
    x, t = np.zeros(int(sure * HIZ)), 0.1
    while t < sure - 0.3:
        n = int(r.uniform(0.04, 0.2) * HIZ)
        a = int(t * HIZ)
        x[a:a + n] += r.normal(size=n) * np.hanning(n) * r.uniform(2000, 9000)
        t += r.uniform(0.1, 0.5)
    return x


def test_kamera(d):
    """Videoların sesten eşleşmesi, kamera değiştirme, kaydetme, gruba koyup dağıtma."""
    import videogrup as G
    import videokamera as K
    ses, r = konusma(12), np.random.default_rng(1)

    def mikrofon(bas, sure, guc, gurultu):
        x = ses[int(bas * HIZ):int((bas + sure) * HIZ)] * guc
        return np.repeat((x + r.normal(size=len(x)) * gurultu).clip(-32768, 32767).astype(np.int16)[:, None], 2, 1)
    a, b, c = mikrofon(0, 9, 1, 20), mikrofon(1.32, 8, 0.25, 60), mikrofon(3.0, 5, 0.6, 200)
    for x, y, dogru in ((a, b, -1.32), (b, a, 1.32), (a, c, -3.0), (b, c, -1.68)):
        s, guven = K.kayma(x, y)
        print("eşleşme", round(s, 3), "güven", round(guven, 1))
        assert abs(s - dogru) < 0.011 and guven > K.EN_AZ_GUVEN + 5
    yabanci = np.repeat(konusma(8, 99).astype(np.int16)[:, None], 2, 1)
    print("yabancı sesin güveni", round(K.kayma(a, yabanci)[1], 1))
    assert K.kayma(a, yabanci)[1] < K.EN_AZ_GUVEN

    p, depo = V.bos(), V.SesDeposu()
    for ad, sn, s in (("a", 9, a), ("b", 8, b), ("c", 5, c)):
        y = video_uret(d / f"{ad}.mp4", 640, 360, 30, sn * 30)
        V.klip_ekle(p, y, {**V.bilgi(y), "ses": True})
        depo.sesler[str(y)] = s
    L = K.esles(depo, [(k["yol"], True) for k in p["klipler"]])
    assert L[0] == 0 and abs(L[1] + 1.32) < 0.011 and abs(L[2] + 3) < 0.011
    assert K.esles(depo, [(p["klipler"][0]["yol"], True), (p["klipler"][1]["yol"], False)]) == [0, None]
    q = json.loads(json.dumps(p))
    q["klipler"][1]["bas"] = 0.7
    K.kur(q, [k["no"] for k in q["klipler"]][:2], [0, None])
    assert q["kameralar"][0]["L"][1]["kay"] == 0.7 and len(q["klipler"]) == 2

    k = K.kur(p, [k["no"] for k in p["klipler"]], L)
    assert p["klipler"] == [k] and V.toplam(p) == 270 and not k["ses"] and len(p["sesler"]) == 1
    yollar = [x["yol"] for x in p["kameralar"][0]["L"]]
    try:
        K.gec(p, 10, 1)
        raise AssertionError
    except ValueError as e:
        assert "kayıtta değil" in str(e)
    K.gec(p, 60, 1)["isik"] = 40
    assert K.gec(p, 60, 1) is None
    K.gec(p, 120, 2)
    K.gec(p, 150, 1)
    sira = lambda: [(yollar.index(x["yol"]), n) for x, n in V.baslangiclar(p)]
    assert sira() == [(0, 0), (1, 60), (2, 120), (1, 150)] and V.toplam(p) == 270 and [x["isik"] for x in p["klipler"]] == [0, 40, 0, 40]
    ci = V.Cizer(640, 360)
    for i, dogru in ((30, 30), (60, 20), (100, 60), (120, 30), (200, 160)):
        p["klipler"][1]["isik"] = p["klipler"][3]["isik"] = 0
        assert abs(sayi(ci.kare(p, i)) - dogru) <= 1, (i, sayi(ci.kare(p, i)), dogru)
    K.gec(p, 200, 2)  # c 240. karede bitiyor: sonrası önceki kamerada kalır
    assert sira()[:5] == [(0, 0), (1, 60), (2, 120), (1, 150), (2, 200)] and sira()[5:] in ([(1, 239)], [(1, 240)]) and V.toplam(p) == 270, sira()
    assert abs(sayi(ci.kare(p, 250)) - 210) <= 1

    K.duzelt(p, p["klipler"][1], 5)
    assert abs(sayi(ci.kare(p, 100)) - 65) <= 1 and abs(sayi(ci.kare(p, 220)) - 130) <= 1 and p["kameralar"][0]["L"][1]["ince"] == 5
    K.duzelt(p, p["klipler"][1], 0)
    assert abs(sayi(ci.kare(p, 100)) - 60) <= 1
    V.proje_yaz(d / "k.tvd", p)
    q = V.proje_oku(d / "k.tvd")[0]
    assert q["kameralar"] == p["kameralar"] and K.takim(q, q["klipler"][2])[1] == 2
    g = G.grupla(q, {x["no"] for x in q["klipler"]})
    assert len(q["medya"][g["yol"]]["dizi"]["kameralar"]) == 1 and K.takim(q, g) is None and len(V.kopyala(q, [g["no"]])["medya"]) == 4
    G.coz(q, g["no"])
    assert [K.takim(q, x)[1] for x in q["klipler"]] == [0, 1, 2, 1, 2, 1] and q["klipler"][0]["kamera"] == 2
    ci.kapat()
    depo.sesler.clear()
    depo.kapat()


def test_aktarma(d):
    """Yalnız işaretli bölüm, GIF, yalnız ses, HEVC; ağır videonun hafif kopyası."""
    import videohafif as H
    from PIL import Image
    a = video_uret(d / "a.mp4", 640, 360, 30, 90, 440 if WIN else 0)
    p = V.bos()
    V.klip_ekle(p, a, V.bilgi(a))
    assert V.aralik(p) is None
    for x, y in (([30, 60], (30, 60)), ([30, None], (30, 90)), ([30, 500], (30, 90)), ([95, None], None)):
        p["aralik"] = x
        assert V.aralik(p) == y, x
    p["aralik"] = [30, 60]
    V.proje_yaz(d / "a.tvd", p)
    assert V.proje_oku(d / "a.tvd")[0]["aralik"] == [30, 60]
    depo = V.SesDeposu()
    depo.sesler[str(a)] = np.repeat((np.sin(np.arange(3 * HIZ) * 2 * np.pi * 440 / HIZ) * 9000).astype(np.int16)[:, None], 2, 1)
    p["medya"][p["klipler"][0]["yol"]]["ses"] = True
    assert V.yaz(d / "k.mp4", p, depo.sesler, ara=V.aralik(p))
    b = V.bilgi(d / "k.mp4")
    o = V.Okuyucu(d / "k.mp4", b, 640, 360)
    assert abs(b["sure"] - 1) < 0.1 and [sayi(o.kare(i / 30)) for i in (0, 29)] == [30, 59]
    o.kapat()

    assert V.yaz(d / "k.gif", p, {}, 240, tur="gif", ara=(30, 60), fps=15)
    with Image.open(d / "k.gif") as g:
        assert g.size == (426, 240) and g.is_animated and g.info["loop"] == 0
        sure, L = 0, []
        for i in range(g.n_frames):
            g.seek(i)
            sure += g.info["duration"]
            L.append(np.asarray(g.convert("RGB")).astype(int))
        assert g.n_frames == 15 and sure == 1000, (g.n_frames, sure)
    c = V.Cizer(426, 240)
    assert abs(L[7] - c.kare(p, 44)[..., 2::-1].astype(int)).mean() < 8
    c.kapat()
    assert not V.yaz(d / "v.gif", p, {}, 240, lambda i, n: i < 3, tur="gif") and not (d / "v.gif").exists()
    for f, ek, hata in ((d / "u.gif", {"tur": "gif", "fps": 25, "ara": (0, 10 ** 6)}, "uzun"), (d / "u.mp3", {"tur": "ses"}, "ses yok")):
        try:
            V.yaz(f, p, {}, **ek)
            raise AssertionError(hata)
        except OSError as e:
            assert "GIF en çok" in str(e) or "ses yok" in str(e)

    for ad, (uz, _) in V.SES_BICIMLERI.items():
        f = d / f"s{uz}"
        assert V.yaz(f, p, depo.sesler, tur="ses", ara=(30, 75), bicim=ad), ad
        x = V.ses.oku(f)
        assert abs(x.shape[1] / HIZ - 1.5) < 0.06 and abs(baskin(x[0][HIZ // 4:HIZ]) - 440) < 5, ad
    assert not V.yaz(d / "v.wav", p, depo.sesler, ilerle=lambda i, n: False, tur="ses", bicim="WAV, 16 bit") and not (d / "v.wav").exists()
    try:
        assert V.yaz(d / "h.mp4", p, depo.sesler, tur="hevc")
        print("HEVC", (d / "h.mp4").stat().st_size, "bayt")
        b = V.bilgi(d / "h.mp4")
        assert abs(b["sure"] - 3) < 0.1 and (b["en"], b["boy"]) == (640, 360)
    except OSError as e:
        print("HEVC yazılamadı:", e, "|", e.__context__)
        assert "HEVC" in str(e) and not (d / "h.mp4").exists()
    assert not [f for f in d.iterdir() if "yaziliyor" in f.name]

    b = V.bilgi(a)
    assert not H.agir(b) and H.agir({**b, "en": 3840, "boy": 2160}) and not H.agir({**b, "en": 9000, "boy": 9000, "resim": True})
    assert H.bilgisi({**b, "en": 2160, "boy": 3840, "donus": 90})["boy"] == 960
    b2 = video_uret(d / "b.mp4", 1280, 720, 30, 60)
    b = V.bilgi(b2)
    assert H.hazirla(d / "hafif", b2, b, lambda o: o < 0.5) is None and not list((d / "hafif").iterdir())
    t = time.perf_counter()
    yol, y = H.hazirla(d / "hafif", b2, b)
    print("hafif kopya", round((time.perf_counter() - t) * 1000 / 60, 1), "ms/kare")
    assert (y["en"], y["boy"]) == (960, 540) and H.hazirla(d / "hafif", b2, b)[0] == yol
    q = V.bos()
    V.klip_ekle(q, b2, b)
    c = V.Cizer(960, 540)
    x = c.kare(q, 40).copy()
    c.hafif = {q["klipler"][0]["yol"]: (yol, y)}
    z = c.kare(q, 40)
    assert len(c.acik) == 2 and sayi(z) == 40 and abs(z[..., :3].astype(int) - x[..., :3]).mean() < 6
    c.kapat()
    H.temizle(d / "hafif", sinir=0)
    assert not Path(yol).exists()
    del depo.sesler[str(a)]
    depo.kapat()


def test_aktarma_hizi(d):
    """Şeritlere bölünen işler tek parçayla aynı sonucu verir; kareler önden hazırlanırken sıra bozulmaz. Süreler yalnız yazılır."""
    r = np.random.default_rng(1)
    im, ust = r.integers(0, 255, (2, 1080, 1920, 4), np.uint8)
    b = next(iter(videoefekt.BANTLAR))
    isler = {"doygunluk": lambda x: videoefekt.renk(x, 0, 0, 0, 30), "tek renk": lambda x: videoefekt.bantla(x, ((b, (20, 20, 20)),)), "yeşil perde": lambda x: np.dstack(videoefekt.perde(x, "#00c800", 40, 20))}
    for ad, f in isler.items():
        parca = np.concatenate([f(im[i:i + 120]) for i in range(0, 1080, 120)])  # 120 satır bölünmeyecek kadar küçük
        t = time.perf_counter()
        tam = f(im)
        print(f"{ad} {(time.perf_counter() - t) * 1000:.1f} ms")
        assert (tam == parca).all(), ad
    for tur in videoefekt.KARISIMLAR:
        x, y = im.copy(), im.copy()
        videoefekt.karis(x, ust[:1001, :1500], 7, 30, tur)
        for i in range(0, 1001, 100):
            videoefekt.karis(y, ust[i:min(i + 100, 1001), :1500], 7, 30 + i, tur)
        assert (x == y).all(), tur

    a = video_uret(d / "a.mp4", 1920, 1080, n=60)
    p = V.bos()
    V.klip_ekle(p, a, V.bilgi(a))["doygunluk"] = 20
    V.ust_ekle(p, 0, a, V.bilgi(a)).update(boyut=0.3, x=0.8, y=0.7, perde=True)
    if WIN:
        from videomf import Yazici
    else:
        Yazici = V._CvYazici
    t0, c, y = time.perf_counter(), V.Cizer(1920, 1080), Yazici(d / "sirayla.mp4", 1920, 1080, 30, False, 8000000)
    for i in range(60):
        y.kare(c.kare(p, i))
    y.bitir()
    c.kapat()
    t1 = time.perf_counter()
    assert V.yaz(d / "b.mp4", p, {})
    print(f"1080p dışa aktarma: önce {(t1 - t0) / 60 * 1000:.1f}, şimdi {(time.perf_counter() - t1) / 60 * 1000:.1f} ms/kare")
    o = V.Okuyucu(str(d / "b.mp4"), V.bilgi(d / "b.mp4"), 1920, 1080)
    L = [sayi(o.kare(i / 30)) for i in range(0, 60, 7)]
    assert L == list(range(0, 60, 7)), L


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


def bekle(kosul, sure=20):
    bas = time.time()
    while not kosul():
        assert time.time() - bas < sure, "süre doldu"
        QTest.qWait(20)


def qdizi(im):
    return np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), -1, 4)[:, :im.width()]


def test_pencere(d):
    """Ana menüden açılır; videolar eklenir, sıralanır, oynar, kaydedilir, kare gönderilir, Tayf kapanınca geçici ses kalmaz."""
    uyarilar = []
    QMessageBox.warning = lambda *a: uyarilar.append(a[2])
    a, b = video_uret(d / "a.mp4", hz=440), video_uret(d / "b.mp4", 360, 640, 25, 50, 880, (40, 60, 210))
    w = uygulama.Pencere()
    w.menu_goster()
    w.bolume_git(9)
    p = w.video
    p.resize(1300, 820)
    assert p.isVisible() and p.bos_ekran.isVisible() and not p.ust_ana.isEnabled() and p.ozet() is None
    (d / "bozuk.mp4").write_bytes(b"video degil" * 100)
    p.ekle([a, d / "bozuk.mp4", b])
    bekle(lambda: not p.bekleyen)
    assert len(uyarilar) == 1 and "bozuk.mp4" in uyarilar.pop() and [Path(k["yol"]).name for k in p.p["klipler"]] == ["a.mp4", "b.mp4"]
    bekle(lambda: all(p.kucukler.get(str(y)) for y in (a, b)))
    if WIN:
        bekle(lambda: all(p.tepeler.get(str(y)) is not None for y in (a, b)))
        assert 0.4 < p.tepeler[str(a)][20:80].mean() < 0.6
    p.git(20)
    bekle(lambda: p.ekran.resim and sayi(qdizi(p.ekran.resim)) == 20)
    if cikti:
        p.grab().save(str(cikti / "video.png"))

    p.git(40)
    gorulen = []
    p.ekran.goster = lambda im, f=p.ekran.goster: (f(im), gorulen.append(p.kare))
    t = time.time()
    p.e_cal.trigger()
    bekle(lambda: p.kare >= 85)
    gecen = time.time() - t
    print("oynatma: 45 kare", round(gecen, 2), "sn, gösterilen", len(set(gorulen)), "aygıt:", p.calar.aygit or "yok")
    assert 1.2 < gecen < 4 and len(set(gorulen)) > 10 and gorulen == sorted(gorulen)
    p.git(110)
    bekle(lambda: not p.caliyor)
    assert p.kare == 119 and p.e_cal.isEnabled()

    c = p.cizgi  # kenarından çekerek kısaltma, bölme
    yer = lambda kare: QPoint(int(c.x(kare)), 60)
    kareler = lambda: [k["kare"] for k in p.p["klipler"]]

    def cek(a, *yollar):
        QTest.mousePress(c, Qt.LeftButton, pos=a)
        for b in yollar:
            c.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, b, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        QTest.mouseRelease(c, Qt.LeftButton, pos=yollar[-1])
    p.git(119)
    cek(yer(60) - QPoint(3, 0), yer(50), yer(45))
    assert abs(kareler()[0] - 45) <= 1 and kareler()[1] == 60 and p.kare == kareler()[0] - 1, (kareler(), p.kare)
    p.e_geri.trigger()
    cek(yer(0) + QPoint(3, 0), yer(20))
    a0 = p.p["klipler"][0]
    assert abs(a0["kare"] - 40) <= 1 and abs(a0["bas"] - (60 - a0["kare"]) / 30) < 1e-6 and p.kare == 0
    bekle(lambda: sayi(qdizi(p.ekran.resim)) == 60 - a0["kare"])
    p.e_geri.trigger()
    p.git(20)
    p.e_bol.trigger()
    assert kareler() == [20, 40, 60] and p.klip()["bas"] == 20 / 30
    p.e_bol.trigger()
    assert kareler() == [20, 40, 60], "klibin başında bölünmez"
    p.git(30)
    p.e_bas_kirp.trigger()
    assert kareler() == [20, 30, 60] and p.kare == 20
    bekle(lambda: sayi(qdizi(p.ekran.resim)) == 30)
    p.git(40)
    p.e_son_kirp.trigger()
    assert kareler() == [20, 20, 60]
    for _ in range(3):
        p.e_geri.trigger()
    assert kareler() == [60, 60]

    p.git(10)  # yazı: ekle, yaz, taşı, kısalt; klip kesilince onu izler
    p.e_yazi.trigger()
    assert p.yazi_kart.isVisible() and not p.klip_kart.isVisible() and not p.klip_isleri[0].isEnabled() and p.klip_isleri[3].isEnabled()
    p.y_metin.setPlainText("Merhaba ğüşıöç")
    p.y_boy.degisti.emit(20.0)
    p.adim()
    y = p.yazi()
    assert (y["yazi"], y["yer"], y["kare"], y["boy"]) == ("Merhaba ğüşıöç", 10, 90, 0.2)
    p.git(40)
    bekle(lambda: (qdizi(p.ekran.resim)[150:390, 200:760, :3].min(2) > 240).mean() > 0.05)
    r = p.ekran.kare_yeri()
    basla, bit = r.center().toPoint(), (r.center() + QPoint(3, int(r.height() * 0.3))).toPoint()
    QTest.mousePress(p.ekran, Qt.LeftButton, pos=basla)
    p.ekran.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, bit, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(p.ekran, Qt.LeftButton, pos=bit)
    assert p.yazi()["x"] == 0.5 and abs(p.yazi()["y"] - 0.8) < 0.02 and len(p.gecmis) == p.sira + 1
    yazi_y = c.yerler[0].ust + 10
    cek(QPoint(yer(50).x(), yazi_y), QPoint(yer(65).x(), yazi_y), QPoint(yer(70).x(), yazi_y))
    assert abs(p.yazi()["yer"] - 30) <= 1
    cek(QPoint(yer(p.yazi()["yer"] + 90).x() - 3, yazi_y), QPoint(yer(61).x(), yazi_y))
    assert p.yazi()["yer"] + p.yazi()["kare"] == 60, "klip sınırına yapışır"
    p.git(40)
    p.e_son_kirp.trigger()
    assert kareler() == [40, 60] and p.p["yazilar"][0]["kare"] == 40 - p.p["yazilar"][0]["yer"]
    (d / "a.srt").write_text("1\n00:00:00,500 --> 00:00:01,000\n<i>Bir</i>\n\n2\n00:00:01,000 --> 00:00:02,000\nİki\nsatır\n", encoding="utf-8")
    p.srt_yukle(d / "a.srt")
    p.y_boy.degisti.emit(6.0)
    p.adim()
    assert [(y["yazi"], y["yer"], y["kare"], y["boy"]) for y in p.p["yazilar"][1:]] == [("Bir", 15, 15, 0.06), ("İki\nsatır", 30, 30, 0.06)]
    if cikti:
        p.grab().save(str(cikti / "video-yazi.png"))
    p.sec(p.p["klipler"][0]["no"])
    p.oge_sil()
    assert [y["yazi"] for y in p.p["yazilar"]] == ["İki\nsatır"] and p.p["yazilar"][0]["yer"] == 0 and p.p["yazilar"][0]["kare"] == 20
    while p.sira:
        p.e_geri.trigger()
        if kareler() == [60, 60] and not p.p["yazilar"]:
            break

    p.sec(p.p["klipler"][1]["no"])  # geçiş, hız, renk, oran
    p.klip_kutulari["gecis"].setCurrentIndex(1)
    p.klip_kutulari["gecis"].activated.emit(1)
    assert V.toplam(p.p) == 105 and p.gecis_k.isEnabled()
    p.klip_kaydiricilari["isik"].degisti.emit(40.0)
    p.hiz_k.degisti.emit(150.0)
    p.hiz_k.degisti.emit(200.0)
    p.adim()
    assert (p.klip()["isik"], p.klip()["kare"], p.klip()["hiz"]) == (40, 30, 2.0)
    p._oran_yaz("dikey")
    assert (p.p["en"], p.p["boy"]) == (1080, 1920)
    p.git(20)
    p.e_dondur.trigger()
    assert not p.klip()["hiz"] and not p.hiz_k.isVisibleTo(p.klip_kart) and len(kareler()) == 4
    bekle(lambda: p.ekran.resim.height() == 960)
    for _ in range(4):
        p.e_geri.trigger()
    assert kareler() == [60, 60] and p.p["en"] == 640 and V.toplam(p.p) == 120, (kareler(), p.p)

    p.sec(p.p["klipler"][0]["no"])  # anahtar kareler
    p.efekt_k.activated[str].emit("Eski film")
    assert p.klip()["gren"] == 55 and p.klip_kaydiricilari["gren"].deger() == 55
    p.e_geri.trigger()
    p.gosterge_kart.kart.baslik.mousePressEvent(None)
    bekle(lambda: p.ekran.resim.width() > p.ekran.resim.height())
    gelen = []
    p.kare_isci.hazir.connect(lambda *_: gelen.append(1))
    p._klip_yaz(True, sicaklik=70, isik=20)  # öbür klibin rengini buna eşitleme
    bekle(lambda: gelen)
    p.e_yan.trigger()
    p.git(70)
    p.sec(p.p["klipler"][1]["no"])
    p.esit_d.click()
    bekle(lambda: not p.uzun)
    assert p.klip()["isik"] > 20 and p.ekran.yan, p.klip()
    if cikti:
        p.grab().save(str(cikti / "video-yan.png"))
    p.e_yan.trigger()
    assert not p.ekran.yan
    p.e_ikinci.trigger()  # duran görüntü ikinci pencerede büyük hazırlanır
    e = p.ekran.ikinci
    bekle(lambda: e.resim.width() > V.sigdir(p.p["en"], p.p["boy"], 960, 540)[0])
    assert e.isVisible() and p.e_ikinci.isChecked()
    e.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.NoModifier))
    assert p.kare == 71
    e.close()
    assert p.ekran.ikinci is None and not p.e_ikinci.isChecked()
    p.git(70)
    p.e_geri.trigger()
    p.e_geri.trigger()
    assert not p.p["klipler"][0]["isik"] and not p.p["klipler"][1]["isik"]
    p.git(20)
    p.sec(p.p["klipler"][0]["no"])
    p.kadraj_d.click()  # yeşil kutunun köşesini izle
    p._ekrana_basildi(QPointF(0.24, 0.76))
    bekle(lambda: not p.uzun)
    assert p.klip()["sigdirma"] == "doldur" and p.klip()["boyut"] == 1.4 and p.klip()["x"] > 0.6 and p.klip()["y"] < 0.4 and not p.kadraj_d.isChecked(), p.klip()
    p.e_geri.trigger()
    assert p.klip()["boyut"] == 1
    p.bant_sec.click()  # görüntüdeki yeşil kutunun rengi
    bekle(lambda: p.ekran.resim.pixelColor(40, p.ekran.resim.height() - 40).green() > 150)
    p._ekrana_basildi(QPointF(0.1, 0.9))
    assert p.bant_k.currentData() == "yesil" and not p.bant_sec.isChecked()
    p.bant_ayar[1].degisti.emit(-50.0)
    assert p.klip()["bant"] == {"yesil": [0.0, -50.0, 0.0]}
    p.tekerler["golge"].degisti.emit(200.0, 60.0)
    p.denge_isik["parlak"].degisti.emit(10.0)
    p.egri.ayarla([[0.0, 0.0], [0.5, 0.8], [1.0, 1.0]], "rgb")
    p.egri.degisti.emit()
    p.adim()
    assert p.klip()["denge"] == {"golge": [200.0, 60.0, 0.0], "parlak": [0.0, 0.0, 10.0]} and p.klip()["egri"] == {"rgb": [[0, 0], [0.5, 0.8], [1, 1]]}
    bekle(lambda: p.dalga.pixmap() is not None)
    if cikti:
        p.grab().save(str(cikti / "video-renk.png"))
    p.e_geri.trigger()
    p.e_bol.trigger()  # ham videonun rengi: kesilen iki parça birlikte değişir
    p.renk_yeri.setCurrentIndex(1)
    p.renk_yeri.activated.emit(1)
    p.klip_kaydiricilari["isik"].degisti.emit(30)
    p.tekerler["golge"].degisti.emit(200.0, 60.0)
    p.adim()
    assert p.p["medya"][p.klip()["yol"]]["renk"] == {"isik": 30, "denge": {"golge": [200.0, 60.0, 0.0]}} and not p.klip()["isik"] and not p.klip()["denge"]
    assert p.klip_kaydiricilari["isik"].deger() == 30
    p.renk_yeri.setCurrentIndex(0)
    p.renk_yeri.activated.emit(0)
    assert p.klip_kaydiricilari["isik"].deger() == 0 and "ayarlı" in p.renk_yeri.itemText(1)
    p.e_geri.trigger()
    p.e_geri.trigger()
    assert "renk" not in p.p["medya"][p.p["klipler"][0]["yol"]]
    p.sec(p.p["klipler"][0]["no"])
    p.e_kilit.trigger()  # kilitli klip değişmez, silinmez; kilidi açılınca değişir
    kilitli = json.dumps(p.p)
    p.klip_kaydiricilari["isik"].degisti.emit(30)
    p.adim()
    assert json.dumps(p.p) == kilitli and p.klip_kaydiricilari["isik"].deger() == 0
    p.klip_isleri[3].trigger()
    assert json.dumps(p.p) == kilitli and p.klip()["kilit"]
    p.e_kilit.trigger()
    p.e_gizle.trigger()
    assert p.klip()["gizli"] and "kilit" not in p.klip()
    if cikti:
        p.e_kilit.trigger()
        p.cizgi.grab().save(str(cikti / "kilit.png"))
        p.e_kilit.trigger()
    p.e_gizle.trigger()
    assert "gizli" not in p.klip()
    # birlikte seçme, kopyalama, işaret
    ilk = [k["no"] for k in p.p["klipler"]]
    p.sec(ilk[0])
    p.secime_kat(ilk[1])
    assert set(p.secilenler()) == set(ilk[:2]) and p.secili == ilk[1]
    p.kopyala()
    p.git(0)
    p.yapistir()
    assert len(p.p["klipler"]) == len(ilk) + 2 and len(p.secilenler()) == 2
    p.oge_sil()
    assert [k["no"] for k in p.p["klipler"]] == ilk
    p.hepsini_sec()
    assert len(p.secilenler()) >= len(ilk)
    p.git(5)
    p.isaretle()
    p.git(20)
    p.isarete(-1)
    assert p.kare == 5 and p.p["isaretler"] == [{"kare": 5, "ad": ""}]
    p.isaretle()
    assert not p.p["isaretler"]
    for _ in range(4):
        p.e_geri.trigger()
    p.sec(ilk[0])
    n, hiz = p.klip()["kare"], next(b for b, adlar in p.elmaslar if adlar == ("hiz",))
    p.git(10)
    hiz.click()
    p.git(40)
    hiz.click()
    p.hiz_k.degisti.emit(200)
    p.adim()
    assert p.klip()["kare"] < n and p.klip()["hiz"] == 1 and abs(p.klip()["anahtar"]["hiz"][1][1] - 2) < 1e-9
    p.anahtarlari_sil(("hiz",))
    p.ters_k.click()
    assert p.klip()["ters"]
    for _ in range(5):
        p.e_geri.trigger()
    assert p.klip()["kare"] == n and not p.klip()["anahtar"] and not p.klip()["ters"]
    p.maske_kart.kart.baslik.mousePressEvent(None)
    p.maske_sekil.setCurrentIndex(p.maske_sekil.findData("daire"))
    p.maske_sekil.activated.emit(1)
    assert p.klip()["maske"] == "daire" and len(p.ekran.tutamaclar) == 4
    bekle(lambda: p.ekran.resim.width() == p._boyut()[0])
    r = p.ekran.kare_yeri()

    def ekranda(*L):
        yer = [QPoint(round(r.x() + x * r.width()), round(r.y() + y * r.height())) for x, y in L]
        QTest.mousePress(p.ekran, Qt.LeftButton, pos=yer[0])
        for q in yer[1:]:
            p.ekran.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(q), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        QTest.mouseRelease(p.ekran, Qt.LeftButton, pos=yer[-1])
    ekranda((0.5, 0.5), (0.55, 0.5), (0.6, 0.4))
    k = p.klip()
    assert abs(k["maske_x"] - 0.6) < 0.01 and abs(k["maske_y"] - 0.4) < 0.01 and k["x"] == 0.5, k
    (x, y), en = p.ekran.tutamaclar[2], k["maske_en"]
    ekranda((x, y), (0.6 + (x - 0.6) * 1.5, y))
    assert abs(p.klip()["maske_en"] / en - 1.5) < 0.06 and p.secili == k["no"]
    p.maske_sekil.setCurrentIndex(p.maske_sekil.findData("kalem"))
    p.maske_sekil.activated.emit(3)
    for n in ((0.2, 0.2), (0.6, 0.2), (0.6, 0.7), (0.2, 0.2)):
        ekranda(n)
    k = p.klip()
    assert k["maske"] == "kalem" and len(k["maske_nokta"]) == 3 and abs(k["maske_x"] - 0.4) < 0.01 and p.cizilen is None
    p.maske_sekil.activated.emit(3)
    p.maske_sekil.setCurrentIndex(p.maske_sekil.findData("kalem"))
    p._maske_sec("kalem")
    p._cizimi_birak()
    assert p.klip()["maske"] == "kalem"
    p.izle_d.click()
    bekle(lambda: p.izlenen is None)
    if cikti:
        p.grab().save(str(cikti / "video-maske.png"))
    while p.klip()["maske"]:
        p.e_geri.trigger()
    p.e_ayar.trigger()
    assert p.ust()["yol"] == V.AYAR and p.liste.count() == 2 and not p.goruntu_kart.isVisibleTo(p.panel) and not p.e_uste.isEnabled()
    p.e_geri.trigger()
    p.sec(p.p["klipler"][0]["no"])
    p.git(10)
    elmas = {adlar: b for b, adlar in p.elmaslar}
    elmas["boyut",].click()
    p.git(50)
    p.yer_kaydiricilari["boyut"].degisti.emit(50.0)
    p.adim()
    assert p.klip()["anahtar"] == {"boyut": [[10, 1.0, "yumusak"], [50, 0.5, "yumusak"]]} and p.k_anahtarlar.isVisibleTo(p.panel)
    p.git(30)
    assert p.yer_kaydiricilari["boyut"].deger() == 75 and elmas["boyut",].hal == 1
    x, y = c._elmaslar()[1]
    cek(QPoint(round(x), y), QPoint(yer(45).x(), y), QPoint(yer(40).x(), y))
    assert [a[0] for a in p.klip()["anahtar"]["boyut"]] == [10, 40] and p.kare == 40 and elmas["boyut",].hal == 2
    p.anahtara(-1)
    assert p.kare == 10
    p.anahtar_gecisi("duz")
    r = p.ekran.kare_yeri()
    basla = r.center().toPoint()
    for bit in (basla, basla + QPoint(int(r.width() * 0.25), 0)):  # seçili klip önizlemede sürüklenir
        QTest.mousePress(p.ekran, Qt.LeftButton, pos=basla)
        p.ekran.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, bit, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        QTest.mouseRelease(p.ekran, Qt.LeftButton, pos=bit)
    assert abs(p.klip()["x"] - 0.75) < 0.01 and p.klip()["y"] == 0.5
    if cikti:
        p.grab().save(str(cikti / "video-anahtar.png"))
    p.anahtarlari_sil(("ses",))
    assert p.klip()["anahtar"]
    p.anahtarlari_sil()
    assert not p.klip()["anahtar"] and p.klip()["boyut"] == 1
    for _ in range(6):
        p.e_geri.trigger()
    assert not p.klip()["anahtar"] and p.klip()["x"] == 0.5

    p.git(30)  # üst katman
    p.bekleyen += 1
    p.isci.ekle(("ust", str(b)), lambda: V.bilgi(b))
    bekle(lambda: p.ust() and not p.bekleyen)
    u = p.ust()
    assert (u["yer"], u["kare"]) == (30, 60) and p.ust_kart.isVisibleTo(p.panel) and not p.gecis_kart.isVisibleTo(p.panel) and len(p.ekran.cerceve) == 4
    p.git(45)
    bekle(lambda: p.ekran.resim.width() == 960 and qdizi(p.ekran.resim)[140, 730, 2] > 180)
    if cikti:
        p.grab().save(str(cikti / "video-ust.png"))
    r = p.ekran.kare_yeri()
    p.sec(None)
    basla = QPoint(int(r.x() + r.width() * 0.76), int(r.y() + r.height() * 0.26))
    bit = basla - QPoint(int(r.width() * 0.5), 0)
    QTest.mousePress(p.ekran, Qt.LeftButton, pos=basla)
    p.ekran.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, bit, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(p.ekran, Qt.LeftButton, pos=bit)
    assert p.ust() and abs(p.ust()["x"] - 0.26) < 0.01
    p.perde_k.click()
    renk = QColor(p.ust()["perde_renk"])
    assert p.ust()["perde"] and p.perde_ayar.isVisibleTo(p.panel) and renk.red() > 180 > 90 > renk.green(), renk.name()
    p.perde_sec.click()
    bekle(lambda: qdizi(p.ekran.resim)[140, 250, 2] > 180)
    p._ekrana_basildi(QPointF(0.26, 0.26))
    assert not p.perde_sec.isChecked() and p.ust()["perde_renk"].startswith("#d")
    bekle(lambda: qdizi(p.ekran.resim)[140, 250, 0] > 180)
    p.e_uste.trigger()
    assert not p.p["ustler"] and len(p.p["klipler"]) == 3 and p.e_uste.text() == "Üst katmana taşı"
    p.e_uste.trigger()
    p.klip_isleri[2].trigger()
    p.klip_isleri[0].trigger()
    p.oge_sil()
    assert len(p.p["ustler"]) == 1
    while p.p["ustler"] or len(p.p["klipler"]) > 2:
        p.e_geri.trigger()

    import ses  # müzik ve seslendirme
    ses.yaz(d / "m.wav", np.full((2, 3 * HIZ), 0.25, np.float32), "WAV, 16 bit")
    p.git(15)
    w._muzik_videoya(str(d / "m.wav"))
    bekle(lambda: p.muzik() and p.tepeler.get(str(d / "m.wav")) is not None)
    olculen = []
    p._ses_olculdu = lambda x, f=p._ses_olculdu: olculen.append(x)
    p.duzey_d.click()
    bekle(lambda: olculen)
    assert olculen[0][0] > -60, olculen
    p.duzeye_getir(-23)
    bekle(lambda: not p.uzun)
    assert p.p["duzey"] and "dB" in p.duzey_d.text(), p.p["duzey"]
    if cikti:
        w_ = videopencere.SesYuksekligi(p, *olculen[0], p.p["duzey"])
        w_.show()
        w_.grab().save(str(cikti / "yukseklik.png"))
        w_.close()
    p.duzeye_getir(None)
    assert p.karisim_k["muzik"].isVisibleTo(p.panel)
    p.karisim_k["muzik"].degisti.emit(40.0)
    assert p.calinan.p["karisim"]["muzik"] == 0.4 and p.p["karisim"]["video"] == 1
    p.adim()
    p.e_geri.trigger()
    assert p.p["karisim"]["muzik"] == 1 and p.karisim_k["muzik"].deger() == 100
    p.sec(p.p["sesler"][0]["no"])
    assert p.m_uydur.isVisibleTo(p.muzik_kart)
    p.muzik_uydur()  # kısacık müzik olduğu gibi kalır
    bekle(lambda: not p.uzun)
    assert p.muzik()["yol"] == str(d / "m.wav")
    assert not p.p["duzey"]
    assert p.muzik_kart.isVisible() and (p.muzik()["yer"], p.muzik()["kare"]) == (15, 90) and p.liste.count() == 3 and not p.bekleyen
    p.m_kis.click()
    p.m_ses.degisti.emit(50.0)
    p.adim()
    assert p.muzik()["kis"] and p.muzik()["ses"] == 0.5
    if cikti:
        p.grab().save(str(cikti / "video-muzik.png"))
    p.git(20)
    [b for b, adlar in p.elmaslar if adlar == ("ses",)][-1].click()
    p.git(45)
    p.m_ses.degisti.emit(80.0)
    p.adim()
    assert [a[:2] for a in p.muzik()["anahtar"]["ses"]] == [[5, 0.5], [30, 0.8]] and p.m_anahtarlar.isVisibleTo(p.panel)
    if cikti:
        p.grab().save(str(cikti / "video-seskare.png"))
    p.e_bol.trigger()
    assert [s["kare"] for s in p.p["sesler"]] == [30, 60] and kareler() == [60, 60], "seçili müzik bölünür, klip değil"
    p.oge_sil()

    class SahteMikrofon:
        hiz = HIZ

        def __init__(self, ad, veri):
            self.veri = veri

        def kapat(self):
            pass
    p.mikrofon = SahteMikrofon
    p.git(30)
    p.e_kayit.trigger()
    assert p.caliyor and p.calinan.sessiz
    for _ in range(5):
        QTest.qWait(100)
        p._mikrofon_geldi(np.full((2, HIZ // 10), 0.3, np.float32))
    p.e_kayit.trigger()
    s = p.muzik()
    print("seslendirme", s["bas"], s["kare"])
    assert not p.caliyor and not p.calinan.sessiz and s["yer"] == p.kare == 30 and 3 < s["kare"] <= 15 and Path(s["yol"]).name == "Seslendirme.wav" and Path(s["yol"]).is_file()
    p.aktar(d / "muzikli.mp4")
    bekle(lambda: not p.yaziliyor, 60)
    assert not uyarilar
    if WIN:
        depo = V.SesDeposu()
        x = depo.coz(d / "muzikli.mp4")
        assert abs(x[HIZ // 4]).max() < abs(x[HIZ * 5 // 4 + np.arange(200)]).max()
        del x
        depo.kapat()
        p.sec(p.p["klipler"][0]["no"])
        p.e_ayir.trigger()
        assert p.p["klipler"][0]["ses"] == 0 and p.muzik()["kare"] == 60
        p.e_geri.trigger()
    while p.p["sesler"] or p.muzik():
        p.e_geri.trigger()

    c = p.cizgi  # ikinci klibi öne sürükle
    yer = lambda kare: QPoint(int(c.x(kare)), 60)
    QTest.mousePress(c, Qt.LeftButton, pos=yer(90))
    for x in (70, 5):
        c.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, yer(x), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(c, Qt.LeftButton, pos=yer(5))
    assert [Path(k["yol"]).name for k in p.p["klipler"]] == ["b.mp4", "a.mp4"] and p.klip()["yol"] == str(b)
    p.klip_isleri[1].trigger()
    assert [Path(k["yol"]).name for k in p.p["klipler"]] == ["a.mp4", "b.mp4"]
    p.klip_isleri[2].trigger()
    p.klip_isleri[3].trigger()
    assert len(p.p["klipler"]) == 2
    for _ in range(4):
        p.e_geri.trigger()
    assert [Path(k["yol"]).name for k in p.p["klipler"]] == ["a.mp4", "b.mp4"] and p.kaydedilmemis()
    p.sec(p.p["klipler"][0]["no"])
    if WIN:
        p.ses_k.degisti.emit(50.0)
        p.adim()
        assert p.p["klipler"][0]["ses"] == 0.5

    m, n = V.toplam(p.p), len(p.p["klipler"])
    p.hepsini_sec()
    p.grupla()
    assert len(p.p["klipler"]) == 1 and V.toplam(p.p) == m and p.e_gir.isEnabled() and not p.grup_serit.isVisible()
    grup = p.p["klipler"][0]["yol"]
    bekle(lambda: p.kucukler.get(grup) and (not WIN or p.tepeler.get(grup) is not None))
    p.git(20)
    p.gruba_gir(p.secili)
    assert len(p.p["klipler"]) == n and p.kare == 20 and p.grup_serit.isVisible() and len(p.kok["klipler"]) == 1
    p.sec(p.p["klipler"][0]["no"])
    p._klip_yaz(True, ayna=True)
    p.klip_kisalt(p.p["klipler"][-1]["no"], 1, -10)
    assert p.kok["klipler"][0]["yol"] != grup and p.kok["klipler"][0]["kare"] == m - 10
    p.e_geri.trigger()
    assert len(p.grup_yolu) == 1 and V.toplam(p.p) == m and p.p["klipler"][0]["ayna"]
    p.gruptan_cik()
    assert len(p.p["klipler"]) == 1 and p.kare == 20 and p.p["klipler"][0]["kare"] == m
    p.gruba_gir(p.p["klipler"][0]["no"])
    p.e_geri.trigger()
    p.e_geri.trigger()
    assert not p.grup_yolu and len(p.p["klipler"]) == n and p.p is p._butun()
    p.e_ileri.trigger()
    p.sec(p.p["klipler"][0]["no"])
    p.grubu_coz()
    assert len(p.p["klipler"]) == n and V.toplam(p.p) == m
    for _ in range(2):
        p.e_geri.trigger()
    assert len(p.p["klipler"]) == n
    p.sec(p.p["klipler"][0]["no"])

    if len({k["yol"] for k in p.p["klipler"]}) > 1:
        L = list({k["yol"]: k["no"] for k in p.p["klipler"]}.values())[:2]
        p._birlikte_sec(L[0], L)
        p._panel_goster()
        assert p.e_kamera.isEnabled()
        p._kameralar_eslesti(L, [0, 0.1])
        assert p.kamera_kart.isVisible() and p.kamera_dugmeler[0].isChecked() and len(p.p["kameralar"]) == 1
        ilk = len(p.p["klipler"])
        p.git(6)
        p.kamera_dugmeler[1].click()
        iki = len(p.p["klipler"])
        assert iki > ilk and p.kamera_dugmeler[1].isChecked()
        p.git(10)
        p.cal()
        p.kameraya_gec(0)
        assert p.caliyor and V.bul(p.p, p.kare)[0]["yol"] == p.p["kameralar"][0]["L"][0]["yol"]
        p.dur()
        p.e_geri.trigger()
        assert len(p.p["klipler"]) == iki
        p.e_geri.trigger()
        p.e_geri.trigger()
        assert not p.p["kameralar"] and len(p.p["klipler"]) >= ilk
        p.sec(p.p["klipler"][0]["no"])

    n = len(p.p["yazilar"])
    p.git(0)
    p.sekil_ekle("yildiz")
    y = V.oge_bul(p.p, p.secili)[1]
    assert y["sekil"] == "yildiz" and not p.cizgi.grup and len(p.p["yazilar"]) == n + 1
    p._yazi_yaz(aci=30.0)
    p.adim()
    p.baslik_ekle("İsim ve görev")
    assert len(p.p["yazilar"]) == n + 4 and len(p.cizgi.grup) == 2 and V.oge_bul(p.p, p.secili)[1]["yazi"] == "Ad Soyad"
    p.oge_sil()
    p.e_geri.trigger()
    p.e_geri.trigger()
    p.e_geri.trigger()
    p.e_geri.trigger()
    assert len(p.p["yazilar"]) == n
    p.sec(p.p["klipler"][0]["no"])

    p.proje = str(d / "is.tvd")
    assert p.kaydet() and not p.kaydedilmemis() and p.ozet()["durum"] == "Kaydedildi"
    p.aktar(d / "son.mp4")
    bekle(lambda: not p.yaziliyor, 60)
    assert abs(V.bilgi(d / "son.mp4")["sure"] - 4) < 0.1 and not uyarilar
    p.git(10)
    p.aralik_koy(0)
    p.git(24)
    p.aralik_koy(1)
    assert V.aralik(p.p) == (10, 25)
    s = videociz.VideoAktar(p, p.p)
    assert s.yalniz.isChecked() and s.secim()["ara"] == (10, 25) and s.uzanti() == ".mp4"
    s.tur.setCurrentIndex(s.tur.findData("ses"))
    assert s.uzanti() == ".mp3" and s.boy.isHidden() and not s.ses.isHidden()
    s.tur.setCurrentIndex(s.tur.findData("gif"))
    assert s.uzanti() == ".gif" and not s.gif_boy.isHidden()
    p.aktar(d / "yarim.mp4")
    p.aktar(d / "sira.gif", **{**s.secim(), "fps": 10})
    assert len(p.aktarmalar) == 2
    p._aktarmayi_durdur()
    bekle(lambda: not p.yaziliyor, 60)
    assert not (d / "yarim.mp4").exists() and (d / "sira.gif").stat().st_size > 1000
    s.deleteLater()
    p.aralik_koy(None)
    assert p.p["aralik"] is None

    p.git(33)
    p.gonder("tuval")
    bekle(lambda: w.studyo and w.studyo.s.w)
    im = qdizi(w.studyo.s.katmanlar[0].im)
    assert w.studyo.isVisible() and (w.studyo.s.w, w.studyo.s.h) == (640, 360) and sayi(im) == 33
    w.studyo.belge_birak()

    w.son_ac(str(d / "is.tvd"), 9)
    assert p.isVisible() and len(p.p["klipler"]) == 2
    p.sec(p.p["klipler"][0]["no"])
    p.oge_sil()
    p.kurtarma = d / "ara.tvd"
    V.proje_yaz(p.kurtarma, p.p)
    p.kurtar()
    assert len(p.p["klipler"]) == 1 and p.kaydedilmemis()
    p.egitim()
    p.acik_egitim.kapat()
    klasor = p.depo.klasor
    p.kayitli = p.gecmis[p.sira]
    assert w.close() and not (klasor and klasor.exists())


def test_pencere_dosya(d):
    """Projedeki video taşınınca pencerede bulunup bağlanır; paket sırada yazılır."""
    a, b = video_uret(d / "a.mp4", n=30, hz=0), video_uret(d / "b.mp4", n=30, hz=0)
    w = uygulama.Pencere()
    w.bolume_git(9)
    p = w.video
    p.resize(1300, 820)
    p.ekle([a, b])
    bekle(lambda: not p.bekleyen)
    p.sec(p.p["klipler"][0]["no"])
    p.grupla()
    p.gruba_gir(p.secili)
    V.proje_yaz(d / "p.tvd", p._butun())
    p.kayitli = p.gecmis[p.sira]
    (d / "yeni").mkdir()
    for y in (a, b):
        y.rename(d / "yeni" / y.name)
    p.kayiplari_bul, sakla = lambda: None, p.kayiplari_bul
    p.proje_yukle(d / "p.tvd")
    p.kayiplari_bul = sakla
    p.gruba_gir(p.p["klipler"][0]["no"])
    x = videopencere.KayipDosyalar(p, p._butun(), d)
    assert x.liste.topLevelItemCount() == 2 and not x.tamam.isEnabled()
    x.klasorde_ara(str(d))
    bekle(lambda: not x.durduran)
    assert len(x.bulunan) == 2 and x.tamam.isEnabled()
    if cikti:
        x.show()
        x.grab().save(str(cikti / "kayip.png"))
    x.accept()
    p.yeniden_bagla(x.bulunan)
    assert not p.grup_yolu and p.kaydedilmemis_mi()
    p.git(5)
    bekle(lambda: sayi(qdizi(p.ekran.resim)) == 5)
    p.paketle(d)
    bekle(lambda: not p.yaziliyor)

    ad = p.p["klipler"][1]["yol"]  # kaynak penceresi: parça seç, araya ekle, üzerine yaz
    p.kaynak_ac(ad)
    k = p.kaynak
    bekle(lambda: k.ekran.resim and sayi(qdizi(k.ekran.resim)) == 0)
    k.git(10)
    k.isaretle(0)
    k.git(19)
    k.isaretle(1)
    if cikti:
        bekle(lambda: sayi(qdizi(k.ekran.resim)) == 19)
        k.grab().save(str(cikti / "kaynak.png"))
        p.grab().save(str(cikti / "liste.png"))
    p.git(5)
    k.dugmeler["araya"].click()
    assert [x["kare"] for x in p.p["klipler"]] == [5, 10, 25, 30] and p.kare == 15 and abs(p.klip()["bas"] - 10 / 30) < 1e-6
    k.dugmeler["ustune"].click()
    assert [x["kare"] for x in p.p["klipler"]] == [5, 10, 10, 15, 30] and p.kare == 25
    k.ne.setCurrentIndex(1)
    k.dugmeler["katman"].click()
    assert p.ust() and (p.ust()["yer"], p.ust()["kare"], p.ust()["ses"]) == (25, 10, 0)
    k.cal()
    bekle(lambda: k.kare > 25 or not k.caliyor)
    k.close()
    assert p.kaynak is None
    p.etiketle(ad, "Kamera iki")
    p.ara.setText("iki")
    assert [p.liste.item(i).isHidden() for i in range(p.liste.count())].count(False) == 1 and p.suz_yeri.isVisible()
    p.ara.clear()
    p.suz.setCurrentIndex(p.suz.findData("dizi"))
    assert [p.liste.item(i).isHidden() for i in range(p.liste.count())].count(False) == 1
    p.suz.setCurrentIndex(0)

    y = video_uret(d / "iki.mp4", n=20, hz=0, renk=(20, 20, 220))  # sahnelere bölme
    q = V.bos()
    for x in (a.parent / "yeni" / a.name, y):
        V.klip_ekle(q, x, V.bilgi(x))
    V.yaz(d / "tek.mp4", q, {})
    p.kayitli = p.gecmis[p.sira]
    p._belge(V.bos(), "x")
    p.ekle([d / "tek.mp4"])
    bekle(lambda: not p.bekleyen)
    p.e_sahne.trigger()
    bekle(lambda: not p.uzun)
    assert [x["kare"] for x in p.p["klipler"]] == [30, 20] and p.uzun_d.isHidden() and len(p.secilenler()) == 2

    import ses  # müziği videonun süresine uydurma
    cv2.imwrite(str(d / "f.png"), np.full((360, 640, 3), 90, np.uint8))
    ses.yaz(d / "sarki.wav", sarki(40).T / 32768, "WAV, 16 bit")
    p.ekle([d / "f.png"])
    bekle(lambda: not p.bekleyen)
    p.p["klipler"][-1]["kare"] = 1000
    p.adim()
    p.git(0)
    p.ekle([d / "sarki.wav"])
    bekle(lambda: p.p["sesler"])
    p.sec(p.p["sesler"][0]["no"])
    p.m_uydur.click()
    bekle(lambda: not p.uzun)
    m = p.muzik()
    assert "(0.35).wav" in m["yol"] and Path(m["yol"]).is_file() and 900 < m["kare"] <= 1050 and m["bas"] == 0, m
    L = list(d.glob("* paketi/*.tvd"))
    assert len(L) == 1 and not V.proje_oku(L[0])[1] and len(list(L[0].parent.glob("Dosyalar/*.mp4"))) == 2
    p.kayitli = p.gecmis[p.sira]
    assert w.close()


def test_bol():
    p = V.bos()
    p["medya"]["a"] = {"sure": 10.0}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 2.0, "kare": 90, **V.KLIP}]
    assert V.bol(p, 0) is None and V.bol(p, 90) is None
    assert V.bol(p, 30) == {"no": 2, "yol": "a", "bas": 3.0, "kare": 60, **V.KLIP} and p["klipler"][0]["kare"] == 30
    assert V.kisalt(p, 2, -1, -500) == -90 and p["klipler"][1]["bas"] == 0 and p["klipler"][1]["kare"] == 150, "başı videonun başına dek geri uzar"
    assert V.kisalt(p, 2, 1, 999) == 150 and V.kisalt(p, 2, 1, -999) == -299 and V.kisalt(p, 1, -1, 99) == 29
    assert [k["kare"] for k in p["klipler"]] == [1, 1]


def test_yazi(d):
    """Yazı görüntüye işlenir, hareketleri çalışır, klip değişince görüntüsünü izler, dosyaları geri okunur."""
    import videoyazi as Y
    p = V.bos()
    p["medya"]["a"] = {"en": 640, "boy": 360, "fps": 30, "sure": 10.0, "ses": False, "donus": 0}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 100, **V.KLIP}, {"no": 2, "yol": "a", "bas": 5.0, "kare": 100, **V.KLIP}]
    y = V.yazi_ekle(p, 10, "Selam\nDünya", kare=60, renk="#ff0000", zemin="yok", boy=0.2)
    yaz, siyah = Y.Yazici(640, 360), np.zeros((360, 640, 4), np.uint8)
    for hareket in Y.HAREKETLER:
        y["hareket"] = hareket
        dolu = []
        for i in (0, 30, 59):
            im = siyah.copy()
            yaz.isle(im, y, i, 30)
            assert not im[..., :2].max() > 3, "yalnız kırmızı"
            dolu.append(int(im[..., 2].astype(int).sum()))
        assert dolu[1] > 1e6 and (dolu[0] == dolu[1] if hareket == "yok" else dolu[0] < dolu[1] * 0.8 and dolu[2] < dolu[1] * 0.9), (hareket, dolu)
    k = Y.kutu(y, 640, 360)
    dolu = np.argwhere(im[..., 2] > 0)
    assert abs(k.center().x() - 0.5) < 1e-6 and k.top() * 360 <= dolu[:, 0].min() and dolu[:, 0].max() <= k.bottom() * 360
    a, b = Y.kutu(y, 640, 360), Y.kutu(y, 1920, 1080)
    assert abs(a.width() - b.width()) < 0.02 and abs(a.height() - b.height()) < 0.02, "önizleme ve dışa aktarma aynı"
    for x in (-50, 600):  # görüntüden taşan yazı
        Y.bindir(siyah.copy(), np.full((50, 100, 4), 255, np.uint8), x, -20)

    def dene(yer, kare, degistir):
        q = json.loads(json.dumps(p))
        q["yazilar"][0].update(yer=yer, kare=kare)
        eski = json.loads(json.dumps(q))
        degistir(q)
        n = V.esle(eski, q)
        return n or (q["yazilar"][0]["yer"], q["yazilar"][0]["kare"])
    sil = lambda q: q["klipler"].pop(0)
    assert dene(10, 60, sil) == 1 and dene(110, 50, sil) == (10, 50) and dene(80, 50, sil) == (0, 30)
    assert dene(110, 50, lambda q: q["klipler"].reverse()) == (10, 50)
    assert dene(20, 60, lambda q: V.bol(q, 50)) == (20, 60), "bölünce yazı yerinde durur"
    assert dene(20, 60, lambda q: V.kisalt(q, 1, -1, 30)) == (0, 50) and dene(20, 60, lambda q: V.kisalt(q, 1, 1, -50)) == (20, 30)
    assert dene(150, 90, lambda q: V.kisalt(q, 1, 1, -50)) == (100, 90), "videodan taşan kısım durur"

    for ek, icerik in (("srt", "1\r\n00:00:01,500 --> 00:00:02,000\r\nÇok <b>iyi</b>\r\n\r\n".encode("cp1254")), ("vtt", "WEBVTT\n\n00:01.500 --> 00:02.000 align:left\nÇok iyi\n".encode())):
        (d / f"a.{ek}").write_bytes(icerik)
        assert Y.srt_oku(d / f"a.{ek}") == [(1.5, 2.0, "Çok iyi")]
    L = [(0.0, 1.25, "bir"), (3601.001, 3602.0, "iki\nüç")]
    Y.srt_yaz(d / "b.srt", L)
    assert Y.srt_oku(d / "b.srt") == L
    try:
        (d / "c.srt").write_text("yok")
        Y.srt_oku(d / "c.srt")
        raise AssertionError
    except ValueError:
        pass
    V.yazi_ekle(p, 5, "alt", True, boy=0.07)
    assert V.yazi_ekle(p, 50, "alt 2", True)["boy"] == 0.07, "yeni altyazı öncekilere benzer"
    assert [(x["yer"], x["kare"]) for x in p["yazilar"][1:]] == [(5, 45), (50, 90)], "iki altyazı üst üste binmez"
    assert V.yazi_ekle(p, 20, "ara", True)["kare"] == 30
    V.proje_yaz(d / "y.tvd", p)
    assert V.proje_oku(d / "y.tvd")[0]["yazilar"] == p["yazilar"]


def test_gecis(d):
    """Geçişte klipler üst üste biner; hız, donuk kare, fotoğraf, renk ve yerleşim kareye ve sese doğru geçer."""
    import videoefekt as F
    a, b = video_uret(d / "a.mp4", hz=440), video_uret(d / "b.mp4", 640, 360, 30, 60, 880, (40, 60, 210))
    p = V.bos()
    for y in (a, b):
        V.klip_ekle(p, y, V.bilgi(y))
    k1, k2 = p["klipler"]
    c = V.Cizer(640, 360)
    orta = lambda i: c.kare(p, i)[180, 320, :3].astype(int)
    ilk, son = orta(0), orta(119)
    k2.update(gecis="erime", gecis_sure=0.5)
    assert V.toplam(p) == 105 and [n for _, n in V.baslangiclar(p)] == [0, 45] and V.bul(p, 50)[0] is k2
    assert abs(orta(44) - ilk).max() < 5 and abs(orta(60) - son).max() < 5 and abs(orta(52) - (ilk + son) / 2).max() < 14
    for tur in F.GECISLER:
        k2["gecis"] = tur
        for i in (45, 52, 59):
            assert c.kare(p, i).shape == (360, 640, 4)
    k2["gecis"] = "siyah"
    assert orta(52).max() < 40
    k2["gecis"] = "sil"
    im = c.kare(p, 52)
    assert abs(im[180, 10, :3].astype(int) - son).max() < 5 and abs(im[180, -10, :3].astype(int) - ilk).max() < 5
    assert V.bol(p, 46) is None and V.bol(p, 50) is None and V.bol(p, 35) is None and V.toplam(p) == 105, "geçişin dibinden bölünmez"
    assert V.bol(p, 25) and V.toplam(p) == 105
    del p["klipler"][1]
    k1["kare"] = 60
    k2["kare"] = 10
    assert V.ortusme(p, k1, k2) == 5
    k2.update(kare=60, gecis="yok")

    k1["gecis"], p["karart"] = "erime", True
    assert orta(0).max() < ilk.max() * 0.2 and orta(119).max() < 5 and abs(orta(60) - son).max() < 5
    k1["gecis"], p["karart"] = "yok", False

    V.hizlandir(p, k1, 2.0, 2.0)
    assert k1["kare"] == 30 and [sayi(c.kare(p, i)) for i in (0, 10, 29)] == [0, 20, 58]
    y = V.yazi_ekle(p, 45, "b'nin yarısı", kare=10)
    eski = json.loads(json.dumps(p))
    V.hizlandir(p, k2, 0.5, 2.0)
    assert V.esle(eski, p) == 0 and (p["yazilar"][0]["yer"], p["yazilar"][0]["kare"]) == (60, 20), p["yazilar"]
    V.hizlandir(p, k2, 1.0, 2.0)
    q = V.bol(p, 10)
    assert abs(q["bas"] - 20 / 30) < 1e-9 and V.kisalt(p, q["no"], -1, -99) == -10 and q["bas"] < 1e-9
    del p["klipler"][1]
    k1["kare"] = 30
    don = V.dondur(p, 10)
    assert [k["kare"] for k in p["klipler"]] == [10, 60, 20, 60] and [sayi(c.kare(p, i)) for i in (9, 10, 40, 69, 70)] == [18, 20, 20, 20, 20]
    assert V.kisalt(p, don["no"], 1, 500) == 500 and V.kisalt(p, don["no"], -1, 550) == 550

    r = np.zeros((300, 200, 3), np.uint8)
    r[:150] = 255
    import cv2
    cv2.imwrite(str(d / "foto.png"), r)
    foto = V.klip_ekle(p, d / "foto.png", V.bilgi(d / "foto.png"))
    n = V.klip_bul(p, foto["no"])[1]
    assert foto["kare"] == 150 and V.kisalt(p, foto["no"], 1, 999) == 999
    im = c.kare(p, n + 100)
    assert im[20, 320, 0] == 255 and im[-20, 320, 0] == 0 and not im[:, 100].any()
    foto["don"] = 90
    im = c.kare(p, n)
    assert im[180, 560, 0] == 255 and im[180, 80, 0] == 0
    foto["ayna"] = True
    assert c.kare(p, n)[180, 80, 0] == 255
    foto.update(don=0, ayna=False, sigdirma="doldur", kay=-100)
    assert c.kare(p, n)[..., 0].min() == 255
    foto["kay"] = 100
    assert not c.kare(p, n)[..., :3].any()
    foto.update(sigdirma="bulanik", kay=0)
    im = c.kare(p, n)
    assert im[10, 20, 0] > 100 and im[10, 320, 0] == 255
    for h in F.HAREKETLER:
        foto["hareket"] = h
        assert c.kare(p, n + 40).shape == (360, 640, 4)
    c.kapat()

    x = np.full((8, 8, 4), (60, 120, 180, 255), np.uint8)
    assert (F.renk(x, 0, 0, 0, 0) == x).all() and len(set(F.renk(x, 0, 0, 0, -100)[0, 0, :3])) == 1
    assert F.renk(x, 50, 0, 0, 0)[0, 0, 1] > 140 and F.renk(x, 0, 0, 80, 0)[0, 0, 2] > 190 > 60 > F.renk(x, 0, 0, 80, 0)[0, 0, 0]
    x = np.zeros((360, 640, 4), np.uint8)  # efektler: hepsi görüntüyü değiştirir, boyla orantılı, kareyi bozmaz
    x[..., 3] = 255
    x[:, 320:, :3] = (90, 160, 230)
    cv2.circle(x, (160, 180), 60, (250, 250, 250, 255), -1)
    bos, iki = dict.fromkeys(F.EFEKTLER, 0), cv2.resize(x, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    assert F.efekt(x, bos, 0) is x
    for ad in F.EFEKTLER:
        y = F.efekt(x, {**bos, ad: 60}, 3)
        z = cv2.resize(F.efekt(iki, {**bos, ad: 60}, 3), (640, 360), interpolation=cv2.INTER_AREA)
        fark = abs(y.astype(int) - x)[..., :3].mean(), abs(y.astype(int) - z)[..., :3].mean()
        print("efekt", ad, np.round(fark, 2))
        assert y.shape == x.shape and (y[..., 3] == 255).all() and fark[0] > 0.02 and fark[1] < max(3, fark[0] * 0.75), (ad, fark)
        assert (F.efekt(x, {**bos, ad: 100}, 3)[..., 3] == 255).all() and F.efekt(x[:3, :5], {**bos, ad: 100}, 0).shape == (3, 5, 4)
    assert (F.efekt(x, {**bos, "gren": 50}, 1) == F.efekt(x, {**bos, "gren": 50}, 1)).all() and (F.efekt(x, {**bos, "gren": 50}, 1) != F.efekt(x, {**bos, "gren": 50}, 2)).any()
    x = np.zeros((1, 256, 4), np.uint8)
    x[0, :, :3] = np.arange(256)[:, None]
    for g in (*F.GORUNUMLER.values(), (0, 100, 0, 0), (0, -100, 0, 0)):
        assert (np.diff(F.renk(x, *g)[0, :, 1].astype(int)) >= 0).all(), g
    p["oran"] = "dikey"
    V.boyutla(p)
    assert (p["en"], p["boy"]) == (1080, 1920)
    foto.update(isik=30, gecis="kay", mozaik=20, anahtar={"bulanik": [[0.0, 0.0, "duz"], [30.0, 80.0, "yumusak"]]})
    V.proje_yaz(d / "g.tvd", p)
    q, eksik = V.proje_oku(d / "g.tvd")
    for y, z in zip(p["klipler"] + p["yazilar"], q["klipler"] + q["yazilar"]):
        z["no"] = y["no"]  # numaralar yeniden verilir
    assert q == p and not eksik


def test_anahtar(d):
    """Anahtar kareler: ara değerler, bölme ve kısaltmada yerinde kalma, görüntüye ve yazıya işlenme, dosyaya yazılma."""
    import anahtar as A
    o = {"kare": 100, "v": 5.0, "anahtar": {}}
    assert A.oku(o, "v", 3) == 5 and A.coz(o, 3) is o
    A.yaz(o, "v", 10, 0.0)
    A.yaz(o, "v", 30, 10.0)
    A.yaz(o, "v", 50, 20.0)
    A.gecis_yaz(o, 10, "duz")
    A.gecis_yaz(o, 30, "dur")
    assert [A.oku(o, "v", t) for t in (0, 10, 15, 30, 49, 50, 90)] == [0, 0, 2.5, 10, 10, 20, 20]
    t = np.arange(-5, 70) + 0.25
    A.gecis_yaz(o, 10, "yumusak")
    assert np.allclose(A.deger(o["anahtar"]["v"], t), [A.oku(o, "v", x) for x in t])
    kopya = dict(o)
    A.tasi(o, 50, 30)
    assert [a[:2] for a in o["anahtar"]["v"]] == [[10, 0], [30, 20]] and len(kopya["anahtar"]["v"]) == 3, "kopyası değişmez"
    A.sil(o, "v", 10)
    A.sil(o, "v", 30)
    assert o["v"] == 20 and not o["anahtar"]

    p = V.bos()
    import cv2
    cv2.imwrite(str(d / "f.png"), np.full((360, 640, 3), 255, np.uint8))
    k = V.klip_ekle(p, d / "f.png", V.bilgi(d / "f.png"))
    p.update(en=640, boy=360)
    c = V.Cizer(640, 360)

    def kutu(i):
        y, x = np.nonzero(c.kare(p, i)[..., 0] > 128)
        return x.min(), y.min(), x.max() + 1, y.max() + 1
    k["boyut"] = 0.5
    assert kutu(0) == (160, 90, 480, 270)
    A.yaz(k, "x", 0, 0.25)
    A.yaz(k, "x", 60, 0.75)
    assert kutu(0) == (0, 90, 320, 270) and kutu(30) == (160, 90, 480, 270) and kutu(149) == (320, 90, 640, 270)
    yeni = V.bol(p, 30)
    assert kutu(29)[0] < kutu(30)[0] == 160 < kutu(45)[0] and kutu(60)[0] == 320 and A.anlar(yeni) == [30]
    assert V.kisalt(p, yeni["no"], -1, 10) == 10 and A.anlar(yeni) == [20] and V.kisalt(p, yeni["no"], -1, -10) == -10
    del p["klipler"][1]
    don = V.dondur(p, 15)
    assert not don["anahtar"] and kutu(15) == kutu(40) and 0 < kutu(15)[0] < 160
    p["klipler"] = [k]
    k.update(anahtar={}, kare=60, x=0.5, aci=90, boyut=0.25)
    assert kutu(0) == (320 - 45, 180 - 80, 320 + 45, 180 + 80)
    k.update(aci=0, boyut=1.0, opak=0.5)
    assert abs(int(c.kare(p, 0)[180, 320, 0]) - 128) <= 1
    k.update(sigdirma="bulanik", boyut=0.5, opak=1.0)
    im = c.kare(p, 0)
    assert im[180, 320, 0] == 255 and 150 < im[20, 20, 0] < 200, "zemini yerinde kalır"
    k.update(sigdirma="sigdir", boyut=0.05)
    y = V.yazi_ekle(p, 10, "O", kare=40, boy=0.1, zemin="yok", hareket="yok")
    A.yaz(y, "x", 0, 0.2)
    A.yaz(y, "x", 30, 0.8)
    A.yaz(y, "boy", 0, 0.1)
    A.yaz(y, "boy", 30, 0.4)
    k["opak"] = 0.0
    a, b = kutu(10), kutu(45)
    assert abs((a[0] + a[2]) / 2 - 128) < 4 and abs((b[0] + b[2]) / 2 - 512) < 4 and b[3] - b[1] > 3 * (a[3] - a[1])
    eski = json.loads(json.dumps(p))
    V.kisalt(p, k["no"], -1, 20)
    V.esle(eski, p)
    y = p["yazilar"][0]
    assert y["yer"] in (0, 10), y
    c.kapat()
    V.proje_yaz(d / "a.tvd", p)
    q, _ = V.proje_oku(d / "a.tvd")
    assert q["klipler"][0]["anahtar"] == k["anahtar"] and q["yazilar"][0]["anahtar"] == y["anahtar"] != {}


def test_renklendir(d):
    """Eğri, renk dengesi, LUT; ayar katmanı altındaki her şeye uygulanır."""
    import cv2
    import dosya
    import islem
    import videoefekt as F
    x = np.zeros((4, 256, 4), np.uint8)
    x[..., :3] = np.arange(256)[None, :, None]
    x[..., 3] = 255
    k = {**V.KLIP}
    assert (F.renklendir(x, k) == x).all()
    y = F.renklendir(x, {**k, "egri": {"rgb": [[0.0, 0.0], [0.5, 0.7], [1.0, 1.0]], "b": [[0.0, 0.2], [1.0, 1.0]]}})[0]
    assert abs(int(y[128, 2]) - 179) <= 2 and y[0, 0] > 60 and y[0, 2] == 0 and (np.diff(y[:, 2].astype(int)) >= 0).all() and (y[..., 3] == 255).all()
    y = F.renklendir(x, {**k, "denge": {"golge": [0.0, 100.0, 0.0]}})[0].astype(int)  # gölgeler kırmızıya
    assert y[40, 2] > 60 and y[40, 0] < 40 and abs(y[250, :3] - 250).max() <= 2
    y = F.renklendir(x, {**k, "denge": {"parlak": [240.0, 0.0, -60.0]}})[0].astype(int)
    assert y[250, 1] < 225 and abs(y[20, 1] - 20) <= 1
    renkler = np.uint8([[[40, 40, 200, 255], [40, 190, 40, 255], [200, 60, 40, 255], [128, 128, 128, 255], [40, 200, 210, 255]]])  # kırmızı, yeşil, mavi, gri, sarı
    assert [F.bant_bul(renkler[:, i:i + 1]) for i in range(5)] == ["kirmizi", "yesil", "mavi", None, "sari"]
    y = F.renklendir(renkler, {**k, "bant": {"yesil": [0.0, -100.0, 0.0]}})[0].astype(int)
    assert np.ptp(y[1, :3]) < 12 and abs(y[[0, 2, 3, 4]] - renkler[0, [0, 2, 3, 4]]).max() <= 4, y
    y = F.renklendir(renkler, {**k, "bant": {"kirmizi": [100.0, 0.0, 0.0], "mavi": [0.0, 0.0, 60.0]}})[0].astype(int)
    assert y[0, 1] > 70 > 45 > y[0, 0] and y[2, :3].sum() > 380 and abs(y[[1, 3]] - renkler[0, [1, 3]]).max() <= 4, y
    im = cv2.resize(np.random.default_rng(3).integers(20, 235, (6, 10, 4), np.uint8), (640, 360), interpolation=cv2.INTER_CUBIC)
    for ay in ({"isik": 30, "kontrast": -20, "sicaklik": 40, "doygunluk": -30}, {"denge": {"golge": [200.0, 40.0, 0.0]}}):  # rengi örneğe eşitleme
        ornek = F.renklendir(im, {**k, **ay})
        y = F.renklendir(im, {**k, **videoesit.esitle(cv2.copyMakeBorder(ornek, 80, 80, 0, 0, cv2.BORDER_CONSTANT), im, k)})
        assert abs(y.astype(int) - ornek).mean() < 1.2 < abs(im.astype(int) - ornek).mean()
    islem.LUT_KLASOR = d / "lut"
    g = np.linspace(0, 1, 9)
    metin = "LUT_3D_SIZE 9\n" + "\n".join(f"{r ** 1.5:.6f} {q:.6f} {1 - b:.6f}" for b in g for q in g for r in g)  # maviyi ters çevirir
    ad = dosya.lut_sakla("deneme", metin)
    im = np.random.default_rng(1).integers(0, 256, (90, 160, 4), np.uint8)
    y = F.renklendir(im, {**k, "lut": ad})
    z = islem.lut_uygula(im[..., 2::-1].astype(np.float32) / 255, islem.lut_tablosu(ad)) * 255
    assert abs(y[..., 2::-1] - z).max() < 1.6 and (y[..., 3] == im[..., 3]).all()
    assert abs(F.renklendir(im, {**k, "lut": ad, "lut_guc": 50})[..., 0].astype(int) - 127).max() <= 2 and (F.renklendir(im, {**k, "lut": "yok.cube"}) == im).all()
    assert F.dalga(im).shape == (128, 256, 4)

    cv2.imwrite(str(d / "a.png"), np.full((360, 640, 3), 100, np.uint8))
    p = V.bos()
    V.klip_ekle(p, d / "a.png", V.bilgi(d / "a.png"))
    p.update(en=640, boy=360)
    u = V.ust_ekle(p, 0, d / "a.png", p["medya"][str(d / "a.png")])
    u["isik"] = 50
    a = V.ayar_ekle(p, 30)
    a.update(doygunluk=-100, lut=ad, bant={"mavi": [10.0, -20.0, 5.0]}, denge={"orta": [10.0, 20.0, 5.0]}, egri={"g": [[0.0, 0.0], [1.0, 0.5]]})
    c = V.Cizer(640, 360)
    once, sonra = c.kare(p, 29), c.kare(p, 31)
    assert once[180, 30, 0] == 100 != once[90, 480, 0]
    for y, q in ((180, 30), (90, 480)):
        assert abs(int(sonra[y, q, 0]) - int(F.renklendir(once[y:y + 1, q:q + 1], a)[0, 0, 0])) <= 1, "alttaki katmana da işler"
    a["opak"] = 0.0
    assert (c.kare(p, 31) == once).all()
    p["medya"][str(d / "a.png")]["renk"] = {"doygunluk": -40, "lut": ad, "bant": {"mavi": [0.0, 20.0, 0.0]}}  # ham videonun rengi bütün kliplere işler
    x = c.kare(p, 29)
    assert x[180, 30, 0] != 100 and x[90, 480, 0] != once[90, 480, 0]
    import videodosya
    V.medyaya(p, d / "a.png", V.bilgi(d / "a.png"))
    assert p["medya"][str(d / "a.png")]["renk"]["lut"] == ad and videodosya._lutlar(p) == {ad}
    c.kapat()
    V.proje_yaz(d / "r.tvd", p)
    x = c.kare(p, 31).copy()  # gizli katman görünmez, gizli klip siyahtır; ikisi de projede kalır
    V.hal_yaz(p, [a["no"], u["no"]], "gizli", True)
    c.kapat()
    assert (c.kare(p, 31)[90, 480] == c.kare(p, 31)[180, 30]).all() and (c.kare(p, 31) != x).any()
    V.hal_yaz(p, [p["klipler"][0]["no"]], "gizli", True)
    assert not c.kare(p, 31)[..., :3].any()
    V.hal_yaz(p, [u["no"]], "kilit", True)
    eski = json.loads(json.dumps(p))
    p["ustler"][0]["gizli"] = False
    assert not V.kilidi_bozan(eski, p)
    p["ustler"][0]["yer"] += 1
    assert V.kilidi_bozan(eski, p)
    p = eski
    c.kapat()
    V.proje_yaz(d / "r.tvd", p)
    q, eksik = V.proje_oku(d / "r.tvd")
    for y, z in zip(p["klipler"] + p["ustler"], q["klipler"] + q["ustler"]):
        z["no"] = y["no"]
    assert q == p and not eksik


def test_maske(d):
    """Maskenin şekli, iki işi, klibin yeriyle birlikte gitmesi ve görüntüyü izlemesi."""
    import cv2
    import videomaske as M
    x = np.zeros((360, 640, 4), np.uint8)
    k = {**V.KLIP, "maske": "kutu", "maske_yumusak": 0}
    m = M.resim(k, x)
    assert m[180, 320] == 255 and m[180, 150] == 0 and abs(int(m.astype(float).mean()) - 64) <= 1
    assert (M.resim({**k, "maske_ters": True}, x) == 255 - m).all()
    m = M.resim({**k, "maske": "daire", "maske_yumusak": 50}, x)
    assert m[180, 320] > 240 and m[0, 0] == 0 and 60 < m[180, 160] < 190
    m = M.resim({**k, "maske_aci": 90.0, "maske_en": 0.25, "maske_boy": 0.25}, x)  # 160×90 dik durur
    assert m[180 + 70, 320] == 255 and m[180, 320 + 60] == 0
    c = M.cizilen([(0.1, 0.2), (0.5, 0.2), (0.1, 0.6)])
    assert np.allclose(M.cevre({**k, **c}, 1, 1), [(0.1, 0.2), (0.5, 0.2), (0.1, 0.6)], atol=1e-3) and M.cizilen([(0.1, 0.1), (0.2, 0.1), (0.3, 0.1)]) is None
    assert M.sadelestir([[t, abs(t - 5)] for t in range(11)], 0.01) == [[0, 5], [5, 0], [10, 5]]

    # maskenin içindeki kare 60 karede sağa kayar, büyür
    rng = np.random.default_rng(3)
    zemin, nesne = (cv2.resize(rng.integers(0, 256, (b // 8, a // 8, 3), np.uint8), (a, b), interpolation=cv2.INTER_CUBIC) for a, b in ((640, 360), (120, 120)))
    Y = V._CvYazici(d / "iz.mp4", 640, 360, 30, False, 1)
    for i in range(60):
        im, b = (zemin // 3).copy(), 120 + i
        im[100:100 + b, 80 + 4 * i:80 + 4 * i + b] = cv2.resize(nesne, (b, b))
        Y.kare(cv2.cvtColor(im, cv2.COLOR_BGR2BGRA))
    Y.bitir()
    p = V.bos()
    kl = V.klip_ekle(p, d / "iz.mp4", V.bilgi(d / "iz.mp4"))
    kl.update(maske="kutu", maske_yumusak=0, maske_x=140 / 640, maske_y=160 / 360, maske_en=120 / 640, maske_boy=120 / 360)
    t = time.time()
    L = V.maske_izle(p, kl, 0)
    print("izleme", len(L), "kare", round(time.time() - t, 2), "sn")
    assert len(L) == kl["kare"] - 1 == 59
    ust = (80 + 4 * 59 + 179 / 2) / 640, (100 + 179 / 2) / 360, 179 / 640, 179 / 360
    assert np.abs(np.array(L[-1][:4]) - ust).max() < 0.02 and abs(L[-1][4]) < 2, (L[-1], ust)
    kl["anahtar"] = M.izlenen_anahtarlar(kl, 0, kl, L)
    assert set(kl["anahtar"]) == {"maske_x", "maske_y", "maske_en", "maske_boy"} and len(kl["anahtar"]["maske_x"]) < 20
    assert len(V.maske_izle(p, kl, 50, lambda: False)) == 9 and V.maske_izle({**p}, {**kl, "maske_x": -0.9, "anahtar": {}}, 0) == []

    c = V.Cizer(640, 360)
    im = c.kare(p, 59)
    assert im[190, 400, :3].any() and not im[190, 100, :3].any() and not im[340, 400, :3].any()
    kl.update(maske_is="uygula", doygunluk=-100)
    ham, im = c.kare({**p, "klipler": [{**kl, "maske": "", "doygunluk": 0}]}, 59), c.kare(p, 59)
    assert (im[100, 100] == ham[100, 100]).all() and int(np.ptp(im[190, 400, :3])) <= 2 < int(np.ptp(ham[190, 400, :3].astype(int)))
    # üst katmanda maskenin dışı saydam, içi yerinde
    u = V.ust_ekle(p, 0, d / "iz.mp4", p["medya"][str(d / "iz.mp4")])
    kl.update(maske="", doygunluk=0)
    u.update(x=0.5, y=0.5, boyut=0.5, maske="kutu", maske_yumusak=0, isik=100)
    im, alt = c.kare(p, 0), c.kare({**p, "ustler": []}, 0)
    assert (im[100, 200] == alt[100, 200]).all() and (im[180, 320] != alt[180, 320]).any()
    w, h, m = V.maske_matrisi(p, u, 0, 640, 360)
    assert np.allclose(m @ (w / 2, h / 2, 1), (320, 180, 1)) and np.allclose(m @ (0, 0, 1), (160, 90, 1))
    c.kapat()
    V.proje_yaz(d / "m.tvd", p)
    q, _ = V.proje_oku(d / "m.tvd")
    assert {a: v for a, v in q["ustler"][0].items() if a != "no"} == {a: v for a, v in u.items() if a != "no"}

    m = M.resim({**k, "maske": "kisi"}, np.full((360, 640, 4), 90, np.uint8))  # kişi yok
    assert m.shape == (360, 640) and m.mean() < 60


def test_kadraj(d):
    """Dikey kadraj, yatay videoda gezen nesneyi iki yönde de izler; çerçevede hiç boşluk kalmaz."""
    if WIN:
        from videomf import Yazici
    else:
        Yazici = V._CvYazici
    r = np.random.default_rng(5)
    zemin = cv2.resize(r.integers(60, 120, (18, 32, 4), np.uint8), (640, 360), interpolation=cv2.INTER_CUBIC)
    nesne = r.integers(0, 255, (9, 9, 4), np.uint8)
    nesne[..., 2] |= 200
    nesne = cv2.resize(nesne, (72, 72), interpolation=cv2.INTER_NEAREST)
    yer = [320 + int(200 * np.sin(i / 90 * 2 * np.pi)) for i in range(90)]
    y = Yazici(d / "s.mp4", 640, 360, 30, False, 6_000_000)
    for x in yer:
        im = zemin.copy()
        im[150:222, x - 36:x + 36] = nesne
        y.kare(im)
    y.bitir()
    p = V.bos()
    k = V.klip_ekle(p, d / "s.mp4", V.bilgi(d / "s.mp4"))
    p["oran"] = "dikey"
    V.boyutla(p)
    k["sigdirma"] = "doldur"
    a = 40
    c = V.Cizer(202, 360)
    w, h, m = V.maske_matrisi(p, k, a, p["en"], p["boy"])
    ekranda = m @ (yer[a] / 640 * w, 0.52 * h, 1)
    x = V.kadraj_noktasi(p, k, a, (ekranda[0] / p["en"], ekranda[1] / p["boy"]))
    assert abs(x[0] - yer[a] / 640) < 1e-6 and abs(x[1] - 0.52) < 1e-6
    ayar, n = V.kadraj_izle(p, k, a, x)
    assert n >= 88, n
    k.update(ayar)
    for i in (3, 20, 45, 70, 86):
        im = c.kare(p, i)
        kirmizi = np.flatnonzero((im[150:222, :, 2].astype(int) > 190).mean(0) > 0.6)
        sinir = abs(yer[i] - 320) > 215  # nesne kenardaysa kadraj daha gidemez
        print("kadraj", i, yer[i], kirmizi.mean().round() if len(kirmizi) else None)
        assert sinir or len(kirmizi) and abs(kirmizi.mean() - 101) < 45, i
        assert (im[..., :3].max(2) > 20).all(), "boşluk yok"
    c.kapat()
    assert V.kadraj_izle(p, k, a, x, dur=lambda: True) is None


def test_dizi(d):
    """Numaralı resimler tek video olur, saydamlığı kalır; PNG dizisi, EDL ve XML yazılır, paketle taşınır."""
    import xml.etree.ElementTree as ET
    (d / "k").mkdir()
    for i in range(12):
        im = np.zeros((90, 160, 4), np.uint8)
        im[:, :80] = (10, 20 * i, 200, 255)
        cv2.imencode(".png", im)[1].tofile(str(d / "k" / f"kare_{i + 8:04d}.png"))
    ilk = d / "k" / "kare_0008.png"
    b = videodizi.bilgi(ilk, 10)
    assert (b["sira"], b["sure"], b["en"], b["boy"]) == (12, 1.2, 160, 90)
    for yol in (d / "k" / "kare_0019.png", d / "yok.png"):
        try:
            videodizi.bilgi(yol, 10)
            assert False
        except OSError:
            pass
    a = video_uret(d / "a.mp4", 160, 90, hz=440)
    p = V.bos()
    k = V.klip_ekle(p, a, V.bilgi(a))
    u = V.ust_ekle(p, 6, ilk, b)
    u.update(boyut=1.0, x=0.5, y=0.5, kare=36)
    c = V.Cizer(160, 90)
    for i in (6, 20, 41):  # 30 karelik videoda her resim 3 kare durur
        im = c.kare(p, i)
        assert abs(int(im[45, 40, 1]) - 20 * ((i - 6) // 3)) <= 1 and im[45, 40, 2] == 200 and im[45, 120, 2] < 200, (i, im[45, 40])
    u["ters"] = True
    assert abs(int(c.kare(p, 7)[45, 40, 1]) - 220) <= 1
    u["ters"] = False

    assert V.yaz(d / "cikti.png", p, {}, tur="png", ara=(5, 9)) and not V.yaz(d / "x.png", p, {}, tur="png", ilerle=lambda i, n: i < 3)
    L = sorted(x.name for x in (d / "cikti").iterdir())
    assert L == [f"cikti_{i:05d}.png" for i in range(1, 5)] and not list(d.glob("*x*yaziliyor*")) and not (d / "x").exists()
    yazilan = cv2.imdecode(np.fromfile(str(d / "cikti" / L[2]), np.uint8), cv2.IMREAD_COLOR)
    assert (yazilan == c.kare(p, 7)[..., :3]).all()
    c.kapat()

    V.klip_ekle(p, a, V.bilgi(a))
    x, y = p["klipler"]
    y.update(gecis="erime", gecis_sure=0.4, hiz=2.0, kare=k["kare"] // 2)
    V.ses_ekle(p, 3, a, kare=20, ses=0.5)
    metin = videodizi.edl(p, "Deneme")
    assert "TITLE: Deneme" in metin and " D    012 " in metin and "M2   AX             060.0" in metin and "* TO CLIP NAME: a.mp4" in metin, metin
    kok = ET.fromstring(videodizi.xml(p, "A & B"))
    izler = kok.findall("sequence/media/video/track")
    assert kok.find("sequence/name").text == "A & B" and int(kok.find("sequence/duration").text) == V.toplam(p) and len(izler) == 2
    kl = izler[0].findall("clipitem")
    assert [(z.find("start").text, z.find("end").text) for z in kl] == [("0", "-1"), ("-1", str(V.toplam(p)))] and len(izler[0].findall("transitionitem")) == 1
    assert int(kl[1].find("out").text) - int(kl[1].find("in").text) == y["kare"] and kl[0].find("file/pathurl").text.startswith("file://localhost/") and len(kl[1].find("file")) == 0
    assert len(kok.findall("sequence/media/audio/track")) == 4 * bool(p["medya"][str(a)]["ses"]) or not WIN
    ic = videogrup_dene(p)
    assert ET.fromstring(videodizi.xml(ic, "g")).find("sequence/media/video/track/clipitem/sequence") is not None

    yol = videodosya.paketle(d / "paket", p, "proje")
    (d / "k").rename(d / "k2")
    (d / "paket").rename(d / "paket2")
    q, eksik = V.proje_oku(d / "paket2" / yol.name)
    y = next(y for y, b in q["medya"].items() if b.get("sira"))
    assert not eksik and Path(y).parent.name == "kare_0008" and len(list(Path(y).parent.iterdir())) == 12 and q["medya"][y]["sira"] == 12


def videogrup_dene(p):
    import videogrup
    q = json.loads(json.dumps(p))
    videogrup.grupla(q, {q["klipler"][0]["no"]})
    return q


def test_ara_kare(d):
    """Ağır çekimde üretilen kareler nesneyi ara yerine taşır; kesimde ve normal hızda uydurma kare olmaz."""
    if WIN:
        from videomf import Yazici
    else:
        Yazici = V._CvYazici
    y = Yazici(d / "s.mp4", 640, 360, 30, False, 6_000_000)
    zemin = cv2.resize(np.random.default_rng(2).integers(70, 150, (20, 36, 4), np.uint8), (640, 360), interpolation=cv2.INTER_CUBIC)
    for i in range(40):
        im = zemin.copy() if i < 30 else np.full_like(zemin, 40)
        cv2.circle(im, (100 + 12 * i, 180), 40, (255, 255, 255, 255) if i < 30 else (0, 200, 255, 255), -1)
        y.kare(im)
    y.bitir()
    p = V.bos()
    k = V.klip_ekle(p, d / "s.mp4", V.bilgi(d / "s.mp4"))
    k.update(hiz=0.25, kare=160, akis=True)
    c = V.Cizer(640, 360)

    def yer(i):
        """Beyaz dairenin ortası, piksel."""
        im = c.kare(p, i)[140:220, :, :3].min(2)
        return float(np.flatnonzero((im > 200).mean(0) > 0.3).mean())
    for ters in (False, True):
        k["ters"] = ters
        L = [yer(i) for i in (range(20, 41) if not ters else range(159 - 20, 159 - 41, -1))]
        assert np.abs(np.diff(L) - 3).max() < 1.6, L  # her karede 3 piksel; ara kare olmasa 0, 0, 0, 12 giderdi
        print("ara kare adımları", np.diff(L).round(1)[:8])
    k["ters"] = False
    kesim = [c.kare(p, i)[20, 20, :3].astype(int) for i in range(116, 121)]
    assert all(min(abs(x - kesim[0]).max(), abs(x - kesim[-1]).max()) < 8 for x in kesim), "iki sahne karışmaz"
    k.update(hiz=1.0, kare=40)
    a = c.kare(p, 7).copy()
    k["akis"] = False
    assert (a == c.kare(p, 7)).all()
    c.kapat()


def test_degisen_hiz(d):
    """Geriye oynatma ve klip içinde değişen hız: görüntü, süre, bölme, kısaltma, ses ve yazıların izlemesi."""
    import anahtar as A
    Y = V._CvYazici(d / "s.mp4", 320, 180, 30, False, 1)
    for i in range(120):  # karenin parlaklığı onun numarası
        Y.kare(np.full((180, 320, 4), 20 + i, np.uint8))
    Y.bitir()
    p = V.bos()
    k = V.klip_ekle(p, d / "s.mp4", V.bilgi(d / "s.mp4"))
    c = V.Cizer(320, 180)

    def no(i):
        return int(c.kare(p, i)[90, 160, 1]) - 20
    assert k["kare"] == 120 and abs(no(0)) <= 1 and abs(no(100) - 100) <= 1
    k["ters"] = True
    assert all(abs(no(i) - (119 - i)) <= 1 for i in (0, 1, 2, 40, 41, 90, 119, 10)), [no(i) for i in (0, 40, 119)]
    # kısaltma: baştan 10, sondan 20 kare; sonra geri uzar, dosyayı aşmaz
    assert V.kisalt(p, k["no"], -1, 10) == 10 and V.kisalt(p, k["no"], 1, -20) == -20
    assert k["kare"] == 90 and abs(no(0) - 109) <= 1 and abs(no(89) - 20) <= 1
    assert V.kisalt(p, k["no"], -1, -50) == -10 and V.kisalt(p, k["no"], 1, 50) == 20 and abs(k["bas"]) < 1e-6
    y = V.yazi_ekle(p, 70, "bak", kare=20)
    eski = json.loads(json.dumps(p))
    b = V.bol(p, 50)
    assert abs(no(49) - 70) <= 1 and abs(no(50) - 69) <= 1 and abs(no(119)) <= 1 and b["kare"] == 70
    V.esle(eski, p)
    assert (p["yazilar"][0]["yer"], p["yazilar"][0]["kare"]) == (70, 20)
    p["klipler"].remove(k)  # ilk parça gidince yazı görüntüsüyle sola kayar
    eski["klipler"][0]["no"] = k["no"]
    V.esle({**eski, "klipler": [k, b]}, p)
    assert (p["yazilar"][0]["yer"], p["yazilar"][0]["kare"]) == (20, 20), p["yazilar"]
    p["klipler"], p["yazilar"] = [k], []
    k.update(ters=False, bas=0.0, kare=120)

    # ilk saniye olağan, sonra yarı hıza iner
    uz = V.mesafe(k, 120) / 30
    V.hizi_koru(p, k, lambda: (A.yaz(k, "hiz", 30, 1.0), A.yaz(k, "hiz", 60, 1.0)))
    assert k["kare"] == 120
    V.hizlandir(p, k, 0.5, uz, 60)
    A.gecis_yaz(k, 30, "duz", None)
    V.suresini_bul(p, k, uz)
    assert abs(V.mesafe(k, 60) - (30 + 22.5)) < 0.1 and k["kare"] == 60 + round((120 - 52.5) / 0.5) and abs(V.mesafe(k, k["kare"]) - 120) < 0.6
    assert abs(no(20) - 20) <= 1 and abs(no(60) - 52) <= 1 and abs(no(100) - 72) <= 1
    assert all(abs(V._karesi(k, V.mesafe(k, a)) - a) < 1e-6 for a in (-5, 0, 31.5, 60, 200)) and np.allclose(V.mesafe(k, np.array([-4, 200])), (-4, 52.5 + 70))
    son = no(150)
    b = V.bol(p, 45)
    assert abs(no(150) - son) <= 1 and V.kisalt(p, b["no"], -1, -100) < -30 and b["bas"] < 0.05
    V.proje_yaz(d / "h.tvd", p)
    q, _ = V.proje_oku(d / "h.tvd")
    assert q["klipler"][0]["anahtar"] == k["anahtar"]
    donuk = V.dondur(p, 20)
    assert donuk["hiz"] == 0 and "hiz" not in donuk["anahtar"] and abs(no(30) - 20) <= 1
    c.kapat()

    # ses: geriye çalan, sesin tersidir; değişen hızda süre tutar
    p = V.bos()
    b = {"en": 320, "boy": 180, "fps": 30, "sure": 2.0, "ses": True, "donus": 0}
    k = V.klip_ekle(p, "x.mp4", b)
    s = (np.linspace(0, 20000, 2 * V.HIZ)[:, None] * np.ones(2)).astype(np.int16)
    duz = V.karistir(p, {"x.mp4": s}, 0, 2 * V.HIZ)
    k["ters"] = True
    ters = V.karistir(p, {"x.mp4": s}, 0, 2 * V.HIZ)
    parca = np.concatenate([V.karistir(p, {"x.mp4": s}, a, 1000) for a in range(0, 5000, 1000)], 1)
    assert np.abs(ters - duz[:, ::-1]).max() < 1e-4 and (parca == ters[:, :5000]).all()
    V.hizlandir(p, k, 2.0, 2.0)
    assert k["kare"] == 30 and abs(V.karistir(p, {"x.mp4": s}, 0, 100)[0, 0] - 20000 / 32768) < 0.01  # hızlısı hazır değilken
    k.update(ters=False, hiz=1.0, kare=60)
    A.yaz(k, "hiz", 0, 0.5)
    V.suresini_bul(p, k, 2.0)
    x = V.karistir(p, {"x.mp4": s}, 0, 4 * V.HIZ)
    assert k["kare"] == 120 and np.abs(x[0, ::2][:80000] - duz[0, :80000]).max() < 1e-3
    b = V._kisma(p, V.baslangiclar(p), {"x.mp4": s}, 0, V.HIZ)
    assert np.isfinite(b).all()


def test_kesme(d):
    """Sınır ve içerik kaydırma, kopyala yapıştır, görünüş yapıştırma, işaretler, sesin görüntüden önce başlaması."""
    b = {"en": 320, "boy": 180, "fps": 30, "sure": 4.0, "ses": True, "donus": 0}
    p = V.bos()
    a, k = V.klip_ekle(p, "a.mp4", b), V.klip_ekle(p, "b.mp4", b)
    assert V.sinir_kaydir(p, k["no"], 10) == 0 and V.sinir_kaydir(p, a["no"], 5) == 0  # öncekinin videosu bitti; ilk klibin sınırı yok
    assert V.sinir_kaydir(p, k["no"], -30) == 0, "ikincinin videosunun başı zaten görünüyor"
    V.kisalt(p, a["no"], 1, -30)
    V.kisalt(p, k["no"], -1, 40)
    assert V.toplam(p) == 170 and V.sinir_kaydir(p, k["no"], 50) == 30 and (a["kare"], k["kare"]) == (120, 50) and abs(k["bas"] - 70 / 30) < 1e-6
    assert V.sinir_kaydir(p, k["no"], -100) == -70 and (a["kare"], k["kare"]) == (50, 120) and V.toplam(p) == 170
    assert V.icerik_kaydir(p, a["no"], -20) == -20 and abs(a["bas"] - 20 / 30) < 1e-9 and a["kare"] == 50
    assert V.icerik_kaydir(p, a["no"], 90) == 20 and a["bas"] == 0 and V.icerik_kaydir(p, a["no"], -500) == -70
    a["ters"] = True
    assert V.icerik_kaydir(p, a["no"], -20) == -20 and abs(a["bas"] - 50 / 30) < 1e-6
    a.update(ters=False, bas=1.0)

    y = V.yazi_ekle(p, 60, "bir", kare=20)
    s = V.ses_ekle(p, 10, "m.wav", kare=30) if p["medya"].setdefault("m.wav", {**b, "muzik": True}) else None
    a.update(isik=30, maske="daire", anahtar={"ses": [[0, 1.0, "duz"]], "opak": [[0, 0.5, "duz"]]})
    pano = V.kopyala(p, [y["no"], s["no"]])
    L = V.yapistir(p, pano, 100)
    assert len(set(L)) == 2 and p["sesler"][1]["yer"] == 100 and p["yazilar"][1]["yer"] == 150 and p["sesler"][1]["no"] != s["no"]
    pano = V.kopyala(p, [a["no"], y["no"]])
    L = V.yapistir(p, pano, 45)  # en yakın sınır: 50
    assert [x["yol"] for x in p["klipler"]] == ["a.mp4", "a.mp4", "b.mp4"] and p["klipler"][1]["no"] == L[0] and len({x["no"] for ad in V.LISTELER.values() for x in p[ad]}) == 8
    assert y["no"] and [x["yer"] for x in p["yazilar"]] == [110, 200, 110], [x["yer"] for x in p["yazilar"]]
    q = V.bos()
    V.yapistir(q, V.kopyala(p, [a["no"]]), 0)
    assert (q["en"], q["boy"]) == (320, 180) and q["klipler"][0]["yol"] in q["medya"]
    k["anahtar"] = {"ses": [[5, 0.2, "duz"]], "x": [[0, 0.1, "duz"]]}
    V.gorunus_yapistir(a, k)
    assert k["isik"] == 30 and k["maske"] == "daire" and k["anahtar"] == {"ses": [[5, 0.2, "duz"]], "opak": [[0, 0.5, "duz"]]} and k["yol"] == "b.mp4"
    p["isaretler"] = [{"kare": 12, "ad": "vuruş"}]
    p["medya"] = {y: {**b, "muzik": True} if y == "m.wav" else b for y, b in p["medya"].items()}
    V.proje_yaz(d / "k.tvd", p)
    assert V.proje_oku(d / "k.tvd")[0]["isaretler"] == p["isaretler"]

    # ses önce başlar, sonra biter; videosunda ses olmayan yere geçmez
    p = V.bos()
    a, k = V.klip_ekle(p, "a.mp4", b), V.klip_ekle(p, "b.mp4", b)
    V.kisalt(p, k["no"], -1, 60)  # başından iki saniye kesik
    s = {"a.mp4": np.zeros((4 * V.HIZ, 2), np.int16), "b.mp4": (np.linspace(0, 20000, 4 * V.HIZ)[:, None] * np.ones(2)).astype(np.int16)}
    duz = V.karistir(p, s, 0, 6 * V.HIZ)
    k["ses_once"] = 1.0
    x = V.karistir(p, s, 0, 6 * V.HIZ)
    assert not duz[:, :4 * V.HIZ].any() and np.abs(x[:, 4 * V.HIZ:] - duz[:, 4 * V.HIZ:]).max() < 1e-4 and not x[:, :3 * V.HIZ - 5].any()
    assert abs(x[0, int(3.5 * V.HIZ)] - 7500 / 32768) < 1e-3, "o ana denk gelen ses"
    k["ses_once"] = 5.0
    assert V.ses_uclari(p, k, 120, 60) == (60, 180)
    k["ses_once"] = -1.0
    x = V.karistir(p, s, 0, 6 * V.HIZ)
    assert not x[:, :5 * V.HIZ - 5].any() and np.abs(x[:, 5 * V.HIZ + 5:] - duz[:, 5 * V.HIZ + 5:]).max() < 1e-4
    V.kisalt(p, a["no"], 1, -60)
    a["ses_sonra"] = 5.0
    assert V.ses_uclari(p, a, 0, 60) == (0, 120)
    a["ters"] = True
    assert V.ses_uclari(p, a, 0, 60) == (0, 60)


def test_ses_ayarlari(d):
    """Gürültü azaltma, ton, eşitleme; hazır olunca çalınanın yerine geçmesi ve kullanılmayanın silinmesi."""
    import ses
    import videoses as S
    H = V.HIZ
    t = np.arange(6 * H) / H
    ton = np.sin(2 * np.pi * 440 * t) * 0.2 * (t % 2 < 1)
    s = (np.stack([ton + np.random.default_rng(1).normal(0, 0.02, len(t))] * 2, 1) * 32767).astype(np.int16)

    def guc(x, a, b):
        return float(np.sqrt((np.asarray(x[int(a * H):int(b * H)], float) ** 2).mean())) / 32767

    def isle(**fx):
        assert S.isle(s, fx, d / "x.pcm")
        x = np.fromfile(d / "x.pcm", np.int16).reshape(-1, 2)
        assert len(x) == len(s)
        return x
    x = isle(temizle=80)
    assert guc(x, 1.3, 1.9) < guc(s, 1.3, 1.9) / 5 and abs(guc(x, 2.3, 2.8) / 0.1414 - 1) < 0.1, (guc(x, 1.3, 1.9), guc(x, 2.3, 2.8))
    assert guc(isle(temizle=80), 2.96, 3.03) > 0, "parça sınırı"
    assert np.abs(np.diff(x[:, 0].astype(int)))[S.PARCA - 50:S.PARCA + 50].max() < 4000
    x = isle(bas=12)
    assert guc(x, 0.3, 0.8) > guc(s, 0.3, 0.8) and guc(isle(tiz=-12), 1.3, 1.9) < guc(s, 1.3, 1.9)
    x = isle(esitle=1)
    o = S._Yukseklik()
    for i in range(0, len(x) - S.BLOK, S.BLOK):
        o.ekle((x[i:i + S.BLOK].T / 32768).astype(np.float32))
    assert abs(o.sonuc() - S.HEDEF) < 0.5, o.sonuc()
    a, b = (q[H // 4:H // 4 + 4000, 0].astype(float) for q in (x, s))
    assert abs(np.corrcoef(a, b)[0, 1]) > 0.999, "sınırlayıcının gecikmesi geri alınır"
    for ad, fx in S.HAZIR.items():
        assert S.dosyadan(fx) == fx and np.isfinite(isle(**fx)).all(), ad
    assert S.dosyadan({"bas": 99, "yok": 3, "oda": 0}) == {"bas": 12} and not S.isle(s, {"oda": 5}, d / "y.pcm", lambda: True)

    ses.yaz(d / "s.wav", (s.T / 32768).astype(np.float32), "WAV, 16 bit")
    depo, p = V.SesDeposu(), V.bos()
    b = {**depo.bilgi(d / "s.wav"), "en": 320, "boy": 180}
    k = V.klip_ekle(p, str(d / "s.wav"), b)
    ham = V.karistir(p, depo.sesler, H, H)
    k["ses_fx"] = {"temizle": 80}
    assert (V.karistir(p, depo.sesler, H, H) == ham).all()  # daha hazır değil
    ad = V.islenmis_ses(k)
    depo.efektli(*ad)
    assert np.abs(V.karistir(p, depo.sesler, H, H)).mean() < np.abs(ham).mean() / 3
    V.hizlandir(p, k, 2.0, 6.0)
    depo.efektli(*V.islenmis_ses(k))
    assert len(depo.sesler[V.islenmis_ses(k)]) == len(depo.sesler[(k["yol"], 2.0)])
    m = V.ses_ekle(p, 0, str(d / "s.wav"), ses_fx={"bas": 3})
    assert V.islenmis_ses(m) == (k["yol"], 1.0, (("bas", 3),))
    k["ses"] = 0.0
    assert V.karistir(p, depo.sesler, 0, H).any()
    onceki = len(list(depo.klasor.iterdir()))
    depo.birak({V.islenmis_ses(k)})
    assert ad not in depo.sesler and V.islenmis_ses(k) in depo.sesler and len(list(depo.klasor.iterdir())) == onceki - 1
    depo.kapat()
    V.proje_yaz(d / "s.tvd", p)
    q, _ = V.proje_oku(d / "s.tvd")
    assert q["klipler"][0]["ses_fx"] == {"temizle": 80} and q["sesler"][0]["ses_fx"] == {"bas": 3}


def test_titreme(d):
    """Titreyen videoda ardışık karelerin hareketi azalır, kenarda boşluk kalmaz, bilerek yapılan kayma sürer."""
    import cv2
    import videosabit as T
    rng = np.random.default_rng(5)
    buyuk = cv2.resize(rng.integers(0, 256, (80, 160, 3), np.uint8), (1600, 800), interpolation=cv2.INTER_CUBIC)
    Y = V._CvYazici(d / "t.mp4", 640, 360, 30, False, 1)
    for i in range(330):  # yavaş sağa kayma ve el titremesi
        x, y, a = 60 + i * 1.5 + rng.normal(0, 4), 200 + rng.normal(0, 4), rng.normal(0, 0.4)
        m = cv2.getRotationMatrix2D((x + 320, y + 180), a, 1)
        m[:, 2] -= x, y
        Y.kare(cv2.cvtColor(cv2.warpAffine(buyuk, m, (640, 360), flags=cv2.INTER_LINEAR), cv2.COLOR_BGR2BGRA))
    Y.bitir()
    p = V.bos()
    k = V.klip_ekle(p, d / "t.mp4", V.bilgi(d / "t.mp4"))
    c = V.Cizer(640, 360)

    def titreme():
        L = [cv2.cvtColor(c.kare(p, i), cv2.COLOR_BGRA2GRAY) for i in range(100, 160)]
        h = np.array([T._hareket(a, b) for a, b in zip(L, L[1:])])
        return np.abs(np.diff(h[:, :2] * (640, 360), axis=0)).mean(), h[:, 0].mean() * 640
    once, kayma = titreme()
    ham = c.kare(p, 120)
    k["sabit"] = 50
    assert V.titreme_parcalari(p) == [(k["yol"], 0), (k["yol"], 1)] and (c.kare(p, 120) == ham).all()  # daha ölçülmedi
    t = time.time()
    for y, i in V.titreme_parcalari(p):
        assert T.olc(y, p["medya"][y], i)
    print("titreme ölçümü", round((time.time() - t) / 330 * 1000, 1), "ms/kare")
    assert not V.titreme_parcalari(p) and sum(len(x) for x in T.OLCULEN[k["yol"]].values()) == 330
    sonra, kayma2 = titreme()
    print("titreme", round(once, 2), "->", round(sonra, 2), "kayma", round(kayma, 2), round(kayma2, 2))
    assert sonra < once / 4 and abs(kayma2 / kayma - 1) < 0.35
    zaman, fark, yakin = T._duzeltme(k["yol"], 0.0, 11.0, (0, 1), 50)
    im = np.full((360, 640, 4), 200, np.uint8)
    im[:2], im[-2:], im[:, :2], im[:, -2:] = 0, 0, 0, 0  # kenar çizgisi görünürse boşluk kalmıştır
    assert 1 < yakin <= T.EN_COK and all(T.duzelt(im, k["yol"], t, 0.0, 11.0, 11.0, 50).min() > 150 for t in zaman[::7])
    c.kapat()
    T.OLCULEN.clear()
    assert not T.olc(k["yol"], p["medya"][k["yol"]], 0, lambda: True) and not T.OLCULEN


def test_sekil_baslik(d):
    """Şekiller, dönüş ve saydamlık, gelişin ve gidişin hareketi, hazır başlıklar, bütün geçişler."""
    import cv2
    import videoefekt as F
    import videoyazi as Y
    p = V.bos()
    cv2.imwrite(str(d / "a.png"), np.zeros((360, 640, 3), np.uint8))
    V.klip_ekle(p, d / "a.png", V.bilgi(d / "a.png"))
    p.update(en=640, boy=360)
    c = V.Cizer(640, 360)
    y = V.yazi_ekle(p, 0, "", kare=60, sekil="dikdortgen", en=0.5, boy=0.25, zemin="yok", hareket="yok")
    im = c.kare(p, 30)[..., 1]
    assert im[180, 320] == 255 and abs((im > 128).sum(0).max() - 90) <= 1 and abs((im > 128).sum(1).max() - 180) <= 1
    y["aci"], y["opak"] = 90.0, 0.5
    im = c.kare(p, 30)[..., 1]
    assert abs(int(im[180, 320]) - 128) <= 1 and abs((im > 64).sum(0).max() - 180) <= 2 and abs((im > 64).sum(1).max() - 90) <= 2
    k = np.array(Y.koseler(y, 640, 360)) * (640, 360)
    assert np.allclose(np.ptp(k, 0), (90, 180), atol=1)
    y.update(aci=0.0, opak=1.0)
    for a in Y.SEKILLER:
        y["sekil"] = a
        assert c.kare(p, 30)[..., 1].max() == 255, a
    y.update(sekil="dikdortgen", hareket="soldan", cikis="belir")
    x = [c.kare(p, i)[..., 1] for i in (1, 30, 58)]
    assert (x[0] > 128).any(0).argmax() < 20 and not (x[0][:, 420:] > 0).any() and 20 < x[2][180, 320] < 235 and (x[2].any(0) == x[1].any(0)).all()
    y.update(hareket="ac", cikis="ayni")
    x = c.kare(p, 2)[..., 1]
    assert x[180, 240] == 255 and x[180, 400] == 0
    y.update(sekil="", yazi="bir iki üç", boy=0.2)
    for a in Y.HAREKETLER:
        y["hareket"] = a
        assert c.kare(p, 1).shape == (360, 640, 4) and c.kare(p, 30)[..., 1].max() == 255, a
    y["hareket"] = "sozcuk"
    en = [np.flatnonzero(c.kare(p, i)[..., 1].any(0)) for i in (1, 45)]
    assert np.ptp(en[0]) < np.ptp(en[1]) * 0.6
    y.update(hareket="yok", aralik=50)
    assert np.ptp(np.flatnonzero(c.kare(p, 30)[..., 1].any(0))) > np.ptp(en[1]) * 1.2
    for ad in Y.BASLIKLAR:
        q = json.loads(json.dumps({**p, "yazilar": []}))
        L = V.baslik_ekle(q, 10, ad)
        assert len(L) == len(set(L)) == len(q["yazilar"]) and len({x["yer"] + x["kare"] for x in q["yazilar"]}) == 1 and c.kare(q, 60)[..., 1].max() > 200, ad
        for x in q["yazilar"]:
            assert all(0 <= a <= 1 and 0 <= b <= 1 for a, b in Y.koseler(x, 640, 360)), ad
    V.proje_yaz(d / "b.tvd", q)
    assert [{**x, "no": 0} for x in V.proje_oku(d / "b.tvd")[0]["yazilar"]] == [{**x, "no": 0} for x in q["yazilar"]]
    c.kapat()
    a, b = np.full((180, 320, 4), 60, np.uint8), np.full((180, 320, 4), 200, np.uint8)
    for t in list(F.GECISLER)[1:]:
        L = [F.gecis(a, b, t, o) for o in (0.0, 0.5, 1.0)]
        assert all(x.shape == a.shape and x.dtype == np.uint8 for x in L) and abs(L[0][..., :3].astype(int) - 60).max() <= 2 and abs(L[2][..., :3].astype(int) - 200).max() <= 2, t


def test_ust(d):
    """Üst katman: yeri, saydamlığı, karışımı, sesi, kesilmesi ve alttaki klipler değişince yerinde kalması."""
    import cv2
    x = np.zeros((360, 640, 3), np.uint8)
    x[:] = (200, 100, 50)
    cv2.imwrite(str(d / "alt.png"), x)
    y = np.zeros((200, 200, 4), np.uint8)
    y[50:150, 50:150] = (0, 80, 240, 255)  # çevresi saydam logo
    cv2.imwrite(str(d / "logo.png"), y)
    p = V.bos()
    for _ in range(2):
        V.klip_ekle(p, d / "alt.png", V.bilgi(d / "alt.png"))
    p.update(en=640, boy=360)
    c = V.Cizer(640, 360)
    u = V.ust_ekle(p, 200, d / "logo.png", V.bilgi(d / "logo.png"))
    assert (u["yer"], u["kare"]) == (200, 100)
    u.update(boyut=1.0, x=0.5, y=0.5, kare=60)
    im = c.kare(p, 230)
    assert tuple(im[180, 320, :3]) == (0, 80, 240) and tuple(im[20, 320, :3]) == tuple(im[180, 30, :3]) == (200, 100, 50), "logonun çevresi saydam"
    assert tuple(c.kare(p, 199)[180, 320, :3]) == tuple(c.kare(p, 260)[180, 320, :3]) == (200, 100, 50)
    u.update(isik=0, kontrast=-100)
    assert tuple(c.kare(p, 230)[20, 320, :3]) == (200, 100, 50), "renk ayarı saydam yeri aydınlatmaz"
    u.update(kontrast=0, belir=1.0)
    assert 150 < c.kare(p, 206)[180, 320, 0] < 190 and c.kare(p, 230)[180, 320, 0] == 0
    u["belir"] = 0.0
    B, U = np.array((200, 100, 50)) / 255, np.array((0, 80, 240)) / 255
    for ad, z in {"carp": B * U, "ekran": B + U - B * U, "topla": np.minimum(1, B + U), "koyu": np.minimum(B, U), "acik": np.maximum(B, U), "fark": abs(B - U), "ortus": np.where(B < 0.5, 2 * B * U, 1 - 2 * (1 - B) * (1 - U))}.items():
        for opak in (1.0, 0.5):
            u.update(mod=ad, opak=opak)
            im = c.kare(p, 230)
            olmali = np.minimum(1, B + U * opak) if ad == "topla" else z * opak + B * (1 - opak)
            assert abs(im[180, 320, :3] - olmali * 255).max() <= 3, (ad, opak, im[180, 320, :3], olmali * 255)
            assert tuple(im[20, 320, :3]) == (200, 100, 50), ad
    u.update(mod="normal", opak=1.0, boyut=0.5, x=0.0)
    K = V.koseler(p, u, 0, 640, 360)
    assert np.allclose(K, [(-90, 90), (90, 90), (90, 270), (-90, 270)]), K
    assert tuple(c.kare(p, 230)[180, 20, :3]) == (0, 80, 240)
    u["x"] = 9.0
    assert (c.kare(p, 230)[..., :3] == (200, 100, 50)).all(), "çerçevenin dışında"
    u["x"] = 0.5

    eski = json.loads(json.dumps(p))
    V.kisalt(p, 1, 1, -50)
    V.esle(eski, p)
    assert u["yer"] == 150, "alttaki görüntüsünü izler"
    q = V.oge_bol(p, u["no"], 160)
    assert (u["kare"], q["yer"], q["kare"], [x["no"] for x in p["ustler"]]) == (10, 160, 50, [u["no"], q["no"]])
    assert V.kisalt(p, q["no"], -1, -20) == -20 and (q["yer"], q["kare"]) == (140, 70)
    p["ustler"].remove(q)
    k = p["klipler"][1]
    y = V.uste_al(p, k)
    assert len(p["klipler"]) == 1 and y["yer"] == 99 and V.uste_al(p, p["klipler"][0]) is None
    y["yer"] = 90
    y = V.alta_al(p, y)
    assert p["klipler"][1] is y and set(y) == set(p["klipler"][0]) and len(p["ustler"]) == 1
    import videoefekt as F  # yeşil perde: gölgeli zemin silinir, öndeki kalır, kenarında yeşil kalmaz
    x = np.zeros((360, 640, 3), np.uint8)
    x[:] = np.linspace(110, 200, 640).astype(np.uint8)[None, :, None] * np.array((0.3, 1.0, 0.25))
    cv2.circle(x, (320, 180), 80, (90, 120, 210), -1, cv2.LINE_AA)
    cv2.imwrite(str(d / "perde.png"), x)
    renk = F.perde_bul(np.dstack([x, x[..., 0]]))
    assert int(renk[3:5], 16) > 1.8 * max(int(renk[1:3], 16), int(renk[5:], 16)), renk
    assert F.perde_bul(np.full((50, 90, 4), 120, np.uint8)) is None
    v = V.ust_ekle(p, 0, d / "perde.png", V.bilgi(d / "perde.png"))
    v.update(boyut=1.0, x=0.5, y=0.5, perde=True, perde_renk=renk)
    im = c.kare(p, 5)[..., :3].astype(int)
    assert abs(im[20, ::40] - (200, 100, 50)).max() <= 2 and abs(im[180, 320] - (90, 120, 210)).max() <= 3, (im[20, ::80], im[180, 320])
    fark = im[..., 1] - im[..., [0, 2]].max(2)
    assert fark.max() <= 20, ("yeşil kenar", fark.max(), im[np.unravel_index(fark.argmax(), fark.shape)])
    p["ustler"].remove(v)
    u.update(mod="ekran", kaybol=0.5, perde=True, perde_guc=50)
    V.proje_yaz(d / "u.tvd", p)
    z, _ = V.proje_oku(d / "u.tvd")
    for a, b in zip(p["klipler"] + p["ustler"], z["klipler"] + z["ustler"]):
        b["no"] = a["no"]
    assert z == p
    c.kapat()

    p = V.bos()
    p["medya"] = {y: {"en": 640, "boy": 360, "fps": 30.0, "sure": 4.0, "ses": True, "donus": 0} for y in "ab"}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 90, **V.KLIP}]
    u = V.ust_ekle(p, 60, "b", p["medya"]["b"])
    u["kare"] = 120
    x = V.karistir(p, {"a": np.zeros((4 * HIZ, 2), np.int16), "b": np.full((4 * HIZ, 2), 16384, np.int16)}, 0, 4 * HIZ)[0]
    assert not x[:2 * HIZ].any() and abs(x[2 * HIZ + 9:3 * HIZ] - 0.5).max() < 1e-3 and not x[3 * HIZ:].any(), "sesi duyulur, videonun sonunda biter"


def test_gecis_sesi(d):
    p = V.bos()
    p["medya"] = {y: {"sure": 4.0} for y in "ab"}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 60, **V.KLIP}, {"no": 2, "yol": "b", "bas": 0.0, "kare": 60, **V.KLIP, "gecis": "erime", "gecis_sure": 1.0}]
    sesler = {"a": np.full((4 * HIZ, 2), 16384, np.int16), "b": np.zeros((4 * HIZ, 2), np.int16)}
    x = V.karistir(p, sesler, 0, 3 * HIZ)[0]
    assert abs(x[HIZ // 2] - 0.5) < 1e-3 and abs(x[HIZ * 3 // 2] - 0.5 * 0.707) < 0.01 and x[2 * HIZ:].max() < 1e-3, "çapraz geçiş"
    p["klipler"][0].update(ses_gir=0.5, ses_cik=0.0)
    x = V.karistir(p, sesler, 0, HIZ)[0]
    assert x[0] == 0 and abs(x[HIZ // 4] - 0.25) < 0.01
    parca = np.concatenate([V.karistir(p, sesler, i, 700)[0] for i in range(0, HIZ - 700, 700)])
    assert np.allclose(parca, x[:len(parca)]), "parça parça da aynı"
    sesler = {"a": ton(440, 4 * HIZ)}
    p["klipler"] = p["klipler"][:1]
    p["klipler"][0].update(ses_gir=0.0, hiz=2.0, kare=60)
    x = V.karistir(p, sesler, 0, 2 * HIZ)[0]
    assert abs(baskin(x[HIZ // 2:HIZ]) - 880) < 5, "hazır olana dek perde değişir"
    depo = V.SesDeposu()
    depo.klasor, depo.sesler["a"] = d, sesler["a"]
    depo.hizli("a", 2.0)
    x = V.karistir(p, depo.sesler, 0, 2 * HIZ)[0]
    print("hızlı sesin perdesi", baskin(x[HIZ // 2:HIZ]))
    assert abs(baskin(x[HIZ // 2:HIZ]) - 440) < 8 and abs(x[HIZ:HIZ * 3 // 2]).max() > 0.3
    depo.sesler.clear()


def sarki(olcu):
    """120 vuruşluk, sekiz saniyede bir yinelenen, açılarak başlayıp kısılarak biten yapay şarkı; (n, 2) int16."""
    r, x = np.random.default_rng(1), np.zeros(olcu * 2 * HIZ + HIZ)
    t = np.arange(int(0.9 * HIZ)) / HIZ
    for v in range(olcu * 4):
        i = v * HIZ // 2
        for f in ((220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7))[v // 4 % 4]:
            x[i:i + len(t)] += 0.12 * np.sin(2 * np.pi * f * (2 if v % 4 == 3 else 1) * t) * np.exp(-2 * t)
        x[i:i + 2000] += r.normal(0, 0.15, 2000) * np.exp(-np.arange(2000) / 300)
    x[:4 * HIZ] *= np.linspace(0.1, 1, 4 * HIZ)
    x[-4 * HIZ:] *= np.linspace(1, 0, 4 * HIZ)
    return (np.stack([x, x], 1) * 20000).clip(-32767, 32767).astype(np.int16)


def test_uydur():
    """Müzik vuruşu ve akor sırası bozulmadan kısalır, uzar; başı ve sonu kendisinindir."""
    import videomuzik as M
    s = sarki(40)  # 81 saniye
    for hedef in (33, 57, 130):
        t = time.perf_counter()
        L = M.uydur(s, hedef)
        y = M.birlestir(s, L)
        print(f"müzik {hedef} sn -> {y.shape[1] / HIZ:.1f}, {len(L)} parça, {time.perf_counter() - t:.1f} sn sürdü")
        assert len(L) > 1 and abs(y.shape[1] / HIZ - hedef) < 4.5 and L[0][0] == 0 and L[-1][1] == len(s)
        for (_, a), (b, _) in zip(L, L[1:]):
            assert abs((b - a) / HIZ * 2 - round((b - a) / HIZ * 2)) < 0.02, "vuruş kaymaz"
        i = L[0][1]  # ek yerinde ne boşluk ne patlama
        yuk = [float(np.sqrt((y[:, j:j + HIZ // 2] ** 2).mean())) for j in range(i - HIZ, i + HIZ, HIZ // 2)]
        assert max(yuk) < 1.6 * min(yuk), yuk
        assert np.abs(y[0, :HIZ] - s[:HIZ, 0] / 32768).max() < 1e-4 and np.abs(y[0, -HIZ:] - s[-HIZ:, 0] / 32768).max() < 1e-4
    assert M.uydur(s[:2 * HIZ], 30) == [(0, 2 * HIZ)] and M.uydur(s, 30, dur=lambda: True) is None


def test_karisim(d):
    """Videoların, müziğin ve seslendirmenin ayrı düzeyi; seslendirme de müziği kısar; dosyada ve grupta korunur."""
    import videodizi
    import videogrup
    p = V.bos()
    p["medya"] = {y: {"en": 640, "boy": 360, "fps": 30.0, "sure": 10.0, "ses": True, "donus": 0, **({"muzik": True} if y != "a" else {})} for y in "ams"}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 180, **V.KLIP}]
    sabit = lambda v: np.full((10 * HIZ, 2), v, np.int16)
    sesler = {"a": sabit(3277), "m": sabit(6554), "s": sabit(1638)}  # 0,1  0,2  0,05
    V.ses_ekle(p, 0, "m")
    s = V.ses_ekle(p, 90, "s", soz=True)
    duy = lambda t, q=p: float(V.karistir(q, sesler, int(t * HIZ), 64)[0].mean())
    assert abs(duy(1) - 0.3) < 1e-3 and abs(duy(4) - 0.35) < 1e-3
    p["karisim"].update(video=0.5, muzik=2.0, soz=0.0)
    assert abs(duy(1) - 0.45) < 1e-3 and abs(duy(4) - 0.45) < 1e-3
    p["karisim"].update(video=0.0, muzik=1.0, soz=1.0)
    p["sesler"][0]["kis"] = True
    assert abs(duy(1) - 0.2) < 1e-3 and duy(4.5) < 0.11, "video sessizken müziği yalnız seslendirme kısar"
    assert "<value>0.5000</value>" in videodizi.xml({**p, "karisim": {"video": 0.5, "muzik": 1.0, "soz": 1.0}}, "x")

    p["karisim"].update(video=0.5, muzik=0.8, soz=1.0)
    p["sesler"][0]["kis"] = False
    once = duy(4)
    q = json.loads(json.dumps(p))
    k = videogrup.grupla(q, {1, *(x["no"] for x in q["sesler"])})
    ic = videogrup.ac(q["medya"], k["yol"])
    assert not q["sesler"] and abs(duy(4, ic) * 0.5 - once) < 1e-3, "gruba girince duyulan ses değişmez"

    x = V._icerik_oku({**p, "karisim": {"video": 9, "muzik": 0.8}, "sesler": [{**s, "yol": "C:/k/Seslendirme (2).wav"}, *p["sesler"][:1]]}, p["medya"], lambda ad: "s" if "Ses" in ad else ad)
    assert x["karisim"] == {"video": 2.0, "muzik": 0.8, "soz": 1.0} and x["sesler"][0]["soz"] and "soz" not in x["sesler"][1]


def test_yukseklik(d):
    """Ses yüksekliği ölçümü ve düzeye getirme: sınırlayıcı parçadan bağımsızdır, tepe tavanı aşmaz."""
    import videoses
    p = V.bos()
    p["medya"] = {"a": {"sure": 20.0, "ses": True}}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 600, **V.KLIP}]
    n = 20 * HIZ
    s = {"a": (np.repeat(np.sin(2 * np.pi * 997 * np.arange(n) / HIZ)[:, None], 2, 1) * 3277).astype(np.int16)}
    y, tepe = videoses.olc(lambda a, k: V.karistir(p, s, a, k), n)
    assert abs(y + 20) < 0.3 and abs(tepe + 20) < 0.1, (y, tepe)  # iki kanalda -20 dBFS sinüs -20 LUFS'tur
    r = np.random.default_rng(1)
    x = np.clip(r.normal(0, 0.12, n) * np.repeat(r.random(40) ** 3, HIZ // 2) * 2, -1, 1)
    s = {"a": (np.stack([x, x], 1) * 32767).astype(np.int16)}
    for hedef in (-14, -23):
        p["duzey"], y, tepe = videoses.duzey_bul(p, s, hedef)
        assert abs(y - hedef) < 0.5 and tepe < -0.95, (hedef, y, tepe)
    p["duzey"] = 15.0
    x = V.karistir(p, s, 0, 3 * HIZ)
    y = np.concatenate([V.karistir(p, s, i, 700) for i in range(0, 3 * HIZ - 700, 700)], 1)
    assert np.allclose(x[:, :y.shape[1]], y, atol=1e-6) and abs(x).max() <= videoses.TAVAN + 1e-4 < 0.9
    s["a"][:] = 0
    assert videoses.duzey_bul(p, s, -14)[1] is None and videoses.olc(lambda a, k: V.karistir(p, s, a, k), n, dur=lambda: True) is None


def test_muzik(d):
    """Müzik kliplerin sesine eklenir, sonda kısılır, konuşma varken alçalır; klibin sesi ayrılır; dosyadan okunur."""
    import ses
    p = V.bos()
    p["medya"] = {y: {"en": 640, "boy": 360, "fps": 30.0, "sure": 10.0, "ses": True, "donus": 0} for y in "abm"}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 1.0, "kare": 120, **V.KLIP}, {"no": 2, "yol": "b", "bas": 0.0, "kare": 60, **V.KLIP}]
    konusma = np.zeros((10 * HIZ, 2), np.int16)
    konusma[3 * HIZ:4 * HIZ] = ton(3000, HIZ)  # zaman çizgisinde 2. ve 3. saniye arası
    sesler = {"a": konusma, "b": np.zeros((10 * HIZ, 2), np.int16), "m": np.full((10 * HIZ, 2), 16384, np.int16)}
    m = V.ses_ekle(p, 30, "m", 2.0, ses_cik=1.0)
    assert (m["kare"], m["yer"]) == (150, 30) and V.ses_ekle(p, 0, "m", 9.0)["kare"] == 30
    p["sesler"].pop()
    x = V.karistir(p, sesler, 0, 6 * HIZ)[0]
    assert not x[:HIZ - 5].any() and abs(x[HIZ + 100] - 0.5) < 1e-3 and abs(x[int(5.5 * HIZ)] - 0.25) < 1e-3 and x[-1] < 1e-3
    m["kis"] = True
    x = V.karistir(p, sesler, 0, 6 * HIZ)[0]
    muzik = lambda t: x[int(t * HIZ):int(t * HIZ) + 4096].mean()
    print("kısılan müzik", [round(float(muzik(t)), 2) for t in (1.2, 1.9, 2.5, 3.1, 3.9)])
    assert muzik(1.2) > 0.49 and muzik(2.5) < 0.13 and muzik(3.9) > 0.49 and muzik(2.0) < 0.3, "konuşmadan önce alçalmaya başlar"
    y = np.concatenate([V.karistir(p, sesler, i, 1000)[0] for i in range(0, 5 * HIZ, 1000)])
    assert np.allclose(y, x[:len(y)], atol=1e-4), "parça parça da aynı"
    k = p["klipler"][0]
    once = V.karistir(p, sesler, 2 * HIZ, 4096)
    m["kis"] = False
    s = V.sesi_ayir(p, k)
    m["ses"] = 0.0
    assert not k["ses"] and (s["yer"], s["kare"], s["bas"]) == (0, 120, 1.0) and abs(V.karistir(p, sesler, int(2.2 * HIZ), 4096)).max() > 0.45 and once.any()
    yeni = V.oge_bol(p, s["no"], 30)
    assert (s["kare"], yeni["yer"], yeni["kare"], yeni["bas"]) == (30, 30, 90, 2.0) and V.oge_bol(p, s["no"], 30) is None
    assert V.kisalt(p, yeni["no"], -1, -999) == -30 and yeni["bas"] == 1.0 and V.kisalt(p, yeni["no"], 1, 999) == 150 and yeni["kare"] == 270

    A = V.anahtar  # ses düzeyi anahtarla değişir, parçalar aynı çıkar
    p["sesler"], k["ses"] = [], 0.0
    m = V.ses_ekle(p, 0, "m")
    A.yaz(m, "ses", 30, 0.0)
    A.yaz(m, "ses", 90, 1.0)
    A.gecis_yaz(m, 30, "duz")
    x = V.karistir(p, sesler, 0, 4 * HIZ)[0]
    assert not x[:HIZ].any() and abs(x[2 * HIZ] - 0.25) < 1e-3 and abs(x[int(3.5 * HIZ)] - 0.5) < 1e-3
    y = np.concatenate([V.karistir(p, sesler, i, 1000)[0] for i in range(0, 3 * HIZ, 1000)])
    assert np.allclose(y, x[:len(y)], atol=1e-4)
    k["ses"] = 1.0
    A.yaz(k, "ses", 0, 0.0)
    A.yaz(k, "ses", 80, 1.0)
    assert V.sesli(k) and V.sesi_ayir(p, k)["anahtar"]["ses"][1][0] == 80 and not V.sesli(k) and p["sesler"][-1]["anahtar"] and not k["anahtar"]

    for uz, bicim in ((".wav", "WAV, 16 bit"), (".mp3", "MP3, 192 kbit/sn"), (".flac", "FLAC, kayıpsız"), (".ogg", "OGG")):
        yol = d / f"müzik ş{uz}"
        ses.yaz(yol, ton(440, 2 * HIZ).T.astype(np.float32) / 32768, bicim)
        depo = V.SesDeposu()
        b = depo.bilgi(yol)
        assert abs(b["sure"] - 2) < 0.1 and b["muzik"] and abs(baskin(depo.coz(yol)[HIZ // 2:HIZ, 0]) - 440) < 5, (uz, b)
        depo.kapat()
    if WIN:
        yol = video_uret(d / "yalniz.mp4", hz=440).rename(d / "ses.m4a")  # Windows'un çözücüsü
        depo = V.SesDeposu()
        assert abs(depo.bilgi(yol)["sure"] - 2) < 0.1
        depo.kapat()
    (d / "bozuk.mp3").write_bytes(b"ses degil" * 50)
    try:
        V.SesDeposu().bilgi(d / "bozuk.mp3")
        raise AssertionError
    except OSError:
        pass
    p["yazilar"] = [V.yazi_ekle(p, 0, "x")]
    V.proje_yaz(d / "m.tvd", p)
    q, _ = V.proje_oku(d / "m.tvd")
    for y, z in zip(p["klipler"] + p["yazilar"] + p["sesler"], q["klipler"] + q["yazilar"] + q["sesler"]):
        z["no"] = y["no"]
    assert {**q, "medya": 0} == {**p, "medya": 0}


def test_calinan():
    p = V.bos()
    p["medya"] = {y: {"en": 640, "boy": 360, "fps": 30.0, "sure": 5.0, "ses": True, "donus": 0} for y in "ab"}
    p["klipler"] = [{"no": 1, "yol": "a", "bas": 0.0, "kare": 30, **V.KLIP, "ses": 0.5}, {"no": 2, "yol": "b", "bas": 1.0, "kare": 30, **V.KLIP}]
    sesler = {"a": np.full((HIZ, 2), 16384, np.int16), "b": np.r_[np.zeros((HIZ, 2), np.int16), np.full((HIZ // 2, 2), -16384, np.int16)]}
    x = V.karistir(p, sesler, HIZ - 10, 20)
    assert np.allclose(x[:, :10], 0.25) and np.allclose(x[:, 10:], -0.5)
    assert not V.karistir(p, sesler, HIZ + HIZ // 2, 100).any(), "sesi videodan kısa klip susar"
    c = V.Calinan()
    c.p, c.sesler = p, sesler
    c.git(HIZ - BLOK, True)
    assert c.uret().max() == 0.25 and c.uret().min() == -0.5 and c.tik == HIZ + BLOK


def test_renk(d):
    """Renkler her boyda aynı döner."""
    kotu = []
    for en, boy in ((640, 360), (360, 640), (1280, 720), (720, 1280), (1920, 1080)):
        yol = video_uret(d / f"{en}.mp4", en, boy, n=5, hz=0)
        for k in (1, 2):
            o = V.Okuyucu(yol, V.bilgi(yol), en // k, boy // k)
            im = o.kare(0.1)
            o.kapat()
            h, w = im.shape[:2]
            fark = max(abs(im[h // 2, w // 2, :3].astype(int) - RENK).max(), abs(im[-20, 20, :3].astype(int) - (0, 200, 0)).max())
            print("renk", en, boy, "/", k, im[h // 2, w // 2, :3], im[-20, 20, :3])
            if fark > 6:
                kotu.append((en, boy, k, fark))
    assert not kotu, kotu


if __name__ == "__main__":
    faulthandler.dump_traceback_later(600, exit=True)  # takılırsa yeri görünsün
    sys.excepthook = lambda *a: (sys.__excepthook__(*a), os._exit(1))
    gecici = Path(tempfile.mkdtemp())
    uygulama.VERI = gecici / "veri"  # kullanıcının gerçek ayarlarına dokunma
    a = uygulama.uygulama()
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if cikti:
        cikti.mkdir(parents=True, exist_ok=True)
    for ad, f in list(globals().items()):
        if ad.startswith("test_") and callable(f):
            k = gecici / ad
            k.mkdir()
            f(k) if f.__code__.co_argcount else f()
            print("tamam", ad, flush=True)
