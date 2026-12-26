# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay: hazır tasarımla başlanan bölüm. Belge, sayfa, katman ve geçmiş altyapısı Ulukayın ile ortaktır; burada solda hazır
malzeme, altta sayfa şeridi ve yazının hızlı ayarları vardır. Malzemenin kendisi tasarim.py ve tasarimsablon.py içindedir."""
import json
import re
from pathlib import Path

from PyQt5.QtCore import QMimeData, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QCursor, QDrag, QFont, QFontMetricsF, QIcon, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTextCursor, QTransform
from PyQt5.QtWidgets import (QAbstractButton, QAction, QActionGroup, QApplication, QButtonGroup, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
                             QDockWidget, QFileDialog, QFontComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                             QPlainTextEdit, QProgressDialog, QPushButton, QScrollArea, QSpinBox, QStackedWidget, QToolBar, QVBoxLayout, QWidget)

import dosya
import tasarim as T
import tasarimal
import tema
import yaziefekt
from arsiv import duz
from duzen import DuzenTuvali, kutusu
from katman import Katman, bos, katmanlari_ciz, resim_oku, taban
from parcalar import VURGU, Kaydirici
from sayfa import KUTU, Metin, Sayfa, SayfaTuvali, belge_oku
from tasarimsablon import SABLONLAR

TASI = "application/x-tayf-malzeme"  # soldan tuvale sürüklenen; ne olduğu Kutucuk.tasinan'da
PANEL_EN = 292
EN_COK_FOTO = 40


def ciz(katmanlar, w, h, en, boy, oran=2, zemin=None):
    """Katmanların en x boy yere sığan küçük resmi; oran: ekranın piksel yoğunluğu."""
    o = min(en / w, boy / h) * oran
    im = bos(max(1, round(w * o)), max(1, round(h * o)))
    if zemin:
        im.fill(QColor(zemin))
    katmanlari_ciz(im, katmanlar, QTransform.fromScale(o, o), None, lambda k: o)
    r = QPixmap.fromImage(im)
    r.setDevicePixelRatio(oran)
    return r


class Kutucuk(QAbstractButton):
    """Tıklanan ya da tuvale sürüklenen malzeme. resim() ilk çizilişte istenir."""
    tasinan = None
    secili = False

    def __init__(self, ad, resim, islev, en, boy, adi_gorunsun=False, pay=6, birak=True):
        super().__init__()
        self.ad, self.resim, self.islev, self.birak, self.pay, self.adi = ad, resim, islev, birak, pay, adi_gorunsun
        self.hazir = self.basilan = None
        self.setFixedSize(en, boy + (18 if adi_gorunsun else 0))
        self.setAccessibleName(ad)
        self.setToolTip(ad)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda: islev(None))

    def paintEvent(self, _):
        if self.hazir is None:
            self.hazir = self.resim()
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        alan = QRectF(0, 0, self.width(), self.height() - (18 if self.adi else 0)).adjusted(0.5, 0.5, -0.5, -0.5)
        ustunde = self.underMouse() or self.hasFocus()
        if self.pay:
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI if ustunde else tema.CUBUK))
            c.drawRoundedRect(alan, 6, 6)
        w, h = (x / self.hazir.devicePixelRatio() for x in (self.hazir.width(), self.hazir.height()))
        r = QRectF(alan.center().x() - w / 2, alan.center().y() - h / 2, w, h)
        yol = QPainterPath()
        yol.addRoundedRect(r, 4, 4)
        c.save()
        c.setClipPath(yol)
        c.drawPixmap(r, self.hazir, QRectF(self.hazir.rect()))
        c.restore()
        c.setBrush(Qt.NoBrush)
        if not self.pay:  # koyu renk panele karışmasın
            c.setPen(QPen(QColor(255, 255, 255, 50), 1))
            c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        if ustunde or self.secili:
            c.setPen(QPen(VURGU, 1.5))
            c.drawRoundedRect(alan.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        if self.adi:
            c.setPen(QColor(tema.YAZI if ustunde or self.secili else tema.YAZI2))
            c.drawText(QRectF(0, self.height() - 18, self.width(), 18), Qt.AlignCenter, self.fontMetrics().elidedText(self.ad, Qt.ElideRight, self.width()))

    def enterEvent(self, e):
        self.update()

    leaveEvent = enterEvent

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        self.basilan = e.pos()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not (self.birak and self.basilan and e.buttons() & Qt.LeftButton) or (e.pos() - self.basilan).manhattanLength() < QApplication.startDragDistance():
            super().mouseMoveEvent(e)
            return
        self.basilan = None
        self.setDown(False)
        Kutucuk.tasinan = self.islev
        s, m = QDrag(self), QMimeData()
        m.setData(TASI, b"1")
        s.setMimeData(m)
        s.setPixmap(self.hazir)
        s.setHotSpot(QPointF(self.hazir.width() / 2, self.hazir.height() / 2).toPoint() / self.hazir.devicePixelRatio())
        s.exec_(Qt.CopyAction)
        Kutucuk.tasinan = None
        self.update()


class Izgara(QWidget):
    """Başlığı ve sütunlu kutucukları olan bölüm; suz() adı uymayanları gizler ve kalanları toplar."""

    def __init__(self, baslik, sutun, kutucuklar=(), aralik=6):
        super().__init__()
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 10)
        d.setSpacing(6)
        self.sutun, self.kutucuklar = sutun, []
        if baslik:
            d.addWidget(QLabel(baslik, objectName="grup"))
        self.g = QGridLayout()
        self.g.setSpacing(aralik)
        self.g.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        d.addLayout(self.g)
        self.doldur(kutucuklar)

    def doldur(self, kutucuklar):
        for k in self.kutucuklar:
            k.hide()
            k.deleteLater()
        self.kutucuklar = list(kutucuklar)
        self.suz()

    def suz(self, uyar=lambda k: True):
        for k in self.kutucuklar:
            self.g.removeWidget(k)
        kalan = [k for k in self.kutucuklar if uyar(k)]
        for i, k in enumerate(kalan):
            self.g.addWidget(k, i // self.sutun, i % self.sutun)
        for k in self.kutucuklar:
            k.setVisible(k in kalan)
        if self.parent() or not kalan:  # düzene girmeden gösterilen parça ayrı pencere olarak açılır
            self.setVisible(bool(kalan))
        return len(kalan)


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

class Tasarim(Sayfa):
    AD, BOLUM = "Umay", 7
    UZANTI, TUR, SAHNE = ".tds", "Tasarım (*.tds)", TasarimTuvali
    VARSAYILAN, CIKTI = T.bilgi(1080, 1350), ("png", "jpg", "pdf")
    GONDER = (("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"), ("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"),
              ("Ülgen'deki işe katman olarak", "katman", "yeni"), ("Mergen'e, piksel çizim olarak", "piksel", "pikseller"),
              ("Akana'daki tahtaya", "tahta", "tahta"), ("Bitig'deki PDF'e, yeni sayfa olarak", "pdf", "metin_duzenle"))
    BOS_LISTE = "Henüz öğe yok."
    BOLUMLER = (("sablon", "Şablon", "sablon"), ("oge", "Öğe", "ogeler"), ("yazi", "Yazı", "yazi"), ("foto", "Fotoğraf", "ac"),
                ("zemin", "Zemin", "zemin"), ("renk", "Renk", "palet"))

    # --- paneller ---

    def _panel_kur(self):
        self.fotolar, self.acik_bolum, self.sayfa_i, self.klasor_ice, self.itme = [], None, {}, "", None
        super()._panel_kur()
        self.islem_d[0].setText("Tek şekil")
        self.islem_d[0].setToolTip("Seçili şekillerden tek renkli tek şekil yapar. Renkleri ayrı kalsın istiyorsan Grupla'yı kullan.")
        self.kutu_panel.setParent(self.panel)  # Ulukayın'ın kutu ayarları burada görünmez, yerine yazi_panel
        self.kutu_panel.hide()
        self._yazi_paneli()
        self.yigin = QStackedWidget()
        self.yigin.setFixedWidth(PANEL_EN)

    def _arac(self, ad):
        super()._arac(ad)
        self.secenek.setVisible(ad != "tasi")  # araçlar menüde durur; şerit yalnız biri seçilince çıkar

    def _yazi_paneli(self):
        self.yazi_panel = QWidget()
        f = QVBoxLayout(self.yazi_panel)
        f.setContentsMargins(0, 4, 0, 6)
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
        self.y_kalin, self.y_italik = dugme("K", None, "Kalın"), dugme("İ", None, "İtalik")
        for b, alan in ((self.y_kalin, "kalin"), (self.y_italik, "italik")):
            y = b.font()
            y.setBold(True)
            y.setItalic(alan == "italik")
            b.setFont(y)
            b.clicked.connect(lambda ac, a=alan: self._yazi_yaz(**{a: ac}))
        self.y_hiza, g = {}, QButtonGroup(self)
        for a, ad in (("sol", "Sola yasla"), ("orta", "Ortala"), ("sag", "Sağa yasla")):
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
            koyu = tur == "neon"
            k = T.yazi("Aa", 0, 0, 200, 92, "#ff2bd6" if koyu else "#2747c9", kalin=True)
            k.y = 66
            k.yazi["efekt"] = yaziefekt.yeni(tur, k.yazi["renk"]) if tur else None
            k.degisti()
            return ciz([k], 200, 132, 62, 41, zemin="#15171c" if koyu else "#f2efe9")
        self.efekt_izgara = Izgara("Efekt", 4, [self._turlu(Kutucuk(ad, lambda t=tur: ornek(t), lambda _, t=tur: self.efekt_sec(t), 64, 43, True, pay=0, birak=False), tur)
                                                for tur, ad in ((None, "Yok"), *((t, a[0]) for t, a in yaziefekt.TURLER.items()))], 4)
        f.addWidget(self.efekt_izgara)
        self.efekt_panel, self.efekt_kurulu, self.efekt_kutu = QWidget(), None, {}
        QVBoxLayout(self.efekt_panel).setContentsMargins(0, 0, 0, 0)
        f.addWidget(self.efekt_panel)
        self.secili_ic.insertWidget(self.secili_ic.indexOf(self.vektor_panel), self.yazi_panel)

    def _sayfa_paneli(self):
        """Ulukayın'ın sayfa listesi, tuvalin altında yatay şerit olarak."""
        self.ana_d = QPushButton(self)  # bu bölümde ana sayfa yok
        self.ana_d.hide()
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
        for i, r in ((3, "sola_ok"), (4, "saga_ok")):  # şerit yatay
            s.itemAt(i).widget().setIcon(tema.simge(r))
        s.removeWidget(yeni)
        d.insertWidget(1, yeni)  # son sayfanın yanında
        d.addStretch(1)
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
        for ad in ("Ana sayfayı düzenle", "Sayfa numarası ekle"):
            e[ad].setVisible(False)
        dosya_menu = next(m for m in self.menuBar().findChildren(QMenu) if e["Proje aç..."] in m.actions())
        self.e_ice = QAction("İçe aktar (PowerPoint, PDF)...", self)
        self.e_ice.triggered.connect(lambda: self.ice_aktar())
        dosya_menu.insertAction(dosya_menu.actions()[dosya_menu.actions().index(e["Proje aç..."]) + 1], self.e_ice)
        dosya_menu.insertAction(dosya_menu.actions()[dosya_menu.actions().index(self.e_ice) + 1], self.e_cikar)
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
        b = QAction(tema.simge("sigdir"), "Boyut", self)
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
            d.setContentsMargins(12, 12, 6, 12)
            d.setSpacing(6)
            getattr(self, f"_{kod}_bolumu")(d)
            d.addStretch(1)
            alan = QScrollArea(widgetResizable=True)
            alan.setFrameShape(QScrollArea.NoFrame)
            alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            alan.setWidget(ic)
            self.sayfa_i[kod] = self.yigin.addWidget(alan)
        self.acik_bolum = kod
        self.yigin.setCurrentIndex(self.sayfa_i[kod])
        self.e_bolum[kod].setChecked(True)
        if kod == "renk":
            self._renkleri_goster()

    def _baslik(self, d, metin, aciklama=None):
        d.addWidget(QLabel(metin, objectName="altbaslik"))
        if aciklama:
            y = QLabel(aciklama, wordWrap=True)
            y.setStyleSheet(f"color: {tema.YAZI3}")
            d.addWidget(y)

    def _sablon_bolumu(self, d):
        self._baslik(d, "Hazır tasarımlar", "Birine tıkla, sonra yazısını ve fotoğrafını değiştir.")
        b = QPushButton(tema.simge("klasor"), " PowerPoint ya da PDF içe aktar...")
        b.setToolTip("Canva'da yaptığın tasarımı da alır: orada Paylaş, İndir, PPTX")
        b.clicked.connect(lambda: self.ice_aktar())
        d.addWidget(b)
        self.tur = QComboBox()
        self.tur.setAccessibleName("Tasarım türü")
        self.tur.addItems(["Hepsi", *dict.fromkeys(t for _, t, _ in SABLONLAR)])
        d.addWidget(self.tur)

        def resim(uret):
            b = uret()
            return ciz(b["sayfalar"][0], b["bilgi"]["w"], b["bilgi"]["h"], 116, 140, zemin="#ffffff")
        self.sablon_izgara = Izgara(None, 2, [self._turlu(Kutucuk(ad, lambda f=uret: resim(f), lambda q, a=ad, f=uret: self.sablon_koy(f(), a), 128, 152, True, birak=False), tur)
                                              for ad, tur, uret in SABLONLAR])
        self.kendi_izgara = Izgara("Şablonlarım", 2)
        d.addWidget(self.kendi_izgara)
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
            self.oge_yok.setVisible(not sum([z.suz(lambda k: m in duz(k.ad)) for z in self.oge_izgara]))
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
        k = self.s.katman()
        if k and k.im:
            im, ad = k.im, k.ad
        else:
            yol = self._resim_sor("Öğe çıkarılacak fotoğrafı seç")
            okunan = []
            if not yol or not self._dene("Açılamadı", lambda: okunan.append(resim_oku(yol))):
                return
            im, ad = okunan[0], Path(yol).stem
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
        for ad, boy, kalin in (("Başlık ekle", 20, True), ("Alt başlık ekle", 15, True), ("Metin ekle", 12, False)):
            b = QPushButton(ad)
            b.setStyleSheet(f"font-size: {boy}px; font-weight: {600 if kalin else 400}; padding: 10px; text-align: left")
            b.clicked.connect(lambda _, a=ad: self.hazir_yazi(a))
            d.addWidget(b)
        d.addSpacing(8)
        d.addWidget(Izgara("Hazır yazılar", 2, [Kutucuk(ad, lambda a=ad: ciz(T.kombin(a, 500, 325, 940, tema.YAZI, tema.VURGU), 1000, 650, 118, 78),
                                                        lambda q, a=ad: self.kombin_koy(a, q), 128, 88) for ad in T.KOMBINLER]))

    def _foto_bolumu(self, d):
        self._baslik(d, "Fotoğraflar", "Bilgisayarından tasarıma da sürükleyebilirsin; çerçevenin üstüne bırakınca içine oturur.")
        b = QPushButton(tema.simge("yeni"), " Fotoğraf ekle")
        b.clicked.connect(self.foto_sec)
        d.addWidget(b)
        d.addWidget(self._cikar_dugmesi())
        d.addSpacing(6)
        self.foto_izgara = Izgara(None, 2)
        d.addWidget(self.foto_izgara)
        if self.VERI:
            try:
                yollar = json.loads(self._ayar_dosyasi().value("tasarim_foto", "[]"))
                self.fotolar = [*self.fotolar, *(y for y in yollar if isinstance(y, str) and y not in self.fotolar and Path(y).is_file())][:EN_COK_FOTO]
            except (TypeError, ValueError):
                pass
        self._fotolari_goster()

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
        d.addWidget(Izgara("Düz renk", 6, [Kutucuk(r, renk(r), lambda _, r=r: self.zemin_koy(r), 39, 39, pay=0, birak=False) for r in T.DUZ_RENKLER], 5))
        b = QPushButton("Başka renk...")
        b.clicked.connect(self._zemin_rengi)
        d.addWidget(b)
        d.addSpacing(8)
        d.addWidget(Izgara("Renk geçişi", 6, [Kutucuk(f"{a}, {b}", renk(a, b), lambda _, a=a, b=b: self.zemin_koy(a, b), 39, 39, pay=0, birak=False) for a, b in T.GECISLER], 5))
        d.addWidget(Izgara("Desen", 3, [Kutucuk(ad, lambda a=ad: ciz([T.zemin(600, 600, "#13517a"), T.desen(a, 600, 600, "#ffffff")], 600, 600, 76, 76),
                                                lambda _, a=ad: self.desen_koy(a), 82, 76, True, birak=False) for ad in T.DESENLER]))
        for ad, f in (("Deseni kaldır", lambda: self.desen_koy(None)), ("Fotoğrafı zemin yap...", self.zemin_foto), ("Bu zemini bütün sayfalara uygula", self.zemini_yay)):
            b = QPushButton(ad)
            b.clicked.connect(lambda _, f=f: f())
            d.addWidget(b)

    def _renk_bolumu(self, d):
        self._baslik(d, "Renkler", "Bir renge tıkla, tasarımın her yerinde değişsin.")
        self.renk_izgara = Izgara("Bu tasarımda", 6, aralik=5)
        d.addWidget(self.renk_izgara)
        d.addWidget(QLabel("Hazır paletler", objectName="grup"))

        def resim(p):
            r = QPixmap(480, 60)
            c = QPainter(r)
            for i, x in enumerate(p):
                c.fillRect(i * 96, 0, 96, 60, QColor(x))
            c.end()
            r.setDevicePixelRatio(2)
            return r
        d.addWidget(Izgara(None, 1, [Kutucuk(ad, lambda p=p: resim(p), lambda _, a=ad: self.palet_uygula(a), 262, 40, True, birak=False) for ad, p in T.PALETLER.items()], 4))

    def _renkleri_goster(self):
        def resim(r):
            p = QPixmap(78, 78)
            p.fill(QColor(r))
            p.setDevicePixelRatio(2)
            return p
        var = T.renkler(self.sayfalar)[:24]
        if [k.ad for k in self.renk_izgara.kutucuklar] != var:
            self.renk_izgara.doldur([Kutucuk(r, lambda r=r: resim(r), lambda _, r=r: self._renk_sor(r), 39, 39, pay=0, birak=False) for r in var])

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
        if not self.s.w or not self.proje and len(self.sayfalar) == 1 and not self.s.katmanlar:
            self._hazir_ac(b, ad)
            return
        (w, h), (w2, h2) = ((x["w"], x["h"]) for x in (b["bilgi"], self.bilgi))
        yeni = [T.uyarla(s, w, h, w2, h2) if (w, h) != (w2, h2) else [k.kopya() for k in s] for s in b["sayfalar"]]
        self._sayfalari_yaz([*self.sayfalar[:self.yer], *yeni, *self.sayfalar[self.yer + 1:]], self.yer)

        yeri = self.gecmis[self.sira]

        def ayri():
            self._bekleyeni_yaz()
            if self.gecmis[self.sira] is yeri:  # sonradan başka iş yapıldıysa o geri alınmaz
                self.git(-1)
            if self.birakilabilir():
                self._hazir_ac(b, ad)
        self.bildir("Şablon bu sayfanın yerine geçti. Geri almak için Ctrl+Z.", dugme=("Ayrı tasarım olarak aç", ayri))
        self.bildirim_sure.start()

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
        k = T.yazi(y["metin"], x - en / 2, 0, en, max(4, round(y["boy"])), y.get("renk") or T.yazi_rengi(self.s.katmanlar), y["font"], y["kalin"], **ek)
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
            self._metin_koy({"metin": "Metin", "boy": 0.05 * min(self.s.w, self.s.h), "kalin": False, "font": "Montserrat"}, q)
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

    def _efekt_yaz(self, f):
        """Seçili yazıların efektini f(yazı) ile değiştirir; yazı yerinden oynamaz."""
        for x in self._hedefler():
            if x.yazi:
                self._kutu_uygula(x, {"efekt": f(x.yazi)})
        self.s.update()
        self.bekle.start()
        self._katman_goster()

    def efekt_sec(self, tur):
        self._efekt_yaz(lambda y: tur and yaziefekt.yeni(tur, y["renk"]))

    def _efekt_ayarla(self, alan, v):
        """Kaydırıcı yalnız aynı efekti taşıyan yazılara işler."""
        tur = self.efekt_kurulu
        self._efekt_yaz(lambda y: {**y["efekt"], alan: v} if (y.get("efekt") or {}).get("tur") == tur else y.get("efekt"))

    def _efekt_rengi(self, alan, ad):
        r = QColorDialog.getColor(QColor(self.s.katman().yazi["efekt"][alan]), self, ad)
        if r.isValid():
            self._efekt_ayarla(alan, r.name())

    def _efekt_goster(self, e):
        tur = e and e["tur"]
        for k in self.efekt_izgara.kutucuklar:
            if k.secili != (k.tur == tur):
                k.secili = k.tur == tur
                k.update()
        if self.efekt_kurulu != tur:
            d = self.efekt_panel.layout()
            while d.count():
                o = d.takeAt(0).widget()
                o.hide()
                o.deleteLater()
            self.efekt_kurulu, self.efekt_kutu = tur, {}
            for a, ad, _ in yaziefekt.TURLER[tur][1] if tur else ():
                b = self.efekt_kutu[a] = QPushButton(f" {ad}")
                b.clicked.connect(lambda _, a=a, ad=ad: self._efekt_rengi(a, ad))
                d.addWidget(b)
            for a, ad, az, cok, ilk in yaziefekt.TURLER[tur][2] if tur else ():
                b = self.efekt_kutu[a] = Kaydirici(ad, az, cok, 1, ilk, arac=True)
                b.degisti.connect(lambda v, a=a: self._efekt_ayarla(a, v))
                d.addWidget(b)
        self.efekt_panel.setVisible(bool(tur))
        for a, b in self.efekt_kutu.items():
            b.yaz(e[a]) if isinstance(b, Kaydirici) else b.setIcon(tema.renk_simgesi(e[a]))

    @staticmethod
    def _genislet(k, d):
        """Büyüyen yazıda en uzun kelime ortasından bölünmesin diye kutu genişler; hizalandığı kenar yerinde kalır."""
        b = k.kopya()
        b.yazi.update(d)
        olcu, y = QFontMetricsF(b._font()), k.yazi
        fark = min(max((olcu.horizontalAdvance(x) for x in y["metin"].split()), default=0) + 2, 30000) - y["en"]
        if fark > 0:
            d["en"] = y["en"] + fark
            kay = QTransform().rotate(k.aci).map(QPointF(-fark * k.olcek * {"sol": 0, "orta": 0.5, "sag": 1}[y["hiza"]], 0))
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
        if yol not in self.fotolar:
            self.fotolar = [yol, *self.fotolar][:EN_COK_FOTO]
            if "foto" in self.sayfa_i:
                self._fotolari_goster()
            if self.VERI:
                self._ayar_dosyasi().setValue("tasarim_foto", json.dumps(self.fotolar))

    def _resim_ekle(self, yol):
        self.foto_ekle(yol)

    # --- zemin ve renk ---

    def _zemin_yaz(self, yeni, yalniz):
        self._bitir()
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
        alt = [k for k in self.sayfalar[self.yer] if k.kilit and k.ad in (T.ZEMIN, T.DESEN)]
        self._sayfalari_yaz([T.zemin_koy(s, [k.kopya() for k in alt]) for s in self.sayfalar], self.yer)

    def palet_uygula(self, ad):
        self._bitir()
        var = T.renkler(self.sayfalar)
        if var:
            self._sayfalari_yaz(T.renk_degistir(self.sayfalar, T.palet_esle(var, T.PALETLER[ad])), self.yer)
        else:
            self.statusBar().showMessage("Tasarımda daha renk yok. Önce bir şablon seç ya da öğe ekle.", 6000)

    def renk_degis(self, eski, yeni):
        self._bitir()
        self._sayfalari_yaz(T.renk_degistir(self.sayfalar, {eski: yeni}), self.yer)

    def _renk_sor(self, eski):
        r = QColorDialog.getColor(QColor(eski), self, "Yeni renk")
        if r.isValid():
            self.renk_degis(eski, r.name())

    # --- görünüm eşitleme ---

    def _yukle(self, yer):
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
        self.yigin.setEnabled(bool(self.s.w))
        if self.acik_bolum == "renk":
            self._renkleri_goster()

    def _sayfa_listesi(self):
        super()._sayfa_listesi()
        l = self.sayfa_liste
        l.setMaximumWidth(sum(l.sizeHintForIndex(l.model().index(i, 0)).width() for i in range(l.count())) + 6)

    def _katman_goster(self):
        super()._katman_goster()
        self.kutu_panel.hide()
        k = self.s.katman()
        self.yazi_panel.setVisible(bool(k and k.yazi))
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
            for u in e.mimeData().urls():
                self.foto_ekle(u.toLocalFile(), q)

    def egitim(self):
        from egitim import tasarim_egitimi
        tasarim_egitimi(self)
