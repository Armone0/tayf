# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik modülünün çizilen parçaları: kanal rafı, piyano rulosu, şarkı düzeni, mikser, küçük düğme ve eğriler."""
import math

import numpy as np
from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import QInputDialog, QLabel, QMenu, QPushButton, QScrollBar, QSizePolicy, QStyle, QStyleOptionButton, QTabWidget, QToolTip, QWidget

import beste
import besteci
import calgi
import dil
import gecis
import makam
import klip
import tema
from beste import ADIM, OLCU, PPQ, VURUSLAR, nota_al, nota_yaz

NOTA_AD = ("Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si")
GAMLAR = {"Yok": None, "Majör": (0, 2, 4, 5, 7, 9, 11), "Minör": (0, 2, 3, 5, 7, 8, 10), "Armonik minör": (0, 2, 3, 5, 7, 8, 11), "Hicaz": (0, 1, 4, 5, 7, 8, 10),
          "Dor": (0, 2, 3, 5, 7, 9, 10), "Frig": (0, 1, 3, 5, 7, 8, 10), "Miksolidyen": (0, 2, 4, 5, 7, 9, 10), "Pentatonik majör": (0, 2, 4, 7, 9),
          "Pentatonik minör": (0, 3, 5, 7, 10), "Blues": (0, 3, 5, 6, 7, 10)}
SIYAH = (1, 3, 6, 8, 10)


def nota_adi(p):
    return f"{NOTA_AD[p % 12]}{p // 12 - 1}"


def _font(boy, kalin=False):
    f = QFont("Segoe UI")
    f.setPixelSize(boy)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    return f


def virgul(s):
    """Ondalık ayracı: 62.5 -> 62,5"""
    return s.replace(".", ",")


def cizgi():
    """Farklı düğme gruplarının arasındaki ince ayraç."""
    o = QWidget()
    o.setFixedSize(1, 20)
    o.setObjectName("dikayrac")
    return o


def _yaz(c, r, metin, boy=11, renk=None, hiza=Qt.AlignLeft | Qt.AlignVCenter, kalin=False):
    metin = dil.c(metin)
    f = _font(boy, kalin)
    c.setFont(f)
    c.setPen(QColor(renk or tema.YAZI2))
    c.drawText(QRectF(r), int(hiza), QFontMetrics(f).elidedText(metin, Qt.ElideRight, int(r.width())))


class Sekmeler(QTabWidget):
    """Yer daralınca yalnız açık sekmenin adı yazılır, öbürleri simge kalır; adları ipucunda görünür."""
    adlar, tam, dar = (), 0, False

    def adlari_al(self):
        self.adlar = [self.tabText(i) for i in range(self.count())]
        for i, ad in enumerate(self.adlar):
            self.setTabToolTip(i, ad)
            self.tabBar().setAccessibleTabName(i, ad)
        self.currentChanged.connect(lambda _: self.daralt())

    def daralt(self):
        if not self.dar:
            self.tam = self.tabBar().sizeHint().width()
        kose = self.cornerWidget()
        self.dar = self.tam + (kose.sizeHint().width() if kose and not kose.isHidden() else 0) > self.width()
        for i, ad in enumerate(self.adlar):
            ad = "" if self.dar and i != self.currentIndex() else ad
            if self.tabText(i) != ad:
                self.setTabText(i, ad)

    def resizeEvent(self, e):
        self.daralt()
        super().resizeEvent(e)


def _saydam(renk, a):
    r = QColor(renk)
    r.setAlpha(a)
    return r


def dugme_ciz(c, r, oran, renk, orta=False):
    """Döner düğme: oran 0-1; orta: yay ortadan başlar (pan gibi)."""
    c.setRenderHint(QPainter.Antialiasing)
    k = QRectF(r).adjusted(2, 2, -2, -2)
    c.setPen(QPen(QColor(tema.RAY), 2.4, cap=Qt.RoundCap))
    c.drawArc(k, -45 * 16, 270 * 16)
    c.setPen(QPen(QColor(renk), 2.4, cap=Qt.RoundCap))
    bas = 0.5 if orta else 0.0
    if abs(oran - bas) > 0.004:
        c.drawArc(k, int((225 - 270 * bas) * 16), int(-270 * (oran - bas) * 16))
    a = math.radians(225 - 270 * oran)
    m, y = k.center(), k.width() / 2
    c.setPen(QPen(QColor(tema.YAZI), 1.8, cap=Qt.RoundCap))
    c.drawLine(QPointF(m.x() + math.cos(a) * y * 0.25, m.y() - math.sin(a) * y * 0.25), QPointF(m.x() + math.cos(a) * y * 0.68, m.y() - math.sin(a) * y * 0.68))
    c.setRenderHint(QPainter.Antialiasing, False)


def mini_notalar(c, r, notalar, uzun, renk):
    """Küçük alanda notaların özeti."""
    if not notalar or r.width() < 3:
        return
    az, cok = min(n[2] for n in notalar), max(n[2] for n in notalar)
    ara = max(cok - az + 1, 6)
    alt = (az + cok) / 2 - ara / 2
    h = max(1.5, r.height() / ara)
    for b, u, p, *_ in notalar:
        x = r.x() + b / uzun * r.width()
        if x < r.right():
            c.fillRect(QRectF(x, r.bottom() - (p - alt + 0.5) / ara * r.height() - h / 2, max(1.5, min((u or ADIM * 0.7) / uzun * r.width() - 0.5, r.right() - x)), h), QColor(renk))


class Resimli(QWidget):
    """Duran kısmını (ciz) bir kez çizip saklar. Çalarken yalnız üstündeki hareketli kısım (ustu) yenilenir.
    update() her şeyi, kipirda(alan) yalnız hareketli kısmı yeniden çizdirir."""

    def __init__(self):
        super().__init__()
        self.resim = None
        self.setAttribute(Qt.WA_OpaquePaintEvent)

    def update(self, *_):
        self.resim = None
        super().update()

    def kipirda(self, *alan):
        super().update(*alan)

    def paintEvent(self, e):
        o = self.devicePixelRatioF()
        boy = self.size() * o
        renkler = tema.AKTIF, tema.AKTIF_VURGU
        if self.resim is None or self.resim.size() != boy or self.renkler != renkler:
            self.renkler = renkler
            self.resim = QPixmap(boy)
            self.resim.setDevicePixelRatio(o)
            self.resim.fill(QColor(tema.TUVAL))
            c = QPainter(self.resim)
            self.ciz(c)
            c.end()
        c = QPainter(self)
        for r in e.region().rects():
            c.drawPixmap(QRectF(r), self.resim, QRectF(r.x() * o, r.y() * o, r.width() * o, r.height() * o))
        self.ustu(c)


class KanalRafi(Resimli):
    """Kanallar ve adım dizici. Pencere (P) projeyi ve değiştirme işlevlerini verir."""
    SATIR, SOL, UST, ARA = 34, 262, 20, 4  # ARA: vuruşların arasındaki ek boşluk
    DEGER = {"Güç": (3, 1, 127), "Yön": (4, -100, 100), "Perde": (2, 36, 84), "Olasılık": (7, 1, 100)}  # adımda gösterilen: notadaki yeri, en az, en çok

    def __init__(self, P):
        super().__init__()
        self.P, self.is_, self.vuran, self.calinan, self.adim = P, None, {}, None, 13
        self.grup, self.deger = None, "Güç"  # yalnız bu gruptaki kanallar; None: hepsi
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setAccessibleName("Kanallar ve adım dizici")
        self.kay = QScrollBar(Qt.Horizontal, self)
        self.kay.valueChanged.connect(self.update)

    def kanallar(self):
        return [k for k in self.P.v["kanallar"] if self.grup is None or k.get("grup", "") == self.grup]

    def adim_degeri(self, n):
        x = nota_al(n, self.DEGER[self.deger][0])
        return 100 - x if self.deger == "Olasılık" else x

    def adim_yaz(self, n, x):
        yer, az, cok = self.DEGER[self.deger]
        x = max(az, min(cok, x))
        nota_yaz(n, yer, 100 - x if self.deger == "Olasılık" else x)
        return f"{self.deger} " + (nota_adi(x) if yer == 2 else f"%{x}" if yer == 7 else str(x))

    def olc(self):
        self.setMinimumHeight(self.UST + len(self.kanallar()) * self.SATIR + 14)
        n = self.P.desen()["uzun"] // ADIM
        self.vurus = max(1, self.P.olcu(False)[0] // ADIM)
        yer, ara = self.width() - self.SOL - 14, self.ARA / self.vurus  # aranın adıma düşen payı
        self.adim = max(13, min(34, yer / n - ara))
        sig = int(yer / (self.adim + ara))
        self.kay.setRange(0, max(0, n - sig))
        self.kay.setPageStep(sig)
        self.kay.setSingleStep(4)
        self.kay.setVisible(n > sig)
        self.kay.setGeometry(self.SOL, self.UST + len(self.kanallar()) * self.SATIR + 4, self.width() - self.SOL - 14, 6)
        self.update()

    def ax(self, a):
        """a. adımın sol kenarı."""
        bas = self.kay.value()
        return self.SOL + (a - bas) * self.adim + (a // self.vurus - bas // self.vurus) * self.ARA

    def resizeEvent(self, e):
        self.olc()

    def adimli(self, notalar):
        """Notalar adım dizicide gösterilebilir mi: hepsi ızgarada, uzatılmamış, bir adımda en çok bir tane."""
        return all(not n[1] and n[0] % ADIM == 0 for n in notalar) and len({n[0] for n in notalar}) == len(notalar)

    def _yer(self, p):
        """(kanal sırası, bölge, adım)"""
        i = (p.y() - self.UST) // self.SATIR
        if p.y() < self.UST or i >= len(self.kanallar()):
            return None, None, None
        for ad, a, b in (("led", 6, 24), ("pan", 26, 52), ("duzey", 52, 78), ("iz", 80, 106), ("ad", 110, 230), ("piyano", 232, 256)):
            if a <= p.x() < b:
                return i, ad, None
        a = self.kay.value() + int((p.x() - self.SOL) // (self.adim + self.ARA / self.vurus))
        a = next((x for x in range(a + 1, a - 2, -1) if self.ax(x) <= p.x()), a)
        return (i, "adim", a) if p.x() >= self.SOL and 0 <= a < self.P.desen()["uzun"] // ADIM else (i, None, None)

    def yurut(self, vuran, adim):
        """Çalan kanalların ışığı ve çalınan adım değiştiyse o kanalları, o sütunu yeniler."""
        if vuran != self.vuran:
            for i, k in enumerate(self.kanallar()):
                if vuran.get(k["id"]) != self.vuran.get(k["id"]):
                    self.kipirda(QRect(110, self.UST + i * self.SATIR, 122, self.SATIR))
            self.vuran = vuran
        if adim != self.calinan:
            for a in (adim, self.calinan):
                if a is not None:
                    self.kipirda(QRect(int(self.ax(a)) - 1, self.UST, int(self.adim) + 3, self.height()))
            self.calinan = adim

    def _solo(self):
        return any(k["solo"] for k in self.P.v["kanallar"])

    def _adi(self, c, y, k, solo):
        acik = not k["sessiz"] and (not solo or k["solo"])
        _yaz(c, QRectF(122, y + 5, 104, 24), k["ad"], 12, tema.YAZI if acik else tema.KAPALI, kalin=k["id"] == self.P.kanal_no)

    def ustu(self, c):
        d, bas, w, solo = self.P.desen(), self.kay.value(), self.adim, self._solo()
        son = min(d["uzun"] // ADIM, bas + int((self.width() - self.SOL) / w) + 1)
        tik = self.calinan
        c.setPen(Qt.NoPen)
        for i, k in enumerate(self.kanallar()):
            y, v = self.UST + i * self.SATIR, self.vuran.get(k["id"], 0)
            if v > 0.02:
                c.setRenderHint(QPainter.Antialiasing)
                c.setPen(Qt.NoPen)
                c.setBrush(_saydam(k["renk"], int(min(1, v) * 110)))
                c.drawRoundedRect(QRectF(111, y + 5, 118, 24), 4, 4)
                self._adi(c, y, k, solo)
            if tik is not None and bas <= tik < son:
                notalar = d["nota"].get(str(k["id"]), [])
                if self.adimli(notalar):
                    c.setRenderHint(QPainter.Antialiasing)
                    c.setPen(Qt.NoPen)
                    c.setBrush(QColor(255, 255, 255, 70 if any(x[0] // ADIM == tik for x in notalar) else 36))
                    c.drawRoundedRect(QRectF(self.ax(tik) + 1, y + 5, w - 2, self.SATIR - 10), 3, 3)
                else:
                    c.fillRect(QRectF(self.ax(tik), y + 4, w, self.SATIR - 8), tema.isik(26))

    def ciz(self, c):
        c.fillRect(self.rect(), QColor(tema.PANEL))
        d, bas = self.P.desen(), self.kay.value()
        n, w = d["uzun"] // ADIM, self.adim
        son = min(n, bas + int((self.width() - self.SOL) / w) + 1)
        vurus, olcu = (max(1, x // ADIM) for x in self.P.olcu(False))
        for a in range(bas, son):
            if a % olcu % vurus == 0:
                _yaz(c, QRectF(self.ax(a) + 1, 2, w * vurus, 16), f"{a // olcu + 1}" if a % olcu == 0 else f"{a // olcu + 1}.{a % olcu // vurus + 1}", 10, tema.YAZI if a % olcu == 0 else tema.YAZI2)
        solo = self._solo()
        for i, k in enumerate(self.kanallar()):
            y = self.UST + i * self.SATIR
            secili = k["id"] == self.P.kanal_no
            if secili:
                c.fillRect(QRect(0, y, self.width(), self.SATIR), QColor(tema.CUBUK))
            acik = not k["sessiz"] and (not solo or k["solo"])
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(QPen(QColor("#6fcf7f" if acik else tema.SIFIR), 1))
            c.setBrush(QColor("#4fae60" if acik else tema.GIRDI))
            c.drawEllipse(QRectF(10, y + 12, 10, 10))
            dugme_ciz(c, QRectF(28, y + 6, 22, 22), (k["pan"] + 100) / 200, tema.YAZI2, True)
            dugme_ciz(c, QRectF(54, y + 6, 22, 22), k["duzey"] / 125, tema.VURGU)
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(QPen(QColor(tema.KENAR), 1))
            c.setBrush(QColor(tema.GIRDI))
            c.drawRoundedRect(QRectF(81.5, y + 7.5, 23, 19), 3, 3)
            _yaz(c, QRectF(82, y + 7, 23, 20), str(k["iz"]) if k["iz"] else "A", 11, tema.YAZI2, Qt.AlignCenter)
            c.setPen(QPen(QColor(tema.VURGU if secili else tema.KENAR), 1))
            c.setBrush(QColor(tema.gri("#353535")))
            c.drawRoundedRect(QRectF(110.5, y + 4.5, 119, 25), 4, 4)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(k["renk"]))
            c.drawRoundedRect(QRectF(111, y + 5, 5, 24), 2, 2)
            self._adi(c, y, k, solo)
            c.setRenderHint(QPainter.Antialiasing, False)
            c.drawPixmap(QRect(236, y + 9, 16, 16), tema._ciz("piyano", tema.YAZI3, 32))
            notalar = d["nota"].get(str(k["id"]), [])
            if not self.adimli(notalar):
                r = QRectF(self.SOL, y + 4, self.ax(son) - self.SOL - 2, self.SATIR - 8)
                c.fillRect(r, QColor(tema.GIRDI))
                c.save()
                c.setClipRect(r)
                mini_notalar(c, QRectF(self.ax(0), y + 6, self.ax(n) - self.ax(0), self.SATIR - 12), [x for x in notalar if x[0] < d["uzun"]], d["uzun"], k["renk"] if acik else tema.SIFIR)
                c.restore()
                continue
            dolu = {x[0] // ADIM: x for x in notalar}
            c.setRenderHint(QPainter.Antialiasing)
            for a in range(bas, son):
                r = QRectF(self.ax(a) + 1, y + 5, w - 2, self.SATIR - 10)
                x = dolu.get(a)
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(tema.gri("#3a3a3a") if a % olcu // vurus % 2 == 0 else tema.gri("#2f2f2f")))
                c.drawRoundedRect(r, 3, 3)
                if x:
                    _, az, cok = self.DEGER[self.deger]
                    g = 0.25 + 0.75 * (self.adim_degeri(x) - az) / (cok - az)
                    c.setBrush(QColor(k["renk"] if acik and not nota_al(x, 6) else tema.SIFIR))
                    c.setOpacity(1 - nota_al(x, 7) / 160)  # az çalan adım soluk
                    ust = r.bottom() - r.height() * g
                    c.drawRoundedRect(QRectF(r.x(), ust, r.width(), r.height() * g), 3, 3)
                    c.fillRect(QRectF(r.x() + 2, ust, r.width() - 4, 1), QColor(255, 255, 255, 120))  # pedin ışık alan üst kenarı
                    c.fillRect(QRectF(r.x() + 2, r.bottom() - 1, r.width() - 4, 1), QColor(0, 0, 0, 60))
                    c.setOpacity(1)
            c.setRenderHint(QPainter.Antialiasing, False)

    def mousePressEvent(self, e):
        i, ad, a = self._yer(e.pos())
        if i is None:
            return
        P, k = self.P, self.kanallar()[i]
        if e.button() == Qt.RightButton and ad != "adim":
            if ad == "led":
                P.kanal_solo(k)
            else:
                P.kanal_sec(k["id"])
                P.kanal_menusu(k, e.globalPos())
        elif ad == "adim":
            notalar = P.desen()["nota"].get(str(k["id"]), [])
            if not self.adimli(notalar):
                P.kanal_sec(k["id"])
                P.piyano_ac(k["id"], a * ADIM)
                return
            if e.modifiers() & Qt.AltModifier and e.button() == Qt.LeftButton:
                x = next((x for x in notalar if x[0] == a * ADIM), None)
                if x:
                    self.is_ = "guc", k, e.y(), self.adim_degeri(x), x
                return
            self.is_ = "ciz", k, e.button() == Qt.LeftButton and not any(x[0] == a * ADIM for x in notalar)
            self._adim(k, a, self.is_[2])
        elif ad == "led":
            k["sessiz"] = not k["sessiz"]
            P.degisti(notalar=False)
        elif ad in ("pan", "duzey"):
            self.is_ = ad, k, e.y(), k[ad]
        elif ad == "iz":
            P.kanal_iz_sor(k, e.globalPos())
        elif ad == "ad":
            P.kanal_sec(k["id"])
            P.motor.bas(k["id"], 60, 100, 11025)
            self.is_ = "tasi", k, e.y(), i
        elif ad == "piyano":
            P.kanal_sec(k["id"])
            P.piyano_ac(k["id"])

    def _adim(self, k, a, koy):
        l = self.P.desen()["nota"].setdefault(str(k["id"]), [])
        var = next((x for x in l if x[0] == a * ADIM), None)
        if koy and not var:
            l.append([a * ADIM, 0, 60, 100, 0])
            if not self.P.caliyor:
                self.P.motor.bas(k["id"], 60, 100, 5000)
        elif not koy and var:
            l.remove(var)
        else:
            return
        self.P.degisti(sonra=True)

    def mouseMoveEvent(self, e):
        i, ad, a = self._yer(e.pos())
        if not self.is_:
            self.setCursor(Qt.PointingHandCursor if ad in ("led", "ad", "piyano", "iz", "adim") else Qt.SizeVerCursor if ad else Qt.ArrowCursor)
            return
        tur, k, *g = self.is_
        if tur == "ciz":
            if ad == "adim" and self.kanallar()[i] is k:
                self._adim(k, a, g[0])
        elif tur == "guc":
            QToolTip.showText(e.globalPos(), self.adim_yaz(g[2], g[1] + (g[0] - e.y()) // (4 if self.deger == "Perde" else 1)))
            self.P.degisti(sonra=True)
        elif tur == "tasi":
            yeni = max(0, min(len(self.kanallar()) - 1, (e.y() - self.UST) // self.SATIR))
            l, hedef = self.P.v["kanallar"], self.kanallar()[yeni]
            if abs(e.y() - g[0]) > 12 and hedef is not k:
                yer = l.index(hedef)
                l.remove(k)
                l.insert(yer, k)
                self.P.degisti(sonra=True)
        else:
            az, cok = (-100, 100) if tur == "pan" else (0, 125)
            v = g[1] + (g[0] - e.y()) * (1.5 if tur == "pan" else 1)
            k[tur] = round(max(az, min(cok, 0 if tur == "pan" and abs(v) < 5 else v)))
            QToolTip.showText(e.globalPos(), f"{'Yön' if tur == 'pan' else 'Düzey'} {k[tur]}")
            self.P.oynandi(["kanal", k["id"], tur])
            self.P.degisti(notalar=False, sonra=True)
            self.P.kanal_goster()

    def mouseReleaseEvent(self, _):
        if self.is_:
            self.is_ = None
            self.P.adim()

    def mouseDoubleClickEvent(self, e):
        i, ad, _ = self._yer(e.pos())
        if ad in ("pan", "duzey"):
            self.kanallar()[i][ad] = {"pan": 0, "duzey": 78}[ad]
            self.P.oynandi(["kanal", self.kanallar()[i]["id"], ad])
            self.P.degisti(notalar=False)
        else:
            self.mousePressEvent(e)

    def wheelEvent(self, e):
        i, ad, a = self._yer(e.pos())
        yon = 1 if e.angleDelta().y() > 0 else -1
        if ad == "adim" and e.modifiers() & Qt.AltModifier or ad in ("pan", "duzey"):
            k = self.kanallar()[i]
            if ad == "adim":
                yon = 1 if e.angleDelta().x() + e.angleDelta().y() > 0 else -1  # Alt basılıyken Windows tekerleği yatay bildirir
                x = next((x for x in self.P.desen()["nota"].get(str(k["id"]), []) if x[0] == a * ADIM), None)
                if x:
                    self.adim_yaz(x, self.adim_degeri(x) + (1 if self.deger == "Perde" else 5) * yon)
            else:
                k[ad] = max(-100 if ad == "pan" else 0, min(100 if ad == "pan" else 125, k[ad] + 3 * yon))
                self.P.oynandi(["kanal", k["id"], ad])
            self.P.degisti(notalar=ad == "adim", bekle=True)
            e.accept()
        elif e.modifiers() & Qt.ShiftModifier:
            self.kay.setValue(self.kay.value() - 4 * yon)
        else:
            e.ignore()


KLIP_RENGI = "#3a9fa8"  # ses klipleri desenlerin renklerinden ayrılsın


class Sor(QInputDialog):
    """Tek değer soran pencere: düğmeleri Türkçe, başlığı sığacak genişlikte. Hepsi (değer, tamam mı) döndürür."""

    def __init__(self, ebeveyn, baslik, etiket):
        super().__init__(ebeveyn)
        self.setWindowTitle(baslik)
        self.setLabelText(etiket)

    def sor(self):
        # Düğme ve yazı pencereyi kurar; değer ve sınırdan sonra gelmezse sayı sorarken Tamam kapalı kalıyor
        self.setOkButtonText("Tamam")
        self.setCancelButtonText("Vazgeç")
        self.findChild(QLabel).setMinimumWidth(320)  # pencerenin eni içeriğine kilitli; başlığı yazı taşır
        return self.exec_() == self.Accepted

    @classmethod
    def metin(cls, ebeveyn, baslik, etiket, ilk=""):
        p = cls(ebeveyn, baslik, etiket)
        p.setTextValue(ilk)
        tamam = p.sor()
        return p.textValue() if tamam else "", tamam

    @classmethod
    def tam(cls, ebeveyn, baslik, etiket, ilk, az, cok):
        p = cls(ebeveyn, baslik, etiket)
        p.setInputMode(cls.IntInput)
        p.setIntRange(az, cok)
        p.setIntValue(ilk)
        return (p.intValue(), True) if p.sor() else (ilk, False)

    @classmethod
    def ondalik(cls, ebeveyn, baslik, etiket, ilk, az, cok, hane):
        p = cls(ebeveyn, baslik, etiket)
        p.setInputMode(cls.DoubleInput)
        p.setDoubleDecimals(hane)
        p.setDoubleRange(az, cok)
        p.setDoubleValue(ilk)
        return (p.doubleValue(), True) if p.sor() else (ilk, False)


class MenuDugmesi(QPushButton):
    """Menü açan düğme: simge ve yazı solda, ok sağda. Kendisi çizer; stil sayfasındaki ok, yazının yerini daraltıp son harfi kesiyordu."""

    def sizeHint(self):
        b = super().sizeHint()
        b.setWidth(10 + (self.iconSize().width() + 6) * (not self.icon().isNull()) + self.fontMetrics().horizontalAdvance(dil.c(self.text().strip())) + 34)
        return b

    def minimumSizeHint(self):
        return self.sizeHint() if self.sizePolicy().horizontalPolicy() != QSizePolicy.Ignored else super().minimumSizeHint()

    def paintEvent(self, _):
        o = QStyleOptionButton()
        self.initStyleOption(o)
        o.text, o.icon, o.features = "", QIcon(), o.features & ~QStyleOptionButton.HasMenu
        c, x, h = QPainter(self), 10, self.height()
        self.style().drawControl(QStyle.CE_PushButton, o, c, self)
        if not self.icon().isNull():
            b = self.iconSize()
            self.icon().paint(c, x, (h - b.height()) // 2, b.width(), b.height(), Qt.AlignCenter, QIcon.Normal if self.isEnabled() else QIcon.Disabled)
            x += b.width() + 6
        c.setPen(QColor(tema.YAZI if self.isEnabled() else tema.KAPALI))
        en = self.width() - x - 26
        c.drawText(QRect(x, 0, en + 4, h), Qt.AlignVCenter | Qt.AlignLeft, self.fontMetrics().elidedText(dil.c(self.text().strip()), Qt.ElideRight, en + 4))
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QPen(QColor(tema.YAZI2 if self.isEnabled() else tema.KAPALI), 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x, y = self.width() - 15, h / 2 + 0.5
        c.drawPolyline(QPolygonF([QPointF(x - 3.5, y - 1.8), QPointF(x, y + 1.8), QPointF(x + 3.5, y - 1.8)]))


class ZamanIzgarasi(Resimli):
    """Yatayda zaman, dikeyde satır olan düzenleyicilerin ortağı: yakınlık, kaydırma, seçme, taşıma, boyutlandırma, silme.
    Alt sınıf öğelerini ogeler() ile verir; öğe al() ile okunur, koy() ile yazılır."""
    SOL, UST, ALT, SATIRLAR, SARKI = 60, 22, 0, 10, False
    konum = pyqtSignal(float)

    def __init__(self, P):
        super().__init__()
        self.P = P
        self.px, self.satir = 0.5, 18  # vuruş başına piksel, satır yüksekliği
        self.secim, self.is_, self.cerceve, self.uzeri, self.cizgi = [], None, None, None, None
        self.son_uzun = ADIM
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.tekerlek = gecis.Akici(self, self._yakinlas)
        self.yatay, self.dikey = QScrollBar(Qt.Horizontal, self), QScrollBar(Qt.Vertical, self)
        for k in (self.yatay, self.dikey):
            k.valueChanged.connect(self.update)

    # alt sınıfın işi: ogeler, al(o) -> (bas, uzun, satır), koy(o, bas, uzun, satır), yeni(t, satır), kopya(o), ekle(o), sil(l), son()

    def olc(self):
        w, h = self.width() - self.SOL - 8, self.height() - self.UST - self.ALT - 8
        self.yatay.setGeometry(self.SOL, self.height() - 7, w, 6)
        self.dikey.setGeometry(self.width() - 7, self.UST, 6, h)
        self.yatay.setRange(0, max(0, int(self.son() * self.px) - w + 200))
        self.yatay.setPageStep(max(1, w))
        self.yatay.setSingleStep(40)
        self.dikey.setRange(0, max(0, self.SATIRLAR * self.satir - h))
        self.dikey.setPageStep(max(1, h))
        self.dikey.setSingleStep(self.satir)

    def resizeEvent(self, e):
        self.olc()

    def x(self, t):
        return self.SOL + t * self.px - self.yatay.value()

    def y(self, satir):
        return self.UST + satir * self.satir - self.dikey.value()

    def t(self, x):
        return (x - self.SOL + self.yatay.value()) / self.px

    def satiri(self, y):
        return max(0, min(self.SATIRLAR - 1, int((y - self.UST + self.dikey.value()) // self.satir)))

    def izgara(self):
        """Yapışma aralığı, vuruş."""
        return self.P.izgara(self)

    def yapis(self, t, e=None, asagi=False):
        g = 1 if e is not None and e.modifiers() & Qt.AltModifier else self.izgara()
        return max(0, int((math.floor if asagi else round)(t / g) * g))

    def alan(self):
        return QRect(self.SOL, self.UST, self.width() - self.SOL, self.height() - self.UST - self.ALT)

    def kutu(self, o):
        b, u, s = self.al(o)
        return QRectF(self.x(b), self.y(s) + 1, max(3, u * self.px - 1), self.satir - 2)

    def bul(self, p):
        """(öğe, sağ kenarında mı)"""
        for o in reversed(self.ogeler()):
            r = self.kutu(o)
            if r.adjusted(0, -1, 1, 1).contains(QPointF(p)):
                return o, p.x() > r.right() - min(8, r.width() * 0.35)
        return None, False

    def secili(self, o):
        return any(x is o for x in self.secim)

    def zemin(self, c, uzun):
        """Dikey zaman çizgileri, cetvel ve döngü bölgesi."""
        a = self.alan()
        t0, t1 = max(0, self.t(self.SOL)), self.t(self.width())
        vurus, olcu = self.P.olcu(self.SARKI)
        adim = next((g for g in (self.izgara(), ADIM, vurus, olcu, olcu * 4, olcu * 16) if g * self.px >= 7 and (olcu % g == 0 or g % olcu == 0)), olcu * 64)
        i = int(t0 // adim)
        while i * adim <= t1:
            t = i * adim
            renk = tema.gri("#4b4b4b") if t % olcu == 0 else tema.gri("#3a3a3a") if t % olcu % vurus == 0 else tema.gri("#2e2e2e")
            c.fillRect(QRectF(int(self.x(t)), a.top(), 1, a.height()), QColor(renk))
            i += 1
        if uzun is not None and self.x(uzun) < self.width():
            c.fillRect(QRectF(max(self.x(uzun), self.SOL), a.top(), self.width(), a.height()), QColor(0, 0, 0, 90))

    def cetvel(self, c, dongu=None):
        c.fillRect(QRect(0, 0, self.width(), self.UST), QColor(tema.CUBUK))
        c.save()
        c.setClipRect(QRect(self.SOL, 0, self.width(), self.UST))
        if dongu:
            c.fillRect(QRectF(self.x(dongu[0]), 0, (dongu[1] - dongu[0]) * self.px, self.UST), _saydam(tema.VURGU, 70))
        kat, olcu = 1, self.P.olcu(self.SARKI)[1]
        while olcu * kat * self.px < 34:
            kat *= 2
        i = int(max(0, self.t(self.SOL)) // (olcu * kat))
        while self.x(i * olcu * kat) < self.width():
            x = self.x(i * olcu * kat)
            c.fillRect(QRectF(int(x), 6, 1, self.UST), QColor(tema.KENAR))
            _yaz(c, QRectF(x + 4, 0, 60, self.UST), str(i * kat + 1), 11, tema.YAZI2)
            i += 1
        c.restore()

    def yurut(self):
        """Çalma çizgisi yer değiştirdiyse eski ve yeni yerini yeniler."""
        t = self.P.calan_tik(self.SARKI)
        x = None if t is None else int(self.x(t))
        if x != self.cizgi:
            for i in (x, self.cizgi):
                if i is not None:
                    self.kipirda(QRect(i - 7, 0, 16, self.height()))
            self.cizgi = x

    def ustu(self, c):
        """Çalma çizgisi."""
        t = self.P.calan_tik(self.SARKI)
        self.cizgi = None if t is None else int(self.x(t))
        if t is not None and self.x(t) >= self.SOL:
            x = self.x(t)
            c.fillRect(QRectF(x, 0, 1.6, self.height() - self.ALT), QColor(tema.VURGU))
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.VURGU))
            c.drawPolygon(QPolygonF([QPointF(x - 5, 8), QPointF(x + 6.5, 8), QPointF(x + 0.8, self.UST - 3)]))
            c.setRenderHint(QPainter.Antialiasing, False)

    def cerceve_ciz(self, c):
        if self.cerceve:
            c.setPen(QPen(QColor(tema.VURGU), 1, Qt.DashLine))
            c.setBrush(_saydam(tema.VURGU, 24))
            c.drawRect(self.cerceve)

    # --- fare ---

    def mousePressEvent(self, e):
        p = e.pos()
        if e.button() == Qt.MiddleButton:
            self.is_ = "el", p, self.yatay.value(), self.dikey.value()
            self.setCursor(Qt.ClosedHandCursor)
        elif p.y() < self.UST and p.x() >= self.SOL:
            t = self.yapis(self.t(p.x()), e)
            if e.button() == Qt.LeftButton and e.modifiers() & Qt.ControlModifier or e.button() == Qt.RightButton:
                self.is_ = "dongu", t
                self.dongu_yaz(None)
            else:
                self.is_ = "git",
                self.konum.emit(float(t))
        elif not self.alan().contains(p):
            self.kenar_bas(e)
        elif e.button() == Qt.RightButton:
            self.is_ = "sil",
            self._sil(p)
        elif e.modifiers() & Qt.ControlModifier:
            o, _ = self.bul(p)
            if o is not None:
                self.secim = [x for x in self.secim if x is not o] if self.secili(o) else [*self.secim, o]
                self.update()
            else:
                self.is_ = "sec", p
                self.secim = []
        else:
            o, kenar = self.bul(p)
            yeni = o is None
            if yeni:
                self.secim = []
                o = self.yeni(self.yapis(self.t(p.x()), e, True), self.satiri(p.y()))
                if o is None:
                    self.update()
                    return
                kenar = False
            elif not self.secili(o):
                self.secim = []
            grup = self.secim if self.secili(o) else [o]
            if e.modifiers() & Qt.ShiftModifier and not yeni:
                kop = [self.kopya(x) for x in grup]
                yer = next(i for i, x in enumerate(grup) if x is o)
                for x in kop:
                    self.ekle(x)
                self.secim = kop if self.secim else []
                grup, o = kop, kop[yer]
            self.is_ = "boy" if kenar else "tasi", p, o, [(x, *self.al(x)) for x in grup], self.t(p.x())
            self.dokunuldu(o, True)
            self.update()

    def mouseMoveEvent(self, e):
        p = e.pos()
        if not self.is_:
            o, kenar = self.bul(p) if self.alan().contains(p) else (None, False)
            self.setCursor(Qt.SizeHorCursor if kenar else Qt.OpenHandCursor if o is not None else Qt.CrossCursor if self.alan().contains(p) else Qt.ArrowCursor)
            self.uzerinde(p)
            return
        tur, *g = self.is_
        if tur == "el":
            self.yatay.setValue(g[1] + g[0].x() - p.x())
            self.dikey.setValue(g[2] + g[0].y() - p.y())
        elif tur == "git":
            self.konum.emit(float(self.yapis(self.t(p.x()), e)))
        elif tur == "dongu":
            t = self.yapis(self.t(p.x()), e)
            self.dongu_yaz(None if t == g[0] else [min(t, g[0]), max(t, g[0])])
        elif tur == "sil":
            self._sil(p)
        elif tur == "sec":
            self.cerceve = QRect(g[0], p).normalized()
            self.secim = [o for o in self.ogeler() if self.kutu(o).intersects(QRectF(self.cerceve))]
            self.update()
        elif tur == "tasi":
            _, o, ilk, t0 = g
            b0 = next(b for x, b, _, _ in ilk if x is o)
            fark = self.yapis(b0 + self.t(p.x()) - t0, e) - b0
            fark = max(fark, -min(b for _, b, _, _ in ilk))
            s0 = next(s for x, _, _, s in ilk if x is o)
            ds = self.satiri(p.y()) - s0
            ds = max(-min(s for *_, s in ilk), min(self.SATIRLAR - 1 - max(s for *_, s in ilk), ds))
            eski = self.al(o)
            for x, b, u, s in ilk:
                self.koy(x, b + fark, u, s + ds)
            if self.al(o) != eski:
                self.dokunuldu(o, self.al(o)[2] != eski[2])
                self.P.degisti(sonra=True)
        elif tur == "boy":
            _, o, ilk, _ = g
            b0, u0 = next((b, u) for x, b, u, _ in ilk if x is o)
            en_az = 1 if e.modifiers() & Qt.AltModifier else self.izgara()
            fark = max(self.yapis(self.t(p.x()), e), b0 + en_az) - b0 - u0
            for x, b, u, s in ilk:
                self.koy(x, b, max(en_az, u + fark), s)
            self.son_uzun = self.al(o)[1]
            self.P.degisti(sonra=True)
        else:
            self.kenar_suruk(e)

    def mouseReleaseEvent(self, e):
        is_, self.is_, self.cerceve = self.is_, None, None
        self.birakildi()
        self.setCursor(Qt.ArrowCursor)
        if is_ and is_[0] not in ("el", "git", "sec"):
            self.P.adim()
        self.olc()
        self.update()

    def _sil(self, p):
        o, _ = self.bul(p)
        if o is not None:
            self.sil(self.secim if self.secili(o) else [o])
            self.secim = []
            self.P.degisti(sonra=True)

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ControlModifier:
            self.tekerlek.ekle(1 if d > 0 else -1, e.pos().x())
        elif e.modifiers() & Qt.ShiftModifier or e.angleDelta().x():
            gecis.kaydir(self.yatay, -d, abs(d) < 60)
        else:
            gecis.kaydir(self.dikey, -d / 2, abs(d) < 60)

    def _yakinlas(self, adim, x):
        t = self.t(x)
        self.px = max(0.02, min(6, self.px * 1.2 ** adim))
        self.olc()
        self.yatay.setValue(round(t * self.px - x + self.SOL))
        self.update()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key_Delete, Qt.Key_Backspace) and self.secim:
            self.sil(self.secim)
            self.secim = []
            self.P.degisti()
        elif k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and self.secim:
            ilk = [(o, *self.al(o)) for o in self.secim]
            dt = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(k, 0) * self.izgara()
            ds = {Qt.Key_Up: -1, Qt.Key_Down: 1}.get(k, 0) * (12 if e.modifiers() & Qt.ControlModifier else 1)
            if min(b for _, b, _, _ in ilk) + dt >= 0 and 0 <= min(s for *_, s in ilk) + ds and max(s for *_, s in ilk) + ds < self.SATIRLAR:
                for o, b, u, s in ilk:
                    self.koy(o, b + dt, u, s + ds)
                self.P.degisti()
        elif k == Qt.Key_Escape and self.secim:
            self.secim = []
            self.update()
        else:
            e.ignore()

    def hepsini_sec(self):
        self.secim = list(self.ogeler())
        self.update()

    def pano_al(self):
        """Seçilenler, ilkinin başından ölçülerek."""
        bas = min((self.al(o)[0] for o in self.secim), default=0) // self.izgara() * self.izgara()
        c = []
        for o in self.secim:
            x = self.kopya(o)
            b, u, s = self.al(x)
            self.koy(x, b - bas, u, s)
            c.append(x)
        return c

    def pano_koy(self, l, t):
        self.secim = []
        for o in l:
            x = self.kopya(o)
            b, u, s = self.al(x)
            self.koy(x, b + t, u, s)
            self.ekle(x)
            self.secim.append(x)
        self.P.degisti()

    def cogalt(self):
        """Seçimin (seçim yoksa hepsinin) kopyasını hemen sağına koyar."""
        if not self.secim:
            self.hepsini_sec()
        if self.secim:
            bas = min(self.al(o)[0] for o in self.secim)
            uz = max(self.al(o)[0] + self.al(o)[1] for o in self.secim) - bas
            olcu = self.P.olcu(self.SARKI)[1]
            g = next(g for g in (ADIM, PPQ, olcu) if uz <= g * 4 or g == olcu)
            self.pano_koy(self.pano_al(), bas // self.izgara() * self.izgara() + -(-uz // g) * g)

    def kenar_bas(self, e): pass  # noqa: E704
    def kenar_suruk(self, e): pass  # noqa: E704
    def uzerinde(self, p): pass  # noqa: E704
    def birakildi(self): pass  # noqa: E704
    def dokunuldu(self, o, ses): pass  # noqa: E704
    def dongu_yaz(self, d): pass  # noqa: E704


class PiyanoRulosu(ZamanIzgarasi):
    SOL, ALT, SATIRLAR = 62, 78, 128
    SERIT_AD = {"İnce": "İnce akort"}  # ekrandaki adı; kayıtta ve kodda kısası durur
    SERIT = {"Güç": (3, 1, 127, 100), "Yön": (4, -100, 100, 0), "İnce": (5, -100, 100, 0), "Kayma": (8, 0, 96, 0), "Vuruş": (9, 0, 5, 0)}  # alttaki şerit: notadaki yeri, en az, en çok, ilk değer

    def __init__(self, P):
        super().__init__(P)
        self.px, self.satir, self.basili = 1.1, 15, None
        self.arac, self.gama_yapis, self.serit = "ciz", False, "Güç"  # araç: ciz, firca, bicak, sustur
        self.setAccessibleName("Piyano rulosu")

    def notalar(self):
        return self.P.desen()["nota"].get(str(self.P.kanal_no), [])

    ogeler = notalar

    def al(self, o):
        return o[0], o[1] or ADIM, 127 - o[2]

    def koy(self, o, b, u, s):
        if u != (o[1] or ADIM) or o[1]:
            o[1] = int(u)
        if s != 127 - o[2]:
            o[2] = self.gamda(127 - s)
            if self.P.makam():
                nota_yaz(o, 5, self.P.ince(o[2]))
        o[0] = int(b)

    def gamda(self, p):
        """Gama yapışma açıksa en yakın gam sesi."""
        return besteci.gama_oturt(p, self.P.gam_ortami()) if self.gama_yapis else p

    def kopya(self, o):
        return list(o)

    def ekle(self, o):
        self.P.desen()["nota"].setdefault(str(self.P.kanal_no), []).append(o)

    def sil(self, l):
        self.notalar()[:] = [x for x in self.notalar() if not any(x is y for y in l)]

    def yeni(self, t, s):
        o = self.P.nota(t, self.son_uzun, self.gamda(127 - s))
        self.ekle(o)
        self.P.degisti(sonra=True)
        return o

    def son(self):
        return max(self.P.desen()["uzun"], max((n[0] + n[1] for n in self.notalar()), default=0))

    def ortala(self):
        """Notaların bulunduğu yeri görünür yapar."""
        p = [n[2] for n in self.notalar()] or [66]
        self.olc()
        self.dikey.setValue(int((127 - (min(p) + max(p)) / 2) * self.satir - (self.height() - self.UST - self.ALT) / 2))

    def dokunuldu(self, o, cal):
        if o[1]:
            self.son_uzun = o[1]
        if cal and not self.P.caliyor:
            self._cal(o[2], o[3], nota_al(o, 5))

    def _cal(self, p, guc=100, ince=None):
        if self.basili != p:
            self.birakildi()
            ince = self.P.ince(p) if ince is None else ince
            self.basili, self.calinan = p, p + ince / 100 if ince else p
            self.P.motor.bas(self.P.kanal_no, self.calinan, guc)
            self.update()

    def birakildi(self):
        if self.basili is not None:
            self.P.motor.birak(self.P.kanal_no, self.calinan)
            self.basili = None
            self.update()

    # --- araçlar ---

    def mousePressEvent(self, e):
        if self.arac == "ciz" or e.button() != Qt.LeftButton or e.modifiers() & Qt.ControlModifier or not self.alan().contains(e.pos()):
            super().mousePressEvent(e)
            return
        o, _ = self.bul(e.pos())
        # bıçak hep basılan yerden keser; susturma ilk notada ne yaptıysa öbürlerinde de onu yapar
        self.is_ = "arac", self.yapis(self.t(e.pos().x()), e) if self.arac == "bicak" else 0 if o is not None and nota_al(o, 6) else 1
        self.secim = []
        self._arac(e)

    def _arac(self, e):
        p, deger = e.pos(), self.is_[1]
        if not self.alan().contains(p):
            return
        if self.arac == "firca":
            g = max(self.izgara(), 6)
            t, perde = int(self.t(p.x()) // g * g), self.gamda(127 - self.satiri(p.y()))
            if t >= 0 and not any(n[2] == perde and n[0] < t + g and t < n[0] + (n[1] or ADIM) for n in self.notalar()):
                self.ekle(self.P.nota(t, g, perde))
                self.dokunuldu(self.notalar()[-1], True)
                self.P.degisti(sonra=True)
            return
        o, _ = self.bul(QPoint(int(self.x(deger)) if self.arac == "bicak" else p.x(), p.y()))
        if o is None:
            return
        if self.arac == "bicak":
            uz = o[1] or ADIM
            if o[0] < deger < o[0] + uz:
                o[1] = deger - o[0]
                self.ekle([deger, uz - o[1], *o[2:]])
                self.P.degisti(sonra=True)
        elif nota_al(o, 6) != deger:
            nota_yaz(o, 6, deger)
            self.P.degisti(sonra=True)

    def kenar_bas(self, e):
        if e.y() >= self.height() - self.ALT and e.x() >= self.SOL:
            self.is_ = "guc", e.button() == Qt.RightButton
            self.kenar_suruk(e)
        elif e.y() >= self.height() - self.ALT:
            self.serit_menusu(e.globalPos())
        elif self.UST <= e.y() < self.height() - self.ALT:
            self.is_ = "tus",
            self._cal(127 - self.satiri(e.y()), min(127, 50 + e.x() * 80 // self.SOL))

    def kenar_suruk(self, e):
        if self.is_[0] == "tus":
            self._cal(127 - self.satiri(e.y()))
            return
        if self.is_[0] == "arac":
            self._arac(e)
            return
        yer, az, cok, ilk = self.SERIT[self.serit]
        ust, alt = self.height() - self.ALT + 6, self.height() - 10
        en_az = min(az, 0)
        g = ilk if self.is_[1] else max(az, min(cok, round(en_az + (alt - e.y()) / (alt - ust) * (cok - en_az))))
        g = 0 if en_az and abs(g) < 6 else g  # ortayı bulmak kolay olsun
        t, l = self.t(e.x()), self.secim or self.notalar()
        yakin = [n for n in l if abs(self.x(n[0]) + 3 - e.x()) < 7] or [n for n in l if n[0] <= t < n[0] + max(self.izgara() / 2, 1)]
        for n in yakin:
            nota_yaz(n, yer, g)
        if yakin:
            QToolTip.showText(e.globalPos(), f"{self.serit}: {VURUSLAR[g]}" if yer == 9 else f"{self.SERIT_AD.get(self.serit, self.serit)} {g}" + (" sent" if yer == 5 else ""))
            self.P.degisti(sonra=True)

    def serit_menusu(self, yer):
        m = QMenu(self)
        for ad in self.SERIT:
            a = m.addAction(self.SERIT_AD.get(ad, ad), lambda ad=ad: self.serit_sec(ad))
            a.setCheckable(True)
            a.setChecked(ad == self.serit)
        m.popup(yer)

    def serit_sec(self, ad):
        self.serit = ad
        self.update()

    def uzerinde(self, p):
        s = self.satiri(p.y()) if self.UST <= p.y() < self.height() - self.ALT else None
        if s != self.uzeri:
            self.uzeri = s
            self.update()

    def leaveEvent(self, _):
        self.uzerinde(QPoint(0, 0))

    def ciz(self, c):
        a, P, d = self.alan(), self.P, self.P.desen()
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        o = P.gam_ortami()
        kok, gam, mkm = o["kok"], o["gam"], o["makam"]
        c.setClipRect(a)
        s0, s1 = self.satiri(self.UST), self.satiri(self.height() - self.ALT)
        for s in range(s0, s1 + 1):
            p = 127 - s
            icinde = (p - kok) % 12 in gam if gam else p % 12 not in SIYAH
            r = QRectF(self.SOL, self.y(s), self.width(), self.satir)
            c.fillRect(r, QColor(tema.gri("#262626") if icinde else tema.gri("#1d1d1d")))
            if gam and (p - kok) % 12 == 0:
                c.fillRect(r, _saydam(tema.VURGU, 26))
            elif mkm and makam.gorev(mkm, kok, p) == "Güçlü":
                c.fillRect(r, _saydam("#35a66f", 34))
            if s == self.uzeri:
                c.fillRect(r, tema.isik(12))
            if p % 12 in (0, 5):
                c.fillRect(QRectF(self.SOL, self.y(s + 1) - 1, self.width(), 1), QColor(tema.gri("#333333")))
        self.zemin(c, d["uzun"])
        kanal = P.kanal()
        for no, l in d["nota"].items():  # öbür kanalların notaları soluk görünür
            if no != str(P.kanal_no) and not P.raf.adimli(l):
                for n in l:
                    c.fillRect(self.kutu(n), tema.isik(22))
        renk = QColor(kanal["renk"])
        c.setRenderHint(QPainter.Antialiasing)
        for n in self.notalar():
            r = self.kutu(n)
            if r.right() < self.SOL or r.x() > self.width():
                continue
            sec, sus = self.secili(n), nota_al(n, 6)
            disarda = mkm and not sus and (n[2] - kok) % 12 not in gam  # makamın dışındaki nota kırmızı çerçeveli
            c.setPen(QPen(QColor(tema.YAZI if sec else tema.SIFIR if sus else "#ff6b5e" if disarda else renk.darker(170)), 1.4 if sec else 2 if disarda else 1))
            c.setBrush(QColor(tema.gri("#3a3a3a")) if sus else renk.lighter(125) if sec else renk.darker(round(165 - 65 * n[3] / 127)))
            if nota_al(n, 8):  # önceki notadan süzülen çizgi
                e = max((x for x in self.notalar() if x[0] < n[0]), key=lambda x: x[0], default=None)
                if e:
                    k = self.kutu(e)
                    c.drawLine(QPointF(r.x(), k.center().y()), QPointF(r.x() + nota_al(n, 8) * self.px, r.center().y()))
            c.drawRoundedRect(r, 2.5, 2.5)
            if r.width() > 26 and self.satir >= 13:
                _yaz(c, r.adjusted(4, 0, -2, 0), "·↓↑-~•"[nota_al(n, 9)].strip("·") + nota_adi(n[2]) + (f" {nota_al(n, 5):+d}" if nota_al(n, 5) else ""), 10, tema.YAZI3 if sus else "#1a1a1a", kalin=True)
        c.setRenderHint(QPainter.Antialiasing, False)
        self.cerceve_ciz(c)
        # güç şeridi
        ust = self.height() - self.ALT
        c.setClipRect(QRect(0, ust, self.width(), self.ALT))
        c.fillRect(QRect(0, ust, self.width(), self.ALT), QColor(tema.PANEL))
        c.fillRect(QRect(0, ust, self.width(), 1), QColor(tema.KENAR))
        _yaz(c, QRectF(8, ust + 6, self.SOL - 10, 16), f"{self.SERIT_AD.get(self.serit, self.serit)} ▾", 11, tema.YAZI2)
        c.setClipRect(QRect(self.SOL, ust + 1, self.width(), self.ALT))
        yer, az, cok, _ = self.SERIT[self.serit]
        alt, en_az = self.height() - 10, min(az, 0)
        orta = alt - (alt - ust - 6) * -en_az / (cok - en_az)
        if en_az:
            c.fillRect(QRectF(self.SOL, orta, self.width(), 1), QColor(tema.KENAR))
        for n in sorted(self.notalar(), key=self.secili):
            h = (alt - ust - 6) * (nota_al(n, yer) - en_az) / (cok - en_az)
            r = QColor(tema.YAZI) if self.secili(n) else QColor(tema.SIFIR) if nota_al(n, 6) else renk
            x = round(self.x(n[0])) + 1
            c.fillRect(QRectF(x, min(orta, alt - h), 3, abs(orta - alt + h)), r)
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(Qt.NoPen)
            c.setBrush(r)
            c.drawEllipse(QPointF(x + 1.5, alt - h), 4, 4)
            c.setRenderHint(QPainter.Antialiasing, False)
        # tuşlar
        c.setClipRect(QRect(0, self.UST, self.SOL, a.height()))
        c.fillRect(QRect(0, self.UST, self.SOL, a.height()), QColor("#bcbcbc"))
        kanal = beste.bul(self.P.v["kanallar"], self.P.kanal_no)
        kit = kanal["ayar"] if kanal and kanal["tur"] == "kit" else None
        for s in range(s0, s1 + 1):
            p, y = 127 - s, self.y(s)
            if p % 12 in SIYAH:
                c.fillRect(QRectF(0, y, self.SOL * 0.62, self.satir), QColor(tema.VURGU if p == self.basili else "#262626"))
            elif p == self.basili:
                c.fillRect(QRectF(0, y, self.SOL, self.satir), QColor(tema.VURGU))
            if p % 12 in (0, 5):
                c.fillRect(QRectF(0, y + self.satir - 1, self.SOL, 1), QColor("#848484"))
            g = mkm and makam.gorev(mkm, kok, p)
            if g:
                c.fillRect(QRectF(self.SOL - 5, y, 4, self.satir), QColor({"Karar": tema.VURGU, "Güçlü": "#35a66f"}.get(g, "#969696")))
                if self.satir >= 12:
                    _yaz(c, QRectF(4, y, 40, self.satir), g, 9, "#e4e4e4" if p % 12 in SIYAH else "#5a5a5a")
            ped = kit and self.satir >= 12 and calgi.ped(kit, p + kanal["perde"])
            if ped:
                _yaz(c, QRectF(4, y, self.SOL * (0.62 if p % 12 in SIYAH else 1) - 6, self.satir), ped["ad"], 9, "#e4e4e4" if p % 12 in SIYAH else "#3a3a3a")
            elif p % 12 == 0:
                _yaz(c, QRectF(0, y, self.SOL - 5 - 3 * bool(g), self.satir), nota_adi(p), 10, "#3a3a3a", Qt.AlignRight | Qt.AlignVCenter)
        c.fillRect(QRectF(self.SOL - 1, self.UST, 1, a.height()), QColor(tema.GIRDI))
        c.setClipping(False)
        self.cetvel(c)


class SarkiDuzeni(ZamanIzgarasi):
    SOL, SATIRLAR, SARKI = 130, 20, True
    ac = pyqtSignal(int)  # desenin no'su

    def __init__(self, P):
        super().__init__(P)
        self.px, self.satir = 0.16, 34
        self.arac = "ciz"  # ciz, bicak, sustur, kaydir
        self.setAccessibleName("Şarkı düzeni")

    # --- araçlar ---

    def mousePressEvent(self, e):
        if self.arac == "ciz" or e.button() != Qt.LeftButton or e.modifiers() & Qt.ControlModifier or not self.alan().contains(e.pos()):
            super().mousePressEvent(e)
            return
        o, _ = self.bul(e.pos())
        t = self.t(e.pos().x())
        self.is_ = "arac", {"bicak": self.yapis(t, e), "sustur": not (o or {}).get("sessiz"), "kaydir": o and (o, o["klip"]["bas"] if "klip" in o else o["ofset"], t)}[self.arac]
        self._arac(e)

    def _arac(self, e):
        p, deger = e.pos(), self.is_[1]
        if self.arac == "kaydir":  # parça yerinde durur, içindeki desen kayar
            if deger:
                o, ofset, t0 = deger
                yeni = (ofset - self.yapis(abs(self.t(p.x()) - t0), e) * (1 if self.t(p.x()) > t0 else -1))
                if "klip" in o:
                    self._klip_kaydir(o, deger, yeni)
                    return
                yeni %= beste.bul(self.P.v["desenler"], o["desen"])["uzun"]
                if yeni != o["ofset"]:
                    o["ofset"] = yeni
                    self.P.degisti(sonra=True)
            return
        o, _ = self.bul(QPoint(int(self.x(deger)) if self.arac == "bicak" else p.x(), p.y()))
        if o is None:
            return
        if self.arac == "bicak":
            yeni = beste.parca_bol(o, deger, self.P.v)
            if yeni:
                self.ekle(yeni)
                self.P.degisti(sonra=True)
        elif bool(o.get("sessiz")) != deger:
            o["sessiz"] = deger
            self.P.degisti(sonra=True)

    def _klip_kaydir(self, o, deger, yeni):
        """Kaydın çalınan yeri kayar; yeni, vuruş olarak kayan miktarı taşır."""
        k, bas = o["klip"], deger[1]
        x = max(0.0, bas + (yeni - bas) * self.sn_tik(o))
        if x != k["bas"]:
            k["bas"] = x
            self.P.degisti(sonra=True)

    def sn_tik(self, o):
        """Bir vuruşta kaydın kaç saniyesi geçer."""
        t = beste.tempo(self.P.v, o["bas"])
        return 60 / PPQ / t * klip.oran(o["klip"], t)

    def kenar_suruk(self, e):
        if self.is_[0] == "arac":
            self._arac(e)

    def olc(self):
        self.SATIRLAR = len(self.P.v["izler"])
        super().olc()

    def ogeler(self):
        return self.P.v["parcalar"]

    def al(self, o):
        return o["bas"], o["uzun"], o["iz"]

    def koy(self, o, b, u, s):
        o["bas"], o["uzun"], o["iz"] = int(b), int(u), s

    def kopya(self, o):
        return {**o, "klip": dict(o["klip"])} if "klip" in o else dict(o)

    def ekle(self, o):
        o["id"] = self.P.yeni_no()
        self.P.v["parcalar"].append(o)

    def sil(self, l):
        self.P.v["parcalar"] = [x for x in self.P.v["parcalar"] if not any(x is y for y in l)]

    def yeni(self, t, s):
        d = self.P.desen()
        o = {"iz": s, "bas": t, "uzun": d["uzun"], "ofset": 0, "desen": d["id"]}
        self.ekle(o)
        self.P.degisti(sonra=True)
        return o

    def son(self):
        return max((p["bas"] + p["uzun"] for p in self.P.v["parcalar"]), default=0) + 8 * self.P.olcu(True)[1]

    def dokunuldu(self, o, _):
        self.P.klip_sec(o if "klip" in o else None)
        if "klip" not in o and o["desen"] != self.P.desen_no:
            self.P.desen_sec(o["desen"])

    def dongu_yaz(self, d):
        self.P.v["dongu"] = d
        self.P.degisti(notalar=False, sonra=True)

    def kenar_bas(self, e):
        if e.y() < self.UST:
            return
        i = self.satiri(e.y())
        z = self.P.v["izler"][i]
        if e.button() == Qt.RightButton:
            self.P.iz_menusu(i, e.globalPos())
        elif e.x() < 24:
            z["sessiz"] = not z["sessiz"]
            self.P.degisti()

    def mouseDoubleClickEvent(self, e):
        o, _ = self.bul(e.pos()) if self.alan().contains(e.pos()) else (None, False)
        if o:
            self.is_ = None
            if "klip" in o:
                self.P.dalga_ac(o)
            else:
                self.ac.emit(o["desen"])
        elif e.x() < self.SOL and e.y() > self.UST and e.x() >= 24:
            self.P.iz_adlandir(self.satiri(e.y()))
        else:
            self.mousePressEvent(e)

    def ciz(self, c):
        P, a = self.P, self.alan()
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        izler, desenler = P.v["izler"], {d["id"]: d for d in P.v["desenler"]}
        kanallar = {str(k["id"]) for k in P.v["kanallar"]}
        s0, s1 = self.satiri(self.UST), self.satiri(self.height())
        c.setClipRect(a)
        for s in range(s0, s1 + 1):
            c.fillRect(QRectF(self.SOL, self.y(s), self.width(), self.satir - 1), QColor(tema.gri("#222222") if s % 2 else tema.gri("#262626")))
        self.zemin(c, None)
        for p in P.v["parcalar"]:
            r, d = self.kutu(p), desenler.get(p.get("desen"))
            if not (d or "klip" in p) or r.right() < self.SOL or r.x() > self.width():
                continue
            sec, sus = self.secili(p) or p["id"] == P.klip_no, izler[p["iz"]]["sessiz"] or p.get("sessiz")
            renk = QColor(d["renk"] if d else KLIP_RENGI) if not sus else QColor(tema.SIFIR)
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(QPen(QColor(tema.YAZI) if sec else renk, 1.4 if sec else 1))
            c.setBrush(_saydam(renk.darker(190), 235))
            c.drawRoundedRect(r, 3, 3)
            c.setPen(Qt.NoPen)
            c.setBrush(renk)
            c.drawRoundedRect(QRectF(r.x(), r.y(), r.width(), 12), 3, 3)
            c.setRenderHint(QPainter.Antialiasing, False)
            c.save()
            c.setClipRect(QRectF(a).intersected(r))
            _yaz(c, QRectF(max(r.x(), self.SOL) + 5, r.y(), r.right() - max(r.x(), self.SOL) - 8, 12), d["ad"] if d else p["klip"]["ses"], 10, "#1a1a1a", kalin=True)
            if not d:
                oz = P.ozeti(p["klip"]["ses"])
                if oz:
                    P.klip_ciz(c, r, a, *oz, p, self.sn_tik(p), self.px, renk)
                else:
                    _yaz(c, r.adjusted(5, 13, -2, 0), "Kayıt bulunamadı", 10, tema.YAZI2)
                c.restore()
                continue
            hepsi = [n for no, l in d["nota"].items() if no in kanallar for n in l if n[0] < d["uzun"]]
            if len({n[2] for n in hepsi}) == 1:  # yalnız adımlar: kanal sırasını yükseklik yap
                sira = {no: i for i, no in enumerate(reversed([str(k["id"]) for k in P.v["kanallar"]]))}
                hepsi = [[n[0], ADIM * 0.6, sira[no]] for no, l in d["nota"].items() if no in sira for n in l if n[0] < d["uzun"]]
            for tur in range(p["ofset"] // d["uzun"], (p["ofset"] + p["uzun"] - 1) // d["uzun"] + 1):
                for e in d.get("oto", ())[:3]:
                    self.P.egri_ciz(c, QRectF(self.x(p["bas"] + tur * d["uzun"] - p["ofset"]), r.y() + 14, d["uzun"] * self.px, r.height() - 17), e["nokta"], 0, self.px, renk.lighter(140), not hepsi)
                x = self.x(p["bas"] + tur * d["uzun"] - p["ofset"])
                mini_notalar(c, QRectF(x, r.y() + 14, d["uzun"] * self.px, r.height() - 17), hepsi, d["uzun"], renk.lighter(130))
                if tur:
                    c.fillRect(QRectF(x, r.y() + 12, 1, r.height()), tema.isik(60))
            c.restore()
        self.cerceve_ciz(c)
        c.setClipRect(QRect(0, self.UST, self.SOL, a.height()))
        for s in range(s0, s1 + 1):
            z, y = izler[s], self.y(s)
            c.fillRect(QRectF(0, y, self.SOL - 1, self.satir - 1), QColor(tema.CUBUK))
            if z.get("renk"):
                c.fillRect(QRectF(0, y, 4, self.satir - 1), QColor(z["renk"]))
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(QPen(QColor("#6fcf7f" if not z["sessiz"] else tema.SIFIR), 1))
            c.setBrush(QColor("#4fae60" if not z["sessiz"] else tema.GIRDI))
            c.drawEllipse(QRectF(9, y + self.satir / 2 - 5, 10, 10))
            c.setRenderHint(QPainter.Antialiasing, False)
            _yaz(c, QRectF(28, y, self.SOL - 36, self.satir), z["ad"], 12, tema.KAPALI if z["sessiz"] else tema.YAZI)
        c.setClipping(False)
        self.cetvel(c, P.v["dongu"])
        c.setClipRect(QRect(self.SOL, 0, self.width(), self.height()))
        for t, ad in P.v.get("isaretler", ()):
            c.fillRect(QRectF(self.x(t), 0, 1, self.height()), _saydam(tema.YAZI, 90))
            en = min(110, QFontMetrics(_font(10, True)).horizontalAdvance(ad) + 10)
            c.fillRect(QRectF(self.x(t), 2, en, 13), QColor(tema.YAZI2))
            _yaz(c, QRectF(self.x(t) + 5, 2, en - 5, 13), ad, 10, "#1a1a1a", kalin=True)
        for t, b, gecis in P.v.get("tempolar", ()):
            c.fillRect(QRectF(self.x(t), 0, 1, self.height()), _saydam(tema.VURGU, 90))
            _yaz(c, QRectF(self.x(t) + 4, self.height() - 26, 90, 14), virgul(f"{'↗ ' if gecis else ''}{b:g} BPM"), 10, tema.VURGU, kalin=True)
        c.setClipping(False)
        if not P.v["parcalar"]:
            _yaz(c, QRectF(a), "Deseni buraya koymak için tıkla. Kanallardaki ritim ve notalar bir desendir.", 13, tema.YAZI3, Qt.AlignCenter)


class MiniHarita(Resimli):
    """Bütün şarkı ince bir şeritte; ekranda görünen yer çerçeveli. Tıkla ya da sürükle: oraya git."""

    def __init__(self, duzen):
        super().__init__()
        self.duzen = duzen
        self.setFixedHeight(20)
        self.setAccessibleName("Şarkının tamamı")
        self.setToolTip("Şarkının tamamı. Tıkla ya da sürükle: düzende oraya git.")
        for k in (duzen.yatay, duzen.dikey):
            k.valueChanged.connect(self.update)

    def _oran(self):
        return (self.width() - self.duzen.SOL) / max(self.duzen.son(), 1)

    def ciz(self, c):
        d, o = self.duzen, self._oran()
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        renk = {x["id"]: x["renk"] for x in d.P.v["desenler"]}
        h = (self.height() - 4) / max(1, max((p["iz"] for p in d.ogeler()), default=0) + 1)
        for p in d.ogeler():
            c.fillRect(QRectF(d.SOL + p["bas"] * o, 2 + p["iz"] * h, max(1, p["uzun"] * o - 0.5), max(1, h - 0.5)), QColor(tema.SIFIR if p.get("sessiz") else renk.get(p.get("desen"), KLIP_RENGI)))
        c.setPen(QPen(QColor(tema.YAZI2), 1))
        x0, x1 = max(0, d.t(d.SOL)) * o, d.t(d.width()) * o
        c.drawRect(QRectF(d.SOL + x0 + 0.5, 0.5, min(x1, self.width() - d.SOL - 1) - x0 - 1, self.height() - 1))

    def mousePressEvent(self, e):
        d = self.duzen
        d.yatay.setValue(int((e.x() - d.SOL) / self._oran() * d.px - (d.width() - d.SOL) / 2))

    mouseMoveEvent = mousePressEvent

    def ustu(self, c):
        pass


class MikserGorunumu(Resimli):
    """Mikser izleri yan yana. Seçilen izin efektleri sağ panelde."""
    EN, ANA = 66, 84

    def __init__(self, P):
        super().__init__()
        self.P, self.is_, self.gosterge = P, None, np.zeros((1, 2))
        self.setMinimumHeight(220)
        self.setMouseTracking(True)
        self.setAccessibleName("Mikser")

    def olc(self):
        n = len(self.P.v["mikser"])
        self.setMinimumWidth(self.ANA + (n - 1) * self.EN + 8)
        if len(self.gosterge) != n:
            self.gosterge = np.zeros((n, 2))
        self.update()

    def _serit(self, i):
        return QRect(0, 0, self.ANA - 4, self.height()) if i == 0 else QRect(self.ANA + (i - 1) * self.EN, 0, self.EN - 2, self.height())

    def _parcalar(self, i):
        r = self._serit(i)
        ust, alt = r.y() + 96, r.bottom() - 34
        return {"pan": QRect(r.center().x() - 13, r.y() + 44, 26, 26), "kol": QRect(r.right() - 30, ust, 24, alt - ust), "olcer": QRect(r.x() + 10, ust, 16, alt - ust),
                "sessiz": QRect(r.center().x() - 24, r.y() + 74, 22, 18), "solo": QRect(r.center().x() + 2, r.y() + 74, 22, 18)}

    def yurut(self, tepe):
        """Göstergeleri yeni tepelere çıkarır, yavaşça indirir."""
        if len(tepe) == len(self.gosterge):
            d = np.clip((20 * np.log10(tepe + 1e-6) + 60) / 66, 0, 1.0)
            yeni = np.maximum(d, self.gosterge - 0.035)
            if (np.abs(yeni - self.gosterge) > 0.002).any():
                for i in np.flatnonzero((np.abs(yeni - self.gosterge) > 0.002).any(1)):
                    self.kipirda(self._parcalar(int(i))["olcer"])
                self.gosterge = yeni

    def ustu(self, c):
        for i in range(len(self.P.v["mikser"])):
            o = self._parcalar(i)["olcer"]
            g = QLinearGradient(0, o.bottom(), 0, o.y())
            for yer, x in ((0, "#2f8f5b"), (0.62, "#4fae60"), (0.8, "#e8c33d"), (0.91, "#e8743d"), (1, "#e04a3a")):
                g.setColorAt(yer, QColor(x))
            for y in (0, 1):
                h = o.height() * float(self.gosterge[i, y])
                c.fillRect(QRectF(o.x() + y * 8 + 0.5, o.bottom() + 1 - h, 7, h), g)
            c.fillRect(QRectF(o.x(), o.bottom() - o.height() * 60 / 66, o.width(), 1), tema.isik(90))  # 0 dB

    def ciz(self, c):
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        M = self.P.v["mikser"]
        for i, m in enumerate(M):
            r, p = self._serit(i), self._parcalar(i)
            secili = i == self.P.iz_no
            c.fillRect(r, QColor(tema.SECILI if secili else tema.PANEL))
            if secili:
                c.fillRect(QRect(r.x(), 0, r.width(), 3), QColor(tema.VURGU))
            renk = next((k["renk"] for k in self.P.v["kanallar"] if k["iz"] == i), tema.KENAR) if i else tema.VURGU
            c.fillRect(QRect(r.x() + 6, 24, r.width() - 12, 2), QColor(renk))
            _yaz(c, QRectF(r.x() + 4, 5, r.width() - 8, 18), m["ad"], 11, tema.YAZI if secili or i == 0 else tema.YAZI2, Qt.AlignCenter, secili or i == 0)
            _yaz(c, QRectF(r.x() + 4, 27, r.width() - 8, 14), f"{len(m['efekt'])} efekt" if m["efekt"] else "", 10, tema.YAZI3, Qt.AlignCenter)
            dugme_ciz(c, p["pan"], (m["pan"] + 100) / 200, tema.VURGU, True)
            for ad, harf, acik, rr in (("sessiz", "S", m["sessiz"], "#d8695f"), ("solo", "T", m["solo"], "#e8c33d")):
                if ad == "solo" and not i:
                    continue
                c.setRenderHint(QPainter.Antialiasing)
                c.setPen(QPen(QColor(rr if acik else tema.KENAR), 1))
                c.setBrush(QColor(rr if acik else tema.GIRDI))
                c.drawRoundedRect(QRectF(p[ad]).adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)
                c.setRenderHint(QPainter.Antialiasing, False)
                _yaz(c, QRectF(p[ad]), harf, 10, "#1a1a1a" if acik else tema.YAZI2, Qt.AlignCenter, True)
            o = p["olcer"]
            c.fillRect(o, QColor(tema.GIRDI))
            k = p["kol"]
            c.fillRect(QRectF(k.center().x() - 1, k.y() + 8, 3, k.height() - 16), QColor(tema.GIRDI))
            sifir = k.bottom() - 8 - (k.height() - 16) * 80 / 125
            c.fillRect(QRectF(k.x() + 2, sifir, k.width() - 4, 1), QColor(tema.SIFIR))
            y = k.bottom() - 8 - (k.height() - 16) * m["duzey"] / 125
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(QPen(QColor(tema.GIRDI), 1))
            c.setBrush(QColor(tema.TUTAMAC if not secili else tema.VURGU))
            c.drawRoundedRect(QRectF(k.x() + 2, y - 8, k.width() - 4, 16), 3, 3)
            c.setRenderHint(QPainter.Antialiasing, False)
            c.fillRect(QRectF(k.x() + 5, y - 0.5, k.width() - 10, 1.4), QColor(tema.GIRDI))
            v = 40 * math.log10(max(m["duzey"], 0.01) / 80)
            _yaz(c, QRectF(r.x(), r.bottom() - 28, r.width(), 16), virgul(f"{v:+.1f} dB") if m["duzey"] else "−∞ dB", 10, tema.YAZI3, Qt.AlignCenter)
            if i and self.P.iz_no != i:
                gg = next((g for h, g in M[self.P.iz_no]["gonder"] if h == i), None)
                if gg is not None:
                    _yaz(c, QRectF(r.x(), r.bottom() - 14, r.width(), 12), f"▲ {gg}", 10, tema.VURGU, Qt.AlignCenter)

    def _bul(self, p):
        for i in range(len(self.P.v["mikser"])):
            if self._serit(i).contains(p):
                return i, next((ad for ad, r in self._parcalar(i).items() if r.contains(p)), None)
        return None, None

    def mousePressEvent(self, e):
        i, ad = self._bul(e.pos())
        if i is None:
            return
        m = self.P.v["mikser"][i]
        if ad in ("sessiz", "solo") and (i or ad == "sessiz") and e.button() == Qt.LeftButton:
            m[ad] = not m[ad]
            self.P.degisti(notalar=False)
            return
        self.P.iz_sec(i)
        if e.button() == Qt.RightButton:
            self.P.mikser_menusu(i, e.globalPos())
        elif ad in ("kol", "pan"):
            self.is_ = m, "duzey" if ad == "kol" else "pan", e.y(), m["duzey" if ad == "kol" else "pan"], self._parcalar(i)["kol"].height() - 16

    def mouseMoveEvent(self, e):
        if not self.is_:
            self.setCursor(Qt.SizeVerCursor if self._bul(e.pos())[1] in ("kol", "pan") else Qt.ArrowCursor)
            return
        m, ad, y, v, boy = self.is_
        ince = 0.2 if e.modifiers() & Qt.ShiftModifier else 1
        if ad == "duzey":
            v = max(0, min(125, v + (y - e.y()) / boy * 125 * ince))
            v = 80 if abs(v - 80) < 1.2 and ince == 1 else v
        else:
            v = max(-100, min(100, v + (y - e.y()) * 1.5 * ince))
            v = 0 if abs(v) < 5 and ince == 1 else v
        m[ad] = round(v, 1)
        self.P.oynandi(["iz", next(i for i, x in enumerate(self.P.v["mikser"]) if x is m), ad])
        self.P.degisti(notalar=False, sonra=True)

    def mouseReleaseEvent(self, _):
        if self.is_:
            self.is_ = None
            self.P.adim()

    def mouseDoubleClickEvent(self, e):
        i, ad = self._bul(e.pos())
        if ad in ("kol", "pan"):
            self.P.v["mikser"][i]["duzey" if ad == "kol" else "pan"] = 80 if ad == "kol" else 0
            self.P.oynandi(["iz", i, "duzey" if ad == "kol" else "pan"])
            self.P.degisti(notalar=False)
        elif i is not None and e.y() < 40:
            self.P.mikser_adlandir(i)
        else:
            self.mousePressEvent(e)


class DalgaGoster(QWidget):
    """Sesin dalga biçimi; çalgı panelinin başında."""

    def __init__(self, boy=54):
        super().__init__()
        self.setFixedHeight(boy)
        self.x, self.renk = None, tema.VURGU

    def yaz(self, x, renk):
        self.renk = renk
        n = 240
        x = np.abs(x).max(0)
        m = len(x) // n + 1
        x = np.concatenate([x, np.zeros(m * n - len(x), np.float32)]).reshape(n, m).max(1)
        self.x = x / max(float(x.max()), 1e-6)
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(QPen(QColor(tema.gri("#333333")), 1))
        c.setBrush(QColor(tema.gri("#151515")))
        c.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        c.setPen(Qt.NoPen)
        o, w = self.height() / 2, self.width() - 8
        for i in range(1, 8):  # osiloskop ızgarası
            c.fillRect(QRectF(4 + w * i / 8, 4, 1, self.height() - 8), tema.isik(9))
        if self.x is not None:
            ust = [QPointF(4 + i / (len(self.x) - 1) * w, o - max(v, 0.01) * (o - 4)) for i, v in enumerate(self.x.tolist())]
            g = QLinearGradient(0, 4, 0, self.height() - 4)
            for yer, a in ((0, 90), (0.5, 255), (1, 90)):
                g.setColorAt(yer, _saydam(self.renk, a))
            c.setBrush(g)
            c.setPen(QPen(_saydam(self.renk, 200), 1))
            c.drawPolygon(QPolygonF(ust + [QPointF(p.x(), 2 * o - p.y()) for p in reversed(ust)]))
        c.fillRect(QRectF(4, o, w, 1), tema.isik(38))
