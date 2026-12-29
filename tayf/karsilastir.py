# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""İki fotoğrafı yan yana karşılaştırma: yakınlık ve konum ikisinde birlikte değişir, benzer çekimlerden iyisi seçilir."""
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QPainter, QPen
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QShortcut, QVBoxLayout, QWidget

import dil
import gecis
import islem
import tema


class Goz(QWidget):
    """Tek fotoğraf. gorus sözlüğü iki gözde ortaktır: {oran: ekran/fotoğraf pikseli ya da None (sığdır), merkez: [0..1, 0..1]}"""
    degisti = pyqtSignal()
    basildi = pyqtSignal()

    def __init__(self, gorus):
        super().__init__()
        self.tekerlek = gecis.Akici(self, lambda adim, yer: self.yakinlas(self._cerceve().width() / self.tam.width() * self.devicePixelRatioF() * 1.25 ** adim, yer))
        self.gorus, self.tam, self.kucuk, self.yazi, self.etkin, self.son = gorus, None, None, "", False, None
        self.setMinimumSize(300, 240)

    def goster(self, resimler, yazi=""):
        self.tam, self.kucuk = resimler or (None, None)
        self.yazi = yazi
        self.update()

    def _sigdir(self):
        return min((self.width() - 16) / self.tam.width(), (self.height() - 16) / self.tam.height())

    def _cerceve(self):
        oran = self.gorus["oran"]
        s = max(oran / self.devicePixelRatioF(), self._sigdir()) if oran else self._sigdir()
        w, h = self.tam.width() * s, self.tam.height() * s
        x, y = (min(max(m, pay), 1 - pay) for m, pay in ((m, min(0.5, alan / 2 / boy)) for m, alan, boy in (
            (self.gorus["merkez"][0], self.width(), w), (self.gorus["merkez"][1], self.height(), h))))
        return QRectF(self.width() / 2 - x * w, self.height() / 2 - y * h, w, h)

    def yakinlas(self, oran, pos):
        """pos: ekranda yeri değişmeyecek nokta."""
        self.tekerlek.kes()
        k = self._cerceve()
        u, v = (pos.x() - k.left()) / k.width(), (pos.y() - k.top()) / k.height()
        sigdir = self._sigdir() * self.devicePixelRatioF()
        self.gorus["oran"] = None if oran is None or oran <= sigdir else min(oran, 8)
        s = (self.gorus["oran"] or sigdir) / self.devicePixelRatioF()
        self.gorus["merkez"] = [u - (pos.x() - self.width() / 2) / (self.tam.width() * s), v - (pos.y() - self.height() / 2) / (self.tam.height() * s)]
        self.degisti.emit()

    def wheelEvent(self, e):
        if self.tam:
            self.tekerlek.ekle(e.angleDelta().y() / 120, QPointF(e.pos()), abs(e.angleDelta().y()) < 60)

    def mouseDoubleClickEvent(self, e):
        if self.tam:
            self.yakinlas(None if self.gorus["oran"] else 1, e.localPos())

    def mousePressEvent(self, e):
        self.basildi.emit()
        self.son = e.localPos()

    def mouseMoveEvent(self, e):
        if self.tam and self.son is not None:
            k, d = self._cerceve(), e.localPos() - self.son
            orta = [(self.width() / 2 - k.left()) / k.width(), (self.height() / 2 - k.top()) / k.height()]  # sınıra dayanmış merkez birikmesin
            self.gorus["merkez"] = [orta[0] - d.x() / k.width(), orta[1] - d.y() / k.height()]
            self.son = e.localPos()
            self.degisti.emit()

    def mouseReleaseEvent(self, e):
        self.son = None

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        if self.tam:
            k = self._cerceve()
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            resim = self.kucuk if k.width() * self.devicePixelRatioF() <= self.kucuk.width() else self.tam
            c.drawImage(k, resim, QRectF(resim.rect()))
        else:
            c.setPen(QColor(tema.YAZI2))
            c.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, dil.c(self.yazi))
        c.setPen(QPen(QColor(tema.VURGU if self.etkin else tema.KENAR), 2))
        c.drawRect(self.rect().adjusted(1, 1, -1, -1))


class Karsilastirma(QDialog):
    def __init__(self, ebeveyn, isci, yollar, sol, sag, uret, isaret, isaretle):
        """uret(yol) -> (tam boy QImage, küçük QImage), iş parçacığında çalışır. isaret(yol) -> yıldız, bayrak ve renk; isaretle(yol, anahtar, değer)."""
        super().__init__(ebeveyn, Qt.Window)
        self.setWindowTitle("Karşılaştır - Tayf")
        self.isci, self.yollar, self.sira = isci, yollar, [sol, sag]
        self.uret, self.isaret, self.isaretle = uret, isaret, isaretle
        self.resimler, gorus = {}, {"oran": None, "merkez": [0.5, 0.5]}
        self.gozler, self.adlar = [Goz(gorus), Goz(gorus)], [QLabel(), QLabel()]
        d, orta, alt = QVBoxLayout(self), QHBoxLayout(), QHBoxLayout()
        for i, g in enumerate(self.gozler):
            y = QVBoxLayout()
            y.addWidget(g, 1)
            y.addWidget(self.adlar[i], 0, Qt.AlignCenter)
            orta.addLayout(y, 1)
            g.degisti.connect(lambda: [x.update() for x in self.gozler])
            g.basildi.connect(lambda i=i: self.etkinles(i))
        ipucu = QLabel("Tekerlek: ikisini birden yakınlaştırır · S seçildi, X reddedildi, U kaldır, 1-5 yıldız: turuncu çerçevedekine", objectName="ipucu")
        alt.addWidget(ipucu)
        alt.addStretch(1)
        self.dugmeler = {}
        for ad, tus, islev, metin in (("onceki", "Left", lambda: self.gez(-1), "Sağda öncekini aç"), ("sonraki", "Right", lambda: self.gez(1), "Sağda sonrakini aç"),
                                      ("sola", "Return", self.sola_al, "Sağdakini sola al"), ("kapat", None, self.reject, "Kapat")):
            b = self.dugmeler[ad] = QPushButton(metin, autoDefault=False, objectName="ana" if ad == "kapat" else "")
            b.clicked.connect(lambda _, f=islev: f())
            alt.addWidget(b)
            if tus:
                b.setToolTip({"Left": "Sol ok", "Right": "Sağ ok", "Return": "Enter"}[tus])
                QShortcut(QKeySequence(tus), self, islev)
        for tus, k, n in (("S", "bayrak", 1), ("X", "bayrak", -1), ("U", "bayrak", 0), *((str(n), "yildiz", n) for n in range(6)),
                          *((str(n + 5), "renk_etiketi", n) for n in range(1, 5))):
            QShortcut(QKeySequence(tus), self, lambda k=k, n=n: self._isaret_ver(k, n))
        d.addLayout(orta, 1)
        d.addLayout(alt)
        self.resize(1280, 760)
        self.setWindowState(Qt.WindowMaximized)
        isci.bitti.connect(self._geldi)
        isci.hata.connect(self._gelmedi)
        self.finished.connect(self._birak)
        self.etkinles(1)
        self._yukle()

    def _birak(self):
        """Pencere, sahibi kapanana dek yaşar; tam boy resimler bellekte kalmasın."""
        self.isci.bosalt()
        self.isci.bitti.disconnect(self._geldi)
        self.isci.hata.disconnect(self._gelmedi)
        self.resimler = {}
        for g in self.gozler:
            g.goster(None)

    def _yukle(self):
        acik = [self.yollar[i] for i in self.sira]
        self.resimler = {y: r for y, r in self.resimler.items() if y in acik}
        self.isci.bosalt()
        for y, g in zip(acik, self.gozler):
            g.goster(self.resimler.get(y), f"{y.name} açılıyor...")
            if y not in self.resimler:
                self.isci.ekle(y, lambda y=y: self.uret(y))
        self._adlari_yaz()
        for ad, yon in (("onceki", -1), ("sonraki", 1)):
            self.dugmeler[ad].setEnabled(self._komsu(yon) is not None)

    def _geldi(self, yol, resimler):
        for i, g in zip(self.sira, self.gozler):
            if self.yollar[i] == yol:
                self.resimler[yol] = resimler
                g.goster(resimler)

    def _gelmedi(self, yol, hata):
        for i, g in zip(self.sira, self.gozler):
            if self.yollar[i] == yol:
                g.goster(None, f"{yol.name} açılamadı: {hata}")

    def _komsu(self, yon):
        """Sağda açılacak sıradaki fotoğraf; soldaki atlanır, uçta None."""
        i = self.sira[1] + yon
        i += yon * (i == self.sira[0])
        return i if 0 <= i < len(self.yollar) else None

    def gez(self, yon):
        i = self._komsu(yon)
        if i is not None:
            self.sira[1] = i
            self._yukle()

    def sola_al(self):
        """Sağdaki daha iyi: sola geçer, sağa sıradaki gelir. Sırada fotoğraf yoksa ikisi yer değiştirir."""
        eski = self.sira[0]
        self.sira[0] = self.sira[1]
        i = self._komsu(1)
        self.sira[1] = eski if i is None else i
        self._yukle()

    def etkinles(self, i):
        self.etkin = i
        for n, g in enumerate(self.gozler):
            g.etkin = n == i
            g.update()

    def _isaret_ver(self, k, n):
        self.isaretle(self.yollar[self.sira[self.etkin]], k, n)
        self._adlari_yaz()

    def _adlari_yaz(self):
        for i, o in zip(self.sira, self.adlar):
            v = self.isaret(self.yollar[i])
            renk = f' <span style="color: {islem.ETIKET_RENK[v["renk_etiketi"] - 1][1]}">●</span>' if v["renk_etiketi"] else ""
            o.setTextFormat(Qt.RichText)
            o.setText({1: "✓ ", 0: "", -1: "✕ "}[v["bayrak"]] + "★" * v["yildiz"] + " " + self.yollar[i].name.replace("&", "&amp;").replace("<", "&lt;") + renk)
