# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Belge tarama penceresi: fotoğrafların köşelerini gösterir, sonucu yanında çizer. Hesabı tarama.py'dedir."""
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                             QMessageBox, QPushButton, QVBoxLayout, QWidget)

import dosya
import islem
import tarama
import tema
from parcalar import KartCizer, qresim

KUCUK = 1200  # pencerede görünen kopyanın uzun kenarı


class KoseTuvali(QWidget):
    """Fotoğraf ve üstünde dört köşesi sürüklenen çerçeve."""
    degisti = pyqtSignal()
    birakildi = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(380, 460)
        self.setMouseTracking(True)
        self.setAccessibleName("Fotoğraf ve kâğıdın köşeleri")
        self.resim, self.q, self.tut = None, tarama.TAM, None

    def yaz(self, a, q):
        self.resim, self.q, self.tut = a is not None and QPixmap.fromImage(qresim(a)) or None, q, None
        self.update()

    def _yer(self):
        w, h = self.resim.width(), self.resim.height()
        k = min((self.width() - 28) / w, (self.height() - 28) / h)
        return QRectF((self.width() - w * k) / 2, (self.height() - h * k) / 2, w * k, h * k)

    def _ekranda(self):
        r = self._yer()
        return [QPointF(r.x() + x * r.width(), r.y() + y * r.height()) for x, y in self.q]

    def _yakin(self, p):
        L = [(p - n).manhattanLength() for n in self._ekranda()]
        i = int(np.argmin(L))
        return i if L[i] < 40 else None

    def mousePressEvent(self, e):
        if self.resim and e.button() == Qt.LeftButton:
            self.tut = self._yakin(e.localPos())
            self.update()

    def mouseMoveEvent(self, e):
        if not self.resim:
            return
        if self.tut is None:
            self.setCursor(Qt.ArrowCursor if self._yakin(e.localPos()) is None else Qt.CrossCursor)
            return
        r = self._yer()
        n = tuple(min(max(v, 0.0), 1.0) for v in ((e.localPos().x() - r.x()) / r.width(), (e.localPos().y() - r.y()) / r.height()))
        q = tuple(n if i == self.tut else v for i, v in enumerate(self.q))
        if _dis_bukey(q):  # köşeler birbirinin üstünden geçerse kâğıt ters döner
            self.q = q
            self.degisti.emit()
            self.update()

    def mouseReleaseEvent(self, _):
        if self.tut is not None:
            self.tut = None
            self.update()
            self.birakildi.emit()

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        if not self.resim:
            return
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r, L = self._yer(), self._ekranda()
        c.drawPixmap(r, self.resim, QRectF(self.resim.rect()))
        dis, ic = QPainterPath(), QPainterPath()
        dis.addRect(r)
        ic.addPolygon(QPolygonF([*L, L[0]]))
        c.fillPath(dis - ic, QColor(0, 0, 0, 110))
        c.setPen(QPen(QColor(tema.VURGU), 2))
        c.drawPolygon(QPolygonF(L))
        c.setBrush(QColor(tema.VURGU))
        c.setPen(QPen(Qt.white, 1.5))
        for n in L:
            c.drawEllipse(n, 7, 7)
        if self.tut is not None:  # sürüklenen köşenin büyütülmüşü, elin altında kalmasın diye karşı köşede
            n, boy = L[self.tut], 130
            x, y = self.q[self.tut][0] * self.resim.width(), self.q[self.tut][1] * self.resim.height()
            kutu = QRectF(8 if n.x() > self.width() / 2 else self.width() - boy - 8, 8, boy, boy)
            c.fillRect(kutu, Qt.black)
            c.save()
            c.setClipRect(kutu)
            c.drawPixmap(kutu, self.resim, QRectF(x - 30, y - 30, 60, 60))
            c.setPen(QPen(QColor(tema.VURGU), 1.5))
            for i in (self.tut - 1, (self.tut + 1) % 4):
                f = (L[i] - n) * 1000
                c.drawLine(kutu.center(), kutu.center() + f)
            c.restore()


def _dis_bukey(q):
    L = np.array(q)
    a, b = np.roll(L, -1, 0) - L, np.roll(L, -2, 0) - np.roll(L, -1, 0)
    return bool((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] > 1e-3).all())


class TaramaPenceresi(QDialog):
    def __init__(self, ebeveyn, yollar=()):
        super().__init__(ebeveyn)
        self.setWindowTitle("Belge tara")
        self.L, self.sakla = [], getattr(ebeveyn, "_ini", lambda *_: None)  # L: {"yol", "a" (küçük kopya), "q", "donus", "bulundu"}
        self.liste = QListWidget(objectName="maskeler")
        self.liste.setIconSize(QSize(64, 84))
        self.liste.setItemDelegate(KartCizer(self.liste))
        self.liste.setFixedWidth(120)
        self.liste.setAccessibleName("Fotoğraflar")
        self.liste.currentRowChanged.connect(self._sec)
        self.tuval, self.sonuc = KoseTuvali(), QLabel(alignment=Qt.AlignCenter)
        self.sonuc.setMinimumSize(330, 460)
        self.bekle = QTimer(self, singleShot=True, interval=60, timeout=self._sonuc_ciz)
        self.tuval.degisti.connect(self._tasindi)
        self.tuval.birakildi.connect(self._sonuc_ciz)
        self.kip, self.a4 = QComboBox(), QCheckBox("A4'e yakınsa tam A4 yap", checked=True)
        self.kip.setAccessibleName("Görünüş")
        for a, ad in tarama.KIPLER.items():
            self.kip.addItem(ad, a)
        self.kip.setCurrentIndex(max(0, self.kip.findData(self.sakla("tarama_kip"))))
        self.kip.currentIndexChanged.connect(self._sonuc_ciz)
        self.a4.toggled.connect(self._sonuc_ciz)
        self.durum = QLabel(objectName="ipucu", wordWrap=True)
        ust, d = QHBoxLayout(), QVBoxLayout(self)
        ust.setSpacing(14)
        sol = QVBoxLayout()
        sol.addWidget(self.liste, 1)
        s = QHBoxLayout()
        s.setSpacing(4)
        for r, ipucu, f in (("yeni", "Fotoğraf ekle", self.ekle_sor), ("yukari", "Öne al", lambda: self._tasi(-1)), ("asagi", "Arkaya al", lambda: self._tasi(1)), ("sil", "Listeden çıkar", self._cikar)):
            s.addWidget(self._dugme(r, "", ipucu, f))
        sol.addLayout(s)
        ust.addLayout(sol)
        for w in (self.tuval, self.sonuc):
            ust.addWidget(w, 1)
        d.addLayout(ust, 1)
        s = QHBoxLayout()
        self.dugmeler = [self._dugme("tara", " Köşeleri bul", "Kâğıdın köşelerini yeniden arar", self._bul), self._dugme("oncesi", " Bütün fotoğraf", "Kesmeden, fotoğrafın tamamını alır", lambda: self._kose(tarama.TAM)),
                         self._dugme("sola", "", "Sonucu sola döndür", lambda: self._don(-1)), self._dugme("saga", "", "Sonucu sağa döndür", lambda: self._don(1))]
        for b in self.dugmeler:
            s.addWidget(b)
        s.addSpacing(16)
        s.addWidget(QLabel("Görünüş"))
        s.addWidget(self.kip)
        s.addWidget(self.a4)
        s.addStretch(1)
        d.addLayout(s)
        s = QHBoxLayout()
        s.addWidget(self.durum, 1)
        k = QDialogButtonBox()
        self.tamam = k.addButton("PDF'e ekle", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self._bitir)
        k.rejected.connect(self.reject)
        s.addWidget(k)
        d.addLayout(s)
        self.resize(1080, 680)
        self.sayfalar = []
        self.finished.connect(self._birak)
        self.ekle(yollar)

    def _birak(self):
        self.L = []
        self.tuval.yaz(None, tarama.TAM)
        self.sonuc.clear()

    def _dugme(self, simge, ad, ipucu, f):
        b = QPushButton(tema.simge(simge), ad, autoDefault=False, toolTip=ipucu)
        b.setAccessibleName(ipucu)
        b.clicked.connect(lambda _: f())
        return b

    # --- fotoğraflar ---

    @staticmethod
    def _oku(yol):
        a = dosya.ac(yol)[0]
        return a if a.dtype == np.uint8 else (a >> 8).astype(np.uint8)  # RAW ve 16 bit TIFF

    def ekle_sor(self):
        tur = " ".join("*" + u for u in sorted(dosya.UZANTILAR))
        self.ekle(QFileDialog.getOpenFileNames(self, "Belgenin fotoğrafları", "", f"Resimler ({tur})")[0])

    def ekle(self, yollar):
        hatalar, ilk = [], len(self.L)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for y in map(Path, yollar):
                try:
                    a = islem.kucult(self._oku(y), KUCUK)
                except Exception as h:  # dosya kütüphanelerinin hata türleri çok çeşitli
                    hatalar.append(f"{y.name}: {h}")
                    continue
                q = tarama.kose_bul(a)
                self.L.append({"yol": y, "a": a, "q": q or tarama.TAM, "donus": 0, "bulundu": bool(q)})
                self.liste.blockSignals(True)
                self.liste.addItem(QListWidgetItem())
                self.liste.blockSignals(False)
                self._kucuk(len(self.L) - 1)
        finally:
            QApplication.restoreOverrideCursor()
        if hatalar:
            QMessageBox.warning(self, "Açılamadı", "\n".join(hatalar[:10]))
        if len(self.L) > ilk:
            self.liste.setCurrentRow(ilk)
        self._sec()

    def _kucuk(self, i):
        o = self.L[i]
        r = QPixmap.fromImage(qresim(self._tara(o, islem.kucult(o["a"], 300), 200))).scaled(64, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        simge = QIcon(r)
        simge.addPixmap(r, QIcon.Selected)
        self.liste.item(i).setIcon(simge)
        self.liste.item(i).setText(f"{i + 1}")

    def _simdi(self):
        i = self.liste.currentRow()
        return self.L[i] if 0 <= i < len(self.L) else None

    def _sec(self, *_):
        o = self._simdi()
        self.tuval.yaz(o and o["a"], o["q"] if o else tarama.TAM)
        for b in self.dugmeler:
            b.setEnabled(bool(o))
        self.tamam.setEnabled(bool(self.L))
        self.tamam.setText(f"{len(self.L)} sayfayı PDF'e ekle" if len(self.L) > 1 else "PDF'e ekle")
        self._sonuc_ciz()

    def _tasi(self, yon):
        i, j = self.liste.currentRow(), self.liste.currentRow() + yon
        if 0 <= i < len(self.L) and 0 <= j < len(self.L):
            self.L[i], self.L[j] = self.L[j], self.L[i]
            self._kucuk(i)
            self._kucuk(j)
            self.liste.setCurrentRow(j)

    def _cikar(self):
        i = self.liste.currentRow()
        if 0 <= i < len(self.L):
            del self.L[i]
            self.liste.blockSignals(True)
            self.liste.takeItem(i)
            self.liste.blockSignals(False)
            for j in range(i, len(self.L)):
                self.liste.item(j).setText(f"{j + 1}")
            self._sec()

    # --- köşeler ve sonuç ---

    def _tasindi(self):
        self._simdi().update(q=self.tuval.q, bulundu=True)
        self.bekle.start()

    def _kose(self, q, bulundu=True):
        self._simdi().update(q=q, bulundu=bulundu)
        self._sec()

    def _bul(self):
        q = tarama.kose_bul(self._simdi()["a"])
        self._kose(q or tarama.TAM, bool(q))

    def _don(self, yon):
        o = self._simdi()
        o["donus"] = (o["donus"] + yon) % 4
        self._sonuc_ciz()

    def _tara(self, o, a, uzun=tarama.UZUN):
        return tarama.tara(a, o["q"], self.kip.currentData(), o["donus"], self.a4.isChecked(), uzun)

    def _sonuc_ciz(self, *_):
        self.bekle.stop()
        o = self._simdi()
        if not o:
            self.sonuc.setText("Soldaki + ile belgenin fotoğrafını ekle")
            self.durum.setText("")
            return
        k = self.devicePixelRatioF()
        r = QPixmap.fromImage(qresim(self._tara(o, o["a"], 1000))).scaled(self.sonuc.size() * k, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        r.setDevicePixelRatio(k)
        self.sonuc.setPixmap(r)
        if self.tuval.tut is None:
            self._kucuk(self.liste.currentRow())
        self.durum.setText("Köşeler yanlışsa noktalardan tutup kâğıdın köşelerine sürükle." if o["bulundu"] else
                           "Kâğıdın köşeleri bulunamadı. Dört noktayı kâğıdın köşelerine sürükle.")

    def _bitir(self):
        """Sonuçlar fotoğrafların tam boyundan çıkar."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            yeni = [qresim(self._tara(o, self._oku(o["yol"]))) for o in self.L]
        except Exception as h:  # fotoğraf bu arada silinmiş olabilir
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Taranamadı", str(h))
            return
        QApplication.restoreOverrideCursor()
        self.sayfalar = yeni
        self.sakla("tarama_kip", self.kip.currentData())
        self.accept()
