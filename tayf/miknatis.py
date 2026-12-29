# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mıknatıslı kement: fare nesnenin kenarı boyunca gezerken seçim çizgisi en belirgin kenara oturur."""
import cv2
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QPainterPath, QPen, QPolygonF

PENCERE = 300  # son tutunma noktasının her yanında bakılan yer, çalışma pikseli
ARALIK = 90  # bu kadar ekran pikseli uzaklaşınca kendiliğinden tutunur
CEKIM = 9  # fareye en çok bu kadar ekran pikseli uzaktaki kenara yapışır


class Kement:
    """a: birleşik görüntü (BGRA). Noktalar tuval pikselidir; olcek: bir tuval pikselinin ekrandaki boyu."""

    def __init__(self, a, q, olcek):
        self.a = a
        self.h, self.w = a.shape[:2]
        self.parcalar = []  # tutunmuş parçalar, her biri (n, 2)
        self.uc = np.zeros((0, 2), np.float32)  # son noktadan fareye giden, daha tutunmamış parça
        self._kur(self._sinirla(q), olcek)
        self.ilk = self.son = self._yapis(self._sinirla(q))
        self._kur(self.son, olcek)

    def _sinirla(self, q):
        return np.clip(np.array(q, np.float32), 0.5, (self.w - 0.5, self.h - 0.5))

    def _kur(self, merkez, olcek):
        """merkezin çevresindeki pencerede kenarları ve oradan her yere en kolay yolu hesaplar."""
        self.olcek = olcek
        f = self.f = min(1.0, 2 * olcek)  # uzaktan bakarken ekranın iki katı ayrıntı yeter
        r = PENCERE / f
        x0, y0 = (int(max(v - r, 0)) for v in merkez)
        x1, y1 = int(min(merkez[0] + r, self.w - 1)) + 1, int(min(merkez[1] + r, self.h - 1)) + 1
        p = self.a[y0:y1, x0:x1]
        saydam = p[..., 3:] < 255
        p = np.where(saydam, p[..., :3] + ((255 - p[..., 3:]) >> 1), p[..., :3]).astype(np.uint8) if saydam.any() else p[..., :3]
        en, boy = max(3, round(p.shape[1] * f)), max(3, round(p.shape[0] * f))
        p = np.ascontiguousarray(p) if (boy, en) == p.shape[:2] else cv2.resize(p, (en, boy), interpolation=cv2.INTER_AREA)
        self.kose, self.oran = np.array((x0, y0), np.float32), np.array((en / (x1 - x0), boy / (y1 - y0)), np.float32)
        g = cv2.GaussianBlur(p, (0, 0), 1).astype(np.float32)
        self.kenar = np.sqrt(sum(cv2.Sobel(g, cv2.CV_32F, *y) ** 2 for y in ((1, 0), (0, 1))).max(2)) / 4
        self.makas = cv2.segmentation_IntelligentScissorsMB()
        self.makas.setEdgeFeatureCannyParameters(24, 72)
        self.makas.setGradientMagnitudeMaxLimit(120)
        self.makas.applyImage(p)
        self.makas.buildMap(self._ice(merkez))

    def _ice(self, q):
        h, w = self.kenar.shape
        x, y = ((np.asarray(q) - self.kose) * self.oran).astype(int)
        return int(min(max(x, 0), w - 1)), int(min(max(y, 0), h - 1))

    def _disa(self, n):
        return (np.asarray(n, np.float32) + 0.5) / self.oran + self.kose

    def _yapis(self, q):
        """Yakındaki en belirgin kenar; belirgin kenar yoksa q."""
        r = max(2, round(CEKIM / self.olcek * self.f))
        x, y = self._ice(q)
        x0, y0 = max(x - r, 0), max(y - r, 0)
        k = self.kenar[y0:y + r + 1, x0:x + r + 1]
        Y, X = np.mgrid[y0:y0 + k.shape[0], x0:x0 + k.shape[1]]
        uz = np.hypot(X - x, Y - y) / r
        k = np.where(uz <= 1, k * (1 - 0.6 * uz), 0)
        i = np.unravel_index(k.argmax(), k.shape)
        return self._disa((x0 + i[1], y0 + i[0])) if k[i] > 6 else np.asarray(q, np.float32)

    def _yol(self, q):
        """Son tutunma noktasından q'ya kenarı izleyen yol; q pencerenin dışındaysa düz çizgi."""
        n = self.makas.getContour(self._ice(q)) if self._icinde(q) else None
        if n is None or len(n) < 3:
            return np.array([self.son, q], np.float32)
        n = self._disa(n.reshape(-1, 2))
        n[0], n[-1] = self.son, q
        orta = cv2.blur(n, (1, 5), borderType=cv2.BORDER_REPLICATE)  # piksel basamakları düzelsin
        orta[0], orta[-1] = n[0], n[-1]
        return orta

    def _icinde(self, q):
        x, y = (np.asarray(q) - self.kose) * self.oran
        return 0 <= x < self.kenar.shape[1] and 0 <= y < self.kenar.shape[0]

    def git(self, q, olcek):
        """Fare q'ya geldi; uzaklaştıkça geride kalan parça kendiliğinden tutunur."""
        q = self._sinirla(q)
        if olcek != self.olcek:
            self._kur(self.son, olcek)
        for _ in range(40):
            d = q - self.son
            uz = float(np.hypot(*d)) * olcek
            if uz <= ARALIK:
                break
            n = self._yol(self._yapis(q)) if self._icinde(q) else ()
            if len(n) > 4:  # kenarı izleyen yolun ilk yarısı tutunur; fareye yakın ucu daha oynar
                self._tutun(n[:len(n) * 3 // 5 + 1])
            else:  # hızlı harekette ara noktalar kenara yapışır
                self._tutun(self._yol(self._yapis(self.son + d * (ARALIK * 0.7 / uz))))
        self.uc = self._yol(self._yapis(q))

    def _tutun(self, n):
        self.parcalar.append(n)
        self.son, self.uc = n[-1], np.zeros((0, 2), np.float32)
        self._kur(self.son, self.olcek)

    def tikla(self, q, olcek):
        self.git(q, olcek)
        if np.hypot(*(self.uc[-1] - self.son)) * olcek >= 2:
            self._tutun(self.uc)

    def geri(self):
        """Son tutunma noktasını siler; silinecek nokta yoksa False."""
        if not self.parcalar:
            return False
        self.son = self.parcalar.pop()[0]
        self.uc = np.zeros((0, 2), np.float32)
        self._kur(self.son, self.olcek)
        return True

    def basta(self, q, olcek):
        """q başlangıç noktasının üstünde mi (kapatır)?"""
        return len(self.parcalar) > 1 and np.hypot(*(np.asarray(q) - self.ilk)) * olcek < 9

    def kapat(self):
        """Başa kadar kenarı izleyip bütün çevreyi verir."""
        return np.concatenate([*self.parcalar, self._yol(self.ilk)])

    def cizgi(self):
        return np.concatenate([self.ilk[None], *self.parcalar, self.uc])


class Miknatisli:
    """Sahne'nin mıknatıslı kement kısmı: tıkla başla, gez, tıkla tutun; başa tıklayınca, çift tıklayınca ya da Enter'la kapanır."""
    miknatis = None

    def _miknatis_bas(self, q, resim):
        """resim(): birleşik görüntünün dizisi."""
        n = q.x(), q.y()
        if self.miknatis is None:
            if 0 <= n[0] < self.w and 0 <= n[1] < self.h:
                self.miknatis = Kement(resim(), n, self.olcek())
                self.mesaj.emit("Kenar boyunca gez · Tıkla: tuttur · Backspace: son noktayı sil · Başa tıkla, çift tıkla ya da Enter: kapat · Esc: vazgeç")
        elif self.miknatis.basta(n, self.olcek()):
            self._miknatis_kapat()
        else:
            self.miknatis.tikla(n, self.olcek())
        self.update()

    def _miknatis_kapat(self):
        m, self.miknatis = self.miknatis, None
        if m.parcalar:
            self.sekil = [QPointF(x, y) for x, y in m.kapat().tolist()]
            maske, self.sekil = self._sekil_maskesi(), None
            self._secime_kat(maske)
        self.update()

    def _miknatis_tus(self, tus):
        """Tuş kemendin işiyse True."""
        if self.miknatis is None or self.tut:
            return False
        if tus in (Qt.Key_Return, Qt.Key_Enter):
            self._miknatis_kapat()
        elif tus == Qt.Key_Escape or tus == Qt.Key_Backspace and not self.miknatis.geri():
            self.miknatis = None
        elif tus != Qt.Key_Backspace:
            return False
        self.update()
        return True

    def _miknatis_ciz(self, c, T, renk):
        if self.miknatis is None:
            return
        yol = QPainterPath()
        yol.addPolygon(T.map(QPolygonF([QPointF(x, y) for x, y in self.miknatis.cizgi().tolist()])))
        self._karincalar(c, yol)
        c.setPen(QPen(renk, 1.4))
        c.setBrush(Qt.white)
        for i, (x, y) in enumerate([self.miknatis.ilk, *(p[-1] for p in self.miknatis.parcalar)]):
            q, r = T.map(QPointF(float(x), float(y))), 2.5 if i else 4
            c.drawRect(QRectF(q.x() - r, q.y() - r, 2 * r, 2 * r))
        c.setBrush(Qt.NoBrush)
