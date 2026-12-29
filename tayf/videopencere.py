# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün küçük pencereleri."""
import threading
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout

import dil
import tema
import videodosya
import videoses
from parcalar import Isci


class KayipDosyalar(QDialog):
    """Yeri değişen dosyaları klasörde topluca arar ya da tek tek gösterilir. bulunan: {eski yol: yeni yol}."""
    ilerledi = pyqtSignal(str)

    def __init__(self, ebeveyn, p, klasor):
        super().__init__(ebeveyn)
        self.p, self.klasor, self.bulunan, self.durduran = p, str(klasor), {}, None
        self.setWindowTitle("Kayıp dosyalar")
        self.resize(620, 380)
        d = QVBoxLayout(self)
        o = QLabel("Bu dosyalar taşınmış, silinmiş ya da adları değişmiş. Durdukları klasörü seçersen hepsi birden aranır.")
        o.setWordWrap(True)
        self.liste = QTreeWidget()
        self.liste.setRootIsDecorated(False)
        self.liste.setHeaderLabels(["Dosya", "Durum"])
        self.liste.setColumnWidth(0, 260)
        for y in videodosya.eksikler(p):
            s = QTreeWidgetItem([Path(y).name, ""])
            s.setData(0, Qt.UserRole, y)
            s.setToolTip(0, f"Eski yeri: {y}")
            self.liste.addTopLevelItem(s)
        self.liste.itemSelectionChanged.connect(self._goster)
        self.liste.itemDoubleClicked.connect(lambda *_: self.birini_sor())
        self.bilgi = QLabel(objectName="ipucu")
        s = QHBoxLayout()
        self.ara_d, self.sec_d, self.tamam = QPushButton(tema.simge("klasor"), " Klasörde ara..."), QPushButton("Seçileni göster..."), QPushButton("Bağla", objectName="ana")
        kapat = QPushButton("Şimdi değil")
        for b, islev in ((self.ara_d, self.klasor_sor), (self.sec_d, self.birini_sor), (kapat, self.reject), (self.tamam, self.accept)):
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, f=islev: f())
        s.addWidget(self.ara_d)
        s.addWidget(self.sec_d)
        s.addStretch(1)
        s.addWidget(kapat)
        s.addWidget(self.tamam)
        for w in (o, self.liste, self.bilgi):
            d.addWidget(w)
        d.addLayout(s)
        self.isci = Isci(self, False)
        self.isci.bitti.connect(self._arandi)
        self.isci.hata.connect(lambda _, m: self._arandi(None, {}, m))
        self.ilerledi.connect(lambda k: self.bilgi.setText(self.bilgi.fontMetrics().elidedText(dil.c(f"Aranıyor: {k}"), Qt.ElideMiddle, self.width() - 40)))
        self._goster()

    def _goster(self):
        n = self.liste.topLevelItemCount()
        for i in range(n):
            s = self.liste.topLevelItem(i)
            yeni = self.bulunan.get(s.data(0, Qt.UserRole))
            s.setText(1, str(Path(yeni).parent) if yeni else "Bulunamadı")
            s.setIcon(0, tema.simge("video" if yeni else "uyari"))
        self.sec_d.setEnabled(bool(self.liste.selectedItems()) and not self.durduran)
        self.ara_d.setText(" Durdur" if self.durduran else " Klasörde ara...")
        self.tamam.setEnabled(bool(self.bulunan) and not self.durduran)
        if not self.durduran:
            self.bilgi.setText(f"{n} dosyadan {len(self.bulunan)} tanesi bulundu.")

    def klasor_sor(self):
        if self.durduran:
            self.durduran.set()
            return
        klasor = QFileDialog.getExistingDirectory(self, "Dosyaların durduğu klasör", self.klasor)
        if klasor:
            self.klasorde_ara(klasor)

    def klasorde_ara(self, klasor):
        self.klasor, self.durduran = klasor, threading.Event()
        kalan, dur = [y for y in videodosya.eksikler(self.p) if y not in self.bulunan], self.durduran.is_set
        self.isci.ekle(None, lambda: videodosya.ara(klasor, self.p, kalan, dur, self.ilerledi.emit))
        self._goster()

    def _arandi(self, _, x, hata=""):
        self.durduran = None
        self.bulunan.update(x)
        self._goster()
        if hata or not x:
            self.bilgi.setText(hata or "Bu klasörde eksik dosyalardan biri yok. Başka bir klasör dene; adı değiştiyse seçip kendin göster.")

    def birini_sor(self):
        L = self.liste.selectedItems()
        if L and not self.durduran:
            yol, _ = QFileDialog.getOpenFileName(self, f"{L[0].text(0)} nerede?", self.klasor)
            if yol:
                self.goster(L[0].data(0, Qt.UserRole), yol)

    def goster(self, eski, yol):
        """Kullanıcının gösterdiği dosya; adı başka olabilir. Aynı klasördeki öbür eksikler de alınır."""
        if neden := videodosya.uyar_mi(yol, self.p["medya"][eski]):
            if QMessageBox.question(self, "Emin misin?", f"{Path(yol).name}: {neden}. Yine de kullanılsın mı?") != QMessageBox.Yes:
                return
        self.klasor = str(Path(yol).parent)
        self.bulunan[eski] = str(Path(yol))
        for y in videodosya.eksikler(self.p):
            f = Path(yol).parent / videodosya.adi(y)
            if y not in self.bulunan and f.is_file() and not videodosya.uyar_mi(f, self.p["medya"][y]):
                self.bulunan[y] = str(f)
        self._goster()

    def done(self, r):
        if self.durduran:
            self.durduran.set()
        self.isci.kapat()
        super().done(r)


class SesYuksekligi(QDialog):
    """Ölçülen ses yüksekliğini gösterir, getirilecek düzeyi sorar. hedef: LUFS ya da ayar kaldırılacaksa None."""

    def __init__(self, ebeveyn, yukseklik, tepe, duzey):
        super().__init__(ebeveyn)
        self.setWindowTitle("Ses yüksekliği")
        self.hedef = None
        d = QVBoxLayout(self)
        d.setSpacing(10)
        o = QLabel(f"Ortalama yükseklik: <b>{yukseklik:.1f} LUFS</b><br>En yüksek tepe: <b>{tepe:.1f} dB</b>")
        o.setTextFormat(Qt.RichText)
        self.fikir = QLabel(objectName="ipucu")
        self.fikir.setWordWrap(True)
        self.hedef_k = QComboBox()
        self.hedef_k.setAccessibleName("Getirilecek düzey")
        for h, ad in videoses.HEDEFLER.items():
            self.hedef_k.addItem(ad, h)
        self.hedef_k.currentIndexChanged.connect(lambda _: self._goster(yukseklik))
        s = QHBoxLayout()
        kaldir, kapat, tamam = QPushButton("Ayarı kaldır"), QPushButton("Kapat"), QPushButton("Bu düzeye getir", objectName="ana")
        kaldir.setVisible(bool(duzey))
        kaldir.setToolTip(f"Şu an bütün ses {duzey:+.1f} dB değiştiriliyor")
        kaldir.clicked.connect(self.accept)
        kapat.clicked.connect(self.reject)
        tamam.clicked.connect(self._tamam)
        tamam.setDefault(True)
        s.addWidget(kaldir)
        s.addStretch(1)
        s.addWidget(kapat)
        s.addWidget(tamam)
        for w in (o, self.hedef_k, self.fikir):
            d.addWidget(w)
        d.addLayout(s)
        self.setMinimumWidth(420)
        self._goster(yukseklik)

    def _goster(self, y):
        f = self.hedef_k.currentData() - y
        self.fikir.setText("Ses zaten bu düzeyde." if abs(f) < 0.5 else f"Bütün ses yaklaşık {abs(f):.0f} dB {'yükselecek; ani yüksek yerler bozulmadan bastırılır' if f > 0 else 'kısılacak'}.")

    def _tamam(self):
        self.hedef = self.hedef_k.currentData()
        self.accept()
