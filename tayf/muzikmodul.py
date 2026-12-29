# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Korkut'un modül yanı: kutuların ve kabloların görünümü, seçilen kutunun ayarları, makrolar, saklanan modüller."""
import json

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget

import beste
import calgi
import dil
import modul
import otomasyon
import sesefekt
import tema
from muzikparca import MenuDugmesi, Sor, _saydam, _yaz, cizgi
from parcalar import Kaydirici

UC = 9  # kablo ucunun tutulduğu yarıçap


class KutuGorunumu(QWidget):
    """Açık modülün kutuları. Sağ uçtan çekilen kablo başka kutunun sol ucuna bırakılır; denetçilerinki kutunun ayarına bağlanır."""

    def __init__(self, P):
        super().__init__()
        self.P, self.is_, self.fare = P, None, None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Modülün kutuları")
        self.setAttribute(Qt.WA_OpaquePaintEvent)

    def g(self):
        m = self.P.modul()
        return m["ayar"]["graf"] if m else {"kutu": [], "bag": [], "kon": [], "makro": []}

    def olc(self):
        g = self.g()
        if g["kutu"]:
            en, boy = modul.kare(g)
            self.setMinimumSize(en + 40, boy + 30)
        self.update()

    # --- yerler ---

    @staticmethod
    def kare(k):
        return QRectF(k["x"], k["y"], modul.EN, modul.BOY)

    def uc(self, k, ne):
        """Kutunun kablo ucu; ne: "cik", "gir", "yan" ya da "kon"."""
        r = self.kare(k)
        if ne == "kon":
            return QPointF(r.center().x(), r.bottom())
        if ne == "cik":
            return QPointF(r.center().x(), r.y()) if k["tur"] in modul.DENETCI else QPointF(r.right(), r.center().y())
        return QPointF(r.x(), r.center().y() if not modul.alir(k, True) else r.y() + (15 if ne == "gir" else 34))

    @staticmethod
    def kablo(a, b, alttan=False):
        y = QPainterPath(a)
        d = max(abs(b.y() - a.y()) / 2, 30) if alttan else max(abs(b.x() - a.x()) / 2, 30)
        y.cubicTo(a + (QPointF(0, -d) if alttan else QPointF(d, 0)), b + (QPointF(0, d) if alttan else QPointF(-d, 0)), b)
        return y

    def kablolar(self):
        """(kimliği, yolu, düzeyi, denetçi kablosu mu)"""
        g = self.g()
        k = {x["id"]: x for x in g["kutu"]}
        for a, b, d, yan in g["bag"]:
            yield ("bag", a, b, yan), self.kablo(self.uc(k[a], "cik"), self.uc(k[b], "yan" if yan else "gir")), d, False
        for a, b, ad, *_ in g["kon"]:
            yield ("kon", a, b, ad), self.kablo(self.uc(k[a], "cik"), self.uc(k[b], "kon"), True), 100, True

    def _kutu(self, p):
        return next((k for k in reversed(self.g()["kutu"]) if self.kare(k).adjusted(-UC, -UC, UC, UC).contains(p)), None)

    def _kablo(self, p):
        r = QRectF(p.x() - 5, p.y() - 5, 10, 10)
        for ad, yol, *_ in self.kablolar():
            e = QPainterPath(yol)
            e.addPath(yol.toReversed())  # kapalı alan sayılmasın, yalnız çizgiye değsin
            if e.intersects(r):
                return ad
        return None

    @staticmethod
    def _yakin(a, b):
        return (a - b).manhattanLength() <= UC + 4

    @staticmethod
    def _dugme(r):
        return QRectF(r.x() + 9, r.center().y() - 8, 16, 16)

    # --- fare ---

    def mousePressEvent(self, e):
        p, k = e.localPos(), self._kutu(e.localPos())
        if e.button() == Qt.RightButton:
            if k:
                self.P.kutu_sec(k["id"])
                self.P.kutu_menusu(k, e.globalPos())
            return
        if e.button() != Qt.LeftButton:
            return
        if k and k["tur"] != "cikis" and self._yakin(p, self.uc(k, "cik")):
            self.is_ = "kablo", k["id"]
        elif k and modul.efekt_mi(k) and self._dugme(self.kare(k)).contains(p):
            self.P.kutu_ac_kapa(k)
        elif k:
            self.P.kutu_sec(k["id"])
            self.is_ = "tasi", k["id"], p - QPointF(k["x"], k["y"]), False
        else:
            self.P.kablo_sec(self._kablo(p))
        self.fare = p
        self.update()

    def mouseMoveEvent(self, e):
        p = self.fare = e.localPos()
        if not self.is_:
            k = self._kutu(p)
            uc = k and k["tur"] != "cikis" and self._yakin(p, self.uc(k, "cik"))
            self.setCursor(Qt.CrossCursor if uc else Qt.PointingHandCursor if k or self._kablo(p) else Qt.ArrowCursor)
            return
        if self.is_[0] == "tasi":
            k = modul.bul(self.g(), self.is_[1])
            y = p - self.is_[2]
            yer = max(0, min(round(y.x() / 10) * 10, 4000)), max(0, min(round(y.y() / 10) * 10, 3000))
            if k and yer != (k["x"], k["y"]):
                k["x"], k["y"] = yer
                self.is_ = (*self.is_[:3], True)
        self.update()

    def mouseReleaseEvent(self, e):
        i, self.is_ = self.is_, None
        if i and i[0] == "tasi" and i[3]:
            self.olc()
            self.P.adim()
        elif i and i[0] == "kablo":
            k = self._kutu(e.localPos())
            if k and k["id"] != i[1]:
                yan = modul.alir(k, True) and (self.uc(k, "yan") - e.localPos()).manhattanLength() < (self.uc(k, "gir") - e.localPos()).manhattanLength()
                self.P.kutu_bagla(i[1], k["id"], yan, e.globalPos())
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.P.kutu_sil()
        else:
            super().keyPressEvent(e)

    # --- çizim ---

    def paintEvent(self, _):
        c, g = QPainter(self), self.g()
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        c.setRenderHint(QPainter.Antialiasing)
        sec = self.P.kablo_no
        for ad, yol, d, kon in self.kablolar():
            renk = QColor(tema.VURGU if ad == sec else tema.YAZI2)
            if not kon and ad != sec:
                renk = _saydam(tema.YAZI2, 90 + int(d * 1.65))
            c.setPen(QPen(renk, 3 if ad == sec else 2 if not kon else 1.4, Qt.DashLine if kon else Qt.SolidLine))
            c.setBrush(Qt.NoBrush)
            c.drawPath(yol)
        if self.is_ and self.is_[0] == "kablo":
            k = modul.bul(g, self.is_[1])
            c.setPen(QPen(QColor(tema.VURGU), 2, Qt.DashLine if k["tur"] in modul.DENETCI else Qt.SolidLine))
            c.drawPath(self.kablo(self.uc(k, "cik"), self.fare, k["tur"] in modul.DENETCI))
        var = modul.gereken(g)
        for k in g["kutu"]:
            self._ciz(c, k, k["id"] in var)

    def _ciz(self, c, k, bagli):
        r, efekt, sec = self.kare(k), modul.efekt_mi(k), k["id"] == self.P.kutu_no
        kon = k["tur"] in modul.DENETCI
        c.setPen(QPen(QColor(tema.VURGU if sec else tema.KENAR), 1.5 if sec else 1, Qt.SolidLine if bagli else Qt.DashLine))
        c.setBrush(QColor(tema.SECILI if sec else tema.PANEL))
        c.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        acik = not efekt or k["acik"]
        d = self._dugme(r)
        if efekt:
            tema.simge("acma", tema.VURGU if acik else tema.YAZI3).paint(c, d.toRect())
        else:
            tema.simge({"kanal": "adimlar", "makro": "topuz", "lfo": "dalga", "takip": "olcer"}.get(k["tur"], "gonder"), tema.YAZI2).paint(c, d.toRect())
        ad, alt = self.P.kutu_adi(k), self.P.kutu_alti(k, bagli)
        en = r.width() - 40
        _yaz(c, QRectF(r.x() + 31, r.y() + (6 if alt else 0), en, 18 if alt else r.height()), ad, 12, tema.YAZI if acik else tema.YAZI3, kalin=sec)
        if alt:
            _yaz(c, QRectF(r.x() + 31, r.y() + 24, en, 15), alt, 10, tema.YAZI3)
        uclar = ([("cik", kon)] if k["tur"] != "cikis" else []) + ([("gir", False)] if modul.alir(k) else []) + ([("yan", True)] if modul.alir(k, True) else [])
        for ne, bos in uclar:
            c.setPen(QPen(QColor(tema.VURGU if kon and ne == "cik" else tema.YAZI2), 1.5))
            c.setBrush(QColor(tema.TUVAL if bos else tema.YAZI2))
            c.drawEllipse(self.uc(k, ne), 4.5, 4.5)


class ModulPaneli(QWidget):
    """Modülün sağ panelde görünen makroları."""
    degisti = pyqtSignal(str, object)

    def __init__(self, P, menu):
        super().__init__(objectName="bosluk")
        self.P, self.o = P, {}
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(6)
        self.ac = QPushButton(tema.simge("kutular"), "")
        self.ac.clicked.connect(lambda: P.modul_kapat() if P.modul_no else P.modul_ac())
        b = QPushButton(tema.simge("kaydet"), " Modülü sakla...")
        b.clicked.connect(P.modul_sakla_sor)
        for x in (self.ac, b):
            d.addWidget(x)
        self.bos = QLabel("Makro eklersen düğmesi burada durur. Bir makro birkaç kutunun ayarını birden oynatır.", objectName="ipucu", wordWrap=True)
        d.addWidget(self.bos)
        for i in range(1, modul.MAKRO + 1):
            o = self.o[f"m{i}"] = Kaydirici("", 0, 100, 1, 50, arac=True, birim="%")
            o.degisti.connect(lambda v, i=i: self.degisti.emit(f"m{i}", int(v)))
            o.setContextMenuPolicy(Qt.CustomContextMenu)
            o.customContextMenuRequested.connect(lambda yer, o=o, i=i: menu(f"m{i}", o.mapToGlobal(yer)))
            d.addWidget(o)

    def yaz(self, ayar):
        g = ayar["graf"]
        var = {int(k["ayar"]["no"]) for k in g["kutu"] if k["tur"] == "makro"}
        for i, ad in enumerate(g["makro"], 1):
            o = self.o[f"m{i}"]
            o.ad.setText(o.ad.fontMetrics().elidedText(dil.c(ad), Qt.ElideRight, 104))
            o.ad.setToolTip(ad)
            o.yaz(ayar[f"m{i}"])
            o.setVisible(i in var)
        self.bos.setVisible(not var)
        self.ac.setText(" Kutuları kapat" if self.P.modul_no else " Kutuları aç")


class KutuPaneli(QWidget):
    """Efekt olmayan kutunun ya da seçili kablonun ayarları."""

    def __init__(self, P, satir):
        super().__init__(objectName="bosluk")
        self.P, self.satir, self.son = P, satir, None
        self.d = QVBoxLayout(self)
        self.d.setContentsMargins(0, 0, 0, 0)
        self.d.setSpacing(4)
        self.ic = None

    def _kaydir(self, d, etiket, az, cok, deger, islev):
        o = Kaydirici(etiket, az, cok, 1, deger, arac=True, birim="%")
        o.yaz(deger)
        o.degisti.connect(lambda v: (islev(int(v)), self.P.degisti(notalar=False, bekle=True), self.P.kutular.update()))
        d.addWidget(o)
        return o

    def goster(self, k, kablo):
        """k: kutu ya da None; kablo: KutuGorunumu.kablolar()'daki kimlik ya da None."""
        if self.ic:
            self.ic.hide()
            self.ic.deleteLater()
        self.ic = QWidget(objectName="bosluk")
        d = QVBoxLayout(self.ic)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(4)
        g = self.P.kutular.g()
        if kablo and kablo[0] == "bag":
            c = next(c for c in g["bag"] if (*c[:2], c[3]) == kablo[1:])
            self._kaydir(d, "Kablonun düzeyi", 0, 100, c[2], lambda v: c.__setitem__(2, v))
            d.addWidget(QLabel("Bu kablo seçiliyken eklenen efekt araya girer.", objectName="ipucu", wordWrap=True))
        elif kablo:
            self._bag(d, next(c for c in g["kon"] if tuple(c[:3]) == kablo[1:]), False)
        elif k["tur"] == "kanal":
            o = QComboBox()
            for x in self.P.v["kanallar"]:
                o.addItem(x["ad"], x["id"])
            o.setCurrentIndex(o.findData(k["ayar"]["kanal"]))
            o.activated.connect(lambda _: self.P.kutu_kanali(k, o.currentData()))
            d.addLayout(self.satir("Kanal", o))
            d.addWidget(QLabel("Kanalın sesi izin girişine değil bu kutuya gelir.", objectName="ipucu", wordWrap=True))
        elif k["tur"] in modul.DENETCI:
            self._denetci(d, g, k)
        else:
            d.addWidget(QLabel({"giris": "İzin sesi modüle buradan girer. Sağdaki ucundan tutup başka bir kutuya kablo çek.", "cikis": "Buraya gelen kabloların toplamı ize döner.",
                                "yangiris": "Modülün \"Dinlediği iz\" ayarındaki izin sesi buradan gelir."}[k["tur"]], objectName="ipucu", wordWrap=True))
        self.P._odaksiz(self.ic)
        self.d.addWidget(self.ic)

    def _denetci(self, d, g, k):
        a, m = k["ayar"], self.P.modul()
        if k["tur"] == "makro":
            no = int(a["no"])
            ad = QLineEdit(g["makro"][no - 1], maxLength=30)
            ad.editingFinished.connect(lambda: self.P.makro_adla(no, ad.text()))
            ad.returnPressed.connect(self.P.kutular.setFocus)
            d.addLayout(self.satir("Adı", ad))
            self._kaydir(d, "Değeri", 0, 100, m["ayar"][f"m{no}"], lambda v: m["ayar"].__setitem__(f"m{no}", v))
        else:
            def yaz(ad, x):
                a[ad] = x
                self.P.degisti(notalar=False, bekle=True)
            p = self.P.ayar_paneli(k["tur"], otomasyon.AYARLAR["lfo" if k["tur"] == "lfo" else "tepe"], yaz)
            p.yaz(a)
            d.addWidget(p)
        l = [c for c in g["kon"] if c[0] == k["id"]]
        d.addSpacing(4)
        d.addWidget(QLabel("Oynattıkları", objectName="grup"))
        if not l:
            d.addWidget(QLabel("Kutunun ucundan bir efekte kablo çek, sonra ayarı seç.", objectName="ipucu", wordWrap=True))
        for c in l:
            self._bag(d, c)
        b = MenuDugmesi(tema.simge("yeni"), "Ayar bağla")
        n = QMenu(b)
        n.aboutToShow.connect(lambda: self.P.hedef_menusu(n, k["id"]))
        tema.menu_tak(b, n)
        d.addWidget(b)

    def _bag(self, d, c, sil=True):
        k = modul.bul(self.P.kutular.g(), c[1])
        s, ad = QHBoxLayout(), QLabel(f"{self.P.kutu_adi(k)}: {modul.ayarlar(k)[c[2]][0]}", objectName="ad")
        s.addWidget(ad, 1)
        if sil:
            b = QToolButton(icon=tema.simge("sil"), toolTip="Bağı kaldır")
            b.setAccessibleName("Bağı kaldır")
            b.clicked.connect(lambda: self.P.kon_sil(c))
            s.addWidget(b)
        d.addLayout(s)
        self._kaydir(d, "En az", 0, 100, c[3], lambda v: c.__setitem__(3, v))
        self._kaydir(d, "En çok", 0, 100, c[4], lambda v: c.__setitem__(4, v))


class Modullu:
    """Muzik penceresinin modül işlevleri. modul_no: kutuları açık modül; kutu_no: seçili kutu; kablo_no: seçili kablo."""

    def _modul_kur(self, serit, alan, kaydir):
        """Mikser sekmesinde mikserin yerine açılan görünüm."""
        self.modul_no = self.kutu_no = self.kablo_no = None
        self.kutular = KutuGorunumu(self)
        geri = QPushButton(tema.simge("faderler"), " Mikser")
        geri.setToolTip("Kutuları kapat, miksere dön")
        geri.clicked.connect(self.modul_kapat)
        self.mo_ad = QLabel(objectName="altbaslik")
        ekle = MenuDugmesi(tema.simge("yeni"), "Kutu ekle")
        m = QMenu(ekle)
        m.aboutToShow.connect(lambda: self._kutu_ekle_menusu(m))
        tema.menu_tak(ekle, m)
        ekle.setToolTip("Seçili kablonun arasına ya da seçili kutunun ardına eklenir")
        diz = QPushButton(tema.simge("kutular"), " Diz")
        diz.setToolTip("Kutuları soldan sağa sıraya koy")
        diz.clicked.connect(self.kutulari_diz)
        sil = QPushButton(tema.simge("sil"), " Sil")
        sil.setToolTip("Seçili kutuyu ya da kabloyu sil (Delete)")
        sil.clicked.connect(self.kutu_sil)
        return alan(serit(geri, cizgi(), self.mo_ad, ekle, diz, sil, None, QLabel("Kabloyu kutunun ucundan çek", objectName="ipucu")), kaydir(self.kutular))

    def modul(self):
        """Kutuları açık olan modül; başka ize geçildiyse ya da silindiyse None."""
        return next((e for e in self.v["mikser"][self.iz_no]["efekt"] if e["id"] == self.modul_no and e["tur"] == "modul"), None) if self.modul_no else None

    def modul_ac(self):
        e = self.efekt()
        if e and e["tur"] == "modul":
            self.modul_no, self.kutu_no, self.kablo_no = e["id"], None, None
            self._iz_goster()
            self.kutular.setFocus()

    def modul_kapat(self):
        self.efekt_no, self.modul_no, self.kutu_no, self.kablo_no = self.modul_no or self.efekt_no, None, None, None
        self._iz_goster()

    def _modul_goster(self):
        """Seçimleri projedeki hâline uydurur, mikser ile kutular arasında geçer."""
        m = self.modul()
        if not m:
            self.modul_no = self.kutu_no = self.kablo_no = None
        else:
            g = m["ayar"]["graf"]
            if not modul.bul(g, self.kutu_no):
                self.kutu_no = None
            if self.kablo_no not in [x[0] for x in self.kutular.kablolar()]:
                self.kablo_no = None
            self.mo_ad.setText(self._iz_adi(self.iz_no) + ": " + sesefekt.adi(m))
        self.mikser_yigin.setCurrentIndex(int(bool(m)))
        self.kutular.olc()

    # --- kutular ---

    def kutu(self):
        m = self.modul()
        return modul.bul(m["ayar"]["graf"], self.kutu_no) if m else None

    def kutu_adi(self, k):
        if modul.efekt_mi(k):
            return sesefekt.adi(k)
        if k["tur"] == "kanal":
            return (beste.bul(self.v["kanallar"], k["ayar"]["kanal"]) or {"ad": "Silinmiş kanal"})["ad"]
        if k["tur"] == "makro":
            return self.kutular.g()["makro"][int(k["ayar"]["no"]) - 1]
        return modul.TURLER[k["tur"]][0]

    def kutu_alti(self, k, bagli):
        """Kutunun ikinci satırı."""
        if k["tur"] == "kanal":
            x = beste.bul(self.v["kanallar"], k["ayar"]["kanal"])
            return "" if not x else "Kanal" if x["iz"] == self.iz_no else "Başka ize gidiyor"
        if k["tur"] in modul.DENETCI:
            return "" if any(c[0] == k["id"] for c in self.kutular.g()["kon"]) else "Bağlı değil"
        if not bagli:
            return "Çıkışa bağlı değil"
        return next((k["ayar"][ad] for ad, _, *g in sesefekt.EFEKTLER[k["tur"]].AYARLAR if isinstance(g[0], tuple)), "") if modul.efekt_mi(k) else ""

    def kutu_sec(self, no):
        self.kutu_no, self.kablo_no = no, None
        k = self.kutu()
        self.efekt_no = no if k and modul.efekt_mi(k) else self.modul_no
        self._efekt_goster()
        self.kutular.update()

    def kablo_sec(self, ad):
        self.kutu_no, self.kablo_no, self.efekt_no = None, ad, self.modul_no
        self._efekt_goster()
        self.kutular.update()

    def _kutu_degisti(self):
        self.degisti(notalar=False)
        self._modul_goster()
        self._efekt_goster()

    def kutu_ac_kapa(self, k):
        k["acik"] = not k["acik"]
        self._kutu_degisti()

    def kutu_menusu(self, k, yer):
        m = QMenu(self)
        if modul.efekt_mi(k):
            m.addAction("Kapat" if k["acik"] else "Aç", lambda: self.kutu_ac_kapa(k))
        if k["tur"] in modul.DENETCI:
            self.hedef_menusu(m.addMenu("Ayar bağla"), k["id"])
        a = m.addAction(tema.simge("sil"), "Sil", self.kutu_sil)
        a.setEnabled(k["tur"] not in ("giris", "cikis"))
        m.popup(yer)

    def kutu_sil(self):
        g = self.kutular.g()
        if self.kablo_no:
            ne, a, b, ek = self.kablo_no
            g[ne] = [c for c in g[ne] if (c[0], c[1], c[3] if ne == "bag" else c[2]) != (a, b, ek)]
        elif self.kutu_no and self.kutu() and self.kutu()["tur"] not in ("giris", "cikis"):
            modul.sil(g, self.kutu_no)
        else:
            return
        self.kutu_no, self.kablo_no, self.efekt_no = None, None, self.modul_no
        self._kutu_degisti()

    def kutulari_diz(self):
        modul.yerlestir(self.kutular.g())
        self.kutular.olc()
        self.adim()

    def kutu_bagla(self, a, b, yan=False, yer=None):
        g = self.kutular.g()
        if modul.bul(g, a)["tur"] in modul.DENETCI:
            m = QMenu(self)
            self._ayar_listesi(m, a, modul.bul(g, b))
            m.popup(yer) if m.actions() else self.haber("Bu kutunun denetçiye bağlanacak ayarı yok.")
            return
        try:
            modul.bagla(g, a, b, yan)
        except ValueError as e:
            self.haber(str(e))
            return
        self._kutu_degisti()

    def _ayar_listesi(self, m, a, k):
        for ad, (etiket, *_) in modul.ayarlar(k).items():
            if k["id"] != a:
                m.addAction(etiket, lambda ad=ad: self.ayar_bagla(a, k["id"], ad))

    def hedef_menusu(self, m, a):
        m.clear()
        for k in self.kutular.g()["kutu"]:
            if k["id"] != a and modul.ayarlar(k):
                self._ayar_listesi(m.addMenu(self.kutu_adi(k)), a, k)
        if not m.actions():
            m.addAction("Önce bir efekt ekle").setEnabled(False)

    def ayar_bagla(self, a, b, ad):
        try:
            modul.denetle_bagla(self.kutular.g(), a, b, ad)
        except ValueError as e:
            self.haber(str(e))
            return
        self._kutu_degisti()

    def kon_sil(self, c):
        self.kutular.g()["kon"].remove(c)
        self._kutu_degisti()

    def makro_adla(self, no, ad):
        g = self.kutular.g()
        ad = ad.strip() or f"Makro {no}"
        if g["makro"] and g["makro"][no - 1] != ad:
            g["makro"][no - 1] = ad
            self.degisti(notalar=False)

    def kutu_kanali(self, k, no):
        """Kutuya kanal verir; kanalın sesi bu ize yönlenir."""
        k["ayar"]["kanal"] = no
        beste.bul(self.v["kanallar"], no)["iz"] = self.iz_no
        self._kutu_degisti()
        self.kanal_goster()

    def _kutu_ekle_menusu(self, m):
        m.clear()
        a = m.addMenu(tema.simge("adimlar"), "Kanal")
        for k in self.v["kanallar"]:
            a.addAction(k["ad"], lambda k=k: self.kutu_ekle("kanal", {"kanal": k["id"]}))
        for tur, simge in (("makro", "topuz"), ("lfo", "dalga"), ("takip", "olcer"), ("yangiris", "gonder")):
            m.addAction(tema.simge(simge), modul.TURLER[tur][0], lambda tur=tur: self.kutu_ekle(tur)).setEnabled(tur != "yangiris" or not any(k["tur"] == tur for k in self.kutular.g()["kutu"]))
        m.addSeparator()
        for grup, turler in sesefekt.GRUPLAR:
            a = m.addMenu(grup)
            for tur in turler:
                a.addAction(sesefekt.EFEKTLER[tur].AD, lambda tur=tur: self.kutu_ekle(tur))
        a = m.addMenu(tema.simge("tasarim"), "VST3 efektleri")
        a.aboutToShow.connect(lambda: self._eklenti_menusu(a, False, lambda yol, ad: self.kutu_ekle("eklenti", self.eklenti_ayari(yol, ad))))

    def kutu_ekle(self, tur, ayar=None):
        """Yeni efekt seçili kablonun arasına girer; kutu seçiliyse ondan çıkışa yeni yol açar, hiçbiri seçili değilse çıkıştan önceye konur."""
        m = self.modul()
        g = m["ayar"]["graf"]
        if len(g["kutu"]) >= modul.EN_COK:
            self.haber(f"Bir modülde en çok {modul.EN_COK} kutu olur.")
            return
        if tur == "makro":
            dolu = {int(k["ayar"]["no"]) for k in g["kutu"] if k["tur"] == "makro"}
            no = next((i for i in range(1, modul.MAKRO + 1) if i not in dolu), None)
            if no is None:
                self.haber(f"Bir modülde en çok {modul.MAKRO} makro olur.")
                return
            ayar = {"no": no}
        k = modul.kutu(beste.yeni_no(self.v), tur, 0, 0, ayar)
        cik = next(x for x in g["kutu"] if x["tur"] == "cikis")
        sec, gelen = self.kutu(), [c for c in g["bag"] if c[1] == cik["id"]]
        kablo = next((c for c in g["bag"] if ("bag", c[0], c[1], c[3]) == self.kablo_no), None) or (gelen[0] if not sec and len(gelen) == 1 else None)
        g["kutu"].append(k)
        if modul.efekt_mi(k):
            if kablo and not (self.kutu_no and sec):
                a, b, duzey, yan = kablo
                g["bag"].remove(kablo)
                modul.bagla(g, a, k["id"], duzey=duzey)
                modul.bagla(g, k["id"], b, yan)
            elif sec and modul.verir(sec):
                modul.bagla(g, sec["id"], k["id"])
                modul.bagla(g, k["id"], cik["id"])
        elif tur == "kanal":
            modul.bagla(g, k["id"], cik["id"])
            beste.bul(self.v["kanallar"], ayar["kanal"])["iz"] = self.iz_no
        elif tur == "takip":
            modul.bagla(g, next(x for x in g["kutu"] if x["tur"] == "giris")["id"], k["id"])
        modul.yerlestir(g)
        self.kutu_no, self.kablo_no, self.efekt_no = k["id"], None, k["id"] if modul.efekt_mi(k) else self.modul_no
        self._kutu_degisti()
        if tur == "kanal":
            self.kanal_goster()

    # --- modül menüsü, saklama ---

    def _modul_menusu(self, m):
        m.clear()
        m.addAction(tema.simge("yeni"), "Boş modül", lambda: self.modul_ekle(None))
        m.addSeparator()
        for ad in modul.HAZIR:
            m.addAction(ad, lambda ad=ad: self.modul_ekle(ad))
        m.addSeparator()
        self._zincir_menusu(a := m.addMenu("Benim modüllerim"), "moduller")
        a.menuAction().setEnabled(bool(self.sakli_zincirler("moduller")))

    def modul_ekle(self, ad):
        self.modul_no = None
        self.efekt_ekle("modul", **(modul.hazir(ad, self.yeni_no) if ad else {}))
        self.modul_ac()

    def modul_sakla_sor(self):
        e = self.modul() or self.efekt()
        ad, tamam = Sor.metin(self, "Modülü sakla", "Adı:", self.v["mikser"][self.iz_no]["ad"])
        if tamam:
            e["ayar"]["ad"] = ad.strip()[:60] or sesefekt.adi(e)
            self.degisti(notalar=False)
            self.zincir_sakla(ad, [e], "moduller")
            self._iz_goster()

    def kanallari_al(self, kanallar, kayitlar):
        """Saklanan modülün kanallarını projeye koyar; {eski no: yeni no}."""
        yeni = {}
        for k in kanallar:
            yeni[k["id"]] = self.yeni_no()
        for k in kanallar:
            k = {**k, "id": yeni[k["id"]], "iz": self.iz_no, "ayar": calgi.sesleri_degistir(k["tur"], k["ayar"], kayitlar)}
            if k.get("katman"):
                k["katman"] = [yeni[x] for x in k["katman"] if x in yeni]
            self.v["kanallar"].append(json.loads(json.dumps(k)))
        return yeni
