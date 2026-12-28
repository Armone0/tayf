# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menünün arkasında yavaşça akan ışık: logonun dört rengi beyaz çubuktan çıkıp kendi dalına iner, fareyi hafifçe izler.
Ekran kartı istemez: ışık yumuşak olduğu için küçük bir ızgarada hesaplanıp büyütülür."""
import math

import cv2
import numpy as np
from PyQt5.QtGui import QColor, QImage

import tema

GUC = 0.45
ACIK = True  # Ayarlar'daki seçim
KUCUK, YARIM = 8, 2  # ışık ekranın sekizde birinde hesaplanır, yarısında kumlanıp ikiye katlanır
KAT = KUCUK // YARIM
PARCA = 62_000  # nokta; bir kerede işlenen parça, işlemcinin önbelleğinde kalır
ANAHTAR = 0.2  # s; ışık yavaş aktığı için ağır hesap bu aralıkla yapılır, aradaki kareler iki hesabın arasıdır
_rast = np.random.default_rng(1)
_KAFES = _rast.random((256, 256), np.float32)
_A0, _A1, _AN = -2.5, 3.5, 3072  # renk çizelgesinin aralığı ve adımı


def zemin():
    """Ana menünün arkası; açık temada kartlar ve renkler temiz dursun diye çalışma alanından açık."""
    return tema.TUVAL if tema.KOYU else tema.PANEL


def _yumusak(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def _bol(p):
    """Kafes gözü ve göz içindeki yumuşatılmış yer."""
    i = np.floor(p)
    f = (p - i).astype(np.float32)
    return i.astype(np.intp) & 255, f * f * (3 - 2 * f)


def _doku(x, y):
    """Üç katlı yumuşak gürültü. y satırların değeri; x sütunların değeri ya da her noktanın ayrı değeri."""
    toplam = 0
    for kat, kay, pay in ((1, 0, 0.55), (2.1, 3, 0.3), (4.3, 7, 0.15)):
        iy, fy = _bol(y * kat + kay)
        ix, fx = _bol(x * kat + kay)
        fy = fy[:, None]
        satir = _KAFES[iy] * (1 - fy) + _KAFES[(iy + 1) & 255] * fy
        if ix.ndim == 1:
            sol, sag = satir[:, ix], satir[:, (ix + 1) & 255]
        else:
            sol, sag = np.take_along_axis(satir, ix, 1), np.take_along_axis(satir, (ix + 1) & 255, 1)
        toplam = toplam + pay * (sol + (sag - sol) * fx)
    return toplam


class Isik:
    """ciz(): t saniyesindeki ışığın resmi, ekranın gerçek noktalarıyla. fare: 0-1, y yukarı doğru."""

    def __init__(self):
        self.t, self.fare, self.boy, self.renkler, self.resim = 0.0, [0.5, 0.45], None, None, None
        self.anahtar = None  # hesaplanmış iki an: (t, ışık), (t + ANAHTAR, ışık)

    def _boyutla(self, W, H):
        self.boy = W, H
        w, h = max(2, -(-W // KUCUK)), max(2, -(-H // KUCUK))  # sağdan ve alttan taşan birkaç nokta resme girmez
        self.x = (np.arange(w, dtype=np.float32) + 0.5) * KUCUK / W
        self.y = 1 - (np.arange(h, dtype=np.float32) + 0.5) * KUCUK / H
        self.yay = (1 + 2.2 * _yumusak(0.55, 0.92, self.y))[:, None]  # yukarıda beyaz çubuğa toplanır
        self.kum = _rast.random((h * KAT, w * KAT, 1), np.float32).repeat(4, 2) - 0.5  # tam sayıya inerken basamak görünmesin
        self.nokta = np.empty((h * KUCUK, w * KUCUK, 4), np.uint8)  # resim bu belleği kullanır, tutulmalı
        self.adim, self.adim2 = max(1, PARCA // (w * KAT * KAT) - 2), max(1, PARCA // (w * KUCUK * YARIM))  # küçük ızgaranın satırı, yarı boyun satırı
        self.ara = np.empty(((self.adim + 2) * KAT, w * KAT, 4), np.float32)  # her karede yeniden bellek istenmesin
        self.kumlu = np.empty((self.adim2, w * KAT, 4), np.uint8)
        self.o, self.renk = np.empty((h, w, 4), np.float32), np.empty((h, w, 4), np.float32)
        self.resim = QImage(self.nokta.data, W, H, w * KUCUK * 4, QImage.Format_RGB32)
        self.anahtar = None

    def _renkle(self):
        self.renkler = tema.TUVAL, tema.KOYU
        a = np.linspace(_A0, _A1, _AN, dtype=np.float32)[:, None]
        bgr = [np.array([*QColor(r).getRgb()[2::-1], 255], np.float32) for r in (zemin(), *tema.DAL)]
        self.zemin, k = bgr[0], bgr[1]
        bgr[3] = bgr[3] * 0.5 + (0 if tema.KOYU else self.zemin * 0.5)  # gri ışık zemini kirletmesin
        for renk, bas, son in zip(bgr[2:], (0.18, 0.42, 0.66), (0.34, 0.58, 0.82)):
            k = k + (renk - k) * _yumusak(bas, son, a)
        if not tema.KOYU:  # açık temada ışık eklenmez, zemin renge boyanır
            k = k - self.zemin
        k[:, 3] = 0
        self.cizelge = k
        self.zarf = (_yumusak(-0.35, 0.05, a) * (1 - _yumusak(0.95, 1.35, a)))[:, 0]
        self.anahtar = None

    def ilerle(self, sn, fare=None):
        self.t += min(sn, 0.1)  # duraklayınca kaldığı yerden sürer
        if fare:
            o = 1 - math.exp(-sn * 3.7)
            self.fare = [m + (f - m) * o for m, f in zip(self.fare, fare)]

    def guncel(self, W, H):
        """Son çizilen resim; pencerenin boyu ya da tema değiştiyse yenisi."""
        return self.resim if self.boy == (W, H) and self.renkler == (tema.TUVAL, tema.KOYU) else self.ciz(W, H)

    def _hesapla(self, t):
        """t anında farenin olmadığı ışık ve farenin aydınlatacağı renk."""
        x, y = self.x, self.y
        a = (x - 0.5) * self.yay + 0.5 + (_doku(x * 3 + t * 0.04, y * 1.4 + t * 0.08) - 0.5) * 0.22
        i = ((a - _A0) * ((_AN - 1) / (_A1 - _A0))).astype(np.intp)
        s = _yumusak(0.28, 0.85, _doku(a * 6, y * 1.2 + t * 0.12)) * (0.3 + 0.7 * y)[:, None] * self.zarf[i]
        renk = self.cizelge[i] * np.float32(GUC * 0.85)
        return (renk * s[..., None] + self.zemin).astype(np.float32), renk * np.float32(0.4)

    def ciz(self, W, H):
        if self.boy != (W, H):
            self._boyutla(W, H)
        if self.renkler != (tema.TUVAL, tema.KOYU):
            self._renkle()
        t = self.t
        if not self.anahtar or not self.anahtar[0][0] <= t <= self.anahtar[1][0]:
            son = self.anahtar[1] if self.anahtar else None
            if not son or not son[0] <= t <= son[0] + ANAHTAR:
                son = t, self._hesapla(t)
            self.anahtar = son, (son[0] + ANAHTAR, self._hesapla(son[0] + ANAHTAR))
        (t0, (isik0, renk0)), (_, (isik1, renk1)) = self.anahtar
        p = (t - t0) / ANAHTAR
        dx, dy = (self.x - self.fare[0]) * (W / H), self.y - self.fare[1]
        fare = (np.exp(-7 * dy * dy)[:, None] * np.exp(-7 * dx * dx)).astype(np.float32)[..., None]
        cv2.addWeighted(renk0, 1 - p, renk1, p, 0, self.renk)
        cv2.addWeighted(isik0, 1 - p, isik1, p, 0, self.o)
        self.renk *= fare
        self.o += self.renk
        cekirdek = cv2.getNumThreads()
        cv2.setNumThreads(1)  # cv2 bu küçük işi bütün çekirdeklere dağıtınca işlemci iki kat yoruluyor
        try:
            self._buyut(self.o)
        finally:
            cv2.setNumThreads(cekirdek)
        return self.resim

    def _buyut(self, o):
        """Küçük ızgarayı yumuşakça yarı boya, kumlayıp iki katına çıkarır; parça parça."""
        h, w = o.shape[:2]
        for r in range(0, h, self.adim):
            ilk = max(0, r - 1)  # parçaların eki görünmesin diye komşu satırla büyütülür
            p = o[ilk:r + self.adim + 1]
            b = self.ara[:len(p) * KAT]
            cv2.resize(p, (w * KAT, len(b)), b, interpolation=cv2.INTER_LINEAR)
            b = b[(r - ilk) * KAT:][:self.adim * KAT]
            for j in range(0, len(b), self.adim2):
                p, y = b[j:j + self.adim2], r * KAT + j
                kumlu = self.kumlu[:len(p)]
                cv2.add(p, self.kum[y:y + len(p)], kumlu, dtype=cv2.CV_8U)
                hedef = self.nokta[y * YARIM:(y + len(p)) * YARIM]
                cv2.resize(kumlu, hedef.shape[1::-1], hedef, interpolation=cv2.INTER_NEAREST)
