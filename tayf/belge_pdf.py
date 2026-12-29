# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""PDF bölümü: hazır PDF'i açıp sayfalarını, yazılarını ve görsellerini düzenleme. Motoru pdf.py'dedir."""
import json
import math
from collections import OrderedDict
from pathlib import Path

from PyQt5.QtCore import QBuffer, QEvent, QItemSelectionModel, QMimeData, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QPolygonF, QTransform
from PyQt5.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QAbstractSpinBox, QAction, QActionGroup, QApplication, QCheckBox, QColorDialog,
                             QCompleter,
                             QComboBox, QDialog, QDialogButtonBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFontComboBox, QFormLayout, QHBoxLayout,
                             QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
                             QScrollArea, QSizePolicy, QSpinBox, QToolBar, QToolButton, QVBoxLayout, QWidget)

import dil
import dosya
import gecis
import pdf
import pdfparola
import tema
from katman import Studyo, resim_oku
from onizle import Onizleme
from parcalar import VURGU, AnaPencere, Isci, KartCizer, Kaydirici, SimgeEtiketi, YerliMenu, aralik_oku, bos_karti_gizle, kart

ARACLAR = [("tasi", "Seç ve taşı", "V", "Eklediğin öğeye tıkla: sürükle, köşesinden büyüt, üstteki yuvarlaktan döndür."),
           ("duzenle", "Yazıyı ve resmi değiştir", "D", "PDF'in kendi yazısına ya da resmine tıkla; düzenlenebilir hâle gelir."),
           ("yazi", "Yazı ekle", "T", "Yazının geleceği yere tıkla."),
           ("metin", "Metin seç", "M", "Yazının üstünde sürükle: kopyala, vurgula ya da altını çiz."),
           ("vurgu", "Vurgu", "H", "Yazının üstünde sürükle. Taranmış sayfada dikdörtgen çizer."),
           ("alti", "Altını çiz", "U", "Yazının üstünde sürükle."),
           ("ustu", "Üstünü çiz", "S", "Yazının üstünde sürükle."),
           ("kalem", "Kalem", "P", "Sayfaya serbest çiz."),
           ("cizgi", "Çizgi", "L", "Sürükle; Shift düz tutar."),
           ("ok", "Ok", "A", "Sürükle; ok bıraktığın yere bakar."),
           ("dikdortgen", "Dikdörtgen", "R", "Sürükle; Shift kare yapar."),
           ("elips", "Elips", "E", "Sürükle; Shift daire yapar."),
           ("karart", "Karartma", "K", "Gizlenecek yeri sürükleyerek kapat. Kaydedince altındaki yazı dosyadan da silinir; o sayfa resme dönüşür.")]
SIMGE = {"tasi": "tasi", "duzenle": "metin_duzenle", "metin": "metin_sec", "dikdortgen": "kutu", "elips": "daire"}
GRUPLAR = (("vurgu", "alti", "ustu"), ("kalem", "cizgi", "ok", "dikdortgen", "elips"))
AD = {k: ad for k, ad, *_ in ARACLAR} | {"yazi": "Yazı", "resim": "Resim", "alti": "Altı çizili", "ustu": "Üstü çizili"}
STIL = {"yazi": {"font": "Arial", "punto": 14.0, "kalin": False, "italik": False, "renk": "#1a1a1a", "hiza": "sol", "genis": 0.0},
        "vurgu": {"renk": "#ffe14d"}, "alti": {"renk": "#e5484d"}, "ustu": {"renk": "#e5484d"}, "kalem": {"renk": "#1d4ed8", "kalinlik": 2.0},
        "cizgi": {"renk": "#e5484d", "kalinlik": 2.0}, "ok": {"renk": "#e5484d", "kalinlik": 2.0},
        "dikdortgen": {"renk": "#e5484d", "kalinlik": 2.0, "dolgu": None}, "elips": {"renk": "#e5484d", "kalinlik": 2.0, "dolgu": None}, "karart": {}}
GENIS_PAY = 10  # yazının sağ tutamacının kutudan uzaklığı, ekran pikseli
ARA, KENAR = 18, 24  # sayfalar arası ve çevresi, ekran pikseli
RESIM_TURU = " ".join("*" + u for u in sorted(dosya.UZANTILAR))
GONDER_DPI = 200


def dik_koy(s, e, orta):
    """Öğeyi, sayfa döndürülmüş olsa da düz okunacak biçimde koyar. orta: sayfanın göründüğü hâlindeki yer."""
    q = pdf.donus(s).inverted()[0].map(orta)
    return {**e, "x": q.x() - e["en"] / 2, "y": q.y() - e["boy"] / 2, "aci": (e["aci"] - s.aci) % 360}


def cizgiden(tur, a, b, **d):
    en, boy = max(abs(a.x() - b.x()), 0.01), max(abs(a.y() - b.y()), 0.01)
    x, y = min(a.x(), b.x()), min(a.y(), b.y())
    return pdf.ek(tur, x, y, en, boy, noktalar=tuple(((q.x() - x) / en, (q.y() - y) / boy) for q in (a, b)), **d)


def _dondur(v, aci):
    return QTransform().rotate(aci).map(v)


# ---------- görünüm ----------

class Gorunum(QAbstractScrollArea):
    """Sayfalar alt alta durur. Öğeler sayfa ölçüsünde (punto) tutulur, burada yalnız gösterilir ve sürüklenir."""
    degisti = pyqtSignal(object, object)  # yeni sayfalar; art arda gelince tek adım sayılacak anahtar ya da None
    secildi = pyqtSignal()
    sayfa_gecti = pyqtSignal(int)
    yazi_eklendi = pyqtSignal()
    olcek_degisti = pyqtSignal()
    mesaj = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setFrameShape(QAbstractScrollArea.NoFrame)
        self.tekerlek = gecis.Akici(self, lambda adim, yer: self.yakinlas(self.olcek * 1.15 ** adim, yer))
        self.setFocusPolicy(Qt.StrongFocus)
        self.viewport().setMouseTracking(True)
        self.viewport().setAcceptDrops(False)
        self.verticalScrollBar().setSingleStep(40)
        self.horizontalScrollBar().setSingleStep(40)
        self.sayfalar, self.yerler = (), []
        self.arac, self.stil = "tasi", {k: dict(v) for k, v in STIL.items()}
        self.secili = None       # (sayfa, öğe)
        self.metin = None        # (sayfa, metin, kutular)
        self.bulunan, self.bulunan_no = [], 0  # arama sonuçları
        self.olcek, self.sigdir = 1.0, "en"
        self.yer = 0             # ekranda en çok görünen sayfa
        self.tut = self.uzerinde = None
        self.resimler = OrderedDict()  # (kaynak, no, (silinen, form), ölçek) -> görüntü; hata olursa None
        self.isci = Isci(self, False)
        self.isci.bitti.connect(self._resim_geldi)
        self.isci.hata.connect(lambda k, m: self._resim_geldi(k, None))
        self.istenen = []
        self.alan_kutu, self.alan_yeri = None, None  # açık form yazı kutusu; (sayfa, alan)

    # --- yerleşim ---

    def yaz(self, sayfalar):
        """Yeni hâli gösterir; kaydırma yeri korunur."""
        if self.alan_kutu and self.sayfalar != tuple(sayfalar):
            self.alan_bitir(False)
        self.sayfalar = tuple(sayfalar)
        if self.secili and not (self.secili[0] < len(sayfalar) and self.secili[1] < len(sayfalar[self.secili[0]].ekler)):
            self.sec(None)
        self.metin = self.uzerinde = None
        i, v = self.yer, self.verticalScrollBar()
        oran = (v.value() - self.yerler[i].y()) / self.yerler[i].height() if i < len(self.yerler) else 0
        self._yerles()
        if i < len(self.yerler):  # bir sayfanın boyu değişince bakılan sayfa kaymasın
            v.setValue(round(self.yerler[i].y() + oran * self.yerler[i].height()))

    def _sigan(self):
        if not self.sayfalar:
            return 1.0
        en, boy = pdf.donuk_boyut(self.sayfalar[min(self.yer, len(self.sayfalar) - 1)])
        genis = max(pdf.donuk_boyut(s)[0] for s in self.sayfalar)
        W, H = self.width() - 2 * KENAR - 8, self.height() - 2 * KENAR
        return min(5, max(0.1, min(W / en, H / boy) if self.sigdir == "sayfa" else min(W / genis, 96 / 72 * 1.5)))

    def _yerles(self):
        self.alan_bitir()
        if self.sigdir:
            self.olcek = self._sigan()
        boylar = [QSize(*(round(x * self.olcek) for x in pdf.donuk_boyut(s))) for s in self.sayfalar]
        W = max([self.viewport().width(), *(b.width() + 2 * KENAR for b in boylar)])
        y, self.yerler = KENAR, []
        for b in boylar:
            self.yerler.append(QRectF((W - b.width()) // 2, y, b.width(), b.height()))
            y += b.height() + ARA
        for c, tam, gorunen in ((self.horizontalScrollBar(), W, self.viewport().width()), (self.verticalScrollBar(), y - ARA + KENAR, self.viewport().height())):
            c.setPageStep(gorunen)
            c.setRange(0, max(0, tam - gorunen))
        self._yer_bul()
        self.viewport().update()
        self.olcek_degisti.emit()

    def resizeEvent(self, e):
        """Bakılan yer, pencere ya da paneller değişince de ekranın ortasında kalır."""
        super().resizeEvent(e)
        i, yatay, dikey, eski = self.yer, self.horizontalScrollBar(), self.verticalScrollBar(), e.oldSize()
        if not (i < len(self.yerler) and eski.isValid()):
            self._yerles()
            return
        r = self.yerler[i]
        x, y = (yatay.value() + eski.width() / 2 - r.x()) / r.width(), (dikey.value() - r.y()) / r.height()
        self._yerles()
        r = self.yerler[i]
        yatay.setValue(round(r.x() + x * r.width() - self.viewport().width() / 2))
        dikey.setValue(round(r.y() + y * r.height()))

    def scrollContentsBy(self, dx, dy):
        if self.alan_kutu:
            self.alan_kutu.move(self.alan_kutu.x() + dx, self.alan_kutu.y() + dy)
        self.viewport().update()
        self._yer_bul()

    def _yer_bul(self):
        v = self._pencere()
        yer = max(range(len(self.yerler)), key=lambda i: self.yerler[i].intersected(v).height(), default=0)
        if yer != self.yer:
            self.yer = yer
            self.sayfa_gecti.emit(yer)

    def _pencere(self):
        return QRectF(self.horizontalScrollBar().value(), self.verticalScrollBar().value(), self.viewport().width(), self.viewport().height())

    def yakinlas(self, olcek, nokta=None):
        """olcek: 1 punto kaç ekran pikseli; "en" ya da "sayfa" pencereye sığdırır. nokta: yerinde kalacak ekran noktası."""
        self.tekerlek.kes()
        if isinstance(olcek, str):
            self.sigdir = olcek
            i = self.yer
            self._yerles()
            if olcek == "sayfa":
                self.git(i)
            return
        nokta = nokta or QPointF(self.viewport().rect().center())
        i, q = self.sayfada(nokta)
        self.sigdir, self.olcek = None, min(8, max(0.1, olcek))
        self._yerles()
        if i is not None:
            f = self.donusum(i).map(q) - nokta
            self.horizontalScrollBar().setValue(round(self.horizontalScrollBar().value() + f.x()))
            self.verticalScrollBar().setValue(round(self.verticalScrollBar().value() + f.y()))

    def git(self, i, kutu=None):
        if not 0 <= i < len(self.yerler):
            return
        if kutu is None:
            self.verticalScrollBar().setValue(round(self.yerler[i].y() - KENAR / 2))
        else:
            r = self.donusum(i).mapRect(kutu)
            if not QRectF(self.viewport().rect()).adjusted(40, 40, -40, -40).contains(r):
                self.verticalScrollBar().setValue(round(self.verticalScrollBar().value() + r.center().y() - self.viewport().height() / 3))
                self.horizontalScrollBar().setValue(round(self.horizontalScrollBar().value() + r.center().x() - self.viewport().width() / 2))

    def donusum(self, i):
        """i. sayfanın kendi ölçüsünden ekrana."""
        r, s = self.yerler[i], self.sayfalar[i]
        w, h = pdf.donuk_boyut(s)
        return pdf.donus(s) * QTransform().scale(r.width() / w, r.height() / h) * QTransform().translate(
            r.x() - self.horizontalScrollBar().value(), r.y() - self.verticalScrollBar().value())

    def sayfada(self, pos):
        """Ekran noktasının (sayfa sırası, sayfadaki yeri); boşluktaysa en yakın sayfa."""
        if not self.yerler:
            return None, None
        q = pos + self._pencere().topLeft()
        i = min(range(len(self.yerler)), key=lambda i: max(self.yerler[i].top() - q.y(), q.y() - self.yerler[i].bottom(), 0))
        return i, self.donusum(i).inverted()[0].map(pos)

    # --- sayfa resimleri ---

    def _anahtar(self, s):
        o = min(self.olcek * self.devicePixelRatioF(), math.sqrt(16e6 / (s.en * s.boy)))
        return s.kaynak, s.no, (s.silinen, s.form), round(o, 3)

    def _resim(self, s):
        """Hazırsa sayfanın resmi, değilse eldeki en yakın ölçek; eksik olan istenir."""
        k = self._anahtar(s)
        if k in self.resimler:
            self.resimler.move_to_end(k)
            return self.resimler[k]
        self.istenen.append(k)
        yakin = [(c == k[2], n, im) for n, ((a, b, c, _), im) in enumerate(self.resimler.items()) if a is k[0] and b == k[1] and im]
        return max(yakin, key=lambda y: y[:2])[2] if yakin else None

    def _iste(self):
        eksik, self.istenen = self.istenen, []
        if eksik:
            self.isci.bosalt()
            for k in eksik:
                self.isci.ekle(k, lambda k=k: k[0].resim(k[1], k[3], *k[2]) if k not in self.resimler else self.resimler[k])

    def _resim_geldi(self, k, im):
        self.resimler[k] = im
        toplam = 0
        for eski, r in reversed(list(self.resimler.items())):
            toplam += r.sizeInBytes() if r else 0
            if toplam > 300e6 and eski != k:
                del self.resimler[eski]
        self.viewport().update()

    def bosalt(self):
        self.isci.bosalt()
        self.resimler.clear()
        self.bulunan, self.metin, self.secili = [], None, None
        self.yaz(())

    # --- çizim ---

    def paintEvent(self, _):
        c = QPainter(self.viewport())
        c.fillRect(self.viewport().rect(), QColor(tema.TUVAL))
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        v = QRectF(self.viewport().rect())
        for i, s in enumerate(self.sayfalar):
            T = self.donusum(i)
            r = T.mapRect(QRectF(0, 0, s.en, s.boy))
            if not r.intersects(v):
                continue
            c.fillRect(r.adjusted(-1, -1, 1, 1), QColor("#0d0d0d"))
            c.fillRect(r, Qt.white)
            c.save()
            c.setClipRect(r)
            c.setTransform(T, True)
            if s.kaynak:
                im = self._resim(s)
                if im:
                    c.drawImage(QRectF(0, 0, s.en, s.boy), im)
                if s.kaynak.formlu and self.arac == "tasi":  # doldurulabilecek yerler belli olsun
                    for a in s.kaynak.alanlar(s.no):
                        c.fillRect(a["kutu"], QColor(74, 144, 217, 38))
            pdf.ekleri_ciz(c, s.ekler)
            c.restore()
            if self.tut and self.tut.get("yeni") and self.tut["i"] == i:
                c.save()
                c.setTransform(T, True)
                pdf.ekleri_ciz(c, [self.tut["yeni"]])
                c.restore()
            c.setPen(Qt.NoPen)
            for n, (j, kutular) in enumerate(self.bulunan):
                if i == j:
                    c.setBrush(QColor(232, 163, 61, 150 if n == self.bulunan_no else 70))
                    for k in kutular:
                        c.drawRect(T.mapRect(k))
            if self.metin and self.metin[0] == i:
                c.setBrush(QColor(74, 144, 217, 90))
                for k in self.metin[2]:
                    c.drawRect(T.mapRect(k))
            if self.uzerinde and self.uzerinde[0] == i:
                c.setPen(QPen(VURGU, 1.5))
                c.setBrush(QColor(232, 163, 61, 30))
                c.drawRect(T.mapRect(self.uzerinde[2]).adjusted(-2, -2, 2, 2))
        self._secimi_ciz(c)
        c.end()
        self._iste()

    def _tutamaclar(self):
        """Seçili öğenin ekrandaki köşeleri ve tutamaçları."""
        if not self.secili:
            return [], {}
        i, j = self.secili
        e = self.sayfalar[i].ekler[j]
        T = pdf.ek_donusumu(e) * self.donusum(i)
        w, h = e["en"], e["boy"]
        kose = [T.map(QPointF(*q)) for q in ((0, 0), (w, 0), (w, h), (0, h))]
        if e["tur"] in ("cizgi", "ok"):
            return kose, {"uc": [T.map(q) for q in pdf.noktalar(e)]}
        d = {}
        if e["tur"] not in pdf.ISARET:
            ust = (kose[0] + kose[1]) / 2
            v = ust - (kose[2] + kose[3]) / 2
            boy = max(math.hypot(v.x(), v.y()), 0.01)
            if e["tur"] != "karart":
                d["dondur"] = [ust + v / boy * 24]
            if e["tur"] == "yazi":
                x = kose[1] - kose[0]
                d["genis"] = [(kose[1] + kose[2]) / 2 + x / max(math.hypot(x.x(), x.y()), 0.01) * GENIS_PAY]  # son harfi örtmesin
            d["boyut"] = kose
        return kose, d

    def _secimi_ciz(self, c):
        kose, tutamac = self._tutamaclar()
        if not kose:
            return
        c.setBrush(Qt.NoBrush)
        c.setPen(QPen(VURGU, 1.5))
        if "uc" not in tutamac:
            c.drawPolygon(QPolygonF(kose))
        c.setBrush(QColor("#ffffff"))
        for ad, noktalar in tutamac.items():
            for q in noktalar:
                if ad == "boyut":
                    c.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
                else:
                    c.drawEllipse(q, 5, 5)

    # --- form alanları ---

    def _alan(self, i, q):
        """Sayfadaki noktanın altındaki form alanı."""
        s = self.sayfalar[i]
        if not s.kaynak or not s.kaynak.formlu:
            return None
        return next((a for a in reversed(s.kaynak.alanlar(s.no)) if a["kutu"].contains(q)), None)

    def alan_yaz(self, i, alan, deger):
        s = self.sayfalar[i]
        if deger != pdf.alan_degeri(s, alan):
            self.degisti.emit(pdf.alan_yaz(self.sayfalar, s.kaynak, alan["ad"], deger), None)

    def alana_gir(self, i, alan):
        """Kutuyu işaretler, listeyi açar ya da yazı alanının üstünde yazı kutusu açar."""
        self.alan_bitir()
        s, tur = self.sayfalar[i], alan["tur"]
        deger, r = pdf.alan_degeri(s, alan), self.donusum(i).mapRect(alan["kutu"]).toRect()
        if tur in ("onay", "tek"):
            self.alan_yaz(i, alan, pdf.KAPALI if tur == "onay" and deger == alan["cikti"] else alan["cikti"])
            return
        if tur != "yazi" and not alan["serbest"]:
            m = QMenu(self)
            for x in alan["secenekler"]:
                e = m.addAction(x.replace("&", "&&") or "(boş)", lambda x=x: self.alan_yaz(i, alan, x))
                e.setCheckable(True)
                e.setChecked(x == deger)
            m.setAttribute(Qt.WA_DeleteOnClose)
            m.popup(self.viewport().mapToGlobal(r.bottomLeft()))
            return
        o = self.alan_kutu = QPlainTextEdit(self.viewport()) if alan["cok"] else QLineEdit(self.viewport())
        o.setAccessibleName(alan["ad"])
        f = QFont("Arial")
        f.setPixelSize(max(9, round(min(12 * self.olcek, alan["kutu"].height() * self.olcek * 0.7))))
        o.setStyleSheet(f"background: white; color: #111111; border: 1px solid {tema.VURGU}; border-radius: 0; padding: 0 2px; "
                        f"font-family: Arial; font-size: {f.pixelSize()}px; min-height: 0")
        if alan["cok"]:
            o.setPlainText(deger)
            o.setTabChangesFocus(True)
        else:
            o.setText(deger)
            if alan["en_cok"] > 0:
                o.setMaxLength(alan["en_cok"])
            if alan["gizli"]:
                o.setEchoMode(QLineEdit.Password)
            if alan["secenekler"]:
                o.setCompleter(QCompleter(alan["secenekler"], o))
        self.alan_yeri = i, alan
        o.setGeometry(r.adjusted(-1, -1, 1, 1))
        o.installEventFilter(self)
        o.show()
        o.setFocus()
        o.selectAll()

    def alan_bitir(self, yaz=True):
        """Açık yazı kutusunu kapatır; yaz ise içindeki alana işlenir."""
        o, self.alan_kutu = self.alan_kutu, None
        if o:
            (i, alan), metin = self.alan_yeri, o.toPlainText() if isinstance(o, QPlainTextEdit) else o.text()
            o.removeEventFilter(self)
            o.hide()
            o.deleteLater()
            if yaz and i < len(self.sayfalar) and self.sayfalar[i].kaynak:
                self.alan_yaz(i, alan, metin[:alan["en_cok"]] if alan["en_cok"] > 0 else metin)

    def _alandan(self, yon):
        """Tab: sıradaki yazı alanına geçer, sayfa bitince sonraki sayfaya."""
        i, alan = self.alan_yeri
        L = [(j, a) for j, s in enumerate(self.sayfalar) if s.kaynak and s.kaynak.formlu for a in s.kaynak.alanlar(s.no) if a["tur"] == "yazi"]
        n = next((n for n, (j, a) in enumerate(L) if j == i and a is alan), 0)
        self.alan_bitir()
        i, alan = L[(n + yon) % len(L)]
        self.git(i, alan["kutu"])
        self.alana_gir(i, alan)

    def eventFilter(self, o, e):
        if o is self.alan_kutu:
            if e.type() == QEvent.KeyPress:
                if e.key() == Qt.Key_Escape:
                    self.alan_bitir(False)
                    self.setFocus()
                    return True
                if e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
                    self._alandan(1 if e.key() == Qt.Key_Tab else -1)
                    return True
                if e.key() in (Qt.Key_Return, Qt.Key_Enter) and isinstance(o, QLineEdit):
                    self.alan_bitir()
                    self.setFocus()
                    return True
            elif e.type() == QEvent.FocusOut and e.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason):
                QTimer.singleShot(0, lambda: self.alan_kutu is o and self.alan_bitir())
            elif e.type() == QEvent.Wheel:
                return True
        return super().eventFilter(o, e)

    # --- öğeler ---

    def sec(self, secim):
        if secim != self.secili:
            self.secili = secim
            self.viewport().update()
            self.secildi.emit()

    def secili_ek(self):
        return self.sayfalar[self.secili[0]].ekler[self.secili[1]] if self.secili else None

    def _yerine(self, i, ekler, **d):
        L = list(self.sayfalar)
        L[i] = L[i]._replace(ekler=tuple(ekler), **d)
        return tuple(L)

    def ek_koy(self, i, e, silinen=frozenset(), sec=True):
        s = self.sayfalar[i]
        yeni = self._yerine(i, (*s.ekler, e), silinen=s.silinen | silinen)
        self.degisti.emit(yeni, None)
        if sec:
            self.sec((i, len(s.ekler)))

    def ek_yaz(self, anahtar=None, **d):
        """Seçili öğenin alanlarını değiştirir; yazı ölçüsü değişirse üst kenarının ortası yerinde kalır."""
        i, j = self.secili
        e = {**self.sayfalar[i].ekler[j], **d}
        if e["tur"] == "yazi" and d.keys() & {"metin", "font", "punto", "kalin", "italik", "hiza", "genis"}:
            e = self._yazi_yerinde(self.sayfalar[i].ekler[j], pdf.yazi_olc(e))
        L = list(self.sayfalar[i].ekler)
        L[j] = e
        self.degisti.emit(self._yerine(i, L), anahtar and (anahtar, i, j))

    @staticmethod
    def _yazi_yerinde(eski, e):
        """Kutu büyüyünce hizasına göre sol, orta ya da sağ üst köşe oynamaz."""
        o = {"sol": 0, "orta": 0.5, "sag": 1}[e["hiza"]]
        fark = pdf.ek_donusumu(eski).map(QPointF(o * eski["en"], 0)) - pdf.ek_donusumu(e).map(QPointF(o * e["en"], 0))
        return {**e, "x": e["x"] + fark.x(), "y": e["y"] + fark.y()}

    def ek_sil(self):
        if self.secili:
            i, j = self.secili
            L = list(self.sayfalar[i].ekler)
            del L[j]
            self.sec(None)
            self.degisti.emit(self._yerine(i, L), None)

    def ek_sirala(self, yon):
        if not self.secili:
            return
        i, j = self.secili
        L = list(self.sayfalar[i].ekler)
        k = j + yon
        if 0 <= k < len(L):
            L[j], L[k] = L[k], L[j]
            self.degisti.emit(self._yerine(i, L), None)
            self.sec((i, k))

    def _altindaki(self, i, q, pay):
        for j in range(len(self.sayfalar[i].ekler) - 1, -1, -1):
            e = self.sayfalar[i].ekler[j]
            p = pdf.ek_donusumu(e).inverted()[0].map(q)
            if e["tur"] in ("cizgi", "ok"):
                a, b = pdf.noktalar(e)
                v, u = b - a, p - a
                t = min(1, max(0, QPointF.dotProduct(u, v) / max(QPointF.dotProduct(v, v), 1e-6)))
                f = u - v * t
                tuttu = math.hypot(f.x(), f.y()) < pay + e["kalinlik"] / 2
            else:
                tuttu = QRectF(0, 0, e["en"], e["boy"]).adjusted(-pay, -pay, pay, pay).contains(p)
                if tuttu and e["tur"] in ("dikdortgen", "elips") and not e.get("dolgu"):  # içi boş şeklin ortasından alttaki seçilebilsin
                    ic = pay + e["kalinlik"]
                    tuttu = not QRectF(0, 0, e["en"], e["boy"]).adjusted(ic, ic, -ic, -ic).contains(p)
            if tuttu:
                return j
        return None

    def _icerik(self, i, q):
        """Sayfanın kendi yazısı ya da görseli: ("yazi", satır, kutu) ya da ("resim", yol, kutu)."""
        s = self.sayfalar[i]
        if not s.kaynak:
            return None
        for y in reversed(s.kaynak.yazilar(s.no)):
            if y["kutu"].adjusted(-2, -2, 2, 2).contains(q) and not s.silinen & set(y["yollar"]):
                return "yazi", y, y["kutu"]
        for yol, kutu in reversed(s.kaynak.gorseller(s.no)):
            if kutu.contains(q) and yol not in s.silinen:
                return "resim", yol, kutu
        return None

    def icerigi_al(self, i, bulunan):
        """Sayfanın kendi öğesini yerinden kaldırıp aynı yere düzenlenebilir hâlini koyar."""
        tur, ne, kutu = bulunan
        s = self.sayfalar[i]
        if tur == "yazi":
            self.ek_koy(i, pdf.satirdan_ek(ne), frozenset(ne["yollar"]))
            self.yazi_eklendi.emit()
        else:
            try:
                im = s.kaynak.gorsel(s.no, ne)
            except ValueError as h:
                self.mesaj.emit(str(h))
                return
            self.ek_koy(i, pdf.ek("resim", kutu.x(), kutu.y(), kutu.width(), kutu.height(), im=im), frozenset((ne,)))

    # --- fare ---

    def arac_sec(self, arac):
        self.arac, self.uzerinde, self.tut = arac, None, None
        if arac not in ("tasi", "duzenle"):
            self.sec(None)
        if arac not in ("metin", *pdf.ISARET):
            self.metin = None
        self.viewport().setCursor({"tasi": Qt.ArrowCursor, "duzenle": Qt.PointingHandCursor, "metin": Qt.IBeamCursor, "yazi": Qt.IBeamCursor}.get(
            arac, Qt.IBeamCursor if arac in pdf.ISARET else Qt.CrossCursor))
        self.viewport().update()

    def mousePressEvent(self, e):
        self.setFocus()
        if not self.sayfalar:
            return
        pos = e.localPos()
        if e.button() == Qt.MiddleButton:
            self.tut = {"ne": "kaydir", "pos": pos, "x": self.horizontalScrollBar().value(), "y": self.verticalScrollBar().value()}
            return
        if e.button() != Qt.LeftButton:
            return
        i, q = self.sayfada(pos)
        pay = 5 / self.olcek
        if self.arac in ("tasi", "duzenle"):
            for ad, noktalar in self._tutamaclar()[1].items():
                n = next((n for n, x in enumerate(noktalar) if (x - pos).manhattanLength() < 13), None)
                if n is not None:
                    self.tut = {"ne": ad, "n": n, "i": self.secili[0], "ilk": self.secili_ek(), "onceki": self.sayfalar}
                    return
            j = self._altindaki(i, q, pay)
            if j is not None:
                self.sec((i, j))
                self.tut = {"ne": "tasi", "i": i, "ilk": self.secili_ek(), "q": q, "onceki": self.sayfalar}
                return
            alan = self._alan(i, q) if self.arac == "tasi" else None
            if alan:
                self.sec(None)
                self.alana_gir(i, alan)
                return
            ic = self._icerik(i, q) if self.arac == "duzenle" else None
            if ic:
                self.uzerinde = None
                self.icerigi_al(i, ic)
            else:
                self.sec(None)
                if self.arac == "duzenle":
                    self.mesaj.emit("Burada değiştirilebilecek yazı ya da görsel yok. Taranmış sayfadaki yazı resimdir.")
        elif self.arac == "yazi":
            j = self._altindaki(i, q, 0)
            if j is not None and self.sayfalar[i].ekler[j]["tur"] == "yazi":
                self.sec((i, j))
            else:
                y = pdf.yazi_olc(pdf.ek("yazi", metin=dil.c("Yazı"), **self.stil["yazi"]))
                r = _dondur(QPointF(y["en"] / 2, 0), -self.sayfalar[i].aci) + q
                self.ek_koy(i, {**y, "x": r.x() - y["en"] / 2, "y": r.y() - y["boy"] / 2, "aci": -self.sayfalar[i].aci % 360})
            self.yazi_eklendi.emit()
        else:
            self.tut = {"ne": self.arac, "i": i, "q": q, "vurus": [q]}
            self.metin = None
        self.viewport().update()

    def mouseMoveEvent(self, e):
        pos, t = e.localPos(), self.tut
        if not t:
            if self.arac == "tasi" and self.sayfalar:
                i, q = self.sayfada(pos)
                a = self._alan(i, q) if self._altindaki(i, q, 0) is None else None
                self.viewport().setCursor(Qt.ArrowCursor if not a else Qt.IBeamCursor if a["tur"] == "yazi" else Qt.PointingHandCursor)
            if self.arac == "duzenle" and self.sayfalar:
                i, q = self.sayfada(pos)
                ic = self._icerik(i, q) if self._altindaki(i, q, 0) is None else None
                yeni = ic and (i, ic[0], ic[2])
                if yeni != self.uzerinde:
                    self.uzerinde = yeni
                    self.viewport().update()
            return
        if t["ne"] == "kaydir":
            self.horizontalScrollBar().setValue(round(t["x"] + t["pos"].x() - pos.x()))
            self.verticalScrollBar().setValue(round(t["y"] + t["pos"].y() - pos.y()))
            return
        i, shift = t["i"], bool(e.modifiers() & Qt.ShiftModifier)
        q = self.donusum(i).inverted()[0].map(pos)
        if t.get("ilk"):
            yeni = self._surukle(t, q, shift)
            L = list(t["onceki"][i].ekler)
            L[self.secili[1]] = yeni
            self.sayfalar = self._yerine(i, L)
            t["oynadi"] = True
        else:
            self._ciz(t, q, shift)
        self.viewport().update()

    def _surukle(self, t, q, shift):
        e, ne = t["ilk"], t["ne"]
        if ne == "tasi":
            f = q - t["q"]
            if shift:
                f = QPointF(f.x(), 0) if abs(f.x()) > abs(f.y()) else QPointF(0, f.y())
            return {**e, "x": e["x"] + f.x(), "y": e["y"] + f.y()}
        T = pdf.ek_donusumu(e)
        if ne == "uc":
            uclar = [T.map(x) for x in pdf.noktalar(e)]
            uclar[t["n"]] = self._duz(uclar[1 - t["n"]], q) if shift else q
            return {**e, **{k: v for k, v in cizgiden(e["tur"], *uclar).items() if k in ("x", "y", "en", "boy", "noktalar")}, "aci": 0.0}
        orta = T.map(QPointF(e["en"] / 2, e["boy"] / 2))
        if ne == "dondur":
            v = q - orta
            aci = math.degrees(math.atan2(v.y(), v.x())) + 90
            return {**e, "aci": (round(aci / 15) * 15 if shift else round(aci, 1)) % 360}
        if ne == "genis":
            sol = T.map(QPointF(0, 0))
            y = pdf.yazi_olc({**e, "genis": max(_dondur(q - sol, -e["aci"]).x() - GENIS_PAY / self.olcek, e["punto"])})
            f = sol - pdf.ek_donusumu(y).map(QPointF(0, 0))
            return {**y, "x": y["x"] + f.x(), "y": y["y"] + f.y()}
        # köşe: karşı köşe yerinde kalır
        n = t["n"]
        sx, sy = (-1, 1, 1, -1)[n], (-1, -1, 1, 1)[n]
        karsi = T.map(QPointF(e["en"] if sx < 0 else 0, e["boy"] if sy < 0 else 0))
        d = _dondur(q - karsi, -e["aci"])
        en, boy = max(d.x() * sx, 3), max(d.y() * sy, 3)
        if e["tur"] == "yazi" or (e["tur"] in ("resim", "kalem")) != shift:
            o = max(en / e["en"], boy / e["boy"])
            en, boy = e["en"] * o, e["boy"] * o
        y = {**e, "en": en, "boy": boy}
        if e["tur"] == "yazi":
            o = en / e["en"]
            y = pdf.yazi_olc({**e, "punto": min(max(round(e["punto"] * o, 1), 2), 800), "genis": e["genis"] * o})
        o = karsi + _dondur(QPointF(sx * y["en"] / 2, sy * y["boy"] / 2), e["aci"])
        return {**y, "x": o.x() - y["en"] / 2, "y": o.y() - y["boy"] / 2}

    @staticmethod
    def _duz(a, q):
        """a'dan q'ya giden çizgiyi 45 derecenin katına oturtur."""
        v = q - a
        aci, boy = round(math.atan2(v.y(), v.x()) / (math.pi / 4)) * math.pi / 4, math.hypot(v.x(), v.y())
        return a + QPointF(math.cos(aci), math.sin(aci)) * boy

    def _ciz(self, t, q, shift):
        ne, a, s = t["ne"], t["q"], self.sayfalar[t["i"]]
        q = QPointF(min(max(q.x(), 0), s.en), min(max(q.y(), 0), s.boy))
        r = QRectF(a, q).normalized()
        if ne == "metin" or ne in pdf.ISARET:
            metin, kutular = pdf.metin_sec(s.kaynak, s.no, a, q) if s.kaynak else ("", [])
            if s.kaynak and any(s.kaynak.harfler(s.no)[1]):
                self.metin = (t["i"], metin, kutular) if ne == "metin" else None
                t["kutular"] = kutular
            else:
                t["kutular"] = [r]
            if ne != "metin" and r.width() + r.height() > 2 and t["kutular"]:
                t["yeni"] = pdf.kutulardan(ne, t["kutular"], self.stil[ne]["renk"])
        elif ne == "kalem":
            t["vurus"].append(q)
            t["yeni"] = pdf.vuruslardan([t["vurus"]], **self.stil["kalem"])
        elif ne in ("cizgi", "ok"):
            t["yeni"] = cizgiden(ne, a, self._duz(a, q) if shift else q, **self.stil[ne])
        else:
            if shift:
                b = max(r.width(), r.height())
                r = QRectF(a, a + QPointF(math.copysign(b, q.x() - a.x()), math.copysign(b, q.y() - a.y()))).normalized()
            t["yeni"] = pdf.ek(ne, r.x(), r.y(), max(r.width(), 0.5), max(r.height(), 0.5), **self.stil[ne])

    def mouseReleaseEvent(self, e):
        t, self.tut = self.tut, None
        if not t or t["ne"] == "kaydir":
            return
        if t.get("oynadi"):
            yeni, self.sayfalar = self.sayfalar, t["onceki"]
            self.degisti.emit(yeni, None)
        elif t.get("yeni") and t["yeni"]["en"] + t["yeni"]["boy"] > 3:
            # vurgu ve kalem art arda kullanılır; seçilirse sıradaki çizgiyi tutamaçlar kapatır
            self.ek_koy(t["i"], t["yeni"], sec=False)
        elif t["ne"] == "metin":
            self.secildi.emit()
        self.viewport().update()

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton or not self.sayfalar:
            return
        if self.arac == "tasi":
            i, q = self.sayfada(e.localPos())
            j = self._altindaki(i, q, 0)
            if j is not None:
                self.sec((i, j))
                if self.secili_ek()["tur"] == "yazi":
                    self.yazi_eklendi.emit()
            elif ic := self._icerik(i, q):
                self.icerigi_al(i, ic)
        else:
            self.mousePressEvent(e)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            self.tekerlek.ekle(e.angleDelta().y() / 120, QPointF(e.position()), abs(e.angleDelta().y()) < 60)
        else:
            super().wheelEvent(e)

    def keyPressEvent(self, e):
        yon = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(e.key())
        if self.secili and yon:
            b, k = 10 if e.modifiers() & Qt.ShiftModifier else 1, self.secili_ek()
            f = _dondur(QPointF(*yon), -self.sayfalar[self.secili[0]].aci) * b
            self.ek_yaz("ok", x=k["x"] + f.x(), y=k["y"] + f.y())
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.ek_sil()
        elif e.key() == Qt.Key_PageDown:
            self.git(min(self.yer + 1, len(self.sayfalar) - 1))
        elif e.key() == Qt.Key_PageUp:
            self.git(max(self.yer - 1, 0))
        elif e.key() == Qt.Key_Home:
            self.git(0)
        elif e.key() == Qt.Key_End:
            self.git(len(self.sayfalar) - 1)
        else:
            super().keyPressEvent(e)


class SayfaListesi(QListWidget):
    """Sayfaların küçük resimleri; sürükleyince sıra değişir."""
    siralandi = pyqtSignal(list)
    sil_istendi = pyqtSignal()

    def __init__(self):
        super().__init__(objectName="maskeler")
        self.setIconSize(QSize(72, 96))
        self.setItemDelegate(KartCizer(self))
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setAccessibleName("Sayfalar")
        self.setToolTip("Sürükle: sırasını değiştir · Ctrl ve Shift: birkaç sayfa seç · Delete: sil")

    def dragEnterEvent(self, e):
        e.ignore() if e.mimeData().hasUrls() else super().dragEnterEvent(e)  # dosyayı pencere alır

    def dropEvent(self, e):
        super().dropEvent(e)
        QTimer.singleShot(0, lambda: self.siralandi.emit([self.item(i).data(Qt.UserRole) for i in range(self.count())]))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Delete:
            self.sil_istendi.emit()
        else:
            super().keyPressEvent(e)


# ---------- pencereler ----------

def _dugmeler(d, tamam="Tamam"):
    b = QDialogButtonBox()
    b.addButton(tamam, QDialogButtonBox.AcceptRole)
    b.addButton("Vazgeç", QDialogButtonBox.RejectRole)
    b.accepted.connect(d.accept)
    b.rejected.connect(d.reject)
    return b


class ImzaTuvali(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(520, 200)
        self.setCursor(Qt.CrossCursor)
        self.vuruslar, self.renk = [], "#1a237e"

    def mousePressEvent(self, e):
        self.vuruslar.append([e.localPos()])
        self.update()

    def mouseMoveEvent(self, e):
        if self.vuruslar:
            self.vuruslar[-1].append(e.localPos())
            self.update()

    def ek(self):
        return pdf.vuruslardan(self.vuruslar, renk=self.renk, kalinlik=3.0) if self.vuruslar else None

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), Qt.white)
        c.setPen(QPen(QColor("#c9c9c9"), 1))
        c.drawLine(40, 150, 480, 150)
        if self.vuruslar:
            pdf.ek_ciz(c, self.ek())
        else:
            c.setPen(QColor("#8a8a8a"))
            c.drawText(self.rect(), Qt.AlignCenter, dil.c("Buraya fareyle imzanı at"))


class ImzaPenceresi(QDialog):
    """İmzayı fareyle attırır ya da kâğıttaki imzanın fotoğrafından alır."""

    EN_COK = 12  # saklanan imza

    def __init__(self, ebeveyn, klasor=None):
        super().__init__(ebeveyn)
        self.setWindowTitle("İmza ekle")
        self.tuval, self.im, self.klasor, self.hazir = ImzaTuvali(), None, klasor, None
        self.onizleme = QLabel(alignment=Qt.AlignCenter)
        self.onizleme.setFixedSize(520, 200)
        self.onizleme.setStyleSheet("background: white")
        self.onizleme.hide()
        d = QVBoxLayout(self)
        self.kayitlilar = QListWidget()
        self.kayitlilar.setAccessibleName("Kayıtlı imzalar")
        self.kayitlilar.setViewMode(QListWidget.IconMode)
        self.kayitlilar.setMovement(QListWidget.Static)
        self.kayitlilar.setIconSize(QSize(110, 44))
        self.kayitlilar.setFixedHeight(68)
        self.kayitlilar.setSpacing(4)
        self.kayitlilar.setContextMenuPolicy(Qt.CustomContextMenu)
        self.kayitlilar.itemClicked.connect(self._hazir_sec)
        self.kayitlilar.customContextMenuRequested.connect(self._hazir_menusu)
        self.kayitli_baslik = QLabel("Kayıtlı imzalar (sayfaya koymak için tıkla, silmek için sağ tıkla)", objectName="ipucu")
        d.addWidget(self.kayitli_baslik)
        d.addWidget(self.kayitlilar)
        d.addWidget(self.tuval)
        d.addWidget(self.onizleme)
        s = QHBoxLayout()
        for ad, renk in (("Lacivert", "#1a237e"), ("Siyah", "#111111")):
            b = QPushButton(tema.renk_simgesi(renk), f" {ad}")
            b.clicked.connect(lambda _, r=renk: self._renk(r))
            s.addWidget(b)
        t, f = QPushButton("Temizle"), QPushButton(tema.simge("ac"), " Fotoğraftan al...")
        f.setToolTip("Beyaz kâğıda attığın imzanın fotoğrafını seç; kâğıt kendiliğinden silinir")
        t.clicked.connect(self.temizle)
        f.clicked.connect(self._fotograf)
        s.addWidget(t)
        s.addStretch(1)
        s.addWidget(f)
        d.addLayout(s)
        self.sakla = QCheckBox("Bu imzayı sakla, sonra tek tıkla koyayım")
        self.sakla.setToolTip("Yalnız bu bilgisayarda durur. Bilgisayarını kullanan başkası da görebilir.")
        self.sakla.setVisible(bool(klasor))
        d.addWidget(self.sakla)
        d.addWidget(_dugmeler(self, "Sayfaya koy"))
        self._hazirlar()

    # --- saklananlar: her imza ayrı dosya; çizilen .json, fotoğraftan alınan .png ---

    def _hazirlar(self):
        self.kayitlilar.clear()
        for y in sorted(self.klasor.glob("imza-*")) if self.klasor and self.klasor.is_dir() else ():
            try:
                e = self._oku(y)
            except (OSError, ValueError, KeyError, TypeError):
                continue  # bozuk dosya
            im = QImage(220, 88, QImage.Format_RGB32)
            im.fill(Qt.white)
            c = QPainter(im)
            o = min(200 / e["en"], 76 / e["boy"])
            c.scale(o, o)
            pdf.ek_ciz(c, {**e, "x": (220 / o - e["en"]) / 2, "y": (88 / o - e["boy"]) / 2})
            c.end()
            oge = QListWidgetItem(QIcon(QPixmap.fromImage(im)), "")
            oge.setData(Qt.UserRole, str(y))
            self.kayitlilar.addItem(oge)
        for o in (self.kayitlilar, self.kayitli_baslik):
            o.setVisible(self.kayitlilar.count() > 0)

    def _oku(self, yol):
        if yol.suffix == ".png":
            im = QImage(str(yol))
            if im.isNull():
                raise ValueError("Resim açılamadı.")
            return self._resimden(im)
        d = json.loads(yol.read_text(encoding="utf-8"))
        v = tuple(tuple((float(a), float(b)) for a, b in x) for x in d["vuruslar"])
        if not all(v) or not v:
            raise ValueError("İmza boş.")
        return pdf.ek("kalem", 0, 0, max(float(d["en"]), 1), max(float(d["boy"]), 0.1), vuruslar=v, renk=QColor(d["renk"]).name(), kalinlik=float(d["kalinlik"]))

    def _sakla(self, e):
        self.klasor.mkdir(parents=True, exist_ok=True)
        var = {y.stem for y in self.klasor.glob("imza-*")}
        if len(var) >= self.EN_COK:
            raise OSError(f"En çok {self.EN_COK} imza saklanır. Önce birini sil.")
        ad = next(f"imza-{i:02d}" for i in range(1, 100) if f"imza-{i:02d}" not in var)
        if e["tur"] == "resim":
            t = QBuffer()
            t.open(QBuffer.WriteOnly)
            e["im"].save(t, "PNG")
            dosya.bayt_yaz(self.klasor / f"{ad}.png", bytes(t.data()))
        else:
            dosya.json_yaz(self.klasor / f"{ad}.json", {k: e[k] for k in ("en", "boy", "vuruslar", "renk", "kalinlik")})

    def _hazir_sec(self, oge):
        try:
            self.hazir = self._oku(Path(oge.data(Qt.UserRole)))
        except (OSError, ValueError, KeyError, TypeError) as h:
            QMessageBox.warning(self, "İmza açılamadı", str(h))
            return
        super().accept()

    def _hazir_menusu(self, q):
        oge = self.kayitlilar.itemAt(q)
        if oge:
            m = QMenu(self)
            m.addAction("Bu imzayı sil", lambda: (Path(oge.data(Qt.UserRole)).unlink(missing_ok=True), self._hazirlar()))
            m.exec_(self.kayitlilar.mapToGlobal(q))

    def accept(self):
        e = self.ek()
        if e and self.sakla.isChecked():
            try:
                self._sakla(e)
            except OSError as h:
                QMessageBox.warning(self, "İmza saklanamadı", str(h))
                return
        super().accept()

    @staticmethod
    def _resimden(im):
        return pdf.ek("resim", 0, 0, 142, 142 * im.height() / im.width(), im=im)

    def _renk(self, r):
        self.tuval.renk = r
        self.tuval.update()

    def temizle(self):
        self.tuval.vuruslar, self.im = [], None
        self.onizleme.hide()
        self.tuval.show()
        self.tuval.update()

    def _fotograf(self):
        yol = QFileDialog.getOpenFileName(self, "İmzanın fotoğrafı", "", f"Resimler ({RESIM_TURU})")[0]
        if yol:
            try:
                self.im = pdf.imza_temizle(resim_oku(yol))
            except Exception as h:  # dosya kütüphanelerinin hata türleri çok çeşitli
                QMessageBox.warning(self, "İmza alınamadı", str(h))
                return
            self.onizleme.setPixmap(QPixmap.fromImage(self.im).scaled(500, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.tuval.hide()
            self.onizleme.show()

    def ek(self):
        """Yaklaşık 5 santim genişliğinde imza öğesi; imza atılmadıysa None."""
        if self.hazir:
            return self.hazir
        if self.im:
            return self._resimden(self.im)
        e = self.tuval.ek()
        if e:
            o = min(142 / e["en"], 70 / e["boy"])
            e.update(en=e["en"] * o, boy=e["boy"] * o, kalinlik=round(max(3.0 * o, 0.8), 2))
        return e


class NumaraPenceresi(QDialog):
    YERLER = {"Alt orta": (0.5, 1), "Alt sağ": (1, 1), "Alt sol": (0, 1), "Üst orta": (0.5, 0), "Üst sağ": (1, 0), "Üst sol": (0, 0)}

    def __init__(self, ebeveyn):
        super().__init__(ebeveyn)
        self.setWindowTitle("Sayfa numarası")
        f = QFormLayout(self)
        self.yer, self.bicim, self.ilk, self.punto, self.atla = QComboBox(), QComboBox(), QSpinBox(), QSpinBox(), QCheckBox("İlk sayfaya yazma")
        self.yer.addItems(self.YERLER)
        self.bicim.addItems(["{n}", "{n} / {t}", "Sayfa {n}", "- {n} -"])
        self.bicim.setEditable(True)
        self.bicim.setToolTip("{n}: sayfanın numarası, {t}: toplam sayfa")
        self.ilk.setRange(0, 9999)
        self.ilk.setValue(1)
        self.punto.setRange(5, 72)
        self.punto.setValue(10)
        for ad, o in (("Yeri", self.yer), ("Biçimi", self.bicim), ("İlk numara", self.ilk), ("Yazı boyu", self.punto), ("", self.atla)):
            f.addRow(ad, o)
        f.addRow(QLabel("Sayfaların sırası değişirse numaralar değişmez; en son ekle.", objectName="ipucu"))
        f.addRow(_dugmeler(self, "Ekle"))

    def uygula(self, sayfalar):
        yx, yy = self.YERLER[self.yer.currentText()]
        yeni, t = [], self.ilk.value() + len(sayfalar) - 1
        for i, s in enumerate(sayfalar):
            if i or not self.atla.isChecked():
                metin = self.bicim.currentText().replace("{n}", str(self.ilk.value() + i)).replace("{t}", str(t))
                e = pdf.yazi_olc(pdf.ek("yazi", metin=metin, **{**STIL["yazi"], "punto": float(self.punto.value())}))
                w, h = pdf.donuk_boyut(s)
                x, y = 36 + e["en"] / 2, 20 + e["boy"] / 2
                s = s._replace(ekler=(*s.ekler, dik_koy(s, e, QPointF((x, w / 2, w - x)[int(yx * 2)], h - y if yy else y))))
            yeni.append(s)
        return yeni


class FiligranPenceresi(QDialog):
    def __init__(self, ebeveyn):
        super().__init__(ebeveyn)
        self.setWindowTitle("Filigran")
        f = QFormLayout(self)
        self.metin, self.opaklik, self.egik = QLineEdit("TASLAK"), Kaydirici("Opaklık", 3, 100, 1, 15, arac=True, birim="%"), QCheckBox("Çapraz")
        self.egik.setChecked(True)
        f.addRow("Yazı", self.metin)
        f.addRow(self.opaklik)
        f.addRow(self.egik)
        f.addRow(_dugmeler(self, "Bütün sayfalara ekle"))

    def uygula(self, sayfalar):
        metin, yeni = self.metin.text().strip(), []
        if not metin:
            return list(sayfalar)
        for s in sayfalar:
            w, h = pdf.donuk_boyut(s)
            e = pdf.yazi_olc(pdf.ek("yazi", metin=metin, **{**STIL["yazi"], "punto": 100.0, "kalin": True, "renk": "#555555"}))
            uzun = math.hypot(w, h) * 0.62 if self.egik.isChecked() else w * 0.8
            e = pdf.yazi_olc({**e, "punto": min(100 * uzun / e["en"], h * 0.3)})
            e.update(opaklik=self.opaklik.deger() / 100, aci=-math.degrees(math.atan2(h, w)) if self.egik.isChecked() else 0.0)
            yeni.append(s._replace(ekler=(*s.ekler, dik_koy(s, e, QPointF(w / 2, h / 2)))))
        return yeni


class AktarPenceresi(QDialog):
    BICIMLER = ["PDF", "Ayrı ayrı PDF", "PNG, her sayfa ayrı", "JPEG, her sayfa ayrı", "Yazılar (.txt)", "İçindeki görseller"]
    KUCUKLUK = {"Olduğu gibi": 0, "Dengeli (150 dpi)": 150, "En küçük (96 dpi)": 96}

    def __init__(self, ebeveyn, n, secili):
        super().__init__(ebeveyn)
        self.setWindowTitle("Dışa aktar")
        self.n, self.secili, self.sayfalar = n, secili, None
        f = QFormLayout(self)
        self.bicim, self.hangi, self.aralik, self.kac, self.kucuk, self.dpi = QComboBox(), QComboBox(), QLineEdit(), QSpinBox(), QComboBox(), QComboBox()
        self.bicim.addItems(self.BICIMLER)
        self.hangi.addItems(["Bütün sayfalar", f"Seçili sayfalar ({len(secili)})", "Yazdığım sayfalar"])
        self.aralik.setPlaceholderText("1-3, 5")
        self.kac.setRange(1, 500)
        self.kac.setPrefix("Her ")
        self.kac.setSuffix(" sayfada bir")
        self.kucuk.addItems(self.KUCUKLUK)
        self.kucuk.setToolTip("Belgedeki fotoğrafların çözünürlüğünü düşürür; yazılara dokunmaz")
        self.dpi.addItems(["96 dpi", "150 dpi", "200 dpi", "300 dpi"])
        self.dpi.setCurrentIndex(1)
        self.satirlar = {}
        for ad, o in (("Biçim", self.bicim), ("Sayfalar", self.hangi), ("Hangileri", self.aralik), ("Bölme", self.kac), ("Dosya boyu", self.kucuk),
                      ("Çözünürlük", self.dpi)):
            f.addRow(ad, o)
            self.satirlar[o] = f.labelForField(o)
            o.setAccessibleName(ad)
        f.addRow(_dugmeler(self, "Devam"))
        self.bicim.currentIndexChanged.connect(self._goster)
        self.hangi.currentIndexChanged.connect(self._goster)
        self._goster()

    def _goster(self, *_):
        b = self.bicim.currentIndex()
        for o, v in ((self.aralik, self.hangi.currentIndex() == 2), (self.kac, b == 1), (self.kucuk, b < 2), (self.dpi, b in (2, 3))):
            o.setVisible(v)
            self.satirlar[o].setVisible(v)
        self.adjustSize()

    def accept(self):
        try:
            self.sayfalar = (list(range(self.n)), self.secili, None)[self.hangi.currentIndex()] or aralik_oku(self.aralik.text(), self.n)
        except ValueError as h:
            QMessageBox.warning(self, "Sayfalar", str(h))
            return
        super().accept()


class ParolaPenceresi(QDialog):
    """Kaydedilecek PDF'in açılış parolası. Boş bırakılırsa parola konmaz."""

    def __init__(self, ebeveyn, parola):
        super().__init__(ebeveyn)
        self.setWindowTitle("Parola")
        f = QFormLayout(self)
        self.kutular = QLineEdit(parola or ""), QLineEdit(parola or "")
        for ad, k in zip(("Parola", "Yeniden"), self.kutular):
            k.setEchoMode(QLineEdit.Password)
            k.setAccessibleName(ad)
            f.addRow(ad, k)
        goster = QCheckBox("Göster")
        goster.toggled.connect(lambda v: [k.setEchoMode(QLineEdit.Normal if v else QLineEdit.Password) for k in self.kutular])
        f.addRow("", goster)
        f.addRow(QLabel("Kaydedilen ve dışa aktarılan PDF yalnız bu parolayla açılır (AES-256).\nUnutursan geri getirilemez. "
                        "Parolayı kaldırmak için iki kutuyu da boşalt.", objectName="ipucu"))
        f.addRow(_dugmeler(self))

    def parola(self):
        return self.kutular[0].text() or None

    def accept(self):
        if self.kutular[0].text() != self.kutular[1].text():
            QMessageBox.warning(self, "Parola", "İki kutudaki parola aynı değil.")
            return
        super().accept()


# ---------- ana pencere ----------

class PdfPenceresi(AnaPencere):
    """Yapılan her iş yeni bir sayfa listesidir; geçmiş bu listeleri tutar. Açılan dosyalara yazılmaz."""
    AD, BOLUM = "Bitig", 5
    bolume_git = pyqtSignal(int)
    resim_gonderildi = pyqtSignal(str, QImage, str)
    GONDER = (("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"), ("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"),
              ("Ülgen'deki işe katman olarak", "katman", "yeni"), ("Ulukayın'daki sayfaya", "sayfa", "sayfa"), ("Tulpar'daki çizime", "cizim", "kalem"),
              ("Akana'daki tahtaya", "tahta", "tahta"))
    kurtarma = None  # çökmeye karşı ara kaydın yeri; uygulama açılırken verir
    uygulamayi_kapat = None

    _dene, closeEvent, belgeyi_kapat, kurtarma_sil = Studyo._dene, Studyo.closeEvent, Studyo.belgeyi_kapat, Studyo.kurtarma_sil

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.AD)
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.ad, self.proje, self.kaynak_yollar = "Yeni belge", None, []
        self.gecmis, self.sira, self.kayitli, self.anahtar = [()], 0, 0, None
        self.pano, self.e_gonderler, self.kurtarilan, self.kurtar_isci, self.parola = None, {}, None, None, None
        if self.kurtarma:
            self.kurtar_isci = Isci(self, True)
            self.kurtar_isci.hata.connect(lambda _, m: self.statusBar().showMessage(f"Ara kayıt yazılamadı: {m}", 8000))
            self._kurtarma_saati()
        self.s = Gorunum()
        self.setCentralWidget(self.s)
        self.s.degisti.connect(self.adim)
        self.s.secildi.connect(self._panel_yenile)
        self.s.sayfa_gecti.connect(self._sayfa_gecti)
        self.s.yazi_eklendi.connect(self._yaziya_gec)
        self.s.mesaj.connect(lambda m: self.statusBar().showMessage(m, 6000))
        self.s.olcek_degisti.connect(self._durum_yaz)
        self.durum = QLabel()
        self.statusBar().addPermanentWidget(self.durum)
        self.kucuk_isci = Isci(self, False)
        self.kucuk_isci.bitti.connect(self._kucuk_geldi)
        self._sol_kur()
        self._sag_kur()
        self._bos_kur()
        self._menu_kur()
        for o in self.panel.findChildren((QComboBox, QAbstractSpinBox)):
            o.installEventFilter(self)
        self._arac("tasi")
        self._yenile()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Wheel and isinstance(o, (QComboBox, QAbstractSpinBox)):
            e.ignore()  # panel kaydırılırken değer yanlışlıkla değişmesin
            return True
        return super().eventFilter(o, e)

    # --- kuruluş ---

    def _bos_kur(self):
        """Belge yokken ortada duran başlangıç yolu."""
        self.bos = QWidget(self.s, objectName="bos")
        d = QVBoxLayout(self.bos)
        d.setContentsMargins(40, 30, 40, 30)
        d.setSpacing(12)
        d.addWidget(QLabel("Bir PDF aç", objectName="bosbaslik", alignment=Qt.AlignCenter))
        d.addWidget(QLabel("Dosyayı buraya sürükleyebilirsin. Açtığın dosya değişmez, kaydedince yenisi oluşur.", objectName="ipucu", alignment=Qt.AlignCenter))
        s = QHBoxLayout()
        for ad, r, f, ana in (("PDF aç...", "klasor", self.ac_sor, True), ("Resimlerden PDF yap...", "yeni", self.dosya_ekle, False), ("Belge tara...", "tara", self.tara, False),
                              ("Boş sayfayla başla", "sayfa", self.bos_belge, False)):
            b = QPushButton(tema.simge(r, tema.VURGU_YAZI if ana else tema.YAZI), f" {ad}", objectName="ana" if ana else "")
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b)
        d.addLayout(s)

    def _bos_yerles(self):
        self.bos.setVisible(not self.s.sayfalar)
        self.bos.adjustSize()
        self.bos.move((self.s.width() - self.bos.width()) // 2, (self.s.height() - self.bos.height()) // 2)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._bos_yerles)

    def _sol_kur(self):
        kap = self.sayfa_kap = QWidget()
        kap.setFixedWidth(160)
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 10, 8, 10)
        d.addWidget(QLabel("Sayfalar", objectName="altbaslik"))
        self.liste = SayfaListesi()
        self.liste.siralandi.connect(self._siralandi)
        self.liste.sil_istendi.connect(self.sayfa_sil)
        self.liste.currentRowChanged.connect(self._listeden_git)
        d.addWidget(self.liste, 1)
        s = QHBoxLayout()
        s.setSpacing(4)
        for ad, ipucu, islev in (("yeni", "PDF, resim ya da boş sayfa ekle", None), ("kopyala", "Seçili sayfaları çoğalt", self.sayfa_cogalt),
                                 ("saga", "Seçili sayfaları sağa döndür", lambda: self.sayfa_dondur(90)), ("sil", "Seçili sayfaları sil", self.sayfa_sil)):
            b = QPushButton(tema.simge(ad), "")
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            if islev:
                b.clicked.connect(lambda _, f=islev: f())
            else:
                m = YerliMenu(b, "ust")
                m.addAction("PDF ya da resim ekle...", self.dosya_ekle)
                m.addAction("Belge tara...", lambda: self.tara())
                m.addAction("Boş sayfa ekle", self.bos_sayfa)
                b.setStyleSheet("QPushButton::menu-indicator { image: none; }")
                tema.menu_tak(b, m)
            s.addWidget(b)
        d.addLayout(s)
        dok = QDockWidget("Sayfalar", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(kap)
        self.addDockWidget(Qt.LeftDockWidgetArea, dok)

    def _sag_kur(self):
        kap = self.panel = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(8)

        def satir(ad, o):
            w = QWidget(objectName="bosluk")
            s, e = QHBoxLayout(w), QLabel(ad, objectName="ad")
            s.setContentsMargins(0, 0, 0, 0)
            s.setSpacing(4)
            e.setFixedWidth(108)  # kaydırıcıların adlarıyla aynı hizada
            s.addWidget(e)
            s.addWidget(o, 1)
            o.setAccessibleName(ad)
            return w
        # arama
        b = QPushButton("×")
        b.setToolTip("Aramayı kapat")
        b.setAccessibleName("Aramayı kapat")
        b.clicked.connect(lambda _: self.ara_kapat())
        a = kart(d, "Belgede ara", b)
        self.ara_panel = a.parentWidget()
        self.ara_kutu, self.ara_bilgi = QLineEdit(placeholderText="Aranacak yazı"), QLabel(objectName="ipucu")
        self.ara_kutu.setAccessibleName("Aranacak yazı")
        self.ara_kutu.returnPressed.connect(lambda: self._bulunana(1))
        self.ara_bekle = QTimer(self, singleShot=True, interval=250, timeout=lambda: self._ara())
        self.ara_kutu.textChanged.connect(lambda _: self.ara_bekle.start())
        s = QHBoxLayout()
        s.setSpacing(4)
        s.addWidget(self.ara_kutu, 1)
        for r, ad, f in (("yukari", "Önceki", lambda: self._bulunana(-1)), ("asagi", "Sonraki", lambda: self._bulunana(1))):
            b = QPushButton(tema.simge(r), "")
            b.setToolTip(ad)
            b.setAccessibleName(ad)
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b)
        a.addLayout(s)
        a.addWidget(self.ara_bilgi)
        self.ara_bilgi.hide()
        s = QHBoxLayout()
        s.setSpacing(4)
        self.ara_isle = []
        for ad, tur, r in (("Hepsini vurgula", "vurgu", "vurgu"), ("Hepsini karart", "karart", "karart")):
            b = QPushButton(tema.simge(r), f" {ad}")
            b.clicked.connect(lambda _, t=tur: self._hepsine(t))
            self.ara_isle.append(b)
            s.addWidget(b)
        a.addLayout(s)
        self.yeni_kutu = QLineEdit(placeholderText="Yerine yazılacak")
        self.yeni_kutu.setAccessibleName("Yerine yazılacak")
        a.addWidget(self.yeni_kutu)
        s = QHBoxLayout()
        s.setSpacing(4)
        for ad, f, ipucu in (("Değiştir", self.degistir, "Yalnız bulunan yeri değiştirir"),
                             ("Hepsini değiştir", self.hepsini_degistir, "Satır uzarsa altındaki satıra kaymaz; değişen yerlere göz at")):
            b = QPushButton(ad)
            b.setToolTip(ipucu)
            b.clicked.connect(lambda _, f=f: f())
            self.ara_isle.append(b)
            s.addWidget(b)
        a.addLayout(s)
        self.ara_panel.hide()
        # başlık
        s = QHBoxLayout()
        self.p_simge, self.p_ad = SimgeEtiketi(boy=20), QLabel(objectName="altbaslik")
        self.p_ad.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        s.setContentsMargins(4, 0, 4, 0)
        s.setSpacing(8)
        s.addWidget(self.p_simge)
        s.addWidget(self.p_ad, 1)
        d.addLayout(s)
        dis, d = d, kart(d, "Ayarlar")
        self.a_kart = d.parentWidget()
        # yazı
        self.y_panel = QWidget(objectName="bosluk")
        y = QVBoxLayout(self.y_panel)
        y.setContentsMargins(0, 0, 0, 0)
        self.y_metin = QPlainTextEdit()
        self.y_metin.setAccessibleName("Metin")
        self.y_metin.setTabChangesFocus(True)
        self.y_metin.setFixedHeight(110)
        self.y_metin.textChanged.connect(lambda: self._oz(metin=self.y_metin.toPlainText()))
        self.y_font, self.y_punto, self.y_hiza = QFontComboBox(), QDoubleSpinBox(), QComboBox()
        self.y_font.setMinimumWidth(80)  # en uzun yazı tipi adı paneli genişletmesin
        self.y_font.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.y_font.currentFontChanged.connect(lambda f: self._oz(font=f.family()))
        self.y_punto.setRange(2, 800)
        self.y_punto.setDecimals(1)
        self.y_punto.setKeyboardTracking(False)
        self.y_punto.valueChanged.connect(lambda v: self._oz(punto=v))
        for k, ad in (("sol", "Sola yasla"), ("orta", "Ortala"), ("sag", "Sağa yasla")):
            self.y_hiza.addItem(ad, k)
        self.y_hiza.activated.connect(lambda _: self._oz(hiza=self.y_hiza.currentData()))
        self.y_kalin, self.y_italik = QPushButton(dil.c("K", "kalin"), checkable=True), QPushButton(dil.c("İ", "italik"), checkable=True)
        for b, ad in ((self.y_kalin, "Kalın"), (self.y_italik, "İtalik")):
            f = b.font()
            f.setBold(True)
            f.setItalic(b is self.y_italik)
            b.setFont(f)
            b.setFixedWidth(30)
            b.setStyleSheet("padding: 5px 2px")
            b.setToolTip(ad)
            b.setAccessibleName(ad)
        self.y_kalin.clicked.connect(lambda v: self._oz(kalin=v))
        self.y_italik.clicked.connect(lambda v: self._oz(italik=v))
        for o in (self.y_metin, satir("Yazı tipi", self.y_font), satir("Hizalama", self.y_hiza)):
            y.addWidget(o)
        boy = satir("Boyut (punto)", self.y_punto)
        boy.layout().addWidget(self.y_kalin)
        boy.layout().addWidget(self.y_italik)
        y.insertWidget(2, boy)
        d.addWidget(self.y_panel)
        # ortak
        self.renk_d, self.dolgu_ac, self.dolgu_d = QPushButton(" Seç"), QCheckBox("İçini doldur"), QPushButton(" Seç")
        self.renk_d.clicked.connect(lambda: self._renk_sor("renk"))
        self.dolgu_d.clicked.connect(lambda: self._renk_sor("dolgu"))
        self.dolgu_ac.clicked.connect(lambda v: self._oz(dolgu="#ffffff" if v else None))
        self.dolgu_d.setAccessibleName("Dolgu rengi")
        self.renk_satir, self.dolgu_satir = satir("Renk", self.renk_d), QWidget(objectName="bosluk")
        s = QHBoxLayout(self.dolgu_satir)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(4)
        self.dolgu_ac.setFixedWidth(108)
        s.addWidget(self.dolgu_ac)
        s.addWidget(self.dolgu_d, 1)
        self.kalinlik = Kaydirici("Kalınlık", 0.5, 30, 0.5, 2, arac=True, birim=" pt")
        self.kalinlik.degisti.connect(lambda v: self._oz(kalinlik=v))
        self.opaklik = Kaydirici("Opaklık", 5, 100, 1, 100, arac=True, birim="%")
        self.opaklik.degisti.connect(lambda v: self._oz(opaklik=v / 100))
        for o in (self.renk_satir, self.dolgu_satir, self.kalinlik, self.opaklik):
            d.addWidget(o)
        # seçili öğenin işleri
        self.ek_dugmeler = QWidget(objectName="bosluk")
        s = QHBoxLayout(self.ek_dugmeler)
        s.setContentsMargins(0, 6, 0, 0)
        s.setSpacing(4)
        for r, ad, f in (("kopyala", "Çoğalt (Ctrl+J)", self.ek_cogalt), ("yukari", "Bir üste al", lambda: self.s.ek_sirala(1)),
                         ("asagi", "Bir alta al", lambda: self.s.ek_sirala(-1)), ("sil", "Sil (Delete)", self.s.ek_sil)):
            b = QPushButton(tema.simge(r), "")
            b.setToolTip(ad)
            b.setAccessibleName(ad)
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b)
        d.addWidget(self.ek_dugmeler)
        # seçili metnin işleri
        m = kart(dis, "Seçili metin")
        self.m_panel = m.parentWidget()
        self.m_metin = QLabel(objectName="ipucu", wordWrap=True)
        m.addWidget(self.m_metin)
        for r, ad, f in (("kopyala", "Metni kopyala", self.kopyala), ("vurgu", "Vurgula", lambda: self._metne("vurgu")),
                         ("alti", "Altını çiz", lambda: self._metne("alti")), ("ustu", "Üstünü çiz", lambda: self._metne("ustu")),
                         ("karart", "Karart", lambda: self._metne("karart"))):
            b = QPushButton(tema.simge(r), f" {ad}")
            b.clicked.connect(lambda _, f=f: f())
            m.addWidget(b)
        # belge
        b = kart(dis, "Belge")
        self.b_panel = b.parentWidget()
        self.b_bilgi = QLabel(objectName="ipucu", wordWrap=True)
        b.addWidget(self.b_bilgi)
        for r, ad, f in (("yeni", "PDF ya da resim ekle...", self.dosya_ekle), ("imza", "İmza ekle...", self.imza_ekle), ("ac", "Resim ekle...", self.gorsel_ekle),
                         ("sayfa", "Sayfa numarası...", self.numara), ("yazi", "Filigran...", self.filigran)):
            x = QPushButton(tema.simge(r), f" {ad}")
            x.setStyleSheet("text-align: left")
            x.clicked.connect(lambda _, f=f: f())
            b.addWidget(x)
        dis.addStretch(1)
        alan = QScrollArea(widgetResizable=True)
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setFixedWidth(310)
        alan.setWidget(kap)
        dok = QDockWidget("Özellikler", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(alan)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        ac = E(m, "PDF aç...", self.ac_sor, "Ctrl+O", foto=False)
        E(m, "Boş belge", self.bos_belge, "Ctrl+N", foto=False)
        ekle = E(m, "PDF ya da resim ekle...", self.dosya_ekle, "Ctrl+Shift+O")
        E(m, "Belge tara: kâğıdın fotoğrafından...", self.tara, "Ctrl+Shift+T", foto=False).setIcon(tema.simge("tara"))
        m.addSeparator()
        kaydet = E(m, "PDF olarak kaydet", self.kaydet, "Ctrl+S")
        E(m, "Farklı kaydet...", lambda: self.kaydet(True), "Ctrl+Shift+S")
        aktar = E(m, "Dışa aktar, böl, küçült...", self.disa_aktar, "Ctrl+E")
        E(m, "Yazdır...", self.yazdir, "Ctrl+P").setIcon(tema.simge("yazici"))
        E(m, "Parola koy...", self.parola_sor)
        g = self._gonder_menusu(m)
        for ad, hedef, r in self.GONDER:
            self.e_gonderler[hedef] = E(g, ad, lambda h=hedef: self.gonder(h))
            self.e_gonderler[hedef].setIcon(tema.simge(r))
        m.addSeparator()
        E(m, "Kapat ve ana menüye dön", self.belgeyi_kapat, "Ctrl+W", foto=False)
        E(m, "Çıkış", self.close, "Ctrl+Q", foto=False)
        m = cubuk.addMenu("Dü&zen")
        self.e_geri = E(m, "Geri al", lambda: self.git(-1), "Ctrl+Z")
        self.e_ileri = E(m, "İleri al", lambda: self.git(1), "Ctrl+Y")
        m.addSeparator()
        E(m, "Kopyala", self.kopyala, "Ctrl+C")
        E(m, "Yapıştır", self.yapistir, "Ctrl+V")
        E(m, "Öğeyi çoğalt", self.ek_cogalt, "Ctrl+J")
        E(m, "Öğeyi sil", self.s.ek_sil)
        m.addSeparator()
        bul = self.e_bul = E(m, "Belgede ara ve değiştir", lambda _: self.ara_ac(), "Ctrl+F", True)
        m = cubuk.addMenu("&Sayfa")
        E(m, "Boş sayfa ekle", self.bos_sayfa, "Ctrl+Shift+N")
        E(m, "Seçili sayfaları çoğalt", self.sayfa_cogalt, "Ctrl+Shift+J")
        E(m, "Seçili sayfaları sil", self.sayfa_sil, "Shift+Delete")
        m.addSeparator()
        E(m, "Sağa döndür", lambda: self.sayfa_dondur(90), "Ctrl+R")
        E(m, "Sola döndür", lambda: self.sayfa_dondur(-90), "Ctrl+Shift+R")
        E(m, "Öne al", lambda: self.sayfa_tasi(-1), "Ctrl+Shift+PgUp")
        E(m, "Arkaya al", lambda: self.sayfa_tasi(1), "Ctrl+Shift+PgDown")
        m.addSeparator()
        E(m, "Sayfa numarası...", self.numara)
        E(m, "Filigran...", self.filigran)
        m.addSeparator()
        E(m, "Sayfaya git...", self.sayfaya_git, "Ctrl+G")
        m = self.arac_menu = cubuk.addMenu("&Araçlar")
        g = QActionGroup(self)
        ray = self.arac_cubugu = QToolBar("Araçlar")
        ray.setObjectName("ray")
        ray.setMovable(False)
        ray.setIconSize(QSize(20, 20))
        ray.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, ray)
        self.e_arac, self.arac_grubu = {}, {}
        for k, ad, tus, ipucu in ARACLAR:
            e = self.e_arac[k] = E(m, ad, lambda _, k=k: self._arac(k), tus, True, grup=g)
            e.setToolTip(f"{ad} ({tus})\n{ipucu}")
            e.setIcon(tema.simge(SIMGE.get(k, k)))
            uye = next((u for u in GRUPLAR if k in u), None)
            if not uye:
                ray.addAction(e)
                continue
            if uye[0] not in self.arac_grubu:
                b = QToolButton(popupMode=QToolButton.InstantPopup)
                b.setProperty("aile", True)
                tema.menu_tak(b, YerliMenu(b, "sag"))
                b.setDefaultAction(e)
                ray.addWidget(b)
                self.arac_grubu.update(dict.fromkeys(uye, b))
            self.arac_grubu[k].menu().addAction(e)
        ray.addSeparator()
        m.addSeparator()
        for ad, r, f, tus in (("İmza ekle...", "imza", self.imza_ekle, "I"), ("Resim ekle...", "ac", self.gorsel_ekle, "G")):
            e = E(m, ad, f, tus)
            e.setIcon(tema.simge(r))
            e.setToolTip(f"{ad.rstrip('.')} ({tus})")
            ray.addAction(e)
        m = gorunum = cubuk.addMenu("&Görünüm")
        onizle = E(m, "Önizle", self.onizle, "F5")
        E(m, "Genişliğe sığdır", lambda: self.s.yakinlas("en"), "Ctrl+0")
        E(m, "Sayfayı sığdır", lambda: self.s.yakinlas("sayfa"), "Ctrl+2")
        E(m, "Gerçek boyut (%100)", lambda: self.s.yakinlas(96 / 72), "Ctrl+1")
        E(m, "Yakınlaştır", lambda: self.s.yakinlas(self.s.olcek * 1.25), "Ctrl++")
        E(m, "Uzaklaştır", lambda: self.s.yakinlas(self.s.olcek / 1.25), "Ctrl+-")
        m = cubuk.addMenu("&Yardım")
        E(m, "PDF eğitimi", self.egitim, "F1", foto=False)
        aktar = self._ust_aktar(aktar)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        for x in ((ac, "Aç", "klasor"), (ekle, "Ekle", "yeni"), (kaydet, "Kaydet", "kaydet"), None, (self.e_geri, "Geri", "geri"), (self.e_ileri, "İleri", "ileri"),
                  "bosluk", (bul, "Ara", "ara"), (onizle, "Önizle", "goz"), "gonder", (aktar, "Dışa aktar", "aktar")):
            if x == "bosluk":
                b = QWidget(objectName="bosluk")
                b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                t.addWidget(b)
            elif x is None:
                t.addSeparator()
            elif x == "gonder":
                self._gonder_dugmesi(t)
            else:
                e, ad, r = x
                if e is not aktar:  # onunkiler hazır
                    e.setIcon(tema.simge(r))
                    e.setIconText(f" {ad}")  # boşluk: Qt yazıyı simgeye yapıştırıyor
                    e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")
                t.addAction(e)
        for e in (kaydet, self.e_geri, self.e_ileri):  # yalnız simge
            e.setPriority(QAction.LowPriority)
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(gorunum, t)

    # --- geçmiş ---

    @property
    def sayfalar(self):
        return self.gecmis[self.sira]

    def adim(self, sayfalar, anahtar=None):
        """Yeni hâli geçmişe yazar. Aynı anahtarla art arda gelenler (yazı yazmak, ok tuşu, kaydırıcı) tek adım olur."""
        sayfalar = tuple(sayfalar)
        if anahtar and anahtar == self.anahtar and self.sira == len(self.gecmis) - 1 and self.sira != self.kayitli:
            self.gecmis[self.sira] = sayfalar
        else:
            if self.kayitli > self.sira:
                self.kayitli = -1  # kaydedilen hâl ileri adımlardaydı, artık yok
            del self.gecmis[self.sira + 1:]
            self.gecmis.append(sayfalar)
            if len(self.gecmis) > 200:
                del self.gecmis[0]
                self.kayitli -= 1
            self.sira = len(self.gecmis) - 1
        self.anahtar = anahtar
        self.s.yaz(sayfalar)
        self._yenile()
        self._aramayi_tazele()

    def git(self, yon):
        i = self.sira + yon
        if 0 <= i < len(self.gecmis) and (self.gecmis[i] or not self.sayfalar):
            self.sira, self.anahtar = i, None
            self.s.sec(None)
            self.s.yaz(self.sayfalar)
            self._yenile()
            self._aramayi_tazele()

    def _yenile(self):
        acik = bool(self.sayfalar)
        for e in self.foto_araclari:
            e.setEnabled(acik)
        self.e_geri.setEnabled(self.sira > 0 and bool(self.gecmis[self.sira - 1]))
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        for o in (self.sayfa_kap, self.panel):
            o.setEnabled(acik)
        self.setWindowTitle(f"{self.ad}{' *' if self.kaydedilmemis() else ''} - {self.AD}" if acik else self.AD)
        self._liste_yenile()
        self._panel_yenile()
        self._durum_yaz()
        self._bos_yerles()

    def _liste_yenile(self):
        L, yeni = self.liste, self.sayfalar
        L.blockSignals(True)
        while L.count() > len(yeni):
            L.takeItem(L.count() - 1)
        self.kucuk_isci.bosalt()
        for i, s in enumerate(yeni):
            o = L.item(i)
            if not o:
                o = QListWidgetItem()
                o.setFlags(o.flags() & ~Qt.ItemIsDropEnabled)
                L.addItem(o)
            o.setText(str(i + 1))
            o.setData(Qt.UserRole, i)
            if o.data(Qt.UserRole + 1) is not s:
                if o.data(Qt.UserRole + 1) is None or o.data(Qt.UserRole + 1)[:6] != s[:6]:
                    bos = QPixmap(72, 96)
                    bos.fill(Qt.transparent)
                    o.setIcon(QIcon(bos))
                self.kucuk_isci.ekle((i, s), lambda s=s: pdf.sayfa_resmi(s, 144 / max(s.en, s.boy)))
        L.blockSignals(False)
        self._sayfa_gecti(self.s.yer)

    def _kucuk_geldi(self, k, im):
        i, s = k
        if i < len(self.sayfalar) and self.sayfalar[i] is s:
            p = QPixmap(144, 192)
            p.fill(Qt.transparent)
            c = QPainter(p)
            im = im.scaled(136, 184, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            c.drawImage((144 - im.width()) // 2, (192 - im.height()) // 2, im)
            c.end()
            o = self.liste.item(i)
            r = QIcon(p)
            r.addPixmap(p, QIcon.Selected)  # yoksa Qt seçili sayfayı maviye boyar
            o.setIcon(r)
            o.setData(Qt.UserRole + 1, s)

    def _sayfa_gecti(self, i):
        """Kaydırınca listede o sayfa seçilir; birkaç sayfa seçiliyken seçim bozulmaz."""
        if len(self.liste.selectedItems()) < 2 and i < self.liste.count():
            self.liste.blockSignals(True)
            self.liste.setCurrentRow(i, QItemSelectionModel.ClearAndSelect)
            self.liste.blockSignals(False)
        self._durum_yaz()

    def _listeden_git(self, i):
        if i >= 0 and i != self.s.yer:
            self.s.git(i)

    def _durum_yaz(self):
        if not self.sayfalar:
            self.durum.clear()
            return
        s = self.sayfalar[min(self.s.yer, len(self.sayfalar) - 1)]
        w, h = (round(x / 72 * 25.4) for x in pdf.donuk_boyut(s))
        self.durum.setText(f"Sayfa {self.s.yer + 1} / {len(self.sayfalar)}   {w} x {h} mm   %{round(self.s.olcek * 75)}")

    # --- sağ panel ---

    def _arac(self, k):
        self.e_arac[k].setChecked(True)
        if k in self.arac_grubu:
            self.arac_grubu[k].setDefaultAction(self.e_arac[k])
        self.s.arac_sec(k)
        self.statusBar().showMessage(next(i for a, _, _, i in ARACLAR if a == k))
        self._panel_yenile()

    def _panel_yenile(self):
        """Seçili öğenin, yoksa araçla çizilecek olanın ayarları."""
        k, arac = self.s.secili_ek(), self.s.arac
        tur = k["tur"] if k else arac
        d = k or self.s.stil.get(arac, {})
        metin = not k and arac == "metin" and self.s.metin and self.s.metin[1].strip()
        self.p_simge.yaz(SIMGE.get(tur, {"resim": "ac"}.get(tur, tur)))
        self.p_ad.setText(f"Seçili: {AD[tur]}" if k else AD[tur] if tur != "yazi" else "Yazı ekle")
        self.y_panel.setVisible(tur == "yazi")
        self.y_metin.setVisible(bool(k))
        self.renk_satir.setVisible("renk" in d)
        self.dolgu_satir.setVisible("dolgu" in d)
        self.kalinlik.setVisible("kalinlik" in d)
        self.opaklik.setVisible(bool(k) and tur != "karart")
        self.ek_dugmeler.setVisible(bool(k))
        self.m_panel.setVisible(bool(metin))
        self.b_panel.setVisible(not k and not metin)
        bos_karti_gizle(self.a_kart)
        if metin:
            m = " ".join(metin.split())
            self.m_metin.setText(f"“{m[:160]}{'…' if len(m) > 160 else ''}”")
        self.b_bilgi.setText(f"{len(self.sayfalar)} sayfa" + (f"\n{Path(self.proje).name} olarak kaydedildi" if self.proje else "")
                             + ("\nParolayla kaydedilecek" if self.parola else "")
                             + ("\nDoldurulabilir form: mavi alanlara tıkla, Tab sıradakine geçer" if any(s.kaynak and s.kaynak.formlu for s in self.sayfalar) else ""))
        kutular = (self.y_metin, self.y_font, self.y_punto, self.y_hiza)
        for o in kutular:
            o.blockSignals(True)
        if tur == "yazi":
            if k and self.y_metin.toPlainText() != k["metin"]:
                self.y_metin.setPlainText(k["metin"])
            self.y_font.setCurrentFont(QFont(d["font"]))
            self.y_punto.setValue(d["punto"])
            self.y_hiza.setCurrentIndex(self.y_hiza.findData(d["hiza"]))
            self.y_kalin.setChecked(d["kalin"])
            self.y_italik.setChecked(d["italik"])
        for o in kutular:
            o.blockSignals(False)
        if "renk" in d:
            self.renk_d.setIcon(tema.renk_simgesi(d["renk"]))
        if "dolgu" in d:
            self.dolgu_ac.setChecked(bool(d["dolgu"]))
            self.dolgu_d.setEnabled(bool(d["dolgu"]))
            self.dolgu_d.setIcon(tema.renk_simgesi(d["dolgu"] or "#ffffff"))
        if "kalinlik" in d:
            self.kalinlik.yaz(d["kalinlik"])
        if k:
            self.opaklik.yaz(round(k["opaklik"] * 100))

    def _oz(self, **d):
        """Panelden gelen değer: seçili öğeye, seçili yoksa sıradaki çizime yazılır."""
        k = self.s.secili_ek()
        tur = k["tur"] if k else self.s.arac
        for a, v in d.items():
            if a in self.s.stil.get(tur, {}):
                self.s.stil[tur][a] = v
        if k:
            if all(k.get(a) == v for a, v in d.items()):
                return
            self.s.ek_yaz("-".join(d), **d)
        else:
            self._panel_yenile()

    def _renk_sor(self, alan):
        d = self.s.secili_ek() or self.s.stil[self.s.arac]
        r = QColorDialog.getColor(QColor(d.get(alan) or "#ffffff"), self, "Renk")
        if r.isValid():
            self._oz(**{alan: r.name()})

    def _yaziya_gec(self):
        """Eklenen ya da tıklanan yazının metni panelde yazılmaya hazır olur."""
        k = self.s.secili
        self._arac("tasi")
        self.s.sec(k)
        self._panel_yenile()
        self.panel_goster("sag", True)
        self.y_metin.setFocus()
        self.y_metin.selectAll()

    # --- metin seçme ve arama ---

    def _isaretler(self, tur, kutular):
        if tur == "karart":
            return [pdf.ek("karart", k.x(), k.y(), k.width(), k.height()) for k in kutular]
        return [pdf.kutulardan(tur, kutular, self.s.stil[tur]["renk"])]

    def _metne(self, tur):
        i, _, kutular = self.s.metin
        s = self.sayfalar[i]
        self.adim(self.s._yerine(i, (*s.ekler, *self._isaretler(tur, kutular))))

    def ara_ac(self):
        self.panel_goster("sag", True)
        self.ara_panel.show()
        self.e_bul.setChecked(True)
        self.ara_kutu.setFocus()
        self.ara_kutu.selectAll()
        self._ara()

    def ara_kapat(self):
        self.ara_panel.hide()
        self.e_bul.setChecked(False)
        self.s.bulunan = []
        self.s.viewport().update()
        self.s.setFocus()

    def _aramayi_tazele(self):
        """Belge değişince bulunan yerler eskir; arama açıksa yenilenir ama ekran kaydırılmaz."""
        self.s.bulunan = []
        if self.ara_panel.isVisible():
            self._ara(False)

    def _ara(self, git=True):
        aranan = self.ara_kutu.text().strip()
        self.s.bulunan, self.s.bulunan_no = pdf.ara(self.sayfalar, aranan) if aranan else [], 0
        self._bulunana(0, git)

    def _bulunana(self, yon, git=True):
        L = self.s.bulunan
        for b in self.ara_isle:
            b.setEnabled(bool(L))
        if L:
            n = self.s.bulunan_no = (self.s.bulunan_no + yon) % len(L)
            if git:
                self.s.git(L[n][0], L[n][1][0])
        self.ara_bilgi.setText(f"{self.s.bulunan_no + 1} / {len(L)}" if L else "Bulunamadı. Taranmış sayfalarda yazı aranamaz." if self.ara_kutu.text().strip() else "")
        self.ara_bilgi.setVisible(bool(self.ara_bilgi.text()))
        self.s.viewport().update()

    def _hepsine(self, tur):
        L = list(self.sayfalar)
        for i, kutular in self.s.bulunan:
            L[i] = L[i]._replace(ekler=(*L[i].ekler, *self._isaretler(tur, kutular)))
        n = len(self.s.bulunan)
        self.adim(L)
        self.bildir(f"{n} yer {'karartıldı' if tur == 'karart' else 'vurgulandı'}. Geri almak için Ctrl+Z.")
        self.bildirim_sure.start()

    def degistir(self):
        """Üstünde durulan yeri değiştirir ve sıradakine geçer."""
        L, n = self.s.bulunan, self.s.bulunan_no
        if not L:
            return
        i, kutular = L[n]
        s, kac = pdf.degistir(self.sayfalar[i], self.ara_kutu.text().strip(), self.yeni_kutu.text(), kutular[0])
        if len(kutular) > 1 or not kac:
            self._bilgi("Burada yazı iki satıra bölünmüş ya da eğik duruyor, değiştirilemedi. Yazıyı değiştir aracıyla düzeltebilirsin.")
            self._bulunana(1)
            return
        yeni = list(self.sayfalar)
        yeni[i] = s
        self.adim(yeni)
        if self.s.bulunan:
            self.s.bulunan_no = min(n, len(self.s.bulunan) - 1)
            self._bulunana(0)

    def hepsini_degistir(self):
        aranan, vardi = self.ara_kutu.text().strip(), len(self.s.bulunan)
        yeni, n = [], 0
        for s in self.sayfalar:
            s, kac = pdf.degistir(s, aranan, self.yeni_kutu.text())
            yeni.append(s)
            n += kac
        if n:
            self.adim(yeni)
        self._bilgi(f"{n} yer değiştirildi." + (f" {vardi - n} yer iki satıra bölündüğü ya da eğik durduğu için kaldı." if n < vardi else ""))

    def _bilgi(self, metin):
        self.bildir(metin)
        self.bildirim_sure.start()

    # --- pano ---

    def kopyala(self):
        k = self.s.secili_ek()
        if k:
            self.pano = k
            QApplication.clipboard().clear()
            if k["tur"] == "resim":
                QApplication.clipboard().setImage(k["im"])
        elif self.s.metin and self.s.metin[1].strip():
            self.pano = None
            QApplication.clipboard().setText(self.s.metin[1].strip())
            self.statusBar().showMessage("Metin kopyalandı.", 4000)

    def yapistir(self):
        m = QApplication.clipboard().mimeData() or QMimeData()
        if self.pano and not m.hasText() and not (m.hasImage() and self.pano["tur"] != "resim"):
            self.ortaya_koy(self.pano)
        elif m.hasImage():
            self._gorsel_koy(QApplication.clipboard().image())
        elif m.hasText() and m.text().strip():
            y = pdf.ek("yazi", metin=m.text().strip()[:20000].replace("\r\n", "\n"), **self.s.stil["yazi"])
            w = pdf.donuk_boyut(self.sayfalar[self.s.yer])[0]
            self.ortaya_koy(pdf.yazi_olc({**y, "genis": w * 0.7} if pdf.yazi_olc(y)["en"] > w * 0.7 else y))

    def ortaya_koy(self, e):
        """Öğeyi açık sayfanın ekranda görünen kısmının ortasına koyar."""
        i, s = self.s.yer, self.sayfalar[self.s.yer]
        w, h = pdf.donuk_boyut(s)
        r = self.s.yerler[i].intersected(self.s._pencere())
        q = r.center() - self.s.yerler[i].topLeft() if r.isValid() else QPointF(w, h) * self.s.olcek / 2
        x, y = q.x() / self.s.olcek, q.y() / self.s.olcek
        en, boy = e["en"] / 2, e["boy"] / 2
        q = QPointF(min(max(x, en), max(w - en, en)), min(max(y, boy), max(h - boy, boy)))
        self._arac("tasi")
        self.s.ek_koy(i, dik_koy(s, {**e, "aci": 0.0}, q))

    def ek_cogalt(self):
        k = self.s.secili_ek()
        if k:
            self.s.ek_koy(self.s.secili[0], {**k, "x": k["x"] + 12, "y": k["y"] + 12})

    def _gorsel_koy(self, im):
        w, h = pdf.donuk_boyut(self.sayfalar[self.s.yer])
        o = min(w * 0.5 / im.width(), h * 0.5 / im.height())
        self.ortaya_koy(pdf.ek("resim", 0, 0, im.width() * o, im.height() * o, im=im))

    def gorsel_ekle(self):
        yol = QFileDialog.getOpenFileName(self, "Resim ekle", "", f"Resimler ({RESIM_TURU})")[0]
        if yol:
            self._dene("Eklenemedi", lambda: self._gorsel_koy(resim_oku(yol)))

    def imza_ekle(self):
        d = ImzaPenceresi(self, self.VERI and self.VERI / "imzalar")
        if d.exec_() == QDialog.Accepted and (e := d.ek()):
            self.ortaya_koy(e)

    # --- sayfa işleri ---

    def secili_sayfalar(self):
        return sorted(self.liste.row(o) for o in self.liste.selectedItems()) or [self.s.yer]

    def _sec(self, siralar):
        """Listede verilen sayfaları seçili yapar ve ilkine gider."""
        L = self.liste
        L.blockSignals(True)
        L.clearSelection()
        L.setCurrentRow(siralar[0], QItemSelectionModel.ClearAndSelect)
        for i in siralar:
            L.item(i).setSelected(True)
        L.blockSignals(False)
        self.s.git(siralar[0])

    def _siralandi(self, sira):
        if sira != list(range(len(sira))) and sorted(sira) == list(range(len(self.sayfalar))):
            secili = {o.data(Qt.UserRole) for o in self.liste.selectedItems()}
            self.adim([self.sayfalar[i] for i in sira])
            self._sec([n for n, i in enumerate(sira) if i in secili] or [0])

    def sayfa_tasi(self, yon):
        secili, L = self.secili_sayfalar(), list(range(len(self.sayfalar)))
        if not 0 <= secili[0] + yon <= secili[-1] + yon < len(L):
            return
        for i in secili[::-yon]:
            L[i], L[i + yon] = L[i + yon], L[i]
        self.adim([self.sayfalar[i] for i in L])
        self._sec([i + yon for i in secili])

    def sayfa_sil(self):
        secili = set(self.secili_sayfalar())
        if len(secili) == len(self.sayfalar):
            self.bildir("Belgede en az bir sayfa kalmalı.")
            self.bildirim_sure.start()
            return
        self.adim([s for i, s in enumerate(self.sayfalar) if i not in secili])
        self._sec([min(min(secili), len(self.sayfalar) - 1)])

    def sayfa_cogalt(self):
        secili = self.secili_sayfalar()
        L, son = list(self.sayfalar), secili[-1] + 1
        L[son:son] = [L[i] for i in secili]
        self.adim(L)
        self._sec(list(range(son, son + len(secili))))

    def sayfa_dondur(self, aci):
        secili = self.secili_sayfalar()
        self.adim([s._replace(aci=(s.aci + aci) % 360) if i in secili else s for i, s in enumerate(self.sayfalar)])
        self._sec(secili)

    def bos_sayfa(self):
        i = self.secili_sayfalar()[-1]
        s = self.sayfalar[i]
        self._araya([pdf.Sayfa(None, 0, *pdf.donuk_boyut(s))])

    def _araya(self, yeni):
        """Sayfaları seçili sayfanın arkasına ekler; belge yoksa yenisini başlatır."""
        if not self.sayfalar:
            self._baslat(yeni, "Yeni belge", degisti=True)
            return
        i = self.secili_sayfalar()[-1] + 1
        self.adim([*self.sayfalar[:i], *yeni, *self.sayfalar[i:]])
        self._sec(list(range(i, i + len(yeni))))

    def sayfaya_git(self):
        n, tamam = QInputDialog.getInt(self, "Sayfaya git", f"Sayfa (1 - {len(self.sayfalar)}):", self.s.yer + 1, 1, len(self.sayfalar))
        if tamam:
            self.s.git(n - 1)

    def numara(self):
        d = NumaraPenceresi(self)
        if d.exec_() == QDialog.Accepted:
            self.adim(d.uygula(self.sayfalar))

    def filigran(self):
        d = FiligranPenceresi(self)
        if d.exec_() == QDialog.Accepted:
            self.adim(d.uygula(self.sayfalar))

    # --- dosya ---

    def _baslat(self, sayfalar, ad, degisti=False):
        self.kurtarma_sil()
        self.s.bosalt()
        self.ad, self.proje, self.parola = ad, None, None
        self.gecmis, self.sira, self.kayitli, self.anahtar = [tuple(sayfalar)], 0, -1 if degisti else 0, None
        self.liste.clear()
        self.s.sigdir, self.s.yer = "en", 0
        self.s.yaz(self.sayfalar)
        self.s.git(0)
        self._yenile()

    def bos_belge(self):
        if self.birakilabilir():
            self.kaynak_yollar = []
            self._baslat([pdf.Sayfa(None, 0, *pdf.A4)], "Yeni belge")

    def _kaynak_ac(self, yol):
        """PDF'i açar, gerekirse parolasını sorar; vazgeçilirse None."""
        return self._kaynak(Path(yol).read_bytes(), Path(yol).stem, Path(yol).name)

    def _kaynak(self, bayt, ad, baslik):
        parola = soru = None
        while True:
            try:
                return pdf.Kaynak(bayt, ad, parola)
            except (pdf.ParolaGerek, pdf.Izinsiz) as h:
                soru = str(h)
            QApplication.setOverrideCursor(Qt.ArrowCursor)
            try:
                parola, tamam = QInputDialog.getText(self, baslik, f"{soru}\nParola:", QLineEdit.Password)
            finally:
                QApplication.restoreOverrideCursor()
            if not tamam:
                return None

    def proje_yukle(self, yol):
        """PDF'i yeni belge olarak açar."""
        if not self.birakilabilir():
            return

        def f():
            k = self._kaynak_ac(yol)
            if k:
                self.kaynak_yollar = [Path(yol)]
                self._baslat(k.sayfalar(), Path(yol).name)
                self.son_ekle(yol)
                if k.parola:  # koruma sessizce kalkmasın
                    self.parola = k.parola
                    self._panel_yenile()
                    self._bilgi("Kaydedeceğin kopya da aynı parolayla açılacak. Değiştirmek için Dosya > Parola koy.")
        self._dene("Açılamadı", f)

    def ac_sor(self):
        yol = QFileDialog.getOpenFileName(self, "PDF aç", "", "PDF (*.pdf)")[0]
        if yol:
            self.proje_yukle(yol)

    def dosya_ekle(self):
        yollar = QFileDialog.getOpenFileNames(self, "PDF ya da resim ekle", "", f"PDF ve resimler (*.pdf {RESIM_TURU})")[0]
        if yollar:
            self.dosyalari_ekle(yollar)

    def dosyalari_ekle(self, yollar):
        """PDF'lerin sayfalarını, resimleri de birer sayfa olarak seçili sayfanın arkasına ekler."""
        yeni, acilan = [], []

        def f():
            for y in map(Path, yollar):
                if y.suffix.lower() == ".pdf":
                    k = self._kaynak_ac(y)
                    if k:
                        yeni.extend(k.sayfalar())
                        acilan.append(y)
                else:
                    yeni.append(pdf.resimden_sayfa(resim_oku(y)))
        if self._dene("Eklenemedi", f) and yeni:
            if not self.sayfalar:
                self.kaynak_yollar = []
            self.kaynak_yollar += acilan
            self._araya(yeni)
            self.bildir(f"{len(yeni)} sayfa eklendi.")
            self.bildirim_sure.start()

    def tara(self, yollar=None):
        """Kâğıdın fotoğraflarını düzeltip temizler, her birini sayfa yapar."""
        from taramapencere import TaramaPenceresi
        yollar = yollar or QFileDialog.getOpenFileNames(self, "Belgenin fotoğraflarını seç", "", f"Resimler ({RESIM_TURU})")[0]
        if not yollar:
            return
        d = TaramaPenceresi(self, yollar)
        if d.exec_() == QDialog.Accepted:
            self._araya([pdf.resimden_sayfa(im, max(im.width(), im.height()) * 72 / max(pdf.A4)) for im in d.sayfalar])
            self.bildir(f"✓ {len(d.sayfalar)} sayfa tarandı")
            self.bildirim_sure.start()

    def resim_al(self, im, ad):
        """Başka modülden gelen iş yeni sayfa olur."""
        self._araya([pdf.resimden_sayfa(im)])

    def dragEnterEvent(self, e):
        L = e.mimeData().urls()
        if L and all(u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in {".pdf", *dosya.UZANTILAR} for u in L):
            e.acceptProposedAction()

    def dropEvent(self, e):
        yollar = [u.toLocalFile() for u in e.mimeData().urls()]
        if not self.sayfalar and len(yollar) == 1 and yollar[0].lower().endswith(".pdf"):
            self.proje_yukle(yollar[0])
        else:
            self.dosyalari_ekle(yollar)

    def _hedef_sor(self, baslik, ek, tur, uzanti):
        """Yazılacak dosyayı sorar; açılan dosyalardan birinin üstüne yazdırmaz."""
        ilk = self.kaynak_yollar[0].parent if self.kaynak_yollar else Path.home()
        yol = QFileDialog.getSaveFileName(self, baslik, str(dosya.bos_ad(ilk / f"{Path(self.ad).stem}{ek}{uzanti}")), tur)[0]
        if not yol:
            return None
        yol = Path(yol) if yol.lower().endswith(uzanti) else Path(yol + uzanti)
        if any(y.exists() and yol.exists() and y.samefile(yol) for y in self.kaynak_yollar):
            QMessageBox.warning(self, baslik, "Açtığın PDF'in üstüne yazılmaz ki özgün hâli kaybolmasın. Başka bir ad ver.")
            return None
        return yol

    def parola_sor(self):
        d = ParolaPenceresi(self, self.parola)
        if d.exec_() == QDialog.Accepted and d.parola() != self.parola:
            self.parola, self.kayitli, self.anahtar = d.parola(), -1, None
            self._yenile()
            self._bilgi("Kaydettiğin PDF bu parolayla açılacak." if self.parola else "Kaydettiğin PDF'te parola olmayacak.")

    def _pdf(self, sayfalar, kucuk=0):
        b = pdf.yaz(sayfalar, kucuk)
        return pdfparola.sifrele(b, self.parola) if self.parola else b

    def kaydet(self, farkli=False):
        self.s.alan_bitir()
        yol = Path(self.proje) if self.proje and not farkli else self._hedef_sor("PDF olarak kaydet", "_duzenli", "PDF (*.pdf)", ".pdf")
        if not yol or not self._dene("Kaydedilemedi", lambda: dosya.bayt_yaz(yol, self._pdf(self.sayfalar))):
            return False
        self.proje, self.kayitli, self.anahtar = str(yol), self.sira, None
        self.kurtarma_sil()
        self._yenile()
        self.bildir(f"✓ Kaydedildi: {yol.name}", yol)
        return True

    proje_kaydet = kaydet  # öbür modüllerdeki adı

    def disa_aktar(self):
        self.s.alan_bitir()
        d = AktarPenceresi(self, len(self.sayfalar), self.secili_sayfalar())
        if d.exec_() != QDialog.Accepted:
            return
        b = d.bicim.currentIndex()
        uzanti = (".pdf", ".pdf", ".png", ".jpg", ".txt", ".png")[b]
        yol = self._hedef_sor("Dışa aktar", ("", "", "", "", "", "_gorsel")[b], f"Dosya (*{uzanti})", uzanti)
        if yol:
            self.aktar(yol, b, d.sayfalar, d.kac.value(), d.KUCUKLUK[d.kucuk.currentText()], int(d.dpi.currentText().split()[0]))

    def aktar(self, yol, bicim, siralar, kac=1, kucuk=0, dpi=150):
        """bicim: AktarPenceresi.BICIMLER'deki sıra. Birden çok dosya çıkacaksa adın sonuna numara eklenir."""
        sayfalar, yazilan = [self.sayfalar[i] for i in siralar], []

        def yollar(n):
            L = [yol] if n == 1 else [yol.with_name(f"{yol.stem}-{i:0{len(str(n))}d}{yol.suffix}") for i in range(1, n + 1)]
            var = [y for y in L if y.exists()] if n > 1 else []
            if var or any(k.exists() and y.exists() and k.samefile(y) for k in self.kaynak_yollar for y in L):
                raise OSError(f"{(var or L)[0].name} zaten var. Başka bir ad ver.")
            return L

        def f():
            if bicim < 2:
                g = [sayfalar] if bicim == 0 else [sayfalar[i:i + kac] for i in range(0, len(sayfalar), kac)]
                isler = [lambda s=s: self._pdf(s, kucuk) for s in g]
            elif bicim < 4:
                isler = [lambda s=s: self._resim_bayt(pdf.sayfa_resmi(s, dpi / 72), yol.suffix, dpi) for s in sayfalar]
            elif bicim == 4:
                metin = "\n\n".join(self.sayfa_metni(s) for s in sayfalar).strip()
                if not metin:
                    raise ValueError("Bu sayfalarda yazı yok. Taranmış sayfadaki yazı resimdir.")
                isler = [lambda: metin.encode("utf-8-sig")]
            else:
                isler = [lambda s=s, y=y: self._resim_bayt(s.kaynak.gorsel(s.no, y), ".png", 0) for s in sayfalar if s.kaynak
                         for y, r in s.kaynak.gorseller(s.no) if y not in s.silinen and not any(r.intersects(k) for k in pdf.kapali_yerler(s, False))]
                if not isler:
                    raise ValueError("Bu sayfalarda görsel yok.")
            for y, is_ in zip(yollar(len(isler)), isler):
                dosya.bayt_yaz(y, is_())
                yazilan.append(y)
        if self._dene("Dışa aktarılamadı", f):
            boyut = sum(y.stat().st_size for y in yazilan) / 1e6
            self.bildir(f"✓ Aktarıldı: {yazilan[0].name}" + (f" ve {len(yazilan) - 1} dosya daha" if len(yazilan) > 1 else "") + f" ({boyut:.1f} MB)", yazilan[0])

    @staticmethod
    def _resim_bayt(im, uzanti, dpi):
        if dpi:
            im.setDotsPerMeterX(round(dpi / 0.0254))
            im.setDotsPerMeterY(round(dpi / 0.0254))
        t = QBuffer()
        t.open(QBuffer.WriteOnly)
        if not im.save(t, "PNG" if uzanti == ".png" else "JPEG", -1 if uzanti == ".png" else 92):
            raise OSError("Resim yazılamadı.")
        return bytes(t.data())

    @staticmethod
    def sayfa_metni(s):
        """Sayfadaki yazı; kaldırılan satırlar sayılmaz, eklenenler sona gelir."""
        eklenen = "\n".join(e["metin"] for e in pdf.gorunen_yazilar(s))
        if not s.kaynak:
            return eklenen
        metin, kutular = s.kaynak.harfler(s.no)
        kapali = pdf.kapali_yerler(s)
        metin = "".join(m for m, k in zip(metin, kutular) if not k or not any(r.contains(k.center()) for r in kapali))
        return "\n".join(filter(None, (metin.strip(), eklenen)))

    # --- önizleme ve başka modüller ---

    def _onizlenen(self, dpi=GONDER_DPI):
        self.s.alan_bitir()
        return self.ad, lambda i: pdf.sayfa_resmi(self.sayfalar[i], dpi / 72), len(self.sayfalar), self.s.yer, dpi

    def onizle(self):
        Onizleme(self, *self._onizlenen()).exec_()

    def _basilacak(self):
        return self._onizlenen(300)

    def gonder(self, hedef):
        im = []
        if self._dene("Gönderilemedi", lambda: im.append(pdf.sayfa_resmi(self.sayfalar[self.s.yer], GONDER_DPI / 72))):
            self.resim_gonderildi.emit(hedef, im[0], f"{Path(self.ad).stem} {self.s.yer + 1}")

    def resim_yaz(self, yol, im):
        dosya.bayt_yaz(yol, self._resim_bayt(im, ".png", GONDER_DPI))

    def kaydedilmemis(self):
        return bool(self.sayfalar) and self.sira != self.kayitli

    def ozet(self):
        if not self.sayfalar:
            return None
        d = self.kaydedilmemis()
        return {"ad": self.ad, "uyari": d, "durum": "Kaydedilmedi" if d else "Kaydedildi" if self.proje else "Değişiklik yok"}

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        if not self.kaydedilmemis():
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "PDF'teki değişiklikler kaydedilmedi.", parent=self)
        kaydet = k.addButton("PDF olarak kaydet", QMessageBox.AcceptRole)
        at = k.addButton("Kaydetme", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return self.kaydet() if k.clickedButton() is kaydet else k.clickedButton() is at

    def kurtarma_yaz(self):
        """Kaydedilmemiş işi arka planda ayrı dosyaya yazar; program çökerse açılışta geri gelir."""
        L = self.sayfalar
        if self.kurtar_isci and self.kaydedilmemis() and L is not self.kurtarilan:
            self.kurtarilan = L
            self.kurtar_isci.ekle("", lambda: dosya.bayt_yaz(self.kurtarma, pdf.taslak_yaz(L)))

    def kurtar(self):
        """Ara kaydı kaydedilmemiş iş olarak açar; parolalı PDF'in parolası yeniden sorulur."""
        parolalar = []

        def ac(bayt, ad):
            k = self._kaynak(bayt, ad, f"{ad}.pdf")
            if k and k.parola:
                parolalar.append(k.parola)
            return k
        L = pdf.taslak_oku(self.kurtarma.read_bytes(), ac)
        if not L:
            raise ValueError("Ara kayıtta açılabilen sayfa kalmadı.")
        self._baslat(L, "Kurtarılan belge", degisti=True)
        self.parola = parolalar[0] if parolalar else None
        self.kurtarma_yaz()

    def belge_birak(self):
        self.kaynak_yollar = []
        self.kucuk_isci.bosalt()
        self._baslat((), "Yeni belge")

    def bitir(self):
        """Tayf kapanıyor: arka plandaki çizimler durur."""
        for i in (self.kucuk_isci, self.s.isci):
            i.bosalt()
            i.kapat()

    def ornek_ac(self):
        """Eğitim için iki sayfalık küçük bir belge; açık belge yokken kullanılır."""
        def yazi(metin, y, punto, **d):
            return pdf.yazi_olc(pdf.ek("yazi", 60, y, metin=metin, **{**STIL["yazi"], "font": "Poppins", "punto": punto, "genis": 475, **d}))
        s = pdf.Sayfa(None, 0, *pdf.A4)
        bayt = pdf.yaz([s._replace(ekler=(yazi("Gezi planı", 60, 30, kalin=True), yazi("Cumartesi sabah 9'da buluşuyoruz.", 130, 14),
                                          yazi("Yanına su, şapka ve rahat ayakkabı al.", 160, 14), yazi("Onaylayan:", 640, 12))),
                        s._replace(ekler=(yazi("Notlar", 60, 30, kalin=True),))])
        self._baslat(pdf.Kaynak(bayt, "örnek.pdf").sayfalar(), "örnek.pdf")

    def egitim(self):
        from egitim import pdf_egitimi
        pdf_egitimi(self)
