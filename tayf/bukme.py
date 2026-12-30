# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Kukla bükme: resmin üstüne iğneler konur, biri çekilince resim lastik gibi değil eklemli bir kukla gibi bükülür.

Dolu yer kare bir ağla örtülür. Her düğümün çevresi olabildiğince yalnız döner ve kayar, ezilmez (as-rigid-as-possible);
ağın üçgenleri yeni yerlerine taşınır."""
import cv2
import numpy as np
from PyQt5.QtCore import QLineF, QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QTransform
from PyQt5.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import tema

DUGUM = 700  # ağdaki düğüm sayısı aşağı yukarı bu olur
PAY = 3  # resmin çevresine eklenen saydam piksel: dolu kenar da yumuşak çıksın


class Kukla:
    """a: önceden çarpılmış BGRA. İğneler ve düğümler a'nın pikselindedir."""

    def __init__(self, a):
        self.a = cv2.copyMakeBorder(a, PAY, PAY, PAY, PAY, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        dolu = cv2.dilate((self.a[..., 3] > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
        x, y, w, h = cv2.boundingRect(dolu)
        if not w:
            raise ValueError("Katman boş.")
        kare = max(2.0, np.sqrt(np.count_nonzero(dolu) / DUGUM))
        nx, ny = max(1, round(w / kare)), max(1, round(h / kare))
        ax, ay = np.linspace(x, x + w, nx + 1), np.linspace(y, y + h, ny + 1)
        # Hücrede tek dolu piksel varsa hücre ağdadır
        tum = np.pad(cv2.integral(dolu), ((0, 1), (0, 1)), mode="edge")
        x0, x1, y0, y1 = np.floor(ax[:-1]).astype(int), np.ceil(ax[1:]).astype(int), np.floor(ay[:-1]).astype(int), np.ceil(ay[1:]).astype(int)
        var = (tum[np.ix_(y1, x1)] - tum[np.ix_(y0, x1)] - tum[np.ix_(y1, x0)] + tum[np.ix_(y0, x0)]) > 0
        Y, X = np.nonzero(var)
        d = np.stack([Y * (nx + 1) + X, Y * (nx + 1) + X + 1, (Y + 1) * (nx + 1) + X + 1, (Y + 1) * (nx + 1) + X], 1)
        kullanilan, d = np.unique(d, return_inverse=True)
        d = d.reshape(-1, 4)
        self.ilk = np.stack([ax[kullanilan % (nx + 1)], ay[kullanilan // (nx + 1)]], 1) - PAY
        self.son = self.ilk.copy()
        tek = ((X + Y) % 2)[:, None]  # köşegenler sırayla iki yöne: ağ bir yana yatkın olmasın
        self.ucgen = np.concatenate([np.where(tek, d[:, [0, 1, 2]], d[:, [0, 1, 3]]), np.where(tek, d[:, [0, 2, 3]], d[:, [1, 2, 3]])])
        kenar = np.concatenate([d[:, [0, 1]], d[:, [1, 2]], d[:, [2, 3]], d[:, [3, 0]], d[:, [0, 2]], d[:, [1, 3]]])
        self.kenar, sayi = np.unique(np.sort(kenar, 1), axis=0, return_counts=True)
        i, j = self.kenar.T
        self.agirlik = sayi / 2
        n = len(self.ilk)
        self.L = np.zeros((n, n))
        np.add.at(self.L, (i, i), self.agirlik)
        np.add.at(self.L, (j, j), self.agirlik)
        self.L[i, j] = self.L[j, i] = -self.agirlik
        self.L[np.diag_indices(n)] += 1e-6  # iğnesiz ayrı parça yerinde kalır
        self.igneler = []  # [ilk yer, yeni yer]
        self._B = self._ters = None

    def _ucgende(self, dugum, q):
        """q'nun içinde olduğu üçgen ve köşe ağırlıkları; dışarıdaysa (None, None). Üst üsteyse en çok oynayan üçgen."""
        a, b, c = (dugum[self.ucgen[:, i]] for i in range(3))
        u, v, w = b - a, c - a, np.asarray(q) - a
        alan = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        alan = np.where(np.abs(alan) < 1e-9, 1e-9, alan)
        s, t = (w[:, 0] * v[:, 1] - w[:, 1] * v[:, 0]) / alan, (u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]) / alan
        ic = np.nonzero((s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6))[0]
        if not len(ic):
            return None, None
        i = ic[self._oynama()[ic].argmax()]
        return i, np.array([1 - s[i] - t[i], s[i], t[i]])

    def _oynama(self):
        return np.hypot(*(self.son - self.ilk).T)[self.ucgen].mean(1)

    def igne_koy(self, q):
        """Bükülmüş resmin q noktasına iğne koyar; sırası, q boşluktaysa None."""
        i, k = self._ucgende(self.son, q)
        if i is None:
            return None
        self.igneler.append([k @ self.ilk[self.ucgen[i]], np.array(q, float)])
        self._igne_degisti()
        return len(self.igneler) - 1

    def igne_sil(self, i):
        del self.igneler[i]
        self._igne_degisti()
        self.coz(40)

    def _igne_degisti(self):
        n = len(self.ilk)
        self._B = np.zeros((len(self.igneler), n))
        simdi, self.son = self.son, self.ilk
        for s, (ilk, _) in enumerate(self.igneler):
            i, k = self._ucgende(self.ilk, ilk)
            if i is None:  # yuvarlama yüzünden kenarın kıl payı dışında
                self._B[s, np.hypot(*(self.ilk - ilk).T).argmin()] = 1
            else:
                self._B[s, self.ucgen[i]] = k
        self.son = simdi
        self._ters = np.linalg.inv(self.L + 1e3 * self._B.T @ self._B)

    def cek(self, i, q):
        self.igneler[i][1] = np.array(q, float)
        self.coz()

    def sifirla(self):
        for g in self.igneler:
            g[1] = g[0].copy()
        self.son = self.ilk.copy()

    def coz(self, tur=12):
        if not self.igneler:
            self.son = self.ilk.copy()
            return
        i, j = self.kenar.T
        n, w = len(self.ilk), self.agirlik
        e = self.ilk[i] - self.ilk[j]
        hedef = 1e3 * self._B.T @ np.array([g[1] for g in self.igneler]) + 1e-6 * self.ilk
        for _ in range(tur):
            y = self.son[i] - self.son[j]
            ic, capraz = w * (e * y).sum(1), w * (e[:, 0] * y[:, 1] - e[:, 1] * y[:, 0])
            ic, capraz = (np.bincount(i, v, n) + np.bincount(j, v, n) for v in (ic, capraz))
            boy = np.hypot(ic, capraz) + 1e-12
            c, s = ic / boy, capraz / boy
            c, s = (c[i] + c[j]) * w / 2, (s[i] + s[j]) * w / 2
            r = np.stack([c * e[:, 0] - s * e[:, 1], s * e[:, 0] + c * e[:, 1]], 1)
            sag = np.stack([np.bincount(i, r[:, k], n) - np.bincount(j, r[:, k], n) for k in (0, 1)], 1)
            self.son = self._ters @ (sag + hedef)

    def ciz(self, w, h, T=(1.0, 0.0, 0.0), kaynak=None, kaynak_orani=1.0):
        """w x h boyunda bükülmüş resim. T: (ölçek, x, y) kendi pikselinden çıktıya; kaynak: önizlemede küçültülmüş (paylı) resim."""
        a = self.a if kaynak is None else kaynak
        yeni = (self.son * T[0] + T[1:]).astype(np.float32)
        eski = ((self.ilk + PAY) * kaynak_orani).astype(np.float32)
        n, k = yeni[self.ucgen], eski[self.ucgen]
        u, v = n[:, 1] - n[:, 0], n[:, 2] - n[:, 0]
        alan = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        alan = np.where(np.abs(alan) < 1e-6, 1e-6, alan)
        p, q = k[:, 1] - k[:, 0], k[:, 2] - k[:, 0]
        # çıktı -> kaynak: her üçgenin afin dönüşümü
        A = np.stack([(p * v[:, 1:] - q * u[:, 1:]) / alan[:, None], (q * u[:, :1] - p * v[:, :1]) / alan[:, None]], 2).astype(np.float32)
        sabit = k[:, 0] - np.einsum("nij,nj->ni", A, n[:, 0])
        sira = np.argsort(self._oynama(), kind="stable")
        cikti = np.zeros((h, w, 4), np.uint8)
        sabit_nokta = np.round((n - 0.5) * 16).astype(np.int32)
        ust, alt = n[..., 1].min(1), n[..., 1].max(1)
        for y0 in range(0, h, 512):  # büyük resimde bellek şişmesin
            boy = min(512, h - y0)
            no = np.full((boy, w), -1, np.int32)
            for i in sira:
                if alt[i] >= y0 - 1 and ust[i] <= y0 + boy + 1:
                    cv2.fillConvexPoly(no, sabit_nokta[i] - (0, y0 * 16), int(i), cv2.LINE_8, 4)
            Y, X = np.nonzero(no >= 0)
            if not len(Y):
                continue
            m = no[Y, X]
            cx, cy = X.astype(np.float32) + 0.5, Y.astype(np.float32) + y0 + 0.5
            gx, gy = (np.full((boy, w), -9, np.float32) for _ in range(2))
            for g, e in ((gx, 0), (gy, 1)):
                g[Y, X] = A[m, e, 0] * cx + A[m, e, 1] * cy + sabit[m, e] - 0.5
            cikti[y0:y0 + boy] = cv2.remap(a, gx, gy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        return cikti

    def sonuc(self):
        """Tam boy bükülmüş resim ve sol üst köşesinin yeri (kendi pikselinde)."""
        self.coz(60)
        (x0, y0), (x1, y1) = np.floor(self.son.min(0)).astype(int) - 1, np.ceil(self.son.max(0)).astype(int) + 1
        if (x1 - x0) * (y1 - y0) > max(4 * self.a.shape[0] * self.a.shape[1], 4_000_000) or max(x1 - x0, y1 - y0) > 32000:
            raise ValueError("Resim çok uzağa çekildi. İğneleri biraz yaklaştır.")
        b = self.ciz(int(x1 - x0), int(y1 - y0), (1.0, -float(x0), -float(y0)))
        x, y, w, h = cv2.boundingRect(b[..., 3])
        return b[y:y + h, x:x + w].copy(), (int(x0) + x, int(y0) + y)


class _Gorunum(QWidget):
    """Resim, ağ ve iğneler. Arkada tuvalin geri kalanı soluk durur."""

    def __init__(self, kukla, arka, arka_T):
        super().__init__()
        self.k, self.arka, self.arka_T, self.arka_hazir = kukla, arka, arka_T, (None, None)
        self.ag, self.tut, self.secili, self.el = True, None, None, None
        self.yakin, self.kay = 1.0, QPointF()
        h, w = kukla.a.shape[:2]
        self.oran = min(1.0, 1200 / max(w, h))
        self.kucuk = kukla.a if self.oran == 1 else cv2.resize(kukla.a, None, fx=self.oran, fy=self.oran, interpolation=cv2.INTER_AREA)
        self.setMinimumSize(420, 320)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)

    def donusum(self):
        """(ölçek, x, y): resmin pikselinden pencereye. Çevrede bükülecek kadar yer kalır."""
        (x0, y0), (x1, y1) = self.k.ilk.min(0), self.k.ilk.max(0)
        s = 0.72 * min(self.width() / (x1 - x0), self.height() / (y1 - y0)) * self.yakin
        return s, self.width() / 2 + self.kay.x() - (x0 + x1) / 2 * s, self.height() / 2 + self.kay.y() - (y0 + y1) / 2 * s

    def _resimde(self, pos):
        s, x, y = self.donusum()
        return (pos.x() - x) / s, (pos.y() - y) / s

    def _igne(self, pos):
        s, x, y = self.donusum()
        uzak = [abs(g[1][0] * s + x - pos.x()) + abs(g[1][1] * s + y - pos.y()) for g in self.k.igneler]
        return uzak.index(min(uzak)) if uzak and min(uzak) < 13 else None

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        s, x, y = self.donusum()
        if self.arka is not None:
            anahtar, o = (s, x, y, self.width(), self.height()), self.devicePixelRatioF()
            if self.arka_hazir[0] != anahtar:  # iğne çekerken değişmez
                r = QPixmap(round(self.width() * o), round(self.height() * o))
                r.setDevicePixelRatio(o)
                r.fill(QColor(tema.TUVAL))
                d = QPainter(r)
                d.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
                d.setTransform(self.arka_T * QTransform(s, 0, 0, s, x, y), True)
                d.setOpacity(0.35)
                d.drawImage(QPointF(0, 0), self.arka)
                d.end()
                self.arka_hazir = anahtar, r
            c.drawPixmap(0, 0, self.arka_hazir[1])
        o = self.devicePixelRatioF() * (0.5 if self.tut is not None else 1)  # iğne çekilirken yarı ayrıntı yeter; bırakınca netleşir
        w, h = round(self.width() * o), round(self.height() * o)
        a = self.k.ciz(w, h, (s * o, x * o, y * o), self.kucuk, self.oran)
        im = QImage(a.data, w, h, w * 4, QImage.Format_ARGB32_Premultiplied)
        im.setDevicePixelRatio(o)
        c.drawImage(QPointF(0, 0), im)
        n = self.k.son * s + (x, y)
        if self.ag:
            r = QColor(tema.VURGU_QT)
            r.setAlpha(90)
            c.setPen(QPen(r, 1))
            c.drawLines([QLineF(*a, *b) for a, b in n[self.k.kenar[self.k.agirlik >= 0.5]].tolist()])  # tek tek çizmek çekerken takılıyordu
        for i, g in enumerate(self.k.igneler):
            q = QPointF(g[1][0] * s + x, g[1][1] * s + y)
            c.setPen(QPen(Qt.white, 4))
            c.drawEllipse(q, 6, 6)
            c.setPen(QPen(tema.VURGU_QT, 2))
            c.setBrush(tema.VURGU_QT if i == self.secili else Qt.white)
            c.drawEllipse(q, 6, 6)
            c.setBrush(Qt.NoBrush)

    def mousePressEvent(self, e):
        i = self._igne(e.localPos())
        if e.button() == Qt.MiddleButton:
            self.el = e.localPos() - self.kay
        elif e.button() == Qt.RightButton:
            if i is not None:
                self.sil(i)
        elif e.button() == Qt.LeftButton:
            self.tut = self.secili = self.k.igne_koy(self._resimde(e.localPos())) if i is None else i
            self.update()

    def mouseMoveEvent(self, e):
        if self.el is not None:
            self.kay = e.localPos() - self.el
        elif self.tut is not None:
            self.k.cek(self.tut, self._resimde(e.localPos()))
        else:
            return
        self.update()

    def mouseReleaseEvent(self, e):
        if self.tut is not None:
            self.k.coz(40)
        self.tut = self.el = None
        self.update()

    def wheelEvent(self, e):
        q, eski = e.pos(), self.yakin
        self.yakin = min(max(eski * 1.2 ** (e.angleDelta().y() / 120), 0.3), 12)
        orta = QPointF(self.width() / 2, self.height() / 2)
        self.kay = QPointF(q) - orta - (QPointF(q) - orta - self.kay) * (self.yakin / eski)
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.secili is not None and self.tut is None:
            self.sil(self.secili)
        else:
            super().keyPressEvent(e)

    def sil(self, i):
        self.k.igne_sil(i)
        self.tut = self.secili = None
        self.update()


class BukmePenceresi(QDialog):
    def __init__(self, ebeveyn, kukla, arka, arka_T):
        super().__init__(ebeveyn)
        from katman import _dugmeler  # katman bu modülü kullanıyor
        self.setWindowTitle("Kukla gibi bük")
        self.resize(900, 680)
        self.g = _Gorunum(kukla, arka, arka_T)
        f = QVBoxLayout(self)
        f.addWidget(QLabel("Tıkla: iğne koy · İğneyi çek: o yer bükülür, öteki iğneler yerinde kalır · Sağ tık ya da Delete: iğneyi sil · Tekerlek: yakınlaş", objectName="ipucu", wordWrap=True))
        f.addWidget(self.g, 1)
        s = QHBoxLayout()
        ag = QCheckBox("Ağı göster", checked=True)
        ag.toggled.connect(self._ag)
        b = QPushButton("İğneleri eski yerine al", clicked=self._sifirla, autoDefault=False)
        s.addWidget(ag)
        s.addWidget(b)
        s.addStretch(1)
        s.addWidget(_dugmeler(self))
        f.addLayout(s)
        self.g.setFocus()

    def _ag(self, ac):
        self.g.ag = ac
        self.g.update()

    def _sifirla(self):
        self.g.k.sifirla()
        self.g.update()
