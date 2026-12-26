# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""PDF bölümünün kontrolleri. Çalıştır: python testler/test_pdf.py [ekran görüntüsü klasörü]"""
import faulthandler
import io
import os
import re
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QEvent, QPointF, QRectF, Qt
from PyQt5.QtGui import QImage, QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import belge_pdf as B
import pdf as P
import pdfparola as Z
import pypdfium2 as pdfium
import uygulama
from egitim import ornek_foto

YAZI = {"font": "Lora", "punto": 14.0, "kalin": False, "italik": False, "renk": "#222222", "hiza": "sol", "genis": 0.0}


def yazi(metin, x, y, **d):
    return P.yazi_olc(P.ek("yazi", x, y, metin=metin, **{**YAZI, **d}))


def dizi(im):
    im = im.convertToFormat(QImage.Format_RGB888)
    return np.frombuffer(im.constBits().asarray(im.sizeInBytes()), np.uint8).reshape(im.height(), -1)[:, :im.width() * 3].reshape(
        im.height(), im.width(), 3).astype(int)


def desen(w=1200, h=800):
    """Fotoğraf yerine geçen, sıkışması zor görüntü."""
    a = np.random.default_rng(1).integers(0, 255, (h // 10, w // 10, 3), np.uint8)
    im = QImage(a.data, w // 10, h // 10, a.strides[0], QImage.Format_RGB888).copy()
    return im.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def ornek():
    """Üç sayfalık PDF: başlık, paragraf, görsel."""
    s = P.Sayfa(None, 0, 595, 842)
    metin = "Şirketin yıllık raporu bu sayfada özetlenir. İletişim için\ngizli numara 0555 123 45 67 aranabilir; çağrı ücretsizdir."
    return P.yaz([s._replace(ekler=(yazi("Yıllık Rapor", 60, 60, punto=30, kalin=True, font="Poppins"), yazi(metin, 60, 120),
                                    P.ek("resim", 60, 200, 300, 200, im=desen()))),
                  s._replace(ekler=(yazi("İkinci sayfa", 60, 60),)), s._replace(ekler=(yazi("Üçüncü sayfa", 60, 60),))])


def metinler(bayt):
    k = P.Kaynak(bayt)
    return [" ".join(k.harfler(i)[0].split()) for i in range(len(k.boyutlar))]


def akislar(bayt):
    """Dosyadaki bütün açılmış veri; bir şeyin gerçekten silindiğini görmek için."""
    L = [bayt]
    for m in re.finditer(rb"stream\r?\n", bayt):
        try:
            L.append(zlib.decompressobj().decompress(bayt[m.end():]))
        except zlib.error:
            pass
    return L


def test_yaz_oku():
    """Ekranda görünen ile kaydedilen aynıdır; sayfa kendi içinde dönük ya da kırpılmış olsa da."""
    bayt = ornek()
    k = P.Kaynak(bayt)
    assert k.boyutlar == [(595, 842)] * 3 and "Şirketin yıllık raporu" in metinler(bayt)[0], metinler(bayt)
    ekler = (yazi("Üst yazı", 70, 300, font="Poppins"), P.kutulardan("vurgu", [QRectF(60, 60, 200, 40)], "#ffe14d"),
             B.cizgiden("ok", QPointF(300, 400), QPointF(420, 480), renk="#0055ff", kalinlik=3),
             P.vuruslardan([[QPointF(40, 40), QPointF(90, 60), QPointF(120, 30)]], renk="#008800", kalinlik=2),
             P.ek("elips", 200, 480, 90, 60, renk="#aa0000", kalinlik=2, dolgu="#ffeeee"))
    for aci in (0, 90, 180, 270):
        d = pdfium.PdfDocument(bayt)
        s = d[0]
        s.set_rotation(aci)
        s.set_cropbox(20, 30, 560, 820)
        s.close()
        t = io.BytesIO()
        d.save(t)
        d.close()
        s = P.Kaynak(t.getvalue()).sayfalar()[0]
        assert (s.en, s.boy) == ((790, 540) if aci % 180 else (540, 790))
        for ek_aci in (0, 90):
            s2 = s._replace(ekler=ekler, aci=ek_aci)
            y = P.Kaynak(P.yaz([s2])).sayfalar()[0]
            a, b = dizi(P.sayfa_resmi(s2, 2)), dizi(P.sayfa_resmi(y, 2))
            assert a.shape == b.shape, (aci, ek_aci, a.shape, b.shape)
            if not ek_aci:  # dönüşte yarım piksel kayabilir
                assert np.abs(a - b).mean() < 0.4, (aci, np.abs(a - b).mean())
            else:
                assert np.abs(a[::1] - b).mean() < 4, (aci, np.abs(a - b).mean())


def test_sayfa_isleri():
    """Sıralama, çoğaltma, silme ve birleştirme; silinen sayfa dosyada kalmaz."""
    a, b = P.Kaynak(ornek()).sayfalar(), P.Kaynak(P.yaz([P.Sayfa(None, 0, 300, 300, ekler=(yazi("Öbür belge", 20, 20),))])).sayfalar()
    bayt = P.yaz([a[2], b[0], a[1], a[1]])
    assert metinler(bayt) == ["Üçüncü sayfa", "Öbür belge", "İkinci sayfa", "İkinci sayfa"], metinler(bayt)
    assert P.Kaynak(bayt).boyutlar[1] == (300, 300)
    assert len(bayt) < len(ornek()) / 3, "silinen sayfanın görseli dosyada kalmamalı"
    try:
        P.yaz([])
        raise AssertionError("boş belge yazılmamalı")
    except ValueError:
        pass


def test_icerik():
    """PDF'in kendi yazısı bulunur, kaldırılır, yerine aynısı konur."""
    k = P.Kaynak(ornek())
    s, L = k.sayfalar()[0], k.yazilar(0)
    assert [q["metin"] for q in L][:2] == ["Yıllık Rapor", "Şirketin yıllık raporu bu sayfada özetlenir. İletişim için"], [q["metin"] for q in L]
    assert (L[0]["kalin"], round(L[0]["boy"]), L[1]["kalin"], round(L[1]["boy"])) == (True, 30, False, 14)
    e = P.satirdan_ek(L[0])
    assert e["font"] == "Poppins" and P.satirdan_ek(L[1])["font"] == "Lora"
    ayni = P.sayfa_resmi(P.Kaynak(P.yaz([s._replace(silinen=frozenset(L[0]["yollar"]), ekler=(e,))])).sayfalar()[0], 2)
    assert np.abs(dizi(ayni) - dizi(P.sayfa_resmi(s, 2))).mean() < 0.3
    bayt = P.yaz([s._replace(silinen=frozenset(L[2]["yollar"]))])
    assert "gizli numara" not in metinler(bayt)[0] and "Şirketin" in metinler(bayt)[0] and "Yıllık Rapor" in metinler(bayt)[0]
    # kaldırınca sayfanın gerisi aynı kalır
    g = dizi(P.sayfa_resmi(P.Kaynak(bayt).sayfalar()[0], 1))
    assert np.abs(g[195:410] - dizi(P.sayfa_resmi(s, 1))[195:410]).mean() < 1
    (yol, kutu), = k.gorseller(0)
    assert kutu.toRect().getRect() == (60, 200, 300, 200) and (k.gorsel(0, yol).width(), k.gorsel(0, yol).height()) == (1200, 800)
    bayt = P.yaz([s._replace(silinen=frozenset((yol,)))])
    assert not P.Kaynak(bayt).gorseller(0) and len(bayt) < 100000


def test_karart():
    """Karartılan yazı dosyanın hiçbir yerinde kalmaz; öbür sayfalar yazı olarak kalır."""
    k = P.Kaynak(ornek())
    s, q = k.sayfalar(), k.yazilar(0)[2]["kutu"]
    e = P.ek("karart", q.x() - 2, q.y() - 2, q.width() + 4, q.height() + 4)
    bayt = P.yaz([s[0]._replace(ekler=(e,)), s[1]])
    assert metinler(bayt) == ["", "İkinci sayfa"], metinler(bayt)
    assert len(P.Kaynak(bayt).yazilar(0)) == 0
    # sayfanın yazı akışı (harf çizen TJ/Tj) yalnız ikinci sayfanınki kadar olmalı
    tek = sum(a.count(b" Tj") + a.count(b"] TJ") for a in akislar(P.yaz([s[1]])))
    assert sum(a.count(b" Tj") + a.count(b"] TJ") for a in akislar(bayt)) == tek
    a = dizi(P.sayfa_resmi(P.Kaynak(bayt).sayfalar()[0], 1))
    assert a[int(q.center().y()), int(q.center().x())].max() < 20 and a[5, 5].min() > 240


def test_karart_eklenen():
    """Karartmanın değdiği eklenmiş yazı aramada ve kopyalanan metinde çıkmaz."""
    s = P.Sayfa(None, 0, 595, 842, ekler=(yazi("GIZLI 123", 100, 100), yazi("GIZLI değil", 100, 300)))
    assert len(P.ara([s], "gızlı")) == 2
    k = s._replace(ekler=(*s.ekler, P.ek("karart", 130, 90, 300, 60)))
    assert len(P.ara([k], "gızlı")) == 1 and B.PdfPenceresi.sayfa_metni(k) == "GIZLI değil"
    assert P.kutulardan("vurgu", [QRectF(10, 10, 50, 0)], "#ffe14d")["boy"] > 0
    try:
        P.resimden_sayfa(QImage())
        raise AssertionError("boş resim")
    except ValueError:
        pass


def test_karart_form():
    """Karartılan form alanının değeri dosyanın form listesinde de kalmaz."""
    n = [b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[4 0 R]/DA(/Helv 12 Tf 0 g)>>>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
         b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 300]/Annots[4 0 R]>>",
         b"<</Type/Annot/Subtype/Widget/FT/Tx/T(ad)/V(GIZLIDEGER)/Rect[20 200 200 220]/P 3 0 R>>"]
    b, yer = b"%PDF-1.7\n", []
    for i, x in enumerate(n, 1):
        yer.append(len(b))
        b += b"%d 0 obj" % i + x + b"endobj\n"
    b += b"xref\n0 5\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % y for y in yer) + b"trailer<</Size 5/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(b)
    s = P.Kaynak(b).sayfalar()[0]
    assert any(b"GIZLIDEGER" in a for a in akislar(P.yaz([s]))), "karartma yokken form korunur"
    assert not any(b"GIZLIDEGER" in a for a in akislar(P.yaz([s._replace(ekler=(P.ek("karart", 10, 70, 200, 40),))])))


def test_kucult():
    k = P.Kaynak(ornek())
    b = P.yaz(k.sayfalar(), 96)
    assert len(b) < len(k.bayt) * 0.6 and metinler(b) == metinler(k.bayt), (len(b), len(k.bayt))
    y = P.Kaynak(b)
    assert y.gorsel(0, y.gorseller(0)[0][0]).width() <= 402 and np.abs(
        dizi(P.sayfa_resmi(y.sayfalar()[0], 1)) - dizi(P.sayfa_resmi(k.sayfalar()[0], 1))).mean() < 6


def test_ara_sec():
    k = P.Kaynak(ornek())
    s = k.sayfalar()
    assert [i for i, _ in P.ara(s, "SAYFA")] == [0, 1, 2] and [i for i, _ in P.ara(s, "ikinci")] == [1] and not P.ara(s, "yok böyle")
    assert len(P.ara(s, "iletişim için gizli")[0][1]) == 2, "satır sonundan devam eden yazı"
    q = k.yazilar(0)[0]["kutu"]
    metin, kutular = P.metin_sec(k, 0, q.topLeft() + QPointF(0, 5), q.bottomRight() - QPointF(0, 5))
    assert metin == "Yıllık Rapor" and len(kutular) == 1
    bos = P.Kaynak(P.yaz([P.Sayfa(None, 0, 300, 300)]))
    assert P.metin_sec(bos, 0, QPointF(0, 0), QPointF(9, 9)) == ("", []) and not bos.yazilar(0)


def test_bozuk():
    for b in (b"", b"merhaba", ornek()[:2000]):
        try:
            P.Kaynak(b)
            raise AssertionError("bozuk dosya açıldı")
        except ValueError as h:
            assert "PDF" in str(h)
    assert B.aralik_oku("1-3, 5", 5) == [0, 1, 2, 4] and B.aralik_oku("3-1", 3) == [2, 1, 0]
    for m in ("", "0", "9", "a", "1-9"):
        try:
            B.aralik_oku(m, 5)
            raise AssertionError(m)
        except ValueError:
            pass


def form_pdf():
    """Yazı, onay kutusu, açılır liste, tek seçim ve çok satırlı yazı alanı olan iki sayfa."""
    kutu = b"<</Type/XObject/Subtype/Form/BBox[0 0 20 20]/Length %d>>stream\n%s\nendstream"
    dolu, bos = (kutu % (len(x), x) for x in (b"0 g 4 4 12 12 re f", b"0 G 1 1 18 18 re S"))
    not_ = b"<</Type/Annot/Subtype/Widget/P 3 0 R/F 4"
    n = [b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[4 0 R 5 0 R 6 0 R 7 0 R 12 0 R]/DA(/Helv 12 Tf 0 g)/DR<</Font<</Helv 10 0 R>>>>>>>>",
         b"<</Type/Pages/Kids[3 0 R 11 0 R]/Count 2>>",
         b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 300]/Annots[4 0 R 5 0 R 6 0 R 8 0 R 9 0 R 12 0 R]>>",
         not_ + b"/FT/Tx/T(ad)/V(Eski)/DA(/Helv 12 Tf 0 g)/Rect[20 200 200 220]>>",
         not_ + b"/FT/Btn/T(onay)/Rect[20 160 40 180]/AS/Off/V/Off/AP<</N<</Evet 13 0 R/Off 14 0 R>>>>>>",
         not_ + b"/FT/Ch/Ff 131072/T(sehir)/Opt[(Ankara)(Izmir)(Bursa)]/V(Ankara)/DA(/Helv 12 Tf 0 g)/Rect[20 120 200 140]>>",
         b"<</FT/Btn/Ff 49152/T(cins)/Kids[8 0 R 9 0 R]/V/Off>>",
         not_ + b"/Parent 7 0 R/Rect[20 80 40 100]/AS/Off/AP<</N<</a 13 0 R/Off 14 0 R>>>>>>",
         not_ + b"/Parent 7 0 R/Rect[60 80 80 100]/AS/Off/AP<</N<</b 13 0 R/Off 14 0 R>>>>>>",
         b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 300]>>",
         not_ + b"/FT/Tx/Ff 4096/T(not)/DA(/Helv 12 Tf 0 g)/Rect[20 20 200 70]>>", dolu, bos]
    b, yer = b"%PDF-1.7\n", []
    for i, x in enumerate(n, 1):
        yer.append(len(b))
        b += b"%d 0 obj" % i + x + b"endobj\n"
    return b + b"xref\n0 %d\n0000000000 65535 f \n" % (len(n) + 1) + b"".join(b"%010d 00000 n \n" % y for y in yer) \
        + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(n) + 1, len(b))


def test_form():
    """Doldurulan alan ekranda, kaydedilen dosyada ve başka belgeye eklenince aynı görünür; ı, ğ, ş kaybolmaz."""
    k = P.Kaynak(form_pdf())
    ilk = L = k.sayfalar()
    assert [(a["ad"], a["tur"], a["deger"]) for a in k.alanlar(0)] == [("ad", "yazi", "Eski"), ("onay", "onay", "Off"), ("sehir", "acilir", "Ankara"),
                                                                      ("cins", "tek", "Off"), ("cins", "tek", "Off"), ("not", "yazi", "")]
    assert k.alanlar(0)[5]["cok"] and k.alanlar(0)[2]["secenekler"] == ["Ankara", "Izmir", "Bursa"] and not k.alanlar(1)
    deger = {"ad": "Şule Işık", "onay": "Evet", "sehir": "Bursa", "cins": "b", "not": "bir\nığş"}
    for ad, v in deger.items():
        L = P.alan_yaz(L, k, ad, v)
    y = P.Kaynak(P.yaz(L))
    assert {a["ad"]: a["deger"] for a in y.alanlar(0)} == deger
    a = dizi(P.sayfa_resmi(L[0], 2))
    assert np.abs(a - dizi(P.sayfa_resmi(y.sayfalar()[0], 2))).mean() < 0.1
    assert np.abs(a - dizi(P.sayfa_resmi(ilk[0], 2))).mean() > 0.3, "dolu ile boş aynı görünmemeli"
    # ı ayrı harf olarak çizilir: onsuz yazının genişliği değişmeseydi kaybolmuş olurdu
    en = [np.nonzero((dizi(P.sayfa_resmi(P.alan_yaz(ilk, k, "ad", m)[0], 2))[160:200, 40:400] < 128).any(axis=(0, 2)))[0].max() for m in ("ışışı", "şş")]
    assert en[0] > en[1] + 8, en
    # başka belgenin arkasına eklenince form değil ama görüntüsü kalır
    o = P.Kaynak(ornek()).sayfalar()
    b = P.Kaynak(P.yaz([*o, L[0]]))
    assert np.abs(a - dizi(P.sayfa_resmi(b.sayfalar()[3], 2))).mean() < 0.1 and not b.formlu
    # işaret geri kalkar
    y = P.Kaynak(P.yaz(P.alan_yaz(L, k, "onay", P.KAPALI)))
    assert y.alanlar(0)[1]["deger"] == "Off"


def test_sifrele():
    """Konan parola olmadan açılmaz, doğrusuyla belge aynıdır; form değerleri de şifrelenir."""
    for b in (ornek(), P.yaz(P.alan_yaz(P.Kaynak(form_pdf()).sayfalar(), None, "", "")), P.yaz(P.Kaynak(form_pdf()).sayfalar())):
        z = Z.sifrele(b, "Şifre ığ 1")
        for p in (None, "sifre"):
            try:
                P.Kaynak(z, parola=p)
                raise AssertionError("parolasız açıldı")
            except P.ParolaGerek:
                pass
        k, d = P.Kaynak(z, parola="Şifre ığ 1"), P.Kaynak(b)
        assert k.sifreli and [k.harfler(i)[0] for i in range(len(k.boyutlar))] == [d.harfler(i)[0] for i in range(len(d.boyutlar))]
        assert np.array_equal(dizi(P.sayfa_resmi(k.sayfalar()[0], 1)), dizi(P.sayfa_resmi(d.sayfalar()[0], 1)))
        assert k.alanlar(0) == d.alanlar(0) and b"(Eski)" not in z and b"Ankara" not in z
        assert not P.Kaynak(P.yaz(k.sayfalar())).sifreli
    assert Z._yazi(b"(a\\(b\\051(c)\\n\\\r\nd)x", 0) == (b"a(b)(c)\nd", 19)


def test_degistir():
    """Bul ve değiştir: PDF'in kendi yazısı da, eklenen de; satırdaki tek yer de."""
    s = P.Kaynak(ornek()).sayfalar()
    y, n = P.degistir(s[0], "RAPOR", "Özet")
    assert n == 2 and [e["metin"] for e in y.ekler] == ["Yıllık Özet", "Şirketin yıllık Özetu bu sayfada özetlenir. İletişim için"], y.ekler
    b = P.yaz([y])
    assert "Yıllık Özet" in metinler(b)[0] and "Rapor" not in metinler(b)[0] and "gizli numara" in metinler(b)[0]
    assert P.degistir(s[0], "için gizli", "x") == (s[0], 0) and P.degistir(s[0], " ", "x")[1] == 0
    t = P.Kaynak(P.yaz([P.Sayfa(None, 0, 595, 842, ekler=(yazi("elma armut elma kiraz elma", 60, 60),))])).sayfalar()[0]
    L = P.ara([t], "elma")
    assert len(L) == 3
    y, n = P.degistir(t, "elma", "muz", L[1][1][0])
    assert n == 1 and y.ekler[0]["metin"] == "elma armut muz kiraz elma"
    k = s[0]._replace(ekler=(P.ek("karart", 50, 50, 400, 60),))
    assert P.degistir(k, "Yıllık Rapor", "x")[1] == 1, "karartılan yazı ortaya çıkmamalı"


def test_taslak():
    """Ara kayıt işi düzenlenebilir hâliyle geri getirir."""
    k, f = P.Kaynak(ornek(), "a"), P.Kaynak(form_pdf(), "b")
    L = [*k.sayfalar(), *P.alan_yaz(f.sayfalar(), f, "ad", "Işık"), P.Sayfa(None, 0, 300, 200)]
    q = k.yazilar(0)[0]
    L[0] = L[0]._replace(silinen=frozenset(q["yollar"]), aci=90, ekler=(P.satirdan_ek(q), P.ek("resim", 9, 9, 90, 60, im=desen(300, 200)), P.kutulardan(
        "vurgu", [QRectF(60, 60, 200, 40)], "#ffe14d"), P.vuruslardan([[QPointF(40, 40), QPointF(90, 60)]], renk="#008800", kalinlik=2)))
    y = P.taslak_oku(P.taslak_yaz(L), lambda b, ad: P.Kaynak(b, ad))
    assert len(y) == 6 and [(s.no, s.aci, s.silinen, s.form) for s in y] == [(s.no, s.aci, s.silinen, s.form) for s in L]
    assert all(np.array_equal(dizi(P.sayfa_resmi(a, 1)), dizi(P.sayfa_resmi(b, 1))) for a, b in zip(L, y)) and y[0].kaynak is y[1].kaynak
    assert len(P.taslak_oku(P.taslak_yaz(L), lambda b, ad: None)) == 1
    for b in (b"", b"PK", P.taslak_yaz(L)[:3000]):
        try:
            P.taslak_oku(b, P.Kaynak)
            raise AssertionError("bozuk ara kayıt")
        except ValueError:
            pass


def test_imza():
    a = np.full((300, 600, 3), 215, np.uint8) - np.linspace(0, 60, 600).astype(np.uint8)[None, :, None]
    a[140:148, 150:450] = (20, 30, 90)
    im = P.imza_temizle(QImage(a.data, 600, 300, 1800, QImage.Format_RGB888))
    assert im.hasAlphaChannel() and 300 <= im.width() <= 312 and im.height() < 24, im.size()
    assert im.pixelColor(im.width() // 2, im.height() // 2).alpha() > 240 and im.pixelColor(0, 0).alpha() < 20


# ---------- pencere ----------

def pencere(yol=None):
    p = B.PdfPenceresi()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.resize(1280, 820)
    QTest.qWait(30)
    if yol:
        p.proje_yukle(str(yol))
    return p


def kapat(p):
    p.kayitli = p.sira
    p.close()
    for i in (p.s.isci, p.kucuk_isci):
        i.bosalt()
        i.kapat()


def fare(p, tur, i, x, y, tus=Qt.NoModifier):
    q = p.s.donusum(i).map(QPointF(x, y))
    basili = Qt.NoButton if tur == QEvent.MouseButtonRelease else Qt.LeftButton
    islev = {QEvent.MouseButtonPress: p.s.mousePressEvent, QEvent.MouseMove: p.s.mouseMoveEvent, QEvent.MouseButtonRelease: p.s.mouseReleaseEvent}[tur]
    islev(QMouseEvent(tur, q, Qt.NoButton if tur == QEvent.MouseMove else Qt.LeftButton, basili, tus))


def suruk(p, i, a, b, tus=Qt.NoModifier):
    fare(p, QEvent.MouseButtonPress, i, *a, tus)
    fare(p, QEvent.MouseMove, i, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, tus)
    fare(p, QEvent.MouseMove, i, *b, tus)
    fare(p, QEvent.MouseButtonRelease, i, *b, tus)


def tikla(p, i, x, y):
    fare(p, QEvent.MouseButtonPress, i, x, y)
    fare(p, QEvent.MouseButtonRelease, i, x, y)


def test_pencere(cikti=None):
    d = Path(tempfile.mkdtemp())
    yol = d / "rapor.pdf"
    yol.write_bytes(ornek())
    p = pencere()
    if cikti:
        p.grab().save(str(cikti / "pdf-bos.png"))
    assert not p.sayfalar and p.ozet() is None and not p.kaydedilmemis() and p.bos.isVisible()
    p.proje_yukle(str(yol))
    s = p.s
    assert len(p.sayfalar) == 3 and p.liste.count() == 3 and p.ozet()["durum"] == "Değişiklik yok" and not p.bos.isVisible()
    # yazı ekle: metin panelde yazılır, tek adım sayılır
    p._arac("yazi")
    tikla(p, 0, 380, 60)
    assert s.arac == "tasi" and s.secili_ek()["tur"] == "yazi" and p.y_metin.isVisible()
    n = p.sira
    for m in ("İ", "İm", "İmz", "İmza yeri"):
        p.y_metin.setPlainText(m)
    p.y_punto.setValue(22)
    assert s.secili_ek()["metin"] == "İmza yeri" and s.secili_ek()["punto"] == 22 and p.sira == n + 2, (p.sira, n)
    x = s.secili_ek()["x"]
    suruk(p, 0, (x + 20, 62), (x + 50, 82))
    assert abs(s.secili_ek()["x"] - x - 30) < 0.6 and p.sira == n + 3
    kose = s._tutamaclar()[1]["boyut"][2]
    q = s.donusum(0).inverted()[0].map(kose)
    en = s.secili_ek()["en"]
    suruk(p, 0, (q.x(), q.y()), (q.x() + en, q.y() + 5))
    assert abs(s.secili_ek()["en"] / en - 2) < 0.1 and 40 < s.secili_ek()["punto"] < 48
    p.git(-1)
    p.git(-1)
    p.git(-1)
    assert p.sayfalar[0].ekler[0]["metin"] == "İmza yeri" and p.sayfalar[0].ekler[0]["punto"] == 14
    while p.e_geri.isEnabled():
        p.git(-1)
    assert not p.sayfalar[0].ekler and not p.kaydedilmemis()
    # PDF'in kendi yazısı
    p._arac("duzenle")
    q = p.sayfalar[0].kaynak.yazilar(0)[0]["kutu"].center()
    fare(p, QEvent.MouseMove, 0, q.x(), q.y())
    assert s.uzerinde and s.uzerinde[1] == "yazi"
    tikla(p, 0, q.x(), q.y())
    assert s.secili_ek()["metin"] == "Yıllık Rapor" and p.sayfalar[0].silinen
    p.y_metin.setPlainText("Aylık Rapor")
    # görsel de öyle
    p._arac("duzenle")
    tikla(p, 0, 200, 300)
    assert s.secili_ek()["tur"] == "resim"
    s.ek_sil()
    # vurgu, şekil, karart
    p._arac("vurgu")
    q = p.sayfalar[0].kaynak.yazilar(0)[1]["kutu"]
    suruk(p, 0, (q.left() + 1, q.center().y()), (q.right() - 1, q.center().y()))
    assert p.sayfalar[0].ekler[-1]["tur"] == "vurgu" and abs(p.sayfalar[0].ekler[-1]["en"] - q.width()) < 6
    p._arac("ok")
    suruk(p, 0, (300, 500), (420, 502), Qt.ShiftModifier)
    assert p.sayfalar[0].ekler[-1]["boy"] < 0.1
    p._arac("tasi")
    tikla(p, 0, 360, 500)
    assert s.secili_ek()["tur"] == "ok" and p.kalinlik.isVisible() and not p.y_panel.isVisible()
    p.kalinlik.degisti.emit(6.0)
    assert s.secili_ek()["kalinlik"] == 6
    # metin seçme
    p._arac("metin")
    suruk(p, 1, (61, 70), (135, 70))
    assert s.metin and s.metin[1].startswith("İkinci") and p.m_panel.isVisible()
    p._metne("alti")
    assert p.sayfalar[1].ekler[-1]["tur"] == "alti"
    # sayfalar
    p._sec([1])
    p.sayfa_dondur(90)
    p.sayfa_cogalt()
    p.sayfa_tasi(1)
    assert [(x.no, x.aci) for x in p.sayfalar] == [(0, 0), (1, 90), (2, 0), (1, 90)], [(x.no, x.aci) for x in p.sayfalar]
    p.sayfa_sil()
    p._siralandi([2, 0, 1])
    assert [x.no for x in p.sayfalar] == [2, 0, 1]
    p._sec([0, 1, 2])
    p.sayfa_sil()
    assert len(p.sayfalar) == 3, "son sayfa silinmez"
    # dönük sayfada eklenen yazı düz durur
    p.s.git(2)
    p.ortaya_koy(yazi("Düz", 0, 0))
    assert s.secili[0] == 2 and s.secili_ek()["aci"] == 270
    # kaydet, yeniden aç
    eski = QFileDialog.getSaveFileName, QMessageBox.warning
    uyari = []
    QMessageBox.warning = staticmethod(lambda *a: uyari.append(a[-1]))
    try:
        QFileDialog.getSaveFileName = staticmethod(lambda *a: (str(yol), ""))
        assert not p.kaydet() and uyari and yol.read_bytes() == p.sayfalar[0].kaynak.bayt, "açılan PDF'in üstüne yazılmaz"
        QFileDialog.getSaveFileName = staticmethod(lambda *a: (str(d / "yeni"), ""))
        assert p.kaydet() and not p.kaydedilmemis() and p.ozet()["durum"] == "Kaydedildi"
    finally:
        QFileDialog.getSaveFileName, QMessageBox.warning = eski
    m = metinler((d / "yeni.pdf").read_bytes())
    assert m[0] == "Üçüncü sayfa" and "Aylık Rapor" in m[1] and "Yıllık Rapor" not in m[1] and "Düz" in m[2].replace(" ", ""), m
    r = pencere(d / "yeni.pdf")
    assert [P.donuk_boyut(x) for x in r.sayfalar] == [P.donuk_boyut(x) for x in p.sayfalar]
    fark = np.abs(dizi(P.sayfa_resmi(r.sayfalar[1], 1.5)) - dizi(P.sayfa_resmi(p.sayfalar[1], 1.5))).mean()
    assert fark < 0.5, fark
    kapat(r)
    # dışa aktarma
    p.aktar(d / "sayfa.png", 2, [0, 2], dpi=72)
    assert QImage(str(d / "sayfa-1.png")).width() == 595 and QImage(str(d / "sayfa-2.png")).width() == 842
    p.aktar(d / "bol.pdf", 1, [0, 1, 2], kac=2)
    assert [len(P.Kaynak((d / f"bol-{i}.pdf").read_bytes()).boyutlar) for i in (1, 2)] == [2, 1]
    p.aktar(d / "metin.txt", 4, [0, 1, 2])
    t = (d / "metin.txt").read_text("utf-8-sig")
    assert "Aylık Rapor" in t and "Yıllık Rapor" not in t and "gizli numara" in t, t
    # gönder
    gelen = []
    p.resim_gonderildi.connect(lambda *a: gelen.append(a))
    p.gonder("foto")
    assert gelen[0][0] == "foto" and gelen[0][1].width() > 1000
    kapat(p)


def test_ekle_ara():
    d = Path(tempfile.mkdtemp())
    (d / "a.pdf").write_bytes(ornek())
    desen(800, 400).save(str(d / "foto.png"))
    p = pencere()
    p.dosyalari_ekle([d / "foto.png", d / "a.pdf"])
    assert len(p.sayfalar) == 4 and P.donuk_boyut(p.sayfalar[0]) == (842, 595) and p.kaydedilmemis() and p.kaynak_yollar == [d / "a.pdf"]
    n = B.NumaraPenceresi(p)
    n.bicim.setCurrentIndex(1)
    n.atla.setChecked(True)
    p.adim(n.uygula(p.sayfalar))
    f = B.FiligranPenceresi(p)
    p.adim(f.uygula(p.sayfalar))
    assert [e["metin"] for e in p.sayfalar[3].ekler] == ["4 / 4", "TASLAK"] and len(p.sayfalar[0].ekler) == 2
    p.ara_ac()
    p.ara_kutu.setText("0555 123")
    p._ara()
    assert len(p.s.bulunan) == 1 and p.s.bulunan[0][0] == 1
    p._hepsine("karart")
    assert p.sayfalar[1].ekler[-1]["tur"] == "karart" and not p.s.bulunan, "karartılan yazı artık bulunmaz"
    p.ara_kutu.setText("taslak")
    p._ara()
    assert len(p.s.bulunan) == 4, "eklenen yazı da aranır"
    m = metinler(P.yaz(p.sayfalar))
    assert m[1] == "" and "İkinci sayfa" in m[2] and "4 / 4" in m[3], m
    # pano
    QApplication.clipboard().setText("Panodan gelen")
    p.pano = None
    p.yapistir()
    assert p.s.secili_ek()["metin"] == "Panodan gelen"
    p.kopyala()
    k = len(p.sayfalar[p.s.yer].ekler)
    p.yapistir()
    assert len(p.sayfalar[p.s.yer].ekler) == k + 1
    # imza penceresi
    w = B.ImzaPenceresi(p)
    assert w.ek() is None
    w.tuval.vuruslar = [[QPointF(40, 100), QPointF(200, 60), QPointF(400, 140)]]
    assert w.ek()["en"] <= 142.1
    a = B.AktarPenceresi(p, 4, [1])
    a.hangi.setCurrentIndex(1)
    a.accept()
    assert a.sayfalar == [1]
    kapat(p)


def test_parola():
    """Parolalı dosya sorulur, yanlışta yeniden sorulur, vazgeçilirse açılmaz."""
    ilk = P.Kaynak
    denenen = []

    class Parolali(ilk):
        def __init__(self, bayt, ad="belge", parola=None):
            denenen.append(parola)
            if parola != "doğru":
                raise P.ParolaGerek("Parola yanlış." if parola else "Bu PDF parolalı.")
            super().__init__(bayt, ad)
    d = Path(tempfile.mkdtemp())
    (d / "a.pdf").write_bytes(ornek())
    P.Kaynak, eski = Parolali, QInputDialog.getText
    try:
        cevap = iter([("olmaz", True), ("doğru", True)])
        QInputDialog.getText = staticmethod(lambda *a: next(cevap))
        p = pencere(d / "a.pdf")
        assert denenen == [None, "olmaz", "doğru"] and len(p.sayfalar) == 3
        kapat(p)
        QInputDialog.getText = staticmethod(lambda *a: ("", False))
        p = pencere(d / "a.pdf")
        assert not p.sayfalar
        kapat(p)
    finally:
        P.Kaynak, QInputDialog.getText = ilk, eski


def test_form_penceresi(cikti=None):
    """Alana tıklayıp doldurma, Tab, Esc; parolayla kaydetme; imzayı saklama; değiştirme; ara kayıt."""
    d = Path(tempfile.mkdtemp())
    (d / "form.pdf").write_bytes(form_pdf())
    p = pencere(d / "form.pdf")
    p._arac("tasi")
    tikla(p, 0, 100, 90)
    k = p.s.alan_kutu
    assert k and k.text() == "Eski"
    k.setText("Işık Şen")
    QTest.keyClick(k, Qt.Key_Tab)
    assert dict(p.sayfalar[0].form) == {"ad": "Işık Şen"} and p.s.alan_yeri[1]["ad"] == "not"
    p.s.alan_kutu.setPlainText("vazgeçilen")
    QTest.keyClick(p.s.alan_kutu, Qt.Key_Escape)
    assert not p.s.alan_kutu and len(p.sayfalar[0].form) == 1
    tikla(p, 0, 30, 130)
    tikla(p, 0, 70, 210)
    assert dict(p.sayfalar[0].form) == {"ad": "Işık Şen", "onay": "Evet", "cins": "b"} and p.sayfalar[1].form == p.sayfalar[0].form
    tikla(p, 0, 30, 130)
    assert dict(p.sayfalar[0].form)["onay"] == "Off"
    p.git(-1)
    if cikti:
        tikla(p, 0, 100, 250)
        p.s.alan_kutu.setPlainText("Çok satırlı\nnot")
        bekle(lambda: p.s._anahtar(p.sayfalar[0]) in p.s.resimler)
        p.grab().save(str(Path(cikti) / "pdf-form.png"))
        p.s.alan_bitir(False)
    # parola: kaydedilen kopya onunla açılır, yeniden açılınca korunur
    n = B.ParolaPenceresi(p, None)
    n.kutular[0].setText("gizli")
    uyari, eski = [], QMessageBox.warning
    QMessageBox.warning = staticmethod(lambda *a: uyari.append(a[-1]))
    n.accept()
    assert uyari and not n.result()
    n.kutular[1].setText("gizli")
    n.accept()
    assert n.result() and n.parola() == "gizli"
    p.parola, p.proje = "gizli", str(d / "cikti.pdf")
    p.s.alana_gir(0, p.sayfalar[0].kaynak.alanlar(0)[5])
    p.s.alan_kutu.setPlainText("kaydederken açık")
    assert p.kaydet()
    y = P.Kaynak((d / "cikti.pdf").read_bytes(), parola="gizli")
    assert y.sifreli and y.alanlar(0)[5]["deger"] == "kaydederken açık" and y.alanlar(0)[0]["deger"] == "Işık Şen"
    kapat(p)
    sor = QInputDialog.getText
    QInputDialog.getText = staticmethod(lambda *a: ("gizli", True))
    p = pencere(d / "cikti.pdf")
    assert p.parola == "gizli" and not p.kaydedilmemis()
    kapat(p)
    # değiştirme
    (d / "a.pdf").write_bytes(ornek())
    p = pencere(d / "a.pdf")
    p.ara_ac()
    p.ara_kutu.setText("sayfa")
    p.yeni_kutu.setText("bölüm")
    p._ara()
    assert len(p.s.bulunan) == 3
    p.degistir()
    assert len(p.s.bulunan) == 2 and "bölümda" in p.sayfalar[0].ekler[0]["metin"]
    if cikti:
        p.grab().save(str(Path(cikti) / "pdf-degistir.png"))
    p.hepsini_degistir()
    assert not p.s.bulunan and p.sayfalar[2].ekler[0]["metin"] == "Üçüncü bölüm"
    p.git(-1)
    assert len(p.s.bulunan) == 2
    # imza saklama
    w = B.ImzaPenceresi(p, d / "imzalar")
    assert not w.kayitlilar.count()
    w.tuval.vuruslar = [[QPointF(40, 100), QPointF(200, 60), QPointF(400, 140)]]
    w.sakla.setChecked(True)
    w.accept()
    w = B.ImzaPenceresi(p, d / "imzalar")
    w.im = desen(300, 100)
    w.sakla.setChecked(True)
    w.accept()
    (d / "imzalar" / "imza-09.json").write_text("{}")
    w = B.ImzaPenceresi(p, d / "imzalar")
    assert w.kayitlilar.count() == 2
    if cikti:
        w.grab().save(str(Path(cikti) / "pdf-imza.png"))
    w._hazir_sec(w.kayitlilar.item(0))
    e = w.ek()
    assert w.result() and e["tur"] == "kalem" and e["en"] <= 142.1
    p.ortaya_koy(e)
    kapat(p)
    # çökme: parolalı kaynağın parolası yeniden sorulur
    B.PdfPenceresi.kurtarma = d / "ara.zip"
    try:
        p = pencere(d / "cikti.pdf")
        p.sayfa_dondur(90)
        p.kurtarma_yaz()
        bekle(lambda: (d / "ara.zip").exists())
        bayt = (d / "ara.zip").read_bytes()
        assert b"gizli" not in bayt
        p.belge_birak()
        bekle(lambda: not (d / "ara.zip").exists())
        (d / "ara.zip").write_bytes(bayt)
        p.kurtar()
        assert p.sayfalar[0].aci == 90 and p.kaydedilmemis() and p.parola == "gizli"
        p.kurtar_isci.kapat()
        kapat(p)
    finally:
        B.PdfPenceresi.kurtarma = None
        QMessageBox.warning, QInputDialog.getText = eski, sor


def bekle(kosul, sure=30):
    son = time.time() + sure
    while not kosul():
        assert time.time() < son, "zaman aşımı"
        QTest.qWait(20)


def test_ana_pencere():
    """Bitig ana menüden ve dosyayla açılır, öbür modüllerle sayfa alıp verir, eğitimi çalışır, Tayf'la birlikte kapanır."""
    d = Path(tempfile.mkdtemp())
    (d / "rapor.pdf").write_bytes(ornek())
    ilk = (d / "rapor.pdf").read_bytes()
    w = uygulama.Pencere()
    w.menu_goster()
    w.menu.kartlar[5].click()
    p = w.pdf
    assert w.ekrandaki() is p and not p.sayfalar and p.bos.isVisible() and not p.gonder_d.isEnabled()
    # eğitim boş pencerede örnek belgeyle açılır, adımları gerçekten yapılabilir
    w.egitim_ac(5)
    e = p.acik_egitim
    assert len(p.sayfalar) == 2 and not p.kaydedilmemis()
    for n in range(len(e.adimlar)):
        e.git(n)
        assert all(h is not None for h in e.adimlar[n][2]())
        if n == 1:
            q = p.sayfalar[0].kaynak.yazilar(0)[1]["kutu"].center()
            tikla(p, 0, q.x(), q.y())
        elif n == 2:
            k = p.sayfalar[0].kaynak.yazilar(0)[2]["kutu"]
            suruk(p, 0, (k.left() + 1, k.center().y()), (k.right() - 1, k.center().y()))
        elif n == 3:
            p.ortaya_koy(P.vuruslardan([[QPointF(0, 0), QPointF(40, 30), QPointF(80, 0)]], renk="#1a237e", kalinlik=2))
        e._yokla()
        assert e.tamam, n
    e.kapat()
    p.kayitli = p.sira
    # dosyayla açılış, menüdeki kart
    w.menu_goster()
    w.dosya_ac(d / "rapor.pdf")
    assert w.ekrandaki() is p and len(p.sayfalar) == 3
    w.menu_goster()
    assert w.menu.kartlar[5].is_["ad"] == "rapor.pdf"
    w.bolume_git(5)
    # gönderme: Ülgen'e tuval, katman; oradan geri yeni sayfa; Ulukayın'a; Ayzıt'a yeni dosya
    p.gonder_menu.aboutToShow.emit()
    assert p.e_gonderler["tuval"].isEnabled() and not p.e_gonderler["katman"].isEnabled()
    p.e_gonderler["tuval"].trigger()
    st = w.studyo
    assert w.ekrandaki() is st and st.s.w == round(595 * 200 / 72)
    st.e_gonderler["pdf"].trigger()
    assert w.ekrandaki() is p and len(p.sayfalar) == 4 and p.s.yer == 1 and p.kaydedilmemis()
    p.gonder_menu.aboutToShow.emit()
    p.e_gonderler["katman"].trigger()
    assert w.ekrandaki() is st and len(st.s.katmanlar) == 2
    w.bolume_git(5)
    p.e_gonderler["sayfa"].trigger()
    assert w.ekrandaki() is w.sayfa and len(w.sayfa.s.katmanlar) == 1
    w.bolume_git(5)
    p.s.git(0)
    p.e_gonderler["foto"].trigger()
    bekle(lambda: w.foto and w.tuval.resim)
    assert w.ekrandaki() is w and w.yol == d / "rapor 1.png" and (d / "rapor.pdf").read_bytes() == ilk
    n = len(p.sayfalar)
    w.pdfe_gonder()
    bekle(lambda: len(p.sayfalar) == n + 1)
    assert w.ekrandaki() is p
    # kapanışta kaydedilmemiş PDF sorulur
    sorulan, eski = [], QMessageBox.exec_
    st.kayitli, w.sayfa.kayitli = st.sira, w.sayfa.sira
    try:
        QMessageBox.exec_ = lambda k: (sorulan.append(k.windowTitle()), next(b for b in k.buttons() if b.text() == "Vazgeç").click())
        assert not w.close() and sorulan == ["Bitig"] and p.sayfalar
        QMessageBox.exec_ = lambda k: next(b for b in k.buttons() if b.text() == "Kaydetme").click()
        assert p.close() and w.kapandi and not p.sayfalar
    finally:
        QMessageBox.exec_ = eski


def ekranlar(cikti):
    d = Path(tempfile.mkdtemp())
    ornek_foto(d / "m.jpg")
    s = P.Sayfa(None, 0, 595, 842)
    metin = ("Üç günlük doğa gezimizin programı aşağıda. Buluşma yeri otogarın\ngüney kapısı; geç kalan olursa ilk mola yerinde bekleriz.",
             "Sorular için: 0555 123 45 67", "Kahvaltı ve akşam yemeği ücrete dahildir. Çadır getirmene gerek yok,\nuyku tulumu ve kalın bir mont yeterli.")
    (d / "gezi planı.pdf").write_bytes(P.yaz([
        s._replace(ekler=(yazi("Dağ gezisi planı", 60, 56, punto=32, kalin=True, font="Poppins"), yazi(metin[0], 60, 120),
                          P.ek("resim", 60, 180, 475, 316.7, im=QImage(str(d / "m.jpg"))), yazi(metin[1], 60, 520), yazi(metin[2], 60, 556),
                          yazi("Onaylayan", 400, 740, punto=11))),
        s._replace(ekler=(yazi("Yanına al", 60, 56, punto=26, kalin=True, font="Poppins"), yazi("Su, şapka, fener\nRahat ayakkabı\nYağmurluk", 60, 110))),
        s._replace(ekler=(yazi("Yol haritası", 60, 56, punto=26, kalin=True, font="Poppins"), P.ek("resim", 60, 110, 475, 316.7, im=QImage(str(d / "m.jpg")))))]))
    p = pencere(d / "gezi planı.pdf")
    p.grab()
    p._arac("duzenle")
    y = p.sayfalar[0].kaynak.yazilar(0)
    q = y[0]["kutu"].center()
    tikla(p, 0, q.x(), q.y())
    s = p.sayfalar[0]
    tel = next(k["kutu"] for k in y if "0555" in k["metin"])
    p.adim(p.s._yerine(0, (*s.ekler, P.kutulardan("vurgu", [y[1]["kutu"]], "#ffe14d"), P.ek("karart", tel.left() + 78, tel.top() - 1, tel.width() - 76, tel.height() + 2),
                           B.cizgiden("ok", QPointF(470, 440), QPointF(395, 345), renk="#e5484d", kalinlik=3),
                           P.vuruslardan([[QPointF(400, 720), QPointF(425, 685), QPointF(432, 735), QPointF(460, 700), QPointF(478, 722), QPointF(520, 706)]], renk="#1a237e", kalinlik=2))))
    p.s.sec((0, 0))
    QTest.qWait(1200)
    p.grab().save(str(cikti / "pdf-yazi.png"))
    p.s.sec(None)
    p.ara_ac()
    p.ara_kutu.setText("gezi")
    p._ara()
    QTest.qWait(400)
    p.grab().save(str(cikti / "pdf-ara.png"))
    kapat(p)
    w = uygulama.Pencere()
    w.menu_goster()
    w.menu.resize(1366, 760)
    QTest.qWait(400)
    w.menu.grab().save(str(cikti / "pdf-menu.png"))
    w.egitim_ac(5)
    w.pdf.setWindowState(Qt.WindowNoState)
    w.pdf.resize(1366, 760)
    w.pdf.acik_egitim.git(1)
    QTest.qWait(900)
    w.pdf.grab().save(str(cikti / "pdf-egitim.png"))
    w.close()


if __name__ == "__main__":
    faulthandler.dump_traceback_later(600, exit=True)  # takılırsa yeri görünsün
    sys.excepthook = lambda *a: (sys.__excepthook__(*a), os._exit(1))
    uygulama.VERI = Path(tempfile.mkdtemp()) / "veri"  # kullanıcının gerçek ayarlarına dokunma
    a = uygulama.uygulama()
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if cikti:
        cikti.mkdir(parents=True, exist_ok=True)
    for ad, f in list(globals().items()):
        if ad.startswith("test_") and callable(f):
            f(cikti) if ad in ("test_pencere", "test_form_penceresi") else f()
            print("tamam", ad)
    if cikti:
        ekranlar(cikti)
