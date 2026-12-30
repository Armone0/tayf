# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in geçiş aracı: sürüklenen çizgi boyunca bir renkten ötekine boyar ya da seçili katmanı yavaşça gizler (maskesine işler).
Hesap numpy ile, şerit şerit; renkler önceden çarpılmış BGRA, uint8."""
import math

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, Qt, QTimer
from PyQt5.QtGui import QColor, QPen, QTransform
from PyQt5.QtWidgets import QCheckBox, QColorDialog, QComboBox, QPushButton

import tema
from islem import _havuz

ISLER = (("Renkle boya", "boya"), ("Yavaşça gizle", "gizle"))
# Komşu tonlar arasında bant görünmesin diye yuvarlama piksel piksel değişir (Bayer)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
ADIM = 1024


def _tablo(ilk, son, yumusat=False):
    """(16 * ADIM, kanal): titretme sırası ve yol -> değer."""
    t = np.linspace(0, 1, ADIM)
    if yumusat:
        t = t * t * (3 - 2 * t)
    v = np.asarray(ilk, float) * (1 - t[:, None]) + np.asarray(son, float) * t[:, None]
    n = (np.arange(16) + 0.5)[:, None, None] / 16
    return np.uint8(np.clip(np.floor(v[None] + n), 0, 255)).reshape(16 * ADIM, -1)


def _yol(w, h, T, a, b, daire):
    """Şerit şerit titretmeli sıra veren işlev. T: katmanın pikselinden tuvale; a, b: tuvalde baş ve son."""
    d = b - a
    uz2 = max(d.x() ** 2 + d.y() ** 2, 1e-9)
    x = np.arange(w, dtype=np.float32) + 0.5
    kaydir = (BAYER * ADIM).astype(np.uint16)

    def serit(y0, y1):
        y = np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5
        X, Y = x[None] * T.m11() + y * T.m21() + T.dx(), x[None] * T.m12() + y * T.m22() + T.dy()
        if not T.isAffine():
            n = x[None] * T.m13() + y * T.m23() + T.m33()
            X, Y = X / n, Y / n
        X, Y = X - np.float32(a.x()), Y - np.float32(a.y())
        t = np.sqrt((X * X + Y * Y) / np.float32(uz2)) if daire else (X * np.float32(d.x()) + Y * np.float32(d.y())) / np.float32(uz2)
        i = (np.clip(t, 0, 1) * np.float32(ADIM - 1) + np.float32(0.5)).astype(np.uint16)
        for sy in range(4):
            for sx in range(4):
                i[(sy - y0) % 4::4, sx::4] += kaydir[sy, sx]
        return i
    return serit


def _serit_serit(h, f):
    list(_havuz.map(lambda y: f(y, min(y + 256, h)), range(0, h, 256)))


def _carp(a, m):
    return cv2.multiply(a, cv2.merge([m] * a.shape[2]) if a.ndim == 3 else m, scale=1 / 255)


def boya(hedef, T, a, b, daire, renk, son, secim=None):
    """hedef (h, w, 4) baştan yazılır. renk, son: QColor; son None ise saydama gider."""
    ilk = (renk.blue(), renk.green(), renk.red(), 255)
    tablo = _tablo(ilk, (son.blue(), son.green(), son.red(), 255) if son else (0, 0, 0, 0))
    if not son:  # titretme rengi alfanın üstüne çıkarmasın
        tablo[:, :3] = np.minimum(tablo[:, :3], tablo[:, 3:])
    tablo, (h, w) = tablo.copy().view(np.uint32).ravel(), hedef.shape[:2]
    yol = _yol(w, h, T, a, b, daire)

    def f(y0, y1):
        r = tablo[yol(y0, y1)].view(np.uint8).reshape(y1 - y0, w, 4)
        hedef[y0:y1] = r if secim is None else _carp(r, secim[y0:y1])
    _serit_serit(h, f)


def gizle(hedef, temel, T, a, b, daire, secim=None):
    """hedef (h, w) maskesi: başta temel gibi görünür, sonda gizli. temel None ise baştan sona açık sayılır."""
    tablo, (h, w) = _tablo([255], [0], True).ravel(), hedef.shape
    yol = _yol(w, h, T, a, b, daire)

    def f(y0, y1):
        r = tablo[yol(y0, y1)]
        if secim is not None:  # seçimin dışı olduğu gibi kalır
            r = 255 - _carp(255 - r, secim[y0:y1])
        hedef[y0:y1] = r if temel is None else _carp(r, temel[y0:y1])
    _serit_serit(h, f)


def oturt(a, b, tuslar):
    """Shift basılıyken çizgi 45 derecelik adımlara oturur."""
    d = b - a
    if not tuslar & Qt.ShiftModifier:
        return b
    aci = round(math.atan2(d.y(), d.x()) / (math.pi / 4)) * math.pi / 4
    return a + QPointF(math.cos(aci), math.sin(aci)) * math.hypot(d.x(), d.y())


def ciz(c, a, b, renk, son):
    """Ekrandaki çizgi: başında ilk renk, sonunda ikinci renk; son None ise içi boş."""
    c.setBrush(Qt.NoBrush)
    for r, kalin in (("#000000", 3.4), ("#ffffff", 1.6)):
        c.setPen(QPen(QColor(r), kalin))
        c.drawLine(a, b)
    for q, r, cap in ((a, renk, 7), (b, son, 6)):
        c.setPen(QPen(QColor("#000000"), 3.4))
        c.drawEllipse(q, cap, cap)
        c.setPen(QPen(QColor("#ffffff"), 1.6))
        c.setBrush(r or Qt.NoBrush)
        c.drawEllipse(q, cap, cap)
        c.setBrush(Qt.NoBrush)


class Gecisli:
    """Stüdyo'nun geçiş aracı kısmı."""

    def _gecis_kur(self):
        """Üst şeritteki ayarları ve sürükleme sinyali."""
        self.gecis_is, self.gecis_tur = QComboBox(visible=False), QComboBox(visible=False)
        for ad, x in ISLER:
            self.gecis_is.addItem(ad, x)
        self.gecis_is.setToolTip("Renkle boya: yeni bir katmana renk geçişi koyar\nYavaşça gizle: seçili katman çizginin sonuna doğru kaybolur")
        self.gecis_is.setAccessibleName("Geçiş ne yapsın")
        self.gecis_tur.addItems(["Düz", "Daire"])
        self.gecis_tur.setAccessibleName("Geçişin biçimi")
        self.gecis_saydam = QCheckBox("Sonu saydam", checked=True, visible=False, toolTip="Kapatırsan ikinci bir renge geçer")
        self.gecis_son, self.gecis_son_d = QColor("#000000"), QPushButton(visible=False)
        self.gecis_son_d.clicked.connect(self._gecis_son_sec)
        self._gecis_son_yaz(self.gecis_son)
        self.gecis_is.currentIndexChanged.connect(self._gecis_goster)
        self.gecis_saydam.toggled.connect(self._gecis_goster)
        self.gecis_isi = self.gecis_izi = None  # süren sürükleme; son konan geçiş: yeniden sürüklenince yerine geçer
        self.gecis_saat = QTimer(self, singleShot=True, interval=0, timeout=self._gecis_hesapla)
        self.s.gecis_cekildi.connect(self._gecis_cekildi)
        self.s.gecis_renkleri = lambda: (QColor("#ffffff"), None) if self._gecis_gizler() else (self.s.renk, None if self.gecis_saydam.isChecked() else self.gecis_son)
        return self.gecis_is, self.gecis_tur, self.gecis_saydam, self.gecis_son_d

    def _gecis_son_yaz(self, r):
        self.gecis_son = QColor(r)
        self.gecis_son_d.setIcon(tema.renk_simgesi(self.gecis_son.name()))
        self.gecis_son_d.setText(" İkinci renk")
        self.gecis_son_d.setToolTip(self.gecis_son.name())

    def _gecis_son_sec(self):
        r = QColorDialog.getColor(self.gecis_son, self, "İkinci renk")
        if r.isValid():
            self._gecis_son_yaz(r)

    def _gecis_gizler(self):
        """Maske boyanırken geçiş de maskeye işler."""
        return self.gecis_is.currentData() == "gizle" or self.s.maskede == self.s.aktif

    def _gecis_goster(self, *_):
        acik = self.s.arac == "gecis"
        boya_ = acik and self.gecis_is.currentData() == "boya"
        self.gecis_is.setVisible(acik)
        self.gecis_tur.setVisible(acik)
        self.gecis_saydam.setVisible(boya_)
        self.gecis_son_d.setVisible(boya_ and not self.gecis_saydam.isChecked())
        if acik:
            self.renk.setVisible(boya_)

    def _gecis_cekildi(self, ne, a, b):
        if ne == "bas":
            self.gecis_isi = self._gecis_basla()
            if not self.gecis_isi:
                self.s.tut = self.s.sekil = None
            return
        i = self.gecis_isi
        if not i:
            return
        if ne == "cek":
            i["uc"] = a, b
            if not self.gecis_saat.isActive():
                self.gecis_saat.start()
            return
        self.gecis_saat.stop()
        self.gecis_isi, k = None, i["k"]
        if not any(k is x for x in self.s.katmanlar):  # sürüklerken silindi ya da geri alındı
            return
        if (b - a).manhattanLength() * self.s.olcek() < 4:  # tıklama: hiçbir şey olmadı
            k.im, k.maske, k.surum = i["eski"]
            k._kucuk.clear()
            if i["yeni"]:
                self.s.katmanlar = [x for x in self.s.katmanlar if x is not k]
                self.s.aktif = i["aktif"]
            self.statusBar().showMessage("Geçiş için basılı tutup sürükle.", 5000)
            self._yenile()
            return
        i["uc"] = a, b
        self._gecis_uygula(i)
        if not i["gizler"]:
            k.bagli = None
        self.gecis_izi = k.surum, i["gizler"], i["temel"]
        self.adim()
        self.statusBar().showMessage("Beğenmediysen yeniden sürükle: yenisi bunun yerine geçer.", 8000)

    def _gecis_basla(self):
        """Neye işleneceğini seçer; işlenemiyorsa None."""
        import katman as K
        s, gizler = self.s, self._gecis_gizler()
        self._bekleyeni_yaz()
        k, aktif, yeni = s.katman(), s.aktif, False
        iz = self.gecis_izi if k and self.gecis_izi and not s.klasor and self.gecis_izi[:2] == (k.surum, gizler) else None
        if gizler:
            if k and not s.klasor and not k.im and not k.ayar:
                self.statusBar().showMessage("Yazıya ve şekle maske eklenmez. Önce Katman > Resme çevir.", 6000)
                return None
            k = s._boyanabilir() if not (k and k.ayar and not k.maske and not k.kilit and not s.klasor) else k
            if not k:
                return None
            temel = iz[2] if iz else k.maske and K.QImage(k.maske)
        else:
            temel = None
            bosmu = k and k.im and not k.kilit and k.gorunuyor() and not s.klasor and (iz or not K.dizi(k.im)[:, :k.im.width(), 3].any())
            if not bosmu:
                k = K.Katman("Renk geçişi", s.w / 2, s.h / 2, K.bos(s.w, s.h))
                self._katman_koy(k)
                yeni = True
        eski = k.im, k.maske, k.surum
        w, h = k.boyut()
        if gizler:
            k.maske = K.maske_resmi(np.full((h, w), 255, np.uint8) if not temel else K.dizi(temel)[:, :w])
        elif not yeni:
            k.im = K.bos(w, h)  # geçmişle paylaşılan resme yazılmasın
        return {"k": k, "gizler": gizler, "temel": temel, "eski": eski, "yeni": yeni, "aktif": aktif, "uc": None, "T": QTransform(k.matris()),
                "secim": None if s.secim is None else k.yerel(s.secim)}

    def _gecis_hesapla(self):
        if self.gecis_isi:
            self._gecis_uygula(self.gecis_isi)
            self.s.update()

    def _gecis_uygula(self, i):
        import katman as K
        k, (a, b), daire = i["k"], i["uc"], self.gecis_tur.currentIndex() == 1
        w = k.boyut()[0]
        if i["gizler"]:
            gizle(K.dizi(k.maske)[:, :w], K.dizi(i["temel"])[:, :w] if i["temel"] else None, i["T"], a, b, daire, i["secim"])
        else:
            boya(K.dizi(k.im)[:, :w], i["T"], a, b, daire, self.s.renk, None if self.gecis_saydam.isChecked() else self.gecis_son, i["secim"])
        k.degisti()
