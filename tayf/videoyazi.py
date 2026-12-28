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
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPolygonF

FONT = "Montserrat"
ZEMINLER = {"yok": "Yok", "golge": "Gölge", "cizgi": "Kenar çizgisi", "kutu": "Kutu"}
HAREKETLER = {"yok": "Yok", "belir": "Yavaşça belirme", "kay": "Alttan kayma", "buyu": "Büyüyerek gelme", "daktilo": "Harf harf yazılma", "sozcuk": "Sözcük sözcük", "zipla": "Zıplayarak gelme", "soldan": "Soldan girme", "sagdan": "Sağdan girme", "ustten": "Üstten düşme",
              "don": "Dönerek gelme", "bulanik": "Bulanıktan netleşme", "ac": "Soldan sağa açılma"}
HIZALAR = {"orta": "Ortala", "sol": "Sola yasla", "sag": "Sağa yasla"}
SEKILLER = {"dikdortgen": "Dikdörtgen", "yuvarlak": "Yuvarlak köşeli", "daire": "Daire", "ucgen": "Üçgen", "ok": "Ok", "yildiz": "Yıldız", "balon": "Konuşma balonu"}
BICIM = {"font": FONT, "boy": 0.09, "x": 0.5, "y": 0.5, "renk": "#ffffff", "kalin": True, "zemin": "golge", "zemin_renk": "#000000", "hareket": "belir",
         "cikis": "ayni", "aci": 0.0, "opak": 1.0, "aralik": 0, "hiza": "orta", "sekil": "", "en": 0.3}  # sekil: yazı yerine şekil; en, boy: görüntünün kısa kenarının oranı
HAZIR = {
    "Başlık": {},
    "Alt bant": {"boy": 0.05, "x": 0.25, "y": 0.84, "zemin": "kutu", "zemin_renk": "#1f6f78", "hareket": "kay"},
    "Büyük vurgu": {"font": "Bebas Neue", "boy": 0.2, "kalin": False, "renk": "#ffd34d", "zemin": "cizgi", "hareket": "buyu"},
    "El yazısı": {"font": "Caveat", "boy": 0.13, "zemin": "golge", "hareket": "daktilo"},
    "Altyazı": {"boy": 0.052, "y": 0.9, "kalin": False, "zemin": "kutu", "hareket": "yok"},
}
_ALT = {"zemin": "yok", "hareket": "ac"}
# Hazır başlıklar: (yazı, biçim, kaç saniye sonra geldiği). "_sol": görüntünün solundan uzaklığı.
BASLIKLAR = {
    "Açılış başlığı": [("", {**_ALT, "sekil": "dikdortgen", "en": 0.5, "boy": 0.008, "y": 0.56, "renk": "#ffd34d"}, 0.2), ("Videonun adı", {"boy": 0.13, "y": 0.46, "hareket": "kay"}, 0),
                       ("Kısa bir açıklama", {"boy": 0.045, "y": 0.63, "kalin": False, "hareket": "belir"}, 0.4)],
    "İsim ve görev": [("", {**_ALT, "sekil": "dikdortgen", "en": 0.012, "boy": 0.14, "y": 0.83, "_sol": 0.06, "renk": "#ffd34d"}, 0), ("Ad Soyad", {"boy": 0.062, "y": 0.8, "_sol": 0.075, "hareket": "soldan"}, 0.1),
                      ("Görevi", {"boy": 0.04, "y": 0.87, "_sol": 0.075, "kalin": False, "hareket": "soldan"}, 0.25)],
    "Yer ve tarih": [("KAPADOKYA", {"boy": 0.05, "y": 0.86, "_sol": 0.05, "aralik": 25, "hareket": "daktilo"}, 0), ("Ağustos 2026", {"boy": 0.035, "y": 0.92, "_sol": 0.05, "kalin": False, "hareket": "belir"}, 0.6)],
    "Bölüm": [("", {**_ALT, "sekil": "daire", "en": 0.26, "boy": 0.26, "y": 0.4, "renk": "#1f6f78", "hareket": "zipla"}, 0), ("1", {"boy": 0.16, "y": 0.4, "zemin": "yok", "hareket": "zipla"}, 0.15),
              ("Bölümün adı", {"boy": 0.07, "y": 0.62, "hareket": "kay"}, 0.3)],
    "Çağrı düğmesi": [("", {**_ALT, "sekil": "yuvarlak", "en": 0.5, "boy": 0.13, "y": 0.85, "renk": "#e0453a", "zemin": "golge", "hareket": "zipla"}, 0), ("Takip et", {"boy": 0.06, "y": 0.85, "zemin": "yok", "hareket": "zipla"}, 0.1)],
    "Alıntı": [("“", {"boy": 0.3, "y": 0.34, "renk": "#ffd34d", "zemin": "yok", "hareket": "belir"}, 0), ("Akılda kalmasını istediğin söz", {"font": "Caveat", "boy": 0.11, "y": 0.5, "hareket": "sozcuk"}, 0.2),
               ("Söyleyen", {"boy": 0.04, "y": 0.66, "kalin": False, "hareket": "belir"}, 1.0)],
    "Bitiş": [("İzlediğin için teşekkürler", {"boy": 0.085, "y": 0.45, "hareket": "bulanik"}, 0), ("", {**_ALT, "sekil": "dikdortgen", "en": 0.35, "boy": 0.006, "y": 0.54, "renk": "#ffd34d"}, 0.3),
              ("Yeni videoda görüşürüz", {"boy": 0.045, "y": 0.6, "kalin": False, "hareket": "belir"}, 0.5)],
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
    f.setLetterSpacing(QFont.PercentageSpacing, 100 + y["aralik"])
    f.setHintingPreference(QFont.PreferNoHinting)  # küçük önizlemede satır başka yerden bölünmesin
    o = QFontMetricsF(f)
    L = _satirlar(y["yazi"], o, en * EN_COK_EN)
    return f, o, L, max(o.horizontalAdvance(s) for s in L), o.lineSpacing() * (len(L) - 1) + o.ascent() + o.descent()


def kutu(y, en, boy):
    """Yazının görüntüdeki yeri, 0 ile 1 arası oranla."""
    if y["sekil"]:
        w, h = (y[a] * min(en, boy) for a in ("en", "boy"))
    else:
        _, o, _, w, h = _olc(y, en, boy)
        w, h = w + o.height() * 0.6, h + o.height() * 0.2
    return QRectF(y["x"] - w / en / 2, y["y"] - h / boy / 2, w / en, h / boy)


def sola_daya(y, sol, en, boy):
    """Harflerin ya da şeklin sol kenarı görüntünün sol oranında dursun diye gereken x."""
    return sol + (y["en"] * min(en, boy) if y["sekil"] else _olc(y, en, boy)[3]) / en / 2


def koseler(y, en, boy):
    """Yazının ya da şeklin dört köşesi, dönüşüyle; görüntünün oranıyla."""
    k, r = kutu(y, en, boy), math.radians(y["aci"])
    c, s, w, h = math.cos(r), math.sin(r), k.width() * en / 2, k.height() * boy / 2
    return [(y["x"] + (a * w * c - b * h * s) / en, y["y"] + (a * w * s + b * h * c) / boy) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _sekil(tur, w, h):
    """w×h kutuyu dolduran şekil."""
    y = QPainterPath()
    if tur == "daire":
        y.addEllipse(QRectF(0, 0, w, h))
    elif tur == "yuvarlak":
        y.addRoundedRect(QRectF(0, 0, w, h), min(w, h) * 0.25, min(w, h) * 0.25)
    elif tur == "balon":
        y.addRoundedRect(QRectF(0, 0, w, h * 0.8), min(w, h) * 0.2, min(w, h) * 0.2)
        u = QPainterPath()
        u.addPolygon(QPolygonF([QPointF(w * 0.2, h * 0.75), QPointF(w * 0.42, h * 0.75), QPointF(w * 0.18, h)]))
        u.closeSubpath()
        y = y.united(u)
    else:
        yildiz = [(0.5 + math.sin(i * math.pi / 5) * (0.5 if i % 2 == 0 else 0.2), 0.5 - math.cos(i * math.pi / 5) * (0.5 if i % 2 == 0 else 0.2)) for i in range(10)]
        L = {"ucgen": [(0.5, 0), (1, 1), (0, 1)], "ok": [(0, 0.3), (0.6, 0.3), (0.6, 0), (1, 0.5), (0.6, 1), (0.6, 0.7), (0, 0.7)], "yildiz": yildiz}.get(tur, [(0, 0), (1, 0), (1, 1), (0, 1)])
        y.addPolygon(QPolygonF([QPointF(a * w, b * h) for a, b in L]))
        y.closeSubpath()
    return y


def ciz(y, en, boy, harf=None):
    """Yazının resmi (önceden çarpılmış BGRA) ve sol üst köşesi. harf: yalnız ilk harfleri çizilir, satırların yeri değişmez."""
    if y["sekil"]:
        w, h = (max(1.0, y[a] * min(en, boy)) for a in ("en", "boy"))
        cizgi = min(w, h) * 0.05  # kenar çizgisi ve gölge
        pay = math.ceil(cizgi * 3) + 2
    else:
        f, o, L, w, h = _olc(y, en, boy)
        cizgi, pay = o.height() * 0.11, math.ceil(o.height() * 0.45)
    W, H = math.ceil(w) + 2 * pay, math.ceil(h) + 2 * pay
    im = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    c = QPainter(im)
    c.setRenderHint(QPainter.Antialiasing)
    c.setPen(Qt.NoPen)
    yol, kalan = _sekil(y["sekil"], w, h).translated((W - w) / 2, (H - h) / 2) if y["sekil"] else QPainterPath(), harf
    for i, s in enumerate([] if y["sekil"] else L):
        x = {"sol": pay, "sag": W - pay - o.horizontalAdvance(s)}.get(y["hiza"], (W - o.horizontalAdvance(s)) / 2)
        if kalan is not None:
            s, kalan = s[:kalan], max(0, kalan - len(s))
        yol.addText(QPointF(x, pay + o.ascent() + i * o.lineSpacing()), f, s)
    yol.setFillRule(Qt.WindingFill)
    zr = QColor(y["zemin_renk"])
    if y["zemin"] == "kutu" and not y["sekil"]:
        zr.setAlphaF(0.72)
        c.setBrush(zr)
        c.drawRoundedRect(QRectF(pay * 0.33, pay * 0.78, W - pay * 0.66, H - pay * 1.56), o.height() * 0.14, o.height() * 0.14)
    elif y["zemin"] == "cizgi":
        c.strokePath(yol, _kalem(zr, cizgi * 2 if y["sekil"] else cizgi))
    elif y["zemin"] == "golge":
        k = cizgi * 0.41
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
        ad = harf, *(y[a] for a in ("yazi", *BICIM) if a not in ("x", "y", "aci", "opak", "hareket", "cikis"))
        if ad not in self.saklanan:
            while len(self.saklanan) >= 24:
                self.saklanan.pop(next(iter(self.saklanan)))
            self.saklanan[ad] = ciz(y, self.en, self.boy, harf)[0]
        return self.saklanan[ad]

    def isle(self, im, y, i, fps):
        """i: yazının kaçıncı karesi. im'in üstüne yazar."""
        if not (y["yazi"].strip() or y["sekil"]):
            return
        sure = max(1, min(round(GIRIS * fps), y["kare"] // 3))
        gir, cik, tur, harf = (i + 1) / sure, (y["kare"] - i) / sure, y["hareket"], None
        if tur in ("daktilo", "sozcuk"):
            harf = math.ceil((i + 1) / fps * 18)  # saniyede 18 harf; kısa yazıda sonuna yetişecek kadar hızlı
            harf = max(harf, math.ceil((i + 1) / max(1, y["kare"] * 0.6) * len(y["yazi"])))
            if tur == "sozcuk":  # başlayan sözcük bütünüyle görünür
                harf = next((j for j in range(harf, len(y["yazi"])) if y["yazi"][j].isspace()), len(y["yazi"]))
            harf = None if harf >= len(y["yazi"]) or y["sekil"] else harf
            gir = 1 if tur == "daktilo" else gir
        if cik < gir and y["cikis"] != "ayni":
            tur = y["cikis"]
        g = min(1.0, gir, cik) if tur != "yok" else 1.0
        n = 1 - g
        g = 1 - n ** 3 if tur != "daktilo" else g  # hızlı başlar, yumuşak durur
        r = self._resim(y, harf)
        x, z = y["x"] * self.en - r.shape[1] / 2, y["y"] * self.boy - r.shape[0] / 2
        o, aci, guc = 1.0, y["aci"], g
        if tur == "kay":
            z += (1 - g) * self.boy * 0.06
        elif tur == "buyu":
            o = 0.6 + 0.4 * g
        elif tur == "zipla":
            o, guc = max(0.05, 1 - 2.7 * n ** 3 + 1.7 * n ** 2 if n else 1.0), min(1.0, (1 - n) * 4)
        elif tur == "don":
            o, aci = 0.5 + 0.5 * g, aci - 90 * (1 - g)
        elif tur in ("soldan", "sagdan", "ustten"):
            guc = 1.0
            x += {"soldan": -(x + r.shape[1]), "sagdan": self.en - x}.get(tur, 0) * (1 - g)
            z -= (z + r.shape[0]) * (1 - g) if tur == "ustten" else 0
        elif tur == "bulanik" and n:
            r = cv2.GaussianBlur(r, (0, 0), max(0.3, n * min(self.en, self.boy) * 0.02))
        elif tur == "ac" and n:
            guc = 1.0
            w = r.shape[1]
            r = r.copy()
            r[:, round(w * g):] = 0
        if o != 1 or aci % 360:
            h, w = r.shape[:2]
            c, s = abs(math.cos(math.radians(aci))) * o, abs(math.sin(math.radians(aci))) * o
            W, H = math.ceil(w * c + h * s) + 2, math.ceil(w * s + h * c) + 2
            m = cv2.getRotationMatrix2D((w / 2 - 0.5, h / 2 - 0.5), -aci, o)
            m[:, 2] += (W - w) / 2, (H - h) / 2
            if o < 0.6:  # çok küçülünce kenarı pürüzlenmesin
                r = cv2.blur(r, (max(1, round(0.5 / o)),) * 2)
            r = cv2.warpAffine(r, m, (W, H), flags=cv2.INTER_LINEAR)
            x, z = x + (w - W) / 2, z + (h - H) / 2
        g = guc * y["opak"]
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
