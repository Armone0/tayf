# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tayf başlarken ilk çalışan kısım: Qt'yi açar, saatin yanında bekleyen Tayf varsa işi ona bırakıp çıkar, yoksa sürümü yazan açılış penceresini gösterir.

Görüntü kitaplıkları (numpy, OpenCV, Pillow) yüklenmeden çalışır, burada içe aktarılmamalı.
"""
import ctypes
import os
import sys
from pathlib import Path

from PyQt5.QtCore import QEventLoop, QPointF, QRectF, QSettings, Qt
from PyQt5.QtGui import QColor, QFont, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PyQt5.QtWidgets import QApplication, QWidget

import dil
import tema
from moduller import MODULLER, VERI, surum

BOYUTLAR = (90, 100, 115, 130, 150)  # arayüz boyutu, Windows ekran ölçeğine göre yüzde
BOYUT = 100


def ayarlar(veri):
    veri.mkdir(exist_ok=True)
    return QSettings(str(veri / "ayarlar.ini"), QSettings.IniFormat)


def tam(s, ad, yoksa):
    """Tam sayı ayar; dosya elle bozulduysa varsayılanı."""
    try:
        return int(s.value(ad, yoksa))
    except (TypeError, ValueError):
        return yoksa


def arayuz_boyutu(veri):
    y = tam(ayarlar(veri), "arayuz_boyutu", BOYUT)
    return y if y in BOYUTLAR else BOYUT


def qt(veri):
    """QApplication; daha önce açıldıysa o."""
    if QApplication.instance():
        return QApplication.instance()
    os.environ.setdefault("QT_SCALE_FACTOR", str(arayuz_boyutu(veri) / 100))  # QApplication'dan önce verilmeli
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    if sys.platform == "win32":  # görev çubuğunda Python'un değil uygulamanın simgesi görünsün
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Tayf")
    a = QApplication(sys.argv)
    a.setStyle("Fusion")
    return a


def modul_secimi():
    """Masaüstü halkasında seçilen modül: Tayf.exe --modul 8"""
    if "--modul" in sys.argv[:-1]:
        i = sys.argv[sys.argv.index("--modul") + 1]
        if i.isdigit() and int(i) < len(MODULLER):
            return int(i)
    return None


def basla():
    """QApplication; dönen nesne tutulmazsa Qt hemen kapanır. Açık Tayf işi üstlendiyse program burada biter."""
    a, modul = qt(VERI), modul_secimi()
    if modul is not None:
        import simgehalka
        if simgehalka.gonder(modul):
            sys.exit(0)  # Tayf açıkmış, modül orada geldi
    elif not any(x.startswith("--guncelle") for x in sys.argv):  # güncellemeden sonraki ilk açılış sonucu kendi gösterir
        import tepsi
        if tepsi.uyandir(VERI, Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ""):
            sys.exit(0)  # saatin yanında bekleyen Tayf açıldı
    AcilisPenceresi.acik = AcilisPenceresi(VERI, modul is None and len(sys.argv) < 2)
    AcilisPenceresi.acik.show()
    ilerle(0.1)
    return a


class AcilisPenceresi(QWidget):
    """Kitaplıklar yüklenirken ekranda duran küçük pencere. menu: ardından ana menü gelecek."""
    EN, BOY = 600, 340
    acik = None  # ekrandaki

    def __init__(self, veri, menu=True):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint)
        s = ayarlar(veri)
        dil.yukle(dil.secili(s.value("dil", "")))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Tayf")
        self.setFixedSize(self.EN, self.BOY)
        ad, vurgu = s.value("tema", "obsidyen"), s.value("vurgu", "amber")
        self.koyu = tema.TEMALAR.get(ad, tema.TEMALAR["obsidyen"])["koyu"]
        self.renk = tema.renkleri(ad if ad in tema.TEMALAR else "obsidyen", vurgu if vurgu in tema.VURGULAR else "amber")
        self.yazi = dil.c("Ana menü hazırlanıyor" if menu else "Hazırlanıyor...")
        self.oran, self.zemin = 0, None
        yer = QWidget()  # ana pencerenin son durduğu ekran
        ekran = QGuiApplication.screenAt(yer.frameGeometry().center()) if s.value("pencere") and yer.restoreGeometry(s.value("pencere")) else None
        r = (ekran or QGuiApplication.primaryScreen()).availableGeometry()
        self.move(r.center().x() - self.EN // 2, r.center().y() - self.BOY // 2)

    def _yaz(self, c, x, y, metin, boy, agirlik, renk):
        f = QFont("Segoe UI")
        f.setPixelSize(boy)
        f.setWeight(agirlik)
        # NoSubpixelAntialias: saydam pencerede harflerin kenarı renkli çıkmasın. NoFontMerging: yoksa Qt ilk yazıda Windows'un bütün yazı tiplerini okur, pencere saniyelerce geç çıkabilir
        f.setStyleStrategy(QFont.NoFontMerging | QFont.NoSubpixelAntialias | QFont.PreferAntialias)
        if boy > 30:  # Windows büyük harflerin eğrisini yumuşatmaz, şekil olarak çizilir
            yol = QPainterPath()
            yol.addText(QPointF(x, y), f, metin)
            c.fillPath(yol, QColor(renk))
            return
        c.setFont(f)
        c.setPen(QColor(renk))
        c.drawText(QPointF(x, y), metin)

    def _zemin_ciz(self):
        """İlerleme çizgisi dışında kalan her şey; bir kez çizilir."""
        t, o = self.renk, self.devicePixelRatioF()
        r = QPixmap(round(self.EN * o), round(self.BOY * o))
        r.setDevicePixelRatio(o)
        r.fill(Qt.transparent)
        c = QPainter(r)
        c.setRenderHint(QPainter.Antialiasing)
        kutu = QPainterPath()
        kutu.addRoundedRect(QRectF(0.5, 0.5, self.EN - 1, self.BOY - 1), 14, 14)
        c.setClipPath(kutu)
        c.fillPath(kutu, QColor(t["PANEL"]))
        for i, renk in enumerate(t["DAL"]):  # kolların ardındaki ışık
            q, g = QColor(renk), QRadialGradient(QPointF(330 + 75 * i, self.BOY + 10), 190)
            for yer, saydam in ((0, 70 if self.koyu else 60), (1, 0)):
                q.setAlpha(saydam)
                g.setColorAt(yer, q)
            c.fillRect(self.rect(), g)
        for i, renk in enumerate(t["DAL"]):  # logonun T'si: çubuktan inen dört kol
            ust, alt, dip = 406 + 27 * i, 290 + 82 * i, self.BOY + 2
            y = QPainterPath(QPointF(ust, 62))
            y.lineTo(ust + 27, 62)
            y.lineTo(ust + 27, 92)
            y.cubicTo(ust + 27, 202, alt + 50, 182, alt + 50, dip)
            y.lineTo(alt, dip)
            y.cubicTo(alt, 182, ust, 202, ust, 92)
            c.fillPath(y, QColor(renk))
        c.setPen(Qt.NoPen)
        c.setBrush(QColor("#f4f1ea" if self.koyu else "#3b362e"))
        c.drawRoundedRect(QRectF(356, 40, 208, 24), 12, 12)
        self._yaz(c, 36, 84, "Tayf", 46, QFont.DemiBold, t["YAZI"])
        self._yaz(c, 38, 112, dil.c(f"Sürüm {surum()}"), 15, QFont.Medium, t["YAZI2"])
        self._yaz(c, 38, self.BOY - 34, self.yazi, 12, QFont.Normal, t["YAZI3"])
        c.setClipping(False)
        c.setBrush(Qt.NoBrush)
        c.setPen(QPen(QColor(t["KENAR"]), 1))
        c.drawPath(kutu)
        return r

    def paintEvent(self, _):
        if self.zemin is None or self.zemin.devicePixelRatioF() != self.devicePixelRatioF():
            self.zemin = self._zemin_ciz()
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        c.drawPixmap(0, 0, self.zemin)
        c.setPen(Qt.NoPen)
        for renk, oran in ((self.renk["CIZGI"], 1), (self.renk["VURGU"], self.oran)):
            c.setBrush(QColor(renk))
            c.drawRoundedRect(QRectF(38, self.BOY - 24, 200 * oran, 3), 1.5, 1.5)


def ilerle(oran):
    """Açılış penceresinin çizgisi; olay döngüsü daha çalışmadığı için hemen çizdirir. Pencere yoksa bir şey yapmaz."""
    p = AcilisPenceresi.acik
    if p:
        p.oran = oran
        p.repaint()
        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)


def bitir():
    """Asıl pencere ekrana geldi."""
    if AcilisPenceresi.acik:
        AcilisPenceresi.acik.close()
        AcilisPenceresi.acik.deleteLater()
        AcilisPenceresi.acik = None
