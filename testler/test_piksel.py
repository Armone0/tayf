# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Piksel çizim bölümünün kontrolleri. Çalıştır: python testler/test_piksel.py [ekran görüntüsü klasörü]"""
import faulthandler
import io
import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QImage, QMouseEvent, QRegion, QWheelEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import halka
import piksel as P
import pikselarac as A
import pikselcesit as Z
import pikselciz as C
import pikselfilm as V
import pikselfoto as F
import pikselhazir as H
import pikselkare as K
import pikselkaro as R
import pikseltablo as T
import pikselyazi as Y
import uygulama

KIRMIZI, YESIL = "#ff0000", "#00ff00"


def cizim(m):
    """Maske -> satır satır yazı; hata iletisinde şekil görünsün."""
    return ["".join("#" if x else "." for x in s) for s in m]


def yol(en, yuk, **d):
    y = P.Yol(en, yuk)
    y.noktalar(d.pop("L"), d.pop("kusursuz", False))
    return cizim(y.maske(**d))


def belge(*resimler, secim=None):
    h, w = resimler[0].shape[:2]
    return P.Belge(w, h, tuple(P.Kat(f"K{i}", P.dondur(im.copy())) for i, im in enumerate(resimler)), P.PALETLER["Dört yeşil"], secim)


def dolu(en, boy, r):
    a = np.zeros((boy, en, 4), np.uint8)
    a[:] = P.renk(r)
    return a


def hata_mi(f, tur=ValueError):
    try:
        f()
    except tur as e:
        return str(e)
    raise AssertionError("hata vermeliydi")


# ---------- motor ----------

def test_cizgi_ve_firca():
    assert P.cizgi((0, 0), (0, 0)) == [(0, 0)] and P.cizgi((0, 0), (3, 3)) == [(i, i) for i in range(4)]
    for b in ((7, 3), (-5, 2), (3, -9), (-4, -4), (0, 6)):
        L = P.cizgi((0, 0), b)
        assert L[0] == (0, 0) and L[-1] == b and len(L) == max(map(abs, b)) + 1
        assert all(max(abs(p[0] - q[0]), abs(p[1] - q[1])) == 1 for p, q in zip(L, L[1:])) and P.cizgi(b, (0, 0)) == L[::-1]
    assert P.duz_aci((0, 0), (10, 1)) == (10, 0) and P.duz_aci((0, 0), (-10, 9)) == (-10, 10) and P.duz_aci((0, 0), (4, -10)) == (5, -10)
    assert P.kare_yap((2, 2), (5, 0)) == (5, -1)
    # köşe pikseli silinir; o piksele yeniden gelinince kalır
    merdiven = [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2)]
    assert yol(3, 3, L=merdiven, kusursuz=True) == ["#..", ".#.", "..#"] and yol(3, 3, L=merdiven) == ["##.", ".##", "..#"]
    assert yol(3, 3, L=[(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)], kusursuz=True) == ["##.", "..#", "..#"]
    # fırça imlecin çevresinde; çift boyda bir piksel sola ve yukarı taşar
    assert yol(5, 5, L=[(2, 2)], boy=2) == [".....", ".##..", ".##..", ".....", "....."]
    assert yol(5, 5, L=[(2, 2)], boy=3) == [".....", ".###.", ".###.", ".###.", "....."]
    assert yol(5, 5, L=[(2, 2)], boy=3, yuvarlak=True) == [".....", "..#..", ".###.", "..#..", "....."]
    assert yol(4, 2, L=[(-1, 0)], boy=3) == ["#...", "#..."], "tuvalin dışındaki kalın fırça içeri taşar"
    assert yol(4, 2, L=[(500, 500), (-90, 0)]) == ["....", "...."]
    # ayna ve seçim
    assert yol(5, 3, L=[(0, 0)], ayna_x=4, ayna_y=2) == ["#...#", ".....", "#...#"]
    s = np.zeros((3, 5), bool)
    s[:, :2] = True
    assert yol(5, 3, L=[(0, 0)], ayna_x=4, secim=s) == ["#....", ".....", "....."]
    # ortada olmayan eksen; eşi tuvale sığmayan piksel yalnız kalır
    assert yol(5, 1, L=[(0, 0)], ayna_x=2) == ["#.#.."] and yol(5, 1, L=[(4, 0)], ayna_x=2) == ["....#"]
    assert yol(5, 1, L=[(4, 0)], ayna_x=7) == ["...##"] and yol(1, 4, L=[(0, 3)], ayna_y=4) == [".", "#", ".", "#"]
    assert yol(5, 1, L=[(0, 0)], ayna_x=0) == ["#...."]


def test_sekiller():
    def sekil(tur, a, b, dolu=False, en=7, boy=7, **d):
        y = P.Yol(en, boy)
        y.sekil(tur, a, b, dolu)
        return cizim(y.maske(**d))
    assert sekil("dikdortgen", (1, 1), (4, 3)) == [".......", ".####..", ".#..#..", ".####..", ".......", ".......", "......."]
    assert sekil("dikdortgen", (4, 3), (1, 1), True)[2] == ".####.."
    assert sekil("dikdortgen", (2, 2), (2, 2)) == cizim(P.dikdortgen((2, 2), (2, 2), 7, 7))
    halka = sekil("elips", (0, 0), (6, 6))
    assert halka == ["..###..", ".#...#.", "#.....#", "#.....#", "#.....#", ".#...#.", "..###.."], halka
    d = P._elips(24, 11)
    assert (d == d[::-1]).all() and (d == d[:, ::-1]).all() and d.any(0).all() and d.any(1).all()
    assert sekil("dikdortgen", (-50, -50), (100, 100), True) == ["#######"] * 7, "tuvalden büyük şekil"
    assert sekil("elips", (-300, -300), (-200, -200), True) == ["......."] * 7
    assert P.kutusu(P.cokgen([(1, 1), (5, 1), (5, 5), (1, 5)], 7, 7)) == (1, 1, 6, 6) and P.kutusu(np.zeros((3, 3), bool)) is None


def test_doldurma_ve_birlestirme():
    a = dolu(4, 3, KIRMIZI)
    a[:, 2] = P.renk(YESIL)
    assert cizim(P.benzer(a, 0, 0)) == ["##.."] * 3 and cizim(P.benzer(a, 0, 0, bitisik=False)) == ["##.#"] * 3
    b = a.copy()
    b[:, 2] = (250, 4, 0, 255)
    assert P.benzer(b, 0, 0, 5).all() and not P.benzer(b, 0, 0, 3).all()
    b[:, 0], b[0, 0] = 0, (9, 9, 9, 0)
    assert cizim(P.benzer(b, 0, 0, 255)) == ["#..."] * 3, "saydamın rengi önemsiz, dolu alana geçmez"
    capraz = np.zeros((2, 2, 4), np.uint8)
    capraz[0, 0] = capraz[1, 1] = P.renk(KIRMIZI)
    assert P.benzer(capraz, 0, 0).sum() == 1, "çapraz komşuya sızmaz"
    # birleştirme: görünürlük, opaklık, bölge
    alt, ust = dolu(4, 3, "#000000"), dolu(4, 3, "#ffffff")
    ust[:, :2] = 0
    b = belge(alt, ust)
    assert P.birlestir(b)[0].tolist() == [[0, 0, 0, 255]] * 2 + [[255] * 4] * 2
    assert P.birlestir(b.kat(1, opaklik=0.5))[0, 3].tolist() == [128, 128, 128, 255]
    assert P.birlestir(b.kat(0, gorunur=False))[0, 0].tolist() == [0] * 4 and not P.birlestir(b.kat(0, gorunur=False).kat(1, gorunur=False)).any()
    y = P.birlestir(b.kat(0, gorunur=False).kat(1, opaklik=0.5))
    assert y[0, 3].tolist() == [255, 255, 255, 128], "saydam zeminde renk kararmaz"
    x = P.birlestir(b.kat(1, opaklik=0.3))
    assert np.array_equal(P.birlestir(b.kat(1, opaklik=0.3), (1, 1, 4, 3)), x[1:3, 1:4])
    assert not hata_mi(lambda: b.katmanlar[0].im.__setitem__(0, 1)) == "", "geçmişteki resim değiştirilemez"


def test_tasima_ve_tuval():
    a = np.zeros((4, 5, 4), np.uint8)
    a[1, 1], a[1, 2] = P.renk(KIRMIZI), P.renk(YESIL)
    s = P.dikdortgen((1, 1), (2, 2), 5, 4)
    y = P.kaldir(a, s)
    assert (y.x, y.y) == (1, 1) and y.im.shape == (2, 2, 4) and not y.taban.any()
    im, m = y._replace(x=4, y=0).oturt()
    assert im[0, 4].tolist() == list(P.renk(KIRMIZI)) and (im[..., 3] > 0).sum() == 1 and m.sum() == 2
    im, m = y.oturt()
    assert np.array_equal(im, a) and np.array_equal(m, s), "dışarı çıkan parça geri gelir"
    assert not y._replace(x=99).oturt()[1].any() and P.kaldir(a, np.zeros((4, 5), bool)) is None
    assert np.array_equal(P.kaldir(a, s, True).taban, a)
    b = belge(a, secim=P.dondur(s))
    for k in ("yatay", "dikey"):
        d = P.cevir(P.cevir(b, k), k)
        assert np.array_equal(d.katmanlar[0].im, a) and np.array_equal(d.secim, s)
    d = P.cevir(b, "saga")
    assert (d.en, d.boy) == (4, 5) and d.katmanlar[0].im[1, 2].tolist() == list(P.renk(KIRMIZI)) and d.secim.shape == (5, 4)
    assert np.array_equal(P.cevir(d, "sola").katmanlar[0].im, a)
    d = P.tuval_boyu(b, 3, 6, -1, 2)
    assert d.katmanlar[0].im.shape == (6, 3, 4) and d.katmanlar[0].im[3, 0].tolist() == list(P.renk(KIRMIZI)) and d.secim is None
    d = P.olcekle(b, 15, 12).katmanlar[0].im
    assert np.array_equal(d, a.repeat(3, 0).repeat(3, 1)) and np.array_equal(P.olcekle(belge(d), 5, 4).katmanlar[0].im, a)
    d = P.renk_degistir(b, KIRMIZI, "#0000ff").katmanlar[0].im
    assert d[1, 1].tolist() == [0, 0, 255, 255] and d[1, 2].tolist() == list(P.renk(YESIL)) and not d[0].any()
    d = P.dis_cizgi(a, P.renk("#000000"))
    assert cizim(d[..., 3] > 0) == [".##..", "####.", ".##..", "....."] and np.array_equal(d[1, 1:3], a[1, 1:3])


def test_dosyalar(d):
    a = np.random.default_rng(3).integers(0, 255, (9, 6, 4), np.uint8)
    b = belge(a, dolu(6, 9, YESIL)).kat(1, ad="Gölge ğüş", opaklik=0.4, gorunur=False)
    (d / "a.tpx").write_bytes(P.yaz(b))
    o = P.oku(d / "a.tpx")
    assert (o.en, o.boy, o.palet, o.secim) == (6, 9, b.palet, None) and [k[:1] + k[2:] for k in o.katmanlar] == [k[:1] + k[2:] for k in b.katmanlar]
    assert all(np.array_equal(x.im, y.im) for x, y in zip(o.katmanlar, b.katmanlar)), "saydam piksellerin rengi de korunur"
    (d / "bozuk.tpx").write_bytes(b"merhaba")
    assert "bozuk.tpx" in hata_mi(lambda: P.oku(d / "bozuk.tpx"))
    for alan, deger in (("surum", 99), ("en", 5000), ("en", 7), ("katmanlar", [])):
        with zipfile.ZipFile(d / "a.tpx") as z, zipfile.ZipFile(d / "b.tpx", "w") as y:
            for ad in z.namelist():
                y.writestr(ad, z.read(ad) if ad != "piksel.json" else json.dumps({**json.loads(z.read(ad)), alan: deger}))
        assert hata_mi(lambda: P.oku(d / "b.tpx")), alan
    im = np.array(Image.open(io.BytesIO(P.png(a, 3))))
    assert np.array_equal(im, a.repeat(3, 0).repeat(3, 1))
    Image.new("RGB", (P.EN_COK + 1, 4)).save(d / "buyuk.png")
    assert "1024" in hata_mi(lambda: P.resim_oku(d / "buyuk.png"))
    # paletler
    for ad, r in P.PALETLER.items():
        assert len(set(r)) == len(r) and all(len(x) == 7 for x in r), ad
    for u in (".gpl", ".hex"):
        P.palet_yaz(d / f"p{u}", P.PALETLER["Tayf 32"])
        assert P.palet_oku(d / f"p{u}") == P.PALETLER["Tayf 32"]
    (d / "p.pal").write_text("JASC-PAL\n0100\n2\n255 0 0\n0 255 0\n")
    assert P.palet_oku(d / "p.pal") == (KIRMIZI, YESIL)
    (d / "bos.gpl").write_text("GIMP Palette\n#\n")
    assert hata_mi(lambda: P.palet_oku(d / "bos.gpl"))
    for r in ("#e8a33d", "#000000", "#ffffff", "#808080", "#3a9fa8"):
        t = P.tonlar(r)
        isik = [max(P.renk(x)[:3]) for x in t]
        assert len(t) == 7 and t[3] == r and isik == sorted(isik), (r, t)
    assert P.resimden_palet(np.concatenate([dolu(2, 2, "#ffffff"), dolu(1, 2, "#000000"), np.zeros((2, 1, 4), np.uint8)], 1)) == ("#000000", "#ffffff")


# ---------- pencere ----------

def test_karo():
    assert max(R.set_resmi([np.zeros((256, 256, 4), np.uint8)] * 1040, 256, 256)[0].shape) <= T.TABLO_COK
    """Döşenen desende kenardan çıkan karşı kenardan girer."""
    iki = (True, True)

    def ciz(en, yuk, L, karo=iki, **d):
        y = P.Yol(en, yuk, karo)
        y.noktalar(L)
        return cizim(y.maske(**d))
    assert ciz(4, 2, [(3, 0), (4, 0), (5, 1)]) == ["#..#", ".#.."] and ciz(4, 2, [(-1, -1)]) == ["....", "...#"]
    assert ciz(4, 2, [(3, 0), (4, 0), (3, 2)], (True, False)) == ["#..#", "...."]
    assert ciz(5, 5, [(0, 0)], boy=3) == ["##..#", "##..#", ".....", ".....", "##..#"], "kalın uç da sarar"
    assert ciz(2, 2, [(0, 0)], boy=9) == ["##", "##"] and ciz(5, 1, [(500, 0)]) == ["#...."]
    y = P.Yol(5, 4, iki)
    y.sekil("dikdortgen", (3, 3), (6, 5))
    assert cizim(y.maske()) == [".#.#.", "##.##", ".....", "##.##"]
    im = P.boya(P.bos(5, 3), np.array([[0, 0, 1, 0, 0]] * 3, bool), P.renk(KIRMIZI))
    assert cizim(P.benzer(im, 0, 0)) == ["##..."] * 3 and cizim(P.benzer(im, 0, 0, karo=(True, False))) == ["##.##"] * 3
    assert cizim(P.benzer(im, 0, 0, karo=(False, True))) == ["##..."] * 3
    b = P.dose(belge(im), 2, 1)
    assert cizim(b.katmanlar[0].im[..., 3] > 0) == ["....#"] * 3 and np.array_equal(P.dose(b, 3, 2).katmanlar[0].im, im)
    p = pencere()
    s = p.s
    once = s.n
    p.karo_d.click()
    assert s.karo == iki and p.e_karo[iki].isChecked() and s.n < once
    surukle(s, (14, 5), (18, 5))
    assert dolular(p, KIRMIZI) == {(14, 5), (15, 5), (0, 5), (1, 5), (2, 5)}
    f = s.devicePixelRatioF()
    assert s.grab().toImage().pixelColor((s.yeri(17, 5) * f).toPoint()).red() > 150, "komşu karoda da görünür"
    p._arac("damlalik")
    s.renkler[0] = YESIL
    surukle(s, (-2, 5))
    assert s.renkler[0] == KIRMIZI
    p._arac("doldur")
    s.renkler[0] = YESIL
    surukle(s, (20, -3))
    assert p.im[..., 3].all() and len(dolular(p, KIRMIZI)) == 5
    p.e_karo[True, False].trigger()
    assert s.karo == (True, False) and p.karo_d.isChecked()
    p.karo_d.click()
    assert s.karo == (False, False) and s.n == once and p.e_karo[False, False].isChecked()
    p.kayitli = p.b
    p.close()


def test_kareler(d):
    a = [dolu(4, 3, P.onalti((i * 20, 0, 0))) for i in range(5)]
    b = P.kareli([P.dondur(x) for x in a], [100, 50, 50, 200, 100], "K", P.PALETLER["Dört yeşil"])
    kirmizi = lambda b: [int(im[0, 0, 0]) // 20 for im in P.tum(b, b.katmanlar[0])]
    assert kirmizi(b) == [0, 1, 2, 3, 4] and P.kareye(b, 3).katmanlar[0].im is b.katmanlar[0].imler[3]
    c = P.kareye(b, 3)
    assert kirmizi(c) == [0, 1, 2, 3, 4] and P.ayni_is(b, c) and kirmizi(P.kareye(c, 0)) == [0, 1, 2, 3, 4]
    c = c.kat(0, im=dolu(4, 3, "#b40000"))
    assert kirmizi(P.kareye(c, 1)) == [0, 1, 2, 9, 4] and not P.ayni_is(b, c)
    b = b._replace(etiketler=(P.Etiket("yürü", 1, 3), P.Etiket("dur", 4, 4, "geri")))
    e = lambda b: [(x.ilk, x.son) for x in b.etiketler]
    c = P.kare_ekle(b, 1, 2)
    assert kirmizi(c) == [0, 1, 2, 1, 2, 3, 4] and c.kare == 3 and c.kareler == (100, 50, 50, 50, 50, 200, 100) and e(c) == [(1, 5), (6, 6)]
    c = P.kare_ekle(b, 3, 3, False)
    assert not P.tum(c, c.katmanlar[0])[4].any() and c.kare == 4 and c.kareler[4] == 200 and e(c) == [(1, 4), (5, 5)]
    c = P.kare_sil(P.kareye(b, 4), 0, 1)
    assert kirmizi(c) == [2, 3, 4] and c.kare == 2 and e(c) == [(0, 1), (2, 2)]
    assert e(P.kare_sil(b, 1, 3)) == [(1, 1)] and e(P.kare_sil(b, 3, 4)) == [(1, 2)] and P.kare_sil(P.kareye(b, 4), 4, 4).kare == 3
    assert hata_mi(lambda: P.kare_sil(b, 0, 4)) and hata_mi(lambda: P.kare_ekle(b._replace(kareler=(100,) * P.KARE_COK), 0, 0))
    assert kirmizi(P.kare_tasi(b, 0, 1, 4)) == [2, 3, 0, 1, 4] and kirmizi(P.kare_tasi(b, 3, 4, 0)) == [3, 4, 0, 1, 2]
    assert P.kare_tasi(b, 1, 2, 2) is b and P.kare_tasi(b, 0, 0, 5).kare == 4 and kirmizi(P.kare_tasi(b, 0, 0, 5)) == [1, 2, 3, 4, 0]
    assert P.kare_sure(b, 1, 2, 5).kareler == (100, 10, 10, 200, 100)
    assert P.oynatma(b) == [0, 1, 2, 3, 4] and P.oynatma(b, P.Etiket("x", 1, 3, "geri")) == [3, 2, 1]
    assert P.oynatma(b, P.Etiket("x", 1, 4, "gidipgel")) == [1, 2, 3, 4, 3, 2] and P.oynatma(b, P.Etiket("x", 2, 2, "gidipgel")) == [2]
    assert P.oynatma(b, P.Etiket("x", 1, 2, "gidipgel")) == [1, 2]
    # bütün kareleri değiştiren işler; aynı resmi paylaşan kareler paylaşmayı sürdürür
    c = P.kare_ekle(b, 0, 0)
    c = P.renk_degistir(c, "#140000", "#280000")
    assert kirmizi(c) == [0, 0, 2, 2, 3, 4] and c.katmanlar[0].im is c.katmanlar[0].imler[0]
    c = P.cevir(b, "saga")
    assert all(im.shape == (4, 3, 4) for im in P.tum(c, c.katmanlar[0]))
    nokta = np.zeros((3, 4, 4), np.uint8)
    nokta[0, 0] = 240, 0, 0, 255
    ust = P.uydur(b, P.Kat("Üst", P.dondur(nokta)))
    iki = b._replace(katmanlar=(*b.katmanlar, ust))
    c = P.katman_birlestir(iki, 1)
    assert kirmizi(c) == [12, 1, 2, 3, 4] and len(c.katmanlar) == 1 and P.dolu_alan(b).all()
    # dosya
    iki = P.kareye(iki, 2)
    P.dosya.bayt_yaz(d / "k.tpx", P.yaz(iki))
    o = P.oku(d / "k.tpx")
    assert o.kare == 2 and o.kareler == iki.kareler and o.etiketler == iki.etiketler
    assert all(np.array_equal(x, y) for k, m in zip(o.katmanlar, iki.katmanlar) for x, y in zip(P.tum(o, k), P.tum(iki, m)))
    with zipfile.ZipFile(d / "k.tpx") as z:
        assert len(z.namelist()) == 1 + 5 + 2 and json.loads(z.read("piksel.json"))["surum"] == 2, "boş kareler tek resim"
    # GIF: renkler, saydamlık ve süreler aynen döner
    kareler = []
    for i in range(4):
        x = np.zeros((6, 8, 4), np.uint8)
        x[i, 1:4], x[5, i * 2] = (232, 163, 61 + i, 255), (0, 0, 0, 255)
        kareler.append(P.dondur(x))
    g = P.kareli(kareler, [100, 33, 33, 250], "K", ())
    for kat in (1, 3):
        v, azaldi = P.gif(g, None, kat)
        (d / "a.gif").write_bytes(v)
        L, sureler = P.kareleri_oku(d / "a.gif")
        assert not azaldi and len(L) == 4 and all(np.array_equal(x, y.repeat(kat, 0).repeat(kat, 1)) for x, y in zip(L, kareler)), kat
        assert sureler == [100, 30, 40, 250]
    (d / "a.gif").write_bytes(P.gif(g, P.Etiket("x", 0, 2, "gidipgel"))[0])
    assert [np.array_equal(x, kareler[i]) for x, i in zip(P.kareleri_oku(d / "a.gif")[0], (0, 1, 2, 1))] == [True] * 4
    ton = np.dstack([*np.meshgrid(np.arange(40, dtype=np.uint8) * 6, np.arange(40, dtype=np.uint8) * 6), np.full((40, 40), 90, np.uint8), np.full((40, 40), 255, np.uint8)])
    ton[:5, :5] = 0
    v, azaldi = P.gif(P.kareli([P.dondur(ton), P.dondur(ton[::-1].copy())], [100, 100], "K", ()))
    (d / "b.gif").write_bytes(v)
    L = P.kareleri_oku(d / "b.gif")[0]
    assert azaldi and len(L) == 2 and np.array_equal(L[0][..., 3], ton[..., 3]) and np.abs(L[0].astype(int) - ton).max() < 40
    yari = P.kareli([P.dondur(np.where(x[..., 3:] > 0, x, np.uint8([9, 8, 7, 77]))) for x in kareler], [100, 33, 40, 250], "K", ())
    for u, sure in ((".png", [100, 33, 40, 250]), (".webp", [100, 33, 40, 250])):  # hareketli PNG ve WebP: yarı saydam da, süre de aynen
        (d / f"h{u}").write_bytes(P.hareketli(yari, u, None, 2))
        L, sureler = P.kareleri_oku(d / f"h{u}")
        assert sureler == sure and len(L) == 4 and all(np.array_equal(x, P.birlestir(P.kareye(yari, j)).repeat(2, 0).repeat(2, 1)) for j, x in enumerate(L)), (u, sureler)
    # tek kare de olur; hareketsiz resim tek karedir
    (d / "c.gif").write_bytes(P.gif(P.kareli(kareler[:1], [100], "K", ()))[0])
    assert np.array_equal(P.kareleri_oku(d / "c.gif")[0][0], kareler[0]) and len(P.kareleri_oku(d / "c.gif")[0]) == 1
    P.Image.fromarray(kareler[0]).save(d / "a.webp", save_all=True, append_images=[P.Image.fromarray(x) for x in kareler[1:]], duration=[100, 40, 40, 250], lossless=True)
    P.Image.fromarray(kareler[0]).save(d / "a.png", save_all=True, append_images=[P.Image.fromarray(x) for x in kareler[1:]], duration=[100, 40, 40, 250], disposal=1, blend=0)
    for ad in ("a.webp", "a.png"):
        L, sureler = P.kareleri_oku(d / ad)
        assert [bool(np.array_equal(x[..., 3], y[..., 3])) for x, y in zip(L, kareler)] == [True] * 4 and sureler == [100, 40, 40, 250], (ad, sureler)


def fare(s, tur, p, dugme=Qt.LeftButton, tus=Qt.NoModifier):
    q = s.yeri(*p)
    s.event(QMouseEvent(tur, q, s.mapToGlobal(q.toPoint()), Qt.NoButton if tur == QEvent.MouseMove else dugme,
                        Qt.NoButton if tur == QEvent.MouseButtonRelease else dugme, tus))


def surukle(s, *L, dugme=Qt.LeftButton, tus=Qt.NoModifier):
    fare(s, QEvent.MouseButtonPress, L[0], dugme, tus)
    for p in L[1:]:
        fare(s, QEvent.MouseMove, p, dugme, tus)
    fare(s, QEvent.MouseButtonRelease, L[-1], dugme, tus)


def ekran_dogru(p):
    """Tuvalde duran resim, belgenin baştan birleştirilmiş hâliyle aynı olmalı."""
    assert np.array_equal(p.s.a, P.birlestir(p.b))


def dolular(p, r):
    return {(x, y) for y, x in np.argwhere((p.im == P.renk(r)).all(2)).tolist()}


def pencere(en=16, boy=16):
    p = C.PikselPenceresi()
    p.resize(1280, 820)
    p.show()
    p.yeni(en, boy)
    p.s.renkler[:] = [KIRMIZI, YESIL]
    QTest.qWait(50)
    return p


def test_tablo(d):
    """Kareler tabloya dizilir, JSON'dan ya da elle bölünerek aynen geri gelir."""
    a = [P.dondur(dolu(4, 2, P.onalti((40 + i * 30, 0, 9)))) for i in range(6)]
    b = P.kareli(a, [100, 50, 50, 200, 100, 80], "K", ())._replace(etiketler=(P.Etiket("yürü", 1, 3, "gidipgel"), P.Etiket("dur", 2, 4)))
    ayni = lambda L, M: len(L) == len(M) and all(np.array_equal(x, y) for x, y in zip(L, M))
    Y = lambda k: T.yerler(b, list(range(6)), k)
    assert Y("sira")[5] == (5, 0) and Y("sutun")[5] == (0, 5) and T.olcu(b, Y("kare"), 0, 1) == (8, 6)
    assert Y("etiket") == [(0, 2), (0, 0), (1, 0), (2, 0), (0, 1), (1, 2)], "iç içe etikette kare bir kez yer alır"
    for dizilis in ("kare", "sira", "sutun", "etiket"):
        for bosluk, kat in ((0, 1), (2, 3)):
            im, v = T.tablo(b, "k.png", None, dizilis, bosluk, kat)
            im = im.repeat(kat, 0).repeat(kat, 1)
            assert (v["meta"]["size"]["w"], v["meta"]["size"]["h"]) == im.shape[1::-1]
            L, sureler, etiketler = T.jsondan(im, json.dumps(v))
            assert ayni(L, [x.repeat(kat, 0).repeat(kat, 1) for x in a]) and tuple(sureler) == b.kareler and etiketler == b.etiketler
    v = T.tablo(b, "k.png", b.etiketler[1])[1]
    assert len(v["frames"]) == 3 and [(e["from"], e["to"]) for e in v["meta"]["frameTags"]] == [(0, 1), (0, 2)]
    # başka araçların yazdığı: ad -> kare sözlüğü, kırpılmış ve yatırılmış
    im = np.zeros((4, 4, 4), np.uint8)
    im[1, 1], im[2, 1] = (1, 2, 3, 255), (4, 5, 6, 255)
    k = {"frame": {"x": 1, "y": 1, "w": 2, "h": 1}, "rotated": True, "spriteSourceSize": {"x": 1, "y": 2, "w": 2, "h": 1}, "sourceSize": {"w": 5, "h": 4}}
    L = T.jsondan(im, json.dumps({"frames": {"a.png": k}}))[0]
    assert L[0].shape == (4, 5, 4) and L[0][2, 1:3, 0].tolist() == [1, 4] and (L[0][..., 3] > 0).sum() == 2
    for bozuk in ("[]", "{", '{"frames": []}', '{"frames": [{"frame": {"x": 3, "y": 0, "w": 9, "h": 1}}]}', '{"frames": [{"frame": 5}]}', '{"frames": 5}'):
        assert hata_mi(lambda: T.jsondan(im, bozuk))
    # elle bölme
    im = T.tablo(b, "k.png", None, "kare", 1)[0]
    assert ayni(T.bol(im, 4, 2, 0, 0, 1), a) and len(T.bol(im, 4, 2, 4 + 1, 0, 1)) == 3
    im = np.concatenate([a[0], np.zeros_like(a[0])], 1)
    assert len(T.bol(im, 4, 2)) == 1 and len(T.bol(im, 4, 2, bos_at=False)) == 2 and hata_mi(lambda: T.bol(im, 9, 2))
    assert T.tahmin(128, 32) == (32, 32) and T.tahmin(96, 64) == (32, 32) and T.tahmin(17, 13) == (17, 13) and T.tahmin(60, 40) == (20, 20) and T.tahmin(128, 128) == (64, 64)
    assert hata_mi(lambda: T.tablo(b, "k.png", None, "sira", 64, 200))
    # pencerede
    p = pencere()
    p._baslat(b, "k.tpx")
    pen = T.TabloPenceresi(p, b)
    assert "8 x 6" in pen.olcu.text() and pen.dizilis.count() == 4
    p.tablo_aktar(d / "tablo.png", True, dizilis="sira", kat=2)
    p.kayitli = p.b
    for ad in ("tablo.png", "tablo.json"):
        p.tablo_ac(d / ad)
        assert p.b.en == 8 and len(p.b.kareler) == 6 and p.b.etiketler == b.etiketler and p.b.kareler == b.kareler and not p.kaydedilmemis()
    (d / "tablo.json").unlink()
    sorulan = []

    def exec_(s):
        sorulan.append(s.sayi.text())
        s.en.setValue(8)
        s.boy.setValue(4)
        return s.Accepted
    eski, T.BolPenceresi.exec_ = T.BolPenceresi.exec_, exec_
    p.tablo_ac(d / "tablo.png")
    T.BolPenceresi.exec_ = eski
    assert sorulan and len(p.b.kareler) == 6 and p.b.boy == 4 and not p.b.etiketler
    p.close()


def test_yazi():
    # her harf kendine benzemez: takımda aynı görünen iki harf olmasın (büyük O ile sıfır minikte de ayrı)
    for i, t in enumerate(Y.TAKIM):
        goruntu = {}
        for h, m in t.items():
            if h and (i == 0 or h not in "abcçdefgğhıijklmnoöpqrsştuüvwxyzâîû"):
                k = P.kutusu(m)
                anahtar = (m.tobytes(), m.shape)
                assert anahtar not in goruntu, (i, h, goruntu.get(anahtar))
                assert k or h == " ", h
                goruntu[anahtar] = h
        assert set("ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZabcçdefgğhıijklmnoöprsştuüvyz0123456789.,:;!?'\"()+-%₺") <= set(t)
        assert len({len(m) for m in t.values()}) == 1
    assert cizim(Y.yazi_maskesi("I", 1)) == ["#"] * 5 and cizim(Y.yazi_maskesi("i", 1)) == ["#", ".", *["#"] * 5]
    assert Y.yazi_maskesi("1.", 1, aralik=2).shape == (5, 6)
    a = Y.yazi_maskesi("II\nI", 1, hiza=2)
    assert a.shape[1] == 3 and a[-1].tolist() == [False, False, True] and np.array_equal(Y.yazi_maskesi("I", 1, 3), np.ones((15, 3), bool))
    assert Y.yazi_maskesi(" \n") is None and Y.yazi_maskesi("") is None and Y.yazi_maskesi("漢").shape == (7, 3)
    m = Y.yazi_maskesi("Şığ", "DejaVu Sans", 14)
    assert m.shape[0] >= 12 and 0 < m.mean() < 0.9
    im = Y.yazi_resmi(np.ones((1, 1), bool), KIRMIZI, YESIL)
    assert im.shape == (3, 3, 4) and im[1, 1].tolist() == [255, 0, 0, 255] and im[0, 1].tolist() == [0, 255, 0, 255] and not im[0, 0, 3]
    p = pencere(32, 16)
    p._arac("yazi")

    def exec_(s):
        assert not s.tamam.isEnabled()
        s.metin.setPlainText("Aı")
        s.cizgi.setChecked(True)
        s.accept()
        return s.Accepted
    eski, Y.YaziPenceresi.exec_ = Y.YaziPenceresi.exec_, exec_
    n = p.sira
    surukle(p.s, (4, 3))
    QTest.qWait(50)
    assert p.sira == n + 1 and p.b.katmanlar[-1].ad == "Aı" and p.s.arac == "tasi" and P.kutusu(p.im[..., 3] > 0)[:2] == (4, 3)
    assert (5, 6) in dolular(p, KIRMIZI) and p.s.ayar["kusursuz"] is False
    QTest.keyClick(p.s, Qt.Key_Right)
    assert P.kutusu(p.im[..., 3] > 0)[:2] == (5, 3)
    d = Y.YaziPenceresi(p, p.s.renkler, p.s.zemin)
    assert d.cizgi.isChecked() and d.tip.currentData() == 0, "ayarlar kalır"
    d.tip.setCurrentIndex(3)
    assert d.boy.suffix() == " piksel"
    Y.YaziPenceresi.exec_ = eski
    p.kayitli = p.b
    p.close()


def test_foto(d):
    """Fotoğraf istenen boya ve renge iner; saydam yer saydam kalır."""
    y, x = np.mgrid[0:300, 0:400].astype(np.float32)
    foto = np.dstack([x * 0.6, y * 0.8, 200 - x * 0.3, np.full_like(x, 255)]).astype(np.uint8)
    foto[:60, :80, 3] = 0
    foto[:60, :80, :3] = 255, 0, 255  # saydam yerin rengi kenara bulaşmaz
    for titretme in ("yok", "desen", "dagit"):
        im, palet = F.cevir(foto, 40, 30, 8, titretme)
        renkler = set(P.resimden_palet(im))
        assert im.shape == (30, 40, 4) and 2 < len(renkler) <= 8 and renkler <= set(palet), titretme
        assert not im[:6, :8].any() and im[6:, 8:, 3].all()
        assert np.array_equal(im, F.cevir(foto, 40, 30, 8, titretme)[0]), "aynı ayar aynı sonuç"
        im, palet = F.cevir(foto, 40, 30, P.PALETLER["Sekiz gri"], titretme)
        assert set(P.resimden_palet(im)) <= set(palet) == set(P.PALETLER["Sekiz gri"])
    fark = lambda t: abs(float(F.cevir(foto, 80, 60, 4, t)[0][20:, 20:, :3].mean((0, 1)).sum()) - float(foto[100:, 100:, :3].mean((0, 1)).sum()))
    assert fark("dagit") < 12
    az = np.zeros((10, 10, 4), np.uint8)
    az[:] = 10, 20, 30, 255
    az[5:, :, 0] = 90
    im, palet = F.cevir(az, 10, 10, 16)
    assert np.array_equal(im, az) and set(palet) == {"#0a141e", "#5a141e"}, "zaten az renkliyse renkler değişmez"
    assert not F.cevir(np.zeros((9, 9, 4), np.uint8), 3, 3)[0].any() and F.cevir(az, 1, 1, 2)[0].shape == (1, 1, 4)
    gri = F.cevir(foto, 20, 15, 8, doygunluk=-100)[0]
    assert int(np.ptp(gri[..., :3].astype(int), 2).max()) < 6
    assert F.cevir(foto, 20, 15, 8, parlaklik=60)[0][8:, 8:, :3].mean() > F.cevir(foto, 20, 15, 8)[0][8:, 8:, :3].mean() + 20
    # pencerede: büyük fotoğraf açınca boyu sorulur
    buyuk = foto.repeat(5, 0).repeat(5, 1)
    Image.fromarray(buyuk).save(d / "manzara.png")
    p = pencere()
    p.kayitli = p.b
    L = []

    def exec_(s):
        L.append((s.en.value(), s.boy.value(), s.nereye.count()))
        s.en.setValue(32)
        s.renk.setCurrentIndex(s.renk.findText("Orman"))
        s.nereye.setCurrentIndex(nereye)
        s.accept()
        return s.Accepted
    eski, F.FotoPenceresi.exec_ = F.FotoPenceresi.exec_, exec_
    nereye = 0
    p.proje_yukle(d / "manzara.png")
    assert L == [(64, 48, 2)] and (p.b.en, p.b.boy) == (32, 24) and p.b.palet == P.PALETLER["Orman"] and p.kaydedilmemis()
    nereye, n = 1, p.sira
    p.resim_al(C.qresim(foto).convertToFormat(QImage.Format_ARGB32_Premultiplied), "gelen")
    assert p.sira == n + 1 and p.b.katmanlar[-1].ad == "gelen" and p.b.en == 32 and not p.im[0, 0, 3]
    F.FotoPenceresi.exec_ = eski
    p.kayitli = p.b
    p.close()


def test_arac_hesabi():
    L = A.egri((0, 0), (10, 0), (5, 6))
    assert L[0] == (0, 0) and L[-1] == (10, 0) and (5, 6) in L and all(max(abs(a - c), abs(b - d)) <= 1 for (a, b), (c, d) in zip(L, L[1:]))
    assert max(np.hypot(*p) for p in A.sprey((0, 0), 20, 500, np.random.default_rng(1))) <= 10.8
    # geçiş: uçlar tam renk, arada karışım sayısı yöne göre artar
    renkler = A.ara_renkler("#000000", "#ffffff", 3)
    assert renkler[0] == "#000000" and renkler[2] == "#ffffff" and len(set(renkler)) == 3
    im = P.bos(32, 8)
    for desen in (0, 2, 4, 8):
        g = A.gecis(im, np.ones((8, 32), bool), (0, 0), (31, 0), renkler, desen)
        assert set(P.resimden_palet(g)) == set(renkler) and not g[:, 0, 0].any() and (g[:, 31, 0] == 255).all()
        orta = g[..., 0].astype(int).mean(0)
        assert (np.diff(orta.reshape(4, 8).mean(1)) >= (desen > 0)).all(), desen
    d = A.gecis(im, np.ones((8, 32), bool), (16, 4), (26, 4), renkler, 0, True)
    assert not d[4, 16, :3].any() and d[4, 0, 0] == d[4, 31, 0] == 255
    # gölge: palette bir basamak, en koyuda durur, saydama dokunmaz
    p = P.PALETLER["Sekiz gri"]
    a = dolu(4, 1, p[3]).copy()
    a[0, 3] = 0
    m = np.ones((1, 4), bool)
    assert P.onalti(A.golgele(a, m, p, False)[0, 0]) == p[2] and P.onalti(A.golgele(a, m, p, True)[0, 0]) == p[4]
    assert not A.golgele(a, m, p, True)[0, 3].any()
    k = dolu(2, 1, p[0])
    assert np.array_equal(A.golgele(k, np.ones((1, 2), bool), p, False), k)
    # damga: kenarda kesilir, karo modunda karşıdan girer
    t, f = np.zeros((4, 4, 4), np.uint8), dolu(2, 2, KIRMIZI)
    assert A.damga(t, f, 3, 3) == (3, 3, 4, 4) and t[..., 3].astype(bool).sum() == 1 and A.damga(t, f, 9, 9) is None
    assert A.damga(t, f, 3, 3, (True, True)) and t[0, 0, 3] and t[3, 0, 3] and t[0, 3, 3]
    # dönüştürme
    r = np.random.default_rng(3).integers(0, 255, (5, 7, 4), np.uint8)
    r[..., 3] = 255
    y = P.Yuzen(P.bos(20, 20), np.ascontiguousarray(r), np.ones((5, 7), bool), 4, 6)
    ayni = A.donustur(y, 7.5, 8.5, 7, 5)
    assert (ayni.x, ayni.y) == (4, 6) and np.array_equal(ayni.im, r) and ayni.maske.all()
    iki = A.donustur(y, 11, 11, 14, 10)
    assert np.array_equal(iki.im, r.repeat(2, 0).repeat(2, 1))
    assert np.array_equal(A.donustur(y, 7.5, 8.5, -7, 5).im, r[:, ::-1])
    s = A.donustur(y, 7.5, 8.5, 7, 5, 90)
    assert s.im.shape[:2] == (7, 5) and np.array_equal(s.im, np.rot90(r, -1)) and s.maske.all()
    e = A.donustur(y, 7.5, 8.5, 7, 5, 30)
    assert {tuple(x) for x in e.im[e.maske]} <= {tuple(x) for x in r.reshape(-1, 4)} and 25 <= e.maske.sum() <= 45


def test_karisim_grup_bag(d):
    alt, ust = dolu(2, 1, "#808080").copy(), dolu(2, 1, "#ff8000").copy()
    alt[0, 1] = 0
    im = lambda kip, o=1.0: P.birlestir(P.Belge(2, 1, (P.Kat("a", alt), P.Kat("b", ust, karisim=kip, opaklik=o)), ()))
    beklenen = {"normal": (255, 128, 0), "carpma": (128, 64, 0), "ekran": (255, 192, 128), "koyu": (128, 128, 0), "acik": (255, 128, 128), "toplama": (255, 255, 128),
                "fark": (127, 0, 128)}
    for kip, r in beklenen.items():
        a = im(kip)
        assert np.abs(a[0, 0, :3].astype(int) - r).max() <= 1 and tuple(a[0, 1]) == (255, 128, 0, 255), kip  # altı saydamsa kendi rengi
    assert all(im(k, 0.0)[0, 0, 0] == 128 and im(k)[0, 0, 3] == 255 for k in P.KARISIMLAR)
    # gruplar
    b = belge(*[dolu(2, 2, KIRMIZI)] * 4)
    adlar = lambda b: "".join(f"{k.ad[1]}{'abc'[k.grup - 1] if k.grup else ''} " for k in b.katmanlar).strip()
    b, i = P.grupla(b, 1, "G")
    assert adlar(b) == "0 1a 2 3" and i == 1
    b, i = P.kat_tasi(b, 2, -1)
    assert adlar(b) == "0 1a 2a 3" and i == 2, "kenardan gruba girer"
    b, i = P.kat_tasi(b, 2, -1)
    assert adlar(b) == "0 2a 1a 3" and i == 1
    assert adlar(P.grup_tasi(b, 1, 1)) == "0 3 2a 1a" and adlar(P.grup_tasi(b, 1, -1)) == "2a 1a 0 3" and P.grup_tasi(P.grup_tasi(b, 1, 1), 1, 1) == P.grup_tasi(b, 1, 1)
    assert adlar(P.kat_tasi(b, 1, -1)[0]) == "0 2 1a 3"
    gizli = b._replace(gruplar=(b.gruplar[0]._replace(gorunur=False),))
    assert not P.gorunur(gizli, gizli.katmanlar[1]) and P.gorunur(gizli, gizli.katmanlar[0])
    assert adlar(P.gruplari_duzelt(b._replace(katmanlar=(b.katmanlar[1], b.katmanlar[0], b.katmanlar[2])))) == "2a 0 1"
    assert not P.gruplari_duzelt(b._replace(katmanlar=(b.katmanlar[0],))).gruplar and adlar(P.grup_dagit(b, 1)) == "0 2 1 3"
    # bağlı kareler
    b = P.kare_ekle(P.kare_ekle(belge(dolu(2, 2, KIRMIZI)), 0, 0), 1, 1)
    b = P.kare_bagla(b, 0, 1, 2)
    mavi = dolu(2, 2, "#0000ff")
    b = b.kat(0, im=mavi)
    r = lambda b: [P.onalti(x[0, 0])[1:3] for x in P.tum(b, b.katmanlar[0])]
    assert b.kare == 2 and r(b) == ["ff", "00", "00"]
    assert r(P.kareye(b, 1).kat(0, im=dolu(2, 2, "#110000"))) == ["ff", "11", "11"] and r(P.kareye(b, 0).kat(0, im=mavi)) == ["00"] * 3
    c = P.kare_ekle(b, 2, 2)
    assert len(c.katmanlar[0].bag) == 4 and r(c.kat(0, im=dolu(2, 2, "#110000"))) == ["ff", "00", "00", "11"], "yeni kare bağsızdır"
    c = P.kare_sirala(b, (2, 0, 1))
    assert r(c.kat(0, im=dolu(2, 2, "#110000"))) == ["11", "ff", "11"]
    assert r(P.kare_coz(b, 0, 2, 2).kat(0, im=dolu(2, 2, "#110000"))) == ["ff", "00", "11"] and P.kare_sil(b, 0, 0).katmanlar[0].bag == b.katmanlar[0].bag[1:]
    # dosya
    b = P.grupla(b, 0, "Kol")[0].kat(0, karisim="ekran")._replace(sinirli=True, ornek=P.Ornek(dolu(5, 3, YESIL), 0.25, False))
    (d / "yeni3.tpx").write_bytes(P.yaz(b))
    o = P.oku(d / "yeni3.tpx")
    assert o.gruplar == b.gruplar and o.katmanlar[0].karisim == "ekran" and o.katmanlar[0].bag == b.katmanlar[0].bag and o.sinirli and o.ornek[1:] == (0.25, False)
    assert np.array_equal(o.ornek.im, b.ornek.im) and P.ayni_is(b, b) and not P.ayni_is(b, b.kat(0, karisim="normal")) and not P.ayni_is(b, b._replace(sinirli=False))
    surum = lambda b: json.loads(zipfile.ZipFile(io.BytesIO(P.yaz(b))).read("piksel.json"))["surum"]
    assert surum(b) == 3 and surum(b.kat(0, karisim="normal")) == 2


def test_palete_uydurma():
    p = P.PALETLER["Sekiz gri"]
    x = np.linspace(0, 255, 64).astype(np.uint8)
    a = np.dstack([np.tile(x, (16, 1))] * 3 + [np.full((16, 64), 255, np.uint8)])
    a[:4, :, 3] = 0
    a[4:8, :, 3] = 90
    b = P.kare_ekle(belge(a), 0, 0)
    for t in ("yok", "desen", "dagit"):
        s = F.palete_uydur(b, p, t)
        assert set(P.resimden_palet(s.katmanlar[0].im)) <= set(p) and np.array_equal(s.katmanlar[0].im[..., 3], a[..., 3]) and s.palet == p, t
        assert s.katmanlar[0].im is s.katmanlar[0].imler[0], "aynı kareler ortak kalır"
        tam = dolu(8, 8, p[3])
        assert np.array_equal(F.renklere_indir(tam, p, t), tam), "palette olan renk değişmez"


def test_hazir_hareketler():
    a = np.zeros((24, 16, 4), np.uint8)
    a[14:22, 5:10] = P.renk(KIRMIZI)
    a[14, 5:10] = P.renk(YESIL)
    kilitli = dolu(16, 24, "#0000ff").copy()
    kilitli[:, 3:] = 0
    b = P.Belge(16, 24, (P.Kat(P.ZEMIN, dolu(16, 24, "#ffffff")), P.Kat("kilitli", P.dondur(kilitli), kilit=True), P.Kat("k", P.dondur(a))), ())
    b = P.kareye(P.kare_ekle(b, 0, 0), 0)
    s = H.hareket(b, "zipla", 8, 8, 80)
    L = P.tum(s, s.katmanlar[2])
    assert len(s.kareler) == 9 and s.kareler == (80,) * 8 + (100,) and s.kare == 0 and s.etiketler == (P.Etiket("Zıplama", 0, 7),)
    k = [P.kutusu(x[..., 3] > 0) for x in L]
    assert L[0] is b.katmanlar[2].im and L[8] is b.katmanlar[2].imler[1] and k[4] == (5, 6, 10, 14), "tepede biçim aynı, 8 piksel yukarıda"
    assert k[1][3] == k[7][3] == 22 and k[1][1] > 14 and k[1][2] - k[1][0] > 5 and all(x[0] + x[2] == 15 for x in k), "çömelirken ayak ve orta yerinde"
    renkler = {P.onalti(x) for im in L for x in im[im[..., 3] > 0]}
    assert renkler == {KIRMIZI, YESIL}
    assert all(x is b.katmanlar[i].im for i in (0, 1) for x in P.tum(s, s.katmanlar[i])), "zemin ve kilitli katman oynamaz"
    s = H.hareket(b, "salla", 3, 8, 120)
    L = P.tum(s, s.katmanlar[2])
    assert P.kutusu(L[2][14:15, :, 3] > 0)[::2] == (8, 13) and P.kutusu(L[6][14:15, :, 3] > 0)[::2] == (2, 7) and all(np.array_equal(x[21], a[21]) for x in L)
    s = H.hareket(b, "yanip", 1, 4, 250)
    assert [bool(x.any()) for x in P.tum(s, s.katmanlar[2])] == [True, False, True, False, True]
    # seçim varsa yalnız o parça oynar
    secim = np.zeros((24, 16), bool)
    secim[14:16] = True
    s = H.hareket(b._replace(secim=P.dondur(secim)), "yanip", 1, 2, 250)
    assert P.kutusu(P.tum(s, s.katmanlar[2])[1][..., 3] > 0) == (5, 16, 10, 22)
    hata_mi(lambda: H.hareket(b, "zipla", 8, 8, 80, 1))
    hata_mi(lambda: H.hareket(b._replace(katmanlar=b.katmanlar[:2]), "salla", 8, 8, 80))
    p = pencere(16, 24)
    p.adim(b)
    pen = H.HareketPenceresi(p, p.b, 2, p.s.zemin)
    assert len(pen.v) == 8 and pen.tamam.isEnabled() and pen.deger()["guc"] == 3
    pen.guc.setValue(20)
    assert "kesilir" in pen.bilgi.text()
    pen.tur.setCurrentIndex(2)
    assert len(pen.v) == 2 and not pen.guc.isEnabled() and pen.ms.value() == 250
    pen.saat.stop()
    n = p.sira
    p.hareket_ekle(**pen.deger())
    assert p.sira == n + 1 and len(p.b.kareler) == 3 and p.kare_secim == (0, 1) and p.aralik.count() == 2
    p.kayitli = p.b
    p.close()


def test_renk_cesitleri(d):
    r = P.PALETLER["Tayf 32"]
    a = np.zeros((4, 8, 4), np.uint8)
    for x, k in enumerate(("#86303a", "#c4483f", "#e57a4e", "#35a66f", "#16141c", "#cfcad3", "#c4483f")):
        a[:, x] = P.renk(k)
    b = P.kare_ekle(P.Belge(8, 4, (P.Kat("kilitli", P.dondur(a.copy()), kilit=True), P.Kat("k", P.dondur(a))), r), 0, 0)
    renkler, n = Z.renkleri_say(b)
    i = Z.aile(renkler, n)
    assert {P.onalti(x) for x in renkler[i]} == {"#86303a", "#c4483f", "#e57a4e"}, "yeşil, siyah ve gri ayrı"
    L0 = A.lab(A.rgbler(["#86303a", "#c4483f"]))[:, 0]
    for k, (_, ton) in Z.CESITLER.items():
        s = Z.cesitle(b, renkler[i], n[i], k)
        im = s.katmanlar[1].im
        assert np.array_equal(im[:, 3:6], a[:, 3:6]) and np.array_equal(im[..., 3], a[..., 3]) and s.katmanlar[0].im is b.katmanlar[0].im
        assert s.katmanlar[1].imler[0] is im, "kareler ortak kalır"
        assert np.abs(A.lab(im[0, :2, :3])[:, 0] - L0).max() < 3, "koyuluk aynı"
        assert P.onalti(im[0, 1]) in s.palet and "#c4483f" not in s.palet
        h, c = Z._ton(im[0, 1:2, :3])[2][0], Z._ton(im[0, 1:2, :3])[1][0]
        assert c < 2 if ton is None else abs((h - ton + 180) % 360 - 180) < 25, k
    # aile 0 derecenin iki yanındaysa da tektir
    r2 = A.rgbler(["#c04070", "#c04050", "#3050c0"])
    assert len(Z.aile(r2, np.array([5, 5, 1]))) == 2 and not len(Z.aile(A.rgbler(["#808080"]), np.array([1])))
    p = pencere(8, 4)
    p.adim(b._replace(kareler=b.kareler))
    pen = Z.CesitPenceresi(p, p.b, p.s.zemin)
    assert pen.secilen() == ["kirmizi", "yesil", "mavi"] and pen.tamam.isEnabled() and not pen.dugmeler["mor"].icon().isNull()
    pen.nereye.setCurrentIndex(pen.nereye.findData("cizim"))
    assert not pen.tamam.isEnabled()
    yesil = next(q for q, x in enumerate(pen.renkler.r) if P.onalti(x) == "#35a66f")
    QTest.mouseClick(pen.renkler, Qt.LeftButton, pos=QPoint(yesil * 26 + 13, 13))
    assert P.onalti(pen.cesit("mor").katmanlar[1].im[0, 3]) != "#35a66f"
    belgeler = {k: pen.cesit(k) for k in pen.secilen()}
    for tur in (".png", ".gif", ".tpx"):
        p.cesit_aktar(d / f"kahraman{tur}", belgeler, tur)
        assert all((d / f"kahraman-{k}{tur}").exists() for k in belgeler)
    assert np.array_equal(P.oku(d / "kahraman-mavi.tpx").katmanlar[1].im, belgeler["mavi"].katmanlar[1].im)
    p.cesit_aktar(d / "yan.png", belgeler, "yan")
    assert Image.open(d / "yan.png").size == (26, 4)
    p.kayitli = p.b
    p.close()


def test_film(d):
    b = belge(dolu(8, 6, KIRMIZI), P.bos(8, 6))
    beklenen, f = [], V.Film()
    for i in range(7):
        b = b.kat(1, im=P.boya(b.katmanlar[1].im, np.eye(6, 8, i, bool), P.renk(YESIL)), opaklik=1 if i < 5 else 0.5)
        f.ekle(b)
        f.ekle(b._replace(palet=("#000000",)))  # görünmeyen değişiklik adım değildir
        beklenen.append(P.birlestir(b))
    assert len(f.L) == 7 and all(np.array_equal(x, y) for x, y in zip(f.resimler(), beklenen))
    assert len(V.Film(f.veri()[:-3]).L) == 6 and len(list(V.Film(f.veri()).resimler())) == 7
    bozuk = V.Film(f.veri())
    bozuk.L[3] = bozuk.L[3][:V.BAS.size] + b"x" * 9
    assert len(list(bozuk.resimler())) == 3
    buyuk = P.tuval_boyu(b, 12, 6, 2, 0)
    f.ekle(buyuk)
    v = V.video(f, 5)
    assert (v.en, v.boy) == (12, 6) and len(v.kareler) == 8 and sum(v.kareler) == 5000 - v.kareler[0] + V.SON_BEKLE and not P.tum(v, v.katmanlar[0])[0][:, :2].any()
    eski, V.ADIM_COK = V.ADIM_COK, 8
    f.ekle(b)
    V.ADIM_COK = eski
    assert len(f.L) == 4 and np.array_equal(list(f.resimler())[-1], beklenen[-1])  # 9 adımdan 5; aradaki çıkınca son ikisi aynı kaldı
    # pencerede: kaydedip açınca adımlar sürer, geri alınan girmez
    p = pencere()
    s = p.s
    for i in range(4):
        surukle(s, (3 * i, 3))
    p.git(-1)
    assert len(p._film_isi()().L) == 4
    p.proje = str(d / "film.tpx")
    assert p.kaydet()
    p.proje_yukle(d / "film.tpx")
    surukle(s, (10, 10))
    f = p._film_isi()()
    assert len(f.L) == 5 and np.array_equal(f.son, P.birlestir(p.b))
    pen = V.VideoPenceresi(p, f, s.zemin, True)
    assert pen.kat.currentText() == "512 x 512" and len(pen.v.kareler) == 5
    pen.saat.stop()
    p.video_aktar(d / "video.gif", pen.v, 2)
    with Image.open(d / "video.gif") as im:
        assert im.n_frames == 5 and im.size == (32, 32)
    # geçmişten düşen adım filmde kalır
    eski, C.GECMIS_BELLEK = C.GECMIS_BELLEK, 5000
    for i in range(8):
        surukle(s, (2 * i, 12))
    C.GECMIS_BELLEK = eski
    assert len(p.gecmis) < 6 and len(p._film_isi()().L) == 13
    p.film_sakla = False
    assert p.kaydet() and V.film_oku(p.proje)[1] is False and "film.bin" not in zipfile.ZipFile(p.proje).namelist()
    p.close()


def test_sikisik_satir_ve_birlestirme():
    for tip in (0, 1):
        a, b = Y.yazi_maskesi("AB\nCD", tip), Y.yazi_maskesi("AB\nCD", tip, satir=-3)
        assert len(b) == len(a) - 4, "satır arası eksi olunca yazı kesilmez"
    b = P.kare_ekle(belge(dolu(2, 2, KIRMIZI), dolu(2, 2, YESIL)), 0, 0)
    b = P.katman_birlestir(P.kare_bagla(P.kare_bagla(b, 0, 0, 1), 1, 0, 1), 1)
    k = b.katmanlar[0]
    assert k.bag and k.im is k.imler[0] and P.onalti(k.im[0, 0]) == YESIL


def test_karo_seti(d):
    cim, su = dolu(4, 4, YESIL), dolu(4, 4, "#0000ff")
    a = np.zeros((8, 14, 4), np.uint8)
    for i, k in enumerate((cim, su, cim, None, cim, None)):
        R.koy(a, 4, 4, i % 3, i // 3, k)
    b = R.topla(belge(a), 0, 4, 4)
    assert b.karo == (4, 4) and [P.onalti(k[0, 0]) for k in b.karolar] == [YESIL, "#0000ff"]
    b = P.kare_ekle(b, 0, 0).kat(0, karo=True)
    # iki çim hücresine çizilen farklar birleşir, bütün çimlere yayılır; boş hücre yayılmaz
    y = b.katmanlar[0].im.copy()
    y[0, 0] = y[1, 9] = y[4, 0] = P.renk(KIRMIZI)
    c = R.yay(b, 0, y)
    for im in P.tum(c, c.katmanlar[0]):
        H = R.hucreler(im, 4, 4)
        assert all(P.onalti(H[q][0, 0]) == P.onalti(H[q][1, 1]) == KIRMIZI and P.onalti(H[q][2, 2]) == YESIL for q in ((0, 0), (0, 2), (1, 1)))
        assert np.array_equal(H[0, 1], su)
    assert c.katmanlar[0].im[4, 0, 3] and not c.katmanlar[0].im[4:, 1:4].any() and not c.katmanlar[0].im[4:, 8:].any()
    assert P.onalti(c.karolar[0][0, 0]) == KIRMIZI and len(c.karolar) == 2 and np.array_equal(b.katmanlar[0].im, a)
    bagli = R.yay(P.kare_bagla(b, 0, 0, 1), 0, y).katmanlar[0]
    assert bagli.im is bagli.imler[0], "bağlı kare boş hücreye çizileni de alır"
    assert R.yay(b.kat(0, karo=False), 0, y).katmanlar[0].im is not None and P.onalti(R.yay(b.kat(0, karo=False), 0, y).katmanlar[0].im[4, 4]) == YESIL
    # harita: 0 boş, 1'den başlar; yarım hücre saydamla tamamlanır
    a[0:4, 12:] = P.renk(KIRMIZI)
    resim, v = R.harita(b._replace(katmanlar=(P.Kat("yer", P.dondur(a)),), kareler=(100,), kare=0), "dunya-karolar.png")
    assert (v["width"], v["height"]) == (4, 2) and v["layers"][0]["data"] == [1, 2, 1, 3, 0, 1, 0, 0] and v["tilesets"][0]["tilecount"] == 3
    t = v["tilesets"][0]
    assert resim.shape == (t["imageheight"], t["imagewidth"], 4) == (4, 12, 4) and np.array_equal(resim[:, 4:8], su) and not resim[:, 10:].any()
    (d / "karo.tpx").write_bytes(P.yaz(b))
    o = P.oku(d / "karo.tpx")
    assert o.karo == (4, 4) and all(np.array_equal(x, y) for x, y in zip(o.karolar, b.karolar)) and len(o.karolar) == 2 and o.katmanlar[0].karo
    hata_mi(lambda: R.harita(belge(P.bos(8, 8))._replace(karo=(4, 4)), "x.png"))


def test_beyaz_zemin():
    """Yeni çizim beyaz açılır; zemin ayrı katmandır, silgi ona dokunmaz."""
    p = pencere()
    p.yeni(16, 16, beyaz=True)
    p.s.renkler[:] = [KIRMIZI, YESIL]
    s = p.s
    assert [k.ad for k in p.b.katmanlar] == ["Zemin", "Katman 1"] and s.i == 1 and (P.birlestir(p.b) == 255).all()
    surukle(s, (1, 1), (4, 1))
    p._arac("silgi")
    surukle(s, (1, 1), (4, 1))
    assert (P.birlestir(p.b) == 255).all() and not p.im.any()
    p._arac("kalem")
    surukle(s, (2, 2), (5, 2))
    p.kare_ekle(False)
    assert (P.birlestir(p.b) == 255).all(), "boş kare de beyaz"
    b = P.tuval_boyu(p.b, 20, 18, 2, 1)
    assert (b.katmanlar[0].im == 255).all() and all((im == 255).all() for im in P.tum(b, b.katmanlar[0])), "zemin büyüyen tuvali doldurur"
    assert K._zar(p.b, 0, (255, 0, 0)).pixelColor(9, 9).alpha() == 0 and K._zar(p.b, 0, (255, 0, 0)).pixelColor(3, 2).alpha() == 255
    gizli = p.b.kat(0, gorunur=False)
    assert not P.birlestir(gizli).any(), "zemin gizlenince saydam"
    d = C.BoyPenceresi(p, "Yeni çizim", 32, 32, "yeni")
    assert d.zemin.currentText() == "Beyaz"


def test_cizme():
    p = pencere()
    s = p.s
    assert not p.kaydedilmemis() and not p.e_geri.isEnabled() and s.piksel(s.yeri(3, 4)) == (3, 4)
    surukle(s, (1, 1), (4, 1))
    assert dolular(p, KIRMIZI) == {(x, 1) for x in range(1, 5)} and p.sira == 1 and p.kaydedilmemis()
    ekran_dogru(p)
    surukle(s, (4, 5), tus=Qt.ShiftModifier)  # son noktadan düz çizgi
    assert {(4, y) for y in range(1, 6)} <= dolular(p, KIRMIZI)
    surukle(s, (9, 9), dugme=Qt.RightButton)
    assert dolular(p, YESIL) == {(9, 9)}
    p._arac("silgi")
    surukle(s, (9, 9), dugme=Qt.RightButton)
    assert not dolular(p, YESIL)
    p.git(-1)
    assert dolular(p, YESIL) == {(9, 9)}
    p.git(1)
    ekran_dogru(p)
    # yarıda bırakılan çizgi geri alma adımı bırakmaz
    p._arac("kalem")
    n = p.sira
    fare(s, QEvent.MouseButtonPress, (0, 15))
    fare(s, QEvent.MouseMove, (8, 15))
    assert s.a[15, 4, 3] == 255
    QTest.keyClick(s, Qt.Key_Escape)
    fare(s, QEvent.MouseButtonRelease, (8, 15))
    assert p.sira == n and not s.a[15].any()
    # şekil sürüklenirken önceki hâlinin izi kalmaz
    p.yeni(16, 16)
    s.renkler[:] = [KIRMIZI, YESIL]
    p._arac("dikdortgen")
    p._ayar(dolu=True)
    surukle(s, (0, 0), (12, 12), (2, 2))
    assert dolular(p, KIRMIZI) == {(x, y) for x in range(3) for y in range(3)}
    ekran_dogru(p)
    p._arac("doldur")
    surukle(s, (10, 10), dugme=Qt.RightButton)
    assert len(dolular(p, YESIL)) == 256 - 9
    n = p.sira
    surukle(s, (10, 10), dugme=Qt.RightButton)
    assert p.sira == n, "aynı renkle doldurmak adım eklemez"
    p._arac("damlalik")
    surukle(s, (0, 0), dugme=Qt.RightButton)
    assert s.renkler == [KIRMIZI, KIRMIZI]
    p._arac("kalem")
    surukle(s, (10, 10), tus=Qt.AltModifier)
    assert s.renkler[0] == YESIL and p.sira == n, "Alt ile renk alınır, çizilmez"
    # gizli katmana çizilmez
    p.adim(p.b.kat(0, gorunur=False))
    n = p.sira
    surukle(s, (5, 5))
    assert p.sira == n and p.statusBar().currentMessage()
    p.kayitli = p.b
    p.close()


def test_parca_yenileme():
    """Çizerken ve gezinirken yalnız değişen yer yenilenir; ekranda kalan görüntü baştan çizilmişle aynıdır."""
    p = pencere(128, 128)
    p.kat_ekle()
    QApplication.processEvents()
    s = p.s
    s.underMouse = lambda: True  # testte gerçek fare yok, fırça izi yine de çizilsin
    oran = s.devicePixelRatioF()
    ekran = QImage(s.size() * oran, QImage.Format_RGB32)
    ekran.setDevicePixelRatio(oran)
    kirli = [QRegion(s.rect())]
    s.update = lambda *r: kirli.append(QRegion(r[0]) if r else QRegion(s.rect()))
    alanlar = []

    def bak(ad):
        bolge = QRegion()
        for r in kirli:
            bolge |= r
        kirli.clear()
        bolge &= s.rect()
        if not bolge.isEmpty():
            s.render(ekran, bolge.boundingRect().topLeft(), bolge)
        alanlar.append(sum(r.width() * r.height() for r in bolge.rects()) / (s.width() * s.height()))
        tam = QImage(ekran.size(), QImage.Format_RGB32)
        tam.setDevicePixelRatio(oran)
        s.render(tam)
        a, b = (np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), im.width(), 4)[..., :3].astype(int) for im in (ekran, tam))
        fark = np.abs(a - b).max(2)
        assert fark.max() <= 3, (ad, fark.max(), np.argwhere(fark > 3)[:4])

    bak("ilk")
    for boy, ayna, n in ((1, False, s.n), (5, True, s.n), (3, False, 9), (4, True, 2)):
        s.ayar.update(boy=boy, ayna_x=ayna)
        s.n = n
        s.update()
        for arac in ("kalem", "silgi", "cizgi", "dikdortgen", "elips", "sprey", "golge", "secim"):
            p._arac(arac)
            bak(arac)
            for q in ((40, 40), (50, 44), (70, 60)):
                fare(s, QEvent.MouseMove, q, Qt.NoButton)
                bak((arac, "gezinme", q))
            fare(s, QEvent.MouseButtonPress, (40, 40))
            bak((arac, "basma"))
            for q in ((60, 50), (90, 70), (45, 48)):
                fare(s, QEvent.MouseMove, q)
                bak((arac, q))
            fare(s, QEvent.MouseButtonRelease, (45, 48))
            bak((arac, "bırakma"))
        s._sec(None)
    assert sorted(alanlar)[len(alanlar) // 3] < 0.2, sorted(alanlar)[::20]
    del s.update, s.underMouse

    def olc(f):
        L = []
        for i in range(5):
            f(i)
            t = time.perf_counter()
            QApplication.processEvents()
            L.append((time.perf_counter() - t) * 1000)
        return sorted(L)[2]

    p._arac("kalem")
    p.showNormal()
    p.resize(1900, 1000)
    p.yeni(512, 512)
    QApplication.processEvents()
    s.n, s.kay = 4, (0, 0)  # ızgara görünsün
    s.update()
    QApplication.processEvents()
    tam = olc(lambda i: s.update())
    gezinme = olc(lambda i: fare(s, QEvent.MouseMove, (100 + 9 * i, 90), Qt.NoButton))
    fare(s, QEvent.MouseButtonPress, (100, 100))
    kalem = olc(lambda i: fare(s, QEvent.MouseMove, (110 + 9 * i, 110)))
    fare(s, QEvent.MouseButtonRelease, (140, 110))
    print(f"   piksel tuvali (ms): baştan {tam:.1f}, gezinirken {gezinme:.1f}, çizerken {kalem:.1f}")
    p.kayitli = p.b
    p.close()


def test_kalem_halkasi():
    """Ctrl + sağ tık halkayı açar; düz sağ tık ikinci renkle çizmeye devam eder."""
    p = pencere()
    s = p.s
    p.palet_yaz(P.PALETLER["Tayf 32"])

    def ac():
        fare(s, QEvent.MouseButtonPress, (8, 8), Qt.RightButton, Qt.ControlModifier)
        h = [h for h in s.findChildren(halka.Halka) if not h.kapaniyor]
        assert len(h) == 1 and h[0].basili and s.is_ is None
        QTest.qWait(350)
        return h[0], {d.ad: no for no, d, *_ in h[0]._dilimler()}
    h, no = ac()
    assert len(no) == len(C.HALKA_ARACLARI) + 32 + 1 + 4 and p.sira == 1, "çizime dokunmadı"
    for ad, k in no.items():  # sıkışık iki sırada da imlecin altındaki dilim doğru
        assert h.bul(h.yeri(k)) == k, ad
    h.sec(no["#c4483f"])
    h.sec(no["4 piksel"])
    assert s.renkler == ["#c4483f", YESIL] and s.ayar["boy"] == 4 and not h.kapaniyor and h.dilim(no["#c4483f"]).secili
    h.sec("orta")
    assert s.renkler == [YESIL, "#c4483f"] and not h.kapaniyor
    h.sec(no["Doldur"])
    QTest.qWait(200)
    assert s.arac == "doldur" and p.e_arac["doldur"].isChecked()
    for palet, sayi in (("Dört yeşil", 4), (tuple(f"#{i:06x}" for i in range(100)), C.HALKA_RENK[1])):
        p.palet_yaz(P.PALETLER.get(palet, palet) if isinstance(palet, str) else palet)
        h, no = ac()
        assert len(no) == len(C.HALKA_ARACLARI) + sayi + 5
        h.kapat(True)
    p._arac("kalem")
    p._boy(1)
    surukle(s, (2, 2), (5, 2), dugme=Qt.RightButton)
    assert len(dolular(p, "#c4483f")) == 4 and not [h for h in s.findChildren(halka.Halka) if not h.kapaniyor]


def test_ayna_ve_secenekler():
    p = pencere()
    s = p.s
    p.kutular["ayna_x"].click()
    assert s.ayna(0) == 15 and s.ayna(1) is None and s.tutamac(1) is None
    surukle(s, (1, 1))
    assert dolular(p, KIRMIZI) == {(1, 1), (14, 1)}

    def tut(tur, q, dugme=Qt.LeftButton):
        s.event(QMouseEvent(tur, q, s.mapToGlobal(q.toPoint()), Qt.NoButton if tur == QEvent.MouseMove else dugme, dugme, Qt.NoModifier))
    n = p.sira
    tut(QEvent.MouseButtonPress, s.tutamac(0))
    tut(QEvent.MouseMove, QPointF(s.yeri(5, 0).x(), 3))
    tut(QEvent.MouseButtonRelease, QPointF(s.yeri(5, 0).x(), 3))
    assert s.ayna(0) == 10 and p.sira == n and s.is_ is None, "eksen 5. pikselin ortasında, çizim değişmez"
    surukle(s, (3, 3))
    assert {(3, 3), (7, 3)} <= dolular(p, KIRMIZI) and (12, 3) not in dolular(p, KIRMIZI)
    p._arac("doldur")
    s.renkler[0] = YESIL
    surukle(s, (3, 3))
    assert dolular(p, YESIL) == {(3, 3), (7, 3)}, "doldurma da eksene uyar"
    for _ in range(4):  # tuval pencereden taşınca da tutulur
        s.yakinlas(1)
    assert s.rect().contains(s.tutamac(0).toPoint())
    tut(QEvent.MouseButtonDblClick, s.tutamac(0))
    assert s.ayna(0) == 15
    s.sigdir()
    # şerit: araç değişince yalnız kendi ayarları görünür, sağ panel oynamaz
    yer = p.liste.geometry()
    for k, var, yok in (("kalem", p.boy, p.tolerans), ("doldur", p.tolerans, p.boy), ("elips", p.kutular["dolu"], p.kutular["kusursuz"]), ("el", p.a_ad, p.boy)):
        p._arac(k)
        QTest.qWait(20)
        assert var.isVisible() and not yok.isVisible() and p.liste.geometry() == yer, k
        assert next(x[3] for x in C.ARACLAR if x and x[0] == k) in p.ipucu.text()
    p.resize(1000, 700)
    for k in ("kalem", "elips", "doldur"):
        p._arac(k)
        QTest.qWait(20)
        assert p.karo_d.isVisible(), "dar pencerede de şeridin tamamı sığar"
    p._arac("kalem")
    p.boylar[3].click()
    assert s.ayar["boy"] == p.boy.value() == p.boy_cubuk.value() == 3 and p.boylar[3].isChecked() and not p.boylar[1].isChecked()
    p._boy_degistir(4)
    assert s.ayar["boy"] == 7 and not any(b.isChecked() for b in p.boylar.values())
    p.uclar[1].click()
    assert s.ayar["yuvarlak"] and not p.uclar[0].isChecked()
    # renk: kaydırıcı rengi, renk kaydırıcıyı değiştirir; gride ton kaybolmaz
    p.renk_yaz("#ff0000")
    assert [k.deger() for k in p.hsv] == [0, 100, 100]
    p.hsv[0]._yeni(120)
    assert s.renkler[0] == "#00ff00" and p.ton.renkler[3] == "#00ff00"
    p.hsv[1]._yeni(0)
    p.hsv[1]._yeni(100)
    assert s.renkler[0] == "#00ff00"
    t = p.ton.renkler
    p.renk_yaz(t[1])
    assert p.ton.renkler == t, "tondan seçince şerit yerinde kalır"
    p.palet_yaz(P.PALETLER["Orman"])
    assert p.palet_sec.text().strip() == "Orman"
    p._arac("secim")
    surukle(s, (2, 2), (5, 3))
    assert "X: 5, Y: 3" in p.ipucu.text() and "Seçim: 4 × 2" in p.ipucu.text()
    p.kayitli = p.b
    p.close()


def test_secim_ve_tasima():
    p = pencere()
    s = p.s
    surukle(s, (2, 2), (4, 2))
    p._arac("secim")
    surukle(s, (2, 2), (4, 4))
    assert p.b.secim.sum() == 9 and p.kaydedilmemis()
    p.kayitli = p.b
    surukle(s, (6, 6), (7, 7), tus=Qt.ShiftModifier)
    assert p.b.secim.sum() == 13
    surukle(s, (6, 6), (7, 7), dugme=Qt.RightButton)
    assert p.b.secim.sum() == 9 and not p.kaydedilmemis(), "seçim işi değiştirmez"
    surukle(s, (3, 3), (3, 3 - 4))  # içinden sürüklemek taşır
    assert not dolular(p, KIRMIZI) and p.b.secim.sum() == 3
    QTest.keyClick(s, Qt.Key_Down)
    QTest.keyClick(s, Qt.Key_Down)
    n = p.sira
    QTest.keyClick(s, Qt.Key_Down)
    assert dolular(p, KIRMIZI) == {(2, 1), (3, 1), (4, 1)} and p.sira == n, "dışarı çıkan geri gelir, ok tuşları tek adım"
    p.git(-1)
    p.git(-1)
    assert dolular(p, KIRMIZI) == {(2, 2), (3, 2), (4, 2)}
    b = p.b
    s.yuzdur(P.kaldir(p.im, b.secim), b._replace(secim=np.zeros_like(b.secim)))
    assert p.b.secim is None, "tuvalin dışına taşınan seçim çizmeyi engellemez"
    p.git(-1)
    ekran_dogru(p)
    # kopyala, yapıştır, sürükle
    p.kopyala()
    p.yapistir()
    assert len(p.b.katmanlar) == 2 and p.s.i == 1 and dolular(p, KIRMIZI) == {(2, 2), (3, 2), (4, 2)} and s.arac == "tasi"
    surukle(s, (0, 0), (0, 5))
    assert dolular(p, KIRMIZI) == {(2, 7), (3, 7), (4, 7)}
    p.secileni_cevir(False)
    assert dolular(p, KIRMIZI) == {(2, 9), (3, 9), (4, 9)}, dolular(p, KIRMIZI)
    p.secileni_sil()
    assert not p.im.any()
    QTest.keyClick(s, Qt.Key_Escape)
    assert p.b.secim is None
    p.tersini_sec()
    assert p.b.secim.all()
    p._arac("kalem")
    p.s._sec(P.dikdortgen((0, 0), (1, 15), 16, 16))
    surukle(s, (0, 12), (9, 12))
    assert dolular(p, KIRMIZI) == {(0, 12), (1, 12)}, "seçimin dışına çizilmez"
    p._arac("degnek")
    s._sec(None)
    surukle(s, (0, 12))
    assert p.b.secim.sum() == 2
    p._arac("kement")
    s._sec(None)
    surukle(s, (3, 3), (8, 3), (8, 8), (3, 8))
    assert p.b.secim.sum() == 36
    p.kirp()
    assert (p.b.en, p.b.boy) == (6, 6)
    p.git(-1)
    assert p.b.en == 16
    # dışarıdan gelen, tuvalden büyük resim
    im = QImage(40, 20, QImage.Format_RGB32)
    im.fill(Qt.blue)
    QApplication.clipboard().setImage(im)
    p.yapistir()
    assert p.im[8, 8].tolist() == [0, 0, 255, 255] and p.im[..., 3].all()
    p.kayitli = p.b
    p.close()


def test_yeni_araclar():
    p = pencere(32, 32)
    s = p.s
    # ray: aileden son kullanılan durur
    p._arac("egri")
    assert p.arac_cubugu.widgetForAction(p.e_arac["egri"]) and not p.arac_cubugu.widgetForAction(p.e_arac["cizgi"]) and len(p.aile_d.menu().actions()) == 2
    n = p.sira
    surukle(s, (2, 20), (28, 20))
    assert p.sira == n, "bükülene kadar bitmez"
    fare(s, QEvent.MouseMove, (15, 10), Qt.LeftButton, Qt.NoModifier)
    surukle(s, (15, 10))
    assert p.sira == n + 1 and {(2, 20), (28, 20), (15, 10)} <= dolular(p, KIRMIZI) and (15, 20) not in dolular(p, KIRMIZI)
    ekran_dogru(p)
    p.git(-1)
    # çokgen
    p._arac("cokgen")
    p.kutular["dolu"].setChecked(True)
    for q in ((4, 4), (20, 4), (20, 20)):
        surukle(s, q)
    assert p.sira == n and s.is_
    QTest.keyClick(s, Qt.Key_Return)
    assert not s.is_ and {(4, 4), (20, 4), (20, 20), (18, 8)} <= dolular(p, KIRMIZI) and (5, 15) not in dolular(p, KIRMIZI)
    for q in ((4, 4), (9, 9)):
        surukle(s, q)
    QTest.keyClick(s, Qt.Key_Escape)
    assert not s.is_
    ekran_dogru(p)
    p.git(-1)
    p.kutular["dolu"].setChecked(False)
    # sprey: basılı durdukça serper
    p._arac("sprey")
    fare(s, QEvent.MouseButtonPress, (16, 16), Qt.LeftButton, Qt.NoModifier)
    ilk = P.kutusu(s.is_["im"][..., 3] > 0) and int((s.is_["im"][..., 3] > 0).sum())
    QTest.qWait(200)
    fare(s, QEvent.MouseButtonRelease, (16, 16), Qt.LeftButton, Qt.NoModifier)
    assert len(dolular(p, KIRMIZI)) > ilk and not s.sprey_saat.isActive() and all(np.hypot(x - 16, y - 16) < 9 for x, y in dolular(p, KIRMIZI))
    ekran_dogru(p)
    p.git(-1)
    # geçiş seçimin içinde kalır
    s._sec(P.dikdortgen((0, 0), (31, 7), 32, 32))
    p._arac("gecis")
    surukle(s, (0, 2), (20, 2), (31, 2))
    assert p.im[:8, :, 3].all() and not p.im[8:].any() and P.onalti(p.im[0, 0]) == KIRMIZI and P.onalti(p.im[0, 31]) == YESIL
    ekran_dogru(p)
    s._sec(None)
    # gölge: palette bir basamak iner
    p.yeni(8, 8, "Sekiz gri")
    s.renkler[0] = p.b.palet[4]
    p.secileni_doldur()
    p._arac("golge")
    surukle(s, (1, 1), (4, 1), (1, 1))
    assert P.onalti(p.im[1, 2]) == p.b.palet[3] and P.onalti(p.im[2, 2]) == p.b.palet[4]
    surukle(s, (1, 1), dugme=Qt.RightButton)
    assert P.onalti(p.im[1, 1]) == p.b.palet[4]
    # resimli fırça: aynada ters basar, boyut seçince normale döner
    p.yeni(16, 16)
    s.renkler[:] = [KIRMIZI, YESIL]
    p._arac("kalem")
    surukle(s, (0, 0))
    s.renkler[0] = "#0000ff"
    surukle(s, (1, 0))
    p.firca_al()
    assert s.firca.shape == (1, 2, 4)
    p.kutular["ayna_x"].setChecked(True)
    surukle(s, (5, 5))
    assert [P.onalti(p.im[5, x]) for x in (4, 5, 10, 11)] == [KIRMIZI, "#0000ff", "#0000ff", KIRMIZI]
    ekran_dogru(p)
    p._arac("silgi")
    surukle(s, (5, 5))
    assert not p.im[5].any()
    p.boylar[1].click()
    assert s.firca is None
    p.kutular["ayna_x"].setChecked(False)
    # serbest dönüştürme: sağ alttan iki kat, sonra Enter; geri alınınca eskisi
    p.yeni(16, 16)
    p.secileni_doldur()
    p.secileni_sil()
    p._arac("dikdortgen")
    p.kutular["dolu"].setChecked(True)
    surukle(s, (2, 2), (5, 5))
    n = p.sira
    s.donustur()
    bas, son = s._donus_yeri(s.is_, 1, 1), s.yeri(9, 9) + (s.yeri(1, 1) - s.yeri(0, 0)) / 2
    for tur, q in ((QEvent.MouseButtonPress, bas), (QEvent.MouseMove, son), (QEvent.MouseButtonRelease, son)):
        QApplication.sendEvent(s, QMouseEvent(tur, q, Qt.LeftButton, Qt.LeftButton if tur != QEvent.MouseButtonRelease else Qt.NoButton, Qt.NoModifier))
    assert (s.is_["w"], s.is_["h"]) == (8, 8) and p.sira == n
    QTest.keyClick(s, Qt.Key_Return)
    assert P.kutusu(p.im[..., 3] > 0) == (2, 2, 10, 10) and p.sira == n + 1
    ekran_dogru(p)
    p.secileni_dondur(1)
    s.donustur()
    s.vazgec()
    p.git(-1)
    assert P.kutusu(p.im[..., 3] > 0) == (2, 2, 10, 10)
    p.kayitli = p.b
    p.close()


def test_grup_ve_palet_penceresi(d):
    p = pencere()
    s = p.s
    p.kat_ekle()
    p.kat_ekle()
    satirlar = lambda: [p.liste.item(i).text() for i in range(p.liste.count())]
    p.liste.setCurrentRow(1)
    p.grupla()
    assert satirlar() == ["Katman 3", "Grup 1", "Katman 2", "Katman 1"] and s.i == 1 and p.liste.currentRow() == 2
    p.liste.setCurrentRow(3)
    p.kat_tasi(1)
    assert [k.grup for k in p.b.katmanlar] == [1, 1, 0] and s.i == 0 and p.liste.currentRow() == 3
    p.liste.itemClicked.emit(p.liste.item(1))
    QTest.qWait(20)
    assert satirlar() == ["Katman 3", "Grup 1", "Katman 1"], "kapalı grupta yalnız seçili katman görünür"
    p.liste.item(1).setCheckState(Qt.Unchecked)
    p.liste.itemClicked.emit(p.liste.item(1))
    QTest.qWait(20)
    assert not p.b.gruplar[0].gorunur and p.kapali == {1} and not s._boyanir()
    n = p.sira
    surukle(s, (3, 3))
    assert p.sira == n
    p.git(-1)
    p.liste.itemClicked.emit(p.liste.item(1))
    QTest.qWait(20)
    p.liste.item(1).setText("Gövde")
    QTest.qWait(20)
    assert p.b.gruplar[0] == P.Grup(1, "Gövde") and len(satirlar()) == 4
    p.grup_isi(lambda b, no: P.grup_tasi(b, no, 1))
    assert [k.ad[-1] for k in p.b.katmanlar] == ["3", "1", "2"] and s.i == 1
    p.karisim.setCurrentIndex(p.karisim.findData("carpma"))
    p.karisim.activated.emit(0)
    assert p.b.katmanlar[1].karisim == "carpma"
    # bağlı kareler: birine çizince öbürü de değişir
    p.kare_ekle()
    p._kare_tikla(0, True)
    p.kare_bagla()
    surukle(s, (2, 2))
    assert all(tuple(im[2, 2]) == P.renk(KIRMIZI) for im in P.tum(p.b, p.b.katmanlar[1])) and p.serit.bagli == (0, 1)
    ekran_dogru(p)
    p.kare_bagla(False)
    assert not p.serit.bagli
    # örnek resim yalnız ekranda
    Image.fromarray(dolu(300, 200, YESIL)).save(d / "ornek.png")
    once = P.birlestir(p.b)
    p.ornek_ac(d / "ornek.png")
    renk = s.grab().toImage().pixelColor((s.yeri(10, 8) * s.devicePixelRatioF()).toPoint())
    assert renk.green() > renk.red() + 60 and np.array_equal(P.birlestir(p.b), once) and p.e_ornek[0].isChecked()
    p.e_ornek[0].trigger()
    assert not p.b.ornek.gorunur
    # sınırlı palet
    p.palet_yaz(P.PALETLER["Sekiz gri"])
    p.palet_sinirla(True)
    p.renk_yaz("#717070")
    assert s.renkler[0] == "#6d6d6d" and s.renkler[1] in p.b.palet and p.e_sinirli.isChecked()
    pen = F.PaletPenceresi(p, p.b, s.zemin)
    assert P.resimden_palet(pen.resim.a)[0] in p.b.palet
    eski, C.QColorDialog.getColor = C.QColorDialog.getColor, lambda *a: C.QColor("#123456")
    surukle(s, (9, 9))
    p.palet_degistir(p.b.palet.index("#6d6d6d"))
    C.QColorDialog.getColor = eski
    assert "#123456" in p.b.palet and P.onalti(p.im[9, 9]) == "#123456" and s.renkler[0] == "#123456"
    p.kayitli = p.b
    p.close()


def test_suren_is_kaybolmaz(d):
    """Çokgen ya da dönüştürme sürerken başka iş yapılınca önce o iş yerine oturur."""
    p = pencere()
    s = p.s

    def basla():
        p._arac("cokgen")
        for q in ((2, 2), (12, 2), (12, 12)):
            QTest.mouseClick(s, Qt.LeftButton, pos=s.yeri(*q).toPoint())
        assert s.is_
    def menu(ad):
        return lambda: next(e for e in p.foto_araclari if e.text() == ad).trigger()
    for is_ in (menu("Yeni katman"), p.kare_ekle, lambda: p.kare_git(0), lambda: p.liste.setCurrentRow(1), lambda: p.palet_yaz(P.PALETLER["Orman"]),
                menu("Katmanı çoğalt")):
        p.yeni()
        p.kat_ekle()
        basla()
        i, n = s.i, p.sira
        is_()
        QTest.qWait(20)
        assert not s.is_ and p.sira > n - 1 and any(P.tum(p.b, p.b.katmanlar[i])[j][2, 7, 3] for j in range(len(p.b.kareler)))
    # aynı renkle üstünden geçmek adım eklemez
    p.yeni()
    p._arac("kalem")
    surukle(s, (4, 4))
    n = p.sira
    surukle(s, (4, 4))
    assert p.sira == n
    p.kare_ekle()
    p.fps.setValue(60)
    assert p.fps.value() == 60 and p.b.kareler == (17, 17)
    p.kayitli = p.b
    p.close()


def test_karo_penceresi(d):
    p = pencere(16, 16)
    s = p.s
    assert not p.arac_cubugu.widgetForAction(p.e_arac["karo"])
    p._arac("dikdortgen")
    p.kutular["dolu"].setChecked(True)
    surukle(s, (0, 0), (3, 3))
    p.karo_seti()
    q = p.karo_pen
    q.en.setValue(4)
    q.boy.setValue(4)
    q.dugmeler["topla"].click()
    assert len(p.b.karolar) == 1 and p.arac_cubugu.widgetForAction(p.e_arac["karo"]) and not q.en.isEnabled()
    q.karolar.secildi.emit(0)
    assert s.arac == "karo" and s.karo_no == 0
    surukle(s, (5, 5), (14, 5))
    assert P.kutusu(p.im[4:8, :, 3] > 0) == (4, 0, 16, 4), "arada hücre atlanmaz"
    ekran_dogru(p)
    surukle(s, (9, 6), dugme=Qt.RightButton)
    assert not p.im[4:8, 8:12].any() and p.im[4:8, 4:8, 3].all()
    s.karo_no = None
    surukle(s, (13, 6), tus=Qt.AltModifier)
    assert s.karo_no == 0
    q.katman.click()
    p._arac("kalem")
    s.renkler[0] = "#0000ff"
    surukle(s, (1, 1))
    assert P.onalti(p.im[5, 5]) == P.onalti(p.im[5, 13]) == P.onalti(p.b.karolar[0][1, 1]) == "#0000ff" and not p.im[9, 9].any()
    ekran_dogru(p)
    p.harita_aktar(d / "dunya.tmj")
    v = json.loads((d / "dunya.tmj").read_text(encoding="utf-8"))
    assert v["layers"][0]["data"][:8] == [1, 0, 0, 0, 0, 1, 0, 1] and Image.open(d / v["tilesets"][0]["image"]).size == (4, 4)
    q.dugmeler["bosalt"].click()
    assert not p.b.karolar and s.karo_no is None and not p.arac_cubugu.widgetForAction(p.e_arac["karo"])
    p.karo_ac(d / "dunya-karolar.png")
    assert len(p.b.karolar) == 1
    s.grab()
    p.kayitli = p.b
    p.close()


def test_kilit(d):
    """Kilitli katmana hiçbir iş dokunmaz; kilit dosyada ve listede durur."""
    p = pencere()
    s = p.s
    surukle(s, (1, 1), (4, 1))
    p.kat_kilitle()
    im, sira = p.im, p.sira
    assert p.b.katmanlar[s.i].kilit and p.e_kilit.text() == "Katmanın kilidini aç"
    surukle(s, (6, 6), (9, 9))
    s.renkler[0], eski = "#123456", s.renkler[0]
    for f in (p.secileni_sil, p.secileni_doldur, lambda: p.secileni_cevir(True), lambda: p.secileni_dondur(1), p.dis_cizgi, lambda: s.it(1, 0), s.donustur, p.kat_sil, lambda: p.kopyala(True)):
        f()
        assert s.is_ is None and p.im is im and p.sira == sira, f
    b = P.renk_degistir(p.b, eski, "#00ff00")
    assert b.katmanlar[s.i].im is im
    p.kat_ekle()
    surukle(s, (2, 2))
    p.kat_birlestir()
    assert len(p.b.katmanlar) == 2 and s.a[2, 2, 3] == 255
    (d / "k.tpx").write_bytes(P.yaz(p.b))
    assert [k.kilit for k in P.oku(d / "k.tpx").katmanlar] == [True, False]
    p.liste.setCurrentRow(1)
    p.kat_kilitle()
    p.secileni_sil()
    assert not p.im.any()
    p.kayitli = p.b
    p.close()


def test_katman_palet_dosya(d):
    p = pencere()
    s = p.s
    surukle(s, (1, 1))
    p.kat_ekle()
    assert [k.ad for k in p.b.katmanlar] == ["Katman 1", "Katman 2"] and p.liste.currentRow() == 0 and p.liste.item(0).text() == "Katman 2"
    s.renkler[0] = YESIL
    surukle(s, (1, 1))
    assert s.a[1, 1].tolist() == list(P.renk(YESIL))
    p.kat_tasi(-1)
    assert s.i == 0 and s.a[1, 1].tolist() == list(P.renk(KIRMIZI))
    p.liste.item(0).setCheckState(Qt.Unchecked)
    QTest.qWait(20)
    assert not p.b.katmanlar[1].gorunur and s.a[1, 1].tolist() == list(P.renk(YESIL))
    p.liste.item(0).setText("Üst")
    QTest.qWait(20)
    assert p.b.katmanlar[1].ad == "Üst"
    p.liste.setCurrentRow(0)
    assert s.i == 1
    p.liste.item(0).setCheckState(Qt.Checked)
    QTest.qWait(20)
    n = p.sira
    for v in (80, 60, 50):
        p.opaklik._yeni(v)
    assert p.sira == n + 1 and p.b.katmanlar[1].opaklik == 0.5
    gorunen = s.a.copy()
    p.kat_birlestir()
    assert len(p.b.katmanlar) == 1 and np.array_equal(p.im, gorunen)
    p.kat_sil()
    assert len(p.b.katmanlar) == 1
    p.git(-1)
    # palet
    p.palet_yaz(P.PALETLER["Dört yeşil"])
    s.renkler[0] = "#123456"
    p._renk_yenile()
    p.palet_ekle_d.click()
    assert p.b.palet[-1] == "#123456" and not p.palet_ekle_d.isEnabled()
    k = p.palet._kutu(0).center()
    QTest.mouseClick(p.palet, Qt.RightButton, pos=QPoint(int(k.x()), int(k.y())))
    assert s.renkler[1] == p.b.palet[0]
    # kaydet, aktar, aç
    sorulan = [str(d / "is"), str(d / "resim")]
    QFileDialog.getSaveFileName = lambda *a, **k: (sorulan.pop(0), "")
    assert p.kaydet() and p.ad == "is.tpx" and not p.kaydedilmemis() and P.oku(d / "is.tpx").palet == p.b.palet
    p.aktar(d / "resim.png", 4)
    assert Image.open(d / "resim.png").size == (64, 64)
    p.aktar(d / "resim.png", 1, True)
    assert Image.open(d / "resim-2.png").size == (16, 16)
    p.proje_yukle(str(d / "resim-1.png"))
    assert p.b.en == 16 and p.proje is None and p.ad == "resim-1.png"
    ilk = (d / "resim-1.png").read_bytes()
    surukle(s, (3, 3))
    assert p.kaydet() and p.proje.endswith("resim.tpx") and (d / "resim-1.png").read_bytes() == ilk, "açılan resmin üstüne yazılmaz"
    p.proje_yukle(str(d / "is.tpx"))
    assert len(p.b.katmanlar) == 2 and p.proje and p.ozet()["durum"] == "Kaydedildi"
    uyari, eski = [], QMessageBox.warning
    QMessageBox.warning = lambda *a: uyari.append(a[2])
    p.proje_yukle(str(d / "bozuk.tpx"))
    QMessageBox.warning = eski
    assert uyari and p.ad == "is.tpx", "bozuk dosya açık işi kapatmaz"
    # yakınlaştırınca imlecin altındaki piksel yerinde kalır
    q = s.yeri(3, 12)
    for yon in (120, 120, -120):
        QApplication.sendEvent(s, QWheelEvent(q, s.mapToGlobal(QPointF(q).toPoint()), QPoint(), QPoint(0, yon), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
        assert s.piksel(q) == (3, 12)
    s.sigdir()
    for tur in ("yeni", "tuval", "olcek"):
        b = C.BoyPenceresi(p, "x", 16, 8, tur)
        b.en.setValue(32)
        assert b.deger() == {"yeni": (32, 8, 0, 0), "tuval": (32, 8, 8, 0), "olcek": (32, 16, 0, 0)}[tur]
    # çökme kurtarma
    p.kayitli = p.b
    p.close()
    C.PikselPenceresi.kurtarma = d / "piksel.tpx"
    try:
        p = pencere()
        surukle(p.s, (1, 1))
        p.kurtarma_yaz()
        p.kurtar_isci.kapat()
        r = C.PikselPenceresi()
        r.kurtar()
        assert dolular(r, KIRMIZI) == {(1, 1)} and r.kaydedilmemis()
        r.kayitli = r.b
        r.close()
        r.kurtar_isci.kapat()
        assert not (d / "piksel.tpx").exists()
        p.kurtar_isci = None
        p.kayitli = p.b
        p.close()
    finally:
        C.PikselPenceresi.kurtarma = None


def test_animasyon(d):
    p = pencere()
    s = p.s
    sol = lambda j: [int(im[0, 0, 0]) for im in P.tum(p.b, p.b.katmanlar[0])][j]
    surukle(s, (0, 0))
    ilk = p.sira
    tus = lambda k, m=Qt.NoModifier: QTest.keyClick(s, k, m)
    p.kare_ekle()
    assert len(p.b.kareler) == 2 and p.b.kare == 1 and p.sira == ilk + 1 and sol(1) == 255
    surukle(s, (3, 3), (5, 3))
    assert not P.tum(p.b, p.b.katmanlar[0])[0][3, 3, 3], "yalnız açık kareye çizilir"
    tus(Qt.Key_Left)
    assert p.b.kare == 0 and p.sira == ilk + 2 and not dolular(p, KIRMIZI) & {(3, 3)}
    tus(Qt.Key_Left)
    assert p.b.kare == 1 and (3, 3) in dolular(p, KIRMIZI), "baştan sona döner"
    tus(Qt.Key_Left)
    p.git(-1)
    assert p.b.kare == 1 and (3, 3) not in dolular(p, KIRMIZI)
    p.git(1)
    p.kare_git(1)
    # katman işleri bütün karelerde
    p.kat_ekle()
    surukle(s, (8, 8))
    p.kat_birlestir()
    assert len(p.b.katmanlar) == 1 and (8, 8) in dolular(p, KIRMIZI) and not P.tum(p.b, p.b.katmanlar[0])[0][8, 8, 3]
    p.yeni_d.menu().actions()[0].trigger()
    assert p.b.kare == 2 and not p.im.any()
    p.kare_ekle(False)
    # kaydetme: gezinmek değişiklik sayılmaz, süre değiştirmek sayılır
    p.kayitli = p.b
    p.kare_git(0)
    assert not p.kaydedilmemis()
    p.fps.setValue(20)
    assert p.kaydedilmemis() and set(p.b.kareler) == {50}
    p.git(-1)
    assert p.b.kareler == (100,) * 4 and p.fps.value() == 10 and not p.kaydedilmemis()
    # şerit: tıkla, Shift ile uzat, sürükle
    S = p.serit
    yer = lambda i: S.yeri(i).center().toPoint()
    QTest.mouseClick(S, Qt.LeftButton, Qt.NoModifier, yer(0))
    QTest.mouseClick(S, Qt.LeftButton, Qt.ShiftModifier, yer(1))
    assert p.kare_secim == (0, 1) and p.b.kare == 0
    onceki = [id(im) for im in P.tum(p.b, p.b.katmanlar[0])]
    QTest.mousePress(S, Qt.LeftButton, Qt.NoModifier, yer(1))
    for x in (yer(2), QPoint(int(S.yeri(3).right()) - 2, 40)):
        S.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(x), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(S, Qt.LeftButton, Qt.NoModifier, yer(3))
    assert [id(im) for im in P.tum(p.b, p.b.katmanlar[0])] == onceki[2:] + onceki[:2] and p.kare_secim == (2, 3) and p.b.kare == 2
    p.kare_ters()
    assert [id(im) for im in P.tum(p.b, p.b.katmanlar[0])] == onceki[2:] + onceki[1::-1] and p.kare_secim == (2, 3)
    p.git(-1)
    p.git(-1)
    p._etiket_sor = lambda e: e._replace(ad="yürü")
    p.kare_git(1)
    p._kare_tikla(2, True)
    p.etiket_ekle()
    assert p.b.etiketler == (P.Etiket("yürü", 1, 2),) and p.aralik.count() == 2 and not p.aralik.isHidden()
    QTest.mouseClick(S, Qt.LeftButton, Qt.NoModifier, QPoint(int(S.yeri(1).x()) + 10, 6))
    assert p.aralik.currentData().ad == "yürü" and p.kare_secim == (1, 2)
    # oynatma: yalnız etiketin kareleri; tıklayınca durur ve o kare açık kalır
    p.kare_menu.actions()
    n = p.sira
    p._kare_isi(lambda b: P.kare_sure(b, 0, 3, 20))
    tus(Qt.Key_Return)
    gorulen = []
    for _ in range(12):
        gorulen.append(p.calan)
        QTest.qWait(15)
    assert set(gorulen) == {1, 2} and s.oynayan is not None
    once = p.b.katmanlar
    surukle(s, (6, 6))
    assert p.calan is None and s.oynayan is None and p.b.kare in (1, 2) and all(P.tum(p.b, p.b.katmanlar[0])[i] is P.tum(p.b._replace(kare=1), once[0])[i] for i in (0, 3))
    assert p.sira == n + 1, "oynatmak ve durdurmak geçmişe yazılmaz"
    p.aralik.setCurrentIndex(0)
    p.oynat()
    p.kare_ekle()
    assert p.calan is None and len(p.b.kareler) == 5
    p.oynat()
    p.git(-1)
    assert p.calan is None and len(p.b.kareler) == 4
    # soğan zarı: önceki kare kırmızı, sonraki mavi görünür; kaydedilen resme karışmaz
    p.yeni(16, 16)
    s.renkler[0] = "#808080"
    for x in (2, 7, 12):
        surukle(s, (x, 4))
        if x < 12:
            p.kare_ekle(False)
    p.kare_git(1)
    renk = lambda x: s.grab().toImage().pixelColor((s.yeri(x, 4) * s.devicePixelRatioF()).toPoint())
    assert abs(renk(2).red() - renk(2).blue()) < 5
    p.sogan_d.setChecked(True)
    assert renk(2).red() > renk(2).blue() + 30 and renk(12).blue() > renk(12).red() + 30 and renk(7).name() == "#808080"
    assert p.e_sogan.isChecked() and not P.birlestir(p.b)[4, 2].any()
    # dosyalar
    p.gif_aktar(d / "oynar.gif", 4)
    L, sureler = P.kareleri_oku(d / "oynar.gif")
    assert len(L) == 3 and L[0].shape == (64, 64, 4) and sureler == [100] * 3
    p.kareleri_aktar(d / "kare.png")
    assert [P.kutusu(P.resim_oku(d / f"kare-00{i}.png")[..., 3] > 0)[0] for i in (1, 2, 3)] == [2, 7, 12]
    p.kayitli = p.b
    p.proje_yukle(d / "oynar.gif")
    assert len(p.b.kareler) == 3 and p.b.en == 64 and not p.kaydedilmemis()
    pen = C.AktarPenceresi(p, p.b._replace(etiketler=(P.Etiket("a", 0, 1),)), 8)
    assert pen.secilen() == "gif" and pen.bolum.count() == 2 and not pen.ayri.isEnabled()
    pen.tur.setCurrentIndex(pen.tur.findData("png"))
    assert pen.secilen() == "png" and pen.ayri.isEnabled()
    # kırpma öbür karelerdeki çizimi kesmez
    p.kirp()
    assert p.b.en == 44 and p.b.boy == 4
    p.kare_sil()
    p.kare_git(0)
    p._kare_tikla(1, True)
    p.kare_sil()
    assert len(p.b.kareler) == 2, "bütün kareler silinmez"
    p.belge_birak()
    assert not p.kare_kap.isEnabled() and not s.oynayan
    p.close()


def test_uygulamada(d):
    """Ana menüden açılır, işi öbür modüllere gider, kapanışta sorulur."""
    w = uygulama.Pencere()
    w.menu_goster()
    w.menu.kartlar[6].click()
    p = w.piksel
    assert p.isVisible() and p.b.en == 32 and p.bildirim.goster.text() == "Eğitimi başlat"
    p.bildirim.goster.click()
    for i in range(8):
        p.acik_egitim.git(i)
    p.acik_egitim.kapat()
    p.s.renkler[:] = [KIRMIZI, YESIL]
    p.secileni_doldur()
    ust = p.buyuk()
    assert (ust.width(), ust.height()) == (1024, 1024) and ust.pixelColor(500, 500).name() == KIRMIZI
    p.gonder("tuval")
    assert w.studyo.isVisible() and w.studyo.s.w == 1024
    w.bolume_git(6)
    p.gonder_menu.aboutToShow.emit()
    assert p.e_gonderler["katman"].isEnabled()
    for hedef, ad in (("katman", "studyo"), ("cizim", "cizim"), ("sayfa", "sayfa"), ("pdf", "pdf")):
        w.bolume_git(6)
        p.gonder(hedef)
        assert getattr(w, ad).isVisible(), hedef
    assert len(w.studyo.s.katmanlar) == 2 and len(w.pdf.sayfalar) == 1
    # öbür modülden gelen resmin kaç piksele ineceği sorulur; vazgeçince çizim aynı kalır
    L, n = [], p.sira
    eski, F.FotoPenceresi.exec_ = F.FotoPenceresi.exec_, lambda s: L.append((s.im.shape, s.nereye.count())) or 0
    w.bolume_git(1)
    w.studyo.e_gonderler["piksel"].trigger()
    F.FotoPenceresi.exec_ = eski
    assert L == [((64, 64, 4), 2)] and p.isVisible() and p.sira == n
    w.menu_goster()
    assert w.menu.kartlar[6].is_["durum"] == "Kaydedilmedi"
    p.klasor = str(d)
    p.kayitli = p.b
    (d / "yeni.tpx").write_bytes(P.yaz(p.b))
    w.dosya_ac(d / "yeni.tpx")
    assert p.isVisible() and p.ad == "yeni.tpx"
    for x in (w.studyo, w.cizim, w.sayfa):
        x.kayitli = x.sira
    w.pdf.kayitli = w.pdf.sira
    w.close()
    assert w.kapandi


# ---------- ekran görüntüleri ----------

def ornek(p):
    """Elle yazılmış küçük bir karakter: baykuş."""
    satirlar = ["....................", "...kk........kk.....", "...kak......kak.....", "...kaakkkkkkaak.....", "..kaaaaaaaaaaaak....", "..kabbbaaaabbbak....",
                ".kabwwwbaabwwwbak...", ".kabwkwbyybwkwbak...", ".kabwwwbyybwwwbak...", ".kaabbbayyabbbaak...", ".kaaaaaaaaaaaaaak...", ".kacaacccccaacaak...",
                ".kccacdcdcdcaccak...", ".kcccdcdcdcdcccak...", ".kcccccdcdcccccck...", "..kccaccdccaccck....", "..kkaaaccccaaakk....", "...kkkkkkkkkkkk.....",
                ".....yy....yy.......", "..nnnnnnnnnnnnnnnn.."]
    renkler = {"k": "#2b2836", "a": "#8a5534", "b": "#f8dca6", "w": "#f6f2ea", "y": "#e8a33d", "c": "#bb8347", "d": "#5a3626", "n": "#35694a"}
    a = np.zeros((20, 20, 4), np.uint8)
    for y, s in enumerate(satirlar):
        for x, h in enumerate(s):
            if h in renkler:
                a[y, x] = P.renk(renkler[h])
    zemin = np.zeros((20, 20, 4), np.uint8)
    y, x = np.mgrid[0:20, 0:20]
    zemin[:] = P.renk("#28305e")
    zemin[np.hypot(x - 15, y - 4) < 3.6] = P.renk("#f8dca6")
    for q in ((1, 1), (8, 0), (18, 10), (0, 13), (11, 2)):
        zemin[q[1], q[0]] = P.renk("#f6f2ea")
    zemin, L = P.dondur(zemin), []
    for i, kay in enumerate((0, 0, 0, -1, 0, -1)):  # göz kırpar, sonra zıplar
        k = a.copy()
        if i == 1:
            k[6:9, 5:8] = k[6:9, 11:14] = P.renk(renkler["b"])
            k[7, 5:8] = k[7, 11:14] = P.renk(renkler["k"])
        if kay:
            k[:19] = np.roll(k[:19], kay, 0)
        L.append(P.dondur(k))
    b = P.Belge(20, 20, (P.Kat("Gece", zemin, imler=(None, *[zemin] * 5)), P.Kat("Baykuş", L[0], imler=(None, *L[1:]))), P.PALETLER["Tayf 32"],
                kareler=(600, 120, 300, 90, 120, 90), etiketler=(P.Etiket("göz kırp", 0, 2), P.Etiket("zıpla", 3, 5)))
    p._baslat(b, "baykuş.tpx")
    p.s.renkler[:] = ["#e8a33d", "#2b2836"]
    p._renk_yenile()


def ekranlar(d):
    w = uygulama.Pencere()
    w.menu_goster()
    w.menu.resize(1366, 760)
    QTest.qWait(400)
    w.menu.grab().save(str(d / "piksel-menu.png"))
    w.bolume_git(6)
    p = w.piksel
    p.setWindowState(Qt.WindowNoState)
    p.resize(1366, 820)
    ornek(p)
    QTest.qWait(500)
    p.grab().save(str(d / "piksel-cizim.png"))
    p.gif_aktar(d / "baykus.gif", 10)
    p.statusBar().clearMessage()
    p.sogan_d.setChecked(True)
    p.kare_git(4)
    p.liste.item(1).setCheckState(Qt.Unchecked)
    QTest.qWait(300)
    p.grab().save(str(d / "piksel-sogan.png"))
    p._arac("secim")
    surukle(p.s, (4, 5), (9, 9))
    p._karo((True, True))
    QTest.qWait(200)
    p.grab().save(str(d / "piksel-karo.png"))
    p._karo((False, False))
    p._arac("elips")
    p.kutular["ayna_x"].setChecked(True)
    QTest.qWait(200)
    p.grab().save(str(d / "piksel-secim.png"))
    p.kayitli = p.b
    p.egitim()
    p.acik_egitim.git(1)
    QTest.qWait(500)
    p.grab().save(str(d / "piksel-egitim.png"))
    p.acik_egitim.kapat()
    w.close()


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
            f(gecici) if f.__code__.co_argcount else f()
            print("tamam", ad)
    if cikti:
        ekranlar(cikti)
