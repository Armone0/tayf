# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Müzik modülü: desenler, piyano rulosu, şarkı düzeni ve mikser. Ses motor.py'de, proje beste.py'de."""
import html
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QEvent, QRect, QSettings, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QLinearGradient, QPainter, QShowEvent
from PyQt5.QtWidgets import (QAbstractSpinBox, QAction, QActionGroup, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
                             QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter,
                             QStackedWidget, QToolBar, QToolButton, QVBoxLayout, QWidget, QWidgetAction)

import dil
import beste
import besteci
import calgi
import dosya
import motor
import sahne
import otomasyon
import ses
import sesefekt
import seshizmet
import kutucek
import tema
from beste import ADIM, OLCU, PPQ
from midigiris import MidiGiris
from muzikmakam import Makamli
from muzikolcum import Olcumlu
from muzikoto import Otomasyonlu
from muzikmodul import KutuPaneli, ModulPaneli, Modullu
from muzikderin import Derinli
from muzikefekt import BozmaEgrisi, Efektli, EkolayzerEgrisi
from muzikeklenti import EklentiPaneli, Eklentili
from muzikkit import COK_KAYITLI, Kitli, PedPaneli
from muzikparca import GAMLAR, NOTA_AD, DalgaGoster, KanalRafi, MenuDugmesi, MikserGorunumu, MiniHarita, PiyanoRulosu, SarkiDuzeni, Sekmeler, Sor, cizgi, virgul
from muzikses import Klipli
from muziksahne import Sahneli
from muzikyardim import Yardimcili
from parcalar import AnaPencere, Isci, Kaydirici, kart

IZGARALAR = {"Yakınlığa göre": 0, "Ölçü": OLCU, "Vuruş": PPQ, "1/2 vuruş": PPQ // 2, "1/3 vuruş": PPQ // 3, "Adım": ADIM, "1/6 vuruş": PPQ // 6, "1/2 adım": ADIM // 2, "Serbest": 1}
# Bilgisayar klavyesinin iki sırası iki oktavdır. Sayılar tuşun yeridir (Windows tarama kodu), harfler yer bilinmeyince kullanılır.
TUSLAR = [(0x2C, "Z"), (0x1F, "S"), (0x2D, "X"), (0x20, "D"), (0x2E, "C"), (0x2F, "V"), (0x22, "G"), (0x30, "B"), (0x23, "H"), (0x31, "N"), (0x24, "J"), (0x32, "M"),
          (0x10, "Q"), (0x03, "2"), (0x11, "W"), (0x04, "3"), (0x12, "E"), (0x13, "R"), (0x06, "5"), (0x14, "T"), (0x07, "6"), (0x15, "Y"), (0x08, "7"), (0x16, "U"),
          (0x17, "I"), (0x0A, "9"), (0x18, "O"), (0x0B, "0"), (0x19, "P")]
ILK_YERLESIM = [230, 490], False, False, False
OLCULER = ((2, 4), (3, 4), (4, 4), (5, 4), (6, 4), (3, 8), (5, 8), (6, 8), (7, 8), (8, 8), (9, 8), (10, 8), (12, 8))
GRUPLAR = {"sentez": {"o1": "1. dalga", "o2": "2. dalga", "o3": "3. dalga", "gur": "Karışım", "a": "Ses zarfı", "suz": "Süzgeç", "lh": "Dalgalanma", "kay": "Perde"},
           "fm": {"oran": "Titreştiriciler", "a": "Ses zarfı"}, "org": {"c0": "Çekmeler", "tik": "Karakter"}, "kayit": {"perde": "Perde", "parlak": "Ses"}, "ornek": {"temel": "Perde", "bas": "Kayıt", "a": "Ses zarfı"},
           "tablo": {"t1": "1. tablo", "t2": "2. tablo", "gezz": "Tabloda gezinme", "birlik": "Kopyalar", "suz": "Süzgeç", "a": "Ses zarfı"},
           "topla": {"adet": "Üst sesler", "unlu": "Ünlü", "tizd": "Zamanla değişim", "a": "Ses zarfı"}, "fm4": {"o1": "1. işlemci", "o2": "2. işlemci", "o3": "3. işlemci", "o4": "4. işlemci", "r": "Hepsi"},
           "tane": {"yer": "Kayıttaki yer", "boy": "Taneler", "perde": "Perde", "ters": "Dağılım", "a": "Ses zarfı"}, "yayli": {"baski": "Yay", "vib": "Vibrato", "kisi": "Topluluk", "a": "Zarf"},
           "vokoder": {"bant": "Süzme"}, "akort": {"hiz": "Düzeltme", "koru": "Tını"},
           "eko": {"ak": "Alt uç", "b1": "Seçili bant", "ust": "Üst uç"}, "cokbant": {"f1": "Sınırlar", "aesik": "Alt bant", "oesik": "Orta bant", "uesik": "Üst bant", "gir": "Bütün bantlar"},
           "amfi": {"bas": "Ton", "kabin": "Çıkış"}, "kayitoda": {"on": "Yanıt", "alt": "Ton"}}
BIRIM = {"Süre (sn)": " sn", "Hız (Hz)": " Hz", "Karışım": "%", "Tutma": "%", "Oda düzeyi": "%", "Yankı düzeyi": "%", "Uzunluk": "%", "Boyut": "%", "Genişlik": "%"}  # kutuda, sayının yanında


class AyarPaneli(QWidget):
    """Çalgının ya da efektin ayarları; tanımı calgi.py'deki AYARLAR biçimindedir."""
    degisti = pyqtSignal(str, object)

    def __init__(self, tur, tanim, menu=None):
        """menu(ad, yer): kaydırıcıya sağ tıklanınca."""
        super().__init__(objectName="bosluk")
        self.o, d, gizli = {}, QVBoxLayout(self), getattr(sesefekt.EFEKTLER.get(tur), "GIZLI", ())
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(2)
        for ad, etiket, *g in tanim:
            if ad in gizli:
                continue
            if ad in GRUPLAR.get(tur, {}):
                d.addSpacing(6)
                d.addWidget(QLabel(dil.c(GRUPLAR[tur][ad], "ses"), objectName="grup"))
            if isinstance(g[0], tuple):
                o = QComboBox()
                o.addItems(g[0])
                o.activated[str].connect(lambda v, ad=ad: self.degisti.emit(ad, v))
                d.addLayout(satir(dil.c(etiket, "secim"), o))
            else:
                az, cok, ilk = g
                b = BIRIM.get(etiket, "")
                o = Kaydirici(dil.c(etiket.split(" (")[0] if b else etiket, "ses"), az, cok, 1, ilk, arac=not az < 0 < cok, birim=b,
                              bolen=(calgi.BOLEN.get(tur) or getattr(sesefekt.EFEKTLER.get(tur), "BOLEN", {})).get(ad, 1))
                o.degisti.connect(lambda v, ad=ad: self.degisti.emit(ad, int(v)))
                if menu:
                    o.setContextMenuPolicy(Qt.CustomContextMenu)
                    o.customContextMenuRequested.connect(lambda yer, o=o, ad=ad: menu(ad, o.mapToGlobal(yer)))
                d.addWidget(o)
            self.o[ad] = o

    def bant_goster(self, i):
        """Ekolayzerde yalnız i. bandın kaydırıcıları görünür; öbürleri eğriden seçilir."""
        for ad, o in self.o.items():
            if ad[0] == "b":
                o.setVisible(ad[1] == str(i))

    def yaz(self, ayar):
        for ad, o in self.o.items():
            o.setCurrentText(ayar[ad]) if isinstance(o, QComboBox) else o.yaz(ayar[ad])


class AracPenceresi(QDialog):
    """Piyano aracının ayarları. Sonuç hemen piyanoda görünür ve çalınır; vazgeçince notalar eski hâline döner."""

    def __init__(self, P, ad):
        super().__init__(P)
        self.P, self.ad, self.desen = P, ad, P.desen()
        self.setWindowTitle(ARAC_AD.get(ad, ad))
        p = P.piyano
        self.secili = bool(p.secim)
        self.hedef = [list(n) for n in p.secim or p.notalar()]
        self.kalan = [list(n) for n in p.notalar() if not p.secili(n)] if self.secili else []
        self.eski, self.uzun = [list(n) for n in p.notalar()], self.desen["uzun"]
        _, tanim, self.bostan = besteci.tanim(ad)
        self.ayar = {**besteci.ilk_ayar(ad), **P.arac_ayar.get(ad, {})}
        d = QVBoxLayout(self)
        d.addWidget(QLabel(f"Seçili {len(self.hedef)} notaya uygulanır." if self.secili else "Kanalın adımlarının yerine geçer." if ad in besteci.ADIM_ARACLARI else "Kanalda olan notalar kalır, yenileri eklenir." if self.bostan else "Kanalın bu desendeki bütün notalarına uygulanır.", objectName="ipucu"))
        self.panel = AyarPaneli("arac", tanim)
        self.panel.yaz(self.ayar)
        self.panel.degisti.connect(self._yaz)
        d.addWidget(self.panel)
        s = QHBoxLayout()
        if "tohum" in self.ayar:
            zar = QPushButton("Başka çeşit")
            zar.clicked.connect(self.cesit)
            s.addWidget(zar)
        s.addStretch(1)
        for etiket, islev, ne in (("Vazgeç", self.reject, ""), ("Uygula", self.accept, "ana")):
            b = QPushButton(etiket, objectName=ne)
            b.setDefault(ne == "ana")
            b.clicked.connect(islev)
            s.addWidget(b)
        d.addLayout(s)
        self.setMinimumWidth(360)
        self.goster()

    def cesit(self):
        self._yaz("tohum", random.choice([i for i in range(1, 100) if i != self.ayar["tohum"]]))
        self.panel.yaz(self.ayar)

    def _yaz(self, ad, x):
        self.ayar[ad] = x
        self.goster()

    def goster(self):
        p = self.P.piyano
        yeni = besteci.uygula(self.ad, self.hedef, self.ayar, {"uzun": self.uzun, "bas": 0, **self.P.gam_ortami()})
        if self.bostan:  # yazılan ezgi desene sığsın
            son = max((n[0] + n[1] for n in yeni), default=0)
            o = self.P.olcu(False)[1]
            self.desen["uzun"] = max(self.uzun, min(-(-son // o), 64) * o)
        self._koy(self.kalan + yeni)
        p.secim = yeni if self.secili else []
        p.olc()

    def _koy(self, l):
        self.desen["nota"][str(self.P.kanal_no)] = l
        self.P.degisti(sonra=True)

    def done(self, sonuc):
        if sonuc:
            self.P.arac_ayar[self.ad] = self.ayar
        else:
            self.desen["uzun"], self.P.piyano.secim = self.uzun, []
            self._koy(self.eski)
        self.P.adim()
        self.P._desenleri_goster()
        self.P.raf.olc()
        self.P.piyano.olc()
        super().done(sonuc)


class Olcer(QWidget):
    """Ana çıkışın düzeyi; taşınca sağ ucu kırmızı kalır, tıklayınca söner."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(96, 16)
        self.d, self.tasti = np.zeros(2), False
        self.setToolTip("Ana çıkışın düzeyi. Sağ uç kırmızıysa ses tavana çarpmıştır; söndürmek için tıkla.")

    def yurut(self, tepe):
        yeni = np.maximum(np.clip((20 * np.log10(tepe + 1e-6) + 48) / 48, 0, 1), self.d - 0.04)
        tasti = self.tasti or bool((tepe > 1).any())
        if tasti != self.tasti or (np.abs(yeni - self.d) > 0.004).any():
            self.d, self.tasti = yeni, tasti
            self.update()

    def mousePressEvent(self, _):
        self.tasti = False
        self.update()

    def paintEvent(self, _):
        c, w = QPainter(self), self.width() - 6
        g = QLinearGradient(0, 0, w, 0)
        for yer, renk in ((0, "#2f8f5b"), (0.7, "#4fae60"), (0.88, "#e8c33d"), (1, "#e8743d")):
            g.setColorAt(yer, QColor(renk))
        for i, y in enumerate((2, 9)):
            c.fillRect(QRect(0, y, w, 5), QColor(tema.CUKUR))
            c.fillRect(QRect(0, y, int(w * self.d[i]), 5), g)
        c.fillRect(QRect(w + 2, 2, 4, 12), QColor("#e04a3a" if self.tasti else tema.CUKUR))


class DisaAktar(QDialog):
    """Neyin, hangi biçimde yazılacağı."""

    def __init__(self, ebeveyn, sarki_var):
        super().__init__(ebeveyn)
        self.setWindowTitle("Dışa aktar")
        d, f = QVBoxLayout(self), QFormLayout()
        self.ne, self.bicim = QComboBox(), QComboBox()
        self.ne.addItems((["Bütün şarkı"] if sarki_var else []) + ["Açık desen"] + (["Mikser izleri ayrı ayrı"] if sarki_var else []))
        self.bicim.addItems(ses.KAYIT)
        self.tavan = QCheckBox("Sesi tavana kadar yükselt")
        self.tavan.setToolTip("En yüksek yer −0,3 dB'ye gelecek kadar açar ya da kısar.")
        f.addRow("Ne", self.ne)
        f.addRow("Biçim", self.bicim)
        d.addLayout(f)
        d.addWidget(self.tavan)
        s, tamam, vazgec = QHBoxLayout(), QPushButton("Yer seç...", objectName="ana"), QPushButton("Vazgeç")
        tamam.setDefault(True)  # yoksa Enter ilk eklenen düğmeye, Vazgeç'e gider
        vazgec.setAutoDefault(False)
        tamam.clicked.connect(self.accept)
        vazgec.clicked.connect(self.reject)
        s.addStretch(1)
        s.addWidget(vazgec)
        s.addWidget(tamam)
        d.addLayout(s)
        self.ne.currentTextChanged.connect(lambda a: self.tavan.setEnabled("izleri" not in a))  # izler birbirine göre dengesini korusun
        self.setMinimumWidth(340)


class MenuKutusu(QComboBox):
    """Seçim kutusu gibi görünür, tıklanınca menü açar: birkaç seçim ya da alt menü gereken yerler için."""

    def __init__(self):
        super().__init__()
        self.addItem("")
        self._menu = QMenu(self)

    def menu(self):
        return self._menu

    def text(self):
        return self.itemText(0)

    def setText(self, metin):
        self.setItemText(0, metin)

    def showPopup(self):
        self._menu.setMinimumWidth(self.width())
        self._menu.popup(self.mapToGlobal(self.rect().bottomLeft()))

    def wheelEvent(self, e):
        e.ignore()


# Araçlar paneli: (başlık, ((ad, kısa ad, simge), ...)); besteci.ARACLAR'daki her araç burada da olur
ARAC_KAROLARI = (
    ("Yaz", (("Akor kur", "Akor", "akor"), ("Akor ilerleyişi", "İlerleyiş", "akor_yol"), ("Ezgi üret", "Ezgi", "ezgi"))),
    ("Çalış", (("Arpej", "Arpej", "arpej"), ("Strum", "Tel tarama", "strum"), ("Flam", "Çift vuruş", "flam"), ("Doğra", "Doğra", "dogra"))),
    ("Zaman", (("Oturt", "Oturt", "oturt"), ("İnsanlaştır", "İnsanlaştır", "kisi"), ("Kesik ya da bağlı", "Kesik, bağlı", "kesik"), ("Bitişikleri birleştir", "Birleştir", "bitistir"))),
    ("Perde ve güç", (("Ters çevir", "Ters çevir", "takas"), ("Aralığa sığdır", "Aralık", "aralik"), ("Gamın dışındakileri gama çek", "Gama çek", "gam"), ("Gücü biçimle", "Güç", "guc"),
                      ("Rastgele boz", "Rastgele", "zar"))),
    ("Türk müziği", (("Makam ezgisi", "Makam ezgisi", "nota"), ("Tezene vuruşu", "Tezene", "tel"), ("Süsle", "Süsle", "imza"), ("Koma seslerine çek", "Komala", "koma"), ("Makamlar", "Makamlar", "kitap"))),
)
ARAC_AD = {"Strum": "Tel tarama", "Flam": "Çift vuruş"}  # ekrandaki adı; besteci.ARACLAR'daki anahtar değişmez
TUR_SIMGE = {"davul": "davul", "tel": "tel", "baglama": "tel", "ney": "ney", "piyano": "piyano", "org": "piyano", "fm": "piyano", "sentez": "dalga", "tablo": "dalga", "topla": "olcer", "fm4": "piyano", "tane": "dalga", "yayli": "strum", "ornek": "dalga", "kayit": "nota", "gercek": "strum", "vurma": "davul", "kit": "davul", "eklenti": "tasarim"}
HAZIR_SIMGE = {"Kit": "adimlar", "Gerçek çalgılar": "strum", "Gerçek yaylılar": "strum", "Gerçek üflemeliler": "ezgi", "Gerçek org ve çanlar": "piyano", "Gerçek davullar": "davul", "Davul": "davul", "Yöresel": "tel", "Bas": "sivi", "Solo": "ezgi", "Akor ve zemin": "akor", "Tuşlu": "piyano", "Telli": "strum", "Yaylı": "strum", "Dalga tablosu": "dalga", "Derin sentez": "piyano", "Tanecikli": "sivi"}


def karo_paneli(m, gruplar, islev):
    """Menünün içine simgeli düğmeler dizer; tıklanınca menü kapanır, islev(ad) çalışır."""
    w = QWidget(m)
    d = QGridLayout(w)
    d.setContentsMargins(6, 4, 6, 6)
    d.setSpacing(4)
    s = 0
    for baslik, l in gruplar:
        d.addWidget(QLabel(baslik, objectName="ipucu"), s, 0, 1, 5)
        s += 1
        for i, (ad, kisa, simge) in enumerate(l):
            b = QToolButton(w, text=kisa, icon=tema.simge(simge), toolTip=ARAC_AD.get(ad, ad), autoRaise=True)
            b.setAccessibleName(ARAC_AD.get(ad, ad))
            b.setProperty("karo", "true")
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(24, 24))
            b.setFixedSize(84, 58)
            b.clicked.connect(lambda _, ad=ad: (m.close(), islev(ad)))
            d.addWidget(b, s + i // 5, i % 5)
        s += -(-len(l) // 5)
    a = QWidgetAction(m)
    a.setDefaultWidget(w)
    m.addAction(a)
    return m


def satir(ad, *o):
    """Kaydırıcılarla aynı hizada, adı solda bir satır."""
    s, e = QHBoxLayout(), QLabel(ad, objectName="ad")
    e.setFixedWidth(108)
    s.setSpacing(4)
    s.setContentsMargins(0, 1, 0, 1)
    s.addWidget(e)
    for x in o:
        s.addWidget(x, 1)
        if not x.accessibleName():
            x.setAccessibleName(ad)
    return s


class Muzik(Otomasyonlu, Makamli, Klipli, Kitli, Efektli, Olcumlu, Derinli, Eklentili, Modullu, Yardimcili, Sahneli, AnaPencere):
    AD, BOLUM = "Korkut", 4
    VERI = kurtarma = uygulamayi_kapat = None
    bolume_git = pyqtSignal(int)
    ilerledi = pyqtSignal(float)
    videoya_gonderildi = pyqtSignal(str)
    videoya = None
    taraniyor = pyqtSignal(int, int, str)

    def __init__(self):
        super().__init__()
        self.v, self.ornekler, self.silinen = beste.bos(), {}, {}  # silinen: geri alınınca dönecek kayıtlar
        self.acik, self.ad, self.proje = False, "Yeni müzik", None
        self.gecmis, self.sira, self.kayitli, self.kurtarilan = [json.dumps(self.v)], 0, None, None
        self.kanal_no, self.desen_no, self.iz_no, self.efekt_no = self.v["kanallar"][0]["id"], 1, 0, None
        self.sarki, self.konumlar, self.tik, self.caliyor = False, {False: 0.0, True: 0.0}, 0.0, False
        self.oktav, self.basili, self.kayitta, self.pano = 0, {}, False, None
        self._son_oynama = None  # kayıtta son oynatılan düğme: (hedef, desen, vuruş)
        self._makamlarim = None  # saklananlar, ilk istenişte okunur
        self.aktar_dur, self.arac_ayar, self.vurulan = False, {}, []
        self.motor = seshizmet.SesMotoru(self)
        self.tanitilan, self.tanit_saat = None, QTimer(self, singleShot=True, interval=140)
        self.tanit_saat.timeout.connect(lambda: self._tanit_cal(self.tanitilan))
        self.motor.aygit_yok.connect(lambda m: self.statusBar().showMessage(m, 8000))
        self.motor.hata.connect(self._ses_hatasi)
        self._klip_kur()
        self.kurtar_isci = None
        if self.kurtarma:
            self.kurtar_isci = Isci(self, True)
            self.kurtar_isci.hata.connect(lambda _, m: self.statusBar().showMessage(f"Ara kayıt yazılamadı: {m}", 8000))
            self._kurtarma_saati()
        self._eklenti_kur()
        self.aktar_isci = Isci(self, False)
        self.aktar_isci.bitti.connect(self._aktarildi)
        self.aktar_isci.hata.connect(self._aktarilamadi)
        self.ilerledi.connect(lambda o: self.bildir(f"Dışa aktarılıyor: %{o * 100:.0f}", dugme=("Durdur", self._aktarmayi_durdur)) or self.bildirim_sure.stop())
        self.dalga_saat = QTimer(self, singleShot=True, interval=120, timeout=self._dalga_ciz)
        self.midi, self._oynayan = MidiGiris(self), set()
        self.midi.nota.connect(self._midi_nota)
        self.midi.dugme.connect(self._midi_dugme)
        self.yukle_t = QTimer(self, singleShot=True, interval=25, timeout=self._motora_ver)
        self.yeni_nota = False
        self.bekle = QTimer(self, singleShot=True, interval=500, timeout=self.adim)
        self.ekran_t = QTimer(self, interval=33, timeout=self._yurut)

        self.setWindowTitle(self.AD)
        self.setMinimumSize(1080, 620)
        self.resize(1360, 850)
        self.setAcceptDrops(True)
        self._orta_kur()
        self._panel_kur()
        self._menu_kur()
        self.durum = QLabel("  ")
        self.yuk_yazi = QLabel()
        self.yuk_yazi.setContentsMargins(0, 0, 10, 0)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().setMinimumHeight(26)
        self.statusBar().addWidget(self.durum)
        self.statusBar().addPermanentWidget(self.yuk_yazi)
        self._odaksiz(self)
        for o in (self.tempo, self.salinim):
            o.lineEdit().returnPressed.connect(self.setFocus)
        self.k_ad.returnPressed.connect(self.setFocus)
        try:
            self.yerles(self._yerlesimler().get("", ILK_YERLESIM))
        except (TypeError, ValueError, IndexError):  # elle bozulmuş ayar dosyası
            self.yerles(ILK_YERLESIM)
        self._her_seyi_goster()

    @staticmethod
    def _odaksiz(o):
        """Seçim kutusu ve düğmeler tıklanınca odağı almaz: harfler onları değiştirmez, klavyeyle çalma sürer."""
        for tur in (QComboBox, QPushButton, QToolButton, QCheckBox, QListWidget):
            for x in o.findChildren(tur):
                x.setFocusPolicy(Qt.TabFocus)

    # ================= kurulum =================

    def _orta_kur(self):
        self.raf, self.piyano, self.duzen, self.mikser = KanalRafi(self), PiyanoRulosu(self), SarkiDuzeni(self), MikserGorunumu(self)
        self.piyano.konum.connect(lambda t: self.git(t, False))
        self.duzen.konum.connect(lambda t: self.git(t, True))
        self.duzen.ac.connect(self._parcayi_ac)
        self.izgaralar = {}

        def serit(*parca):
            w = QWidget()
            s = QHBoxLayout(w)
            s.setContentsMargins(8, 7, 8, 7)
            s.setSpacing(8)
            for x in parca:
                s.addStretch(1) if x is None else s.addWidget(QLabel(x, objectName="ad") if isinstance(x, str) else x)
            return w

        def dilimler(dugmeler):
            """Birbirini dışlayan düğmeler tek parça, bitişik."""
            w, l = QWidget(), list(dugmeler)
            s = QHBoxLayout(w)
            s.setContentsMargins(0, 0, 0, 0)
            s.setSpacing(0)
            for i, x in enumerate(l):
                x.setProperty("dilim", "ilk" if not i else "son" if x is l[-1] else "orta")
                s.addWidget(x)
            return w

        def izgara(gorunum, ilk):
            o = QComboBox()
            for x in IZGARALAR:
                o.addItem(tema.simge("miknatis"), x)
            o.setIconSize(QSize(14, 14))
            o.setCurrentText(ilk)
            o.setAccessibleName("Yapışma aralığı")
            o.setToolTip("Yapışma aralığı. Alt basılıyken yapışmaz.")
            o.activated.connect(lambda _: (gorunum.update(), gorunum.setFocus()))
            self.izgaralar[gorunum] = o
            return o

        def alan(ust, alt):
            w = QWidget()
            d = QVBoxLayout(w)
            d.setContentsMargins(0, 0, 0, 0)
            d.setSpacing(0)
            d.addWidget(ust)
            d.addWidget(alt, 1)
            return w
        kanal_ekle = MenuDugmesi(tema.simge("yeni"), "Kanal ekle")
        tema.menu_tak(kanal_ekle, self._hazir_menusu(QMenu(kanal_ekle), self.kanal_ekle, True))
        doldur = MenuDugmesi(tema.simge("degnek"), "Doldur")
        m = QMenu(doldur)
        for ad, a in (("Her adım", 1), ("İki adımda bir", 2), ("Dört adımda bir (vuruş)", 4), ("Sekiz adımda bir", 8), ("Vuruş araları", -4)):
            m.addAction(ad, lambda a=a: self.kanal_doldur(a))
        m.addAction("Öklid ritmi...", lambda: self.arac_ac(besteci.OKLID, 0))
        m.addAction(f"{besteci.VELVELE}...", lambda: self.arac_ac(besteci.VELVELE, 0))
        m.addSeparator()
        for ad, n, tus in (("Bir adım sola kaydır", -1, "Ctrl+Shift+Left"), ("Bir adım sağa kaydır", 1, "Ctrl+Shift+Right")):
            a = m.addAction(ad, lambda n=n: self.adim_kaydir(n))
            a.setShortcut(tus)
            self.addAction(a)
        m.addSeparator()
        m.addAction("Temizle", lambda: self.kanal_doldur(0))
        tema.menu_tak(doldur, m)
        doldur.setToolTip("Seçili kanalın adımlarını doldur")
        ritimler = MenuDugmesi(tema.simge("davul"), "Ritimler")
        m = QMenu(ritimler)
        m.aboutToShow.connect(lambda m=m: self._ritim_menusu(m))
        tema.menu_tak(ritimler, m)
        ritimler.setToolTip("Hazır ritimler, usuller ve kendi ritimlerin. Desen doluysa yeni desene yazılır.")
        self.r_grup, self.r_deger = QComboBox(), QComboBox()
        self.r_grup.setToolTip("Yalnız bu gruptaki kanalları göster. Kanalı gruba koymak için adına sağ tıkla.")
        self.r_grup.setAccessibleName("Kanal grubu")
        self.r_grup.activated.connect(self._grup_goster)
        self.r_deger.addItems(self.raf.DEGER)
        self.r_deger.setAccessibleName("Adım değeri")
        self.r_deger.setToolTip("Adımlarda görünen ve Alt ile sürükleyince değişen değer")
        self.r_deger.activated[str].connect(lambda x: (setattr(self.raf, "deger", x), self.raf.update()))
        self.raf_kay = QScrollArea(widgetResizable=True)
        self.raf_kay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.raf_kay.setFrameShape(QScrollArea.NoFrame)
        self.raf_kay.setWidget(self.raf)

        self.p_kanal, self.kok, self.gam = QLabel(objectName="altbaslik"), QComboBox(), QComboBox()
        self.kok.addItems(NOTA_AD)
        self.gam.setMaxVisibleItems(20)
        self.kok.setAccessibleName("Gamın kök sesi")
        self.gam.setAccessibleName("Gam")
        for o in (self.kok, self.gam):
            o.setToolTip("Seçilen gamın ya da makamın sesleri açık renkte görünür")
        self.kok.activated.connect(lambda _: self._gam_yaz())
        self.gam.activated[str].connect(self.makam_sec)
        self.koma_k = QCheckBox("Koma")
        self.koma_k.setToolTip("Yeni notalar makamın gerçek perdesine yazılır; kapalıyken piyanonun on iki perdesi kullanılır")
        self.koma_k.toggled.connect(self._koma_yaz)
        self.gama_yapis = QCheckBox("Gamda kal")
        self.gama_yapis.setToolTip("Yeni ve taşınan notalar en yakın gam sesine oturur")
        self.gama_yapis.toggled.connect(lambda x: setattr(self.piyano, "gama_yapis", x))
        araclar = MenuDugmesi("Araçlar")
        tema.menu_tak(araclar, karo_paneli(QMenu(araclar), ARAC_KAROLARI, self.arac_calistir))
        araclar.setToolTip("Seçili notalara, seçim yoksa kanalın bütün notalarına uygulanır")
        self.arac_d, self.arac_g = {}, QButtonGroup(self)
        for no, (ad, etiket, ipucu) in enumerate((("ciz", "Çiz", "Tıkla koy, sürükle taşı"), ("firca", "Fırça", "Sürükledikçe ızgara boyunda nota yazar"),
                                                  ("bicak", "Böl", "Notayı tıkladığın yerden böler; aşağı yukarı sürükleyince akoru böler"), ("sustur", "Sustur", "Notayı silmeden susturur, yeniden tıkla: aç")), 1):
            b = self.arac_d[ad] = self._arac_dugmesi({"bicak": "makas"}.get(ad, ad), etiket, no == 1)
            b.setToolTip(f"{etiket}: {ipucu} (Alt+{no})")
            b.setShortcut(f"Alt+{no}")
            b.clicked.connect(lambda _, ad=ad: self.arac_sec(ad))
            self.arac_g.addButton(b)
        self.sekme = Sekmeler(objectName="konsol")
        self.sekme.setIconSize(QSize(14, 14))
        self.sekme.addTab(alan(serit(kanal_ekle, doldur, ritimler, self.r_grup, None, QLabel("Alt ile sürükle:", objectName="ipucu"), self.r_deger), self.raf_kay), "Kanallar")
        self.sekme.addTab(alan(serit(self.p_kanal, dilimler(self.arac_d.values()), cizgi(), araclar, None, "Gam", self.kok, self.gam, self.koma_k, self.gama_yapis, izgara(self.piyano, "Yakınlığa göre")), self.piyano), "Piyano")
        mk = QScrollArea(widgetResizable=True)
        mk.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        mk.setFrameShape(QScrollArea.NoFrame)
        mk.setWidget(self.mikser)
        self.mikser.setToolTip("S: sustur · T: tek başına çal · Çift tıkla: sıfırla · Sağ tık: menü")
        self.mikser_yigin = QStackedWidget()  # mikser ya da açılan modülün kutuları
        self.mikser_yigin.addWidget(mk)

        def kaydir(w):
            k = QScrollArea(widgetResizable=True)
            k.setFrameShape(QScrollArea.NoFrame)
            k.setWidget(w)
            return k
        self.mikser_yigin.addWidget(self._modul_kur(serit, alan, kaydir))
        self.sekme.addTab(self.mikser_yigin, "Mikser")
        for w, ad in zip(self._oto_kur(serit, izgara, alan), ("Otomasyon", "Denetçiler")):
            self.sekme.addTab(w, ad)
        self.sekme.addTab(self._sesler_kur(Olcer), "Sesler")
        self.sekme.addTab(self._olcum_kur(serit, dilimler, alan), "Ölçerler")
        self.sekme.addTab(self._sahne_kur(serit, alan), "Sahne")
        for i, r in enumerate(("adimlar", "piyano", "faderler", "egri", "topuz", "dalga", "olcer", "kareler")):
            self.sekme.setTabIcon(i, tema.simge(r, tema.YAZI2))
        self.sekme.adlari_al()
        self.sekme.currentChanged.connect(lambda _: self._sekme_degisti())
        self.duzen_d = MenuDugmesi("Düzen 1")
        tema.menu_tak(self.duzen_d, QMenu(self.duzen_d))
        self.duzen_d.menu().aboutToShow.connect(self._duzen_menusu)
        self.duzen_d.setToolTip("Aynı desenlerle birkaç ayrı diziliş")
        isaret = MenuDugmesi(tema.simge("bayrak"), "İşaret")
        tema.menu_tak(isaret, QMenu(isaret))
        isaret.menu().aboutToShow.connect(lambda: self._isaret_menusu(isaret.menu()))
        isaret.setToolTip("Çalma çizgisinin olduğu yere bölüm adı ya da tempo değişimi koy")
        self.klip_d, self.klip_g = {}, QButtonGroup(self)
        for ad, etiket, ipucu in (("ciz", "Çiz", "Tıkla koy, sürükle taşı"), ("bicak", "Böl", "Parçayı tıkladığın yerden böler"), ("sustur", "Sustur", "Parçayı silmeden susturur"),
                                  ("kaydir", "İçini kaydır", "Parça yerinde kalır, içindeki desen sağa sola kayar")):
            b = self.klip_d[ad] = self._arac_dugmesi({"bicak": "makas", "kaydir": "takas"}.get(ad, ad), etiket, ad == "ciz", True)
            b.setToolTip(f"{etiket}: {ipucu}")
            b.clicked.connect(lambda _, ad=ad: (setattr(self.duzen, "arac", ad), self.duzen.setFocus()))
            self.klip_g.addButton(b)
        self.mini = MiniHarita(self.duzen)
        ust = alan(serit(self.duzen_d, cizgi(), dilimler(self.klip_d.values()), cizgi(), isaret, None, izgara(self.duzen, "Yakınlığa göre")), alan(self.mini, self.duzen))
        self.duzen.setToolTip("Tıkla: açık deseni koy. Cetvelde Ctrl ile sürükle: döngü.")
        self.bolen = QSplitter(Qt.Vertical)
        self.bolen.addWidget(ust)
        self.bolen.addWidget(self.sekme)
        self.bolen.setChildrenCollapsible(False)
        self.bolen.setHandleWidth(11)  # kaydırma çubuğu sekmelere değmesin
        self.bolen.setSizes(ILK_YERLESIM[0])
        self.bolen.splitterMoved.connect(lambda *_: self._yerlesim_kaydet())
        self.bolen.setStretchFactor(1, 1)

    # ================= yerleşim =================

    def yerlesim(self):
        """Panellerin yeri: üst ve alt bölümün boyu, düzen altta mı, ayarlar solda mı, ayarlar gizli mi."""
        return [self.bolen.sizes(), *(e.isChecked() for e in (self.e_ters, self.e_solda, self.e_genis))]

    def yerles(self, y):
        for e, x in zip((self.e_ters, self.e_solda, self.e_genis), y[1:]):
            e.setChecked(bool(x))
        self._yerlesim_uygula()
        self.bolen.setSizes([int(x) for x in y[0]])
        self._yerlesim_kaydet()

    def _yerlesim_uygula(self):
        duzen = self.bolen.widget(1 - self.bolen.indexOf(self.sekme))
        self.bolen.insertWidget(int(self.e_ters.isChecked()), duzen)
        self.govde.setDirection(QHBoxLayout.RightToLeft if self.e_solda.isChecked() else QHBoxLayout.LeftToRight)
        self.panel.setHidden(self.e_genis.isChecked())

    def _yerlesim_degisti(self):
        boy, ters = self.bolen.sizes(), self.bolen.indexOf(self.sekme) == 0
        self._yerlesim_uygula()
        self.bolen.setSizes(boy[::-1] if ters != self.e_ters.isChecked() else boy)
        self._yerlesim_kaydet()

    def _yerlesimler(self, yeni=None):
        """Kayıtlı yerleşimler {ad: yerleşim}; "" en son kullanılandır. yeni verilirse yazılır."""
        if not self.VERI:
            return {}
        a = QSettings(str(self.VERI / "ayarlar.ini"), QSettings.IniFormat)
        if yeni is not None:
            a.setValue("muzik/yerlesim", json.dumps(yeni))
        try:
            return json.loads(a.value("muzik/yerlesim") or "{}")
        except ValueError:
            return {}

    def _yerlesim_kaydet(self, ad=""):
        if min(self.bolen.sizes()) > 0:  # pencere daha gösterilmediyse boylar belli değildir
            self._yerlesimler({**self._yerlesimler(), ad: self.yerlesim()})

    def _yerlesim_menusu(self):
        m, l = self.yer_menu, self._yerlesimler()
        m.clear()
        m.addAction("İlk hâli", lambda: self.yerles(ILK_YERLESIM))
        for ad in l:
            if ad:
                m.addAction(ad, lambda ad=ad: self.yerles(l[ad]))
        m.addSeparator()
        m.addAction("Şimdikini kaydet...", self._yerlesim_adla)
        if any(l):
            sil = m.addMenu("Sil")
            for ad in l:
                if ad:
                    sil.addAction(ad, lambda ad=ad: self._yerlesimler({a: x for a, x in l.items() if a != ad}))

    def _yerlesim_adla(self):
        ad, tamam = Sor.metin(self, "Yerleşimi kaydet", "Adı:")
        if tamam and ad.strip():
            self._yerlesim_kaydet(ad.strip()[:40])

    def _panel_kur(self):
        def kaydir(w):
            a = QScrollArea(widgetResizable=True)
            a.setFrameShape(QScrollArea.NoFrame)
            a.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            a.setWidget(w)
            return a

        def govde():
            w = QWidget()
            d = QVBoxLayout(w)
            d.setContentsMargins(8, 8, 8, 8)
            d.setSpacing(8)
            return w, d
        # kanal
        w, dis = govde()
        d = kart(dis, "ÇALGI")
        self.k_ad = QLineEdit()
        self.k_ad.setAccessibleName("Kanalın adı")
        self.k_ad.editingFinished.connect(self._kanal_adi)
        self.k_renk = QToolButton(toolTip="Kanalın rengi")
        self.k_renk.setPopupMode(QToolButton.InstantPopup)
        self.k_renk.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.k_renk.setFixedHeight(22)
        d.addWidget(self.k_ad)
        d.addLayout(satir("Renk", self.k_renk))
        self.k_calgi = MenuDugmesi(objectName="calgi")
        self.k_calgi.setIconSize(QSize(16, 16))
        self.k_calgi.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        tema.menu_tak(self.k_calgi, self._hazir_menusu(QMenu(self.k_calgi), self.calgi_degistir, True))
        self.k_calgi.setToolTip("Başka bir çalgı ya da hazır ses seç")
        d.addWidget(self.k_calgi)
        self.k_dalga = DalgaGoster()
        d.addSpacing(4)
        d.addWidget(self.k_dalga)
        d = kart(dis, "KANAL")
        self.k_kay = {}
        for ad, etiket, az, cok, ilk in (("duzey", "Düzey", 0, 125, 78), ("pan", "Yön", -100, 100, 0), ("perde", "Perde (yarım ses)", -48, 48, 0), ("salinim", "Salınım payı", 0, 200, 100)):
            o = self.k_kay[ad] = Kaydirici(dil.c(etiket, "ses"), az, cok, 1, ilk, arac=ad == "duzey")
            o.degisti.connect(lambda x, ad=ad: self._kanal_yaz(ad, int(x)))
            if ad in otomasyon.SESLER:
                o.setContextMenuPolicy(Qt.CustomContextMenu)
                o.customContextMenuRequested.connect(lambda yer, o=o, ad=ad: self.ayar_menusu(["kanal", self.kanal_no, ad], o.mapToGlobal(yer)))
            d.addWidget(o)
        self.k_kay["salinim"].setToolTip("Üstteki salınımın yüzde kaçı bu kanala uygulansın")
        self.k_iz = QComboBox()
        self.k_iz.activated.connect(lambda i: self._kanal_yaz("iz", i))
        d.addLayout(satir("Mikser izi", self.k_iz))
        self.k_kes = QCheckBox("Yeni nota öncekini sustursun")
        self.k_kes.clicked.connect(lambda x: self._kanal_yaz("kes", x))
        d.addWidget(self.k_kes)
        self.k_grup, self.k_katman = QComboBox(), MenuKutusu()
        self.k_grup.addItems(["Yok", *(str(i) for i in range(1, beste.KES_GRUBU + 1))])
        self.k_grup.setToolTip("Aynı gruptaki kanallar birbirini susturur: kapalı zil açık zili keser")
        self.k_grup.activated.connect(lambda i: self._kanal_yaz("kesgrup", i))
        d.addLayout(satir("Kesme grubu", self.k_grup))
        self.k_katman.menu().aboutToShow.connect(self._katman_menusu)
        self.k_katman.setToolTip("Bu kanalın notaları seçilen kanallarda da çalar")
        d.addLayout(satir("Katman", self.k_katman))
        d = kart(dis, "SES")
        self._derin_kur(d, satir, MenuKutusu())
        self.k_paneller, self.k_yigin = {}, QVBoxLayout()
        d.addLayout(self.k_yigin)
        dis.addStretch(1)
        kanal = kaydir(w)
        # mikser izi
        w, dis = govde()
        d = kart(dis, "İZ")
        self.m_ad = QLabel(objectName="altbaslik")
        d.addWidget(self.m_ad)
        self.m_cikis = QComboBox()
        self.m_cikis.activated.connect(self._cikis_yaz)
        self.m_cikis_satir = QWidget(objectName="bosluk")
        self.m_cikis_satir.setLayout(satir("Çıkış", self.m_cikis))
        self.m_cikis_satir.layout().setContentsMargins(0, 1, 0, 1)
        d.addWidget(self.m_cikis_satir)
        self.m_gen = Kaydirici("Genişlik", 0, 200, 1, 100, birim="%")
        self.m_gen.setToolTip("Sağ ile solun farkı. 0: tek kanal, 200: en geniş")
        self.m_gen.degisti.connect(lambda x: self._iz_yaz("gen", int(x), True))
        d.addWidget(self.m_gen)
        self.m_degis, self.m_faz = QCheckBox("Sağ ile sol yer değiştirsin"), QCheckBox("Fazı ters çevir")
        self.m_faz.setToolTip("Aynı kaynağın iki kaydı birbirini zayıflatıyorsa birinde aç")
        for ad, o in (("degis", self.m_degis), ("faz", self.m_faz)):
            o.clicked.connect(lambda x, ad=ad: self._iz_yaz(ad, x))
            d.addWidget(o)
        self.m_gonder = QVBoxLayout()
        self.m_gonder.setSpacing(2)
        d.addSpacing(4)
        d.addLayout(self.m_gonder)
        self.m_gonder_ekle = MenuDugmesi(tema.simge("yeni"), "Başka ize gönder")
        tema.menu_tak(self.m_gonder_ekle, QMenu(self.m_gonder_ekle))
        self.m_gonder_ekle.menu().aboutToShow.connect(self._gonder_menusu_doldur)
        d.addWidget(self.m_gonder_ekle)
        d = kart(dis, "EFEKTLER")
        s, b = QHBoxLayout(), MenuDugmesi(tema.simge("yeni"), "Efekt ekle")
        m = QMenu(b)
        for grup, turler in sesefekt.GRUPLAR:
            z = m.addMenu(dil.c(grup, "ses"))  # hepsi tek listede ekrana sığmıyor
            for tur in turler:
                z.addAction(sesefekt.EFEKTLER[tur].AD, lambda tur=tur: self.efekt_ekle(tur))
        m.addSeparator()
        z = m.addMenu("VST3 efektleri")
        z.aboutToShow.connect(lambda z=z: self._eklenti_menusu(z, False, self.eklenti_efekti))
        m.addSeparator()
        z = m.addMenu(tema.simge("kutular"), "Modüller")
        z.aboutToShow.connect(lambda z=z: self._modul_menusu(z))
        z = m.addMenu("Hazır zincirler")
        for ad, l in sesefekt.ZINCIRLER.items():
            z.addAction(ad, lambda ad=ad, l=l: self.zincir_ekle(l, ad))
        z = self.e_zincirler = m.addMenu("Benim zincirlerim")
        z.aboutToShow.connect(lambda z=z: self._zincir_menusu(z))
        m.addAction("Zinciri sakla...", self.zincir_sakla_sor)
        tema.menu_tak(b, m)
        self.e_ekle_d = b
        s.addWidget(b, 1)
        for simge, ipucu, islev in (("yukari", "Efekti öne al", lambda: self.efekt_tasi(-1)), ("asagi", "Efekti arkaya al", lambda: self.efekt_tasi(1)), ("sil", "Efekti sil", self.efekt_sil)):
            x = QToolButton(icon=tema.simge(simge), toolTip=ipucu)
            x.setAccessibleName(ipucu)
            x.clicked.connect(islev)
            s.addWidget(x)
        d.addLayout(s)
        self.e_liste = QListWidget(objectName="efektler")
        self.e_bos = QLabel("Bu izde efekt yok.", objectName="ipucu", alignment=Qt.AlignCenter)
        QVBoxLayout(self.e_liste.viewport()).addWidget(self.e_bos)
        self.e_liste.setAccessibleName("Efektler")
        self.e_liste.setFixedHeight(118)
        self.e_liste.setToolTip("Ses yukarıdan aşağı sırayla geçer. Baştaki işaret: aç ya da kapat.")
        self.e_liste.currentRowChanged.connect(self._efekt_sec)
        self.e_liste.itemChanged.connect(self._efekt_ac_kapa)
        d.addWidget(self.e_liste)
        d.addSpacing(4)
        self.e_ad = QLabel(objectName="altbaslik")
        d.addWidget(self.e_ad)
        self.e_egri, self.e_bozma = EkolayzerEgrisi(), BozmaEgrisi()
        for o in (self.e_egri, self.e_bozma):
            o.degisti.connect(self._egriden)
            d.addWidget(o)
        self.e_egri.secildi.connect(self._bant_goster)
        self.e_hazir = MenuDugmesi("Hazır eğriler")
        m = QMenu(self.e_hazir)
        for ad, l in sesefekt.CizgiBozma.HAZIR.items():
            m.addAction(ad, lambda l=l: self._egri_koy(l))
        tema.menu_tak(self.e_hazir, m)
        d.addWidget(self.e_hazir)
        self.e_dosya = MenuKutusu()
        self.e_dosya.menu().aboutToShow.connect(self._oda_menusu)
        self.e_dosya_satir = QWidget(objectName="bosluk")
        self.e_dosya_satir.setLayout(satir("Oda kaydı", self.e_dosya))
        d.addWidget(self.e_dosya_satir)
        self.e_yan = QComboBox()
        self.e_yan.activated.connect(self._yan_yaz)
        self.e_yan.setToolTip("Efekt, seçilen izin sesine göre açılıp kapanır. Kick çalınca bası kısmak gibi.")
        self.e_yan_satir = QWidget(objectName="bosluk")
        self.e_yan_satir.setLayout(satir("Dinlediği iz", self.e_yan))
        d.addWidget(self.e_yan_satir)
        self.e_kisma = QLabel(objectName="ipucu")
        d.addWidget(self.e_kisma)
        self.e_paneller, self.e_yigin = {}, QVBoxLayout()
        d.addLayout(self.e_yigin)
        self.e_kar = Kaydirici("Yuva karışımı", 0, 100, 1, 100, arac=True, birim="%")
        self.e_kar.setToolTip("Efektli sesin payı. 0: efekt duyulmaz, 100: yalnız efektli ses")
        self.e_kar.degisti.connect(self._yuva_yaz)
        d.addWidget(self.e_kar)
        self.e_cik = Kaydirici("Çıkış düzeyi", 0, 100, 1, 100, arac=True, birim="%")
        self.e_cik.degisti.connect(lambda x: self._kutu_yaz("cik", int(x)))
        self.e_yalniz = QCheckBox("Yalnız yankıyı ver")
        self.e_yalniz.setToolTip("Gelen ses geçmez, yalnız eklenen yankı duyulur. Kuru ses başka kablodan gidiyorsa aç.")
        self.e_yalniz.clicked.connect(lambda x: self._kutu_yaz("yalniz", x))
        d.addWidget(self.e_cik)
        d.addWidget(self.e_yalniz)
        self.e_kutu = KutuPaneli(self, satir)
        d.addWidget(self.e_kutu)
        dis.addStretch(1)
        self.panel = QStackedWidget()
        self.panel.addWidget(kanal)
        self.panel.addWidget(kaydir(w))
        self.panel.addWidget(kaydir(self._klip_paneli(kart, satir, govde)))
        self.panel.setFixedWidth(338)
        w = QWidget()
        d = self.govde = QHBoxLayout(w)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        d.addWidget(self.bolen, 1)
        d.addWidget(self.panel)
        self.setCentralWidget(w)

    def _menu_kur(self):
        def E(*a, **k):
            return self._eylem(*a, foto=False, **k)
        cubuk = self.menuBar()
        m = cubuk.addMenu("&Dosya")
        E(m, "Yeni", self.yeni, "Ctrl+N")
        ac = E(m, "Aç...", self.ac_sor, "Ctrl+O")
        E(m, "Örnek şarkıyı aç", self.ornek_ac)
        s = m.addMenu("Şablondan yeni")
        s.aboutToShow.connect(lambda s=s: self._sablon_menusu(s))
        m.addSeparator()
        kaydet = E(m, "Kaydet", self.proje_kaydet, "Ctrl+S")
        E(m, "Farklı kaydet...", self.farkli_kaydet, "Ctrl+Shift+S")
        m.addSeparator()
        E(m, "Proje notları...", self.notlar_ac, "Ctrl+Shift+N")
        m.addSeparator()
        E(m, "Ses dosyası ekle...", self.ses_ekle_sor, "Ctrl+I")
        E(m, "SoundFont ya da SFZ ekle...", self.cok_kayitli_sor)
        E(m, "Kayıtlardan çalgı kur...", self.calgi_kur_sor)
        E(m, "MIDI dosyası al...", self.midi_al_sor)
        E(m, "MIDI olarak kaydet...", self.midi_ver_sor)
        aktar = E(m, "Dışa aktar...", self.disa_aktar, "Ctrl+E")
        E(m, "Tepegöz'deki videoya müzik olarak gönder...", self.videoya_gonder)
        m.addSeparator()
        E(m, "Müziği kapat", self.belgeyi_kapat, "Ctrl+W")
        E(m, "Çıkış", self.close)

        m = cubuk.addMenu("Dü&zen")
        self.e_geri, self.e_ileri = E(m, "Geri al", lambda: self.gecmise_git(-1), "Ctrl+Z"), E(m, "İleri al", lambda: self.gecmise_git(1), "Ctrl+Y")
        E(m, "Geçmiş...", self.gecmis_ac, "Ctrl+Alt+Z")
        m.addSeparator()
        E(m, "Kes", lambda: self.kopyala(True), "Ctrl+X")
        E(m, "Kopyala", self.kopyala, "Ctrl+C")
        E(m, "Yapıştır", self.yapistir, "Ctrl+V")
        E(m, "Çoğalt", lambda: self.etkin().cogalt(), "Ctrl+B")
        E(m, "Hepsini seç", lambda: self.etkin().hepsini_sec(), "Ctrl+A")
        m.addSeparator()
        E(m, "Notaları ızgaraya oturt", self.oturt, "Ctrl+Q")
        E(m, "Notaları uç uca uzat", self.uzat, "Ctrl+L")
        self._arac_menusu(m.addMenu("Piyano araçları"))

        m = cubuk.addMenu("D&esen")
        E(m, "Yeni desen", self.desen_ekle, "F4")
        E(m, "Seçili parçalara ayrı desen", self.parcalari_ayir, "Ctrl+Shift+U")
        E(m, "Seçili parçaları sese çevir", self.parcalari_dok, "Ctrl+Shift+E")
        E(m, "Desenin kopyası", lambda: self.desen_ekle(True), "Ctrl+Shift+D")
        E(m, "Adını değiştir...", self.desen_adlandir, "F2")
        self.desen_renk = m.addMenu("Rengi")
        self._renk_menusu(self.desen_renk, lambda r: (self.desen().update(renk=r), self.degisti(notalar=False)))
        m.addSeparator()
        E(m, "Önceki desen", lambda: self._desen_gez(-1), "PgUp")
        E(m, "Sonraki desen", lambda: self._desen_gez(1), "PgDown")
        m.addSeparator()
        E(m, "Deseni sil", self.desen_sil)

        m = cubuk.addMenu("&Çalma")
        self.e_cal = E(m, "Çal ya da duraklat", self.cal, "Space")
        self.e_cal.setAutoRepeat(False)
        basa = E(m, "Durdur ve başa dön", self.dur, "Home")
        self.e_kayit = E(m, "Çalarken notaları ve düğmeleri kaydet", self._kayit_ac, "Ctrl+R", secmeli=True)
        E(m, "Mikrofondan kaydet ya da bitir", self.mikrofon_ac, "Ctrl+Shift+R")
        self.e_metronom = E(m, "Metronom", self._metronom_ac, "Ctrl+M", secmeli=True)
        E(m, "Tempoyu vurarak gir", self.tempo_vur, "F8")
        m.addSeparator()
        g = QActionGroup(self)
        self.e_kip = {False: E(m, "Yalnız açık desen", lambda _: self.kip(False), secmeli=True, grup=g), True: E(m, "Bütün şarkı", lambda _: self.kip(True), secmeli=True, grup=g)}
        E(m, "Çalma kipini değiştir", lambda: self.kip(not self.sarki), "L")
        m.addSeparator()
        self.e_klavye = E(m, "Bilgisayar klavyesiyle çal", lambda v: None, "Ctrl+T", secmeli=True)
        self.e_klavye.setChecked(True)
        E(m, "Klavye bir oktav aşağı", lambda: self._oktav(-1), "Ctrl+Down")
        E(m, "Klavye bir oktav yukarı", lambda: self._oktav(1), "Ctrl+Up")
        m.addSeparator()
        E(m, "Bütün sesleri sustur", self.sustur, "Ctrl+H")
        E(m, "Ses aygıtını yeniden bul", self.motor.aygiti_yenile)
        E(m, "MIDI klavyeyi bul", self.midi_yenile)
        E(m, "Ses ayarları...", lambda: self.ayarlari_ac("ses"))

        m = cubuk.addMenu("&Görünüm")
        for i, (ad, tus) in enumerate((("Kanallar", "F6"), ("Piyano", "F7"), ("Mikser", "F9"), ("Otomasyon", "F10"), ("Denetçiler", "F11"), ("Sesler", "F12"), ("Ölçerler", "Shift+F12"), ("Sahne", "Shift+F11"))):
            E(m, ad, lambda i=i: self.sekme.setCurrentIndex(i), tus).setIcon(self.sekme.tabIcon(i))
        m.addSeparator()
        self.e_ters = E(m, "Düzen altta", lambda _: self._yerlesim_degisti(), secmeli=True)
        self.e_solda = E(m, "Ayarlar solda", lambda _: self._yerlesim_degisti(), secmeli=True)
        self.e_genis = E(m, "Ayarları gizle", lambda _: self._yerlesim_degisti(), "Ctrl+F9", True)
        self.yer_menu = m.addMenu("Yerleşimler")
        self.yer_menu.aboutToShow.connect(self._yerlesim_menusu)
        self.arac_menu = m
        m = cubuk.addMenu("&Yardım")
        E(m, "Müzik eğitimi", self.egitim, "F1")
        E(m, "Kısayollar", self.kisayollar)
        E(m, "Kısayolları değiştir...", lambda: self.ayarlari_ac("kisayol"))
        self._kisayol_kur()

        t = self.cubuk = QToolBar(movable=False, floatable=False, objectName="genis")
        self.addToolBar(t)
        t.setIconSize(QSize(16, 16))
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        self.menu_d.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

        def dugme(e, ad, r):
            e.setIcon(tema.simge(r))
            e.setToolTip(f"{ad} ({e.shortcut().toString()})" if not e.shortcut().isEmpty() else ad)
            t.addAction(e)
            return t.widgetForAction(e)
        for x in ((ac, "Aç", "klasor"), (kaydet, "Kaydet", "kaydet"), (self.e_geri, "Geri al", "geri"), (self.e_ileri, "İleri al", "ileri")):
            dugme(*x)
        kapsul = QWidget(objectName="kapsul")  # çalma ile ilgili her şey tek gömülü çerçevede
        kapsul.setAttribute(Qt.WA_StyledBackground)
        ks = QHBoxLayout(kapsul)
        ks.setContentsMargins(5, 3, 8, 3)
        ks.setSpacing(3)
        for e, ad, r in ((basa, "Durdur ve başa dön", "basa"), (self.e_cal, "Çal ya da duraklat", "cal"), (self.e_kayit, "Çalarken notaları ve düğmeleri kaydet", "kayit"), (self.e_metronom, "Metronom", "metronom")):
            e.setIcon(tema.simge(r))
            e.setToolTip(f"{ad} ({e.shortcut().toString()})" if not e.shortcut().isEmpty() else ad)
            b = QToolButton(autoRaise=True)
            b.setDefaultAction(e)
            b.setIconSize(QSize(16, 16))
            ks.addWidget(b)
        self.kip_d = QPushButton()
        self.kip_d.setFixedWidth(82)
        self.kip_d.setIconSize(QSize(15, 15))
        self.kip_d.setToolTip("Çalınan: açık desen ya da bütün şarkı (L)")
        self.kip_d.clicked.connect(lambda: self.kip(not self.sarki))
        self.konum_yazi = QLabel(objectName="lcd")
        self.konum_yazi.setFixedSize(82, 26)
        self.konum_yazi.setAlignment(Qt.AlignCenter)
        self.konum_yazi.setToolTip("Ölçü : vuruş : adım")
        self.tempo, self.salinim, self.uzun, self.desen_sec_k = QDoubleSpinBox(), QSpinBox(), MenuKutusu(), QComboBox()
        self.tempo.setRange(20, 400)
        self.tempo.setDecimals(1)
        self.tempo.valueChanged.connect(lambda x: self._genel("tempo", x))
        self.salinim.setRange(0, 100)
        self.salinim.setPrefix("%")
        self.salinim.valueChanged.connect(lambda x: self._genel("salinim", x))
        self.salinim.setToolTip("Salınım: çift adımları geciktirir, ritim sallanır")
        self.uzun.setFixedWidth(84)
        self.uzun.setToolTip("Açık desenin uzunluğu")
        self.uzun.menu().aboutToShow.connect(self._uzunluk_menusu)
        self.desen_sec_k.setFixedWidth(116)
        self.desen_sec_k.setToolTip("Açık desen (Page Up, Page Down)")
        self.desen_sec_k.activated.connect(lambda i: self.desen_sec(self.v["desenler"][i]["id"]))
        for o, ad in ((self.tempo, "Tempo"), (self.salinim, "Salınım"), (self.uzun, "Desen uzunluğu"), (self.desen_sec_k, "Açık desen")):
            o.setAccessibleName(ad)
            if isinstance(o, QAbstractSpinBox):
                o.setKeyboardTracking(False)
                o.setButtonSymbols(QAbstractSpinBox.NoButtons)
                o.setFixedWidth(64)
        self.olcu_d = MenuKutusu()
        self.olcu_d.setFixedWidth(68)
        self.olcu_d.setAccessibleName("Ölçü")
        self.olcu_d.menu().aboutToShow.connect(self._olcu_menusu)
        self.olcu_d.setToolTip("Açık desenin ve şarkının ölçüsü")
        arti = QToolButton(icon=tema.simge("yeni"), toolTip="Yeni desen (F4)")
        arti.setAccessibleName("Yeni desen")
        arti.clicked.connect(lambda: self.desen_ekle())
        self.olcer = Olcer()
        self.tempo.setToolTip("Tempo. F8'e ritimle bas: tempo vuruşlarından bulunur.")
        for o in (cizgi(), self.kip_d, self.konum_yazi, 6, QLabel("Tempo", objectName="ad"), self.tempo, 6, QLabel("Salınım", objectName="ad"), self.salinim):
            ks.addSpacing(o) if isinstance(o, int) else ks.addWidget(o)
        t.addSeparator()
        t.addWidget(kapsul)
        desen = QWidget()  # açık desenle ilgili olanlar, düzenlendiği sekmelerin yanında
        d = QHBoxLayout(desen)
        d.setContentsMargins(0, 0, 8, 2)
        d.setSpacing(6)
        for o in (self.desen_sec_k, arti, 3, cizgi(), 3, self.uzun, self.olcu_d):  # iki çift: hangi desen, ne kadar
            d.addSpacing(o) if isinstance(o, int) else d.addWidget(o)
        self._odaksiz(desen)
        self.sekme.setCornerWidget(desen)
        b = QWidget(objectName="bosluk")
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        t.addWidget(b)
        t.addWidget(self.olcer)
        a = self._ust_aktar(aktar)
        t.addWidget(QLabel(" "))
        t.addAction(a)
        ana = t.widgetForAction(a)
        ana.setObjectName("ana")
        ana.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

    def resizeEvent(self, e):
        """Dar pencerede Ana menü düğmesi simgeye döner; yoksa Dışa aktar » menüsüne düşer."""
        super().resizeEvent(e)
        if self.menu_d.toolButtonStyle() == Qt.ToolButtonTextBesideIcon:
            self._cubuk_genis = self.cubuk.sizeHint().width()
        self.menu_d.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if self.width() >= self._cubuk_genis else Qt.ToolButtonIconOnly)

    def _hazir_menusu(self, m, islev, dosyali=False, kit=True):
        """islev(ad): hazır sesin adı, saklanan sesin yolu ya da ses dosyası için None. kit: kitler de görünür."""
        m.addAction(tema.simge("ara"), "Seslerde ara...", lambda: self.ses_ara(islev, kit))
        a = m.addMenu(tema.simge("kaydet"), "Benim seslerim")
        a.aboutToShow.connect(lambda a=a: self._sakli_menusu(a, islev, kit))
        a.hovered.connect(lambda e: self._tanit(e.data()))
        a.aboutToHide.connect(lambda: self._tanit(None))
        if kit:
            a = m.addMenu(tema.simge("tasarim"), "VST3 çalgıları")
            a.aboutToShow.connect(lambda a=a: self._eklenti_menusu(a, True, lambda yol, ad: islev((yol, ad))))
        m.addSeparator()
        for grup, h in calgi.HAZIR.items():
            if grup == "Kit" and not kit:
                continue
            a = m.addMenu(tema.simge(HAZIR_SIMGE.get(grup, "nota")), grup)
            for ad in h:
                a.addAction(ad, lambda ad=ad: islev(ad)).setData(ad)
            a.hovered.connect(lambda e: self._tanit(e.data()))
            a.aboutToHide.connect(lambda: self._tanit(None))
        if dosyali:
            m.addSeparator()
            m.addAction(tema.simge("dalga"), "Ses dosyası...", lambda: islev(None))
        return m

    def _tanit(self, ad):
        """Menüde üstünde durulan çalgının örneği; hızla geçilenler çalmaz. None: susturur."""
        if ad == self.tanitilan:
            return
        if self.tanitilan and not self.tanit_saat.isActive():
            self.motor.dinle(None)
        self.tanitilan = ad
        self.tanit_saat.start() if ad else self.tanit_saat.stop()

    @staticmethod
    def _arac_dugmesi(ad, etiket, secili, yazili=False):
        b = QPushButton(tema.simge({"ciz": "kalem"}.get(ad, ad)), f" {etiket}" if yazili else "", checkable=True, checked=secili)
        b.setIconSize(QSize(14, 14) if yazili else QSize(18, 18))
        if not yazili:
            b.setFixedWidth(38)
        b.setAccessibleName(etiket)
        return b

    def _arac_menusu(self, m):
        for i, (_, l) in enumerate(ARAC_KAROLARI):
            if i:
                m.addSeparator()
            for ad, _, simge in l:
                m.addAction(tema.simge(simge), ad + ("..." if ad in besteci.ARACLAR or ad == "Makamlar" else ""), lambda ad=ad: self.arac_calistir(ad))
        return m

    def arac_calistir(self, ad):
        """Ayarı olan aracın penceresini açar, olmayanı hemen uygular."""
        if ad in besteci.ARACLAR:
            self.arac_ac(ad)
        elif ad == "Makamlar":
            self.makam_penceresi()
        else:
            self.arac_uygula({"Koma seslerine çek": besteci.komala, "Bitişikleri birleştir": besteci.birlestir, "Gamın dışındakileri gama çek": besteci.gama}[ad])

    @staticmethod
    def _renk_menusu(m, islev):
        from PyQt5.QtGui import QIcon, QPixmap
        for ad, r in zip(("Amber", "Yeşil", "Mavi", "Kırmızı", "Mor", "Turkuaz", "Hardal", "Pembe", "Zeytin", "Gri"), beste.RENKLER):
            p = QPixmap(16, 16)
            p.fill(QColor(r))
            m.addAction(QIcon(p), ad, lambda r=r: islev(r))
        return m

    # ================= parçaların sorduğu =================

    def desen(self):
        return beste.bul(self.v["desenler"], self.desen_no)

    def kanal(self):
        return beste.bul(self.v["kanallar"], self.kanal_no) or {"id": 0, "renk": tema.SIFIR, "ad": "", "iz": 0}

    def yeni_no(self):
        return beste.yeni_no(self.v)

    def izgara(self, gorunum):
        """Yapışma aralığı, vuruş."""
        g = IZGARALAR[self.izgaralar[gorunum].currentText()]
        vurus, olcu = self.olcu(gorunum is self.duzen)
        if g:
            return olcu if g == OLCU else g
        aralik = (ADIM, vurus, olcu) if gorunum is self.duzen else (6, 12, ADIM, vurus, olcu)
        return next((g for g in aralik if g * gorunum.px >= 11), olcu)

    def olcu(self, sarki):
        """(vuruşun, ölçünün boyu): şarkıda ya da açık desende."""
        return beste.olcu(self.v, None if sarki else self.desen())

    def calan_tik(self, sarki):
        """Çizgi nerede: şarkıda ya da açık desende. Görünmeyecekse None."""
        if self.sahnede:
            x = next((y for y in self.motor.sahne.items() if (sahne.bul(self.v, y[0], y[1][0]) or {}).get("desen") == self.desen_no), None) if self.caliyor and not sarki else None
            return x and max(self.tik - x[1][1], 0) % self.desen()["uzun"]
        if self.sarki == sarki:
            return self.tik
        if self.sarki and self.caliyor:  # şarkı çalarken açık desenin neresindeyiz
            for p in self.v["parcalar"]:
                if p.get("desen") == self.desen_no and p["bas"] <= self.tik < p["bas"] + p["uzun"]:
                    return (self.tik - p["bas"] + p["ofset"]) % self.desen()["uzun"]
        return None

    def calan_adim(self):
        t = self.calan_tik(False) if self.caliyor else None
        return None if t is None else int(t // ADIM)

    # ================= değişiklik ve geçmiş =================

    def degisti(self, notalar=True, sonra=False, bekle=False):
        """Projede değişiklik oldu. sonra: geçmişe fare bırakılınca yazılır; bekle: az sonra yazılır (tekerlek, kaydırıcı)."""
        self.yeni_nota |= notalar
        if not self.yukle_t.isActive():
            self.yukle_t.start()
        self._ciz()
        if bekle:
            self.bekle.start()
        elif not sonra:
            self.adim()

    def _ciz(self):
        for o in (self.raf, self.piyano, self.duzen, self.mini, self.mikser, self.kutular, self.egriler, self.sahneler):
            o.update()

    def _motora_ver(self):
        self.motor.yukle(self.v, self.sarki, "sahne" if self.sahnede else self.desen_no, self.ornekler, self.yeni_nota)
        self.yeni_nota = False

    def adim(self):
        """Projenin şimdiki hâlini geçmişe yazar; değişiklik yoksa bir şey yapmaz."""
        self.bekle.stop()
        if kutucek.ertele(self.adim):
            return
        m = json.dumps(self.v)
        if m != self.gecmis[self.sira]:
            self.gecmis[self.sira + 1:] = [m]
            if len(self.gecmis) > 300:
                del self.gecmis[0]
            self.sira = len(self.gecmis) - 1
            self._kayitlari_esle()
            self._baslik()

    def gecmise_git(self, yon):
        self.adim()
        if not 0 <= self.sira + yon < len(self.gecmis):
            return
        self.sira += yon
        self.v = json.loads(self.gecmis[self.sira])
        self._kayitlari_esle()
        self._yer_bul()
        self._her_seyi_goster()
        self._baslik()

    def _yer_bul(self):
        """Seçili kanal, desen ve iz hâlâ varsa kalır, yoksa ilkine geçilir."""
        self.piyano.secim, self.duzen.secim = [], []
        if not beste.bul(self.v["kanallar"], self.kanal_no):
            self.kanal_no = self.v["kanallar"][0]["id"] if self.v["kanallar"] else 0
        if not beste.bul(self.v["desenler"], self.desen_no):
            self.desen_no = self.v["desenler"][0]["id"]
        self.iz_no = min(self.iz_no, len(self.v["mikser"]) - 1)

    def _baslik(self):
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        if getattr(self, "p_gecmis", None) and self.p_gecmis.isVisible():
            self.p_gecmis.goster()
        self.setWindowTitle(f"{'*' if self.kaydedilmemis_mi() else ''}{self.ad} - {self.AD}" if self.acik else self.AD)

    def _her_seyi_goster(self):
        """Proje baştan değişti: bütün ekranı ve motoru yeniler."""
        for o, x in ((self.tempo, self.v["tempo"]), (self.salinim, self.v["salinim"])):
            o.blockSignals(True)
            o.setValue(x)
            o.blockSignals(False)
        self._gamlari_doldur()
        self._sesleri_goster()
        self._panel_sec()
        self.klip_goster()
        self._desenleri_goster()
        self._gruplari_goster()
        self._duzen_goster()
        self._sahne_goster()
        self._yardimcilari_goster()
        self.kanal_goster(True)
        self._iz_goster()
        self._oto_goster()
        self._kip_goster()
        self.yeni_nota = True
        self._motora_ver()
        for o in (self.raf, self.duzen, self.piyano, self.mikser):
            o.olc()
        self._ciz()

    def haber(self, metin):
        self.bildir(metin)
        self.bildirim_sure.start()

    # ================= çalma =================

    def cal(self, bos_da=False):
        if self.sahnede and self.caliyor:
            self.dur()
            return
        if self.caliyor:
            self.caliyor = False
            self.motor.dur()
            self.motor.git(self.tik)
        else:
            if self.sarki and not self.v["parcalar"] and not bos_da:
                self.haber("Şarkı düzeni boş. Üstteki alana tıklayıp deseni yerleştir ya da L ile yalnız deseni çal.")
                return
            if not self.motor.aygit:
                self.motor.aygiti_yenile()
            if self.yukle_t.isActive():
                self.yukle_t.stop()
                self._motora_ver()
            son = beste.sarki_sonu(self.v) if self.sarki else self.desen()["uzun"]
            self.tik = 0.0 if self.tik >= son and not bos_da else self.tik
            self.motor.cal(self.tik)
            self.caliyor = True
        self._kip_goster()

    def dur(self):
        self.caliyor = False
        self.motor.dur()
        d = self.v["dongu"] if self.sarki else None
        self.tik = float(d[0]) if d and self.tik > d[0] else 0.0
        self.motor.git(self.tik)
        self._birak_hepsi()
        if self.sahnede:
            self._sahneden_cik()
        self._kip_goster()
        self._ciz()

    def git(self, tik, sarki):
        if self.sahnede:
            self.dur()
        if sarki != self.sarki:
            self.kip(sarki)
        self.tik = tik if sarki else min(tik, self.desen()["uzun"] - 1)
        self.motor.git(self.tik)
        self._konum_goster()
        (self.duzen if sarki else self.piyano).update()

    def kip(self, sarki):
        """Yalnız açık desen mi, bütün şarkı mı çalınsın."""
        if self.sahnede:
            self.dur()
        if sarki != self.sarki:
            self.konumlar[self.sarki] = self.tik
            self.sarki = sarki
            self.tik = 0.0 if self.caliyor else self.konumlar[sarki]
            self.yeni_nota = True
            self._motora_ver()
            self.motor.git(self.tik)
        self._kip_goster()
        self._ciz()

    def _kip_goster(self):
        self.kip_d.setText("Sahne" if self.sahnede else "Şarkı" if self.sarki else "Desen")
        self.kip_d.setIcon(tema.simge("kareler" if self.sahnede else "zaman" if self.sarki else "dongu"))
        self.e_kip[self.sarki].setChecked(True)
        self.e_cal.setIcon(tema.simge("duraklat" if self.caliyor else "cal", tema.VURGU if self.caliyor else tema.YAZI))
        self._konum_goster()

    def _konum_goster(self):
        t, (vurus, olcu) = int(self.tik), self.olcu(self.sarki or self.sahnede)
        self.konum_yazi.setText(f"{t // olcu + 1}:{t % olcu // vurus + 1}:{t % olcu % vurus // ADIM + 1}")

    def _metronom_ac(self, v):
        self.motor.metronom(v)

    def _kayit_ac(self, v):
        self.kayitta = v
        self._son_oynama = None
        if v and self.caliyor and (self.sarki or self.sahnede):
            self.statusBar().showMessage("Şimdi oynattığın düğmeler çalışına yazılır; durunca Çalınanı düzene yaz'a bas." if self.sahnede else "Şimdi oynattığın düğmeler düzene otomasyon olarak yazılır. Nota yazmak için desen kipine geç (L).", 8000)
        elif v:
            self.kip(False)
            self.statusBar().showMessage("Çal'a bas, sonra klavyeyle ya da piyanodaki tuşlarla çal: notalar açık desene, oynattığın düğmeler eğriye yazılır.", 8000)

    def sustur(self):
        if self.caliyor:
            self.cal()
        self.motor.sifirla()
        self._motora_ver()

    def _yurut(self):
        """Saniyede 30 kez: çalma çizgisi ve göstergeler."""
        m = self.motor
        if self.caliyor:
            if m.bitti:
                self.dur()
            else:
                self.tik = m.tik
                self._konum_goster()
        self._oto_yurut()
        self._olcum_yurut()
        self._eklentileri_yurut()
        self._sahne_yurut()
        for o in (self.duzen, self.piyano, self.egriler):
            if o.isVisible():
                o.yurut()
        tepe, vuran = m.tepeler()
        if tepe is not None:
            self.olcer.yurut(tepe[0])
            if self.mikser.isVisible():
                self.mikser.yurut(tepe)
            if self.raf.isVisible():
                v = {k: max(vuran.get(k, 0) * 1.6, self.raf.vuran.get(k, 0) - 0.12) for k in {*vuran, *self.raf.vuran}}
                self.raf.yurut({k: x for k, x in v.items() if x > 0.02}, self.calan_adim())
        e = self.efekt()
        egri = bool(e) and e["tur"] == "eko" and e["acik"] and self.e_egri.isVisible()
        m.izle(e["id"] if egri else None)
        if egri:
            self.e_egri.tayf_yaz(m.tayf)
        if e and self.panel.currentIndex() == 1 and e["id"] in m.kisma:
            self.e_kisma.setText(virgul(f"Şu an kıstığı: {abs(m.kisma[e['id']]):.1f} dB"))
        self.yuk_yazi.setText(f"İşlemci %{min(m.yuk, 9.99) * 100:.0f}")

    def showEvent(self, e):
        super().showEvent(e)
        if not self.motor.acik:
            self.motor.ac()
            self.motor.ses_ayari(self.ses_ayari())
            self.motor.metronom(self.e_metronom.isChecked())
            self.motor.kanal(self.kanal_no)
            self.motor.yukle(self.v, self.sarki, "sahne" if self.sahnede else self.desen_no, self.ornekler)
            self.motor.git(self.tik)
            self.ekran_t.start()
            self.midi_ac()
            self.raf.setFocus()

    def hideEvent(self, e):
        """Başka modüle geçince ses aygıtı bırakılır."""
        super().hideEvent(e)
        if not e.spontaneous():
            self.sesi_kapat()

    def sesi_kapat(self):
        if self.kaydeden:  # mikrofon açık kalmasın; o ana kadarki kayıt düzene konur
            self._mikrofon_bitir()
        if self.motor.acik:
            if self.caliyor:
                self.cal()
            self.ekran_t.stop()
            if self.o_mik:
                self.o_mik.kapat()
                self.o_mik = None
            self.midi.kapat()
            self.motor.kapat()

    def _ses_hatasi(self, m):
        self.sesi_kapat()
        self.caliyor = False
        self._kip_goster()
        self.bildir(f"Ses motoru durdu: {m}", dugme=("Yeniden başlat", self._sesi_ac))

    def _sesi_ac(self):
        self.showEvent(QShowEvent())

    # --- bilgisayar klavyesi ---

    def _tus_perdesi(self, e):
        kod = e.nativeScanCode() if sys.platform == "win32" else 0
        ad = chr(e.key()) if 32 < e.key() < 127 else ""
        i = next((i for i, (k, h) in enumerate(TUSLAR) if (k == kod if kod else h == ad)), None)
        return None if i is None else 60 + 12 * self.oktav + i

    def keyPressEvent(self, e):
        p = self._tus_perdesi(e) if self.e_klavye.isChecked() and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier) else None
        if p is None or not 0 <= p <= 127 or not self.kanal_no:
            super().keyPressEvent(e)
        elif not e.isAutoRepeat() and p not in self.basili and not self._sahne_notasi(p):
            self.nota_bas(p)

    def keyReleaseEvent(self, e):
        p = self._tus_perdesi(e)
        if p in self.basili and not e.isAutoRepeat():
            self.nota_birak(p)
        else:
            super().keyReleaseEvent(e)

    def nota_bas(self, p, guc=100):
        ses_p = p + self.ince(p) / 100 if self.ince(p) else p
        self.motor.bas(self.kanal_no, ses_p, guc)
        nota = None
        if self.kayitta and self.caliyor and not self.sarki and not self.sahnede:
            g, d = self.izgara(self.piyano), self.desen()
            davul = self.kanal()["tur"] in calgi.KISA
            t = self.motor.tik
            nota = self.nota(int(round(t / g) * g) % d["uzun"], 0 if davul and g % ADIM == 0 else g, p, guc)
            d["nota"].setdefault(str(self.kanal_no), []).append(nota)
            self.degisti(sonra=True)
        self.basili[p] = self.kanal_no, nota, ses_p

    def nota_birak(self, p):
        kanal, nota, ses_p = self.basili.pop(p)
        self.motor.birak(kanal, ses_p)
        if nota:
            if nota[1]:
                g, uzun = self.izgara(self.piyano), self.desen()["uzun"]
                t = self.motor.tik
                nota[1] = int(min(max(g, round(((t - nota[0]) % uzun) / g) * g), uzun - nota[0]))
                self.degisti(sonra=True)
            self.adim()

    def _birak_hepsi(self):
        for p in list(self.basili):
            self.nota_birak(p)

    def _oktav(self, n):
        self.oktav = max(-4, min(4, self.oktav + n))
        self.statusBar().showMessage(f"Klavyenin ilk tuşu (Z): Do{4 + self.oktav}", 4000)

    def event(self, e):
        if e.type() == QEvent.WindowDeactivate:
            self._birak_hepsi()
        return super().event(e)

    # ================= genel ayarlar, desenler =================

    def _genel(self, ad, x):
        if self.v[ad] != x:
            self.v[ad] = x
            self.degisti(notalar=ad == "salinim", bekle=True)

    def _desenleri_goster(self):
        self.desen_sec_k.clear()
        from PyQt5.QtGui import QIcon, QPixmap
        for d in self.v["desenler"]:
            p = QPixmap(10, 10)
            p.fill(QColor(d["renk"]))
            self.desen_sec_k.addItem(QIcon(p), d["ad"])
        self.desen_sec_k.setCurrentIndex(self.v["desenler"].index(self.desen()))
        self.uzun.setText(f"{self.desen_olcusu()} ölçü")
        self.olcu_d.setText("{}/{}".format(*self.desen().get("olcu") or self.v.get("olcu") or (4, 4)))

    def _olcu_menusu(self):
        m = self.olcu_d.menu()
        m.clear()
        for alt, x, ilk in ((m, self.desen(), self.desen().get("olcu") or self.v.get("olcu", [4, 4])), (m.addMenu("Bütün şarkı"), self.v, self.v.get("olcu", [4, 4]))):
            for o in OLCULER:
                a = alt.addAction("{}/{}".format(*o), lambda o=o, x=x: self.olcu_yaz(x, o))
                a.setCheckable(True)
                a.setChecked(list(o) == list(ilk))

    def olcu_yaz(self, x, o):
        """x: desen ya da projenin kendisi. Desenlerin ölçü sayısı korunur."""
        sayi = [(d, max(1, round(d["uzun"] / beste.olcu(self.v, d)[1]))) for d in self.v["desenler"] if x is self.v or d is x]
        x["olcu"] = list(o)
        for d, n in sayi:
            if x is self.v:
                d.pop("olcu", None)
            d["uzun"] = n * beste.olcu(self.v, d)[1]
        self.degisti()
        self._her_seyi_goster()

    def desen_sec(self, no):
        self.desen_no = no
        self.piyano.secim = []
        self._desenleri_goster()
        self._oto_goster()
        self.raf.olc()
        self.piyano.ortala()
        if not self.sarki:
            self.tik = min(self.tik, self.desen()["uzun"] - 1)
            self.yeni_nota = True
            self._motora_ver()
        self._ciz()

    def _desen_gez(self, yon):
        l = self.v["desenler"]
        self.desen_sec(l[(l.index(self.desen()) + yon) % len(l)]["id"])

    def desen_ekle(self, kopya=False):
        d = beste.desen_ekle(self.v, self.desen() if kopya else None)
        self.degisti()
        self.desen_sec(d["id"])

    def desen_sil(self):
        n = sum(p.get("desen") == self.desen_no for p in self.v["parcalar"])
        if len(self.v["desenler"]) == 1:
            self.haber("Son desen silinemez.")
            return
        beste.desen_sil(self.v, self.desen_no)
        self._yer_bul()
        self.degisti()
        self.desen_sec(self.desen_no)
        self.haber("Desen silindi" + (f", düzendeki {n} parçası da kalktı" if n else "") + ". Geri almak için Ctrl+Z.")

    def desen_adlandir(self):
        self._adlandir(self.desen(), "Desenin adı")
        self._desenleri_goster()

    def _adlandir(self, o, baslik):
        ad, tamam = Sor.metin(self, "Adını değiştir", baslik + ":", o["ad"])
        if tamam and ad.strip():
            o["ad"] = ad.strip()[:40]
            self.degisti(notalar=False)

    def desen_olcusu(self):
        """Açık desen kaç ölçü sürer."""
        return -(-self.desen()["uzun"] // self.olcu(False)[1])

    def _uzunluk_menusu(self):
        m, n = self.uzun.menu(), self.desen_olcusu()
        m.clear()
        for x in sorted({1, 2, 4, 8, 16, n}):
            a = m.addAction(f"{x} ölçü", lambda x=x: self.uzunluk_yaz(x))
            a.setCheckable(True)
            a.setChecked(x == n)
        m.addSeparator()
        m.addAction("Başka...", self._uzunluk_sor)

    def _uzunluk_sor(self):
        n, tamam = Sor.tam(self, "Desenin uzunluğu", "Kaç ölçü (1-64):", self.desen_olcusu(), 1, 64)
        if tamam:
            self.uzunluk_yaz(n)

    def uzunluk_yaz(self, n):
        self.desen()["uzun"] = n * self.olcu(False)[1]
        self.uzun.setText(f"{n} ölçü")
        self.raf.olc()
        self.piyano.olc()
        self.degisti()

    def _parcayi_ac(self, no):
        self.desen_sec(no)
        l = self.desen()["nota"]
        dolu = [k["id"] for k in self.v["kanallar"] if l.get(str(k["id"]))]
        if dolu and self.kanal_no not in dolu:
            self.kanal_sec(dolu[0])
        self.sekme.setCurrentIndex(0 if self.raf.adimli(l.get(str(self.kanal_no), [])) else 1)

    def iz_adlandir(self, i):
        self._adlandir(self.v["izler"][i], "İzin adı")

    def iz_menusu(self, i, yer):
        z, m = self.v["izler"][i], QMenu(self)
        m.addAction("Aç" if z["sessiz"] else "Sustur", lambda: (z.update(sessiz=not z["sessiz"]), self.degisti()))
        m.addAction("Yalnız bunu çal" if not z.get("solo") else "Hepsini çal", lambda: (z.update(solo=not z.get("solo")), self.degisti()))
        m.addAction("Adını değiştir...", lambda: self.iz_adlandir(i))
        self._renk_menusu(m.addMenu("Rengi"), lambda r: (z.update(renk=r), self.degisti(notalar=False)))
        m.addAction("Bu izdeki parçaları seç", lambda: (setattr(self.duzen, "secim", [p for p in self.v["parcalar"] if p["iz"] == i]), self.duzen.update()))
        m.addSeparator()
        m.addAction("Alta iz ekle", lambda: self._iz_ekle())
        m.exec_(yer)

    def _duzen_menusu(self):
        m = self.duzen_d.menu()
        m.clear()
        for i, x in enumerate(self.v.get("duzenler") or [{"ad": "Düzen 1"}]):
            a = m.addAction(x["ad"], lambda i=i: self._duzen_isi(lambda: beste.duzen_sec(self.v, i)))
            a.setCheckable(True)
            a.setChecked(i == self.v.get("duzen", 0))
        m.addSeparator()
        self._oneri_menusu(m.addMenu(tema.simge("degnek"), "Desenlerden düzen kur"))
        m.addAction("Yeni boş düzen", lambda: self._duzen_isi(lambda: beste.duzen_ekle(self.v)))
        m.addAction("Bu düzenin kopyası", lambda: self._duzen_isi(lambda: beste.duzen_ekle(self.v, True)))
        if len(self.v.get("duzenler", ())) > 1:
            m.addAction("Adını değiştir...", lambda: (self._adlandir(self.v["duzenler"][self.v["duzen"]], "Düzenin adı"), self._duzen_goster()))
            m.addAction("Bu düzeni sil", lambda: self._duzen_isi(lambda: beste.duzen_sil(self.v)))

    def _duzen_goster(self):
        self.duzen_d.setText((self.v.get("duzenler") or [{"ad": "Düzen 1"}])[self.v.get("duzen", 0)]["ad"])

    def _duzen_isi(self, f):
        if self.caliyor:
            self.dur()
        f()
        self.duzen.secim = []
        self.degisti()
        self._her_seyi_goster()

    def _isaret_menusu(self, m):
        m.clear()
        t = int(round(self.tik / PPQ) * PPQ) if self.sarki else int(self.konumlar[True] // PPQ * PPQ)
        olcu = self.olcu(True)[1]
        m.addAction(f"{t // olcu + 1}. ölçüye bölüm adı...", lambda: self.isaret_koy(t))
        m.addAction(f"{t // olcu + 1}. ölçüde tempo değişimi...", lambda: self.tempo_koy(t, 0))
        m.addAction(f"{t // olcu + 1}. ölçüye kadar tempo geçişi...", lambda: self.tempo_koy(t, 1))
        for baslik, ad, f in (("Git", "isaretler", lambda x: self.git(float(x[0]), True)), ("Bölüm adını sil", "isaretler", None), ("Tempo değişimini sil", "tempolar", None)):
            if self.v.get(ad):
                a = m.addMenu(baslik)
                for x in self.v[ad]:
                    a.addAction(f"{x[0] // olcu + 1}. ölçü: {x[1]}", (lambda x=x, f=f: f(x)) if f else lambda x=x, ad=ad: (self.v[ad].remove(x), self.degisti(notalar=False)))

    def isaret_koy(self, t, ad=None):
        if ad is None:
            ad, _ = Sor.metin(self, "Bölüm adı", "Ad (Giriş, Nakarat gibi):")
        if ad.strip():
            self.v["isaretler"] = sorted([x for x in self.v.get("isaretler", ()) if x[0] != t] + [[t, ad.strip()[:40]]])
            self.degisti(notalar=False)

    def tempo_koy(self, t, gecis, x=None):
        """t'de tempoyu değiştirir. gecis: önceki değişimden buraya kadar yavaş yavaş."""
        if t <= 0:
            self.haber("Şarkının başındaki tempo üstteki kutudan ayarlanır. Çizgiyi ileri al.")
            return
        if x is None:
            x, tamam = Sor.ondalik(self, "Tempo", "Yeni tempo:", beste.tempo(self.v, t), 20, 400, 1)
            if not tamam:
                return
        self.v["tempolar"] = sorted([y for y in self.v.get("tempolar", ()) if y[0] != t] + [[t, x, gecis]])
        self.degisti()

    def parcalari_ayir(self):
        """Seçili parçalara kendi desenlerini verir."""
        if not self.duzen.secim:
            self.haber("Önce düzende parça seç: Ctrl ile sürükle ya da Ctrl ile tıkla.")
            return
        l = [p for p in self.duzen.secim if "klip" not in p]
        if not l:
            self.haber("Seçilenler ses klibi; onların deseni yok.")
            return
        for p in l:
            d = beste.parca_ayir(self.v, p)
        self.degisti()
        self.desen_sec(d["id"])

    def _iz_ekle(self):
        self.v["izler"].append({"ad": f"İz {len(self.v['izler']) + 1}", "sessiz": False})
        self.duzen.olc()
        self.degisti(notalar=False)

    # ================= kanallar =================

    def kanal_sec(self, no):
        if no != self.kanal_no:
            self._birak_hepsi()
            self.kanal_no = no
            self.piyano.secim = []
            self.motor.kanal(no)
        self.kanal_goster(True)
        if self.sekme.currentIndex() == 2:
            self.iz_sec(self.kanal()["iz"])
        self._ciz()

    def kanal_goster(self, hepsi=False):
        """Sağdaki kanal panelini seçili kanalla doldurur. hepsi: çalgının ayarları ve dalga biçimi de."""
        k = beste.bul(self.v["kanallar"], self.kanal_no)
        self.panel.widget(0).setEnabled(bool(k))
        self.p_kanal.setText(f'<span style="color:{k["renk"]}">●</span>&nbsp; {html.escape(k["ad"])}' if k else "Kanal yok")
        if not k:
            return
        for ad, o in self.k_kay.items():
            o.yaz(k.get(ad, 100))
        self.k_grup.setCurrentIndex(k.get("kesgrup", 0))
        self.k_katman.setText(", ".join(x["ad"] for x in self.v["kanallar"] if x["id"] in k.get("katman", ()))[:24] or "Yok")
        if not hepsi:
            return
        self.k_ad.setText(k["ad"])
        self.k_renk.setStyleSheet(f"QToolButton {{ background: {k['renk']}; border: 1px solid {tema.SIFIR}; border-radius: 4px; }} QToolButton::menu-indicator {{ image: none; width: 0; }}")
        tema.menu_tak(self.k_renk, self._renk_menusu(QMenu(self.k_renk), lambda r: (k.update(renk=r), self.degisti(notalar=False), self.kanal_goster(True))))
        ses_ad = k["ayar"].get("ses") if k["tur"] in ("ornek", "kayit") else k["ayar"].get("ad") if k["tur"] == "eklenti" else k["ayar"]["tur"] if k["tur"] == "davul" else k["ayar"]["calgi"] if k["tur"] in calgi.GERCEK else calgi.hazir_adi(k["tur"], k["ayar"])
        ses_ad = "" if ses_ad == calgi.ADLAR[k["tur"]] else ses_ad
        self.k_calgi.setText(" " + calgi.ADLAR[k["tur"]] + (f" · {ses_ad}" if ses_ad else ""))
        self.k_calgi.setIcon(tema.simge(TUR_SIMGE.get(k["tur"], "nota")))
        self.k_iz.clear()
        self.k_iz.addItems([m["ad"] if not i else f"{i}. {m['ad']}" for i, m in enumerate(self.v["mikser"])])
        self.k_iz.setCurrentIndex(k["iz"])
        self.k_kes.setChecked(k["kes"])
        p = self._panel(self.k_paneller, self.k_yigin, k["tur"], calgi.AYARLAR, self._calgi_yaz)
        p.yaz(k["ayar"])
        self._dalga_ciz()

    def _panel(self, paneller, yigin, tur, tanimlar, islev):
        """Türün ayar panelini gösterir; panel ilk istenişte kurulur."""
        if tur and tur not in paneller:
            p = paneller[tur] = PedPaneli(self, satir) if tur == "kit" else self._modul_paneli(islev) if tur == "modul" else self._eklenti_paneli(paneller is self.e_paneller, islev) if tur == "eklenti" else self.ayar_paneli(tur, tanimlar[tur], islev, (lambda ad: ["efekt", self.efekt_no, ad]) if paneller is self.e_paneller else None)
            yigin.addWidget(p)
        for t, p in paneller.items():
            p.setVisible(t == tur)
        return paneller.get(tur)

    def _eklenti_paneli(self, efekt, islev):
        p = EklentiPaneli(self, MenuDugmesi, (lambda: ("efekt", self.efekt_no)) if efekt else lambda: ("kanal", self.kanal_no))
        p.degisti.connect(islev)
        self._odaksiz(p)
        return p

    def _modul_paneli(self, islev):
        p = ModulPaneli(self, lambda ad, yer: self.ayar_menusu(["efekt", self.efekt_no, ad], yer))
        p.degisti.connect(islev)
        self._odaksiz(p)
        return p

    def ayar_paneli(self, tur, tanim, islev, hedef=None):
        """hedef(ad): ayarın otomasyondaki karşılığı; verilirse sağ tıkta otomasyon menüsü çıkar."""
        p = AyarPaneli(tur, tanim, hedef and (lambda ad, yer: self.ayar_menusu(hedef(ad), yer)))
        p.degisti.connect(islev)
        self._odaksiz(p)
        return p

    def _dalga_ciz(self):
        k = self.kanal()
        if not k:
            return
        x = calgi.uret(k["tur"], k["ayar"], min(127, max(0, 60 + k["perde"])), int(0.4 * ses.HIZ), self.ornekler)
        self.k_dalga.setVisible(k["tur"] != "eklenti")
        self.k_dalga.yaz(x[:, :2 * ses.HIZ], k["renk"])
        self._derin_goster()

    def _calgi_yaz(self, ad, x):
        self.kanal()["ayar"][ad] = x
        self.degisti(notalar=False, bekle=True)
        self._derin_goster()
        if not self.dalga_saat.isActive():  # sürüklerken ses her adımda baştan hesaplanmasın
            self.dalga_saat.start()

    def _kanal_yaz(self, ad, x):
        self.kanal()[ad] = x
        self.oynandi(["kanal", self.kanal_no, ad])
        self.degisti(notalar=ad == "salinim", bekle=True)

    def _katman_menusu(self):
        m, k = self.k_katman.menu(), self.kanal()
        m.clear()
        for x in self.v["kanallar"]:
            if x is not k:
                a = m.addAction(x["ad"], lambda no=x["id"]: self.katman_degistir(k, no))
                a.setCheckable(True)
                a.setChecked(x["id"] in k.get("katman", ()))

    def katman_degistir(self, k, no):
        l = k.setdefault("katman", [])
        l.remove(no) if no in l else l.append(no)
        self.degisti()
        self.kanal_goster()

    def _gruplari_goster(self):
        l = sorted({k["grup"] for k in self.v["kanallar"] if k.get("grup")})
        if self.raf.grup not in l:
            self.raf.grup = None
        self.r_grup.clear()
        self.r_grup.addItems(["Bütün kanallar", *l])
        self.r_grup.setCurrentText(self.raf.grup or "Bütün kanallar")
        self.r_grup.setVisible(bool(l))
        self.raf.olc()

    def _grup_goster(self, i):
        self.raf.grup = self.r_grup.itemText(i) if i else None
        self.raf.olc()

    def gruba_koy(self, k, ad):
        if ad is None:
            ad, tamam = Sor.metin(self, "Yeni grup", "Grubun adı:")
            if not tamam or not ad.strip():
                return
        k["grup"] = ad.strip()[:30]
        self.degisti(notalar=False)
        self._gruplari_goster()

    def adim_kaydir(self, n):
        l = self.desen()["nota"].get(str(self.kanal_no))
        if l:
            l[:] = besteci.kaydir(l, n, self.desen()["uzun"])
            self.degisti()

    def _kanal_adi(self):
        k, ad = self.kanal(), self.k_ad.text().strip()[:40]
        if ad and k["id"] and ad != k["ad"]:
            m = self.v["mikser"][k["iz"]]
            if k["iz"] and m["ad"] == k["ad"]:
                m["ad"] = ad
            k["ad"] = ad
            self.degisti(notalar=False)
            self.kanal_goster()

    def kanal_ekle(self, ad):
        if ad is None:
            self.ses_ekle_sor()
            return
        t = self.ses_tanimi(ad)
        if t:
            self._kanal_eklendi(beste.kanal_ekle(self.v, *t))

    def _kanal_eklendi(self, k):
        self.degisti()
        self.raf.grup = None  # süzgeç açıksa yeni kanal gizli kalmasın
        self._gruplari_goster()
        self.kanal_sec(k["id"])
        QTimer.singleShot(0, lambda: self.raf_kay.verticalScrollBar().setValue(9999))
        self.motor.yukle(self.v, self.sarki, "sahne" if self.sahnede else self.desen_no, self.ornekler)
        self.motor.bas(k["id"], 60, 100, ses.HIZ // 2)

    def calgi_degistir(self, ad):
        if ad is None:
            self.ses_ekle_sor(self.kanal())
            return
        t = self.ses_tanimi(ad)
        if not t:
            return
        tur, ayar, ad = t
        k = self.kanal()
        eski = k["ad"]
        if any(eski in h for h in calgi.HAZIR.values()):  # adını kullanıcı vermediyse yeni sesin adını alsın
            k["ad"] = ad
            if k["iz"] and self.v["mikser"][k["iz"]]["ad"] == eski:
                self.v["mikser"][k["iz"]]["ad"] = ad
        k["tur"] = tur
        k["ayar"], k["kes"] = {**calgi.varsayilan(k["tur"]), **ayar}, k["tur"] == "davul"
        self.degisti()
        self.kanal_goster(True)
        self._motora_ver()
        self.motor.bas(k["id"], 60, 100, ses.HIZ // 2)
        self.setFocus()

    def kanal_doldur(self, a):
        if not self.kanal_no:
            return
        n = self.desen()["uzun"] // ADIM
        self.desen()["nota"][str(self.kanal_no)] = [[i * ADIM, 0, 60, 100, 0] for i in (range(-a // 2, n, -a) if a < 0 else range(0, n, a) if a else ())]
        self.degisti()

    def kanal_solo(self, k):
        k["solo"] = not k["solo"]
        self.degisti(notalar=False)

    def kanal_iz_sor(self, k, yer):
        m = QMenu(self)
        for i, z in enumerate(self.v["mikser"]):
            e = m.addAction(z["ad"] if not i else f"{i}. {z['ad']}", lambda i=i: (k.update(iz=i), self.degisti(notalar=False), self.kanal_goster(True)))
            e.setCheckable(True)
            e.setChecked(i == k["iz"])
        m.exec_(yer)

    def kanal_menusu(self, k, yer):
        m = QMenu(self)
        self._hazir_menusu(m.addMenu("Çalgıyı değiştir"), self.calgi_degistir, True)
        m.addAction("Sesi sakla...", lambda: self.sesi_sakla_sor(k))
        m.addAction("Piyanoda aç", lambda: self.piyano_ac(k["id"]))
        m.addAction("Hepsini çal" if k["solo"] else "Yalnız bunu çal", lambda: self.kanal_solo(k))
        g = m.addMenu("Grubu")
        for ad in sorted({x["grup"] for x in self.v["kanallar"] if x.get("grup")}):
            a = g.addAction(ad, lambda ad=ad: self.gruba_koy(k, ad))
            a.setCheckable(True)
            a.setChecked(k.get("grup") == ad)
        g.addAction("Yeni grup...", lambda: self.gruba_koy(k, None))
        if k.get("grup"):
            g.addAction("Gruptan çıkar", lambda: self.gruba_koy(k, ""))
        m.addAction("Notalarını temizle", lambda: self.kanal_doldur(0))
        m.addSeparator()
        m.addAction("Kopyasını ekle", lambda: self.kanal_kopyala(k))
        m.addAction("Kanalı sil", lambda: self.kanal_sil(k))
        m.exec_(yer)

    def kanal_kopyala(self, k):
        y = beste.kanal_ekle(self.v, k["tur"], json.loads(json.dumps(k["ayar"])), f"{k['ad']} 2")
        y.update({a: json.loads(json.dumps(k[a])) for a in ("duzey", "pan", "perde", "kes", "salinim", "kesgrup", "katman", "grup") if a in k})
        self._kanal_eklendi(y)

    def kanal_sil(self, k):
        beste.kanal_sil(self.v, k["id"])
        self._yer_bul()
        self.degisti()
        self._gruplari_goster()
        self.kanal_goster(True)
        self.haber(f"\"{k['ad']}\" silindi. Geri almak için Ctrl+Z.")

    def piyano_ac(self, no, tik=0):
        if no != self.kanal_no:
            self.kanal_sec(no)
        self.sekme.setCurrentIndex(1)
        self.piyano.ortala()
        self.piyano.yatay.setValue(max(0, int(tik * self.piyano.px) - 100))
        self.piyano.setFocus()

    def _panel_sec(self):
        self.panel.setCurrentIndex(2 if self.klip() else int(self.sekme.currentIndex() == 2))

    def _sekme_degisti(self):
        i = self.sekme.currentIndex()
        self.sekme.cornerWidget().setVisible(i in (0, 1, 3, 4))  # öbür sekmeler desene bağlı değil
        self.sekme.daralt()
        self.klip_no = None  # sağda yeniden sekmenin kendi ayarları
        self._panel_sec()
        self.duzen.update()
        if i == 5:
            self._sesler_ac()
        elif i == 6:
            self._olcum_ac()
        elif i == 1:
            self.piyano.ortala()
            self.piyano.setFocus()
        elif i == 2 and not self.modul():
            self.iz_sec(self.kanal()["iz"])

    # ================= düzen menüsü =================

    def etkin(self):
        """Kes, kopyala gibi işlerin uygulanacağı görünüm: odak düzendeyse düzen, değilse açık kanalın notaları."""
        return self.duzen if self.duzen.hasFocus() else self.piyano

    def kopyala(self, kes=False):
        g = self.etkin()
        if g is self.piyano and self.sekme.currentIndex() != 1:
            g.secim = list(g.ogeler())  # kanal rafında kanalın bütün notaları
        if not g.secim:
            self.statusBar().showMessage("Kopyalamak için önce seç: Ctrl ile sürükle ya da Ctrl+A.", 5000)
            return
        self.pano = g, g.pano_al()
        if kes:
            g.sil(g.secim)
            g.secim = []
            self.degisti()

    def yapistir(self):
        if not self.pano:
            return
        g, l = self.pano
        t = self.calan_tik(g is self.duzen) or 0
        desenler = {d["id"] for d in self.v["desenler"]}
        g.pano_koy([x for x in l if g is self.piyano or "klip" in x or x["desen"] in desenler], int(t // g.izgara() * g.izgara()))

    def oturt(self):
        p = self.piyano
        g = p.izgara()
        for n in p.secim or p.notalar():
            n[0] = int(round(n[0] / g) * g)
        self.degisti()

    def arac_sec(self, ad):
        self.piyano.arac = ad
        self.arac_d[ad].setChecked(True)
        self.piyano.setFocus()

    def arac_ac(self, ad, sekme=1):
        """Aracın penceresini açar; notasız çalışamayan araç boş kanalda uyarır."""
        if not self.kanal_no:
            return
        self._birak_hepsi()
        self.sekme.setCurrentIndex(sekme)
        if ad in besteci.ADIM_ARACLARI:
            self.piyano.secim = []
        if not besteci.tanim(ad)[2] and not self.piyano.notalar():
            self.haber("Bu kanalda nota yok. Önce nota yaz ya da Araçlar'dan Ezgi üret'i dene.")
            return
        self.adim()
        p = AracPenceresi(self, ad)
        p.setAttribute(Qt.WA_DeleteOnClose)
        yer = self.panel.mapToGlobal(self.panel.rect().topLeft())  # sağ panelin üstüne: notalar görünür kalsın
        p.move(yer.x() - max(0, p.sizeHint().width() - self.panel.width()), yer.y())
        p.exec_()
        self.piyano.setFocus()

    def arac_uygula(self, islev):
        p = self.piyano
        l = p.secim or p.notalar()
        if l:
            yeni = islev(l, None, self.gam_ortami())
            kalan = [n for n in p.notalar() if not p.secili(n)] if p.secim else []
            p.secim = yeni if p.secim else []
            self.desen()["nota"][str(self.kanal_no)] = kalan + yeni
            self.degisti()

    def tempo_vur(self):
        """Ritimle basılan tuşun aralığından tempo; iki saniye durunca baştan başlar."""
        t = time.monotonic()
        self.vurulan = [*(self.vurulan[-7:] if self.vurulan and t - self.vurulan[-1] < 2 else []), t]
        if len(self.vurulan) > 2:
            self.tempo.setValue(round(60 * (len(self.vurulan) - 1) / (t - self.vurulan[0]), 1))
        else:
            self.statusBar().showMessage("Ritimle basmayı sürdür: üçüncü vuruştan sonra tempo değişir.", 2000)

    def uzat(self):
        """Her notayı kendinden sonra başlayan notaya kadar uzatır."""
        l = sorted(self.piyano.secim or self.piyano.notalar(), key=lambda n: n[0])
        bas = sorted({n[0] for n in l} | {self.desen()["uzun"]})
        for n in l:
            n[1] = next((b for b in bas if b > n[0]), n[0] + (n[1] or ADIM)) - n[0]
        self.degisti()

    # ================= mikser =================

    def iz_sec(self, i):
        self.iz_no, self.efekt_no, self.modul_no = i, None, None
        self._iz_goster()
        self.mikser.update()

    def efekt(self):
        """Seçili efekt: izin yuvasındaki ya da açık modülün kutusu."""
        m = self.modul()
        return beste.bul(self.v["mikser"][self.iz_no]["efekt"], self.efekt_no) or m and next((k for k in m["ayar"]["graf"]["kutu"] if k["id"] == self.efekt_no and k["tur"] in sesefekt.EFEKTLER), None)

    def yuva(self):
        """Seçili efektin yuvası; kutu seçiliyse modülü."""
        return self.modul() or self.efekt()

    def _iz_adi(self, i):
        return self.v["mikser"][i]["ad"] if not i else f"{i}. {self.v['mikser'][i]['ad']}"

    def _iz_goster(self):
        m = self.v["mikser"][self.iz_no]
        self.m_ad.setText(self._iz_adi(self.iz_no))
        self.m_cikis_satir.setVisible(self.iz_no > 0)
        self.m_gonder_ekle.setVisible(self.iz_no > 0)
        self.m_cikis.clear()
        for i in range(len(self.v["mikser"])):
            if i != self.iz_no:
                self.m_cikis.addItem(self._iz_adi(i), i)
        self.m_cikis.setCurrentIndex(self.m_cikis.findData(m["cikis"]))
        self.m_gen.yaz(m["gen"])
        self.m_degis.setChecked(m["degis"])
        self.m_faz.setChecked(m["faz"])
        while self.m_gonder.count():
            w = self.m_gonder.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for g in m["gonder"]:
            w = QWidget(objectName="bosluk")
            s = QHBoxLayout(w)
            s.setContentsMargins(0, 0, 0, 0)
            s.setSpacing(0)
            o = Kaydirici(f"→ {self.v['mikser'][g[0]]['ad']}", 0, 100, 1, 50, arac=True)
            o.yaz(g[1])
            o.degisti.connect(lambda x, g=g: (g.__setitem__(1, int(x)), self.degisti(notalar=False, bekle=True)))
            b = QToolButton(icon=tema.simge("sil"), toolTip="Göndermeyi kaldır")
            b.clicked.connect(lambda _, g=g: (m["gonder"].remove(g), self.degisti(notalar=False), self._iz_goster()))
            s.addWidget(o, 1)
            s.addWidget(b)
            self.m_gonder.addWidget(w)
        if not self.efekt():
            self.efekt_no = self.modul_no if self.modul() else m["efekt"][0]["id"] if m["efekt"] else None
        self.e_liste.blockSignals(True)
        self.e_liste.clear()
        for e in m["efekt"]:
            o = QListWidgetItem(sesefekt.adi(e))
            o.setFlags(o.flags() | Qt.ItemIsUserCheckable)
            o.setCheckState(Qt.Checked if e["acik"] else Qt.Unchecked)
            self.e_liste.addItem(o)
            if e["id"] in (self.efekt_no, self.modul_no):
                self.e_liste.setCurrentItem(o)
        self.e_liste.blockSignals(False)
        self.e_ekle_d.setEnabled(len(m["efekt"]) < beste.EN_COK_EFEKT)
        self._modul_goster()
        self._efekt_goster()

    def _efekt_goster(self):
        e, kutu = self.efekt(), self.kutu()
        ozel = bool(self.kablo_no) or bool(kutu) and kutu["tur"] not in sesefekt.EFEKTLER  # efekt olmayan kutu ya da kablo
        self.e_kutu.setVisible(ozel)
        if ozel:
            self.e_kutu.goster(kutu, self.kablo_no)
            e = None
        sinif = sesefekt.EFEKTLER[e["tur"]] if e else None
        self.e_ad.setText(sesefekt.adi(e) if e else "" if not ozel else self.kutu_adi(kutu) if kutu else "Kablo")
        self.e_ad.setVisible(bool(e) or ozel)
        self.e_cik.setVisible(bool(e) and bool(kutu))
        self.e_yalniz.setVisible(bool(e) and bool(kutu) and sinif.KATAR)
        self.e_bos.setVisible(not self.e_liste.count())
        self.e_egri.setVisible(bool(e) and e["tur"] == "eko")
        self.e_bozma.setVisible(bool(e) and e["tur"] == "cizgi")
        self.e_hazir.setVisible(bool(e) and e["tur"] == "cizgi")
        self.e_dosya_satir.setVisible(bool(e) and e["tur"] == "kayitoda" and e["ayar"]["yer"] == "Kendi dosyam")
        self.e_kar.setVisible(bool(e) and not any(x[1] == "Karışım" for x in sinif.AYARLAR))
        self.e_yan_satir.setVisible(bool(e) and sinif.YAN and not kutu)
        self.e_kisma.setVisible(bool(e) and e["tur"] in ("komp", "sinir", "cokbant"))
        self.e_kisma.setText("Şu an kıstığı: 0,0 dB")
        p = self._panel(self.e_paneller, self.e_yigin, e and e["tur"], {t: s.AYARLAR for t, s in sesefekt.EFEKTLER.items()}, self._efekt_yaz)
        if not e:
            return
        p.yaz(e["ayar"])
        self.e_kar.yaz(e["kar"])
        if kutu:
            self.e_cik.yaz(e["cik"])
            self.e_yalniz.setChecked(e["yalniz"])
        self._egriye(e)
        if e["tur"] == "eko":
            self._bant_goster(self.e_egri.sec)
        elif e["tur"] == "kayitoda":
            self.e_dosya.setText(e["ayar"].get("ses") or "Seç...")
        if sinif.YAN and not kutu:
            self.e_yan.clear()
            self.e_yan.addItem("Kendisi", 0)
            for i in range(1, len(self.v["mikser"])):
                if i != self.iz_no:
                    self.e_yan.addItem(self._iz_adi(i), i)
            self.e_yan.setCurrentIndex(self.e_yan.findData(e["yan"]))

    def _efekt_sec(self, i):
        if i >= 0:
            self.efekt_no, self.kutu_no, self.kablo_no = self.v["mikser"][self.iz_no]["efekt"][i]["id"], None, None
            if self.modul_no:  # başka modülse kutuları açılır, değilse miksere dönülür
                self.modul_no = self.efekt_no
                self._modul_goster()
            self._efekt_goster()

    def _efekt_ac_kapa(self, o):
        self.v["mikser"][self.iz_no]["efekt"][self.e_liste.row(o)]["acik"] = o.checkState() == Qt.Checked
        self.degisti(notalar=False)

    def _efekt_yaz(self, ad, x):
        e = self.efekt()
        e["ayar"][ad] = x
        self.oynandi(["efekt", e["id"], ad])
        self._egriye(e)
        if ad == "yer":
            self.e_dosya_satir.setVisible(x == "Kendi dosyam")
        self.degisti(notalar=False, bekle=True)

    def _egriye(self, e):
        o = {"eko": self.e_egri, "cizgi": self.e_bozma}.get(e["tur"])
        if o:
            o.yaz(e["ayar"])

    def _egriden(self, ad, x):
        self._efekt_yaz(ad, x)
        self.e_paneller[self.efekt()["tur"]].yaz(self.efekt()["ayar"])

    def _egri_koy(self, l):
        self.efekt()["ayar"].update(zip(sesefekt.CizgiBozma.GIZLI, l))
        self._egriye(self.efekt())
        self.degisti(notalar=False)

    def _bant_goster(self, i):
        if 0 < i <= sesefekt.Ekolayzer.BANT and "eko" in self.e_paneller:
            self.e_paneller["eko"].bant_goster(i)

    def _yuva_yaz(self, x):
        self._kutu_yaz("kar", int(x))

    def _kutu_yaz(self, ad, x):
        self.efekt()[ad] = x
        self.degisti(notalar=False, bekle=True)

    def _iz_yaz(self, ad, x, bekle=False):
        self.v["mikser"][self.iz_no][ad] = x
        self.degisti(notalar=False, bekle=bekle)

    def efekt_ekle(self, tur, **ayar):
        m = self.v["mikser"][self.iz_no]
        if len(m["efekt"]) < beste.EN_COK_EFEKT:
            e = beste.efekt(self.v, tur, **ayar)
            m["efekt"].append(e)
            self.efekt_no = e["id"]
            self.degisti(notalar=False)
            self._iz_goster()

    def efekt_sil(self):
        l, e = self.v["mikser"][self.iz_no]["efekt"], self.yuva()
        if e:
            l.remove(e)
            self.degisti(notalar=False)
            self._iz_goster()

    def efekt_tasi(self, yon):
        l, e = self.v["mikser"][self.iz_no]["efekt"], self.yuva()
        if e and 0 <= l.index(e) + yon < len(l):
            i = l.index(e)
            l[i], l[i + yon] = l[i + yon], l[i]
            self.degisti(notalar=False)
            self._iz_goster()

    def _bagla(self, o, ad, x):
        """Bağlantıyı değiştirir; izler halka olacaksa eskisine döner ve söyler."""
        eski, o[ad] = o[ad], x
        try:
            beste.sira(self.v)
            self.degisti(notalar=False)
        except ValueError as e:
            o[ad] = eski
            self.haber(str(e))
        self._iz_goster()

    def _cikis_yaz(self, _):
        self._bagla(self.v["mikser"][self.iz_no], "cikis", self.m_cikis.currentData())

    def _yan_yaz(self, _):
        self._bagla(self.efekt(), "yan", self.e_yan.currentData())

    def _gonder_menusu_doldur(self):
        m, z = self.m_gonder_ekle.menu(), self.v["mikser"][self.iz_no]
        m.clear()
        for i in range(1, len(self.v["mikser"])):
            if i != self.iz_no and not any(g[0] == i for g in z["gonder"]):
                m.addAction(self._iz_adi(i), lambda i=i: self.gonder_ekle(i))

    def gonder_ekle(self, i):
        z = self.v["mikser"][self.iz_no]
        self._bagla(z, "gonder", [*z["gonder"], [i, 50]])

    def mikser_adlandir(self, i):
        self._adlandir(self.v["mikser"][i], "İzin adı")
        self._iz_goster()
        self.kanal_goster(True)

    def mikser_menusu(self, i, yer):
        z, m = self.v["mikser"][i], QMenu(self)
        m.addAction("Adını değiştir...", lambda: self.mikser_adlandir(i))
        m.addAction("Düzeyini ve yönünü sıfırla", lambda: (z.update(duzey=80, pan=0), self.degisti(notalar=False)))
        for ad, (etiket, *_) in otomasyon.SESLER.items():
            m.addAction(f"{dil.c(etiket, 'ses')} otomasyonu ve bağları...", lambda ad=ad: self.ayar_menusu(["iz", i, ad], yer))
        m.addAction("Efektlerini kaldır", lambda: (z.update(efekt=[]), self.degisti(notalar=False), self._iz_goster()))
        m.addSeparator()
        m.addAction("Mikser izi ekle", self._mikser_ekle)
        m.exec_(yer)

    def _mikser_ekle(self):
        n = len(self.v["mikser"])
        if n < 100:
            self.v["mikser"].append(beste.iz(f"İz {n}"))
            self.degisti(notalar=False)
            self.mikser.olc()
            self.iz_sec(n)

    # ================= dosya =================

    def belge(self, v, ornekler, ad, proje=None):
        """Projeyi ekrana getirir; geçmiş baştan başlar."""
        self.kurtarma_sil()
        if self.caliyor:
            self.cal()
        if self.kaydeden:
            self._mikrofon_bitir()
        self._birak_hepsi()
        self.bekle.stop()
        self.klip_no, self.ozetler, self.silinen = None, {}, {}
        self.v, self.ornekler, self.ad, self.proje, self.acik = v, ornekler, ad, proje, True
        self.gecmis, self.sira = [json.dumps(v)], 0
        self.kayitli = self.gecmis[0]
        self.motor.sifirla()
        self.tik, self.konumlar = 0.0, {False: 0.0, True: 0.0}
        self.iz_no, self.son_calis = 0, None
        self.sarki = bool(v["parcalar"])
        self.desen_no, self.kanal_no = v["desenler"][0]["id"], v["kanallar"][0]["id"] if v["kanallar"] else 0
        self._yer_bul()
        self.motor.git(0.0)
        self._her_seyi_goster()
        self._baslik()

    def yeni(self):
        if self.birakilabilir():
            self.belge(beste.bos(), {}, "Yeni müzik")

    def ornek_ac(self):
        if self.birakilabilir():
            self.belge(beste.ornek(), {}, "Örnek şarkı")

    def ac_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Aç", str(Path(self.proje).parent) if self.proje else "", f"Müzik projesi ve MIDI (*{beste.UZANTI} *.mid *.midi)")
        if yol:
            self.proje_yukle(yol)

    def _dene(self, baslik, f):
        """Dosya işlemini bekleme imleciyle yürütür; hata olursa gösterir ve False döner."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        hata = None
        try:
            f()
        except Exception as e:  # noqa: BLE001  dosya kütüphanelerinin hata türleri çok çeşitli
            hata = str(e) or type(e).__name__
        finally:
            QApplication.restoreOverrideCursor()
        if hata:
            QMessageBox.warning(self, baslik, hata)
        return not hata

    def proje_yukle(self, yol):
        if not self.birakilabilir():
            return
        yol = Path(yol)
        if yol.suffix.lower() in (".mid", ".midi"):
            def al():
                v = beste.bos()
                v["kanallar"] = []
                for i, m in enumerate(v["mikser"][1:], 1):
                    m["ad"] = f"İz {i}"
                v["desenler"][0] = d = beste.midi_ekle(v, yol)
                del v["desenler"][1:]
                v["parcalar"].append({"id": beste.yeni_no(v), "iz": 0, "bas": 0, "uzun": d["uzun"], "ofset": 0, "desen": d["id"]})
                self.belge(v, {}, yol.stem)
                self.son_ekle(yol)
            self._dene("Açılamadı", al)
        else:
            self._dene("Açılamadı", lambda: self.belge(*beste.ac(yol), yol.name, str(yol)))

    def proje_kaydet(self):
        return self._yaz(self.proje) if self.proje else self.farkli_kaydet()

    def farkli_kaydet(self):
        yol, _ = QFileDialog.getSaveFileName(self, "Projeyi kaydet", self.proje or str(Path.home() / f"{Path(self.ad).stem}{beste.UZANTI}"), f"Müzik projesi (*{beste.UZANTI})")
        return bool(yol) and self._yaz(yol if yol.lower().endswith(beste.UZANTI) else yol + beste.UZANTI)

    def _yaz(self, yol):
        self.adim()
        if not self._dene("Kaydedilemedi", lambda: beste.kaydet(self.v, self.ornekler, yol)):
            return False
        self.proje, self.ad, self.kayitli = yol, Path(yol).name, self.gecmis[self.sira]
        self.kurtarma_sil()
        self._baslik()
        self.statusBar().showMessage("Kaydedildi.", 4000)
        return True

    def ses_ekle_sor(self, kanal=None):
        tur = " ".join("*" + u for u in (*ses.ACILAN, *COK_KAYITLI))
        yollar, _ = QFileDialog.getOpenFileNames(self, "Ses dosyası ekle", "", f"Ses dosyaları ({tur})")
        for y in yollar[:1] if kanal else yollar:
            self.ses_ekle(y, kanal)

    def ses_ekle(self, yol, kanal=None):
        """Ses dosyasını yeni bir kanala koyar; kanal verilirse onun çalgısı olur."""
        if Path(yol).suffix.lower() in COK_KAYITLI:
            self.cok_kayitli_ekle(yol, kanal)
            return
        ad = self.ses_ac(yol)
        if not ad:
            return
        if kanal:
            kanal.update(tur="ornek", ayar={**calgi.varsayilan("ornek"), "ses": ad}, ad=ad, kes=False)
            self.degisti()
            self.kanal_goster(True)
        else:
            self._kanal_eklendi(beste.kanal_ekle(self.v, "ornek", {"ses": ad}, ad))

    def midi_al_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "MIDI dosyası al", "", "MIDI (*.mid *.midi)")
        if yol:
            self.midi_al(yol)

    def midi_al(self, yol):
        """MIDI'yi açık projeye yeni desen ve kanallar olarak ekler."""
        d = []
        if self._dene("Alınamadı", lambda: d.append(beste.midi_ekle(self.v, yol))):
            self.degisti()
            self.desen_sec(d[0]["id"])
            self._her_seyi_goster()
        else:
            self.v = json.loads(self.gecmis[self.sira])  # yarım kalan kanallar gitsin
            self._yer_bul()
            self._her_seyi_goster()

    def midi_ver_sor(self):
        yol, _ = QFileDialog.getSaveFileName(self, "MIDI olarak kaydet", str(dosya.bos_ad(Path.home() / f"{Path(self.ad).stem}.mid")), "MIDI (*.mid)")
        if yol:
            yol = yol if yol.lower().endswith((".mid", ".midi")) else yol + ".mid"
            if self._dene("Kaydedilemedi", lambda: beste.midi_yaz(yol, self.v, bool(self.v["parcalar"]), self.desen())):
                self.bildir(f"✓ {Path(yol).name}", yol)

    def disa_aktar(self):
        p = DisaAktar(self, bool(self.v["parcalar"]))
        if not p.exec_():
            return
        ne, bicim = p.ne.currentText(), p.bicim.currentText()
        uz = ses.KAYIT[bicim][0]
        ad = Path(self.ad).stem + (f" {self.desen()['ad']}" if ne == "Açık desen" else "")
        yol, _ = QFileDialog.getSaveFileName(self, "Dışa aktar", str(dosya.bos_ad((Path(self.proje).parent if self.proje else Path.home()) / f"{ad}{uz}")), f"Ses (*{uz})")
        if yol:
            self.sese_cevir(yol if yol.lower().endswith(uz) else yol + uz, bicim, ne, p.tavan.isChecked() and p.tavan.isEnabled())

    def videoya_gonder(self):
        """Şarkıyı WAV olarak yazar, bitince Tepegöz'deki videoya ekletir."""
        if not self.v["parcalar"]:
            self.haber("Düzende parça yok. Önce desenlerini Düzen'e diz.")
            return
        yol, _ = QFileDialog.getSaveFileName(self, "Şarkının sesi nereye yazılsın?", str(dosya.bos_ad((Path(self.proje).parent if self.proje else Path.home()) / f"{Path(self.ad).stem}.wav")), "Ses (*.wav)")
        if yol:
            self.videoya = str(Path(yol if yol.lower().endswith(".wav") else yol + ".wav"))
            self.sese_cevir(self.videoya, "WAV, 16 bit", tavan=True)

    def sese_cevir(self, yol, bicim, ne="Bütün şarkı", tavan=False):
        """Arka planda sese çevirip yazar; bu sırada düzenleme sürebilir."""
        self.aktar_dur = False
        v, o, desen, yol = json.loads(json.dumps(self.v)), dict(self.ornekler), self.desen_no, Path(yol)

        def is_():
            izler = [i for i in range(1, len(v["mikser"])) if any(k["iz"] == i for k in v["kanallar"]) or any(g[0] == i for m in v["mikser"] for g in m["gonder"])] \
                if "izleri" in ne else [None]
            n, depo = 0, motor.Depo()
            for j, i in enumerate(izler):
                def ilerle(a, j=j):
                    self.ilerledi.emit((j + a) / len(izler))
                    return not self.aktar_dur
                x = motor.dok(v, o, ne != "Açık desen", desen, depo, ilerle, i)
                if x is None:
                    return None
                if i is not None and np.abs(x).max() < 1e-4:
                    continue  # bu izden ses çıkmıyor
                if tavan:
                    x = x * (0.966 / max(float(np.abs(x).max()), 1e-6))
                ad = "".join(c for c in v["mikser"][i]["ad"] if c not in '<>:"/\\|?*') if i is not None else ""
                ses.yaz(yol if i is None else yol.with_name(f"{yol.stem} {i:02d} {ad}{yol.suffix}"), x, bicim)
                n += 1
            return n
        self.aktar_isci.ekle(str(yol), is_)

    def _aktarmayi_durdur(self):
        self.aktar_dur = True

    def _aktarildi(self, yol, n):
        if n is None:
            self.haber("Dışa aktarma durduruldu.")
        else:
            self.bildir(f"✓ {Path(yol).name}" if n == 1 else f"✓ {n} iz ayrı ayrı kaydedildi", yol)
            if yol == self.videoya:
                self.videoya_gonderildi.emit(yol)
        self.videoya = None

    def _aktarilamadi(self, _, m):
        self.bildirim.hide()
        QMessageBox.warning(self, "Dışa aktarılamadı", m)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and all(Path(u.toLocalFile()).suffix.lower() in (*ses.ACILAN, *COK_KAYITLI, beste.UZANTI, ".mid", ".midi") for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        n = son = 0  # birden çok dosya arka arkaya dizilir
        for u in e.mimeData().urls():
            y = Path(u.toLocalFile())
            if y.suffix.lower() == beste.UZANTI:
                self.proje_yukle(y)
            elif y.suffix.lower() in (".mid", ".midi"):
                self.midi_al(y)
            elif y.suffix.lower() not in COK_KAYITLI and self.duzen.rect().contains(yer := self.duzen.mapFrom(self, e.pos())):  # şarkı düzenine bırakıldı: klip
                ad = self.ses_ac(y)
                if ad:
                    self.klip_koy(ad, self.duzen.yapis(max(0, self.duzen.t(max(yer.x(), self.duzen.SOL))), None, True) if n == 0 else son, self.duzen.satiri(yer.y()))
                    son = self.v["parcalar"][-1]["bas"] + self.v["parcalar"][-1]["uzun"]
                    n += 1
            else:
                self.ses_ekle(y)

    # ================= pencere, ara kayıt =================

    def kaydedilmemis_mi(self):
        return self.acik and self.gecmis[self.sira] != self.kayitli

    def kaydedilmemis(self):
        self.adim()
        return self.kaydedilmemis_mi()

    def ozet(self):
        """Ana menüdeki kartta görünen iş; açık proje yoksa None."""
        if not self.acik:
            return None
        degisti = self.kaydedilmemis()
        return {"ad": self.ad, "uyari": degisti, "durum": "Kaydedilmedi" if degisti else "Kaydedildi" if self.proje else "Değişiklik yok"}

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        if not self.kaydedilmemis():
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "Müzikteki değişiklikler kaydedilmedi.", parent=self)
        kaydet = k.addButton("Projeyi kaydet", QMessageBox.AcceptRole)
        at = k.addButton("Kaydetme", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return self.proje_kaydet() if k.clickedButton() is kaydet else k.clickedButton() is at

    def belge_birak(self):
        self.belge(beste.bos(), {}, "Yeni müzik")
        self.acik = False
        self._baslik()

    def belgeyi_kapat(self):
        if self.birakilabilir():
            self.belge_birak()
            self.bolume_git.emit(-1)

    def kurtarma_yaz(self):
        """Kaydedilmemiş işi arka planda ayrı dosyaya yazar; program çökerse açılışta geri gelir."""
        if not self.kurtar_isci or not self.kaydedilmemis() or self.gecmis[self.sira] is self.kurtarilan:
            return
        self.kurtarilan = m = self.gecmis[self.sira]
        o, yol = dict(self.ornekler), self.kurtarma
        self.kurtar_isci.ekle("", lambda: beste.kaydet(json.loads(m), o, yol))

    def kurtarma_sil(self):
        self.kurtarilan = None
        if self.kurtar_isci:  # süren yazmanın ardından silinsin diye aynı sırada
            self.kurtar_isci.ekle("", lambda: self.kurtarma.unlink(missing_ok=True))

    def kurtar(self):
        """Ara kaydı kaydedilmemiş iş olarak açar."""
        self.belge(*beste.ac(self.kurtarma), "Kurtarılan müzik")
        self.kayitli = None
        self._baslik()
        self.kurtarma_yaz()

    def bitir(self):
        """Tayf kapanıyor: süren işler ve ses durur."""
        self.aktar_dur = True
        if self.kaydeden:
            self._mikrofon_bitir()
        self.sesi_kapat()
        self.ses_isci.kapat()
        self.dok_isci.kapat()
        self.o_isci.kapat()
        self.aktar_isci.kapat()
        self.tarama_dur = True
        self.tarama_isci.kapat()

    def closeEvent(self, e):
        if self.modulu_kapat and e.spontaneous():  # pencerenin çarpısı yalnız bu modülü kapatır; Çıkış bütün Tayf'ı
            e.ignore()
            self.modulu_kapat()
        elif self.uygulamayi_kapat:
            e.setAccepted(self.uygulamayi_kapat())
        elif self.birakilabilir():
            self.belge_birak()
            self.bitir()
            e.accept()
        else:
            e.ignore()

    def egitim(self):
        from egitim import muzik_egitimi
        muzik_egitimi(self)

    def kisayollar(self):
        QMessageBox.information(self, "Kısayollar", (
            "Boşluk: çal ya da duraklat   Home: durdur, başa dön   L: desen ya da şarkı\n"
            "Z-M ve Q-P sıraları: seçili kanalı çal   Ctrl+Yukarı / Aşağı: oktav   Ctrl+R: çalarken kaydet\n\n"
            "Kanallar: tıkla ya da sürükle, adım koy   Sağ tık: sil   Alt ile sürükle: adımın gücü, yönü, perdesi ya da olasılığı\n"
            "Yeşil ışık: sustur, sağ tık: yalnız onu çal   Düğmeler: yukarı aşağı sürükle, çift tıkla sıfırla\n\n"
            "Piyano ve şarkı düzeni: tıkla, koy   Sürükle: taşı   Sağ kenar: uzat   Sağ tık: sil\n"
            "Ctrl ile sürükle: seç   Shift ile sürükle: kopyala   Alt: ızgaraya yapışma   Oklar: seçileni kaydır\n"
            "Bir ayara sağ tıkla: otomasyon eğrisi, denetçi ya da MIDI düğmesi bağla   F10: otomasyon   F11: denetçiler\n"
            "Piyanoda Alt+1 çiz, Alt+2 fırça, Alt+3 bıçak, Alt+4 sustur   F8: tempoyu vurarak gir\n"
            "Düzende Böl, Sustur ve İçini kaydır üstteki düğmelerde   Ctrl+Shift+U: seçili parçalara ayrı desen\n"
            "Ctrl+Tekerlek: yakınlaş   Shift+Tekerlek: yana kay   Orta tuş: tutup kaydır\n"
            "Cetvelde Ctrl ile sürükle: döngü   Çift tıkla: parçanın desenini aç\n\n"
            "F6 kanallar, F7 piyano, F9 mikser   F4 yeni desen   Page Up / Page Down: desen değiştir"))
