# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de karo seti ve harita. Karo katmanı da sıradan bir resimdir: harita, hücrelerdeki resimlerden çıkarılır.
Böylece bütün araçlar, kareler ve geçmiş karoda da aynı çalışır."""
import json
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPen
from PyQt5.QtWidgets import QCheckBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget

import dosya
import piksel as P
import tema
from parcalar import VURGU
from pikseltablo import TABLO_COK, tablo_resmi

# ---------- motor ----------


def hucreler(im, w, h):
    """(satır, sütun, h, w, 4) görünüm; kenarda yarım kalan hücre girmez."""
    s, c = im.shape[0] // h, im.shape[1] // w
    return im[:s * h, :c * w].reshape(s, h, c, w, 4).swapaxes(1, 2)


def _tekler(L):
    """Aynısı ve boşu olmayan karolar, geliş sırasıyla."""
    s = {}
    for x in L:
        if x[..., 3].any():
            x = np.ascontiguousarray(x)
            s.setdefault(x.tobytes(), x)
    return [P.dondur(x.copy()) for x in s.values()]


def ekle(b, w, h, yeni):
    """Yeni karoları sete katar."""
    L = _tekler([*b.karolar, *yeni])
    if len(L) > P.KARO_COK:
        raise ValueError(f"Bir sette en çok {P.KARO_COK} karo olabilir; burada {len(L)} ayrı karo var. Karo boyunu büyüt.")
    return b._replace(karo=(w, h), karolar=tuple(L))


def topla(b, i, w, h):
    """i. katmandaki bütün karelerin ayrı hücrelerini sete katar."""
    return ekle(b, w, h, [x for im in {id(im): im for im in P.tum(b, b.katmanlar[i])}.values() for x in hucreler(im, w, h).reshape(-1, h, w, 4)])


def yay(b, i, yeni):
    """Karo katmanına çizim: değişen karonun aynısı olan bütün hücreler, öbür karelerde ve sette de değişir. Boş hücre yayılmaz."""
    k = b.katmanlar[i]
    if not k.karo or not b.karo:
        return b.kat(i, im=yeni)
    w, h = b.karo
    A, B, es = hucreler(k.im, w, h), hucreler(yeni, w, h), {}
    for y, x in np.argwhere((A != B).any((2, 3, 4))).tolist():
        if A[y, x, ..., 3].any():
            y2 = es.setdefault(A[y, x].tobytes(), A[y, x].copy())
            fark = (A[y, x] != B[y, x]).any(2)
            y2[fark] = B[y, x][fark]
    if not es:
        return b.kat(i, im=yeni)
    eskiler = [np.frombuffer(a, np.uint8).reshape(h, w, 4) for a in es]
    bitti = {}

    def g(im, taban):
        if id(im) not in bitti:
            s = taban.copy()
            H, S = hucreler(im, w, h), hucreler(s, w, h)
            degisti = False
            for eski, y in zip(eskiler, es.values()):
                m = (H == eski).all((2, 3, 4))
                if m.any():
                    S[m], degisti = y, True
            bitti[id(im)] = P.dondur(s) if degisti or taban is not im else im
        return bitti[id(im)]
    im = g(k.im, yeni)
    b = b._replace(karolar=tuple(_tekler([es.get(x.tobytes(), x) for x in b.karolar])))
    return b.kat(i, imler=tuple(x if x is None else g(x, x) for x in k.imler)).kat(i, im=im)  # bağlı kareler son hâli alsın


def koy(im, w, h, x, y, karo=None):
    """(x, y) hücresine karoyu koyar, karo yoksa hücreyi boşaltır. im yerinde değişir."""
    if 0 <= x < im.shape[1] // w and 0 <= y < im.shape[0] // h:
        im[y * h:(y + 1) * h, x * w:(x + 1) * w] = 0 if karo is None else karo


def set_resmi(karolar, w, h, sutun=None):
    """Karoların dizildiği resim ve sütun sayısı."""
    sutun = sutun or min(len(karolar), max(1, min(16, 1024 // w), -(-len(karolar) // max(1, TABLO_COK // h))))  # boyu sınırı aşmasın
    s = np.zeros((-(-len(karolar) // sutun) * h, sutun * w, 4), np.uint8)
    for i, x in enumerate(karolar):
        koy(s, w, h, i % sutun, i // sutun, x)
    return s, sutun


def harita(b, resim_adi):
    """(karo seti resmi, Tiled haritası): açık karenin görünen katmanları. Sette olmayan karolar sona eklenir."""
    w, h = b.karo
    karolar = list(b.karolar)
    sira = {x.tobytes(): i for i, x in enumerate(karolar, 1)}
    sutun, satir = -(-b.en // w), -(-b.boy // h)
    L = []
    for k in b.katmanlar:
        if not P.gorunur(b, k):
            continue
        im = np.zeros((satir * h, sutun * w, 4), np.uint8)  # kenarda yarım kalan hücre saydamla tamamlanır
        im[:b.boy, :b.en] = k.im
        d = []
        for x in hucreler(im, w, h).reshape(-1, h, w, 4):
            if x[..., 3].any():
                a = x.tobytes()
                if a not in sira:
                    karolar.append(x)
                    sira[a] = len(karolar)
                d.append(sira[a])
            else:
                d.append(0)
        L.append({"id": len(L) + 1, "name": k.ad, "type": "tilelayer", "x": 0, "y": 0, "width": sutun, "height": satir, "opacity": round(k.opaklik, 3), "visible": True, "data": d})
    if not karolar:
        raise ValueError("Çizim boş, haritaya konacak karo yok.")
    if len(karolar) > 65536:
        raise ValueError("Çizimde çok fazla ayrı karo var. Karo boyunu büyüt.")
    resim, n = set_resmi(karolar, w, h)
    if max(resim.shape) > TABLO_COK:
        raise ValueError("Karo seti çok büyük bir resim olurdu. Karo boyunu büyüt.")
    return resim, {
        "type": "map", "version": "1.10", "orientation": "orthogonal", "renderorder": "right-down", "infinite": False, "width": sutun, "height": satir,
        "tilewidth": w, "tileheight": h, "nextlayerid": len(L) + 1, "nextobjectid": 1, "layers": L,
        "tilesets": [{"firstgid": 1, "name": Path(resim_adi).stem, "image": resim_adi, "imagewidth": resim.shape[1], "imageheight": resim.shape[0],
                      "tilewidth": w, "tileheight": h, "columns": n, "tilecount": len(karolar), "margin": 0, "spacing": 0}]}


# ---------- pencere ----------

class _Karolar(QWidget):
    """Setteki karolar; tıklanan seçilir."""
    secildi = pyqtSignal(int)
    EN = 296

    def __init__(self, zemin):
        super().__init__()
        self.zemin, self.karolar, self.secili, self.resimler = zemin, None, None, []
        self.setAccessibleName("Karolar")
        self.setFixedWidth(self.EN)

    def yaz(self, karolar, boy, secili):
        if karolar is not self.karolar:
            self.karolar = karolar
            self.resimler = [QImage(x.data, x.shape[1], x.shape[0], x.shape[1] * 4, QImage.Format_RGBA8888) for x in karolar]
        w, h = boy
        self.kutu = max(1, round(36 / max(w, h))) if max(w, h) <= 36 else 36 / max(w, h)
        self.kutu = int(w * self.kutu) + 6, int(h * self.kutu) + 6
        self.sutun = max(1, self.EN // self.kutu[0])
        self.secili = secili
        self.setFixedHeight(max(1, -(-len(karolar) // self.sutun)) * self.kutu[1] + 2)
        self.update()

    def paintEvent(self, e):
        c = QPainter(self)
        w, h = self.kutu
        for i, im in enumerate(self.resimler):
            r = QRectF(i % self.sutun * w + 3, i // self.sutun * h + 3, w - 6, h - 6)
            if r.intersects(QRectF(e.rect()).adjusted(-3, -3, 3, 3)):
                c.fillRect(r, self.zemin)
                c.drawImage(r, im, QRectF(im.rect()))
                if i == self.secili:
                    c.setPen(QPen(VURGU, 2))
                    c.drawRect(r.adjusted(-1.5, -1.5, 1.5, 1.5))

    def mousePressEvent(self, e):
        w, h = self.kutu
        i = e.y() // h * self.sutun + e.x() // w
        if e.x() // w < self.sutun and i < len(self.resimler):
            self.secildi.emit(i)


class KaroPenceresi(QDialog):
    """Tuvalin yanında açık durur."""

    def __init__(self, p):
        super().__init__(p, Qt.Tool)
        self.setWindowTitle("Karo seti")
        self.p = p
        d = QVBoxLayout(self)
        s = QHBoxLayout()
        s.addWidget(QLabel("Karo boyu"))
        self.en, self.boy = QSpinBox(), QSpinBox()
        for k, ad in ((self.en, "Karo genişliği"), (self.boy, "Karo yüksekliği")):
            k.setRange(2, P.KARO_BOY)
            k.setValue(16)
            k.setSuffix(" piksel")
            k.setAccessibleName(ad)
            k.setToolTip("Sette karo varken boy değişmez; önce seti boşalt")
            s.addWidget(k, 1)
        d.addLayout(s)
        self.karolar = _Karolar(p.s.zemin)
        self.karolar.secildi.connect(self.sec)
        alan = QScrollArea()
        alan.setWidget(self.karolar)
        alan.setMinimumSize(self.karolar.EN + 24, 180)
        d.addWidget(alan, 1)
        self.bilgi = QLabel(objectName="ipucu")
        self.bilgi.setWordWrap(True)
        d.addWidget(self.bilgi)
        self.katman = QCheckBox("Bu katmanda aynı karolar birlikte değişsin")
        self.katman.setToolTip("Bir karonun üstüne çizince, bu katmandaki bütün aynı karolar ve setteki eşi de değişir")
        self.katman.clicked.connect(self._katman)
        d.addWidget(self.katman)
        g = QGridLayout()
        self.dugmeler = {}
        for i, (k, ad, f) in enumerate((("topla", "Katmandan topla", p.karo_topla), ("ac", "Resimden aç...", p.karo_ac_sor),
                                        ("sil", "Karoyu setten çıkar", self._sil), ("bosalt", "Seti boşalt", self._bosalt))):
            b = self.dugmeler[k] = QPushButton(ad, autoDefault=False)
            b.clicked.connect(lambda _, f=f: (p.s.bitir(), f()))
            g.addWidget(b, i // 2, i % 2)
        d.addLayout(g)
        b = self.dugmeler["aktar"] = QPushButton("Karo haritası olarak dışa aktar...", autoDefault=False)
        b.clicked.connect(lambda _: p.harita_sor())  # süren işi kendisi bitirir
        d.addWidget(b)
        self.yenile()

    def boyu(self):
        return self.en.value(), self.boy.value()

    def yenile(self):
        b = self.p.b
        self.setEnabled(bool(b))
        if not b:
            return
        if b.karo:
            for k, v in zip((self.en, self.boy), b.karo):
                k.setValue(v)
        for k in (self.en, self.boy):
            k.setEnabled(not b.karolar)
        n, no = len(b.karolar), self.p.s.karo_no
        self.karolar.yaz(b.karolar, b.karo or self.boyu(), no)
        self.katman.setChecked(b.katmanlar[self.p.s.i].karo)
        self.dugmeler["sil"].setEnabled(no is not None and no < n)
        self.dugmeler["bosalt"].setEnabled(n > 0)
        self.bilgi.setText(f"{n} karo. Birini seçip tuvalde tıkla ya da sürükle; sağ tuş hücreyi boşaltır, Alt ile tıklamak karoyu alır." if n else
                           "Set boş. Çizdiğin katmandan topla ya da hazır bir karo seti resmi aç.")

    def sec(self, i):
        self.p.s.karo_no = i
        self.p._arac("karo")
        self.yenile()

    def _sil(self):
        L, i = self.p.b.karolar, self.p.s.karo_no
        self.p.s.karo_no = None
        self.p.adim(self.p.b._replace(karolar=L[:i] + L[i + 1:]))

    def _bosalt(self):
        b = self.p.b
        self.p.adim(b._replace(karolar=(), karo=b.karo if any(k.karo for k in b.katmanlar) else ()))  # karo çizgileri de kalksın

    def _katman(self, v):
        self.p.s.bitir()
        b = self.p.b
        self.p.adim((b if b.karo else b._replace(karo=self.boyu())).kat(self.p.s.i, karo=bool(v)))


class Karolar:
    """Pencerenin karo yarısı: PikselPenceresi bundan da türer."""
    karo_pen = None

    def karo_seti(self):
        if not self.karo_pen:
            self.karo_pen = KaroPenceresi(self)
        self.karo_pen.yenile()
        self.karo_pen.show()
        self.karo_pen.raise_()

    def _karo_yenile(self):
        """Karo aracı yalnız karosu olan çizimde rayda durur."""
        var, e = bool(self.b and self.b.karolar), self.e_arac["karo"]
        if var != (e in self.arac_cubugu.actions()):
            if var:
                self.arac_cubugu.insertAction(self.e_arac["damlalik"], e)
            else:
                self.arac_cubugu.removeAction(e)
        if self.s.karo_no is not None and (not var or self.s.karo_no >= len(self.b.karolar)):
            self.s.karo_no = None
        if self.karo_pen and self.karo_pen.isVisible():
            self.karo_pen.yenile()

    def _karo_boyu(self):
        return self.b.karo or (self.karo_pen.boyu() if self.karo_pen else (16, 16))

    def karo_topla(self):
        boy = self.karo_pen.boyu() if self.karo_pen and not self.b.karolar else self._karo_boyu()

        self._dene("Toplanamadı", lambda: self._seti_yaz(topla(self.b, self.s.i, *boy)))

    def _seti_yaz(self, b):
        if len(b.karolar) == len(self.b.karolar):
            self.statusBar().showMessage("Sete girecek yeni karo yok.", 6000)
        else:
            self.adim(b)

    def karo_ac_sor(self):
        yol = QFileDialog.getOpenFileName(self, "Karo seti resmi aç", self.klasor or "", "Resimler (*.png *.webp *.gif *.bmp)")[0]
        if yol:
            self.karo_ac(yol)

    def karo_ac(self, yol):
        """Resim karo boyuna bölünür, boş ve tekrarlayan karolar alınmaz."""
        w, h = self.karo_pen.boyu() if self.karo_pen and not self.b.karolar else self._karo_boyu()
        self._dene("Açılamadı", lambda: self._seti_yaz(ekle(self.b, w, h, hucreler(tablo_resmi(yol), w, h).reshape(-1, h, w, 4))))

    def harita_sor(self):
        self.s.bitir()
        yol = self._hedef_sor("Karo haritası olarak dışa aktar", ".tmj", "Tiled haritası (*.tmj)", (".tmj", ".json"))
        if yol:
            self.harita_aktar(yol)

    def harita_aktar(self, yol):
        resim = yol.with_name(f"{yol.stem}-karolar.png")

        def f():
            if resim.exists() and not yol.exists():
                raise OSError(f"{resim.name} zaten var. Başka bir ad ver.")
            im, v = harita(self.b._replace(karo=self._karo_boyu()), resim.name)
            dosya.bayt_yaz(resim, P.png(im))
            dosya.bayt_yaz(yol, json.dumps(v, ensure_ascii=False).encode())
        if self._dene("Dışa aktarılamadı", f):
            self.bildir(f"✓ Aktarıldı: {yol.name} ve {resim.name}", yol)


class KaroAraci:
    """Tuvalin karo yarısı: pikselciz.Tuval bundan da türer."""

    def _hucre(self, p):
        p = self._sar(p)
        return p[0] // self.b.karo[0], p[1] // self.b.karo[1]

    def _karo_basla(self, p, sag, al):
        b, im = self.b, self.b.katmanlar[self.i].im
        if not b.karolar:
            self.mesaj.emit("Bu çizimde karo seti yok. Tuval menüsünden Karo seti'ni aç.")
            return
        x, y = self._hucre(p)
        if al:
            if self.icinde(self._sar(p)):
                w, h = b.karo
                a = im[y * h:(y + 1) * h, x * w:(x + 1) * w]
                self.karo_no = next((i for i, k in enumerate(b.karolar) if np.array_equal(k, a)), self.karo_no)
                self.karo_alindi.emit()
        elif not sag and self.karo_no is None:
            self.mesaj.emit("Önce Karo seti penceresinden bir karo seç.")
        elif self._boyanir():
            self.is_ = {"tur": "karo", "im": im.copy(), "son": (x, y), "karo": None if sag else b.karolar[self.karo_no]}
            self._karo_diz(p)

    def _karo_diz(self, p):
        s, (w, h) = self.is_, self.b.karo
        yeni = p[0] // w, p[1] // h
        for x, y in P.cizgi(s.get("ham", yeni), yeni):  # hızlı sürüklerken arada hücre atlanmasın
            koy(s["im"], w, h, *self._hucre((x * w, y * h)), s["karo"])
        s["ham"] = yeni
        self._tazele((0, 0, self.b.en, self.b.boy), {self.i: s["im"]})

    def _karo_izgarasi(self, c):
        """Karo sınırları; imlecin altında seçili karo soluk görünür. c: tuvalin köşesine taşınmış, fiziksel piksel."""
        b, n = self.b, self.n
        w, h = b.karo
        renk = QColor(VURGU)
        renk.setAlpha(110)
        c.setPen(QPen(renk, 1))
        if min(w, h) * n >= 6:
            for x in range(w, b.en, w):
                c.drawLine(x * n, 0, x * n, b.boy * n)
            for y in range(h, b.boy, h):
                c.drawLine(0, y * n, b.en * n, y * n)

    def _karo_onizle(self, c):
        (w, h), n = self.b.karo, self.n
        x, y = self._hucre(self.imlec)
        if not (0 <= x < self.b.en // w and 0 <= y < self.b.boy // h):
            return
        r = QRectF(x * w * n, y * h * n, w * n, h * n)
        if self.karo_no is not None and self.karo_no < len(self.b.karolar):
            a = self.b.karolar[self.karo_no]
            c.setOpacity(0.6)
            c.drawImage(r, QImage(a.data, w, h, w * 4, QImage.Format_RGBA8888), QRectF(0, 0, w, h))
            c.setOpacity(1)
        c.setPen(QPen(QColor(tema.VURGU), 2))
        c.drawRect(r)
