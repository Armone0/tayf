# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Resmi vektöre çevirme penceresi: ayarlar değiştikçe sonucu gösterir, isteyince şekilleri çizime koyar."""
import numpy as np
from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QImage, QPainter, QPixmap
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

import egri
import tema
import vektorle
from katman import bos, carp, dizi, vektor_katmani
from parcalar import Isci, Kaydirici

TURLER = {"Logo, çizim": {"renk": 8, "ayrinti": 60, "yumusak": 40, "siyah": False}, "Siyah beyaz, imza": {"siyah": True, "ayrinti": 60, "yumusak": 40, "esik": 50},
          "Fotoğraf": {"renk": 16, "ayrinti": 75, "yumusak": 40, "siyah": False}, "Fotoğraf, afiş gibi": {"renk": 5, "ayrinti": 35, "yumusak": 70, "siyah": False}}


def resmi(k):
    """Resim katmanının pikselleri, maskesi işlenmiş: RGBA, saydamlıkla çarpılmamış."""
    a = dizi(k.im)[:, :k.im.width()].copy()
    if k.maske:
        a = carp(a, dizi(k.maske)[:, :k.maske.width()])
    saydam = a[..., 3:].astype(np.float32)
    rgb = np.clip(a[..., 2::-1] * (255 / np.maximum(saydam, 1)), 0, 255).round().astype(np.uint8)
    return np.dstack([rgb, a[..., 3]])


class VektorlePenceresi(QDialog):
    def __init__(self, ebeveyn, im):
        super().__init__(ebeveyn)
        self.setWindowTitle("Resmi vektöre çevir")
        self.resize(940, 640)
        self.im, self.sonuc, self.istek = im, None, None
        self.goruntu = QLabel(alignment=Qt.AlignCenter)
        self.goruntu.setMinimumSize(420, 320)
        self.goruntu.setAccessibleName("Önizleme")
        self.tur = QComboBox()
        self.tur.addItems(TURLER)
        self.tur.setAccessibleName("Resmin türü")
        self.renk = Kaydirici("Renk sayısı", 2, 32, 1, 8, arac=True)
        self.esik = Kaydirici("Eşik", 5, 95, 1, 50, arac=True, birim="%")
        self.ayrinti = Kaydirici("Ayrıntı", 0, 100, 1, 60, arac=True, birim="%")
        self.yumusak = Kaydirici("Yumuşaklık", 0, 100, 1, 40, arac=True, birim="%")
        self.ayrinti.setToolTip("Azalınca küçük lekeler çevresindeki renge katılır")
        self.yumusak.setToolTip("Artınca daha az nokta, daha yuvarlak kenar")
        self.esik.setToolTip("Bundan koyu yerler siyah şekil olur")
        self.zemin = QCheckBox("Beyaz arka planı alma")
        self.zemin.setChecked(True)
        self.eski = QCheckBox("Özgün resmi göster")
        self.bilgi = QLabel(wordWrap=True)
        sag = QVBoxLayout()
        for o in (self.tur, self.renk, self.esik, self.ayrinti, self.yumusak, self.zemin, self.eski, self.bilgi):
            sag.addWidget(o)
        sag.addStretch(1)
        k = QDialogButtonBox()
        self.tamam = k.addButton("Çizime koy", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        ust = QHBoxLayout()
        ust.addWidget(self.goruntu, 1)
        ust.addLayout(sag)
        d = QVBoxLayout(self)
        d.addLayout(ust, 1)
        d.addWidget(k)
        for o in (self.renk, self.esik, self.ayrinti, self.yumusak):
            o.setFixedWidth(300)
        self.isci = Isci(self, True)
        self.isci.bitti.connect(self._geldi)
        self.isci.hata.connect(lambda _, h: self.bilgi.setText(f"Çevrilemedi: {h}"))
        self.bekle = QTimer(self, singleShot=True, interval=250)
        self.bekle.timeout.connect(self._cevir)
        for o in (self.renk, self.esik, self.ayrinti, self.yumusak):
            o.degisti.connect(lambda _: self._degisti())
        self.zemin.clicked.connect(lambda _: self._degisti())
        self.eski.clicked.connect(lambda _: self._ciz())
        self.tur.activated.connect(lambda _: self._tur_sec())
        self.finished.connect(lambda _: self.isci.kapat())
        self._tur_sec()

    def ayar(self):
        return {"renk": int(self.renk.deger()), "esik": self.esik.deger(), "ayrinti": self.ayrinti.deger(), "yumusak": self.yumusak.deger(),
                "zemin": self.zemin.isChecked(), "siyah": TURLER[self.tur.currentText()]["siyah"]}

    def _tur_sec(self):
        t = TURLER[self.tur.currentText()]
        for ad in ("renk", "esik", "ayrinti", "yumusak"):
            if ad in t:
                getattr(self, ad).yaz(t[ad])
        self.renk.setVisible(not t["siyah"])
        self.zemin.setVisible(not t["siyah"])
        self.esik.setVisible(t["siyah"])
        self._degisti()

    def _degisti(self):
        self.tamam.setEnabled(False)
        self.bilgi.setText("Çevriliyor...")
        self.bekle.start()

    def _cevir(self):
        a = self.istek = self.ayar()
        self.isci.ekle(a, lambda: vektorle.cevir(self.im, **a))

    def _geldi(self, a, sonuc):
        if a is not self.istek or self.bekle.isActive():
            return
        self.sonuc = sonuc
        n = sum(len(y["n"]) for _, L in sonuc for y in L)
        self.bilgi.setText(f"{len(sonuc)} renk, {sum(len(L) for _, L in sonuc)} parça, {n} nokta" + (". Çok nokta çizimi yavaşlatır; ayrıntıyı azalt." if n > 15000 else "")
                           if sonuc else "Şekil çıkmadı. Eşiği ya da ayrıntıyı artır.")
        self.tamam.setEnabled(bool(sonuc))
        self._ciz()

    def _ciz(self):
        H, W = self.im.shape[:2]
        o = self.devicePixelRatioF()
        s = min(self.goruntu.width() / W, self.goruntu.height() / H) * o
        r = bos(max(1, round(W * s)), max(1, round(H * s)))
        r.fill(Qt.white)
        c = QPainter(r)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        c.scale(s, s)
        if self.eski.isChecked():
            c.drawImage(QRectF(0, 0, W, H), _qimage(self.im))
        else:
            for k in self.katmanlar():
                k.ciz(c)
        c.end()
        p = QPixmap.fromImage(r)
        p.setDevicePixelRatio(o)
        self.goruntu.setPixmap(p)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.sonuc:
            QTimer.singleShot(0, self._ciz)

    def katmanlar(self, T=None):
        """Sonuç, alttan üste şekil katmanları. T: resmin piksellerini tuvale taşır."""
        return [vektor_katmani(f"Renk {i + 1}", egri.tasi(L, T) if T else [{"kapali": y["kapali"], "n": [list(n) for n in y["n"]]} for y in L], renk, None, 1)
                for i, (renk, L) in enumerate(self.sonuc or ())]


def _qimage(im):
    return QImage(im.data, im.shape[1], im.shape[0], im.shape[1] * 4, QImage.Format_RGBA8888).copy()


class Vektorleyen:
    """Cizim'e karışır."""

    def _vektorle_kur(self):
        self.vektorle_d = QPushButton(tema.simge("kalem"), " Vektöre çevir...")
        self.vektorle_d.setToolTip("Logoyu, çizimi ya da fotoğrafı düzenlenebilen şekillere çevirir")
        self.vektorle_d.clicked.connect(lambda: self.vektore_cevir())
        self.secili_ic.insertWidget(1, self.vektorle_d)

    def _vektorle_goster(self):
        self.vektorle_d.setVisible(bool(self._izlenen()))

    def _izlenen(self):
        k = self.s.katman() if self.s.w else None
        return k if k and k.im and not k.kilit and not (self.s._zemin(self.s.aktif) and k.ad == "Arka plan") else None

    def vektore_cevir(self):
        """Seçili resmi şekillere çevirir; resim gizlenir, silinmez."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        k = self._izlenen()
        if not k:
            self.s.mesaj.emit("Önce çevrilecek resmi seç. Resim yoksa yukarıdaki Resim ekle ile getir.")
            return
        d = VektorlePenceresi(self, resmi(k))
        if d.exec_() == QDialog.Accepted and d.sonuc:
            self.vektorleri_koy(k, d.katmanlar(k.matris()))

    def vektorleri_koy(self, k, L):
        s = self.s
        no = max(x.grup for x in s.katmanlar) + 1 if len(L) > 1 else 0
        for x in L:
            x.grup, x.opaklik = no, k.opaklik
        k.gorunur = False
        i = next(i for i, x in enumerate(s.katmanlar) if x is k) + 1
        s.katmanlar = [*s.katmanlar[:i], *L, *s.katmanlar[i:]]
        s.aktif, s.ek = i + len(L) - 1, L[:-1]
        self.adim()
        s.mesaj.emit(f"Resim {len(L)} renge ayrıldı ve gizlendi. Tek rengi değiştirmek için Katmanlar listesinden seç ya da grubu çöz.")


