# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Arayüzün dili. Kodda yazılar Türkçe durur; İngilizce seçilince Qt'ye giden yazılar dil/en.json'dan çevrilir.

kur("en") QLabel, QAction, QComboBox gibi sınıfların yazı alan yöntemlerini sarar. text(), currentText() gibi okuyanlar yine Türkçesini
verir: kod yazıya bakarak karar verebilir, belgeye ve ayarlara giden değerler dile göre değişmez. Türkçede hiçbir şey sarılmaz.
Yazıyı kendi çizen (QPainter), belgeye koyan ya da içinde arayan yer c() ile çevirir.

Sözlükte değişen yerler {} ile yazılır ({0}, {1} sırayı değiştirir); "{} photo[s]" ilk sayı 1 ise tekil olur. Değeri null olan yazı çevrilmez.
Yeni yazı eklenince sözlüğe de eklenir: testler/test_dil.py eksik kalanı söyler.
"""
import functools
import json
import os
import re
from pathlib import Path

DILLER = {"tr": "Türkçe", "en": "English"}
KOD = "tr"
KLASOR = Path(__file__).resolve().parent / "dil"
_tam, _kucuk, _kalip = {}, {}, []
_SAYI = re.compile(r"(?<![\d,.])(\d+),(\d+)(?= ?(?:[A-Za-z%×]|$))")
_DOSYA = re.compile(r"[^\n:<>]+\.(?=\d?[a-zA-Z])\w{2,5}")  # dosya adı çevrilmez
# Bütün hâli sözlükte olmayan yazı bunlardan bölünür; önce satırlar, sonra cümleler, en son virgüller
_AYRAC = [re.compile(x) for x in (r"(\n+|\t+| {2,})", r"( \((?:(?:Ctrl|Alt|Shift)\+\S+|F\d+|.|Del|Delete|Enter|Esc|Home|End)\)$)", r"(<[^>]*>)", r"( - (?=\w+$)| [·›|/] | [▾●*]$|^(?:✓|•|▸|\+|▾|\*) )", r"( (?=ve \d+ \w+ daha))", r"(\. )", r"(: )", r"( \(|\)|\.\.\.$|\.$)", r"(; |, | [+] )", r"( [-+]?\d[\d.,]*$)")]


def secili(ayar=""):
    """Geçerli dil: TAYF_DIL ortam değişkeni, yoksa ayar, o da boşsa Windows'un dili (Türkçe değilse İngilizce)."""
    k = os.environ.get("TAYF_DIL") or ayar
    if k in DILLER:
        return k
    from PyQt5.QtCore import QLocale
    return "tr" if QLocale.system().language() == QLocale.Turkish else "en"


def c(s, yer=""):
    """Türkçe yazının seçili dildeki karşılığı; karşılığı yoksa kendisi. Bir sözün o yerdeki anlamı başkaysa sözlüğe "söz¦yer" diye yazılır."""
    return s if KOD == "tr" or not isinstance(s, str) or not s else yer and _tam.get(f"{s}¦{yer}") or _cevir(s)


def ikisi(s):
    """Aramada bakılacak yazı: Türkçesi ve seçili dildeki karşılığı."""
    return s if KOD == "tr" or c(s) == s else f"{s} {c(s)}"


def _bak(s):
    """Sözlükte aynen, sonundaki üç nokta ya da & farkıyla, ya da küçük harfle geçen yazı."""
    y = _tam.get(s)
    if y is not None:
        return y
    if "&" in s and (y := _tam.get(s.replace("&", "", 1))):
        return "&" + y
    if y := _tam.get(s + "..."):
        return y.removesuffix("...")
    if y := _tam.get(s + ":"):
        return y.removesuffix(":")
    if len(s) > 1:
        kucuk = _kucult(s)
        if s[:1].islower() and (y := _kucuk.get(s)):
            return y
        if s.isupper() and (y := _kucuk.get(kucuk)):  # kart başlıkları
            return y.upper()
        if s[:1].isupper() and s[1:] == kucuk[1:] and (y := _tam.get(kucuk)):
            return y[:1].upper() + y[1:]
    return None


def _kucult(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


@functools.lru_cache(8192)
def _cevir(s):
    if s in _tam:  # null: çevrilmesin
        return s if _tam[s] is None else _tam[s]
    if y := _bak(s):
        return y
    if not re.search(r"[^\W\d_]|%\d", s):
        return _SAYI.sub(r"\1.\2", s)
    ic = s.strip()
    if ic != s and ic:
        i = s.index(ic)
        return s[:i] + _cevir(ic) + s[i + len(ic):]
    y, tamam = _kaliptan(s)
    if tamam:
        return y
    for ayrac in _AYRAC:  # sözlükteki bir yazının ardına başka yazı eklenmişse ayrıcın her yerine bakılır
        for m in ayrac.finditer(s):
            sol, sag = s[:m.start()], s[m.end():]
            if sol and sag and (a := _tam.get(sol)) and (b := _bak(sag)):
                return a + m[0] + b
    for ayrac in _AYRAC:
        p = ayrac.split(s, 1)
        if len(p) > 1 and any(p[::2]) and (not y or all(map(_tamam, p[::2]))):  # yarım kalıptansa bütünü çevrilen parçalar
            return "".join(x if i % 2 or not x else _cevir(x) for i, x in enumerate(p))
    if y:
        return y
    return _SAYI.sub(r"\1.\2", re.sub(r"%(\d[\d.,]*)", r"\1%", s))


def _tamam(g):
    """Kalıbın içine giren söz de çevrilebiliyor mu; harfi yoksa çevrilecek bir şey yoktur."""
    return not re.search(r"[^\W\d_]", g) or _DOSYA.fullmatch(g) or g in _tam or _bak(g) is not None or _cevir(g) != g and not re.search("[çğışöüÇĞİŞÖÜ]", _cevir(g))


def _kaliptan(s):
    """Uyan kalıplardan en uzunu, içindekilerin hepsi çevrilebilen varsa o; ikinci değer hepsi çevrildi mi. "{} ve {}" gibi kısa kalıp yalnız öyleyse kullanılır."""
    if len(s) > 4000:
        return None, False
    ilk = None
    for capa, desen, hedef, kisa in _kalip:
        if capa in s and (m := desen.fullmatch(s)):
            g = m.groups()
            tamam = all(map(_tamam, g))
            tamam = tamam and not (kisa and "\n" in s)
            if tamam or not kisa and ilk is None:
                ilk = hedef, g, tamam
            if tamam:
                break
    if ilk is None:
        return None, False
    hedef, g, tamam = ilk
    return hedef.format(*(_cevir(x) if x else "" for x in g)).replace("[s]", "" if g[0] == "1" else "s"), tamam


def yukle(kod):
    """Sözlüğü okur, dili seçer; Qt'ye dokunmaz."""
    global KOD
    KOD = kod
    _cevir.cache_clear()
    _tam.clear(), _kucuk.clear(), _kalip.clear()
    if kod == "tr":
        return
    _tam.update(json.loads((KLASOR / f"{kod}.json").read_text(encoding="utf-8")))
    for tr, y in list(_tam.items()):  # "Kalem\nNe yaptığı": ilk satırı düğmenin adı olarak tek başına da geçer
        if y and "\n" in tr and tr.count("\n") == y.count("\n"):
            for a, b in zip(tr.split("\n"), y.split("\n")):
                if re.search(r"[^\W\d_]{2}", a) and "<" not in a and a.count("{}") == b.count("{}"):
                    _tam.setdefault(a, b)
    kaliplar = []
    for tr, y in _tam.items():
        if y is None or "¦" in tr:
            continue
        if not tr.isupper():
            _kucuk.setdefault(_kucult(tr), y[:1].lower() + y[1:])
        if "{}" in tr:
            parca = tr.split("{}")
            kaliplar.append((sum(map(len, parca)), max(parca, key=len), re.compile("(.*?)".join(map(re.escape, parca)), re.S), y,
                            len(re.findall(r"[^\W\d_]", tr)) < 6))
    _kalip.extend(x[1:] for x in sorted(kaliplar, key=lambda x: -x[0]))


# --- Qt ---

ROL = 0x7E1F  # liste ve ağaç satırlarında, açılır listelerde yazının Türkçesi
_ALAN = {"text", "title", "placeholderText", "toolTip", "windowTitle", "statusTip", "whatsThis", "accessibleName", "accessibleDescription", "suffix", "prefix",
         "specialValueText", "informativeText", "labelText"}


def _cev(x):
    return _cevir(x) if isinstance(x, str) and x else [_cev(y) for y in x] if isinstance(x, (list, tuple)) and x and all(isinstance(y, str) for y in x) else x


def _sakla(o, ad, tr):
    """Türkçesini Qt nesnesinin üstünde tutar: Python'daki karşılığı atılıp yeniden kurulsa da kaybolmaz."""
    if tr and _cevir(tr) != tr:
        o.setProperty("_tr_" + ad, tr)
        if ad == "title" and hasattr(o, "menuAction"):  # menünün çubuktaki eylemi de aynı yazıyı taşır
            o.menuAction().setProperty("_tr_text", tr)


def _oku(asil, ad):
    @functools.wraps(asil)
    def oku(self, *a):
        s = asil(self, *a)
        tr = self.property("_tr_" + ad) if s else None
        return tr if tr and _cevir(tr) == s else s
    return oku


def _yuzde(K):
    """Türkçede %50, İngilizcede 50%: kutunun önündeki işaret sona geçer."""
    on, son = K.setPrefix, K.setSuffix

    def setPrefix(self, s):
        self.setProperty("_yuzde", s == "%")
        on(self, "" if s == "%" else s)
        if s == "%":
            son(self, "%")

    def setSuffix(self, s):
        if s or not self.property("_yuzde"):
            son(self, s)
    K.setPrefix, K.setSuffix = setPrefix, setSuffix


def _yaz(asil, ad):
    @functools.wraps(asil)
    def yaz(self, s, *a, **k):
        _sakla(self, ad, s)
        return asil(self, _cev(s), *a, **k)
    return yaz


def _cagir(asil):
    """Bütün yazı değişkenlerini çevirip çağırır."""
    @functools.wraps(asil)
    def cagir(*a, **k):
        return asil(*map(_cev, a), **{x: _cev(v) if x in _ALAN else v for x, v in k.items()})
    return cagir


def _eylem_ekle(asil):
    """addAction, addMenu, addSection: dönen eylem ya da menü Türkçesini de bilsin."""
    @functools.wraps(asil)
    def ekle(self, *a, **k):
        y = asil(self, *map(_cev, a), **k)
        tr = next((x for x in a if isinstance(x, str)), None)
        if tr and y is not None:
            _sakla(y, "title" if hasattr(y, "setTitle") else "text" if hasattr(y, "setText") else "windowTitle", tr)
        return y
    return ekle


def _kurucu(sinif, ilk, adlar):
    """Kurucuya verilen yazılar. ilk: adı verilmeden yazılan sözün yeri ("text", "title") ya da None (QLineEdit: kullanıcının yazısı)."""
    asil = sinif.__init__

    def kur(self, *a, **k):
        if ilk is None and not (k.keys() & _ALAN):
            return asil(self, *a, **k)
        cevrilen = {x: v for x, v in k.items() if x in _ALAN and (ilk or x != "text")}
        asil(self, *(map(_cev, a) if ilk else a), **{**k, **{x: _cev(v) for x, v in cevrilen.items()}})
        tr = next((x for x in a if isinstance(x, str)), None) if ilk else None
        if tr:
            _sakla(self, ilk, tr)
        for x, v in cevrilen.items():
            if x in adlar:
                _sakla(self, x, v)
    sinif.__init__ = kur


class _Sinyal:
    """currentTextChanged, activated[str]: çevrilmiş yazı yerine Türkçesini iletir."""

    def __init__(self, o, asil, yazili):
        self.o, self.asil, self.yazili = o, asil, yazili

    def __getitem__(self, tur):
        return _Sinyal(self.o, self.asil[tur], tur is str)

    def __getattr__(self, ad):
        return getattr(self.asil, ad)

    def connect(self, f, *a):
        if not self.yazili:
            return self.asil.connect(f, *a)
        o = self.o
        return self.asil.connect(lambda s: f(next((o.itemText(i) for i in range(o.count()) if o.itemText(i) == s or _cevir(o.itemText(i)) == s), s)), *a)


class _SinyalYeri:
    def __init__(self, asil, yazili):
        self.asil, self.yazili = asil, yazili

    def __get__(self, o, sinif=None):
        s = self.asil.__get__(o, sinif)
        return s if o is None else _Sinyal(o, s, self.yazili)


def _acilir_liste(K, Qt):
    itemText, currentText, findText, setCurrentText, setItemData = K.itemText, K.currentText, K.findText, K.setCurrentText, K.setItemData

    def ekleyen(ad, yerli):
        asil, yazilar = getattr(K, ad), ad.endswith("s")

        def ekle(self, *a, **k):
            n, i = self.count(), a[0] if yerli else self.count()
            a = [list(x) if yazilar and not isinstance(x, (str, int)) else x for x in a]
            yer = next((j for j, x in enumerate(a) if isinstance(x, (str, list, tuple))), -1)  # yalnız yazı; ardından gelen veri çevrilmez
            asil(self, *(_cev(x) if j == yer else x for j, x in enumerate(a)), **k)
            L = next(([x] if isinstance(x, str) else list(x) for x in a if isinstance(x, (str, list, tuple))), [])
            i = min(max(i, 0), n)
            for j, tr in enumerate(L[:self.count() - n]):
                if isinstance(tr, str) and _cevir(tr) != tr:
                    setItemData(self, i + j, tr, ROL)
        setattr(K, ad, ekle)
    for ad, yerli in (("addItem", False), ("addItems", False), ("insertItem", True), ("insertItems", True)):
        ekleyen(ad, yerli)

    def yazi(self, i):
        s, tr = itemText(self, i), self.itemData(i, ROL)
        return tr if tr and _cevir(tr) == s else s

    def simdiki(self):
        s, i = currentText(self), self.currentIndex()
        return yazi(self, i) if i >= 0 and itemText(self, i) == s else s

    def bul(self, s, bayrak=None):
        for i in range(self.count()):
            if yazi(self, i) == s:
                return i
        return findText(self, s) if bayrak is None else findText(self, s, bayrak)

    def sec(self, s):
        i = bul(self, s)
        if i >= 0:
            self.setCurrentIndex(i)
        if i < 0 or self.isEditable():
            setCurrentText(self, _cev(s) if i >= 0 else s)

    def degistir(self, i, s):
        setItemData(self, i, s if _cevir(s) != s else None, ROL)
        asil_yaz(self, i, _cev(s))
    asil_yaz = K.setItemText
    K.itemText, K.currentText, K.findText, K.setCurrentText, K.setItemText = yazi, simdiki, bul, sec, degistir
    for ad in ("currentTextChanged", "textActivated"):
        setattr(K, ad, _SinyalYeri(K.__dict__[ad], True))
    for ad in ("activated", "currentIndexChanged"):
        setattr(K, ad, _SinyalYeri(K.__dict__[ad], False))


def _satirlar(W, Qt):
    """QListWidgetItem ve QTreeWidgetItem."""
    def rol_yaz(o, gorunum, deger, *sutun):
        m = gorunum.model() if gorunum is not None else None
        onceki = m.blockSignals(True) if m else None  # yalnız yazının değişmesi haber verilsin
        asil_veri[type(o).__mro__[0] if type(o) in asil_veri else next(x for x in asil_veri if isinstance(o, x))](o, *sutun, ROL, deger)
        if m:
            m.blockSignals(onceki)
    asil_veri = {W.QListWidgetItem: W.QListWidgetItem.setData, W.QTreeWidgetItem: W.QTreeWidgetItem.setData}
    L, T = W.QListWidgetItem, W.QTreeWidgetItem

    l_kur, l_yaz, l_oku = L.__init__, L.setText, L.text

    def liste_kur(self, *a, **k):
        l_kur(self, *map(_cev, a), **k)
        tr = next((x for x in a if isinstance(x, str)), None)
        if tr and _cevir(tr) != tr:
            rol_yaz(self, self.listWidget(), tr)

    def liste_yaz(self, s):
        rol_yaz(self, self.listWidget(), s if _cevir(s) != s else None)
        l_yaz(self, _cev(s))

    def liste_oku(self):
        s, tr = l_oku(self), self.data(ROL)
        return tr if tr and _cevir(tr) == s else s
    L.__init__, L.setText, L.text = liste_kur, liste_yaz, liste_oku
    L.setToolTip = _cagir(L.setToolTip)

    t_kur, t_yaz, t_oku = T.__init__, T.setText, T.text

    def agac_kur(self, *a, **k):
        t_kur(self, *map(_cev, a), **k)
        for i, tr in enumerate(next((x for x in a if isinstance(x, (list, tuple))), ())):
            if _cevir(tr) != tr:
                rol_yaz(self, self.treeWidget(), tr, i)

    def agac_yaz(self, i, s):
        rol_yaz(self, self.treeWidget(), s if _cevir(s) != s else None, i)
        t_yaz(self, i, _cev(s))

    def agac_oku(self, i):
        s, tr = t_oku(self, i), self.data(i, ROL)
        return tr if tr and _cevir(tr) == s else s
    T.__init__, T.setText, T.text = agac_kur, agac_yaz, agac_oku
    T.setToolTip = _cagir(T.setToolTip)

    LW = W.QListWidget
    ekle, araya = LW.addItem, LW.insertItem
    LW.addItem = lambda self, o: ekle(self, W.QListWidgetItem(o) if isinstance(o, str) else o)
    LW.insertItem = lambda self, i, o: araya(self, i, W.QListWidgetItem(o) if isinstance(o, str) else o)
    LW.addItems = lambda self, L: [self.addItem(o) for o in L] and None
    W.QTreeWidget.setHeaderLabels = _cagir(W.QTreeWidget.setHeaderLabels)


def _sekmeler(K):
    oku = K.tabText

    def tut(self, tr):
        self.__dict__.setdefault("_tr", {})[_cev(tr)] = tr

    def saran(ad):
        asil = getattr(K, ad)

        def yaz(self, *a):
            for x in a:
                if isinstance(x, str):
                    tut(self, x)
            return asil(self, *map(_cev, a))
        setattr(K, ad, yaz)
    for ad in ("addTab", "insertTab", "setTabText"):
        saran(ad)
    K.tabText = lambda self, i: self.__dict__.get("_tr", {}).get(oku(self, i), oku(self, i))
    K.setTabToolTip = _cagir(K.setTabToolTip)


def _pencereler(W):
    M, D, G = W.QMessageBox, W.QFileDialog, W.QInputDialog
    for ad in ("information", "warning", "question", "critical", "about"):
        setattr(M, ad, staticmethod(_cagir(getattr(M, ad))))
    for ad in ("setText", "setInformativeText", "setDetailedText"):
        setattr(M, ad, _cagir(getattr(M, ad)))
    M.addButton = _eylem_ekle(M.addButton)
    D.getExistingDirectory = staticmethod(_baslikli(D.getExistingDirectory))
    for ad in ("getOpenFileName", "getOpenFileNames", "getSaveFileName"):
        setattr(D, ad, staticmethod(_dosya_sor(getattr(D, ad))))
    for ad in ("getText", "getInt", "getDouble", "getMultiLineText"):
        setattr(G, ad, staticmethod(_baslikli(getattr(G, ad), 3)))
    oge_sor = G.getItem

    def getItem(ebeveyn, baslik, yazi, ogeler, *a, **k):
        s, tamam = oge_sor(ebeveyn, _cev(baslik), _cev(yazi), _cev(list(ogeler)), *a, **k)
        return next((x for x in ogeler if _cevir(x) == s), s), tamam
    G.getItem = staticmethod(getItem)
    W.QColorDialog.getColor = staticmethod(_cagir(W.QColorDialog.getColor))
    W.QToolTip.showText = staticmethod(_cagir(W.QToolTip.showText))


def _baslikli(asil, n=2):
    """Yalnız başlığı ve sorusu çevrilir; önerilen ad ve klasör olduğu gibi kalır."""
    return lambda *a, **k: asil(*map(_cev, a[:n]), *a[n:], **k)


def _dosya_sor(asil):
    def sor(ebeveyn=None, baslik="", yer="", tur="", *a, **k):
        tr = tur.split(";;")
        L = [_cev(x) for x in tr]
        a = tuple(L[tr.index(x)] if x in tr else x for x in a)
        yol, secilen = asil(ebeveyn, _cev(baslik), yer, ";;".join(L), *a, **k)
        return yol, tr[L.index(secilen)] if secilen in L else secilen
    return sor


def kur(kod):
    """Dili seçer; Türkçe değilse Qt sınıflarını bir kez sarar. Pencereler kurulmadan önce çağrılır."""
    if kod != KOD or kod != "tr" and not _tam:  # açılış penceresi yüklemiş olabilir
        yukle(kod)
    from PyQt5 import QtWidgets as W
    from PyQt5.QtCore import QObject, Qt
    if kod == "tr" or hasattr(W, "_tayf_dil"):
        return
    W._tayf_dil = True
    _yuzde(W.QSpinBox)
    _yuzde(W.QDoubleSpinBox)
    ipucu = W.QAction.toolTip
    for K, *adlar in ((W.QWidget, "toolTip", "windowTitle", "statusTip", "accessibleName", "accessibleDescription"), (W.QLabel, "text"), (W.QAbstractButton, "text"),
                      (W.QAction, "text", "iconText", "toolTip", "statusTip"), (W.QMenu, "title"), (W.QGroupBox, "title"), (W.QLineEdit, "placeholderText"),
                      (W.QPlainTextEdit, "placeholderText"), (W.QTextEdit, "placeholderText"), (W.QSpinBox, "suffix", "prefix"), (W.QDoubleSpinBox, "suffix", "prefix"),
                      (W.QAbstractSpinBox, "specialValueText"), (W.QProgressDialog, "labelText")):
        for ad in adlar:
            yazan = "set" + ad[0].upper() + ad[1:]
            setattr(K, yazan, _yaz(getattr(K, yazan), ad))
            setattr(K, ad, _oku(getattr(K, ad), ad))
    ozel = W.QAction.toolTip

    def eylem_ipucu(self):
        """Elle yazılmadıysa Qt ipucunu eylemin yazısından çıkarır; o da Türkçe okunsun."""
        s = ozel(self)
        return re.sub(r"&|\.\.\.", "", self.text()) if s and s == re.sub(r"&|\.\.\.", "", _cevir(self.text())) and s == ipucu(self) else s
    W.QAction.toolTip = eylem_ipucu
    for K in {x for x in vars(W).values() if isinstance(x, type) and issubclass(x, QObject)}:
        ilk = "text" if issubclass(K, (W.QLabel, W.QAbstractButton, W.QAction)) else "title" if issubclass(K, (W.QMenu, W.QGroupBox)) else \
            "windowTitle" if issubclass(K, (W.QDockWidget, W.QToolBar, W.QMessageBox, W.QProgressDialog)) else None
        if K is not QObject:
            _kurucu(K, ilk, _ALAN)
    for K, *adlar in ((W.QMenu, "addAction", "addMenu", "addSection"), (W.QMenuBar, "addAction", "addMenu"), (W.QMainWindow, "addToolBar"), (W.QToolBar, "addAction"), (W.QActionGroup, "addAction")):
        for ad in adlar:
            setattr(K, ad, _eylem_ekle(getattr(K, ad)))
    for K, *adlar in ((W.QStatusBar, "showMessage"), (W.QFormLayout, "addRow", "insertRow"), (W.QSystemTrayIcon, "setToolTip", "showMessage"), (W.QDialogButtonBox, "addButton"),
                      (W.QProgressDialog, "setCancelButtonText")):
        for ad in adlar:
            setattr(K, ad, _cagir(getattr(K, ad)))
    _acilir_liste(W.QComboBox, Qt)
    _satirlar(W, Qt)
    _sekmeler(W.QTabWidget)
    _sekmeler(W.QTabBar)
    _pencereler(W)
