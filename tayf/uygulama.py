# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tayf ana penceresi."""
import copy
import json
import os
import sys
import traceback
from contextlib import nullcontext
from functools import cached_property
from pathlib import Path

if "--simge-halkasi" in sys.argv:  # masaüstündeki simgenin halkası: ayrı, az bellekli işlem
    import simgehalka
    simgehalka.ana(sys.argv)

import calisma  # noqa: F401  PyQt5'ten önce kalmalı

if "--ses-motoru" in sys.argv:  # paketteki müzik modülünün ses işlemi: pencerenin kütüphaneleri yüklenmeden başlar
    import seshizmet
    seshizmet.calis(sys.argv[-1])

if "--eklenti" in sys.argv or "--eklenti-tara" in sys.argv:  # müzik modülünün VST3 eklentisi: kendi işleminde
    import vst
    vst.ana(sys.argv)

import acilis

if __name__ == "__main__" and not {"--kontrol", "--mcp"} & set(sys.argv):
    qt_uygulamasi = acilis.basla()  # aşağıdaki kitaplıklar yüklenmeden: Tayf zaten bekliyorsa boşuna yüklenmesin

import numpy as np
acilis.ilerle(0.25)
import cv2
acilis.ilerle(0.45)
from PyQt5.QtCore import QLockFile, QProcess, QSize, QStandardPaths, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFontDatabase, QIcon, QImage, QKeySequence, QPainter
from PyQt5.QtWidgets import (
    QAction, QActionGroup, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDockWidget,
    QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QTabWidget, QToolBar, QToolButton, QVBoxLayout, QWidget)

import arkaplan
import dil
import dosya
acilis.ilerle(0.55)
import gecis
import islem
import menuisik
import moduller
import kutucek
import simgehalka
import tema
import tepsi
from kisayol import AYARLAR, KOMUT_ARA
from menu import DALLAR, MODULLER, AnaMenu
from parcalar import AnaPencere, Baslik, Egri, Histogram, Isci, Kaydirici, RenkTekeri, ResimIzgarasi, SimgeEtiketi, Tuval, ayrac, klasorde_goster, qresim, resim_simgesi

acilis.ilerle(0.65)
VERI = moduller.VERI
KANALLAR = [("RGB", "rgb"), ("Kırmızı", "r"), ("Yeşil", "g"), ("Mavi", "b")]
ORANLAR = [("Serbest", None), ("Orijinal", 0), ("1:1 kare", 1), ("4:5 dikey", 4 / 5), ("5:4", 5 / 4), ("3:2", 3 / 2),
           ("2:3 dikey", 2 / 3), ("16:9", 16 / 9), ("9:16 hikâye", 9 / 16)]
PROJE = {".fdk": lambda yol: _katman_modulu(yol), ".psd": lambda _: 1, ".psb": lambda _: 1, ".svg": lambda _: 2, ".svgz": lambda _: 2, ".tsf": lambda _: 3, ".tmz": lambda _: 4, **dict.fromkeys((".mid", ".midi", ".gp", ".gp3", ".gp4", ".gp5", ".gpx", ".musicxml", ".mxl"), lambda _: 4), ".pdf": lambda _: 5, ".tpx": lambda _: 6, ".tds": lambda _: 7,
         ".pptx": lambda _: 7, ".tht": lambda _: 8, ".excalidraw": lambda _: 8, **dict.fromkeys((moduller.VIDEO_PROJE, *moduller.VIDEOLAR), lambda _: 9),
         **dict.fromkeys((".docx", ".html", ".htm", ".md"), lambda _: 10)}  # proje dosyası -> modülünü bulan işlev
KURTARMA = {1: "studyo.fdk", 2: "cizim.fdk", 3: "sayfa.tsf", 4: "muzik.tmz", 5: "pdf.zip", 6: "piksel.tpx", 7: "tasarim.tds", 8: "tahta.tht", 9: "video.tvd"}  # modülün ara kaydı
YENILIK = "2.10"  # bu sürümün turunu görmeyene açılışta bir kez haber verilir
MASKE_SIMGE = {"firca": "firca", "dogrusal": "dogrusal", "dairesel": "maske", "renk": "damlalik", "parlaklik": "parlaklik"}
PARCA_LISTE = {"ekle": "Eklenen", "cikar": "Çıkarılan", "kesis": "Ortak yer"}
PARCA_AD = {"ekle": ("yeni", "Maskeye ekle"), "cikar": ("cikar", "Maskeden çıkar"), "kesis": ("kesistir", "Yalnız ortak yer kalsın")}  # simge, ad
GOKKUSAGI = ["#f00", "#ff0", "#0f0", "#0ff", "#00f", "#f0f", "#f00"]
CUBUK_RENK = {"sicaklik": ["#3b7dff", "#888", "#ffb52e"], "ton": ["#37b24d", "#888", "#d63bd0"],
              "doygunluk": ["#777", "#a66", "#f33"], "canlilik": ["#777", "#a66", "#f33"]}
for _i, (_, _ton) in enumerate(islem.RENKLER):  # çubuk, sürükleyince rengin neye döneceğini gösterir
    CUBUK_RENK[f"hsl_t{_i}"] = [QColor.fromHsv((_ton + f) % 360, 210, 235).name() for f in (-30, -15, 0, 15, 30)]
    CUBUK_RENK[f"hsl_d{_i}"] = [QColor.fromHsv(_ton, d, 215).name() for d in (0, 120, 255)]
    CUBUK_RENK[f"hsl_p{_i}"] = [QColor.fromHsl(_ton, 190, p).name() for p in (25, 120, 220)]
CUBUK_RENK["kal_golge"] = CUBUK_RENK["ton"]
for _i in range(3):
    for _a, _b in (("t", ((-30, 255), (0, 255), (30, 255))), ("d", ((0, 0), (0, 120), (0, 255)))):
        CUBUK_RENK[f"kal_{_a}{_i}"] = [QColor.fromHsv((120 * _i + f) % 360, d, 225).name() for f, d in _b]
HAZIR = islem.HAZIR


def _katman_modulu(yol):
    from katman import proje_modulu
    return proje_modulu(yol)


def _sinif(i):
    """Modülün penceresi. Modüllerin dosyaları açılışta değil, ilk istenişte (ya da menü beklerken, Pencere.isin) yüklenir."""
    if i == 1:
        from katman import Studyo as sinif
    elif i == 2:
        from cizim import Cizim as sinif
    elif i == 3:
        from sayfa import Sayfa as sinif
    elif i == 4:
        from muzik import Muzik as sinif
    elif i == 5:
        from belge_pdf import PdfPenceresi as sinif
    elif i == 6:
        from pikselciz import PikselPenceresi as sinif
    elif i == 7:
        from tasarimciz import Tasarim as sinif
    elif i == 8:
        from tahtaciz import TahtaPenceresi as sinif
        sinif.sekil_dosyasi = VERI / "tahta-sekiller.json"
    elif i == 9:
        from videociz import VideoPenceresi as sinif
    else:
        from cevirpencere import CevirPenceresi as sinif
    return sinif


# Görünüm > Çalışma alanı: açık duran panel bölümleri, ayar paneli ve fotoğraf şeridi görünsün mü
ALANLAR = {"Renk": {"acik": ["Renk", "Ton eğrisi", "Renk karışımı (HSL)", "Renklendirme", "LUT (hazır renk tablosu)"], "panel": True, "serit": False},
           "Rötuş": {"acik": ["Leke silme", "Maskeler", "Detay ve efekt"], "panel": True, "serit": False},
           "Fotoğraf seçme": {"acik": [], "panel": False, "serit": True}}


class Pencere(AnaPencere):
    buyudu = pyqtSignal(float)  # büyütmenin biten oranı

    def __init__(self):
        self.kurulum, self.kuruyor = self._parca_parca(), False  # tuval, panel ve menüler: Ayzıt ilk istenince ya da boşta kurulur
        super().__init__()
        self.setWindowTitle("Ayzıt")
        self.resize(1360, 850)
        self.setAcceptDrops(True)
        VERI.mkdir(exist_ok=True)
        AnaPencere.VERI = VERI
        self.ayar = ayarlar()
        self.yol = self.foto = None       # foto: {"tam", "orta", "kucuk", "exif"}
        self.p = islem.varsayilan()
        self.gecmis, self.sira, self.kayitli = [], 0, None
        self.nesne_yeri = "", None        # tıklanacak nesne hangi maskeye, nasıl katılacak
        self.nesil = 0                    # her değişiklikte artar; eski sonuçları ayırt eder
        self.pano = self.onceki = None    # kopyalanan ayarlar; bundan önce açık olan fotoğrafın ayarları
        self.istenen = None
        self.toplu_geri = {}              # {yol: son toplu yapıştırmadan önceki ayar}
        self.aktar = {"toplam": 0, "kalan": 0, "hatalar": [], "hedefler": set()}
        self.kuyruk, self.kuyruk_pencere = [], None  # dışa aktarma satırları: {"hedef", "durum"}
        self.kaydiricilar = {}
        self.once_etiket = None           # tuval.once hangi (kırpma, boy) için çizildi
        islem.LUT_KLASOR = VERI / "lut"
        self.hazirlar = self._hazir_oku()

        self.ciz_isci, self.parca_isci, self.ac_isci = (Isci(self, True) for _ in range(3))
        self.kucuk_isci, self.aktar_isci = Isci(self, False), Isci(self, False)
        self.ciz_isci.bitti.connect(self._cizildi)
        self.parca_isci.bitti.connect(self._parca_geldi)
        self.ac_isci.bitti.connect(self._acildi)
        self.ac_isci.hata.connect(lambda yol, h: self._acilamadi(yol, h))
        self.kucuk_isci.bitti.connect(self._kucuk_geldi)
        self.aktar_isci.bitti.connect(lambda hedef, _: self._aktarildi(hedef))
        self.aktar_isci.hata.connect(self._aktarildi)
        self.studyo, self.studyo_isci, self.studyo_gelis = None, Isci(self, True), None
        self.menu, self.kapandi, self.ayar_pencere, self.ders_pencere, self.guncelleme = None, False, None, None, None
        AnaPencere.kurtarma_dk = acilis.tam(self.ayar, "kurtarma_dk", 1)
        self.cizim = self.sayfa = self.muzik = self.pdf = self.piksel = self.tasarim = self.tahta = self.video = self.cevirici = self.gelen_cizim = self.gonderilen = self.kilit = self.kutuphane = None
        self.studyo_isci.bitti.connect(self._gonderilen_geldi)
        self.bag_isci = Isci(self, True)  # Ulukayın'daki bağlı fotoğrafları yeniler
        self.bag_isci.bitti.connect(self._sayfa_tazelendi)
        self.hazir_isci, self.coklu_isci = Isci(self, True), Isci(self, False)
        self.hazir_isci.bitti.connect(self._hazir_geldi)
        self.kopya_isci, self.kiyas = Isci(self, True), None  # kiyas: Yan yana'nın solunda duran kopyanın sırası, None öncesi
        self.kopya_isci.bitti.connect(self._kopyalar_geldi)
        self.toplu_isci = Isci(self, True)  # toplu iş penceresinin önizlemesi
        self.kars_isci = Isci(self, False)  # iki fotoğrafı karşılaştırma penceresinin
        self.buyuyen, self.buyutme_dur = None, False
        self.buyudu.connect(lambda o: self.bildir(f"Yapay zekâ işliyor: %{o * 100:.0f} · durdurmak için aynı menüye yeniden bas"))
        self.coklu_isci.bitti.connect(self._coklu_bitti)
        self.coklu_isci.hata.connect(self._coklu_hata)
        self.egitim_bekliyor = False
        for i in (self.ciz_isci, self.parca_isci, self.studyo_isci, self.hazir_isci, self.kopya_isci, self.bag_isci):
            i.hata.connect(lambda _, h: self.statusBar().showMessage("Görüntü işlenemedi: " + h, 10000))

        self.kurtarma_yeri = None  # ara kayıtların klasörü; Tayf ikinci kez açıldıysa None kalır
        self.yapay_bilgiler = []
        self.tepsi, self.acilanlar = tepsi.Tepsi(self, VERI), []  # acilanlar: modüllerin numaraları, en son kullanılan sonda
        self.bekle = QTimer(self, singleShot=True, interval=300, timeout=self._durdu)
        self.parca_bekle = QTimer(self, singleShot=True, interval=150, timeout=self._parca_iste)
        if self.ayar.value("pencere"):
            self.restoreGeometry(self.ayar.value("pencere"))
        else:
            self.setWindowState(Qt.WindowMaximized)

    def _parca_parca(self):
        """Ayzıt'ın görünen parçalarını adım adım kurar: ana menü bunları beklemeden açılır."""
        self.tuval = Tuval()
        self.tuval.duzenlendi.connect(self._tuval_duzenledi)
        self.tuval.gorunum.connect(self._gorunum_degisti)
        self.tuval.ustunde.connect(self._ustunde)
        self.tuval.nokta_secildi.connect(lambda n: {"maske": self._maske_renk_sec, "nokta": self._nokta_sec}.get(self.tuval.arac, self._beyaz_sec)(n))
        self.tuval.nesne_tiklandi.connect(self._nesne_tikla)
        self.tuval.leke_cizildi.connect(self._leke_ekle)
        self.tuval.leke_kaldir.connect(self._leke_kaldir)
        self.setCentralWidget(self.tuval)
        self._bos_kur()
        self._serit_kur()
        yield
        yield from self._panel_kur()
        yield
        self._menu_kur()
        yield
        self._kisayol_kur()
        self._ayarlar_ekle(self, 0)
        self.bilgi, self.yakinlik = QLabel("  Fotoğraf yok"), QLabel()
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.bilgi)
        self.yapay_bilgi = self._yapay_etiketi(self)
        self.statusBar().addPermanentWidget(self.yakinlik)
        self._arac("el")
        self._ekrani_yenile()
        self.ilk_alan = self._alan_oku()
        self._alan_uygula(self._alanlar().get(self.ayar.value("calisma_alani"), self.ilk_alan))

    def kur(self, adim=None):
        """Ayzıt'ın eksik parçalarını tamamlar; adim verilirse o kadarını. False: kurulacak bir şey kalmadı."""
        if self.kuruyor or not self.kurulum:
            return False
        self.kuruyor = True
        try:
            for _ in self.kurulum:
                if adim is not None and (adim := adim - 1) <= 0:
                    return True
            self.kurulum = None
        finally:
            self.kuruyor = False
        return False

    def setVisible(self, acik):
        if acik:
            self.kur()  # görünen pencereye sonradan eklenen paneller gizli kalırdı
        super().setVisible(acik)

    def __getattr__(self, ad):
        """Yalnız bulunamayan adlar buraya düşer: aranan parça daha kurulmamışsa önce kurulum biter."""
        d = self.__dict__
        if d.get("kurulum") and not d["kuruyor"]:
            self.kur()
            return getattr(self, ad)
        return super().__getattr__(ad)

    @cached_property
    def canli(self):
        """Yapay zekâ bağlantısı; açılışı beklettirmesin diye menü ekrana gelince kurulur."""
        from canli import Canli
        c = Canli(self, VERI)
        c.one_geldi(self._moduller()[self.acilanlar[-1]] if self.acilanlar else self)
        return c

    def isin(self):
        """Ana menü ekrandayken sırası gelecekleri azar azar yükler; seçilen modül beklemeden açılsın."""
        def sira():
            yield 300, lambda: self.canli
            while self.kurulum:
                yield 30, lambda: self.kur(1)
            for i in range(1, len(MODULLER)):
                yield 60, lambda i=i: _sinif(i)

        def adim():
            if self.kapandi:
                return
            is_[1]()
            sonraki()

        def sonraki():
            nonlocal is_
            is_ = next(isler, None)
            if is_:
                QTimer.singleShot(is_[0], adim)
        is_, isler = None, sira()
        sonraki()

    # ================= kurulum =================

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        ac = E(m, "Fotoğraf aç...", self.fotograf_ac, "Ctrl+O", foto=False)
        klasor = E(m, "Klasör aç...", self.klasor_ac, "Ctrl+Shift+O", foto=False)
        E(m, "Kütüphane...", self.kutuphane_ac, "Ctrl+Shift+K", foto=False)
        self.son_menu = m.addMenu("Son klasörler")
        self._son_menu_doldur()
        m.addSeparator()
        g = self._gonder_menusu(m)
        self.e_studyo = E(g, "Ülgen'e, yeni tuval olarak", self.studyoya_gonder, "Ctrl+L")
        self.e_katmana = E(g, "Ülgen'deki işe katman olarak", self.studyoya_ekle)
        e_tasarim = E(g, "Umay'daki tasarıma", self.tasarima_gonder)
        e_sayfa = E(g, "Ulukayın'daki sayfaya", self.sayfaya_gonder, "Ctrl+Shift+L")
        e_cizim = E(g, "Tulpar'daki çizime", self.cizime_gonder)
        e_tahta = E(g, "Akana'daki tahtaya", self.tahtaya_gonder)
        e_piksel = E(g, "Mergen'e, piksel çizim olarak", self.pikselle)
        e_pdf = E(g, "Bitig'deki PDF'e, yeni sayfa olarak", self.pdfe_gonder)
        for e, ad in ((self.e_katmana, "yeni"), (e_tasarim, "tasarim"), (e_sayfa, "sayfa"), (e_cizim, "kalem"), (e_tahta, "tahta"), (e_piksel, "pikseller"), (e_pdf, "metin_duzenle")):
            e.setIcon(tema.simge(ad))
        g.aboutToShow.connect(lambda: self.e_katmana.setEnabled(bool(self.foto) and self._ulgen_dolu()))
        m.addSeparator()
        self.e_aktar = E(m, "Dışa aktar...", self.disa_aktar, "Ctrl+E")
        E(m, "Yazdır...", self.yazdir, "Ctrl+P").setIcon(tema.simge("yazici"))
        self.e_toplu = E(m, "Toplu iş...", self.toplu_is, "Ctrl+Shift+T")
        self.e_toplu.setIcon(tema.simge("adimlar"))
        self.e_durdur = E(m, "Dışa aktarmayı durdur", self._aktarmayi_durdur, foto=False)
        self.e_durdur.setEnabled(False)
        E(m, "Dışa aktarma kuyruğu...", self.kuyruk_ac, "Ctrl+Shift+E", foto=False)
        E(m, "Klasörde göster", lambda: klasorde_goster(self.yol))
        m.addSeparator()
        E(m, "Çıkış", self.close, "Ctrl+Q", foto=False)

        m = cubuk.addMenu("Dü&zen")
        self.e_geri = E(m, "Geri al", lambda: self._gecmise_git(-1), "Ctrl+Z")
        self.e_ileri = E(m, "İleri al", lambda: self._gecmise_git(1), "Ctrl+Y")
        m.addSeparator()
        E(m, "Ayarları kopyala", self.kopyala, "Ctrl+Shift+C")
        E(m, "Ayarları seçerek kopyala...", self.secerek_kopyala, "Ctrl+Alt+C")
        self.e_yapistir = E(m, "Ayarları yapıştır", self.yapistir, "Ctrl+Shift+V")
        self.e_onceki = E(m, "Önceki fotoğrafın ayarlarını uygula", self.oncekini_uygula, "Ctrl+Alt+V")
        self.e_toplu_geri = E(m, "Toplu yapıştırmayı geri al", self._toplu_geri_al)
        m.addSeparator()
        E(m, "Fotoğrafın yeni kopyası", self.yeni_kopya, "Ctrl+Shift+N")
        E(m, "Geçmişi göster", lambda: self._bolume_kaydir(self.gecmis_bolum))
        m.addSeparator()
        E(m, "Tüm ayarları sıfırla", self.sifirla, "Ctrl+Shift+R")

        m = cubuk.addMenu("&Fotoğraf")
        E(m, "Önceki fotoğraf", lambda: self._gez(-1), "PgUp")
        E(m, "Sonraki fotoğraf", lambda: self._gez(1), "PgDown")
        E(m, "Şeritteki bütün fotoğrafları seç", self.serit.selectAll, "Ctrl+A")
        m.addSeparator()
        y = m.addMenu("Değerlendir")
        for n in range(6):
            E(y, "★" * n or "Yıldızı kaldır", lambda n=n: self._isaret_ver("yildiz", n), str(n))
        y.addSeparator()
        for n, ad, tus in ((1, "Seçildi", "S"), (-1, "Reddedildi", "X"), (0, "Bayrağı kaldır", "U")):
            E(y, ad, lambda n=n: self._isaret_ver("bayrak", n), tus)
        y.addSeparator()
        for n, ad in enumerate(["Rengi kaldır"] + [r[0] for r in islem.ETIKET_RENK]):
            e = E(y, ad, lambda n=n: self._isaret_ver("renk_etiketi", n), str(n + 5) if 0 < n < 5 else None)
            if n:
                e.setIcon(tema.renk_noktasi(islem.ETIKET_RENK[n - 1][1]))
        E(m, "İki fotoğrafı karşılaştır...", self.karsilastir_ac, "Shift+K")
        m.addSeparator()
        E(m, "Otomatik ışık", self.otomatik, "Ctrl+U")
        E(m, "Otomatik beyaz ayarı", self.otomatik_beyaz, "Ctrl+Shift+U")
        y, g = m.addMenu("Çekim ışığı (RAW)"), QActionGroup(self)
        self.isik_menu = y
        self.e_isik = {k: E(y, ad, lambda _, k=k: self._isik_sec(k), None, True, grup=g)
                       for k, ad in ((None, "Çekildiği gibi"), *((k, v[0]) for k, v in islem.CEKIM_ISIGI.items()))}
        m.addMenu(self.duzelt_menu)
        E(m, "Gökyüzünü değiştir...", self.gokyuzu_degistir).setIcon(tema.simge("gokyuzu"))
        self.e_buyut = E(m, "Yapay zekâyla netleştir ve büyüt...", self.buyut_sor)
        self.e_buyut.setIconText(" Netleştir ve büyüt")
        self.e_buyut.setToolTip("Yapay zekâ greni temizler, ayrıntıyı netleştirir; istersen fotoğrafı büyütür")
        m.addSeparator()
        y = m.addMenu("Birleştir")
        self.serit.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.serit.addActions([E(y, "Seçili fotoğraflardan kolaj yap...", self.kolaj),
                               E(y, "Seçili fotoğrafları HDR olarak birleştir", self.hdr),
                               E(y, "Seçili fotoğraflarda netliği birleştir (odak)", self.odak),
                               E(y, "Seçili fotoğraflardan panorama yap", self.panorama),
                               E(y, "Seçili fotoğraflardan uzun pozlama yap", self.uzun_pozlama),
                               E(y, "Seçili gece çekimlerinden yıldız izi yap", self.yildiz_izi),
                               self.e_toplu])
        y = m.addMenu("Döndür ve çevir")
        sol = E(y, "Sola döndür", lambda: self._geometri(islem.dondur, -1), "Ctrl+Left")
        sag = E(y, "Sağa döndür", lambda: self._geometri(islem.dondur, 1), "Ctrl+Right")
        E(y, "Yatay çevir", lambda: self._geometri(islem.cevir, "yatay"))
        E(y, "Dikey çevir", lambda: self._geometri(islem.cevir, "dikey"))

        m = cubuk.addMenu("&Araçlar")
        g = QActionGroup(self)
        self.e_arac = {
            "el": E(m, "El / gezin", lambda _: self._arac("el"), "V", True, grup=g),
            "kirp": E(m, "Kırp ve düzelt", lambda _: self._arac("kirp"), "R", True, grup=g),
            "leke": E(m, "Leke silme", lambda _: self._arac("leke"), "J", True, grup=g),
            "beyaz": E(m, "Beyaz ayarı damlalığı", lambda _: self._arac("beyaz"), "W", True, grup=g),
            "maske": E(m, "Maske", lambda _: self._arac("maske"), "M", True, grup=g)}
        self.e_arac["nokta"] = E(m, "Nokta rengi seç", lambda _: self._arac("nokta"), None, True, grup=g)
        y = m.addMenu("Fotoğrafın üstünde sürükle")
        for k, ad in (("ust_t", "Rengin tonunu değiştir"), ("ust_d", "Rengin doygunluğunu değiştir"),
                      ("ust_p", "Rengin parlaklığını değiştir"), ("ust_egri", "Ton eğrisini değiştir")):
            self.e_arac[k] = E(y, ad, lambda _, k=k: self._arac(k), None, True, grup=g)
        m.addSeparator()
        y = m.addMenu("Yeni maske")
        for tur, tus in (("firca", "B"), ("dogrusal", "G"), ("dairesel", "D"), ("renk", "C"), ("parlaklik", "Shift+C")):
            E(y, islem.MASKE_AD[tur], lambda tur=tur: self.maske_ekle(tur), tus).setIcon(tema.simge(MASKE_SIMGE[tur]))
        y.addSeparator()
        self._yer_ekle(y.addMenu(tema.simge("kisi"), "Kişiyi seç"), arkaplan.KISI_YERI)
        self._yer_ekle(y.addMenu(tema.simge("manzara"), "Manzaradan seç"), arkaplan.MANZARA_YERI)
        for ad, sim, islev in (("Gökyüzünü seç", "gokyuzu", lambda: self.maske_bul("Gökyüzü")), ("Konuyu seç", "konu", lambda: self.maske_bul("Konu")),
                               ("Nesneye tıklayarak seç", "tikla", self.nesne_sec), ("Uzaklığa göre seç", "derinlik", lambda: self.maske_bul("Derinlik"))):
            E(y, ad, islev).setIcon(tema.simge(sim))
        y.addSeparator()
        E(y, "Minyatür: ortası net, üstü ve altı bulanık", self.minyatur).setIcon(tema.simge(MASKE_SIMGE["dogrusal"]))
        E(m, "Seçili maskeyi sil", self.maske_sil, "Delete")
        m.addSeparator()
        self.e_yapay = E(m, "Yapay zekâ bu pencerede çalışabilsin", self._yapay_izin, None, True, foto=False)
        m.setToolTipsVisible(True)
        self.e_yapay.setToolTip("Bağladığın yapay zekâ uygulaması modüllerde açık olan işini görür, ekrandakini düzenler. Tayf kapanınca izin de kapanır.")

        self.hazir_menu = cubuk.addMenu("&Hazır ayarlar")
        self.hazir_menu.aboutToShow.connect(self._hazir_menu_doldur)
        self._hazir_menu_doldur()

        m = cubuk.addMenu("&Görünüm")
        onizle = self.e_onizle = E(m, "Önizle", self.onizle, "F5")
        self.e_once = E(m, "Öncesini göster", lambda _: self._oncesi(), "Y", True)
        self.e_bolme = E(m, "Öncesi ve sonrası yan yana", lambda _: self._karsilastir(), "K", True)
        self.e_patlama = E(m, "Patlayan yerleri göster (kırmızı: bembeyaz, mavi: simsiyah)", lambda _: self._bastan_ciz(), "P", True)
        self.e_kirmizi = E(m, "Maske alanını kırmızı göster", lambda _: self.degisti(), "O", True)
        self.e_vektor = E(m, "Histogram yerine vektörskop", self._vektor_sec, None, True, foto=False)
        self.e_vektor.setToolTip("Renklerin hangi tona kaydığını ve ne kadar doygun olduğunu gösterir")
        self.e_vektor.setChecked(self.ayar.value("vektorskop", False, bool))
        self.histogram.vektor_yap(self.e_vektor.isChecked())
        m.addSeparator()
        sigdir = E(m, "Ekrana sığdır", lambda: self.tuval.yakinlas(None), "Ctrl+0")
        E(m, "Gerçek boyut (%100)", lambda: self.tuval.yakinlas(1), "Ctrl+1")
        E(m, "Yakınlaş", lambda: self.tuval.yakinlas(self.tuval.simdiki_oran() * 1.25), "Ctrl++")
        E(m, "Uzaklaş", lambda: self.tuval.yakinlas(self.tuval.simdiki_oran() / 1.25), "Ctrl+-")
        m.addSeparator()
        e, gorunum = self.serit_dok.toggleViewAction(), m
        e.setShortcut("F6")
        m.addAction(e)
        y, g = m.addMenu("Şeritte göster"), QActionGroup(self)
        self.e_en_az = [E(y, f"En az {'★' * n}" if n else "Hepsi", lambda _, n=n: self._suz("yildiz", n), None, True, foto=False, grup=g) for n in range(6)]
        self.e_suz = {}
        for k, baslik, secenekler in (
                ("bayrak", "Bayrağa göre", (("Hepsi", None), ("Seçilenler", (1,)), ("Reddedilenler dışında", (0, 1)), ("Reddedilenler", (-1,)))),
                ("renk_etiketi", "Renge göre", (("Hepsi", None), *((r[0], (n,)) for n, r in enumerate(islem.ETIKET_RENK, 1))))):
            alt, g = y.addMenu(baslik), QActionGroup(self)
            self.e_suz[k] = [E(alt, ad, lambda _, k=k, v=v: self._suz(k, v), None, True, foto=False, grup=g) for ad, v in secenekler]
        for e, (_, renk) in zip(self.e_suz["renk_etiketi"][1:], islem.ETIKET_RENK):
            e.setIcon(tema.renk_noktasi(renk))
        for e in (self.e_en_az, *self.e_suz.values()):
            e[0].setChecked(True)
        y.addSeparator()
        self.e_suz_yok = E(y, "Bütün fotoğrafları göster", self._suzgeci_kaldir, foto=False)
        self.b_suz.setPopupMode(QToolButton.InstantPopup)
        tema.menu_tak(self.b_suz, y)
        self.alan_menu = m.addMenu("Çalışma alanı")
        self.alan_menu.aboutToShow.connect(self._alan_menu_doldur)
        E(m, "Tema ve arayüz boyutu...", lambda: self.ayarlari_ac("gorunum"), foto=False)
        E(m, "Tam ekran", lambda v: self.showFullScreen() if v else self.showNormal(), "F11", True, foto=False)

        m = cubuk.addMenu("&Yardım")
        E(m, "Adım adım eğitim", self.egitim, "F1", foto=False)
        E(m, "Dersler...", self.dersler_ac, "Shift+F1", foto=False)
        E(m, "Yenilikler turu", self.yenilikler, foto=False)
        E(m, "Kısayollar ve ipuçları", self._ipuclari, foto=False)
        E(m, "Hakkında", self._hakkinda, foto=False)

        aktar = self.e_ust_aktar = self._ust_aktar(self.e_aktar)
        t = self.cubuk = self.addToolBar("Araç çubuğu")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git)
        for e in (ac, None, self.e_geri, self.e_ileri, "bosluk", self.e_bolme, self.e_buyut, onizle, "gonder", None, aktar):  # gerisi menülerde
            if e == "bosluk":
                b = QWidget(objectName="bosluk")
                b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                t.addWidget(b)
            elif e == "gonder":
                self._gonder_dugmesi(t)
            elif e:
                t.addAction(e)
            else:
                t.addSeparator()
        for e in (self.e_geri, self.e_ileri):  # yalnız simge
            e.setPriority(QAction.LowPriority)
        self.ray = QToolBar("Araçlar", objectName="ray")
        self.ray.setMovable(False)
        self.ray.setIconSize(QSize(20, 20))
        self.ray.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, self.ray)
        for k, e in self.e_arac.items():
            if not k.startswith(("ust_", "nokta")):  # ötekiler menüde
                self.ray.addAction(e)
        for e, ad in ((ac, "ac"), (klasor, "klasor"), (self.e_geri, "geri"), (self.e_ileri, "ileri"), (sol, "sola"),
                      (sag, "saga"), (sigdir, "sigdir"), (self.e_once, "oncesi"), (self.e_bolme, "karsilastir"),
                      (self.e_patlama, "uyari"), (self.e_buyut, "degnek"), (onizle, "goz"), (self.e_studyo, "katmanlar"),
                      *((e, "damlalik" if k == "beyaz" else k) for k, e in self.e_arac.items() if not k.startswith(("ust_", "nokta")))):
            e.setIcon(tema.simge(ad))
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(gorunum, t)
        for e, ad in ((ac, "Aç"), (self.e_geri, "Geri"), (self.e_ileri, "İleri"), (self.e_bolme, "Yan yana"), (onizle, "Önizle")):
            e.setIconText(f" {ad}")  # boşluk: Qt yazıyı simgeye yapıştırıyor
        for e in t.actions() + self.ray.actions():
            if e.shortcut() and e not in self.e_panel.values():
                e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")

    def _hakkinda(self):
        import guncelle
        QMessageBox.about(self, "Tayf", f"<b>Tayf {guncelle.surum()}</b><br>Orijinal fotoğrafına dokunmaz; ayarların "
                          "fotoğrafın yanındaki .duzen.json dosyasında durur. Her şey bu bilgisayarda çalışır.")

    def _bos_kur(self):
        """Fotoğraf yokken tuvalde duran karşılama alanı."""
        self.bos = QWidget(objectName="bos")
        self.bos.setFixedSize(560, 300)
        d = QVBoxLayout(self.bos)
        d.setContentsMargins(24, 36, 24, 28)
        d.setSpacing(8)
        r = SimgeEtiketi("ac", tema.YAZI3, 40)
        satirlar = (r, QLabel("Fotoğrafı buraya sürükle", objectName="bosbaslik"),
                    QLabel("veya bilgisayarından bir fotoğraf ya da klasör aç"))
        for o in satirlar:
            o.setAlignment(Qt.AlignCenter)
            d.addWidget(o, alignment=Qt.AlignCenter)
        s = QHBoxLayout()
        s.addStretch(1)
        for ad, islev, ana in (("Fotoğraf aç", self.fotograf_ac, True), ("Klasör aç", self.klasor_ac, False),
                               ("Eğitimi başlat", self.egitim, False)):
            b = QPushButton(ad)
            if ana:
                b.setObjectName("ana")
            b.clicked.connect(lambda _, f=islev: f())
            s.addWidget(b)
        s.addStretch(1)
        d.addLayout(s)
        o = QLabel("Ctrl+O  fotoğraf   ·   Ctrl+Shift+O  klasör   ·   F1  eğitim", objectName="ipucu")
        o.setAlignment(Qt.AlignCenter)
        d.addWidget(o)
        QVBoxLayout(self.tuval).addWidget(self.bos, 0, Qt.AlignCenter)

    def _serit_kur(self):
        self.serit = QListWidget(objectName="serit")
        self.serit.setViewMode(QListWidget.IconMode)
        self.serit.setFlow(QListWidget.LeftToRight)
        self.serit.setWrapping(False)
        self.serit.setMovement(QListWidget.Static)
        self.serit.setSelectionMode(QListWidget.ExtendedSelection)  # Ctrl / Shift + tıkla: toplu işlem için seç
        self.serit.setIconSize(QSize(96, 64))
        self.serit.setGridSize(QSize(108, 92))
        self.serit.setUniformItemSizes(True)
        self.serit.setTextElideMode(Qt.ElideMiddle)
        self.serit.currentItemChanged.connect(lambda i, _: i and self._ac(i.data(Qt.UserRole)))
        self.serit.setFixedHeight(104)
        self.serit_dok = QDockWidget("Fotoğraflar", self, objectName="serit")
        self.serit_dok.setTitleBarWidget(QWidget())
        self.suzgec = {"yildiz": 0, "bayrak": None, "renk_etiketi": None}  # en az yıldız; gösterilen bayraklar ve renkler, None hepsi
        kutu = QWidget(objectName="seritkutu")
        kutu.setAttribute(Qt.WA_StyledBackground)
        d = QVBoxLayout()
        self.b_suz = QToolButton(autoRaise=True)
        self.b_suz.setIcon(tema.simge("huni"))
        self.b_suz.setFixedSize(32, 32)
        self.suz_sayi = QLabel(objectName="ipucu", alignment=Qt.AlignCenter)
        d.addStretch()
        d.addWidget(self.b_suz, 0, Qt.AlignHCenter)
        d.addWidget(self.suz_sayi)
        d.addStretch()
        y = QHBoxLayout(kutu)
        y.setContentsMargins(6, 0, 0, 0)
        y.setSpacing(4)
        y.addLayout(d)
        y.addWidget(self.serit, 1)
        self.suz_sayi.setFixedWidth(46)
        self.serit_dok.setWidget(kutu)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.serit_dok)

    def _bolum(self, ad, islev, acik=True):
        """Açılır kapanır panel bölümü; içeriğin yerleşimini döndürür. islev(p): bölümde değişiklik var mı?"""
        b = Baslik(ad, acik)
        ic = QWidget()
        d = QVBoxLayout(ic)
        d.setContentsMargins(12, 4, 12, 4)
        d.setSpacing(0)

        def ac(v):
            gecis.bolumu_ac(b, ic, v)
            b.setIcon(tema.simge("acik" if v else "kapali", tema.YAZI2, tema.YAZI2))
        b.toggled.connect(ac)
        self.panel.addWidget(b)
        self.panel.addWidget(ic)
        ac(acik)  # düzene girdikten sonra: önce gösterilse ayrı pencere olarak açılırdı
        d.baslik = b
        self.bolumler.append((b, islev))
        return d

    def _ayar_ekle(self, d, tanimlar):
        for k, ad, az, cok, adim in tanimlar:
            s = Kaydirici(ad, az, cok, adim, renkler=GOKKUSAGI if k.startswith("rb_") and k.endswith("_t") else CUBUK_RENK.get(k))
            s.degisti.connect(lambda v, k=k: self._yaz(k, v))
            self.kaydiricilar[k] = s
            d.addWidget(s)

    def _gruplar(self, d, *gruplar):
        """(başlık, kaydırıcılar) çiftleri; aralarına çizgi girer."""
        for i, (ad, tanimlar) in enumerate(gruplar):
            if i:
                d.addSpacing(8)
                ayrac(d)
            else:
                d.addSpacing(4)
            d.addWidget(QLabel(ad, objectName="grup"))
            d.addSpacing(4)
            self._ayar_ekle(d, tanimlar)
        d.addSpacing(6)

    def _hsl_sekmesi(self, i):
        """Kamera sekmesi bütün renkleri kaydırır; tek rengin düğmesi orada durmaz."""
        self.nokta_renk.setVisible(i < 3)
        self._nokta_goster()

    def _nokta_kur(self, d):
        """Tek renk ayarı: seçilen renkler yan yana noktalar, altında seçili olanın kaydırıcıları."""
        self.nokta_no = 0
        self.nokta_renk = QPushButton("Nokta rengi: fotoğraftan bir renk seç")
        self.nokta_renk.setCheckable(True)  # damlalık eldeyken basılı
        self.nokta_renk.setToolTip("Yalnız tıkladığın rengi değiştirirsin. Başka bir renk için yeniden bas")
        self.nokta_renk.clicked.connect(lambda v: self._arac("nokta" if v else "el"))
        kutu = self.nokta_kutu = QWidget()
        y = QVBoxLayout(kutu)
        y.setContentsMargins(0, 6, 0, 0)
        y.setSpacing(0)
        satir = QHBoxLayout()
        satir.setSpacing(2)
        self.nokta_d = []
        for i in range(islem.NOKTA_COK):
            b = QToolButton(checkable=True, autoExclusive=True)
            b.setIconSize(QSize(16, 16))
            b.setAccessibleName(f"{i + 1}. renk")
            b.clicked.connect(lambda _, i=i: self._nokta_ac(i))
            self.nokta_d.append(b)
            satir.addWidget(b)
        satir.addStretch(1)
        self.nokta_sil = QToolButton(icon=tema.simge("sil"), toolTip="Seçili rengi kaldır")
        self.nokta_sil.setAccessibleName("Seçili rengi kaldır")
        self.nokta_sil.clicked.connect(self._nokta_kaldir)
        satir.addWidget(self.nokta_sil)
        y.addLayout(satir)
        y.addSpacing(4)
        self.nokta_kaydirici = {}
        for k, ad, az, cok, adim in islem.NOKTA_RENK:
            s = self.nokta_kaydirici[k] = Kaydirici(ad, az, cok, adim, 30 if k == "yayilim" else 0)
            s.degisti.connect(lambda v, k=k: self._nokta_yaz(k, v))
            y.addWidget(s)
        self.nokta_kaydirici["yayilim"].setToolTip("Azken yalnız o renk değişir, çokken ona benzeyen renkler de")
        d.addSpacing(6)
        d.addWidget(self.nokta_renk)
        d.addWidget(kutu)

    def _nokta_goster(self):
        r = self.p["renkler"]
        self.nokta_no = min(self.nokta_no, max(0, len(r) - 1))
        self.nokta_kutu.setVisible(bool(r) and self.hsl_sekme.currentIndex() < 3)
        for i, b in enumerate(self.nokta_d):
            b.setVisible(i < len(r))
            if i < len(r):
                b.setIcon(tema.renk_simgesi("#%02x%02x%02x" % tuple(round(v * 255) for v in r[i]["renk"])))
        if r:
            self.nokta_d[self.nokta_no].setChecked(True)
            for k, s in self.nokta_kaydirici.items():
                s.yaz(r[self.nokta_no][k])

    def _nokta_ac(self, i):
        self.nokta_no = i
        self._nokta_goster()

    def _nokta_yaz(self, k, v):
        self.p["renkler"][self.nokta_no][k] = float(v)
        self.degisti()

    def _nokta_kaldir(self):
        del self.p["renkler"][self.nokta_no]
        self._nokta_goster()
        self.degisti()

    def _nokta_sec(self, nokta):
        renk = islem.renk_al(islem.objektif(self.foto["orta"], self.p), self.p["lekeler"], nokta)
        if not renk:
            return
        self._arac("el")
        if len(self.p["renkler"]) >= islem.NOKTA_COK:
            self.statusBar().showMessage(f"En çok {islem.NOKTA_COK} renk seçilir. Önce birini kaldır.", 8000)
            return
        self.p["renkler"].append(islem.yeni_nokta_renk(renk))
        self.hsl_bolum.baslik.setChecked(True)
        self._nokta_ac(len(self.p["renkler"]) - 1)
        self.degisti()
        QTimer.singleShot(0, lambda: self.panel_alan.ensureWidgetVisible(self.nokta_kutu))
        self.statusBar().showMessage("Rengi seçtin. Sağdaki Ton, Doygunluk ve Parlaklık yalnız onu değiştirir.", 10000)

    def _panel_kur(self):
        ic = QWidget()
        self.panel = QVBoxLayout(ic)
        self.panel.setContentsMargins(0, 0, 0, 0)
        self.panel.setSpacing(0)
        self.histogram = Histogram()
        self.bolumler = []

        def oynadi(tanimlar):
            return lambda p: any(p[k[0]] for k in tanimlar)

        # --- hazır ayarlar ---
        d = self.hazir_bolum = self._bolum("Hazır ayarlar", lambda p: False, False)
        self.hazir_liste = ResimIzgarasi()
        self.hazir_liste.setStyleSheet("QListWidget { font-size: 11px } QListWidget::item { padding: 2px 0 }")
        self.hazir_liste.itemClicked.connect(lambda i: self._hazir_uygula(i.data(Qt.UserRole)))
        self.hazir_liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.hazir_liste.customContextMenuRequested.connect(self._hazir_sag_tik)
        self.hazir_guc, self.hazir_son = Kaydirici("Gücü", 0, 100, 1, 100, arac=True, birim="%"), None
        self.hazir_guc.degisti.connect(lambda v: self._hazir_uygula(self.hazir_son, v))
        b, self.hazir_duzen = QPushButton(tema.simge("kaydet"), " Kaydet..."), QPushButton(tema.simge("kalem"), " Düzenle")
        b.setToolTip("Bu fotoğraftaki ayarları kendi hazır ayarın yapar")
        b.clicked.connect(self._hazir_kaydet)
        m = QMenu(self)
        m.aboutToShow.connect(lambda: self._hazir_duzen_doldur(m))
        tema.menu_tak(self.hazir_duzen, m)
        d.addWidget(self.hazir_liste)
        d.addSpacing(8)
        d.addWidget(self.hazir_guc)
        d.addSpacing(8)
        ayrac(d)
        s = QHBoxLayout()
        s.setSpacing(4)
        s.addWidget(b, 1)
        s.addWidget(self.hazir_duzen, 1)
        d.addLayout(s)
        d.addSpacing(8)
        d.baslik.toggled.connect(lambda _: self._hazir_ciz())

        yield
        # --- kırpma ---
        d = self.kirp_bolum = self._bolum("Kırpma", lambda p: p["kirp"] != islem.varsayilan()["kirp"], False)
        self.oran = QComboBox()
        for ad, v in ORANLAR:
            self.oran.addItem(ad, v)
        self.oran.activated.connect(self._oran_sec)
        self.aci = Kaydirici("Ufuk düzeltme (°)", -45, 45, 0.1)
        self.aci.degisti.connect(lambda v: self._kirp_yaz("aci", v))
        self.perspektif = {}
        for k, ad in (("dikey_p", "Dikey perspektif"), ("yatay_p", "Yatay perspektif")):
            self.perspektif[k] = o = Kaydirici(ad, -100, 100)
            o.degisti.connect(lambda v, k=k: self._kirp_yaz(k, v))
        self.duzelt_menu = QMenu("Eğikliği düzelt", self)
        for tur, ad in (("ufuk", "Ufku düzelt"), ("dikey", "Devrilen dik çizgileri düzelt"), ("tam", "Dik ve yatay çizgileri düzelt")):
            self._eylem(self.duzelt_menu, ad, lambda tur=tur: self.duzelt(tur))
        self.duzelt_d = QPushButton("Kendisi düzeltsin", objectName="secim")  # üstündeki Oran kutusuyla aynı görünür
        self.duzelt_d.setToolTip("Fotoğraftaki ufuk ve bina gibi düz çizgileri bulup eğikliği ve perspektifi ayarlar")
        tema.menu_tak(self.duzelt_d, self.duzelt_menu)
        bitti, sifir = QPushButton("Bitti", objectName="ana"), QPushButton("Sıfırla", toolTip="Kırpmayı, ufuk düzeltmeyi ve perspektifi sıfırlar")
        bitti.clicked.connect(lambda: self._arac("el"))
        sifir.clicked.connect(self._kirp_sifirla)
        dondur = QHBoxLayout()
        dondur.setSpacing(4)
        for ad, ipucu, yon in (("sola", "Sola döndür", -1), ("saga", "Sağa döndür", 1)):
            b = QPushButton(tema.simge(ad), "", toolTip=ipucu)
            b.setAccessibleName(ipucu)
            b.clicked.connect(lambda _, yon=yon: self._geometri(islem.dondur, yon))
            dondur.addWidget(b)
        self.kirp_oner_d, self.kirp_oneri = QPushButton("Kırpma öner"), (None, [], 0)
        self.kirp_oner_d.setToolTip("Konuya bakıp kırpma önerir; yeniden basınca sıradakini gösterir. Seçili orana uyar")
        self.kirp_oner_d.clicked.connect(self._kirp_oner)
        oran, egiklik, oner = QHBoxLayout(), QHBoxLayout(), QHBoxLayout()
        oner.addWidget(self.kirp_oner_d)
        oran.addWidget(self.oran)
        egiklik.addWidget(self.duzelt_d)
        for ad, y in (("Döndür", dondur), ("Oran", oran), ("Kompozisyon", oner), ("Eğiklik", egiklik)):  # etiketler kaydırıcılarınkiyle aynı hizada
            s, o = QHBoxLayout(), QLabel(ad, objectName="ad")
            o.setFixedWidth(108)
            s.setSpacing(4)
            s.addWidget(o)
            s.addLayout(y, 1)
            d.addLayout(s)
            d.addSpacing(6)
        for o in (self.aci, *self.perspektif.values()):
            d.addWidget(o)
            d.addSpacing(6)
        s = QHBoxLayout()
        s.setSpacing(4)
        s.addWidget(sifir)
        s.addWidget(bitti)
        d.addSpacing(6)
        d.addLayout(s)

        yield
        # --- leke silme ---
        d = self.leke_bolum = self._bolum("Leke silme", lambda p: bool(p["lekeler"]), False)
        self.leke_boy = Kaydirici("Fırça boyutu", 1, 100, 1, 12, arac=True)
        self.leke_boy.degisti.connect(self._leke_boy)
        d.addWidget(self.leke_boy)
        self.toz = QCheckBox("Toz lekelerini göster")
        self.toz.setToolTip("Fotoğrafı siyah gösterir; gökyüzünde zor görülen toz ve lekeler beyaz nokta olur. Dosyaya geçmez")
        self.toz.toggled.connect(lambda _: self._bastan_ciz())
        d.addSpacing(6)
        d.addWidget(self.toz)
        d.addSpacing(8)
        ayrac(d)
        d.addWidget(QLabel("Fotoğrafın üstünde", objectName="grup"))
        d.addSpacing(8)
        s = QGridLayout()
        s.setHorizontalSpacing(8)
        s.setVerticalSpacing(8)
        for i, (sim, hareket, ne) in enumerate((("leke", "Tıkla ya da boya", "Lekeyi siler"), ("geri", "Alt + tıkla", "Düzeltmeyi kaldırır"))):
            s.addWidget(SimgeEtiketi(sim, tema.YAZI2), i, 0)
            s.addWidget(QLabel(hareket), i, 1)
            s.addWidget(QLabel(ne, objectName="ad"), i, 2)
        s.setColumnMinimumWidth(1, 100)
        s.setColumnStretch(2, 1)
        d.addLayout(s)
        d.addSpacing(12)
        self.leke_kutu = QWidget()  # düzeltme yokken kaldırma düğmesi yer kaplamaz
        d.addWidget(self.leke_kutu)
        d = QVBoxLayout(self.leke_kutu)
        d.setContentsMargins(0, 0, 0, 8)
        d.setSpacing(0)
        ayrac(d)
        self.leke_hepsi = QPushButton(tema.simge("sil"), " Bütün düzeltmeleri kaldır")
        self.leke_hepsi.clicked.connect(lambda: self._leke_kaldir(None))
        d.addWidget(self.leke_hepsi)

        yield
        # --- maskeler ---
        d = self.maske_bolum = self._bolum("Maskeler", lambda p: bool(p["maskeler"]), False)
        self.maske_dugme = {}
        for baslik, dugmeler in (
                ("Yapay zekâ seçsin", (
                    ("Konu", "konu", "Konu", "öne çıkan kişiyi ya da nesneyi kendisi bulur", lambda: self.maske_bul("Konu")),
                    ("Kişi", "kisi", "Kişi", "fotoğraftaki kişiyi ya da yalnız yüzünü, saçını, tenini, kıyafetini bulur", lambda: self._yer_menusu("Kişi", arkaplan.KISI_YERI)),
                    ("Gökyüzü", "gokyuzu", "Gökyüzü", "gökyüzünü kendisi bulur", lambda: self.maske_bul("Gökyüzü")),
                    ("Nesneye tıkla", "tikla", "Nesne", "fotoğrafta tıkladığın nesneyi seçer", self.nesne_sec),
                    ("Manzara", "manzara", "Manzara", "ağaç ve çimeni, suyu, dağı, binayı ya da yolu bulur", lambda: self._yer_menusu("Manzara", arkaplan.MANZARA_YERI)),
                    ("Derinlik", "derinlik", "Derinlik", "yakındaki ya da uzaktaki yerleri seçer", lambda: self.maske_bul("Derinlik")))),
                ("Kendin çiz", tuple(
                    (tur, sim, ad, ne, lambda tur=tur: self.maske_ekle(tur)) for tur, sim, ad, ne in (
                        ("firca", "firca", "Fırça", "fareyle boyadığın yeri seçer"),
                        ("dogrusal", "dogrusal", "Doğrusal", "bir kenardan başlayıp yavaşça azalan alan; gökyüzü ve zemin için"),
                        ("dairesel", "maske", "Dairesel", "yuvarlak bir alan; yüz gibi tek bir yeri öne çıkarmak için"),
                        ("renk", "damlalik", "Renk", "fotoğrafta tıkladığın renkteki yerleri seçer"),
                        ("parlaklik", "parlaklik", "Parlaklık", "yalnız parlak, orta ya da karanlık yerleri seçer"))))):
            d.addWidget(QLabel(baslik, objectName="grup"), 0, Qt.AlignCenter)
            d.addSpacing(8)
            s = QGridLayout()
            s.setHorizontalSpacing(0)
            s.setVerticalSpacing(5)
            sutun = 3 if len(dugmeler) == 6 else len(dugmeler)
            for i, (k, sim, ad, ipucu, islev) in enumerate(dugmeler):
                satir, i = 2 * (i // sutun), i % sutun
                b = self.maske_dugme[k] = QToolButton(objectName="yuvarlak", icon=tema.simge(sim), toolTip=f"{ad}: {ipucu}")
                b.setAccessibleName(ad)
                b.setIconSize(QSize(18, 18))
                b.setFixedSize(38, 38)
                b.clicked.connect(lambda _, f=islev: f())
                s.addWidget(b, satir, 2 * i, Qt.AlignCenter)
                s.addWidget(QLabel(f"{ad} ▾" if sim in ("kisi", "manzara") else ad, objectName="ipucu"), satir + 1, 2 * i, Qt.AlignHCenter | Qt.AlignTop)
                if satir:
                    s.setRowMinimumHeight(1, 26)  # iki sıra birbirine yapışmasın
            for i in range(sutun):
                s.setColumnMinimumWidth(2 * i, 50)
            for i in range(sutun - 1):
                s.setColumnStretch(2 * i + 1, 1)
            d.addLayout(s)
            d.addSpacing(14)
        self.maske_kutu = QWidget()  # maske yokken liste ve ayraçları yer kaplamaz
        d.addWidget(self.maske_kutu)
        d = QVBoxLayout(self.maske_kutu)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        ayrac(d)
        d.addWidget(QLabel("Maskelerin", objectName="grup"))
        d.addSpacing(6)
        self.maske_liste = QListWidget(objectName="maskeler")
        self.maske_liste.setIconSize(QSize(34, 16))
        self.maske_liste.itemChanged.connect(self._maske_goz)
        self.maske_liste.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.maske_liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.maske_liste.currentRowChanged.connect(self._maske_secildi)
        d.addWidget(self.maske_liste)
        self.maske_ayar = QWidget()
        d.addWidget(self.maske_ayar)
        d = QVBoxLayout(self.maske_ayar)
        d.setContentsMargins(0, 14, 0, 0)
        d.setSpacing(0)  # kaydırıcıların arası öbür bölümlerdeki gibi
        ayrac(d)
        self.maske_simge, self.maske_ad = SimgeEtiketi(), QLabel(objectName="altbaslik")
        self.maske_ad.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # uzun ad paneli genişletmesin
        s = QHBoxLayout()
        s.setSpacing(8)
        s.addWidget(self.maske_simge)
        s.addWidget(self.maske_ad, 1)
        d.addLayout(s)
        d.addSpacing(8)
        self.ters_kutu = QPushButton(tema.simge("ters"), " Tersini seç", checkable=True)
        self.ters_kutu.setToolTip("Maskenin içi yerine dışı ayarlanır")
        self.ters_kutu.clicked.connect(self._ters_yaz)
        self.maske_sil_d = QPushButton(tema.simge("sil"), " Maskeyi sil")
        self.maske_sil_d.clicked.connect(self.maske_sil)
        birlestir, diger = QPushButton(tema.simge("birlestir"), " Birleştir"), QPushButton(tema.simge("diger"), " Diğer")
        birlestir.setToolTip("Bu maskeye başka bir yer ekler, ondan çıkarır ya da ikisinin ortak yerini bırakır")
        bm = QMenu(self)
        for birles, (sim, ad) in PARCA_AD.items():
            y = bm.addMenu(tema.simge(sim), ad)
            for tur in ("firca", "dogrusal", "dairesel", "renk", "parlaklik"):
                y.addAction(tema.simge(MASKE_SIMGE[tur]), islem.MASKE_AD[tur], lambda tur=tur, birles=birles: self.maske_ekle(tur, birles))
            y.addSeparator()
            self._yer_ekle(y.addMenu(tema.simge("kisi"), "Kişi"), arkaplan.KISI_YERI, birles)
            self._yer_ekle(y.addMenu(tema.simge("manzara"), "Manzara"), arkaplan.MANZARA_YERI, birles)
            for bul, sim in (("Konu", "konu"), ("Gökyüzü", "gokyuzu"), ("Derinlik", "derinlik")):
                y.addAction(tema.simge(sim), bul, lambda bul=bul, birles=birles: self.maske_bul(bul, birles))
            y.addAction(tema.simge("tikla"), "Nesneye tıkla", lambda birles=birles: self.nesne_sec(birles))
        tema.menu_tak(birlestir, bm)
        dm = QMenu(self)
        self.e_maske_gizle = dm.addAction("Gizle", self._maske_gizle)
        self.e_maske_gizle.setCheckable(True)
        dm.addAction("Adını değiştir...", self._maske_adlandir)
        dm.addAction("Çoğalt", self._maske_cogalt)
        dm.addAction("Tersini ayrı maske yap", lambda: self._maske_cogalt(True))
        tema.menu_tak(diger, dm)
        s = QGridLayout()
        s.setSpacing(4)
        for i, b in enumerate((birlestir, self.ters_kutu, diger, self.maske_sil_d)):
            s.addWidget(b, i // 2, i % 2)
            s.setColumnStretch(i % 2, 1)
        d.addLayout(s)
        d.addSpacing(8)
        self.nesne_ipucu = QLabel("Tıkla: ekle. Alt + tıkla: çıkar.", objectName="ad")
        d.addWidget(self.nesne_ipucu)
        self.firca_boy = Kaydirici("Fırça boyutu", 1, 100, 1, 20, arac=True)
        self.firca_boy.degisti.connect(lambda v: self.tuval.firca.update(r=v / 500))
        self.yumusak = Kaydirici("Kenar yumuşaklığı", 0, 100, 1, 50, arac=True, birim="%")
        self.yumusak.degisti.connect(self._yumusak_yaz)
        self.sil_kutu = QCheckBox("Silgi: boyanan yeri maskeden çıkar")
        self.sil_kutu.toggled.connect(lambda v: self.tuval.firca.update(sil=v))
        self.tolerans = Kaydirici("Renk aralığı", 0, 100, 1, 30, arac=True)
        self.tolerans.degisti.connect(self._tolerans_yaz)
        self.isik_alt, self.isik_ust = Kaydirici("En koyu", 0, 100, 1, 60, arac=True), Kaydirici("En açık", 0, 100, 1, 100, arac=True)
        self.isik_alt.degisti.connect(lambda v: self._isik_yaz("alt", v))
        self.isik_ust.degisti.connect(lambda v: self._isik_yaz("ust", v))
        self.uzak_alt, self.uzak_ust = Kaydirici("En uzak", 0, 100, 1, 50, arac=True), Kaydirici("En yakın", 0, 100, 1, 100, arac=True)
        self.uzak_alt.degisti.connect(lambda v: self._isik_yaz("alt", v))
        self.uzak_ust.degisti.connect(lambda v: self._isik_yaz("ust", v))
        for o in (self.firca_boy, self.isik_alt, self.isik_ust, self.uzak_alt, self.uzak_ust, self.yumusak, self.tolerans, self.sil_kutu):
            d.addWidget(o)
        d.addSpacing(10)
        ayrac(d)
        d.addWidget(QLabel("Seçili yerin ayarı", objectName="grup"))
        d.addSpacing(4)
        self.maske_guc = Kaydirici("Maskenin gücü", 0, 100, 1, 100, arac=True, birim="%")
        self.maske_guc.setToolTip("Aşağıdaki ayarların hepsini birden hafifletir")
        self.maske_guc.degisti.connect(self._maske_guc_yaz)
        d.addWidget(self.maske_guc)
        self.maske_kaydirici = {}
        self.maske_fazla = QPushButton("Daha fazla ayar", checkable=True)
        self.maske_fazla.toggled.connect(lambda _: self._maske_goster())
        for i, (k, ad, az, cok, adim) in enumerate(islem.MASKE_AYAR):
            if i == islem.MASKE_TEMEL:
                d.addSpacing(6)
                d.addWidget(self.maske_fazla)
                d.addSpacing(4)
            o = Kaydirici(ad, az, cok, adim, renkler=CUBUK_RENK.get(k))
            o.degisti.connect(lambda v, k=k: self._maske_yaz(k, v))
            self.maske_kaydirici[k] = o
            d.addWidget(o)
        d.addSpacing(6)
        s, self.maske_ek = QHBoxLayout(), {}
        s.setSpacing(4)
        d.addLayout(s)
        for ad in ("Ton eğrisi", "Renklendirme"):
            b, w = QPushButton(ad, checkable=True), QWidget()
            b.setToolTip(f"{ad}: yalnız seçili yerde. Yanındaki nokta, ayar verildiğini gösterir")
            b.toggled.connect(lambda v, b=b, w=w: gecis.bolumu_ac(b, w, v))
            w.hide()
            y = QVBoxLayout(w)
            y.setContentsMargins(0, 8, 0, 0)
            s.addWidget(b, 1)
            d.addWidget(w)
            self.maske_ek[ad] = b, y
        self.maske_kanal, self.maske_egri = self._egri_kur(self.maske_ek["Ton eğrisi"][1], self._maske_egri_goster,
                                                           self._maske_egri_yaz, self._maske_egri_sifirla)
        self.maske_teker = self._teker_kur(self.maske_ek["Renklendirme"][1], self._maske_teker_yaz)

        yield
        # --- genel ayarlar ---
        for ad, tanim, dugme, islev in (("Işık", islem.ISIK, "Otomatik", self.otomatik),
                                        ("Renk", islem.RENK, "Beyaz ayarı: gri bir yere tıkla", lambda: self._arac("beyaz"))):
            d = self._bolum(ad, oynadi(tanim))
            b = QPushButton(dugme)
            b.clicked.connect(lambda _, f=islev: f())
            d.addWidget(b)
            d.addSpacing(6)
            if tanim is islem.RENK:
                b.setCheckable(True)
                self.beyaz_d = b  # damlalık eldeyken basılı
            self._ayar_ekle(d, tanim)
        yield
        d = self.egri_bolum = self._bolum("Ton eğrisi", lambda p: p["egri"] != islem.varsayilan()["egri"], False)
        self.kanal, self.egri = self._egri_kur(d, self._egri_goster, self.degisti, self._egri_sifirla)
        yield
        d = self.hsl_bolum = self._bolum("Renk karışımı (HSL)", lambda p: p["renkler"] or oynadi(sum(islem.HSL.values(), islem.KALIBRASYON))(p), False)
        sekme = self.hsl_sekme = QTabWidget()
        for tur, ad, ne in (("t", "Ton", "Rengi yanındaki renge kaydırır."), ("d", "Doygunluk", "Rengi soldurur ya da canlandırır."),
                            ("p", "Parlaklık", "Rengi koyulaştırır ya da açar."),
                            ("k", "Kamera", "Bütün renkleri birlikte kaydırır.")):
            w = QWidget()
            y = QVBoxLayout(w)
            y.setContentsMargins(0, 8, 0, 0)
            y.addWidget(QLabel(ne, objectName="ipucu"), 0, Qt.AlignCenter)
            self._ayar_ekle(y, islem.HSL.get(tur, islem.KALIBRASYON))
            y.addStretch(1)
            sekme.addTab(w, ad)
        d.addWidget(sekme)
        self._nokta_kur(d)
        sekme.currentChanged.connect(self._hsl_sekmesi)
        yield
        d = self.renk_bolum = self._bolum("Renklendirme", oynadi(islem.RENKLENDIRME), False)
        self.tekerler = self._teker_kur(d, self._teker)
        sekme = QTabWidget()
        for i, ad in enumerate(("Gölge", "Orta", "Parlak", "Genel")):
            w = QWidget()
            y = QVBoxLayout(w)
            y.setContentsMargins(0, 6, 0, 0)
            self._ayar_ekle(y, islem.RENKLENDIRME[3 * i:3 * i + 3])
            sekme.addTab(w, ad)
        d.addWidget(sekme)
        for i, t in enumerate(self.tekerler.values()):
            t.basildi.connect(lambda i=i, s=sekme: s.setCurrentIndex(i))
        sekme.currentChanged.connect(self._teker_sec)
        self._teker_sec(0)
        self._ayar_ekle(d, islem.RENKLENDIRME[-1:])
        self.kaydiricilar["rb_denge"].setToolTip("Sağa: daha çok yer parlak sayılır. Sola: daha çok yer gölge sayılır")
        yield
        self._gruplar(self._bolum("Detay ve efekt", oynadi(islem.DETAY), False), ("Belirginlik", islem.DETAY[:3]),
                      ("Keskinlik", islem.DETAY[3:6]), ("Pürüz giderme", islem.DETAY[6:9]), ("Efekt", islem.DETAY[9:]))
        self.objektif_bolum = self._bolum("Objektif düzeltme", oynadi(islem.OBJEKTIF + islem.SACAK), False)
        self._gruplar(self.objektif_bolum, ("Eğilen çizgiler", islem.OBJEKTIF[:1]),
                      ("Kenardaki renk saçılması", islem.OBJEKTIF[1:] + islem.SACAK))
        for k, *_ in islem.SACAK:
            self.kaydiricilar[k].setToolTip("Parlak gökyüzünün önündeki dal ve çatı gibi kenarlarda kalan renkli şeridi giderir")
        d = self.lut_bolum = self._bolum("LUT (hazır renk tablosu)", lambda p: bool(p["lut"]), False)
        d.addSpacing(4)
        self.lut_ad = QLabel(objectName="altbaslik")
        self.lut_ad.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lut_ipucu = QLabel(objectName="ipucu", wordWrap=True)
        d.addWidget(self.lut_ad)
        d.addWidget(self.lut_ipucu)
        self.lut_sec_d, self.lut_kaldir = QPushButton(tema.simge("klasor"), ""), QPushButton(tema.simge("sil"), " Kaldır")
        s = QHBoxLayout()
        s.setSpacing(4)
        for b, islev in ((self.lut_sec_d, self.lut_sec), (self.lut_kaldir, lambda: self._lut_yaz(None))):
            b.clicked.connect(lambda _, f=islev: f())
            s.addWidget(b, 1)
        d.addSpacing(8)
        d.addLayout(s)
        d.addSpacing(8)
        self._ayar_ekle(d, islem.LUT)

        yield
        # --- kopyalar ---
        d = self.kopya_bolum = self._bolum("Kopyalar", lambda p: bool(p["kopyalar"]), False)
        self.kopya_ipucu = QLabel("Aynı fotoğrafın ikinci bir düzenlemesi.\nFotoğraf dosyası çoğalmaz.", objectName="ipucu")
        self.kopya_liste = ResimIzgarasi()
        self.kopya_liste.setStyleSheet("QListWidget { font-size: 11px } QListWidget::item { padding: 2px 0 }")
        self.kopya_liste.itemClicked.connect(lambda i: self._kopyaya_gec(self.kopya_liste.row(i)))
        self.kopya_liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.kopya_liste.customContextMenuRequested.connect(self._kopya_sag_tik)
        b, self.kopya_duzen = QPushButton(tema.simge("kopyala"), " Yeni kopya"), QPushButton(tema.simge("kalem"), " Düzenle")
        b.setToolTip("Fotoğrafın şu anki hâlini kopyalar, kopyayı açar (Ctrl+Shift+N)")
        b.clicked.connect(self.yeni_kopya)
        km = QMenu(self)
        km.aboutToShow.connect(lambda: self._kopya_duzen_doldur(km, self.p["kopya"]))
        tema.menu_tak(self.kopya_duzen, km)
        d.addWidget(self.kopya_ipucu)
        d.addWidget(self.kopya_liste)
        self.kopya_liste.hide()
        d.addSpacing(8)
        ayrac(d)
        s = QHBoxLayout()
        s.setSpacing(4)
        s.addWidget(b, 1)
        s.addWidget(self.kopya_duzen, 1)
        d.addLayout(s)
        d.addSpacing(8)
        d.baslik.toggled.connect(lambda _: self._kopyalari_ciz())

        yield
        # --- geçmiş ---
        d = self.gecmis_bolum = self._bolum("Geçmiş", lambda p: False, False)
        self.gecmis_liste = QListWidget(objectName="maskeler")
        self.gecmis_liste.setFixedHeight(190)
        self.gecmis_liste.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.gecmis_liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # liste kendi olayının içinde boşaltılmaz
        self.gecmis_liste.itemClicked.connect(lambda i: QTimer.singleShot(0, lambda n=i.data(Qt.UserRole): self._gecmis_ac(n)))
        d.addWidget(self.gecmis_liste)
        d.baslik.toggled.connect(lambda _: self._gecmis_goster())
        self.panel.addStretch(1)
        yield

        alan = QScrollArea(widgetResizable=True)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setWidget(ic)
        yield
        self.panel_ic, self.panel_alan = ic, alan
        kap = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        h = QVBoxLayout()
        h.setContentsMargins(6, 6, 6, 6)
        h.addWidget(self.histogram)
        self.cekim = QLabel(objectName="ipucu")
        self.cekim.setAlignment(Qt.AlignCenter)
        self.cekim.hide()
        h.addWidget(self.cekim)
        d.addLayout(h)
        d.addWidget(alan)
        self.panel_bos = QWidget()  # fotoğraf yokken soluk ayarların yerine
        y = QVBoxLayout(self.panel_bos)
        y.setContentsMargins(24, 48, 24, 24)
        y.setSpacing(10)
        o = QLabel("Fotoğraf açınca ışık, renk ve öbür ayarlar burada çıkar.", objectName="ipucu", wordWrap=True)
        o.setAlignment(Qt.AlignCenter)
        y.addWidget(o)
        y.addStretch(1)
        d.addWidget(self.panel_bos, 1)
        kap.setFixedWidth(310)
        self.panel_dok = QDockWidget("Ayar paneli", self, objectName="panel")
        self.panel_dok.setTitleBarWidget(QWidget())
        self.panel_dok.setWidget(kap)
        self.setCorner(Qt.BottomRightCorner, Qt.RightDockWidgetArea)
        self.addDockWidget(Qt.RightDockWidgetArea, self.panel_dok)

    # ================= açma ve gezinme =================

    def fotograf_ac(self):
        tur = " ".join("*" + u for u in sorted(dosya.UZANTILAR))
        yol, _ = QFileDialog.getOpenFileName(self, "Fotoğraf aç", self.ayar.value("klasor", ""), f"Fotoğraflar ({tur})")
        if yol:
            self.konum_ac(Path(yol))

    def klasor_ac(self):
        yol = QFileDialog.getExistingDirectory(self, "Klasör aç", self.ayar.value("klasor", ""))
        if yol:
            self.konum_ac(Path(yol))

    def kutuphane_ac(self):
        from kutuphane import Kutuphane
        if not self.kutuphane:
            k = self.kutuphane = Kutuphane(self, VERI / "kutuphane.json")
            k.ac.connect(self._kutuphaneden)
            k.kunye_degisti.connect(self._kunye_yaz)
            k.adlandirildi.connect(self._adlandirildi)
            k.istendi.connect(self._kutuphane_isi)
            k.engel = self._ad_engeli
        self._durdu()  # açık fotoğrafın yıldızı da görünsün
        self.kutuphane.show()
        self.kutuphane.activateWindow()
        self.kutuphane.yenile()

    def _kutuphane_isi(self, ne, yollar):
        """Kütüphanede seçilenlerden kontakt baskı ya da moodboard; fotoğraflar düzenlenmiş hâliyle gelir."""
        import coklu
        cok = {"kontakt": 500, "moodboard": 40}[ne]
        if len(yollar) > cok:
            QMessageBox.information(self.kutuphane, "Çok fazla fotoğraf", f"En çok {cok} fotoğraf seç.")
            return
        self._durdu()

        def kucuk(y, uzun):
            return islem.sekiz_bit(islem.isle(islem.kucult(self._ac_adli(y), uzun), dosya.ayar_oku(y)[0]))
        if ne == "moodboard":
            self.bildir(f"{len(yollar)} fotoğraf tahta için hazırlanıyor...")
            self.coklu_isci.ekle(("moodboard", yollar), lambda: [kucuk(y, 1200) for y in yollar])
            return
        sutun, tamam = QInputDialog.getInt(self.kutuphane, "Kontakt baskı", "Bir satırda kaç fotoğraf olsun?", 4, 1, 8)
        if not tamam:
            return
        ilk = Path(self.ayar.value("aktar_klasor", str(yollar[0].parent))) / "kontakt.pdf"
        hedef, _ = QFileDialog.getSaveFileName(self.kutuphane, "Kontakt baskıyı kaydet", str(dosya.bos_ad(ilk)), "PDF (*.pdf)")
        if hedef:
            hedef = Path(hedef if hedef.lower().endswith(".pdf") else hedef + ".pdf")
            self._aktar_ekle(hedef, lambda: dosya.pdf_yaz(hedef, coklu.kontakt((kucuk(y, 1600 // sutun + 200) for y in yollar), [y.name for y in yollar], sutun), 200))

    def _kutuphaneden(self, yol):
        if not yol.exists():
            QMessageBox.warning(self, "Fotoğraf açılamadı", f"{yol} artık yerinde değil.")
            return
        self.konum_ac(yol)
        self._goster(self)

    def _kunye_yaz(self, yeni):
        """Kütüphanede değişen etiket, başlık ve not: {yol: {anahtar: değer}}"""
        if self.foto and self.yol in yeni:
            self.p.update(yeni[self.yol])
            self._durdu()
        diger = {y: k for y, k in yeni.items() if y != self.yol or not self.foto}
        if diger:
            self._topluca_yaz(diger)

    def _ad_engeli(self, yollar):
        """Bu fotoğrafların adı şu an değiştirilemezse nedenini söyler: bekleyen iş eski yola bağlıdır."""
        if self.aktar["kalan"]:
            return "Dışa aktarma sürüyor. Bitince yeniden dene."
        st = self.studyo.s.katmanlar if self.studyo else []
        acik = [Path(y) for y in (self.yol, self.istenen, self.studyo and self.studyo.kaynak, *(k.bagli["yol"] for k in st if k.bagli)) if y]
        for y in yollar:
            for a in acik:
                if y == a or (y.name.lower() == a.name.lower() and y.exists() and a.exists() and y.samefile(a)):
                    return f"{y.name} şu an açık, adı değiştirilemez. Onu seçimden çıkar ya da önce başka bir fotoğraf aç."
        return ""

    def _adlandirildi(self, yeni):
        """Şerit ve toplu geri alma eski yolu tutmasın: {eski: yeni}"""
        self.toplu_geri = {yeni.get(y, y): p for y, p in self.toplu_geri.items()}
        if self.sayfa:
            self.sayfa.bagli_adlandir({str(a): str(b) for a, b in yeni.items()})
        for i in map(self.serit.item, range(self.serit.count())):
            y = yeni.get(i.data(Qt.UserRole))
            if y:
                i.setData(Qt.UserRole, y)
                i.setToolTip(y.name)
                self._isaret_goster(i, i.data(Qt.UserRole + 1))
                self.kucuk_isci.ekle(y, lambda y=y: qresim(dosya.kucuk_resim(y)))

    def konum_ac(self, yol):
        """Klasörü şeride doldurur; yol bir fotoğrafsa onu, klasörse ilk fotoğrafı açar."""
        klasor = yol if yol.is_dir() else yol.parent
        try:
            liste = sorted((f for f in klasor.iterdir() if f.suffix.lower() in dosya.UZANTILAR), key=lambda f: f.name.lower())
        except OSError as e:
            QMessageBox.warning(self, "Klasör açılamadı", str(e))
            return
        if not liste or (yol.is_file() and yol not in liste):
            QMessageBox.information(self, "Tayf", "Burada desteklenen bir fotoğraf yok.")
            return
        self.ayar.setValue("klasor", str(klasor))
        self.son_ekle(yol)
        son = [k for k in self._son_klasorler() if k != str(klasor)]
        self.ayar.setValue("son", json.dumps([str(klasor)] + son[:7]))
        self._son_menu_doldur()
        self.kucuk_isci.bosalt()
        self._suzgeci_kaldir()
        self.serit.blockSignals(True)
        self.serit.clear()
        bos = QImage(96, 64, QImage.Format_RGB32)
        bos.fill(QColor(tema.CUBUK))
        for f in liste:
            i = QListWidgetItem(f.name)
            i.setData(Qt.UserRole, f)
            i.setData(Qt.UserRole + 2, bos)
            i.setToolTip(f.name)
            self._isaret_goster(i, islem.isaretler(dosya.kunye_oku(f)))
            self.serit.addItem(i)
            self.kucuk_isci.ekle(f, lambda f=f: qresim(dosya.kucuk_resim(f)))
        self._suz_yaz()
        self.serit.setCurrentRow(liste.index(yol) if yol in liste else 0)
        self.serit.blockSignals(False)
        self.serit.scrollToItem(self.serit.currentItem())
        self._ac(self.serit.currentItem().data(Qt.UserRole))

    def _kucuk_geldi(self, yol, resim):
        for i in range(self.serit.count()):
            if self.serit.item(i).data(Qt.UserRole) == yol:
                self.serit.item(i).setData(Qt.UserRole + 2, resim)
                self._isaret_goster(self.serit.item(i), self.serit.item(i).data(Qt.UserRole + 1))
                return

    def _ac(self, yol):
        self._durdu()  # açık fotoğrafın bekleyen değişikliğini kaydet
        self.istenen = yol
        self.statusBar().showMessage(f"{yol.name} açılıyor...")

        def yukle():
            im, exif = dosya.ac(yol)
            p, uyari = dosya.ayar_oku(yol)
            orta = islem.kucult(im, 1600)
            return {"tam": im, "orta": orta, "kucuk": islem.kucult(orta, 800), "exif": exif,
                    "cekim": dosya.cekim(yol, exif)}, p, uyari
        self.ac_isci.ekle(yol, yukle)

    def _acildi(self, yol, sonuc):
        if yol != self.istenen:
            return
        self._durdu()
        self.foto, p, uyari = sonuc
        if self.yol and yol != self.yol:
            self.onceki = self._kopya(self.p)
        if yol != self.yol:  # aynı fotoğraf yeniden açıldıysa yüklenirken yapılan değişiklik kalsın
            self.p = p
        self.yol = yol
        self.gecmis, self.sira = [copy.deepcopy(self.p)], 0
        self.kayitli = copy.deepcopy(self.p)
        h, w = self.foto["tam"].shape[:2]
        self.setWindowTitle(f"{yol.name} - Ayzıt")
        self.bilgi.setText(f"  {yol.name}    {w} x {h}")
        self.cekim.setText(self.foto["cekim"][0] or self.foto["cekim"][1].split("\n")[0])
        self.cekim.setToolTip(self.foto["cekim"][1])
        self.cekim.setVisible(bool(self.cekim.text()))
        self.statusBar().showMessage(uyari, 10000) if uyari else self.statusBar().clearMessage()
        self.tuval.kaynak, self.tuval.resim, self.tuval.oran, self.tuval.merkez = (w, h), None, None, [0.5, 0.5]
        self.tuval.once = self.once_etiket = self.kiyas = None
        self.e_once.setChecked(False)
        self.oran.setCurrentIndex(0)
        self.tuval.kirp_oran = None
        self._arac("el")
        self._ekrani_yenile()
        self._durdu()
        self._hazir_ciz()
        if self.egitim_bekliyor:
            tur, self.egitim_bekliyor = self.egitim_bekliyor, False
            self.sifirla()
            tur(self)

    def _acilamadi(self, yol, hata):
        if yol == self.istenen:
            self.istenen = self.yol
            self.egitim_bekliyor = False
            self.statusBar().showMessage(f"{yol.name} açılamadı: {hata}", 15000)
            QMessageBox.warning(self, "Fotoğraf açılamadı", f"{yol.name}\n\n{hata}")

    def _gez(self, yon):
        i = self.serit.currentRow() + yon
        while 0 <= i < self.serit.count() and self.serit.item(i).isHidden():
            i += yon
        if 0 <= i < self.serit.count():
            self.serit.setCurrentRow(i)

    def _son_klasorler(self):
        try:
            v = json.loads(self.ayar.value("son", "[]"))
        except ValueError:
            v = []
        return [k for k in v if isinstance(k, str)]

    def _son_menu_doldur(self):
        if not hasattr(self, "son_menu"):
            return
        self.son_menu.clear()
        for k in self._son_klasorler():
            self.son_menu.addAction(k, lambda k=k: self.konum_ac(Path(k)))
        self.son_menu.setEnabled(not self.son_menu.isEmpty())

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.konum_ac(Path(e.mimeData().urls()[0].toLocalFile()))

    # ================= değişiklik akışı =================

    def degisti(self):
        """Parametreler değişti: hemen küçük kopyayı çiz, durunca netleştir ve kaydet."""
        if not self.foto:
            return
        self.nesil += 1
        self.tuval.parca = self.tuval.parca_once = None
        self._ciz("kucuk")
        self.bekle.start()

    def _durdu(self):
        self.bekle.stop()
        if kutucek.ertele(self._durdu):
            return
        if not self.foto:
            return
        if self.p != self.gecmis[self.sira]:
            self.gecmis = self.gecmis[max(0, self.sira - 99):self.sira + 1] + [copy.deepcopy(self.p)]
            self.sira = len(self.gecmis) - 1
        self._kaydet()
        self._eylemleri_ayarla()
        self._ciz("orta")
        self._kopyalari_ciz()

    def _kaydet(self):
        if self.p == self.kayitli:
            return
        try:
            dosya.json_yaz(dosya.ayar_yolu(self.yol), self.p)
            self.kayitli = copy.deepcopy(self.p)
        except OSError as e:
            self.statusBar().showMessage(f"Ayarlar kaydedilemedi: {e}", 15000)

    def _cizilecek(self):
        """(ayarlar, kırmızı gösterilecek maske grubu)"""
        p = self.tuval.gorunen_p()
        if self.e_once.isChecked():
            return {**islem.varsayilan(), "kirp": p["kirp"]}, None
        maske = self._maske() if self.e_kirmizi.isChecked() and self.tuval.arac == "maske" else None
        maske = maske and islem.maske_grubu(self.p["maskeler"], maske)
        if maske and maske[0]["gizli"]:
            maske = None  # gizlenen maskenin kırmızısı da görünmez
        return copy.deepcopy(p), copy.deepcopy(maske)

    def _toz_acik(self):
        return self.toz.isChecked() and self.tuval.arac == "leke" and not self.e_once.isChecked()

    @staticmethod
    def _uret(im, p, maske=None, uyar=False, roi=None, toz=False):
        """(temiz görüntü, ekranda gösterilecek görüntü)"""
        c = islem.isle(im, p, roi)
        temiz = son = islem.sekiz_bit(c)
        if toz:
            return temiz, islem.toz_goster(temiz, max(im.shape) / islem.TUVAL)
        if maske:
            h, w = im.shape[:2]
            M, _ = islem.donusum(w, h, p)
            if roi:
                M = np.array([[1, 0, -roi[0]], [0, 1, -roi[1]], [0, 0, 1.0]]) @ M
            boy, yer = (c.shape[1], c.shape[0]), None
            if any(x["tur"] in islem.GORUNTULU for x in maske):
                yer = islem._bukul(islem.lekesiz(islem.objektif(im, p), p["lekeler"]), M, boy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
                yer = np.multiply(yer, 1 / np.iinfo(im.dtype).max, dtype=np.float32)
            m = islem.grup_ciz(maske, M, boy, (w, h), yer)[..., None] * 0.55
            son = islem.sekiz_bit(c * (1 - m) + np.float32([0.95, 0.15, 0.15]) * m)
        if uyar:
            son = son.copy()
            son[temiz.min(2) >= 254] = 235, 40, 40
            son[temiz.max(2) <= 1] = 40, 90, 255
        return temiz, son

    def _once_ayar(self, p):
        """Karşılaştırma açıksa sol taraftaki görüntünün ayarları."""
        if self.e_bolme.isChecked() and self.tuval.arac != "kirp":
            sol = islem.varsayilan() if self.kiyas is None else islem.kopyalar(self.p)[self.kiyas]["ayar"]
            return {**islem.varsayilan(), **sol, "kirp": p["kirp"]}

    def _ciz(self, boy):
        im, (p, maske), uyar = self.foto[boy], self._cizilecek(), self.e_patlama.isChecked()
        once = self._once_ayar(p)
        toz = self._toz_acik()
        etiket = (copy.deepcopy(once or p["kirp"]), boy)
        if self.once_etiket in (etiket, (etiket[0], "orta")):
            once = None  # kaydırıcılar öncesini değiştirmez, yeniden çizme

        def is_():
            temiz, son = self._uret(im, p, maske, uyar, toz=toz)
            return temiz, qresim(son), once and (etiket, qresim(self._uret(im, once)[1]))
        self.ciz_isci.ekle((self.yol, self.nesil, boy), is_)

    def _cizildi(self, etiket, sonuc):
        yol, nesil, boy = etiket
        if yol != self.yol:
            return
        self.tuval.resim = sonuc[1]
        if sonuc[2]:
            self.once_etiket, self.tuval.once = sonuc[2]
        self.histogram.goster(sonuc[0])
        self.tuval.update()
        if boy == "orta":
            self._gorunum_degisti()

    def _vektor_sec(self, acik):
        self.ayar.setValue("vektorskop", acik)
        self.histogram.vektor_yap(acik)

    def _gorunum_degisti(self):
        self.tuval.update()
        if self.foto:
            self.yakinlik.setText(f"%{self.tuval.simdiki_oran() * 100:.0f}  ")
            self.parca_bekle.start()

    def _parca_iste(self):
        """Yakınlaştırılmışsa görünen bölgeyi tam çözünürlükte hesaplat."""
        if not self.foto or self.bekle.isActive():
            return
        tam = self.foto["tam"]
        if self.tuval.simdiki_oran() * max(tam.shape) <= max(self.foto["orta"].shape) * 1.05:
            return
        roi, (p, maske) = self.tuval.gorunen_bolge(), self._cizilecek()
        if roi[2] <= roi[0] or roi[3] <= roi[1]:
            return
        once, uyar, toz = self._once_ayar(p), self.e_patlama.isChecked(), self._toz_acik()
        self.parca_isci.ekle((self.yol, self.nesil, roi), lambda: (
            qresim(self._uret(tam, p, maske, uyar, roi, toz)[1]), once and qresim(self._uret(tam, once, roi=roi)[1])))

    def _parca_geldi(self, etiket, sonuc):
        yol, nesil, roi = etiket
        if yol == self.yol and nesil == self.nesil:
            self.tuval.parca, self.tuval.parca_once = (sonuc[0], roi), sonuc[1] and (sonuc[1], roi)
            self.tuval.update()

    def _ekrani_yenile(self):
        """Tüm denetimleri self.p'ye eşitler."""
        self.tuval.p, self.tuval.tut = self.p, None  # süren bir sürükleme eski ayarlara yazmasın
        self.tuval.nesne_bekle = False
        for k, s in self.kaydiricilar.items():
            s.yaz(self.p[k])
        for k, s in (("aci", self.aci), *self.perspektif.items()):
            s.yaz(self.p["kirp"][k])
        self._egri_goster()
        self._lut_goster()
        self._nokta_goster()
        self._baglilari_goster()
        self._tekerleri_goster()
        self._maske_listele(self.maske_liste.currentRow())
        self._eylemleri_ayarla()

    def _eylemleri_ayarla(self):
        for e in self.foto_araclari:
            e.setEnabled(bool(self.foto))
        self.panel_ic.setEnabled(bool(self.foto))
        for o in (self.panel_alan, self.histogram):
            o.setVisible(bool(self.foto))
        self.panel_bos.setVisible(not self.foto)
        self.bos.setVisible(not self.foto)
        self._hazir_guc_goster()
        for baslik, islev in self.bolumler:
            baslik.isaretle(islev(self.p))
        if self.foto:
            self._isaret_yenile(self.yol, self.p)
        self.leke_kutu.setVisible(bool(self.p["lekeler"]))
        self.isik_menu.setEnabled(bool(self.foto) and self.yol.suffix.lower() in dosya.RAW)
        self.e_isik[self.p["cekim_isigi"] and self.p["cekim_isigi"]["ad"]].setChecked(True)
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        self._gecmis_goster()
        self.e_yapistir.setEnabled(bool(self.foto and self.pano))
        self.e_onceki.setEnabled(bool(self.foto and self.onceki))
        self.e_toplu_geri.setEnabled(bool(self.toplu_geri))

    def _ayarla(self, p):
        """Ayarların tamamını değiştirir (geri al, hazır ayar, yapıştır...)."""
        self.p = p
        self._ekrani_yenile()
        self.degisti()

    def _gecmise_git(self, yon):
        self._durdu()
        if 0 <= self.sira + yon < len(self.gecmis):
            self.sira += yon
            self._ayarla(copy.deepcopy(self.gecmis[self.sira]))

    def _gecmis_goster(self):
        """En yeni adım üstte; geri alınmış adımlar soluk. Bölüm kapalıyken çalışmaz."""
        if not self.gecmis_bolum.baslik.isChecked():
            return
        self.gecmis_liste.clear()
        for n in reversed(range(len(self.gecmis))):
            i = QListWidgetItem(islem.fark_adi(self.gecmis[n - 1], self.gecmis[n]) if n else "Buradan başladı")
            i.setData(Qt.UserRole, n)
            i.setToolTip(i.text())
            if n > self.sira:
                i.setForeground(QColor(tema.SIFIR))
            self.gecmis_liste.addItem(i)
            if n == self.sira:
                self.gecmis_liste.setCurrentItem(i)
        self.gecmis_liste.setFixedHeight(min(190, self.gecmis_liste.sizeHintForRow(0) * self.gecmis_liste.count() + 8))

    def _gecmis_ac(self, n):
        if n >= len(self.gecmis):
            return
        hedef = self.gecmis[n]
        self._durdu()  # yazılmamış değişiklik yeni adım olur, sıralar kayabilir
        yer = next((i for i, p in enumerate(self.gecmis) if p is hedef), None)
        if yer is not None:
            self._gecmise_git(yer - self.sira)

    # ================= kopyalar =================

    def _bolume_kaydir(self, bolum):
        self.panel_goster("sag", True)
        bolum.baslik.setChecked(True)
        QTimer.singleShot(0, lambda: self.panel_alan.verticalScrollBar().setValue(bolum.baslik.y()))

    def yeni_kopya(self):
        p = islem.yeni_kopya(self.p)
        if p is None:
            self.statusBar().showMessage(f"Bir fotoğrafın en çok {islem.KOPYA_COK} kopyası olur. Önce birini sil.", 8000)
            return
        self._kopya_yaz(p)
        self._bolume_kaydir(self.kopya_bolum)
        self.statusBar().showMessage(f"{p['kopyalar'][-1]['ad']} açıldı. Yaptığın değişiklikler öteki kopyalara dokunmaz.", 8000)

    def _kopya_yaz(self, p):
        """Kopya listesini değiştiren her iş geçmişte ayrı bir adımdır."""
        self._durdu()
        self.kiyas = None
        self._ayarla(p)
        self._durdu()

    def _kopyaya_gec(self, i):
        if i != self.p["kopya"] and i < len(self.p["kopyalar"]):
            self._kopya_yaz(islem.kopyaya_gec(self.p, i))

    def _kopya_adlandir(self, i):
        eski = self.p["kopyalar"][i]["ad"]
        ad, tamam = QInputDialog.getText(self, "Kopyanın adını değiştir", "Ad:", text=eski)
        ad = ad.strip()[:40]
        if tamam and ad and ad != eski:
            self._kopya_yaz({**self.p, "kopyalar": [{**k, "ad": ad} if n == i else k for n, k in enumerate(self.p["kopyalar"])]})

    def _kopya_kiyasla(self, i):
        self.e_bolme.setChecked(True)
        self._karsilastir(i)
        self.statusBar().showMessage(f"Solda {self.p['kopyalar'][i]['ad']}, sağda açık olan kopya. Kapatmak için Yan yana'ya bas.", 10000)

    def _kopya_sag_tik(self, yer):
        i = self.kopya_liste.itemAt(yer)
        if i:
            m = QMenu(self)
            m.setAttribute(Qt.WA_DeleteOnClose)
            self._kopya_duzen_doldur(m, self.kopya_liste.row(i))
            m.popup(self.kopya_liste.viewport().mapToGlobal(yer))

    def _kopya_duzen_doldur(self, m, i):
        m.clear()
        if i < len(self.p["kopyalar"]):
            m.addAction(self.p["kopyalar"][i]["ad"]).setEnabled(False)
            if i != self.p["kopya"]:
                m.addAction("Aç", lambda: self._kopyaya_gec(i))
            m.addAction("Adını değiştir...", lambda: self._kopya_adlandir(i))
            m.addAction("Sil", lambda: self._kopya_yaz(islem.kopya_sil(self.p, i)))
            m.addSeparator()
            for n, k in enumerate(self.p["kopyalar"]):
                if n != self.p["kopya"] and i in (n, self.p["kopya"]):
                    m.addAction(f"{k['ad']} ile yan yana karşılaştır", lambda n=n: self._kopya_kiyasla(n))

    def _kopyalari_ciz(self):
        """Kopyaların küçük resimleri; bölüm kapalıyken çalışmaz."""
        var = bool(self.foto and self.p["kopyalar"])
        self.kopya_ipucu.setVisible(not var)
        self.kopya_liste.setVisible(var)
        self.kopya_duzen.setEnabled(var)
        if var and self.kopya_bolum.baslik.isChecked():
            im, liste = islem.kucult(self.foto["kucuk"], 240), copy.deepcopy(islem.kopyalar(self.p))
            self.kopya_isci.ekle((self.yol, self.p["kopya"]), lambda: [
                (k["ad"], qresim(islem.sekiz_bit(islem.isle(im, {**islem.varsayilan(), **k["ayar"]})))) for k in liste])

    def _kopyalar_geldi(self, etiket, sonuc):
        if etiket != (self.yol, self.p["kopya"]) or len(sonuc) != len(self.p["kopyalar"]):
            return
        self.kopya_liste.clear()
        for ad, resim in sonuc:
            i = QListWidgetItem(resim_simgesi(resim), ad)
            i.setToolTip(ad)
            self.kopya_liste.addItem(i)
        self.kopya_liste.boyunu_ayarla(len(sonuc))
        self.kopya_liste.setCurrentRow(self.p["kopya"])

    def _egri_kur(self, d, goster, degisti, sifirla):
        """Kanal düğmeleri, eğri ve sıfırlama; (düğme grubu, eğri) döndürür."""
        s, kanal, egri = QHBoxLayout(), QButtonGroup(self), Egri()
        s.setSpacing(0)
        for i, (ad, _) in enumerate(KANALLAR):
            b = QPushButton(ad, checkable=True, checked=i == 0, objectName="sekme")
            kanal.addButton(b, i)
            s.addWidget(b)
        kanal.idClicked.connect(lambda _: goster())
        d.addLayout(s)
        egri.degisti.connect(degisti)
        d.addWidget(egri)
        b = QPushButton("Bu kanalı sıfırla")
        b.clicked.connect(sifirla)
        d.addWidget(b)
        return kanal, egri

    @staticmethod
    def _teker_kur(d, yaz):
        s, tekerler = QHBoxLayout(), {}
        for b, ad in islem.BOLGELER:
            t = tekerler[b] = RenkTekeri(ad)
            t.degisti.connect(lambda ton, miktar, b=b: yaz(b, ton, miktar))
            y = QVBoxLayout()
            y.setSpacing(4)
            y.addWidget(t, 0, Qt.AlignCenter)
            y.addWidget(QLabel(ad, objectName="ipucu"), 0, Qt.AlignCenter)
            if b == "genel":  # üçü yan yana sığıyor
                d.addLayout(s)
                d.addSpacing(12)
                d.addLayout(y)
                d.addSpacing(14)
            else:
                s.addLayout(y)
        return tekerler

    def _teker_sec(self, i):
        """Altta kaydırıcıları duran tekerleği belli eder."""
        for n, t in enumerate(self.tekerler.values()):
            t.sec(n == i)

    def _teker(self, b, ton, miktar):
        self.p[f"rb_{b}_t"], self.p[f"rb_{b}_d"] = ton, miktar
        for k in "td":
            self.kaydiricilar[f"rb_{b}_{k}"].yaz(self.p[f"rb_{b}_{k}"])
        self.degisti()

    def _tekerleri_goster(self):
        for b, t in self.tekerler.items():
            t.yaz(self.p[f"rb_{b}_t"], self.p[f"rb_{b}_d"])

    def _baglilari_goster(self):
        """Yalnız başka bir ayarla işe yarayan çubuklar o ayar 0 iken gizlenir."""
        for k, ana in islem.BAGLI.items():
            self.kaydiricilar[k].setVisible(bool(self.p[ana]))

    def _yaz(self, k, v):
        self.p[k] = v
        if k.startswith("rb_"):
            self._tekerleri_goster()
        self._baglilari_goster()
        self.degisti()

    def _bastan_ciz(self):
        self.nesil += 1
        self.tuval.parca = self.tuval.parca_once = None
        self._ciz("orta")

    def _oncesi(self):
        self.e_bolme.setChecked(False)
        self.tuval.bolme = None
        self._bastan_ciz()

    def _karsilastir(self, kiyas=None):
        self.kiyas = kiyas
        self.e_once.setChecked(False)
        self.tuval.bolme = 0.5 if self.e_bolme.isChecked() else None
        self._bastan_ciz()

    # ================= yıldız, bayrak, renk etiketi =================

    def _isaret_goster(self, oge, isaret):
        """isaret: islem.ISARET anahtarları. Yıldız ve bayrak adın başına, renk küçük resmin altına gelir."""
        n, bayrak, renk = (isaret[k] for k in islem.ISARET)
        oge.setData(Qt.UserRole + 1, isaret)
        bas = {1: "✓", 0: "", -1: "✕"}[bayrak] + "★" * n
        oge.setText(bas + " " * bool(bas) + oge.data(Qt.UserRole).name)
        oge.setIcon(resim_simgesi(oge.data(Qt.UserRole + 2), renk and islem.ETIKET_RENK[renk - 1][1], bayrak < 0))
        s = self.suzgec
        oge.setHidden(n < s["yildiz"] or any(s[k] is not None and isaret[k] not in s[k] for k in ("bayrak", "renk_etiketi")))

    def _isaret_yenile(self, yol, p):
        for i in map(self.serit.item, range(self.serit.count())):
            if i.data(Qt.UserRole) == yol:
                yeni = {**i.data(Qt.UserRole + 1), **{k: p[k] for k in islem.ISARET if k in p}}
                if yeni != i.data(Qt.UserRole + 1):
                    self._isaret_goster(i, yeni)
                    self._suz_yaz()

    def _isaret_ver(self, k, n):
        """Açık fotoğrafa ve şeritte seçili diğerlerine verir. Aynı renge yeniden basmak rengi kaldırır."""
        if self.istenen != self.yol:
            return
        if k == "renk_etiketi" and n == self.p[k]:
            n = 0
        diger = [y for y in self._secili() if y != self.yol]
        self._isaretle([self.yol, *diger], k, n)
        ad = {"yildiz": "★" * n or "yıldız kaldırıldı", "bayrak": {1: "seçildi", -1: "reddedildi"}.get(n, "bayrak kaldırıldı"),
              "renk_etiketi": f"{islem.ETIKET_RENK[n - 1][0].lower()} etiket" if n else "renk etiketi kaldırıldı"}[k]
        self.statusBar().showMessage(f"{len(diger) + 1} fotoğraf: {ad}", 5000)

    def _isaretle(self, yollar, k, n):
        if self.yol in yollar:
            self.p[k] = n
            self._durdu()
        diger = [y for y in yollar if y != self.yol]
        if diger:
            for y in self._topluca_yaz({y: {k: n} for y in diger}):
                self._isaret_yenile(y, {k: n})

    def karsilastir_ac(self):
        """Şeritte seçili fotoğraflar arasında; seçili yoksa şeritte görünenler arasında."""
        from karsilastir import Karsilastirma
        if self.istenen != self.yol:
            return
        gorunen = [i.data(Qt.UserRole) for i in map(self.serit.item, range(self.serit.count())) if not i.isHidden()]
        yollar = self._secili()
        if len(yollar) < 2:
            yollar = gorunen
        if len(yollar) < 2 or self.yol not in yollar:
            self.statusBar().showMessage("Karşılaştırmak için şeritte en az iki fotoğraf görünmeli, biri de açık olan olmalı.", 8000)
            return
        self._durdu()
        yol, tam, acik = self.yol, self.foto["tam"], copy.deepcopy(self.p)

        def uret(y):
            im, p = (tam, acik) if y == yol else (dosya.ac(y)[0], dosya.ayar_oku(y)[0])
            son = islem.isle(im, p, tur=np.uint8)
            return qresim(son), qresim(islem.kucult(son, 1600))
        sol = yollar.index(self.yol)
        return Karsilastirma(self, self.kars_isci, yollar, sol, sol + 1 if sol + 1 < len(yollar) else sol - 1, uret,
                             lambda y: self.p if y == self.yol else islem.isaretler(dosya.kunye_oku(y)),
                             lambda y, k, n: self._isaretle([y], k, n)).exec_()

    def _suzgeci_kaldir(self):
        for e in (self.e_en_az, *self.e_suz.values()):
            e[0].trigger()

    def tema_degisti(self):
        if not self.kurulum:
            self._suz_yaz()

    def _suz_yaz(self):
        """Şeridin solundaki huni: süzgeç açıksa dolu renkte durur, altında kaç fotoğrafın göründüğü yazar."""
        s, n = self.suzgec, self.serit.count()
        acik = bool(s["yildiz"]) or s["bayrak"] is not None or s["renk_etiketi"] is not None
        gorunen = sum(not self.serit.item(i).isHidden() for i in range(n))
        self.b_suz.setIcon(tema.simge("huni", tema.VURGU) if acik else tema.simge("huni"))
        self.b_suz.setToolTip(f"Süzgeç açık: {n} fotoğraftan {gorunen} tanesi görünüyor" if acik else "Şeridi yıldıza, bayrağa ya da renge göre süz")
        self.suz_sayi.setText(f"{gorunen} / {n}" if acik else str(n or ""))
        self.e_suz_yok.setEnabled(acik)

    def _suz(self, k, deger):
        self.suzgec[k], gizli = deger, 0
        for i in map(self.serit.item, range(self.serit.count())):
            self._isaret_goster(i, i.data(Qt.UserRole + 1))
            gizli += i.isHidden()
        self._suz_yaz()
        if gizli == self.serit.count() > 0:
            self.statusBar().showMessage("Bu işaretleri taşıyan fotoğraf yok.", 6000)

    # ================= ayar işlemleri =================

    @staticmethod
    def _kopya(p):
        return {k: copy.deepcopy(v) for k, v in p.items() if k not in islem.YEREL}

    def secerek_kopyala(self):
        from pencereler import KopyaPenceresi
        try:
            secili = json.loads(self.ayar.value("kopya", ""))
        except (ValueError, TypeError):
            secili = None
        if not isinstance(secili, list):  # ilk açılışta hızlı kopyalamayla aynı
            secili = [ad for ad, k in islem.KOPYA if not set(k) & set(islem.YEREL)]
        d = KopyaPenceresi(self, self.p, secili)
        if d.exec_() != QDialog.Accepted:
            return
        self.ayar.setValue("kopya", json.dumps(d.secilen()))
        self.pano = {k: copy.deepcopy(self.p[k]) for ad, a in islem.KOPYA if ad in d.secilen() for k in a}
        self._eylemleri_ayarla()
        self.statusBar().showMessage(f"Kopyalandı: {', '.join(d.secilen())}. Şeritte birkaç fotoğraf seçip yapıştırabilirsin.", 8000)

    def oncekini_uygula(self):
        self._ayarla({**self.p, **copy.deepcopy(self.onceki)})
        self.statusBar().showMessage("Önceki fotoğrafın ayarları uygulandı (kırpma, maske, leke ve çekim ışığı hariç).", 8000)

    def kopyala(self):
        self.pano = self._kopya(self.p)
        self._eylemleri_ayarla()
        self.statusBar().showMessage("Ayarlar kopyalandı (kırpma, maske, leke ve çekim ışığı hariç). Şeritte birkaç fotoğraf seçip yapıştırabilirsin.", 8000)

    def _secili(self):
        return [i.data(Qt.UserRole) for i in map(self.serit.item, range(self.serit.count())) if i.isSelected() and not i.isHidden()]

    def yapistir(self):
        diger = [y for y in self._secili() if y != self.yol]
        if diger and self.istenen != self.yol:
            self.statusBar().showMessage("Fotoğraf açılıyor, birazdan yeniden dene.", 5000)
            return
        yerel = [ad.lower() for ad, k in islem.KOPYA if set(k) & set(islem.YEREL) & set(self.pano)]
        uyari = f"Şunlar da değişir: {', '.join(yerel)}." if yerel else "Kırpma, maske, leke ve çekim ışığına dokunulmaz."
        if diger and QMessageBox.question(self, "Ayarları yapıştır", (
                f"Ayarlar açık fotoğrafa ve seçili {len(diger)} fotoğrafa daha yapıştırılsın mı?\n{uyari}")) != QMessageBox.Yes:
            return
        self._ayarla({**self.p, **self._isik_uydur(self.yol, copy.deepcopy(self.pano))})
        if diger:
            self.toplu_geri = self._topluca_yaz({y: self.pano for y in diger})
            self._eylemleri_ayarla()

    def _toplu_geri_al(self):
        geri, self.toplu_geri = self.toplu_geri, {}
        if self.yol in geri:  # açık fotoğraf dosyadan değil pencereden değişir
            self._ayarla({**self.p, **geri.pop(self.yol)})
        self._topluca_yaz(geri)
        self._eylemleri_ayarla()

    def _topluca_yaz(self, ayarlar):
        """{yol: değişecek ayarlar} yazar; önceki değerleri döndürür."""
        once, hata = {}, []
        for yol, yeni in ayarlar.items():
            try:
                p, _ = dosya.ayar_oku(yol)
                dosya.json_yaz(dosya.ayar_yolu(yol), {**p, **self._isik_uydur(yol, yeni)})
                once[yol] = {k: p[k] for k in yeni}
            except OSError as e:
                hata.append(f"{yol.name}: {e.strerror}")
        self.statusBar().showMessage(f"{len(once)} fotoğrafın ayarı değişti.", 8000)
        if hata:
            QMessageBox.warning(self, "Bazı ayarlar yazılamadı", "\n".join(hata[:10]))
        return once

    def otomatik(self):
        self._ayarla({**self.p, **islem.otomatik_isik(self.foto["kucuk"], self.p["kirp"])})

    def otomatik_beyaz(self):
        v = islem.otomatik_beyaz(islem.objektif(self.foto["kucuk"], self.p), self.p["kirp"])
        if v is None:
            self.statusBar().showMessage("Işığın rengi okunamadı: fotoğraf siyah beyaz, çok karanlık ya da çok parlak.", 8000)
            return
        self._ayarla({**self.p, "sicaklik": v[0], "ton": v[1]})

    @staticmethod
    def _isik_uydur(yol, p):
        """Çekim ışığının matrisini bu dosyanın kamerasına göre yeniden kurar; RAW olmayanda ışık seçilmez."""
        isik = p.get("cekim_isigi")
        if not isik:
            return p
        try:
            m = dosya.isik_matrisi(yol, isik["ad"]) if yol.suffix.lower() in dosya.RAW else None
        except Exception:  # LibRaw'ın kendi hataları: dosya bozuk ya da yerinde değil
            m = None
        return {**p, "cekim_isigi": m and {"ad": isik["ad"], "m": m}}

    def _isik_sec(self, ad):
        yeni = self._isik_uydur(self.yol, {"cekim_isigi": ad and {"ad": ad}})
        if ad and not yeni["cekim_isigi"]:
            self.statusBar().showMessage("Bu dosyadan kameranın renk bilgisi okunamadı; ışık seçilemiyor.", 8000)
            self._eylemleri_ayarla()  # menüdeki işaret eski yerine dönsün
            return
        self._ayarla({**self.p, **yeni, "sicaklik": 0.0, "ton": 0.0})

    def _beyaz_sec(self, nokta):
        v = islem.beyaz_ayari(islem.objektif(self.foto["orta"], self.p), nokta)
        if v is None:
            self.statusBar().showMessage("Burası çok koyu ya da çok parlak. Gri ya da beyaz olması gereken başka bir yere tıkla.", 8000)
            return
        self._arac("el")
        self._ayarla({**self.p, "sicaklik": v[0], "ton": v[1]})

    def sifirla(self):
        self._ayarla({**islem.varsayilan(), **{k: self.p[k] for k in islem.KUNYE}})

    def _egri_goster(self):
        k = KANALLAR[self.kanal.checkedId()][1]
        self.egri.ayarla(self.p["egri"][k], k)

    def _egri_sifirla(self):
        self.p["egri"][KANALLAR[self.kanal.checkedId()][1]] = copy.deepcopy(islem.DUZ_EGRI)
        self._egri_goster()
        self.degisti()

    def _hazir_oku(self):
        try:
            v = json.loads((VERI / "hazir.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {str(k): islem.temizle(p) for k, p in v.items()} if isinstance(v, dict) else {}

    def _hazir_menu_doldur(self):
        m = self.hazir_menu
        m.clear()
        m.addAction("Ayarsız", lambda: self._hazir_uygula(islem.varsayilan()))
        m.addSeparator()
        for ad, d in HAZIR.items():
            m.addAction(ad, lambda d=d: self._hazir_uygula({**islem.varsayilan(), **d}))
        if self.hazirlar:
            m.addSeparator()
            for ad, d in self.hazirlar.items():
                m.addAction(ad, lambda d=d: self._hazir_uygula(d))
        for e in m.actions():
            e.setEnabled(bool(self.foto))
        m.addSeparator()
        m.addAction("Başka fotoğrafın renklerini al...", self.renk_aktar).setEnabled(bool(self.foto))
        m.addAction("Şu anki ayarları kaydet...", self._hazir_kaydet).setEnabled(bool(self.foto))
        m.addAction("Paylaşmak için dosyaya kaydet...", self.tarif_kaydet).setEnabled(bool(self.foto))
        m.addAction("Dosyadan ekle...", self.tarif_ac)
        if self.hazirlar:
            s = m.addMenu("Kayıtlı ayarı sil")
            for ad in self.hazirlar:
                s.addAction(ad, lambda ad=ad: self._hazir_sil(ad))

    def _hazir_ciz(self):
        """Her hazır ayarın açık fotoğraftaki hâlini küçük resim olarak çizdirir; bölüm kapalıyken çalışmaz."""
        if not self.foto or not self.hazir_bolum.baslik.isChecked():
            return
        im, yerel = islem.kucult(self.foto["kucuk"], 240), copy.deepcopy({k: self.p[k] for k in islem.YEREL})
        liste = [("Ayarsız", islem.varsayilan())] + [(ad, {**islem.varsayilan(), **d}) for ad, d in {**HAZIR, **self.hazirlar}.items()]
        self.hazir_isci.ekle(self.yol, lambda: [
            (ad, d, qresim(islem.sekiz_bit(islem.isle(im, {**d, **yerel})))) for ad, d in liste])

    def _hazir_geldi(self, yol, sonuc):
        if yol != self.yol:
            return
        self.hazir_liste.clear()
        for ad, d, resim in sonuc:
            i = QListWidgetItem(resim_simgesi(resim), ad)
            i.setData(Qt.UserRole, d)
            i.setToolTip(ad)
            self.hazir_liste.addItem(i)
        self.hazir_liste.boyunu_ayarla(len(sonuc))

    def _hazir_uygula(self, d, guc=100):
        self.hazir_son = d
        self.hazir_guc.yaz(guc)
        self._ayarla({**islem.hafiflet(d, guc / 100), **{k: self.p[k] for k in islem.YEREL}})

    def renk_aktar(self):
        tur = " ".join("*" + u for u in sorted(dosya.UZANTILAR))
        yol, _ = QFileDialog.getOpenFileName(self, "Renkleri alınacak fotoğraf", self.ayar.value("renk_klasor", str(self.yol.parent)), f"Fotoğraflar ({tur})")
        if not yol:
            return
        self.ayar.setValue("renk_klasor", str(Path(yol).parent))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            p = dosya.ayar_oku(yol)[0]  # Tayf'ta düzenlenmişse o hâlinin renkleri alınır
            d = islem.renk_aktar(self.foto["kucuk"], self.p["kirp"], islem.isle(islem.kucult(dosya.ac(yol)[0], 500), p))
        except Exception as e:  # bozuk ya da tanınmayan dosya
            QMessageBox.warning(self, "Fotoğraf açılamadı", f"{Path(yol).name}: {e}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self._bolume_kaydir(self.hazir_bolum)
        self._hazir_uygula(d, 70)
        self.statusBar().showMessage(f"{Path(yol).name} fotoğrafının renkleri geldi. Sağdaki Gücü çubuğuyla azalt ya da artır.", 10000)

    def _hazir_guc_goster(self):
        """Güç çubuğu yalnız fotoğrafta o hazır ayar durdukça görünür: elle yapılan değişikliği ezmesin."""
        d = self.hazir_son
        var = bool(self.foto and d) and any(d[k] != v for k, v in islem.varsayilan().items() if k not in islem.YEREL)
        if var:
            p = islem.hafiflet(d, self.hazir_guc.deger() / 100)
            var = all(self.p[k] == v for k, v in p.items() if k not in islem.YEREL)
        self.hazir_guc.setVisible(var)

    def _hazir_sag_tik(self, yer):
        i = self.hazir_liste.itemAt(yer)
        if i:
            self.hazir_liste.setCurrentItem(i)
            self.hazir_duzen.menu().popup(self.hazir_liste.viewport().mapToGlobal(yer))

    def _hazir_duzen_doldur(self, m):
        m.clear()
        i = self.hazir_liste.currentItem()
        ad = i.text() if i else None
        if ad in self.hazirlar:
            m.addAction(f'"{ad}": bu fotoğraftaki ayarlarla güncelle', lambda: self._hazir_guncelle(ad))
            m.addAction("Adını değiştir...", lambda: self._hazir_adlandir(ad))
            m.addAction("Sil", lambda: self._hazir_sil(ad))
        else:
            m.addAction("Düzenlemek için kendi kaydettiğin bir ayara tıkla").setEnabled(False)
        m.addSeparator()
        m.addAction("Paylaşmak için dosyaya kaydet...", self.tarif_kaydet)
        m.addAction("Dosyadan ekle...", self.tarif_ac)

    def lut_sec(self):
        yol, _ = QFileDialog.getOpenFileName(self, "LUT seç", self.ayar.value("lut_klasor", ""), "LUT (*.cube)")
        if yol:
            self.ayar.setValue("lut_klasor", str(Path(yol).parent))
            self._lut_al(yol)

    def _lut_al(self, yol):
        try:
            self._lut_yaz(dosya.lut_sakla(Path(yol).stem, Path(yol).read_text(encoding="utf-8", errors="replace")))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "LUT açılamadı", str(e))

    def _lut_yaz(self, ad):
        self.p["lut"], self.p["lut_guc"] = ad, 100.0 if ad else 0.0
        self._ekrani_yenile()
        self.degisti()

    def _lut_goster(self):
        ad = self.p["lut"]
        for o in (self.lut_ad, self.lut_kaldir, self.kaydiricilar["lut_guc"]):
            o.setVisible(bool(ad))
        self.lut_sec_d.setText("Başkasını seç..." if ad else ".cube dosyası seç...")
        self.lut_ad.setText("Seçili: " + ad[:-14] if ad else "")
        yok = bool(ad) and islem.lut_tablosu(ad) is None
        self.lut_ipucu.setVisible(yok or not ad)
        self.lut_ipucu.setText("Dosyası bulunamadı, fotoğraf LUT'suz gösteriliyor." if yok else
                               "Film ve sinema renkleri için hazır tablolar. İnternetten .cube dosyası indirip buradan seç.")

    def tarif_kaydet(self):
        """Şu anki ayarları (LUT'u da içinde) başkasına verilebilecek tek dosya yapar."""
        yol, _ = QFileDialog.getSaveFileName(self, "Tarifi dosyaya kaydet", str(dosya.bos_ad(Path(self.ayar.value("klasor", "")) / "tarifim.tayf")), "Tayf tarifi (*.tayf)")
        if yol:
            self._tarif_yaz(Path(yol).with_suffix(".tayf"))

    def _tarif_yaz(self, yol):
        d = {"tayf_tarifi": 1, "ad": yol.stem, "ayar": {k: v for k, v in self.p.items() if k not in islem.YEREL}}
        try:
            if self.p["lut"] and islem.lut_tablosu(self.p["lut"]) is not None:
                d["lut"] = (islem.LUT_KLASOR / self.p["lut"]).read_text(encoding="utf-8")
            dosya.json_yaz(yol, d)
        except OSError as e:
            QMessageBox.warning(self, "Kaydedilemedi", str(e))
            return
        self.bildir("✓ Tarif kaydedildi", yol)

    def tarif_ac(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Tarif ekle", self.ayar.value("klasor", ""), "Tayf tarifi (*.tayf)")
        if yol:
            self._tarif_oku(Path(yol))

    def _tarif_oku(self, yol):
        try:
            d = json.loads(yol.read_text(encoding="utf-8"))
            if not isinstance(d, dict) or not isinstance(d.get("ayar"), dict):
                raise ValueError("Bu dosya bir Tayf tarifi değil")
            p = islem.temizle({k: v for k, v in d["ayar"].items() if k not in islem.YEREL})
            p["lut"] = dosya.lut_sakla(p["lut"][:-14] if p["lut"] else "lut", d["lut"]) if isinstance(d.get("lut"), str) else None
            kok = ad = str(d.get("ad") or yol.stem).strip()[:40] or "Tarif"
            n = 2
            while ad in self.hazirlar or ad in HAZIR:
                ad, n = f"{kok} ({n})", n + 1
            if not self._hazir_yaz({**self.hazirlar, ad: p}):
                return
        except (OSError, ValueError, RecursionError) as e:
            QMessageBox.warning(self, "Tarif eklenemedi", str(e))
            return
        if self.foto:
            self._hazir_uygula(p)
        self.bildir(f"✓ {ad} hazır ayarlara eklendi" + (" ve uygulandı" if self.foto else ""))

    def _hazir_kaydet(self):
        ad = self._hazir_ad_sor("Hazır ayar kaydet")
        if not ad:
            return
        if ad in self.hazirlar and QMessageBox.question(self, "Hazır ayar", f'"{ad}" zaten var. Değiştirilsin mi?') != QMessageBox.Yes:
            return
        self._hazir_guncelle(ad)

    def _hazir_ad_sor(self, baslik, eski=""):
        ad, tamam = QInputDialog.getText(self, baslik, "Ad:", text=eski)
        ad = ad.strip()[:40]
        if tamam and ad in ("Ayarsız", *HAZIR):
            QMessageBox.information(self, baslik, f'"{ad}" Tayf\'ın kendi ayarının adı. Başka bir ad seç.')
            return ""
        return ad if tamam else ""

    def _hazir_yaz(self, yeni):
        try:
            dosya.json_yaz(VERI / "hazir.json", yeni)
        except OSError as e:
            QMessageBox.warning(self, "Hazır ayar kaydedilemedi", str(e))
            return False
        self.hazirlar = yeni
        self._hazir_ciz()
        return True

    def _hazir_guncelle(self, ad):
        p = {**copy.deepcopy(self.p), **{k: islem.varsayilan()[k] for k in islem.YEREL}}
        if self._hazir_yaz({**self.hazirlar, ad: p}):
            self.bildir(f"✓ {ad} kaydedildi")

    def _hazir_adlandir(self, ad):
        yeni = self._hazir_ad_sor("Hazır ayarın adını değiştir", ad)
        if not yeni or yeni == ad:
            return
        if yeni in self.hazirlar:
            QMessageBox.information(self, "Hazır ayar", f'"{yeni}" zaten var. Başka bir ad seç.')
            return
        self._hazir_yaz({yeni if k == ad else k: v for k, v in self.hazirlar.items()})

    def _hazir_sil(self, ad):
        if QMessageBox.question(self, "Hazır ayar", f'"{ad}" silinsin mi?') == QMessageBox.Yes:
            self._hazir_yaz({k: v for k, v in self.hazirlar.items() if k != ad})

    # ================= araçlar =================

    def _arac(self, ad):
        onceki, self.tuval.arac = self.tuval.arac, ad
        self.tuval.nesne_bekle = False
        self.e_arac[ad].setChecked(True)
        self.beyaz_d.setChecked(ad == "beyaz")
        self.nokta_renk.setChecked(ad == "nokta")
        self.tuval.setCursor(Qt.OpenHandCursor if ad == "el" else Qt.CrossCursor)
        if ad != onceki:
            self.statusBar().clearMessage()  # önceki aracın ipucu kalmasın
        if ad == "beyaz":
            self.statusBar().showMessage("Fotoğrafta gri ya da beyaz olması gereken bir yere tıkla.", 10000)
        if ad == "nokta":
            self.hsl_sekme.setCurrentIndex(min(self.hsl_sekme.currentIndex(), 2))  # Kamera'da düğmesi yok
            self.statusBar().showMessage("Fotoğrafta değiştirmek istediğin renge tıkla.", 10000)
        if ad == "ust_egri":
            self.kanal.button(0).setChecked(True)  # basılan yerin parlaklığı bütün kanalların eğrisinde aranır
            self._egri_goster()
            self.statusBar().showMessage("Fotoğrafta bir yere bas. Yukarı sürükle: o parlaklıktaki yerler açılır, aşağı: koyulaşır.", 10000)
        elif ad.startswith("ust_"):
            self.hsl_sekme.setCurrentIndex("tdp".index(ad[-1]))
            self.statusBar().showMessage("Fotoğrafta bir renge bas, yukarı ya da aşağı sürükle. O renk her yerde birlikte değişir.", 10000)
        for tur, bolum in (("kirp", self.kirp_bolum), ("leke", self.leke_bolum), ("maske", self.maske_bolum),
                           ("ust_egri", self.egri_bolum), ("nokta", self.hsl_bolum), *((f"ust_{t}", self.hsl_bolum) for t in "tdp")):
            if ad == tur:
                bolum.baslik.setChecked(True)
                QTimer.singleShot(0, lambda b=bolum: self.panel_alan.verticalScrollBar().setValue(b.baslik.y()))
            elif onceki == tur and not (onceki.startswith("ust_") and ad.startswith("ust_")):
                bolum.baslik.setChecked(False)
        if ad == "kirp":
            self.tuval.oran = None
        if ad != onceki and self.foto:
            self.degisti()

    def _ustunde(self, nokta, yol):
        """Fotoğrafın üstünde sürükleme: basınca hangi ayarların değişeceğini bulur, sürükledikçe yazar."""
        egri = self.tuval.arac == "ust_egri"
        if nokta:
            kaynak = self.foto["kucuk"]
            self.ust_is = islem.egri_yeri(kaynak, self.p, nokta) if egri else islem.renk_paylari(kaynak, self.p, nokta)
            self.ust_ilk = copy.deepcopy(self.p)
            if self.ust_is == {}:
                self.statusBar().showMessage("Burası renksiz. Rengi belli olan bir yere bas.", 8000)
            return
        if self.ust_is is None or self.ust_is == {}:
            return
        if egri:
            n = copy.deepcopy(self.ust_ilk["egri"]["rgb"])
            x = round(min(max(self.ust_is, 0.02), 0.98), 4)
            i = min(range(len(n)), key=lambda i: abs(n[i][0] - x))
            if abs(n[i][0] - x) > 0.04 or i in (0, len(n) - 1):  # yakında nokta varsa o taşınır; uçlar yerinde kalır
                y = float(islem.egri_deger(n, x))
                i = sum(a < x for a, _ in n)
                if i in (0, len(n)) or min(x - n[i - 1][0], n[i][0] - x) < 0.01:
                    return
                n.insert(i, [x, y])
            n[i][1] = min(max(n[i][1] + yol / 400, 0.0), 1.0)
            self.p["egri"]["rgb"] = n
            self._egri_goster()
        else:
            for i, pay in self.ust_is.items():
                k = f"hsl_{self.tuval.arac[-1]}{i}"
                self.p[k] = float(min(max(round(self.ust_ilk[k] + yol * pay / 2), -100), 100))
                self.kaydiricilar[k].yaz(self.p[k])
        self.degisti()

    def _geometri(self, islev, deger):
        islev(self.p, deger)
        self._ekrani_yenile()
        self.degisti()

    def _oran_sec(self):
        o = self.oran.currentData()
        self._arac("kirp")
        W, H = self.tuval._donusum()[1]
        o = W / H if o == 0 else o
        self.tuval.kirp_oran = o
        if o:
            n = o * H / W  # kırpma kutusu 0..1 biriminde olduğu için oran fotoğrafınkine göre düzeltilir
            gen, yuk = min(1, n), min(1, 1 / n)
            self.p["kirp"]["kutu"] = [(1 - gen) / 2, (1 - yuk) / 2, (1 + gen) / 2, (1 + yuk) / 2]
            self.degisti()

    def _kirp_oner(self):
        """Basıldıkça önerileri sırayla gösterir; fotoğraf, döndürme ya da oran değişince yeniden arar."""
        kirp = {**copy.deepcopy(self.p["kirp"]), "kutu": list(islem.TAM_KARE)}
        self._arac("kirp")
        anahtar = (self.yol, kirp, self.oran.currentData())
        eski, liste, i = self.kirp_oneri
        if anahtar == eski and liste:
            i = (i + 1) % len(liste)
        else:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                im = islem.sekiz_bit(islem.isle(islem.kucult(self.foto["orta"], 1024), {**islem.varsayilan(), "kirp": kirp}))
                bulunan = []
                for f in (arkaplan.konu_maskesi, lambda im: arkaplan.kisi_maskesi(im, "Yüz")):
                    try:
                        bulunan.append(f(im))
                    except Exception:  # model eksik ya da bellek yetmedi: renge ve ayrıntıya bakmak yeter
                        bulunan.append(None)
                o = self.oran.currentData()
                liste, i = islem.kirpma_onerileri(im, *bulunan, im.shape[1] / im.shape[0] if o == 0 else o), 0
            finally:
                QApplication.restoreOverrideCursor()
        self.kirp_oneri = anahtar, liste, i
        if not liste:
            self.statusBar().showMessage("Bu fotoğraf böyle iyi duruyor: daha iyi bir kırpma bulunamadı.", 8000)
            return
        self.p["kirp"]["kutu"] = list(liste[i])
        self.degisti()
        self.statusBar().showMessage(f"Öneri {i + 1} / {len(liste)}." + (" Sıradaki için yeniden bas." if len(liste) > 1 else ""), 10000)

    def _kirp_yaz(self, k, v):
        self.p["kirp"][k] = v
        self.degisti()

    def duzelt(self, tur):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            v = islem.duzelt(islem.objektif(self.foto["orta"], self.p), self.p["kirp"], tur)
        finally:
            QApplication.restoreOverrideCursor()
        if v is None:
            self.statusBar().showMessage("Bu fotoğrafta güvenilecek kadar düz çizgi bulunamadı. Kırpma bölümündeki çubuklarla elle düzeltebilirsin.", 10000)
            return
        self._geometri(lambda p, v: p["kirp"].update(v), v)
        self.statusBar().showMessage("Düzeltildi. Beğenmezsen Ctrl+Z." if any(v.values()) else "Fotoğraf zaten düz görünüyor.", 8000)

    def _kirp_sifirla(self):
        self.p["kirp"].update(aci=0.0, dikey_p=0.0, yatay_p=0.0, kutu=list(islem.TAM_KARE))
        self.oran.setCurrentIndex(0)
        self.tuval.kirp_oran = None
        self._ekrani_yenile()
        self.degisti()

    def _leke_boy(self, v):
        self.tuval.leke_r = v / 1000
        self.tuval.update()

    def _leke_ekle(self, noktalar):
        self.p["lekeler"].append(islem.yeni_leke(islem.objektif(self.foto["orta"], self.p), self.p["lekeler"], noktalar, self.tuval.leke_r))
        self.degisti()

    def _leke_kaldir(self, i):
        """i=None: hepsi."""
        self.p["lekeler"] = [] if i is None else self.p["lekeler"][:i] + self.p["lekeler"][i + 1:]
        self.degisti()

    def _maske(self):
        i = self.maske_liste.currentRow()
        return self.p["maskeler"][i] if 0 <= i < len(self.p["maskeler"]) else None

    def _ana_maske(self):
        """Seçili satır bir parçaysa onun asıl maskesi: ayarlar orada durur."""
        m = self._maske()
        return m and islem.maske_grubu(self.p["maskeler"], m)[0]

    def _maske_koy(self, yeni, birles="", ana=None):
        """yeni: maskeler listesi. birles verilirse ana (yoksa seçili) maskenin parçası olur, yoksa sona eklenir. İlk yeniyi seçer."""
        ana = ana or self._ana_maske()
        i = len(self.p["maskeler"])
        if birles and ana:
            yeni[0]["birles"] = birles
            grup = islem.maske_grubu(self.p["maskeler"], ana)
            i = next(n for n, m in enumerate(self.p["maskeler"]) if m is grup[0]) + len(grup)
        self.p["maskeler"][i:i] = yeni
        self._maske_listele(i)

    def _maske_listele(self, sec):
        self.maske_liste.blockSignals(True)
        self.maske_liste.clear()
        no = 0
        for m in self.p["maskeler"]:
            no += not m["birles"]
            bas = f"{PARCA_LISTE[m['birles']]}: " if m["birles"] else f"{no}. "
            i = QListWidgetItem(tema.maske_simgesi(self._maske_simgesi(m), bool(m["birles"])), bas + (m.get("ad") or islem.MASKE_AD[m["tur"]]) + " (gizli)" * m["gizli"])
            i.setFlags(i.flags() | Qt.ItemIsUserCheckable)
            i.setCheckState(Qt.Unchecked if m["gizli"] else Qt.Checked)  # göz: tıklayınca gizlenir
            i.setToolTip("Göze tıkla: gizle ya da göster")
            self.maske_liste.addItem(i)
        n = len(self.p["maskeler"])
        self.maske_kutu.setVisible(n > 0)
        self.maske_liste.setFixedHeight(min(n, 5) * max(self.maske_liste.sizeHintForRow(0), 20) + 4)
        self.maske_liste.setCurrentRow(min(max(sec, 0), n - 1))
        self.maske_liste.blockSignals(False)
        self._maske_goster()

    @staticmethod
    def _maske_simgesi(m):
        if m["tur"] != "resim":
            return MASKE_SIMGE[m["tur"]]
        return "tikla" if "noktalar" in m else {"Konu": "konu", "Gökyüzü": "gokyuzu", "Derinlik": "derinlik", **{ad.split(" ")[0]: "kisi" for ad in arkaplan.KISI_YERI}, **{ad.split(" ")[0]: "manzara" for ad in arkaplan.MANZARA_YERI}}.get(m.get("ad", "").split(" ")[0], "otomatik")

    def _maske_goster(self):
        m = self._maske()
        if m is not self.tuval.maske:
            self.tuval.tut = None  # sürüklenen maske silindi ya da değişti
        self.tuval.maske = m
        self.maske_ayar.setVisible(bool(m))
        if m:
            firca = m["tur"] == "firca"
            self.firca_boy.setVisible(firca)
            self.sil_kutu.setVisible(firca)
            self.yumusak.setVisible(m["tur"] in ("firca", "dairesel", "parlaklik") or "alt" in m)
            for o, k, tur in ((self.isik_alt, "alt", "parlaklik"), (self.isik_ust, "ust", "parlaklik"), (self.uzak_alt, "alt", "resim"), (self.uzak_ust, "ust", "resim")):
                o.setVisible(m["tur"] == tur and "alt" in m)
                o.yaz(m.get(k, 0) * 100)
            self.maske_simge.yaz(self._maske_simgesi(m))
            self.maske_ad.setText("Seçili: " + (m.get("ad") or islem.MASKE_AD[m["tur"]]))
            self.maske_sil_d.setText("Parçayı sil" if m["birles"] else "Maskeyi sil")
            self.e_maske_gizle.setChecked(m["gizli"])
            self.tolerans.setVisible(m["tur"] == "renk")
            self.nesne_ipucu.setVisible("noktalar" in m)
            self.tolerans.yaz(m.get("tolerans", 0) * 100)
            self.yumusak.yaz((self.tuval.firca["y"] if firca else m.get("yumusak", 0)) * 100)
            self.ters_kutu.setChecked(m["ters"])
            ana = self._ana_maske()
            self.maske_guc.yaz(ana["guc"] * 100)
            for i, (k, s) in enumerate(self.maske_kaydirici.items()):
                s.yaz(ana["ayar"][k])
                s.setVisible(i < islem.MASKE_TEMEL or self.maske_fazla.isChecked() or bool(ana["ayar"][k]))
            self._maske_egri_goster()
            for b, t in self.maske_teker.items():
                t.yaz(ana["ayar"][f"rb_{b}_t"], ana["ayar"][f"rb_{b}_d"])
            self._maske_ek_goster()
        self.tuval.update()

    def _maske_ek_goster(self):
        ana = self._ana_maske()
        for ad, var in (("Ton eğrisi", ana["egri"]), ("Renklendirme", any(ana["ayar"][f"rb_{b}_d"] for b in self.maske_teker))):
            self.maske_ek[ad][0].setText(ad + (" ●" if var else ""))

    def _maske_secildi(self, _):
        self._maske_goster()
        self._arac("maske")
        self.degisti()

    def maske_ekle(self, tur, birles=""):
        self._maske_koy([islem.yeni_maske(tur, self.tuval.kaynaga(self.tuval.rect().center()))], birles)
        self.e_kirmizi.setChecked(True)  # ayar verilene kadar maskenin yeri görünsün
        self._arac("maske")
        self.degisti()
        if tur == "firca":
            self.statusBar().showMessage("Fotoğrafın üstünde boya, sonra sağdan ayar ver.", 8000)
        elif tur == "renk":
            self.statusBar().showMessage("Fotoğrafta değiştirmek istediğin renge tıkla.", 15000)
        elif tur == "parlaklik":
            self.statusBar().showMessage("Parlak yerler seçildi. Fotoğrafta bir yere tıkla ya da En koyu ve En açık ile aralığı değiştir.", 15000)

    def minyatur(self):
        h, w = self.foto["orta"].shape[:2]
        self._maske_koy(islem.minyatur(w, h, self.p))
        self._arac("maske")
        self.degisti()
        self.statusBar().showMessage("Net kuşağı değiştirmek için maskenin noktalarını sürükle. Bulanıklık sağda, Daha fazla ayar altında.", 12000)

    def _yer_ekle(self, menu, yerler, birles=""):
        for yer in yerler:
            menu.addAction(yer, lambda yer=yer: self.maske_bul(yer, birles))

    def _yer_menusu(self, dugme, yerler):
        m = QMenu(self)
        m.setAttribute(Qt.WA_DeleteOnClose)
        self._yer_ekle(m, yerler)
        b = self.maske_dugme[dugme]
        m.popup(b.mapToGlobal(b.rect().bottomLeft()))

    def maske_bul(self, ad, birles=""):
        """Gökyüzünü, konuyu, kişinin ya da manzaranın bir yerini, uzaklığı bulup maske yapar."""
        self.statusBar().showMessage(f"{ad} aranıyor...")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            im = self._maske_girdi()
            if ad in arkaplan.KISI_YERI:
                m = arkaplan.kisi_maskesi(im, ad)
            elif ad in arkaplan.MANZARA_YERI:
                m = arkaplan.manzara_maskesi(im, ad)
            else:
                m = {"Gökyüzü": islem.gokyuzu_bul, "Derinlik": arkaplan.derinlik}.get(ad, arkaplan.konu_maskesi)(im)
        except Exception as e:  # model dosyası eksik ya da bellek yetmedi
            QMessageBox.warning(self, "Maske yapılamadı", str(e))
            return
        finally:
            QApplication.restoreOverrideCursor()
            self.statusBar().clearMessage()
        if m is None:
            QMessageBox.information(self, ad, f"Bu fotoğrafta {ad.lower()} bulunamadı. Renk ya da Fırça maskesini deneyebilirsin.")
            return
        self._maske_koy([islem.derinlik_maskesi(m) if ad == "Derinlik" else islem.resim_maskesi(ad, m)], birles)
        self.e_kirmizi.setChecked(True)
        self._arac("maske")
        self.degisti()
        self.statusBar().showMessage("Yakındakiler seçildi. Fotoğrafta istediğin uzaklığa tıkla ya da En uzak ve En yakın ile aralığı değiştir." if ad == "Derinlik"
                                     else "Kırmızı yerler seçildi. Sağdan ayar ver; tersini istersen Tersini seç'e bas.", 12000)

    def _maske_girdi(self):
        """Yapay zekânın bakacağı görüntü: ışık ve renk ayarları uygulanmamış uint8 RGB."""
        im = islem.lekesiz(islem.objektif(self.foto["orta"], self.p), self.p["lekeler"])
        return im if im.dtype == np.uint8 else (im >> 8).astype(np.uint8)

    def nesne_sec(self, birles=""):
        import zeka
        if not all(f.exists() for f in zeka.TIKLA):
            QMessageBox.warning(self, "Maske yapılamadı", "Nesne bulma modeli eksik: " + ", ".join(f.name for f in zeka.TIKLA))
            return
        self.nesne_yeri = birles, self._ana_maske() if birles else None
        self.maske_liste.setCurrentRow(-1)  # tıklama seçili maskeye değil yenisine gitsin
        self._arac("maske")
        self.tuval.nesne_bekle = True
        self.statusBar().showMessage("Fotoğrafta seçmek istediğin nesneye tıkla.", 15000)

    def _nesne_tikla(self, nokta, ekle):
        import zeka
        h, w = self.foto["orta"].shape[:2]
        if not (0 <= nokta[0] <= w / max(h, w) and 0 <= nokta[1] <= h / max(h, w)):
            return
        eski = None if self.tuval.nesne_bekle else self._maske()
        noktalar = [*(eski["noktalar"] if eski else []), [*nokta, ekle or not eski]]
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            m = zeka.tiklanan(self._maske_girdi(), noktalar)
        except Exception as e:  # model dosyası bozuk ya da bellek yetmedi
            QMessageBox.warning(self, "Maske yapılamadı", str(e))
            return
        finally:
            QApplication.restoreOverrideCursor()
        if m is None:
            self.statusBar().showMessage("Burada nesne bulunamadı ya da maskede bir şey kalmıyor. Başka bir yere tıkla.", 8000)
            return
        yeni = islem.resim_maskesi("Nesne", m)
        if eski:
            eski.update(png=yeni["png"], noktalar=noktalar)
        else:
            birles, ana = self.nesne_yeri
            if not any(x is ana for x in self.p["maskeler"]):  # beklerken silindi ya da geri alındı
                birles = ""
            self._maske_koy([{**yeni, "noktalar": noktalar}], birles, ana)
            self._arac("maske")
        self.e_kirmizi.setChecked(True)
        self.degisti()
        self.statusBar().showMessage("Eksik kaldıysa oraya da tıkla, fazla yeri Alt basılıyken tıklayıp çıkar.", 10000)

    def _maske_renk_sec(self, nokta):
        m = self._maske()
        derin = m["tur"] == "resim"
        renk = islem.renk_al(islem.objektif(self.foto["orta"], self.p), self.p["lekeler"], nokta)
        if renk:
            if derin or m["tur"] == "parlaklik":
                Y = islem.maske_degeri(m, nokta, self.foto["orta"].shape) if derin else float(islem._parlaklik(np.array(renk)))
                m.update(alt=max(Y - 0.1, 0.0), ust=min(Y + 0.1, 1.0))
                self._maske_goster()
            else:
                m["renk"] = renk
            self.e_kirmizi.setChecked(True)
            self.degisti()
            self.statusBar().showMessage("Kırmızı yerler seçildi. Az ya da çoksa aralığını sağdan değiştir, sonra ayar ver.", 10000)

    def _tolerans_yaz(self, v):
        self._maske()["tolerans"] = v / 100
        self.e_kirmizi.setChecked(True)
        self.degisti()

    def _isik_yaz(self, k, v):
        m = self._maske()
        m[k] = v / 100
        if m["alt"] > m["ust"]:  # biri ötekini geçerse onu da iter
            m["ust" if k == "alt" else "alt"] = m[k]
        self._maske_goster()
        self.e_kirmizi.setChecked(True)
        self.degisti()

    def maske_sil(self):
        """Seçili parçayı; asıl maskeyse parçalarıyla birlikte siler."""
        i, m = self.maske_liste.currentRow(), self._maske()
        if m:
            n = 1 if m["birles"] else len(islem.maske_grubu(self.p["maskeler"], m))
            del self.p["maskeler"][i:i + n]
            self._maske_listele(i)
            self.degisti()

    def _maske_goz(self, oge):
        i, gizli = self.maske_liste.row(oge), oge.checkState() == Qt.Unchecked
        if self.p["maskeler"][i]["gizli"] != gizli:
            self.p["maskeler"][i]["gizli"] = gizli
            QTimer.singleShot(0, lambda: self._maske_listele(self.maske_liste.currentRow()))  # liste kendi olayının içinde boşaltılmaz
            self.degisti()

    def _maske_gizle(self):
        self._maske()["gizli"] = self.e_maske_gizle.isChecked()
        self._maske_listele(self.maske_liste.currentRow())
        self.degisti()

    def _maske_adlandir(self):
        m = self._maske()
        ad, tamam = QInputDialog.getText(self, "Maskenin adı", "Ad (boşsa türü yazılır):", text=m.get("ad", ""))
        if tamam:
            m["ad"] = ad.strip()[:40]
            self._maske_listele(self.maske_liste.currentRow())
            self.degisti()

    def _maske_cogalt(self, ters=False):
        """Seçili maskeyi parçalarıyla kopyalar. ters: kopya, asıl maskenin dışında kalan yeri kaplar ve ayarsız başlar."""
        import yapay
        grup = islem.maske_grubu(self.p["maskeler"], self._maske())
        yeni = islem.grup_tersi(grup) if ters else copy.deepcopy(grup)
        ad = (grup[0].get("ad") or islem.MASKE_AD[grup[0]["tur"]]).removeprefix(yapay.BENDEN)  # kopya kullanıcınındır
        yeni[0]["ad"] = (ad + (" tersi" if ters else " kopyası"))[:40]
        if ters:
            yeni[0].update({k: islem.yeni_maske("firca")[k] for k in ("ayar", "egri")})
        self._maske_koy(yeni)
        self.e_kirmizi.setChecked(ters)
        self.degisti()

    def _maske_guc_yaz(self, v):
        self._ana_maske()["guc"] = v / 100
        self.e_kirmizi.setChecked(False)
        self.degisti()

    def _maske_yaz(self, k, v):
        self._ana_maske()["ayar"][k] = v
        self.e_kirmizi.setChecked(False)
        self.degisti()

    def _maske_egri_goster(self):
        k = KANALLAR[self.maske_kanal.checkedId()][1]
        self.maske_noktalar = copy.deepcopy(self._ana_maske()["egri"]) or islem.varsayilan()["egri"]
        self.maske_egri.ayarla(self.maske_noktalar[k], k)

    def _maske_egri_yaz(self):
        self._ana_maske()["egri"] = None if self.maske_noktalar == islem.varsayilan()["egri"] else copy.deepcopy(self.maske_noktalar)
        self.e_kirmizi.setChecked(False)
        self._maske_ek_goster()
        self.degisti()

    def _maske_egri_sifirla(self):
        k = KANALLAR[self.maske_kanal.checkedId()][1]
        self.maske_noktalar[k] = copy.deepcopy(islem.DUZ_EGRI)
        self.maske_egri.ayarla(self.maske_noktalar[k], k)
        self._maske_egri_yaz()

    def _maske_teker_yaz(self, b, ton, miktar):
        self._ana_maske()["ayar"].update({f"rb_{b}_t": ton, f"rb_{b}_d": miktar})
        self.e_kirmizi.setChecked(False)
        self._maske_ek_goster()
        self.degisti()

    def _yumusak_yaz(self, v):
        m = self._maske()
        if m["tur"] == "firca":
            self.tuval.firca["y"] = v / 100
        else:
            m["yumusak"] = v / 100
            self.degisti()

    def _ters_yaz(self, v):
        self._maske()["ters"] = v
        self.degisti()

    def _tuval_duzenledi(self):
        # Kırpma kutusu sürüklenirken görüntü değişmez; yalnızca kaydetme zamanlanır.
        self.bekle.start() if self.tuval.arac == "kirp" else self.degisti()

    # ================= dışa aktarma ve diğerleri =================

    def disa_aktar(self):
        from pencereler import DisaAktarPenceresi
        self._durdu()
        secili = self._secili()
        d = DisaAktarPenceresi(self, self.ayar, bool(self.foto["exif"]), len(secili),
                               islem.sekiz_bit(islem.isle(self.foto["kucuk"], self.p)))
        if d.exec_() != QDialog.Accepted:
            return
        uz = d.bicim.currentData()
        self.ayar.setValue("bicim", uz)
        self.ayar.setValue("kalite", d.kalite.value())
        sus, en_cok, keskin = d.sus(), round(d.en_cok.value() * 1e6), d.keskin.currentData()
        self.ayar.setValue("keskin", keskin)
        self.ayar.setValue("sus", json.dumps(sus))
        for k, v in zip(("cekim_bilgisi", "yazar", "telif"), d.bilgi()):
            self.ayar.setValue(k, v)
        klasor = Path(self.ayar.value("aktar_klasor", str(self.yol.parent)))
        kalite, uzun = d.kalite.value(), d.uzun.currentData()
        if len(secili) > 1 and d.hepsi.isChecked():
            hedef = QFileDialog.getExistingDirectory(self, f"{len(secili)} fotoğraf nereye kaydedilsin?", str(klasor))
            if hedef:
                self.ayar.setValue("aktar_klasor", hedef)
                self._toplu_aktar(secili, Path(hedef), uz, kalite, uzun, d.bilgi(), sus, en_cok, keskin)
            return
        hedef, _ = QFileDialog.getSaveFileName(self, "Dışa aktar", str(dosya.bos_ad(klasor / f"{self.yol.stem}_{self._kopya_eki()}{uz}", self.aktar["hedefler"])), f"*{uz}")
        if not hedef:
            return
        hedef = Path(hedef)
        if hedef.suffix.lower() != uz:
            hedef = Path(f"{hedef}{uz}")
            if hedef.exists() and QMessageBox.question(self, "Dışa aktar", f"{hedef.name} zaten var. Değiştirilsin mi?") != QMessageBox.Yes:
                return
        self.ayar.setValue("aktar_klasor", str(hedef.parent))
        yol, im, p = self.yol, self.foto["tam"], copy.deepcopy(self.p)
        exif = dosya.bilgi_yaz(self.foto["exif"], *d.bilgi())
        self._aktar_ekle(hedef, lambda: dosya.disa_aktar(yol, hedef, im, p, kalite, uzun, exif, sus, en_cok, keskin))

    def _toplu_aktar(self, yollar, klasor, uz, kalite, uzun, bilgi, sus=None, en_cok=0, keskin=""):
        """bilgi: DisaAktarPenceresi.bilgi()."""
        def yap(yol, hedef, p):
            im, exif = dosya.ac(yol)
            dosya.disa_aktar(yol, hedef, im, p, kalite, uzun, dosya.bilgi_yaz(exif, *bilgi), sus, en_cok, keskin)
        self._sirala(yollar, lambda yol: klasor / f"{yol.stem}_duzenli{uz}", yap)

    def _sirala(self, yollar, adla, yap):
        """Fotoğrafları dışa aktarma sırasına koyar: yap(yol, hedef, ayarları). Var olan hiçbir dosyanın üstüne yazmaz; ad doluysa sonuna sayı ekler."""
        for yol in yollar:
            try:
                p = copy.deepcopy(self.p) if yol == self.yol else dosya.ayar_oku(yol)[0]
            except OSError as e:
                self.aktar["hatalar"].append(f"{yol.name}: ayarı okunamadı ({e.strerror})")
                continue
            hedef = dosya.bos_ad(adla(yol), self.aktar["hedefler"])
            self._aktar_ekle(hedef, lambda yol=yol, hedef=hedef, p=p: yap(yol, hedef, p))
        self._aktar_goster()

    def toplu_is(self):
        """Adımları bir kez sorar, seçili fotoğrafların hepsini dışa aktarma sırasına koyar."""
        import toplu
        from toplupencere import TopluPenceresi
        self._durdu()
        acik, acik_p = self.yol, copy.deepcopy(self.p)

        def ac(yol):
            p = acik_p if yol == acik else dosya.ayar_oku(yol)[0]
            return islem.isle(islem.kucult(dosya.ac(yol)[0], 1200), p, tur=np.uint8)
        hepsi = [i.data(Qt.UserRole) for i in map(self.serit.item, range(self.serit.count())) if not i.isHidden()]
        d = TopluPenceresi(self, self.toplu_isci, VERI / "toplu.json", self._secili() or [self.yol], hepsi or [self.yol], self.yol, ac)
        if d.exec_() == QDialog.Accepted:
            t = d.son  # sıradaki işler pencereyi ve önizleme resimlerini bellekte tutmasın
            self._sirala(d.yollar(), lambda yol: toplu.hedef(yol, t), lambda yol, hedef, p: toplu.uygula(yol, hedef, p, t))
        d.deleteLater()

    def kuyruk_ac(self):
        from pencereler import KuyrukPenceresi
        self.kuyruk_pencere = self.kuyruk_pencere or KuyrukPenceresi(self, self.kuyruk, self._aktar_iptal)
        self._kuyruk_yenile()
        self.kuyruk_pencere.show()
        self.kuyruk_pencere.raise_()
        self.kuyruk_pencere.activateWindow()

    def _kuyruk_yenile(self):
        if self.kuyruk_pencere:
            self.kuyruk_pencere.yenile()

    def _kopya_eki(self):
        """Açık kopya asıl değilse dosya adına kopyanın adı girer: ötekinin üstüne yazılmasın."""
        ad = self.p["kopyalar"][self.p["kopya"]]["ad"] if self.p["kopya"] else "duzenli"
        return "".join(c if c.isalnum() or c in " -_" else "_" for c in ad)

    def _aktar_iptal(self, satir):
        if self.aktar_isci.cikar(satir["hedef"]):
            satir["durum"] = "İptal edildi"
            self.aktar["kalan"] -= 1
            self.aktar["toplam"] -= 1
            self._aktar_goster()

    def _aktar_ekle(self, hedef, is_):
        self.kuyruk.append({"hedef": hedef, "durum": "Bekliyor"})
        self.aktar["toplam"] += 1
        self.aktar["kalan"] += 1
        self.aktar["hedefler"].add(str(hedef).lower())
        self.aktar_isci.ekle(hedef, is_)
        self._aktar_goster()

    def _aktarildi(self, hedef, hata=None):
        for s in self.kuyruk:
            if s["hedef"] is hedef:
                s["durum"] = f"Olmadı: {hata}" if hata else "Tamam"
        self.aktar["kalan"] -= 1
        if hata:
            self.aktar["hatalar"].append(f"{hedef.name}: {hata}")
        else:
            self.aktar["son"] = hedef
        self._aktar_goster()

    def _aktar_goster(self):
        """Sürerken ilerlemeyi, bitince sonucu gösterir."""
        a = self.aktar
        self._kuyruk_yenile()
        self.e_durdur.setEnabled(a["kalan"] > 1)
        if a["kalan"]:
            self.bildir(f"Dışa aktarılıyor: {a['toplam'] - a['kalan'] + 1} / {a['toplam']}")
            return
        self.aktar = {"toplam": 0, "kalan": 0, "hatalar": [], "hedefler": set()}
        tamam, hedef = a["toplam"] - sum(1 for h in a["hatalar"] if "ayarı okunamadı" not in h), a.get("son")
        self.statusBar().showMessage(f"Kaydedildi: {hedef}" if a["toplam"] == 1 and tamam else f"{tamam} fotoğraf kaydedildi.", 15000)
        if tamam:
            self.bildir(f"✓ Aktarıldı: {hedef.name}" if a["toplam"] == 1 else f"✓ {tamam} fotoğraf aktarıldı", hedef)
        else:
            self.bildirim.hide()
        if a["hatalar"]:
            QMessageBox.warning(self, "Dışa aktarılamadı", "\n".join(a["hatalar"][:15]))

    def _aktarmayi_durdur(self):
        n = self.aktar_isci.bosalt()
        for s in [s for s in self.kuyruk if s["durum"] == "Bekliyor"][-n:] if n else []:
            s["durum"] = "İptal edildi"
        self.aktar["kalan"] -= n
        self.aktar["toplam"] -= n
        self._aktar_goster()

    # ================= kolaj ve HDR =================

    def _coklu_secili(self, is_, cok):
        yollar = self._secili()
        if not 2 <= len(yollar) <= cok:
            QMessageBox.information(self, is_, f"Önce alttaki şeritte Ctrl ile tıklayarak 2 ile {cok} arasında fotoğraf seç.")
            return None
        self._durdu()
        return yollar

    def kolaj(self):
        yollar = self._coklu_secili("Kolaj", 20)
        if not yollar:
            return
        acik = copy.deepcopy(self.p)

        def is_():
            resimler = []
            for y in yollar:
                p = acik if y == self.yol else dosya.ayar_oku(y)[0]
                resimler.append(islem.sekiz_bit(islem.isle(islem.kucult(self._ac_adli(y), 2400), p)))
            return resimler
        self.bildir(f"{len(yollar)} fotoğraf kolaj için hazırlanıyor...")
        self.coklu_isci.ekle(("kolaj", yollar), is_)

    def hdr(self):
        import coklu
        self._tek_kare("HDR birleştirme", 7, "HDR", coklu.hdr)

    def odak(self):
        import coklu
        self._tek_kare("Netlik birleştirme", 12, "odak", coklu.odak)

    def uzun_pozlama(self):
        import coklu
        self._tek_kare("Uzun pozlama", 200, "uzun", coklu.uzun_pozlama)

    def yildiz_izi(self):
        import coklu
        self._tek_kare("Yıldız izi", 500, "yildiz", coklu.yildiz_izi)

    def _tek_kare(self, baslik, cok, ek, birlestir):
        yollar = self._coklu_secili(baslik, cok)
        if not yollar:
            return
        hedef = dosya.bos_ad(yollar[0].with_name(f"{yollar[0].stem}_{ek}.tif"))

        def is_():
            dosya.disa_aktar(None, hedef, birlestir(map(self._ac_adli, yollar)), islem.varsayilan())
        self.bildir(f"{len(yollar)} fotoğraf birleştiriliyor...")
        self.coklu_isci.ekle((ek, hedef), is_)

    def buyut_sor(self):
        from pencereler import BuyutPenceresi
        if self.buyuyen:
            self.buyut(1)  # süren iş durdurulsun mu diye sorar
            return
        h, w = self.foto["tam"].shape[:2]
        d = BuyutPenceresi(self, islem.donusum(w, h, self.p)[1])
        if d.exec_() == QDialog.Accepted:
            self.buyut(d.kat(), d.temizle.isChecked() and d.temizle.isEnabled())

    def buyut(self, kat, temizle=False):
        """Açık fotoğrafı ayarları ve kırpmasıyla büyütüp (1: aynı boyda netleştirip) yanına yeni dosya yazar."""
        import zeka
        if self.buyuyen:
            if QMessageBox.question(self, "Büyütme sürüyor", "Süren büyütme durdurulsun mu?") == QMessageBox.Yes:
                self.buyutme_dur = True
            return
        self._durdu()
        yol, im, p = self.yol, self.foto["tam"], copy.deepcopy(self.p)
        hedef = dosya.bos_ad(yol.with_name(f"{yol.stem}_{'net' if kat == 1 else f'{kat}x'}.jpg"))
        self.buyuyen, self.buyutme_dur = yol, False

        def is_():
            b = zeka.buyut(islem.sekiz_bit(islem.isle(im, p)), kat, self.buyudu.emit, lambda: self.buyutme_dur, temizle)
            dosya.disa_aktar(None, hedef, b, islem.varsayilan(), 95)
        self.bildir("Büyütme hazırlanıyor...")
        self.coklu_isci.ekle(("buyut", hedef), is_)

    def gokyuzu_degistir(self):
        """Açık fotoğrafı ayarlarıyla işler, gökyüzünü seçilen fotoğrafınkiyle değiştirip yanına yeni dosya yazar."""
        import coklu
        tur = " ".join("*" + u for u in sorted(dosya.UZANTILAR))
        secilen, _ = QFileDialog.getOpenFileName(self, "Gökyüzü alınacak fotoğraf", self.ayar.value("gok_klasor", str(self.yol.parent)), f"Fotoğraflar ({tur})")
        if not secilen:
            return
        secilen = Path(secilen)
        self.ayar.setValue("gok_klasor", str(secilen.parent))
        self._durdu()
        yol, im, p = self.yol, self.foto["tam"], copy.deepcopy(self.p)
        hedef = dosya.bos_ad(yol.with_name(f"{yol.stem}_gokyuzu.jpg"))

        def is_():
            gok = islem.isle(self._ac_adli(secilen), dosya.ayar_oku(secilen)[0], tur=np.uint8)
            dosya.disa_aktar(None, hedef, coklu.gokyuzu_degistir(islem.isle(im, p, tur=np.uint8), gok), islem.varsayilan(), 95)
        self.bildir("Gökyüzü değiştiriliyor...")
        self.coklu_isci.ekle(("gokyuzu", hedef), is_)

    def panorama(self):
        import coklu
        yollar = self._coklu_secili("Panorama", 12)
        if not yollar:
            return
        hedef = dosya.bos_ad(yollar[0].with_name(f"{yollar[0].stem}_panorama.jpg"))
        acik = copy.deepcopy(self.p)

        def is_():
            kareler = [islem.isle(self._ac_adli(y), acik if y == self.yol else dosya.ayar_oku(y)[0], tur=np.uint8) for y in yollar]
            dosya.disa_aktar(None, hedef, coklu.panorama(kareler), islem.varsayilan(), 95)
        self.bildir(f"{len(yollar)} fotoğraf birleştiriliyor...")
        self.coklu_isci.ekle(("panorama", hedef), is_)

    @staticmethod
    def _ac_adli(yol):
        try:
            return dosya.ac(yol)[0]
        except Exception as e:
            raise ValueError(f"{yol.name} açılamadı: {e}") from e

    def _coklu_bitti(self, etiket, sonuc):
        import coklu
        from pencereler import KolajPenceresi
        tur, veri = etiket
        self.bildirim.hide()
        kaynak = self.yol
        if tur == "buyut":
            kaynak, self.buyuyen = self.buyuyen, None
        if tur == "moodboard":
            self._tahta_goster()
            if self.tahta._dene("Eklenemedi", lambda: self.tahta.pano_al(sonuc, coklu.ana_renkler(sonuc))):
                self._geldi(self.tahta, "Moodboard hazır. Fotoğrafları istediğin yere taşı, üstüne not yaz.")
            return
        if tur == "kolaj":
            self._kolaj_sor(KolajPenceresi(self, self.ayar, sonuc), veri)
            return
        if self.yol and self.yol.parent == veri.parent and self.yol == kaynak:  # büyütme sürerken geçilen fotoğraftan koparma
            self.konum_ac(veri)
        self.bildir(f"✓ {'Hazır' if tur in ('buyut', 'gokyuzu') else 'Birleştirildi'}: {veri.name}", veri)

    def _coklu_hata(self, etiket, hata):
        self.bildirim.hide()
        if etiket[0] == "buyut":
            self.buyuyen = None
            if hata == "Durduruldu":
                self.bildir("Büyütme durduruldu")
                return
        QMessageBox.warning(self, {"buyut": "Büyütülemedi", "gokyuzu": "Gökyüzü değişmedi"}.get(etiket[0], "Birleştirilemedi"), hata)

    def _kolaj_sor(self, d, yollar):
        if d.exec_() != QDialog.Accepted:
            return
        ilk = Path(self.ayar.value("aktar_klasor", str(yollar[0].parent))) / "kolaj.jpg"
        hedef, _ = QFileDialog.getSaveFileName(self, "Kolajı kaydet", str(dosya.bos_ad(ilk)), "JPEG (*.jpg);;PNG (*.png)")
        if not hedef:
            return
        self.ayar.setValue("kolaj", json.dumps(d.secimler()))
        hedef = Path(hedef)
        im = d.uret(d.resimler)

        def is_():
            for y in yollar:
                dosya.kaynak_mi(y, hedef)
            dosya.disa_aktar(None, hedef, im, islem.varsayilan(), 93)
        self._aktar_ekle(hedef, is_)

    # ================= Katman Stüdyosu ve eğitim =================

    # ================= modüller =================

    def _moduller(self):
        """Pencereler, menu.MODULLER sırasıyla; daha açılmayan None."""
        return self, self.studyo, self.cizim, self.sayfa, self.muzik, self.pdf, self.piksel, self.tasarim, self.tahta, self.video, self.cevirici

    def ekrandaki(self):
        """Görünen pencere: ana menü ya da modüllerden biri."""
        return next((p for p in (self.menu, *self._moduller()[1:]) if p and p.isVisible()), self)

    def _goster(self, p):
        """Ekranda tek pencere durur: p gelir, öncekinin yerini ve boyunu alır, ötekiler işleriyle birlikte gizlenir."""
        onceki = self.ekrandaki()
        if p is not self:
            self._durdu()  # bekleyen ayar kaydedilsin
            for d in (self.kutuphane, self.kuyruk_pencere):
                if d:
                    d.close()
        eski = onceki.grab() if onceki is not p and onceki.isVisible() and not onceki.isMinimized() and gecis.animasyon_acik() else None
        if onceki is not p:
            p.restoreGeometry(onceki.saveGeometry())
        p.setWindowState(p.windowState() & ~Qt.WindowMinimized)
        modul = -1 if p is self.menu else self._moduller().index(p)
        tema_yukle(modul)
        if modul >= 0:
            self.ayar.setValue("son_modul", modul)
            self.acilanlar = [i for i in self.acilanlar if i != modul] + [modul]
        with nullcontext() if p.isVisible() else gecis.perde(p):
            p.show()
            p.raise_()
            gecis.simdi_ciz(p)
            if eski:
                kart = self.menu.kartlar[self._moduller().index(onceki if p is self.menu else p)] if self.menu in (onceki, p) else None
                gecis.Gecis(p, eski, kart and kart.yer, kart and kart.renk, onceki is self.menu)
        p.activateWindow()
        for o in (self.menu, *self._moduller()):
            if o and o is not p:
                gecis.sessiz_gizle(o)
        if "canli" in self.__dict__:
            self.canli.one_geldi(p)

    def modulu_kapat(self, p):
        """Penceresinin çarpısına basılan modül kapanır. Arkada açık iş varsa en son kullanılana, yoksa ana menüye dönülür."""
        if p is not self:
            if not p.birakilabilir():
                return
            p.belge_birak()
        no = self._moduller().index(p)
        self.acilanlar = [i for i in self.acilanlar if i != no]
        for i in reversed(self.acilanlar):
            m = self._moduller()[i]
            if self.foto if m is self else m and m.ozet():
                self._goster(m)
                return
        self.menu_goster()

    def _modul(self, i):
        """1 stüdyo, 2 çizim, 3 sayfa, 4 müzik, 5 PDF, 6 piksel, 7 tasarım, 8 beyaz tahta, 9 video, 10 çevirici penceresi; ilk istenişte kurulur."""
        ad = ("studyo", "cizim", "sayfa", "muzik", "pdf", "piksel", "tasarim", "tahta", "video", "cevirici")[i - 1]
        p = getattr(self, ad)
        if not p:
            sinif = _sinif(i)
            if self.kurtarma_yeri:
                self._kurtarma_ver(sinif)
            p = sinif()
            setattr(self, ad, p)
            p.uygulamayi_kapat = self.close
            p.modulu_kapat = lambda: self.modulu_kapat(p)
            p.bolume_git.connect(self.bolume_git)
            if i != 4:  # Korkut kendi kurar
                p.KISAYOL = "kisayollar/" + ad
                p._kisayol_kur()
            self._ayarlar_ekle(p, i)
            if i == 4:  # görsel alıp vermez
                p.videoya_gonderildi.connect(self._muzik_videoya)
                self._yapay_ekle(p)
                return p
            if i == 10:
                return p
            if i == 2:
                p.gonderildi.connect(self._cizim_geldi)
                p.sayfaya_gonderildi.connect(self._cizim_sayfaya)
            p.resim_gonderildi.connect(self._resim_geldi)
            if i == 8:
                p.sekiller_gonderildi.connect(self._sekiller_geldi)
            if i == 8:
                self._yapay_ekle(p)
            if i in (5, 6, 8, 9):  # yapay zekâ araçları PDF'i, piksel çizimini ve videoyu bilmez
                p.gonder_menu.aboutToShow.connect(lambda: p.e_gonderler["katman"].setEnabled(bool(p.sayfalar if i == 5 else p.p["klipler"] if i == 9 else p.b) and self._ulgen_dolu()))
                return p
            if i == 3:
                p.belge_acildi.connect(self._sayfayi_tazele)
            if i in (3, 7):
                p.gonder_menu.aboutToShow.connect(lambda: p.e_gonderler["katman"].setEnabled(bool(p.s.w) and self._ulgen_dolu()))
            if i == 7:
                p.mockup_istendi.connect(self._tasarim_mockupu)
            self._yapay_ekle(p)
        return p

    def _yapay_ekle(self, p):
        p.arac_menu.addSeparator()
        p.arac_menu.addAction(self.e_yapay)
        p.arac_menu.setToolTipsVisible(True)
        self._yapay_etiketi(p)

    def _ayarlar_ekle(self, p, i):
        """Düzen menüsünün sonuna, ya da pencerenin `ortak_yer`inde yazan yere, Komut ara'yı ve Ayarlar'ı koyar."""
        p.ayarlari_ac = lambda bolum="gorunum": self.ayarlar_penceresi(bolum, i)
        m = next(a.menu() for a in p.menuBar().actions() if a.text().replace("&", "") == "Düzen")
        yer = getattr(p, "ortak_yer", None)
        if not yer:
            m.addSeparator()
        p._eylem(yer[1] if yer else m, "Komut ara...", self.komut_ara, KOMUT_ARA, foto=False).setIcon(tema.simge("ara"))
        if i:  # Ayzıt'ta "Son klasörler" var
            dosya_m = next(a.menu() for a in p.menuBar().actions() if a.text().replace("&", "") == "Dosya")
            son = QMenu("Son açılanlar", dosya_m)
            dosya_m.insertMenu(next(e for e in dosya_m.actions() if e.isSeparator()), son)
            dosya_m.aboutToShow.connect(lambda: self._son_isler_doldur(son, i))
        e = p._eylem(m, "Ayarlar...", lambda: p.ayarlari_ac(), AYARLAR, foto=False)
        e.setIcon(tema.simge("ayarlar"))
        if yer:
            m.removeAction(e)
            yer[0][0].insertAction(yer[0][1], e)
        m = next(a.menu() for a in p.menuBar().actions() if a.text().replace("&", "") == "Yardım")
        p._eylem(m, "Güncellemeleri denetle...", self.guncelleme_penceresi, foto=False).setIcon(tema.simge("guncelle"))

    def _son_isler_doldur(self, m, modul=None):
        """modul verilirse yalnız onun dosyaları."""
        m.clear()
        m.setToolTipsVisible(True)
        for k in self._son_komutlar(modul)[:10]:
            e = m.addAction(k.simge, k.ad.replace("&", "&&"), k.islev)
            e.setToolTip(k.yer)
        m.setEnabled(not m.isEmpty())

    def _son_komutlar(self, modul=None):
        import komutara
        return [komutara.Komut(Path(y).name or y, f"{MODULLER[i][0]}  ·  {Path(y).parent}", tema.simge(MODULLER[i][1], tema.YAZI2), "", lambda y=y, i=i: self.son_ac(y, i))
                for y, i in self.son_acilanlar() if modul in (None, i)]

    def son_ac(self, yol, modul):
        """Son açılanlardan seçilen dosyayı, en son açıldığı modülde açar."""
        if not Path(yol).exists():
            self._ini("son_isler", [[y, i] for y, i in self.son_acilanlar() if y != yol])
            QMessageBox.information(self.ekrandaki(), "Dosya yok", f"{yol}\n\nTaşınmış, silinmiş ya da adı değişmiş. Listeden çıkarıldı.")
        elif modul:
            self._goster(self._modul(modul))
            self._modul(modul).proje_yukle(yol)
        else:
            self._goster(self)
            self.konum_ac(Path(yol))

    def komut_ara(self):
        """Ekrandaki pencerenin komutları, modüller ve son açılan dosyalar tek kutuda."""
        import komutara
        p, K = self.ekrandaki(), komutara.Komut
        moduller = [K(f"{ad} modülüne geç", tur, tema.simge(simge, tema.YAZI2), "", lambda i=i: self._menuden(i)) for i, (ad, simge, tur, *_) in enumerate(MODULLER)
                    if p is self.menu or p is not self._moduller()[i]]
        son = self._son_komutlar()
        if p is self.menu:
            L = [K("Dosya aç...", "Ana menü", tema.simge("klasor", tema.YAZI2), "Ctrl+O", self.dosya_sor),
                 K("Ayarlar...", "Ana menü", tema.simge("ayarlar", tema.YAZI2), AYARLAR, self.ayarlar_penceresi),
                 K("Güncellemeleri denetle...", "Ana menü", tema.simge("guncelle", tema.YAZI2), "", self.guncelleme_penceresi),
                 K("Açık ya da koyu temaya geç", "Ana menü", tema.simge("ay", tema.YAZI2), "", self.tema_gecis),
                 K("Yenilikler turu", "Ana menü", tema.simge("kitap", tema.YAZI2), "", lambda: self.egitim_ac(-1)),
                 K("Ayzıt dersleri", "Ana menü", tema.simge("kitap", tema.YAZI2), "", self.dersler_ac)]
            oneri = son[:6] + moduller
        else:
            L = [k for k in komutara.menudekiler(p.menuBar()) if k.tus != KOMUT_ARA]
            moduller.append(K("Ana menüye dön", "Modüller", tema.simge("menu", tema.YAZI2), "", self.menu_goster))
            oneri = son[:5] + moduller
        komutara.KomutAra(p, L + moduller + son, oneri).ac()

    def ayarlar_penceresi(self, bolum="gorunum", modul=-1):
        """Ayarlar ekrandaki pencerenin üstünde açılır; açıksa öne gelir."""
        from ayarpencere import AyarPenceresi
        d = self.ayar_pencere
        if d is None:
            d = self.ayar_pencere = AyarPenceresi(self, self.ekrandaki(), self.ayarlari_uygula, bolum, modul)
            d.destroyed.connect(lambda: setattr(self, "ayar_pencere", None))
            d.open()
        else:
            d.sec(bolum)
        d.raise_()
        d.activateWindow()

    def guncelleme_penceresi(self):
        import guncelle
        from guncellepencere import GuncellePenceresi
        if self.guncelleme is None:
            self.guncelleme = GuncellePenceresi(self.guncelleme_icin_kapat, guncelle.klasor())
        self.guncelleme.denetle()

    def guncelleme_icin_kapat(self):
        """Tayf'ı kapatır; kaydedilmemiş iş varsa önce sorulur. False: vazgeçildi."""
        self.tepsi.cik() if self.tepsi.bekliyor else self.close()
        return self.kapandi

    def guncelleme_sonucu(self, sonuc):
        """Güncellemeden sonraki ilk açılış; sonuc: guncelle.acilis()."""
        import guncelle
        oldu, neden = sonuc
        if oldu:
            guncelle.acildi(guncelle.klasor())
        elif guncelle.klasor():
            QTimer.singleShot(5000, lambda: self.guncelleme is None and guncelle.temizle(guncelle.klasor()))  # kurulum işlemi önce bitsin
        k = QMessageBox(QMessageBox.Information if oldu else QMessageBox.Warning, "Tayf güncellemesi",
                        f"Tayf {guncelle.surum()} kuruldu." if oldu else f"Güncelleme kurulamadı, eski sürüm açıldı. {neden}\n\nAyarların ve projelerin yerinde.", QMessageBox.Ok, self.ekrandaki())
        k.setAttribute(Qt.WA_DeleteOnClose)
        k.open()

    def ayarlari_uygula(self):
        """Değişen ayarları açık pencerelere geçirir."""
        p = self.ekrandaki()
        tema_yukle(-1 if p is self.menu else self._moduller().index(p))
        if self.menu:
            self.menu.isik_ayarla()
        AnaPencere.kurtarma_dk = acilis.tam(self.ayar, "kurtarma_dk", 1)
        self.simge_halkasi()
        for x in self._moduller()[1:]:
            if x and hasattr(x, "kurtarma_saat"):
                x.kurtarma_araligi(AnaPencere.kurtarma_dk)

    def simge_halkasi(self):
        if VERI == moduller.VERI:  # testler bilgisayarın açılış ayarına dokunmasın
            simgehalka.ayarla(self.ayar.value("simge_halkasi", False, bool))

    def tema_gecis(self):
        """Ana menüdeki küçük düğme: son kullanılan koyu ve açık tema arasında gider gelir."""
        self.ayar.setValue("tema_koyu" if tema.KOYU else "tema_acik", tema.AKTIF)
        ad = self.ayar.value("tema_acik", "kagit") if tema.KOYU else self.ayar.value("tema_koyu", "obsidyen")
        self.ayar.setValue("tema", ad)
        self.ayarlari_uygula()

    @staticmethod
    def veri():
        return VERI

    @staticmethod
    def arayuz_boylari():
        return acilis.BOYUTLAR, acilis.arayuz_boyutu(VERI)

    def son_klasorleri_temizle(self):
        self.ayar.remove("son")
        self.ayar.remove("son_isler")
        self._son_menu_doldur()

    def _yapay_etiketi(self, p):
        y = QLabel("● Yapay zekâ izinli")
        y.setObjectName("vurgulu")
        y.setVisible(self.e_yapay.isChecked())
        p.statusBar().addPermanentWidget(y)
        self.yapay_bilgiler.append(y)
        return y

    def bolume_git(self, i):
        """Modüllerdeki geçişler buraya gelir; -1 ana menüdür."""
        (self._ayzit_goster, self.studyoya_gec, self._cizim_goster, self._sayfa_goster, self._muzik_goster, self._pdf_goster, self._piksel_goster,
         self._tasarim_goster, self._tahta_goster, self._video_goster, self._cevirici_goster, self.menu_goster)[i]()

    def menu_goster(self):
        if not self.menu:
            m = self.menu = AnaMenu(self.close, self.tepsi.gir)
            m.secildi.connect(self._menuden)
            m.dosya_istendi.connect(self.dosya_sor)
            m.birakildi.connect(self.dosya_ac)
            m.egitim_istendi.connect(self.egitim_ac)
            m.ayar_istendi.connect(self.ayarlar_penceresi)
            m.tema_istendi.connect(self.tema_gecis)
            m.ara_istendi.connect(self.komut_ara)
            m.guncelle_istendi.connect(self.guncelleme_penceresi)
            m.son_m.aboutToShow.connect(lambda: self._son_isler_doldur(m.son_m))
        self._durdu()
        foto = self.foto and {"ad": self.yol.name, "durum": "Kendiliğinden kaydedildi", "uyari": False}
        self.menu.isler([foto, *(p and p.ozet() for p in self._moduller()[1:])])
        self.menu.son_d.setEnabled(bool(self.son_acilanlar()))
        self._goster(self.menu)

    def _menuden(self, i):
        self.bolume_git(i)
        self._egitim_oner(i)

    def _tasarim_mockupu(self, im, ad, urun):
        """Umay'daki Mockup bölümü: pencere Umay'ın üstünde açılır, Ülgen'e yalnız sonuç orada açılınca geçilir."""
        st = self._modul(1)
        if st.mockup(im, ad, self.tasarim, urun):
            self._goster(st)

    def dosya_sor(self):
        tur = " ".join("*" + u for u in (*sorted(dosya.UZANTILAR), *PROJE))
        yol, _ = QFileDialog.getOpenFileName(self.ekrandaki(), "Dosya aç", self.ayar.value("klasor", ""), f"Fotoğraf ve projeler ({tur})")
        if yol:
            self.dosya_ac(Path(yol))

    def dosya_ac(self, yol):
        """Dosyayı kendi modülünde açar: proje kaydedildiği modülde, fotoğraf ve klasör Ayzıt'ta."""
        bul = PROJE.get(yol.suffix.lower())
        if bul:
            i = bul(yol)
            self._goster(self._modul(i))
            self._modul(i).proje_yukle(str(yol))
        else:
            self._goster(self)
            self.konum_ac(yol)

    def _ayzit_goster(self):
        self._goster(self)

    def kurtarma_baslat(self):
        """Çökmeye karşı ara kaydı açar; geçen seferden kalan varsa sorup geri getirir."""
        d = VERI / "kurtarma"
        d.mkdir(exist_ok=True)
        self.kilit = QLockFile(str(d / "kilit"))
        self.kilit.setStaleLockTime(0)
        if not self.kilit.tryLock(0):
            return  # Tayf zaten açık: onun ara kaydına dokunma
        self.kurtarma_yeri = d
        kalan = [i for i, ad in KURTARMA.items() if (d / ad).exists()]
        geri = bool(kalan) and self._kalan_sor(kalan)
        for p in self._moduller()[1:]:  # dosyayla ya da --modul ile açılan modül bundan önce kuruldu; cevaptan sonra başlar ki kalan işin üstüne yazmasın
            if p and p.BOLUM in KURTARMA:
                self._kurtarma_ver(type(p))
                p.kurtarma_kur()
        if not geri:
            return
        for i in kalan:
            try:
                self._modul(i).kurtar()
            except (OSError, ValueError) as e:
                QMessageBox.warning(self.ekrandaki(), "Kurtarılamadı", str(e))
        self.menu_goster()  # geri gelen işler kartlarında durur

    def _kalan_sor(self, kalan):
        """Çökmeden kalan ara kayıtlar geri getirilsin mi? Hayır denirse siler."""
        if QMessageBox.question(self.ekrandaki(), "Kurtarılan iş var", "Tayf geçen sefer düzgün kapanmadı. Kaydedilmemiş iş geri getirilsin mi?\n"
                                "Hayır dersen silinir.") != QMessageBox.Yes:
            for i in kalan:
                (self.kurtarma_yeri / KURTARMA[i]).unlink()
            return False
        return True

    def _kurtarma_ver(self, sinif):
        if sinif.BOLUM in KURTARMA:
            sinif.kurtarma = self.kurtarma_yeri / KURTARMA[sinif.BOLUM]

    def _cizim_goster(self):
        self._goster(self._modul(2))
        if not self.cizim.s.w:
            self.cizim.bos_sayfa()

    def _sayfa_goster(self):
        self._goster(self._modul(3))
        if not self.sayfa.s.w:
            self.sayfa.bos_belge()
        self._sayfayi_tazele()

    def _sayfayi_tazele(self):
        """Ulukayın'a gönderildikten sonra Ayzıt'ta ayarı değişen fotoğraflar arka planda yeniden işlenip bütün sayfalarda yenilenir."""
        from katman import qimage
        isler = []
        for yol, eski in self.sayfa.bagli_fotograflar().items():
            y, acik = Path(yol), self.foto and yol == str(self.yol)
            if not acik and (yol.startswith(("\\\\", "//")) or y.suffix.lower() not in dosya.UZANTILAR or not y.is_file()):
                continue  # belge başkasından gelmiş olabilir: içindeki ağ adresine kendiliğinden bağlanılmaz
            p = copy.deepcopy(self.p) if acik else dosya.ayar_oku(y)[0]
            ayar = {k: v for k, v in p.items() if k not in islem.KUNYE}
            if any(e != ayar for e in eski):
                isler.append((yol, ayar, p, self.foto["tam"] if acik else None))
        if not isler:
            return
        self.sayfa.statusBar().showMessage("Ayzıt'ta değişen fotoğraflar yenileniyor...")

        def uret():
            sonuc = []
            for yol, ayar, p, tam in isler:
                if self.bag_isci.dur:
                    break
                try:
                    sonuc.append((yol, ayar, qimage(islem.sekiz_bit(islem.isle(dosya.ac(Path(yol))[0] if tam is None else tam, p)))))
                except (OSError, ValueError, cv2.error):
                    pass  # açılamayan fotoğraf sayfadaki eski hâliyle kalır
            return sonuc
        self.bag_isci.ekle(None, uret)

    def _sayfa_tazelendi(self, _, gelenler):
        self.sayfa.statusBar().clearMessage()
        self.sayfa.fotograflari_tazele(gelenler)

    def _muzik_goster(self):
        self._goster(self._modul(4))
        if not self.muzik.acik:
            ilk = not self.ayar.value("ornek_sarki")  # ilk açılışta dinleyecek bir şey olsun
            self.ayar.setValue("ornek_sarki", 1)
            self.muzik.ornek_ac() if ilk else self.muzik.yeni()

    def _pdf_goster(self):
        self._goster(self._modul(5))  # boşken kendi başlangıç düğmeleri var

    def _piksel_goster(self):
        self._goster(self._modul(6))
        if not self.piksel.b:
            self.piksel.yeni(beyaz=True)

    def _tasarim_goster(self):
        self._goster(self._modul(7))
        if not self.tasarim.s.w:
            self.tasarim.bos_belge()

    def _tahta_goster(self):
        self._goster(self._modul(8))
        if not self.tahta.b:
            self.tahta.yeni()

    def _video_goster(self):
        self._goster(self._modul(9))  # boşken kendi başlangıç düğmeleri var

    def _cevirici_goster(self):
        self._goster(self._modul(10))  # boşken kendi başlangıç düğmeleri var

    def _muzik_videoya(self, yol):
        """Korkut'un şarkısı Tepegöz'deki videonun müziği olur."""
        self._video_goster()
        self.video.ekle([yol])

    def _cizim_geldi(self, w, h, katmanlar):
        """Çizimi stüdyodaki işin üstüne koyar; stüdyo boşsa açık fotoğrafın, o da yoksa boş tuvalin."""
        from katman import qimage
        st = self.studyo
        if st and st.s.w:
            self._goster(st)
            st.cizim_al(w, h, katmanlar)
        elif self.foto:
            self.gelen_cizim = w, h, katmanlar
            self.studyoya_gonder()
        else:
            self._goster(self._modul(1))
            im = np.full((h, w, 3), 255, np.uint8)
            self.studyo.resimden_ac(qimage(im), "Yeni tuval")
            self.studyo.cizim_al(w, h, katmanlar)

    def _cizim_sayfaya(self, w, h, katmanlar):
        self._sayfa_goster()
        if self.sayfa._dene("Eklenemedi", lambda: self.sayfa.cizim_al(w, h, katmanlar)):
            self._geldi(self.sayfa, "Çizim sayfaya eklendi.")

    def _sekiller_geldi(self, hedef, w, h, katmanlar):
        """Akana'nın çizimi Tulpar'a ya da Ulukayın'a resme dönmeden gelir."""
        if hedef == "sayfa":
            self._cizim_sayfaya(w, h, katmanlar)
            return
        self._cizim_goster()
        if self.cizim._dene("Eklenemedi", lambda: self.cizim.cizim_al(w, h, katmanlar)):
            self._geldi(self.cizim, "Çizim eklendi. Şekilleri, renkleri ve yazıları burada düzenleyebilirsin.")

    def _ulgen_dolu(self):
        return bool(self.studyo and self.studyo.s.w)

    @staticmethod
    def _geldi(p, metin):
        p.bildir(metin)
        p.bildirim_sure.start()

    def _resim_geldi(self, hedef, im, ad):
        """Ülgen'den, Ulukayın'dan, Bitig'den, Mergen'den, Umay'dan ya da Akana'dan tek resim olarak gelen iş."""
        if hedef == "foto":
            self._yeni_foto(im, ad)
        elif hedef == "pdf":
            self._pdfe_koy(im, ad)
        elif hedef == "tasarim":
            self._tasarima_koy(im, ad)
        elif hedef == "tahta":
            self._tahtaya_koy(im)
        elif hedef == "piksel":
            self._piksele_koy(im, ad)
        elif hedef in ("sayfa", "cizim"):
            self._resmi_koy(hedef, im, ad)
        elif hedef == "mockup":
            self._goster(self._modul(1))
            self.studyo.mockup(im, ad)  # Ülgen'deki iş, "Ülgen'de aç"a basılana kadar yerinde kalır
        else:
            self._goster(self._modul(1))
            if hedef == "katman" and self._ulgen_dolu():
                self.studyo.resim_koy(im, ad)
                self._geldi(self.studyo, "Yeni katman olarak eklendi.")
            elif self.studyo.birakilabilir():
                self.studyo.resimden_ac(im, ad)

    def _yeni_foto(self, im, ad):
        """Ülgen'deki, Mergen'deki, Umay'daki ya da Akana'daki işi ya da Bitig'deki sayfayı yeni bir dosya olarak yazıp açar; var olan hiçbir dosyanın üstüne yazılmaz."""
        st = self.ekrandaki()
        yer = next((Path(y).parent for y in ((*st.kaynak_yollar, st.proje) if st is self.pdf else (st.kaynak, st.proje)) if y and Path(y).parent.is_dir()),
                   Path(QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) or Path.home()))
        ek = {5: "", 6: "_piksel", 7: "_tasarim", 8: "_tahta", 9: "_kare"}.get(st.BOLUM, "_ulgen")
        yol = dosya.bos_ad(yer / f"{ad}{ek}.png")
        zemin = QImage(im.size(), im.format())
        zemin.fill(Qt.white)
        c = QPainter(zemin)
        c.drawImage(0, 0, im)
        c.end()
        if st._dene("Gönderilemedi", lambda: st.resim_yaz(str(yol), zemin)):
            self._goster(self)
            self.konum_ac(yol)
            self.bildir(f"{st.AD}'{'deki sayfa' if st is self.pdf else 'deki iş'} yeni fotoğraf oldu: {yol.name}", yol)

    def _resmi_koy(self, hedef, im, ad, bagli=None):
        """Resmi Ulukayın'da ya da Tulpar'da seçili şeklin içine, şekil seçili değilse ortaya koyar. bagli: Ayzıt'taki ayarı değişince yenilenecekse Katman.bagli"""
        if hedef == "sayfa":
            self._sayfa_goster()
        else:
            self._cizim_goster()
        p = self.sayfa if hedef == "sayfa" else self.cizim
        c = p._cerceve()
        if p._dene("Eklenemedi", lambda: p.foto_koy(im, ad, c, bagli)):
            self._geldi(p, f'Seçili "{c.ad}" şeklinin içine kondu. Geri almak için Ctrl+Z.' if c else
                        "Sayfaya eklendi. Ayzıt'taki ayarı değişirse yenilenir." if bagli else "Sayfaya eklendi." if hedef == "sayfa" else "Çizime eklendi.")

    def _pdfe_koy(self, im, ad):
        self._pdf_goster()
        if self.pdf._dene("Eklenemedi", lambda: self.pdf.resim_al(im, ad)):
            self._geldi(self.pdf, "Yeni sayfa olarak eklendi.")

    def _piksele_koy(self, im, ad):
        """Kaç piksele ve renge ineceği Mergen'in penceresinde sorulur."""
        self._piksel_goster()
        self.piksel._dene("Çevrilemedi", lambda: self.piksel.resim_al(im, ad))

    def _tasarima_koy(self, im, ad):
        """Resim Umay'da seçili fotoğraf çerçevesinin içine, çerçeve seçili değilse ortaya gelir."""
        self._tasarim_goster()
        self.tasarim._dene("Eklenemedi", lambda: self.tasarim.resim_al(im, ad))

    def _tahtaya_koy(self, im):
        """Resim tahtanın baktığın yerinin ortasına gelir."""
        self._tahta_goster()
        if self.tahta._dene("Eklenemedi", lambda: self.tahta.resim_al(im)):
            self._geldi(self.tahta, "Tahtaya eklendi. Üstüne ok ve not koyabilirsin.")

    def _ayarlar(self):
        return copy.deepcopy({k: v for k, v in self.p.items() if k not in islem.KUNYE})

    def studyoya_gec(self):
        """Ülgen'i kendi işiyle açar. İçinde Ayzıt'taki fotoğraf varsa ve ayarı değiştiyse yeniler; fotoğrafı kendisi göndermez."""
        st = self._modul(1)
        self._goster(st)
        if not st.s.w or not self.foto:
            return
        bagli = st.bagli_katman(str(self.yol))
        if bagli:
            if bagli.bagli["ayar"] != self._ayarlar():
                self.studyoya_gonder(True)
        elif self.studyo_gelis and self.studyo_gelis[0] == self.yol and self.studyo_gelis[1] != self._ayarlar():
            st.bildir("Fotoğraf ayarları sonradan değişti. Yeni hâlini almak için Ayzıt'ta Ctrl+L'ye bas.")

    def studyoya_gonder(self, tazele=False):
        """Fotoğrafı düzenlenmiş hâliyle, tam boyutta stüdyoya taşır. tazele: yalnız oradaki bağlı katmanı yeniler."""
        self._gonder(tazele, "Ülgen", self._studyoda_ac)

    def sayfaya_gonder(self):
        """Düzenlenmiş fotoğraf Sayfa'da seçili şeklin içine oturur; şekil seçili değilse sayfanın ortasına gelir."""
        self._gonder(False, "Ulukayın", lambda yol, im: self._resmi_koy("sayfa", im, yol.stem, {"yol": str(yol), "ayar": self.gonderilen[1]}))

    def cizime_gonder(self):
        self._gonder(False, "Tulpar", lambda yol, im: self._resmi_koy("cizim", im, yol.stem))

    def pdfe_gonder(self):
        self._gonder(False, "Bitig", lambda yol, im: self._pdfe_koy(im, yol.stem))

    def pikselle(self):
        self._gonder(False, "Mergen", lambda yol, im: self._piksele_koy(im, yol.stem))

    def tasarima_gonder(self):
        self._gonder(False, "Umay", lambda yol, im: self._tasarima_koy(im, yol.stem))

    def tahtaya_gonder(self):
        self._gonder(False, "Akana", lambda yol, im: self._tahtaya_koy(im))

    def studyoya_ekle(self):
        """Fotoğraf Ülgen'de açık olan işe katman olarak eklenir; Ayzıt'taki ayarlarına bağlı kalır."""
        self._gonder(False, "Ülgen", self._studyoya_kat)

    def _studyoya_kat(self, yol, im):
        if not self._ulgen_dolu():
            return self._studyoda_ac(yol, im)
        self._goster(self.studyo)
        self.studyo.resim_koy(im, yol.stem, {"yol": str(yol), "ayar": self.gonderilen[1]})
        self._geldi(self.studyo, "Fotoğraf yeni katman olarak eklendi. Ayzıt'taki ayarı değişirse yenilenir.")

    def _gonder(self, tazele, ad, varis):
        from katman import qimage
        self._durdu()
        im, p = self.foto["tam"], copy.deepcopy(self.p)
        etiket = self.yol, (tazele, self._ayarlar()), varis  # sonuç kendi gittiği yeri taşır: art arda gönderilenler karışmaz
        self.statusBar().showMessage(f"Fotoğraf {ad} için hazırlanıyor...")
        self.studyo_isci.ekle(etiket, lambda: qimage(islem.sekiz_bit(islem.isle(im, p))))

    def onizle(self):
        """Fotoğrafı bütün ayarlarıyla, tam boyda işleyip tam ekran gösterir."""
        from onizle import Onizleme
        if QApplication.activeModalWidget():  # önizlemeler üst üste açılıp kapanmıyor gibi görünmesin
            return
        Onizleme(self, *self._onizlenen()).exec_()

    def _onizlenen(self):
        from katman import qimage
        self._durdu()
        im, p = self.foto["tam"], copy.deepcopy(self.p)
        return self.yol.name, lambda _: qimage(islem.isle(im, p, tur=np.uint8))

    def _basilacak(self):
        """Şeritte birkaç fotoğraf seçiliyse hepsi, her biri bir sayfa."""
        from katman import qimage
        ad, acik = self._onizlenen()
        yollar = self._secili()
        if len(yollar) < 2:
            return ad, acik

        def ciz(i):
            y = yollar[i]
            return acik(0) if y == self.yol else qimage(islem.isle(dosya.ac(y)[0], dosya.ayar_oku(y)[0], tur=np.uint8))
        return f"{len(yollar)} fotoğraf", ciz, len(yollar), yollar.index(self.yol) if self.yol in yollar else 0

    def _gonderilen_geldi(self, etiket, im):
        yol, self.gonderilen, varis = etiket
        self.statusBar().clearMessage()
        varis(yol, im)

    def _studyoda_ac(self, yol, im):
        self._goster(self._modul(1))
        tazele, ayar = self.gonderilen
        self.studyo_gelis = yol, ayar
        bagli = tazele and self.studyo.bagli_katman(str(yol))
        if bagli:
            self.studyo.fotografi_tazele(bagli, im, ayar)
        if tazele:
            return
        gelen, self.gelen_cizim = self.gelen_cizim, None
        if self.studyo.birakilabilir():
            self.studyo.resimden_ac(im, yol.name, yol, ayar)
            if gelen:
                self.studyo.cizim_al(*gelen)

    @staticmethod
    def _ornek():
        from egitim import ornek_foto
        yol = VERI / "ornek" / "ornek manzara.jpg"
        if not yol.exists():
            ornek_foto(yol)
        return yol

    def egitim_ac(self, i):
        """Modülün eğitimini açar; -1 yenilikler turu, -2 Ayzıt dersleri."""
        from katman import resim_oku
        if i == -2:
            return self.dersler_ac()
        if i < 1:
            return self.egitim() if i == 0 else self.yenilikler()
        self.bolume_git(i)
        p = self._moduller()[i]
        if i < 4 and not p.s.w:  # Ülgen boşken anlatacak bir şey yok
            yol = self._ornek()
            p.resimden_ac(resim_oku(yol), yol.name, yol)
        p.egitim()

    def _egitim_oner(self, i):
        """Modüle ilk girişte eğitimini bir kez önerir."""
        ad = "egitim_goruldu" + (f"_{i}" if i else "")
        if not self.ayar.value(ad):
            self.ayar.setValue(ad, 1)
            self.ekrandaki().bildir(f"{MODULLER[i][0]} ilk kez açıldı. Kısa bir eğitimi var.", dugme=("Eğitimi başlat", lambda: self.egitim_ac(i)))

    def _egitim_baslat(self, tur, yol=None):
        """Eğitim örnek fotoğrafla ya da dersin fotoğrafıyla (yol) yapılır; kullanıcının fotoğrafının ayarları değişmez."""
        self._goster(self)
        yol = yol or self._ornek()
        self._alan_uygula(self.ilk_alan)  # turun gösterdiği yerler görünsün; seçili çalışma alanı sonraki açılışta geri gelir
        self.egitim_bekliyor = tur
        self.konum_ac(yol)

    def dersler_ac(self):
        """Dersler penceresi; bir dersin uygulaması sürerken gizlidir, yeniden istenince geri gelir."""
        from ders import DersPenceresi
        self._goster(self)
        if self.ders_pencere is None:
            self.ders_pencere = DersPenceresi(self)
            self.ders_pencere.destroyed.connect(lambda: setattr(self, "ders_pencere", None))
        elif self.acik_egitim:
            self.acik_egitim.kapat()
        self.ders_pencere.show()
        self.ders_pencere.raise_()
        self.ders_pencere.activateWindow()

    def yenilikler(self):
        from egitim import yenilik_fotograf
        self.ayar.setValue("yenilik_goruldu", YENILIK)
        self._egitim_baslat(yenilik_fotograf)

    def egitim(self):
        from egitim import ana_egitim
        self._egitim_baslat(ana_egitim)

    # ================= çalışma alanı =================

    def _yapay_izin(self, ac):
        hata = self.canli.ac() if ac else self.canli.kapat()
        if hata:
            self.e_yapay.setChecked(False)
            QMessageBox.warning(self, "İzin açılamadı", hata)
            return
        for y in self.yapay_bilgiler:
            y.setVisible(ac)
        p = self.ekrandaki()
        p.bildir("Bağladığın yapay zekâ modüllerde açık olan işini görür, ekrandakini düzenler. Aynı yerden ya da Ayarlar'dan kapatılır."
                 if ac else "Yapay zekâ artık bu pencereyi göremez.")
        p.bildirim_sure.start()

    def _alanlar(self):
        """Hazır ve kaydedilmiş çalışma alanları; dosyadaki bozuk kayıt atlanır."""
        return {**ALANLAR, **self._alan_dosyasi()}

    @staticmethod
    def _alan_dosyasi():
        try:
            v = json.loads((VERI / "alanlar.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {ad: a for ad, a in v.items() if isinstance(a, dict) and isinstance(a.get("acik"), list)
                and type(a.get("panel")) is bool and type(a.get("serit")) is bool} if isinstance(v, dict) else {}

    def _alan_oku(self):
        return {"acik": [b.text() for b, _ in self.bolumler if b.isChecked()],
                "panel": not self.panel_dok.isHidden(), "serit": not self.serit_dok.isHidden()}

    def _alan_uygula(self, a):
        for b, _ in self.bolumler:
            b.setChecked(b.text() in a["acik"])
        self.panel_goster("sag", a["panel"])
        self.serit_dok.setVisible(a["serit"])

    def _alan_sec(self, ad):
        self.ayar.setValue("calisma_alani", ad)
        self._alan_uygula(self._alanlar().get(ad, self.ilk_alan))

    def _alan_menu_doldur(self):
        m, kayitli, secili = self.alan_menu, self._alan_dosyasi(), self.ayar.value("calisma_alani", "")
        m.clear()
        for ad in ("", *ALANLAR, *kayitli):
            e = m.addAction(ad or "Varsayılan", lambda ad=ad: self._alan_sec(ad))
            e.setCheckable(True)
            e.setChecked(ad == secili)
        m.addSeparator()
        m.addAction("Şu anki düzeni kaydet...", self._alan_kaydet)
        if kayitli:
            sil = m.addMenu("Sil")
            for ad in kayitli:
                sil.addAction(ad, lambda ad=ad: self._alan_sil(ad))

    def _alan_kaydet(self):
        ad, tamam = QInputDialog.getText(self, "Çalışma alanı kaydet", "Ad:")
        ad = ad.strip()
        if not tamam or not ad:
            return
        if ad in ALANLAR or ad == "Varsayılan":
            QMessageBox.information(self, "Çalışma alanı", f'"{ad}" hazır gelen bir ad. Başka bir ad seç.')
            return
        kayitli = self._alan_dosyasi()
        if ad in kayitli and QMessageBox.question(self, "Çalışma alanı", f'"{ad}" zaten var. Değiştirilsin mi?') != QMessageBox.Yes:
            return
        dosya.json_yaz(VERI / "alanlar.json", {**kayitli, ad: self._alan_oku()})
        self.ayar.setValue("calisma_alani", ad)

    def _alan_sil(self, ad):
        if QMessageBox.question(self, "Çalışma alanı", f'"{ad}" silinsin mi?') == QMessageBox.Yes:
            kayitli = self._alan_dosyasi()
            del kayitli[ad]
            dosya.json_yaz(VERI / "alanlar.json", kayitli)

    def yeniden_ac(self):
        """Tayf'ı kapatıp yeniden açar; kaydedilmemiş iş varsa önce sorulur."""
        if self.close():
            betik = [] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve())]
            os.environ.pop("QT_SCALE_FACTOR", None)  # yeni süreç kendi ayarını okusun
            QProcess.startDetached(sys.executable, betik + ([str(self.yol)] if self.yol else []))

    def _ipuclari(self):
        QMessageBox.information(self, "Kullanım ipuçları", (
            "Kaydırıcıya çift tıkla: sıfırlar\nFare tekerleği: yakınlaş / uzaklaş\n"
            "Fotoğrafa çift tıkla: %100 ile sığdır arasında geçer\nOrta tuşla sürükle: her araçta gezinir\n\n"
            "R: kırp   B: fırça   G: doğrusal degrade   D: dairesel degrade   C: renk maskesi\n"
            "O: maske alanını göster   Y: öncesini göster   V: el\n"
            "J: leke sil   W: beyaz ayarı damlalığı   Ctrl+U: otomatik ışık   Ctrl+Shift+U: otomatik beyaz ayarı\n"
            "K: öncesi ve sonrası yan yana   P: patlayan yerler   1-5: yıldız ver   0: yıldızı kaldır\n"
            "S: seçildi   X: reddedildi   U: bayrağı kaldır   6-9: renk etiketi ver, yeniden basınca kaldır\n"
            "Shift+K: iki fotoğrafı karşılaştır   F8 / F7: sol / sağ paneli gizle, göster\n"
            "Page Up / Page Down: önceki / sonraki fotoğraf   Ctrl+K: komut, modül ya da dosya ara\n"
            "Şeritte Ctrl ya da Shift ile tıkla: birkaç fotoğraf seç, sonra yapıştır ya da dışa aktar\n\n"
            "Ayarlar kendiliğinden kaydedilir. Orijinal fotoğraf değişmez."))

    def closeEvent(self, e):
        """Ana menünün çarpısı ve bütün modüllerdeki Çıkış Tayf'ı buradan kapatır. Ayzıt'ın kendi çarpısı yalnız Ayzıt'ı kapatır."""
        if self.kapandi:
            return
        if e.spontaneous():
            e.ignore()
            self.modulu_kapat(self)
            return
        if self.aktar["kalan"] > 1:
            if QMessageBox.question(self.ekrandaki(), "Dışa aktarma sürüyor", (
                    f"{self.aktar['kalan']} fotoğraf daha kaydedilecek. Kalanlar iptal edilip çıkılsın mı?\n"
                    "Şu an yazılan fotoğraf tamamlanır.")) != QMessageBox.Yes:
                e.ignore()
                return
            self._aktarmayi_durdur()
        if self.video and self.video.yaziliyor:
            if QMessageBox.question(self.ekrandaki(), "Video yazılıyor", "Dışa aktarma daha bitmedi. Yazmayı bırakıp çıkılsın mı?") != QMessageBox.Yes:
                e.ignore()
                return
        if self.guncelleme and self.guncelleme.indiriyor():
            if QMessageBox.question(self.ekrandaki(), "Güncelleme iniyor", "Yeni sürüm daha inmedi. İndirmeyi bırakıp çıkılsın mı?") != QMessageBox.Yes:
                e.ignore()
                return
        moduller = [p for p in self._moduller()[1:] if p]
        for p in moduller:
            if p.kaydedilmemis():
                self._goster(p)  # neyi kaydedeceğini görsün
                if not p.birakilabilir():
                    e.ignore()
                    return
        self.kapandi = True
        if self.guncelleme:
            self.guncelleme.bitir()
        if self.kutuphane:
            self.kutuphane.yazilani_kaydet()
        for p in moduller:
            p.belge_birak()
        if "canli" in self.__dict__:
            self.canli.bitir()
        self._durdu()
        self.buyutme_dur = True  # dakikalarca beklenmesin
        self.ayar.setValue("pencere", self.ekrandaki().saveGeometry())
        self.ayar.sync()
        for p in (self.menu, *moduller, self):
            if p:
                p.hide()
        for p in filter(None, (self.muzik, self.pdf, self.tasarim, self.video, self.cevirici)):
            p.bitir()
        for i in (self.kucuk_isci, self.ciz_isci, self.parca_isci, self.ac_isci, self.studyo_isci,
                  self.hazir_isci, self.kopya_isci, self.kars_isci, self.toplu_isci, self.coklu_isci, self.bag_isci):
            i.bosalt()
        for i in (self.kucuk_isci, self.ciz_isci, self.parca_isci, self.ac_isci, self.studyo_isci,
                  self.hazir_isci, self.kopya_isci, self.kars_isci, self.toplu_isci, self.coklu_isci, self.bag_isci, self.aktar_isci):
            i.kapat()  # süren dışa aktarma yarım kalmasın
        for p in moduller:
            if p.kurtar_isci:
                p.kurtar_isci.kapat()
        if self.kutuphane:
            self.kutuphane.kapat()
        if self.kilit:
            self.kilit.unlock()


def hata_goster(tur, deger, iz):
    """Beklenmeyen hatada PyQt5 uygulamayı kapatır; bunun yerine günlüğe yaz ve göster."""
    metin = "".join(traceback.format_exception(tur, deger, iz))
    with open(VERI / "hata.log", "a", encoding="utf-8") as f:
        f.write(metin + "\n")
    if not hata_goster.acik:  # çizim sırasında pencere açmak uygulamayı çökertir: bir sonraki turda, bir tane
        hata_goster.acik = True
        QTimer.singleShot(0, lambda: _hata_penceresi(deger))


hata_goster.acik = False


def _hata_penceresi(deger):
    QMessageBox.critical(None, "Beklenmeyen hata", f"{deger}\n\nAyrıntı: {VERI / 'hata.log'}")
    hata_goster.acik = False


def ayarlar():
    return acilis.ayarlar(VERI)


DAL_VURGU = "amber", "zumrut", "tas", "turkuaz"  # "Modül rengine uy" açıkken menu.DALLAR'ın vurguları


def tema_yukle(modul=-1):
    """Ayarlardaki temayı uygular; açık pencereler de yeniden boyanır. modul: ekrandaki modülün sırası, -1 ana menü."""
    s = ayarlar()
    ad, vurgu = s.value("tema", "obsidyen"), s.value("vurgu", "amber")
    if s.value("modul_rengi", False, bool) and modul >= 0:
        vurgu = next(v for v, (_, dal) in zip(DAL_VURGU, DALLAR) if modul in dal)
    notr = tema.NOTR[acilis.tam(s, "notr_ton", 0) == 1] if s.value("notr_tuval", True, bool) else None
    gecis.ANIMASYON = {"acik": True, "kapali": False}.get(s.value("animasyon", ""))
    menuisik.ACIK = s.value("menu_isigi", True, bool)
    arkaplan.CEKIRDEK = max(1, (os.cpu_count() or 2) // 2) if acilis.tam(s, "yapay_cekirdek", 0) else 0
    yeni = str(VERI), ad if ad in tema.TEMALAR else "obsidyen", vurgu if vurgu in tema.VURGULAR else "amber", notr
    if yeni != tema_yukle.son:
        tema_yukle.son = yeni
        tema.uygula(*yeni[1:])
        a = QApplication.instance()
        a.setStyleSheet("")  # Qt dolu biçimin üstüne yazınca her parçayı üst parçalarının sayısı kadar yeniden biçimler
        a.setStyleSheet(tema.stil(VERI))
        for w in QApplication.allWidgets():  # rengini kurulurken yazan parçalar
            if hasattr(w, "tema_degisti"):
                w.tema_degisti()
        gecis.basliklari_boya()


tema_yukle.son = None


def uygulama():
    a = acilis.qt(VERI)
    VERI.mkdir(exist_ok=True)
    dil.kur(dil.secili(ayarlar().value("dil", "")))
    tema.yazi_tiplerini_yukle(VERI)
    tema_yukle.son = None
    tema_yukle()
    a.setWindowIcon(QIcon(tema.uygulama_simgesi()))
    gecis.bicimle(a)
    return a


def kontrol():
    """exe_yap.py paketin eksiksiz olduğunu bununla sınar (pencere açılmaz, çıkış kodu 0 = sağlam)."""
    import coklu
    import eklenti
    import zeka
    import rawpy
    assert rawpy.libraw_version
    im = np.full((60, 80, 3), 90, np.uint8)
    assert islem.isle(im, {**islem.varsayilan(), "pozlama": 1.0, "kontrast": 20.0}).mean() > 0.4
    assert (dosya.susle(im, {**dosya.SUS, "filigran": "yazi", "yazi": "©", "cerceve": "1:1"}) > 150).any()
    assert coklu.hdr([im, im + 60]).dtype == np.uint16
    assert eklenti.calistir(eklenti.ORNEK.encode(), "örnek.py", im).shape == im.shape
    a = uygulama()  # referans tutulmazsa Qt hemen kapanır
    assert not a.windowIcon().isNull() and not tema.simge("el").pixmap(20, 20).isNull() and (VERI / "tik.png").exists()
    assert set(tema.HAZIR_YAZI) <= set(QFontDatabase().families())
    import sablon
    assert all(not sablon.kucuk_resim(*f()).isNull() for f in sablon.HAZIR[1].values()) and sablon.HAZIR[3]["Afiş (A3)"]()["sayfalar"]
    assert zeka.tiklanan(np.pad(im + 100, ((40, 40), (40, 40), (0, 0))), [[0.5, 0.4, True]]) is not None
    assert zeka.NESNE.exists() and zeka.buyut(im, 2).shape == (120, 160, 3)
    import canli
    import yapay
    assert len(yapay.ARACLAR) == 22 and canli.QLocalServer().listen(f"tayf-kontrol-{os.getpid()}")
    assert arkaplan.kisi_maskesi(im, "Yüz") is None and arkaplan.derinlik(im).shape == im.shape[:2]
    arkaplan.manzara_maskesi(im, "Su")
    import beste
    import motor
    import ses
    from PyQt5.QtMultimedia import QAudioDeviceInfo
    QAudioDeviceInfo.availableDevices(1)  # ses eklentisi pakette mi
    x = motor.dok(beste.bos() | {"parcalar": []}, {}, False, 1)
    import gercek
    assert all(gercek.al(ad) is not None for ad in (*gercek.CALGILAR, *gercek.DAVULLAR))  # çalgı kayıtları pakette mi
    ses.yaz(VERI / "kontrol.mp3", np.full((2, 9000), 0.1, np.float32), "MP3, 192 kbit/sn")
    assert ses.oku(VERI / "kontrol.mp3").shape[1] > 8000 and x.dtype == np.float32
    (VERI / "kontrol.mp3").unlink()
    import time
    import seshizmet
    s = seshizmet.SesMotoru()
    s.ac()
    s.yukle(beste.bos(), False, 1, {})
    son = time.monotonic() + 20
    while s.tepeler()[0] is None and time.monotonic() < son:
        time.sleep(0.05)
    assert s.surec and s.surec.poll() is None  # ses motoru ayrı işlemde açılıyor
    s.kapat()
    import pdf
    b = pdf.yaz([pdf.Sayfa(None, 0, *pdf.A4, ekler=(pdf.yazi_olc(pdf.ek("yazi", 60, 60, metin="Tayf", font="Poppins", punto=20, kalin=False, italik=False,
                                                                 renk="#000000", hiza="sol", genis=0)),))])
    assert "Tayf" in pdf.Kaynak(b).harfler(0)[0]  # PDFium kitaplığı pakette
    assert arkaplan.konu_maskesi(im) is None  # model ve onnxruntime pakette, Qt'den sonra da yükleniyor


if __name__ == "__main__":
    if "--kontrol" in sys.argv:
        kontrol()
        sys.exit(0)
    if "--mcp" in sys.argv:
        import yapay
        sys.exit(yapay.calistir(sys.argv[sys.argv.index("--mcp") + 1:]))
    guncelleme = None
    if any(x.startswith("--guncelle") for x in sys.argv):
        import guncelle
        guncelleme = guncelle.acilis(sys.argv)
    a = uygulama()
    modul = acilis.modul_secimi()
    sys.excepthook = hata_goster
    acilis.ilerle(0.85)
    p = Pencere()
    if modul is not None:
        p.menu_goster()
        p.bolume_git(modul)
    elif len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        p.dosya_ac(Path(sys.argv[1]).resolve())  # neyle çalışacağı belli: menü sorulmaz
    else:
        p.menu_goster()
        if p.ayar.value("baslangic") == "son":
            son = acilis.tam(p.ayar, "son_modul", -1)
            if 0 <= son < len(MODULLER):
                p.bolume_git(son)
        if p.ayar.value("yenilik_goruldu") != YENILIK:
            if p.ayar.value("egitim_goruldu") and p.ayar.value("yenilik_haber", True, bool):  # ilk kez açan için her şey yeni
                p.menu.ipucu = "Yeni özellikler geldi: Eğitim düğmesinden Yenilikler turu'nu aç."
            p.ayar.setValue("yenilik_goruldu", YENILIK)
    acilis.bitir()
    p.tepsi.dinle(VERI)
    p.simge_halkasi()
    if guncelleme:
        QTimer.singleShot(0, lambda: p.guncelleme_sonucu(guncelleme))
    p.kurtarma_baslat()
    p.isin()
    sys.exit(a.exec_())
