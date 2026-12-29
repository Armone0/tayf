# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim ve Sayfa'nın ortak düzenleme araçları. Çalıştır: python testler/test_duzen.py [görüntü klasörü]"""
import io
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QEvent, QMimeData, QPoint, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QMouseEvent, QPainter, QPainterPath, QWheelEvent
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction, QApplication

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import dosya
import duzen as D
import halka
import ikon
import katman as K
import sayfa as S
import svgal as V
import uygulama
import yaziefekt as E
from cizim import Cizim
from test_sayfa import ekran, kapat, pencere
from test_uygulama import bekle, suruk


class Pano:
    """Testler kullanıcının gerçek panosuna dokunmasın."""
    m = QMimeData()

    def mimeData(self):
        return self.m

    def setMimeData(self, m):
        self.m = m


def kare(ad, x, y, w=100, h=100, renk="#cc0000"):
    k = K.sekil_katmani(ad, "dikdortgen", QPointF(x, y), QPointF(x + w, y + h), 1, True, QColor(renk))
    return k


def kur(*katmanlar, sinif=None):
    p = pencere() if sinif is None else sinif()
    if sinif:
        p.setAttribute(Qt.WA_DontShowOnScreen)
        p.resize(1280, 800)
        p.show()
        p.bos_sayfa(1000, 800)
    for k in katmanlar:
        p.katman_ekle(k)
    p._arac("tasi")
    return p


def secili(p):
    return [k.ad for k in p.s.secililer()]


def bas(p, x, y, tus=Qt.NoModifier):
    QTest.mouseClick(p.s, Qt.LeftButton, tus, ekran(p, x, y))


def cek_birak(p, a, b, tus=Qt.NoModifier):
    QTest.mousePress(p.s, Qt.LeftButton, tus, ekran(p, *a))
    suruk(p.s, ekran(p, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    suruk(p.s, ekran(p, *b))
    QTest.mouseRelease(p.s, Qt.LeftButton, tus, ekran(p, *b))


def yer(p, ad):
    r = D.kutusu([next(k for k in p.s.katmanlar if k.ad == ad)])
    return round(r.left()), round(r.top())


def listede(p):
    return {p.liste.item(i).text() for i in range(p.liste.count()) if p.liste.item(i).isSelected()}


def uc():
    return kare("a", 300, 300, 200, 200), kare("b", 900, 500, 300, 200), kare("c", 1700, 1200, 200, 400)


def test_secim(cek):
    p = kur(*uc())
    assert secili(p) == ["c"]
    bas(p, 400, 400)
    bas(p, 1000, 600, Qt.ShiftModifier)
    assert secili(p) == ["a", "b"] == sorted(listede(p)) and p.s.katman().ad == "b"
    sira = p.sira
    bas(p, 400, 400, Qt.ShiftModifier)  # ikinci kez: seçimden çıkar
    assert secili(p) == ["b"] and p.sira == sira, "seçim geri alınacak adım değildir"
    bas(p, 1000, 600, Qt.ShiftModifier)
    assert secili(p) == ["b"], "son seçili bırakılmaz"
    cek_birak(p, (200, 200), (1300, 800))
    assert secili(p) == ["a", "b"]
    cek_birak(p, (1600, 1100), (2000, 1700), Qt.ShiftModifier)
    assert secili(p) == ["a", "b", "c"]
    cek(p, "70_secim")
    bas(p, 1000, 600)  # sürüklemeden tıklama: yalnız o kalır
    assert secili(p) == ["b"]
    p.hepsini_sec()
    a, b = yer(p, "a"), yer(p, "b")
    cek_birak(p, (1000, 600), (1090, 660), Qt.ControlModifier)
    fark = [(y[0] - x[0], y[1] - x[1]) for x, y in ((a, yer(p, "a")), (b, yer(p, "b")))]
    assert fark[0] == fark[1] and abs(fark[0][0] - 90) < 6 and abs(fark[0][1] - 60) < 6 and len(p.s.secililer()) == 3, fark
    p.git(-1)
    assert yer(p, "a") == a and yer(p, "b") == b, "birlikte taşıma tek adımdır"
    n = p.liste.count()
    for i, tus in ((0, Qt.NoModifier), (2, Qt.ControlModifier)):  # listeden Ctrl ile
        QTest.mouseClick(p.liste.viewport(), Qt.LeftButton, tus, p.liste.visualItemRect(p.liste.item(i)).center())
    assert n == 3 and secili(p) == ["a", "c"]
    QTest.mouseClick(p.liste.viewport(), Qt.LeftButton, Qt.ControlModifier, p.liste.visualItemRect(p.liste.item(2)).center())
    assert secili(p) == ["c"] and p.s.katman().ad == "c"
    p.s.setFocus()
    x, y = yer(p, "c")
    QTest.keyClick(p.s, Qt.Key_Right)
    QTest.keyClick(p.s, Qt.Key_Down, Qt.ShiftModifier)
    assert yer(p, "c") == (x + 1, y + 10)
    p.sayfa_ekle()  # başka sayfaya geçince eski seçim kalmaz
    assert secili(p) == []
    p.hepsini_sec(), p.grupla(), p.kilitle(), p.hizala("x", 0), p.dagit("x"), p.sil(), p.cogalt(), p.sirala(1), p.kopyala(), p.kes()
    kapat(p)


def test_toplu_donusum():
    p = kur(kare("a", 500, 500), kare("b", 900, 500))
    p.hepsini_sec()
    orta = D.kutusu(p.s.secililer()).center()
    kose, t = p.s._tutamaclar()
    q0, T = kose[2], p.s.gorunus()
    m = T.map(orta)
    QTest.mousePress(p.s, Qt.LeftButton, Qt.NoModifier, q0.toPoint())
    suruk(p.s, m + (QPointF(q0.toPoint()) - m) * 2)
    QTest.mouseRelease(p.s, Qt.LeftButton, Qt.NoModifier, q0.toPoint())
    a, b = p.s.katmanlar
    assert abs(a.olcek - 2) < 0.02 and abs(b.x - a.x - 800) < 8 and abs((a.x + b.x) / 2 - orta.x()) < 1
    p.git(-1)
    p.hepsini_sec()
    ust = p.s._tutamaclar()[1]["dondur"][0]
    m = T.map(D.kutusu(p.s.secililer()).center())
    QTest.mousePress(p.s, Qt.LeftButton, Qt.NoModifier, ust.toPoint())
    olay_yeri = m + QPointF(m.y() - ust.toPoint().y(), 2)  # yaklaşık 90 derece sağa
    suruk(p.s, olay_yeri)
    QTest.mouseRelease(p.s, Qt.LeftButton, Qt.NoModifier, olay_yeri.toPoint())
    a, b = p.s.katmanlar
    assert abs(a.aci - 90) < 5 and abs(a.x - b.x) < 40 and abs(b.y - a.y - 400) < 8, (a.aci, a.x, b.x, a.y, b.y)
    kapat(p)


def test_dondurme():
    """Düz açılara oturur, 90 derece çevrilir ve sıfırlanır; çerçevedeki fotoğraf çerçevesiyle birlikte döner."""
    p = kur(kare("a", 900, 700, 400, 200))
    orta = QPointF(p.s.katman().x, p.s.katman().y)

    def dondur(aci, tus=Qt.NoModifier):
        T = p.s.gorunus()
        m, r = T.map(orta), math.radians(aci - 90)
        hedef = m + QPointF(math.cos(r), math.sin(r)) * 200
        q = p.s.tutamaclar()[1]["dondur"][0].toPoint()
        QTest.mousePress(p.s, Qt.LeftButton, tus, q)
        suruk(p.s, hedef, tus)
        QTest.mouseRelease(p.s, Qt.LeftButton, tus, hedef.toPoint())
        return p.s.secililer()
    assert dondur(93)[0].aci == 90 and 35 < dondur(38)[0].aci < 41 and dondur(4)[0].aci == 0
    assert 2 < dondur(4, Qt.ControlModifier)[0].aci < 6, "Ctrl ile oturmaz"
    p.aci_sifirla()
    p.foto_koy(foto(), "f", p._cerceve())
    assert len(p.s.secililer()) == 2 and p.yer_kutu["aci"].isEnabled()
    p.yer_kutu["aci"].setValue(33)
    assert [round(k.aci) for k in p.s.secililer()] == [33, 33] and len({(round(k.x), round(k.y)) for k in p.s.secililer()}) == 1
    assert [k.aci for k in dondur(178)] == [180, 180]
    p.cevir(-90)
    assert [k.aci for k in p.s.secililer()] == [90, 90]
    p.aci_sifirla()
    assert [k.aci for k in p.s.secililer()] == [0, 0] and not p.don_d[2].isEnabled()
    kapat(p)


def test_tasan():
    """Ekrandan büyük öğenin tutamaçları görünen kenarda durur ve tutulur; Sayfaya sığdır onu sayfaya alır."""
    p = kur(kare("a", 100, 100, 300, 200))
    k = p.s.katman()
    assert p.sigdir_d.isHidden()
    p.yer_kutu["olcek"].setValue(3000)
    assert not p.sigdir_d.isHidden()
    n = [q for q in (x for t in p.s.tutamaclar()[1].values() for x in t)]
    assert all(p.s.rect().contains(q.toPoint()) for q in n)
    q, m = p.s.tutamaclar()[1]["boyut"][2], p.s.gorunus().map(QPointF(k.x, k.y))
    QTest.mousePress(p.s, Qt.LeftButton, Qt.NoModifier, q.toPoint())
    suruk(p.s, (q + m) / 2)
    QTest.mouseRelease(p.s, Qt.LeftButton, Qt.NoModifier, ((q + m) / 2).toPoint())
    assert 14 < k.olcek < 16, k.olcek
    p.sayfaya_sigdir()
    r = D.kutusu([k])
    assert QRectF(-1, -1, p.s.w + 2, p.s.h + 2).contains(r) and p.sigdir_d.isHidden() and max(r.width() / p.s.w, r.height() / p.s.h) > 0.99
    kapat(p)


def test_toplu_ayar():
    """Sağdaki ayar seçililerin hepsine tek geri alma adımıyla uygulanır; çerçevede yalnız çerçeveye."""
    p = kur(*uc())
    a, b, c = p.s.katmanlar[-3:]
    a.opaklik = 0.5
    p.adim()
    bas(p, 400, 400)
    bas(p, 1000, 600, Qt.ShiftModifier)
    assert p.secili_ad.text() == "Seçili: 2 öğe" and "karışık" in p.opaklik.ad.text() and not p.grupla_d.isHidden() and p.grup_coz_d.isHidden()
    sira = p.sira
    p.opaklik._yeni(30)
    p._vektor_yaz(dolgu="#00ff00")
    p._bekleyeni_yaz()
    assert [k.opaklik for k in (a, b, c)] == [0.3, 0.3, 1] and [k.vektor["dolgu"] for k in (a, b, c)] == ["#00ff00", "#00ff00", "#cc0000"]
    assert p.sira == sira + 1 and "karışık" not in p.opaklik.ad.text()
    p.gecis_ac.click()
    p._gecis_yaz(aci=10)
    assert a.vektor["gecis"]["aci"] == b.vektor["gecis"]["aci"] == 10 and a.vektor["gecis"] is not b.vektor["gecis"]
    p.grupla_d.click()
    assert p.grupla_d.isHidden() and not p.grup_coz_d.isHidden()
    p.grup_coz_d.click()
    assert not p.s.katmanlar[-3].grup and not p.grupla_d.isHidden()
    bas(p, 1800, 1300)
    p.foto_koy(foto(), "f", p._cerceve())
    p.opaklik._yeni(40)
    p._bekleyeni_yaz()
    assert c.opaklik == 0.4 and p.s.katman().opaklik == 1
    kapat(p)


def test_geri_ayir(d):
    """Tek şekil yapılanlar projeden açıldıktan, taşınıp döndürüldükten sonra da kendi renkleriyle ayrılır."""
    p = kur(kare("a", 300, 300, 200, 200, "#ff0000"), kare("b", 400, 400, 200, 200, "#0000ff"))
    p.hepsini_sec()
    n = len(p.s.katmanlar)
    p.sekil_islem("united")
    assert len(p.s.katmanlar) == n - 1 and not p.geri_ayir_d.isHidden()
    k = p.s.katman()
    D.donustur([k], QPointF(k.x + 100, k.y), 90, 2)
    p.adim()
    w, h, L = K.proje_oku(io.BytesIO(K.proje_bayt(p.s.w, p.s.h, p.s.katmanlar)))
    p.s.katmanlar[:] = L
    p.adim()
    p.sekil_ayir()
    assert secili(p) == ["a", "b"] and len(p.s.katmanlar) == n
    a, b = p.s.secililer()
    assert (a.vektor["dolgu"], b.vektor["dolgu"]) == ("#ff0000", "#0000ff") and a.aci == b.aci == 90 and a.olcek == b.olcek == 2
    assert abs(b.x - a.x + 200) < 1 and abs(b.y - a.y - 200) < 1, (a.x, a.y, b.x, b.y)
    p.git(-1)
    assert len(p.s.katmanlar) == n - 1
    kapat(p)


def test_grup_kilit(d, cek):
    p = kur(*uc())
    p.hepsini_sec()
    bas(p, 1800, 1300, Qt.ShiftModifier)
    p.grupla()
    assert [k.grup for k in p.s.katmanlar] == [1, 1, 0]
    bas(p, 1800, 1300)
    bas(p, 400, 400)
    assert secili(p) == ["a", "b"], "gruptan birine tıklayınca hepsi seçilir"
    b = yer(p, "b")
    cek_birak(p, (400, 400), (500, 400), Qt.ControlModifier)
    assert abs(yer(p, "b")[0] - b[0] - 100) < 6 and yer(p, "b")[1] == b[1]
    p.cogalt()  # kopyanın grubu ayrı
    assert [k.grup for k in p.s.katmanlar] == [1, 1, 2, 2, 0] and secili(p) == ["a kopya", "b kopya"]
    p.sil()
    assert [k.ad for k in p.s.katmanlar] == ["a", "b", "c"]
    bas(p, 1800, 1300)
    p.kilitle()
    c = yer(p, "c")
    cek_birak(p, (1800, 1300), (1700, 1300))
    assert yer(p, "c") == c and p.s._tutamaclar()[0] is None
    p.liste.setCurrentRow(0)
    n = p.sira
    p.sil(), p.kes(), p.ayna(True), p.konum_sifirla(), p.hizala("x", 0)
    QTest.keyClick(p.s, Qt.Key_Left)
    assert yer(p, "c") == c and len(p.s.katmanlar) == 3 and p.sira == n and p.e_kilit.isChecked()
    p.yer_kutu["x"].setValue(5)
    assert yer(p, "c") == c
    p.liste.selectAll()  # biri kilitliyken X yalnız oynayanların yeridir
    p.yer_kutu["x"].setValue(400)
    assert yer(p, "c") == c and yer(p, "a")[0] == 400 and p.yer_kutu["x"].value() == 400
    p._bekleyeni_yaz()
    p.hepsini_sec()
    assert secili(p) == ["a", "b"], "kilitli olan toplu seçime girmez"
    cek(p, "71_grup")
    S.belge_yaz(d / "g.tsf", p._belge())
    b = S.belge_oku(d / "g.tsf")
    assert [(k.grup, k.kilit) for k in b["sayfalar"][0]] == [(1, False), (1, False), (0, True)]
    p.yazi_ekle({"metin": "Kutu", "font": "Segoe UI", "boy": 60, "renk": "#000000", "kalin": False, "italik": False}, QPointF(900, 2500))
    p.liste.selectAll()  # metin kutusu da gruba girer, geri al ve dosya bozmaz
    p.grupla()

    def kutu(katmanlar):
        return next(k for k in katmanlar if k.yazi)
    m = kutu(p.s.katmanlar)
    p.kilitle()
    p.git(-1)
    p.git(1)
    S.belge_yaz(d / "m.tsf", p._belge())
    for k in (kutu(p.s.katmanlar), kutu(S.belge_oku(d / "m.tsf")["sayfalar"][0])):
        assert type(k) is S.Metin and k.kutulu() and k.kilit and k.grup == m.grup > 0
    p.kilitle()
    n = len(p.s.katmanlar)
    p.liste.selectAll()  # geri al sonrası yalnız etkin katman seçili kalır
    p.kopyala(), p.yapistir()
    k = kutu(p.s.secililer())
    assert len(p.s.katmanlar) == 2 * n
    assert type(k) is S.Metin and k.yazi["en"] == m.yazi["en"] and k.grup not in (0, m.grup)
    p.git(-1), p.git(-1), p.git(-1), p.git(-1), p.git(-1)
    p.hepsini_sec()
    p.grubu_ayir()
    assert not any(k.grup for k in p.s.katmanlar)
    p.git(-1)
    assert [k.grup for k in p.s.katmanlar] == [1, 1, 0]
    p.liste.setCurrentRow(0)
    p.kilitle()
    p.sil()
    assert [k.ad for k in p.s.katmanlar] == ["a", "b"]
    kapat(p)


def test_hizala():
    p = kur(*uc())
    p.hepsini_sec()
    p.hizala("x", 0)
    assert {yer(p, a)[0] for a in "abc"} == {299}  # şeklin 1 piksellik kenar payı var
    p.git(-1)
    p.hepsini_sec()
    p.hizala("y", 1)
    assert len({round(D.kutusu([k]).bottom()) for k in p.s.katmanlar}) == 1
    p.git(-1)
    p.hepsini_sec()
    p.dagit("x")
    r = [D.kutusu([k]) for k in p.s.katmanlar]
    assert abs((r[1].left() - r[0].right()) - (r[2].left() - r[1].right())) < 1e-6 and round(r[0].left()) == 299 and round(r[2].right()) == 1901
    p.git(-1)
    bas(p, 400, 400)
    p.hizala("x", 0.5)  # tek katman sayfaya göre
    assert abs(D.kutusu(p.s.secililer()).center().x() - p.s.w / 2) < 1e-6
    p.git(-1)
    bas(p, 400, 400)
    bas(p, 1000, 600, Qt.ShiftModifier)
    p.grupla()
    ara = yer(p, "b")[0] - yer(p, "a")[0]
    p.hizala("x", 1)  # grup tek parça: içindeki aralık bozulmaz
    assert round(D.kutusu(p.s.secililer()).right()) == p.s.w and yer(p, "b")[0] - yer(p, "a")[0] == ara
    p.yer_kutu["x"].setValue(50)
    p.yer_kutu["y"].setValue(60)
    r = D.kutusu(p.s.secililer())
    assert (round(r.left(), 3), round(r.top(), 3)) == (50, 60) and not p.yer_kutu["olcek"].isEnabled()
    bas(p, 1800, 1300)
    p.yer_kutu["olcek"].setValue(50)
    p.yer_kutu["aci"].setValue(-90)
    k = p.s.katman()
    assert (k.ad, k.olcek, k.aci) == ("c", 0.5, 270)
    p._bekleyeni_yaz()
    p.git(-1)
    assert p.s.katman().aci == 0
    kapat(p)


def test_sirala():
    p = kur(*(kare(a, 100 * i, 100 * i) for i, a in enumerate("abcd")))

    def adlar():
        return "".join(k.ad for k in p.s.katmanlar)

    def sec(*ad):
        i = [i for i, k in enumerate(p.s.katmanlar) if k.ad in ad]
        p.s._sec([p.s.katmanlar[j] for j in i], i[-1])
    sec("a", "b")
    p.sirala(1)
    assert adlar() == "cabd" and secili(p) == ["a", "b"]
    p.sirala(1)
    n = p.sira
    p.sirala(1)
    assert adlar() == "cdab" and p.sira == n, "en üstteyken adım yazılmaz"
    p.sirala(-1)
    assert adlar() == "cabd"
    p.s.katmanlar[3].kirp = True  # d, b'ye kırpılı: tabanıyla birlikte gider
    p.adim()
    sec("a", "b")
    p.sirala(-1)
    assert adlar() == "abdc" and p.s.katmanlar[2].kirp
    kapat(p)


def test_pano(cek):
    p = kur(*uc())
    p.s.katmanlar[0].bagli = {"yol": "C:/gizli/foto.jpg", "ayar": {}}
    p.hepsini_sec()
    p.grupla()
    p.kopyala()
    m = QApplication.clipboard().mimeData()
    assert b"gizli" not in bytes(m.data(D.PANO)), "dosya yolu panoya çıkmaz"
    p.yapistir()
    assert [k.grup for k in p.s.katmanlar] == [1, 1, 1, 2, 2, 2] and len(p.s.secililer()) == 3
    assert yer(p, "a") == (299, 299) and p.s.katmanlar[3].x > p.s.katmanlar[0].x, "kopya aslının üstünü örtmez"
    p.sayfa_ekle()
    p.yapistir()
    assert [round(k.x) for k in p.s.katmanlar] == [400, 1050, 1800], "başka sayfada aynı yere gelir"
    p.kes()
    assert not p.s.katmanlar
    p.yapistir()
    assert len(p.s.katmanlar) == 3
    y = {"metin": "Pano ğüşı", "font": "Segoe UI", "boy": 60, "renk": "#000000", "kalin": False, "italik": False}
    p.yazi_ekle(y, QPointF(500, 2000))
    p.kopyala()
    assert QApplication.clipboard().mimeData().text() == "Pano ğüşı"
    c = kur(sinif=Cizim)
    c.yapistir()  # Sayfa'dan Çizim'e
    k = c.s.katman()
    assert k.yazi["metin"] == "Pano ğüşı" and type(k) is K.Katman and 0 < k.x < c.s.w and 0 < k.y < c.s.h
    c.kopyala()
    p.yapistir()
    assert type(p.s.katman()) is S.Metin
    im = QImage(50, 40, QImage.Format_RGB32)
    im.fill(Qt.red)
    m = QMimeData()
    m.setImageData(im)
    QApplication.clipboard().setMimeData(m)
    p.yapistir()
    assert p.s.katman().im.width() == 50
    m = QMimeData()
    m.setText("düz yazı")
    QApplication.clipboard().setMimeData(m)
    p.yapistir()
    assert p.s.katman().yazi["metin"] == "düz yazı" and p.s.katman().kutulu()
    n, uyari = len(p.s.katmanlar), []
    bozuk = QMimeData()
    bozuk.setData(D.PANO, b"bozuk")
    QApplication.clipboard().setMimeData(bozuk)
    eski, K.QMessageBox.warning = K.QMessageBox.warning, lambda *a: uyari.append(a[-1])
    try:
        p.yapistir()
    finally:
        K.QMessageBox.warning = eski
    assert uyari and len(p.s.katmanlar) == n
    QApplication.clipboard().setMimeData(QMimeData())
    p.yapistir()
    assert len(p.s.katmanlar) == n
    kapat(c)
    kapat(p)


def test_izgara(cek):
    p = kur(*uc())
    p.VERI = Path(uygulama.VERI)
    p.e_izgara.trigger()
    p.e_cetvel.trigger()
    adim = 5 / 25.4 * 300
    cek_birak(p, (400, 400), (533, 477))
    r = D.kutusu(p.s.secililer())
    assert abs(r.left() / adim - round(r.left() / adim)) < 1e-6 and abs(r.top() / adim - round(r.top() / adim)) < 1e-6
    cek(p, "72_izgara")
    for oran in (0.05, 0.3, 2, 16):
        p.s.yakinlas(oran)
        assert not p.s.grab().isNull()
    kapat(p)
    S.Sayfa.VERI = uygulama.VERI
    q = pencere()  # yeni pencere ızgarayı ve cetveli hatırlar
    assert q.e_izgara.isChecked() and q.s.izgara and q.s.cetvel
    kapat(q)
    S.Sayfa.VERI = None  # sonraki testler ızgarasız başlasın
    c = kur(sinif=Cizim)
    assert D.adim_bul(3) == 5 and D.adim_bul(0.07) == 0.1 and D.adim_bul(20) == 20
    kapat(c)


def test_cizim(cek):
    """Çizim'de zemin seçilmez; çift tıklama yazıyı düzenler; stüdyoya kilitsiz gider."""
    for sinif in (Cizim, S.Sayfa):
        w = sinif()
        tus = [e.shortcut().toString() for e in w.findChildren(QAction) if not e.shortcut().isEmpty()]
        assert len(tus) == len(set(tus)), sorted(t for t in tus if tus.count(t) > 1)
        w.close()
    c = kur(kare("a", 100, 100), kare("b", 400, 400), sinif=Cizim)
    cek_birak(c, (20, 20), (700, 700))
    assert secili(c) == ["a", "b"]
    c.grupla()
    c.kilitle()
    gelen = []
    c.gonderildi.connect(lambda w, h, k: gelen.extend(k))
    c.gonder()
    assert len(gelen) == 2 and not any(k.kilit or k.grup for k in gelen)
    c.kilitle()
    zemin = c.s.katmanlar[0]
    c.liste.selectAll()
    assert zemin.im and secili(c) == ["a", "b"] and "Arka plan" not in listede(c), "arka plan çoklu seçime girmez"
    c.hizala("x", 0), c.sirala(1)
    assert c.s.katmanlar[0].im and c.s.katmanlar[0].x == zemin.x
    c.sil()
    assert len(c.s.katmanlar) == 1 and c.s.katmanlar[0].im, "arka plan kalır"
    c.yazi_ekle({"metin": "Uzun yazı", "font": "Segoe UI", "boy": 80, "renk": "#000000", "kalin": False, "italik": False}, QPointF(500, 300))
    istenen = []
    c.s.yazi_istendi.disconnect()
    c.s.yazi_istendi.connect(istenen.append)
    QTest.mouseDClick(c.s, Qt.LeftButton, Qt.NoModifier, ekran(c, 500, 300))
    assert len(istenen) == 1
    cek(c, "73_cizim")
    kapat(c)


def test_sablon():
    """Şablon zemini Çizim ve Sayfa'da kilitli; Katman Stüdyosu kilidi tanımaz."""
    st = K.Studyo()
    a, b = kare("Zemin", 100, 100), kare("üst", 150, 150)
    a.kilit = True
    st.resimden_ac(K.bos(500, 500), "deneme")
    st.katman_ekle(a)
    st.katman_ekle(b)
    st.sekil_islem("united")
    assert len(st.s.katmanlar) == 2
    st.kayitli = st.sira
    st.close()
    c = kur(kare("Zemin", 100, 100), kare("üst", 150, 150), sinif=Cizim)
    c.s.katmanlar[1].kilit = True
    c.sekil_islem("united")
    assert len(c.s.katmanlar) == 3
    kapat(c)


def foto(w=400, h=200):
    """Solu kırmızı, sağı mavi."""
    im = K.bos(w, h)
    im.fill(QColor("#ff0000"))
    c = QPainter(im)
    c.fillRect(w // 2, 0, w, h, QColor("#0000ff"))
    c.end()
    return im


def nokta(p, x, y):
    return K.birlestir(p.s.katmanlar, p.s.w, p.s.h).pixelColor(x, y).name()


def test_cerceve(d, cek):
    p = kur(kare("çerçeve", 300, 300, 400, 400, "#00ff00"), kare("öteki", 1200, 300))
    bas(p, 500, 500)
    assert not p.foto_d.isHidden() and p._cerceve().ad == "çerçeve"
    n = p.sira
    p.foto_koy(foto(), "f", p._cerceve())
    assert p.sira == n + 1 and [k.ad for k in p.s.katmanlar] == ["çerçeve", "f", "öteki"]
    assert (nokta(p, 310, 500), nokta(p, 690, 500)) == ("#ff0000", "#0000ff") and nokta(p, 200, 500) == "#000000" == nokta(p, 750, 500)
    assert secili(p) == ["çerçeve", "f"] and yer(p, "çerçeve") == (round(D.kutusu(p.s.secililer()).left()), 299)
    assert abs(p.yer_kutu["x"].value() - 299) < 0.2, "fotoğrafın görünmeyen kısmı ölçülmez"
    bas(p, 750, 500)  # fotoğrafın çerçeve dışında kalan yeri tıklanmaz: boş yer
    p.s._sec([], 2)
    bas(p, 750, 500)
    assert secili(p) == ["öteki"]
    x = p.s.katmanlar[1].x
    cek_birak(p, (500, 500), (600, 500), Qt.ControlModifier)
    fark = p.s.katmanlar[1].x - x
    assert abs(fark - 100) < 6 and abs(p.s.katmanlar[0].x - 500 - fark) < 1, "birlikte taşınır"
    p.git(-1)
    bas(p, 500, 500)
    QTest.mouseDClick(p.s, Qt.LeftButton, Qt.NoModifier, ekran(p, 500, 500))
    assert secili(p) == ["f"] == list(listede(p))
    x = p.s.katmanlar[1].x
    cek_birak(p, (500, 500), (400, 500), Qt.ControlModifier)
    assert abs(p.s.katmanlar[1].x - x + 100) < 6 and p.s.katmanlar[0].x == 500 and nokta(p, 450, 500) == "#0000ff", "yalnız fotoğraf kayar"
    cek_birak(p, (500, 500), (520, 500), Qt.ControlModifier)
    assert secili(p) == ["f"], "ikinci sürüklemede de tek kalır"
    cek(p, "74_cerceve")
    bas(p, 1500, 1500)
    assert secili(p) == ["çerçeve", "f"]
    n = p.sira
    p.grubu_ayir()
    assert p.sira == n and p.s.katmanlar[1].grup, "fotoğraf çerçevesinden kopmaz"
    p.hepsini_sec(), p.grupla(), p.grubu_ayir()
    assert [k.grup for k in p.s.katmanlar] == [1, 1, 0]
    p.git(-1), p.git(-1)
    p.katman_ekle(K.sekil_katmani("Çizgi", "cizgi", QPointF(100, 2000), QPointF(900, 2000), 6, False, QColor("#000000")))
    assert p._cerceve() is None and p.foto_d.isHidden(), "açık çizgi çerçeve olmaz"
    p.git(-1)
    p.s._sec([], 1)
    p.sekil_islem("united")
    assert len(p.s.katmanlar) == 3
    p.foto_koy(foto(100, 300), "yeni", p._cerceve())  # fotoğraf seçiliyken de çerçevesi bulunur; eskisinin yerine geçer
    assert [k.ad for k in p.s.katmanlar] == ["çerçeve", "yeni", "öteki"]
    p.kopyala(), p.yapistir()
    assert [(k.ad, k.kirp) for k in p.s.katmanlar[2:4]] == [("çerçeve", False), ("yeni", True)] and p.s.katmanlar[2].grup != p.s.katmanlar[0].grup
    S.belge_yaz(d / "c.tsf", p._belge())
    k = S.belge_oku(d / "c.tsf")["sayfalar"][0]
    assert k[1].kirp and k[1].grup == k[0].grup and k[1].im
    # PDF'te altındaki yazı yazı, fotoğraf kırpılmış fotoğraf kalır
    p.git(-1)
    p.s._sec([], 0)
    p.foto_koy(foto(), "f", p._cerceve())
    p.s._sec([], 2)
    p.yazi_ekle({"metin": "Seçilebilir", "font": "Segoe UI", "boy": 60, "renk": "#000000", "kalin": False, "italik": False}, QPointF(300, 900))
    for _ in range(3):
        p.sirala(-1)
    assert p.s.katmanlar[0].yazi, "yazı fotoğrafın altında"
    k = kare("geçişli", 1200, 1200, 600, 200, "#ff0000")
    k.vektor["gecis"] = {"renk": "#0000ff", "aci": 0, "daire": False}
    p.katman_ekle(k)
    S.pdf_yaz(d / "c.pdf", p._belge())
    try:
        import pymupdf
    except ImportError:
        pymupdf = None
    if pymupdf:
        with pymupdf.open(d / "c.pdf") as x:
            r = x[0].get_pixmap(dpi=300)
            assert "Seçilebilir" in x[0].get_text()
        assert r.pixel(320, 500)[0] > 240 and r.pixel(680, 500)[2] > 240 and r.pixel(200, 500) == (255, 255, 255) == r.pixel(750, 500)
        assert r.pixel(1215, 1300)[0] > 230 and r.pixel(1785, 1300)[2] > 230 and 90 < r.pixel(1500, 1300)[0] < 165
    next(k for k in p.s.katmanlar if k.ad == "çerçeve").gorunur = False
    assert [k.ad for i, k in enumerate(p.s.katmanlar) if K.kirpma_gizli(p.s.katmanlar, i)] == ["f"]
    kapat(p)


def svg_ciz(p):
    im = K.bos(p.s.w, p.s.h)
    c = QPainter(im)
    QSvgRenderer(K.svg(p.s.katmanlar, p.s.w, p.s.h).encode()).render(c)
    c.end()
    return im


def test_gecis(d, cek):
    c = kur(kare("a", 100, 100, 400, 200, "#ff0000"), sinif=Cizim)
    c.gecis_ac.click()
    k = c.s.katman()
    assert k.vektor["gecis"]["aci"] == 90
    c._gecis_yaz(renk="#0000ff", aci=0)
    r = [QColor(nokta(c, x, 200)) for x in (105, 300, 495)]
    assert r[0].red() > 240 and r[2].blue() > 240 and 110 < r[1].red() < 145
    for daire in (False, True):
        c._gecis_yaz(daire=daire)
        a, b = K.birlestir(c.s.katmanlar, 1000, 800), svg_ciz(c)
        for x, y in ((110, 110), (200, 200), (300, 200), (480, 290)):
            fark = [abs(u - v) for u, v in zip(a.pixelColor(x, y).getRgb(), b.pixelColor(x, y).getRgb())]
            assert max(fark) <= 6, (daire, x, y, fark)
    c.vektor_renk["cizgi"][0].click()
    c.resize(1280, 640)
    QTest.qWait(50)
    assert c.height() == 640 and c.liste.height() >= 110, "alçak ekrana sığar, panel kayar"
    cek(c, "75_gecis")
    tekerlek = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    x = c.yer_kutu["x"].value()
    QApplication.sendEvent(c.yer_kutu["x"], tekerlek)
    assert c.yer_kutu["x"].value() == x
    c.vektor_renk["cizgi"][0].click()
    K.proje_yaz(d / "g.fdk", 1000, 800, c.s.katmanlar)
    assert K.proje_oku(d / "g.fdk")[2][1].vektor["gecis"] == k.vektor["gecis"]
    c.katman_ekle(kare("b", 400, 100, 200, 200))
    c.sekil_islem("united")
    assert c.s.katman().vektor["gecis"]["renk"] == "#0000ff"
    c.gecis_ac.click()
    assert not c.s.katman().vektor["gecis"] and nokta(c, 495, 200) == "#ff0000"
    # çerçeveli fotoğraf SVG'de de, stüdyoya giderken de kırpılı kalır
    c.foto_koy(foto(), "f", c._cerceve())
    b = K.svg(c.s.katmanlar, 1000, 800)  # QtSvg clipPath çizmez; tarayıcıda elle bakıldı
    assert b.count('<clipPath id="k2">') == 1 == b.count('clip-path="url(#k2)"') and b.count("<g") == b.count("</g>")
    gelen = []
    c.gonderildi.connect(lambda w, h, k: gelen.extend(k))
    c.gonder()
    assert [(bool(k.im), k.kirp) for k in gelen] == [(False, False), (True, True)]
    # arka plan ok tuşuyla kaymaz ama silinebilir
    QTest.mouseClick(c.liste.viewport(), Qt.LeftButton, Qt.NoModifier, c.liste.visualItemRect(c.liste.item(c.liste.count() - 1)).center())
    x = c.s.katman().x
    QTest.keyClick(c.s, Qt.Key_Right)
    assert c.s.katman().ad == "Arka plan" and c.s.katman().x == x and c.s._tutamaclar()[0] is None
    c.sil()
    assert [k.ad for k in c.s.katmanlar] == ["a", "f"]
    kapat(c)


def test_cizgi(d, cek):
    """Kesikli çizgi ve ok ucu: çizimde, SVG'de ve projede aynı."""
    yol = QPainterPath(QPointF(200, 300))
    yol.cubicTo(300, 100, 500, 500, 700, 300)
    c = kur(K.vektor_katmani("eğri", K.yoldan(yol), None, "#cc0000", 12), sinif=Cizim)
    k = c.s.katman()
    en = k.vektor["w"]
    assert c.uclar[0].isHidden() and c.cizgi_tur.isVisible() and c.kesik.currentData() is None and c.dolgu_tur.isHidden()
    c.diger_d.click()
    assert c.uclar[0].isVisible() and c.profil.isVisible() and c.yer_panel.isVisible()
    for o, deger in ((c.uclar[1], "ok"), (c.uclar[0], "daire"), (c.kesik, "kesik")):
        o.setCurrentIndex(o.findData(deger))
        o.activated.emit(o.currentIndex())
    assert k.vektor["uc"] == ["daire", "ok"] and k.vektor["kesik"] == "kesik" and k.vektor["w"] > en and abs(k.matris().map(QPointF(*k.vektor["yollar"][0]["n"][0][:2])).x() - 200) < 0.01
    dolu = K.dizi(K.birlestir([k], 1000, 800))[:, :, 3] > 128
    assert not dolu[:, 702:].any() and dolu[312, 688] and dolu[300, 200 - 15] and not dolu[:, 200 - 25].any(), "okun ucu yolun ucunda biter"
    cek(c, "76_ok")
    for uc in ("ok", "acik", "daire"):
        c._vektor_yaz(uc=[uc, uc])
        fark = np.abs(K.dizi(K.birlestir(c.s.katmanlar, 1000, 800)).astype(int) - K.dizi(svg_ciz(c)))
        assert fark.mean() < 0.15, (uc, fark.mean())
    K.proje_yaz(d / "c.fdk", 1000, 800, c.s.katmanlar)
    v = K.proje_oku(d / "c.fdk")[2][-1].vektor
    assert v["uc"] == ["daire", "daire"] and v["kesik"] == "kesik"
    assert K._cizgi_oku({"kesik": "yok", "uc": ["x", 5], "kap": 3}) == {"uc": ["", ""]} and K._cizgi_oku({"kesik": [0, 0]}) == {}
    c.katman_ekle(kare("kapalı", 100, 100))
    assert c.cizgi_tur.isHidden() and c.uclar[0].isHidden()
    kapat(c)


SVG = '''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="600" height="400" viewBox="0 0 300 200">
<style>.k{fill:#c33;stroke:navy} #z{fill:rgb(20,160,90)}</style>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff0"/><stop offset="1" stop-color="#00f"/></linearGradient>
<radialGradient id="r"><stop offset="0" stop-color="white"/><stop offset="1" stop-color="purple"/></radialGradient>
<clipPath id="c"><circle cx="40" cy="160" r="25"/></clipPath><g id="u"><rect width="14" height="14"/><circle cx="7" cy="7" r="4" fill="orange"/></g></defs>
<rect width="300" height="200" fill="#eee"/>
<rect class="k" x="10" y="10" width="50" height="30" rx="8" stroke-width="3"/>
<ellipse id="z" cx="100" cy="30" rx="28" ry="15" transform="rotate(20 100 30)"/>
<path d="M150 10h40v30h-40z M160 18h20v14h-20z" fill="url(#g)"/>
<path d="M150 50h40v30h-40z M160 58h20v14h-20z" fill="url(#g)" fill-rule="evenodd"/>
<circle cx="230" cy="35" r="25" fill="url(#r)"/>
<path d="M10 90a20 12 30 1 0 30 0c5 20 20 20 30 0s20-20 30 0q10 20 20 0t20 0" fill="none" stroke="#080" stroke-width="4" stroke-linecap="round" stroke-dasharray="8 6"/>
<g opacity=".5" transform="translate(200 90) skewX(20) scale(1.5)"><use xlink:href="#u"/><use xlink:href="#u" x="20" fill="teal"/></g>
<g clip-path="url(#c)"><rect x="10" y="130" width="60" height="30" fill="red"/><path d="M10 170H80" stroke="blue" stroke-width="8"/></g>
<path d="M150 10" transform="translate(-20 130)"/>
<polygon points="120,130 140,180 95,150 145,150 100,180" fill="#444"/>
<polyline points="170,130 190,180 210,130" fill="none" stroke="crimson" stroke-width="8" stroke-linejoin="bevel"/>
<text x="260" y="150" font-size="20" text-anchor="middle" font-family="DejaVu Sans" fill="#222">Ab<tspan fill="red" font-weight="bold">Cd</tspan></text>
<text x="225" y="185" font-size="14" font-family="DejaVu Sans" transform="rotate(-10 225 185)">eğik yazı</text>
</svg>'''.replace("DejaVu Sans", "Segoe UI" if sys.platform == "win32" else "DejaVu Sans")


def test_svg_ac(d, cek):
    w, h, L, uyari = V.oku(SVG.encode())
    assert (w, h, len(L), uyari) == (600, 400, 18, []) and [k.ad for k in L if k.grup == L[-3].grup] == ["Ab", "Cd"]
    im = K.birlestir(L, w, h)
    for x, y, renk in ((60, 50, "#cc3333"), (60, 18, "#000080"), (200, 60, "#14a05a"), (340, 45, None), (340, 130, "#eeeeee"), (460, 70, "#ffffff"), (30, 270, "#eeeeee"), (80, 300, "#ff0000"), (80, 340, "#0000ff"), (240, 310, "#444444")):
        r = im.pixelColor(x, y)
        assert renk is None and r.name() != "#eeeeee" or max(abs(a - b) for a, b in zip(r.getRgb(), QColor(renk or r).getRgb())) < 12, (x, y, r.name())
    yeniden = V.oku(K.svg(L, w, h).encode())[2]  # kendi yazdığımız SVG aynı görünümle geri açılır
    fark = np.abs(K.dizi(im).astype(int) - K.dizi(K.birlestir(yeniden, w, h))).max(axis=2)
    print("svg farkı", fark.mean(), fark[260:, 400:].mean())  # ikincisi yazıların yeri: yazı geri açılınca yol olur, Windows'ta kenarları biraz oynar
    assert fark[:, :400].mean() < 0.6 and fark.mean() < 1.5, (fark.mean(), fark[:, :400].mean(), [round(float(x.mean()), 2) for x in np.hsplit(fark, 6)])
    # yolun bitişik yazımı, yay bayrakları, kısaltılmış komutlar
    r = V.yol_oku("m10 10h10v10H10zm20-5a5 5 0 0110 0q5 5 10 0t10 0s1-1 2 0").boundingRect()
    assert abs(r.right() - 62) < 0.01 and abs(r.top()) < 0.1, r
    assert V.renk("#f008") == ("#ff0000", 0x88 / 255) and V.renk("rgba(0, 128, 255, .5)") == ("#0080ff", 0.5) and V.renk("hsl(120 100% 50%)") == ("#00ff00", 1.0) and V.renk("none") is None
    for bozuk in (b"<svg", b"<html/>", b"<svg xmlns='http://www.w3.org/2000/svg'/>"):
        try:
            V.oku(bozuk)
            raise SystemExit("bozuk SVG açıldı")
        except ValueError:
            pass
    dongu = b"<svg xmlns='http://www.w3.org/2000/svg'><g id='a'><use href='#a'/></g></svg>"
    try:
        V.oku(dongu)
        raise SystemExit("sonsuz döngü")
    except ValueError:
        pass
    assert "resimler" in V.oku(b"<svg xmlns='http://www.w3.org/2000/svg'><image href='file:///c:/a.png' width='5' height='5'/><rect width='9' height='9'/></svg>")[3][0]
    # pencerede: aç, çizime ekle, geri al; SVG'nin üstüne yazılmaz
    (d / "ornek.svg").write_text(SVG, encoding="utf-8")
    c = Cizim()
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.resize(1280, 800)
    c.show()
    c.proje_yukle(str(d / "ornek.svg"))
    assert (c.s.w, c.s.h, len(c.s.katmanlar), c.proje) == (600, 400, 18, None) and c.s.katmanlar[0].ad == "Arka plan" and c.s.katmanlar[0].im
    cek(c, "77_svg")
    c._resim_ekle(str(d / "ornek.svg"))
    assert len(c.s.katmanlar) == 36 and len({k.grup for k in c.s.katmanlar[18:]}) == 1
    c.git(-1)
    assert len(c.s.katmanlar) == 18
    kapat(c)


def test_kalem_halkasi():
    """Tulpar'da sağ tık halkayı açar; kalemde noktanın üstünde nokta siler. Ulukayın'da açılmaz."""
    c = kur(kare("a", 100, 100), sinif=Cizim)
    s = c.s

    def acik():
        return [h for h in s.findChildren(halka.Halka) if not h.kapaniyor]

    def ac(x, y, tus=Qt.NoModifier):
        QTest.mousePress(s, Qt.RightButton, tus, ekran(c, x, y))
        h, = acik()
        QTest.qWait(350)
        return h, {d.ad: no for no, d, *_ in h._dilimler()}
    h, no = ac(600, 600)
    assert len(no) == 9 + 12 + 4
    h.sec(no["Kırmızı"])  # Taşı'da seçili şekle de uygulanır
    assert s.katman().vektor["dolgu"] == "#d64541" == s.renk.name() and h.dilim(no["Kırmızı"]).secili and not h.kapaniyor
    h.sec(no["Ok"])
    QTest.qWait(200)
    assert s.arac == "sekil" and s.sekil_tur == "ok" and not acik()
    h, no = ac(600, 600)
    h.sec(no["Mavi"])
    h.sec(no["Kalın"])
    assert s.katman().vektor["dolgu"] == "#d64541" and s.renk.name() == "#3f6fd8" and s.kalinlik == 8, "başka araçta yalnız yeni çizilecek"
    h.sec(no["Kalem"])
    QTest.qWait(200)
    for x, y in ((300, 500), (500, 500), (500, 700)):
        bas(c, x, y)
        QTest.qWait(450)  # çift tıklama sayılmasın
    n = s.katman().vektor["yollar"][0]["n"]
    assert len(n) == 3 and s.katman().vektor["cizgi"] == "#3f6fd8"
    QTest.mouseClick(s, Qt.RightButton, Qt.NoModifier, ekran(c, 500, 500))
    assert len(n) == 2 and not acik(), "nokta silme bozulmadı"
    h, _ = ac(300, 500, Qt.ControlModifier)
    assert len(n) == 2
    h.kapat(True)
    h, _ = ac(800, 200)
    h.kapat(True)
    kapat(c)
    p = kur(kare("a", 100, 100))
    QTest.mouseClick(p.s, Qt.RightButton, Qt.NoModifier, ekran(p, 600, 600))
    assert not p.s.findChildren(halka.Halka)


def test_kutu_cek():
    """Sayı kutusu basılı tutulup çekilince değer akar; bütün çekiş tek geri alma adımıdır."""
    c = kur(kare("a", 100, 100), sinif=Cizim)
    k, o = c.s.katman(), c.yer_kutu["x"]
    L, ilk, sira = o.lineEdit(), o.value(), c.sira

    def fare(tur, x, dugme=Qt.NoButton, tus=Qt.NoModifier):
        # ekrandaki yeri biz veririz: GitHub'ın dar ekranında kutu ekranın dışında kalır, orada imleç öbür kenara atlar
        QApplication.sendEvent(L, QMouseEvent(tur, QPointF(20 + x, 8), QPointF(400 + x, 300), dugme, Qt.LeftButton, tus))

    def cek(*xler, tus=Qt.NoModifier):
        fare(QEvent.MouseButtonPress, 0, Qt.LeftButton)
        for x in xler:
            fare(QEvent.MouseMove, x, tus=tus)
            QTest.qWait(450)  # beklenirse de adım bölünmez
        assert c.sira == sira
        fare(QEvent.MouseButtonRelease, xler[-1], Qt.LeftButton)
    cek(5, 25, 45)
    assert o.value() == ilk + 40 and abs(k.x - 190) < 1, (o.value(), ilk, k.x)
    assert c.sira == sira + 1 and not o.hasFocus() and not L.hasSelectedText(), (c.sira, sira, o.hasFocus(), L.selectedText())
    c.git(-1)
    assert o.value() == ilk and c.sira == sira
    cek(-5, -25, tus=Qt.ShiftModifier)
    assert o.value() == ilk - 200
    c.git(-1)
    cek(5, 25, tus=Qt.ControlModifier)
    assert abs(o.value() - ilk - 2) < 0.01
    c.git(-1)
    # yalnız tıklanınca elle yazılır, çift tıklama seçer
    QTest.mouseClick(L, Qt.LeftButton, Qt.NoModifier, QPoint(20, 8))
    assert o.value() == ilk and c.sira == sira
    o.selectAll()
    QTest.keyClicks(L, "300")
    QTest.keyClick(L, Qt.Key_Return)
    assert o.value() == 300
    QTest.qWait(500)
    assert c.sira == sira + 1
    kapat(c)


def test_harf(d):
    y = {"metin": "Aralık", "font": "Segoe UI", "boy": 60, "renk": "#000000", "kalin": False, "italik": False}
    for ek in ({}, {"kenar": 3}, {"kavis": 40}):
        a, b = (K.Katman("y", 500, 300, yazi={**y, **ek, "harf": h}) for h in (0, 50))
        en = [k._yazi_yolu().boundingRect().width() for k in (a, b)]
        assert en[1] > en[0] + 100 and b.boyut()[0] > a.boyut()[0] + 100, (ek, en)
    a, b = (S.Metin("y", 500, 300, yazi={**y, **S.KUTU, "en": 260, "yuk": 400, "metin": "bir iki üç dört", "harf": h}) for h in (0, 50))
    assert len(b.duzen()[0]) > len(a.duzen()[0]), "kutulu metin aralığa göre satır atlar"
    K.proje_yaz(d / "h.fdk", 1000, 800, [b])
    assert K.proje_oku(d / "h.fdk", S.Metin)[2][0].yazi["harf"] == 50


def test_yazi_gorunusu(d, cek):
    """Ülgen, Tulpar ve Ulukayın'da yazıya geçiş, gölge ve dış çizgi panelden verilir; yazı yerinden oynamaz, PDF ve SVG'de vektör kalır."""
    yazi = {"metin": "HHHHHH", "font": "Montserrat", "boy": 160, "renk": "#ff0000", "kalin": True, "italik": False}
    for ad, sinif, tur in (("ulgen", K.Studyo, K.Katman), ("tulpar", Cizim, K.Katman), ("ulukayin", S.Sayfa, S.Metin)):
        if sinif is S.Sayfa:
            p = pencere()
        else:
            p = kur(sinif=Cizim) if sinif is Cizim else K.Studyo()
            if sinif is K.Studyo:
                p.setAttribute(Qt.WA_DontShowOnScreen)
                p.resize(1280, 800)
                p.show()
                p.belge_ac(1000, 800, [K.Katman("zemin", 500, 400, foto(1000, 800))], "x")
        assert p.yazi_gor_panel.isHidden(), ad
        k = tur("y", p.s.w / 2, p.s.h / 2, yazi={**(S.KUTU if tur is S.Metin else {}), **yazi})
        p.katman_ekle(k)
        orta = k.x, k.y
        if isinstance(p, Cizim):
            p.diger_d.click()
        assert not p.yazi_gor_panel.isHidden() and not p.yazi_golge.isHidden() and p.yazi_kenar_renk.isHidden()
        p.efekt_tur.setCurrentIndex(p.efekt_tur.findData("gecis"))
        p.efekt_tur.activated.emit(p.efekt_tur.currentIndex())
        p._efekt_ayarla("renk", "#0000ff")
        im, r = K.birlestir([k], p.s.w, p.s.h), k.matris().map(k._yazi_yolu()).boundingRect()
        renkler = [im.pixelColor(x, y) for y in (round(r.center().y() + r.height() * 0.3),) for x in range(round(r.left()), round(r.right())) if im.pixelColor(x, y).alpha() == 255]
        assert renkler[3].red() > 230 and renkler[-3].blue() > 230 and 90 < renkler[len(renkler) // 2].red() < 165, ad
        p.yazi_kenar._yeni(6)
        p.yazi_golge.click()
        assert k.yazi["kenar"] == 6 and type(k.yazi["kenar"]) is int and k.yazi["golge"] and not p.yazi_kenar_renk.isHidden()
        assert abs(k.x - orta[0]) < 0.01 and abs(k.y - orta[1]) < 0.01, ad
        im = K.birlestir([k], p.s.w, p.s.h)
        assert im.pixelColor(round(r.right() + 4), round(r.center().y())).name() == "#000000", "dış çizgi"
        assert 0 < im.pixelColor(round(r.right() + 13), round(r.bottom() + 10)).alpha() < 255, "geçişli yazının gölgesi de olur"
        p.adim()
        cek(p, f"77_yazi_{ad}")
        p.git(-1)
        assert not p.s.katman().yazi.get("golge"), ad
        p.git(1)
        k = p.s.katman()
        assert k.yazi["golge"] and k.yazi["efekt"]["tur"] == "gecis"
        K.proje_yaz(d / "yg.fdk", p.s.w, p.s.h, [k])
        assert K.proje_oku(d / "yg.fdk", tur)[2][0].yazi["efekt"] == k.yazi["efekt"]
        p.yazi_golge.click()
        s = K.svg([k], p.s.w, p.s.h)
        assert "<linearGradient" in s and "<image" not in s and s.count("url(#r0)") == 1, ad
        a, b = K.birlestir([k], p.s.w, p.s.h), K.bos(p.s.w, p.s.h)
        c = QPainter(b)
        QSvgRenderer(s.encode()).render(c)
        c.end()
        y = round(r.center().y())
        for x in range(round(r.left()) + 12, round(r.right()), 60):
            assert abs(a.pixelColor(x, y).red() - b.pixelColor(x, y).red()) < 12, (ad, x)
        if sinif is S.Sayfa:
            p.adim()
            S.pdf_yaz(d / "yg.pdf", p._belge())
            S.pdf_yaz(d / "ygc.pdf", p._belge(), cmyk=True)
            assert b"/Subtype /Image" not in (d / "yg.pdf").read_bytes() and b"DeviceRGB" not in (d / "ygc.pdf").read_bytes()
        p.efekt_tur.setCurrentIndex(p.efekt_tur.findData("bos"))
        p.efekt_tur.activated.emit(p.efekt_tur.currentIndex())
        assert p.yazi_kenar.isHidden() and p.yazi_golge.isHidden() and set(p.efekt_kutu) == {"kalin"}
        p.efekt_sec(None)
        assert p.efekt_panel.isHidden() and not k.yazi["efekt"]
        k.kilit = True
        p._katman_goster()
        assert not p.yazi_gor_panel.isEnabled()
        p._bekleyeni_yaz()
        kapat(p)


def test_yolda_yazi(d, cek):
    """Yazı çizginin ve şeklin kenarına oturur; yazısı da yolu da değişince yol tuvalde yerinde kalır."""
    yazi = {"metin": "HHHH", "font": "Montserrat", "boy": 40, "renk": "#ff0000", "kalin": True, "italik": False}
    p = kur(sinif=Cizim)
    assert p.yol_kart.isHidden()
    cizgi = K.vektor_katmani("cizgi", [{"kapali": False, "n": [[700, 100, 0, 0, 0, 0], [700, 700, 0, 0, 0, 0]]}], None, "#000000", 4)
    p.katman_ekle(cizgi)
    p.katman_ekle(K.Katman("HHHH", 200, 100, yazi=dict(yazi)))
    p.yola_oturt()
    assert len(p.s.katmanlar) == 3, "çizgi seçili değilken bir şey olmaz"
    p.s.ek = [cizgi, p.s.katman()]
    p._yer_goster()
    assert not p.yola_d.isHidden() and p.yol_bas.isHidden()
    p.s.katman().olcek = 2.0
    p.yola_oturt()
    k = p.s.katman()
    assert len(p.s.katmanlar) == 2 and k.yazi["yol"]["bas"] == 50 and not p.yol_bas.isHidden() and p.yola_d.isHidden()

    def kutu():
        return k.matris().map(k._yazi_yolu()).boundingRect()

    def uclar():
        T = k.yol_matrisi()
        return [((q := T.map(QPointF(*n[:2]))).x(), q.y()) for n in k.yollar()[0]["n"]]
    r = kutu()  # aşağı inen yolda yazı da aşağı iner, tabanı yolun soluna değil sağına bakar
    assert r.height() > 2.5 * r.width() and 700 < r.left() < 712 and abs(r.center().y() - 400) < 6, r
    ilk = uclar()
    assert np.abs(np.subtract(ilk, [(700, 100), (700, 700)])).max() < 0.01
    assert not k.isabet(QPointF(700, 120), 5) and k.isabet(r.center(), 5)
    for deg in ({"metin": "HH\nHHHHHH"}, {"boy": 60}, {"kenar": 8}):
        p._yazi_uygula(k, deg)
        assert np.abs(np.subtract(uclar(), ilk)).max() < 0.01, deg
    p._yazi_uygula(k, {**yazi, "kenar": 0})
    p.yol_bas._yeni(25)
    assert abs(kutu().center().y() - 250) < 6
    p.yol_ters.click()
    assert k.yazi["yol"]["ters"] and kutu().right() < 700 and abs(kutu().center().y() - 250) < 6, "öbür yana geçince yeri değişmez"
    p.adim()
    # Kalem yazının yolunu düzenler
    p._arac("kalem")
    cek_birak(p, (700, 700), (900, 600))
    k = p.s.katman()
    assert np.abs(np.subtract(uclar(), [(700, 100), (900, 600)])).max() < 3 and len(p.s.katmanlar) == 2
    p.git(-1)
    k = p.s.katman()
    assert np.abs(np.subtract(uclar(), ilk)).max() < 0.01
    # kayıt, SVG, Ulukayın'ın yazısı ve PDF
    once = K.dizi(K.birlestir([k], 1000, 800)).astype(int)
    K.proje_yaz(d / "yol.fdk", 1000, 800, [k])
    for tur in (K.Katman, S.Metin):
        o = K.proje_oku(d / "yol.fdk", tur)[2][0]
        assert np.abs(K.dizi(K.birlestir([o], 1000, 800)).astype(int) - once).max() <= 2, tur
    s = K.svg([k], 1000, 800)
    assert "<image" not in s and "<text" not in s
    sekil = K.yazidan_sekil(k)[0]
    assert np.abs(K.dizi(K.birlestir([sekil], 1000, 800)).astype(int) - once).mean() < 0.5
    p._arac("tasi")
    p.yoldan_ayir()
    assert [bool(x.vektor) for x in p.s.katmanlar] == [False, True, False] and not p.s.katman().yazi.get("yol") and p.yol_kart.isHidden()
    # kapalı şekil: en üstünde, düz okunur ve şekil yerinde kalır
    daire = K.sekil_katmani("daire", "elips", QPointF(200, 200), QPointF(600, 600), 1, True, QColor("#00aa00"))
    p.katman_ekle(daire)
    p.katman_ekle(K.Katman("HHHH", 200, 100, yazi=dict(yazi)))
    n, p.s.ek = len(p.s.katmanlar), [daire, p.s.katman()]
    p.yola_oturt()
    k = p.s.katman()
    r = kutu()
    assert len(p.s.katmanlar) == n and abs(r.center().x() - 400) < 4 and 140 < r.top() < 200 and k.aci == 0
    assert not k.isabet(QPointF(400, 400), 5), "çemberin içine tıklamak yazıyı seçmez"
    cek(p, "78_yolda_yazi")
    for boz in ({"yollar": []}, {"bas": float("nan")}, {"uzak": "x"}):
        b = k.kopya()
        b.yazi["yol"].update(boz)
        K.proje_yaz(d / "bozuk.fdk", 100, 100, [b])
        try:
            K.proje_oku(d / "bozuk.fdk")
        except ValueError:
            continue
        raise AssertionError(boz)
    kapat(p)


def test_firca(d, cek):
    """Elle çizilen iz az noktalı bir çizgi olur; kalınlığı uca, basınca ya da yöne göre değişir ve her yerde aynı çizilir."""
    p = kur(sinif=Cizim)
    p._arac("vfirca")
    assert not p.uc_profil.isHidden() and not p.kalinlik.isHidden()
    p.kalinlik._yeni(40)

    def vurus(y, basinc=lambda t: 1.0):
        iz = [(QPointF(100 + 8 * i, y + 40 * np.sin(i / 16)), basinc(i / 100)) for i in range(101)]
        p.s.firca_cizildi.emit(iz)
        return p.s.katman()

    def kalinlik(k, x):
        """Kapladığı yerin x sütunundaki yüksekliği."""
        im = K.dizi(K.birlestir([k], 1000, 800))
        return (im[:, x, 3] > 127).sum()
    n = len(p.s.katmanlar)
    cek_birak(p, (100, 700), (900, 700))
    k = p.s.katman()
    assert len(p.s.katmanlar) == n + 1 and k.ad == "Fırça" and len(k.vektor["yollar"][0]["n"]) == 2, "düz çizgi iki nokta"
    p.git(-1)
    k = vurus(400)
    assert len(k.vektor["yollar"][0]["n"]) < 12
    assert kalinlik(k, 110) < 16 and kalinlik(k, 500) > 34 and kalinlik(k, 890) < 16
    p.profil.setCurrentText("Ortası ince")
    p._profil_yaz("Ortası ince")
    assert kalinlik(k, 110) > 30 and kalinlik(k, 500) < 25
    p._profil_yaz("Kaligrafi ucu")
    p.diger_d.click()
    assert k.vektor["profil"] is None and not p.yassi.isHidden() and p.cizgi_tur.isHidden()
    p.yassi._yeni(0)  # yatay uç yatay çizgiyi inceltir
    assert kalinlik(k, 500) < 30
    p._profil_yaz("Düzgün kalınlık")
    assert not K.degisken(k.vektor) and not p.cizgi_tur.isHidden() and p.yassi.isHidden()
    b = vurus(400, lambda t: 0.1 + 0.9 * t)
    assert p.profil.currentText() == "Elle çizilmiş" and kalinlik(b, 200) < kalinlik(b, 500) < kalinlik(b, 850)
    # kaydetme, SVG ve şekil işlemi kalınlığı korur
    K.proje_yaz(d / "firca.fdk", 1000, 800, [b])
    y = K.proje_oku(d / "firca.fdk")[2][0]
    assert y.vektor["profil"] == b.vektor["profil"]
    im = K.bos(1000, 800)
    c = QPainter(im)
    QSvgRenderer(K.svg([b], 1000, 800).encode()).render(c)
    c.end()
    fark = np.abs(K.dizi(im).astype(int) - K.dizi(K.birlestir([b], 1000, 800)))[..., 3]
    assert (fark > 60).mean() < 0.001, (fark > 60).mean()
    # dokunma nokta bırakır, araç değişince yarım iz kalmaz
    p.s.firca_cizildi.emit([(QPointF(300, 200), 1.0)])
    assert p.s.katman().vektor["dolgu"] and abs(kalinlik(p.s.katman(), 300) - 40) < 3
    p.s.iz = [(QPointF(1, 1), 1.0)]
    p._arac("tasi")
    assert p.s.iz is None and p.uc_profil.isHidden()
    cek(p, "79_firca")
    kapat(p)


def test_desen_sembol(d, cek):
    """Desen şeklin içine döşenir, sembolün kopyaları birlikte değişir; ikisi de kaydedilir, SVG'ye vektör yazılır, çevrilince doğru görünür."""
    import desen
    import desenpencere as DP
    p = kur(sinif=Cizim)
    p.VERI = d / "desen"
    renk, adlar = QColor("#c03028"), []
    p._ad_sor = lambda *a: adlar.pop()

    def resim(L):
        return K.dizi(K.birlestir(L, 1000, 800)).astype(int)
    for ad in desen.HAZIR:
        x = desen.hazir(ad, renk.name())
        assert K.desen_oku(json.loads(json.dumps(x))) == x and not DP.desen_simgesi(x).isNull()
    k = K.sekil_katmani("kutu", "elips", QPointF(100, 100), QPointF(500, 500), 1, True, QColor("#ffffff"))
    p.katman_ekle(k)
    assert not p.dolgu_tur.isHidden() and p.desen_kart.isHidden()
    p.desen_uygula(desen.hazir("Nokta", renk.name()))
    k = p.s.katman()
    a = resim([k])
    kirmizi = (a[..., 2] > 150) & (a[..., 1] < 90) & (a[..., 3] > 200)
    assert 0.03 < kirmizi[100:500, 100:500].mean() < 0.12 and not a[:98].any() and not a[105:130, 105:130].any(), "desen şeklin dışına taşmaz"
    assert not p.desen_kart.isHidden() and p.dolgu_tur.d["desen"].isChecked() and p.desen_tugla.isChecked()
    p.desen_olcek._yeni(5)
    k.vektor["desen"]["olcek"] = 1
    assert len(desen.yerler(k.vektor["desen"], 400, 400)) < 1.3 * desen.EN_COK, "çok sık desen kasmaz"
    p._desen_yaz(olcek=150, aci=20)
    k.vektor["dolgu"] = None
    assert k.isabet(QPointF(300, 300), 2), "boş yerine tıklamak da seçer"
    # yazılı sembol ve ondan desen
    daire = K.sekil_katmani("daire", "elips", QPointF(600, 100), QPointF(800, 300), 1, True, QColor("#2e8c94"))
    p.katman_ekle(daire)
    p.katman_ekle(K.Katman("AB", 700, 200, yazi={"metin": "AB", "font": "Montserrat", "boy": 60, "renk": "#ffffff", "kalin": True, "italik": False}))
    p.s.ek = [daire]
    once, n = resim(p.s.katmanlar), len(p.s.katmanlar)
    adlar[:] = ["Rozet"]
    p.desen_yap()
    adlar[:] = ["Rozet"]
    p.sembol_yap()
    s = p.s.katman()
    assert len(p.s.katmanlar) == n - 1 and s.vektor["sembol"]["ad"] == "Rozet" and (np.abs(resim(p.s.katmanlar) - once) > 60).mean() < 0.0005
    assert not p.sembol_kart.isHidden() and p.vektor_panel.isHidden() and p.desen_kart.isHidden() and s.yollar() is None
    assert s.isabet(QPointF(700, 120), 2) and not s.isabet(QPointF(605, 105), 2)
    p.sembol_koy(p._kitap("semboller", K.sembol_oku).ogeler["Rozet"])
    s2 = p.s.katman()
    s2.x, s2.y, s2.aci, s2.olcek, s2.opaklik = 750, 600, 30, 0.7, 0.5
    p.adim()
    s2 = p.s.katman()
    # kaydetme ve SVG (Qt SVG'de kırpma bilmediği için desenlisi metinden bakılır)
    K.proje_yaz(d / "sembol.fdk", 1000, 800, p.s.katmanlar)
    o = K.proje_oku(d / "sembol.fdk")[2]
    assert np.abs(resim(o) - resim(p.s.katmanlar)).max() <= 1
    im, s2.opaklik = K.bos(1000, 800), 1.0  # Qt'nin SVG okuyucusu grubun opaklığını parçalara ayrı ayrı uygular
    c = QPainter(im)
    QSvgRenderer(K.svg([s, s2], 1000, 800).encode()).render(c)
    c.end()
    assert (np.abs(K.dizi(im).astype(int) - resim([s, s2]))[..., 3] > 60).mean() < 0.001
    metin = K.svg([k], 1000, 800)
    assert "<clipPath" in metin and metin.count("<use") == len(desen.yerler(k.vektor["desen"], *k.boyut())) and "<image" not in metin
    # çevirmek görüntüyü aynalar
    for i in [next(i for i, y in enumerate(p.s.katmanlar) if y is x) for x in (s2, k)]:
        x, p.s.aktif = p.s.katmanlar[i], i
        x.x, x.y, x.aci = 500, 400, 0
        once = resim([x])
        p.ayna(True)
        assert (np.abs(resim([p.s.katman()]) - once[:, ::-1])[..., 3] > 60).mean() < 0.002, x.ad
        p.git(-1)
    # açıp değiştirip aynı adla yapınca öbür kopya da değişir
    p.s.aktif = next(i for i, y in enumerate(p.s.katmanlar) if y.vektor and y.vektor.get("sembol"))
    n = len(p.s.katmanlar)
    p.sembol_ac()
    assert len(p.s.katmanlar) == n + 1 and p.son_sembol == "Rozet" and len(p.s.secililer()) == 2
    next(x for x in p.s.secililer() if x.ad == "daire").vektor["dolgu"] = "#00ff00"
    adlar[:] = ["Rozet"]
    p.sembol_yap()
    L = p._kopyalar("Rozet")
    assert len(L) == 2 and all(any(q["vektor"]["dolgu"] == "#00ff00" for q in x.vektor["sembol"]["parcalar"]) for x in L)
    adlar[:] = ["Rozet"]
    p.sembol_yap()
    assert adlar == [] and len(p._kopyalar("Rozet")) == 2 and "içine" in p.statusBar().currentMessage(), "kendi içine girmez"
    cek(p, "80_desen_sembol")
    w = DP.KitapPenceresi(p, "Desen seç", "", {}, p._kitap("desenler", K.desen_oku), DP.desen_simgesi, "Uygula")
    assert w.liste.count() == 1 and w.secilen["ad"] == "Rozet" and not w.sil_d.isHidden()
    w.kitap.yaz("Rozet")
    assert not p._kitap("desenler", K.desen_oku).ogeler
    (p.VERI / "semboller.json").write_text('{"a": 5, "b": {"ad": "b"}}', encoding="utf-8")
    assert p._kitap("semboller", K.sembol_oku).ogeler == {}
    kapat(p)


def test_yuzeyler(d, cek):
    """Bir çizimde birden çok yüzey: üstündekiler yüzeyiyle gider, boy geri alınır, her yüzey ayrı dosya olur."""
    import yuzey as Y
    from PyQt5.QtWidgets import QMessageBox
    p = kur(kare("a", 100, 100), kare("b", 300, 100), sinif=Cizim)
    s = p.s
    bir = K.dizi(K.birlestir(s.katmanlar, 1000, 800)).copy()
    w = Y.YuzeyListesi(p, p._yuzey_listesi())
    assert [(x["ad"], x["w"], x["h"], x["renk"]) for x in w.L] == [("Yüzey 1", 1000, 800, "#ffffff")] and not w.sil_d.isEnabled()
    p.yuzeyleri_yaz(w.L)
    assert not Y.yuzeyler(s.katmanlar), "değişmeyen liste belgeye dokunmaz"
    w.ekle()
    w._hazir_sec(3)
    w.saydam.click()
    w.ad.setText("Hikâye: 1")
    w._yaz()
    w.liste.setCurrentRow(0)
    w.cogalt()
    p.yuzeyleri_yaz(w.L)
    L = Y.yuzeyler(s.katmanlar)
    assert [k.ad for k in L] == ["Yüzey 1", "Yüzey 3", "Hikâye: 1"] and [Y.yeri(k).width() for k in L] == [1000, 1000, 1080]
    assert s.h == 1920 and s.w == Y.yeri(L[2]).right() + 1 and [k.ad for k in s.katmanlar[3:]] == ["a", "b", "a", "b"]
    for k in L[:2]:
        en, boy, icinde = Y.kes(s.katmanlar, k)
        assert (en, boy) == (1000, 800) and np.abs(K.dizi(K.birlestir(icinde, en, boy)).astype(int) - bir).max() <= 1
    p.git(-1)
    assert (s.w, s.h) == (1000, 800) and not s.yuzeyli
    p.git(1)
    assert s.h == 1920 and s.yuzeyli
    cek(p, "81_yuzeyler")
    # yüzey yerinden oynamaz, kilidi açılmaz; yeni öğe seçilinin yüzeyine gelir
    s.aktif = 2
    p.kilitle()
    assert s.katman().kilit and Y.yuzeyler([s.katman()])
    p.ikon_ekle("Yıldız")
    assert Y.sahipler(s.katmanlar)[id(s.katman())].ad == "Hikâye: 1"
    # öndeki yüzey küçülünce sonrakiler kayar, üstündekiler de
    L = p._yuzey_listesi()
    x0, eski = Y.yeri(L[2]["k"]).x(), s.katman().x
    L[0]["w"] = 500
    p.yuzeyleri_yaz(L)
    yeni = Y.yuzeyler(s.katmanlar)
    assert Y.yeri(yeni[2]).x() == x0 - 500 and abs(next(k for k in s.katmanlar if k.ad == "Yıldız").x - (eski - 500)) < 0.01
    # kaydetme ve aktarma
    K.proje_yaz(d / "yuzey.fdk", s.w, s.h, s.katmanlar)
    o = K.proje_oku(d / "yuzey.fdk")
    assert [k.ad for k in Y.yuzeyler(o[2])] == [k.ad for k in yeni] and all(k.kilit for k in Y.yuzeyler(o[2]))
    cikti, soru = d / "yuzeyler", []
    cikti.mkdir()
    for uz in ("png", "svg", "eps"):
        p._aktar(str(cikti / f"is.{uz}"))
    assert sorted(f.name for f in cikti.iterdir()) == sorted(f"is - {ad}.{u}" for ad in ("Yüzey 1", "Yüzey 3", "Hikâye_ 1") for u in ("png", "svg", "eps"))
    im = QImage(str(cikti / "is - Hikâye_ 1.png"))
    assert (im.width(), im.height()) == (1080, 1920) and im.pixelColor(5, 5).alpha() == 0 and im.pixelColor(540, 960).alpha() == 255
    sor, QMessageBox.question = QMessageBox.question, lambda *a: soru.append(a[2]) or QMessageBox.No
    p._aktar(str(cikti / "is.png"))
    QMessageBox.question = sor
    assert len(soru) == 1 and "3 dosya" in soru[0]
    assert p._onizlenen()[2] == 3 and p._onizlenen()[1](1).width() == 1000
    p.belge_birak()
    p.bos_sayfa(640, 480)
    assert (s.w, s.h) == (640, 480)
    kapat(p)


def test_eps(d):
    """EPS'te şekil ve yazı vektör kalır, saydam olanın yeri resme döner; gs varsa görüntü de karşılaştırılır."""
    import desen
    import eps
    import shutil
    import subprocess
    Q = QPointF
    a = K.sekil_katmani("a", "elips", Q(50, 50), Q(350, 350), 1, True, QColor("#2e8c94"))
    a.vektor.update(gecis={"renk": "#f6d25a", "aci": 90, "daire": False}, cizgi="#16141c", kalinlik=8, kesik=[2, 2])
    a.oturt()
    b = K.sekil_katmani("b", "dikdortgen", Q(400, 50), Q(650, 300), 1, True, QColor("#fff0d8"))
    b.vektor["desen"], b.aci = desen.hazir("Yıldız", "#c0392b"), 10
    y = K.Katman("y", 300, 560, yazi={"metin": "Işığ", "font": "Montserrat", "boy": 110, "renk": "#3f6fd8", "kalin": True, "italik": False, "kenar": 6})
    f = K.vektor_katmani("f", [{"kapali": False, "n": [[700, 100, 0, 0, 80, 80], [950, 400, -150, 0, 0, 0]]}], None, "#8a4aa8", 30)
    f.vektor["profil"] = [[0, 0], [0.5, 1], [1, 0]]
    zemin = K.sekil_katmani("z", "dikdortgen", Q(0, 0), Q(1000, 800), 1, True, QColor("#ffffff"))
    L = [zemin, a, b, y, f]
    v = eps.yaz(L, 1000, 800)
    assert v.startswith(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 750 600\n") and b"ImageType" not in v and v.count(b"shfill") == 1
    a.opaklik = 0.6
    v = eps.yaz(L, 1000, 800)
    assert v.count(b"ImageType") == 1
    if gs := shutil.which("gs"):
        (d / "a.eps").write_bytes(v)
        subprocess.run([gs, "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dEPSCrop", "-sDEVICE=png16m", "-r96", "-dGraphicsAlphaBits=4", f"-sOutputFile={d / 'a.png'}", str(d / "a.eps")], check=True)
        fark = np.abs(K.dizi(QImage(str(d / "a.png")).convertToFormat(K.BICIM)).astype(int) - K.dizi(K.birlestir(L, 1000, 800)))[..., :3].max(2)
        assert (fark > 60).mean() < 0.006, (fark > 60).mean()


def test_vektorle(cek):
    """Resim az noktalı şekillere çevrilir: renkler, köşeler ve delik yerinde; beyaz zemin alınmaz, sonuç resmin üstüne oturur."""
    import vektorle
    import vektorlepencere as VP
    Q = QPointF
    L = [K.sekil_katmani("kutu", "dikdortgen", Q(40, 40), Q(300, 240), 1, True, QColor("#2e8c94")), K.sekil_katmani("daire", "elips", Q(200, 120), Q(420, 340), 1, True, QColor("#e8a33d")),
         K.sekil_katmani("beyaz", "elips", Q(260, 180), Q(330, 250), 1, True, QColor("#ffffff")), K.sekil_katmani("çizgi", "cizgi", Q(450, 60), Q(600, 200), 5, False, QColor("#8a4aa8"))]
    zemin = K.bos(640, 400)
    zemin.fill(Qt.white)
    im = K.birlestir([K.Katman("z", 320, 200, zemin), *L], 640, 400)
    k = K.Katman("resim", 320, 200, im)
    S = vektorle.cevir(VP.resmi(k))
    renkler = [QColor(r) for r, _ in S]
    assert len(S) == 4 and all(min(abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue()) for a in renkler) < 12
                               for b in map(QColor, ("#2e8c94", "#e8a33d", "#8a4aa8", "#ffffff"))), [r for r, _ in S]
    assert sum(len(y["n"]) for _, yollar in S for y in yollar) < 110
    kose = [n[:2] for _, yollar in S for y in yollar for n in y["n"]]
    for q in ((40, 40), (300, 40), (40, 240)):
        assert min(np.hypot(n[0] - q[0], n[1] - q[1]) for n in kose) < 0.8, (q, "köşe keskin kalır")
    siyah = vektorle.cevir(VP.resmi(k), siyah=True, esik=80)
    assert [r for r, _ in siyah] == ["#000000"]
    assert vektorle.cevir(np.zeros((20, 20, 4), np.uint8)) == [] and len(vektorle.cevir(np.full((30, 30, 4), 255, np.uint8), zemin=False)) == 1

    # pencere ve çizime koyma: döndürülmüş resmin üstüne oturur
    p = kur(sinif=Cizim)
    assert p.vektorle_d.isHidden()
    k.x, k.y, k.aci, k.olcek = 500, 400, 20, 1.2
    p.katman_ekle(k)
    k = p.s.katman()
    assert not p.vektorle_d.isHidden()
    once = K.dizi(K.birlestir(p.s.katmanlar, 1000, 800)).astype(int)
    w = VP.VektorlePenceresi(p, VP.resmi(k))
    bekle(lambda: w.tamam.isEnabled())
    assert "4 renk" in w.bilgi.text() and not w.renk.isHidden() and w.esik.isHidden()
    w.show()
    cek(w, "82_vektorle_pencere")
    p.vektorleri_koy(k, w.katmanlar(k.matris()))
    w.tur.setCurrentIndex(1)
    w._tur_sec()
    assert not w.tamam.isEnabled() and w.renk.isHidden() and not w.esik.isHidden()
    bekle(lambda: w.tamam.isEnabled())
    assert w.sonuc[0][0] == "#000000"
    w.reject()
    fark = np.abs(K.dizi(K.birlestir(p.s.katmanlar, 1000, 800)).astype(int) - once)[..., :3].max(2)
    assert (fark > 80).mean() < 0.004, (fark > 80).mean()
    assert not p.s.katmanlar[1].gorunur and len(p.s.secililer()) == 4 and len({x.grup for x in p.s.secililer()}) == 1
    cek(p, "83_vektorle")
    kapat(p)


def test_sade_panel(d, cek):
    """Tulpar'ın sağ paneli: dolgunun türü, renk kareleri, "Diğer ayarlar" ve alt menülere ayrılan Katman menüsü."""
    import desen
    p = kur(sinif=Cizim)
    assert p.secili_panel.isHidden() and not p.zemin_renk.isHidden()
    p.zemin_renk.d[2].click()
    assert nokta(p, 5, 5) == p.zemin_renk.L[2]
    for x in (100, 500):
        p.katman_ekle(kare(f"k{x}", x, 100, 300, 300))
    a, b = p.s.katmanlar[-2:]
    assert p.ozet_kart.isHidden() and p.yer_panel.isHidden() and p.karisim_kart.isHidden() and not p.islem_kart.isHidden()
    p.dolgu_renk.d[6].click()
    assert b.vektor["dolgu"] == p.dolgu_renk.L[6] and a.vektor["dolgu"] == "#cc0000"
    p.dolgu_tur.d["gecis"].click()
    p.gecis_renk2.d[0].click()
    assert b.vektor["gecis"]["renk"] == p.gecis_renk2.L[0] and b.vektor["dolgu"] == p.dolgu_renk.L[6] and not p.gecis_aci.isHidden()
    p.desen_uygula(desen.hazir("Nokta", "#ffffff"))
    assert p.dolgu_tur.d["desen"].isChecked() and p.gecis_renk2.isHidden() and p.gecis_aci.isHidden() and not p.desen_kart.isHidden() and p.desen_aci.isHidden()
    p.dolgu_tur.d["ag"].click()
    assert b.vektor["ag"] and not b.vektor["desen"] and p.desen_kart.isHidden()
    p.dolgu_renk.d[3].click()
    assert b.vektor["ag"]["n"][5][2] == p.dolgu_renk.L[3], "ağda renk kareleri seçili noktayı boyar"
    p.dolgu_tur.d["duz"].click()
    assert not any(b.vektor.get(x) for x in ("ag", "desen", "gecis"))
    p.dolgu_renk.d[0].click()
    assert b.vektor["dolgu"] is None and not p.dolgu_tur.isHidden()
    p.cizgi_renk.d[1].click()
    p.cizgi_tur.d["kesik"].click()
    assert b.vektor["cizgi"] == p.cizgi_renk.L[1] and b.vektor["kesik"] == "kesik" and p.cizgi_tur.d["kesik"].isChecked()
    # çoklu seçim: yer ve hizalama kendiliğinden açılır; tür değişince renkler karışmaz
    p.hepsini_sec()
    assert not p.yer_panel.isHidden()
    a.vektor["dolgu"], b.vektor["dolgu"] = "#111111", "#222222"
    p.dolgu_turu_sec("gecis")
    assert (a.vektor["dolgu"], b.vektor["dolgu"]) == ("#111111", "#222222") and a.vektor["gecis"] and b.vektor["gecis"]
    p.diger_d.click()
    assert not p.karisim_kart.isHidden()
    p.diger_d.click()
    k = K.Katman("Aa", 400, 600, yazi={"metin": "Aa", "font": "Montserrat", "boy": 80, "renk": "#ff0000", "kalin": True, "italik": False})
    p.katman_ekle(k)
    assert p.vektor_panel.isHidden() and p.yazi_kenar.isHidden()
    p.yazi_renk.d[5].click()
    next(x for x in p.efekt_izgara.kutucuklar if x.tur == "neon").click()
    assert k.yazi["renk"] == p.yazi_renk.L[5] and k.yazi["efekt"]["tur"] == "neon"
    # menü kısaldı, her eylem duruyor
    m = next(x.menu() for x in p.menuBar().actions() if x.text() == "&Katman")
    adlar = {x.text() for x in m.findChildren(QAction)} | {x.text() for x in p.findChildren(QAction)}
    assert len(m.actions()) < 22 and {"Barkod...", "Yatay çevir", "Semboller...", "Grupla"} <= adlar
    p._bekleyeni_yaz()
    cek(p, "85_sade_panel")
    kapat(p)


def test_ag_gecisi(d, cek):
    """Ağın noktaları renklerini şekle yayar; sürüklenir, çoğaltılır, kaydedilir, çevrilir ve dışa aktarılır."""
    import agrenk
    import eps
    p = kur(sinif=Cizim)
    k = K.sekil_katmani("top", "elips", QPointF(200, 200), QPointF(600, 500), 1, True, QColor("#d64541"))
    p.katman_ekle(k)
    assert p.ag_kart.isHidden()
    p.dolgu_tur.d["ag"].click()
    assert not p.ag_kart.isHidden()

    def ag():
        return p.s.katman().vektor["ag"]

    def yer_(i):
        q = p.s.katman().matris().map(QPointF(*ag()["n"][i][:2]))
        return q.x(), q.y()

    def renk(L, x, y):
        return QColor(K.birlestir(L, 1000, 800).pixel(round(x), round(y)))

    def yakin(a, b, pay=40):
        return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) < pay
    assert p.s.agli() and p.s.ag_nokta == 5 and p.gecis_renk2.isHidden() and p.ag_duzenle_d.isChecked()
    ag()["n"][5][2] = "#3f6fd8"
    p.adim()
    assert yakin(renk([p.s.katman()], *yer_(5)), QColor("#3f6fd8")) and yakin(renk([p.s.katman()], 400, 210), QColor("#d64541"))
    assert K.birlestir([p.s.katman()], 1000, 800).pixelColor(205, 205).alpha() == 0, "şeklin dışına taşmaz"
    eski, n = yer_(5), len(p.gecmis)
    cek_birak(p, eski, (360, 330))
    assert np.abs(np.subtract(yer_(5), (360, 330))).max() < 3 and len(p.gecmis) == n + 1 and p.s.ag_nokta == 5
    assert yakin(renk([p.s.katman()], 360, 330), QColor("#3f6fd8"))
    cek(p, "84_ag_gecisi")
    # satır ve sütun eklemek görünüşü pek değiştirmez
    once = K.dizi(K.birlestir([p.s.katman()], 1000, 800)).astype(int)
    p.ag_en._yeni(7)
    assert ag()["en"] == 7 and len(ag()["n"]) == 28
    assert np.abs(K.dizi(K.birlestir([p.s.katman()], 1000, 800)).astype(int) - once).mean() < 3
    p.adim()
    # kaydetme, ayna, SVG, EPS
    k = p.s.katman()
    once = K.dizi(K.birlestir([k], 1000, 800)).astype(int)
    K.proje_yaz(d / "ag.fdk", 1000, 800, [k])
    assert np.abs(K.dizi(K.birlestir(K.proje_oku(d / "ag.fdk")[2], 1000, 800)).astype(int) - once).max() <= 1
    k.x = 500
    once = K.dizi(K.birlestir([k], 1000, 800)).astype(int)
    p.ayna(True)
    fark = np.abs(K.dizi(K.birlestir([p.s.katman()], 1000, 800)).astype(int)[:, ::-1] - once)
    assert (fark > 40).mean() < 0.002
    assert "<pattern" in K.svg([k], 1000, 800) and b"ImageType" in eps.yaz([k], 1000, 800)
    # nokta oynatınca ağ şekilden kaymaz
    k = p.s.katman()
    once = yer_(3)
    k.vektor["yollar"][0]["n"][0][0] -= 60
    k.oturt()
    assert np.abs(np.subtract(yer_(3), once)).max() < 0.01
    # dışarı tıklamak bitirir, kaldırınca düz renk döner
    bas(p, 950, 750)
    assert not p.s.ag_kipi and not p.ag_duzenle_d.isChecked()
    p.s.aktif = len(p.s.katmanlar) - 1
    p._katman_goster()
    p._vektor_yaz(ag=None)
    assert yakin(renk([p.s.katman()], 400, 350), QColor("#d64541"), 4) and p.dolgu_tur.d["duz"].isChecked() and p.ag_kart.isHidden()
    p._vektor_yaz(gecis={"renk": "#000000", "aci": 0, "daire": False})
    p.ag_ekle()
    assert ag()["n"][0][2] != ag()["n"][3][2] and not p.s.katman().vektor.get("gecis"), "renk geçişiyle başlar"
    for boz in ({"en": 1}, {"n": []}, {"en": 40}):
        try:
            agrenk.oku({**ag(), **boz}, float, str)
        except ValueError:
            continue
        raise AssertionError(boz)
    kapat(p)


def test_yazidan_sekil(cek):
    """Şekle çevrilen yazı aynı yerde ve aynı görünür, noktaları düzenlenir; her efektin parçaları gruplu gelir."""
    yazi = {"metin": "Işığ&\n8 öB", "font": "Montserrat", "boy": 150, "renk": "#c03028", "kalin": True, "italik": False, "kenar_renk": "#103060"}
    p = kur(sinif=Cizim)
    zemin = p.s.katmanlar[0]

    def fark(a, b):
        x, y = (K.dizi(K.birlestir([zemin, *L], 1000, 800)).astype(int) for L in (a, b))
        return np.abs(x - y)[..., :3].max(2)
    for ek, n in (({}, 1), ({"kenar": 8}, 2), ({"kavis": 45}, 1), ({"kavis": -60, "kenar": 5}, 2), ({"harf": -14}, 1),  # sıkışan harfler üst üste biner
                  *(({"efekt": E.yeni(t, yazi["renk"])}, m) for t, m in (("gecis", 1), ("bos", 1), ("kayik", 2), ("yanki", 3), ("cift", 3), ("zemin", 2))),
                  ({"kavis": 50, "efekt": E.yeni("zemin", "#c03028")}, 2)):
        k = K.Katman("y", 500, 400, yazi={**yazi, **ek})
        k.aci, k.olcek, k.opaklik = 12, 0.9, 0.8 if n == 1 else 1
        p.katman_ekle(k)
        p.yaziyi_cevir()
        yeni = p.s.katmanlar[1:]
        assert len(yeni) == n and all(x.vektor and not x.yazi for x in yeni) and p.s.katman() is yeni[-1], ek
        assert len({x.grup for x in yeni}) == 1 and bool(yeni[0].grup) == (n > 1) and len(p.s.secililer()) == n, ek
        f = fark([k], yeni)
        assert (f > 60).mean() < 0.0012 and f.mean() < 0.5, (ek, (f > 60).mean(), f.mean())
        nokta_ = sum(len(y["n"]) for y in yeni[-1].vektor["yollar"])
        assert 60 < nokta_ < 700, (ek, nokta_)
        p.git(-1)
        assert p.s.katman().yazi["metin"] == yazi["metin"], ek
        p.sil()
    # bulanık gölge: Tulpar'da söylenir, Ülgen'de katman efekti olur
    k = K.Katman("y", 500, 400, yazi={**yazi, "golge": True})
    p.katman_ekle(k)
    mesaj = []
    p.s.mesaj.connect(mesaj.append)
    p.yaziyi_cevir()
    assert "gölge" in mesaj[-1] and not p.s.katman().stil
    p._arac("kalem")
    cek(p, "78_sekle_cevrilen")
    p.yaziyi_cevir()
    assert mesaj[-1] == "Önce bir yazı seç."
    kapat(p)
    u = K.Studyo()
    u.setAttribute(Qt.WA_DontShowOnScreen)
    u.show()
    u.belge_ac(1000, 800, [zemin.kopya()], "x")
    for ek in ({"golge": True, "kenar": 6}, {"efekt": E.yeni("golge", "#c03028")}, {"efekt": E.yeni("kalkik", "#c03028")}, {"efekt": E.yeni("neon", "#ff2bd6")}):
        k = K.Katman("y", 500, 400, yazi={**yazi, **ek})
        u.katman_ekle(k)
        ust = K.sekil_katmani("kırpılı", "dikdortgen", QPointF(0, 0), QPointF(500, 800), 1, True, QColor("#00aa00"))
        ust.kirp = True
        u.katman_ekle(ust)
        u.s.aktif -= 1
        u.yaziyi_cevir()
        yeni = u.s.katmanlar[1:]
        assert yeni[-1].kirp and yeni[-2] is u.s.katman() and yeni[0].stil, ek
        if ek.get("efekt", {}).get("tur") != "neon":  # parıltının yayılışı benzer, aynı değil; öbürlerinde fark yarım piksellik kenardır
            assert fark([k], yeni[:-1]).mean() < 1, (ek, fark([k], yeni[:-1]).mean())
        u.git(-1)
        u.s.aktif = 2
        u.sil()
        u.sil()
    u._bekleyeni_yaz()
    kapat(u)
    # Ulukayın: kutulu yazı; akan, taşan, kilitli yazı ve sayfa numarası çevrilmez
    s = pencere()
    s.yazi_ekle({**yazi, "metin": "Birkaç satıra bölünen uzun yazı"}, QPointF(400, 400))
    k, mesaj = s.s.katman(), []
    once = K.birlestir([k], s.s.w, s.s.h)
    s.s.mesaj.connect(mesaj.append)
    for boz, soz in ((lambda: setattr(k, "kilit", True), "kilitli"), (lambda: (setattr(k, "kilit", False), s._kutu_yaz(yuk=160)), "sığmıyor")):
        boz()
        s.yaziyi_cevir()
        assert soz in mesaj[-1] and s.s.katman().yazi, soz
    s._kutu_yaz(yuk=0)
    s.yaziyi_cevir()
    assert s.s.katman().vektor and np.abs(K.dizi(once).astype(int) - K.dizi(K.birlestir(s.s.katmanlar, s.s.w, s.s.h)))[..., 3].mean() < 0.3
    s.numara_ekle()
    s.yaziyi_cevir()
    assert "numarası" in mesaj[-1] and s.s.katman().yazi
    s._bekleyeni_yaz()
    kapat(s)


def test_ikon(cek):
    c = kur(sinif=Cizim)
    for ad in ikon.IKONLAR:
        c.ikon_ekle(ad)
        k = c.s.katman()
        assert k.ad == ad and 190 < max(k.boyut()) < 210 and k.vektor["yollar"] and k.vektor["dolgu"], ad
        r = np.abs(K.dizi(K.birlestir([k], 1000, 800))[..., 3].astype(int)).mean() / 255 * 800000  # çizim, tanımıyla aynı alanı kaplar
        im = K.bos(200, 200)
        p, y = QPainter(im), ikon.yol(ad)
        o = 200 / max(y.boundingRect().width(), y.boundingRect().height())
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(o, o)
        p.translate(-y.boundingRect().topLeft())
        p.fillPath(y, Qt.black)
        p.end()
        assert abs(r / (K.dizi(im)[..., 3].astype(int).sum() / 255) - 1) < 0.02, ad
        c.sil()
    kapat(c)


def test_gonder(d):
    """Fotoğraf bölümünden Sayfa'ya: seçili şeklin içine, yoksa ortaya. Ayzıt'ta ayarı değişen fotoğraf bütün sayfalarda yenilenir."""
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    foto(600, 400).save(str(d / "kaynak.png"))
    w.konum_ac(d / "kaynak.png")
    bekle(lambda: w.foto)
    w.sayfaya_gonder()
    bekle(lambda: w.sayfa and len(w.sayfa.s.katmanlar) == 1)
    p = w.sayfa
    p.setAttribute(Qt.WA_DontShowOnScreen)
    assert p.s.katman().ad == "kaynak" and p.s.katman().bagli["yol"] == str(d / "kaynak.png") and not p.s.katman().kirp
    p.katman_ekle(kare("çerçeve", 100, 100, 500, 500))
    w.sayfaya_gonder()
    bekle(lambda: len(p.s.katmanlar) == 3)
    assert p.s.katman().kirp and p.s.katman().grup == p.s.katmanlar[1].grup > 0
    gelen = []
    w._gonder(False, "a", lambda yol, im: gelen.append("a"))
    QTest.qWait(1)
    w._gonder(False, "b", lambda yol, im: gelen.append("b"))
    bekle(lambda: "b" in gelen)
    QTest.qWait(200)
    assert gelen in (["b"], ["a", "b"]), "art arda gönderilen fotoğraf başka yere gitmez"
    w.studyoya_gonder()
    bekle(lambda: w.studyo and w.studyo.s.w)
    assert len(p.s.katmanlar) == 3
    # başka fotoğraf açıkken de eski kopyaların hepsi, bütün sayfalarda, tek adımda yenilenir
    foto(300, 300).save(str(d / "öbür.png"))
    p.sayfa_cogalt()
    p.kopyala()
    assert K.proje_oku(io.BytesIO(bytes(QApplication.clipboard().mimeData().data(D.PANO))))[2][0].bagli is None, "dosya yolu panoya çıkmaz"
    p.sayfaya_git(0)
    p.kayitli, adim, eski = p.sira, p.sira, [[k.kopya() for k in L] for L in p.sayfalar]
    w.bolume_git(0)
    w.p["pozlama"] = 1.5
    w.p["kirp"]["kutu"] = [0.25, 0.0, 0.75, 1.0]
    w._durdu()
    w.konum_ac(d / "öbür.png")
    bekle(lambda: w.foto and w.yol.name == "öbür.png")
    w.bolume_git(3)
    bekle(lambda: p.sira == adim + 1)
    assert p.kayitli == p.sira and len(p.bagli_fotograflar()) == 1
    for L, E_ in zip([p.s.katmanlar, p.sayfalar[1]], eski):
        for i in (0, 2):
            k, e = L[i], E_[i]
            assert (k.im.width(), k.im.height()) == (300, 400) and (k.x, k.y, k.aci) == (e.x, e.y, e.aci) and k.bagli["ayar"]["pozlama"] == 1.5
        a, b = L[0], E_[0]
        assert abs(a.olcek ** 2 * 300 * 400 / (b.olcek ** 2 * 600 * 400) - 1) < 1e-6, "kapladığı alan aynı"
        c, k = L[1], L[2]  # çerçeve yine dolu
        assert 300 * k.olcek > 0.99 * c.boyut()[0] * c.olcek and 400 * k.olcek > 0.99 * c.boyut()[1] * c.olcek
    w.bolume_git(0)
    w.bolume_git(3)
    QTest.qWait(300)
    assert p.sira == adim + 1, "değişmeyen fotoğraf yeniden işlenmez"
    p.git(-1)
    assert p.s.katmanlar[0].im.width() == 600 and p.sayfalar[1][0].im.width() == 600
    p.git(1)
    # adı değişen fotoğraf izlenir; kaydedilip yeniden açılan belge de yenilenir
    (d / "kaynak.png").rename(d / "yeni ad.png")
    dosya.ayar_yolu(d / "kaynak.png").rename(dosya.ayar_yolu(d / "yeni ad.png"))
    w._adlandirildi({d / "kaynak.png": d / "yeni ad.png"})
    assert list(p.bagli_fotograflar()) == [str(d / "yeni ad.png")]
    S.belge_yaz(d / "bag.tsf", p._belge())
    a = dosya.ayar_oku(d / "yeni ad.png")[0]
    a["kirp"]["kutu"] = None
    dosya.json_yaz(dosya.ayar_yolu(d / "yeni ad.png"), a)
    p._projeyi_ac(d / "bag.tsf", "bag")
    bekle(lambda: p.s.katmanlar[0].im.width() == 600)
    k = p.s.katmanlar[0]
    k.pers = 0.9, 0.05, 0.0004, -0.1, 1.1, 0.0002
    once = k.koseler()
    S.fotograf_degistir(p.s.katmanlar, 0, foto(300, 500))
    assert all((x - y).manhattanLength() < 0.01 for x, y in zip(once, k.koseler())), "perspektifli fotoğraf aynı köşelere oturur"
    # dosyası bulunmayan ya da ağdaki fotoğraf olduğu gibi kalır
    for yol in (str(d / "yok.png"), r"\\sunucu\a.png"):
        p.s.katmanlar[0].bagli = {"yol": yol, "ayar": {}}
        w._sayfayi_tazele()
    QTest.qWait(200)
    assert p.sira == 1 and p.s.katmanlar[0].bagli["ayar"] == {}
    p.kayitli = p.sira
    w.close()


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        if cikti:
            QTest.qWait(200)
            w.grab().save(str(cikti / f"{ad}.png"))
    pano = Pano()
    QApplication.clipboard = staticmethod(lambda: pano)
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("secim", lambda: test_secim(cek)), ("toplu", test_toplu_donusum), ("dondurme", test_dondurme), ("tasan", test_tasan), ("toplu_ayar", test_toplu_ayar), ("geri_ayir", lambda: test_geri_ayir(Path(d))), ("grup", lambda: test_grup_kilit(Path(d), cek)),
                      ("hizala", test_hizala), ("sirala", test_sirala), ("pano", lambda: test_pano(cek)), ("izgara", lambda: test_izgara(cek)),
                      ("cizim", lambda: test_cizim(cek)), ("sablon", test_sablon), ("cerceve", lambda: test_cerceve(Path(d), cek)),
                      ("gecis", lambda: test_gecis(Path(d), cek)), ("cizgi", lambda: test_cizgi(Path(d), cek)), ("svg_ac", lambda: test_svg_ac(Path(d), cek)), ("kalem_halkasi", test_kalem_halkasi), ("kutu_cek", test_kutu_cek),
                       ("harf", lambda: test_harf(Path(d))), ("yazi_gorunusu", lambda: test_yazi_gorunusu(Path(d), cek)), ("yolda_yazi", lambda: test_yolda_yazi(Path(d), cek)), ("firca", lambda: test_firca(Path(d), cek)), ("desen_sembol", lambda: test_desen_sembol(Path(d), cek)), ("yuzeyler", lambda: test_yuzeyler(Path(d), cek)), ("eps", lambda: test_eps(Path(d))), ("vektorle", lambda: test_vektorle(cek)), ("sade_panel", lambda: test_sade_panel(Path(d), cek)), ("ag_gecisi", lambda: test_ag_gecisi(Path(d), cek)), ("yazidan_sekil", lambda: test_yazidan_sekil(cek)), ("ikon", lambda: test_ikon(cek)),
                      ("gonder", lambda: test_gonder(Path(d)))):
            f()
            print("tamam", ad)
