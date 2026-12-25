# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü: Tayf açılınca modül sorar. Logodaki ışık çubuğu renklerine ayrılıp modül kartlarına iner."""
import math
from pathlib import Path

from PyQt5.QtCore import QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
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
# Soldan sağa dallar, yukarıdan aşağı kartları: sayı MODULLER'deki sıradır, yazı daha yapılmamış modül. Renkler logodaki sıradadır.
DALLAR = (("Görsel", (1, 0, "Mockup")), ("Çizim", (2, "Arayüz")), ("Yazı", (3, "PDF")), ("Ses ve video", ("Ses ve video", "Hareket")))
TEK = Qt.AlignLeft | Qt.AlignVCenter
KART_BOY, SATIR_ARA = 104, 16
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


def _kart_ici(c, r, simge, ad, tur, boy, renk, tur_renk, tur_kalin):
    """Kartın solunda simge, sağında ad ve türü. Dar kartta kenar boşlukları azalır."""
    x, yazi = (22, 76) if r.width() >= 220 else (12, 54)
    c.drawPixmap(QRectF(r.x() + x, r.center().y() - 18, 36, 36), simge, QRectF(simge.rect()))
    _yazi(c, QRectF(r.x() + yazi, r.center().y() - 28, r.width() - yazi - 8, 30), ad, boy, renk, True, TEK)
    _yazi(c, QRectF(r.x() + yazi, r.center().y() + 2, r.width() - yazi - 8, 22), tur, 13, tur_renk, tur_kalin, TEK)


class Kart(QAbstractButton):
    """Bir modülün kartı. is_: açık iş varsa {"ad", "durum", "uyari"}, yoksa None."""

    def __init__(self, ebeveyn, sira):
        super().__init__(ebeveyn)
        self.ad, simge, self.tur, self.acik, koken = MODULLER[sira]
        self.renk, self.is_ = next(r for r, (_, k) in zip(tema.LOGO, DALLAR) if sira in k), None
        self.ust = any(k[0] == sira for _, k in DALLAR)  # ışık kolu bu karta iner
        self.simge = tema._ciz(simge, self.renk, 108, 1.4)
        self.ipucu = f"{self.acik}\n{koken}"
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.yaz(None)

    def yaz(self, is_):
        self.is_ = is_
        self.setAccessibleName(f"{self.ad}: {self.tur}" + (f", {is_['ad']}, {is_['durum']}" if is_ else ""))
        self.setToolTip(self.ipucu + (f"\n\nAçık iş: {is_['ad']}\n{is_['durum']}" if is_ else ""))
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
        if self.ust:
            c.fillRect(QRectF((w - KOL) / 2, 0, KOL, 4), QColor(self.renk))
        _kart_ici(c, QRectF(0, 0, w, h), self.simge, self.ad, self.tur, 21, tema.YAZI, QColor(self.renk).lighter(118), True)
        if self.is_:  # açık iş var; adı ve durumu ipucunda
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(self.renk))
            c.drawEllipse(QPointF(w - 20, 20), 4, 4)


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
        self.setFocusPolicy(Qt.StrongFocus)  # açılınca hiçbir kart seçili görünmesin; Sekme tuşu ilk karta geçer
        self.arti = [tema._ciz("yeni", r, 108, 1.4) for r in tema.LOGO]
        self.kartlar = [Kart(self, i) for i in range(len(MODULLER))]
        for i, k in enumerate(self.kartlar):
            k.clicked.connect(lambda _, i=i: self.secildi.emit(i))
        sirayla = [self.kartlar[x] for _, dal in DALLAR for x in dal if isinstance(x, int)]
        for a, b in zip(sirayla, sirayla[1:]):
            self.setTabOrder(a, b)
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
        self.egitim_d.ensurePolished()
        self.egitim_d.setMinimumWidth(self.egitim_d.sizeHint().width() + 18)  # Qt menü okuna yer ayırmıyor, son harf kesiliyordu

    def isler(self, liste):
        """Kartlara açık işleri yazar; sıra MODULLER'deki gibidir."""
        for k, is_ in zip(self.kartlar, liste):
            k.yaz(is_)
        self.setFocus()
        self._yerles()

    def _yerles(self):
        """Pencere daralınca önce ışık kolları kısalır, sonra kartlar daralır."""
        W, H, n = self.width(), self.height(), len(DALLAR)
        satir = max(len(dal) for _, dal in DALLAR)
        bos = H - 110 - 62 - CUBUK_BOY - (satir - 1) * SATIR_ARA  # kollara ve kartlara kalan yükseklik
        self.kol = max(70, min(232, bos - satir * KART_BOY - 24))
        kart = min(KART_BOY, (bos - self.kol - 8) // satir)
        self.ust = max(8, (bos - self.kol - satir * kart) // 2) + 62  # ışık çubuğunun üstü
        en = min(276, (W - 80 - (n - 1) * ARA) // n)
        x = (W - n * en - (n - 1) * ARA) // 2
        self.yerler = [[QRect(x + i * (en + ARA), self.ust + CUBUK_BOY + self.kol + j * (kart + SATIR_ARA), en, kart) for j in range(len(dal))]
                       for i, (_, dal) in enumerate(DALLAR)]
        for (_, dal), yerler in zip(DALLAR, self.yerler):
            for k, r in zip(dal, yerler):
                if isinstance(k, int):
                    self.kartlar[k].setGeometry(r)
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
        W, n = self.width(), len(DALLAR)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        secili = [any(isinstance(k, int) and self.kartlar[k].secili() for k in dal) for _, dal in DALLAR]
        for i, ((ad, dal), yerler) in enumerate(zip(DALLAR, self.yerler)):
            orta, renk = QRectF(yerler[0]).center().x(), tema.LOGO[i]
            yol, y0, y1 = self._kol_yolu(W / 2 + (i - (n - 1) / 2) * 34, orta)
            g, son = QLinearGradient(0, y0, 0, y1), QColor(renk)
            g.setColorAt(0, son)
            son.setAlpha(110 if any(secili) and not secili[i] else 255)
            g.setColorAt(1, son)
            c.fillPath(yol, g)
            sol = i < n / 2  # dalın adı, kolun geldiği yönün tersinde durur
            r = QRectF(yerler[0].x() + 2 if sol else orta + KOL / 2 + 10, yerler[0].y() - 28, yerler[0].width() / 2 - KOL / 2 - 12, 22)
            if r.width() >= 80:  # dar pencerede kolların altında kalır
                _yazi(c, r, ad, 13, tema.YAZI2, True, (Qt.AlignRight if sol else Qt.AlignLeft) | Qt.AlignVCenter)
            for j, (k, r) in enumerate(zip(dal, map(QRectF, yerler))):
                if j:
                    c.fillRect(QRectF(orta - 3, r.y() - SATIR_ARA, 6, SATIR_ARA), son)
                if isinstance(k, int):
                    continue
                c.setBrush(QColor(tema.PANEL))
                c.setPen(QPen(QColor(tema.CIZGI), 1, Qt.DashLine))
                c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
                if not j:
                    c.fillRect(QRectF(orta - KOL / 2, r.y(), KOL, 4), QColor(renk))
                _kart_ici(c, r, self.arti[i], k, "Yakında", 18, tema.YAZI2, tema.YAZI3, False)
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
