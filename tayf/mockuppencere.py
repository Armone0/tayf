# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mockup penceresi: tasarımı telefona, tabelaya, kupaya, tişörte ya da kutuya oturtur; hesabı mockup.py yapar."""
import json
import re
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPixmap
from PyQt5.QtWidgets import (QCheckBox, QColorDialog, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                             QVBoxLayout, QWidget)

import dil
import dosya
import mockup
import tema
from parcalar import Isci, Kaydirici, kart

DOSYA = "mockup.json"  # ürünlerin ayarları, veri klasöründe
ONIZLEME, KUCUK = 2, 8  # önizleme ve ürün düğmesi resmin kaçta biri


def _qresim(bgr):
    h, w = bgr.shape[:2]
    return QImage(bgr.tobytes(), w, h, w * 3, QImage.Format_BGR888).copy()


def tasarim_dizisi(im):
    """QImage -> RGBA dizi."""
    from katman import dizi
    im = im.convertToFormat(QImage.Format_RGBA8888)
    return dizi(im)[:, :im.width()].copy()


class Onizleme(QWidget):
    """Sürüklenince tasarımı yüzeyin üstünde kaydırır, tekerlek boyunu değiştirir."""
    kaydi = pyqtSignal(QPointF, QPointF)
    buyudu = pyqtSignal(int)
    birakildi = pyqtSignal(str)
    secilsin = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.im, self.son, self.bos = None, None, False  # bos: daha tasarım yok, tıklayınca seçilir
        self.setMinimumSize(480, 360)
        self.setAcceptDrops(True)
        self.setCursor(Qt.SizeAllCursor)
        self.setAccessibleName("Mockup önizlemesi")

    def yer(self):
        o = min(self.width() / self.im.width(), self.height() / self.im.height())
        w, h = self.im.width() * o, self.im.height() * o
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), o

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self.im:
            c.setPen(QColor(tema.YAZI2))
            c.drawText(self.rect(), Qt.AlignCenter, dil.c("Hazırlanıyor..."))
            return
        r, _ = self.yer()
        yol = QPainterPath()
        yol.addRoundedRect(r, 10, 10)
        c.setClipPath(yol)
        c.drawImage(r, self.im)

    def resimde(self, pos):
        r, o = self.yer()
        return (QPointF(pos) - r.topLeft()) / o

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.bos:
            self.secilsin.emit()
        elif e.button() == Qt.LeftButton and self.im:
            self.son = self.resimde(e.localPos())

    def mouseMoveEvent(self, e):
        if self.son is not None and self.im:
            p = self.resimde(e.localPos())
            self.kaydi.emit(self.son, p)
            self.son = p

    def mouseReleaseEvent(self, e):
        self.son = None

    def wheelEvent(self, e):
        self.buyudu.emit(1 if e.angleDelta().y() > 0 else -1)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.birakildi.emit(e.mimeData().urls()[0].toLocalFile())


def ayar_oku(d, ad):
    """Saklanan ayarların sağlam olanları; kalanı açılıştaki gibi."""
    s, d = mockup.ayar(ad), d if isinstance(d, dict) else {}
    for a, az, cok in (("boyut", 10, 300), ("aci", -180, 180), ("x", -2, 2), ("y", -2, 2)):
        if isinstance(d.get(a), (int, float)) and az <= d[a] <= cok:
            s[a] = d[a]
    for a in ("renk", "fon"):
        if isinstance(d.get(a), str) and re.fullmatch("#[0-9a-f]{6}", d[a]):
            s[a] = d[a]
    if isinstance(d.get("beyaz"), bool):
        s["beyaz"] = d["beyaz"]
    if d.get("yerlesim") in ("doldur", "sigdir"):
        s["yerlesim"] = d["yerlesim"]
    return s


def ayarlari_oku(veri):
    """(son ürün, ürün: ayarları). veri: kullanıcının veri klasörü ya da None."""
    try:
        sakli = json.loads((Path(veri) / DOSYA).read_text("utf-8")) if veri else {}
        sakli = sakli if isinstance(sakli, dict) else {}
    except (OSError, ValueError):
        sakli = {}
    return sakli.get("urun") if sakli.get("urun") in mockup.URUNLER else "telefon", {a: ayar_oku(sakli.get(a), a) for a in mockup.URUNLER}


def urun_resmi(urun, tasarim, d, kucult):
    """Tasarımın üstünde durduğu ürün; arka planda da çağrılır."""
    return _qresim(mockup.birlestir(*mockup.oturt(urun, tasarim, d, kucult)))


class MockupPenceresi(QDialog):
    """studyo: sonucu açacak ve kaydedecek Ülgen penceresi. im: tasarım; None ise dosyadan seçilir.
    ust: üstünde duracağı pencere; verilmezse studyo. urun: açılınca seçili gelen; verilmezse son kullanılan."""

    def __init__(self, studyo, im=None, ad="tasarım", ust=None, urun=None):
        super().__init__(ust or studyo)
        self.setWindowTitle("Mockup")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1120, 720)
        self.studyo, self.ad = studyo, ad
        self.tasarim = im and tasarim_dizisi(im)
        self.dosya = studyo.VERI and Path(studyo.VERI) / DOSYA
        son, self.ayarlar = ayarlari_oku(studyo.VERI)
        self.urun = urun or son
        self.isci, self.kucukler = Isci(self, True), Isci(self, False)
        self.isci.bitti.connect(self._cizildi)
        self.isci.hata.connect(lambda _, h: self.durum.setText(h))
        self.kucukler.bitti.connect(self._kucuk_geldi)
        self._kur()
        self._goster()
        self._kucukleri_ciz()

    def _kur(self):
        d = QHBoxLayout(self)
        d.setContentsMargins(16, 16, 16, 16)
        d.setSpacing(16)
        self.on = Onizleme()
        self.on.kaydi.connect(self._kaydir)
        self.on.buyudu.connect(lambda y: self.boyut.kutu.setValue(self.boyut.kutu.value() + 5 * y))
        self.on.birakildi.connect(self.dosyadan)
        self.on.secilsin.connect(self._dosya_sor)
        sol = QVBoxLayout()
        sol.addWidget(self.on, 1)
        self.durum = QLabel("Tasarımı sürükleyerek yerleştir, tekerlekle büyüt ya da küçült.", objectName="ipucu")
        sol.addWidget(self.durum)
        d.addLayout(sol, 1)
        sag = QWidget()
        sag.setFixedWidth(312)
        s = QVBoxLayout(sag)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(12)
        d.addWidget(sag)

        k = kart(s, "Ürün")
        self.liste = QListWidget(objectName="mockuplar")
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setIconSize(QSize(80, 60))
        self.liste.setGridSize(QSize(90, 88))
        self.liste.setFixedHeight(182)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setAccessibleName("Ürün")
        for a, u in mockup.URUNLER.items():
            o = QListWidgetItem(u["ad"])
            o.setData(Qt.UserRole, a)
            self.liste.addItem(o)
        self.liste.setCurrentRow(list(mockup.URUNLER).index(self.urun))
        self.liste.currentRowChanged.connect(self._urun_sec)
        k.addWidget(self.liste)

        k = kart(s, "Tasarım")
        self.sec_d = QPushButton(tema.simge("klasor"), " Dosyadan seç...", toolTip="Resmi pencereye sürükleyip bırakabilirsin de")
        self.sec_d.clicked.connect(self._dosya_sor)
        k.addWidget(self.sec_d)
        y = QHBoxLayout()
        self.yerlesim = {}
        for a, ad, ipucu in (("doldur", "Alanı doldur", "Taşan kenarları kesilir"), ("sigdir", "Bütünü görünsün", "Kenarlarında ürünün rengi kalır")):
            b = self.yerlesim[a] = QPushButton(ad, checkable=True, toolTip=ipucu)
            b.clicked.connect(lambda _, a=a: self._yaz(yerlesim=a))
            y.addWidget(b)
        k.addLayout(y)
        self.boyut, self.aci = Kaydirici("Boyut", 10, 300, 1, 100, arac=True, birim="%"), Kaydirici("Döndür", -180, 180, 1, 0, birim="°")
        for a, o in (("boyut", self.boyut), ("aci", self.aci)):
            o.ad.setFixedWidth(64)
            o.degisti.connect(lambda v, a=a: self._yaz(**{a: round(v)}))
            k.addWidget(o)
        self.beyaz = QCheckBox("Beyaz zemini gizle", toolTip="Kâğıdın beyazı kaybolur, ürünün rengi görünür")
        self.beyaz.clicked.connect(lambda v: self._yaz(beyaz=v))
        k.addWidget(self.beyaz)

        k = kart(s, "Renkler")
        y = QGridLayout()
        self.renkler = {}
        for i, (a, ad) in enumerate((("renk", "Ürün"), ("fon", "Arka plan"))):
            b = self.renkler[a] = QPushButton(f" {ad}")
            b.clicked.connect(lambda _, a=a, ad=ad: self._renk_sor(a, ad))
            y.addWidget(b, 0, i)
        k.addLayout(y)
        self.sifirla = QPushButton("Bu ürünün ayarlarını sıfırla")
        self.sifirla.clicked.connect(lambda: self._yaz(**mockup.ayar(self.urun)))
        k.addWidget(self.sifirla)
        s.addStretch(1)
        self.kaydet_d = QPushButton(tema.simge("kaydet"), " Resim olarak kaydet...")
        self.kaydet_d.clicked.connect(self._kaydet_sor)
        self.ac_d = QPushButton("Ülgen'de aç", objectName="ana", toolTip="Ürün ve tasarım iki ayrı katman olur; üstüne yazı, gölge ekleyebilirsin")
        self.ac_d.clicked.connect(self.ulgende_ac)
        for b in (self.kaydet_d, self.ac_d):
            b.setAutoDefault(False)
            s.addWidget(b)

    # --- ayarlar ---

    @property
    def d(self):
        return self.ayarlar[self.urun]

    def _yaz(self, **d):
        self.d.update(d)
        self._goster()

    def _goster(self):
        """Düğmeleri ayara uydurur, önizlemeyi yeniler."""
        for a, b in self.yerlesim.items():
            b.setChecked(self.d["yerlesim"] == a)
        self.boyut.yaz(self.d["boyut"])
        self.aci.yaz(self.d["aci"])
        self.beyaz.setChecked(self.d["beyaz"])
        for a, b in self.renkler.items():
            b.setIcon(tema.renk_simgesi(self.d[a]))
        for b in (self.kaydet_d, self.ac_d):
            b.setEnabled(self.tasarim is not None)
        self.on.bos = self.tasarim is None
        self.on.setCursor(Qt.PointingHandCursor if self.on.bos else Qt.SizeAllCursor)
        if self.on.bos:
            self.durum.setText("Önce tasarımını seç: ürüne tıkla ya da resmi buraya bırak.")
        u, t, d = self.urun, self.tasarim, dict(self.d)
        self.isci.ekle(u, lambda: urun_resmi(u, t, d, ONIZLEME))

    def _cizildi(self, u, im):
        if u == self.urun:
            self.on.im = im
            self.on.update()

    def _kucukleri_ciz(self):
        """Ürün düğmelerinde de kendi tasarımı görünür."""
        self.kucukler.bosalt()
        for i, a in enumerate(mockup.URUNLER):
            self.kucukler.ekle(i, lambda a=a, t=self.tasarim, d=dict(self.ayarlar[a]): urun_resmi(a, t, d, KUCUK))

    def _kucuk_geldi(self, i, im):
        p, s = QPixmap.fromImage(im), QIcon()
        for kip in (QIcon.Normal, QIcon.Selected):  # yoksa seçili ürünün resmi maviye boyanır
            s.addPixmap(p, kip)
        self.liste.item(i).setIcon(s)

    def _urun_sec(self, i):
        if i >= 0:
            self.urun = self.liste.item(i).data(Qt.UserRole)
            self._goster()

    def _renk_sor(self, a, ad):
        r = QColorDialog.getColor(QColor(self.d[a]), self, f"{ad} rengi")
        if r.isValid():
            self._yaz(**{a: r.name()})

    def _kaydir(self, a, b):
        """İmleç yüzeyde ne kadar gittiyse tasarım da o kadar gider; perspektifte ve kıvrımda da imlecin altında kalır."""
        p, q = (mockup.alan_noktasi(self.urun, ONIZLEME, n.x(), n.y()) for n in (a, b))
        if p and q:
            self._yaz(x=min(max(self.d["x"] + q[0] - p[0], -2), 2), y=min(max(self.d["y"] + q[1] - p[1], -2), 2))

    # --- tasarım ---

    def _dosya_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Tasarımı seç", "", "Resim (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)")
        if yol:
            self.dosyadan(yol)

    def dosyadan(self, yol):
        from katman import resim_oku
        im = []
        if self.studyo._dene("Resim açılamadı", lambda: im.append(resim_oku(yol))):
            self.tasarim, self.ad = tasarim_dizisi(im[0]), Path(yol).stem
            self.durum.setText("Tasarımı sürükleyerek yerleştir, tekerlekle büyüt ya da küçült.")
            self._goster()
            self._kucukleri_ciz()

    # --- sonuç ---

    def sonuc(self):
        """(ürün, tasarım) katmanlarının tam boy görüntüsü."""
        from katman import BICIM, qimage
        taban, ust = mockup.oturt(self.urun, self.tasarim, self.d)
        h, w = ust.shape[:2]
        return qimage(taban[..., ::-1].copy()), QImage(ust.tobytes(), w, h, w * 4, BICIM).copy()

    def _bekleterek(self, f):
        self.setCursor(Qt.WaitCursor)
        try:
            return f()
        finally:
            self.unsetCursor()

    def ulgende_ac(self):
        from katman import Katman
        if not self.studyo.birakilabilir():
            return
        taban, ust = self._bekleterek(self.sonuc)
        w, h, ad = taban.width(), taban.height(), mockup.URUNLER[self.urun]["ad"]
        self.studyo.belge_ac(w, h, [Katman(ad, w / 2, h / 2, taban), Katman("Tasarım", w / 2, h / 2, ust)], f"{self.ad} {ad.lower()}")
        self.accept()

    def _kaydet_sor(self):
        ilk = dosya.bos_ad(Path(self.studyo.kaynak or Path.home() / "x").with_name(f"{self.ad}_{self.urun}.png"))
        yol, tur = QFileDialog.getSaveFileName(self, "Resim olarak kaydet", str(ilk), "PNG (*.png);;JPEG (*.jpg)")
        if yol:
            if Path(yol).suffix.lower() not in (".png", ".jpg", ".jpeg"):
                yol += ".jpg" if "jpg" in tur else ".png"
            self.kaydet(yol)

    def kaydet(self, yol):
        def yaz():
            taban, ust = self.sonuc()
            c = QPainter(taban)
            c.drawImage(0, 0, ust)
            c.end()
            self.studyo.resim_yaz(yol, taban)
        if self.studyo._dene("Kaydedilemedi", lambda: self._bekleterek(yaz)):
            self.durum.setText(f"Kaydedildi: {yol}")

    def done(self, r):
        self.kucukler.bosalt()
        self.isci.kapat()
        self.kucukler.kapat()
        if self.dosya:
            try:
                dosya.bayt_yaz(self.dosya, json.dumps({"urun": self.urun, **self.ayarlar}, ensure_ascii=False).encode())
            except OSError:
                pass  # ayar saklanamazsa iş bozulmasın
        super().done(r)
