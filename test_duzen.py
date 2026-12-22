# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim ve Sayfa'nın ortak düzenleme araçları. Çalıştır: python test_duzen.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

from PyQt5.QtCore import QMimeData, QPointF, Qt
from PyQt5.QtGui import QColor, QImage
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction, QApplication

import duzen as D
import katman as K
import sayfa as S
import uygulama
from cizim import Cizim
from test_sayfa import ekran, kapat, pencere
from test_uygulama import suruk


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
    assert (round(r.left(), 3), round(r.top(), 3)) == (50, 60) and not p.yer_kutu["aci"].isEnabled()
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
        for ad, f in (("secim", lambda: test_secim(cek)), ("toplu", test_toplu_donusum), ("grup", lambda: test_grup_kilit(Path(d), cek)),
                      ("hizala", test_hizala), ("sirala", test_sirala), ("pano", lambda: test_pano(cek)), ("izgara", lambda: test_izgara(cek)),
                      ("cizim", lambda: test_cizim(cek)), ("sablon", test_sablon)):
            f()
            print("tamam", ad)
