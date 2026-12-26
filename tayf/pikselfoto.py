# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de fotoğrafı piksel çizime çevirme: küçült, renkleri azalt, istenirse titret."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from PyQt5.QtCore import QRectF, QTimer
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget

import dosya
import piksel as P
import tema
from katman import _dugmeler
from parcalar import Kaydirici
from pikselarac import bayer, en_yakin, lab, rgbler

KAYNAK_COK = 2048  # kaynak önce buna iner: sonuç zaten en çok 1024 piksel
TITRETME = (("Yok, düz alanlar", "yok"), ("Düzenli desen", "desen"), ("Dağınık", "dagit"))
RENK_SAYISI = (2, 4, 8, 12, 16, 24, 32, 48, 64)
BAYER = bayer(4).astype(np.float32) - 0.5


# ---------- motor ----------

def kaynak_oku(yol):
    """Fotoğraf ya da resim -> RGBA; saydamlık kalır, uzun kenarı en çok KAYNAK_COK."""
    if Path(yol).suffix.lower() in dosya.RAW:
        a = dosya.ac(yol)[0]
        a = (a >> 8).astype(np.uint8) if a.dtype == np.uint16 else a
        im = Image.fromarray(a).convert("RGBA")
    else:
        with Image.open(yol) as k:
            k.draft("RGB", (KAYNAK_COK, KAYNAK_COK))  # büyük JPEG'i küçülterek açar
            im = ImageOps.exif_transpose(k).convert("RGBA")
    return kaynaktan(np.array(im))


def kaynaktan(a):
    o = KAYNAK_COK / max(a.shape[:2])
    return a if o >= 1 else kucult(a, max(1, round(a.shape[1] * o)), max(1, round(a.shape[0] * o)))


def kucult(a, en, boy):
    """Alan ortalamasıyla yeni boy. Saydam piksellerin rengi kenara bulaşmaz."""
    x = a.astype(np.float32)
    x[..., :3] *= x[..., 3:] / 255
    x = cv2.resize(x, (en, boy), interpolation=cv2.INTER_AREA if en <= a.shape[1] and boy <= a.shape[0] else cv2.INTER_LINEAR)
    x[..., :3] /= np.maximum(x[..., 3:], 1e-3) / 255
    return np.clip(np.rint(x), 0, 255).astype(np.uint8)


def ayarla(r, parlaklik=0, kontrast=0, doygunluk=0):
    """r: (n, 3) RGB; ayarlar -100..100."""
    x = r.astype(np.float32)
    if doygunluk:
        gri = (x @ np.array([0.299, 0.587, 0.114], np.float32))[:, None]
        x = gri + (x - gri) * (1 + doygunluk / 100)
    if kontrast:
        x = (x - 128) * (1 + kontrast / 100 * (2 if kontrast > 0 else 1)) + 128
    return np.clip(x + parlaklik * 1.28, 0, 255)


def palet_bul(r, n):
    """(m, 3) pikselden n renk, gözün gördüğü farka göre; aynı resim hep aynı paleti verir."""
    tek = np.unique(np.rint(r).astype(np.uint8), axis=0)
    if len(tek) > n:
        r = r[::max(1, len(r) // 40000)]
        cv2.setRNGSeed(1)
        son = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
        m = cv2.kmeans(lab(r), min(n, len(r)), None, son, 2, cv2.KMEANS_PP_CENTERS)[2]
        tek = cv2.cvtColor(m.reshape(-1, 1, 3), cv2.COLOR_LAB2RGB).reshape(-1, 3)
        tek = np.unique(np.clip(np.rint(tek * 255), 0, 255).astype(np.uint8), axis=0)
    tek = tek[np.argsort(tek @ np.array([0.3, 0.59, 0.11]), kind="stable")]
    return tuple(P.onalti(x) for x in tek)


def cevir(kaynak, en, boy, renkler=16, titretme="yok", parlaklik=0, kontrast=0, doygunluk=0):
    """(RGBA, palet). renkler: kaç renk seçilsin ya da hazır palet."""
    a = kucult(kaynak, en, boy)
    dolu = a[..., 3] > 127  # piksel çizimde yarı saydam kenar olmaz
    s = np.zeros((boy, en, 4), np.uint8)
    if not dolu.any():
        return P.dondur(s), P.PALETLER["Tayf 32"] if isinstance(renkler, int) else tuple(renkler)
    r = ayarla(a[dolu][:, :3], parlaklik, kontrast, doygunluk)
    palet = palet_bul(r, renkler) if isinstance(renkler, int) else tuple(renkler)
    im = np.zeros((boy, en, 4), np.uint8)
    im[dolu] = np.concatenate([np.rint(r), np.full((len(r), 1), 255)], 1)
    return renklere_indir(im, palet, titretme), palet


def renklere_indir(kaynak, palet, titretme="yok"):
    """Dolu pikselleri palete çeker; saydamlık aynı kalır. Zaten palette olan renk değişmez."""
    dolu, s = kaynak[..., 3] > 0, kaynak.copy()
    if not dolu.any() or not palet:
        return P.dondur(s)
    r, p = kaynak[dolu][:, :3], rgbler(palet)
    if titretme == "dagit" and len(p) > 1:
        im = np.where(dolu[..., None], kaynak[..., :3], 0).astype(np.uint8)
        q = Image.new("P", (1, 1))
        q.putpalette(np.concatenate([p, np.repeat(p[-1:], 256 - len(p), 0)]).ravel().tolist())
        i = np.array(Image.fromarray(im).quantize(palette=q, dither=Image.Dither.FLOYDSTEINBERG))[dolu]
        i = np.minimum(i, len(p) - 1)
    else:
        if titretme == "desen" and len(p) > 1:
            f = p.astype(np.float32)
            uzak = np.sqrt(((f[:, None] - f[None]) ** 2).sum(2)) + np.eye(len(p)) * 1e6
            y, x = np.nonzero(dolu)
            r = np.clip(r.astype(np.float32) + BAYER[y % 4, x % 4][:, None] * float(np.median(uzak.min(1))) * 0.7, 0, 255)
        i = en_yakin(r, p)
    s[..., :3][dolu] = np.where(np.isin(P._sayi(kaynak[dolu]), P._sayi(p))[:, None], kaynak[dolu][:, :3], p[i])
    return P.dondur(s)


def palete_uydur(b, palet, titretme="yok"):
    """Bütün katmanlar ve kareler palete iner; palet çizimin paleti olur."""
    return P._hepsine(b, lambda im: renklere_indir(im, palet, titretme), b.en, b.boy, b.secim)._replace(
        palet=tuple(palet), karolar=tuple(renklere_indir(k, palet) for k in b.karolar))


def cizimdeki_renkler(b):
    """(n, 3): çizimdeki dolu pikseller, bütün katman ve karelerden."""
    L = [im[im[..., 3] > 0][:, :3] for im in {id(im): im for k in b.katmanlar for im in P.tum(b, k)}.values()]
    return np.concatenate(L) if L else np.zeros((0, 3), np.uint8)


# ---------- pencere ----------

class _Resim(QWidget):
    def __init__(self, zemin):
        super().__init__()
        self.zemin, self.im, self.ozgun, self.goster = zemin, None, None, False
        self.setMinimumSize(420, 420)
        self.setToolTip("Özgün fotoğrafı görmek için basılı tut")

    def yaz(self, a):
        self.a = a
        self.im = QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888)
        self.update()

    def mousePressEvent(self, e):
        self.goster = True
        self.update()

    def mouseReleaseEvent(self, e):
        self.goster = False
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        if not self.im:
            return
        W, H = self.im.width(), self.im.height()
        o = min(self.width() / W, self.height() / H)
        o = int(o) if o >= 3 else o  # büyükken pikseller eşit görünsün
        r = QRectF(round((self.width() - W * o) / 2), round((self.height() - H * o) / 2), round(W * o), round(H * o))
        im = self.ozgun if self.goster else self.im
        c.setRenderHint(QPainter.SmoothPixmapTransform, self.goster or o < 1)
        c.fillRect(r, self.zemin)
        c.drawImage(r, im, QRectF(im.rect()))


class FotoPenceresi(QDialog):
    def __init__(self, ebeveyn, kaynak, zemin, palet=None):
        """palet: açık çizimin paleti; verilirse sonuç o çizime katman da olabilir."""
        super().__init__(ebeveyn)
        self.setWindowTitle("Fotoğrafı piksel çizime çevir")
        self.kaynak = kaynak = np.ascontiguousarray(kaynak)
        H, W = kaynak.shape[:2]
        self.im, self.palet = None, ()
        self.resim = _Resim(zemin)
        self.resim.ozgun = QImage(kaynak.data, W, H, W * 4, QImage.Format_RGBA8888)
        self.en, self.boy, self.oran = QSpinBox(), QSpinBox(), QCheckBox("Oranı koru")
        o = min(1, 64 / max(W, H))
        for k, v, ad in ((self.en, W, "Genişlik"), (self.boy, H, "Yükseklik")):
            k.setRange(1, P.EN_COK)
            k.setSuffix(" piksel")
            k.setValue(max(1, round(v * o)))
            k.setAccessibleName(ad)
        self.oran.setChecked(True)
        self.en.valueChanged.connect(lambda v: self._oranla(self.boy, v * H / W))
        self.boy.valueChanged.connect(lambda v: self._oranla(self.en, v * W / H))
        self.renk = QComboBox()
        for n in RENK_SAYISI:
            self.renk.addItem(f"{n} renk, fotoğraftan", n)
        self.renk.setCurrentIndex(RENK_SAYISI.index(16))
        self.renk.insertSeparator(self.renk.count())
        if palet:
            self.renk.addItem("Açık çizimin paleti", tuple(palet))
        for ad, L in P.PALETLER.items():
            self.renk.addItem(ad, L)
        self.titret = QComboBox()
        for ad, k in TITRETME:
            self.titret.addItem(ad, k)
        self.titret.setToolTip("Az renkle ara tonları nokta nokta karıştırarak verir")
        self.ayar = {k: Kaydirici(ad, -100, 100) for k, ad in (("parlaklik", "Parlaklık"), ("kontrast", "Kontrast"), ("doygunluk", "Doygunluk"))}
        self.nereye = QComboBox()
        self.nereye.addItem("Yeni çizim", "yeni")
        if palet:
            self.nereye.addItem("Açık çizime yeni katman", "katman")
        f = QFormLayout()
        f.addRow("Genişlik", self.en)
        f.addRow("Yükseklik", self.boy)
        f.addRow("", self.oran)
        f.addRow("Renkler", self.renk)
        f.addRow("Titretme", self.titret)
        sag = QVBoxLayout()
        sag.addLayout(f)
        sag.addSpacing(8)
        for k in self.ayar.values():
            k.ad.setFixedWidth(76)
            sag.addWidget(k)
            k.degisti.connect(self._bekle)
        sag.addStretch(1)
        f = QFormLayout()
        f.addRow("Nereye", self.nereye)
        sag.addLayout(f)
        self.bilgi = QLabel(objectName="ipucu")
        sag.addWidget(self.bilgi)
        sag.addWidget(_dugmeler(self))
        d = QHBoxLayout(self)
        d.addWidget(self.resim, 1)
        d.addSpacing(8)
        d.addLayout(sag)
        self.saat = QTimer(self, singleShot=True, interval=60, timeout=self._yaz)
        for k in (self.en, self.boy):
            k.valueChanged.connect(self._bekle)
        for k in (self.renk, self.titret):
            k.currentIndexChanged.connect(self._bekle)
        self.resize(860, 560)
        self._yaz()

    def _oranla(self, k, v):
        if self.oran.isChecked():
            k.blockSignals(True)
            k.setValue(max(1, round(v)))
            k.blockSignals(False)

    def _bekle(self, *_):
        self.saat.start()

    def _yaz(self):
        self.saat.stop()
        self.im, self.palet = cevir(self.kaynak, self.en.value(), self.boy.value(), self.renk.currentData(), self.titret.currentData(),
                                    **{k: w.deger() for k, w in self.ayar.items()})
        self.resim.yaz(self.im)
        self.bilgi.setText(f"{self.en.value()} x {self.boy.value()} piksel, {len(P.resimden_palet(self.im, 256))} renk")

    def accept(self):
        self._yaz()  # bekleyen son değişiklik de girsin
        super().accept()


class PaletPenceresi(QDialog):
    """Çizimin renklerini bir palete ya da az sayıda renge indirir."""

    def __init__(self, ebeveyn, b, zemin):
        super().__init__(ebeveyn)
        self.setWindowTitle("Çizimi palete uydur")
        self.b, self.renkler = b, cizimdeki_renkler(b)
        sayi = len(np.unique(P._sayi(self.renkler)))
        self.resim = _Resim(zemin)
        self.resim.setToolTip("Eski hâlini görmek için basılı tut")
        a = np.ascontiguousarray(P.birlestir(b))
        self.resim.ozgun = QImage(a.data, b.en, b.boy, b.en * 4, QImage.Format_RGBA8888).copy()
        self.renk, self.titret = QComboBox(), QComboBox()
        self.renk.addItem(f"Çizimin paleti ({len(b.palet)} renk)", b.palet)
        for ad, L in P.PALETLER.items():
            if L != b.palet:
                self.renk.addItem(ad, L)
        self.renk.insertSeparator(self.renk.count())
        for n in RENK_SAYISI:
            if n < sayi:
                self.renk.addItem(f"{n} renk, çizimden", n)
        for ad, k in TITRETME:
            self.titret.addItem(ad, k)
        f = QFormLayout()
        f.addRow("Renkler", self.renk)
        f.addRow("Titretme", self.titret)
        f.addRow("", QLabel(f"Çizimde şimdi {sayi} renk var.\nBütün katmanlara ve karelere uygulanır.", objectName="ipucu"))
        sag = QVBoxLayout()
        sag.addLayout(f)
        sag.addStretch(1)
        sag.addWidget(_dugmeler(self))
        d = QHBoxLayout(self)
        d.addWidget(self.resim, 1)
        d.addLayout(sag)
        for k in (self.renk, self.titret):
            k.currentIndexChanged.connect(self._yaz)
        self._yaz()

    def deger(self):
        """(palet, titretme)"""
        x = self.renk.currentData()
        return palet_bul(self.renkler, x) if isinstance(x, int) else x, self.titret.currentData()

    def _yaz(self, *_):
        tek = self.b._replace(kareler=(100,), kare=0, katmanlar=tuple(k._replace(imler=(None,), bag=()) for k in self.b.katmanlar))  # önizleme yalnız açık kare
        self.resim.yaz(np.ascontiguousarray(P.birlestir(palete_uydur(tek, *self.deger()))))


class Fotolar:
    """Pencerenin fotoğraf çevirme yarısı: PikselPenceresi bundan da türer."""

    def foto_sor(self):
        uzantilar = sorted(dosya.UZANTILAR | {".gif"})
        yol = QFileDialog.getOpenFileName(self, "Fotoğrafı piksel çizime çevir", self.klasor or "", f"Fotoğraflar ({' '.join('*' + u for u in uzantilar)})")[0]
        if yol:
            self.foto_ac(yol)

    def foto_ac(self, yol):
        L = []
        if self._dene("Açılamadı", lambda: L.append(kaynak_oku(yol))):
            self.klasor = str(Path(yol).parent)
            self.foto_cevir(L[0], Path(yol).stem)

    def foto_cevir(self, a, ad):
        """a: RGBA. Vazgeçilince açık çizime dokunulmaz."""
        self.dur()
        d = FotoPenceresi(self, a, self.s.zemin, self.b.palet if self.b else None)
        if d.exec_() != QDialog.Accepted:
            return
        if d.nereye.currentData() == "katman":
            self._yuzen_koy(d.im, ad[:60])
        elif self.birakilabilir():
            b = P.Belge(d.im.shape[1], d.im.shape[0], (P.Kat(ad[:60], d.im),), d.palet)
            self._baslat(b, ad, degisti=True)

    def resim_al(self, q, ad):
        """Öbür modüllerden gelen resim."""
        q = q.convertToFormat(QImage.Format_RGBA8888)
        p = q.constBits()
        p.setsize(q.byteCount())
        a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine() // 4, 4)[:, :q.width()].copy()
        self.foto_cevir(kaynaktan(a), ad)
