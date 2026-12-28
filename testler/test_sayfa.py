# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Sayfa bölümünün kontrolleri. Çalıştır: python testler/test_sayfa.py [ekran görüntüsü klasörü]"""
import io
import json
import re
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from PyQt5.QtCore import QEvent, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import akis
import katman as K
import liste
import sayfa as S
import uygulama
from cizim import Cizim
from test_uygulama import bekle, suruk

UZUN = "Bu paragraf kutunun genişliğine göre kendisi satır atlar. " * 8
YAZI = {"metin": UZUN, "font": "Segoe UI", "boy": 40, "renk": "#222222", "kalin": False, "italik": False}
KUCUK = {**S.BILGI, "w": 600, "h": 800, "dpi": 72, "kenar": 20.0, "sutun": 2}


def pencere(bilgi=S.BILGI):
    p = S.Sayfa()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.setWindowState(Qt.WindowNoState)
    p.resize(1280, 800)
    p.bos_belge(bilgi)
    return p


def kare(renk="#cc0000", x=100, y=100, boy=100):
    return K.sekil_katmani("kare", "dikdortgen", QPointF(x, y), QPointF(x + boy, y + boy), 4, True, QColor(renk))


def kapat(p):
    p.kayitli = p.sira
    p.close()


def adlar(p):
    return [[k.ad for k in s] for s in p.sayfalar]


def ekran(p, x, y):
    return p.s.gorunus().map(QPointF(x, y)).toPoint()


def test_sayfalar():
    """Sayfa işlemleri ve sayfa içi değişiklikler tek geçmişte; geri alınca hiçbir sayfanın işi kaybolmaz."""
    p = pencere(KUCUK)
    s = p.s
    assert (s.w, s.h) == (600, 800) and p.sira == p.kayitli and not s.katmanlar and s.katman() is None
    for f in (p.sil, p.cogalt, lambda: p.sirala(1), lambda: p.ayna(True), p.konum_sifirla, lambda: p._yazi_duzenle(None)):
        f()  # boş sayfada çökmez
    assert p.sira == 0
    a = kare()
    a.ad = "bir"
    p.katman_ekle(a)
    p.sayfa_ekle()
    assert p.yer == 1 and adlar(p) == [["bir"], []] and p.sayfa_liste.count() == 2
    b = kare()
    b.ad = "iki"
    p.katman_ekle(b)
    p.sayfaya_git(0)
    n = p.sira
    p.sayfaya_git(1)
    assert p.sira == n and s.katman().ad == "iki", "sayfa değiştirmek adım sayılmaz"
    p.sayfa_cogalt()
    s.katman().ad = "uc"
    p.adim()
    assert adlar(p) == [["bir"], ["iki"], ["uc"]], "kopya aslından bağımsız"
    p.sayfa_tasi(-1)
    assert adlar(p) == [["bir"], ["uc"], ["iki"]] and p.yer == 1
    p.sayfaya_git(0)
    p.sayfa_sil()
    assert adlar(p) == [["uc"], ["iki"]] and p.yer == 0
    p.git(-1)
    assert adlar(p) == [["bir"], ["uc"], ["iki"]] and s.katman().ad == "bir"
    p.git(-1)
    p.git(-1)
    assert adlar(p) == [["bir"], ["iki"], ["iki"]] and p.yer == 2, "geri alınan değişikliğin sayfası açılır"
    while p.sira:
        p.git(-1)
    assert adlar(p) == [[]] and p.sira == p.kayitli
    while p.sira < len(p.gecmis) - 1:
        p.git(1)
    assert adlar(p) == [["uc"], ["iki"]]
    # bekleyen (400 ms) değişiklik sayfa değişince kendi sayfasına yazılır
    p.sayfaya_git(0)
    p._opaklik_yaz(40)
    p.sayfaya_git(1)
    assert p.sayfalar[0][0].opaklik == 0.4 and s.katman().opaklik == 1
    # başka sayfadayken geri almak öteki sayfadaki değişikliği gösterir
    p.git(-1)
    assert p.yer == 0 and s.katman().opaklik == 1
    # geri alınca açılan koldan yeni iş yapılırsa ileri kol silinir, belge tutarlı kalır
    p.sayfa_ekle()
    assert adlar(p) == [["uc"], [], ["iki"]] and not p.e_ileri.isEnabled() and len(p.belgeler) == len(p.gecmis)
    # son katman ve son sayfa
    p.sayfaya_git(0)
    p.sil()
    assert s.katman() is None and p.sayfalar[0] == []
    p.katman_ekle(kare())
    assert len(p.sayfalar[0]) == 1 and s.aktif == 0
    p.sayfa_sil()
    p.sayfa_sil()
    p.sayfa_sil()
    assert len(p.sayfalar) == 1
    # geçmiş 60 adımda kırpılır, belge hâlleri de onunla gider
    for _ in range(70):
        p.sayfa_ekle()
    assert len(p.gecmis) == len(p.belgeler) == 60
    p.git(-1)
    assert len(p.sayfalar) == 70
    kapat(p)
    assert not p.sayfalar and not p.belgeler


def test_fare(cek):
    """Listeden sayfa seçme, tıklayarak seçme, kalem ve boş sayfanın ilk resmi fareyle çalışır."""
    p = pencere(KUCUK)
    s = p.s
    p.sayfa_ekle()
    p.sayfa_ekle()
    QTest.mouseClick(p.sayfa_liste.viewport(), Qt.LeftButton, pos=p.sayfa_liste.visualItemRect(p.sayfa_liste.item(1)).center())
    assert p.yer == 1 and p.sayfa_liste.currentRow() == 1
    im = K.bos(200, 200)
    im.fill(QColor("#00aa00"))
    p.katman_ekle(K.Katman("resim", 300, 400, im))
    QTest.mousePress(s, Qt.LeftButton, Qt.ControlModifier, ekran(p, 300, 400))
    suruk(s, ekran(p, 350, 450))
    QTest.mouseRelease(s, Qt.LeftButton, Qt.ControlModifier, ekran(p, 350, 450))
    assert abs(s.katman().x - 350) < 3, "ilk katman resim olsa da taşınır"
    p.git(-1)
    # tek noktalı yol boş sayfada iz bırakmaz
    p.sayfaya_git(0)
    p._arac("kalem")
    QTest.mouseClick(s, Qt.LeftButton, pos=ekran(p, 100, 100))
    assert len(s.katmanlar) == 1
    p.sayfaya_git(2)
    assert p.sayfalar[0] == []
    # nokta geri alınınca çizim sürer
    for q in ((100, 100), (300, 100), (300, 300)):
        QTest.mouseClick(s, Qt.LeftButton, pos=ekran(p, *q))
    p.git(-1)
    assert s.kalem is s.katman() and len(s.kalem.vektor["yollar"][0]["n"]) == 2
    # damlalık kâğıdı beyaz, ana sayfayı kendi renginde görür
    p.sayfaya_git(-1)
    p.katman_ekle(kare("#0000ff", 0, 0))
    p.sayfaya_git(1)
    p._arac("damlalik")
    QTest.mouseClick(s, Qt.LeftButton, pos=ekran(p, 50, 50))
    assert s.renk.name() == "#0000ff"
    QTest.mouseClick(s, Qt.LeftButton, pos=ekran(p, 550, 700))
    assert s.renk.name() == "#ffffff"
    kapat(p)


def test_ana_sayfa(cek):
    """Ana sayfa her sayfanın altında çizilir, numara çizerken yazılır; ana sayfanın kendisi değişmez."""
    p = pencere(KUCUK)
    s = p.s
    p.sayfa_ekle()
    p.numara_ekle()
    assert p.yer == -1 and p.ana_d.isChecked() and s.cizilecek() == s.katmanlar
    p.katman_ekle(kare("#00ff00", 0, 0, 200))
    p.sayfaya_git(1)
    p.katman_ekle(kare("#ff0000", 100, 100, 200))
    assert len(s.altlik) == 2 and len(s.katmanlar) == 1
    assert [S.sayfa_katmanlari(p.ana, [], n)[0].yazi["metin"] for n in (1, 12)] == ["1", "12"] and p.ana[0].yazi["metin"] == "{sayfa}"

    def renk(sayfa, x, y):
        return K.birlestir(S.sayfa_katmanlari(p.ana, p.sayfalar[sayfa], sayfa + 1), 600, 800).pixelColor(x, y).name()
    assert renk(0, 150, 150) == "#00ff00" and renk(1, 150, 150) == "#ff0000" and renk(1, 50, 50) == "#00ff00"
    g = s.grab().toImage()
    o = g.devicePixelRatio()
    q = ekran(p, 50, 50)
    assert g.pixelColor(int(q.x() * o), int(q.y() * o)).name() == "#00ff00", "tuvalde de görünür"
    p.sayfa_sil()  # sayfa işlemi ana sayfayı bozmaz
    p.git(-1)
    p.git(-1)
    p.git(-1)
    assert p.yer == -1 and len(p.ana) == 1, "ana sayfadaki değişiklik de aynı geçmişte"
    p.sayfa_sil()  # ana sayfa silinmez
    assert len(p.sayfalar) == 2
    kapat(p)


def test_metin(cek):
    """Metin kutuda satır atlar, hizalanır; sığmayan satır gizlenir ve kullanıcıya gösterilir."""
    p = pencere()
    s = p.s
    p.belge_ayarla({**S.BILGI, "sutun": 2})
    sol, sag = S.sutunlar(p.bilgi)[1]
    p.yazi_ekle(dict(YAZI), QPointF(sol + 50, 500))
    k = s.katman()
    satirlar, yuk, tasti = k.duzen()
    assert len(satirlar) > 3 and not tasti and k.yazi["en"] == sag - sol
    assert all(x.naturalTextWidth() <= k.yazi["en"] + 1 for x in satirlar)
    kose = k.matris().map(QPointF(0, 0))
    assert abs(kose.x() - sol) < 1 and abs(kose.y() - 500) < 1

    def iz(k):  # yazının soldan ve sağdan boşluğu (ilk satır)
        a = K.dizi(K.birlestir([k], s.w, s.h))[..., 3] > 128
        x = np.nonzero(a[500:500 + 45].any(0))[0]
        return x[0] - sol, sag - x[-1]
    bosluk = {}
    for h in K.HIZALAR:
        p._kutu_yaz(hiza=h)
        bosluk[h] = iz(s.katman())
    assert bosluk["sol"][0] < 8 < bosluk["sol"][1] and bosluk["sag"][1] < 8 < bosluk["sag"][0], bosluk
    assert abs(bosluk["orta"][0] - bosluk["orta"][1]) < 8 and max(bosluk["iki"]) < 8, bosluk
    # aralık ve genişlik
    n = len(satirlar)
    p._kutu_yaz(aralik=200)
    assert k.duzen()[1] > yuk * 1.3 and k.tasti() and p.kutu_tasti.isVisibleTo(p)
    p.adim()
    assert "taşıyor" in p.sayfa_liste.item(0).text()
    cek(p, "40_metin_tasiyor")
    q = ekran(p, *(lambda r: (r.x(), r.y()))(k.matris().map(QPointF(*k.boyut()))))
    g = s.grab().toImage()
    o = g.devicePixelRatio()
    assert g.pixelColor(int((q.x() + 7) * o), int((q.y() - 7) * o)).name() == "#e5484d", "taşma işareti"
    p._kutu_yaz(yuk=0)
    assert not k.tasti() and len(k.duzen()[0]) == n
    p._kutu_yaz(en=2 * (sag - sol))
    assert len(k.duzen()[0]) < n and abs(k.matris().map(QPointF(0, 0)).x() - sol) < 1, "sol üst köşe yerinde"
    # köşeden çekmek yazıyı büyütmez, kutuyu genişletir
    p.adim()
    kose, sag_alt = k.matris().map(QPointF(0, 0)), k.matris().map(QPointF(*k.boyut()))
    QTest.mousePress(s, Qt.LeftButton, pos=ekran(p, sag_alt.x(), sag_alt.y()))
    suruk(s, ekran(p, sag_alt.x() - 700, sag_alt.y() + 300))
    QTest.mouseRelease(s, Qt.LeftButton, pos=ekran(p, sag_alt.x() - 700, sag_alt.y() + 300))
    yeni = k.matris().map(QPointF(0, 0))
    assert k.olcek == 1 and abs(k.yazi["en"] - 2 * (sag - sol) + 700) < 10 and abs(yeni.x() - kose.x()) + abs(yeni.y() - kose.y()) < 1
    p.git(-1)
    assert abs(s.katman().yazi["en"] - 2 * (sag - sol)) < 1
    # kenarlı kutu ile düz kutu aynı yerden bölünür; kavis verilen yazı kutudan çıkar
    a, b = S.Metin("", 0, 0, yazi={**S.KUTU, **YAZI, "en": 500, "yuk": 900}), S.Metin("", 0, 0, yazi={**S.KUTU, **YAZI, "en": 500, "yuk": 900, "kenar": 3})
    assert len(a.duzen()[0]) == len(b.duzen()[0]) and b._yazi_yolu().boundingRect().width() <= 510
    a.yazi["kavis"] = 30
    a.degisti()
    assert not a.kutulu() and a.boyut()[0] > 500
    # yazı penceresinden düzenlemek kutuyu korur
    eski = K.YaziPenceresi.exec_
    K.YaziPenceresi.exec_ = lambda d: d.metin.setPlainText("kısa") or 1
    try:
        p._yazi_duzenle(s.katman())
    finally:
        K.YaziPenceresi.exec_ = eski
    assert s.katman().yazi["metin"] == "kısa" and s.katman().kutulu()
    kapat(p)


def test_barkod(d, cek):
    """Barkodlar ölçünlerine uyar; pencereden ve listeden değişir, dosyada kalır, zemini okuyucunun istediği boşluğu korur."""
    import barkod
    import liste
    assert barkod.duzelt("ean13", "400638133393") == "4006381333931" and barkod.duzelt("upca", "0-36000-29145-2") == "036000291452"
    for tur, kotu in (("ean13", "4006381333932"), ("ean13", "12"), ("ean8", "x"), ("code128", "ş"), ("code39", "a*"), ("code128", " "), ("itf14", "1" * 15), ("code128", "a" * 81)):
        try:
            barkod.duzelt(tur, kotu)
            raise AssertionError((tur, kotu))
        except ValueError:
            pass
    assert len(set(barkod._128)) == 107 and all(sum(map(int, x)) == 11 for x in barkod._128[:-1]) and len(set(barkod._39.values())) == 44
    assert barkod.cizgiler("code128", "PJJ123C") == "".join(barkod._enler(barkod._128[k]) for k in (104, 48, 42, 42, 17, 18, 19, 35, 55, 106))
    assert barkod.cizgiler("code128", "1234") == "".join(barkod._enler(barkod._128[k]) for k in (105, 12, 34, 82, 106)), "rakamlar ikişer ikişer"

    def kod(L, w=600, h=800):
        a = K.dizi(K.birlestir(L, w, h))[:, :w, :3].copy()
        return cv2.barcode.BarcodeDetector().detectAndDecodeWithType(cv2.resize(a, None, fx=2, fy=2))[1]
    p = pencere({**KUCUK, "dpi": 300, "kenar": 3.0})
    s = p.s
    eski, uyari = barkod.BarkodPenceresi.exec_, QMessageBox.warning
    try:
        def doldur(x, tur, metin):
            x.tur.setCurrentIndex(x.tur.findData(tur))
            x.metin.setText("123")
            assert not x.tamam.isEnabled() and "rakam" in x.durum.text()
            x.metin.setText(metin)
            assert x.tamam.isEnabled() and not x.gorunus.pixmap().isNull()
            cek(x, "47_barkod")
            return QDialog.Accepted
        barkod.BarkodPenceresi.exec_ = lambda x: doldur(x, "ean13", "400638133393")
        p.barkod_sec()
        z, k = s.katmanlar
        assert z.grup == k.grup > 0 and "4006381333931" in kod(s.katmanlar)
        s.aktif, yer = 1, (k.x, k.y)
        barkod.BarkodPenceresi.exec_ = lambda x: doldur(x, "ean8", "{Kod}")
        p.barkod_sec()
        z, k = s.katmanlar
        assert (k.x, k.y) == yer and k.vektor["barkod"]["metin"] == "{Kod}" and z.vektor["w"] > k.vektor["w"], "zemin yeni ene uyar"
    finally:
        barkod.BarkodPenceresi.exec_, QMessageBox.warning = eski, uyari
    belge = p._belge()
    S.belge_yaz(d / "b.tsf", belge)
    belge = S.belge_oku(d / "b.tsf")
    assert belge["sayfalar"][0][1].vektor["barkod"]["tur"] == "ean8" and liste.alanlar(belge["sayfalar"][0]) == ["Kod"]
    b = liste.uret(belge, [{"kod": "8690000"}, {"kod": "12345670"}])
    assert "86900003" in kod(b["sayfalar"][0]) and "12345670" in kod(b["sayfalar"][1])
    try:
        liste.uret(belge, [{"kod": "8690000"}, {"kod": "1"}])
        raise AssertionError
    except ValueError as h:
        assert "2. satır" in str(h)
    uzun = barkod.katmanlar({"tur": "code128", "metin": "A", "yazili": True}, 0, 0, 2)[1]
    en = uzun.vektor["w"]
    barkod.yaz(uzun, {"tur": "code128", "metin": "Uzun bir icerik", "yazili": True})
    assert abs(uzun.vektor["w"] - en) < 1, "listeden gelen uzun içerik zemine sığar"
    kapat(p)


def test_liste(d, cek):
    """Listeden üretim: her satır kendi sayfası, kendi QR kodu; şablon değişmez. Kötü listeler anlaşılır hata verir."""
    import liste
    import qr

    def kod(katmanlar, w, h):
        return cv2.QRCodeDetector().detectAndDecode(K.dizi(K.birlestir(katmanlar, w, h))[:, :w, :3].copy())[0]
    csv = d / "liste.csv"
    for ham, beklenen in (("Ad;Soyad\r\nIşıl;Öz\r\n;\r\nCan;\"A;B\"\r\n".encode("utf-8-sig"), ["Öz", "A;B"]), ("Ad;Soyad\nIşıl;Öz\n".encode("cp1254"), ["Öz"]),
                          ("Ad\tSoyad\nIşıl\tÖz\n".encode("utf-16"), ["Öz"]), ("Ad,Soyad,\nIşıl,Öz,x\nCan\n".encode(), ["Öz", ""])):
        csv.write_bytes(ham)
        s, r = liste.oku(csv)
        assert s == ["Ad", "Soyad"] and [x["soyad"] for x in r] == beklenen, ham
    for ham in (b"", b"Ad\n", b"PK\x03\x04", b"Ad;ad\n1;2\n"):
        csv.write_bytes(ham)
        try:
            liste.oku(csv)
            raise AssertionError(ham)
        except ValueError:
            pass
    p = pencere(KUCUK)
    s = p.s
    kutular = QMessageBox.question, QMessageBox.information, QMessageBox.warning, S.QFileDialog.getOpenFileName, p.birakilabilir
    soylenen = []
    QMessageBox.question = lambda *a: soylenen.append(a[2]) or QMessageBox.Ok
    QMessageBox.information = QMessageBox.warning = lambda *a: soylenen.append(a[2])
    S.QFileDialog.getOpenFileName = lambda *a: (str(csv), "")
    p.birakilabilir = lambda: True
    try:
        csv.write_bytes("AD;Link;Boş\nIşıl;a1;\nCan;b2;\n".encode())
        p.katman_ekle(kare(x=100, y=700))
        p.listeden_uret()
        assert "{AD}" in soylenen[-1] and len(p.sayfalar) == 1, "yer yoksa ne yazılacağı söylenir"
        p.yazi_ekle(dict(YAZI, metin="Sayın { ad }, {yok}"), QPointF(100, 100))
        p.yazi_ekle(dict(YAZI, metin="{Boş}"), QPointF(100, 200))
        p.qr_ekle("https://ornek.com/{Link}")
        assert [k.ad for k in s.katmanlar[-2:]] == ["QR zemini", "QR kod"] and s.katmanlar[-1].grup == s.katmanlar[-2].grup > 0
        assert kod(s.katmanlar, 600, 800) == "https://ornek.com/{Link}"
        p.sayfa_ekle()
        sablon = p._belge()
        p.listeden_uret()
        assert "4 sayfalık" in soylenen[-1] and "{yok}" in soylenen[-1]
        assert len(p.sayfalar) == 4 and p.sira != p.kayitli and not p.proje and not p.sayfalar[1]
        for i, (ad, link) in enumerate((("Işıl", "a1"), ("Can", "b2"))):
            L = p.sayfalar[2 * i]
            assert L[1].yazi["metin"] == f"Sayın {ad}, {{yok}}" and not L[2].gorunur and kod(L, 600, 800) == f"https://ornek.com/{link}"
        assert p.sayfalar[0][0] is not p.sayfalar[2][1] and sablon["sayfalar"][0][1].yazi["metin"] == "Sayın { ad }, {yok}"
        S.belge_yaz(d / "l.tsf", p._belge())
        assert S.belge_oku(d / "l.tsf")["sayfalar"][2][-1].vektor["qr"].endswith("b2")
        cek(p, "43_liste")
        # seçili kodun içeriği pencereden değişir, yeri kalır; tek geri alma adımıdır
        p.sayfaya_git(0)
        s.aktif, n = next(i for i, k in enumerate(s.katmanlar) if k.ad == "QR kod"), len(s.katmanlar)
        yer, eski = (s.katman().x, s.katman().y, s.katman().boyut()), qr.QrPenceresi.exec_
        qr.QrPenceresi.exec_ = lambda x: (cek(x, "44_qr"), x.tur.setCurrentIndex(1), x.alanlar[1][0].setText("Ev;1"), x.alanlar[1][1].setText("abc"), x._bitir(), x.result())[-1]
        try:
            p.qr_sec()
        finally:
            qr.QrPenceresi.exec_ = eski
        assert kod(s.katmanlar, 600, 800) == r"WIFI:T:WPA;S:Ev\;1;P:abc;;" and len(s.katmanlar) == n and (s.katman().x, s.katman().y, s.katman().boyut()) == yer
        p.git(-1)
        assert kod(s.katmanlar, 600, 800) == "https://ornek.com/a1"
        p.sayfaya_git(-1)
        p.yazi_ekle(dict(YAZI, metin="{AD}"), QPointF(100, 100))
        p.listeden_uret()
        assert "Ana sayfa" in soylenen[-1]
    finally:
        QMessageBox.question, QMessageBox.information, QMessageBox.warning, S.QFileDialog.getOpenFileName, p.birakilabilir = kutular
    kapat(p)
    for metin in ("", "x" * 801):
        try:
            qr.katmanlar(metin, 0, 0, 100)
            raise AssertionError
        except ValueError:
            pass
    b = {"bilgi": KUCUK, "ana": [], "sayfalar": [[]]}
    try:
        liste.uret(b, [{}] * 501)
        raise AssertionError
    except ValueError:
        pass


def test_kilavuz(cek):
    """Taşınan katman kenar boşluğuna, sütuna ve taşma çizgisine yapışır; Ctrl ile yapışmaz."""
    p = pencere(KUCUK)
    s = p.s
    kenar, (sol, sag) = S.px(KUCUK, 20), S.sutunlar(KUCUK)[1]
    assert abs(sag - (600 - kenar)) < 1e-6 and not S.sutunlar({**KUCUK, "kenar": 200.0})
    p.katman_ekle(kare(x=200, y=300))
    k = s.katman()
    for mod, x, y, bx, by in ((Qt.NoModifier, sol + 3, kenar - 3, sol, kenar), (Qt.ControlModifier, sol + 3, kenar - 3, None, None),
                              (Qt.NoModifier, -S.px(KUCUK, 3) - 2, 500, -S.px(KUCUK, 3), None)):
        k.x, k.y = 250, 350
        QTest.mousePress(s, Qt.LeftButton, mod, ekran(p, 250, 350))
        s.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(ekran(p, x + 50, y + 50)), Qt.NoButton, Qt.LeftButton, mod))
        r = k.matris().mapRect(QRectF(0, 0, *k.boyut()))
        QTest.mouseRelease(s, Qt.LeftButton, mod, ekran(p, x + 50, y + 50))
        if bx is None:
            assert abs(r.left() - sol) > 0.1  # yapışsa fark sıfır olurdu; ekran pikseline yuvarlama 3'ü azaltabilir
        else:
            assert abs(r.left() - bx) < 1e-6 and (by is None or abs(r.top() - by) < 1e-6), (r, bx, by)
    kapat(p)


def test_belge(d):
    """.tsf gidiş dönüş, bozuk dosyalar ve belge ayarı."""
    p = pencere(KUCUK)
    p.yazi_ekle(dict(YAZI, boy=14), QPointF(100, 100))
    p._kutu_yaz(hiza="iki", aralik=150)
    im = K.bos(50, 40)
    im.fill(QColor("#123456"))
    p.katman_ekle(K.Katman("resim", 200, 200, im))
    p.sayfa_ekle()
    p.numara_ekle()
    p.proje = str(d / "b.tsf")
    assert p.proje_kaydet() and p.sira == p.kayitli
    yeni = S.belge_oku(d / "b.tsf")
    assert yeni["bilgi"] == p.bilgi and [len(x) for x in yeni["sayfalar"]] == [2, 0] and yeni["ana"][0].yazi["metin"] == "{sayfa}"
    a, b = p.sayfalar[0][0], yeni["sayfalar"][0][0]
    assert isinstance(b, S.Metin) and {k: b.yazi[k] for k in S.KUTU} == {k: a.yazi[k] for k in S.KUTU} and b.yazi["hiza"] == "iki"
    assert yeni["sayfalar"][0][1].im.pixelColor(5, 5).name() == "#123456"
    p._projeyi_ac(str(d / "b.tsf"), "b.tsf", str(d / "b.tsf"))
    assert p.sira == p.kayitli and len(p.sayfalar) == 2 and p.s.katman().ad == "resim" and p.ana
    # boyut değişince içerik sığar, tek adımda geri alınır
    p.belge_ayarla({**KUCUK, "w": 1200, "h": 1600})
    assert p.s.w == 1200 and p.sayfalar[0][1].x == 400 and p.sayfalar[0][1].olcek == 2 and p.ana[0].olcek == 2
    p.git(-1)
    assert p.s.w == 600 and p.sayfalar[0][1].x == 200 and p.bilgi == KUCUK
    p.belge_ayarla(dict(KUCUK))
    assert p.sira == 0, "aynı ayar adım sayılmaz"
    # bozuk dosyalar
    with zipfile.ZipFile(d / "b.tsf") as z:
        icerik = {n: z.read(n) for n in z.namelist()}
    j = json.loads(icerik["belge.json"])

    def degis(**ek):
        return {**icerik, "belge.json": json.dumps({**j, **ek}).encode()}
    with zipfile.ZipFile(io.BytesIO(icerik["0.fdk"])) as z:
        ic = {n: z.read(n) for n in z.namelist()}
    kotu_ic = json.loads(ic["katmanlar.json"])
    kotu_ic["katmanlar"][0]["yazi"]["en"] = float("nan")
    t = io.BytesIO()
    with zipfile.ZipFile(t, "w") as z:
        for n, v in {**ic, "katmanlar.json": json.dumps(kotu_ic)}.items():
            z.writestr(n, v)
    for kotu in ({}, {"belge.json": b"["}, {"belge.json": b"[]"}, degis(surum=2), degis(sayfalar=[]), degis(sayfalar=[False] * 501), degis(sayfalar="ab"),
                 degis(sayfalar=[True, True, True]), degis(bilgi={**KUCUK, "w": 601}), degis(bilgi={**KUCUK, "dpi": float("nan")}),
                 degis(bilgi={**KUCUK, "h": 10 ** 9}), degis(bilgi={**KUCUK, "sutun": "3"}), degis(bilgi=None), {**icerik, "0.fdk": b"x"},
                 {**icerik, "0.fdk": t.getvalue()}):
        with zipfile.ZipFile(d / "k.tsf", "w") as z:
            for n, v in kotu.items():
                z.writestr(n, v)
        try:
            S.belge_oku(d / "k.tsf")
            raise AssertionError(f"bozuk belge açıldı: {str(kotu)[:200]}")
        except ValueError:
            pass
    # stüdyonun .fdk dosyasında kutu alanı yoktur; .tsf stüdyoda hata verir ama çökmez
    k = K.Katman("y", 5, 5, yazi=dict(YAZI))
    K.proje_yaz(d / "s.fdk", 100, 100, [k])
    y = K.proje_oku(d / "s.fdk")[2][0]
    assert type(y) is K.Katman and "en" not in y.yazi
    try:
        K.proje_oku(d / "b.tsf")
        raise AssertionError
    except ValueError:
        pass
    kapat(p)


def test_aktar(d, cek):
    """PDF: sayfa sayısı, gerçek boy, taşma payı, yazının yazı olarak kalması. PNG/JPEG: her sayfa ayrı dosya."""
    p = pencere()
    p.yazi_ekle(dict(YAZI), QPointF(400, 400))
    p.sayfa_ekle()
    p.katman_ekle(kare("#ff0000", -50, -50, 600))
    p.sayfa_ekle()

    def oku(ad):
        v = (d / ad).read_bytes()
        kutular = re.findall(rb"/MediaBox \[([\d. ]+)\]", v)
        return v, len(re.findall(rb"/Type /Page\b(?!s)", v)), [tuple(float(x) for x in k.split()) for k in kutular]
    S.pdf_yaz(d / "a.pdf", p._belge())
    v, n, kutular = oku("a.pdf")
    assert v.startswith(b"%PDF") and n == 3 and all(k == (0, 0, 595, 842) for k in kutular) and len(kutular) == 3, (n, kutular)
    assert b"/FontFile2" in v or b"/FontFile3" in v, "yazı tipi gömülü, metin seçilebilir"
    assert b"/Subtype /Image" not in v, "yazı ve şekil resme dönüşmez"
    S.pdf_yaz(d / "t.pdf", p._belge(), True)
    assert oku("t.pdf")[2][0] == (0, 0, 612, 859)
    try:
        import pymupdf  # varsa çıktıyı tuvaldekiyle de karşılaştır
    except ImportError:
        pymupdf = None
    if pymupdf:
        for i in (0, 1):
            with pymupdf.open(d / "a.pdf") as x:
                r = x[i].get_pixmap(dpi=300)
            r = np.frombuffer(r.samples, np.uint8).reshape(r.h, r.w, 3)[:3500, :2470].astype(int)
            p.resimleri_yaz(p.resim_yollari(d / "kars.png"))
            t = np.array(Image.open(d / f"kars-{i + 1}.png").convert("RGB"))[:3500, :2470].astype(int)
            fark = np.abs(cv2.blur((r - t).astype(np.float32), (15, 15))).max()
            assert fark < 60, (i, fark)
    # karışım modu olan katman ve altı resim olur, üstündeki yazı yazı kalır
    p.sayfaya_git(1)
    p.s.katman().karisim = "Çarp (koyulaştır)"
    p.adim()
    p.yazi_ekle(dict(YAZI), QPointF(400, 1400))
    S.pdf_yaz(d / "m.pdf", p._belge())
    v = oku("m.pdf")[0]
    assert v.count(b"/Subtype /Image") >= 1 and (b"/FontFile2" in v or b"/FontFile3" in v)
    # kırpılı katman PDF'te de kırpılı kalır; tabanı gizliyse o da görünmez, daha alttakine kırpılmaz
    p.sayfaya_git(2)
    for k in (kare("#ffffff", 0, 0, 1200), kare("#0000ff", 300, 300, 300), kare("#00ff00", 0, 0, 1200)):
        p.katman_ekle(k)
    p.alttakine_kirp()
    if pymupdf:
        for taban_gorunur, orta in ((True, (0, 255, 0)), (False, (255, 255, 255))):
            p.s.katmanlar[-2].gorunur = taban_gorunur
            p.adim()
            S.pdf_yaz(d / "k.pdf", p._belge())
            with pymupdf.open(d / "k.pdf") as x:
                r = x[2].get_pixmap(dpi=300)
            assert np.abs(np.array(r.pixel(450, 450)) - orta).max() < 8, (taban_gorunur, r.pixel(450, 450))
            assert min(r.pixel(900, 900)) > 247
    # pencereden: uzantı seçilen türden gelir, var olan dosyalar sorulur, taşan metin uyarılır
    sorular = []
    eski = QFileDialog.getSaveFileName, QMessageBox.question
    QMessageBox.question = lambda *a, **k: sorular.append(a[1]) or QMessageBox.Yes
    try:
        for ad, tur in (("x", "PNG, her sayfa ayrı dosya (*.png)"), ("x", "JPEG, her sayfa ayrı dosya (*.jpg)"), ("x", "PDF, bütün sayfalar (*.pdf)"),
                        ("y.pdf", "PDF, 3 mm taşma payıyla (*.pdf)")):
            QFileDialog.getSaveFileName = lambda *a, ad=ad, tur=tur: (str(d / ad), tur)
            p.disa_aktar()
        assert all((d / f"x-{i}{u}").exists() for i in (1, 2, 3) for u in (".png", ".jpg")) and oku("x.pdf")[1] == 3
        assert oku("y.pdf")[2][0] == (0, 0, 612, 859) and not sorular
        with Image.open(d / "x-3.png") as im:
            assert im.size == (2480, 3508) and im.convert("RGB").getpixel((5, 5)) == (255, 255, 255)
        # önerilen ad: son kullanılan türde, dolu adın sonunda (1), (2); her sayfası ayrı dosya olan çıktıda sayfalara bakılır
        proje, p.proje, sorulan = p.proje, str(d / "x.tsf"), []
        QFileDialog.getSaveFileName = lambda *a: sorulan.append(a) or ("", "")
        for tur, ad in (("PNG, her sayfa ayrı dosya (*.png)", "x (1).png"), ("PDF, bütün sayfalar (*.pdf)", "x (1).pdf")):
            p.son_tur = tur
            p.disa_aktar()
            assert sorulan[-1][2] == str(d / ad) and sorulan[-1][3].startswith(tur), sorulan[-1]
        p.proje = proje
        p.sayfaya_git(0)
        p._kutu_yaz(yuk=60)
        QFileDialog.getSaveFileName = lambda *a: (str(d / "x.png"), "")
        p.disa_aktar()
        assert sorular == ["Metin taşıyor", "Dosya var"]
    finally:
        QFileDialog.getSaveFileName, QMessageBox.question = eski
    kapat(p)


def test_pencere():
    """Boyut penceresi: hazır boylar dpi'ye göre hesaplanır, özel boy elle girilir."""
    d = S.BelgePenceresi(None, "Yeni belge", S.BILGI)
    assert d.deger() == S.BILGI and d.boyut.currentText().startswith("A4") and d.olcu.text() == "210 x 297 mm"
    d.k["dpi"].setValue(150)
    assert (d.deger()["w"], d.deger()["h"]) == (1240, 1754)
    for ad, b in (("A5", (1748, 2480, 300)), ("Kare", (1080, 1080, 96)), ("Dikey", (1080, 1350, 96)), ("Hikâye", (1080, 1920, 96))):
        d.boyut.setCurrentText(next(x for x in S.BOYUTLAR if x.startswith(ad)))
        assert tuple(d.deger()[a] for a in ("w", "h", "dpi")) == b
    d.boyut.setCurrentText("Özel")
    d.k["w"].setValue(777)
    assert d.deger()["w"] == 777 and d.k["w"].isEnabled()


def test_bolum(cek):
    """Bölümler arası geçişte iş yerinde kalır; kapanırken sorulur; çökmeden sonra geri gelir."""
    def ac():
        w = uygulama.Pencere()
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.kurtarma_baslat()
        return w
    eski, yanit = (QMessageBox.exec_, QMessageBox.question), ["Vazgeç"]
    try:
        QMessageBox.exec_ = lambda k: next(b for b in k.buttons() if b.text() == yanit[0]).click()
        w = ac()
        w.bolume_git(3)
        p = w.sayfa
        assert p.s.w == 2480 and p.isVisible() and not w.isVisible()
        assert set(p.e_arac) == set(K.CIZIM_ARACLARI) and not p.maske_ekle_d.isVisible() and p.s.arac == "tasi"
        p.belgeyi_kapat()
        assert not p.s.w and w.menu.isVisible() and not p.isVisible(), "dokunulmamış belge sorulmaz, ana menüye dönülür"
        w.bolume_git(3)
        assert w.sayfa is p and p.s.w == 2480 and len(p.sayfalar) == 1
        p.katman_ekle(kare())
        p.sayfa_ekle()
        p.katman_ekle(kare())
        p.numara_ekle()
        once = p.s.katmanlar[0]
        w.bolume_git(2)
        w.bolume_git(3)
        w.bolume_git(0)
        w.bolume_git(3)
        assert p.s.katmanlar[0] is once and p.yer == -1
        # kapanırken sorar: Vazgeç bütün uygulamayı açık tutar
        assert not w.close() and p.s.w
        # ara kayıt, "çökme" ve geri getirme
        p.kurtarma_yaz()
        bekle(S.Sayfa.kurtarma.exists)
        QTest.qWait(200)
        kopya = S.Sayfa.kurtarma.read_bytes()
        yanit[:] = ["Kaydetme"]
        assert w.close() and not S.Sayfa.kurtarma.exists(), "düzgün kapanınca ara kayıt kalmaz"
        S.Sayfa.kurtarma.write_bytes(kopya)
        QMessageBox.question = lambda *a: QMessageBox.Yes
        w = ac()
        p = w.sayfa
        assert [len(x) for x in p.sayfalar] == [1, 1] and len(p.ana) == 1 and p.sira != p.kayitli and w.studyo is None and w.cizim is None
        yanit[:] = ["Vazgeç"]
        assert not w.close()
        yanit[:] = ["Kaydetme"]
        assert w.close() and not S.Sayfa.kurtarma.exists()
    finally:
        QMessageBox.exec_, QMessageBox.question = eski
        K.Studyo.kurtarma = Cizim.kurtarma = S.Sayfa.kurtarma = None


def test_gorunus(cek):
    """Yeni bölümün ekran görüntüleri ve eğitimi; dar pencerede Dışa aktar görünür kalır."""
    p = pencere({**S.BILGI, "sutun": 2})
    for i, r in enumerate(("#3377cc", "#cc7733")):
        p.katman_ekle(kare(r, 250, 250, 2000) if i else kare(r, -60, -60, 900))
        p.yazi_ekle(dict(YAZI, metin=UZUN * 3), QPointF(300 + 1100 * i, 2400))
        p.sayfa_ekle()
    p.numara_ekle()
    p.sayfaya_git(0)
    for w, h in ((1280, 800), (1024, 700)):
        p.resize(w, h)
        QTest.qWait(100)
        assert p.width() == w and p.ust_ana.isVisible() and p.ust_ana.geometry().right() <= p.ust_cubuk.width(), w
        cek(p, f"41_sayfa_{w}")
    p.egitim()
    e = p.acik_egitim
    for i in range(len(e.adimlar)):
        e.git(i)
        QTest.qWait(50)
        assert p.rect().contains(e.geometry()), i
        if i == 1:
            assert not e.tamam
            p.yazi_ekle(dict(YAZI, metin="Merhaba"), QPointF(300, 3000))
            e._yokla()
            assert e.tamam
            cek(p, "42_sayfa_egitim")
    e.kapat()
    kapat(p)


def test_analar(d, cek):
    """Birden çok ana sayfa: her sayfanın kendi ana sayfası, dosyada ve geçmişte."""
    p = pencere(KUCUK)
    p.sayfa_ekle()
    p.sayfa_ekle()  # üç sayfa
    p.sayfaya_git(-1)
    p.katman_ekle(kare("#cc0000", 10, 10, 50))
    p.sayfaya_git(1)
    p.ana_yaz("Kapak", [])
    assert p.yer == -2 and p.hangi == [0, 1, 0] and [ad for ad, _ in p.analar] == ["Kapak"]
    p.katman_ekle(kare("#0000cc", 10, 10, 50))

    def renk(i):
        return p.sayfa_ciktisi(i).pixelColor(30, 30).name()
    assert [renk(i) for i in range(3)] == ["#cc0000", "#0000cc", "#cc0000"]
    p.sayfaya_git(2)
    p.ana_sec.setCurrentIndex(p.ana_sec.findData(-1))
    p.ana_sec.activated.emit(p.ana_sec.currentIndex())
    assert p.hangi == [0, 1, -1] and renk(2) == "#ffffff" and p.ana_sec.currentText() == "Ana: yok"
    p.sayfaya_git(1)
    assert p.ana_sec.currentText() == "Ana: Kapak"
    cek(p, "43_analar")
    p.sayfa_tasi(-1)
    assert p.hangi == [1, 0, -1]
    p.sayfa_cogalt()
    assert p.hangi == [1, 1, 0, -1]
    p.sayfa_sil()
    assert p.hangi == [1, 0, -1]
    S.belge_yaz(d / "analar.tsf", p._belge())
    b = S.belge_oku(d / "analar.tsf")
    assert b["hangi"] == [1, 0, -1] and b["analar"][0][0] == "Kapak" and len(b["analar"][0][1]) == 1
    S.pdf_yaz(d / "analar.pdf", b)
    p.sayfaya_git(-2)
    p.ana_sil()
    assert p.hangi == [0, 0, -1] and not p.analar and p.yer == -1 and renk(0) == "#cc0000"
    p.git(-1)
    assert p.hangi == [1, 0, -1] and len(p.analar) == 1 and p.yer == -1
    for _ in range(p.sira):
        p.git(-1)
    assert not p.analar and len(p.sayfalar) == 1
    kapat(p)


def test_akis(d, cek):
    """Akan yazı: yeni sayfalara, yeni kutuya, seçili kutulara; hiçbir harf kaybolmaz."""
    metin = "\n".join(f"{i}. " + UZUN for i in range(1, 9))
    p = pencere({**KUCUK, "sutun": 1})
    p.yazi_ekle(dict(YAZI, metin=metin, boy=24), QPointF(100, 60))
    k = p.s.katman()
    p._kutu_yaz(yuk=400)
    p._bitir()
    assert k.tasti()

    def zincir():
        L, = S.akis.zincirler(p._canli_sayfalar())[0].values()
        assert "".join(x.yazi["metin"] for *_, x in L) == L[0][2].yazi["akis"]["tam"] and not any(x.tasti() for *_, x in L[:-1])
        return L
    p.akis_sayfalara()
    L = zincir()
    n = len(p.sayfalar)
    assert n > 3 and [i for i, *_ in L] == list(range(n)) and not L[-1][2].tasti() and L[0][2].yazi["akis"]["tam"] == metin and p.yer == 0
    # bölünen paragrafın son satırı da iki yana yaslanır
    p._kutu_yaz(hiza="iki")
    p._bitir()
    if (x := zincir()[0][2]).yazi["akis"]["ek"]:
        s = x.duzen()[0][-1]
        assert s.naturalTextRect().right() > x.yazi["en"] * 0.97, (s.naturalTextRect(), x.yazi["en"])
    cek(p, "44_akis")
    # kutu küçülünce yazı ilerler, silinince öbürlerine geçer
    once = L[1][2].yazi["metin"]
    p.s.aktif = 0
    p._kutu_yaz(yuk=200)
    p._bitir()
    assert p.sayfalar[1][0].yazi["metin"] != once and "".join(x.yazi["metin"] for *_, x in zincir()) == metin
    p.sayfaya_git(1)
    p.sayfa_sil()
    assert len(zincir()) == n - 1 and zincir()[0][2].yazi["akis"]["tam"] == metin and zincir()[-1][2].tasti()
    p.git(-1)
    assert len(zincir()) == n
    # bir kutudaki yazı elle değişince payı yerinde değişir
    p.sayfaya_git(0)
    x = p.s.katmanlar[0]
    x.yazi = {**x.yazi, "metin": "BAŞ " + x.yazi["metin"]}
    x.degisti()
    p.adim()
    assert zincir()[0][2].yazi["akis"]["tam"] == "BAŞ " + metin
    # çoğaltılan sayfadaki kutu akışa girmez
    p.sayfa_cogalt()
    assert len(zincir()) == n and "akis" not in p.sayfalar[1][0].yazi
    S.belge_yaz(d / "akis.tsf", p._belge())
    b = S.belge_oku(d / "akis.tsf")
    for x, y in zip((k.yazi for L in b["sayfalar"] for k in L), (k.yazi for L in p.sayfalar for k in L)):
        assert all(x[a] == y[a] for a in y), {a: (x[a], y[a]) for a in y if x[a] != y[a]}  # okurken eksik alanlar varsayılanla dolar
    # akıştan çıkan kutu kendi yazısını alır
    p.sayfaya_git(2)
    p.s.aktif = 0
    pay = p.s.katman().yazi["metin"]
    p.akis_cikar()
    assert p.s.katman().yazi["metin"] == pay and "akis" not in p.s.katman().yazi and zincir()[0][2].yazi["akis"]["tam"] == ("BAŞ " + metin).replace(pay, "", 1)
    kapat(p)
    # aynı sayfada iki kutu
    p = pencere(KUCUK)
    for x, m in ((100, "Birinci " + UZUN), (400, "İkinci " + UZUN)):
        p.yazi_ekle(dict(YAZI, metin=m, boy=20), QPointF(x, 60))
        p._kutu_yaz(yuk=150)
        p._bitir()
    p.s.ek, p.s.aktif = [p.s.katmanlar[0]], 1
    p.akis_bagla()
    L = zincir()
    assert [x.yazi["metin"][:7] for *_, x in L][0] == "Birinci" and L[0][2].yazi["akis"]["tam"].count("\n") == 1 and L[1][2].tasti()
    p.s.aktif = 0
    p.akis_kutuya()
    assert len(zincir()) == 3 and p.s.akis_no[id(p.s.katman())] == 3
    p.akis_git(-1)
    assert p.s.akis_no[id(p.s.katman())] == 2
    cek(p, "45_akis_kutu")
    # listeden üretimde her satırın akışı ayrı
    b = liste.uret({**p._belge(), "sayfalar": [[k.kopya() for k in p.s.katmanlar]]}, [{}, {}])
    assert len(S.akis.zincirler(b["sayfalar"])[0]) == 2 and not S.akis.zincirler(b["sayfalar"])[1]
    kapat(p)


def test_cmyk(d):
    """Matbaa PDF'i: bütün renkler CMYK, siyah yazı tek mürekkep, görüntü aynı, kesim kutuları yerinde."""
    im = K.bos(200, 200)
    im.fill(QColor("#cc7722"))
    foto, yarim = K.Katman("foto", 50, 400, im), K.Katman("yarım", 300, 400, im.copy())
    yarim.im.fill(QColor(0, 90, 200, 128))
    gecisli = kare("#cc0000", 50, 50, 200)
    gecisli.vektor["gecis"] = {"renk": "#ffff00", "aci": 90, "daire": False}
    bilgi = {**KUCUK, "tasma": 5.0}
    belge = {"bilgi": bilgi, "ana": [kare("#008800", 400, 50, 150)], "sayfalar": [[gecisli, foto, yarim, S.Metin("yazı", 60, 300, yazi={**YAZI, "metin": "Siyah yazı", "renk": "#000000"})], []]}
    S.pdf_yaz(d / "rgb.pdf", belge)
    S.pdf_yaz(d / "cmyk.pdf", belge, cmyk=True)
    b = (d / "cmyk.pdf").read_bytes()
    assert b"DeviceRGB" not in b and b.count(b"/TrimBox [0.0000") == 2
    icerik = b"".join(zlib.decompress(x) for x in re.findall(rb"/Length \d+ 0 R\s*/Filter /FlateDecode\s*>>\s*stream\r?\n(.*?)\r?\nendstream", b, re.S))
    assert b"0 0 0 1 scn" in icerik and not re.search(rb"(?<![\d.] )\b[\d.]+ [\d.]+ [\d.]+ (scn|SCN)", icerik)

    def ciz(ad):
        with pdfium.PdfDocument(d / ad) as p:
            assert len(p) == 2
            return p[0].get_size(), np.asarray(p[0].render().to_pil().convert("RGB")).astype(int)
    (_, x), (_, y) = ciz("rgb.pdf"), ciz("cmyk.pdf")
    assert x.shape == y.shape and np.abs(x - y).mean() < 12 and (y[5, 5] == 255).all(), np.abs(x - y).mean()
    S.pdf_yaz(d / "kesim.pdf", belge, True, True, None, True)
    (w, _), z = ciz("kesim.pdf")
    kenar = (S.ISARET + 5) / 25.4 * 72
    assert abs(w - 600 - 2 * kenar) < 2 and abs(float(re.search(rb"/TrimBox \[([\d.]+)", (d / "kesim.pdf").read_bytes())[1]) - kenar) < 1
    assert z[round(kenar), 3:14].min() < 200 and (z[:20, :20][:12] == 255).all() and np.abs(z[100 + round(kenar), 100 + round(kenar)] - y[100, 100]).max() < 12
    # profil: Windows'la gelen ya da seçilen; RGB profil alınmaz
    (d / "rgb.icc").write_bytes(S.matbaa.SRGB.tobytes())
    for kotu in ("rgb.icc", "rgb.pdf"):
        try:
            S.matbaa.profil_ac(d / kotu)
            raise AssertionError(kotu)
        except ValueError:
            pass
    if p := S.matbaa.profil_bul(d):
        parlak = Image.new("RGB", (40, 40), "white")
        parlak.paste((0, 255, 0), (0, 0, 20, 40))
        yeni, oran = S.matbaa.prova(parlak, p)  # ekran yeşili kâğıda sığmaz, kâğıdın beyazı kalır
        r = yeni.getpixel((5, 5))
        assert oran == 0.5 and max(r) - min(r) < 220 and min(yeni.getpixel((30, 5))) > 245, (oran, r)
        S.pdf_yaz(d / "profil.pdf", belge, cmyk=True, profil=p)
        assert b"/OutputIntents" in (d / "profil.pdf").read_bytes() and np.abs(ciz("profil.pdf")[1] - x).mean() < 40


def test_prova(cek):
    """Önizlemede Baskı rengi: profil varken resmi çevirir, yokken kapalıdır; kapatınca asıl renk döner."""
    p = pencere(KUCUK)
    p.katman_ekle(kare("#00ff00"))
    acilan, eski, bul = [], S.Onizleme.exec_, S.matbaa.profil_bul
    S.Onizleme.exec_ = lambda o: (o.setAttribute(Qt.WA_DontShowOnScreen), o.setWindowState(Qt.WindowNoState), o.resize(1300, 800), o.show(), acilan.append(o))
    prova = S.matbaa.prova
    try:
        S.matbaa.profil_bul = lambda _: None
        p.onizle()
        assert not acilan[-1].baski_d.isEnabled()
        S.matbaa.profil_bul = lambda _: S.matbaa.SRGB  # bulutta CMYK profili yok; çeviri test_cmyk'ta denenir
        S.matbaa.prova = lambda im, _: (Image.merge("RGB", im.split()[::-1]).rotate(180), 0.25)
        p.onizle()
        o = acilan[-1]
        asil = o.im.pixelColor(150, 150).name()
        o.baski_d.click()
        assert "%25" in o.bilgi.text() and o.im.size() == S.QSize(600, 800) and o.im.pixelColor(449, 649).name() == asil == "#00ff00"
        cek(o, "sayfa-prova")
        o.baski_d.click()
        assert o.im.pixelColor(150, 150).name() == asil and "baskıda" not in o.bilgi.text()
    finally:
        S.Onizleme.exec_, S.matbaa.profil_bul, S.matbaa.prova = eski, bul, prova
        for o in acilan:
            o.close()
    kapat(p)


def test_izgara_kitap(d, cek):
    """Taban çizgisi ızgarası ve kitap düzeni: satırlar çizgilerde, sayfalar karşılıklı, kaydet aç aynı."""
    p = pencere(dict(KUCUK, izgara=20.0, sutun=2))
    s, g = p.s, S.izgara(p.bilgi)

    def tabanlar(k):
        T = k.matris()
        return [T.map(QPointF(0, r.y() + r.ascent())).y() for r in k.duzen()[0]]

    def oturdu(k):
        t = tabanlar(k)
        return len(t) > 1 and all(abs((y - g[1]) / g[0] - round((y - g[1]) / g[0])) < 0.02 for y in t)
    for boy, x, y in ((12, 100, 113), (17, 350, 151.5)):
        p.yazi_ekle(dict(YAZI, metin="bir iki üç dört beş altı yedi sekiz dokuz on " * 6, boy=boy), QPointF(x, y))
        k = s.katman()
        k.yazi["yuk"] = 300
        k.degisti()
        assert not oturdu(k)
        p.izgaraya_oturt()
        assert oturdu(k) and p.kutu_izgara.isChecked()
        k.y += 7.3  # taşınınca satırlar yeniden oturur
        assert oturdu(k)
        k.olcek = 1.3
        assert oturdu(k)
        assert akis.sigan(k, k.yazi["metin"]) == sum(r.textLength() for r in k.duzen()[0])
        p._kutu_yaz(yuk=0)
        assert not k.tasti() and oturdu(k)
        p._bekleyeni_yaz()
    cek(p, "sayfa-izgara")
    p.belge_ayarla({**p.bilgi, "izgara": 30.0})
    g = S.izgara(p.bilgi)
    assert all(oturdu(k) for k in s.katmanlar)
    p.git(-1)
    g = S.izgara(p.bilgi)
    assert p.bilgi["izgara"] == 20 and all(oturdu(k) for k in s.katmanlar)
    p.belge_ayarla({**p.bilgi, "izgara": 0.0})
    assert not any(k.yazi.get("izgara") for k in s.katmanlar)
    p.git(-1)

    # kitap: ilk sayfa tek, sonrakiler çift; ana sayfa solda aynalı
    for _ in range(3):
        p.sayfa_ekle()
    p.sayfaya_git(-1)
    p.katman_ekle(kare(x=520, y=60, boy=40))
    p.belge_ayarla({**p.bilgi, "kitap": 1, "cilt": 10.0})
    pay = S.px(p.bilgi, 10)
    assert abs(S.sutunlar(p.bilgi, 0)[0][0] - S.sutunlar(p.bilgi, 1)[0][0] - pay) < 1e-6
    beklenen = {0: None, 1: (1, 2), 2: (-1, 1), 3: None}
    for i, komsu in beklenen.items():
        p.sayfaya_git(i)
        assert s.komsu == komsu, (i, s.komsu)
        assert s.altlik[0].x == (60 if i in (1, 3) else 540), (i, s.altlik[0].x)
    p.sayfaya_git(1)
    p.katman_ekle(kare("#0000cc", x=300, y=400))
    orta = s.gorunus().map(QPointF(s.w, s.h / 2))
    assert abs(orta.x() - s.width() / 2) < 1
    p.sayfaya_git(2)
    renk = s.grab().toImage()
    q = s.gorunus().map(QPointF(350 - s.w, 450)) * s.devicePixelRatioF()
    assert renk.pixelColor(int(q.x()), int(q.y())).blue() > renk.pixelColor(int(q.x()), int(q.y())).red() + 60  # karşı sayfa soluk görünür
    cek(p, "sayfa-kitap")
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, ekran(p, 300 - s.w, 200))
    assert p.yer == 1
    p._bitir()
    p._yenile()
    S.belge_yaz(d / "kitap.tsf", p._belge())
    b = S.belge_oku(d / "kitap.tsf")
    assert b["bilgi"] == p.bilgi and [k.yazi["izgara"] for k in b["sayfalar"][0]] == [S.izgara(p.bilgi)] * 2
    e = S.BelgePenceresi(None, "Belge ayarları", p.bilgi)
    assert {a: v for a, v in e.deger().items() if a in p.bilgi} == p.bilgi
    e.deleteLater()
    kapat(p)


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        if cikti:
            QTest.qWait(400)
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("sayfalar", test_sayfalar), ("fare", lambda: test_fare(cek)), ("ana sayfa", lambda: test_ana_sayfa(cek)),
                      ("metin", lambda: test_metin(cek)), ("kilavuz", lambda: test_kilavuz(cek)), ("liste", lambda: test_liste(Path(d), cek)), ("barkod", lambda: test_barkod(Path(d), cek)), ("belge", lambda: test_belge(Path(d))),
                      ("aktar", lambda: test_aktar(Path(d), cek)), ("pencere", test_pencere), ("bolum", lambda: test_bolum(cek)),
                      ("analar", lambda: test_analar(Path(d), cek)), ("cmyk", lambda: test_cmyk(Path(d))), ("akis", lambda: test_akis(Path(d), cek)), ("prova", lambda: test_prova(cek)), ("izgara ve kitap", lambda: test_izgara_kitap(Path(d), cek)),
                      ("gorunus", lambda: test_gorunus(cek))):
            f()
            print("tamam", ad)
