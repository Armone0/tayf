# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un VST3 yanı: eklentileri bulma, menüleri, penceresini açma ve denetimlerin eklenti ayarlarına bağlanması."""
import json
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFileDialog, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

import dosya
import sesefekt
import vst
import tema
from parcalar import Isci, Kaydirici

OBEK = 25  # ayar listesi bundan uzunsa alt menülere bölünür


class EklentiPaneli(QWidget):
    """VST3 çalgısının ya da efektinin paneli. AyarPaneli gibi yaz() ile dolar."""
    degisti = pyqtSignal(str, object)

    def __init__(self, P, MenuDugmesi, hedef):
        """hedef(): ("kanal" ya da "efekt", no)."""
        super().__init__(objectName="bosluk")
        self.P, self.hedef, self.a, self.o, self.son = P, hedef, {}, {}, None
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(6)
        self.durum = QLabel(objectName="ipucu", wordWrap=True)
        d.addWidget(self.durum)
        self.ac = QPushButton(tema.simge("tasarim"), " Eklentinin penceresini aç")
        self.ac.clicked.connect(self._ac)
        d.addWidget(self.ac)
        self.ekle = MenuDugmesi(tema.simge("yeni"), "Denetim ekle")
        self.ekle.setToolTip("Eklentinin bir ayarını buraya getirir; otomasyona ve MIDI düğmesine bağlanabilir")
        m = QMenu(self.ekle)
        m.aboutToShow.connect(lambda: self._doldur(m))
        tema.menu_tak(self.ekle, m)
        d.addWidget(self.ekle)
        self.alan = QVBoxLayout()
        self.alan.setSpacing(2)
        d.addLayout(self.alan)

    def _bilgi(self):
        return self.P.motor.eklenti.get(self.hedef()) or {}

    def yaz(self, ayar):
        self.a = ayar
        adlar = {k: ad for k, ad, _ in self._bilgi().get("ayarlar", ())}
        bag = [(f"p{i}", k, adlar.get(k, k.replace("_", " ").capitalize())) for i, k in enumerate(ayar.get("bag") or (), 1) if k]
        if (self.hedef(), bag) != self.son:
            self.son = self.hedef(), bag
            while self.alan.count():
                w = self.alan.takeAt(0).widget()
                w.hide()
                w.deleteLater()
            self.o = {}
            for ad, _, etiket in bag:
                o = self.o[ad] = Kaydirici(etiket[:16], 0, 1000, 1, 0, arac=True, birim="%", bolen=10)
                o.ad.setToolTip(etiket)
                o.degisti.connect(lambda v, ad=ad: self.degisti.emit(ad, int(v)))
                o.setContextMenuPolicy(Qt.CustomContextMenu)
                o.customContextMenuRequested.connect(lambda yer, o=o, ad=ad: self._menu(ad, o.mapToGlobal(yer)))
                self.alan.addWidget(o)
        for ad, o in self.o.items():
            o.yaz(ayar[ad])
        self.goster()

    def goster(self):
        """Eklentinin şu anki durumu."""
        b, var = self._bilgi(), bool(self.a.get("yol"))
        hata, hazir = b.get("hata"), b.get("hazir")
        self.durum.setText("Eklenti seçilmedi." if not var else hata if hata else f"{Path(self.a['yol']).stem} açık" if hazir else "Eklenti açılıyor...")
        self.ac.setText(" Yeniden yükle" if hata else " Eklentinin penceresini kapat" if b.get("acik") else " Eklentinin penceresini aç")
        self.ac.setEnabled(var and bool(hazir))
        self.ekle.setEnabled(bool(b.get("ayarlar")) and "" in (self.a.get("bag") or [""]))

    def _ac(self):
        b = self._bilgi()
        if b.get("hata"):
            self.P.motor.eklentiye(self.hedef(), "yenile")
        else:
            self.P.motor.eklentiye(self.hedef(), "pencere", not b.get("acik"))

    def _doldur(self, m):
        m.clear()
        l = [x for x in self._bilgi().get("ayarlar", ()) if x[0] not in self.a["bag"]]
        for i in range(0, len(l), OBEK):
            p = l[i:i + OBEK]
            a = m if len(l) <= OBEK else m.addMenu(f"{p[0][1]} - {p[-1][1]}")
            for k, ad, v in p:
                a.addAction(ad, lambda k=k, v=v: self.bagla(k, v))

    def bagla(self, k, v):
        """Boş denetimi eklentinin k ayarına bağlar; değeri eklentideki değerden başlar."""
        bag = list(self.a["bag"])
        if "" in bag and k not in bag:
            i = bag.index("")
            bag[i] = k
            self.a[f"p{i + 1}"] = round(v * 1000)
            self.degisti.emit("bag", bag)
            self.yaz(self.a)

    def _menu(self, ad, yer):
        self.P.ayar_menusu([*self.hedef(), ad], yer)
        m = self.P.ayar_menu
        m.addSeparator()
        m.addAction("Denetimi kaldır", lambda: self.coz(ad))

    def coz(self, ad):
        bag = list(self.a["bag"])
        bag[int(ad[1:]) - 1] = ""
        self.degisti.emit("bag", bag)
        self.yaz(self.a)


class Eklentili:
    """Korkut penceresinin VST3 işlevleri."""

    def _eklenti_kur(self):
        self.eklentiler, self.eklenti_ek, self.tarama_dur = {}, [], False
        d = self._eklenti_dosyasi()
        if d and d.is_file():
            try:
                x = json.loads(d.read_text(encoding="utf8"))
                self.eklentiler, self.eklenti_ek = dict(x["l"]), [str(y) for y in x["ek"]]
            except (ValueError, KeyError, OSError, TypeError):
                pass  # bozuk liste yeniden taranır
        self.motor.eklenti_klasorleri(self.eklenti_ek)
        self.tarama_isci = Isci(self, False)
        self.tarama_isci.bitti.connect(self._tarandi)
        self.tarama_isci.hata.connect(lambda _, m: self.haber(f"Eklentiler taranamadı: {m}"))
        self.taraniyor.connect(lambda i, n, ad: self.bildir(f"Eklentiler taranıyor: {i}/{n} {ad}", dugme=("Durdur", self._taramayi_durdur)) or self.bildirim_sure.stop())

    def _eklenti_dosyasi(self):
        return Path(self.VERI) / "eklentiler.json" if self.VERI else None

    def _eklenti_menusu(self, m, calgi, islev):
        """islev(yol, ad)"""
        m.clear()
        l = sorted(((x["ad"], x["yapan"], y) for y, e in self.eklentiler.items() for x in e["l"] if x["calgi"] == calgi), key=lambda x: x[0].casefold())
        yapanlar = sorted({x[1] for x in l}, key=str.casefold)
        for yapan in yapanlar if len(l) > OBEK else [None]:
            a = m if yapan is None else m.addMenu(yapan or "Yapanı belli değil")
            for ad, y, yol in l:
                if yapan in (None, y):
                    a.addAction(ad, lambda yol=yol, ad=ad: islev(yol, ad)).setToolTip(yol)
        if not l:
            m.addAction("Eklenti bulunamadı" if self.eklentiler else "Eklentiler daha aranmadı").setEnabled(False)
        m.addSeparator()
        m.addAction(tema.simge("ara"), "Eklentileri ara", self.eklentileri_tara)
        m.addAction(tema.simge("klasor"), "Aranacak klasör ekle...", self.eklenti_klasoru_sor)
        bozuk = [(Path(y).stem, e["hata"]) for y, e in self.eklentiler.items() if e["hata"]]
        if bozuk:
            a = m.addMenu(f"Açılamayanlar ({len(bozuk)})")
            for ad, h in bozuk:
                a.addAction(f"{ad}: {h[:70]}").setEnabled(False)

    def eklenti_klasoru_sor(self):
        k = QFileDialog.getExistingDirectory(self, "VST3 eklentilerinin klasörü")
        if k and k not in self.eklenti_ek:
            self.eklenti_ek.append(k)
            self.eklentileri_tara()

    def eklentileri_tara(self):
        self.tarama_dur = False
        self.motor.eklenti_klasorleri(self.eklenti_ek)
        ek, eski = list(self.eklenti_ek), {y: e for y, e in self.eklentiler.items() if not e["hata"]}  # açılamayanlar yeniden denenir

        def ilerle(i, n, ad):
            self.taraniyor.emit(i, n, ad)
            return not self.tarama_dur
        self.tarama_isci.ekle("tara", lambda: vst.tara(ek, eski, ilerle))

    def _taramayi_durdur(self):
        self.tarama_dur = True

    def _tarandi(self, _, l):
        self.eklentiler = l
        d = self._eklenti_dosyasi()
        if d:
            d.parent.mkdir(parents=True, exist_ok=True)
            dosya.bayt_yaz(d, json.dumps({"l": l, "ek": self.eklenti_ek}, ensure_ascii=False).encode())
        n, c = sum(len(e["l"]) for e in l.values()), sum(x["calgi"] for e in l.values() for x in e["l"])
        self.bildir(f"✓ {n} VST3 eklentisi bulundu: {c} çalgı, {n - c} efekt" if n else "VST3 eklentisi bulunamadı. Eklentilerin başka yerdeyse klasörünü ekle.")

    def eklenti_efekti(self, yol, ad):
        self.efekt_ekle("eklenti", **self.eklenti_ayari(yol, ad))

    @staticmethod
    def eklenti_ayari(yol, ad):
        return {"yol": yol, "ad": ad, "durum": "", "bag": [""] * vst.DENETIM}

    def _eklentileri_yurut(self):
        """Motordan gelen haberler: pencerede değişen ayarlar projeye yazılır."""
        yeni = self.motor.eklenti_al()
        for (tur, no), b in yeni.items():
            if b["durum"]:
                k = next((x for x in (self.v["kanallar"] if tur == "kanal" else (e for _, e in sesefekt.efektler(self.v))) if x["id"] == no and x["tur"] == "eklenti"), None)
                if k and k["ayar"].get("durum") != b["durum"]:
                    k["ayar"]["durum"] = b["durum"]
                    self.degisti(notalar=False)
        if yeni:
            for l in (self.k_paneller, self.e_paneller):
                p = l.get("eklenti")
                if p and p.isVisible():
                    p.yaz(p.a)
