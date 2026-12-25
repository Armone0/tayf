# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü: Tayf açılınca modül sorar. Logodaki ışık çubuğu renklerine ayrılıp modül kartlarına iner."""
import math
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QAbstractButton, QHBoxLayout, QMenu, QPushButton, QWidget

import tema

# Sırası her yerde aynıdır: 0 fotoğraf, 1 stüdyo, 2 çizim, 3 sayfa. (ad, simge, tür, ne işe yarar, adı nereden)
MODULLER = (
    ("Ayzıt", "ayarlar", "Fotoğraf", "Işık, renk, maske ve onarım", "Adını güzellik tanrıçasından alır."),
    ("Ülgen", "katmanlar", "Katmanlar", "Fotoğraf birleştirme, afiş, arka plan silme", "Adını kat kat göğün yaratıcısından alır."),
    ("Tulpar", "kalem", "Çizim", "Logo, ikon ve şekiller", "Adını kanatlı attan alır."),
    ("Ulukayın", "sayfa", "Sayfalar", "Broşür, sunum, kartvizit ve PDF", "Adını yapraklı dünya ağacından alır."))
IPUCU = "Fotoğrafı ya da projeyi bu pencereye sürükleyebilirsin; doğru modülde açılır."
ARA, KOL, CUBUK_EN, CUBUK_BOY = 20, 46, 272, 30


def _yazi(c, r, metin, boy, renk, kalin=False, hiza=Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap):
    f = QFont("Segoe UI")
    f.setPixelSize(boy)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    c.setFont(f)
    c.setPen(QColor(renk))
    if not hiza & Qt.TextWordWrap:
        metin = QFontMetrics(f).elidedText(metin, Qt.ElideMiddle, int(r.width()))
    c.drawText(r, int(hiza), metin)


class Kart(QAbstractButton):
    """Bir modülün kartı. is_: açık iş varsa {"resim", "ad", "durum", "uyari"}, yoksa None."""

    def __init__(self, ebeveyn, sira):
        super().__init__(ebeveyn)
        self.ad, simge, self.tur, self.acik, koken = MODULLER[sira]
        self.renk, self.is_ = tema.LOGO[sira], None
        self.simge = tema.simge(simge, self.renk)
        self.setToolTip(f"{self.acik}\n{koken}")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.yaz(None)

    def yaz(self, is_):
        self.is_ = is_
        self.setAccessibleName(f"{self.ad}: {self.tur}" + (f", {is_['ad']}, {is_['durum']}" if is_ else ""))
        self.update()

    def secili(self):
        return self.underMouse() or self.hasFocus()

    def _degisti(self):
        self.update()
        self.parent().update()  # ışık kolunun parlaklığı da değişir

    def enterEvent(self, e):
        super().enterEvent(e)
        self._degisti()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self._degisti()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._degisti()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self._degisti()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h, sec = self.width(), self.height(), self.secili()
        kalem = 2 if sec else 1
        c.setBrush(QColor(tema.CUBUK if sec else tema.PANEL))
        c.setPen(QPen(QColor(self.renk if sec else tema.CIZGI), kalem))
        c.drawRoundedRect(QRectF(0, 0, w, h).adjusted(kalem / 2, kalem / 2, -kalem / 2, -kalem / 2), 14, 14)
        c.fillRect(QRectF((w - KOL) / 2, 0, KOL, 4), QColor(self.renk))
        self.simge.paint(c, 24, 28, 40, 40)
        _yazi(c, QRectF(24, 80, w - 40, 32), self.ad, 22, tema.YAZI, True)
        _yazi(c, QRectF(24, 113, w - 40, 20), self.tur, 13, QColor(self.renk).lighter(118), True)
        _yazi(c, QRectF(24, 137, w - 40, 40), self.acik, 13, tema.YAZI2)
        if not self.is_:
            return
        r = QRectF(24, 190, w - 48, h - 190 - 58)
        resim = self.is_["resim"]
        if resim and not resim.isNull() and r.height() > 20:
            o = max(r.width() / resim.width(), r.height() / resim.height())
            en, boy = r.width() / o, r.height() / o
            kose = QPainterPath()
            kose.addRoundedRect(r, 6, 6)
            c.save()
            c.setClipPath(kose)
            c.fillRect(r, QColor("#ffffff"))  # saydam çizim de görünsün
            c.drawImage(r, resim, QRectF((resim.width() - en) / 2, (resim.height() - boy) * 0.4, en, boy))
            c.restore()
        tek = Qt.AlignLeft | Qt.AlignVCenter
        _yazi(c, QRectF(24, h - 50, w - 48, 18), self.is_["ad"], 12, tema.YAZI, hiza=tek)
        _yazi(c, QRectF(24, h - 32, w - 48, 18), self.is_["durum"], 12, tema.VURGU if self.is_["uyari"] else tema.YAZI3, hiza=tek)


class AnaMenu(QWidget):
    secildi = pyqtSignal(int)        # modül
    dosya_istendi = pyqtSignal()
    birakildi = pyqtSignal(object)   # sürüklenen dosyanın yolu
    egitim_istendi = pyqtSignal(int)  # modül; -1 yenilikler turu

    def __init__(self, kapat):
        super().__init__()
        self.kapat = kapat  # Tayf'ı kapatır; vazgeçilirse False döner
        self.setWindowTitle("Tayf")
        self.setMinimumSize(900, 620)
        self.setAcceptDrops(True)
        self.ipucu = IPUCU
        self.kartlar = [Kart(self, i) for i in range(len(MODULLER))]
        for i, k in enumerate(self.kartlar):
            k.clicked.connect(lambda _, i=i: self.secildi.emit(i))
        self.alt = QWidget(self, objectName="bosluk")
        d = QHBoxLayout(self.alt)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(8)
        self.ac_d, self.egitim_d = QPushButton(tema.simge("ac"), "Dosya aç..."), QPushButton(tema.simge("tikla"), "Eğitim")
        self.ac_d.setShortcut("Ctrl+O")
        self.ac_d.setToolTip("Fotoğraf ya da proje aç (Ctrl+O)")
        self.ac_d.clicked.connect(self.dosya_istendi)
        m = QMenu(self.egitim_d)
        for i, (ad, simge, tur, *_) in enumerate(MODULLER):
            m.addAction(tema.simge(simge), f"{ad}: {tur.lower()}", lambda i=i: self.egitim_istendi.emit(i))
        m.addSeparator()
        m.addAction("Yenilikler turu", lambda: self.egitim_istendi.emit(-1))
        self.egitim_d.setMenu(m)
        for b in (self.ac_d, self.egitim_d):
            b.setObjectName("hap")
            b.setIconSize(QSize(16, 16))
            d.addWidget(b)

    def isler(self, liste):
        """Kartlara açık işleri yazar; sıra MODULLER'deki gibidir."""
        for k, is_ in zip(self.kartlar, liste):
            k.yaz(is_)
        self._yerles()

    def _yerles(self):
        """Pencere daralınca önce ışık kolları kısalır, sonra kartlar daralır."""
        W, H, n = self.width(), self.height(), len(self.kartlar)
        kart = 344 if any(k.is_ for k in self.kartlar) else 200
        alt = 110
        self.kol = max(70, min(250, H - alt - 62 - CUBUK_BOY - kart - 40))
        kart = min(kart, H - alt - 62 - CUBUK_BOY - self.kol - 16)
        self.ust = max(8, (H - alt - 62 - CUBUK_BOY - self.kol - kart) // 2) + 62  # ışık çubuğunun üstü
        en = min(276, (W - 80 - (n - 1) * ARA) // n)
        x = (W - n * en - (n - 1) * ARA) // 2
        for i, k in enumerate(self.kartlar):
            k.setGeometry(x + i * (en + ARA), self.ust + CUBUK_BOY + self.kol, en, kart)
        self.alt.adjustSize()
        self.alt.move((W - self.alt.width()) // 2, H - 88)
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._yerles()

    def _kol_yolu(self, ust, alt):
        """Çubuktaki noktadan karta inen, eğrisi boyunca eşit kalınlıkta kol."""
        y0, y1 = self.ust + CUBUK_BOY - 6, self.ust + CUBUK_BOY + self.kol + 2
        orta, o = QPainterPath(QPointF(ust, y0)), y1 - y0
        orta.cubicTo(ust, y0 + o * 0.55, alt, y0 + o * 0.45, alt, y1)
        sol, sag = [], []
        for j in range(61):
            t = j / 60
            p, a, g = orta.pointAtPercent(t), math.radians(orta.angleAtPercent(t)), (34 + (KOL - 34) * t) / 2
            dx, dy = math.sin(a) * g, math.cos(a) * g
            sol.append(QPointF(p.x() + dx, p.y() + dy))
            sag.append(QPointF(p.x() - dx, p.y() - dy))
        yol = QPainterPath()
        yol.addPolygon(QPolygonF(sol + sag[::-1]))
        yol.setFillRule(Qt.WindingFill)
        return yol, y0, y1

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        W, n = self.width(), len(self.kartlar)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        secili = any(k.secili() for k in self.kartlar)
        for i, k in enumerate(self.kartlar):
            yol, y0, y1 = self._kol_yolu(W / 2 + (i - (n - 1) / 2) * 34, k.geometry().center().x() + 0.5)
            g, son = QLinearGradient(0, y0, 0, y1), QColor(k.renk)
            g.setColorAt(0, son)
            son.setAlpha(110 if secili and not k.secili() else 255)
            g.setColorAt(1, son)
            c.fillPath(yol, g)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor("#f4f1ea"))
        c.drawRoundedRect(QRectF((W - CUBUK_EN) / 2, self.ust, CUBUK_EN, CUBUK_BOY), CUBUK_BOY / 2, CUBUK_BOY / 2)
        _yazi(c, QRectF(0, self.ust - 60, W, 40), "Ne yapmak istiyorsun?", 24, tema.YAZI, True, Qt.AlignCenter)
        _yazi(c, QRectF(20, self.height() - 42, W - 40, 20), self.ipucu, 12, tema.YAZI3, hiza=Qt.AlignCenter)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.birakildi.emit(Path(e.mimeData().urls()[0].toLocalFile()))

    def closeEvent(self, e):
        e.setAccepted(self.kapat())
