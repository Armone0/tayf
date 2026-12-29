# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Halka menü: imlecin çevresinde açılan dilimler. Akana, Mergen ve Tulpar'ın kalem halkası ile masaüstündeki modül halkası bunu kullanır.

Tıklayıp açılır, dilim tıklanınca seçilir. Tuşu bırakmadan bir dilime sürükleyip orada bırakmak da seçer."""
import math
from collections import namedtuple

from PyQt5 import sip
from PyQt5.QtCore import QElapsedTimer, QEvent, QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt5.QtWidgets import QApplication, QWidget

import dil
import gecis
import tema

ACILIS, KAPANIS, GECIKME = 300, 130, 0.45  # ms, ms, açılışın dilimlere yayılan payı
BUYU, KOSE, ARALIK = 7, 4, 2.5  # üstüne gelinen dilimin büyümesi, köşe yarıçapı, dilimlerin arasının yarısı
SURUKLEME = 14  # tuş basılıyken bu kadar oynamadan bırakmak seçmez, halka açık kalır
UZAK = 30  # halkanın bu kadar dışı da en yakın dilim sayılır

# ad, alt: ortada görünen yazılar; islev; simge: tema.YOLLAR adı; etiket: dilimin üstündeki yazı; renk: üstüne gelinince; dolu: renk örneği;
# kalem: çizgi örneğinin kalınlığı; secili; nokta: açık iş var; kal: seçince halka açık kalır
Dilim = namedtuple("Dilim", "ad alt islev simge etiket renk dolu kalem secili nokta kal", defaults=("", "", "", "", 0, False, False, False))
# r0, r1: iç ve dış yarıçap; bas, genis: derece, 0 yukarıda ve saat yönünde
Kusak = namedtuple("Kusak", "r0 r1 bas genis dilimler")


def _firla(u):
    """Hedefini biraz geçip dönen yumuşama."""
    u -= 1
    return 1 + 2.4 * u ** 3 + 1.4 * u ** 2


def dilim_yolu(r0, r1, a0, a1):
    """Halka dilimi; kenarları komşusuna koşut kalsın diye boşluk açıyla değil pikselle bırakılır."""
    p0, p1 = (math.degrees((ARALIK + KOSE) / r) for r in (r0, r1))
    y, dis, ic = QPainterPath(), QRectF(-r1, -r1, 2 * r1, 2 * r1), QRectF(-r0, -r0, 2 * r0, 2 * r0)
    y.arcMoveTo(dis, 90 - a0 - p1)
    y.arcTo(dis, 90 - a0 - p1, a0 - a1 + 2 * p1)
    y.arcTo(ic, 90 - a1 + p0, a1 - a0 - 2 * p0)
    y.closeSubpath()
    return y


def yazi(c, r, metin, boy, renk, kalin=False):
    metin = dil.c(metin)
    f = QFont("Segoe UI")
    f.setPixelSize(boy)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    c.setFont(f)
    c.setPen(QColor(renk))
    c.drawText(r, Qt.AlignCenter, metin)


def renk_dilimleri(renkler, adlar, simdi, yaz, sor):
    """Renkler ve en sonda "Başka renk": elde olan renk listede yoksa onu gösterir. yaz(renk), sor(): renk penceresi."""
    L = [Dilim(ad, "", lambda r=r: yaz(r), dolu=r, secili=r == simdi, kal=True) for r, ad in zip(renkler, adlar)]
    return [*L, Dilim("Başka renk", "", sor, "palet", dolu="" if simdi in renkler else simdi, secili=simdi not in renkler)]


def iz_ciz(c, r, zemin, renk, kalin, opaklik=1.0, ad=""):
    """Halkanın ortasında kalemin izi; zemin rengi tuvalinki."""
    c.setPen(Qt.NoPen)
    c.setBrush(QColor(zemin))
    c.drawEllipse(QPointF(0, 0), r - 2, r - 2)
    yol = QPainterPath(QPointF(-18, 0))
    yol.cubicTo(-8, -22, 6, 14, 18, -8)
    c.setBrush(Qt.NoBrush)
    c.save()
    c.setOpacity(c.opacity() * opaklik)
    c.setPen(QPen(QColor(renk), min(18, kalin), Qt.SolidLine, Qt.RoundCap))
    c.drawPath(yol)
    c.restore()
    if ad:
        yazi(c, QRectF(-r, 10, 2 * r, 14), ad, 10, "#ffffff" if QColor(zemin).lightness() < 128 else "#22252b", True)


class Halka(QWidget):
    """kur(): kuşakları döndürür, her seçimden sonra yeniden çağrılır. orta(): ortadaki düğmenin dilimi ya da None.
    p: içinde açıldığı parça; None ise halka kendi saydam penceresinde açılır, q ekrandaki yerdir ve ekran (QRect) dışına taşmaz.
    orta_ciz(c, r, dilim): ortayı kendi çizen; dilim üstüne gelinen ya da None. basili: halkayı açan tuş hâlâ basılı."""

    def __init__(self, p, q, kur, orta=lambda: None, orta_ciz=None, basili=False, ekran=None):
        super().__init__(p, Qt.Widget if p else Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        for h in p.findChildren(Halka) if p else ():
            if h is not self:
                h.kapat(True)
        self.kur, self.orta, self.orta_ciz, self.kusaklar, self.dugme = kur, orta, orta_ciz, kur(), orta()
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_NoMousePropagation)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.ArrowCursor)
        ekran = p.rect() if p else ekran
        q = QPointF(q) - QPointF(ekran.topLeft())
        self.R = max(k.r1 for k in self.kusaklar)
        pay = self.R + BUYU + 9
        self.olcek = min(1.0, min(ekran.width(), ekran.height()) / (2 * pay))
        pay *= self.olcek
        self.o = QPointF(min(max(q.x(), pay), ekran.width() - pay), min(max(q.y(), pay), ekran.height() - pay))
        self.alan = QRectF(self.o.x() - pay, self.o.y() - pay, 2 * pay, 2 * pay).toAlignedRect()
        if p:
            self.setGeometry(ekran)
        else:
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setGeometry(self.alan.translated(ekran.topLeft()))
            self.o -= self.alan.topLeft()
            self.alan = self.rect()
        self.t, self.uzerinde, self.vurgu, self.kapaniyor, self.secti = 0.0, None, {}, False, False  # uzerinde: (kuşak, dilim), "orta" ya da None
        self.basili, self.ilk = basili, QPointF(q)
        self.odak = QApplication.focusWidget()
        self.saat = QElapsedTimer()
        self.adimla = QTimer(self, interval=15, timeout=self._ilerle)
        self.izlenen = {p, p.window()} if p else set()
        for o in self.izlenen:
            o.installEventFilter(self)
        self.show()
        self.raise_()
        self.setFocus(Qt.PopupFocusReason)
        if basili:
            self.grabMouse()  # basılan parça bırakmayı kendine almasın
        self.saat.start()
        self.adimla.start()
        self._ilerle()

    # --- yer ve seçim ---

    def _dilimler(self):
        """((kuşak, dilim), Dilim, r0, r1, a0, a1)"""
        for i, k in enumerate(self.kusaklar):
            g = k.genis / len(k.dilimler)
            for j, d in enumerate(k.dilimler):
                yield (i, j), d, k.r0, k.r1, k.bas + j * g, k.bas + (j + 1) * g

    def bul(self, q):
        """Noktadaki dilim, ortadaysa "orta"."""
        x, y = (q.x() - self.o.x()) / self.olcek, (q.y() - self.o.y()) / self.olcek
        r, a = math.hypot(x, y), math.degrees(math.atan2(x, -y))
        if r < min(k.r0 for k in self.kusaklar):
            return "orta"
        return next((no for no, _, r0, r1, a0, a1 in self._dilimler() if r0 <= r < r1 + (UZAK if r1 == self.R else 0) and (a - a0) % 360 < a1 - a0), None)

    def yeri(self, no):
        """Dilimin ortası, bu parçanın koordinatında."""
        r0, r1, a0, a1 = next(x[2:] for x in self._dilimler() if x[0] == no)
        a, r = math.radians((a0 + a1) / 2), (r0 + r1) / 2 * self.olcek
        return self.o + QPointF(r * math.sin(a), -r * math.cos(a))

    def dilim(self, no):
        return self.dugme if no == "orta" else no and self.kusaklar[no[0]].dilimler[no[1]]

    def _gel(self, no):
        if no != self.uzerinde:
            self.uzerinde = no
            d = self.dilim(no)
            self.setAccessibleName(f"{d.ad}, {d.alt}" if d and d.alt else d.ad if d else "Halka menü")
            self._baslat()

    def sec(self, no, kal=True):
        d = self.dilim(no)
        if not d:
            self.kapat()
            return
        if d.kal and kal:
            d.islev()
            self.kusaklar, self.dugme, self.secti = self.kur(), self.orta(), True
            self.update(self.alan)
            return
        self.kapat()
        QTimer.singleShot(0, d.islev)

    def kapat(self, hemen=False):
        if self.kapaniyor:
            return
        self.kapaniyor = True
        for o in self.izlenen:
            o.removeEventFilter(self)
        if QWidget.mouseGrabber() is self:
            self.releaseMouse()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        if self.hasFocus() and self.odak and not sip.isdeleted(self.odak) and self.odak.isVisible():
            self.odak.setFocus()
        self.t = min(self.t, 1.0)
        if hemen or not gecis.animasyon_acik():
            self.adimla.stop()
            self.close()
        else:
            self._baslat()

    # --- animasyon ---

    def _baslat(self):
        if not self.adimla.isActive():
            self.saat.restart()
            self.adimla.start()

    def _ilerle(self):
        gecen, acik = self.saat.restart(), gecis.animasyon_acik()
        if self.kapaniyor:
            self.t -= gecen / KAPANIS
            if self.t <= 0:
                self.adimla.stop()
                self.close()
                return
        if not self.kapaniyor:
            self.t = min(1.0, self.t + gecen / ACILIS) if acik else 1.0
        o, surer = 1 - math.exp(-gecen / 45) if acik else 1.0, self.kapaniyor or self.t < 1
        for no in {*self.vurgu, self.uzerinde} - {None}:
            v, hedef = self.vurgu.get(no, 0.0), float(no == self.uzerinde)
            v += (hedef - v) * o
            if abs(v - hedef) < 0.01:
                v = hedef
            else:
                surer = True
            self.vurgu[no] = v
        self.update(self.alan)
        if not surer:
            self.adimla.stop()

    # --- çizme ---

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        t = max(0.0, self.t)
        c.translate(self.o)
        c.scale(self.olcek, self.olcek)
        if self.kapaniyor:
            c.scale(0.85 + 0.15 * t, 0.85 + 0.15 * t)
        g, R = QRadialGradient(QPointF(0, 0), self.R + BUYU + 8), self.R + BUYU + 8
        g.setColorAt(0, QColor(0, 0, 0, int(60 * t)))
        g.setColorAt(0.86, QColor(0, 0, 0, int(50 * t)))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        c.setPen(Qt.NoPen)
        c.setBrush(g)
        c.drawEllipse(QPointF(0, 0), R, R)
        for (no, d, r0, r1, a0, a1) in self._dilimler():
            u = t if self.kapaniyor else min(1.0, max(0.0, (t - GECIKME * ((a0 + a1) / 2 % 360) / 360) / (1 - GECIKME)))  # saat yönünde sırayla açılır
            if u <= 0:
                continue
            f = 1.0 if self.kapaniyor else 0.35 + 0.65 * _firla(u)
            c.save()
            c.setOpacity(min(1.0, u * 1.6))
            c.scale(f, f)
            c.rotate(0 if self.kapaniyor else -30 * (1 - u) ** 2)
            self._dilim_ciz(c, d, self.vurgu.get(no, 0.0), r0, r1, a0, a1)
            c.restore()
        c.setOpacity(min(1.0, t * 2))
        self._orta_ciz(c, min(k.r0 for k in self.kusaklar) - 6)

    def _dilim_ciz(self, c, d, v, r0, r1, a0, a1):
        renk = d.renk or tema.VURGU
        dis = r1 - KOSE + (BUYU * v if r1 == self.R else 0)
        yol = dilim_yolu(r0 + KOSE, dis, a0, a1)
        ic = QColor(d.dolu) if d.dolu else QColor(tema.karis(tema.PANEL, renk, 0.12 * d.secili + 0.22 * v))
        kenar = QColor(tema.YAZI if d.dolu else renk) if d.secili else QColor(tema.karis(tema.KENAR, tema.YAZI if d.dolu else renk, v))
        c.setPen(QPen(kenar, 2 * KOSE + (4 if d.secili else 2), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        c.setBrush(ic)
        c.drawPath(yol)
        if d.dolu and d.secili:  # renk, çerçevesine benzese de seçili olduğu görünsün
            c.setPen(QPen(QColor(tema.PANEL), 2 * KOSE + 1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.drawPath(yol)
        c.setPen(QPen(ic, 2 * KOSE - (2 if d.dolu and d.secili else 0), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        c.drawPath(yol)
        a, r = math.radians((a0 + a1) / 2), (r0 + dis + KOSE) / 2
        x, y = r * math.sin(a), -r * math.cos(a)
        if d.kalem:
            c.setPen(QPen(QColor(tema.YAZI), d.kalem, Qt.SolidLine, Qt.RoundCap))
            c.drawLine(QPointF(x - 9, y + 4), QPointF(x + 9, y - 4))
        if d.simge:
            boy = 26 if d.etiket else 20
            p = tema._ciz(d.simge, QColor(d.renk or (tema.VURGU if d.secili else tema.YAZI)).name(), 3 * boy)
            c.drawPixmap(QRectF(x - boy / 2, y - boy / 2 - (9 if d.etiket else 0), boy, boy), p, QRectF(p.rect()))
        if d.etiket:
            yazi(c, QRectF(x - 45, y + 6, 90, 18), d.etiket, 12, tema.YAZI, True)
        if d.nokta:
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(renk))
            c.drawEllipse(QPointF(x + 19, y - 20), 3.5, 3.5)

    def _orta_ciz(self, c, r):
        d = self.dilim(self.uzerinde)
        v = self.vurgu.get("orta", 0.0) if self.dugme else 0
        c.setPen(QPen(QColor(tema.karis(tema.KENAR, tema.VURGU, v)), 1 + v))
        c.setBrush(QColor(tema.karis(tema.PANEL, tema.VURGU, 0.15 * v)))
        c.drawEllipse(QPointF(0, 0), r, r)
        if self.orta_ciz:
            self.orta_ciz(c, r, d)
            return
        d = d or self.dugme
        if d:
            if d.simge and d is self.dugme:
                p = tema._ciz(d.simge, QColor(tema.YAZI).name(), 60)
                c.drawPixmap(QRectF(-10, -27, 20, 20), p, QRectF(p.rect()))
                yazi(c, QRectF(-r, -6, 2 * r, 18), d.ad, 12, tema.YAZI, True)
                yazi(c, QRectF(-r, 10, 2 * r, 16), d.alt, 11, tema.YAZI2)
            else:
                yazi(c, QRectF(-r, -18, 2 * r, 20), d.ad, 15, tema.YAZI, True)
                yazi(c, QRectF(-r, 3, 2 * r, 16), d.alt, 11, tema.YAZI2)

    # --- olaylar ---

    def event(self, e):
        if e.type() == QEvent.ShortcutOverride:  # Esc, ok tuşları ve harfler modülün kısayoluna gitmesin
            e.accept()
            return True
        return super().event(e)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize and o is self.parent() and not o.isWindow() and o.rect().contains(self.alan):
            self.setGeometry(o.rect())  # seçimle değişen panel tuvali birkaç piksel oynatabilir
        elif e.type() in (QEvent.Resize, QEvent.Hide, QEvent.WindowDeactivate):
            self.kapat(True)
        return False

    def mouseMoveEvent(self, e):
        no = self.bul(e.localPos())
        self._gel(no)
        f = e.localPos() - self.o
        if self.secti and not e.buttons() and math.hypot(f.x(), f.y()) > (self.R + UZAK) * self.olcek:
            self.kapat()  # seçimini yaptı, çizmeye dönüyor

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.sec(self.bul(e.localPos()))
        else:
            self.kapat()

    def mouseReleaseEvent(self, e):
        if not self.basili or e.button() != Qt.RightButton:
            return
        self.basili = False
        self.releaseMouse()
        no, f = self.bul(e.localPos()), e.localPos() - self.ilk
        if math.hypot(f.x(), f.y()) > SURUKLEME and no != "orta":
            self.sec(no, False)

    def contextMenuEvent(self, e):
        e.accept()

    def wheelEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        t, no = e.key(), self.uzerinde
        if t in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr):
            return
        if t in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and no:
            self.sec(no)
        elif t in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            i, j = no if isinstance(no, tuple) else (0, None)
            if j is None:
                j = 0
            elif t in (Qt.Key_Left, Qt.Key_Right):
                j = (j + (1 if t == Qt.Key_Right else -1)) % len(self.kusaklar[i].dilimler)
            else:
                i = (i + 1) % len(self.kusaklar)
                j = min(j, len(self.kusaklar[i].dilimler) - 1)
            self._gel((i, j))
        else:
            self.kapat()
