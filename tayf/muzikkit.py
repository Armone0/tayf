# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un örnekleyici yanı: davul pedleri, SoundFont ve SFZ alma, kayıtlardan çalgı kurma, saklanan sesler, sesler arasında arama."""
import io
import json
import re
import zipfile
from pathlib import Path

from PyQt5.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen
from PyQt5.QtWidgets import QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import beste
import calgi
import dil
import dosya
import vst
import kayitli
import ses
import tema
from muzikparca import MenuDugmesi, Sor, _yaz
from parcalar import Kaydirici

COK_KAYITLI = (".sf2", ".sfz")
SAKLI_UZANTI = ".tmzs"
PED_TUS = "ZSXDCVGBHNJMQ2W3"  # pedi çalan bilgisayar tuşu


# --- davul pedleri ---

class PedAlani(QWidget):
    """4x4 ped. İlk ped sol alttadır. Pedin üstüne basınca yavaş, altına basınca güçlü çalar."""
    basildi, birakildi, menu, dosya = pyqtSignal(int, int), pyqtSignal(int), pyqtSignal(int, object), pyqtSignal(int, str)

    def __init__(self):
        super().__init__()
        self.pedler, self.sec, self.basili = [], 0, None
        self.setFixedHeight(232)
        self.setMinimumWidth(220)
        self.setAcceptDrops(True)
        self.setAccessibleName("Davul pedleri")
        self.setToolTip("Tıkla: çal ve seç. Pedin altına doğru daha güçlü çalar. Sağ tıkla: menü. Ses dosyası bırakabilirsin.")

    def yer(self, i):
        g, y = (self.width() - 18) / 4, (self.height() - 18) / 4
        return QRectF((i % 4) * (g + 6), (3 - i // 4) * (y + 6), g, y)

    def hangi(self, p):
        return next((i for i in range(calgi.PEDLER) if self.yer(i).contains(p)), None)

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        for i in range(calgi.PEDLER):
            p, r = self.pedler[i] if i < len(self.pedler) else calgi.PED, self.yer(i).adjusted(1, 1, -1, -1)
            c.setPen(QPen(QColor(tema.VURGU if i == self.sec else tema.CIZGI), 1.6 if i == self.sec else 1))
            c.setBrush(QColor(tema.VURGU if i == self.basili else tema.gri("#3a3a3a") if p["tur"] else tema.GIRDI))
            c.drawRoundedRect(r, 5, 5)
            koyu = i == self.basili
            _yaz(c, r.adjusted(5, 3, -4, -r.height() / 2), PED_TUS[i], 10, tema.VURGU_YAZI if koyu else tema.YAZI3)
            _yaz(c, r.adjusted(5, r.height() / 2 - 4, -4, -2), p["ad"], 11, tema.VURGU_YAZI if koyu else tema.YAZI)

    def mousePressEvent(self, e):
        i = self.hangi(e.localPos())
        if i is None:
            return
        self.sec = i
        if e.button() == Qt.RightButton:
            self.basildi.emit(i, 0)
            self.menu.emit(i, e.globalPos())
        elif e.button() == Qt.LeftButton:
            r = self.yer(i)
            self.basili = i
            self.basildi.emit(i, int(40 + 87 * (e.localPos().y() - r.y()) / r.height()))
        self.update()

    def mouseReleaseEvent(self, _):
        if self.basili is not None:
            i, self.basili = self.basili, None
            self.birakildi.emit(i)
            self.update()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(Path(u.toLocalFile()).suffix.lower() in ses.ACILAN for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        i = self.hangi(e.posF())
        for k, u in enumerate(e.mimeData().urls() if i is not None else ()):
            if i + k < calgi.PEDLER and Path(u.toLocalFile()).suffix.lower() in ses.ACILAN:
                self.dosya.emit(i + k, u.toLocalFile())
        e.acceptProposedAction()


class PedPaneli(QWidget):
    """Kit kanalının ayarları: pedler ve seçili pedin sesi. AyarPaneli gibi yaz() ile dolar."""

    def __init__(self, P, satir):
        super().__init__(objectName="bosluk")
        self.P, self.o = P, {}
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(4)
        self.alan = PedAlani()
        self.alan.basildi.connect(self._bas)
        self.alan.birakildi.connect(lambda i: P.nota_birak(calgi.PED_ILK + i) if calgi.PED_ILK + i in P.basili else None)
        self.alan.menu.connect(self._menu)
        self.alan.dosya.connect(self.dosya_koy)
        d.addWidget(self.alan)
        d.addSpacing(4)
        self.ses = MenuDugmesi(objectName="calgi")
        self.ses.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.ses.setToolTip("Bu pedde çalacak ses")
        tema.menu_tak(self.ses, P._hazir_menusu(QMenu(self.ses), self.ses_sec, True, kit=False))
        d.addWidget(self.ses)
        for ad, etiket, az, cok, ilk in (("duzey", "Düzey", 0, 125, 100), ("pan", "Yön", -100, 100, 0), ("perde", "Perde (yarım ses)", -48, 48, 0)):
            o = self.o[ad] = Kaydirici(dil.c(etiket, "ses"), az, cok, 1, ilk, arac=ad == "duzey")
            o.degisti.connect(lambda x, ad=ad: self._yaz(ad, int(x)))
            d.addWidget(o)
        self.grup = QComboBox()
        self.grup.addItems(["Yok", *(str(i) for i in range(1, beste.KES_GRUBU + 1))])
        self.grup.setToolTip("Aynı gruptaki pedler birbirini susturur: kapalı zil açık zili keser")
        self.grup.activated.connect(lambda i: self._yaz("grup", i))
        d.addLayout(satir("Kesme grubu", self.grup))

    def ped(self):
        return self.pedler()[self.alan.sec]

    def pedler(self):
        l = self.P.kanal()["ayar"].setdefault("pedler", [])
        l += [{**calgi.PED, "ayar": {}} for _ in range(calgi.PEDLER - len(l))]
        return l

    def yaz(self, _=None):
        self.alan.pedler, p = self.pedler(), self.ped()
        self.ses.setText(" " + (p["ad"] or "Ses seç"))
        self.ses.setIcon(tema.simge("davul"))
        for ad, o in self.o.items():
            o.yaz(p[ad])
            o.setEnabled(bool(p["tur"]))
        self.grup.setCurrentIndex(p["grup"])
        self.grup.setEnabled(bool(p["tur"]))
        self.alan.update()

    def _bas(self, i, guc):
        self.yaz()
        if guc:
            self.P.nota_bas(calgi.PED_ILK + i, guc)

    def _yaz(self, ad, x):
        self.ped()[ad] = x
        self.P.degisti(notalar=False, bekle=True)

    def ses_sec(self, ad):
        if ad is None:
            yol, _ = QFileDialog.getOpenFileName(self.P, "Ses dosyası seç", "", f"Ses dosyaları ({' '.join('*' + u for u in ses.ACILAN)})")
            if yol:
                self.dosya_koy(self.alan.sec, yol)
            return
        t = self.P.ses_tanimi(ad)
        if t:
            self.koy(self.alan.sec, *t)

    def koy(self, i, tur, ayar, ad):
        if tur == "kit":
            self.P.haber("Pedin içine kit konmaz. Tek bir ses seç.")
            return
        self.pedler()[i].update(tur=tur, ayar={**calgi.varsayilan(tur), **ayar}, ad=ad[:40], perde=0)
        self.P.degisti(notalar=False)
        self.P._motora_ver()
        self.yaz()
        self.P.motor.bas(self.P.kanal_no, calgi.PED_ILK + i, 100)

    def dosya_koy(self, i, yol):
        ad = self.P.ses_ac(yol)
        if ad:
            self.alan.sec = i
            self.koy(i, "ornek", {"ses": ad}, ad)

    def _menu(self, i, yer):
        m, p = QMenu(self), self.ped()
        self.P._hazir_menusu(m.addMenu("Sesi seç"), self.ses_sec, True, kit=False)
        if p["tur"]:
            m.addAction("Yeniden adlandır...", self._adlandir)
            m.addAction("Ayrı kanal yap", lambda: self.P._kanal_eklendi(beste.kanal_ekle(self.P.v, p["tur"], json.loads(json.dumps(p["ayar"])), p["ad"])))
            m.addSeparator()
            m.addAction("Pedi boşalt", self.bosalt)
        m.exec_(yer)

    def _adlandir(self):
        ad, tamam = Sor.metin(self.P, "Pedin adı", "Adı:", self.ped()["ad"])
        if tamam and ad.strip():
            self._yaz("ad", ad.strip()[:40])
            self.yaz()

    def bosalt(self):
        self.pedler()[self.alan.sec] = {**calgi.PED, "ayar": {}}
        self.P.degisti(notalar=False)
        self.yaz()


# --- pencereler ---

class _Liste(QDialog):
    """Arama kutulu liste. Seçilen satır örneğini çalar, çift tıklanan seçilir."""

    def __init__(self, P, baslik, satirlar, dinle, dugme, etiketler=()):
        """satirlar: [(yazı, etiket, veri)]"""
        super().__init__(P)
        self.P, self.satirlar, self._dinle, self.secilen = P, satirlar, dinle, None
        self.setWindowTitle(baslik)
        self.resize(420, 520)
        d, h = QVBoxLayout(self), QHBoxLayout()
        self.ara, self.etiket = QLineEdit(placeholderText="Ara", clearButtonEnabled=True), QComboBox()
        self.ara.setAccessibleName("Ara")
        self.etiket.setAccessibleName("Etiket")
        self.etiket.addItems(["Bütün sesler", *etiketler])
        h.addWidget(self.ara, 1)
        h.addWidget(self.etiket)
        self.etiket.setVisible(bool(etiketler))
        d.addLayout(h)
        self.liste = QListWidget()
        self.liste.setAccessibleName(baslik)
        d.addWidget(self.liste, 1)
        self.bos = QLabel("Aramaya uyan ses yok.", objectName="ipucu", alignment=Qt.AlignCenter)
        d.addWidget(self.bos)
        self.alt = QHBoxLayout()
        self.alt.addStretch(1)
        vazgec, self.tamam = QPushButton("Vazgeç"), QPushButton(dugme, objectName="ana")
        vazgec.clicked.connect(self.reject)
        self.tamam.clicked.connect(self._sec)
        self.tamam.setDefault(True)
        self.alt.addWidget(vazgec)
        self.alt.addWidget(self.tamam)
        d.addLayout(self.alt)
        self.saat = QTimer(self, singleShot=True, interval=140)
        self.saat.timeout.connect(lambda: self.veri() is not None and self._dinle(self.veri()))
        self.ara.textChanged.connect(self.doldur)
        self.etiket.activated.connect(lambda _: self.doldur())
        self.liste.itemSelectionChanged.connect(self._degisti)
        self.liste.itemDoubleClicked.connect(lambda _: self._sec())
        self.finished.connect(lambda _: (self.saat.stop(), P.motor.dinle(None)))
        self.doldur()
        self.ara.setFocus()

    def doldur(self, _=None):
        sozler, etiket = self.ara.text().replace("I", "ı").replace("İ", "i").lower().split(), self.etiket.currentText() if self.etiket.currentIndex() > 0 else None
        self.liste.clear()
        for yazi, e, veri in self.satirlar:
            m = f"{dil.ikisi(yazi)} {dil.ikisi(e)}".replace("I", "ı").replace("İ", "i").lower()
            if all(s in m for s in sozler) and etiket in (None, e):
                i = QListWidgetItem(yazi if etiket or not e else f"{yazi}   ·   {e}")
                i.setData(Qt.UserRole, veri)
                self.liste.addItem(i)
        self.bos.setVisible(not self.liste.count())
        self._degisti()

    def veri(self):
        l = self.liste.selectedItems()
        return l[0].data(Qt.UserRole) if l else None

    def _degisti(self):
        self.tamam.setEnabled(self.veri() is not None)
        self.saat.start()

    def _sec(self):
        self.secilen = self.veri()
        if self.secilen is not None:
            self.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Down, Qt.Key_Up) and self.ara.hasFocus() and self.liste.count():
            self.liste.setFocus()
            self.liste.setCurrentRow(0)
        else:
            super().keyPressEvent(e)


class SesPenceresi(_Liste):
    """Hazır ve saklanan bütün sesler."""

    def __init__(self, P, kit=True):
        super().__init__(P, "Seslerde ara", [], P._tanit_cal, "Kullan", ("Benim seslerim", *calgi.HAZIR))
        self.kit = kit
        self.sil = QPushButton(tema.simge("sil"), " Sil", toolTip="Sakladığın sesi siler")
        self.sil.clicked.connect(self._sil)
        self.alt.insertWidget(0, self.sil)
        self._topla()

    def _topla(self):
        sakli = self.P.sakli_sesler()
        self.satirlar = [(s["ad"], s["etiket"] or "Benim seslerim", s["yol"]) for s in sakli if self.kit or s["tur"] != "kit"]
        self.satirlar += [(ad, g, ad) for g, h in calgi.HAZIR.items() if self.kit or g != "Kit" for ad in h]
        ekli = [self.etiket.itemText(i) for i in range(self.etiket.count())]
        self.etiket.addItems(sorted({s["etiket"] for s in sakli if s["etiket"]} - set(ekli)))
        self.doldur()

    def _degisti(self):
        super()._degisti()
        if hasattr(self, "sil"):
            self.sil.setVisible(isinstance(self.veri(), Path))

    def _sil(self):
        yol = self.veri()
        s = QMessageBox(QMessageBox.Question, "Sesi sil", f"\"{yol.stem}\" sakladığın seslerden silinsin mi?", parent=self)
        sil = s.addButton("Sil", QMessageBox.AcceptRole)
        s.setDefaultButton(s.addButton("Vazgeç", QMessageBox.RejectRole))
        s.exec_()
        if s.clickedButton() is not sil:
            return
        yol.unlink(missing_ok=True)
        self._topla()
        self.P.haber("Ses silindi. Projelerde kullanılanlar etkilenmez.")


class SaklaPenceresi(QDialog):
    def __init__(self, P, ad, etiketler):
        super().__init__(P)
        self.setWindowTitle("Sesi sakla")
        d = QVBoxLayout(self)
        self.ad, self.etiket = QLineEdit(ad), QComboBox(editable=True)
        self.etiket.addItems(["", *etiketler])
        for yazi, o in (("Adı", self.ad), ("Etiketi (istersen)", self.etiket)):
            d.addWidget(QLabel(yazi))
            d.addWidget(o)
        h = QHBoxLayout()
        h.addStretch(1)
        vazgec, sakla = QPushButton("Vazgeç"), QPushButton("Sakla", objectName="ana")
        vazgec.clicked.connect(self.reject)
        sakla.clicked.connect(self.accept)
        sakla.setDefault(True)
        self.ad.textChanged.connect(lambda m: sakla.setEnabled(bool(m.strip())))
        h.addWidget(vazgec)
        h.addWidget(sakla)
        d.addSpacing(6)
        d.addLayout(h)
        self.setMinimumWidth(340)


# --- pencerenin örnekleyici yanı ---

class Kitli:
    """Muzik penceresinin çok kayıtlı çalgıları ve saklanan sesleri yürüten bölümü."""

    def ses_tanimi(self, ad):
        """Menüdeki ses -> (tür, ayarlar, ad). Saklanan sesin kayıtları projeye konur."""
        if isinstance(ad, tuple):  # VST3 çalgısı: (yol, ad)
            return "eklenti", {"yol": ad[0], "ad": ad[1], "durum": "", "bag": [""] * vst.DENETIM}, ad[1]
        if not isinstance(ad, Path):
            return (*calgi.hazir(ad), ad)
        d = self._sakli_oku(ad)
        if not d:
            return None
        tur, ayar, _, kayitlar = d
        return tur, calgi.sesleri_degistir(tur, ayar, {k: self.kayit_al(k, x) for k, x in kayitlar.items()}), ad.stem

    def kayit_al(self, ad, x):
        """Kaydı projeye koyar; aynısı zaten varsa onu kullanır. Projedeki adını döndürür."""
        eski = self.ornekler.get(ad)
        return ad if eski is not None and eski.shape == x.shape and (eski == x).all() else self.ornek_koy(ad, x)

    # saklanan sesler

    def _sakli_klasor(self):
        return self.VERI / "sesler" if self.VERI else None

    def sakli_sesler(self):
        """[{ad, etiket, tur, yol}], ada göre sıralı."""
        k, l = self._sakli_klasor(), []
        for y in sorted(k.glob("*" + SAKLI_UZANTI), key=lambda y: y.stem.casefold()) if k and k.is_dir() else ():
            try:
                with zipfile.ZipFile(y) as z:
                    b = json.loads(z.read("ses.json"))
                l.append({"ad": y.stem, "etiket": str(b.get("etiket", ""))[:30], "tur": b["tur"], "yol": y})
            except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile):
                continue  # bozuk dosya listeyi durdurmasın
        return l

    def _sakli_oku(self, yol):
        """(tür, ayarlar, etiket, kayıtlar) ya da None."""
        d = []

        def oku():
            try:
                with zipfile.ZipFile(yol) as z:
                    b = json.loads(z.read("ses.json"))
                    d.append((b["tur"], beste.calgi_denetle(b["tur"], b["ayar"]), str(b.get("etiket", "")),
                              {ad[4:-4]: ses.wav_oku(io.BytesIO(z.read(ad))) for ad in z.namelist() if ad.startswith("ses/")}))
            except (KeyError, TypeError, IndexError, AttributeError, zipfile.BadZipFile) as e:
                raise ValueError("Bu ses dosyası bozuk.") from e
        return d[0] if self._dene("Ses açılamadı", oku) else None

    def sesi_sakla_sor(self, k):
        if not self._sakli_klasor():
            return
        w = SaklaPenceresi(self, k["ad"], sorted({s["etiket"] for s in self.sakli_sesler() if s["etiket"]}))
        if w.exec_():
            self.sesi_sakla(k, w.ad.text(), w.etiket.currentText())

    def sesi_sakla(self, k, ad, etiket=""):
        """Kanalın çalgısını, kullandığı kayıtlarla birlikte her projede kullanılmak üzere saklar."""
        ad = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", ad).strip(" .")[:60]
        if not ad:
            return
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("ses.json", json.dumps({"tur": k["tur"], "ayar": k["ayar"], "etiket": etiket.strip()[:30]}, ensure_ascii=False))
            for s in calgi.sesleri(k["tur"], k["ayar"]):
                if s in self.ornekler:
                    z.writestr(f"ses/{s}.wav", ses.wav_bayt(self.ornekler[s], 24))
        klasor = self._sakli_klasor()

        def yaz():
            klasor.mkdir(parents=True, exist_ok=True)
            dosya.bayt_yaz(dosya.bos_ad(klasor / (ad + SAKLI_UZANTI)), b.getvalue())
        if self._dene("Saklanamadı", yaz):
            self.haber(f"\"{ad}\" saklandı. Çalgı menüsünde \"Benim seslerim\" altında.")

    def _sakli_menusu(self, m, islev, kit):
        m.clear()
        l = [s for s in self.sakli_sesler() if kit or s["tur"] != "kit"]
        for s in l:
            m.addAction(s["ad"], lambda y=s["yol"]: islev(y)).setData(s["yol"])
        if not l:
            m.addAction("Sakladığın ses yok").setEnabled(False)

    def ses_ara(self, islev, kit=True):
        w = SesPenceresi(self, kit)
        if w.exec_():
            islev(w.secilen)

    def _tanit_cal(self, ad):
        if not isinstance(ad, Path):
            self.motor.tanit(ad)
        elif d := self._sakli_oku(ad):
            self.motor.tanit(ad.stem, (d[0], d[1], d[2], d[3]))

    # çok kayıtlı çalgılar

    def cok_kayitli_ekle(self, yol, kanal=None):
        """SF2 ya da SFZ dosyasını yeni kanala, kanal verilirse ona koyar."""
        yol, d = Path(yol), []
        if yol.suffix.lower() == ".sfz":
            if not self._dene("Çalgı açılamadı", lambda: d.append(kayitli.sfz_oku(yol))):
                return
            ad = yol.stem
        else:
            if not self._dene("SoundFont açılamadı", lambda: d.append(kayitli.SF2(yol))):
                return
            f, no = d.pop(), 0
            if not f.hazirlar:
                self.haber("Bu SoundFont'ta çalgı yok.")
                return
            if len(f.hazirlar) > 1:
                w = _Liste(self, yol.stem[:60], [(f"{ad}", "" if not b else f"{b}. banka", i) for i, (b, _, ad, _) in enumerate(f.hazirlar)], lambda i: self._sf2_dinle(f, i), "Ekle")
                if not w.exec_():
                    return
                no = w.secilen
            ad = f.hazirlar[no][2]
            if not self._dene("Çalgı alınamadı", lambda: d.append(f.al(f.hazirlar[no][3]))):
                return
        self._kayitli_koy(ad, *d[0], kanal)

    def _sf2_dinle(self, f, i):
        try:
            x, b = f.al(f.hazirlar[i][3])
        except ValueError as e:
            self.haber(str(e))
            return
        self.motor.dinle(calgi.tanit_ses("kayit", {"ses": "x", "bolge": b}, "Tuşlu", {"x": x}))

    def _kayitli_koy(self, ad, x, bolge, kanal=None):
        ad = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", ad).strip()[:40] or "Çalgı"
        ayar = {"ses": self.ornek_koy(ad, x), "bolge": bolge}
        if kanal:
            kanal.update(tur="kayit", ayar={**calgi.varsayilan("kayit"), **ayar}, ad=ad, kes=False)
            self.degisti()
            self.kanal_goster(True)
        else:
            self._kanal_eklendi(beste.kanal_ekle(self.v, "kayit", ayar, ad))

    def cok_kayitli_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "SoundFont ya da SFZ aç", "", "Çok kayıtlı çalgılar (*.sf2 *.sfz)")
        if yol:
            self.cok_kayitli_ekle(yol)

    def calgi_kur_sor(self):
        yollar, _ = QFileDialog.getOpenFileNames(self, "Kayıtlardan çalgı kur", "", f"Ses dosyaları ({' '.join('*' + u for u in ses.ACILAN)})")
        if yollar:
            self.calgi_kur(yollar)

    def calgi_kur(self, yollar):
        d = []
        if self._dene("Çalgı kurulamadı", lambda: d.append(kayitli.kur([(Path(y).stem, ses.oku(y)) for y in yollar]))):
            x, b, bilinen = d[0]
            self._kayitli_koy(re.sub(r"[\s_-]*([A-Ga-g][#b]?-?\d.*)$", "", Path(yollar[0]).stem) or "Çalgım", x, b)
            self.haber(f"{len(yollar)} kayıttan çalgı kuruldu." if bilinen else "Dosya adlarında nota (Do için C4 gibi) bulunamadı; kayıtlar orta Do'dan başlayıp yan yana dizildi.")
