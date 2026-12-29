# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Klon damganın perspektifi: dört köşesi yere, duvara ya da yola oturtulan ızgara; kopyalanan yer uzaklaştıkça küçülür."""
import cv2
import numpy as np
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QPen, QPolygonF, QTransform

KARE = QPolygonF([QPointF(0, 0), QPointF(1, 0), QPointF(1, 1), QPointF(0, 1)])


def dortgen_mi(n):
    """Köşeler içe göçmeyen bir dörtgen mi (sol üstten saat yönünde)?"""
    boy = max((a - b).manhattanLength() for a in n for b in n)
    for i in range(4):
        a, b = n[(i + 1) % 4] - n[i], n[(i + 2) % 4] - n[(i + 1) % 4]
        if a.x() * b.y() - a.y() * b.x() <= 2e-3 * boy * boy:
            return False
    return True


def kaydir(a, M, fark):
    """a: BGRA. M: a'nın pikselinden düzleme. Her piksele, düzlemde fark kadar ötesindeki yer gelir; ufkun ötesi saydam kalır."""
    def matris(T):
        return np.array([[T.m11(), T.m21(), T.m31()], [T.m12(), T.m22(), T.m32()], [T.m13(), T.m23(), T.m33()]])
    h, w = a.shape[:2]
    m = matris(M)
    if m[2] @ (w / 2, h / 2, 1) < 0:
        m = -m
    S = np.linalg.inv(m) @ np.array([[1, 0, fark.x()], [0, 1, fark.y()], [0, 0, 1]]) @ m
    P = np.array([[1, 0, 0.5], [0, 1, 0.5], [0, 0, 1]])
    S = np.linalg.inv(P) @ S @ P
    b = cv2.warpPerspective(a, S, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=(0, 0, 0, 0))
    x, y = np.arange(w, dtype=np.float32)[None], np.arange(h, dtype=np.float32)[:, None]
    for u in (S[2], m[2]):  # u · (x, y, 1) ufukta sıfırdan geçer
        if min(u @ (i, j, 1) for i in (0, w) for j in (0, h)) <= 0:
            b[(x * np.float32(u[0]) + y * np.float32(u[1]) + np.float32(u[2])) <= 0] = 0
    return b


class PerspektifKlon:
    """Sahne'nin perspektifli klon kısmı."""
    klon_pers = False
    klon_duzlem = None  # ızgaranın tuvaldeki dört köşesi
    klon_tutulan = 0

    def klon_perspektif(self, ac):
        self.klon_pers, self.klon_fark = ac, None
        if ac and self.klon_duzlem is None and self.w:
            w, h = self.w, self.h
            self.klon_duzlem = [QPointF(x * w, y * h) for x, y in ((0.35, 0.4), (0.65, 0.4), (0.85, 0.85), (0.15, 0.85))]
        self.update()

    def _klon_matrisi(self, k):
        """Katmanın pikselinden ızgaranın düzlemine."""
        T = QTransform()
        QTransform.quadToQuad(QPolygonF(self.klon_duzlem), KARE, T)
        return k.matris() * T

    def _klon_farki(self, k, p):
        """İlk vuruşta kaynak ile p arasındaki yol: perspektifte düzlemde, düzde katmanın pikselinde ölçülür."""
        if not self.klon_pers:
            return self.klon_kaynak - p
        M = self._klon_matrisi(k)
        return M.map(self.klon_kaynak) - M.map(p)

    def _klon_yeri(self, k, p):
        """p'ye kopyalanacak nokta."""
        if not self.klon_pers:
            return p + self.klon_fark
        M = self._klon_matrisi(k)
        return M.inverted()[0].map(M.map(p) + self.klon_fark)

    def _klon_kose_tut(self, pos):
        if not self.klon_pers or self.arac != "klon":
            return False
        T = self.gorunus()
        uzak = [(T.map(q) - pos).manhattanLength() for q in self.klon_duzlem]
        if min(uzak) > 12:
            return False
        self.tut, self.klon_tutulan = "klon_kose", uzak.index(min(uzak))
        return True

    def _klon_kose_cek(self, q):
        n = list(self.klon_duzlem)
        n[self.klon_tutulan] = q
        if dortgen_mi(n):
            self.klon_duzlem, self.klon_fark = n, None

    def _klon_izgara_ciz(self, c, T, renk):
        if not self.klon_pers or self.arac != "klon" or self.klon_duzlem is None:
            return
        D = QTransform()
        QTransform.quadToQuad(KARE, QPolygonF(self.klon_duzlem), D)
        D = D * T
        for kalem in (QPen(Qt.black, 1), QPen(renk, 1, Qt.DashLine)):
            c.setPen(kalem)
            for i in range(9):
                c.drawLine(D.map(QPointF(i / 8, 0)), D.map(QPointF(i / 8, 1)))
                c.drawLine(D.map(QPointF(0, i / 8)), D.map(QPointF(1, i / 8)))
        c.setPen(QPen(renk, 1.6))
        c.setBrush(Qt.white)
        for q in self.klon_duzlem:
            c.drawEllipse(T.map(q), 5, 5)
        c.setBrush(Qt.NoBrush)
