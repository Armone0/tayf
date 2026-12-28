# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tepegöz'ün yazıları: videonun üstüne çizilen başlık ve altyazılar, hareketleri, SRT dosyası.

Yazının yeri ve boyu görüntünün oranıdır (0 ile 1 arası); önizleme ve dışa aktarma aynı kare() yolundan geçer."""
import math
import re
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath

FONT = "Montserrat"
ZEMINLER = {"yok": "Yok", "golge": "Gölge", "cizgi": "Kenar çizgisi", "kutu": "Kutu"}
HAREKETLER = {"yok": "Yok", "belir": "Yavaşça belirme", "kay": "Alttan kayma", "buyu": "Büyüyerek gelme", "daktilo": "Harf harf yazılma"}
BICIM = {"font": FONT, "boy": 0.09, "x": 0.5, "y": 0.5, "renk": "#ffffff", "kalin": True, "zemin": "golge", "zemin_renk": "#000000", "hareket": "belir"}
HAZIR = {
    "Başlık": {},
    "Alt bant": {"boy": 0.05, "x": 0.25, "y": 0.84, "zemin": "kutu", "zemin_renk": "#1f6f78", "hareket": "kay"},
    "Büyük vurgu": {"font": "Bebas Neue", "boy": 0.2, "kalin": False, "renk": "#ffd34d", "zemin": "cizgi", "hareket": "buyu"},
    "El yazısı": {"font": "Caveat", "boy": 0.13, "zemin": "golge", "hareket": "daktilo"},
    "Altyazı": {"boy": 0.052, "y": 0.9, "kalin": False, "zemin": "kutu", "hareket": "yok"},
}
GIRIS = 0.4  # giriş ve çıkış hareketinin süresi, saniye
EN_COK_EN = 0.9  # yazı görüntünün bu kadarına sığacak biçimde alt satıra geçer


def _satirlar(yazi, olcu, en):
    """Yazıyı en genişliğine sığan satırlara böler."""
    L = []
    for parca in yazi.split("\n"):
        satir = ""
        for soz in parca.split(" "):
            yeni = f"{satir} {soz}" if satir else soz
            if satir and olcu.horizontalAdvance(yeni) > en:
                L.append(satir)
                yeni = soz
            satir = yeni
        L.append(satir)
    return L


def _olc(y, en, boy):
    """(yazı tipi, ölçüsü, satırlar, kutunun eni, boyu); piksel."""
    f = QFont(y["font"])
    f.setPixelSize(max(4, round(y["boy"] * min(en, boy))))
    f.setBold(y["kalin"])
    f.setHintingPreference(QFont.PreferNoHinting)  # küçük önizlemede satır başka yerden bölünmesin
    o = QFontMetricsF(f)
    L = _satirlar(y["yazi"], o, en * EN_COK_EN)
    return f, o, L, max(o.horizontalAdvance(s) for s in L), o.lineSpacing() * (len(L) - 1) + o.ascent() + o.descent()


def kutu(y, en, boy):
    """Yazının görüntüdeki yeri, 0 ile 1 arası oranla."""
    _, o, _, w, h = _olc(y, en, boy)
    w, h = w + o.height() * 0.6, h + o.height() * 0.2
    return QRectF(y["x"] - w / en / 2, y["y"] - h / boy / 2, w / en, h / boy)


def ciz(y, en, boy, harf=None):
    """Yazının resmi (önceden çarpılmış BGRA) ve sol üst köşesi. harf: yalnız ilk harfleri çizilir, satırların yeri değişmez."""
    f, o, L, w, h = _olc(y, en, boy)
    pay = math.ceil(o.height() * 0.45)
    W, H = math.ceil(w) + 2 * pay, math.ceil(h) + 2 * pay
    im = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    c = QPainter(im)
    c.setRenderHint(QPainter.Antialiasing)
    c.setPen(Qt.NoPen)
    yol, kalan = QPainterPath(), harf
    for i, s in enumerate(L):
        x = (W - o.horizontalAdvance(s)) / 2
        if kalan is not None:
            s, kalan = s[:kalan], max(0, kalan - len(s))
        yol.addText(QPointF(x, pay + o.ascent() + i * o.lineSpacing()), f, s)
    yol.setFillRule(Qt.WindingFill)
    zr = QColor(y["zemin_renk"])
    if y["zemin"] == "kutu":
        zr.setAlphaF(0.72)
        c.setBrush(zr)
        c.drawRoundedRect(QRectF(pay * 0.33, pay * 0.78, W - pay * 0.66, H - pay * 1.56), o.height() * 0.14, o.height() * 0.14)
    elif y["zemin"] == "cizgi":
        c.strokePath(yol, _kalem(zr, o.height() * 0.11))
    elif y["zemin"] == "golge":
        k = o.height() * 0.045
        zr.setAlphaF(0.75)
        c.fillPath(yol.translated(k, k), zr)
        c.end()
        a = _dizi(im)
        cv2.GaussianBlur(a, (0, 0), max(0.5, k), dst=a)
        c = QPainter(im)
        c.setRenderHint(QPainter.Antialiasing)
    c.fillPath(yol, QColor(y["renk"]))
    c.end()
    return _dizi(im).copy(), y["x"] * en - W / 2, y["y"] * boy - H / 2


def _kalem(renk, kalinlik):
    from PyQt5.QtGui import QPen
    return QPen(renk, kalinlik, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def _dizi(im):
    b = im.bits()
    b.setsize(im.sizeInBytes())
    return np.frombuffer(b, np.uint8).reshape(im.height(), im.width(), 4)


def bindir(alt, ust, x, y, guc=1.0):
    """Önceden çarpılmış BGRA resmi alt resmin üstüne koyar; taşan yeri kesilir."""
    x, y = round(x), round(y)
    h, w = alt.shape[:2]
    a, b, c, d = max(0, x), max(0, y), min(w, x + ust.shape[1]), min(h, y + ust.shape[0])
    if a >= c or b >= d or guc <= 0:
        return
    u = ust[b - y:d - y, a - x:c - x]
    if guc < 1:
        u = cv2.convertScaleAbs(u, alpha=guc)
    yer = alt[b:d, a:c]
    ters = cv2.cvtColor(255 - u[..., 3], cv2.COLOR_GRAY2BGRA)
    yer[:] = cv2.add(cv2.multiply(yer, ters, scale=1 / 255), u)


class Yazici:
    """Yazıları karelere işler; çizilmiş yazıyı saklar."""

    def __init__(self, en, boy):
        self.en, self.boy, self.saklanan = en, boy, {}

    def _resim(self, y, harf):
        ad = harf, *(y[a] for a in ("yazi", *BICIM) if a not in ("x", "y"))
        if ad not in self.saklanan:
            while len(self.saklanan) >= 24:
                self.saklanan.pop(next(iter(self.saklanan)))
            self.saklanan[ad] = ciz(y, self.en, self.boy, harf)[0]
        return self.saklanan[ad]

    def isle(self, im, y, i, fps):
        """i: yazının kaçıncı karesi. im'in üstüne yazar."""
        if not y["yazi"].strip():
            return
        sure = max(1, min(round(GIRIS * fps), y["kare"] // 3))
        g = min(1.0, (i + 1) / sure, (y["kare"] - i) / sure) if y["hareket"] != "yok" else 1.0
        g = 1 - (1 - g) ** 3  # hızlı başlar, yumuşak durur
        harf = None
        if y["hareket"] == "daktilo":
            harf = math.ceil((i + 1) / fps * 18)  # saniyede 18 harf; kısa yazıda sonuna yetişecek kadar hızlı
            harf = max(harf, math.ceil((i + 1) / max(1, y["kare"] * 0.6) * len(y["yazi"])))
            harf = None if harf >= len(y["yazi"]) else harf
            g = min(1.0, (y["kare"] - i) / sure)
        r = self._resim(y, harf)
        x, z = y["x"] * self.en - r.shape[1] / 2, y["y"] * self.boy - r.shape[0] / 2
        if y["hareket"] == "kay":
            z += (1 - g) * self.boy * 0.06
        elif y["hareket"] == "buyu" and g < 1:
            o = 0.6 + 0.4 * g
            h, w = r.shape[:2]
            r = cv2.resize(r, (max(1, round(w * o)), max(1, round(h * o))), interpolation=cv2.INTER_AREA)
            x, z = x + (w - r.shape[1]) / 2, z + (h - r.shape[0]) / 2
        if y["anahtar"]:  # yavaş kayarken bir piksel bir piksel zıplamasın; resmin çevresi boştur
            r = cv2.warpAffine(r, np.array([[1, 0, x % 1], [0, 1, z % 1]]), (r.shape[1] + 1, r.shape[0] + 1))
            x, z = math.floor(x), math.floor(z)
        bindir(im, r, x, z, g)


# ---------- SRT ----------

def _an(s):
    a, b, c, d = s
    return int(a or 0) * 3600 + int(b) * 60 + int(c) + int(d.ljust(3, "0")) / 1000


def srt_oku(yol):
    """[(başlangıç saniyesi, bitiş, yazı)]; SRT ve WebVTT. Satır yoksa ValueError."""
    b = Path(yol).read_bytes()
    for kod in ("utf-16",) if b[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1254"):
        try:
            m = b.decode(kod)
            break
        except UnicodeDecodeError:
            pass
    else:
        raise ValueError("Altyazı dosyası okunamadı.")
    L = []
    an = r"(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})"
    for blok in re.split(r"\n\s*\n", m.replace("\r\n", "\n").replace("\r", "\n")):
        z = re.search(an + r"\s*-->\s*" + an + r".*", blok)
        if z:
            yazi = re.sub(r"<[^>]*>|\{\\[^}]*\}", "", blok[z.end():]).strip()
            a, c = _an(z.groups()[:4]), _an(z.groups()[4:])
            if yazi and c > a:
                L.append((a, c, yazi))
    if not L:
        raise ValueError("Bu dosyada altyazı bulunamadı.")
    return sorted(L)


def srt_yaz(yol, L):
    def an(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    Path(yol).write_text("\n".join(f"{i}\n{an(a)} --> {an(b)}\n{y}\n" for i, (a, b, y) in enumerate(sorted(L), 1)), encoding="utf-8-sig", newline="\r\n")
