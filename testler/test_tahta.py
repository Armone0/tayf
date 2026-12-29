# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Beyaz tahta bölümünün kontrolleri. Çalıştır: python testler/test_tahta.py [ekran görüntüsü klasörü]"""
import faulthandler
import json
import math
import os
import random
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PyQt5.QtCore import QByteArray, QEvent, QModelIndex, QPointF, QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QMouseEvent, QPainter, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import halka
import tahta as T
import tahtaciz as C
import tahtakatman
import tahtasekil
import tahtasunum
import tahtatani
import uygulama
from katman import birlestir

cikti = None


def O(no, tur="kutu", x=0, y=0, w=100, h=60, **d):
    return T.Oge(no, tur, float(x), float(y), float(w), float(h), **d)


def ok(no, a, b, **d):
    return T.noktali(T.Oge(no, "ok", uc_son="ok", **d), [a, b])


def yakin(a, b, pay=0.01):
    return all(abs(x - y) <= pay for x, y in zip(a, b))


def hata_mi(f):
    try:
        f()
    except ValueError as e:
        return str(e)
    raise AssertionError("hata vermeliydi")


# ---------- hesap ----------

def test_dokunma():
    b = T.Belge((O(1, w=400, h=300), O(2, x=100, y=100), O(3, "elips", 500, 0, dolgu="#ffffff"), O(4, "cizgi")._replace(noktalar=((0, 0), (0, 200)), x=700)))
    bul = lambda x, y: (o := T.bul(b, (x, y), 5)) and o.id
    assert bul(0, 150) == 1 and bul(300, 250) == 1 and bul(150, 130) == 2, "iç içe boş şekillerde küçük olan seçilir"
    assert bul(550, 30) == 3 and bul(502, 3) is None, "elipsin köşesi boştur"
    assert bul(703, 100) == 4 and bul(720, 100) is None
    d = O(5, w=200, h=20, aci=90)
    assert T.degdi(d, (100, -80), 2) and not T.degdi(d, (10, 10), 2) and yakin(T.kutusu(d), (90, -90, 110, 110))
    assert [o.id for o in T.alandakiler(b, -10, -10, 410, 310)] == [1, 2]


def test_bagli_ok():
    b = T.Belge((O(1), O(2, "elips", 300, 0), ok(3, (50, 30), (350, 30), bas=T.Bag(1), son=T.Bag(2))))
    b = T.oturt(b)
    a, u = T.mutlak(b.ogeler[2])
    assert yakin(a, (100, 30)) and yakin(u, (298, 30)), ("uçsuz taraf çizgiye birleşir, okun ucu dışına değer", a, u)
    b = T.tasi(b, {2}, 0, 400)  # ok peşinden gelir
    a, u = T.mutlak(b.ogeler[2])
    assert 60 <= a[1] < 80 and 380 < u[1] < 402 and 50 < a[0] < 100, (a, u)
    # ikisi birlikte taşınınca ok da taşınır, tek başına taşınınca kopar
    c = T.tasi(b, {1, 2, 3}, 10, 10)
    assert c.ogeler[2].bas and yakin(T.mutlak(c.ogeler[2])[0], (a[0] + 10, a[1] + 10))
    c = T.tasi(b, {3}, 10, 10).ogeler[2]
    assert not c.bas and not c.son and yakin(T.mutlak(c)[1], (u[0] + 10, u[1] + 10))
    c = T.sil(b, {1})
    assert [o.id for o in c.ogeler] == [2, 3] and c.ogeler[1].bas is None and c.ogeler[1].son.id == 2
    # dönmüş şeklin kenarı da doğru bulunur
    c = T.degistir(b, [b.ogeler[1]._replace(tur="kutu", x=300.0, y=0.0, aci=90.0)])
    assert yakin(T.mutlak(c.ogeler[2])[1], (318, 30))
    # kopyanın bağları kopyalara gider
    c, idler = T.ekle(b, b.ogeler, 5, 5)
    assert idler == {4, 5, 6} and c.ogeler[5].bas.id == 4 and c.ogeler[5].son.id == 5
    c, _ = T.ekle(b, b.ogeler[2:])
    assert c.ogeler[3].bas is None
    assert T.bag_bul(b, (52, 33), 5) == T.Bag(1) and T.bag_bul(b, (52, 33), 5, {1}) is None
    kenar = T.bag_bul(b, (-3, 30), 5)
    assert kenar == T.Bag(1, 0, 0.5, True)


def test_boyutlar():
    o = O(1)
    assert T.boyla(o, 1, 1, (200, 90))[2:6] == (0, 0, 200, 90)
    assert T.boyla(o, -1, 0, (150, 999))[2:6] == (100, 0, 50, 60), "öbür yana geçince ters döner"
    assert T.boyla(o, 1, 1, (200, 0), True)[2:6][2:] == (200, 120)
    d = O(1, aci=30.0)
    y = T.boyla(d, 1, 1, T.dondur((160, 100), T.orta(d), 30))
    assert yakin(T.dondur((y.x, y.y), T.orta(y), 30), T.dondur((0, 0), T.orta(d), 30)) and yakin((y.w, y.h), (160, 100)), "karşı köşe yerinde kalır"
    k = T.noktali(O(1, "kalem"), [(0, 0), (10, 20), (30, 5)])
    assert yakin(T.boyla(k, 1, 1, (60, 40)).noktalar[1], (20, 40)) and yakin(T.boyla(k, 1, 0, (-30, 0)).noktalar[0], (30, 0))
    assert T.olcekle(O(1, x=10, y=10, boy=20.0), 2, (0, 0))[2:6] == (20, 20, 200, 120)
    b = T.Belge(tuple(O(i) for i in range(1, 5)))
    sira = lambda s, y: [o.id for o in T.sirala(b, s, y).ogeler]
    assert sira({1}, 2) == [2, 3, 4, 1] and sira({4, 2}, -2) == [2, 4, 1, 3] and sira({1, 2}, 1) == [3, 1, 2, 4] and sira({3, 4}, 1) == [1, 2, 3, 4]
    assert sira({3, 4}, -1) == [1, 3, 4, 2]
    g = T.grupla(b, {1, 3})
    assert T.grubuyla(g, {1}) == {1, 3} and T.grubuyla(T.grupla(g, {1, 3}, True), {1}) == {1}


def test_hizalama():
    A, B = (0, 0, 100, 50), (300, 200, 400, 250)
    assert T.yasla((4, 300, 104, 350), [A, B], 6) == (-4, 0, [((0, 0), (0, 350)), ((50, 0), (50, 350)), ((100, 0), (100, 350))])
    assert T.yasla((20, 300, 90, 350), [A, B], 6)[:2] == (-5, 0), "ortası ortaya"
    assert T.yasla((500, 900, 510, 950), [A, B], 6) == (0, 0, [])
    assert T.yasla((97, 7, 97, 7), [A], 6, x=(0,), y=())[:2] == (3, 0), "yalnız çekilen kenar"
    C = (160, 0, 260, 50)  # A ile arası 60
    dx, dy, L = T.yasla((323, 5, 400, 40), [A, C], 6)
    assert dx == -3 and L[:2] == [((100, 25), (160, 25)), ((260, 25), (320, 25))], (dx, L)
    assert T.yasla((189, 5, 249, 40), [A, (340, 0, 440, 50)], 6)[0] == 1, "iki komşunun tam arası"
    assert T.izgarada((29, -31)) == (20, -40)


def test_duzen():
    """Hizalama, dağıtma, çevirme ve birlikte döndürme."""
    b = T.oturt(T.Belge((O(1, x=0, y=0), O(2, x=150, y=40, w=50), O(3, x=400, y=90), ok(4, (0, 0), (1, 1), bas=T.Bag(1, 0.8, 0.5), son=T.Bag(3)), O(5, x=900, grup=2), O(6, x=1000, y=300, grup=2))))
    h = lambda b, i: [T.kutusu(o)[i] for o in b.ogeler if not o.bas]
    c = T.hizala(b, {1, 2, 3, 4}, 0, 0)
    assert h(c, 0) == [0, 0, 0, 900, 1000] and c.ogeler[3].bas and c.ogeler[3].son, "ok bağını korur"
    assert h(T.hizala(b, {1, 2, 3}, 0, 1), 2)[:3] == [500] * 3 and h(T.hizala(b, {1, 2, 3}, 1, 0.5), 1)[:3] == [45] * 3
    c = T.hizala(b, {1, 5, 6}, 1, 1)
    assert h(c, 1)[0] == 300 and h(c, 1)[3:] == [0, 300], "grup tek parça gibi hizalanır"
    c = T.dagit(b, {1, 2, 3}, 0)
    assert h(c, 0)[:3] == [0, 225, 400] and T.dagit(b, {1, 2}, 0) is b and T.hizala(b, {1, 4}, 0, 0) is b
    c = T.cevir(b, {1, 2, 3, 4}, 0)
    assert h(c, 0)[:3] == [400, 300, 0] and yakin(c.ogeler[3].bas[1:], (0.2, 0.5)) and T.mutlak(c.ogeler[3])[0][0] <= 400
    assert all(yakin(x[2:6], y[2:6]) for x, y in zip(T.cevir(c, {1, 2, 3, 4}, 0).ogeler, b.ogeler))
    d = T.cevir(T.Belge((O(1, aci=30.0), ok(2, (0, 0), (50, 20)))), {1, 2}, 1).ogeler
    assert d[0].aci == 330 and d[1].noktalar == ((0, 20), (50, 0))
    o = T.cevrele(O(1, x=100, y=0, w=100, h=50), (0, 0), 90)
    assert o.aci == 90 and yakin(T.orta(o), (-25, 150))
    k = O(1)._replace(kilitli=True, dolgu="#ffffff")
    b = T.Belge((k, O(2, "yazi", 10, 10, 30, 30, metin="a", sarma=30.0), O(3, metin="b", dikey="alt", x=300)))
    assert T.bul(b, (50, 50), 2) is None and T.bul(b, (50, 50), 2, True) is k and len(T.alandakiler(b, -9, -9, 999, 999)) == 2
    assert T.oku(T.yaz(b)) == b
    g = T.excalidraw_oku(C.excalidraw(b.ogeler, "#ffffff"))[0].ogeler
    assert g[0].kilitli and g[1].sarma and not g[2].sarma and g[2].dikey == "alt"


def test_cerceve():
    c = T._cerceve(O(1, "cerceve", 0, 0, 400, 300), "Giriş")
    b = T.oturt(T.Belge((c, O(2, x=50, y=50), O(3, x=380, y=50), O(4, x=600), ok(5, (0, 0), (1, 1), bas=T.Bag(2), son=T.Bag(4)), O(6, x=200, y=200)._replace(kilitli=True))))
    assert T.icindekiler(b, {1}) == {2, 6} and not T.icindekiler(b, {2}), "ortası dışarıda olan ve dışarıya bağlı ok gelmez"
    bul = lambda x, y: (o := T.bul(b, (x, y), 4)) and o.id
    assert bul(200, 120) is None and bul(200, 1) == 1 and bul(10, -10) == 1 and bul(300, -10) is None and bul(100, 80) == 2
    assert T.bag_bul(b, (200, 1), 4) is None
    assert T.cevir(b, set(), 0) == b
    d = T.hizala(b, {1, 2, 4}, 1, 1)
    assert [o.y for o in d.ogeler[:4]] == [0, 50, 50, 240], "çerçevenin içindeki ayrıca hizalanmaz"
    assert T.oku(T.yaz(b)) == b and b'"surum": 2' in T.yaz(b) and b'"surum": 1' in T.yaz(T.Belge((O(1),)))
    e = json.loads(C.excalidraw(b.ogeler, "#ffffff"))["elements"]
    assert e[0]["type"] == "frame" and e[0]["name"] == "Giriş" and [x["frameId"] for x in e] == [None, "o1", None, None, None, "o1"]
    g = T.excalidraw_oku(json.dumps({"type": "excalidraw", "elements": e}))[0].ogeler
    assert g[0] == c._replace(tohum=g[0].tohum, puruz=g[0].puruz, yuvarlak=g[0].yuvarlak), g[0]


def test_kirpma():
    r = O(1, "resim", 100, 100, 200, 100)
    k = T.kirp(r, -1, 0, (150, 0))
    assert k[2:6] == (150, 100, 150, 100) and yakin(k.kirp, (0.25, 0, 1, 1)) and yakin(T.butun(k), (100, 100, 200, 100))
    assert T.kirp(k, -1, 0, (-999, 0)) == r and T.kirp(r, 1, 1, (0, 0)).w == 8
    assert yakin(T.kirpik_kaydir(k, 30, 0).kirp, (0.1, 0, 0.85, 1)) and yakin(T.kirpik_kaydir(k, 999, 9).kirp, (0, 0, 0.75, 1))
    d = T.kirp(r._replace(aci=90.0), 0, 1, T.dondur((200, 150), (200, 150), 90))
    assert yakin(T.kirpmasiz(d)[2:6], r[2:6], 0.001) and yakin((d.w, d.h), (200, 50))
    assert yakin(T.cevir(T.Belge((k,)), {1}, 0).ogeler[0].kirp, (0, 0, 0.75, 1))
    assert T.oku(T.yaz(T.Belge((k,)))).ogeler[0] == k


def test_komsu():
    b, n = T.yanina(T.Belge((O(1, metin="a"),)), O(1), "sag", ok(9, (0, 0), (1, 1)))
    o, a = b.ogeler[1:]
    assert n == 2 and (o.x, o.y, o.metin) == (200, 0, "") and a.bas.id == 1 and a.son.id == 2 and T.mutlak(a)[0][0] == 100
    b, m = T.yanina(b, b.ogeler[0], "sag", ok(9, (0, 0), (1, 1)))
    assert b.ogeler[3].x == 200 and b.ogeler[3].y != 0, "dolu yere koymaz"
    assert T.komsu(b, b.ogeler[0], "sag") == 2 and T.komsu(b, b.ogeler[1], "sol") == 1 and T.komsu(b, b.ogeler[0], "sol") is None
    b = T.Belge((O(1, metin="ISPARTA", y=300), O(2, metin="ızgara"), O(3, metin="İzmir", x=300)))
    assert T.ara(b, "iz") == [2, 3] and T.ara(b, "ısp") == [1] and T.ara(b, " ") == []


def test_dik_ok():
    def duz(L):
        assert all(a[0] == b[0] or a[1] == b[1] for a, b in zip(L, L[1:])), L
        assert all((a[0] == b[0]) != (b[0] == c[0]) for a, b, c in zip(L, L[1:], L[2:])), ("gereksiz nokta", L)

    def yol(*S, u=(0.5, 0.5), v=(0.5, 0.5), **d):
        b = T.oturt(T.Belge((*S, ok(9, (0, 0), (1, 1), bas=T.Bag(1, *u), son=T.Bag(2, *v), dik=True, **d))))
        L = [tuple(round(x, 3) for x in p) for p in T.mutlak(b.ogeler[-1])]
        duz(L)
        for o in S:
            k = T.kutusu(o)
            for a, c in list(zip(L, L[1:]))[:-1 if o.aci else None]:  # dönmüş şeklin kutusu kendinden büyüktür, uç içine girer
                assert max(a[0], c[0]) <= k[0] + 2 or min(a[0], c[0]) >= k[2] - 2 or max(a[1], c[1]) <= k[1] + 2 or min(a[1], c[1]) >= k[3] - 2, ("şeklin içinden geçiyor", L, k)
        return L

    A = O(1, x=0, y=0, w=100, h=60)
    assert yol(A, O(2, x=300, y=0, w=100, h=60)) == [(100, 30), (298, 30)], "aynı hizada düz"
    assert yol(A, O(2, x=300, y=30, w=100, h=60)) == [(100, 30), (200, 30), (200, 60), (298, 60)]
    assert yol(A, O(2, x=300, y=30, w=100, h=60), dirsek=40)[1:3] == [(240, 30), (240, 60)]
    assert len(yol(A, O(2, x=300, y=300, w=100, h=60))) == 3, "çaprazda tek dönüş"
    assert yol(A, O(2, x=130, y=40, w=100, h=60))[1][0] == 115, "dar aralıkta tam ortadan"
    assert len(yol(A, O(2, x=0, y=200, w=100, h=60), u=(0.8, 0.5), v=(0.8, 0.5))) == 4, "kenara yakın bırakılan o kenardan çıkar"
    for i in range(24):  # çevresinde nereye konursa konsun şekillerin içinden geçmez
        x, y = 260 * math.cos(i * math.tau / 24), 260 * math.sin(i * math.tau / 24)
        for u in ((0.5, 0.5), (0.8, 0.5), (0.5, 0.2)):
            yol(A, O(2, tur="baklava", x=x, y=y, w=90, h=80, aci=i * 7), u=u, v=(0.2, 0.5))
    ust = T.oturt(T.Belge((A, O(2, x=50, y=30), ok(9, (0, 0), (1, 1), bas=T.Bag(1), son=T.Bag(2), dik=True))))
    duz(T.mutlak(ust.ogeler[2]))
    s = T.oturt(T.Belge((ok(1, (0, 0), (200, 80), dik=True),))).ogeler[0]
    assert T.mutlak(s) == [(0, 0), (100, 0), (100, 80), (200, 80)]
    assert T.mutlak(T.tasi(T.Belge((s,)), {1}, 10, 5).ogeler[0]) == [(10, 5), (110, 5), (110, 85), (210, 85)]
    for p in (0, 1):
        for y in (False, True):
            assert T.cizim(s._replace(puruz=p, yuvarlak=y))
    b = T.Belge((s._replace(dirsek=12.0),))
    assert T.oku(T.yaz(b)) == b
    t = time.perf_counter()
    for i in range(100):
        T.oturt(T.Belge((A, O(2, x=300 + i, y=200), ok(9, (0, 0), (1, 1), bas=T.Bag(1), son=T.Bag(2), dik=True))))
    print("dik ok:", round((time.perf_counter() - t) * 10, 2), "ms")


def test_dik_ok_engel():
    """Dik açılı ok aradaki öteki şekillerin de çevresinden dolaşır."""
    def yol(b, no=9):
        return [tuple(round(x, 3) for x in p) for p in T.mutlak(next(o for o in b.ogeler if o.id == no))]

    def temiz(b, haric=()):
        L = yol(b)
        assert all((a[0] == c[0]) != (a[1] == c[1]) for a, c in zip(L, L[1:])), L
        assert not T._kesen(L, [T.kutusu(o) for o in b.ogeler if o.id != 9 and o.id not in haric]), (L, b.ogeler)
        return L
    A, B, k = O(1), O(2, x=500), ok(9, (0, 0), (1, 1), bas=T.Bag(1), son=T.Bag(2), dik=True)
    b = T.oturt(T.Belge((A, B, O(3, x=250, y=-20), k)))
    assert len(temiz(b)) == 4, yol(b)
    # engel çekilince düzelir, üstüne gelince yeniden dolaşır; yazı oku itmez
    c = T.tasi(b, {3}, 0, 400)
    assert yol(c) == [(100, 30), (498, 30)]
    assert temiz(T.tasi(c, {3}, 0, -390)) and yol(T.sil(b, {3})) == yol(c)
    assert yol(T.ekle(c, [O(1, "yazi", 250, 0, metin="a")])[0]) == yol(c) and len(temiz(T.ekle(c, [O(1, "elips", 250, 0)])[0])) == 4
    # iki yanı da kapalı, dip dibe engeller
    temiz(T.oturt(T.Belge((A, B, O(3, x=108, y=-100, w=40, h=300), O(4, x=440, y=-200, w=52, h=260), k))))
    # her yanı kapalıysa ve engel şeklin üstündeyse yine de bir yol çıkar
    halka = [O(3, x=-60, y=-60, w=220, h=40), O(4, x=-60, y=80, w=220, h=40), O(5, x=-60, y=-60, w=40, h=180), O(6, x=120, y=-60, w=40, h=180)]
    assert yol(T.oturt(T.Belge((A, B, *halka, k)))) == yol(c)
    assert yol(T.oturt(T.Belge((O(3, x=-50, y=-50, w=800, h=300), A, B, k)))) == yol(c), "ikisini de içine alan kutu engel değildir"
    rnd = random.Random(5)
    for _ in range(60):
        L = []
        while len(L) < 9:
            o = O(len(L) + 1, x=rnd.randrange(0, 900, 30), y=rnd.randrange(0, 600, 30), w=rnd.randrange(60, 160), h=rnd.randrange(40, 120))
            if all(o.x > q.x + q.w + 5 or q.x > o.x + o.w + 5 or o.y > q.y + q.h + 5 or q.y > o.y + o.h + 5 for q in L):
                L.append(o)
        temiz(T.oturt(T.Belge((*L, k))), (1, 2))
    kalabalik = T.oturt(T.Belge((*(O(i + 1, x=i % 30 * 150, y=i // 30 * 100) for i in range(600)), *(ok(700 + i, (0, 0), (1, 1), bas=T.Bag(i * 7 + 1), son=T.Bag(i * 7 + 66), dik=True) for i in range(60)))))
    t = time.perf_counter()
    T.tasi(kalabalik, {300}, 10, 10)
    print("60 dik oklu tahtada taşıma:", round((time.perf_counter() - t) * 1000, 1), "ms")


def test_hazir_sekiller():
    stil = {"cizgi": T.ACIK, "dolgu": T.KOYU_DOLGULAR[2], "doku": "tarama", "kalinlik": 4.0, "stil": "duz", "puruz": 1, "opaklik": 1.0, "tip": "el"}
    adlar = [ad for _, S in tahtasekil.SEKILLER for ad, _ in S]
    assert len(adlar) == len(set(adlar)) > 20
    for _, S in tahtasekil.SEKILLER:
        for ad, L in S:
            H = tahtasekil.hazirla(L, stil, "#22252b")
            b, idler = T.ekle(T.Belge(), H)
            assert len(idler) == len(L) and T.oku(T.yaz(b)) == b, ad
            assert len({o.grup for o in b.ogeler}) == 1 and all(T.cizim(o) for o in b.ogeler), ad
            assert not C.resme(b.ogeler, None, 1).isNull(), ad
    d = {ad: L for _, S in tahtasekil.SEKILLER for ad, L in S}
    veri = tahtasekil.hazirla(d["Veri"], stil, "#ffffff")[0]
    assert T.kapali(veri) and veri.cizgi == T.KOYU and veri.dolgu == T.DOLGULAR[2]
    assert T.degdi(veri, (80, 40), 3) == 2 and not T.degdi(veri, (4, 6), 3), "eğik kenarın dışı"
    assert T.degdi(veri._replace(dolgu=""), (80, 40), 3) == 1
    b = T.oturt(T.Belge((veri, ok(2, (400, 40), (80, 40), son=T.Bag(1)))))
    assert T.bag_bul(b, (80, 40), 6) == T.Bag(1) and 150 < T.mutlak(b.ogeler[1])[-1][0] < 175, "ok kapalı şeklin kenarında durur"
    y = C.yazi_yeri(veri._replace(metin="Ad"))[1]
    assert abs(y.center().x() - veri.w / 2) < 1 and abs(y.center().y() - veri.h / 2) < 1
    yol = Path(tempfile.mkdtemp()) / "s.json"
    assert tahtasekil.kendi_oku(yol) == []
    yol.write_bytes(tahtasekil.kendi_yaz([("Benim", [O(1), O(2, x=9)]), ("İkinci", [veri])]))
    assert tahtasekil.kendi_oku(yol) == [("Benim", (O(1), O(2, x=9))), ("İkinci", (veri,))]
    yol.write_text(yol.read_text(encoding="utf-8").replace('"kutu"', '"yok"'), encoding="utf-8")
    assert [ad for ad, _ in tahtasekil.kendi_oku(yol)] == ["İkinci"], "bozuk şekil ötekileri götürmez"
    yol.write_text("{")
    assert tahtasekil.kendi_oku(yol) == []


def test_gorunum():
    for tur in T.SEKILLER:
        for d in ({}, {"puruz": 0}, {"puruz": 2, "yuvarlak": False, "stil": "kesik"}, {"dolgu": "#ff0000", "doku": "capraz"}, {"dolgu": "#ff0000", "doku": "duz"}):
            o = O(1, tur, w=200, h=120, **d)
            V = T.cizim(o)
            assert V == T.cizim(o._replace(x=90, y=-5, id=7)), "yeri değişince çizgisi değişmez"
            assert o.puruz == 0 or V != T.cizim(o._replace(tohum=2))
            for v in V:
                for k in v.yol:
                    assert all(math.isfinite(x) for x in k[1:]) and -8 < k[-2] < 208 and -8 < k[-1] < 128, (tur, d, k)
    kucuk = T.cizim(O(1, w=1, h=1, dolgu="#ff0000"))
    assert kucuk
    tek = T.noktali(O(1, "kalem"), [(5, 5)])
    assert T.cizim(tek) and T.cizim(T.noktali(tek, [(0, 0), (0, 0), (0, 0), (0, 0)])) and T.cizim(T.noktali(tek, [(0, 0), (50, 0), (0, 0), (50, 1)]))
    for uc in T.UCLAR:
        assert T.cizim(ok(1, (0, 0), (0, 0))._replace(uc_bas=uc))
    assert T.yol_ortasi(ok(1, (0, 0), (100, 0))) == (50, 0)
    b = T.zemin_yaz(T.Belge((O(1), O(2, cizgi="#ff0000"))), "#101010")
    assert [o.cizgi for o in b.ogeler] == [T.ACIK, "#ff0000"] and T.zemin_yaz(b, "#ffffff").ogeler[0].cizgi == T.KOYU
    assert T.zemin_yaz(T.Belge((O(1, dolgu=T.DOLGULAR[2]), O(2))), "#101010").ogeler[0].dolgu == T.KOYU_DOLGULAR[2]
    d = O(1, dolgu="#f6c5b8", doku="duz", cizgi=T.ACIK)
    assert T.yazi_rengi(d) == T.KOYU and T.yazi_rengi(d._replace(doku="tarama")) == T.ACIK and T.yazi_rengi(d._replace(dolgu="#101010")) == T.ACIK


def test_dosya():
    b = T.oturt(T.Belge((O(1, metin="Merhaba ğüşıöç", aci=20.0, grup=2), O(2, "resim", 300, 0, resim=b"\x00\x01"), ok(3, (0, 0), (1, 1), bas=T.Bag(1), son=T.Bag(2, 0.2, 0.7)),
                         T.noktali(O(4, "kalem"), [(0, 0), (3.5, 4)])), "#faf6ec"))
    assert T.oku(T.yaz(b)) == b
    for bozuk in (b"", b"[]", b"{}", b'{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"yok"}]}', b'{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"kutu","x":"a"}]}',
                  b'{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"ok","noktalar":[[0,0]]}]}', b'{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"kutu","w":NaN}]}',
                  b'{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"kutu"},{"id":1,"tur":"kutu"}]}', b"\xff\xfe"):
        assert "bozuk" in hata_mi(lambda: T.oku(bozuk)), bozuk
    assert "yeni" in hata_mi(lambda: T.oku(b'{"tur":"tayf-tahta","surum":3,"ogeler":[]}'))
    o = T.oku(b'{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"kutu","cizgi":"red\\"/>","stil":"x","kalinlik":1e9,"yabanci":3}]}').ogeler[0]
    assert o.cizgi == T.KOYU and o.stil == "duz" and o.kalinlik == 100, "bilinmeyen ayar SVG'ye sızmaz"


EXCALIDRAW = {"type": "excalidraw", "version": 2, "source": "", "appState": {"viewBackgroundColor": "#fff"}, "files": {}, "elements": [
    {"id": "a", "type": "rectangle", "x": 10, "y": 20, "width": 200, "height": 100, "angle": 0, "strokeColor": "#1e1e1e", "backgroundColor": "#ffc9c9", "fillStyle": "cross-hatch",
     "strokeWidth": 2, "strokeStyle": "dashed", "roughness": 1, "opacity": 50, "roundness": {"type": 3}, "seed": 9, "groupIds": ["g"], "boundElements": [{"id": "t", "type": "text"}]},
    {"id": "t", "type": "text", "x": 50, "y": 60, "width": 80, "height": 25, "angle": 0, "strokeColor": "#1e1e1e", "text": "Selam", "originalText": "Selam", "fontSize": 20,
     "fontFamily": 5, "textAlign": "center", "containerId": "a", "groupIds": ["g"]},
    {"id": "b", "type": "ellipse", "x": 400, "y": 20, "width": 100, "height": 100, "angle": math.pi / 2, "strokeColor": "transparent", "backgroundColor": "transparent", "groupIds": []},
    {"id": "c", "type": "arrow", "x": 215, "y": 70, "width": 180, "height": 0, "angle": 0, "points": [[0, 0], [180, 0]], "startBinding": {"elementId": "a", "focus": 0, "gap": 5},
     "endBinding": {"elementId": "b", "fixedPoint": [0, 0.5]}, "endArrowhead": "arrow", "startArrowhead": None, "strokeColor": "#e03131"},
    {"id": "l", "type": "line", "x": 100, "y": 300, "angle": math.pi / 2, "points": [[0, 0], [100, 0]]},
    {"id": "f", "type": "freedraw", "x": 0, "y": 0, "points": [[0, 0], [-5, 3], [4, 9]]},
    {"id": "s", "type": "rectangle", "isDeleted": True}, {"id": "r", "type": "embeddable", "x": 0, "y": 0}, {"id": "i", "type": "image", "x": 0, "y": 0, "fileId": "yok"}]}


def test_excalidraw():
    b, eksik = T.excalidraw_oku(json.dumps(EXCALIDRAW).encode())
    a, elips, o, cizgi, kalem = b.ogeler
    assert eksik == 2 and b.zemin == "#ffffff"
    assert (a.tur, a.metin, a.doku, a.stil, a.opaklik, a.dolgu, a.x, a.w) == ("kutu", "Selam", "capraz", "kesik", 0.5, "#ffc9c9", 10, 200) and a.grup
    assert elips.aci == 90 and elips.dolgu == "" and o.bas.id == a.id and o.son.id == elips.id and (o.uc_bas, o.uc_son) == ("", "ok") and o.cizgi == "#e03131"
    assert yakin(T.mutlak(cizgi)[0], (150, 250)) and yakin(T.mutlak(cizgi)[1], (150, 350)) and T.mutlak(kalem)[1] == (-5, 3)
    assert T.oku(T.yaz(b)) == b
    for bozuk in (b"", b"{}", b'{"type":"excalidraw","elements":[1]}', b'{"type":"excalidraw","elements":[{"type":"x"}]}'):
        assert "bozuk" in hata_mi(lambda: T.excalidraw_oku(bozuk)), bozuk


def excalidraw_ornegi():
    """Her türden öğe: kaydetme gidiş dönüşü bunun üstünde denenir."""
    ek = [T.Oge(20, "resim", 0, 700, 60, 40, aci=30, resim=b"\x89PNG"),
          T.noktali(O(21, tur="cizgi", yuvarlak=False, dolgu="#bfe3c8", metin="Kapalı", grup=4), [(200, 700), (360, 700), (330, 780), (170, 780), (200, 700)]),
          O(22, x=500, y=700, w=120, h=70, grup=4, aci=15), O(23, x=800, y=560, w=120, h=70, yuvarlak=False, metin="Hedef"),
          ok(24, (0, 0), (1, 1), bas=T.Bag(22, 0.7, 0.5), son=T.Bag(23), dik=True, uc_bas="ucgen", metin="dik")]
    b = ornek()
    return T.oturt(b._replace(ogeler=b.ogeler + tuple(ek), zemin="#faf6ec"))


def test_excalidraw_yazma():
    b = excalidraw_ornegi()
    veri = C.excalidraw(b.ogeler, b.zemin)
    c, eksik = T.excalidraw_oku(veri)
    assert not eksik and c.zemin == b.zemin
    E = json.loads(veri)["elements"]
    d = {e["id"]: e for e in E}
    assert len(d) == len(E) and all(d[e["containerId"]] for e in E if e.get("containerId"))
    for e in E:
        for x in e["boundElements"]:
            assert x["id"] in d
    yazi = next(e for e in E if e.get("containerId") == "o3")
    assert "\n" in yazi["text"] and "\n" not in yazi["originalText"], "şeklin içindeki yazı satırlarına bölünür"
    sade = [o for o in c.ogeler if not (o.tur == "yazi" and o.metin in ("Kapalı",))]
    assert len(sade) == len(b.ogeler) == len(c.ogeler) - 1
    for o, y in zip(b.ogeler, sade):
        y = C.sigdir(y) if y.tur == "yazi" else y  # pencere de açarken böyle yapar
        for k in ("tur", "cizgi", "dolgu", "stil", "puruz", "tohum", "uc_bas", "uc_son", "dik", "tip", "resim", "kalinlik", "x", "y", "w", "h", "aci", "boy", "opaklik", "metin"):
            if k in ("tip", "boy") and not o.metin or k == "metin" and o.id == 21:
                continue
            m, n = getattr(o, k), getattr(y, k)
            assert abs(m - n) < 0.01 if isinstance(m, (int, float)) else m == n, (o.id, k, m, n)
        assert all(yakin(p, q) for p, q in zip(T.mutlak(o), T.mutlak(y)))
        assert bool(o.bas) == bool(y.bas) and bool(o.son) == bool(y.son)
    dik = sade[-1]
    assert yakin((dik.bas.u, dik.bas.v), (0.7, 0.5)) and yakin((dik.son.u, dik.son.v), (0.5, 0.5))
    assert sade[11].grup == sade[12].grup > 0


# ---------- pencere ----------

def fare(s, tur, q, tus=Qt.LeftButton, tuslar=Qt.NoModifier):
    q = QPointF(q)
    QApplication.sendEvent(s, QMouseEvent(tur, q, QPointF(s.mapToGlobal(q.toPoint())), Qt.NoButton if tur == QEvent.MouseMove else tus,
                                          Qt.NoButton if tur == QEvent.MouseButtonRelease else tus, tuslar))


def surukle(s, *L, **d):
    """L: tahtadaki noktalar."""
    Q = [s.ekranda(p) for p in L]
    fare(s, QEvent.MouseButtonPress, Q[0], **d)
    for a, b in zip(Q, Q[1:]):
        for i in range(1, 6):
            fare(s, QEvent.MouseMove, a + (b - a) * i / 5, **d)
    fare(s, QEvent.MouseButtonRelease, Q[-1], **d)


def tikla(s, p, **d):
    surukle(s, p, **d)


def cift(s, p):
    tikla(s, p)
    fare(s, QEvent.MouseButtonDblClick, s.ekranda(p))
    fare(s, QEvent.MouseButtonRelease, s.ekranda(p))


def ac():
    w = uygulama.Pencere()
    w.bolume_git(8)
    p = w.tahta
    p.resize(1280, 820)
    QTest.qWait(50)
    p.s.n, p.s.kay = 1.0, QPointF(0, 0)
    return w, p, p.s


def beklenmeyen_uyari(_, baslik, metin, *a):
    """Uyarı penceresi testi bekletir; onun yerine hemen düşsün."""
    print(f"beklenmeyen uyarı: {baslik}: {metin}", flush=True)
    os._exit(1)


def kapat(w, p):
    p.kayitli = p.b
    w.close()


def test_cizmek():
    w, p, s = ac()
    assert not p.kaydedilmemis() and p.zemin.isVisible() and not p.isler.isVisible()
    p._arac("kutu")
    assert p.p["dolgu"].isVisible() and not p.p["doku"].isVisible() and not p.p["tip"].isVisible()
    surukle(s, (100, 100), (300, 200))
    o = p.b.ogeler[0]
    assert (o.x, o.y, o.w, o.h) == (100, 100, 200, 100) and s.arac == "sec" and s.secim == {o.id} and p.kaydedilmemis()
    p._arac("elips")
    tikla(s, (400, 400))
    assert len(p.b.ogeler) == 1 and s.arac == "elips", "sürüklemeden tıklamak şekil bırakmaz"
    surukle(s, (500, 100), (600, 150), tuslar=Qt.ShiftModifier)
    assert p.b.ogeler[1].w == p.b.ogeler[1].h == 100
    p._arac("ok")
    surukle(s, (200, 150), (550, 150))
    k = p.b.ogeler[2]
    assert k.bas.id == 1 and k.son.id == 2 and k.uc_son == "ok" and T.mutlak(k)[0][0] == 300 and s.hedef is None
    # şekli taşı: ok gelir, tek geri alma ikisini de döndürür
    n = len(p.gecmis)
    surukle(s, (560, 160), (560, 460))
    assert s.secim == {2} and p.b.ogeler[1].y == 400 and T.mutlak(p.b.ogeler[2])[1][1] > 300 and len(p.gecmis) == n + 1
    p.git(-1)
    assert p.b.ogeler[1].y == 100 and p.b.ogeler[2] == k
    # ortasından bükme, komşusunun üstüne bırakınca noktanın silinmesi
    s.sec({3})
    ara = next(q for t, q in s.tutamaclar() if t == ("ara", 0))
    surukle(s, s.tahtada(ara), (400, 300))
    assert len(p.b.ogeler[2].noktalar) == 3 and p.b.ogeler[2].bas
    surukle(s, (400, 300), T.mutlak(p.b.ogeler[2])[2])
    assert len(p.b.ogeler[2].noktalar) == 2
    # okun ucunu boşluğa çekince bağ kopar
    surukle(s, T.mutlak(p.b.ogeler[2])[1], (450, 400))
    assert p.b.ogeler[2].son is None and p.b.ogeler[2].bas.id == 1
    p._arac("kalem")
    surukle(s, (100, 400), (200, 450), (150, 500))
    surukle(s, (300, 400), (320, 450))
    assert [o.tur for o in p.b.ogeler[3:]] == ["kalem"] * 2 and s.arac == "kalem"
    p._arac("silgi")
    surukle(s, (310, 380), (310, 470))
    assert len(p.b.ogeler) == 4
    p.e_kilit.setChecked(True)
    p._arac("baklava")
    surukle(s, (700, 100), (800, 200))
    assert s.arac == "baklava"
    # Esc süren çizimi bırakır
    fare(s, QEvent.MouseButtonPress, QPointF(700, 400))
    fare(s, QEvent.MouseMove, QPointF(800, 500))
    assert len(s.b.ogeler) == 6
    QTest.keyClick(s, Qt.Key_Escape)
    fare(s, QEvent.MouseButtonRelease, QPointF(800, 500))
    assert s.b is p.b and len(p.b.ogeler) == 5
    kapat(w, p)


def test_secmek():
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=100, y=100), O(2, x=300, y=100), O(3, "elips", 100, 300))))
    surukle(s, (50, 50), (450, 200))
    assert s.secim == {1, 2} and p.baslik.text() == "2 öğe seçili"
    p.grupla()
    s.sec(())
    tikla(s, (100, 130))
    assert s.secim == {1, 2}
    tikla(s, (150, 300), tuslar=Qt.ShiftModifier)
    assert s.secim == {1, 2, 3}
    p.grupla(True)
    tikla(s, (150, 130))
    assert s.secim == {1}
    surukle(s, (150, 130), (150, 230), tuslar=Qt.AltModifier)
    assert [o.y for o in p.b.ogeler] == [100, 100, 300, 200] and s.secim == {4}, "Alt kopyasını taşır"
    QTest.keyClick(s, Qt.Key_Right, Qt.ShiftModifier)
    QTest.keyClick(s, Qt.Key_Right)
    n = len(p.gecmis)
    assert p.b.ogeler[3].x == 111
    p.git(-1)
    assert p.b.ogeler[3].x == 100 and len(p.gecmis) == n
    # köşeden boyla, döndür
    s.sec({1})
    q = dict(s.tutamaclar())
    surukle(s, s.tahtada(q["boy", 1, 1]), (305, 255))
    assert yakin(p.b.ogeler[0][2:6], (100, 100, 200, 150), 0.6), p.b.ogeler[0]
    surukle(s, s.tahtada(dict(s.tutamaclar())["dondur",]), (400, 175))
    assert p.b.ogeler[0].aci == 90
    s.sec({1, 2})
    surukle(s, s.tahtada(dict(s.tutamaclar())["boy", 1, 1]), (900, 700))
    assert p.b.ogeler[1].w > 150
    # ayar seçililere işler ve sonrakilere kalır
    p.ayarla("dolgu", "#ff0000")
    assert p.p["cizgi"].isVisible() and not p.p["doku"].isVisible(), "az kullanılan ayarlar kapalı gelir"
    p.diger_d.click()
    assert [bool(o.dolgu) for o in p.b.ogeler] == [True, True, False, False] and p.p["doku"].isVisible() and s.stil["dolgu"] == "#ff0000"
    for v in (90, 70, 40):
        p.p["opaklik"].degisti.emit(v)
    assert p.b.ogeler[0].opaklik == 0.4
    p.git(-1)
    assert p.b.ogeler[0].opaklik == 1
    p.kopyala()
    n = len(p.b.ogeler)
    p.yapistir()
    assert len(p.b.ogeler) == n + 2 and s.secim == {5, 6}
    p.sil()
    assert len(p.b.ogeler) == n
    QApplication.clipboard().setText("iki\nsatır")
    p.yapistir()
    assert p.b.ogeler[-1].metin == "iki\nsatır" and p.b.ogeler[-1].h > 50
    p.zemin.secildi.emit("#22252b")
    assert p.b.zemin == "#22252b" and p.b.ogeler[2].cizgi == T.ACIK
    # yakınlaşma imlecin altındaki yeri korur
    once = s.tahtada(QPointF(200, 300))
    s.yakinlas(2, QPointF(200, 300))
    assert yakin(once, s.tahtada(QPointF(200, 300))) and s.n == 2
    kapat(w, p)


def test_yaslama():
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=100, y=100), O(2, x=401, y=307))))
    fare(s, QEvent.MouseButtonPress, QPointF(450, 330))
    fare(s, QEvent.MouseMove, QPointF(300, 200))
    fare(s, QEvent.MouseMove, QPointF(153, 230))
    assert s.b.ogeler[1].x == 100 and s.kilavuz
    s.repaint()
    fare(s, QEvent.MouseMove, QPointF(153, 230), tuslar=Qt.ControlModifier)
    assert s.b.ogeler[1].x == 104 and not s.kilavuz, "Ctrl serbest bırakır"
    fare(s, QEvent.MouseMove, QPointF(153, 230))
    fare(s, QEvent.MouseButtonRelease, QPointF(153, 230))
    assert p.b.ogeler[1].x == 100 and not s.kilavuz
    s.sec({2})
    surukle(s, s.tahtada(dict(s.tutamaclar())["boy", 1, 0]), (258, 240))
    surukle(s, s.tahtada(dict(s.tutamaclar())["boy", 1, 0]), (208, 240))
    assert p.b.ogeler[1].w == 100, "kenar üsttekinin kenarına oturur"
    p.e_izgara.trigger()
    p.e_oturt.trigger()
    assert s.oturt and p.e_oturt.isChecked() and p.e_izgara.isChecked()
    surukle(s, (150, 130), (187, 171))
    assert (p.b.ogeler[0].x, p.b.ogeler[0].y) == (140, 140)
    p._arac("elips")
    surukle(s, (503, 502), (611, 588))
    assert p.b.ogeler[2][2:6] == (500, 500, 120, 80), p.b.ogeler[2]
    p.e_kilavuz.trigger()
    p.e_oturt.trigger()
    surukle(s, (560, 540), (151 + 60, 540))
    assert p.b.ogeler[2].x == 151 and not p.e_oturt.isChecked()
    kapat(w, p)


def test_dik_ok_cizmek():
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=100, y=100), O(2, x=500, y=300))))
    p._arac("ok")
    p.p["dik"].secildi.emit(True)
    surukle(s, (190, 125), (505, 325))
    o = p.b.ogeler[-1]
    assert o.dik and o.bas and o.son and len(o.noktalar) == 4, o
    kol = [t for t, _ in s.tutamaclar()]
    assert kol == [("nokta", 0), ("nokta", 1), ("kol", 0)], kol
    x, y = s.tahtada(s.tutamaclar()[2][1])
    surukle(s, (x, y), (x + 50, y))
    assert abs(p.b.ogeler[-1].dirsek - 50) < 1
    surukle(s, (x + 50, y), (x + 2, y))
    assert p.b.ogeler[-1].dirsek == 0
    surukle(s, s.tahtada(s.tutamaclar()[1][1]), (400, 600))
    o = p.b.ogeler[-1]
    assert o.bas and not o.son and yakin(T.mutlak(o)[-1], (400, 600), 1)
    s.repaint()
    p.p["dik"].secildi.emit(False)
    assert len(p.b.ogeler[-1].noktalar) == 2
    p.git(-1)
    assert p.b.ogeler[-1].dik
    kapat(w, p)


def test_cizgi_birlesir():
    """Şeklin kenarına bırakılan çizgi oraya birleşir ve şekille birlikte gider."""
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=100, y=100, dolgu="#bfe3c8"), O(2, "elips", 500, 300))))
    p._arac("cizgi")
    surukle(s, (208, 140), (495, 332))
    o = p.b.ogeler[-1]
    assert o.bas.id == 1 and o.son.id == 2 and yakin(T.mutlak(o)[0], (200, 130)) and yakin(T.mutlak(o)[1], (500, 330)), T.mutlak(o)
    surukle(s, (150, 130), (150, 230), tuslar=Qt.ControlModifier)
    o = p.b.ogeler[-1]
    assert p.b.ogeler[0].y == 200 and yakin(T.mutlak(o)[0], (200, 230))
    assert T.oku(T.yaz(p.b)) == p.b and not any(json.loads(C.excalidraw(p.b.ogeler, None))["elements"][-1][k] for k in ("startBinding", "endBinding"))
    # ucu çekince kopar, kutunun içine çizilen çizgi olduğu yerde kalır, iki kenar arası bölme çizgisi de oturur
    s.sec({o.id})
    surukle(s, T.mutlak(o)[0], (300, 500))
    assert p.b.ogeler[-1].bas is None and p.b.ogeler[-1].son
    p._arac("cizgi")
    surukle(s, (130, 230), (170, 230))
    assert not p.b.ogeler[-1].bas and not p.b.ogeler[-1].son and p.b.ogeler[-1].w == 40
    p._arac("cizgi")
    surukle(s, (97, 245), (203, 245))
    assert yakin(p.b.ogeler[-1][2:6], (100, 245, 100, 0)) and p.b.ogeler[-1].son.id == 1
    p._arac("cizgi")
    for q in ((400, 100), (300, 100), (205, 220)):
        tikla(s, q)
    QTest.keyClick(s, Qt.Key_Return)
    o = p.b.ogeler[-1]
    assert not o.bas and o.son.id == 1 and yakin(T.mutlak(o)[-1], (200, 230))
    kapat(w, p)


def test_yapisma():
    b = T.Belge((O(1, x=100, y=100, w=200, h=100), O(2, "elips", 500, 100, 100, 100, aci=90)))
    bag = lambda x, y, **d: T.bag_bul(b, (x, y), 14, **d)
    for cizgi in (False, True):
        assert bag(310, 141, cizgi=cizgi) == T.Bag(1, 1, 0.5, True), "kenar ortasına kendisi oturur"
        assert yakin(bag(310, 170, cizgi=cizgi), (1, 1, 0.7, True)) and bag(320, 150, cizgi=cizgi) is None
        assert yakin(T.bag_yeri(b.ogeler[1], bag(551, 90, cizgi=cizgi)), (550, 100)), "dönmüş şekilde de"
    assert bag(200, 150) == T.Bag(1) and bag(200, 150, cizgi=True) is None
    # kenara yapışan ok, şekil nereye giderse gitsin o noktada kalır; dik ok o kenardan çıkar
    for dik in (False, True):
        c = T.oturt(T.Belge((*b.ogeler, ok(3, (0, 0), (1, 1), bas=T.Bag(1, 0.5, 0, True), son=T.Bag(2, 0, 0.5, True), dik=dik))))
        for d in (c, T.tasi(c, {1}, 900, 60)):
            L = T.mutlak(d.ogeler[2])
            assert yakin(L[0], (d.ogeler[0].x + 100, d.ogeler[0].y)) and math.dist(L[-1], (550, 100)) < 2.01, L
            assert not dik or L[1][0] == L[0][0] and L[1][1] < L[0][1]
        assert T.oku(T.yaz(c)) == c
    w, p, s = ac()
    p.adim(b)
    p._arac("cizgi")
    fare(s, QEvent.MouseMove, QPointF(305, 155), tus=Qt.NoButton)
    assert s.hedef == T.Bag(1, 1, 0.5, True), "basmadan önce nereye yapışacağı görünür"
    s.repaint()
    fare(s, QEvent.MouseMove, QPointF(400, 400), tus=Qt.NoButton)
    assert s.hedef is None
    kapat(w, p)


def test_tiklayarak_cizmek():
    """Sürüklemeden tıklanınca ok ve çizgi nokta nokta çizilir."""
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=100, y=100), O(2, x=600, y=300))))
    p._arac("cizgi")
    for q in ((100, 300), (200, 300), (200, 400)):
        tikla(s, q)
        fare(s, QEvent.MouseMove, QPointF(q[0] + 50, q[1]), tus=Qt.NoButton)
    assert len(s.b.ogeler) == 3 and len(p.b.ogeler) == 2 and len(s.b.ogeler[-1].noktalar) == 4
    s.repaint()
    QTest.keyClick(s, Qt.Key_Return)
    o = p.b.ogeler[-1]
    assert T.mutlak(o) == [(100, 300), (200, 300), (200, 400)] and s.arac == "sec" and s.secim == {o.id} and not s.yazan
    p._arac("cizgi")
    for q in ((300, 300), (400, 300), (400, 400), (302, 301)):
        tikla(s, q)
    assert T.kapali(p.b.ogeler[-1]) and s.is_ is None, "başladığı yere tıklamak kapatır"
    p._arac("ok")
    for q in ((190, 125), (400, 50), (605, 325)):
        tikla(s, q)
    o = p.b.ogeler[-1]
    assert o.bas.id == 1 and o.son.id == 2 and len(o.noktalar) == 3 and s.is_ is None and s.hedef is None
    # tek noktayla bırakılan, araç değişince biten ve başka işin böldüğü çizim
    n = len(p.b.ogeler)
    p._arac("ok")
    tikla(s, (300, 600))
    QTest.keyClick(s, Qt.Key_Escape)
    assert len(p.b.ogeler) == n and s.b is p.b and s.arac == "ok"
    cift(s, (300, 600))
    assert s.is_ is None and len(p.b.ogeler) == n
    tikla(s, (300, 600))
    tikla(s, (400, 600))
    p._arac("kutu")
    assert len(p.b.ogeler) == n + 1 and s.arac == "kutu" and p.e_arac["kutu"].isChecked()
    p._arac("ok")
    tikla(s, (300, 650))
    p.adim(T.sil(p.b, {1}))
    fare(s, QEvent.MouseMove, QPointF(500, 500), tus=Qt.NoButton)
    assert s.is_ is None and s.b is p.b
    # yeni uçlar panelden seçilir
    s.sec({p.b.ogeler[-1].id})
    for u in ("daire", "cubuk", "baklava"):
        p.p["uc_son"].d[u].click()
        assert p.b.ogeler[-1].uc_son == u
        s.repaint()
        assert T.excalidraw_oku(C.excalidraw(p.b.ogeler[-1:], "#ffffff"))[0].ogeler[0].uc_son == u
        assert len(tahtakatman.katmanlar(p.b.ogeler[-1:])[2]) >= 1
    kapat(w, p)


def test_duzen_ekrani():
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=100, y=100), O(2, x=300, y=180, metin="Selam", cizgi="#c2412d", dolgu="#bfe3c8", kalinlik=4.0), O(3, "elips", 600, 300))))
    s.sec({1, 2})
    assert p.hiza_isler.isVisible() and not p.dagit_d[0].isEnabled()
    p.hizala("y", 0)
    assert p.b.ogeler[1].y == 100
    s.sec({1, 2, 3})
    p.hizala("x")
    assert p.b.ogeler[1].x == 350
    # birlikte döndürme: orta noktanın çevresinde, bir adımda geri alınır
    n, q = len(p.gecmis), s.tahtada(dict(s.tutamaclar())["dondur",])
    surukle(s, q, (900, 230), tuslar=Qt.ShiftModifier)
    assert p.b.ogeler[0].aci == 90 and len(p.gecmis) == n + 1, p.b.ogeler[0]
    p.git(-1)
    # biçim: yalnız işe yarayan ayarlar geçer
    s.sec({2})
    p.bicim_kopyala()
    s.sec({3})
    p.bicim_yapistir()
    o = p.b.ogeler[2]
    assert (o.cizgi, o.dolgu, o.kalinlik, o.metin, o.tur) == ("#c2412d", "#bfe3c8", 4.0, "", "elips")
    p.sekil_degistir("baklava")
    assert p.b.ogeler[2].tur == "baklava"
    # kilit: tıklanmaz, silinmez, silgi ve hepsini seçme geçer; sağ tıkla seçilip açılır
    p.kilitle()
    k = p.b.ogeler[2]
    assert k.kilitli and not s.tutamaclar() and p.baslik.text() == "Eşkenar dörtgen (kilitli)" and not p.p["cizgi"].isVisible()
    p.sil()
    QTest.keyClick(s, Qt.Key_Right)
    p.ayarla("dolgu", "#f8dd9e")
    surukle(s, (650, 330), (700, 400))
    p._arac("silgi")
    surukle(s, (560, 330), (700, 330))
    assert p.b.ogeler[2] == k
    p._arac("sec")
    s.sec({1, 2, 3})
    assert s.secim == {1, 2}
    p.kilitleri_ac()
    assert not p.b.ogeler[2].kilitli
    # yer ve ölçü sayıyla
    s.sec({1})
    d = C.OlcuPenceresi(p, s.secililer())
    d.k["x"].setValue(40)
    d.k["w"].setValue(222)
    d.k["aci"].setValue(-30)
    o = d.sonuc()[0]
    assert (o.x, o.y, o.w, o.h, o.aci) == (40, 100, 222, 60, 330)
    s.sec({1, 2})
    d = C.OlcuPenceresi(p, s.secililer())
    d.k["w"].setValue(d.k["w"].value() * 2)
    assert not d.k["h"].isEnabled() and [o.w for o in d.sonuc()] == [200, 200]
    # yazının dikey yeri ve yandan çekince satırlara bölünmesi
    s.sec({2})
    y0 = C.yazi_yeri(p.b.ogeler[1])[1].y()
    p.adim(T.degistir(p.b, [p.b.ogeler[1]._replace(h=200.0)]))
    p.p["dikey"].d["ust"].click()
    assert abs(C.yazi_yeri(p.b.ogeler[1])[1].y() - 8) < 1 and y0 > 0
    p.adim(p.b._replace(ogeler=(*p.b.ogeler, C.sigdir(O(9, "yazi", 100, 500, metin="uzun bir yazı satırı burada")))))
    s.sec({9})
    o = p.b.ogeler[-1]
    q = s.tahtada(dict(s.tutamaclar())["boy", 1, 0])
    surukle(s, q, (o.x + 125, q[1]), tuslar=Qt.ControlModifier)
    y = p.b.ogeler[-1]
    assert abs(y.w - 120) < 1.1 and y.sarma == y.w and y.h > o.h * 1.8 and y.boy == o.boy
    s.repaint()
    q = s.tahtada(dict(s.tutamaclar())["boy", 1, 0])
    fare(s, QEvent.MouseButtonDblClick, s.ekranda(q))
    assert not p.b.ogeler[-1].sarma and abs(p.b.ogeler[-1].h - o.h) < 0.01
    # çevirme resmin içini de aynalar
    im = QImage(40, 20, QImage.Format_RGB32)
    im.fill(QColor("#ff0000"))
    for i in range(20):
        im.setPixelColor(i % 10, i // 10, QColor("#0000ff"))
    p.adim(T.Belge())
    p.resim_al(im)
    p.cevir(0)
    im = C._resim(p.b.ogeler[0].resim)
    assert im.pixelColor(im.width() - 4, 0).blue() > 120 > im.pixelColor(3, 0).blue()
    kapat(w, p)


def test_cerceve_adi():
    w, p, s = ac()
    p.adim(T.Belge((O(1, "cerceve", 100, 100, 60, 200, metin="Ad", boy=14.0),)))
    s.sec({1})
    QTest.keyClick(s, Qt.Key_Return)
    QTest.keyClicks(s.yazan["kutu"], "ANOVA")
    QTest.keyClick(s.yazan["kutu"], Qt.Key_Return)
    assert s.yazan is None and p.b.ogeler[0].metin == "ANOVA", "Enter adı bitirir, alt satıra inmez"
    QTest.keyClick(s, Qt.Key_Return)
    s.yazan["kutu"].setPlainText("Çok uzun\n\nbir çerçeve adı\n")  # yapıştırılan yazı
    s.yazmayi_bitir()
    o = p.b.ogeler[0]
    assert o.metin == "Çok uzun bir çerçeve adı"
    r = C.yazi_yeri(o)[1].translated(o.x, o.y)
    assert r.right() > o.x + o.w + 40 and C._boyali(o).contains(r) and C._alan([o]).contains(r), "çerçeveden uzun ad kesilmez"
    assert T.bul(p.b, (r.right() - 5, r.center().y()), 4) == o, "adın her yerinden tutulur"
    eski = T.oku(T.yaz(T.Belge((o._replace(metin="ANOVA\n\n\n\n"),))))
    assert eski.ogeler[0].metin == "ANOVA", "eskiden kaydedilmiş bozuk ad açılınca düzelir"
    kapat(w, p)


def test_cerceve_ekrani(d):
    w, p, s = ac()
    im = QImage(40, 20, QImage.Format_RGB32)
    im.fill(QColor("#ff0000"))
    c = QPainter(im)
    c.fillRect(0, 0, 20, 20, QColor("#0000ff"))
    c.end()
    p.adim(T.Belge((O(1, x=150, y=150, metin="Selam"), O(2, x=600, y=500, metin="Selamlar"))))
    p._arac("cerceve")
    assert not p.p["cizgi"].isVisible() and not p.p["opaklik"].isVisible()
    surukle(s, (100, 100), (400, 300))
    o = p.b.ogeler[2]
    assert o.tur == "cerceve" and o.metin == "Çerçeve 1" and p.baslik.text() == "Çerçeve" and len(s.tutamaclar()) == 8
    s.repaint()
    surukle(s, (330, 100), (370, 140), tuslar=Qt.ControlModifier)
    assert (p.b.ogeler[2].x, p.b.ogeler[0].x, p.b.ogeler[1].x) == (140, 190, 600)
    QTest.keyClick(s, Qt.Key_Left)
    assert (p.b.ogeler[2].x, p.b.ogeler[0].x) == (139, 189)
    p.aktar(d / "c.png", 1, True, True)
    im2 = QImage(str(d / "c.png"))
    assert (im2.width(), im2.height()) == (300, 200) and im2.pixelColor(1, 100) == QColor("#ffffff"), "yalnız çerçevenin içi, kenarsız"
    p.aktar(d / "c.svg", 1, True, True)
    assert QSvgRenderer(str(d / "c.svg")).defaultSize().width() == 300
    p.cogalt()
    assert len(p.b.ogeler) == 5
    p.git(-1)
    s.sec({3})
    QTest.keyClick(s, Qt.Key_Return)
    assert s.yazan["kutu"].toPlainText() == "Çerçeve 1"
    s.yazan["kutu"].setPlainText("Akış")
    s.yazmayi_bitir()
    assert p.b.ogeler[2].metin == "Akış"
    p._arac("yazi")
    tikla(s, (700, 100))
    s.yazan["kutu"].setPlainText("not")
    p.e_arac["ok"].trigger()
    assert s.arac == "ok" and p.e_arac["ok"].isChecked() and p.b.ogeler[-1].metin == "not", "yazarken araç değişince çubuk da değişir"
    p.git(-1)
    p._arac("sec")
    s.sec({3})
    p.kopyala(True)
    assert [o.id for o in p.b.ogeler] == [2], "kesilen çerçeve içindekileri de götürür"
    p.git(-1)
    # arama
    p.ara()
    p.arama.kutu.setText("sela")
    assert s.secim == {1} and p.arama.sayi.text() == "1/2"
    QTest.keyClick(p.arama.kutu, Qt.Key_Return)
    assert s.secim == {2} and p.arama.sayi.text() == "2/2"
    QTest.keyClick(p.arama.kutu, Qt.Key_Escape)
    assert not p.arama.isVisible()
    # ok tuşuyla bağlı kutu ve aralarında gezinme
    QTest.keyClick(s, Qt.Key_Right, Qt.ControlModifier)
    assert len(p.b.ogeler) == 5 and s.secim == {p.b.ogeler[3].id} and p.b.ogeler[3].x == 800
    QTest.keyClick(s, Qt.Key_Left, Qt.AltModifier)
    assert s.secim == {2}
    # kırpma: çift tıkla, kenarı çek, içini kaydır, dışına tıkla
    p.adim(T.Belge())
    s.n, s.kay = 4.0, QPointF(-160, -100)
    p.resim_al(im)
    o = p.b.ogeler[0]
    cift(s, T.orta(o))
    assert s.kirpma == o.id and len(s.tutamaclar()) == 8
    q = s.tahtada(dict(s.tutamaclar())["boy", 1, 0])
    surukle(s, q, (q[0] - 20, q[1]))
    k = p.b.ogeler[0]
    assert abs(k.w - 20) < 0.5 and k.x == o.x and s.kirpma and abs(k.kirp[2] - 0.5) < 0.02
    s.repaint()
    son = C.resme([k])
    assert son.pixelColor(son.width() // 2, son.height() // 2).blue() > 200
    surukle(s, (k.x + 15, k.y + 10), (k.x + 3, k.y + 10))
    assert p.b.ogeler[0].kirp[0] > 0.25 and p.b.ogeler[0].x == k.x
    kat = tahtakatman.katmanlar(p.b.ogeler)[2]
    assert len(kat) == 1 and abs(kat[0].olcek - 1) < 0.1
    e = json.loads(C.excalidraw(p.b.ogeler, None))["elements"][0]
    assert e["crop"]["naturalWidth"] == 40 and abs(e["crop"]["width"] - 20) < 1
    assert yakin(T.excalidraw_oku(C.excalidraw(p.b.ogeler, None))[0].ogeler[0].kirp, p.b.ogeler[0].kirp)
    assert "clip-path" in C.svg(p.b.ogeler)
    tikla(s, (k.x, k.y + 60))
    assert s.kirpma is None and not s.secim
    s.sec({o.id})
    p.e_kirpma.trigger()
    assert not p.b.ogeler[0].kirp and abs(p.b.ogeler[0].w - 40) < 0.01
    kapat(w, p)


def test_kitaplik():
    w, p, s = ac()
    p.sekil_dosyasi = Path(tempfile.mkdtemp()) / "s.json"
    p.e_sekiller.trigger()
    assert not p.sekiller.ekle.isEnabled() and "Kilit" in p.sekiller.d
    p.sekiller.d["Kilit"].click()
    n = len(p.b.ogeler)
    assert n > 1 and len(s.secim) == n and p.s.arac == "sec"
    p.e_sekiller.trigger()
    p.sekiller.d["Veri"].click()
    veri = p.b.ogeler[-1]
    assert T.kapali(veri) and T.orta(veri) != T.orta(p.b.ogeler[0])
    assert p.p["dolgu"].isVisibleTo(p.panel), "kapalı şekil boyanır"
    p.p["dolgu"].secildi.emit(T.DOLGULAR[0])
    assert p.b.ogeler[-1].dolgu == T.DOLGULAR[0]
    surukle(s, s.tahtada(dict(s.tutamaclar())["boy", 1, 1]), (900, 700))
    assert T.kapali(p.b.ogeler[-1]) and p.b.ogeler[-1].w > veri.w
    sor = C.QInputDialog.getText
    C.QInputDialog.getText = lambda *a, **k: ("Benimki", True)
    try:
        p.e_sekiller.trigger()
        p.sekiller.ekle.click()
    finally:
        C.QInputDialog.getText = sor
    p.e_sekiller.trigger()
    p.sekiller.d["Benimki"].click()
    assert p.b.ogeler[-1].dolgu == T.DOLGULAR[0] and len(p.b.ogeler) == n + 2
    p.e_sekiller.trigger()
    p.sekil_sil(0)
    assert tahtasekil.kendi_oku(p.sekil_dosyasi) == []
    # elle çizilen çizginin ucu başına gelince kapanır
    p.adim(T.Belge((T.noktali(O(1, tur="cizgi"), [(100, 100), (300, 100), (300, 300), (110, 200)]),)))
    s.sec({1})
    surukle(s, (110, 200), (103, 102))
    assert T.kapali(p.b.ogeler[0]) and ("nokta", 0) not in dict(s.tutamaclar())
    kapat(w, p)


def test_yazmak():
    w, p, s = ac()
    p._arac("yazi")
    tikla(s, (200, 200))
    k = s.yazan["kutu"]
    QTest.keyClicks(k, "rvt")
    assert s.arac == "yazi" and k.toPlainText() == "rvt", "yazarken harfler araç değiştirmez"
    QTest.keyClick(k, Qt.Key_Escape)
    o = p.b.ogeler[0]
    assert o.tur == "yazi" and o.metin == "rvt" and o.w > 10 and s.arac == "sec" and not s.yazan
    p.ayarla("boy", 64.0)
    assert p.b.ogeler[0].h > o.h * 2
    p._arac("yazi")
    tikla(s, (600, 600))
    s.yazmayi_bitir()
    assert len(p.b.ogeler) == 1, "boş yazı eklenmez"
    p.adim(p.b._replace(ogeler=p.b.ogeler + (O(2, x=400, y=100, w=120, h=40), ok(3, (400, 400), (700, 400)))))
    cift(s, (450, 120))
    assert s.yazan["id"] == 2
    s.yazan["kutu"].setPlainText("uzunca bir yazı kutunun içine sığmaz")
    tikla(s, (800, 700))
    assert p.b.ogeler[1].metin and p.b.ogeler[1].h > 60 and p.b.ogeler[1].w == 120, "kutu yazıya göre uzar"
    cift(s, (550, 400))
    s.yazan["kutu"].setPlainText("evet")
    s.yazmayi_bitir()
    assert p.b.ogeler[2].metin == "evet"
    cift(s, T.orta(p.b.ogeler[0]))
    s.yazan["kutu"].setPlainText("")
    s.yazmayi_bitir()
    assert [o.id for o in p.b.ogeler] == [2, 3], "yazısı silinen yazı öğesi kalkar"
    kapat(w, p)


def ornek():
    r = lambda i: ("#f8dd9e", "#c6d3f7", "#bfe3c8", "#f6c5b8")[i]
    L = [O(1, "elips", 60, 60, 220, 110, metin="Fikir", dolgu=r(0), tohum=3), O(2, "kutu", 420, 60, 230, 110, metin="Taslak çiz", dolgu=r(1), tohum=4),
         O(3, "baklava", 420, 290, 230, 170, metin="Beğendik mi?", dolgu=r(2), doku="capraz", tohum=5), O(4, "kutu", 800, 320, 200, 110, metin="Paylaş", dolgu=r(3), doku="duz", tohum=6),
         ok(5, (0, 0), (1, 1), bas=T.Bag(1), son=T.Bag(2), tohum=7), ok(6, (0, 0), (1, 1), bas=T.Bag(2), son=T.Bag(3), tohum=8),
         ok(7, (0, 0), (1, 1), bas=T.Bag(3), son=T.Bag(4), metin="evet", tohum=9, cizgi="#2f7d4f"),
         T.noktali(T.Oge(8, "ok", uc_son="ok", bas=T.Bag(3), son=T.Bag(1), metin="hayır", tohum=10, cizgi="#c2412d", stil="kesik"), [(420, 375), (170, 380), (170, 170)]),
         T.Oge(9, "yazi", 60.0, 500.0, metin="Not: ışığı, gölgeyi ve şekli\nönce kâğıtta dene", hiza="sol", boy=34.0, cizgi="#3b5fc0"),
         T.noktali(T.Oge(10, "kalem", kalinlik=3.0, cizgi="#c77d12"), [(700 + i * 3, 560 + 28 * math.sin(i / 6) * (1 - i / 130)) for i in range(100)])]
    return T.oturt(T.Belge(tuple(C.sigdir(o) for o in L)))


def test_duzenlenebilir_gonderme():
    b = excalidraw_ornegi()
    foto = QImage(60, 40, QImage.Format_RGB32)
    foto.fill(QColor("#336699"))
    t = C.QBuffer()
    t.open(C.QBuffer.WriteOnly)
    foto.save(t, "PNG")
    L = [o._replace(resim=bytes(t.data())) if o.resim else o for o in b.ogeler]
    w0, h0, K = tahtakatman.katmanlar(L, "#ffffff")
    # katmanlardan kurulan resim tahtadakiyle aynıdır
    x, y = birlestir(K, round(w0), round(h0)), C.resme(L, "#ffffff", 1)
    dizi = lambda im: np.frombuffer(im.convertToFormat(QImage.Format_RGB32).scaled(400, 300, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).constBits().asstring(400 * 300 * 4), np.uint8).astype(int)
    fark = np.abs(dizi(x) - dizi(y))
    assert fark.mean() < 1 and (fark > 90).mean() < 0.002, (fark.mean(), (fark > 90).mean())
    assert {k.yazi["metin"] for k in K if k.yazi} >= {"Fikir", "Beğendik\nmi?", "Not: ışığı, gölgeyi ve şekli", "önce kâğıtta dene", "hayır"}
    assert sum(bool(k.im) for k in K) == 1 and all(k.vektor or k.yazi or k.im for k in K)
    kapali, kutu = (next(k for k in K if k.yazi and k.yazi["metin"] == "Kapalı"), next(k for k in K if k.aci == 15))
    assert kapali.grup == kutu.grup, "tahtadaki grup grup kalır"
    w, p, s = ac()
    p.adim(T.Belge(tuple(L)))
    p.gonder("cizim")
    c = w.cizim
    assert c.isVisible() and len(c.s.katmanlar) == len(K), "zemin yerine Tulpar'ın kendi arka planı"
    yazi = next(k for k in c.s.katmanlar if k.yazi and k.yazi["metin"] == "Fikir")
    dolgu = next(k for k in c.s.katmanlar if k.ad == "Elips dolgusu")
    assert yazi.grup == dolgu.grup > 0 and dolgu.vektor["cizgi"] == "#f8dd9e"
    w.bolume_git(8)
    p.zemin.secildi.emit("#22252b")
    p.gonder("sayfa")
    assert w.sayfa.isVisible() and [k.vektor["dolgu"] for k in w.sayfa.s.katmanlar if k.ad == "Tahta zemini"] == ["#22252b"], "açık çizgiler beyaz kâğıtta kaybolmasın"
    w.bolume_git(8)
    gelen, eski = [], tahtakatman.EN_COK_KATMAN
    tahtakatman.EN_COK_KATMAN = 5
    p.resim_gonderildi.connect(lambda *a: gelen.append(a[0]))
    p.gonder("cizim")
    tahtakatman.EN_COK_KATMAN = eski
    assert gelen == ["cizim"] and w.cizim.s.katmanlar[-1].im
    for x in (w.cizim, w.sayfa):
        x.kayitli = x.sira
    kapat(w, p)


def test_obur_modullerden():
    w, p, s = ac()
    im = QImage(3000, 1500, QImage.Format_ARGB32_Premultiplied)
    im.fill(QColor("#336699"))
    w._resim_geldi("tahta", im, "foto")
    o = p.b.ogeler[0]
    assert (o.tur, o.w, o.h) == ("resim", 600, 300) and o.resim[:2] == b"\xff\xd8" and C._resim(o.resim).width() == 2400 and s.secim == {o.id}
    w._resim_geldi("tahta", im, "foto")
    assert T.orta(p.b.ogeler[1]) != T.orta(p.b.ogeler[0])
    # Tulpar'dan yalnız çizimin kendisi, saydam gelir
    w.bolume_git(2)
    c = w.cizim
    c.katman_ekle(c.ornek_sekil())
    c.e_gonderler["tahta"].trigger()
    o = p.b.ogeler[2]
    r = C._resim(o.resim)
    assert p.isVisible() and r.width() == r.height() < 700 and r.pixelColor(0, 0).alpha() == 0 and r.pixelColor(r.width() // 2, r.height() // 2).alpha() == 255
    c.s.katmanlar[-1].gorunur = False
    c._resim_gonder("tahta")
    assert len(p.b.ogeler) == 3, "boş çizim gönderilmez"
    for i in (1, 3, 5, 6, 7):
        assert "tahta" in w._modul(i).e_gonderler, i
    c.kayitli = c.sira
    kapat(w, p)


def test_disa_aktarma(d):
    w, p, s = ac()
    p.disa_aktar()  # boş tahtada pencere açılmaz
    p.adim(ornek())
    s.sigdir()
    p.aktar(d / "a.png", 2)
    p.aktar(d / "a.svg")
    p.aktar(d / "saydam.png", 1, False)
    im, saydam = QImage(str(d / "a.png")), QImage(str(d / "saydam.png"))
    assert abs(im.width() - 2 * saydam.width()) <= 1 and saydam.pixelColor(0, 0).alpha() == 0 and im.pixelColor(0, 0) == QColor("#ffffff")
    # SVG ile PNG aynı görünür
    r = QSvgRenderer(QByteArray((d / "a.svg").read_bytes()))
    assert r.isValid()
    v = QImage(im.size(), QImage.Format_RGB32)
    v.fill(Qt.white)
    c = QPainter(v)
    c.setRenderHint(QPainter.Antialiasing)
    r.render(c)
    c.end()
    dizi = lambda x: np.frombuffer(x.convertToFormat(QImage.Format_RGB32).scaled(200, 140, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).constBits().asstring(200 * 140 * 4), np.uint8)
    fark = np.abs(dizi(im).astype(int) - dizi(v)).mean()
    assert fark < 4, fark
    p.aktar(d / "a.excalidraw")
    assert len(T.excalidraw_oku((d / "a.excalidraw").read_bytes())[0].ogeler) == len(p.b.ogeler)
    # kaydet, aç
    p.proje = str(d / "a.tht")
    assert p.kaydet() and not p.kaydedilmemis()
    b = p.b
    w.dosya_ac(d / "a.tht")
    assert p.b == b and p.b is not b and p.ad == "a.tht"
    (d / "x.excalidraw").write_text(json.dumps(EXCALIDRAW), "utf-8")
    w.dosya_ac(d / "x.excalidraw")
    assert len(p.b.ogeler) == 5 and p.kaydedilmemis() and p.proje is None and p.ad == "x"
    p.kayitli = p.b
    hatalar = []
    eski, QMessageBox.warning = QMessageBox.warning, lambda *a: hatalar.append(a[2])
    (d / "bozuk.tht").write_bytes(b"{}")
    w.dosya_ac(d / "bozuk.tht")
    QMessageBox.warning = eski
    assert len(hatalar) == 1 and len(p.b.ogeler) == 5
    # resim
    n = len(p.b.ogeler)
    foto = QImage(3000, 1500, QImage.Format_RGB32)
    foto.fill(QColor("#336699"))
    foto.save(str(d / "foto.png"))
    p.resim_koy((d / "foto.png").read_bytes())
    o = p.b.ogeler[n]
    assert (o.w, o.h) == (600, 300) and C._resim(o.resim).width() == 2400 and T.oku(T.yaz(p.b)) == p.b
    # Gönder: koyu olmayan tahta sayfaya saydam gider
    gelen = []
    p.resim_gonderildi.connect(lambda *a: gelen.append(a))
    p.gonder("tasarim")
    assert gelen[0][0] == "tasarim" and gelen[0][1].pixelColor(0, 0).alpha() == 0 and w.tasarim.isVisible()
    w.tasarim.kayitli = w.tasarim.sira  # kapanırken sormasın
    w.bolume_git(8)
    # ara kayıt
    p.kurtarma = d / "k.tht"
    p.kurtarma.write_bytes(T.yaz(b))
    p.kurtar()
    assert p.b == b and p.kaydedilmemis()
    p.kurtarma = None
    kapat(w, p)


SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400"><defs><linearGradient id="g"><stop offset="0" stop-color="#f00"/><stop offset="1" stop-color="#00f"/></linearGradient></defs>
<rect x="20" y="20" width="100" height="60" fill="#ffcc00" stroke="#112233" stroke-width="4"/><circle cx="220" cy="60" r="40" fill="none" stroke="#0000ff" stroke-width="3" stroke-dasharray="9 9"/>
<g id="b"><path d="M20 200 L100 150 L180 200" fill="none" stroke="#008800" stroke-width="5"/><path d="M300 150 C350 100 400 200 450 150 Z" fill="#aa00aa"/></g>
<rect x="300" y="20" width="80" height="60" transform="rotate(30 340 50)" fill="#00aaaa"/><rect x="450" y="20" width="100" height="60" fill="url(#g)"/>
<path d="M20 250h100v100h-100z M45 275v50h50v-50z" fill="#333333"/><text x="300" y="300" font-size="40" font-family="serif" fill="#cc0000">Merhaba</text></svg>"""


def test_svg_ac(d):
    w, p, s = ac()
    (d / "a.svg").write_text(SVG, encoding="utf-8")
    p.proje_yukle(d / "a.svg")
    L = p.b.ogeler
    assert [o.tur for o in L] == ["kutu", "elips", "cizgi", "cizgi", "kutu", "resim", "resim", "yazi"], [o.tur for o in L]
    k, e = L[0], L[1]
    assert [round(v, 2) for v in (k.x, k.y, k.w, k.h, k.kalinlik, k.aci)] == [20, 20, 100, 60, 4, 0] and (k.dolgu, k.cizgi) == ("#ffcc00", "#112233") and e.stil == "kesik" and abs(e.w - 80) < 0.1
    assert L[2].grup == L[3].grup != 0 and T.kapali(L[3]) and abs(L[4].aci - 30) < 0.01 and L[7].metin == "Merhaba" and L[7].tip == "kitap"
    # tahtada çizilen, SVG'nin kendisine benzer
    r = QSvgRenderer(QByteArray(SVG.encode()))
    a, b = QImage(600, 230, QImage.Format_RGB32), C.resme(L, "#ffffff", 1, QRectF(0, 0, 600, 230)).convertToFormat(QImage.Format_RGB32)
    a.fill(Qt.white)
    c = QPainter(a)
    r.render(c, QRectF(0, 0, 600, 400))
    c.end()
    x, y = (np.frombuffer(i.constBits().asstring(i.sizeInBytes()), np.uint8).astype(int) for i in (a, b))
    assert np.abs(x - y).mean() < 2.5, np.abs(x - y).mean()
    s.sigdir()
    QTest.qWait(50)
    if cikti:
        p.grab().save(str(cikti / "tahta-svg.png"))
    n = len(L)
    p.svg_koy(SVG.encode())
    assert len(p.b.ogeler) == 2 * n and len(s.secim) == n and len({o.grup for o in s.secililer()}) == 1
    p.git(-1)
    assert len(p.b.ogeler) == n
    kapat(w, p)


def test_pdf_aktar(d):
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=0, y=0, dolgu="#ff0000", doku="duz"), O(2, "cerceve", 500, 0, 400, 300, metin="B"), O(3, x=600, y=100, dolgu="#0000ff", doku="duz"),
                    O(4, "cerceve", 0, 10, 300, 200, metin="A"), O(5, "yazi", 20, 100, 100, 30, metin="Yazı"))))
    p.aktar(d / "tek.pdf")
    p.aktar(d / "cok.pdf", cerceveler=True)
    with pdfium.PdfDocument(d / "tek.pdf") as a, pdfium.PdfDocument(d / "cok.pdf") as b:
        assert len(a) == 1 and len(b) == 2 and [round(x / 0.75) for x in b[0].get_size()] == [300, 200] and [round(x / 0.75) for x in b[1].get_size()] == [400, 300]
        im = b[1].render(scale=1 / 0.75).to_pil().convert("RGB")
        r, g, m = im.getpixel((150, 130))
        assert m > 200 and r < 60 and im.getpixel((20, 20)) == (255, 255, 255)
    f = C.AktarPenceresi(p, p.b, frozenset({1}))
    assert f.secili.isEnabled() and not f.sayfa.isEnabled()
    f.tur.setCurrentIndex(f.tur.findData("pdf"))
    assert f.sayfa.isEnabled() and f.sayfa.isChecked() and not f.secili.isEnabled()
    kapat(w, p)


def test_oge_listesi():
    w, p, s = ac()
    p.adim(T.Belge((O(1, x=0, metin="Bir"), O(2, "elips", 3000, 0), O(3, x=300, kilitli=True))))
    L = p.liste
    assert [L.item(i).text() for i in range(L.count())] == ["Kutu (kilitli)", "Elips", "Bir"]
    L.setCurrentRow(1)
    assert s.secim == {2} and s.rect().contains(s.ekranda((3050, 30)).toPoint())  # listeden seçilen görünür olur
    s.sec((1,))
    assert [i.text() for i in L.selectedItems()] == ["Bir"]
    L.model().moveRow(QModelIndex(), 2, QModelIndex(), 0)
    QTest.qWait(20)
    assert [o.id for o in p.b.ogeler] == [2, 3, 1] and L.item(0).text() == "Bir"
    p.git(-1)
    assert [o.id for o in p.b.ogeler] == [1, 2, 3] and L.item(0).text() == "Kutu (kilitli)"
    p.e_liste.trigger()
    assert not p.liste_kart.isVisibleTo(p.panel)
    p.e_liste.trigger()
    assert p.liste_kart.isVisibleTo(p.panel)
    p.adim(T.Belge())
    assert not p.liste_kart.isVisibleTo(p.panel), "boş liste yer kaplamaz"
    kapat(w, p)


def test_kalabalik():
    """Bin öğelik tahtada tek şekli sürüklemek akıcı kalır: duranlar hazır resimden gelir."""
    w, p, s = ac()
    p.adim(T.Belge(tuple(O(i + 1, T.SEKILLER[i % 3], (i % 40) * 130, i // 40 * 90, dolgu="#f8dd9e", tohum=i, metin=f"Öğe {i}") for i in range(1000))))
    s.sigdir()
    s.repaint()
    a = s.ekranda((50, 30))
    fare(s, QEvent.MouseButtonPress, a)
    sureler = []
    for i in range(1, 12):
        t = time.perf_counter()
        fare(s, QEvent.MouseMove, a + QPointF(i * 6, i * 6))
        s.repaint()
        sureler.append(time.perf_counter() - t)
    fare(s, QEvent.MouseButtonRelease, a + QPointF(66, 66))
    orta = sorted(sureler)[5]
    print(f"   bin öğede sürükleme karesi {orta * 1000:.0f} ms")
    assert orta < 0.1, sureler

    def olc(f):
        L = []
        for i in range(1, 6):
            f(i)
            t = time.perf_counter()
            s.repaint()
            L.append((time.perf_counter() - t) * 1000)
        return sorted(L)[2]

    fare(s, QEvent.MouseButtonPress, a, Qt.MiddleButton)
    kayan = olc(lambda i: fare(s, QEvent.MouseMove, a + QPointF(i * 9, i * 5), Qt.MiddleButton))
    fare(s, QEvent.MouseButtonRelease, a, Qt.MiddleButton)
    bastan = olc(lambda i: setattr(s, "_arka", (None, None)))
    tek = olc(lambda i: p.adim(p.b._replace(ogeler=(p.b.ogeler[0]._replace(x=float(i * 7)),) + p.b.ogeler[1:])))
    s._sure = 1
    yakin = olc(lambda i: s.yakinlas(1.05))
    print(f"   bin öğe (ms): baştan {bastan:.0f}, gezinirken {kayan:.0f}, bir öğe değişince {tek:.0f}, yakınlaşırken {yakin:.0f}")
    kapat(w, p)


def test_hazir_resim():
    """Kaydırınca ve birkaç öğe değişince yalnız eksik yerler çizilir; sonuç baştan çizilmişle aynıdır."""
    w, p, s = ac()
    R = random.Random(4)
    L = [O(i + 1, tur, (i % 12) * 140, i // 12 * 110, aci=0.4 * (i % 5), kalinlik=(1, 4, 12, 40)[i % 4], dolgu="#f8dd9e" if i % 2 else "", tohum=i, opaklik=1 - 0.2 * (i % 3), metin=f"Öğe {i}" if i % 3 else "")
         for i, tur in enumerate(T.SEKILLER * 9)][:90]
    L += [ok(100 + i, (i * 90, 40 * i), (i * 90 + 240, 40 * i - 160), kalinlik=(2, 12)[i % 2], metin="uzun bir ok yazısı" if i % 2 else "") for i in range(12)]
    p.adim(T.Belge(tuple(L)))
    s.n, s.kay = 0.7, QPointF(-20.3, -11.7)
    s.repaint()
    en_cok = 0

    def goruntu():
        s.grab()
        return dizi(s._arka[0].toImage()) if not s._netles.isActive() else dizi(s.grab().toImage())

    def dizi(im):
        im = im.convertToFormat(QImage.Format_RGB32)
        return np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), im.width(), 4)[..., :3].astype(int)

    yer = QPointF(600, 400)
    for tur in range(40):
        q = yer + QPointF(R.randint(-260, 260), R.randint(-200, 200))
        if tur % 4 == 3:  # iki öğe değişir, biri silinir, biri eklenir
            O_ = list(p.b.ogeler)
            for _ in range(2):
                i = R.randrange(len(O_))
                O_[i] = O_[i]._replace(x=O_[i].x + R.randint(-90, 90), y=O_[i].y + 31, dolgu="#e03131")
            O_.pop(R.randrange(len(O_)))
            O_.append(O(500 + tur, "kutu", R.randint(0, 900), R.randint(0, 600), dolgu="#a5d8ff", tohum=tur))
            p.adim(p.b._replace(ogeler=tuple(O_)))
        elif tur % 9 == 8:  # sıra değişir
            p.adim(p.b._replace(ogeler=p.b.ogeler[1:] + p.b.ogeler[:1]))
        else:
            fare(s, QEvent.MouseButtonPress, yer, Qt.MiddleButton)
            fare(s, QEvent.MouseMove, q, Qt.MiddleButton)
            fare(s, QEvent.MouseButtonRelease, q, Qt.MiddleButton)
        yeni = goruntu()
        arka, s._arka = s._arka, (None, None)
        tam, s._arka = goruntu(), arka  # hazır resim adımlar boyunca birikerek sürsün
        # Qt ekranın kenarında kesilen ince çizgiyi biraz farklı çizer: kenarın dışına taşan geniş resim de doğru sayılır
        oran, pay = s.devicePixelRatioF(), 300
        genis = QPixmap(arka[0].size() + QSize(2 * pay, 2 * pay))
        s._parca_ciz(genis, QPointF(-pay, -pay), p.b.ogeler, oran)
        genis = dizi(genis.toImage())[pay:-pay, pay:-pay]
        fark = np.minimum(np.abs(yeni - tam).max(2), np.abs(yeni - genis).max(2))[16:-16, 16:-16]
        assert fark.max() <= 8, (tur, int(fark.max()), int((fark > 8).sum()), np.argwhere(fark > 8)[:4].tolist())
        en_cok = max(en_cok, int(fark.max()))
    print("   en çok renk farkı", en_cok)
    s._sure = 1  # yavaş bir bilgisayar gibi: yakınlaşırken eski resim büyür, durunca netleşir
    goruntu()
    s.yakinlas(1.3)
    kaba = goruntu()
    QTest.qWait(250)
    net = goruntu()
    s._arka = None, None
    assert np.abs(net - goruntu()).max() <= 8 and 0 < np.abs(kaba - net).mean() < 12, np.abs(kaba - net).mean()
    kapat(w, p)


def test_sunum():
    w, p, s = ac()
    p.yeni()
    assert not p.sunum_d.isVisibleTo(p)
    kirmizi = O(1, "kutu", 300, 100, 100, 100, cizgi="#ff0000", dolgu="#ff0000", doku="duz", puruz=0)
    p.adim(T.Belge((kirmizi,)))
    L, no = p._slaytlar()
    assert len(L) == 1 and no == 0, "çerçeve yoksa tahtanın tamamı gösterilir"
    p.adim(T.Belge((O(2, "cerceve", 600, 0, 200, 100), O(3, "cerceve", 0, 10, 400, 300), kirmizi)))
    assert p.sunum_d.isVisibleTo(p)
    s.sec((2,))
    L, no = p._slaytlar()
    assert [r.x() for *_, r in L] == [0, 600] and no == 1 and [o.id for o in L[0][0]] == [1]
    d = tahtasunum.Sunum(p, L, C.oge_ciz, 0)
    d.resize(800, 800)
    im = d.grab().toImage()
    k = im.width() / 800
    assert im.pixelColor(int(700 * k), int(400 * k)).name() == "#ff0000" and im.pixelColor(int(400 * k), int(50 * k)).name() == tahtasunum.ARKA
    M, B, R = QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.MouseButtonRelease
    fare(d, B, QPointF(200, 400))
    fare(d, M, QPointF(260, 400))
    fare(d, M, QPointF(320, 420))
    fare(d, R, QPointF(320, 420))
    assert d.no == 0 and len(d.iz) == 3 and d.saat.isActive(), "çizince lazer izi kalır, slayt değişmez"
    assert d.grab().toImage().pixelColor(int(230 * k), int(400 * k)).red() > 200
    d.iz = [(q, t - 5, x) for q, t, x in d.iz]
    d._sil()
    assert not d.iz and not d.saat.isActive(), "iz kaybolur"
    fare(d, B, QPointF(200, 400))
    fare(d, R, QPointF(200, 400))
    assert d.no == 1
    for tus, sira in ((Qt.Key_Right, 1), (Qt.Key_Left, 0), (Qt.Key_Left, 0), (Qt.Key_End, 1), (Qt.Key_Home, 0), (Qt.Key_Space, 1)):
        QTest.keyClick(d, tus)
        assert d.no == sira
    b = p.b
    QTimer.singleShot(200, lambda: QTest.keyClick(QApplication.activeModalWidget(), Qt.Key_Escape))
    p.e_sunum.trigger()
    assert p.b is b
    d.deleteLater()
    kapat(w, p)


def test_yazarken_son_hali():
    """Yazı yazılırken, bittiğinde duracağı yerde ve boyda görünür."""
    w, p, s = ac()
    M = "#ff00ff"

    def murekkep():
        im = s.grab().toImage().convertToFormat(QImage.Format_RGB32)
        d = np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), im.width(), 4).astype(int)
        y, x = np.nonzero((d[..., 2] > 200) & (d[..., 0] > 200) & (d[..., 1] < 110))
        assert len(x), "yazı görünmüyor"
        return [v / s.devicePixelRatioF() for v in (x.min(), y.min(), x.max(), y.max())]

    not_ = O(7, x=100, y=100, w=200, h=80, cizgi=M, metin="a", kagit=True)
    ogeler = [O(1, "yazi", 100, 100, metin="a", cizgi=M, boy=64.0, tip=t, hiza=h) for t in T.YAZI_TIPLERI for h in T.HIZALAR]
    ogeler += [O(2, "yazi", 100, 100, 260, metin="a", cizgi=M, sarma=260.0, hiza=h) for h in T.HIZALAR]
    ogeler += [O(3, t, 100, 100, 240, 160, metin="a", cizgi=M, boy=30.0, dikey=d) for t in C.ORAN for d in T.DIKEYLER] + [not_]
    ogeler += [ok(4, (100, 200), (500, 200), metin="a", cizgi=M), O(5, "cerceve", 100, 200, 300, 200, metin="a", cizgi=M)]
    for o in ogeler:
        for n in (0.7, 1.0, 1.3):
            p.adim(T.Belge((C.sigdir(o),)))
            s.resize(1100, 700)
            kay = QPointF(-450 if o.id == 1 and o.hiza != "sol" else -40, 0)
            s.kay = QPointF(kay)
            s.n = n
            s.yazmaya_basla(p.b.ogeler[0])
            k = s.yazan["kutu"]
            k.setPlainText("Değer" if o.tur == "cerceve" else "7 Değer\nşu uzunca ikinci satır")
            k.setCursorWidth(0)
            s.b = s.yazan["b1"] = T.Belge(tuple(x._replace(cizgi="#000000") for x in s.b.ogeler))  # yalnız yazı sayılsın
            canli = murekkep()
            s.b = s.yazan["b1"] = s.yazan["b0"]
            s.yazmayi_bitir()
            s.sec(())
            QTest.qWait(1)  # biten kutu kalksın
            r = C.yazi_yeri(p.b.ogeler[0])[1].translated(p.b.ogeler[0].x, p.b.ogeler[0].y)
            r = QRectF((r.topLeft() - kay) * n, r.size() * n)
            son = r.getCoords()
            pay = 8 + 0.03 * r.width()
            assert canli[0] > son[0] - pay and canli[2] < son[2] + pay and canli[1] > son[1] - pay and canli[3] < son[3] + pay, (o, n, canli, son)
            assert canli[2] - canli[0] > (son[2] - son[0]) * 0.85 and canli[3] - canli[1] > (son[3] - son[1]) * 0.5, (o, n, canli, son)
    p._arac("yazi")
    s.n = 3.0
    tikla(s, (200, 200))
    k = s.yazan["kutu"]
    QTest.keyClicks(k, "7 Deger")
    assert k.fontInfo().pixelSize() == round(s.stil["boy"] * 3) and k.fontInfo().family() == T.YAZI_TIPLERI["el"]
    s.yakinlas(0.5)
    assert k.fontInfo().pixelSize() == round(s.stil["boy"] * 1.5), "yakınlaşınca yazılan da ölçeklenir"
    kapat(w, p)


def test_yapiskan_not():
    w, p, s = ac()
    p.yeni()
    p._arac("not")
    assert p.p["dolgu"].isVisibleTo(p) and not p.p["kalinlik"].isVisibleTo(p)
    tikla(s, (300, 300))
    assert s.yazan and s.arac == "sec"
    k = s.yazan["kutu"]
    k.setPlainText("Uzun bir not yazıyorum, " * 12)
    assert s.oge(s.yazan["id"]).h > C.NOT_BOYU, "yazarken büyür"
    s.yazmayi_bitir()
    a, = p.b.ogeler
    assert a.kagit and (a.x, a.y, a.w) == (200, 200, C.NOT_BOYU) and a.h > C.NOT_BOYU and a.metin and a.dolgu == T.DOLGULAR[1]
    assert T.oku(T.yaz(p.b)) == p.b and len(T.cizim(a)) == 2
    p.git(-1)
    assert p.b.ogeler[0].metin == "" and p.b.ogeler[0].h == C.NOT_BOYU
    s.sec((a.id,))
    p.ayarla("dolgu", T.DOLGULAR[3])
    p.ayarla("dolgu", "")
    assert p.b.ogeler[0].dolgu == s.not_rengi == T.DOLGULAR[3] and s.stil["dolgu"] == "", "notun rengi öbür şekillere geçmez"
    QTest.keyClick(s, Qt.Key_Right, Qt.ControlModifier)
    assert s.yazan and len(p.b.ogeler) == 2
    s.yazan["kutu"].setPlainText("x")
    s.yazan["kutu"].setPlainText("")
    s.yazmayi_bitir()
    a, b = p.b.ogeler
    assert b.kagit and b.x == a.x + a.w + 20 and b.dolgu == a.dolgu and s.b == p.b
    p._arac("not")
    surukle(s, (700, 300), (800, 360))
    s.yazmayi_bitir()
    assert yakin((p.b.ogeler[2].w, p.b.ogeler[2].h), (100, 60), 7)
    p.sekil_degistir("elips")
    assert not p.b.ogeler[2].kagit
    kapat(w, p)


def test_baglanti():
    for x, y in (("ornek.com", "https://ornek.com"), (" http://a.b/c?d=1 ", "http://a.b/c?d=1"), ("a@b.com", "mailto:a@b.com"), ("localhost dosyası", ""), ("javascript:alert(1)", ""),
                 ("file:///c:/a.exe", ""), ("https://a.b\nc", ""), ("", "")):
        assert T.adres_yazilan(x) == y, x
    w, p, s = ac()
    p.yeni()
    p.adim(T.Belge((O(1, "kutu", 100, 100, 200, 100, metin="Plan"), O(2, "cerceve", 3000, 0, 400, 300, metin="Ayrıntı"), O(3, "kutu", 400, 100, 100, 100))))
    s.sec((1,))
    d = C.BaglantiPenceresi(p, p.b, s.oge(1))
    assert [d.yer.itemData(i) for i in range(d.yer.count())] == ["", "oge:2"] and d.sonuc() == ""
    d.adres.setText("yarım yamalak")
    d.accept()
    assert d.sonuc() is None and d.result() != d.Accepted
    d.adres.clear()
    d.yer.setCurrentIndex(1)
    adres = d.sonuc()
    d.deleteLater()
    p.adim(T.degistir(p.b, [s.oge(1)._replace(adres=adres)]))
    assert T.oku(T.yaz(p.b)) == p.b and C.adres_adi(p.b, adres) == "Tahtada: Ayrıntı"
    b, _ = T.ekle(p.b, p.b.ogeler)
    assert b.ogeler[3].adres == f"oge:{b.ogeler[4].id}", "birlikte kopyalanınca yeni öğeye bağlı olur"
    (o, m), = s.rozetler()
    fare(s, QEvent.MouseButtonPress, m)
    fare(s, QEvent.MouseButtonRelease, m)
    assert s.secim == {2} and s.rect().contains(s.ekranda((3200, 150)).toPoint()), "tıklayınca oraya gider"
    acilan, eski, soru = [], C.QDesktopServices.openUrl, C.QMessageBox.question
    try:
        C.QDesktopServices.openUrl = lambda u: acilan.append(u.toString())
        C.QMessageBox.question = lambda *a: C.QMessageBox.Yes
        with tempfile.TemporaryDirectory() as g:
            for ad in ("a.pdf", "a.exe"):
                Path(g, ad).write_bytes(b"x")
                p.adim(T.degistir(p.b, [s.oge(3)._replace(adres=f"dosya:{Path(g, ad)}")]))
                p.baglantiya_git(3)
            p.adim(T.degistir(p.b, [s.oge(3)._replace(adres="https://ornek.com")]))
            p.baglantiya_git(3)
            assert acilan[0].endswith("/a.pdf") and acilan[1].endswith(Path(g).name) and acilan[2] == "https://ornek.com", acilan
            C.QMessageBox.question = lambda *a: C.QMessageBox.No
            p.adim(T.degistir(p.b, [s.oge(3)._replace(adres=f"dosya:{Path(g, 'a.pdf')}")]))
            p.baglantiya_git(3)
            assert len(acilan) == 3, "sormadan dosya açılmaz"
    finally:
        C.QDesktopServices.openUrl, C.QMessageBox.question = eski, soru
    kapat(w, p)


def test_kucuk_harita():
    w, p, s = ac()
    p.resize(1500, 950)
    p.show()
    p.yeni()
    QTest.qWait(80)
    h = p.harita
    s.n, s.kay = 1.0, QPointF(0, 0)
    p.adim(T.Belge((O(1, "kutu", 100, 100, 200, 100),)))
    h._yenile()
    assert not h.isVisibleTo(s), "her şey ekrandaysa harita çıkmaz"
    p.adim(T.Belge((*p.b.ogeler, O(2, "kutu", 5000, 3000, 400, 300, dolgu="#ff0000", doku="duz", puruz=0))))
    h._yenile()
    assert h.isVisibleTo(s) and s.rect().contains(h.geometry())
    k, a = h._olcu()
    q = (QPointF(5200, 3150) - a) * k
    im, d = h.grab().toImage(), h.grab().width() / h.width()
    assert im.pixelColor(int(q.x() * d), int(q.y() * d)).name() == "#ff0000"
    b = p.b
    fare(h, QEvent.MouseButtonPress, q)
    assert yakin(s.tahtada(QPointF(s.width() / 2, s.height() / 2)), (5200, 3150), 1), "tıklanan yer ortaya gelir"
    fare(h, QEvent.MouseButtonRelease, q)
    assert p.b is b and not h.basili
    p.e_harita.trigger()
    assert not h.isVisibleTo(s)
    p.belge_birak()
    h._yenile()
    kapat(w, p)


def test_serbest_secim():
    w, p, s = ac()
    p.yeni()
    p.adim(T.Belge((O(1, "kutu", 100, 100, 80, 80), O(2, "elips", 200, 100, 80, 80), ok(3, (110, 300), (260, 300)), O(4, "kutu", 100, 200, 80, 60, kilitli=True),
                    O(5, "cerceve", 90, 90, 600, 400), O(6, "kutu", 500, 100, 80, 80))))
    p._arac("kement")
    assert s.arac == "kement" and not s.secim
    b = p.b
    surukle(s, (90, 90), (290, 90), (240, 330), (90, 330), (90, 95))
    assert s.secim == {1, 2, 3} and s.arac == "sec" and p.b is b, "kilitli, dışarıdaki ve çevresi tam dönülmeyen çerçeve seçilmez"
    p._arac("kement")
    assert s.secim == {1, 2, 3}
    surukle(s, (490, 90), (590, 90), (590, 190), (490, 190), tuslar=Qt.ShiftModifier)
    assert s.secim == {1, 2, 3, 6}
    p._arac("kement")
    tikla(s, (800, 500))
    assert not s.secim and s.arac == "kement", "boşa tıklamak seçimi bırakır, araç elde kalır"
    kapat(w, p)


def test_menuler():
    w, p, s = ac()
    p.yeni()
    m = p.oge_menu

    def satirlar(menu=m):
        """Menü açıkken görünenler."""
        menu.aboutToShow.emit()
        L = [e.text() for e in menu.actions() if e.isVisible() and not e.isSeparator()]
        menu.aboutToHide.emit()
        return L
    assert satirlar() == ["Önce bir öğe seç."]
    p.adim(T.Belge((O(1), O(2, "elips", 200), T.noktali(T.Oge(3, "kalem"), [(0, 200), (50, 260), (90, 210)]), O(4, x=400, kilitli=True))))
    assert satirlar() == ["Önce bir öğe seç.", "Bütün kilitleri aç"]
    s.sec((3,))
    L = satirlar()
    assert "Kalem izini şekle çevir" in L and "Sırala" in L and not {"Resmi kırp", "Şekli değiştir", "Hizala ve dağıt", "Grupla", "Grubu çöz", "Biçimi yapıştır", "Önce bir öğe seç."} & set(L), L
    assert all(e.isVisible() for e in m.actions()) and p.e_oge_yok not in m.actions(), "kapanınca kısayollar ve komut arama hepsini görür"
    s.sec((1, 2))
    L = satirlar()
    assert {"Şekli değiştir", "Hizala ve dağıt", "Grupla"} <= set(L) and "Kalem izini şekle çevir" not in L, L
    p.e_grupla.trigger()
    L = satirlar()
    assert "Grubu çöz" in L and "Grupla" not in L, L
    s.sec((4,))
    assert satirlar() == ["Sırala", "Kilidi aç", "Bütün kilitleri aç", "Biçimi kopyala"], satirlar()
    # menü açıkken gizlenen satırın durumu değişirse kapanınca doğru gelir
    m.aboutToShow.emit()
    s.sec((3,))
    m.aboutToHide.emit()
    assert p.e_sekle.isEnabled() and not p.e_kirp.isEnabled()
    # eski menü yerine yazılmış kısayol taşınan komutta da geçerli
    p._ini(p.KISAYOL, {"Düzen/Grupla": "Ctrl+Alt+G"})
    for k, t in p.ilk_kisayol.items():
        p.komutlar[k].setShortcut(t)
    p._kisayol_kur()
    assert p.komutlar["Öğe/Grupla"].shortcut().toString() == "Ctrl+Alt+G"
    p._ini(p.KISAYOL, {})
    p.kisayollari_sifirla()
    adlar = {k.split("/", 1)[1] for k in p.komutlar}
    assert {"Ayarlar", "Komut ara", "Resim ekle", "Tahtada ara", "Gerçek boy", "Sağ panel", "Seçimin üstünde araç çubuğu"} <= adlar
    for a in p.menuBar().actions():
        assert len(satirlar(a.menu())) <= 12, a.text()
    # sağ tık: pano işleri ve öğeye uyanlar
    p.s.sec((3,))
    p._sag_tik(s.ekranda((50, 260)).toPoint())
    g = next(x for x in p.findChildren(C.QMenu) if x.isVisible())
    L = [e.text() for e in g.actions() if not e.isSeparator()]
    assert L[:5] == ["Kes", "Kopyala", "Yapıştır", "Çoğalt", "Sil"] and "Sırala" in L and "Resmi kırp" not in L and len(L) == len(set(L)), L
    g.close()
    kapat(w, p)


def test_hazir_tahtalar():
    w, p, s = ac()
    p.yeni()
    assert p.hazirlar.isVisibleTo(p) and not any(b.icon().isNull() for b, _ in p.hazir_d) and len(p.hazir_menu.actions()) == len(tahtasekil.TAHTALAR) == 3
    for e, (ad, _, kur) in zip(p.hazir_menu.actions(), tahtasekil.TAHTALAR):
        eski = p.b
        e.trigger()
        yeni = p.b.ogeler[len(eski.ogeler):]
        assert p.b.ogeler[:len(eski.ogeler)] == eski.ogeler and len(yeni) == len(kur()) and not s.secim, ad
        assert len({o.id for o in p.b.ogeler}) == len(p.b.ogeler) and T.oku(T.yaz(p.b)) == p.b
        if eski.ogeler:
            assert T.kapsam(yeni)[0] > T.kapsam(eski.ogeler)[2], "dolu tahtada öbürlerinin sağına gelir"
        for o in yeni:
            assert o.tur != "kutu" or C.sigdir(o).h == o.h, f"{ad}: {o.metin} kutusuna sığmıyor"
        for c in (o for o in yeni if o.tur == "cerceve"):
            assert len(C.cerceve_ici(p.b, c)) == len(yeni) - 1, "her şey çerçevenin içinde"
        p.git(-1)
        assert p.b == eski, "tek adımda geri alınır"
        p.git(1)
    assert not p.hazirlar.isVisibleTo(p)
    dal = next(o for o in p.b.ogeler if o.metin == "Dal 1")
    bagli = [o for o in p.b.ogeler if T.cizgi_mi(o) and dal.id in (o.bas.id, o.son.id)]
    assert len(bagli) == 3 and [o for o in T.tasi(p.b, {dal.id}, 50, 80).ogeler if o in bagli] == [], "dal taşınınca çizgileri peşinden gelir"
    koyu = tahtasekil.tahta_kur(tahtasekil.TAHTALAR[0][2], "#1e2127")
    assert {o.cizgi for o in koyu} <= set(T.ACIKLAR) and {o.dolgu for o in koyu} <= {"", *T.KOYU_DOLGULAR}
    kapat(w, p)


def _el(K, sapma=4):
    """Köşelerden elle çizilmiş gibi dalgalanan iz."""
    L = [(a[0] + (b[0] - a[0]) * i / 20, a[1] + (b[1] - a[1]) * i / 20) for a, b in zip(K, K[1:]) for i in range(20)] + [K[-1]]
    return [(x + sapma * math.sin(i / 7), y + sapma * math.cos(i / 9)) for i, (x, y) in enumerate(L)]


def test_sekil_tanima():
    daire = [(200 + 80 * math.cos(i / 6), 200 + 74 * math.sin(i / 6)) for i in range(39)]
    for beklenen, L in (("elips", _el(daire, 1)), ("kutu", _el([(0, 0), (200, 6), (196, 110), (4, 104), (3, 8)])), ("baklava", _el([(100, 0), (200, 60), (100, 120), (0, 60), (96, 4)])),
                        ("ucgen", _el([(100, 0), (200, 150), (0, 150), (96, 6)])), ("cizgi", _el([(0, 0), (200, 90)])), ("ok", _el([(0, 0), (200, 0), (165, -28), (200, 0), (165, 28)], 2)),
                        (None, _el([(0, 0), (30, 90), (60, 0), (90, 90), (120, 0)])), (None, _el([(0, 0), (0, 120), (160, 120)])), (None, [(0, 0), (4, 4), (0, 6)]), (None, [(5, 5)] * 3)):
        x = tahtatani.tani(L)
        assert (x and x[0]) == beklenen, (beklenen, x)
    assert tahtatani.tani(_el(daire, 1))[1][2] == tahtatani.tani(_el(daire, 1))[1][3], "daireye benzeyen elips tam dairedir"


def test_sekli_duzelt():
    w, p, s = ac()
    p.yeni()
    p._arac("kalem")
    assert p.duzelt_ac.isVisibleTo(p) and not p.duzelt_ac.isChecked()
    kutu = _el([(100, 100), (260, 104), (256, 200), (102, 198), (102, 106)], 3)
    surukle(s, *kutu)
    assert p.b.ogeler[-1].tur == "kalem", "kapalıyken iz olduğu gibi kalır"
    p.s.sec((p.b.ogeler[-1].id,))
    p.e_sekle.trigger()
    a, = p.b.ogeler
    assert a.tur == "kutu" and abs(a.x - 100) < 12 and abs(a.w - 160) < 15 and a.puruz == 0
    p.s.sec(())
    p.e_duzelt.trigger()
    assert p.duzelt_ac.isChecked() and s.arac == "kalem"
    surukle(s, *_el([(500, 100), (660, 104), (656, 200), (502, 198), (502, 106)], 3))
    b = p.b.ogeler[-1]
    assert b.tur == "kutu" and s.arac == "kalem"
    surukle(s, *_el([(262, 150), (498, 150), (470, 130), (498, 150), (470, 170)], 1))
    o = p.b.ogeler[-1]
    assert o.tur == "ok" and o.bas.id == a.id and o.son.id == b.id and T.oku(T.yaz(p.b)) == p.b
    p.git(-1)
    assert p.b.ogeler[-1].tur == "kalem" and len(p.b.ogeler) == 3, "geri alınca elle çizilen iz döner"
    p.git(-1)
    assert len(p.b.ogeler) == 2
    surukle(s, *_el([(100, 400), (300, 400)], 1))  # başı ayrı çizilen ok
    assert p.b.ogeler[-1].tur == "cizgi"
    surukle(s, (275, 380), (300, 400), (275, 420))
    o = p.b.ogeler[-1]
    assert o.tur == "ok" and len(p.b.ogeler) == 3 and yakin(T.mutlak(o)[-1], (300, 400), 4)
    p._arac("kalem", True)
    assert not p.duzelt_ac.isVisibleTo(p)
    surukle(s, *kutu)
    assert p.b.ogeler[-1].tur == "kalem", "fosforlu kalem işaretler, şekle dönmez"
    kapat(w, p)


def test_kalem_halkasi():
    w, p, s = ac()
    p.yeni()
    h = lambda: next((x for x in s.findChildren(halka.Halka) if not x.kapaniyor), None)
    q = s.rect().center()
    p._arac("ok")
    surukle(s, (300, 300), (420, 300))
    assert s.arac == "sec" and len(p.b.ogeler) == 1
    fare(s, QEvent.MouseButtonPress, s.ekranda((360, 300)), tus=Qt.RightButton)
    assert not h(), "Seç aracında öğenin üstünde sağ tık menüsü kalır"
    fare(s, QEvent.MouseButtonPress, s.ekranda((360, 300)), tus=Qt.RightButton, tuslar=Qt.ControlModifier)
    assert h(), "Ctrl ile her yerde açılır"
    h().kapat(True)
    for arac in ("ok", "cizgi"):  # tıklaya tıklaya çizme sürerken de açılır
        p._arac(arac)
        tikla(s, (100, 500))
        assert s.is_["tur"] == "coklu"
        fare(s, QEvent.MouseButtonPress, s.ekranda((100, 400)), tus=Qt.RightButton)
        assert h() and not s.is_ and len(p.b.ogeler) == 1, arac
        h().kapat(True)
    for arac in (x[0] for x in C.ARACLAR if x):  # hangi araç olursa olsun boş yerde açılır
        p._arac(arac)
        fare(s, QEvent.MouseButtonPress, QPointF(200, 100), tus=Qt.RightButton)
        assert h(), arac
        h().kapat(True)
    p._arac("kalem")
    fare(s, QEvent.MouseButtonPress, q, tus=Qt.RightButton)
    x = h()
    fare(x, QEvent.MouseButtonRelease, q, tus=Qt.RightButton)
    assert h() is x and s.is_ is None, "yerinde bırakınca açık kalır"
    no = {d.ad: n for n, d, *_ in x._dilimler()}
    assert len(no) == 21 and all(x.bul(x.yeri(n)) == n for n in no.values()) and x.bul(x.o) == "orta"
    fare(x, QEvent.MouseButtonPress, x.yeri(no["Mavi"]))
    fare(x, QEvent.MouseButtonPress, x.yeri(no["Kalın"]))
    assert h() is x and s.stil["cizgi"] == T.KOYULAR[5] and s.stil["kalinlik"] == 4.0
    assert {d.ad for _, d, *_ in x._dilimler() if d.secili} == {"Kalem", "Mavi", "Kalın"}
    x.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, x.o + QPointF(x.R + 60, 0), Qt.NoButton, Qt.NoButton, Qt.NoModifier))
    assert not h(), "seçtikten sonra uzaklaşınca kapanır"
    surukle(s, (0, 0), (60, 40), (120, 10))
    o = p.b.ogeler[-1]
    assert o.tur == "kalem" and o.cizgi == T.KOYULAR[5] and o.kalinlik == 4.0
    # sağ tuşu bırakmadan sürüklemek; kenarda açılan halka tahtadan taşmaz
    fare(s, QEvent.MouseButtonPress, QPointF(3, 3), tus=Qt.RightButton)
    x = h()
    assert x.rect().contains(x.alan)
    fare(x, QEvent.MouseButtonRelease, x.yeri(no["Silgi"]), tus=Qt.RightButton)
    QTest.qWait(30)
    assert not h() and s.arac == "silgi" and p.e_arac["silgi"].isChecked()
    # fosforlu kalem: geniş, yarı saydam, ayarları kalemden ayrı
    p.kalem_halkasi(q)
    h().sec(no["Fosforlu"])
    QTest.qWait(30)
    assert s.arac == "kalem" and s.fosfor and p.e_arac["kalem"].isChecked() and p.baslik.text() == "Fosforlu kalem"
    p.kalem_halkasi(q)
    L = {d.ad: d for _, d, *_ in h()._dilimler()}
    assert L["Fosforlu"].secili and not L["Kalem"].secili and L["Sarı"].secili
    L["Pembe"].islev()
    h().kapat(True)
    surukle(s, (0, 100), (60, 140), (120, 110))
    o = p.b.ogeler[-1]
    assert (o.tur, o.cizgi, o.kalinlik, o.opaklik) == ("kalem", C.FOSFORLAR[2], 12.0, 0.4)
    p._zemin_sec("#22252b")  # kalemin rengi, elde fosforlu varken de zemine uyar
    p._arac("kalem")
    assert not s.fosfor and s.stil["cizgi"] == T.ACIKLAR[5] and s.stil["kalinlik"] == 4.0 and s.stil["opaklik"] == 1.0
    p._arac("kalem", True)
    assert s.stil["cizgi"] == C.FOSFORLAR[2]
    p._arac("ok")
    assert not s.fosfor and s.stil["opaklik"] == 1.0
    # klavye: tek harfli araç kısayolları halka açıkken çalışmaz
    p.kalem_halkasi(q)
    x = h()
    QTest.keyClick(x, Qt.Key_Right)
    QTest.keyClick(x, Qt.Key_Right)
    QTest.keyClick(x, Qt.Key_Right)
    assert x.uzerinde == (0, 2)
    QTest.keyClick(x, Qt.Key_Return)
    QTest.qWait(30)
    assert s.arac == "cizgi" and not h()
    p.kalem_halkasi(q)
    QTest.keyClick(h(), Qt.Key_Escape)
    assert not h() and s.arac == "cizgi"
    kapat(w, p)


def ekranlar(d):
    w, p, s = ac()
    p.showNormal()
    QTest.qWait(300)
    p.adim(ornek())
    s.sigdir()
    s.sec({3})
    QTest.qWait(300)
    p.grab().save(str(d / "tahta-cizim.png"))
    s.sec({1})
    x, y = T.orta(p.b.ogeler[0])
    fare(s, QEvent.MouseButtonPress, s.ekranda((x, y)))
    fare(s, QEvent.MouseMove, s.ekranda((x + 60, y + 30)))
    fare(s, QEvent.MouseMove, s.ekranda((x + 3, y + 41)))
    p.grab().save(str(d / "tahta-kilavuz.png"))
    fare(s, QEvent.MouseMove, s.ekranda((x, y)), tuslar=Qt.ControlModifier)
    fare(s, QEvent.MouseButtonRelease, s.ekranda((x, y)), tuslar=Qt.ControlModifier)
    p.e_sekiller.trigger()
    QTest.qWait(300)
    p.sekiller.grab().save(str(d / "tahta-sekiller.png"))
    p.sekiller.close()
    p.zemin.secildi.emit("#22252b")
    p.e_izgara.trigger()
    s.sec(())
    QTest.qWait(200)
    p.grab().save(str(d / "tahta-koyu.png"))
    p.kayitli = p.b
    p.yeni()
    p.egitim()
    p.acik_egitim.git(1)
    QTest.qWait(500)
    p.grab().save(str(d / "tahta-egitim.png"))
    p.acik_egitim.kapat()
    w.menu_goster()
    w.menu.resize(1280, 820)
    QTest.qWait(900)
    w.menu.grab().save(str(d / "tahta-menu.png"))
    kapat(w, p)


if __name__ == "__main__":
    faulthandler.dump_traceback_later(600, exit=True)  # takılırsa yeri görünsün
    sys.excepthook = lambda *a: (sys.__excepthook__(*a), os._exit(1))
    gecici = Path(tempfile.mkdtemp())
    uygulama.VERI = gecici / "veri"  # kullanıcının gerçek ayarlarına dokunma
    a = uygulama.uygulama()
    QMessageBox.warning = beklenmeyen_uyari
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if cikti:
        cikti.mkdir(parents=True, exist_ok=True)
    for ad, f in list(globals().items()):
        if ad.startswith("test_") and callable(f):
            f(gecici) if f.__code__.co_argcount else f()
            print("tamam", ad, flush=True)
    if cikti:
        ekranlar(cikti)
