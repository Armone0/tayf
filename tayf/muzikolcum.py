# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un Ölçerler sekmesi: spektrum, spektrogram, osiloskop, sağ sol uyumu, ses yüksekliği, akort."""
import json
import math

import numpy as np
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QButtonGroup, QComboBox, QGridLayout, QPushButton, QSpinBox, QWidget

import motor
import olcum
import ses
import tema
from muzikparca import NOTA_AD, _saydam, _yaz, virgul
from parcalar import Isci

MIKROFON = -1
HEDEFLER = ((-14, "Spotify, YouTube"), (-16, "Apple Music"), (-23, "Televizyon"))  # sesin getirildiği yükseklik, LUFS


def nota_yaz(p):
    return f"{NOTA_AD[p % 12]}{p // 12 - 1}"


def _db(x, birim=""):
    return "-" if x < -99 else virgul(f"{x:.1f}{birim}")


class Buyuk(QWidget):
    """Spektrum, spektrogram ya da osiloskop. Fareyle üstünde durulan yerin sıklığı ve notası yazar."""
    ALT_DB, UST_DB, SUTUN = -96, 6, 1024

    def __init__(self):
        super().__init__()
        self.tur, self.fare, self.ms = "spektrum", None, 20
        self.setMouseTracking(True)
        self.setMinimumSize(300, 120)
        self.setAccessibleName("Ölçer ekranı")
        self.t = olcum.Tayf()
        r = np.array([(0, 0x17, 0x17, 0x17), (0.35, 0x3a, 0x2a, 0x50), (0.6, 0xb0, 0x4a, 0x4a), (0.82, 0xe8, 0xa3, 0x3d), (1, 0xff, 0xf6, 0xd8)])
        k = np.linspace(0, 1, 256)
        renk = np.stack([np.interp(k, r[:, 0], r[:, i]) for i in (1, 2, 3)]).astype(np.uint32)
        self.renkler = 0xFF000000 | renk[0] << 16 | renk[1] << 8 | renk[2]
        self.temizle()

    def temizle(self):
        self.x = np.zeros((2, 32768), np.float32)
        self.d = self.tepe = None
        self.gram, self.artan = np.full((len(olcum.SIKLIK), 640), self.renkler[0], np.uint32), 0
        self.update()

    def sec(self, tur):
        self.tur = tur
        self.setToolTip("Tekerlek: süreyi değiştir" if tur == "osiloskop" else "")
        self.update()

    def ver(self, x):
        """x: yeni gelen ses; boşsa göstergeler söner."""
        n = x.shape[1]
        if n:
            self.x = np.concatenate([self.x, x], 1)[:, -32768:]
        if self.tur == "spektrum":
            d = np.maximum(self.t.isle(self.x[0, -8192:]), self.t.isle(self.x[1, -8192:])) if n else np.full(len(olcum.SIKLIK), -120.0)
            if self.d is None:
                if not n:
                    return
                self.d = self.tepe = d
            self.d, self.tepe = np.maximum(d, self.d - 1.6), np.maximum(d, self.tepe - 0.25)
            if self.tepe.max() < self.ALT_DB:
                self.d = self.tepe = None
        elif self.tur == "spektrogram":
            self.artan += n
            k = min(self.artan // self.SUTUN, 16)
            if not k:
                return
            self.artan %= self.SUTUN
            o = self.x.mean(0)
            s = [self.t.isle(o[len(o) - self.t.n - i * self.SUTUN:len(o) - i * self.SUTUN]) for i in range(k - 1, -1, -1)]
            y = np.clip((np.array(s).T[::-1] + 90) / 84 * 255, 0, 255).astype(np.uint8)
            self.gram = np.concatenate([self.gram[:, k:], self.renkler[y]], 1).astype(np.uint32)
        elif not n:
            return
        self.update()

    def dalga(self):
        """Osiloskopta görünecek örnekler: sıfırı yukarı geçtiği yerden başlar ki dalga yerinde dursun."""
        n = int(self.ms / 1000 * ses.HIZ)
        o = self.x.mean(0)
        a = o[-n - 4096:-n]
        i = np.flatnonzero((a[:-1] < 0) & (a[1:] >= 0))
        b = len(o) - n - 4096 + (int(i[-1]) if len(i) else 4095)
        return self.x[:, b:b + n]

    def mouseMoveEvent(self, e):
        self.fare = e.pos()
        self.update()

    def leaveEvent(self, _):
        self.fare = None
        self.update()

    def wheelEvent(self, e):
        if self.tur == "osiloskop":
            self.ms = min(max(self.ms * (0.8 if e.angleDelta().y() > 0 else 1.25), 2), 400)
            self.update()

    def _x(self, f):
        return math.log(f / 20) / math.log(1000) * self.width()

    def _y(self, d):
        return (self.UST_DB - d) / (self.UST_DB - self.ALT_DB) * self.height()

    def paintEvent(self, _):
        c, W, H = QPainter(self), self.width(), self.height()
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        getattr(self, f"_{self.tur}")(c, W, H)

    def _spektrum(self, c, W, H):
        for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
            c.fillRect(QRectF(self._x(f), 0, 1, H), QColor(tema.CIZGI))
            _yaz(c, QRectF(self._x(f) + 4, H - 16, 40, 14), f"{f // 1000}k" if f >= 1000 else str(f), 10, tema.YAZI3)
        for d in range(0, self.ALT_DB, -12 if H > 260 else -24):
            c.fillRect(QRectF(0, self._y(d), W, 1), QColor(tema.KENAR if not d else tema.CIZGI))
            _yaz(c, QRectF(4, self._y(d) + 1, 40, 14), f"{d} dB" if not d else str(d), 10, tema.YAZI3)
        if self.d is not None:
            xl = np.linspace(0, W, len(self.d)).tolist()
            c.setRenderHint(QPainter.Antialiasing)
            l = [QPointF(x, y) for x, y in zip(xl, np.minimum(self._y(self.d), H).tolist())]
            c.setPen(Qt.NoPen)
            c.setBrush(_saydam(tema.VURGU, 60))
            c.drawPolygon(QPolygonF([QPointF(0, H), *l, QPointF(W, H)]))
            c.setPen(QPen(QColor(tema.VURGU), 1))
            c.drawPolyline(QPolygonF(l))
            c.setRenderHint(QPainter.Antialiasing, False)
            c.setPen(QPen(QColor(tema.YAZI3), 1))
            c.drawPolyline(QPolygonF([QPointF(x, y) for x, y in zip(xl, np.minimum(self._y(self.tepe), H).tolist())]))
        self._imlec(c, W, 20 * 1000 ** (self.fare.x() / W) if self.fare else None)

    def _spektrogram(self, c, W, H):
        h, w = self.gram.shape
        c.setRenderHint(QPainter.SmoothPixmapTransform)
        c.drawImage(QRectF(0, 0, W, H), QImage(self.gram.tobytes(), w, h, w * 4, QImage.Format_RGB32))
        for f in (100, 1000, 10000):
            y = H - math.log(f / 20) / math.log(1000) * H
            c.fillRect(QRectF(0, y, W, 1), QColor(255, 255, 255, 40))
            _yaz(c, QRectF(4, y - 15, 40, 14), f"{f // 1000}k" if f >= 1000 else str(f), 10, tema.YAZI2)
        self._imlec(c, W, 20 * 1000 ** (1 - self.fare.y() / H) if self.fare else None)

    def _osiloskop(self, c, W, H):
        x = self.dalga()
        for i in range(1, 10):
            c.fillRect(QRectF(W * i / 10, 0, 1, H), QColor(tema.CIZGI))
        c.fillRect(QRectF(0, H / 2, W, 1), QColor(tema.KENAR))
        c.setRenderHint(QPainter.Antialiasing)
        n = x.shape[1]
        for k, renk in ((1, tema.YAZI3), (0, tema.VURGU)):
            if n > 2 * W:  # sütun başına en alçak ve en yüksek
                m = n // W
                p = x[k, :m * W].reshape(W, m)
                y, xl = np.stack([p.min(1), p.max(1)], 1).ravel(), np.repeat(np.arange(W), 2)
            else:
                y, xl = x[k], np.linspace(0, W, n)
            c.setPen(QPen(QColor(renk), 1))
            c.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(xl.tolist(), (H / 2 - np.clip(y, -1, 1) * H / 2 * 0.95).tolist())]))
        self._etiket(c, W, f"{virgul(f'{self.ms / 10:.1f}')} ms / kare")

    def _etiket(self, c, W, metin):
        r = QRectF(W - 196, 6, 190, 20)
        c.fillRect(r, _saydam(tema.PANEL, 220))
        _yaz(c, r.adjusted(6, 0, -6, 0), metin, 11, tema.YAZI, Qt.AlignRight | Qt.AlignVCenter)

    def _imlec(self, c, W, f):
        if f and 20 <= f <= 20000:
            p, s = olcum.nota(f)
            self._etiket(c, W, f"{f:.0f} Hz · {nota_yaz(p)} {s:+.0f} sent")


class Kart(QWidget):
    """Ölçer kartının başlığı ve zemini."""

    def __init__(self, ad, en):
        super().__init__()
        self.ad = ad
        self.setFixedWidth(en)
        self.setAccessibleName(ad)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(tema.GIRDI))
        c.drawRoundedRect(QRectF(self.rect()), 6, 6)
        _yaz(c, QRectF(10, 6, self.width() - 20, 16), self.ad, 10, tema.YAZI3, kalin=True)
        self.ciz(c, QRectF(10, 28, self.width() - 20, self.height() - 36))


class Uyum(Kart):
    """Sağ sol dağılımı ve fazı: dik çizgi tek kanal, yayılan bulut geniş, yatay çizgi ters fazlı ses."""

    def __init__(self):
        super().__init__("SAĞ SOL UYUMU", 200)
        self.x, self.u = np.zeros((2, 0), np.float32), None
        self.setToolTip("Dik çizgi: tek kanal. Bulut: geniş ses. Yatay çizgi: ters faz; tek hoparlörde ses kaybolur.")

    def ver(self, x):
        if x.shape[1]:
            u = olcum.uyum(x)
            self.u = u if u is None or self.u is None else self.u + (u - self.u) * 0.2
            self.x = np.concatenate([self.x, x], 1)[:, -1500:]
            self.update()
        elif self.x.shape[1]:
            self.x, self.u = self.x[:, :0], None
            self.update()

    def ciz(self, c, r):
        k = min(r.width(), r.height() - 34)
        if k > 40:
            o, y = QPointF(r.center().x(), r.y() + k / 2), k / 2
            c.setPen(QPen(QColor(tema.CIZGI), 1))
            c.drawPolygon(QPolygonF([o + QPointF(0, -y), o + QPointF(y, 0), o + QPointF(0, y), o + QPointF(-y, 0)]))
            c.drawLine(o + QPointF(0, -y), o + QPointF(0, y))
            c.setRenderHint(QPainter.Antialiasing, False)
            c.setPen(QPen(_saydam(tema.VURGU, 170), 1))
            q = np.clip(np.stack([self.x[1] - self.x[0], -self.x[0] - self.x[1]]) / 2, -1, 1) * y
            c.drawPoints(QPolygonF([QPointF(o.x() + a, o.y() + b) for a, b in q.T.tolist()]))
            c.setRenderHint(QPainter.Antialiasing)
            _yaz(c, QRectF(o.x() - y, o.y() - y, 14, 14), "L", 10, tema.YAZI3)
            _yaz(c, QRectF(o.x() + y - 14, o.y() - y, 14, 14), "R", 10, tema.YAZI3, Qt.AlignRight)
        b = QRectF(r.x(), r.bottom() - 24, r.width(), 6)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(tema.CIZGI))
        c.drawRoundedRect(b, 3, 3)
        if self.u is not None:
            c.setBrush(QColor("#d8695f" if self.u < 0 else "#4fae60"))
            c.drawEllipse(QPointF(b.x() + (self.u + 1) / 2 * b.width(), b.center().y()), 5, 5)
        for m, h in (("-1", Qt.AlignLeft), ("" if self.u is None else virgul(f"{self.u:.2f}"), Qt.AlignHCenter), ("+1", Qt.AlignRight)):
            _yaz(c, QRectF(r.x(), r.bottom() - 15, r.width(), 14), m, 10, tema.YAZI if h == Qt.AlignHCenter else tema.YAZI3, h)


class Yuksek(Kart):
    """Ses yüksekliğinin sayıları."""

    def __init__(self):
        super().__init__("SES YÜKSEKLİĞİ", 210)
        self.y, self.sarki = olcum.Yukseklik(), None
        self.setToolTip("Kulağa göre yükseklik (LUFS). Dinleme siteleri şarkıyı kendi hedefine getirir; gerçek tepe -1 dB'yi geçmesin.")

    def sifirla(self):
        self.y, self.sarki = olcum.Yukseklik(), None
        self.update()

    def ver(self, x):
        if x.shape[1]:
            self.y.ver(x)
            self.update()

    def satirlar(self):
        y = self.sarki or self.y
        l = [] if self.sarki else [("Anlık (0,4 sn)", _db(y.anlik)), ("Kısa (3 sn)", _db(y.kisa))]
        return [*l, ("Bütün şarkı" if self.sarki else "Baştan beri", _db(y.butun, " LUFS")), ("Hareket aralığı", _db(y.aralik, " LU")), ("Gerçek tepe", _db(y.tepe, " dB"))]

    def ciz(self, c, r):
        l = self.satirlar()
        h = min(24, r.height() / len(l))
        for i, (ad, x) in enumerate(l):
            s = QRectF(r.x(), r.y() + i * h, r.width(), h)
            tasti = ad == "Gerçek tepe" and (self.sarki or self.y).tepe > -1
            _yaz(c, s, ad, 11, tema.YAZI2)
            _yaz(c, s, x, 12, "#e8776c" if tasti else tema.YAZI, Qt.AlignRight | Qt.AlignVCenter, True)


class Akort(Kart):
    """Çalan tek sesin notası ve sapması."""

    def __init__(self):
        super().__init__("AKORT", 210)
        self.x, self.f, self.la, self.bos = np.zeros(8192, np.float32), None, 440, 0
        self.setToolTip("Tek nota çal. Kendi çalgını akort etmek için kaynağı Mikrofon yap.")

    def ver(self, x):
        if x.shape[1]:
            self.x = np.concatenate([self.x, x.mean(0)])[-8192:]
            f = olcum.perde(self.x)
        else:
            f = None
        if f is None:
            self.bos += 1
            if self.bos < 20 or self.f is None:  # nota sönerken son gösterdiği kalsın
                return
            self.f = None
        else:
            self.f = f if self.f is None or self.bos or abs(f / self.f - 1) > 0.02 else self.f + (f - self.f) * 0.35
            self.bos = 0
        self.update()

    def ciz(self, c, r):
        if self.f is None:
            _yaz(c, QRectF(r.x(), r.y(), r.width(), min(r.height(), 80)), "Tek nota çal", 11, tema.YAZI3, Qt.AlignCenter)
            return
        p, s = olcum.nota(self.f, self.la)
        iyi = abs(s) <= 4
        renk = "#6cc07c" if iyi else tema.VURGU
        _yaz(c, QRectF(r.x(), r.y(), r.width(), 34), nota_yaz(p), 24, renk, Qt.AlignCenter, True)
        b = QRectF(r.x() + 4, r.y() + 48, r.width() - 8, 4)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(tema.CIZGI))
        c.drawRect(b)
        c.drawRect(QRectF(b.center().x() - 1, b.y() - 6, 2, 16))
        c.setBrush(QColor(renk))
        c.drawEllipse(QPointF(b.center().x() + s / 50 * b.width() / 2, b.center().y()), 6, 6)
        _yaz(c, QRectF(r.x(), r.y() + 60, r.width(), 18), "Tamam" if iyi else f"{abs(s):.0f} sent {'tiz' if s > 0 else 'pes'}", 12, tema.YAZI, Qt.AlignCenter)
        _yaz(c, QRectF(r.x(), r.y() + 80, r.width(), 16), virgul(f"{self.f:.1f} Hz"), 10, tema.YAZI3, Qt.AlignCenter)


class Olcerler(QWidget):
    """Sekmenin gövdesi: solda büyük ekran, sağda kartlar."""

    def __init__(self):
        super().__init__()
        self.dugmeler = []  # dar pencerede yazısı kalkan düğmeler
        self.d, self.ustuste = QGridLayout(self), None
        self.d.setContentsMargins(8, 0, 8, 8)
        self.d.setSpacing(8)
        self.d.setColumnStretch(0, 1)
        self.buyuk, self.uyum, self.yuksek, self.akort = Buyuk(), Uyum(), Yuksek(), Akort()
        self._diz(False)

    def _diz(self, ustuste):
        """Yer varsa akort, ses yüksekliğinin altına iner; büyük ekrana yer kalır."""
        if ustuste != self.ustuste:
            self.ustuste = ustuste
            self.d.addWidget(self.buyuk, 0, 0, 2, 1)
            self.d.addWidget(self.uyum, 0, 1, 2, 1)
            self.d.addWidget(self.yuksek, 0, 2, 1 if ustuste else 2, 1)
            self.d.addWidget(self.akort, *((1, 2, 1, 1) if ustuste else (0, 3, 2, 1)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._diz(self.height() >= 300)
        genis = self.width() >= 880  # dar pencerede yazılar kesilmesin
        self.uyum.setVisible(genis)
        for b in self.dugmeler:
            b.setText(f" {b.accessibleName()}" if genis else "")

    def ver(self, x):
        for o in (self.buyuk, self.uyum, self.yuksek, self.akort):
            o.ver(x)

    def sifirla(self):
        self.buyuk.temizle()
        self.yuksek.sifirla()


class Olcumlu:
    """Muzik penceresinin Ölçerler sekmesi."""

    def _olcum_kur(self, serit, dilimler, alan):
        self.olcerler, self.o_mik, self.o_parca = Olcerler(), None, []
        self.o_kaynak = QComboBox()
        self.o_kaynak.setAccessibleName("Ölçülen ses")
        self.o_kaynak.setToolTip("Hangi ses ölçülsün")
        self.o_kaynak.setMinimumWidth(130)
        self.o_kaynak.activated.connect(lambda _: self._olcum_kaynagi())
        self.o_tur, self.o_dugme = QButtonGroup(self), {}
        for ad, etiket in (("spektrum", "Spektrum"), ("spektrogram", "Spektrogram"), ("osiloskop", "Osiloskop")):
            b = self.o_dugme[ad] = QPushButton(tema.simge({"spektrum": "olcer", "osiloskop": "dalga"}.get(ad, "zaman")), f" {etiket}", checkable=True, checked=ad == "spektrum")
            b.setIconSize(QSize(14, 14))
            b.setAccessibleName(etiket)
            b.setToolTip(etiket)
            self.olcerler.dugmeler.append(b)
            b.clicked.connect(lambda _, ad=ad: self.olcerler.buyuk.sec(ad))
            self.o_tur.addButton(b)
        sifirla = QPushButton("Sıfırla")
        sifirla.setToolTip("Ses yüksekliğini baştan ölç")
        sifirla.clicked.connect(self.olcerler.sifirla)
        self.o_sarki = QPushButton("Bütün şarkıyı ölç")
        self.o_sarki.setToolTip("Şarkıyı çalmadan baştan sona hesaplar")
        self.o_sarki.clicked.connect(self.sarkiyi_olc)
        self.o_hedef = QComboBox()
        for x, ad in HEDEFLER:
            self.o_hedef.addItem(f"{x} LUFS", x)
            self.o_hedef.setItemData(self.o_hedef.count() - 1, ad, Qt.ToolTipRole)
        self.o_hedef.setAccessibleName("Yükseklik hedefi")
        self.o_hedef.setToolTip("Şarkının yüksekliği neyle karşılaştırılsın: " + ", ".join(f"{ad} {x}" for x, ad in HEDEFLER))
        self.o_hedef.setCurrentIndex(max(self.o_hedef.findData(next(iter(self._sakli("lufs")), None)), 0))
        self.o_hedef.activated.connect(self._hedef_yaz)
        self.o_la = QSpinBox()
        self.o_la.setRange(400, 480)
        self.o_la.setSuffix(" Hz")
        self.o_la.setAccessibleName("La sesinin sıklığı")
        self.o_la.setToolTip("Akort aletinin La sesi")
        self.o_la.setValue(next((x for x in self._sakli("la") if type(x) is int), 440))
        self.olcerler.akort.la = self.o_la.value()
        self.o_la.valueChanged.connect(self._la_yaz)
        self.o_isci = Isci(self, True)
        self.o_isci.bitti.connect(self._sarki_olculdu)
        self.o_isci.hata.connect(lambda _, m: (self.o_sarki.setEnabled(True), self.haber(f"Ölçülemedi: {m}")))
        return alan(serit(self.o_kaynak, dilimler(self.o_dugme.values()), None, "La", self.o_la, "Hedef", self.o_hedef, sifirla, self.o_sarki), self.olcerler)

    def _la_yaz(self, x):
        self.olcerler.akort.la = x
        self.olcerler.akort.update()
        self._sakli("la", [x])

    def _hedef_yaz(self):
        self._sakli("lufs", [self.o_hedef.currentData()])
        if self.olcerler.yuksek.sarki:
            self._hedefi_soyle()

    def _olcum_ac(self):
        """Sekme açılınca: izlerin listesi yenilenir."""
        eski, M = self.o_kaynak.currentData(), self.v["mikser"]
        self.o_kaynak.clear()
        for i in range(len(M)):
            self.o_kaynak.addItem(self._iz_adi(i), i)
        self.o_kaynak.addItem("Mikrofon", MIKROFON)
        self.o_kaynak.setCurrentIndex(max(self.o_kaynak.findData(eski), 0))
        self._olcum_kaynagi()

    def _olcum_kaynagi(self):
        """Seçilen ses ölçülmeye başlar; sekme kapalıysa ne motor ne mikrofon çalışır."""
        i = self.o_kaynak.currentData() if self.olcerler.isVisible() else None
        self.motor.dinlet(i if i != MIKROFON else None)
        if (i == MIKROFON) != bool(self.o_mik):
            if self.o_mik:
                self.o_mik.kapat()
                self.o_mik = None
            else:
                try:
                    self.o_mik = self.mikrofon(self.m_aygit.currentData() or "", self.o_parca.append)
                except ValueError as e:
                    self.haber(str(e))
                    self.o_kaynak.setCurrentIndex(0)
                    self.motor.dinlet(0)
        self.o_parca.clear()

    def _olcum_yurut(self):
        """Ekran yenilenirken: gelen sesi göstergelere dağıtır."""
        if not self.olcerler.isVisible():
            if self.o_mik or self.motor.dinlenen is not None:
                self._olcum_kaynagi()
            return
        if self.motor.dinlenen is None and not self.o_mik:
            self._olcum_kaynagi()
        l = self.motor.ham_al()
        if self.o_mik:
            l = self.o_parca[:]
            self.o_parca.clear()
            if self.o_mik.hiz != ses.HIZ:
                l = [ses.hizlandir(x, self.o_mik.hiz / ses.HIZ) for x in l if x.shape[1]]
        self.olcerler.ver(np.concatenate(l, 1) if l else np.zeros((2, 0), np.float32))

    def sarkiyi_olc(self):
        v, o = json.loads(json.dumps(self.v)), dict(self.ornekler)
        self.o_sarki.setEnabled(False)
        self.haber("Şarkı ölçülüyor...")
        self.o_isci.ekle(None, lambda: olcum.olc(motor.dok(v, o)))

    def _sarki_olculdu(self, _, y):
        self.o_sarki.setEnabled(True)
        self.olcerler.yuksek.sarki = y
        self.olcerler.yuksek.update()
        self._hedefi_soyle()

    def _hedefi_soyle(self):
        y, hedef = self.olcerler.yuksek.sarki, self.o_hedef.currentData()
        fark = hedef - y.butun
        if y.butun < -70:
            self.haber("Şarkıdan ses çıkmadı.")
        else:
            sonuc = "hedefine uygun" if abs(fark) < 1 else f"hedefinin {_db(abs(fark))} dB {'altında' if fark > 0 else 'üstünde'}"
            self.haber(f"Şarkı {_db(y.butun)} LUFS, gerçek tepe {_db(y.tepe)} dB. {hedef} LUFS {sonuc}.")
