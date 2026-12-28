# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayzıt dersleri: her dersin yazısı kurulur, uygulaması gerçekten yapılır. Çalıştır: python testler/test_ders.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QPoint, Qt, QTimer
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
    a = uygulama.uygulama()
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
    assert len({x.kod for x in p.dersler}) == len(p.dersler) == 27
    ayarlar = {k[0] for k in islem.KAYDIRICILAR} | {"egri", "kirp", "maskeler", "lekeler", "foto", "yakin"}
    for x in p.dersler:
        for parca in x.icerik:
            for oge in parca[1:-1] if parca[0] in ("karsi", "resimler", "dagilim") else ():
                assert set(oge[1]) <= ayarlar, (x.kod, oge)

    def koy(k, v):
        return lambda: w.kaydiricilar[k]._yeni(v)

    def nokta(x, y):
        k = w.egri._kare()
        return QPoint(round(k.left() + x * k.width()), round(k.bottom() - y * k.height()))

    def egri_koy(x, y):
        return lambda: QTest.mouseClick(w.egri, Qt.LeftButton, pos=nokta(x, y))

    def tikla(x, y):
        """Fotoğrafın üstünde bir yere; x, y: kaynak görüntünün 0..1 oranı."""
        def f():
            h, w_ = w.foto["orta"].shape[:2]
            n = w.tuval.ekrana((x * w_ / max(h, w_), y * h / max(h, w_)))
            QTest.mouseClick(w.tuval, Qt.LeftButton, pos=n.toPoint())
        return f

    def maske(k, v):
        return lambda: w.maske_kaydirici[k]._yeni(v)

    def teker(b, t, m):
        return lambda: w._teker(b, t, m)

    def firca():
        w.maske_ekle("firca")
        h = w.tuval.ekrana((0.58, 0.235)).toPoint()
        QTest.mousePress(w.tuval, Qt.LeftButton, pos=h)
        QTest.mouseRelease(w.tuval, Qt.LeftButton, pos=h)

    def renk_maskesi():
        w.maske_dugme["renk"].click()
        tikla(0.2, 0.6)()

    def sirala(*isler_):
        return lambda: [f() for f in isler_]

    def oran():
        w.oran.setCurrentIndex(w.oran.findText("4:5 dikey"))
        w.oran.activated.emit(w.oran.currentIndex())

    def lekeler():
        for n in ([0.2, 0.3625], [0.2401, 0.4724], [0.3422, 0.2422]):
            w._leke_ekle([n])

    def hazir():
        w.hazir_liste.itemClicked.emit(next(o for o in map(w.hazir_liste.item, range(w.hazir_liste.count())) if o.text() == "Sıcak akşam"))

    def aktar():
        QTimer.singleShot(900, lambda: a.activeModalWidget().reject())
        w.disa_aktar()

    def baska():
        w._gez(1 if w.serit.currentRow() == 0 else -1)
        bekle(lambda: w.yol == w.istenen)
    kirp = w.perspektif["dikey_p"]
    P, K, Y = w.e_patlama.trigger, w.e_bolme.trigger, w.e_once.trigger
    isler = {
        "ekran": {0: lambda: w.tuval.yakinlas(1), 1: lambda: w._arac("kirp"), 2: lambda: w._arac("el"),
                  3: lambda: next(b for b, _ in w.bolumler if b.text() == "Detay ve efekt").click()},
        "histogram": {1: koy("pozlama", 1.2), 2: P, 3: koy("pozlama", 2.8), 4: koy("pozlama", 0.3), 5: P},
        "guvenli": {0: koy("pozlama", 0.8), 1: koy("pozlama", 0), 2: w.e_geri.trigger, 3: w.gecmis_bolum.baslik.click, 4: w.yeni_kopya, 5: K},
        "pozlama": {0: koy("pozlama", 0.8), 1: koy("kontrast", 20), 2: koy("kontrast", 90), 3: koy("kontrast", 25), 4: Y},
        "golge": {0: koy("pozlama", 0.5), 1: koy("parlak", -60), 2: koy("golge", 45), 3: koy("kontrast", 12)},
        "uclar": {0: koy("parlak", -40), 1: P, 2: koy("beyaz", 40), 3: koy("siyah", -20), 4: P},
        "egri": {0: koy("pozlama", 0.5), 1: egri_koy(0.75, 0.88), 2: egri_koy(0.25, 0.15),
                 3: lambda: QTest.mouseClick(w.egri, Qt.RightButton, pos=nokta(0.25, 0.15))},
        "beyaz": {0: lambda: w._arac("beyaz"), 1: tikla(0.2, 0.75), 2: koy("sicaklik", 10), 3: Y},
        "canlilik": {0: koy("doygunluk", 75), 1: koy("doygunluk", 0), 2: koy("canlilik", 35), 3: koy("doygunluk", -20), 4: Y},
        "hsl": {0: koy("pozlama", 0.4), 1: koy("hsl_d4", 40), 2: koy("hsl_p4", 30), 3: sirala(w.nokta_renk.click, tikla(0.45, 0.17)),
                4: lambda: w.nokta_kaydirici["doygunluk"]._yeni(40), 5: Y},
        "renklendirme": {0: koy("pozlama", 0.5), 1: teker("golge", 225, 30), 2: teker("parlak", 38, 30), 3: koy("rb_denge", 15), 4: Y},
        "kirpma": {0: lambda: w._arac("kirp"), 1: oran, 2: lambda: w._kirp_yaz("kutu", [0.36, 0.0, 0.76, 0.75]), 3: lambda: w._arac("el")},
        "ufuk": {0: lambda: w.aci._yeni(5), 1: lambda: w.aci._yeni(0), 2: lambda: kirp._yeni(80), 4: Y},
        "leke": {0: lambda: w._arac("leke"), 1: lambda: w.tuval.yakinlas(1), 3: lekeler, 4: lambda: w.tuval.yakinlas(None)},
        "objektif": {0: koy("bozulma", -40), 1: koy("bozulma", 40), 2: koy("bozulma", 0), 3: lambda: w.tuval.yakinlas(1)},
        "degrade": {0: koy("pozlama", 0.8), 1: w.maske_dugme["dogrusal"].click, 2: maske("pozlama", -0.8), 3: w.maske_dugme["dairesel"].click,
                    4: maske("pozlama", 0.6), 5: Y},
        "yapayzeka": {0: w.maske_dugme["Konu"].click, 1: maske("pozlama", 0.5), 2: w.maske_dugme["Gökyüzü"].click, 3: maske("parlak", -60), 4: Y},
        "firca": {0: renk_maskesi, 1: maske("ton_kay", 120), 2: lambda: w.tolerans._yeni(10), 3: firca, 4: maske("pozlama", 0.5), 5: w.maske_dugme["parlaklik"].click, 6: Y},
        "birlestir": {0: w.maske_dugme["Gökyüzü"].click, 1: lambda: w.maske_ekle("dogrusal", "kesis"), 2: maske("pozlama", -0.8), 3: w.e_maske_gizle.trigger},
        "keskinlik": {0: lambda: w.tuval.yakinlas(1), 1: koy("keskinlik", 100), 2: koy("keskinlik", 45), 3: koy("kes_maske", 50), 4: Y},
        "grenazalt": {0: koy("pozlama", 1.2), 1: lambda: w.tuval.yakinlas(1), 2: koy("renk_gren", 60), 3: koy("gren_azalt", 40), 4: koy("keskinlik", 30)},
        "sis": {0: koy("sis", 40), 1: koy("sis", -40), 2: koy("sis", 15), 3: koy("netlik", 30), 4: Y},
        "vinyet": {0: koy("vinyet", -80), 1: koy("vinyet", -25), 2: koy("doygunluk", -100), 3: koy("gren", 40), 4: Y},
        "ayikla": {1: lambda: w._isaret_ver("bayrak", 1), 2: lambda: w._isaret_ver("yildiz", 4), 3: baska, 4: lambda: w._isaret_ver("bayrak", -1),
                   5: lambda: w._suz("bayrak", {1}), 6: lambda: w._suz("bayrak", None)},
        "kopyala": {0: hazir, 1: lambda: w.hazir_guc._yeni(60), 2: w.kopyala, 3: baska, 4: w.yapistir, 5: koy("pozlama", 0.3)},
        "kopyalar": {0: koy("canlilik", 30), 1: w.yeni_kopya, 2: koy("doygunluk", -100), 3: lambda: w._kopyaya_gec(0)},
        "disaaktar": {0: koy("pozlama", 0.4), 1: aktar}}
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
    assert p.durum.text() == "27 / 27 ders bitti"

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
    assert len(w.ders_pencere.biten) == 27, "biten dersler ayarlarda durmalı"
    print("tamam: dersler")
    sys.stdout.flush()
    __import__("os")._exit(0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        main(Path(d))
