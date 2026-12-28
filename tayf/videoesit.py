# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'de bir klibin rengini örnek bir kareye eşitleme. Sonuç, elle de değiştirilebilen ayarlardır: ışık, kontrast, sıcaklık, doygunluk ve renk dengesi."""
import math

import cv2
import numpy as np

import videoefekt

YUZDE = (3, 10, 25, 40, 50, 60, 75, 90, 97)
DENGE = ("golge", "parlak")


def _kucuk(im):
    """Hesap için küçük kare; videonun çevresindeki siyah boşluk sayılmaz."""
    im = cv2.resize(im, (128, 72), interpolation=cv2.INTER_AREA)
    dolu = im[..., :3].max(2) > 6
    satir, sutun = np.flatnonzero(dolu.mean(1) > 0.02), np.flatnonzero(dolu.mean(0) > 0.02)
    if len(satir) > 4 and len(sutun) > 4:
        im = im[satir[0]:satir[-1] + 1, sutun[0]:sutun[-1] + 1]
    return np.ascontiguousarray(im)


def _olcu(im):
    x = im[..., :3].reshape(-1, 3).astype(np.float32)
    canli = np.sort(x.max(1) - x.min(1))
    return np.concatenate([np.percentile(x, YUZDE, axis=0).ravel(), 1.5 * np.percentile(canli, (25, 50, 75, 90))])


def _ayar(x):
    d = dict(zip(videoefekt.RENKLER, (int(round(max(-100, min(100, v)))) for v in x[:4])))
    d["denge"] = {}
    for i, ad in enumerate(DENGE):
        u, v = x[4 + 2 * i:6 + 2 * i]
        miktar = min(100.0, math.hypot(u, v))
        if miktar >= 1:
            d["denge"][ad] = [round(math.degrees(math.atan2(v, u)) % 360, 1), round(miktar, 1), 0.0]
    return d


def esitle(ornek, im, k):
    """im'i ornek'e benzeten ayarlar. im: klibin renk ayarı yapılmamış karesi, k: klip (tek tek renkleri, eğrisi ve LUT'u hesaba katılır)."""
    hedef, im = _olcu(_kucuk(ornek)), _kucuk(im)
    olc = lambda x: _olcu(videoefekt.renklendir(im, {**k, **_ayar(x)}))
    adim = 12.0
    sinir = np.array([100] * 4 + [70] * 4)
    # az değiştiren çözüm yeğlenir: içeriği başka iki sahnede renk uçmasın
    agirlik = np.diag([0.12] * 4 + [0.25] * 4)
    puan = lambda x: float(((olc(x) - hedef) ** 2).sum() + ((agirlik @ x) ** 2).sum())
    x = np.zeros(8)
    en_iyi = puan(x)
    for n in (4, 8):  # önce dört ana ayar, sonra kalan fark için renk dengesi
        frenle = 1.0
        for _ in range(8):
            e = np.eye(8)[:n] * adim
            J = np.stack([(olc(x + v) - olc(x - v)) / (2 * adim) for v in e], 1)
            A = agirlik[:n, :n] ** 2
            d = np.linalg.solve(J.T @ J + A + np.diag(np.diag(J.T @ J)) * 0.05 * frenle, J.T @ (hedef - olc(x)) - A @ x[:n])
            y = x.copy()
            y[:n] = np.clip(x[:n] + np.clip(d, -40, 40), -sinir[:n], sinir[:n])
            p = puan(y)
            if p < en_iyi:
                x, en_iyi, frenle = y, p, frenle / 3
            else:
                frenle *= 8
    return _ayar(x)
