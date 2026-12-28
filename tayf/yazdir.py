# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yazdırma: kâğıda yerleştirmenin hesabı ve bütün modüllerin ortak penceresi. Sayfalar önizlemeyle aynı yoldan üretilir."""
import math
import subprocess
import sys

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPen
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo
from PyQt5.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QMessageBox, QProgressDialog, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from parcalar import aralik_oku

DPI = 360  # kâğıda bundan sık resim gönderilmez: gözle görülmez, yazıcının sırasını şişirir
ARA = 4.0  # bir kâğıttaki sayfaların arası, mm
BOYLAR = (("Kâğıda sığdır", "sigdir"), ("Kâğıdı doldur (kenarı kesilir)", "doldur"), ("Gerçek boyu", "gercek"), ("Eni ben vereyim", "en"))
KACLI = (("1 sayfa", 1), ("2 sayfa", 2), ("4 sayfa", 4), ("9 sayfa", 9), ("Kitapçık (ortadan katlanır)", 0))
YUZLER = (("Hepsi", 0), ("Yalnız ön yüzler", 1), ("Yalnız arka yüzler", 2))


def dagit(siralar, kac):
    """Kâğıdın yüzlerine düşen sayfalar; None boş yer. kac 0: ortadan katlanınca sırası doğru gelen kitapçık."""
    if kac:
        return [[*siralar[i:i + kac], *[None] * (kac - len(siralar[i:i + kac]))] for i in range(0, len(siralar), kac)]
    L = [*siralar, *[None] * (-len(siralar) % 4)]
    n = len(L)
    return [[L[n - 1 - i], L[i]] if i % 2 == 0 else [L[i], L[n - 1 - i]] for i in range(n // 2)]


def gozler(alan, kac):
    """alan (mm) içindeki sayfa yerleri, soldan sağa. Kitapçıkta iki yarı; arası katlama yeridir."""
    kac = kac or 2
    if kac == 1:
        return [alan]
    sutun, satir = (2, 1) if kac == 2 and alan.width() >= alan.height() else (1, 2) if kac == 2 else (round(math.sqrt(kac)),) * 2
    w, h = (alan.width() - ARA * (sutun - 1)) / sutun, (alan.height() - ARA * (satir - 1)) / satir
    return [QRectF(alan.x() + s * (w + ARA), alan.y() + r * (h + ARA), w, h) for r in range(satir) for s in range(sutun)]


def yer(goz, w, h, boy, en=0.0):
    """w x h mm'lik sayfanın gözde kaplayacağı dikdörtgen, ortalı; gözden taşan kısmı basılmaz."""
    k = {"sigdir": min(goz.width() / w, goz.height() / h), "doldur": max(goz.width() / w, goz.height() / h), "gercek": 1, "en": en / w}[boy]
    r = QRectF(0, 0, w * k, h * k)
    r.moveCenter(goz.center())
    return r


def yatay_mi(w, h, kac):
    """Sayfanın kâğıda en büyük sığdığı yön."""
    dik, yat = QRectF(0, 0, 210, 297), QRectF(0, 0, 297, 210)
    if kac == 0:
        return True
    a, b = (yer(gozler(k, kac)[0], w, h, "sigdir").width() for k in (dik, yat))
    return b > a * 1.001


def yuz_ciz(c, yuz, gozleri, resim, olcu, boy, en, sik):
    """Kâğıdın bir yüzü; c'nin birimi mm. resim(i) -> QImage, olcu(im) -> mm boyu, sik: yazıcının nokta sıklığı."""
    c.setRenderHint(QPainter.SmoothPixmapTransform)
    for i, goz in zip(yuz, gozleri):
        if i is None:
            continue
        im = resim(i)
        r = yer(goz, *olcu(im), boy, en)
        k = r.width() / 25.4 * min(sik, DPI) / im.width()
        if k < 1:
            im = im.scaled(max(1, round(im.width() * k)), max(1, round(im.height() * k)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        c.save()
        c.setClipRect(goz)
        c.drawImage(r, im)
        c.restore()


class Kagit(QWidget):
    """Basılacak yüzün küçük görünüşü."""

    def __init__(self, pencere):
        super().__init__()
        self.p = pencere
        self.setMinimumSize(380, 420)

    def paintEvent(self, _):
        c, p = QPainter(self), self.p
        c.setRenderHint(QPainter.Antialiasing)
        kagit, alan = p.kagit_mm()
        k = min((self.width() - 24) / kagit.width(), (self.height() - 24) / kagit.height())
        c.translate((self.width() - kagit.width() * k) / 2, (self.height() - kagit.height() * k) / 2)
        c.scale(k, k)
        c.fillRect(kagit, Qt.white)
        yuzler = p.yuzler()
        if yuzler:
            c.save()
            yuz_ciz(c, yuzler[p.no], gozler(alan, p.kac.currentData()), p.gorunen, p.olcu, *p.boy(), 1e9)
            c.restore()
        c.setPen(QPen(QColor("#b0b0b0"), 1 / k, Qt.DashLine))  # yazıcının basabildiği alan
        c.drawRect(alan)
        if p.kac.currentData() == 0:
            c.drawLine(QPointF(kagit.center().x(), 0), QPointF(kagit.center().x(), kagit.height()))


class YazdirPenceresi(QDialog):
    def __init__(self, ebeveyn, ad, ciz, adet=1, no=0, dpi=None, yazici=None):
        """Onizleme ile aynı bilgiler: ciz(sıra) -> tam boy QImage. yazici: denemede kullanılacak QPrinter."""
        super().__init__(ebeveyn)
        self.setWindowTitle(f"Yazdır - {ad}")
        self.ad, self.ciz, self.adet, self.ilk, self.dpi, self.no, self._yazici, self._kucukler = ad, ciz, adet, no, dpi, 0, yazici, {}
        self.sakla = getattr(ebeveyn, "_ini", lambda *_: None)
        eski = self.sakla("yazdir")
        eski = eski if isinstance(eski, dict) else {}
        self.adi, self.kagit, self.yon, self.boylar, self.kac, self.yuz, self.renk, self.cift = (QComboBox() for _ in range(8))
        f = QFormLayout()
        f.setVerticalSpacing(8)
        for x in QPrinterInfo.availablePrinterNames():
            self.adi.addItem(x)
        self.adi.setMinimumWidth(250)
        i = self.adi.findText(str(eski.get("yazici", "")))
        self.adi.setCurrentIndex(i if i >= 0 else max(0, self.adi.findText(QPrinterInfo.defaultPrinterName())))
        s = QHBoxLayout()
        s.addWidget(self.adi, 1)
        if sys.platform == "win32":
            b = QPushButton("Ayarları...", autoDefault=False)
            b.setToolTip("Yazıcının kendi penceresi: kâğıt türü, baskı kalitesi, tepsi")
            b.clicked.connect(self._tercihler)
            s.addWidget(b)
        f.addRow("Yazıcı", s)
        self.kopya = QSpinBox(minimum=1, maximum=999)
        f.addRow("Kopya", self.kopya)
        self.hangi, self.aralik = QComboBox(), QLineEdit(placeholderText="örnek: 1-3, 5")
        if adet > 1:
            self.hangi.addItems([f"Hepsi ({adet})", f"Açık olan ({no + 1})", "Yazdıklarım"])
            f.addRow("Sayfalar", self.hangi)
            f.addRow("", self.aralik)
        f.addRow("Kâğıt", self.kagit)
        for x in (("Kendisi seçsin", None), ("Dikey", False), ("Yatay", True)):
            self.yon.addItem(*x)
        f.addRow("Yön", self.yon)
        for x in BOYLAR:
            if dpi or x[1] != "gercek":
                self.boylar.addItem(*x)
        f.addRow("Boyu", self.boylar)
        self.en = QDoubleSpinBox(minimum=1, maximum=200, value=15, decimals=1, singleStep=0.5, suffix=" cm")
        f.addRow("Eni", self.en)
        self.en_ad = f.labelForField(self.en)
        for x in KACLI[:None if adet > 1 else 1]:
            self.kac.addItem(*x)
        for x in YUZLER:
            self.yuz.addItem(*x)
        self.yuz.setToolTip("Yazıcın çift tarafı kendisi basmıyorsa önce ön yüzleri bas, kâğıtları çevirip yeniden koy, sonra arka yüzleri bas")
        for x in (("Kapalı", QPrinter.DuplexNone), ("Uzun kenardan çevir", QPrinter.DuplexLongSide), ("Kısa kenardan çevir", QPrinter.DuplexShortSide)):
            self.cift.addItem(*x)
        if adet > 1:
            f.addRow("Her yüzde", self.kac)
            f.addRow("Çift taraflı", self.cift)
            f.addRow("Yüzler", self.yuz)
        for x in (("Renkli", QPrinter.Color), ("Siyah beyaz", QPrinter.GrayScale)):
            self.renk.addItem(*x)
        f.addRow("Renk", self.renk)
        self.boylar.setCurrentIndex(max(0, self.boylar.findData(eski.get("boy"))))
        self.renk.setCurrentIndex(max(0, self.renk.findData(eski.get("renk"))))
        self.durum = QLabel(wordWrap=True)
        self.durum.setMinimumHeight(48)
        self.gorunus, self.sayac = Kagit(self), QLabel(alignment=Qt.AlignCenter)
        sag = QVBoxLayout()
        sag.addLayout(f)
        sag.addWidget(self.durum)
        sag.addStretch(1)
        k = QDialogButtonBox()
        self.tamam = k.addButton("Yazdır", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self._yazdir)
        k.rejected.connect(self.reject)
        sag.addWidget(k)
        sol, s = QVBoxLayout(), QHBoxLayout()
        sol.addWidget(self.gorunus, 1)
        self.oklar = []
        for yon, ipucu in ((-1, "Önceki yüz"), (1, "Sonraki yüz")):
            b = QPushButton("‹" if yon < 0 else "›", autoDefault=False, toolTip=ipucu)
            b.setAccessibleName(ipucu)
            b.setFixedWidth(40)
            b.clicked.connect(lambda _, y=yon: self._cevir(y))
            self.oklar.append(b)
        s.addStretch(1)
        s.addWidget(self.oklar[0])
        s.addWidget(self.sayac)
        s.addWidget(self.oklar[1])
        s.addStretch(1)
        sol.addLayout(s)
        d = QHBoxLayout(self)
        d.setSpacing(18)
        d.addLayout(sol, 1)
        d.addLayout(sag)
        self._yazici_secildi(eski.get("kagit"))
        self.adi.currentIndexChanged.connect(lambda _: self._yazici_secildi(self.kagit.currentText()))
        for o in (self.kagit, self.yon, self.boylar, self.kac, self.yuz, self.hangi, self.renk):
            o.currentIndexChanged.connect(self._goster)
        self.kac.currentIndexChanged.connect(self._kitapcik)
        self.aralik.textEdited.connect(lambda _: self.hangi.setCurrentIndex(2) or self._goster())
        self.en.valueChanged.connect(self._goster)
        self.finished.connect(self._birak)
        self._goster()

    def _birak(self):
        """Pencere sahibi kapanana dek yaşar; resimler bellekte kalmasın."""
        self.ciz = None
        self._kucukler = {}

    # --- yazıcı ---

    def _bilgi(self):
        return QPrinterInfo.printerInfo(self.adi.currentText())

    def _tercihler(self):
        """Windows'un yazıcı tercihleri; orada seçilen kâğıt türü ve kalite bu yazıcının bütün işlerinde geçerli olur."""
        if self.adi.currentText():
            subprocess.Popen(["rundll32.exe", "printui.dll,PrintUIEntry", "/e", "/n", self.adi.currentText()])

    def _yazici_secildi(self, kagit=None):
        bilgi, self.var = self._bilgi(), self.adi.count() > 0 or self._yazici is not None
        boylar = [b for b in bilgi.supportedPageSizes() if b.isValid()] or [QPageSize(x) for x in (QPageSize.A4, QPageSize.A5, QPageSize.A3)]
        self.kagit.blockSignals(True)
        self.kagit.clear()
        for b in boylar:
            self.kagit.addItem(b.name(), b)
        i = self.kagit.findText(kagit or "")
        if i < 0:
            istenen = bilgi.defaultPageSize() if bilgi.defaultPageSize().isValid() else QPageSize(QPageSize.A4)
            i = next((n for n, b in enumerate(boylar) if b.isEquivalentTo(istenen)), 0)
        self.kagit.setCurrentIndex(i)
        self.kagit.blockSignals(False)
        self.cift.setEnabled(any(x in bilgi.supportedDuplexModes() for x in (QPrinter.DuplexLongSide, QPrinter.DuplexShortSide)))
        self._goster()

    def _kitapcik(self):
        if self.cift.isEnabled() and self.kac.currentData() == 0:
            self.cift.setCurrentIndex(2)

    def _kur(self):
        """Seçilenlere göre ayarlanmış yazıcı."""
        y = self._yazici
        if y is None:
            y = QPrinter(self._bilgi(), QPrinter.HighResolution)
        y.setDocName(self.ad)
        y.setPageSize(self.kagit.currentData())
        y.setPageOrientation(QPageLayout.Landscape if self.yatay() else QPageLayout.Portrait)
        y.setFullPage(True)
        y.setColorMode(self.renk.currentData())
        if self.cift.isEnabled():
            y.setDuplex(self.cift.currentData())
        y.setCopyCount(self.kopya.value())
        y.setCollateCopies(True)
        return y

    # --- yerleşim ---

    def kucuk(self, i):
        """Pencerede görünen küçük resim."""
        if i not in self._kucukler:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                im = self.ciz(i)
            finally:
                QApplication.restoreOverrideCursor()
            if len(self._kucukler) > 40:
                self._kucukler.clear()
            r = im.scaled(900, 900, Qt.KeepAspectRatio, Qt.SmoothTransformation) if max(im.width(), im.height()) > 900 else QImage(im)
            r.setText("boy", f"{im.width()} {im.height()}")
            self._kucukler[i] = r
        return self._kucukler[i]

    def gorunen(self, i):
        im = self.kucuk(i)
        r = self._kagitlik(im, self.renk.currentData() == QPrinter.GrayScale)
        r.setText("boy", im.text("boy"))
        return r

    def olcu(self, im):
        """Sayfanın mm boyu; dpi bilinmiyorsa yalnız oranı doğrudur."""
        w, h = map(int, im.text("boy").split()) if im.text("boy") else (im.width(), im.height())
        return w / (self.dpi or 96) * 25.4, h / (self.dpi or 96) * 25.4

    def boy(self):
        return self.boylar.currentData(), self.en.value() * 10

    def yatay(self):
        if self.yon.currentData() is not None:
            return self.yon.currentData()
        try:
            return yatay_mi(*self.olcu(self.kucuk(self.siralar()[0])), self.kac.currentData())
        except ValueError:
            return False

    def siralar(self):
        i = self.hangi.currentIndex()
        return list(range(self.adet)) if i <= 0 else [self.ilk] if i == 1 else aralik_oku(self.aralik.text(), self.adet)

    def yuzler(self):
        """Basılacak yüzler; aralık yanlış yazıldıysa boş."""
        try:
            L = dagit(self.siralar(), self.kac.currentData())
        except ValueError:
            return []
        y = self.yuz.currentData()
        return L[y - 1::2] if y else L

    def kagit_mm(self):
        """(kâğıt, yazıcının basabildiği alan), mm. Kenarına kadar basamayan yazıcı kenar boşluğunu kendisi bildirir."""
        b, yatay = self.kagit.currentData().size(QPageSize.Millimeter), self.yatay()
        kagit = QRectF(0, 0, b.height(), b.width()) if yatay else QRectF(0, 0, b.width(), b.height())
        anahtar = self.adi.currentText(), self.kagit.currentText(), yatay
        if getattr(self, "_alan", (None,))[0] != anahtar:
            duzen = self._kur().pageLayout()
            duzen.setUnits(QPageLayout.Millimeter)
            m = duzen.minimumMargins()
            self._alan = anahtar, kagit.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        return kagit, self._alan[1]

    def _cevir(self, yon):
        self.no += yon
        self._goster()

    def _goster(self, *_):
        self.en.setVisible(self.boylar.currentData() == "en")
        self.en_ad.setVisible(self.boylar.currentData() == "en")
        self.aralik.setVisible(self.hangi.currentIndex() == 2)
        L, hata = self.yuzler(), ""
        try:
            self.siralar()
        except ValueError as h:
            hata = str(h)
        self.no = min(max(self.no, 0), max(len(L) - 1, 0))
        self.sayac.setText(f"{self.no + 1} / {len(L)}" if L else "")
        for b, var in zip(self.oklar, (self.no > 0, self.no + 1 < len(L))):
            b.setEnabled(var)
            b.setVisible(len(L) > 1)
        if not self.var:
            hata = "Bu bilgisayarda yazıcı yok. Windows Ayarları'ndan ekle ya da PDF olarak dışa aktar."
        elif not hata and self.boylar.currentData() in ("gercek", "en") and L:
            alan = self.kagit_mm()[1]
            goz = gozler(alan, self.kac.currentData())[0]
            i = next((i for i in L[self.no] if i is not None), None)
            if i is not None:
                r = yer(goz, *self.olcu(self.kucuk(i)), *self.boy())
                if r.width() > goz.width() + 0.5 or r.height() > goz.height() + 0.5:
                    self.durum.setText("Bu boy kâğıda sığmıyor, taşan kenarlar basılmaz.")
                    self.tamam.setEnabled(True)
                    self.gorunus.update()
                    return
        self.durum.setText(hata or ("Kâğıtları ortadan katlayınca kitapçık olur." if self.kac.currentData() == 0 else ""))
        self.tamam.setEnabled(not hata and bool(L))
        self.gorunus.update()

    # --- baskı ---

    def _yazdir(self):
        yuzler, bitti = self.yuzler(), False
        self.sakla("yazdir", {"yazici": self.adi.currentText(), "kagit": self.kagit.currentText(), "boy": self.boylar.currentData(), "renk": self.renk.currentData()})
        d = QProgressDialog("Yazıcıya gönderiliyor...", "Durdur", 0, len(yuzler), self)
        d.setWindowModality(Qt.WindowModal)
        d.setMinimumDuration(400)
        try:
            bitti = self.bas(yuzler, lambda i: d.setValue(i) or QApplication.processEvents() or not d.wasCanceled())
        except (OSError, MemoryError) as h:
            QMessageBox.warning(self, "Yazdırılamadı", str(h) or "Bellek yetmedi.")
        finally:
            d.close()
            d.deleteLater()
        if bitti:
            self.accept()

    def bas(self, yuzler, surdur=lambda i: True):
        """Yüzleri yazıcıya gönderir; durdurulursa False. surdur(i): i. yüzden önce sorulur."""
        _, alan = self.kagit_mm()
        y, c = self._kur(), QPainter()
        if not c.begin(y):
            raise OSError("Yazıcı açılamadı. Açık ve bağlı olduğuna bak, sonra yeniden dene.")
        sik, kac, gri = y.resolution(), self.kac.currentData(), self.renk.currentData() == QPrinter.GrayScale
        try:
            for n, yuz in enumerate(yuzler):
                if not surdur(n):
                    y.abort()
                    return False
                if n and not y.newPage():
                    raise OSError("Yazıcı sıradaki sayfayı almadı.")
                c.resetTransform()
                c.scale(sik / 25.4, sik / 25.4)
                yuz_ciz(c, yuz, gozler(alan, kac), lambda i: self._kagitlik(self.ciz(i), gri), self.olcu, *self.boy(), sik)
        finally:
            c.end()
        if y.printerState() == QPrinter.Error:
            raise OSError("Yazıcı hata verdi. Yazıcı sırasına bak.")
        return True

    @staticmethod
    def _kagitlik(im, gri):
        """Saydam yerler beyaz kâğıt olur: birçok yazıcı sürücüsü saydamlığı siyah basar."""
        r = QImage(im.size(), QImage.Format_RGB32)
        r.fill(Qt.white)
        c = QPainter(r)
        c.drawImage(0, 0, im)
        c.end()
        return r.convertToFormat(QImage.Format_Grayscale8) if gri else r
