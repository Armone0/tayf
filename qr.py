# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""QR kod: içeriğini de taşıyan tek renkli şekil katmanı ve içerik penceresi. Çizim ve Sayfa kullanır."""
import re

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, QRect
from PyQt5.QtGui import QColor, QPainterPath, QRegion, QTransform
from PyQt5.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QStackedWidget,
                             QVBoxLayout, QWidget)

from katman import sekil_katmani, vektor_katmani, yoldan

EN_COK = 800  # bayt; daha uzunu basılınca kareler telefonun okuyamayacağı kadar küçülür


def _kareler(metin):
    if not metin.strip():
        raise ValueError("QR kodun içeriği boş.")
    if len(metin.encode("utf-8")) > EN_COK:
        raise ValueError(f"QR kodun içeriği çok uzun; en çok {EN_COK} bayt olur (Türkçe harfler iki bayt sayılır).")
    seviyeler = cv2.QRCodeEncoder_CORRECT_LEVEL_M, cv2.QRCodeEncoder_CORRECT_LEVEL_L, cv2.QRCodeEncoder_CORRECT_LEVEL_Q
    for seviye in seviyeler:
        p = cv2.QRCodeEncoder_Params()
        p.correction_level = seviye
        try:
            m = cv2.QRCodeEncoder_create(p).encode(metin)
        except cv2.error:
            continue
        dolu = np.argwhere(m == 0)
        m = m[dolu[:, 0].min():dolu[:, 0].max() + 1, dolu[:, 1].min():dolu[:, 1].max() + 1]
        for kat in (6, 4, 9):  # OpenCV arada okunmayan kod üretebiliyor: geri okunmayan kod verilmez
            b = cv2.resize(cv2.copyMakeBorder(m, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255), None, fx=kat, fy=kat, interpolation=cv2.INTER_NEAREST)
            if cv2.QRCodeDetector().detectAndDecode(b)[0] == metin:
                return m == 0
    raise ValueError("Bu içerikten okunur bir QR kod üretilemedi. Metni biraz değiştirip yeniden dene.")


def _yollar(metin, x, y, w, h):
    m, bolge = _kareler(metin), QRegion()
    for j, satir in enumerate(m):
        for i in np.flatnonzero(satir):
            bolge += QRect(int(i), j, 1, 1)
    yol = QPainterPath()
    yol.addRegion(bolge)
    yollar = yoldan(QTransform().translate(x, y).scale(w / m.shape[1], h / m.shape[0]).map(yol.simplified()))  # birleşik kenar: kareler arasında ince çizgi kalmaz
    for t in yollar:
        t["kapali"] = True
    return yollar


def katmanlar(metin, x, y, boy, renk="#000000", zemin="#ffffff", grup=1):
    """[beyaz zemin, kod], aynı grupta. x, y, boy zeminindir: telefon, çevresinde 4 karelik boşluk ister."""
    n = _kareler(metin).shape[0]
    pay = boy * 4 / (n + 8)
    k = vektor_katmani("QR kod", _yollar(metin, x + pay, y + pay, boy - 2 * pay, boy - 2 * pay), renk, None, 1)
    k.vektor["qr"] = metin
    z = sekil_katmani("QR zemini", "dikdortgen", QPointF(x, y), QPointF(x + boy, y + boy), 1, True, QColor(zemin))
    z.grup = k.grup = grup
    return [z, k]


def yaz(k, metin):
    """Var olan kodun içeriğini değiştirir; yeri, boyu ve rengi kalır."""
    v = k.vektor
    k.vektor = {**v, "yollar": _yollar(metin, 1, 1, v["w"] - 2, v["h"] - 2), "qr": metin}  # 1: oturt'un bıraktığı pay
    k.degisti()


def _wifi(ad, sifre):
    ad, sifre = (re.sub(r'([\\;,:"])', r"\\\1", s) for s in (ad, sifre))
    return ad and f"WIFI:T:{'WPA' if sifre else 'nopass'};S:{ad};{f'P:{sifre};' if sifre else ''};"


def _kisi(ad, telefon, eposta, site):
    s = [re.sub(r"([\\;,])", r"\\\1", x) for x in (ad, telefon, eposta, site)]
    return ad and "\n".join(["BEGIN:VCARD", "VERSION:3.0", f"N:{s[0]};;;;", f"FN:{s[0]}",
                             *(f"{a}:{v}" for a, v in zip(("TEL", "EMAIL", "URL"), s[1:]) if v), "END:VCARD"])


TURLER = {"Bağlantı ya da yazı": (("İçerik",), str), "Wi-Fi ağı": (("Ağ adı", "Şifre"), _wifi),
          "Kişi kartı": (("Ad soyad", "Telefon", "E-posta", "Web sitesi"), _kisi)}


class QrPenceresi(QDialog):
    def __init__(self, ebeveyn, metin=""):
        super().__init__(ebeveyn)
        self.setWindowTitle("QR kod")
        self.setMinimumWidth(420)
        self.tur, self.yigin, self.alanlar = QComboBox(), QStackedWidget(), []
        self.tur.setAccessibleName("QR kodun türü")
        for ad, (alanlar, _) in TURLER.items():
            self.tur.addItem(ad)
            s, L = QWidget(), []
            f = QFormLayout(s)
            for a in alanlar:
                L.append(QPlainTextEdit(metin) if a == "İçerik" else QLineEdit())
                f.addRow(a, L[-1])
            self.alanlar.append(L)
            self.yigin.addWidget(s)
        self.alanlar[0][0].setTabChangesFocus(True)
        self.tur.currentIndexChanged.connect(self.yigin.setCurrentIndex)
        d = QVBoxLayout(self)
        d.addWidget(self.tur)
        d.addWidget(self.yigin)
        d.addWidget(QLabel("Listeden üretirken {Link} gibi bir sütun adı yazarsan herkesin kodu ayrı olur. Basmadan önce telefonunla dene.", wordWrap=True))
        k = QDialogButtonBox()
        k.addButton("Tamam", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self._bitir)
        k.rejected.connect(self.reject)
        d.addWidget(k)

    def deger(self):
        i = self.tur.currentIndex()
        return list(TURLER.values())[i][1](*((o.toPlainText() if isinstance(o, QPlainTextEdit) else o.text()).strip() for o in self.alanlar[i]))

    def _bitir(self):
        try:
            _kareler(self.deger())
        except ValueError as h:
            QMessageBox.warning(self, "QR kod", str(h))
        else:
            self.accept()
