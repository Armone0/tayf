# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Önizleme dört bölümde de dışa aktarılacak resmin aynısını gösterir. Çalıştır: python test_onizle.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QImage
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QShortcut

import islem
import katman as K
import onizle
import sablon
import uygulama
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def main(d):
    uygulama.VERI = d / "veri"
    uyg = uygulama.uygulama()
    acilan = []

    def exec_(o):  # tam ekran pencere testte görünmesin
        o.setAttribute(Qt.WA_DontShowOnScreen)
        o.setWindowState(Qt.WindowNoState)
        o.resize(1400, 900)
        o.show()
        acilan.append(o)
    onizle.Onizleme.exec_ = exec_

    def cek(o, ad):
        if CIKTI:
            QTest.qWait(50)
            o.grab().save(str(CIKTI / f"{ad}.png"))

    def ayni(a, b):
        return a.convertToFormat(QImage.Format_ARGB32) == b.convertToFormat(QImage.Format_ARGB32)

    im = np.random.default_rng(1).integers(0, 255, (900, 1400, 3), np.uint8)
    Image.fromarray(im).save(d / "a.png")
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    w.konum_ac(d / "a.png")
    bekle(lambda: w.foto and w.tuval.resim)
    w.p["pozlama"], w.p["kirp"] = 1.0, {**w.p["kirp"], "kutu": [0.0, 0.0, 0.5, 1.0]}
    w.onizle()
    bekle(lambda: acilan)
    o = acilan[-1]
    assert ayni(o.im, K.qimage(islem.isle(im, w.p, tur=np.uint8))) and "700 x 900" in o.bilgi.text(), "ayar ve kırpma uygulanmış tam boy"
    cek(o, "95_onizle_foto")
    o.reject()

    for sinif in (uygulama.Studyo, uygulama.Cizim):
        s = sinif()
        s.belge_ac(3000, 2000, [K.sekil_katmani("Elips", "elips", QPointF(500, 500), QPointF(2500, 1500), 6, True, QColor("#e07a5f"))], "logo")
        s.onizle()
        o = acilan[-1]
        assert ayni(o.im, K.birlestir(s.s.katmanlar, 3000, 2000))
        o.zemin_sec("#ffffff")
        r = o.alan.grab().toImage()
        assert r.pixelColor(5, 5).name() == "#ffffff" and r.pixelColor(r.width() // 2, r.height() // 2).name() == "#e07a5f", "saydam yer seçilen zeminde"
        assert o.resim.height() <= o.alan.viewport().height() and not o.alan.verticalScrollBar().isVisible(), "sığdırılınca kaydırma çıkmaz"
        o.olcu_sec("tam")
        assert o.resim.width() == round(3000 / o.devicePixelRatioF())
        cek(o, f"96_onizle_{sinif.__name__}")
        o.reject()

    p = uygulama.Sayfa()
    p.bos_belge()
    p.katman_ekle(K.sekil_katmani("Taşan", "dikdortgen", QPointF(-30, -30), QPointF(2510, 900), 6, True, QColor("#14213d")))
    p.katman_ekle(sablon._kutulu("KIRMIZIDA", 200, 1200, 2000, 500, 300, kalin=True))
    p.sayfa_ekle()
    p.sayfaya_git(0)
    p.onizle()
    o = acilan[-1]
    p.resimleri_yaz([d / "1.png", d / "2.png"])
    assert ayni(o.im, QImage(str(d / "1.png"))) and "Sayfa 1/2" in o.bilgi.text() and "21.0 x 29.7 cm" in o.bilgi.text()
    cek(o, "97_onizle_sayfa")
    next(k for k in o.findChildren(QShortcut) if k.key().toString() == "Right").activated.emit()  # görünmeyen pencereye tuş ulaşmaz
    assert o.no == 1 and ayni(o.im, QImage(str(d / "2.png")))
    o.sayfa(1)
    assert o.no == 1, "son sayfadan öteye gitmez"
    o.olcu_sec("baski")
    assert abs(o.resim.width() - 8.268 * o.physicalDpiX()) < 2
    o.reject()

    p.kayitli = p.sira
    w.close()
    print("tamam onizle")
    del uyg


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        main(Path(gecici).resolve())
