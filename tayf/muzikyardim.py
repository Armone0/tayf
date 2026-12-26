# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un yardımcı pencereleri: şablonlar, proje notları, düzen önerisi, geçmiş listesi, kısayollar, ses ayarları."""
import json
import re
from pathlib import Path

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout

import beste
import motor
import oneri
import tema
from muzikefekt import dosya_adi
from muzikparca import Sor

EN_UZUN_NOT = 20000
CALAN_TUSLAR = set("ZSXDCVGBHNJMQ2W3ER5T6Y7UI9O0P")  # bilgisayar klavyesiyle nota çalan tuşlar


class Notlar(QDialog):
    """Projeyle birlikte saklanan yazı. Açıkken çalışma sürer."""

    def __init__(self, P):
        super().__init__(P)
        self.P = P
        self.setWindowTitle("Proje notları")
        self.resize(420, 360)
        d = QVBoxLayout(self)
        self.yazi = QPlainTextEdit(placeholderText="Söz, akor, yapılacaklar... Projeyle birlikte kaydedilir.")
        self.yazi.setAccessibleName("Proje notları")
        self.yazi.textChanged.connect(self._yaz)
        d.addWidget(self.yazi)
        self.goster()

    def goster(self):
        m = self.P.v.get("not", "")
        if m != self.yazi.toPlainText():
            self.yazi.blockSignals(True)
            self.yazi.setPlainText(m)
            self.yazi.blockSignals(False)

    def _yaz(self):
        self.P.v["not"] = self.yazi.toPlainText()[:EN_UZUN_NOT]
        self.P.degisti(notalar=False, bekle=True)


class Gecmis(QDialog):
    """Yapılan adımlar; tıklanan adıma dönülür. Sonrakiler yeni bir değişiklik yapılana kadar durur."""

    def __init__(self, P):
        super().__init__(P)
        self.P, self.adlar = P, {}
        self.setWindowTitle("Geçmiş")
        self.resize(360, 460)
        d = QVBoxLayout(self)
        self.liste = QListWidget()
        self.liste.setAccessibleName("Geçmiş")
        self.liste.itemClicked.connect(lambda _: self._git())
        self.liste.itemActivated.connect(lambda _: self._git())
        d.addWidget(self.liste)
        d.addWidget(QLabel("Bir adıma tıkla, proje o hâline döner.", objectName="ipucu"))
        self.goster()

    def goster(self):
        l = oneri.adimlar(self.P.gecmis, self.adlar)
        self.liste.clear()
        self.liste.addItems(l)
        for i in range(self.P.sira + 1, len(l)):
            self.liste.item(i).setForeground(tema.QColor(tema.YAZI3))
        self.liste.setCurrentRow(self.P.sira)
        self.liste.scrollToItem(self.liste.currentItem(), QAbstractItemView.EnsureVisible)

    def _git(self):
        i = self.liste.currentRow()
        self.P.adim()  # yazılmayı bekleyen değişiklik önce kendi adımını alsın
        if i != self.P.sira:
            self.P.gecmise_git(i - self.P.sira)


class Kisayollar(QDialog):
    """Menülerdeki komutların kısayolları. Değişen kısayol hemen geçerli olur."""

    def __init__(self, P):
        super().__init__(P)
        self.P = P
        self.setWindowTitle("Kısayolları değiştir")
        self.resize(560, 560)
        d = QVBoxLayout(self)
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
                o.setHidden(m not in o.text(0).casefold())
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


class SesAyarlari(QDialog):
    """Ses çıkışı ve gecikme; seçilince hemen geçerli olur."""

    def __init__(self, P):
        super().__init__(P)
        self.P = P
        self.setWindowTitle("Ses ayarları")
        self.setMinimumWidth(420)
        a = P.ses_ayari()
        d = QVBoxLayout(self)
        self.aygit, self.tampon = QComboBox(), QComboBox()
        self.aygit.addItem("Windows'un seçtiği", "")
        for ad in motor.aygitlar():
            self.aygit.addItem(ad, ad)
        if a["aygit"] and self.aygit.findData(a["aygit"]) < 0:
            self.aygit.addItem(f"{a['aygit']} (takılı değil)", a["aygit"])
        self.aygit.setCurrentIndex(self.aygit.findData(a["aygit"]))
        for ad, (_, ipucu) in motor.TAMPONLAR.items():
            self.tampon.addItem(f"{ad}: {ipucu}", ad)
        self.tampon.setCurrentIndex(self.tampon.findData(a["tampon"]))
        for ad, o in (("Ses çıkışı", self.aygit), ("Gecikme", self.tampon)):
            s = QHBoxLayout()
            e = QLabel(ad, objectName="ad")
            e.setFixedWidth(90)
            o.setAccessibleName(ad)
            o.setMinimumWidth(260)
            o.activated.connect(lambda _: P.ses_ayari({"aygit": self.aygit.currentData(), "tampon": self.tampon.currentData()}))
            s.addWidget(e)
            s.addWidget(o, 1)
            d.addLayout(s)
        d.addWidget(QLabel("Ses çıtlıyorsa \"Güvenli\"yi seç. Klavyeyle çalarken ses geç geliyorsa \"Kısa\"yı dene.", objectName="ipucu", wordWrap=True))
        d.addStretch(1)


class Yardimcili:
    """Muzik penceresinin yardımcı işlevleri."""

    def _ayar(self, ad, yeni=None):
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

    def _pencere(self, ad, sinif):
        """Bir kez kurulan, açık kalabilen yardımcı pencere."""
        p = getattr(self, ad, None)
        if not p:
            p = sinif(self)
            setattr(self, ad, p)
        p.goster()
        p.show()
        p.raise_()
        return p

    def notlar_ac(self):
        self._pencere("p_not", Notlar).yazi.setFocus()

    def gecmis_ac(self):
        self._pencere("p_gecmis", Gecmis)

    def _yardimcilari_goster(self):
        for p in (getattr(self, "p_not", None), getattr(self, "p_gecmis", None)):
            if p and p.isVisible():
                p.goster()

    # --- şablonlar ---

    def _sablon_klasoru(self):
        return self.VERI / "sablonlar" if self.VERI else None

    def sakli_sablonlar(self):
        k = self._sablon_klasoru()
        return sorted(k.glob("*" + beste.UZANTI), key=lambda y: y.stem.casefold()) if k and k.is_dir() else []

    def _sablon_menusu(self, m):
        m.clear()
        for ad in oneri.SABLONLAR:
            m.addAction(ad, lambda ad=ad: self.sablon_ac(ad))
        l = self.sakli_sablonlar()
        if l:
            m.addSeparator()
            for y in l:
                m.addAction(y.stem, lambda y=y: self.sablon_ac(y))
            s = m.addMenu("Sakladığım şablonu sil")
            for y in l:
                s.addAction(y.stem, lambda y=y: self.sablon_sil(y))
        m.addSeparator()
        m.addAction("Bu projeyi şablon olarak sakla...", self.sablon_sakla_sor)

    def sablon_ac(self, ad):
        """ad: hazır şablonun adı ya da saklananın yolu. Proje yeni ve adsız açılır."""
        if not self.birakilabilir():
            return
        if isinstance(ad, Path):
            d = []
            if self._dene("Şablon açılamadı", lambda: d.append(beste.ac(ad))):
                self.belge(*d[0], ad.stem)
        else:
            self.belge(oneri.sablon(ad), {}, "Yeni müzik")
            self.haber("Şablon açıldı. Ritim, Bas, Akorlar ve Ezgi desenleri doldurulmayı bekliyor.")

    def sablon_sakla_sor(self):
        ad, tamam = Sor.metin(self, "Şablon olarak sakla", "Adı:", self.ad)
        if tamam:
            self.sablon_sakla(ad)

    def sablon_sakla(self, ad):
        ad, k = dosya_adi(ad), self._sablon_klasoru()
        if ad and k and self._dene("Saklanamadı", lambda: (k.mkdir(parents=True, exist_ok=True), beste.kaydet(self.v, self.ornekler, k / (ad + beste.UZANTI)))):
            self.haber(f"\"{ad}\" saklandı. Dosya menüsünde \"Şablondan yeni\" altında.")

    def sablon_sil(self, y):
        s = QMessageBox(QMessageBox.Question, "Şablonu sil", f"\"{y.stem}\" sakladığın şablonlardan silinsin mi?", parent=self)
        sil = s.addButton("Sil", QMessageBox.AcceptRole)
        s.setDefaultButton(s.addButton("Vazgeç", QMessageBox.RejectRole))
        s.exec_()
        if s.clickedButton() is sil and self._dene("Silinemedi", y.unlink):
            self.haber("Şablon silindi. Ondan açtığın projeler etkilenmez.")

    # --- düzen önerisi ---

    def _oneri_menusu(self, m):
        m.clear()
        for ad, l in oneri.BICIMLER.items():
            m.addAction(ad, lambda ad=ad: self.duzen_oner(ad)).setToolTip(", ".join(f"{b} {n}" for b, n, *_ in l))
        m.setToolTipsVisible(True)

    def duzen_oner(self, ad):
        try:
            once = json.dumps(self.v)
            l = oneri.duzen_kur(self.v, ad)
        except ValueError as e:
            self.v = json.loads(once)
            self.haber(str(e))
            return
        self._duzen_isi(lambda: None)
        self.kip(True)
        self.git(0.0, True)
        self.haber(f"Yeni düzen: {', '.join(f'{b} {n}' for b, n in l)} ölçü. Eski düzen yerinde duruyor.")

    # --- kısayollar ---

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
            topla(a.menu(), a.text().replace("&", ""))
        self.ilk_kisayol = {k: e.shortcut().toString() for k, e in self.komutlar.items()}
        for k, t in (self._ayar("muzik/kisayollar") or {}).items():
            if k in self.komutlar and isinstance(t, str):
                self.komutlar[k].setShortcut(QKeySequence(t))

    def kisayol_ver(self, k, t):
        """Komuta kısayol verir. Başka komuttaysa ondan alınır; söylenecek bir şey varsa döndürür."""
        if t.upper() in CALAN_TUSLAR:
            return f"{t} tuşu nota çalıyor. Ctrl, Alt ya da Shift ile birlikte dene."
        haber = None
        if t:
            if any(b.shortcut().toString() == t for b in self.findChildren(QPushButton)):
                return f"{t} piyanodaki araçların kısayolu. Başka bir tuş seç."
            for x, e in self.komutlar.items():
                if x != k and e.shortcut().toString() == t:
                    e.setShortcut(QKeySequence())
                    haber = f"{t} artık bu komutta. \"{x.split('/', 1)[1]}\" kısayolsuz kaldı."
        self.komutlar[k].setShortcut(QKeySequence(t))
        self._kisayol_yaz()
        return haber

    def _kisayol_yaz(self):
        self._ayar("muzik/kisayollar", {k: e.shortcut().toString() for k, e in self.komutlar.items() if e.shortcut().toString() != self.ilk_kisayol[k]})
        self._ipuclarini_yaz()

    def _ipuclarini_yaz(self):
        """Üst çubuktaki düğmelerin ipucunda yazan kısayol komutunkiyle aynı kalsın."""
        for e in self.komutlar.values():
            if e.toolTip() != e.text().replace("&", "").rstrip(".") and not e.icon().isNull():
                t = e.shortcut().toString()
                e.setToolTip(re.sub(r" \([^()]*\)$", "", e.toolTip()) + (f" ({t})" if t else ""))

    def kisayollari_sifirla(self):
        for k, e in self.komutlar.items():
            e.setShortcut(QKeySequence(self.ilk_kisayol[k]))
        self._kisayol_yaz()

    def kisayollari_degistir(self):
        Kisayollar(self).exec_()

    # --- ses ayarları ---

    def ses_ayari(self, yeni=None):
        """{"aygit": "" ya da ad, "tampon": motor.TAMPONLAR'daki ad}; yeni verilirse saklanır ve motora yollanır."""
        a = self._ayar("muzik/ses", yeni) or {}
        a = {"aygit": str(a.get("aygit", "")), "tampon": a.get("tampon") if a.get("tampon") in motor.TAMPONLAR else motor.TAMPON}
        if yeni:
            self.motor.ses_ayari(a)
        return a

    def ses_ayarlari_ac(self):
        SesAyarlari(self).exec_()
