# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de hazır hareketler: tek kareden zıplama, sallanma ve yanıp sönme kareleri. Pikseller karışmaz, yalnız yer değiştirir."""
import cv2
import numpy as np
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout

import piksel as P
from katman import _dugmeler
from pikselfoto import _Resim

HAREKETLER = {"zipla": ("Zıplama", 8, 80), "salla": ("Sallanma", 8, 120), "yanip": ("Yanıp sönme", 2, 250)}  # ad, kare sayısı, karenin süresi (ms)
# zıplamanın anları: çömel, uzayarak kalk, tepede dur, in, yere çarp
AN = np.arange(9) / 8
YUKSEK = np.array([0, 0, 0.6, 0.92, 1, 0.92, 0.6, 0, 0])
BOYU = np.array([1, 0.82, 1.12, 1.04, 1, 1.04, 1.12, 0.84, 1])


# ---------- motor ----------

def oynayanlar(b, yalniz=None):
    """Hareket edecek katmanların sıraları: gizli, kilitli ve düz zemin olanlar yerinde kalır. yalniz: tek katmanın sırası."""
    return [i for i, k in enumerate(b.katmanlar) if (yalniz is None or i == yalniz) and P.gorunur(b, k) and not k.kilit and not P.duz_zemin(k)]


def alan(b, katlar):
    """Oynayan piksellerin kutusu; seçim varsa yalnız içindekiler. Yoksa None."""
    m = np.zeros((b.boy, b.en), bool)
    for i in katlar:
        m |= b.katmanlar[i].im[..., 3] > 0
    return P.kutusu(P.sinirla(m, b.secim))


def _an(im, kutu, tur, t, guc):
    """im'in t anındaki (0 ile 1 arası) hâli. Ayağın yeri, kutunun alt ortası, sabittir."""
    if t == 0:
        return im
    s = np.zeros_like(im)
    x0, y0, x1, y1 = kutu
    w, h = x1 - x0, y1 - y0
    p = im[y0:y1, x0:x1]
    if tur == "yanip":
        return s
    if tur == "salla":  # dipten tepeye artan yatay kayma
        for y in range(h):
            kay = round(guc * np.sin(2 * np.pi * t) * ((h - 1 - y) / max(1, h - 1)) ** 1.5)
            _koy(s, p[y:y + 1], x0 + kay, y0 + y)
        return s
    k = float(np.interp(t, AN, BOYU))
    h2 = max(1, round(h * k))
    w2 = max(1, w + 2 * round((w / k - w) / 2))  # iki yandan eşit: ortası yarım piksel oynamasın
    q = p if (w2, h2) == (w, h) else cv2.resize(np.ascontiguousarray(p), (w2, h2), interpolation=cv2.INTER_NEAREST_EXACT)
    _koy(s, q, x0 + (w - q.shape[1]) // 2, y1 - h2 - round(guc * float(np.interp(t, AN, YUKSEK))))
    return s


def _koy(s, p, x, y):
    """p'yi s'nin (x, y) yerine koyar; taşan kesilir."""
    h, w = p.shape[:2]
    a, b, c, d = max(x, 0), max(y, 0), min(x + w, s.shape[1]), min(y + h, s.shape[0])
    if a < c and b < d:
        s[b:d, a:c] = p[b - y:d - y, a - x:c - x]


def hareket(b, tur, guc, n, ms, yalniz=None):
    """Açık karenin arkasına n - 1 yeni kare: ilki açık karenin kendisidir. Hepsi hareketin adını taşıyan etikete girer."""
    katlar = oynayanlar(b, yalniz)
    kutu = alan(b, katlar)
    if not kutu:
        raise ValueError("Bu karede oynatılacak piksel yok. Gizli, kilitli ve zemin katmanları oynamaz.")
    j = b.kare
    P._sigar(b, n - 1, (n - 1) * len(katlar) * b.en * b.boy * 4)
    y = b
    for _ in range(n - 1):
        y = P.kare_ekle(y, j, j)
    y = P.kareye(y, j)
    for i in katlar:
        im = b.katmanlar[i].im
        parca = im if b.secim is None else np.where(b.secim[..., None], im, 0).astype(np.uint8)
        L = list(y.katmanlar[i].imler)
        for t in range(1, n):
            # yanıp sönmede kareler sırayla dolu ve boş
            a = _an(parca, kutu, tur, t % 2 if tur == "yanip" else t / n, guc)
            if b.secim is not None:
                a = np.where(a[..., 3:] > 0, a, np.where(b.secim[..., None], 0, im)).astype(np.uint8)
            L[j + t] = im if np.array_equal(a, im) else P.dondur(a)
        y = y.kat(i, imler=tuple(L))
    kareler = tuple(ms if j <= t < j + n else x for t, x in enumerate(y.kareler))
    return y._replace(kareler=kareler, etiketler=(*y.etiketler, P.Etiket(HAREKETLER[tur][0], j, j + n - 1)))


# ---------- pencere ----------

class HareketPenceresi(QDialog):
    def __init__(self, ebeveyn, b, i, zemin):
        super().__init__(ebeveyn)
        self.setWindowTitle("Hazır hareketler")
        # önizleme yalnız açık kareden: çok kareli çizimde de hızlı
        self.b, self.i, self.v, self.sira = b._replace(kareler=(100,), kare=0, etiketler=(), katmanlar=tuple(k._replace(imler=(None,), bag=()) for k in b.katmanlar)), i, [], 0
        self.resim = _Resim(zemin)
        self.resim.setAttribute(Qt.WA_TransparentForMouseEvents)  # basılı tutunca gösterilecek özgün resim yok
        self.tur, self.guc, self.n, self.ms, self.yalniz = QComboBox(), QSpinBox(), QSpinBox(), QSpinBox(), QCheckBox("Yalnız seçili katman oynasın")
        for k, (ad, *_) in HAREKETLER.items():
            self.tur.addItem(ad, k)
        self.guc.setRange(1, 256)
        self.guc.setSuffix(" piksel")
        self.n.setRange(2, 24)
        self.ms.setRange(20, 2000)
        self.ms.setSingleStep(10)
        self.ms.setSuffix(" ms")
        self.guc_ad, self.bilgi = QLabel(), QLabel(objectName="ipucu")
        self.bilgi.setWordWrap(True)
        self.bilgi.setMinimumHeight(48)
        f = QFormLayout()
        f.addRow("Hareket", self.tur)
        f.addRow(self.guc_ad, self.guc)
        f.addRow("Kare sayısı", self.n)
        f.addRow("Kare süresi", self.ms)
        f.addRow("", self.yalniz)
        sag = QVBoxLayout()
        sag.addLayout(f)
        sag.addWidget(self.bilgi)
        sag.addStretch(1)
        kutu = _dugmeler(self)
        self.tamam = next(q for q in kutu.buttons() if kutu.buttonRole(q) == kutu.AcceptRole)
        sag.addWidget(kutu)
        d = QHBoxLayout(self)
        d.addWidget(self.resim, 1)
        d.addLayout(sag)
        self.saat = QTimer(self, timeout=self._sonraki)
        self.tur.currentIndexChanged.connect(self._tur)
        for k in (self.guc, self.n, self.ms):
            k.valueChanged.connect(self._yaz)
        self.yalniz.toggled.connect(self._yaz)
        self.finished.connect(self.saat.stop)
        self._tur()

    def deger(self):
        return {"tur": self.tur.currentData(), "guc": self.guc.value(), "n": self.n.value(), "ms": self.ms.value(), "yalniz": self.i if self.yalniz.isChecked() else None}

    def _kutu(self):
        return alan(self.b, oynayanlar(self.b, self.deger()["yalniz"]))

    def _tur(self, *_):
        """Hareket değişince çizime uygun başlangıç değerleri."""
        tur, k = self.tur.currentData(), self._kutu()
        h = k[3] - k[1] if k else 1
        guc = max(1, round(h * 0.4)) if tur == "zipla" else max(1, round(h * 0.12))
        if tur == "zipla" and k and k[1] >= 2:
            guc = min(guc, max(1, k[1] - round(h * 0.12)))
        for q, v in ((self.guc, guc), (self.n, HAREKETLER[tur][1]), (self.ms, HAREKETLER[tur][2])):
            q.blockSignals(True)
            q.setValue(v)
            q.blockSignals(False)
        self.guc_ad.setText("Yükseklik" if tur == "zipla" else "Genişlik")
        self.guc.setEnabled(tur != "yanip")
        self._yaz()

    def _yaz(self, *_):
        try:
            b = hareket(self.b, **self.deger())
        except ValueError as e:
            self.v, m = [P.birlestir(self.b)], str(e)
            self.tamam.setEnabled(False)
        else:
            self.v = [np.ascontiguousarray(P.birlestir(P.kareye(b, j))) for j in range(len(b.kareler))]
            self.tamam.setEnabled(True)
            k, m = self._kutu(), "Seçili pikseller oynar." if self.b.secim is not None else "Kareler açık karenin arkasına eklenir."
            if self.tur.currentData() == "zipla" and self.guc.value() > k[1]:
                m = f"Üstte {k[1]} piksel yer var, tepesi kesilir. Yüksekliği azalt ya da Tuval boyu ile yer aç."
        self.bilgi.setText(m)
        self.sira = -1
        self._sonraki()
        self.saat.start(self.ms.value())

    def _sonraki(self):
        self.sira = (self.sira + 1) % len(self.v)
        self.resim.yaz(self.v[self.sira])


class Hazirlar:
    """Pencerenin hazır hareket yarısı: PikselPenceresi bundan da türer."""

    def hareket_sor(self):
        self.dur()
        self.s.bitir()
        d = HareketPenceresi(self, self.b, self.s.i, self.s.zemin)
        if d.exec_() == QDialog.Accepted:
            self.hareket_ekle(**d.deger())

    def hareket_ekle(self, **d):
        eski = self.b
        self._kare_isi(lambda b: hareket(b, **d), lambda b: (b.kare, b.kare + d["n"] - 1))
        if self.b is not eski:
            self.statusBar().showMessage(f"{d['n']} karelik hareket hazır. Enter oynatır.", 6000)
