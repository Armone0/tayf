# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün kaynak penceresi: listedeki bir videoyu ayrıca izleyip istenen parçasını zaman çizgisine koyma."""
from PyQt5.QtCore import QElapsedTimer, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QShortcut, QToolButton, QVBoxLayout

import tema
import video
from motor import Calar
from ses import HIZ
from videocizgi import Cizgi, Ekran, KareIsci, sure_yazi

HEDEFLER = {"ikisi": "Görüntü ve ses", "goruntu": "Yalnız görüntü", "ses": "Yalnız ses"}
YERLER = (("araya", "Araya ekle", "Çubuğun durduğu yere girer, sonrası ileri kayar ( , )", ","), ("ustune", "Üzerine yaz", "Çubuktan başlayarak alttaki görüntünün yerine geçer, videonun kalanı yerinden oynamaz ( . )", "."),
          ("sona", "Sona ekle", "Zaman çizgisinin sonuna eklenir", None), ("katman", "Üst katmana", "Çubuğun durduğu yerden başlayan üst katman olur", None))


class _Cubuk(Cizgi):
    """Tek videonun zaman çizgisi: yalnız gezilir."""

    def oge(self, yer):
        return None

    elmas_bul = kenar_bul = oge


class Kaynak(QDialog):
    """secildi(yol, bas, son, ne, nereye): bas ve son videonun saniyesi."""
    secildi = pyqtSignal(str, float, float, str, str)

    def __init__(self, P, yol):
        super().__init__(P, Qt.Tool)
        self.P, self.yol, self.kare, self.caliyor, self.calar = P, yol, 0, False, None
        self.p = video.bos()
        self.p["medya"] = dict(P.p["medya"])
        video.klip_ekle(self.p, yol, self.p["medya"][yol])
        self.tepeler, self.kucukler, self.bozuk = P.tepeler, P.kucukler, {}
        self.setWindowTitle(f"Parça seç: {video.adi(self.p['medya'], yol)}")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(720, 560)
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 10)
        d.setSpacing(6)
        self.ekran, self.cizgi, self.zaman, self.bilgi = Ekran(), _Cubuk(self), QLabel(objectName="lcd"), QLabel(objectName="ipucu")
        self.zaman.setFixedSize(110, 26)
        self.zaman.setAlignment(Qt.AlignCenter)
        d.addWidget(self.ekran, 1)
        d.addWidget(self.cizgi)
        s = QHBoxLayout()
        s.setContentsMargins(10, 0, 10, 0)
        s.addWidget(self.zaman)
        self.cal_d = QToolButton(autoRaise=True, icon=tema.simge("cal"), toolTip="Oynat ya da duraklat (Boşluk)")
        self.cal_d.setAccessibleName("Oynat ya da duraklat")
        self.cal_d.setIconSize(QSize(18, 18))
        self.cal_d.clicked.connect(self.cal)
        s.addWidget(self.cal_d)
        for ad, uc, ipucu in (("Başı burası", 0, "Alınacak parçanın başı (I)"), ("Sonu burası", 1, "Alınacak parçanın sonu (O)")):
            b = QPushButton(ad, toolTip=ipucu)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, u=uc: self.isaretle(u))
            s.addWidget(b)
        s.addWidget(self.bilgi, 1)
        d.addLayout(s)
        s = QHBoxLayout()
        s.setContentsMargins(10, 0, 10, 0)
        self.ne = QComboBox()
        self.ne.setAccessibleName("Ne alınsın")
        for a, ad in HEDEFLER.items():
            if a != "ses" or self.p["medya"][yol]["ses"]:
                self.ne.addItem(ad, a)
        s.addWidget(self.ne)
        s.addStretch(1)
        self.dugmeler = {}
        for a, ad, ipucu, tus in YERLER:
            b = self.dugmeler[a] = QPushButton(ad, toolTip=ipucu)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, a=a: self.gonder(a))
            s.addWidget(b)
            if tus:
                QShortcut(QKeySequence(tus), self, lambda a=a: self.dugmeler[a].click())
        self.dugmeler["araya"].setObjectName("ana")
        d.addLayout(s)
        self.ne.currentIndexChanged.connect(self._goster)
        for tus, islev in (("Space", self.cal), ("I", lambda: self.isaretle(0)), ("O", lambda: self.isaretle(1)), ("Left", lambda: self.git(self.kare - 1)), ("Right", lambda: self.git(self.kare + 1)),
                           ("Shift+Left", lambda: self.git(self.kare - round(self.p["fps"]))), ("Shift+Right", lambda: self.git(self.kare + round(self.p["fps"]))), ("Home", lambda: self.git(0)), ("End", lambda: self.git(video.toplam(self.p) - 1))):
            QShortcut(QKeySequence(tus), self, islev)
        self.calinan = video.Calinan()
        self.calinan.p, self.calinan.sesler = self.p, P.depo.sesler
        self.isci = KareIsci(self)
        self.isci.hafif = P.kare_isci.hafif
        self.isci.hazir.connect(lambda i, im: self.ekran.goster(im) if i == self.kare or self.caliyor else None)
        self.saat, self.t = QElapsedTimer(), QTimer(self, interval=8, timeout=self._yurut)
        self.t.setTimerType(Qt.PreciseTimer)
        self.cizgi.git.connect(self.git)
        self.cizgi.yaz(self.p)
        self._goster()

    def showEvent(self, e):
        super().showEvent(e)
        self.cizgi.yakinlas(0)
        self.git(self.kare)

    def _goster(self):
        a, b = video.aralik(self.p) or (0, video.toplam(self.p))
        self.bilgi.setText(f"Alınacak: {sure_yazi(b - a, self.p['fps'])}" + ("" if self.p["aralik"] else " (tamamı)"))
        for ad in ("araya", "ustune", "sona"):
            self.dugmeler[ad].setVisible(self.ne.currentData() != "ses")
        self.dugmeler["katman"].setText("Çubuğun yerine" if self.ne.currentData() == "ses" else "Üst katmana")

    def isaretle(self, uc):
        a, b = self.p["aralik"] or [0, None]
        self.p["aralik"] = [self.kare, b if b and b > self.kare else None] if uc == 0 else [a if a <= self.kare else 0, self.kare + 1]
        self.cizgi.yaz(self.p)
        self._goster()

    def gonder(self, nereye):
        self.dur()
        a, b = video.aralik(self.p) or (0, video.toplam(self.p))
        self.secildi.emit(self.yol, a / self.p["fps"], b / self.p["fps"], self.ne.currentData(), nereye)

    # ---------- oynatma ----------

    def _boyut(self):
        return video.sigdir(self.p["en"], self.p["boy"], 960, 540)

    def git(self, i):
        self.kare = max(0, min(i, video.toplam(self.p) - 1))
        if self.caliyor:
            self._baslat()
        self.isci.iste(self.p, self._boyut(), self.kare, self.caliyor)
        self._yaz()

    def _yaz(self):
        self.cizgi.kareyi_yaz(self.kare, True)
        self.zaman.setText(sure_yazi(self.kare, self.p["fps"]))

    def _baslat(self):
        self.bas = video.kare_ornek(self.p, self.kare)
        self.saat.start()
        self.calinan.git(self.bas, True)

    def cal(self):
        if self.caliyor:
            self.dur()
            return
        self.P.dur()
        if self.calar is None:
            self.calar = Calar(self.calinan, self)
            self.calar.start()
        if self.kare >= video.toplam(self.p) - 1:
            self.kare = 0
        self.caliyor = True
        self.cal_d.setIcon(tema.simge("duraklat"))
        self.git(self.kare)
        self.t.start()

    def dur(self):
        if self.caliyor:
            self.caliyor = False
            self.t.stop()
            self.calinan.git(0, False)
            self.cal_d.setIcon(tema.simge("cal"))
            self.git(self.kare)

    def _yurut(self):
        tik, no = self.calar.duyulan()
        if self.calar.isFinished():
            tik, no = self.bas + self.saat.elapsed() * HIZ // 1000, self.calinan.no
        if no != self.calinan.no:
            return
        i = int(tik * self.p["fps"] / HIZ + 1e-6)
        if i >= video.toplam(self.p):
            self.dur()
        elif i != self.kare:
            self.kare = i
            if im := self.isci.al(i):
                self.ekran.goster(im)
            self._yaz()

    def done(self, r):
        self.kapa()
        super().done(r)

    def closeEvent(self, e):
        self.kapa()
        super().closeEvent(e)

    def kapa(self):
        self.dur()
        self.isci.kapat()
        if self.calar:
            self.calar.kapat()
            self.calar = None
