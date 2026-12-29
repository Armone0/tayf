# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Çizim ve Sayfa'nın ortak düzenleme araçları: çoklu seçim, gruplama, kilit, hizalama, kopyala-yapıştır, ızgara ve cetvel."""
import io
import math
from pathlib import Path

from PyQt5.QtCore import QMimeData, QPointF, QRectF, QSettings, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF, QTransform
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout,
                             QWidget)

import ikon
import qr
import tema
import yuzen
from katman import BICIM, Katman, Sahne, Studyo, aci_oturt, grup_sonu, proje_bayt, proje_oku, resim_oku, taban, vektor_katmani, yoldan
from parcalar import VURGU, kart

PANO = "application/x-tayf-katman"
CETVEL = 18  # cetvelin ekrandaki kalınlığı
HIZALA = [("hiza_sol", "Sola hizala", "x", 0), ("hiza_orta", "Yatayda ortala", "x", 0.5), ("hiza_sag", "Sağa hizala", "x", 1),
          ("hiza_ust", "Üste hizala", "y", 0), ("hiza_dikey", "Dikeyde ortala", "y", 0.5), ("hiza_alt", "Alta hizala", "y", 1)]
DAGIT = [("dagit_x", "Yatay aralıkları eşitle", "x"), ("dagit_y", "Dikey aralıkları eşitle", "y")]


def kutusu(katmanlar):
    """Katmanları saran, tuvale paralel dikdörtgen. Çerçeveye konan fotoğrafın dışarıda kalan, görünmeyen kısmı sayılmaz."""
    r = QRectF()
    for k in [k for k in katmanlar if not k.kirp] or katmanlar:
        r = r.united(k.matris().mapRect(QRectF(0, 0, *k.boyut())))
    return r


def donustur(katmanlar, orta, aci=0.0, oran=1.0):
    """Katmanları ortak bir noktanın çevresinde birlikte döndürür ve büyütür."""
    T = QTransform().translate(orta.x(), orta.y()).rotate(aci).scale(oran, oran).translate(-orta.x(), -orta.y())
    for k in katmanlar:
        q = T.map(QPointF(k.x, k.y))
        k.x, k.y, k.olcek, k.aci = q.x(), q.y(), k.olcek * oran, (k.aci + aci) % 360


def ortak_aci(katmanlar):
    """Hepsi aynı açıdaysa o açı, değilse None. Çerçeve içindeki fotoğrafın açısına bakılmaz."""
    a = [k.aci for k in [k for k in katmanlar if not k.kirp] or katmanlar]
    return a[0] if a and all(min(abs(x - a[0]) % 360, 360 - abs(x - a[0]) % 360) < 0.01 for x in a) else None


def cerceve_olur(k):
    """Kapalı şekil fotoğrafa çerçeve olabilir; açık çizginin içi yoktur."""
    return bool(k.vektor) and not k.vektor.get("sembol") and not k.kirp and all(y["kapali"] for y in k.vektor["yollar"])


def cerceveye_koy(L, c, k):
    """k fotoğrafını L içindeki c şeklini dolduracak boyda içine koyar; eski fotoğrafın yerine geçer. Yeni sırasını döndürür."""
    (w, h), im = c.boyut(), k.im
    c.vektor["dolgu"] = c.vektor["dolgu"] or "#d9d9d9"  # içi boş şeklin içinde fotoğraf görünmez
    c.grup = c.grup or max(x.grup for x in L) + 1
    k.x, k.y, k.aci, k.kirp, k.grup = c.x, c.y, c.aci, True, c.grup
    k.olcek = min(max(w * c.olcek / im.width(), h * c.olcek / im.height(), 0.01), 100)
    i = next(i for i, x in enumerate(L) if x is c) + 1
    L[i:grup_sonu(L, i - 1)] = [k, *(x for x in L[i:grup_sonu(L, i - 1)] if not x.im)]
    return i


def adim_bul(en_az):
    """en_az'dan küçük olmayan ilk yuvarlak adım: 1, 2, 5, 10, 20, 50..."""
    us = 10.0 ** math.floor(math.log10(en_az))
    return next(us * c for c in (1, 2, 5, 10) if us * c >= en_az * 0.999)


class DuzenTuvali(Sahne):
    cizelge_istendi = pyqtSignal()  # tabloya ya da grafiğe çift tıklandı
    tiklandi = pyqtSignal(int)   # Taşı aracıyla tıklanan katmanın sırası
    secildi = pyqtSignal()       # ek değişti
    kaydirildi = pyqtSignal()    # ok tuşuyla taşındı
    izgara = cetvel = False
    birim = 1.0, "px", 20        # bir birim kaç piksel, adı, ızgara aralığı (birim)
    foto = False

    def __init__(self):
        super().__init__()
        self.ek = []             # etkin katmanla birlikte seçili olanlar
        self.toplu = self.lastik = None
        self.tek = None          # çift tıklanan çerçeve fotoğrafı: grubundan ayrı oynar

    # --- seçim ---

    def secililer(self):
        """Seçili katmanlar, alttan üste. Gruptan biri seçiliyse grubun tamamı seçilidir; Çizim'in arka planı çoklu seçime girmez."""
        k = self.katman()
        if k and k is self.tek:
            return [k]
        s = [x for x in self.katmanlar if x is k or any(x is y for y in self.ek)]
        g = {x.grup for x in s if x.grup}
        s = [x for x in self.katmanlar if x.grup in g or any(x is y for y in s)]
        return s[1:] if len(s) > 1 and s[0] is self.katmanlar[0] and self._zemin(0) else s

    def oynayan(self):
        return [k for k in self.secililer() if not k.kilit and not (k is self.katmanlar[0] and self._zemin(0))]

    def birimler(self):
        """Hizalanacak parçalar: her grup tek parça sayılır."""
        d = {}
        for k in self.oynayan():
            d.setdefault(k.grup or id(k), []).append(k)
        return list(d.values())

    def _zemin(self, i):
        return i < self.en_az and self.katmanlar[i].im

    def _altindaki(self, q):
        return next((i for i in range(len(self.katmanlar) - 1, -1, -1) if (k := self.katmanlar[i]).gorunur and not k.kilit
                     and not self._zemin(i) and k.isabet(q, 5 / self.olcek())
                     and (not k.kirp or (t := taban(self.katmanlar, i)) is None or self.katmanlar[t].gorunur
                          and self.katmanlar[t].isabet(q, 0))), None)

    def _yol_katmani(self):
        k = super()._yol_katmani()
        return None if k and k.kilit else k

    def _tutamaclar(self):
        if self.arac != "tasi":
            return None, {}
        s = self.oynayan()
        if not s:
            return None, {}
        ust = [k for k in s if not k.kirp]
        if len(s) == 1 or len(ust) == 1:  # çerçeveli fotoğrafın tutamaçları çerçevesiyle birlikte döner
            k0 = s[0] if len(s) == 1 else ust[0]
            i, self.aktif = self.aktif, next(i for i, k in enumerate(self.katmanlar) if k is k0)
            try:
                return super()._tutamaclar()
            finally:
                self.aktif = i
        r = self.gorunus().mapRect(kutusu(s))
        kose = [r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()]
        return kose, {"boyut": kose, "dondur": [QPointF(r.center().x(), r.top() - 26)]}

    def _gorunen_yer(self):
        r = super()._gorunen_yer()
        return r.adjusted(CETVEL, CETVEL, 0, 0) if self.cetvel else r

    # --- fare ---

    def mousePressEvent(self, e):
        if self.arac != "tasi" or e.button() != Qt.LeftButton or not self.w:
            super().mousePressEvent(e)
            return
        pos, q = e.localPos(), self.tuvale(e.localPos())
        self.son_ekran, self.daralt = pos, False
        tut = self._tutulan_yer(pos)
        if tut == "tasi":
            i, secili, ekle = self._altindaki(q), self.secililer(), bool(e.modifiers() & Qt.ShiftModifier)
            if i is None:  # boş yerden sürüklemek seçim çerçevesi çizer
                if not ekle:
                    self._ek_yaz([])
                self.tut, self.lastik = "lastik", [q, q]
                return
            k = self.katmanlar[i]
            icinde = any(k is x for x in secili)
            if ekle:
                kalan = [x for x in secili if x is not k and not (k.grup and x.grup == k.grup)]
                if not icinde:
                    self._sec([*secili, k], i)
                elif kalan:
                    self._sec(kalan, next(j for j, x in enumerate(self.katmanlar) if x is kalan[-1]))
                return
            if k is self.tek:
                secili = None
            self.daralt = icinde and k is not self.tek  # sürüklemeden bırakılırsa yalnız tıklanan seçili kalır
            if secili is not None:
                self._sec(secili if icinde else [], i)
        s = self.oynayan()
        k = s[0] if len(s) == 1 else self.katman()
        self.tut, self.tutulan, self.basla = tut, k, (q, k.x, k.y, k.olcek, k.aci)
        self.toplu = [(x, x.x, x.y, x.olcek, x.aci) for x in s] if len(s) > 1 else None
        self.orta, self.ilk_aci = kutusu(s).center(), ortak_aci(s) or 0.0

    def _sec(self, ek, i):
        self.tiklandi.emit(i)  # listeden geçer; o sırada bekleyen adım yazılabilir
        self._ek_yaz(ek)

    def _ek_yaz(self, ek):
        self.ek, self.tek = ek, None
        self.secildi.emit()
        self.update()

    def mouseMoveEvent(self, e):
        q = self.tuvale(e.localPos()) if self.w else None
        if self.tut == "lastik":
            self.lastik[1] = q
        elif self.toplu and self.tut in ("tasi", "boyut", "dondur"):
            self.fare = e.localPos()
            self._toplu_oynat(q, e.modifiers())
        else:
            super().mouseMoveEvent(e)
            return
        self.update()

    def _toplu_oynat(self, q, tuslar):
        a, b = self.basla[0] - self.orta, q - self.orta
        if self.tut == "tasi":
            d = q - self.basla[0]
            for k, x, y, _, _ in self.toplu:
                k.x, k.y = x + d.x(), y + d.y()
            self.kilavuz = []
            if not tuslar & Qt.ControlModifier:
                self._yapistir([k for k, *_ in self.toplu])
            return
        oran, aci = 1.0, 0.0
        if self.tut == "boyut":
            oran = math.hypot(b.x(), b.y()) / (math.hypot(a.x(), a.y()) or 1)
            oran = min(max(oran, *(0.01 / o for *_, o, _ in self.toplu)), *(100 / o for *_, o, _ in self.toplu))
        else:
            aci = math.degrees(math.atan2(b.y(), b.x()) - math.atan2(a.y(), a.x()))
            aci = aci_oturt(self.ilk_aci + aci, tuslar) - self.ilk_aci
        for k, x, y, o, eski in self.toplu:
            k.x, k.y, k.olcek, k.aci = x, y, o, eski
        donustur([k for k, *_ in self.toplu], self.orta, aci, oran)

    def mouseReleaseEvent(self, e):
        tut, toplu, lastik = self.tut, self.toplu, self.lastik
        self.toplu = self.lastik = None
        if tut == "lastik":
            self.tut = None
            self._lastik_sec(QRectF(*lastik).normalized(), e.modifiers() & Qt.ShiftModifier)
        elif toplu and tut in ("tasi", "boyut", "dondur"):
            self.tut, self.tutulan, self.kilavuz = None, None, []
            if not all(any(k is x for x in self.katmanlar) for k, *_ in toplu):  # sürüklerken silindi ya da geri alındı
                pass
            elif any((k.x, k.y, k.olcek, k.aci) != tuple(ilk) for k, *ilk in toplu):
                self.bitti.emit("tasi")
            elif self.daralt:
                self._ek_yaz([])
        else:
            super().mouseReleaseEvent(e)
        self.update()

    def _lastik_sec(self, r, ekle):
        if max(r.width(), r.height()) < 3 / self.olcek():
            return
        yeni = [i for i, k in enumerate(self.katmanlar) if k.gorunur and not k.kilit and not k.ayar and not self._zemin(i)
                and not (k.kirp and k.grup) and (b := kutusu([k])).intersects(r) and not b.contains(r)]  # çerçeve içinde çizildiyse o katman arka plandır
        if yeni:
            self._sec((self.secililer() if ekle else []) + [self.katmanlar[i] for i in yeni], yeni[-1])

    def mouseDoubleClickEvent(self, e):
        q = self.tuvale(e.localPos()) if self.w else None
        i = self._altindaki(q) if q and self.arac == "tasi" and e.button() == Qt.LeftButton else None
        if i is not None and self.katmanlar[i].yazi:
            self.yazi_istendi.emit(q)
        elif i is not None and self.katmanlar[i].vektor and self.katmanlar[i].vektor.get("cizelge"):
            self._sec([], i)
            self.secildi.emit()
            self.cizelge_istendi.emit()
        elif i is not None and self.katmanlar[i].kirp and self.katmanlar[i].im:
            self._sec([], i)
            self.tek = self.katmanlar[i]
            self.secildi.emit()
            self.update()
        else:
            self.mousePressEvent(e)

    def _yapistir(self, katmanlar):
        if not self.izgara:
            super()._yapistir(katmanlar)
            return
        r, adim = kutusu(katmanlar), self.birim[0] * self.birim[2]
        dx, dy = round(r.left() / adim) * adim - r.left(), round(r.top() / adim) * adim - r.top()
        for k in katmanlar:
            k.x, k.y = k.x + dx, k.y + dy

    def keyPressEvent(self, e):
        yon = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(e.key())
        if not yon or self.arac != "tasi" or self.tut or not self.oynayan():
            super().keyPressEvent(e)
            return
        n = 10 if e.modifiers() & Qt.ShiftModifier else 1
        for k in self.oynayan():
            k.x, k.y = k.x + yon[0] * n, k.y + yon[1] * n
        self.kaydirildi.emit()
        self.update()

    # --- çizim ---

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.w:
            return
        c, T = QPainter(self), self.gorunus()
        if self.izgara:
            self._izgara_ciz(c, T)
        self.ust_ciz(c, T)
        secili = self.secililer() if self.arac == "tasi" else []
        for k in secili:
            if len(secili) > 1 and not k.kirp or k.kilit:
                c.setPen(QPen(QColor(tema.YAZI2) if k.kilit else VURGU, 1, Qt.DashLine))
                c.drawPolygon((k.matris() * T).map(QPolygonF(QRectF(0, 0, *k.boyut()))))
        if self.lastik:
            r = T.mapRect(QRectF(*self.lastik).normalized())
            renk = QColor(VURGU)
            c.setPen(QPen(renk, 1))
            renk.setAlpha(40)
            c.fillRect(r, renk)
            c.drawRect(r)
        if self.cetvel:
            self._cetvel_ciz(c, T)

    def ust_ciz(self, c, T):
        """Katmanların üstüne, cetvelin altına çizilecekler (Sayfa'nın kenar çizgileri)."""

    def _izgara_ciz(self, c, T):
        adim = self.birim[0] * self.birim[2]
        while adim * T.m11() < 8:  # uzaktan bakınca çizgiler birbirine girmesin
            adim *= 2
        c.setPen(QPen(QColor(90, 130, 190, 90), 1))
        r = T.mapRect(QRectF(0, 0, self.w, self.h))
        for i in range(1, math.ceil(self.w / adim)):
            x = r.left() + i * adim * T.m11()
            c.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        for i in range(1, math.ceil(self.h / adim)):
            y = r.top() + i * adim * T.m11()
            c.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))

    def _cetvel_ciz(self, c, T):
        W, H, px = self.width(), self.height(), self.birim[0] * T.m11()  # px: bir birimin ekrandaki boyu
        buyuk = adim_bul(55 / px)
        c.fillRect(0, 0, W, CETVEL, QColor(tema.CUBUK))
        c.fillRect(0, 0, CETVEL, H, QColor(tema.CUBUK))
        f = c.font()
        f.setPixelSize(9)
        c.setFont(f)
        c.setPen(QPen(QColor(tema.YAZI2), 1))
        for yatay, bas, uz in ((True, T.dx(), W), (False, T.dy(), H)):
            for i in range(math.floor((CETVEL - bas) / px / buyuk * 5), math.ceil((uz - bas) / px / buyuk * 5) + 1):
                v = bas + i * buyuk / 5 * px
                if v < CETVEL:
                    continue
                boy = CETVEL if i % 5 == 0 else 5
                c.drawLine(QPointF(v, CETVEL - boy), QPointF(v, CETVEL)) if yatay else c.drawLine(QPointF(CETVEL - boy, v), QPointF(CETVEL, v))
                if i % 5 == 0:
                    c.save()
                    c.translate(v + 3, 9) if yatay else c.translate(9, v + 3)
                    if not yatay:
                        c.rotate(90)
                    c.drawText(QPointF(0, 0), f"{i // 5 * buyuk:g}")
                    c.restore()
        c.fillRect(0, 0, CETVEL, CETVEL, QColor(tema.CUBUK))
        c.drawText(QRectF(0, 0, CETVEL, CETVEL), Qt.AlignCenter, self.birim[1])


class DuzenStudyo(Studyo):
    SAHNE, OZET, EK_UZANTI = DuzenTuvali, "Belge özeti", ()

    def __init__(self):
        super().__init__()
        self.s.tiklandi.connect(lambda i: self.liste.setCurrentRow(len(self.s.katmanlar) - 1 - i))
        self.s.secildi.connect(self._secim_goster)
        self.s.cizelge_istendi.connect(self.cizelge_sec)
        self.s.kaydirildi.connect(self.bekle.start)
        self.s.kaydirildi.connect(self._yer_goster)
        if self.VERI:
            yuzen.YuzenCubuk.acik = self._ini("yuzen") is not False
            for ad, e in (("izgara", self.e_izgara), ("cetvel", self.e_cetvel)):
                e.setChecked(self._ayar_dosyasi().value(ad, False, type=bool))
                setattr(self.s, ad, e.isChecked())

    # --- panel ve menü ---

    def _panel_kur(self):
        super()._panel_kur()
        self.liste.setIconSize(QSize(124, 24))  # kilit ve grup işareti de sığar
        self.liste.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.liste.itemSelectionChanged.connect(self._liste_secildi)
        yer = kart(self.secili_ic, "Yer ve hizalama")
        self.yer_panel, d = yer.parentWidget(), QVBoxLayout()
        yer.addLayout(d)
        d.setSpacing(5)
        s = QHBoxLayout()
        s.setSpacing(4)
        self.grupla_d, self.grup_coz_d = QPushButton(tema.simge("grup"), " Grupla"), QPushButton("Grubu çöz")
        self.grupla_d.setToolTip("Seçilenler kendi renkleriyle kalır, birlikte seçilir ve taşınır (Ctrl+G)")
        self.grup_coz_d.setToolTip("Gruptakileri yeniden ayrı ayrı seçilebilir yapar (Ctrl+Shift+G)")
        self.grupla_d.clicked.connect(lambda: self.grupla())
        self.grup_coz_d.clicked.connect(lambda: self.grubu_ayir())
        s.addWidget(self.grupla_d)
        s.addWidget(self.grup_coz_d)
        d.addLayout(s)
        g, self.yer_kutu = QGridLayout(), {}
        g.setHorizontalSpacing(8)
        for i, (a, ad, az, cok) in enumerate((("x", "X", -1e5, 1e5), ("y", "Y", -1e5, 1e5), ("olcek", "Boyut", 1, 10000), ("aci", "Açı", -360, 360))):
            o = self.yer_kutu[a] = QDoubleSpinBox()
            o.setRange(az, cok)
            o.setDecimals(1)
            o.setPrefix("%" if a == "olcek" else "")
            o.setSuffix("°" if a == "aci" else "")
            o.setKeyboardTracking(False)
            o.setAccessibleName(ad)
            o.valueChanged.connect(lambda v, a=a: self._yer_yaz(a, v))
            g.addWidget(QLabel(ad, objectName="ad"), i // 2, i % 2 * 2)
            g.addWidget(o, i // 2, i % 2 * 2 + 1)
            g.setColumnStretch(i % 2 * 2 + 1, 1)
        for a in "xy":
            self.yer_kutu[a].setToolTip("Seçilenlerin sol üst köşesi, piksel")
        d.addLayout(g)
        s = QHBoxLayout()
        s.setSpacing(4)
        self.don_d = []
        for simge, yazi, ipucu, f in (("don_sol", "90°", "Sola 90° çevir", lambda: self.cevir(-90)), ("don_sag", "90°", "Sağa 90° çevir", lambda: self.cevir(90)),
                                      (None, "Düzelt", "Eğimi kaldırır, açıyı sıfırlar", self.aci_sifirla)):
            b = QPushButton(tema.simge(simge), yazi) if simge else QPushButton(yazi)
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b, 1)
            self.don_d.append(b)
        d.addLayout(s)
        self.sigdir_d = QPushButton(tema.simge("sigdir"), "Sayfaya sığdır")
        self.sigdir_d.setToolTip("Sayfadan taşan öğeyi içine sığacak kadar küçültür ve ortalar")
        self.sigdir_d.clicked.connect(lambda: self.sayfaya_sigdir())
        d.addWidget(self.sigdir_d)
        s = QHBoxLayout()
        s.setSpacing(2)
        self.hiza_dugme = {}
        for ad, ipucu, f in [*((a, i, lambda e=e, o=o: self.hizala(e, o)) for a, i, e, o in HIZALA), *((a, i, lambda e=e: self.dagit(e)) for a, i, e in DAGIT)]:
            b = self.hiza_dugme[ad] = QPushButton(tema.simge(ad), "")
            b.setIconSize(QSize(16, 16))
            b.setMinimumWidth(28)
            b.setStyleSheet("padding: 4px 2px")
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b)
        d.addLayout(s)
        self.foto_d = QPushButton(tema.simge("ac"), " Şekle fotoğraf koy")
        self.foto_d.setToolTip("Fotoğraf seçili şeklin içini doldurur. Sonra çift tıklayıp çerçevenin içinde kaydırabilirsin.")
        self.foto_d.clicked.connect(self.sekle_foto)
        d.addWidget(self.foto_d)
        self.ikon_d = QPushButton(tema.simge("yeni"), " İkonlar...")
        self.ikon_d.clicked.connect(self.ikon_sec)
        self.secili_ic.insertWidget(self.secili_ic.indexOf(self.vektor_panel), self.yer_panel)
        self._ozet_kur()

    # --- belge özeti: seçim yokken panelin tepesinde durur ---

    def _ozet_kur(self):
        d = kart(self.ozellikler.layout(), self.OZET)
        self.ozet_kart = d.parentWidget()
        self.ozellikler.layout().insertWidget(0, self.ozet_kart)

        def satir(ad, o):
            s, e = QHBoxLayout(), QLabel(ad, objectName="ad")
            e.setFixedWidth(108)
            s.addWidget(e)
            s.addWidget(o, 1)
            d.addLayout(s)
            o.ad = e
        self.ozet_boyut, self.ozet_renk = QLabel(), QPushButton(" Renk")
        self.ozet_boyut.setWordWrap(True)
        self.ozet_renk.setAccessibleName("Arka plan rengi")
        self.ozet_renk.clicked.connect(self._ozet_rengi_sec)
        satir("Boyut", self.ozet_boyut)
        satir("Arka plan", self.ozet_renk)
        s, self.ozet_ac = QHBoxLayout(), {}
        for ad, yazi in (("izgara", "Izgara"), ("cetvel", "Cetvel")):
            b = self.ozet_ac[ad] = QCheckBox(yazi)
            b.clicked.connect(lambda _, a=ad: getattr(self, f"e_{a}").trigger())
            s.addWidget(b, 1)
        d.addSpacing(2)
        d.addLayout(s)
        s = QHBoxLayout()
        s.setSpacing(4)
        self.ozet_ekle = []
        for ad, simge, f, ipucu in (("Yazı", "yazi", lambda: self._arac("yazi"), "Yazı aracını seçer; tuvale tıklayıp yaz"),
                                    ("Şekil", "sekil", lambda: self._arac("sekil"), "Şekil aracını seçer; tuvalde sürükle"),
                                    ("Resim", "ac", self.resim_ekle, "Diskten resim ekler")):
            b = QPushButton(tema.simge(simge), f" {ad}")
            b.setToolTip(ipucu)
            b.clicked.connect(lambda _, f=f: f())
            s.addWidget(b, 1)
            self.ozet_ekle.append(b)
        d.addSpacing(4)
        d.addLayout(s)
        self.ozet_kart.hide()

    def _ozet_goster(self):
        s = self.s
        self.ozet_kart.setVisible(self.BOLUM in (2, 3) and bool(s.w) and self._secimsiz())
        if self.ozet_kart.isHidden():
            return
        self.ozet_boyut.setText(self._ozet_boyutu())
        r = self._ozet_rengi()
        self.ozet_renk.setEnabled(r is not None)
        self.ozet_renk.setIcon(tema.renk_simgesi(r))
        self.ozet_renk.setToolTip("Arka planın rengini değiştirir" if r else "Arka plan düz renk değil; altına yeni bir şekil koyabilirsin")
        for ad, b in self.ozet_ac.items():
            b.setChecked(getattr(self, f"e_{ad}").isChecked())

    def _secimsiz(self):
        """Hiçbir şey ya da yalnız arka plan seçili."""
        secili = self.s.secililer()
        return all(self.s._zemin(i) for i, k in enumerate(self.s.katmanlar) if any(k is x for x in secili))

    def _ozet_boyutu(self):
        return f"{self.s.w} × {self.s.h} px"

    def _ozet_rengi(self):
        """Arka plan tek renkse o renk, resimse ya da yoksa None."""
        if not self.s.katmanlar or not self.s._zemin(0):
            return None
        im = self.s.katmanlar[0].im
        r = {im.pixelColor(x * (im.width() - 1) // 4, y * (im.height() - 1) // 4).name() for x in range(5) for y in range(5)}
        return r.pop() if len(r) == 1 else None

    def _ozet_rengi_sec(self):
        r = QColorDialog.getColor(QColor(self._ozet_rengi()), self, "Arka plan rengi")
        if r.isValid():
            self.zemin_boya(r.name())

    def zemin_boya(self, renk):
        self._bekleyeni_yaz()
        k = self.s.katmanlar[0]
        im = QImage(k.im.size(), k.im.format())
        im.fill(QColor(renk))
        k.im, k.bagli = im, None
        k.degisti()
        self.adim()

    def _secenek_kur(self):
        super()._secenek_kur()
        self.arac_ic.insertWidget(self.arac_ic.indexOf(self.renk) + 1, self.ikon_d)

    def _menu_kur(self):
        super()._menu_kur()
        E, menu = self._eylem, {x.text().replace("&", ""): x.menu() for x in self.menuBar().actions()}
        m = menu["Düzen"]
        m.addSeparator()
        E(m, "Kes", self.kes, "Ctrl+X")
        E(m, "Kopyala", self.kopyala, "Ctrl+C")
        E(m, "Yapıştır", self.yapistir, "Ctrl+V")
        m.addSeparator()
        E(m, "Hepsini seç", self.hepsini_sec, "Ctrl+A")
        m, ilk = menu["Katman"], menu["Katman"].actions()[0]
        ek = QMenu(self)
        E(ek, "Grupla", self.grupla, "Ctrl+G")
        E(ek, "Grubu çöz", self.grubu_ayir, "Ctrl+Shift+G")
        self.e_kilit = E(ek, "Kilitle", lambda _: self.kilitle(), "Ctrl+Alt+L", True)
        h = ek.addMenu("Hizala")
        for r, ad, e, o in HIZALA:
            E(h, ad, lambda e=e, o=o: self.hizala(e, o)).setIcon(tema.simge(r))
        h.addSeparator()
        for r, ad, e in DAGIT:
            E(h, ad, lambda e=e: self.dagit(e)).setIcon(tema.simge(r))
        h = ek.addMenu("Döndür")
        for ad, f in (("Sola 90° çevir", lambda: self.cevir(-90)), ("Sağa 90° çevir", lambda: self.cevir(90)), ("180° çevir", lambda: self.cevir(180)),
                      ("Düzelt (açıyı sıfırla)", self.aci_sifirla)):
            E(h, ad, f)
        E(ek, "Sayfaya sığdır", self.sayfaya_sigdir)
        self._ek_menu = ek  # eylemlerin sahibi
        ek.addSeparator()
        E(ek, "İkon ekle...", self.ikon_sec, "Ctrl+Shift+I")
        E(ek, "QR kod...", self.qr_sec, "Ctrl+Shift+Q")
        E(ek, "Barkod...", self.barkod_sec)
        E(ek, "Tablo ve grafik...", self.cizelge_sec)
        E(ek, "Şekle fotoğraf koy...", self.sekle_foto, "Ctrl+Shift+F")
        ek.addSeparator()
        m.insertActions(ilk, ek.actions())
        m = menu["Görünüm"]
        m.addSeparator()
        self._yuzen_kur(m)
        self.e_izgara = E(m, "Izgara (taşırken yapışır)", lambda v: self._goster("izgara", v), "Ctrl+I", True, foto=False)
        self.e_cetvel = E(m, "Cetvel", lambda v: self._goster("cetvel", v), "Ctrl+R", True, foto=False)

    def _yuzen_kur(self, m):
        c = self.yuzen = yuzen.YuzenCubuk(self.s, self._yuzen_yeri, self._yuzen_duzenle)
        c.ekle("kopyala", "kopyala", "Çoğalt (Ctrl+J)", self.cogalt)
        c.ekle("sil", "sil", "Sil (Delete)", self.sil)
        c.ekle("kilit", "kilit", "Kilidi aç (Ctrl+Alt+L)", self.kilitle)
        c.ayrac()
        c.diger_ekle((("yukari", "one", "Bir üste taşı", "Ctrl+]", lambda: self.sirala(1)), ("asagi", "arkaya", "Bir alta taşı", "Ctrl+[", lambda: self.sirala(-1)), None,
                      ("grup", "grup", "Grupla", "Ctrl+G", self.grupla), ("kilit", "kilitacik", "Kilitle", "Ctrl+Alt+L", self.kilitle)))
        yuzen.menuye_ekle(self, m, c)

    def _yuzen_yeri(self):
        """Seçimin tutamaçlarıyla birlikte tuvaldeki yeri; araç çubuğu yakışmıyorsa None."""
        s = self.s
        if not s.w or s.arac != "tasi" or s.tut or s.tek or self._secimsiz() or getattr(s, "yaziliyor", False):
            return None
        kose, t = s.tutamaclar()
        if kose:
            return yuzen.noktalar_kutusu([*kose, *(q for L in t.values() for q in L)])
        return s.gorunus().mapRect(kutusu(s.secililer())) if s.secililer() else None

    def _yuzen_duzenle(self, c):
        c.kilit_goster(all(k.kilit for k in self.s.secililer()))
        c.e["grup"].setVisible(len(self.s.birimler()) > 1)

    def _ayar_dosyasi(self):
        return QSettings(str(self.VERI / "ayarlar.ini"), QSettings.IniFormat)

    def _goster(self, ad, v):
        setattr(self.s, ad, v)
        self.ozet_ac[ad].setChecked(v)
        self.s.update()
        if self.VERI:
            self._ayar_dosyasi().setValue(ad, v)

    # --- seçimi eşitleme ---

    def _yenile(self):
        self.s.ek = [k for k in self.s.ek if any(k is x for x in self.s.katmanlar)]
        super()._yenile()
        n = len(self.s.katmanlar)
        self.liste.blockSignals(True)
        for i, k in enumerate(self.s.katmanlar):
            if k.kilit or k.grup:
                o = self.liste.item(n - 1 - i)
                aciklama = " · ".join(a for a, var in (("Kilitli", k.kilit), (f"Grup {k.grup}", k.grup)) if var)
                o.setToolTip(aciklama)
                o.setData(Qt.AccessibleDescriptionRole, aciklama)
                o.setIcon(self._isaretli(o.icon(), [a for a, var in (("kilit", k.kilit), ("grup", k.grup)) if var]))
        self.liste.blockSignals(False)
        self._secim_goster()

    def _isaretli(self, simge, ekler):
        """Katmanın küçük resminin yanına kilit ve grup işareti koyar."""
        yeni = QIcon()
        for kip in (QIcon.Normal, QIcon.Selected):
            r = simge.pixmap(self.liste.iconSize(), kip)
            o = r.devicePixelRatio()
            p = QPixmap(round(r.width() + 18 * len(ekler) * o), r.height())
            p.setDevicePixelRatio(o)
            p.fill(Qt.transparent)
            c = QPainter(p)
            c.drawPixmap(0, 0, r)
            for i, ad in enumerate(ekler):
                boy = 13
                c.drawPixmap(QRectF(r.width() / o + 5 + 18 * i, (r.height() / o - boy) / 2, boy, boy), tema._ciz(ad, tema.YAZI2, 2 * boy), QRectF(0, 0, 2 * boy, 2 * boy))
            c.end()
            yeni.addPixmap(p, kip)
        return yeni

    def _secim_goster(self):
        """Tuvaldeki seçimi listeye, panele ve menüye yansıtır."""
        s, n = self.s.secililer(), len(self.s.katmanlar)
        self.liste.blockSignals(True)
        for i, k in enumerate(self.s.katmanlar):
            self.liste.item(n - 1 - i).setSelected(any(k is x for x in s))
        self.liste.blockSignals(False)
        self.liste.viewport().update()
        self._yer_goster()
        if self.s.tek:
            self.statusBar().showMessage("Fotoğrafı çerçevenin içinde sürükle ya da köşesinden büyüt. Bitince boş bir yere tıkla.")

    def _liste_secildi(self):
        s, n = self.s, len(self.s.katmanlar)
        s.tek = None
        s.ek = [s.katmanlar[n - 1 - i] for i in sorted(self.liste.row(o) for o in self.liste.selectedItems())]
        if len(s.ek) > 1 and s._zemin(0) and s.ek[0] is s.katmanlar[0]:
            del s.ek[0]
        if s.ek and not any(k is s.katman() for k in s.ek):  # Ctrl ile etkin olan bırakıldı
            s.aktif = next(i for i, k in enumerate(s.katmanlar) if k is s.ek[0])
            self._katman_goster()
        self._secim_goster()
        s.update()

    def _katman_goster(self):
        super()._katman_goster()
        self._yer_goster()

    def _yer_goster(self):
        s = self.s.secililer()
        oynar = bool(self.s.oynayan())
        self.yer_panel.setVisible(any(not self.s._zemin(i) for i, k in enumerate(self.s.katmanlar) if any(k is x for x in s)))  # arka plan yerinde durur
        self.foto_d.setVisible(self._cerceve() is not None)
        self._ozet_goster()
        self.e_kilit.setChecked(bool(s) and all(k.kilit for k in s))
        if s:
            r, ust = kutusu(self.s.oynayan() or s), [k for k in s if not k.kirp] or s
            k, aci = ust[0], ortak_aci(s)
            for a, v in (("x", r.left()), ("y", r.top()), ("olcek", k.olcek * 100), ("aci", aci or 0)):
                o = self.yer_kutu[a]
                o.blockSignals(True)
                o.setValue(v)
                o.blockSignals(False)
                o.setEnabled(oynar and (a in "xy" or len(ust) == 1 or a == "aci" and aci is not None))
            for b in self.don_d:
                b.setEnabled(oynar)
            self.don_d[2].setEnabled(oynar and any(k.aci % 360 for k in ust))
            self.sigdir_d.setVisible(oynar and not QRectF(-1, -1, self.s.w + 2, self.s.h + 2).contains(r))
            gruplar = {k.grup for k in ust if k.grup}
            self.grupla_d.setVisible(len(self.s.birimler()) > 1)
            self.grup_coz_d.setVisible(oynar and any(sum(k.grup == g for k in ust) > 1 for g in gruplar))
            self.secili_ad.setText(f"Seçili: {ust[0].ad if len(ust) == 1 else f'{len(ust)} öğe'}")
            self._karisik_goster()
        n = len(self.s.birimler())
        for ad, b in self.hiza_dugme.items():
            b.setEnabled(n > 0)
            b.setVisible(n > 2 or not ad.startswith("dagit"))

    def _hedefler(self):
        """Çerçevedeki fotoğraf çerçevesiyle birlikte seçiliyse ayar çerçeveye uygulanır; ikisine birden uygulansa etkisi katlanırdı."""
        s = self.s.secililer()
        s = [k for k in s if not k.kirp] or s
        return [k for k in s if not k.kilit] or s

    def _karisik_goster(self):
        """Seçililerin değeri farklıysa sağdaki ayar bunu söyler; oynatınca hepsi aynı değeri alır."""
        s = self._hedefler()
        if not s:
            return
        for o, alan in ((self.karisim, "karisim"), (self.opaklik, "opaklik")):
            farkli = len({getattr(k, alan) for k in s}) > 1
            if o is self.opaklik:
                o.yaz(s[-1].opaklik * 100)
                o.ad.setText("Opaklık (karışık)" if farkli else "Opaklık")
            else:
                o.setCurrentText(s[-1].karisim)
                o.setToolTip("Seçililerin karışımı farklı; seçersen hepsi aynı olur" if farkli else "Karışım: katmanın alttakilerle nasıl birleşeceği")

    def _oynayan(self):
        """Değiştirilebilir seçili katmanlar; hepsi kilitliyse uyarır."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        s = self.s.oynayan()
        if not s:
            k = self.s.katman()
            self.statusBar().showMessage("Seçili katman yok." if not k else "Seçili katman kilitli. Katman menüsünden kilidini aç." if k.kilit else
                                         "Arka plan yerinden oynamaz.", 6000)
        return s

    # --- yer ---

    def _yer_yaz(self, a, v):
        s = self.s.oynayan()
        if not s:
            return
        if a in "xy":
            r = kutusu(s)
            fark = v - (r.left() if a == "x" else r.top())
            for k in s:
                setattr(k, a, getattr(k, a) + fark)
        else:
            k = ([k for k in s if not k.kirp] or s)[0]
            orta = QPointF(k.x, k.y) if len(s) == 1 else kutusu(s).center()
            donustur(s, orta, v - k.aci if a == "aci" else 0, v / 100 / k.olcek if a == "olcek" else 1)
        self.s.update()
        self.bekle.start()
        self._yer_goster()

    def cevir(self, aci):
        """Seçilenleri ortak ortalarının çevresinde çevirir."""
        s = self._oynayan()
        if s:
            donustur(s, kutusu(s).center(), aci)
            self.adim()

    def aci_sifirla(self):
        """Her parça kendi ortasında düzelir; grup, dizilişi bozulmadan birlikte döner."""
        if not self._oynayan():
            return
        for b in self.s.birimler():
            aci = ortak_aci(b)
            if aci is None:
                aci = next(k for k in b if not k.kirp or len(b) == 1).aci
            donustur(b, kutusu(b).center(), -aci)
        self.adim()

    def sayfaya_sigdir(self):
        s = self._oynayan()
        if s:
            r = kutusu(s)
            donustur(s, r.center(), 0, min(1, self.s.w / r.width(), self.s.h / r.height()))
            for k in s:
                k.x, k.y = k.x + self.s.w / 2 - r.center().x(), k.y + self.s.h / 2 - r.center().y()
            self.adim()

    def sekil_ayir(self):
        yeni = super().sekil_ayir()
        if yeni:
            self.s.ek = yeni
            self._secim_goster()
        return yeni

    def hizala(self, eksen, oran):
        """Birden çok parça kendi aralarında, tek parça tuvale göre hizalanır."""
        if not self._oynayan():
            return
        p = self.s.birimler()
        hedef = kutusu(self.s.oynayan()) if len(p) > 1 else QRectF(0, 0, self.s.w, self.s.h)
        for b in p:
            r = kutusu(b)
            fark = (hedef.left() + (hedef.width() - r.width()) * oran - r.left() if eksen == "x" else
                    hedef.top() + (hedef.height() - r.height()) * oran - r.top())
            for k in b:
                setattr(k, eksen, getattr(k, eksen) + fark)
        self.adim()

    def dagit(self, eksen):
        """En baştaki ve en sondaki yerinde kalır, aradaki boşluklar eşitlenir."""
        if not self._oynayan():
            return
        p = [(b, r.left(), r.width()) if eksen == "x" else (b, r.top(), r.height()) for b in self.s.birimler() for r in [kutusu(b)]]
        if len(p) < 3:
            self.statusBar().showMessage("Aralık eşitlemek için en az üç katman ya da grup seç.", 6000)
            return
        p.sort(key=lambda t: t[1] + t[2] / 2)
        yer = p[0][1]
        bosluk = (p[-1][1] + p[-1][2] - yer - sum(t[2] for t in p)) / (len(p) - 1)
        for b, bas, boy in p:
            for k in b:
                setattr(k, eksen, getattr(k, eksen) + yer - bas)
            yer += boy + bosluk
        self.adim()

    # --- grup ve kilit ---

    def hepsini_sec(self):
        s = [i for i, k in enumerate(self.s.katmanlar) if k.gorunur and not k.kilit and not self.s._zemin(i)]
        if s:
            self._arac("tasi")
            self.s._sec([self.s.katmanlar[i] for i in s], s[-1])

    def grupla(self):
        s = self._oynayan()
        if len(s) < 2:
            if s:
                self.statusBar().showMessage("Gruplamak için birkaç katman seç: Shift ile tıkla ya da boş yerden sürükle.", 6000)
            return
        no = max(k.grup for k in self.s.katmanlar) + 1
        for k in s:
            k.grup = no
        self.adim()

    def grubu_ayir(self):
        """Çerçeve ile içindeki fotoğraf ayrılmaz; yoksa çerçeve taşınınca fotoğraf geride kalıp kaybolur."""
        L, s = self.s.katmanlar, [k for k in self._oynayan() if k.grup]
        if sum(not k.kirp for k in s) < 2:
            if s:
                self.statusBar().showMessage("Fotoğraf çerçevesine bağlı. Yalnız onu oynatmak için çift tıkla.", 6000)
            return
        self.s.ek = s
        for k in s:
            k.grup = 0
        for i, k in enumerate(L):
            if any(k is x for x in s) and not k.kirp and grup_sonu(L, i) > i + 1:
                no = max(x.grup for x in L) + 1
                for x in L[i:grup_sonu(L, i)]:
                    x.grup = no
        self.adim()

    def kilitle(self):
        self._bekleyeni_yaz()
        s = self.s.secililer()
        ac = all(k.kilit for k in s)
        for k in s:
            k.kilit = not ac
        if s:
            self.adim()

    # --- kopyala, yapıştır ---

    def _ekle(self, katmanlar):
        """Katmanları seçilenlerin üstüne koyar ve seçer. Grup numaraları buradakilerle karışmaz."""
        self._bekleyeni_yaz()
        L, secili = self.s.katmanlar, self.s.secililer()
        en_cok, eski = max((k.grup for k in L), default=0), sorted({k.grup for k in katmanlar if k.grup})
        while any(abs(x.x - katmanlar[0].x) < 1 and abs(x.y - katmanlar[0].y) < 1 for x in L):  # aslının üstünü örtmesin
            for k in katmanlar:
                k.x, k.y = k.x + self.s.w * 0.02, k.y + self.s.w * 0.02
        for k in katmanlar:
            k.grup, k.kilit = en_cok + 1 + eski.index(k.grup) if k.grup else 0, False
        katmanlar[0].kirp = False
        i = grup_sonu(L, next(i for i, x in enumerate(L) if x is secili[-1])) if secili else len(L)
        L[i:i] = katmanlar
        self.s.aktif, self.s.ek = i + len(katmanlar) - 1, katmanlar
        self._arac("tasi")
        self.adim()

    def kopyala(self):
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        s = [k.kopya() for k in self.s.secililer()]
        if not s:
            self.statusBar().showMessage("Seçili katman yok.", 5000)
            return False
        for k in s:
            k.bagli = None  # fotoğrafın dosya yolu panoya çıkmasın
        m = QMimeData()

        def yaz():
            m.setData(PANO, proje_bayt(self.s.w, self.s.h, s))
        if not self._dene("Kopyalanamadı", yaz):
            return False
        if len(s) == 1 and s[0].yazi:
            m.setText(s[0].yazi["metin"])
        QApplication.clipboard().setMimeData(m)
        self.statusBar().showMessage(f"{len(s)} katman kopyalandı." if len(s) > 1 else "Kopyalandı.", 4000)
        return True

    def kes(self):
        if self._oynayan() and self.kopyala():
            self.sil()

    def yapistir(self):
        """Tayf'tan kopyalanan katmanlar; yoksa panodaki resim ya da yazı."""
        m = QApplication.clipboard().mimeData()
        if m.hasFormat(PANO):
            self._dene("Yapıştırılamadı", lambda: self._pano_ekle(bytes(m.data(PANO))))
        elif m.hasImage():
            im = QImage(m.imageData()).convertToFormat(BICIM)
            if not im.isNull():
                self.foto_koy(im, "Yapıştırılan")
        elif m.text().strip():
            self.yazi_ekle({"metin": m.text().strip()[:20000], "font": "Segoe UI", "boy": max(4, round(self.s.w / 50)), "renk": self.s.renk.name(),
                            "kalin": False, "italik": False}, QPointF(self.s.w / 2, self.s.h / 2))
        else:
            self.statusBar().showMessage("Panoda yapıştırılacak katman, resim ya da yazı yok.", 5000)

    def _pano_ekle(self, bayt):
        _, _, katmanlar = proje_oku(io.BytesIO(bayt), self.METIN)
        for k in katmanlar:
            k.bagli = None
        orta = kutusu(katmanlar).center()
        if not QRectF(0, 0, self.s.w, self.s.h).contains(orta):  # daha büyük bir sayfadan geldi
            for k in katmanlar:
                k.x, k.y = k.x + self.s.w / 2 - orta.x(), k.y + self.s.h / 2 - orta.y()
        self._ekle(katmanlar)

    def cizim_al(self, w, h, katmanlar):
        """Tulpar'dan ya da Akana'dan gelen şekil ve yazılar ortaya gelir; sayfadan büyükse küçülür. Kendi grupları yoksa tek grup olurlar."""
        gruplu, o = any(k.grup for k in katmanlar), min(1, self.s.w / w, self.s.h / h)
        for k in katmanlar:
            k.x, k.y, k.olcek = self.s.w / 2 + (k.x - w / 2) * o, self.s.h / 2 + (k.y - h / 2) * o, k.olcek * o
            k.grup = k.grup if gruplu else int(len(katmanlar) > 1)
        self._pano_ekle(proje_bayt(self.s.w, self.s.h, katmanlar))

    # --- çerçeveye fotoğraf, ikon ---

    def _cerceve(self):
        """Fotoğraf konabilecek seçili şekil; içindeki fotoğraf seçiliyse onun çerçevesi."""
        L, k = self.s.katmanlar, self.s.katman()
        if k and k.kirp and k.im and (i := taban(L, self.s.aktif)) is not None:
            k = L[i]
        return k if k and not k.kilit and cerceve_olur(k) else None

    def foto_koy(self, im, ad, cerceve=None, bagli=None):
        """Fotoğrafı çerçeveyi dolduracak boyda içine koyar; çerçevede fotoğraf varsa yerine geçer. Çerçevesiz: ortaya ekler. bagli: Katman.bagli"""
        k, L = Katman(ad, self.s.w / 2, self.s.h / 2, im), self.s.katmanlar
        k.bagli = bagli
        if not cerceve:
            k.olcek = min(1, self.s.w * 0.8 / im.width(), self.s.h * 0.8 / im.height())
            self._ekle([k])
            return
        self._bekleyeni_yaz()
        self.s.aktif, self.s.ek = cerceveye_koy(L, cerceve, k), []
        self._arac("tasi")
        self.adim()

    def sekle_foto(self):
        self.s.kalem_birak()
        c = self._cerceve()
        if not c:
            self.statusBar().showMessage("Önce kapalı ve kilitsiz bir şekil seç: fotoğraf onun içine oturur.", 6000)
            return
        yol = self._resim_sor("Şekle konacak fotoğraf")
        if yol:
            self._dene("Eklenemedi", lambda: self.foto_koy(resim_oku(yol), Path(yol).stem, c))

    def ikon_sec(self):
        d = ikon.IkonPenceresi(self)
        if d.exec_() == QDialog.Accepted:
            self.ikon_ekle(d.liste.currentItem().text())

    def ikon_ekle(self, ad):
        boy = min(self.s.w, self.s.h) / 4
        yol = ikon.yol(ad)
        r = yol.boundingRect()
        o = boy / max(r.width(), r.height())
        T = QTransform().translate(self.s.w / 2, self.s.h / 2).scale(o, o).translate(-r.center().x(), -r.center().y())
        yollar = yoldan(T.map(yol))
        for y in yollar:
            y["kapali"] = True
        self.katman_ekle(vektor_katmani(ad, yollar, self.s.renk.name(), None, max(1, boy / 40)))
        self._arac("tasi")

    def qr_sec(self):
        """Seçili katman QR kodsa içeriğini değiştirir, değilse yenisini ekler."""
        self.s.kalem_birak()
        k = self.s.katman()
        eski = k.vektor.get("qr", "") if k and k.vektor and not k.kilit else ""
        d = qr.QrPenceresi(self, eski)
        if d.exec_() != QDialog.Accepted:
            return
        if eski:
            self._bekleyeni_yaz()
            qr.yaz(k, d.deger())
            self.adim()
        else:
            self.qr_ekle(d.deger())

    def qr_ekle(self, metin):
        boy = min(self.s.w, self.s.h) / 4
        self._ekle(qr.katmanlar(metin, (self.s.w - boy) / 2, (self.s.h - boy) / 2, boy))

    def barkod_sec(self):
        """Seçili katman barkodsa onu değiştirir, değilse yenisini ekler."""
        import barkod
        self.s.kalem_birak()
        k = self.s.katman()
        eski = k.vektor.get("barkod") if k and k.vektor and not k.kilit else None
        d = barkod.BarkodPenceresi(self, eski)
        if d.exec_() != QDialog.Accepted:
            return
        if eski:
            self._bekleyeni_yaz()
            barkod.yaz(k, d.deger(), next((z for z in self.s.katmanlar if k.grup and z.grup == k.grup and z.vektor and z.ad.startswith("Barkod zemini")), None))
            self.adim()
        else:
            self.barkod_ekle(d.deger())

    def barkod_ekle(self, b):
        """Baskı belgesinde standart boyda, ekran tasarımında tuvalin üçte biri eninde."""
        import barkod
        dpi = getattr(self, "bilgi", {}).get("dpi", 96)
        ince = barkod.TURLER[b["tur"]][2] / 25.4 * dpi if dpi != 96 else self.s.w / 3 / 110
        z = barkod.katmanlar(b, 0, 0, ince)[0]
        ince *= min(1, 0.9 * self.s.w / z.vektor["w"], 0.9 * self.s.h / z.vektor["h"])
        self._ekle(barkod.katmanlar(b, self.s.w / 2, self.s.h / 2, ince))

    def cizelge_sec(self):
        """Seçili katman bir tablonun ya da grafiğin parçasıysa onu değiştirir, değilse yenisini ekler."""
        import cizelge
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        L, k = self.s.katmanlar, self.s.katman()
        parca = bool(k and k.vektor and k.vektor.get("cizelge")) and len(self.s.birimler()) < 2
        eski = cizelge.tasiyan(L, k) if parca else None
        if parca and (k.kilit or not eski or not eski.grup):
            self.statusBar().showMessage("Öğe kilitli." if k.kilit else "Grubu çözülmüş. Verisini değiştirmek için bütün parçalarını seçip Ctrl+G ile grupla.", 8000)
            return
        w, dpi = self.s.w, getattr(self, "bilgi", {}).get("dpi", 96)
        c = eski.vektor["cizelge"] if eski else {"tur": "tablo", "veri": cizelge.ORNEK["tablo"], "ad": "", "baslik": True, "deger": True, "renk": cizelge.RENKLER[0],
                                                 "en": w * 0.7, "yuk": w * 0.42, "boy": 10 / 72 * dpi if dpi != 96 else max(4, w / 45)}
        d = cizelge.CizelgePenceresi(self, c)
        if d.exec_() != QDialog.Accepted:
            return
        if not eski:
            self._ekle(cizelge.katmanlar(d.deger(), w / 2, self.s.h / 2))
            return
        eskiler = [eski, *(z for z in L if z is not eski and z.grup == eski.grup and z.vektor and z.vektor.get("cizelge"))]
        yeni = cizelge.yenile(eskiler, d.deger())
        i = next(i for i, z in enumerate(L) if any(z is e for e in eskiler))
        self.s.katmanlar = [z for z in L[:i]] + yeni + [z for z in L[i:] if not any(z is e for e in eskiler)]
        self.s.aktif, self.s.ek = i + len(yeni) - 1, yeni
        self.adim()

    METIN = Katman  # yazı katmanının sınıfı

    # --- katman işlemlerinin çoklu hâli ---

    def katman_ekle(self, k):
        self.s.ek = []  # yalnız yeni katman seçili kalır
        super().katman_ekle(k)

    def _arac(self, ad):
        if ad != "tasi":
            self.s.ek = []
            self._secim_goster()
        super()._arac(ad)
        self.ikon_d.setVisible(ad == "sekil")  # her zaman Katman menüsünde

    def cogalt(self):
        s = self.s.secililer()
        if len(s) < 2 and not s[0].kilit:
            super().cogalt()
            return
        yeni = [k.kopya() for k in s]
        for k in yeni:
            k.ad += " kopya"
        self._ekle(yeni)

    def sil(self):
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        s = [k for k in self.s.secililer() if not k.kilit]  # Çizim'in arka planı silinebilir: saydam zemin
        if not s:
            self._oynayan()  # nedenini söyler
            return
        if len(s) == 1:
            self.s.aktif = next(i for i, k in enumerate(self.s.katmanlar) if k is s[0])
            super().sil()
            return
        L = self.s.katmanlar
        for k in s:
            if len(L) <= self.s.en_az:
                break
            self.s.aktif = next(i for i, x in enumerate(L) if x is k)
            if not k.kirp:
                self._grubu_coz()
            del L[self.s.aktif]
        if s:
            self.s.aktif = max(0, self.s.aktif - 1)
            self.adim()

    def sirala(self, yon):
        s, L = self.s.secililer(), self.s.katmanlar
        if len(s) < 2:
            super().sirala(yon)
            return
        self._bekleyeni_yaz()
        icinde = {id(k) for k in s}
        for i, k in enumerate(L):  # seçili tabana kırpılı olanlar birlikte gider
            if id(k) in icinde and not k.kirp:
                icinde |= {id(x) for x in L[i:grup_sonu(L, i)]}
        s, kalan = [k for k in L if id(k) in icinde], [k for k in L if id(k) not in icinde]
        for i, k in enumerate(L):
            if k.kirp and id(k) in icinde and not any(id(x) in icinde for x in L[max(0, i - 1):i]):
                k.kirp = False  # tabanı geride kaldı
        etkin = self.s.katman()
        if yon > 0:
            ust = max(i for i, k in enumerate(L) if id(k) in icinde)
            i = sum(id(k) not in icinde for k in L[:ust])
            i = grup_sonu(kalan, i) if i < len(kalan) else i
        else:
            alt = min(i for i, k in enumerate(L) if id(k) in icinde)
            i = max(0, alt - 1)
            while i and kalan[i].kirp:
                i -= 1
        yeni = kalan[:i] + s + kalan[i:]
        if all(a is b for a, b in zip(yeni, L)):
            return
        L[:] = yeni
        self.s.aktif = next(i for i, k in enumerate(L) if k is etkin)
        self.adim()

    def _kilitsiz(ad):
        def f(self, *a):
            if self.s.katman().kilit:
                self.statusBar().showMessage("Bu katman kilitli. Katman menüsünden kilidini aç.", 6000)
            else:
                getattr(super(DuzenStudyo, self), ad)(*a)
        return f
    ayna, konum_sifirla, sekil_islem = _kilitsiz("ayna"), _kilitsiz("konum_sifirla"), _kilitsiz("sekil_islem")
    del _kilitsiz
