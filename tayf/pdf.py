# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""PDF motoru: açma, sayfa resmi, yazı ve görselleri bulma, eklenenleri çizme ve kaydetme. Pencereyi bilmez.

Açılan PDF hiç değişmez. Yapılan her şey Sayfa kayıtlarında durur ve ancak yaz() çağrılınca yeni bir PDF'e işlenir.
Ölçüler punto (1/72 inç), başlangıç sayfanın göründüğü hâlinin sol üst köşesidir.
"""
import ctypes
import io
import itertools
import json
import math
import re
import threading
import zipfile
from collections import namedtuple
from functools import lru_cache

import cv2
import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as ham
from PIL import Image
from PyQt5.QtCore import QBuffer, QMarginsF, QPointF, QRectF, QSizeF, Qt
from PyQt5.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen, QTextLayout,
                         QTextOption, QTransform)

KILIT = threading.RLock()  # PDFium aynı anda iki iş parçacığından çağrılamaz
A4 = (595.0, 842.0)
KARART_DPI = 200  # karartılan sayfa bu çözünürlükte resme çevrilir
YAZI_OLCU = 100  # yazı bu boyda dizilip ölçeklenir; satırlar ekranda ve PDF'te aynı yerde kesilir
HIZALAR = {"sol": Qt.AlignLeft, "orta": Qt.AlignHCenter, "sag": Qt.AlignRight}
ISARET = ("vurgu", "alti", "ustu")

# kaynak: Kaynak ya da None (boş sayfa); no: kaynaktaki sıra; aci: eklenen dönüş; silinen: kaldırılan nesnelerin yolları; ekler: üstüne konanlar;
# form: doldurulan form alanları, sıralı (ad, değer) çiftleri. Aynı kaynağın bütün sayfalarında aynıdır, çünkü bir alan birkaç sayfada görünebilir.
Sayfa = namedtuple("Sayfa", "kaynak no en boy aci silinen ekler form", defaults=(0, frozenset(), (), ()))


class ParolaGerek(ValueError):
    pass


class Izinsiz(ValueError):
    pass


def ek(tur, x=0.0, y=0.0, en=0.0, boy=0.0, **d):
    """Sayfaya konan öğe. Noktalar ve kutular kendi kutusunun oranı olarak (0..1) durur ki taşınınca, büyüyünce değişmesin."""
    return {"tur": tur, "x": x, "y": y, "en": en, "boy": boy, "aci": 0.0, "opaklik": 1.0, **d}


def donuk_boyut(s):
    return (s.boy, s.en) if s.aci % 180 else (s.en, s.boy)


def donus(s):
    """Sayfanın kendi ölçüsünden, eklenen dönüşle göründüğü hâline."""
    return {0: QTransform(), 90: QTransform(0, 1, -1, 0, s.boy, 0), 180: QTransform(-1, 0, 0, -1, s.en, s.boy),
            270: QTransform(0, -1, 1, 0, 0, s.en)}[s.aci % 360]


# ---------- okuma ----------

def _nesneler(kap, onek=()):
    """Sayfadaki ya da bir form nesnesinin içindeki nesneler ve yolları: sayfadakiler (i,), içindekiler (i, j)."""
    ust = onek == ()
    n = ham.FPDFPage_CountObjects(kap) if ust else ham.FPDFFormObj_CountObjects(kap)
    for i in range(n):
        o = ham.FPDFPage_GetObject(kap, i) if ust else ham.FPDFFormObj_GetObject(kap, i)
        if o:
            yield (*onek, i), o


def _matris(o):
    m = ham.FS_MATRIX()
    return QTransform(m.a, m.b, m.c, m.d, m.e, m.f) if ham.FPDFPageObj_GetMatrix(o, m) else QTransform()


def _gez(sayfa, derinlik=4):
    """Bütün nesneler: (yol, nesne, nesnenin kabından sayfaya dönüşüm)."""
    def ic(kap, onek, T):
        for yol, o in _nesneler(kap, onek):
            if ham.FPDFPageObj_GetType(o) == ham.FPDF_PAGEOBJ_FORM and len(yol) < derinlik:
                if ham.FPDFPageObj_HasTransparency(o):
                    continue  # çözülünce saydamlığı ve karışımı kaybolur; içi olduğu gibi kalır
                yield from ic(o, yol, _matris(o) * T)
            else:
                yield yol, o, T
    yield from ic(sayfa, (), QTransform())


def _coz(sayfa, i):
    """i. sıradaki form nesnesinin içindekileri sayfaya çıkarır. PDFium form içindeki değişikliği kaydedemiyor, sayfadakini kaydediyor."""
    form = ham.FPDFPage_GetObject(sayfa, i)
    m = ham.FS_MATRIX()
    ham.FPDFPageObj_GetMatrix(form, m)
    ic = [ham.FPDFFormObj_GetObject(form, j) for j in range(ham.FPDFFormObj_CountObjects(form))]
    for j, o in enumerate(ic):
        if not ham.FPDFFormObj_RemoveObject(form, o):
            raise ValueError("Sayfadaki bir öğe ayrılamadı.")
        ham.FPDFPageObj_Transform(o, m.a, m.b, m.c, m.d, m.e, m.f)
        ham.FPDFPageObj_TransformClipPath(o, m.a, m.b, m.c, m.d, m.e, m.f)
        ham.FPDFPage_InsertObjectAtIndex(sayfa, o, i + 1 + j)
    ham.FPDFPage_RemoveObject(sayfa, form)
    ham.FPDFPageObj_Destroy(form)
    return len(ic)


def _kaldir(sayfa, yollar):
    """Nesneleri sayfadan çıkarır; sondan başa ki sıralar kaymasın. Form içindekiler önce sayfaya çözülür."""
    for i, g in itertools.groupby(sorted(yollar, reverse=True), lambda y: y[0]):
        g = list(g)
        if len(g[0]) > 1:
            _coz(sayfa, i)
            _kaldir(sayfa, [(i + y[1], *y[2:]) for y in g])
            continue
        o = ham.FPDFPage_GetObject(sayfa, i)
        if not ham.FPDFPage_RemoveObject(sayfa, o):
            raise ValueError("Sayfadaki bir öğe kaldırılamadı.")
        ham.FPDFPageObj_Destroy(o)


def _gorunus(sayfa):
    """PDF'in kendi koordinatından sayfanın göründüğü hâline (sol üst köşe, aşağı doğru)."""
    l, b, r, t = sayfa.get_bbox()
    return {0: QTransform(1, 0, 0, -1, -l, t), 90: QTransform(0, 1, 1, 0, -b, -l),
            180: QTransform(-1, 0, 0, 1, r, -b), 270: QTransform(0, -1, -1, 0, t, r)}[sayfa.get_rotation()]


def _metin_al(islev, *arg):
    """PDFium'un iki kez çağrılan (önce boy, sonra içerik) yazı işlevleri; boy bayttır."""
    n = islev(*arg, None, 0)
    if n <= 0:
        return b""
    t = ctypes.create_string_buffer(n)
    islev(*arg, ctypes.cast(t, ctypes.POINTER(islev.argtypes[len(arg)]._type_)), n)
    return t.raw


@lru_cache(maxsize=512)
def yazi_tipi_bul(ad, bayrak=0):
    """PDF'teki yazı tipi adına bilgisayardaki en yakın aile."""
    temiz = re.sub(r"^[A-Z]{6}\+", "", ad)
    kok = re.split(r"[-,]", temiz)[0]
    sade = re.sub(r"(PSMT|PS|MT|Bold|Italic|Oblique|Regular)+$", "", kok).replace(" ", "").lower()
    aileler = {a.replace(" ", "").lower(): a for a in QFontDatabase().families()}
    if sade in aileler:
        return aileler[sade]
    yakin = [a for a in aileler if len(sade) > 3 and (sade.startswith(a) and len(a) > 3 or a.startswith(sade))]
    if yakin:
        return aileler[min(yakin, key=lambda a: abs(len(a) - len(sade)))]
    if bayrak & 1 or "courier" in sade or "mono" in sade:
        return "Courier New"
    return "Times New Roman" if bayrak & 2 or "times" in sade or "serif" in sade.replace("sansserif", "") else "Arial"


class Kaynak:
    """Açılmış bir PDF. İçindeki hiçbir şey değişmez; adımlar arasında paylaşılır."""

    def __init__(self, bayt, ad="belge", parola=None):
        self.bayt, self.ad, self.parola = bytes(bayt), ad, parola
        with KILIT:
            self.pdf = self.ac()
            ham.FPDF_GetDocPermissions.restype = ctypes.c_ulong
            izin = ham.FPDF_GetDocPermissions(self.pdf) & 0xFFFFFFFF
            self.sifreli = ham.FPDF_GetSecurityHandlerRevision(self.pdf) != -1
            if self.sifreli and not izin & 8:
                self.pdf.close()
                raise Izinsiz("Bu PDF'in sahibi değiştirilmesini kapatmış. Sahip parolasını biliyorsan onunla açabilirsin.")
            self.boyutlar = [self.pdf.get_page_size(i) for i in range(len(self.pdf))]
        if not self.boyutlar:
            raise ValueError("Bu PDF'te sayfa yok.")
        self._yazi, self._resim, self._harf, self._alan = {}, {}, {}, {}
        self._dolu = None  # (form değerleri, o değerlerle doldurulmuş kopya)

    def __del__(self):
        if getattr(self, "pdf", None):
            with KILIT:  # çöp toplayıcı, başka iş parçacığı PDFium'dayken kapatmasın
                self.pdf.close()
                if getattr(self, "_dolu", None):
                    self._dolu[1].close()

    def ac(self):
        """Aynı dosyanın bağımsız bir kopyası; kaydederken bu değiştirilir."""
        try:
            pdf = pdfium.PdfDocument(self.bayt, password=self.parola)
        except pdfium.PdfiumError as e:
            if getattr(e, "err_code", None) == ham.FPDF_ERR_PASSWORD or "password" in str(e).lower():
                raise ParolaGerek("Parola yanlış." if self.parola else "Bu PDF parolalı.") from e
            raise ValueError("Dosya açılamadı: PDF değil ya da bozuk.") from e
        pdf.init_forms()
        return pdf

    def sayfalar(self):
        return [Sayfa(self, i, w, h) for i, (w, h) in enumerate(self.boyutlar)]

    @property
    def formlu(self):
        return bool(self.pdf.formenv)

    def alanlar(self, no):
        """Sayfadaki doldurulabilir form alanları: ad, tur (yazi, onay, tek, acilir, liste), kutu, dosyadaki deger, secenekler, cikti, cok, en_cok."""
        if no not in self._alan:
            with KILIT:
                s = self.pdf[no]
                try:
                    self._alan[no] = _alanlari_oku(self.pdf, s) if self.formlu else []
                finally:
                    s.close()
        return self._alan[no]

    def dolu(self, form):
        """Form değerleri yazılmış kopya; değişmedikçe aynısı döner. KILIT içinde çağrılır."""
        if not form:
            return self.pdf
        if not self._dolu or self._dolu[0] != form:
            pdf = self.ac()
            formu_doldur(pdf, dict(form))
            if self._dolu:
                self._dolu[1].close()
            self._dolu = form, pdf
        return self._dolu[1]

    def resim(self, no, olcek, silinen=frozenset(), form=()):
        """Sayfanın eklenenler hariç görüntüsü."""
        with KILIT:
            s = self.dolu(form)[no]
            try:
                _kaldir(s, silinen)
                bit = s.render(scale=olcek, rev_byteorder=True, prefer_bgrx=True)
                a = bit.to_numpy()
                im = QImage(a.data, a.shape[1], a.shape[0], a.strides[0], QImage.Format_RGBX8888).copy()
                bit.close()
                return im
            finally:
                s.close()

    def yazilar(self, no):
        """Sayfadaki düz yazı satırları: kutu, metin, yazı tipi, boy, renk, taban çizgisi ve kaldırılacak nesneler."""
        if no not in self._yazi:
            with KILIT:
                s = self.pdf[no]
                t = s.get_textpage()
                try:
                    self._yazi[no] = _satirlar(s, t)
                finally:
                    t.close()
                    s.close()
        return self._yazi[no]

    def gorseller(self, no):
        """Sayfadaki resimler: (yol, göründüğü kutu). Eğik duranlar gelmez."""
        if no not in self._resim:
            with KILIT:
                s = self.pdf[no]
                G, self._resim[no] = _gorunus(s), []
                for yol, o, T in _gez(s):
                    if ham.FPDFPageObj_GetType(o) == ham.FPDF_PAGEOBJ_IMAGE:
                        M = _matris(o) * T * G
                        if min(abs(M.m11()) + abs(M.m22()), abs(M.m12()) + abs(M.m21())) < 0.01 * max(map(abs, (M.m11(), M.m12(), M.m21(), M.m22()))):
                            self._resim[no].append((yol, M.mapRect(QRectF(0, 0, 1, 1))))
                s.close()
        return self._resim[no]

    def gorsel(self, no, yol):
        """Sayfadaki resmin göründüğü yöndeki, tam çözünürlüklü görüntüsü."""
        with KILIT:
            s = self.pdf[no]
            try:
                kap = None
                for i in yol:
                    kap = ham.FPDFPage_GetObject(s, i) if kap is None else ham.FPDFFormObj_GetObject(kap, i)
                G = next(_matris(o) * T * _gorunus(s) for y, o, T in _gez(s) if y == yol)
                im = _nesne_resmi(s, kap)
            finally:
                s.close()
        D = QTransform(np.sign(round(G.m11(), 3)), np.sign(round(G.m12(), 3)), -np.sign(round(G.m21(), 3)), -np.sign(round(G.m22(), 3)), 0, 0)
        return im if D.isIdentity() else im.transformed(D)

    def harfler(self, no):
        """Seçme ve arama için harfler: (metin, [kutu ya da None])."""
        if no not in self._harf:
            with KILIT:
                s = self.pdf[no]
                t = s.get_textpage()
                G, metin, kutular = _gorunus(s), [], []
                for i in range(t.count_chars()):
                    k = ham.FPDFText_GetUnicode(t, i)
                    k = chr(k) if 0 < k < 0x110000 and not 0xD800 <= k < 0xE000 else " "
                    l, b, r, u = t.get_charbox(i, loose=True)
                    metin.append("\n" if k == "\r" else "" if k == "\n" else k)
                    kutular.append(G.mapRect(QRectF(l, b, r - l, u - b)).normalized() if r > l and u > b else None)
                t.close()
                s.close()
            kutular = [k for m, k in zip(metin, kutular) if m]
            self._harf[no] = "".join(metin), kutular
        return self._harf[no]


def _satirlar(s, t):
    G, parcalar = _gorunus(s), []
    for yol, o, T in _gez(s):
        if ham.FPDFPageObj_GetType(o) != ham.FPDF_PAGEOBJ_TEXT or ham.FPDFTextObj_GetTextRenderMode(o) in (3, 7):
            continue
        metin = _metin_al(ham.FPDFTextObj_GetText, o, t).decode("utf-16-le", "replace").rstrip("\0").replace("\r", "").replace("\n", "")
        M = _matris(o) * T * G
        if not metin or M.m11() <= 0 or M.m22() >= 0 or abs(M.m12()) > 0.02 * M.m11():  # yalnız düz duran yazı
            continue
        b, l, a, r, u = ctypes.c_float(), *(ctypes.c_float() for _ in range(4))
        ham.FPDFTextObj_GetFontSize(o, b)
        ham.FPDFPageObj_GetBounds(o, l, a, r, u)
        kutu = (T * G).mapRect(QRectF(l.value, a.value, r.value - l.value, u.value - a.value)).normalized()
        f = ham.FPDFTextObj_GetFont(o)
        ad = _metin_al(ham.FPDFFont_GetBaseFontName, f).split(b"\0")[0].decode("utf-8", "replace")
        renk = [ctypes.c_uint() for _ in range(4)]
        ham.FPDFPageObj_GetFillColor(o, *renk)
        egik = ctypes.c_int()
        ham.FPDFFont_GetItalicAngle(f, egik)
        parcalar.append({"kutu": kutu, "metin": metin, "ad": ad, "bayrak": ham.FPDFFont_GetFlags(f), "boy": abs(b.value * M.m22()),
                         "kalin": ham.FPDFFont_GetWeight(f) >= 600 or "bold" in ad.lower(), "sol": M.dx(),
                         "italik": egik.value != 0 or "italic" in ad.lower() or "oblique" in ad.lower(),
                         "renk": QColor(*(min(x.value, 255) for x in renk[:3])).name(), "taban": M.dy(), "yollar": (yol,)})
    satirlar = []
    for p in parcalar:
        # aynı satırın sözcük sözcük ya da harf harf yazılmış parçaları birleşir
        for q in reversed(satirlar[-40:]):
            ara = p["kutu"].left() - q["kutu"].right()
            if abs(p["taban"] - q["taban"]) < 0.15 * q["boy"] and abs(p["boy"] - q["boy"]) < 0.1 * q["boy"] and -0.3 * q["boy"] < ara < 0.9 * q["boy"] \
                    and (p["renk"], p["kalin"], p["italik"]) == (q["renk"], q["kalin"], q["italik"]):
                bosluk = ara > 0.12 * q["boy"] and not q["metin"].endswith(" ") and not p["metin"].startswith(" ")
                q["metin"] += " " * bosluk + p["metin"]
                q["parcali"] = True
                q["kutu"], q["yollar"] = q["kutu"].united(p["kutu"]), q["yollar"] + p["yollar"]
                break
        else:
            satirlar.append(p)
    ters = G.inverted()[0]
    for q in satirlar:
        if q.pop("parcali", False):  # boşlukların yerini PDFium harf aralıklarına bakarak daha iyi buluyor
            k = ters.mapRect(QRectF(q["kutu"].left() - 0.5, q["taban"] - q["boy"] * 0.45, q["kutu"].width() + 1, q["boy"] * 0.3))
            m = " ".join(t.get_text_bounded(k.left(), k.top(), k.right(), k.bottom()).split())
            if m.replace(" ", "") == q["metin"].replace(" ", ""):
                q["metin"] = m
    return [q for q in satirlar if q["metin"].strip()]


# ---------- form alanları ----------

ALAN_TURU = {ham.FPDF_FORMFIELD_TEXTFIELD: "yazi", ham.FPDF_FORMFIELD_CHECKBOX: "onay", ham.FPDF_FORMFIELD_RADIOBUTTON: "tek",
             ham.FPDF_FORMFIELD_COMBOBOX: "acilir", ham.FPDF_FORMFIELD_LISTBOX: "liste"}
KAPALI = "Off"  # işaretsiz kutunun değeri


def _alan_metni(islev, *arg):
    return _metin_al(islev, *arg).decode("utf-16-le", "replace").rstrip("\0")


def _alan_gez(pdf, s):
    """Sayfadaki form alanlarının (notu, türü, adı); not, döngünün o adımında geçerlidir."""
    for i in range(ham.FPDFPage_GetAnnotCount(s)):
        a = ham.FPDFPage_GetAnnot(s, i)
        try:
            tur = ALAN_TURU.get(ham.FPDFAnnot_GetFormFieldType(pdf.formenv, a))
            if tur:
                yield a, tur, _alan_metni(ham.FPDFAnnot_GetFormFieldName, pdf.formenv, a)
        finally:
            ham.FPDFPage_CloseAnnot(a)


def _sayi(a, ad):
    v = ctypes.c_float()
    return v.value if ham.FPDFAnnot_GetNumberValue(a, ad, v) else 0


def _alanlari_oku(pdf, s):
    G, L, f = _gorunus(s), [], pdf.formenv
    for a, tur, ad in _alan_gez(pdf, s):
        bayrak = ham.FPDFAnnot_GetFormFieldFlags(f, a)
        if bayrak & 1 or ham.FPDFAnnot_GetFlags(a) & 0x22 or not ad:  # salt okunur, gizli ya da ekranda görünmeyen
            continue
        r = ham.FS_RECTF()
        ham.FPDFAnnot_GetRect(a, r)
        L.append({"ad": ad, "tur": tur, "kutu": G.mapRect(QRectF(r.left, r.bottom, r.right - r.left, r.top - r.bottom)).normalized(),
                  "deger": _alan_metni(ham.FPDFAnnot_GetFormFieldValue, f, a).replace("\r\n", "\n").replace("\r", "\n"),
                  "secenekler": [_alan_metni(ham.FPDFAnnot_GetOptionLabel, f, a, j) for j in range(max(0, ham.FPDFAnnot_GetOptionCount(f, a)))],
                  "cikti": _alan_metni(ham.FPDFAnnot_GetFormFieldExportValue, f, a), "cok": tur == "yazi" and bool(bayrak & 1 << 12),
                  "gizli": tur == "yazi" and bool(bayrak & 1 << 13), "serbest": tur == "acilir" and bool(bayrak & 1 << 18), "en_cok": round(_sayi(a, b"MaxLen"))})
    return L


def formu_doldur(pdf, degerler):
    """Alanlara değerlerini yazar; PDFium hem değeri hem görüntüsünü yeniler. Belge değişir."""
    if not pdf.formenv or not degerler:
        return
    f, yazildi = pdf.formenv, set()
    for i in range(len(pdf)):
        s = pdf[i]
        for a, tur, ad in _alan_gez(pdf, s):
            if ad not in degerler:
                continue
            v = degerler[ad]
            if tur in ("onay", "tek"):
                if bool(ham.FPDFAnnot_IsChecked(f, a)) != (v == _alan_metni(ham.FPDFAnnot_GetFormFieldExportValue, f, a)) and (tur == "onay" or v != KAPALI):
                    ham.FORM_SetFocusedAnnot(f, a)
                    ham.FORM_OnChar(f, s, 32, 0)
            elif ad not in yazildi:
                ham.FORM_SetFocusedAnnot(f, a)
                secenek = [_alan_metni(ham.FPDFAnnot_GetOptionLabel, f, a, j) for j in range(max(0, ham.FPDFAnnot_GetOptionCount(f, a)))]
                if v in secenek:
                    ham.FORM_SetIndexSelected(f, s, secenek.index(v), True)
                elif tur != "liste":
                    ham.FORM_SelectAllText(f, s)
                    t = ctypes.create_string_buffer((v + "\0").encode("utf-16-le"))
                    ham.FORM_ReplaceSelection(f, s, ctypes.cast(t, ham.FPDF_WIDESTRING))
                yazildi.add(ad)
            ham.FORM_ForceToKillFocus(f)
        s.close()
    # PDF'in kendi yazı tipinde ı, ğ, ş yok; PDFium bunları atlar ya da başka tipten koyar. Görüntü harflerin çizgileriyle yeniden yazılır, değer yazı kalır.
    turkce = {ad for ad, v in degerler.items() if any(ord(h) > 255 for h in v)}
    for i in range(len(pdf)) if turkce else ():
        s = pdf[i]
        for a, tur, ad in _alan_gez(pdf, s):
            if ad in turkce and tur in ("yazi", "acilir") and not ham.FPDFAnnot_GetFormFieldFlags(f, a) & (1 << 13 if tur == "yazi" else 0):
                _alan_gorunusu(f, a, degerler[ad], tur == "yazi" and bool(ham.FPDFAnnot_GetFormFieldFlags(f, a) & 1 << 12))
        s.close()


def _alan_gorunusu(f, a, metin, cok):
    eski = _alan_metni(ham.FPDFAnnot_GetAP, a, ham.FPDF_ANNOT_APPEARANCEMODE_NORMAL)
    m = re.search(r"/Tx BMC.*EMC", eski, re.S)
    r, renk = ham.FS_RECTF(), [ctypes.c_uint() for _ in range(3)]
    if not m or not ham.FPDFAnnot_GetRect(a, r):
        return
    if not ham.FPDFAnnot_GetFontColor(f, a, *renk):
        renk = [ctypes.c_uint(0)] * 3
    en, boy = r.right - r.left, r.top - r.bottom
    b = re.search(r"([\d.]+) Tf", m[0])
    b = float(b[1]) if b and float(b[1]) > 0 else min(12.0, boy * 0.7)
    hane = round(_sayi(a, b"MaxLen")) if ham.FPDFAnnot_GetFormFieldFlags(f, a) & 1 << 24 else 0  # her harfi ayrı kutuda
    e = {"font": "Arial", "kalin": False, "italik": False, "punto": b, "metin": metin, "genis": en - 4 if cok else 0.0,
         "hiza": ("sol", "orta", "sag")[min(2, max(0, round(_sayi(a, b"Q"))))]}
    yol, o, font = QPainterPath(), b / YAZI_OLCU, _font(e)
    if hane:
        olcu = QFontMetricsF(font)
        for i, h in enumerate(metin[:hane]):
            yol.addText((i + 0.5) * en / hane / o - olcu.horizontalAdvance(h) / 2, 0, font, h)
        T = QTransform(o, 0, 0, -o, 0, boy / 2 - olcu.capHeight() * o / 2)
    else:
        duzenler, w, h = _yazi_duzeni(e)
        for d in duzenler:
            for j in range(d.lineCount()):
                s = d.lineAt(j)
                yol.addText(s.naturalTextRect().x(), s.y() + s.ascent(), font, d.text()[s.textStart():s.textStart() + s.textLength()].rstrip())
        x = 2 if cok else {"sol": 2, "orta": (en - w) / 2, "sag": en - w - 2}[e["hiza"]]
        T = QTransform(o, 0, 0, -o, x, boy - 2 if cok else (boy + h) / 2)
    yol, L, i = T.map(yol), [], 0
    while i < yol.elementCount():
        n = yol.elementAt(i)
        if n.type == QPainterPath.CurveToElement:
            L.append(" ".join(f"{q.x:.3f} {q.y:.3f}" for q in (n, yol.elementAt(i + 1), yol.elementAt(i + 2))) + " c")
            i += 2
        else:
            L.append(f"{n.x:.3f} {n.y:.3f} {'m' if n.type == QPainterPath.MoveToElement else 'l'}")
        i += 1
    cizim = f"/Tx BMC q 1 1 {en - 2:.3f} {boy - 2:.3f} re W n {' '.join(f'{x.value / 255:.3f}' for x in renk)} rg\n" + "\n".join(L) + "\nf Q EMC"
    # PDFium'un yazdığı görünüm alanın sol altından ölçer, FPDFAnnot_SetAP sayfadan
    yeni = f"q 1 0 0 1 {r.left:.3f} {r.bottom:.3f} cm\n{eski[:m.start()]}{cizim}{eski[m.end():]}\nQ"
    t = ctypes.create_string_buffer((yeni + "\0").encode("utf-16-le"))
    ham.FPDFAnnot_SetAP(a, ham.FPDF_ANNOT_APPEARANCEMODE_NORMAL, ctypes.cast(t, ham.FPDF_WIDESTRING))


def alan_degeri(s, alan):
    return dict(s.form).get(alan["ad"], alan["deger"])


def alan_yaz(sayfalar, kaynak, ad, deger):
    """Alanın değerini, kaynağın bütün sayfalarında değiştirir."""
    return tuple(s._replace(form=tuple(sorted({**dict(s.form), ad: deger}.items()))) if s.kaynak is kaynak else s for s in sayfalar)


def _nesne_resmi(s, o):
    bit = ham.FPDFImageObj_GetRenderedBitmap(s.pdf, s, o)
    w, h = ctypes.c_uint(), ctypes.c_uint()
    ham.FPDFImageObj_GetImagePixelSize(o, w, h)
    # çizilmiş resim sayfadaki boyundadır; saydamlığı yoksa özgün çözünürlük alınır
    saydam = False
    if bit:
        b = pdfium.PdfBitmap.from_raw(bit)  # belleğini kendisi bırakır
        a = b.to_numpy()
        saydam = a.ndim == 3 and a.shape[2] == 4 and b.mode == "BGRA" and a[..., 3].min() < 250
        alfa = a[..., 3].copy() if saydam else None
    bit = ham.FPDFImageObj_GetBitmap(o)
    if not bit:
        raise ValueError("Bu resmin biçimi okunamadı.")
    b = pdfium.PdfBitmap.from_raw(bit)
    p = np.asarray(b.to_pil().convert("RGB")).copy()
    if saydam:
        alfa = cv2.resize(alfa, (p.shape[1], p.shape[0]), interpolation=cv2.INTER_LINEAR)
        p = np.dstack([p, alfa])
        return QImage(p.data, p.shape[1], p.shape[0], p.strides[0], QImage.Format_RGBA8888).copy()
    return QImage(p.data, p.shape[1], p.shape[0], p.strides[0], QImage.Format_RGB888).copy()


def satirdan_ek(q):
    """PDF'teki yazı satırının, yerinde duran ve düzenlenebilen karşılığı."""
    e = ek("yazi", metin=q["metin"].rstrip(), font=yazi_tipi_bul(q["ad"], q["bayrak"]), punto=round(q["boy"], 2), kalin=q["kalin"], italik=q["italik"],
           renk=q["renk"], hiza="sol", genis=0.0)
    e = yazi_olc(e)
    o = e["punto"] / YAZI_OLCU
    if e["en"] > 0:  # başka yazı tipine düşmüşse de satır aynı genişlikte kalsın
        oran = q["kutu"].width() / e["en"]
        if 0.7 < oran < 0.97 or 1.03 < oran < 1.3:
            e = yazi_olc({**e, "punto": round(e["punto"] * oran, 2)})
            o = e["punto"] / YAZI_OLCU
    return {**e, "x": q["sol"], "y": q["taban"] - QFontMetricsF(_font(e)).ascent() * o}


def sade(m):
    """Arama için küçük harfli hâli; uzunluğu değişmez. Türkçe İ ve I bilinir."""
    return "".join(x if len(x) == 1 else y for y in m for x in [{"İ": "i", "I": "ı"}.get(y, y.lower())])


def arama_deseni(aranan):
    return re.compile(r"\s+".join(map(re.escape, sade(aranan).split())))


def ara(sayfalar, aranan):
    """Aranan yazının geçtiği yerler: [(sayfa sırası, [kutular])]. Büyük küçük harf ayrımı yok."""
    sonuc, desen = [], arama_deseni(aranan)
    if not aranan.strip():
        return []
    for i, s in enumerate(sayfalar):
        if s.kaynak:
            (metin, kutular), kapali = s.kaynak.harfler(s.no), kapali_yerler(s)
            for m in desen.finditer(sade(metin)):
                k = [r for r in satir_kutulari(kutular[m.start():m.end()]) if not any(x.contains(r.center()) for x in kapali)]
                if k:
                    sonuc.append((i, k))
        sonuc += [(i, [ek_donusumu(e).mapRect(QRectF(0, 0, e["en"], e["boy"]))]) for e in gorunen_yazilar(s) if desen.search(sade(e["metin"]))]
    return sonuc


def degistir(s, aranan, yeni, yer=None):
    """Sayfadaki aranan yazıları yenisiyle değiştirir: (sayfa, kaç yer). yer: yalnız bu kutudaki. Satır sonunda bölünen bulunmaz."""
    desen, n = arama_deseni(aranan), 0
    if not aranan.strip():
        return s, 0

    def cevir(metin, hangisi=None):
        """hangisi: yalnız o sıradaki."""
        L, son, kac = [], 0, 0
        for j, m in enumerate(desen.finditer(sade(metin))):
            if hangisi in (None, j):
                L += metin[son:m.start()], yeni
                son, kac = m.end(), kac + 1
        return "".join(L) + metin[son:], kac
    ekler, gorunen = [], {id(e) for e in gorunen_yazilar(s)}
    for e in s.ekler:
        if id(e) in gorunen and (yer is None or ek_donusumu(e).mapRect(QRectF(0, 0, e["en"], e["boy"])).contains(yer.center())):
            metin, kac = cevir(e["metin"])
            if kac:
                e, n = yazi_olc({**e, "metin": metin}), n + kac
        ekler.append(e)
    silinen = set(s.silinen)
    if s.kaynak and not (yer and n):
        kapali = kapali_yerler(s, False)
        for q in s.kaynak.yazilar(s.no):
            k = q["kutu"]
            if silinen & set(q["yollar"]) or any(x.intersects(k) for x in kapali) or yer and not k.contains(yer.center()):
                continue
            hangisi = None
            if yer:  # satırda birkaç kez geçiyorsa soldan kaçıncısı
                hangisi = sum(k.contains(r[0].center()) and r[0].left() < yer.left() - 0.5 for _, r in ara([Sayfa(s.kaynak, s.no, s.en, s.boy)], aranan))
            metin, kac = cevir(q["metin"], hangisi)
            if kac:
                ekler.append(yazi_olc({**satirdan_ek(q), "metin": metin.rstrip()}))
                silinen |= set(q["yollar"])
                n += kac
    return (s._replace(ekler=tuple(ekler), silinen=frozenset(silinen)), n) if n else (s, 0)


def gorunen_yazilar(s):
    """Eklenen yazılar; bir karartmaya değen gizli sayılır."""
    def alan(e):  # döndürülmüş öğenin kendi biçimi: çapraz filigranın dış kutusu sayfanın çoğunu kaplar
        y = QPainterPath()
        y.addRect(0, 0, e["en"], e["boy"])
        return ek_donusumu(e).map(y)
    kapali = [alan(e) for e in s.ekler if e["tur"] == "karart"]
    return [e for e in s.ekler if e["tur"] == "yazi" and not any(alan(e).intersects(k) for k in kapali)]


def kapali_yerler(s, yazilar=True):
    """Kaynakta duran ama artık görünmeyen yerler: karartılanlar ve (yazilar ise) kaldırılan yazı satırları."""
    L = [ek_donusumu(e).mapRect(QRectF(0, 0, e["en"], e["boy"])) for e in s.ekler if e["tur"] == "karart"]
    if yazilar and s.kaynak and s.silinen:
        L += [y["kutu"].adjusted(-1, -1, 1, 1) for y in s.kaynak.yazilar(s.no) if s.silinen & set(y["yollar"])]
    return L


def satir_kutulari(kutular):
    """Harf kutularını satır satır birleştirir."""
    L = []
    for k in kutular:
        if k is None:
            continue
        if L and abs(L[-1].center().y() - k.center().y()) < 0.5 * max(k.height(), L[-1].height()) and k.left() > L[-1].left() - 1:
            L[-1] = L[-1].united(k)
        else:
            L.append(QRectF(k))
    return L


def metin_sec(kaynak, no, a, b):
    """a ile b noktaları arasındaki yazı: (metin, satır kutuları)."""
    metin, kutular = kaynak.harfler(no)

    def yakin(q):
        en = min(((abs(k.center().y() - q.y()) > k.height() / 2, abs(k.center().y() - q.y()) if abs(k.center().y() - q.y()) > k.height() / 2 else 0,
                   abs(k.center().x() - q.x())), i) for i, k in enumerate(kutular) if k)
        return en[1]
    if not any(kutular):
        return "", []
    i, j = sorted((yakin(a), yakin(b)))
    return metin[i:j + 1], satir_kutulari(kutular[i:j + 1])


# ---------- eklenenler ----------

def _font(e):
    f = QFont(e["font"])
    f.setPixelSize(YAZI_OLCU)
    f.setBold(e["kalin"])
    f.setItalic(e["italik"])
    f.setHintingPreference(QFont.PreferFullHinting)  # öteki yolda (DirectWrite) Qt, PDF'e harfleri yanlış boyda yazıyor
    return f


def _yazi_duzeni(e):
    f, o = _font(e), e["punto"] / YAZI_OLCU
    olcu, ust, duzenler, en = QFontMetricsF(f), 0.0, [], 0.0
    secenek = QTextOption(HIZALAR[e["hiza"]])
    secenek.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere if e["genis"] else QTextOption.NoWrap)
    parcalar = e["metin"].split("\n")
    genis = e["genis"] / o if e["genis"] else max(olcu.horizontalAdvance(p) for p in parcalar) + 2
    for p in parcalar:
        d = QTextLayout(p, f)
        d.setTextOption(secenek)
        d.beginLayout()
        while (s := d.createLine()).isValid():
            s.setLineWidth(genis)
            s.setPosition(QPointF(0, ust))
            en = max(en, s.naturalTextWidth())
            ust += olcu.height()
        d.endLayout()
        duzenler.append(d)
    return duzenler, genis * o, ust * o


def yazi_olc(e):
    """Yazının kutusunu metnine göre yeniler."""
    _, en, boy = _yazi_duzeni(e)
    return {**e, "en": en, "boy": boy}


def ek_donusumu(e):
    """Öğenin kendi (0,0,en,boy) kutusundan sayfaya."""
    return QTransform().translate(e["x"] + e["en"] / 2, e["y"] + e["boy"] / 2).rotate(e["aci"]).translate(-e["en"] / 2, -e["boy"] / 2)


def noktalar(e):
    return [QPointF(x * e["en"], y * e["boy"]) for x, y in e["noktalar"]]


def ek_ciz(c, e):
    """Öğeyi sayfa ölçüsünde çizer; ekranda da PDF'te de bu kullanılır."""
    c.save()
    c.setTransform(ek_donusumu(e), True)
    c.setOpacity(e["opaklik"])
    c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    r, tur = QRectF(0, 0, e["en"], e["boy"]), e["tur"]
    if tur == "yazi":
        o = e["punto"] / YAZI_OLCU
        c.scale(o, o)
        c.setPen(QColor(e["renk"]))
        for d in _yazi_duzeni(e)[0]:
            d.draw(c, QPointF(0, 0))
    elif tur == "resim":
        c.drawImage(r, e["im"])
    elif tur == "karart":
        c.fillRect(r, Qt.black)
    elif tur in ISARET:
        for x, y, en, boy in e["kutular"]:
            k = QRectF(x * r.width(), y * r.height(), en * r.width(), boy * r.height())
            if tur == "vurgu":
                c.fillRect(k, QColor(e["renk"]))
            else:
                kal = max(0.7, k.height() * 0.07)
                c.fillRect(QRectF(k.x(), k.bottom() - kal if tur == "alti" else k.center().y() + k.height() * 0.04, k.width(), kal), QColor(e["renk"]))
    else:
        kalem = QPen(QColor(e["renk"]), e["kalinlik"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        c.setPen(kalem if e["kalinlik"] else Qt.NoPen)
        c.setBrush(QColor(e["dolgu"]) if e.get("dolgu") else Qt.NoBrush)
        if tur == "dikdortgen":
            c.drawRect(r)
        elif tur == "elips":
            c.drawEllipse(r)
        elif tur == "kalem":
            c.setBrush(Qt.NoBrush)
            c.drawPath(kalem_yolu(e))
        else:  # cizgi, ok
            a, b = noktalar(e)
            if tur == "ok":
                aci, boy = math.atan2(b.y() - a.y(), b.x() - a.x()), 5 + 3.2 * e["kalinlik"]
                uc = QPainterPath(b)
                for y in (-0.42, 0.42):
                    uc.lineTo(b - QPointF(math.cos(aci + y), math.sin(aci + y)) * boy)
                uc.closeSubpath()
                c.fillPath(uc, QColor(e["renk"]))
                b = b - QPointF(math.cos(aci), math.sin(aci)) * boy * 0.8
            c.drawLine(a, b)
    c.restore()


def kalem_yolu(e):
    """El çizgisi: noktaların ortalarından geçen yumuşak eğri."""
    yol = QPainterPath()
    for v in e["vuruslar"]:
        v = [QPointF(x * e["en"], y * e["boy"]) for x, y in v]
        yol.moveTo(v[0])
        if len(v) == 1:
            yol.lineTo(v[0] + QPointF(0.01, 0))
        for a, b in zip(v[1:], v[2:]):
            yol.quadTo(a, (a + b) / 2)
        if len(v) > 1:
            yol.lineTo(v[-1])
    return yol


def vuruslardan(vuruslar, **d):
    """Sayfa ölçüsündeki el çizgilerinden öğe yapar."""
    hepsi = [q for v in vuruslar for q in v]
    x0, y0 = min(q.x() for q in hepsi), min(q.y() for q in hepsi)
    en, boy = max(max(q.x() for q in hepsi) - x0, 0.1), max(max(q.y() for q in hepsi) - y0, 0.1)
    return ek("kalem", x0, y0, en, boy, vuruslar=tuple(tuple(((q.x() - x0) / en, (q.y() - y0) / boy) for q in v) for v in vuruslar), **d)


def kutulardan(tur, kutular, renk):
    """Satır kutularından vurgu, altını ya da üstünü çizme öğesi."""
    r = QRectF()
    for k in kutular:
        r = r.united(k)
    r = QRectF(r.x(), r.y(), max(r.width(), 0.1), max(r.height(), 0.1))  # düz bir sürüklemenin eni ya da boyu sıfır olabilir
    return ek(tur, r.x(), r.y(), r.width(), r.height(), renk=renk, kutular=tuple(
        ((k.x() - r.x()) / r.width(), (k.y() - r.y()) / r.height(), k.width() / r.width(), k.height() / r.height()) for k in kutular))


def imza_temizle(im):
    """Kâğıtta çekilmiş imzanın zeminini saydam yapar, mürekkebini bırakır."""
    im = im.convertToFormat(QImage.Format_RGB888)
    a = np.frombuffer(im.constBits().asarray(im.sizeInBytes()), np.uint8).reshape(im.height(), im.bytesPerLine())[:, :im.width() * 3].reshape(im.height(), im.width(), 3)
    gri = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    zemin = cv2.medianBlur(cv2.dilate(gri, np.ones((15, 15), np.uint8)), 21).astype(np.float32)  # kâğıttaki gölge
    fark = np.clip(1 - gri / np.maximum(zemin, 1), 0, 1)
    esik, _ = cv2.threshold((fark * 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    esik = max(esik / 255, 0.12)
    alfa = (np.clip((fark - esik * 0.6) / (esik * 0.6), 0, 1) * 255).astype(np.uint8)
    y, x = np.nonzero(alfa > 60)
    if not len(x):
        raise ValueError("Resimde imza bulunamadı. Beyaz kâğıda koyu kalemle atılmış imza dene.")
    p = np.dstack([a, alfa])[max(0, y.min() - 4):y.max() + 5, max(0, x.min() - 4):x.max() + 5].copy()
    return QImage(p.data, p.shape[1], p.shape[0], p.strides[0], QImage.Format_RGBA8888).copy()


# ---------- sayfa resmi ----------

def ekleri_ciz(c, ekler):
    for e in ekler:
        c.setCompositionMode(QPainter.CompositionMode_Multiply if e["tur"] == "vurgu" else QPainter.CompositionMode_SourceOver)
        ek_ciz(c, e)
    c.setCompositionMode(QPainter.CompositionMode_SourceOver)


def sayfa_resmi(s, olcek=1.0, donuk=True):
    """Sayfanın bütün hâliyle görüntüsü; önizleme, resim kaydetme ve başka modüle gönderme bundan geçer."""
    if s.kaynak:
        im = s.kaynak.resim(s.no, olcek, s.silinen, s.form)
    else:
        im = QImage(max(1, math.ceil(s.en * olcek)), max(1, math.ceil(s.boy * olcek)), QImage.Format_RGBX8888)
        im.fill(Qt.white)
    im = im.convertToFormat(QImage.Format_RGB32)
    c = QPainter(im)
    c.scale(im.width() / s.en, im.height() / s.boy)
    ekleri_ciz(c, s.ekler)
    c.end()
    return im.transformed(QTransform().rotate(s.aci)) if donuk and s.aci % 360 else im


# ---------- kaydetme ----------

def _damga(sayfa_ekleri):
    """Öğeleri vektör olarak ayrı bir PDF'e çizer: her (en, boy, ekler) bir sayfa. Sonra asıl sayfaların üstüne basılır."""
    tampon = QBuffer()
    tampon.open(QBuffer.WriteOnly)
    y = QPdfWriter(tampon)
    y.setResolution(720)  # çizgi ve harf yerleri 0,1 punto hassas
    y.setPageMargins(QMarginsF(0, 0, 0, 0))
    c = None
    for en, boy, ekler in sayfa_ekleri:
        y.setPageSize(QPageSize(QSizeF(math.ceil(en) + 1, math.ceil(boy) + 1), QPageSize.Point, "", QPageSize.ExactMatch))
        if c:
            y.newPage()
        else:
            c = QPainter()
            if not c.begin(y):
                raise OSError("PDF oluşturulamadı.")
        c.save()
        c.scale(10, 10)
        for e in ekler:
            ek_ciz(c, e)
        c.restore()
    c.end()
    return bytes(tampon.data())


def _jpeg(im, kalite):
    t = io.BytesIO()
    a = im.convertToFormat(QImage.Format_RGB888)
    Image.frombuffer("RGB", (a.width(), a.height()), a.constBits().asarray(a.sizeInBytes()), "raw", "RGB", a.bytesPerLine(), 1).save(t, "JPEG", quality=kalite)
    t.seek(0)
    return t


def _resim_sayfasi(pdf, s):
    """Karartılmış sayfayı tek resme çevirir: altındaki yazı ve görseller dosyada hiç kalmaz."""
    p, o = pdf.new_page(s.en, s.boy), pdfium.PdfImage.new(pdf)
    o.load_jpeg(_jpeg(sayfa_resmi(s, KARART_DPI / 72, False), 90), inline=True)
    o.set_matrix(pdfium.PdfMatrix(s.en, 0, 0, s.boy, 0, 0))
    p.insert_obj(o)
    p.gen_content()
    p.close()


def yaz(sayfalar, kucult=0, kalite=75):
    """Sayfaları yeni bir PDF'e işler, baytlarını döndürür. kucult: resimlerin en çok kaç dpi olacağı; 0 dokunmaz."""
    if not sayfalar:
        raise ValueError("Belgede sayfa yok.")
    with KILIT:
        # En çok sayfası kullanılan PDF'in kendisi üstünde çalışılır: form alanları, bağlantılar ve içindekiler listesi korunur.
        # Karartma varsa boş belgeden başlanır: form değerleri ve başlıklar gizlenen yazıyı taşıyabilir.
        karart = any(e["tur"] == "karart" for s in sayfalar for e in s.ekler)
        kaynaklar = [s.kaynak for s in sayfalar if s.kaynak and not karart]
        ana = max(dict.fromkeys(kaynaklar), key=kaynaklar.count, default=None)
        pdf = ana.ac() if ana else pdfium.PdfDocument.new()
        try:
            if ana:
                formu_doldur(pdf, {ad: v for s in sayfalar if s.kaynak is ana for ad, v in s.form})
            return _isle(pdf, ana, sayfalar, kucult, kalite)
        finally:
            pdf.close()


def _aktar(pdf, s):
    """Başka belgenin sayfasını sona ekler. Form alanı kendi belgesinden ayrılınca görünmez olur; bu yüzden sayfaya işlenir."""
    if not s.kaynak.formlu or not s.kaynak.alanlar(s.no):
        pdf.import_pages(s.kaynak.pdf, [s.no])
        return
    k = s.kaynak.ac()
    try:
        formu_doldur(k, dict(s.form))
        p = k[s.no]
        ham.FPDFPage_Flatten(p, ham.FLAT_NORMALDISPLAY)
        p.close()
        pdf.import_pages(k, [s.no])
    finally:
        k.close()


def _isle(pdf, ana, sayfalar, kucult, kalite):
    eski, yer, kullanilan = len(pdf), [], set()
    for s in sayfalar:
        karart = any(e["tur"] == "karart" for e in s.ekler)
        if s.kaynak is ana and ana and s.no not in kullanilan and not karart:
            kullanilan.add(s.no)
            yer.append(s.no)
            continue
        yer.append(len(pdf))
        if karart:
            _resim_sayfasi(pdf, s)
        elif s.kaynak:
            _aktar(pdf, s)
        else:
            pdf.new_page(s.en, s.boy).close()
    damgalar = []  # (sayfanın yeri, çoğaltarak mı karışsın)
    basilacak = []
    for s, i in zip(sayfalar, yer):
        if any(e["tur"] == "karart" for e in s.ekler):
            continue
        for vurgu, g in itertools.groupby(s.ekler, lambda e: e["tur"] == "vurgu"):
            basilacak.append((s.en, s.boy, list(g)))
            damgalar.append((i, vurgu))
    ust = pdfium.PdfDocument(_damga(basilacak)) if basilacak else None
    sira = 0
    for s, i in zip(sayfalar, yer):
        karart = any(e["tur"] == "karart" for e in s.ekler)
        p = pdf[i]
        degisti = False
        if s.silinen and not karart:
            _kaldir(p, s.silinen)
            degisti = True
        while sira < len(damgalar) and damgalar[sira][0] == i:
            h = ust.get_page_size(sira)[1]
            M = QTransform(1, 0, 0, -1, 0, h) * _gorunus(p).inverted()[0]
            x = ust.page_as_xobject(sira, pdf)
            o = x.as_pageobject()
            o.set_matrix(pdfium.PdfMatrix(M.m11(), M.m12(), M.m21(), M.m22(), M.dx(), M.dy()))
            if damgalar[sira][1]:
                ham.FPDFPageObj_SetBlendMode(o, b"Multiply")
            p.insert_obj(o)
            degisti, sira = True, sira + 1
        if s.aci % 360:
            p.set_rotation((p.get_rotation() + s.aci) % 360)
        if degisti:
            p.gen_content()
        p.close()
    for i in sorted(set(range(eski)) - set(yer), reverse=True):
        pdf.del_page(i)
        yer = [j - (j > i) for j in yer]
    if yer != list(range(len(yer))):
        d = (ctypes.c_int * len(yer))(*yer)
        if not ham.FPDF_MovePages(pdf, d, len(yer), 0):
            raise OSError("Sayfalar sıralanamadı.")
    if kucult:
        _resimleri_kucult(pdf, kucult, kalite)
    if ust:
        ust.close()
    t = io.BytesIO()
    pdf.save(t, flags=ham.FPDF_REMOVE_SECURITY)
    return t.getvalue()


def _resimleri_kucult(pdf, dpi, kalite):
    """Sayfada göründüğünden çok daha ayrıntılı duran resimleri dpi'ye indirip JPEG yapar. Saydam ve küçük resimlere dokunmaz."""
    for i in range(len(pdf)):
        p, degisti = pdf[i], False
        while True:
            buyuk = next((y[0] for y, o, _ in _gez(p) if len(y) > 1 and ham.FPDFPageObj_GetType(o) == ham.FPDF_PAGEOBJ_IMAGE
                          and ham.FPDFImageObj_GetImageDataRaw(o, None, 0) >= 20000), None)
            if buyuk is None:
                break
            _coz(p, buyuk)
        for yol, o, T in list(_gez(p)):
            if ham.FPDFPageObj_GetType(o) != ham.FPDF_PAGEOBJ_IMAGE:
                continue
            ham_boy = ham.FPDFImageObj_GetImageDataRaw(o, None, 0)
            if ham_boy < 20000:
                continue
            try:
                im = _nesne_resmi(p, o)
            except (ValueError, pdfium.PdfiumError):
                continue
            if im.hasAlphaChannel():
                continue
            M = _matris(o) * T
            en, boy = math.hypot(M.m11(), M.m12()) / 72 * dpi, math.hypot(M.m21(), M.m22()) / 72 * dpi
            oran = max(en / im.width(), boy / im.height())
            if oran < 0.9:
                im = im.scaled(max(1, round(im.width() * oran)), max(1, round(im.height() * oran)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            j = _jpeg(im, kalite)
            if len(j.getvalue()) < ham_boy * 0.9:
                pdfium.PdfImage(o, page=p).load_jpeg(j, pages=[p], inline=True)
                degisti = True
        if degisti:
            p.gen_content()
        p.close()


# ---------- ara kayıt ----------

def taslak_yaz(sayfalar):
    """Yarım iş, sonra düzenlenmeye devam edilebilecek hâliyle: kaynak PDF'ler, eklenenler ve görselleri tek dosyada. Parola yazılmaz."""
    kaynaklar, resimler, L = [], {}, []
    for s in sayfalar:
        if s.kaynak and s.kaynak not in kaynaklar:
            kaynaklar.append(s.kaynak)
        ekler = []
        for e in s.ekler:
            if "im" in e:
                e = {**e, "im": resimler.setdefault(e["im"].cacheKey(), (len(resimler), e["im"]))[0]}
            ekler.append(e)
        L.append([kaynaklar.index(s.kaynak) if s.kaynak else None, s.no, s.en, s.boy, s.aci, sorted(s.silinen), ekler, s.form])
    t = io.BytesIO()
    with zipfile.ZipFile(t, "w") as z:
        z.writestr("sayfalar.json", json.dumps({"kaynaklar": [k.ad for k in kaynaklar], "sayfalar": L}, ensure_ascii=False))
        for i, k in enumerate(kaynaklar):
            z.writestr(f"kaynak{i}.pdf", k.bayt)
        for i, im in resimler.values():
            b = QBuffer()
            b.open(QBuffer.WriteOnly)
            im.save(b, "PNG")
            z.writestr(f"resim{i}.png", bytes(b.data()))
    return t.getvalue()


def taslak_oku(bayt, ac):
    """taslak_yaz() çıktısı -> sayfalar. ac(bayt, ad): Kaynak açar, parolasını sorar; None dönerse o PDF'in sayfaları atlanır."""
    def demet(x):
        return tuple(map(demet, x)) if isinstance(x, list) else x
    try:
        with zipfile.ZipFile(io.BytesIO(bayt)) as z:
            d = json.loads(z.read("sayfalar.json"))
            kaynaklar = [ac(z.read(f"kaynak{i}.pdf"), ad) for i, ad in enumerate(d["kaynaklar"])]
            resimler, L = {}, []
            for k, no, en, boy, aci, silinen, ekler, form in d["sayfalar"]:
                if k is not None and not kaynaklar[k]:
                    continue
                yeni = []
                for e in ekler:
                    e = {a: demet(v) for a, v in e.items()}
                    if "im" in e:
                        if e["im"] not in resimler:
                            resimler[e["im"]] = QImage.fromData(z.read(f"resim{e['im']}.png"))
                        e["im"] = resimler[e["im"]]
                    yeni.append(e)
                L.append(Sayfa(None if k is None else kaynaklar[k], no, en, boy, aci, frozenset(map(demet, silinen)), tuple(yeni), demet(form)))
            return L
    except (zipfile.BadZipFile, KeyError, TypeError, IndexError, json.JSONDecodeError) as e:
        raise ValueError("Ara kayıt bozuk.") from e


def resimden_sayfa(im, dpi=None):
    """Resmi sayfa yapar: telefon fotoğrafı A4'e sığar, yönü resme uyar."""
    if im.isNull():
        raise ValueError("Resim boş ya da bozuk.")
    en, boy = A4 if im.height() >= im.width() else A4[::-1]
    if dpi:
        en, boy = im.width() * 72 / dpi, im.height() * 72 / dpi
    o = min(en / im.width(), boy / im.height())
    w, h = im.width() * o, im.height() * o
    return Sayfa(None, 0, en, boy, 0, frozenset(), (ek("resim", (en - w) / 2, (boy - h) / 2, w, h, im=im),))
