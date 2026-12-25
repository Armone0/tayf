# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim ve Sayfa'nın ikonları. Hepsi burada çizildi; eklenince noktaları düzenlenebilen sıradan şekil olurlar."""
import math
import re

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPainterPathStroker, QPixmap, QPolygonF
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

import tema

# 100 x 100 karede parçalar; + ekler, - keser. c: daire x y r · r: dikdörtgen x y en boy köşe · p: çokgen noktaları
# l: kalın çizgi, kalınlık sonra noktalar · s: yıldız uç dış iç · g: düzgün çokgen kenar yarıçap · d: SVG yolu (M L C Z)
IKONLAR = {
    "Yıldız": "+s 5 48 20", "Rozet": "+s 16 48 40", "Altıgen": "+g 6 48", "Üçgen": "+g 3 48", "Yuvarlak köşeli kutu": "+r 5 25 90 50 14",
    "Kalp": "+d M50 90 C20 65 4 48 4 30 C4 14 16 6 28 6 C38 6 46 12 50 20 C54 12 62 6 72 6 C84 6 96 14 96 30 C96 48 80 65 50 90 Z",
    "Konuşma balonu": "+r 5 10 90 60 16;+p 22 62 22 94 52 68",
    "Şerit": "+p 2 30 98 30 84 50 98 70 2 70 16 50",
    "Ok": "+p 4 38 56 38 56 14 96 50 56 86 56 62 4 62",
    "Tik": "+l 14 12 54 38 80 88 22", "Çarpı": "+l 14 16 16 84 84;+l 14 84 16 16 84", "Artı": "+r 40 8 20 84 4;+r 8 40 84 20 4",
    "Konum": "+d M50 96 C30 66 16 52 16 36 C16 16 32 4 50 4 C68 4 84 16 84 36 C84 52 70 66 50 96 Z;-c 50 36 14",
    "Telefon": "+r 26 3 48 94 9;-r 32 13 36 66 1;-c 50 88 4",
    "Zarf": "+r 5 18 90 64 8;-l 5 12 27 50 56 88 27",
    "Ev": "+p 50 6 97 48 84 48 84 94 16 94 16 48 3 48;-r 40 60 20 35 0",
    "Saat": "+c 50 50 46;-c 50 50 37;+l 8 50 26 50 50 66 62",
    "Kişi": "+c 50 28 22;+d M10 94 C10 68 28 56 50 56 C72 56 90 68 90 94 Z",
    "Fotoğraf makinesi": "+r 4 24 92 62 10;+p 30 26 38 12 62 12 70 26;-c 50 55 21;+c 50 55 13",
    "Oynat": "+c 50 50 46;-p 40 28 74 50 40 72",
    "Nota": "+c 26 80 14;+c 76 70 14;+r 32 14 8 66 0;+r 82 6 8 64 0;+p 32 14 90 4 90 22 32 32",
    "Alışveriş çantası": "+c 50 30 21;-c 50 30 13;+r 14 32 72 62 8",
    "Fincan": "+c 72 54 17;-c 72 54 9;+r 12 32 60 46 14;+r 6 84 74 7 3",
    "Güneş": "+c 50 50 20;+l 8 50 5 50 17;+l 8 50 83 50 95;+l 8 5 50 17 50;+l 8 83 50 95 50;"
             "+l 8 18 18 27 27;+l 8 73 73 82 82;+l 8 82 18 73 27;+l 8 27 73 18 82",
    "Ay": "+c 46 50 44;-c 66 38 38",
    "Bulut": "+c 26 60 20;+c 50 44 26;+c 76 60 20;+r 26 54 50 26 0",
    "Şimşek": "+p 58 4 18 56 46 56 38 96 82 40 54 40",
    "Damla": "+d M50 4 C66 30 82 46 82 64 C82 83 67 96 50 96 C33 96 18 83 18 64 C18 46 34 30 50 4 Z",
    "Yaprak": "+d M12 88 C2 40 40 8 94 6 C94 62 60 98 12 88 Z;-l 4 4 96 66 34",
}


def _parca(tanim):
    tur, y = tanim[0], QPainterPath()
    if tur == "d":
        for ad, s in re.findall(r"([MLCZ])([^MLCZ]*)", tanim[1:]):
            n = [float(x) for x in s.split()]
            q = [QPointF(*n[i:i + 2]) for i in range(0, len(n), 2)]
            {"M": y.moveTo, "L": y.lineTo, "C": y.cubicTo, "Z": y.closeSubpath}[ad](*q)
        return y
    n = [float(x) for x in tanim[1:].split()]
    if tur == "c":
        y.addEllipse(QPointF(n[0], n[1]), n[2], n[2])
    elif tur == "r":
        y.addRoundedRect(QRectF(*n[:4]), n[4], n[4])
    elif tur in "sg":
        uc, yaricap = int(n[0]), n[1:]
        adet = uc * len(yaricap)
        q = [(yaricap[i % len(yaricap)], 2 * math.pi * i / adet) for i in range(adet)]
        y.addPolygon(QPolygonF([QPointF(50 + r * math.sin(a), 50 - r * math.cos(a)) for r, a in q]))
        y.closeSubpath()
    else:
        bas = 1 if tur == "l" else 0
        y.addPolygon(QPolygonF([QPointF(*n[i:i + 2]) for i in range(bas, len(n), 2)]))
        if tur == "p":
            y.closeSubpath()
        else:
            c = QPainterPathStroker()
            c.setWidth(n[0])
            c.setCapStyle(Qt.RoundCap)
            c.setJoinStyle(Qt.RoundJoin)
            y = c.createStroke(y).simplified()
    return y


def yol(ad):
    return tanimdan(IKONLAR[ad])


def tanimdan(tanim):
    sonuc = QPainterPath()
    for t in tanim.split(";"):
        p = _parca(t[1:])
        sonuc = sonuc.united(p) if t[0] == "+" else sonuc.subtracted(p)
    return sonuc


class IkonPenceresi(QDialog):
    def __init__(self, ebeveyn):
        super().__init__(ebeveyn)
        self.setWindowTitle("İkon ekle")
        self.resize(640, 520)
        self.liste = QListWidget()
        self.liste.setAccessibleName("İkonlar")
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setIconSize(QSize(48, 48))
        self.liste.setGridSize(QSize(98, 92))
        self.liste.setWordWrap(True)
        for ad in IKONLAR:
            p = QPixmap(96, 96)
            p.fill(Qt.transparent)
            c = QPainter(p)
            c.setRenderHint(QPainter.Antialiasing)
            c.scale(0.96, 0.96)
            c.fillPath(yol(ad), QColor(tema.YAZI))
            c.end()
            s = QIcon(p)
            s.addPixmap(p, QIcon.Selected)
            self.liste.addItem(QListWidgetItem(s, ad))
        self.liste.setCurrentRow(0)
        self.liste.itemDoubleClicked.connect(lambda _: self.accept())
        d = QVBoxLayout(self)
        d.addWidget(QLabel("Eklenen ikon şekildir: rengini, boyunu ve Kalem ile noktalarını değiştirebilirsin."))
        d.addWidget(self.liste)
        k = QDialogButtonBox()
        k.addButton("Ekle", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        d.addWidget(k)
