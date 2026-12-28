# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Belge tarama: köşe bulma, düzeltme, gölge temizleme ve penceresi. Fotoğraflar hesapla üretilir. Çalıştır: python testler/test_tarama.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import belge_pdf
import tarama as T
import taramapencere
import uygulama

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def kagit(w=620, h=877):
    """Yazı satırları yerine ince çizgiler, bir de renkli kutu olan sayfa."""
    a = np.full((h, w, 3), 250, np.uint8)
    for y in range(90, 420, 22):
        cv2.line(a, (60, y), (w - 60 - y % 7 * 20, y), (30, 30, 45), 5)
    a[520:640, 80:280] = 190, 40, 40
    return a


def cek(a, rx, ry, rz, zemin, golge=True, uzak=1.6, W=900, H=1200, f=1000):
    """Kâğıdın gerçek bir kameradan eğik görünüşü: (fotoğraf, köşeler)."""
    r, (h, w) = np.random.default_rng(3), a.shape[:2]
    R = np.eye(3)
    for v in ((rx, 0, 0), (0, ry, 0), (0, 0, rz)):
        R = R @ cv2.Rodrigues(np.array(v, float))[0]
    X = (R @ (np.array([[-w, -h, 0], [w, -h, 0], [w, h, 0], [-w, h, 0]], float) / 2 / h).T).T + [0, 0, uzak]
    q = np.float32(X[:, :2] / X[:, 2:] * f + [W / 2, H / 2])
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), q)
    m = cv2.warpPerspective(np.ones((h, w), np.float32), M, (W, H))[..., None]
    g = np.float32(zemin) + cv2.GaussianBlur(r.normal(0, 60, (H, W)).astype(np.float32), (0, 0), 4)[..., None]
    g = g * (1 - m) + cv2.warpPerspective(a, M, (W, H), flags=cv2.INTER_AREA) * m
    if golge:
        x, y = np.meshgrid(np.linspace(0, 1, W), np.linspace(0, 1, H))
        g *= (1 - 0.5 / (1 + np.exp((x + y * 0.4 - 0.75) * 18)))[..., None] * np.array([1, 0.94, 0.82])
    return np.clip(g + r.normal(0, 3, g.shape), 0, 255).astype(np.uint8), T._sirala(q) / [W - 1, H - 1]


def test_hesap():
    a = kagit()
    for i, k in enumerate(((0.5, 0.2, 0.1, (110, 75, 50)), (-0.4, -0.4, -0.3, (110, 75, 50)), (0.3, 0, 0.05, (190, 185, 175), False), (0.3, 0.3, 1.4, (30, 30, 30), True, 1.9))):
        foto, q = cek(a, *k)
        b = T.kose_bul(foto)
        assert b and np.abs(np.array(b) - q).max() < 0.012, (i, b, q)
        o = T.oran(b, foto.shape[1], foto.shape[0])
        assert abs(np.log(o) - np.log(T.A4 if i < 3 else 1 / T.A4)) < 0.05, "eğik çekilen kâğıdın oranı bulunur"
        r = T.tara(foto, b)
        assert abs(max(r.shape[:2]) / min(r.shape[:2]) - T.A4) < 0.003
        if i < 2:
            h, w = r.shape[:2]
            bos = r[int(h * 0.80):int(h * 0.97), int(w * 0.05):int(w * 0.95)]
            assert bos.min() > 215, "gölge ve kâğıdın sarısı gitti"
            kutu = r[int(h * 580 / 877), int(w * 180 / 620)].astype(int)
            assert kutu[0] > kutu[1] + 70, "renk kalır"
            s = T.tara(foto, b, "siyah")
            assert np.ptp(s, axis=2).max() == 0 and ((s < 10) | (s > 245)).mean() > 0.9
            assert T.tara(foto, b, "gri", 1).shape[:2] == (w, h)
    assert T.kose_bul(np.full((300, 400, 3), 128, np.uint8)) is None and T.kose_bul(np.random.default_rng(1).integers(0, 255, (300, 400, 3), np.uint8)) is None
    assert T.duzelt(a).shape == a.shape and (T.tara(a, T.TAM, "ozgun") == a).all()


def test_pencere(d):
    foto, q = cek(kagit(), 0.5, 0.2, 0.1, (110, 75, 50))
    for i in (1, 2):
        cv2.imwrite(str(d / f"{i}.png"), foto[..., ::-1])
    cv2.imwrite(str(d / "duz.png"), np.full((300, 400, 3), 128, np.uint8))
    p = belge_pdf.PdfPenceresi()
    eski = taramapencere.TaramaPenceresi.exec_

    def kullan(t):
        t.setAttribute(Qt.WA_DontShowOnScreen)
        t.show()
        assert len(t.L) == 3 and t.liste.count() == 3 and not t.L[2]["bulundu"]
        assert "sürükle" in t.durum.text() and t.sonuc.pixmap() and not t.sonuc.pixmap().isNull()
        if CIKTI:
            QTest.qWait(200)
            t.grab().save(str(CIKTI / "tarama.png"))
        v = t.tuval
        n = v._ekranda()[0]
        for tur, yer in ((QEvent.MouseButtonPress, n), (QEvent.MouseMove, n + QPointF(20, 30)), (QEvent.MouseMove, n + QPointF(5000, 5000))):
            {QEvent.MouseButtonPress: v.mousePressEvent, QEvent.MouseMove: v.mouseMoveEvent}[tur](QMouseEvent(tur, yer, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        assert t.L[0]["q"] != tuple(map(tuple, q)) and taramapencere._dis_bukey(t.L[0]["q"]), "köşe karşıya geçemez"
        if CIKTI:
            t.grab().save(str(CIKTI / "tarama_kose.png"))
        v.mouseReleaseEvent(None)
        t._bul()
        assert np.abs(np.array(t.L[0]["q"]) - q).max() < 0.012
        t._don(1)
        t._tasi(1)
        assert t.L[1]["donus"] == 1 and t.liste.currentRow() == 1
        t.liste.setCurrentRow(2)
        assert "bulunamadı" in t.durum.text()
        t._cikar()
        t._bitir()
        return t.result()
    taramapencere.TaramaPenceresi.exec_ = kullan
    try:
        p.tara([d / "1.png", d / "2.png", d / "duz.png"])
    finally:
        taramapencere.TaramaPenceresi.exec_ = eski
    assert len(p.sayfalar) == 2 and p.kaydedilmemis()
    a, b = p.sayfalar
    assert abs(a.en - 595) < 2 and abs(a.boy - 842) < 2 and abs(b.en - 842) < 2, "sayfa A4, çevrilen yatay"
    p.kayitli = p.sira
    p.bitir()
    p.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("hesap", test_hesap), ("pencere", lambda: test_pencere(Path(d)))):
            f()
            print("tamam", ad)
