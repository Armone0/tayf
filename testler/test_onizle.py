# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Önizleme dört bölümde de dışa aktarılacak resmin aynısını gösterir. Çalıştır: python testler/test_onizle.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QEvent, QPointF, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QPushButton, QShortcut

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import islem
import katman as K
import onizle
import sablon
import uygulama
from cizim import Cizim
from sayfa import Sayfa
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
    kapat = next(b for b in o.findChildren(QPushButton) if "Kapat" in b.text())
    assert kapat.mapTo(o, kapat.rect().center()).y() < 60 and kapat.mapTo(o, kapat.rect().topRight()).x() < o.width(), "kapatma üstte, görünür yerde"
    kapat.click()
    assert not o.isVisible()
    # 360°: yalnız küre fotoğrafta çıkar; bakılan yön ve kenar birleşimi doğru, sürükleyince döner
    assert o.kure_d.isHidden()
    a = np.zeros((600, 1200, 3), np.uint8)
    a[..., 0] = np.abs(np.arange(1200) - 600)[None] * 255 // 600  # ortası siyah, iki kenarı kırmızı: dikişte sıçrama yok
    a[:200, :, 1], a[400:, :, 2] = 255, 255
    onden, arkadan, yukari = (onizle.kure_bak(a, 300, 200, *b) for b in ((0, 0, 60), (180, 0, 60), (0, 90, 60)))
    assert onden[100, 150, 0] < 3 and arkadan[100, 150, 0] > 250 and np.abs(np.diff(arkadan[100, :, 0].astype(int))).max() < 4
    assert (yukari[..., 1] == 255).all() and onizle.kure_bak(a, 300, 200, 0, -90, 60)[..., 2].min() == 255 and onden[100, :, 1:].max() == 0
    sag = onizle.kure_bak(a, 300, 200, 90, 0, 60)
    assert abs(int(sag[100, 150, 0]) - 127) < 3 and sag[100, 299, 0] > sag[100, 0, 0]
    o = onizle.Onizleme(w, "küre", lambda _: K.qimage(a))
    exec_(o)
    o.goster()
    assert not o.kure_d.isHidden() and o.kure.isHidden()
    o.kure_d.click()
    assert np.array_equal(o.kure.a, a), "resmin kendisi gösterilir"
    assert o.alan.isHidden() and not o.kure.isHidden() and "sürükle" in o.bilgi.text()
    QTest.mousePress(o.kure, Qt.LeftButton, pos=o.kure.rect().center())
    o.kure.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(o.kure.rect().center()) - QPointF(200, 0), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(o.kure, Qt.LeftButton)
    assert o.kure.yon > 5 and o.kure.egim == 0
    cek(o, "95_onizle_kure")
    o.reject()
    assert o.kure.a is None
    del onizle.Onizleme.exec_  # sabırsızca üç kez basılınca üst üste açılmaz
    acik = []

    def say():
        acik.append(sum(x.isVisible() for x in w.findChildren(onizle.Onizleme)))
        QTest.keyClick(QApplication.activeModalWidget(), Qt.Key_Escape)
    onizle.Onizleme.setWindowState = lambda o, _: (o.setAttribute(Qt.WA_DontShowOnScreen), o.resize(1400, 900))
    for i in range(3):
        QTimer.singleShot(0, w.e_onizle.trigger)
    QTimer.singleShot(1500, say)
    QTest.qWait(3000)
    assert acik == [1] and not QApplication.activeModalWidget(), acik
    del onizle.Onizleme.setWindowState
    onizle.Onizleme.exec_ = exec_

    for sinif in (K.Studyo, Cizim):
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

    p = Sayfa()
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
