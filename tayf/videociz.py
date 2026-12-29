# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz: video penceresi. Hesabı video.py'dedir."""
import json
import threading
import time
import zlib
from pathlib import Path

from PyQt5.QtCore import QElapsedTimer, QPointF, QSettings, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDockWidget, QFileDialog, QFontComboBox, QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QShortcut,
                             QScrollBar, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

import cv2
import numpy as np

import dil
import anahtar
import dosya
import islem
import ses
import tema
import video
import videodizi
import videodosya
import videoefekt
import videoesit
import videogrup
import videohafif
import videokamera
import videokaynak
import videomaske
import videomuzik
import videopencere
import videosabit
import videosahne
import videoses
import videoyazi
from katman import Studyo
from motor import Calar
from parcalar import AnaPencere, Egri, Histogram, Isci, Kaydirici, RenkTekeri, kart
from pencereler import RenkDugmesi
from muzikses import Mikrofon
from ses import HIZ
from videocizgi import Cizgi, Ekran, IkinciEkran, KareIsci, elmas, kucukler, qresim, sure_yazi, tepeler

GECMIS_COK = 200
YER = {"x": (lambda v: (v - 0.5) * 100, lambda v: v / 100 + 0.5), "boyut": (lambda v: v * 100, lambda v: v / 100), "aci": (lambda v: v, float), "opak": (lambda v: 100 - v * 100, lambda v: 1 - v / 100)}  # ayardan kaydırıcıya ve geri
YER["y"] = YER["x"]
MASKE = {"maske_x": YER["x"], "maske_y": YER["x"], "maske_en": YER["boyut"], "maske_boy": YER["boyut"], "maske_aci": YER["aci"], "maske_yumusak": (lambda v: v, int)}
BUYUK = 1920, 1080  # ikinci ekranda duran görüntünün kutusu
ONIZLEME = 960, 540  # önizleme en çok bu kutuya sığan boyda hazırlanır; akıcı kalması için


def paketle(p):
    """Projenin geçmişte duran hâli. Sıkıştırılır: 300 klipli projede 200 adım 48 MB yerine 1 MB tutar."""
    return zlib.compress(json.dumps(p).encode(), 1)


def paketi_ac(m):
    return json.loads(zlib.decompress(m))


class VideoAktar(QDialog):
    """Dışa aktarmanın türü, boyu ve bölümü."""

    def __init__(self, ebeveyn, p):
        super().__init__(ebeveyn)
        self.p, self.ara = p, video.aralik(p)
        self.setWindowTitle("Dışa aktar")
        self.setMinimumWidth(420)
        d, self.f = QVBoxLayout(self), QFormLayout()
        self.tur, self.boy, self.gif_boy, self.gif_hiz, self.ses = (QComboBox() for _ in range(5))
        for a, (ad, _) in video.AKTARMALAR.items():
            self.tur.addItem(ad, a)
        for kutu, L in ((self.boy, video.BOYLAR), (self.gif_boy, video.GIF_BOYLARI)):
            for ad, kisa in L.items():
                if kisa is None or kisa < min(p["en"], p["boy"]):
                    kutu.addItem("{} ({} × {})".format(ad, *video.cikti_boyu(p, kisa)), kisa)
        if not self.gif_boy.count():
            self.gif_boy.addItem("Özgün boy", None)
        for v in (15, 10, 25):
            self.gif_hiz.addItem(f"Saniyede {v} kare", v)
        self.ses.addItems(video.SES_BICIMLERI)
        self.yalniz = QCheckBox("Yalnız işaretlediğim bölüm")
        self.yalniz.setChecked(bool(self.ara))
        self.yalniz.setEnabled(bool(self.ara))
        self.yalniz.setToolTip("Zaman çizgisinde I bölümün başını, O sonunu işaretler")
        self.bilgi = QLabel(objectName="ipucu")
        self.bilgi.setWordWrap(True)
        for ad, o in (("Tür", self.tur), ("Boy", self.boy), ("Boy", self.gif_boy), ("Hız", self.gif_hiz), ("Biçim", self.ses), ("", self.yalniz)):
            self.f.addRow(ad, o)
            if o is not self.yalniz:
                o.currentIndexChanged.connect(self._goster)
        self.yalniz.toggled.connect(self._goster)
        d.addLayout(self.f)
        d.addWidget(self.bilgi)
        s, tamam, vazgec = QHBoxLayout(), QPushButton("Yer seç...", objectName="ana"), QPushButton("Vazgeç")
        tamam.setDefault(True)
        vazgec.setAutoDefault(False)
        tamam.clicked.connect(self.accept)
        vazgec.clicked.connect(self.reject)
        s.addStretch(1)
        s.addWidget(vazgec)
        s.addWidget(tamam)
        d.addLayout(s)
        self._goster()

    def secim(self):
        """video.yaz'a verilecek ayarlar."""
        tur = self.tur.currentData()
        return {"tur": tur, "kisa": (self.gif_boy if tur == "gif" else self.boy).currentData(), "fps": self.gif_hiz.currentData(), "bicim": self.ses.currentText(), "ara": self.ara if self.yalniz.isChecked() else None}

    def uzanti(self):
        return video.AKTARMALAR[self.tur.currentData()][1] or video.SES_BICIMLERI[self.ses.currentText()][0]

    def _goster(self, _=None):
        x = self.secim()
        tur, fps = x["tur"], self.p["fps"]
        for o, var in ((self.boy, tur in ("mp4", "hevc", "png")), (self.gif_boy, tur == "gif"), (self.gif_hiz, tur == "gif"), (self.ses, tur == "ses")):
            o.setVisible(var)
            self.f.labelForField(o).setVisible(var)
        a, b = x["ara"] or (0, video.toplam(self.p))
        sure = (b - a) / fps
        bit = video.bit_hizi(*video.cikti_boyu(self.p, x["kisa"]), fps) * (video.HEVC_ORANI if tur == "hevc" else 1) + 192_000
        mb = max(1, round(bit * sure / 8e6))
        self.bilgi.setText({"mp4": f"Saniyede {fps:g} kare, {sure_yazi(b - a, fps)}. Yaklaşık {mb} MB.",
                            "hevc": f"Saniyede {fps:g} kare, {sure_yazi(b - a, fps)}. Yaklaşık {mb} MB. Eski telefon ve bilgisayarlar açamayabilir.",
                            "gif": "GIF 256 renk taşır ve çok yer tutar; birkaç saniyelik bölümler için uygundur." if sure * x["fps"] <= video.GIF_EN_COK else f"Bu bölüm GIF için uzun. En çok {video.GIF_EN_COK / x['fps']:.0f} saniye olabilir; I ve O tuşlarıyla kısa bir bölüm işaretle.",
                            "png": f"{b - a} resim, seçtiğin adla açılan yeni bir klasöre yazılır; ses yazılmaz.",
                            "ses": f"Videonun, müziklerin ve seslendirmenin karışımı, {sure_yazi(b - a, fps)}."}[tur])


def bolum(d, baslik, acik=True):
    """Başlığına tıklayınca açılıp kapanan kart. İçinin düzenini döndürür; kartın kendisi .kart'tadır."""
    ok, ic = QToolButton(autoRaise=True), QWidget(objectName="bosluk")
    ok.setFixedSize(24, 20)
    ok.setIconSize(QSize(14, 14))
    ok.setStyleSheet("padding: 0px")
    ok.setAccessibleName(f"{baslik}: aç ya da kapat")
    k = kart(d, baslik, ok)
    k.addWidget(ic)
    s = QVBoxLayout(ic)
    s.setContentsMargins(0, 0, 0, 0)
    s.setSpacing(5)
    s.kart, s.cevrildi = k.parentWidget(), lambda: None  # cevrildi: açılıp kapanınca çağrılır

    def cevir(_=None):
        ic.setVisible(ic.isHidden())
        s.cevrildi()
        ok.setIcon(tema.simge("kapali" if ic.isHidden() else "acik", tema.YAZI2))
    ok.clicked.connect(cevir)
    s.kart.baslik.mousePressEvent = cevir
    s.kart.baslik.setCursor(Qt.PointingHandCursor)
    ic.setVisible(not acik)
    ic.setVisible(False) if acik else None
    cevir()
    return s


class ElmasDugmesi(QToolButton):
    """Ayarın anahtar düğmesi: dolu, çubuğun durduğu karede anahtar var; içi boş renkli, ayar zamanla değişiyor."""

    def __init__(self, ad):
        super().__init__()
        self.hal = 0  # 0 yok, 1 başka karede var, 2 burada var
        self.setFixedSize(20, 22)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(f"{ad}: anahtar kare")

    def goster(self, hal):
        self.hal = hal
        self.setToolTip(("Bu karedeki değeri tutan bir anahtar koy. İki anahtar arasında değer kendiliğinden değişir.", "Buraya da anahtar koy", "Buradaki anahtarı kaldır")[hal])
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        elmas(c, 10, 11, 5.5, self.hal == 2)
        if self.hal == 1 or self.underMouse() or self.hasFocus():
            c.setPen(QPen(QColor(tema.VURGU), 1.6))
            c.setBrush(Qt.NoBrush)
            c.drawPolygon(QPolygonF([QPointF(10, 5.5), QPointF(15.5, 11), QPointF(10, 16.5), QPointF(4.5, 11)]))


class Anahtarlar(QWidget):
    """Seçili öğenin anahtarları arasında gezme, geçiş biçimi ve hepsini silme. Anahtar yokken görünmez."""

    def __init__(self, P, adlar):
        super().__init__()
        self.adlar = adlar
        d = QHBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(4)
        self.once, self.sonra, self.sil = (QToolButton(autoRaise=True) for _ in range(3))
        self.gecis = QComboBox()
        self.gecis.setAccessibleName("Anahtardan sonraki değişim")
        self.gecis.setToolTip("Buradaki anahtardan sonrakine nasıl geçilsin")
        for a, ad in anahtar.GECISLER.items():
            self.gecis.addItem(ad, a)
        for o, r, ad, f in ((self.once, "sola_ok", "Önceki anahtar", lambda: P.anahtara(-1, adlar)), (self.sonra, "saga_ok", "Sonraki anahtar", lambda: P.anahtara(1, adlar)), (self.sil, "sil", "Bütün anahtarları kaldır", lambda: P.anahtarlari_sil(adlar))):
            o.setIcon(tema.simge(r))
            o.setToolTip(ad)
            o.setAccessibleName(ad)
            o.clicked.connect(f)
        self.gecis.activated.connect(lambda _: P.anahtar_gecisi(self.gecis.currentData(), adlar))
        for o in (self.once, self.sonra):
            d.addWidget(o)
        d.addWidget(self.gecis, 1)
        d.addWidget(self.sil)

    def goster(self, o, t):
        L, bizim = anahtar.anlar(o, self.adlar), {ad: x for ad, x in o["anahtar"].items() if ad in self.adlar}
        self.setVisible(bool(bizim))
        self.once.setEnabled(any(n < t for n in L))
        self.sonra.setEnabled(any(n > t for n in L))
        burada = [a[2] for x in bizim.values() for a in x if round(a[0]) == t]
        self.gecis.setEnabled(bool(burada))
        if burada:
            self.gecis.setCurrentIndex(self.gecis.findData(burada[0]))


SUZGECLER = {"": "Hepsi", "video": "Videolar", "resim": "Fotoğraflar", "muzik": "Sesler", "dizi": "Gruplar", "bos": "Kullanılmayanlar"}


class VideoPenceresi(AnaPencere):
    AD, BOLUM = "Tepegöz", 9
    VERI = kurtarma = uygulamayi_kapat = None
    bolume_git = pyqtSignal(int)
    resim_gonderildi = pyqtSignal(str, QImage, str)
    ilerledi = pyqtSignal(float)
    uzun_ilerledi = pyqtSignal(str, float)
    GONDER = (("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"), ("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"), ("Ülgen'deki işe, yeni katman olarak", "katman", "yeni"),
              ("Umay'daki tasarıma", "tasarim", "tasarim"), ("Ulukayın'daki sayfaya", "sayfa", "sayfa"), ("Akana'daki tahtaya", "tahta", "tahta"))
    _dene, closeEvent, belgeyi_kapat, kurtarma_sil = Studyo._dene, Studyo.closeEvent, Studyo.belgeyi_kapat, Studyo.kurtarma_sil

    pano = None  # kopyalanan öğeler; açık projeler arasında ortak

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.AD)
        self.setMinimumSize(1080, 620)
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.p, self.ad, self.proje = video.bos(), "Yeni video", None
        self.gecmis, self.sira, self.kayitli, self.kurtarilan = [paketle(self.p)], 0, None, None
        self.kayitli = self.gecmis[0]
        self.kucukler, self.tepeler, self.bozuk, self.hizlananlar = {}, {}, {}, set()
        self.mikrofon, self.kaydeden, self.k_calma = Mikrofon, None, None  # denemede sahtesi konur  # yol -> ...
        self.kare, self.caliyor, self.secili, self.bekleyen = 0, False, None, 0
        self.kok, self.grup_yolu, self.grup_adi = self.p, [], None  # bütün proje; içinde durulan grupların (klip numarası, dışarıdaki kare) yolu; en içtekinin medya adı
        self.aktarmalar = []  # yazılan ve sırada bekleyen dosyalar: (yol, durduran)
        self.kaynak = None  # açık kaynak penceresi
        self.hafif_ac, self.hafifler = True, set()  # kopyası hazırlanan ya da hazır videolar
        self.elmaslar = []  # (düğme, ayarları)
        self.e_gonderler, self.kurtar_isci, self.tutulan = {}, None, None
        self.cizilen, self.maske_tut, self.izlenen = None, None, None  # kalemle çizilen noktalar; sürüklenen maske; süren izlemeyi durduran
        self.olculen, self.kapaniyor = None, threading.Event()  # titremesi ölçülen parça
        if self.kurtarma:
            self.kurtar_isci = Isci(self, True)
            self.kurtar_isci.hata.connect(lambda _, m: self.statusBar().showMessage(f"Ara kayıt yazılamadı: {m}", 8000))
            self._kurtarma_saati()
        self.depo, self.calinan, self.calar = video.SesDeposu(), video.Calinan(), None
        self.calinan.sesler = self.depo.sesler
        self.kare_isci = KareIsci(self)
        self.kare_isci.hazir.connect(self._kare_geldi)
        self.isci, self.ses_isci, self.aktar_isci, self.hafif_isci = (Isci(self, False) for _ in range(4))  # açma ve küçük resimler, ses çözme, dışa aktarma, hafif kopyalar
        self.isci.bitti.connect(self._is_bitti)
        self.isci.hata.connect(self._is_olmadi)
        self.ses_isci.bitti.connect(self._ses_geldi)
        self.ses_isci.hata.connect(self._ses_olmadi)
        self.aktar_isci.bitti.connect(self._aktarildi)
        self.aktar_isci.hata.connect(self._aktarilamadi)
        self.ilerledi.connect(self._ilerleme)
        self.hafif_isci.bitti.connect(self._hafif_geldi)
        self.hafif_isci.hata.connect(lambda yol, m: self.statusBar().showMessage(f"{Path(yol).name} için hafif kopya hazırlanamadı, özgünü kullanılıyor: {m}", 8000))
        self.acilamayan = []
        self.saat = QElapsedTimer()  # ses hiç açılamazsa görüntü bununla ilerler
        self.ekran_t = QTimer(self, interval=8, timeout=self._yurut)
        self.ekran_t.setTimerType(Qt.PreciseTimer)
        self.ses_t = QTimer(self, singleShot=True, interval=500, timeout=self.adim)  # kaydırıcı çekilirken geçmiş dolmasın
        self._orta_kur()
        self._sol_kur()
        self._sag_kur()
        self._menu_kur()
        self.durum = QLabel()
        self.durum.setContentsMargins(8, 2, 8, 4)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.durum)
        self.uzun, self.uzun_d = None, QPushButton("Durdur")  # süren uzun işi durduran
        self.uzun_d.clicked.connect(lambda: self.uzun and self.uzun.set())
        self.uzun_d.hide()
        self.statusBar().addPermanentWidget(self.uzun_d)
        self.uzun_ilerledi.connect(lambda ad, o: self.uzun and self.statusBar().showMessage(f"{ad}: %{o * 100:.0f}"))
        self._goster()

    # ================= kurulum =================

    def _orta_kur(self):
        orta = QWidget()
        d = QVBoxLayout(orta)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        self.ekran, self.cizgi = Ekran(), Cizgi(self)
        self.bos_ekran = self._bos_ekran(self.ekran, "Videolarını buraya sürükle", "Fotoğraf da olur. Art arda dizilir, tek video olarak kaydedersin.", (("Video ekle", "yeni", self.ekle_sor), ("Proje aç", "klasor", self.ac_sor)))
        d.addWidget(self.ekran, 1)
        self.cal_serit = QWidget()
        s = QHBoxLayout(self.cal_serit)
        s.setContentsMargins(10, 6, 10, 6)
        s.setSpacing(4)
        self.zaman = QLabel(objectName="lcd")
        self.zaman.setMinimumWidth(110)
        self.zaman.setFixedHeight(26)
        self.zaman.setAlignment(Qt.AlignCenter)
        self.zaman.setToolTip("Dakika : saniye : kare")
        self.sure = QLabel(objectName="altbaslik")
        s.addWidget(self.zaman)
        s.addWidget(self.sure)
        self.kes_yeri = QHBoxLayout()
        self.kes_yeri.setSpacing(4)
        s.addSpacing(10)
        s.addLayout(self.kes_yeri)
        s.addStretch(1)
        self.cal_yeri = QHBoxLayout()
        self.cal_yeri.setSpacing(4)
        s.addLayout(self.cal_yeri)
        s.addStretch(1)
        self.yakin_yeri = QHBoxLayout()
        self.yakin_yeri.setSpacing(4)
        s.addLayout(self.yakin_yeri)
        d.addWidget(self.cal_serit)
        self.grup_serit = QWidget()
        s = QHBoxLayout(self.grup_serit)
        s.setContentsMargins(10, 0, 10, 6)
        self.grup_don, self.grup_yazi = QPushButton(tema.simge("sola_ok"), " Dışarı çık"), QLabel()
        self.grup_don.clicked.connect(self.gruptan_cik)
        s.addWidget(self.grup_don)
        s.addWidget(self.grup_yazi, 1)
        self.grup_serit.hide()
        d.addWidget(self.grup_serit)
        d.addWidget(self.cizgi)
        self.kay = QScrollBar(Qt.Horizontal)
        self.kay.valueChanged.connect(lambda v: self.cizgi.kaydir(v / 10) if abs(v / 10 - self.cizgi.sol) > 0.06 else None)
        d.addWidget(self.kay)
        self.setCentralWidget(orta)
        self.ekran.basildi.connect(self._ekrana_basildi)
        self.ekran.suruklendi.connect(self._ekranda_surukle)
        self.ekran.birakildi.connect(self._ekran_birakildi)
        self.ekran.cift.connect(lambda: self.y_metin.setFocus() if self.yazi() else None)
        self.cizgi.git.connect(self.git)
        self.cizgi.secildi.connect(self.sec)
        self.cizgi.tasindi.connect(self._tasindi)
        self.cizgi.kirpiliyor.connect(self._kirpiliyor)
        self.cizgi.kirpildi.connect(self.klip_kisalt)
        self.cizgi.anahtar_tasindi.connect(self._anahtar_tasindi)
        self.cizgi.cift.connect(self.gruba_gir)
        self.cizgi.eklendi.connect(self.secime_kat)
        self.cizgi.sinir_kaydi.connect(lambda no, fark: (video.sinir_kaydir(self.p, no, fark), self.adim()))
        self.cizgi.icerik_kaydi.connect(lambda no, fark: (video.icerik_kaydir(self.p, no, fark), self.adim()))
        self.cizgi.kaydi.connect(self._kaydirma_goster)
        self.cizgi.menu_istendi.connect(lambda yer: self.klip_menu.exec_(yer))

    def _sol_kur(self):
        kap = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 8, 8, 8)
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(72, 44))
        self.liste.setToolTip("Çift tıkla: zaman çizgisinin sonuna ekle")
        self.liste.setAccessibleName("Videoların")
        self.liste.itemDoubleClicked.connect(lambda o: self.klip_koy(o.data(Qt.UserRole)))
        self.ekle_d = QPushButton(tema.simge("yeni"), " Video ekle")
        self.ekle_d.clicked.connect(self.ekle_sor)
        self.liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._liste_menusu)
        self.liste.itemSelectionChanged.connect(lambda: self.parca_d.setEnabled(self._secilen_dosya() is not None))
        self.ara, self.suz = QLineEdit(placeholderText="Ad ya da etiket ara", clearButtonEnabled=True), QComboBox()
        self.suz.setAccessibleName("Listede neler görünsün")
        for a, ad in SUZGECLER.items():
            self.suz.addItem(ad, a)
        self.ara.textChanged.connect(lambda _: self._listeyi_suz())
        self.suz.currentIndexChanged.connect(lambda _: self._listeyi_suz())
        self.parca_d = QPushButton("Parça seç...", toolTip="Seçili videoyu ayrı pencerede izle, istediğin yerini araya ekle ya da alttakinin üzerine yaz")
        self.parca_d.setEnabled(False)
        self.parca_d.clicked.connect(lambda: self.kaynak_ac(self._secilen_dosya()))
        self.suz_yeri = QWidget(objectName="bosluk")
        s = QVBoxLayout(self.suz_yeri)
        s.setContentsMargins(0, 0, 0, 0)
        s.addWidget(self.ara)
        s.addWidget(self.suz)
        k = kart(d, "Videoların")
        k.addWidget(self.suz_yeri)
        k.addWidget(self.liste, 1)
        s = QHBoxLayout()
        s.addWidget(self.ekle_d)
        s.addWidget(self.parca_d)
        k.addLayout(s)
        k = kart(d, "Kameralar")
        self.kamera_kart, self.kamera_yer, self.kamera_dugmeler = k.parentWidget(), QGridLayout(), []
        self.kamera_yer.setSpacing(6)
        k.addLayout(self.kamera_yer)
        self.kamera_ince = Kaydirici("Eşlemeyi düzelt", -30, 30, 1, 0, arac=True, birim=dil.c(" kare", "video"))
        self.kamera_ince.setToolTip("Görünen kameranın görüntüsü sesten birkaç kare ilerideyse ya da gerideyse kaydır")
        self.kamera_ince.degisti.connect(self._kamera_duzelt)
        k.addWidget(self.kamera_ince)
        o = QLabel("Oynatırken 1, 2, 3... tuşlarına bas ya da resme tıkla: o andan sonra o kamera görünür.", objectName="ipucu")
        o.setWordWrap(True)
        k.addWidget(o)
        self.kamera_kart.hide()
        dok = QDockWidget("Videolar", self)
        dok.setTitleBarWidget(QWidget())
        dok.setFeatures(QDockWidget.NoDockWidgetFeatures)
        kap.setMinimumWidth(230)
        dok.setWidget(kap)
        self.addDockWidget(Qt.LeftDockWidgetArea, dok)

    def _sag_kur(self):
        self.panel = QWidget()
        d = QVBoxLayout(self.panel)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(8)
        k = kart(d, "Klip")
        self.klip_kart = k.parentWidget()
        self.klip_ad, self.klip_bilgi = QLabel(), QLabel(objectName="ipucu")
        self.klip_ad.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.klip_bilgi.setWordWrap(True)
        self.ses_k = Kaydirici("Ses", 0, 200, 1, 100, arac=True, birim="%")
        self.ses_k.degisti.connect(self._ses_yaz)
        self.hiz_k = Kaydirici("Hız", 25, 400, 5, 100, arac=True, birim="%")
        self.hiz_k.degisti.connect(self._hiz_yaz)
        self.gir_k, self.cik_k = (Kaydirici(ad, 0, 50, 1, 0, arac=True, birim=" sn", bolen=10) for ad in ("Ses açılarak", "Ses kısılarak"))
        self.gir_k.degisti.connect(lambda v: self._klip_yaz(ses_gir=v / 10))
        self.cik_k.degisti.connect(lambda v: self._klip_yaz(ses_cik=v / 10))
        self.once_k, self.sonra_k = (Kaydirici(ad, -50, 50, 1, 0, arac=True, birim=" sn", bolen=10) for ad in ("Ses önce başlasın", "Ses sonra bitsin"))
        self.once_k.setToolTip("Klibin sesi, görüntüsünden bu kadar önce, bir önceki klibin üstünde duyulmaya başlar. Klibin videosunda başından önce ses varsa işler.")
        self.sonra_k.setToolTip("Klibin sesi, görüntüsü bittikten sonra bu kadar daha sürer")
        self.once_k.degisti.connect(lambda v: self._klip_yaz(ses_once=v / 10))
        self.sonra_k.degisti.connect(lambda v: self._klip_yaz(ses_sonra=v / 10))
        self.ses_anahtarlar, self.ses_satir = Anahtarlar(self, ("ses",)), self._elmasli(self.ses_k, "Ses", ("ses",))
        self.hiz_satiri = self._elmasli(self.hiz_k, "Hız", ("hiz",))
        self.hiz_anahtarlar = Anahtarlar(self, ("hiz",))
        self.ters_k = QCheckBox("Geriye oynat")
        self.ters_k.clicked.connect(lambda v: self._klip_yaz(True, ters=v))
        self.akis_k = QCheckBox("Ara kareleri üret")
        self.akis_k.setToolTip("Ağır çekimde takılma olmasın: iki kare arasındaki hareket hesaplanıp yeni kareler çizilir. Kaydetmesi uzun sürer; çok hızlı ya da karışık harekette bozulma görülebilir.")
        self.akis_k.clicked.connect(lambda v: self._klip_yaz(True, akis=v))
        for o in (self.klip_ad, self.klip_bilgi, self.hiz_satiri, self.hiz_anahtarlar, self.ters_k, self.akis_k, self.ses_satir, self.ses_anahtarlar, self.gir_k, self.cik_k, self.once_k, self.sonra_k):
            k.addWidget(o)
        self._klip_kartlari(d)
        self._yazi_karti(d)
        self._muzik_karti(d)
        self._ses_karti(d)
        k = bolum(d, "Renk göstergesi", False)
        self.gosterge_tur, self.gosterge, self.dalga = QComboBox(), Histogram(), QLabel()
        self.gosterge_tur.setAccessibleName("Gösterge")
        self.gosterge_tur.addItems(["Dalga: soldan sağa parlaklık", "Histogram: ışık dağılımı", "Vektör: renk dağılımı"])
        self.gosterge_tur.activated.connect(lambda _: self._gosterge_goster())
        self.dalga.setFixedHeight(130)
        self.dalga.setScaledContents(True)
        self.dalga.setMinimumWidth(60)
        for o in (self.gosterge_tur, self.dalga, self.gosterge):
            k.addWidget(o)
        self.gosterge_kart = k
        k.cevrildi = self._gosterge_goster
        k = kart(d, "Video")
        self.proje_bilgi = QLabel(objectName="ipucu")
        self.proje_bilgi.setWordWrap(True)
        self.oran_k, self.karart_k = QComboBox(), QCheckBox("Sonunda kararsın")
        self.oran_k.setAccessibleName("Videonun oranı")
        for a, (ad, _) in video.ORANLAR.items():
            self.oran_k.addItem(ad, a)
        self.oran_k.activated.connect(lambda _: self._oran_yaz(self.oran_k.currentData()))
        self.karart_k.clicked.connect(self._karart_yaz)
        k.addWidget(self.oran_k)
        k.addWidget(self.karart_k)
        self.karisim_k = {}
        for a, ad in (("video", "Videoların sesi"), ("muzik", "Müziğin sesi"), ("soz", "Seslendirmenin sesi")):
            o = self.karisim_k[a] = Kaydirici(ad, 0, 200, 1, 100, arac=True, birim="%")
            o.degisti.connect(lambda v, a=a: self._karisim_yaz(a, v))
            k.addWidget(o)
        self.duzey_d = QPushButton("Ses yüksekliğini ölç...")
        self.duzey_d.setToolTip("Bütün videonun sesini ölçer; istersen yayınlanacağı yerin düzeyine getirir")
        self.duzey_d.clicked.connect(self.ses_olc)
        k.addWidget(self.duzey_d)
        k.addWidget(self.proje_bilgi)
        d.addStretch(1)
        self.panel.setMinimumWidth(290)
        alan = QScrollArea(widgetResizable=True)
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setMinimumWidth(306)
        alan.setWidget(self.panel)
        dok = QDockWidget("Özellikler", self)
        dok.setTitleBarWidget(QWidget())
        dok.setFeatures(QDockWidget.NoDockWidgetFeatures)
        dok.setWidget(alan)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)

    def _muzik_karti(self, d):
        k = kart(d, "Müzik")
        self.muzik_kart = k.parentWidget()
        self.m_ad, self.m_bilgi = QLabel(), QLabel(objectName="ipucu")
        self.m_ad.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.m_ses = Kaydirici("Ses", 0, 200, 1, 100, arac=True, birim="%")
        self.m_ses.degisti.connect(lambda v: self._muzik_yaz(ses=v / 100))
        self.m_gir, self.m_cik = (Kaydirici(ad, 0, 100, 1, 0, arac=True, birim=" sn", bolen=10) for ad in ("Açılarak başlasın", "Kısılarak bitsin"))
        self.m_gir.degisti.connect(lambda v: self._muzik_yaz(ses_gir=v / 10))
        self.m_cik.degisti.connect(lambda v: self._muzik_yaz(ses_cik=v / 10))
        self.m_kis = QCheckBox("Konuşma varken kısılsın")
        self.m_kis.setToolTip("Videolarda ya da seslendirmede ses varken bu müzik kendiliğinden kısılır")
        self.m_soz = QCheckBox("Bu bir seslendirme")
        self.m_soz.setToolTip("Sesi, Video bölümündeki \"Seslendirmenin sesi\" ile ayarlanır; konuşurken müzikler kısılabilir")
        self.m_soz.clicked.connect(self._soz_yaz)
        self.m_kis.clicked.connect(lambda v: self._muzik_yaz(kis=v))
        self.m_uydur = QPushButton("Videonun süresine uydur")
        self.m_uydur.setToolTip("Şarkının benzer yerleri arasından atlayarak ya da geri dönerek onu kısaltır ya da uzatır; şarkı kendi sonuyla biter. Sonuç yeni bir ses dosyasıdır, asıl şarkı değişmez.")
        self.m_uydur.clicked.connect(self.muzik_uydur)
        self.m_anahtarlar = Anahtarlar(self, ("ses",))
        for o in (self.m_ad, self.m_bilgi, self._elmasli(self.m_ses, "Ses", ("ses",)), self.m_anahtarlar, self.m_gir, self.m_cik, self.m_soz, self.m_kis, self.m_uydur):
            k.addWidget(o)

    def _soz_yaz(self, v):
        s = self.muzik()
        s.pop("soz", None)
        if v:
            s["soz"] = True
        self.adim()

    def muzik_uydur(self):
        """Seçili müziği başladığı yerden videonun sonuna dek sürecek hâle getirir."""
        self.dur()
        self.adim()
        m, fps = self.muzik(), self.p["fps"]
        no, yol, bas, hedef = m["no"], m["yol"], m["bas"], (video.toplam(self.p) - m["yer"]) / fps
        if hedef < 5:
            self.statusBar().showMessage("Müziğin başladığı yerden sonra en az 5 saniye video olmalı.", 6000)
            return
        yeni = dosya.bos_ad(self._klasor() / f"{Path(yol).stem} ({round(hedef) // 60}.{round(hedef) % 60:02d}).wav")

        def is_(dur, ilerle):
            s = self.depo.coz(yol)[int(bas * HIZ):]
            L = videomuzik.uydur(s, hedef, dur, ilerle)
            if L is None:
                return None
            if len(L) > 1:
                ses.yaz(yeni, videomuzik.birlestir(s, L), "WAV, 16 bit")
            return L

        def bitince(L):
            x = video.oge_bul(self.p, no)
            if not x or x[1]["yol"] != yol:
                return
            if len(L) < 2:
                self.statusBar().showMessage("Bu müzik zaten uyuyor ya da içinde birleştirilebilecek benzer yerler yok.", 8000)
                return
            self.p["medya"][str(yeni)] = b = self.depo.bilgi(yeni)
            self._hazirla(str(yeni), b)
            m, kalan = x[1], video.toplam(self.p) - x[1]["yer"]
            m.update(yol=str(yeni), bas=0.0, kare=max(1, min(kalan, int(b["sure"] * fps))))
            if b["sure"] * fps > kalan + 2:
                m["ses_cik"] = max(1.0, m["ses_cik"])
            self.adim()
            fark = kalan / fps - b["sure"]
            self.statusBar().showMessage(f"Müzik {sure_yazi(m['kare'], fps)} oldu" + (f", videodan {fark:.0f} saniye önce bitiyor" if fark >= 1 else "") + f". {yeni.name} olarak {yeni.parent} klasörüne yazıldı.", 12000)
        self._uzun_is("Müzik uyduruluyor", is_, bitince)

    def _ses_karti(self, d):
        """Seçili klibin ya da müziğin ses ayarları."""
        k = bolum(d, "Ses ayarları", False)
        self.ses_kart = k.kart
        self.fx_hazir = QComboBox()
        self.fx_hazir.setAccessibleName("Hazır ses ayarı")
        self.fx_hazir.addItems(["Hazır ayar seç...", *videoses.HAZIR])
        self.fx_hazir.activated[str].connect(lambda ad: ad in videoses.HAZIR and self._fx_yaz(True, dict(videoses.HAZIR[ad])))
        k.addWidget(self.fx_hazir)
        self.fx_kaydiricilari = {}
        for ad, (yazi, az, cok) in videoses.AYARLAR.items():
            if cok > 1:
                o = self.fx_kaydiricilari[ad] = Kaydirici(yazi, az, cok, 1, 0, birim=" dB" if az else "%")
                o.degisti.connect(lambda v, a=ad: self._fx_yaz(False, {**self._oge()["ses_fx"], a: int(v)}))
                k.addWidget(o)
        self.fx_esitle = QCheckBox(videoses.AYARLAR["esitle"][0])
        self.fx_esitle.setToolTip("Sessiz çekimi yükseltir, bağıranı kısar; bütün klipler aynı yükseklikte duyulur")
        self.fx_esitle.clicked.connect(lambda v: self._fx_yaz(True, {**self._oge()["ses_fx"], "esitle": int(v)}))
        self.fx_ipucu = QLabel("Değişiklik arka planda hazırlanır, uzun seste birkaç saniye sonra duyulur.", objectName="ipucu")
        self.fx_ipucu.setWordWrap(True)
        k.addWidget(self.fx_esitle)
        k.addWidget(self.fx_ipucu)

    def _fx_yaz(self, bitti, fx):
        k = self._oge()
        k["ses_fx"] = {a: v for a, v in fx.items() if v}
        self._fx_goster(k)
        if bitti:
            self.adim()
        else:
            self._canli()

    def _fx_goster(self, k):
        for ad, o in self.fx_kaydiricilari.items():
            o.yaz(k["ses_fx"].get(ad, 0))
        self.fx_esitle.setChecked(bool(k["ses_fx"].get("esitle")))
        self.fx_hazir.setCurrentIndex(0)

    def _klip_kartlari(self, d):
        """Seçili klibin geçişi, görüntüsü ve rengi."""
        def kutu(L, ad, yazi):
            o = QComboBox()
            o.setAccessibleName(yazi)
            for a, metin in L.items():
                o.addItem(metin, a)
            o.activated.connect(lambda _: self._klip_yaz(True, **{ad: o.currentData()}))
            self.klip_kutulari[ad] = o
            return o

        def kaydir(ad, yazi, az=-100):
            o = self.klip_kaydiricilari[ad] = Kaydirici(yazi, az, 100)
            o.degisti.connect(lambda v: self._klip_yaz(**{ad: int(v)}))
            return o
        self.klip_kutulari, self.klip_kaydiricilari, self.klip_kartlari, self.yer_kaydiricilari, self.perde_kaydiricilari = {}, {}, [], {}, {}
        k = bolum(d, "Üst katman")
        self.ust_kart = k.kart
        self.mod_k = QComboBox()
        self.mod_k.setAccessibleName("Alttaki görüntüyle karışımı")
        for a, metin in videoefekt.KARISIMLAR.items():
            self.mod_k.addItem(metin, a)
        self.mod_k.activated.connect(lambda _: self._klip_yaz(True, mod=self.mod_k.currentData()))
        self.mod_satiri = QWidget(objectName="bosluk")
        f = QFormLayout(self.mod_satiri)
        f.setContentsMargins(0, 0, 0, 0)
        f.addRow("Karışım", self.mod_k)
        k.addWidget(self.mod_satiri)
        self.belir_k, self.kaybol_k = (Kaydirici(ad, 0, 50, 1, 0, arac=True, birim=" sn", bolen=10) for ad in ("Belirerek gelsin", "Kaybolarak gitsin"))
        self.belir_k.degisti.connect(lambda v: self._klip_yaz(belir=v / 10))
        self.kaybol_k.degisti.connect(lambda v: self._klip_yaz(kaybol=v / 10))
        k.addWidget(self.belir_k)
        k.addWidget(self.kaybol_k)
        k = bolum(d, "Yeşil perde")
        self.perde_kart = k.kart
        self.perde_k = QCheckBox("Düz renkli zemini sil")
        self.perde_k.setToolTip("Yeşil ya da mavi perde önünde çekilen videoda zemin kalkar, alttaki görüntü görünür")
        self.perde_k.clicked.connect(self._perde_ac)
        k.addWidget(self.perde_k)
        self.perde_ayar = QWidget(objectName="bosluk")
        s = QVBoxLayout(self.perde_ayar)
        s.setContentsMargins(0, 0, 0, 0)
        t = QHBoxLayout()
        self.perde_renk = RenkDugmesi("Silinen renk", "#00c000", lambda: self._klip_yaz(perde_renk=QColor(self.perde_renk.renk).name()))
        self.perde_sec = QPushButton("Görüntüden seç", checkable=True)
        self.perde_sec.clicked.connect(self._perde_secmeye_basla)
        t.addWidget(self.perde_renk)
        t.addWidget(self.perde_sec, 1)
        s.addLayout(t)
        for ad, yazi, sifir in (("perde_guc", "Genişlik", 35), ("perde_yumusak", "Yumuşak kenar", 20)):
            o = self.perde_kaydiricilari[ad] = Kaydirici(yazi, 0, 100, 1, sifir, arac=True)
            o.degisti.connect(lambda v, a=ad: self._klip_yaz(**{a: int(v)}))
            s.addWidget(o)
        k.addWidget(self.perde_ayar)
        k = bolum(d, dil.c("Geçiş", "video"))
        self.gecis_kart = k.kart
        self.klip_kartlari.append(self.gecis_kart)
        self.gecis_ipucu = QLabel(objectName="ipucu")
        self.gecis_ipucu.setWordWrap(True)
        self.gecis_k = Kaydirici("Süresi", 1, 30, 1, 5, arac=True, birim=" sn", bolen=10)
        self.gecis_k.degisti.connect(lambda v: self._klip_yaz(gecis_sure=v / 10))
        self.gecis_hepsi = QPushButton("Bütün kliplere uygula")
        self.gecis_hepsi.clicked.connect(self._gecis_hepsine)
        for o in (kutu(videoefekt.GECISLER, "gecis", dil.c("Geçiş", "video")), self.gecis_k, self.gecis_hepsi, self.gecis_ipucu):
            k.addWidget(o)
        k = bolum(d, "Görüntü")
        self.goruntu_kart = k.kart
        self.klip_kartlari.append(k.kart)
        self.gorunum_satirlari = QWidget(objectName="bosluk")
        f = QFormLayout(self.gorunum_satirlari)
        f.setContentsMargins(0, 0, 0, 0)
        f.addRow("Yerleşim", kutu(videoefekt.SIGDIRMALAR, "sigdirma", "Yerleşim"))
        f.addRow("Hareket", kutu(videoefekt.HAREKETLER, "hareket", "Hareket"))
        k.addWidget(self.gorunum_satirlari)
        k.addWidget(kaydir("kay", "Görünen yan"))
        s = QHBoxLayout()
        b = QPushButton(tema.simge("don_sag"), " Döndür")
        b.setToolTip("Çeyrek tur döndürür")
        b.clicked.connect(lambda: self._klip_yaz(True, don=(self.klip()["don"] + 90) % 360))
        self.ayna_k = QCheckBox("Ayna")
        self.ayna_k.clicked.connect(lambda v: self._klip_yaz(True, ayna=v))
        s.addWidget(b)
        s.addWidget(self.ayna_k)
        k.addLayout(s)
        self.kadraj_d = QPushButton("Kadraj bir şeyi izlesin", checkable=True)
        self.kadraj_d.setToolTip("Yatay çekilmiş videoyu dikey yaparken işe yarar: görüntüde kişiye ya da nesneye tıkla, kadraj klip boyunca onu ortada tutar")
        self.kadraj_d.clicked.connect(self._kadraj_secmeye_basla)
        k.addWidget(self.kadraj_d)
        self.sabit_k = Kaydirici("Titremeyi gider", 0, 100, 1, 0, arac=True, birim="%")
        self.sabit_k.setToolTip("Elde çekilmiş videoyu yumuşatır. Kenarlar görünmesin diye görüntü biraz yakınlaşır.")
        self.sabit_k.degisti.connect(lambda v: self._klip_yaz(sabit=int(v)))
        k.addWidget(self.sabit_k)
        k = bolum(d, "Yer ve boyut")
        self.klip_kartlari.append(k.kart)
        for ad, yazi, az, cok, sifir, adlar in (("x", "Yatay", -150, 150, 0, ("x", "y")), ("y", "Dikey", -150, 150, 0, ()), ("boyut", "Boyut", 5, 400, 100, ("boyut",)), ("aci", "Döndürme", -360, 360, 0, ("aci",)), ("opak", "Saydamlık", 0, 100, 0, ("opak",))):
            o = self.yer_kaydiricilari[ad] = Kaydirici(yazi, az, cok, 1, sifir, birim="°" if ad == "aci" else "%")
            o.degisti.connect(lambda v, a=ad: self._klip_yaz(**{a: YER[a][1](v)}))
            k.addWidget(self._elmasli(o, "Yer" if ad == "x" else yazi, adlar))
        self.k_anahtarlar = Anahtarlar(self, video.YER)
        self.yer_ipucu = QLabel("Klibi görüntünün üstünde sürükleyip de taşıyabilirsin.", objectName="ipucu")
        self.yer_ipucu.setWordWrap(True)
        k.addWidget(self.k_anahtarlar)
        k.addWidget(self.yer_ipucu)
        self._maske_karti(d)
        k = bolum(d, "Renk")
        self.klip_kartlari.append(k.kart)
        self.renk_yeri = QComboBox()
        self.renk_yeri.setAccessibleName("Renk ayarı neye işlesin")
        self.renk_yeri.addItems(["Yalnız bu klip", "Videonun bütün parçaları"])
        self.renk_yeri.setToolTip("İkincisi seçiliyken renk ayarları ham videoya verilir: ondan kesilen bütün parçalar birlikte değişir. Klibin kendi rengi onun üstüne biner.")
        self.renk_yeri.activated.connect(lambda _: (self._anahtar_goster(), self._bagli_goster(self.klip())))
        k.addWidget(self.renk_yeri)
        self.gorunum_k = QComboBox()
        self.gorunum_k.addItem("Hazır görünüm seç...")
        self.gorunum_k.addItems(list(videoefekt.GORUNUMLER))
        self.gorunum_k.activated[str].connect(lambda ad: self._klip_yaz(True, **dict(zip(videoefekt.RENKLER, videoefekt.GORUNUMLER[ad]))) if ad in videoefekt.GORUNUMLER else None)
        k.addWidget(self.gorunum_k)
        for ad, yazi in zip(videoefekt.RENKLER, ("Işık", "Kontrast", "Sıcaklık", "Doygunluk")):
            k.addWidget(self._elmasli(kaydir(ad, yazi), yazi, (ad,)))
        self.renk_anahtarlar = Anahtarlar(self, videoefekt.RENKLER)
        k.addWidget(self.renk_anahtarlar)
        self.esit_d = QPushButton("Yandaki kareye eşitle")
        self.esit_d.setToolTip("Klibin ışığını ve rengini yanda tuttuğun kareninkine benzetir. Sonuç yukarıdaki ayarlara yazılır, elle de değiştirebilirsin.")
        self.esit_d.clicked.connect(self.renk_esitle)
        k.addWidget(self.esit_d)
        s = QHBoxLayout()
        self.lut_d = QPushButton("LUT seç...")
        self.lut_d.setToolTip("Hazır renk tablosu: internetten indirdiğin .cube dosyası")
        self.lut_d.clicked.connect(self.lut_sor)
        self.lut_sil = QToolButton(autoRaise=True, icon=tema.simge("sil"), toolTip="LUT'u kaldır")
        self.lut_sil.setAccessibleName("LUT'u kaldır")
        self.lut_sil.clicked.connect(lambda: self._klip_yaz(True, lut=""))
        s.addWidget(self.lut_d, 1)
        s.addWidget(self.lut_sil)
        k.addLayout(s)
        self.lut_guc = Kaydirici("LUT gücü", 0, 100, 1, 100, arac=True, birim="%")
        self.lut_guc.degisti.connect(lambda v: self._klip_yaz(lut_guc=int(v)))
        k.addWidget(self.lut_guc)
        k = bolum(d, "Renk dengesi", False)
        self.klip_kartlari.append(k.kart)
        s = QHBoxLayout()
        s.setSpacing(0)
        self.tekerler, self.denge_isik = {}, {}
        for ad, yazi in videoefekt.BOLGELER.items():
            t, o = QVBoxLayout(), RenkTekeri(yazi)
            o.degisti.connect(lambda ton, m, a=ad: self._denge_yaz(a, ton=float(ton), miktar=float(m)))
            self.tekerler[ad] = o
            e = QLabel(yazi, objectName="ipucu")
            e.setAlignment(Qt.AlignCenter)
            t.addWidget(o, 0, Qt.AlignCenter)
            t.addWidget(e)
            s.addLayout(t)
        k.addLayout(s)
        for ad, yazi in (("golge", "Gölge ışığı"), ("orta", "Orta ton ışığı"), ("parlak", "Parlak ışığı")):
            o = self.denge_isik[ad] = Kaydirici(yazi, -100, 100)
            o.degisti.connect(lambda v, a=ad: self._denge_yaz(a, isik=float(v)))
            k.addWidget(o)
        k = bolum(d, "Tek renk", False)
        self.klip_kartlari.append(k.kart)
        s = QHBoxLayout()
        self.bant_k = QComboBox()
        self.bant_k.setAccessibleName("Ayarlanacak renk")
        for ad, (yazi, ton) in videoefekt.BANTLAR.items():
            im = QPixmap(14, 14)
            im.fill(QColor.fromHsv(ton, 200, 225))
            self.bant_k.addItem(QIcon(im), yazi, ad)
        self.bant_k.activated.connect(lambda _: self._bant_goster(self._renkli()))
        self.bant_sec = QPushButton("Görüntüden seç", checkable=True)
        self.bant_sec.setToolTip("Görüntüde bir yere tıkla, oranın rengi seçilsin")
        self.bant_sec.clicked.connect(self._bant_secmeye_basla)
        s.addWidget(self.bant_k, 1)
        s.addWidget(self.bant_sec, 1)
        k.addLayout(s)
        self.bant_ayar = []
        for i, yazi in enumerate(videoefekt.BANT_AYAR):
            o = Kaydirici(yazi, -100, 100)
            o.degisti.connect(lambda v, i=i: self._bant_yaz(i, v))
            self.bant_ayar.append(o)
            k.addWidget(o)
        s = QHBoxLayout()
        b = QPushButton("Yalnız bu kalsın")
        b.setToolTip("Öbür renkler siyah beyaz olur")
        b.clicked.connect(self._bant_yalniz)
        self.bant_sifirla = QPushButton("Sıfırla")
        self.bant_sifirla.clicked.connect(lambda: self._klip_yaz(True, bant={}))
        s.addWidget(b, 1)
        s.addWidget(self.bant_sifirla, 1)
        k.addLayout(s)
        k = bolum(d, "Renk eğrisi", False)
        self.klip_kartlari.append(k.kart)
        self.egri_kanal, self.egri = QComboBox(), Egri()
        self.egri_kanal.setAccessibleName("Eğrinin rengi")
        for a, metin in videoefekt.KANALLAR.items():
            self.egri_kanal.addItem(metin, a)
        self.egri_kanal.activated.connect(lambda _: self._egri_goster(self._renkli()))
        self.egri.degisti.connect(self._egri_yaz)
        k.addWidget(self.egri_kanal)
        k.addWidget(self.egri)
        k = bolum(d, "Efektler", False)
        self.klip_kartlari.append(k.kart)
        self.efekt_k = QComboBox()
        self.efekt_k.setAccessibleName("Hazır efekt")
        self.efekt_k.addItem("Hazır efekt seç...")
        self.efekt_k.addItems(list(videoefekt.EFEKT_HAZIR))
        self.efekt_k.activated[str].connect(self._hazir_efekt)
        k.addWidget(self.efekt_k)
        for ad, yazi in videoefekt.EFEKTLER.items():
            k.addWidget(self._elmasli(kaydir(ad, yazi, 0), yazi, (ad,)))
        self.efekt_anahtarlar = Anahtarlar(self, tuple(videoefekt.EFEKTLER))
        k.addWidget(self.efekt_anahtarlar)

    def _maske_karti(self, d):
        k = self.maske_kart = bolum(d, "Maske", False)
        k.cevrildi = lambda: self._cerceve_goster()
        self.klip_kartlari.append(k.kart)
        self.maske_sekil, self.maske_is = QComboBox(), QComboBox()
        self.cizim_esc = QShortcut(Qt.Key_Escape, self, self._cizimi_birak)
        self.cizim_esc.setEnabled(False)
        self.maske_sekil.setAccessibleName("Maskenin şekli")
        for a, metin in videomaske.SEKILLER.items():
            self.maske_sekil.addItem(metin, a)
        self.maske_sekil.activated.connect(lambda _: self._maske_sec(self.maske_sekil.currentData()))
        k.addWidget(self.maske_sekil)
        self.maske_ayar = QWidget(objectName="bosluk")
        s = QVBoxLayout(self.maske_ayar)
        s.setContentsMargins(0, 0, 0, 0)
        self.maske_is.setAccessibleName("Maskenin işi")
        for a, metin in videomaske.ISLER.items():
            self.maske_is.addItem(metin, a)
        self.maske_is.activated.connect(lambda _: self._klip_yaz(True, maske_is=self.maske_is.currentData()))
        self.maske_ters = QCheckBox("Tersi: içi değil dışı")
        self.maske_ters.clicked.connect(lambda v: self._klip_yaz(True, maske_ters=v))
        s.addWidget(self.maske_is)
        s.addWidget(self.maske_ters)
        self.maske_kaydiricilari, self.maske_satirlari = {}, []
        for ad, yazi, az, cok, sifir, adlar in (("yumusak", "Yumuşaklık", 0, 100, 10, ("maske_yumusak",)), ("x", "Yatay", -100, 100, 0, ("maske_x", "maske_y")), ("y", "Dikey", -100, 100, 0, ()),
                                                ("en", "Genişlik", 1, 200, 50, ("maske_en", "maske_boy")), ("boy", "Yükseklik", 1, 200, 50, ()), ("aci", "Döndürme", -360, 360, 0, ("maske_aci",))):
            o = self.maske_kaydiricilari["maske_" + ad] = Kaydirici(yazi, az, cok, 1, sifir, birim="°" if ad == "aci" else "%")
            o.degisti.connect(lambda v, a="maske_" + ad: self._klip_yaz(**{a: MASKE[a][1](v)}))
            kap = self._elmasli(o, {"x": "Maskenin yeri", "en": "Maskenin boyu"}.get(ad, yazi), adlar)
            s.addWidget(kap)
            if ad != "yumusak":
                self.maske_satirlari.append(kap)
        self.maske_anahtarlar = Anahtarlar(self, tuple(videomaske.ALAN))
        self.izle_d = QPushButton("Görüntüyü izle")
        self.izle_d.setToolTip("Maske buradan klibin sonuna kadar içindeki şeyi izler; yerini anahtar karelerle tutar")
        self.izle_d.clicked.connect(self._maske_izle)
        self.maske_ipucu = QLabel("Maskeyi görüntünün üstünde sürükle, köşelerinden büyüt.", objectName="ipucu")
        self.maske_ipucu.setWordWrap(True)
        for o in (self.maske_anahtarlar, self.izle_d, self.maske_ipucu):
            s.addWidget(o)
        k.addWidget(self.maske_ayar)

    def _maske_sec(self, sekil):
        """Şekli değiştirir; kalemde önce çizilmesi beklenir."""
        self._cizimi_birak()
        k = self.klip()
        if sekil == "kalem":
            self.cizilen = []
            self.cizim_esc.setEnabled(True)
            self.ekran.setCursor(Qt.CrossCursor)
            self.statusBar().showMessage("Görüntünün üstünde basılı tutarak çiz ya da nokta nokta tıkla. İlk noktaya tıklayınca kapanır, Esc vazgeçer.")
            self._cerceve_goster()
            return
        d = {"maske": sekil}
        if sekil == "daire" and not k["maske"]:  # yuvarlak başlasın
            w, h, _ = video.maske_matrisi(self.p, k, self._oge_ani(k), *self._boyut())
            d.update(maske_en=0.5 * min(w, h) / w, maske_boy=0.5 * min(w, h) / h)
        self._klip_yaz(True, **d)

    def _cizimi_birak(self):
        if self.cizilen is not None:
            self.cizilen = None
            self.cizim_esc.setEnabled(False)
            self.ekran.unsetCursor()
            self.statusBar().clearMessage()
            self._maske_goster()
            self._cerceve_goster()

    def _cizim_noktasi(self, yer, suruyor=False):
        """Kalem maskesine nokta koyar; ilk noktaya dönünce kapatır."""
        L, n = self.cizilen, (yer.x(), yer.y())
        if len(L) > 2 and not suruyor and self.ekran.uzaklik(n, L[0]) < 10:
            self._cizimi_kapat()
        elif not L or self.ekran.uzaklik(n, L[-1]) > 4:
            L.append(n)
            self._cerceve_goster()

    def _cizimi_kapat(self):
        k, L = self.klip(), self.cizilen
        w, h, m = video.maske_matrisi(self.p, k, self._oge_ani(k), *self._boyut())
        en, boy = self._boyut()
        n = np.linalg.inv(m) @ np.array([(x * en, y * boy, 1) for x, y in L]).T
        d = videomaske.cizilen((n[:2] / [[w], [h]]).T)
        self._cizimi_birak()
        if d:
            k["anahtar"] = {a: x for a, x in k["anahtar"].items() if a not in d}
            self._klip_yaz(True, **d)

    def _maske_acik(self):
        """Maske önizlemede düzenleniyor mu: bölümü açık ve şekli var."""
        k = self.klip()
        return bool(k and k["maske"] not in ("", "kisi") and not self.maske_ayar.parentWidget().isHidden())

    def _maske_yeri(self, L=None):
        """Maskenin (ya da birim karesindeki noktaların) önizlemedeki yerleri, görüntünün oranıyla."""
        k, (en, boy) = self.klip(), self._boyut()
        w, h, m = video.maske_matrisi(self.p, k, self._oge_ani(k), en, boy)
        n = videomaske.cevre(self._an(k), w, h, L)
        return [(x / en, y / boy) for x, y in n @ m[:2, :2].T + m[:2, 2]]

    def _maskeye_basildi(self, yer):
        """Maskenin köşesi ya da içi tutulduysa doğru."""
        n = yer.x(), yer.y()
        d = dict(self._an(self.klip()))
        if any(self.ekran.uzaklik(n, q) < 9 for q in self._maske_yeri(videomaske.KOSELER)):
            self.maske_tut = "boy", d, n
        elif QPolygonF([QPointF(*q) for q in self._maske_yeri()]).containsPoint(yer, Qt.OddEvenFill):
            self.maske_tut = "yer", d, n
        else:
            return False
        return True

    def _maskeyi_surukle(self, fark):
        ne, d, bas = self.maske_tut
        k, (en, boy) = self.klip(), self._boyut()
        w, h, m = video.maske_matrisi(self.p, k, self._oge_ani(k), en, boy)
        if ne == "yer":
            x, y = np.linalg.inv(m)[:2, :2] @ (fark.x() * en, fark.y() * boy)
            self._klip_yaz(maske_x=min(2.0, max(-1.0, float(d["maske_x"] + x / w))), maske_y=min(2.0, max(-1.0, float(d["maske_y"] + y / h))))
        else:  # ortası yerinde kalır
            q = np.linalg.inv(m @ np.vstack([videomaske.matris(d, w, h), (0, 0, 1)])) @ ((bas[0] + fark.x()) * en, (bas[1] + fark.y()) * boy, 1)
            self._klip_yaz(**{a: min(4.0, max(0.01, float(d[a] * abs(v) * 2))) for a, v in zip(("maske_en", "maske_boy"), q)})

    def _maske_izle(self):
        """İzlemeyi arka planda başlatır; sürüyorsa durdurur, o ana dek izlenen kalır."""
        if self.izlenen:
            self.izlenen.set()
            return
        self.dur()
        self.adim()
        k, p, t = self.klip(), self.anlik, self._oge_ani(self.klip())
        self.izlenen = son = threading.Event()
        self.izle_d.setText("İzlemeyi durdur")
        self.statusBar().showMessage("Maske görüntüyü izliyor...")
        q = video.oge_bul(p, k["no"])[1]
        self.isci.ekle(("izle", (k["no"], t, q)), lambda: video.maske_izle(p, q, t, son.is_set))

    def _maske_izlendi(self, no, t, q, L):
        x = video.oge_bul(self.p, no)
        self._izleme_bitti()
        if not x or not L:
            self.statusBar().showMessage("Maskenin içinde izlenecek belirgin bir şey bulunamadı. Maskeyi biraz büyütüp yeniden dene.", 10000)
            return
        k = x[1]
        k["anahtar"] = videomaske.izlenen_anahtarlar(k, t, anahtar.coz(q, t), L)
        self.adim()
        bitti = t + len(L) >= q["kare"] - 1
        self.statusBar().showMessage("Maske klibin sonuna kadar izledi." if bitti else f"Maske {sure_yazi(len(L), self.p['fps'])} boyunca izledi, sonrasında durdu.", 10000)

    def _uzun_is(self, ad, is_, bitince):
        """Durdurulabilen uzun iş: is_(dur, ilerle) arka planda çalışır, sonucu None değilse bitince(sonuç) çağrılır. Aynı anda bir tane."""
        if self.uzun:
            self.statusBar().showMessage("Önceki iş sürüyor. Bitmesini bekle ya da durdur.", 5000)
            return
        self.uzun = d = threading.Event()
        self.uzun_d.show()
        self.statusBar().showMessage(f"{ad}...")
        self.isci.ekle(("uzun", bitince), lambda: is_(lambda: d.is_set() or self.kapaniyor.is_set(), lambda o: self.uzun_ilerledi.emit(ad, o)))

    def _uzun_bitti(self):
        self.uzun = None
        self.uzun_d.hide()
        self.statusBar().clearMessage()

    def _izleme_bitti(self):
        self.izlenen = None
        self.izle_d.setText("Görüntüyü izle")
        self.statusBar().clearMessage()

    def _maske_goster(self):
        k = self.klip()
        if not k:
            return
        self.maske_sekil.setCurrentIndex(self.maske_sekil.findData(k["maske"]))
        self.maske_is.setCurrentIndex(self.maske_is.findData(k["maske_is"]))
        self.maske_is.setVisible(k["yol"] != video.AYAR)
        self.maske_ters.setChecked(k["maske_ters"])
        self.maske_ayar.setVisible(bool(k["maske"]))
        for o in (*self.maske_satirlari, self.izle_d, self.maske_ipucu):
            o.setVisible(k["maske"] != "kisi")

    def _elmasli(self, kaydirici, ad, adlar):
        """Kaydırıcı ve önünde anahtar düğmesi; adlar: düğmenin birlikte tuttuğu ayarlar, boşsa yalnız yeri ayrılır."""
        kap = QWidget(objectName="bosluk")
        s = QHBoxLayout(kap)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(2)
        kaydirici.ad.setFixedWidth(82)
        if adlar:
            b = ElmasDugmesi(ad)
            b.clicked.connect(lambda: self.anahtar_degis(adlar))
            self.elmaslar.append((b, adlar))
            s.addWidget(b)
        else:
            s.addSpacing(22)
        s.addWidget(kaydirici, 1)
        return kap

    def _oge(self):
        return self.klip() or self.yazi() or self.muzik()

    def _oge_ani(self, k):
        """Çubuğun yeri, öğenin başından sayılan kareyle; öğenin dışındaysa en yakın ucu."""
        return max(0, min(k["kare"] - 1, self.kare - video.oge_bul(self.p, k["no"])[2]))

    def _deger_yaz(self, k, d):
        """Zamanla değişen ayarı çubuğun durduğu kareye anahtar olarak, öbürlerini doğrudan yazar."""
        for ad, v in d.items():
            if ad in k["anahtar"]:
                anahtar.yaz(k, ad, self._oge_ani(k), v)
            else:
                k[ad] = v

    def anahtar_degis(self, adlar):
        """Çubuğun durduğu karedeki anahtarı koyar ya da kaldırır."""
        k = self._oge()
        self.dur()
        t = self._oge_ani(k)
        var = any(anahtar.bul(k, ad, t) for ad in adlar)

        def yap():
            for ad in adlar:
                anahtar.sil(k, ad, t) if var else anahtar.yaz(k, ad, t, anahtar.oku(k, ad, t))
        video.hizi_koru(self.p, k, yap)
        self.kare = video.oge_bul(self.p, k["no"])[2] + t
        self.adim()

    def anahtara(self, yon, adlar=None):
        k = self._oge()
        n, t = video.oge_bul(self.p, k["no"])[2], self._oge_ani(k)
        L = [i for i in anahtar.anlar(k, adlar) if (i - t) * yon > 0]
        if L:
            self.git(n + (min(L) if yon > 0 else max(L)))

    def anahtar_gecisi(self, tur, adlar=None):
        k = self._oge()
        video.hizi_koru(self.p, k, lambda: anahtar.gecis_yaz(k, self._oge_ani(k), tur, adlar))
        self.adim()

    def anahtarlari_sil(self, adlar=None):
        k = self._oge()
        video.hizi_koru(self.p, k, lambda: anahtar.sabitle(k, self._oge_ani(k), adlar))
        self.adim()

    def _anahtar_tasindi(self, no, eski, yeni):
        k, n = video.oge_bul(self.p, no)[1:]
        video.hizi_koru(self.p, k, lambda: anahtar.tasi(k, eski, yeni))
        self.kare = n + yeni
        self.adim()

    def _anahtar_goster(self):
        """Anahtar düğmeleri ve zamanla değişen ayarlar çubuğun durduğu kareyi gösterir."""
        k = self._oge()
        if not k:
            return
        t = self._oge_ani(k)
        d = anahtar.coz(k, t)
        if self._hamda():
            d = {**d, **{a: self._renkli()[a] for a in video.RENK}}
        for b, adlar in self.elmaslar:
            if adlar[0] in videoefekt.RENKLER:
                b.setEnabled(not self._hamda())
            if all(ad in k for ad in adlar):
                b.goster(2 if any(anahtar.bul(k, ad, t) for ad in adlar) else int(any(ad in k["anahtar"] for ad in adlar)))
        if self.klip():
            for ad, o in self.yer_kaydiricilari.items():
                o.yaz(YER[ad][0](d[ad]))
            self.ses_k.yaz(d["ses"] * 100)
            self.hiz_k.yaz(d["hiz"] * 100)
            for ad, o in self.klip_kaydiricilari.items():
                o.yaz(d[ad])
            for ad, o in self.maske_kaydiricilari.items():
                o.yaz(MASKE[ad][0](d[ad]))
            serit = self.hiz_anahtarlar, self.k_anahtarlar, self.ses_anahtarlar, self.renk_anahtarlar, self.efekt_anahtarlar, self.maske_anahtarlar
        elif self.yazi():
            for o, v in ((self.y_boy, d["boy"] * 100), (self.y_yuk, d["boy"] * 100), (self.y_en, d["en"] * 100), (self.y_aci, d["aci"]), (self.y_opak, 100 - d["opak"] * 100)):
                o.yaz(v)
            serit = self.y_anahtarlar,
        else:
            self.m_ses.yaz(d["ses"] * 100)
            serit = self.m_anahtarlar,
        for o in serit:
            o.goster(k, t)

    def _hamda(self):
        """Renk ayarları klibe değil, ham videoya mı yazılıyor?"""
        k = self.klip()
        return bool(k and self.renk_yeri.currentIndex() and not self._gorunmez_renk(k))

    def _gorunmez_renk(self, k):
        b = self.p["medya"][k["yol"]]
        return b.get("ayar") or b.get("dizi")

    def _renkli(self):
        """Renk bölümünün gösterdiği ayarlar: klibin kendisi ya da ham videonunkiler."""
        k = self.klip()
        if not self._hamda():
            return k
        return {**k, **{a: video.KLIP[a] for a in video.RENK}, **self.p["medya"][k["yol"]].get("renk", {}), "anahtar": {a: L for a, L in k["anahtar"].items() if a not in video.RENK}}

    def _klip_yaz(self, bitti=False, **d):
        k = self.klip()
        if k:
            if self._hamda() and (renk := {a: d.pop(a) for a in video.RENK if a in d}):
                b = {a: v for a, v in self.p["medya"][k["yol"]].items() if a != "renk"}
                renk = video.renk_farki({**self._renkli(), **renk})
                self.p["medya"][k["yol"]] = {**b, "renk": renk} if renk else b
            self._deger_yaz(k, d)
            self._canli(True)
            self._anahtar_goster()
            self._cerceve_goster()
            self._bagli_goster(k)
            if bitti:
                self.adim()

    def lut_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "LUT seç", str(self._klasor()), "LUT (*.cube)")
        if yol:
            self._dene("LUT açılamadı", lambda: self._klip_yaz(True, lut=dosya.lut_sakla(Path(yol).stem, Path(yol).read_text(encoding="utf-8", errors="replace"))))

    def yan_tut(self, v=True):
        """Görünen kareyi önizlemenin yanında örnek olarak tutar; kapanınca kaldırır."""
        im = self.ekran.resim if v and self.p["klipler"] else None
        self.ekran.yan = (im.copy(), sure_yazi(self.kare, self.p["fps"])) if im is not None else None
        self.e_yan.setChecked(bool(self.ekran.yan))
        self.ekran.update()
        if im is not None:
            self.statusBar().showMessage("Bu kare yanda duruyor. Başka bir klibe geç, istersen Renk bölümünden ona eşitle.", 8000)

    def renk_esitle(self):
        if not self.ekran.yan:
            self.statusBar().showMessage("Önce rengini beğendiğin kareye gel ve Görünüm menüsünden \"Bu kareyi yanda tut\" de. Sonra bu klibi seçip yeniden bas.", 10000)
            return
        self.dur()
        self.adim()
        k = self.klip()
        if k["yol"] == video.AYAR:
            self.statusBar().showMessage("Ayar katmanının kendi görüntüsü yok. Eşitlemek için bir klip seç.", 6000)
            return
        ham = self._hamda()
        k, medya, t = json.loads(json.dumps(self._renkli())), dict(self.p["medya"]), video.kare_ani(self.p, k, self._oge_ani(k))
        im = self.ekran.yan[0].convertToFormat(QImage.Format_RGB32)
        ornek = np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), im.width(), 4)

        def bul(dur, ilerle):
            b = medya[k["yol"]]
            o = video.okuyucu_ac(k["yol"], b, *video.sigdir(b["en"], b["boy"], 256, 256), medya=medya)
            try:
                x = o.kare(t)
            finally:
                o.kapat()
            if x is not None and not ham and b.get("renk"):
                x = videoefekt.renklendir(x, {**video.KLIP, **b["renk"]})
            return None if x is None else videoesit.esitle(ornek, x, k)

        def bitince(d):
            x = video.oge_bul(self.p, k["no"])
            if not x or x[1]["yol"] != k["yol"]:
                return
            if ham and self.secili == k["no"] and self._hamda():
                self._klip_yaz(**d)
            else:
                x[1]["anahtar"] = {a: L for a, L in x[1]["anahtar"].items() if a not in videoefekt.RENKLER}
                x[1].update(d)
            self.adim()
            self.statusBar().showMessage("Renk eşitlendi. İnce ayarını Renk bölümünden yapabilirsin.", 8000)
        self._uzun_is("Renk eşitleniyor", bul, bitince)

    def _kadraj_secmeye_basla(self, v):
        self.dur()
        for d in (self.perde_sec, self.bant_sec):
            if v and d.isChecked():
                d.click()
        self.ekran.setCursor(Qt.CrossCursor) if v else self.ekran.unsetCursor()
        if v:
            self.statusBar().showMessage("İzlenecek kişiye ya da nesneye görüntünün üstünde tıkla.", 8000)

    def _kadraj_secildi(self, yer):
        self.kadraj_d.click()
        self.adim()
        k, p = self.klip(), json.loads(json.dumps(self.p))
        no, a = k["no"], self._oge_ani(k)
        nokta = video.kadraj_noktasi(p, k, a, (yer.x(), yer.y()))
        if not all(0 <= x <= 1 for x in nokta):
            self.statusBar().showMessage("Klibin görüntüsünün içine tıkla.", 6000)
            return
        q = video.oge_bul(p, no)[1]

        def bitince(x):
            y = video.oge_bul(self.p, no)
            if not y or y[1]["yol"] != q["yol"] or y[1]["kare"] != q["kare"]:
                return
            d, izlenen = x
            if izlenen < min(q["kare"], self.p["fps"] / 2):
                self.statusBar().showMessage("Orada izlenecek belirgin bir şey bulunamadı. Daha belirgin bir yerine tıkla.", 8000)
                return
            y[1].update(d)
            self.adim()
            self.statusBar().showMessage("Kadraj artık seçtiğin şeyi izliyor." if izlenen >= q["kare"] - 2 else f"Kadraj {sure_yazi(izlenen, self.p['fps'])} boyunca izledi, sonrasında yerinde duruyor.", 10000)
        self._uzun_is("Görüntü izleniyor", lambda dur, ilerle: video.kadraj_izle(p, q, a, nokta, dur, ilerle), bitince)

    def _denge_yaz(self, bolge, **d):
        """Tek bölgenin tonu, miktarı ya da ışığı."""
        k = self._renkli()
        ton, miktar, isik = k["denge"].get(bolge, (0.0, 0.0, 0.0))
        x = [d.get("ton", ton), d.get("miktar", miktar), d.get("isik", isik)]
        self._klip_yaz(denge={a: v for a, v in {**k["denge"], bolge: x}.items() if any(v[1:])})

    def _bant_goster(self, k):
        for o, v in zip(self.bant_ayar, k["bant"].get(self.bant_k.currentData(), (0, 0, 0))):
            o.yaz(v)
        self.bant_sifirla.setEnabled(bool(k["bant"]))

    def _bant_yaz(self, i, v):
        k, ad = self._renkli(), self.bant_k.currentData()
        x = list(k["bant"].get(ad, (0.0, 0.0, 0.0)))
        x[i] = float(v)
        self._klip_yaz(bant={a: L for a, L in {**k["bant"], ad: x}.items() if any(L)})

    def _bant_yalniz(self):
        bant, ad = self._renkli()["bant"], self.bant_k.currentData()
        x = {a: [0.0, -100.0, 0.0] for a in videoefekt.BANTLAR}
        x[ad] = [bant.get(ad, (0.0,))[0], 0.0, 0.0]
        self._klip_yaz(True, bant={a: L for a, L in x.items() if any(L)})

    def _bant_secmeye_basla(self, v):
        self.dur()
        p = json.loads(json.dumps(self.p))
        if v and self.perde_sec.isChecked():
            self.perde_sec.click()
        if v:  # rengin bu ayara girmeden önceki hâline tıklanır
            k = video.oge_bul(p, self.secili)[1]
            k.update(bant={}, denge={}, egri={}, lut="")
            if self._hamda():
                k["anahtar"] = {}
                k.update({a: video.KLIP[a] for a in videoefekt.RENKLER})
                p["medya"][k["yol"]]["renk"] = {a: v for a, v in p["medya"][k["yol"]].get("renk", {}).items() if a in videoefekt.RENKLER}
        self.kare_isci.iste(p, self._boyut(), self.kare)
        self.ekran.setCursor(Qt.CrossCursor) if v else self.ekran.unsetCursor()
        if v:
            self.statusBar().showMessage("Ayarlamak istediğin renge görüntünün üstünde tıkla.", 8000)

    def _bant_secildi(self, yer):
        im = self.ekran.resim.convertToFormat(QImage.Format_RGB32)
        x, y = (int(max(0, min(0.999, a)) * b) for a, b in ((yer.x(), im.width()), (yer.y(), im.height())))
        im = im.copy(max(0, x - 2), max(0, y - 2), min(5, im.width()), min(5, im.height()))
        ad = videoefekt.bant_bul(np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), im.width(), 4))
        self.bant_sec.click()
        if ad:
            self.bant_k.setCurrentIndex(self.bant_k.findData(ad))
            self._bant_goster(self._renkli())
            self.statusBar().showMessage(f"Seçilen renk: {videoefekt.BANTLAR[ad][0]}", 5000)
        else:
            self.statusBar().showMessage("Orada belirgin bir renk yok: gri, siyah ya da beyaz.", 6000)

    def _egri_goster(self, k):
        kanal = self.egri_kanal.currentData()
        if self.egri.tut is None:  # sürüklerken kendi noktalarını tutar
            self.egri.ayarla([list(n) for n in k["egri"].get(kanal, islem.DUZ_EGRI)], kanal)

    def _egri_yaz(self):
        n = [list(x) for x in self.egri.n]
        k, kanal = self._renkli(), self.egri.kanal
        self._klip_yaz(egri={a: x for a, x in {**k["egri"], kanal: n}.items() if x != islem.DUZ_EGRI})

    def _hazir_efekt(self, ad):
        k = self.klip()
        if ad in videoefekt.EFEKT_HAZIR:
            k["anahtar"] = {a: L for a, L in k["anahtar"].items() if a not in videoefekt.EFEKTLER}
            self._klip_yaz(True, **{**dict.fromkeys(videoefekt.EFEKTLER, 0), **videoefekt.EFEKT_HAZIR[ad]})
        self.efekt_k.setCurrentIndex(0)

    def _perde_ac(self, v):
        """Açılınca silinecek rengi klibin kenarlarından kendisi bulur."""
        k = self.ust()
        d = {"perde": v}
        kucuk = self.kucukler.get(k["yol"])
        if v and kucuk and kucuk[1]:
            im = kucuk[1][min(len(kucuk[1]) - 1, int(video.an(self.p, k, self._oge_ani(k)) / kucuk[0]))].convertToFormat(QImage.Format_RGB32)
            renk = videoefekt.perde_bul(np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), im.width(), 4))
            if renk:
                d["perde_renk"] = renk
            else:
                self.statusBar().showMessage("Kenarlarda düz ve canlı bir renk bulunamadı. Silinecek rengi görüntüden seç.", 8000)
        self._klip_yaz(True, **d)

    def _perde_secmeye_basla(self, v):
        """Perde kapalı gösterilir; görüntüde tıklanan renk silinir."""
        self.dur()
        p = json.loads(json.dumps(self.p))
        video.oge_bul(p, self.secili)[1]["perde"] = not v
        self.kare_isci.iste(p, self._boyut(), self.kare)
        self.ekran.setCursor(Qt.CrossCursor) if v else self.ekran.unsetCursor()
        if v:
            self.statusBar().showMessage("Silinecek renge görüntünün üstünde tıkla.", 8000)

    def _perde_sec(self, yer):
        self.perde_sec.setChecked(False)
        self.ekran.unsetCursor()
        im = self.ekran.resim
        x, y = (int(max(0, min(0.999, a)) * b) for a, b in ((yer.x(), im.width()), (yer.y(), im.height())))
        self._klip_yaz(True, perde=True, perde_renk=im.pixelColor(x, y).name())

    def _bagli_goster(self, k):
        """Başka ayara bağlı olanlar."""
        self._maske_goster()
        self.gecis_k.setEnabled(k["gecis"] != "yok")
        self.renk_yeri.setVisible(not self._gorunmez_renk(k))
        self.renk_yeri.setItemText(1, "Videonun bütün parçaları" + (" (ayarlı)" if self.p["medya"][k["yol"]].get("renk") else ""))
        k = self._renkli()
        for ad, o in self.tekerler.items():
            ton, miktar, isik = k["denge"].get(ad, (0, 0, 0))
            o.yaz(ton, miktar)
            self.denge_isik[ad].yaz(isik)
        self._bant_goster(k)
        self._egri_goster(k)
        self.lut_d.setText(self.lut_d.fontMetrics().elidedText(k["lut"][:-14], Qt.ElideMiddle, 170) if k["lut"] else "LUT seç...")
        self.lut_sil.setVisible(bool(k["lut"]))
        self.lut_guc.setVisible(bool(k["lut"]))
        self.lut_guc.yaz(k["lut_guc"])
        self.klip_kaydiricilari["kay"].setVisible(k["sigdirma"] == "doldur" and "yer" not in k)

    def _gecis_hepsine(self):
        k = self.klip()
        for x in self.p["klipler"][1:]:
            x.update(gecis=k["gecis"], gecis_sure=k["gecis_sure"])
        self.adim()

    def _hiz_yaz(self, v):
        k = self.klip()
        ilk = next((x for x in [y for d in [self._gorunum(paketi_ac(self.gecmis[self.sira]))[0]] for y in d["klipler"] + d["ustler"]] if x["no"] == k["no"]), k)  # çekerken yuvarlama birikmesin
        video.hizlandir(self.p, k, v / 100, video.mesafe(ilk, ilk["kare"]) / self.p["fps"], self._oge_ani(k))
        self._anahtar_goster()
        self._canli(True)

    def _oran_yaz(self, ad):
        self.p["oran"] = ad
        video.boyutla(self.p)
        self.adim()

    def ses_olc(self):
        self.dur()
        self.adim()
        p = json.loads(json.dumps(self.p))

        def olc(dur, ilerle):
            if not self.depo.hepsini_coz(p, dur):
                return None
            return videoses.olc(lambda a, n: video.karistir(p, self.depo.sesler, a, n), video.kare_ornek(p, video.toplam(p)), dur, ilerle)
        self._uzun_is("Ses ölçülüyor", olc, self._ses_olculdu)

    def _ses_olculdu(self, x):
        if x[0] is None:
            self.statusBar().showMessage("Bu videoda ölçülecek ses yok.", 6000)
            return
        d = videopencere.SesYuksekligi(self, *x, self.p["duzey"])
        if d.exec_() == QDialog.Accepted:
            self.duzeye_getir(d.hedef)

    def duzeye_getir(self, hedef):
        """Bütün sesi hedef yüksekliğe (LUFS) getirir; None: ayarı kaldırır."""
        if hedef is None:
            self.p["duzey"] = 0.0
            self.adim()
            return
        p = json.loads(json.dumps(self.p))

        def bitince(x):
            self.p["duzey"] = x[0]
            self.adim()
            self.statusBar().showMessage(f"Sesin yüksekliği artık {x[1]:.1f} LUFS." + (" Daha çok yükseltmek sesi bozardı." if x[1] < hedef - 1 else ""), 10000)
        self._uzun_is("Ses ayarlanıyor", lambda dur, ilerle: videoses.duzey_bul(p, self.depo.sesler, hedef, dur, ilerle), bitince)

    def _karisim_yaz(self, ad, v):
        self.p["karisim"][ad] = v / 100
        self._canli()

    def _karart_yaz(self, v):
        self.p["karart"] = v
        self.adim()

    def _yazi_karti(self, d):
        k = kart(d, "Yazı")
        self.yazi_kart = k.parentWidget()
        self.y_metin = QPlainTextEdit()
        self.y_metin.setFixedHeight(72)
        self.y_metin.setTabChangesFocus(True)
        self.y_metin.setPlaceholderText("Yazını buraya yaz")
        self.y_metin.setAccessibleName("Yazı")
        self.y_metin.textChanged.connect(lambda: self._yazi_yaz(yazi=self.y_metin.toPlainText()))
        self.y_hazir, self.y_font, self.y_zemin, self.y_hareket = QComboBox(), QFontComboBox(), QComboBox(), QComboBox()
        self.y_hazir.addItem("Hazır biçim seç...")
        self.y_hazir.addItems([a for a in videoyazi.HAZIR if a != "Altyazı"])
        self.y_hazir.activated[str].connect(self._hazir_bicim)
        self.y_font.setEditable(False)
        self.y_font.setMinimumWidth(80)
        self.y_font.currentFontChanged.connect(lambda f: self._yazi_yaz(font=f.family()))
        for kutu, L, ad in ((self.y_zemin, videoyazi.ZEMINLER, "zemin"), (self.y_hareket, videoyazi.HAREKETLER, "hareket")):
            for a, yazi in L.items():
                kutu.addItem(yazi, a)
            kutu.activated.connect(lambda _, o=kutu, a=ad: self._yazi_yaz(**{a: o.currentData()}))
        self.y_cikis, self.y_hiza, self.y_sekil = QComboBox(), QComboBox(), QComboBox()
        for kutu, L, ad in ((self.y_cikis, {"ayni": "Gelişi gibi", **videoyazi.HAREKETLER}, "cikis"), (self.y_hiza, videoyazi.HIZALAR, "hiza"), (self.y_sekil, videoyazi.SEKILLER, "sekil")):
            for a, yazi in L.items():
                kutu.addItem(yazi, a)
            kutu.activated.connect(lambda _, o=kutu, a=ad: self._yazi_yaz(**{a: o.currentData()}))
        self.y_cikis.setAccessibleName("Gidişi")
        self.y_hiza.setAccessibleName("Satırların hizası")
        self.y_sekil.setAccessibleName("Şekil")
        self.y_en = Kaydirici("Genişlik", 0.5, 200, 0.5, 30, arac=True)
        self.y_en.degisti.connect(lambda v: self._yazi_yaz(en=v / 100))
        self.y_yuk = Kaydirici("Yükseklik", 0.5, 200, 0.5, 30, arac=True)
        self.y_yuk.degisti.connect(lambda v: self._yazi_yaz(boy=v / 100))
        self.y_aci = Kaydirici("Döndürme", -180, 180, 1, 0, birim="°")
        self.y_aci.degisti.connect(lambda v: self._yazi_yaz(aci=float(v)))
        self.y_opak = Kaydirici("Saydamlık", 0, 100, 1, 0, birim="%")
        self.y_opak.degisti.connect(lambda v: self._yazi_yaz(opak=1 - v / 100))
        self.y_aralik = Kaydirici("Harf aralığı", -20, 100, 1, 0, birim="%")
        self.y_aralik.degisti.connect(lambda v: self._yazi_yaz(aralik=int(v)))
        self.y_boy = Kaydirici("Boy", 2, 40, 0.5, 9, arac=True)
        self.y_boy.degisti.connect(lambda v: self._yazi_yaz(boy=v / 100))
        self.y_kalin = QCheckBox("Kalın")
        self.y_kalin.toggled.connect(lambda v: self._yazi_yaz(kalin=v))
        self.y_renk = RenkDugmesi("Renk", "#ffffff", lambda: self._yazi_yaz(renk=self.y_renk.renk))
        self.y_zemin_renk = RenkDugmesi("Zemin rengi", "#000000", lambda: self._yazi_yaz(zemin_renk=self.y_zemin_renk.renk))
        self.y_ipucu = QLabel(objectName="ipucu")
        self.y_ipucu.setWordWrap(True)
        k.addWidget(self.y_metin)
        k.addWidget(self.y_hazir)
        k.addWidget(self.y_font)
        self.y_boy_kap, self.y_en_kap, self.y_yuk_kap = self._elmasli(self.y_boy, "Boy", ("boy",)), self._elmasli(self.y_en, "Şeklin eni", ("en",)), self._elmasli(self.y_yuk, "Şeklin yüksekliği", ("boy",))
        self.y_ek_kaplar = [self._elmasli(self.y_aci, "Yazının açısı", ("aci",)), self._elmasli(self.y_opak, "Yazının saydamlığı", ("opak",))]
        for o in (self.y_sekil, self.y_boy_kap, self.y_en_kap, self.y_yuk_kap, *self.y_ek_kaplar, self.y_aralik):
            k.addWidget(o)
        self.y_yer = QWidget(objectName="bosluk")
        s = QHBoxLayout(self.y_yer)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(2)
        b = ElmasDugmesi("Yer")
        b.clicked.connect(lambda: self.anahtar_degis(("x", "y")))
        self.elmaslar.append((b, ("x", "y")))
        s.addWidget(b)
        s.addWidget(QLabel("Yeri zamanla değişsin"), 1)
        k.addWidget(self.y_yer)
        self.y_anahtarlar = Anahtarlar(self, tuple(video.YAZI_ANAHTAR))
        k.addWidget(self.y_anahtarlar)
        s = QHBoxLayout()
        s.addWidget(self.y_renk)
        s.addWidget(self.y_kalin)
        k.addLayout(s)
        f = self.y_form = QFormLayout()
        f.addRow("Hiza", self.y_hiza)
        f.addRow("Zemin", self.y_zemin)
        f.addRow("", self.y_zemin_renk)
        f.addRow("Gelişi", self.y_hareket)
        f.addRow("Gidişi", self.y_cikis)
        k.addLayout(f)
        k.addWidget(self.y_ipucu)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        yeni = E(m, "Yeni proje", self.yeni, "Ctrl+N", foto=False)
        ac = E(m, "Proje aç...", self.ac_sor, "Ctrl+O", foto=False)
        ekle = E(m, "Video ya da fotoğraf ekle...", self.ekle_sor, "Ctrl+I", foto=False)
        self.e_ust = E(m, "Üst katman ekle...", self.ust_sor, "Ctrl+Shift+I")
        E(m, "Resim dizisi ekle...", self.dizi_sor, foto=False).setToolTip("Numaralı resimler (kare_001, kare_002...) tek video olur")
        self.e_ayar = E(m, "Ayar katmanı ekle", self.ayar_ekle)
        self.e_ayar.setToolTip("Altındaki bütün klipleri birden renklendirir")
        self.e_muzik = E(m, "Müzik ya da ses ekle...", self.muzik_sor, "Ctrl+M", foto=False)
        m.addSeparator()
        kaydet = E(m, "Kaydet", self.kaydet, "Ctrl+S")
        E(m, "Farklı kaydet...", lambda: self.kaydet(True), "Ctrl+Shift+S")
        E(m, "Projeyi dosyalarıyla paketle...", self.paketle_sor).setToolTip("Projeyi ve kullandığı videoları yeni bir klasöre kopyalar; başka bilgisayara taşımak ya da saklamak için")
        E(m, "Kayıp dosyaları bul...", self.kayiplari_bul).setToolTip("Yeri ya da adı değişen videoları projeye yeniden bağlar")
        m.addSeparator()
        aktar = E(m, "Dışa aktar...", self.disa_aktar, "Ctrl+E")
        E(m, "Başka programa aktar (XML, EDL)...", self.program_aktar_sor).setToolTip("Zaman çizgisini öbür kurgu programlarının açabildiği biçimde yazar")
        E(m, "Bu kareyi resim olarak kaydet...", self.kare_kaydet, "Ctrl+Shift+E")
        g = self._gonder_menusu(m)
        g.setTitle("Bu kareyi gönder")
        for ad, hedef, r in self.GONDER:
            self.e_gonderler[hedef] = E(g, ad, lambda h=hedef: self.gonder(h))
            self.e_gonderler[hedef].setIcon(tema.simge(r))
        m.addSeparator()
        E(m, "Projeyi kapat", self.belgeyi_kapat, "Ctrl+W")
        E(m, "Çıkış", self.close, foto=False)
        m = cubuk.addMenu("Dü&zen")
        self.e_geri, self.e_ileri = E(m, "Geri al", lambda: self.gecmise_git(-1), "Ctrl+Z", foto=False), E(m, "İleri al", lambda: self.gecmise_git(1), "Ctrl+Y", foto=False)
        m.addSeparator()
        E(m, "Kes", lambda: self.kopyala(True), "Ctrl+X")
        E(m, "Kopyala", self.kopyala, "Ctrl+C")
        self.e_yapistir = E(m, "Yapıştır", self.yapistir, "Ctrl+V", foto=False)
        self.e_yapistir.setEnabled(bool(self.pano))
        E(m, "Yalnız görünüşünü yapıştır", self.gorunus_yapistir, "Ctrl+Alt+V").setToolTip("Kopyalanan klibin rengi, efektleri, maskesi ve yeri seçili kliplere geçer")
        E(m, "Hepsini seç", self.hepsini_sec, "Ctrl+A")
        m.addSeparator()
        E(m, "İşaret koy ya da kaldır", self.isaretle, "M")
        E(m, "İşarete ad ver...", self.isaret_adi, "Shift+M")
        E(m, "Önceki işaret", lambda: self.isarete(-1), "PgUp")
        E(m, "Sonraki işaret", lambda: self.isarete(1), "PgDown")
        m.addSeparator()
        E(m, "Bölümün başı burası", lambda: self.aralik_koy(0), "I").setToolTip("Dışa aktarırken yalnız işaretlediğin bölüm kaydedilebilir")
        E(m, "Bölümün sonu burası", lambda: self.aralik_koy(1), "O")
        self.e_aralik_sil = E(m, "Bölüm işaretini kaldır", lambda: self.aralik_koy(None), "Alt+X")
        m = self.klip_menu = cubuk.addMenu("&Klip")
        self.e_bol = E(m, "Buradan böl", self.klip_bol, "S")
        self.e_bas_kirp = E(m, "Başını buraya kadar at", lambda: self._buradan_kirp(-1), "Q")
        self.e_son_kirp = E(m, "Sonunu buradan at", lambda: self._buradan_kirp(1), "W")
        self.e_sahne = E(m, "Sahnelere böl", self.sahnelere_bol)
        self.e_sahne.setToolTip("Tek parça videoda görüntünün bir anda değiştiği yerleri bulup klibi oralardan böler")
        self.e_dondur = E(m, "Bu kareyi dondur", self.kare_dondur, "F")
        for e, r in ((self.e_bol, "makas"), (self.e_dondur, "duraklat"), (self.e_bas_kirp, "bas_at"), (self.e_son_kirp, "son_at")):
            e.setIcon(tema.simge(r))
        m.addSeparator()
        self.klip_isleri = [E(m, "Öne al", lambda: self.klip_kaydir(-1), "Ctrl+Left", foto=False), E(m, "Arkaya al", lambda: self.klip_kaydir(1), "Ctrl+Right", foto=False)]
        self.e_uste = E(m, "Üst katmana taşı", self.uste_tasi, "Ctrl+Shift+U", foto=False)
        self.e_uste.setIcon(tema.simge("katmanlar"))
        self.e_ayir = E(m, "Sesini ayır", self.sesi_ayir, "Ctrl+Shift+L", foto=False)
        self.e_ayir.setIcon(tema.simge("nota"))
        self.e_grupla = E(m, "Seçilenleri grupla", self.grupla, "Ctrl+G", foto=False)
        self.e_grupla.setToolTip("Seçili klipler, üstlerindeki seçili yazı ve katmanlarla birlikte tek klip olur")
        self.e_gir = E(m, "Grubun içini aç", lambda: self.gruba_gir(self.secili), "Ctrl+Return", foto=False)
        self.e_cik = E(m, "Gruptan çık", self.gruptan_cik, "Ctrl+Backspace", foto=False)
        self.e_coz = E(m, "Grubu dağıt", self.grubu_coz, "Ctrl+Shift+G", foto=False)
        g = m.addMenu(tema.simge("video"), "Çok kamera")
        self.e_kamera = E(g, "Seçili klipleri eşleştir", self.kamera_kur, foto=False)
        self.e_kamera.setToolTip("Aynı anı çeken videoları seslerinden eşleştirir; sonra 1, 2, 3... ile kamera değiştirirsin")
        g.addSeparator()
        for j in range(9):
            E(g, f"{j + 1}. kameraya geç", lambda j=j: self.kameraya_gec(j), str(j + 1))
        self.e_kayit = E(m, "Seslendirme kaydet ya da bitir", self.seslendir, "Ctrl+Shift+R")
        m.addSeparator()
        self.e_gizle, self.e_kilit = E(m, "Gizle ya da göster", lambda: self.hal_degis("gizli"), "Ctrl+Shift+H", foto=False), E(m, "Kilitle ya da kilidini aç", lambda: self.hal_degis("kilit"), "Ctrl+L", foto=False)
        self.e_gizle.setToolTip("Gizli öğe görünmez ve duyulmaz, ama yerinde durur")
        self.e_kilit.setToolTip("Kilitli öğe yanlışlıkla değişmez, taşınmaz, silinmez")
        g = m.addMenu("Hepsini gizle ya da göster")
        for ad, yazi in (("yazi", "Yazılar"), ("altyazi", "Altyazılar"), ("ust", "Üst katmanlar"), ("ses", "Müzikler ve sesler")):
            E(g, yazi, lambda ad=ad: self.turu_gizle(ad))
        m.addSeparator()
        self.klip_isleri += [E(m, "Çoğalt", self.oge_cogalt, "Ctrl+B", foto=False), E(m, "Sil", self.oge_sil, "Del", foto=False)]
        for e, r in zip(self.klip_isleri, ("sola_ok", "saga_ok", "kopyala", "sil")):
            e.setIcon(tema.simge(r))
        m = cubuk.addMenu("Ya&zı")
        self.e_yazi = E(m, "Yazı ekle", self.yazi_ekle, "T")
        g = m.addMenu(tema.simge("yazi"), "Hazır başlık")
        for ad in videoyazi.BASLIKLAR:
            E(g, ad, lambda a=ad: self.baslik_ekle(a))
        g = m.addMenu(tema.simge("sekil"), "Şekil ekle")
        for a, ad in videoyazi.SEKILLER.items():
            E(g, ad, lambda a=a: self.sekil_ekle(a))
        self.e_altyazi = E(m, "Altyazı ekle", lambda: self.yazi_ekle(True), "Shift+T")
        m.addSeparator()
        E(m, "Altyazı dosyası aç (SRT)...", self.srt_ac)
        self.e_srt = E(m, "Altyazıları kaydet (SRT)...", self.srt_kaydet, foto=False)
        m = cubuk.addMenu("&Oynatma")
        basa = E(m, "Başa dön", lambda: self.git(0), "Home")
        geri = E(m, "Bir kare geri", lambda: self.git(self.kare - 1), "Left")
        self.e_cal = E(m, "Oynat ya da duraklat", self.cal, "Space")
        self.e_cal.setAutoRepeat(False)
        ileri = E(m, "Bir kare ileri", lambda: self.git(self.kare + 1), "Right")
        sona = E(m, "Sona git", lambda: self.git(video.toplam(self.p) - 1), "End")
        m.addSeparator()
        E(m, "Bir saniye geri", lambda: self.git(self.kare - round(self.p["fps"])), "Shift+Left")
        E(m, "Bir saniye ileri", lambda: self.git(self.kare + round(self.p["fps"])), "Shift+Right")
        E(m, "Önceki klibin başı", lambda: self._klibe(-1), "Up")
        E(m, "Sonraki klibin başı", lambda: self._klibe(1), "Down")
        m = gorunum = cubuk.addMenu("&Görünüm")
        uzak, yakin = E(m, "Zaman çizgisini uzaklaştır", lambda: self.cizgi.yakinlas(1 / 1.4), "Ctrl+-"), E(m, "Zaman çizgisini yakınlaştır", lambda: self.cizgi.yakinlas(1.4), "Ctrl++")
        sigdir = E(m, "Tamamını sığdır", lambda: self.cizgi.yakinlas(0), "Ctrl+0")
        m.addSeparator()
        self.e_yan = E(m, "Bu kareyi yanda tut", self.yan_tut, "Y", secmeli=True)
        self.e_yan.setToolTip("Görünen kare önizlemenin yanında durur; başka klipleri onunla yan yana karşılaştırırsın")
        m.addSeparator()
        self.e_ikinci = E(m, "İkinci ekranda göster", self.ikinci_ekran, "Ctrl+F11", secmeli=True)
        self.e_ikinci.setToolTip("Video ikinci ekranı kaplar; tek ekran varsa ayrı bir pencerede açılır")
        self.e_hafif = E(m, "Ağır videolarda hafif kopya kullan", self.hafif_degistir, foto=False)
        self.e_hafif.setCheckable(True)
        self.e_hafif.setToolTip("4K gibi ağır videoların küçük bir kopyası arka planda hazırlanır; önizleme akıcı olur. Dışa aktarma özgün videoyu kullanır.")
        if self.VERI:
            self.hafif_ac = self._ayar().value("video/hafif", True, type=bool)
        self.e_hafif.setChecked(self.hafif_ac)
        self.arac_menu = m = cubuk.addMenu("&Yardım")
        E(m, "Video eğitimi", self.egitim, "F1", foto=False)

        for yer, L in ((self.kes_yeri, ((self.e_bol, "makas"), (self.e_bas_kirp, "bas_at"), (self.e_son_kirp, "son_at"))), (self.cal_yeri, ((basa, "basa"), (geri, "sola_ok"), (self.e_cal, "cal"), (ileri, "saga_ok"), (sona, "sona"))), (self.yakin_yeri, ((uzak, "uzaklas"), (yakin, "yakinlas"), (sigdir, "sigdir")))):
            for e, r in L:
                e.setIcon(tema.simge(r))
                e.setToolTip(f"{e.text()} ({e.shortcut().toString()})")
                b = QToolButton(autoRaise=True)
                b.setDefaultAction(e)
                b.setIconSize(QSize(18, 18))
                b.setFocusPolicy(Qt.TabFocus)
                yer.addWidget(b)
        aktar = self._ust_aktar(aktar)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        for e, ad, r in ((yeni, "Yeni", "yeni"), (ac, "Aç", "klasor"), (kaydet, "Kaydet", "kaydet"), (None, "", ""), (self.e_geri, "Geri", "geri"), (self.e_ileri, "İleri", "ileri"), (None, "", ""), (ekle, "Video ekle", "video"), (self.e_ust, "Üst katman", "katmanlar"), (self.e_yazi, "Yazı", "yazi"), (self.e_altyazi, "Altyazı", "alti"), (self.e_muzik, "Müzik", "nota")):
            if e is None:
                t.addSeparator()
                continue
            e.setIcon(tema.simge(r))
            e.setIconText(f" {ad}")
            e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString()})")
            t.addAction(e)
        b = QWidget(objectName="bosluk")
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        t.addWidget(b)
        self._gonder_dugmesi(t)
        t.addAction(aktar)
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(gorunum, t)

    # ================= proje ve geçmiş =================

    def _belge(self, p, ad, proje=None):
        self.dur()
        if self.kaynak:
            self.kaynak.close()
        self.p, self.ad, self.proje, self.kare, self.secili = p, ad, proje, 0, None
        self.yan_tut(False)
        self.kok, self.grup_yolu, self.grup_adi = p, [], None
        self.gecmis, self.sira = [paketle(p)], 0
        self.kayitli, self.kurtarilan = self.gecmis[0], None
        self.bozuk.clear()
        for yol, b in p["medya"].items():
            self._hazirla(yol, b)
        self._goster()
        self.cizgi.yakinlas(0)

    def yeni(self):
        if self.birakilabilir():
            self._belge(video.bos(), "Yeni video")

    def ac_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Proje aç", str(Path(self.proje).parent) if self.proje else "", f"Video projesi (*{video.UZANTI})")
        if yol:
            self.proje_yukle(yol)

    def proje_yukle(self, yol):
        """Projeyi açar; dosya video ise yeni projeye koyar."""
        if not self.birakilabilir():
            return
        yol = Path(yol)
        if yol.suffix.lower() in video.UZANTILAR:
            self._belge(video.bos(), "Yeni video")
            self.ekle([yol])
            return

        def ac():
            p, eksik = video.proje_oku(yol)
            self._belge(p, yol.name, str(yol))
            if eksik:
                QTimer.singleShot(0, self.kayiplari_bul)
        self._dene("Açılamadı", ac)

    def kayiplari_bul(self):
        """Yeri değişen dosyaları sorar ve projeyi yeni yerlerine bağlar."""
        if not videodosya.eksikler(self._butun()):
            self.statusBar().showMessage("Projedeki bütün dosyalar yerinde.", 5000)
            return
        d = videopencere.KayipDosyalar(self, self.kok, self._klasor())
        if d.exec_():
            self.yeniden_bagla(d.bulunan)

    def yeniden_bagla(self, bulunan):
        while self.grup_yolu:
            self.gruptan_cik()
        self.dur()
        self.adim()
        self.p = self.kok = videodosya.bagla(self.kok, bulunan)
        self.secili = None
        for yol, b in self.p["medya"].items():
            self._hazirla(yol, b)
        self.adim(False)
        n = len(videodosya.eksikler(self.p))
        self.statusBar().showMessage(f"{len(bulunan)} dosya bağlandı." + (f" {n} dosya hâlâ kayıp." if n else ""), 8000)

    def paketle_sor(self):
        """Projeyi kullandığı bütün dosyalarla yeni bir klasörde toplar."""
        self.adim()
        p = self._butun()
        klasor = QFileDialog.getExistingDirectory(self, f"Paketin konacağı klasör (yaklaşık {max(1, round(videodosya.boy(p) / 1e6))} MB)", str(self._klasor()))
        if klasor:
            self.paketle(klasor)

    def paketle(self, klasor):
        ad, p = Path(self.ad).stem, json.loads(json.dumps(self._butun()))
        hedef = dosya.bos_ad(Path(klasor) / f"{ad} paketi")
        self._siraya(hedef, lambda ilerle, durdu: bool(videodosya.paketle(hedef, p, ad, ilerle)))

    def kaydet(self, farkli=False):
        self.adim()
        yol = self.proje
        if farkli or not yol:
            yol, _ = QFileDialog.getSaveFileName(self, "Projeyi kaydet", yol or str(self._klasor() / f"{Path(self.ad).stem}{video.UZANTI}"), f"Video projesi (*{video.UZANTI})")
            if not yol:
                return False
            yol = yol if yol.lower().endswith(video.UZANTI) else yol + video.UZANTI
        if not self._dene("Kaydedilemedi", lambda: video.proje_yaz(yol, self._butun())):
            return False
        self.proje, self.ad, self.kayitli = yol, Path(yol).name, self.gecmis[self.sira]
        self.kurtarma_sil()
        self._baslik()
        self.statusBar().showMessage("Kaydedildi. Proje dosyası videoların yerini tutar, onları silme.", 6000)
        return True

    def _klasor(self):
        """Kaydetme pencerelerinin açıldığı yer: projenin ya da ilk videonun klasörü."""
        yol = self.proje or next((y for y, b in self.p["medya"].items() if not b.get("dizi") and not b.get("ayar")), None)
        return Path(yol).parent if yol and Path(yol).parent.is_dir() else Path.home()

    def adim(self, esle=True):
        """Değişikliği geçmişe yazar ve ekranı yeniler. esle: yazılar üstünde durdukları görüntüyü izlesin."""
        self.ses_t.stop()
        m = paketle(self._butun())
        if m != self.gecmis[self.sira]:
            eski = self._gorunum(paketi_ac(self.gecmis[self.sira]))[0]
            if video.kilidi_bozan(eski, self.p):
                self._durumu_yukle()
                self._kilitli_de()
                return
            if esle and self.p["yazilar"] and video.dizilis(eski) != video.dizilis(self.p):
                silinen = video.esle(eski, self.p)
                m = paketle(self._butun())
                if silinen:
                    self.statusBar().showMessage(f"Atılan görüntünün üstündeki {silinen} yazı da silindi. Geri al ile döner.", 8000)
            self._gecmise_yaz(m)
            self._goster()

    def _gecmise_yaz(self, m):
        self.gecmis = [*self.gecmis[:self.sira + 1], m][-GECMIS_COK:]
        self.sira = len(self.gecmis) - 1

    def gecmise_git(self, yon):
        self.adim()
        if 0 <= self.sira + yon < len(self.gecmis):
            self.sira += yon
            self._durumu_yukle()

    def _durumu_yukle(self):
        """Geçmişin durduğu adımı projeye geri koyar."""
        self.kok = paketi_ac(self.gecmis[self.sira])
        self.p, derinlik, self.grup_adi = self._gorunum(self.kok)
        del self.grup_yolu[derinlik:]
        self._goster()

    def _kilitli_de(self):
        self.statusBar().showMessage("Bu öğe kilitli. Değiştirmek için önce kilidini aç (Ctrl+L).", 6000)

    def hal_degis(self, ad):
        """Seçili öğeleri gizler ya da kilitler; hepsi öyleyse açar."""
        self.adim()
        L = self.secilenler()
        if L:
            video.hal_yaz(self.p, L, ad, not all(video.oge_bul(self.p, no)[1].get(ad) for no in L))
            self.adim(False)

    def turu_gizle(self, tur):
        """Bir türün hepsini gizler; hepsi gizliyse gösterir."""
        self.adim()
        L = [k for k in self.p["yazilar" if tur in ("yazi", "altyazi") else video.LISTELER[tur]] if tur not in ("yazi", "altyazi") or k["altyazi"] == (tur == "altyazi")]
        video.hal_yaz(self.p, [k["no"] for k in L], "gizli", not all(k.get("gizli") for k in L))
        self.adim(False)

    # ================= gruplar =================

    def _gorunum(self, kok):
        """(içinde durulan grubun projesi, kaç grup içeride olduğu, grubun medya adı); grup o projede yoksa bulunabilen en içteki."""
        p, yol = kok, None
        for i, (no, _) in enumerate(self.grup_yolu):
            k = next((k for k in p["klipler"] + p["ustler"] if k["no"] == no), None)
            if not k or not kok["medya"][k["yol"]].get("dizi"):
                return p, i, yol
            yol = k["yol"]
            p = videogrup.ac(kok["medya"], yol)
        return p, len(self.grup_yolu), yol

    def _butun(self):
        """Bütün proje; içinde durulan grupta yapılan değişiklik yerine işlenmiş olarak."""
        if not self.grup_yolu:
            self.kok = self.p
        elif json.dumps(ic := videogrup.icerik(self.p)) != json.dumps(self.p["medya"][self.grup_adi]["dizi"]):
            self.grup_adi = videogrup.degistir(self.kok, self.grup_adi, ic)
        return self.kok

    def grupla(self):
        self.dur()
        self.adim()
        k = videogrup.grupla(self.p, set(self.secilenler()))
        if k:
            self._birlikte_sec(k["no"], [k["no"]])
            self.adim(False)
            self.statusBar().showMessage("Tek klip oldu. Çift tıklayınca içi açılır.", 8000)
        else:
            self.statusBar().showMessage("Önce gruplanacak klipleri seç: Ctrl basılıyken tıkla.", 6000)

    # ================= çok kamera =================

    def kamera_kur(self):
        """Seçili klipleri arka planda seslerinden eşleştirir."""
        self.dur()
        self.adim()
        L = [k for k, _ in video.baslangiclar(self.p) if k["no"] in self.secilenler()]
        if not 2 <= len(L) <= 9 or len({k["yol"] for k in L}) < len(L):
            QMessageBox.information(self, "Çok kamera", "Aynı anı çeken 2 ile 9 arası videoyu zaman çizgisine koy ve hepsini Ctrl ile tıklayıp seç. İlkinin sesi kullanılır.")
        elif not all(videokamera.uygun(self.p, k) for k in L):
            QMessageBox.information(self, "Çok kamera", "Fotoğraf, grup ve hızı değiştirilmiş klip eşleştirilemez.")
        else:
            self.statusBar().showMessage("Videoların sesleri eşleştiriliyor...")
            K = [(k["yol"], self.p["medya"][k["yol"]]["ses"]) for k in L]
            self.ses_isci.ekle(("kamera", [k["no"] for k in L]), lambda: videokamera.esles(self.depo, K, self.kapaniyor.is_set))

    def _kameralar_eslesti(self, nolar, L):
        self.statusBar().clearMessage()
        if L is None or not all(video.klip_bul(self.p, no) for no in nolar):  # bu arada klip silindi ya da başka gruba geçildi
            return
        self.adim()
        yok = [video.adi(self.p["medya"], video.klip_bul(self.p, no)[0]["yol"]) for no, s in zip(nolar, L) if s is None]
        k = videokamera.kur(self.p, nolar, L)
        self._birlikte_sec(k["no"], [k["no"]])
        self.kare = video.klip_bul(self.p, k["no"])[1]
        self.adim(False)
        if yok:
            QMessageBox.information(self, "Sesten eşleşmeyen var", "Şunların sesi ilk videonunkine benzetilemedi: " + ", ".join(yok) + ".\n\nBunlarda kliplerin başları aynı an sayıldı. Tutmuyorsa geri al, kliplerin başını aynı ana (örneğin bir el çırpmasına) kırpıp yeniden eşleştir.")
        else:
            self.statusBar().showMessage("Kameralar eşleşti. Oynat, 1, 2, 3... ile kamera değiştir.", 8000)

    def kameraya_gec(self, j):
        x = video.bul(self.p, self.kare)
        t = videokamera.takim(self.p, x and x[0])
        if not t or j >= len(t[0]):
            return
        if not self.caliyor:
            self.adim()
        try:
            k = videokamera.gec(self.p, self.kare, j)
        except ValueError as e:
            self.statusBar().showMessage(str(e), 4000)
            return
        if k and self.caliyor:  # oynatma durmadan sürer; her geçiş ayrı geri alınır
            self._canli(True)
            self.ses_t.stop()
            self._gecmise_yaz(paketle(self._butun()))
            self.e_geri.setEnabled(True)
        elif k:
            self.secili = k["no"]
            self.adim(False)
        self._kameralari_goster()

    def _kamera_duzelt(self, v):
        x = video.bul(self.p, self.kare)
        if x and videokamera.takim(self.p, x[0]):
            videokamera.duzelt(self.p, x[0], int(v))
            self._canli(True)

    def _kameralari_goster(self):
        """Çubuğun durduğu yerdeki kameraların görüntüsü; görünen kamera işaretli."""
        x = video.bul(self.p, self.kare)
        t = videokamera.takim(self.p, x and x[0])
        self.kamera_kart.setVisible(bool(t))
        if not t:
            return
        L, simdi = t
        while len(self.kamera_dugmeler) < len(L):
            j, o = len(self.kamera_dugmeler), QToolButton()
            o.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            o.setCheckable(True)
            o.setIconSize(QSize(92, 52))
            o.setFocusPolicy(Qt.TabFocus)
            o.clicked.connect(lambda _, j=j: (self.kameraya_gec(j), self._kameralari_goster()))
            self.kamera_yer.addWidget(o, j // 2, j % 2)
            self.kamera_dugmeler.append(o)
        for j, o in enumerate(self.kamera_dugmeler):
            o.setVisible(j < len(L))
            if j >= len(L):
                continue
            yol = L[j]["yol"]
            an, kucuk = videokamera.ani(self.p, x[0], self.kare - x[1], j), self.kucukler.get(yol)
            im = kucuk[1][min(len(kucuk[1]) - 1, int(an / kucuk[0]))] if an is not None and kucuk and kucuk[1] else None
            if o.property("resim") != (anahtar_ := im.cacheKey() if im else 0):
                o.setProperty("resim", anahtar_)
                o.setIcon(QIcon(QPixmap.fromImage(im)) if im else tema.simge("video", tema.YAZI2))
            ad = video.adi(self.p["medya"], yol)
            o.setText(o.fontMetrics().elidedText(f"{j + 1}  {ad}", Qt.ElideMiddle, 96))
            o.setToolTip(ad if an is not None else f"{ad}: o sırada kayıtta değil")
            o.setAccessibleName(f"{j + 1}. kamera, {ad}")
            o.setEnabled(an is not None)
            o.setChecked(j == simdi)
        self.kamera_ince.yaz(L[simdi]["ince"])

    def grubu_coz(self):
        self.dur()
        self.adim()
        L = videogrup.coz(self.p, self.secili)
        if L:
            self._birlikte_sec(L[0], L)
            self.adim(False)
        else:
            QMessageBox.information(self, "Dağıtılamadı", "Grubun ucu kırpılmış, hızı değişmiş ya da grup bölünmüş. İçini açıp düzenleyebilirsin.")

    def gruba_gir(self, no):
        """Grup olan klibin içini düzenlemeye açar."""
        x = video.oge_bul(self.p, no) if no else None
        if not x or "yol" not in x[1] or not self.p["medya"][x[1]["yol"]].get("dizi"):
            return
        self.dur()
        self.adim()
        _, k, n = video.oge_bul(self.p, no)
        a = min(max(0, self.kare - n), k["kare"] - 1)
        self.grup_yolu.append((no, self.kare))
        t = video.kare_ani(self.p, k, a)
        self.p, _, self.grup_adi = self._gorunum(self.kok)
        self.kare, self.secili = int(t * self.p["fps"] + 0.01), None
        self._goster()
        self.cizgi.yakinlas(0)

    def gruptan_cik(self):
        """Bir dıştaki zaman çizgisine döner; yapılan değişiklik grubun kullanıldığı her yerde görünür."""
        if not self.grup_yolu:
            return
        self.dur()
        self.adim()
        self.secili, self.kare = self.grup_yolu.pop()
        self.p, _, self.grup_adi = self._gorunum(self.kok)
        self._goster()
        self.cizgi.yakinlas(0)

    def _goster(self):
        """Projeyi bütün ekrana ve çalan sese geçirir."""
        p = self.anlik = json.loads(json.dumps(self.p))  # iş parçacıkları değişmeyen kopyayı okur
        dolu, n = bool(p["klipler"]), video.toplam(p)
        if self.secili and not video.oge_bul(p, self.secili):
            self.secili = None
        self.depo.medya.update(p["medya"])
        for yol in {k["yol"] for k in p["klipler"] + p["ustler"] if p["medya"][k["yol"]].get("dizi")}:
            self._hazirla(yol, p["medya"][yol])
        self.grup_serit.setVisible(bool(self.grup_yolu))
        if self.grup_yolu:
            self.grup_yazi.setText(f"{video.adi(p['medya'], self.grup_adi)} düzenleniyor. Değişiklik, grubun kullanıldığı her yerde görünür.")
        self.calinan.p = p
        self._hizlilari_hazirla()
        self._titreme_olc()
        self.kare = max(0, min(self.kare, n - 1))
        if self.caliyor:
            self.dur()
        if self.secili != self.cizgi.secili:  # yeni eklenen tek başına seçilir
            self.cizgi.grup = set()
        self.cizgi.secili = self.secili
        self.cizgi.grup = {no for no in self.cizgi.grup if no != self.secili and video.oge_bul(p, no)}
        self.cizgi.yaz(p)
        self.cizgi.kareyi_yaz(self.kare)
        self._kaydirma_goster()
        for e in self.foto_araclari:
            e.setEnabled(dolu)
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        self.bos_ekran.setVisible(not dolu)
        self.sure.setText(f"/ {sure_yazi(n, p['fps'])}")
        self._liste_goster()
        self._panel_goster()
        self._zaman_goster()
        if dolu:
            self._kare_iste()
        else:
            self.ekran.goster(None)
        self._baslik()

    def _baslik(self):
        self.setWindowTitle(f"{'• ' if self.kaydedilmemis_mi() else ''}{self.ad} - {self.AD}" if self.p["klipler"] or self.proje else self.AD)

    def _liste_goster(self):
        if [self.liste.item(i).data(Qt.UserRole) for i in range(self.liste.count())] != (medya := [y for y in self.p["medya"] if y != video.AYAR]):
            self.liste.clear()
            for yol in medya:
                o = QListWidgetItem(video.adi(self.p["medya"], yol))
                o.setData(Qt.UserRole, yol)
                o.setToolTip("Grup. Çift tıklayınca zaman çizgisinin sonuna eklenir." if self.p["medya"][yol].get("dizi") else yol)
                self.liste.addItem(o)
                self._simge_koy(o)
        self._listeyi_suz()

    def _listeyi_suz(self):
        """Aranan ada ve seçilen türe uymayanları gizler; birkaç dosyadan azında arama kutusu görünmez."""
        medya, tur = self.p["medya"], self.suz.currentData()
        self.suz_yeri.setVisible(self.liste.count() > 5 or bool(tur or self.ara.text()) or any(b.get("etiket") for b in medya.values()))
        aranan, kullanilan = self.ara.text().casefold().split(), set(videodosya.kullanilan(self._butun())) if tur == "bos" else ()
        for i in range(self.liste.count()):
            o = self.liste.item(i)
            yol = o.data(Qt.UserRole)
            b, ad = medya.get(yol, {}), video.adi(medya, yol)
            etiket = b.get("etiket", "")
            o.setText(f"{ad}\n{etiket}" if etiket else ad)
            uyar = not tur or yol not in kullanilan if tur in ("", "bos") else not any(b.get(a) for a in ("resim", "muzik", "dizi")) if tur == "video" else bool(b.get(tur))
            o.setHidden(not uyar or not all(x in f"{ad} {etiket}".casefold() for x in aranan))

    def _secilen_dosya(self):
        """Listede seçili, parçası seçilebilecek video; yoksa None."""
        o = self.liste.currentItem()
        yol = o and o.isSelected() and o.data(Qt.UserRole)
        return yol if yol and yol in self.p["medya"] and not self.p["medya"][yol].get("muzik") else None

    def _liste_menusu(self, yer):
        o = self.liste.itemAt(yer)
        if not o:
            return
        yol, m = o.data(Qt.UserRole), QMenu(self)
        b = self.p["medya"][yol]
        if not b.get("muzik"):
            m.addAction("Parça seç...", lambda: self.kaynak_ac(yol))
        m.addAction("Çubuğun durduğu yere ekle" if b.get("muzik") else "Sona ekle", lambda: self.klip_koy(yol))
        if not b.get("dizi"):
            m.addAction("Etiket ver...", lambda: self.etiket_sor(yol))
        m.addSeparator()
        sil = m.addAction("Listeden çıkar", lambda: self.listeden_cikar(yol))
        sil.setEnabled(yol not in videodosya.kullanilan(self._butun()))
        sil.setToolTip("Yalnız zaman çizgisinde kullanılmayanlar çıkarılır; dosyanın kendisi silinmez")
        m.exec_(self.liste.viewport().mapToGlobal(yer))

    def etiket_sor(self, yol):
        ad, tamam = QInputDialog.getText(self, "Etiket", "Bu dosyayı nasıl bulmak istersin? (kamera adı, sahne, çekim...)", text=self.p["medya"][yol].get("etiket", ""))
        if tamam:
            self.etiketle(yol, ad)

    def etiketle(self, yol, ad):
        b = {**self.p["medya"][yol], "etiket": ad.strip()[:60]}
        self.p["medya"][yol] = b if b["etiket"] else {a: v for a, v in b.items() if a != "etiket"}
        self.adim(False)

    def listeden_cikar(self, yol):
        self._butun()["medya"].pop(yol)
        self.adim(False)

    def kaynak_ac(self, yol):
        """Listedeki videoyu ayrı pencerede açar; oradan seçilen parça zaman çizgisine konur."""
        if yol:
            self.dur()
            if self.kaynak:
                self.kaynak.close()
            k = self.kaynak = videokaynak.Kaynak(self, yol)
            k.secildi.connect(self.parca_koy)
            k.finished.connect(lambda _, k=k: setattr(self, "kaynak", None) if self.kaynak is k else None)
            k.show()

    def parca_koy(self, yol, bas, son, ne, nereye):
        """Kaynağın bas ile son saniyeleri arasını zaman çizgisine koyar. ne: videokaynak.HEDEFLER; nereye: videokaynak.YERLER."""
        self.dur()
        self.adim()
        p, kare = self.p, max(1, round((son - bas) * self.p["fps"]))
        if yol not in p["medya"]:
            return
        if not p["klipler"] and (ne == "ses" or nereye == "katman"):
            self.statusBar().showMessage("Önce zaman çizgisine bir klip koy.", 5000)
            return
        i = self.kare if p["klipler"] else 0
        if nereye != "katman" and i == video.toplam(p) - 1:  # çubuk en sonda: sonuna eklemek istiyor
            i += 1
        if ne == "ses":
            k = video.ses_ekle(p, min(i, self.kare), yol, bas, min(kare, max(1, video.toplam(p) - i)))
        elif nereye == "katman":
            k = video.ust_ekle(p, i, yol, p["medya"][yol])
            k.update(bas=bas, kare=kare)
        elif nereye == "sona" or not p["klipler"]:
            k = video.klip_ekle(p, yol, p["medya"][yol])
            k.update(bas=bas, kare=max(1, round((son - bas) * p["fps"])))
        else:
            k = (video.araya_koy if nereye == "araya" else video.uzerine_yaz)(p, i, yol, bas, kare)
        if k is None:
            self.statusBar().showMessage("Burası bir geçişin ortasında. Çubuğu biraz uzağa götür.", 5000)
            return
        if ne == "goruntu":
            k["ses"] = 0.0
        self.secili = k["no"]
        self.adim(nereye != "ustune")
        if nereye in ("araya", "ustune") and ne != "ses":  # sıradaki parça bunun ardına gelsin
            self.git(min(i + k["kare"], video.toplam(p) - 1))

    def _simge_koy(self, o):
        kucuk = self.kucukler.get(o.data(Qt.UserRole))
        ses_mi = o.data(Qt.UserRole) in self.p["medya"] and self.p["medya"][o.data(Qt.UserRole)].get("muzik")
        o.setIcon(QIcon(QPixmap.fromImage(kucuk[1][0])) if kucuk and kucuk[1] else tema.simge("nota" if ses_mi else "video", tema.YAZI2))

    def _panel_goster(self):
        k, p = self.klip(), self.p
        y, s = self.yazi(), self.muzik()
        self.muzik_kart.setVisible(bool(s))
        sesli = s or k and p["medya"][k["yol"]]["ses"] and k["hiz"] and k
        self.ses_kart.setVisible(bool(sesli))
        if sesli:
            self._fx_goster(sesli)
        if s:
            self.m_ad.setText(self.m_ad.fontMetrics().elidedText(video.adi(p["medya"], s["yol"]), Qt.ElideMiddle, 250))
            self.m_ad.setToolTip(s["yol"])
            self.m_bilgi.setText(self.bozuk.get(s["yol"]) or sure_yazi(s["kare"], p["fps"]))
            for o, v in ((self.m_gir, s["ses_gir"] * 10), (self.m_cik, s["ses_cik"] * 10)):
                o.yaz(v)
            self.m_kis.setChecked(s["kis"])
            self.m_soz.setChecked(bool(s.get("soz")))
            for o in (self.m_kis, self.m_uydur):
                o.setVisible(not s.get("soz"))
        grup = bool(k and p["medya"][k["yol"]].get("dizi"))
        self.e_grupla.setEnabled(any(video.klip_bul(p, no) for no in self.secilenler()))
        self.e_kamera.setEnabled(sum(bool(video.klip_bul(p, no)) for no in self.secilenler()) > 1)
        self.e_gir.setEnabled(grup)
        self.e_coz.setEnabled(grup and not self.ust())
        self.e_cik.setEnabled(bool(self.grup_yolu))
        self.e_ayir.setEnabled(bool(k and video.sesli(k) and k["hiz"] == 1 and not video.ozel_hiz(k) and p["medya"][k["yol"]]["ses"]))
        for o in (self.klip_kart, *self.klip_kartlari):
            o.setVisible(bool(k))
        u = self.ust()
        self.gecis_kart.setVisible(bool(k and not u))
        self.ust_kart.setVisible(bool(u))
        ayar = bool(u and u["yol"] == video.AYAR)
        self.perde_kart.setVisible(bool(u and not ayar))
        self.goruntu_kart.setVisible(bool(k and not ayar))
        for ad, o in self.yer_kaydiricilari.items():
            o.parentWidget().setVisible(ad == "opak" or not ayar)
        self.yer_ipucu.setVisible(not ayar)
        self.mod_satiri.setVisible(not ayar)
        self.gorunum_satirlari.setVisible(bool(k and not u))
        self.e_uste.setText("Sıradaki klipler arasına al" if u else "Üst katmana taşı")
        self.e_uste.setEnabled(bool(u and not ayar or k and not u and len(p["klipler"]) > 1))
        for e, ad in zip(self.klip_isleri, ("Arkaya gönder", "Öne getir") if u else ("Öne al", "Arkaya al")):
            e.setText(ad)
        if u:
            self.mod_k.setCurrentIndex(self.mod_k.findData(u["mod"]))
            self.belir_k.yaz(u["belir"] * 10)
            self.kaybol_k.yaz(u["kaybol"] * 10)
            self.perde_k.setChecked(u["perde"])
            self.perde_ayar.setVisible(u["perde"])
            self.perde_renk.ayarla(u["perde_renk"])
            for ad, o in self.perde_kaydiricilari.items():
                o.yaz(u[ad])
        self.oran_k.setCurrentIndex(self.oran_k.findData(p["oran"]))
        self.karart_k.setChecked(p["karart"])
        kanallar = {video.ses_kanali(p, o) for o in p["klipler"] + p["ustler"] + p["sesler"] if p["medya"][o["yol"]]["ses"]}
        for a, o in self.karisim_k.items():
            o.yaz(p["karisim"][a] * 100)
            o.setVisible(a in kanallar)
        self.duzey_d.setText(f"Ses yüksekliği ({p['duzey']:+.1f} dB)..." if p["duzey"] else "Ses yüksekliğini ölç...")
        self.yazi_kart.setVisible(bool(y))
        for i, e in enumerate(self.klip_isleri):
            e.setEnabled(bool(k or (y or s) and i > 1))
        for e in (self.e_gizle, self.e_kilit):
            e.setEnabled(bool(k or y or s))
        self.e_srt.setEnabled(any(x["altyazi"] for x in p["yazilar"]))
        if y:
            self._yazi_goster(y)
        self._cerceve_goster()
        self._anahtar_goster()
        if k:
            b, ad_ = p["medya"][k["yol"]], "Ayar katmanı" if ayar else video.adi(p["medya"], k["yol"])
            self.klip_ad.setText(self.klip_ad.fontMetrics().elidedText(ad_, Qt.ElideMiddle, 250))
            self.klip_ad.setToolTip("" if b.get("dizi") else k["yol"])
            ses = "" if b["ses"] or b.get("resim") else "\nSesi yok"
            self.klip_bilgi.setText(f"{sure_yazi(k['kare'], p['fps'])}" + ("" if ayar else f"   {b['en']} × {b['boy']}") + ("" if ayar else "   Fotoğraf" if b.get("resim") else f"   {b['fps']:.4g} kare{ses}") + (f"\n{self.bozuk[k['yol']]}" if k["yol"] in self.bozuk else ""))
            for o in (self.ses_satir, self.gir_k, self.cik_k, self.once_k, self.sonra_k):
                o.setVisible(b["ses"] and bool(k["hiz"]))
            self.gir_k.yaz(k["ses_gir"] * 10)
            self.cik_k.yaz(k["ses_cik"] * 10)
            self.once_k.yaz(k["ses_once"] * 10)
            self.sonra_k.yaz(k["ses_sonra"] * 10)
            for o in (self.hiz_satiri, self.ters_k):
                o.setVisible(not video.sinirsiz(p, k))
            self.ters_k.setChecked(k["ters"])
            self.akis_k.setChecked(k["akis"])
            self.akis_k.setVisible(not video.duran(b) and not b.get("dizi") and (k["akis"] or k["hiz"] < 1 or "hiz" in k["anahtar"] or b["fps"] < p["fps"] - 1))
            self.gecis_k.yaz(k["gecis_sure"] * 10)
            for ad, o in self.klip_kutulari.items():
                o.setCurrentIndex(o.findData(k[ad]))
            self.ayna_k.setChecked(k["ayna"])
            self.sabit_k.setVisible(not video.duran(b))
            self.kadraj_d.setVisible(not video.duran(b) and "yer" not in k)
            self.sabit_k.yaz(k["sabit"])
            self.gorunum_k.setCurrentIndex(0)
            ilk = p["klipler"] and k is p["klipler"][0]
            self.gecis_ipucu.setText("İlk klip: video siyahtan açılır." if ilk else "Bu klibe, öncekinin sonuna binerek girilir.")
            self._bagli_goster(k)
        self.proje_bilgi.setText(f"{p['en']} × {p['boy']}, saniyede {p['fps']:g} kare" if p["klipler"] else "Boyu ekleyeceğin ilk videodan gelir.")

    def _kaydirma_goster(self):
        c, k = self.cizgi, self.kay
        k.blockSignals(True)
        k.setRange(0, max(0, round((video.toplam(self.p) + 60 / c.olcek - c.sigan()) * 10)))
        k.setPageStep(round(c.sigan() * 10))
        k.setSingleStep(max(1, round(c.sigan())))
        k.setValue(round(c.sol * 10))
        k.blockSignals(False)

    # ================= videoları alma =================

    def ekle_sor(self):
        yollar, _ = QFileDialog.getOpenFileNames(self, "Video ekle", str(self._klasor()) if self.p["medya"] else "", "Videolar ve fotoğraflar ({})".format(" ".join("*" + u for u in video.UZANTILAR + video.RESIMLER)))
        self.ekle(yollar)

    def ekle(self, yollar):
        """Videoları sırayla açar; her biri açılınca zaman çizgisinin sonuna gelir."""
        for yol in yollar:
            yol = str(yol)
            self.bekleyen += 1
            if Path(yol).suffix.lower() in video.SESLER:
                self.ses_isci.ekle(("muzik", yol), lambda y=yol: self.depo.bilgi(y))
            else:
                self.isci.ekle(("bilgi", yol), lambda y=yol: video.bilgi(y))
        if yollar:
            self.statusBar().showMessage("Açılıyor...")

    def ust_sor(self):
        yollar, _ = QFileDialog.getOpenFileNames(self, "Üst katman ekle", str(self._klasor()), "Videolar ve fotoğraflar ({})".format(" ".join("*" + u for u in video.UZANTILAR + video.RESIMLER)))
        for yol in yollar:
            self.bekleyen += 1
            self.isci.ekle(("ust", yol), lambda y=yol: video.bilgi(y))

    def dizi_sor(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Dizinin ilk resmini seç", str(self._klasor()), "Resimler ({})".format(" ".join("*" + u for u in video.RESIMLER)))
        if yol:
            fps, tamam = QInputDialog.getDouble(self, "Resim dizisi", "Saniyede kaç resim gösterilsin?", self.p["fps"] if self.p["klipler"] else 25, 1, 120, 2)
            if tamam:
                self.dizi_ekle(yol, fps)

    def dizi_ekle(self, yol, fps):
        """Numaralı resimleri tek video gibi ekler."""
        yol = str(Path(yol))
        if yol in self.p["medya"] and not self.p["medya"][yol].get("sira"):
            QMessageBox.warning(self, "Eklenemedi", "Bu resim projede fotoğraf olarak duruyor. Önce onu listeden çıkar.")
            return
        self.bekleyen += 1
        self.isci.ekle(("bilgi", yol), lambda: videodizi.bilgi(yol, fps))

    def program_aktar_sor(self):
        self.adim()
        yol, tur = QFileDialog.getSaveFileName(self, "Başka programa aktar", str(dosya.bos_ad(self._klasor() / f"{Path(self.ad).stem}.xml")), "XML: katmanlar ve sesle (*.xml);;EDL: yalnız ana sıra (*.edl)")
        if yol:
            self.programa_aktar(yol if Path(yol).suffix.lower() in (".xml", ".edl") else yol + (".edl" if "edl" in tur else ".xml"))

    def programa_aktar(self, yol):
        if self._dene("Kaydedilemedi", lambda: videodizi.aktar(yol, self._butun(), Path(self.ad).stem)):
            self.bildir(f"✓ {Path(yol).name}", yol)
            self.statusBar().showMessage("Kesmeler, sıra, geçiş yerleri, hız ve ses düzeyi aktarıldı. Renk, efekt ve yazılar gitmez.", 12000)

    def ayar_ekle(self):
        """Çubuğun durduğu yerden başlayan ayar katmanı: altındaki her şeye renk ve efekt uygular."""
        self.secili = video.ayar_ekle(self.p, self.kare)["no"]
        self.adim()
        self.statusBar().showMessage("Bu katmanın rengi ve efektleri altındaki bütün görüntüye uygulanır.", 8000)

    def uste_tasi(self):
        """Klibi üst katmana, üst katmandakini sıradaki klipler arasına taşır."""
        k = self.klip()
        yeni = video.alta_al(self.p, k) if self.ust() else video.uste_al(self.p, k)
        if yeni:
            self.secili = yeni["no"]
            self.adim()

    def _is_bitti(self, etiket, x):
        tur, yol = etiket
        if tur == "izle":
            self._maske_izlendi(*yol, x)
            return
        if tur == "uzun":
            self._uzun_bitti()
            if x is not None:
                yol(x)
            return
        if tur == "titreme":
            self._titreme_olculdu()
            return
        if tur == "ust":
            self.bozuk.pop(yol, None)
            if self.p["klipler"]:
                self.secili = video.ust_ekle(self.p, self.kare, yol, x)["no"]
                self._hazirla(yol, x)
                self.adim()
            self._biri_acildi()
            return
        if tur == "bilgi":
            ilk = not self.p["klipler"]
            self.secili = video.klip_ekle(self.p, yol, x)["no"]
            self.bozuk.pop(yol, None)
            self._hazirla(yol, x)
            self.adim()
            if ilk or video.toplam(self.p) * self.cizgi.olcek > self.cizgi.width():
                self.cizgi.yakinlas(0)
            self._biri_acildi()
        elif tur == "kucuk":
            self.kucukler[yol] = x
            for i in range(self.liste.count()):
                if self.liste.item(i).data(Qt.UserRole) == yol:
                    self._simge_koy(self.liste.item(i))
            self.cizgi.tazele()
            self._kameralari_goster()

    def _ses_olmadi(self, etiket, m):
        if etiket[0] == "muzik":
            self.acilamayan.append(f"{Path(etiket[1]).name}: {m}")
            self._biri_acildi()
        else:
            yol = etiket[0] if isinstance(etiket, tuple) else etiket
            self.statusBar().showMessage(f"{Path(yol).name}: sesi okunamadı. {m}", 10000)

    def _is_olmadi(self, etiket, m):
        tur, yol = etiket
        if tur == "izle":
            self._izleme_bitti()
            self.statusBar().showMessage(f"Maske izleyemedi: {m}", 10000)
        elif tur == "uzun":
            self._uzun_bitti()
            self.statusBar().showMessage(f"Olmadı: {m}", 10000)
        elif tur == "titreme":
            self._titreme_olculdu(False)
            self.statusBar().showMessage(f"Titreme ölçülemedi: {m}", 10000)
        elif tur in ("bilgi", "ust"):
            self.acilamayan.append(f"{Path(yol).name}: {m}")
            self._biri_acildi()
        else:
            self.bozuk[yol] = m
            self.cizgi.tazele()
            self._panel_goster()

    def _biri_acildi(self):
        self.bekleyen -= 1
        if self.bekleyen:
            return
        self.statusBar().clearMessage()
        L, self.acilamayan = self.acilamayan, []
        if L:
            QMessageBox.warning(self, "Açılamayan videolar", "\n\n".join(L[:8]))

    def _hazirla(self, yol, b):
        """Küçük resimleri ve sesi arka planda hazırlar."""
        if yol not in self.kucukler and not b.get("muzik") and not b.get("ayar"):
            self.kucukler[yol] = None
            self.isci.ekle(("kucuk", yol), lambda m=dict(self.p["medya"]): kucukler(yol, b, m))
        if b["ses"] and yol not in self.tepeler:
            self.tepeler[yol] = None
            self.ses_isci.ekle(yol, lambda: tepeler(self.depo.coz(yol)))
        self._hafif_hazirla(yol, b)

    def _ayar(self):
        return QSettings(str(self.VERI / "ayarlar.ini"), QSettings.IniFormat)

    def hafif_degistir(self):
        self.hafif_ac = self.e_hafif.isChecked()
        if self.VERI:
            self._ayar().setValue("video/hafif", self.hafif_ac)
        if self.hafif_ac:
            for yol, b in self.p["medya"].items():
                self._hafif_hazirla(yol, b)
        else:
            self.kare_isci.hafif.clear()
            self.hafifler.clear()
            self.hafif_isci.bosalt()
        self._kare_iste()

    def _hafif_hazirla(self, yol, b):
        if not self.hafif_ac or yol in self.hafifler or not videohafif.agir(b):
            return
        self.hafifler.add(yol)
        klasor = self.VERI / "hafif" if self.VERI else self.depo.ac() / "hafif"
        self.hafif_isci.ekle(yol, lambda: videohafif.hazirla(klasor, yol, b, lambda o: self.hafif_ac and not self.kapaniyor.is_set()))
        self.statusBar().showMessage(f"{Path(yol).name} ağır bir video. Önizleme akıcı olsun diye arka planda hafif kopyası hazırlanıyor.", 8000)

    def _hafif_geldi(self, yol, x):
        if x and self.hafif_ac:
            self.kare_isci.hafif[yol] = x
            self.statusBar().showMessage(f"{Path(yol).name} için hafif kopya hazır.", 5000)
            if not self.caliyor:
                self._kare_iste()

    def _titreme_olc(self):
        """Titremesi giderilecek kliplerin kamera hareketini parça parça, arka planda ölçer."""
        L = video.titreme_parcalari(self.p)
        if L and not self.olculen:
            self.olculen = L[0]
            self.statusBar().showMessage(f"Titreme ölçülüyor, kalan {len(L)} parça")
            yol, i = L[0]
            b, dur = dict(self.p["medya"][yol]), self.kapaniyor.is_set
            self.isci.ekle(("titreme", yol), lambda: videosabit.olc(yol, b, i, dur))

    def _titreme_olculdu(self, oldu=True):
        self.olculen = None
        if video.titreme_parcalari(self.p) and oldu:
            self._titreme_olc()
        else:
            self.statusBar().clearMessage()
        self._kare_iste(self.caliyor)

    def _hizlilari_hazirla(self):
        """Hızı ya da ses ayarları değişen seslerin yeni hâlini arka planda hazırlar."""
        kullanilan = set(self.p["medya"])
        for k in self.p["klipler"] + self.p["ustler"] + self.p["sesler"]:
            if not self.p["medya"][k["yol"]]["ses"]:
                continue
            hiz, fx = k.get("hiz", 1), video.islenmis_ses(k)
            if fx:
                kullanilan.add(fx)
            for ad, f in (((k["yol"], hiz) if hiz not in (0, 1) else None, self.depo.hizli), (fx, self.depo.efektli)):
                if ad and ad not in self.hizlananlar:
                    self.hizlananlar.add(ad)
                    self.ses_isci.ekle(ad, lambda a=ad, f=f: f(*a))
        self.hizlananlar = {a for a in self.hizlananlar if len(a) < 3 or a in kullanilan}
        for ad in self.depo.birak(kullanilan):  # geri alınca yeniden hazırlanabilsin
            self.hizlananlar.discard(ad)
            self.tepeler.pop(ad, None)

    def _ses_geldi(self, yol, t):
        if isinstance(yol, tuple):
            if yol[0] == "kamera":
                self._kameralar_eslesti(yol[1], t)
            elif yol[0] == "muzik":
                self.p["medya"][yol[1]] = t
                self.bozuk.pop(yol[1], None)
                self._hazirla(yol[1], t)
                self.muzik_koy(yol[1])
                self._biri_acildi()
            return
        self.tepeler[yol] = t
        self.cizgi.tazele()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and all(Path(u.toLocalFile()).suffix.lower() in (*video.UZANTILAR, *video.RESIMLER, *video.SESLER, video.UZANTI) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        yollar = [Path(u.toLocalFile()) for u in e.mimeData().urls()]
        proje = next((y for y in yollar if y.suffix.lower() == video.UZANTI), None)
        self.proje_yukle(proje) if proje else self.ekle(yollar)

    # ================= klipler =================

    def klip(self):
        """Seçili klip; sıradakilerden ya da üst katmandakilerden."""
        return next((k for k in self.p["klipler"] + self.p["ustler"] if k["no"] == self.secili), None)

    def ust(self):
        return next((k for k in self.p["ustler"] if k["no"] == self.secili), None)

    def _listesi(self):
        """Seçili öğenin durduğu liste."""
        return self.p[video.LISTELER[video.oge_bul(self.p, self.secili)[0]]]

    def secilenler(self):
        """Seçili öğelerin numaraları; sağ panelde görünen başta."""
        return [no for no in (self.secili, *self.cizgi.grup) if no and video.oge_bul(self.p, no)]

    def secime_kat(self, no):
        """Ctrl ile tıklanan öğeyi seçime katar ya da seçimden çıkarır."""
        g = self.cizgi.grup
        if no == self.secili:
            yeni = next(iter(g), None)
        elif no in g:
            g.discard(no)
            yeni = self.secili
        else:
            g.update({self.secili} - {None})
            yeni = no
        g.discard(yeni)
        self.sec(yeni, True)

    def _birlikte_sec(self, ilk, L):
        """Yeni konan öğeler birlikte seçilir; ilk'in ayarları panelde görünür."""
        self.secili = self.cizgi.secili = ilk
        self.cizgi.grup = set(L) - {ilk}

    def hepsini_sec(self):
        L = [y.no for y in self.cizgi.yerler]
        if L:
            ilk = self.secili or L[0]
            self.cizgi.grup = set(L) - {ilk}
            self.sec(ilk, True)

    def kopyala(self, kes=False):
        L = self.secilenler()
        if L:
            VideoPenceresi.pano = video.kopyala(self.p, L)
            self.e_yapistir.setEnabled(True)
            if kes:
                self.oge_sil()

    def yapistir(self):
        if self.pano and not self.p["klipler"] and all(x[0] != "klip" for x in self.pano["ogeler"]):
            self.statusBar().showMessage("Önce bir video ya da fotoğraf ekle; yazı ve sesler onun üstünde durur.", 6000)
        elif self.pano:
            self.dur()
            self.adim()
            L = video.yapistir(self.p, self.pano, self.kare)
            for yol in self.pano["medya"]:
                self._hazirla(yol, self.p["medya"][yol])
            self._birlikte_sec(L[0], L)
            self.adim(False)

    def gorunus_yapistir(self):
        """Kopyalanan klibin rengi, efektleri, maskesi ve yeri seçili kliplere geçer."""
        k = next((k for tur, k, _ in (self.pano or {"ogeler": []})["ogeler"] if tur in ("klip", "ust")), None)
        L = [video.oge_bul(self.p, no) for no in self.secilenler()]
        L = [x for tur, x, _ in L if tur in ("klip", "ust")]
        if not k or not L:
            self.statusBar().showMessage("Önce görünüşünü alacağın klibi kopyala (Ctrl+C), sonra öbür klipleri seç.", 6000)
            return
        for x in L:
            video.gorunus_yapistir(k, x)
        self.adim()

    def isaretle(self):
        """Çubuğun durduğu kareye işaret koyar; varsa kaldırır."""
        L = self.p["isaretler"]
        kalan = [i for i in L if i["kare"] != self.kare]
        self.p["isaretler"] = kalan if len(kalan) < len(L) else sorted([*L, {"kare": self.kare, "ad": ""}], key=lambda i: i["kare"])
        self.adim()

    def aralik_koy(self, uc):
        """uc: 0 bölümün başı, 1 sonu, None işareti kaldırır."""
        a, b = self.p["aralik"] or [0, None]
        if uc == 0:
            a, b = self.kare, b if b and b > self.kare else None
        elif uc == 1:
            a, b = a if a <= self.kare else 0, self.kare + 1
        self.p["aralik"] = None if uc is None else [a, b]
        self.adim()

    def isaret_adi(self):
        """Çubuğun üstündeki işarete ad verir; yoksa önce işaret koyar."""
        i = next((i for i in self.p["isaretler"] if i["kare"] == self.kare), None)
        ad, tamam = QInputDialog.getText(self, "İşaretin adı", "Bu işarette ne var?", text=i["ad"] if i else "")
        if tamam:
            self.p["isaretler"] = sorted([*(x for x in self.p["isaretler"] if x is not i), {"kare": self.kare, "ad": ad.strip()[:100]}], key=lambda x: x["kare"])
            self.adim()

    def isarete(self, yon):
        L = [i["kare"] for i in self.p["isaretler"] if (i["kare"] - self.kare) * yon > 0]
        if L:
            self.git(min(L) if yon > 0 else max(L))

    def sec(self, no, grupla=False):
        if not grupla and no not in self.cizgi.grup:
            self.cizgi.grup = set()
        elif not grupla:
            self.cizgi.grup = self.cizgi.grup - {no} | ({self.secili} - {None, no})
        self.secili = self.cizgi.secili = no
        for d in (self.perde_sec, self.bant_sec, self.kadraj_d):
            if d.isChecked():
                d.click()
        self._cizimi_birak()
        self.cizgi.tazele()
        self._panel_goster()

    def klip_koy(self, yol):
        """Listedeki videoyu bir kez daha sona, müziği çubuğun durduğu yere ekler."""
        if self.p["medya"][yol].get("muzik"):
            self.muzik_koy(yol)
            return
        self.secili = video.klip_ekle(self.p, yol, self.p["medya"][yol])["no"]
        self.adim()

    def _tasindi(self, no, yer):
        tur, k, _ = video.oge_bul(self.p, no)
        if tur == "klip":
            self.klip_tasi(no, yer)
        else:
            fark, k["yer"] = yer - k["yer"], yer
            video.birlikte_kaydir(self.p, self.cizgi.grup, fark)
            self.adim()

    def klip_tasi(self, no, yer):
        L = self.p["klipler"]
        k = next(k for k in L if k["no"] == no)
        L.remove(k)
        L.insert(max(0, yer), k)
        self.kare = next(n for x, n in video.baslangiclar(self.p) if x is k)
        self.adim()

    def klip_kaydir(self, yon):
        if self.ust():  # üst katmanda: öne getir, arkaya gönder
            L, k = self.p["ustler"], self.ust()
            i = L.index(k)
            L.insert(max(0, i - yon), L.pop(i))
            self.adim()
            return
        yer = self.p["klipler"].index(self.klip()) + yon
        if 0 <= yer < len(self.p["klipler"]):
            self.klip_tasi(self.secili, yer)

    def klip_bol(self):
        """Oynatma çubuğundaki klibi ikiye böler."""
        no = self.secili if self.yazi() or self.muzik() or self.ust() else None  # seçili yazı, müzik ya da üst katman bölünür, yoksa klip
        yeni = no and video.oge_bol(self.p, no, self.kare) or video.bol(self.p, self.kare)
        if yeni:
            self.secili = yeni["no"]
            self.adim()
        else:
            self.statusBar().showMessage("Burası klibin başı ya da bir geçişe çok yakın. Çubuğu böleceğin yere götür.", 5000)

    def sahnelere_bol(self):
        """Seçili ya da çubuğun altındaki klibi, görüntünün bir anda değiştiği yerlerden böler."""
        self.dur()
        self.adim()
        k = self.klip() if self.klip() and not self.ust() else (video.bul(self.p, self.kare) or (None,))[0]
        if not k or video.sinirsiz(self.p, k):
            self.statusBar().showMessage("Sahnelere bölmek için bir video klibi seç.", 5000)
            return
        no, yol, medya, yer = k["no"], k["yol"], dict(self.p["medya"]), video.gorunen_yer(self.p, k)

        def bitince(L):
            x = video.klip_bul(self.p, no)
            if not x or x[0]["yol"] != yol:
                return
            parcalar = videosahne.bol(self.p, no, L)
            if len(parcalar) > 1:
                self._birlikte_sec(no, parcalar)
                self.adim()
                self.statusBar().showMessage(f"Klip {len(parcalar)} sahneye bölündü. Beğenmezsen Geri al.", 8000)
            else:
                self.statusBar().showMessage("Bu klipte sahne kesimi bulunamadı.", 8000)
        self._uzun_is("Sahneler aranıyor", lambda dur, ilerle: videosahne.kesimler(yol, medya[yol], *yer, medya, dur, ilerle), bitince)

    def kare_dondur(self):
        """Çubuğun durduğu kare iki saniye bekler, sonra video sürer."""
        yeni = video.dondur(self.p, self.kare)
        if yeni:
            self.secili, self.kare = yeni["no"], video.klip_bul(self.p, yeni["no"])[1]
            self.adim()
        else:
            self.statusBar().showMessage("Bir geçişe çok yakın. Çubuğu biraz uzağa götür.", 5000)

    def klip_kisalt(self, no, kenar, fark):
        fark = video.kisalt(self.p, no, kenar, fark)
        k, n = video.oge_bul(self.p, no)[1:]
        self.secili, self.kare = no, n if kenar < 0 else n + k["kare"] - 1
        self.adim()

    def _kirpiliyor(self, p, i):
        """Kenar çekilirken klibin yeni ilk ya da son karesi görünür."""
        self.dur()
        self.kare_isci.iste(p, self._boyut(), i)
        self.zaman.setText(sure_yazi(video.toplam(p), p["fps"]))

    def _buradan_kirp(self, kenar):
        """Çubuğun bulunduğu klibin solda ya da sağda kalan yanını atar."""
        k = self.ust()
        k, n = (k, k["yer"]) if k and k["yer"] <= self.kare < k["yer"] + k["kare"] else video.bul(self.p, self.kare)
        a = self.kare - n
        if not a:
            self.statusBar().showMessage("Çubuk klibin başında; önce kesmek istediğin yere götür.", 5000)
        else:
            self.klip_kisalt(k["no"], kenar, a if kenar < 0 else a - k["kare"])

    def oge_cogalt(self):
        if self.cizgi.grup:  # hepsinin kopyası, birbirlerine göre aynı yerde, seçimin ardına
            L = [video.oge_bul(self.p, no) for no in self.secilenler()]
            yeni = video.yapistir(self.p, video.kopyala(self.p, self.secilenler()), max(n + k["kare"] for _, k, n in L))
            self._birlikte_sec(yeni[0], yeni)
            self.adim(False)
            return
        k = self.yazi() or self.muzik() or self.ust()
        if k:  # kopyası hemen ardına
            yeni = {**{a: v for a, v in k.items() if a != "kilit"}, "no": video.yeni_no(self.p), "yer": k["yer"] + k["kare"]}
            self._listesi().append(yeni)
            self.secili = yeni["no"]
            self.adim()
            return
        k = self.klip()
        yeni = {**{a: v for a, v in k.items() if a != "kilit"}, "no": video.yeni_no(self.p), "gecis": "yok"}
        self.p["klipler"].insert(self.p["klipler"].index(k) + 1, yeni)
        self.secili = yeni["no"]
        self.adim()

    def oge_sil(self):
        if any(video.oge_bul(self.p, no)[1].get("kilit") for no in self.secilenler()):
            self._kilitli_de()
            return
        if self.cizgi.grup:
            L = set(self.secilenler())
            for ad in video.LISTELER.values():
                self.p[ad] = [k for k in self.p[ad] if k["no"] not in L]
            self.secili = None
            self.adim()
            return
        k = self.yazi() or self.muzik() or self.ust()
        if k:
            self._listesi().remove(k)
            self.secili = None
            self.adim()
            return
        L = self.p["klipler"]
        i = L.index(self.klip())
        del L[i]
        self.secili = L[min(i, len(L) - 1)]["no"] if L else None
        self.adim()

    def _ses_yaz(self, v):
        self._deger_yaz(self.klip(), {"ses": v / 100})
        self._canli()
        self._anahtar_goster()

    def _canli(self, gorunen=False):
        """Kaydırıcı çekilirken: değişiklik hemen duyulur ve görünür, geçmişe durunca yazılır."""
        p = json.loads(json.dumps(self.p))
        self.calinan.p = self.anlik = p  # çalarken hemen duyulsun
        self.cizgi.yaz(p)
        if gorunen:
            self._kare_iste(self.caliyor)
        self.ses_t.start()

    # ================= müzik ve seslendirme =================

    def muzik(self):
        return next((s for s in self.p["sesler"] if s["no"] == self.secili), None)

    def muzik_sor(self):
        yollar, _ = QFileDialog.getOpenFileNames(self, "Müzik ya da ses ekle", str(self._klasor()) if self.p["medya"] else "", f"Sesler ({' '.join('*' + u for u in video.SESLER)})")
        self.ekle(yollar)

    def muzik_koy(self, yol):
        """Çubuğun durduğu yerden başlar, videonun sonunda kısılarak biter."""
        if not self.p["klipler"]:
            self.adim()
            self._liste_goster()
            self.statusBar().showMessage("Müzik listende. Önce video ekle, sonra müziğe çift tıkla.", 8000)
            return
        i = 0 if self.kare >= video.toplam(self.p) - 1 else self.kare
        self.secili = video.ses_ekle(self.p, i, yol, ses_cik=1.5)["no"]
        self.adim()

    def _muzik_yaz(self, **d):
        s = self.muzik()
        if s:
            self._deger_yaz(s, d)
            self._canli()
            self._anahtar_goster()

    def sesi_ayir(self):
        self.secili = video.sesi_ayir(self.p, self.klip())["no"]
        self.adim()

    def seslendir(self):
        """Mikrofondan kaydeder; bu sırada video sessiz oynar. İkinci basışta biter, kayıt çubuğun başladığı yere konur."""
        if self.kaydeden:
            self._seslendirme_bitir()
            return
        self.dur()
        self.k_parca, self.k_n, self.k_t0, self.k_calma = [], 0, None, None
        try:
            self.kaydeden = self.mikrofon("", self._mikrofon_geldi)
        except ValueError as e:
            self.statusBar().showMessage(str(e), 10000)
            return
        self.cal()
        self.k_yer = self.kare
        self.calinan.sessiz = True
        self.bildir("Kaydediliyor, video sessiz oynuyor", dugme=("Bitir", self._seslendirme_bitir))
        self.bildirim_sure.stop()

    def _mikrofon_geldi(self, x):
        self.k_parca.append(x)
        self.k_n += x.shape[1]
        t = time.perf_counter() - self.k_n / self.kaydeden.hiz  # verinin en erken gelişi asıl başlangıçtır
        self.k_t0 = t if self.k_t0 is None else min(self.k_t0, t)

    def _seslendirme_bitir(self):
        m, self.kaydeden = self.kaydeden, None
        if not m:
            return
        m.kapat()
        self.calinan.sessiz = False
        self.bildirim.hide()
        self.dur()
        if not self.k_n:
            self.statusBar().showMessage("Mikrofondan ses gelmedi. Windows'un gizlilik ayarlarında mikrofona izin verildiğine bak.", 10000)
            return
        x, self.k_parca = np.concatenate(self.k_parca, 1), []
        if m.hiz != HIZ:
            x = ses.hizlandir(x, m.hiz / HIZ)
        once = max(0.0, (self.k_calma or self.k_t0) - self.k_t0)  # video başlamadan kaydedilen kısım
        once = 0.0 if x.shape[1] / HIZ - once < 0.1 else once
        yol = dosya.bos_ad(self._klasor() / "Seslendirme.wav")

        def yaz():
            ses.yaz(yol, x, "WAV, 16 bit")
            self.p["medya"][str(yol)] = b = self.depo.bilgi(yol)
            self._hazirla(str(yol), b)
            self.secili = video.ses_ekle(self.p, self.k_yer, yol, once, soz=True)["no"]
            self.kare = self.k_yer
            self.adim()
        if self._dene("Kayıt yazılamadı", yaz):
            self.statusBar().showMessage(f"Kayıt {yol.name} olarak {yol.parent} klasörüne yazıldı.", 10000)

    # ================= yazılar =================

    def yazi(self):
        return next((y for y in self.p["yazilar"] if y["no"] == self.secili), None)

    def yazi_ekle(self, altyazi=False):
        """Çubuğun durduğu kareden başlayan yazı."""
        self.dur()
        self.adim()
        var = next((y["no"] for y in self.p["yazilar"] if altyazi and y["altyazi"] and y["yer"] == self.kare), None)
        if var:  # burada zaten altyazı başlıyor: onu düzenle
            self.sec(var)
            self.y_metin.setFocus()
            return
        kare = min(round(3 * self.p["fps"]), max(round(self.p["fps"] / 2), video.toplam(self.p) - self.kare))
        self.secili = video.yazi_ekle(self.p, self.kare, "Altyazı" if altyazi else "Başlık", altyazi, kare)["no"]
        self.adim()
        self.y_metin.setFocus()
        self.y_metin.selectAll()

    def baslik_ekle(self, ad):
        """Yazı ve şekillerden oluşan hazır başlığı çubuğun durduğu kareye koyar; parçaları birlikte seçili gelir."""
        self.dur()
        self.adim()
        L = video.baslik_ekle(self.p, self.kare, ad)
        ilk = next(no for no in L if video.oge_bul(self.p, no)[1]["yazi"])
        self._birlikte_sec(ilk, L)
        self.adim()
        self.statusBar().showMessage("Başlığın her yazısını tıklayıp değiştirebilirsin. Parçalar birlikte seçili, sürükleyince birlikte gider.", 8000)

    def sekil_ekle(self, tur):
        self.dur()
        self.adim()
        kare = min(round(3 * self.p["fps"]), max(round(self.p["fps"] / 2), video.toplam(self.p) - self.kare))
        self.secili = video.yazi_ekle(self.p, self.kare, "", kare=kare, sekil=tur, boy=0.3, en=0.5 if tur in ("ok", "balon", "yuvarlak", "dikdortgen") else 0.3, renk="#ffd34d", zemin="yok", hareket="buyu")["no"]
        self.adim()

    def _yazi_goster(self, y):
        L = self.y_metin, self.y_font, self.y_kalin
        for o in L:
            o.blockSignals(True)
        if self.y_metin.toPlainText() != y["yazi"]:
            self.y_metin.setPlainText(y["yazi"])
        self.y_font.setCurrentFont(QFont(y["font"]))
        self.y_kalin.setChecked(y["kalin"])
        for o in L:
            o.blockSignals(False)
        for b, adlar in self.elmaslar:
            if adlar == ("boy",):
                b.setEnabled(not y["altyazi"])
        sekil = bool(y["sekil"])
        for o in (self.y_metin, self.y_font, self.y_kalin, self.y_boy_kap, self.y_aralik, self.y_hiza, self.y_form.labelForField(self.y_hiza)):
            o.setVisible(not sekil)
        for o in (self.y_sekil, self.y_en_kap, self.y_yuk_kap):
            o.setVisible(sekil)
        for o in self.y_ek_kaplar:
            o.setVisible(not y["altyazi"])
        self.yazi_kart.baslik.setText("ŞEKİL" if sekil else "YAZI")
        self.y_sekil.setCurrentIndex(self.y_sekil.findData(y["sekil"]))
        self.y_cikis.setCurrentIndex(self.y_cikis.findData(y["cikis"]))
        self.y_hiza.setCurrentIndex(self.y_hiza.findData(y["hiza"]))
        self.y_aralik.yaz(y["aralik"])
        self.y_yer.setVisible(not y["altyazi"])
        self.y_renk.ayarla(y["renk"])
        self.y_zemin_renk.ayarla(y["zemin_renk"])
        self.y_zemin_renk.setEnabled(y["zemin"] != "yok")
        self.y_zemin.setCurrentIndex(self.y_zemin.findData(y["zemin"]))
        self.y_hareket.setCurrentIndex(self.y_hareket.findData(y["hareket"]))
        self.y_hazir.setCurrentIndex(0)
        self.y_hazir.setVisible(not y["altyazi"] and not sekil)
        self.y_ipucu.setText("Biçimi ve yeri bütün altyazılarda birlikte değişir." if y["altyazi"] else "Şekli görüntünün üstünde sürükleyip yerini değiştir." if sekil else "Yazıyı görüntünün üstünde sürükleyip yerini değiştir.")

    def _yazi_yaz(self, **d):
        y = self.yazi()
        if not y:
            return
        for x in self.p["yazilar"] if y["altyazi"] and "yazi" not in d else [y]:
            if x is y or x["altyazi"]:
                self._deger_yaz(x, d)
        self.y_zemin_renk.setEnabled(y["zemin"] != "yok")
        self._cerceve_goster()
        self._canli(True)
        self._anahtar_goster()

    def _hazir_bicim(self, ad):
        if ad in videoyazi.HAZIR:
            self.yazi()["anahtar"] = {}
            self._yazi_yaz(**{**videoyazi.BICIM, **videoyazi.HAZIR[ad]})
            self.adim()

    def _gorunen_yazilar(self):
        return [y for y in self.p["yazilar"] if y["yer"] <= self.kare < y["yer"] + y["kare"] and not y.get("gizli")]

    def _an(self, y):
        """Yazının çubuğun durduğu karedeki hâli."""
        return anahtar.coz(y, self._oge_ani(y))

    def _cerceve_goster(self):
        """Seçili yazının, üst katmanın ya da yeri değişmiş klibin önizlemedeki kesik çizgili çerçevesi."""
        k, self.ekran.cerceve = self._oge(), None
        self.ekran.tutamaclar, self.ekran.cizilen = [], self.cizilen or []
        if k and not self.caliyor and k is not self.muzik():
            n = video.oge_bul(self.p, k["no"])[2]
            if n <= self.kare < n + k["kare"]:
                if k is self.yazi():
                    self.ekran.cerceve = videoyazi.koseler(self._an(k), *self._boyut())
                elif self._maske_acik():
                    if self.cizilen is None:
                        self.ekran.cerceve, self.ekran.tutamaclar = self._maske_yeri(), self._maske_yeri(videomaske.KOSELER)
                elif k["yol"] == video.AYAR:
                    pass
                elif "yer" in k or k["anahtar"] or any(k[ad] != video.KLIP[ad] for ad in ("x", "y", "boyut", "aci")):
                    self.ekran.cerceve = self._koseler(k)
        self.ekran.update()

    def _koseler(self, k):
        """Klibin önizlemedeki köşeleri, görüntünün oranıyla."""
        en, boy = self._boyut()
        return [(x / en, y / boy) for x, y in video.koseler(self.p, k, self._oge_ani(k), en, boy)]

    def _ekrana_basildi(self, yer):
        if self.caliyor:
            return
        self.maske_tut = None
        if self.cizilen is not None and self.klip():
            self.cizim_surdu = False
            self._cizim_noktasi(yer)
            return
        if self._maske_acik() and self._maskeye_basildi(yer):
            return
        if self.kadraj_d.isChecked() and self.klip():
            self._kadraj_secildi(yer)
            self.tutulan = None
            return
        if self.bant_sec.isChecked() and self.klip():
            self._bant_secildi(yer)
            self.tutulan = None
            return
        if self.perde_sec.isChecked() and self.ust():
            self._perde_sec(yer)
            self.tutulan = None
            return
        L = [y for y in sorted(self._gorunen_yazilar(), key=lambda y: y["altyazi"]) if QPolygonF([QPointF(*k) for k in videoyazi.koseler(self._an(y), *self._boyut())]).containsPoint(yer, Qt.OddEvenFill)]
        if not L:
            L = [u for u in self.p["ustler"] if u["yol"] != video.AYAR and u["yer"] <= self.kare < u["yer"] + u["kare"] and QPolygonF([QPointF(*k) for k in self._koseler(u)]).containsPoint(yer, Qt.OddEvenFill)]
        x = None if L else video.bul(self.p, self.kare)
        o = L[-1] if L else x and x[0]
        tut = o and (L or o["no"] == self.secili)  # klip önce seçilir, sonra sürüklenir
        self.sec(o and o["no"])
        self.tutulan = tuple(self._an(o)[a] for a in "xy") if tut else None

    def _ekran_birakildi(self):
        if self.cizilen is None:
            self.adim()
        elif self.cizim_surdu and len(self.cizilen) > 8:  # basılı tutarak çizildi
            self._cizimi_kapat()

    def _ekranda_surukle(self, fark):
        if self.cizilen is not None:
            self.cizim_surdu = True
            self._cizim_noktasi(self.ekran.bas + fark, True)
            return
        if self.maske_tut:
            self._maskeyi_surukle(fark)
            return
        if self.tutulan and (self.yazi() or self.klip()) and self._oge().get("yol") != video.AYAR:
            x, y = self.tutulan[0] + fark.x(), self.tutulan[1] + fark.y()
            orta = abs(x - 0.5) < 0.012, abs(y - 0.5) < 0.02  # ortaya yapışır
            self.ekran.kilavuz = orta
            az, cok, yaz = (0.0, 1.0, self._yazi_yaz) if self.yazi() else (-1.0, 2.0, self._klip_yaz)
            yaz(x=0.5 if orta[0] else max(az, min(cok, x)), y=0.5 if orta[1] else max(az, min(cok, y)))

    def srt_ac(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Altyazı aç", str(self._klasor()), "Altyazı (*.srt *.vtt)")
        if yol:
            self._dene("Açılamadı", lambda: self.srt_yukle(yol))

    def srt_yukle(self, yol):
        L, fps, n = videoyazi.srt_oku(yol), self.p["fps"], video.toplam(self.p)
        L = [(round(a * fps), round(b * fps), m) for a, b, m in L if a * fps < n]
        if not L:
            raise ValueError("Altyazılar videonun bittiği yerden sonra başlıyor.")
        for a, b, m in L:
            self.secili = video.yazi_ekle(self.p, a, m, True, max(1, b - a))["no"]
        self.adim()
        self.statusBar().showMessage(f"{len(L)} altyazı eklendi.", 6000)

    def srt_kaydet(self):
        yol, _ = QFileDialog.getSaveFileName(self, "Altyazıları kaydet", str(dosya.bos_ad(self._klasor() / f"{Path(self.ad).stem}.srt")), "Altyazı (*.srt)")
        if yol:
            fps = self.p["fps"]
            L = [(y["yer"] / fps, (y["yer"] + y["kare"]) / fps, y["yazi"].strip()) for y in self.p["yazilar"] if y["altyazi"] and y["yazi"].strip()]
            self._dene("Kaydedilemedi", lambda: videoyazi.srt_yaz(yol if yol.lower().endswith(".srt") else yol + ".srt", L))

    # ================= oynatma =================

    def _boyut(self):
        return video.sigdir(self.p["en"], self.p["boy"], *(ONIZLEME if self.p["en"] >= self.p["boy"] else ONIZLEME[::-1]))

    def _kare_iste(self, caliyor=False):
        boyut = self._boyut()
        if self.ekran.ikinci and not caliyor and not self.cizgi.tut:  # duran görüntü büyük ekranda net olsun
            boyut = video.sigdir(self.p["en"], self.p["boy"], *(BUYUK if self.p["en"] >= self.p["boy"] else BUYUK[::-1]))
        self.kare_isci.iste(self.anlik, boyut, self.kare, caliyor)

    def ikinci_ekran(self, ac):
        if ac and not self.ekran.ikinci:
            e = self.ekran.ikinci = IkinciEkran(self)
            e.tus.connect(self._ikinci_tus)
            e.kapandi.connect(lambda: self.ikinci_ekran(False))
            e.goster(self.ekran.resim)
            e.ac()
        elif not ac and self.ekran.ikinci:
            e, self.ekran.ikinci = self.ekran.ikinci, None
            e.close()
            e.deleteLater()
        self.e_ikinci.setChecked(bool(self.ekran.ikinci))
        if self.p["klipler"]:
            self._kare_iste(self.caliyor)

    def _ikinci_tus(self, e):
        """İkinci pencere öndeyken de oynatma tuşları çalışsın."""
        is_ = {Qt.Key_Space: self.cal, Qt.Key_Left: lambda: self.git(self.kare - 1), Qt.Key_Right: lambda: self.git(self.kare + 1), Qt.Key_Home: lambda: self.git(0)}.get(e.key())
        if is_ and not (e.isAutoRepeat() and e.key() == Qt.Key_Space):
            is_()

    def _kare_geldi(self, i, im):
        if self.p["klipler"] and (i == self.kare or self.caliyor or self.cizgi.tut):
            self.ekran.goster(im)
            self._gosterge_goster()

    def _gosterge_goster(self):
        """Renk göstergesi, bölümü açıkken görünen kareyi izler."""
        im = self.ekran.resim
        if not self.gosterge.parentWidget().isVisible() or im is None:
            return
        x = np.frombuffer(im.constBits().asstring(im.sizeInBytes()), np.uint8).reshape(im.height(), -1, 4)[::2, :im.width():2]
        tur = self.gosterge_tur.currentIndex()
        self.dalga.setVisible(not tur)
        self.gosterge.setVisible(bool(tur))
        if tur:
            if self.gosterge.vektor != (tur == 2):
                self.gosterge.im = None
                self.gosterge.vektor_yap(tur == 2)
            self.gosterge.goster(cv2.cvtColor(x, cv2.COLOR_BGRA2RGB))
        else:
            self.dalga.setPixmap(QPixmap.fromImage(qresim(videoefekt.dalga(x))))

    def _zaman_goster(self):
        self.zaman.setText(sure_yazi(self.kare, self.p["fps"]))
        if not self.caliyor or self.kare % 6 == 0:
            self._kameralari_goster()

    def git(self, i):
        """Oynatma çubuğunu i. kareye götürür; oynuyorsa oradan sürer."""
        n = video.toplam(self.p)
        if not n:
            return
        self.kare = max(0, min(i, n - 1))
        if self.caliyor:
            self._sesi_baslat()
        self._kare_iste(self.caliyor)
        self.cizgi.kareyi_yaz(self.kare, True)
        self._zaman_goster()
        self._cerceve_goster()
        self._anahtar_goster()

    def _klibe(self, yon):
        L = [n for _, n in video.baslangiclar(self.p)]
        self.git(max((n for n in L if n < self.kare), default=0) if yon < 0 else min((n for n in L if n > self.kare), default=video.toplam(self.p) - 1))

    def cal(self):
        if self.caliyor:
            self.dur()
            return
        n = video.toplam(self.p)
        if not n:
            return
        self.adim()
        if self.kare >= n - 1:
            self.kare = 0
        if self.calar is None:
            self.calar = Calar(self.calinan, self)
            self.calar.aygit_yok.connect(lambda m: self.statusBar().showMessage(m, 8000))
            self.calar.hata.connect(lambda m: self.statusBar().showMessage(f"Ses çalınamadı: {m}", 8000))
            self.calar.start()
        self.caliyor = True
        self._cerceve_goster()
        self._kare_iste(True)
        self._sesi_baslat()
        self.e_cal.setIcon(tema.simge("duraklat"))
        self.ekran_t.start()

    def _sesi_baslat(self):
        self.bas_tik = video.kare_ornek(self.anlik, self.kare)
        self.saat.start()
        self.calinan.git(self.bas_tik, True)

    def dur(self):
        if not self.caliyor:
            return
        self.caliyor = False
        self.ekran_t.stop()
        self.calinan.git(0, False)
        self.e_cal.setIcon(tema.simge("cal"))
        self._kare_iste()
        self._cerceve_goster()
        self._anahtar_goster()

    def _yurut(self):
        """Görüntü, kulağa gelen sesi izler."""
        tik, no = self.calar.duyulan()
        if self.calar.isFinished():
            tik, no = self.bas_tik + self.saat.elapsed() * HIZ // 1000, self.calinan.no
        if no != self.calinan.no:
            return  # yeni yerin sesi daha duyulmadı
        gecen = (tik - self.bas_tik) / HIZ
        if self.kaydeden and 0.02 < gecen < 2:  # videonun duyulmaya başladığı an
            t = time.perf_counter() - gecen
            self.k_calma = t if self.k_calma is None else min(self.k_calma, t)
        i, n = int(tik * self.p["fps"] / HIZ + 1e-6), video.toplam(self.p)
        if i >= n:
            self.kare = n - 1
            self.dur()
            self._seslendirme_bitir()
        elif i != self.kare:
            self.kare = i
        else:
            return
        im = self.kare_isci.al(self.kare) if self.caliyor else None
        if im:
            self.ekran.goster(im)
        self.cizgi.kareyi_yaz(self.kare, True)
        self._zaman_goster()

    def sesi_kapat(self):
        self._seslendirme_bitir()
        self.dur()
        if self.calar:
            self.calar.kapat()
            self.calar = None

    def hideEvent(self, e):
        super().hideEvent(e)
        if self.kaynak:
            self.kaynak.close()
        self.ikinci_ekran(False)
        self.sesi_kapat()  # başka modüle geçilince ses aygıtı boşta kalsın

    # ================= dışa aktarma =================

    def disa_aktar(self):
        self.adim()
        d = VideoAktar(self, self._butun())
        if not d.exec_():
            return
        uz = d.uzanti()
        yol, _ = QFileDialog.getSaveFileName(self, "Dışa aktar", str(dosya.bos_ad(self._klasor() / f"{Path(self.ad).stem}{uz}")), f"{uz[1:].upper()} (*{uz})")
        if not yol:
            return
        yol = yol if yol.lower().endswith(uz) else yol + uz
        if any(Path(yol) == Path(m) for m in self.p["medya"]):
            QMessageBox.warning(self, "Kaydedilemedi", "Bu, projede kullandığın dosyanın kendisi. Başka bir ad seç.")
            return
        self.aktar(yol, **d.secim())

    yaziliyor = property(lambda self: bool(self.aktarmalar))

    def aktar(self, yol, **secim):
        """Projenin şimdiki hâlini arka planda yazar; bu sırada düzenleme sürebilir. Başka dosya yazılıyorsa sıraya girer. secim: video.yaz'ın ayarları."""
        self.dur()
        p = json.loads(json.dumps(self._butun()))
        self.depo.medya.update(p["medya"])

        def is_(ilerle, durdu):
            if not self.depo.hepsini_coz(p, durdu):
                return False
            if secim.get("tur") != "ses":
                for y, i in video.titreme_parcalari(p):
                    videosabit.olc(y, p["medya"][y], i, durdu)
            return video.yaz(yol, p, dict(self.depo.sesler), ilerle=ilerle, **secim)
        self._siraya(Path(yol).with_suffix("") if secim.get("tur") == "png" else yol, is_)

    def _siraya(self, yol, is_):
        """Uzun süren yazma işini sıraya koyar. is_(ilerle, durdu) arka planda çalışır; durdurulursa False döner."""
        dur, son = threading.Event(), [0.0]
        durdu = lambda: dur.is_set() or self.kapaniyor.is_set()

        def ilerle(i, n):
            if time.perf_counter() - son[0] > 0.1:
                son[0] = time.perf_counter()
                self.ilerledi.emit(i / n)
            return not durdu()
        self.aktarmalar.append((str(yol), dur))
        if len(self.aktarmalar) == 1:
            self._ilerleme(0)
        else:
            self.statusBar().showMessage(f"{Path(yol).name} sıraya kondu, öndeki bitince yazılacak.", 6000)
        self.aktar_isci.ekle(("dosya", str(yol)), lambda: is_(ilerle, durdu))

    def _ilerleme(self, o):
        if self.aktarmalar and not self.aktarmalar[0][1].is_set():
            sira = f", sırada {len(self.aktarmalar) - 1} dosya var" if len(self.aktarmalar) > 1 else ""
            self.bildir(f"{Path(self.aktarmalar[0][0]).name} yazılıyor: %{o * 100:.0f}{sira}", dugme=("Durdur", self._aktarmayi_durdur))
            self.bildirim_sure.stop()

    def _aktarmayi_durdur(self):
        """Yazılan dosyayı durdurur; sıradaki başlar."""
        if self.aktarmalar:
            self.aktarmalar[0][1].set()

    def _aktarildi(self, etiket, x):
        tur, y = etiket
        if tur == "kare":
            y(x)
            return
        self.aktarmalar.pop(0)
        if self.aktarmalar:
            self.statusBar().showMessage(f"✓ {Path(y).name}" if x else f"{Path(y).name} durduruldu.", 6000)
            self._ilerleme(0)
        elif x:
            self.bildir(f"✓ {Path(y).name}", y)
        else:
            self.bildirim.hide()
            self.statusBar().showMessage("Dışa aktarma durduruldu.", 6000)

    def _aktarilamadi(self, etiket, m):
        if etiket[0] == "dosya":
            self.aktarmalar.pop(0)
        self._ilerleme(0) if self.aktarmalar else self.bildirim.hide()
        QMessageBox.warning(self, "Kaydedilemedi", m)

    def _tam_kare(self, islev):
        """Görünen kareyi tam boyda hazırlayıp islev(QImage) çağırır."""
        self.dur()
        p, i = self.anlik, self.kare

        def is_():
            c = video.Cizer(p["en"], p["boy"])
            try:
                im = c.kare(p, i)
                if c.bozuk:
                    raise OSError(next(iter(c.bozuk.values())))
                return qresim(im)
            finally:
                c.kapat()
        self.aktar_isci.ekle(("kare", islev), is_)

    def _kare_adi(self):
        return f"{Path(self.ad).stem} {sure_yazi(self.kare, self.p['fps']).replace(':', '-')}"

    def kare_kaydet(self):
        yol, _ = QFileDialog.getSaveFileName(self, "Bu kareyi kaydet", str(dosya.bos_ad(self._klasor() / f"{self._kare_adi()}.png")), "Resim (*.png *.jpg)")
        if yol:
            yol = yol if yol.lower().endswith((".png", ".jpg", ".jpeg")) else yol + ".png"
            self._tam_kare(lambda im: self._dene("Kaydedilemedi", lambda: self.resim_yaz(yol, im)) and self.bildir(f"✓ {Path(yol).name}", yol))

    def resim_yaz(self, yol, im):
        if not im.save(str(yol), quality=95):
            raise OSError("Resim yazılamadı.")

    def gonder(self, hedef):
        ad = self._kare_adi()
        self._tam_kare(lambda im: self.resim_gonderildi.emit(hedef, im, ad))

    # ================= pencere, ara kayıt =================

    def kaydedilmemis_mi(self):
        return self.gecmis[self.sira] != self.kayitli

    def kaydedilmemis(self):
        self.adim()
        return self.kaydedilmemis_mi()

    def ozet(self):
        if not self.p["klipler"]:
            return None
        d = self.kaydedilmemis()
        return {"ad": self.ad, "uyari": d, "durum": "Kaydedilmedi" if d else "Kaydedildi" if self.proje else "Değişiklik yok"}

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        if not self.kaydedilmemis():
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "Videodaki değişiklikler kaydedilmedi.", parent=self)
        kaydet = k.addButton("Projeyi kaydet", QMessageBox.AcceptRole)
        at = k.addButton("Kaydetme", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return self.kaydet() if k.clickedButton() is kaydet else k.clickedButton() is at

    def belge_birak(self):
        self._belge(video.bos(), "Yeni video")

    def kurtarma_yaz(self):
        """Kaydedilmemiş işi arka planda ayrı dosyaya yazar; program çökerse açılışta geri gelir."""
        if self.kurtar_isci and self.kaydedilmemis() and self.gecmis[self.sira] is not self.kurtarilan:
            self.kurtarilan = m = self.gecmis[self.sira]
            self.kurtar_isci.ekle("", lambda: video.proje_yaz(self.kurtarma, paketi_ac(m)))

    def kurtar(self):
        """Ara kaydı kaydedilmemiş iş olarak açar."""
        self._belge(video.proje_oku(self.kurtarma)[0], "Kurtarılan video")
        self.kayitli = None
        self._baslik()
        self.kurtarma_yaz()

    def bitir(self):
        """Tayf kapanıyor: süren işler ve ses durur, geçici sesler silinir."""
        self.depo.dur = True
        if self.kaynak:
            self.kaynak.close()
        self.sesi_kapat()
        self.kare_isci.kapat()
        self.kapaniyor.set()
        if self.izlenen:
            self.izlenen.set()
        for i in (self.isci, self.ses_isci, self.aktar_isci, self.hafif_isci):
            i.bosalt()
            i.kapat()
        self.tepeler.clear()
        self.depo.kapat()

    def tema_degisti(self):
        self.cizgi.tazele()
        self.ekran.update()

    def egitim(self):
        from egitim import video_egitimi
        video_egitimi(self)
