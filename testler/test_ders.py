# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayzıt dersleri: her dersin yazısı kurulur, uygulaması gerçekten yapılır. Çalıştır: python testler/test_ders.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtTest import QTest

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import ders
import islem
import uygulama
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def cek(w, ad):
    if CIKTI:
        QTest.qWait(500)
        w.grab().save(str(CIKTI / f"{ad}.png"))


def main(d):
    uygulama.VERI = d / "veri"  # kullanıcının gerçek ayarlarına dokunma
    foto = d / "benim.jpg"
    cv2.imwrite(str(foto), np.full((400, 600, 3), 90, np.uint8))
    a = uygulama.uygulama()  # noqa: F841
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.setWindowState(Qt.WindowNoState)
    w.resize(1440, 900)
    w.show()
    w.konum_ac(foto)
    bekle(lambda: w.foto and w.yol == foto)
    w._yaz("pozlama", 0.4)

    w.egitim_ac(-2)
    p = w.ders_pencere
    p.setAttribute(Qt.WA_DontShowOnScreen)
    assert len({x.kod for x in p.dersler}) == len(p.dersler) == 7
    ayarlar = {k[0] for k in islem.KAYDIRICILAR} | {"egri"}
    for x in p.dersler:
        for parca in x.icerik:
            for oge in parca[1:-1] if parca[0] in ("karsi", "dagilim") else ():
                assert set(oge[1]) <= ayarlar, (x.kod, oge)

    def koy(k, v):
        return lambda: w.kaydiricilar[k]._yeni(v)

    def nokta(x, y):
        k = w.egri._kare()
        return QPoint(round(k.left() + x * k.width()), round(k.bottom() - y * k.height()))

    def egri_koy(x, y):
        return lambda: QTest.mouseClick(w.egri, Qt.LeftButton, pos=nokta(x, y))
    P, K, Y = w.e_patlama.trigger, w.e_bolme.trigger, w.e_once.trigger
    isler = {
        "ekran": {0: lambda: w.tuval.yakinlas(1), 1: lambda: w._arac("kirp"), 2: lambda: w._arac("el"),
                  3: lambda: next(b for b, _ in w.bolumler if b.text() == "Detay ve efekt").click()},
        "histogram": {1: koy("pozlama", 1.2), 2: P, 3: koy("pozlama", 2.8), 4: koy("pozlama", 1), 5: P},
        "guvenli": {0: koy("pozlama", 0.8), 1: koy("pozlama", 0), 2: w.e_geri.trigger, 3: w.gecmis_bolum.baslik.click, 4: w.yeni_kopya, 5: K},
        "pozlama": {0: koy("pozlama", 0.8), 1: koy("kontrast", 20), 2: koy("kontrast", 90), 3: koy("kontrast", 25), 4: Y},
        "golge": {0: koy("pozlama", 0.5), 1: koy("parlak", -60), 2: koy("golge", 45), 3: koy("kontrast", 12)},
        "uclar": {0: koy("pozlama", 0.5), 1: P, 2: koy("beyaz", 40), 3: koy("siyah", -20), 4: P},
        "egri": {0: koy("pozlama", 0.5), 1: egri_koy(0.75, 0.88), 2: egri_koy(0.25, 0.15),
                 3: lambda: QTest.mouseClick(w.egri, Qt.RightButton, pos=nokta(0.25, 0.15))}}
    for i, x in enumerate(p.dersler):
        p.sec(i)
        QTest.qWait(50)
        cek(p, f"ders_{i}")
        cek(p.kay.widget(), f"ders_{i}_tam")
        p.yap.click()
        assert not p.isVisible()
        bekle(lambda: getattr(w, "acik_egitim", None))
        e = w.acik_egitim
        for n in range(len(e.adimlar)):
            QTest.qWait(700 if x.kod == "guvenli" else 120)
            assert w.rect().contains(e.geometry()), (x.kod, n)
            hedef = e.perde.acik[0]
            if hedef.width() < w.width() / 2:  # hedef fotoğrafın kendisiyse kutu altına biner
                assert not e.geometry().intersects(hedef), (x.kod, n, "kutu hedefi kapatıyor")
            assert e.tamam == (n not in isler[x.kod]), (x.kod, n, e.adimlar[n][0])
            if n in isler[x.kod]:
                isler[x.kod][n]()
                bekle(lambda: e.tamam)
            cek(w, f"uygulama_{x.kod}_{n}")
            e.ileri.click()
        bekle(p.isVisible)
        assert x.kod in p.biten and w.acik_egitim is None
    assert p.durum.text() == "7 / 7 ders bitti"

    # atlanan ders bitmiş sayılmaz; pencere geri gelir
    p.biten.clear()
    p.sec(0)
    p.basla()
    bekle(lambda: w.acik_egitim)
    w.acik_egitim.atla.click()
    assert p.isVisible() and not p.biten

    # karşılaştırmanın çizgisi
    k = p.findChild(ders.Karsi) or (p.sec(3), p.findChild(ders.Karsi))[1]
    QTest.mousePress(k, Qt.LeftButton, pos=QPoint(k.width() // 4, 20))
    assert abs(k.yer - 0.25) < 0.01
    QTest.keyClick(k, Qt.Key_Right)
    assert abs(k.yer - 0.30) < 0.01

    # kapanınca kullanıcının fotoğrafına dönülür, ayarı yerindedir
    p.close()
    bekle(lambda: w.yol == foto and w.p["pozlama"] == 0.4)
    bekle(lambda: w.ders_pencere is None)
    w.dersler_ac()
    assert len(w.ders_pencere.biten) == 7, "biten dersler ayarlarda durmalı"
    print("tamam: dersler")
    sys.stdout.flush()
    __import__("os")._exit(0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        main(Path(d))
