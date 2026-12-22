# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraf kütüphanesi: eklenen klasörlerdeki bütün fotoğraflar tek yerde; ada, etikete ve yıldıza göre süzülür."""
import json
import os
from pathlib import Path

from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPixmap
from PyQt5.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPushButton, QVBoxLayout)

import dosya
import tema
from parcalar import Isci, qresim

EN_COK = 20000
YOL, YILDIZ, ETIKET, RESIM = (Qt.UserRole + i for i in range(4))


def duz(s):
    """Arama için: büyük küçük harf ve ı/i ayrımı kalkar."""
    return s.casefold().replace("\u0307", "").replace("ı", "i")


def tara(klasorler):
    """[(yol, yıldız, etiketler)]; alt klasörler dahil."""
    sonuc = {}
    for k in klasorler:
        for kok, altlar, adlar in os.walk(k):
            altlar[:] = sorted(a for a in altlar if not a.startswith((".", "$")))
            for ad in sorted(adlar, key=str.lower):
                y = Path(kok, ad)
                if y.suffix.lower() in dosya.UZANTILAR and y not in sonuc:
                    if len(sonuc) >= EN_COK:
                        return list(sonuc.values())
                    sonuc[y] = (y, *dosya.ozet_oku(y))
    return list(sonuc.values())


class Kutuphane(QDialog):
    ac = pyqtSignal(object)
    etiketlendi = pyqtSignal(dict)  # {yol: etiketler}

    def __init__(self, ebeveyn, kayit):
        super().__init__(ebeveyn, Qt.Window)
        self.setWindowTitle("Kütüphane - Tayf")
        self.resize(1000, 680)
        self.kayit = kayit
        try:
            v = json.loads(kayit.read_text(encoding="utf-8"))
            self.klasorler = [k for k in v["klasorler"] if isinstance(k, str)]
        except (OSError, ValueError, KeyError, TypeError):
            self.klasorler = []
        self.tarayici, self.kucuk = Isci(self, True), Isci(self, False)
        self.tarayici.bitti.connect(self._tarandi)
        self.tarayici.hata.connect(lambda _, m: self.bilgi.setText(f"Taranamadı: {m}"))
        self.kucuk.bitti.connect(self._resim_geldi)
        self.ogeler = {}
        self.ara = QLineEdit(placeholderText="Ada, klasöre ya da etikete göre ara", clearButtonEnabled=True)
        self.yildiz = QComboBox()
        self.yildiz.addItems(["Bütün yıldızlar"] + [f"{'★' * n} ve üstü" for n in range(1, 6)])
        self.klasor = QComboBox()
        self.klasor.setMinimumWidth(180)
        ekle, self.kaldir, self.etiket_d = QPushButton("Klasör ekle..."), QPushButton("Klasörü çıkar"), QPushButton("Etiketle...")
        self.kaldir.setToolTip("Yalnız kütüphaneden çıkarır; dosyalar yerinde kalır")
        ust = QHBoxLayout()
        for o, pay in ((self.ara, 1), (self.yildiz, 0), (self.klasor, 0), (ekle, 0), (self.kaldir, 0), (self.etiket_d, 0)):
            ust.addWidget(o, pay)
        self.liste = QListWidget()
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setSelectionMode(QListWidget.ExtendedSelection)
        self.liste.setUniformItemSizes(True)
        self.liste.setIconSize(QSize(150, 110))
        self.liste.setGridSize(QSize(170, 150))
        self.bilgi = QLabel(objectName="ipucu")
        d = QVBoxLayout(self)
        d.addLayout(ust)
        d.addWidget(self.liste, 1)
        d.addWidget(self.bilgi)
        bos = QPixmap(150, 110)
        bos.fill(QColor(tema.CUBUK))
        self.bos = QIcon(bos)
        self.bekle = QTimer(self, singleShot=True, interval=120, timeout=self._gorunenleri_ciz)
        self.liste.verticalScrollBar().valueChanged.connect(lambda _: self.bekle.start())
        self.ara.textChanged.connect(lambda _: self._suz())
        for k in (self.yildiz, self.klasor):
            k.currentIndexChanged.connect(lambda _: self._suz())
        self.liste.itemActivated.connect(lambda i: self.ac.emit(i.data(YOL)))
        self.liste.itemSelectionChanged.connect(lambda: self.etiket_d.setEnabled(bool(self.liste.selectedItems())))
        ekle.clicked.connect(self._klasor_sec)
        self.kaldir.clicked.connect(self._klasor_cikar)
        self.etiket_d.clicked.connect(self._etiket_sor)
        self.etiket_d.setEnabled(False)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)  # arama kutusunda Enter pencere açmasın

    def yenile(self):
        """Klasörleri yeniden tarar; dışarıda eklenen ya da silinen fotoğraflar da görünür."""
        secili = self.klasor.currentData()
        self.klasor.blockSignals(True)
        self.klasor.clear()
        self.klasor.addItem("Bütün klasörler", None)
        for k in self.klasorler:
            self.klasor.addItem(Path(k).name or k, k)
        self.klasor.setCurrentIndex(max(0, self.klasor.findData(secili)))
        self.klasor.blockSignals(False)
        self.bilgi.setText("Taranıyor..." if self.klasorler else "Klasör ekle'ye basıp fotoğraflarının durduğu klasörü seç.")
        klasorler = list(self.klasorler)
        self.tarayici.ekle("", lambda: tara(klasorler))

    def _kaydet(self):
        dosya.json_yaz(self.kayit, {"klasorler": self.klasorler})
        self.yenile()

    def _klasor_sec(self):
        yol = QFileDialog.getExistingDirectory(self, "Kütüphaneye klasör ekle")
        if yol:
            self.klasor_ekle(yol)

    def klasor_ekle(self, yol):
        yol = str(Path(yol))
        if yol not in self.klasorler:
            self.klasorler.append(yol)
            self._kaydet()

    def _klasor_cikar(self):
        k = self.klasor.currentData()
        if k is None:
            self.bilgi.setText("Önce soldaki listeden çıkarılacak klasörü seç.")
            return
        self.klasorler.remove(k)
        self._kaydet()

    def _tarandi(self, _, sonuc):
        self.kucuk.bosalt()
        eski, self.ogeler = {y: o.icon() for y, o in self.ogeler.items() if o.data(RESIM)}, {}
        self.liste.clear()
        for y, yildiz, etiket in sonuc:
            o = QListWidgetItem(eski.get(y, self.bos), "")
            o.setData(YOL, y)
            o.setData(RESIM, y in eski)
            self._yaz(o, yildiz, etiket)
            self.liste.addItem(o)
            self.ogeler[y] = o
        self._suz()
        if len(sonuc) >= EN_COK:
            self.bilgi.setText(f"İlk {EN_COK} fotoğraf gösteriliyor; daha dar bir klasör ekle.")

    @staticmethod
    def _yaz(o, yildiz, etiket):
        y = o.data(YOL)
        o.setData(YILDIZ, yildiz)
        o.setData(ETIKET, etiket)
        o.setText("★" * yildiz + " " * bool(yildiz) + y.name)
        o.setToolTip(f"{y}" + (f"\nEtiketler: {', '.join(etiket)}" if etiket else ""))

    def _suz(self):
        sozler, en_az, klasor, n = duz(self.ara.text()).split(), self.yildiz.currentIndex(), self.klasor.currentData(), 0
        for y, o in self.ogeler.items():
            metin = duz(" ".join([y.name, y.parent.name, *o.data(ETIKET)]))
            uygun = o.data(YILDIZ) >= en_az and all(s in metin for s in sozler) and (klasor is None or Path(klasor) in y.parents)
            o.setHidden(not uygun)
            if not uygun:
                o.setSelected(False)  # görünmeyen fotoğraf etiketlenmesin
            n += uygun
        if self.klasorler:
            self.bilgi.setText(f"{n} / {len(self.ogeler)} fotoğraf · Çift tıkla: aç · Ctrl ya da Shift ile birkaçını seçip etiketle")
        self.bekle.start()

    def _gorunenleri_ciz(self):
        """Küçük resimler yalnız ekrana gelince üretilir."""
        self.kucuk.bosalt()
        alan = self.liste.viewport().rect()
        for y, o in self.ogeler.items():
            if not o.isHidden() and not o.data(RESIM) and alan.intersects(self.liste.visualItemRect(o)):
                self.kucuk.ekle(y, lambda y=y: qresim(dosya.kucuk_resim(y)))

    def _resim_geldi(self, yol, resim):
        o = self.ogeler.get(yol)
        if o:
            o.setIcon(QIcon(QPixmap.fromImage(resim)))
            o.setData(RESIM, True)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.bekle.start()

    def _etiket_sor(self):
        secili = self.liste.selectedItems()
        ortak = [e for e in secili[0].data(ETIKET) if all(e in o.data(ETIKET) for o in secili)]
        metin, tamam = QInputDialog.getText(self, "Etiketle", f"{len(secili)} fotoğraf. Etiketleri virgülle ayır:", text=", ".join(ortak))
        if tamam:
            self.etiketle(secili, ortak, [e.strip() for e in metin.split(",") if e.strip()])

    def etiketle(self, secili, ortak, yeni):
        """Seçililerin ortak etiketlerini yenisiyle değiştirir; yalnız birinde olan etikete dokunmaz."""
        sonuc = {}
        for o in secili:
            etiket = list(dict.fromkeys([e for e in o.data(ETIKET) if e not in ortak] + yeni))
            sonuc[o.data(YOL)] = etiket
            self._yaz(o, o.data(YILDIZ), etiket)
        self.etiketlendi.emit(sonuc)
        self._suz()

    def kapat(self):
        self.kucuk.bosalt()
        self.tarayici.kapat()
        self.kucuk.kapat()
