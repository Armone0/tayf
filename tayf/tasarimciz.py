# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay: hazır tasarımla başlanan bölüm. Belge, sayfa, katman ve geçmiş altyapısı Ulukayın ile ortaktır; burada solda hazır
malzeme, altta sayfa şeridi ve yazının hızlı ayarları vardır. Malzemenin kendisi tasarim.py ve tasarimsablon.py içindedir."""
import json
import re
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QCursor, QFont, QFontMetricsF, QIcon, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTextCursor, QTransform
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QButtonGroup, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
                             QDockWidget, QFileDialog, QFontComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                             QPlainTextEdit, QProgressDialog, QPushButton, QScrollArea, QSpinBox, QStackedWidget, QToolBar, QVBoxLayout, QWidget)

import dil
import dosya
import tasarim as T
import tasarimal
import tema
import yaziefekt
from arsiv import duz
from duzen import DuzenTuvali, kutusu
from katman import Katman, resim_oku, taban
from parcalar import VURGU, Kaydirici, kart
from sayfa import EN_COK, KUTU, Metin, Sayfa, SayfaTuvali, belge_oku
from tasarimhareket import HareketBolumu
from tasarimmarka import MarkaBolumu
from tasarimmockup import MockupBolumu
from tasarimparca import TASI, Izgara, Kutucuk, Solma, ciz
from tasarimsablon import SABLONLAR

PANEL_EN = 300
SAG_EN = 326
AD_EN = 86  # yan panellerde adların genişliği; yanlarındaki kutular aynı çizgide başlar
EN_COK_FOTO = 40


class BoyutPenceresi(QDialog):
    """Hazır boyutlar ve elle giriş."""

    def __init__(self, ebeveyn, baslik, aciklama, w, h, dpi):
        super().__init__(ebeveyn)
        self.setWindowTitle(baslik)
        self.resize(420, 560)
        self.dpi = dpi
        d = QVBoxLayout(self)
        d.setSpacing(10)
        d.addWidget(QLabel(aciklama, wordWrap=True))
        self.liste = QListWidget(objectName="maskeler")
        self.liste.setAccessibleName("Hazır boyutlar")
        self.liste.setIconSize(QSize(30, 30))
        for ad, _, bw, bh, bdpi in T.BOYUTLAR:
            r = QPixmap(60, 60)
            r.fill(Qt.transparent)
            c = QPainter(r)
            c.setRenderHint(QPainter.Antialiasing)
            o = 50 / max(bw, bh)
            c.setPen(QPen(QColor(tema.YAZI2), 3))
            c.drawRoundedRect(QRectF(30 - bw * o / 2, 30 - bh * o / 2, bw * o, bh * o), 4, 4)
            c.end()
            i = QListWidgetItem(QIcon(r), f"{ad}\n{bw} x {bh}")
            i.setData(Qt.UserRole, (bw, bh, bdpi))
            self.liste.addItem(i)
        d.addWidget(self.liste)
        s = QHBoxLayout()
        self.en, self.boy = QSpinBox(), QSpinBox()
        for ad, o, v in (("Genişlik", self.en, w), ("Yükseklik", self.boy, h)):
            o.setRange(50, 12000)
            o.setSuffix(" px")
            o.setValue(v)
            o.setAccessibleName(ad)
            o.valueChanged.connect(self._elle)
            s.addWidget(QLabel(ad, objectName="ad"))
            s.addWidget(o, 1)
        d.addLayout(s)
        k = QDialogButtonBox()
        k.addButton("Tamam", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        d.addWidget(k)
        self.liste.setCurrentRow(next((i for i, b in enumerate(T.BOYUTLAR) if b[2:] == (w, h, dpi)), -1))
        self.liste.currentItemChanged.connect(self._sec)
        self.liste.itemDoubleClicked.connect(lambda _: self.accept())

    def _sec(self, i, _=None):
        if i:
            w, h, self.dpi = i.data(Qt.UserRole)
            for o, v in ((self.en, w), (self.boy, h)):
                o.blockSignals(True)
                o.setValue(v)
                o.blockSignals(False)

    def _elle(self):
        self.liste.blockSignals(True)
        self.liste.setCurrentRow(-1)
        self.liste.blockSignals(False)

    def deger(self):
        return self.en.value(), self.boy.value(), self.dpi


class RaporPenceresi(QDialog):
    """İçe aktarılan dosyadan eksik ya da farklı gelenlerin listesi; başkasına göndermek için kopyalanır."""

    def __init__(self, ebeveyn, ad, ozet, eksikler):
        super().__init__(ebeveyn)
        self.setWindowTitle("İçe aktarıldı")
        self.resize(560, 380)
        d = QVBoxLayout(self)
        d.setSpacing(10)
        d.addWidget(QLabel(f"{ozet} geldi.", objectName="altbaslik"))
        d.addWidget(QLabel("Şunlar eksik ya da farklı geldi. Tasarımı özgün dosyasıyla karşılaştır:", wordWrap=True))
        self.liste = QPlainTextEdit("\n".join(f"• {x}" for x in eksikler), readOnly=True)
        self.liste.setAccessibleName("Eksik ya da farklı gelenler")
        d.addWidget(self.liste)
        k = QDialogButtonBox()
        self.kopya = k.addButton("Listeyi kopyala", QDialogButtonBox.ActionRole)
        self.kopya.setAutoDefault(False)
        k.addButton("Tamam", QDialogButtonBox.AcceptRole).setDefault(True)
        k.accepted.connect(self.accept)

        def kopyala():
            QApplication.clipboard().setText(f"{ad}: {ozet}\n{self.liste.toPlainText()}")
            self.kopya.setText("Kopyalandı")
        self.kopya.clicked.connect(kopyala)
        d.addWidget(k)


# ---------- tuvalin üstünde yazma ----------

def _uz(metin):
    """Qt'nin saydığı uzunluk: emoji iki birimdir."""
    return len(metin.encode("utf-16-le")) // 2


def _satirlar(k):
    """Yazının satırları: (metindeki başlangıcı, satır). Düzen değişene kadar geçerli."""
    k.duzen()
    bas = 0
    for parca, d in zip(k.yazi["metin"].split("\n"), k._kucuk["duzen"][3]):
        for i in range(d.lineCount()):
            yield bas, d.lineAt(i)
        bas += _uz(parca) + 1


def imlec_yeri(k, yer, son=None):
    """yer'deki imlecin ya da yer ile son arasındaki seçimin dikdörtgenleri, katmanın kendi koordinatında."""
    r, pay = [], k._pay()
    for bas, s in _satirlar(k):
        ilk, bitis = bas + s.textStart(), bas + s.textStart() + s.textLength()
        a, b = max(yer, ilk), min(yer if son is None else son, bitis)
        if a > b or son is not None and a == b:
            continue
        x, x2 = (s.cursorToX(v - bas)[0] for v in (a, b))
        yeni = QRectF(min(x, x2) + pay, s.y() + pay, abs(x2 - x), s.height())
        r = [yeni] if son is None else [*r, yeni]  # satır sonundaki imleç alt satırın başında görünür
    return r


def imlec_bul(k, p):
    """Katman koordinatındaki noktaya en yakın harf arasının metindeki yeri."""
    pay = k._pay()
    bas, s = min(_satirlar(k), key=lambda t: max(t[1].y() - (p.y() - pay), p.y() - pay - t[1].y() - t[1].height(), 0))
    return bas + s.xToCursor(p.x() - pay)


class MetinKutusu(QPlainTextEdit):
    """Sağdaki metin kutusu. Odak buradayken imleç ve seçim tuvaldeki yazının üstünde de görünür."""
    odak = pyqtSignal(bool)
    birak = pyqtSignal()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.odak.emit(True)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason):
            self.odak.emit(False)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.birak.emit()
        else:
            super().keyPressEvent(e)


# ---------- tuval ----------

class TasarimTuvali(SayfaTuvali):
    """Köşeden çekince yazı büyür, yandaki tutamaçtan çekince yazının genişliği değişir. Boş yere tıklamak seçimi bırakır.
    kutu: sağdaki metin kutusu; yaziliyor iken tuvale tıklamak imleci koyar, sürüklemek harf seçer."""
    kutu, yaziliyor, harf_sec = None, False, False
    yazma_bitti = pyqtSignal()

    def yazma(self, ac):
        self.yaziliyor = ac
        self.setFocusPolicy(Qt.NoFocus if ac else Qt.StrongFocus)  # tıklamak odağı metin kutusundan almasın
        self.update()

    def _yazilan(self):
        return self._yazi_kutusu() if self.yaziliyor and self.kutu else None

    def _imlec_koy(self, k, pos, sec=False):
        c = self.kutu.textCursor()
        c.setPosition(imlec_bul(k, k.matris().inverted()[0].map(self.tuvale(pos))), QTextCursor.KeepAnchor if sec else QTextCursor.MoveAnchor)
        self.kutu.setTextCursor(c)
        self.update()

    def _yazi_kutusu(self):
        s = self.oynayan() if self.arac == "tasi" else []
        return s[0] if len(s) == 1 and isinstance(s[0], Metin) and s[0].kutulu() else None

    def _tutamaclar(self):
        kose, t = super()._tutamaclar()
        k = self._yazi_kutusu()
        if kose and k:
            sol, sag = (kose[0] + kose[3]) / 2, (kose[1] + kose[2]) / 2
            d = kose[3] - kose[0]
            if (d.x() ** 2 + d.y() ** 2) ** 0.5 < 48:  # alçak yazıda köşe tutamaçlarıyla karışmasın
                e = sag - sol
                e *= 14 / ((e.x() ** 2 + e.y() ** 2) ** 0.5 or 1)
                sol, sag = sol - e, sag + e
            t = {**t, "en": [sol, sag]}
        return kose, t

    def ust_ciz(self, c, T_):
        self._tasanlari_ciz(c, T_)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.w:
            c = QPainter(self)
            c.setRenderHint(QPainter.Antialiasing)
            c.setPen(QPen(VURGU, 1.3))
            c.setBrush(Qt.white)
            aci = self._yazi_kutusu().aci if self._yazi_kutusu() else 0
            k = self._yazilan()
            if k:
                i, M = self.kutu.textCursor(), k.matris() * self.gorunus()
                if i.hasSelection():
                    renk = QColor(VURGU)
                    renk.setAlpha(90)
                    for r in imlec_yeri(k, i.selectionStart(), i.selectionEnd()):
                        yol = QPainterPath()
                        yol.addPolygon(M.map(QPolygonF(r)))
                        c.fillPath(yol, renk)
                else:
                    c.setPen(QPen(VURGU, 2))
                    for r in imlec_yeri(k, i.position()):
                        c.drawLine(M.map(r.topLeft()), M.map(r.bottomLeft()))
                    c.setPen(QPen(VURGU, 1.3))
            for q in self.tutamaclar()[1].get("en", ()):
                c.save()
                c.translate(q)
                c.rotate(aci)
                c.drawRoundedRect(QRectF(-3, -8, 6, 16), 3, 3)
                c.restore()

    def mousePressEvent(self, e):
        k = self._yazilan()
        if k and e.button() == Qt.LeftButton and self._tutulan_yer(e.localPos()) == "tasi":
            if k.isabet(self.tuvale(e.localPos()), 0):
                self.harf_sec = True
                self._imlec_koy(k, e.localPos(), bool(e.modifiers() & Qt.ShiftModifier))
                return
            self.yazma_bitti.emit()
        super().mousePressEvent(e)
        if self.tut == "en":
            k = self.tutulan
            w, h = k.boyut()
            q = k.matris().inverted()[0].map(self.basla[0])
            self.yon = 1 if q.x() > w / 2 else -1
            self.karsi = k.matris().map(QPointF(0 if self.yon > 0 else w, 0))  # öteki yandaki üst köşe yerinde kalır
            self.tutus = k.matris().map(QPointF(w if self.yon > 0 else 0, q.y())) - self.basla[0]
        elif self.tut == "lastik" and not e.modifiers() & Qt.ShiftModifier and self.aktif >= 0:
            self.aktif = -1
            self.tiklandi.emit(-1)

    def mouseDoubleClickEvent(self, e):
        k = self._yazilan()
        if k and e.button() == Qt.LeftButton and k.isabet(self.tuvale(e.localPos()), 0):
            self._imlec_koy(k, e.localPos())
            c = self.kutu.textCursor()
            c.select(QTextCursor.WordUnderCursor)
            self.kutu.setTextCursor(c)
        else:
            super().mouseDoubleClickEvent(e)

    def mouseMoveEvent(self, e):
        if self.harf_sec:
            k = self._yazilan()
            if k:
                self._imlec_koy(k, e.localPos(), True)
            return
        if self.tut != "en":
            DuzenTuvali.mouseMoveEvent(self, e)  # Ulukayın'da köşe kutuyu büyütür, burada yazıyı
            return
        k = self.tutulan
        M = QTransform().rotate(k.aci).scale(k.olcek, k.olcek)
        d, pay = M.inverted()[0].map(self.tuvale(e.localPos()) + self.tutus - self.karsi), 2 * k._pay()
        k.yazi["en"] = min(max(d.x() * self.yon - pay, k.yazi["boy"]), 30000)
        k.degisti()
        yuksekligi_uydur(k)
        w, h = k.boyut()
        orta = self.karsi + M.map(QPointF(w / 2 * self.yon, h / 2))
        k.x, k.y = orta.x(), orta.y()
        self.update()

    def mouseReleaseEvent(self, e):
        if self.harf_sec:
            self.harf_sec = False
        elif self.tut == "en":
            self.tut = self.tutulan = self.toplu = None
            self.bitti.emit("tasi")
        else:
            super().mouseReleaseEvent(e)


def yuksekligi_uydur(k):
    k.yazi["yuk"] = min(-(-k.duzen()[1] // 1), 30000)
    k.degisti()


# ---------- pencere ----------

class Tasarim(MarkaBolumu, HareketBolumu, MockupBolumu, Sayfa):
    AD, BOLUM = "Umay", 7
    UZANTI, TUR, SAHNE = ".tds", "Tasarım (*.tds)", TasarimTuvali
    VARSAYILAN, CIKTI = T.bilgi(1080, 1350), ("png", "jpg", "pdf")
    GONDER = (("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"), ("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"),
              ("Ülgen'deki işe katman olarak", "katman", "yeni"), ("Mergen'e, piksel çizim olarak", "piksel", "pikseller"),
              ("Akana'daki tahtaya", "tahta", "tahta"), ("Bitig'deki PDF'e, yeni sayfa olarak", "pdf", "metin_duzenle"),
              ("Mockup'a: ürünün üstünde göster", "mockup", "mockup"))
    BOS_LISTE = "Henüz öğe yok."
    BOLUMLER = (("sablon", "Şablon", "sablon"), ("oge", "Öğe", "ogeler"), ("yazi", "Yazı", "yazi"), ("foto", "Fotoğraf", "ac"),
                ("zemin", "Zemin", "zemin"), ("renk", "Renk", "palet"),
                ("marka", "Marka", "bayrak"), ("hareket", "Hareket", "cal"), ("mockup", "Mockup", "mockup"))

    # --- paneller ---

    def _panel_kur(self):
        self.fotolar, self.acik_bolum, self.sayfa_i, self.klasor_ice, self.itme = [], None, {}, "", None
        self.foto_okundu = False
        super()._panel_kur()
        self.islem_d[0].setText("Tek şekil")
        self.islem_d[0].setToolTip("Seçili şekillerden tek renkli tek şekil yapar. Renkleri ayrı kalsın istiyorsan Grupla'yı kullan.")
        self.kutu_panel.setParent(self.panel)  # Ulukayın'ın kutu ayarları burada görünmez, yerine yazi_panel
        self.kutu_panel.hide()
        self._yazi_paneli()
        self._sag_duzeni()
        self.yigin = QStackedWidget()
        self.yigin.setFixedWidth(PANEL_EN)

    def _sag_duzeni(self):
        """Sağ panelin Umay'daki görünüşü: yazı ayarları üstte, adlar ve kutular aynı hizada, seçim yokken kısa açıklama."""
        ic = self.secili_ic
        ic.insertWidget(ic.indexOf(self.yer_panel), self.yazi_panel)
        for o in self.ozellikler.findChildren(Kaydirici):
            o.yasla(AD_EN)
        self.karisim_satir.findChild(QLabel, "ad").setFixedWidth(AD_EN)
        self.secimsiz = QLabel("Bir öğeye tıkla, ayarları burada açılsın.", objectName="ipucu", alignment=Qt.AlignCenter, wordWrap=True)
        self.secimsiz.setContentsMargins(20, 28, 20, 28)
        self.ozellikler.layout().insertWidget(0, self.secimsiz)
        self.panel_alan.setMinimumWidth(SAG_EN)
        self.panel.layout().setSpacing(8)
        Solma(self.panel_alan)

    def _ozet_goster(self):
        super()._ozet_goster()
        self.secimsiz.setVisible(bool(self.s.w) and not self.s.secililer())

    def _arac(self, ad):
        super()._arac(ad)
        self.secenek.setVisible(ad != "tasi")  # araçlar menüde durur; şerit yalnız biri seçilince çıkar

    def _yazi_paneli(self):
        f = kart(self.secili_ic, "Yazı")
        self.yazi_panel = f.parentWidget()
        f.setSpacing(6)
        self.y_metin = self.s.kutu = MetinKutusu()
        self.y_metin.setPlaceholderText("Yazını buraya ya da tuvalin üstüne yaz")
        self.y_metin.odak.connect(self.s.yazma)
        self.y_metin.cursorPositionChanged.connect(self.s.update)
        self.y_metin.selectionChanged.connect(self.s.update)
        self.y_metin.birak.connect(self._yazma_bitir)
        self.s.yazma_bitti.connect(self._yazma_bitir)
        self.y_metin.setFixedHeight(34)
        self.y_metin.document().documentLayout().documentSizeChanged.connect(  # içeriği kadar uzar
            lambda b: self.y_metin.setFixedHeight(min(max(34, round(b.height() * self.y_metin.fontMetrics().lineSpacing()) + 18), 130)))
        self.y_metin.setTabChangesFocus(True)
        self.y_metin.setAccessibleName("Metin")
        self.y_metin.textChanged.connect(lambda: self._yazi_yaz(metin=self.y_metin.toPlainText()))
        self.y_font = QFontComboBox()
        self.y_font.setAccessibleName("Yazı tipi")
        self.y_font.currentFontChanged.connect(lambda y: self._yazi_yaz(font=y.family()))
        self.y_boy = QSpinBox()
        self.y_boy.setRange(4, 5000)
        self.y_boy.setSuffix(" px")
        self.y_boy.setKeyboardTracking(False)
        self.y_boy.setAccessibleName("Yazı boyu")
        self.y_boy.valueChanged.connect(lambda v: self._yazi_yaz(gorunen_boy=v))
        f.addWidget(self.y_metin)
        f.addWidget(self.y_font)
        s = QHBoxLayout()
        s.setSpacing(4)
        s.addWidget(self.y_boy, 1)

        def dugme(yazi, simge, ipucu):
            b = QPushButton(tema.simge(simge) if simge else QIcon(), yazi, checkable=True)
            b.setFixedWidth(30)
            b.setStyleSheet("padding: 5px 2px")
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            s.addWidget(b)
            return b
        self.y_kalin, self.y_italik = dugme(dil.c("K", "kalin"), None, "Kalın"), dugme(dil.c("İ", "italik"), None, "İtalik")
        for b, alan in ((self.y_kalin, "kalin"), (self.y_italik, "italik")):
            y = b.font()
            y.setBold(True)
            y.setItalic(alan == "italik")
            b.setFont(y)
            b.clicked.connect(lambda ac, a=alan: self._yazi_yaz(**{a: ac}))
        self.y_hiza, g = {}, QButtonGroup(self)
        for a, ad in (("sol", "Sola yasla"), ("orta", "Ortala"), ("sag", "Sağa yasla"), ("iki", "İki yana yasla")):
            b = self.y_hiza[a] = dugme("", f"metin_{a}", ad)
            g.addButton(b)
            b.clicked.connect(lambda _, a=a: self._yazi_yaz(hiza=a))
        f.addLayout(s)
        s = QHBoxLayout()
        s.setSpacing(4)
        self.y_renk = QPushButton(" Yazı rengi")
        self.y_renk.clicked.connect(self._yazi_rengi)
        self.y_efekt = QPushButton("Ayrıntılar...")
        self.y_efekt.setToolTip("Kenar çizgisi ve yazı tipi ekleme")
        self.y_efekt.clicked.connect(lambda: super(Tasarim, self)._yazi_duzenle(self.s.katman()))
        s.addWidget(self.y_renk, 1)
        s.addWidget(self.y_efekt, 1)
        f.addLayout(s)
        self.y_aralik = Kaydirici("Satır aralığı %", 60, 250, 5, 120, arac=True)
        self.y_aralik.degisti.connect(lambda v: self._yazi_yaz(aralik=v))
        f.addWidget(self.y_aralik)
        self.y_harf = Kaydirici("Harf aralığı %", -20, 100, 1, 0, arac=True)
        self.y_harf.degisti.connect(lambda v: self._yazi_yaz(harf=round(v)))
        self.y_kavis = Kaydirici("Kavis", -100, 100, 1, 0, arac=True)
        self.y_kavis.setToolTip("Artı: yukarı kavis · eksi: aşağı kavis · 100: çembere yakın")
        self.y_kavis.degisti.connect(lambda v: self._yazi_yaz(kavis=round(v)))
        f.addWidget(self.y_harf)
        f.addWidget(self.y_kavis)

        def ornek(tur):
            k = T.yazi("Aa", 0, 0, 200, 92, "#ff2bd6" if tur == "neon" else "#eceaf4" if tema.KOYU else "#2747c9", kalin=True)
            k.y = 66
            k.yazi["efekt"] = yaziefekt.yeni(tur, k.yazi["renk"]) if tur else None
            k.degisti()
            return ciz([k], 200, 132, 62, 41, zemin="#15171c" if tur == "neon" else tema.DUGME if not tema.KOYU else "#4c4c56" if tur in ("golge", "kalkik") else "#2c2c31")
        self.efekt_izgara = Izgara("Efekt", 4, [self._turlu(Kutucuk(ad, lambda t=tur: ornek(t), lambda _, t=tur: self.efekt_sec(t), 66, 43, True, pay=0, birak=False), tur)
                                                for tur, ad in ((None, "Yok"), *((t, a[0]) for t, a in yaziefekt.TURLER.items()))], 6, kartli=False)
        f.addWidget(self.efekt_izgara)
        f.addWidget(self.efekt_panel)  # öbür modüllerin Yazı görünüşü kartından
        self.secili_ic.insertWidget(self.secili_ic.indexOf(self.vektor_panel), self.yazi_panel)

    def _sayfa_paneli(self):
        """Ulukayın'ın sayfa listesi, tuvalin altında yatay şerit olarak."""
        self.ana_d = QPushButton(tema.simge("katmanlar"), " Her sayfada", checkable=True)
        self.ana_d.setToolTip("Logo, sayfa numarası gibi bütün sayfalarda üstte duracak öğeleri düzenle; yeniden basınca sayfaya döner")
        self.ana_d.clicked.connect(lambda: self.sayfaya_git(-1 if self.yer >= 0 else 0))
        self.sayfa_kap = QWidget()
        self.sayfa_kap.setFixedHeight(104)
        d = QHBoxLayout(self.sayfa_kap)
        d.setContentsMargins(8, 6, 8, 6)
        self.sayfa_liste = QListWidget(objectName="serit")
        self.sayfa_liste.setStyleSheet("border: none")
        self.sayfa_liste.setFlow(QListWidget.LeftToRight)
        self.sayfa_liste.setIconSize(QSize(100, 62))
        self.sayfa_liste.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sayfa_liste.setAccessibleName("Sayfalar")
        self.sayfa_liste.currentRowChanged.connect(lambda i: i >= 0 and self.sayfaya_git(i))
        d.addWidget(self.sayfa_liste, 1000)
        s = QHBoxLayout()
        s.setSpacing(4)
        self._sayfa_dugmeleri(s)
        yeni = s.itemAt(0).widget()
        for i, r in ((2, "sola_ok"), (3, "saga_ok")):  # şerit yatay
            s.itemAt(i).widget().setIcon(tema.simge(r))
        s.removeWidget(yeni)
        d.insertWidget(1, yeni)  # son sayfanın yanında
        d.addStretch(1)
        d.addWidget(self.ana_d)
        d.addLayout(s)
        dok = QDockWidget("Sayfalar", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(self.sayfa_kap)
        self.addDockWidget(Qt.BottomDockWidgetArea, dok)
        self.setCorner(Qt.BottomLeftCorner, Qt.LeftDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.RightDockWidgetArea)

    def _menu_kur(self):
        super()._menu_kur()
        e = {x.text(): x for x in self.findChildren(QAction)}
        for eski, yeni in (("Yeni belge...", "Yeni tasarım..."), ("Belge aç...", "Tasarım aç..."), ("Sayfa eğitimi", "Tasarım eğitimi"),
                           ("Belge ayarları...", "Boyutu değiştir...")):
            e[eski].setText(yeni)
            e[eski].setToolTip(yeni.rstrip(".") + (f" ({e[eski].shortcut().toString()})" if e[eski].shortcut() else ""))
        e["Birleştir"].setText("Tek şekil yap")
        self.e_cikar = QAction("Görselden öğe çıkar...", self)
        self.e_cikar.triggered.connect(self.oge_cikar)
        e["Resmi katman olarak ekle..."].setText("Fotoğraf ekle...")
        e["Resmi katman olarak ekle..."].setIconText(" Fotoğraf ekle")
        e["Ana sayfayı düzenle"].setText("Her sayfada duran öğeleri düzenle")
        self.e_ana_yok = QAction("Bu sayfada onları gösterme", self, checkable=True)
        self.e_ana_yok.triggered.connect(lambda v: self.ana_ver(-1 if v else 0) if self.yer >= 0 else self._ana_yok_goster())
        sayfa_menu = next(m for m in self.findChildren(QMenu) if e["Ana sayfayı düzenle"] in m.actions())
        sayfa_menu.insertAction(sayfa_menu.actions()[sayfa_menu.actions().index(e["Ana sayfayı düzenle"]) + 1], self.e_ana_yok)
        dosya_menu = next(m for m in self.menuBar().findChildren(QMenu) if e["Proje aç..."] in m.actions())
        self.e_ice = QAction("İçe aktar (PowerPoint, PDF)...", self)
        self.e_ice.triggered.connect(lambda: self.ice_aktar())
        dosya_menu.insertAction(dosya_menu.actions()[dosya_menu.actions().index(e["Proje aç..."]) + 1], self.e_ice)
        dosya_menu.insertAction(dosya_menu.actions()[dosya_menu.actions().index(self.e_ice) + 1], self.e_cikar)
        self.e_hareketli = QAction("Hareketli olarak kaydet (GIF, MP4)...", self)
        self.e_hareketli.triggered.connect(self.hareketli_aktar)
        dosya_menu.insertAction(dosya_menu.actions()[dosya_menu.actions().index(e["Dışa aktar..."]) + 1], self.e_hareketli)
        self.removeToolBar(self.arac_cubugu)  # çizim araçları Araçlar menüsünde ve tuşlarında durur
        self.arac_cubugu.hide()
        ray, g, self.e_bolum = QToolBar("Hazır malzeme"), QActionGroup(self), {}
        ray.setObjectName("ray")
        ray.setMovable(False)
        ray.setIconSize(QSize(20, 20))
        ray.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        ray.setContextMenuPolicy(Qt.PreventContextMenu)
        for kod, ad, simge in self.BOLUMLER:
            a = QAction(tema.simge(simge), ad, self, checkable=True)
            g.addAction(a)
            a.triggered.connect(lambda _, k=kod: self.bolum_ac(k))
            ray.addAction(a)
            ray.widgetForAction(a).setObjectName("bolum")
            self.e_bolum[kod] = a
        self.addToolBar(Qt.LeftToolBarArea, ray)
        b = QAction(tema.simge("sigdir"), " Boyut", self)
        b.setToolTip("Tasarımı başka bir boyuta uyarla: gönderiden hikâyeye, sunuma, afişe")
        b.triggered.connect(self.belge_ayarlari)
        self.foto_araclari.append(b)
        self.ust_cubuk.insertAction(next(a for a in self.ust_cubuk.actions() if a.text() == "Önizle"), b)
        self.bolum_ac("sablon")
        dok = QDockWidget("Hazır malzeme", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(self.yigin)
        self.addDockWidget(Qt.LeftDockWidgetArea, dok)

    # --- soldaki bölümler ---

    def bolum_ac(self, kod):
        """Bölüm ilk açılışında kurulur."""
        if kod not in self.sayfa_i:
            ic = QWidget()
            d = QVBoxLayout(ic)
            ic.setFixedWidth(PANEL_EN - 7)  # kaydırma çubuğu çıkınca kartlar oynamasın
            d.setContentsMargins(8, 10, 4, 10)
            d.setSpacing(8)
            getattr(self, f"_{kod}_bolumu")(d)
            d.addStretch(1)
            alan = QScrollArea(widgetResizable=True)
            alan.setFrameShape(QScrollArea.NoFrame)
            alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            alan.setWidget(ic)
            Solma(alan)
            self.sayfa_i[kod] = self.yigin.addWidget(alan)
        self.acik_bolum = kod
        self.yigin.setCurrentIndex(self.sayfa_i[kod])
        self.e_bolum[kod].setChecked(True)
        if kod == "renk":
            self._renkleri_goster()
        elif kod == "mockup":
            self._mockuplari_ciz()

    def _baslik(self, d, metin, aciklama=None):
        s = QVBoxLayout()
        s.setContentsMargins(4, 0, 4, 2)
        s.setSpacing(3)
        s.addWidget(QLabel(metin, objectName="bolumbaslik"))
        if aciklama:
            s.addWidget(QLabel(aciklama, wordWrap=True, objectName="aciklama"))
        d.addLayout(s)

    @staticmethod
    def _satir(d, ad, o):
        """Kartta adı solda duran kutu."""
        s, e = QHBoxLayout(), QLabel(ad, objectName="ad")
        s.setSpacing(4)
        e.setFixedWidth(AD_EN)
        s.addWidget(e)
        s.addWidget(o, 1)
        d.addLayout(s)

    def _sablon_bolumu(self, d):
        self._baslik(d, "Hazır tasarımlar", "Birine tıkla, sonra yazısını ve fotoğrafını değiştir.")
        b = QPushButton(tema.simge("klasor"), " PowerPoint ya da PDF içe aktar...")
        b.setToolTip("Canva'da yaptığın tasarımı da alır: orada Paylaş, İndir, PPTX")
        b.clicked.connect(lambda: self.ice_aktar())
        d.addWidget(b)
        self.kendi_izgara = Izgara("Şablonlarım", 2)
        d.addWidget(self.kendi_izgara)
        d = kart(d, "Şablonlar")
        d.setSpacing(8)
        self.tur = QComboBox()
        self.tur.setAccessibleName("Tasarım türü")
        self.tur.addItems(["Hepsi", *dict.fromkeys(t for _, t, _ in SABLONLAR)])
        d.addWidget(self.tur)

        def resim(uret):
            b = uret()
            return ciz(b["sayfalar"][0], b["bilgi"]["w"], b["bilgi"]["h"], 116, 140, zemin="#ffffff")
        self.sablon_izgara = Izgara(None, 2, [self._turlu(Kutucuk(ad, lambda f=uret: resim(f), lambda q, a=ad, f=uret: self.sablon_koy(f(), a), 128, 152, True, birak=False), tur)
                                              for ad, tur, uret in SABLONLAR])
        d.addWidget(self.sablon_izgara)
        self.tur.currentTextChanged.connect(lambda t: self.sablon_izgara.suz(lambda k: t in ("Hepsi", k.tur)))
        self._sablonlarim()

    @staticmethod
    def _turlu(k, tur):
        k.tur = tur
        return k

    def _sablonlarim(self):
        """Kullanıcının kaydettikleri; sağ tıkla silinir."""
        yollar = sorted(self._sablon_klasoru().glob(f"*{self.UZANTI}")) if self.VERI else []

        def kutucuk(yol):
            def ac(_):
                self._dene("Açılamadı", lambda: self.sablon_koy(belge_oku(yol), yol.stem))

            def resim():
                r = QPixmap(str(yol.with_suffix(".png")))
                return (ciz([], 1, 1, 100, 100, zemin="#ffffff") if r.isNull() else r).scaled(116, 140, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            k = Kutucuk(yol.stem, resim, ac, 128, 152, True, birak=False)
            k.setToolTip(f"{yol.stem}\nSağ tık: sil")
            k.setContextMenuPolicy(Qt.CustomContextMenu)
            k.customContextMenuRequested.connect(lambda _: self._sablon_menusu(yol))
            return k
        self.kendi_izgara.doldur([kutucuk(y) for y in yollar])

    def _sablon_menusu(self, yol):
        m = QMenu(self)
        m.addAction(tema.simge("sil"), "Şablonu sil", lambda: self.sablon_sil(yol))
        m.exec_(QCursor.pos())

    def sablon_sil(self, yol):
        if QMessageBox.question(self, "Şablonu sil", f'"{yol.stem}" şablonu silinsin mi? Geri alınamaz.') != QMessageBox.Yes:
            return

        def sil():
            yol.unlink(missing_ok=True)
            yol.with_suffix(".png").unlink(missing_ok=True)
        self._dene("Silinemedi", sil)
        self._sablonlarim()

    def _oge_bolumu(self, d):
        self._baslik(d, "Öğeler", "Tıkla ya da tasarıma sürükle.")
        self.oge_ara = QLineEdit(placeholderText="Ara: ok, kalp, çerçeve...", clearButtonEnabled=True)
        self.oge_ara.setAccessibleName("Öğe ara")
        self.oge_ara.addAction(tema.simge("ara", tema.YAZI2), QLineEdit.LeadingPosition)
        d.addWidget(self.oge_ara)
        d.addWidget(self._cikar_dugmesi())
        self.oge_izgara = [Izgara("Öğelerim", 4)]
        d.addWidget(self.oge_izgara[0])
        self._ogelerim()
        for tur, ogeler in T.OGELER.items():
            z = Izgara(tur, 4, [Kutucuk(ad, lambda t=tur, a=ad: ciz(T.oge(t, a, 50, 50, 96, tema.YAZI), 100, 100, 46, 46), lambda q, t=tur, a=ad: self.oge_koy(t, a, q), 61, 61)
                                for ad in ogeler])
            self.oge_izgara.append(z)
            d.addWidget(z)
        self.oge_yok = QLabel("Bu adla öğe yok.")
        self.oge_yok.hide()
        d.addWidget(self.oge_yok)
        b = QPushButton("QR kod ekle...")
        b.clicked.connect(self.qr_sec)
        d.addWidget(b)

        def ara(metin):
            m = duz(metin.strip())
            self.oge_yok.setVisible(not sum([z.suz(lambda k: m in duz(dil.ikisi(k.ad))) for z in self.oge_izgara]))
        self.oge_ara.textChanged.connect(ara)

    # --- görselden çıkarılan öğeler ---

    def _cikar_dugmesi(self):
        b = QPushButton(tema.simge("tikla"), " Görselden öğe çıkar...")
        b.setToolTip("Fotoğrafta bir nesneye tıkla, zemini saydam ayrı bir öğe olsun")
        b.clicked.connect(self.oge_cikar)
        return b

    def _oge_klasoru(self):
        d = self.VERI / "ogelerim"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _ogelerim(self):
        """Çıkarılıp saklananlar, en yenisi başta; sağ tıkla silinir."""
        yollar = sorted(self._oge_klasoru().glob("*.png"), key=lambda y: y.stat().st_mtime_ns, reverse=True) if self.VERI else []

        def kutucuk(yol):
            k = Kutucuk(yol.stem, lambda: self._kucuk_foto(str(yol), 92), lambda q: self.kendi_oge(yol, q), 61, 61)
            k.setToolTip(f"{yol.stem}\nSağ tık: sil")
            k.setContextMenuPolicy(Qt.CustomContextMenu)
            k.customContextMenuRequested.connect(lambda _: self._oge_menusu(yol))
            return k
        self.oge_izgara[0].doldur([kutucuk(y) for y in yollar])

    def _oge_menusu(self, yol):
        m = QMenu(self)
        m.addAction(tema.simge("sil"), "Öğelerimden sil", lambda: self.oge_sil(yol))
        m.exec_(QCursor.pos())

    def oge_sil(self, yol):
        if QMessageBox.question(self, "Öğeyi sil", f'"{yol.stem}" Öğelerim\'den silinsin mi? Tasarımlarındaki kopyaları kalır.') == QMessageBox.Yes:
            self._dene("Silinemedi", lambda: yol.unlink(missing_ok=True))
            self._ogelerim()

    def kendi_oge(self, yol, q=None):
        self._dene("Eklenemedi", lambda: self._resim_koy(resim_oku(yol), yol.stem, q))

    def oge_cikar(self):
        """Seçili resimden, resim seçili değilse sorulan dosyadan. Kaynak değişmez; çıkan öğe tasarıma konur ve Öğelerim'de saklanır."""
        from ogecikar import CikarPenceresi
        foto = self._secili_ya_da_dosya("Öğe çıkarılacak fotoğrafı seç")
        if not foto:
            return
        im, ad = foto
        p = CikarPenceresi(self, im)
        if p.exec_() == QDialog.Accepted:
            self.oge_al(p.sonuc, ad)

    def oge_al(self, im, ad):
        ad = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", ad).strip(" .")[:60] or "Öğe"
        if self.VERI:
            def sakla():
                yol = dosya.bos_ad(self._oge_klasoru() / f"{ad}.png")
                if not im.save(str(yol)):
                    raise OSError(f"Yazılamadı: {yol}")
            self._dene("Öğe saklanamadı", sakla)
            if "oge" in self.sayfa_i:
                self._ogelerim()
        self._resim_koy(im, ad, None)
        self.bildir("✓ Öğe tasarıma eklendi, Öğe bölümündeki Öğelerim'de de duruyor." if self.VERI else "✓ Öğe tasarıma eklendi.")

    def _yazi_bolumu(self, d):
        self._baslik(d, "Yazı ekle", "Yazdıktan sonra sağdan tipini ve rengini değiştir.")
        sayfa, d = d, kart(d, "Boş yazı")
        d.setSpacing(6)
        for ad, boy, kalin in (("Başlık ekle", 20, True), ("Alt başlık ekle", 15, True), ("Metin ekle", 12, False)):
            b = QPushButton(ad)
            b.setStyleSheet(f"font-size: {boy}px; font-weight: {600 if kalin else 400}; padding: 10px; text-align: left")
            b.clicked.connect(lambda _, a=ad: self.hazir_yazi(a))
            d.addWidget(b)
        d = sayfa
        self._stil_bolumu(d)
        d.addWidget(Izgara("Hazır yazılar", 2, [Kutucuk(ad, lambda a=ad: ciz(T.kombin(a, 500, 325, 940, tema.YAZI, tema.VURGU), 1000, 650, 118, 78),
                                                        lambda q, a=ad: self.kombin_koy(a, q), 128, 88) for ad in T.KOMBINLER]))

    def _foto_bolumu(self, d):
        self._baslik(d, "Fotoğraflar", "Bilgisayarından tasarıma da sürükleyebilirsin; çerçevenin üstüne bırakınca içine oturur.")
        b = QPushButton(tema.simge("yeni"), " Fotoğraf ekle")
        b.clicked.connect(self.foto_sec)
        d.addWidget(b)
        d.addWidget(self._cikar_dugmesi())
        self.foto_izgara = Izgara("Eklediklerin", 2)
        d.addWidget(self.foto_izgara)
        self.foto_yok = QWidget(objectName="bos")
        self.foto_yok.setAttribute(Qt.WA_StyledBackground)
        s = QVBoxLayout(self.foto_yok)
        s.setContentsMargins(20, 26, 20, 26)
        s.addWidget(QLabel("Eklediğin fotoğraflar burada birikir, başka tasarımlarda da kullanırsın.", objectName="ipucu", alignment=Qt.AlignCenter, wordWrap=True))
        d.addWidget(self.foto_yok)
        self._fotolari_oku()
        self._fotolari_goster()

    def _fotolari_oku(self):
        """Önceki oturumların fotoğraflarını bir kez okur; bölüm hiç açılmadan fotoğraf eklenince de liste kaybolmaz."""
        if self.VERI and not self.foto_okundu:
            self.foto_okundu = True
            try:
                yollar = json.loads(self._ayar_dosyasi().value("tasarim_foto", "[]"))
                self.fotolar = [y for y in yollar if isinstance(y, str) and Path(y).is_file()][:EN_COK_FOTO]
            except (TypeError, ValueError):
                pass

    @staticmethod
    def _kucuk_foto(yol, kenar=236):
        o = QImageReader(yol)
        o.setAutoTransform(True)
        b = o.size()
        if b.isValid():
            b.scale(kenar, kenar, Qt.KeepAspectRatio)
            o.setScaledSize(b)
        r = QPixmap.fromImage(o.read())
        if r.isNull():  # RAW gibi Qt'nin açamadıkları
            r = tema._ciz("ac", tema.YAZI2, 80)
        r.setDevicePixelRatio(2)
        return r

    def _fotolari_goster(self):
        self.foto_izgara.doldur([Kutucuk(Path(y).name, lambda y=y: self._kucuk_foto(y), lambda q, y=y: self.foto_ekle(y, q), 128, 122, pay=5) for y in self.fotolar])
        self.foto_yok.setVisible(not self.fotolar)

    def _zemin_bolumu(self, d):
        self._baslik(d, "Zemin")
        def renk(r, gecis=None):
            def resim():
                p = QPixmap(76, 76)
                g = QLinearGradient(0, 0, 76, 76)
                g.setColorAt(0, QColor(r))
                g.setColorAt(1, QColor(gecis or r))
                c = QPainter(p)
                c.fillRect(0, 0, 76, 76, g)
                c.end()
                p.setDevicePixelRatio(2)
                return p
            return resim
        z = Izgara("Düz renk", 6, [Kutucuk(r, renk(r), lambda _, r=r: self.zemin_koy(r), 37, 37, pay=0, birak=False) for r in T.DUZ_RENKLER], 8)
        d.addWidget(z)
        b = QPushButton("Başka renk...")
        b.clicked.connect(self._zemin_rengi)
        z.ic.addWidget(b)
        d.addWidget(Izgara("Renk geçişi", 6, [Kutucuk(f"{a}, {b}", renk(a, b), lambda _, a=a, b=b: self.zemin_koy(a, b), 37, 37, pay=0, birak=False) for a, b in T.GECISLER], 8))
        d.addWidget(Izgara("Desen", 3, [Kutucuk(ad, lambda a=ad: ciz([T.zemin(600, 600, "#13517a"), T.desen(a, 600, 600, "#ffffff")], 600, 600, 82, 82),
                                                lambda _, a=ad: self.desen_koy(a), 82, 82, True, pay=0, birak=False) for ad in T.DESENLER], 8))
        d.addWidget(Izgara("Doku", 3, [Kutucuk(ad, lambda a=ad: ciz([T.zemin(600, 600, "#7d8f8a"), T.doku(a, 600, 600)], 600, 600, 82, 82),
                                               lambda _, a=ad: self.desen_koy(a), 82, 82, True, pay=0, birak=False) for ad in T.DOKULAR], 8))
        for ad, f in (("Deseni ya da dokuyu kaldır", lambda: self.desen_koy(None)), ("Fotoğrafı zemin yap...", self.zemin_foto), ("Bu zemini bütün sayfalara uygula", self.zemini_yay)):
            b = QPushButton(ad)
            b.clicked.connect(lambda _, f=f: f())
            d.addWidget(b)

    def _renk_bolumu(self, d):
        self._baslik(d, "Renkler", "Bir renge tıkla, tasarımın her yerinde değişsin.")
        self.renk_izgara = Izgara("Bu tasarımda", 6, aralik=8)
        d.addWidget(self.renk_izgara)
        b = QPushButton(tema.simge("damlalik"), " Fotoğraftan palet çıkar...")
        b.setToolTip("Seçili fotoğraftan, fotoğraf seçili değilse soracağı dosyadan")
        b.clicked.connect(self.fotodan_palet)
        d.addWidget(b)
        self.foto_palet = Izgara("Fotoğraftan", 1, aralik=4)
        d.addWidget(self.foto_palet)
        d.addWidget(Izgara("Hazır paletler", 1, [self._palet_kutucugu(ad, p) for ad, p in T.PALETLER.items()], 4))

    def _renkleri_goster(self):
        def resim(r):
            p = QPixmap(78, 78)
            p.fill(QColor(r))
            p.setDevicePixelRatio(2)
            return p
        var = T.renkler([*self.sayfalar, self.ana])[:24]
        if [k.ad for k in self.renk_izgara.kutucuklar] != var:
            self.renk_izgara.doldur([Kutucuk(r, lambda r=r: resim(r), lambda _, r=r: self._renk_sor(r), 37, 37, pay=0, birak=False) for r in var])

    # --- belge ---

    def yeni_tuval(self):
        b = self.bilgi if self.s.w else self.VARSAYILAN
        d = BoyutPenceresi(self, "Yeni tasarım", "Ne hazırlayacaksın? Boyutu sonradan da değiştirebilirsin.", b["w"], b["h"], b["dpi"])
        if d.exec_() == QDialog.Accepted and self.birakilabilir():
            self.bos_belge(T.bilgi(*d.deger()))

    def bos_belge(self, bilgi=None):
        super().bos_belge(bilgi)
        self.ad = "Yeni tasarım"
        self._yenile()

    def belge_ayarlari(self):
        b = self.bilgi
        d = BoyutPenceresi(self, "Boyutu değiştir", "Bütün sayfalar yeni boyuta uyarlanır: zemin uzar, yazı ve görseller oranı bozulmadan yerleşir.", b["w"], b["h"], b["dpi"])
        if d.exec_() == QDialog.Accepted:
            w, h, dpi = d.deger()
            self.belge_ayarla({**b, "w": w, "h": h, "dpi": dpi})

    _uydur = staticmethod(T.uyarla)

    def proje_yukle(self, yol):
        if Path(yol).suffix.lower() in tasarimal.UZANTILAR:
            self.ice_aktar(yol)
        else:
            super().proje_yukle(yol)

    def ice_aktar(self, yol=None):
        """PPTX ya da PDF'i yeni tasarım olarak açar; dosyanın kendisine yazılmaz. Eksik gelen varsa listesini gösterir."""
        if not yol:
            yol, _ = QFileDialog.getOpenFileName(self, "İçe aktar", self.klasor_ice, "PowerPoint ve PDF (*.pptx *.pdf)")
        if not yol or not self.birakilabilir():
            return
        yol, sonuc = Path(yol), []
        self.klasor_ice = str(yol.parent)
        p = QProgressDialog("Tasarım okunuyor...", "Vazgeç", 0, 0, self)
        p.setWindowTitle("İçe aktar")
        p.setWindowModality(Qt.WindowModal)
        p.setMinimumDuration(400)

        def ilerle(i, n):
            p.setMaximum(n)
            p.setValue(i)
            p.setLabelText(f"Sayfa {i + 1} / {n} okunuyor...")
            QApplication.processEvents()
            return not p.wasCanceled()

        def oku():
            try:
                sonuc.extend(tasarimal.ac(yol, ilerle))
            except tasarimal.Vazgecildi:
                pass
        try:
            self._dene("İçe aktarılamadı", oku)
        finally:
            p.close()
            p.deleteLater()
        if not sonuc:
            return
        belge, rapor = sonuc
        self._hazir_ac(belge, yol.stem)
        self.son_ekle(yol)
        ozet, eksikler = rapor.metin(belge), rapor.eksikler()
        if eksikler:
            RaporPenceresi(self, yol.name, ozet, eksikler).exec_()
        else:
            self.bildir(f"✓ {ozet} geldi.")
            self.bildirim_sure.start()

    def sablondan(self):
        self.panel_goster("sol", True)
        self.bolum_ac("sablon")

    def sablon_kaydet(self):
        super().sablon_kaydet()
        self._sablonlarim()

    def sablon_koy(self, b, ad):
        """Boş tasarımda şablon kendi boyutuyla açılır; doluysa açık sayfanın yerine geçer, o sayfanın boyutuna uyar."""
        self._bitir()
        self._sayfaya_don()
        if not self.s.w or not self.proje and len(self.sayfalar) == 1 and not self.s.katmanlar:
            self._hazir_ac(b, ad)
            return
        if len(self.sayfalar) + len(b["sayfalar"]) - 1 > EN_COK:  # çok sayfalı kendi şablonu
            self.statusBar().showMessage(f"Bir belgede en çok {EN_COK} sayfa olur.", 6000)
            return
        (w, h), (w2, h2) = ((x["w"], x["h"]) for x in (b["bilgi"], self.bilgi))
        yeni = [T.uyarla(s, w, h, w2, h2) if (w, h) != (w2, h2) else [k.kopya() for k in s] for s in b["sayfalar"]]
        self._sayfalari_yaz([*self.sayfalar[:self.yer], *yeni, *self.sayfalar[self.yer + 1:]], self.yer,
                             eski=[*range(self.yer + 1), *[None] * (len(yeni) - 1), *range(self.yer + 1, len(self.sayfalar))])

        yeri = self.gecmis[self.sira]

        def ayri():
            self._bekleyeni_yaz()
            if self.gecmis[self.sira] is yeri:  # sonradan başka iş yapıldıysa o geri alınmaz
                self.git(-1)
            if self.birakilabilir():
                self._hazir_ac(b, ad)
        self.bildir("Şablon bu sayfanın yerine geçti. Geri almak için Ctrl+Z.", dugme=("Ayrı tasarım olarak aç", ayri))
        self.bildirim_sure.start()

    def tasarimi_yaz(self, bilgi, sayfalar, yer):
        """Boyutu, sayfaları ve açık sayfayı tek adımda değiştirir (yapay zekâ)."""
        self._bitir()
        if (bilgi["w"], bilgi["h"]) != (self.s.w, self.s.h):
            self.s.w, self.s.h, self.s.oran = bilgi["w"], bilgi["h"], None
        self.bilgi = bilgi
        self._sayfalari_yaz(sayfalar, yer)

    # --- malzeme ekleme ---

    def _koy(self, katmanlar):
        """Yeni katmanlar hep en üste gelir ve seçilir."""
        self.s.kalem_birak()
        self.s.aktif, self.s.ek, self.s.tek = -1, [], None
        self._ekle(katmanlar)

    def _yer(self, q):
        return (q.x(), q.y()) if q else (self.s.w / 2, self.s.h / 2)

    def oge_koy(self, tur, ad, q=None):
        boy = self.s.w * 0.6 if tur == "Çizgiler" else min(self.s.w, self.s.h) * (0.5 if tur == "Fotoğraf çerçeveleri" else 0.3)
        self._koy(T.oge(tur, ad, *self._yer(q), boy, T.vurgu_rengi(self.s.katmanlar)))

    def kombin_koy(self, ad, q=None):
        L = self.s.katmanlar
        self._koy(T.kombin(ad, *self._yer(q), min(self.s.w * 0.84, self.s.h * 1.2), T.yazi_rengi(L), T.vurgu_rengi(L)))

    def hazir_yazi(self, ad):
        metin, oran, kalin = {"Başlık ekle": ("Başlık", 0.1, True), "Alt başlık ekle": ("Alt başlık", 0.06, True), "Metin ekle": ("Metnini buraya yaz", 0.04, False)}[ad]
        self._metin_koy({"metin": metin, "boy": oran * min(self.s.w, self.s.h), "kalin": kalin, "font": "Montserrat"}, None)

    def _metin_koy(self, y, q):
        en, (x, orta) = self.s.w * 0.8, self._yer(q)
        ek = {a: v for a, v in y.items() if a not in ("metin", "boy", "renk", "font", "kalin")}
        k = T.yazi(dil.c(y["metin"]), x - en / 2, 0, en, max(4, round(y["boy"])), y.get("renk") or T.yazi_rengi(self.s.katmanlar), y["font"], y["kalin"], **ek)
        k.y = orta
        self._koy([k])
        self._metne_gec()

    def yazi_ekle(self, y, q):
        self._metin_koy(y, q)

    def _yazma_bitir(self):
        """Tuvalde başka yere tıklandı ya da Esc: yazma biter, boş bırakılan yazı silinir."""
        k = self.s.katman()
        self.s.yazma(False)
        self.s.setFocus()
        if k and k.yazi and not k.yazi["metin"].strip():
            self.sil()

    def _metne_gec(self):
        self.panel_goster("sag", True)
        self.y_metin.setFocus()
        self.y_metin.selectAll()

    def _yazi_tikla(self, q):
        """Yazıya çift tıklayınca sağdaki metin kutusuna geçilir; Yazı aracıyla boş yere tıklamak yeni yazı koyar."""
        i = next((i for i in reversed(range(len(self.s.katmanlar))) if (k := self.s.katmanlar[i]).yazi and k.gorunur and not k.kilit and k.isabet(q, 0)), None)
        if i is None:
            self._metin_koy({"metin": dil.c("Metin"), "boy": 0.05 * min(self.s.w, self.s.h), "kalin": False, "font": "Montserrat"}, q)
            return
        self._arac("tasi")
        self.s.tiklandi.emit(i)
        self._yazi_duzenle(self.s.katman())

    def _yazi_duzenle(self, k):
        if k and k.yazi and not k.kilit:
            self._metne_gec()
        else:
            self.statusBar().showMessage("Önce bir yazı seç.", 5000)

    def _yazi_yaz(self, gorunen_boy=None, **d):
        """Metin yalnız etkin yazıya, öbür ayarlar seçili bütün yazılara uygulanır. gorunen_boy: tuvaldeki boy, piksel."""
        k = self.s.katman()
        if not (k and k.yazi) or k.kilit:
            return
        if "metin" in d:
            k.ad = d["metin"].strip().split("\n")[0][:24] or "Yazı"
            self.liste.item(self.liste.count() - 1 - self.s.aktif).setText(k.ad)
        yazilar = [k] if "metin" in d else [x for x in self._hedefler() if x.yazi]
        for x in yazilar:
            y = {**d, **({"boy": max(4, round(gorunen_boy / x.olcek))} if gorunen_boy else {})}
            if "kavis" in y:
                orta = x.x, x.y
                self._kutu_uygula(x, {**y, **({} if y["kavis"] else {"yuk": 0})})  # düzelen yazının yüksekliği yeniden bulunur
                x.x, x.y = orta
                continue
            if x.kutulu():
                y["yuk"] = 0  # yükseklik metne uyar
                if y.keys() & {"boy", "font", "kalin", "italik", "harf"}:
                    self._genislet(x, y)
            if len(yazilar) == 1 and x.kutulu() and not x.aci % 360:
                if not (self.itme and self.itme.gecerli(x, self.s.katmanlar)):
                    self.itme = T.Itme(x, self.s.katmanlar)
                self._kutu_uygula(x, y)
                self.itme.uygula()
            else:
                self._kutu_uygula(x, y)
        self.s.update()
        self.bekle.start()
        self._katman_goster()

    def _yazi_gor_goster(self, k):
        self.yazi_gor_panel.hide()  # yazının bütün ayarları yazi_panel'de

    def _efekt_goster(self, e):
        eski = self.efekt_kurulu
        super()._efekt_goster(e)
        if self.efekt_kurulu != eski:
            for o in self.efekt_kutu.values():
                if isinstance(o, Kaydirici):
                    o.yasla(AD_EN)
        for k in self.efekt_izgara.kutucuklar:
            if k.secili != (k.tur == self.efekt_kurulu):
                k.secili = k.tur == self.efekt_kurulu
                k.update()

    @staticmethod
    def _genislet(k, d):
        """Büyüyen yazıda en uzun kelime ortasından bölünmesin diye kutu genişler; hizalandığı kenar yerinde kalır."""
        b = k.kopya()
        b.yazi.update(d)
        olcu, y = QFontMetricsF(b._font()), k.yazi
        fark = min(max((olcu.horizontalAdvance(x) for x in y["metin"].split()), default=0) + 2, 30000) - y["en"]
        if fark > 0:
            d["en"] = y["en"] + fark
            kay = QTransform().rotate(k.aci).map(QPointF(-fark * k.olcek * {"orta": 0.5, "sag": 1}.get(y["hiza"], 0), 0))
            k.x, k.y = k.x + kay.x(), k.y + kay.y()

    def _yazi_rengi(self):
        r = QColorDialog.getColor(QColor(self.s.katman().yazi["renk"]), self, "Yazı rengi")
        if r.isValid():
            self._yazi_yaz(renk=r.name())

    def _yer_goster(self):
        super()._yer_goster()
        cok = sum(bool(k.vektor) for k in self._hedefler()) > 1 if self.s.katman() else False
        for b in self.islem_d:  # tek şekilde anlamsız; gruplamayla karışmasın
            b.setVisible(cok)
        k = self.s.katman()
        self.islem_kart.setVisible(cok or bool(k and k.vektor and k.vektor.get("parcalar")))

    # --- fotoğraf ---

    def foto_sec(self):
        yol = self._resim_sor("Fotoğraf seç")
        if yol:
            self.foto_ekle(yol)

    def _foto_cercevesi(self, q=None):
        """Fotoğrafın içine gireceği çerçeve: bırakılan yerdeki, yoksa seçili olan."""
        L = self.s.katmanlar
        if q:
            for i in reversed(range(len(L))):
                if T.foto_cercevesi(L[i]) and L[i].gorunur and L[i].isabet(q, 0):
                    return L[i]
            return None
        c = self._cerceve()
        i = next((i for i, k in enumerate(L) if k is c), None)
        return c if c and (T.foto_cercevesi(c) or i + 1 < len(L) and L[i + 1].kirp and L[i + 1].im and taban(L, i + 1) == i) else None

    def resim_al(self, im, ad, q=None):
        """Resmi çerçevenin içine, çerçeve yoksa bırakılan yere ya da ortaya koyar."""
        c = self._foto_cercevesi(q)
        if c:
            self.foto_koy(im, ad, c)
        else:
            self._resim_koy(im, ad, q)

    def _resim_koy(self, im, ad, q):
        k = Katman(ad, *self._yer(q), im)
        k.olcek = min(self.s.w * 0.7 / im.width(), self.s.h * 0.7 / im.height(), 100)
        self._koy([k])

    def foto_ekle(self, yol, q=None):
        yol = str(yol)
        if Path(yol).suffix.lower() in tasarimal.UZANTILAR:
            self.ice_aktar(yol)
            return

        def ekle():
            self.resim_al(resim_oku(yol), Path(yol).stem, q)
        if not self._dene("Eklenemedi", ekle):
            return
        self._fotolari_oku()
        if yol not in self.fotolar:
            self.fotolar = [yol, *self.fotolar][:EN_COK_FOTO]
            if "foto" in self.sayfa_i:
                self._fotolari_goster()
            if self.VERI:
                self._ayar_dosyasi().setValue("tasarim_foto", json.dumps(self.fotolar))

    def _resim_ekle(self, yol):
        self.foto_ekle(yol)

    # --- zemin ve renk ---

    def _hepsini_yaz(self, L):
        """L: bütün sayfalar, en sonda her sayfada duranlar."""
        self.ana = L[-1]
        self._sayfalari_yaz(L[:-1], self.yer)

    def _sayfaya_don(self):
        """Zemin ve şablon sayfanındır; her sayfada duranlar düzenlenirken ilk sayfaya uygulanır."""
        if self.yer < 0 and self.sayfalar:
            self.sayfaya_git(0)

    def _zemin_yaz(self, yeni, yalniz):
        self._bitir()
        self._sayfaya_don()
        k = self.s.katman()
        self.s.katmanlar = T.zemin_koy(self.s.katmanlar, yeni, yalniz)
        self.s.aktif = next((i for i, x in enumerate(self.s.katmanlar) if x is k), -1)
        self.adim()

    def zemin_koy(self, renk, gecis=None):
        self._zemin_yaz([T.zemin(self.s.w, self.s.h, renk, gecis)], (T.ZEMIN,))

    def _zemin_rengi(self):
        r = QColorDialog.getColor(QColor(T.zemin_rengi(self.s.katmanlar)), self, "Zemin rengi")
        if r.isValid():
            self.zemin_koy(r.name())

    def desen_koy(self, ad):
        r = T.zemin_rengi(self.s.katmanlar)
        self._zemin_yaz([T.desen(ad, self.s.w, self.s.h, T.zit(r))] if ad else [], (T.DESEN,))

    def zemin_foto(self):
        yol = self._resim_sor("Zemin olacak fotoğraf")

        def koy():
            im = resim_oku(yol)
            k = Katman(T.ZEMIN, self.s.w / 2, self.s.h / 2, im)
            k.olcek, k.kilit = max(self.s.w / im.width(), self.s.h / im.height()), True
            self._zemin_yaz([k], (T.ZEMIN, T.DESEN))
        if yol:
            self._dene("Eklenemedi", koy)

    def zemini_yay(self):
        self._bitir()
        self._sayfaya_don()
        alt = [k for k in self.sayfalar[self.yer] if k.kilit and k.ad in (T.ZEMIN, T.DESEN)]
        self._sayfalari_yaz([T.zemin_koy(s, [k.kopya() for k in alt]) for s in self.sayfalar], self.yer)

    @staticmethod
    def _palet_resmi(p):
        r, en = QPixmap(524, 64), 524 / len(p)
        c = QPainter(r)
        for i, x in enumerate(p):
            c.fillRect(QRectF(i * en, 0, en + 1, 64), QColor(x))
        c.end()
        r.setDevicePixelRatio(2)
        return r

    def _palet_kutucugu(self, ad, p):
        return Kutucuk(ad, lambda: self._palet_resmi(p), lambda _: self.palet_uygula(p), 262, 32, True, pay=0, birak=False)

    def _secili_ya_da_dosya(self, baslik):
        """Seçili fotoğraf ya da kullanıcının seçtiği dosya: (görüntü, ad); vazgeçilirse None."""
        k = self.s.katman()
        if k and not k.im:  # çerçevedeki fotoğraf çerçevesiyle birlikte seçilir
            k = next((x for x in self.s.secililer() if x.im), None)
        if k:
            return k.im, k.ad
        yol, okunan = self._resim_sor(baslik), []
        if yol and self._dene("Açılamadı", lambda: okunan.append(resim_oku(yol))):
            return okunan[0], Path(yol).stem
        return None

    def fotodan_palet(self):
        foto = self._secili_ya_da_dosya("Renkleri alınacak fotoğraf")
        if foto:
            self.foto_palet.doldur([self._palet_kutucugu(ad, p) for ad, p in T.foto_paletleri(foto[0]).items()])
            self.bildir("✓ Fotoğrafın renkleri hazır. Birine tıkla, tasarım o renklere geçsin.")

    def palet_uygula(self, p):
        """p: hazır paletin adı ya da renk listesi."""
        self._bitir()
        hepsi = [*self.sayfalar, self.ana]
        var = T.renkler(hepsi)
        if var:
            self._hepsini_yaz(T.renk_degistir(hepsi, T.palet_esle(var, T.PALETLER.get(p, p) if isinstance(p, str) else p)))
        else:
            self.statusBar().showMessage("Tasarımda daha renk yok. Önce bir şablon seç ya da öğe ekle.", 6000)

    def renk_degis(self, eski, yeni):
        self._bitir()
        self._hepsini_yaz(T.renk_degistir([*self.sayfalar, self.ana], {eski: yeni}))

    def _renk_sor(self, eski):
        r = QColorDialog.getColor(QColor(eski), self, "Yeni renk")
        if r.isValid():
            self.renk_degis(eski, r.name())

    # --- görünüm eşitleme ---

    def _ana_yok_goster(self):
        self.e_ana_yok.setChecked(0 <= self.yer < len(self.sayfalar) and self._hangiler()[self.yer] < 0)

    def _yukle(self, yer):
        if yer < 0 and not self.bilgi.get("ustte"):  # Umay'da her sayfada duranlar zeminin altında kalmaz
            self.bilgi = {**self.bilgi, "ustte": 1.0}
        super()._yukle(yer)
        self.s.aktif = -1  # sayfa açılınca hiçbir şey seçili durmaz

    def belge_ac(self, *a, **b):
        super().belge_ac(*a, **b)
        self.s.aktif = -1
        self._yenile()

    def _secildi(self, satir):
        super()._secildi(satir)
        if satir < 0:
            self.liste.clearSelection()
            self._katman_goster()

    def _yenile(self):
        super()._yenile()
        self._ana_yok_goster()
        self.yigin.setEnabled(bool(self.s.w))
        if self.acik_bolum == "renk":
            self._renkleri_goster()
        elif self.acik_bolum == "mockup":
            self.mockup_bekle.start()

    def _sayfa_listesi(self):
        super()._sayfa_listesi()
        l = self.sayfa_liste
        l.setMaximumWidth(sum(l.sizeHintForIndex(l.model().index(i, 0)).width() for i in range(l.count())) + 6)

    def _katman_goster(self):
        super()._katman_goster()
        self.kutu_panel.hide()
        k = self.s.katman()
        self.yazi_panel.setVisible(bool(k and k.yazi))
        self._hareket_goster()
        if not (k and k.yazi):
            return
        self.yazi_panel.setEnabled(not k.kilit)
        y, hepsi = {**KUTU, **k.yazi}, (self.y_metin, self.y_font, self.y_boy)
        for o in hepsi:
            o.blockSignals(True)
        if self.y_metin.toPlainText() != y["metin"]:  # yazarken imleç yerinde kalsın
            self.y_metin.setPlainText(y["metin"])
        self.y_font.setCurrentFont(QFont(y["font"]))
        self.y_boy.setValue(round(y["boy"] * k.olcek))
        for o in hepsi:
            o.blockSignals(False)
        self.y_kalin.setChecked(y["kalin"])
        self.y_italik.setChecked(y["italik"])
        self.y_renk.setIcon(tema.renk_simgesi(y["renk"]))
        for a, b in self.y_hiza.items():
            b.setChecked(y["hiza"] == a)
            b.setEnabled(k.kutulu())
        self.y_aralik.yaz(y["aralik"])
        self.y_aralik.setEnabled(k.kutulu())
        self.y_harf.yaz(y.get("harf", 0))
        self.y_kavis.yaz(y.get("kavis", 0))
        self._efekt_goster(y.get("efekt"))

    # --- sürükle bırak ---

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(TASI):
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dropEvent(self, e):
        yer = self.s.mapFrom(self, e.pos())
        q = self.s.tuvale(yer) if self.s.w and self.s.rect().contains(yer) else None
        if e.mimeData().hasFormat(TASI):
            if q and Kutucuk.tasinan:
                e.acceptProposedAction()
                Kutucuk.tasinan(q)
        else:
            L = [u.toLocalFile() for u in e.mimeData().urls()]
            if L and L[0].lower().endswith(self.UZANTI):
                self.proje_yukle(L[0])
                return
            for yol in L:
                self.foto_ekle(yol, q)

    def egitim(self):
        from egitim import tasarim_egitimi
        tasarim_egitimi(self)
