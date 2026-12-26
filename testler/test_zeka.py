# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekâ modellerinin kontrolleri. Çalıştır: python testler/test_zeka.py. Modeli olmayan parça atlanır."""
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QMessageBox

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import arkaplan
import islem
import uygulama
import zeka
from pencereler import BuyutPenceresi
from test_uygulama import bekle


def cizgili(h, w):
    y, x = np.mgrid[:h, :w]
    a = np.where(((x + y) // 24) % 2, 200, 60)
    return np.dstack([a, a * 0.8, 255 - a]).astype(np.uint8)


def test_nesne():
    temiz = cizgili(700, 900)
    for kanal in (3, 4):
        a = temiz.copy() if kanal == 3 else np.dstack([temiz[..., ::-1], np.full(temiz.shape[:2], 255, np.uint8)])
        m = np.zeros(temiz.shape[:2], np.uint8)
        cv2.circle(m, (300, 300), 40, 255, -1)
        cv2.circle(m, (860, 660), 30, 255, -1)  # köşede ikinci nesne
        a[m > 0] = 255
        a[m > 0, :3] = 10, 250, 10
        once = a.copy()
        zeka.nesne_sil(a, m)
        uzak = cv2.dilate(m, np.ones((25, 25), np.uint8)) == 0
        assert (a[uzak] == once[uzak]).all(), "nesnenin uzağına dokunulmaz"
        rgb = a if kanal == 3 else a[..., 2::-1]
        fark = np.abs(rgb[m > 0].astype(float) - temiz[m > 0]).mean()
        print(f"  {kanal} kanal, fark {fark:.1f}")
        assert fark < 40 and (kanal == 3 or (a[..., 3] == 255).all())
    kucuk, m = cizgili(60, 90), np.zeros((60, 90), np.uint8)  # 512'den küçük görüntü
    m[20:30, 30:50] = 255
    zeka.nesne_sil(kucuk, m)
    saydam = np.zeros((200, 200, 4), np.uint8)  # saydam katmanda çarpılmış renk bozulmaz
    saydam[50:150, 50:150] = 120, 110, 100, 255
    m = np.zeros((200, 200), np.uint8)
    m[90:100, 90:100] = 255
    zeka.nesne_sil(saydam, m)
    assert (saydam[..., :3] <= saydam[..., 3:]).all()
    model, zeka.NESNE = zeka.NESNE, Path("yok.onnx")  # model yoksa eski yöntem çalışır
    try:
        a = cizgili(300, 300)
        m = np.zeros((300, 300), np.uint8)
        m[100:120, 100:120] = 255
        a[m > 0] = 0
        zeka.nesne_sil(a, m)
        assert a[m > 0].min() > 20
    finally:
        zeka.NESNE = model


def nesneler():
    """Kare olmayan, dik fotoğraf: üstte kırmızı daire, altta mavi kutu."""
    a = np.full((900, 600, 3), (190, 185, 175), np.uint8)
    cv2.circle(a, (430, 200), 90, (200, 40, 40), -1, cv2.LINE_AA)
    cv2.rectangle(a, (80, 600), (300, 780), (30, 60, 170), -1)
    return a


def ortusme(m, renk):
    """Bulunan maskenin gerçek nesneyle örtüşmesi, 0..1."""
    a = nesneler()
    g, b = (np.abs(a.astype(int) - renk).sum(2) < 60), cv2.resize(m, (600, 900)) > 127
    return (g & b).sum() / (g | b).sum()


def test_kisi():
    """Bulunan yer fotoğrafta doğru yere, doğru sınıfla oturur; büyük karede küçük kalan kişiye yakından bakılır.

    Gerçek insan fotoğrafı depoya konmasın diye sınıfı renkten okuyan sahte model kullanılır; asıl modelin yalnız yüklendiği sınanır.
    """
    import onnxruntime
    assert arkaplan.kisi_maskesi(np.full((300, 400, 3), 90, np.uint8), "Yüz") is None
    renk = np.uint8([(120, 160, 190), (60, 35, 20), (205, 120, 90), (240, 190, 170), (40, 60, 140), (230, 220, 40)])  # sınıf sırasıyla
    kareler = []

    class Sahte:
        def __init__(self, *a, **k):
            pass

        def get_inputs(self):
            return [type("G", (), {"name": "x"})]

        def run(self, _, girdi):
            x = girdi["x"]
            assert x.shape == (1, 256, 256, 3) and x.dtype == np.float32 and 0 <= x.min() and x.max() <= 1
            kareler.append((x[0].argmax(2) != 2).mean())
            return [-40 * np.abs(x[..., None, :] - np.float32(renk) / 255).sum(-1)]
    kisi = np.full((600, 500, 3), renk[0], np.uint8)
    yerler = {"Saç": (1, 60, 180), "Yüz": (3, 180, 300), "Vücut teni": (2, 300, 360), "Kıyafet": (4, 360, 560)}
    for sinif, y0, y1 in yerler.values():
        kisi[y0:y1, 100:400] = renk[sinif]
    kisi[450:500, 200:300] = renk[5]  # takı: yalnız bütün kişide
    genis = np.full((1200, 2000, 3), renk[0], np.uint8)
    genis[600:, 700:1200] = kisi
    asil, onnxruntime.InferenceSession = onnxruntime.InferenceSession, Sahte
    try:
        for im, x0, y0 in ((kisi, 0, 0), (genis, 700, 600)):
            kareler.clear()
            m = {yer: arkaplan.kisi_maskesi(im, yer) for yer in arkaplan.KISI_YERI}
            assert all(a.shape == im.shape[:2] and a.dtype == np.uint8 for a in m.values())
            for yer, (_, ust, alt) in yerler.items():
                orta = y0 + (ust + alt) // 2, x0 + 150
                assert m[yer][orta] > 240 and m["Bütün kişi"][orta] > 240, (yer, im.shape)
                assert all(m[b][orta] < 15 for b in yerler if b != yer) and m[yer][y0 + 20, x0 + 20] < 15, (yer, im.shape)
            assert m["Kıyafet"][y0 + 475, x0 + 250] < 60 < 240 < m["Bütün kişi"][y0 + 475, x0 + 250]
        assert len(kareler) == 10 and kareler[1] > 3 * kareler[0], "küçük kişiye ikinci kez yakından bakılır"
        assert arkaplan.kisi_maskesi(np.where(genis == renk[3], renk[0], genis).astype(np.uint8), "Yüz") is None, "aranan yer yoksa None"
    finally:
        onnxruntime.InferenceSession = asil


def test_manzara_ve_derinlik():
    """Yalancı oturumla yerleştirme, gerçek modellerle açılma sınanır."""
    import onnxruntime
    im = np.zeros((600, 900, 3), np.uint8)
    im[:, 450:] = 200  # sağ yarı su

    class Sahte:
        def __init__(self, *a, **k):
            pass

        def get_inputs(self):
            return [type("G", (), {"name": "x"})]

        def run(self, _, girdi):
            x = girdi["x"]
            assert x.shape == (1, 513, 513, 3) and x.dtype == np.float32 and -1 <= x.min() and x.max() <= 1 and (x[0, 400:] == 0).all()
            s = np.zeros((1, 129, 129, 151), np.float32)
            s[..., 3], s[..., 22] = 5, np.where(x[0, ::4, ::4, 0] > 0.3, 10, 0)
            return [s]
    asil, onnxruntime.InferenceSession = onnxruntime.InferenceSession, Sahte
    try:
        m = arkaplan.manzara_maskesi(im, "Su")
        assert m.shape == im.shape[:2] and m[:, 480:].min() > 240 and m[:, :420].max() < 15
        assert arkaplan.manzara_maskesi(im, "Bina") is None
    finally:
        onnxruntime.InferenceSession = asil
    arkaplan.manzara_maskesi(im, "Yeşillik")
    for boy in ((300, 500), (120, 900)):
        d = arkaplan.derinlik(np.random.default_rng(0).integers(0, 255, (*boy, 3), np.uint8))
        assert d.shape == boy and d.dtype == np.uint8 and np.ptp(d) > 200


def test_tikla(d):
    f = d / "nesne.png"
    Image.fromarray(nesneler()).save(f)
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(1300, 900)
    w.show()
    w.konum_ac(f)
    bekle(lambda: w.foto and w.yol == f)
    t, L = w.tuval, 900

    def tikla(x, y, tus=Qt.NoModifier):
        QTest.mouseClick(t, Qt.LeftButton, tus, t.ekrana([x / L, y / L]).toPoint())

    maske = lambda i: (islem._maske_resmi(w.p["maskeler"][i]["png"]) * 255).astype(np.uint8)
    w.maske_dugme["Nesneye tıkla"].click()
    assert t.nesne_bekle and not w.p["maskeler"]
    w._arac("el")
    tikla(430, 200)
    assert not w.p["maskeler"], "araç değişince bekleyen tıklama iptal olur"
    w.maske_dugme["Nesneye tıkla"].click()
    QTest.qWait(700)  # gerçek kullanıcı, ekran netleşip ayar kaydedildikten sonra tıklar
    tikla(430, 200)
    assert len(w.p["maskeler"]) == 1 and not t.nesne_bekle and w.nesne_ipucu.isVisible()
    print(f"  örtüşme {ortusme(maske(0), (200, 40, 40)):.2f}")
    assert ortusme(maske(0), (200, 40, 40)) > 0.9
    w._durdu()
    tikla(190, 690)  # aynı maskeye ikinci nesne
    assert len(w.p["maskeler"]) == 1 and maske(0)[785, 216] > 127 and maske(0)[227, 489] > 127, "ikinci tıklama birinciyi düşürmez"
    tikla(190, 690, Qt.AltModifier)
    assert [n[2] for n in w.p["maskeler"][0]["noktalar"]] == [True, True, False]
    assert ortusme(maske(0), (200, 40, 40)) > 0.9, "yalnız Alt ile tıklanan nesne çıkar"
    w._durdu()
    w._gecmise_git(-1)
    assert len(w.p["maskeler"][0]["noktalar"]) == 1
    # kırpılmış ve çevrilmiş fotoğrafta tıklanan yer kaymaz
    w.p["kirp"].update(kutu=[0.05, 0.4, 0.95, 1.0], aci=4.0)
    w._ekrani_yenile()
    w.maske_dugme["Nesneye tıkla"].click()
    tikla(190, 690)
    assert len(w.p["maskeler"]) == 2 and ortusme(maske(1), (30, 60, 170)) > 0.9
    w.maske_ekle("dogrusal")
    tikla(300, 700)
    assert len(w.p["maskeler"]) == 3 and len(w.p["maskeler"][1]["noktalar"]) == 1
    uyari, eski = [], (QMessageBox.warning, zeka.TIKLA)
    QMessageBox.warning, zeka.TIKLA = lambda *x: uyari.append(x[2]), (Path("yok.onnx"),)
    try:
        w.maske_dugme["Nesneye tıkla"].click()
        assert uyari and not t.nesne_bekle
    finally:
        QMessageBox.warning, zeka.TIKLA = eski
    w.close()


def test_buyut():
    im = cv2.GaussianBlur(cizgili(300, 270), (0, 0), 1)
    for kat in (2, 4):
        oranlar = []
        b = zeka.buyut(im, kat, oranlar.append)
        assert b.shape == (300 * kat, 270 * kat, 3) and oranlar[0] == 0 and oranlar == sorted(oranlar)
        fark = np.abs(cv2.resize(b, (270, 300), interpolation=cv2.INTER_AREA).astype(float) - im)
        print(f"  {kat} kat, geri küçültünce fark {fark.mean():.1f}")
        assert fark.mean() < 8
        ek = np.abs(np.diff(b.astype(float), axis=1)).mean((0, 2))  # parçaların birleştiği yerde iz olmaz
        assert ek[256 * kat - 1] < ek.max() * 1.05
    assert zeka.buyut(im[:5, :7], 2).shape == (10, 14, 3) and zeka.buyut(im[:5, :7], 1).shape == (5, 7, 3)
    im = np.full((300, 270, 3), (70, 90, 110), np.uint8)
    cv2.circle(im, (130, 150), 80, (200, 120, 60), -1, cv2.LINE_AA)
    cv2.putText(im, "TAYF", (60, 60), 1, 3, (240, 240, 240), 3, cv2.LINE_AA)
    grenli = np.clip(im + np.random.default_rng(3).normal(0, 12, im.shape), 0, 255).astype(np.uint8)
    b = zeka.buyut(grenli, 1)
    assert b.shape == im.shape and np.abs(b - im.astype(float)).mean() < 0.35 * np.abs(grenli - im.astype(float)).mean(), "gren azalır"
    oranlar = []
    b = zeka.buyut(grenli, 2, oranlar.append, temizle=True)
    assert b.shape == (600, 540, 3) and oranlar[0] == 0 and oranlar == sorted(oranlar) and max(oranlar) < 1
    assert b[480:580, 20:500].std((0, 1)).mean() < 0.7 * zeka.buyut(grenli, 2)[480:580, 20:500].std((0, 1)).mean(), "ön temizlik greni daha çok azaltır"
    try:
        zeka.buyut(np.zeros((6000, 6000, 3), np.uint8), 4)
        raise SystemExit("sığmayacak boyu kabul etti")
    except ValueError:
        pass


def test_pencere(d):
    f = d / "a.jpg"
    Image.fromarray(cizgili(600, 800)).save(f)
    w = uygulama.Pencere()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    w.konum_ac(f)
    bekle(lambda: w.foto and w.yol == f)
    w.p["kirp"]["kutu"] = [0.0, 0.0, 0.5, 0.5]
    b = BuyutPenceresi(w, (5000, 3000))
    assert b.kat() == 1 and not b.temizle.isEnabled() and b.secenek[2].isEnabled() and not b.secenek[4].isEnabled()

    def sec():
        p = a.activeModalWidget()
        assert "800 x 600" in [e.text() for e in p.findChildren(QLabel)]  # kırpılmış hâlin iki katı
        p.secenek[2].setChecked(True)
        assert p.temizle.isEnabled()
        p.accept()
    a = QApplication.instance()
    QTimer.singleShot(200, sec)
    w.e_buyut.trigger()
    bekle(lambda: w.yol == d / "a_2x.jpg", 60)
    with Image.open(d / "a_2x.jpg") as im:
        assert im.size == (800, 600), im.size  # kırpılmış 400 x 300'ün iki katı
    w.konum_ac(f)
    bekle(lambda: w.foto and w.yol == f)
    soru, QMessageBox.question = QMessageBox.question, lambda *a, **k: QMessageBox.Yes
    try:
        w.buyut(4)
        w.buyut(4)  # ikinci kez basmak durdurur
        bekle(lambda: w.buyuyen is None, 60)
        assert not (d / "a_4x.jpg").exists() and w.yol == f
    finally:
        QMessageBox.question = soru
    w.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        if zeka.NESNE.exists():
            test_nesne()
            print("tamam nesne")
        if all(f.exists() for f in zeka.TIKLA):
            test_tikla(Path(d))
            print("tamam tikla")
        test_kisi()
        test_manzara_ve_derinlik()
        print("tamam kisi")
        test_buyut()
        print("tamam buyut")
        test_pencere(Path(d))
        print("tamam pencere")
