# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de renk çeşitleri: aynı karakterin kırmızı, mavi, yeşil hâlleri. Seçili renklerin tonu döner, koyuluğu ve aralarındaki fark kalır."""
import cv2
import numpy as np
from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QLabel, QToolButton, QVBoxLayout, QWidget

import dosya
import piksel as P
from katman import _dugmeler
from parcalar import VURGU
from pikselarac import lab, rgbler

CESITLER = {"kirmizi": ("Kırmızı", 32), "turuncu": ("Turuncu", 62), "sari": ("Sarı", 92), "yesil": ("Yeşil", 142), "turkuaz": ("Turkuaz", 200),
            "mavi": ("Mavi", 280), "mor": ("Mor", 315), "pembe": ("Pembe", 352), "gri": ("Gri", None)}  # Lab'daki ton açısı
RENKLI = 9        # doygunluğu bundan az olan gri sayılır
AILE_ARASI = 25   # tonları arasında bu kadar derece boşluk olan renkler ayrı ailedir
KUTU_COK = 72


# ---------- motor ----------

def _ton(r):
    """(n, 3) RGB -> koyuluk, doygunluk, ton açısı."""
    x = lab(r)
    return x[:, 0], np.hypot(x[:, 1], x[:, 2]), np.degrees(np.arctan2(x[:, 2], x[:, 1])) % 360


def _rgb(L, C, h):
    a = np.radians(h)
    x = np.stack([L, C * np.cos(a), C * np.sin(a)], 1).astype(np.float32)
    return np.clip(cv2.cvtColor(x.reshape(-1, 1, 3), cv2.COLOR_LAB2RGB).reshape(-1, 3), 0, 1) * 255, x


def renkleri_say(b):
    """Kilitli olmayan katmanların bütün karelerindeki dolu piksellerin renkleri (n, 3) ve sayıları; çok kullanılan önde."""
    L = [im[im[..., 3] > 0][:, :3] for im in {id(im): im for k in b.katmanlar if not k.kilit for im in P.tum(b, k)}.values()]
    r, n = np.unique(P._sayi(np.concatenate(L)) if L else np.zeros(0, np.int32), return_counts=True)
    r, n = r[np.argsort(-n, kind="stable")], np.sort(n)[::-1]
    return np.stack([r >> 16, r >> 8 & 255, r & 255], 1).astype(np.uint8), n


def aile(r, n):
    """En çok pikseli olan renk ailesinin sıraları: tonları birbirine yakın renkler. Hiç renk yoksa boş."""
    _, C, h = _ton(r) if len(r) else (0, np.zeros(0), 0)
    i = np.flatnonzero(C >= RENKLI)
    if not len(i):
        return i
    i = i[np.argsort(h[i], kind="stable")]
    bosluk = np.diff(h[i], append=h[i[0]] + 360) > AILE_ARASI  # her renkten sonra boşluk var mı
    if bosluk.any():
        i = np.roll(i, -int(np.flatnonzero(bosluk)[0]) - 1)  # ilk aile bir boşluktan sonra başlasın
        bosluk = np.diff(h[i]) % 360 > AILE_ARASI
        L = np.split(i, np.flatnonzero(bosluk) + 1)
    else:
        L = [i]
    return max(L, key=lambda x: n[x].sum())


def cevrilmis(r, agirlik, cesit):
    """Renklerin (n, 3) çeşitteki karşılığı. Ortadaki ton hedefe gelir, öbürleri aynı farkla izler."""
    L, C, h = _ton(r)
    hedef = CESITLER[cesit][1]
    if hedef is None:
        return np.rint(_rgb(L, C * 0, h)[0]).astype(np.uint8)
    a = np.radians(h)
    g = C * agirlik
    orta = np.degrees(np.arctan2((np.sin(a) * g).sum(), (np.cos(a) * g).sum()))
    h = h + hedef - orta
    s = np.zeros((len(r), 3))
    kalan = np.ones(len(r), bool)
    for k in np.linspace(1, 0, 21):  # ekranda olmayan renk, tonu kaymasın diye soluklaştırılır
        x, istenen = _rgb(L, C * k, h)
        oldu = kalan & (np.abs(lab(x) - istenen).max(1) < 2)
        s[oldu], kalan = x[oldu], kalan & ~oldu
    s[kalan] = x[kalan]
    return np.rint(s).astype(np.uint8)


def cesitle(b, r, agirlik, cesit):
    """r renklerinin yerine karşılıkları geçer: kilitli olmayan bütün katmanlarda, karelerde, palette ve karolarda."""
    if not len(r):
        return b
    y = cevrilmis(r, agirlik, cesit)
    eski = P._sayi(r)
    sira = np.argsort(eski)
    eski, y = eski[sira], y[sira]

    def f(a):
        x = P._sayi(a)
        i = np.minimum(np.searchsorted(eski, x), len(eski) - 1)
        m = (eski[i] == x) & (a[..., 3] > 0)
        a = a.copy()
        a[..., :3][m] = y[i[m]]
        return a
    es = {P.onalti(p): P.onalti(q) for p, q in zip(r[sira], y)}
    s = P._hepsine(b, f, b.en, b.boy, b.secim)
    return s._replace(katmanlar=tuple(o if o.kilit else k for k, o in zip(s.katmanlar, b.katmanlar)), karolar=tuple(P.dondur(f(k)) for k in b.karolar),
                      palet=tuple(dict.fromkeys(es.get(p, p) for p in b.palet)))


def yan_yana(resimler, bosluk=1):
    h, w = resimler[0].shape[:2]
    s = np.zeros((h, len(resimler) * (w + bosluk) - bosluk, 4), np.uint8)
    for i, im in enumerate(resimler):
        s[:, i * (w + bosluk):i * (w + bosluk) + w] = im
    return s


# ---------- pencere ----------

class _Renkler(QWidget):
    """Tıklanınca değişecek renklere giren ya da çıkan kutular."""
    degisti = pyqtSignal()
    KUTU, SUTUN = 26, 12

    def __init__(self, r, secili):
        super().__init__()
        self.r, self.secili = r[:KUTU_COK], secili  # secili: bütün renkler için bool dizi
        self.setFixedSize(self.SUTUN * self.KUTU, max(1, -(-len(self.r) // self.SUTUN)) * self.KUTU)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Değişecek renkler")
        self.setToolTip("Çerçeveli renkler değişir. Eklemek ya da çıkarmak için tıkla")

    def paintEvent(self, _):
        c = QPainter(self)
        for i, x in enumerate(self.r):
            k = QRectF(i % self.SUTUN * self.KUTU + 2, i // self.SUTUN * self.KUTU + 2, self.KUTU - 4, self.KUTU - 4)
            if self.secili[i]:
                c.fillRect(k, QColor(P.onalti(x)))
                c.setPen(QPen(QColor("#000000"), 1))
                c.drawRect(k.adjusted(2.5, 2.5, -2.5, -2.5))
                c.setPen(QPen(VURGU, 2))
                c.drawRect(k.adjusted(1, 1, -1, -1))
            else:
                c.fillRect(k.adjusted(4, 4, -4, -4), QColor(P.onalti(x)))

    def mousePressEvent(self, e):
        i = e.y() // self.KUTU * self.SUTUN + e.x() // self.KUTU
        if e.x() // self.KUTU < self.SUTUN and i < len(self.r):
            self.secili[i] = not self.secili[i]
            self.update()
            self.degisti.emit()


class CesitPenceresi(QDialog):
    RESIM = 104

    def __init__(self, ebeveyn, b, zemin):
        super().__init__(ebeveyn)
        self.setWindowTitle("Renk çeşitleri")
        self.b, self.zemin = b, zemin
        self.r, self.n = renkleri_say(b)
        secili = np.zeros(len(self.r), bool)
        if b.secim is not None:  # seçim varsa içindeki renkler
            a = P.birlestir(b)[b.secim]
            secili[np.isin(P._sayi(self.r), P._sayi(a[a[:, 3] > 0])) & (_ton(self.r)[1] >= RENKLI)] = True
        if not secili.any():
            secili[aile(self.r, self.n)] = True
        self.renkler = _Renkler(self.r, secili)
        self.renkler.degisti.connect(self._yaz)
        d = QVBoxLayout(self)
        d.addWidget(QLabel("Değişecek renkler"))
        d.addWidget(self.renkler)
        d.addSpacing(6)
        g = QGridLayout()
        self.dugmeler = {}
        for i, (k, (ad, _)) in enumerate(CESITLER.items()):
            q = self.dugmeler[k] = QToolButton(text=ad, checkable=True, objectName="anahtar")
            q.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            q.setIconSize(QSize(self.RESIM, self.RESIM))
            q.setMinimumWidth(self.RESIM + 16)
            q.setChecked(k in ("kirmizi", "yesil", "mavi"))
            q.toggled.connect(self._durum)
            g.addWidget(q, i // 5, i % 5)
        d.addLayout(g)
        self.nereye = QComboBox()
        self.nereye.addItem("Her biri ayrı PNG" + (", açık kare" if len(b.kareler) > 1 else ""), ".png")
        if len(b.kareler) > 1:
            self.nereye.addItem("Her biri ayrı GIF, hareketli", ".gif")
        self.nereye.addItem("Her biri ayrı çizim dosyası (.tpx)", ".tpx")
        self.nereye.addItem("Hepsi tek PNG'de, yan yana", "yan")
        self.nereye.addItem("Açık çizimi değiştir (tek çeşit seç)", "cizim")
        self.nereye.currentIndexChanged.connect(self._durum)
        f = QFormLayout()
        f.addRow("Nereye", self.nereye)
        d.addLayout(f)
        kutu = _dugmeler(self)
        self.tamam = next(q for q in kutu.buttons() if kutu.buttonRole(q) == QDialogButtonBox.AcceptRole)
        d.addWidget(kutu)
        self._yaz()

    def cesit(self, k, b=None):
        m = self.renkler.secili
        return cesitle(b or self.b, self.r[m], self.n[m], k)

    def secilen(self):
        return [k for k, q in self.dugmeler.items() if q.isChecked()]

    def _yaz(self):
        tek = self.b._replace(kareler=(100,), kare=0, etiketler=(), karolar=(), katmanlar=tuple(k._replace(imler=(None,), bag=()) for k in self.b.katmanlar))
        for k, q in self.dugmeler.items():
            a = np.ascontiguousarray(P.birlestir(self.cesit(k, tek)))
            im = QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888)
            p = QPixmap(self.RESIM, self.RESIM)
            p.fill(Qt.transparent)
            c = QPainter(p)
            o = self.RESIM / max(im.width(), im.height())
            o = int(o) if o >= 1 else o
            c.setRenderHint(QPainter.SmoothPixmapTransform, o < 1)
            r = QRectF(round((self.RESIM - im.width() * o) / 2), round((self.RESIM - im.height() * o) / 2), im.width() * o, im.height() * o)
            c.fillRect(r, self.zemin)
            c.drawImage(r, im, QRectF(im.rect()))
            c.end()
            q.setIcon(QIcon(p))
        self._durum()

    def _durum(self, *_):
        n = len(self.secilen())
        self.tamam.setEnabled(bool(self.renkler.secili.any()) and (n == 1 if self.nereye.currentData() == "cizim" else n > 0))


class Cesitler:
    """Pencerenin renk çeşitleri yarısı: PikselPenceresi bundan da türer."""

    def cesit_sor(self):
        self.dur()
        r, _ = renkleri_say(self.b)
        if not len(r):
            self.statusBar().showMessage("Çizim boş ya da bütün katmanlar kilitli, değişecek renk yok.", 6000)
            return
        d = CesitPenceresi(self, self.b, self.s.zemin)
        if d.exec_() != QDialog.Accepted:
            return
        tur, L = d.nereye.currentData(), d.secilen()
        if tur == "cizim":
            self.adim(d.cesit(L[0]))
            self._renkleri_cek()
            return
        uzanti = ".png" if tur == "yan" else tur
        yol = self._hedef_sor("Renk çeşitlerini kaydet", uzanti, {".png": "PNG (*.png)", ".gif": "GIF (*.gif)", ".tpx": "Piksel çizimi (*.tpx)"}[uzanti])
        if yol:
            self.cesit_aktar(yol, {k: d.cesit(k) for k in L}, tur)

    def cesit_aktar(self, yol, belgeler, tur):
        """belgeler: {çeşit: belge}. Ayrı dosyalarda ada çeşidin adı eklenir; var olanın üstüne yazılmaz."""
        L = [yol] if tur == "yan" else [yol.with_name(f"{yol.stem}-{k}{tur}") for k in belgeler]

        def f():
            var = next((y for y in L if y.exists()), None) if tur != "yan" else None
            if var:
                raise OSError(f"{var.name} zaten var. Başka bir ad ver.")
            if tur == "yan":
                dosya.bayt_yaz(yol, P.png(yan_yana([P.birlestir(b) for b in belgeler.values()])))
                return
            for y, b in zip(L, belgeler.values()):
                dosya.bayt_yaz(y, P.yaz(b._replace(secim=None)) if tur == ".tpx" else P.gif(b)[0] if tur == ".gif" else P.png(P.birlestir(b)))
        if self._dene("Kaydedilemedi", f):
            self.bildir(f"✓ Kaydedildi: {L[0].name}" + (f" ve {len(L) - 1} dosya daha" if len(L) > 1 else ""), L[0])
