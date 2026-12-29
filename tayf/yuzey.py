# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tulpar'da birden çok çalışma yüzeyi. Yüzey, en altta duran kilitli bir dikdörtgendir (vektor["yuzey"]); adı katmanın adıdır.
Yüzeyler kendiliğinden yan yana dizilir, üstündekiler yüzeyiyle birlikte gider; her biri ayrı dosya olarak dışa aktarılır."""
import itertools
import math

from PyQt5.QtCore import QPointF, QRectF
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QPushButton, QSpinBox, QVBoxLayout)

import dil
import tema
from duzen import kutusu
from katman import TUVALLER, Katman, bos, dizi, taban, vektor_katmani, yol_kur

SATIR, SINIR = 12000, 30000  # yüzeyler bu enden sonra alt satıra geçer; proje dosyasının en büyük boyu


def yuzeyler(katmanlar):
    return [k for k in katmanlar if k.vektor and k.vektor.get("yuzey")]


def yeri(k):
    return k.matris().map(yol_kur(k.vektor)).boundingRect().toRect()


def yuzey_katmani(ad, x, y, w, h, renk):
    n = [[x + a, y + b, 0.0, 0.0, 0.0, 0.0] for a, b in ((0, 0), (w, 0), (w, h), (0, h))]
    k = vektor_katmani(ad, [{"kapali": True, "n": n}], renk, None, 1)
    k.vektor["yuzey"], k.kilit = True, True
    return k


def diz(boylar):
    """Yan yana dizilen yüzeylerin sol üst köşeleri ve hepsinin kapladığı (en, boy)."""
    ara = max(40, round(max(max(b) for b in boylar) * 0.08))
    x = y = satir = en = 0
    sonuc = []
    for w, h in boylar:
        if x and x + w > SATIR:
            x, y, satir = 0, y + satir + ara, 0
        sonuc.append((x, y))
        en, satir, x = max(en, x + w), max(satir, h), x + w + ara
    return sonuc, (en, y + satir)


def sahipler(katmanlar):
    """Her katmanın üstünde durduğu (değilse en yakın) yüzey: {id(katman): yüzey}. Grup ve kırpılı katman dağılmaz."""
    Y, d = [(k, QRectF(yeri(k))) for k in yuzeyler(katmanlar)], {}
    kalan = [k for k in katmanlar if not any(k is y for y, _ in Y)]
    for k in kalan:
        if id(k) in d:
            continue
        L = [x for x in kalan if k.grup and x.grup == k.grup] or [k]
        q = kutusu(L).center()
        en_yakin = min(Y, key=lambda y: max(y[1].left() - q.x(), q.x() - y[1].right(), 0) + max(y[1].top() - q.y(), q.y() - y[1].bottom(), 0))[0]
        d.update({id(x): en_yakin for x in L})
    for i, k in enumerate(katmanlar):
        if k.kirp and (t := taban(katmanlar, i)) is not None and id(katmanlar[t]) in d:
            d[id(k)] = d[id(katmanlar[t])]
    return d


def kes(katmanlar, yuzey):
    """Yüzey tek başına bir belge olarak: (en, boy, katmanlar). Yüzeye değmeyenler gelmez."""
    r, L, kalan = yeri(yuzey), [], set()
    for i, k in enumerate(katmanlar):
        if k is yuzey:
            if k.vektor["dolgu"]:
                im = bos(r.width(), r.height())
                im.fill(QColor(k.vektor["dolgu"]))
                z = Katman("Arka plan", r.width() / 2, r.height() / 2, im)
                z.gorunur, z.opaklik = k.gorunur, k.opaklik
                L.append(z)
            continue
        t = taban(katmanlar, i) if k.kirp else None
        if k.vektor and k.vektor.get("yuzey") or (t not in kalan if t is not None else not kutusu([k]).intersects(QRectF(r))):
            continue
        kalan.add(i)
        x = k.kopya()
        x.x, x.y = x.x - r.x(), x.y - r.y()
        L.append(x)
    return r.width(), r.height(), L


class YuzeyListesi(QDialog):
    """Yüzey ekleme, çoğaltma, silme, adı, boyu ve rengi. Sonuç: self.L, her biri {"k", "kopya", "ad", "w", "h", "renk"}."""

    def __init__(self, ebeveyn, L):
        super().__init__(ebeveyn)
        self.setWindowTitle("Çalışma yüzeyleri")
        self.L = L
        self.liste = QListWidget()
        self.liste.setAccessibleName("Çalışma yüzeyleri")
        self.liste.setMinimumWidth(190)
        self.ad, self.hazir, self.en, self.boy = QLineEdit(), QComboBox(), QSpinBox(), QSpinBox()
        self.renk, self.saydam = QPushButton(" Kâğıt rengi"), QCheckBox("Saydam")
        self.hazir.addItem("Hazır boylar", None)
        for ad, b in TUVALLER.items():
            self.hazir.addItem(ad, b)
        for o in (self.en, self.boy):
            o.setRange(16, 12000)
            o.setSuffix(" px")
            o.valueChanged.connect(lambda _: self._yaz())
        f = QFormLayout()
        for ad, o in (("Ad", self.ad), ("Boyut", self.hazir), ("En", self.en), ("Boy", self.boy), ("", self.renk), ("", self.saydam)):
            f.addRow(ad, o)
        s = QHBoxLayout()
        self.ekle_d, self.cogalt_d, self.sil_d = (QPushButton(tema.simge(r), ad) for r, ad in (("yeni", " Ekle"), ("kopyala", " Çoğalt"), ("sil", " Sil")))
        self.cogalt_d.setToolTip("Yüzeyi üstündekilerle birlikte çoğaltır")
        self.sil_d.setToolTip("Yüzeyi üstündekilerle birlikte siler; geri alınabilir")
        for o, g in ((self.ekle_d, self.ekle), (self.cogalt_d, self.cogalt), (self.sil_d, self.sil)):
            o.clicked.connect(lambda _, g=g: g())
            s.addWidget(o)
        sol = QVBoxLayout()
        sol.addWidget(self.liste)
        sol.addLayout(s)
        ust = QHBoxLayout()
        ust.addLayout(sol, 1)
        ust.addLayout(f, 1)
        d = QVBoxLayout(self)
        d.addWidget(QLabel("Bir çizimde birden çok boy: her yüzey dışa aktarırken ayrı dosya olur.", wordWrap=True))
        d.addLayout(ust)
        k = QDialogButtonBox()
        self.tamam = k.addButton("Uygula", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        d.addWidget(k)
        self.liste.currentRowChanged.connect(self._goster)
        self.ad.textEdited.connect(lambda _: self._yaz())
        self.hazir.activated.connect(self._hazir_sec)
        self.renk.clicked.connect(lambda: self._renk_sor())
        self.saydam.clicked.connect(lambda v: self._yaz(renk=None if v else "#ffffff"))
        self._doldur(0)

    def _doldur(self, no):
        self.liste.blockSignals(True)
        self.liste.clear()
        self.liste.addItems([d["ad"] for d in self.L])
        self.liste.blockSignals(False)
        self.liste.setCurrentRow(no)
        self._goster()

    def _goster(self, _=0):
        d = self.L[self.liste.currentRow()]
        for o, v in ((self.en, d["w"]), (self.boy, d["h"])):
            o.blockSignals(True)
            o.setValue(v)
            o.blockSignals(False)
        if self.ad.text() != d["ad"]:
            self.ad.setText(d["ad"])
        self.hazir.setCurrentIndex(max(0, next((i for i in range(1, self.hazir.count()) if tuple(self.hazir.itemData(i)) == (d["w"], d["h"])), 0)))
        self.renk.setIcon(tema.renk_simgesi(d["renk"]))
        self.renk.setEnabled(bool(d["renk"]))
        self.saydam.setChecked(not d["renk"])
        self.sil_d.setEnabled(len(self.L) > 1)
        en, boy = diz([(x["w"], x["h"]) for x in self.L])[1]
        self.ekle_d.setEnabled(max(en, boy) + max(d["w"], d["h"]) < SINIR)
        self.cogalt_d.setEnabled(self.ekle_d.isEnabled())
        self.tamam.setEnabled(max(en, boy) <= SINIR)

    def _yaz(self, **a):
        d = self.L[self.liste.currentRow()]
        d.update({"ad": self.ad.text().strip() or d["ad"], "w": self.en.value(), "h": self.boy.value(), **a})
        self.liste.currentItem().setText(d["ad"])
        self._goster()

    def _hazir_sec(self, i):
        if self.hazir.itemData(i):
            w, h = self.hazir.itemData(i)
            self.L[self.liste.currentRow()].update(w=w, h=h)
            self._goster()

    def _renk_sor(self):
        r = QColorDialog.getColor(QColor(self.L[self.liste.currentRow()]["renk"]), self, "Kâğıt rengi")
        if r.isValid():
            self._yaz(renk=r.name())

    def _ad(self):
        adlar = {d["ad"] for d in self.L}
        return next(a for n in itertools.count(len(self.L) + 1) if (a := f"Yüzey {n}") not in adlar)

    def ekle(self):
        d = self.L[self.liste.currentRow()]
        self.L.append({**d, "k": None, "kopya": None, "ad": self._ad()})
        self._doldur(len(self.L) - 1)

    def cogalt(self):
        no = self.liste.currentRow()
        d = self.L[no]
        self.L.insert(no + 1, {**d, "k": None, "kopya": d["k"] or d["kopya"], "ad": self._ad()})
        self._doldur(no + 1)

    def sil(self):
        no = self.liste.currentRow()
        del self.L[no]
        self._doldur(min(no, len(self.L) - 1))


class Yuzeyli:
    """Cizim'e karışır. Yüzey varken tuvalin boyu yüzeylerden gelir; geri alınınca eski boyuna döner."""
    tek_boy = None  # yüzey yokken tuvalin boyu

    def belge_ac(self, *a, **k):
        self.tek_boy = None
        super().belge_ac(*a, **k)

    def _yenile(self):
        s = self.s
        if s.w:
            Y = [yeri(k) for k in yuzeyler(s.katmanlar)]
            if Y:
                self.tek_boy = self.tek_boy or (s.w, s.h)
                s.w, s.h = max(r.x() + r.width() for r in Y), max(r.y() + r.height() for r in Y)
            elif self.tek_boy:
                (s.w, s.h), self.tek_boy = self.tek_boy, None
            s.yuzeyli = bool(Y)
        super()._yenile()

    def adim(self):
        for k in yuzeyler(self.s.katmanlar):
            if not k.kilit:  # yapıştırılan ya da kilidi açılan yüzey sıradan dikdörtgendir
                del k.vektor["yuzey"]
        super().adim()

    def katman_ekle(self, k):
        """Tuvalin ortasına konan yeni öğe, yüzeyler arasına değil seçilinin yüzeyine gelir."""
        s, y = self.s, self._etkin_yuzey()
        if y and abs(k.x - s.w / 2) < 1 and abs(k.y - s.h / 2) < 1:
            k.x, k.y = y.x, y.y
        super().katman_ekle(k)

    def kilitle(self):
        if yuzeyler(self.s.secililer()):
            self.s.mesaj.emit("Çalışma yüzeyi hep kilitlidir. Boyu ve rengi: Katman > Çalışma yüzeyleri.")
        else:
            super().kilitle()

    def cogalt(self):
        k = self.s.katman()
        if k and yuzeyler([k]):
            L = self._yuzey_listesi()
            no = next(i for i, d in enumerate(L) if d["k"] is k)
            L.insert(no + 1, {**L[no], "k": None, "kopya": k, "ad": k.ad + " kopya"})
            if max(diz([(d["w"], d["h"]) for d in L])[1]) <= SINIR:
                self.yuzeyleri_yaz(L)
        else:
            super().cogalt()

    def _yuzey_listesi(self):
        """Pencerenin düzenlediği liste. Yüzeyi olmayan çizimde tuvalin kendisi ilk yüzey sayılır."""
        Y = yuzeyler(self.s.katmanlar) or [yuzey_katmani("Yüzey 1", 0, 0, self.s.w, self.s.h, self._kagit_rengi())]
        return [{"k": k, "kopya": None, "ad": k.ad, "w": yeri(k).width(), "h": yeri(k).height(), "renk": k.vektor["dolgu"]} for k in Y]

    def _kagit_rengi(self):
        """Tuvali kaplayan düz renkli arka plan; yoksa None."""
        k = self.s.katmanlar[0]
        if not k.im or k.maske or k.opaklik < 1 or not k.gorunur or k.boyut() != (self.s.w, self.s.h) or (k.x, k.y, k.olcek, k.aci) != (self.s.w / 2, self.s.h / 2, 1.0, 0.0):
            return None
        a = dizi(k.im)[:, :k.im.width()]
        return QColor(*(int(x) for x in a[0, 0, 2::-1])).name() if a[0, 0, 3] == 255 and (a == a[0, 0]).all() else None

    def yuzeyleri_duzenle(self):
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        d = YuzeyListesi(self, self._yuzey_listesi())
        if d.exec_() == QDialog.Accepted:
            self.yuzeyleri_yaz(d.L)

    def yuzeyleri_yaz(self, L):
        s = self.s
        if not yuzeyler(s.katmanlar):
            ilk = next((k for d in L for k in (d["k"], d["kopya"]) if k), None)
            if not ilk or len(L) == 1 and (L[0]["ad"], L[0]["w"], L[0]["h"], L[0]["renk"]) == (ilk.ad, s.w, s.h, ilk.vektor["dolgu"]):
                return
            s.katmanlar = [ilk, *s.katmanlar[1 if self._kagit_rengi() else 0:]]
        sahip, yeni, kalan = sahipler(s.katmanlar), [], {}
        for d, (x, y) in zip(L, diz([(d["w"], d["h"]) for d in L])[0]):
            yeni.append(yuzey_katmani(d["ad"], x, y, d["w"], d["h"], d["renk"]))
            kaynak = d["k"] or d["kopya"]
            if not kaynak:
                continue
            r, gruplar = yeri(kaynak), {}
            for i, k in enumerate(s.katmanlar):
                if sahip.get(id(k)) is not kaynak:
                    continue
                n = k.kopya()
                n.x, n.y = k.x + x - r.x(), k.y + y - r.y()
                if d["kopya"] and k.grup:
                    n.grup = gruplar.setdefault(k.grup, 1 + max((z.grup for z in [*s.katmanlar, *(q for v in kalan.values() for q in v)]), default=0) + len(gruplar))
                kalan.setdefault((bool(d["kopya"]), len(yeni) if d["kopya"] else 0, i), []).append(n)
        s.katmanlar = [*yeni, *(k for a in sorted(kalan) for k in kalan[a])]
        s.aktif, s.ek = len(s.katmanlar) - 1, []
        s.oran = None
        self.adim()

    # --- çıktı ---

    def _etkin_yuzey(self):
        Y, k = yuzeyler(self.s.katmanlar), self.s.katman()
        if not Y:
            return None
        return k if any(k is y for y in Y) else sahipler(self.s.katmanlar).get(id(k), Y[0])

    def _cikti(self, yuzey=None):
        """Önizlenen, gönderilen ve aktarılan belge: verilen, yoksa seçilinin yüzeyi; yüzey yoksa bütün çizim."""
        yuzey = yuzey or self._etkin_yuzey()
        return kes(self.s.katmanlar, yuzey) if yuzey else (self.s.w, self.s.h, self.s.katmanlar)


def yuzey_cerceveleri(c, T, katmanlar, secili):
    """Tuvalde yüzeylerin çerçevesi ve adı."""
    for k in yuzeyler(katmanlar):
        r = T.mapRect(QRectF(yeri(k)))
        c.setPen(QColor(tema.VURGU if k is secili else tema.KENAR))
        c.drawRect(r)
        c.setPen(QColor(tema.YAZI2))
        c.drawText(QPointF(r.x(), math.floor(r.y()) - 6), dil.c(k.ad))

