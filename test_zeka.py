# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekâ modellerinin kontrolleri. Çalıştır: python test_zeka.py. Modeli olmayan parça atlanır."""
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QMessageBox

import uygulama
import zeka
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
    w.buyut(2)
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
        test_buyut()
        print("tamam buyut")
        test_pencere(Path(d))
        print("tamam pencere")
