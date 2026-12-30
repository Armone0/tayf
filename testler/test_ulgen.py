# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in katman etiketi, kilidi, araması ve sonradan gelen efektleri. Çalıştır: python testler/test_ulgen.py [ekran görüntüsü klasörü [bölüm adları]]"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QColor, QMouseEvent
from PyQt5.QtTest import QTest

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import etiket
import katman as K
import klasor
import ulgenpanel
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


def test_yeni_efektler(d, cek):
    """Kabartma, iç parıltı, saten, geçiş ve desen kaplama: yalnız katmanın içini boyar, görünüm kayınca yerinde durur, dosyada kalır."""
    y, x = np.mgrid[0:300, 0:400]
    im = K.bos(400, 300)
    a = K.dizi(im)
    a[(np.hypot(x - 200, y - 150) < 90)] = (128, 128, 128, 255)
    k = K.Katman("daire", 200, 150, im)

    def ciz(T=K.QTransform(), **stil):
        k.stil = K.efekt.stil({t: {"ac": True, **e} for t, e in stil.items()})
        r = K.bos(400, 300)
        K.katmanlari_ciz(r, [k], T, None, lambda _: 1.0)
        return K.dizi(r).astype(int)
    duz = ciz()
    for tur in ("gecis", "desen", "kabartma", "ic_parilti", "saten"):
        b = ciz(**{tur: {}})
        assert (b[..., 3] == duz[..., 3]).all() and (b[..., :3].max(2) <= b[..., 3]).all(), tur
        assert np.abs(b - duz).max() > 40, f"{tur} görünmüyor"
    b = ciz(kabartma={"aci": 180, "boyut": 12, "guc": 100})  # ışık soldan
    assert b[150, 116, 0] > 200 and b[150, 284, 0] < 60 and abs(b[150, 200, 0] - 128) < 2
    b = ciz(kabartma={"aci": 90, "boyut": 12, "guc": 100})
    assert b[66, 200, 0] > 200 and b[234, 200, 0] < 60, "90 derece yukarıdan"
    b = ciz(gecis={"renk": "#ff0000", "renk2": "#0000ff", "aci": 90})  # aşağıdan yukarı, dairenin kutusunda
    assert b[238, 200, 2] > 245 and b[62, 200, 0] > 245 and abs(b[150, 200, 0] - b[150, 200, 2]) < 4
    b = ciz(gecis={"renk": "#ff0000", "renk2": "#0000ff", "daire": True})
    assert b[150, 200, 2] > 250 and b[150, 118, 0] > b[150, 200, 0] + 100
    b = ciz(ic_parilti={"renk": "#ffffff", "yumusak": 20, "guc": 100})
    assert b[150, 112, 0] > 220 and abs(b[150, 200, 0] - 128) < 3
    # görünüm kayınca ve yakınlaşınca aynı yer aynı renkte
    hepsi = dict(gecis={"guc": 50}, desen={"ad": "Dama", "guc": 100, "renk": "#00ff00"}, kabartma={}, saten={}, ic_parilti={})
    b, c = ciz(**hepsi), ciz(K.QTransform.fromTranslate(-170, -20), **hepsi)
    fark = np.abs(b[60:240, 220:280] - c[40:220, 50:110])
    assert np.percentile(fark, 97) <= 12, np.percentile(fark, 97)
    for ad in K.efekt.DESENLER:
        assert np.ptp(ciz(desen={"ad": ad, "guc": 100})[100:200, 150:250, 0]) > 80, ad
        assert np.ptp(ciz(desen={"ad": ad, "guc": 100, "olcek": 10})[100:200, 150:250]) >= 0, ad
    import desen
    import kaplama  # noqa: F401
    assert K.efekt.DESENLER == tuple(desen.HAZIR)
    # yarı saydam katman, bozuk değer
    k.im.fill(QColor(200, 100, 50, 120))
    k.degisti()
    b = ciz(**hepsi)
    assert (b[..., 3] == 120).all() and (b[..., :3].max(2) <= 120).all()
    assert K.efekt.stil({"desen": {"ad": "Yok"}, "gecis": {"renk2": "?", "daire": 1}})["desen"]["ad"] == "Nokta"
    assert K.efekt.stil({"gecis": {"renk2": "?", "daire": 1}})["gecis"] == K.efekt.stil()["gecis"]
    # pencere: kapalı efektin ayarı gizli, dosyada kalır
    zemin = kare("zemin", 200, 150, "#33506e", 400, 300)
    yazi = K.Katman("Tayf", 200, 150, yazi={"metin": "TAYF", "font": "Montserrat", "boy": 130, "renk": "#c9a227", "kalin": True, "italik": False})
    st, s = pencere([zemin, yazi])
    s.aktif = 1
    st._yenile()

    def ayarla():
        p = K.QApplication.activeModalWidget()
        try:
            assert p.ayarlar["kabartma"].isHidden() and p.height() <= 640 and p.gorunen is None
            p._yaz("kabartma", "guc", 90)
            p._yaz("saten", "guc", 50)
            p.kutular["desen"].setChecked(True)
            QTest.qWait(50)
            assert p.gorunen == "desen" and not p.ayarlar["desen"].isHidden() and p.ayarlar["kabartma"].isHidden()
            p.kutular["kabartma"].click()  # açık efektin önce ayarları gelir, sonraki basış kapatır
            assert p.gorunen == "kabartma" and p.d["kabartma"]["ac"]
            p.kutular["golge"].click()
            assert p.gorunen == "golge" and p.d["golge"]["ac"]
            p.kutular["golge"].click()
            assert not p.d["golge"]["ac"] and p.gorunen == "kabartma", "kapanınca kalan bir efektin ayarı görünür"
            cek(p, "81_efekt_penceresi")
        finally:
            p.accept()
    K.QTimer.singleShot(200, ayarla)
    st.efektler()
    assert {t for t, e in s.katman().stil.items() if e["ac"]} == {"kabartma", "saten", "desen"}
    cek(st, "82_kabartma")
    K.proje_yaz(d / "s.fdk", s.w, s.h, s.katmanlar)
    assert K.proje_oku(d / "s.fdk")[2][1].stil == s.katman().stil
    kapat(st)


def test_sinir(d, cek):
    """Parlaklığa göre karıştırma: kendi ve alttakinin tonu, yumuşak geçiş, ayar katmanı, dosya, pencere."""
    S = K.sinir
    assert S.oku({"ust": [0, 255, 40], "alt": [0, 255, 9]}) is None and S.oku("x") is None
    assert S.oku({"kanal": "?", "ust": [300, float("nan"), 1], "alt": [-5, 100, 7]}) == {"kanal": "gri", "ust": S.DUZ, "alt": [0, 100, 7]}
    t = S.tablo(100, 200, 20)
    assert t[100] == t[200] == 255 and t[79] == t[221] == 0 and 120 < t[90] < 135 and S.tablo(0, 255, 0).min() == 255

    def gecisli(dikey):
        im = K.bos(256, 256)
        r = np.arange(256, dtype=np.uint8)
        K.dizi(im)[..., :3] = r[:, None, None] if dikey else r[None, :, None]
        K.dizi(im)[..., 3] = 255
        return im
    alt, ust = K.Katman("alt", 128, 128, gecisli(True)), K.Katman("üst", 128, 128, gecisli(False))
    K.dizi(ust.im)[..., 0] = 255  # mavisi hep dolu: hangi katmanın göründüğü anlaşılsın
    ust.degisti()

    def ciz(L=(alt, ust)):
        return K.dizi(K.birlestir(list(L), 256, 256)).astype(int)
    ust.sinir = {"kanal": "k", "ust": [100, 255, 0], "alt": [0, 255, 0]}
    b = ciz()
    assert (b[:, :99, 0] == np.arange(256)[:, None]).all() and (b[:, 101:, 0] == 255).all()
    ust.sinir = {"kanal": "gri", "ust": [0, 255, 0], "alt": [0, 150, 40]}
    b = ciz()
    assert (b[:150, :, 0] == 255).all() and (b[192:, 5, 0] == np.arange(192, 256)).all() and b[170, 5, 0] in range(200, 225)
    ust.opaklik = 0.5
    assert abs(ciz()[50, 5, 0] - (255 + 50) / 2) <= 2
    ust.opaklik = 1.0
    b = ciz([ust])  # altında bir şey yoksa alttakinin sınırı işlemez
    assert (b[..., 3] == 255).all()
    # yarı saydam yerde gerçek renge bakılır
    y = K.Katman("yarı", 128, 128, K.bos(256, 256))
    y.im.fill(QColor(200, 200, 200, 100))
    y.sinir = {"kanal": "gri", "ust": [150, 255, 0], "alt": [0, 255, 0]}
    assert (ciz([y])[..., 3] == 100).all()
    # ayar katmanı yalnız alttakinin koyularına, kırpma içinde de
    ayar = K.Katman("ayar", 128, 128)
    ayar.ayar = K.efekt.ayar("isik", 256, 256, {"parlaklik": 80})
    ayar.sinir = {"kanal": "gri", "ust": [0, 255, 0], "alt": [0, 100, 0]}
    b = ciz([alt, ayar])
    assert (b[50, :, 0] > 60).all() and (b[102:, 0, 0] == np.arange(102, 256)).all()
    taban = K.Katman("taban", 128, 128, gecisli(True))
    ust.kirp = True
    b = ciz([taban, ust])
    assert (b[:150, :, 0] == 255).all() and (b[192:, 5, 0] == np.arange(192, 256)).all()
    ust.kirp = False
    # pencere: canlı, vazgeçince eski hali; dosyada kalır
    ust.sinir = None
    st, s = pencere([alt, ust], 256, 256)
    s.aktif = 1
    st._yenile()

    def ayarla(tamam):
        p = K.QApplication.activeModalWidget()
        try:
            p.kaydirici["alt"][1].yaz(105)
            p.kaydirici["ust"][0].yaz(60)
            p.bekle.start()
            QTest.qWait(80)
            assert s.katman().sinir == {"kanal": "gri", "ust": [60, 255, 40], "alt": [0, 150, 40]}
            cek(p, "83_sinir_penceresi")
            cek(st, "84_sinir")
        finally:
            p.accept() if tamam else p.reject()
    for tamam in (False, True):
        K.QTimer.singleShot(200, lambda: ayarla(tamam))
        st.sinirla()
        assert (s.katman().sinir is not None) == tamam
    assert s.katman().kopya().sinir == s.katman().sinir
    K.proje_yaz(d / "b.fdk", s.w, s.h, s.katmanlar)
    L = K.proje_oku(d / "b.fdk")[2]
    assert L[1].sinir == s.katman().sinir and L[0].sinir is None
    st.git(-1)
    assert s.katman().sinir is None
    kapat(st)


def test_miknatis(d, cek):
    """Mıknatıslı kement: kabaca gezilen kenara oturur; tuşlar, kapatma, ekleme, geri alma."""
    rng = np.random.default_rng(3)
    y, x = np.mgrid[0:300, 0:400]
    aci = np.arctan2(y - 150, x - 200)
    ic = np.hypot(x - 200, y - 150) < 90 * (1 + 0.1 * np.sin(5 * aci))
    im = K.bos(400, 300)
    a = K.dizi(im)
    a[..., :3] = np.clip(np.where(ic[..., None], (60, 90, 160), (120, 150, 110)) + rng.normal(0, 6, (300, 400, 3)), 0, 255)
    a[..., 3] = 255
    st, s = pencere([K.Katman("foto", 200, 150, im)])
    st._arac("miknatis")
    assert st.arac_dugmesi("miknatis").defaultAction() is st.e_arac["miknatis"]

    def yer(t, sap=0):
        r = 90 * (1 + 0.1 * np.sin(5 * t)) + sap
        return s.gorunus().map(QPointF(200 + r * np.cos(t), 150 + r * np.sin(t))).toPoint()

    def gez(son=2 * np.pi):
        for t in np.linspace(0, son, 60)[1:]:
            q = QPointF(yer(t, rng.normal(0, 2)))
            K.QApplication.sendEvent(s, QMouseEvent(QEvent.MouseMove, q, Qt.NoButton, Qt.NoButton, Qt.NoModifier))

    def basla(tus=Qt.NoModifier):
        QTest.mouseClick(s, Qt.LeftButton, tus, yer(0))
        assert s.miknatis is not None

    def oran():
        return ((s.secim > 127) & ic).sum() / ((s.secim > 127) | ic).sum()
    basla()
    gez(4)
    cek(st, "85_miknatis")
    n = len(s.miknatis.parcalar)
    assert n >= 3
    QTest.keyClick(s, Qt.Key_Backspace)
    assert len(s.miknatis.parcalar) == n - 1
    QTest.keyClick(s, Qt.Key_Escape)
    assert s.miknatis is None and s.secim is None
    basla()
    gez()
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, yer(0))  # başa tıkla
    assert s.miknatis is None and oran() > 0.97, oran()
    adim = st.sira
    basla(Qt.AltModifier)
    gez()
    QTest.keyClick(s, Qt.Key_Return)
    assert s.secim is None or (s.secim > 127).sum() < 0.03 * ic.sum()
    st.git(-1)
    assert st.sira == adim and oran() > 0.97
    s.sec(None)
    basla()
    gez(5.5)
    QTest.mouseDClick(s, Qt.LeftButton, Qt.NoModifier, yer(5.5))
    assert s.miknatis is None and oran() > 0.9, oran()
    # araç değişince ve geri alınca yarım kalan silinir; tek renkte ve kenarda çökmez
    basla()
    st._arac("firca")
    assert s.miknatis is None
    k = K.miknatis.Kement(np.full((40, 60, 4), 255, np.uint8), (0, 0), 1.0)
    for q in ((59, 39), (500, -20), (0, 0)):
        k.tikla(q, 1.0)
    assert np.isfinite(k.kapat()).all() and k.geri()
    kapat(st)


def test_sac(d, cek):
    """Saç kenarı inceltme: kaba maske gerçek saydamlığa yaklaşır, renk temizlenir; benzer renkte maske bozulmaz; pencere ve vazgeçme."""
    import cv2
    rng = np.random.default_rng(2)
    al = np.zeros((600, 800), np.uint8)
    cv2.circle(al, (400, 300), 160, 255, -1)
    for t in rng.uniform(0, 2 * np.pi, 300):
        n = [np.array([400 + 150 * np.cos(t), 300 + 150 * np.sin(t)])]
        for _ in range(12):
            t += rng.normal(0, 0.12)
            n.append(n[-1] + np.array([np.cos(t), np.sin(t)]) * rng.uniform(3, 5.5))
        cv2.polylines(al, [np.array(n).round().astype(np.int32)], False, 255, 2, cv2.LINE_AA)
    al = cv2.resize(al, (400, 300), interpolation=cv2.INTER_AREA)
    y, x = np.mgrid[0:300, 0:400]
    on = np.array([40, 60, 90.]) + rng.normal(0, 6, (300, 400, 1))
    arka = np.stack([200 - x * 60 / 400, 190 - y * 40 / 300, 170 + x * 0.], -1) + rng.normal(0, 4, (300, 400, 3))
    o = al[..., None] / 255
    foto = np.clip(on * o + arka * (1 - o), 0, 255).astype(np.uint8)
    kaba = cv2.GaussianBlur(cv2.morphologyEx(al, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)), (0, 0), 2)

    def hata(m):
        return np.abs(m.astype(int) - al).mean()
    m, temiz = K.sac.incelt(foto, kaba, 22, 100, True)
    assert hata(m) < 0.2 * hata(kaba), (hata(m), hata(kaba))
    yari = (al > 90) & (al < 200) & (m > 60)
    assert np.abs(temiz[yari].astype(int) - (40, 60, 90)).mean() < 0.5 * np.abs(foto[yari].astype(int) - (40, 60, 90)).mean()
    assert (temiz[al == 255] == foto[al == 255]).mean() > 0.95
    assert (K.sac.incelt(foto, kaba, 22, 0)[0] == kaba).mean() > 0.99
    # konu ile arka plan aynı renkteyse ve kenar yoksa maske bozulmaz
    duz = np.full((300, 400, 3), 120, np.uint8)
    daire = np.zeros((300, 400), np.uint8)
    cv2.circle(daire, (200, 150), 80, 255, -1)
    assert np.abs(K.sac.incelt(duz, daire, 10)[0].astype(int) - daire).mean() < 3
    for bos in (np.zeros_like(daire), np.full_like(daire, 255)):
        assert (K.sac.incelt(foto, bos, 10, 100, True)[0] == bos).all()
    # pencere
    im = K.bos(400, 300)
    K.dizi(im)[..., :3], K.dizi(im)[..., 3] = foto, 255
    k = K.Katman("foto", 200, 150, im)
    k.maske = K.maske_resmi(kaba)
    st, s = pencere([kare("zemin", 200, 150, "#28c828", 400, 300), k])
    s.aktif = 1
    st._yenile()
    e = next(e for e in st.maske_eylem if e.text().startswith("Saç"))
    assert e.isEnabled()

    def ayarla(tamam):
        p = K.QApplication.activeModalWidget()
        try:
            assert hata(K.dizi(s.katman().maske)[:, :400]) < hata(kaba)
            p.genis.yaz(22)
            p.bekle.start()
            QTest.qWait(250)
            cek(p, "86_sac_penceresi")
            cek(st, "87_sac")
        finally:
            p.accept() if tamam else p.reject()
    adim = st.sira
    for tamam in (False, True):
        K.QTimer.singleShot(200, lambda: ayarla(tamam))
        e.trigger()
        assert (hata(K.dizi(s.katman().maske)[:, :400]) < 0.2 * hata(kaba)) == tamam
        assert st.sira == adim + tamam and (K.dizi(s.katman().im) == K.dizi(im)).all() != tamam
    st.git(-1)
    assert (K.dizi(s.katman().im) == K.dizi(im)).all() and hata(K.dizi(s.katman().maske)[:, :400]) == hata(kaba)
    k.maske = None
    s.katmanlar[1].maske = None
    st._yenile()
    assert not e.isEnabled()
    st.sac_incelt()  # maskesiz: yalnız ne yapılacağını yazar
    kapat(st)


def test_klon_perspektif(d, cek):
    """Perspektifli klon: yoldaki kare uzağa kopyalanınca oranı düzlemdeki gibi küçülür; ızgara köşesi çekilir, içe göçmez."""
    import cv2
    P = cv2.getPerspectiveTransform(np.float32([[0, 0], [100, 0], [100, 100], [0, 100]]), np.float32([[160, 80], [240, 80], [380, 290], [20, 290]]))
    duz = np.zeros((100, 100, 4), np.uint8)
    duz[:] = (90, 90, 90, 255)
    duz[70:80, 20:30] = (30, 30, 220, 255)
    im = K.bos(400, 300)
    K.dizi(im)[:] = cv2.warpPerspective(duz, P, (400, 300), flags=cv2.INTER_NEAREST, borderValue=(200, 160, 120, 255))
    st, s = pencere([K.Katman("yol", 200, 150, im)])
    st._arac("klon")
    assert not st.klon_ac.isHidden()
    st.klon_ac.setChecked(True)
    s.boy, s.yumusak = 200, 0

    def yer(x, y):  # düzlem -> ekran
        n = P @ (x, y, 1)
        return s.gorunus().map(QPointF(n[0] / n[2], n[1] / n[2])).toPoint()
    # ızgarayı yola oturt; içe göçen köşe reddedilir
    for i, (x, y) in enumerate(((160, 80), (240, 80), (380, 290), (20, 290))):
        QTest.mousePress(s, Qt.LeftButton, Qt.NoModifier, s.gorunus().map(s.klon_duzlem[i]).toPoint())
        suruk(s, s.gorunus().map(QPointF(x, y)))
        QTest.mouseRelease(s, Qt.LeftButton)
        assert (s.klon_duzlem[i] - QPointF(x, y)).manhattanLength() < 2, i
    once = list(s.klon_duzlem)
    s.klon_tutulan = 0
    s._klon_kose_cek(QPointF(300, 280))
    assert s.klon_duzlem == once
    adim = st.sira
    QTest.mouseClick(s, Qt.LeftButton, Qt.AltModifier, yer(25, 75))
    s.boy = 60
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, yer(65, 25))
    assert st.sira == adim + 1
    cek(st, "88_klon_perspektif")
    son = K.dizi(s.katman().im)[:, :400]
    b = cv2.warpPerspective(son.copy(), np.linalg.inv(P), (100, 100), flags=cv2.INTER_LINEAR)
    kirmizi = b[..., 2].astype(int) - b[..., 1] > 90
    y, x = np.nonzero(kirmizi[:50])
    assert abs(x.mean() - 64.5) < 1.6 and abs(y.mean() - 24.5) < 1.6 and 70 < len(x) < 135, (x.mean(), y.mean(), len(x))
    ekranda = son[..., 2].astype(int) - son[..., 1] > 90
    assert ekranda[:150].sum() < 0.4 * ekranda[150:].sum(), "uzaktaki kopya küçülmeli"
    # ufkun ötesi boyanmaz, sonuç hep önceden çarpılmış kalır
    k = s.katman()
    b = K.klonpers.kaydir(son.copy(), s._klon_matrisi(k), QPointF(0, 5))
    assert (b[:18, :, 3] == 0).all() and (b[..., :3].max(2) <= b[..., 3]).all()
    # kapatınca düz klon
    st.klon_ac.setChecked(False)
    QTest.mouseClick(s, Qt.LeftButton, Qt.AltModifier, yer(25, 75))
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, s.gorunus().map(QPointF(60, 40)).toPoint())
    a = K.dizi(s.katman().im)[:, :400]
    assert a[40, 60, 2].astype(int) - a[40, 60, 1] > 90
    kapat(st)


def test_bukme(d, cek):
    """Kukla bükme: iğneler yerinde kalır, parça ezilmeden döner, alan korunur; sonuç yeni katmandır, aslı değişmez."""
    import bukme
    import cv2
    a = np.zeros((300, 500, 4), np.uint8)
    a[120:180, 40:460] = (60, 120, 220, 255)
    a[120:180, 420:424] = 255
    k = bukme.Kukla(a)
    assert k.igne_koy((250, 20)) is None and not k.igneler, "boş yere iğne konmaz"
    b, (x, y) = k.sonuc()
    assert (x, y) == (40, 120) and (np.abs(b.astype(int) - a[120:180, 40:460]) <= 1).all(), "iğnesiz hâli aynı"
    for q in ((60, 150), (250, 150), (440, 150)):
        assert k.igne_koy(q) is not None
    for t in np.linspace(0, 1, 15)[1:]:
        k.cek(2, (440 - 110 * t, 150 - 130 * t))
    b, (x, y) = k.sonuc()
    for q in ((60, 150), (330, 20)):
        assert b[q[1] - y, q[0] - x, 3] == 255
    i, w = k._ucgende(k.ilk, (60, 150))
    assert np.hypot(*(w @ k.son[k.ucgen[i]] - (60, 150))) < 1
    assert abs((b[..., 3] > 127).sum() / (420 * 60) - 1) < 0.06
    beyaz = cv2.minAreaRect(cv2.findNonZero((b[..., 0] > 200).astype(np.uint8)))[1]
    assert abs(max(beyaz) - 60) < 6 and min(beyaz) < 9, beyaz  # çizgi eni ve boyu korunur
    k.igne_sil(2)
    k.sifirla()
    assert (k.son == k.ilk).all()
    # iki ayrı parça: iğnesiz olan yerinde kalır; bir pikselde çökmez
    c = np.zeros((100, 200, 4), np.uint8)
    c[20:80, 10:60] = c[20:80, 140:190] = 255
    k = bukme.Kukla(c)
    k.cek(k.igne_koy((30, 50)), (30, 70))
    k.coz(60)
    sag = k.ilk[:, 0] > 100
    assert np.abs(k.son - k.ilk)[sag].max() < 0.5 and np.abs((k.son - k.ilk)[~sag] - (0, 20)).max() < 0.5
    c[:] = 0
    c[50, 50] = 255
    bukme.Kukla(c).sonuc()
    try:
        bukme.Kukla(c * 0)
        raise AssertionError("boş katman")
    except ValueError:
        pass
    # katman: ölçekli, dönük, maskeli resim; vazgeçince değişmez
    im = K.bos(500, 300)
    K.dizi(im)[:] = a
    kol = K.Katman("kol", 200, 150, im)
    kol.olcek, kol.aci = 0.5, 30
    st, s = pencere([kare("zemin", 200, 150, "#33506e", 400, 300), kol])
    s.aktif = 1
    st._yenile()
    once = K.dizi(K.birlestir([kol], 400, 300)).copy()

    def ayarla(cekilen, tamam):
        p = K.QApplication.activeModalWidget()
        try:
            g = p.g

            def ekran(x, y):
                o, dx, dy = g.donusum()
                return QPoint(round(x * o + dx), round(y * o + dy))
            for q in ((60, 150), (250, 150), (440, 150)):
                QTest.mouseClick(g, Qt.LeftButton, Qt.NoModifier, ekran(*q))
            assert len(g.k.igneler) == 3
            if cekilen:
                QTest.mousePress(g, Qt.LeftButton, Qt.NoModifier, ekran(440, 150))
                for t in range(1, 11):
                    suruk(g, ekran(440 - 9 * t, 150 - 11 * t))
                QTest.mouseRelease(g, Qt.LeftButton, Qt.NoModifier, ekran(350, 40))
                cek(p, "89_bukme_penceresi")
            else:
                QTest.mouseClick(g, Qt.RightButton, Qt.NoModifier, ekran(250, 150))
                QTest.keyClick(g, Qt.Key_Delete)
                assert len(g.k.igneler) == 2
        finally:
            p.accept() if tamam else p.reject()
    for cekilen, tamam in ((True, False), (False, True)):
        K.QTimer.singleShot(200, lambda: ayarla(cekilen, tamam))
        st.kukla_buk()
        assert len(s.katmanlar) == 2 and kol.gorunur
    K.QTimer.singleShot(200, lambda: ayarla(True, True))
    st.kukla_buk()
    assert [x.ad for x in s.katmanlar] == ["zemin", "kol", "kol (bükülmüş)"] and s.aktif == 2 and not s.katmanlar[1].gorunur
    yeni = s.katman()
    assert yeni.olcek == 0.5 and yeni.aci == 30
    b = K.dizi(K.birlestir([yeni], 400, 300)).astype(int)
    sabit = kol.matris().map(QPointF(80, 150)).toPoint()
    fark = np.abs(b - once)[sabit.y() - 8:sabit.y() + 8, sabit.x() - 8:sabit.x() + 8]
    assert np.percentile(fark, 90) <= 40 and np.abs(b - once).max() > 200
    cek(st, "90_bukme")
    st.git(-1)
    assert len(s.katmanlar) == 2 and s.katmanlar[1].gorunur
    kapat(st)


def test_ayarlar(d, cek):
    """Seviyeler, eğri, renk dengesi ve siyah beyaz: hesabı, paneli, dosyası ve PSD'den gelişi."""
    import struct

    import psdoku
    A = K.efekt

    def renk(tur, bgr, **d):
        p = np.array([[[*bgr, 255]]], np.uint8)
        A.ayar_uygula(p, A.ayar(tur, 1, 1, d), 1.0)
        return p[0, 0, :3].tolist()
    # seviyeler: uçlar siyah ve beyaz olur, orta ton açılır, çıkan aralık daralır
    assert renk("seviye", (40, 120, 200), koyu_uc=40, acik_uc=200) == [0, 128, 255] and renk("seviye", (128,) * 3, orta_ton=50)[0] > 170
    assert renk("seviye", (0, 128, 255), en_koyu=50, en_acik=200) == [50, 125, 200]
    # eğri: ortak çizgi hepsini, kırmızınınki yalnız kırmızıyı oynatır; ters çizgi negatif yapar
    assert renk("egri", (10, 100, 250), egri={"rgb": [[0, 1], [1, 0]]}) == [245, 155, 5]
    v = renk("egri", (128,) * 3, egri={"r": [[0, 0], [0.5, 0.75], [1, 1]]})
    assert v[:2] == [128, 128] and 188 <= v[2] <= 194, v
    # denge: gri kızarır ama parlaklığı aynı kalır; koyu yerin ayarı beyaza dokunmaz
    b, g, r = renk("denge", (128,) * 3, ok=100)
    assert r > 150 and g == b < 128 and abs(0.299 * r + 0.587 * g + 0.114 * b - 128) < 2 and renk("denge", (255,) * 3, gk=100, gm=-50) == [255] * 3
    # siyah beyaz: griler değişmez, her renk kendi kaydırıcısına uyar
    assert renk("sb", (77,) * 3) == [77] * 3 and renk("sb", (0, 0, 200), kirmizi=100) == [200] * 3 and renk("sb", (0, 0, 200), kirmizi=0) == [0] * 3
    assert renk("sb", (0, 200, 200), sari=50, kirmizi=300, yesil=300) == [100] * 3
    # otomatik: solgun resmin uçları bulunur; düz resimde bir şey yapmaz
    solgun = np.dstack([np.tile(np.linspace(60, 190, 400).round().astype(np.uint8), (300, 1))] * 3)
    st, s = pencere([K.Katman("solgun", 200, 150, K.qimage(solgun))])

    def son():
        return K.dizi(K.birlestir(s.katmanlar, 400, 300))[..., :3].astype(int)
    st.ayar_ekle("seviye")
    dugme = {b.text(): b for b in st.ayar_panel.findChildren(ulgenpanel.QPushButton)}
    dugme["Otomatik ayarla"].click()
    assert abs(s.katman().ayar["koyu_uc"] - 60) <= 2 and abs(s.katman().ayar["acik_uc"] - 190) <= 2 and np.ptp(son()) >= 250 and st.ayar_kutulari["koyu_uc"].deger() == s.katman().ayar["koyu_uc"]
    cek(st, "92_seviyeler")
    st.git(-1)
    assert s.katman().ayar["koyu_uc"] == 0
    assert A.seviye_bul(np.full((9, 9, 4), 128, np.uint8)) == (0, 255) == A.seviye_bul(np.zeros((9, 9, 4), np.uint8))
    # eğri panelde fareyle çekilir, kanal başına ayrı durur, geri alınır ve dosyada kalır
    st.ayar_ekle("egri")
    e, once = st.ayar_kutulari["egri"], son()
    QTest.mousePress(e, Qt.LeftButton, Qt.NoModifier, e._ekran((0.5, 0.5)).toPoint())
    suruk(e, e._ekran((0.5, 0.8)).toPoint())
    QTest.mouseRelease(e, Qt.LeftButton, Qt.NoModifier, e._ekran((0.5, 0.8)).toPoint())
    assert len(s.katman().ayar["egri"]["rgb"]) == 3 and son().mean() > once.mean() + 30
    QTest.qWait(600)
    cek(st, "93_egri")
    st.ayar_bolum["egri"] = 1
    st._ayar_goster(s.katman())
    assert st.ayar_kutulari["egri"].n is s.katman().ayar["egri"]["r"] and len(s.katman().ayar["egri"]["r"]) == 2
    QTest.qWait(50)
    next(b for b in st.ayar_panel.findChildren(ulgenpanel.QPushButton) if b.text() == "Kontrastı artır" and b.isVisible()).click()
    assert len(s.katman().ayar["egri"]["r"]) == 4
    st.adim()
    K.proje_yaz(d / "e.fdk", 400, 300, s.katmanlar)
    assert K.proje_oku(d / "e.fdk")[2][-1].ayar == s.katman().ayar
    st.git(-1)
    assert len(s.katman().ayar["egri"]["r"]) == 2 and len(s.katman().ayar["egri"]["rgb"]) == 3
    st.git(-1)
    assert np.array_equal(son(), once)
    for tur, ad in (("denge", "94_denge"), ("sb", "95_siyah_beyaz")):
        st.ayar_ekle(tur)
        cek(st, ad)
    st.ayar_ekle("denge")
    assert [a for a in st.ayar_kutulari] == ["ok", "oy", "om"], "orta tonlarla açılır"
    # PSD
    D = psdoku._Dosya.__new__(psdoku._Dosya)
    D.w, D.h, D.kip, D.uyarilar = 10, 10, 3, {}
    levl = struct.pack(">H", 2) + struct.pack(">5H", 10, 240, 5, 250, 200) + struct.pack(">5H", 0, 255, 0, 255, 100) * 28
    v = D.ayar({"ek": {b"levl": levl}})
    assert (v["koyu_uc"], v["acik_uc"], v["en_koyu"], v["en_acik"], v["orta_ton"]) == (10, 240, 5, 250, 50) and not D.uyarilar
    curv = struct.pack(">BHI", 0, 1, 0b101) + struct.pack(">H6H", 3, 0, 0, 200, 128, 255, 255) + struct.pack(">H4H", 2, 20, 0, 255, 255)
    v = D.ayar({"ek": {b"curv": curv}})["egri"]
    assert np.allclose(v["rgb"][1], [128 / 255, 200 / 255], atol=1e-3) and abs(v["g"][0][1] - 20 / 255) < 1e-3 and v["r"] == [[0, 0], [1, 1]]
    v = D.ayar({"ek": {b"blnc": struct.pack(">9hBx", 1, 2, 3, 4, 5, 6, 7, 8, 9, 1)}})
    assert (v["gk"], v["oy"], v["pm"]) == (1, 5, 9) and D.ayar({"ek": {b"nvrt": b""}})["egri"]["rgb"] == [[0, 1], [1, 0]]
    kapat(st)


def test_karisim(d, cek):
    """Hesapla karışan kipler: formül, saydamlık, klasör, dosya, PSD adı ve listede gezerken deneme."""
    import karisim
    import psdoku
    assert sorted(a for _, L in karisim.OBEKLER for a in L) == sorted(K.TUM_KARISIM) and set(psdoku.KIP.values()) == set(K.TUM_KARISIM)

    def kar(alt, ust, ad, opaklik=1.0):
        L = [kare("alt", 50, 50, alt), kare("ust", 50, 50, ust)]
        L[1].karisim, L[1].opaklik = ad, opaklik
        return K.birlestir(L, 100, 100).pixelColor(50, 50)

    def yakin(r, *rgb):
        return max(abs(a - b) for a, b in zip(r.getRgb(), rgb)) <= 2
    a, u = "#c86432", "#64c8b4"  # 200 100 50, 100 200 180
    for ad, sonuc in {"Doğrusal yakma": (45, 45, 0), "Doğrusal ışık": (145, 245, 155), "Nokta ışık": (200, 145, 105), "Sert karışım": (255, 255, 0), "Çıkar": (100, 0, 0), "Böl": (255, 128, 71),
                      "Canlı ışık": (184, 232, 85), "Koyu renk": (200, 100, 50), "Açık renk": (100, 200, 180), "Işık ekle": (255, 255, 230), "Dışlama": (143, 143, 159)}.items():
        assert yakin(kar(a, u, ad), *sonuc), (ad, kar(a, u, ad).getRgb())
    isik = lambda r: 0.3 * r.red() + 0.59 * r.green() + 0.11 * r.blue()  # noqa: E731
    for ad in ("Yalnız ton", "Yalnız doygunluk", "Yalnız renk"):
        assert abs(isik(kar(a, u, ad)) - isik(QColor(a))) < 2, ad
    assert abs(isik(kar(a, u, "Yalnız parlaklık")) - isik(QColor(u))) < 2 and yakin(kar("#808080", "#808080", "Yalnız renk"), 128, 128, 128)
    assert yakin(kar(a, u, "Çıkar", 0.5), 150, 50, 25) and yakin(kar("#00000000", u, "Çıkar"), 100, 200, 180), "boş yerde katmanın kendisi görünür"
    k = kar("#80c86432", "#8064c8b4", "Yalnız renk")
    assert abs(k.alpha() - 191) <= 2 and max(k.red(), k.green(), k.blue()) <= 255
    # efektli, kırpılı ve klasördeki katmanda da işler; dosyada kalır
    st, s = pencere([kare("alt", 200, 150, a, 400, 300), kare("ust", 150, 150, u)])
    s.katmanlar[1].karisim = "Çıkar"
    s.aktif = 1
    st.adim()

    def nokta(x, y):
        return K.birlestir(s.katmanlar, 400, 300).pixelColor(x, y)
    assert yakin(nokta(150, 150), 100, 0, 0) and yakin(nokta(300, 150), 200, 100, 50)
    ust = s.katmanlar[1]
    ust.stil = K.efekt.stil({"kontur": {"ac": True, "kalinlik": 10, "renk": "#64c8b4"}})
    assert yakin(nokta(95, 150), 100, 0, 0) and yakin(nokta(80, 150), 200, 100, 50)
    ust.stil = None
    K.proje_yaz(d / "k.fdk", 400, 300, s.katmanlar)
    assert K.proje_oku(d / "k.fdk")[2][1].karisim == "Çıkar"
    s.birlikte = [ust]
    st.klasore_koy()
    ust = s.katmanlar[1]
    ust.karisim = "Normal"
    st._karisim_yaz("Yalnız parlaklık")
    assert abs(isik(nokta(150, 150)) - isik(QColor(u))) < 2
    # ekrandaki ile dışa aktarılan aynı; boyarken yalnız değişen yer çizilse de
    s.klasor, s.birlikte = None, []
    st.git(-1)
    st.git(-1)
    s.aktif = 1
    s.katmanlar[1].karisim = "Nokta ışık"
    st._arac("firca")
    s.boy, s.renk = 20, QColor("#ff00ff")
    s.grab()
    QTest.mousePress(s, Qt.LeftButton, Qt.NoModifier, ekran(s, 120, 150))
    suruk(s, ekran(s, 160, 170))
    s.grab()
    bir = K.dizi(s.grab().toImage().convertToFormat(K.BICIM))[..., :3].astype(int)
    s.birlesim.birak()
    iki = K.dizi(s.grab().toImage().convertToFormat(K.BICIM))[..., :3].astype(int)
    assert np.abs(bir - iki).max() <= 2
    QTest.mouseRelease(s, Qt.LeftButton, Qt.NoModifier, ekran(s, 160, 170))
    # listede gezmek dener, kapatmak geri alır, seçmek tek adım yapar
    st._arac("tasi")
    st.diger_d.click()
    c, n = st.karisim, len(st.gecmis)
    c.showPopup()
    c.highlighted[int].emit(c.findText("Böl"))
    assert s.katman().karisim == "Böl"
    c.highlighted[int].emit(c.findText("Açar"))
    assert s.katman().karisim == "Böl", "başlık kip değildir"
    QTest.qWait(200)
    if (p := c.view().window()) is not st:
        cek(p, "96_karisim_listesi")
    c.hidePopup()
    assert s.katman().karisim == "Nokta ışık" and len(st.gecmis) == n
    c.setCurrentText("Yalnız renk")
    c.activated[str].emit("Yalnız renk")
    assert s.katman().karisim == "Yalnız renk" and len(st.gecmis) == n + 1 and "boyar" in st.karisim_ne.text()
    st.diger_d.click()
    kapat(st)


def test_isikfirca(d, cek):
    """Aç / koyulaştır: vuruşun içinde birikmez, Alt tersini yapar, seçime ve saydamlığa uyar, siyahla beyazı bozmaz, geri alınır."""
    im = K.bos(400, 300)
    a = K.dizi(im)
    a[..., :3], a[..., 3] = np.linspace(0, 255, 400, dtype=np.uint8)[None, :, None], 255
    a[:, :, 2] = np.minimum(a[:, :, 2], 180)
    a[200:] = a[200:] // 2  # yarı saydam şerit
    st, s = pencere([K.Katman("foto", 200, 150, im)])
    st._arac("isikfirca")
    assert not st.isik_yon.isHidden() and not st.isik_guc.isHidden() and st.renk.isHidden()
    cek(st, "97_isik_firca")
    s.boy, s.yumusak, once = 60, 0.5, a.copy()

    def su():
        return K.dizi(s.katman().im)[:, :400].copy()

    def sur(*n, mod=Qt.NoModifier):
        QTest.mousePress(s, Qt.LeftButton, mod, ekran(s, *n[0]))
        for q in n[1:]:
            suruk(s, ekran(s, *q), mod)
        QTest.mouseRelease(s, Qt.LeftButton, mod, ekran(s, *n[-1]))
    sur((20, 100), (380, 100))
    bir = su()
    assert (bir[100, 60:340, 0] > once[100, 60:340, 0]).all() and (bir[:60] == once[:60]).all() and bir[100, 399, 0] == 255
    assert (np.diff(bir[100, 40:360, 0].astype(int)) >= 0).all(), "ton sırası bozulmaz"
    st.git(-1)
    assert (su() == once).all()
    sur((20, 100), (380, 100), (20, 100), (380, 100))
    assert abs(su()[100, 60:340].astype(int) - bir[100, 60:340]).max() <= 1, "aynı vuruşta üst üste binmez"
    sur((20, 100), (380, 100))
    assert su()[100, 200, 0] > bir[100, 200, 0], "ikinci vuruş ekler"
    st.git(-2)
    sur((20, 100), (380, 100), mod=Qt.AltModifier)
    assert (su()[100, 60:340, 0] < once[100, 60:340, 0]).all(), "Alt koyulaştırır"
    st.git(-1)
    st.isik_yon.setCurrentIndex(1)
    st.isik_guc.cubuk.setValue(80)
    st.isik_yer.setCurrentIndex(st.isik_yer.findData("acik"))
    assert s.koyult and s.isik_guc == 0.8 and s.isik_yer == "acik"
    sur((20, 250), (380, 250))
    x, fark = su(), once[250, :, 0].astype(int) - su()[250, :, 0]
    assert fark[340] > 25 > 3 > fark[60] >= 0 and (x[..., 3] == once[..., 3]).all() and (x[..., :3] <= x[..., 3:]).all()
    st.git(-1)
    m = np.zeros((300, 400), np.uint8)
    m[:, 200:] = 255
    s.sec(m)
    sur((20, 100), (380, 100))
    x = su()
    assert (x[:, :200] == once[:, :200]).all() and (x[100, 250:350] != once[100, 250:350]).any()
    s.sec(None)
    # ekrandaki parça parça çizim baştan çizilenle aynı
    s.repaint()
    g = s.grab().toImage()
    s.birlesim.birak()
    s.repaint()
    assert g == s.grab().toImage()
    # hız: büyük resim, büyük fırça
    import time
    b = np.random.default_rng(0).integers(0, 256, (4000, 6000, 4), np.uint8)
    b[..., 3] = 255
    v = K.isikfirca.Vurus(b, False, "her", 0.3, 0.5)
    t = time.perf_counter()
    for i in range(20):
        v.cizgi((1000 + i * 30, 1000), (1030 + i * 30, 1000), 300, 300)
    print("açma fırçası, 600 piksellik (ms):", round((time.perf_counter() - t) * 50))
    kapat(st)


def test_gecis(d, cek):
    """Geçiş aracı: yeni katmana ya da maskeye; yeniden sürükleyince yerine geçer, tıklama iz bırakmaz, seçime ve Shift'e uyar."""
    import time
    st, s = pencere([kare("alt", 200, 150, "#2060ff", 400, 300), kare("foto", 200, 150, "#ff4020", 400, 300)])
    st._arac("gecis")
    st._renk_yaz(QColor("#ffff00"))
    assert not st.gecis_is.isHidden() and not st.renk.isHidden() and st.gecis_son_d.isHidden() and st.boy.isHidden()

    def im(i=-1):
        return K.dizi(s.katmanlar[i].im)[:, :400].astype(int)
    adim = st.sira
    QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, ekran(s, 50, 50))
    assert len(s.katmanlar) == 2 and st.sira == adim and s.aktif == 1, "tıklama iz bırakmaz"
    cek_sur(s, (100, 150), (300, 150))
    assert len(s.katmanlar) == 3 and s.katman().ad == "Renk geçişi" and st.sira == adim + 1
    a = im()
    assert a[10, 50].tolist() == [0, 255, 255, 255] and a[10, 350].tolist() == [0, 0, 0, 0] and abs(a[:, 200, 3].mean() - 127.5) < 2
    assert (a[..., :3] <= a[..., 3:]).all() and (np.diff(a[:, :, 3].mean(0)) <= 0.5).all()
    # yeniden sürükleme aynı katmanda, geri alma ilk hâline döner
    st.gecis_saydam.setChecked(False)
    assert not st.gecis_son_d.isHidden()
    st._gecis_son_yaz(QColor("#0000ff"))
    cek_sur(s, (200, 20), (240, 280), Qt.ShiftModifier)
    assert len(s.katmanlar) == 3 and st.sira == adim + 2 and (im()[..., 3] == 255).all() and im()[5, 5].tolist() == [0, 255, 255, 255] and im()[295, 5].tolist() == [255, 0, 0, 255]
    assert np.ptp(im()[150, :, 1]) <= 1, "Shift: tam dik"
    st.git(-1)
    assert (im() == a).all()
    cek_sur(s, (100, 150), (300, 150))
    assert len(s.katmanlar) == 4, "geri alınan geçiş artık başka bir iş, üstüne yazılmaz"
    st.git(adim - st.sira)
    # seçim ve daire
    m = np.zeros((300, 400), np.uint8)
    m[:, 200:] = 255
    s.sec(m)
    st.gecis_tur.setCurrentIndex(1)
    cek_sur(s, (200, 150), (200, 50))
    a = im()
    assert (a[:, :200] == 0).all() and a[150, 205, 1] > 230 and a[150, 380].tolist() == [255, 0, 0, 255] and abs(a[150, 260] - a[90, 201]).max() <= 6
    s.sec(None)
    st.git(adim - st.sira)
    # yavaşça gizle: maske; yeniden sürüklenince ilk maskeden hesaplanır
    st.gecis_tur.setCurrentIndex(0)
    st.gecis_is.setCurrentIndex(st.gecis_is.findData("gizle"))
    assert st.renk.isHidden() and st.gecis_saydam.isHidden() and st.gecis_son_d.isHidden()
    s.aktif = 1
    st._yenile()
    temel = np.full((300, 400), 255, np.uint8)
    temel[:50] = 0
    s.katman().maske = K.maske_resmi(temel)
    s.katman().degisti()
    st.adim()

    def maske():
        return K.dizi(s.katman().maske)[:, :400].astype(int)
    for x in (100, 60):
        cek_sur(s, (x, 150), (x + 200, 150))
    m = maske()
    assert len(s.katmanlar) == 2 and (m[:50] == 0).all() and m[100, 40] == 255 and m[100, 280] == 0 and abs(m[60:, 160].mean() - 127.5) < 3
    assert (im(1)[..., 3] == 255).all(), "resme dokunulmaz"
    r = K.birlestir(s.katmanlar, 400, 300)
    assert r.pixelColor(20, 200).red() > 250 and r.pixelColor(390, 200).blue() > 250
    # sürüklerken canlı görünür ve bırakılmadan silinen katmanda patlamaz
    QTest.mousePress(s, Qt.LeftButton, Qt.NoModifier, ekran(s, 100, 150))
    suruk(s, ekran(s, 300, 200))
    QTest.qWait(30)
    assert (maske() != m).any()
    cek(st, "98_gecis")
    st.git(-1)
    QTest.mouseRelease(s, Qt.LeftButton, Qt.NoModifier, ekran(s, 300, 200))
    st.git(adim - st.sira)
    b = np.zeros((4000, 6000, 4), np.uint8)
    t = time.perf_counter()
    K.gecisarac.boya(b, K.QTransform(), QPointF(500, 500), QPointF(5000, 3000), False, QColor("red"), None)
    print("24 MP geçiş (ms):", round((time.perf_counter() - t) * 1000))
    kapat(st)


def test_filtre(d, cek):
    """Filtreler pikselleri değiştirmez; dosyada kalır, sonradan ayarlanır, geri alınır; küçük kopyada da aynı görünür; boyarken bir kez hesaplanır."""
    import time
    import cv2
    import suzgec
    g = np.random.default_rng(3).integers(0, 256, (12, 16, 3), np.uint8)
    a = np.dstack([cv2.resize(g, (1600, 1200), interpolation=cv2.INTER_CUBIC), np.full((1200, 1600), 255, np.uint8)])
    a[:, :, 3][:200] = 0
    a[:200, :, :3] = 0
    im = K.bos(1600, 1200)
    K.dizi(im)[:, :1600] = a
    assert set(ulgenpanel.FILTRELER) == set(suzgec.SUZGEC)
    for tur in suzgec.SUZGEC:
        e = suzgec.oku({tur: {"ac": True}})
        tam = suzgec.uygula(a, e, 1)
        assert tam.shape == a.shape and (tam != a).any() and (tam[..., :3] <= tam[..., 3:]).all(), tur
        if tur not in ("mozaik", "karakalem"):
            k = [cv2.resize(x, (400, 300), interpolation=cv2.INTER_AREA).astype(int) for x in (tam, a)]
            kucuk = suzgec.uygula(np.uint8(k[1]), e, 0.25)
            fark = abs(kucuk - k[0]).mean() if tur != "gren" else abs((kucuk - k[1])[60:, :, 1].std() / (k[0] - k[1])[60:, :, 1].std() - 1) * 4  # tanelerin yeri değil, gücü aynı
            assert fark < 1.5, (tur, fark)
    assert suzgec.acik(suzgec.oku({"bulanik": {"ac": True, "yaricap": 1e9}, "yok": 3}))["bulanik"]["yaricap"] == 200 and suzgec.acik(suzgec.oku("bozuk")) is None

    st, s = pencere([kare("zemin", 800, 600, "#204060", 1600, 1200), K.Katman("foto", 800, 600, im)], 1600, 1200)
    s.aktif = 1
    st._yenile()
    assert not st.filtre_d.isHidden() and st.filtre_d.text() == "Filtre ekle"
    # pencere: canlı dener, vazgeçince geri döner, kabul edince geri alınabilir
    k = s.katman()
    ham, adim = K.dizi(k.im)[:, :1600].copy(), st.sira

    def pencerede(is_, kabul):
        def f():
            p = st.findChildren(ulgenpanel.FiltrePenceresi)[-1]
            is_(p)
            p.accept() if kabul else p.reject()
        K.QTimer.singleShot(100, f)
        st.filtre_d.click()

    def ac(p):
        p.kutular["bulanik"].click()
        assert s.katman().suzgec["bulanik"]["yaricap"] == 12
        p.kutular["gren"].click()
        cek(p, "99_filtre_pencere")
    pencerede(ac, False)
    assert s.katman().suzgec is None and st.sira == adim
    pencerede(ac, True)
    assert set(s.katman().suzgec) == {"bulanik", "gren"} and st.sira == adim + 1 and st.filtre_d.text() == "Filtreleri değiştir" and "Bulanıklık" in st.filtre_d.alt
    assert (K.dizi(s.katman().im)[:, :1600] == ham).all(), "pikseller durur"
    r = K.birlestir(s.katmanlar, 1600, 1200)
    d1 = Path(d) / "filtre.fdk"
    K.proje_yaz(str(d1), 1600, 1200, s.katmanlar)
    _, _, L = K.proje_oku(str(d1))
    assert L[1].suzgec == s.katman().suzgec and L[0].suzgec is None and K.birlestir(L, 1600, 1200) == r
    # maske ve resim boyama: ekrandaki sonuç baştan çizilenle aynı, filtre her harekette yeniden hesaplanmaz
    say, asil = [], suzgec.uygula
    suzgec.uygula = lambda *x: say.append(x[2]) or asil(*x)
    try:
        for maske in (False, True):
            if maske:
                st.maske_ekle()
            st._arac("silgi")
            s.boy = 200
            s.repaint()
            say.clear()
            cek_sur(s, (400, 700), (1000, 800))
            s.repaint()
            assert len(say) <= 1, say
            assert not s.katman().ham
            g1 = s.grab().toImage()
            s.birlesim.birak()
            s.repaint()
            assert g1 == s.grab().toImage()
    finally:
        suzgec.uygula = asil
    cek(st, "99_filtre")
    # yazıda filtre yok; seçimden katman filtreyi taşır
    m = np.zeros((1200, 1600), np.uint8)
    m[300:600, 300:900] = 255
    s.sec(m)
    st.secimden_katman()
    assert set(s.katman().suzgec) == {"bulanik", "gren"} and s.katman().im.width() == 600
    st.alta_birlestir()
    assert s.katman().suzgec is None
    # yapay zekâ bağlantısı
    import yapay
    yapay.denetle({"filtre": {"parla": {"guc": 80}}}, yapay.nesne(filtre=yapay.FILTRE))
    yapay._degistir({"bolum": "studyo"}, s.katmanlar, s.katmanlar[0], filtre={"parla": {"guc": 80}})
    assert set(s.katmanlar[0].suzgec) == {"parla"} and s.katmanlar[0].suzgec["parla"]["guc"] == 80
    yapay._degistir({"bolum": "studyo"}, s.katmanlar, s.katmanlar[0], filtre={"parla": {"ac": False}})
    assert s.katmanlar[0].suzgec is None
    b = np.random.default_rng(0).integers(0, 256, (1200, 1600, 4), np.uint8)
    b[..., 3] = 255
    sure = {}
    for tur in suzgec.SUZGEC:
        t = time.perf_counter()
        suzgec.uygula(b, suzgec.oku({tur: {"ac": True}}), 0.5)
        sure[tur] = round((time.perf_counter() - t) * 1000)
    print("filtre, ekran boyunda (ms):", sure)
    kapat(st)


def test_cift(d, cek):
    """Çift pozlama: kişi maskelenir, ikinci fotoğraf yalnız silüetin koyu yerlerinde görünür; tek adımda geri alınır; kişi bulunamazsa söyler."""
    im = K.bos(400, 300)
    im.fill(QColor("#303030"))
    foto = K.bos(200, 100)
    foto.fill(QColor("#e02020"))
    yol = str(Path(d) / "orman.png")
    foto.save(yol)
    m = np.zeros((300, 400), np.uint8)
    m[50:250, 100:200] = 255
    asil, bildirim = K.arkaplan.konu_maskesi, []
    st, s = pencere([K.Katman("portre", 200, 150, im)])
    st.bildir = bildirim.append
    try:
        K.arkaplan.konu_maskesi = lambda a: m
        st.cift_pozlama(yol)
        assert [k.ad for k in s.katmanlar] == ["Zemin", "portre", "Siyah beyaz", "Kişinin koyuluğu", "orman"] and st.sira == 1 and s.aktif == 4 and s.arac == "tasi"
        f = s.katman()
        assert f.kirp and f.karisim == "Ekran (aç)" and f.olcek == 2 and (f.x, f.y) == (150, 150), "ikinci fotoğraf silüeti tam örter"
        r = K.birlestir(s.katmanlar, 400, 300)
        assert r.pixelColor(150, 150).red() > 200 > 80 > r.pixelColor(150, 150).green() and r.pixelColor(50, 50).name() == "#f1eee8"
        cek(st, "92_cift")
        st.git(-1)
        assert len(s.katmanlar) == 1 and not s.katman().maske
        K.arkaplan.konu_maskesi = lambda a: None
        st.cift_pozlama(yol)
        assert len(s.katmanlar) == 5 and not s.katmanlar[1].maske and "bulunamadı" in bildirim[-1]
        s.aktif = 1
        st._yenile()
        st.kilitle()
        st.cift_pozlama(yol)
        assert len(s.katmanlar) == 5, "kilitli katmana dokunmaz"
    finally:
        K.arkaplan.konu_maskesi = asil
    kapat(st)


def test_menuler(d, cek):
    """Menüde yalnız seçili katmana uyan satırlar görünür; kısayollar ve komut arama hepsini bulur. Sağ panelde de yalnız işe yarayan düğmeler durur."""
    im = K.bos(400, 300)
    im.fill(QColor("#8090a0"))
    ayar = K.Katman("Işık", 200, 150)
    ayar.ayar = K.efekt.ayar("isik", 400, 300)
    yazi = K.Katman("Yazı", 200, 150, yazi={"metin": "Yazı", "font": "Inter", "boy": 60, "renk": "#ffffff", "kalin": True, "italik": False})
    st, s = pencere([K.Katman("foto", 200, 150, im), ayar, yazi, K.sekil_katmani("Kare", "dikdortgen", QPointF(20, 20), QPointF(90, 90), 4, True, QColor("#e8a33d"))])
    menuler = {a.text().replace("&", ""): a.menu() for a in st.menuBar().actions()}

    def satirlar(m):
        m.aboutToShow.emit()
        L = [e.text() for e in m.actions() if e.isVisible() and not e.isSeparator()]
        m.aboutToHide.emit()
        assert all(e.isVisible() for e in m.actions()), "gizli eylemin kısayolu çalışmaz"
        return L

    def sec(i):
        s.aktif, s.birlikte, s.klasor = i, [], None
        st._yenile()
        return satirlar(menuler["Katman"])

    def dugmeler():
        return [b.text() for b in st.katman_dugme if not b.isHidden()]
    L = sec(0)
    assert len(L) <= 13 and {"Arka planı sil", "Maske", "Çevir ve bük", "Filtre ve efekt"} <= set(L) and not {"Yazıyı düzenle...", "Resme çevir", "Alttakiyle birleştir"} & set(L), L
    assert satirlar(st.maske_menu) == ["Maske ekle"] and "Perspektifi sıfırla" not in satirlar(st.cevir_menu)
    L = sec(1)
    assert "Maske" in L and not {"Çevir ve bük", "Arka planı sil"} & set(L) and dugmeler() == ["Bir yerini gizle"], L
    L = sec(2)
    assert L[:3] == ["Yazıyı düzenle...", "Yazıyı şekle çevir", "Resme çevir"] and not {"Maske", "Arka planı sil"} & set(L) and dugmeler() == ["Efekt ekle"], L
    assert "Yatay çevir" not in satirlar(st.cevir_menu)
    L = sec(3)
    assert L[0] == "Resme çevir" and "Yazıyı düzenle..." not in L and "Yatay çevir" in satirlar(st.cevir_menu), L
    # maske, kilit ve klasör
    sec(0)
    st.maske_ekle()
    assert satirlar(st.maske_menu) == ["Saç kenarını incelt...", "Maskeyi ters çevir", "Maskeyi sil"] and dugmeler()[1:3] == ["Maskeyi boya", "Maskeyi sil"]
    st.kilitle()
    L = satirlar(menuler["Katman"])
    assert "Kilidi aç" in L and not {"Maske", "Çevir ve bük", "Arka planı sil"} & set(L), L
    st.kilitle()
    s.birlikte = s.katmanlar[2:]
    st.klasore_koy()
    L = satirlar(menuler["Katman"])
    assert not {"Maske", "Resme çevir", "Çevir ve bük"} & set(L) and "Alttakiyle birleştir" in L and st.is_kart.isHidden(), L
    st.diger_d.click()
    assert st.karisim.currentText() == "Geçirgen" and st.karisim_ne.text() and not st.karisim_kart.isHidden() and st.sinir_d.isHidden()
    st.diger_d.click()
    assert st.karisim_kart.isHidden()
    assert set(ulgenpanel.KARISIM_NE) == {klasor.GECIRGEN, *K.TUM_KARISIM} and set(ulgenpanel.EFEKTLER) == set(K.efekt.STIL) and set(ulgenpanel.AYAR_NE) == set(K.efekt.AYARLAR)
    # seçim menüsü ve üst şerit
    sec(0)
    assert satirlar(menuler["Seçim"]) == ["Tümünü seç", "Bu renkteki her yeri seç"]
    st.secim_yap(np.full((300, 400), 255, np.uint8))
    assert len(satirlar(menuler["Seçim"])) == 10
    st.secim_yap(None)
    for k in st.e_arac:
        st._arac(k)
        assert st.arac_ipucu.metin, k
    # menü kapanırken durumu değişen satır doğru gelir; açıklaması olan her satır menüde var
    st.VERI = d
    st._kisayol_kur()
    adlar = {k.split("/", 1)[1] for k in st.komutlar}
    alt = {"Maske", "Eklentiler", "Filtre ve efekt"}
    assert set(ulgenpanel.IPUCLARI) <= adlar | alt and set(ulgenpanel.ESKI_ADLAR.values()) <= adlar and not set(ulgenpanel.ESKI_ADLAR) & adlar
    # eski ada verilmiş kısayol yeni adda da geçerli
    st._ini(st.KISAYOL, {"Katman/Kukla bükme": "Ctrl+Alt+K", "Seçim/Fırça rengiyle doldur": "Ctrl+Alt+D"})
    st._kisayol_kur()
    assert st.komutlar["Katman/Kukla gibi bük"].shortcut().toString() == "Ctrl+Alt+K" and st.komutlar["Seçim/Renkle doldur"].shortcut().toString() == "Ctrl+Alt+D"
    st._ini(st.KISAYOL, {})
    cek(st, "91_sade")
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
        for ad, f in (("etiket", lambda: test_etiket(Path(d), cek)), ("efekt", lambda: test_yeni_efektler(Path(d), cek)), ("sinir", lambda: test_sinir(Path(d), cek)), ("miknatis", lambda: test_miknatis(Path(d), cek)), ("sac", lambda: test_sac(Path(d), cek)), ("klon", lambda: test_klon_perspektif(Path(d), cek)), ("bukme", lambda: test_bukme(Path(d), cek)), ("ayarlar", lambda: test_ayarlar(Path(d), cek)), ("karisim", lambda: test_karisim(Path(d), cek)), ("isikfirca", lambda: test_isikfirca(Path(d), cek)), ("gecis", lambda: test_gecis(Path(d), cek)), ("filtre", lambda: test_filtre(Path(d), cek)), ("cift", lambda: test_cift(Path(d), cek)), ("menuler", lambda: test_menuler(Path(d), cek))):
            if not sys.argv[2:] or ad in sys.argv[2:]:
                f()
                print("tamam", ad)
