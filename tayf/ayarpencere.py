# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayarlar penceresi: solda bölümler ve arama, sağda kartlar. Her seçim hemen geçerli olur ve ayarlar.ini'ye yazılır."""
import io
import zipfile
from pathlib import Path, PurePosixPath

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QAbstractButton, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

import arkaplan
import dil
import dosya
import tema
from kisayol import Kisayollar
from menu import MODULLER
from muzikyardim import SesAyarlari, ses_ayari
from parcalar import kart, klasorde_goster

# (anahtar, ad, simge, açıklama, "Bu bölümü sıfırla"nın sildiği ayarlar)
BOLUMLER = (
    ("gorunum", "Görünüm ve Tema", "palet", "Renkler, yazıların boyu ve geçişler. Bütün modüllerde aynıdır.",
     ("tema", "vurgu", "modul_rengi", "notr_tuval", "notr_ton", "arayuz_boyutu", "animasyon", "menu_isigi")),
    ("genel", "Genel ve Dosyalar", "klasor", "Dil, Tayf'ın açılışı, ara kayıtlar ve klasörler.", ("dil", "baslangic", "yenilik_haber", "tepside", "simge_halkasi", "kurtarma_dk")),
    ("kisayol", "Kısayollar", "adimlar", "Menülerdeki komutların tuşları. Modülü seç, komuta tıkla, yeni tuşa bas.", ()),
    ("yapay", "Performans ve Yapay Zekâ", "otomatik", "Hepsi bu bilgisayarda çalışır, internete bir şey gönderilmez.", ("yapay_cekirdek",)),
    ("ses", "Ses (Korkut)", "nota", "Müzik modülünün ses çıkışı.", ("muzik/ses",)),
    ("yedek", "Eklentiler ve Yedekleme", "kaydet", "Eklediğin yazı tipleri, eklentiler ve ayarlarının yedeği.", ()))
MODEL_AD = {"isnet-general-use": "Arka plan silme ve konu seçme", "kisi": "Kişiyi seçme", "manzara": "Manzaradan seçme", "derinlik": "Uzaklığa göre seçme",
            "nesne": "Nesneyi silme", "buyut": "Netleştirip büyütme", "tikla-kodlayici": "Tıklayarak seçme", "tikla-cozucu": "Tıklayarak seçme (ikinci parça)"}
YEDEKSIZ = "kurtarma", "ornek", "eklenti_izin.json", "hata.log"  # eklenti izni başka bilgisayara taşınmaz, orada yeniden sorulur
DIL_DEGISTI = "Dil, Tayf yeniden açılınca değişir. The language changes when Tayf is reopened."
KALAN = "egitim_goruldu", "yenilik_goruldu", "ornek_sarki"  # sıfırlanınca eğitimler baştan önerilmesin


def _sade(s):
    """Aramada büyük küçük harf ve Türkçe harf farkı gözetilmez."""
    return s.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("ıçğöşüâ", "icgosua"))


def yedekle(veri, yol):
    """Ayarları, hazır ayarları, şablonları ve kendi eklediklerini tek dosyada toplar."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(veri.rglob("*")):
            y = f.relative_to(veri)
            if f.is_file() and y.parts[0] not in YEDEKSIZ and not (len(y.parts) == 1 and f.suffix in (".png", ".mp3")):  # stil resimleri açılışta yeniden yazılır
                z.write(f, y.as_posix())
    dosya.bayt_yaz(Path(yol), b.getvalue())


def geri_yukle(veri, yol):
    """Yedekteki dosyaları yerine koyar; Tayf yedeği değilse hiçbir şeye dokunmadan ValueError."""
    try:
        with zipfile.ZipFile(yol) as z:
            adlar = [a for a in z.namelist() if not a.endswith("/")]
            if "ayarlar.ini" not in adlar:
                raise ValueError("Bu dosya bir Tayf yedeği değil.")
            if any("\\" in a or ":" in a or a.startswith("/") or ".." in PurePosixPath(a).parts for a in adlar):
                raise ValueError("Bu yedeğin içinde beklenmeyen bir dosya yolu var.")
            icerik = {a: z.read(a) for a in adlar if PurePosixPath(a).parts[0] not in YEDEKSIZ}
    except zipfile.BadZipFile as e:
        raise ValueError("Bu dosya açılamadı; yedek bozuk olabilir.") from e
    for a, b in icerik.items():
        (veri / a).parent.mkdir(parents=True, exist_ok=True)
        dosya.bayt_yaz(veri / a, b)


class _Secenek(QAbstractButton):
    """Klavyeyle de seçilebilen, kendi çizilen seçenek."""

    def __init__(self, ad, boy):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(boy)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(ad)
        self.setText(ad)

    def _yazi(self, c, y):
        c.setPen(QColor(tema.VURGU if self.isChecked() else tema.YAZI if self.underMouse() or self.hasFocus() else tema.YAZI2))
        c.drawText(QRectF(0, y, self.width(), 18), Qt.AlignCenter, dil.c(self.text()))

    def enterEvent(self, _):
        self.update()

    leaveEvent = enterEvent


class TemaKarti(_Secenek):
    """Temanın küçük bir Tayf penceresi olarak görünüşü."""

    def __init__(self, ad, vurgu):
        super().__init__(tema.TEMALAR[ad]["ad"], QSize(101, 88))
        self.tema, self.vurgu = ad, vurgu

    def paintEvent(self, _):
        c, r = QPainter(self), tema.renkleri(self.tema, self.vurgu())
        c.setRenderHint(QPainter.Antialiasing)
        k = QRectF(3, 3, self.width() - 6, 62)
        yol = QPainterPath()
        yol.addRoundedRect(k, 7, 7)
        c.save()
        c.setClipPath(yol)
        c.fillRect(k, QColor(r["TUVAL"]))
        c.fillRect(QRectF(k.x(), k.y(), k.width(), 11), QColor(r["CUBUK"]))
        c.fillRect(QRectF(k.x(), k.y() + 11, 9, k.height()), QColor(r["CUBUK"]))
        c.fillRect(QRectF(k.right() - 32, k.y() + 11, 32, k.height()), QColor(r["PANEL"]))
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(r["VURGU"]))
        c.drawRoundedRect(QRectF(k.right() - 22, k.y() + 3, 18, 5), 2, 2)
        c.drawRect(QRectF(k.x(), k.y() + 16, 2, 7))
        c.setBrush(QColor(r["YAZI3"]))
        for i in range(3):
            c.drawEllipse(QPointF(k.x() + 5, k.y() + 19.5 + 9 * i), 1.6, 1.6)
        for i in range(2):
            c.setPen(QPen(QColor(r["KART_KENAR"]), 1))
            c.setBrush(QColor(r["KART"]))
            c.drawRoundedRect(QRectF(k.right() - 29, k.y() + 15 + 22 * i, 26, 19), 3, 3)
            c.setPen(Qt.NoPen)
            for j, renk in enumerate((r["YAZI"], r["YAZI3"])):
                c.setBrush(QColor(renk))
                c.drawRect(QRectF(k.right() - 26, k.y() + 19 + 22 * i + 6 * j, 14 + 5 * j, 2))
        c.restore()
        c.setBrush(Qt.NoBrush)
        kalem = 2 if self.isChecked() or self.hasFocus() else 1
        c.setPen(QPen(QColor(tema.VURGU if kalem == 2 else tema.KENAR), kalem))
        c.drawRoundedRect(k.adjusted(-1, -1, 1, 1), 8, 8)
        self._yazi(c, 69)


class VurguPulu(_Secenek):
    def __init__(self, ad):
        super().__init__(tema.VURGULAR[ad]["ad"], QSize(66, 52))
        self.vurgu = ad

    def paintEvent(self, _):
        c = QPainter(self)
        c.setRenderHint(QPainter.Antialiasing)
        o = QPointF(self.width() / 2, 16)
        c.setOpacity(1 if self.isEnabled() else 0.4)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(tema.renkleri(tema.AKTIF, self.vurgu)["VURGU"]))
        c.drawEllipse(o, 10, 10)
        if self.isChecked() or self.hasFocus():
            c.setBrush(Qt.NoBrush)
            c.setPen(QPen(QColor(tema.YAZI), 1.6))
            c.drawEllipse(o, 13.5, 13.5)
        self._yazi(c, 33)


class AyarPenceresi(QDialog):
    """P: ana pencere (uygulama.Pencere). uygula(): değişen ayarı bütün pencerelere uygular."""

    def __init__(self, P, ebeveyn, uygula, bolum="gorunum", modul=0):
        super().__init__(ebeveyn)
        self.P, self.ayar, self.uygula, self.modul = P, P.ayar, uygula, max(modul, 0)
        self.setWindowTitle("Ayarlar")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMinimumSize(700, 500)
        self.resize(820, 580)
        d = QHBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        sol = QWidget(objectName="ayarsol")
        sol.setAttribute(Qt.WA_StyledBackground)
        sol.setFixedWidth(224)
        k = QVBoxLayout(sol)
        k.setContentsMargins(10, 12, 10, 12)
        k.setSpacing(10)
        self.ara = QLineEdit(placeholderText="Ayarlarda ara")
        self.ara.setAccessibleName("Ayarlarda ara")
        self.ara.setToolTip("Ayarlarda ara (Ctrl+F)")
        self.ara.setClearButtonEnabled(True)
        self.ara.textChanged.connect(self._suz)
        self.liste = QListWidget()
        self.liste.setAccessibleName("Bölümler")
        self.liste.setIconSize(QSize(16, 16))
        self.sifirla_d = QPushButton(tema.simge("sola"), " Bu bölümü sıfırla")
        self.sifirla_d.clicked.connect(self._bolumu_sifirla)
        for o in (self.ara, self.liste, self.sifirla_d):
            k.addWidget(o)
        d.addWidget(sol)
        s = QVBoxLayout()
        s.setContentsMargins(0, 0, 0, 12)
        s.setSpacing(10)
        self.yigin = QStackedWidget()
        s.addWidget(self.yigin, 1)
        self.serit = QFrame(objectName="serithaber")
        h = QHBoxLayout(self.serit)
        h.setContentsMargins(12, 6, 6, 6)
        self.serit.yazi = QLabel(wordWrap=True)
        yeniden = QPushButton("Şimdi yeniden aç")
        yeniden.clicked.connect(self._yeniden_ac)
        h.addWidget(self.serit.yazi, 1)
        h.addWidget(yeniden)
        self.serit.hide()
        alt = QHBoxLayout()
        alt.setContentsMargins(20, 0, 20, 0)
        kapat = QPushButton("Kapat")
        kapat.setAutoDefault(False)
        kapat.clicked.connect(self.close)
        alt.addWidget(self.serit, 1)
        alt.addStretch(0)
        alt.addWidget(kapat, alignment=Qt.AlignRight)
        s.addLayout(alt)
        d.addLayout(s, 1)
        self.satirlar = [[] for _ in BOLUMLER]  # bölüm bölüm (satır, aranan yazısı)
        for i, (_, ad, simge, *_) in enumerate(BOLUMLER):
            self.liste.addItem(QListWidgetItem(tema.simge(simge), ad))
            self.yigin.addWidget(QWidget())
        for i in range(len(BOLUMLER)):
            self._sayfayi_kur(i)
        self.liste.currentRowChanged.connect(self._sayfa)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)  # Enter arama kutusunda bir düğmeye basmasın
        self.sec(bolum)

    def sec(self, bolum):
        self.liste.setCurrentRow([b[0] for b in BOLUMLER].index(bolum))

    def _sayfa(self, i):
        self.yigin.setCurrentIndex(i)
        self.sifirla_d.setVisible(bool(BOLUMLER[i][4]))
        if BOLUMLER[i][0] == "kisayol":
            self._kisayol_goster()
        elif BOLUMLER[i][0] == "ses":
            self._ses_goster()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_F and e.modifiers() == Qt.ControlModifier:
            self.ara.setFocus()
            self.ara.selectAll()
        elif e.key() == Qt.Key_Escape and self.ara.text():
            self.ara.clear()
        else:
            super().keyPressEvent(e)

    def _suz(self, metin):
        """Eşleşen satırları boyar, bölümlerin yanına sayısını yazar, ilk eşleşen bölümü açar."""
        sozler, ilk = _sade(metin).split(), None
        for i, L in enumerate(self.satirlar):
            n = 0
            for w, yazi in L:
                bulundu = bool(sozler) and all(x in yazi for x in sozler)
                n += bulundu
                if w.property("bulundu") != bulundu:
                    w.setProperty("bulundu", bulundu)
                    w.style().unpolish(w)
                    w.style().polish(w)
                if bulundu and ilk is None:
                    ilk = i, w
            o = self.liste.item(i)
            o.setText(BOLUMLER[i][1] + (f"  ({n})" if n else ""))
            o.setData(Qt.ForegroundRole, QColor(tema.KAPALI) if sozler and not n else None)
        if ilk:
            self.liste.setCurrentRow(ilk[0])
            kay = self.yigin.widget(ilk[0]).findChild(QScrollArea)
            if kay:
                kay.ensureWidgetVisible(ilk[1])

    # --- sayfalar ---

    def _sayfayi_kur(self, i):
        """Bölümün içini baştan kurar; sıfırlanınca da çağrılır."""
        anahtar, ad, _, aciklama, _ = BOLUMLER[i]
        self.satirlar[i], self.no = [], i
        w = QWidget()
        d = QVBoxLayout(w)
        d.setContentsMargins(20, 14, 20, 0)
        d.setSpacing(2)
        d.addWidget(QLabel(ad, objectName="sayfabaslik"))
        d.addWidget(QLabel(aciklama, objectName="aciklama", wordWrap=True))
        d.addSpacing(8)
        if anahtar == "kisayol":  # listesi kendi kayar
            self._kisayol_kur(d)
        else:
            kay, ic = QScrollArea(widgetResizable=True), QWidget()
            kay.setFrameShape(QFrame.NoFrame)
            kay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            k = QVBoxLayout(ic)
            k.setContentsMargins(0, 0, 4, 0)
            k.setSpacing(8)
            getattr(self, f"_{anahtar}_kur")(k)
            k.addStretch(1)
            kay.setWidget(ic)
            d.addWidget(kay, 1)
        eski = self.yigin.widget(i)
        secili = self.yigin.currentIndex()
        self.yigin.insertWidget(i, w)
        self.yigin.removeWidget(eski)
        eski.deleteLater()
        self.yigin.setCurrentIndex(secili)

    def _kart(self, d, baslik):
        k = kart(d, baslik)
        k.setContentsMargins(10, 10, 10, 10)
        return k

    def _satir(self, d, ad, aciklama="", *sagda, ara=""):
        """Solda adı ve açıklaması, sağda denetimi. ara: aramada bulunması için ek sözcükler."""
        w = QWidget(objectName="satir")
        w.setAttribute(Qt.WA_StyledBackground)
        s = QHBoxLayout(w)
        s.setContentsMargins(6, 4, 6, 4)
        s.setSpacing(12)
        y = QVBoxLayout()
        y.setSpacing(1)
        if isinstance(ad, QWidget):
            y.addWidget(ad)
            ad = ad.text()
        else:
            y.addWidget(QLabel(ad))
        if aciklama:
            y.addWidget(QLabel(aciklama, objectName="aciklama", wordWrap=True))
        s.addLayout(y, 1)
        for o in sagda:
            if not o.accessibleName():
                o.setAccessibleName(ad)
            s.addWidget(o, alignment=Qt.AlignVCenter)
        d.addWidget(w)
        self.satirlar[self.no].append((w, _sade(" ".join(map(dil.ikisi, (ad, aciklama, ara))))))
        return w

    def _yaz(self, anahtar, deger):
        self.ayar.setValue(anahtar, deger)
        self.uygula()

    def _secim(self, anahtar, secenekler, ilk, tur=str):
        """Ayara bağlı açılır liste; secenekler: (yazı, değer)."""
        o = QComboBox()
        o.setMinimumWidth(190)
        for ad, v in secenekler:
            o.addItem(ad, v)
        o.setCurrentIndex(max(0, o.findData(self.ayar.value(anahtar, ilk, tur))))
        o.activated.connect(lambda _: self._yaz(anahtar, o.currentData()))
        return o

    def _onay(self, anahtar, ad, ilk):
        o = QCheckBox(ad)
        o.setChecked(self.ayar.value(anahtar, ilk, bool))
        o.toggled.connect(lambda v: self._yaz(anahtar, v))
        return o

    def _dugme(self, ad, islev, simge=None):
        b = QPushButton(ad)
        if simge:
            b.setText(f" {ad}")
            b.setIcon(tema.simge(simge))
        b.setAutoDefault(False)
        b.clicked.connect(lambda _: islev())
        return b

    def _gorunum_kur(self, d):
        k = self._kart(d, "Tema")
        s, self.tema_grup = QGridLayout(), QButtonGroup(self)
        s.setSpacing(4)
        for i, ad in enumerate(tema.TEMALAR):
            b = TemaKarti(ad, lambda: tema.AKTIF_VURGU)
            b.setChecked(ad == tema.AKTIF)
            b.clicked.connect(lambda _, ad=ad: self._tema_sec(ad))
            self.tema_grup.addButton(b)
            s.addWidget(b, 0, i)
        w = QWidget(objectName="satir")
        w.setLayout(s)
        s.setContentsMargins(0, 0, 0, 0)
        k.addWidget(w)
        self.satirlar[self.no].append((w, _sade(dil.ikisi("tema renk koyu açık gece gündüz") + " " + " ".join(dil.ikisi(t["ad"]) for t in tema.TEMALAR.values()))))

        k = self._kart(d, "Vurgu rengi")
        s, self.vurgu_grup = QHBoxLayout(), QButtonGroup(self)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(4)
        modul_rengi = self._onay("modul_rengi", "Modül rengine uy", False)
        for ad in tema.SABIT_VURGULAR:
            b = VurguPulu(ad)
            b.setChecked(ad == self.ayar.value("vurgu", "amber"))
            b.setEnabled(not modul_rengi.isChecked())
            b.clicked.connect(lambda _, ad=ad: self._yaz("vurgu", ad))
            modul_rengi.toggled.connect(lambda v, b=b: b.setEnabled(not v))
            self.vurgu_grup.addButton(b)
            s.addWidget(b)
        s.addStretch(1)
        w = QWidget(objectName="satir")
        w.setLayout(s)
        k.addWidget(w)
        self.satirlar[self.no].append((w, _sade(dil.ikisi("vurgu rengi") + " " + " ".join(dil.ikisi(tema.VURGULAR[v]["ad"]) for v in tema.SABIT_VURGULAR))))
        self._satir(k, modul_rengi, "Görsel amber, Çizim zümrüt, Yazı taş, Ses turkuaz olur.")

        k = self._kart(d, "Fotoğrafın arkası")
        notr = self._onay("notr_tuval", "Fotoğraf tuvalini her zaman nötr gri tut", True)
        ton = self._secim("notr_ton", (("Koyu gri", 0), ("Orta gri (%18)", 1)), 0, int)
        ton.setEnabled(notr.isChecked())
        notr.toggled.connect(ton.setEnabled)
        self._satir(k, notr, "Ayzıt ve Ülgen'de. Renkli ya da parlak zemin fotoğrafın renklerini olduğundan farklı gösterir.", ton, ara="tuval zemin")

        k = self._kart(d, "Boyut ve hareket")
        boylar, simdiki = self.P.arayuz_boylari()
        boyut = QComboBox()
        boyut.setMinimumWidth(190)
        for y in boylar:
            boyut.addItem(f"%{y}", y)
        boyut.setCurrentIndex(boyut.findData(simdiki))
        boyut.activated.connect(lambda _: (self.ayar.setValue("arayuz_boyutu", boyut.currentData()), self._yeniden_goster("Arayüz boyutu Tayf yeniden açılınca değişir.")))
        self._satir(k, "Arayüz boyutu", "Yazılar ve düğmeler. Windows'un ekran ölçeğine eklenir.", boyut, ara="ölçek yazı büyük küçük")
        self._satir(k, "Geçiş animasyonları", "Pencere, panel, menü ve düğme geçişleri; yumuşak yakınlaştırma ve kaydırma.", self._secim("animasyon", (("Windows'a uy", ""), ("Açık", "acik"), ("Kapalı", "kapali")), ""), ara="hareket")
        self._satir(k, self._onay("menu_isigi", "Ana menüde akan ışık", True), "Yalnız ana menü ekrandayken çalışır. Geçiş animasyonları kapalıysa kıpırdamadan durur.", ara="shader hareket arka plan")

    def _tema_sec(self, ad):
        self.ayar.setValue("tema_acik" if not tema.TEMALAR[ad]["koyu"] else "tema_koyu", ad)  # ana menüdeki geçiş düğmesi buna döner
        self._yaz("tema", ad)
        next(b for b in self.tema_grup.buttons() if b.tema == ad).setChecked(True)

    def _genel_kur(self, d):
        k = self._kart(d, "Dil")
        secili = self._secim("dil", (("Windows'a uy", ""), ("Türkçe", "tr"), ("English", "en")), "")
        secili.activated.connect(lambda _: self._yeniden_goster(DIL_DEGISTI))
        self._satir(k, "Arayüz dili (Language)", "Menüler, düğmeler, dersler ve hazır yazılar. Projelerin ve fotoğrafların etkilenmez.", secili, ara="dil language türkçe ingilizce english")
        k = self._kart(d, "Açılış")
        self._satir(k, "Tayf açılınca", "", self._secim("baslangic", (("Ana menüyü göster", "menu"), ("Son modülle başla", "son")), "menu"), ara="başlangıç")
        self._satir(k, self._onay("yenilik_haber", "Yeni sürümde yenilikler turunu haber ver", True))
        k = self._kart(d, "Masaüstü")
        self._satir(k, self._onay("simge_halkasi", "Masaüstündeki Tayf simgesinde modül halkası (deneysel)", False),
                    "Simgeye Ctrl + sağ tıkla: modüller imlecin çevresinde açılır, Tayf seçtiğinle başlar. Bunun için küçük bir parça Windows'la birlikte başlar ve arkada bekler.", ara="radial menü kısayol açılış başlangıç ctrl")
        k = self._kart(d, "Kapanış")
        self._satir(k, self._onay("tepside", "Kapatınca saatin yanında bekle", False),
                    "Ana menü kapatılınca Tayf arkada durur, simgesine tıklayınca hemen açılır; beklerken bellek kullanır. Tamamen kapatmak için simgeye sağ tıkla, Çık'ı seç.", ara="tepsi tray arka plan simge")
        k = self._kart(d, "Ara kayıt")
        self._satir(k, "Kaydedilmemiş işi sakla", "Tayf beklenmedik kapanırsa işin sonraki açılışta geri gelir. Ayzıt'ta gerekmez, ayarlar kendiliğinden kaydedilir.",
                    self._secim("kurtarma_dk", (("Dakikada bir", 1), ("3 dakikada bir", 3), ("5 dakikada bir", 5), ("Kapalı", 0)), 1, int), ara="otomatik kurtarma yedek çökme")
        k = self._kart(d, "Klasörler")
        self._satir(k, "Tayf'ın klasörü", str(self.P.veri()), self._dugme("Aç", lambda: klasorde_goster(self.P.veri() / "ayarlar.ini"), "klasor"), ara="veri dosya yeri")
        temizle = self._dugme("Temizle", lambda: (self.P.son_klasorleri_temizle(), temizle.setEnabled(False)))
        temizle.setEnabled(bool(self.P._son_klasorler() or self.P.son_acilanlar()))
        self._satir(k, "Son açılan klasörler ve dosyalar", "Yalnız listeyi siler, dosyalara dokunmaz.", temizle, ara="geçmiş")

    def _kisayol_kur(self, d):
        s = QHBoxLayout()
        self.k_modul, self.k_liste = QComboBox(), None
        self.k_modul.setAccessibleName("Modül")
        for ad, simge, *_ in MODULLER:
            self.k_modul.addItem(tema.simge(simge), ad)
        self.k_modul.setCurrentIndex(self.modul)
        self.k_modul.activated.connect(lambda _: self._kisayol_goster())
        s.addWidget(QLabel("Modül", objectName="ad"))
        s.addWidget(self.k_modul, 1)
        d.addLayout(s)
        d.addSpacing(8)
        self.k_yer = QVBoxLayout()
        d.addLayout(self.k_yer, 1)
        self.satirlar[self.no].append((self.k_modul, _sade(dil.ikisi("kısayol tuş klavye komut"))))

    def _kisayol_goster(self):
        """Açılmamış modülün menüleri de görünsün diye penceresi arkada kurulur."""
        i = self.k_modul.currentIndex()
        p = self.P if i == 0 else self.P._modul(i)
        if self.k_liste:
            if self.k_liste.P is p:
                return
            self.k_yer.removeWidget(self.k_liste)
            self.k_liste.deleteLater()
        self.k_liste = Kisayollar(p)
        self.k_yer.addWidget(self.k_liste)
        for b in self.k_liste.findChildren(QPushButton):
            b.setAutoDefault(False)

    def _yapay_kur(self, d):
        k = self._kart(d, "Yapay zekâ araçları")
        self._satir(k, "İşlemci kullanımı", "Yarısı seçilince arka plan silme gibi işler daha uzun sürer, bilgisayar rahat kalır.",
                    self._secim("yapay_cekirdek", (("Hepsi", 0), ("Yarısı", 1)), 0, int), ara="performans hız çekirdek")
        yol = arkaplan.MODEL.parent
        for m, ad in MODEL_AD.items():
            f = yol / f"{m}.onnx"
            o = QLabel(f"{f.stat().st_size / 1e6:.0f} MB" if f.exists() else "Yok", objectName="ad")
            self._satir(k, ad, "", o, ara="model")
        k = self._kart(d, "Dışarıdan bağlanan yapay zekâ")
        o = QCheckBox("Yapay zekâ bu pencerede çalışabilsin")
        o.setChecked(self.P.e_yapay.isChecked())
        o.clicked.connect(lambda _: (self.P.e_yapay.trigger(), o.setChecked(self.P.e_yapay.isChecked())))
        self._satir(k, o, "Açıkken bağladığın yapay zekâ uygulaması ekrandaki işini görür ve düzenler. Tayf kapanınca izin de kapanır.", ara="mcp izin")

    def _ses_kur(self, d):
        self.ses_kart, self.ses = self._kart(d, "Ses çıkışı"), None
        self.satirlar[self.no].append((self.ses_kart.parentWidget(), _sade(dil.ikisi("ses çıkışı hoparlör kulaklık gecikme tampon çıtırtı"))))

    def _ses_goster(self):
        """Ses aygıtları bölüm açılınca aranır; pencerenin açılışını bekletmesin."""
        if self.ses:
            return

        class Ses:  # Korkut açık değilse yalnız dosyaya yazılır
            ses_ayari = staticmethod(lambda yeni=None: self.P.muzik.ses_ayari(yeni) if self.P.muzik else ses_ayari(self.P._ini, yeni))
        self.ses = SesAyarlari(Ses)
        self.ses.setObjectName("bosluk")
        self.ses_kart.addWidget(self.ses)

    def _yedek_kur(self, d):
        veri = self.P.veri()
        k = self._kart(d, "Yazı tipleri ve eklentiler")
        n = len(list(tema.yazi_tipi_klasoru(veri).glob("*.[to]tf")))
        self._satir(k, "Yazı tipi", f"Eklediğin {n} yazı tipi var." if n else "Eklediğin yazı tipi bütün modüllerde çıkar.", self._dugme("Ekle...", self._yazi_tipi, "yeni"), ara="font")
        self._satir(k, "Eklentiler", "Ülgen'de Araçlar menüsünden çalışan Python süzgeçleri. Yalnız güvendiğin dosyaları koy; bilgisayarında kod çalıştırırlar.",
                    self._dugme("Klasörü aç", lambda: self._klasor_ac("eklenti"), "klasor"), ara="python")
        self._satir(k, "Renk tabloları (LUT)", "Ayzıt'a eklediğin .cube dosyaları.", self._dugme("Klasörü aç", lambda: self._klasor_ac("lut"), "klasor"))
        k = self._kart(d, "Yedek")
        self._satir(k, "Ayarları yedekle", "Tercihlerin, kısayolların, hazır ayarların, şablonların ve eklediklerin tek dosyada. Fotoğrafların ve projelerin girmez.",
                    self._dugme("Yedekle...", self._yedekle, "kaydet"), ara="dışa aktar zip")
        self._satir(k, "Yedekten geri yükle", "Şimdiki ayarların yerine yedektekiler geçer.", self._dugme("Seç...", self._geri_yukle, "klasor"), ara="içe aktar")
        k = self._kart(d, "Sıfırlama")
        self._satir(k, "Bütün ayarları ilk hâline getir", "Yalnız Tayf'ın tercihleri sıfırlanır. Fotoğrafların, projelerin, hazır ayarların ve şablonların silinmez.",
                    self._dugme("Sıfırla...", self._hepsini_sifirla), ara="fabrika")

    # --- işler ---

    def _klasor_ac(self, ad):
        d = self.P.veri() / ad
        d.mkdir(parents=True, exist_ok=True)
        klasorde_goster(d)

    def _dene(self, baslik, islev):
        try:
            islev()
            return True
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, baslik, str(e))
            return False

    def _yazi_tipi(self):
        yollar, _ = QFileDialog.getOpenFileNames(self, "Yazı tipi ekle", "", "Yazı tipi (*.ttf *.otf)")
        for y in yollar:
            self._dene("Yazı tipi eklenemedi", lambda y=y: tema.yazi_tipi_ekle(y, self.P.veri()))
        if yollar:
            self._sayfayi_kur(self.liste.currentRow())

    def _yedekle(self):
        yol, _ = QFileDialog.getSaveFileName(self, "Ayarları yedekle", str(dosya.bos_ad(Path.home() / "Tayf yedeği.zip")), "Tayf yedeği (*.zip)")
        if yol:
            self.ayar.sync()
            if self._dene("Yedeklenemedi", lambda: yedekle(self.P.veri(), yol)):
                QMessageBox.information(self, "Yedeklendi", f"Yedek hazır:\n{yol}")

    def _geri_yukle(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Yedekten geri yükle", str(Path.home()), "Tayf yedeği (*.zip)")
        if yol and self._sor("Yedekten geri yükle", "Şimdiki ayarların, aynı adlı hazır ayarların ve şablonların yerine yedektekiler geçecek.", "Geri yükle") \
                and self._dene("Geri yüklenemedi", lambda: geri_yukle(self.P.veri(), yol)):
            self.ayar.sync()
            self._yenile()
            self._yeniden_goster("Geri gelen ayarların bir kısmı Tayf yeniden açılınca geçerli olur.")

    def _sor(self, baslik, metin, evet):
        k = QMessageBox(QMessageBox.Question, baslik, metin, parent=self)
        e = k.addButton(evet, QMessageBox.AcceptRole)
        k.setDefaultButton(k.addButton("Vazgeç", QMessageBox.RejectRole))
        k.exec_()
        return k.clickedButton() is e

    def _hepsini_sifirla(self):
        if not self._sor("Bütün ayarları sıfırla", "Tema, kısayollar, ses çıkışı ve bütün öbür tercihler ilk hâline dönecek.\nFotoğrafların, projelerin ve hazır ayarların silinmez.", "Sıfırla"):
            return
        for a in self.ayar.allKeys():
            if not a.startswith(KALAN):
                self.ayar.remove(a)
        for p in self.P._moduller():
            if p:
                p.kisayollari_sifirla()
        if self.P.muzik:
            self.P.muzik.ses_ayari(ses_ayari(self.P._ini))
        self._yenile()
        self._yeniden_goster("Arayüz boyutu ve dil Tayf yeniden açılınca ilk hâline döner.")

    def _bolumu_sifirla(self):
        i = self.liste.currentRow()
        boyut, eski_dil = self.ayar.value("arayuz_boyutu"), self.ayar.value("dil", "")
        for a in BOLUMLER[i][4]:
            self.ayar.remove(a)
        if BOLUMLER[i][0] == "ses" and self.P.muzik:
            self.P.muzik.ses_ayari(ses_ayari(self.P._ini))
        self.uygula()
        self._sayfayi_kur(i)
        self._sayfa(i)
        if boyut is not None and BOLUMLER[i][0] == "gorunum":
            self._yeniden_goster("Arayüz boyutu Tayf yeniden açılınca değişir.")
        if eski_dil and "dil" in BOLUMLER[i][4]:
            self._yeniden_goster(DIL_DEGISTI)

    def _yenile(self):
        self.uygula()
        for i in range(len(BOLUMLER)):
            self._sayfayi_kur(i)
        self._sayfa(self.liste.currentRow())

    def _yeniden_goster(self, metin):
        self.serit.yazi.setText(metin)
        self.serit.show()

    def _yeniden_ac(self):
        P = self.P
        self.close()
        P.yeniden_ac()
