# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Toplu iş penceresi: adımlar solda ayarlanır, sağda bir fotoğrafta denenir. Hesabı toplu.py yapar."""
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget)

import dosya
import tema
import toplu
from parcalar import qresim
from pencereler import RenkDugmesi, _satir, _sayi, _secenek

RESIM = "Resimler (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)"
ONIZLEME = 420


def _kisalt(yol, bos):
    ad = Path(yol).name or yol
    return (ad if len(ad) < 28 else ad[:25] + "...") if ad else bos


def _damali(c):
    """Saydam yerleri kareli zeminde gösterir: RGBA -> RGB."""
    h, w = c.shape[:2]
    n = max(6, max(w, h) // 45)
    zemin = np.where((np.arange(h)[:, None] // n + np.arange(w) // n) % 2, 255, 205)[..., None]
    a = c[..., 3:] / 255
    return (c[..., :3] * a + zemin * (1 - a) + 0.5).astype(np.uint8)


class TopluPenceresi(QDialog):
    def __init__(self, ebeveyn, isci, dosyasi, secili, hepsi, ilk, ac):
        """isci: önizlemenin iş parçacığı. dosyasi: kayıtlı işlerin yeri. secili, hepsi: fotoğraf yolları. ilk: önce gösterilecek.
        ac(yol): fotoğrafın Ayzıt ayarlarıyla küçük hâli, iş parçacığında çağrılır."""
        super().__init__(ebeveyn)
        self.setWindowTitle("Toplu iş")
        self.isci, self.dosyasi, self.ac = isci, dosyasi, ac
        gruplar = [(f"Şeritte seçili {len(secili)} fotoğraf", secili)] if len(secili) > 1 else []
        if len(hepsi) != len(secili):
            gruplar.append((f"Şeritteki {len(hepsi)} fotoğrafın hepsi", hepsi))
        if len(secili) == 1:
            gruplar.append(("Yalnız seçili fotoğraf", secili))
        self.gruplar = [g for _, g in gruplar]
        self.sira, self.nesil, self.resimler, self.konular = 0, 0, {}, {}
        self.son, self.isler = toplu.oku(dosyasi)
        self.doluyor = True
        self.bekle = QTimer(self, singleShot=True, interval=200, timeout=self._onizle)

        s = toplu.IS
        self.kayitli = _secenek((), None)
        self.kaydet_d, self.sil_d = QPushButton("Bu işi kaydet..."), QPushButton("Sil")
        self.kaydet_d.setToolTip("Aşağıdaki adımları bir adla saklar; sonra listeden seçersin")
        self.sil_d.setToolTip("Seçili kayıtlı işi listeden siler; fotoğraflara dokunmaz")
        self.sil = QCheckBox("Arka planı sil")
        self.sil.setToolTip("Konuyu yapay zekâ bulur, bilgisayarında çalışır. Fotoğraf başına birkaç saniye sürer.")
        self.ortala = QCheckBox("Konuyu ortala, boş kenarları at")
        self.zemin = _secenek(toplu.ZEMINLER, s["zemin"])
        self.renk = RenkDugmesi("Rengi", s["renk"], self._degisti)
        self.zemin_foto, self.zemin_d = "", QPushButton()
        self.boyut = _secenek(toplu.BOYUTLAR, s["boyut"])
        self.uzun, self.en, self.boy = (_sayi(*toplu.SINIR[k], s[k], " px") for k in ("uzun", "en", "boy"))
        self.yerlesim = _secenek(toplu.YERLESIMLER, s["yerlesim"])
        self.pay = _sayi(*toplu.SINIR["pay"], s["pay"], " %")
        self.filigran = _secenek((("Yok", "yok"), ("Yazı", "yazi"), ("Logo", "logo")), "yok")
        self.yazi = QLineEdit()
        self.yazi.setPlaceholderText("Örneğin © Adın")
        self.logo, self.logo_d = "", QPushButton()
        self.yer = _secenek(dosya.YERLER, dosya.SUS["yer"])
        self.sus_boy, self.saydam = _sayi(5, 100, dosya.SUS["boy"], " %"), _sayi(10, 100, dosya.SUS["saydam"], " %")
        self.bicim = _secenek(toplu.BICIMLER, s["bicim"])
        self.kalite = _sayi(*toplu.SINIR["kalite"], s["kalite"])
        self.bilgi = _secenek(toplu.BILGILER, s["bilgi"])
        self.klasor, self.klasor_d = "", QPushButton()
        self.yanina_d = QPushButton("Yanlarına kaydet")
        self.yanina_d.setToolTip(f"Her fotoğrafın yanındaki {toplu.KLASOR} klasörüne kaydeder")
        self.uyari = QLabel("JPEG saydam olamaz, zemin beyaz kaydedilir. Saydam kalsın istersen PNG ya da WebP seç.", objectName="ipucu", wordWrap=True)

        ic = QWidget()
        d = QVBoxLayout(ic)
        d.setContentsMargins(0, 0, 10, 0)
        d.setSpacing(6)
        self.satirlar = {}

        def baslik(ad):
            if d.count():
                d.addSpacing(10)
            d.addWidget(QLabel(ad, objectName="grup"))

        def satir(k, ad, *parcalar):
            o = self.satirlar[k] = QWidget()
            y = _satir(*parcalar)
            y.setContentsMargins(0, 0, 0, 0)
            e = QLabel(ad)
            e.setFixedWidth(118)
            e.setBuddy(parcalar[0])
            y.insertWidget(0, e)
            for i in range(len(parcalar)):
                y.setStretch(i + 1, 1)
            o.setLayout(y)
            d.addWidget(o)
        baslik("1. Arka plan")
        d.addWidget(self.sil)
        d.addWidget(self.ortala)
        baslik("2. Zemin")
        self.zemin_yok = QLabel("Arka plan silinince ya da fotoğraf belirli bir ölçüye sığdırılınca seçilir.", objectName="ipucu", wordWrap=True)
        d.addWidget(self.zemin_yok)
        satir("zemin", "Zemin", self.zemin)
        satir("renk", "", self.renk)
        satir("zemin_foto", "", self.zemin_d)
        baslik("3. Boyut")
        satir("boyut", "Boyut", self.boyut)
        satir("uzun", "Uzun kenar", self.uzun)
        satir("kutu", "En ve boy", self.en, self.boy)
        satir("yerlesim", "Yerleşim", self.yerlesim)
        satir("pay", "Kenar boşluğu", self.pay)
        baslik("4. Filigran")
        satir("filigran", "Filigran", self.filigran)
        satir("yazi", "Yazısı", self.yazi)
        satir("logo", "Logosu", self.logo_d)
        satir("yer", "Yeri", self.yer)
        satir("sus", "Boyu, belirginliği", self.sus_boy, self.saydam)
        baslik("5. Kaydetme")
        satir("bicim", "Biçim", self.bicim)
        satir("kalite", "Kalite", self.kalite)
        d.addWidget(self.uyari)
        satir("bilgi", "Çekim bilgisi", self.bilgi)
        satir("klasor", "Klasör", self.klasor_d, self.yanina_d)
        d.addStretch(1)
        alan = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setWidget(ic)
        alan.setFixedWidth(410)

        self.onizleme = QLabel(alignment=Qt.AlignCenter, wordWrap=True)
        self.onizleme.setFixedSize(ONIZLEME, ONIZLEME)
        self.geri, self.ileri = QToolButton(text="‹", toolTip="Önceki fotoğrafta dene"), QToolButton(text="›", toolTip="Sonraki fotoğrafta dene")
        self.ad = QLabel(alignment=Qt.AlignCenter)
        self.hangi = _secenek([(ad, i) for i, (ad, _) in enumerate(gruplar)], 0)
        self.hangi.setEnabled(len(self.gruplar) > 1)
        self.dugmeler = QDialogButtonBox()
        self.baslat = self.dugmeler.addButton("Başlat", QDialogButtonBox.AcceptRole)
        self.baslat.setObjectName("ana")
        self.dugmeler.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        sag = QVBoxLayout()
        sag.addWidget(self.onizleme)
        gez = _satir(self.geri, self.ad, self.ileri)
        gez.setStretch(1, 1)
        sag.addLayout(gez)
        sag.addStretch(1)
        sag.addWidget(self.hangi)
        sag.addWidget(QLabel("Fotoğrafların aslı değişmez, sonuçlar yeni dosya olur.\nAyzıt'ta yaptığın ayarlar da işlenir.", objectName="ipucu"))
        sag.addWidget(self.dugmeler)
        ust = _satir(QLabel("Kayıtlı iş"), self.kayitli, self.kaydet_d, self.sil_d)
        ust.setStretch(1, 1)
        orta = QHBoxLayout()
        orta.setSpacing(18)
        orta.addWidget(alan)
        orta.addLayout(sag)
        govde = QVBoxLayout(self)
        govde.setContentsMargins(20, 18, 20, 16)
        govde.setSpacing(14)
        govde.addLayout(ust)
        govde.addLayout(orta)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(b is self.baslat)

        for o in (self.sil, self.ortala):
            o.toggled.connect(self._degisti)
        for o in (self.zemin, self.boyut, self.yerlesim, self.filigran, self.yer, self.bicim, self.bilgi):
            o.currentIndexChanged.connect(self._degisti)
        for o in (self.uzun, self.en, self.boy, self.pay, self.sus_boy, self.saydam, self.kalite):
            o.valueChanged.connect(self._degisti)
        self.yazi.textChanged.connect(self._degisti)
        self.zemin_d.clicked.connect(self._zemin_sec)
        self.logo_d.clicked.connect(self._logo_sec)
        self.klasor_d.clicked.connect(self._klasor_sec)
        self.yanina_d.clicked.connect(lambda: self._klasor_ver(""))
        self.kayitli.activated.connect(self._kayitli_sec)
        self.kaydet_d.clicked.connect(self._kaydet)
        self.sil_d.clicked.connect(self._kayitli_sil)
        self.geri.clicked.connect(lambda: self._gez(-1))
        self.ileri.clicked.connect(lambda: self._gez(1))
        self.hangi.currentIndexChanged.connect(lambda _: self._gez(0))
        self.dugmeler.accepted.connect(self.accept)
        self.dugmeler.rejected.connect(self.reject)
        isci.bitti.connect(self._geldi)
        isci.hata.connect(self._gelmedi)
        self.finished.connect(self._birak)
        if ilk in self.yollar():
            self.sira = self.yollar().index(ilk)
        self._listele()
        self.ayarla(self.son)

    # ---------- iş ----------

    def yollar(self):
        return self.gruplar[self.hangi.currentData() or 0]

    def is_(self):
        return toplu.temizle({
            "sil": self.sil.isChecked(), "ortala": self.ortala.isChecked(), "zemin": self.zemin.currentData(), "renk": self.renk.renk,
            "zemin_foto": self.zemin_foto, "boyut": self.boyut.currentData(), "uzun": self.uzun.value(), "en": self.en.value(), "boy": self.boy.value(),
            "yerlesim": self.yerlesim.currentData(), "pay": self.pay.value(), "bicim": self.bicim.currentData(), "kalite": self.kalite.value(),
            "bilgi": self.bilgi.currentData(), "klasor": self.klasor,
            "sus": {**dosya.SUS, "filigran": self.filigran.currentData(), "yazi": self.yazi.text(), "logo": self.logo, "yer": self.yer.currentData(),
                    "boy": self.sus_boy.value(), "saydam": self.saydam.value()}})

    def ayarla(self, t):
        self.doluyor = True
        s = t["sus"]
        for o, v in ((self.sil, t["sil"]), (self.ortala, t["ortala"])):
            o.setChecked(v)
        for o, v in ((self.zemin, t["zemin"]), (self.boyut, t["boyut"]), (self.yerlesim, t["yerlesim"]), (self.bicim, t["bicim"]), (self.bilgi, t["bilgi"]),
                     (self.filigran, s["filigran"]), (self.yer, s["yer"])):
            o.setCurrentIndex(o.findData(v))
        for o, v in ((self.uzun, t["uzun"]), (self.en, t["en"]), (self.boy, t["boy"]), (self.pay, t["pay"]), (self.kalite, t["kalite"]),
                     (self.sus_boy, s["boy"]), (self.saydam, s["saydam"])):
            o.setValue(v)
        self.renk.ayarla(t["renk"])
        self.yazi.setText(s["yazi"])
        self.zemin_foto, self.logo, self.klasor = t["zemin_foto"], s["logo"], t["klasor"]
        self.doluyor = False
        self._degisti()

    def _degisti(self, *_):
        if self.doluyor:
            return
        t = self.is_()
        z, f = toplu.zeminli(t), t["sus"]["filigran"]
        self.ortala.setEnabled(t["sil"])
        self.zemin_yok.setVisible(not z)
        for k, v in (("zemin", z), ("renk", z and t["zemin"] == "renk"), ("zemin_foto", z and t["zemin"] == "foto"), ("uzun", t["boyut"] == "uzun"),
                     ("kutu", t["boyut"] == "kutu"), ("yerlesim", t["boyut"] == "kutu" and not (t["sil"] and t["ortala"])), ("pay", toplu.payli(t)),
                     ("yazi", f == "yazi"), ("logo", f == "logo"), ("yer", f != "yok"), ("sus", f != "yok"), ("kalite", t["bicim"] != ".png")):
            self.satirlar[k].setVisible(v)
        self.uyari.setVisible(z and t["zemin"] == "saydam" and t["bicim"] == ".jpg")
        self.zemin_d.setText(_kisalt(self.zemin_foto, "Fotoğraf seç..."))
        self.logo_d.setText(_kisalt(self.logo, "Logo seç..."))
        self.klasor_d.setText(_kisalt(self.klasor, "Fotoğrafların yanında"))
        self.klasor_d.setToolTip(self.klasor or f"Her fotoğrafın yanındaki {toplu.KLASOR} klasörü. Hepsi tek yere gitsin istersen tıkla, klasör seç.")
        self.yanina_d.setVisible(bool(self.klasor))
        ad = self.kayitli.currentData()
        if ad and self._bul(ad) != t:
            self.kayitli.setCurrentIndex(0)
        self.sil_d.setEnabled(self.kayitli.currentData() in self.isler)
        self.bekle.start()

    # ---------- dosya seçme ----------

    def _resim_sec(self, baslik, yol):
        return QFileDialog.getOpenFileName(self, baslik, yol, RESIM)[0]

    def _zemin_sec(self):
        if yol := self._resim_sec("Zemin fotoğrafı seç", self.zemin_foto):
            self.zemin_foto = yol
            self._degisti()

    def _logo_sec(self):
        if yol := self._resim_sec("Logo seç", self.logo):
            self.logo = yol
            self._degisti()

    def _klasor_sec(self):
        if yol := QFileDialog.getExistingDirectory(self, "Sonuçlar nereye kaydedilsin?", self.klasor or str(self.yollar()[0].parent)):
            self._klasor_ver(yol)

    def _klasor_ver(self, yol):
        self.klasor = yol
        self._degisti()

    # ---------- kayıtlı işler ----------

    def _bul(self, ad):
        return self.isler.get(ad) or toplu.temizle(toplu.HAZIR.get(ad))

    def _listele(self, secili=None):
        self.kayitli.clear()
        self.kayitli.addItem("Seçilmedi", None)
        for grup in (sorted(self.isler), [ad for ad in toplu.HAZIR if ad not in self.isler]):
            if grup:
                self.kayitli.insertSeparator(self.kayitli.count())
            for ad in grup:
                self.kayitli.addItem(ad, ad)
        self.kayitli.setCurrentIndex(max(0, self.kayitli.findData(secili)))
        self.sil_d.setEnabled(secili in self.isler)

    def _kayitli_sec(self, _):
        if ad := self.kayitli.currentData():
            self.ayarla(self._bul(ad))

    def _yaz(self, isler):
        try:
            toplu.yaz(self.dosyasi, self.son, isler)
        except OSError as e:
            QMessageBox.warning(self, "Toplu iş kaydedilemedi", str(e))
            return False
        self.isler = isler
        return True

    def _kaydet(self):
        ad, tamam = QInputDialog.getText(self, "Bu işi kaydet", "Ad:", text=self.kayitli.currentData() or "")
        ad = ad.strip()[:60]
        if not tamam or not ad:
            return
        if ad in self.isler and QMessageBox.question(self, "Bu işi kaydet", f'"{ad}" zaten var. Değiştirilsin mi?') != QMessageBox.Yes:
            return
        if self._yaz({**self.isler, ad: self.is_()}):
            self._listele(ad)

    def _kayitli_sil(self):
        ad = self.kayitli.currentData()
        if QMessageBox.question(self, "Kayıtlı işi sil", f'"{ad}" silinsin mi?') == QMessageBox.Yes and self._yaz({a: t for a, t in self.isler.items() if a != ad}):
            self._listele()

    # ---------- önizleme ----------

    def _gez(self, yon):
        n = len(self.yollar())
        self.sira = (self.sira + yon) % n
        self._onizle()

    def _onizle(self):
        self.bekle.stop()
        yollar = self.yollar()
        yol, t = yollar[self.sira], self.is_()
        self.ad.setText(self.ad.fontMetrics().elidedText(f"{yol.name}  ({self.sira + 1} / {len(yollar)})", Qt.ElideMiddle, ONIZLEME - 80))
        for b in (self.geri, self.ileri):
            b.setEnabled(len(yollar) > 1)
        self.nesil += 1
        if yol not in self.resimler or t["sil"] and yol not in self.konular:
            self.onizleme.setText("Hazırlanıyor...")
        if t["zemin"] == "foto" and toplu.zeminli(t) and not Path(t["zemin_foto"]).is_file():
            t["zemin"] = "saydam"  # daha seçilmedi
            t["bicim"] = ".png"
        if t["sus"]["filigran"] == "logo" and not Path(t["sus"]["logo"]).is_file():
            t["sus"]["filigran"] = "yok"
        if t["boyut"] == "kutu":  # oran aynı kalır, küçük boyda çizilir
            k = min(1, 900 / max(t["en"], t["boy"]))
            t["en"], t["boy"] = max(1, round(t["en"] * k)), max(1, round(t["boy"] * k))
        elif t["boyut"] == "uzun":
            t["boyut"] = "yok"

        def is_():
            if yol not in self.resimler:
                self.resimler[yol] = self.ac(yol)
            c = self.resimler[yol]
            if t["sil"] and yol not in self.konular:
                self.konular[yol] = toplu.konu(c)
            return dosya.susle(toplu.olustur(c, t, self.konular[yol] if t["sil"] else None), t["sus"])
        self.isci.ekle(("toplu", self.nesil), is_)

    def _geldi(self, etiket, c):
        if etiket != ("toplu", self.nesil):
            return
        resim = QPixmap.fromImage(qresim(_damali(c) if c.shape[2] == 4 else c))
        self.onizleme.setPixmap(resim.scaled(self.onizleme.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _gelmedi(self, etiket, hata):
        if etiket == ("toplu", self.nesil):
            self.onizleme.setText(hata)

    def _birak(self, *_):
        self.bekle.stop()
        self.nesil += 1
        self.isci.bosalt()
        self.isci.bitti.disconnect(self._geldi)
        self.isci.hata.disconnect(self._gelmedi)

    def accept(self):
        t = self.is_()
        if toplu.zeminli(t) and t["zemin"] == "foto" and not Path(self.zemin_foto).is_file():
            self._zemin_sec()
            if not Path(self.zemin_foto).is_file():
                return
        if t["sus"]["filigran"] == "logo" and not Path(self.logo).is_file():
            self._logo_sec()
            if not Path(self.logo).is_file():
                return
        if self.klasor and not Path(self.klasor).is_dir():
            QMessageBox.information(self, "Toplu iş", f"Kaydedilecek klasör yerinde yok:\n{self.klasor}\nBaşka bir klasör seç.")
            self._klasor_sec()
            if not Path(self.klasor).is_dir():
                return
        self.son = self.is_()
        self._yaz(self.isler)
        super().accept()
