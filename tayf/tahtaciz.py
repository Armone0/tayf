# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana: beyaz tahta penceresi. Hesabı tahta.py'dedir."""
import base64
import math
import os
import random
import time
from functools import lru_cache
from pathlib import Path

import cv2
from PyQt5.QtCore import QBuffer, QByteArray, QEvent, QMarginsF, QMimeData, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QColor, QCursor, QDesktopServices, QFont, QFontMetricsF, QIcon, QImage, QImageReader, QKeySequence, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen, QPixmap, QPolygonF, QTransform
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout,
                             QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QToolBar, QToolButton, QVBoxLayout, QWidget)

import coklu
import dil
import dosya
import gecis
import halka
import kisayol
import tahta as T
import tahtaharita
import tahtasekil
import tahtasunum
import tahtatani
import tema
import yuzen
from duzen import DAGIT, HIZALA
from katman import BICIM, Studyo, _dugmeler
from onizle import Onizleme
from parcalar import AnaPencere, Kaydirici, bos_karti_gizle, kart

ARACLAR = [("sec", "Seç", "V", "Tıkla ya da çevresini çiz. Shift ekler, Alt ile sürükleyince kopyası taşınır. Çift tıkla: içine yaz. Ctrl hizalamayı bırakır."),
           ("kement", "Serbest seçim", "K", "Seçeceklerinin çevresini elle çiz; yarısından çoğu içeride kalan öğeler seçilir. Shift öncekilere ekler."),
           ("el", "Tahtayı kaydır", "H", "Orta tuş ya da boşluk tuşu da kaydırır. Tekerlek yakınlaştırır."),
           None,
           ("kutu", "Kutu", "R", "Sürükle; Shift kare yapar."),
           ("baklava", "Eşkenar dörtgen", "D", "Sürükle; Shift eşit kenarlı yapar."),
           ("elips", "Elips", "O", "Sürükle; Shift daire yapar."),
           ("ok", "Ok", "A", "Bir şekilden ötekine sürükle: ok ikisine bağlanır, şekli taşıyınca peşinden gelir. Tıklaya tıklaya da çizilir, Enter bitirir. Shift düzgün açılarda tutar."),
           ("cizgi", "Çizgi", "L", "Sürükle ya da tıklaya tıklaya çiz; şeklin kenarına yaklaşan uç oraya birleşir ve onunla taşınır. Enter bitirir, başladığın yere tıklarsan kapalı şekil olur. Shift düzgün açılarda tutar. Sonra ortasından bükebilirsin."),
           ("kalem", "Kalem", "P", "Serbest çiz. Sağ tık: renk, kalınlık ve araçlar halka olarak açılır."),
           ("yazi", "Yazı", "T", "Tıkla ve yaz. Şeklin üstüne tıklarsan içine yazar."),
           ("not", "Yapışkan not", "N", "Tıkla ve yaz; sürüklersen boyunu sen verirsin. Yazı uzadıkça büyür, seçiliyken Ctrl + ok tuşu yanına yenisini koyar."),
           ("cerceve", "Çerçeve", "F", "Öğelerin çevresine sürükle: içindekiler çerçeveyle birlikte taşınır, çerçeve seçiliyken yalnız o parça dışa aktarılır. Adına çift tıkla: değiştir."),
           None,
           ("silgi", "Silgi", "E", "Üstünden geçtiğin öğeleri siler.")]
SIMGE = {"sec": "imlec", "elips": "daire"}
ZEMINLER = ("#ffffff", "#faf6ec", "#eef3f1", "#22252b", "#182420")
RESIMLER = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
DOSYALAR = (".tht", ".excalidraw", ".svg", ".svgz")
SVG = (".svg", ".svgz")
ADLAR = {"kutu": "Kutu", "baklava": "Eşkenar dörtgen", "elips": "Elips", "ok": "Ok", "cizgi": "Çizgi", "kalem": "Kalem", "yazi": "Yazı", "resim": "Resim", "cerceve": "Çerçeve", "not": "Yapışkan not"}
NOT_BOYU = 200.0
LISTE_SINIRI = 2000  # öğe listesi bundan kalabalık tahtada yalnız üsttekileri gösterir
KILAVUZ = "#e0447c"
PANO = "application/x-tayf-tahta"
EN_AZ, EN_COK = 0.05, 16.0
# bağlanan dosyalardan yalnız belgeler açılır; tahta başkasından gelebilir, program çalıştırılmaz
BELGELER = {f".{x}" for x in "pdf txt md csv rtf docx xlsx pptx odt ods odp jpg jpeg png gif webp bmp tif tiff heic mp4 mov mkv avi webm mp3 wav flac ogg m4a zip tht excalidraw".split()}
YAPISMA = 14  # ok ve çizgi ucu şeklin kenarına bu kadar piksel kala yapışır
# ayar -> hangi türlerde işe yarar
ILGILI = {"cizgi": (*T.SEKILLER, *T.CIZGILER, "yazi"), "dolgu": T.SEKILLER, "doku": T.SEKILLER, "kalinlik": (*T.SEKILLER, *T.CIZGILER),
          "stil": (*T.SEKILLER, "cizgi", "ok"), "puruz": (*T.SEKILLER, "cizgi", "ok"), "yuvarlak": ("kutu", "baklava", "cizgi", "ok"), "dik": ("ok",), "uc_bas": ("ok",), "uc_son": ("ok",),
          "tip": ("yazi",), "boy": ("yazi",), "hiza": ("yazi",), "dikey": (), "opaklik": tuple(t for t in T.TURLER if t != "cerceve")}
HALKA_ARACLARI = "kalem", "cizgi", "ok", "kutu", "elips", "yazi", "silgi", "sec"
RENK_ADLARI = "Siyah", "Kırmızı", "Turuncu", "Yeşil", "Turkuaz", "Mavi", "Mor"
FOSFORLAR = "#ffe100", "#5cf04a", "#ff5fa8", "#ff9a2e", "#3fd0ff", "#b98cff", "#ff5a4f"
FOSFOR_ADLARI = "Sarı", "Yeşil", "Pembe", "Turuncu", "Mavi", "Mor", "Kırmızı"
FOSFOR_KAT = 6  # fosforlu kalemin izi, aynı kalınlıktaki kalemin bu kadar katı
KALINLIKLAR = (1.0, "İnce", 1), (2.0, "Orta", 2), (4.0, "Kalın", 4), (8.0, "Çok kalın", 7)  # değer, ad, düğmedeki örneğin kalınlığı
YAZILI = "tip", "boy", "hiza", "dikey"  # yazısı olan her öğede işe yarayanlar


DIGER_AYARLAR = {"doku", "opaklik", "puruz", "yuvarlak", "uc_bas", "uc_son", "hiza", "dikey"}  # panelde "Diğer ayarlar"ın içinde
NOT_AYARLARI = "dolgu", *YAZILI


def adi(o):
    return ADLAR["not" if o.kagit else o.tur]


def ilgili(k, o):
    """Ayar bu öğede işe yarıyor mu."""
    if o.kagit:
        return k in NOT_AYARLARI or k in ("cizgi", "opaklik")
    return o.tur != "cerceve" and (o.tur in ILGILI[k] or k in ("dolgu", "doku") and T.kapali(o) or k in ("tip", "boy", "hiza") and bool(o.metin) or k == "dikey" and bool(o.metin) and not T.cizgi_mi(o) and o.tur not in ("yazi", "resim"))


# ---------- çizme ----------

@lru_cache(8192)
def _yol(komutlar):
    y = QPainterPath()
    y.setFillRule(Qt.WindingFill)
    for k in komutlar:
        if k[0] == "M":
            y.moveTo(k[1], k[2])
        elif k[0] == "L":
            y.lineTo(k[1], k[2])
        else:
            y.cubicTo(*k[1:])
    return y


def _font(tip, boy=100):
    f = QFont(T.YAZI_TIPLERI[tip])
    f.setPixelSize(max(1, round(boy)))
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def _satirlar(metin, tip, boy, en):
    """en: satırın sığacağı genişlik, 0 ise satır kendiliğinden bölünmez."""
    fm, k, satirlar = QFontMetricsF(_font(tip)), boy / 100, []
    for s in metin.split("\n"):
        satir = ""
        for i, kelime in enumerate(s.split(" ") if en else [s]):
            aday = f"{satir} {kelime}" if i else kelime
            if en and fm.horizontalAdvance(aday) * k > en:
                if satir:
                    satirlar.append(satir)
                while len(kelime) > 1 and fm.horizontalAdvance(kelime) * k > en:  # satıra sığmayan tek kelime
                    n = next((n for n in range(len(kelime) - 1, 1, -1) if fm.horizontalAdvance(kelime[:n]) * k <= en), 1)
                    satirlar.append(kelime[:n])
                    kelime = kelime[n:]
                aday = kelime
            satir = aday
        satirlar.append(satir)
    return satirlar


@lru_cache(2048)
def yazi_yolu(metin, tip, boy, hiza, en):
    """Yazının yolu, eni ve boyu."""
    f = _font(tip)
    fm, k, satirlar = QFontMetricsF(f), boy / 100, _satirlar(metin, tip, boy, en)
    enler = [fm.horizontalAdvance(s) for s in satirlar]
    w, y = max(enler), QPainterPath()
    y.setFillRule(Qt.WindingFill)
    for i, (s, e) in enumerate(zip(satirlar, enler)):
        y.addText({"sol": 0, "orta": (w - e) / 2, "sag": w - e}[hiza], fm.ascent() + i * fm.height(), f, s)
    return QTransform.fromScale(k, k).map(y), max(w * k, 1.0), len(satirlar) * fm.height() * k


ORAN = {"kutu": 1.0, "elips": 0.72, "baklava": 0.52}  # yazının sığdığı iç kutunun şekle oranı


def _satir_eni(o):
    return o.sarma if o.tur in ("yazi", "cerceve") else max(o.w * ORAN[o.tur] - 16, 12) if o.tur in ORAN else max(o.w * 0.75 - 16, 12) if T.kapali(o) else 260


def _yazi_ust(o, h):
    """h boyundaki yazının şeklin içinde başladığı yer; sığmıyorsa ortada kalır."""
    pay = max(0, (o.h * ORAN.get(o.tur, 0.75) - 16 - h) / 2)
    return (o.h - h) / 2 + {"ust": -pay, "orta": 0, "alt": pay}[o.dikey]


def yazi_yeri(o):
    """Öğenin yazısının (yolu, yeri), kutunun köşesine göre; yazı yoksa None."""
    if not o.metin or o.tur == "resim":
        return None
    en = _satir_eni(o)
    yol, w, h = yazi_yolu(o.metin, o.tip, o.boy, o.hiza, en)
    if o.tur == "yazi":
        return yol, QRectF({"sol": 0, "orta": (o.w - w) / 2, "sag": o.w - w}[o.hiza] if o.sarma else 0, 0, w, h)
    if o.tur == "cerceve":
        return yol, QRectF(2, -h - 2, w, h)
    if T.cizgi_mi(o):
        x, y = T.yol_ortasi(o)
        return yol, QRectF(x - w / 2, y - h / 2, w, h)
    x = {"sol": (o.w - en) / 2, "orta": (o.w - w) / 2, "sag": (o.w + en) / 2 - w}[o.hiza]
    return yol, QRectF(x, _yazi_ust(o, h), w, h)


def sigdir(o):
    """Yazı öğesinin kutusunu yazısına eşitler; şekli, yazısı taşıyorsa aşağı uzatır."""
    if o.tur == "yazi":
        _, w, h = yazi_yolu(o.metin, o.tip, o.boy, o.hiza, o.sarma)
        w = o.sarma or w
        x = {"sol": o.x, "orta": o.x + (o.w - w) / 2, "sag": o.x + o.w - w}[o.hiza]
        return o._replace(x=x, w=w, h=h)
    if o.metin and o.tur in ORAN:
        return o._replace(h=max(o.h, yazi_yolu(o.metin, o.tip, o.boy, o.hiza, _satir_eni(o))[2] / ORAN[o.tur] + 16))
    return o


@lru_cache(64)
def _resim(veri):
    return QImage.fromData(veri)


def _kaynak(o, im):
    """Resmin görünen parçası, pikselle."""
    x0, y0, x1, y1 = o.kirp or (0, 0, 1, 1)
    return QRectF(x0 * im.width(), y0 * im.height(), (x1 - x0) * im.width(), (y1 - y0) * im.height())


def kirpik(o):
    """Öğenin yalnız görünen parçasını taşıyan resim."""
    im = _resim(o.resim)
    return im.copy(_kaynak(o, im).toAlignedRect() & im.rect()) if o.kirp and not im.isNull() else im


def _kalem(v):
    p = QPen(QColor(v.renk), v.kalinlik, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    if v.kesik:
        p.setDashPattern(v.kesik)
    return p


def _yazi_disi(o, r):
    """Okun yazısının altında kalan yeri dışarıda bırakan kırpma alanı."""
    y = QPainterPath()
    y.addRect(QRectF(-200, -200, o.w + 400, o.h + 400))
    y.addRect(r.adjusted(-6, -2, 6, 2))
    return y


def oge_ciz(c, o, yazisiz=False):
    c.save()
    c.translate(o.x + o.w / 2, o.y + o.h / 2)
    c.rotate(o.aci)
    c.translate(-o.w / 2, -o.h / 2)
    c.setOpacity(c.opacity() * o.opaklik)
    if o.tur == "resim":
        im = _resim(o.resim)
        if im.isNull():
            c.fillRect(QRectF(0, 0, o.w, o.h), QColor("#c9c9c9"))
        else:
            c.drawImage(QRectF(0, 0, o.w, o.h), im, _kaynak(o, im))
    yazi = yazi_yeri(o)
    if yazi and T.cizgi_mi(o):
        c.save()
        c.setClipPath(_yazi_disi(o, yazi[1]), Qt.IntersectClip)
    for v in T.cizim(o):
        if v.kalinlik:
            c.strokePath(_yol(v.yol), _kalem(v))
        else:
            c.fillPath(_yol(v.yol), QColor(v.renk))
    if yazi:
        if T.cizgi_mi(o):
            c.restore()
        if not yazisiz:
            c.translate(yazi[1].topLeft())
            c.fillPath(yazi[0], QColor(T.yazi_rengi(o)))
    c.restore()


def _boyali(o):
    """Öğenin ekranda boyayabileceği en geniş alan."""
    x0, y0, x1, y1 = T.kutusu(o)
    p = 30 + o.kalinlik + (260 if o.metin and T.cizgi_mi(o) else 0)
    return _adiyla(o, QRectF(x0 - p, y0 - p, x1 - x0 + 2 * p, y1 - y0 + 2 * p))


def _adiyla(o, r):
    """r'ye çerçevenin üstünde duran, çerçeveden geniş de olabilen adını katar."""
    return r.united(yazi_yeri(o)[1].translated(o.x, o.y).adjusted(-2, -2, 2, 2)) if o.tur == "cerceve" and o.metin else r


KENAR = 24  # dışa aktarılan resimde çizimin çevresindeki boşluk


def kutu_alani(o):
    x0, y0, x1, y1 = T.kutusu(o)
    return QRectF(x0, y0, max(x1 - x0, 1), max(y1 - y0, 1))


def _alan(ogeler):
    x0, y0, x1, y1 = T.kapsam(ogeler)
    p = KENAR + max(o.kalinlik for o in ogeler)
    r = QRectF(x0 - p, y0 - p, x1 - x0 + 2 * p, y1 - y0 + 2 * p)
    for o in ogeler:
        r = _adiyla(o, r)
    return r


def resme(ogeler, zemin=None, kat=1.0, alan=None):
    """Öğeler tek resim olarak; zemin None ise arkası saydamdır. alan verilirse yalnız o parça."""
    r = alan or _alan(ogeler)
    w, h = max(1, round(r.width() * kat)), max(1, round(r.height() * kat))
    if max(w, h) > 16384 or w * h > 120_000_000:
        raise ValueError("Resim bu boyda çok büyük olur. Daha küçük bir boy seç ya da yalnız bir bölümü aktar.")
    im = QImage(w, h, BICIM)
    im.fill(QColor(zemin) if zemin else Qt.transparent)
    c = QPainter(im)
    c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    c.scale(kat, kat)
    c.translate(-r.topLeft())
    for o in ogeler:
        oge_ciz(c, o)
    c.end()
    return im


def _qt_svg(yol):
    L, i = [], 0
    while i < yol.elementCount():
        e = yol.elementAt(i)
        if e.isCurveTo():
            a, b = yol.elementAt(i + 1), yol.elementAt(i + 2)
            L.append(("C", e.x, e.y, a.x, a.y, b.x, b.y))
            i += 3
        else:
            L.append(("M" if e.isMoveTo() else "L", e.x, e.y))
            i += 1
    return T.svg_yolu(L)


def svg(ogeler, zemin=None, alan=None):
    """Yazılar yola çevrilir: yazı tipi olmayan yerde de aynı görünür."""
    r = alan or _alan(ogeler)
    boy = f'{r.width():.2f}" height="{r.height():.2f}'
    L = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{boy}" viewBox="{r.x():.2f} {r.y():.2f} {r.width():.2f} {r.height():.2f}">']
    if zemin:
        L.append(f'<rect x="{r.x():.2f}" y="{r.y():.2f}" width="{boy}" fill="{zemin}"/>')
    for i, o in enumerate(ogeler):
        don = f" rotate({o.aci:.3f} {o.w / 2:.2f} {o.h / 2:.2f})" if o.aci else ""
        L.append(f'<g transform="translate({o.x:.2f} {o.y:.2f}){don}"' + (f' opacity="{o.opaklik:.2f}"' if o.opaklik < 1 else "") + ">")
        if o.resim:
            x, y, w, h = T.butun(o)
            if o.kirp:
                L.append(f'<defs><clipPath id="r{i}"><rect width="{o.w:.2f}" height="{o.h:.2f}"/></clipPath></defs>')
            L.append(f'<g{f' clip-path="url(#r{i})"' if o.kirp else ""}><image x="{x - o.x:.2f}" y="{y - o.y:.2f}" width="{w:.2f}" height="{h:.2f}" preserveAspectRatio="none" xlink:href="data:image/{T.resim_turu(o.resim)};base64,{base64.b64encode(o.resim).decode()}"/></g>')
        yazi, kirp = yazi_yeri(o), ""
        if yazi and T.cizgi_mi(o):
            L.append(f'<defs><clipPath id="k{i}"><path clip-rule="evenodd" d="{_qt_svg(_yazi_disi(o, yazi[1]))}"/></clipPath></defs>')
            kirp = f' clip-path="url(#k{i})"'
        L.append(f"<g{kirp}>")
        for v in T.cizim(o):
            if v.kalinlik:
                kesik = f' stroke-dasharray="{" ".join(f"{x * v.kalinlik:.2f}" for x in v.kesik)}"' if v.kesik else ""
                L.append(f'<path d="{T.svg_yolu(v.yol)}" fill="none" stroke="{v.renk}" stroke-width="{v.kalinlik:.2f}" stroke-linecap="round" stroke-linejoin="round"{kesik}/>')
            else:
                L.append(f'<path d="{T.svg_yolu(v.yol)}" fill="{v.renk}"/>')
        L.append("</g>")
        if yazi:
            L.append(f'<path transform="translate({yazi[1].x():.2f} {yazi[1].y():.2f})" d="{_qt_svg(yazi[0])}" fill="{T.yazi_rengi(o)}"/>')
        L.append("</g>")
    return "\n".join([*L, "</svg>"])


def sirali_cerceveler(b):
    """Çerçeveler okuma sırasıyla: yukarıdan aşağı, aynı hizadakiler soldan sağa."""
    kalan, L = sorted((o for o in b.ogeler if o.tur == "cerceve"), key=lambda o: o.y), []
    while kalan:
        satir = [o for o in kalan if o.y < kalan[0].y + kalan[0].h / 2]
        L += sorted(satir, key=lambda o: o.x)
        kalan = [o for o in kalan if o not in satir]
    return L


def cerceve_ici(b, c):
    return [o for o in b.ogeler if o.id != c.id and QRectF(c.x, c.y, c.w, c.h).intersects(kutu_alani(o))]


def pdf(sayfalar):
    """[(öğeler, zemin, alan)] -> her biri kendi boyunda bir sayfa; çizgiler ve yazılar büyütünce bozulmaz."""
    t = QBuffer()
    t.open(QBuffer.WriteOnly)
    y = QPdfWriter(t)
    y.setCreator("Tayf")
    y.setResolution(960)
    c = QPainter()
    for i, (ogeler, zemin, alan) in enumerate(sayfalar):
        r = alan or _alan(ogeler)
        k = min(1.0, 14400 / max(r.width(), r.height()) / 0.75)  # PDF sayfası en çok 5 metre
        y.setPageSize(QPageSize(QSizeF(r.width(), r.height()) * 0.75 * k, QPageSize.Point, "", QPageSize.ExactMatch))
        y.setPageMargins(QMarginsF(0, 0, 0, 0))
        if i:
            y.newPage()
        elif not c.begin(y):
            raise OSError("PDF oluşturulamadı.")
        c.save()
        c.scale(10 * k, 10 * k)
        c.translate(-r.topLeft())
        c.setClipRect(r)
        if zemin:
            c.fillRect(r.adjusted(-2, -2, 2, 2), QColor(zemin))
        for o in ogeler:
            oge_ciz(c, o)
        c.restore()
    c.end()
    return bytes(t.data())


def excalidraw(ogeler, zemin):
    def yazi(o):
        r = yazi_yeri(o)[1]
        return r.x(), r.y(), r.width(), r.height(), "\n".join(_satirlar(o.metin, o.tip, o.boy, _satir_eni(o)))
    return T.excalidraw_yaz(T.Belge(tuple(ogeler), zemin or "#ffffff"), yazi, lambda o: (_resim(o.resim).width(), _resim(o.resim).height()))


def resim_hazirla(veri):
    """Resim dosyasının baytları -> (tahtaya konacak baytlar, en, boy). Büyük fotoğraf küçültülür ki tahta dosyası şişmesin."""
    t = QBuffer()
    t.setData(QByteArray(veri))
    o = QImageReader(t)
    o.setAutoTransform(True)
    boy = o.size()
    if boy.isValid() and boy.width() * boy.height() > 200_000_000:
        raise ValueError("Resim çok büyük.")
    im = o.read()
    if im.isNull():
        raise ValueError("Resim okunamadı.")
    kucuk = max(im.width(), im.height()) <= 2400 and len(veri) < 4_000_000 and not int(o.transformation())
    if not kucuk or veri[:4] not in (b"\x89PNG", b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1"):
        if max(im.width(), im.height()) > 2400:
            im = im.scaled(2400, 2400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        t = QBuffer()
        t.open(QBuffer.WriteOnly)
        im.save(t, "PNG" if im.hasAlphaChannel() else "JPEG", -1 if im.hasAlphaChannel() else 90)
        veri = bytes(t.data())
    return veri, im.width(), im.height()


def resim_cevir(veri, i):
    """Resmi yatay (i 0) ya da dikey (i 1) aynalar."""
    t = QBuffer()
    t.open(QBuffer.WriteOnly)
    im = QImage.fromData(veri).mirrored(i == 0, i == 1)
    im.save(t, "PNG" if im.hasAlphaChannel() or T.resim_turu(veri) != "jpeg" else "JPEG", 95 if T.resim_turu(veri) == "jpeg" else -1)
    return bytes(t.data()) or veri


# ---------- tuval ----------

class YaziKutusu(QPlainTextEdit):
    """Tahtanın üstünde yazı yazılan kutu; dışına tıklayınca ya da Esc ile, çerçevenin adında Enter ile de biter."""
    bitti = pyqtSignal()

    def __init__(self, tuval, o):
        super().__init__(tuval)
        self.tek = o.tur == "cerceve"  # tek satırlık ad: Enter bitirir
        self.setFrameShape(QPlainTextEdit.NoFrame)
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth if _satir_eni(o) else QPlainTextEdit.NoWrap)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        renk = QColor(T.yazi_rengi(o))
        self.renk, self.boy = f"rgba({renk.red()}, {renk.green()}, {renk.blue()}, {round(255 * o.opaklik)})", 0
        self.boyla(o, tuval.n)
        self.document().setDocumentMargin(0)
        self.setAccessibleName("Yazı")
        self.setPlainText(o.metin)
        self.selectAll()

    def boyla(self, o, n):
        """Yazı tipi biçimden verilir: programın genel biçimi setFont ile verileni ezer, yazı küçük ve düz görünürdü."""
        f = _font(o.tip, max(6, o.boy * n))
        if f.pixelSize() != self.boy:
            self.boy = f.pixelSize()
            self.setFont(f)
            self.setStyleSheet(f"QPlainTextEdit {{ background: transparent; border: 1px dashed {tema.VURGU}; border-radius: 0; padding: 1px; color: {self.renk}; "
                               f"font-family: '{f.family()}'; font-size: {self.boy}px; }}")

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() != Qt.PopupFocusReason:
            self.bitti.emit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape or (e.key() in (Qt.Key_Return, Qt.Key_Enter) and (self.tek or e.modifiers() & Qt.ControlModifier)):
            self.bitti.emit()
        else:
            super().keyPressEvent(e)


class Tahta(QWidget):
    """Sonsuz tahta. kay: görünen yerin sol üst köşesi, n: ekran pikseli / tahta birimi."""
    degisti = pyqtSignal(object, str)  # yeni belge, geçmişte birleştirme anahtarı
    secildi = pyqtSignal()
    durum = pyqtSignal()
    halka_istendi = pyqtSignal(QPointF, bool)  # yeri; fare tuşu basılı mı
    secim_bitti = pyqtSignal()  # serbest seçim yapıldı, Seç aracına dönülür
    baglanti = pyqtSignal(int)  # bağlantı simgesine tıklanan öğenin numarası
    arac_bitti = pyqtSignal()  # şekil çizildi, seçme aracına dönülebilir

    def __init__(self):
        super().__init__()
        self.tekerlek = gecis.Akici(self, lambda adim, yer: self.yakinlas(1.2 ** adim, yer))
        self.b, self.secim, self.arac, self.n, self.kay = None, frozenset(), "sec", 1.0, QPointF(-200, -150)
        self.stil = {"cizgi": T.KOYU, "dolgu": "", "doku": "tarama", "kalinlik": 2.0, "stil": "duz", "puruz": 1, "yuvarlak": True, "dik": False, "opaklik": 1.0,
                     "uc_bas": "", "uc_son": "ok", "tip": "el", "boy": 28.0, "hiza": "orta", "dikey": "orta"}
        self.fosfor, self.obur = False, {"cizgi": FOSFORLAR[0], "kalinlik": 2.0, "opaklik": 0.4}  # kalem fosforlu mu; elde olmayan kalemin ayarları
        self.not_rengi = T.DOLGULAR[1]
        self.duzelt = False  # kalemle çizilen iz düzgün şekle dönsün mü
        self.is_, self.yazan, self.hedef, self.bosluk, self.izgara = None, None, None, False, False  # süren iş; yazılan öğe; okun bağlanacağı öğe
        self.kilavuzlu, self.oturt, self.serbest, self.kilavuz = True, False, False, []  # hizalama açık mı; ızgaraya oturtma; Ctrl basılı; görünen kılavuzlar
        self.kirpma = None  # kırpılan resmin numarası
        self._arka = None, None  # duran öğelerin hazır resmi ve anahtarı
        self._sure, self._kaba, self._istenen = 0, False, None  # baştan çizmenin süresi; yakınlaşırken eski resim büyütülüyor mu
        self._netles = QTimer(self, singleShot=True, interval=120, timeout=self.update)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(300, 200)
        self.setAccessibleName("Tahta")

    # --- görünüm ---

    def yaz(self, b, secim=frozenset()):
        self.b = b
        if self.is_:  # süren iş eski belgenindi
            self.is_, self.hedef, self.kilavuz = None, None, []
            self._imlec()
        self.secim = frozenset(secim) & {o.id for o in b.ogeler} if b else frozenset()
        self.kirpma = self.kirpma if self.secim == {self.kirpma} else None
        self.secildi.emit()
        self.update()

    def tahtada(self, q):
        return q.x() / self.n + self.kay.x(), q.y() / self.n + self.kay.y()

    def ekranda(self, p):
        return QPointF((p[0] - self.kay.x()) * self.n, (p[1] - self.kay.y()) * self.n)

    def yakinlas(self, kat, q=None):
        """kat: çarpan, 0 ise gerçek boy."""
        self.tekerlek.kes()
        q = q or QPointF(self.width() / 2, self.height() / 2)
        p = self.tahtada(q)
        self.n = min(max(self.n * kat, EN_AZ), EN_COK) if kat else 1.0
        self.kay = QPointF(p[0] - q.x() / self.n, p[1] - q.y() / self.n)
        self._gorunum()
        self._kaba = True

    def _gorunum(self):
        self._kaba = False
        if self.yazan:
            self._kutuyu_yerlestir()
        self.durum.emit()
        self.update()

    def sigdir(self, ogeler=None):
        k = T.kapsam(ogeler or (self.b.ogeler if self.b else ()))
        if not k:
            self.n, self.kay = 1.0, QPointF(-self.width() / 2, -self.height() / 2)
        else:
            self.n = min(max(min((self.width() - 80) / max(k[2] - k[0], 1), (self.height() - 80) / max(k[3] - k[1], 1)), EN_AZ), 2.0)
            self.kay = QPointF((k[0] + k[2]) / 2 - self.width() / 2 / self.n, (k[1] + k[3]) / 2 - self.height() / 2 / self.n)
        self._gorunum()

    def goster(self, o):
        """Öğe görünmüyorsa tahtayı ona kaydırır."""
        x0, y0, x1, y1 = T.kutusu(o)
        a, u = self.ekranda((x0, y0)), self.ekranda((x1, y1))
        if not QRectF(self.rect()).adjusted(20, 50, -20, -20).contains(QRectF(a, u)):
            self.kay = QPointF((x0 + x1) / 2 - self.width() / 2 / self.n, (y0 + y1) / 2 - self.height() / 2 / self.n)
            self._gorunum()

    def yapilani_goster(self, ogeler):
        """Yapay zekânın değiştirdikleri: hiçbiri görünmüyorsa tahta onlara kayar, biri bile görünüyorsa kullanıcının baktığı yer bozulmaz."""
        a, u = self.tahtada(self.rect().topLeft()), self.tahtada(self.rect().bottomRight())
        k = T.kapsam(ogeler)
        if len(ogeler) == len(self.b.ogeler) and not (a[0] <= k[0] and a[1] <= k[1] and k[2] <= u[0] and k[3] <= u[1]):
            self.sigdir()  # tahta boştu: çizilenin tamamı görünsün
        elif not any(k[0] < u[0] and k[2] > a[0] and k[1] < u[1] and k[3] > a[1] for k in map(T.kutusu, ogeler)):
            self.sigdir(ogeler)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.oldSize().isValid():  # bakılan yer ortada kalsın
            f = e.oldSize() - e.size()
            self.kay += QPointF(f.width() / 2 / self.n, f.height() / 2 / self.n)
            self._gorunum()

    def secililer(self):
        return [o for o in self.b.ogeler if o.id in self.secim] if self.b else []

    def kopyalanacak(self):
        """Seçililer; çerçeve seçiliyse içindekilerle."""
        idler = self.secim | T.icindekiler(self.b, self.secim) if self.b else ()
        return [o for o in self.b.ogeler if o.id in idler] if self.b else []

    def kilitli(self):
        return any(o.kilitli for o in self.secililer())

    def oge(self, no):
        return next((o for o in self.b.ogeler if o.id == no), None)

    def sec(self, idler):
        if self.b:
            idler = T.grubuyla(self.b, idler)
            S = [o for o in self.b.ogeler if o.id in idler]
            self.secim = frozenset(o.id for o in S if not o.kilitli) or frozenset(o.id for o in S)  # kilitli öğe yalnız tek başına seçilir
            self.kirpma = self.kirpma if self.secim == {self.kirpma} else None
            self.secildi.emit()
            self.update()

    def kirpmaya_basla(self, no):
        self.sec((no,))
        self.kirpma = no
        self.update()

    def kirpmayi_bitir(self):
        acik, self.kirpma = self.kirpma, None
        self.update()
        return acik is not None

    def arac_sec(self, k):
        self.yazmayi_bitir()
        self.cokluyu_bitir()
        self.vazgec()
        self.arac, self.hedef, self.kirpma = k, None, None
        self.fosfor_sec(False)
        if k not in ("sec", "el", "kement") and self.secim:
            self.sec(())
        self._imlec()
        self.update()

    def fosfor_sec(self, v):
        """Kalemle fosforlu kalem arasında geçer; ikisi de kendi rengini, kalınlığını ve opaklığını hatırlar."""
        if v != self.fosfor:
            self.fosfor, eski = v, {k: self.stil[k] for k in self.obur}
            self.stil.update(self.obur)
            self.obur = eski

    def _imlec(self, tut=None):
        if self.bosluk or self.arac == "el" or self.is_ and self.is_["tur"] == "kay":
            self.setCursor(Qt.ClosedHandCursor if self.is_ else Qt.OpenHandCursor)
        elif self.arac == "sec":
            self.setCursor(Qt.ArrowCursor if not tut else Qt.CrossCursor if tut[0] in ("dondur", "nokta", "ara", "kol") else
                           Qt.SizeHorCursor if not tut[2] else Qt.SizeVerCursor if not tut[1] else Qt.SizeFDiagCursor if tut[1] == tut[2] else Qt.SizeBDiagCursor)
        else:
            self.setCursor(Qt.IBeamCursor if self.arac == "yazi" else Qt.CrossCursor)

    # --- çizme ---

    def _duranlar(self):
        """Süren işin değiştirmediği öğeler hazır resimden gelir; kalabalık tahtada sürüklemek takılmaz."""
        eski = {o.id: o for o in self.is_["b0"].ogeler} if self.is_ and "b0" in self.is_ else None
        if eski is None:
            return self.b.ogeler, ()
        duran = tuple(o for o in self.b.ogeler if eski.get(o.id) is o)
        return duran, tuple(o for o in self.b.ogeler if eski.get(o.id) is not o)

    def _ogeleri_ciz(self, c, ogeler, alan=None):
        """alan: ekranın yalnız bu parçasına değen öğeler çizilir."""
        alan = alan or QRectF(self.rect())
        c.save()
        c.scale(self.n, self.n)
        c.translate(-self.kay)
        g = QRectF(QPointF(*self.tahtada(alan.topLeft())), alan.size() / self.n)
        for o in ogeler:
            if g.intersects(_boyali(o)):
                oge_ciz(c, o, bool(self.yazan) and self.yazan["id"] == o.id)
        c.restore()

    def _arka_ciz(self, c, ogeler):
        """Zemini ve duran öğeleri çizer. Kaydırınca ya da birkaç öğe değişince hazır resmin yalnız eksik yerleri yenilenir."""
        dpr = self.devicePixelRatioF()
        anahtar = ogeler, self.b.zemin, self.size(), dpr, self.izgara, self.yazan and self.yazan["id"], self.n, self.kay.x(), self.kay.y()
        p, eski = self._arka
        if eski != anahtar:
            L = self._eksikler(p, eski, anahtar)
            if L is None and self._kaba and self._sure > 0.08 and eski[:6] == anahtar[:6]:  # kalabalık tahtada tekerlek takılmasın: durunca netleşir
                if self._istenen != anahtar:
                    self._istenen = anahtar
                    self._netles.start()
                if self._netles.isActive():
                    c.fillRect(self.rect(), QColor(self.b.zemin))
                    c.setRenderHint(QPainter.SmoothPixmapTransform)
                    c.drawPixmap(QRectF(self.ekranda(eski[7:]), QSizeF(self.size()) * (self.n / eski[6])), p, QRectF(p.rect()))
                    return
            t = time.perf_counter()
            if L is None:
                boy = self.size() * dpr
                if p is None or p.size() != boy:
                    p = QPixmap(boy)
                self._parca_ciz(p, QPointF(), ogeler, dpr)
            else:
                p.setDevicePixelRatio(1)
                k = QPainter(p)
                for r in L:
                    g = self._genis(r, ogeler, dpr) & p.rect()
                    q = QPixmap(g.size())
                    self._parca_ciz(q, QPointF(g.topLeft()), ogeler, dpr)
                    q.setDevicePixelRatio(1)
                    k.drawPixmap(r.topLeft(), q, r.translated(-g.topLeft()))
                k.end()
            p.setDevicePixelRatio(dpr)
            self._arka = p, anahtar
            if L is None:
                self._sure = time.perf_counter() - t
        c.drawPixmap(0, 0, p)

    def _genis(self, r, ogeler, dpr):
        """Qt, resmin kenarında kesilen çizgiyi içeride de biraz farklı çizer; bir pikselden ince taramada fark çizgi boyunca sürer.
        Bu yüzden parça, değdiği ince çizgili öğeler kadar geniş çizilip ortası alınır."""
        k = self.n * dpr
        g, pay = QRectF(QPointF(*self.tahtada(QPointF(r.topLeft()) / dpr)), QSizeF(r.size()) / k), 8
        for o in ogeler:
            if min(o.kalinlik, max(1.2, o.kalinlik * 0.8) if o.dolgu and o.doku != "duz" else 99) * k <= 1 and max(o.w, o.h) * k > pay and g.intersects(_boyali(o)):
                pay = max(o.w, o.h) * k + 8
        pay = math.ceil(min(pay, 240))
        return r.adjusted(-pay, -pay, pay, pay)

    def _parca_ciz(self, p, yer, ogeler, dpr):
        """yer: parçanın sol üstü, fiziksel pikselle."""
        p.setDevicePixelRatio(1)
        p.fill(QColor(self.b.zemin))
        c = QPainter(p)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        c.translate(-yer)
        c.scale(dpr, dpr)
        alan = QRectF(yer / dpr, QSizeF(p.size()) / dpr)
        if self.izgara:
            self._izgara_ciz(c, alan)
        self._ogeleri_ciz(c, ogeler, alan)
        c.end()

    def _eksikler(self, p, eski, yeni):
        """Hazır resmi yeni yerine kaydırır; yeniden çizilecek parçalarını fiziksel pikselle verir. None: baştan çizilmeli."""
        if not eski or eski[1:5] != yeni[1:5] or eski[6] != yeni[6]:
            return None
        k = self.n * yeni[3]
        dx, dy = (eski[7] - yeni[7]) * k, (eski[8] - yeni[8]) * k
        x, y, W, H = round(dx), round(dy), p.width(), p.height()
        if abs(x - dx) > 1e-5 or abs(y - dy) > 1e-5 or abs(x) >= W or abs(y) >= H:  # pikselin arasına denk gelen kaydırma
            return None
        a, b = ({o.id: o for o in v[0]} for v in (eski, yeni))
        fark = {i for i in a.keys() | b.keys() if a.get(i) is not b.get(i)} | ({eski[5], yeni[5]} if eski[5] != yeni[5] else set())
        if [i for i in a if i not in fark] != [i for i in b if i not in fark]:  # sırası değişti
            return None
        L = [QRect(0 if x > 0 else W + x, 0, abs(x), H)] if x else []
        L += [QRect(0, 0 if y > 0 else H + y, W, abs(y))] if y else []
        L = [self._genis(r, yeni[0], yeni[3]) & p.rect() for r in L]  # eski kenarda kesilmiş çizgiler de yenilensin
        D = []
        for o in [v[i] for v in (a, b) for i in fark if i in v]:
            r = _boyali(o)
            r = QRectF((r.x() - yeni[7]) * k, (r.y() - yeni[8]) * k, r.width() * k, r.height() * k).toAlignedRect() & p.rect()
            if not r.isEmpty():
                D.append(r)
        if len(D) > 6:
            hepsi = QRect()
            for r in D:
                hepsi |= r
            D = [hepsi]
        L += [r for i, r in enumerate(D) if not any(q.contains(r) for q in D[:i])]
        if sum(r.width() * r.height() for r in L) > 0.7 * W * H:
            return None
        if x or y:
            p.scroll(x, y, p.rect())
        return L

    def _izgara_ciz(self, c, alan):
        ara = float(T.IZGARA)
        while ara * self.n < 14:
            ara *= 5
        c.setPen(QPen(QColor("#5a606b" if T.koyu_mu(self.b.zemin) else "#c3c8cf"), 2, Qt.SolidLine, Qt.RoundCap))
        x0, y0 = (math.floor(v / ara) for v in self.tahtada(alan.topLeft()))
        for i in range(int(alan.width() / ara / self.n) + 3):
            for j in range(int(alan.height() / ara / self.n) + 3):
                c.drawPoint(self.ekranda(((x0 + i) * ara, (y0 + j) * ara)))

    def paintEvent(self, _):
        c = QPainter(self)
        if not self.b:
            c.fillRect(self.rect(), QColor(tema.PANEL))
            return
        duran, oynayan = self._duranlar()
        self._arka_ciz(c, duran)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self._ogeleri_ciz(c, oynayan)
        if not self.b.ogeler and not self.yazan:
            c.setPen(QColor("#9aa0a8"))
            f = _font("el", 30)
            c.setFont(f)
            c.drawText(self.rect(), int(Qt.AlignCenter), dil.c("Soldan bir araç seç ve çizmeye başla.\nBir şekle çift tıklarsan içine yazarsın."))
        mavi = QColor(tema.VURGU)
        for _, m in self.rozetler():
            c.setPen(QPen(mavi, 1.4))
            c.setBrush(QColor("#ffffff"))
            c.drawEllipse(m, 9, 9)
            c.setPen(QPen(QColor(T.KOYU), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.drawLine(m + QPointF(-3, 3), m + QPointF(3, -3))
            c.drawPolyline(QPolygonF([m + QPointF(-1.5, -3), m + QPointF(3, -3), m + QPointF(3, 1.5)]))
        c.setBrush(Qt.NoBrush)
        if self.hedef and (o := self.oge(self.hedef.id)):
            self._hedef_ciz(c, o)
        c.setPen(QPen(QColor(KILAVUZ), 1))
        for a, u in self.kilavuz:
            a, u = self.ekranda(a), self.ekranda(u)
            c.drawLine(a, u)
            for x in (a, u):
                c.drawLine(x - QPointF(3, 3), x + QPointF(3, 3))
                c.drawLine(x - QPointF(3, -3), x + QPointF(3, -3))
        if self.yazan:
            return
        if self.kirpma and (o := self.oge(self.kirpma)) and o.kirp:  # kırpılan yer soluk görünür
            c.setOpacity(0.3)
            t = T.kirpmasiz(o)
            c.save()
            c.scale(self.n, self.n)
            c.translate(-self.kay)
            oge_ciz(c, t)
            c.restore()
            c.setOpacity(1)
        S = self.secililer() if self.arac != "el" else []
        c.setPen(QPen(mavi, 1.2))
        for o in S:
            if len(S) > 1 or o.tur not in ("cizgi", "ok"):
                self._cerceve(c, o, 5)
        if self.arac == "sec" and not (self.is_ and (self.is_["tur"] in ("tasi", "alan") or self.is_["tur"] == "dondur" and len(S) > 1)):
            c.setBrush(QColor("#ffffff"))
            for t, q in self.tutamaclar():
                c.setOpacity(0.55 if t[0] in ("ara", "kol") else 1)
                if t[0] == "boy":
                    c.drawRoundedRect(QRectF(q.x() - 4.5, q.y() - 4.5, 9, 9), 2, 2)
                else:
                    c.drawEllipse(q, 5, 5)
            c.setOpacity(1)
        if self.is_ and self.is_["tur"] == "kement":
            self._kement_ciz(c)
        if self.is_ and self.is_["tur"] == "alan":
            k = QColor(mavi)
            k.setAlpha(28)
            c.setBrush(k)
            c.drawRect(QRectF(self.ekranda(self.is_["ilk"]), self.ekranda(self.is_["son"])).normalized())

    def rozetler(self):
        """Bağlantısı olan öğelerin sağ üstündeki simge: [(öğe, ekrandaki ortası)]. Dışa aktarılan resme girmez."""
        return [(o, self.ekranda(T.kutusu(o)[2:0:-1]) + QPointF(-9, -14)) for o in self.b.ogeler if o.adres] if self.b else []

    def _rozet(self, q):
        """İmlecin altındaki bağlantı simgesinin öğesi."""
        return next((o for o, m in reversed(self.rozetler()) if math.hypot(q.x() - m.x(), q.y() - m.y()) <= 11), None) if self.arac in ("sec", "el") else None

    def _kement_ciz(self, c):
        r = QColor(tema.VURGU)
        c.setPen(QPen(r, 1.6, Qt.DashLine, Qt.RoundCap, Qt.RoundJoin))
        r.setAlpha(28)
        c.setBrush(r)
        c.drawPolygon(QPolygonF([self.ekranda(p) for p in self.is_["L"]]))

    def _hedef_ciz(self, c, o):
        """Ucun yapışacağı şeklin kenarı, kenar ortaları ve ucun geleceği nokta."""
        cevre = QPolygonF([self.ekranda(T.dondur((o.x + x, o.y + y), T.orta(o), o.aci)) for x, y in T.cevre(o)])
        for kalinlik, saydam in ((9, 70), (2.5, 255)):
            r = QColor(tema.VURGU)
            r.setAlpha(saydam)
            c.setPen(QPen(r, kalinlik, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.drawPolygon(cevre)
        c.setPen(QPen(QColor(tema.VURGU), 1.5))
        c.setBrush(QColor("#ffffff"))
        for t in T.tutunmalar(o):
            c.drawEllipse(self.ekranda(T.bag_yeri(o, t)), 4, 4)
        c.setPen(QPen(QColor("#ffffff"), 2))
        c.setBrush(QColor(tema.VURGU))
        c.drawEllipse(self.ekranda(T.bag_yeri(o, self.hedef)), 7, 7)
        c.setBrush(Qt.NoBrush)

    def _cerceve(self, c, o, pay):
        m = self.ekranda(T.orta(o))
        c.save()
        c.translate(m)
        c.rotate(o.aci)
        w, h = o.w * self.n / 2 + pay, o.h * self.n / 2 + pay
        c.drawRoundedRect(QRectF(-w, -h, 2 * w, 2 * h), 3, 3)
        c.restore()

    def tutamaclar(self):
        """[(ne işe yaradığı, ekrandaki yeri)]: ("boy", sx, sy), ("dondur",), ("nokta", i), ("ara", i) ya da ("kol", eksen)."""
        S = self.secililer()
        if not S or self.kilitli():
            return []
        if len(S) > 1:
            x0, y0, x1, y1 = T.kapsam(S)
            return [(("dondur",), self.ekranda(((x0 + x1) / 2, y0)) - QPointF(0, 27))] + [(("boy", sx, sy), self.ekranda((x0 if sx < 0 else x1, y0 if sy < 0 else y1)) + QPointF(9 * sx, 9 * sy)) for sx in (-1, 1) for sy in (-1, 1)]
        o = S[0]
        if o.tur in ("cizgi", "ok") and not T.kapali(o):
            L = T.mutlak(o)
            if o.dik:
                sonuc = [(("nokta", i), self.ekranda(p)) for i, p in enumerate((L[0], L[-1]))]
                if len(L) == 4:  # ortadaki parça yana çekilir
                    a, b = L[1:3]
                    sonuc.append((("kol", 0 if abs(a[0] - b[0]) < 0.01 else 1), self.ekranda(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))))
                return sonuc
            N = T.ornekle(o)
            ara = [N[i * 10 + 5] if len(N) > len(L) else ((a[0] + b[0]) / 2 - o.x, (a[1] + b[1]) / 2 - o.y) for i, (a, b) in enumerate(zip(L, L[1:]))]
            sonuc = [(("nokta", i), self.ekranda(p)) for i, p in enumerate(L)]
            for i, (x, y) in enumerate(ara):
                if math.dist(L[i], L[i + 1]) * self.n > 36:
                    sonuc.append((("ara", i), self.ekranda((o.x + x, o.y + y))))
            return sonuc
        m, sonuc = self.ekranda(T.orta(o)), []
        w, h = o.w * self.n / 2 + 5, o.h * self.n / 2 + 5
        for sx in (-1, 0, 1):
            for sy in (-1, 0, 1):
                if (sx or sy) and (sx and sy or o.tur in (*T.SEKILLER, "kalem", "cizgi", "cerceve") and (2 * h if sx else 2 * w) > 36 or o.tur == "yazi" and sx or o.id == self.kirpma):
                    sonuc.append((("boy", sx, sy), m + QPointF(*T.dondur((sx * w, sy * h), (0, 0), o.aci))))
        if o.tur not in ("cizgi", "cerceve") and o.id != self.kirpma:
            sonuc.append((("dondur",), m + QPointF(*T.dondur((0, -h - 22), (0, 0), o.aci))))
        return sonuc

    def _tutulan(self, q):
        yakin = [(math.hypot(q.x() - p.x(), q.y() - p.y()), i, t) for i, (t, p) in enumerate(self.tutamaclar())]
        return min((x for x in yakin if x[0] <= 9), default=(0, 0, None))[2]

    # --- fare ---

    def _pay(self):
        return 6 / self.n

    def _bag(self, tur, b, p, oteki=None):
        """Okun ya da çizginin ucunun bağlanacağı şekil; oteki: öbür ucun bağı."""
        if tur not in ("ok", "cizgi"):
            return None
        return T.bag_bul(b, p, YAPISMA / self.n, {oteki.id} if oteki and tur == "ok" else (), tur == "cizgi")

    def _yeni_oge(self, tur, **d):
        a = {k: v for k, v in self.stil.items() if tur in ILGILI[k] or k in YAZILI and tur not in ("resim", "cerceve")}
        return T.Oge(T.yeni_id(self.b), tur, tohum=random.randrange(1, 2 ** 31), **{**a, **d})

    def mousePressEvent(self, e):
        self.yazmayi_bitir()
        if self.is_ and self.is_["tur"] == "coklu" and e.button() == Qt.LeftButton:
            self._nokta_koy(e)
            return
        if e.button() == Qt.RightButton:
            self.cokluyu_bitir()  # tıklaya tıklaya çizilen çizgi yarım kalmasın
        if not self.b or self.is_:
            return
        q, p = e.localPos(), self.tahtada(e.localPos())
        if e.button() == Qt.MiddleButton or e.button() == Qt.LeftButton and (self.bosluk or self.arac == "el" and not self._rozet(q)):
            self.is_ = {"tur": "kay", "q": q, "kay": QPointF(self.kay), "tus": e.button()}
            self._imlec()
            return
        if e.button() == Qt.RightButton and (self.arac not in ("sec", "el") or e.modifiers() & Qt.ControlModifier or not T.bul(self.b, p, self._pay(), True)):
            self.halka_istendi.emit(q, True)
        if e.button() != Qt.LeftButton:
            return
        if o := self._rozet(q):
            self.baglanti.emit(o.id)
            return
        self.serbest = bool(e.modifiers() & Qt.ControlModifier)
        if self.arac not in ("sec", "yazi", "silgi", "kalem", "kement") and self._oturuyor() and not self._bag(self.arac, self.b, p):
            p = T.izgarada(p)
        shift, alt, b0 = e.modifiers() & Qt.ShiftModifier, e.modifiers() & Qt.AltModifier, self.b
        if self.arac == "sec":
            t = self._tutulan(q)
            if t:
                self.is_ = {"tur": t[0], "t": t, "b0": b0, "ilk": p, "S": self.secililer()}
                return
            o = T.bul(self.b, p, self._pay())
            if self.kirpma:
                if o and o.id == self.kirpma:
                    self.is_ = {"tur": "kirpkay", "b0": b0, "ilk": p, "o": o}
                    return
                self.kirpmayi_bitir()
            if not o:
                self.is_ = {"tur": "alan", "ilk": p, "son": p, "once": self.secim if shift else frozenset()}
                if not shift:
                    self.sec(())
                return
            grup, tek = T.grubuyla(self.b, {o.id}), None
            if shift:
                self.sec(self.secim ^ grup)
                if o.id not in self.secim:
                    return
            elif o.id not in self.secim:
                self.sec(grup)
            else:
                tek = grup  # sürüklemeden bırakılırsa çoklu seçimden yalnız bu kalır
            self.is_ = {"tur": "tasi", "b0": b0, "ilk": p, "q": q, "alt": bool(alt), "tek": tek, "s0": self.secim}
        elif self.arac == "yazi":
            o = T.bul(self.b, p, self._pay())
            self.yazmaya_basla(o if o and o.tur not in ("resim", "kalem", "cerceve") else None, p)
        elif self.arac == "silgi":
            self.is_ = {"tur": "silgi", "b0": b0, "p": p}
            self._sil_gec(p)
        elif self.arac == "kalem":
            o = self._yeni_oge("kalem", x=p[0], y=p[1], noktalar=((0.0, 0.0),))
            if self.fosfor:
                o = o._replace(kalinlik=o.kalinlik * FOSFOR_KAT)
            self.is_ = {"tur": "kalem", "b0": b0, "o": o, "L": [p]}
            self.b = b0._replace(ogeler=b0.ogeler + (o,))
        elif self.arac == "kement":
            self.is_ = {"tur": "kement", "L": [p], "once": self.secim if shift else frozenset()}
        elif self.arac == "not":
            if (o := T.bul(self.b, p, self._pay())) and o.kagit:
                return self.yazmaya_basla(o)
            o = self._yeni_oge("kutu", x=p[0], y=p[1], dolgu=T.uyan(self.not_rengi, b0.zemin), doku="duz", stil="duz", kalinlik=1.0, puruz=0, yuvarlak=False, opaklik=1.0, kagit=True)
            self.is_ = {"tur": "ciz", "b0": b0, "o": o, "ilk": p, "q": q}
        else:
            o = self._yeni_oge(self.arac, x=p[0], y=p[1])
            if self.arac == "cerceve":
                n = sum(x.tur == "cerceve" for x in b0.ogeler)
                o = T._cerceve(o, f"Çerçeve {n + 1}")
            if self.arac in ("ok", "cizgi"):
                o = o._replace(noktalar=((0.0, 0.0), (0.0, 0.0)), bas=self._bag(self.arac, b0, p))
            self.is_ = {"tur": "ciz", "b0": b0, "o": o, "ilk": p, "q": q}
        self.update()

    def _duz_aci(self, a, p):
        d, k = math.dist(a, p), math.pi / 12
        aci = round(math.atan2(p[1] - a[1], p[0] - a[0]) / k) * k
        return a[0] + d * math.cos(aci), a[1] + d * math.sin(aci)

    def mouseMoveEvent(self, e):
        q, p, s = e.localPos(), self.tahtada(e.localPos()), self.is_
        if not self.b:
            return
        if not s:
            r = self._rozet(q)
            self.setToolTip(adres_adi(self.b, r.adres) if r else "")
            if r:
                self.setCursor(Qt.PointingHandCursor)
            elif self.arac in ("sec", "el"):
                self._imlec(self._tutulan(q) if self.arac == "sec" else None)
            elif self.arac in ("ok", "cizgi"):
                self._hedef(self._bag(self.arac, self.b, p))
            return
        shift, self.serbest, self.kilavuz = bool(e.modifiers() & Qt.ShiftModifier), bool(e.modifiers() & Qt.ControlModifier), []
        getattr(self, "_" + s["tur"])(s, q, p, shift)
        self.update()

    def _oturuyor(self):
        return self.oturt and not self.serbest

    def _yasla(self, s, k, haric, **kenar):
        """Kutuyu ekranda görünen öteki öğelere yaslar; kılavuzları gösterir. (dx, dy) döner."""
        if not self.kilavuzlu or self.serbest:
            return 0, 0
        if "kutular" not in s:
            x0, y0 = self.tahtada(QPointF(0, 0))
            x1, y1 = self.tahtada(QPointF(self.width(), self.height()))
            L = [T.kutusu(o) for o in s["b0"].ogeler if o.id not in haric and not T.cizgi_mi(o)]
            s["kutular"] = [q for q in L if q[0] < x1 and q[2] > x0 and q[1] < y1 and q[3] > y0]
        dx, dy, self.kilavuz = T.yasla(k, s["kutular"], self._pay(), **kenar)
        return dx, dy

    def _uca_yasla(self, s, p, haric, sx, sy):
        """Çekilen kenarı ya da köşeyi ızgaraya ya da öteki öğelere oturtur."""
        if self._oturuyor():
            g = T.izgarada(p)
            return g[0] if sx else p[0], g[1] if sy else p[1]
        dx, dy = self._yasla(s, (*p, *p), haric, x=(0,) if sx else (), y=(0,) if sy else ())
        return p[0] + dx, p[1] + dy

    def _hedef(self, no):
        if no != self.hedef:
            self.hedef = no
            self.update()

    def _kay(self, s, q, p, shift):
        d, f = self.devicePixelRatioF(), q - s["q"]  # tam piksel kayınca hazır resim olduğu gibi kullanılır
        self.kay = s["kay"] - QPointF(round(f.x() * d), round(f.y() * d)) / d / self.n
        self._gorunum()

    def _kement(self, s, q, p, shift):
        if math.dist(p, s["L"][-1]) * self.n >= 3:
            s["L"].append(p)

    def _alan(self, s, q, p, shift):
        s["son"] = p
        (x0, x1), (y0, y1) = (sorted((s["ilk"][i], p[i])) for i in (0, 1))
        self.sec(s["once"] | {o.id for o in T.alandakiler(self.b, x0, y0, x1, y1)})

    def _tasi(self, s, q, p, shift):
        if "oynadi" not in s:
            if (q - s["q"]).manhattanLength() < 4:
                return
            s["oynadi"] = True
            if s["alt"]:  # kopyası taşınır, aslı yerinde kalır
                s["b1"], self.secim = T.ekle(s["b0"], self.kopyalanacak())
        dx, dy = p[0] - s["ilk"][0], p[1] - s["ilk"][1]
        if shift:
            dx, dy = (dx, 0) if abs(dx) > abs(dy) else (0, dy)
        b = s.get("b1", s["b0"])
        if "hepsi" not in s:  # çerçeve içindekilerle taşınır
            s["hepsi"] = self.secim | T.icindekiler(b, self.secim)
        if "kutu" not in s:  # bağlı ok şekline uyar, hizayı o belirlemez
            S = [o for o in b.ogeler if o.id in self.secim]
            s["kutu"] = T.kapsam([o for o in S if not (o.bas or o.son)] or S)
        x0, y0, x1, y1 = s["kutu"]
        if self._oturuyor():
            g = T.izgarada((x0 + dx, y0 + dy))
            dx, dy = dx if shift and not dx else g[0] - x0, dy if shift and not dy else g[1] - y0
        else:
            kenar = {"x": ()} if shift and not dx else {"y": ()} if shift else {}
            ex, ey = self._yasla(s, (x0 + dx, y0 + dy, x1 + dx, y1 + dy), s["hepsi"], **kenar)
            dx, dy = dx + ex, dy + ey
        self.b = T.tasi(b, s["hepsi"], dx, dy)

    def _kirpkay(self, s, q, p, shift):
        self.b = T.degistir(s["b0"], [T.kirpik_kaydir(s["o"], p[0] - s["ilk"][0], p[1] - s["ilk"][1])])

    def _boy(self, s, q, p, shift):
        _, sx, sy = s["t"]
        S = s["S"]
        if self.kirpma == S[0].id:
            x, y = T.yerel(S[0], p)
            self.b = T.degistir(s["b0"], [T.kirp(S[0], sx, sy, T.dondur((x - 5 * sx / self.n, y - 5 * sy / self.n), T.orta(S[0]), S[0].aci))])
            return
        if len(S) == 1:
            o = S[0]
            x, y = T.yerel(o, p)
            p = T.dondur((x - 5 * sx / self.n, y - 5 * sy / self.n), T.orta(o), o.aci)  # tutamaç kutunun biraz dışındadır
            oranli = shift and o.tur != "yazi" or o.tur == "resim" or o.tur == "yazi" and bool(sy)
            if not o.aci and not oranli:
                p = self._uca_yasla(s, p, {o.id}, sx, sy)
            y = T.boyla(o, sx, sy, p, oranli)
            L = [sigdir(y._replace(sarma=max(y.w, o.boy), boy=o.boy) if o.tur == "yazi" and not sy else y)]  # yandan çekilen yazı satırlara bölünür
        else:
            x0, y0, x1, y1 = T.kapsam(S)
            sabit, uc = (x1 if sx < 0 else x0, y1 if sy < 0 else y0), (x0 if sx < 0 else x1, y0 if sy < 0 else y1)
            k = max(math.dist(p, sabit) / (math.dist(uc, sabit) or 1), 0.02)
            L = [T.olcekle(o, k, sabit) for o in S]
        self.b = T.degistir(s["b0"], L)

    def _dondur(self, s, q, p, shift):
        o, S = s["S"][0], s["S"]
        if len(S) > 1:
            x0, y0, x1, y1 = T.kapsam(S)
            m = (x0 + x1) / 2, (y0 + y1) / 2
            aci = math.degrees(math.atan2(p[1] - m[1], p[0] - m[0]) - math.atan2(s["ilk"][1] - m[1], s["ilk"][0] - m[0]))
            aci = round(aci / 15) * 15 if shift or abs(aci - round(aci / 90) * 90) < 2 else aci
            self.b = T.degistir(s["b0"], [T.cevrele(x, m, aci) for x in S])
            return
        m = T.orta(o)
        aci = math.degrees(math.atan2(p[1] - m[1], p[0] - m[0])) + 90
        if o.tur == "kalem":
            aci -= math.degrees(math.atan2(s["ilk"][1] - m[1], s["ilk"][0] - m[0])) + 90
        aci = round(aci / 15) * 15 if shift or abs(aci - round(aci / 90) * 90) < 2 else aci
        yeni = T.noktali(o, [T.dondur(x, m, aci) for x in T.mutlak(o)]) if o.tur == "kalem" else o._replace(aci=aci % 360)
        self.b = T.degistir(s["b0"], [yeni])

    def _nokta(self, s, q, p, shift):
        o, i = s["S"][0], s["t"][1]
        L = T.mutlak(o)
        if o.dik:
            L = [L[0], L[-1]]
        if s["t"][0] == "ara":
            i += 1
            L.insert(i, p)
        if shift:
            p = self._duz_aci(L[i - 1] if i else L[1], p)
        elif self._oturuyor():
            p = T.izgarada(p)
        if o.tur == "cizgi" and len(L) > 3 and i in (0, len(L) - 1) and math.dist(p, L[i - 1 if not i else 0]) < self._pay() * 1.5:
            p = L[i - 1 if not i else 0]  # iki ucu buluşan çizgi kapalı şekil olur
        L[i] = p
        if s["t"][0] == "nokta" and i in (0, len(L) - 1):
            uc, oteki = ("bas", o.son) if i == 0 else ("son", o.bas)
            bag = self._bag(o.tur, s["b0"], p, oteki)
            o = o._replace(**{uc: bag})
            self.hedef = bag
        s["i"] = i
        self.b = T.degistir(s["b0"], [T.noktali(o, L)])

    _ara = _nokta

    def _kol(self, s, q, p, shift):
        """Dik açılı okun orta parçasını kaydırır; kendi yerine yaklaşınca oraya oturur."""
        o, i = s["S"][0], s["t"][1]
        if self._oturuyor():
            p = T.izgarada(p)
        d = o.dirsek + p[i] - T.mutlak(o)[1][i]
        self.b = T.degistir(s["b0"], [o._replace(dirsek=0.0 if abs(d) < self._pay() and not self.serbest else d)])

    def _kalem(self, s, q, p, shift):
        if math.dist(p, s["L"][-1]) * self.n >= 1.5 and len(s["L"]) < T.EN_COK_NOKTA:
            s["L"].append(p)
            self.b = s["b0"]._replace(ogeler=s["b0"].ogeler + (T.noktali(s["o"], s["L"]),))

    def _ciz(self, s, q, p, shift):
        if "oynadi" not in s and (q - s["q"]).manhattanLength() < 5:
            return
        s["oynadi"] = True
        o, a = s["o"], s["ilk"]
        if o.noktalar:
            if shift:
                p = self._duz_aci(a, p)
            elif self._oturuyor() and not self._bag(o.tur, s["b0"], p):
                p = T.izgarada(p)
            bag = self._bag(o.tur, s["b0"], p, o.bas)
            o = o._replace(son=bag)
            self.hedef = bag
            o = T.noktali(o, [a, p])
        else:
            if not shift:
                p = self._uca_yasla(s, p, (), True, True)
            dx, dy = p[0] - a[0], p[1] - a[1]
            if shift:
                k = max(abs(dx), abs(dy))
                dx, dy = math.copysign(k, dx), math.copysign(k, dy)
            o = o._replace(x=min(a[0], a[0] + dx), y=min(a[1], a[1] + dy), w=max(abs(dx), 1), h=max(abs(dy), 1))
        s["yeni"] = o.id
        self.b = T.oturt(s["b0"]._replace(ogeler=s["b0"].ogeler + (o,)), {o.id})

    # tıklayarak çizilen çok noktalı ok ve çizgi: her tıklama bir nokta koyar

    def _coklu(self, s, q, p, shift):
        L, o = s["L"], s["o"]
        s["bitir"] = False
        if o.tur == "cizgi" and len(L) > 2 and math.dist(p, L[0]) <= self._pay() * 1.5:
            p, s["bitir"] = L[0], True  # başladığı yere dönen çizgi kapalı şekil olur
        elif bag := self._bag(o.tur, s["b0"], p, o.bas):
            o, s["bitir"] = o._replace(son=bag), o.tur == "ok"
            if o.tur == "cizgi":
                p = T.bag_yeri(next(x for x in s["b0"].ogeler if x.id == bag.id), bag)
        elif shift:
            p = self._duz_aci(L[-1], p)
        elif self._oturuyor():
            p = T.izgarada(p)
        self.hedef = o.son
        s["p"], s["o1"] = p, o
        self.b = T.oturt(s["b0"]._replace(ogeler=s["b0"].ogeler + (T.noktali(o, [*L, p]),)), {o.id})

    def _nokta_koy(self, e):
        s = self.is_
        self.mouseMoveEvent(e)
        if math.dist(s["p"], s["L"][-1]) * self.n < 6:  # son noktaya yeniden tıklamak bitirir
            return self.cokluyu_bitir()
        s["L"].append(s["p"])
        if s["bitir"] or s["o"].dik or len(s["L"]) >= T.EN_COK_NOKTA:
            s["o"] = s["o1"]
            self.cokluyu_bitir()

    def cokluyu_bitir(self):
        """Tıklayarak çizilen çizgiyi son konan noktada bitirir; tek noktası varsa bırakır."""
        s = self.is_
        if not s or s["tur"] != "coklu":
            return False
        if len(s["L"]) < 2:
            return self.vazgec()
        o, self.is_, self.hedef = T.noktali(s["o"], s["L"]), None, None
        if o.tur == "cizgi":
            o = o._replace(son=self._bag("cizgi", s["b0"], s["L"][-1]))
        self.b = T.oturt(s["b0"]._replace(ogeler=s["b0"].ogeler + (o,)), {o.id})
        self.secim = frozenset({o.id})
        self.degisti.emit(self.b, "")
        self.arac_bitti.emit()
        self.update()
        return True

    def _silgi(self, s, q, p, shift):
        a, n = s["p"], max(1, int(math.dist(s["p"], p) * self.n / 6))
        for i in range(1, n + 1):  # hızlı geçerken arada kalan da silinsin
            self._sil_gec((a[0] + (p[0] - a[0]) * i / n, a[1] + (p[1] - a[1]) * i / n))
        s["p"] = p

    def _sil_gec(self, p):
        o = next((o for o in reversed(self.b.ogeler) if not o.kilitli and T.degdi(o, p, self._pay()) == 2), None)
        if o:
            self.b = T.sil(self.b, T.grubuyla(self.b, {o.id}))

    def mouseReleaseEvent(self, e):
        s = self.is_
        if not s or s["tur"] == "coklu" or e.button() != s.get("tus", Qt.LeftButton):
            return
        if s["tur"] == "ciz" and s["o"].noktalar and "oynadi" not in s:
            self.is_ = {"tur": "coklu", "b0": s["b0"], "o": s["o"], "L": [s["ilk"]], "p": s["ilk"], "bitir": False}
            return
        if s["tur"] == "ciz" and s["o"].kagit and "oynadi" not in s:  # tıklanan yere hazır boyda not
            o = s["o"]
            s["yeni"] = o.id
            self.b = s["b0"]._replace(ogeler=s["b0"].ogeler + (o._replace(x=o.x - NOT_BOYU / 2, y=o.y - NOT_BOYU / 2, w=NOT_BOYU, h=NOT_BOYU),))
        if s["tur"] == "kalem" and len(s["L"]) > 1:
            self.b = s["b0"]._replace(ogeler=s["b0"].ogeler + (T.noktali(s["o"], s["L"]),))
        if s["tur"] in ("nokta", "ara") and "i" in s:  # komşusunun üstüne bırakılan nokta silinir
            o, i = self.oge(s["S"][0].id), s["i"]
            L = T.mutlak(o)
            if not o.dik and len(L) > 2 and 0 < i < len(L) - 1 and min(math.dist(L[i], L[i - 1]), math.dist(L[i], L[i + 1])) * self.n < 10:
                del L[i]
                self.b = T.degistir(self.b, [T.noktali(o, L)])
        self.is_, self.hedef, self.kilavuz = None, None, []
        if s["tur"] == "tasi" and "oynadi" not in s and s["tek"]:
            self.sec(s["tek"])
        self._imlec()
        if s["tur"] == "kement":
            self.sec(s["once"] | {o.id for o in T.cevrilenler(self.b, s["L"])})
            self.secim_bitti.emit()
        if "b0" in s and self.b != s["b0"]:
            self.secim = frozenset(self.secim) & {o.id for o in self.b.ogeler}
            if "yeni" in s:
                self.secim = frozenset({s["yeni"]})
            self.degisti.emit(self.b, "")
            if s["tur"] == "kalem" and self.duzelt and not self.fosfor and (b := tahtatani.cevir(self.b, self.b.ogeler[-1].id, self._bag)):
                self.degisti.emit(b, "")  # ayrı adım: geri alınca elle çizilen iz döner
            if "yeni" in s:
                self.arac_bitti.emit()
                if s["o"].kagit:
                    self.yazmaya_basla(self.oge(s["yeni"]))
        self.durum.emit()
        self.update()

    def mouseDoubleClickEvent(self, e):
        if not self.b or self.arac != "sec" or e.button() != Qt.LeftButton:
            return self.mousePressEvent(e)
        self.is_ = None
        p, t = self.tahtada(e.localPos()), self._tutulan(e.localPos())
        if t and t[0] == "boy" and len(self.secim) == 1 and (o := self.secililer()[0]).sarma:  # yazı yeniden kendi eninde
            self.degisti.emit(T.degistir(self.b, [sigdir(o._replace(sarma=0.0))]), "")
            return
        o = T.bul(self.b, p, self._pay())
        if o and o.tur == "resim":
            self.kirpmaya_basla(o.id)
        elif not o or o.tur != "kalem":
            self.yazmaya_basla(o, p)

    def wheelEvent(self, e):
        if self.b and e.angleDelta().y():
            self.tekerlek.ekle(e.angleDelta().y() / 120, e.posF(), abs(e.angleDelta().y()) < 60)

    def leaveEvent(self, e):
        super().leaveEvent(e)
        if not self.is_:
            self._hedef(None)

    def vazgec(self):
        """Süren işi bırakır; bırakacak iş varsa True."""
        s, self.is_, self.hedef, self.kilavuz = self.is_, None, None, []
        if s and "b0" in s:
            self.b, self.secim = s["b0"], s.get("s0", self.secim)
        if s:
            self._imlec()
            self.update()
        return bool(s)

    # --- yazı ---

    def yazmaya_basla(self, o=None, p=None):
        """Öğenin yazısını, öğe verilmezse p noktasında yeni bir yazıyı düzenler."""
        self.yazmayi_bitir()
        yeni = o is None
        if yeni:
            h = yazi_yolu("A", self.stil["tip"], self.stil["boy"], "sol", 0)[2]
            o = self._yeni_oge("yazi", x=p[0], y=p[1] - h / 2, w=1.0, h=h, hiza="sol")
        self.sec(() if yeni else (o.id,))
        k = YaziKutusu(self, o)
        self.yazan = {"id": o.id, "o": o, "yeni": yeni, "kutu": k, "b0": self.b, "b1": self.b}
        k.document().contentsChanged.connect(self._kutuyu_yerlestir)
        k.bitti.connect(self.yazmayi_bitir)
        hiza = {"sol": Qt.AlignLeft, "orta": Qt.AlignHCenter, "sag": Qt.AlignRight}[o.hiza]
        secenek = k.document().defaultTextOption()
        secenek.setAlignment(hiza)
        k.document().setDefaultTextOption(secenek)
        self._kutuyu_yerlestir()
        k.show()
        k.setFocus()
        self.update()

    def _kutuyu_yerlestir(self):
        y, k = self.yazan, self.yazan["kutu"]
        metin = k.toPlainText()
        o = sigdir(y["o"]._replace(metin=metin or "A"))._replace(metin=metin)
        if not y["yeni"] and self.b is y["b1"]:  # şekil yazarken büyür, okun çizgisi yazıya yer açar
            self.b = y["b1"] = T.degistir(y["b0"], [o])
            self.update()
        k.boyla(o, self.n)
        en = _satir_eni(o)
        _, w, h = yazi_yolu(metin or "A", o.tip, o.boy, o.hiza, en)
        ek = 0 if en else o.boy  # bölünmeyen satırda imlece yer kalsın
        kay = {"sol": 0, "orta": ek / 2, "sag": ek}[o.hiza]
        if o.tur == "yazi":
            x, ust = -kay, 0
        elif o.tur == "cerceve":
            x, ust = 2 - kay, -h - 2
        elif T.cizgi_mi(o):
            m = T.yol_ortasi(o)
            x, ust = m[0] - w / 2 - {"sol": 0, "orta": (en - w) / 2, "sag": en - w}[o.hiza], m[1] - h / 2
        else:
            x, ust = (o.w - en) / 2, _yazi_ust(o, h)
        q = self.ekranda((o.x + x, o.y + ust)) - QPointF(2, 2)
        k.setGeometry(round(q.x()), round(q.y()), math.ceil((en or w + ek) * self.n) + 4, math.ceil(h * self.n) + 4)

    def yazmayi_bitir(self):
        y, self.yazan = self.yazan, None
        if not y:
            return
        metin = y["kutu"].toPlainText()
        metin = T.tek_satir(metin) if y["o"].tur == "cerceve" else metin if metin.strip() else ""
        y["kutu"].bitti.disconnect()
        y["kutu"].deleteLater()
        self.setFocus()
        b = self.b = y["b0"] if self.b is y["b1"] else self.b
        o = y["o"]
        if y["yeni"]:
            if metin:
                o = sigdir(o._replace(metin=metin))
                b = b._replace(ogeler=b.ogeler + (o,))
        elif not metin and o.tur == "yazi":
            b = T.sil(b, {o.id})
        elif metin != o.metin:
            b = T.degistir(b, [sigdir(o._replace(metin=metin))])
        if b is not self.b:
            self.b = b
            self.secim = frozenset({o.id}) & {x.id for x in b.ogeler}
            self.degisti.emit(b, "")
        self.update()
        self.arac_bitti.emit()

    # --- klavye ---

    def keyPressEvent(self, e):
        t = e.key()
        if t == Qt.Key_Space and not e.isAutoRepeat():
            self.bosluk = True
            self._imlec()
        elif t in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter) and self.cokluyu_bitir():
            pass
        elif t in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter) and self.kirpma and not self.is_:
            self.kirpmayi_bitir()
        elif t == Qt.Key_Escape:
            if not self.vazgec():
                self.sec(()) if self.secim else self.arac_bitti.emit()
        elif t in (Qt.Key_Return, Qt.Key_Enter) and not e.isAutoRepeat() and len(self.secim) == 1 and not self.kilitli() and (o := self.secililer()[0]).tur != "kalem":
            self.kirpmaya_basla(o.id) if o.tur == "resim" else self.yazmaya_basla(o)
        elif t in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and self.secim and not self.is_ and not self.kilitli():
            yan = {Qt.Key_Left: "sol", Qt.Key_Right: "sag", Qt.Key_Up: "ust", Qt.Key_Down: "alt"}[t]
            o = self.secililer()[0] if len(self.secim) == 1 else None
            if e.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
                if o and (o.tur in T.SEKILLER or T.kapali(o)):
                    if e.modifiers() & Qt.AltModifier:
                        if n := T.komsu(self.b, o, yan):
                            self.sec((n,))
                            self.goster(self.oge(n))
                    else:
                        b, n = T.yanina(self.b, o, yan, self._yeni_oge("ok"))
                        self.secim = frozenset({n})
                        self.degisti.emit(b, "")
                        self.goster(self.oge(n))
                        if o.kagit:
                            self.yazmaya_basla(self.oge(n))
                return
            k = 10 if e.modifiers() & Qt.ShiftModifier else 1
            dx, dy = {Qt.Key_Left: (-k, 0), Qt.Key_Right: (k, 0), Qt.Key_Up: (0, -k), Qt.Key_Down: (0, k)}[t]
            self.degisti.emit(T.tasi(self.b, self.secim | T.icindekiler(self.b, self.secim), dx, dy), "it")
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.bosluk = False
            self._imlec()
        super().keyReleaseEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.bosluk = False


class Arama(QWidget):
    """Tahtanın üstünde yazı arama kutusu. Enter sonrakine, Shift+Enter öncekine gider, Esc kapatır."""

    def __init__(self, tuval):
        super().__init__(tuval)
        self.s, self.L, self.i = tuval, [], 0
        self.setAttribute(Qt.WA_StyledBackground)
        self.setObjectName("kart")
        d = QHBoxLayout(self)
        d.setContentsMargins(8, 6, 8, 6)
        d.setSpacing(4)
        self.kutu, self.sayi = QLineEdit(), QLabel()
        self.kutu.setPlaceholderText("Tahtada ara")
        self.kutu.setAccessibleName("Tahtada ara")
        self.kutu.setFixedWidth(200)
        self.kutu.textChanged.connect(self.yenile)
        self.kutu.installEventFilter(self)
        self.sayi.setMinimumWidth(44)
        self.sayi.setAlignment(Qt.AlignCenter)
        d.addWidget(self.kutu)
        d.addWidget(self.sayi)
        for r, ad, f in (("ust", "Önceki (Shift+Enter)", lambda: self.git(-1)), ("acik", "Sonraki (Enter)", lambda: self.git(1)), ("cikar_x", "Kapat (Esc)", self.kapat)):
            b = QPushButton(tema.simge(r) if r != "cikar_x" else QIcon(), "" if r != "cikar_x" else "×")
            b.setToolTip(ad)
            b.setAccessibleName(ad)
            b.setFixedWidth(30)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _, f=f: f())
            d.addWidget(b)
        self.hide()

    def ac(self):
        self.adjustSize()
        self.move(max(0, self.s.width() - self.width() - 12), 12)
        self.show()
        self.raise_()
        self.kutu.setFocus()
        self.kutu.selectAll()
        self.yenile()

    def kapat(self):
        self.hide()
        self.s.setFocus()

    def yenile(self):
        self.i = 0
        self.git(0)

    def git(self, yon):
        self.say()
        if self.L:
            self.i = (self.i + yon) % len(self.L)
            self.s.sec((self.L[self.i],))
            self.s.goster(self.s.oge(self.L[self.i]))
            self.say()

    def say(self):
        """Bulunanları tahtanın son hâlinden sayar; geri almada ve silmede de çağrılır."""
        self.L = T.ara(self.s.b, self.kutu.text()) if self.s.b else []
        self.i = min(self.i, max(0, len(self.L) - 1))
        self.sayi.setText(f"{self.i + 1}/{len(self.L)}" if self.L else "Yok" if self.kutu.text().strip() else "")

    def eventFilter(self, w, e):
        if e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.kapat() if e.key() == Qt.Key_Escape else self.git(-1 if e.modifiers() & Qt.ShiftModifier else 1)
            return True
        return False


# ---------- panel parçaları ----------

def tahta_simgesi(kur):
    """Hazır tahtanın küçük resmi."""
    im = resme(tahtasekil.tahta_kur(kur, "#ffffff"), "#ffffff", 0.5)
    p = QPixmap(160, 104)
    p.fill(Qt.white)
    c = QPainter(p)
    im = im.scaled(148, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    c.drawImage((160 - im.width()) // 2, (104 - im.height()) // 2, im)
    c.end()
    return QIcon(p)


def cizgi_simgesi(kalinlik=2.0, stil="duz", uc="", bas=False):
    """Ayar düğmesindeki örnek çizgi; uc: ok ucunun biçimi, bas: ucu solda."""
    s = QIcon()
    for renk, durum in ((tema.YAZI, QIcon.Off), (tema.VURGU, QIcon.On)):
        p = QPixmap(90, 48)
        p.setDevicePixelRatio(3)
        p.fill(Qt.transparent)
        c = QPainter(p)
        c.setRenderHint(QPainter.Antialiasing)
        if bas:
            c.translate(30, 0)
            c.scale(-1, 1)
        k = QPen(QColor(renk), kalinlik, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        if stil in ("kesik", "nokta"):
            k.setDashPattern([2.5, 2.5] if stil == "kesik" else [0.1, 2.6])
        c.setPen(k)
        if stil == "dik":
            c.drawPolyline(QPointF(4, 13), QPointF(13, 13), QPointF(13, 5), QPointF(26, 5))
            c.translate(0, -3)
        else:
            c.drawLine(QPointF(4, 8), QPointF({"ucgen": 20, "baklava": 17, "daire": 19}.get(uc, 26), 8))
        c.setPen(QPen(QColor(renk), kalinlik, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if uc:
            if uc == "ucgen":
                c.setBrush(QColor(renk))
                c.drawPolygon(QPointF(26, 8), QPointF(20, 4.5), QPointF(20, 11.5))
            elif uc == "baklava":
                c.setBrush(QColor(renk))
                c.drawPolygon(QPointF(26, 8), QPointF(21.5, 4.5), QPointF(17, 8), QPointF(21.5, 11.5))
            elif uc == "daire":
                c.setBrush(QColor(renk))
                c.drawEllipse(QPointF(22.5, 8), 3, 3)
            elif uc == "cubuk":
                c.drawLine(QPointF(26, 3), QPointF(26, 13))
            else:
                c.drawPolyline(QPointF(21, 3.5), QPointF(26, 8), QPointF(21, 12.5))
        c.end()
        s.addPixmap(p, QIcon.Normal, durum)
    return s


class Secenekler(QWidget):
    """Yan yana, yalnız biri basılı düğmeler."""
    secildi = pyqtSignal(object)

    def __init__(self, ad, L):
        super().__init__()
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 6)
        d.setSpacing(3)
        self.baslik = QLabel(ad, objectName="ad")
        d.addWidget(self.baslik)
        s = QHBoxLayout()
        s.setSpacing(4)
        d.addLayout(s)
        self.d = {}
        for deger, yazi, simge in L:
            b = QPushButton(yazi if not simge else "", checkable=True)
            if simge:
                b.setIcon(tema.simge(simge) if isinstance(simge, str) else simge)
                b.setIconSize(QSize(30, 16))
                b.setToolTip(yazi)
            b.setAccessibleName(f"{ad}: {yazi}")
            b.setStyleSheet("QPushButton { padding: 5px 2px; }")
            b.clicked.connect(lambda _, v=deger: self.secildi.emit(v))
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # panel genişliğini düğmeler belirlemesin
            s.addWidget(b, 1)
            self.d[deger] = b

    def yaz(self, deger):
        for v, b in self.d.items():
            b.setChecked(v == deger)


class Renkler(QWidget):
    """Hazır renk düğmeleri ve sonda istediğin renk."""
    secildi = pyqtSignal(str)

    def __init__(self, ad, L):
        super().__init__()
        self.ad, self.L, self.deger = ad, list(L), None
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 6)
        d.setSpacing(3)
        self.baslik = QLabel(ad, objectName="ad")
        d.addWidget(self.baslik)
        s = QHBoxLayout()
        s.setSpacing(4)
        d.addLayout(s)
        self.d = []
        for i in range(len(L) + 1):
            b = QPushButton()
            b.setFixedHeight(28)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _, i=i: self._tik(i))
            s.addWidget(b, 1)
            self.d.append(b)

    def adlandir(self, ad):
        self.ad = ad
        self.baslik.setText(ad)

    def yaz(self, deger, L=None):
        self.L, self.deger = list(L or self.L), deger
        for i, b in enumerate(self.d):
            son = i == len(self.L)
            r = (deger if deger not in self.L else "") if son else self.L[i]
            secili = deger is not None and (r == deger and not son or son and bool(r))
            ad = "Başka renk..." if son else r or "Boş"
            b.setText("" if r else "…" if son else "∅")
            b.setToolTip(ad)
            b.setAccessibleName(f"{self.ad}: {ad}")
            b.setStyleSheet(f"QPushButton {{ padding: 0; font-size: 16px; background: {r or 'transparent'}; border: {2 if secili else 1}px solid {tema.VURGU if secili else tema.SIFIR}; }}")

    def tema_degisti(self):
        self.yaz(self.deger)

    def _tik(self, i):
        if i < len(self.L):
            return self.secildi.emit(self.L[i])
        r = QColorDialog.getColor(QColor(self.deger or "#ffffff"), self, self.ad)
        if r.isValid():
            self.secildi.emit(r.name())


class AktarPenceresi(QDialog):
    def __init__(self, ebeveyn, b, secim):
        super().__init__(ebeveyn)
        self.setWindowTitle("Dışa aktar")
        f = QFormLayout(self)
        self.tur, self.kat = QComboBox(), QComboBox()
        for ad, k in (("PNG, resim", "png"), ("SVG, büyütünce bozulmaz", "svg"), ("PDF, yazdırmak ve paylaşmak için", "pdf"), (".excalidraw, başka tahtalarda düzenlenir", "excalidraw")):
            self.tur.addItem(ad, k)
        for ad, k in (("Gerçek boy", 1), ("2 kat, paylaşmak için", 2), ("4 kat, baskı için", 4)):
            self.kat.addItem(ad, k)
        self.kat.setCurrentIndex(1)
        self.zemin, self.secili = QCheckBox("Zemin rengiyle"), QCheckBox("Yalnız seçili öğeler")
        self.zemin.setChecked(True)
        self.zemin.setToolTip("Kapalıyken arkası saydam olur")
        self.secili.setEnabled(bool(secim))
        if len(secim) == 1 and any(o.id in secim and o.tur == "cerceve" for o in b.ogeler):
            self.secili.setText("Yalnız seçili çerçevenin içi")
            self.secili.setChecked(True)
        f.addRow("Tür", self.tur)
        f.addRow("Boy", self.kat)
        f.addRow("", self.zemin)
        f.addRow("", self.secili)
        self.sayfa = QCheckBox("Her çerçeve ayrı sayfa")
        self.sayfa.setToolTip("Çerçeveler yukarıdan aşağı, soldan sağa sıralanır")
        self.cerceveli = any(o.tur == "cerceve" for o in b.ogeler)
        self.sayfa.setChecked(self.cerceveli)
        self.sayfa.setEnabled(False)
        self.sayfa.clicked.connect(self._degisti)
        self.secim = bool(secim)
        f.addRow("", self.sayfa)
        f.addRow(_dugmeler(self))
        self.tur.currentIndexChanged.connect(self._degisti)

    def _degisti(self):
        self.kat.setEnabled(self.tur.currentData() == "png")
        self.zemin.setEnabled(self.tur.currentData() != "excalidraw")  # orada zemin tahtanın rengidir
        self.sayfa.setEnabled(self.tur.currentData() == "pdf" and self.cerceveli)
        self.secili.setEnabled(self.secim and not (self.sayfa.isEnabled() and self.sayfa.isChecked()))


class OlcuPenceresi(QDialog):
    """Seçimin yerini, ölçüsünü ve açısını sayıyla yazmak için. Çoklu seçim oranını koruyarak büyür."""

    def __init__(self, ebeveyn, S):
        super().__init__(ebeveyn)
        self.setWindowTitle("Yer ve ölçü")
        self.S, tek = S, S[0] if len(S) == 1 else None
        k = (tek.x, tek.y, tek.x + tek.w, tek.y + tek.h) if tek else T.kapsam(S)
        f, self.k = QFormLayout(self), {}
        for ad, yazi, deger, az, acik in (("x", "Soldan", k[0], -T.SINIR, True), ("y", "Üstten", k[1], -T.SINIR, True),
                                          ("w", "En", k[2] - k[0], 1, k[2] - k[0] >= 1 and not (tek and tek.tur == "yazi")),
                                          ("h", "Boy", k[3] - k[1], 1, k[3] - k[1] >= 1 and bool(tek) and tek.tur != "yazi"),
                                          ("aci", "Açı", tek.aci if tek else 0, -360, bool(tek) and not tek.noktalar)):
            q = self.k[ad] = QDoubleSpinBox()
            q.setRange(min(az, deger), T.SINIR if ad != "aci" else 360)
            q.setDecimals(1)
            q.setValue(deger)
            q.setSuffix("°" if ad == "aci" else "")
            q.setEnabled(acik)
            f.addRow(yazi, q)
        self.ilk = {ad: q.value() for ad, q in self.k.items()}
        f.addRow(_dugmeler(self))

    def sonuc(self):
        d = {ad: q.value() for ad, q in self.k.items()}
        fark = lambda ad: d[ad] - self.ilk[ad]  # dokunulmayan değer yuvarlanmasın
        L = self.S
        if len(L) == 1:
            o = L[0]
            if fark("w") or fark("h"):
                o = T.boyutla(o, d["w"] if fark("w") else o.w, d["h"] if fark("h") else o.h)
            L = [sigdir(o._replace(aci=d["aci"] % 360 if fark("aci") else o.aci))]
        elif fark("w"):
            L = [T.olcekle(o, d["w"] / self.ilk["w"], T.kapsam(L)[:2]) for o in L]
        return [o._replace(x=o.x + fark("x"), y=o.y + fark("y")) for o in L]


def adres_adi(b, adres):
    """Bağlantının ekranda okunan hâli."""
    if adres.startswith("dosya:"):
        return adres[6:]
    if adres.startswith("oge:"):
        o = next((o for o in b.ogeler if o.id == int(adres[4:])), None)
        return f"Tahtada: {yer_adi(o)}" if o else "Bağlandığı öğe silinmiş"
    return adres


def yer_adi(o):
    return o.metin.strip().split("\n")[0][:40] or adi(o)


class BaglantiPenceresi(QDialog):
    """Öğeye internet adresi, dosya ya da tahtanın başka bir yerini bağlar."""

    def __init__(self, ebeveyn, b, o, klasor=None):
        super().__init__(ebeveyn)
        self.setWindowTitle("Bağlantı")
        self.setMinimumWidth(440)
        self.klasor = klasor
        self.yer = QComboBox()
        self.yer.setMaxVisibleItems(16)
        self.yer.addItem("Seç...", "")
        for c in [*sirali_cerceveler(b), *(x for x in b.ogeler if x.tur != "cerceve" and x.metin.strip() and x.id != o.id)]:
            if c.id != o.id:
                self.yer.addItem(yer_adi(c) + (" (çerçeve)" if c.tur == "cerceve" else ""), f"oge:{c.id}")
        self.adres = QLineEdit("" if o.adres.startswith("oge:") else o.adres[6:] if o.adres.startswith("dosya:") else o.adres)
        self.adres.setPlaceholderText("ornek.com")
        self.adres.setClearButtonEnabled(True)
        self.dosya = o.adres[6:] if o.adres.startswith("dosya:") else None
        self.yer.setCurrentIndex(max(self.yer.findData(o.adres), 0))
        sec = QPushButton(tema.simge("klasor"), " Dosya seç...", autoDefault=False)
        sec.clicked.connect(self._dosya_sec)
        s = QHBoxLayout()
        s.addWidget(self.adres, 1)
        s.addWidget(sec)
        self.uyari = QLabel("Simgeye tıklayınca açılır. Boş bırakırsan bağlantı kalkar.", objectName="ipucu")
        self.uyari.setWordWrap(True)
        f = QFormLayout(self)
        f.addRow("Adres ya da dosya", s)
        f.addRow("Tahtada bir yer", self.yer)
        f.addRow(self.uyari)
        f.addRow(_dugmeler(self))
        self.adres.textEdited.connect(lambda: self.yer.setCurrentIndex(0))
        self.yer.activated.connect(lambda i: i and self.adres.clear())

    def _dosya_sec(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Bağlanacak dosya", self.klasor or "")
        if yol:
            self.dosya = os.path.normpath(yol)
            self.adres.setText(self.dosya)
            self.yer.setCurrentIndex(0)

    def sonuc(self):
        """Bağlantı; boşsa kaldırılır, anlaşılmadıysa None."""
        x = self.adres.text().strip()
        if not x:
            return self.yer.currentData()
        if x == self.dosya or os.path.isabs(x):
            return T.adres_oku("dosya:" + x) or None
        return T.adres_yazilan(x) or None

    def accept(self):
        if self.sonuc() is None:
            self.uyari.setText("Bu adres anlaşılmadı. Örnek: ornek.com ya da C:\\Belgeler\\plan.pdf")
            self.adres.setFocus()
            return
        super().accept()


class SekilDugmesi(QPushButton):
    """Kitaplıktaki şeklin küçük resmi."""

    def __init__(self, ad, ogeler):
        super().__init__()
        self.ogeler = ogeler
        self.setFixedSize(58, 50)
        self.setToolTip(ad)
        self.setAccessibleName(ad)

    def paintEvent(self, e):
        super().paintEvent(e)
        c = QPainter(self)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        x0, y0, x1, y1 = T.kapsam(self.ogeler)
        n = min(42 / max(x1 - x0, 1), 34 / max(y1 - y0, 1))
        c.translate(29, 25)
        c.scale(n, n)
        c.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
        for o in self.ogeler:
            oge_ciz(c, o)


class SekilPenceresi(QWidget):
    """Hazır şekiller ve kullanıcının kendi şekilleri. Tıklanan şekil tahtanın ortasına gelir."""
    secildi = pyqtSignal(object)
    EN = 5

    def __init__(self, ebeveyn, kendi):
        super().__init__(ebeveyn, Qt.Popup)
        self.setAttribute(Qt.WA_StyledBackground)
        self.kendi = kendi
        d = QVBoxLayout(self)
        d.setContentsMargins(12, 10, 4, 10)
        self.ekle = QPushButton("Seçileni şekillerime ekle")
        d.addWidget(self.ekle)
        self.alan = QScrollArea(widgetResizable=True)
        self.alan.setFrameShape(QScrollArea.NoFrame)
        self.alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        d.addWidget(self.alan)
        self.setFixedSize(self.EN * 62 + 38, 560)

    def kur(self, stil):
        """stil: küçük resimlerin çizileceği ayarlar; koyu panelde okunsun diye açık renklidir."""
        ic, self.d = QWidget(), {}
        d = QVBoxLayout(ic)
        d.setContentsMargins(0, 0, 8, 0)
        ornek = {**stil, "cizgi": T.ACIK, "dolgu": "", "kalinlik": 3.0, "stil": "duz", "puruz": 1, "opaklik": 1.0}
        bolumler = [(ad, [(a, L, tahtasekil.hazirla(L, ornek, "#22252b")) for a, L in S]) for ad, S in tahtasekil.SEKILLER]
        kendi = [(a, L, [o._replace(cizgi=T.uyan(o.cizgi, "#22252b"), dolgu=T.uyan(o.dolgu, "#22252b")) for o in L]) for a, L in self.kendi]
        for bolum, S in [("Kendi şekillerim", kendi), *bolumler]:
            if not S:
                continue
            d.addWidget(QLabel(bolum, objectName="ad"))
            g = QGridLayout()
            g.setSpacing(4)
            g.setColumnStretch(self.EN, 1)
            for i, (ad, L, kucuk) in enumerate(S):
                b = self.d[ad] = SekilDugmesi(ad, kucuk)
                b.clicked.connect(lambda _, L=L, h=S is not kendi: self.secildi.emit((L, h)))
                if S is kendi:
                    b.setToolTip(f"{ad}\nSağ tık: sil")
                    b.setContextMenuPolicy(Qt.CustomContextMenu)
                    b.customContextMenuRequested.connect(lambda _, i=i: self.silinecek(i))
                g.addWidget(b, i // self.EN, i % self.EN)
            d.addLayout(g)
        d.addStretch()
        self.alan.setWidget(ic)

    def silinecek(self, i):
        """Yanlış tıklama şekli götürmesin diye menüden sorulur."""
        m = QMenu(self)
        m.addAction("Şekillerimden sil", lambda: self.parent().sekil_sil(i))
        m.exec_(QCursor.pos())


# ---------- ana pencere ----------

class TahtaPenceresi(AnaPencere):
    """Her iş yeni bir tahta.Belge'dir; geçmiş bunları tutar, değişmeyen öğeler ortaktır."""
    AD, BOLUM = "Akana", 8
    bolume_git = pyqtSignal(int)
    sekiller_gonderildi = pyqtSignal(str, float, float, list)
    resim_gonderildi = pyqtSignal(str, QImage, str)
    GONDER = (("Ulukayın'daki sayfaya", "sayfa", "sayfa"), ("Umay'daki tasarıma", "tasarim", "tasarim"), ("Tulpar'daki çizime", "cizim", "kalem"),
              ("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"), ("Ülgen'deki işe katman olarak", "katman", "yeni"),
              ("Bitig'deki PDF'e, yeni sayfa olarak", "pdf", "metin_duzenle"), ("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"))
    sekil_dosyasi = None  # kendi şekillerinin yeri; uygulama açılırken verir
    kurtarma = None  # çökmeye karşı ara kaydın yeri; uygulama açılırken verir
    uygulamayi_kapat = kaynak = None

    SOL_PANEL = "Araç çubuğu", "Araç çubuğunu"
    _dene, closeEvent, belgeyi_kapat, kurtarma_sil = Studyo._dene, Studyo.closeEvent, Studyo.belgeyi_kapat, Studyo.kurtarma_sil

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.AD)
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.ad, self.proje, self.klasor = "Yeni tahta", None, None
        self.gecmis, self.sira, self.kayitli, self.anahtar = [], -1, None, ""
        self.bicim = None  # kopyalanan renk, çizgi ve yazı ayarları
        self.e_gonderler, self.kurtarilan, self.kurtar_isci = {}, None, None
        if self.kurtarma:
            self.kurtarma_kur()
        self.s = Tahta()
        self.arama = Arama(self.s)
        self.harita = tahtaharita.Harita(self.s, oge_ciz)
        self.setCentralWidget(self.s)
        self.s.degisti.connect(self.adim)
        self.s.secildi.connect(self._panel_yenile)
        self.s.durum.connect(self._durum_yaz)
        self.s.arac_bitti.connect(self._arac_bitti)
        self.s.halka_istendi.connect(self.kalem_halkasi)
        self.s.secim_bitti.connect(self._secim_bitti)
        self.s.baglanti.connect(self.baglantiya_git)
        self.s.setContextMenuPolicy(Qt.CustomContextMenu)
        self.s.customContextMenuRequested.connect(self._sag_tik)
        self.durum, self.ipucu = QLabel(), QLabel()
        for q in (self.durum, self.ipucu):
            q.setContentsMargins(8, 2, 8, 4)
        self.ipucu.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # dar pencerede kesilir, pencereyi genişletmez
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.ipucu, 1)
        self.statusBar().addPermanentWidget(self.durum)
        self._sag_kur()
        self._menu_kur()
        self._arac("sec")
        self._yenile()

    # --- kuruluş ---

    def _sag_kur(self):
        kap = self.panel = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(8)
        self.baslik = QLabel(objectName="altbaslik")
        self.baslik.setContentsMargins(4, 0, 4, 0)
        d.addWidget(self.baslik)
        def uclar(bas):
            return [(u, ad, cizgi_simgesi(1.6, uc=u, bas=bas)) for u, ad in (("", "Yok"), ("ok", "Ok"), ("ucgen", "Üçgen"), ("daire", "Daire"), ("cubuk", "Çubuk"), ("baklava", "Eşkenar dörtgen"))]
        self.p = {"cizgi": Renkler("Çizgi rengi", T.KOYULAR), "dolgu": Renkler("Dolgu", ("", *T.DOLGULAR)),
                  "doku": Secenekler("Dolgunun dokusu", [("tarama", "Tarama", None), ("capraz", "Çapraz", None), ("duz", dil.c("Düz", "cizgi"), None)]),
                  "kalinlik": Secenekler("Kalınlık", [(v, ad, cizgi_simgesi(k)) for v, ad, k in KALINLIKLAR]),
                  "stil": Secenekler("Çizgi", [(v, ad, cizgi_simgesi(2, v)) for v, ad in (("duz", dil.c("Düz", "cizgi")), ("kesik", "Kesik"), ("nokta", "Noktalı"))]),
                  "puruz": Secenekler("El titremesi", [(0, "Yok", None), (1, "Az", None), (2, "Çok", None)]),
                  "yuvarlak": Secenekler("Köşeler", [(False, "Keskin", None), (True, "Yumuşak", None)]),
                  "dik": Secenekler("Okun yolu", [(False, dil.c("Düz", "ok"), cizgi_simgesi(1.6, uc="ok")), (True, "Dik açılı", cizgi_simgesi(1.6, "dik", "ok"))]),
                  "uc_bas": Secenekler("Okun başı", uclar(True)), "uc_son": Secenekler("Okun sonu", uclar(False)),
                  "tip": Secenekler("Yazı tipi", [("el", "El yazısı", None), ("duz", dil.c("Düz", "yazi"), None), ("kitap", "Kitap", None)]),
                  "boy": Secenekler("Yazı boyu", [(20.0, "Küçük", None), (28.0, "Orta", None), (40.0, "Büyük", None), (64.0, "Dev", None)]),
                  "hiza": Secenekler("Hiza", [("sol", "Sola", "metin_sol"), ("orta", "Ortaya", "metin_orta"), ("sag", "Sağa", "metin_sag")]),
                  "dikey": Secenekler("Dikey hiza", [("ust", "Üst", None), ("orta", dil.c("Orta", "yer"), None), ("alt", "Alt", None)])}
        bolum = {}
        for ad, L in (("Renk", ("cizgi", "dolgu", "doku", "opaklik")), ("Çizgi", ("kalinlik", "stil", "puruz", "yuvarlak", "dik", "uc_bas", "uc_son")),
                      ("Yazı", ("tip", "boy", "hiza", "dikey"))):
            k = kart(d, ad)
            k.setSpacing(3)
            bolum.update(dict.fromkeys(L, k))
        self.kartlar = [k.parentWidget() for k in dict.fromkeys(bolum.values())]
        for k, w in self.p.items():
            w.secildi.connect(lambda v, k=k: self.ayarla(k, v))
            bolum[k].addWidget(w)
        o = self.p["opaklik"] = Kaydirici("Opaklık", 0, 100, 1, 100, arac=True, birim="%")
        o.degisti.connect(lambda v: self.ayarla("opaklik", v / 100))
        bolum["opaklik"].addWidget(o)
        self.duzelt_ac = QCheckBox("Şekli düzelt")
        self.duzelt_ac.setToolTip("Elle çizdiğin kutu, daire, üçgen, çizgi ve ok düzgün şekle döner (Shift+D)\nGeri alınca (Ctrl+Z) kendi çizgin geri gelir")
        self.duzelt_ac.clicked.connect(lambda: self.e_duzelt.trigger())
        bolum["kalinlik"].addWidget(self.duzelt_ac)
        self.diger_d, self.diger_acik = QPushButton(), self._ini("tahta_diger") is True
        self.diger_d.clicked.connect(self._diger_ac)
        d.addWidget(self.diger_d)
        dis, d = d, kart(d, dil.c("Düzen", "yer"))
        self.kartlar.append(d.parentWidget())
        self.isler, self.is_d = QWidget(objectName="bosluk"), {}
        s = QHBoxLayout(self.isler)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(4)
        for x in (("yukari", "Öne getir (Ctrl+])", lambda: self.sirala(1)), ("asagi", "Arkaya gönder (Ctrl+[)", lambda: self.sirala(-1)),
                  ("kopyala", "Çoğalt (Ctrl+D)", self.cogalt), ("grup", "Grupla (Ctrl+G)", self.grupla), ("kilit", "Kilitle ya da kilidini aç (Ctrl+Alt+L)", self.kilitle), None, ("sil", "Sil (Delete)", self.sil)):
            if not x:
                s.addStretch(1)
                continue
            b = QPushButton(tema.simge(x[0]), "")
            b.setToolTip(x[1])
            b.setAccessibleName(x[1])
            b.setFixedWidth(38)
            b.clicked.connect(lambda _, f=x[2]: f())
            s.addWidget(b)
            self.is_d[x[0]] = b
        self.grup_d = self.is_d["grup"]
        d.addWidget(self.isler)
        self.hiza_isler, self.dagit_d = QWidget(objectName="bosluk"), []
        s = QHBoxLayout(self.hiza_isler)
        s.setContentsMargins(0, 4, 0, 0)
        s.setSpacing(4)
        for r, ad, eksen, *oran in (*HIZALA, *DAGIT):
            b = QPushButton(tema.simge(r), "")
            b.setToolTip(ad)
            b.setAccessibleName(ad)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _, e=eksen, o=oran: self.hizala(e, *o))
            s.addWidget(b, 1)
            if not oran:
                self.dagit_d.append(b)
        d.addWidget(self.hiza_isler)
        self.zemin = Renkler("Tahtanın rengi", ZEMINLER)
        self.zemin.secildi.connect(self._zemin_sec)
        d = kart(dis, "Hazır tahtayla başla")
        self.hazirlar = d.parentWidget()  # yalnız boş tahtada görünür
        h = QHBoxLayout()
        h.setSpacing(6)
        d.addLayout(h)
        self.hazir_d = []
        for ad, ipucu, kur in tahtasekil.TAHTALAR:
            b = QToolButton(text=ad.removesuffix(" panosu"), toolTip=ipucu, toolButtonStyle=Qt.ToolButtonTextUnderIcon, objectName="hazirtahta")
            b.setAccessibleName(ad)
            b.setIconSize(QSize(80, 52))
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _, k=kur: self.hazir_tahta(k))
            h.addWidget(b, 1)
            self.hazir_d.append((b, kur))
        b = self.tahta_diger = QToolButton(autoRaise=True, toolTip="Zemin ve görünüm", popupMode=QToolButton.InstantPopup, objectName="ucnokta")
        b.setAccessibleName("Zemin ve görünüm")
        b.setIcon(tema.simge("diger"))
        d = kart(dis, "Tahtanın rengi", b)
        self.kartlar.append(d.parentWidget())
        self.zemin.baslik.hide()  # adını kartın başlığı söyler
        self.ozet_boyut = QLabel(objectName="ipucu")
        d.addWidget(self.zemin)
        d.addWidget(self.ozet_boyut)
        self.sunum_d = QPushButton(tema.simge("goz"), " Sunumu başlat")
        self.sunum_d.setToolTip("Çerçeveler slayt gibi sırayla gösterilir (Shift+F5)")
        self.sunum_d.clicked.connect(lambda: self.sunum())
        d.addWidget(self.sunum_d)
        d = kart(dis, "Öğeler")
        self.liste_kart, self._liste, self.liste_acik = d.parentWidget(), None, True
        self.liste = QListWidget(objectName="maskeler")
        self.liste.setAccessibleName("Öğeler, en üstteki başta")
        self.liste.setToolTip("Tıkla: seç ve göster. Sürükle: öne ya da arkaya al.")
        self.liste.setSelectionMode(QListWidget.ExtendedSelection)
        self.liste.setIconSize(QSize(16, 16))
        self.liste.setUniformItemSizes(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.itemSelectionChanged.connect(self._listeden_sec)
        self.liste.model().rowsMoved.connect(self._listede_tasindi)
        d.addWidget(self.liste)
        dis.addStretch(1)
        alan = QScrollArea(widgetResizable=True)
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setFixedWidth(310)
        alan.setWidget(kap)
        dok = QDockWidget("Özellikler", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(alan)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        yeni = E(m, "Yeni tahta", self.yeni_sor, "Ctrl+N", foto=False)
        ac = E(m, "Aç...", self.ac_sor, "Ctrl+O", foto=False)
        m.addSeparator()
        kaydet = E(m, "Kaydet", self.kaydet, "Ctrl+S")
        E(m, "Farklı kaydet...", lambda: self.kaydet(True), "Ctrl+Shift+S")
        m.addSeparator()
        aktar = E(m, "Dışa aktar...", self.disa_aktar, "Ctrl+E")
        E(m, "Yazdır...", self.yazdir, "Ctrl+P").setIcon(tema.simge("yazici"))
        g = self._gonder_menusu(m)
        for ad, hedef, r in self.GONDER:
            self.e_gonderler[hedef] = E(g, ad, lambda h=hedef: self.gonder(h))
            self.e_gonderler[hedef].setIcon(tema.simge(r))
        m.addSeparator()
        ayar_yeri = m.addSeparator()  # Ayarlar iki çizginin arasına girer
        E(m, "Kapat ve ana menüye dön", self.belgeyi_kapat, "Ctrl+W", foto=False)
        E(m, "Çıkış", self.close, "Ctrl+Q", foto=False)
        m = self.duzen_menu = cubuk.addMenu("Dü&zen")
        self.e_geri = E(m, "Geri al", lambda: self.git(-1), "Ctrl+Z")
        self.e_ileri = E(m, "İleri al", lambda: self.git(1), "Ctrl+Y")
        m.addSeparator()
        self.e_pano = [E(m, "Kes", lambda: self.kopyala(True), "Ctrl+X"), E(m, "Kopyala", self.kopyala, "Ctrl+C"), E(m, "Yapıştır", self.yapistir, "Ctrl+V"),
                       E(m, "Çoğalt", self.cogalt, "Ctrl+D"), E(m, "Sil", self.sil, "Delete")]
        m.addSeparator()
        E(m, "Hepsini seç", lambda: self.s.sec({o.id for o in self.b.ogeler if not o.kilitli}), "Ctrl+A")
        E(m, "Tahtada ara...", self.ara, "Ctrl+F")
        m = self.oge_menu = cubuk.addMenu("&Öğe")
        k = self.sekil_menu = m.addMenu("Şekli değiştir")
        for t in T.SEKILLER:
            E(k, next(x[1] for x in ARACLAR if x and x[0] == t), lambda t=t: self.sekil_degistir(t)).setIcon(tema.simge(SIMGE.get(t, t)))
        self.e_sekle = E(m, "Kalem izini şekle çevir", self.sekle_cevir, "Shift+S")
        self.e_kirp = E(m, "Resmi kırp", lambda: self.s.kirpmaya_basla(next(iter(self.s.secim))))
        self.e_kirpma = E(m, "Kırpmayı geri al", lambda: self.adim(T.degistir(self.b, [T.kirpmasiz(o) for o in self.s.secililer() if o.kirp])))
        m.addSeparator()
        k = self.sira_menu = m.addMenu("Sırala")
        for ad, yon, tus in (("En öne getir", 2, "Ctrl+Shift+]"), ("Öne getir", 1, "Ctrl+]"), ("Arkaya gönder", -1, "Ctrl+["), ("En arkaya gönder", -2, "Ctrl+Shift+[")):
            E(k, ad, lambda y=yon: self.sirala(y), tus)
        k = self.hiza_menu = m.addMenu("Hizala ve dağıt")
        for r, ad, eksen, *oran in (*HIZALA, *DAGIT):
            E(k, ad, lambda e=eksen, o=oran: self.hizala(e, *o)).setIcon(tema.simge(r))
        k = self.cevir_menu = m.addMenu(dil.c("Çevir", "ayna"))
        E(k, "Yatay çevir", lambda: self.cevir(0), "Shift+H").setIcon(tema.simge("ayna_x"))
        E(k, "Dikey çevir", lambda: self.cevir(1), "Shift+V").setIcon(tema.simge("ayna_y"))
        self.e_olcu = E(m, "Yer ve ölçü...", self.olcu_sor, "Ctrl+Alt+O")
        m.addSeparator()
        self.e_grupla = E(m, "Grupla", self.grupla, "Ctrl+G")
        self.e_coz = E(m, "Grubu çöz", lambda: self.grupla(True), "Ctrl+Shift+G")
        self.e_kilitle = E(m, "Kilitle", self.kilitle, "Ctrl+Alt+L")
        self.e_kilitler = E(m, "Bütün kilitleri aç", self.kilitleri_ac)
        m.addSeparator()
        self.e_bicim_al = E(m, "Biçimi kopyala", self.bicim_kopyala, "Ctrl+Alt+C")
        self.e_bicim = E(m, "Biçimi yapıştır", self.bicim_yapistir, "Ctrl+Alt+V")
        self.e_baglanti = E(m, "Bağlantı...", self.baglanti_sor, "Ctrl+Shift+K")
        self.e_baglanti_git = E(m, "Bağlantıyı aç", lambda: self.baglantiya_git(next(iter(self.s.secim))))
        self.e_oge_yok = QAction("Önce bir öğe seç.", self, enabled=False)
        m.aboutToShow.connect(self._oge_menusu)
        m.aboutToHide.connect(self._oge_menusu_kapandi)
        m = self.arac_menu = cubuk.addMenu("&Araçlar")
        araclar = m.addMenu("Araç seç")
        m.addSeparator()
        E(m, "Resim ekle...", self.resim_sor, "Ctrl+Shift+O")
        e = self.e_sekiller = E(m, "Hazır şekiller...", self.sekilleri_ac, "S")
        e.setIcon(tema.simge("sekil"))
        e.setToolTip("Hazır şekiller (S)\nAkış şeması, ekran taslağı, simgeler ve kendi şekillerin")
        g = self.hazir_menu = m.addMenu("Hazır tahta ekle")
        for ad, ipucu, kur in tahtasekil.TAHTALAR:
            E(g, ad, lambda k=kur: self.hazir_tahta(k)).setToolTip(ipucu)
        g = QActionGroup(self)
        ray = self.arac_cubugu = QToolBar("Araçlar")
        ray.setObjectName("ray")
        ray.setMovable(False)
        ray.setIconSize(QSize(20, 20))
        ray.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, ray)
        self.e_arac = {}
        for x in ARACLAR:
            if not x:
                ray.addSeparator()
                araclar.addSeparator()
                continue
            k, ad, tus, ipucu = x
            e = self.e_arac[k] = E(araclar, ad, lambda _, k=k: self._arac(k), tus, True, grup=g)
            e.setToolTip(f"{ad} ({tus})\n{ipucu}")
            e.setIcon(tema.simge(SIMGE.get(k, k)))
            ray.addAction(e)
        m.addSeparator()
        E(m, "Fosforlu kalem", lambda: self._arac("kalem", True), "Shift+P").setIcon(tema.simge("vurgu"))
        self.e_duzelt = E(m, "Çizerken şekli düzelt", self._duzelt_ac, "Shift+D", True)
        ray.addAction(self.e_sekiller)
        ray.addSeparator()
        self.e_kilit = E(m, "Aracı bırakma", lambda _: None, "Q", True)
        self.e_kilit.setIcon(tema.simge("igne"))  # kilit simgesi öğeyi kilitlemenin
        self.e_kilit.setToolTip("Aracı bırakma (Q)\nAçıkken arka arkaya çizersin; kapalıyken her şekilden sonra Seç aracına döner.")
        ray.addAction(self.e_kilit)
        m = cubuk.addMenu("&Görünüm")
        onizle = E(m, "Önizle", self.onizle, "F5")
        self.e_sunum = E(m, "Sunumu başlat", self.sunum, "Shift+F5")
        self.e_sunum.setToolTip("Sunumu başlat (Shift+F5)\nÇerçeveler sırayla tam ekran gösterilir; çerçeve yoksa tahtanın tamamı")
        m.addSeparator()
        yakinlik, izgara, paneller = (m.addMenu(ad) for ad in ("Yakınlık", "Izgara ve kılavuzlar", "Paneller"))
        self.e_izgara = E(izgara, "Noktalı zemin", self._izgara, "Ctrl+'", True)
        self.e_izgara.setChecked(True)
        self.s.izgara = True  # dışa aktarılan resme girmez
        self.e_oturt = E(izgara, "Izgaraya oturt", self._oturt, "Ctrl+Shift+'", True)
        self.e_kilavuz = E(izgara, "Hizalama kılavuzları", self._kilavuz, "Alt+S", True)
        self.e_kilavuz.setChecked(True)
        e = E(yakinlik, "Hepsini sığdır", self.s.sigdir, "Ctrl+0")
        d = QMenu(self.tahta_diger)
        d.addActions((self.e_izgara, self.e_oturt, d.addSeparator(), e))
        self.tahta_diger.setMenu(d)
        E(yakinlik, "Seçileni sığdır", lambda: self.s.sigdir(self.s.secililer()), "Ctrl+2")
        E(yakinlik, "Gerçek boy", lambda: self.s.yakinlas(0), "Ctrl+1")
        E(yakinlik, "Yakınlaştır", lambda: self.s.yakinlas(1.25), "Ctrl++")
        E(yakinlik, "Uzaklaştır", lambda: self.s.yakinlas(0.8), "Ctrl+-")
        m = cubuk.addMenu("&Yardım")
        E(m, "Beyaz tahta eğitimi", self.egitim, "F1", foto=False)
        self.ortak_yer = (cubuk.actions()[0].menu(), ayar_yeri), m  # Ayarlar ve Komut ara: Düzen kısa kalsın
        aktar = self._ust_aktar(aktar)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        for x in ((yeni, "Yeni", "yeni"), (ac, "Aç", "klasor"), (kaydet, "Kaydet", "kaydet"), None, (self.e_geri, "Geri", "geri"), (self.e_ileri, "İleri", "ileri"),
                  "bosluk", (onizle, "Önizle", "goz"), "gonder", (aktar, "Dışa aktar", "aktar")):
            if x == "bosluk":
                b = QWidget(objectName="bosluk")
                b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                t.addWidget(b)
            elif x is None:
                t.addSeparator()
            elif x == "gonder":
                self._gonder_dugmesi(t)
            else:
                e, ad, r = x
                if e is not aktar:  # onunkiler hazır
                    e.setIcon(tema.simge(r))
                    e.setIconText(f" {ad}")  # boşluk: Qt yazıyı simgeye yapıştırıyor
                    e.setToolTip(f"{e.text().rstrip('.')} ({e.shortcut().toString(QKeySequence.NativeText)})")
                t.addAction(e)
        for e in (kaydet, self.e_geri, self.e_ileri):  # yalnız simge
            e.setPriority(QAction.LowPriority)
        for e in (self.e_geri, self.e_ileri):  # Düzen menüsünde simgeli satır kalmasın
            e.setIconVisibleInMenu(False)
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(paneller, t)
        paneller.addSeparator()
        self.e_liste = E(paneller, "Öğe listesi", self._liste_ac, None, True)
        self.e_liste.setChecked(True)
        self.e_harita = E(paneller, "Küçük harita", self.harita.ac, "M", True)
        self.e_harita.setChecked(True)
        self._yuzen_kur(paneller)

    def _yuzen_kur(self, m):
        c = self.yuzen = yuzen.YuzenCubuk(self.s, self._yuzen_yeri, self._yuzen_duzenle)

        def renkler(k, ad):
            def parca(menu):
                koyu, S = T.koyu_mu(self.b.zemin), [o for o in self.s.secililer() if ilgili(k, o)]
                r = Renkler(ad, T.KOYULAR if k == "cizgi" else ("", *T.DOLGULAR))
                r.setObjectName("bosluk")
                r.setFixedWidth(230)
                r.layout().setContentsMargins(8, 4, 8, 6)
                r.yaz(getattr(S[0], k) if S else None, (T.ACIKLAR if koyu else T.KOYULAR) if k == "cizgi" else ("", *(T.KOYU_DOLGULAR if koyu else T.DOLGULAR)))
                r.secildi.connect(lambda v: (menu.close(), self.ayarla(k, v)))
                return r
            return parca
        c.renk_ekle("cizgi", "Çizgi ya da yazı rengi", renkler("cizgi", "Renk"), True)
        c.renk_ekle("dolgu", "Dolgu", renkler("dolgu", "Dolgu"))
        c.ayrac()
        c.ekle("kopyala", "kopyala", "Çoğalt (Ctrl+D)", self.cogalt)
        c.ekle("sil", "sil", "Sil (Delete)", self.sil)
        c.ekle("kilit", "kilit", "Kilidi aç (Ctrl+Alt+L)", self.kilitle)
        c.ayrac()
        c.diger_ekle((("yukari", "one", "Öne getir", "Ctrl+]", lambda: self.sirala(1)), ("asagi", "arkaya", "Arkaya gönder", "Ctrl+[", lambda: self.sirala(-1)), None,
                      ("grup", "grup", "Grupla", "Ctrl+G", self.grupla), ("baglanti", "baglanti", "Bağlantı...", "Ctrl+Shift+K", self.baglanti_sor), ("kilit", "kilitacik", "Kilitle", "Ctrl+Alt+L", self.kilitle)))
        yuzen.menuye_ekle(self, m, c)

    def _yuzen_yeri(self):
        """Seçimin tutamaçlarıyla birlikte tahtadaki yeri; araç çubuğu yakışmıyorsa None."""
        s = self.s
        S = s.secililer() if self.b and s.arac == "sec" and not s.yazan and not s.kirpma else []
        if not S:
            return None
        x0, y0, x1, y1 = T.kapsam(S)
        return yuzen.noktalar_kutusu([s.ekranda((x0, y0)), s.ekranda((x1, y1)), *(q for _, q in s.tutamaclar())])

    def _yuzen_duzenle(self, c):
        S = self.s.secililer()
        c.kilit_goster(any(o.kilitli for o in S), [k for k in ("cizgi", "dolgu") if not any(ilgili(k, o) for o in S)])
        c.e["grup"].setVisible(len(T.birimler(self.b, self.s.secim)) > 1)
        c.e["baglanti"].setVisible(len(S) == 1)
        for k in ("cizgi", "dolgu"):
            c.renk_yaz(k, next((getattr(o, k) for o in S if ilgili(k, o)), None))

    def _oge_isleri(self):
        """Öğe menüsünün seçime uyan satırları."""
        S = self.s.secililer() if self.b else []
        oynar = bool(S) and not any(o.kilitli for o in S)
        durum = {self.sira_menu.menuAction(): S, self.e_kilitle: S, self.e_bicim_al: S, self.cevir_menu.menuAction(): oynar, self.e_olcu: oynar,
                 self.e_grupla: oynar and len(T.birimler(self.b, self.s.secim)) > 1, self.e_coz: oynar and any(o.grup for o in S)}
        return [e for e in self.oge_menu.actions() if not e.isSeparator() and e.isEnabled() and durum.get(e, True)]

    def _oge_menusu(self):
        gorunen = self._oge_isleri()
        for e in self.oge_menu.actions():
            if not e.isSeparator():
                e.setVisible(e in gorunen)
        if not self.s.secim:
            self.oge_menu.insertAction(self.oge_menu.actions()[0], self.e_oge_yok)

    def _oge_menusu_kapandi(self):
        """Gizli eylemin kısayolu çalışmaz, komut arama da onu bulmaz: menü kapanınca hepsi geri gelir."""
        self.oge_menu.removeAction(self.e_oge_yok)
        for e in self.oge_menu.actions():
            e.setVisible(True)

    def _sag_tik(self, yer):
        if not self.b or self.s.is_:
            return
        if self.s.findChild(halka.Halka):  # sağ tuşa basılınca açıldı
            return
        o = T.bul(self.b, self.s.tahtada(QPointF(yer)), self.s._pay(), True)
        if o and o.id not in self.s.secim:
            self.s.sec((o.id,))
        m = QMenu(self)  # pano ve Öğe menüsünün yalnız şu an işe yarayan satırları
        m.setAttribute(Qt.WA_DeleteOnClose)
        gorunen = self._oge_isleri()
        for e in (*self.e_pano, None, *self.oge_menu.actions()):
            if e is None or e.isSeparator():
                m.addSeparator()  # boşta kalan çizgiyi Qt göstermez
            elif e in gorunen or e in self.e_pano and self.s.secim:
                m.addAction(e)
        if not self.s.secim:
            m.addActions(self.duzen_menu.actions())
        m.popup(self.s.mapToGlobal(yer))

    def kalem_halkasi(self, q, basili=False):
        """Sağ tık (Seç ve el aracında öğenin üstündeyken Ctrl + sağ tık): içte araçlar, dışta renkler ve kalınlıklar. Renk ve kalınlık seçince halka açık kalır."""
        if not self.b:
            return
        s, araclar = self.s, {x[0]: x for x in ARACLAR if x}
        D = halka.Dilim

        def kur():
            koyu = T.koyu_mu(self.b.zemin)
            renkler, adlar = (FOSFORLAR, FOSFOR_ADLARI) if s.fosfor else (T.ACIKLAR, ("Beyaz", *RENK_ADLARI[1:])) if koyu else (T.KOYULAR, RENK_ADLARI)
            L = halka.renk_dilimleri(renkler, adlar, s.stil["cizgi"], lambda r: self.ayarla("cizgi", r), self._halka_rengi)
            K = [D(ad, "", lambda v=v: self.ayarla("kalinlik", v), kalem=k, secili=v == s.stil["kalinlik"], kal=True) for v, ad, k in reversed(KALINLIKLAR)]
            A = [D(araclar[a][1], araclar[a][2], lambda a=a: self._arac(a), SIMGE.get(a, a), secili=a == s.arac and not s.fosfor) for a in HALKA_ARACLARI]
            A.insert(1, D("Fosforlu", "yarı saydam", lambda: self._arac("kalem", True), "vurgu", secili=s.fosfor))
            return [halka.Kusak(46, 88, -180 / len(A), 360, A), halka.Kusak(96, 134, -120, 240, L), halka.Kusak(96, 134, 124, 112, K)]

        def ornek(c, r, d):
            """Ortada kalemin izi; üstüne gelinen renk ya da kalınlık denenmiş görünür."""
            renk = d.dolu if d and d.dolu else s.stil["cizgi"]
            kalin = next((v for v, ad, _ in KALINLIKLAR if d and d.kalem and ad == d.ad), s.stil["kalinlik"])
            halka.iz_ciz(c, r, self.b.zemin, renk, kalin * (FOSFOR_KAT if s.fosfor else 1), s.stil["opaklik"], d.ad if d else "")
        halka.Halka(s, QPointF(q), kur, orta_ciz=ornek, basili=basili)

    def _halka_rengi(self):
        r = QColorDialog.getColor(QColor(self.s.stil["cizgi"]), self, "Çizgi rengi")
        if r.isValid():
            self.ayarla("cizgi", r.name())

    # --- geçmiş ---

    @property
    def b(self):
        return self.gecmis[self.sira][0] if self.gecmis else None

    def adim(self, b, anahtar=""):
        """Geçmişe yeni adım. Aynı anahtarlı art arda işler (kaydırıcı, ok tuşu) tek adımda birleşir."""
        if not self.b or b == self.b:
            return
        yer = b, self.s.secim
        if anahtar and anahtar == self.anahtar and self.sira:
            self.gecmis[self.sira:] = [yer]
        else:
            self.gecmis[self.sira + 1:] = [yer]
            del self.gecmis[:-300]
            self.sira = len(self.gecmis) - 1
        self.anahtar = anahtar
        self.s.yaz(*yer)
        self._yenile()

    def git(self, yon):
        self.s.yazmayi_bitir()
        if self.s.vazgec():
            return  # çizerken Ctrl+Z yalnız o çizimi bırakır
        s = self.sira + yon
        if 0 <= s < len(self.gecmis):
            self.sira, self.anahtar = s, ""
            self.s.yaz(*self.gecmis[s])
            self._yenile()

    def kaydedilmemis(self):
        return bool(self.b) and self.b != self.kayitli

    def _yenile(self):
        acik = bool(self.b)
        for e in self.foto_araclari:
            e.setEnabled(acik)
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        self.panel.setEnabled(acik)
        if self.arama.isVisible():
            self.arama.say()
        self.setWindowTitle(f"{self.ad}{' *' if self.kaydedilmemis() else ''} - {self.AD}" if acik else self.AD)
        self._panel_yenile()

    def _panel_yenile(self):
        """Sağda yalnız seçili öğelerin ya da eldeki aracın ayarları görünür; ikisi de yoksa tahtanın rengi."""
        S = [] if self.s.arac == "el" else self.s.secililer()  # el aracında seçim durur ama görünmez
        koyu, kilit = bool(self.b) and T.koyu_mu(self.b.zemin), any(o.kilitli for o in S)
        notlar = all(o.kagit for o in S) if S else self.s.arac == "not"
        turler = {"not"} if notlar else {o.tur for o in S} or ({self.s.arac} & set(T.TURLER))
        gorunen = []
        for k, w in self.p.items():
            uyan = [o for o in S if ilgili(k, o)]
            deger = (getattr(uyan[0], k) if uyan and len({getattr(o, k) for o in uyan}) == 1 else None) if S else self.s.stil[k]
            goster = bool(uyan) if S else k in NOT_AYARLARI if notlar else bool(turler & set(ILGILI[k]))
            if k == "dolgu" and notlar and not S:
                deger = T.uyan(self.s.not_rengi, self.b.zemin if self.b else "#ffffff")
            if k == "doku":
                goster = goster and (any(o.dolgu for o in uyan) if S else bool(self.s.stil["dolgu"]))
            gorunen += [k] * (goster and not kilit)
            if k == "yuvarlak":
                w.baslik.setText("Dönüşler" if turler and turler <= {"ok", "cizgi"} else "Köşeler")
            if k == "opaklik":
                w.yaz(round((1.0 if deger is None else deger) * 100))
            elif k == "cizgi":
                w.adlandir("Yazı rengi" if turler <= {"yazi", "not"} else "Çizgi rengi")
                w.yaz(deger, FOSFORLAR if self.s.fosfor and not S else T.ACIKLAR if koyu else T.KOYULAR)
            elif k == "dolgu":
                w.yaz(deger, ("", *(T.KOYU_DOLGULAR if koyu else T.DOLGULAR)))
            else:
                w.yaz(deger)
        gizli = [k for k in gorunen if k in DIGER_AYARLAR]
        if len(gizli) < 2 or len(gizli) == len(gorunen):
            gizli = []  # düğmenin kapladığı yere değmez
        acik = self.diger_acik
        self.diger_d.setVisible(bool(gizli))
        self.diger_d.setText(" Daha az ayar" if acik else " Diğer ayarlar")
        self.diger_d.setIcon(tema.simge("ok_yukari" if acik else "ok_asagi"))
        for k, w in self.p.items():
            w.setVisible(k in gorunen and (acik or k not in gizli))
        self.duzelt_ac.setVisible(not S and self.s.arac == "kalem" and not self.s.fosfor)
        self.e_sekle.setEnabled(any(o.tur == "kalem" for o in S) and not kilit)
        self.isler.setVisible(bool(S) and not yuzen.YuzenCubuk.acik)  # aynı işler seçimin üstündeki çubukta
        for k, b in self.is_d.items():
            b.setEnabled((not kilit or k in ("kilit", "yukari", "asagi", "kopyala")) and (k != "grup" or len(S) > 1))
        self.is_d["kilit"].setIcon(tema.simge("kilit" if kilit else "kilitacik"))
        self.e_kilitle.setText("Kilidi aç" if kilit else "Kilitle")
        self.e_kilitler.setEnabled(bool(self.b) and any(o.kilitli for o in self.b.ogeler))
        n = 0 if kilit or len(S) < 2 else len(T.birimler(self.b, self.s.secim))
        self.hiza_isler.setVisible(n > 1)
        self.hiza_menu.setEnabled(n > 1)
        for b in self.dagit_d:
            b.setEnabled(n > 2)
        self.sekil_menu.setEnabled(not kilit and any(o.tur in T.SEKILLER for o in S))
        self.e_baglanti.setEnabled(len(S) == 1 and not kilit)
        self.e_baglanti_git.setEnabled(len(S) == 1 and bool(S[0].adres))
        self.e_kirp.setEnabled(len(S) == 1 and S[0].tur == "resim" and not kilit)
        self.e_kirpma.setEnabled(any(o.kirp for o in S) and not kilit)
        self.e_bicim.setEnabled(bool(S and self.bicim) and not kilit)
        self.zemin.setVisible(not turler)
        self.tahta_diger.setVisible(not turler)
        bos = bool(self.b) and not self.b.ogeler and not turler
        self.hazirlar.setVisible(bos)
        if bos and self.hazir_d[0][0].icon().isNull():
            for b, kur in self.hazir_d:
                b.setIcon(tahta_simgesi(kur))
        self.sunum_d.setVisible(not turler and bool(self.b) and any(o.tur == "cerceve" for o in self.b.ogeler))
        self.ozet_boyut.setVisible(not turler and bool(self.b and self.b.ogeler))
        if self.b and self.b.ogeler and not turler:
            r = T.kapsam(self.b.ogeler)
            self.ozet_boyut.setText(f"{len(self.b.ogeler)} öğe, {round(r[2] - r[0])} × {round(r[3] - r[1])} px")
        bos_karti_gizle(*self.kartlar)
        self.zemin.yaz(self.b.zemin if self.b else None)
        self.baslik.setText(f"{len(S)} öğe seçili" if len(S) > 1 else "Fosforlu kalem" if self.s.fosfor and not S else ADLAR[turler.pop()] + (" (kilitli)" if kilit else "") if turler else "Tahta")
        self._durum_yaz()
        self._liste_yenile()

    # --- öğe listesi ---

    def _liste_yenile(self):
        """Listede en üstteki öğe en başta durur; yalnız değişince yeniden kurulur."""
        L = self.liste
        self.liste_kart.setVisible(self.liste_acik and bool(self.b and self.b.ogeler))
        if self.liste_kart.isHidden():
            return
        ogeler = self.b.ogeler[:-LISTE_SINIRI - 1:-1] if self.b else ()
        yeni = [(o.id, (o.metin.strip().split("\n")[0][:40] or adi(o)) + (" (kilitli)" if o.kilitli else ""), "not" if o.kagit else o.tur) for o in ogeler]
        L.blockSignals(True)
        if yeni != self._liste:
            self._liste = yeni
            L.clear()
            for no, ad, tur in yeni:
                w = QListWidgetItem(tema.simge("ac" if tur == "resim" else SIMGE.get(tur, tur)), ad)
                w.setData(Qt.UserRole, no)
                w.setToolTip(ADLAR[tur])
                L.addItem(w)
            L.setFixedHeight(min(230, L.sizeHintForRow(0) * len(yeni) + 4))
            L.setDragDropMode(QListWidget.InternalMove if self.b and len(self.b.ogeler) <= LISTE_SINIRI else QListWidget.NoDragDrop)
        secili = None
        for i, (no, _, _) in enumerate(yeni):
            w = L.item(i)
            if w.isSelected() != (no in self.s.secim):
                w.setSelected(no in self.s.secim)
            secili = secili or (w if no in self.s.secim else None)
        if secili and not L.hasFocus():
            L.scrollToItem(secili)
        L.blockSignals(False)

    def _listeden_sec(self):
        idler = {w.data(Qt.UserRole) for w in self.liste.selectedItems()}
        self.s.yazmayi_bitir()
        if self.s.arac != "sec":
            self._arac("sec")
        self.s.sec(idler)
        w = self.liste.currentItem()
        if w and w.data(Qt.UserRole) in self.s.secim:
            self.s.goster(self.s.oge(w.data(Qt.UserRole)))

    def _listede_tasindi(self, *_):
        sira = {self.liste.item(i).data(Qt.UserRole): -i for i in range(self.liste.count())}
        if self.b and set(sira) == {o.id for o in self.b.ogeler}:
            self._liste = None
            b = self.b._replace(ogeler=tuple(sorted(self.b.ogeler, key=lambda o: sira[o.id])))
            QTimer.singleShot(0, lambda: self.adim(b))  # liste sürüklemeyi bitirmeden yeniden kurulmasın

    def _liste_ac(self, v):
        self.liste_acik = v
        self._liste_yenile()

    def _diger_ac(self):
        self.diger_acik = not self.diger_acik
        self._ini("tahta_diger", self.diger_acik)
        self._panel_yenile()

    def _durum_yaz(self):
        self.ipucu.setText(next(x[3] for x in ARACLAR if x and x[0] == self.s.arac) if self.b else "")
        self.durum.setText(f"{len(self.b.ogeler)} öğe   ·   %{round(self.s.n * 100)}" if self.b else "")

    # --- araç ve ayar ---

    def _arac(self, k, fosfor=False):
        self.s.arac_sec(k)
        self.s.fosfor_sec(fosfor)  # süren yazı ya da çizgi biterken kısa süre Seç aracına dönebilir
        self.e_arac[k].setChecked(True)
        self._panel_yenile()

    def _arac_bitti(self):
        if not self.e_kilit.isChecked() and self.s.arac != "sec":
            secim = self.s.secim
            self._arac("sec")
            self.s.sec(secim)

    def _secim_bitti(self):
        """Çevrilenler seçili kalır; hemen taşınabilsinler diye Seç aracına dönülür."""
        if self.s.secim:
            self._arac("sec")

    def _uygula(self, o, ayarlar):
        """İşine yarayan ayarları öğeye verir."""
        yeni = {k: v for k, v in ayarlar.items() if ilgili(k, o)}
        if yeni.get("dik", o.dik) != o.dik:  # düz oka dönünce dirsekler kalmasın
            o = T.noktali(o, [T.mutlak(o)[0], T.mutlak(o)[-1]])._replace(dirsek=0.0)
        if o.kagit and not yeni.get("dolgu", True):  # renksiz not olmaz
            del yeni["dolgu"]
        o = o._replace(**yeni)
        return sigdir(o) if any(k in yeni for k in ("tip", "boy", "hiza")) else o

    def _oynar(self):
        """Seçim değiştirilebilir mi; kilitliyse nedenini söyler."""
        if self.s.kilitli():
            self.statusBar().showMessage("Bu öğe kilitli. Önce kilidini aç (Ctrl+Alt+L).", 6000)
            return False
        return bool(self.s.secim)

    def ayarla(self, k, v):
        """Seçili öğelere uygular; sonra çizilecekler de öyle olur."""
        S = self.s.secililer()
        if k == "dolgu" and (all(o.kagit for o in S) if S else self.s.arac == "not"):
            self.s.not_rengi = v or self.s.not_rengi
        else:
            self.s.stil[k] = v
        L = [self._uygula(o, {k: v}) for o in self.s.secililer() if ilgili(k, o) and not o.kilitli]
        if L:
            self.adim(T.degistir(self.b, L), k if k == "opaklik" else "")
        self._panel_yenile()

    def ara(self):
        self.s.yazmayi_bitir()
        if self.s.arac != "sec":
            self._arac("sec")
        self.arama.ac()

    def bicim_kopyala(self):
        S = self.s.secililer()
        if not S:
            self.statusBar().showMessage("Önce biçimi alınacak öğeyi seç.", 6000)
            return
        o = S[0]
        self.bicim = {k: getattr(o, k) for k in self.s.stil if ilgili(k, o)}
        self._panel_yenile()
        self.statusBar().showMessage("Biçim kopyalandı. Başka öğeleri seçip Ctrl+Alt+V'ye bas.", 6000)

    def bicim_yapistir(self):
        if self.bicim and self._oynar():
            self.adim(T.degistir(self.b, [self._uygula(o, self.bicim) for o in self.s.secililer()]))

    def sekil_degistir(self, tur):
        if self._oynar():
            self.adim(T.degistir(self.b, [sigdir(o._replace(tur=tur, kagit=False)) for o in self.s.secililer() if o.tur in T.SEKILLER]))

    def _duzelt_ac(self, v):
        self.s.duzelt = v
        self.duzelt_ac.setChecked(v)

    def sekle_cevir(self):
        """Seçili kalem izlerini benzedikleri şekle çevirir."""
        b, L = self.b, [o for o in self.s.secililer() if o.tur == "kalem"]
        for o in L:
            if any(x.id == o.id for x in b.ogeler):  # okun başına katılan çizgi artık yok
                b = tahtatani.cevir(b, o.id, self.s._bag) or b
        if b != self.b:
            self.adim(b)
        elif L:
            self.bildir("Bu iz bir şekle benzemiyor.")
            self.bildirim_sure.start()

    def hizala(self, eksen, oran=None):
        """oran verilmezse aralıkları eşitler."""
        if self._oynar():
            i = "xy".index(eksen)
            self.adim(T.dagit(self.b, self.s.secim, i) if oran is None else T.hizala(self.b, self.s.secim, i, oran))

    def cevir(self, i):
        if self._oynar():
            b = T.cevir(self.b, self.s.secim, i)
            self.adim(b._replace(ogeler=tuple(o._replace(resim=resim_cevir(o.resim, i)) if o.resim and o.id in self.s.secim else o for o in b.ogeler)))

    def kilitle(self):
        S = self.s.secililer()
        self.adim(T.degistir(self.b, [o._replace(kilitli=not S[0].kilitli) for o in S]) if S else self.b)

    def kilitleri_ac(self):
        self.adim(self.b._replace(ogeler=tuple(o._replace(kilitli=False) for o in self.b.ogeler)))

    def olcu_sor(self):
        if self._oynar():
            d = OlcuPenceresi(self, self.s.secililer())
            if d.exec_() == QDialog.Accepted:
                L, b = d.sonuc(), self.b
                for o in L:
                    if o.tur == "cerceve":  # içindekiler de gelir
                        once = self.s.oge(o.id)
                        b = T.tasi(b, T.icindekiler(b, {o.id}) - self.s.secim, o.x - once.x, o.y - once.y)
                self.adim(T.degistir(b, L))
        elif not self.s.secim:
            self.statusBar().showMessage("Önce bir öğe seç.", 6000)

    def baglanti_sor(self):
        if len(self.s.secim) != 1 or not self._oynar():
            return
        o = self.s.secililer()[0]
        d = BaglantiPenceresi(self, self.b, o, self.klasor)
        if d.exec_() == QDialog.Accepted and d.sonuc() != o.adres:
            self.adim(T.degistir(self.b, [o._replace(adres=d.sonuc())]))

    def baglantiya_git(self, no):
        """Tahtadaki yere gider, internet adresini tarayıcıda açar. Dosyayı sorarak açar; belge olmayanın yalnız klasörünü gösterir."""
        o = self.s.oge(no)
        if not o or not o.adres:
            return
        if o.adres.startswith("oge:"):
            if not (h := self.s.oge(int(o.adres[4:]))):
                self.statusBar().showMessage("Bağlandığı öğe silinmiş.", 6000)
                return
            self.s.sec((h.id,))
            self.s.sigdir([h]) if h.tur == "cerceve" else self.s.goster(h)
            return
        if not o.adres.startswith("dosya:"):
            QDesktopServices.openUrl(QUrl(o.adres))
            return
        yol = o.adres[6:]
        belge = Path(yol).suffix.lower() in BELGELER
        soru = "Bu dosya açılsın mı?" if belge else "Bu dosya buradan açılmaz. Bulunduğu klasör gösterilsin mi?"
        if QMessageBox.question(self, "Bağlantı", f"{soru}\n\n{yol}") != QMessageBox.Yes:
            return
        hedef = yol if belge else os.path.dirname(yol)
        if not os.path.exists(hedef) or not belge and not os.path.isdir(hedef):
            QMessageBox.warning(self, "Bağlantı", f"Bulunamadı: {hedef}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(hedef))

    def _renkleri_uydur(self, zemin):
        self.s.stil.update({k: T.uyan(self.s.stil[k], zemin) for k in ("cizgi", "dolgu")})
        self.s.obur["cizgi"] = T.uyan(self.s.obur["cizgi"], zemin)

    def _zemin_sec(self, r):
        self._renkleri_uydur(r)
        self.adim(T.zemin_yaz(self.b, r))

    def _izgara(self, v):
        self.s.izgara = v
        self.s.update()

    def _oturt(self, v):
        """Noktalar görünmüyorsa oturtma anlaşılmaz: onları da açar."""
        self.s.oturt = v
        if v and not self.e_izgara.isChecked():
            self.e_izgara.trigger()

    def _kilavuz(self, v):
        self.s.kilavuzlu = v

    def sirala(self, yon):
        self.adim(T.sirala(self.b, self.s.secim, yon))

    def grupla(self, coz=False):
        if self._oynar() and (coz or len(self.s.secim) > 1):
            self.adim(T.grupla(self.b, self.s.secim, coz))

    def sil(self):
        if self._oynar():
            self.adim(T.sil(self.b, self.s.secim))

    def _ekle(self, ogeler, dx=0, dy=0):
        b, idler = T.ekle(self.b, [o._replace(kilitli=False) for o in ogeler], dx, dy)
        self._arac("sec")
        self.s.secim = idler
        self.adim(b)

    def cogalt(self):
        if self.s.secim:
            self._ekle(self.s.kopyalanacak(), 20, 20)

    def _bakilan(self):
        """Yapıştırılanın geleceği yer: imleç tahtanın üstündeyse orası, değilse ortası."""
        q = self.s.mapFromGlobal(self.cursor().pos())
        return self.s.tahtada(QPointF(q if self.s.rect().contains(q) and self.isActiveWindow() else self.s.rect().center()))

    def _ortala(self, ogeler, p):
        x0, y0, x1, y1 = T.kapsam(ogeler)
        self._ekle(ogeler, p[0] - (x0 + x1) / 2, p[1] - (y0 + y1) / 2)

    # --- hazır şekiller ---

    def sekilleri_ac(self):
        self.s.yazmayi_bitir()
        kendi = tahtasekil.kendi_oku(self.sekil_dosyasi) if self.sekil_dosyasi else []
        p = self.sekiller = SekilPenceresi(self, kendi)
        p.setAttribute(Qt.WA_DeleteOnClose)
        p.ekle.setEnabled(bool(self.s.secim and self.sekil_dosyasi))
        p.ekle.setToolTip("Seçtiğin öğeler tek şekil olarak saklanır, her tahtada kullanırsın" if self.s.secim else "Önce tahtada bir ya da birkaç öğe seç")
        p.ekle.clicked.connect(self.sekil_ekle)
        p.secildi.connect(self._sekil_koy)
        p.kur(self.s.stil)
        k = self.arac_cubugu.widgetForAction(self.e_sekiller)
        yer = k.mapToGlobal(k.rect().topRight())
        alt = self.mapToGlobal(self.rect().bottomLeft()).y()
        p.move(yer.x() + 8, max(self.mapToGlobal(self.rect().topLeft()).y(), min(yer.y() - 200, alt - p.height() - 40)))
        p.show()

    def hazir_tahta(self, kur):
        """Hazır tahtayı koyar; tahta doluysa öbür öğelerin sağına. Tek geri alma adımıdır."""
        self.s.yazmayi_bitir()
        L = [sigdir(o) for o in tahtasekil.tahta_kur(kur, self.b.zemin)]
        dolu, yeni = T.kapsam(self.b.ogeler) if self.b.ogeler else None, T.kapsam(L)
        self._ekle(L, *((dolu[2] + 120 - yeni[0], dolu[1] - yeni[1]) if dolu else (0, 0)))
        S = self.s.secililer()
        self.s.sec(())
        self.s.sigdir(S)

    def _sekil_koy(self, secilen):
        L, hazir = secilen
        self.sekiller.close()
        self._ortala(tahtasekil.hazirla(L, self.s.stil, self.b.zemin) if hazir else L, self._bos_yer())

    def _bos_yer(self):
        """Görünen yerin ortası; art arda eklenenler üst üste binmesin diye doluysa biraz yanı."""
        x, y = self.s.tahtada(QPointF(self.s.rect().center()))
        dolu = [T.orta(o) for o in self.b.ogeler]
        while any(math.dist((x, y), m) < 15 for m in dolu):
            x, y = x + 30, y + 30
        return x, y

    def sekil_ekle(self):
        S = self.s.secililer()
        self.sekiller.close()
        ad, tamam = QInputDialog.getText(self, "Şekillerime ekle", "Şeklin adı:", text=next((o.metin.split("\n")[0][:30] for o in S if o.metin), "Şeklim"))
        if tamam and S:
            idler = {o.id for o in S}
            S = [o._replace(bas=o.bas if o.bas and o.bas.id in idler else None, son=o.son if o.son and o.son.id in idler else None) for o in S]
            if self._sekilleri_yaz([(ad.strip() or "Şeklim", S), *tahtasekil.kendi_oku(self.sekil_dosyasi)][:tahtasekil.EN_COK_KENDI]):
                self.bildir("✓ Şekillerime eklendi")
                self.bildirim_sure.start()

    def sekil_sil(self, i):
        L = tahtasekil.kendi_oku(self.sekil_dosyasi)
        del L[i:i + 1]
        self.sekiller.close()
        self._sekilleri_yaz(L)

    def _sekilleri_yaz(self, L):
        return self._dene("Şekiller kaydedilemedi", lambda: dosya.bayt_yaz(self.sekil_dosyasi, tahtasekil.kendi_yaz(L)))

    def kopyala(self, kes=False):
        S = self.s.kopyalanacak()
        if not S:
            self.statusBar().showMessage("Önce kopyalanacak öğeyi seç.", 6000)
            return
        m = QMimeData()
        m.setData(PANO, T.yaz(T.Belge(tuple(S), self.b.zemin)))
        if any(o.metin for o in S):
            m.setText("\n".join(o.metin for o in S if o.metin))
        try:
            m.setImageData(resme(S, self.b.zemin, 2))
        except ValueError:
            pass  # çok büyük seçim yalnız tahtaya yapıştırılabilir
        QApplication.clipboard().setMimeData(m)
        if kes and self._oynar():
            self.adim(T.sil(self.b, {o.id for o in S if not o.kilitli or o.id in self.s.secim}))  # çerçevenin içindeki kilitli öğe kalır

    def yapistir(self):
        m, p = QApplication.clipboard().mimeData(), self._bakilan()
        if m.hasFormat(PANO):  # Windows panodaki verinin sonuna sıfır baytları ekleyebilir
            self._dene("Yapıştırılamadı", lambda: self._ortala(T.oku(bytes(m.data(PANO)).rstrip(b"\0")).ogeler, p))
        elif m.hasImage():
            t = QBuffer()
            t.open(QBuffer.WriteOnly)
            QImage(m.imageData()).save(t, "PNG")
            self._dene("Yapıştırılamadı", lambda: self.resim_koy(bytes(t.data()), p))
        elif m.hasText() and m.text().strip():
            self._ortala([sigdir(self.s._yeni_oge("yazi", metin=m.text()[:20_000].replace("\r\n", "\n").replace("\t", "    "), hiza="sol"))], p)
        else:
            self.statusBar().showMessage("Panoda yapıştırılacak bir şey yok.", 6000)

    def resim_koy(self, veri, p=None):
        veri, w, h = resim_hazirla(veri)
        k = min(1.0, 600 / max(w, h))
        self._ortala([T.Oge(1, "resim", w=w * k, h=h * k, resim=veri)], p or self.s.tahtada(QPointF(self.s.rect().center())))

    def resim_al(self, im):
        """Öbür modülden gelen resim."""
        if max(im.width(), im.height()) > 2400:
            im = im.scaled(2400, 2400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        if im.hasAlphaChannel():
            a = im.convertToFormat(QImage.Format_Alpha8)
            if all(min(a.constScanLine(y).asstring(a.width())) == 255 for y in range(a.height())):
                im = im.convertToFormat(QImage.Format_RGB32)  # saydam yeri yoksa JPEG olur, tahta dosyası şişmez
        t = QBuffer()
        t.open(QBuffer.WriteOnly)
        saydam = im.hasAlphaChannel()
        if not im.save(t, "PNG" if saydam else "JPEG", -1 if saydam else 92):
            raise ValueError("Resim alınamadı.")
        self.s.yazmayi_bitir()
        self.resim_koy(bytes(t.data()), self._bos_yer())

    def pano_al(self, resimler, renkler):
        """Moodboard: uint8 RGB resimler kırpılmadan satır satır dizilir, altına ortak renkleri gelir; hepsi ayrı ayrı taşınır, tek geri almayla gider."""
        kutular = coklu.yan_yana([r.shape[1] / r.shape[0] for r in resimler], 1200, 300, 16)
        L = []
        for r, (x, y, w, h) in zip(resimler, kutular):
            L.append(T.Oge(len(L) + 1, "resim", x=x, y=y, w=w, h=h, resim=cv2.imencode(".jpg", cv2.cvtColor(r, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()))
        alt = max(y + h for _, y, _, h in kutular) + 24
        for i, (r, g, b) in enumerate(renkler):
            renk = f"#{r:02x}{g:02x}{b:02x}"
            L.append(T.Oge(len(L) + 1, "elips", x=i * 96, y=alt, w=80, h=80, cizgi=renk, dolgu=renk, doku="duz", puruz=0))
        self.s.yazmayi_bitir()
        self._ortala(L, self._bos_yer())
        self.s.sigdir()

    def resim_sor(self):
        yol = QFileDialog.getOpenFileName(self, "Resim ya da SVG ekle", self.klasor or "", f"Resimler ({' '.join('*' + u for u in (*RESIMLER, *SVG))})")[0]
        if yol:
            self._dosya_koy(Path(yol))

    def _dosya_koy(self, yol, p=None):
        self._dene("Eklenemedi", lambda: (self.svg_koy if yol.suffix.lower() in SVG else self.resim_koy)(yol.read_bytes(), p))

    def svg_koy(self, veri, p=None):
        """SVG'yi açık tahtaya ekler; parçaları birlikte taşınsın diye gruplanır, Grubu çöz ayırır."""
        import tahtasvg
        L, resim = tahtasvg.oku(veri, sigdir)
        self._ortala([o._replace(grup=1) if len(L) > 1 else o for o in L], p or self.s.tahtada(QPointF(self.s.rect().center())))
        self._svg_uyari(resim)

    def _svg_uyari(self, resim):
        if resim:
            self.bildir(f"SVG'nin {resim} parçası tahtada çizilemediği için resim olarak geldi.")
            self.bildirim_sure.start()

    # --- dosya ---

    def _baslat(self, b, ad, proje=None, degisti=False):
        self.kurtarma_sil()
        self.s.yazmayi_bitir()
        self.s.vazgec()
        self.ad, self.proje, self.anahtar = ad, proje, ""
        self.arama.hide()
        self.gecmis, self.sira = [(b, frozenset())] if b else [], 0 if b else -1
        self.kayitli = None if degisti else b
        self.s.yaz(b)
        if b:
            self._renkleri_uydur(b.zemin)
            self.s.sigdir()
        self._arac("sec")
        self._yenile()

    def yeni(self):
        self._baslat(T.Belge(), "Yeni tahta")

    def yeni_sor(self):
        if self.birakilabilir():
            self.yeni()

    def proje_yukle(self, yol):
        """.tht tahtasını, .excalidraw çizimini ya da SVG'yi açar."""
        yol = Path(yol)
        if not self.birakilabilir():
            return

        def f():
            veri = yol.read_bytes()
            self.klasor = str(yol.parent)
            if yol.suffix.lower() in SVG:
                import tahtasvg
                L, resim = tahtasvg.oku(veri, sigdir)
                self._baslat(T.Belge(tuple(L)), yol.stem, degisti=True)
                self.son_ekle(yol)
                return self._svg_uyari(resim)
            if yol.suffix.lower() != ".excalidraw":
                return self._baslat(T.oturt(T.oku(veri)), yol.name, str(yol))
            b, eksik = T.excalidraw_oku(veri)
            L = []
            for o in b.ogeler:  # yazı tipi farklı: kutu yeniden ölçülür, ortası yerinde kalır
                y = sigdir(o)
                L.append(y._replace(y=o.y + (o.h - y.h) / 2) if o.tur == "yazi" else y)
            self._baslat(b._replace(ogeler=tuple(L)), yol.stem, degisti=True)
            self.son_ekle(yol)
            if eksik:
                self.bildir(f"{eksik} öğe alınamadı: bu türü ya da resmini tanımıyoruz.")
                self.bildirim_sure.start()
        self._dene("Açılamadı", f)

    def ac_sor(self):
        yol = QFileDialog.getOpenFileName(self, "Aç", self.klasor or "", f"Tahtalar ({' '.join('*' + u for u in DOSYALAR)})")[0]
        if yol:
            self.proje_yukle(yol)

    def dragEnterEvent(self, e):
        L = e.mimeData().urls()
        if len(L) == 1 and L[0].isLocalFile() and Path(L[0].toLocalFile()).suffix.lower() in (*DOSYALAR, *RESIMLER):
            e.acceptProposedAction()

    def dropEvent(self, e):
        yol = Path(e.mimeData().urls()[0].toLocalFile())
        if yol.suffix.lower() in DOSYALAR and not (yol.suffix.lower() in SVG and self.b and self.b.ogeler):  # dolu tahtaya bırakılan SVG eklenir
            self.proje_yukle(yol)
        elif self.b:
            self._dosya_koy(yol, self.s.tahtada(QPointF(self.s.mapFrom(self, e.pos()))))

    def _hedef_sor(self, baslik, uzanti, tur):
        ilk = Path(self.klasor or Path.home())
        yol = QFileDialog.getSaveFileName(self, baslik, str(dosya.bos_ad(ilk / f"{self._sade_ad()}{uzanti}")), tur)[0]
        if not yol:
            return None
        yol = Path(yol if yol.lower().endswith(uzanti) else yol + uzanti)
        self.klasor = str(yol.parent)
        return yol

    def _sade_ad(self):
        return self.ad[:-4] if self.ad.lower().endswith(".tht") else self.ad

    def kaydet(self, farkli=False):
        self.s.yazmayi_bitir()
        yol = Path(self.proje) if self.proje and not farkli else self._hedef_sor("Kaydet", ".tht", "Tahta (*.tht)")
        if not yol or not self._dene("Kaydedilemedi", lambda: dosya.bayt_yaz(yol, T.yaz(self.b))):
            return False
        self.ad, self.proje, self.kayitli, self.anahtar = yol.name, str(yol), self.b, ""
        self.kurtarma_sil()
        self._yenile()
        self.bildir(f"✓ Kaydedildi: {yol.name}", yol)
        return True

    proje_kaydet = kaydet  # öbür modüllerdeki adı

    def _dolu(self):
        self.s.yazmayi_bitir()
        if not self.b.ogeler:
            self.statusBar().showMessage("Tahta boş. Önce bir şey çiz.", 6000)
        return bool(self.b.ogeler)

    def disa_aktar(self):
        if not self._dolu():
            return
        d = AktarPenceresi(self, self.b, self.s.secim)
        if d.exec_() != QDialog.Accepted:
            return
        tur = d.tur.currentData()
        ad = ".excalidraw" if tur == "excalidraw" else tur.upper()
        yol = self._hedef_sor(f"{ad} olarak dışa aktar", f".{tur}", f"{ad} (*.{tur})")
        if yol:
            self.aktar(yol, d.kat.currentData(), d.zemin.isChecked(), d.secili.isChecked() and d.secili.isEnabled(), d.sayfa.isChecked() and d.sayfa.isEnabled())

    def aktar(self, yol, kat=2, zemin=True, secili=False, cerceveler=False):
        """Uzantısına göre PNG, SVG, PDF ya da .excalidraw yazar. cerceveler: PDF'te her çerçeve ayrı sayfa olur."""
        L, r, alan = self.s.kopyalanacak() if secili else self.b.ogeler, self.b.zemin if zemin else None, None
        if secili and len(self.s.secim) == 1 and (c := self.s.secililer()[0]).tur == "cerceve" and yol.suffix.lower() != ".excalidraw":
            L, alan = cerceve_ici(self.b, c), QRectF(c.x, c.y, c.w, c.h)

        def f():
            if yol.suffix.lower() == ".svg":
                return dosya.bayt_yaz(yol, svg(L, r, alan).encode())
            if yol.suffix.lower() == ".pdf":
                return dosya.bayt_yaz(yol, pdf([(cerceve_ici(self.b, c), r, QRectF(c.x, c.y, c.w, c.h)) for c in sirali_cerceveler(self.b)] if cerceveler else [(L, r, alan)]))
            if yol.suffix.lower() == ".excalidraw":
                return dosya.bayt_yaz(yol, excalidraw(L, self.b.zemin))
            t = QBuffer()
            t.open(QBuffer.WriteOnly)
            if not resme(L, r, kat, alan).save(t, "PNG"):
                raise OSError("Resim yazılamadı.")
            dosya.bayt_yaz(yol, bytes(t.data()))
        if self._dene("Dışa aktarılamadı", f):
            self.bildir(f"✓ Aktarıldı: {yol.name}", yol)

    def buyuk(self, zeminli=True):
        """Tahtanın tamamı, uzun kenarı 2400 piksele yakın."""
        r = _alan(self.b.ogeler)
        return resme(self.b.ogeler, self.b.zemin if zeminli else None, min(4.0, 2400 / max(r.width(), r.height())))

    def onizle(self):
        if a := self._onizlenen():
            Onizleme(self, *a).exec_()

    def _onizlenen(self):
        return (self.ad, lambda _: self.buyuk()) if self._dolu() else None

    def _slaytlar(self):
        """([(öğeler, zemin, alan)], başlanacak sıra): her çerçeve bir slayt, çerçeve yoksa tahtanın tamamı. Seçili çerçeveden başlar."""
        C = sirali_cerceveler(self.b)
        if not C:
            return [(self.b.ogeler, self.b.zemin, _alan(self.b.ogeler))], 0
        return ([(cerceve_ici(self.b, c), self.b.zemin, QRectF(c.x, c.y, c.w, c.h)) for c in C],
                next((i for i, c in enumerate(C) if c.id in self.s.secim), 0))

    def sunum(self):
        if self._dolu():
            L, no = self._slaytlar()
            tahtasunum.Sunum(self, L, oge_ciz, no).exec_()

    def gonder(self, hedef):
        """Tulpar'a ve Ulukayın'a düzenlenebilir şekil, ötekilere resim olarak. Başka işin üstüne konacaksa arkası saydam gider; koyu tahta açık renkli çizgileri görünsün diye zeminiyle."""
        if not self._dolu():
            return
        koyu = T.koyu_mu(self.b.zemin)
        if hedef in ("cizim", "sayfa"):
            from tahtakatman import EN_COK_KATMAN, katmanlar
            w, h, L = katmanlar(self.b.ogeler, self.b.zemin if koyu else None)
            if len(L) <= EN_COK_KATMAN:
                self.sekiller_gonderildi.emit(hedef, w, h, L)
                return
            self.bildir("Tahta çok kalabalık: tek resim olarak gönderildi.")
            self.bildirim_sure.start()
        self.resim_gonderildi.emit(hedef, self.buyuk(hedef in ("foto", "tuval", "pdf") or koyu), self._sade_ad())

    def resim_yaz(self, yol, im):
        if not im.save(yol, "PNG"):
            raise OSError("Resim yazılamadı.")

    def ozet(self):
        if not self.b:
            return None
        d = self.kaydedilmemis()
        return {"ad": self.ad, "uyari": d, "durum": "Kaydedilmedi" if d else "Kaydedildi" if self.proje else "Değişiklik yok"}

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        self.s.yazmayi_bitir()
        if not self.kaydedilmemis():
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "Tahtadaki değişiklikler kaydedilmedi.", parent=self)
        kaydet = k.addButton("Kaydet", QMessageBox.AcceptRole)
        at = k.addButton("Kaydetme", QMessageBox.DestructiveRole)
        k.addButton("Vazgeç", QMessageBox.RejectRole)
        k.exec_()
        return self.kaydet() if k.clickedButton() is kaydet else k.clickedButton() is at

    def belge_birak(self):
        self._baslat(None, "Yeni tahta")

    def kurtarma_yaz(self):
        """Kaydedilmemiş işi arka planda ayrı dosyaya yazar; program çökerse açılışta geri gelir."""
        b = self.b
        if self.kurtar_isci and self.kaydedilmemis() and b is not self.kurtarilan:
            self.kurtarilan = b
            self.kurtar_isci.ekle("", lambda: dosya.bayt_yaz(self.kurtarma, T.yaz(b)))

    def kurtar(self):
        """Ara kaydı kaydedilmemiş iş olarak açar."""
        self._baslat(T.oturt(T.oku(self.kurtarma.read_bytes())), "Kurtarılan tahta", degisti=True)
        self.kurtarma_yaz()

    def egitim(self):
        from egitim import tahta_egitimi
        tahta_egitimi(self)
