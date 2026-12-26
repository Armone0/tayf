# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un Otomasyon ve Denetçiler sekmeleri, ayara sağ tıklayınca çıkan menü ve MIDI düğmeleri. Hesap otomasyon.py'de."""
import json
import math

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu, QPushButton, QScrollArea, QSpinBox, QStackedWidget, QToolButton,
                             QVBoxLayout, QWidget)

import beste
import vst
import otomasyon
import sesefekt
import tema
from beste import PPQ
from muzikparca import MenuDugmesi, Resimli, ZamanIzgarasi, _saydam, _yaz, cizgi, virgul


def egri_ciz(c, r, nokta, bas, px, renk, dolgu=True):
    """Eğriyi r içine çizer; bas: r'nin solundaki vuruş, px: vuruş başına piksel."""
    if not nokta:
        return
    y = lambda v: r.bottom() - v * r.height()  # noqa: E731
    l = [QPointF(r.x(), y(otomasyon.egri(nokta, bas)))]
    l += [QPointF(r.x() + (t - bas) * px, y(v)) for t, v in otomasyon.noktalar(nokta) if 0 < (t - bas) * px < r.width()]
    l.append(QPointF(r.right(), y(otomasyon.egri(nokta, bas + r.width() / px))))
    c.setRenderHint(QPainter.Antialiasing)
    if dolgu:
        c.setPen(Qt.NoPen)
        c.setBrush(_saydam(renk, 50))
        c.drawPolygon(QPolygonF([*l, QPointF(r.right(), r.bottom()), QPointF(r.x(), r.bottom())]))
    c.setPen(QPen(QColor(renk), 1.6))
    c.setBrush(Qt.NoBrush)
    c.drawPolyline(QPolygonF(l))
    c.setRenderHint(QPainter.Antialiasing, False)


class EgriGorunumu(ZamanIzgarasi):
    """Açık desendeki seçili eğri. Tıkla: nokta koy; sürükle: taşı; sağ tık: sil; iki nokta arasındaki halka: bük."""
    SOL, SATIRLAR = 62, 1

    def __init__(self, P):
        super().__init__(P)
        self.px, self.satir = 1.1, 1
        self.setAccessibleName("Otomasyon eğrisi")

    def ogeler(self):
        return []

    def nokta(self):
        e = self.P.egri()
        return e["nokta"] if e else []

    def son(self):
        return self.P.desen()["uzun"]

    def _ic(self):
        return QRectF(self.SOL, self.UST + 10, self.width() - self.SOL, self.height() - self.UST - 28)

    def _yer(self, t, v):
        r = self._ic()
        return QPointF(self.x(t), r.bottom() - v * r.height())

    def _deger(self, y):
        r = self._ic()
        return min(max((r.bottom() - y) / r.height(), 0), 1)

    def _halkalar(self):
        """(noktanın sırası, bükme halkasının yeri): ekranda yeterince geniş, düz olmayan aralıklar."""
        l = self.nokta()
        for i, (a, b) in enumerate(zip(l, l[1:])):
            if (b[0] - a[0]) * self.px > 40 and abs(a[1] - b[1]) > 0.02:
                t = (a[0] + b[0]) / 2
                yield i, self._yer(t, otomasyon.egri(l, t))

    def _altinda(self, p):
        """("nokta" ya da "buk", sıra)"""
        uzak = lambda q: math.hypot(q.x() - p.x(), q.y() - p.y())  # noqa: E731
        l = [(uzak(self._yer(t, v)), i) for i, (t, v, _) in enumerate(self.nokta())]
        if l and min(l)[0] < 9:
            return "nokta", min(l)[1]
        return next((("buk", i) for i, q in self._halkalar() if uzak(q) < 8), None)

    def mousePressEvent(self, e):
        if e.button() == Qt.MiddleButton or not self.alan().contains(e.pos()):
            super().mousePressEvent(e)
            return
        l, a = self.nokta(), self._altinda(e.pos())
        if not self.P.egri():
            self.P.haber("Önce üstteki Ekle'den bir ayar seç.")
        elif e.button() == Qt.RightButton:
            if a and a[0] == "nokta":
                del l[a[1]]
            elif a:
                l[a[1]][2] = 0
            self.P.degisti(notalar=False)
        else:
            if not a:
                n = [min(self.yapis(self.t(e.x()), e), self.son()), self._deger(e.y()), 0]
                i = sum(x[0] <= n[0] for x in l)
                l.insert(i, n)
                a = "nokta", i
            self.is_ = a[0], a[1], e.y(), l[a[1]][2]
            self.P.degisti(notalar=False, sonra=True)

    def kenar_suruk(self, e):
        tur, i, y0, b0 = self.is_
        l = self.nokta()
        if i >= len(l):
            return
        if tur == "nokta":
            az, cok = l[i - 1][0] if i else 0, l[i + 1][0] if i + 1 < len(l) else self.son()
            l[i][:2] = min(max(self.yapis(self.t(e.x()), e), az), cok), self._deger(e.y())
        else:
            yon = 1 if l[i + 1][1] > l[i][1] else -1
            l[i][2] = round(min(max(b0 + (e.y() - y0) * yon, -100), 100))
        self.P.degisti(notalar=False, sonra=True)

    def ciz(self, c):
        a, r, e = self.alan(), self._ic(), self.P.egri()
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        c.setClipRect(a)
        self.zemin(c, self.son())
        for v in (0, 0.25, 0.5, 0.75, 1):
            c.fillRect(QRectF(self.SOL, int(r.bottom() - v * r.height()), self.width(), 1), QColor(tema.gri("#3a3a3a")))
        if e:
            egri_ciz(c, r, e["nokta"], self.t(self.SOL), self.px, tema.VURGU)
            c.setRenderHint(QPainter.Antialiasing)
            for i, q in self._halkalar():
                c.setPen(QPen(QColor(tema.VURGU), 1.2))
                c.setBrush(QColor(tema.TUVAL))
                c.drawEllipse(q, 4, 4)
            c.setPen(QPen(QColor(tema.YAZI), 1.2))
            c.setBrush(QColor(tema.VURGU))
            for t, v, _ in e["nokta"]:
                c.drawEllipse(self._yer(t, v), 5, 5)
            c.setRenderHint(QPainter.Antialiasing, False)
        else:
            _yaz(c, QRectF(a), "Bu desende eğri yok. Üstteki Ekle'den ayar seç ya da bir ayara sağ tıkla.", 13, tema.YAZI3, Qt.AlignCenter)
        c.setClipping(False)
        c.fillRect(QRectF(0, self.UST, self.SOL - 1, self.height()), QColor(tema.CUBUK))
        x = e and otomasyon.aralik(self.P.v, e["hedef"])
        for v in (0, 0.5, 1) if x else ():
            _yaz(c, QRectF(0, r.bottom() - v * r.height() - 8, self.SOL - 8, 16), virgul(f"{x[1] + (x[2] - x[1]) * v:g}"), 11, tema.YAZI2, Qt.AlignRight | Qt.AlignVCenter)
        self.cetvel(c)


class XYAlani(Resimli):
    """Sürüklenen nokta iki değeri birden değiştirir."""
    oynadi = pyqtSignal(int, int)

    def __init__(self):
        super().__init__()
        self.nokta = 50, 50
        self.setFixedSize(220, 220)
        self.setCursor(Qt.CrossCursor)
        self.setAccessibleName("X-Y alanı")

    def yaz(self, x, y):
        self.nokta = x, y
        self.update()

    def ciz(self, c):
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        for i in range(1, 4):
            c.fillRect(QRectF(i * 55, 0, 1, 220), QColor(tema.KENAR))
            c.fillRect(QRectF(0, i * 55, 220, 1), QColor(tema.KENAR))
        q = QPointF(self.nokta[0] * 2.2, 220 - self.nokta[1] * 2.2)
        c.fillRect(QRectF(q.x(), 0, 1, 220), _saydam(tema.VURGU, 120))
        c.fillRect(QRectF(0, q.y(), 220, 1), _saydam(tema.VURGU, 120))
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(tema.VURGU))
        c.drawEllipse(q, 8, 8)

    def ustu(self, c):
        pass

    def mousePressEvent(self, e):
        self.oynadi.emit(round(min(max(e.x() / 2.2, 0), 100)), round(min(max(100 - e.y() / 2.2, 0), 100)))

    mouseMoveEvent = mousePressEvent


class Otomasyonlu:
    """Muzik penceresinin otomasyon yanı."""
    egri_ciz = staticmethod(egri_ciz)

    # --- kurulum ---

    def _oto_kur(self, serit, izgara, alan):
        """(Otomasyon sekmesi, Denetçiler sekmesi)"""
        self.egri_no, self.denetci_no, self.ogren, self.pedal, self.pedalli = 0, None, None, False, set()
        self.egriler = EgriGorunumu(self)
        self.egriler.konum.connect(lambda t: self.git(t, False))
        self.o_sec = QComboBox()
        self.o_sec.setMinimumWidth(240)
        self.o_sec.setAccessibleName("Eğri")
        self.o_sec.activated.connect(lambda i: (setattr(self, "egri_no", i), self.egriler.update()))
        ekle, self.o_bicim = MenuDugmesi(tema.simge("yeni"), "Ekle"), MenuDugmesi("Biçim")
        tema.menu_tak(ekle, QMenu(ekle))
        ekle.menu().aboutToShow.connect(lambda: self._hedef_menusu(ekle.menu(), self.egri_ekle))
        ekle.setToolTip("Bu desende bir ayarı zamanla değiştir")
        m = QMenu(self.o_bicim)
        for ad in otomasyon.BICIMLER:
            a = m.addMenu(ad)
            for etiket, vurus in (("Bütün desen", 0), ("Her ölçü", -1), ("Her vuruş", 1), ("Yarım vuruş", 0.5), ("Çeyrek vuruş", 0.25)):
                a.addAction(etiket, lambda ad=ad, vurus=vurus: self.egri_bicimle(ad, vurus))
        m.addSeparator()
        m.addAction("Ters çevir", lambda: self._egri_isle(lambda n: [[t, 1 - y, b] for t, y, b in n]))
        m.addAction("Temizle", lambda: self._egri_isle(lambda n: []))
        tema.menu_tak(self.o_bicim, m)
        self.o_sil = QToolButton(icon=tema.simge("sil"), toolTip="Eğriyi kaldır")
        self.o_sil.clicked.connect(self.egri_sil)
        oto = alan(serit(self.o_sec, ekle, self.o_bicim, self.o_sil, None, QLabel("Halkayı sürükle: bük", objectName="ipucu"), cizgi(), "Yapışma", izgara(self.egriler, "Yakınlığa göre")), self.egriler)
        return oto, self._denetci_kur(serit)

    def _denetci_kur(self, serit):
        w = QWidget()
        d = QHBoxLayout(w)
        d.setContentsMargins(8, 8, 8, 8)
        sol = QVBoxLayout()
        ekle = MenuDugmesi(tema.simge("yeni"), "Denetçi ekle")
        m = QMenu(ekle)
        for tur, ad in otomasyon.ADLAR.items():
            m.addAction(ad, lambda tur=tur: self.denetci_ekle(tur))
        tema.menu_tak(ekle, m)
        self.d_liste = QListWidget()
        self.d_liste.setFixedWidth(200)
        self.d_liste.setAccessibleName("Denetçiler")
        self.d_liste.currentRowChanged.connect(self._denetci_sec)
        sol.addWidget(ekle)
        sol.addWidget(self.d_liste, 1)
        d.addLayout(sol)
        govde = self.d_govde = QWidget(objectName="bosluk")
        s = QHBoxLayout(govde)
        s.setSpacing(24)
        orta = QVBoxLayout()
        self.d_ad = QLabel(objectName="altbaslik")
        self.d_kaynak, self.d_kaynak_ad = QComboBox(), QLabel("Kaynak")
        self.d_kaynak.setAccessibleName("Kaynak")
        self.d_kaynak.activated.connect(self._kaynak_yaz)
        self.d_metin, self.d_hata = QLineEdit(), QLabel(objectName="ipucu", wordWrap=True)
        self.d_metin.setAccessibleName("Formül")
        self.d_metin.textEdited.connect(self._formul_yaz)
        self.d_metin.returnPressed.connect(self.setFocus)
        self.d_yigin = QStackedWidget()
        self.d_paneller = {}
        self.d_xy = XYAlani()
        self.d_xy.oynadi.connect(self._xy_yaz)
        sil = QToolButton(icon=tema.simge("sil"), toolTip="Denetçiyi sil")
        sil.setAccessibleName("Denetçiyi sil")
        sil.clicked.connect(self.denetci_sil)
        bas, kaynak = QHBoxLayout(), QHBoxLayout()
        bas.addWidget(self.d_ad, 1)
        bas.addWidget(sil)
        self.d_kaynak_ad.setFixedWidth(108)  # kaydırıcıların adlarıyla aynı hizada
        kaynak.setSpacing(4)
        kaynak.addWidget(self.d_kaynak_ad)
        kaynak.addWidget(self.d_kaynak, 1)
        orta.addLayout(bas)
        orta.addLayout(kaynak)
        for o in (self.d_metin, self.d_hata, self.d_yigin, self.d_xy):
            orta.addWidget(o)
        orta.addStretch(1)
        ic = QWidget(objectName="bosluk")
        ic.setFixedWidth(330)
        ic.setLayout(orta)
        orta.setContentsMargins(0, 0, 0, 0)
        s.addWidget(ic)
        sag = QVBoxLayout()
        self.d_bag = MenuDugmesi(tema.simge("yeni"), "Ayar bağla")
        tema.menu_tak(self.d_bag, QMenu(self.d_bag))
        self.d_bag.menu().aboutToShow.connect(lambda: self._hedef_menusu(self.d_bag.menu(), lambda h: self.bagla(self.denetci(), h)))
        self.d_baglar = QVBoxLayout()
        sag.addWidget(QLabel("Neyi oynatıyor", objectName="altbaslik"))
        sag.addLayout(self.d_baglar)
        sag.addWidget(self.d_bag, 0, Qt.AlignLeft)
        sag.addStretch(1)
        s.addLayout(sag, 1)
        kay = QScrollArea(widgetResizable=True)
        kay.setFrameShape(QScrollArea.NoFrame)
        kay.setWidget(govde)
        d.addWidget(kay, 1)
        return w

    def _oto_goster(self):
        """Eğri listesini ve denetçileri projeden yeniler."""
        l = self.desen().get("oto", [])
        self.egri_no = min(self.egri_no, max(0, len(l) - 1))
        self.o_sec.clear()
        self.o_sec.addItems([otomasyon.ad(self.v, e["hedef"]) for e in l] or ["Eğri yok"])
        self.o_sec.setCurrentIndex(self.egri_no)
        for o in (self.o_sec, self.o_bicim, self.o_sil):
            o.setEnabled(bool(l))
        self.egriler.olc()
        self.egriler.update()
        self._denetci_goster()

    # --- hedef seçme ---

    def _hedef_menusu(self, m, f):
        m.clear()
        v = self.v

        def ekle(m, h):
            m.addAction(otomasyon.aralik(v, h)[0], lambda: f(h))
        a = m.addMenu("Kanallar")
        for k in v["kanallar"]:
            b = a.addMenu(k["ad"])
            for ad in otomasyon.SESLER:
                ekle(b, ["kanal", k["id"], ad])
            for ad, *_ in vst.AYARLAR if k["tur"] == "eklenti" else ():
                if otomasyon.aralik(v, ["kanal", k["id"], ad]):
                    ekle(b, ["kanal", k["id"], ad])
        a = m.addMenu("Mikser")
        for i, z in enumerate(v["mikser"]):
            b = a.addMenu(self._iz_adi(i))
            for ad in otomasyon.SESLER:
                ekle(b, ["iz", i, ad])
            for e in (e for j, e in sesefekt.efektler(v) if j == i):
                e_m = b.addMenu(sesefekt.adi(e))
                for ad, *_ in sesefekt.EFEKTLER[e["tur"]].AYARLAR:
                    if otomasyon.aralik(v, ["efekt", e["id"], ad]):
                        ekle(e_m, ["efekt", e["id"], ad])
        if v.get("denetim"):
            a = m.addMenu("Denetçiler")
            for d in v["denetim"]:
                b = a.addMenu(d["ad"])
                for ad, *_ in otomasyon.AYARLAR[d["tur"]]:
                    if otomasyon.aralik(v, ["denetim", d["id"], ad]):
                        ekle(b, ["denetim", d["id"], ad])

    def ayar_menusu(self, h, yer):
        """Bir ayara sağ tıklanınca."""
        m = self.ayar_menu = QMenu(self)
        if not otomasyon.aralik(self.v, h):
            m.addAction("Bu ayar otomasyonla değişmez").setEnabled(False)
        else:
            m.addAction("Açık desende otomasyon eğrisi", lambda: self.egri_ekle(h))
            m.addAction("Düzende otomasyon parçası", lambda: self.oto_parcasi(h))
            a = m.addMenu("Denetçiye bağla")
            for d in self.v.get("denetim", ()):
                if d["id"] != h[1] or h[0] != "denetim":
                    a.addAction(d["ad"], lambda d=d: self.bagla(d, h))
            a.addSeparator()
            for tur, ad in otomasyon.ADLAR.items():
                a.addAction(f"Yeni: {ad}", lambda tur=tur: self.bagla(self.denetci_ekle(tur), h))
            m.addAction("MIDI düğmesine bağla", lambda: self.midi_ogren(h))
            if self._bagli(h):
                m.addSeparator()
                m.addAction("Bütün bağlarını kaldır", lambda: self.baglari_kaldir(h))
        m.popup(yer)

    def _bagli(self, h):
        v = self.v
        return any(e["hedef"] == h for d in v["desenler"] for e in d.get("oto", ())) or any(b[0] == h for d in v.get("denetim", ()) for b in d["hedef"]) or any(x[1] == h for x in v.get("midi", ()))

    def baglari_kaldir(self, h):
        for d in self.v["desenler"]:
            if "oto" in d:
                d["oto"] = [e for e in d["oto"] if e["hedef"] != h]
        for d in self.v.get("denetim", ()):
            d["hedef"] = [b for b in d["hedef"] if b[0] != h]
        self.v["midi"] = [x for x in self.v.get("midi", ()) if x[1] != h]
        self.degisti(notalar=False)
        self._oto_goster()
        self.haber("Bağları kaldırıldı. Geri almak için Ctrl+Z.")

    # --- eğriler ---

    def egri(self):
        l = self.desen().get("oto", ())
        return l[self.egri_no] if self.egri_no < len(l) else None

    def _egri_ac(self, d, h):
        """Desende h'nin eğrisi; yoksa ayarın şimdiki değerinde düz bir eğri."""
        l = d.setdefault("oto", [])
        e = next((e for e in l if e["hedef"] == h), None)
        if not e:
            y = otomasyon.oku(self.v, h)
            e = {"hedef": list(h), "nokta": [[0, y, 0], [d["uzun"], y, 0]]}
            l.append(e)
        return e

    def egri_ekle(self, h):
        d = self.desen()
        e = self._egri_ac(d, h)
        self.egri_no = next(i for i, x in enumerate(d["oto"]) if x is e)
        self.degisti(notalar=False)
        self._oto_goster()
        self.sekme.setCurrentIndex(3)

    def egri_sil(self):
        if self.egri():
            del self.desen()["oto"][self.egri_no]
            self.degisti(notalar=False)
            self._oto_goster()

    def _egri_isle(self, f):
        e = self.egri()
        if e:
            e["nokta"] = f(e["nokta"])
            self.degisti(notalar=False)

    def egri_bicimle(self, ad, vurus):
        uzun = self.desen()["uzun"]
        self._egri_isle(lambda _: otomasyon.bicim(ad, uzun, uzun if not vurus else self.olcu(False)[1] if vurus < 0 else vurus * PPQ))

    def oto_parcasi(self, h):
        """Şarkı boyunca (boşsa dört ölçü) yeni bir otomasyon deseni ve düzende parçası."""
        v = self.v
        d = self._oto_deseni(h, 0, min(beste.sarki_sonu(v), beste.OLCU * 256) or 4 * self.olcu(True)[1])
        self._egri_ac(d, h)
        self.egri_no = 0
        self.degisti()
        self.duzen.olc()
        self.desen_sec(d["id"])
        self.sekme.setCurrentIndex(3)

    def _oto_deseni(self, h, bas, uzun):
        """h için boş bir desen ve düzende boş bir ize konan parçası."""
        v = self.v
        d = beste.desen_ekle(v)
        d.update(ad=otomasyon.ad(v, h)[:40], uzun=uzun)
        iz = next((i for i in range(len(v["izler"])) if not any(p["iz"] == i for p in v["parcalar"])), None)
        if iz is None:
            v["izler"].append({"ad": f"İz {len(v['izler']) + 1}", "sessiz": False})
            iz = len(v["izler"]) - 1
        v["parcalar"].append({"id": beste.yeni_no(v), "iz": iz, "bas": bas, "uzun": uzun, "ofset": 0, "desen": d["id"]})
        return d

    def oynandi(self, h, oran=None):
        """Kayıt açıkken çalarken elle değişen ayar eğriye yazılır: desen kipinde açık desene, şarkıda düzendeki otomasyon parçasına, sahnede çalışın kaydına."""
        if not (self.kayitta and self.caliyor and otomasyon.aralik(self.v, h)):
            self._son_oynama = None
            return
        oran = otomasyon.oku(self.v, h) if oran is None else oran
        if self.sahnede:
            if not any(x[1] == h for x in self.sahne_oto):
                self.sahne_oto.append((0, list(h), self._onceki_oran(h)))
            self.sahne_oto.append((int(self.motor.tik), list(h), oran))
            return
        if self.sarki:
            d, t = self._sarki_egrisi(h, int(self.motor.tik))
        else:
            d, t = self.desen(), int(self.motor.tik) % self.desen()["uzun"]
        l, son = self._egri_ac(d, h)["nokta"], self._son_oynama
        ayni = son and son[:2] == (h, d["id"]) and son[2] <= t and t - son[2] < PPQ
        otomasyon.isle(l, t, oran, son[2] if ayni else None if self.sarki else t)
        self._son_oynama = h, d["id"], t
        self._oto_goster()

    def _onceki_oran(self, h):
        """Ayarın bu hareketten önceki değeri, 0-1."""
        eski = json.loads(self.gecmis[self.sira])
        return otomasyon.oku(eski if otomasyon.aralik(eski, h) else self.v, h)

    def _sarki_egrisi(self, h, t):
        """Şarkının t vuruşunda h'yi oynatan desen ve desendeki vuruş; yoksa düzene yeni bir otomasyon parçası konur."""
        v = self.v
        p = otomasyon.parcasi(v, h, t)
        if p and t < p["bas"] + p["uzun"]:
            d = beste.bul(v["desenler"], p["desen"])
            return d, (p["ofset"] + t - p["bas"]) % d["uzun"]
        sinir = beste.OLCU * 256
        bas = max(p["bas"] + p["uzun"] if p else 0, t // sinir * sinir)
        uzun = max(beste.ADIM, min(max(beste.sarki_sonu(v), t + 1) - bas, sinir))
        d = self._oto_deseni(h, bas, uzun)
        d["oto"] = [{"hedef": list(h), "nokta": [[0, self._onceki_oran(h), 0]]}]
        self.degisti(sonra=True)
        self.duzen.olc()
        return d, t - bas

    # --- denetçiler ---

    def denetci(self):
        return next((d for d in self.v.get("denetim", ()) if d["id"] == self.denetci_no), None)

    def denetci_ekle(self, tur):
        l = self.v.setdefault("denetim", [])
        d = otomasyon.denetci(beste.yeni_no(self.v), tur, sum(x["tur"] == tur for x in l) + 1)
        d["kanal"] = self.kanal_no or 0
        l.append(d)
        self.denetci_no = d["id"]
        self.degisti(notalar=False)
        self._denetci_goster()
        self.sekme.setCurrentIndex(4)
        return d

    def denetci_sil(self):
        d = self.denetci()
        if d:
            self.v["denetim"].remove(d)
            self.degisti(notalar=False)
            self._oto_goster()

    def bagla(self, d, h):
        if d and not any(b[0] == h for b in d["hedef"]):
            if h[:2] == ["denetim", d["id"]]:
                self.haber("Denetçi kendisine bağlanamaz.")
                return
            d["hedef"].append([list(h), min(sum(1 for _ in d["hedef"]), len(otomasyon.CIKIS.get(d["tur"], " ")) - 1), 0, 100])
            self.denetci_no = d["id"]
            self.degisti(notalar=False)
            self._denetci_goster()

    def _denetci_sec(self, i):
        l = self.v.get("denetim", ())
        if 0 <= i < len(l):
            self.denetci_no = l[i]["id"]
            self._denetci_doldur()

    def _denetci_goster(self):
        l = self.v.get("denetim", ())
        if l and not self.denetci():
            self.denetci_no = l[0]["id"]
        self.d_liste.blockSignals(True)
        self.d_liste.clear()
        self.d_liste.addItems([d["ad"] for d in l])
        self.d_liste.setCurrentRow(next((i for i, d in enumerate(l) if d["id"] == self.denetci_no), -1))
        self.d_liste.blockSignals(False)
        self._denetci_doldur()

    def _denetci_doldur(self):
        d = self.denetci()
        self.d_govde.setVisible(bool(d))
        if not d:
            return
        tur = d["tur"]
        self.d_ad.setText(d["ad"])
        if tur not in self.d_paneller:
            p = self.d_paneller[tur] = self.ayar_paneli(tur, otomasyon.AYARLAR[tur], self._denetci_yaz, lambda ad: ["denetim", self.denetci_no, ad])
            self.d_yigin.addWidget(p)
        self.d_paneller[tur].yaz(d["ayar"])
        self.d_yigin.setCurrentWidget(self.d_paneller[tur])
        self.d_yigin.setFixedHeight(self.d_paneller[tur].sizeHint().height())
        self.d_xy.setVisible(tur == "xy")
        self.d_xy.yaz(d["ayar"].get("x", 50), d["ayar"].get("y", 50))
        for o in (self.d_kaynak, self.d_kaynak_ad):
            o.setVisible(tur in ("tepe", "zarf", "formul"))
        self.d_kaynak.clear()
        if tur == "zarf":
            for k in self.v["kanallar"]:
                self.d_kaynak.addItem(k["ad"], k["id"])
        else:
            for i in range(len(self.v["mikser"])):
                self.d_kaynak.addItem(self._iz_adi(i), i)
        self.d_kaynak.setCurrentIndex(self.d_kaynak.findData(d["kanal" if tur == "zarf" else "iz"]))
        self.d_metin.setVisible(tur == "formul")
        self.d_hata.setVisible(tur == "formul")
        if tur == "formul":
            self.d_metin.setText(d["metin"])
            self._formul_dene(d["metin"])
        while self.d_baglar.count():
            w = self.d_baglar.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for b in d["hedef"]:
            self.d_baglar.addWidget(self._bag_satiri(d, b))

    def _bag_satiri(self, d, b):
        w = QWidget(objectName="bosluk")
        s = QHBoxLayout(w)
        s.setContentsMargins(0, 0, 0, 0)
        s.addWidget(QLabel(otomasyon.ad(self.v, b[0])), 1)

        def yaz(i, x):
            b[i] = x
            self.degisti(notalar=False, bekle=True)
        if d["tur"] in otomasyon.CIKIS:
            o = QComboBox()
            o.addItems(otomasyon.CIKIS[d["tur"]])
            o.setCurrentIndex(b[1])
            o.activated.connect(lambda i: yaz(1, i))
            s.addWidget(o)
        for i, ad in ((2, "En az"), (3, "En çok")):
            o = QSpinBox(minimum=0, maximum=100, value=b[i], suffix=" %")
            o.setAccessibleName(ad)
            o.setToolTip(f"{ad}. En az, en çoktan büyükse ters çalışır.")
            o.valueChanged.connect(lambda x, i=i: yaz(i, x))
            s.addWidget(o)
        k = QToolButton(icon=tema.simge("sil"), toolTip="Bağı kaldır")
        k.clicked.connect(lambda: (d["hedef"].remove(b), self.degisti(notalar=False), self._denetci_doldur()))
        s.addWidget(k)
        self._odaksiz(w)
        return w

    def _denetci_yaz(self, ad, x):
        d = self.denetci()
        d["ayar"][ad] = x
        if d["tur"] == "xy":
            self.d_xy.yaz(d["ayar"]["x"], d["ayar"]["y"])
        self.oynandi(["denetim", d["id"], ad])
        self.degisti(notalar=False, bekle=True)

    def _xy_yaz(self, x, y):
        d = self.denetci()
        d["ayar"].update(x=x, y=y)
        self.d_paneller["xy"].yaz(d["ayar"])
        self.d_xy.yaz(x, y)
        for ad in "xy":
            self.oynandi(["denetim", d["id"], ad])
        self.degisti(notalar=False, bekle=True)

    def _kaynak_yaz(self, i):
        d = self.denetci()
        d["kanal" if d["tur"] == "zarf" else "iz"] = self.d_kaynak.itemData(i)
        self.degisti(notalar=False)

    def _formul_dene(self, metin):
        try:
            otomasyon.formul(metin)
            self.d_hata.setText("v vuruş, s saniye, t kaynağın düzeyi, a b c düğmeler. İşlevler: " + ", ".join(otomasyon.ISLEVLER) + ". sin ve cos 1'de bir tur atar; sonuç 0-1 arasıdır.")
        except ValueError as e:
            self.d_hata.setText(str(e))

    def _formul_yaz(self, metin):
        self.denetci()["metin"] = metin[:300]
        self._formul_dene(metin)
        self.degisti(notalar=False, bekle=True)

    # --- MIDI ---

    def midi_ac(self):
        adlar = self.midi.ac()
        return adlar

    def midi_yenile(self):
        adlar = self.midi_ac()
        self.haber("Dinleniyor: " + ", ".join(adlar) if adlar else "MIDI klavye bulunamadı. Kabloyu tak, başka müzik programı açıksa kapat, yeniden dene.")

    def midi_ogren(self, h):
        self.ogren = list(h)
        self.haber(f"\"{otomasyon.ad(self.v, h)}\" için MIDI klavyende bir düğme çevir." if self.midi.acik else "MIDI klavye bulunamadı. Takınca Çalma menüsünden \"MIDI klavyeyi bul\"u seç; bağ bekliyor.")

    def _midi_nota(self, p, guc):
        if not self.isVisible() or QApplication.activeModalWidget() or not self.kanal_no:
            guc = 0
        if guc:
            self.pedalli.discard(p)
            if p in self.basili:
                self.nota_birak(p)
            if not self._sahne_notasi(p):
                self.nota_bas(p, guc)
        elif p in self.basili:
            if self.pedal:
                self.pedalli.add(p)
            else:
                self.nota_birak(p)

    def _midi_dugme(self, no, x):
        if self.ogren and no != 64:
            h, self.ogren = self.ogren, None
            if otomasyon.aralik(self.v, h):
                self.v["midi"] = [m for m in self.v.get("midi", ()) if m[1] != h] + [[no, h]]
                self.degisti(notalar=False)
                self.haber(f"{no}. düğme bağlandı: {otomasyon.ad(self.v, h)}")
        if no == 64:
            self.pedal = x >= 64
            if not self.pedal:
                for p in self.pedalli & set(self.basili):
                    self.nota_birak(p)
                self.pedalli.clear()
        for cc, h in self.v.get("midi", ()):
            if cc == no and otomasyon.aralik(self.v, h):
                otomasyon.yaz(self.v, h, x / 127)
                self.oynandi(h, x / 127)
                self.degisti(notalar=False, bekle=True)
                self._ayar_tazele(h)

    def _ayar_tazele(self, h, x=None):
        """Ekranda görünüyorsa ayarın kaydırıcısını yeniler; x: projede değil yalnız ekranda gösterilecek değer."""
        tur, no, ad = h
        o = None
        if tur == "kanal" and no == self.kanal_no:
            o = self.k_kay.get(ad)
            kap = self.kanal()
        elif tur == "efekt" and no == self.efekt_no and self.efekt():
            kap = self.efekt()["ayar"]
            o = self.e_paneller[self.efekt()["tur"]].o.get(ad) if self.efekt()["tur"] in self.e_paneller else None
        elif tur == "denetim" and no == self.denetci_no and self.denetci():
            kap = self.denetci()["ayar"]
            o = self.d_paneller[self.denetci()["tur"]].o.get(ad) if self.denetci()["tur"] in self.d_paneller else None
        if o and o.isVisible():
            o.yaz(kap[ad] if x is None else x)

    def _oto_yurut(self):
        """Çalarken otomasyonun oynattığı kaydırıcılar yerinde oynar, durunca projedeki değere döner."""
        yeni = self.motor.oto if self.caliyor or self.v.get("denetim") else {}
        for h in self._oynayan - set(yeni):
            if otomasyon.aralik(self.v, h):
                self._ayar_tazele(h)
        for h, x in yeni.items():
            self._ayar_tazele(h, x)
        self._oynayan = set(yeni)
