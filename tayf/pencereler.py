# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Dışa aktarma, dışa aktarma kuyruğu, seçerek kopyalama ve kolaj pencereleri."""
import json
import random
from pathlib import Path

from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                             QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QRadioButton, QSpinBox,
                             QVBoxLayout)

import coklu
import dosya
import islem
import tema
import zeka
from parcalar import klasorde_goster, qresim

SAYFALAR = {"Kare": (3000, 3000), "4:5 dikey": (2400, 3000), "3:2 yatay": (3000, 2000), "16:9 yatay": (3200, 1800),
            "9:16 hikâye": (1688, 3000), "A4 dikey": (2480, 3508)}


def _secenek(liste, secili):
    k = QComboBox()
    for ad, v in liste:
        k.addItem(ad, v)
    k.setCurrentIndex(max(0, k.findData(secili)))
    return k


def _sayi(az, cok, v, ek=""):
    k = QSpinBox()
    k.setRange(az, cok)
    k.setValue(v)
    k.setSuffix(ek)
    return k


class RenkDugmesi(QPushButton):
    def __init__(self, ad, renk, degisti):
        super().__init__(f" {ad}")
        self.degisti = degisti
        self.ayarla(renk)
        self.clicked.connect(self._sec)

    def ayarla(self, renk):
        self.renk = renk
        self.setIcon(tema.renk_simgesi(renk))

    def _sec(self):
        r = QColorDialog.getColor(QColor(self.renk), self, self.text().strip())
        if r.isValid():
            self.ayarla(r.name())
            self.degisti()


def _satir(*parcalar):
    s = QHBoxLayout()
    for o in parcalar:
        s.addWidget(o)
    return s


class BuyutPenceresi(QDialog):
    """Yapay zekâyla netleştirme ve büyütme: ne yapacağı ve sonucun boyutu başlamadan görünür."""

    def __init__(self, ebeveyn, boyut):
        super().__init__(ebeveyn)
        self.setWindowTitle("Netleştir ve büyüt")
        d = QVBoxLayout(self)
        d.setContentsMargins(20, 18, 20, 16)
        d.setSpacing(6)
        d.addWidget(QLabel("Yapay zekâ greni temizler, ayrıntıyı netleştirir."))
        d.addSpacing(6)
        d.addWidget(QLabel("Sonuç ne boyda olsun?", objectName="grup"))
        self.secenek = {}
        w, h = boyut
        for kat, ad in ((1, "Aynı boyda kalsın"), (2, "2 kat büyüsün"), (4, "4 kat büyüsün")):
            sigar = kat == 1 or w * h * kat * kat <= zeka.BUYUK_PIKSEL
            o = self.secenek[kat] = QRadioButton(ad)
            o.setEnabled(sigar)
            s = QHBoxLayout()
            s.addWidget(o, 1)
            s.addWidget(QLabel(f"{w * kat} x {h * kat}" if sigar else "Çok büyük olur", objectName="ipucu"))
            d.addLayout(s)
        d.addSpacing(8)
        self.temizle = QCheckBox("Fotoğraf çok grenli, büyütmeden önce temizle")
        self.temizle.setToolTip("Gece ve yüksek ISO fotoğrafında çok daha temiz sonuç verir. Küçük yazıyı ve ince dokuyu bozabilir.")
        self.temizle.setEnabled(False)  # aynı boyda zaten temizler
        self.secenek[1].toggled.connect(self.temizle.setDisabled)
        self.secenek[1].setChecked(True)
        d.addWidget(self.temizle)
        d.addSpacing(8)
        d.addWidget(QLabel("Sonuç yeni dosya olarak fotoğrafın yanına kaydedilir, aslı değişmez.\n"
                           "Büyük fotoğrafta birkaç dakika sürebilir.", objectName="ipucu"))
        d.addSpacing(6)
        k = QDialogButtonBox()
        k.addButton("Başlat", QDialogButtonBox.AcceptRole).setObjectName("ana")
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        d.addWidget(k)

    def kat(self):
        return next(k for k, o in self.secenek.items() if o.isChecked())


class DisaAktarPenceresi(QDialog):
    def __init__(self, ebeveyn, ayar, exif_var, secili, resim=None):
        """resim: düzenlenmiş fotoğrafın küçük hâli; çerçeve ve filigran onun üstünde gösterilir."""
        super().__init__(ebeveyn)
        self.setWindowTitle("Dışa aktar")
        self.resim = resim
        try:
            s = dosya.sus_temizle(json.loads(ayar.value("sus", "{}")))
        except (ValueError, TypeError):
            s = dosya.sus_temizle({})
        self.hepsi = QCheckBox(f"Şeritte seçili {secili} fotoğrafın hepsi")
        self.hepsi.setChecked(secili > 1)
        self.bicim = _secenek((("JPEG", ".jpg"), ("WebP", ".webp"), ("PNG", ".png"), ("TIFF (16 bit)", ".tif")), ayar.value("bicim", ".jpg"))
        self.kalite = _sayi(40, 100, int(ayar.value("kalite", 92)))
        self.en_cok = QDoubleSpinBox()
        self.en_cok.setRange(0, 100)
        self.en_cok.setSingleStep(0.5)
        self.en_cok.setSuffix(" MB")
        self.en_cok.setSpecialValueText("Sınır yok")
        self.en_cok.setToolTip("Dosya bu boyuta sığana kadar kaliteyi, yetmezse resmin boyutunu düşürür")
        self.uzun = _secenek((("Orijinal boyut", 0), ("4096 px", 4096), ("2048 px", 2048), ("1920 px", 1920), ("1080 px", 1080)), 0)
        self.keskin = _secenek((("Yok", ""), ("Ekran için", "ekran"), ("Baskı için", "baski")), ayar.value("keskin", ""))
        self.keskin.setToolTip("Fotoğraf son boyutuna geldikten sonra kenarları toparlar; küçültürken kaybolan netliği geri verir")
        self.exif = _secenek((("Hepsi (varsa konum dahil)", "hepsi"), ("Konum hariç hepsi", "konumsuz"), ("Ekleme", "yok")), ayar.value("cekim_bilgisi", "hepsi"))
        self.exif.setToolTip("Fotoğrafın içine yazılan makine, lens, tarih ve çekildiği yer")
        self.yazar, self.telif = QLineEdit(ayar.value("yazar", "")), QLineEdit(ayar.value("telif", ""))
        self.yazar.setPlaceholderText("Dosyaya yazılmaz")
        self.telif.setPlaceholderText("Dosyaya yazılmaz")
        self.yazar.setToolTip("Dosyanın bilgilerine yazılır, fotoğrafın üstünde görünmez")
        self.telif.setToolTip("Örneğin © 2026 Adın. Dosyanın bilgilerine yazılır, fotoğrafın üstünde görünmez")
        self.cerceve = _secenek(dosya.CERCEVELER, s["cerceve"])
        self.kenar = _sayi(0, 40, s["kenar"], " %")
        self.renk = RenkDugmesi("Rengi", s["renk"], self._guncelle)
        self.filigran = _secenek((("Yok", "yok"), ("Yazı", "yazi"), ("Logo", "logo")), s["filigran"])
        self.yazi = QLineEdit(s["yazi"])
        self.yazi.setPlaceholderText("Örneğin © Adın")
        self.logo = s["logo"]
        self.logo_dugme = QPushButton("Logo seç...")
        self.logo_dugme.clicked.connect(self._logo_sec)
        self.yer = _secenek(dosya.YERLER, s["yer"])
        self.boy, self.saydam = _sayi(5, 100, s["boy"], " %"), _sayi(10, 100, s["saydam"], " %")

        f = QFormLayout()
        if secili > 1:
            f.addRow(self.hepsi)
        for ad, o in (("Biçim", self.bicim), ("Kalite", self.kalite), ("En büyük dosya", self.en_cok), ("Uzun kenar", self.uzun),
                      ("Keskinleştir", self.keskin)):
            f.addRow(ad, o)
        f.addRow("Çekim bilgisi", self.exif)
        f.addRow("Yazar", self.yazar)
        f.addRow("Telif", self.telif)
        f.addRow("Çerçeve", self.cerceve)
        f.addRow("Kenar genişliği", _satir(self.kenar, self.renk))
        f.addRow("Filigran", self.filigran)
        f.addRow("Yazısı", self.yazi)
        f.addRow("Logosu", self.logo_dugme)
        f.addRow("Yeri", self.yer)
        f.addRow("Boyu / belirginliği", _satir(self.boy, self.saydam))
        k = QDialogButtonBox()
        k.addButton("Devam", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        f.addRow(k)
        self.onizleme = QLabel(alignment=Qt.AlignCenter)
        self.onizleme.setFixedSize(420, 420)
        self.onizleme.setVisible(resim is not None)
        d = QHBoxLayout(self)
        d.addLayout(f)
        d.addWidget(self.onizleme)

        self.exif_var = exif_var
        for o in (self.bicim, self.cerceve, self.filigran, self.yer):
            o.currentIndexChanged.connect(self._guncelle)
        for o in (self.kenar, self.boy, self.saydam):
            o.valueChanged.connect(self._guncelle)
        self.yazi.textChanged.connect(self._guncelle)
        self.hepsi.toggled.connect(self._guncelle)
        self._guncelle()

    def sus(self):
        return {"cerceve": self.cerceve.currentData(), "kenar": self.kenar.value(), "renk": self.renk.renk,
                "filigran": self.filigran.currentData(), "yazi": self.yazi.text(), "logo": self.logo,
                "yer": self.yer.currentData(), "boy": self.boy.value(), "saydam": self.saydam.value()}

    def bilgi(self):
        """dosya.bilgi_yaz'ın çekim bilgisinden sonraki değerleri."""
        return self.exif.currentData(), self.yazar.text(), self.telif.text()

    def _logo_sec(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Logo seç", self.logo, "Resimler (*.png *.jpg *.jpeg *.webp *.bmp)")
        if yol:
            self.logo = yol
            self._guncelle()

    def _guncelle(self, *_):
        s, kayipli = self.sus(), self.bicim.currentData() in (".jpg", ".webp")
        self.kalite.setEnabled(kayipli)
        self.en_cok.setEnabled(kayipli)
        tiff = self.bicim.currentData() == ".tif"  # 16 bit TIFF'e bilgi yazılmıyor
        self.exif.setEnabled((self.exif_var or self.hepsi.isChecked()) and not tiff)
        for o in (self.yazar, self.telif):
            o.setEnabled(not tiff)
        for o in (self.kenar, self.renk):
            o.setEnabled(s["cerceve"] != "yok")
        self.yazi.setEnabled(s["filigran"] == "yazi")
        self.logo_dugme.setEnabled(s["filigran"] == "logo")
        self.logo_dugme.setText(self.logo.replace("\\", "/").split("/")[-1][:28] or "Logo seç...")
        for o in (self.yer, self.boy, self.saydam):
            o.setEnabled(s["filigran"] != "yok")
        if self.resim is not None:
            try:
                p = QPixmap.fromImage(qresim(dosya.susle(self.resim, s)))
                self.onizleme.setPixmap(p.scaled(self.onizleme.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            except (OSError, ValueError) as e:
                self.onizleme.setText(str(e))

    def accept(self):
        if self.filigran.currentData() == "logo" and not Path(self.logo).is_file():
            self._logo_sec()
            if not Path(self.logo).is_file():
                return
        super().accept()


class KopyaPenceresi(QDialog):
    """Hangi ayarların kopyalanacağını sorar. Kutular islem.KOPYA'dan gelir."""
    def __init__(self, ebeveyn, p, secili):
        """secili: işaretli gelecek kutuların adları."""
        super().__init__(ebeveyn)
        self.setWindowTitle("Ayarları seçerek kopyala")
        bos = islem.varsayilan()
        self.degisen = [ad for ad, k in islem.KOPYA if any(p[a] != bos[a] for a in k)]
        self.kutular = {}
        d = QVBoxLayout(self)
        d.addWidget(QLabel("Hangi ayarlar kopyalansın?"))
        for ad, _ in islem.KOPYA:
            k = self.kutular[ad] = QCheckBox(ad + (" (değişti)" if ad in self.degisen else ""), checked=ad in secili)
            k.toggled.connect(self._guncelle)
            d.addWidget(k)
        s = QHBoxLayout()
        for ad, adlar in (("Hepsi", list(self.kutular)), ("Yalnız değişenler", self.degisen), ("Hiçbiri", [])):
            b = QPushButton(ad, autoDefault=False)
            b.clicked.connect(lambda _, a=adlar: self.isaretle(a))
            s.addWidget(b)
        d.addLayout(s)
        d.addWidget(QLabel("Maske ve lekeler öteki fotoğrafta aynı yere gelir,\noradakilerin yerini alır. Gökyüzü ve Konu yeniden aranmaz.", objectName="ipucu"))
        k = QDialogButtonBox()
        self.tamam = k.addButton("Kopyala", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        d.addWidget(k)
        self._guncelle()

    def isaretle(self, adlar):
        for ad, k in self.kutular.items():
            k.setChecked(ad in adlar)

    def secilen(self):
        return [ad for ad, k in self.kutular.items() if k.isChecked()]

    def _guncelle(self, *_):
        self.tamam.setEnabled(bool(self.secilen()))


class KuyrukPenceresi(QDialog):
    """Dışa aktarma sırası. satirlar: Pencere.kuyruk, sırayla {"hedef", "durum"}; iptal(satir) bekleyeni sıradan çıkarır."""

    def __init__(self, ebeveyn, satirlar, iptal):
        super().__init__(ebeveyn)
        self.setWindowTitle("Dışa aktarma kuyruğu")
        self.resize(560, 420)
        self.satirlar, self.iptal = satirlar, iptal
        self.liste, self.ozet = QListWidget(), QLabel()
        self.liste.setAccessibleName("Dışa aktarılan fotoğraflar")
        self.liste.setSelectionMode(QListWidget.ExtendedSelection)
        self.liste.itemSelectionChanged.connect(self._dugmeler)
        self.liste.itemDoubleClicked.connect(lambda _: self.goster())
        d, s = QVBoxLayout(self), QHBoxLayout()
        d.addWidget(self.ozet)
        d.addWidget(self.liste)
        self.b_iptal, self.b_goster, self.b_temizle = (QPushButton(ad) for ad in ("Seçileni iptal et", "Klasörde göster", "Bitenleri temizle"))
        for b, f in ((self.b_iptal, self._iptal), (self.b_goster, self.goster), (self.b_temizle, self._temizle)):
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b)
        d.addLayout(s)
        self.yenile()

    def _secili(self):
        return [self.satirlar[self.liste.row(o)] for o in self.liste.selectedItems()]

    def yenile(self):
        bekleyen = [s for s in self.satirlar if s["durum"] == "Bekliyor"]
        if self.liste.count() != len(self.satirlar):
            self.liste.clear()
            self.liste.addItems([""] * len(self.satirlar))
        for i, s in enumerate(self.satirlar):  # işler sırayla yapılır: ilk bekleyen şu an yazılandır
            self.liste.item(i).setText(f"{s['hedef'].name}  ·  {'Yazılıyor' if bekleyen and s is bekleyen[0] else s['durum']}")
            self.liste.item(i).setToolTip(str(s["hedef"]))
        self.ozet.setText(f"{len(bekleyen)} fotoğraf kaldı." if bekleyen else "Sırada iş yok." if self.satirlar else
                          "Dışa aktardığın fotoğraflar burada sıralanır.")
        self._dugmeler()

    def _dugmeler(self):
        secili, bekleyen = self._secili(), [s for s in self.satirlar if s["durum"] == "Bekliyor"]
        self.b_iptal.setEnabled(any(s in bekleyen[1:] for s in secili))
        self.b_goster.setEnabled(any(s["durum"] == "Tamam" for s in secili))
        self.b_temizle.setEnabled(len(bekleyen) < len(self.satirlar))

    def _iptal(self):
        for s in self._secili():
            if s["durum"] == "Bekliyor":
                self.iptal(s)

    def goster(self):
        s = next((s for s in self._secili() if s["durum"] == "Tamam"), None)
        if s:
            klasorde_goster(s["hedef"])

    def _temizle(self):
        self.satirlar[:] = [s for s in self.satirlar if s["durum"] == "Bekliyor"]
        self.yenile()


def _kolaj_ayari(ayar):
    """Son kolajın seçimleri; bozuk ya da eksik olanın yerine varsayılanı gelir."""
    try:
        d = json.loads(ayar.value("kolaj", "{}"))
    except (ValueError, TypeError):
        d = {}
    d = d if isinstance(d, dict) else {}
    sayfa, bosluk, renk = d.get("sayfa"), d.get("bosluk"), d.get("renk")
    return {"sayfa": sayfa if isinstance(sayfa, str) and sayfa in SAYFALAR else "Kare",
            "bosluk": bosluk if type(bosluk) is int and 0 <= bosluk <= 10 else 1,
            "renk": renk if isinstance(renk, str) and QColor(renk).isValid() else "#ffffff"}


class KolajPenceresi(QDialog):
    def __init__(self, ebeveyn, ayar, resimler):
        super().__init__(ebeveyn)
        self.setWindowTitle(f"Kolaj: {len(resimler)} fotoğraf")
        s = _kolaj_ayari(ayar)
        self.resimler = resimler
        self.kucukler = [islem.kucult(r, 500) for r in resimler]
        self.sira = list(range(len(resimler)))
        self.ciz = QTimer(self, singleShot=True, interval=30, timeout=self._ciz)
        self.sayfa = _secenek(((ad, ad) for ad in SAYFALAR), s["sayfa"])
        self.sayfa.currentIndexChanged.connect(self.ciz.start)
        self.bosluk = _sayi(0, 10, s["bosluk"], " %")
        self.bosluk.valueChanged.connect(self.ciz.start)
        self.renk = RenkDugmesi("Boşluk rengi", s["renk"], self.ciz.start)
        karistir = QPushButton("Yerlerini karıştır")
        karistir.clicked.connect(self._karistir)
        f = QFormLayout()
        f.addRow("Sayfa", self.sayfa)
        f.addRow("Boşluk", self.bosluk)
        f.addRow(self.renk)
        f.addRow(karistir)
        k = QDialogButtonBox()
        k.addButton("Kaydet...", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        f.addRow(k)
        self.onizleme = QLabel(alignment=Qt.AlignCenter)
        self.onizleme.setFixedSize(520, 520)
        d = QHBoxLayout(self)
        d.addLayout(f)
        d.addWidget(self.onizleme)
        self._ciz()

    def secimler(self):
        return {"sayfa": self.sayfa.currentData(), "bosluk": self.bosluk.value(), "renk": self.renk.renk}

    def _karistir(self):
        random.shuffle(self.sira)
        self._ciz()

    def uret(self, resimler, uzun=None):
        W, H = SAYFALAR[self.sayfa.currentData()]
        k = uzun / max(W, H) if uzun else 1
        W, H = round(W * k), round(H * k)
        return coklu.kolaj([resimler[i] for i in self.sira], W, H, round(self.bosluk.value() / 100 * max(W, H)),
                           QColor(self.renk.renk).getRgb()[:3])

    def _ciz(self):
        self.onizleme.setPixmap(QPixmap.fromImage(qresim(self.uret(self.kucukler, 520))))
