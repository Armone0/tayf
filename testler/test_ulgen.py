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
            assert p.ayarlar["kabartma"].isHidden() and p.height() <= 640
            p._yaz("kabartma", "guc", 90)
            p._yaz("saten", "guc", 50)
            p.kutular["desen"].setChecked(True)
            QTest.qWait(50)
            assert not p.ayarlar["kabartma"].isHidden()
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


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(700)
        if cikti:
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("etiket", lambda: test_etiket(Path(d), cek)), ("efekt", lambda: test_yeni_efektler(Path(d), cek)), ("sinir", lambda: test_sinir(Path(d), cek)), ("miknatis", lambda: test_miknatis(Path(d), cek)), ("sac", lambda: test_sac(Path(d), cek))):
            if not sys.argv[2:] or ad in sys.argv[2:]:
                f()
                print("tamam", ad)
