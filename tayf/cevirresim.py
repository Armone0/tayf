# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Alaz'ın raflarındaki küçük resimler: dosyanın ilk sayfası, ilk karesi ya da ses dalgası. Arka planda çıkarılır."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPainter

import belgeoku
import belgeyaz
import cevir
import dosya
import pdf
import video

KUCUK = 320  # ekranda 150 piksel; yüksek çözünürlüklü ekranda da net
DALGA = 28  # ses dalgasının çubuğu
EN_COK_BELGE, EN_COK_SES = 8 << 20, 40 << 20  # bundan büyüğü yalnız resmi için açılmaz


def sure(sn):
    sn = max(1, round(sn))
    return f"{sn // 60} dk {sn % 60} sn" if sn >= 60 else f"{sn} sn"


def _dizi(a):
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * a.shape[2], QImage.Format_RGBA8888 if a.shape[2] == 4 else QImage.Format_RGB888).copy()


def _gorsel(yol):
    if yol.suffix.lower() in dosya.RAW:
        return _dizi(dosya.kucuk_resim(yol, KUCUK)), ""
    if yol.suffix.lower() in cevir.SVG:
        return _dizi(cevir.resim_ac(yol, KUCUK)[0]), ""
    with cevir._pillow(yol) as im:
        im.draft("RGB", (KUCUK * 2, KUCUK * 2))
        im = ImageOps.exif_transpose(im)
        saydam = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
        if im.mode.startswith("I;16"):  # 16 bitlik griyi Pillow kırparak çevirir
            im = Image.fromarray((np.asarray(im) >> 8).astype(np.uint8))
        im = im.convert("RGBA" if saydam else "RGB")
        im.thumbnail((KUCUK, KUCUK))
        return _dizi(np.array(im)), ""


def _pdf(yol):
    k = pdf.Kaynak(yol.read_bytes(), yol.name)
    return k.resim(0, KUCUK / max(1, k.boyutlar[0][0])).copy(), f"{len(k.boyutlar)} sayfa"


def _belge(yol):
    if yol.stat().st_size > EN_COK_BELGE:
        return None, ""
    L = belgeyaz.sayfalar(belgeoku.ac(yol))
    s, ciz = L[0]
    o = KUCUK / s.en
    im = QImage(KUCUK, max(1, round(min(s.boy, 2 * s.en) * o)), QImage.Format_RGB32)
    im.fill(Qt.white)
    c = QPainter(im)
    c.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    c.scale(o, o)
    ciz(c)
    c.end()
    return im, f"{len(L)} sayfa"


def _ses(yol):
    if yol.stat().st_size > EN_COK_SES:
        return None, ""
    depo = video.SesDeposu()
    try:
        x = depo.coz(yol)
        adim = max(1, math.ceil(len(x) / DALGA))
        t = np.array([np.abs(x[i:i + adim:8].astype(np.int32)).max(initial=0) for i in range(0, len(x), adim)]) / 32768
        return (t / max(t.max(initial=0), 0.02)).tolist(), sure(len(x) / video.HIZ)
    finally:
        x = None  # Windows açık dosyayı sildirmez
        depo.kapat()


def _video(yol):
    b = video.bilgi(yol)
    o = video.okuyucu_ac(yol, b, *video.sigdir(b["en"], b["boy"], KUCUK, KUCUK))
    try:
        im = o.kare(min(1, b["sure"] / 3))  # baştaki kare çoğu zaman siyahtır
        return None if im is None else _dizi(np.dstack([im[..., 2], im[..., 1], im[..., 0]])), sure(b["sure"])
    finally:
        o.kapat()


def cikar(yol):
    """(QImage, ses dalgasının 0-1 arası tepeleri ya da None; süresi ya da sayfa sayısı)."""
    yol = Path(yol)
    return {"gorsel": _gorsel, "pdf": _pdf, "belge": _belge, "ses": _ses, "video": _video}[cevir.turu(yol)](yol)
