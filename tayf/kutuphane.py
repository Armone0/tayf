# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraf kütüphanesi: eklenen klasörlerdeki bütün fotoğraflar tek yerde; aranır, sıralanır, benzerleri bulunur, adları değişir."""
import json
from pathlib import Path

from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPixmap
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

import arsiv
import dosya
import islem
import tema
from arsiv import duz
from parcalar import Isci, qresim, resim_simgesi

YOL, RESIM = Qt.UserRole, Qt.UserRole + 1
ISARETLER = [("Bütün işaretler", None, ()), ("Seçilenler", "bayrak", (1,)), ("Reddedilenler dışında", "bayrak", (0, 1)), ("Reddedilenler", "bayrak", (-1,)),
             *((f"{ad} etiketliler", "renk_etiketi", (n,)) for n, (ad, _) in enumerate(islem.ETIKET_RENK, 1))]


class AdPenceresi(QDialog):
    """Toplu adlandırma: desen yazılırken eski ve yeni adlar yan yana görünür."""
    def __init__(self, ebeveyn, fotolar):
        super().__init__(ebeveyn)
        self.setWindowTitle("Yeniden adlandır - Tayf")
        self.resize(620, 460)
        self.fotolar, self.plan = fotolar, []
        self.desen = QLineEdit("{tarih} {no}")
        self.liste, self.durum = QListWidget(), QLabel(wordWrap=True)
        self.dugmeler = QDialogButtonBox()
        self.tamam = self.dugmeler.addButton("Adları değiştir", QDialogButtonBox.AcceptRole)
        self.dugmeler.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        self.dugmeler.accepted.connect(self.accept)
        self.dugmeler.rejected.connect(self.reject)
        d = QVBoxLayout(self)
        d.addWidget(QLabel("Yeni ad:"))
        d.addWidget(self.desen)
        d.addWidget(QLabel("{ad}: şimdiki ad   {tarih}: çekim tarihi   {no}: ekrandaki sıraya göre numara", objectName="ipucu"))
        d.addWidget(self.liste, 1)
        d.addWidget(self.durum)
        d.addWidget(self.dugmeler)
        self.desen.textChanged.connect(self._goster)
        self._goster()

    def _goster(self):
        try:
            self.plan, hata = arsiv.ad_plani(self.fotolar, self.desen.text()), ""
        except (OSError, ValueError) as e:
            self.plan, hata = [], str(e)
        n = sum(e.name != y.name for e, y in self.plan)
        self.liste.clear()
        self.liste.addItems([f"{e.name}  →  {y.name}" for e, y in self.plan])
        self.durum.setText(hata or (f"{n} fotoğrafın adı değişecek. Ayarları da birlikte taşınır." if n else "Bu desen hiçbir adı değiştirmiyor."))
        self.tamam.setEnabled(n > 0)


class Kutuphane(QDialog):
    ac = pyqtSignal(object)
    kunye_degisti = pyqtSignal(dict)  # {yol: {anahtar: değer}}
    adlandirildi = pyqtSignal(dict)  # {eski yol: yeni yol}
    istendi = pyqtSignal(str, list)  # "kontakt" ya da "moodboard", yollar
    ilerledi = pyqtSignal(str)

    def __init__(self, ebeveyn, kayit):
        super().__init__(ebeveyn, Qt.Window)
        self.setWindowTitle("Kütüphane - Tayf")
        self.resize(1240, 720)
        self.kayit, self.onbellek = kayit, kayit.with_name("kutuphane_onbellek.json")
        self.engel = lambda yollar: ""  # adı değiştirilemeyecek fotoğraf varsa nedeni
        try:
            v = json.loads(kayit.read_text(encoding="utf-8"))
            self.klasorler = [k for k in v["klasorler"] if isinstance(k, str)]
            self.koleksiyonlar = arsiv.koleksiyonlar(v)
        except (OSError, ValueError, KeyError, TypeError):
            self.klasorler, self.koleksiyonlar = [], []
        self.tarayici, self.kucuk, self.bulucu = Isci(self, True), Isci(self, False), Isci(self, True)
        self.tarayici.bitti.connect(self._tarayici_bitti)
        self.tarayici.hata.connect(lambda _, m: self.bilgi.setText(f"Taranamadı: {m}"))
        self.kucuk.bitti.connect(self._resim_geldi)
        self.bulucu.bitti.connect(lambda _, sonuc: self._bulundu(sonuc))
        self.bulucu.hata.connect(lambda _, m: self._bulundu(None, f"Aranamadı: {m}"))
        self.nesil = 0            # her taramada artar; eski taramanın sonucu atılır
        self.kunyeler, self.ogeler, self.basliklar, self.resimler = {}, {}, [], {}
        self.benzer, self.araniyor, self.dur = None, False, False
        self.son_ad = {}          # son toplu adlandırma: {yeni: eski}
        self.panel_yol = None     # Bilgi panelindeki fotoğraf
        self.ara = QLineEdit(placeholderText="Ada, klasöre, etikete, başlığa ya da nota göre ara", clearButtonEnabled=True)
        self.yildiz = QComboBox()
        self.yildiz.addItems(["Bütün yıldızlar"] + [f"{'★' * n} ve üstü" for n in range(1, 6)])
        self.isaret = QComboBox()
        self.isaret.addItems([i[0] for i in ISARETLER])
        self.klasor, self.makine, self.lens, self.koleksiyon, self.sira = (QComboBox() for _ in range(5))
        for k, ad in ((self.klasor, "Klasör"), (self.makine, "Makine"), (self.lens, "Lens"), (self.koleksiyon, "Koleksiyon"), (self.sira, "Sıralama"), (self.yildiz, "Yıldız"), (self.isaret, "Bayrak ve renk")):
            k.setAccessibleName(ad)
        self.klasor.setMinimumWidth(140)
        self.makine.setMinimumWidth(140)
        self.makine.addItem("Bütün makineler", None)
        self.lens.addItem("Bütün lensler", None)
        self.lens.setFixedWidth(130)  # lens adları uzun; tamamı ipucunda ve açılan listede
        self.lens.view().setTextElideMode(Qt.ElideNone)
        self.lens.currentTextChanged.connect(self.lens.setToolTip)
        self.lens.hide()  # seçilecek lens bulununca görünür
        self.koleksiyon.setMinimumWidth(170)
        self.sira.addItems([s[0] for s in arsiv.SIRALAR])
        self.grupla = QCheckBox("Grupla")
        self.grupla.setToolTip("Ada göre harf harf, tarihe göre ay ay, yıldıza göre yıldız yıldız ayırır")
        ekle, self.kaldir, self.etiket_d = QPushButton("Klasör ekle..."), QPushButton("Klasörü çıkar"), QPushButton("Etiketle...")
        self.kaldir.setToolTip("Yalnız kütüphaneden çıkarır; dosyalar yerinde kalır")
        sakla, self.kol_sil = QPushButton("Aramayı sakla..."), QPushButton("Koleksiyonu sil")
        sakla.setToolTip("Şu anki aramayı, yıldızı, bayrağı, klasörü, makineyi ve lensi bir adla saklar; listeden seçince uyan fotoğraflar gelir")
        self.kol_sil.setToolTip("Yalnız saklanan aramayı siler; fotoğraflar yerinde kalır")
        self.benzer_d, self.ad_d, self.ad_geri = QPushButton("Benzerleri bul"), QPushButton("Yeniden adlandır..."), QPushButton("Adlandırmayı geri al")
        self.benzer_d.setToolTip("Ekrandaki fotoğraflar arasında aynı ve benzer olanları yan yana getirir; hiçbirini silmez")
        self.ad_geri.hide()
        self.arac_d, m = QPushButton("Araçlar"), QMenu(self)
        self.secim_isi = [m.addAction(ad, lambda f=f: f(self._secili())) for ad, f in (
            ("Seçililerden kontakt baskı (PDF)...", lambda s: self.istendi.emit("kontakt", s)),
            ("Seçililerden moodboard (Akana'da)", lambda s: self.istendi.emit("moodboard", s)),
            ("Seçilileri etiketlerine göre klasörle...", self._klasorle_sor))]
        m.addSeparator()
        m.addAction("Taşınmış fotoğrafları ve klasörleri bul...", self.kayip_bul)
        m.aboutToShow.connect(lambda: [e.setEnabled(bool(self._secili())) for e in self.secim_isi])
        tema.menu_tak(self.arac_d, m)
        ust, alt = QHBoxLayout(), QHBoxLayout()
        for o, pay in ((self.ara, 1), (self.yildiz, 0), (self.isaret, 0), (self.klasor, 0), (self.makine, 0), (self.lens, 0), (ekle, 0), (self.kaldir, 0)):
            ust.addWidget(o, pay)
        for o in (self.koleksiyon, sakla, self.kol_sil, self.sira, self.grupla, None, self.benzer_d, self.etiket_d, self.ad_d, self.ad_geri, self.arac_d):
            alt.addWidget(o) if o is not None else alt.addStretch(1)  # boş QComboBox yanlış sayılır
        self.liste = QListWidget()
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setSelectionMode(QListWidget.ExtendedSelection)
        self.liste.setUniformItemSizes(True)
        self.liste.setIconSize(QSize(150, 110))
        self.liste.setGridSize(QSize(170, 150))
        self.bilgi = QLabel(objectName="ipucu")
        orta = QHBoxLayout()
        orta.addWidget(self.liste, 1)
        orta.addWidget(self._panel_kur())
        d = QVBoxLayout(self)
        d.addLayout(ust)
        d.addLayout(alt)
        d.addLayout(orta, 1)
        d.addWidget(self.bilgi)
        bos = QPixmap(150, 110)
        bos.fill(QColor(tema.CUBUK))
        self.bos = QIcon(bos)
        self.bekle = QTimer(self, singleShot=True, interval=120, timeout=self._gorunenleri_ciz)
        self.liste.verticalScrollBar().valueChanged.connect(lambda _: self.bekle.start())
        self.ilerledi.connect(self.bilgi.setText)
        self.ara.textChanged.connect(lambda _: self._suz())
        for k in (self.yildiz, self.isaret, self.klasor, self.makine, self.lens):
            k.currentIndexChanged.connect(lambda _: self._suz())
        self.sira.currentIndexChanged.connect(lambda _: self._diz())
        self.grupla.toggled.connect(lambda _: self._diz())
        self.koleksiyon.activated.connect(self._koleksiyon_ac)
        self.liste.itemActivated.connect(self._ac)
        self.liste.itemSelectionChanged.connect(self._secim)
        for b, islev in ((ekle, self._klasor_sec), (self.kaldir, self._klasor_cikar), (self.etiket_d, self._etiket_sor), (sakla, self._koleksiyon_sor),
                         (self.kol_sil, self._koleksiyon_sil), (self.benzer_d, self._benzer_bas), (self.ad_d, self._ad_sor), (self.ad_geri, self.ad_geri_al)):
            b.clicked.connect(lambda _, f=islev: f())
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)  # arama kutusunda Enter pencere açmasın
        self._koleksiyon_doldur()
        self._secim()

    def _panel_kur(self):
        self.panel = QWidget()
        self.panel.setFixedWidth(250)
        self.cekim = QLabel(objectName="ad", wordWrap=True)
        self.cekim.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.baslik, self.not_ = QLineEdit(placeholderText="Başlık yok"), QPlainTextEdit(placeholderText="Not yok")
        self.baslik.setAccessibleName("Başlık")
        self.not_.setAccessibleName("Not")
        self.not_.setTabChangesFocus(True)
        self.yazma = QTimer(self, singleShot=True, interval=800, timeout=self.yazilani_kaydet)
        self.kirli = False  # panelde henüz yazılmamış değişiklik var
        self.baslik.textEdited.connect(lambda _: self._yaziliyor())
        self.not_.textChanged.connect(self._yaziliyor)
        d = QVBoxLayout(self.panel)
        d.setContentsMargins(8, 0, 0, 0)
        for o in (QLabel("Bilgi", objectName="altbaslik"), self.cekim, QLabel("Başlık", objectName="grup"), self.baslik, QLabel("Not", objectName="grup")):
            d.addWidget(o)
        d.addWidget(self.not_, 1)
        return self.panel

    # ---------- klasörler ve tarama ----------

    def yenile(self):
        """Klasörleri yeniden tarar; dışarıda eklenen ya da silinen fotoğraflar da görünür."""
        self.yazilani_kaydet()
        secili = self.klasor.currentData()
        self.klasor.blockSignals(True)
        self.klasor.clear()
        self.klasor.addItem("Bütün klasörler", None)
        for k in self.klasorler:
            self.klasor.addItem(Path(k).name or k, k)
        self.klasor.setCurrentIndex(max(0, self.klasor.findData(secili)))
        self.klasor.blockSignals(False)
        self.bilgi.setText("Taranıyor..." if self.klasorler else "Klasör ekle'ye basıp fotoğraflarının durduğu klasörü seç.")
        self.nesil += 1
        klasorler = list(self.klasorler)
        self.tarayici.ekle(("tara", self.nesil), lambda: arsiv.tara(klasorler, self.onbellek))

    def _kaydet(self):
        dosya.json_yaz(self.kayit, {"klasorler": self.klasorler, "koleksiyonlar": self.koleksiyonlar})

    def _klasor_sec(self):
        yol = QFileDialog.getExistingDirectory(self, "Kütüphaneye klasör ekle")
        if yol:
            self.klasor_ekle(yol)

    def klasor_ekle(self, yol):
        yol = str(Path(yol))
        if yol not in self.klasorler:
            self.klasorler.append(yol)
            self._kaydet()
            self.yenile()

    def _klasor_cikar(self):
        k = self.klasor.currentData()
        if k is None:
            self.bilgi.setText("Önce soldaki listeden çıkarılacak klasörü seç.")
            return
        self.klasorler.remove(k)
        self._kaydet()
        self.yenile()

    def _tarayici_bitti(self, etiket, sonuc):
        tur, nesil = etiket
        if nesil != self.nesil:
            return
        if tur == "tara":
            self.yazilani_kaydet()
            eski, self.kunyeler = self.kunyeler, sonuc
            isaret = ("bayrak", "renk_etiketi")  # işareti değişen küçük resim yeniden çizilir
            self.resimler = {y: r for y, r in self.resimler.items() if y in sonuc and y in eski and all(sonuc[y][a] == eski[y][a] for a in isaret)}
            self._cekim_doldur()
            self._diz()
            if any(k["bilgi"] is None for k in sonuc.values()):  # çekim bilgisi yavaş okunur; fotoğraflar beklemeden görünsün
                yollar = list(sonuc)
                self.tarayici.ekle(("cekim", nesil), lambda: arsiv.cekimleri_oku(
                    yollar, self.onbellek, lambda: self.nesil != nesil, lambda n, t: self.ilerledi.emit(f"Çekim bilgisi okunuyor: {n} / {t}")))
            return
        for y, k in sonuc.items():
            self.kunyeler[y].update(k)
        self._cekim_doldur()
        self._diz() if self.sira.currentIndex() == 1 else self._suz()
        self._panel_goster()

    def _cekim_doldur(self, **ek):
        """Makine ve lens listeleri. ek: listede olmasa da seçilecek makine ya da lens (koleksiyondan)."""
        for ad, kutu in (("makine", self.makine), ("lens", self.lens)):
            secili, hepsi = ek.get(ad) or kutu.currentData(), kutu.itemText(0)
            kutu.blockSignals(True)
            kutu.clear()
            kutu.addItem(hepsi, None)
            for m in sorted({k[ad] for k in self.kunyeler.values() if k[ad]} | ({secili} if secili else set())):
                kutu.addItem(m, m)
            kutu.setCurrentIndex(max(0, kutu.findData(secili)))
            kutu.blockSignals(False)
        self.lens.setToolTip(self.lens.currentText())
        self.lens.view().setMinimumWidth(self.lens.view().sizeHintForColumn(0) + 24)
        self.lens.setVisible(self.lens.count() > 2 or self.lens.currentIndex() > 0)

    # ---------- liste ----------

    def _diz(self):
        """Listeyi baştan kurar: sıraya ya da benzerlik gruplarına göre. Seçim korunur."""
        secili = {y for y, o in self.ogeler.items() if o.isSelected()}
        self.kucuk.bosalt()
        self.liste.blockSignals(True)
        self.liste.clear()
        self.ogeler, self.basliklar = {}, []
        if self.benzer is None:
            gruplar, basliksiz = arsiv.sirala(self.kunyeler, self.sira.currentIndex()), not self.grupla.isChecked()
        else:
            gruplar, basliksiz = [("Birebir aynı" if ayni else "Benzer", [y for y in ys if y in self.kunyeler]) for ayni, ys in self.benzer], False
            gruplar = [g for g in gruplar if len(g[1]) > 1]
        for o in (self.sira, self.grupla):
            o.setEnabled(self.benzer is None)
        for ad, yollar in gruplar:
            if not basliksiz:
                b = QListWidgetItem(tema.simge("klasor"), "")
                b.setFlags(Qt.ItemIsEnabled)  # seçilemez, yalnız başlık
                self.liste.addItem(b)
                self.basliklar.append((b, ad, yollar))
            for y in yollar:
                o = QListWidgetItem(self.resimler.get(y, self.bos), "")
                o.setData(YOL, y)
                o.setData(RESIM, y in self.resimler)
                self._yaz(o)
                self.liste.addItem(o)
                o.setSelected(y in secili)
                self.ogeler[y] = o
        self.liste.blockSignals(False)
        self._suz()

    def _yaz(self, o):
        y = o.data(YOL)
        k = self.kunyeler[y]
        bas = {1: "✓", 0: "", -1: "✕"}[k["bayrak"]] + "★" * k["yildiz"]
        o.setText(bas + " " * bool(bas) + y.name)
        o.setToolTip("\n".join(filter(None, [k["baslik"], str(y), k["etiket"] and f"Etiketler: {', '.join(k['etiket'])}"])))

    def _suz(self):
        sozler, en_az, klasor, makine = duz(self.ara.text()).split(), self.yildiz.currentIndex(), self.klasor.currentData(), self.makine.currentData()
        klasor, lens, n = klasor and Path(klasor), self.lens.currentData(), 0
        _, isaret, degerler = ISARETLER[self.isaret.currentIndex()]
        self.liste.blockSignals(True)
        for y, o in self.ogeler.items():
            k = self.kunyeler[y]
            metin = duz(" ".join([y.name, y.parent.name, *k["etiket"], k["baslik"], k["not"]]))
            uygun = (k["yildiz"] >= en_az and all(s in metin for s in sozler) and (klasor is None or klasor in y.parents)
                     and (makine is None or k["makine"] == makine) and (lens is None or k["lens"] == lens) and (isaret is None or k[isaret] in degerler))
            o.setHidden(not uygun)
            if not uygun:
                o.setSelected(False)  # görünmeyen fotoğraf etiketlenmesin
            n += uygun
        for b, ad, yollar in self.basliklar:
            kac = sum(not self.ogeler[y].isHidden() for y in yollar)
            b.setHidden(not kac)
            b.setText(f"{ad}\n{kac} fotoğraf")
        self.liste.blockSignals(False)
        if self.araniyor:
            pass  # ilerleme yazısı dursun
        elif self.benzer is not None:
            self.bilgi.setText(f"{len(self.basliklar)} grup, {n} fotoğraf · Hiçbiri silinmez, hangisinin kalacağına sen karar ver" if self.basliklar else
                               "Aynı ya da benzer fotoğraf bulunamadı.")
        elif self.klasorler:
            sinir = f" · Yalnız ilk {arsiv.EN_COK} fotoğraf gösteriliyor, daha dar bir klasör ekle" if len(self.kunyeler) >= arsiv.EN_COK else ""
            self.bilgi.setText(f"{n} / {len(self.ogeler)} fotoğraf · Çift tıkla: aç · Ctrl ya da Shift ile birkaçını seçip etiketle{sinir}")
        self._secim()
        self.bekle.start()

    def _gorunenleri_ciz(self):
        """Küçük resimler yalnız ekrana gelince üretilir."""
        self.kucuk.bosalt()
        alan = self.liste.viewport().rect()
        for y, o in self.ogeler.items():
            if not o.isHidden() and not o.data(RESIM) and alan.intersects(self.liste.visualItemRect(o)):
                self.kucuk.ekle(y, lambda y=y: qresim(dosya.kucuk_resim(y)))

    def _resim_geldi(self, yol, resim):
        o = self.ogeler.get(yol)
        if o:
            renk = self.kunyeler[yol]["renk_etiketi"]
            self.resimler[yol] = resim_simgesi(resim, renk and islem.ETIKET_RENK[renk - 1][1], self.kunyeler[yol]["bayrak"] < 0)
            o.setIcon(self.resimler[yol])
            o.setData(RESIM, True)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.bekle.start()

    def _ac(self, oge):
        if oge.data(YOL):
            self.yazilani_kaydet()  # fotoğraf açılırken eski başlık okunmasın
            self.ac.emit(oge.data(YOL))

    def _secili(self):
        """Ekrandaki sırayla."""
        return [y for y, o in self.ogeler.items() if o.isSelected()]

    # ---------- künye: etiket, başlık, not ----------

    def _secim(self):
        self.yazilani_kaydet()
        secili = self._secili()
        self.etiket_d.setEnabled(bool(secili))
        self.ad_d.setEnabled(bool(secili))
        self.panel_yol = secili[0] if len(secili) == 1 else None
        self._panel_goster()

    def _panel_goster(self):
        k = self.kunyeler.get(self.panel_yol)
        n = len(self.liste.selectedItems())
        self.cekim.setText(k["bilgi"] if k and k["bilgi"] is not None else "Okunuyor..." if k else
                           f"{n} fotoğraf seçili" if n else "Bir fotoğraf seç; makinesi, lensi ve çekim tarihi burada görünür.")
        if self.kirli:
            return  # yazılmakta olan metne dokunma
        self.not_.blockSignals(True)
        for kutu, metin, simdi in ((self.baslik.setText, k["baslik"] if k else "", self.baslik.text()),
                                   (self.not_.setPlainText, k["not"] if k else "", self.not_.toPlainText())):
            if metin != simdi:
                kutu(metin)
        self.not_.blockSignals(False)
        self.baslik.setEnabled(bool(k))
        self.not_.setEnabled(bool(k))

    def _yaziliyor(self):
        self.kirli = True
        self.yazma.start()

    def yazilani_kaydet(self):
        """Başlık ve nottaki bekleyen değişikliği fotoğrafın ayar dosyasına yazar."""
        if not self.kirli:
            return
        self.kirli = False
        self.yazma.stop()
        yeni = {"baslik": self.baslik.text(), "not": self.not_.toPlainText()}
        k = self.kunyeler.get(self.panel_yol)
        if k and any(k[a] != v for a, v in yeni.items()):
            self._kunye_degistir({self.panel_yol: yeni})

    def _kunye_degistir(self, yeni):
        self.kunye_degisti.emit(yeni)
        for y in yeni:
            self.kunyeler[y].update(dosya.kunye_oku(y))  # yazılamadıysa diskteki görünsün
            if y in self.ogeler:
                self._yaz(self.ogeler[y])

    def _etiket_sor(self):
        secili = self.liste.selectedItems()
        etiketler = [self.kunyeler[o.data(YOL)]["etiket"] for o in secili]
        ortak = [e for e in etiketler[0] if all(e in d for d in etiketler)]
        metin, tamam = QInputDialog.getText(self, "Etiketle", f"{len(secili)} fotoğraf. Etiketleri virgülle ayır:", text=", ".join(ortak))
        if tamam:
            self.etiketle(secili, ortak, [e.strip() for e in metin.split(",") if e.strip()])

    def etiketle(self, secili, ortak, yeni):
        """Seçililerin ortak etiketlerini yenisiyle değiştirir; yalnız birinde olan etikete dokunmaz."""
        self._kunye_degistir({y: {"etiket": list(dict.fromkeys([e for e in self.kunyeler[y]["etiket"] if e not in ortak] + yeni))}
                              for y in (o.data(YOL) for o in secili)})
        self._suz()

    # ---------- akıllı koleksiyonlar ----------

    def _koleksiyon_doldur(self, secili=""):
        self.koleksiyon.clear()
        self.koleksiyon.addItem("Koleksiyon seç")
        self.koleksiyon.addItems([k["ad"] for k in self.koleksiyonlar])
        self.koleksiyon.setCurrentIndex(max(0, self.koleksiyon.findText(secili, Qt.MatchExactly | Qt.MatchCaseSensitive)))
        self.kol_sil.setEnabled(self.koleksiyon.currentIndex() > 0)

    def _koleksiyon_sor(self):
        ad, tamam = QInputDialog.getText(self, "Aramayı sakla", "Koleksiyonun adı:", text=self.koleksiyon.currentText() if self.koleksiyon.currentIndex() else "")
        ad = ad.strip()
        if tamam and ad and (all(k["ad"] != ad for k in self.koleksiyonlar) or QMessageBox.question(
                self, "Aramayı sakla", f'"{ad}" zaten var. Değiştirilsin mi?') == QMessageBox.Yes):
            self.koleksiyon_sakla(ad)

    def koleksiyon_sakla(self, ad):
        yeni = {"ad": ad, "ara": self.ara.text(), "yildiz": self.yildiz.currentIndex(), "isaret": self.isaret.currentIndex(), "klasor": self.klasor.currentData(), "makine": self.makine.currentData(), "lens": self.lens.currentData()}
        self.koleksiyonlar = [k for k in self.koleksiyonlar if k["ad"] != ad] + [yeni]
        self._kaydet()
        self._koleksiyon_doldur(ad)

    def _koleksiyon_ac(self, i):
        self.kol_sil.setEnabled(i > 0)
        k = self.koleksiyonlar[i - 1] if i else {"ara": "", "yildiz": 0, "isaret": 0, "klasor": None, "makine": None, "lens": None}
        klasor = self.klasor.findData(k["klasor"]) if k["klasor"] else 0
        self.makine.setCurrentIndex(0)
        self.lens.setCurrentIndex(0)
        self._cekim_doldur(makine=k["makine"], lens=k["lens"])
        self.ara.setText(k["ara"])
        self.yildiz.setCurrentIndex(k["yildiz"])
        self.isaret.setCurrentIndex(k["isaret"])
        self.klasor.setCurrentIndex(max(0, klasor))
        self._suz()
        if klasor < 0:
            self.bilgi.setText(f"Bu koleksiyonun klasörü ({Path(k['klasor']).name}) artık kütüphanede değil; bütün klasörlerde arandı.")

    def _koleksiyon_sil(self):
        i = self.koleksiyon.currentIndex()
        if i > 0:
            del self.koleksiyonlar[i - 1]
            self._kaydet()
            self._koleksiyon_doldur()

    # ---------- benzer fotoğraflar ----------

    def _benzer_bas(self):
        """Tek düğme: başlat, sürerken durdur, bitince bütün fotoğraflara dön."""
        if self.araniyor:
            self.dur = True
            self.benzer_d.setEnabled(False)  # işçi durunca açılır
        elif self.benzer is not None:
            self.benzer = None
            self.benzer_d.setText("Benzerleri bul")
            self._diz()
        else:
            yollar = [y for y, o in self.ogeler.items() if not o.isHidden()]
            self.araniyor, self.dur = True, False
            self.benzer_d.setText("Aramayı durdur")
            self.bilgi.setText("Aynı dosyalar aranıyor...")
            self.bulucu.ekle("", lambda: arsiv.benzerler(yollar, lambda: self.dur, lambda n, t: self.ilerledi.emit(f"Benzerler aranıyor: {n} / {t}")))

    def _bulundu(self, sonuc, hata="Arama durduruldu."):
        self.araniyor, self.benzer = False, sonuc
        self.benzer_d.setEnabled(True)
        self.benzer_d.setText("Benzerleri bul" if sonuc is None else "Bütün fotoğraflara dön")
        self._diz()
        if sonuc is None:
            self.bilgi.setText(hata)

    # ---------- toplu adlandırma ----------

    def _ad_uygun(self, yollar, tarih_gerek=True):
        self.yazilani_kaydet()
        engel = ("Benzer arama sürüyor. Önce durdur ya da bitmesini bekle." if self.araniyor else
                 "Çekim tarihleri okunuyor. Birazdan yeniden dene." if tarih_gerek and any(self.kunyeler[y]["tarih"] is None for y in yollar)
                 else self.engel(yollar))
        if engel:
            QMessageBox.information(self, "Yeniden adlandır", engel)
        return not engel

    def _ad_sor(self):
        secili = self._secili()
        if self._ad_uygun(secili):
            d = AdPenceresi(self, [(y, arsiv.an(self.kunyeler[y])) for y in secili])
            if d.exec_() == QDialog.Accepted and self._ad_uygun(secili, False):
                self.adlandir(d.plan)

    def _klasorle_sor(self, secili):
        if not self._ad_uygun(secili, False):
            return
        try:
            plan = arsiv.klasor_plani([(y, self.kunyeler[y]["etiket"]) for y in secili])
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Klasörle", str(e))
            return
        if not plan:
            QMessageBox.information(self, "Klasörle", "Taşınacak fotoğraf yok: seçililerin etiketi yok ya da zaten etiketinin klasöründe.")
            return
        adlar = list(dict.fromkeys(y.parent.name for _, y in plan))
        if QMessageBox.question(self, "Klasörle", f"{len(plan)} fotoğraf, ayarlarıyla birlikte bulunduğu yerdeki şu klasörlere taşınsın mı?\n\n"
                                f"{', '.join(adlar[:12])}{'...' if len(adlar) > 12 else ''}\n\nBirden çok etiketi olan, ilk etiketinin klasörüne gider. "
                                "Sonra geri alabilirsin.") == QMessageBox.Yes:
            self.adlandir(plan)

    def kayip_bul(self):
        """Yeri değişmiş kütüphane klasörlerini ve fotoğrafı dışarıda taşınmış ayar dosyalarını bulup bağlar."""
        self.yazilani_kaydet()
        if self.araniyor or any(k["bilgi"] is None for k in self.kunyeler.values()):
            QMessageBox.information(self, "Taşınmış fotoğraflar", "Kütüphane hâlâ okunuyor. Birazdan yeniden dene.")
            return
        for k in [k for k in self.klasorler if not Path(k).is_dir()]:
            if QMessageBox.question(self, "Taşınmış klasör", f"Bu klasör yerinde yok:\n{k}\n\nYeni yerini göstermek ister misin?") != QMessageBox.Yes:
                continue
            yeni = QFileDialog.getExistingDirectory(self, f"{Path(k).name} nerede?")
            if yeni:
                yeni = str(Path(yeni))
                self.klasorler = list(dict.fromkeys(yeni if x == k else x for x in self.klasorler))
                for x in self.koleksiyonlar:
                    x["klasor"] = yeni if x["klasor"] == k else x["klasor"]
                self._kaydet()
                self.yenile()
                return  # ayarlar yeni yer tarandıktan sonra aranır
        liste = arsiv.sahipsizler(self.klasorler, self.kunyeler)
        bulunan = [(e, y) for e, y in liste if y]
        kalan = "\n".join(str(e) for e, y in liste if not y)
        kalan = f"\n\nŞu fotoğraflar bulunamadı; bulundukları klasörü kütüphaneye ekleyip yeniden dene:\n{kalan[:600]}" if kalan else ""
        if not bulunan:
            QMessageBox.information(self, "Taşınmış fotoğraflar", "Fotoğrafından ayrı kalmış ayar yok." if not liste else "Ayarı olan ama kendisi yerinde olmayan fotoğraf var." + kalan)
            return
        if QMessageBox.question(self, "Taşınmış fotoğraflar", f"{len(bulunan)} fotoğraf başka klasöre taşınmış, ayarları eski yerinde kalmış. "
                                f"Ayarları yanlarına taşınsın mı?{kalan}") != QMessageBox.Yes:
            return
        hata = self.engel([y for _, y in bulunan])  # açık fotoğrafın ayarı ekrandakiyle çakışmasın
        for e, y in bulunan if not hata else []:
            try:
                arsiv.sahiplendir(e, y)
            except OSError as h:
                hata = f"{e.name}: {h}"
        self.yenile()
        if hata:
            QMessageBox.warning(self, "Taşınmış fotoğraflar", hata)

    def ad_geri_al(self):
        if self._ad_uygun(list(self.son_ad), False):
            self.adlandir(list(self.son_ad.items()))

    def adlandir(self, plan):
        """Fotoğrafları ayar dosyalarıyla taşır; sonucu listeye, ana pencereye ve geri alma düğmesine işler."""
        self.nesil += 1  # süren tarama dursun, eski adlı sonucu da gelmesin
        self.kucuk.bosalt()
        # shortcut: arayüz iş bitene kadar bekler (5000 fotoğraf 7 saniye kadar); yarıda başka işlem araya girmesin
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            yeni, hata = arsiv.adlandir(plan)
        finally:
            QApplication.restoreOverrideCursor()
        if yeni:
            def cevir(d):
                return {yeni.get(y, y): v for y, v in d.items()}
            self.kunyeler, self.resimler, self.ogeler = cevir(self.kunyeler), cevir(self.resimler), cevir(self.ogeler)
            self.benzer = self.benzer and [(ayni, [yeni.get(y, y) for y in ys]) for ayni, ys in self.benzer]
            self.panel_yol = yeni.get(self.panel_yol, self.panel_yol)
            self.adlandirildi.emit(yeni)
        if not hata:
            self.son_ad = {} if plan == list(self.son_ad.items()) else {y: e for e, y in yeni.items()}
            self.ad_geri.setVisible(bool(self.son_ad))
            self.ad_geri.setText("Taşımayı geri al" if any(e.parent != y.parent for e, y in self.son_ad.items()) else "Adlandırmayı geri al")
        elif yeni:
            self.son_ad = {}
            self.ad_geri.hide()
        self._diz()
        self.yenile()
        if hata:
            QMessageBox.warning(self, "Adlar değiştirilemedi", ("Bazı adlar geri alınamadı.\n\n" if yeni or "döndürülemedi" in hata else "Hiçbir ad değişmedi.\n\n") + hata)

    def hideEvent(self, e):
        self.yazilani_kaydet()
        super().hideEvent(e)

    def kapat(self):
        self.kucuk.bosalt()
        self.nesil += 1
        self.dur = True
        self.tarayici.kapat()
        self.kucuk.kapat()
        self.bulucu.kapat()
