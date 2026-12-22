# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Katman Stüdyosu ve eğitim kontrolleri. Çalıştır: python test_katman.py [ekran görüntüsü klasörü [bölüm adları]]"""
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMessageBox

import arkaplan
import egitim
import islem
import katman as K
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


def test_dar_pencere(cek):
    """Dışa aktar düğmesi dar pencerede de görünür, pencere genişleyince yazılar geri gelir."""
    for ad, w in (("ana", uygulama.Pencere()), ("studyo", K.Studyo())):
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.setWindowState(Qt.WindowNoState)
        w.show()
        for g in (1000, 800, 1000):
            w.resize(g, 700)
            QTest.qWait(50)
            assert w.width() == g and w.ust_ana.isVisible(), (ad, g)
            if g == 800:
                cek(w, f"28_dar_{ad}")
                assert w.ust_cubuk.toolButtonStyle() == Qt.ToolButtonIconOnly
        w.resize(1300, 700)
        QTest.qWait(50)
        assert w.ust_cubuk.toolButtonStyle() == Qt.ToolButtonTextBesideIcon or w.width() < 1110, (ad, w.width())
        w.close()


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
    assert k.im.width() < 260 and k.im.height() < 60, "şekil yalnız kendi boyunda olmalı"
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
    assert kk[-1].yazi == k.yazi and np.abs(K.dizi(K.birlestir(kk, w, h)).astype(int) - ef).max() <= 1
    # önceki sürümün projesi (yeni alanlar yok) olduğu gibi açılır
    with zipfile.ZipFile(d / "eski.fdk", "w") as z:
        ort = {"x": 50, "y": 50, "gorunur": True, "opaklik": 1.0, "karisim": "Normal", "olcek": 1.0, "aci": 0.0}
        z.writestr("katmanlar.json", json.dumps({"w": 100, "h": 100, "katmanlar": [
            {"ad": "a", "yazi": None, **ort}, {"ad": "b", "yazi": dict(YAZI, boy=20), **ort}]}))
        z.writestr("0.png", cv2.imencode(".png", np.full((100, 100, 4), 255, np.uint8))[1].tobytes())
    _, _, kk = K.proje_oku(d / "eski.fdk")
    assert kk[0].maske is None and kk[1]._pay() == 0
    p = K.YaziPenceresi(st, YAZI)
    assert {**p.deger(), "metin": YAZI["metin"]} == {**YAZI, "kenar": 0, "kenar_renk": "#000000", "golge": False}
    cek(p, "19_yazi_penceresi")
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
           9: lambda: w.maske_kaydirici["pozlama"].cubuk.setValue(20), 10: w.e_once.trigger}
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
    st.show()
    st.foto_dugme.click()
    assert st.foto_dugme.text() == "Fotoğraf" and not st.foto_dugme.isChecked()
    once, adim = st.s.katmanlar[0], st.sira
    assert st.sira != st.kayitli
    st.bildirim.hide()
    w.studyo_dugme.click()
    QTest.qWait(400)
    assert st.s.katmanlar[0] is once and st.sira == adim and st.bildirim.isHidden() and not w.studyo_dugme.isChecked()
    w.p["pozlama"] = 1.0
    w.studyo_dugme.click()
    assert st.s.katmanlar[0] is once and "sonradan değişti" in st.bildirim.yazi.text()
    st.kayitli = st.sira  # stüdyoda kaydedilmemiş iş yokken yeni hâli kendiliğinden gelir
    w.p["pozlama"] = 0.5
    w.studyo_dugme.click()
    bekle(lambda: st.s.katmanlar[0] is not once)
    # başka fotoğrafa geçince o gönderilir
    once, w.yol = st.s.katmanlar[0], w.yol.with_name("baska.jpg")
    w.studyo_dugme.click()
    bekle(lambda: st.s.katmanlar[0] is not once)
    assert st.kaynak == w.yol
    st.kayitli = st.sira
    w.close()


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(700)
        if cikti:
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("leke", lambda: (test_leke(), test_leke_saydam())), ("studyo", lambda: test_studyo(Path(d), cek)),
                      ("secim", lambda: test_secim(cek)), ("dayaniklilik", test_dayaniklilik),
                      ("maske", lambda: test_maske(Path(d), cek)), ("sekil_yazi", lambda: test_sekil_yazi(Path(d), cek)),
                      ("arkaplan", lambda: test_arkaplan(Path(d), cek)),
                      ("dar", lambda: test_dar_pencere(cek)), ("egitim", lambda: (egitim_dar(cek), test_egitim(cek)))):
            if not sys.argv[2:] or ad in sys.argv[2:]:
                f()
                print("tamam", ad)
