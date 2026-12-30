# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Modüllerin menü komutlarının kısayollarını değiştirme; değişen kısayol ayarlar.ini'de saklanır."""
import json

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

import dil
import tema

AYARLAR, KOMUT_ARA = "Ctrl+,", "Ctrl+K"  # her modülde aynıdır, değiştirilmez


class Kisayollu:
    """Menü komutlarının kısayolları değiştirilebilen pencere."""
    VERI = None
    KISAYOL = "kisayollar/ayzit"  # ayarlar.ini'deki yeri
    ESKI_ADLAR = {}  # adı değişen komutlar: eskisi -> yenisi
    CALAN = frozenset()  # tek başına nota çalan tuşlar

    def _ini(self, ad, yeni=None):
        """ayarlar.ini'deki JSON değer; yeni verilirse yazılır."""
        if not self.VERI:
            return yeni
        a = QSettings(str(self.VERI / "ayarlar.ini"), QSettings.IniFormat)
        if yeni is not None:
            a.setValue(ad, json.dumps(yeni))
        try:
            return json.loads(a.value(ad) or "null")
        except (ValueError, TypeError):
            return None

    def _kisayol_kur(self):
        """Menülerdeki komutları toplar, saklanan kısayolları uygular."""
        self.komutlar = {}

        def topla(m, menu):
            for e in m.actions():
                if e.menu():
                    topla(e.menu(), menu)
                elif e.text() and not e.isSeparator():
                    self.komutlar.setdefault(f"{menu}/{e.text().replace('&', '').rstrip('.')}", e)
        for a in self.menuBar().actions():
            if a.text() != "&Hazır ayarlar":  # içi her açılışta yeniden dolar
                topla(a.menu(), a.text().replace("&", ""))
        self.ilk_kisayol = {k: e.shortcut().toString() for k, e in self.komutlar.items()}
        for k, t in (self._ini(self.KISAYOL) or {}).items():
            if k not in self.komutlar:  # komut başka menüye taşındıysa kullanıcının verdiği kısayol kaybolmasın
                ad = k.split("/", 1)[-1]
                L = [x for x in self.komutlar if x.split("/", 1)[1] == self.ESKI_ADLAR.get(ad, ad)]
                k = L[0] if len(L) == 1 else k
            if k in self.komutlar and isinstance(t, str) and t != KOMUT_ARA:
                self._tus_ver(k, t)

    def _tus_ver(self, k, t):
        """Düğmenin ipucunda yazan kısayol komutunkiyle aynı kalır."""
        e, eski = self.komutlar[k], self.komutlar[k].shortcut().toString()
        ipucu = e.toolTip()
        e.setShortcut(QKeySequence(t))
        if not e.icon().isNull() and ipucu != e.text().replace("&", "").rstrip("."):
            e.setToolTip((ipucu.removesuffix(f" ({eski})") if eski else ipucu) + (f" ({t})" if t else ""))

    def kisayol_ver(self, k, t):
        """Komuta kısayol verir. Başka komuttaysa ondan alınır; söylenecek bir şey varsa döndürür."""
        if t.upper() in self.CALAN:
            return f"{t} tuşu nota çalıyor. Ctrl, Alt ya da Shift ile birlikte dene."
        if t == AYARLAR:
            return f"{t} Ayarlar'ı açar. Başka bir tuş seç."
        if t == KOMUT_ARA:
            return f"{t} komut aramayı açar. Başka bir tuş seç."
        haber = None
        if t:
            if any(b.shortcut().toString() == t for b in self.findChildren(QPushButton)):
                return f"{t} ekrandaki bir düğmenin kısayolu. Başka bir tuş seç."
            for x, e in self.komutlar.items():
                if x != k and e.shortcut().toString() == t:
                    self._tus_ver(x, "")
                    haber = f"{t} artık bu komutta. \"{x.split('/', 1)[1]}\" kısayolsuz kaldı."
        self._tus_ver(k, t)
        self._kisayol_yaz()
        return haber

    def _kisayol_yaz(self):
        self._ini(self.KISAYOL, {k: e.shortcut().toString() for k, e in self.komutlar.items() if e.shortcut().toString() != self.ilk_kisayol[k]})

    def kisayollari_sifirla(self):
        for k in self.komutlar:
            self._tus_ver(k, self.ilk_kisayol[k])
        self._kisayol_yaz()


class Kisayollar(QWidget):
    """Menülerdeki komutların kısayolları. Değişen kısayol hemen geçerli olur."""

    def __init__(self, P):
        super().__init__(P)
        self.P = P
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        self.ara = QLineEdit(placeholderText="Komut ara")
        self.ara.setClearButtonEnabled(True)
        self.ara.textChanged.connect(self._suz)
        d.addWidget(self.ara)
        self.agac = QTreeWidget()
        self.agac.setHeaderLabels(["Komut", "Kısayol"])
        self.agac.setColumnWidth(0, 340)
        self.agac.setAccessibleName("Komutlar")
        self.agac.currentItemChanged.connect(lambda *_: self._secildi())
        d.addWidget(self.agac, 1)
        s = QHBoxLayout()
        self.tus = QKeySequenceEdit()
        self.tus.setAccessibleName("Yeni kısayol")
        self.tus.findChild(QLineEdit).setPlaceholderText("Buraya tıkla, tuşlara bas")
        self.tus.editingFinished.connect(self._ata)
        self.kaldir, self.ilk = QPushButton("Kaldır"), QPushButton("İlk hâli")
        self.kaldir.clicked.connect(lambda: self._yaz(""))
        self.ilk.clicked.connect(lambda: self._yaz(None))
        for o in (QLabel("Yeni kısayol", objectName="ad"), self.tus, self.kaldir, self.ilk):
            s.addWidget(o, int(o is self.tus))
        d.addLayout(s)
        s = QHBoxLayout()
        self.durum = QLabel("Komutu seç, kutuya tıkla ve tuşlara bas.", objectName="ipucu", wordWrap=True)
        hepsi = QPushButton("Hepsini ilk hâline getir")
        hepsi.clicked.connect(self._sifirla)
        s.addWidget(self.durum, 1)
        s.addWidget(hepsi)
        d.addLayout(s)
        self._doldur()

    def _doldur(self):
        self.agac.clear()
        gruplar = {}
        for kimlik, e in self.P.komutlar.items():
            menu, ad = kimlik.split("/", 1)
            if menu not in gruplar:
                gruplar[menu] = QTreeWidgetItem(self.agac, [menu, ""])
                gruplar[menu].setFlags(Qt.ItemIsEnabled)
                gruplar[menu].setExpanded(True)
            o = QTreeWidgetItem(gruplar[menu], [ad, ""])
            o.setData(0, Qt.UserRole, kimlik)
            self._satir(o, e)
        self._secildi()

    def tema_degisti(self):
        self._doldur()

    def _satir(self, o, e):
        o.setText(1, e.shortcut().toString(QKeySequence.NativeText))
        o.setForeground(1, tema.QColor(tema.VURGU if e.shortcut().toString() != self.P.ilk_kisayol[o.data(0, Qt.UserRole)] else tema.YAZI2))

    def _suz(self, m):
        m = m.casefold()
        for i in range(self.agac.topLevelItemCount()):
            g = self.agac.topLevelItem(i)
            var = False
            for j in range(g.childCount()):
                o = g.child(j)
                o.setHidden(m not in dil.ikisi(o.text(0)).casefold())
                var |= not o.isHidden()
            g.setHidden(not var)

    def kimlik(self):
        o = self.agac.currentItem()
        return o.data(0, Qt.UserRole) if o else None

    def sec(self, kimlik):
        for i in range(self.agac.topLevelItemCount()):
            for j in range(self.agac.topLevelItem(i).childCount()):
                if self.agac.topLevelItem(i).child(j).data(0, Qt.UserRole) == kimlik:
                    self.agac.setCurrentItem(self.agac.topLevelItem(i).child(j))

    def _secildi(self):
        k = self.kimlik()
        for o in (self.tus, self.kaldir, self.ilk):
            o.setEnabled(bool(k))
        self.tus.setKeySequence(self.P.komutlar[k].shortcut() if k else QKeySequence())

    def _ata(self):
        t = self.tus.keySequence().toString().split(", ")[0]
        if self.kimlik() and t and t != self.P.komutlar[self.kimlik()].shortcut().toString():
            self._yaz(t)

    def _yaz(self, t):
        """t: yeni kısayol, "" yok, None ilk hâli."""
        k = self.kimlik()
        if not k:
            return
        eski = self.P.kisayol_ver(k, self.P.ilk_kisayol[k] if t is None else t)
        self.durum.setText(eski or "Kısayol değişti.")
        self._satir(self.agac.currentItem(), self.P.komutlar[k])
        self._secildi()

    def _sifirla(self):
        self.P.kisayollari_sifirla()
        self._doldur()
        self.durum.setText("Bütün kısayollar ilk hâlinde.")
