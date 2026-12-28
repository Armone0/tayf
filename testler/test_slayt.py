# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ulukayın ve Umay'da sunum ve sayfa notları. Çalıştır: python testler/test_slayt.py [görüntü klasörü]"""
import sys
import tempfile
import time
from pathlib import Path

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import hareket as H
import katman as K
import liste
import sayfa as S
import slayt
import tasarimciz
import uygulama
from tahtasunum import ARKA

RENK = ("#cc0000", "#00aa00", "#0000cc")


def kare(renk):
    return K.sekil_katmani("kare", "dikdortgen", QPointF(0, 0), QPointF(800, 600), 4, True, QColor(renk))


def pencere(sinif=S.Sayfa):
    p = sinif()
    p.resize(1320, 800)
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.belge_ac(800, 600, [kare(RENK[0])], "sunum", belge={"bilgi": dict(S.BILGI, w=800, h=600, dpi=96), "ana": [], "sayfalar": [[kare(r)] for r in RENK]})
    return p


def kapat(p):
    p.kayitli = p.sira
    p.close()


def notlar(d, cek):
    """Not sayfasıyla birlikte gezer; geri alınır, dosyada kalır, notsuz belgenin dosyası değişmez."""
    p = pencere()
    S.belge_yaz(d / "bos.tsf", p._belge())
    assert "notlar" not in S.belge_oku(d / "bos.tsf")
    for i in range(3):
        p.sayfaya_git(i)
        p.not_kutu.setPlainText(f"not {i}")  # beklemeden öbür sayfaya geçilir
    p._bitir()
    assert p.notlar == ["not 0", "not 1", "not 2"]
    p.sayfaya_git(0)
    assert p.not_kutu.toPlainText() == "not 0"
    p.sayfa_tasi(1)
    assert p.notlar == ["not 1", "not 0", "not 2"] and p.not_kutu.toPlainText() == "not 0"
    p.sayfa_cogalt()
    assert p.notlar == ["not 1", "not 0", "not 0", "not 2"]
    p.sayfa_ekle()
    assert p.notlar == ["not 1", "not 0", "not 0", "", "not 2"]
    p.sayfa_sil()
    p.sayfaya_git(2)
    p.sayfa_sil()
    assert p.notlar == ["not 1", "not 0", "not 2"]
    p.git(-1)
    assert p.notlar == ["not 1", "not 0", "not 0", "not 2"]
    p.git(1)
    p._sayfa_gecisi_yaz(1)
    S.belge_yaz(d / "n.tsf", p._belge())
    b = S.belge_oku(d / "n.tsf")
    assert b["notlar"] == p.notlar and b["bilgi"]["gecis"] == 1
    assert liste.uret(b, [{}, {}])["notlar"] == p.notlar * 2
    if cek:
        p.s.aktif = -1
        p._yenile()
        cek(p, "slayt-panel")
    kapat(p)
    print("tamam notlar")


def orta(o):
    im = o.grab().toImage()
    return im.pixelColor(im.width() // 2, im.height() // 2).name()


def ac(p, belge, no=0):
    o = slayt.Slayt(p, belge, no)
    o.setAttribute(Qt.WA_DontShowOnScreen)
    o.setWindowState(Qt.WindowNoState)
    o.resize(1000, 600)
    o.show()
    return o


def sunum(cek):
    p = pencere()
    p.notlar = ["Merhaba", "", "Son söz"]
    for gecis, ad in enumerate(H.GECISLER):
        o = ac(p, {**p._belge(), "bilgi": {**p.bilgi, "gecis": gecis}})
        assert orta(o) == RENK[0] and o.grab().toImage().pixelColor(5, 300).name() == ARKA, "kenarlar siyah"
        QTest.keyClick(o, Qt.Key_Right)
        o.bas = time.monotonic() - (0 if gecis == 0 else H.GECIS_SURE * 0.15)
        r = orta(o)
        assert r == RENK[1] if ad == "Yok" else r != RENK[1], (ad, r)
        if ad == "Solma":
            assert r not in RENK
        o.bas -= 5
        o._oynat()
        assert orta(o) == RENK[1] and not o.film.isActive() and o.eski is None  # duran sayfa işlemciyi yormaz
        QTest.keyClick(o, Qt.Key_End)
        assert o.no == 2 and len(o.bellek) <= 3
        QTest.keyClick(o, Qt.Key_Left)
        assert o.no == 1 and o.yon == -1
        QTest.keyClick(o, Qt.Key_Home)
        o.bas -= 5
        onceki = orta(o)
        QTest.keyClick(o, Qt.Key_N)
        assert o.not_acik and onceki == RENK[0]
        if cek and gecis == 1:
            cek(o, "slayt-not")
        o.close()
        assert not o.bellek
    # sunucu ekranı: iki ekran varmış gibi
    o = ac(p, p._belge())
    o.sunucu = s = slayt.Sunucu(o)
    s.setAttribute(Qt.WA_DontShowOnScreen)
    s.resize(1100, 760)
    s.show()
    s.goster()
    assert s.metin.toPlainText() == "Merhaba" and s.no.text() == "1 / 3"
    QTest.keyClick(s, Qt.Key_Space)
    assert o.no == 1 and s.no.text() == "2 / 3" and "yok" in s.metin.toPlainText()
    if cek:
        cek(s, "slayt-sunucu")
    o.git(2)
    assert s.sonraki.text() == "Son sayfa"
    s.close()
    QApplication.processEvents()
    assert not o.isVisible()
    # menüden, açık sayfadan başlar
    acilan, eski = [], slayt.Slayt.exec_
    slayt.Slayt.exec_ = lambda o: acilan.append(o.no)
    try:
        p.sayfaya_git(2)
        p.sunum()
    finally:
        slayt.Slayt.exec_ = eski
    assert acilan == [2]
    kapat(p)
    print("tamam sunum")


def umay(cek):
    """Giriş hareketi sayfa açılınca oynar, çıkış oynamaz, sürekli hareket sürer; asıl belge değişmez."""
    p = pencere(tasarimciz.Tasarim)
    k = p.s.katmanlar[0]
    k.hareket = H.oku({"giris": "Belirme", "cikis": "Belirme", "bas": 0.2, "sure": 0.5})
    p.adim()
    o = ac(p, p._belge())
    o.bas = time.monotonic()
    ilk = orta(o)
    o.bas -= 60
    o._oynat()
    assert (ilk, orta(o), o.film.isActive()) == ("#ffffff", RENK[0], False), (ilk, orta(o), o.film.isActive(), o.oynatan(0).giris)
    o.close()
    p.bolum_ac("hareket")
    p.not_kutu.setPlainText("selam")
    p._bitir()
    assert p.notlar == ["selam", "", ""]
    p.notlar = ["selam", "orta", "son"]
    p.sablon_koy({**p._belge(), "sayfalar": [[kare("#111111")], [kare("#222222")]]}, "şablon")  # çok sayfalı şablonda notlar kaymaz
    assert p.notlar == ["selam", "", "orta", "son"]
    p.git(-1)
    k = p.s.katmanlar[0]
    k.hareket = H.oku({"surekli": "Dönme"})
    p.adim()
    o = ac(p, p._belge())
    o.bas -= 60
    o._oynat()
    assert o.film.isActive()
    o.close()
    assert p.s.katmanlar[0].aci == 0
    kapat(p)
    print("tamam umay")


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(300)
        w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as g:
        uygulama.VERI = Path(g) / "veri"
        a = uygulama.uygulama()
        notlar(Path(g), cikti and cek)
        sunum(cikti and cek)
        umay(cikti and cek)
