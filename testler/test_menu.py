# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü: modül seçme, tek pencere, açık işlerin kartları, dosyayla açılış, kapanış. Çalıştır: python testler/test_menu.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import katman as K
import uygulama
from menu import MODULLER
from test_uygulama import bekle

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def cek(w, ad):
    if CIKTI:
        QTest.qWait(300)
        w.grab().save(str(CIKTI / f"{ad}.png"))


def gorunen(w):
    return [ad for ad, p in (("menu", w.menu), ("ayzit", w), ("ulgen", w.studyo), ("tulpar", w.cizim), ("ulukayin", w.sayfa)) if p and p.isVisible()]


def kare():
    return K.sekil_katmani("Kare", "dikdortgen", QPointF(300, 300), QPointF(900, 800), 6, True, QColor("#e8a33d"))


def main(d):
    uygulama.VERI = d / "veri"
    uyg = uygulama.uygulama()
    yol = d / "deneme.png"
    im = np.full((400, 600, 3), (70, 110, 160), np.uint8)
    im[120:300, 200:420] = (60, 180, 230)
    cv2.imwrite(str(yol), im)
    w = uygulama.Pencere()
    w.menu_goster()
    m = w.menu
    assert gorunen(w) == ["menu"] and w.studyo is w.cizim is w.sayfa is None, "seçilmeyen modül açılmaz"
    assert [k.ad for k in m.kartlar] == [x[0] for x in MODULLER] and not any(k.is_ for k in m.kartlar)
    for en, boy in ((900, 620), (1366, 700), (1920, 1040)):  # kartlar pencerede kalır, birbirine ve alttaki düğmelere binmez
        m.resize(en, boy)
        for isler in ([None] * 4, [{"resim": K.qimage(im), "ad": "uzun bir dosya adı " * 5, "durum": "Kaydedilmedi", "uyari": True}] * 4):
            m.isler(isler)
            QTest.qWait(30)
            r = [k.geometry() for k in m.kartlar]
            assert all(m.rect().contains(x) and not x.intersects(m.alt.geometry()) for x in r), (en, boy)
            assert all(a.right() < b.left() for a, b in zip(r, r[1:])) and m.ust > 50, (en, boy)
            cek(m, f"menu_{en}_{'dolu' if isler[0] else 'bos'}")
    m.isler([None] * 4)
    # klavye: Enter seçer
    m.kartlar[3].setFocus()
    QTest.keyClick(m.kartlar[3], Qt.Key_Return)
    s = w.sayfa
    assert gorunen(w) == ["ulukayin"] and s.s.w and w.studyo is w.cizim is None
    assert not s.bildirim.isHidden() and s.bildirim.goster.text() == "Eğitimi başlat", "ilk girişte eğitim önerilir"
    s.bildirim.goster.click()
    assert s.acik_egitim and s.bildirim.isHidden()
    s.acik_egitim.kapat()
    s.katman_ekle(kare())
    s.menu_d.click()
    assert gorunen(w) == ["menu"] and m.kartlar[3].is_["durum"] == "Kaydedilmedi" and not m.kartlar[3].is_["resim"].isNull()
    m.kartlar[3].click()
    assert gorunen(w) == ["ulukayin"] and s.bildirim.isHidden(), "eğitim bir kez önerilir"
    # boş Ülgen, Ayzıt'ta fotoğraf açıkken de boş gelir
    m.birakildi.emit(yol)
    bekle(lambda: w.foto and w.tuval.resim)
    assert gorunen(w) == ["ayzit"] and w.windowTitle() == "deneme.png - Ayzıt"
    w.bolume_git(-1)
    assert m.kartlar[0].is_["ad"] == "deneme.png" and not m.kartlar[0].is_["uyari"]
    cek(m, "menu_isler")
    m.kartlar[1].click()
    QTest.qWait(200)
    assert gorunen(w) == ["ulgen"] and not w.studyo.s.w
    # projeler kendi modülünde açılır; kapatılan belge kartından silinir
    K.proje_yaz(d / "is.fdk", 200, 100, [K.Katman("a", 100, 50, K.qimage(im))])
    s._yazici(0, 0, None)(str(d / "belge.tsf"))
    w.menu_goster()
    w.dosya_ac(d / "is.fdk")
    assert gorunen(w) == ["ulgen"] and w.studyo.s.w == 200 and w.studyo.proje
    w.studyo.belgeyi_kapat()
    assert gorunen(w) == ["menu"] and m.kartlar[1].is_ is None
    s.kayitli = s.sira
    w.dosya_ac(d / "belge.tsf")
    assert gorunen(w) == ["ulukayin"] and s.ad == "belge.tsf" and len(s.s.katmanlar) == 1
    # her modülden kapanır; kaydedilmemiş iş ekrana gelip sorulur, Vazgeç Tayf'ı açık tutar
    s.katman_ekle(kare())
    w.bolume_git(2)
    sorulan, eski = [], QMessageBox.exec_
    try:
        def yanit(ad):
            QMessageBox.exec_ = lambda k: (sorulan.append((k.windowTitle(), gorunen(w))), next(b for b in k.buttons() if b.text() == ad).click())
        yanit("Vazgeç")
        assert not w.cizim.close() and gorunen(w) == ["ulukayin"] and s.s.w
        assert sorulan == [("Ulukayın", ["ulukayin"])]
        w.menu_goster()
        yanit("Kaydetme")
        assert m.close() and gorunen(w) == [] and w.kapandi and not s.s.w
    finally:
        QMessageBox.exec_ = eski
    print("tamam menü")
    del uyg


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        main(Path(gecici).resolve())
