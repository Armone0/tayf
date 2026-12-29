# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tulpar'ın desen dolgusu ve sembolleri: paneldeki kartlar, seçim penceresi, seçilenden desen ve sembol yapma."""
import copy

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap, QTransform
from PyQt5.QtWidgets import QCheckBox, QColorDialog, QDialog, QDialogButtonBox, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout

import desen
import tema
from duzen import kutusu
from katman import desen_oku, parcadan, sekil_katmani, sembol_katmani, sembol_oku, yazidan_sekil
from parcalar import Kaydirici, kart


def _resim(ciz):
    p = QPixmap(144, 144)
    p.fill(Qt.transparent)
    c = QPainter(p)
    c.setRenderHint(QPainter.Antialiasing)
    c.scale(2, 2)
    ciz(c)
    c.end()
    p.setDevicePixelRatio(2)
    s = QIcon(p)
    s.addPixmap(p, QIcon.Selected)
    return s


def desen_simgesi(d):
    k = sekil_katmani("", "dikdortgen", QPointF(1, 1), QPointF(71, 71), 1, True, QColor("#f4f1ea"))
    k.vektor["desen"] = {**d, "olcek": 100 * 72 / 2.6 / max(d["w"], d["h"]), "aci": 0}
    return _resim(k.ciz)


def sembol_simgesi(d):
    k = sembol_katmani(d["ad"], copy.deepcopy(d["parcalar"]), 36, 36)
    k.olcek = 60 / max(k.boyut())

    def ciz(c):
        c.fillRect(QRectF(0, 0, 72, 72), QColor("#f4f1ea"))
        k.ciz(c)
    return _resim(ciz)


class KitapPenceresi(QDialog):
    """Hazır olanlar ile kullanıcının kaydettikleri. Seçilen: self.secilen."""

    def __init__(self, ebeveyn, baslik, ipucu, hazir, kitap, simge, tamam):
        super().__init__(ebeveyn)
        self.setWindowTitle(baslik)
        self.resize(640, 520)
        self.hazir, self.kitap, self.simge = hazir, kitap, simge
        self.liste = QListWidget()
        self.liste.setAccessibleName(baslik)
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setIconSize(QSize(72, 72))
        self.liste.setGridSize(QSize(100, 112))
        self.liste.setWordWrap(True)
        self.liste.itemDoubleClicked.connect(lambda _: self.accept())
        self.liste.currentRowChanged.connect(self._secildi)
        d = QVBoxLayout(self)
        y = QLabel(ipucu, wordWrap=True)
        d.addWidget(y)
        d.addWidget(self.liste)
        k = QDialogButtonBox()
        self.tamam = k.addButton(tamam, QDialogButtonBox.AcceptRole)
        self.sil_d = k.addButton("Kitaplıktan sil", QDialogButtonBox.ActionRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        self.sil_d.clicked.connect(self.sil)
        d.addWidget(k)
        self._doldur()

    def _doldur(self):
        self.liste.clear()
        for no, (ad, d) in enumerate([*self.kitap.ogeler.items(), *self.hazir.items()]):
            o = QListWidgetItem(self.simge(d), ad)
            o.setData(Qt.UserRole, d)
            o.setData(Qt.UserRole + 1, no < len(self.kitap.ogeler))
            self.liste.addItem(o)
        self.liste.setCurrentRow(0)
        self._secildi()

    def _secildi(self, _=0):
        o = self.liste.currentItem()
        self.tamam.setEnabled(bool(o))
        self.sil_d.setVisible(bool(o and o.data(Qt.UserRole + 1)))

    @property
    def secilen(self):
        return copy.deepcopy(self.liste.currentItem().data(Qt.UserRole))

    def sil(self):
        ad = self.liste.currentItem().text()
        if QMessageBox.question(self, "Sil", f'"{ad}" kitaplıktan silinsin mi? Çizimlerde kullanılanlar yerinde kalır.') == QMessageBox.Yes:
            self.kitap.yaz(ad)
            self._doldur()


class Desenli:
    """Cizim'e karışır."""
    son_sembol = ""

    def _desen_kur(self):
        d = kart(self.secili_ic, "Desen")
        self.desen_kart = d.parentWidget()
        self.secili_ic.insertWidget(self.secili_ic.indexOf(self.vektor_panel) + 1, self.desen_kart)
        self.desen_d, self.desen_renk_d, self.desen_sil_d = QPushButton("Desen seç..."), QPushButton(" Desenin rengi"), QPushButton("Deseni kaldır")
        self.desen_d.setToolTip("Şeklin içine döşenir; dolgu rengi arkasında kalır")
        self.desen_renk_d.setToolTip("Bütün deseni tek renk yapar")
        self.desen_d.clicked.connect(lambda: self.desen_sec())
        self.desen_renk_d.clicked.connect(lambda: self._desen_rengi())
        self.desen_sil_d.clicked.connect(lambda: self._vektor_yaz(desen=None))
        self.desen_olcek = Kaydirici("Boy", 5, 400, 1, 100, arac=True, birim="%")
        self.desen_bosluk = Kaydirici("Boşluk", -50, 200, 1, 0, arac=True, birim="%")
        self.desen_aci = Kaydirici("Açı", 0, 359, 1, 0, arac=True, birim="°")
        self.desen_tugla = QCheckBox("Satırları yarım kaydır")
        for ad, o in (("olcek", self.desen_olcek), ("bosluk", self.desen_bosluk), ("aci", self.desen_aci)):
            o.degisti.connect(lambda v, ad=ad: self._desen_yaz(**{ad: v}))
        self.desen_tugla.clicked.connect(lambda v: self._desen_yaz(tugla=v))
        self.desen_ayar = self.desen_renk_d, self.desen_olcek, self.desen_bosluk, self.desen_aci, self.desen_tugla, self.desen_sil_d
        for o in (self.desen_d, *self.desen_ayar):
            d.addWidget(o)
        d = kart(self.secili_ic, "Sembol")
        self.sembol_kart = d.parentWidget()
        self.secili_ic.insertWidget(1, self.sembol_kart)
        self.sembol_yazi = QLabel(wordWrap=True)
        self.sembol_ac_d = QPushButton("Sembolü aç")
        self.sembol_ac_d.setToolTip("Bu kopya düzenlenebilen şekillere ayrılır")
        self.sembol_ac_d.clicked.connect(lambda: self.sembol_ac())
        d.addWidget(self.sembol_yazi)
        d.addWidget(self.sembol_ac_d)

    def _desen_menusu(self, m):
        m.addSeparator()
        for ad, f in (("Seçilenden desen yap...", self.desen_yap), ("Seçilenden sembol yap...", self.sembol_yap), ("Semboller...", self.sembol_sec)):
            self._eylem(m, ad, f)

    def _desen_goster(self):
        k = self.s.katman() if self.s.w else None
        v = (k and k.vektor) or {}
        d, b = v.get("desen"), v.get("sembol")
        self.desen_kart.setVisible(bool(v) and not b and any(y["kapali"] for y in v["yollar"]))
        self.sembol_kart.setVisible(bool(b))
        self.desen_d.setText(d["ad"] + "..." if d else "Desen seç...")
        for o in self.desen_ayar:
            o.setVisible(bool(d))
        if d:
            for ad, o in (("olcek", self.desen_olcek), ("bosluk", self.desen_bosluk), ("aci", self.desen_aci)):
                o.yaz(d[ad])
            self.desen_tugla.setChecked(d["tugla"])
            self.desen_renk_d.setIcon(tema.renk_simgesi(self._ilk_renk(d)))
        if b:
            n = len(self._kopyalar(b["ad"]))
            self.sembol_yazi.setText(f"{b['ad']}: çizimde {n} kopya. Değiştirmek için aç, düzenle, seç ve aynı adla yeniden sembol yap; bütün kopyalar yenilenir.")

    # --- desen ---

    @staticmethod
    def _ilk_renk(d):
        return next((r for p in d["parcalar"] for r in (p["vektor"]["dolgu"], p["vektor"]["cizgi"]) if r), "#000000")

    def _kitap(self, ad, oku):
        return desen.Kitaplik(self.VERI / f"{ad}.json", oku)

    def desen_sec(self):
        hazir = {ad: desen.hazir(ad, self.s.renk.name()) for ad in desen.HAZIR}
        d = KitapPenceresi(self, "Desen seç", "Kendi desenini yapmak için şekilleri seç: Katman > Seçilenden desen yap.", hazir, self._kitap("desenler", desen_oku), desen_simgesi, "Uygula")
        if d.exec_() == QDialog.Accepted:
            self.desen_uygula(d.secilen)

    def desen_uygula(self, d):
        """Karo, şeklin kısa kenarına yaklaşık beş kez sığacak boyda başlar."""
        k = self.s.katman()
        d["olcek"] = min(max(round(100 * min(k.boyut()) / 5 / max(d["w"], d["h"])), 5), 400)
        self._vektor_yaz(desen=d)
        self.adim()

    def _desen_yaz(self, **a):
        for k in self._hedefler():
            if k.vektor and k.vektor.get("desen"):
                k.vektor["desen"] = {**k.vektor["desen"], **a}
        self.s.update()
        self.bekle.start()

    def _desen_rengi(self):
        d = self.s.katman().vektor["desen"]
        r = QColorDialog.getColor(QColor(self._ilk_renk(d)), self, "Desenin rengi")
        if r.isValid():
            d = copy.deepcopy(d)
            for p in d["parcalar"]:
                v = p["vektor"]
                v["dolgu"], v["cizgi"] = v["dolgu"] and r.name(), v["cizgi"] and r.name()
                v.pop("gecis", None)
            self._desen_yaz(parcalar=d["parcalar"])
            self._yer_goster()

    def _secilen_sekiller(self, ne):
        """Seçilenler, yazıları şekle çevrilmiş kopyalar olarak; giremeyen varsa söyler ve boş döner."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        L = [k for k in (self.s.oynayan() if self.s.w else []) if k.gorunur]
        if not L or any(k.im or k.kirp or k.pers or k.ayar for k in L):
            self.s.mesaj.emit(f"{ne} yapmak için bir ya da birden çok şekil seç. Resimler giremez.")
            return []
        return [x for k in L for x in (yazidan_sekil(k) if k.yazi else [k.kopya()])]

    def _ad_sor(self, baslik, yazi, ad):
        ad, tamam = QInputDialog.getText(self, baslik, yazi, text=ad)
        return ad.strip()[:60] if tamam else ""

    def desen_yap(self):
        L = self._secilen_sekiller("Desen")
        while any(k.vektor.get("sembol") for k in L):  # karoda sembol açılmış durur
            L = [x for k in L for x in (self._acilmis(k) if k.vektor.get("sembol") else [k])]
        if any(k.vektor.get("desen") for k in L):
            self.s.mesaj.emit("Desenli şekil başka desene giremez; önce desenini kaldır.")
            return
        ad = L and self._ad_sor("Desen yap", "Desenin adı:", "Desenim")
        if not ad:
            return
        r = kutusu(L)
        d = desen.yeni(ad, r.width(), r.height(), [desen.parca(k, r.center()) for k in L])
        if self._dene("Kaydedilemedi", lambda: self._kitap("desenler", desen_oku).yaz(ad, d)):
            self.s.mesaj.emit(f'"{ad}" kaydedildi. Bir şekil seç, sağdaki Desen seç düğmesinden uygula.')

    # --- sembol ---

    def _kopyalar(self, ad):
        return [k for k in self.s.katmanlar if k.vektor and k.vektor.get("sembol") and k.vektor["sembol"]["ad"] == ad]

    @staticmethod
    def _acilmis(k):
        L = parcadan(k.vektor["sembol"]["parcalar"], QTransform().translate(k.x, k.y).rotate(k.aci).scale(k.olcek, k.olcek), type(k))
        for x in L:
            x.opaklik *= k.opaklik
        return L

    def _icinde(self, v, ad):
        b = v.get("sembol")
        return bool(b) and (b["ad"] == ad or any(self._icinde(p["vektor"], ad) for p in b["parcalar"]))

    def sembol_yap(self):
        L = self._secilen_sekiller("Sembol")
        ad = L and self._ad_sor("Sembol yap", "Sembolün adı. Var olan bir adı verirsen o sembolün çizimdeki bütün kopyaları değişir:", self.son_sembol or "Sembol")
        if not ad:
            return
        if any(self._icinde(k.vektor, ad) for k in L):
            self.s.mesaj.emit("Sembol kendi içine konamaz; içindeki kopyayı önce aç.")
            return
        orta = kutusu(L).center()
        yeni = sembol_katmani(ad, [desen.parca(k, orta) for k in L], orta.x(), orta.y())
        if not self._dene("Kaydedilemedi", lambda: self._kitap("semboller", sembol_oku).yaz(ad, yeni.vektor["sembol"])):
            return
        s, eski = self.s, self.s.oynayan()
        for k in self._kopyalar(ad):
            k.vektor = copy.deepcopy(yeni.vektor)
        i = next(i for i, x in enumerate(s.katmanlar) if x is eski[-1])
        s.katmanlar[i] = yeni
        s.katmanlar = [x for x in s.katmanlar if x is yeni or not any(x is y for y in eski)]
        s.aktif, s.ek, self.son_sembol = next(i for i, x in enumerate(s.katmanlar) if x is yeni), [], ad
        self.adim()

    def sembol_ac(self):
        self._bekleyeni_yaz()
        s, k = self.s, self.s.katman()
        if not (k and k.vektor and k.vektor.get("sembol")) or k.kilit:
            return
        L, i = self._acilmis(k), s.aktif
        if len(L) > 1:
            no = max(x.grup for x in s.katmanlar) + 1
            for x in L:
                x.grup = no
        s.katmanlar = [*s.katmanlar[:i], *L, *s.katmanlar[i + 1:]]
        s.aktif, s.ek, self.son_sembol = i + len(L) - 1, L[:-1], k.vektor["sembol"]["ad"]
        self.adim()

    def sembol_sec(self):
        """Kitaplıktakiler ve bu çizimde olup kitaplıkta olmayanlar."""
        kitap = self._kitap("semboller", sembol_oku)
        burada = {k.vektor["sembol"]["ad"]: k.vektor["sembol"] for k in self.s.katmanlar if k.vektor and k.vektor.get("sembol")}
        d = KitapPenceresi(self, "Semboller", "Sembol yapmak için şekilleri seç: Katman > Seçilenden sembol yap. Sembol tek parça durur, istediğin kadar kopyası konur.",
                           {ad: b for ad, b in burada.items() if ad not in kitap.ogeler}, kitap, sembol_simgesi, "Çizime ekle")
        if d.exec_() == QDialog.Accepted:
            self.sembol_koy(d.secilen)

    def sembol_koy(self, b):
        k = sembol_katmani(b["ad"], b["parcalar"], self.s.w / 2, self.s.h / 2)
        k.olcek = min(1.0, 0.8 * self.s.w / k.boyut()[0], 0.8 * self.s.h / k.boyut()[1])
        if (L := self._kopyalar(b["ad"])):  # çizimdeki kopyalar kitaplıktakinden yeniyse onlara uyar
            k.vektor = copy.deepcopy(L[0].vektor)
        self.katman_ekle(k)
        self._arac("tasi")
