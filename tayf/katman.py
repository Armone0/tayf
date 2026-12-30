# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Katman Stüdyosu: katman, maske, boyama, seçim. Çizim bölümü (cizim.py) aynı belgeyi ve tuvali kullanır."""
import base64
import copy
import hashlib
import io
import itertools
import json
import math
import os
import pickle
import re
import shutil
import time
import zipfile
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PyQt5.QtCore import QBuffer, QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QIcon, QImage, QImageReader, QKeySequence, QLinearGradient, QPainter,
                         QPainterPath, QPainterPathStroker, QPen, QPixmap, QPolygonF, QRadialGradient, QTransform)
from PyQt5.QtWidgets import (
    QAbstractSpinBox, QAction, QActionGroup, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QFileDialog,
    QFontComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QToolBar, QToolButton, QVBoxLayout, QWidget)

import agrenk
import arkaplan
import akis
import desen
import dil
import dosya
import efekt
import egri
import eklenti
import etiket
import gecis
import gecisarac
import hareket
import isikfirca
import islem
import karisim
import klasor
import klonpers
import kutucek
import miknatis
import sac
import sinir
import suzgec
import tema
import ulgenpanel
import yaziefekt
import zeka
from onizle import Onizleme
from parcalar import VURGU, AnaPencere, Kaydirici, SimgeEtiketi, YerliMenu, kart
from ulgenpanel import EfektPenceresi, IsDugmesi

BICIM = QImage.Format_ARGB32_Premultiplied
KARISIM = {
    "Normal": QPainter.CompositionMode_SourceOver, "Çarp (koyulaştır)": QPainter.CompositionMode_Multiply,
    "Ekran (aç)": QPainter.CompositionMode_Screen, "Kaplama": QPainter.CompositionMode_Overlay,
    "Yumuşak ışık": QPainter.CompositionMode_SoftLight, "Sert ışık": QPainter.CompositionMode_HardLight,
    "Koyu olan": QPainter.CompositionMode_Darken, "Açık olan": QPainter.CompositionMode_Lighten,
    "Renk soldurma": QPainter.CompositionMode_ColorDodge, "Fark": QPainter.CompositionMode_Difference}
CSS_KARISIM = dict(zip(KARISIM, ("normal", "multiply", "screen", "overlay", "soft-light", "hard-light", "darken", "lighten",
                                "color-dodge", "difference")))
# Ülgen'dekilerin hepsi. Öteki modüllerin listesinde yalnız KARISIM durur; hesapla karışanlar Katman.ciz'e değil karisim.uygula'ya düşer.
TUM_KARISIM = {**KARISIM, **karisim.QT, **dict.fromkeys(karisim.HESAP, QPainter.CompositionMode_SourceOver)}
TUVALLER = {"Instagram kare (1080 x 1080)": (1080, 1080), "Instagram dikey (1080 x 1350)": (1080, 1350),
            "Hikâye (1080 x 1920)": (1080, 1920), "YouTube kapak (1280 x 720)": (1280, 720),
            "A4 baskı (2480 x 3508)": (2480, 3508)}
SECIMLER = ("dikdortgen", "elips", "kement", "miknatis", "degnek", "hizli")
ARACLAR = [("tasi", "Taşı", "V"), ("dikdortgen", "Dikdörtgen seçim", "M"), ("elips", "Elips seçim", "O"),
           ("kement", "Kement", "L"), ("miknatis", "Mıknatıslı kement", "Shift+L"), ("degnek", "Sihirli değnek", "W"), ("hizli", "Hızlı seçim", "Q"),
           ("firca", "Fırça", "B"), ("silgi", "Silgi", "E"), ("gecis", "Geçiş", "G"), ("leke", "Leke silme", "J"),
           ("klon", "Klon damga", "S"), ("sivi", "Sıvılaştır", "Y"), ("isikfirca", "Aç / koyulaştır", "K"), ("yazi", "Yazı", "T"), ("sekil", "Şekil", "U"),
           ("kalem", "Kalem", "P"), ("vfirca", "Fırça", "B"), ("damlalik", "Damlalık", "I")]
ARAC_AD = {k: ad for k, ad, _ in ARACLAR}
ARAC_GRUBU = (SECIMLER, ("leke", "klon", "sivi", "isikfirca"))  # soldaki şeritte tek düğme
CIZIM_ARACLARI = ("tasi", "kalem", "sekil", "yazi", "damlalik")
IPUCU = {
    "tasi": "Sürükle: taşı (Ctrl: kılavuza yapışmaz) · Köşe: boyutlandır (Ctrl: yalnız o köşeyi çek) · Üstteki yuvarlak: döndür (düz açılara oturur, Ctrl: serbest, Shift: 15° adım)",
    "dikdortgen": "Sürükleyerek seç · Shift: ekle · Alt: çıkar · Boşa tıkla: seçimi kaldır",
    "elips": "Sürükleyerek seç · Shift: ekle · Alt: çıkar · Boşa tıkla: seçimi kaldır",
    "kement": "Nesnenin çevresini çiz, bırakınca kapanır · Shift: ekle · Alt: çıkar",
    "miknatis": "Kenara tıkla, çevresinde gez; çizgi kenara kendisi yapışır · Başa tıkla ya da Enter: kapat · Backspace: son noktayı sil · Shift: ekle · Alt: çıkar",
    "degnek": "Bir renge tıkla, benzerleri seçilsin · Shift: ekle · Alt: çıkar · Az ya da çok seçerse Tolerans'ı değiştir",
    "hizli": "Nesnenin üstünü kabaca boya, bırakınca kenarını kendisi bulur · Shift: ekle · Alt: çıkar",
    "firca": "Seçili katmana boyar. Fotoğrafı bozmamak için önce yeni boş katman ekle.",
    "silgi": "Seçili katmanı saydamlaştırır.",
    "gecis": "Sürükle: renk çizginin sonuna doğru değişir ya da kaybolur · Yavaşça gizle: seçili fotoğraf alttakine yumuşakça karışır · Shift: 45° adım · Yeniden sürükle: yerini değiştir",
    "leke": "Lekenin üstünü boya, bırakınca çevresindeki dokuyla kapanır.",
    "klon": "Alt + tıkla: kaynağı seç. Sonra boya.",
    "sivi": "Sürükle: altındaki yeri fareyle birlikte iter. Bir seçim varsa yalnız onun içi oynar.",
    "isikfirca": "Boyadığın yerin ışığını açar ya da kısar; yüzü aydınlat, gökyüzünü koyulaştır · Alt basılıyken tersini yapar · Bir daha geçersen etkisi artar",
    "yazi": "Yazı eklemek için tıkla. Var olan yazıyı değiştirmek için üstüne tıkla.",
    "sekil": "Sürükleyerek çiz; her şekil ayrı katman olur · Shift: kare, daire ya da 45° adım",
    "kalem": "Tıkla: köşe · Tıkla-sürükle: eğri · İlk noktaya tıkla: kapat · Enter: bitir · Noktayı sürükle: taşı · "
             "Çizgiye tıkla: nokta ekle · Alt + tıkla: köşe/eğri · Sağ tık: noktayı sil",
    "vfirca": "Sürükleyerek elle çiz; iz, noktaları Kalem ile düzenlenen bir çizgi olur. Çizim tabletinde kalemin basıncı kalınlığı değiştirir.",
    "damlalik": "Tıkladığın yerin rengini alır."}
KOSE_IPUCU = "Köşeyi sürükle: yalnız o köşe gelir, katman perspektife oturur · İçinden sürükle: taşı · Üstteki yuvarlak: döndür"
SEKIL_ISLEM = [("Birleştir", "united", "Alttaki şekille tek şekil yapar"),
               ("Çıkar", "subtracted", "Alttaki şekilden bu şekli keser"),
               ("Kesiştir", "intersected", "Yalnızca iki şeklin ortak yerini bırakır")]
ISLEM_SIMGE = ("birlestir", "cikar", "kesistir")
KALEM = ("nokta", "giris", "cikis", "yeni", "kalem")  # kalemle süren hareketler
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


def hizli_sec(im, vurus):
    """Kabaca boyanan yerdeki (vurus, 0..255) nesnenin maskesi (0..255)."""
    y, x = kutu(vurus)
    pay = max(y.stop - y.start, x.stop - x.start)
    for kat in (1, 2, 4):
        m, tasti = _nesne_ayir(im, vurus, y, x, pay * kat)
        if not tasti:  # nesne bakılan alanın kenarında kesilmedi
            break
    return m


def _nesne_ayir(im, vurus, y, x, pay):
    """(maske, nesne bakılan alanın dışına sürüyor mu)"""
    d = slice(max(0, y.start - pay), y.stop + pay), slice(max(0, x.start - pay), x.stop + pay)
    a = dizi(im)[:, :im.width()][d]
    # shortcut: kenar küçük kopyada bulunur, çok büyük nesnede birkaç piksel kayabilir;
    # yetmezse yalnız kenar şeridinde tam boy ikinci bir geçiş gerekir.
    o = min(1, 400 / max(a.shape[:2]))
    boy = max(1, round(a.shape[1] * o)), max(1, round(a.shape[0] * o))
    k = cv2.resize(a, boy, interpolation=cv2.INTER_AREA)
    ic = cv2.resize(vurus[d], boy, interpolation=cv2.INTER_AREA) > 127
    g = np.where(cv2.dilate(ic.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    g[k[..., 3] < 10] = cv2.GC_BGD
    ic &= k[..., 3] >= 10
    g[ic] = cv2.GC_FGD
    if min((g & 1).sum(), (g & 1 == 0).sum()) < 10:  # ayıracak çevre ya da nesne yok
        return vurus, True
    cv2.setRNGSeed(1)
    cv2.grabCut(k[..., :3].copy(), g, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    _, parca = cv2.connectedComponents(g & 1)
    m = np.where(np.isin(parca, np.unique(parca[ic])) & (g & 1 > 0), 255, 0).astype(np.uint8)  # uzaktaki benzerleri alma
    sonuc = np.zeros_like(vurus)
    sonuc[d] = cv2.resize(m, a.shape[1::-1], interpolation=cv2.INTER_LINEAR)
    kenarlar = ((d[0].start > 0, m[0]), (d[0].stop < vurus.shape[0], m[-1]), (d[1].start > 0, m[:, 0]), (d[1].stop < vurus.shape[1], m[:, -1]))
    return sonuc, any(ic_kenar and k.any() for ic_kenar, k in kenarlar)


def secim_genislet(m, n):
    """Seçimi n piksel genişletir, n eksiyse daraltır."""
    if n < 0:
        return 255 - secim_genislet(255 - m, -n)
    if not n or not (m > 127).any():
        return m
    uzak = cv2.distanceTransform((m <= 127).astype(np.uint8), cv2.DIST_L2, 5)
    return (np.clip(n + 1 - uzak, 0, 1) * 255).round().astype(np.uint8)


def carp(a, m):
    """BGRA (önceden çarpılmış) görüntüyü ya da tek kanallı maskeyi m ile çarpar."""
    return cv2.multiply(a, cv2.merge([m] * a.shape[2]) if a.ndim == 3 else m, scale=1 / 255)


def maske_resmi(m):
    """0..255 dizi -> katman maskesi (0: gizli)."""
    im = QImage(m.shape[1], m.shape[0], QImage.Format_Alpha8)
    if im.isNull():
        raise MemoryError("Maske için bellek yetmedi.")
    dizi(im)[:, :m.shape[1]] = m
    return im


# Vektör: {"yollar": [{"kapali", "n": [[x, y, giriş dx, dy, çıkış dx, dy], ...]}], "dolgu", "cizgi": renk ya da None,
#          "kalinlik", "w", "h"}. İsteğe bağlı "gecis": {"renk", "aci", "daire"}: dolgu renginden bu renge geçer. Noktalar katmanın kendi koordinatında, tutamaçlar noktaya göredir.
#          "kesik": KESIK'ten ad ya da kalınlığın katı olarak uzunluklar (açılan SVG); "uc": [baş, son], UCLAR'dan, yalnız açık yolda çizilir.
KESIK = {"kesik": (3.0, 3.0), "nokta": (0.01, 2.2)}  # dolu ve boş uzunluk, kalınlığın katı
UCLAR = {"": "Düz", "ok": "Ok", "acik": "Açık ok", "daire": "Yuvarlak"}
KAPLAR = {"duz": (Qt.FlatCap, "butt"), "kare": (Qt.SquareCap, "square")}  # "kap": açılan SVG'nin çizgi ucu; yoksa yuvarlak
KOSELER = {"yuvarlak": (Qt.RoundJoin, "round"), "kesik": (Qt.BevelJoin, "bevel")}  # "kose": yoksa sivri


#          "profil": kalınlığın yol boyunca çarpanı (egri.PROFILLER gibi); "yassi": kaligrafi ucunun açısı. Biri varsa çizgi dolu şerit olarak çizilir.
#          "ag": dolgu yerine geçen ağ geçişi (agrenk.py); noktaları şeklin koordinatındadır.
#          "desen": dolgunun üstüne döşenen karo, "sembol": tek katman gibi duran şekiller (ikisi de desen.py); sembolün yolu yalnız kutusudur.
#          "kural": "sar" ise üst üste binen parçalar delik olmaz (şekle çevrilen yazı).


def yol_kur(v):
    yol = QPainterPath()
    if v.get("kural"):
        yol.setFillRule(Qt.WindingFill)
    for y in v["yollar"]:
        n = y["n"]
        yol.moveTo(n[0][0], n[0][1])
        for a, b in zip(n, n[1:] + (n[:1] if y["kapali"] else [])):
            if any(a[4:]) or any(b[2:4]):
                yol.cubicTo(a[0] + a[4], a[1] + a[5], b[0] + b[2], b[1] + b[3], b[0], b[1])
            else:
                yol.lineTo(b[0], b[1])
        if y["kapali"]:
            yol.closeSubpath()
    return yol


def kesik_boylari(v):
    return KESIK[v["kesik"]] if isinstance(v["kesik"], str) else v["kesik"]


def cizgi_kalemi(v):
    """Kenar çizgisinin kalemi; kesikli ve noktalı çizgi dahil."""
    k = QPen(QColor(v["cizgi"]), v["kalinlik"], Qt.SolidLine, KAPLAR.get(v.get("kap"), (Qt.RoundCap,))[0], KOSELER.get(v.get("kose"), (Qt.MiterJoin,))[0])
    if v.get("kesik"):
        k.setDashPattern(kesik_boylari(v))
    return k


def _kisalt(n, uz):
    """Açık yolun sonundan uz kadar keser: (yeni noktalar, eski uca bakan yön)."""
    a, b = n[-2], n[-1]
    p = QPainterPath(QPointF(*a[:2]))
    p.cubicTo(a[0] + a[4], a[1] + a[5], b[0] + b[2], b[1] + b[3], b[0], b[1])
    boy = p.length()
    t = p.percentAtLength(max(boy - uz, boy * 0.02)) if boy > 0 else 0
    if t <= 0:
        return n, QPointF(1, 0)
    P = [np.array(q, float) for q in (a[:2], (a[0] + a[4], a[1] + a[5]), (b[0] + b[2], b[1] + b[3]), b[:2])]
    if not any(a[4:]) and not any(b[2:4]):  # düz kenar düz kalsın
        son = [*(P[0] + (P[3] - P[0]) * (1 - min(uz / boy, 0.98))), 0.0, 0.0, 0.0, 0.0]
        yeni = [*n[:-1], [float(x) for x in son]]
    else:
        A = [P[i] + (P[i + 1] - P[i]) * t for i in range(3)]  # de Casteljau
        B = [A[i] + (A[i + 1] - A[i]) * t for i in range(2)]
        q = B[0] + (B[1] - B[0]) * t
        yeni = [*n[:-2], [*a[:4], *(float(x) for x in A[0] - P[0])], [*(float(x) for x in q), *(float(x) for x in B[0] - q), 0.0, 0.0]]
    q = QPointF(b[0] - yeni[-1][0], b[1] - yeni[-1][1])
    return yeni, q / (math.hypot(q.x(), q.y()) or 1)


def cizgi_ve_uclar(v):
    """Kenar çizgisinin yolu ve uçlarındaki ok ile yuvarlakların dolu yolu. Ucu olan çizgi, kalın ucu sivriyi örtmesin diye biraz kısalır."""
    uc, dolu = v.get("uc") or ("", ""), QPainterPath()
    if not any(uc):
        return yol_kur(v), dolu
    dolu.setFillRule(Qt.WindingFill)
    yollar, kal = [], v["kalinlik"]
    for y in v["yollar"]:
        n = y["n"]
        if y["kapali"] or len(n) < 2:
            yollar.append(y)
            continue
        for tur in (uc[1], uc[0]):  # önce son; sonra yol ters çevrilip baş
            if tur:
                e, (kisa, yon) = QPointF(*n[-1][:2]), _kisalt(n, {"ok": 3, "acik": 0.7, "daire": 0.5}[tur] * kal)
                dik = QPointF(-yon.y(), yon.x())
                if tur == "daire":
                    dolu.addEllipse(e, 1.7 * kal, 1.7 * kal)
                elif tur == "ok":
                    kok = e - yon * 4 * kal
                    dolu.addPolygon(QPolygonF([e, kok + dik * 1.8 * kal, kok - dik * 1.8 * kal, e]))
                else:
                    kanat, uc_ = QPainterPath(), e - yon * 0.7 * kal
                    kanat.addPolygon(QPolygonF([uc_ - yon * 3 * kal + dik * 2.4 * kal, uc_, uc_ - yon * 3 * kal - dik * 2.4 * kal]))
                    k = QPainterPathStroker()
                    k.setWidth(kal)
                    k.setCapStyle(Qt.RoundCap)
                    k.setJoinStyle(Qt.RoundJoin)
                    dolu.addPath(k.createStroke(kanat))
                n = kisa
            n = [[*q[:2], *q[4:], *q[2:4]] for q in reversed(n)]
        yollar.append({"kapali": False, "n": n})
    return yol_kur({"yollar": yollar}), dolu


def degisken(v):
    """Kenar çizgisinin kalınlığı değişiyor mu?"""
    return bool(v["cizgi"] and (v.get("profil") or v.get("yassi") is not None))


def cizgi_seridi(v, yol):
    """Kalınlığı değişen kenar çizgisinin dolu yolu. yol: cizgi_ve_uclar'ın verdiği."""
    return egri.serit(yol, v["kalinlik"], v.get("profil"), v.get("yassi"))


def gecis_yeri(v):
    """Renk geçişinin (başlangıç, bitiş) noktası, katman koordinatında. Dairesel geçiş ortadan başlar."""
    g, orta = v["gecis"], QPointF(v["w"] / 2, v["h"] / 2)
    if g["daire"]:
        return orta, orta + QPointF(max(v["w"], v["h"]) / 2, 0)
    a = math.radians(g["aci"])
    yari = (abs(v["w"] * math.cos(a)) + abs(v["h"] * math.sin(a))) / 2
    d = QPointF(math.cos(a), math.sin(a)) * yari
    return orta - d, orta + d


def dolgu_fircasi(v):
    if v.get("ag"):
        im, r = agrenk.resim(v["ag"], v["w"], v["h"])
        b = QBrush(im)
        b.setTransform(QTransform.fromTranslate(r.x(), r.y()).scale(r.width() / im.width(), r.height() / im.height()))
        return b
    if not v.get("gecis"):
        return QBrush(QColor(v["dolgu"]))
    a, b = gecis_yeri(v)
    g = QRadialGradient(a, max((b - a).x(), 0.01)) if v["gecis"]["daire"] else QLinearGradient(a, b)
    g.setColorAt(0, QColor(v["dolgu"]))
    g.setColorAt(1, QColor(v["gecis"]["renk"]))
    return QBrush(g)


@lru_cache(64)
def _boyalar(metin):
    """json'a çevrilmiş parçaların dolu yolları: [(yol, fırça, opaklık)]. Döşenen desende her karoda yeniden hesaplanmaz."""
    L = []
    for k in parcadan(json.loads(metin)):
        T, v = k.matris(), k.vektor
        if v["dolgu"]:
            b = dolgu_fircasi(v)
            b.setTransform(b.transform() * T)
            L.append((T.map(yol_kur(v)), b, k.opaklik))
        if v["cizgi"]:
            yol, uclar = cizgi_ve_uclar(v)
            if degisken(v):
                yol = cizgi_seridi(v, yol)
            else:
                yol = QPainterPathStroker(cizgi_kalemi(v)).createStroke(yol)
                yol.setFillRule(Qt.WindingFill)
            L += [(T.map(x), QBrush(QColor(v["cizgi"])), k.opaklik) for x in (yol, uclar) if not x.isEmpty()]
    return L


def desen_boyalari(d):
    return _boyalar(json.dumps(d["parcalar"]))


def parcadan(parcalar, T=None, sinif=None):
    """Desenin ya da sembolün parçaları -> katmanlar. T: parçaların ortasını yerine taşıyan dönüşüm (döndürme, ölçek, taşıma)."""
    T, L = T or QTransform(), []
    oran, aci = math.hypot(T.m11(), T.m12()), math.degrees(math.atan2(T.m12(), T.m11()))
    for p in parcalar:
        q = T.map(QPointF(*p["yer"][:2]))
        k = (sinif or Katman)(p["ad"], q.x(), q.y(), vektor=copy.deepcopy(p["vektor"]))
        k.olcek, k.aci, k.opaklik, k.karisim = p["yer"][2] * oran, (p["yer"][3] + aci) % 360, p["opaklik"], p["karisim"]
        L.append(k)
    return L


def sembol_katmani(ad, parcalar, x, y):
    """parcalar (x, y) ortasına göredir; kutusu onları sarar."""
    r = QRectF()
    for k in parcadan(parcalar):
        r = r.united(k.matris().mapRect(QRectF(0, 0, *k.boyut())))
    for p in parcalar:
        p["yer"][:2] = p["yer"][0] - r.center().x(), p["yer"][1] - r.center().y()
    yol = QPainterPath()
    yol.addRect(r.translated(x, y))
    yollar = yoldan(yol)
    yollar[0]["kapali"] = True
    k = vektor_katmani(ad, yollar, None, None, 1)
    k.vektor["sembol"] = {"ad": ad, "parcalar": parcalar}
    return k


def vektor_aynala(v, i, boy):
    """Şekli, desenini ve sembolün parçalarını yatay (i=0) ya da dikey (i=1) çevirir. boy: o yöndeki boyu."""
    for n in (n for y in v["yollar"] for n in y["n"]):
        n[i], n[i + 2], n[i + 4] = boy - n[i], -n[i + 2], -n[i + 4]
    if v.get("yassi") is not None:
        v["yassi"] = -v["yassi"] % 180
    for n in v["ag"]["n"] if v.get("ag") else ():
        n[i] = boy - n[i]
    for d in (v.get("desen"), v.get("sembol")):
        for p in d["parcalar"] if d else ():
            p["yer"][i], p["yer"][3] = -p["yer"][i], -p["yer"][3] % 360
            vektor_aynala(p["vektor"], i, p["vektor"]["wh"[i]])
    if v.get("desen"):
        v["desen"]["aci"] = -v["desen"]["aci"] % 360


def yoldan(yol):
    """QPainterPath -> düzenlenebilir noktalar."""
    yollar, i = [], 0
    while i < yol.elementCount():
        e = yol.elementAt(i)
        if e.isMoveTo():
            yollar.append([[e.x, e.y, 0.0, 0.0, 0.0, 0.0]])
        elif e.isLineTo():
            yollar[-1].append([e.x, e.y, 0.0, 0.0, 0.0, 0.0])
        else:
            a, g, b = yollar[-1][-1], yol.elementAt(i + 1), yol.elementAt(i + 2)
            a[4:] = e.x - a[0], e.y - a[1]
            yollar[-1].append([b.x, b.y, g.x - b.x, g.y - b.y, 0.0, 0.0])
            i += 2
        i += 1
    sonuc = []
    for n in yollar:
        kapali = len(n) > 2 and math.hypot(n[0][0] - n[-1][0], n[0][1] - n[-1][1]) < 1e-3
        if kapali:
            n[0][2:4] = n.pop()[2:4]
        if len(n) > 1:
            sonuc.append({"kapali": kapali, "n": n})
    return sonuc


def _kavis_duzu(metin, aile, boy, kalin, italik, kavis, harf):
    """Kavisin ölçüleri: (düz yazının yolu, yayın yarıçapı, satırların yüksekliği)."""
    f = Katman("", 0, 0, yazi={"font": aile, "boy": boy, "kalin": kalin, "italik": italik, "harf": harf})._font()
    olcu, duz, satirlar = QFontMetricsF(f), QPainterPath(), metin.split("\n")
    for i, s in enumerate(satirlar):
        duz.addText(-olcu.horizontalAdvance(s) / 2, olcu.ascent() + i * olcu.lineSpacing(), f, s)
    en = max(max(olcu.horizontalAdvance(s) for s in satirlar), 1)
    yuk = len(satirlar) * olcu.lineSpacing()
    return duz, math.copysign(max(en / (abs(kavis) / 100 * 1.9 * math.pi), yuk * 0.75), kavis), yuk


@lru_cache(64)
def _kavis_yolu(metin, aile, boy, kalin, italik, kavis, harf):
    """Yazıyı yaya oturtur (100: tam çembere yakın, eksi: aşağı kavis). Kutusu (0, 0)'dan başlayan yol."""
    duz, r, yuk = _kavis_duzu(metin, aile, boy, kalin, italik, kavis, harf)
    yol = QPainterPath()
    yol.setFillRule(Qt.WindingFill)
    for p in duz.toSubpathPolygons(QTransform.fromScale(4, 4)):
        n = np.array([[q.x(), q.y()] for q in p]) / 4
        uz = np.maximum(np.ceil(np.hypot(*np.diff(n, axis=0).T) / (boy * 0.06)), 1).astype(int)  # uzun düz kenar da kıvrılsın
        n = np.vstack([a + (b - a) * np.arange(k)[:, None] / k for a, b, k in zip(n, n[1:], uz)] + [n[-1:]])
        aci, uzak = n[:, 0] / r, r - (n[:, 1] - yuk / 2)
        yol.addPolygon(QPolygonF([QPointF(x, y) for x, y in zip(uzak * np.sin(aci), -uzak * np.cos(aci))]))
        yol.closeSubpath()
    k = yol.boundingRect()
    return yol.translated(-k.x(), -k.y())


@lru_cache(64)
def _yol_yazisi(metin, aile, boy, kalin, italik, harf, yol):
    """Yola oturan yazı: (kutusu (0, 0)'dan başlayan yol, kutunun köşesinin yolun koordinatındaki yeri). yol: yazi["yol"], JSON olarak."""
    y = json.loads(yol)
    f = Katman("", 0, 0, yazi={"font": aile, "boy": boy, "kalin": kalin, "italik": italik, "harf": harf})._font()
    p = egri.yola_yaz(metin, f, yol_kur(y), y["bas"], y["ters"], y["uzak"] / 100 * boy)
    k = p.boundingRect()
    return p.translated(-k.x(), -k.y()), (k.x(), k.y())


def _kavis_egrisi(boy, duz, r, yuk):
    """_kavis_yolu'nun az noktalı hâli: kenarlar kısa doğrulara bölünmez, eğri kalır. Yazı şekle çevrilince noktaları elle düzenlenebilsin."""
    def f(p, *yonler):
        """Noktanın yaydaki yeri ve yönlerin oradaki karşılığı."""
        a, u = p[0] / r, r - (p[1] - yuk / 2)
        si, co = math.sin(a), math.cos(a)
        return np.array([u * si, -u * co]), *(np.array([u * co / r * d[0] - si * d[1], u * si / r * d[0] + co * d[1]]) for d in yonler)
    yol, i, bas = QPainterPath(), 0, None
    while i < duz.elementCount():
        e = duz.elementAt(i)
        q = np.array([e.x, e.y])
        i += 1
        if e.isMoveTo():
            bas = q
            yol.moveTo(*f(q)[0])
            continue
        if e.isCurveTo():
            P = [bas, q, *(np.array([duz.elementAt(j).x, duz.elementAt(j).y]) for j in (i, i + 1))]
            i += 2
        else:
            P = [bas, bas + (q - bas) / 3, bas + (q - bas) * 2 / 3, q]
        bas = P[3]
        for n in range(max(1, math.ceil(sum(np.hypot(*(b - a)) for a, b in zip(P, P[1:])) / (boy * 0.4))), 0, -1):
            A = [a + (b - a) / n for a, b in zip(P, P[1:])]  # baştan 1/n'lik parça (de Casteljau)
            B = [a + (b - a) / n for a, b in zip(A, A[1:])]
            q = B[0] + (B[1] - B[0]) / n
            p0, d0 = f(P[0], A[0] - P[0])
            p1, d1 = f(q, B[0] - q)
            yol.cubicTo(*(p0 + d0), *(p1 + d1), *p1)
            P = [q, B[1], A[2], P[3]]
    return yol


def _biner(yol):
    """Yolun parçaları üst üste biniyor mu: iki doldurma kuralı farklı mı çiziyor?"""
    r = yol.boundingRect()
    o, L = min(4.0, math.sqrt(4e6 / max(r.width() * r.height(), 1))), []
    for kural in (Qt.OddEvenFill, Qt.WindingFill):
        p, im = QPainterPath(yol), bos(math.ceil(r.width() * o) + 2, math.ceil(r.height() * o) + 2)
        p.setFillRule(kural)
        c = QPainter(im)
        c.scale(o, o)
        c.translate(-r.topLeft())
        c.fillPath(p, Qt.black)
        c.end()
        L.append(dizi(im)[..., 3].copy())
    return np.count_nonzero(L[0] != L[1]) > 3


def _binenleri_birlestir(yol):
    """Yalnız çizgisi görünen yazı: üst üste binen parçaların içeride kalan kenarı görünmesin. Qt birleştirince eğriyi sık noktaya böler,
    o yüzden yalnız binenler birleşir."""
    kumeler, sonuc = [], []
    for y in yoldan(yol):
        r = yol_kur({"yollar": [y]}).boundingRect()
        yakin = [x for x in kumeler if x[0].intersects(r)]
        kumeler = [x for x in kumeler if not any(x is z for z in yakin)]
        for x in yakin:
            r = r.united(x[0])
        kumeler.append((r, [*(z for x in yakin for z in x[1]), y]))
    for _, yollar in kumeler:
        p = yol_kur({"yollar": yollar, "kural": "sar"})
        sonuc += yoldan(p.simplified()) if _biner(p) else yollar
    return sonuc


def yazidan_sekil(k):
    """Yazı katmanı -> aynı yerde, aynı görünen şekil katmanları, alttan üste; en üstteki harflerin kendisi. Bulanık gölge ve ışık gelmez (yaziefekt.stil)."""
    y, (w, h), yol, sonuc = k.yazi, k.boyut(), k._yazi_yolu(), []
    if y.get("kavis") and not y.get("yol"):
        egri_ = _kavis_egrisi(y["boy"], *_kavis_duzu(*(y[a] for a in ("metin", "font", "boy", "kalin", "italik", "kavis")), y.get("harf", 0)))
        yol = egri_.translated(yol.boundingRect().center() - egri_.boundingRect().center())
    parcalar = yaziefekt.sekiller(yol, y, k._satir_kutulari())
    for p, dolgu, cizgi, kalin, opak in parcalar:
        yollar = _binenleri_birlestir(yol) if p is parcalar[-1][0] and cizgi else yoldan(p)
        if not yollar:
            return []
        for x in yollar:
            x["kapali"] = True
        v = {"yollar": yollar, "dolgu": dolgu, "cizgi": cizgi, "kalinlik": kalin or max(1, y["boy"] / 40), "w": w, "h": h, "kose": "yuvarlak"}
        if dolgu and _biner(p):
            v["kural"] = "sar"
        s = type(k)(k.ad, k.x, k.y, vektor=v)
        for a in ("olcek", "aci", "pers", "karisim", "gorunur", "kirp", "grup", "klasor"):
            setattr(s, a, getattr(k, a))
        s.opaklik, s.hareket = k.opaklik * opak, copy.copy(k.hareket)
        s.oturt()
        sonuc.append(s)
    e = y.get("efekt")
    if e and e["tur"] == "gecis":
        sonuc[-1].vektor["gecis"] = {"renk": e["renk"], "aci": e["aci"], "daire": False}
    return sonuc


def vektor_katmani(ad, yollar, dolgu, cizgi, kalinlik):
    """Noktalar tuval koordinatında verilir."""
    k = Katman(ad, 0, 0, vektor={"yollar": yollar, "dolgu": dolgu, "cizgi": cizgi, "kalinlik": kalinlik, "w": 0, "h": 0})
    k.oturt()
    return k


def sekil_katmani(ad, tur, a, b, kalinlik, dolu, renk):
    yol = QPainterPath()
    if tur == "dikdortgen":
        yol.addRect(QRectF(a, b).normalized())
    elif tur == "elips":
        yol.addEllipse(QRectF(a, b).normalized())
    else:
        yol.moveTo(a)
        dolu = tur == "ok"
        if dolu:
            d = b - a
            uz = math.hypot(d.x(), d.y()) or 1
            d /= uz
            bas, dik = min(kalinlik * 4, uz), QPointF(-d.y(), d.x())
            kok = b - d * bas
            yol.lineTo(b - d * bas * 0.8)
            govde, uc = QPainterPathStroker(), QPainterPath()
            govde.setWidth(kalinlik)
            govde.setCapStyle(Qt.RoundCap)
            uc.addPolygon(QPolygonF([b, kok + dik * bas * 0.45, kok - dik * bas * 0.45, b]))
            yol = govde.createStroke(yol).united(uc)
        else:
            yol.lineTo(b)
    return vektor_katmani(ad, yoldan(yol), renk.name() if dolu else None, None if dolu else renk.name(), kalinlik)


def kutu(m):
    """Maskenin dolu kısmını saran dilimler; boşsa None."""
    y, x = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    return (slice(y[0], y[-1] + 1), slice(x[0], x[-1] + 1)) if len(y) else None


def _vurus(m, n, r):
    """Fırçanın geçtiği yeri (n: noktalar, r: yarıçap) m maskesine doldurur."""
    n = np.round((n - 0.5) * 16).astype(np.int32)
    if len(n) > 1:
        cv2.polylines(m, [n.reshape(-1, 1, 2)], False, 255, max(1, round(2 * r)), cv2.LINE_8, 4)
    cv2.circle(m, tuple(int(v) for v in n[0]), round(r * 16), 255, -1, cv2.LINE_8, 4)


def _perspektif(P):
    """Perspektif matrisi -> (saklanan altı sayı, ortanın kaydığı yer). Orta yerinde durur: kayma katmanın yerine yazılır."""
    P = P * (1 / P.m33())
    orta = QPointF(P.m31(), P.m32())
    P = P * QTransform.fromTranslate(-orta.x(), -orta.y())
    return (P.m11(), P.m12(), P.m13(), P.m21(), P.m22(), P.m23()), orta


_SURUM = itertools.count(1)
_GORUNMEYEN = {"ad", "im", "maske", "bagli", "etiket", "kilit", "grup", "hareket", "_kucuk", "_suz"}  # tuvaldeki görüntüyü değiştirmez ya da ayrı bakılır


class Katman:
    """x, y: merkezin tuvaldeki yeri. im (resim), yazi ya da vektor (sözlük) dolu olur."""

    def __init__(self, ad, x, y, im=None, yazi=None, vektor=None):
        self.ad, self.x, self.y, self.im, self.yazi, self.vektor = ad, x, y, im, yazi, vektor
        self.gorunur, self.opaklik, self.karisim, self.olcek, self.aci = True, 1.0, "Normal", 1.0, 0.0
        self.maske = None  # im ile aynı boyda Alpha8 görüntü; 0 olan yer gizli
        self.ayar = None   # ayar katmanı (efekt.ayar): altındakilerin rengini değiştirir, kendi görüntüsü yoktur
        self.stil = None   # gölge, dış çizgi, parıltı, kaplama (efekt.stil)
        self.suzgec = None  # resim katmanının sonradan değiştirilebilen filtreleri: yalnız açık olanlar (suzgec.acik)
        self.ham = False    # pikselleri boyanırken filtresiz görünür: her harekette yeniden hesaplanmasın
        self.sinir = None  # parlaklığa göre karıştırma (sinir.py)
        self.kirp = False  # alttakine kırpılı: yalnız altındaki kırpılmamış katmanın dolu yerinde görünür
        self.bagli = None  # {"yol", "ayar"}: Fotoğraf bölümünden geldi, oradaki ayar değişince yenilenir
        self.kilit = False  # yerinden oynamaz, silinmez; Ülgen'de boyanmaz da
        self.etiket = 0     # Ülgen: listedeki renk etiketi (etiket.RENKLER sırası), 0 yok
        self.grup = 0       # Çizim ve Sayfa: aynı numaralılar birlikte seçilir; 0 grupsuz
        self.klasor = None  # Ülgen: içinde durduğu klasör (klasor.py)
        self.hareket = None  # Umay: giriş, çıkış ve sürekli hareket (hareket.oku)
        self.pers = None    # köşelerinden çekildiyse perspektif (persler): boyut ve dönüşten önce, katmanın ortasına göre uygulanır
        self._kucuk = {}
        self._suz = {}  # küçültme kademesi: (kaynağın kimliği ve ayarlar, süzülmüş resim); degisti() silmez, maske boyarken yeniden hesaplanmasın
        self.surum = 0  # degisti() her çağrıldığında artar

    def kopya(self):
        k = type(self)(self.ad, self.x, self.y, QImage(self.im) if self.im else None, copy.deepcopy(self.yazi),
                   copy.deepcopy(self.vektor))
        k.gorunur, k.opaklik, k.karisim, k.olcek, k.aci = self.gorunur, self.opaklik, self.karisim, self.olcek, self.aci
        k.maske = QImage(self.maske) if self.maske else None
        k.ayar, k.stil, k.sinir, k.bagli, k.suzgec = copy.deepcopy((self.ayar, self.stil, self.sinir, self.bagli, self.suzgec))
        k.kirp, k.kilit, k.grup, k.klasor, k.hareket = self.kirp, self.kilit, self.grup, self.klasor, copy.copy(self.hareket)
        k.pers, k.etiket = self.pers, self.etiket
        k._kucuk = {n: v for n, v in self._kucuk.items() if n != "yazi"}
        k.surum = self.surum
        return k

    def gorunuyor(self):
        return self.gorunur and not (self.klasor and not self.klasor["gorunur"])

    def degisti(self):
        self._kucuk.clear()
        self.surum = next(_SURUM)

    def imza(self):
        """Görünüşünü belirleyen her şey: (alanlar, resmin ve maskenin kimliği). Piksele yazılınca Qt'nin verdiği kimlik değişir."""
        d = {a: v for a, v in vars(self).items() if a not in _GORUNMEYEN}
        return pickle.dumps(d), self.im and self.im.cacheKey(), self.maske and self.maske.cacheKey()

    def efekt_imzasi(self):
        """imza() gibi, ama yeri, opaklığı ve alttakilerle karışması dışında: efektleri uygulanmış hâli bunlarla değişmez."""
        d = {a: v for a, v in vars(self).items() if a not in _GORUNMEYEN and a not in ("x", "y", "opaklik", "karisim", "sinir", "kirp", "klasor", "gorunur")}
        return pickle.dumps(d), self.im and self.im.cacheKey(), self.maske and self.maske.cacheKey()

    def _font(self):
        f = QFont(self.yazi["font"])
        f.setPixelSize(self.yazi["boy"])
        f.setBold(self.yazi["kalin"])
        f.setItalic(self.yazi["italik"])
        if self.yazi.get("harf"):  # yazı boyunun yüzdesi
            f.setLetterSpacing(QFont.AbsoluteSpacing, self.yazi["boy"] * self.yazi["harf"] / 100)
        return f

    def boyut(self):
        if self.im:
            return self.im.width(), self.im.height()
        if self.vektor:
            return self.vektor["w"], self.vektor["h"]
        if self.ayar:
            return self.ayar["w"], self.ayar["h"]
        if self.egrili():
            r, pay = self._kavisli().boundingRect(), self._pay()
            return r.width() + self.yazi["boy"] * 0.4 + 2 * pay, r.height() + 2 * pay
        r, pay = QFontMetricsF(self._font()).boundingRect(QRectF(0, 0, 1e5, 1e5), Qt.AlignHCenter, self.yazi["metin"]), self._pay()
        return r.width() + self.yazi["boy"] * 0.4 + 2 * pay, r.height() + 2 * pay

    def egrili(self):
        """Yazı kavisli mi ya da bir yola mı oturuyor?"""
        return bool(self.yazi and (self.yazi.get("kavis") or self.yazi.get("yol")))

    def yollar(self):
        """Kalemle düzenlenen noktalar: şeklin ya da yazının oturduğu yolun; yoksa None."""
        if self.vektor:
            return None if self.vektor.get("sembol") else self.vektor["yollar"]
        return self.yazi["yol"]["yollar"] if self.yazi and self.yazi.get("yol") else None

    def yol_matrisi(self):
        """yollar() noktalarını tuvale taşır."""
        return self.matris() if self.vektor else QTransform.fromTranslate(*self._yol_kayma()) * self.matris()

    def _yolda(self):
        y = self.yazi
        return _yol_yazisi(*(y[a] for a in ("metin", "font", "boy", "kalin", "italik")), y.get("harf", 0), json.dumps({a: v for a, v in y["yol"].items() if a != "kok"}))

    def _yol_kayma(self):
        y = self.yazi
        kose = self._yolda()[1]
        return self._pay() + y["boy"] * 0.2 - kose[0], self._pay() - kose[1]

    def _yola_oturt(self):
        """Yazı değişince kutusu da değişir; yolu tuvalde yerinden oynamasın."""
        y, (w, h), (x, z) = self.yazi["yol"], self.boyut(), self._yol_kayma()
        yeni, eski = [x - w / 2, z - h / 2], y.get("kok")
        if eski:
            fark = self._dis().map(QPointF(*eski)) - self._dis().map(QPointF(*yeni))
            self.x, self.y = self.x + fark.x(), self.y + fark.y()
        y["kok"] = yeni

    def oturt(self):
        """Noktalar değişince katmanın kutusunu şekle uydurur; şekil tuvalde yerinden oynamaz."""
        if self.yazi:
            self.degisti()
            if self.yazi.get("yol"):
                self._yola_oturt()
            return
        v = self.vektor
        noktalar = [n for y in v["yollar"] for n in y["n"]]
        r = yol_kur(v).boundingRect() if len(noktalar) > 1 else QRectF(*(noktalar[0][:2] if noktalar else (0, 0)), 0, 0)  # basılıp sürüklenmemiş şekil boştur
        pay = 1 + (v["kalinlik"] / 2 * max([1, *(x for _, x in v.get("profil") or ())]) if v["cizgi"] else 0)
        r.adjust(-pay, -pay, pay, pay)
        if v["cizgi"] and any(v.get("uc") or ()):
            r = r.united(cizgi_ve_uclar(v)[1].boundingRect().adjusted(-1, -1, 1, 1))
        orta = self.matris().map(r.center())
        for n in [*noktalar, *(v["ag"]["n"] if v.get("ag") else ())]:
            n[0] -= r.x()
            n[1] -= r.y()
        if self.pers:  # orta kaydı: perspektif yeni ortaya göre yazılır
            self.pers = _perspektif(QTransform.fromTranslate(r.center().x() - v["w"] / 2, r.center().y() - v["h"] / 2) * QTransform(*self.pers, 0, 0, 1))[0]
        v["w"], v["h"], self.x, self.y = r.width(), r.height(), orta.x(), orta.y()

    def _vektor_ciz(self, c):
        v = self.vektor
        if v.get("sembol"):
            for k in parcadan(v["sembol"]["parcalar"], QTransform.fromTranslate(v["w"] / 2, v["h"] / 2)):
                k.ciz(c)
            return
        if v["dolgu"]:
            c.fillPath(yol_kur(v), dolgu_fircasi(v))
        if v.get("desen"):
            c.save()
            c.setClipPath(yol_kur(v), Qt.IntersectClip)
            ana, opak, boyalar = c.transform(), c.opacity(), desen_boyalari(v["desen"])
            for T in desen.yerler(v["desen"], v["w"], v["h"]):
                c.setTransform(T * ana)
                for yol, firca, o in boyalar:
                    c.setOpacity(opak * o)
                    c.fillPath(yol, firca)
            c.restore()
        if v["cizgi"]:
            yol, uclar = cizgi_ve_uclar(v)
            if degisken(v):
                c.fillPath(cizgi_seridi(v, yol), QColor(v["cizgi"]))
            else:
                c.strokePath(yol, cizgi_kalemi(v))
            if not uclar.isEmpty():
                c.fillPath(uclar, QColor(v["cizgi"]))

    def _pay(self):
        """Yazının çevresinde kenar çizgisi, gölge ve hazır efekt için bırakılan yer."""
        y = self.yazi
        return y.get("kenar", 0) + max(y["boy"] * 0.2 if y.get("golge") else 0, yaziefekt.pay(y))

    def _kavisli(self):
        y = self.yazi
        if y.get("yol"):
            return self._yolda()[0]
        return _kavis_yolu(y["metin"], y["font"], y["boy"], y["kalin"], y["italik"], y["kavis"], y.get("harf", 0))

    def _yazi_yolu(self):
        if self.egrili():
            return self._kavisli().translated(self._pay() + self.yazi["boy"] * 0.2, self._pay())
        f = self._font()
        olcu, yol = QFontMetricsF(f), QPainterPath()
        yol.setFillRule(Qt.WindingFill)
        for i, satir in enumerate(self.yazi["metin"].split("\n")):
            yol.addText(self.boyut()[0] / 2 - olcu.horizontalAdvance(satir) / 2,
                        self._pay() + olcu.ascent() + i * olcu.lineSpacing(), f, satir)
        return yol

    def _satir_kutulari(self):
        """Satırların kapladığı dikdörtgenler, katmanın kendi koordinatında; kavislide ve yola oturanda None."""
        if self.egrili():
            return None
        olcu, orta = QFontMetricsF(self._font()), self.boyut()[0] / 2
        return [QRectF(orta - en / 2, self._pay() + i * olcu.lineSpacing(), en, olcu.height())
                for i, s in enumerate(self.yazi["metin"].split("\n")) if (en := olcu.horizontalAdvance(s))]

    def isabet(self, q, pay):
        """Tuval noktası q katmanın görünen yerinde mi? pay: ince çizgide tıklama payı (tuval pikseli)."""
        if self.ayar:
            return False
        p, (w, h) = self.matris().inverted()[0].map(q), self.boyut()
        if self.im:
            x, y = math.floor(p.x()), math.floor(p.y())
            return self.im.valid(x, y) and self.im.pixelColor(x, y).alpha() > 0
        if self.yazi:
            if self.yazi.get("yol") and QRectF(0, 0, w, h).contains(p):  # çemberin içi boştur; harflere yakın olan yer sayılır
                r = self.yazi["boy"] * 0.4
                return self._yazi_yolu().intersects(QRectF(p.x() - r, p.y() - r, 2 * r, 2 * r))
            return QRectF(0, 0, w, h).contains(p)
        if self.vektor.get("sembol"):
            return any(k.isabet(p - QPointF(w / 2, h / 2), pay / self.olcek) for k in parcadan(self.vektor["sembol"]["parcalar"]))
        yol, v, cizgi = yol_kur(self.vektor), self.vektor, QPainterPathStroker()
        cizgi.setWidth(max(v["kalinlik"] if v["cizgi"] else 0, 2 * pay / self.olcek))
        return bool(v["dolgu"] or v.get("desen")) and yol.contains(p) or cizgi.createStroke(yol).contains(p)

    def _yazi_resmi(self, s):
        """Kenarlı / gölgeli yazı, s ölçeğinde. Tek görüntü olduğu için opaklık ve karışım bütününe işler."""
        (w, h), y = self.boyut(), self.yazi
        s = min(s, math.sqrt(40e6 / (w * h)))
        eski = self._kucuk.get("yazi")
        if eski and eski[0] == s:
            return eski
        yol = self._yazi_yolu()
        im = bos(math.ceil(w * s), math.ceil(h * s))
        if y.get("efekt"):
            yaziefekt.ciz(im, yol, y, s, self._satir_kutulari())
            self._kucuk["yazi"] = s, im
            return s, im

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
        """Resmi maskesiyle çarpılmış olarak çizer. Ara yüzey hedefteki yeri kadar: boyarken tam boy kopya üretilmez."""
        o, r = c.device().devicePixelRatioF(), c.transform().mapRect(QRectF(0, 0, w, h))
        if c.hasClipping():
            r &= c.transform().mapRect(c.clipBoundingRect())
        yer = QRectF(r.x() * o, r.y() * o, r.width() * o, r.height() * o).toAlignedRect().adjusted(-8, -8, 8, 8) & QRect(0, 0, c.device().width(), c.device().height())
        if yer.isEmpty():
            return
        T = c.transform() * QTransform.fromTranslate(-yer.x() / o, -yer.y() / o)
        ara = bos(yer.width(), yer.height())
        ara.setDevicePixelRatio(o)
        maske = self.maske
        if n:
            if -n not in self._kucuk:
                self._kucuk[-n] = maske.scaled(im.width(), im.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            maske = self._kucuk[-n]
            if maske.format() != QImage.Format_Alpha8:
                maske = self._kucuk[-n] = maske.convertToFormat(QImage.Format_Alpha8)
        d = QPainter(ara)
        d.setRenderHints(c.renderHints())
        d.setTransform(T)
        d.drawImage(QRectF(0, 0, w, h), im)
        d.end()
        # Maske önce kendi yüzeyine: doğrudan çizilirse yarım kaplanan kenar pikselleri gizlenmeden kalır.
        m = bos(ara.width(), ara.height())
        m.setDevicePixelRatio(o)
        d.begin(m)
        d.setRenderHints(c.renderHints())
        d.setTransform(T)
        d.drawImage(QRectF(0, 0, w, h), maske)
        d.end()
        d.begin(ara)
        d.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        d.drawImage(QPointF(0, 0), m)
        d.end()
        c.resetTransform()
        c.drawImage(QPointF(yer.x() / o, yer.y() / o), ara)

    def _dis(self):
        return QTransform().translate(self.x, self.y).rotate(self.aci).scale(self.olcek, self.olcek)

    def _pers(self, w, h):
        """Perspektif matrisi. Yazı uzayınca köşesi ufku aşmasın diye eğim gerekirse azaltılır."""
        a, b, c, d, e, f = self.pers
        t = abs(c) * w / 2 + abs(f) * h / 2
        if t > 0.95:
            c, f = c * 0.95 / t, f * 0.95 / t
        return QTransform(a, b, c, d, e, f, 0, 0, 1)

    def matris(self):
        w, h = self.boyut()
        if self.pers:
            return QTransform.fromTranslate(-w / 2, -h / 2) * self._pers(w, h) * self._dis()
        return self._dis().translate(-w / 2, -h / 2)

    def buyutme(self):
        """Katmanın bir pikseli tuvalde en çok kaç piksel olur; perspektifte yakın köşe ölçülür."""
        if not self.pers:
            return self.olcek
        w, h = self.boyut()
        P = self._pers(w, h)
        return self.olcek * math.sqrt(abs(P.determinant()) / (1 - abs(P.m13()) * w / 2 - abs(P.m23()) * h / 2) ** 3)

    def dolu_yer(self):
        """Katmanın kendi koordinatında, boş kenarları dışında kalan yeri: fotoğraftan kesilen nesnenin kutusu."""
        if not self.im:
            return QRectF(0, 0, *self.boyut())
        if "dolu" not in self._kucuk:
            w, h = self.im.width(), self.im.height()
            m = cv2.extractChannel(dizi(self.im)[:, :w], 3)
            if self.maske:
                m = cv2.min(m, np.ascontiguousarray(dizi(self.maske)[:, :w]))
            self._kucuk["dolu"] = cv2.boundingRect(m)
        return QRectF(*self._kucuk["dolu"])

    def koseler(self):
        w, h = self.boyut()
        T = self.matris()
        return [T.map(QPointF(x, y)) for x, y in ((0, 0), (w, 0), (w, h), (0, h))]

    def koselere_oturt(self, kose):
        """Katmanın dört köşesini (sol üstten saat yönünde) tuvaldeki bu noktalara çeker. Dörtgen içe göçüyor, çizgiye iniyor ya da
        katmanın yönünü ters çeviriyorsa dokunmaz, False döner."""
        w, h = self.boyut()
        n = [self._dis().inverted()[0].map(q) for q in kose]
        for i in range(4):
            a, b = n[(i + 1) % 4] - n[i], n[(i + 2) % 4] - n[(i + 1) % 4]
            if a.x() * b.y() - a.y() * b.x() <= 1e-3 * w * h:
                return False
        ic = QPolygonF([QPointF(x * w / 2, y * h / 2) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        P = QTransform()
        if not QTransform.quadToQuad(ic, QPolygonF(n), P):
            return False
        pers, orta = _perspektif(P)
        if abs(pers[2]) * w / 2 + abs(pers[5]) * h / 2 > 0.95:
            return False
        orta = self._dis().map(orta)
        duz = max(abs(x - y) * z for x, y, z in zip(pers, (1, 0, 0, 0, 1, 0), (w, h, w * w, w, h, h * h))) < 0.01
        self.x, self.y, self.pers = orta.x(), orta.y(), None if duz else pers
        return True

    def yerel(self, m):
        """Tuval maskesini bu katmanın kendi piksellerine taşır."""
        T, (w, h) = self.matris(), self.boyut()
        if T.isIdentity() and m.shape == (h, w):
            return m
        if self.pers:
            A = np.array([[T.m11(), T.m21(), T.m31()], [T.m12(), T.m22(), T.m32()], [T.m13(), T.m23(), T.m33()]])
            A = np.array([[1, 0, -0.5], [0, 1, -0.5], [0, 0, 1]]) @ A @ np.array([[1, 0, 0.5], [0, 1, 0.5], [0, 0, 1]])
            return cv2.warpPerspective(m, A, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        A = np.array([[T.m11(), T.m21(), T.dx() + (T.m11() + T.m21() - 1) / 2],
                      [T.m12(), T.m22(), T.dy() + (T.m12() + T.m22() - 1) / 2]])
        return cv2.warpAffine(m, A, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)

    def _kademe(self, oran):
        """Görüntünün 2 üzeri kaçta birine küçültülmüş kopyası çizilsin."""
        return int(math.log2(max(1, 1 / max(oran * self.buyutme(), 1e-3))))

    def _kucugu(self, n):
        if n and n not in self._kucuk:
            self._kucuk[n] = self.im.scaled(max(1, self.im.width() >> n), max(1, self.im.height() >> n), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return self._kucuk[n] if n else self.im

    def suzulmus(self, n=0):
        """Filtreleri uygulanmış resim; n: küçültme kademesi."""
        if not self.suzgec or self.ham:
            return self._kucugu(n)
        anahtar = self.im.cacheKey(), json.dumps(self.suzgec, sort_keys=True)
        v = self._suz.pop(n, None)
        if not v or v[0] != anahtar:
            im = self._kucugu(n)
            w, h = im.width(), im.height()
            a = suzgec.uygula(dizi(im.convertToFormat(BICIM) if im.format() != BICIM else im)[:, :w], self.suzgec, w / self.im.width())
            y = bos(w, h)
            dizi(y)[:, :w] = a
            v = anahtar, y
        self._suz[n] = v
        while len(self._suz) > 2:  # en son kullanılan ikisi kalır
            del self._suz[next(iter(self._suz))]
        return v[1]

    def ciz(self, c, ekran_orani=1.0):
        """ekran_orani < 0.5 ise küçültülmüş kopyadan çizer: daha hızlı ve pürüzsüz."""
        w, h = self.boyut()
        gercek = math.hypot(c.transform().m11(), c.transform().m12()) * c.device().devicePixelRatioF() if self.suzgec else 0
        c.save()
        c.setTransform(self.matris(), True)
        c.setOpacity(self.opaklik)
        c.setCompositionMode(TUM_KARISIM[self.karisim])
        if self.im:
            n = self._kademe(ekran_orani)
            im = self.suzulmus(self._kademe(gercek) if self.suzgec and not self.ham else n)  # maske boyanırken de filtre ekran boyunda hesaplanır
            if self.maske:
                self._maskeli(c, w, h, im, n)
            else:
                c.drawImage(QRectF(0, 0, w, h), im)
        elif self.vektor:
            v = self.vektor
            if (v.get("sembol") or v.get("desen") or v["cizgi"] and (v["dolgu"] or any(v.get("uc") or ()))) and (self.opaklik < 1 or self.karisim != "Normal"):
                # Dolgu, çizgi ve ucu önce tek görüntü olur; yoksa üst üste geldikleri yer iki kez karışır.
                ara = bos(c.device().width(), c.device().height())
                ara.setDevicePixelRatio(c.device().devicePixelRatioF())
                e = QPainter(ara)
                e.setRenderHints(c.renderHints())
                e.setTransform(c.transform())
                self._vektor_ciz(e)
                e.end()
                c.resetTransform()
                c.drawImage(QPointF(0, 0), ara)
            else:
                self._vektor_ciz(c)
        elif self._pay() or self.egrili():
            s, im = self._yazi_resmi(ekran_orani * self.buyutme())
            c.drawImage(QRectF(0, 0, im.width() / s, im.height() / s), im)
        else:
            c.setFont(self._font())
            c.setPen(QColor(self.yazi["renk"]))
            c.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self.yazi["metin"])
        c.restore()


def _yuzey(im, pay=0):
    y = bos(im.width() + 2 * pay, im.height() + 2 * pay)
    y.setDevicePixelRatio(im.devicePixelRatioF())
    return y


def grup_sonu(katmanlar, i):
    """i. katmanın üstündeki, ona kırpılı katmanlar bitince gelen sıra."""
    i += 1
    while i < len(katmanlar) and katmanlar[i].kirp:
        i += 1
    return i


def taban(katmanlar, i):
    """i. katman kırpılırsa hangi katmana kırpılır; yoksa None. Ayar katmanının kendi pikseli olmadığından taban olmaz."""
    i -= 1
    while i >= 0 and katmanlar[i].kirp:
        i -= 1
    return None if i < 0 or katmanlar[i].ayar else i


def _kirpilanlari_ciz(a, ara, katmanlar, T, oran):
    """Katmanları ara'nın (a: aynı belleğin dizisi) yalnız dolu yerine çizer. Taban önce opak yapılır, sonra kendi alfasıyla
    çarpılır: karışım, ayar katmanı ve yumuşak kenar doğru çıkar, taban rengi kenardan sızmaz."""
    alfa = a[..., 3].copy()
    opak = ara.convertToFormat(QImage.Format_ARGB32)
    dizi(opak)[..., 3] = 255
    opak.reinterpretAsFormat(BICIM)
    _duz_ciz(opak, katmanlar, T, None, oran)
    a[:] = carp(dizi(opak), alfa)


class EfektBellegi:
    """Efektli katmanların çizilmiş hâli. Katmanın kendisi değişmedikçe (yalnız taşınır, opaklığı ya da altındakiler değişirse) yeniden hesaplanmaz."""
    SINIR = 300_000_000

    def __init__(self):
        self.d, self.kayan = {}, set()  # kayan: sürüklenen katmanların kimliği; bunlar tam piksele oturtulur, bırakılınca kesin yeri çizilir

    def al(self, anahtar, cx, cy, kayan):
        """(görüntü, x, y, geçerli yer) ya da None; cx, cy: katmanın ortasının yeri."""
        v = self.d.pop(anahtar, None)
        if not v:
            return None
        self.d[anahtar] = v  # en son kullanılan sona
        im, x, y, yer, ex, ey = v
        dx, dy = round(cx - ex), round(cy - ey)
        if not kayan and max(abs(cx - ex - dx), abs(cy - ey - dy)) > 1e-3:
            return None
        return im, x + dx, y + dy, yer.translated(dx, dy)

    def koy(self, anahtar, *v):
        self.d.pop(anahtar, None)
        self.d[anahtar] = v
        while len(self.d) > 1 and sum(x[0].sizeInBytes() for x in self.d.values()) > self.SINIR:
            del self.d[next(iter(self.d))]


def _efektli(k, ustundekiler, T, oran, o, hedef, bellek):
    """Katman (ona kırpılanlarla) kendi yüzeyinde, efektleri uygulanmış: (görüntü, x, y) ya da görünmüyorsa None. hedef: çizilecek yer, piksel.
    Yüzey yalnız katmanın hedefte görünen yeri ile efektlerin baktığı çevre kadardır."""
    M, s, kayan = k.matris() * T, math.hypot(T.m11(), T.m12()) * o, bool(bellek) and id(k) in bellek.kayan
    en_uzak = efekt.menzil(k.stil, s) if k.stil else 8
    pay = min(en_uzak, 1000)
    r, orta = M.mapRect(QRectF(0, 0, *k.boyut())), T.map(QPointF(k.x, k.y)) * o
    tas = en_uzak + (k.yazi["boy"] * k.buyutme() * s * 0.4 if k.yazi else 0)  # eğik harf kutusundan taşabilir
    dis = QRectF(r.x() * o, r.y() * o, r.width() * o, r.height() * o).adjusted(-tas, -tas, tas, tas)
    if not dis.intersects(QRectF(hedef)):
        return None
    dis = (dis & QRectF(hedef).adjusted(-1e5, -1e5, 1e5, 1e5)).toAlignedRect()
    gorunen, anahtar = dis & hedef, None
    if bellek:
        anahtar = k.efekt_imzasi(), oran(k), o, T.m11(), T.m12(), T.m21(), T.m22(), tuple((x.imza(), x.x - k.x, x.y - k.y) for x in ustundekiler)
        hazir = bellek.al(anahtar, orta.x(), orta.y(), kayan)
        if hazir and hazir[3].contains(gorunen):
            return hazir[:3]
    gecerli = gorunen
    if kayan:  # sürüklerken görüş alanına girecek yer de şimdiden çizilir
        ek = max(hedef.width(), hedef.height()) // 3
        gecerli = dis & hedef.adjusted(-ek, -ek, ek, ek)
    yer = dis & gecerli.adjusted(-pay, -pay, pay, pay)
    x, y, w, h = yer.getRect()
    ara, T1 = bos(w, h), T * QTransform.fromTranslate(-x / o, -y / o)
    ara.setDevicePixelRatio(o)
    duz = copy.copy(k)
    duz.opaklik, duz.karisim = 1.0, "Normal"
    c = QPainter(ara)
    c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    c.setTransform(T1, True)
    duz.ciz(c, oran(k))
    c.end()
    a = dizi(ara)

    def kirpilanlar(a):
        if ustundekiler:
            _kirpilanlari_ciz(a, ara, ustundekiler, T1, oran)
    if k.stil:
        r = (k.matris() * T1).mapRect(k.dolu_yer()) if k.stil["gecis"]["ac"] or k.stil["desen"]["ac"] else None
        efekt.stil_uygula(a, k.stil, s, kirpilanlar, r and [v * o for v in r.getRect()])
    else:
        kirpilanlar(a)
    if bellek:
        bellek.koy(anahtar, ara, x, y, gecerli, orta.x(), orta.y())
    return ara, x, y


def katmanlari_ciz(im, katmanlar, T, alan=None, oran=lambda k: 1.0, bellek=None):
    """Görünür katmanları im üstüne sırayla çizer. T: tuval -> im, alan: çizimin sınırı (im koordinatı), bellek: EfektBellegi."""
    if not any(k.klasor for k in katmanlar):
        return _duz_ciz(im, katmanlar, T, alan, oran, bellek)
    for bilgi, L in klasor.parcalar(katmanlar):
        gecirgen = not bilgi or bilgi["karisim"] == klasor.GECIRGEN
        if bilgi and (not bilgi["gorunur"] or not bilgi["opaklik"]):
            continue
        if gecirgen and (not bilgi or bilgi["opaklik"] == 1):
            _duz_ciz(im, L, T, alan, oran, bellek)
        elif gecirgen:  # içindekiler alttakilerle karışır, sonuç opaklık kadar görünür
            ara = im.copy()
            ara.setDevicePixelRatio(im.devicePixelRatioF())
            _duz_ciz(ara, L, T, alan, oran, bellek)
            a, w = dizi(im), im.width()
            a[:, :w] = cv2.addWeighted(dizi(ara)[:, :w], bilgi["opaklik"], a[:, :w], 1 - bilgi["opaklik"], 0)
        else:
            ara = _yuzey(im)
            _duz_ciz(ara, L, T, alan, oran, bellek)
            if bilgi["karisim"] in karisim.HESAP:
                karisim.uygula(dizi(im)[:, :im.width()], dizi(ara)[:, :im.width()], bilgi["karisim"], bilgi["opaklik"])
                continue
            c = QPainter(im)
            c.setOpacity(bilgi["opaklik"])
            c.setCompositionMode(TUM_KARISIM[bilgi["karisim"]])
            c.drawImage(QPointF(0, 0), ara)
            c.end()


def _duz_ciz(im, katmanlar, T, alan, oran, bellek=None):
    """Klasör bilgisine bakmadan çizer."""
    c, w = QPainter(), im.width()

    def basla(hedef, T=T, alan=alan):
        c.begin(hedef)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        if alan:
            c.setClipRect(alan)
        c.setTransform(T, True)
    basla(im)
    for i, k in enumerate(katmanlar):
        if not k.gorunur or k.kirp and taban(katmanlar, i) is not None:  # kırpılanları tabanı çizer
            continue
        ustundekiler = [] if k.kirp or k.ayar else [x for x in katmanlar[i + 1:grup_sonu(katmanlar, i)] if x.gorunur]
        if not (k.ayar or k.stil or k.sinir or ustundekiler or k.karisim in karisim.HESAP):
            k.ciz(c, oran(k))
            continue
        c.end()  # efektler pikselin kendisinde çalışır
        if k.ayar:
            m = None
            if k.maske:
                ara = _yuzey(im)
                basla(ara)
                c.setTransform(k.matris(), True)
                c.drawImage(QPointF(0, 0), k.maske)
                c.end()
                m = dizi(ara)[:, :w, 3]
            if k.sinir:
                n = sinir.maske(None, dizi(im)[:, :w], k.sinir)
                m = n if m is None else cv2.multiply(np.ascontiguousarray(m), n, scale=1 / 255)
            efekt.ayar_uygula(dizi(im)[:, :w], k.ayar, k.opaklik, m)
            basla(im)
            continue
        o = im.devicePixelRatioF()
        if ustundekiler and not (k.stil or k.sinir) and not any(x.ayar or x.stil for x in ustundekiler):  # yalnız tabanın dolu yeri işlenir: çerçevedeki fotoğraf bütün ekran kadar iş çıkarmasın
            duz = copy.copy(k)
            duz.opaklik, duz.karisim = 1.0, "Normal"
            ara, T1 = _yuzey(im, 1), T * QTransform.fromTranslate(1 / o, 1 / o)
            basla(ara, T1, None)
            duz.ciz(c, oran(k))
            c.end()
            x, y, gw, gh = cv2.boundingRect(cv2.extractChannel(dizi(ara), 3))
            sonuc = None
            if gw:
                ara = ara.copy(x, y, gw, gh)
                ara.setDevicePixelRatio(o)
                _kirpilanlari_ciz(dizi(ara), ara, ustundekiler, T1 * QTransform.fromTranslate(-x / o, -y / o), oran)
                sonuc = ara, x - 1, y - 1
        else:
            sonuc = _efektli(k, ustundekiler, T, oran, o, im.rect(), bellek)
        if sonuc and k.sinir:
            ara, x, y = sonuc
            yer = QRect(x, y, ara.width(), ara.height()) & im.rect()
            x, y, gw, gh = yer.getRect()
            ara = ara.copy(yer.translated(-sonuc[1], -sonuc[2]))
            b = dizi(ara)
            b[:] = carp(b, sinir.maske(b, dizi(im)[y:y + gh, x:x + gw], k.sinir))
            sonuc = ara, x, y
        hesapli = k.karisim in karisim.HESAP
        if sonuc and hesapli:
            ara, x, y = sonuc
            yer = QRect(x, y, ara.width(), ara.height()) & im.rect()
            b = im.copy(yer)
            karisim.uygula(dizi(b)[:, :yer.width()], dizi(ara.copy(yer.translated(-x, -y)))[:, :yer.width()], k.karisim, k.opaklik)
            sonuc = b, yer.x(), yer.y()
        basla(im)
        if sonuc:
            ara, x, y = sonuc
            c.save()
            c.resetTransform()
            c.setOpacity(1.0 if hesapli else k.opaklik)
            c.setCompositionMode(QPainter.CompositionMode_Source if hesapli else TUM_KARISIM[k.karisim])
            ara.setDevicePixelRatio(o)
            c.drawImage(QPointF(x / o, y / o), ara)
            c.restore()
    c.end()


class Birlesim:
    """Tuvalin ekrandaki görüntüsü: zemin, kâğıt ve birleşik katmanlar. Bir şey değişmediyse olduğu gibi durur; değiştiyse o katmanın altındakiler
    hazır resimden gelir, boyarken yalnız fırçanın değdiği yer yeniden çizilir."""

    def __init__(self):
        self.efektler = EfektBellegi()
        self.birak()

    def birak(self, efektler=True):
        if efektler:
            self.efektler.d.clear()
        self.ortam = self.im = self.alt = self.ara = self.kagit = self.boyanan = None
        self.imzalar, self.kesim = [], 0  # alt: ilk kesim tane katmanın resmi; ara: her çizimde yeniden kullanılan yüzey; kagit: zemin

    @staticmethod
    def _sinir(katmanlar, i):
        """i. katmanı değiştirmeden altında bölünebilecek yer: kırpma öbeği ve klasör ortasından bölünmez."""
        if any(k.klasor for k in katmanlar):
            son = 0
            for _, L in klasor.parcalar(katmanlar):
                if son + len(L) > i:
                    break
                son += len(L)
            return son
        while i and i < len(katmanlar) and katmanlar[i].kirp:
            i -= 1
        return i

    def al(self, katmanlar, T, alan, boy, o, olcek, zemin, kagit, boyanan=None, kirli=None, kayan=()):
        """boy: ekran pikseli (en, boy), o: pikselin mantıksal piksele oranı. boyanan: süren vuruşun katmanı, tam boydan çizilir.
        kirli: son çizimden beri boyanan yer, katmanın kendi koordinatında; bilinmiyorsa None. kayan: sürüklenen katmanlar."""
        ortam = boy, o, olcek, T.m11(), T.m12(), T.m21(), T.m22(), T.dx(), T.dy(), alan.getRect(), zemin.rgba()
        if ortam != self.ortam:
            self.birak(False)  # görünüm kayınca efektler yerinde durur
            self.ortam = ortam
        self.efektler.kayan = {id(k) for k in kayan if k.stil or k.sinir or k.karisim in karisim.HESAP}
        imzalar = [(k.imza(), k is boyanan, id(k) in self.efektler.kayan) for k in katmanlar]
        if self.im and imzalar == self.imzalar:
            return self.im
        eski, i = self.imzalar, 0
        while i < min(len(eski), len(imzalar)) and eski[i] == imzalar[i]:
            i += 1

        def ciz(im, L, dx=0, dy=0):
            katmanlari_ciz(im, L, T * QTransform.fromTranslate(-dx / o, -dy / o), alan.translated(-dx / o, -dy / o), lambda k: 1.0 if k is boyanan else olcek, self.efektler)

        def yuzey(kaynak=None):
            im = QImage(kaynak) if kaynak else bos(*boy)
            im.setDevicePixelRatio(o)
            return im
        if self.alt and self.kesim > i:  # alttakilerden biri değişti
            self.alt, self.kesim = None, 0
        kesim = self._sinir(katmanlar, i)
        if kesim > self.kesim:
            self.alt = yuzey(self.alt)
            ciz(self.alt, katmanlar[self.kesim:kesim])
            self.kesim = kesim
        yer = None
        if kirli is not None and self.im and boyanan is self.boyanan and len(eski) == len(imzalar) and eski[i][0][0] == imzalar[i][0][0] \
                and eski[i][1] and imzalar[i][1] and eski[i + 1:] == imzalar[i + 1:]:
            r = (boyanan.matris() * T).mapRect(kirli)
            yer = QRectF(r.x() * o, r.y() * o, r.width() * o, r.height() * o).toAlignedRect()
            n = 3 + (efekt.menzil(boyanan.stil, math.hypot(T.m11(), T.m12()) * o) if boyanan.stil else 0)  # efekt çevre piksellere bakar
            yer = yer.adjusted(-n, -n, n, n) & self.im.rect()
        if yer is None:
            yer = QRect(0, 0, *boy)
            if not self.im:
                self.kagit = QImage(*boy, QImage.Format_RGB32)
                self.kagit.setDevicePixelRatio(o)
                self.kagit.fill(zemin)
                c = QPainter(self.kagit)
                c.fillRect(alan, kagit)
                c.end()
                self.im, self.ara = QImage(self.kagit), yuzey()
        if not yer.isEmpty():
            pay = yer.adjusted(-8, -8, 8, 8) & self.im.rect()  # Qt yüzeyin kenarında kesilen şeklin son sütununu yanlış boyuyor
            x, y, w, h = pay.getRect()
            # Karışım modları yalnızca katmanlar arasında işlesin diye ayrı bir yüzeyde birleştirilir.
            if pay == self.im.rect():
                ara = self.ara  # yeni yüzey ayırmak kopyalamaktan uzun sürer
                dizi(ara)[:] = dizi(self.alt) if self.alt else 0
            else:
                ara = self.alt.copy(pay) if self.alt else bos(w, h)
                ara.setDevicePixelRatio(o)
            ciz(ara, katmanlar[self.kesim:], x, y)
            x0, y0, w, h = yer.getRect()
            yerinde = slice(y0, y0 + h), slice(x0, x0 + w)
            dizi(self.im)[yerinde] = dizi(self.kagit)[yerinde]
            c = QPainter(self.im)
            c.setClipRect(QRectF(x0 / o, y0 / o, w / o, h / o))
            c.drawImage(QPointF(x / o, y / o), ara)
            c.end()
        self.imzalar, self.boyanan = imzalar, boyanan
        return self.im


def yol_kirpmasi(katmanlar, i):
    """i. katman düz bir şekle kırpılıysa şeklin tuvaldeki yolu: PDF ve SVG'de vektör kırpma olur. Kırpma yola inmiyorsa None."""
    k, t = katmanlar[i], taban(katmanlar, i) if katmanlar[i].kirp else None
    b = None if t is None else katmanlar[t]
    if b and b.vektor and b.vektor["dolgu"] and not b.vektor["cizgi"] and not b.vektor.get("desen") and not b.stil and not b.sinir and b.opaklik == 1 and b.karisim == "Normal" \
            and not k.ayar and not k.stil and not k.sinir and k.karisim == "Normal":
        return b.matris().map(yol_kur(b.vektor))


def kirpma_gizli(katmanlar, i):
    """Kırpıldığı katman gizliyse o da görünmez."""
    t = taban(katmanlar, i) if katmanlar[i].kirp else None
    return t is not None and not katmanlar[t].gorunur


def birlestir(katmanlar, w, h):
    im = bos(w, h)
    katmanlari_ciz(im, katmanlar, QTransform())
    return im


def _svg_yol(yol):
    d, i = [], 0
    while i < yol.elementCount():
        e = yol.elementAt(i)
        n = 3 if e.isCurveTo() else 1
        d.append(("C" if n == 3 else "M" if e.isMoveTo() else "L")
                 + " ".join(f"{yol.elementAt(j).x:.3f} {yol.elementAt(j).y:.3f}" for j in range(i, i + n)))
        i += n
    return "".join(d)


def _svg_resim(im, en, boy, ad):
    t = QBuffer()
    t.open(QBuffer.WriteOnly)
    if not im.save(t, "PNG"):
        raise OSError(f"{ad} katmanı kaydedilemedi.")
    return f'<image width="{en:g}" height="{boy:g}" preserveAspectRatio="none" xlink:href="data:image/png;base64,{base64.b64encode(bytes(t.data())).decode()}"/>'


def _svg_yolu(d, dolgu, cizgi=None, kalinlik=0.0, kural="evenodd", birlesim="miter", ek="", uc="round"):
    return (f'<path d="{d}" fill="{dolgu or "none"}" fill-rule="{kural}" stroke="{cizgi or "none"}" '
            f'stroke-width="{kalinlik:.3f}" stroke-linecap="{uc}" stroke-linejoin="{birlesim}"{ek}/>')


def _svg_matris(T):
    return f"matrix({T.m11():.6f} {T.m12():.6f} {T.m21():.6f} {T.m22():.6f} {T.dx():.3f} {T.dy():.3f})"


def _svg_parcalar(parcalar, i, T=None):
    s = []
    for j, k in enumerate(parcadan(parcalar, T)):
        s += [f'<g transform="{_svg_matris(k.matris())}" opacity="{k.opaklik:.3f}" style="mix-blend-mode:{CSS_KARISIM.get(k.karisim, "normal")}">', *_svg_sekil(k.vektor, f"{i}_{j}"), "</g>"]
    return s


def _svg_sekil(v, i):
    """Şeklin SVG satırları, kendi koordinatında. i: kimliklerin sonuna eklenir."""
    if v.get("sembol"):
        return _svg_parcalar(v["sembol"]["parcalar"], i, QTransform.fromTranslate(v["w"] / 2, v["h"] / 2))
    yol, s = _svg_yolu, []
    d = "".join(_svg_yol(yol_kur({"yollar": [y]})) + "Z" * y["kapali"] for y in v["yollar"])
    cizgi, uclar = cizgi_ve_uclar(v) if v["cizgi"] else (None, QPainterPath())
    dolgu = v["dolgu"]
    if dolgu and v.get("ag"):
        im, r = agrenk.resim(v["ag"], v["w"], v["h"])
        s.append(f'<pattern id="r{i}" patternUnits="userSpaceOnUse" x="{r.x():.3f}" y="{r.y():.3f}" width="{r.width():.3f}" height="{r.height():.3f}">{_svg_resim(im, r.width(), r.height(), "Ağ geçişi")}</pattern>')
        dolgu = f"url(#r{i})"
    elif dolgu and v.get("gecis"):
        a, b = gecis_yeri(v)
        tur, yer = (("radial", f'cx="{a.x():.3f}" cy="{a.y():.3f}" r="{(b - a).x():.3f}"') if v["gecis"]["daire"] else
                    ("linear", f'x1="{a.x():.3f}" y1="{a.y():.3f}" x2="{b.x():.3f}" y2="{b.y():.3f}"'))
        s.append(f'<{tur}Gradient id="r{i}" gradientUnits="userSpaceOnUse" {yer}><stop offset="0" stop-color="{dolgu}"/>'
                 f'<stop offset="1" stop-color="{v["gecis"]["renk"]}"/></{tur}Gradient>')
        dolgu = f"url(#r{i})"
    kesik = f' stroke-dasharray="{" ".join(f"{x * v["kalinlik"]:.3f}" for x in kesik_boylari(v))}"' if v.get("kesik") else ""
    kural = "nonzero" if v.get("kural") else "evenodd"
    bicim = {"kural": kural, "ek": kesik, "uc": KAPLAR.get(v.get("kap"), (0, "round"))[1], "birlesim": KOSELER.get(v.get("kose"), (0, "miter"))[1]}
    if v.get("desen"):  # karo bir kez yazılır, yerlerine kopyalanır
        if dolgu:
            s.append(yol(d, dolgu, kural=kural))
        dolgu = None
        s += [f'<defs><g id="d{i}">', *_svg_parcalar(v["desen"]["parcalar"], f"{i}_d"), "</g></defs>",
              f'<clipPath id="c{i}"><path d="{d}" clip-rule="{kural}"/></clipPath><g clip-path="url(#c{i})">',
              *(f'<use xlink:href="#d{i}" transform="{_svg_matris(T)}"/>' for T in desen.yerler(v["desen"], v["w"], v["h"])), "</g>"]
    if degisken(v):
        if dolgu:
            s.append(yol(d, dolgu, kural=kural))
        s += [yol(_svg_yol(x), v["cizgi"], kural="nonzero") for x in (cizgi_seridi(v, cizgi), uclar) if not x.isEmpty()]
    elif uclar.isEmpty():
        if dolgu or v["cizgi"]:
            s.append(yol(d, dolgu, v["cizgi"], v["kalinlik"], **bicim))
    else:  # uçlu çizgi dolgudan ayrı yazılır: yolu biraz kısadır
        if dolgu:
            s.append(yol(d, dolgu, kural=kural))
        s += yol(_svg_yol(cizgi), None, v["cizgi"], v["kalinlik"], **bicim), yol(_svg_yol(uclar), v["cizgi"], kural="nonzero")
    return s


def svg(katmanlar, w, h):
    """Görünür katmanlar SVG olarak. Yazı da yola çevrilir: açan bilgisayarda yazı tipi olmasa da aynı görünür."""
    yol = _svg_yolu
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}">']
    for i, k in enumerate(katmanlar):
        if not k.gorunur or kirpma_gizli(katmanlar, i):
            continue
        kirpma = yol_kirpmasi(katmanlar, i)
        if k.pers and not (k.ayar or k.stil or k.sinir or k.kirp):  # SVG'de perspektif yok: iki kat büyük resim olarak girer
            d, im = k.kopya(), bos(2 * w, 2 * h)
            d.opaklik, d.karisim = 1.0, "Normal"
            katmanlari_ciz(im, [d], QTransform.fromScale(2, 2))
            s.append(f'<g opacity="{k.opaklik:.3f}" style="mix-blend-mode:{CSS_KARISIM.get(k.karisim, "normal")}">{_svg_resim(im, w, h, k.ad)}</g>')
            continue
        if k.ayar or k.stil or k.sinir or k.kirp and kirpma is None:
            raise ValueError("Ayar katmanı, katman efekti, parlaklığa göre karıştırma ve düz bir şekil dışında bir şeye kırpılmış katman SVG'ye yazılamaz. Bu katmanları gizle ya da PNG olarak dışa aktar.")
        if kirpma is not None:
            s.append(f'<clipPath id="k{i}"><path d="{_svg_yol(kirpma)}" clip-rule="{'nonzero' if kirpma.fillRule() == Qt.WindingFill else 'evenodd'}"/></clipPath><g clip-path="url(#k{i})">')
        s.append(f'<g transform="{_svg_matris(k.matris())}" '
                 f'opacity="{k.opaklik:.3f}" style="mix-blend-mode:{CSS_KARISIM.get(k.karisim, "normal")}">')
        if k.vektor:
            s += _svg_sekil(k.vektor, i)
        elif k.yazi and k.yazi.get("efekt") and k.yazi["efekt"]["tur"] != "gecis":  # ışıltı, yankı gibi efektlerin SVG karşılığı yok: iki kat büyük resim olarak girer
            _, im = k._yazi_resmi(2)
            s.append(_svg_resim(im, *k.boyut(), k.ad))
        elif k.yazi:
            y, harfler = k.yazi, k._yazi_yolu()
            d, dolgu = _svg_yol(harfler), y["renk"]
            if y.get("efekt"):
                a, b = yaziefekt.gecis_ucu(harfler, y["efekt"])
                s.append(f'<linearGradient id="r{i}" gradientUnits="userSpaceOnUse" x1="{a.x():.3f}" y1="{a.y():.3f}" x2="{b.x():.3f}" y2="{b.y():.3f}">'
                         f'<stop offset="0" stop-color="{dolgu}"/><stop offset="1" stop-color="{y["efekt"]["renk"]}"/></linearGradient>')
                dolgu = f"url(#r{i})"
            kenar = 2 * y.get("kenar", 0)
            if y.get("golge"):
                kay = y["boy"] * 0.05
                s.append(f'<filter id="g{i}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur '
                         f'stdDeviation="{y["boy"] * 0.04:.3f}"/></filter>')
                s.append(yol(d, "#000000", "#000000" if kenar else None, kenar, "nonzero", "round",
                             f' transform="translate({kay:.3f} {kay:.3f})" opacity="0.75" filter="url(#g{i})"'))
            if kenar:
                s.append(yol(d, None, y.get("kenar_renk", "#000000"), kenar, "nonzero", "round"))
            s.append(yol(d, dolgu, kural="nonzero"))
        else:
            a = dizi(k.suzulmus())[:, :k.im.width()].copy()  # QImage belleği kopyalamaz, dizi yaşamalı
            if k.maske:
                a = carp(a, dizi(k.maske)[:, :k.maske.width()])
            en, boy = k.boyut()
            if a[0, 0, 3] == 255 and (a == a[0, 0]).all():  # düz zemin: gömülü resim yerine dikdörtgen
                b, g, r = a[0, 0, :3]
                s.append(f'<rect width="{en}" height="{boy}" fill="#{r:02x}{g:02x}{b:02x}"/>')
            else:
                s.append(_svg_resim(QImage(a.data, en, boy, en * 4, BICIM), en, boy, k.ad))
        s.append("</g>" * (1 if kirpma is None else 2))
    return "\n".join(s + ["</svg>\n"])


# ---------- proje dosyası (.fdk) ----------

def proje_bayt(w, h, katmanlar, modul=1):
    """modul: 1 Ülgen, 2 Tulpar; dosya açılırken doğru modüle gitsin diye yazılır."""
    tampon, bilgi = io.BytesIO(), []
    with zipfile.ZipFile(tampon, "w") as z:
        for i, k in enumerate(katmanlar):
            bilgi.append({a: getattr(k, a) for a in ("ad", "x", "y", "yazi", "vektor", "ayar", "stil", "kirp", "kilit", "grup", "bagli", "gorunur", "opaklik", "karisim", "olcek", "aci")})
            if k.hareket:
                bilgi[-1]["hareket"] = k.hareket
            if k.klasor:
                bilgi[-1]["klasor"] = k.klasor
            if k.pers:
                bilgi[-1]["pers"] = k.pers
            if k.etiket:
                bilgi[-1]["etiket"] = k.etiket
            if k.sinir:
                bilgi[-1]["sinir"] = k.sinir
            if k.suzgec:
                bilgi[-1]["suzgec"] = k.suzgec
            if k.im:
                b = QBuffer()
                b.open(QBuffer.WriteOnly)
                if not k.im.save(b, "PNG", 80):
                    raise OSError(f"{k.ad} katmanı kaydedilemedi.")
                z.writestr(f"{i}.png", bytes(b.data()))
            if k.maske:
                bilgi[-1]["maske"] = True
                z.writestr(f"{i}m.png", cv2.imencode(".png", dizi(k.maske)[:, :k.maske.width()])[1].tobytes())
        z.writestr("katmanlar.json", json.dumps({"w": w, "h": h, "modul": modul, "katmanlar": bilgi}, ensure_ascii=False))
    return tampon.getvalue()


def proje_yaz(yol, w, h, katmanlar, modul=1):
    dosya.bayt_yaz(yol, proje_bayt(w, h, katmanlar, modul))


def proje_modulu(yol):
    """.fdk dosyasını kaydeden modül. Bilgi yoksa (eski dosya) ya da dosya bozuksa Ülgen: hatayı orada açılış gösterir."""
    try:
        with zipfile.ZipFile(yol) as z:
            return 2 if json.loads(z.read("katmanlar.json")).get("modul") == 2 else 1
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, AttributeError):
        return 1


HIZALAR = ("sol", "orta", "sag", "iki")


def metin_kutusu(y):
    """Dosyadaki yazının kutu alanları (yalnız Sayfa bölümünde olur); kutusu yoksa boş sözlük."""
    if not y.get("en"):
        return {}
    en, yuk, aralik = float(y["en"]), float(y["yuk"]), float(y["aralik"])
    if not (0 < en <= 30000 and 0 < yuk <= 30000 and 10 <= aralik <= 1000 and y["hiza"] in HIZALAR):
        raise ValueError("metin kutusu geçersiz")
    d, g = {"en": en, "yuk": yuk, "aralik": aralik, "hiza": y["hiza"]}, y.get("izgara")
    if g is not None:  # taban çizgisi ızgarası: (çizgilerin arası, ilk çizgi), sayfanın pikseli
        adim, bas = map(float, g)
        if not (1 <= adim <= 30000 and 0 <= bas <= 30000):
            raise ValueError("taban çizgisi ızgarası geçersiz")
        d["izgara"] = adim, bas
    return d


def aci_oturt(aci, tuslar):
    """Döndürürken 0, 90, 180 ve 270'e yakınsa oraya oturur. Ctrl: serbest, Shift: 15 derecelik adımlar."""
    if tuslar & Qt.ShiftModifier:
        aci = round(aci / 15) * 15
    elif not tuslar & Qt.ControlModifier and abs(aci - round(aci / 90) * 90) <= 5:
        aci = round(aci / 90) * 90
    return aci % 360


def _sayi_oku(x):
    x = float(x)
    if not abs(x) < 1e6:  # NaN ve sonsuz da buraya düşer
        raise ValueError("sayı geçersiz")
    return x


def _renk_oku(r):
    if r is not None and not QColor(str(r)).isValid():
        raise ValueError("renk geçersiz")
    return r and str(r)


def _parca_oku(d, derin):
    """Tek şekil yapılırken saklanan özgün şekil; "Geri ayır" bunları geri koyar."""
    v = _vektor_oku(d["vektor"], derin)
    yer = [float(x) for x in d["yer"]]
    if len(yer) != 4 or not all(abs(x) < 1e6 for x in yer) or yer[2] <= 0:
        raise ValueError("şeklin yeri geçersiz")
    return {"ad": str(d["ad"]), "yer": yer, "vektor": v, "opaklik": min(max(_sayi_oku(d["opaklik"]), 0), 1),
            "karisim": d["karisim"] if d["karisim"] in TUM_KARISIM else "Normal", "stil": efekt.stil(d["stil"]) if d.get("stil") else None}


def _cizgi_oku(v):
    """Kenar çizgisinin isteğe bağlı biçimi; bozuk olan atılır."""
    d, kesik, uc = {}, v.get("kesik"), v.get("uc")
    if isinstance(kesik, str) and kesik in KESIK:
        d["kesik"] = kesik
    elif isinstance(kesik, list) and 2 <= len(kesik) <= 16 and len(kesik) % 2 == 0:
        kesik = [min(max(float(x), 0.0), 1e4) for x in kesik]
        if sum(kesik) > 0.05:
            d["kesik"] = kesik
    if isinstance(uc, list) and len(uc) == 2 and any(uc):
        d["uc"] = [u if isinstance(u, str) and u in UCLAR else "" for u in uc]
    if isinstance(v.get("profil"), list) and 2 <= len(v["profil"]) <= 200:
        d["profil"] = sorted([min(max(_sayi_oku(t), 0.0), 1.0), min(max(_sayi_oku(x), 0.0), 10.0)] for t, x in v["profil"])
    if v.get("yassi") is not None:
        d["yassi"] = _sayi_oku(v["yassi"]) % 180
    for ad, olan in (("kap", KAPLAR), ("kose", KOSELER)):
        if isinstance(v.get(ad), str) and v[ad] in olan:
            d[ad] = v[ad]
    return d


def _barkod_oku(b):
    import barkod  # barkod bu modülü kullanıyor
    return (d := barkod.oku(b)) and {**d, "ince": min(max(_sayi_oku(b.get("ince", 4)), 0.01), 1000)}


def _cizelge_oku(c):
    import cizelge  # cizelge bu modülü kullanıyor
    return cizelge.oku(c)


def _yollar_oku(L):
    yollar = [{"kapali": bool(y["kapali"]), "n": [[_sayi_oku(x) for x in n] for n in y["n"]]} for y in L]
    if not yollar or any(not y["n"] or any(len(n) != 6 for n in y["n"]) for y in yollar):
        raise ValueError("şeklin noktaları eksik")
    return yollar


def _yazi_yolu_oku(y):
    """Yazının oturduğu yol: {"yollar", "bas": ortasının yeri (yüzde), "ters", "uzak": yoldan uzaklık (yazı boyunun yüzdesi), "kok"}."""
    d = {"yollar": _yollar_oku(y["yollar"]), "bas": min(max(_sayi_oku(y["bas"]), 0), 100), "ters": bool(y["ters"]), "uzak": min(max(_sayi_oku(y["uzak"]), -300), 300)}
    if len(y.get("kok") or ()) == 2:
        d["kok"] = [_sayi_oku(x) for x in y["kok"]]
    return d


def desen_oku(d, derin=0):
    sayi = _sayi_oku
    w, h = sayi(d["w"]), sayi(d["h"])
    if not (0.5 <= w <= 1e5 and 0.5 <= h <= 1e5):
        raise ValueError("desenin boyu geçersiz")
    return desen.yeni(str(d["ad"]), w, h, [{**p, "stil": None} for p in (_parca_oku(x, derin + 1) for x in d["parcalar"][:500])], min(max(sayi(d["olcek"]), 1), 1000),
                      min(max(sayi(d["bosluk"]), -90), 500), sayi(d["aci"]) % 360, bool(d["tugla"]))


def sembol_oku(d, derin=0):
    return {"ad": str(d["ad"]), "parcalar": [{**_parca_oku(x, derin + 1), "stil": None} for x in d["parcalar"][:2000]]}


def _vektor_oku(v, derin=0):
    sayi, renk, yollar = _sayi_oku, _renk_oku, _yollar_oku(v["yollar"])
    g = v.get("gecis")
    return {"yollar": yollar, "dolgu": renk(v["dolgu"]), "cizgi": renk(v["cizgi"]),
            "kalinlik": min(max(sayi(v["kalinlik"]), 0.01), 5000), "w": sayi(v["w"]), "h": sayi(v["h"]),
            **({"gecis": {"renk": renk(str(g["renk"])), "aci": sayi(g["aci"]) % 360, "daire": bool(g["daire"])}} if g else {}),
            **_cizgi_oku(v),
            **({"kural": "sar"} if v.get("kural") == "sar" else {}),
            **({ad: oku(v[ad], derin) for ad, oku in (("desen", desen_oku), ("sembol", sembol_oku)) if v.get(ad)} if derin < 6 else {}),
            **({"ag": agrenk.oku(v["ag"], sayi, renk)} if v.get("ag") else {}),
            **({"yuzey": True} if v.get("yuzey") else {}),
            **({"qr": str(v["qr"])[:2000]} if v.get("qr") else {}),
            **({"barkod": b} if v.get("barkod") and (b := _barkod_oku(v["barkod"])) else {}),
            **({"cizelge": c} if v.get("cizelge") and (c := _cizelge_oku(v["cizelge"])) else {}),
            **({"parcalar": [_parca_oku(d, derin + 1) for d in v["parcalar"]], "yer": [sayi(x) for x in v["yer"]][:4]}
               if derin < 20 and v.get("parcalar") and len(v.get("yer") or ()) == 4 else {})}


def proje_oku(yol, sinif=Katman):
    try:
        with zipfile.ZipFile(yol) as z:
            d = json.loads(z.read("katmanlar.json"))
            w, h, sonuc = int(d["w"]), int(d["h"]), []
            if not (0 < w <= 30000 and 0 < h <= 30000):
                raise ValueError("tuval boyutu geçersiz")
            for i, b in enumerate(d["katmanlar"]):
                im = y = None
                v = _vektor_oku(b["vektor"]) if b.get("vektor") else None
                ayar, bagli = b.get("ayar"), b.get("bagli")
                if ayar:
                    ayar = efekt.ayar(ayar["tur"], w, h, ayar)
                if v or ayar:
                    pass
                elif b["yazi"]:
                    y = {"metin": str(b["yazi"]["metin"]), "font": str(b["yazi"]["font"]),
                         "boy": min(max(int(b["yazi"]["boy"]), 1), 5000), "renk": _renk_oku(str(b["yazi"]["renk"])),
                         "kalin": bool(b["yazi"]["kalin"]), "italik": bool(b["yazi"]["italik"]),
                         "kenar": min(max(int(b["yazi"].get("kenar", 0)), 0), 500), "golge": bool(b["yazi"].get("golge")),
                         "kavis": min(max(int(b["yazi"].get("kavis", 0)), -100), 100),
                         "kenar_renk": _renk_oku(str(b["yazi"].get("kenar_renk", "#000000"))),
                         "harf": min(max(int(b["yazi"].get("harf", 0)), -20), 200)}
                    y.update(metin_kutusu(b["yazi"]))
                    if y.get("en") and b["yazi"].get("akis") and (a := akis.oku(b["yazi"]["akis"])):
                        y["akis"] = a
                    if b["yazi"].get("yol"):
                        y["yol"] = _yazi_yolu_oku(b["yazi"]["yol"])
                    if e := yaziefekt.oku(b["yazi"].get("efekt")):
                        y["efekt"] = e
                else:
                    im = QImage.fromData(z.read(f"{i}.png")).convertToFormat(BICIM)
                    if im.isNull():
                        raise ValueError(f"{i + 1}. katmanın görüntüsü bozuk")
                k = sinif(str(b["ad"]), _sayi_oku(b["x"]), _sayi_oku(b["y"]), im, y, v)
                k.ayar, k.stil = ayar, efekt.stil(b["stil"]) if b.get("stil") else None
                if im and isinstance(bagli, dict) and isinstance(bagli.get("yol"), str):
                    p = islem.temizle(bagli.get("ayar"))
                    p = {a: v for a, v in p.items() if a not in islem.KUNYE}
                    k.bagli = {"yol": bagli["yol"], "ayar": p}
                if (im or ayar) and b.get("maske"):
                    m = cv2.imdecode(np.frombuffer(z.read(f"{i}m.png"), np.uint8), cv2.IMREAD_GRAYSCALE)
                    if m is None or m.shape != k.boyut()[::-1]:
                        raise ValueError(f"{i + 1}. katmanın maskesi bozuk")
                    k.maske = maske_resmi(m)
                k.kirp = i > 0 and b.get("kirp") is True
                k.kilit, k.grup = b.get("kilit") is True, min(max(int(b.get("grup") or 0), 0), 10 ** 6)
                k.gorunur, k.opaklik = bool(b["gorunur"]), min(max(_sayi_oku(b["opaklik"]), 0), 1)
                k.karisim = b["karisim"] if b["karisim"] in TUM_KARISIM else "Normal"
                k.olcek, k.aci = min(max(_sayi_oku(b["olcek"]), 0.01), 100), _sayi_oku(b["aci"]) % 360
                if b.get("pers") and not ayar:
                    k.pers = tuple(_sayi_oku(x) for x in b["pers"])
                    if len(k.pers) != 6 or abs(k._pers(*k.boyut()).determinant()) < 1e-9:
                        raise ValueError("perspektif geçersiz")
                k.hareket = hareket.oku(b.get("hareket"))
                k.klasor, k.etiket = klasor.oku(b.get("klasor"), TUM_KARISIM), etiket.oku(b.get("etiket"))
                k.sinir = sinir.oku(b.get("sinir"))
                k.suzgec = suzgec.acik(suzgec.oku(b.get("suzgec"))) if im else None
                sonuc.append(k)
            klasor.duzelt(sonuc)
    except (zipfile.BadZipFile, KeyError, TypeError, ValueError, OverflowError) as e:
        raise ValueError(f"Proje dosyası okunamadı: {e}") from e
    if not sonuc:
        raise ValueError("Projede katman yok.")
    return w, h, sonuc


# ---------- tuval ----------

class Sahne(miknatis.Miknatisli, klonpers.PerspektifKlon, QWidget):
    bitti = pyqtSignal(str)         # geri alınabilir bir işlem tamamlandı
    mesaj = pyqtSignal(str)
    yazi_istendi = pyqtSignal(QPointF)
    renk_alindi = pyqtSignal(QColor)
    halka_istendi = pyqtSignal(QPointF)  # sağ tık; yalnız Tulpar dinler
    sekil_cizildi = pyqtSignal(QPointF, QPointF)
    gecis_cekildi = pyqtSignal(str, QPointF, QPointF)  # bas, cek ya da birak; çizginin başı ve sonu
    gorunum = pyqtSignal()
    foto = True                     # Ülgen: zemini Ayarlar'daki nötr griye uyar
    en_az = 1                       # belgede kalması gereken katman; Sayfa'da kâğıt katman olmadığı için 0
    ek_kilavuz = {"x": [], "y": []}  # taşırken ayrıca yapışılan çizgiler (sayfa kenarı, sütun)

    def __init__(self):
        super().__init__()
        self.tekerlek = gecis.Akici(self, self._tekerle)
        self.netles = QTimer(self, singleShot=True, interval=120, timeout=self.update)
        self.cizilen = None             # hazır görüntünün çizildiği görünüş ve kaç saniye sürdüğü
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
        self.koyult, self.isik_yer, self.isik_guc, self.vurus = False, "her", 0.3, None  # aç / koyulaştır fırçası
        self.kalem = self.nokta = None  # çizimi süren yolun katmanı; seçili nokta (yol, sıra)
        self.surukluyor = self.oynadi = False
        self.basinc = self.son_basinc = 1.0  # çizim tabletinin kalemi: 0..1; farede hep 1
        self.basinc_boy, self.basinc_koyu = True, False  # basınç neyi değiştirir
        self.klasor, self.birlikte, self.birlikte_basla = None, [], []  # Ülgen: seçili klasörün numarası; birlikte taşınan katmanlar (klasörün içi ya da listede seçilenler)
        self.kose_kipi, self.kose = False, None  # Ülgen: köşeler tek tek çekilir; çekilen köşenin sırası
        self.kilavuz = []               # taşırken yapışılan çizgiler: ("x" ya da "y", tuval konumu)
        self._sinir = None, None        # (anahtar, ekrandaki seçim çizgisi)
        self.karinca = QTimer(self, interval=200, timeout=self.update)
        self.fare = QPointF(-1, -1)
        self.birlesim, self.kirli = Birlesim(), None  # kirli: son çizimden beri fırçanın değdiği yer; bilinmiyorsa None
        g = QPixmap(16, 16)
        g.fill(QColor("#9a9a9a"))
        c = QPainter(g)
        c.fillRect(0, 0, 8, 8, QColor("#c4c4c4"))
        c.fillRect(8, 8, 8, 8, QColor("#c4c4c4"))
        c.end()
        self.kareli = QBrush(g)

    def katman(self):
        return self.katmanlar[self.aktif] if 0 <= self.aktif < len(self.katmanlar) else None

    def alan(self):
        """Tuvalde görünen yer; Sayfa'da kesim payını da kapsar."""
        return QRectF(0, 0, self.w, self.h)

    def cizilecek(self):
        return self.katmanlar

    def hedef(self, k):
        """Fırça, silgi ve seçim işlemlerinin değiştireceği görüntü: katmanın maskesi ya da kendisi."""
        return k.maske if k.maske and (self.maskede == self.aktif or k.ayar) else k.im

    # --- seçim ---

    def sec(self, m):
        """Seçimi değiştirir; boş maske seçimi kaldırır."""
        self.secim = m if m is not None and m.any() else None
        self._sinir = None, None  # yeni dizi, silinen eskisinin kimliğini alabilir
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
        if self.arac == "hizli":
            _vurus(m, n, self.boy / 2)
            if m.any():
                m = hizli_sec(birlestir(self.katmanlar, self.w, self.h), m)
        elif self.arac == "dikdortgen":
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
            self._sinir = anahtar, yol if yol.elementCount() < 6000 else self._cok_parcali(m)
        return self._sinir[1]

    @staticmethod
    def _cok_parcali(m):
        """Binlerce parçalı seçimin (renk aralığı) sınırı: çizgi olarak çizmek saniyeler sürerdi, sınır pikselleri dört renk adımıyla hazırlanır."""
        ic = (m > 127).astype(np.uint8)
        y, x = np.nonzero(ic - cv2.erode(ic, np.ones((3, 3), np.uint8), borderType=cv2.BORDER_REPLICATE))
        kareler = []
        for adim in range(8):
            im = bos(m.shape[1], m.shape[0])
            dizi(im)[y, x] = np.where(((x + y - adim) % 8 < 4)[:, None], np.uint8([255] * 4), np.uint8([0, 0, 0, 255]))
            kareler.append(im)
        return kareler

    @staticmethod
    def _karincalar(c, yol):
        if isinstance(yol, list):
            c.drawImage(QPointF(0, 0), yol[int(time.monotonic() * 5) % len(yol)])
            return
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
        return min(max(self.width() - 40, 1) / self.w, max(self.height() - 40, 1) / self.h)

    def sigdir_merkezi(self):
        return QPointF(self.w / 2, self.h / 2)

    def olcek(self):
        return self.oran or self.sigdir_orani()

    def gorunus(self):
        """Tuval pikseli -> ekran."""
        m = self.merkez if self.oran else self.sigdir_merkezi()
        s = self.olcek()
        return QTransform().translate(self.width() / 2, self.height() / 2).scale(s, s).translate(-m.x(), -m.y())

    def tuvale(self, pos):
        return self.gorunus().inverted()[0].map(QPointF(pos))

    def yakinlas(self, oran, pos=None):
        if not self.w:
            return
        self.tekerlek.kes()
        pos = pos or QPointF(self.width() / 2, self.height() / 2)
        q = self.tuvale(pos)
        self.oran = None if oran is None or oran <= self.sigdir_orani() else min(oran, 16)
        self.merkez = q - (pos - QPointF(self.width() / 2, self.height() / 2)) / self.olcek()
        self.update()
        self.gorunum.emit()

    def _tekerle(self, adim, yer):
        self._gorunus_kayiyor()
        self.yakinlas(self.olcek() * 1.25 ** adim, yer)

    def _gorunus_kayiyor(self):
        """Çizimi uzun süren belgede yakınlaştırırken ve kaydırırken arada hazır görüntü gösterilir; kısa aralıkla netleşir."""
        if self.cizilen and self.cizilen[1] > 0.08 and (self.cizilen[1] > 0.2 or not self.netles.isActive()):  # çok ağır belge yalnız durunca netleşir
            self.netles.start()

    def wheelEvent(self, e):
        if self.w:
            self.tekerlek.ekle(e.angleDelta().y() / 120, QPointF(e.pos()), abs(e.angleDelta().y()) < 60)

    def resizeEvent(self, e):
        self.gorunum.emit()

    # --- taşıma tutamaçları ---

    def _kayanlar(self):
        """Şu an fareyle taşınan katmanlar."""
        return () if self.tut != "tasi" else [k for k, _, _ in self.birlikte_basla] or [k for k in (self.tutulan,) if k]

    def _tutamaclar(self):
        k = self.katman()
        if self.arac == "tasi" and self.birlikte:
            r = QRectF()
            for x in self.birlikte:
                if not x.ayar:
                    r = r.united((x.matris() * self.gorunus()).mapRect(QRectF(0, 0, *x.boyut())))
            return [r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()] if r.isValid() else None, {}
        if self.arac != "tasi" or not k or k.ayar:
            return None, {}
        kose = [self.gorunus().map(q) for q in k.koseler()]
        ust, orta = (kose[0] + kose[1]) / 2, self.gorunus().map(QPointF(k.x, k.y))
        d = ust - orta
        boy = math.hypot(d.x(), d.y()) or 1
        return kose, {} if k.kilit and self.foto else {"boyut": kose, "dondur": [ust + d * (26 / boy)]}

    def _gorunen_yer(self):
        """Tutamaçların durabileceği ekran parçası."""
        return QRectF(self.rect()).adjusted(7, 7, -7, -7)

    def tutamaclar(self):
        """Tutamaçların ekrandaki yeri. Öğe ekrandan taşıyorsa tutamaç görünen kenara gelir ki tutulabilsin."""
        kose, t = self._tutamaclar()
        r = self._gorunen_yer()
        if not kose or r.isEmpty() or not QPolygonF(kose).boundingRect().intersects(r):
            return kose, t

        def ice(q):
            return QPointF(min(max(q.x(), r.left()), r.right()), min(max(q.y(), r.top()), r.bottom()))
        orta, yeni = (kose[0] + kose[2]) / 2, {}
        for ad, n in t.items():
            if ad == "dondur" and not r.contains(n[0]) and r.contains(2 * orta - n[0]):
                n = [2 * orta - n[0]]  # üstte yer yoksa altta durur
            yeni[ad] = [ice(q) for q in n]
        return kose, yeni

    def _tutulan_yer(self, pos):
        """İmlecin altındaki tutamacın adı; yoksa "tasi"."""
        for t in (self.tutamaclar()[1], self._tutamaclar()[1]):
            for ad, n in t.items():
                if any((x - pos).manhattanLength() < 16 for x in n):
                    return ad
        return "tasi"

    def _aci_yaz(self, c, aci):
        """Döndürürken imlecin yanında açı görünür."""
        yazi = f"{round(aci, 1) % 360:g}°"
        r = QRectF(self.fare.x() + 16, self.fare.y() + 16, c.fontMetrics().horizontalAdvance(yazi) + 14, 22)
        r.moveLeft(min(r.left(), self.width() - r.width() - 4))
        r.moveTop(min(r.top(), self.height() - r.height() - 4))
        c.setPen(Qt.NoPen)
        c.setBrush(QColor(20, 22, 26, 225))
        c.drawRoundedRect(r, 5, 5)
        c.setBrush(Qt.NoBrush)
        c.setPen(QColor("#ffffff"))
        c.drawText(r, Qt.AlignCenter, yazi)

    # --- kalem ---

    def _yol_katmani(self):
        k = self.katman()
        return k if self.arac == "kalem" and k and k.yollar() and k.gorunur else None

    def _suren(self):
        """Çizimi süren yol; katman değiştiyse, silindiyse ya da yol bittiyse None."""
        return self.kalem if self.kalem and self.kalem is self._yol_katmani() else None

    def _secili_nokta(self):
        """Seçili nokta; katman değişmiş ya da kısalmışsa None."""
        k = self._yol_katmani()
        if k and self.nokta:
            i, j = self.nokta
            y = k.yollar()
            if i < len(y) and j < len(y[i]["n"]):
                return y[i]["n"][j]
        return None

    def _kalem_bul(self, pos):
        """pos altındaki (tür, yol, sıra); yoksa None. Tutamaçlar yalnız seçili noktada görünür."""
        k = self._yol_katmani()
        if not k:
            return None
        T, yollar = k.yol_matrisi() * self.gorunus(), k.yollar()

        def yakin(x, y):
            return (T.map(QPointF(x, y)) - pos).manhattanLength() < 11
        for i, y in enumerate(yollar):
            for j, n in enumerate(y["n"]):
                if yakin(n[0], n[1]):
                    return "nokta", i, j
        n = self._secili_nokta()
        if n:
            for tur, a in (("cikis", 4), ("giris", 2)):
                if any(n[a:a + 2]) and yakin(n[0] + n[a], n[1] + n[a + 1]):
                    return (tur, *self.nokta)
        return None

    def _kalem_bas(self, pos, q, alt):
        bulunan, k = self._kalem_bul(pos), self._suren()
        self.oynadi = False
        if bulunan:
            tur, i, j = bulunan
            y, self.nokta = self._yol_katmani().yollar()[i], (i, j)
            self.tut, self.tutulan = tur, self._yol_katmani()
            if k and tur == "nokta" and j == 0 and len(y["n"]) > 1:
                y["kapali"], self.kalem, self.oynadi = True, None, True
            elif alt and tur == "nokta":
                n, self.oynadi = y["n"][j], True
                if any(n[2:]):
                    n[2:] = [0.0] * 4
                else:
                    a, b = y["n"][j - 1 if y["kapali"] else max(0, j - 1)], y["n"][(j + 1) % len(y["n"]) if y["kapali"] else min(j + 1, len(y["n"]) - 1)]
                    x, z = (b[0] - a[0]) / 5, (b[1] - a[1]) / 5
                    n[2:] = [-x, -z, x, z]
            if self.oynadi:
                self.tut = "kalem"
                self.tutulan.oturt()
            return
        if not k and self._cizgiye_nokta(q):
            return
        if k:
            p = k.matris().inverted()[0].map(q)
            k.vektor["yollar"][0]["n"].append([p.x(), p.y(), 0.0, 0.0, 0.0, 0.0])
            k.oturt()
        else:
            k = self.kalem = vektor_katmani("Yol", [{"kapali": False, "n": [[q.x(), q.y(), 0.0, 0.0, 0.0, 0.0]]}],
                                            None, self.renk.name(), self.kalinlik)
            self.aktif = self.aktif + 1 if self.katman() else len(self.katmanlar)  # seçim yoksa en üste
            self.katmanlar.insert(self.aktif, k)
        self.nokta = 0, len(k.vektor["yollar"][0]["n"]) - 1
        self.tut, self.tutulan, self.oynadi = "yeni", k, True

    def _cizgiye_nokta(self, q):
        """Seçili yolun çizgisine tıklandıysa şekli bozmadan oraya nokta ekler."""
        k = self._yol_katmani()
        if not k:
            return False
        p = k.yol_matrisi().inverted()[0].map(q)
        p, en_iyi = np.array([p.x(), p.y()]), (6 / (self.olcek() * k.olcek), None)
        t = np.linspace(0, 1, 201)[1:-1, None]
        for i, y in enumerate(k.yollar()):
            n = y["n"]
            for j in range(len(n) - (not y["kapali"])):
                a, b = n[j], n[(j + 1) % len(n)]
                P = np.array([a[:2], np.add(a[:2], a[4:]), np.add(b[:2], b[2:4]), b[:2]])
                duz = not (any(a[4:]) or any(b[2:4]))
                egri = P[0] + (P[3] - P[0]) * t if duz else (
                    (1 - t) ** 3 * P[0] + 3 * t * (1 - t) ** 2 * P[1] + 3 * t * t * (1 - t) * P[2] + t ** 3 * P[3])
                uzak = np.hypot(*(egri - p).T)
                if uzak.min() < en_iyi[0]:
                    en_iyi = uzak.min(), (i, j, a, b, P, float(t[uzak.argmin(), 0]), duz)
        if not en_iyi[1]:
            return False
        i, j, a, b, P, t, duz = en_iyi[1]
        if duz:
            yeni = [*(P[0] + (P[3] - P[0]) * t), 0.0, 0.0, 0.0, 0.0]
        else:
            A = P[:-1] + (P[1:] - P[:-1]) * t
            B = A[:-1] + (A[1:] - A[:-1]) * t
            m = B[0] + (B[1] - B[0]) * t
            a[4:], b[2:4] = (A[0] - P[0]).tolist(), (A[2] - P[3]).tolist()
            yeni = [*m, *(B[0] - m), *(B[1] - m)]
        k.yollar()[i]["n"].insert(j + 1, [float(v) for v in yeni])
        k.oturt()
        self.nokta, self.tut, self.tutulan, self.oynadi = (i, j + 1), "nokta", k, True
        return True

    def _kalem_surukle(self, k, pos, alt):
        n = self._secili_nokta()
        if self.tut == "kalem" or not n or k is not self.katman():  # sürüklerken araç ya da adım değişti
            return
        if (pos - self.son_ekran).manhattanLength() < 4 and not self.surukluyor:
            return
        self.surukluyor = self.oynadi = True
        p = k.yol_matrisi().inverted()[0].map(self.tuvale(pos))
        if self.tut == "nokta":
            n[:2] = p.x(), p.y()
        else:
            a, b = (2, 4) if self.tut == "giris" else (4, 2)  # sürüklenen, karşı tutamaç
            x, y = p.x() - n[0], p.y() - n[1]
            uz, karsi = math.hypot(x, y), math.hypot(*n[b:b + 2])
            if self.tut == "yeni":
                n[b:b + 2] = -x, -y
            elif not alt and uz and karsi and n[a] * n[b] + n[a + 1] * n[b + 1] < -0.999 * karsi * math.hypot(*n[a:a + 2]):
                n[b:b + 2] = -x / uz * karsi, -y / uz * karsi  # yumuşak nokta yumuşak kalır
            n[a:a + 2] = x, y
        k.oturt()

    def _nokta_sil(self, pos):
        """False: orada nokta yok."""
        b = self._kalem_bul(pos)
        if not b or b[0] != "nokta":
            return False
        k, (_, i, j) = self._yol_katmani(), b
        n = k.yollar()[i]["n"]
        if len(n) < 3:
            self.mesaj.emit("Şekilde en az iki nokta kalmalı. Hepsini kaldırmak için katmanı sil.")
            return True
        del n[j]
        self.nokta = None
        k.oturt()
        self.bitti.emit("kalem")
        return True

    def kalem_birak(self):
        """Çizimi bitirir. Tek noktada kalan yol görünmez bir katman bırakmasın diye silinir."""
        k, self.kalem, self.nokta = self.kalem, None, None
        i = next((i for i, x in enumerate(self.katmanlar) if x is k), None)
        if i is not None and len(k.vektor["yollar"][0]["n"]) < 2 and len(self.katmanlar) > self.en_az:
            del self.katmanlar[i]
            self.aktif = max(0, self.aktif - (self.aktif >= i))
            self.bitti.emit("kalem")
        self.update()

    def keyPressEvent(self, e):
        if self.kalem and not self.tut and e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self.kalem_birak()
        elif not self._miknatis_tus(e.key()):
            super().keyPressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self.miknatis and e.button() == Qt.LeftButton:
            self._miknatis_kapat()
        else:
            super().mouseDoubleClickEvent(e)

    def _kalem_ciz(self, c, T):
        k = self._yol_katmani()
        if not k:
            return
        T, yollar = k.yol_matrisi() * T, k.yollar()
        c.setBrush(Qt.NoBrush)
        c.setPen(QPen(VURGU, 1.2))
        c.drawPath(T.map(yol_kur({"yollar": yollar})))
        if self._suren() and not self.tut and self.fare.x() >= 0:
            son = yollar[0]["n"][-1]
            yol = QPainterPath(T.map(QPointF(*son[:2])))
            yol.cubicTo(T.map(QPointF(son[0] + son[4], son[1] + son[5])), self.fare, self.fare)
            c.setPen(QPen(VURGU, 1, Qt.DashLine))
            c.drawPath(yol)
        c.setPen(QPen(VURGU, 1.3))
        n = self._secili_nokta()
        if n:
            for a in (2, 4):
                if any(n[a:a + 2]):
                    uc = T.map(QPointF(n[0] + n[a], n[1] + n[a + 1]))
                    c.drawLine(T.map(QPointF(*n[:2])), uc)
                    c.setBrush(Qt.white)
                    c.drawEllipse(uc, 4, 4)
        for i, y in enumerate(yollar):
            for j, n in enumerate(y["n"]):
                q = T.map(QPointF(*n[:2]))
                c.setBrush(VURGU if self.nokta == (i, j) else Qt.white)
                c.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
        c.setBrush(Qt.NoBrush)

    # --- boyama ---

    def _boyanabilir(self, kilide_uy=True):
        k = self.katman()
        if not k:
            return None
        if k.kilit and self.foto and kilide_uy and not self.klasor:
            self.mesaj.emit("Katman kilitli. Kilidi açmak için Ctrl+Alt+L.")
            return None
        if self.klasor:
            self.mesaj.emit("Klasör boyanmaz. Sağdaki listeden içindeki bir katmanı seç.")
            return None
        if k.ayar and k.maske and k.gorunuyor():
            return k
        if k.ayar:
            self.mesaj.emit("Ayar katmanını yalnızca bir yerde göstermek için önce Bir yerini gizle'ye bas, sonra boya.")
        elif not k.im:
            self.mesaj.emit("Yazı ve şekil boyanamaz. Önce Katman > Resme çevir.")
        elif not k.gorunuyor():
            self.mesaj.emit("Bu katman gizli. Önce görünür yap.")
        else:
            return k
        return None

    def tabletEvent(self, e):
        """Kalemin basıncı saklanır; olay geri çevrilince Qt aynı yerde fare olayı üretir, çizimi o yapar."""
        self.basinc = min(max(e.pressure(), 0.0), 1.0) if e.type() != QEvent.TabletRelease else 1.0
        e.ignore()

    def _damga(self, k, p, basinc=None):
        """Katmanın kendi koordinatında tek fırça izi."""
        b = self.basinc if basinc is None else basinc
        r = self.boy / 2 / k.olcek * (0.05 + 0.95 * b if self.basinc_boy else 1)
        n = math.ceil(r) + 1
        kare = QRect(math.floor(p.x()) - n, math.floor(p.y()) - n, 2 * n + 1, 2 * n + 1) & self.hedef(k).rect()
        if kare.isEmpty():
            return
        g = QRadialGradient(p, r)
        renk = QColor(self.renk if self.arac == "firca" else Qt.black)
        if self.basinc_koyu and b < 1:  # izler üst üste bindiği için tek iz daha soluktur: 5 iz birlikte basınç kadar koyu eder
            renk.setAlphaF(renk.alphaF() * (1 - (1 - b) ** 0.2))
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
                fark = QPointF() if self.klon_pers else self.klon_fark  # perspektifte once önceden kaydırıldı
                d.drawImage(QPointF(round(-x - fark.x()), round(-y - fark.y())), self.once)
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
        b0, b1 = self.son_basinc, self.basinc
        self.son_basinc = b1
        adim = max(1.0, self.boy / k.olcek * 0.1 * (0.05 + 0.95 * min(b0, b1) if self.basinc_boy else 1))
        d = p - self.son
        uz = math.hypot(d.x(), d.y())
        for i in range(1, int(uz / adim) + 1):
            self._damga(k, self.son + d * (i * adim / uz), b0 + (b1 - b0) * i * adim / uz)
        if uz >= adim:
            self.son = self.son + d * (int(uz / adim) * adim / uz)

    def _sivila(self, k, p):
        """Fareyle birlikte iter; uzun hareket, fırçadan küçük adımlara bölünür."""
        d, r = p - self.son, max(2.0, self.boy / 2 / k.olcek)
        n = math.ceil(math.hypot(d.x(), d.y()) / (r / 4))
        a = dizi(k.im)[:, :k.im.width()]
        for i in range(n):
            q = self.son + d * (i / n)
            efekt.it(a, q.x(), q.y(), d.x() / n, d.y() / n, r, self.secim_yerel)
        self.son = p

    def _isik_cizgi(self, p):
        """Aç / koyulaştır fırçası: son noktadan p'ye."""
        def olcu(b):
            return self.boy / 2 / self.tutulan.olcek * (0.05 + 0.95 * b if self.basinc_boy else 1)
        b0, b1 = self.son_basinc, self.basinc
        self.vurus.cizgi((self.son.x(), self.son.y()), (p.x(), p.y()), olcu(b0), olcu(b1), *((b0, b1) if self.basinc_koyu else ()))
        self.son, self.son_basinc = p, b1

    def _yapistir(self, katmanlar):
        """Birlikte taşınan katmanların kenarını ya da ortasını tuvale ve öteki katmanlara hizalar."""
        def cizgiler(*tasinan):
            r = QRectF()
            for x in [x for x in tasinan if not x.kirp] or tasinan:
                r = r.united(x.matris().mapRect(QRectF(0, 0, *x.boyut())))
            return {"x": (r.left(), r.center().x(), r.right()), "y": (r.top(), r.center().y(), r.bottom())}
        hedef = {"x": [0, self.w / 2, self.w], "y": [0, self.h / 2, self.h]}
        for e, v in self.ek_kilavuz.items():
            hedef[e] += v
        for x in self.katmanlar:
            if x.gorunuyor() and not x.ayar and not x.kirp and not any(x is k for k in katmanlar):
                for e, v in cizgiler(x).items():
                    hedef[e] += v
        for e, v in cizgiler(*katmanlar).items():
            fark, yer = min(((h - s, h) for h in hedef[e] for s in v), key=lambda f: abs(f[0]))
            if abs(fark) < 6 / self.olcek():
                for k in katmanlar:
                    setattr(k, e, getattr(k, e) + fark)
                self.kilavuz.append((e, yer))

    # --- fare ---

    def mousePressEvent(self, e):
        if not self.w:
            return
        pos, q = e.localPos(), self.tuvale(e.localPos())
        self.son_ekran = pos
        if e.button() == Qt.MiddleButton:
            if not self.oran:
                self.oran, self.merkez = self.sigdir_orani(), self.sigdir_merkezi()
            self.tut = "el"
            return
        if e.button() == Qt.RightButton and not self.tut:
            if e.modifiers() & Qt.ControlModifier or self.arac != "kalem" or not self._nokta_sil(pos):
                self.halka_istendi.emit(pos)
        if e.button() != Qt.LeftButton:
            return
        if self.arac == "damlalik" or (self.arac == "firca" and e.modifiers() & Qt.AltModifier):
            if 0 <= q.x() < self.w and 0 <= q.y() < self.h:
                x, y = math.floor(q.x()), math.floor(q.y())
                if any(k.stil for k in self.katmanlar):  # efekt çevre piksellere bakar
                    self.renk_alindi.emit(birlestir(self.katmanlar, self.w, self.h).pixelColor(x, y))
                else:
                    im = bos(1, 1)
                    katmanlari_ciz(im, self.katmanlar, QTransform().translate(-x, -y))
                    self.renk_alindi.emit(im.pixelColor(0, 0))
        elif self.arac == "yazi":
            self.yazi_istendi.emit(q)
        elif self.arac == "kalem":
            self.surukluyor = False
            self._kalem_bas(pos, q, bool(e.modifiers() & Qt.AltModifier))
            self.update()
        elif self.arac == "sekil":
            self.tut, self.sekil = "sekil", [q, q]
        elif self.arac == "gecis":
            self.tut, self.sekil = "gecis", [q, q]
            self.gecis_cekildi.emit("bas", q, q)
        elif self.arac in SECIMLER:
            if self.miknatis is None:
                self.kip = "ekle" if e.modifiers() & Qt.ShiftModifier else "cikar" if e.modifiers() & Qt.AltModifier else "yeni"
            if self.arac == "miknatis":
                self._miknatis_bas(q, lambda: dizi(birlestir(self.katmanlar, self.w, self.h))[:, :self.w])
            elif self.arac != "degnek":
                self.tut, self.sekil = "sec", [q]
            elif 0 <= q.x() < self.w and 0 <= q.y() < self.h:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    m = degnek(birlestir(self.katmanlar, self.w, self.h), int(q.x()), int(q.y()), self.tolerans, self.bitisik)
                finally:
                    QApplication.restoreOverrideCursor()
                self._secime_kat(m)
        elif self.arac == "tasi":
            k = next((x for x in self.birlikte if not x.ayar), None) if self.birlikte else self.katman()
            if not k or k.ayar:
                return
            if self.foto and any(x.kilit for x in self.birlikte or [k]):
                self.mesaj.emit("Katman kilitli. Kilidi açmak için Ctrl+Alt+L.")
                return
            self.birlikte_basla = [(x, x.x, x.y) for x in self.birlikte]
            self.tut = self._tutulan_yer(pos)
            self.tutulan, self.basla = k, (q, k.x, k.y, k.olcek, k.aci)
            if self.tut == "boyut" and self.foto and (self.kose_kipi or e.modifiers() & Qt.ControlModifier):
                uzak = [(x - pos).manhattanLength() for x in self.tutamaclar()[1]["boyut"]]
                self.tut, self.kose = "kose", (uzak.index(min(uzak)), k.koseler())
        elif not self._klon_kose_tut(pos):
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
                    self.klon_fark = self._klon_farki(k, p)
                self.once = QImage(k.im)
                if self.klon_pers:
                    w = k.im.width()
                    dizi(self.once)[:, :w] = klonpers.kaydir(dizi(k.im)[:, :w], self._klon_matrisi(k), self.klon_fark)
            self.tut, self.tutulan, self.son, self.son_basinc = "boya", k, p, self.basinc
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
                if k.suzgec and not self.maskeye:
                    k.ham = True
                    self.mesaj.emit("Boyarken filtreler görünmez, bırakınca geri gelir.")
                if self.arac == "isikfirca":
                    koyult = self.koyult != bool(e.modifiers() & Qt.AltModifier)
                    self.vurus = isikfirca.Vurus(dizi(k.im)[:, :k.im.width()], koyult, self.isik_yer, self.isik_guc, self.yumusak, self.secim_yerel)
                    self._isik_cizgi(p)
                elif self.arac != "sivi":
                    self._damga(k, p)
            self.update()

    def mouseMoveEvent(self, e):
        pos = self.fare = e.localPos()
        k = self.tutulan  # sürüklerken silme ya da geri alma seçili katmanı değiştirebilir
        if self.miknatis and not self.tut:
            q = self.tuvale(pos)
            self.miknatis.git((q.x(), q.y()), self.olcek())
        elif self.tut == "el":
            self._gorunus_kayiyor()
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
        elif self.tut == "gecis":
            self.sekil = [self.sekil[0], gecisarac.oturt(self.sekil[0], self.tuvale(pos), e.modifiers())]
            self.gecis_cekildi.emit("cek", *self.sekil)
        elif self.tut == "klon_kose":
            self._klon_kose_cek(self.tuvale(pos))
        elif self.tut in KALEM:
            self._kalem_surukle(k, pos, bool(e.modifiers() & Qt.AltModifier))
        elif self.tut == "sec":
            q = self.tuvale(pos)
            self.sekil = self.sekil + [q] if self.arac in ("kement", "hizli") else [self.sekil[0], q]
        elif self.tut == "boya":
            p = k.matris().inverted()[0].map(self.tuvale(pos))
            if self.kirli is not None:
                d, r = p - self.son, self.boy / k.olcek + 4
                r += abs(d.x()) + abs(d.y()) if self.arac == "sivi" else 0
                self.kirli |= QRectF(self.son, p).normalized().adjusted(-r, -r, r, r)
            if self.arac == "leke":
                self.leke.append(p)
            elif self.arac == "sivi":
                self._sivila(k, p)
            elif self.arac == "isikfirca":
                self._isik_cizgi(p)
            else:
                self._cizgi(k, p)
        elif self.tut:
            q, (q0, x, y, olcek, aci) = self.tuvale(pos), self.basla
            if self.tut == "tasi":
                tasinan = self.birlikte_basla or [(k, x, y)]
                for o, ox, oy in tasinan:
                    o.x, o.y = ox + q.x() - q0.x(), oy + q.y() - q0.y()
                self.kilavuz = []
                if not e.modifiers() & Qt.ControlModifier:
                    self._yapistir([o for o, _, _ in tasinan if not o.ayar])
            elif self.tut == "kose":
                i, n = self.kose
                k.koselere_oturt([n[j] + (q - q0 if j == i else QPointF()) for j in range(4)])
            elif self.tut == "boyut":
                ilk = math.hypot(q0.x() - x, q0.y() - y) or 1
                k.olcek = min(max(olcek * math.hypot(q.x() - x, q.y() - y) / ilk, 0.01), 100)
            else:
                fark = math.atan2(q.y() - y, q.x() - x) - math.atan2(q0.y() - y, q0.x() - x)
                k.aci = aci_oturt(aci + math.degrees(fark), e.modifiers())
        if self.tut or self.arac != "tasi":  # düğmesiz gezinirken taşıma aracında değişen bir şey yok
            self.update()

    def mouseReleaseEvent(self, e):
        tut, k, self.tut, self.tutulan, self.kilavuz = self.tut, self.tutulan, None, None, []
        if k:
            k.ham = False
        if k and not any(k is x for x in self.katmanlar):  # sürüklerken silindi ya da geri alındı
            self.leke = self.once = self.secim_yerel = self.vurus = None
        elif tut in KALEM:
            if self.oynadi:
                self.bitti.emit("kalem")
        elif tut in ("tasi", "boyut", "dondur"):
            if (k.x, k.y, k.olcek, k.aci) != self.basla[1:]:
                self.bitti.emit("tasi")
        elif tut == "kose":
            if k.koseler() != self.kose[1]:
                self.bitti.emit("tasi")
        elif tut == "sekil":
            (a, b), self.sekil = self.sekil, None
            if (b - a).manhattanLength() > 3 / self.olcek():
                self.sekil_cizildi.emit(a, b)
        elif tut == "gecis":
            (a, b), self.sekil = self.sekil, None
            self.gecis_cekildi.emit("birak", a, b)
        elif tut == "sec":
            n, d = QPolygonF(self.sekil).boundingRect(), 3 / self.olcek()
            if n.width() > d or n.height() > d or self.arac == "hizli":
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    m = self._sekil_maskesi()
                finally:
                    QApplication.restoreOverrideCursor()
                self._secime_kat(m)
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
            self.once = self.secim_yerel = self.vurus = None  # tam boy kopyalar bellekte kalmasın
            if not self.maskeye:
                k.bagli = None  # elle boyandı: fotoğraf yenilenirse emek silinirdi
            k.degisti()
            self.bitti.emit(self.arac)
        self.update()

    def _leke_uygula(self, k):
        m = np.zeros((k.im.height(), k.im.width()), np.uint8)
        _vurus(m, np.array([[p.x(), p.y()] for p in self.leke]), max(1, self.boy / 2 / k.olcek))
        if self.secim_yerel is not None:
            m[self.secim_yerel < 128] = 0
        islem.leke_sil(dizi(k.im), m)

    def leaveEvent(self, e):
        self.fare = QPointF(-1, -1)
        if self.arac != "tasi":
            self.update()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.birlesim.birak()  # görünmeyen modül bellekte ekran boyu resim tutmasın

    # --- çizim ---

    def _iz(self, c, n):
        """Bırakılınca işlenecek fırça izi."""
        c.setPen(QPen(QColor(255, 70, 70, 130), max(1, self.boy * self.olcek()), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        c.drawPolyline(n) if n.size() > 1 else c.drawPoint(n[0])

    def yan_ciz(self, c, T):
        """Tuvalin yanına, seçim çerçevesinin altına çizilecekler (Ulukayın'da karşı sayfa)."""

    def paintEvent(self, _):
        c, zemin = QPainter(self), QColor(tema.FOTO_ZEMIN if self.foto else tema.TUVAL)
        if not self.w:
            c.fillRect(self.rect(), zemin)
            return
        T, o = self.gorunus(), self.devicePixelRatioF()
        alan = T.mapRect(self.alan())
        boyanan = self.katman() if self.tut in ("boya", "gecis") else None  # küçük kopyası her harekette yeniden üretilmesin
        boy = math.ceil(self.width() * o), math.ceil(self.height() * o)
        if self.netles.isActive() and self.cizilen and self.birlesim.im and not boyanan:
            c.fillRect(self.rect(), zemin)
            c.save()
            c.setTransform(self.cizilen[0].inverted()[0] * T, True)
            c.drawImage(QPointF(0, 0), self.birlesim.im)
            c.restore()
        else:
            once, ortam = time.perf_counter(), self.birlesim.ortam
            c.drawImage(QPointF(0, 0), self.birlesim.al(self.cizilecek(), T, alan, boy, o, self.olcek() * o, zemin, self.kareli, boyanan, self.kirli, self._kayanlar()))
            if ortam is not self.birlesim.ortam:  # görünüş değişti, hepsi baştan çizildi
                self.cizilen = T, time.perf_counter() - once
        self.kirli = QRectF() if self.tut == "boya" else None
        self.yan_ciz(c, T)
        c.setRenderHint(QPainter.Antialiasing)
        if self.secim is not None:
            self._karincalar(c, self._secim_cizgisi(T))
        if self.sekil and self.arac == "sekil":
            c.save()
            c.setTransform(T, True)
            sekil_katmani("", self.sekil_tur, *self.sekil, self.kalinlik, self.dolu, self.renk).ciz(c)
            c.restore()
        elif self.sekil and self.arac == "gecis":
            gecisarac.ciz(c, T.map(self.sekil[0]), T.map(self.sekil[1]), *self.gecis_renkleri())
        elif self.sekil and self.arac == "hizli":
            self._iz(c, T.map(QPolygonF(self.sekil)))
        elif self.sekil:
            yol = QPainterPath()
            if self.arac == "kement":
                yol.addPolygon(T.map(QPolygonF(self.sekil)))
            else:
                r = QRectF(T.map(self.sekil[0]), T.map(self.sekil[-1])).normalized()
                yol.addRect(r) if self.arac == "dikdortgen" else yol.addEllipse(r)
            self._karincalar(c, yol)
        self._miknatis_ciz(c, T, VURGU)
        self._klon_izgara_ciz(c, T, VURGU)
        self._kalem_ciz(c, T)
        c.setPen(QPen(QColor("#ff4fa3"), 1))
        for e, v in self.kilavuz:
            q = T.map(QPointF(v, v))
            c.drawLine(QPointF(q.x(), alan.top()), QPointF(q.x(), alan.bottom())) if e == "x" else c.drawLine(
                QPointF(alan.left(), q.y()), QPointF(alan.right(), q.y()))
        kose, t = self.tutamaclar()
        if kose:
            for renk, kalin in (("#ffffff", 3), (VURGU, 1.3)):  # beyaz kenar: çerçeve turuncu şekilde de görünsün
                c.setPen(QPen(QColor(renk), kalin))
                c.drawPolygon(QPolygonF(kose))
        if t:
            tepe = t["dondur"][0]
            kok = min(((a + b) / 2 for a, b in zip(kose, [*kose[1:], kose[0]])), key=lambda q: (q - tepe).manhattanLength())
            for renk, kalin in (("#ffffff", 3), (VURGU, 1.3)):  # halkayı çerçeveye bağlayan sap
                c.setPen(QPen(QColor(renk), kalin))
                c.drawLine(kok, tepe)
            c.setPen(QPen(QColor("#ffffff"), 4))
            c.drawEllipse(t["dondur"][0], 5, 5)
            c.setPen(QPen(VURGU, 1.6))
            c.setBrush(Qt.white)
            for q in t["boyut"]:
                c.drawEllipse(q, 5, 5) if self.kose_kipi else c.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
            c.drawEllipse(t["dondur"][0], 5, 5)
            c.setBrush(Qt.NoBrush)
            if self.tut == "dondur" and self.tutulan:
                self._aci_yaz(c, self.tutulan.aci)
        k = self.katman()
        if self.leke and k:
            self._iz(c, (k.matris() * T).map(QPolygonF(self.leke)))
        if self.arac in ("firca", "silgi", "leke", "klon", "sivi", "isikfirca", "hizli") and self.fare.x() >= 0:
            r = self.boy / 2 * self.olcek()
            for renk, ek in (("#000000", 1), ("#ffffff", 0)):
                c.setPen(QPen(QColor(renk), 1.2))
                c.drawEllipse(self.fare, r + ek, r + ek)
        if self.arac == "klon" and k and self.klon_kaynak is not None:
            q = self.klon_kaynak
            if self.klon_fark is not None and self.fare.x() >= 0:
                q = self._klon_yeri(k, k.matris().inverted()[0].map(self.tuvale(self.fare)))
            q = (k.matris() * T).map(q)
            c.setPen(QPen(VURGU, 1.6))
            c.drawLine(q - QPointF(8, 0), q + QPointF(8, 0))
            c.drawLine(q - QPointF(0, 8), q + QPointF(0, 8))


def _dugmeler(p):
    k = QDialogButtonBox()
    k.addButton("Tamam", QDialogButtonBox.AcceptRole)
    k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
    k.accepted.connect(p.accept)
    k.rejected.connect(p.reject)
    return k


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
        self.kavis = QSpinBox()
        self.kavis.setRange(-100, 100)
        self.kavis.setValue(y.get("kavis", 0))
        self.kavis.setEnabled(not y.get("yol"))
        self.kavis.setToolTip("Yazı bir yola oturuyor; önce yoldan ayır" if y.get("yol") else "0: düz · artı: yukarı kavis · eksi: aşağı kavis · 100: çembere yakın")
        self.harf = QSpinBox()
        self.harf.setRange(-20, 200)
        self.harf.setValue(y.get("harf", 0))
        self.harf.setToolTip("Harflerin arasına eklenen boşluk, yazı boyunun yüzdesi · eksi: sıkıştırır")
        self.golge = QCheckBox("Gölge")
        self.golge.setChecked(bool(y.get("golge")))
        f = QFormLayout(self)
        f.addRow("Metin", self.metin)
        s = QHBoxLayout()
        s.addWidget(self.font_, 1)
        if ebeveyn.VERI:
            b = QPushButton("Yazı tipi ekle...")
            b.setToolTip("İndirdiğin .ttf ya da .otf dosyasını Windows'a kurmadan Tayf'ta kullan")
            b.clicked.connect(self._yazi_tipi_ekle)
            s.addWidget(b)
        f.addRow("Yazı tipi", s)
        f.addRow("Boyut (px)", self.boy)
        f.addRow("Kavis (-100, 100)", self.kavis)
        f.addRow("Harf aralığı (%)", self.harf)
        s = QHBoxLayout()
        for o in (self.kalin, self.italik, self.renk_dugme):
            s.addWidget(o)
        f.addRow(s)
        s = QHBoxLayout()
        for o in (self.kenar, self._renk_dugmesi("Çizgi rengi", "kenar_renk", "Kenar çizgisinin rengi"), self.golge):
            s.addWidget(o)
        f.addRow("Kenar çizgisi (px)", s)
        f.addRow(_dugmeler(self))
        self.metin.selectAll()

    def _yazi_tipi_ekle(self):
        aile = None
        for yol in QFileDialog.getOpenFileNames(self, "Yazı tipi ekle", "", "Yazı tipi (*.ttf *.otf)")[0]:
            try:
                aile = tema.yazi_tipi_ekle(yol, self.parent().VERI)
            except (OSError, ValueError) as h:
                QMessageBox.warning(self, "Yazı tipi eklenemedi", str(h))
        if aile:
            _kavis_yolu.cache_clear()
            _yol_yazisi.cache_clear()  # eksik yazı tipiyle çizilmiş kavisli ve yola oturan yazılar yenilensin
            self.font_.setCurrentFont(QFont(aile))

    def _renk_dugmesi(self, ad, alan, baslik):
        b = QPushButton(tema.renk_simgesi(getattr(self, alan)), f" {ad}")

        def sec():
            r = QColorDialog.getColor(QColor(getattr(self, alan)), self, baslik)
            if r.isValid():
                setattr(self, alan, r.name())
                b.setIcon(tema.renk_simgesi(r.name()))
        b.clicked.connect(sec)
        return b

    def deger(self):
        return {"metin": self.metin.toPlainText().strip(), "font": self.font_.currentFont().family(), "boy": self.boy.value(),
                "renk": self.renk, "kalin": self.kalin.isChecked(), "italik": self.italik.isChecked(),
                "kenar": self.kenar.value(), "kenar_renk": self.kenar_renk, "golge": self.golge.isChecked(),
                "kavis": self.kavis.value(), "harf": self.harf.value()}


class SecimPenceresi(QDialog):
    """Seçimi yumuşatır, genişletir ya da daraltır; tuvaldeki çizgi canlı güncellenir."""

    def __init__(self, ebeveyn, s):
        super().__init__(ebeveyn)
        self.setWindowTitle("Kenarını yumuşat, büyüt, küçült")
        self.setFixedWidth(360)
        self.s, self.once = s, s.secim
        self.genis = Kaydirici("Büyüt (+) küçült (-)", -200, 200, 1, 0, arac=True)
        self.genis.ad.setFixedWidth(140)
        self.yumusak = Kaydirici("Yumuşat", 0, 200, 1, 0, arac=True)
        self.yumusak.ad.setFixedWidth(140)
        self.bekle = QTimer(self, singleShot=True, interval=120, timeout=self.uygula)
        f = QVBoxLayout(self)
        for k in (self.genis, self.yumusak):
            k.degisti.connect(lambda _: self.bekle.start())
            f.addWidget(k)
        f.addWidget(_dugmeler(self))

    def uygula(self):
        self.bekle.stop()
        m, r = secim_genislet(self.once, int(self.genis.deger())), self.yumusak.deger()
        self.s.sec(cv2.GaussianBlur(m, (0, 0), r / 2) if r else m)


# ---------- pencere ----------

class YuzeyPenceresi(QDialog):
    """Tasarımı alttaki kumaşın ya da kâğıdın kırışığına ve gölgesine uydurur; tuvalde canlı görünür."""

    def __init__(self, ebeveyn, yuzey, dene):
        super().__init__(ebeveyn)
        self.setWindowTitle("Kumaşa ya da kâğıda uydur")
        self.setFixedWidth(360)
        self.yuzey, self.dene = yuzey, dene
        self.kirisik, self.golge = (Kaydirici(ad, 0, 100, 1, v, arac=True) for ad, v in (("Kırışık", 50), ("Gölge ve ışık", 70)))
        self.bekle = QTimer(self, singleShot=True, interval=60, timeout=self.uygula)
        f = QVBoxLayout(self)
        for k in (self.kirisik, self.golge):
            k.degisti.connect(lambda _: self.bekle.start())
            f.addWidget(k)
        f.addWidget(QLabel("Katmanın aslı gizlenir, silinmez.", objectName="ipucu"))
        f.addWidget(_dugmeler(self))
        self.uygula()

    def uygula(self):
        self.bekle.stop()
        a = self.yuzey.uydur(self.kirisik.deger(), self.golge.deger())
        self.dene(QImage(a.tobytes(), a.shape[1], a.shape[0], a.shape[1] * 4, BICIM).copy())

    def accept(self):
        if self.bekle.isActive():
            self.uygula()
        super().accept()


class Studyo(ulgenpanel.SadeUlgen, gecisarac.Gecisli, klasor.Klasorlu, AnaPencere):
    AD, BOLUM, RENK_ADI, CIZIM = "Ülgen", 1, "Fırça rengi", False
    BOS_LISTE = "Henüz katman yok."
    SERIT = CIZIM_ARACLARI  # vektör modüllerinin araç şeridi
    ACMA = ("Fotoğraf aç", "ac")  # boş ekrandaki ikinci düğme
    bolume_git = pyqtSignal(int)
    resim_gonderildi = pyqtSignal(str, QImage, str)  # GONDER'deki hedef, işin tek resmi, adı
    GONDER = (("Ayzıt'a, yeni fotoğraf olarak", "foto", "ac"), ("Umay'daki tasarıma", "tasarim", "tasarim"),
              ("Ulukayın'daki sayfaya", "sayfa", "sayfa"), ("Tulpar'daki çizime", "cizim", "kalem"),
              ("Akana'daki tahtaya", "tahta", "tahta"), ("Mergen'e, piksel çizim olarak", "piksel", "pikseller"),
              ("Bitig'deki PDF'e, yeni sayfa olarak", "pdf", "metin_duzenle"))
    UZANTI, TUR, SAHNE = ".fdk", "Katman projesi (*.fdk)", Sahne
    EK_UZANTI = (".psd", ".psb")  # resim açma penceresinde fotoğrafların yanında görünen, modülün kendi açtığı türler
    kurtarma = None  # çökmeye karşı ara kaydın yeri; uygulama açılırken verir
    uygulamayi_kapat = None  # pencere kapatılınca bütün Tayf'ı kapatan işlev; Fotoğraf penceresi verir
    simgeler = {}  # listedeki küçük resimler; değişmeyen katmanınki yeniden çizilmez. Yerinde değiştirilmez

    def __init__(self):
        super().__init__()
        self.kurtar_isci = self.kurtarilan = None
        self.e_gonderler = {}
        if self.kurtarma:
            self.kurtarma_kur()
        self.setWindowTitle(self.AD)
        self.resize(1280, 820)
        self.setAcceptDrops(True)
        self.kaynak = self.proje = None     # orijinal fotoğrafın ve .fdk projesinin yolu
        self.gecmis, self.sira, self.kayitli = [], 0, 0
        self.leke_sayisi = 0
        self.s = self.SAHNE()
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
        for o in self.panel.findChildren((QComboBox, QAbstractSpinBox)):
            o.installEventFilter(self)
        self._menu_kur()
        if not self.CIZIM:
            self._klasor_kur()
        self.bos = self._bos_ekran(self.s, "Ne üstünde çalışacaksın?", "Dosyayı buraya da sürükleyebilirsin.", (("Yeni", "yeni", self.yeni_tuval), (*self.ACMA, self.fotograf_ac)))
        self._arac("tasi")
        self._yenile()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Wheel and isinstance(o, (QComboBox, QAbstractSpinBox)):
            e.ignore()  # panel kaydırılırken değer yanlışlıkla değişmesin
            return True
        if not self.CIZIM and o is self.liste.viewport() and self._liste_olayi(e):
            return True
        if o is self.panel and e.type() == QEvent.Resize:
            self.katman_kart.setMaximumHeight(max(190, round(o.height() * 0.3) + 80))  # üstteki ayarlar değişince yeri zıplamaz
        return super().eventFilter(o, e)

    def _panel_kur(self):
        kap = QWidget()
        d = QVBoxLayout(kap)
        d.setContentsMargins(8, 8, 8, 8)
        d.setSpacing(8)
        self.ozellikler = kap
        # Seçili katmanın simgeli başlığı, altında kart kart ayarları.
        self.secili_panel, self.secili_simge, self.secili_ad = QWidget(), SimgeEtiketi(), QLabel(objectName="altbaslik")
        self.secili_ad.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # uzun ad paneli genişletmesin
        b, s, self.secili_ic = QVBoxLayout(self.secili_panel), QHBoxLayout(), QVBoxLayout()
        b.setContentsMargins(0, 0, 0, 0)
        b.setSpacing(8)
        s.setContentsMargins(4, 0, 4, 0)
        s.setSpacing(8)
        s.addWidget(self.secili_simge)
        s.addWidget(self.secili_ad, 1)
        b.addLayout(s)
        self.secili_ic.setSpacing(8)
        b.addLayout(self.secili_ic)
        d.addWidget(self.secili_panel)
        dis = d
        self.boy = Kaydirici("Boyut", 2, 600, 1, 60, arac=True, birim=" px")
        self.boy.degisti.connect(lambda v: self._firca(boy=v))
        self.yumusak = Kaydirici("Yumuşaklık", 0, 100, 1, 50, arac=True, birim="%")
        self.yumusak.degisti.connect(lambda v: self._firca(yumusak=v / 100))
        self.renk = QPushButton(self.RENK_ADI)
        self.renk.clicked.connect(self._renk_sec)
        self.tolerans = Kaydirici("Tolerans", 0, 150, 1, 32, arac=True)
        self.tolerans.degisti.connect(lambda v: setattr(self.s, "tolerans", int(v)))
        self.bitisik = QCheckBox("Bitişik")
        self.bitisik.setToolTip("Yalnızca bitişik alanı seç. Kapalıyken resimdeki bütün benzer renkler seçilir.")
        self.bitisik.setChecked(True)
        self.bitisik.toggled.connect(lambda v: setattr(self.s, "bitisik", v))
        self.sekil_tur = QComboBox()
        for ad, tur in SEKILLER.items():
            self.sekil_tur.addItem(ad, tur)
        self.sekil_tur.setAccessibleName("Şekil türü")
        self.sekil_tur.currentIndexChanged.connect(self._sekil_ayar)
        self.kalinlik = Kaydirici("Kalınlık", 1, 200, 1, 6, arac=True, birim=" px")
        self.kalinlik.degisti.connect(self._sekil_ayar)
        self.dolu = QCheckBox("İçini doldur")
        self.dolu.toggled.connect(self._sekil_ayar)
        d = self.secili_ic
        self._renk_yaz(QColor("#ffffff"))
        self.vektor_panel = QWidget()
        v = QVBoxLayout(self.vektor_panel)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        kartlar, v = v, kart(v, "Görünüm")
        self.vektor_renk = {}
        for alan, ad in (("dolgu", "Dolgu"), ("cizgi", "Kenar")):
            kutu_, b = QCheckBox(dil.c(ad, "sekil")), QPushButton(" Renk")
            kutu_.clicked.connect(lambda ac, a=alan: self._vektor_yaz(**{a: self.s.renk.name() if ac else None}))
            b.setAccessibleName(f"{ad} rengi")
            b.clicked.connect(lambda _, a=alan, t=f"{ad} rengi": self._vektor_renk(a, t))
            self.vektor_renk[alan] = kutu_, b
            s = QHBoxLayout()
            s.addWidget(kutu_, 1)
            s.addWidget(b, 1)
            v.addLayout(s)
        self.gecis_ac, self.gecis_renk = QCheckBox("Renk geçişi"), QPushButton(" Renk")
        self.gecis_ac.setToolTip("Dolgu renginden ikinci bir renge yumuşak geçiş")
        self.gecis_ac.clicked.connect(lambda ac: self._vektor_yaz(gecis={"renk": "#ffffff", "aci": 90, "daire": False} if ac else None))
        self.gecis_renk.setAccessibleName("Geçişin ikinci rengi")
        self.gecis_renk.clicked.connect(self._gecis_renk)
        s = QHBoxLayout()
        self.gecis_daire = QCheckBox("Daire")
        self.gecis_daire.setToolTip("Geçiş şeklin ortasından dışa doğru yayılır")
        s.addWidget(self.gecis_ac, 1)
        s.addWidget(self.gecis_daire)
        s.addWidget(self.gecis_renk)
        v.addLayout(s)
        self.gecis_daire.clicked.connect(lambda ac: self._gecis_yaz(daire=ac))
        self.gecis_aci = Kaydirici("Geçiş açısı", 0, 359, 1, 90, arac=True, birim="°")
        self.gecis_aci.degisti.connect(lambda x: self._gecis_yaz(aci=x))
        v.addWidget(self.gecis_aci)
        self.vektor_kalin = Kaydirici("Kenar kalınlığı", 1, 200, 1, 6, arac=True, birim=" px")
        self.vektor_kalin.degisti.connect(lambda x: self._vektor_yaz(kalinlik=x))
        v.addWidget(self.vektor_kalin)
        self.profil = QComboBox()
        for ad in ("Düzgün kalınlık", *egri.PROFILLER, "Kaligrafi ucu"):
            self.profil.addItem(ad)
        self.profil.setAccessibleName("Çizginin kalınlık değişimi")
        self.profil.activated.connect(lambda _: self._profil_yaz(self.profil.currentText()))
        v.addWidget(self.profil)
        self.yassi = Kaydirici("Ucun açısı", 0, 179, 1, 45, arac=True, birim="°")
        self.yassi.degisti.connect(lambda x: self._vektor_yaz(yassi=x))
        v.addWidget(self.yassi)
        self.kesik, self.uclar = QComboBox(), (QComboBox(), QComboBox())
        for ad, deger in (("Düz çizgi", None), ("Kesikli", "kesik"), ("Noktalı", "nokta")):
            self.kesik.addItem(ad, deger)
        self.kesik.setAccessibleName("Çizgi türü")
        self.kesik.activated.connect(lambda _: self._vektor_yaz(kesik=self.kesik.currentData()))
        for o, bas in zip(self.uclar, ("Baş", "Son")):
            for deger, ad in UCLAR.items():
                o.addItem(f"{bas}: {ad.lower()}", deger)
            o.setAccessibleName(f"Çizginin {'başı' if bas == 'Baş' else 'sonu'}")
            o.activated.connect(lambda _: self._vektor_yaz(uc=[x.currentData() for x in self.uclar]))
        v.addWidget(self.kesik)
        s = QHBoxLayout()
        s.setSpacing(4)
        for o in self.uclar:
            s.addWidget(o, 1)
        v.addLayout(s)
        s = QHBoxLayout()
        s.setSpacing(4)
        self.islem_d = []
        for (ad, f, ipucu), simge in zip(SEKIL_ISLEM, ISLEM_SIMGE):
            b = QPushButton(tema.simge(simge), f" {ad}")
            b.setStyleSheet("padding: 5px 4px")
            b.setToolTip(ipucu)
            b.clicked.connect(lambda _, f=f: self.sekil_islem(f))
            s.addWidget(b)
            self.islem_d.append(b)
        self.geri_ayir_d = QPushButton("Şekilleri geri ayır")
        self.geri_ayir_d.setToolTip("Tek şekil yapılmadan önceki şekilleri kendi renkleriyle geri getirir")
        self.geri_ayir_d.clicked.connect(lambda: self.sekil_ayir())
        if self.CIZIM:
            v = kart(kartlar, "Alttaki şekille")
            self.islem_kart = v.parentWidget()
            v.addLayout(s)
            v.addWidget(self.geri_ayir_d)
        d.addWidget(self.vektor_panel)
        self._yazi_gor_kur(d)
        self.ayar_ic, self.ayar_kurulu, self.ayar_bolum = QVBoxLayout(), None, {"denge": 1}  # ayar_bolum: türü -> açık olan bölümü (kanal, ton)
        self.ayar_ic.setSpacing(5)
        v = kart(d, "Ayar")
        v.addLayout(self.ayar_ic)
        self.ayar_panel = v.parentWidget()
        self.karisim = QComboBox() if self.CIZIM else karisim.Secici()
        if self.CIZIM:
            self.karisim.addItems(KARISIM)
        else:
            self._karisim_dene_kur()
        self.karisim.setToolTip("Karışım: katmanın alttakilerle nasıl birleşeceği")
        self.karisim.setAccessibleName("Karışım")
        self.karisim.activated[str].connect(self._karisim_yaz)
        self.opaklik = Kaydirici("Opaklık", 0, 100, 1, 100, arac=True, birim="%")
        self.opaklik.degisti.connect(self._opaklik_yaz)
        self.liste = QListWidget(objectName="maskeler")
        self.liste_bos = QLabel(self.BOS_LISTE, objectName="ipucu", alignment=Qt.AlignCenter)
        QVBoxLayout(self.liste.viewport()).addWidget(self.liste_bos)
        self.liste.setIconSize(QSize(88, 24))  # kırpma oku, resim ve maskesi yan yana sığar
        self.liste.currentRowChanged.connect(self._secildi)
        self.liste.itemChanged.connect(self._oge_degisti)
        self.liste.setToolTip("Göz: göster / gizle · Çift tık: adını değiştir")
        self.maske_ekle_d = IsDugmesi("maske", "Bir yerini gizle", "Silgiyle gizle, fırçayla geri getir (maske)")
        self.maske_boya = IsDugmesi("firca", "Maskeyi boya", "Silgi gizler, fırça geri getirir", checkable=True)
        self.maske_sil_d = IsDugmesi("sil", "Maskeyi sil", "Gizlediğin yerler geri gelir")
        self.maske_ekle_d.setToolTip("Katmanın bir kısmını silmeden gizler. Seçim varsa yalnızca seçili yer görünür kalır.")
        self.maske_boya.setToolTip("Açıkken silgi gizler, fırça geri getirir")
        self.maske_ekle_d.clicked.connect(lambda: self.maske_ekle())
        self.maske_boya.clicked.connect(self._maskeyi_boya)
        self.maske_sil_d.clicked.connect(lambda: self.maske_sil())
        self.arka_sil_d = IsDugmesi("konu", "Arka planı sil", "Kişi ya da nesne kalır, gerisi gizlenir")
        self.arka_sil_d.setToolTip("Konuyu kendisi bulur, gerisini maskeyle gizler. Pikseller silinmez; maskeyi boyayarak düzeltebilirsin.")
        self.arka_sil_d.clicked.connect(lambda: self.arka_plan_sil())
        self.ayar_ekle_d, self.efekt_d = QPushButton(tema.simge("ayarlar"), " Ayar katmanı"), IsDugmesi("degnek", "Efekt ekle", "Gölge, dış çizgi, parıltı, desen...")
        self.ayar_ekle_d.setToolTip("Altındaki bütün katmanların rengini değiştirir; istediğin an düzeltir ya da silersin")
        self.efekt_d.setToolTip("Seçili katmana gölge, dış çizgi, parıltı, kabartma, saten, renk geçişi ya da desen ekler")
        m = QMenu(self)
        for tur, (ad, _) in efekt.AYARLAR.items():
            ulgenpanel.ipucu_ver(m.addAction(ad, lambda t=tur: self.ayar_ekle(t)), ad, ulgenpanel.AYAR_NE[tur])
        m.setToolTipsVisible(True)
        tema.menu_tak(self.ayar_ekle_d, m)
        self.efekt_d.clicked.connect(lambda: self.efektler())
        if self.CIZIM:  # Ülgen'in düğmeleri burada kullanılmaz
            self.gizli_dugmeler = QWidget(self)
            self.gizli_dugmeler.hide()
            for o in (self.maske_ekle_d, self.maske_boya, self.maske_sil_d, self.arka_sil_d, self.efekt_d):
                o.setParent(self.gizli_dugmeler)
            d = kart(d, "Karışım")
            self.karisim_satir = QWidget(objectName="bosluk")
            s = QHBoxLayout(self.karisim_satir)
            s.setContentsMargins(0, 0, 0, 0)
            s.setSpacing(4)
            o = QLabel("Kip", objectName="ad")
            o.setFixedWidth(108)  # kaydırıcıların adlarıyla aynı hizada
            s.addWidget(o)
            s.addWidget(self.karisim, 1)
            for o in (self.karisim_satir, self.opaklik):
                d.addWidget(o)
        else:
            self._is_paneli(d)
        d = dis
        self.ayar_ekle_d.setMinimumWidth(136)
        d.addStretch(1)
        self.panel = QWidget()  # ayarlar üstte kayar, katmanlar altta hep görünür
        dis = QVBoxLayout(self.panel)
        dis.setContentsMargins(0, 0, 0, 0)
        dis.setSpacing(0)
        alt = QVBoxLayout()
        alt.setContentsMargins(8, 0, 8, 8)
        d = kart(alt, "Katmanlar", self.ayar_ekle_d)
        self.katman_kart = d.parentWidget()
        self.ayar_ekle_d.setHidden(self.CIZIM)  # düzene girdikten sonra: önce gösterilse ayrı pencere olarak açılırdı
        d.addWidget(self.liste, 1)
        s = QHBoxLayout()
        s.setSpacing(4)
        for ad, ipucu, islev in (
                ("yeni", "Yeni boş katman", self.yeni_katman), ("kopyala", "Katmanı çoğalt", self.cogalt),
                ("yukari", "Bir üste taşı", lambda: self.sirala(1)), ("asagi", "Bir alta taşı", lambda: self.sirala(-1)),
                ("sil", "Katmanı sil", self.sil)):
            if ad == "yeni" and self.CIZIM:
                continue
            b = QPushButton(tema.simge(ad), "")
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            b.clicked.connect(lambda _, f=islev: f())
            s.addWidget(b)
            if ad == "yeni":
                b = QPushButton(tema.simge("klasor"), "")
                b.setToolTip("Seçili katmanları klasöre koy (Ctrl+G). Birden çok katmanı Ctrl ya da Shift ile seç.")
                b.setAccessibleName("Klasöre koy")
                b.clicked.connect(lambda: self.klasore_koy())
                s.addWidget(b)
        d.addLayout(s)
        dok = QDockWidget("Katmanlar", self)
        dok.setTitleBarWidget(QWidget())
        self.liste.setMinimumHeight(110)
        alan = QScrollArea(widgetResizable=True)  # alçak ekranda pencere taşmasın, panel kaysın
        alan.setFrameShape(QScrollArea.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        alan.setMinimumWidth(300)
        alan.setMaximumWidth(440)
        alan.setWidget(kap)
        alan.setMinimumHeight(120)
        dis.addWidget(alan, 1000)
        dis.addLayout(alt, 700)
        self.panel.installEventFilter(self)
        self.panel_alan = alan
        dok.setWidget(self.panel)
        self.addDockWidget(Qt.RightDockWidgetArea, dok)
        self.resizeDocks([dok], [310], Qt.Horizontal)

    def _yazi_gor_kur(self, d):
        """Seçili yazının görünüşü: hazır efekt (renk geçişi, gölge, neon...), dış çizgi ve düz gölge."""
        f = kart(d, "Yazı görünüşü")
        self.yazi_gor_panel = f.parentWidget()
        self.efekt_tur = QComboBox()
        self.efekt_tur.setAccessibleName("Yazı efekti")
        self.efekt_tur.addItem("Efekt yok", None)
        for tur, (ad, *_) in yaziefekt.TURLER.items():
            self.efekt_tur.addItem("Renk geçişi" if tur == "gecis" else ad, tur)
        self.efekt_tur.activated.connect(lambda _: self.efekt_sec(self.efekt_tur.currentData()))
        f.addWidget(self.efekt_tur)
        self.efekt_panel, self.efekt_kurulu, self.efekt_kutu = QWidget(objectName="bosluk"), None, {}
        QVBoxLayout(self.efekt_panel).setContentsMargins(0, 0, 0, 0)
        f.addWidget(self.efekt_panel)
        self.yazi_kenar = Kaydirici("Dış çizgi", 0, 200, 1, 0, arac=True, birim=" px")
        self.yazi_kenar.degisti.connect(lambda v: self._yazi_gor_yaz(lambda y: {"kenar": round(v)}))
        self.yazi_kenar_renk, self.yazi_golge = QPushButton(" Çizgi rengi"), QCheckBox("Gölge")
        self.yazi_kenar_renk.clicked.connect(self._yazi_kenar_rengi)
        self.yazi_golge.clicked.connect(lambda ac: self._yazi_gor_yaz(lambda y: {"golge": ac}))
        self.yazi_golge.setToolTip("Hafif, siyah gölge. Rengi ve uzaklığı ayarlanan gölge için efektlerden Gölge'yi seç.")
        cevir = self.sekle_cevir_d = QPushButton(tema.simge("sekil"), " Şekle çevir")
        cevir.setToolTip("Harfler noktalarıyla düzenlenen şekle döner; metni artık değiştirilemez")
        cevir.clicked.connect(lambda: self.yaziyi_cevir())
        for o in (self.yazi_kenar, self.yazi_kenar_renk, self.yazi_golge, cevir):
            f.addWidget(o)

    def _menu_kur(self):
        E, cubuk = self._eylem, self.menuBar()
        m = cubuk.addMenu("&Dosya")
        E(m, "Yeni tuval...", self.yeni_tuval, "Ctrl+N", foto=False)
        E(m, "Şablondan yeni...", self.sablondan, "Ctrl+Alt+N", foto=False)
        ac = E(m, "Fotoğraf aç...", self.fotograf_ac, "Ctrl+O", foto=False)
        E(m, "Proje aç...", self.proje_ac, "Ctrl+Shift+O", foto=False)
        if self.BOLUM == 2:
            E(m, "SVG aç...", self.svg_sor, foto=False)
        m.addSeparator()
        resim = E(m, "Resmi katman olarak ekle...", self.resim_ekle, "Ctrl+Shift+P")
        if self.BOLUM == 2:
            E(m, "SVG'yi çizime ekle...", lambda: self.svg_sor(True))
        m.addSeparator()
        kaydet = E(m, "Projeyi kaydet" if self.CIZIM else "Kaydet", self.proje_kaydet, "Ctrl+S")
        y = m if self.CIZIM else m.addMenu("Farklı kaydet")
        E(y, "Projeyi farklı kaydet...", lambda: self.proje_kaydet(True), "Ctrl+Shift+S")
        E(y, "Şablon olarak kaydet...", self.sablon_kaydet)
        if not self.CIZIM:
            m.addSeparator()
        aktar = E(m, "Dışa aktar...", self.disa_aktar, "Ctrl+E")
        E(m, "Yazdır...", self.yazdir, "Ctrl+P").setIcon(tema.simge("yazici"))
        if not self.CIZIM:
            E(m, "Ürünün üstünde göster...", self.mockup, foto=False).setIcon(tema.simge("mockup"))
        if self.BOLUM == 2:
            self.e_svg = E(m, "SVG olarak kaydet...", self.svg_kaydet, "Ctrl+Shift+E")
        g = self._gonder_menusu(m)
        if self.BOLUM == 2:
            self.e_gonder = E(g, "Şekil ve yazılar Ülgen'e", self.gonder, "Ctrl+L")
            E(g, "Şekil ve yazılar Ulukayın'daki sayfaya", lambda: self.gonder(True)).setIcon(tema.simge("sayfa"))
            self.e_gonder.setIcon(tema.simge("katmanlar"))
        for ad, hedef, r in self.GONDER:
            self.e_gonderler[hedef] = E(g, ad, lambda h=hedef: self._resim_gonder(h))
            self.e_gonderler[hedef].setIcon(tema.simge(r))
        if not self.CIZIM:
            m.addSeparator()
        dosya_m, ayar_yeri = m, m.addSeparator()
        E(m, "Kapat ve ana menüye dön", self.belgeyi_kapat, "Ctrl+W", foto=False)
        E(m, "Çıkış", self.close, "Ctrl+Q", foto=False)
        m = cubuk.addMenu("Dü&zen")
        self.e_geri = E(m, "Geri al", lambda: self.git(-1), "Ctrl+Z")
        self.e_ileri = E(m, "İleri al", lambda: self.git(1), "Ctrl+Y")
        m = cubuk.addMenu("&Katman")
        self.maske_eylem, self.secim_eylem = [], []
        if self.CIZIM:
            E(m, "Katmanı çoğalt", self.cogalt, "Ctrl+J")
            E(m, "Katmanı sil", self.sil, "Delete")
            m.addSeparator()
            E(m, "Bir üste taşı", lambda: self.sirala(1), "Ctrl+]")
            E(m, "Bir alta taşı", lambda: self.sirala(-1), "Ctrl+[")
            m.addSeparator()
            y = m.addMenu("Alttaki şekille")
            for (ad, f, _), simge in zip(SEKIL_ISLEM, ISLEM_SIMGE):
                E(y, ad, lambda f=f: self.sekil_islem(f)).setIcon(tema.simge(simge))
            E(y, "Şekilleri geri ayır", self.sekil_ayir)
            m.addSeparator()
            for ad, f in (("Yazıyı düzenle...", lambda: self._yazi_duzenle(self.s.katman())), ("Yazıyı şekle çevir", self.yaziyi_cevir), ("Yatay çevir", lambda: self.ayna(True)),
                          ("Dikey çevir", lambda: self.ayna(False)), ("Konum ve boyutu sıfırla", self.konum_sifirla)):
                E(m, ad, f)
        else:
            self._katman_menusu(m)
            self._secim_menusu(cubuk.addMenu("&Seçim"))
        m = self.arac_menu = cubuk.addMenu("&Araçlar")
        araclar, g = m if self.CIZIM else m.addMenu("Araç seç"), QActionGroup(self)
        self.arac_cubugu = QToolBar("Araçlar")
        self.arac_cubugu.setObjectName("ray")
        self.arac_cubugu.setMovable(False)
        self.arac_cubugu.setIconSize(QSize(20, 20))
        self.arac_cubugu.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.LeftToolBarArea, self.arac_cubugu)
        self.e_arac, self.arac_grubu = {}, {}
        for k, ad, tus in (x for x in ARACLAR if (x[0] in self.SERIT if self.CIZIM else x[0] not in ("kalem", "vfirca"))):
            e = E(araclar, ad, lambda _, k=k: self._arac(k), tus, True, grup=g)
            e.setToolTip(f"{ad} ({tus})\n{IPUCU[k]}")
            e.setIcon(tema.simge(k))
            self.e_arac[k] = e
            uye = next((u for u in ARAC_GRUBU if k in u), None)
            if not uye:
                self.arac_cubugu.addAction(e)
                continue
            if uye[0] not in self.arac_grubu:
                b = QToolButton(popupMode=QToolButton.InstantPopup)
                b.setProperty("aile", True)
                tema.menu_tak(b, YerliMenu(b, "sag"))
                b.setDefaultAction(e)
                self.arac_cubugu.addWidget(b)
                self.arac_grubu.update(dict.fromkeys(uye, b))
            self.arac_grubu[k].menu().addAction(e)
        m.addSeparator()
        if not self.CIZIM:
            E(m, "Fırçayı büyüt", lambda: self._firca(boy=min(600, self.s.boy * 1.2 + 1)), "+")
            E(m, "Fırçayı küçült", lambda: self._firca(boy=max(2, self.s.boy / 1.2 - 1)), "-")
            y = m.addMenu("Çizim tableti")
            for ad, alan in (("Basınç kalınlığı değiştirsin", "basinc_boy"), ("Basınç koyuluğu değiştirsin", "basinc_koyu")):
                E(y, ad, lambda v, a=alan: setattr(self.s, a, v), secmeli=True, foto=False).setChecked(getattr(self.s, alan))
        m = gorunum = cubuk.addMenu("&Görünüm")
        onizle = E(m, "Önizle", self.onizle, "F5")
        sigdir = E(m, "Ekrana sığdır", lambda: self.s.yakinlas(None), "Ctrl+0")
        E(m, "Gerçek boyut (%100)", lambda: self.s.yakinlas(1 / self.devicePixelRatioF()), "Ctrl+1")
        m = cubuk.addMenu("&Yardım")
        E(m, "Çizim eğitimi" if self.CIZIM else "Katman eğitimi", self.egitim, "F1", foto=False)
        E(m, "Yenilikler turu", self.yenilikler, foto=False)
        if not self.CIZIM:
            self.ortak_yer, self.ESKI_ADLAR = ((dosya_m, ayar_yeri), m), ulgenpanel.ESKI_ADLAR  # Ayarlar Dosya'da, Komut ara Yardım'da
        aktar = self._ust_aktar(aktar)
        t = self.addToolBar("Hızlı düğmeler")
        t.setMovable(False)
        t.setIconSize(QSize(16, 16))
        t.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        self.menu_dugmesi(t, self.bolume_git.emit)
        for x in ((ac, "Aç", "klasor"), (resim, "Resim ekle", "yeni"), (kaydet, "Kaydet", "kaydet"), None,
                  (self.e_geri, "Geri", "geri"), (self.e_ileri, "İleri", "ileri"), "bosluk",
                  (onizle, "Önizle", "goz"), "gonder", (aktar, "Dışa aktar", "aktar")):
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
        self.ust_cubuk, self.ust_ana = t, t.widgetForAction(aktar)
        self.ust_ana.setObjectName("ana")
        self._panel_dugmeleri(gorunum, t)
        self._secenek_kur()
        if not self.CIZIM:
            self._menuleri_sadelestir()

    def _secenek_kur(self):
        """Üst çubuğun altındaki şerit: seçili aracın ayarları. Araç değişince sağ paneldeki katmanlar yerinden oynamaz."""
        self.addToolBarBreak()
        t = self.secenek = self.addToolBar("Araç seçenekleri")
        t.setObjectName("secenek")
        t.setMovable(False)
        t.setContextMenuPolicy(Qt.PreventContextMenu)
        t.setFixedHeight(38)  # içi boşalsa da alçalmasın
        self.arac_simge, self.arac_baslik = SimgeEtiketi(), QLabel(objectName="altbaslik")
        self.arac_baslik.setMinimumWidth(104)  # araç değişince sağındakiler yerinden oynamasın
        kap = QWidget(objectName="bosluk")
        kap.setMinimumWidth(1)  # ayarlar pencerenin en az genişliğini büyütmesin, » menüsüne düşmesin
        kap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        s = self.arac_ic = QHBoxLayout(kap)
        s.setContentsMargins(4, 0, 0, 0)
        s.setSpacing(12)
        self.kose_ac = QCheckBox("Köşelerinden çek", toolTip="Köşeler tek tek çekilir: tasarımı ekrana, tabelaya ya da kutuya oturt (Ctrl+T)", visible=False)
        self.kose_ac.clicked.connect(lambda ac: self._kose_kipi(ac))
        self.klon_ac = QCheckBox("Perspektif", toolTip="Izgaranın köşelerini yere, duvara ya da yola oturt; kopya uzaklaştıkça küçülür, yakınlaştıkça büyür", visible=False)
        self.klon_ac.toggled.connect(self.s.klon_perspektif)
        self.isik_yon, self.isik_yer = QComboBox(visible=False, toolTip="Alt basılıyken tersini yapar"), QComboBox(visible=False, toolTip="Yalnız koyu ya da yalnız açık yerler değişsin")
        self.isik_yon.addItems(["Işığı aç", "Koyulaştır"])
        self.isik_yon.setAccessibleName("Aç ya da koyulaştır")
        self.isik_yon.currentIndexChanged.connect(lambda i: setattr(self.s, "koyult", bool(i)))
        for ad, yer in isikfirca.YERLER:
            self.isik_yer.addItem(ad, yer)
        self.isik_yer.setAccessibleName("Hangi yerler")
        self.isik_yer.currentIndexChanged.connect(lambda i: setattr(self.s, "isik_yer", self.isik_yer.itemData(i)))
        self.isik_guc = Kaydirici(dil.c("Güç", "efekt"), 1, 100, 1, 30, arac=True, birim="%")
        self.isik_guc.setVisible(False)
        self.isik_guc.degisti.connect(lambda v: setattr(self.s, "isik_guc", v / 100))
        gecis_ayar = self._gecis_kur()
        for o in (self.boy, self.yumusak, self.tolerans, self.kalinlik, self.isik_guc):
            o.ad.setMinimumWidth(0)
            o.ad.setMaximumWidth(108)
            o.cubuk.setMinimumWidth(48)
            o.setMaximumWidth(270)
        for o in (self.arac_simge, self.arac_baslik, self.sekil_tur, self.isik_yon, self.boy, self.yumusak, self.isik_guc, self.isik_yer, self.kalinlik, self.dolu, self.tolerans, self.bitisik, *gecis_ayar[:2], self.renk, *gecis_ayar[2:], self.kose_ac, self.klon_ac):
            s.addWidget(o, 100 if isinstance(o, Kaydirici) else 0)
        if self.CIZIM:
            s.addStretch(1)
        else:
            self.arac_ipucu = ulgenpanel.SeritIpucu()
            s.addWidget(self.arac_ipucu, 100)
        for o in (self.sekil_tur, self.isik_yon, self.isik_yer, *gecis_ayar, self.bitisik, self.dolu, self.renk, self.kose_ac, self.klon_ac):
            o.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        t.addWidget(kap)

    def _secim_menusu(self, m):
        E = self._eylem
        E(m, "Tümünü seç", lambda: self.secim_yap(np.full((self.s.h, self.s.w), 255, np.uint8)), "Ctrl+A")
        self.secim_eylem = [
            E(m, "Seçimi kaldır", lambda: self.secim_yap(None), "Ctrl+D"),
            E(m, "Tersini seç", lambda: self.secim_yap(255 - self.s.secim), "Ctrl+Shift+I")]
        E(m, "Bu renkteki her yeri seç", self.renk_araligi)
        self.secim_eylem.append(E(m, "Kenarını yumuşat, büyüt, küçült...", self.secim_duzelt, "Shift+F6"))
        m.addSeparator()
        self.secim_eylem += [
            E(m, "Yeni katmana kopyala", self.cogalt),
            E(m, "Yeni katmana kes", lambda: self.secimden_katman(True), "Ctrl+Shift+J"),
            E(m, "Renkle doldur", self.secim_doldur, "Alt+Backspace"),
            E(m, "Nesneyi sil, yerini doldur", self.secim_icerik, "Shift+F5")]
        self.e_secili_sil = E(m, "Seçili yeri sil", lambda: self.sil() if self.s.secim is None else self.secim_sil(), "Delete")

    # --- belge ---

    def kurtarma_yaz(self):
        """Kaydedilmemiş işi arka planda ayrı dosyaya yazar; program çökerse açılışta geri gelir."""
        if not self.kurtar_isci or not self.s.w or self.sira == self.kayitli or self.gecmis[self.sira] is self.kurtarilan:
            return
        self.kurtarilan, w, h = self.gecmis[self.sira], self.s.w, self.s.h
        katmanlar = [k.kopya() for k in self.kurtarilan[0]]
        yaz = self._yazici(w, h, katmanlar)
        self.kurtar_isci.ekle("", lambda: yaz(self.kurtarma))

    def _yazici(self, w, h, katmanlar):
        """Belgeyi verilen dosyaya yazan işlev; ara kayıtta iş parçacığında çalışır."""
        return lambda yol: proje_yaz(yol, w, h, katmanlar, self.BOLUM)

    def _projeyi_ac(self, yol, ad, proje=None):
        self.belge_ac(*proje_oku(yol), ad, None, proje)

    def kurtarma_sil(self):
        self.kurtarilan = None
        if self.kurtar_isci:  # süren yazmanın ardından silinsin diye aynı sırada
            self.kurtar_isci.ekle("", lambda: self.kurtarma.unlink(missing_ok=True))

    def kurtar(self):
        """Ara kaydı kaydedilmemiş iş olarak açar."""
        self._projeyi_ac(self.kurtarma, "Kurtarılan proje")
        self.kayitli = -1
        self._yenile()
        self.kurtarma_yaz()

    def bagli_katman(self, yol):
        return next((k for k in self.s.katmanlar if k.bagli and k.bagli["yol"] == yol), None)

    def fotografi_tazele(self, k, im, ayar):
        """Bağlı fotoğraf katmanının görüntüsünü yeniler; üstündeki yazı, şekil ve maskeler yerinde kalır."""
        self._bekleyeni_yaz()
        temiz = self.sira == self.kayitli
        w, h = k.boyut()
        if k.maske and (w, h) != (im.width(), im.height()):
            if abs(w / h - im.width() / im.height()) > 0.01:
                self.bildir("Kırpma değişti, katmanın maskesi yeni hâline uymuyor. Maskeyi silip yeniden dene.")
                return
            k.maske = maske_resmi(cv2.resize(dizi(k.maske)[:, :w], (im.width(), im.height())))
        k.im, k.bagli = im, {"yol": k.bagli["yol"], "ayar": ayar}
        k.degisti()
        self.adim()
        if temiz:
            self.kayitli = self.sira
            self._yenile()
        self.bildir("✓ Fotoğraf yeni ayarlarıyla güncellendi")
        self.bildirim_sure.start()

    def belge_ac(self, w, h, katmanlar, ad, kaynak=None, proje=None):
        self.kurtarma_sil()
        s = self.s
        s.w, s.h, s.katmanlar, s.aktif = w, h, katmanlar, len(katmanlar) - 1
        s.klon_duzlem = None
        s.klon_perspektif(s.klon_pers)
        s.miknatis = s.oran = s.klon_kaynak = s.klon_fark = s.kalem = s.nokta = None
        s.sec(None)
        s.maskede = s.klasor = None
        s.birlikte = []
        self.kalinlik.yaz(min(200, max(2, round(max(w, h) / 250))))
        self._sekil_ayar()
        self.kaynak, self.proje, self.ad = kaynak, proje, ad
        self.gecmis, self.sira, self.kayitli = [], -1, 0
        self.adim()

    def resimden_ac(self, im, ad, kaynak=None, ayar=None):
        """ayar: resim Fotoğraf bölümünden geliyorsa oradaki ayarları; katman ona bağlı kalır."""
        w, h = im.width(), im.height()
        k = Katman("Fotoğraf", w / 2, h / 2, im)
        k.bagli = ayar and {"yol": str(kaynak), "ayar": ayar}
        self.belge_ac(w, h, [k], ad, kaynak)

    def _tek_resim(self):
        """Başka modüle giden resim; gönderilemiyorsa None."""
        return birlestir(self.s.katmanlar, self.s.w, self.s.h)

    def _butun_resim(self):
        """Mockup'a giden resim."""
        return self._tek_resim()

    def _resim_gonder(self, hedef):
        self._bekleyeni_yaz()
        self.s.kalem_birak()
        im = []
        if self._dene("Gönderilemedi", lambda: im.append(self._butun_resim() if hedef == "mockup" else self._tek_resim())) and im[0]:
            self.resim_gonderildi.emit(hedef, im[0], Path(self.ad).stem)

    def mockup(self, im=None, ad=None, ust=None, urun=None):
        """Tasarımı telefon, kupa gibi bir ürünün üstünde gösteren pencere. im verilmezse açık iş, o da yoksa pencerede dosya seçilir.
        ust: Ülgen ekranda değilken pencerenin üstünde duracağı pencere. urun: açılınca seçili gelen. Sonuç Ülgen'de açıldıysa True döner."""
        from mockuppencere import MockupPenceresi
        if not im and self.s.w:
            self._bekleyeni_yaz()
            im, ad = birlestir(self.s.katmanlar, self.s.w, self.s.h), Path(self.ad).stem
        return bool(MockupPenceresi(self, im, ad or "tasarım", ust, urun).exec_())

    def resim_koy(self, im, ad, bagli=None):
        """Resmi tuvale sığdırıp ortaya yeni katman olarak koyar."""
        k = Katman(ad, self.s.w / 2, self.s.h / 2, im)
        k.bagli = bagli
        k.olcek = min(1, self.s.w * 0.8 / im.width(), self.s.h * 0.8 / im.height())
        self.katman_ekle(k)
        self._arac("tasi")

    def cizim_al(self, w, h, katmanlar):
        """Çizim bölümünden gelen şekil ve yazıları, tuvale sığdırıp ortalayarak en üste ekler."""
        self._bekleyeni_yaz()
        s = self.s
        o = min(s.w / w, s.h / h)
        for k in katmanlar:
            k.x, k.y, k.olcek = s.w / 2 + (k.x - w / 2) * o, s.h / 2 + (k.y - h / 2) * o, k.olcek * o
        s.katmanlar += katmanlar
        s.aktif = len(s.katmanlar) - 1
        self.adim()
        self._arac("tasi")

    def kaydedilmemis(self):
        self._bekleyeni_yaz()
        return bool(self.s.w) and self.sira != self.kayitli

    def ozet(self):
        """Ana menüdeki kartta görünen iş; açık belge yoksa None."""
        if not self.s.w:
            return None
        degisti = self.kaydedilmemis()
        return {"ad": self.ad, "uyari": degisti,
                "durum": "Kaydedilmedi" if degisti else "Kaydedildi" if self.proje else "Değişiklik yok"}

    def birakilabilir(self):
        """Kaydedilmemiş değişiklik varsa sorar; devam edilebilirse True."""
        if not self.kaydedilmemis():
            return True
        k = QMessageBox(QMessageBox.Question, self.AD, "Katmanlardaki değişiklikler kaydedilmedi.", parent=QApplication.activeModalWidget() or self)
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
            QMessageBox.warning(QApplication.activeModalWidget() or self, baslik, hata)
        return not hata

    def _resim_sor(self, baslik):
        tur = " ".join("*" + u for u in (*sorted(dosya.UZANTILAR), *self.EK_UZANTI))
        return QFileDialog.getOpenFileName(self, baslik, "", f"Resimler ({tur})")[0]

    def yeni_tuval(self):
        ad, tamam = QInputDialog.getItem(self, "Yeni tuval", "Boyut:", list(TUVALLER), 0, False)
        if tamam and self.birakilabilir():
            w, h = TUVALLER[ad]
            im = bos(w, h)
            im.fill(Qt.white)
            self.belge_ac(w, h, [Katman("Arka plan", w / 2, h / 2, im)], "Yeni tuval")

    # --- şablonlar ---

    def _sablon_klasoru(self):
        d = self.VERI / "sablon" / str(self.BOLUM)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def sablondan(self):
        import sablon  # sablon bu modülü kullanıyor
        d = sablon.SablonPenceresi(self, self.BOLUM, self._sablon_klasoru(), self.UZANTI)
        if d.exec_() == QDialog.Accepted and self.birakilabilir():
            ad, kaynak = d.secilen
            # Proje yolu verilmez: Kaydet yeni dosya sorar, şablonun üstüne yazmaz.
            self._dene("Açılamadı", lambda: self._projeyi_ac(kaynak, ad) if isinstance(kaynak, Path) else self._hazir_ac(kaynak(), ad))

    def _hazir_ac(self, b, ad):
        self.belge_ac(*b, ad)

    def _kapak_resmi(self):
        import sablon
        return sablon.kucuk_resim(self.s.w, self.s.h, self.s.katmanlar)

    def sablon_kaydet(self):
        ad, tamam = QInputDialog.getText(self, "Şablon olarak kaydet", "Şablonun adı:")
        ad = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", ad).strip(" .")
        if not tamam or not ad:
            return
        yol = self._sablon_klasoru() / (ad + self.UZANTI)
        if yol.exists() and QMessageBox.question(self, "Şablon", f'"{ad}" zaten var. Değiştirilsin mi?') != QMessageBox.Yes:
            return
        self._bekleyeni_yaz()

        def yaz():
            self._yazici(self.s.w, self.s.h, self.s.katmanlar)(yol)
            self._kapak_resmi().save(str(yol.with_suffix(".png")))
        if self._dene("Kaydedilemedi", yaz):
            self.bildir(f"✓ Şablon kaydedildi: {ad}")
            self.bildirim_sure.start()

    # --- eklentiler ---

    def _eklenti_klasoru(self):
        d = self.VERI / "eklenti"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _eklenti_menu_doldur(self):
        """Yalnızca dosya adları okunur; eklentinin kodu seçilene kadar çalışmaz."""
        m = self.eklenti_menu
        m.clear()
        yollar = sorted(self._eklenti_klasoru().glob("*.py"))
        for yol in yollar:
            m.addAction(yol.stem.replace("_", " "), lambda yol=yol: self.eklenti_calistir(yol)).setEnabled(bool(self.s.w))
        if yollar:
            m.addSeparator()
        m.addAction("Eklenti ekle...", self.eklenti_ekle)
        m.addAction("Örnek eklentiyi ekle", self.eklenti_ornek)
        m.addAction("Eklenti klasörünü aç", lambda: os.startfile(self._eklenti_klasoru()))

    def eklenti_ekle(self):
        kaynak, _ = QFileDialog.getOpenFileName(self, "Eklenti ekle", "", "Python dosyası (*.py)")
        if not kaynak:
            return
        hedef = self._eklenti_klasoru() / Path(kaynak).name
        if hedef.exists() and (hedef.samefile(kaynak) or QMessageBox.question(
                self, "Eklenti", f"{hedef.name} zaten var. Değiştirilsin mi?") != QMessageBox.Yes):
            return
        if self._dene("Eklenemedi", lambda: shutil.copyfile(kaynak, hedef)):
            self.bildir(f"✓ Eklendi: Katman > Eklentiler > {hedef.stem.replace('_', ' ')}")
            self.bildirim_sure.start()

    def eklenti_ornek(self):
        yol = self._eklenti_klasoru() / "sıcak_siyah_beyaz.py"
        if yol.exists() or self._dene("Eklenemedi", lambda: yol.write_text(eklenti.ORNEK, encoding="utf-8")):
            self.bildir(f"✓ Örnek burada: {yol.name}. Kopyalayıp kendi eklentini yazabilirsin", yol)

    def _eklenti_onayi(self, ad, kod):
        """Her dosya bir kez sorulur; içeriği değişirse yeniden."""
        yol, ozet = self.VERI / "eklenti_izin.json", hashlib.sha256(kod).hexdigest()
        try:
            izinli = json.loads(yol.read_text(encoding="utf-8"))
            izinli = izinli if isinstance(izinli, list) else []
        except (OSError, ValueError):
            izinli = []
        if ozet in izinli:
            return True
        k = QMessageBox(QMessageBox.Warning, "Eklenti çalıştırılsın mı?", (
            f"{ad} bir programdır. Çalışınca bilgisayarındaki dosyaları okuyabilir, değiştirebilir, silebilir ve internete bağlanabilir; "
            "Tayf bunu engellemez.\n\nYalnızca kendin yazdıysan ya da yazana güveniyorsan çalıştır."), parent=self)
        evet = k.addButton("Güveniyorum, çalıştır", QMessageBox.AcceptRole)
        k.setDefaultButton(k.addButton("Vazgeç", QMessageBox.RejectRole))
        k.exec_()
        if k.clickedButton() is not evet:
            return False
        self._dene("İzin kaydedilemedi", lambda: dosya.json_yaz(yol, [*izinli, ozet]))
        return True

    def eklenti_calistir(self, yol):
        """Eklentiyi seçili resim katmanına, seçim varsa yalnız seçili alana uygular."""
        self._bekleyeni_yaz()
        k = self.s._boyanabilir()
        if not k:
            return
        if not k.im or self.s.hedef(k) is not k.im:
            self.statusBar().showMessage("Eklenti yalnızca resim katmanında çalışır; ayar katmanında ve maskede çalışmaz.", 6000)
            return
        try:
            kod = yol.read_bytes()
        except OSError as e:
            QMessageBox.warning(self, "Eklenti okunamadı", e.strerror or str(e))
            return
        if not self._eklenti_onayi(yol.name, kod):
            return

        def is_():
            # shortcut: arayüzü bekletir, sonsuz döngüye giren eklenti Tayf'ı kilitler; gerekirse ayrı süreçte çalıştırılır.
            a = dizi(k.im)[:, :k.im.width()]
            alfa = a[..., 3:].astype(np.uint16)
            rgb = np.minimum((a[..., 2::-1] * np.uint16(255) + alfa // 2) // np.maximum(alfa, 1), 255).astype(np.uint8)
            yeni = eklenti.calistir(kod, yol.name, rgb)[..., ::-1]
            yeni = np.dstack([(yeni * alfa + 127) // 255, alfa]).astype(np.uint8)
            if self.s.secim is None:
                a[:] = yeni
            else:
                m = k.yerel(self.s.secim)[..., None].astype(np.uint16)
                a[:] = (yeni * m + a * (255 - m) + 127) // 255
        if self._dene("Eklenti çalışmadı", is_):
            k.bagli = None
            k.degisti()
            self.adim()
            self.statusBar().showMessage(f"{yol.stem.replace('_', ' ')} uygulandı.", 5000)

    def fotograf_ac(self):
        yol = self._resim_sor("Fotoğraf aç")
        if yol.lower().endswith(self.EK_UZANTI):
            self.proje_yukle(yol)
        elif yol and self.birakilabilir():
            self._dene("Açılamadı", lambda: self.resimden_ac(resim_oku(yol), Path(yol).name, yol))

    def proje_ac(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Proje aç", "", self.TUR)
        if yol:
            self.proje_yukle(yol)

    @staticmethod
    def _psd_mi(yol):
        return str(yol).lower().endswith(Studyo.EK_UZANTI)

    def _psd_oku(self, yol):
        import psdoku
        w, h, L, uyari = psdoku.oku(Path(yol).read_bytes())
        QTimer.singleShot(0, lambda: self.statusBar().showMessage("PSD açıldı. Karşılığı olmayanlar atlandı ya da sadeleşti: " + ", ".join(uyari) + "." if uyari else "PSD katmanlarıyla açıldı.", 20000))
        return w, h, L

    def _psd_ac(self, yol):
        """PSD yeni belge olur. Kaydedilince proje dosyası yazılır, PSD'nin üstüne yazılmaz."""
        w, h, L = self._psd_oku(yol)
        self.belge_ac(w, h, L, Path(yol).name, yol)
        self.son_ekle(yol)

    def _psd_ekle(self, yol):
        """PSD açık tuvale kendi adında bir klasör olarak girer."""
        w, h, L = self._psd_oku(yol)
        bilgi = klasor.yeni(self.s.katmanlar, Path(yol).stem)
        for k in L:
            if k.klasor:
                k.gorunur, k.opaklik = k.gorunuyor(), k.opaklik * k.klasor["opaklik"]
            k.klasor = bilgi
        self.cizim_al(w, h, L)
        self.s.klasor = bilgi["no"]
        self._yenile()

    def proje_yukle(self, yol):
        if not self.CIZIM and self._psd_mi(yol):
            if self.birakilabilir():
                self._dene("Açılamadı", lambda: self._psd_ac(yol))
        elif self.birakilabilir():
            self._dene("Açılamadı", lambda: self._projeyi_ac(yol, Path(yol).name, yol))

    def proje_kaydet(self, farkli=False):
        yol = self.proje
        if farkli or not yol:
            ilk = Path(self.kaynak).with_suffix(self.UZANTI) if self.kaynak else Path.home() / f"proje{self.UZANTI}"
            yol, _ = QFileDialog.getSaveFileName(self, "Projeyi kaydet", str(ilk), self.TUR)
            if not yol:
                return False
            yol = yol if yol.lower().endswith(self.UZANTI) else yol + self.UZANTI
        self._bekleyeni_yaz()
        if not self._dene("Kaydedilemedi", lambda: self._yazici(self.s.w, self.s.h, self.s.katmanlar)(yol)):
            return False
        self.proje, self.ad, self.kayitli = yol, Path(yol).name, self.sira
        self.kurtarma_sil()
        self._yenile()
        self.statusBar().showMessage(f"Kaydedildi: {yol}", 8000)
        return True

    def onizle(self):
        """Çıktının kendisini tam ekran gösterir."""
        Onizleme(self, *self._onizlenen()).exec_()

    def _onizlenen(self):
        self._bekleyeni_yaz()
        return self.ad, lambda _: birlestir(self.s.katmanlar, self.s.w, self.s.h)

    son_tur = ""  # son dışa aktarmada seçilen tür

    def disa_aktar(self):
        ilk = Path(self.kaynak or Path.home() / "resim")
        tur = ["JPEG (*.jpg)", "PNG, saydamlık korunur (*.png)"]
        if self.BOLUM == 2:
            tur[:0] = "SVG, büyüyünce bozulmaz (*.svg)", "EPS, matbaa ve eski programlar için (*.eps)"
        saydam = self.CIZIM or any(k.maske for k in self.s.katmanlar)  # maskeli resim JPEG'de beyaz zemine düşer
        tur.sort(key=lambda t: (t != self.son_tur, ("png" in t) != saydam))  # son kullanılan tür önce gelir ki ad da ona göre önerilsin
        uzanti = next(u for u in (".svg", ".eps", ".png", ".jpg") if u in tur[0])
        yol, secilen = QFileDialog.getSaveFileName(self, "Dışa aktar", str(dosya.bos_ad(ilk.with_name(f"{ilk.stem}_katmanli{uzanti}"))), ";;".join(tur))
        if not yol:
            return
        self.son_tur = secilen
        uzanti = Path(yol).suffix.lower()
        turler = (".svg", ".eps", ".jpg", ".jpeg", ".png") if self.BOLUM == 2 else (".jpg", ".jpeg", ".png")
        if uzanti not in turler:
            yol += next(u for u in turler if u in secilen)
        self._aktar(yol)

    def _aktar(self, yol):
        if self._dene("Dışa aktarılamadı", lambda: self.resim_yaz(yol)):
            self._aktarildi(yol)

    def _aktarildi(self, yol, sayi=1):
        self.statusBar().showMessage(f"Kaydedildi: {yol}", 8000)
        self.bildir(f"✓ Aktarıldı: {Path(yol).name}" + (f" ve {sayi - 1} dosya daha" if sayi > 1 else ""), Path(yol))

    def resim_yaz(self, yol, im=None):
        dosya.kaynak_mi(self.kaynak, yol)
        im = (im or birlestir(self.s.katmanlar, self.s.w, self.s.h)).convertToFormat(QImage.Format_RGBA8888)
        r = Image.fromarray(dizi(im)[:, :im.width()].copy())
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
        yol = e.mimeData().urls()[0].toLocalFile()
        self.proje_yukle(yol) if yol.lower().endswith(self.UZANTI) else self._resim_ekle(yol)

    # --- geçmiş ---

    def adim(self):
        """Şu anki durumu geri alınabilir adım olarak saklar. Görüntüler değişene kadar bellekte paylaşılır."""
        self.bekle.stop()
        if kutucek.ertele(self.adim):
            return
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
            suren, n = self.s._suren(), len(self.s.katmanlar)
            katmanlar, self.s.aktif, secim = self.gecmis[self.sira]
            self.s.sec(secim)
            self.s.katmanlar = [k.kopya() for k in katmanlar]
            self.s.miknatis = self.s.klon_kaynak = self.s.klon_fark = self.s.kalem = self.s.nokta = None
            k = self.s.katman()
            if suren and len(katmanlar) == n and k.vektor and not k.vektor["yollar"][0]["kapali"]:
                self.s.kalem = k  # nokta geri alınınca çizim kaldığı yerden sürer
            self._yenile()

    def _islem_bitti(self, ad):
        self.leke_sayisi += ad == "leke"
        self.adim()

    # --- görünüm eşitleme ---

    def _yenile(self):
        s, var = self.s, bool(self.s.w)
        self.liste.blockSignals(True)
        self.liste.clear()
        self._klasor_tazele()
        self.satirlar, simgeler = self._satirlari_bul(), {}
        for k in self.satirlar:  # en üstteki katman listenin başında
            if isinstance(k, int):
                self.liste.addItem(self._klasor_satiri(k))
                continue
            icerde = 18 if k.klasor and not self.CIZIM else 0
            anahtar = k.imza(), icerde, k.etiket, k.kilit, tema.YAZI, tema.VURGU
            simge = simgeler[anahtar] = simgeler.get(anahtar) or self.simgeler.get(anahtar) or self._satir_simgesi(k, icerde)
            i = QListWidgetItem(simge, k.ad)
            if k.kirp:
                i.setToolTip("Alttakine kırpılı: yalnız onun dolu yerinde görünür")
                i.setData(Qt.AccessibleDescriptionRole, "Alttakine kırpılı")
            i.setFlags(i.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            i.setCheckState(Qt.Checked if k.gorunur else Qt.Unchecked)
            self.liste.addItem(i)
        self.simgeler = simgeler
        if s.klasor:
            self.liste.setCurrentRow(self.satirlar.index(s.klasor))
        elif s.katman():
            self.liste.setCurrentRow(next(i for i, k in enumerate(self.satirlar) if k is s.katman()))
        else:
            self.liste.setCurrentRow(-1 if s.aktif < 0 else len(s.katmanlar) - 1 - s.aktif)
        if s.birlikte and not s.klasor:
            for i, k in enumerate(self.satirlar):
                self.liste.item(i).setSelected(any(k is x for x in s.birlikte))
        self.liste.blockSignals(False)
        if not self.CIZIM:
            self._suz()
        for e in self.foto_araclari:
            e.setEnabled(var)
        self._katman_goster()  # katmana uymayanları kapatır
        for e in self.secim_eylem:
            e.setEnabled(s.secim is not None)
        self.panel.setEnabled(var)
        self.secenek.setEnabled(var)
        self.bos.setVisible(not var)
        self.liste_bos.setVisible(not s.katmanlar)
        self.e_geri.setEnabled(self.sira > 0)
        self.e_ileri.setEnabled(self.sira < len(self.gecmis) - 1)
        if var:
            self.setWindowTitle(f"{'' if self.sira == self.kayitli else '* '}{self.ad} - {self.AD}")
        self._yakinlik_yaz()
        s.update()

    def _satir_simgesi(self, k, icerde):
        """Katmanın listedeki küçük resmi; icerde: klasörün içindekinin girintisi."""
        simge = QIcon()
        for kip, renk in ((QIcon.Normal, tema.YAZI), (QIcon.Selected, tema.YAZI if k.im else tema.VURGU)):
            r = QPixmap.fromImage(k.im.scaled(32, 24, Qt.KeepAspectRatio)) if k.im else tema.simge(self._katman_simgesi(k), renk).pixmap(16, 16) if not k.vektor else self._kucuk(k)
            if k.maske or k.kirp:
                ok, sol = 20 if k.kirp else 0, r
                r = QPixmap(ok + sol.width() * (2 if k.maske else 1) + (4 if k.maske else 0), sol.height())
                r.fill(Qt.transparent)
                c = QPainter(r)
                if ok:
                    c.drawPixmap(0, (r.height() - 16) // 2, tema.simge("kirpma").pixmap(16, 16))
                c.drawPixmap(ok, 0, sol)
                if k.maske:
                    g = k.maske.scaled(sol.size())
                    c.drawImage(ok + sol.width() + 4, 0, QImage(g.constBits(), g.width(), g.height(), g.bytesPerLine(), QImage.Format_Grayscale8))
                c.end()
            if icerde:  # klasörün içindeki girintili durur
                sol, o = r, r.devicePixelRatio()
                r = QPixmap(round(sol.width() + icerde * o), sol.height())
                r.setDevicePixelRatio(o)
                r.fill(Qt.transparent)
                c = QPainter(r)
                c.drawPixmap(icerde, 0, sol)
                c.end()
            simge.addPixmap(r if self.CIZIM else etiket.isaretle(r, k.etiket, k.kilit), kip)
        return simge

    @staticmethod
    def _kucuk(k):
        """Şeklin listedeki küçük resmi: kendi rengi ve biçimi."""
        w, h = k.boyut()
        oran = 1 if k.maske or k.kirp else 2  # işaretlerle yan yana gelen resim bir kat çizilir
        r = QRectF(k.matris().mapRect(QRectF(0, 0, w, h)))
        o = min(30 / max(r.width(), 1), 22 / max(r.height(), 1)) * oran
        im = bos(32 * oran, 24 * oran)
        gorunen = k.kopya()
        gorunen.gorunur, gorunen.kirp, gorunen.stil, gorunen.sinir, gorunen.klasor = True, False, None, None, None
        katmanlari_ciz(im, [gorunen], QTransform.fromTranslate(-r.center().x(), -r.center().y()) * QTransform.fromScale(o, o)
                       * QTransform.fromTranslate(16 * oran, 12 * oran), None, lambda _: o)
        p = QPixmap.fromImage(im)
        p.setDevicePixelRatio(oran)
        return p

    @staticmethod
    def _katman_simgesi(k):
        return "ac" if k.im else "ayarlar" if k.ayar else "sekil" if k.vektor else "yazi"

    def _katman_goster(self):
        k = self.s.katman()
        self.secili_panel.setVisible(bool(k))
        if k:
            self.secili_simge.yaz(self._katman_simgesi(k))
            self.secili_ad.setText(f"Seçili: {k.ad}")
            if self.karisim.findText(k.karisim) < 0:  # başka modülde kaydedilmiş dosyadan
                self.karisim.addItem(k.karisim)
            self.karisim.setCurrentText(k.karisim)
            self.opaklik.yaz(k.opaklik * 100)
        self._ayar_goster(k)
        self.karisim_satir.setHidden(bool(k and k.ayar))
        self.efekt_d.setHidden(bool(k and k.ayar))
        if not self.CIZIM:
            self._filtre_goster(k)
        v = k and k.vektor
        self.vektor_panel.setVisible(bool(v and not v.get("sembol")))
        if v:
            for alan, (kutu_, b) in self.vektor_renk.items():
                kutu_.setChecked(bool(v[alan]))
                b.setEnabled(bool(v[alan]))
                b.setIcon(tema.renk_simgesi(v[alan] or "#00000000"))
            g = v.get("gecis") if v["dolgu"] and not v.get("ag") else None
            self.gecis_ac.setVisible(not v.get("ag"))
            self.gecis_ac.setEnabled(bool(v["dolgu"]))
            self.gecis_ac.setChecked(bool(g))
            for o, var in ((self.gecis_renk, g), (self.gecis_daire, g), (self.gecis_aci, g and not g["daire"]), (self.vektor_kalin, v["cizgi"])):
                o.setVisible(bool(var))
            if g:
                self.gecis_renk.setIcon(tema.renk_simgesi(g["renk"]))
                self.gecis_daire.setChecked(g["daire"])
                self.gecis_aci.yaz(g["aci"])
            self.vektor_kalin.yaz(v["kalinlik"])
            self._profil_goster(self.profil, v.get("profil"), v.get("yassi"))
            self.profil.setVisible(bool(v["cizgi"]))
            self.yassi.setVisible(bool(v["cizgi"]) and v.get("yassi") is not None)
            self.yassi.yaz(v.get("yassi") or 0)
            self.kesik.setVisible(bool(v["cizgi"]) and not degisken(v))
            self.kesik.setCurrentIndex(self.kesik.findData(v.get("kesik")))
            for o, u in zip(self.uclar, v.get("uc") or ("", "")):
                o.setVisible(bool(v["cizgi"]) and not all(y["kapali"] for y in v["yollar"]))
                o.setCurrentIndex(o.findData(u))
            self.geri_ayir_d.setVisible(self.CIZIM and bool(v.get("parcalar")))
        self._yazi_gor_goster(k)
        maske = bool(k and k.maske)
        self.maske_ekle_d.setVisible(bool(k and (k.im or k.ayar) and not maske))
        self.arka_sil_d.setVisible(bool(k and k.im) and not self.CIZIM)
        self.maske_boya.setVisible(maske)
        self.maske_boya.setChecked(maske and self.s.maskede == self.s.aktif)
        self.maske_sil_d.setVisible(maske)
        for e in self.maske_eylem:
            e.setEnabled(maske)
        if not self.CIZIM:
            self.e_kirp.setChecked(bool(k and k.kirp))
            self.e_pers_sil.setEnabled(bool(k and k.pers and not self.s.birlikte))
            self._klasor_goster()
            self._is_goster()

    def _yakinlik_yaz(self):
        if self.s.w:
            self.yakinlik.setText(f"{self.s.w} x {self.s.h}    %{self.s.olcek() * self.devicePixelRatioF() * 100:.0f}  ")

    def _secildi(self, satir):
        self._bekleyeni_yaz()
        if satir >= 0:
            k = self.satirlar[satir]
            if isinstance(k, int):  # klasör: seçili sayılan katman en üsttekidir
                k = klasor.uyeler(self.s.katmanlar, k)[-1]
            self.s.kalem_birak()
            self.s.aktif = next(i for i, x in enumerate(self.s.katmanlar) if x is k)
            self.s.klon_kaynak = self.s.klon_fark = self.s.maskede = None
            self._katman_goster()
            self.s.update()

    def _oge_degisti(self, oge):
        k = self.satirlar[self.liste.row(oge)]
        if isinstance(k, int):
            klasor.yaz(self.s.katmanlar, k, gorunur=oge.checkState() == Qt.Checked, ad=oge.text().strip() or klasor.uyeler(self.s.katmanlar, k)[0].klasor["ad"])
            self._klasor_goster()
            self._is_goster()
            self.s.update()
            self.bekle.start()
            return
        k.gorunur, k.ad = oge.checkState() == Qt.Checked, oge.text().strip() or k.ad
        if self.s.katman():
            self.secili_ad.setText(f"Seçili: {self.s.katman().ad}")
        self.s.update()
        self.bekle.start()

    def _hedefler(self):
        """Sağdaki ayarların değiştireceği katmanlar: burada etkin olan, çoklu seçimi olan bölümlerde seçililerin hepsi."""
        return [k for k in self.s.birlikte if not k.ayar] or [self.s.katman()]

    def _karisim_yaz(self, ad):
        if self.s.klasor:
            klasor.yaz(self.s.katmanlar, self.s.klasor, karisim=ad)
            self.adim()
            return
        for k in self._hedefler():
            k.karisim = ad
        self.adim()

    def _opaklik_yaz(self, v):
        if self.s.klasor:
            klasor.yaz(self.s.katmanlar, self.s.klasor, opaklik=v / 100)
        for k in self._hedefler() if not self.s.klasor else ():
            k.opaklik = v / 100
        self.s.update()
        self.bekle.start()

    # --- araç ayarları ---

    def _arac(self, ad):
        self.s.kalem_birak()
        self.s.miknatis = None
        self.s.arac = ad
        self.e_arac[ad].setChecked(True)
        self.s.setCursor({"tasi": Qt.SizeAllCursor, "yazi": Qt.IBeamCursor}.get(ad, Qt.CrossCursor))
        if ad in self.arac_grubu:
            self.arac_grubu[ad].setDefaultAction(self.e_arac[ad])
        self.arac_simge.yaz(ad)
        self.arac_baslik.setText("Yeni şekil" if ad == "sekil" else ARAC_AD[ad])
        self._renk_yaz(self.s.renk)
        self.renk.setVisible(ad not in ("tasi", "silgi", "leke", "klon", "sivi", "isikfirca"))
        self.boy.setVisible(ad in ("firca", "silgi", "leke", "klon", "sivi", "isikfirca", "hizli"))
        self.yumusak.setVisible(ad in ("firca", "silgi", "klon", "isikfirca"))
        self.tolerans.setVisible(ad == "degnek")
        self.kose_ac.setVisible(ad == "tasi" and not self.CIZIM)
        self.bitisik.setVisible(ad == "degnek")
        self.klon_ac.setVisible(ad == "klon")
        for o in (self.isik_yon, self.isik_guc, self.isik_yer):
            o.setVisible(ad == "isikfirca")
        for o in (self.sekil_tur, self.kalinlik, self.dolu):
            o.setVisible(ad == "sekil")
        self._gecis_goster()
        if not self.CIZIM:
            self.arac_ipucu.yaz(ulgenpanel.KISA_IPUCU[ad])
        self.statusBar().showMessage(KOSE_IPUCU if ad == "tasi" and self.s.kose_kipi else IPUCU[ad])
        self.s.update()

    def arac_dugmesi(self, ad):
        return self.arac_grubu.get(ad) or self.arac_cubugu.widgetForAction(self.e_arac[ad])

    def _firca(self, **d):
        for k, v in d.items():
            setattr(self.s, k, v)
        self.boy.yaz(self.s.boy)
        self.s.update()

    def _sekil_ayar(self, *_):
        s = self.s
        s.sekil_tur, s.kalinlik, s.dolu = self.sekil_tur.currentData(), self.kalinlik.deger(), self.dolu.isChecked()
        self.dolu.setEnabled(s.sekil_tur in ("dikdortgen", "elips"))

    def _renk_adi(self):
        """Aynı renk her araçta başka işe yarar; seçim araçlarında Alt+Backspace bununla doldurur."""
        return {"yazi": "Yazı rengi", "sekil": "Şekil rengi", "kalem": "Şekil rengi",
                **dict.fromkeys(SECIMLER, "Doldurma rengi")}.get(self.s.arac, self.RENK_ADI)

    def _renk_yaz(self, r):
        r = QColor(r.red(), r.green(), r.blue())
        self.s.renk = r
        self.renk.setIcon(tema.renk_simgesi(r.name()))
        self.renk.setText(f" {self._renk_adi()}")
        self.renk.setToolTip(f"{self._renk_adi()}: {r.name()}")

    def _renk_sec(self):
        r = QColorDialog.getColor(self.s.renk, self, self._renk_adi())
        if r.isValid():
            self._renk_yaz(r)

    # --- katman işlemleri ---

    def katman_ekle(self, k):
        self._bekleyeni_yaz()
        self._katman_koy(k)
        self.adim()

    def _katman_koy(self, k):
        # Kırpılmamış katman grubun üstüne konur; araya girseydi kırpılanlar ona kırpılırdı.
        self.s.aktif = self.s.aktif + 1 if k.kirp or not self.s.katmanlar else grup_sonu(self.s.katmanlar, self.s.aktif)
        alt = self.s.katmanlar[self.s.aktif - 1] if self.s.aktif else None
        if not k.klasor and not self.CIZIM and alt and alt.klasor:  # seçili olan klasördeyse yenisi de oraya girer
            k.klasor = alt.klasor
        self.s.klasor, self.s.birlikte = None, []
        self.s.katmanlar.insert(self.s.aktif, k)

    def yeni_katman(self):
        n = len(self.s.katmanlar) + 1
        self.katman_ekle(Katman(f"Katman {n}", self.s.w / 2, self.s.h / 2, bos(self.s.w, self.s.h)))

    def sekil_ekle(self, a, b):
        s = self.s
        ad, adlar, n = self.sekil_tur.currentText(), {k.ad for k in s.katmanlar}, 1
        while (yeni := f"{ad} {n}" if n > 1 else ad) in adlar:
            n += 1
        self.katman_ekle(sekil_katmani(yeni, s.sekil_tur, a, b, s.kalinlik, s.dolu, s.renk))

    def sekil_islem(self, islem_):
        """Seçili şekilleri, tek şekil seçiliyse onu altındaki en yakın şekille işler; sonuç en alttakinin yerini ve görünüşünü alır."""
        self._bekleyeni_yaz()
        s, ust = self.s, self.s.katman()
        parca = [k for k in self._hedefler() if k and k.yollar() and k.vektor and k.gorunur]
        if len(parca) < 2:
            parca = [k for k in s.katmanlar[:max(s.aktif, 0)] if k.vektor and k.yollar() and k.gorunur and not (self.CIZIM and k.kilit)][-1:] + [ust]
        if len(parca) < 2 or not ust.gorunur or not ust.vektor or not ust.yollar():
            self.statusBar().showMessage("Bunun için üst üste iki görünür şekil gerekir. Üstteki şekli seç.", 6000)
            return
        alt = parca[0]
        if any(x.kirp and (t := taban(s.katmanlar, i)) is not None and any(s.katmanlar[t] is y for y in parca[1:]) for i, x in enumerate(s.katmanlar)):
            self.statusBar().showMessage("İçinde fotoğraf olan şekil başka şekille tek yapılamaz. Birlikte dursunlar istiyorsan grupla.", 6000)
            return
        if not all(y["kapali"] for k in parca for y in k.vektor["yollar"]):
            self.statusBar().showMessage("Açık yol ve çizgi birleştirilemez. Kalem ile ilk noktaya tıklayıp yolu kapat.", 6000)
            return
        yol, *ustler = (k.matris().map(yol_kur(k.vektor)) for k in parca)
        for b in ustler:
            yol = getattr(yol, islem_)(b)
        yollar = yoldan(yol)
        if not yollar:
            self.statusBar().showMessage("Bu işlemden geriye şekil kalmıyor.", 6000)
            return
        for y in yollar:
            y["kapali"] = True
        v = alt.vektor
        k = vektor_katmani(alt.ad, yollar, v["dolgu"], v["cizgi"], v["kalinlik"] * alt.olcek)
        k.opaklik, k.karisim, k.kirp, k.grup = alt.opaklik, alt.karisim, alt.kirp, alt.grup
        if v.get("gecis"):
            k.vektor["gecis"] = {**v["gecis"], "aci": (v["gecis"]["aci"] + alt.aci) % 360}
        k.vektor.update({ad: v[ad] for ad in ("kesik", "kap", "kose", "profil", "yassi", "desen") if v.get(ad) is not None})
        k.vektor["yer"] = [k.x, k.y, k.olcek, k.aci]
        k.vektor["parcalar"] = [{"ad": x.ad, "yer": [x.x, x.y, x.olcek, x.aci], "opaklik": x.opaklik, "karisim": x.karisim,
                                 **copy.deepcopy({"stil": x.stil, "vektor": x.vektor})} for x in parca]
        s.katmanlar[:] = [k if x is alt else x for x in s.katmanlar if x is alt or not any(x is y for y in parca)]
        s.aktif, s.nokta = next(i for i, x in enumerate(s.katmanlar) if x is k), None
        self.adim()

    def sekil_ayir(self):
        """Tek şekil yapılanları geri ayırır. Arada taşınan, büyütülen ya da döndürülen şeklin parçaları da aynı yere gider."""
        self._bekleyeni_yaz()
        s, k = self.s, self.s.katman()
        if not (k and k.vektor and k.vektor.get("parcalar")) or self.CIZIM and k.kilit:
            self.statusBar().showMessage("Seçili şekil başka şekillerden yapılmamış ya da kilitli.", 6000)
            return []
        x, y, olcek, aci = k.vektor["yer"]
        oran, don = k.olcek / olcek, k.aci - aci
        T = QTransform().translate(k.x, k.y).rotate(don).scale(oran, oran).translate(-x, -y)
        yeni = []
        for d in k.vektor["parcalar"]:
            q = T.map(QPointF(*d["yer"][:2]))
            p = type(k)(d["ad"], q.x(), q.y(), vektor=copy.deepcopy(d["vektor"]))
            p.olcek, p.aci, p.opaklik, p.karisim = d["yer"][2] * oran, (d["yer"][3] + don) % 360, d["opaklik"], d["karisim"]
            p.stil = copy.deepcopy(d["stil"])
            yeni.append(p)
        yeni[0].kirp, yeni[0].grup = k.kirp, k.grup
        i = next(i for i, x in enumerate(s.katmanlar) if x is k)
        son = i + 1 if k.kirp else grup_sonu(s.katmanlar, i)
        s.katmanlar[i:son] = [yeni[0], *s.katmanlar[i + 1:son], *yeni[1:]]  # içindeki fotoğraf kendi şeklinde kalır
        s.aktif, s.nokta = son + len(yeni) - 2, None
        self.adim()
        return yeni

    def _vektor_yaz(self, **d):
        for k in self._hedefler():
            if not k.vektor or k.vektor.get("sembol"):
                continue
            g = d.get("gecis")
            k.vektor.update({**d, "gecis": {**(k.vektor.get("gecis") or {"renk": "#ffffff", "aci": 90, "daire": False}), **g}} if g else d)
            k.oturt()
        self.s.update()
        self.bekle.start()
        self._katman_goster()

    @staticmethod
    def _profil_goster(o, profil, yassi):
        ad = "Kaligrafi ucu" if yassi is not None else next((a for a, p in egri.PROFILLER.items() if p == profil), "Elle çizilmiş" if profil else "Düzgün kalınlık")
        if o.findText(ad) < 0:
            o.addItem(ad)
        elif ad != "Elle çizilmiş" and (i := o.findText("Elle çizilmiş")) >= 0:
            o.removeItem(i)
        o.setCurrentText(ad)

    def _profil_yaz(self, ad):
        if ad != "Elle çizilmiş":
            self._vektor_yaz(profil=copy.deepcopy(egri.PROFILLER.get(ad)), yassi=egri.YASSI if ad == "Kaligrafi ucu" else None)

    def _gecis_yaz(self, **d):
        self._vektor_yaz(gecis=d)

    def _gecis_renk(self):
        r = QColorDialog.getColor(QColor(self.s.katman().vektor["gecis"]["renk"]), self, "Geçişin ikinci rengi")
        if r.isValid():
            self._gecis_yaz(renk=r.name())

    def _vektor_renk(self, alan, baslik):
        r = QColorDialog.getColor(QColor(self.s.katman().vektor[alan] or self.s.renk), self, baslik)
        if r.isValid():
            self._vektor_yaz(**{alan: r.name()})

    # --- yazının görünüşü ---

    def _yazi_uygula(self, k, d):
        """Yazının alanlarını değiştirir; ortası yerinde kalır."""
        k.yazi = {**k.yazi, **d}
        k.oturt()

    def _yazi_gor_yaz(self, f):
        """Seçili yazılara f(yazı) alanlarını yazar."""
        for x in self._hedefler():
            if x and x.yazi:
                self._yazi_uygula(x, f(x.yazi))
        self.s.update()
        self.bekle.start()
        self._katman_goster()

    def efekt_sec(self, tur):
        self._yazi_gor_yaz(lambda y: {"efekt": tur and yaziefekt.yeni(tur, y["renk"])})

    def _efekt_ayarla(self, alan, v):
        """Kaydırıcı yalnız aynı efekti taşıyan yazılara işler."""
        tur = self.efekt_kurulu
        self._yazi_gor_yaz(lambda y: {"efekt": {**y["efekt"], alan: v}} if (y.get("efekt") or {}).get("tur") == tur else {})

    def _efekt_rengi(self, alan, ad):
        r = QColorDialog.getColor(QColor(self.s.katman().yazi["efekt"][alan]), self, ad)
        if r.isValid():
            self._efekt_ayarla(alan, r.name())

    def _yazi_kenar_rengi(self):
        r = QColorDialog.getColor(QColor(self.s.katman().yazi.get("kenar_renk", "#000000")), self, "Dış çizginin rengi")
        if r.isValid():
            self._yazi_gor_yaz(lambda y: {"kenar_renk": r.name()})

    def _yazi_gor_goster(self, k):
        y = k and k.yazi
        self.yazi_gor_panel.setVisible(bool(y))
        if not y:
            return
        self.yazi_gor_panel.setEnabled(not k.kilit)
        self._efekt_goster(y.get("efekt"))
        cizgili = self.efekt_kurulu not in ("bos", "kayik")  # içi boş yazı zaten çizgiden ibaret
        self.yazi_kenar.yaz(y.get("kenar", 0))
        self.yazi_kenar.setVisible(cizgili)
        self.yazi_kenar_renk.setVisible(cizgili and bool(y.get("kenar")))
        self.yazi_kenar_renk.setIcon(tema.renk_simgesi(y.get("kenar_renk", "#000000")))
        self.yazi_golge.setChecked(bool(y.get("golge")))
        self.yazi_golge.setVisible(self.efekt_kurulu in (None, "gecis"))

    def _efekt_goster(self, e):
        """Seçili yazının efekti ve yalnız o efektin ayarları."""
        tur = e["tur"] if e else None
        self.efekt_tur.setCurrentIndex(self.efekt_tur.findData(tur))
        if self.efekt_kurulu != tur:
            d = self.efekt_panel.layout()
            while d.count():
                o = d.takeAt(0).widget()
                o.hide()
                o.deleteLater()
            self.efekt_kurulu, self.efekt_kutu = tur, {}
            for a, ad, _ in yaziefekt.TURLER[tur][1] if tur else ():
                b = self.efekt_kutu[a] = QPushButton(f" {ad}")
                b.clicked.connect(lambda _, a=a, ad=ad: self._efekt_rengi(a, ad))
                d.addWidget(b)
            for a, ad, az, cok, ilk in yaziefekt.TURLER[tur][2] if tur else ():
                b = self.efekt_kutu[a] = Kaydirici(ad, az, cok, 1, ilk, arac=True)
                b.degisti.connect(lambda v, a=a: self._efekt_ayarla(a, v))
                d.addWidget(b)
        self.efekt_panel.setVisible(bool(tur))
        for a, b in self.efekt_kutu.items():
            b.yaz(e[a]) if isinstance(b, Kaydirici) else b.setIcon(tema.renk_simgesi(e[a]))

    # --- ayar katmanı ve efektler ---

    def ayar_ekle(self, tur):
        s = self.s
        self._bekleyeni_yaz()
        k = Katman(efekt.AYARLAR[tur][0], s.w / 2, s.h / 2)
        k.ayar = efekt.ayar(tur, s.w, s.h)
        if s.secim is not None:
            k.maske = maske_resmi(s.secim)
            s.sec(None)
        self.katman_ekle(k)

    def _ayar_goster(self, k):
        d, tur = self.ayar_ic, k and k.ayar and k.ayar["tur"]
        self.ayar_panel.setVisible(bool(tur))
        if not tur:
            return
        bolum = self.ayar_bolum.get(tur, 0)
        if self.ayar_kurulu != (tur, bolum):
            while d.count():
                o = d.takeAt(0).widget()
                o.hide()
                o.deleteLater()
            self.ayar_kurulu, self.ayar_kutulari = (tur, bolum), {}
            alanlar = efekt.AYARLAR[tur][1]
            if tur in ulgenpanel.AYAR_BOLUM:
                c = QComboBox()
                c.addItems(ulgenpanel.AYAR_BOLUM[tur])
                c.setCurrentIndex(bolum)
                c.setAccessibleName("Ayarın bölümü")
                c.activated[int].connect(lambda i: (self.ayar_bolum.update({tur: i}), self._ayar_goster(self.s.katman())))
                d.addWidget(c)
                alanlar = alanlar[3 * bolum:3 * bolum + 3]
            for alan, ad, az, cok, sifir in alanlar:
                b = self.ayar_kutulari[alan] = Kaydirici(ad, az, cok, 1, sifir)
                b.degisti.connect(lambda v, a=alan: self._ayar_yaz(a, v))
                d.addWidget(b)
            for alan, ad in (("koyu", "Koyu yerler"), ("acik", "Açık yerler")) if tur == "gradyan" else ():
                b = self.ayar_kutulari[alan] = QPushButton(ad)
                b.clicked.connect(lambda _, a=alan, t=ad: self._ayar_renk(a, t))
                d.addWidget(b)
            self._ayar_ek_kur(tur, d)
        for alan, b in self.ayar_kutulari.items():
            if alan == "egri":
                b.ayarla(k.ayar["egri"][ulgenpanel.EGRI_KANAL[bolum]], ulgenpanel.EGRI_KANAL[bolum])
            else:
                b.yaz(k.ayar[alan]) if isinstance(b, Kaydirici) else b.setIcon(tema.renk_simgesi(k.ayar[alan]))

    def _ayar_yaz(self, alan, v):
        self.s.katman().ayar[alan] = v
        self.s.update()
        self.bekle.start()

    def _ayar_renk(self, alan, baslik):
        r = QColorDialog.getColor(QColor(self.s.katman().ayar[alan]), self, baslik)
        if r.isValid():
            self._ayar_yaz(alan, r.name())
            self._katman_goster()

    def efektler(self):
        k = self.s.katman()
        if k.ayar:
            return
        self._bekleyeni_yaz()
        once, hepsi = k.stil, [(x, x.stil) for x in self._hedefler() if not x.ayar]

        def dene(d):
            for x, _ in hepsi:
                x.stil = copy.deepcopy(d) if any(e["ac"] for e in d.values()) else None
            self.s.update()
        p = EfektPenceresi(self, efekt.stil(once), dene)
        if p.exec_() == QDialog.Accepted:
            if any(x.stil != eski for x, eski in hepsi):
                self.adim()
        else:
            for x, eski in hepsi:
                x.stil = eski
            self.s.update()

    def filtreler(self):
        k = self.s.katman()
        if not k or not k.im or k.ayar:
            self.statusBar().showMessage("Filtre resme eklenir. Yazıyı ya da şekli önce Katman > Resme çevir ile resme çevir.", 6000)
            return
        self._bekleyeni_yaz()
        hepsi = [(x, x.suzgec) for x in self._hedefler() if x.im]

        def dene(d):
            for x, _ in hepsi:
                x.suzgec = copy.deepcopy(suzgec.acik(d))
            self.s.update()
        p = ulgenpanel.FiltrePenceresi(self, suzgec.oku(k.suzgec, max(k.im.width(), k.im.height()) / 1600), dene, k)
        if p.exec_() == QDialog.Accepted:
            if any(x.suzgec != eski for x, eski in hepsi):
                self.adim()
        else:
            for x, eski in hepsi:
                x.suzgec = eski
            self.s.update()

    def sinirla(self):
        """Katmanın kendi ya da altındakilerin parlaklığına göre gizlenen yerleri."""
        k = self.s.katman()
        self._bekleyeni_yaz()
        once = k.sinir

        def dene(d):
            k.sinir = d
            self.s.update()
        p = sinir.SinirPenceresi(self, once, bool(k.ayar), dene)
        tamam = p.exec_() == QDialog.Accepted
        p.bekle.stop()
        dene(p.deger() if tamam else once)
        if k.sinir != once:
            self.adim()

    def secim_icerik(self):
        """Seçili nesneyi siler, yerini çevresine göre doldurur."""
        alan = self._secili_alan()
        if not alan:
            return
        k = alan[0]
        if self.s.hedef(k) is not k.im:
            self.statusBar().showMessage("Bu işlem maskede çalışmaz. Maskeyi boya düğmesini kapat.", 6000)
            return
        m = (cv2.dilate(k.yerel(self.s.secim), np.ones((5, 5), np.uint8)) > 40).astype(np.uint8) * 255
        if m.all():
            self.statusBar().showMessage("Her yer seçili; çevresinden örnek alınacak yer kalmadı.", 6000)
            return
        if self._dene("Doldurulamadı", lambda: zeka.nesne_sil(dizi(k.im)[:, :k.im.width()], m)):
            k.bagli = None
            k.degisti()
            self.adim()

    # --- katman maskesi ---

    def maske_ekle(self):
        k = self.s.katman()
        if not k.im and not k.ayar:
            self.statusBar().showMessage("Yazıya ve şekle maske eklenmez. Önce Katman > Resme çevir.", 6000)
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
                                    "Seçim araçlarıyla konuyu seçip Bir yerini gizle'ye basabilirsin.")
            return
        k.maske = maske_resmi(bulunan[0])
        k.degisti()
        self.adim()
        self.bildir("✓ Arka plan gizlendi. Saydam kaydetmek için PNG seç. Saçta pürüz kaldıysa: Katman > Maske > Saç kenarını incelt")

    def cift_pozlama(self, yol=None):
        """Seçili fotoğraftaki kişinin silüeti içinde ikinci fotoğraf. Hepsi bilinen parçalar: maske, kırpılı siyah beyaz ayarı, kırpılı "Ekran (aç)" katmanı."""
        s, k = self.s, self.s.katman()
        if not k or not k.im or not k.gorunuyor() or s.klasor:
            self.statusBar().showMessage("Önce kişinin olduğu görünür fotoğrafı seç.", 6000)
            return
        if k.kirp or k.kilit:
            self.statusBar().showMessage("Katman kilitli. Kilidi açmak için Ctrl+Alt+L." if k.kilit else "Bu katman alttakine kırpılı. Önce Katman > Alttakine kırp ile çöz.", 6000)
            return
        yol = yol or self._resim_sor("Silüetin içinde görünecek fotoğraf")
        if not yol:
            return
        self._bekleyeni_yaz()
        im, m = [], []

        def hazirla():
            im.append(resim_oku(yol))
            a = dizi(k.im)[:, :k.im.width()]
            if not k.maske and a[..., 3].min() == 255:  # arka planı daha silinmemiş
                m.append(arkaplan.konu_maskesi(cv2.cvtColor(a, cv2.COLOR_BGRA2RGB)))
        if not self._dene("Çift pozlama yapılamadı", hazirla):
            return
        if m and m[0] is not None:
            k.maske = maske_resmi(m[0])
            k.degisti()
        if not any(x.gorunuyor() and not x.ayar for x in s.katmanlar[:s.aktif]):  # silüetin arkası boş kalmasın
            zemin = Katman("Zemin", s.w / 2, s.h / 2, bos(s.w, s.h))
            zemin.im.fill(QColor("#f1eee8"))
            zemin.klasor = k.klasor
            s.katmanlar.insert(s.aktif, zemin)
            s.aktif += 1
        # Ekran karışımında ikinci fotoğraf kişinin koyu yerlerinde görünür: ten koyulaştırılır, orta tonlar kısılır
        ayarlar = [Katman(ad, s.w / 2, s.h / 2) for ad in ("Siyah beyaz", "Kişinin koyuluğu")]
        ayarlar[0].ayar = efekt.ayar("sb", s.w, s.h, {"kirmizi": 15, "sari": 40})
        ayarlar[1].ayar = efekt.ayar("seviye", s.w, s.h, {"koyu_uc": 12, "orta_ton": -45, "acik_uc": 245})
        r = k.matris().mapRect(k.dolu_yer())
        foto = Katman(Path(yol).stem, r.center().x(), r.center().y(), im[0])
        foto.olcek, foto.karisim = max(r.width() / im[0].width(), r.height() / im[0].height()), "Ekran (aç)"
        for x in (*ayarlar, foto):
            x.kirp, x.klasor = True, k.klasor
        son = grup_sonu(s.katmanlar, s.aktif)
        s.katmanlar[son:son] = [*ayarlar, foto]
        s.aktif, s.birlikte = son + 2, []
        self.adim()
        self._arac("tasi")
        self.bildir("Bu fotoğrafta kişi bulunamadı, ikinci fotoğraf hepsinin üstünde görünüyor. Kişiyi seçip Bir yerini gizle'ye basabilirsin." if m and m[0] is None
                    else "✓ Sürükleyerek ikinci fotoğrafın yerini, köşesinden çekerek boyunu ayarla")

    def sac_incelt(self):
        """Maskenin kenarındaki saç, tüy gibi ince yerleri fotoğrafın renginden bulur."""
        k = self.s.katman()
        if not k.im or not k.maske:
            self.statusBar().showMessage("Bu, maskesi olan resim katmanında çalışır. Önce Arka planı sil ya da Bir yerini gizle.", 6000)
            return
        self._bekleyeni_yaz()
        im, maske, bagli = k.im, k.maske, k.bagli
        w = im.width()
        a = dizi(im.convertToFormat(QImage.Format_ARGB32))[:, :w]
        renk, alfa, m = a[..., :3].copy(), a[..., 3:].copy(), dizi(maske)[:, :w].copy()

        def dene(r, guc, temizle):
            def f():
                yeni, temiz = sac.incelt(renk, m, r, guc, temizle)
                k.im, k.bagli = im, bagli
                if temiz is not None:
                    k.im, k.bagli = QImage(im), None
                    b = dizi(k.im)[:, :w]
                    b[..., :3] = temiz if alfa.min() == 255 else (temiz.astype(np.uint16) * alfa + 127) // 255
                k.maske = maske_resmi(yeni)
                k.degisti()
                self.s.update()
            self._dene("Saç kenarı inceltilemedi", f)
        p = sac.SacPenceresi(self, sac.genislik(*k.boyut()), not bagli, bool(bagli), dene)
        p.uygula()
        if p.exec_() == QDialog.Accepted:
            if p.bekle.isActive():
                p.uygula()
            self.adim()
        else:
            p.bekle.stop()
            k.im, k.maske, k.bagli = im, maske, bagli
            k.degisti()
            self.s.update()

    def _maskeyi_boya(self, ac):
        self.s.maskede = self.s.aktif if ac else None
        self.maske_boya.setChecked(ac)
        if ac:
            if self.s.arac not in ("firca", "silgi", "gecis"):
                self._arac("silgi")
            self.statusBar().showMessage("Maske boyanıyor. Silgi: gizler · Fırça: geri getirir · Geçiş: yavaşça gizler", 10000)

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
        if not self.CIZIM and self._psd_mi(yol):
            self._dene("Eklenemedi", lambda: self._psd_ekle(yol)) if self.s.w else self.proje_yukle(yol)
            return

        def ekle():
            im = resim_oku(yol)
            if not self.s.w:
                self.resimden_ac(im, Path(yol).name, yol)
                return
            self.resim_koy(im, Path(yol).stem)
        self._dene("Eklenemedi", ekle)

    # --- seçim işlemleri ---

    def secim_yap(self, m):
        self._bekleyeni_yaz()
        self.s.sec(m)
        self.adim()

    def secim_duzelt(self):
        self._bekleyeni_yaz()
        p = SecimPenceresi(self, self.s)
        if p.exec_() == QDialog.Accepted:
            p.uygula()
            if self.s.secim is not p.once:
                self.adim()
        else:
            p.bekle.stop()
            self.s.sec(p.once)

    def renk_araligi(self):
        self._arac("degnek")
        self.bitisik.setChecked(False)
        self.statusBar().showMessage("Bir renge tıkla, resimdeki bütün benzerleri seçilsin. Az ya da çok seçerse Tolerans'ı değiştirip yeniden tıkla.")

    def _secili_alan(self, kilide_uy=True):
        """(katman, katman koordinatında maske, dolu dilim); işlem yapılamıyorsa None."""
        self._bekleyeni_yaz()
        k = self.s._boyanabilir(kilide_uy)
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
            if self.s.hedef(k) is k.im:
                k.bagli = None
            a = dizi(self.s.hedef(k))[d]
            a[:] = carp(a, 255 - m)
            k.degisti()
            self.adim()

    def secim_doldur(self):
        alan = self._secili_alan()
        if alan:
            k, m, d = alan
            r = self.s.renk
            if self.s.hedef(k) is k.im:
                k.bagli = None
            a = dizi(self.s.hedef(k))[d]
            dolgu = np.full_like(a, (r.blue(), r.green(), r.red(), 255) if a.ndim == 3 else 255)
            a[:] = carp(a, 255 - m) + carp(dolgu, m)
            k.degisti()
            self.adim()

    def secimden_katman(self, kes=False):
        """Seçili alanı kendi boyunda yeni katman yapar; ekrandaki yeri değişmez."""
        alan = self._secili_alan(kilide_uy=kes)
        if not alan:
            return
        k, m, d = alan
        if not k.im:
            self.statusBar().showMessage("Ayar katmanından parça alınmaz. Bir resim katmanı seç.", 6000)
            return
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
        y.maske, y.bagli, y.kilit = None, None, False
        y.degisti()
        if kes:
            k.bagli = None
            a[:] = carp(a, 255 - m)
            k.degisti()
        self.s.sec(None)
        self.katman_ekle(y)
        self._arac("tasi")

    def cogalt(self):
        if self.s.secim is not None:
            self.secimden_katman()
            return
        if self.s.klasor:
            return self._klasor_cogalt()
        k = self.s.katman().kopya()
        k.ad += " kopya"
        k.bagli = None
        if not self.CIZIM:
            k.kilit = False
        self.katman_ekle(k)

    def sil(self):
        if self.s.birlikte:
            return self._klasor_sil()
        if len(self.s.katmanlar) <= self.s.en_az:
            self.statusBar().showMessage("Son katman silinemez.", 5000)
            return
        if not self.CIZIM and self._kilitli_mi():
            return
        self._bekleyeni_yaz()
        if not self.s.katman().kirp:
            self._grubu_coz()  # tabanı gidenler daha alttakine kırpılıp kaybolmasın
        del self.s.katmanlar[self.s.aktif]
        self.s.aktif = max(0, self.s.aktif - 1)
        self.adim()

    def _grubu_coz(self):
        """Seçili katmanı ve üstündeki kırpılıları serbest bırakır."""
        s = self.s
        for k in s.katmanlar[s.aktif:grup_sonu(s.katmanlar, s.aktif)]:
            k.kirp = False

    def alttakine_kirp(self):
        s, k = self.s, self.s.katman()
        self._bekleyeni_yaz()
        if k.kirp:
            self._grubu_coz()
        elif taban(s.katmanlar, s.aktif) is None:
            self.e_kirp.setChecked(False)
            self.statusBar().showMessage("Altında kırpılacak resim, yazı ya da şekil yok. Ayar katmanına da kırpılmaz.", 6000)
            return
        else:
            k.kirp = True
        self.adim()

    def sirala(self, yon):
        """Kırpılı katman grubu içinde yer değiştirir, sınırdan çıkınca serbest kalır; taban, kırpılılarıyla birlikte taşınır."""
        self._bekleyeni_yaz()
        if self._klasor_sirala(yon):
            return
        s, i, L = self.s, self.s.aktif, self.s.katmanlar
        j = i + yon
        if not 0 <= j < len(L):
            return
        if L[i].kirp and (L[j].kirp or yon < 0):
            L[i].kirp = L[j].kirp
            L[i], L[j] = L[j], L[i]
        else:
            L[i].kirp = False
            son = grup_sonu(L, i)
            if yon > 0:
                if son == len(L):
                    return
                n = grup_sonu(L, son)
                L[i:n] = L[son:n] + L[i:son]
                j = i + n - son
            else:
                while L[j].kirp:
                    j -= 1
                L[j:son] = L[i:son] + L[j:i]
        s.aktif = j
        self.adim()

    def alta_birlestir(self):
        s = self.s
        if s.birlikte:
            return self._secileni_birlestir()
        if s.aktif < 1:
            self.statusBar().showMessage("Bunun altında katman yok.", 5000)
            return
        if s.katmanlar[s.aktif - 1].kilit or self._kilitli_mi():
            self.statusBar().showMessage("Kilitli katman birleştirilmez. Kilidi açmak için Ctrl+Alt+L.", 6000)
            return
        self._bekleyeni_yaz()
        ust, alt = s.katmanlar[s.aktif], s.katmanlar[s.aktif - 1]
        if alt.ayar:
            self.statusBar().showMessage("Ayar katmanının üstüne birleştirilmez. Önce onu alttaki resimle birleştir.", 6000)
            return
        if not (ust.gorunur and alt.gorunur):
            self.statusBar().showMessage("Gizli katman birleştirilemez. Önce görünür yap.", 5000)
            return
        if not ust.kirp and (alt.kirp or grup_sonu(s.katmanlar, s.aktif) > s.aktif + 1):
            self.statusBar().showMessage("Burada kırpılı katman var. Önce onu seçip altındakiyle birleştir ya da kırpmasını kaldır.", 6000)
            return
        k = Katman(alt.ad, s.w / 2, s.h / 2)
        k.karisim, k.kirp, k.klasor = alt.karisim, alt.kirp, alt.klasor
        a, ust = alt.kopya(), ust.kopya()
        a.karisim, a.klasor, ust.klasor = "Normal", None, None
        if ust.kirp and not alt.kirp:  # efekt ve opaklık gruba uygulanır; pişirilirse kalan kırpılılar gölgeye de taşar
            k.stil, k.sinir, k.opaklik, a.stil, a.sinir, a.opaklik = alt.stil, alt.sinir, alt.opaklik, None, None, 1.0
        k.im = birlestir([a, ust], s.w, s.h)
        s.katmanlar[s.aktif - 1:s.aktif + 1] = [k]
        s.aktif -= 1
        self.adim()

    def _secileni_birlestir(self):
        """Klasörü ya da listede seçilen katmanları tek resim yapar."""
        s = self.s
        if self._kilitli_mi():
            return
        self._bekleyeni_yaz()
        L = [k for k in s.birlikte if k.gorunuyor()]
        if not any(not k.ayar for k in L):
            self.statusBar().showMessage("Seçilenlerde görünen resim, yazı ya da şekil yok.", 5000)
            return
        ust, bilgi = s.birlikte[-1], L[0].klasor
        yeni = Katman(bilgi["ad"] if s.klasor else ust.ad, s.w / 2, s.h / 2)
        if s.klasor:  # klasörün opaklığı ve karışımı yeni katmanda sürer
            yeni.opaklik, yeni.karisim = bilgi["opaklik"], "Normal" if bilgi["karisim"] == klasor.GECIRGEN else bilgi["karisim"]
            L = [k.kopya() for k in L]
            for k in L:
                k.klasor = None
        else:
            yeni.klasor = ust.klasor
        yeni.im = birlestir(L, s.w, s.h)
        giden = {id(k) for k in s.birlikte}
        yer = next(i for i, k in enumerate(s.katmanlar) if k is ust)
        s.katmanlar[yer] = yeni
        s.katmanlar = [k for k in s.katmanlar if id(k) not in giden]
        klasor.duzelt(s.katmanlar)
        s.klasor, s.birlikte, s.aktif = None, [], next(i for i, k in enumerate(s.katmanlar) if k is yeni)
        self.adim()

    def resme_cevir(self):
        k = self.s.katman()
        if k.im or k.ayar:
            self.statusBar().showMessage("Ayar katmanı resme çevrilmez; alttakiyle birleştir." if k.ayar else "Bu zaten bir resim katmanı.", 5000)
            return
        d = k.kopya()
        d.opaklik, d.karisim, d.gorunur, d.stil, d.sinir, d.klasor = 1.0, "Normal", True, None, None, None  # efekti canlı kalır; gölgesine de kırpılmasın
        k.im, k.yazi, k.vektor = birlestir([d], self.s.w, self.s.h), None, None
        k.x, k.y, k.olcek, k.aci, k.pers = self.s.w / 2, self.s.h / 2, 1.0, 0.0, None
        self.adim()

    def yuzeye_uydur(self):
        """Seçili katmanın, alttakilerin kırışığını ve gölgesini taşıyan resmini üstüne koyar; aslı gizlenir."""
        from mockup import Yuzey
        s, k = self.s, self.s.katman()
        alt = [x for x in s.katmanlar[:s.aktif] if x.gorunuyor()]
        if k.ayar or not alt or not k.gorunuyor():
            self.statusBar().showMessage("Ayar katmanı uydurulmaz." if k.ayar else "Önce katmanı görünür yap." if not k.gorunuyor() else "Altında uyacağı bir fotoğraf yok.", 6000)
            return
        self._bekleyeni_yaz()
        d = k.kopya()
        d.opaklik, d.karisim, d.stil, d.sinir, d.klasor, d.kirp = 1.0, "Normal", None, None, None, False
        yuzey = []
        if not self._dene("Uydurulamadı", lambda: yuzey.append(Yuzey(dizi(birlestir([d], s.w, s.h))[:, :s.w], dizi(birlestir(alt, s.w, s.h))[:, :s.w]))):
            return
        y, x = yuzey[0].yer
        yeni = k.kopya()
        yeni.ad, yeni.yazi, yeni.vektor, yeni.maske, yeni.bagli, yeni.pers, yeni.suzgec, yeni.olcek, yeni.aci = f"{k.ad} (uydurulmuş)", None, None, None, None, None, None, 1.0, 0.0
        yeni.gorunur = True

        def dene(im):
            yeni.im, yeni.x, yeni.y = im, x.start + im.width() / 2, y.start + im.height() / 2
            yeni.degisti()
            s.update()
        eski, sira = s.katmanlar, s.aktif
        s.katmanlar = [*eski[:sira + 1], yeni, *eski[sira + 1:]]
        s.aktif, k.gorunur = sira + 1, False
        if YuzeyPenceresi(self, yuzey[0], dene).exec_() == QDialog.Accepted:
            self.adim()
        else:
            s.katmanlar, s.aktif, k.gorunur = eski, sira, True
            self._yenile()

    def kukla_buk(self):
        """Seçili katmanın iğnelerle bükülmüş resmini üstüne koyar; aslı gizlenir."""
        import bukme
        s, k = self.s, self.s.katman()
        if k.ayar or not k.gorunuyor():
            self.statusBar().showMessage("Ayar katmanı bükülmez." if k.ayar else "Önce katmanı görünür yap.", 6000)
            return
        self._bekleyeni_yaz()
        yerinde, hazir = bool(k.im and not k.pers), []  # kendi pikselinde bükülürse küçültülmüş fotoğrafın ayrıntısı kaybolmaz
        T = k.matris() if yerinde else QTransform()

        def hazirla():
            if yerinde:
                a = dizi(k.im)[:, :k.im.width()]
                a = carp(a, dizi(k.maske)[:, :k.im.width()]) if k.maske else a
            else:
                d = k.kopya()
                d.opaklik, d.karisim, d.stil, d.sinir, d.klasor, d.kirp = 1.0, "Normal", None, None, None, False
                a = dizi(birlestir([d], s.w, s.h))[:, :s.w]
            hazir.append(bukme.Kukla(a))
            oteki = [x.kopya() for x in s.katmanlar]
            oteki[s.aktif].gorunur = False
            o = min(1.0, 1200 / max(s.w, s.h))
            arka = bos(max(1, round(s.w * o)), max(1, round(s.h * o)))
            katmanlari_ciz(arka, oteki, QTransform.fromScale(o, o), None, lambda _: o)
            hazir.extend((arka, QTransform.fromScale(1 / o, 1 / o) * T.inverted()[0]))
        if not self._dene("Bükülemedi", hazirla):
            return
        kukla, sonuc = hazir[0], []
        if bukme.BukmePenceresi(self, *hazir).exec_() != QDialog.Accepted or not any((abs(a - b) > 0.01).any() for a, b in kukla.igneler) \
                or not self._dene("Bükülemedi", lambda: sonuc.append(kukla.sonuc())):
            return
        a, (x, y) = sonuc[0]
        yeni = k.kopya()
        yeni.ad, yeni.yazi, yeni.vektor, yeni.maske, yeni.bagli, yeni.pers = f"{k.ad} (bükülmüş)", None, None, None, None, None
        if not yerinde:
            yeni.olcek, yeni.aci, yeni.suzgec = 1.0, 0.0, None  # filtreleri resme işledi
        h, w = a.shape[:2]
        yeni.im = QImage(a.tobytes(), w, h, w * 4, BICIM).copy()
        q = T.map(QPointF(x + w / 2, y + h / 2))
        yeni.x, yeni.y = q.x(), q.y()
        yeni.degisti()
        s.katmanlar = [*s.katmanlar[:s.aktif + 1], yeni, *s.katmanlar[s.aktif + 1:]]
        s.aktif, k.gorunur = s.aktif + 1, False
        self.adim()
        self.bildir("✓ Bükülmüş hâli yeni katmanda; aslı altında gizli duruyor")

    def ayna(self, yatay):
        k = self.s.katman()
        if k.vektor:
            i = 0 if yatay else 1
            vektor_aynala(k.vektor, i, k.boyut()[i])
            k.vektor.pop("parcalar", None)  # parçalar aynalanmadı; geri ayrılınca ters dururdu
            self.adim()
            return
        if not k.im:
            self.statusBar().showMessage("Ayar katmanı çevrilmez." if k.ayar else "Önce yazıyı resme çevir.", 5000)
            return
        k.im, k.bagli = k.im.mirrored(yatay, not yatay), None
        k.maske = k.maske and k.maske.mirrored(yatay, not yatay)
        k.degisti()
        self.adim()

    def konum_sifirla(self):
        k = self.s.katman()
        k.x, k.y, k.olcek, k.aci, k.pers = self.s.w / 2, self.s.h / 2, 1.0, 0.0, None
        self.adim()

    def _kose_kipi(self, ac):
        """Açıkken taşıma aracının köşeleri boyutlandırmaz, tek tek çekilir."""
        if ac and self.s.arac != "tasi":
            self._arac("tasi")
        self.s.kose_kipi = ac
        self.e_kose.setChecked(ac)
        self.kose_ac.setChecked(ac)
        self.statusBar().showMessage(KOSE_IPUCU if ac else IPUCU["tasi"])
        self.s.update()

    def perspektif_sifirla(self):
        self.s.katman().pers = None
        self.adim()

    def _yazi_tikla(self, q):
        for i in reversed(range(len(self.s.katmanlar))):
            k = self.s.katmanlar[i]
            if k.yazi and k.gorunuyor() and k.isabet(q, 0):
                self.s.aktif = i
                self._yazi_duzenle(k)
                return
        d = YaziPenceresi(self, {"metin": dil.c("Yazı"), "font": "Segoe UI", "boy": max(12, round(self.s.h / 12)),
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
        if k.kilit and not self.CIZIM:
            self.statusBar().showMessage("Katman kilitli. Kilidi açmak için Ctrl+Alt+L.", 6000)
            return
        d = YaziPenceresi(self, k.yazi)
        if d.exec_() == QDialog.Accepted and d.deger()["metin"]:
            k.yazi = {**k.yazi, **d.deger()}
            k.oturt()
            k.ad = k.yazi["metin"].split("\n")[0][:24]
            self.adim()

    def _cevrilmez(self, k):
        """Yazı şekle çevrilemiyorsa nedeni."""
        return "Yazı kilitli. Önce Katman menüsünden kilidini aç." if k.kilit else ""

    def yaziyi_cevir(self):
        """Seçili yazıları, harflerinin noktaları düzenlenebilen şekillere çevirir. Efekti olan yazı birkaç şekil olur."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()
        L, s, yeni, kayip = [k for k in self._hedefler() if k and k.yazi], self.s, [], False
        neden = "Önce bir yazı seç." if not L else next(filter(None, map(self._cevrilmez, L)), "")
        if neden:
            s.mesaj.emit(neden)
            return
        for k in L:
            p = yazidan_sekil(k)
            if not p:
                continue
            isik = yaziefekt.stil(k.yazi, k.olcek)
            if k.stil or isik and not self.CIZIM:  # en alttaki parçanın çevresi hepsininkidir
                d = efekt.stil(k.stil)
                for tur, alan in isik.items() if not self.CIZIM else ():
                    if not d[tur]["ac"]:
                        d[tur] = {**alan, "ac": True}
                p[0].stil = efekt.stil(d)
            kayip = kayip or bool(self.CIZIM and isik)
            if self.CIZIM and len(p) > 1 and not k.grup:
                no = max(x.grup for x in s.katmanlar) + 1
                for x in p:
                    x.grup = no
            i = next(i for i, x in enumerate(s.katmanlar) if x is k)
            s.katmanlar[i:i + 1] = p
            yeni += p
        if not yeni:
            s.mesaj.emit("Yazıda çizilecek harf yok.")
            return
        s.aktif = next(i for i, x in enumerate(s.katmanlar) if x is yeni[-1])
        if self.CIZIM:
            s.ek = yeni if len(yeni) > 1 else []
        self.adim()
        s.mesaj.emit("Yazı şekle çevrildi." + (" Bulanık gölge ve ışık şekle geçmez." if kayip else "")
                     + (" Noktalarını Kalem ile düzenleyebilirsin; geri almak için Ctrl+Z." if self.CIZIM else " Geri almak için Ctrl+Z."))

    def yenilikler(self):
        from egitim import yenilik_studyo
        yenilik_studyo(self)

    def egitim(self):
        from egitim import studyo_egitimi
        studyo_egitimi(self)

    def belge_birak(self):
        """Belgeyi sormadan boşaltır. Geçmiş yüzlerce MB tutabilir."""
        self.kurtarma_sil()
        self.s.sec(None)
        self.s.w = self.s.h = 0
        self.s.katmanlar, self.gecmis, self.sira, self.kayitli = [], [], 0, 0
        self.setWindowTitle(self.AD)
        self._yenile()

    def belgeyi_kapat(self):
        if self.birakilabilir():
            self.belge_birak()
            self.bolume_git.emit(-1)

    def closeEvent(self, e):
        if self.modulu_kapat and e.spontaneous():  # pencerenin çarpısı yalnız bu modülü kapatır; Çıkış bütün Tayf'ı
            e.ignore()
            self.modulu_kapat()
        elif self.uygulamayi_kapat:
            e.setAccepted(self.uygulamayi_kapat())
        elif self.birakilabilir():
            self.belge_birak()
            e.accept()
        else:
            e.ignore()
