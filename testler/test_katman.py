# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Katman Stüdyosu ve eğitim kontrolleri. Çalıştır: python testler/test_katman.py [ekran görüntüsü klasörü [bölüm adları]]

Bölümlerin yarısı: python testler/test_katman.py 1/2   (öbür yarısı 2/2)
"""
import gzip
import io
import json
import math
import re
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QImage, QMouseEvent, QPainter
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import arkaplan
import egitim
import islem
import klasor
import psdoku
import katman as K
from cizim import Cizim
from sayfa import Sayfa
import tema
import uygulama
from test_uygulama import bekle, suruk

YAZI = {"metin": "Merhaba\nDünya ğüşı", "font": "Segoe UI", "boy": 120, "renk": "#ffcc00", "kalin": True, "italik": False}


def ekran(s, x, y):
    return s.gorunus().map(QPointF(x, y)).toPoint()


def boya(s, noktalar, mod=Qt.NoModifier):
    n = [ekran(s, *q) for q in noktalar]
    QTest.mousePress(s, Qt.LeftButton, mod, n[0])
    for q in n[1:]:
        suruk(s, q)
    QTest.mouseRelease(s, Qt.LeftButton, pos=n[-1])


def test_leke():
    r = np.random.default_rng(1)
    y, x = np.mgrid[0:400, 0:600]
    temiz = np.dstack([x / 4 + 40, y / 4 + 60, np.full_like(x, 120)] ).astype(np.float32) + r.normal(0, 6, (400, 600, 1))
    temiz = np.clip(temiz, 0, 255).astype(np.uint8)
    a = np.dstack([temiz, np.full((400, 600), 255, np.uint8)])
    cv2.circle(a, (300, 200), 15, (0, 0, 0, 255), -1)
    m = np.zeros((400, 600), np.uint8)
    cv2.circle(m, (300, 200), 22, 255, -1)
    islem.leke_sil(a, m)
    ic, once = m > 0, temiz.astype(float)
    assert abs(a[..., :3][ic].mean() - once[ic].mean()) < 4
    assert a[..., 0][ic].std() > 4, "doku korunmalı, düz boya olmamalı"
    assert np.array_equal(a[:140, :, :3], temiz[:140])
    kose = np.full((50, 50, 4), 255, np.uint8)
    islem.leke_sil(kose, np.full((50, 50), 255, np.uint8))  # her yer maskeli: çökmemeli


def test_leke_saydam():
    """Yarı saydam yerde renk alfayı aşmamalı, saydamlık değişmemeli, kapanan yer çevrenin renginde olmalı."""
    alfa = np.full((200, 200), 255, np.uint8)
    alfa[:, :100], alfa[:, 100:120] = 0, 128
    a = np.dstack([np.full((200, 200, 3), 200, np.uint8), np.full((200, 200), 255, np.uint8)])
    cv2.circle(a, (120, 100), 8, (0, 0, 0, 255), -1)
    a = K.carp(a, alfa)
    m = np.zeros((200, 200), np.uint8)
    cv2.circle(m, (120, 100), 12, 255, -1)
    for b in (a, a[70:130, 90:150].copy()):  # ikincide yama yok: inpaint yolu
        mm = m if b is a else m[70:130, 90:150]
        once = b[..., 3].copy()
        islem.leke_sil(b, mm)
        assert np.array_equal(b[..., 3], once) and (b[..., :3].max(2) <= b[..., 3]).all()
        dolu = (mm > 0) & (once == 255)
        assert abs(b[..., 0][dolu].mean() - 200) < 6


def test_dayaniklilik():
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    st.resimden_ac(K.qimage(np.full((600, 600, 3), 90, np.uint8)), "x")
    st.katman_ekle(K.Katman("yazı", 300, 300, None, dict(YAZI)))
    st.katman_ekle(K.Katman("üst", 300, 300, K.bos(600, 600)))
    a, b = QPoint(s.width() // 2, s.height() // 2), QPoint(s.width() // 2 + 60, s.height() // 2)
    for arac in ("firca", "silgi", "tasi"):  # sürüklerken silinirse alttaki yazı katmanına boyamaya kalkmamalı
        st._arac(arac)
        QTest.mousePress(s, Qt.LeftButton, pos=a)
        suruk(s, b)
        st.sil()
        sira = st.sira
        suruk(s, a)
        QTest.mouseRelease(s, Qt.LeftButton, pos=a)
        assert len(s.katmanlar) == 2 and st.sira == sira and s.katmanlar[1].yazi and s.katmanlar[1].x == 300
        st.git(-1)
        assert len(s.katmanlar) == 3 and s.aktif == 2
    st._arac("firca")
    QTest.mousePress(s, Qt.LeftButton, pos=a)
    st.git(-1)
    ileri = len(st.gecmis)
    suruk(s, b)
    QTest.mouseRelease(s, Qt.LeftButton, pos=b)
    assert len(st.gecmis) == ileri, "geri alınca ileri adımlar silinmemeli"
    # küçültülmüş katmanda dev iz: yama katmanın dışına taşmaz
    k = K.Katman("dev", 300, 300, K.bos(400, 400))
    k.olcek = 0.01
    k.im.fill(QColor("#ff0000"))
    s.arac, s.boy, s.once, s.klon_fark = "klon", 600, K.QImage(k.im), QPointF(0, 0)
    s._damga(k, QPointF(200, 200))
    s._damga(k, QPointF(-90000, 0))
    assert k.im.pixelColor(200, 200).getRgb() == (255, 0, 0, 255)
    # gizli katman birleştirilmez
    s.aktif, s.katmanlar[0].gorunur = 1, False
    n = len(s.katmanlar)
    st.alta_birlestir()
    assert len(s.katmanlar) == n
    s.katmanlar[0].gorunur = True
    st.alta_birlestir()
    assert len(s.katmanlar) == n - 1
    st.kayitli = st.sira
    st.close()
    # bozuk proje anlaşılır hata verir
    k = K.Katman("yazı", 30, 30, None, dict(YAZI))
    for alan, x in (("x", math.nan), ("aci", math.inf), ("opaklik", math.nan), ("olcek", math.nan), ("yazi", {**YAZI, "renk": "mor gibi"})):
        with zipfile.ZipFile(io.BytesIO(K.proje_bayt(60, 60, [k]))) as z:
            d = json.loads(z.read("katmanlar.json"))
        d["katmanlar"][0][alan] = x
        t = io.BytesIO()
        with zipfile.ZipFile(t, "w") as z:
            z.writestr("katmanlar.json", json.dumps(d))
        try:
            K.proje_oku(t)
            raise AssertionError(alan)
        except ValueError:
            pass
    k.yazi["efekt"] = K.yaziefekt.yeni("neon", "#ffcc00")
    assert "<image" in K.svg([k], 60, 60), "efektli yazı SVG'ye resim olarak girer"


def test_studyo(d, cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    foto = d / "ornek.jpg"
    egitim.ornek_foto(foto)
    ham = foto.read_bytes()
    st.resimden_ac(K.resim_oku(foto), foto.name, foto)
    assert st.sira == st.kayitli and s.w == 2400

    def nokta(x, y):
        return np.array(K.birlestir(s.katmanlar, s.w, s.h).pixelColor(x, y).getRgb()[:3])
    # leke
    once = nokta(420, 300)
    st._arac("leke")
    st._firca(boy=60)
    boya(s, [(420, 300), (422, 302)])
    assert nokta(420, 300).mean() > once.mean() + 15 and st.leke_sayisi == 1
    st.git(-1)
    assert np.array_equal(nokta(420, 300), once)
    st.git(1)
    assert nokta(420, 300).mean() > once.mean() + 15
    # yeni katmana fırça ve silgi: alttaki fotoğraf değişmez
    st.yeni_katman()
    st._arac("leke")
    boya(s, [(980, 190)])
    assert st.leke_sayisi == 1, "boş katmanda leke silinmez"
    st._arac("firca")
    st._renk_yaz(QColor("#ff0000"))
    st._firca(boy=100, yumusak=0)
    boya(s, [(600, 800), (900, 800), (1200, 900)])
    assert list(nokta(900, 800)) == [255, 0, 0]
    st._arac("silgi")
    boya(s, [(900, 800), (905, 800)])
    assert list(nokta(900, 800)) != [255, 0, 0] and list(nokta(650, 800)) == [255, 0, 0]
    # karışım ve opaklık
    st._opaklik_yaz(50)
    assert 100 < nokta(650, 800)[0] < 255
    st._karisim_yaz("Çarp (koyulaştır)")
    assert nokta(650, 800)[1] < 100
    # klon: kırmızıyı başka yere kopyala
    st._karisim_yaz("Normal")
    st._opaklik_yaz(100)
    st._arac("klon")
    boya(s, [(650, 800)], Qt.AltModifier)
    boya(s, [(1500, 300), (1505, 300)])
    assert list(nokta(1500, 300)) == [255, 0, 0]
    # damlalık
    st._arac("damlalik")
    boya(s, [(1500, 300)])
    assert s.renk.name() == "#ff0000"
    # yazı, taşıma, boyutlandırma, döndürme
    st.yazi_ekle(YAZI, QPointF(1200, 500))
    k = s.katman()
    boya(s, [(1200, 500), (1300, 700)])
    assert abs(k.x - 1300) < 5 and abs(k.y - 700) < 5
    kose, t = s._tutamaclar()
    orta = ekran(s, k.x, k.y)
    hedef = orta + (kose[2].toPoint() - orta) * 2
    QTest.mousePress(s, Qt.LeftButton, pos=kose[2].toPoint())
    suruk(s, hedef)
    QTest.mouseRelease(s, Qt.LeftButton, pos=hedef)
    assert 1.85 < k.olcek < 2.15, k.olcek
    QTest.mousePress(s, Qt.LeftButton, pos=s._tutamaclar()[1]["dondur"][0].toPoint())
    suruk(s, orta + QPoint(200, 0))
    QTest.mouseRelease(s, Qt.LeftButton, pos=orta + QPoint(200, 0))
    assert abs(k.aci - 90) < 2, k.aci
    k.aci = 350.0
    st.adim()
    cek(st, "7_studyo")
    # proje kaydet / oku aynı görüntüyü verir
    onceki = K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).copy()
    yol = d / "deneme ş.fdk"
    K.proje_yaz(yol, s.w, s.h, s.katmanlar)
    w, h, katmanlar = K.proje_oku(yol)
    assert np.abs(K.dizi(K.birlestir(katmanlar, w, h)).astype(int) - onceki).max() <= 1
    (d / "bozuk.fdk").write_bytes(b"PK degil")
    try:
        K.proje_oku(d / "bozuk.fdk")
        raise SystemExit("bozuk proje açıldı")
    except ValueError:
        pass
    # birleştirme görüntüyü değiştirmez, sıralama ve silme çalışır
    st.alta_birlestir()
    assert len(s.katmanlar) == 2
    assert np.abs(K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int) - onceki).max() <= 2
    st.cogalt()
    st.sirala(-1)
    st.sil()
    assert len(s.katmanlar) == 2
    # dışa aktarma
    st.resim_yaz(str(d / "c.jpg"))
    st.resim_yaz(str(d / "c.png"))
    assert Image.open(d / "c.jpg").size == Image.open(d / "c.png").size == (2400, 1600)
    K.QFileDialog.getSaveFileName = lambda *a: (str(d / "son.jpg"), "")
    st.disa_aktar()
    assert (d / "son.jpg").exists() and st.bildirim.isVisible() and st.bildirim.yazi.text() == "✓ Aktarıldı: son.jpg"
    cek(st, "21_studyo_aktarildi")
    try:
        st.resim_yaz(str(foto))
        raise SystemExit("orijinalin üstüne yazdı")
    except ValueError:
        pass
    assert foto.read_bytes() == ham
    # saydam logo saydam kalır
    logo = np.zeros((100, 200, 4), np.uint8)
    logo[20:80, 20:180] = (0, 200, 0, 255)
    Image.fromarray(logo).save(d / "logo.png")
    st._resim_ekle(str(d / "logo.png"))
    assert s.katman().im.pixelColor(0, 0).alpha() == 0 and s.katman().im.pixelColor(100, 50).green() == 200
    # kaydedilmemiş değişiklik sorulur
    K.QMessageBox.exec_ = lambda kutu: None
    K.QMessageBox.clickedButton = lambda kutu: None
    assert not st.birakilabilir()
    st.kayitli = st.sira
    assert st.close()


def test_secim(cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    rgb = np.full((600, 900, 3), (40, 90, 160), np.uint8)
    cv2.circle(rgb, (300, 300), 100, (220, 40, 40), -1)
    cv2.circle(rgb, (700, 300), 80, (220, 40, 40), -1)
    st.resimden_ac(K.qimage(rgb), "x")

    def renk(x, y):
        return K.birlestir(s.katmanlar, s.w, s.h).pixelColor(x, y).getRgb()

    def secili(x, y):
        return s.secim is not None and s.secim[y, x] > 200
    # sihirli değnek: bitişik, tüm resim, ekle, çıkar
    st._arac("degnek")
    boya(s, [(300, 300)])
    assert secili(300, 300) and secili(380, 300) and not secili(700, 300) and not secili(100, 100)
    boya(s, [(700, 300)], Qt.ShiftModifier)
    assert secili(300, 300) and secili(700, 300)
    boya(s, [(300, 300)], Qt.AltModifier)
    assert not secili(300, 300) and secili(700, 300)
    st.bitisik.setChecked(False)
    boya(s, [(300, 300)])
    assert secili(300, 300) and secili(700, 300) and not secili(500, 300)
    cek(st, "11_degnek")
    st.bitisik.setChecked(True)
    st._arac("kement")
    st.renk_araligi()
    boya(s, [(700, 300)])
    assert secili(300, 300) and secili(700, 300) and not secili(500, 300)
    st.git(-1)
    # geri al seçimi de geri alır
    st.git(-1)
    assert not secili(300, 300) and secili(700, 300)
    # dikdörtgen + fırça: dışarı taşmaz
    st._arac("dikdortgen")
    boya(s, [(100, 450), (300, 550)])
    assert secili(110, 460) and secili(290, 540) and not secili(320, 500)
    assert abs(int((s.secim > 127).sum()) - 200 * 100) < 1500
    st._arac("firca")
    st._renk_yaz(QColor("#00ff00"))
    st._firca(boy=80, yumusak=0)
    boya(s, [(200, 500), (500, 500)])
    assert renk(250, 500)[:3] == (0, 255, 0) and renk(330, 500)[:3] == (40, 90, 160)
    st._arac("silgi")
    boya(s, [(150, 500), (0, 500)])
    assert renk(120, 500)[3] == 0 and renk(80, 500)[3] == 255
    # boşa tıklama seçimi kaldırır
    st._arac("elips")
    boya(s, [(500, 100)])
    assert s.secim is None
    boya(s, [(600, 200), (800, 400)])
    assert secili(700, 300) and not secili(605, 205)
    # kes: görüntü aynı kalır, parça ayrı katman olur
    once = K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)
    st.secimden_katman(kes=True)
    assert len(s.katmanlar) == 2 and s.secim is None and 195 < s.katman().im.width() < 206
    fark = np.abs(K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int) - once)
    assert fark[300, 620:780].max() <= 1 and (fark.max(2) > 1).mean() < 0.01
    # taşınmış, döndürülmüş katmanda da doğru yer etkilenir
    k = s.katman()
    k.x, k.y, k.aci, k.olcek = 450, 150, 30, 0.8
    st._arac("kement")
    boya(s, [(430, 130), (470, 130), (470, 170), (430, 170)])
    assert secili(450, 150) and not secili(480, 150)
    st._renk_yaz(QColor("#ffff00"))
    st.secim_doldur()
    assert renk(450, 150)[:3] == (255, 255, 0) and renk(450, 185)[:3] == (220, 40, 40)
    st.secim_sil()
    assert k.im.pixelColor(k.im.width() // 2, k.im.height() // 2).alpha() == 0
    # ters çevir, saydam alan siyahla karışmaz
    st.secim_yap(255 - s.secim)
    assert not secili(450, 150) and secili(10, 10)
    im = K.bos(100, 100)
    K.dizi(im)[:, 50:] = (0, 0, 0, 255)
    m = K.degnek(im, 10, 10, 32, True)
    assert m[50, 20] == 255 and m[50, 80] == 0
    st.kayitli = st.sira
    st.close()


def test_maske(d, cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    st.resimden_ac(K.qimage(np.full((400, 601, 3), (200, 40, 40), np.uint8)), "x")  # 601: satır sonunda dolgu olsun
    st.katman_ekle(K.Katman("üst", 300.5, 200, K.qimage(np.full((400, 601, 3), (40, 40, 200), np.uint8))))

    def renk(x, y):
        return K.birlestir(s.katmanlar, s.w, s.h).pixelColor(x, y).getRgb()[:3]
    KIRMIZI, MAVI = (200, 40, 40), (40, 40, 200)
    k = s.katman()
    st.maske_ekle()
    assert renk(300, 200) == MAVI and s.maskede == 1 and s.arac == "silgi"
    st._firca(boy=60, yumusak=0)
    boya(s, [(100, 200), (300, 200)])
    assert renk(200, 200) == KIRMIZI and renk(200, 300) == MAVI
    assert k.im.pixelColor(200, 200).getRgb() == (*MAVI, 255), "maske pikselleri silmemeli"
    cek(st, "17_maske")
    st._arac("firca")
    boya(s, [(100, 200), (150, 200)])
    assert renk(120, 200) == MAVI and renk(250, 200) == KIRMIZI
    st.git(-1)
    assert renk(120, 200) == KIRMIZI
    st.git(1)
    assert renk(120, 200) == MAVI
    once = K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)
    # klon ve leke maskeye uygulanmaz; düğme kapanınca fırça yeniden resme boyar
    st._arac("leke")
    boya(s, [(300, 300)])
    assert np.array_equal(K.dizi(K.birlestir(s.katmanlar, s.w, s.h)), once)
    # ekrana çizim ile dışa aktarma aynı maskeyi gösterir (küçültülmüş kopyayla da)
    st._arac("tasi")
    for oran in (None, 0.3):
        s.oran, s.merkez = oran, QPointF(300, 200)
        g, dpr = s.grab().toImage(), s.devicePixelRatioF()
        for x, y in ((250, 200), (120, 200), (250, 280)):
            q = ekran(s, x, y) * dpr
            assert np.abs(np.subtract(g.pixelColor(q).getRgb()[:3], renk(x, y))).max() <= 6, (oran, x, y)
    s.oran = None
    # proje dosyası, aynalama, çoğaltma, birleştirme
    K.proje_yaz(d / "m.fdk", s.w, s.h, s.katmanlar)
    w, h, kk = K.proje_oku(d / "m.fdk")
    assert np.abs(K.dizi(K.birlestir(kk, w, h)).astype(int) - once).max() <= 1
    st.ayna(True)
    assert np.abs(K.dizi(K.birlestir(s.katmanlar, w, h))[:, :w].astype(int) - once[:, :w][:, ::-1]).max() <= 1
    st.ayna(True)
    st.maske_ters()
    assert renk(250, 200) == MAVI and renk(250, 300) == KIRMIZI
    st.maske_ters()
    # seçili alan: maske boyanırken resim değil maske değişir; yeni katmana kopyada maske işlenmiş olur
    m = np.zeros((h, w), np.uint8)
    m[250:350, 400:500] = 255
    st.secim_yap(m)
    st._maskeyi_boya(True)
    st.secim_sil()
    assert renk(450, 300) == KIRMIZI and s.katman().im.pixelColor(450, 300).alpha() == 255
    st.secim_doldur()
    assert renk(450, 300) == MAVI
    m = np.zeros((h, w), np.uint8)
    m[150:260, 200:290] = 255
    st.secim_yap(m)
    st.cogalt()
    y = s.katman()
    assert y.maske is None and s.maskede != s.aktif and y.im.pixelColor(45, 50).alpha() == 0 and y.im.pixelColor(45, 100).alpha() == 255
    st.sil()
    s.aktif = 1
    once = K.dizi(K.birlestir(s.katmanlar, w, h)).astype(int)
    st.alta_birlestir()
    assert s.katman().maske is None and np.abs(K.dizi(K.birlestir(s.katmanlar, w, h)).astype(int) - once).max() <= 1
    # seçimden maske; dönmüş ve küçültülmüş katmanda da yeri tutar
    st.katman_ekle(K.Katman("eğik", 300, 200, K.qimage(np.full((300, 300, 3), (0, 200, 0), np.uint8))))
    s.katman().aci, s.katman().olcek = 30, 0.8
    m = np.zeros((h, w), np.uint8)
    m[170:230, 270:330] = 255
    st.secim_yap(m)
    st.maske_ekle()
    assert s.secim is None and renk(300, 200) == (0, 200, 0) and renk(350, 200) != (0, 200, 0)
    st.maske_sil()
    assert renk(350, 200) == (0, 200, 0) and not st.maske_boya.isVisible()
    # 24 MP katmanda maske boyama akıcı kalmalı
    buyuk = K.qimage(np.full((4000, 6000, 3), 120, np.uint8))
    st.belge_ac(6000, 4000, [K.Katman("a", 3000, 2000, buyuk), K.Katman("b", 3000, 2000, K.QImage(buyuk))], "büyük")
    sure = {}
    for ad in ("resim", "maske"):
        if ad == "maske":
            st.maske_ekle()
        st._arac("silgi")
        st._firca(boy=300, yumusak=0.5)
        QTest.mousePress(s, Qt.LeftButton, pos=ekran(s, 1000, 1000))
        t = []
        for i in range(12):
            b = time.perf_counter()
            suruk(s, ekran(s, 1000 + i * 200, 1000 + i * 50))
            s.repaint()
            t.append((time.perf_counter() - b) * 1000)
        QTest.mouseRelease(s, Qt.LeftButton, pos=ekran(s, 3200, 1550))
        sure[ad] = np.median(t)
    print(f"24 MP fırça hareketi: resim {sure['resim']:.0f} ms, maske {sure['maske']:.0f} ms")
    st.kayitli = st.sira
    st.close()


def test_klasor(d, cek):
    """Katman klasörü: birlikte görünür, solar, taşınır, silinir; içine girilir, dışına çıkılır; projede ve geri almada yerinde."""
    def kare(ad, x, y, renk):
        im = K.bos(100, 100)
        im.fill(QColor(renk))
        return K.Katman(ad, x, y, im)

    def yapi():
        return [(k.ad, k.klasor["no"] if k.klasor else 0) for k in s.katmanlar]

    def renk(x, y):
        return K.birlestir(s.katmanlar, 400, 300).pixelColor(x, y).name()
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    zemin = K.bos(400, 300)
    zemin.fill(Qt.white)
    st.belge_ac(400, 300, [K.Katman("zemin", 200, 150, zemin), kare("a", 80, 80, "#ff0000"), kare("b", 130, 130, "#00ff00"), kare("c", 300, 150, "#0000ff")], "klasör")
    s, L = st.s, st.liste
    L.clearSelection()
    L.item(1).setSelected(True)
    L.item(2).setSelected(True)
    assert [k.ad for k in s.birlikte] == ["a", "b"] and not st.e_kirp.isEnabled()
    st.klasore_koy()
    assert yapi() == [("zemin", 0), ("a", 1), ("b", 1), ("c", 0)] and L.count() == 5 and s.klasor == 1 and st.karisim.currentText() == klasor.GECIRGEN
    st._opaklik_yaz(50)
    st._bekleyeni_yaz()
    assert renk(50, 50) in ("#ff7f7f", "#ff8080") and renk(110, 110) in ("#7fff7f", "#80ff80"), "içindekiler birbirine karışmadan solar"
    st._karisim_yaz("Çarp (koyulaştır)")
    st._opaklik_yaz(100)
    s.katmanlar[0].im.fill(QColor("#ffff00"))
    s.katmanlar[0].degisti()
    assert renk(170, 170) == "#00ff00" and renk(50, 50) == "#ff0000"
    L.item(1).setCheckState(Qt.Unchecked)  # klasör satırının gözü
    assert renk(50, 50) == "#ffff00" and not s.katmanlar[1].gorunuyor()
    st._bekleyeni_yaz()
    K.proje_yaz(d / "k.fdk", 400, 300, s.katmanlar)
    o = K.proje_oku(d / "k.fdk")[2]
    assert [k.klasor for k in o] == [k.klasor for k in s.katmanlar] and o[1].klasor["karisim"] == "Çarp (koyulaştır)" and not o[1].klasor["gorunur"]
    st.git(-1)
    assert s.klasor == 1 and s.katmanlar[1].gorunuyor()
    # birlikte taşınır
    q = s.gorunus().map(QPointF(80, 80)).toPoint()
    QTest.mousePress(s, Qt.LeftButton, Qt.ControlModifier, q)
    suruk(s, q + QPoint(40, 0), Qt.ControlModifier)
    QTest.mouseRelease(s, Qt.LeftButton, Qt.ControlModifier, q + QPoint(40, 0))
    kay = s.katmanlar[1].x - 80
    assert kay > 10 and abs(s.katmanlar[2].x - 130 - kay) < 0.01 and s.katmanlar[3].x == 300
    cek(st, "78_klasor")
    # sıralama: klasör bütün gider, katman kenardan girer ve çıkar
    st.sirala(1)
    assert yapi() == [("zemin", 0), ("c", 0), ("a", 1), ("b", 1)]
    st.sirala(-1)
    L.setCurrentRow(0)
    assert s.klasor is None and s.katman().ad == "c"
    st.sirala(-1)
    assert yapi()[-1] == ("c", 1), "önce klasöre girer"
    st.sirala(-1)
    assert yapi() == [("zemin", 0), ("a", 1), ("c", 1), ("b", 1)]
    st.klasoru_coz()
    assert yapi() == [("zemin", 0), ("a", 1), ("b", 1), ("c", 0)]
    # ok: kapanınca içi gizlenir, seçim klasöre geçer; geri alma adımı olmaz
    L.setCurrentRow(2)
    adim, r = st.sira, L.visualItemRect(L.item(1))
    x = next(x for x in range(r.left(), r.right()) if st._klasor_okuna_mi(QPoint(x, r.center().y())))
    QTest.mouseClick(L.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x + 5, r.center().y()))
    assert L.count() == 3 and s.klasor == 1 and st.sira == adim
    st.cogalt()
    assert yapi() == [("zemin", 0), ("a", 1), ("b", 1), ("a", 2), ("b", 2), ("c", 0)] and s.klasor == 2
    st.sil()
    assert yapi() == [("zemin", 0), ("a", 1), ("b", 1), ("c", 0)]
    L.setCurrentRow(1)
    once = K.birlestir(s.katmanlar, 400, 300)
    st.alta_birlestir()
    assert yapi() == [("zemin", 0), ("Klasör 1", 0), ("c", 0)] and np.abs(K.dizi(once).astype(int) - K.dizi(K.birlestir(s.katmanlar, 400, 300))).max() <= 2
    st.git(-1)
    assert len(s.katmanlar) == 4
    # kırpma klasör sınırını aşmaz, bozuk bilgi atılır
    s.katmanlar[1].kirp = True
    klasor.duzelt(s.katmanlar)
    assert not s.katmanlar[1].kirp
    assert klasor.oku({"no": "x"}, ()) is None and klasor.oku({"no": 3, "opaklik": 9, "karisim": "?"}, ())["opaklik"] == 1.0
    st.kayitli = st.sira
    st.close()


def test_psd(d, cek):
    """Başka bir programın yazdığı örnek: klasör, maske, kırpma, efekt, yazı, şekil ve ayar katmanları."""
    veri = gzip.decompress((Path(__file__).parent / "ornek.psd.gz").read_bytes())
    w, h, L, uyari = psdoku.oku(veri)
    k = {x.ad: x for x in L}
    assert (w, h) == (600, 400) and list(k) == ["Zemin", "Merhaba", "Şekil", "k1", "k2", "kırpılı", "Ton", "Eğri", "Par"], list(k)
    assert uyari == ["iç içe klasör (dıştakine katıldı)"], uyari
    assert k["k1"].klasor is k["k2"].klasor and k["k2"].klasor["ad"] == "dış" and abs(k["k2"].klasor["opaklik"] - 0.8) < 0.01 and abs(k["k1"].opaklik - 0.5) < 0.01
    assert k["kırpılı"].kirp and k["kırpılı"].karisim == "Ekran (aç)" and k["k2"].maske and k["k2"].stil["golge"]["ac"] and k["k2"].stil["kontur"]["renk"] == "#ffff00"
    assert k["Şekil"].vektor["dolgu"] == "#1478c8" and k["Şekil"].vektor["kalinlik"] == 6 and k["Ton"].ayar["ton"] == 30 and k["Par"].ayar["parlaklik"] == 12
    y = k["Merhaba"]
    if y.yazi:  # Montserrat paketle gelir; yerine oturmazsa resim kalır
        assert y.yazi["metin"] == "Merhaba Işık" and y.yazi["renk"] == "#aa2255" and y.yazi["kalin"] and abs(y.x - 300) < 4 and abs(y.y - 100) < 4, (y.x, y.y, y.yazi)
    for x in L:
        x.gorunur = x.gorunur and not x.ayar
    im = K.birlestir(L, w, h)
    for x, z, renk in ((10, 10, "#e6e6e6"), (175, 260, "#1478c8"), (100, 260, "#000000"), (430, 240, "#2eae2e"), (430, 270, None)):
        r = im.pixelColor(x, z)
        assert renk is None and r.name() != "#2eae2e" or max(abs(a - b) for a, b in zip(r.getRgb(), QColor(renk or r).getRgb())) < 4, (x, z, r.name())
    # sıkıştırmalar ve derinlikler aynı resmi verir
    a = np.random.default_rng(1).integers(0, 256, (7, 9), np.uint8)
    fark8, a16 = np.diff(a, axis=1, prepend=np.uint8(0)), a.astype(np.uint16) * 257
    fark16 = np.diff(a16, axis=1, prepend=np.uint16(0))
    rle = b"".join(bytes([8]) + s.tobytes() for s in a)
    for tur, v, bit in ((0, a.tobytes(), 8), (1, bytes(14) + rle, 8), (2, zlib.compress(a.tobytes()), 8), (3, zlib.compress(fark8.tobytes()), 8),
                        (0, a16.astype(">u2").tobytes(), 16), (3, zlib.compress(fark16.astype(">u2").tobytes()), 16)):
        assert (psdoku._coz(tur, v, 9, 7, bit, False) == a).all(), (tur, bit)
    for bozuk in (b"", b"8BPS", veri[:300], veri[:20000], veri[:26] + b"\xff" * 200):
        try:
            psdoku.oku(bozuk)
            raise SystemExit("bozuk PSD açıldı")
        except ValueError:
            pass
    (d / "ornek.psd").write_bytes(veri)
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    st._resim_ekle(str(d / "ornek.psd"))
    assert (st.s.w, st.s.h, len(st.s.katmanlar), st.proje) == (600, 400, 9, None)
    cek(st, "79_psd")
    st._resim_ekle(str(d / "ornek.psd"))
    assert len(st.s.katmanlar) == 18 and {k.klasor["ad"] for k in st.s.katmanlar[9:]} == {"ornek"} and st.s.klasor
    st.git(-1)
    assert len(st.s.katmanlar) == 9
    st.kayitli = st.sira
    st.close()


def test_basinc():
    """Tablet kaleminin basıncı izin kalınlığını, istenirse koyuluğunu değiştirir; fare hep tam basar."""
    class Kalem:
        def __init__(self, b, tur=QEvent.TabletMove):
            self.b, self.tur, self.geri = b, tur, False

        def pressure(self):
            return self.b

        def type(self):
            return self.tur

        def ignore(self):
            self.geri = True
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    st.belge_ac(300, 200, [K.Katman("a", 150, 100, K.bos(300, 200))], "a")
    st._arac("firca")
    s.boy, s.yumusak, s.renk = 40, 0.0, QColor("#000000")

    def iz(basinc):
        s.katmanlar[0].im.fill(0)
        e = Kalem(basinc)
        s.tabletEvent(e)
        assert e.geri, "Qt fare olayını kendisi üretsin"
        boya(s, [(50, 100), (150, 100), (250, 100)])
        s.tabletEvent(Kalem(0.0, QEvent.TabletRelease))
        a = K.dizi(s.katmanlar[0].im)[:, 150, 3]
        return int((a > 100).sum()), int(a.max())
    tam, yarim = iz(1.0), iz(0.5)
    assert abs(tam[0] - 40) <= 2 and abs(yarim[0] - 21) <= 2 and yarim[1] == 255 and s.basinc == 1.0, (tam, yarim)
    s.basinc_boy, s.basinc_koyu = False, True
    koyu = iz(0.3)
    assert koyu[1] < 200 and iz(1.0) == tam, koyu
    st.kayitli = st.sira
    st.close()


def test_gizli_kenar():
    """Tamamen gizlenmiş katman, döndürülse ya da ölçeklense de kenarında çizgi bırakmaz."""
    for olcek, aci in ((1, 0), (0.83, 0), (1.37, 0), (0.83, 12), (0.3, 45)):
        k = K.Katman("x", 400.3, 300.4, K.qimage(np.full((400, 600, 3), 255, np.uint8)))
        k.olcek, k.aci = olcek, aci
        acik = K.dizi(K.birlestir([k], 800, 600))[..., 3].astype(int)
        k.maske = K.maske_resmi(np.full((400, 600), 255, np.uint8))
        k.degisti()
        assert np.abs(K.dizi(K.birlestir([k], 800, 600))[..., 3] - acik).max() <= 66, "açık maske görüntüyü değiştirmemeli"
        k.maske = K.maske_resmi(np.zeros((400, 600), np.uint8))
        k.degisti()
        kalan = K.dizi(K.birlestir([k], 800, 600))[..., 3].max()
        assert kalan == 0, (olcek, aci, kalan)


def test_kalem(d, cek):
    st = Cizim()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    s = st.s
    st.resimden_ac(K.qimage(np.full((800, 1200, 3), 255, np.uint8)), "x")
    st._renk_yaz(QColor("#0000ff"))
    st._arac("kalem")
    MAVI, BEYAZ = (0, 0, 255), (255, 255, 255)

    def renk(x, y):
        return K.birlestir(s.katmanlar, s.w, s.h).pixelColor(x, y).getRgb()[:3]

    def ekran(x, y):
        return s.gorunus().map(QPointF(x, y)).toPoint()

    def tikla(x, y, tus=Qt.LeftButton, m=Qt.NoModifier):
        QTest.mouseClick(s, tus, m, ekran(x, y))

    def nokta():
        k = s.katman()
        return [[(p := k.matris().map(QPointF(*n[:2]))).x(), p.y()] for n in k.vektor["yollar"][0]["n"]]
    # üçgen: her nokta ayrı adım, geri alınca çizim sürer, ilk noktaya tıklayınca kapanır
    for p in ((200, 200), (500, 200), (900, 700)):
        tikla(*p)
    st.git(-1)
    assert len(s.katmanlar) == 2 and len(nokta()) == 2 and s._suren()
    tikla(350, 500)
    assert np.abs(np.subtract(nokta(), [(200, 200), (500, 200), (350, 500)])).max() < 2
    tikla(200, 200)
    k = s.katman()
    assert k.vektor["yollar"][0]["kapali"] and not s._suren() and len(s.katmanlar) == 2
    assert renk(350, 200) == MAVI and renk(350, 300) == BEYAZ
    st.vektor_renk["dolgu"][0].click()
    assert renk(350, 300) == MAVI and renk(520, 300) == BEYAZ
    # nokta taşıma, döndürülmüş ve büyütülmüş katmanda da öbür noktaları oynatmaz
    k.aci, k.olcek = 30.0, 1.3
    once = nokta()
    boya(s, [once[1], (700, 150)])
    assert np.abs(np.subtract(nokta(), [once[0], (700, 150), once[2]])).max() < 2, (once, nokta())
    # köşe <-> eğri ve tutamaç
    tikla(*nokta()[1], m=Qt.AltModifier)
    n = s.katman().vektor["yollar"][0]["n"][1]
    assert any(n[2:4]) and abs(n[2] + n[4]) < 1e-6
    uc = s.katman().matris().map(QPointF(n[0] + n[4], n[1] + n[5]))
    boya(s, [(uc.x(), uc.y()), (uc.x() + 60, uc.y() + 40)])
    n = s.katman().vektor["yollar"][0]["n"][1]
    assert abs(n[2] * n[5] - n[3] * n[4]) < 1e-3 * abs(n[2] * n[4] + n[3] * n[5]), "karşı tutamaç aynı doğruda kalmalı"
    cek(st, "29_kalem")
    # kayıt ve geri okuma, ayna, sağ tıkla silme
    once_ = K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)
    K.proje_yaz(d / "v.fdk", s.w, s.h, s.katmanlar)
    w, h, kk = K.proje_oku(d / "v.fdk")
    assert kk[-1].vektor["yollar"][0]["kapali"] and np.abs(K.dizi(K.birlestir(kk, w, h)).astype(int) - once_).max() <= 2
    st.ayna(True)
    st.ayna(True)
    assert np.abs(K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int) - once_).max() <= 2
    tikla(*nokta()[1], tus=Qt.RightButton)
    assert len(nokta()) == 2
    tikla(*nokta()[1], tus=Qt.RightButton)
    assert len(nokta()) == 2, "en az iki nokta kalmalı"
    # sürükleyerek eğri; tek noktalık yol iz bırakmaz
    n = len(s.katmanlar)
    tikla(1000, 600)
    assert len(s.katmanlar) == n + 1
    QTest.keyClick(s, Qt.Key_Escape)
    assert len(s.katmanlar) == n and s.kalem is None
    boya(s, [(900, 600), (950, 500)])
    boya(s, [(1100, 600), (1150, 700)])
    QTest.keyClick(s, Qt.Key_Return)
    assert len(s.katmanlar) == n + 1 and renk(1000, 525) == MAVI and not s.katman().vektor["yollar"][0]["kapali"]
    # sürüklerken araç değişirse ya da geri alınırsa; seçili noktası olan şekil silinirse çökmez
    for kes in (lambda: st._arac("tasi"), lambda: st.git(-1)):
        st._arac("kalem")
        QTest.mousePress(s, Qt.LeftButton, pos=ekran(300, 700))
        suruk(s, ekran(340, 720))
        kes()
        suruk(s, ekran(380, 740))
        QTest.mouseRelease(s, Qt.LeftButton, pos=ekran(380, 740))
        s.grab()
        assert s.tut is None
    st._arac("kalem")
    while len(s.katmanlar) > n + 1:
        st.sil()
    s.aktif = n
    boya(s, [(700, 600), (720, 600)])
    tikla(760, 640)
    tikla(800, 600)
    s.nokta = (0, 2)
    st.sil()
    s.grab()
    tikla(*nokta()[0])
    assert s.nokta == (0, 0) and len(s.katmanlar) == n + 1
    # açık yol birleştirilemez, hiçbir şey kaybolmaz
    st.sekil_islem("united")
    assert len(s.katmanlar) == n + 1
    # yarı saydam şekilde dolgu ile kenar üst üste binince koyulaşmaz
    st.resimden_ac(K.qimage(np.full((400, 600, 3), 255, np.uint8)), "y")
    st._arac("sekil")
    st.sekil_tur.setCurrentIndex(st.sekil_tur.findData("dikdortgen"))
    st.dolu.setChecked(True)
    boya(s, [(100, 100), (300, 300)])
    s.katman().vektor.update(cizgi="#0000ff", kalinlik=20)
    s.katman().oturt()
    s.katman().opaklik = 0.5
    assert renk(105, 200) == renk(200, 200) != BEYAZ
    s.katman().opaklik, s.katman().vektor["cizgi"] = 1.0, None
    st.adim()
    # birleştir, çıkar, kesiştir
    boya(s, [(200, 200), (400, 380)])
    st.katman_ekle(K.Katman("araya", 300, 200, K.bos(10, 10)))
    st.sirala(-1)
    s.aktif = 3
    for ad, beklenen in (("united", (1, 1, 1)), ("subtracted", (1, 0, 0)), ("intersected", (0, 1, 0))):
        st.sekil_islem(ad)
        assert len(s.katmanlar) == 3 and s.aktif == 1 and [renk(*p) == MAVI for p in ((150, 150), (250, 250), (350, 350))] == list(map(bool, beklenen)), ad
        st.git(-1)
        assert len(s.katmanlar) == 4
        s.aktif = 3
    cek(st, "30_sekil_islem")
    st.resme_cevir()
    assert s.katman().im and not s.katman().vektor
    # bozuk proje düzgün hata verir
    for boz in ({"yollar": []}, {"dolgu": "yok"}, {"kalinlik": float("nan")}, {"yollar": [{"kapali": True, "n": [[1, 2]]}]}):
        v = K.sekil_katmani("a", "elips", QPointF(1, 1), QPointF(50, 50), 3, True, QColor("red"))
        v.vektor.update(boz)
        K.proje_yaz(d / "bozuk.fdk", 100, 100, [v])
        try:
            K.proje_oku(d / "bozuk.fdk")
        except ValueError:
            continue
        raise AssertionError(boz)
    st.kayitli = st.sira
    st.close()


def test_svg_ve_tiklama(d, cek):
    from xml.etree import ElementTree

    from PyQt5.QtSvg import QSvgRenderer
    c = Cizim()
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    c.bos_sayfa(1200, 800)
    s = c.s
    renk = QColor("#0000ff")
    c.katman_ekle(K.sekil_katmani("kare", "dikdortgen", QPointF(100, 100), QPointF(400, 400), 4, True, renk))
    c.katman_ekle(K.sekil_katmani("halka", "elips", QPointF(200, 200), QPointF(600, 600), 6, False, QColor("#ff0000")))
    c.katman_ekle(K.Katman("yazı", 800, 200, yazi=dict(YAZI, metin="Ağ <&>\nIŞIK", kenar=6, kenar_renk="#008000")))
    c._arac("tasi")

    def ekran(x, y):
        return s.gorunus().map(QPointF(x, y)).toPoint()

    def tikla(x, y):
        QTest.mouseClick(s, Qt.LeftButton, pos=ekran(x, y))
        return s.katman().ad
    # üstteki halkanın içi boş: oradan alttaki kare seçilir, çizgisinden halka
    assert tikla(300, 300) == "kare" and c.liste.currentItem().text() == "kare"
    assert tikla(400, 203) == "halka" and tikla(800, 200) == "yazı"
    adim = c.sira
    assert tikla(1100, 700) == "yazı"  # boş yer seçimi değiştirmez
    x = s.katman().x
    boya(s, [(1000, 700), (1100, 750)])
    assert s.katman().x == x and s.katmanlar[0].x == 600 and c.sira == adim, "boş yerden sürüklemek bir şey kaydırmamalı"
    boya(s, [(150, 150), (190, 170)])  # tek harekette seçip taşır
    assert s.katman().ad == "kare" and abs(s.katman().x - 290) < 2 and c.sira == adim + 1
    s.katmanlar[1].gorunur = False
    assert tikla(170, 170) == "kare" and s.aktif == 1  # gizli şekle tıklanmaz, seçim yerinde kalır
    s.katmanlar[1].gorunur = True
    st = K.Studyo()  # stüdyoda Taşı eskisi gibi seçili katmanı taşır
    assert type(st.s) is K.Sahne
    # SVG: delikli, döndürülmüş, yarı saydam şekiller ekrandakiyle aynı görünür
    a, b = (K.yol_kur(K.sekil_katmani("", "elips", QPointF(0, 0), QPointF(n, n), 4, True, renk).vektor).translated(o, o)
            for n, o in ((300, 0), (100, 100)))
    halka = K.vektor_katmani("delikli", K.yoldan(a.subtracted(b)), "#ff8800", None, 8)  # QtSvg grup saydamlığını bilmez: tek boya
    halka.x, halka.y, halka.aci, halka.opaklik = 900, 560, 20.0, 0.5
    c.katman_ekle(halka)
    im = K.bos(80, 60)
    im.fill(QColor("#123456"))
    im.setPixelColor(0, 0, QColor("red"))
    k = K.Katman("resim", 1100, 80, im)
    k.maske = K.maske_resmi(np.repeat(np.array([[255] * 40 + [0] * 40], np.uint8), 60, 0))
    c.katman_ekle(k)
    eski = K.QFileDialog.getSaveFileName
    K.QFileDialog.getSaveFileName = staticmethod(lambda *a: (str(d / "çizim"), ""))
    try:
        c.e_svg.trigger()
        K.QFileDialog.getSaveFileName = staticmethod(lambda *a: (str(d / "aktar"), "SVG, büyüyünce bozulmaz (*.svg)"))
        c.disa_aktar()
        assert (d / "aktar.svg").read_bytes() == (d / "çizim.svg").read_bytes()
    finally:
        K.QFileDialog.getSaveFileName = eski
    metin = (d / "çizim.svg").read_text("utf-8")
    kok = ElementTree.fromstring(metin)
    ad = "{http://www.w3.org/2000/svg}"
    assert len(kok) == 6 and len(list(kok.iter(ad + "image"))) == 1 and kok[0][0].tag == ad + "rect" and "<text" not in metin
    o = K.bos(1200, 800)
    p = QPainter(o)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    QSvgRenderer(metin.encode()).render(p)
    p.end()
    fark = np.abs(K.dizi(o).astype(int) - K.dizi(K.birlestir(s.katmanlar, 1200, 800))).max(2)
    if cek_klasor:
        (cek_klasor / "cizim.svg").write_text(metin, "utf-8")
        K.birlestir(s.katmanlar, 1200, 800).save(str(cek_klasor / "33_svg_beklenen.png"))
        o.save(str(cek_klasor / "34_svg.png"))
    fark = cv2.erode((fark > 40).astype(np.uint8), np.ones((3, 3), np.uint8))  # 1-2 piksellik kenar yumuşatma farkı sayılmaz
    assert fark.sum() < 20, fark.sum()
    c.kayitli = c.sira
    c.close()


def test_efekt(d, cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    s = st.s
    y, x = np.mgrid[0:400, 0:600]
    zemin = np.dstack([x * 255 / 599, y * 255 / 399, np.full_like(x, 100.0)]).astype(np.uint8)
    st.resimden_ac(K.qimage(zemin), "x")

    def son():
        return K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)
    duz = son()
    assert [b.text().strip() for b in st.katman_dugme if not b.isHidden()] == ["Arka planı sil", "Bir yerini gizle", "Filtre ekle", "Efekt ekle", "Rengini ve ışığını değiştir"]
    for tur in K.efekt.AYARLAR:  # gradyan ve siyah beyaz dışındakiler başlangıçta hiçbir şeyi değiştirmez
        st.ayar_ekle(tur)
        assert st.ayar_panel.isVisible() and not st.karisim.isVisible() and st.secili_ad.text() == f"Seçili: {s.katman().ad}"
        assert tur in ("gradyan", "sb") or np.abs(son() - duz).max() <= 3, tur
        s.grab()
        st.git(-1)
    # siyah beyaz, yalnız seçili alanda; maskesi boyanır
    m = np.zeros((400, 600), np.uint8)
    m[:, :300] = 255
    st.secim_yap(m)
    st.ayar_ekle("renk")
    st.ayar_kutulari["doygunluk"]._yeni(-100)
    a = son()
    assert np.ptp(a[:, 5:290, :3], axis=2).max() <= 2 and np.array_equal(a[:, 310:], duz[:, 310:])
    st._arac("silgi")
    st._firca(boy=100)
    boya(s, [(100, 100), (101, 100)])
    assert np.abs(son()[100, 100] - duz[100, 100]).max() <= 1, "maskede silinen yer eski rengine döner"
    st._arac("firca")
    s.sec(m)
    st.secimden_katman()
    s.sec(None)
    st.resme_cevir()
    st.ayna(True)
    n = len(s.katmanlar)
    K.proje_yaz(d / "a.fdk", s.w, s.h, s.katmanlar)
    w, h, kk = K.proje_oku(d / "a.fdk")
    assert np.abs(K.dizi(K.birlestir(kk, w, h)).astype(int) - son()).max() <= 1
    # yarı saydam zeminde renk alfayı aşmaz
    o = K.bos(50, 50)
    o.fill(QColor(200, 100, 50, 120))
    k = K.Katman("a", 25, 25)
    k.ayar = K.efekt.ayar("isik", 50, 50, {"parlaklik": 60, "kontrast": float("nan")})
    b = K.dizi(K.birlestir([K.Katman("z", 25, 25, o), k], 50, 50))
    assert (b[..., :3].max(2) <= b[..., 3]).all() and b[0, 0, 3] == 120 and k.ayar["kontrast"] == 0
    kanal = K.efekt.ayar("kanal", 1, 1, {"kk": 0, "km": 100})
    p = np.array([[[10, 20, 200, 255]]], np.uint8)
    K.efekt.ayar_uygula(p, kanal, 1.0)
    assert p[0, 0].tolist() == [10, 20, 10, 255]
    st.alta_birlestir()
    assert len(s.katmanlar) == n - 1 and s.katman().im and not s.katman().ayar
    # efekt: gölge ve çizgi katmanın dışında, içi aynı; tuval ile ekran aynı yerde gösterir
    st.resimden_ac(K.qimage(np.full((400, 600, 3), 255, np.uint8)), "y")
    st.katman_ekle(K.sekil_katmani("kare", "dikdortgen", QPointF(200, 100), QPointF(400, 300), 4, True, QColor("#0000ff")))

    def ayarla():
        p = K.QApplication.activeModalWidget()
        p._yaz("kontur", "kalinlik", 10)
        p._yaz("golge", "uzaklik", 40)
        cek(p, "35_efekt_penceresi")
        cek(st, "36_efekt")
        p.accept()
    K.QTimer.singleShot(200, ayarla)
    s.katman().stil = None
    st.efektler()
    a = son()[..., :3]
    assert a[200, 300].tolist() == [255, 0, 0] and a[95, 300].tolist() == [255, 255, 255] and a[318, 330].max() < 190
    assert a[60, 150].tolist() == [255, 255, 255] and s.katman().stil["kontur"]["ac"] and not s.katman().stil["parilti"]["ac"]
    st.git(-1)
    assert s.katman().stil is None
    st.git(1)
    K.proje_yaz(d / "e.fdk", s.w, s.h, s.katmanlar)
    assert K.proje_oku(d / "e.fdk")[2][1].stil == s.katman().stil
    try:
        K.svg(s.katmanlar, s.w, s.h)
        raise AssertionError("efektli SVG sessizce eksik yazılmamalı")
    except ValueError:
        pass
    # çevresine göre doldurma: dokulu zeminde nesne kaybolur
    r = np.random.default_rng(2)
    doku = np.clip(120 + 25 * np.sin(x / 6)[..., None] + r.normal(0, 5, (400, 600, 1)), 0, 255).astype(np.uint8).repeat(3, 2)
    nesneli = doku.copy()
    cv2.rectangle(nesneli, (250, 150), (330, 220), (255, 0, 0), -1)
    st.resimden_ac(K.qimage(nesneli), "z", "f.jpg", {"a": 1})
    m = np.zeros((400, 600), np.uint8)
    m[148:223, 248:333] = 255
    st.secim_yap(m)
    st.secim_icerik()
    a = son()[..., :3]
    assert np.ptp(a, axis=2).max() < 6 and np.abs(a[150:220, 250:330, 0] - doku[150:220, 250:330, 0]).mean() < 20
    assert s.katman().bagli is None
    st.kayitli = st.sira
    st.close()


def test_kirpma(d, cek):
    """Kırpılan katman yalnız tabanın dolu yerinde görünür; sıra, silme, çoğaltma, birleştirme ve dosya bunu korur."""
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    s = st.s

    def son(kk=None):
        return K.dizi(K.birlestir(s.katmanlar if kk is None else kk, s.w, s.h)).astype(int)

    def duz_resim(ad, renk, x=300, y=200, w=600, h=400):
        im = K.bos(w, h)
        im.fill(QColor(renk))
        return K.Katman(ad, x, y, im)

    def durum():
        return [(k.ad, k.kirp) for k in s.katmanlar]
    st.resimden_ac(duz_resim("", "#ffffff").im, "x")
    st.alttakine_kirp()
    assert durum() == [("Fotoğraf", False)] and st.sira == 0 and not st.e_kirp.isChecked(), "en alttaki kırpılmaz"
    st.katman_ekle(K.sekil_katmani("daire", "elips", QPointF(200, 100), QPointF(400, 300), 4, True, QColor("#0000ff")))
    st.katman_ekle(duz_resim("kırmızı", "#ff0000"))
    st.e_kirp.trigger()
    a = son()
    assert a[200, 300].tolist() == [0, 0, 255, 255] and a[200, 100].tolist() == [255] * 4
    kenar = a[105:295, 195:405]
    assert (kenar[..., 2] >= 254).all() and np.abs(kenar[..., 0] - kenar[..., 1]).max() <= 1, "kenardan taban rengi sızmamalı"
    ekrandaki = s.grab().toImage()
    assert ekrandaki.pixelColor(ekran(s, 300, 200) * s.devicePixelRatioF()).name() == "#ff0000"
    assert ekrandaki.pixelColor(ekran(s, 100, 200) * s.devicePixelRatioF()).name() == "#ffffff"
    # yarı saydam taban, karışım, kırpılmış ayar katmanı ve yazı
    s.katmanlar[1].opaklik = 0.5
    assert np.abs(son()[200, 300, :3] - (127, 127, 255)).max() <= 1
    s.katmanlar[1].opaklik, s.katmanlar[2].karisim = 1.0, "Çarp (koyulaştır)"
    assert son()[200, 300, :3].tolist() == [0, 0, 0] and son()[200, 100, :3].tolist() == [255] * 3
    s.katmanlar[2].karisim = "Normal"
    st.ayar_ekle("renk")
    s.katman().ayar["aciklik"] = -100
    assert son()[200, 100, :3].tolist() == [0, 0, 0]
    st.alttakine_kirp()
    assert son()[200, 300, :3].tolist() == [0, 0, 0] and son()[200, 100, :3].tolist() == [255] * 3
    assert [k for _, k in durum()] == [False, False, True, True] and st.e_kirp.isChecked()
    st._oge_degisti(st.liste.item(0))
    assert s.katman().ad == "Ton ve doygunluk" and st.liste.item(0).toolTip() and not st.liste.item(3).toolTip()
    st._bekleyeni_yaz()
    st.yazi_ekle(dict(YAZI, metin="III", renk="#00ff00", boy=300), QPointF(300, 200))
    assert not s.katman().kirp
    st.alttakine_kirp()
    a = son()
    yesil = (a[..., 1] > 250) & (a[..., 0] < 5)
    y, x = np.nonzero(yesil)
    assert len(y) > 500 and (np.hypot(x - 299.5, y - 199.5) < 102).all()
    # taban gölgeli: gölge dışarıda kalır, kırpılanlar gölgenin üstüne taşmaz; kırpılanın efekti de içeride kalır
    s.katmanlar[1].stil = K.efekt.stil({"golge": {"ac": True, "uzaklik": 60, "yumusak": 0, "guc": 100}, "kaplama": {"ac": True}})
    s.katman().stil = K.efekt.stil({"kontur": {"ac": True, "kalinlik": 100, "renk": "#ff00ff"}})
    a = son()
    assert a[310, 360, :3].tolist() == [0, 0, 0] and a[60, 300, :3].tolist() == [255] * 3
    assert a[200, 240, :3].tolist() == [255, 0, 255], "kırpılanın dış çizgisi tabanın içinde ve kaplamasının üstünde"
    st.adim()
    cek(st, "50_kirpma")
    # dosya, eski dosya, SVG, geri alma
    K.proje_yaz(d / "k.fdk", s.w, s.h, s.katmanlar)
    kk = K.proje_oku(d / "k.fdk")[2]
    assert [k.kirp for k in kk] == [False, False, True, True, True] and np.abs(son(kk) - son()).max() <= 1
    with zipfile.ZipFile(d / "k.fdk") as z:
        icerik = {n: z.read(n) for n in z.namelist()}
    b = json.loads(icerik["katmanlar.json"])
    b["katmanlar"][0]["kirp"], b["katmanlar"][2]["kirp"] = True, "evet"
    del b["katmanlar"][3]["kirp"]
    icerik["katmanlar.json"] = json.dumps(b)
    with zipfile.ZipFile(d / "eski.fdk", "w") as z:
        for n, v in icerik.items():
            z.writestr(n, v)
    assert [k.kirp for k in K.proje_oku(d / "eski.fdk")[2]] == [False, False, False, False, True]
    try:
        K.svg([s.katmanlar[0], kk[2]], s.w, s.h)
        raise AssertionError("kırpma SVG'ye sessizce eksik yazılmamalı")
    except ValueError as e:
        assert "kırpılmış" in str(e)
    st.liste.setCurrentRow(2)
    st.alttakine_kirp()
    assert not any(k for _, k in durum()), "serbest kalanın üstündekiler ona kırpılmaz"
    st.git(-1)
    assert [k for _, k in durum()] == [False, False, True, True, True]
    # gizli taban kırpılanları da gizler
    s.katmanlar[1].gorunur = False
    assert (son() == 255).all()

    def kur(ad, aktif):
        """Büyük harf: taban, küçük harf: üstüne kırpılı."""
        s.katmanlar = [duz_resim(x, "#808080") for x in ad]
        for k in s.katmanlar:
            k.kirp = k.ad.islower()
        s.aktif = ad.index(aktif)
        st.adim()

    def sira():
        assert all(k == ad.islower() for ad, k in durum() if ad not in serbest), durum()
        return "".join(ad for ad, _ in durum()), s.katman().ad
    serbest = ""
    for ad, aktif, yon, beklenen in (("ABcdE", "B", 1, "AEBcd"), ("ABcdE", "B", -1, "BcdAE"), ("ABcdE", "E", -1, "AEBcd"),
                                     ("ABcdE", "A", 1, "BcdAE"), ("ABcdE", "c", 1, "ABdcE"), ("ABcdE", "d", -1, "ABdcE"),
                                     ("ABcd", "B", 1, "ABcd"), ("ABcd", "d", 1, "ABcd"), ("Abc", "A", -1, "Abc")):
        kur(ad, aktif)
        st.sirala(yon)
        assert sira() == (beklenen, aktif), (ad, aktif, yon, sira())
    for ad, aktif, yon, beklenen in (("ABcdE", "d", 1, "ABcEd"), ("ABcdE", "c", -1, "AcBdE"), ("Abc", "b", -1, "bAc")):
        serbest = aktif
        kur(ad, aktif)
        st.sirala(yon)
        assert sira() == (beklenen, aktif) and not s.katman().kirp
    serbest = "cd"
    kur("ABcdE", "B")
    st.sil()
    assert sira()[0] == "AcdE" and not any(k for _, k in durum())
    kur("ABcdE", "c")
    st.cogalt()
    assert durum()[2:5] == [("c", True), ("c kopya", True), ("d", True)]
    kur("ABcdE", "B")
    st.yeni_katman()
    assert [k for _, k in durum()] == [False, False, True, True, False, False] and s.aktif == 4
    for aktif in "BE":  # sonucu görüntüyü değiştirecek birleştirme yapılmaz
        kur("ABcdE", aktif)
        st.alta_birlestir()
        assert len(s.katmanlar) == 5
    # alttakiyle birleştirme görüntüyü değiştirmez
    s.katmanlar = [duz_resim("A", "#ffffff"), duz_resim("B", "#0000ff", 200, 200, 200, 200), duz_resim("c", "#ff0000", 250, 200, 200, 100),
                   duz_resim("d", "#00ff00", 300, 250, 100, 200)]
    s.katmanlar[2].kirp = s.katmanlar[3].kirp = True
    maske = np.full((400, 600), 255, np.uint8)
    maske[:, 200:230] = 0
    s.katmanlar[0].maske = K.maske_resmi(maske)
    s.katmanlar[1].maske = K.maske_resmi(np.full((200, 200), 255, np.uint8) * (np.arange(200) < 150).astype(np.uint8))
    s.katmanlar[2].maske = K.maske_resmi(np.full((100, 200), 128, np.uint8))
    s.katmanlar[1].opaklik, s.katmanlar[1].stil = 0.7, K.efekt.stil({"golge": {"ac": True}, "ic_golge": {"ac": True}})
    s.aktif = 2
    st.adim()
    once = son()
    for kalan in ([False, False, True], [False, False]):
        st.alta_birlestir()
        assert np.abs(son() - once).max() <= 2 and [k for _, k in durum()] == kalan
        s.aktif = 2 if len(kalan) == 3 else 1
    # Çizim'den gönderirken tabanı gitmeyen katman başka katmana kırpılmaz
    c, gelen = Cizim(), []
    c.gonderildi.connect(lambda w, h, k: gelen.extend(k))
    sekil = K.sekil_katmani("s", "elips", QPointF(0, 0), QPointF(50, 50), 4, True, QColor("#000000"))
    kk = [duz_resim("A", "#ffffff"), sekil, sekil.kopya(), sekil.kopya()]
    kk[1].kirp = kk[3].kirp = True
    c.belge_ac(600, 400, kk, "y")
    c.gonder()
    assert [k.kirp for k in gelen] == [False, False, True]
    st.kayitli, c.kayitli = st.sira, c.sira
    st.close()
    c.close()


def test_ic_efekt(cek):
    """İç gölge ve renk kaplama saydamlığı değiştirmez; pencere 720 piksellik ekrana sığar."""
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    st.resimden_ac(K.qimage(np.full((400, 600, 3), 255, np.uint8)), "y")

    def son():
        return K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)

    def ayarla():
        p = K.QApplication.activeModalWidget()
        p._yaz("ic_golge", "uzaklik", 28.3)
        p._yaz("ic_golge", "yumusak", 0)
        p._yaz("ic_golge", "guc", 100)
        cek(p, "51_ic_efekt_penceresi")
        boy.append(p.height())
        p.accept()
    boy = []
    K.QTimer.singleShot(200, ayarla)
    st.efektler()
    assert boy[0] <= 640, boy
    a = son()
    # fotoğraf tuvalin kenarında bitiyor: sol ve üst kenar gölgeli, iç ve sağ alt temiz
    assert a[200, 10, :3].tolist() == [0] * 3 and a[10, 300, :3].tolist() == [0] * 3
    assert a[200, 30, :3].tolist() == [255] * 3 and a[395, 595, :3].tolist() == [255] * 3 and (a[..., 3] == 255).all()
    ekrandaki = s.grab().toImage()
    assert ekrandaki.pixelColor(ekran(s, 8, 200) * s.devicePixelRatioF()).name() == "#000000"
    s.katman().olcek = 2  # kenarı tuvalin dışında: gölge içeride görünmemeli
    assert (son() == 255).all()
    s.katman().olcek = 1.0
    # yarı saydam görüntü
    im = K.bos(600, 400)
    im.fill(QColor(200, 100, 50, 120))
    s.katman().im = im
    s.katman().stil = K.efekt.stil({"kaplama": {"ac": True, "renk": "#00ff00", "guc": 50}, "ic_golge": {"ac": True, "guc": 200}})
    b = son()
    assert s.katman().stil["ic_golge"]["guc"] == 100 and (b[..., 3] == 120).all() and (b[..., :3].max(2) <= 120).all()
    s.katman().stil["ic_golge"]["ac"] = False
    assert np.abs(son()[300, 500, :3] - (12, 84, 47)).max() <= 1
    st.kayitli = st.sira
    st.close()


def test_hizli_secim(cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    s = st.s
    r = np.random.default_rng(3)
    y, x = np.mgrid[0:800, 0:1200]
    rgb = np.dstack([90 + x / 20, 130 + y / 20, np.full_like(x, 120)]).astype(np.float32)
    sol, sag = (np.hypot((x - m) / 1.4, y - 400) < 150 for m in (300, 850))
    rgb[sol | sag] = (200, 60, 40)
    rgb[(sol | sag) & (y > 420)] = (60, 40, 150)  # iki renkli nesne: değnek tek tıkla alamaz
    st.resimden_ac(K.qimage(np.clip(rgb + r.normal(0, 8, rgb.shape), 0, 255).astype(np.uint8)), "x")

    def uyum(m):
        return ((s.secim > 127) & m).sum() / ((s.secim > 127) | m).sum()
    st.e_arac["hizli"].trigger()
    assert st.boy.isEnabled()
    st._firca(boy=60)
    boya(s, [(200, 350), (380, 370), (300, 480)])
    assert uyum(sol) > 0.97, uyum(sol)
    boya(s, [(750, 350), (930, 370), (850, 480)], Qt.ShiftModifier)
    assert uyum(sol | sag) > 0.97
    cek(st, "52_hizli_secim")
    boya(s, [(200, 350), (380, 370), (300, 480)], Qt.AltModifier)
    assert uyum(sag) > 0.95
    st.git(-1)
    assert uyum(sol | sag) > 0.97
    st.secim_yap(None)
    boya(s, [(850, 330)])  # tek tıklama da seçer
    assert s.secim is not None and s.secim[330, 850] == 255 and not s.secim[100, 100]
    boya(s, [(-300, 20), (-310, 20)])  # tuvalin dışı: çökmez
    assert s.secim is None
    # düz renk ve bütünüyle saydam tuval: ayıracak bir şey yok, çökmez
    for im in (K.bos(100, 80), K.qimage(np.full((80, 100, 3), 90, np.uint8))):
        v = np.zeros((80, 100), np.uint8)
        v[30:50, 30:60] = 255
        assert K.hizli_sec(im, v)[40, 40] == 255
        assert K.hizli_sec(im, np.full((80, 100), 255, np.uint8)).all()
    # yumuşat, genişlet, daralt
    m = np.zeros((800, 1200), np.uint8)
    m[300:500, 400:700] = 255
    st.secim_yap(m)
    adim = st.sira

    def pencere(genis, yumusak, tamam):
        def f():
            p = K.QApplication.activeModalWidget()
            p.genis._yeni(genis)
            p.yumusak._yeni(yumusak)
            QTest.qWait(300)
            canli.append(s.secim)
            if tamam:
                cek(p, "53_secim_penceresi")
            p.accept() if tamam else p.reject()
        K.QTimer.singleShot(100, f)
        st.secim_duzelt()
    canli = []
    pencere(20, 0, False)
    assert canli[0][400, 385] == 255 and s.secim is m and st.sira == adim
    pencere(20, 0, True)
    assert s.secim[400, 380] == 255 and s.secim[400, 379] == 0 and s.secim[400, 719] == 255 and st.sira == adim + 1
    pencere(-20, 0, True)
    assert abs(int((s.secim > 127).sum()) - 200 * 300) < 500 and s.secim[400, 400] == 255 and s.secim[400, 399] == 0
    pencere(0, 20, True)
    assert 100 < s.secim[400, 400] < 155 and s.secim[400, 550] == 255
    pencere(-150, 0, True)
    assert s.secim is None
    st.git(-1)
    assert s.secim is not None
    st.kayitli = st.sira
    st.close()


def test_sivi_kilavuz_kavis(d, cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.resize(1280, 820)
    st.show()
    s = st.s
    zemin = np.full((400, 600, 3), 255, np.uint8)
    zemin[:, 295:305] = 0  # dikey siyah çizgi
    st.resimden_ac(K.qimage(zemin), "x")

    def siyah(y):
        return np.flatnonzero(K.dizi(s.katmanlar[0].im)[y, :600, 0] < 128).mean()
    st._arac("sivi")
    st._firca(boy=120)
    boya(s, [(300, 200), (310, 200), (340, 200)])
    assert siyah(200) > 320 and abs(siyah(20) - 299.5) < 0.6 and abs(siyah(380) - 299.5) < 0.6
    cek(st, "37_sivi")
    st.git(-1)
    assert abs(siyah(200) - 299.5) < 0.6
    m = np.zeros((400, 600), np.uint8)
    m[:180] = 255
    s.sec(m)
    boya(s, [(300, 200), (340, 200)])
    assert abs(siyah(200) - 299.5) < 0.6  # seçimin dışı oynamaz
    s.sec(None)
    # saydam kenarda renk alfayı aşmaz
    st.katman_ekle(K.sekil_katmani("k", "elips", QPointF(100, 100), QPointF(220, 220), 4, True, QColor("#ff8800")))
    st.resme_cevir()
    boya(s, [(210, 160), (260, 160)])
    a = K.dizi(s.katman().im)
    assert (a[..., :3].max(2) <= a[..., 3]).all() and a[160, 235, 3] > 0
    # kılavuz: merkeze yakın bırakılan katman tam ortaya oturur, Ctrl ile oturmaz
    st.katman_ekle(K.sekil_katmani("k", "dikdortgen", QPointF(50, 50), QPointF(150, 130), 4, True, QColor("#0088ff")))
    st._arac("tasi")
    k, o = s.katman(), s.olcek()
    k.x, k.y = 100, 90

    def tasi(hedef, tus):
        T = s.gorunus()
        for tur, q in ((QEvent.MouseButtonPress, QPointF(k.x, k.y)), (QEvent.MouseMove, hedef)):
            QApplication.sendEvent(s, QMouseEvent(tur, T.map(q), Qt.LeftButton, Qt.LeftButton, tus))
        cek(st, "38_kilavuz")
        gorunen = len(s.kilavuz)
        QApplication.sendEvent(s, QMouseEvent(QEvent.MouseButtonRelease, T.map(hedef), Qt.LeftButton, Qt.NoButton, tus))
        return gorunen
    assert tasi(QPointF(300 + 3 / o, 200 - 3 / o), Qt.NoModifier) == 2 and abs(k.x - 300) < 1e-6 and abs(k.y - 200) < 1e-6 and not s.kilavuz
    assert tasi(QPointF(300 + 3 / o, 200), Qt.ControlModifier) == 0 and abs(k.x - 300 - 3 / o) < 0.6
    # kavisli yazı: orta yukarıda, uçlar aşağıda; dosyada ve SVG'de aynı
    for kavis in (40, -40, 100):
        y = {**YAZI, "metin": "Kavisli yazı", "boy": 40, "kavis": kavis}
        k = K.Katman("y", 300, 200, yazi=y)
        a = K.dizi(K.birlestir([k], 600, 400))[..., 3] > 100
        sut, sat = np.flatnonzero(a.any(0)), np.flatnonzero(a.any(1))
        assert 0 < sut[0] and sut[-1] < 599 and 0 < sat[0] and sat[-1] < 399, "yazı kutudan taşmamalı"
        orta, uc = (np.flatnonzero(a[:, x0:x1].any(1)).mean() for x0, x1 in ((280, 320), (sut[0], sut[0] + 15)))
        assert (orta < uc) == (kavis > 0), kavis
        K.proje_yaz(d / "k.fdk", 600, 400, [k])
        assert K.proje_oku(d / "k.fdk")[2][0].yazi["kavis"] == kavis and "<path" in K.svg([k], 600, 400)
    s.katmanlar[1:] = [K.Katman("y", 300, 200, yazi={**y, "kavis": 45, "kenar": 3, "golge": True, "renk": "#e8a33d"})]
    s.aktif = 1
    st._katman_goster()
    cek(st, "39_kavis")
    st.kayitli = st.sira
    st.close()
    # kalem: çizgiye tıklayınca nokta eklenir, şekil bozulmaz
    c = Cizim()
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.resize(1280, 820)
    c.show()
    c.bos_sayfa(600, 400)
    s = c.s
    c.katman_ekle(K.sekil_katmani("e", "elips", QPointF(200, 100), QPointF(400, 300), 4, True, QColor("#0088ff")))
    c._arac("kalem")
    once, n = K.dizi(K.birlestir(s.katmanlar, 600, 400)).astype(int), len(s.katman().vektor["yollar"][0]["n"])
    kose = 100 * math.sqrt(0.5)
    boya(s, [(300 + kose, 200 - kose)])
    assert len(s.katmanlar) == 2 and len(s.katman().vektor["yollar"][0]["n"]) == n + 1
    assert np.abs(K.dizi(K.birlestir(s.katmanlar, 600, 400)).astype(int) - once).max() < 40
    c.git(-1)
    assert len(s.katman().vektor["yollar"][0]["n"]) == n
    c.kayitli = c.sira
    c.close()


def test_yenilik(d, cek):
    """Yenilikler turu üç bölümü baştan sona gezer; her adım istenen iş yapılınca tamamlanır."""
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(1280, 800)
    w.show()
    w.yenilikler()
    bekle(lambda: w.acik_egitim if hasattr(w, "acik_egitim") else None)

    def gez(p, isler, on):
        e = p.acik_egitim
        for i in range(len(e.adimlar)):
            assert e.i == i
            QTest.qWait(120)
            assert p.rect().contains(e.geometry()), (on, i)
            assert not (e.perde.acik and e.geometry().intersects(e.perde.acik[0])), (on, i, "kutu hedefi kapatıyor")
            if i in isler:
                assert not e.tamam, (on, i, "iş yapılmadan tamamlandı")
                isler[i]()
                bekle(lambda: e.tamam)
            cek(p, f"4{on}_{i}")
            e.ileri.click()
    gez(w, {1: lambda: w.maske_bul("Gökyüzü"), 2: lambda: w.maske_kaydirici["pozlama"]._yeni(-1),
            3: lambda: (w.nesne_sec(), w._nesne_tikla((0.5, 0.45), True)),
            4: lambda: QTest.mouseClick(w.tekerler["golge"], Qt.LeftButton, pos=QPoint(50, 60)),
            6: lambda: w.kaydiricilar["bozulma"]._yeni(20)}, 1)
    bekle(lambda: w.studyo and getattr(w.studyo, "acik_egitim", None))
    st = w.studyo

    def efektle():
        st.yazi_ekle(dict(YAZI, metin="Tayf"), QPointF(600, 500))
        st.s.katman().stil = K.efekt.stil({"golge": {"ac": True}})
        st.adim()

    def kirp():
        st.liste.setCurrentRow(1)
        st.e_kirp.trigger()
    gez(st, {1: lambda: st.ayar_ekle("renk"), 2: lambda: st.ayar_kutulari["doygunluk"]._yeni(-40), 3: efektle,
             4: kirp, 5: lambda: st._arac("sivi")}, 2)
    bekle(lambda: w.cizim and getattr(w.cizim, "acik_egitim", None))
    c = w.cizim

    def nokta():
        k = c.s.katman()
        r = k.boyut()[0] / 2 - 1
        boya(c.s, [(k.x + r * math.cos(0.7), k.y - r * math.sin(0.7))])
    gez(c, {1: nokta, 2: lambda: c.yazi_ekle(dict(YAZI, metin="Kavis", kavis=40), QPointF(500, 200)),
            3: lambda: c.ikon_ekle("Yıldız"), 6: c.hepsini_sec}, 3)
    assert not w.acik_egitim and not st.acik_egitim and not c.acik_egitim
    st.kayitli, c.kayitli = st.sira, c.sira
    w.close()


def test_kutuphane(d, cek):
    import dosya
    import kutuphane
    alt = d / "k" / "Tatil"
    alt.mkdir(parents=True)
    for i, y in enumerate((d / "k" / "kedi.jpg", d / "k" / "IŞIK.png", alt / "deniz.jpg")):
        cv2.imwrite(str(d / "g.jpg"), np.full((60, 90, 3), 60 * i + 40, np.uint8))
        y.write_bytes((d / "g.jpg").read_bytes())
    dosya.json_yaz(dosya.ayar_yolu(alt / "deniz.jpg"), {"yildiz": 4, "bayrak": 1, "renk_etiketi": 3, "etiket": ["yaz", 5, " "], "pozlama": 1.5})
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    w.konum_ac(d / "k" / "kedi.jpg")
    bekle(lambda: w.foto)
    w.kutuphane_ac()
    k = w.kutuphane
    k.klasor_ekle(d / "k")
    bekle(lambda: len(k.ogeler) == 3)

    def gorunen():
        return sorted(y.name for y, o in k.ogeler.items() if not o.isHidden())
    bekle(lambda: all(o.data(kutuphane.RESIM) for o in k.ogeler.values()))
    cek(k, "40_kutuphane")
    for ara, beklenen in (("ışık", ["IŞIK.png"]), ("isik", ["IŞIK.png"] * 0), ("tatil", ["deniz.jpg"]), ("YAZ den", ["deniz.jpg"]), ("yok", [])):
        k.ara.setText(ara)
        assert gorunen() == beklenen, ara
    k.ara.clear()
    k.yildiz.setCurrentIndex(4)
    assert gorunen() == ["deniz.jpg"]
    k.yildiz.setCurrentIndex(0)
    for i, beklenen in ((1, ["deniz.jpg"]), (3, []), (2, ["IŞIK.png", "deniz.jpg", "kedi.jpg"]), (6, ["deniz.jpg"]), (4, [])):
        k.isaret.setCurrentIndex(i)
        assert gorunen() == beklenen, kutuphane.ISARETLER[i]
    k.isaret.setCurrentIndex(0)
    assert k.ogeler[alt / "deniz.jpg"].text() == "✓★★★★ deniz.jpg"
    # etiket: açık fotoğrafa ve diskteki diğerine; öteki ayarlar bozulmaz
    k.etiketle([k.ogeler[d / "k" / "kedi.jpg"], k.ogeler[alt / "deniz.jpg"]], [], ["aile"])
    assert w.p["etiket"] == ["aile"] and dosya.ozet_oku(d / "k" / "kedi.jpg") == (0, ["aile"])
    assert dosya.ozet_oku(alt / "deniz.jpg") == (4, ["yaz", "aile"]) and dosya.ayar_oku(alt / "deniz.jpg")[0]["pozlama"] == 1.5
    w.sifirla()
    assert w.p["etiket"] == ["aile"]
    k.liste.itemActivated.emit(k.ogeler[alt / "deniz.jpg"])
    bekle(lambda: w.yol == alt / "deniz.jpg")
    assert w.p["etiket"] == ["yaz", "aile"]
    k.klasor.setCurrentIndex(1)
    k._klasor_cikar()
    bekle(lambda: not k.ogeler)
    assert (alt / "deniz.jpg").exists() and json.loads(k.kayit.read_text())["klasorler"] == []
    w.close()


def test_ortak_proje(d, cek):
    """Fotoğrafın ayarı değişince stüdyodaki katman yenilenir; ara kayıt çökmeden sonra geri gelir."""
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    yol = d / "g.png"
    cv2.imwrite(str(yol), np.full((300, 400, 3), 90, np.uint8))
    w.konum_ac(yol)
    bekle(lambda: w.foto and w.yol == yol)
    w.studyoya_gonder()
    bekle(lambda: w.studyo and w.studyo.s.w)
    st = w.studyo
    s = st.s
    s.katman().maske = K.maske_resmi(np.full((300, 400), 200, np.uint8))
    st.yazi_ekle(dict(YAZI, metin="A"), QPointF(100, 100))
    yazi, once = s.katmanlar[1], s.katmanlar[0].im.pixelColor(300, 200).red()
    w.p["pozlama"] = 1.0
    w.bolume_git(1)
    bekle(lambda: s.katmanlar[0].im.pixelColor(300, 200).red() > once + 20)
    assert len(s.katmanlar) == 2 and s.katmanlar[1] is yazi and s.katmanlar[0].maske and st.sira != st.kayitli
    adim = st.sira
    w.bolume_git(1)  # değişiklik yoksa yeniden hesaplanmaz
    QTest.qWait(300)
    assert st.sira == adim
    # proje dosyasında bağ korunur
    K.proje_yaz(d / "o.fdk", s.w, s.h, s.katmanlar)
    st.belge_ac(*K.proje_oku(d / "o.fdk"), "o.fdk", None, str(d / "o.fdk"))
    assert s.katmanlar[0].bagli["ayar"] == w._ayarlar()
    w.p["pozlama"] = -1.0
    w.bolume_git(1)
    bekle(lambda: s.katmanlar[0].im.pixelColor(300, 200).red() < once - 10)
    assert st.sira == st.kayitli  # yalnız fotoğraf yenilendiyse kaydedilmemiş iş sayılmaz
    # kırpma değişti, maske uymuyor: iş bozulmaz
    im = s.katmanlar[0].im
    w.p["kirp"]["kutu"] = [0, 0, 0.5, 1]
    w.bolume_git(1)
    bekle(lambda: "maskesi" in st.bildirim.yazi.text() or "Kırpma" in st.bildirim.yazi.text())
    assert s.katmanlar[0].im is im
    st.kayitli = st.sira
    w.close()
    # kurtarma
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.kurtarma_baslat()
    try:
        w.bolume_git(1)  # ara kaydın yeri modül ilk açılınca belli olur
        ikinci = uygulama.Pencere()
        eski = K.Studyo.kurtarma
        K.Studyo.kurtarma = None
        ikinci.kurtarma_baslat()
        assert K.Studyo.kurtarma is None, "ikinci açılan Tayf ilkinin ara kaydına dokunmamalı"
        ikinci.close()
        K.Studyo.kurtarma = eski
        st = w.studyo
        st.resimden_ac(K.qimage(np.full((100, 100, 3), 50, np.uint8)), "k")
        st.kurtarma_yaz()
        QTest.qWait(200)
        assert not eski.exists()  # kaydedilmemiş iş yok
        st.ayar_ekle("isik")
        st.kurtarma_yaz()
        bekle(eski.exists)
        st.kurtar()
        assert len(st.s.katmanlar) == 2 and st.s.katmanlar[1].ayar and st.sira != st.kayitli
        st.kayitli = st.sira
        w.close()
        assert not eski.exists(), "düzgün kapanınca ara kayıt kalmamalı"
        # dosyayla açılan modül ara kayıttan önce kurulur; eskiden orada ara kayıt hiç çalışmıyordu
        K.Studyo.kurtarma = None
        w = uygulama.Pencere()
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.bolume_git(1)
        st = w.studyo
        st.resimden_ac(K.qimage(np.full((100, 100, 3), 50, np.uint8)), "k")
        st.ayar_ekle("isik")
        eski.write_bytes(b"kalan")
        sorulan, soru = [], uygulama.QMessageBox.question
        uygulama.QMessageBox.question = lambda *_: sorulan.append((st.kurtar_isci, eski.read_bytes())) or uygulama.QMessageBox.No
        try:
            w.kurtarma_baslat()
        finally:
            uygulama.QMessageBox.question = soru
        assert sorulan == [(None, b"kalan")] and not eski.exists(), "cevap gelmeden kalan işe dokunulmamalı"
        assert st.kurtarma_saat.isActive()
        st.kurtarma_yaz()
        bekle(eski.exists)
        st.kayitli = st.sira
        w.close()
    finally:
        K.Studyo.kurtarma = Cizim.kurtarma = Sayfa.kurtarma = None


def test_bolumler(d, cek):
    """Bölümler ayrı: araçlar karışmaz, geçişte iş kaybolmaz, çizim stüdyodaki fotoğrafın üstüne gider."""
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    w.bolume_git(2)
    c = w.cizim
    assert c.s.w == 1920 and set(c.e_arac) == {*K.CIZIM_ARACLARI, "vfirca"} and c.s.arac == "tasi"
    assert not c.maske_ekle_d.isVisible() and not c.arka_sil_d.isVisible() and not c.boy.isVisible()
    assert c.isVisible() and not w.isVisible(), "ekranda yalnız seçilen modül durur"
    c.gonder()  # boş sayfada gönderecek bir şey yok
    assert w.studyo is None
    c.s.renk = QColor("#0000ff")
    c.katman_ekle(K.sekil_katmani("kare", "dikdortgen", QPointF(860, 440), QPointF(1060, 640), 4, True, QColor("#0000ff")))
    cek(c, "31_cizim")
    # fotoğraf açık, stüdyo boş: önce fotoğraf gelir, şekil onun ortasına konur
    yol = d / "f.png"
    cv2.imwrite(str(yol), np.full((600, 600, 3), 200, np.uint8))
    w.konum_ac(yol)
    bekle(lambda: w.foto and w.yol == yol)
    c.e_gonder.trigger()
    bekle(lambda: w.studyo and len(w.studyo.s.katmanlar) == 2)
    st = w.studyo
    assert "kalem" not in st.e_arac and "firca" in st.e_arac and not st.maske_ekle_d.isVisible()  # gelen şekle maske eklenmez
    st.liste.setCurrentRow(1)
    assert st.s.katman().im and st.maske_ekle_d.isVisible() and st.arka_sil_d.isVisible()
    st.liste.setCurrentRow(0)

    def renk(x, y):
        return K.birlestir(st.s.katmanlar, st.s.w, st.s.h).pixelColor(x, y).getRgb()[:3]
    assert renk(300, 300) == (0, 0, 255) and renk(300, 335) == (200, 200, 200) and st.s.katman().vektor
    cek(st, "32_studyoda_cizim")
    # stüdyoda iş varken gönderilen üstüne eklenir; tek adımda geri alınır, çizimdeki aslı değişmez
    c.gonder()
    assert len(st.s.katmanlar) == 3 and len(c.s.katmanlar) == 2 and c.s.katman().olcek == 1
    st.git(-1)
    assert len(st.s.katmanlar) == 2
    once, cizim = list(st.s.katmanlar), list(c.s.katmanlar)
    for i in (2, 0, 1, 0, 2):
        w.bolume_git(-1)
        assert w.menu.isVisible() and not any(p.isVisible() for p in (w, st, c))
        w.menu.kartlar[i].click()
        assert [p.isVisible() for p in (w.menu, w, st, c)] == [False, i == 0, i == 1, i == 2]
    assert all(a is b for a, b in zip(once + cizim, st.s.katmanlar + c.s.katmanlar))
    c.egitim()
    e = c.acik_egitim
    c._arac("kalem")
    e.git(1)
    for p in ((200, 200), (400, 200), (300, 400), (200, 200)):
        assert not e.tamam
        QTest.mouseClick(c.s, Qt.LeftButton, pos=c.s.gorunus().map(QPointF(*p)).toPoint())
        e._yokla()
    assert e.tamam
    for i in range(2, 5):
        e.git(i)
        assert c.rect().contains(e.geometry())
    e.kapat()
    st.kayitli, c.kayitli = st.sira, c.sira
    w.close()
    assert not c.isVisible() and not st.isVisible()


def test_dar_pencere(cek):
    """Dışa aktar düğmesi dar pencerede de görünür, pencere genişleyince yazılar geri gelir."""
    for ad, w in (("ana", uygulama.Pencere()), ("studyo", K.Studyo()), ("cizim", Cizim()), ("sayfa", Sayfa())):
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.setWindowState(Qt.WindowNoState)
        w.show()
        for g in (1000, 800, 1000):
            w.resize(g, 700)
            QTest.qWait(50)
            assert w.width() == g and w.ust_ana.isVisible(), (ad, g)
            if g == 800:
                cek(w, f"28_dar_{ad}")
                assert w.ust_cubuk.toolButtonStyle() == Qt.ToolButtonIconOnly or w._cubuk_genis <= 800
        w.resize(1300, 700)
        QTest.qWait(50)
        assert w.ust_cubuk.toolButtonStyle() == Qt.ToolButtonTextBesideIcon or w.width() < 1110, (ad, w.width())
        w.close()


def test_secenek_seridi():
    """Araç ayarları üst şeritte: araç değişince katman listesi ve tuval yerinden oynamaz, pencere büyümez."""
    for ad, w in (("ulgen", K.Studyo()), ("tulpar", Cizim()), ("ulukayin", Sayfa())):
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.setWindowState(Qt.WindowNoState)
        w.show()
        if not w.s.w:
            w.resimden_ac(K.qimage(np.full((300, 400, 3), 255, np.uint8)), "x")
        w.resize(1000, 700)
        QTest.qWait(60)  # üst çubuk simgeye geçsin, yer ondan sonra ölçülür
        yerler = set()
        for k in w.e_arac:
            w._arac(k)
            QTest.qWait(20)
            assert w.width() == 1000 and w.secenek.isVisible() and w.arac_ic.parentWidget().isVisible(), (ad, k)
            assert w.secenek.isAncestorOf(w.boy) and not w.panel.isAncestorOf(w.renk) and w.renk.isVisible() == (k not in ("tasi", "silgi", "leke", "klon", "sivi", "isikfirca")), (ad, k)
            yerler.add((w.liste.mapTo(w, w.liste.rect().topLeft()).y(), w.s.height()))
        assert len(yerler) == 1, (ad, yerler)
        w.kayitli = w.sira
        w.close()


def test_perspektif(d, cek):
    """Köşesinden çekilen katman o noktalara oturur; kaydet-aç, geri al, boyama, yazı ve şekil perspektifte de tutar."""
    def karo(n, *noktalar):
        return all((a - QPointF(*b)).manhattanLength() < 0.05 for a, b in zip(n, noktalar))
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    a = np.zeros((200, 300, 3), np.uint8)
    a[:100, :150], a[:100, 150:], a[100:, 150:], a[100:, :150] = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)
    st.belge_ac(800, 600, [K.Katman("Zemin", 400, 300, K.qimage(np.full((600, 800, 3), 255, np.uint8))), K.Katman("Tasarım", 400, 300, K.qimage(a))], "x")
    s, k = st.s, st.s.katman()
    duz = K.birlestir(s.katmanlar, 800, 600)
    # Ctrl ile yalnız tutulan köşe gelir, öteki üçü yerinde kalır
    assert not st.e_pers_sil.isEnabled()
    boya(s, [(550, 200), (600, 160), (650, 120)], Qt.ControlModifier)
    x, y = (k.koseler()[1] - QPointF(650, 120)).x(), (k.koseler()[1] - QPointF(650, 120)).y()
    assert abs(x) < 3 and abs(y) < 3 and karo([k.koseler()[i] for i in (0, 2, 3)], (250, 200), (550, 400), (250, 400)), k.koseler()
    assert st.e_pers_sil.isEnabled() and st.sira == 1
    # kip açıkken Ctrl gerekmez; içe göçen köşe kabul edilmez
    st.e_kose.trigger()
    assert s.kose_kipi and st.kose_ac.isChecked()
    boya(s, [(250, 200), (400, 330), (540, 390)])
    n = k.koseler()
    assert all((b.x() - a.x()) * (c.y() - b.y()) - (b.y() - a.y()) * (c.x() - b.x()) > 0 for a, b, c in zip(n, n[1:] + n[:1], n[2:] + n[:2]))
    st.git(-1)
    assert k is not s.katman() and karo(s.katman().koseler()[:1], (250, 200))
    k = s.katman()
    hedef = [QPointF(200, 150), QPointF(620, 80), QPointF(560, 500), QPointF(240, 420)]
    assert k.koselere_oturt(hedef) and karo(k.koseler(), *((q.x(), q.y()) for q in hedef))
    assert not k.koselere_oturt([hedef[1], hedef[0], hedef[3], hedef[2]]) and karo(k.koseler()[:1], (200, 150)), "ters dönen dörtgen olmaz"
    st.adim()
    im = K.birlestir(s.katmanlar, 800, 600)
    for q, renk in (((215, 165), "#ff0000"), ((600, 100), "#00ff00"), ((550, 480), "#0000ff"), ((250, 405), "#ffff00"), ((190, 150), "#ffffff"), ((640, 80), "#ffffff")):
        assert im.pixelColor(*q).name() == renk, (q, im.pixelColor(*q).name())
    orta = k.matris().map(QPointF(150, 100))
    assert abs(orta.x() - k.x) < 1e-6 and abs(orta.y() - k.y) < 1e-6, "katmanın yeri ortasıdır"
    cek(st, "perspektif")
    # kaydet, aç
    K.proje_yaz(d / "p.fdk", 800, 600, s.katmanlar)
    L = K.proje_oku(d / "p.fdk")[2]
    assert K.birlestir(L, 800, 600) == im and L[0].pers is None
    assert "data:image/png" in K.svg([L[1]], 800, 600)
    # seçim ve fırça perspektifte de imlecin altına düşer
    m = np.zeros((600, 800), np.uint8)
    m[90:120, 580:610] = 255
    yy, xx = np.nonzero(k.yerel(m) > 127)
    assert (xx > 260).all() and (yy < 40).all() and len(yy)
    st._arac("firca")
    st._renk_yaz(QColor("#000000"))
    st._firca(boy=30, yumusak=0)
    boya(s, [(420, 300), (424, 302)])
    im = K.birlestir(s.katmanlar, 800, 600)
    assert im.pixelColor(422, 301).name() == "#000000" and im.pixelColor(250, 300).name() != "#000000"
    # ekrandaki hazır görüntü baştan çizilenle aynı
    s.repaint()
    hazir = QImage(s.birlesim.im)
    s.birlesim.birak()
    s.repaint()
    fark = np.abs(K.dizi(hazir)[..., :3].astype(int) - K.dizi(s.birlesim.im)[..., :3])
    assert fark.max() <= 24 and (fark > 2).mean() < 0.01, fark.max()
    # sıfırlayınca eğim gider
    st._arac("tasi")
    st.perspektif_sifirla()
    assert k.pers is None and not st.e_pers_sil.isEnabled()
    # yazı uzayınca, şeklin kutusu değişince düzlemi değişmez
    y = K.Katman("y", 400, 300, yazi=dict(YAZI))
    w, h = y.boyut()
    assert y.koselere_oturt([QPointF(200, 200), QPointF(600, 100), QPointF(600, 500), QPointF(200, 400)])
    egim = y.pers
    y.yazi["metin"] *= 40
    assert y.pers == egim and all(0 < abs(q.x()) < 1e6 for q in y.koseler())
    v = K.sekil_katmani("v", "dikdortgen", QPointF(300, 200), QPointF(500, 400), 4, True, QColor("#123456"))
    assert v.koselere_oturt([QPointF(250, 200), QPointF(600, 100), QPointF(550, 500), QPointF(260, 400)])
    once = v.matris().map(QPointF(*v.vektor["yollar"][0]["n"][0][:2]))
    v.vektor["yollar"][0]["n"][2][0] += 50
    v.oturt()
    assert (once - v.matris().map(QPointF(*v.vektor["yollar"][0]["n"][0][:2]))).manhattanLength() < 1e-6
    for x in (y, v):
        assert K.dizi(K.birlestir([x], 800, 600))[..., 3].any()
    assert duz.pixelColor(260, 210).name() == "#ff0000"
    st.kayitli = st.sira
    st.close()


def test_arkaplan(d, cek):
    test_gizli_kenar()
    if not arkaplan.MODEL.exists():
        print("  atlandı: arka plan modeli yok")
        return
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    y, x = np.mgrid[0:900, 0:1301].astype(np.float32)  # 1301: satır sonunda dolgu olsun
    im = np.dstack([90 + y / 12, 130 + y / 15, 160 + x / 25])
    r2 = ((x - 500) ** 2 + (y - 450) ** 2) / 250 ** 2  # ışık alan kırmızı top
    isik = np.clip(np.sqrt(np.clip(1 - r2, 0, 1)) * 0.6 + 0.35 - (x - 500 + y - 450) / 1600, 0, 1)
    im[r2 < 1] = (isik[..., None] * (230, 50, 40))[r2 < 1]
    st.resimden_ac(K.qimage(im.astype(np.uint8)), "top")
    k, ilk = s.katman(), K.dizi(s.katman().im).copy()
    b = time.perf_counter()
    st.arka_sil_d.click()
    print(f"  arka plan silme {time.perf_counter() - b:.1f} sn")
    m = K.dizi(k.maske)[:, :1301]
    assert m.shape == (900, 1301) and m[r2 < 0.9].mean() > 245 and m[r2 > 1.15].mean() < 5
    assert np.array_equal(K.dizi(k.im), ilk), "pikseller silinmemeli"
    cek(st, "26_arka_plan")
    st.resim_yaz(str(d / "top.png"))
    a = np.array(Image.open(d / "top.png"))
    assert a.shape[2] == 4 and a[450, 500, 3] > 245 and a[30, 1250, 3] == 0
    istenen = []
    gercek = K.QFileDialog.getSaveFileName
    K.QFileDialog.getSaveFileName = lambda *x: istenen.append(x) or ("", "")
    st.disa_aktar()
    assert istenen[0][2].endswith(".png") and istenen[0][3].startswith("PNG")
    st.git(-1)
    assert not s.katman().maske
    st.disa_aktar()
    assert istenen[1][2].endswith(".jpg") and istenen[1][3].startswith("JPEG")
    K.QFileDialog.getSaveFileName = gercek
    # konu yok: haber verir, maske eklemez
    haber, gercek = [], K.QMessageBox.information
    K.QMessageBox.information = lambda *x: haber.append(x)
    st.katman_ekle(K.Katman("düz", 200, 200, K.qimage(np.full((400, 400, 3), 120, np.uint8))))
    st.arka_plan_sil()
    assert len(haber) == 1 and not s.katman().maske
    K.QMessageBox.information = gercek
    st.kayitli = st.sira
    st.close()


def test_tiklanan_sekil():
    """Şekil aracıyla basıp sürüklemeden beklemek çökertmez, boş katman da bırakmaz; çizim sırasındaki hata tek pencere açar."""
    st, hatalar, eski, eski_kutu = K.Studyo(), [], sys.excepthook, QMessageBox.critical
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    st.resimden_ac(K.qimage(np.full((400, 600, 3), 255, np.uint8)), "x")
    st._arac("sekil")
    sys.excepthook = lambda *a: hatalar.append(a[1])
    try:
        for i in range(st.sekil_tur.count()):
            st.sekil_tur.setCurrentIndex(i)
            n = len(st.s.katmanlar)
            q = ekran(st.s, 100, 100)
            QTest.mousePress(st.s, Qt.LeftButton, Qt.NoModifier, q)
            st.s.grab()
            QTest.mouseRelease(st.s, Qt.LeftButton, Qt.NoModifier, q)
            st.s.grab()
            assert not hatalar and len(st.s.katmanlar) == n, (st.sekil_tur.currentText(), hatalar)
        pencereler = []
        QMessageBox.critical = lambda *a: pencereler.append(a)
        for _ in range(3):
            uygulama.hata_goster(ValueError, ValueError("deneme"), None)
        assert not pencereler
        bekle(lambda: pencereler)
        assert len(pencereler) == 1 and not uygulama.hata_goster.acik
    finally:
        sys.excepthook, QMessageBox.critical = eski, eski_kutu
    st.kayitli = st.sira
    st.close()


def test_sekil_yazi(d, cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    s = st.s
    st.resimden_ac(K.qimage(np.full((800, 1200, 3), 255, np.uint8)), "x")
    st._renk_yaz(QColor("#0000ff"))
    st._arac("sekil")
    assert st.kalinlik.isVisible() and not st.boy.isVisible()

    def renk(x, y):
        return K.birlestir(s.katmanlar, s.w, s.h).pixelColor(x, y).getRgb()[:3]
    MAVI, BEYAZ = (0, 0, 255), (255, 255, 255)
    st.kalinlik._yeni(10)
    boya(s, [(100, 100), (300, 100)])  # ok
    k = s.katman()
    assert k.ad == "Ok" and renk(150, 100) == MAVI and renk(270, 109) == MAVI and renk(150, 109) == BEYAZ
    assert k.boyut()[0] < 260 and k.boyut()[1] < 60, "şekil yalnız kendi boyunda olmalı"
    st.sekil_tur.setCurrentIndex(st.sekil_tur.findData("dikdortgen"))
    boya(s, [(400, 100), (600, 200)])
    assert renk(400, 150) == MAVI and renk(500, 150) == BEYAZ
    st.dolu.setChecked(True)
    st.sekil_tur.setCurrentIndex(st.sekil_tur.findData("elips"))
    boya(s, [(700, 100), (900, 300)])
    assert renk(800, 200) == MAVI and renk(705, 105) == BEYAZ
    n = len(s.katmanlar)
    boya(s, [(500, 500)])  # sürüklemeden tıklama şekil çizmez
    assert len(s.katmanlar) == n and s.sekil is None
    st.git(-1)
    assert len(s.katmanlar) == n - 1
    # yazı: kenar ve gölge; eski yazı aynı kalır
    st.yazi_ekle(dict(YAZI, metin="Ağ\nIŞIK"), QPointF(600, 550))
    k = s.katman()
    duz = K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)
    genis = k.boyut()
    k.yazi.update(kenar=8, kenar_renk="#ff0000", golge=True)
    k.degisti()
    st.adim()
    ef = K.dizi(K.birlestir(s.katmanlar, s.w, s.h)).astype(int)
    sari, kirmizi = np.abs(ef[..., :3] - (0, 204, 255)).max(2) < 8, np.abs(ef[..., :3] - (0, 0, 255)).max(2) < 8
    eski = np.abs(duz[..., :3] - (0, 204, 255)).max(2) < 8
    assert k.boyut()[0] > genis[0] and kirmizi.sum() > 3000 and (sari & eski).sum() > 0.93 * eski.sum(), "yazı yerinden oynamamalı"
    golge = (np.ptp(ef[..., :3], axis=2) < 3) & (ef[..., 0] < 235)
    assert golge.sum() > 1000
    cek(st, "18_sekil_yazi")
    # yarı saydam katmanda kenar yazının altından görünmez: tek renk soluklaşır
    k.opaklik = 0.5
    y, x = np.argwhere(cv2.erode((sari & eski).astype(np.uint8), np.ones((5, 5))))[0]
    assert np.abs(np.subtract(renk(int(x), int(y)), (255, 230, 128))).max() < 6
    k.opaklik = 1.0
    K.proje_yaz(d / "y.fdk", s.w, s.h, s.katmanlar)
    w, h, kk = K.proje_oku(d / "y.fdk")
    assert kk[-1].yazi == {**k.yazi, "kavis": 0, "harf": 0} and np.abs(K.dizi(K.birlestir(kk, w, h)).astype(int) - ef).max() <= 1
    # önceki sürümün projesi (yeni alanlar yok) olduğu gibi açılır
    with zipfile.ZipFile(d / "eski.fdk", "w") as z:
        ort = {"x": 50, "y": 50, "gorunur": True, "opaklik": 1.0, "karisim": "Normal", "olcek": 1.0, "aci": 0.0}
        z.writestr("katmanlar.json", json.dumps({"w": 100, "h": 100, "katmanlar": [
            {"ad": "a", "yazi": None, **ort}, {"ad": "b", "yazi": dict(YAZI, boy=20), **ort}]}))
        z.writestr("0.png", cv2.imencode(".png", np.full((100, 100, 4), 255, np.uint8))[1].tobytes())
    _, _, kk = K.proje_oku(d / "eski.fdk")
    assert kk[0].maske is None and kk[1]._pay() == 0
    st.VERI = d / "yazi_veri"
    p = K.YaziPenceresi(st, YAZI)
    assert {**p.deger(), "metin": YAZI["metin"]} == {**YAZI, "kenar": 0, "kenar_renk": "#000000", "golge": False, "kavis": 0, "harf": 0}
    cek(p, "19_yazi_penceresi")
    # kullanıcının yazı tipi: listede olmayan aile eklenince seçilir, kopyası sonraki açılışta da yüklenir; bozuk dosya eklenmez
    ttf, bozuk, kutu = d / "Regular.ttf", d / "bozuk.ttf", (K.QFileDialog.getOpenFileNames, K.QMessageBox.warning)
    b = (tema.YAZI_TIPI / "BebasNeue-Regular.ttf").read_bytes()
    ttf.write_bytes(b.replace("Bebas Neue".encode("utf-16-be"), "Tayf Deney".encode("utf-16-be")).replace(b"Bebas Neue", b"Tayf Deney"))
    bozuk.write_bytes(b"yazi tipi degil")
    uyari = []
    K.QFileDialog.getOpenFileNames, K.QMessageBox.warning = lambda *a: ([str(ttf), str(bozuk)], ""), lambda *a: uyari.append(a[2])
    try:
        assert "Tayf Deney" not in QFontDatabase().families()
        next(x for x in p.findChildren(K.QPushButton) if x.text() == "Yazı tipi ekle...").click()
        ttf.write_bytes(b)  # başka aile, aynı dosya adı
        p._yazi_tipi_ekle()
        assert p.deger()["font"] == "Bebas Neue"
    finally:
        K.QFileDialog.getOpenFileNames, K.QMessageBox.warning = kutu
    p.font_.setCurrentFont(QFont("Tayf Deney"))
    assert p.deger()["font"] == "Tayf Deney" and len(uyari) == 2 and "bozuk.ttf" in uyari[0]
    assert len(list(tema.yazi_tipi_klasoru(st.VERI).iterdir())) == 2
    QFontDatabase.removeAllApplicationFonts()
    assert "Tayf Deney" not in QFontDatabase().families()
    tema.yazi_tiplerini_yukle(st.VERI)
    assert {"Tayf Deney", *tema.HAZIR_YAZI} <= set(QFontDatabase().families())
    st.kayitli = st.sira
    st.close()


def egitim_dar(cek):
    test_egitim(cek, (1024, 740))


def test_egitim(cek, boy=None):
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.setWindowState(Qt.WindowNoState)
    w.show()
    if boy:
        w.resize(*boy)
    w.egitim()
    bekle(lambda: getattr(w, "acik_egitim", None) and w.tuval.resim)
    e = w.acik_egitim
    yap = {1: lambda: w.tuval.yakinlas(1), 2: lambda: w.kaydiricilar["pozlama"].cubuk.setValue(16),
           3: lambda: w.kaydiricilar["golge"].cubuk.setValue(35), 5: lambda: w.kaydiricilar["sicaklik"].cubuk.setValue(20),
           6: w.e_arac["kirp"].trigger,
           7: lambda: QTest.mouseClick(w.tuval, Qt.LeftButton, pos=w.tuval.ekrana([980 / 2400, 190 / 2400]).toPoint()),
           8: w.maske_dugme["dairesel"].click,
           9: lambda: w.maske_kaydirici["pozlama"].cubuk.setValue(20), 10: w.e_bolme.trigger}
    for i in range(len(e.adimlar)):
        assert e.i == i
        QTest.qWait(250)
        if i in yap:
            assert not e.tamam, i
            yap[i]()
            bekle(lambda: e.tamam)
        tam = w.rect().contains(e.geometry())
        ortusme = e.perde.acik and e.geometry().intersects(e.perde.acik[0]) and i not in (1, 7)
        assert tam and not ortusme, (i, e.geometry(), e.perde.acik[:1])
        if i in (2, 6, 7, 9, 12):
            cek(w, f"8_egitim{i}")
        e.ileri.click()
    assert w.acik_egitim is None
    # düzenlenmiş fotoğraf stüdyoya gider, orada eğitim açılır
    w.studyoya_gonder()
    bekle(lambda: w.studyo and w.studyo.s.w)
    st = w.studyo
    assert st.s.katmanlar[0].im.width() == 2400
    st.egitim()
    e = st.acik_egitim
    e.git(2)
    st._arac("leke")
    st._firca(boy=60)
    boya(st.s, [(980, 190)])
    bekle(lambda: e.tamam)
    cek(st, "9_studyo_egitim")
    while st.acik_egitim:
        e.ileri.click()
    # bölüm geçişi: stüdyodaki iş yerinde kalır, sorusuz döner
    st.menu_d.click()
    assert w.menu.isVisible() and not st.isVisible()
    once, adim = st.s.katmanlar[0], st.sira
    assert st.sira != st.kayitli
    st.bildirim.hide()
    w.bolume_git(1)
    QTest.qWait(400)
    assert st.s.katmanlar[0] is once and st.sira == adim and st.bildirim.isHidden()
    w.p["pozlama"] = 1.0
    w.bolume_git(1)
    assert st.s.katmanlar[0] is once and "sonradan değişti" in st.bildirim.yazi.text()
    # Ayzıt'ta başka fotoğraf açıkken Ülgen kendi işiyle açılır; yeni fotoğraf ancak gönderilince gelir
    st.kayitli, w.yol = st.sira, w.yol.with_name("baska.jpg")
    w.bolume_git(1)
    QTest.qWait(400)
    assert st.s.katmanlar[0] is once
    w.studyoya_gonder()
    bekle(lambda: st.s.katmanlar[0] is not once)
    assert st.kaynak == w.yol
    st.kayitli = st.sira
    w.close()


def test_birlesim():
    """Hazır resimden tamamlanan tuval, baştan çizilenle aynı olmalı; süreleri de yazar."""
    r = np.random.default_rng(3)
    foto = cv2.resize(r.integers(0, 255, (12, 18, 3), np.uint8), (1800, 1200), interpolation=cv2.INTER_CUBIC)
    s = K.Sahne()
    s.resize(1500, 1000)
    L = [K.Katman("zemin", 900.0, 600.0, K.qimage(foto))]
    for i in range(8):
        k = K.sekil_katmani(f"s{i}", ("elips", "dikdortgen")[i % 2], QPointF(100 + 190 * i, 200), QPointF(300 + 190 * i, 700), 5, bool(i % 3), QColor.fromHsv(i * 40, 200, 230))
        k.opaklik, k.karisim = 0.6 + 0.04 * i, list(K.KARISIM)[i % 5]
        L.append(k)
    kirpik = K.Katman("kırpılı", 800.0, 500.0, K.qimage(foto[:600, :900]))
    kirpik.kirp = True
    L.insert(5, kirpik)
    ayar = K.Katman("ayar", 900.0, 600.0)
    ayar.ayar = K.efekt.ayar("renk", 1800, 1200, {"ton": 50, "doygunluk": 30})
    L.insert(8, ayar)
    maskeli = K.Katman("maskeli", 1000.0, 700.0, K.qimage(foto[200:900, 100:1200]))
    m = np.zeros((700, 1100), np.uint8)
    cv2.circle(m, (500, 300), 260, 255, -1)
    maskeli.maske, maskeli.aci = K.maske_resmi(m), 17.0
    L.append(maskeli)
    s.w, s.h, s.katmanlar, s.aktif = 1800, 1200, L, 7
    sureler = {}

    def resim(ad=None):
        im, bas = K.QImage(s.size(), K.QImage.Format_RGB32), time.perf_counter()
        s.render(im)
        if ad:
            sureler.setdefault(ad, []).append((time.perf_counter() - bas) * 1000)
        return K.dizi(im)[..., :3].astype(int)

    def ayni(ad, pay=0):
        yeni = resim(ad)
        s.birlesim.birak()
        fark = np.abs(yeni - resim("baştan"))
        assert fark.max() <= pay, (ad, fark.max())
        resim()
    resim()
    im = s.birlesim.im
    resim("değişmeden")
    assert s.birlesim.im is im
    for _ in range(3):
        L[7].x += 20
        ayni("taşırken")
    for degis in (lambda: setattr(L[2], "y", 500.0), lambda: setattr(L[4], "gorunur", False), lambda: setattr(kirpik, "kirp", False), lambda: L.pop(3),
                  lambda: ayar.ayar.update(ton=-40), lambda: L.append(L[1].kopya()), lambda: setattr(L[5], "stil", K.efekt.stil({"golge": {"ac": True}})),
                  lambda: s.yakinlas(1.7, QPointF(400, 300))):
        degis()
        ayni("değişince")
    s.yakinlas(None)
    L[5].stil = None
    L[:], b = klasor.topla(L, L[4:7])
    for d in ({"opaklik": 0.5}, {"karisim": "Normal"}, {"gorunur": False}, {"gorunur": True}):
        klasor.yaz(L, b["no"], **d)
        ayni("klasör")
    L[5].x += 30
    ayni("klasör")

    # boyarken yalnız fırçanın değdiği yer çizilir; efekt varsa ya da başka bir şey değiştiyse hepsi
    s.boy = 70
    for sira, arac in ((0, "firca"), (0, "silgi"), (L.index(maskeli), "sivi"), (L.index(maskeli), "firca")):
        s.aktif, s.arac, s.maskede = sira, arac, sira if arac == "firca" and sira else None
        n = [QPoint(700 - 25 * i, 480 + 12 * i) for i in range(6)]
        QTest.mousePress(s, Qt.LeftButton, pos=n[0])
        resim()
        for i, q in enumerate(n[1:]):
            suruk(s, q)
            if i == 3:
                L[2].x += 15
            resim("boyarken")
        yeni = resim()
        s.birlesim.birak()
        fark = np.abs(yeni - resim())
        assert fark.max() <= 12 and (fark > 1).mean() < 1e-3, (arac, fark.max(), (fark > 1).mean())  # renk soldurma 1 birimlik yuvarlamayı büyütür
        QTest.mouseRelease(s, Qt.LeftButton, pos=n[-1])
        s.fare = QPointF(-1, -1)
        ayni("değişince")
    s.show()
    s.hide()
    assert s.birlesim.im is None, "görünmeyen tuval bellekte resim tutmaz"
    print("tuval (ms):", ", ".join(f"{ad} {np.median(v):.0f}" for ad, v in sureler.items()))


def test_efekt_bellegi():
    """Efektli katmanlar hazır tutulur: taşırken, altları boyanırken ve kaydırırken sonuç baştan çizilenle aynı kalır."""
    r = np.random.default_rng(5)
    foto = cv2.resize(r.integers(0, 255, (12, 18, 3), np.uint8), (1800, 1200), interpolation=cv2.INTER_CUBIC)
    s = K.Sahne()
    s.resize(1100, 760)
    L = [K.Katman("zemin", 900.0, 600.0, K.qimage(foto))]
    for i, (tur, x) in enumerate((("golge", 250.0), ("kontur", 700.0), ("kabartma", 1100.0), ("ic_golge", 1500.0))):
        k = K.sekil_katmani(tur, "elips", QPointF(x - 170, 300), QPointF(x + 170, 800), 5, True, QColor.fromHsv(i * 70, 200, 230))
        k.stil = K.efekt.stil({tur: {"ac": True}, "desen": {"ac": i == 1}, "parilti": {"ac": i == 2}})
        L.append(k)
    icinde = K.Katman("içinde", 1500.0, 500.0, K.qimage(foto[:500, :300]))
    icinde.kirp = True
    L.append(icinde)
    boyali = K.Katman("boyalı", 900.0, 900.0, K.qimage(foto[:300, :500]))
    boyali.stil = K.efekt.stil({"golge": {"ac": True}, "kontur": {"ac": True}})
    L.append(boyali)
    s.w, s.h, s.katmanlar, s.aktif = 1800, 1200, L, 1

    def resim():
        im = K.QImage(s.size(), K.QImage.Format_RGB32)
        s.render(im)
        return K.dizi(im)[..., :3].astype(int)

    def ayni(ad, pay=0):
        yeni = resim()
        s.birlesim.birak()
        fark = np.abs(yeni - resim())
        assert fark.max() <= pay, (ad, fark.max())
    resim()
    sayi, asil = [], K.efekt.stil_uygula
    K.efekt.stil_uygula = lambda *a: (sayi.append(1), asil(*a))[1]
    try:
        for degis in (lambda: setattr(L[1], "opaklik", 0.5), lambda: setattr(L[2], "karisim", "Çarp (koyulaştır)"), lambda: setattr(L[0], "y", 610.0)):
            degis()
            resim()
        assert not sayi, "opaklık, karışım ya da alttaki değişince efekt yeniden hesaplanmaz"
        ayni("bellekten")
        # taşırken bir kez hesaplanır, bırakınca kesin yerine çizilir
        sayi.clear()
        orta = s.gorunus().map(QPointF(L[2].x, L[2].y)).toPoint()
        s.aktif = 2
        QTest.mousePress(s, Qt.LeftButton, pos=orta)
        for i in range(5):
            suruk(s, orta + QPoint(9 * i + 5, 4 * i + 3))
            resim()
        assert len(sayi) <= 2, len(sayi)
        QTest.mouseRelease(s, Qt.LeftButton, pos=orta + QPoint(41, 19))
        ayni("bırakınca")
        # altı ve kendisi boyanırken
        for sira in (0, L.index(boyali)):
            s.aktif, s.arac, s.boy = sira, "firca", 60
            q = s.gorunus().map(QPointF(800, 900)).toPoint()
            QTest.mousePress(s, Qt.LeftButton, pos=q)
            resim()
            for i in range(4):
                suruk(s, q + QPoint(20 * i, 8 * i))
                resim()
            yeni = resim()
            s.birlesim.birak()
            fark = np.abs(yeni - resim())
            assert fark.max() <= 2, (sira, fark.max())
            QTest.mouseRelease(s, Qt.LeftButton, pos=q + QPoint(60, 24))
            s.fare = QPointF(-1, -1)
            ayni("boyayınca")
    finally:
        K.efekt.stil_uygula = asil
    s.yakinlas(2.5, QPointF(300, 300))
    ayni("yakında")
    # ağır belgede tekerlekle yakınlaşırken hazır görüntü gösterilir, durunca netleşir
    s.cizilen = s.cizilen[0], 0.5
    s._tekerle(0.5, QPointF(300, 300))
    once = s.birlesim.ortam
    resim()
    assert s.netles.isActive() and s.birlesim.ortam is once
    s.netles.stop()
    resim()
    assert s.birlesim.ortam is not once
    ayni("netleşince")
    # binlerce parçalı seçim
    s.sec((r.integers(0, 2, (1200, 1800), np.uint8) * 255))
    resim()
    assert isinstance(s._secim_cizgisi(s.gorunus()), list)
    s.sec(None)


def test_buyuk_leke():
    """Büyük lekede doku küçültülmüş kopyada aranır; yer yine çevresine uyar."""
    y, x = np.mgrid[0:2400, 0:3200]
    a = np.dstack([(x / 16).astype(np.uint8), (y / 12).astype(np.uint8), np.full(x.shape, 90, np.uint8)])
    a = cv2.add(a, np.random.default_rng(1).integers(0, 12, a.shape, np.uint8))
    asil, m = a.copy(), np.zeros(x.shape, np.uint8)
    cv2.circle(m, (1600, 1200), 420, 255, -1)
    a[m > 0] = 255
    K.islem.leke_sil(a, m)
    fark = np.abs(a.astype(int) - asil)
    assert fark[m == 0].max() <= 13 and fark[m > 0].mean() < 16, (fark[m == 0].max(), fark[m > 0].mean())


def test_ayar_kareleri():
    """Ayar katmanı kare kare hesaplanır; sonuç bütünüyle hesaplanandan ayırt edilmemeli."""
    r = np.random.default_rng(0)
    a = cv2.resize(r.integers(0, 255, (40, 60, 4), np.uint8), (900, 700))
    a[..., 3] = 0
    a[40:650, 70:850, 3] = 255
    a[38:40, 70:850, 3] = 77
    a[300:400, 200:500, 3] = r.integers(0, 256, (100, 300))
    a[..., :3] = np.minimum(a[..., :3], a[..., 3:])
    m = cv2.resize(r.integers(0, 255, (9, 9), np.uint8), (900, 700))
    for d in (K.efekt.ayar("isik", 1, 1, {"kontrast": 30}), K.efekt.ayar("renk", 1, 1, {"ton": 40, "doygunluk": 20, "aciklik": 10}),
              K.efekt.ayar("gradyan", 1, 1), K.efekt.ayar("kanal", 1, 1, {"ky": 40}), K.efekt.ayar("seviye", 1, 1, {"koyu_uc": 30, "orta_ton": 20}),
              K.efekt.ayar("egri", 1, 1, {"egri": {"r": [[0, 0], [0.5, 0.7], [1, 1]]}}), K.efekt.ayar("denge", 1, 1, {"ok": 60}), K.efekt.ayar("sb", 1, 1)):
        for maske in (None, m):
            b, c = a.copy(), a.copy()
            K.efekt.ayar_uygula(b, d, 0.7, maske)
            K.efekt._kareye_uygula(c, d, 0.7, maske)
            assert np.array_equal(b, c), d["tur"]


if __name__ == "__main__":
    parca, kac = 1, 1
    if len(sys.argv) > 1 and re.fullmatch(r"[1-9]/[1-9]", sys.argv[1]):
        parca, kac = map(int, sys.argv.pop(1).split("/"))
    cikti = cek_klasor = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(700)
        if cikti:
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for i, (ad, f) in enumerate((("leke", lambda: (test_leke(), test_leke_saydam())), ("studyo", lambda: test_studyo(Path(d), cek)),
                      ("secim", lambda: test_secim(cek)), ("dayaniklilik", test_dayaniklilik),
                      ("maske", lambda: test_maske(Path(d), cek)), ("sekil_yazi", lambda: (test_tiklanan_sekil(), test_sekil_yazi(Path(d), cek))),
                      ("kalem", lambda: test_kalem(Path(d), cek)), ("efekt", lambda: test_efekt(Path(d), cek)), ("klasor", lambda: test_klasor(Path(d), cek)), ("psd", lambda: test_psd(Path(d), cek)), ("basinc", test_basinc), ("kirpma", lambda: test_kirpma(Path(d), cek)),
                      ("ic_efekt", lambda: test_ic_efekt(cek)), ("hizli", lambda: test_hizli_secim(cek)), ("sivi", lambda: test_sivi_kilavuz_kavis(Path(d), cek)), ("yenilik", lambda: test_yenilik(Path(d), cek)), ("kutuphane", lambda: test_kutuphane(Path(d), cek)), ("ortak", lambda: test_ortak_proje(Path(d), cek)), ("svg", lambda: test_svg_ve_tiklama(Path(d), cek)), ("bolumler", lambda: test_bolumler(Path(d), cek)), ("arkaplan", lambda: test_arkaplan(Path(d), cek)),
                      ("dar", lambda: (test_dar_pencere(cek), test_secenek_seridi())), ("egitim", lambda: (egitim_dar(cek), test_egitim(cek))),
                      ("perspektif", lambda: test_perspektif(Path(d), cek)), ("birlesim", lambda: (test_birlesim(), test_ayar_kareleri(), test_efekt_bellegi())), ("buyuk_leke", test_buyuk_leke))):
            if i % kac == parca - 1 and (not sys.argv[2:] or ad in sys.argv[2:]):
                f()
                print("tamam", ad)
