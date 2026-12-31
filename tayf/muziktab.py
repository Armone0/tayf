# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'a dışarıdan nota alma: "Tab ya da nota yapıştır" penceresi; MIDI, Guitar Pro ve MusicXML dosyaları. Çevirmenin kendisi tabnota.py'de."""
import json
from pathlib import Path

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout

import beste
import tabnota
from beste import ADIM, OLCU, PPQ

NOTA_DOSYASI = (".mid", ".midi", *tabnota.UZANTILAR)
OTO = "Kendiliğinden"
ARALIKLAR = {OTO: 0, "Hepsi onaltılık": ADIM, "Hepsi sekizlik": 2 * ADIM, "Hepsi dörtlük": PPQ}
SESLER = ("Çelik gitar", "Naylon gitar", "Temiz elektro gitar", "Distorsiyonlu gitar", "Parmakla bas", "Kuyruklu piyano", "Bağlama", "Ut", "Kare solo")
ORNEK = """e|-----0-----------0---|
B|-------1-----------1-|
G|---0-------0---0-----|
D|---------2-----------|
A|-3-----------3-------|
E|---------------------|

ya da

[tf] h j k | [sg] d s a"""


class TabPenceresi(QDialog):
    """Yazı değiştikçe çevrilir, altında ne bulunduğu yazar. Ekle deyince yeni desen olur."""

    def __init__(self, P):
        super().__init__(P)
        self.P, self.sonuc = P, None
        self.setWindowTitle("Tab ya da nota yapıştır")
        self.resize(720, 560)
        self.yazi = QPlainTextEdit(placeholderText=ORNEK, lineWrapMode=QPlainTextEdit.NoWrap)
        self.yazi.setAccessibleName("Tab ya da nota")
        self.yazi.setStyleSheet("font-family: Consolas, 'Courier New', 'DejaVu Sans Mono', monospace;")  # teller alt alta hizalı dursun
        self.tur, self.ses, self.aralik, self.akort, self.kaydir = QComboBox(), QComboBox(), QComboBox(), QComboBox(), QSpinBox()
        self.tur.addItems((OTO, tabnota.TAB, tabnota.HARF))
        self.ses.addItems((OTO, *SESLER))
        if P.kanal()["id"]:
            self.ses.addItem("Seçili kanal")
        self.aralik.addItems(ARALIKLAR)
        self.akort.addItems((OTO, *tabnota.AKORTLAR))
        self.kaydir.setRange(-24, 24)
        self.kaydir.setSuffix(" yarım ses")
        self.aralik.setToolTip("Tabda süre yazmaz. Kendiliğinden, ölçü çizgilerine ve aradaki boşluklara bakar.")
        self.akort.setToolTip("Kendiliğinden, satır başındaki tel adlarına bakar.")
        d = QVBoxLayout(self)
        d.setSpacing(8)
        d.addWidget(QLabel("İnternetten kopyaladığın gitar tabını ya da harfli piyano notasını buraya yapıştır.", wordWrap=True))
        d.addWidget(self.yazi, 1)
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        for i, (ad, o) in enumerate((("Yazının türü", self.tur), ("Çalgı", self.ses), ("Süreler", self.aralik), ("Akort", self.akort), ("Kaydır", self.kaydir))):
            o.setAccessibleName(ad)
            g.addWidget(QLabel(ad, objectName="ad"), i // 3 * 2, i % 3)
            g.addWidget(o, i // 3 * 2 + 1, i % 3)
            g.setColumnStretch(i % 3, 1)
        d.addLayout(g)
        self.bilgi = QLabel(objectName="ipucu", wordWrap=True)
        self.bilgi.setMinimumHeight(40)
        d.addWidget(self.bilgi)
        s = QHBoxLayout()
        dosya, vazgec, self.ekle_d = QPushButton("Dosyadan al..."), QPushButton("Vazgeç"), QPushButton("Ekle", objectName="ana")
        dosya.setToolTip("Guitar Pro, MusicXML ya da MIDI dosyası. Süreleri içinde yazdığı için en doğru sonucu bunlar verir.")
        for b, islev in ((dosya, self.dosyadan), (vazgec, self.reject), (self.ekle_d, self.ekle)):
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, f=islev: f())
        s.addWidget(dosya)
        s.addStretch(1)
        s.addWidget(vazgec)
        s.addWidget(self.ekle_d)
        d.addLayout(s)
        self.bekle = QTimer(self, singleShot=True, interval=250)
        self.bekle.timeout.connect(self.cevir)
        self.yazi.textChanged.connect(self.bekle.start)
        for o in (self.tur, self.aralik, self.akort):
            o.activated.connect(self.cevir)
        self.kaydir.valueChanged.connect(self.cevir)
        pano = QApplication.clipboard().text()
        try:  # kopyalayıp geldiyse kutu dolu açılır
            tabnota.metin_oku(pano)
            self.yazi.setPlainText(pano)
        except ValueError:
            pass
        self.cevir()
        self.yazi.setFocus()

    def cevir(self, *_):
        self.bekle.stop()
        tur, akort = self.tur.currentText(), self.akort.currentText()
        self.sonuc = None
        try:
            s = self.sonuc = tabnota.metin_oku(self.yazi.toPlainText(), "" if tur == OTO else tur, ARALIKLAR[self.aralik.currentText()], "" if akort == OTO else akort, self.kaydir.value())
        except ValueError as e:
            self.bilgi.setText(str(e) if self.yazi.toPlainText().strip() else "")
        else:
            pay, payda = s["olcu"] or (4, 4)
            n, olcu = len(s["izler"][0]["nota"]), s["uzun"] * payda // (pay * OLCU)
            bas = f"Gitar tabı bulundu: {n} nota, {olcu} ölçü." if s["tur"] == tabnota.TAB else f"Harfli piyano notası bulundu: {n} nota, {olcu} ölçü."
            self.bilgi.setText("\n".join((" ".join((bas, *s["uyari"])), "Süreler tahminidir. Ekledikten sonra piyano rulosunda düzeltebilirsin.")))
        self.akort.setEnabled(not self.sonuc or self.sonuc["tur"] == tabnota.TAB)
        self.ekle_d.setEnabled(bool(self.sonuc))

    def ekle(self):
        self.cevir()
        if self.sonuc:
            ses = self.ses.currentText()
            self.P.nota_koy(self.sonuc, self.sonuc["izler"][0]["ad"], "" if ses == OTO else self.P.kanal_no if ses == "Seçili kanal" else ses)
            self.accept()

    def dosyadan(self):
        if self.P.midi_al_sor():
            self.accept()


class Notali:
    """Müzik penceresinin nota alma işlevleri."""

    def nota_yapistir(self):
        TabPenceresi(self).exec_()

    def nota_koy(self, s, ad, ses=""):
        """Çevrilen notaları yeni desen olarak açık projeye ekler ve piyanoda gösterir."""
        self._desen_alindi(beste.nota_ekle(self.v, s, ad, ses))
        self.haber("Notalar yeni desene eklendi. Boşluk tuşuna basıp dinle.")

    def _desen_alindi(self, d):
        self.degisti()
        self.desen_sec(d["id"])
        self.kanal_sec(int(next(iter(d["nota"]))))
        self._her_seyi_goster()
        self.kip(False)
        self.sekme.setCurrentIndex(1)
        self.piyano.ortala()

    def midi_al_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Nota dosyası al", "", f"Nota dosyaları ({' '.join('*' + u for u in NOTA_DOSYASI)})")
        return bool(yol) and self.midi_al(yol)

    @staticmethod
    def nota_dosyasi(v, yol):
        """(yeni desen, dosyadan okunan öbür bilgiler)"""
        yol = Path(yol)
        if yol.suffix.lower() in (".mid", ".midi"):
            return beste.midi_ekle(v, yol), {}
        s = tabnota.dosya_oku(yol)
        return beste.nota_ekle(v, s, yol.stem), s

    def midi_al(self, yol):
        """MIDI, Guitar Pro ya da MusicXML dosyasını açık projeye yeni desen ve kanallar olarak ekler."""
        c = []
        if self._dene("Alınamadı", lambda: c.append(self.nota_dosyasi(self.v, yol))):
            d, s = c[0]
            self._desen_alindi(d)
            if s.get("uyari"):
                self.haber(" ".join(s["uyari"]))
            return True
        self.v = json.loads(self.gecmis[self.sira])  # yarım kalan kanallar gitsin
        self._yer_bul()
        self._her_seyi_goster()
        return False
