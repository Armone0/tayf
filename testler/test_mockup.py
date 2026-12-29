# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mockup kontrolleri. Çalıştır: python testler/test_mockup.py [ekran görüntüsü klasörü]"""
import json
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QDialog

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import katman as K
import mockup
import mockuppencere
import uygulama
from test_uygulama import bekle, suruk


def dort_renk(w=600, h=800):
    """Sol üst kırmızı, sağ üst yeşil, sağ alt mavi, sol alt sarı; saydam değil."""
    a = np.zeros((h, w, 4), np.uint8)
    a[..., 3] = 255
    a[:h // 2, :w // 2, 0] = a[:h // 2, w // 2:, 1] = a[h // 2:, w // 2:, 2] = 255
    a[h // 2:, :w // 2, :2] = 255
    return a


def yer(ad, kucult, u, v):
    """Tasarım alanında (u, v)'ye (soldan, üstten) düşen resim pikseli."""
    *_, U, V, alan, (y0, x0), _ = mockup._yukle(ad, kucult)
    uzak = np.abs(U - u) + np.abs(1 - V - v) + (alan < 255) * 9
    y, x = np.unravel_index(uzak.argmin(), uzak.shape)
    return x + x0, y + y0


def test_hesap():
    t = dort_renk()
    for ad in mockup.URUNLER:
        d = {**mockup.ayar(ad), "yerlesim": "doldur", "boyut": 110}  # ucu görünmesin
        taban, ust = mockup.oturt(ad, t, d, 4)
        assert taban.shape == (450, 600, 3) and ust.shape == (450, 600, 4), ad
        for (u, v), en_cok in (((0.2, 0.2), (2,)), ((0.8, 0.2), (1,)), ((0.8, 0.8), (0,)), ((0.2, 0.8), (1, 2))):  # BGR
            x, y = yer(ad, 4, u, v)
            p = ust[y, x].astype(int)
            assert p[3] == 255 and min(p[i] for i in en_cok) > max(p[i] for i in range(3) if i not in en_cok) + 40, (ad, u, v, p)
        assert (ust[..., :3] <= ust[..., 3:]).all() and not ust[5, 5].any(), ad
        # tasarımsız ürün; ürün rengi yalnız gövdeyi, arka plan yalnız fonu değiştirir
        bos_, yok = mockup.oturt(ad, None, d, 4)
        assert np.array_equal(bos_, taban) and not yok.any()
        baska = mockup.oturt(ad, None, {**d, "renk": "#00ff00"}, 4)[0]
        fon = mockup.oturt(ad, None, {**d, "fon": "#0000ff"}, 4)[0]
        assert np.array_equal(baska[5, 5], taban[5, 5]) and (baska != taban).any(2).mean() > 0.003, ad
        assert not np.array_equal(fon[5, 5], taban[5, 5]) and fon[5, 5, 0] > fon[5, 5, 1] + 40, ad


def test_golge_ve_kirisik():
    """Kumaşta düz renk düz kalmaz, düz çizgi kıvrılır; ekran kendi ışığıyla parlar."""
    gri = np.full((800, 600, 4), (150, 150, 150, 255), np.uint8)
    d = {**mockup.ayar("tisort"), "yerlesim": "doldur", "boyut": 120}
    ust = mockup.oturt("tisort", gri, d, 2)[1]
    ic = ust[..., 3] == 255
    assert ust[ic][:, 0].std() > 2, "kumaşın gölgesi tasarımda görünmeli"
    *_, U, V, alan, _, _ = mockup._yukle("tisort", 2)
    sapma = []
    for v in (0.3, 0.45, 0.6, 0.75):  # kırışık her yerde aynı derinlikte değil
        satir = np.abs(V - v).argmin(0)[20:-20]
        sapma.append(np.abs(satir - np.polyval(np.polyfit(np.arange(len(satir)), satir, 1), np.arange(len(satir)))).max())
    assert max(sapma) >= 1.5, "çizgi kumaşla kıvrılmalı"
    x, y = yer("telefon", 4, 0.5, 0.35)
    assert abs(int(mockup.oturt("telefon", gri, mockup.ayar("telefon"), 4)[1][y, x, 1]) - 150) < 25


def test_yerlesim():
    t, d = dort_renk(800, 800), mockup.ayar("kupa")
    dolu = {k: (mockup.oturt("kupa", t, {**d, **e}, 4)[1][..., 3] > 127).sum() for k, e in (
        ("sigdir", {}), ("doldur", {"yerlesim": "doldur"}), ("yarim", {"boyut": 50}))}
    assert dolu["yarim"] < dolu["sigdir"] * 0.3 < dolu["doldur"] * 0.3, dolu
    # sağa kaydırılan tasarımın ortası da sağa gider, dönen tasarımın sol üstü yukarı ortaya
    x, y = yer("kupa", 4, 0.75, 0.5)
    o = mockup.oturt("kupa", t, {**d, "boyut": 30, "x": 0.25}, 4)[1]
    ys, xs = np.nonzero(o[..., 3] > 127)
    assert abs(xs.mean() - x) < 6 and abs(ys.mean() - y) < 6
    x, y = yer("kutu", 4, 0.5, 0.3)
    p = mockup.oturt("kutu", t, {**mockup.ayar("kutu"), "aci": 45, "boyut": 100}, 4)[1][y, x]
    assert p[2] > 150 and p[0] < 100 or p[1] > 150 and p[0] < 100, p
    # beyaz zemin gizlenir, beyaz üstünde görünüş değişmez
    b = np.full((60, 60, 4), 255, np.uint8)
    b[20:40, 20:40, :3] = 200, 30, 90
    s = mockup.beyazi_sil(b)
    assert s[0, 0, 3] == 0 and tuple(s[30, 30]) == (200, 30, 90, 255)
    ustte = s[..., :3].astype(float) * (s[..., 3:] / 255) + 255 - s[..., 3:]
    assert np.abs(ustte - b[..., :3]).max() <= 2


def test_boylar():
    """Önizleme ile tam boy aynı görüntüdür."""
    t = dort_renk()
    for ad in ("telefon", "tisort"):
        buyuk, kucuk = (mockup.birlestir(*mockup.oturt(ad, t, mockup.ayar(ad), n)) for n in (1, 2))
        buyuk = cv2.resize(buyuk, kucuk.shape[1::-1], interpolation=cv2.INTER_AREA)
        fark = np.abs(buyuk.astype(int) - kucuk)
        assert buyuk.shape == (900, 1200, 3) and fark.mean() < 1.5 and (fark.max(2) > 40).mean() < 0.01, (ad, fark.mean(), (fark.max(2) > 40).mean())


def test_yuzey(cek):
    """Kendi fotoğrafı: tasarım kıvrıma göre kayar, gölgede koyulaşır; aslı gizli durur, vazgeçince iş eskisi gibi kalır."""
    x = np.linspace(0, 12 * np.pi, 800)
    kumas = np.repeat((165 + 60 * np.sin(x))[None, :, None], 600, 0).repeat(3, 2).astype(np.uint8)
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    cizgili = np.full((300, 400, 3), 200, np.uint8)
    cizgili[:, 190:210] = 0
    k = K.Katman("Logo", 400, 300, K.qimage(cizgili))
    st.belge_ac(800, 600, [K.Katman("Kumaş", 400, 300, K.qimage(kumas)), k], "x")
    assert k.koselere_oturt([QPointF(200, 150), QPointF(620, 130), QPointF(600, 470), QPointF(210, 450)])
    st.adim()
    once, gorulen = K.birlestir(st.s.katmanlar, 800, 600), []

    def ile(sonuc):
        def exec_(p):
            assert len(st.s.katmanlar) == 3 and not st.s.katmanlar[1].gorunur
            for v in ((0, 0), (100, 0), (0, 100), (50, 70)):
                p.kirisik.yaz(v[0])
                p.golge.yaz(v[1])
                p.uygula()
                gorulen.append(K.dizi(K.birlestir(st.s.katmanlar, 800, 600))[..., :3].astype(int).copy())
            cek(st, "yuzey")
            p.done(sonuc)
            return sonuc
        return exec_
    eski, K.YuzeyPenceresi.exec_ = K.YuzeyPenceresi.exec_, ile(QDialog.Rejected)
    try:
        st.yuzeye_uydur()
        assert len(st.s.katmanlar) == 2 and k.gorunur and st.sira == 1 and K.birlestir(st.s.katmanlar, 800, 600) == once
        K.YuzeyPenceresi.exec_ = ile(QDialog.Accepted)
        st.yuzeye_uydur()
    finally:
        K.YuzeyPenceresi.exec_ = eski
    duz, kirisik, golge, _ = gorulen[:4]
    assert np.abs(duz - K.dizi(once)[..., :3]).max() <= 1, "ikisi de sıfırsa görüntü değişmez"
    assert (np.abs(kirisik - duz) > 60).sum() > 200, "siyah çizgi kaymalı"
    oran = golge[300, 240:360, 0] / np.maximum(kumas[300, 240:360, 0], 1)
    assert golge[300, 240:360, 0].std() > 20 and oran.std() / oran.mean() < 0.12, "gölge kumaşla aynı oranda koyulaşır"
    assert [x.ad for x in st.s.katmanlar] == ["Kumaş", "Logo", "Logo (uydurulmuş)"] and not st.s.katmanlar[1].gorunur and st.sira == 2
    st.git(-1)
    assert K.birlestir(st.s.katmanlar, 800, 600) == once
    st.kayitli = st.sira
    st.close()


def test_pencere(d, cek):
    st = K.Studyo()
    st.setAttribute(Qt.WA_DontShowOnScreen)
    st.show()
    K.Studyo.VERI = d
    (d / "mockup.json").write_text(json.dumps({"urun": "yok", "kupa": {"boyut": "x", "renk": "kırmızı", "aci": 9999}, "kutu": 5}), "utf-8")
    w = mockuppencere.MockupPenceresi(st)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    assert w.urun == "telefon" and w.ayarlar["kupa"] == mockup.ayar("kupa") and not w.ac_d.isEnabled(), "bozuk ayar atlanır"
    bekle(lambda: w.on.im)
    yol = d / "tasarım ğ.png"
    a = dort_renk()
    assert K.QImage(a.tobytes(), 600, 800, 2400, K.QImage.Format_RGBA8888).save(str(yol))
    sor, mockuppencere.QFileDialog.getOpenFileName = mockuppencere.QFileDialog.getOpenFileName, lambda *a: (str(yol), "")
    try:
        QTest.mouseClick(w.on, Qt.LeftButton)  # tasarım yokken ürüne tıklamak dosya sorar
    finally:
        mockuppencere.QFileDialog.getOpenFileName = sor
    assert not w.on.bos and w.ac_d.isEnabled() and w.ad == "tasarım ğ"
    for i, ad in enumerate(mockup.URUNLER):
        w.liste.setCurrentRow(i)
        w.on.im = None
        w._goster()
        bekle(lambda: w.on.im)
        cek(w, f"mockup_{ad}")
    # sürükleyince tasarım imlecin altında kalır
    w.liste.setCurrentRow(list(mockup.URUNLER).index("kupa"))
    w._yaz(boyut=40)
    r, o = w.on.yer()
    a, b = ((QPointF(*yer("kupa", mockuppencere.ONIZLEME, u, 0.5)) * o + r.topLeft()).toPoint() for u in (0.5, 0.7))
    QTest.mousePress(w.on, Qt.LeftButton, pos=a)
    suruk(w.on, (a + b) / 2)
    suruk(w.on, b)
    QTest.mouseRelease(w.on, Qt.LeftButton, pos=b)
    assert abs(w.d["x"] - 0.2) < 0.02 and abs(w.d["y"]) < 0.02, w.d
    w._yaz(renk="#224466", beyaz=True)
    w.kaydet(str(d / "sonuc.png"))
    im = K.resim_oku(d / "sonuc.png")
    assert (im.width(), im.height()) == (2400, 1800)
    # Ülgen'de iki katman; birleşimi kaydedilenle aynı
    w.ulgende_ac()
    assert w.result() == QDialog.Accepted and [k.ad for k in st.s.katmanlar] == ["Kupa", "Tasarım"] and (st.s.w, st.s.h) == (2400, 1800)
    fark = np.abs(K.dizi(K.birlestir(st.s.katmanlar, 2400, 1800)).astype(int) - K.dizi(im))
    assert fark.max() <= 1, fark.max()
    # ayarlar bir dahaki açılışta durur
    w = mockuppencere.MockupPenceresi(st, K.birlestir(st.s.katmanlar, 2400, 1800), "x")
    assert w.urun == "kupa" and w.d["renk"] == "#224466" and w.d["beyaz"] and w.d["boyut"] == 40
    w.sifirla.click()
    assert w.d == mockup.ayar("kupa")
    w.reject()
    K.Studyo.VERI = None
    st.kayitli = st.sira
    st.close()


if __name__ == "__main__":
    cikti = Path(sys.argv[1]) if len(sys.argv) > 1 else None

    def cek(w, ad):
        QTest.qWait(700)
        if cikti:
            w.grab().save(str(cikti / f"{ad}.png"))
    with tempfile.TemporaryDirectory() as d:
        a = uygulama.uygulama()
        for f in (test_hesap, test_golge_ve_kirisik, test_yerlesim, test_boylar, lambda: test_yuzey(cek), lambda: test_pencere(Path(d), cek)):
            t0 = time.perf_counter()
            f()
            print("tamam", f.__name__, round(time.perf_counter() - t0, 1), "sn")
