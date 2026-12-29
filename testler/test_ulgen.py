# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in katman etiketi, kilidi, araması. Çalıştır: python testler/test_ulgen.py [ekran görüntüsü klasörü [bölüm adları]]"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import etiket
import katman as K
import klasor
import uygulama
from test_uygulama import suruk


def kare(ad, x, y, renk, w=100, h=100):
    im = K.bos(w, h)
    im.fill(QColor(renk))
    return K.Katman(ad, x, y, im)


def pencere(katmanlar, w=400, h=300):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    st.belge_ac(w, h, katmanlar, "deneme")
    return st, st.s


def ekran(s, x, y):
    return s.gorunus().map(QPointF(x, y)).toPoint()


def cek_sur(s, a, b, mod=Qt.NoModifier):
    QTest.mousePress(s, Qt.LeftButton, mod, ekran(s, *a))
    suruk(s, ekran(s, *b), mod)
    QTest.mouseRelease(s, Qt.LeftButton, mod, ekran(s, *b))


def kapat(st):
    st.kayitli = st.sira
    st.close()


def test_etiket(d, cek):
    """Renk etiketi ve kilit: dosyada ve geri almada kalır; kilitli katman oynamaz, boyanmaz, silinmez. Arama satırları gizler."""
    st, s = pencere([kare("zemin", 200, 150, "#ffffff", 400, 300), kare("Işık", 80, 80, "#ff0000"), kare("b", 130, 130, "#00ff00"), kare("c", 300, 150, "#0000ff")])
    L = st.liste

    def gorunen():
        return [L.item(i).text() for i in range(L.count()) if not L.isRowHidden(i)]
    L.setCurrentRow(0)
    st.etiketle(5)
    L.setCurrentRow(2)
    st.etiketle(1)
    assert [k.etiket for k in s.katmanlar] == [0, 1, 0, 5]
    st.git(-1)
    assert [k.etiket for k in s.katmanlar] == [0, 0, 0, 5]
    st.git(1)
    s.aktif = 1
    st.kilitle()
    assert s.katmanlar[1].kilit and not st.tek_katman[0].isEnabled() and st.e_kilit.text() == "Kilidi aç" and not s.tutamaclar()[1]
    st._arac("tasi")
    cek_sur(s, (80, 80), (180, 180))
    assert (s.katmanlar[1].x, s.katmanlar[1].y) == (80, 80)
    st.sil()
    st._arac("firca")
    cek_sur(s, (80, 80), (90, 80))
    s.aktif = 2
    st.alta_birlestir()
    assert len(s.katmanlar) == 4 and s.katmanlar[1].im.pixelColor(50, 50).name() == "#ff0000"
    s.aktif = 1
    K.proje_yaz(d / "e.fdk", 400, 300, s.katmanlar)
    assert [(k.etiket, k.kilit) for k in K.proje_oku(d / "e.fdk")[2]] == [(0, False), (1, True), (0, False), (5, False)]
    st.cogalt()
    assert not s.katman().kilit and s.katman().etiket == 1
    st.git(-1)
    # arama: Türkçe harf ve büyük küçük ayrımı yok, kapalı klasörün içi de bulunur
    assert st.katman_ara.isHidden()
    st.katman_ara.show()
    st.katman_ara.setText("isik")
    assert gorunen() == ["Işık"]
    st._renge_gore(5)
    assert gorunen() == []
    st.katman_ara.clear()
    assert gorunen() == ["c"]
    st._renge_gore(0)
    assert len(gorunen()) == 4 and st.katman_ara.isHidden()
    s.birlikte = s.katmanlar[1:3]
    st.klasore_koy()
    st.etiketle(4)
    st.klasor_ac(1)
    assert gorunen() == ["c", "Klasör 1", "zemin"] and s.katmanlar[1].klasor["etiket"] == 4 and s.katmanlar[1].etiket == 1
    st.katman_ara.setText("ışık")
    assert gorunen() == ["Klasör 1", "Işık"]
    st.katman_ara.setText("klasor")
    assert gorunen() == ["Klasör 1", "b", "Işık"]
    st.katman_ara.clear()
    st.klasor_ac(1)
    st.katman_ara.show()
    cek(st, "80_etiket")
    assert klasor.oku(s.katmanlar[1].klasor, K.KARISIM)["etiket"] == 4 and etiket.oku(99) == etiket.oku(True) == etiket.oku("1") == 0
    kapat(st)


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(700)
        if cikti:
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("etiket", lambda: test_etiket(Path(d), cek)),):
            if not sys.argv[2:] or ad in sys.argv[2:]:
                f()
                print("tamam", ad)
