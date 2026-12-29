# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Alaz: dosyaları topluca başka biçime çevirme penceresi. Çevirmeyi cevir.py yapar."""
import os
from pathlib import Path

from PyQt5.QtCore import QEvent, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QAbstractItemView, QActionGroup, QCheckBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                             QPushButton, QScrollArea, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

import cevir
import cevirresim
import dil
import tema
from katman import Studyo
from parcalar import AnaPencere, Isci, SimgeEtiketi, kart, klasorde_goster

EN_COK = 2000  # listeye alınan dosya
BEKLIYOR, SURUYOR, HAZIR, OLMADI = "Bekliyor", "Çevriliyor", "Hazır", "Olmadı"
KALITELER = (("En iyi", 95), ("İyi", 90), ("Orta, daha küçük dosya", 80), ("Düşük, en küçük dosya", 60))
BOYLAR = (("Değişmesin", 0), ("4096 piksel", 4096), ("2560 piksel", 2560), ("1920 piksel", 1920), ("1280 piksel", 1280), ("800 piksel", 800))
VIDEO_BOYLARI = (("Değişmesin", 0), ("1080p", 1080), ("720p", 720), ("480p", 480))
DPILER = (("300 dpi, baskı", 300), ("200 dpi", 200), ("150 dpi, ekran", 150), ("96 dpi, en küçük", 96))
AYARLAR = {"kalite": ("Kalite", KALITELER), "uzun": ("Uzun kenar", BOYLAR), "sayfa": ("PDF sayfası", cevir.SAYFALAR), "dpi": ("Sayfaların ayrıntısı", DPILER),
           "video_boy": ("Videonun boyu", VIDEO_BOYLARI)}
RAFLAR = {"tek": ("Tek PDF", "birlestir", 2), "gorsel": ("Görsel", "resim", 0), "pdf": ("PDF", "sayfa", 2), "belge": ("Belge", "belge", 2),
          "ses": ("Ses", "nota", 3), "video": ("Video", "video", 3)}  # ad, simge, renginin tema.LOGO'daki sırası
DUGME_SAYISI = {"gorsel": 5, "belge": 4}  # kalan biçimler "Diğer" menüsünde
KARE = QSize(150, 84)
HUCRE = QSize(166, 136)
IKI_SUTUN = 1000  # raflar bu genişlikten sonra yan yana durabilir


def boyut(n):
    return f"{n / 1e6:.1f} MB".replace(".", ",") if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


class Is:
    """Listedeki dosya. ayar: sonucun hangi ayarlarla çıktığı; ayarlar değişince dosya yeniden bekler."""

    def __init__(self, yol):
        self.yol, self.tur, self.durum = yol, cevir.turu(yol), BEKLIYOR
        self.oran, self.cikti, self.notlar, self.hata, self.boy, self.ayar = 0.0, [], [], "", 0, None
        self.asil_boy = yol.stat().st_size if yol.exists() else 0
        self.resim, self.bilgi, self.istendi = None, "", False  # resim: QImage ya da ses dalgasının tepeleri

    def altyazi(self):
        """Adının altındaki satır."""
        if self.durum == HAZIR:
            return f"{len(self.cikti)} dosya" if len(self.cikti) > 1 else f"{boyut(self.asil_boy)} → {boyut(self.boy)}"
        if self.durum == OLMADI:
            return self.hata
        return ", ".join(filter(None, (self.bilgi, boyut(self.asil_boy))))


def kisa(ad):
    """"JPEG, her sayfa ayrı" ve "Word (DOCX)" düğmede kısa yazılır."""
    return ad.split(",")[0].split(" (")[0].replace("Küçültülmüş PDF", "Küçük PDF")


class DosyaCizer(QStyledItemDelegate):
    """Raftaki dosya: küçük resmi, adı, altında durumu. Üstüne gelince çıkarma düğmesi görünür."""

    def __init__(self, liste, pencere):
        super().__init__(liste)
        self.p = pencere

    def sizeHint(self, *_):
        return HUCRE

    @staticmethod
    def _carpi(r):
        return QRect(r.x() + 8 + KARE.width() - 26, r.y() + 11, 20, 20)

    def editorEvent(self, e, model, o, i):
        x = i.data(Qt.UserRole)
        if x and e.type() == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton and not self.p.suren and self._carpi(o.rect).contains(e.pos()):
            QTimer.singleShot(0, lambda: self.p.cikar([x]))  # tıklama bitmeden öğe silinmesin
            return True
        return False

    def _resim(self, c, x, r):
        yol = QPainterPath()
        yol.addRoundedRect(QRectF(r), 6, 6)
        c.save()
        c.setClipPath(yol)
        c.fillRect(r, QColor(tema.CUKUR))
        if isinstance(x.resim, list) and x.resim:
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.LOGO[3]))
            adim = (r.width() - 12) / len(x.resim)
            for n, t in enumerate(x.resim):
                h = max(3, t * (r.height() - 18))
                c.drawRoundedRect(QRectF(r.x() + 6 + n * adim, r.center().y() - h / 2, max(1.5, adim * 0.55), h), 1.2, 1.2)
        elif x.resim:
            im, sayfa = x.resim, x.tur in ("pdf", "belge")
            o = max(r.width() / im.width(), r.height() / im.height())
            if im.hasAlphaChannel() or max(im.width(), im.height()) < KARE.height() and not sayfa:  # logo ve simge kırpılmaz, küçük resim büyütülmez
                o = min(1, (r.width() - 16) / im.width(), (r.height() - 12) / im.height())
            w, h = im.width() * o, im.height() * o
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            c.drawImage(QRectF(r.center().x() + 0.5 - w / 2, r.y() if sayfa and h > r.height() else r.center().y() + 0.5 - h / 2, w, h), im)
            if x.tur == "video":
                c.setPen(Qt.NoPen)
                c.setBrush(QColor(0, 0, 0, 160))
                c.drawEllipse(QRectF(r.center().x() - 15, r.center().y() - 15, 30, 30))
                tema.simge("cal", "#ffffff").paint(c, QRect(r.center().x() - 7, r.center().y() - 7, 16, 16))
        else:
            tema.simge(RAFLAR[x.tur][1], tema.YAZI3).paint(c, QRect(r.center().x() - 13, r.center().y() - 13, 26, 26))
        c.restore()
        c.setPen(QPen(QColor(tema.CIZGI), 1))  # beyaz sayfa açık temada karta karışmasın
        c.setBrush(Qt.NoBrush)
        c.drawRoundedRect(QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)

    def paint(self, c, o, i):
        x, h = i.data(Qt.UserRole), o.rect
        r = QRect(h.x() + 8, h.y() + 8, KARE.width(), KARE.height())
        ustunde = bool(o.state & QStyle.State_MouseOver)
        c.save()
        c.setRenderHint(QPainter.Antialiasing)
        if x is None:  # sondaki ekleme karesi
            c.setPen(QPen(QColor(tema.VURGU if ustunde else tema.KENAR), 1.5, Qt.DashLine))
            c.drawRoundedRect(QRectF(r).adjusted(1, 1, -1, -1), 6, 6)
            tema.simge("yeni", tema.YAZI2).paint(c, QRect(r.center().x() - 10, r.y() + 18, 20, 20))
            c.setPen(QColor(tema.YAZI3))
            c.drawText(QRect(r.x(), r.y() + 42, r.width(), 26), Qt.AlignCenter, dil.c("Bırak ya da seç"))
            c.restore()
            return
        self.p.resim_iste(x)
        if o.state & QStyle.State_Selected or ustunde:
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI if o.state & QStyle.State_Selected else tema.UZERI))
            c.drawRoundedRect(QRectF(h).adjusted(1, 1, -1, -1), 8, 8)
        self._resim(c, x, r)
        if o.state & QStyle.State_Selected:
            c.setPen(QPen(QColor(tema.VURGU), 2))
            c.setBrush(Qt.NoBrush)
            c.drawRoundedRect(QRectF(r).adjusted(1, 1, -1, -1), 6, 6)
        sira = i.data(Qt.UserRole + 1)
        if sira:
            k = QRectF(r.x() + 6, r.y() + 6, max(20, c.fontMetrics().horizontalAdvance(str(sira)) + 12), 20)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.VURGU))
            c.drawRoundedRect(k, 6, 6)
            c.setPen(QColor(tema.VURGU_YAZI))
            c.drawText(k, Qt.AlignCenter, str(sira))
        if ustunde and not self.p.suren:
            k = self._carpi(h)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(0, 0, 0, 175))
            c.drawEllipse(k)
            c.setPen(QPen(QColor("#ffffff"), 1.6))
            m = k.adjusted(6, 6, -6, -6)
            c.drawLine(m.topLeft(), m.bottomRight())
            c.drawLine(m.topRight(), m.bottomLeft())
        c.setPen(QColor(tema.YAZI))
        c.drawText(QRect(r.x(), r.bottom() + 6, r.width(), 18), Qt.AlignLeft | Qt.AlignVCenter, c.fontMetrics().elidedText(x.yol.name, Qt.ElideMiddle, r.width()))
        alt = QRect(r.x(), r.bottom() + 24, r.width(), 16)
        if x.durum == SURUYOR:
            b = QRectF(alt.x(), alt.y() + 6, alt.width(), 4)
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.CUKUR))
            c.drawRoundedRect(b, 2, 2)
            c.setBrush(QColor(tema.VURGU))
            c.drawRoundedRect(QRectF(b.x(), b.y(), max(4, b.width() * x.oran), 4), 2, 2)
        else:
            f = c.font()
            f.setPixelSize(11)
            c.setFont(f)
            if x.durum in (HAZIR, OLMADI):
                sorunlu = x.durum == OLMADI or x.notlar
                tema.simge("uyari" if sorunlu else "tik", tema.HATA if x.durum == OLMADI else tema.VURGU if sorunlu else tema.LOGO[1]).paint(c, QRect(alt.x(), alt.y() + 1, 14, 14))
                alt.setLeft(alt.x() + 18)
            c.setPen(QColor(tema.HATA if x.durum == OLMADI else tema.YAZI3))
            c.drawText(alt, Qt.AlignLeft | Qt.AlignVCenter, c.fontMetrics().elidedText(dil.c(x.altyazi()), Qt.ElideRight, alt.width()))
        c.restore()


class DosyaListesi(QListWidget):
    """Rafın dosyaları. Kendi kaydırması yoktur: boyu içindekiler kadardır, bütün raflar birlikte kayar."""

    def __init__(self, ad, pencere):
        super().__init__()
        self.setObjectName("rafliste")
        self.setAccessibleName(f"{ad} dosyaları")
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setResizeMode(QListWidget.Adjust)
        self.setUniformItemSizes(True)
        self.setGridSize(HUCRE)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setMouseTracking(True)
        self.setFrameShape(QListWidget.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAcceptDrops(False)  # bırakılan dosyayı pencere alır
        self.setMinimumWidth(HUCRE.width() + 4)
        self.setItemDelegate(DosyaCizer(self, pencere))

    def boyunu_ayarla(self):
        sutun = max(1, (self.width() - 2) // HUCRE.width())
        self.setFixedHeight(-(-self.count() // sutun) * HUCRE.height() + 2)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.boyunu_ayarla()

    def wheelEvent(self, e):
        e.ignore()


class Raf(QWidget):
    """Bir türün dosyaları, ne olacakları ve ayarları."""

    def __init__(self, k, p):
        super().__init__()
        self.k, self.p, self.isler, self.sayi = k, p, [], 0
        self.ad, simge, _ = RAFLAR[k]
        dis = QVBoxLayout(self)
        dis.setContentsMargins(0, 0, 0, 0)
        d = kart(dis)
        d.setContentsMargins(14, 10, 8, 6)
        d.setSpacing(6)
        s = QHBoxLayout()
        s.setSpacing(8)
        self.simge, self.yazi = SimgeEtiketi(simge, tema.YAZI2, 18), QLabel(objectName="ipucu")
        self.ayar_d = QPushButton(tema.simge("faderler", tema.YAZI2), "", objectName="rafayar")
        self.menu = QMenu(self.ayar_d)
        self.menu.aboutToShow.connect(self._menu_kur)
        tema.menu_tak(self.ayar_d, self.menu)
        s.addStrut(28)  # ayarı olmayan rafın başlığı da aynı boyda
        for o in (self.simge, QLabel(self.ad, objectName="rafadi"), self.yazi):
            s.addWidget(o)
        s.addStretch(1)
        if k == "tek":
            for r, e in (("sola_ok", p.e_yukari), ("saga_ok", p.e_asagi)):
                o = QPushButton(tema.simge(r), "", objectName="rafayar")
                o.setAccessibleName(e.text())
                o.setToolTip(f"Seçili dosyayı {e.text().lower()} ({e.shortcut().toString()})")
                o.clicked.connect(e.trigger)
                e.changed.connect(lambda o=o, e=e: o.setEnabled(e.isEnabled()))
                s.addWidget(o)
        s.addWidget(self.ayar_d)
        d.addLayout(s)
        s = QHBoxLayout()
        s.setSpacing(6)
        self.dugmeler, self.digerleri, self.diger = {}, [], None
        if k == "tek":
            s.addWidget(QLabel("Bu sırayla tek belgeye girerler.", objectName="ipucu"))
        else:
            s.addWidget(QLabel("Ne olsun?", objectName="ipucu"))
            hedefler = cevir.TURLER[k][2]
            if k == "gorsel":
                hedefler = sorted(hedefler, key=lambda h: h[1] in (".bmp", ".ico"))  # PDF düğmelerde, az kullanılanlar menüde
            n = DUGME_SAYISI.get(k, len(hedefler))
            for ad, h in hedefler[:n]:
                self.dugmeler[h] = self._dugme(s, kisa(ad), ad, lambda _, h=h: self.hedef_sec(h))
            self.digerleri = hedefler[n:]
            if self.digerleri:
                self.diger = self._dugme(s, "Diğer", "Öbür biçimler", lambda _: p._yenile())  # basılınca işareti kendiliğinden değişmesin
                m = QMenu(self.diger)
                for ad, h in self.digerleri:
                    m.addAction(ad, lambda h=h: self.hedef_sec(h))
                m.aboutToHide.connect(p._yenile)
                tema.menu_tak(self.diger, m)
        s.addStretch(1)
        d.addLayout(s)
        L = self.liste = DosyaListesi(self.ad, p)
        L.itemSelectionChanged.connect(lambda: p._secildi(self))
        L.itemClicked.connect(lambda o: p.ekle_sor() if o.data(Qt.UserRole) is None else None)
        L.itemDoubleClicked.connect(lambda o: p.goster())
        L.setContextMenuPolicy(Qt.CustomContextMenu)
        L.customContextMenuRequested.connect(self._sag_tik)
        d.addWidget(L)
        self.uyari = QLabel(objectName="ipucu", wordWrap=True)
        self.uyari.setTextFormat(Qt.PlainText)
        d.addWidget(self.uyari)
        d.addStretch(1)
        self.renklen()

    @staticmethod
    def _dugme(s, ad, ipucu, islev):
        o = QPushButton(ad, objectName="bicim", checkable=True)
        o.setToolTip(ipucu)
        o.clicked.connect(islev)
        s.addWidget(o)
        return o

    def renklen(self):
        self.simge.renk = tema.LOGO[RAFLAR[self.k][2]]
        self.simge.yaz(RAFLAR[self.k][1])

    def hedef_sec(self, h):
        self.p._ayarla("hedef", {**self.p.a["hedef"], self.k: h})

    def _sag_tik(self, yer):
        o = self.liste.itemAt(yer)
        if o is None or o.data(Qt.UserRole) is None:
            return
        if not o.isSelected():
            self.liste.setCurrentItem(o)
        m, p = QMenu(self), self.p
        m.addActions([p.e_goster, *((p.e_yukari, p.e_asagi) if self.k == "tek" else ()), p.e_cikar])
        m.exec_(self.liste.viewport().mapToGlobal(yer))
        m.deleteLater()

    def _menu_kur(self):
        """Tek ayar doğrudan, birkaç ayar kendi alt menüsünde seçilir."""
        m, a, L = self.menu, cevir.raf_ayari(self.p.a, self.k), self.p.raf_ayarlari(self.k)
        m.clear()
        for k in L:
            ad, liste = AYARLAR[k]
            n = m
            if len(L) > 1:
                n = m.addMenu(f"{ad}: {next((x for x, v in liste if v == a[k]), a[k])}")
            grup = QActionGroup(n)
            for x, v in liste:
                e = n.addAction(x)
                e.setCheckable(True)
                e.setChecked(v == a[k])
                grup.addAction(e)
                e.triggered.connect(lambda _, k=k, v=v: self.p.raf_ayarla(self.k, k, v))

    def _ayar_yazisi(self, k, v):
        ad = next((x for x, y in AYARLAR[k][1] if y == v), str(v)).split(",")[0]
        return f"kalite {ad.replace("İ", "i").lower()}" if k == "kalite" else "boy aynı" if not v else ad

    def yenile(self, isler, ekleme, etkin):
        """isler: raftaki dosyalar; ekleme: sonda ekleme karesi olsun mu."""
        L, a = self.liste, cevir.raf_ayari(self.p.a, self.k)
        if (isler, ekleme) != (self.isler, L.count() > self.sayi):
            secili = {o.data(Qt.UserRole) for o in L.selectedItems()}
            L.blockSignals(True)
            L.clear()
            for n, i in enumerate((*isler, None) if ekleme else isler):
                o = QListWidgetItem(i.yol.name if i else "Dosya ekle")
                o.setData(Qt.UserRole, i)
                if i is None:
                    o.setFlags(Qt.ItemIsEnabled)
                elif self.k == "tek":
                    o.setData(Qt.UserRole + 1, n + 1)
                L.addItem(o)
                if i in secili and i is not None:
                    o.setSelected(True)
            L.blockSignals(False)
            self.isler, self.sayi = isler, len(isler)
            L.boyunu_ayarla()
        self.yazi.setText(f"{self.sayi} dosya")
        ayarlar = self.p.raf_ayarlari(self.k)
        self.ayar_d.setVisible(bool(ayarlar))
        yazi = ", ".join(self._ayar_yazisi(k, a[k]) for k in ayarlar)
        self.ayar_d.setText(f" {yazi[:1].upper()}{yazi[1:]}")
        self.ayar_d.setAccessibleName(f"{self.ad} ayarları")
        if self.k != "tek":
            h = self.p.a["hedef"][self.k]
            for x, o in self.dugmeler.items():
                o.setChecked(x == h)
            if self.diger:
                ad = next((ad for ad, x in self.digerleri if x == h), None)
                self.diger.setChecked(bool(ad))
                self.diger.setText(kisa(ad) if ad else "Diğer")
        for o in (*self.dugmeler.values(), self.diger, self.ayar_d):
            if o:
                o.setEnabled(etkin)
        self.durumlar()

    def durumlar(self):
        """Dosyaların durumu değişti: ipuçları ve rafın altındaki notlar."""
        notlar = []
        for n, i in enumerate(self.isler):
            m = [i.hata] if i.durum == OLMADI else i.notlar if i.durum == HAZIR else []
            notlar += [f"{i.yol.name}: {m[0]}"] if m else []
            self.liste.item(n).setToolTip("\n".join([str(i.yol), *([str(i.cikti[0] if len(i.cikti) == 1 else i.cikti[0].parent)] if i.cikti else []), *m]))
        self.uyari.setText("\n".join(notlar[:3]) + (f"\nve {len(notlar) - 3} dosyada daha not var; üstüne gelince okunur." if len(notlar) > 3 else ""))
        self.uyari.setVisible(bool(notlar))
        self.liste.viewport().update()


class CevirPenceresi(AnaPencere):
    AD, BOLUM = "Alaz", 10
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
        self.resimci = Isci(self, False)
        self.resimci.bitti.connect(self._resim_geldi)
        self.resimci.hata.connect(lambda *_: None)  # resmi çıkmayan dosyanın simgesi durur
        self._menu_kur()
        self._raflar_kur()
        self._yenile()

    # --- kuruluş ---

    def _raflar_kur(self):
        self.s = QWidget()
        d = QVBoxLayout(self.s)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        kap = QWidget()
        self.izgara = QGridLayout(kap)
        self.izgara.setContentsMargins(16, 12, 16, 12)
        self.izgara.setSpacing(12)
        self.raflar, self.dizilim = {k: Raf(k, self) for k in RAFLAR}, None
        for r in self.raflar.values():
            r.setParent(kap)
            r.hide()
        self.alan = QScrollArea(widgetResizable=True)
        self.alan.setFrameShape(QScrollArea.NoFrame)
        self.alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.alan.setWidget(kap)
        d.addWidget(self.alan, 1)
        self.serit = QWidget(objectName="altserit")
        self.serit.setAttribute(Qt.WA_StyledBackground)
        s = QHBoxLayout(self.serit)
        s.setContentsMargins(16, 10, 16, 10)
        s.setSpacing(12)
        s.addWidget(QLabel("Nereye", objectName="ad"))
        self.yer_d = QPushButton(objectName="yer")
        self.yer_d.setAccessibleName("Çevrilenlerin yeri")
        m = QMenu(self.yer_d)
        m.addAction("Klasör seç...", self.yer_sec)
        self.e_yanina = m.addAction("Dosyaların yanına", lambda: self._ayarla("klasor", ""))
        tema.menu_tak(self.yer_d, m)
        s.addWidget(self.yer_d)
        self.birlestir = QCheckBox("Hepsi tek PDF olsun")
        self.birlestir.setToolTip("PDF olacak dosyalar tek rafta toplanır, oradaki sırayla tek belgeye girer")
        self.birlestir.clicked.connect(lambda v: self._ayarla("birlestir", v))
        s.addWidget(self.birlestir)
        s.addStretch(1)
        self.baslat_d = QPushButton(tema.simge("cevir", tema.VURGU_YAZI), "Çevir", objectName="ana")
        self.baslat_d.setMinimumSize(190, 34)
        self.baslat_d.clicked.connect(lambda _: self.durdur() if self.suren else self.baslat())
        s.addWidget(self.baslat_d)
        d.addWidget(self.serit)
        self.setCentralWidget(self.s)
        self.statusBar().hide()  # söylenecekler bildirimde ve rafların altında
        self.bos = self._bos_ekran(self.s, "Dosyalarını buraya bırak", "Görsel, PDF, Word, ses, video karışık olabilir.",
                                   (("Dosya ekle...", "yeni", self.ekle_sor), ("Klasör ekle...", "klasor", self.klasor_ekle)))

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
        E(m, "Hepsini seç", self.hepsini_sec, "Ctrl+A", foto=False)
        self.e_yukari = E(m, "Öne al", lambda: self.tasi(-1), "Alt+Up", foto=False)
        self.e_asagi = E(m, "Arkaya al", lambda: self.tasi(1), "Alt+Down", foto=False)
        self.e_cikar = E(m, "Listeden çıkar", lambda: self.cikar(), "Delete", foto=False)
        self.e_bosalt = E(m, "Listeyi boşalt", self.bosalt, "Ctrl+Shift+Delete", foto=False)
        m.addSeparator()
        self.e_goster = E(m, "Çevrileni klasörde göster", self.goster, "Ctrl+Shift+G", foto=False)
        m = cubuk.addMenu("&Yardım")
        E(m, "Çevirici eğitimi", self.egitim, "F1", foto=False)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        for e, r, ad in ((ekle, "yeni", " Dosya ekle"), (klasor, "klasor", " Klasör ekle")):
            e.setIcon(tema.simge(r))
            e.setIconText(ad)
            e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")
            t.addAction(e)
        for e, r in ((self.e_goster, "goz"), (self.e_cikar, "sil"), (self.e_yukari, "sola_ok"), (self.e_asagi, "saga_ok"), (self.e_baslat, "cevir")):
            e.setIcon(tema.simge(r))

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
        self.isler += yeni
        self._yenile()
        if n := (f"Listeye en çok {EN_COK} dosya sığar, kalanı eklenmedi." if dolu else f"{atlanan} dosya bu biçimlerden değil, eklenmedi." if atlanan else "" if yeni else "Eklenecek yeni dosya yok."):
            self.bildir(n)
            self.bildirim_sure.start()  # kendiliğinden kapansın

    def _secili(self):
        """Seçili dosyalar, listedeki sırayla."""
        L = {o.data(Qt.UserRole) for r in self.raflar.values() for o in r.liste.selectedItems()}
        return [i for i in self.isler if i in L]

    def _secildi(self, raf):
        """Bir raftaki seçim öbür raflarınkini kaldırır; Hepsini seç hepsini birden seçer."""
        if raf.liste.selectedItems():
            for r in self.raflar.values():
                if r is not raf:
                    r.liste.blockSignals(True)
                    r.liste.clearSelection()
                    r.liste.blockSignals(False)
                    r.liste.viewport().update()
        self._eylemler()

    def hepsini_sec(self):
        for r in self.raflar.values():
            r.liste.blockSignals(True)
            r.liste.selectAll()
            r.liste.blockSignals(False)
            r.liste.viewport().update()
        self._eylemler()

    def sec(self, isler):
        for r in self.raflar.values():
            r.liste.blockSignals(True)
            for n, i in enumerate(r.isler):
                r.liste.item(n).setSelected(i in isler)
            r.liste.blockSignals(False)
            r.liste.viewport().update()
        self._eylemler()

    def cikar(self, isler=None):
        if not self.suren:
            L = set(self._secili() if isler is None else isler)
            self.isler = [i for i in self.isler if i not in L]
            for i in L:
                self.resimci.cikar(i)
            self._yenile()

    def bosalt(self):
        if not self.suren:
            self.isler = []
            self.resimci.bosalt()
            self._yenile()

    def tasi(self, yon):
        """Seçili dosyaları raflarında bir sıra öne ya da arkaya alır."""
        L = self._secili()
        raf = next((r.isler for r in self.raflar.values() if L and L[0] in r.isler), [])
        yer = [raf.index(i) for i in L if i in raf]
        if self.suren or not yer or yer[0] + yon < 0 or yer[-1] + yon >= len(raf):
            return
        for n in yer if yon < 0 else yer[::-1]:
            a, b = self.isler.index(raf[n]), self.isler.index(raf[n + yon])
            self.isler[a], self.isler[b] = self.isler[b], self.isler[a]
            raf = [*raf]
            raf[n], raf[n + yon] = raf[n + yon], raf[n]
        self._yenile()

    def goster(self):
        i = next((i for i in self._secili() if i.cikti), None)
        if i:
            klasorde_goster(i.cikti[0])

    def resim_iste(self, i):
        """Raf çizilirken çağrılır: yalnız ekrana gelen dosyanın küçük resmi çıkarılır."""
        if not i.istendi:
            i.istendi = True
            self.resimci.ekle(i, lambda: cevirresim.cikar(i.yol))

    def _resim_geldi(self, i, sonuc):
        i.resim, i.bilgi = sonuc
        for r in self.raflar.values():
            if i in r.isler:
                r.liste.viewport().update()

    # --- ayarlar ---

    def _ayarla(self, k, v):
        self.a[k] = v
        self._ini("cevirici", self.a)
        self._yenile()

    def raf_ayarla(self, raf, k, v):
        r = self.a["raflar"]
        self._ayarla("raflar", {**r, raf: {**r.get(raf, {}), k: v}})

    def raf_ayarlari(self, raf):
        """O raftaki dosyaların sonucunu değiştiren ayarlar."""
        if raf == "tek":  # belgeler kendi sayfalarıyla, PDF'ler olduğu gibi girer
            return ["kalite", "uzun", "sayfa"] if any(i.tur == "gorsel" for i in self._tekler()) else []
        return [k for k in cevir.RAF_AYARI if k in cevir.etkiler("x" + cevir.TURLER[raf][1][0], self.a)]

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
        tek, birlikte = cevir.raf_ayari(self.a, "tek"), {"tek": tuple(i.yol for i in tekler)}
        return {i: cevir.etkiler(i.yol, cevir.raf_ayari(self.a, i.tur)) for i in self.isler} | {i: cevir.etkiler(i.yol, tek) | birlikte for i in tekler}

    def _bekleyenler(self):
        return [i for i, a in self._ayarlari().items() if i.ayar != a]

    def _yenile(self):
        bekleyen, tekler = set(self._bekleyenler()) - set(self.suren), self._tekler()
        for i in self.isler:
            if i in bekleyen:
                i.durum, i.oran = BEKLIYOR, 0.0
        tek = set(tekler)
        icerik = {k: tekler if k == "tek" else [i for i in self.isler if i.tur == k and i not in tek] for k in RAFLAR}
        ilk = next((k for k in RAFLAR if icerik[k]), None)
        for k, r in self.raflar.items():
            r.yenile(icerik[k], k == ilk, not self.suren)
        self._diz()
        self.birlestir.setVisible(sum(self.a["hedef"][i.tur] == ".pdf" for i in self.isler) > 1)
        self.birlestir.setChecked(self.a["birlestir"])
        kl = self.a["klasor"]
        self.yer_d.setText(self.fontMetrics().elidedText(kl, Qt.ElideMiddle, 320) if kl else f"Dosyaların yanındaki {cevir.KLASOR} klasörü")
        self.yer_d.setToolTip(kl)
        self.e_yanina.setEnabled(bool(kl))
        self.bos.setVisible(not self.isler)
        self.alan.setVisible(bool(self.isler))
        self.serit.setVisible(bool(self.isler))
        self._eylemler()

    def _diz(self):
        """Az dosyalı raflar yan yana, çok dosyalı ya da tek kalan raf bütün genişlikte durur."""
        en = self.s.width() - 32
        sigan = (en - 12) // 2 // HUCRE.width() if en >= IKI_SUTUN else 0
        L = [[k, r.liste.count() <= sigan] for k, r in self.raflar.items() if r.isler]
        yeni, satir, sutun = [], 0, 0
        for n, (k, dar) in enumerate(L):
            if sutun and dar:
                yeni.append((k, satir, 1, 1))
                satir, sutun = satir + 1, 0
            elif dar and n + 1 < len(L) and L[n + 1][1]:
                yeni.append((k, satir, 0, 1))
                sutun = 1
            else:
                yeni.append((k, satir, 0, 2))
                satir += 1
        if yeni == self.dizilim:
            return
        eski, self.dizilim = len(self.dizilim or ()), yeni
        for r in self.raflar.values():
            self.izgara.removeWidget(r)
            r.setVisible(bool(r.isler))
        for k, satir, sutun, genis in yeni:
            self.izgara.addWidget(self.raflar[k], satir, sutun, 1, genis)
        for i in range(max(eski, len(yeni)) + 2):
            self.izgara.setRowStretch(i, 0)
        self.izgara.setRowStretch(len(yeni) + 1, 1)
        for i in (0, 1):
            self.izgara.setColumnStretch(i, 1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._diz()

    def _eylemler(self):
        secili, bos = self._secili(), not self.suren
        n = len(self._bekleyenler())
        self.e_baslat.setEnabled(bos and n > 0)
        self.e_dur.setEnabled(not bos)
        self.baslat_d.setEnabled(n > 0 or not bos)
        self.baslat_d.setText("Durduruluyor..." if self.kosu["dur"] and not bos else "Durdur" if not bos else f" {n} dosyayı çevir" if n else "Hepsi çevrildi" if self.isler else "Çevir")
        self.e_cikar.setEnabled(bos and bool(secili))
        for e in (self.e_yukari, self.e_asagi):
            e.setEnabled(bos and any(i in self.raflar["tek"].isler for i in secili))
        self.e_bosalt.setEnabled(bos and bool(self.isler))
        self.e_goster.setEnabled(any(i.cikti for i in secili))
        for o in (self.birlestir, self.yer_d):
            o.setEnabled(bos)

    def bildir(self, *a, **k):
        """Raflar yukarıdan dolar: bildirim altta durur ki dosyaları örtmesin."""
        super().bildir(*a, **k)
        alt = self.serit.mapTo(self, self.serit.rect().topLeft()).y() if self.isler else self.centralWidget().geometry().bottom()
        self.bildirim.move(self.bildirim.x(), alt - self.bildirim.height() - 16)

    def tema_degisti(self):
        for r in self.raflar.values():
            r.renklen()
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
            yazilan, notlar = cevir.cevir(i.yol, cevir.raf_ayari(a, i.tur), lambda o: ilerle(i, o))
            return yazilan, notlar, sum(y.stat().st_size for y in yazilan)

        def toplu_is():
            return cevir.tek_pdf([i.yol for i in birlikte], cevir.raf_ayari(a, "tek"), lambda n, o: ilerle(birlikte[n], o))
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
            self._raf(i).liste.viewport().update()

    def _raf(self, i):
        return self.raflar["tek" if i in self.raflar["tek"].isler else i.tur]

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
            self._raf(i).durumlar()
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
        for i in (self.isci, self.resimci):
            i.bosalt()
        for i in (self.isci, self.resimci):
            i.kapat()

    def egitim(self):
        from egitim import cevir_egitimi
        cevir_egitimi(self)
