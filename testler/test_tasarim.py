# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tasarım bölümünün kontrolleri. Çalıştır: python testler/test_tasarim.py [ekran görüntüsü klasörü]"""
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, QSizeF, Qt
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import egitim
import hareket as H
import mockup
import ogecikar
import sayfa as S
import tasarim as T
import tasarimciz as Z
import tasarimhareket as R
import tasarimmarka as M
import uygulama
import yaziefekt as Y
import zeka
from katman import birlestir, bos, dizi, qimage
from mockuppencere import MockupPenceresi
from sayfa import Metin, belge_oku, belge_yaz
from tasarimsablon import SABLONLAR
from test_uygulama import bekle, suruk
from test_zeka import nesneler

SABLON = {ad: uret for ad, _, uret in SABLONLAR}
COK = "İpuçları, 3 sayfa"


def pencere(bilgi=None):
    p = Z.Tasarim()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.setWindowState(Qt.WindowNoState)
    p.resize(1440, 860)
    p.bos_belge(bilgi)
    return p


def kapat(p):
    p.kayitli = p.sira
    p.bitir()
    p.close()


def cek(w, bas, son):
    """Basılı tutup sürükler ve bırakır."""
    QTest.mousePress(w, Qt.LeftButton, Qt.NoModifier, bas)
    suruk(w, (bas + son) / 2)
    suruk(w, son)
    QTest.mouseRelease(w, Qt.LeftButton, Qt.NoModifier, son)


def ekran(p, q):
    return p.s.gorunus().map(q).toPoint()


def yakin(a, b, pay=2.0):
    return abs(a.x() - b.x()) <= pay and abs(a.y() - b.y()) <= pay


def kutucuk(p, ad):
    return next(k for k in p.yigin.currentWidget().findChildren(Z.Kutucuk) if k.ad == ad)


def test_malzeme():
    """Her şablon, öğe ve hazır yazı kurulur; yazılar kutusuna sığar; boyut ve palet değişince de taşmaz."""
    assert {t for _, t, _ in SABLONLAR} <= {*(b[1] for b in T.BOYUTLAR), "Takvim ve plan"} and len(SABLON) == len(SABLONLAR)
    for ad, _, uret in SABLONLAR:
        b = uret()
        w, h = b["bilgi"]["w"], b["bilgi"]["h"]
        assert (w, h) in {x[2:4] for x in T.BOYUTLAR}, ad
        for s in b["sayfalar"]:
            for w2, h2 in ((w, h), (1080, 1920), (1920, 1080), (300, 300)):
                yeni = T.uyarla(s, w, h, w2, h2)
                assert len(yeni) == len(s) and not any(k.yazi and k.tasti() for k in yeni), (ad, w2, h2)
                im = Z.ciz(yeni, w2, h2, 60, 60, 1).toImage()
                assert im.pixelColor(1, 1).alpha() == im.pixelColor(im.width() - 2, im.height() - 2).alpha() == 255, f"{ad}: zemin {w2}x{h2} sayfayı kaplamalı"
        once = T.renkler(b["sayfalar"])
        yeni = T.renk_degistir(b["sayfalar"], T.palet_esle(once, T.PALETLER["Orman"]))
        assert set(T.renkler(yeni)) != set(once) == set(T.renkler(b["sayfalar"])), f"{ad}: palet kopyaya uygulanır"
    for ad in (*T.DESENLER, *T.DOKULAR):
        im = Z.ciz([T.zemin(600, 400, "#7d8f8a"), T.desen(ad, 600, 400, "#ffffff")], 600, 400, 150, 100, 1).toImage()
        assert len({im.pixel(x, y) for x in range(0, 150, 3) for y in range(0, 100, 3)}) > 1, ad
    for tur, ogeler in T.OGELER.items():
        for ad in ogeler:
            L = T.oge(tur, ad, 500, 500, 200, "#123456")
            assert tur != "Çıkartmalar" or {k.grup for k in L} == {1} and not any(k.yazi and k.tasti() for k in L), ad
            for k in L[:1] if tur == "Çıkartmalar" else L:  # çıkartmanın en altı bütününü taşır
                assert QRectF(QPointF(0, 0), QSizeF(*k.boyut())).contains(k.matris().inverted()[0].map(QPointF(500, 500))) and k.boyut()[0] >= 10, ad


def test_sablon():
    """Boş tasarımda kendi boyuyla açılır; doluysa açık sayfanın yerine geçer ve tek adımda geri alınır."""
    p = pencere()
    p.bolum_ac("sablon")
    QTest.mouseClick(kutucuk(p, "İndirim"), Qt.LeftButton)
    b = SABLON["İndirim"]()
    assert (p.s.w, p.s.h) == (b["bilgi"]["w"], b["bilgi"]["h"]) and len(p.s.katmanlar) == len(b["sayfalar"][0]) and p.s.aktif == -1
    p.sayfa_ekle()
    once, cok = [len(s) for s in p.sayfalar], SABLON[COK]()
    p.sablon_koy(cok, COK)
    assert len(p.sayfalar) == 1 + len(cok["sayfalar"]) and p.yer == 1 and (p.s.w, p.s.h) == (b["bilgi"]["w"], b["bilgi"]["h"])
    p.git(-1)
    assert [len(s) for s in p.sayfalar] == once
    for tur, n in (("Sunum", sum(t == "Sunum" for _, t, _ in SABLONLAR)), ("Hepsi", len(SABLONLAR))):
        p.tur.setCurrentText(tur)
        assert sum(not k.isHidden() for k in p.sablon_izgara.kutucuklar) == n
    kapat(p)


def test_yazi():
    """Yazının hızlı ayarları: kutu metne uyar, kelime bölünmez, imleç kaçmaz, geri alınır."""
    p = pencere()
    p.hazir_yazi("Başlık ekle")
    k = p.s.katman()
    assert isinstance(k, Metin) and k.yazi["metin"] == "Başlık" and not p.yazi_panel.isHidden() and p.kutu_panel.isHidden()
    assert p.liste.currentItem().text() == "Başlık"
    p.y_metin.selectAll()
    QTest.keyClicks(p.y_metin, "Yeni sezon")
    assert k.yazi["metin"] == "Yeni sezon" and k.ad == p.liste.currentItem().text() == "Yeni sezon" and p.y_metin.textCursor().position() == 10
    p.y_hiza["iki"].click()
    assert k.yazi["hiza"] == "iki" and p.y_hiza["iki"].isChecked()
    p.y_hiza["sag"].click()
    sag = k.matris().map(QPointF(k.boyut()[0], 0))
    p.y_boy.setValue(700)
    assert not k.tasti() and len(k.duzen()[0]) == 2, "büyüyen kelime ortasından bölünmemeli"
    assert yakin(k.matris().map(QPointF(k.boyut()[0], 0)), sag), "sağa yaslı yazının sağ kenarı yerinde kalır"
    p.y_kalin.click()
    p._bekleyeni_yaz()
    p.git(-1)
    assert p.s.katman().yazi["metin"] == "Başlık"
    # büyütülmüş katmanda görünen boy yazılır
    k = p.s.katman()
    k.olcek = 2.0
    p._katman_goster()
    assert p.y_boy.value() == round(k.yazi["boy"] * 2)
    p.s.aktif = -1
    p._yenile()
    assert p.yazi_panel.isHidden()
    p._yazi_tikla(QPointF(k.x, k.y))
    assert p.s.katman() is k and p.y_metin.textCursor().hasSelection(), "çift tık yazıyı sağdaki kutuda açar"
    kapat(p)


def test_uzayan_yazi():
    """Uzayan yazı altındakinin üstüne binmez, kısalınca alttaki yerine döner; ayar seçili bütün yazılara uygulanır."""
    p = pencere()
    p.hazir_yazi("Metin ekle")
    ust = p.s.katman()
    p.hazir_yazi("Metin ekle")
    alt = p.s.katman()
    alt.y = ust.y + ust.boyut()[1] + 10
    p.oge_koy("Şekiller", "Kare", QPointF(540, 150))
    kare_ = p.s.katman()
    p.adim()
    yer, kare_y = alt.y, kare_.y
    p.s.tiklandi.emit(next(i for i, k in enumerate(p.s.katmanlar) if k is ust))
    p.y_metin.setPlainText("bir\niki\nüç\ndört")
    kutu = Z.kutusu
    assert alt.y > yer + 50 and kutu([alt]).top() >= kutu([ust]).bottom() and kare_.y == kare_y
    p.y_metin.setPlainText("bir")
    assert abs(alt.y - yer) < 0.01
    p.s._sec([ust, alt], next(i for i, k in enumerate(p.s.katmanlar) if k is alt))
    p._yazi_yaz(renk="#123456")
    p.y_boy.setValue(80)
    assert {k.yazi["renk"] for k in (ust, alt)} == {"#123456"} and {round(k.yazi["boy"] * k.olcek) for k in (ust, alt)} == {80}
    assert all(b.isHidden() for b in p.islem_d), "tek şekil varken birleştirme düğmesi çıkmaz"
    p._bekleyeni_yaz()
    kapat(p)


def test_efekt(d):
    """Her hazır efekt çizilir, yazı yerinden oynamaz, dosyaya yazılır, renk değiştirme kopyayı bozmaz; bozuk değer başlangıca döner."""
    p = pencere()
    p.zemin_koy("#ffffff")
    p.hazir_yazi("Başlık ekle")
    k = p.s.katman()

    def resim():
        return dizi(birlestir(p.s.katmanlar, p.s.w, p.s.h)).copy()
    duz, yer = resim(), k.matris().map(QPointF(k._pay(), k._pay()))
    gorulen = [duz]
    for tur, (ad, _, alanlar) in Y.TURLER.items():
        next(x for x in p.efekt_izgara.kutucuklar if x.tur == tur).click()
        assert k.yazi["efekt"]["tur"] == tur and yakin(k.matris().map(QPointF(k._pay(), k._pay())), yer, 0.01), ad
        r = resim()
        assert all((r != x).any() for x in gorulen), f"{ad}: görünüşü öbürlerinden ayrı olmalı"
        gorulen.append(r)
        for a, _, az, cok, _ in alanlar:
            p.efekt_kutu[a]._yeni(cok)
            assert k.yazi["efekt"][a] == cok
            p.efekt_kutu[a]._yeni(az)
        im = k._yazi_resmi(1.0)[1]
        assert all(im.pixelColor(x, y).alpha() < 40 for x in (0, im.width() - 1) for y in (0, im.height() - 1)), f"{ad}: kenarda kesilmemeli"
    p.efekt_sec("cift")
    p._bekleyeni_yaz()
    belge_yaz(d / "e.tds", p._belge())
    k2 = belge_oku(d / "e.tds")["sayfalar"][0][-1]
    assert k2.yazi["efekt"] == k.yazi["efekt"]
    yeni = T.renk_degistir(p.sayfalar, {k.yazi["efekt"]["renk"]: "#010203"})
    assert yeni[0][-1].yazi["efekt"]["renk"] == "#010203" != k.yazi["efekt"]["renk"]
    assert Y.oku({"tur": "yok"}) is None and Y.oku({"tur": "golge", "renk": 5, "guc": float("nan"), "uzaklik": 999}) == {**Y.yeni("golge", "#000000"), "uzaklik": 40}
    # kavis yazıyı ortasında tutar; kapanınca kutu metne yeniden uyar
    orta = k.x, k.y
    p.y_kavis._yeni(60)
    assert not k.kutulu() and (k.x, k.y) == orta
    p.y_boy.setValue(200)
    p.y_kavis._yeni(0)
    assert k.kutulu() and not k.tasti()
    p.efekt_sec(None)
    assert not k.yazi["efekt"] and p.efekt_panel.isHidden()
    p._bekleyeni_yaz()
    kapat(p)


def test_tuvalde_yazma():
    """Yazarken tuvale tıklamak imleci koyar, sürüklemek harf seçer, dışarı tıklamak bitirir; boş yazı kalmaz."""
    p = pencere()
    p.hazir_yazi("Başlık ekle")
    k = p.s.katman()
    p.y_metin.setPlainText("Bir 🙂 iki\nüç")
    p.s.yazma(True)
    for yer in (0, 4, 6, 9, 10, 13):
        r = Z.imlec_yeri(k, yer)[0]
        assert Z.imlec_bul(k, r.center()) == yer, yer
        k.aci = 20
        QTest.mouseClick(p.s, Qt.LeftButton, Qt.NoModifier, ekran(p, k.matris().map(r.center())))
        k.aci = 0
        assert p.y_metin.textCursor().position() == yer and p.s.aktif >= 0, yer
    QTest.keyClicks(p.y_metin, "!")
    assert k.yazi["metin"].endswith("üç!")
    a, b = (k.matris().map(Z.imlec_yeri(k, y)[0].center()) for y in (0, 3))
    cek(p.s, ekran(p, a), ekran(p, b))
    assert p.y_metin.textCursor().selectedText() == "Bir" and len(Z.imlec_yeri(k, 0, 12)) == 2
    p.y_metin.setPlainText("")
    p.s.grab()
    n = len(p.s.katmanlar)
    QTest.mouseClick(p.s, Qt.LeftButton, Qt.NoModifier, ekran(p, QPointF(10, 10)))
    assert not p.s.yaziliyor and len(p.s.katmanlar) == n - 1
    kapat(p)


def test_akici():
    """Panel kurulurken başka pencere açılıp kapanmaz; fareyle gezinmek tasarımı baştan çizdirmez."""
    class Goz(QObject):
        def eventFilter(self, o, e):
            if e.type() == QEvent.Show and isinstance(o, QWidget) and o.isWindow():
                acilan.append(type(o).__name__)
            elif e.type() == QEvent.Paint and p and o is p.s:
                cizilen.append(o)
            return False
    acilan, cizilen, p, goz = [], [], None, Goz()
    QApplication.instance().installEventFilter(goz)
    try:
        p = pencere()
        for kod, *_ in p.BOLUMLER:
            p.bolum_ac(kod)
        ana = uygulama.Pencere()
        for i in range(1, len(ana._moduller())):
            ana._modul(i)
        assert acilan == ["Tasarim"], acilan
        ana.close()
        QTest.mouseMove(p.s, QPoint(190, 200))
        QTest.qWait(200)
        cizilen.clear()
        for x in range(10):
            QTest.mouseMove(p.s, QPoint(200 + 5 * x, 200))
        QTest.qWait(50)
        assert p.s.arac == "tasi" and not cizilen, len(cizilen)
    finally:
        QApplication.instance().removeEventFilter(goz)
    kapat(p)


def test_oge_cikar(d):
    """Tıklanan nesne saydam zeminli, kırpılmış öğe olur; Öğelerim'de saklanır, tasarıma konur, silinir. Model yerine rengi seçen sahte bulucu var."""
    im = bos(3000, 2000)
    im.fill(QColor("#2050c0"))
    c = QPainter(im)
    c.fillRect(600, 400, 900, 700, QColor("#d02020"))
    c.fillRect(2000, 1000, 500, 500, QColor("#20c030"))
    c.end()

    def bulucu(rgb, noktalar):
        (x, y, ekle), = noktalar
        r = rgb[int(y * 1024), int(x * 1024)]
        m = (np.abs(rgb.astype(int) - r).sum(2) < 60).astype(np.uint8) * 255
        return None if m.mean() > 128 or not ekle else m
    eski, zeka.tiklanan = zeka.tiklanan, bulucu
    p = pencere()
    try:
        p.VERI = d / "veri"
        p.bolum_ac("oge")
        assert p.oge_izgara[0].isHidden()
        w = ogecikar.CikarPenceresi(p, im)
        w.show()
        assert not w.tamam.isEnabled()

        def tikla(x, y, tus=Qt.NoModifier):
            r = w.foto.alan()
            QTest.mouseClick(w.foto, Qt.LeftButton, tus, QPoint(round(r.x() + r.width() * x / 3000), round(r.y() + r.height() * y / 2000)))
        tikla(100, 100)
        assert not w.adimlar and "bulunamadı" in w.bilgi.text()
        tikla(1000, 700)
        tikla(2200, 1200)
        assert len(w.adimlar) == 2
        tikla(2200, 1200, Qt.AltModifier)
        tikla(1000, 700, Qt.AltModifier)
        assert len(w.adimlar) == 3, "seçimi boşaltan tıklama sayılmaz"
        w.geri()
        assert w.adimlar[-1][int(1200 * 1024 / 3000), int(2200 * 1024 / 3000)] == 255
        tikla(2200, 1200, Qt.AltModifier)
        w.tamam.click()
        o = w.sonuc
        assert w.result() == w.Accepted and abs(o.width() - 900) < 12 and abs(o.height() - 700) < 12
        for x, y in ((o.width() // 2, o.height() // 2), (3, 300), (o.width() - 4, 300), (300, 3)):
            r = o.pixelColor(x, y)
            assert r.alpha() < 20 or r.red() > 180 and r.blue() < 70, f"kenarda eski zeminin rengi kalmamalı: {r.getRgb()}"
        n = len(p.s.katmanlar)
        p.oge_al(o, 'kır: "mızı"')
        p.oge_al(o, 'kır: "mızı"')
        assert len(p.s.katmanlar) == n + 2 and p.s.katman().im.hasAlphaChannel()
        assert {k.ad for k in p.oge_izgara[0].kutucuklar} == {"kır mızı", "kır mızı (1)"} and not p.oge_izgara[0].isHidden()
        p.oge_izgara[0].kutucuklar[0].click()
        assert len(p.s.katmanlar) == n + 3 and p.s.katman().im.size() == o.size()
        for yol in sorted((d / "veri" / "ogelerim").glob("*.png")):
            p.oge_sil(yol)
        assert p.oge_izgara[0].isHidden() and len(p.s.katmanlar) == n + 3
    finally:
        zeka.tiklanan = eski
        p.VERI = None
    kapat(p)
    if all(f.exists() for f in zeka.TIKLA):  # asıl model: çizilmiş bir fotoğraftaki kırmızı nesne
        w = ogecikar.CikarPenceresi(None, qimage(nesneler()))
        w.tikla(430 / 900, 200 / 900)
        w.tamam.click()
        r = w.sonuc.pixelColor(w.sonuc.width() // 2, w.sonuc.height() // 2)
        assert r.alpha() == 255 and r.red() > 150 and r.blue() < 90 and abs(w.sonuc.width() - 180) < 15, (r.getRgb(), w.sonuc.size())
        print("  asıl modelle", w.sonuc.width(), w.sonuc.height())


def test_fare():
    """Köşe yazıyı büyütür, yan tutamaç genişliğini değiştirir (öbür kenar yerinde kalır), boş yer seçimi bırakır."""
    p = pencere()
    for aci in (0, 30):
        p.hazir_yazi("Metin ekle")
        k = p.s.katman()
        k.aci = aci
        p.s.update()
        QApplication.processEvents()
        w, h = k.boyut()
        for yon in (1, -1):
            w, h = k.boyut()
            karsi, en, boy = k.matris().map(QPointF(0 if yon > 0 else w, 0)), k.yazi["en"], k.yazi["boy"]
            tut = p.s._tutamaclar()[1]["en"][yon > 0].toPoint()
            hedef = ekran(p, k.matris().map(QPointF(w / 2 + yon * w * 0.2, h / 2)))
            cek(p.s, tut, hedef)
            w2 = k.boyut()[0]
            assert k.yazi["en"] < en and k.yazi["boy"] == boy and k.olcek == 1 and not k.tasti(), (aci, yon)
            assert yakin(k.matris().map(QPointF(0 if yon > 0 else w2, 0)), karsi), (aci, yon)
        en = k.yazi["en"]
        kose = p.s._tutamaclar()[0]
        cek(p.s, kose[2].toPoint(), (kose[2] + (kose[2] - kose[0]) * 0.2).toPoint())
        assert k.olcek > 1.05 and k.yazi["en"] == en, "köşe yazının kendisini büyütür"
        QTest.mouseClick(p.s, Qt.LeftButton, Qt.NoModifier, ekran(p, QPointF(20, 20)))
        assert p.s.aktif == -1 and p.yazi_panel.isHidden() and not p.liste.selectedItems()
        p.git(-1)
    kapat(p)


def test_renk_zemin():
    """Zemin hep altta, kilitli ve tektir; renk ve palet bütün sayfalarda değişir."""
    p = pencere()
    p.hazir_yazi("Başlık ekle")
    k = p.s.katman()
    p.zemin_koy("#ff0000")
    p.desen_koy("Kareler")
    p.zemin_koy("#0000ff", "#00ff00")
    assert [x.ad for x in p.s.katmanlar] == [T.ZEMIN, T.DESEN, "Başlık"] and p.s.katman() is k and p.s.katmanlar[0].kilit
    p.sayfa_ekle()
    p.sayfaya_git(0)
    p.zemini_yay()
    assert [x.ad for x in p.sayfalar[1]] == [T.ZEMIN, T.DESEN]
    p.desen_koy(None)
    assert [x.ad for x in p.s.katmanlar] == [T.ZEMIN, "Başlık"] and len(p.sayfalar[1]) == 2
    p.renk_degis("#0000ff", "#112233")
    assert all("#112233" in T.renkler([s]) and "#0000ff" not in T.renkler([s]) for s in p.sayfalar)
    p.bolum_ac("renk")
    assert [x.ad for x in p.renk_izgara.kutucuklar] == T.renkler(p.sayfalar)
    once = T.renkler(p.sayfalar)
    QTest.mouseClick(kutucuk(p, "Deniz"), Qt.LeftButton)
    assert T.renkler(p.sayfalar) != once
    p.git(-1)
    assert T.renkler(p.sayfalar) == once
    p.bos_belge()
    p.palet_uygula("Deniz")
    p.zemini_yay()
    kapat(p)


def test_foto():
    """Fotoğraf çerçevenin üstüne bırakılınca içine oturur, boş yere bırakılınca katman olur; dosyaya yazılmaz."""
    with tempfile.TemporaryDirectory() as t:
        yol = Path(t) / "manzara.png"
        Image.fromarray(np.full((300, 400, 3), (10, 200, 30), np.uint8)).save(yol)
        once, p = yol.read_bytes(), pencere()
        p.bolum_ac("foto")
        p.oge_koy("Fotoğraf çerçeveleri", next(iter(T.OGELER["Fotoğraf çerçeveleri"])), QPointF(300, 300))
        n = len(p.s.katmanlar)
        p.foto_ekle(yol, QPointF(300, 300))
        assert len(p.s.katmanlar) == n and Z.ciz(p.s.katmanlar, p.s.w, p.s.h, p.s.w, p.s.h, 1).toImage().pixelColor(300, 300).getRgb()[:3] == (10, 200, 30)
        p.foto_ekle(yol, QPointF(800, 1100))
        assert len(p.s.katmanlar) == n + 1 and (p.s.katman().x, p.s.katman().y) == (800, 1100)
        assert [k.ad for k in p.foto_izgara.kutucuklar] == ["manzara.png"] and yol.read_bytes() == once
        p.grab()
        kapat(p)
        ikinci = Path(t) / "ikinci.png"
        ikinci.write_bytes(once)
        p = pencere()  # yeni açılışta bölüme girmeden eklenen fotoğraf eskilerini silmez
        p.VERI = Path(t)
        p._ayar_dosyasi().setValue("tasarim_foto", json.dumps([str(yol)]))
        p.foto_ekle(ikinci)
        p.bolum_ac("foto")
        assert [k.ad for k in p.foto_izgara.kutucuklar] == ["ikinci.png", "manzara.png"]
        kapat(p)


def test_dosya(cevap):
    """Kaydet, aç, boyut değiştir, kendi şablonu, PNG."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Z.Tasarim.VERI = t / "veri"
        Z.Tasarim.VERI.mkdir()
        p = pencere()
        try:
            p.sablon_koy(SABLON["Alıntı"](), "Alıntı")
            yol = t / "is.tds"
            p.proje = str(yol)
            p.proje_kaydet()
            n, w, h = len(p.s.katmanlar), p.s.w, p.s.h
            assert len(belge_oku(yol)["sayfalar"][0]) == n
            p.belge_ayarla({**p.bilgi, "w": 1080, "h": 1920})
            assert (p.s.w, p.s.h) == (1080, 1920) and len(p.s.katmanlar) == n
            p.git(-1)
            assert (p.s.w, p.s.h) == (w, h)
            Z.Tasarim._kapak_resmi(p).save(str(p._sablon_klasoru() / "Benim.png"))
            (p._sablon_klasoru() / "Benim.tds").write_bytes(yol.read_bytes())
            p._sablonlarim()
            assert [k.ad for k in p.kendi_izgara.kutucuklar] == ["Benim"]
            p.bos_belge()
            p.kendi_izgara.kutucuklar[0].click()
            assert len(p.s.katmanlar) == n and not p.proje, "şablonun üstüne kaydedilmez"
            p.sablon_sil(p._sablon_klasoru() / "Benim.tds")
            assert not list(p._sablon_klasoru().iterdir()) and p.kendi_izgara.isHidden()
            cevap["hedef"] = str(t / "cikti"), "PNG, her sayfa ayrı dosya (*.png)"
            p.disa_aktar()
            bekle(lambda: list(t.glob("cikti*.png")))
            assert Image.open(next(t.glob("cikti*.png"))).size == (w, h)
        finally:
            kapat(p)
            Z.Tasarim.VERI = None


def test_marka(d):
    """Marka seti, yazı stilleri, yazı tipi eşleri ve fotoğraftan palet; hepsi yeniden açılınca yerinde."""
    Z.Tasarim.VERI = d / "marka-veri"
    p = pencere()
    try:
        p.sablon_koy(SABLON["İndirim"](), "İndirim")
        p.bolum_ac("marka")
        assert not p.m_uygula.isEnabled()
        p.marka_ekle("Deneme")
        m = p.marka()
        assert m["renkler"] and p.m_uygula.isEnabled() and len(p.m_renk.kutucuklar) == len(m["renkler"])
        m["renkler"] = []
        for r in ("#101030", "#c02040", "#f8f0e0"):
            p.marka_renk_ekle(r)
        p._marka_font("baslik", "Oswald")
        p._marka_font("govde", "Lora")
        Image.new("RGB", (60, 40), "#c02040").save(d / "logo.png")
        p.marka_logo_ekle(d / "logo.png")
        p.marka_logo_ekle(d / "logo.png")
        assert m["logolar"] == ["logo.png", "logo (1).png"] and len(p.m_logo.kutucuklar) == 2
        p.marka_uygula()
        assert {k.yazi["font"] for k in p.s.katmanlar if k.yazi} <= {"Oswald", "Lora"}
        assert set(T.renkler(p.sayfalar)) >= {"#101030", "#c02040", "#f8f0e0"}, "markanın renkleri olduğu gibi geçer"
        assert not any(k.tasti() for k in p.s.katmanlar if k.yazi)
        p.git(-1)
        assert "#c02040" not in T.renkler(p.sayfalar)
        n = len(p.s.katmanlar)
        p.m_logo.kutucuklar[0].click()
        assert len(p.s.katmanlar) == n + 1 and p.s.katman().im
        p._marka_cikar("logolar", 0)
        assert [x.name for x in (p.VERI / "marka").iterdir()] == ["logo (1).png"]

        p.bolum_ac("yazi")
        i, j = [i for i, k in enumerate(p.s.katmanlar) if k.yazi][:2]

        def sec(i):
            p.s.ek, p.s.aktif = [], i
            p._yenile()
        sec(i)
        k = p.s.katman()
        k.yazi = {**k.yazi, "renk": "#123456", "font": "Pacifico", "harf": 5}
        k.degisti()
        p.stil_sakla()
        p.stil_sakla()
        assert len(p.depo["stiller"]) == 1
        sec(j)
        metin = p.s.katman().yazi["metin"]
        p.stil_izgara.kutucuklar[0].click()
        y = p.s.katman().yazi
        assert (y["font"], y["renk"], y["harf"], y["metin"]) == ("Pacifico", "#123456", 5, metin) and not p.s.katman().tasti()
        p.git(-1)
        p.esi_uygula("Bebas Neue", "Montserrat")
        assert {k.yazi["font"] for k in p.s.katmanlar if k.yazi} == {"Bebas Neue", "Montserrat"}

        im = np.zeros((60, 100, 3), np.uint8)
        im[:, :50], im[:, 50:] = (200, 40, 30), (20, 60, 160)
        Image.fromarray(im).save(d / "iki.png")
        paletler = T.foto_paletleri(Z.resim_oku(d / "iki.png"))
        assert all(len(set(x)) == 5 for x in paletler.values()) and paletler == T.foto_paletleri(Z.resim_oku(d / "iki.png"))
        ton = [Z.QColor(r) for r in paletler["Fotoğraftaki gibi"]]
        assert any(r.red() > 150 > 100 > r.blue() for r in ton) and any(r.blue() > 130 > 60 > r.red() for r in ton)
        p._resim_sor = lambda *_: str(d / "iki.png")
        sec(i)
        p.bolum_ac("renk")
        p.fotodan_palet()
        p.foto_palet.kutucuklar[1].click()
        assert set(T.renkler(p.sayfalar)) <= set(paletler["Dengeli"])
    finally:
        kapat(p)
    p = pencere()
    try:
        assert p.marka()["ad"] == "Deneme" and p.marka()["baslik"] == "Oswald" and len(p.depo["stiller"]) == 1
        p.bolum_ac("marka")
        p.marka_sil()
        assert not p.marka() and not list((p.VERI / "marka").iterdir())
    finally:
        kapat(p)
    (d / "marka-veri" / "marka.json").write_text("{bozuk")
    assert M.depo_oku(d / "marka-veri" / "marka.json") == {"markalar": [], "secili": 0, "stiller": []}
    assert (d / "marka-veri" / "marka.bozuk.json").exists(), "okunamayan dosya kenara ayrılır"
    assert M.marka_oku({"ad": "a", "renkler": ["yok", 5, "#fff"], "logolar": ["../x.png", "y.png"]})["logolar"] == ["y.png"]
    Z.Tasarim.VERI = None


def test_hareket(d):
    """Giriş, çıkış, sürekli hareket; önizleme; GIF ve MP4; proje dosyasında ve geri almada yerinde."""
    kutu = (100, 100, 300, 200)
    for ad in H.GIRISLER:
        h = H.oku({"giris": ad, "bas": 1, "sure": 0.5})
        assert H.hal(h, 0.5, 4, kutu, 1000, 1000)["opak"] == 0 and H.hal(h, 1.6, 4, kutu, 1000, 1000) == H.DURGUN != H.hal(h, 1.1, 4, kutu, 1000, 1000), ad
        assert H.hal(H.oku({"cikis": ad}), 3.9, 4, kutu, 1000, 1000) != H.DURGUN == H.hal(H.oku({"cikis": ad}), 2, 4, kutu, 1000, 1000), ad
    assert H.oku({"giris": "yok"}) is None and H.oku({"surekli": "Nabız", "sure": float("nan")})["sure"] == 0.7
    p = pencere()
    try:
        p.sablon_koy(SABLON["Yeni ürün"](), "Yeni ürün")
        p.bolum_ac("hareket")
        p.hareketli_aktar()
        assert "hareket yok" in p.statusBar().currentMessage()
        p.hareket_ver("giris", "Yükselme")
        hareketli = [k for k in p.s.katmanlar if k.hareket]
        assert len(hareketli) == sum(not k.kilit for k in p.s.katmanlar) and len({k.hareket["bas"] for k in hareketli}) > 2
        foto = next(k for k in p.s.katmanlar if k.kirp)
        assert foto.hareket == p.s.katmanlar[p.s.katmanlar.index(foto) - 1].hareket, "fotoğraf çerçevesiyle birlikte gelir"
        assert p.onizleme and p.onizleme.im.width() > 100 and not p.onizleme.grab().isNull()
        QTest.keyClick(p.onizleme, Qt.Key_Escape)
        assert p.onizleme is None
        i = next(i for i, k in enumerate(p.s.katmanlar) if k.yazi and not k.grup)
        p.s.aktif = i
        p._yenile()
        assert p.h_sec["giris"].currentText() == "Yükselme"
        p.hareket_ver("giris", "Daktilo")
        p.onizleme.kapat()
        assert p.s.katmanlar[i].hareket["giris"] == "Daktilo" != p.s.katmanlar[i - 1].hareket["giris"]
        p._hareket_alan("bas", 0.0)
        p._hareket_bilgi(sure=1.0, gecis=1)
        p._bekleyeni_yaz()
        p.git(-1)
        assert "sure" not in p.bilgi
        p.git(1)
        assert p.bilgi["sure"] == 1.0

        o = R.Oynatici(p._belge(), 0.2)
        duran = dizi(birlestir(p.sayfalar[0], p.s.w, p.s.h).scaled(216, 270, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)).astype(int)
        son = dizi(o.resim(0.99)).astype(int)
        assert abs(son - duran)[..., :3].mean() < 4 < abs(dizi(o.resim(0.02)).astype(int) - duran)[..., :3].mean() + 3, "sonunda tasarımın kendisi durur"
        k = p.s.katmanlar[i].kopya()
        k.harfler = 3
        assert 0 < k._yazi_yolu().elementCount() < p.s.katmanlar[i]._yazi_yolu().elementCount()

        yol = d / "hareketli.tds"
        belge_yaz(yol, p._belge())
        b = belge_oku(yol)
        assert b["bilgi"]["sure"] == 1.0 and b["bilgi"]["gecis"] == 1 and [k.hareket for k in b["sayfalar"][0]] == [k.hareket for k in p.sayfalar[0]]

        p._yeni_sayfa([k.kopya() for k in p.s.katmanlar])
        cikti = d / "Çıktı ğüş"
        cikti.mkdir()
        assert R.gif_yaz(cikti / "a.gif", p._belge())
        with Image.open(cikti / "a.gif") as im:
            sure, renkler = 0, set()
            for j in range(im.n_frames):
                im.seek(j)
                sure += im.info["duration"]
                renkler.add(im.convert("RGB").tobytes())
            assert im.size == (576, 720) and 1900 <= sure <= 2100 and len(renkler) > 10
        assert R.video_yaz(cikti / "a.mp4", p._belge())
        if sys.platform == "win32":  # pakette FFmpeg yok: video Windows kodlayıcısıyla yazılmalı
            assert b"avc1" in (cikti / "a.mp4").read_bytes()
        v = cv2.VideoCapture(str(cikti / "a.mp4"))
        kareler = []
        while (x := v.read())[0]:
            kareler.append(x[1])
        v.release()
        print("video", (cikti / "a.mp4").stat().st_size // 1024, "KB,", len(kareler), "kare")
        assert abs(len(kareler) - 60) <= 2 and kareler[0].shape[:2] == (1350, 1080)
        son = dizi(birlestir(p.sayfalar[1], p.s.w, p.s.h))[..., :3].astype(int)
        assert abs(kareler[-1].astype(int) - son).mean() < 8, "renkler ve yer aynı kalır"
        assert not R.gif_yaz(cikti / "b.gif", p._belge(), lambda i, n: i < 2) and not R.video_yaz(cikti / "b.mp4", p._belge(), lambda i, n: i < 2)
        assert sorted(x.name for x in cikti.iterdir()) == ["a.gif", "a.mp4"], "vazgeçince dosya kalmaz"
        p.hareket_kaldir()
        assert not any(k.hareket for s in p.sayfalar for k in s)
    finally:
        kapat(p)


def test_her_sayfada(d):
    """Her sayfada duran öğe üstte görünür, hareketi sayfa değişince baştan başlamaz; istenen sayfada gösterilmez."""
    p = pencere()
    try:
        p.sablon_koy(SABLON["Yeni ürün"](), "Yeni ürün")
        p.bolum_ac("hareket")
        for _ in range(2):
            p._yeni_sayfa([k.kopya() for k in p.s.katmanlar])
        p.ana_d.click()
        assert p.yer == -1 and not p.s.katmanlar and p.s.altlik, "düzenlerken ilk sayfa altta görünür"
        p.oge_koy("Şekiller", next(iter(T.OGELER["Şekiller"])), QPointF(120, 120))
        k = p.s.katmanlar[-1]
        k.vektor["dolgu"] = "#ff00ff"
        p.adim()
        p.renk_degis("#ff00ff", "#00ff00")
        p.hareket_ver("giris", "Yükselme")
        if p.onizleme:
            p.onizleme.kapat()
        assert p.ana[0].hareket and not any(k.hareket for s in p.sayfalar for k in s)
        p.ana_d.click()
        assert p.yer == 0 and p.s.ustluk and not p.s.altlik

        def yesil(im):
            a = dizi(im).astype(int)
            return bool(((a[..., 1] > 200) & (a[..., 0] < 90) & (a[..., 2] < 90)).any())
        b = p._belge()
        assert all(yesil(birlestir(S.sayfada(b, i), p.s.w, p.s.h)) for i in range(3))
        o = R.Oynatici(b, 0.2)
        assert R.hareketli(b) and not yesil(o.resim(0)) and yesil(o.resim(o.sayfa - 0.05)) and yesil(o.resim(o.sayfa + 0.01)), "ikinci sayfada yeniden girmez"
        p.sayfaya_git(1)
        p.e_ana_yok.trigger()
        b = p._belge()
        assert p.e_ana_yok.isChecked() and [yesil(birlestir(S.sayfada(b, i), p.s.w, p.s.h)) for i in range(3)] == [True, False, True]
        belge_yaz(d / "her.tds", b)
        b = belge_oku(d / "her.tds")
        assert b["bilgi"]["ustte"] and b["hangi"] == [0, -1, 0] and b["ana"][0].hareket
        p.sayfaya_git(-1)
        p.grab()
        p.zemin_koy("#112233")
        assert p.yer == 0 and len(p.ana) == 1, "zemin sayfaya gider"
        p.sayfaya_git(-1)
        p.palet_uygula(next(iter(T.PALETLER)))
        p.hareket_kaldir()
        assert not p.ana[0].hareket
    finally:
        kapat(p)


def test_mockup():
    """Ürünler açık sayfayla görünür, sayfa değişince yenilenir; tıklanan ürün Umay'ın üstünde açılır, sonuç açılınca Ülgen'e geçilir."""
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.menu_goster()
    w.bolume_git(7)
    p, asil, gelen = w.tasarim, MockupPenceresi.exec_, []
    p.sablon_koy(SABLON["İndirim"](), "İndirim")

    def ac(tikla, kapat_):
        def exec_(m):
            gelen.append((m.urun, m.ad, m.tasarim))
            assert m.parent() is p and w.ekrandaki() is p
            kapat_(m)
            return m.result()
        MockupPenceresi.exec_ = exec_
        tikla()
        return gelen.pop()
    try:
        p.bolum_ac("mockup")
        assert [k.ad for k in p.mockup_izgara.kutucuklar] == [u["ad"] for u in mockup.URUNLER.values()]
        bekle(lambda: len(p.mockup_resim) == len(mockup.URUNLER))
        eski = p.mockup_resim["telefon"].toImage()
        p.zemin_koy("#00ff00")
        bekle(lambda: p.mockup_resim["telefon"].toImage() != eski)
        urun, ad, t = ac(lambda: QTest.mouseClick(kutucuk(p, "Kupa"), Qt.LeftButton), lambda m: m.reject())
        assert urun == "kupa" and ad == Path(p.ad).stem and t.shape[:2] == (p.s.h, p.s.w) and w.ekrandaki() is p and not w.studyo.s.w
        # Gönder menüsü son ürünle açar; her sayfada duranlar düzenlenirken sayfaya döner
        p.sayfaya_git(-1)
        assert ac(lambda: p.e_gonderler["mockup"].trigger(), lambda m: m.ulgende_ac())[0] == "kupa"
        assert p.yer == 0 and w.ekrandaki() is w.studyo and [k.ad for k in w.studyo.s.katmanlar] == ["Kupa", "Tasarım"]
    finally:
        MockupPenceresi.exec_ = asil
        for x in w._moduller()[1:]:
            if x:
                x.kayitli = x.sira
        w.close()


def test_uygulama(klasor):
    """Ana menüden açılır, Gönder iki yöne çalışır, eğitim baştan sona yapılır."""
    p = uygulama.Pencere()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    try:
        p.menu_goster()
        p.bolume_git(7)
        u = p.tasarim
        assert p.ekrandaki() is u and u.s.w == 1080
        u.resize(1440, 860)
        u.sablon_koy(SABLON["İndirim"](), "İndirim")
        n = len(u.s.katmanlar)
        u._resim_gonder("tuval")
        assert p.ekrandaki() is p.studyo and (p.studyo.s.w, p.studyo.s.h) == (u.s.w, u.s.h)
        p.studyo._resim_gonder("tasarim")
        assert p.ekrandaki() is u and len(u.s.katmanlar) == n + 1 and u.s.katman().im
        u.panel_goster("sol", False)
        assert not u.yigin.isVisible()
        egitim.tasarim_egitimi(u)
        u.sablon_koy(SABLON["Alıntı"](), "Alıntı")
        if klasor:
            for ad in ("İndirim", "Yeni ürün"):
                u.bos_belge()
                u.sablon_koy(SABLON[ad](), ad)
                for b, _, _ in u.BOLUMLER:
                    u.bolum_ac(b)
                    QApplication.processEvents()
                    u.grab().save(str(Path(klasor) / f"tasarim_{b}.png"))
    finally:
        for x in p._moduller()[1:]:
            if x:
                x.kayitli = getattr(x, "sira", 0)
        p.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        uygulama.VERI = Path(gecici) / "veri"  # kullanıcının gerçek ayarlarına dokunma
        a, cevap = uygulama.uygulama(), {}
        QFileDialog.getSaveFileName = staticmethod(lambda *_, **__: cevap["hedef"])
        QMessageBox.question = staticmethod(lambda *_, **__: QMessageBox.Yes)
        for f in (test_malzeme, test_sablon, test_yazi, test_uzayan_yazi, lambda: test_efekt(Path(gecici)), test_tuvalde_yazma, test_akici, lambda: test_oge_cikar(Path(gecici)), test_fare, test_renk_zemin, test_foto, lambda: test_marka(Path(gecici)), lambda: test_hareket(Path(gecici)), lambda: test_her_sayfada(Path(gecici)), test_mockup):
            f()
            print("tamam", f.__name__)
        test_dosya(cevap)
        test_uygulama(sys.argv[1] if len(sys.argv) > 1 else None)
        print("Tasarım testleri geçti")
