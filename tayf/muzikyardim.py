# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un yardımcı pencereleri: şablonlar, proje notları, düzen önerisi, geçmiş listesi, ses ayarları."""
import json
from pathlib import Path

from PyQt5.QtWidgets import QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPlainTextEdit, QVBoxLayout, QWidget

import beste
import motor
import oneri
import tema
from kisayol import Kisayollu
from muzikefekt import dosya_adi
from muzikparca import Sor

EN_UZUN_NOT = 20000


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


def ses_ayari(ayar, yeni=None):
    """{"aygit": "" ya da ad, "tampon": motor.TAMPONLAR'daki ad}. ayar: Kisayollu._ayar gibi okuyup yazan işlev."""
    a = ayar("muzik/ses", yeni) or {}
    return {"aygit": str(a.get("aygit", "")), "tampon": a.get("tampon") if a.get("tampon") in motor.TAMPONLAR else motor.TAMPON}


class SesAyarlari(QWidget):
    """Ses çıkışı ve gecikme; seçilince hemen geçerli olur. P: ses_ayari() işlevi olan."""

    def __init__(self, P):
        super().__init__(P if isinstance(P, QWidget) else None)
        a = P.ses_ayari()
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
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
    _ayar = Kisayollu._ini
    KISAYOL, CALAN = "muzik/kisayollar", frozenset("ZSXDCVGBHNJMQ2W3ER5T6Y7UI9O0P")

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
            self.haber("Şablon açıldı, çalmaya hazır. Boş desenleri doldurup düzene ekleyebilirsin.")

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

    def tema_degisti(self):
        self.kanal_goster(True)

    # --- ses ayarları ---

    def ses_ayari(self, yeni=None):
        """Yeni verilirse saklanır ve motora yollanır."""
        a = ses_ayari(self._ayar, yeni)
        if yeni:
            self.motor.ses_ayari(a)
        return a
