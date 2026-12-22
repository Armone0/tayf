# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Katman Stüdyosu: katmanlar, fırça, silgi, leke silme, klon damga ve yazı (ayrı pencere)."""
import io
import json
import math
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QBuffer, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QIcon, QImage, QImageReader, QKeySequence, QPainter, QPainterPath, QPen, QPixmap,
                         QPolygonF, QRadialGradient, QTransform)
from PyQt5.QtWidgets import (
    QActionGroup, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QFileDialog,
    QFontComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QToolBar, QVBoxLayout, QWidget)

import arkaplan
import dosya
import islem
import tema
from parcalar import VURGU, AnaPencere, Kaydirici

BICIM = QImage.Format_ARGB32_Premultiplied
KARISIM = {
    "Normal": QPainter.CompositionMode_SourceOver, "Çarp (koyulaştır)": QPainter.CompositionMode_Multiply,
    "Ekran (aç)": QPainter.CompositionMode_Screen, "Kaplama": QPainter.CompositionMode_Overlay,
    "Yumuşak ışık": QPainter.CompositionMode_SoftLight, "Sert ışık": QPainter.CompositionMode_HardLight,
    "Koyu olan": QPainter.CompositionMode_Darken, "Açık olan": QPainter.CompositionMode_Lighten,
    "Renk soldurma": QPainter.CompositionMode_ColorDodge, "Fark": QPainter.CompositionMode_Difference}
TUVALLER = {"Instagram kare (1080 x 1080)": (1080, 1080), "Instagram dikey (1080 x 1350)": (1080, 1350),
            "Hikâye (1080 x 1920)": (1080, 1920), "YouTube kapak (1280 x 720)": (1280, 720),
            "A4 baskı (2480 x 3508)": (2480, 3508)}
SECIMLER = ("dikdortgen", "elips", "kement", "degnek")
ARACLAR = [("tasi", "Taşı", "V"), ("dikdortgen", "Dikdörtgen seçim", "M"), ("elips", "Elips seçim", "O"),
           ("kement", "Kement", "L"), ("degnek", "Sihirli değnek", "W"),
           ("firca", "Fırça", "B"), ("silgi", "Silgi", "E"), ("leke", "Leke silme", "J"),
           ("klon", "Klon damga", "S"), ("yazi", "Yazı", "T"), ("sekil", "Şekil", "U"), ("damlalik", "Damlalık", "I")]
IPUCU = {
    "tasi": "Sürükle: taşı · Köşe: boyutlandır · Üstteki yuvarlak: döndür (Shift: 15° adım)",
    "dikdortgen": "Sürükleyerek seç · Shift: ekle · Alt: çıkar · Boşa tıkla: seçimi kaldır",
    "elips": "Sürükleyerek seç · Shift: ekle · Alt: çıkar · Boşa tıkla: seçimi kaldır",
    "kement": "Nesnenin çevresini çiz, bırakınca kapanır · Shift: ekle · Alt: çıkar",
    "degnek": "Bir renge tıkla, benzerleri seçilsin · Shift: ekle · Alt: çıkar · Az ya da çok seçerse Tolerans'ı değiştir",
    "firca": "Seçili katmana boyar. Fotoğrafı bozmamak için önce yeni boş katman ekle.",
    "silgi": "Seçili katmanı saydamlaştırır.",
    "leke": "Lekenin üstünü boya, bırakınca çevresindeki dokuyla kapanır.",
    "klon": "Alt + tıkla: kaynağı seç. Sonra boya.",
    "yazi": "Yazı eklemek için tıkla. Var olan yazıyı değiştirmek için üstüne tıkla.",
    "sekil": "Sürükleyerek çiz; her şekil ayrı katman olur · Shift: kare, daire ya da 45° adım · Rengi fırça renginden alır",
    "damlalik": "Fırça rengini fotoğraftan almak için tıkla."}
SEKILLER = {"Ok": "ok", "Çizgi": "cizgi", "Dikdörtgen": "dikdortgen", "Elips": "elips"}
BELLEK = 1_500_000_000  # geri alma geçmişindeki görüntüler için üst sınır


# ---------- görüntü yardımcıları ----------

def qimage(rgb):
    """RGB uint8/uint16 dizi -> katman görüntüsü."""
    if rgb.dtype == np.uint16:
        rgb = (rgb >> 8).astype(np.uint8)
    b = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGRA)
    return QImage(b.data, b.shape[1], b.shape[0], b.shape[1] * 4, BICIM).copy()


class _Bellek:
    """Diziye temel olur: dizi yaşadıkça görüntünün belleği serbest bırakılmaz."""

    def __init__(self, im):
        self.im = im
        self.__array_interface__ = {"data": (int(im.bits()), False), "typestr": "|u1", "version": 3,
                                    "shape": (im.height(), im.bytesPerLine()) if im.depth() == 8 else
                                    (im.height(), im.bytesPerLine() // 4, 4)}


def dizi(im):
    """Görüntünün belleğine yazılabilir görünüm: BGRA ya da maske için tek kanal (satır sonunda dolgu olabilir)."""
    return np.asarray(_Bellek(im))


def bos(w, h):
    im = QImage(w, h, BICIM)
    if im.isNull():
        raise MemoryError("Bu boyutta tuval için bellek yetmedi.")
    im.fill(Qt.transparent)
    return im


def resim_oku(yol):
    """Saydamlığı olan resimlerde saydamlığı korur."""
    if Path(yol).suffix.lower() in (".png", ".webp"):
        o = QImageReader(str(yol))
        im = o.read()
        if not im.isNull() and im.hasAlphaChannel():
            return im.convertToFormat(BICIM)
    return qimage(dosya.ac(yol)[0])


def degnek(im, x, y, tolerans, bitisik):
    """im içinde (x, y) noktasının rengine benzeyen alanın maskesi (0..255)."""
    a = dizi(im)[:, :im.width()]
    renk = a[y, x].astype(int)
    az, cok = np.clip(renk - tolerans, 0, 255), np.clip(renk + tolerans, 0, 255)
    if bitisik:
        h, w = a.shape[:2]
        m = np.zeros((h + 2, w + 2), np.uint8)
        # Saydamlığı farklı pikseller engel sayılır; yoksa saydam alan siyahla karışır.
        m[1:-1, 1:-1] = 255 - cv2.inRange(a[..., 3], int(az[3]), int(cok[3]))
        engel = m > 0
        cv2.floodFill(a[..., :3].copy(), m, (x, y), 0, (tolerans,) * 3, (tolerans,) * 3,
                      4 | cv2.FLOODFILL_FIXED_RANGE | cv2.FLOODFILL_MASK_ONLY | (200 << 8))
        m = np.where((m == 200) & ~engel, 255, 0).astype(np.uint8)[1:-1, 1:-1]
    else:
        m = cv2.inRange(a, az, cok)
    return cv2.GaussianBlur(m, (3, 3), 0)  # testere dişi olmasın


def carp(a, m):
    """BGRA (önceden çarpılmış) görüntüyü ya da tek kanallı maskeyi m ile çarpar."""
    return ((a.astype(np.uint16) * (m[..., None] if a.ndim == 3 else m) + 127) // 255).astype(np.uint8)


def maske_resmi(m):
    """0..255 dizi -> katman maskesi (0: gizli)."""
    im = QImage(m.shape[1], m.shape[0], QImage.Format_Alpha8)
    if im.isNull():
        raise MemoryError("Maske için bellek yetmedi.")
    dizi(im)[:, :m.shape[1]] = m
    return im


def sekil_ciz(c, tur, a, b, kalinlik, dolu, renk):
    r = QRectF(a, b).normalized()
    kapali = tur in ("dikdortgen", "elips")
    c.setPen(Qt.NoPen if dolu and kapali else QPen(renk, kalinlik, Qt.SolidLine, Qt.RoundCap, Qt.MiterJoin if kapali else Qt.RoundJoin))
    c.setBrush(renk if dolu and kapali else Qt.NoBrush)
    if tur == "dikdortgen":
        c.drawRect(r)
    elif tur == "elips":
        c.drawEllipse(r)
    elif tur == "cizgi":
        c.drawLine(a, b)
    else:
        d = b - a
        uz = math.hypot(d.x(), d.y()) or 1
        d /= uz
        bas, dik = min(kalinlik * 4, uz), QPointF(-d.y(), d.x())
        kok = b - d * bas
        c.drawLine(a, b - d * bas * 0.8)
        c.setPen(Qt.NoPen)
        c.setBrush(renk)
        c.drawPolygon(QPolygonF([b, kok + dik * bas * 0.45, kok - dik * bas * 0.45]))


def kutu(m):
    """Maskenin dolu kısmını saran dilimler; boşsa None."""
    y, x = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    return (slice(y[0], y[-1] + 1), slice(x[0], x[-1] + 1)) if len(y) else None


class Katman:
    """x, y: merkezin tuvaldeki yeri. im (resim) veya yazi (sözlük) dolu olur."""

    def __init__(self, ad, x, y, im=None, yazi=None):
        self.ad, self.x, self.y, self.im, self.yazi = ad, x, y, im, yazi
        self.gorunur, self.opaklik, self.karisim, self.olcek, self.aci = True, 1.0, "Normal", 1.0, 0.0
        self.maske = None  # im ile aynı boyda Alpha8 görüntü; 0 olan yer gizli
        self._kucuk = {}

    def kopya(self):
        k = Katman(self.ad, self.x, self.y, QImage(self.im) if self.im else None, dict(self.yazi) if self.yazi else None)
        k.gorunur, k.opaklik, k.karisim, k.olcek, k.aci = self.gorunur, self.opaklik, self.karisim, self.olcek, self.aci
        k.maske = QImage(self.maske) if self.maske else None
        k._kucuk = {n: v for n, v in self._kucuk.items() if n != "yazi"}
        return k

    def degisti(self):
        self._kucuk.clear()

    def _font(self):
        f = QFont(self.yazi["font"])
        f.setPixelSize(self.yazi["boy"])
        f.setBold(self.yazi["kalin"])
        f.setItalic(self.yazi["italik"])
        return f

    def boyut(self):
        if self.im:
            return self.im.width(), self.im.height()
        r, pay = QFontMetricsF(self._font()).boundingRect(QRectF(0, 0, 1e5, 1e5), Qt.AlignHCenter, self.yazi["metin"]), self._pay()
        return r.width() + self.yazi["boy"] * 0.4 + 2 * pay, r.height() + 2 * pay

    def _pay(self):
        """Yazının çevresinde kenar çizgisi ve gölge için bırakılan yer."""
        y = self.yazi
        return y.get("kenar", 0) + (y["boy"] * 0.2 if y.get("golge") else 0)

    def _yazi_resmi(self, s):
        """Kenarlı / gölgeli yazı, s ölçeğinde. Tek görüntü olduğu için opaklık ve karışım bütününe işler."""
        (w, h), y = self.boyut(), self.yazi
        s = min(s, math.sqrt(40e6 / (w * h)))
        eski = self._kucuk.get("yazi")
        if eski and eski[0] == s:
            return eski
        f = self._font()
        olcu, yol = QFontMetricsF(f), QPainterPath()
        yol.setFillRule(Qt.WindingFill)
        for i, satir in enumerate(y["metin"].split("\n")):
            yol.addText(w / 2 - olcu.horizontalAdvance(satir) / 2, self._pay() + olcu.ascent() + i * olcu.lineSpacing(), f, satir)
        im = bos(math.ceil(w * s), math.ceil(h * s))

        def ciz(kenar, ic, kay=0.0):
            c = QPainter(im)
            c.setRenderHint(QPainter.Antialiasing)
            c.scale(s, s)
            c.translate(kay, kay)
            if y.get("kenar"):
                c.strokePath(yol, QPen(QColor(kenar), 2 * y["kenar"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.fillPath(yol, QColor(ic))
            c.end()
        if y.get("golge"):
            ciz("#000000", "#000000", y["boy"] * 0.05)
            a = dizi(im)
            a[:] = cv2.GaussianBlur(a, (0, 0), max(0.3, y["boy"] * 0.04 * s)) * 0.75
        ciz(y.get("kenar_renk", "#000000"), y["renk"])
        self._kucuk["yazi"] = s, im
        return s, im

    def _maskeli(self, c, w, h, im, n):
        """Resmi maskesiyle çarpılmış olarak çizer. Ara yüzey hedef boyunda: boyarken tam boy kopya üretilmez."""
        ara = bos(c.device().width(), c.device().height())
        ara.setDevicePixelRatio(c.device().devicePixelRatioF())
        maske = self.maske
        if n:
            if -n not in self._kucuk:
                self._kucuk[-n] = maske.scaled(im.width(), im.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            maske = self._kucuk[-n]
            if maske.format() != QImage.Format_Alpha8:
                maske = self._kucuk[-n] = maske.convertToFormat(QImage.Format_Alpha8)
        d = QPainter(ara)
        d.setRenderHints(c.renderHints())
        d.setTransform(c.transform())
        d.drawImage(QRectF(0, 0, w, h), im)
        d.end()
        # Maske önce kendi yüzeyine: doğrudan çizilirse yarım kaplanan kenar pikselleri gizlenmeden kalır.
        m = bos(ara.width(), ara.height())
        m.setDevicePixelRatio(ara.devicePixelRatioF())
        d.begin(m)
        d.setRenderHints(c.renderHints())
        d.setTransform(c.transform())
        d.drawImage(QRectF(0, 0, w, h), maske)
        d.end()
        d.begin(ara)
        d.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        d.drawImage(QPointF(0, 0), m)
        d.end()
        c.resetTransform()
        c.drawImage(QPointF(0, 0), ara)

    def matris(self):
        w, h = self.boyut()
        return QTransform().translate(self.x, self.y).rotate(self.aci).scale(self.olcek, self.olcek).translate(-w / 2, -h / 2)

    def yerel(self, m):
        """Tuval maskesini bu katmanın kendi piksellerine taşır."""
        T, (w, h) = self.matris(), self.boyut()
        if T.isIdentity() and m.shape == (h, w):
            return m
        A = np.array([[T.m11(), T.m21(), T.dx() + (T.m11() + T.m21() - 1) / 2],
                      [T.m12(), T.m22(), T.dy() + (T.m12() + T.m22() - 1) / 2]])
        return cv2.warpAffine(m, A, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)

    def ciz(self, c, ekran_orani=1.0):
        """ekran_orani < 0.5 ise küçültülmüş kopyadan çizer: daha hızlı ve pürüzsüz."""
        w, h = self.boyut()
        c.save()
        c.setTransform(self.matris(), True)
        c.setOpacity(self.opaklik)
        c.setCompositionMode(KARISIM[self.karisim])
        if self.im:
            n, im = int(math.log2(max(1, 1 / max(ekran_orani * self.olcek, 1e-3)))), self.im
            if n:
                if n not in self._kucuk:
                    self._kucuk[n] = im.scaled(max(1, w >> n), max(1, h >> n), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                im = self._kucuk[n]
            if self.maske:
                self._maskeli(c, w, h, im, n)
            else:
                c.drawImage(QRectF(0, 0, w, h), im)
        elif self._pay():
            s, im = self._yazi_resmi(ekran_orani * self.olcek)
            c.drawImage(QRectF(0, 0, im.width() / s, im.height() / s), im)
        else:
            c.setFont(self._font())
            c.setPen(QColor(self.yazi["renk"]))
            c.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self.yazi["metin"])
        c.restore()


def birlestir(katmanlar, w, h):
    im = bos(w, h)
    c = QPainter(im)
    c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    for k in katmanlar:
        if k.gorunur:
            k.ciz(c)
    c.end()
    return im


# ---------- proje dosyası (.fdk) ----------

def proje_yaz(yol, w, h, katmanlar):
    tampon, bilgi = io.BytesIO(), []
    with zipfile.ZipFile(tampon, "w") as z:
        for i, k in enumerate(katmanlar):
            bilgi.append({a: getattr(k, a) for a in ("ad", "x", "y", "yazi", "gorunur", "opaklik", "karisim", "olcek", "aci")})
            if k.im:
                b = QBuffer()
                b.open(QBuffer.WriteOnly)
                if not k.im.save(b, "PNG", 80):
                    raise OSError(f"{k.ad} katmanı kaydedilemedi.")
                z.writestr(f"{i}.png", bytes(b.data()))
            if k.maske:
                bilgi[-1]["maske"] = True
                z.writestr(f"{i}m.png", cv2.imencode(".png", dizi(k.maske)[:, :k.maske.width()])[1].tobytes())
        z.writestr("katmanlar.json", json.dumps({"w": w, "h": h, "katmanlar": bilgi}, ensure_ascii=False))
    dosya.bayt_yaz(yol, tampon.getbuffer())


def proje_oku(yol):
    try:
        with zipfile.ZipFile(yol) as z:
            d = json.loads(z.read("katmanlar.json"))
            w, h, sonuc = int(d["w"]), int(d["h"]), []
            if not (0 < w <= 30000 and 0 < h <= 30000):
                raise ValueError("tuval boyutu geçersiz")
            for i, b in enumerate(d["katmanlar"]):
                im = y = None
                if b["yazi"]:
                    y = {"metin": str(b["yazi"]["metin"]), "font": str(b["yazi"]["font"]),
                         "boy": min(max(int(b["yazi"]["boy"]), 1), 5000), "renk": str(b["yazi"]["renk"]),
                         "kalin": bool(b["yazi"]["kalin"]), "italik": bool(b["yazi"]["italik"]),
                         "kenar": min(max(int(b["yazi"].get("kenar", 0)), 0), 500), "golge": bool(b["yazi"].get("golge")),
                         "kenar_renk": str(b["yazi"].get("kenar_renk", "#000000"))}
                else:
                    im = QImage.fromData(z.read(f"{i}.png")).convertToFormat(BICIM)
                    if im.isNull():
                        raise ValueError(f"{i + 1}. katmanın görüntüsü bozuk")
                k = Katman(str(b["ad"]), float(b["x"]), float(b["y"]), im, y)
                if im and b.get("maske"):
                    m = cv2.imdecode(np.frombuffer(z.read(f"{i}m.png"), np.uint8), cv2.IMREAD_GRAYSCALE)
                    if m is None or m.shape != (im.height(), im.width()):
                        raise ValueError(f"{i + 1}. katmanın maskesi bozuk")
                    k.maske = maske_resmi(m)
                k.gorunur, k.opaklik = bool(b["gorunur"]), min(max(float(b["opaklik"]), 0), 1)
                k.karisim = b["karisim"] if b["karisim"] in KARISIM else "Normal"
                k.olcek, k.aci = min(max(float(b["olcek"]), 0.01), 100), float(b["aci"]) % 360
                sonuc.append(k)
    except (zipfile.BadZipFile, KeyError, TypeError, ValueError) as e:
        raise ValueError(f"Proje dosyası okunamadı: {e}") from e
    if not sonuc:
        raise ValueError("Projede katman yok.")
    return w, h, sonuc


# ---------- tuval ----------

class Sahne(QWidget):
    bitti = pyqtSignal(str)         # geri alınabilir bir işlem tamamlandı
    mesaj = pyqtSignal(str)
    yazi_istendi = pyqtSignal(QPointF)
    renk_alindi = pyqtSignal(QColor)
    sekil_cizildi = pyqtSignal(QPointF, QPointF)
    gorunum = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.w = self.h = 0
        self.katmanlar, self.aktif = [], 0
        self.oran, self.merkez = None, QPointF()
        self.arac, self.boy, self.yumusak, self.renk = "tasi", 60, 0.5, QColor("#ffffff")
        self.tut = self.tutulan = self.klon_kaynak = self.klon_fark = self.leke = self.once = None
        self.secim = None               # uint8 (h, w); yerinde değiştirilmez, geçmişle paylaşılır
        self.secim_yerel = self.sekil = None
        self.tolerans, self.bitisik = 32, True
        self.maskede = None             # maskesi boyanan katmanın sırası
        self.maskeye = False            # süren vuruş maskeye mi
        self.sekil_tur, self.kalinlik, self.dolu = "ok", 6, False
        self._sinir = None, None        # (anahtar, ekrandaki seçim çizgisi)
        self.karinca = QTimer(self, interval=200, timeout=self.update)
        self.fare = QPointF(-1, -1)
        g = QPixmap(16, 16)
        g.fill(QColor("#9a9a9a"))
        c = QPainter(g)
        c.fillRect(0, 0, 8, 8, QColor("#c4c4c4"))
        c.fillRect(8, 8, 8, 8, QColor("#c4c4c4"))
        c.end()
        self.kareli = QBrush(g)

    def katman(self):
        return self.katmanlar[self.aktif] if 0 <= self.aktif < len(self.katmanlar) else None

    def hedef(self, k):
        """Fırça, silgi ve seçim işlemlerinin değiştireceği görüntü: katmanın maskesi ya da kendisi."""
        return k.maske if k.maske and self.maskede == self.aktif else k.im

    # --- seçim ---

    def sec(self, m):
        """Seçimi değiştirir; boş maske seçimi kaldırır."""
        self.secim = m if m is not None and m.any() else None
        self.karinca.start() if self.secim is not None else self.karinca.stop()
        self.update()

    def _secime_kat(self, m):
        if self.secim is not None and self.kip == "ekle":
            m = np.maximum(self.secim, m)
        elif self.kip == "cikar":
            m = None if self.secim is None else np.minimum(self.secim, 255 - m)
        self.sec(m)
        self.bitti.emit("secim")

    def _sekil_maskesi(self):
        m = np.zeros((self.h, self.w), np.uint8)
        n = np.array([[p.x(), p.y()] for p in self.sekil])
        if self.arac == "dikdortgen":
            (x0, y0), (x1, y1) = np.round(np.clip([n.min(0), n.max(0)], 0, (self.w, self.h))).astype(int)
            m[y0:y1, x0:x1] = 255
        elif self.arac == "elips":
            (x, y), (rx, ry) = (n[0] + n[-1]) / 2 - 0.5, np.abs(n[-1] - n[0]) / 2
            cv2.ellipse(m, (round(x * 16), round(y * 16)), (round(rx * 16), round(ry * 16)), 0, 0, 360, 255, -1, cv2.LINE_AA, 4)
        else:
            cv2.fillPoly(m, [np.round((n - 0.5) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        return m

    def _secim_cizgisi(self, T):
        """Seçimin ekrandaki sınırı; görünüm değişmedikçe önbellekten gelir."""
        anahtar = id(self.secim), T.m11(), T.dx(), T.dy(), self.width(), self.height()
        if self._sinir[0] != anahtar:
            A = np.array([[T.m11(), 0, T.dx() + (T.m11() - 1) / 2], [0, T.m22(), T.dy() + (T.m22() - 1) / 2]])
            m = cv2.warpAffine(self.secim, A, (self.width(), self.height()), flags=cv2.INTER_LINEAR)
            yol = QPainterPath()
            for n in cv2.findContours((m > 127).astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)[0]:
                if len(n) > 2:
                    yol.addPolygon(QPolygonF([QPointF(x + 0.5, y + 0.5) for x, y in n[:, 0]]))
                    yol.closeSubpath()
            self._sinir = anahtar, yol
        return self._sinir[1]

    @staticmethod
    def _karincalar(c, yol):
        c.setBrush(Qt.NoBrush)
        c.setPen(QPen(Qt.black, 1))
        c.drawPath(yol)
        k = QPen(Qt.white, 1, Qt.CustomDashLine)
        k.setDashPattern([4, 4])
        k.setDashOffset(-(time.monotonic() * 5 % 8))
        c.setPen(k)
        c.drawPath(yol)

    # --- görünüm ---

    def sigdir_orani(self):
        return min((self.width() - 40) / self.w, (self.height() - 40) / self.h)

    def olcek(self):
        return self.oran or self.sigdir_orani()

    def gorunus(self):
        """Tuval pikseli -> ekran."""
        m = self.merkez if self.oran else QPointF(self.w / 2, self.h / 2)
        s = self.olcek()
        return QTransform().translate(self.width() / 2, self.height() / 2).scale(s, s).translate(-m.x(), -m.y())

    def tuvale(self, pos):
        return self.gorunus().inverted()[0].map(QPointF(pos))

    def yakinlas(self, oran, pos=None):
        if not self.w:
            return
        pos = pos or QPointF(self.width() / 2, self.height() / 2)
        q = self.tuvale(pos)
        self.oran = None if oran is None or oran <= self.sigdir_orani() else min(oran, 16)
        self.merkez = q - (pos - QPointF(self.width() / 2, self.height() / 2)) / self.olcek()
        self.update()
        self.gorunum.emit()

    def wheelEvent(self, e):
        if self.w:
            self.yakinlas(self.olcek() * 1.25 ** (e.angleDelta().y() / 120), QPointF(e.pos()))

    def resizeEvent(self, e):
        self.gorunum.emit()

    # --- taşıma tutamaçları ---

    def _tutamaclar(self):
        k = self.katman()
        if self.arac != "tasi" or not k:
            return None, {}
        w, h = k.boyut()
        T = k.matris() * self.gorunus()
        kose = [T.map(QPointF(x, y)) for x, y in ((0, 0), (w, 0), (w, h), (0, h))]
        ust, orta = (kose[0] + kose[1]) / 2, T.map(QPointF(w / 2, h / 2))
        d = ust - orta
        boy = math.hypot(d.x(), d.y()) or 1
        return kose, {"boyut": kose, "dondur": [ust + d * (26 / boy)]}

    # --- boyama ---

    def _boyanabilir(self):
        k = self.katman()
        if not k:
            return None
        if not k.im:
            self.mesaj.emit("Yazı katmanı boyanamaz. Önce Katman > Yazıyı resme çevir.")
        elif not k.gorunur:
            self.mesaj.emit("Bu katman gizli. Önce görünür yap.")
        else:
            return k
        return None

    def _damga(self, k, p):
        """Katmanın kendi koordinatında tek fırça izi."""
        r = self.boy / 2 / k.olcek
        n = math.ceil(r) + 1
        kare = QRect(math.floor(p.x()) - n, math.floor(p.y()) - n, 2 * n + 1, 2 * n + 1) & k.im.rect()
        if kare.isEmpty():
            return
        g = QRadialGradient(p, r)
        renk = QColor(self.renk if self.arac == "firca" else Qt.black)
        saydam = QColor(renk)
        saydam.setAlpha(0)
        g.setColorAt(0, renk)
        g.setColorAt(min(0.98, 1 - self.yumusak * 0.98), renk)
        g.setColorAt(1, saydam)
        c = QPainter(k.maske if self.maskeye else k.im)
        c.setRenderHint(QPainter.Antialiasing)
        c.setPen(Qt.NoPen)
        if self.arac == "silgi":
            c.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        if self.arac == "klon" or self.secim_yerel is not None:
            x, y, w, h = kare.getRect()
            yama = bos(w, h)
            d = QPainter(yama)
            if self.arac == "klon":
                d.drawImage(QPointF(round(-x - self.klon_fark.x()), round(-y - self.klon_fark.y())), self.once)
                d.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            d.translate(-x, -y)
            d.fillRect(kare, g)
            if self.secim_yerel is not None:
                m = self.secim_yerel
                d.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                d.drawImage(kare.topLeft(), QImage(m.data, m.shape[1], m.shape[0], m.shape[1], QImage.Format_Alpha8), kare)
            d.end()
            c.drawImage(QPointF(x, y), yama)
        else:
            c.setBrush(g)
            c.drawEllipse(p, r, r)
        c.end()

    def _cizgi(self, k, p):
        """Son noktadan p'ye eşit aralıklı izler bırakır."""
        adim = max(1.0, self.boy / k.olcek * 0.1)
        d = p - self.son
        uz = math.hypot(d.x(), d.y())
        for i in range(1, int(uz / adim) + 1):
            self._damga(k, self.son + d * (i * adim / uz))
        if uz >= adim:
            self.son = self.son + d * (int(uz / adim) * adim / uz)

    # --- fare ---

    def mousePressEvent(self, e):
        if not self.w:
            return
        pos, q = e.localPos(), self.tuvale(e.localPos())
        self.son_ekran = pos
        if e.button() == Qt.MiddleButton:
            if not self.oran:
                self.oran, self.merkez = self.sigdir_orani(), QPointF(self.w / 2, self.h / 2)
            self.tut = "el"
            return
        if e.button() != Qt.LeftButton:
            return
        if self.arac == "damlalik" or (self.arac == "firca" and e.modifiers() & Qt.AltModifier):
            if 0 <= q.x() < self.w and 0 <= q.y() < self.h:
                im = bos(1, 1)
                c = QPainter(im)
                c.translate(-math.floor(q.x()), -math.floor(q.y()))
                for k in self.katmanlar:
                    if k.gorunur:
                        k.ciz(c)
                c.end()
                self.renk_alindi.emit(im.pixelColor(0, 0))
        elif self.arac == "yazi":
            self.yazi_istendi.emit(q)
        elif self.arac == "sekil":
            self.tut, self.sekil = "sekil", [q, q]
        elif self.arac in SECIMLER:
            self.kip = "ekle" if e.modifiers() & Qt.ShiftModifier else "cikar" if e.modifiers() & Qt.AltModifier else "yeni"
            if self.arac != "degnek":
                self.tut, self.sekil = "sec", [q]
            elif 0 <= q.x() < self.w and 0 <= q.y() < self.h:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    m = degnek(birlestir(self.katmanlar, self.w, self.h), int(q.x()), int(q.y()), self.tolerans, self.bitisik)
                finally:
                    QApplication.restoreOverrideCursor()
                self._secime_kat(m)
        elif self.arac == "tasi":
            k = self.katman()
            if not k:
                return
            _, t = self._tutamaclar()
            self.tut = next((ad for ad, n in t.items() if any((x - pos).manhattanLength() < 16 for x in n)), "tasi")
            self.tutulan, self.basla = k, (q, k.x, k.y, k.olcek, k.aci)
        else:
            k = self._boyanabilir()
            if not k:
                return
            p = k.matris().inverted()[0].map(q)
            self.maskeye = self.hedef(k) is not k.im
            if self.maskeye and self.arac not in ("firca", "silgi"):
                self.mesaj.emit("Maskede yalnızca fırça ve silgi çalışır. Resme dönmek için Maskeyi boya düğmesini kapat.")
                return
            if self.arac == "klon":
                if e.modifiers() & Qt.AltModifier:
                    self.klon_kaynak, self.klon_fark = p, None
                    self.mesaj.emit("Kaynak seçildi. Şimdi boya.")
                    return
                if self.klon_kaynak is None:
                    self.mesaj.emit("Önce Alt + tıkla ile kopyalanacak yeri seç.")
                    return
                if self.klon_fark is None:
                    self.klon_fark = self.klon_kaynak - p
                self.once = QImage(k.im)
            self.tut, self.tutulan, self.son = "boya", k, p
            self.secim_yerel = None if self.secim is None else k.yerel(self.secim)
            if self.arac == "leke":
                x, y = math.floor(p.x()), math.floor(p.y())
                if not k.im.valid(x, y) or k.im.pixelColor(x, y).alpha() == 0:
                    self.tut = None
                    self.mesaj.emit("Seçili katman burada boş. Sağdaki listeden fotoğraf katmanını seç.")
                    return
                self.leke = [p]
            else:
                k.degisti()
                self._damga(k, p)
            self.update()

    def mouseMoveEvent(self, e):
        pos = self.fare = e.localPos()
        k = self.tutulan  # sürüklerken silme ya da geri alma seçili katmanı değiştirebilir
        if self.tut == "el":
            self.merkez -= (pos - self.son_ekran) / self.olcek()
            self.son_ekran = pos
            self.gorunum.emit()
        elif self.tut == "sekil":
            a, q = self.sekil[0], self.tuvale(pos)
            d = q - a
            if e.modifiers() & Qt.ShiftModifier:
                if self.sekil_tur in ("ok", "cizgi"):
                    aci, uz = round(math.atan2(d.y(), d.x()) / (math.pi / 4)) * math.pi / 4, math.hypot(d.x(), d.y())
                    q = a + QPointF(math.cos(aci), math.sin(aci)) * uz
                else:
                    uz = max(abs(d.x()), abs(d.y()))
                    q = a + QPointF(math.copysign(uz, d.x()), math.copysign(uz, d.y()))
            self.sekil = [a, q]
        elif self.tut == "sec":
            q = self.tuvale(pos)
            self.sekil = self.sekil + [q] if self.arac == "kement" else [self.sekil[0], q]
        elif self.tut == "boya":
            p = k.matris().inverted()[0].map(self.tuvale(pos))
            if self.arac == "leke":
                self.leke.append(p)
            else:
                self._cizgi(k, p)
        elif self.tut:
            q, (q0, x, y, olcek, aci) = self.tuvale(pos), self.basla
            if self.tut == "tasi":
                k.x, k.y = x + q.x() - q0.x(), y + q.y() - q0.y()
            elif self.tut == "boyut":
                ilk = math.hypot(q0.x() - x, q0.y() - y) or 1
                k.olcek = min(max(olcek * math.hypot(q.x() - x, q.y() - y) / ilk, 0.01), 100)
            else:
                k.aci = (math.degrees(math.atan2(q.y() - y, q.x() - x)) + 90) % 360
                if e.modifiers() & Qt.ShiftModifier:
                    k.aci = round(k.aci / 15) * 15 % 360
        self.update()

    def mouseReleaseEvent(self, e):
        tut, k, self.tut, self.tutulan = self.tut, self.tutulan, None, None
        if k and not any(k is x for x in self.katmanlar):  # sürüklerken silindi ya da geri alındı
            self.leke = self.once = self.secim_yerel = None
        elif tut in ("tasi", "boyut", "dondur"):
            if (k.x, k.y, k.olcek, k.aci) != self.basla[1:]:
                self.bitti.emit("tasi")
        elif tut == "sekil":
            (a, b), self.sekil = self.sekil, None
            if (b - a).manhattanLength() > 3 / self.olcek():
                self.sekil_cizildi.emit(a, b)
        elif tut == "sec":
            n, d = QPolygonF(self.sekil).boundingRect(), 3 / self.olcek()
            if n.width() > d or n.height() > d:
                self._secime_kat(self._sekil_maskesi())
            elif self.kip == "yeni" and self.secim is not None:  # sürüklemeden tıklama
                self.sec(None)
                self.bitti.emit("secim")
            self.sekil = None
        elif tut == "boya":
            if self.leke:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    self._leke_uygula(k)
                finally:
                    self.leke = None
                    QApplication.restoreOverrideCursor()
            self.once = self.secim_yerel = None  # tam boy kopyalar bellekte kalmasın
            k.degisti()
            self.bitti.emit(self.arac)
        self.update()

    def _leke_uygula(self, k):
        m = np.zeros((k.im.height(), k.im.width()), np.uint8)
        r = max(1, self.boy / 2 / k.olcek)
        n = np.round(np.array([[p.x() - 0.5, p.y() - 0.5] for p in self.leke]) * 16).astype(np.int32)
        if len(n) > 1:
            cv2.polylines(m, [n.reshape(-1, 1, 2)], False, 255, max(1, round(2 * r)), cv2.LINE_8, 4)
        cv2.circle(m, tuple(int(v) for v in n[0]), round(r * 16), 255, -1, cv2.LINE_8, 4)
        if self.secim_yerel is not None:
            m[self.secim_yerel < 128] = 0
        islem.leke_sil(dizi(k.im), m)

    def leaveEvent(self, e):
        self.fare = QPointF(-1, -1)
        self.update()

    # --- çizim ---

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), QColor(tema.TUVAL))
        if not self.w:
            c.setPen(QColor(tema.YAZI3))
            c.drawText(self.rect(), Qt.AlignCenter, "Dosya menüsünden bir fotoğraf aç ya da yeni tuval oluştur.")
            return
        T, o = self.gorunus(), self.devicePixelRatioF()
        alan = T.mapRect(QRectF(0, 0, self.w, self.h))
        # Karışım modları yalnızca katmanlar arasında işlesin diye ayrı bir yüzeyde birleştirilir.
        ara = bos(round(self.width() * o), round(self.height() * o))
        ara.setDevicePixelRatio(o)
        d = QPainter(ara)
        d.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        d.setClipRect(alan)
        d.setTransform(T, True)
        for i, k in enumerate(self.katmanlar):
            if k.gorunur:  # boyanan katmanın küçük kopyası her harekette yeniden üretilmesin
                k.ciz(d, 1.0 if self.tut == "boya" and i == self.aktif else self.olcek() * o)
        d.end()
        c.fillRect(alan, self.kareli)
        c.drawImage(QPointF(0, 0), ara)
        c.setRenderHint(QPainter.Antialiasing)
        if self.secim is not None:
            self._karincalar(c, self._secim_cizgisi(T))
        if self.sekil and self.arac == "sekil":
            c.save()
            c.setTransform(T, True)
            sekil_ciz(c, self.sekil_tur, *self.sekil, self.kalinlik, self.dolu, self.renk)
            c.restore()
        elif self.sekil:
            yol = QPainterPath()
            if self.arac == "kement":
                yol.addPolygon(T.map(QPolygonF(self.sekil)))
            else:
                r = QRectF(T.map(self.sekil[0]), T.map(self.sekil[-1])).normalized()
                yol.addRect(r) if self.arac == "dikdortgen" else yol.addEllipse(r)
            self._karincalar(c, yol)
        kose, t = self._tutamaclar()
        if kose:
            c.setPen(QPen(VURGU, 1.3))
            c.drawPolygon(QPolygonF(kose))
            c.setBrush(Qt.white)
            for q in kose:
                c.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
            c.drawEllipse(t["dondur"][0], 5, 5)
            c.setBrush(Qt.NoBrush)
        k = self.katman()
        if self.leke and k:
            T2 = k.matris() * T
            n = QPolygonF([T2.map(p) for p in self.leke])
            c.setPen(QPen(QColor(255, 70, 70, 130), max(1, self.boy * self.olcek()), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.drawPolyline(n) if n.size() > 1 else c.drawPoint(n[0])
        if self.arac in ("firca", "silgi", "leke", "klon") and self.fare.x() >= 0:
            r = self.boy / 2 * self.olcek()
            for renk, ek in (("#000000", 1), ("#ffffff", 0)):
                c.setPen(QPen(QColor(renk), 1.2))
                c.drawEllipse(self.fare, r + ek, r + ek)
        if self.arac == "klon" and k and self.klon_kaynak is not None:
            q = self.klon_kaynak
            if self.klon_fark is not None and self.fare.x() >= 0:
                q = k.matris().inverted()[0].map(self.tuvale(self.fare)) + self.klon_fark
            q = (k.matris() * T).map(q)
            c.setPen(QPen(VURGU, 1.6))
            c.drawLine(q - QPointF(8, 0), q + QPointF(8, 0))
            c.drawLine(q - QPointF(0, 8), q + QPointF(0, 8))


class YaziPenceresi(QDialog):
    def __init__(self, ebeveyn, y):
        super().__init__(ebeveyn)
        self.setWindowTitle("Yazı")
        self.renk, self.kenar_renk = y["renk"], y.get("kenar_renk", "#000000")
        self.metin = QPlainTextEdit(y["metin"])
        self.metin.setFixedHeight(90)
        self.metin.setTabChangesFocus(True)
        self.font_ = QFontComboBox()
        self.font_.setCurrentFont(QFont(y["font"]))
        self.boy = QSpinBox()
        self.boy.setRange(4, 5000)
        self.boy.setValue(y["boy"])
        self.kalin, self.italik = QCheckBox("Kalın"), QCheckBox("İtalik")
        self.kalin.setChecked(y["kalin"])
        self.italik.setChecked(y["italik"])
        self.renk_dugme = self._renk_dugmesi("Renk seç", "renk", "Yazı rengi")
        self.kenar = QSpinBox()
        self.kenar.setRange(0, 500)
        self.kenar.setSpecialValueText("Yok")
        self.kenar.setValue(y.get("kenar", 0))
        self.golge = QCheckBox("Gölge")
        self.golge.setChecked(bool(y.get("golge")))
        f = QFormLayout(self)
        f.addRow("Metin", self.metin)
        f.addRow("Yazı tipi", self.font_)
        f.addRow("Boyut (px)", self.boy)
        s = QHBoxLayout()
        for o in (self.kalin, self.italik, self.renk_dugme):
            s.addWidget(o)
        f.addRow(s)
        s = QHBoxLayout()
        for o in (self.kenar, self._renk_dugmesi("Çizgi rengi", "kenar_renk", "Kenar çizgisinin rengi"), self.golge):
            s.addWidget(o)
        f.addRow("Kenar çizgisi (px)", s)
        k = QDialogButtonBox()
        k.addButton("Tamam", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        f.addRow(k)
        self.metin.selectAll()

    def _renk_dugmesi(self, ad, alan, baslik):
        b = QPushButton(renk_simgesi(getattr(self, alan)), ad)

        def sec():
            r = QColorDialog.getColor(QColor(getattr(self, alan)), self, baslik)
            if r.isValid():
                setattr(self, alan, r.name())
                b.setIcon(renk_simgesi(r.name()))
        b.clicked.connect(sec)
        return b

    def deger(self):
        return {"metin": self.metin.toPlainText().strip(), "font": self.font_.currentFont().family(), "boy": self.boy.value(),
                "renk": self.renk, "kalin": self.kalin.isChecked(), "italik": self.italik.isChecked(),
                "kenar": self.kenar.value(), "kenar_renk": self.kenar_renk, "golge": self.golge.isChecked()}


def renk_simgesi(renk):
    p = QPixmap(16, 16)
    p.fill(QColor(renk))
    return QIcon(p)


# ---------- pencere ----------

class Studyo(AnaPencere):
    fotografa_don = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Katman Stüdyosu")
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.kaynak = self.proje = None     # orijinal fotoğrafın ve .fdk projesinin yolu
        self.gecmis, self.sira, self.kayitli = [], 0, 0
        self.leke_sayisi = 0
        self.s = Sahne()
        self.setCentralWidget(self.s)
        self.s.bitti.connect(self._islem_bitti)
        self.s.mesaj.connect(lambda m: self.statusBar().showMessage(m, 6000))
        self.s.yazi_istendi.connect(self._yazi_tikla)
        self.s.renk_alindi.connect(self._renk_yaz)
        self.s.sekil_cizildi.connect(self.sekil_ekle)
        self.bekle = QTimer(self, singleShot=True, interval=400, timeout=self.adim)
        self.yakinlik = QLabel()
        self.statusBar().addPermanentWidget(self.yakinlik)
        self.s.gorunum.connect(self._yakinlik_yaz)
        self._panel_kur()
        self._menu_kur()
        self._arac("tasi")
        self._yenile()

    def _panel_kur(self):
        kap = QWidget()
        kap.setFixedWidth(310)
        d = QVBoxLayout(kap)
        d.setContentsMargins(12, 10, 12, 10)
        d.addWidget(QLabel("Araç ayarları", objectName="altbaslik"))
        self.boy = Kaydirici("Boyut", 2, 600, 1, 60, arac=True)
        self.boy.degisti.connect(lambda v: self._firca(boy=v))
        self.yumusak = Kaydirici("Yumuşaklık", 0, 100, 1, 50, arac=True)
        self.yumusak.degisti.connect(lambda v: self._firca(yumusak=v / 100))
        self.renk = QPushButton("Fırça rengi")
        self.renk.clicked.connect(self._renk_sec)
        self.tolerans = Kaydirici("Tolerans", 0, 150, 1, 32, arac=True)
        self.tolerans.degisti.connect(lambda v: setattr(self.s, "tolerans", int(v)))
        self.bitisik = QCheckBox("Yalnızca bitişik alanı seç")
        self.bitisik.setChecked(True)
        self.bitisik.toggled.connect(lambda v: setattr(self.s, "bitisik", v))
        self.sekil_tur = QComboBox()
        for ad, tur in SEKILLER.items():
            self.sekil_tur.addItem(ad, tur)
        self.sekil_tur.setAccessibleName("Şekil türü")
        self.sekil_tur.currentIndexChanged.connect(self._sekil_ayar)
        self.kalinlik = Kaydirici("Çizgi kalınlığı", 1, 200, 1, 6, arac=True)
        self.kalinlik.degisti.connect(self._sekil_ayar)
        self.dolu = QCheckBox("İçini doldur")
        self.dolu.toggled.connect(self._sekil_ayar)
        for o in (self.sekil_tur, self.kalinlik, self.dolu, self.boy, self.yumusak, self.tolerans, self.bitisik, self.renk):
            d.addWidget(o)
        self._renk_yaz(QColor("#ffffff"))
        d.addSpacing(10)
        d.addWidget(QLabel("Katmanlar", objectName="altbaslik"))
        self.karisim = QComboBox()
        self.karisim.addItems(KARISIM)
        self.karisim.setToolTip("Karışım: katmanın alttakilerle nasıl birleşeceği")
        self.karisim.setAccessibleName("Karışım")
        self.karisim.activated[str].connect(self._karisim_yaz)
        self.opaklik = Kaydirici("Opaklık", 0, 100, 1, 100, arac=True)
        self.opaklik.degisti.connect(self._opaklik_yaz)
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(68, 24))  # maskeli katmanda resmin yanında maskesi de görünür
        self.liste.currentRowChanged.connect(self._secildi)
        self.liste.itemChanged.connect(self._oge_degisti)
        self.liste.setToolTip("Kutu: göster / gizle · Çift tık: adını değiştir")
        self.maske_ekle_d, self.maske_boya, self.maske_sil_d = (
            QPushButton("Maske ekle"), QPushButton("Maskeyi boya", checkable=True), QPushButton("Maskeyi sil"))
        self.maske_ekle_d.setToolTip("Katmanın bir kısmını silmeden gizler. Seçim varsa yalnızca seçili yer görünür kalır.")
        self.maske_boya.setToolTip("Açıkken silgi gizler, fırça geri getirir")
        self.maske_ekle_d.clicked.connect(lambda: self.maske_ekle())
        self.maske_boya.clicked.connect(self._maskeyi_boya)
        self.maske_sil_d.clicked.connect(lambda: self.maske_sil())
        for o in (self.karisim, self.opaklik):
            d.addWidget(o)
        s = QHBoxLayout()
        for o in (self.maske_ekle_d, self.maske_boya, self.maske_sil_d):
            s.addWidget(o)
        d.addLayout(s)
        self.arka_sil_d = QPushButton("Arka planı sil")
        self.arka_sil_d.setToolTip("Konuyu kendisi bulur, gerisini maskeyle gizler. Pikseller silinmez; maskeyi boyayarak düzeltebilirsin.")
        self.arka_sil_d.clicked.connect(lambda: self.arka_plan_sil())
        d.addWidget(self.arka_sil_d)
        d.addWidget(self.liste, 1)
        s = QHBoxLayout()
        s.setSpacing(4)
        for ad, ipucu, islev in (
                ("yeni", "Yeni boş katman", self.yeni_katman), ("kopyala", "Katmanı çoğalt", self.cogalt),
                ("yukari", "Bir üste taşı", lambda: self.sirala(1)), ("asagi", "Bir alta taşı", lambda: self.sirala(-1)),
                ("sil", "Katmanı sil", self.sil)):
            b = QPushButton(tema.simge(ad), "")
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            b.clicked.connect(lambda _, f=islev: f())
            s.addWidget(b)
        d.addLayout(s)
        self.panel = kap
        dok = QDockWidget("Katmanlar", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(kap)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        E(m, "Yeni tuval...", self.yeni_tuval, "Ctrl+N", foto=False)
        ac = E(m, "Fotoğraf aç...", self.fotograf_ac, "Ctrl+O", foto=False)
        E(m, "Proje aç...", self.proje_ac, "Ctrl+Shift+O", foto=False)
        m.addSeparator()
        resim = E(m, "Resmi katman olarak ekle...", self.resim_ekle, "Ctrl+Shift+P")
        m.addSeparator()
        kaydet = E(m, "Projeyi kaydet", self.proje_kaydet, "Ctrl+S")
        E(m, "Projeyi farklı kaydet...", lambda: self.proje_kaydet(True), "Ctrl+Shift+S")
        aktar = E(m, "Resim olarak dışa aktar...", self.disa_aktar, "Ctrl+E")
        m.addSeparator()
        E(m, "Pencereyi kapat", self.close, "Ctrl+W", foto=False)
        m = cubuk.addMenu("Dü&zen")
        self.e_geri = E(m, "Geri al", lambda: self.git(-1), "Ctrl+Z")
        self.e_ileri = E(m, "İleri al", lambda: self.git(1), "Ctrl+Y")
        m = cubuk.addMenu("&Katman")
        E(m, "Yeni boş katman", self.yeni_katman, "Ctrl+Shift+N")
        E(m, "Katmanı çoğalt (seçim varsa yalnızca o alan)", self.cogalt, "Ctrl+J")
        E(m, "Katmanı sil", self.sil, "Shift+Delete")
        m.addSeparator()
        E(m, "Bir üste taşı", lambda: self.sirala(1), "Ctrl+]")
        E(m, "Bir alta taşı", lambda: self.sirala(-1), "Ctrl+[")
        E(m, "Alttakiyle birleştir", self.alta_birlestir, "Ctrl+M")
        m.addSeparator()
        E(m, "Arka planı sil", self.arka_plan_sil, "Ctrl+Shift+B")
        E(m, "Maske ekle (seçim varsa ondan)", self.maske_ekle)
        self.maske_eylem = [E(m, "Maskeyi ters çevir", self.maske_ters), E(m, "Maskeyi sil", self.maske_sil)]
        m.addSeparator()
        E(m, "Yazıyı düzenle...", lambda: self._yazi_duzenle(self.s.katman()))
        E(m, "Yazıyı resme çevir", self.resme_cevir)
        E(m, "Yatay çevir", lambda: self.ayna(True))
        E(m, "Dikey çevir", lambda: self.ayna(False))
        E(m, "Konum ve boyutu sıfırla", self.konum_sifirla)
        m = cubuk.addMenu("&Seçim")
        E(m, "Tümünü seç", lambda: self.secim_yap(np.full((self.s.h, self.s.w), 255, np.uint8)), "Ctrl+A")
        self.secim_eylem = [
            E(m, "Seçimi kaldır", lambda: self.secim_yap(None), "Ctrl+D"),
            E(m, "Seçimi ters çevir", lambda: self.secim_yap(255 - self.s.secim), "Ctrl+Shift+I"),
            E(m, "Kenarı yumuşat...", self.secim_yumusat, "Shift+F6")]
        m.addSeparator()
        self.secim_eylem += [
            E(m, "Yeni katmana kopyala", self.cogalt),
            E(m, "Yeni katmana kes", lambda: self.secimden_katman(True), "Ctrl+Shift+J"),
            E(m, "Fırça rengiyle doldur", self.secim_doldur, "Alt+Backspace")]
        E(m, "Seçili alanı sil (seçim yoksa katmanı)", lambda: self.sil() if self.s.secim is None else self.secim_sil(), "Delete")
        m = cubuk.addMenu("&Araçlar")
        g = QActionGroup(self)
        self.arac_cubugu = QToolBar("Araçlar")
        self.arac_cubugu.setObjectName("ray")
        self.arac_cubugu.setMovable(False)
        self.arac_cubugu.setIconSize(QSize(20, 20))
        self.arac_cubugu.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, self.arac_cubugu)
        self.e_arac = {}
        for k, ad, tus in ARACLAR:
            e = E(m, ad, lambda _, k=k: self._arac(k), tus, True, grup=g)
            e.setToolTip(f"{ad} ({tus})\n{IPUCU[k]}")
            e.setIcon(tema.simge(k))
            self.arac_cubugu.addAction(e)
            self.e_arac[k] = e
        m.addSeparator()
        E(m, "Fırçayı büyüt", lambda: self._firca(boy=min(600, self.s.boy * 1.2 + 1)), "+")
        E(m, "Fırçayı küçült", lambda: self._firca(boy=max(2, self.s.boy / 1.2 - 1)), "-")
        m = cubuk.addMenu("&Görünüm")
        sigdir = E(m, "Ekrana sığdır", lambda: self.s.yakinlas(None), "Ctrl+0")
        E(m, "Gerçek boyut (%100)", lambda: self.s.yakinlas(1 / self.devicePixelRatioF()), "Ctrl+1")
        m = cubuk.addMenu("&Yardım")
        E(m, "Katman eğitimi", self.egitim, "F1", foto=False)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.foto_dugme = self.bolum_gecisi(t, 1, self.fotografa_don.emit)
        for x in ((ac, "Aç", "ac"), (resim, "Resim ekle", "yeni"), (kaydet, "Kaydet", "kaydet"), None,
                  (self.e_geri, "Geri", "geri"), (self.e_ileri, "İleri", "ileri"), "bosluk",
                  (sigdir, "Sığdır", "sigdir"), (aktar, "Dışa aktar", "aktar")):
            if x == "bosluk":
                b = QWidget(objectName="bosluk")
                b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                t.addWidget(b)
            elif x is None:
                t.addSeparator()
            else:
                e, ad, r = x
                e.setIcon(tema.simge(r, tema.VURGU_YAZI) if e is aktar else tema.simge(r))
                e.setIconText(ad)
                e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")
                t.addAction(e)
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")

    # --- belge ---

    def belge_ac(self, w, h, katmanlar, ad, kaynak=None, proje=None):
        s = self.s
        s.w, s.h, s.katmanlar, s.aktif = w, h, katmanlar, len(katmanlar) - 1
        s.oran = s.klon_kaynak = s.klon_fark = None
        s.sec(None)
        s.maskede = None
        self.kalinlik.yaz(min(200, max(2, round(max(w, h) / 250))))
        self._sekil_ayar()
        self.kaynak, self.proje, self.ad = kaynak, proje, ad
        self.gecmis, self.sira, self.kayitli = [], -1, 0
        self.adim()

    def resimden_ac(self, im, ad, kaynak=None):
        w, h = im.width(), im.height()
        self.belge_ac(w, h, [Katman("Fotoğraf", w / 2, h / 2, im)], ad, kaynak)

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        self._bekleyeni_yaz()
        if not self.s.w or self.sira == self.kayitli:
            return True
        k = QMessageBox(QMessageBox.Question, "Katman Stüdyosu", "Katmanlardaki değişiklikler kaydedilmedi.", parent=self)
        kaydet = k.addButton("Projeyi kaydet", QMessageBox.AcceptRole)
        at = k.addButton("Kaydetme", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return self.proje_kaydet() if k.clickedButton() is kaydet else k.clickedButton() is at

    def _dene(self, baslik, f):
        """Dosya işlemini bekleme imleciyle yürütür; hata olursa gösterir ve False döner."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        hata = None
        try:
            f()
        except Exception as e:  # dosya kütüphanelerinin hata türleri çok çeşitli
            hata = str(e) or type(e).__name__
        finally:
            QApplication.restoreOverrideCursor()
        if hata:
            QMessageBox.warning(self, baslik, hata)
        return not hata

    def _resim_sor(self, baslik):
        tur = " ".join("*" + u for u in sorted(dosya.UZANTILAR))
        return QFileDialog.getOpenFileName(self, baslik, "", f"Resimler ({tur})")[0]

    def yeni_tuval(self):
        ad, tamam = QInputDialog.getItem(self, "Yeni tuval", "Boyut:", list(TUVALLER), 0, False)
        if tamam and self.birakilabilir():
            w, h = TUVALLER[ad]
            im = bos(w, h)
            im.fill(Qt.white)
            self.belge_ac(w, h, [Katman("Arka plan", w / 2, h / 2, im)], "Yeni tuval")

    def fotograf_ac(self):
        yol = self._resim_sor("Fotoğraf aç")
        if yol and self.birakilabilir():
            self._dene("Açılamadı", lambda: self.resimden_ac(resim_oku(yol), Path(yol).name, yol))

    def proje_ac(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Proje aç", "", "Katman projesi (*.fdk)")
        if yol and self.birakilabilir():
            self._dene("Açılamadı", lambda: self.belge_ac(*proje_oku(yol), Path(yol).name, None, yol))

    def proje_kaydet(self, farkli=False):
        yol = self.proje
        if farkli or not yol:
            ilk = Path(self.kaynak).with_suffix(".fdk") if self.kaynak else Path.home() / "proje.fdk"
            yol, _ = QFileDialog.getSaveFileName(self, "Projeyi kaydet", str(ilk), "Katman projesi (*.fdk)")
            if not yol:
                return False
            yol = yol if yol.lower().endswith(".fdk") else yol + ".fdk"
        self._bekleyeni_yaz()
        if not self._dene("Kaydedilemedi", lambda: proje_yaz(yol, self.s.w, self.s.h, self.s.katmanlar)):
            return False
        self.proje, self.ad, self.kayitli = yol, Path(yol).name, self.sira
        self._yenile()
        self.statusBar().showMessage(f"Kaydedildi: {yol}", 8000)
        return True

    def disa_aktar(self):
        ilk = Path(self.kaynak or Path.home() / "resim")
        tur = ["JPEG (*.jpg)", "PNG, saydamlık korunur (*.png)"]
        saydam = any(k.maske for k in self.s.katmanlar)  # maskeli resim JPEG'de beyaz zemine düşer
        yol, secilen = QFileDialog.getSaveFileName(self, "Dışa aktar", str(ilk.with_name(ilk.stem + "_katmanli" + (".png" if saydam else ".jpg"))),
                                                   ";;".join(tur[::-1] if saydam else tur))
        if not yol:
            return
        if Path(yol).suffix.lower() not in (".jpg", ".jpeg", ".png"):
            yol += ".png" if "png" in secilen else ".jpg"
        if self._dene("Dışa aktarılamadı", lambda: self.resim_yaz(yol)):
            self.statusBar().showMessage(f"Kaydedildi: {yol}", 8000)
            self.bildir(f"✓ Aktarıldı: {Path(yol).name}", Path(yol))

    def resim_yaz(self, yol):
        dosya.kaynak_mi(self.kaynak, yol)
        im = birlestir(self.s.katmanlar, self.s.w, self.s.h).convertToFormat(QImage.Format_RGBA8888)
        r = Image.fromarray(dizi(im)[:, :self.s.w].copy())
        t = io.BytesIO()
        if yol.lower().endswith(".png"):
            r.save(t, "PNG", icc_profile=dosya.SRGB.tobytes())
        else:
            r = Image.alpha_composite(Image.new("RGBA", r.size, "white"), r).convert("RGB")
            r.save(t, "JPEG", quality=93, subsampling=0, icc_profile=dosya.SRGB.tobytes())
        dosya.bayt_yaz(yol, t.getvalue())

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._resim_ekle(e.mimeData().urls()[0].toLocalFile())

    # --- geçmiş ---

    def adim(self):
        """Şu anki durumu geri alınabilir adım olarak saklar. Görüntüler değişene kadar bellekte paylaşılır."""
        self.bekle.stop()
        self.gecmis = self.gecmis[:self.sira + 1] + [([k.kopya() for k in self.s.katmanlar], self.s.aktif, self.s.secim)]
        if self.kayitli > self.sira:
            self.kayitli = self.kayitli if self.sira < 0 else -1  # kaydedilen adım silinen koldaydı
        while len(self.gecmis) > 2 and (len(self.gecmis) > 60 or self._bellek() > BELLEK):
            self.gecmis.pop(0)
            self.kayitli -= 1
        self.sira = len(self.gecmis) - 1
        self._yenile()

    def _bellek(self):
        return (sum({im.cacheKey(): im.sizeInBytes() for d, _, _ in self.gecmis for k in d for im in (k.im, k.maske) if im}.values())
                + sum({id(m): m.nbytes for _, _, m in self.gecmis if m is not None}.values()))

    def _bekleyeni_yaz(self):
        if self.bekle.isActive():
            self.adim()

    def git(self, yon):
        self._bekleyeni_yaz()
        if 0 <= self.sira + yon < len(self.gecmis):
            self.sira += yon
            katmanlar, self.s.aktif, secim = self.gecmis[self.sira]
            self.s.sec(secim)
            self.s.katmanlar = [k.kopya() for k in katmanlar]
            self.s.klon_kaynak = self.s.klon_fark = None
            self._yenile()

    def _islem_bitti(self, ad):
        self.leke_sayisi += ad == "leke"
        self.adim()

    # --- görünüm eşitleme ---

    def _yenile(self):
        s, var = self.s, bool(self.s.w)
        self.liste.blockSignals(True)
        self.liste.clear()
        for k in reversed(s.katmanlar):  # en üstteki katman listenin başında
            r = QPixmap.fromImage(k.im.scaled(32, 24, Qt.KeepAspectRatio)) if k.im else tema.simge("yazi").pixmap(16, 16)
            if k.maske:
                g = k.maske.scaled(r.size())
                r, sol = QPixmap(r.width() * 2 + 4, r.height()), r
                r.fill(Qt.transparent)
                c = QPainter(r)
                c.drawPixmap(0, 0, sol)
                c.drawImage(sol.width() + 4, 0, QImage(g.constBits(), g.width(), g.height(), g.bytesPerLine(), QImage.Format_Grayscale8))
                c.end()
            i = QListWidgetItem(QIcon(r), k.ad)
            i.setFlags(i.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            i.setCheckState(Qt.Checked if k.gorunur else Qt.Unchecked)
            self.liste.addItem(i)
        self.liste.setCurrentRow(len(s.katmanlar) - 1 - s.aktif)
        self.liste.blockSignals(False)
        self._katman_goster()
        for e in self.foto_araclari:
            e.setEnabled(var)
        for e in self.secim_eylem:
            e.setEnabled(s.secim is not None)
        self.panel.setEnabled(var)
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        if var:
            self.setWindowTitle(f"{'' if self.sira == self.kayitli else '* '}{self.ad} - Katman Stüdyosu")
        self._yakinlik_yaz()
        s.update()

    def _katman_goster(self):
        k = self.s.katman()
        if k:
            self.karisim.setCurrentText(k.karisim)
            self.opaklik.yaz(k.opaklik * 100)
        maske = bool(k and k.maske)
        self.maske_ekle_d.setVisible(not maske)
        self.maske_ekle_d.setEnabled(bool(k and k.im))
        self.arka_sil_d.setEnabled(bool(k and k.im))
        self.maske_boya.setVisible(maske)
        self.maske_boya.setChecked(maske and self.s.maskede == self.s.aktif)
        self.maske_sil_d.setVisible(maske)
        for e in self.maske_eylem:
            e.setEnabled(maske)

    def _yakinlik_yaz(self):
        if self.s.w:
            self.yakinlik.setText(f"{self.s.w} x {self.s.h}    %{self.s.olcek() * self.devicePixelRatioF() * 100:.0f}  ")

    def _secildi(self, satir):
        self._bekleyeni_yaz()
        if satir >= 0:
            self.s.aktif = len(self.s.katmanlar) - 1 - satir
            self.s.klon_kaynak = self.s.klon_fark = self.s.maskede = None
            self._katman_goster()
            self.s.update()

    def _oge_degisti(self, oge):
        k = self.s.katmanlar[len(self.s.katmanlar) - 1 - self.liste.row(oge)]
        k.gorunur, k.ad = oge.checkState() == Qt.Checked, oge.text().strip() or k.ad
        self.s.update()
        self.bekle.start()

    def _karisim_yaz(self, ad):
        self.s.katman().karisim = ad
        self.adim()

    def _opaklik_yaz(self, v):
        self.s.katman().opaklik = v / 100
        self.s.update()
        self.bekle.start()

    # --- araç ayarları ---

    def _arac(self, ad):
        self.s.arac = ad
        self.e_arac[ad].setChecked(True)
        self.s.setCursor({"tasi": Qt.SizeAllCursor, "yazi": Qt.IBeamCursor}.get(ad, Qt.CrossCursor))
        self.boy.setEnabled(ad in ("firca", "silgi", "leke", "klon"))
        self.yumusak.setEnabled(ad in ("firca", "silgi", "klon"))
        self.tolerans.setVisible(ad == "degnek")
        self.bitisik.setVisible(ad == "degnek")
        for o in (self.sekil_tur, self.kalinlik, self.dolu):
            o.setVisible(ad == "sekil")
        for o in (self.boy, self.yumusak):
            o.setVisible(ad != "sekil")
        self.statusBar().showMessage(IPUCU[ad])
        self.s.update()

    def _firca(self, **d):
        for k, v in d.items():
            setattr(self.s, k, v)
        self.boy.yaz(self.s.boy)
        self.s.update()

    def _sekil_ayar(self, *_):
        s = self.s
        s.sekil_tur, s.kalinlik, s.dolu = self.sekil_tur.currentData(), self.kalinlik.deger(), self.dolu.isChecked()
        self.dolu.setEnabled(s.sekil_tur in ("dikdortgen", "elips"))

    def _renk_yaz(self, r):
        r = QColor(r.red(), r.green(), r.blue())
        self.s.renk = r
        self.renk.setIcon(renk_simgesi(r.name()))
        self.renk.setText(f"Fırça rengi  {r.name()}")

    def _renk_sec(self):
        r = QColorDialog.getColor(self.s.renk, self, "Fırça rengi")
        if r.isValid():
            self._renk_yaz(r)

    # --- katman işlemleri ---

    def katman_ekle(self, k):
        self._bekleyeni_yaz()
        self.s.aktif += 1
        self.s.katmanlar.insert(self.s.aktif, k)
        self.adim()

    def yeni_katman(self):
        n = len(self.s.katmanlar) + 1
        self.katman_ekle(Katman(f"Katman {n}", self.s.w / 2, self.s.h / 2, bos(self.s.w, self.s.h)))

    def sekil_ekle(self, a, b):
        """Şekil yalnız kendi boyunda bir katman olur; tuval boyunda olsa her ok onlarca megabayt tutardı."""
        s = self.s
        pay = s.kalinlik * 2 + 2
        r = QRectF(a, b).normalized().adjusted(-pay, -pay, pay, pay).toAlignedRect()
        im = bos(r.width(), r.height())
        c = QPainter(im)
        c.setRenderHint(QPainter.Antialiasing)
        c.translate(-r.x(), -r.y())
        sekil_ciz(c, s.sekil_tur, a, b, s.kalinlik, s.dolu, s.renk)
        c.end()
        self.katman_ekle(Katman(self.sekil_tur.currentText(), r.x() + r.width() / 2, r.y() + r.height() / 2, im))

    # --- katman maskesi ---

    def maske_ekle(self):
        k = self.s.katman()
        if not k.im:
            self.statusBar().showMessage("Yazıya maske eklenmez. Önce Katman > Yazıyı resme çevir.", 6000)
            return
        if k.maske:
            self.statusBar().showMessage("Bu katmanın maskesi zaten var.", 5000)
            return
        self._bekleyeni_yaz()
        w, h = k.boyut()
        k.maske = maske_resmi(np.full((h, w), 255, np.uint8) if self.s.secim is None else k.yerel(self.s.secim))
        k.degisti()
        self.s.sec(None)
        self.adim()
        self._maskeyi_boya(True)

    def arka_plan_sil(self):
        k = self.s.katman()
        if not k or not k.im:
            self.statusBar().showMessage("Önce bir resim katmanı seç.", 6000)
            return
        self._bekleyeni_yaz()
        bulunan = []
        if not self._dene("Arka plan silinemedi", lambda: bulunan.append(
                arkaplan.konu_maskesi(cv2.cvtColor(dizi(k.im)[:, :k.im.width()], cv2.COLOR_BGRA2RGB)))):
            return
        if bulunan[0] is None:
            QMessageBox.information(self, "Arka planı sil", "Bu katmanda öne çıkan bir konu bulunamadı. "
                                    "Seçim araçlarıyla konuyu seçip Maske ekle'ye basabilirsin.")
            return
        k.maske = maske_resmi(bulunan[0])
        k.degisti()
        self.adim()
        self.bildir("✓ Arka plan gizlendi. Saydam kaydetmek için PNG seç.")

    def _maskeyi_boya(self, ac):
        self.s.maskede = self.s.aktif if ac else None
        self.maske_boya.setChecked(ac)
        if ac:
            if self.s.arac not in ("firca", "silgi"):
                self._arac("silgi")
            self.statusBar().showMessage("Maske boyanıyor. Silgi: gizler · Fırça: geri getirir", 10000)

    def maske_ters(self):
        k = self.s.katman()
        self._bekleyeni_yaz()
        k.maske = maske_resmi(255 - dizi(k.maske)[:, :k.maske.width()])
        k.degisti()
        self.adim()

    def maske_sil(self):
        self._bekleyeni_yaz()
        self.s.maskede, self.s.katman().maske = None, None
        self.s.katman().degisti()
        self.adim()

    def resim_ekle(self):
        yol = self._resim_sor("Resmi katman olarak ekle")
        if yol:
            self._resim_ekle(yol)

    def _resim_ekle(self, yol):
        def ekle():
            im = resim_oku(yol)
            if not self.s.w:
                self.resimden_ac(im, Path(yol).name, yol)
                return
            k = Katman(Path(yol).stem, self.s.w / 2, self.s.h / 2, im)
            k.olcek = min(1, self.s.w * 0.8 / im.width(), self.s.h * 0.8 / im.height())
            self.katman_ekle(k)
            self._arac("tasi")
        self._dene("Eklenemedi", ekle)

    # --- seçim işlemleri ---

    def secim_yap(self, m):
        self._bekleyeni_yaz()
        self.s.sec(m)
        self.adim()

    def secim_yumusat(self):
        px, tamam = QInputDialog.getInt(self, "Kenarı yumuşat", "Piksel:", 10, 1, 500)
        if tamam:
            self.secim_yap(cv2.GaussianBlur(self.s.secim, (0, 0), px / 2))

    def _secili_alan(self):
        """(katman, katman koordinatında maske, dolu dilim); işlem yapılamıyorsa None."""
        self._bekleyeni_yaz()
        k = self.s._boyanabilir()
        if not k:
            return None
        m = k.yerel(self.s.secim)
        d = kutu(m)
        if d is None:
            self.statusBar().showMessage("Seçim bu katmanın dışında kalıyor.", 5000)
            return None
        return k, m[d], d

    def secim_sil(self):
        alan = self._secili_alan()
        if alan:
            k, m, d = alan
            a = dizi(self.s.hedef(k))[d]
            a[:] = carp(a, 255 - m)
            k.degisti()
            self.adim()

    def secim_doldur(self):
        alan = self._secili_alan()
        if alan:
            k, m, d = alan
            r = self.s.renk
            a = dizi(self.s.hedef(k))[d]
            dolgu = np.full_like(a, (r.blue(), r.green(), r.red(), 255) if a.ndim == 3 else 255)
            a[:] = carp(a, 255 - m) + carp(dolgu, m)
            k.degisti()
            self.adim()

    def secimden_katman(self, kes=False):
        """Seçili alanı kendi boyunda yeni katman yapar; ekrandaki yeri değişmez."""
        alan = self._secili_alan()
        if not alan:
            return
        k, m, d = alan
        a = dizi(k.im)[d]
        parca = carp(a, m)
        if k.maske:
            parca = carp(parca, dizi(k.maske)[d])
        if not parca[..., 3].any():
            self.statusBar().showMessage("Seçili katman burada boş. Sağdaki listeden başka katman seç.", 6000)
            return
        h, w = m.shape
        y = k.kopya()
        orta = k.matris().map(QPointF(d[1].start + w / 2, d[0].start + h / 2))
        y.ad, y.x, y.y, y.im = k.ad + " parça", orta.x(), orta.y(), QImage(parca.data, w, h, w * 4, BICIM).copy()
        y.maske = None
        y.degisti()
        if kes:
            a[:] = carp(a, 255 - m)
            k.degisti()
        self.s.sec(None)
        self.katman_ekle(y)
        self._arac("tasi")

    def cogalt(self):
        if self.s.secim is not None:
            self.secimden_katman()
            return
        k = self.s.katman().kopya()
        k.ad += " kopya"
        self.katman_ekle(k)

    def sil(self):
        if len(self.s.katmanlar) < 2:
            self.statusBar().showMessage("Son katman silinemez.", 5000)
            return
        self._bekleyeni_yaz()
        del self.s.katmanlar[self.s.aktif]
        self.s.aktif = max(0, self.s.aktif - 1)
        self.adim()

    def sirala(self, yon):
        s, j = self.s, self.s.aktif + yon
        if 0 <= j < len(s.katmanlar):
            self._bekleyeni_yaz()
            s.katmanlar[s.aktif], s.katmanlar[j] = s.katmanlar[j], s.katmanlar[s.aktif]
            s.aktif = j
            self.adim()

    def alta_birlestir(self):
        s = self.s
        if s.aktif < 1:
            self.statusBar().showMessage("Bunun altında katman yok.", 5000)
            return
        self._bekleyeni_yaz()
        ust, alt = s.katmanlar[s.aktif], s.katmanlar[s.aktif - 1]
        if not (ust.gorunur and alt.gorunur):
            self.statusBar().showMessage("Gizli katman birleştirilemez. Önce görünür yap.", 5000)
            return
        k = Katman(alt.ad, s.w / 2, s.h / 2)
        k.karisim = alt.karisim
        a = alt.kopya()
        a.karisim = "Normal"
        k.im = birlestir([a, ust], s.w, s.h)
        s.katmanlar[s.aktif - 1:s.aktif + 1] = [k]
        s.aktif -= 1
        self.adim()

    def resme_cevir(self):
        k = self.s.katman()
        if not k.yazi:
            self.statusBar().showMessage("Bu zaten bir resim katmanı.", 5000)
            return
        d = k.kopya()
        d.opaklik, d.karisim, d.gorunur = 1.0, "Normal", True
        k.im, k.yazi = birlestir([d], self.s.w, self.s.h), None
        k.x, k.y, k.olcek, k.aci = self.s.w / 2, self.s.h / 2, 1.0, 0.0
        self.adim()

    def ayna(self, yatay):
        k = self.s.katman()
        if not k.im:
            self.statusBar().showMessage("Önce yazıyı resme çevir.", 5000)
            return
        k.im = k.im.mirrored(yatay, not yatay)
        k.maske = k.maske and k.maske.mirrored(yatay, not yatay)
        k.degisti()
        self.adim()

    def konum_sifirla(self):
        k = self.s.katman()
        k.x, k.y, k.olcek, k.aci = self.s.w / 2, self.s.h / 2, 1.0, 0.0
        self.adim()

    def _yazi_tikla(self, q):
        for i in reversed(range(len(self.s.katmanlar))):
            k = self.s.katmanlar[i]
            if k.yazi and k.gorunur and QRectF(0, 0, *k.boyut()).contains(k.matris().inverted()[0].map(q)):
                self.s.aktif = i
                self._yazi_duzenle(k)
                return
        d = YaziPenceresi(self, {"metin": "Yazı", "font": "Segoe UI", "boy": max(12, round(self.s.h / 12)),
                                 "renk": self.s.renk.name(), "kalin": True, "italik": False})
        if d.exec_() == QDialog.Accepted and d.deger()["metin"]:
            self.yazi_ekle(d.deger(), q)

    def yazi_ekle(self, y, q):
        self.katman_ekle(Katman(y["metin"].split("\n")[0][:24], q.x(), q.y(), yazi=y))
        self._arac("tasi")

    def _yazi_duzenle(self, k):
        if not k.yazi:
            self.statusBar().showMessage("Seçili katman yazı değil.", 5000)
            return
        d = YaziPenceresi(self, k.yazi)
        if d.exec_() == QDialog.Accepted and d.deger()["metin"]:
            k.yazi = d.deger()
            k.degisti()
            k.ad = k.yazi["metin"].split("\n")[0][:24]
            self.adim()

    def egitim(self):
        from egitim import studyo_egitimi
        studyo_egitimi(self)

    def closeEvent(self, e):
        if self.birakilabilir():
            # Geçmiş yüzlerce MB tutabilir; pencere kapanınca bırak.
            self.s.sec(None)
            self.s.w = self.s.h = 0
            self.s.katmanlar, self.gecmis, self.sira, self.kayitli = [], [], 0, 0
            self.setWindowTitle("Katman Stüdyosu")
            self._yenile()
            e.accept()
        else:
            e.ignore()
