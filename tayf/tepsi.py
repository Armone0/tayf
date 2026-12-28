# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ana menü kapatılınca Tayf'ın saatin yanında beklemesi (Ayarlar > Genel, kapalı gelir) ve oradan dönmesi; masaüstü halkasında seçilen modülün açık Tayf'a geçmesi."""
import ctypes
import sys
from pathlib import Path

from PyQt5.QtCore import QObject
from PyQt5.QtGui import QIcon
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import tema
from moduller import MODULLER, kanal


def _kanal(veri):
    return kanal(veri) + "-uyandir"


def uyandir(veri, yol=""):
    """Bekleyen Tayf varsa onu öne getirir, yol verilmişse orada açtırır. False: bekleyen yok, bu işlem kendisi açılsın."""
    s = QLocalSocket()
    s.connectToServer(_kanal(veri))
    if not s.waitForConnected(200):
        return False
    if sys.platform == "win32":
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # yoksa Windows bekleyeni öne getirmez, görev çubuğunda yanıp söner
    s.write(str(yol).encode() + b"\n")
    s.waitForDisconnected(2000)  # bekleyen okuyunca kapatır; Windows'ta erken kapanan kanalın yazısı kaybolabiliyor
    return True


class Tepsi(QObject):
    """P: ana pencere (uygulama.Pencere)."""

    def __init__(self, P, veri):
        super().__init__(P)
        self.P, self.kanal, self.bekliyor = P, _kanal(veri), False
        self.menu = QMenu()
        self.menu.addAction("Tayf'ı aç", lambda: self.don())
        self.menu.addSeparator()
        self.menu.addAction("Çık", self.cik)
        self.simge = QSystemTrayIcon(QIcon(tema.uygulama_simgesi()), self)
        self.simge.setToolTip("Tayf")
        self.simge.setContextMenu(self.menu)
        self.simge.activated.connect(lambda neden: neden in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) and self.don())
        self.simge.messageClicked.connect(lambda: self.don())
        self.sunucu = QLocalServer(self)
        self.sunucu.setSocketOptions(QLocalServer.UserAccessOption)
        self.sunucu.newConnection.connect(lambda: self._baglandi(self.sunucu, self.don))
        self.modul = QLocalServer(self)  # masaüstü halkası (simgehalka.py) seçilen modülü buraya yazar
        self.modul.setSocketOptions(QLocalServer.UserAccessOption)
        self.modul.newConnection.connect(lambda: self._baglandi(self.modul, self._modul_ac))

    def dinle(self, veri):
        self.modul.listen(kanal(veri) + "-modul")

    def _modul_ac(self, metin):
        if not metin.isdigit() or int(metin) >= len(MODULLER):
            return
        soru = QApplication.activeModalWidget()
        if soru:  # önce ona cevap verilsin
            soru.activateWindow()
            return
        if self.bekliyor:
            self._birak()
        self.P.bolume_git(int(metin))

    def gir(self):
        """Pencereleri gizleyip bekler. False: seçenek kapalı ya da saatin yanında yer yok."""
        if not self.P.ayar.value("tepside", False, bool) or not QSystemTrayIcon.isSystemTrayAvailable():
            return False
        self.bekliyor = True
        QApplication.setQuitOnLastWindowClosed(False)
        for p in self.P._moduller()[1:]:  # beklerken bilgisayar kapatılırsa iş sonraki açılışta geri gelsin
            if p and p.kaydedilmemis():
                p.kurtarma_yaz()
        self.P.restoreGeometry(self.P.menu.saveGeometry())  # dönünce menü aynı yerde açılır
        self.simge.show()
        self.P.menu.hide()
        self.sunucu.listen(self.kanal)
        if not self.P.ayar.value("tepsi_soylendi", False, bool):
            self.P.ayar.setValue("tepsi_soylendi", True)
            self.simge.showMessage("Tayf burada bekliyor", "Açmak için simgeye tıkla. Tamamen kapatmak için sağ tıkla, Çık'ı seç.", self.simge.icon(), 8000)
        return True

    def _birak(self):
        self.bekliyor = False
        self.sunucu.close()
        self.simge.hide()
        QApplication.setQuitOnLastWindowClosed(True)

    def don(self, yol=""):
        if self.bekliyor:
            self._birak()
            self.P.menu_goster()
            if yol and Path(yol).exists():
                self.P.dosya_ac(Path(yol))

    def cik(self):
        """Tamamen kapanır; kaydedilmemiş iş varsa önce sorulur."""
        if self.bekliyor:
            self._birak()
            self.P.close()
            if self.P.kapandi:
                QApplication.quit()
            elif not self.P.ekrandaki().isVisible():  # vazgeçildi
                self.P.menu_goster()

    def _baglandi(self, sunucu, islev):
        s = sunucu.nextPendingConnection()
        s.disconnected.connect(s.deleteLater)

        def oku():
            if s.canReadLine():
                metin = bytes(s.readLine(4096)).decode("utf-8", "replace").strip()
                s.disconnectFromServer()
                islev(metin)
        s.readyRead.connect(oku)
        oku()
