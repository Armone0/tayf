# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Alaz: dosyaları topluca başka biçime çevirme penceresi. Çevirmeyi cevir.py yapar."""
import os
from pathlib import Path

from PyQt5.QtCore import QEvent, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QKeySequence
from PyQt5.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QCheckBox, QComboBox, QDockWidget, QFileDialog, QHeaderView, QLabel, QMessageBox, QPushButton,
                             QScrollArea, QSizePolicy, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import cevir
import tema
from katman import Studyo
from parcalar import AnaPencere, Isci, kart, klasorde_goster
from pencereler import _secenek

EN_COK = 2000  # listeye alınan dosya
BEKLIYOR, SURUYOR, HAZIR, OLMADI = "Bekliyor", "Çevriliyor", "Hazır", "Olmadı"
KALITELER = (("En iyi", 95), ("İyi", 90), ("Orta, daha küçük dosya", 80), ("Düşük, en küçük dosya", 60))
BOYLAR = (("Değişmesin", 0), ("4096 piksel", 4096), ("2560 piksel", 2560), ("1920 piksel", 1920), ("1280 piksel", 1280), ("800 piksel", 800))
VIDEO_BOYLARI = (("Değişmesin", 0), ("1080p", 1080), ("720p", 720), ("480p", 480))
DPILER = (("300 dpi, baskı", 300), ("200 dpi", 200), ("150 dpi, ekran", 150), ("96 dpi, en küçük", 96))


def boyut(n):
    return f"{n / 1e6:.1f} MB".replace(".", ",") if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


class Is:
    """Listedeki dosya. ayar: sonucun hangi ayarlarla çıktığı; ayarlar değişince dosya yeniden bekler."""

    def __init__(self, yol):
        self.yol, self.tur, self.durum = yol, cevir.turu(yol), BEKLIYOR
        self.oran, self.cikti, self.notlar, self.hata, self.boy, self.ayar = 0.0, [], [], "", 0, None


class CevirPenceresi(AnaPencere):
    AD, BOLUM = "Alaz", 10
    SOL_PANEL = "Araç çubuğu", "Araç çubuğunu"
    bolume_git = pyqtSignal(int)
    ilerledi = pyqtSignal(object, float)
    uygulamayi_kapat = kurtar_isci = None

    closeEvent, belgeyi_kapat = Studyo.closeEvent, Studyo.belgeyi_kapat

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.AD)
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.isler, self.suren, self.kosu = [], [], {"dur": False}  # kosu: süren çevirme; her başlatışta yenisi gelir ki eskisi durdurulmuş kalsın
        self.a = cevir.temizle(self._ini("cevirici"))
        self.a["birlestir"] = False  # her açılışta kapalı: unutulursa bütün dosyalar tek PDF'e girerdi
        self.isci = Isci(self, False)
        self.isci.bitti.connect(self._bitti)
        self.isci.hata.connect(self._olmadi)
        self.ilerledi.connect(self._ilerledi)
        self._liste_kur()
        self._panel_kur()
        self._menu_kur()
        for o in self.panel.findChildren((QComboBox, QAbstractSpinBox)):
            o.installEventFilter(self)
        self._yenile()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Wheel and isinstance(o, (QComboBox, QAbstractSpinBox)):
            e.ignore()  # panel kaydırılırken değer yanlışlıkla değişmesin
            return True
        return super().eventFilter(o, e)

    # --- kuruluş ---

    def _liste_kur(self):
        self.s = QWidget()
        d = QVBoxLayout(self.s)
        d.setContentsMargins(12, 12, 12, 8)
        L = self.liste = QTreeWidget()
        L.setAccessibleName("Çevrilecek dosyalar")
        L.setHeaderLabels(["Dosya", "Olacağı", "Boyut", "Durum"])
        L.setRootIsDecorated(False)
        L.setUniformRowHeights(True)
        L.setSelectionMode(QAbstractItemView.ExtendedSelection)
        L.header().setStretchLastSection(False)
        L.header().setMinimumSectionSize(60)
        for i in (0, 3):
            L.header().setSectionResizeMode(i, QHeaderView.Stretch)
        for i, en in ((1, 110), (2, 80)):
            L.setColumnWidth(i, en)
        L.headerItem().setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
        L.itemDoubleClicked.connect(lambda *_: self.goster())
        L.itemSelectionChanged.connect(self._eylemler)
        d.addWidget(L)
        self.setCentralWidget(self.s)
        self.bos = self._bos_ekran(self.s, "Dosyalarını buraya bırak", "Görsel, PDF, Word, ses, video karışık olabilir.",
                                   (("Dosya ekle...", "yeni", self.ekle_sor), ("Klasör ekle...", "klasor", self.klasor_ekle)))

    def _panel_kur(self):
        kap = self.panel = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(8)
        self.kartlar, self.hedefler, self.satirlar, self.secimler = {}, {}, {}, {}

        def satir(k, ad, o, ipucu=""):
            """Adı üstte, kutusu altta."""
            w = self.satirlar[k] = QWidget(objectName="bosluk")
            s, e = QVBoxLayout(w), QLabel(ad, objectName="ad")
            s.setContentsMargins(0, 2, 0, 2)
            s.setSpacing(3)
            s.addWidget(e)
            s.addWidget(o)
            o.setMinimumWidth(80)
            o.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            o.setAccessibleName(ad)
            o.setToolTip(ipucu)
            return w

        def secim(k, ad, liste, ipucu=""):
            o = self.secimler[k] = _secenek(liste, self.a[k])
            o.activated.connect(lambda _: self._ayarla(k, o.currentData()))
            return satir(k, ad, o, ipucu)
        for t, (ad, _, hedefler) in cevir.TURLER.items():
            k = kart(d, ad)
            self.kartlar[t] = k.parentWidget()
            o = self.hedefler[t] = _secenek(hedefler, self.a["hedef"][t])
            o.activated.connect(lambda _, t=t, o=o: self._ayarla("hedef", {**self.a["hedef"], t: o.currentData()}))
            k.addWidget(satir(f"hedef_{t}", "Ne olsun?", o))
        k = kart(d, "Ayarlar")
        self.ayar_kart = k.parentWidget()
        k.addWidget(secim("kalite", "Kalite", KALITELER))
        k.addWidget(secim("uzun", "Görselin uzun kenarı", BOYLAR, "Büyük görseller buna iner, küçükler büyütülmez"))
        k.addWidget(secim("sayfa", "Görselin PDF sayfası", cevir.SAYFALAR))
        k.addWidget(secim("dpi", "Sayfaların ayrıntısı", DPILER, "Sayfalar resim olurken ve PDF küçültülürken kullanılır"))
        k.addWidget(secim("video_boy", "Videonun boyu", VIDEO_BOYLARI, "Büyük videolar buna iner, küçükler büyütülmez"))
        self.birlestir = QCheckBox("Hepsi tek PDF olsun")
        self.birlestir.setToolTip("PDF olacak dosyalar listedeki sırayla tek belgeye girer. Sırayı Alt+Yukarı ve Alt+Aşağı ile değiştirirsin.")
        self.birlestir.clicked.connect(lambda v: self._ayarla("birlestir", v))
        k.addWidget(self.birlestir)
        k = kart(d, "Nereye")
        self.yer = QLabel(objectName="ipucu", wordWrap=True)
        k.addWidget(self.yer)
        self.yer_d, self.yanina_d = QPushButton(tema.simge("klasor"), " Klasör seç..."), QPushButton("Dosyaların yanına")
        self.yer_d.clicked.connect(lambda _: self.yer_sec())
        self.yanina_d.clicked.connect(lambda _: self._ayarla("klasor", ""))
        k.addWidget(self.yer_d)
        k.addWidget(self.yanina_d)
        d.addStretch(1)
        alan = QScrollArea(widgetResizable=True)
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setWidget(kap)
        dis = QWidget()
        s = QVBoxLayout(dis)
        s.setContentsMargins(0, 0, 0, 10)
        s.addWidget(alan, 1)
        self.baslat_d = QPushButton("Çevir", objectName="ana")
        self.baslat_d.clicked.connect(lambda _: self.durdur() if self.suren else self.baslat())
        a = QVBoxLayout()
        a.setContentsMargins(8, 0, 8, 0)
        a.addWidget(self.baslat_d)
        s.addLayout(a)
        dis.setFixedWidth(310)
        dok = QDockWidget("Ayarlar", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(dis)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        ekle = E(m, "Dosya ekle...", self.ekle_sor, "Ctrl+O", foto=False)
        klasor = E(m, "Klasör ekle...", self.klasor_ekle, "Ctrl+Shift+O", foto=False)
        m.addSeparator()
        self.e_baslat = E(m, "Çevir", self.baslat, "Ctrl+Return", foto=False)
        self.e_dur = E(m, "Durdur", self.durdur, "Ctrl+.", foto=False)
        E(m, "Kaydedilecek klasörü seç...", self.yer_sec, foto=False)
        m.addSeparator()
        E(m, "Kapat ve ana menüye dön", self.belgeyi_kapat, "Ctrl+W", foto=False)
        E(m, "Çıkış", self.close, "Ctrl+Q", foto=False)
        m = cubuk.addMenu("Dü&zen")
        E(m, "Hepsini seç", self.liste.selectAll, "Ctrl+A", foto=False)
        self.e_yukari = E(m, "Yukarı al", lambda: self.tasi(-1), "Alt+Up", foto=False)
        self.e_asagi = E(m, "Aşağı al", lambda: self.tasi(1), "Alt+Down", foto=False)
        self.e_cikar = E(m, "Listeden çıkar", self.cikar, "Delete", foto=False)
        self.e_bosalt = E(m, "Listeyi boşalt", self.bosalt, "Ctrl+Shift+Delete", foto=False)
        m.addSeparator()
        self.e_goster = E(m, "Çevrileni klasörde göster", self.goster, "Ctrl+Shift+G", foto=False)
        gorunum = cubuk.addMenu("&Görünüm")
        m = cubuk.addMenu("&Yardım")
        E(m, "Çevirici eğitimi", self.egitim, "F1", foto=False)
        ray = self.arac_cubugu = QToolBar("Araçlar")
        ray.setObjectName("ray")
        ray.setMovable(False)
        ray.setIconSize(QSize(20, 20))
        ray.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, ray)
        for x in ((ekle, "yeni"), (klasor, "klasor"), None, (self.e_yukari, "yukari"), (self.e_asagi, "asagi"), None, (self.e_goster, "goz"), (self.e_cikar, "sil")):
            if x is None:
                ray.addSeparator()
                continue
            e, r = x
            e.setIcon(tema.simge(r))
            e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")
            ray.addAction(e)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        ekle.setIconText(" Dosya ekle")
        t.addAction(ekle)
        b = QWidget(objectName="bosluk")
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        t.addWidget(b)
        self.e_baslat.setIcon(tema.simge("cevir", tema.VURGU_YAZI))
        self.e_baslat.setIconText(" Çevir")
        self.e_baslat.setToolTip("Listedekileri çevir (Ctrl+Enter)")
        t.addAction(self.e_baslat)
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(self.e_baslat)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(gorunum, t)

    # --- liste ---

    def ekle_sor(self):
        turler = [f"{ad} ({' '.join('*' + u for u in uz)})" for ad, uz, _ in cevir.TURLER.values()]
        hepsi = f"Çevrilebilenler ({' '.join('*' + u for u in cevir.UZANTILAR)})"
        yollar = QFileDialog.getOpenFileNames(self, "Çevrilecek dosyalar", self._ini("cevirici_yer") or "", ";;".join((hepsi, *turler)))[0]
        if yollar:
            self.ekle(yollar)

    def klasor_ekle(self):
        if yol := QFileDialog.getExistingDirectory(self, "İçindekileri çevrilecek klasör", self._ini("cevirici_yer") or ""):
            self.ekle([yol])

    def ekle(self, yollar):
        """Dosyaları ve klasörlerin içindekileri listeye koyar; listede olanı ikinci kez almaz."""
        var, yeni, atlanan = {i.yol for i in self.isler}, [], 0
        dolu = False
        for y in map(Path, yollar):
            if y.is_dir():
                L = (Path(k) / ad for k, alt, adlar in os.walk(y) if not alt.sort() and cevir.KLASOR != Path(k).name for ad in sorted(adlar) if cevir.turu(ad))
            else:
                atlanan += not cevir.turu(y)
                L = [y] if cevir.turu(y) else []
            for f in L:
                if len(self.isler) + len(yeni) >= EN_COK:
                    dolu = True
                    break
                if f not in var:
                    var.add(f)
                    yeni.append(Is(f))
        if yeni:
            self._ini("cevirici_yer", str(yeni[0].yol.parent))
        for i in yeni:
            self.isler.append(i)
            o = QTreeWidgetItem([i.yol.name, "", boyut(i.yol.stat().st_size) if i.yol.exists() else "", ""])
            o.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
            o.setToolTip(0, str(i.yol))
            self.liste.addTopLevelItem(o)
        self._yenile()
        self.statusBar().showMessage(f"Listeye en çok {EN_COK} dosya sığar, kalanı eklenmedi." if dolu else
                                     f"{atlanan} dosya bu biçimlerden değil, eklenmedi." if atlanan else "" if yeni else "Eklenecek yeni dosya yok.", 8000)

    def _secili(self):
        return sorted(self.liste.indexOfTopLevelItem(o) for o in self.liste.selectedItems())

    def cikar(self):
        if not self.suren:
            for i in reversed(self._secili()):
                self.liste.takeTopLevelItem(i)
                del self.isler[i]
            self._yenile()

    def bosalt(self):
        if not self.suren:
            self.isler.clear()
            self.liste.clear()
            self._yenile()

    def tasi(self, yon):
        """Seçili dosyaları bir sıra yukarı ya da aşağı alır."""
        L = self._secili()
        if self.suren or not L or L[0] + yon < 0 or L[-1] + yon >= len(self.isler):
            return
        for i in L if yon < 0 else L[::-1]:
            o = self.liste.takeTopLevelItem(i)
            self.liste.insertTopLevelItem(i + yon, o)
            o.setSelected(True)
            self.isler.insert(i + yon, self.isler.pop(i))
        self.liste.scrollToItem(self.liste.topLevelItem(L[0] + yon))
        self._yenile()

    def goster(self):
        i = next((self.isler[i] for i in self._secili() if self.isler[i].cikti), None)
        if i:
            klasorde_goster(i.cikti[0])

    # --- ayarlar ---

    def _ayarla(self, k, v):
        self.a[k] = v
        self._ini("cevirici", self.a)
        self._yenile()

    def yer_sec(self):
        if yol := QFileDialog.getExistingDirectory(self, "Çevrilenler nereye yazılsın?", self.a["klasor"] or self._ini("cevirici_yer") or ""):
            self._ayarla("klasor", yol)

    def _tekler(self):
        """Tek PDF'e girecek dosyalar; birleştirme kapalıysa ya da en az iki dosya yoksa boş."""
        L = [i for i in self.isler if self.a["hedef"][i.tur] == ".pdf"]
        return L if self.a["birlestir"] and len(L) > 1 else []

    def _ayarlari(self):
        """{dosya: onun sonucunu belirleyen ayarlar}. Tek PDF'te sıra ve öteki dosyalar da sonucu değiştirir."""
        tekler = self._tekler()
        birlikte = {"tek": tuple(i.yol for i in tekler)}
        return {i: cevir.etkiler(i.yol, self.a) for i in self.isler} | {i: cevir.etkiler(i.yol, self.a) | birlikte for i in tekler}

    def _bekleyenler(self):
        return [i for i, a in self._ayarlari().items() if i.ayar != a]

    def _yenile(self):
        var, bekleyen, tekler = {i.tur for i in self.isler}, self._bekleyenler(), self._tekler()
        etkili = set().union(*(cevir.etkiler("x" + cevir.TURLER[t][1][0], self.a) for t in var))
        for t, w in self.kartlar.items():
            w.setVisible(t in var)
            w.baslik.setText(f"{cevir.TURLER[t][0].replace('i', 'İ').upper()}  ·  {sum(i.tur == t for i in self.isler)}")
        pdf_sayisi = sum(self.a["hedef"][i.tur] == ".pdf" for i in self.isler)
        if tekler and self.a["hedef"]["pdf"] == ".pdf" and self.a["hedef"]["belge"] not in (".jpg", ".png"):
            etkili.discard("dpi")  # tek belgeye giren PDF küçültülmez
        for k in self.secimler:
            self.satirlar[k].setVisible(k in etkili)
        self.birlestir.setVisible(pdf_sayisi > 1)
        self.birlestir.setChecked(self.a["birlestir"])
        self.ayar_kart.setVisible(bool(var) and any(not o.isHidden() for o in (*(self.satirlar[k] for k in self.secimler), self.birlestir)))
        kl = self.a["klasor"]
        self.yer.setText(kl or f"Her dosyanın yanındaki {cevir.KLASOR} klasörüne")
        self.yanina_d.setVisible(bool(kl))
        bekleyen, tek = set(bekleyen) - set(self.suren), set(tekler)
        for n, i in enumerate(self.isler):
            if i in bekleyen:
                i.durum, i.oran = BEKLIYOR, 0.0
            self._satir_yaz(n, i, i in tek)
        self.bos.setVisible(not self.isler)
        self.liste.setVisible(bool(self.isler))
        self._eylemler()

    def _satir_yaz(self, n, i, tek=None):
        o = self.liste.topLevelItem(n)
        if tek is not None:
            o.setText(1, "Tek PDF" if tek else next(ad for ad, h in cevir.TURLER[i.tur][2] if h == self.a["hedef"][i.tur]).split(",")[0])
        ek = ""
        if i.durum == SURUYOR:
            metin = f"Çevriliyor  %{round(i.oran * 100)}" if i.oran else "Çevriliyor..."
        elif i.durum == HAZIR:
            n_ = len(i.cikti)
            metin = (f"Hazır  ·  {n_} dosya" if n_ > 1 else f"Hazır  ·  {boyut(i.boy)}") + (f"  ·  {i.notlar[0]}" if i.notlar else "")
            ek = "\n".join([str(i.cikti[0] if n_ == 1 else i.cikti[0].parent), *i.notlar])
        elif i.durum == OLMADI:
            metin = f"Olmadı: {i.hata}"
            ek = i.hata
        else:
            metin = i.durum
        o.setText(3, metin)
        o.setToolTip(3, ek)
        o.setIcon(3, tema.simge("uyari", tema.VURGU) if i.durum == OLMADI or i.notlar and i.durum == HAZIR else tema.simge("tik", tema.YAZI2) if i.durum == HAZIR else QIcon())

    def _eylemler(self):
        secili, bos = self._secili(), not self.suren
        n = len(self._bekleyenler())
        self.e_baslat.setEnabled(bos and n > 0)
        self.e_dur.setEnabled(not bos)
        self.baslat_d.setEnabled(n > 0 or not bos)
        self.baslat_d.setText("Durduruluyor..." if self.kosu["dur"] and not bos else "Durdur" if not bos else f"{n} dosyayı çevir" if n else "Hepsi çevrildi" if self.isler else "Çevir")
        for e in (self.e_yukari, self.e_asagi, self.e_cikar):
            e.setEnabled(bos and bool(secili))
        self.e_bosalt.setEnabled(bos and bool(self.isler))
        self.e_goster.setEnabled(any(self.isler[i].cikti for i in secili))
        for o in (*self.hedefler.values(), *self.secimler.values(), self.birlestir, self.yer_d, self.yanina_d):
            o.setEnabled(bos)

    def bildir(self, *a, **k):
        """Liste yukarıdan dolar: bildirim altta durur ki dosyaları örtmesin."""
        super().bildir(*a, **k)
        self.bildirim.move(self.bildirim.x(), self.centralWidget().geometry().bottom() - self.bildirim.height() - 16)

    def tema_degisti(self):
        self.e_baslat.setIcon(tema.simge("cevir", tema.VURGU_YAZI))
        self._yenile()

    # --- çevirme ---

    def baslat(self):
        """Bekleyenleri sırayla çevirir. Tek PDF'e gireceklerden biri bile bekliyorsa belge baştan kurulur."""
        L, tekler = self._bekleyenler(), self._tekler()
        if self.suren or not L:
            return
        a = {**self.a, "hedef": dict(self.a["hedef"])}
        kosu, self.hazir_say, self.son_cikti = {"dur": False}, 0, None
        self.kosu, ayarlar = kosu, self._ayarlari()
        tek = set(tekler)
        ayri = [i for i in L if i not in tek]
        birlikte = tekler if len(ayri) < len(L) else []
        self.suren = ayri + birlikte
        for i in self.suren:
            i.durum, i.ayar_yeni, i.oran = BEKLIYOR, ayarlar[i], 0.0

        def ilerle(i, o):
            if kosu["dur"]:
                raise cevir.Vazgecildi
            self.ilerledi.emit(i, o)

        def tek_is(i):
            ilerle(i, 0.0)
            yazilan, notlar = cevir.cevir(i.yol, a, lambda o: ilerle(i, o))
            return yazilan, notlar, sum(y.stat().st_size for y in yazilan)

        def toplu_is():
            return cevir.tek_pdf([i.yol for i in birlikte], a, lambda n, o: ilerle(birlikte[n], o))
        for i in ayri:
            self.isci.ekle(i, lambda i=i: tek_is(i))
        if birlikte:
            self.isci.ekle(birlikte, toplu_is)
        self._yenile()

    def durdur(self):
        """Süren dosya ilk fırsatta bırakılır; bitenler kalır."""
        if self.suren:
            self.kosu["dur"] = True
            self._eylemler()

    def _ilerledi(self, i, oran):
        if i in self.suren:
            i.durum, i.oran = SURUYOR, oran
            self._satir_yaz(self.isler.index(i), i)

    def _bitti(self, etiket, sonuc):
        if isinstance(etiket, list):
            if not self.suren:
                return
            hedef, notlar, hatalar = sonuc
            boy = hedef.stat().st_size if hedef else 0
            for n, i in enumerate(etiket):
                self._kapandi(i, [] if n in hatalar else [hedef], notlar.get(n, []), hatalar.get(n, ""), boy)
        elif etiket in self.suren:
            self._kapandi(etiket, *sonuc[:2], "", sonuc[2])

    def _olmadi(self, etiket, hata):
        for i in etiket if isinstance(etiket, list) else [etiket]:
            if i in self.suren:
                self._kapandi(i, [], [], hata)

    def _kapandi(self, i, cikti, notlar, hata, boy=0):
        self.suren.remove(i)
        if self.kosu["dur"] and not cikti:
            i.durum = BEKLIYOR
        else:
            i.durum, i.cikti, i.notlar, i.hata, i.boy, i.ayar = HAZIR if cikti else OLMADI, cikti, notlar, hata, boy, i.ayar_yeni
            self.hazir_say += bool(cikti)
            self.son_cikti = cikti[0] if cikti else self.son_cikti
        if self.suren:
            self._satir_yaz(self.isler.index(i), i)
            return
        self._yenile()
        if self.hazir_say:
            self.bildir(f"{self.hazir_say} dosya çevrildi." + (" Kalanlar durduruldu." if self.kosu["dur"] else ""), self.son_cikti)

    # --- Tayf'ın öbür modülleriyle ortak ---

    def proje_yukle(self, yol):
        self.ekle([yol])

    def dragEnterEvent(self, e):
        L = e.mimeData().urls()
        if L and any(u.isLocalFile() and (cevir.turu(u.toLocalFile()) or Path(u.toLocalFile()).is_dir()) for u in L):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.ekle([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def kaydedilmemis(self):
        """Çevirme sürerken kapatmadan önce sorulur."""
        return bool(self.suren)

    def ozet(self):
        if not self.isler:
            return None
        n = sum(i.durum == HAZIR for i in self.isler)
        return {"ad": f"{len(self.isler)} dosya", "uyari": False, "durum": "Çevriliyor" if self.suren else f"{n} dosya çevrildi" if n else "Bekliyor"}

    def birakilabilir(self):
        if not self.suren:
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "Çevirme daha bitmedi. Kalanlar bırakılsın mı? Çevrilen dosyalar yerinde kalır.", parent=self)
        birak = k.addButton("Kalanları bırak", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return k.clickedButton() is birak

    def belge_birak(self):
        self.kosu["dur"] = True
        self.isci.bosalt()
        self.suren = []
        self.bosalt()

    def bitir(self):
        """Tayf kapanıyor: süren dosya ilk fırsatta bırakılır."""
        self.kosu["dur"] = True
        self.isci.bosalt()
        self.isci.kapat()

    def egitim(self):
        from egitim import cevir_egitimi
        cevir_egitimi(self)
