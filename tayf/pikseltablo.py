# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'de sprite tablosu: kareleri tek resme dizer, yerlerini JSON'a yazar; tabloyu yeniden karelere ayırır.

JSON, oyun motorlarının ortak okuduğu "frames" ve "meta" düzenindedir."""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPen
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QLabel, QSpinBox, QWidget

import dosya
import piksel as P
import tema
from katman import _dugmeler
from parcalar import VURGU

TABLO_COK = 16384  # tablonun bir kenarı
DIZILIS = (("Kareye yakın", "kare"), ("Tek sıra", "sira"), ("Tek sütun", "sutun"), ("Her etiket ayrı satırda", "etiket"))
YON = {"ileri": "forward", "geri": "reverse", "gidipgel": "pingpong"}


# ---------- motor ----------

def yerler(b, kareler, dizilis):
    """Her karenin tablodaki (sütun, satır) yeri."""
    n = len(kareler)
    if dizilis == "etiket":
        satirlar, kalan = [], list(kareler)
        for e in b.etiketler:
            L = [j for j in kalan if e.ilk <= j <= e.son]  # iç içe etiketlerde kare ilkinin satırında kalır
            if L:
                satirlar.append(L)
                kalan = [j for j in kalan if j not in L]
        if kalan:
            satirlar.append(kalan)
        yer = {j: (x, y) for y, L in enumerate(satirlar) for x, j in enumerate(L)}
        return [yer[j] for j in kareler]
    sutun = {"sira": n, "sutun": 1}.get(dizilis) or max(1, round(np.sqrt(n * b.boy / b.en)))
    return [(i % sutun, i // sutun) for i in range(n)]


def olcu(b, L, bosluk, kat):
    """Tablonun (en, boy) pikseli."""
    return tuple((max(k[i] for k in L) * (u + bosluk) + u) * kat for i, u in ((0, b.en), (1, b.boy)))


def tablo(b, ad, etiket=None, dizilis="kare", bosluk=0, kat=1):
    """(resim, JSON sözlüğü). ad: resmin dosya adı."""
    kareler = list(range(etiket.ilk, etiket.son + 1)) if etiket else list(range(len(b.kareler)))
    L = yerler(b, kareler, dizilis)
    en, boy = olcu(b, L, bosluk, kat)
    if max(en, boy) > TABLO_COK:
        raise ValueError(f"Tablo {en} x {boy} piksel oluyor; bir kenarı en çok {TABLO_COK} olabilir. Başka bir diziliş ya da küçük bir boy seç.")
    a, bilgi = np.zeros((boy // kat, en // kat, 4), np.uint8), []
    for j, (x, y) in zip(kareler, L):
        x, y = x * (b.en + bosluk), y * (b.boy + bosluk)
        a[y:y + b.boy, x:x + b.en] = P.birlestir(P.kareye(b, j))
        w, h = b.en * kat, b.boy * kat
        bilgi.append({"filename": f"{Path(ad).stem}-{len(bilgi) + 1:03d}", "frame": {"x": x * kat, "y": y * kat, "w": w, "h": h}, "rotated": False, "trimmed": False,
                      "spriteSourceSize": {"x": 0, "y": 0, "w": w, "h": h}, "sourceSize": {"w": w, "h": h}, "duration": b.kareler[j]})
    ilk = kareler[0]
    etiketler = [{"name": e.ad, "from": max(e.ilk, ilk) - ilk, "to": min(e.son, kareler[-1]) - ilk, "direction": YON[e.yon]}
                 for e in b.etiketler if e.ilk <= kareler[-1] and e.son >= ilk]
    return a, {"frames": bilgi, "meta": {"app": "Tayf", "image": ad, "format": "RGBA8888", "size": {"w": en, "h": boy}, "scale": str(kat), "frameTags": etiketler}}


def tablo_resmi(yol):
    """Tablonun kendisi tuvalden büyük olabilir."""
    with Image.open(yol) as im:
        if max(im.size) > TABLO_COK or im.size[0] * im.size[1] * 4 > P.BELLEK_COK:
            raise ValueError(f"Bu resim çok büyük. Tablonun bir kenarı en çok {TABLO_COK} piksel olabilir.")
        return np.array(im.convert("RGBA"))


def _denetle(en, boy, n):
    P._boyu_denetle(en, boy)
    if not n:
        raise ValueError("Bu tabloda kare bulunamadı.")
    if n > P.KARE_COK or n * en * boy * 4 > P.BELLEK_COK:
        raise ValueError(f"Bu tablodan {n} kare çıkıyor. En çok {P.KARE_COK} kare açılır; kareler büyükse daha az.")


def jsondan(im, metin):
    """Tablo resmi ve JSON metni -> (kareler, süreler, etiketler)."""
    try:
        v = json.loads(metin)
        L = v["frames"]
        L = list(L.values()) if isinstance(L, dict) else list(L)
        if not L:
            raise ValueError("Bu tabloda kare bulunamadı.")
        boylar = [k.get("sourceSize") or k["frame"] for k in L]
        en, boy = max(int(k["w"]) for k in boylar), max(int(k["h"]) for k in boylar)
        _denetle(en, boy, len(L))
        kareler, sureler = [], []
        for k in L:
            f, o = k["frame"], k.get("spriteSourceSize") or {}
            x, y, w, h = (int(f[q]) for q in "xywh")
            if k.get("rotated"):  # sıkıştırılmış tabloda saat yönünde yatırılmış
                w, h = h, w
            if min(x, y) < 0 or w < 1 or h < 1 or y + h > im.shape[0] or x + w > im.shape[1]:
                raise ValueError("JSON bu resme ait değil: kareler resmin dışına taşıyor.")
            p = im[y:y + h, x:x + w]
            p = np.rot90(p) if k.get("rotated") else p
            ox, oy = max(int(o.get("x", 0)), 0), max(int(o.get("y", 0)), 0)
            a = np.zeros((boy, en, 4), np.uint8)
            hedef = a[oy:oy + p.shape[0], ox:ox + p.shape[1]]
            hedef[:] = p[:hedef.shape[0], :hedef.shape[1]]
            kareler.append(P.dondur(a))
            sureler.append(min(max(int(k.get("duration") or 100), 10), 60000))
        ters = {q: k for k, q in YON.items()}
        etiketler = tuple(P.Etiket(str(e["name"])[:60], int(e["from"]), int(e["to"]), ters.get(e.get("direction"), "ileri"))
                          for e in (v.get("meta") or {}).get("frameTags") or () if 0 <= int(e["from"]) <= int(e["to"]) < len(kareler))
        return kareler, sureler, etiketler
    except (KeyError, TypeError, AttributeError, OverflowError, json.JSONDecodeError) as e:
        raise ValueError("Yanındaki JSON bir sprite tablosunu anlatmıyor.") from e


def hucreler(boyut, en, boy, x=0, y=0, bosluk=0):
    """Resme tam sığan karelerin sol üst köşeleri, satır satır. boyut: (en, boy)."""
    return [(i, j) for j in range(y, boyut[1] - boy + 1, boy + bosluk) for i in range(x, boyut[0] - en + 1, en + bosluk)]


def bol(im, en, boy, x=0, y=0, bosluk=0, bos_at=True):
    """Tabloyu eşit karelere böler."""
    L = hucreler(im.shape[1::-1], en, boy, x, y, bosluk)
    if bos_at:
        L = [(i, j) for i, j in L if im[j:j + boy, i:i + en, 3].any()]
    _denetle(en, boy, len(L))
    return [P.dondur(im[j:j + boy, i:i + en].copy()) for i, j in L]


def tahmin(en, boy):
    """Karenin olası boyu."""
    k = math.gcd(en, boy)
    if k == max(en, boy):
        k = next((k for k in (64, 48, 32, 24, 16, 8) if en % k == 0 and en > k), 0)
    k = k if 8 <= k <= P.EN_COK else 0
    return (k, k) if k else (min(en, P.EN_COK), min(boy, P.EN_COK))


# ---------- pencereler ----------

class TabloPenceresi(QDialog):
    """Kareleri tabloya dizme ayarları."""

    def __init__(self, ebeveyn, b, kat=1, etiket=None):
        super().__init__(ebeveyn)
        self.setWindowTitle("Sprite tablosu olarak dışa aktar")
        self.b = b
        f = QFormLayout(self)
        self.bolum, self.dizilis, self.kat, self.bosluk, self.json, self.olcu = QComboBox(), QComboBox(), QComboBox(), QSpinBox(), QCheckBox("Yanına JSON yaz"), QLabel(objectName="ipucu")
        self.bolum.addItem(f"Bütün kareler ({len(b.kareler)})")
        for e in b.etiketler:
            self.bolum.addItem(f"{e.ad} ({e.son - e.ilk + 1})", e)
            if e == etiket:
                self.bolum.setCurrentIndex(self.bolum.count() - 1)
        for ad, k in DIZILIS:
            if k != "etiket" or b.etiketler:
                self.dizilis.addItem(ad, k)
        for k in (1, 2, 3, 4, 8):
            self.kat.addItem(f"{k} kat" if k > 1 else "Gerçek boy", k)
        self.kat.setCurrentIndex(max(0, self.kat.findData(kat)))
        self.bosluk.setRange(0, 64)
        self.bosluk.setSuffix(" piksel")
        self.bosluk.setToolTip("Bazı motorlarda komşu karenin kenarı görünür; 1 ya da 2 piksel boşluk bunu önler")
        self.json.setChecked(True)
        self.json.setToolTip("Karelerin yerini, süresini ve etiketleri yazar; oyun motoru kareleri bundan bulur")
        if b.etiketler:
            f.addRow("Kareler", self.bolum)
        f.addRow("Diziliş", self.dizilis)
        f.addRow("Karelerin arası", self.bosluk)
        f.addRow("Boy", self.kat)
        f.addRow("", self.json)
        f.addRow("", self.olcu)
        f.addRow(_dugmeler(self))
        for k in (self.bolum, self.dizilis, self.kat):
            k.currentIndexChanged.connect(self._yaz)
        self.bosluk.valueChanged.connect(self._yaz)
        self._yaz()

    def deger(self):
        return {"etiket": self.bolum.currentData(), "dizilis": self.dizilis.currentData(), "bosluk": self.bosluk.value(), "kat": self.kat.currentData()}

    def _yaz(self, *_):
        d = self.deger()
        e = d["etiket"]
        L = yerler(self.b, range(e.ilk, e.son + 1) if e else range(len(self.b.kareler)), d["dizilis"])
        self.olcu.setText("Tablo: %d x %d piksel" % olcu(self.b, L, d["bosluk"], d["kat"]))


class _Tablo(QWidget):
    """Tablonun üstünde kare çizgileri; alınmayacak hücreler karanlık."""

    def __init__(self, im):
        super().__init__()
        self.a = im = np.ascontiguousarray(im)
        self.im = QImage(im.data, im.shape[1], im.shape[0], im.shape[1] * 4, QImage.Format_RGBA8888)
        self.kareler = []
        self.setMinimumSize(460, 300)

    def yaz(self, kareler):
        self.kareler = kareler
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.GIRDI))
        W, H = self.im.width(), self.im.height()
        o = min((self.width() - 12) / W, (self.height() - 12) / H)
        o = int(o) if o >= 1 else o
        c.translate((self.width() - W * o) / 2, (self.height() - H * o) / 2)
        c.setRenderHint(QPainter.SmoothPixmapTransform, o < 1)
        c.fillRect(QRectF(0, 0, W * o, H * o), QColor("#4a4a4a"))
        c.drawImage(QRectF(0, 0, W * o, H * o), self.im, QRectF(0, 0, W, H))
        for x, y, w, h, alinir in self.kareler:
            r = QRectF(x * o, y * o, w * o, h * o)
            if not alinir:
                c.fillRect(r, QColor(0, 0, 0, 130))
        c.setPen(QPen(VURGU, 1))
        for x, y, w, h, alinir in self.kareler:
            if alinir:
                c.drawRect(QRectF(x * o, y * o, w * o, h * o))


class BolPenceresi(QDialog):
    """JSON'u olmayan tablonun karelerini sorar."""

    def __init__(self, ebeveyn, im):
        super().__init__(ebeveyn)
        self.setWindowTitle("Sprite tablosunu karelere ayır")
        self.im = im
        H, W = im.shape[:2]
        f = QFormLayout(self)
        self.resim = _Tablo(im)
        f.addRow(self.resim)
        self.en, self.boy, self.x, self.y, self.bosluk = (QSpinBox() for _ in range(5))
        for k, ad, ilk, son, v in ((self.en, "Kare genişliği", 1, min(W, P.EN_COK), tahmin(W, H)[0]), (self.boy, "Kare yüksekliği", 1, min(H, P.EN_COK), tahmin(W, H)[1]),
                                   (self.x, "Soldan boşluk", 0, W - 1, 0), (self.y, "Üstten boşluk", 0, H - 1, 0), (self.bosluk, "Karelerin arası", 0, 256, 0)):
            k.setRange(ilk, son)
            k.setValue(v)
            k.setSuffix(" piksel")
            k.valueChanged.connect(self._yaz)
            f.addRow(ad, k)
        self.bos_at = QCheckBox("Boş kareleri alma")
        self.bos_at.setChecked(True)
        self.bos_at.toggled.connect(self._yaz)
        self.sayi = QLabel(objectName="ipucu")
        f.addRow("", self.bos_at)
        f.addRow("", self.sayi)
        f.addRow(_dugmeler(self))
        self._yaz()

    def deger(self):
        return self.en.value(), self.boy.value(), self.x.value(), self.y.value(), self.bosluk.value(), self.bos_at.isChecked()

    def _yaz(self, *_):
        en, boy, x, y, bosluk, bos_at = self.deger()
        L = hucreler(self.im.shape[1::-1], en, boy, x, y, bosluk)
        if len(L) > 5000:  # çok küçük karede çizgiler zaten seçilmez
            self.resim.yaz([])
            self.sayi.setText(f"{len(L)} kare: çok fazla, kareyi büyüt")
            return
        L = [(i, j, en, boy, not bos_at or bool(self.im[j:j + boy, i:i + en, 3].any())) for i, j in L]
        self.resim.yaz(L)
        self.sayi.setText(f"{sum(k[4] for k in L)} kare alınacak")


class Tablolar:
    """Pencerenin sprite tablosu yarısı: PikselPenceresi bundan da türer."""

    def tablo_sor(self):
        self.dur()
        d = TabloPenceresi(self, self.b, 1, self.aralik.currentData())
        if d.exec_() == QDialog.Accepted:
            yol = self._hedef_sor("Sprite tablosu olarak dışa aktar", ".png", "PNG (*.png)")
            if yol:
                self.tablo_aktar(yol, d.json.isChecked(), **d.deger())

    def tablo_aktar(self, yol, json_=True, **d):
        yan = yol.with_suffix(".json")

        def f():
            if json_ and yan.exists() and not yol.exists():
                raise OSError(f"{yan.name} zaten var. Başka bir ad ver.")
            im, v = tablo(self.b, yol.name, **d)
            dosya.bayt_yaz(yol, P.png(im, d.get("kat", 1)))
            if json_:
                dosya.bayt_yaz(yan, json.dumps(v, ensure_ascii=False, indent=1).encode())
        if self._dene("Dışa aktarılamadı", f):
            self.bildir(f"✓ Aktarıldı: {yol.name}" + (f" ve {yan.name}" if json_ else ""), yol)

    def tablo_ac_sor(self):
        yol = QFileDialog.getOpenFileName(self, "Sprite tablosu aç", self.klasor or "", "Tablo resmi ya da JSON (*.png *.webp *.gif *.bmp *.json)")[0]
        if yol:
            self.tablo_ac(yol)

    def tablo_ac(self, yol):
        """Yanında aynı adlı JSON varsa kareler ondan okunur, yoksa boyları sorulur."""
        yol, L = Path(yol), []

        def f():
            yan = yol.with_suffix(".json")
            metin = yan.read_bytes()[:50_000_000].decode("utf-8-sig") if yan.exists() else None
            resim = yol
            if yol.suffix.lower() == ".json":
                resim = next((yol.with_suffix(u) for u in (".png", ".webp", ".gif", ".bmp") if yol.with_suffix(u).exists()), None)
                if not resim:
                    raise ValueError(f"{yol.stem}.png bulunamadı. Resim, JSON ile aynı klasörde ve aynı adda olmalı.")
            im = tablo_resmi(resim)
            L.append((im, resim, jsondan(im, metin) if metin else None))
        if not self._dene("Açılamadı", f):
            return
        im, resim, sonuc = L[0]
        if not sonuc:
            d = BolPenceresi(self, im)
            if d.exec_() != QDialog.Accepted:
                return
            if not self._dene("Açılamadı", lambda: L.append(bol(im, *d.deger()))):
                return
            sonuc = L[1], [100] * len(L[1]), ()
        if self.birakilabilir():
            kareler, sureler, etiketler = sonuc
            palet = P.resimden_palet(np.concatenate(kareler[::max(1, len(kareler) // 16)])) or P.PALETLER["Tayf 32"]
            self._baslat(P.kareli(kareler, sureler, resim.stem[:60], palet)._replace(etiketler=etiketler), resim.name)
            self.klasor = str(resim.parent)
