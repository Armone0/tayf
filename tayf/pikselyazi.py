# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mergen'in yazı aracı: piksel piksel çizilmiş iki kendi yazı tipi, bilgisayardaki yazı tiplerinin yumuşatılmamış hâli."""
import numpy as np
from PyQt5.QtCore import QRect, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QImage, QPainter
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDialog, QFormLayout, QLabel, QPlainTextEdit, QSpinBox, QWidget

import piksel as P
import tema
from katman import _dugmeler

# Harf başına satırlar üstten alta, "/" ile ayrılır. 0. satır büyük harfin tepesidir; 7. satırdan sonrası çizginin altına sarkar.
BUYUK = """
A .###./#...#/#...#/#####/#...#/#...#/#...#
B ####./#...#/#...#/####./#...#/#...#/####.
C .###./#...#/#..../#..../#..../#...#/.###.
D ####./#...#/#...#/#...#/#...#/#...#/####.
E ####/#.../#.../###./#.../#.../####
F ####/#.../#.../###./#.../#.../#...
G .###./#...#/#..../#.###/#...#/#...#/.###.
H #...#/#...#/#...#/#####/#...#/#...#/#...#
I ###/.#./.#./.#./.#./.#./###
J ..##/...#/...#/...#/...#/#..#/.##.
K #...#/#..#./#.#../##.../#.#../#..#./#...#
L #.../#.../#.../#.../#.../#.../####
M #...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#
N #...#/##..#/#.#.#/#..##/#...#/#...#/#...#
O .###./#...#/#...#/#...#/#...#/#...#/.###.
P ####./#...#/#...#/####./#..../#..../#....
Q .###./#...#/#...#/#...#/#.#.#/#..#./.##.#
R ####./#...#/#...#/####./#.#../#..#./#...#
S .####/#..../#..../.###./....#/....#/####.
T #####/..#../..#../..#../..#../..#../..#..
U #...#/#...#/#...#/#...#/#...#/#...#/.###.
V #...#/#...#/#...#/#...#/#...#/.#.#./..#..
W #...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#
X #...#/#...#/.#.#./..#../.#.#./#...#/#...#
Y #...#/#...#/.#.#./..#../..#../..#../..#..
Z #####/....#/...#./..#../.#.../#..../#####
a ..../..../.##./...#/.###/#..#/.###
b #.../#.../###./#..#/#..#/#..#/###.
c ..../..../.###/#.../#.../#.../.###
d ...#/...#/.###/#..#/#..#/#..#/.###
e ..../..../.##./#..#/####/#.../.###
f ..#/.#./###/.#./.#./.#./.#.
g ..../..../.###/#..#/#..#/#..#/.###/...#/.##.
h #.../#.../###./#..#/#..#/#..#/#..#
ı ././#/#/#/#/#
i #/./#/#/#/#/#
j .#/../.#/.#/.#/.#/.#/.#/#.
k #.../#.../#..#/#.#./##../#.#./#..#
l #./#./#./#./#./#./.#
m ...../...../####./#.#.#/#.#.#/#.#.#/#.#.#
n ..../..../###./#..#/#..#/#..#/#..#
o ..../..../.##./#..#/#..#/#..#/.##.
p ..../..../###./#..#/#..#/#..#/###./#.../#...
q ..../..../.###/#..#/#..#/#..#/.###/...#/...#
r .../.../#.#/##./#../#../#..
s ..../..../.###/#.../.##./...#/###.
t .#./.#./###/.#./.#./.#./..#
u ..../..../#..#/#..#/#..#/#..#/.###
v ...../...../#...#/#...#/#...#/.#.#./..#..
w ...../...../#...#/#...#/#.#.#/#.#.#/.#.#.
x ..../..../#..#/#..#/.##./#..#/#..#
y ..../..../#..#/#..#/#..#/#..#/.###/...#/.##.
z ..../..../####/...#/.##./#.../####
0 .##./#..#/#..#/#..#/#..#/#..#/.##.
1 .#./##./.#./.#./.#./.#./###
2 .##./#..#/...#/..#./.#../#.../####
3 ###./...#/...#/.##./...#/...#/###.
4 #..#/#..#/#..#/####/...#/...#/...#
5 ####/#.../###./...#/...#/#..#/.##.
6 .##./#.../#.../###./#..#/#..#/.##.
7 ####/...#/..#./..#./.#../.#../.#..
8 .##./#..#/#..#/.##./#..#/#..#/.##.
9 .##./#..#/#..#/.###/...#/...#/.##.
. ././././././#
, ../../../../../../.#/#.
: ././#/./././#
; ../../.#/../../../.#/#.
! #/#/#/#/#/./#
? .##./#..#/...#/..#./.#../..../.#..
' #/#
" #.#/#.#
- .../.../.../###
_ ..../..../..../..../..../..../####
+ ...../...../..#../..#../#####/..#../..#..
= ..../..../..../####/..../####
* .../#.#/.#./#.#
/ ..#/..#/.#./.#./.#./#../#..
\\ #../#../.#./.#./.#./..#/..#
( .#/#./#./#./#./#./.#
) #./.#/.#/.#/.#/.#/#.
[ ##/#./#./#./#./#./##
] ##/.#/.#/.#/.#/.#/##
< .../..#/.#./#../.#./..#
> .../#../.#./..#/.#./#..
% ##..#/##..#/...#./..#../.#.../#..##/#..##
& .##../#..#./#.#../.#.../#.#.#/#..#./.##.#
# .#.#./.#.#./#####/.#.#./#####/.#.#./.#.#.
@ .###./#...#/#.###/#.#.#/#.###/#..../.###.
₺ .#.../.#.#./.##../####./.#..#/.#..#/.###.
€ ..###/.#.../####./.#.../####./.#.../..###
$ ..#../.####/#.#../.###./..#.#/####./..#..
° .#./#.#/.#.
♥ ...../.#.#./#####/#####/.###./..#..
"""
KUCUK = """
A .#./#.#/###/#.#/#.#
B ##./#.#/##./#.#/##.
C .##/#../#../#../.##
D ##./#.#/#.#/#.#/##.
E ###/#../##./#../###
F ###/#../##./#../#..
G .##/#../#.#/#.#/.##
H #.#/#.#/###/#.#/#.#
I #/#/#/#/#
J ..#/..#/..#/#.#/.#.
K #.#/#.#/##./#.#/#.#
L #../#../#../#../###
M #...#/##.##/#.#.#/#...#/#...#
N #..#/##.#/#.##/#..#/#..#
O ###/#.#/#.#/#.#/###
P ##./#.#/##./#../#..
Q ###/#.#/#.#/###/..#
R ##./#.#/##./#.#/#.#
S .##/#../.#./..#/##.
T ###/.#./.#./.#./.#.
U #.#/#.#/#.#/#.#/###
V #.#/#.#/#.#/#.#/.#.
W #...#/#...#/#.#.#/##.##/#...#
X #.#/#.#/.#./#.#/#.#
Y #.#/#.#/.#./.#./.#.
Z ###/..#/.#./#../###
0 .#./#.#/#.#/#.#/.#.
1 .#./##./.#./.#./###
2 ##./..#/.#./#../###
3 ##./..#/.#./..#/##.
4 #.#/#.#/###/..#/..#
5 ###/#../##./..#/##.
6 .##/#../###/#.#/###
7 ###/..#/..#/.#./.#.
8 ###/#.#/###/#.#/###
9 ###/#.#/###/..#/##.
. ././././#
, ../../../.#/#.
: ./#/./#
; ../.#/../.#/#.
! #/#/#/./#
? ##./..#/.#./.../.#.
' #/#
" #.#/#.#
- .../.../###
_ .../.../.../.../###
+ .../.#./###/.#.
= .../###/.../###
* #.#/.#./#.#
/ ..#/..#/.#./#../#..
\\ #../#../.#./..#/..#
( .#/#./#./#./.#
) #./.#/.#/.#/#.
[ ##/#./#./#./##
] ##/.#/.#/.#/##
< ..#/.#./#../.#./..#
> #../.#./..#/.#./#..
% #.#/..#/.#./#../#.#
# .#.#./#####/.#.#./#####/.#.#.
₺ .#../.##./##../.#.#/.##.
€ .##/##./#../##./.##
° ##/##
♥ .#.#./#####/.###./..#..
"""
UST, ALT = 3, 2  # tepedeki işaretlere ve sarkan parçalara kalan satırlar
KENDI = (("Mergen, büyük ve küçük harf", BUYUK, 7), ("Mergen minik, yalnız büyük harf", KUCUK, 5))
ES = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "×": "x", "…": "..."}


def _harf(satirlar, boy):
    """(UST + boy + ALT) satırlık maske."""
    m = np.array([[x == "#" for x in s] for s in satirlar.split("/")], bool)
    a = np.zeros((UST + boy + ALT, m.shape[1]), bool)
    a[UST:UST + len(m)] = m
    return a


def _isaretli(m, isaret, bas):
    """Harfin üstüne ya da altına işaret; bas: işaretin ilk satırı, harfin tepesine göre."""
    i = np.array([[x == "#" for x in s] for s in isaret.split("/")], bool)
    en = max(m.shape[1], i.shape[1])
    a = np.zeros((len(m), en), bool)
    x = (en - m.shape[1]) // 2
    a[:, x:x + m.shape[1]] = m
    x = (en - i.shape[1]) // 2
    a[UST + bas:UST + bas + len(i), x:x + i.shape[1]] |= i
    return a


def _takim(metin, boy):
    t = {}
    for s in metin.strip().splitlines():
        t[s[0]] = _harf(s[2:], boy)
    nokta, kavis, sapka = "#.#", "#.#/.#.", ".#./#.#"
    for yeni, ana, isaret, bas in (("İ", "I", "#", -2), ("Ö", "O", nokta, -2), ("Ü", "U", nokta, -2), ("Ğ", "G", kavis, -3), ("Ç", "C", ".#/#.", boy),
                                   ("Ş", "S", ".#/#.", boy), ("Â", "A", sapka, -3), ("Î", "I", sapka, -3), ("Û", "U", sapka, -3)):
        t[yeni] = _isaretli(t[ana], isaret, bas)
    if "a" in t:
        for yeni, ana, isaret, bas in (("ö", "o", "#..#", 0), ("ü", "u", "#..#", 0), ("ğ", "g", "#..#/.##.", -1), ("ç", "c", ".#/#.", boy), ("ş", "s", ".#/#.", boy),
                                       ("â", "a", ".##./#..#", -1), ("î", "ı", sapka, -1), ("û", "u", ".##./#..#", -1)):
            t[yeni] = _isaretli(t[ana], isaret, bas)
    else:  # küçük harf yok: Türkçe kuralla büyüğü
        for k in "abcçdefgğhıijklmnoöpqrsştuüvwxyzâîû":
            t[k] = t[{"i": "İ", "ı": "I"}.get(k, k.upper())]
    t[" "] = np.zeros((UST + boy + ALT, 3 if boy > 5 else 2), bool)
    t[None] = _harf("/".join(["###", *["#.#"] * (boy - 2), "###"]), boy)  # takımda olmayan harf
    return t


TAKIM = [_takim(m, boy) for _, m, boy in KENDI]


def yazi_maskesi(metin, tip=0, boy=1, aralik=1, satir=1, hiza=0):
    """Yazının pikselleri, boşlukları kırpılmış; yazı boşsa None. tip: kendi tiplerimizin sırası ya da yazı tipi ailesi.
    boy: kendi tiplerimizde kat, ailede piksel. hiza: 0 sola, 1 ortaya, 2 sağa."""
    for a, b in ES.items():
        metin = metin.replace(a, b)
    satirlar = [_satir(s, tip, aralik) if isinstance(tip, int) else _qt_satir(s, tip, boy, aralik) for s in metin.replace("\t", "    ").split("\n")]
    en, h = max(m.shape[1] for m in satirlar), len(satirlar[0])
    adim = max(1, h + satir)  # satırlar iç içe girebilir
    a = np.zeros(((len(satirlar) - 1) * adim + h, en), bool)
    for i, m in enumerate(satirlar):
        x = (en - m.shape[1]) * hiza // 2
        a[i * adim:i * adim + h, x:x + m.shape[1]] |= m
    k = P.kutusu(a)
    if not k:
        return None
    a = a[k[1]:k[3], k[0]:k[2]]
    return a.repeat(boy, 0).repeat(boy, 1) if isinstance(tip, int) else a


def _satir(s, tip, aralik):
    t = TAKIM[tip]
    L = []
    for h in s:
        L += [t.get(h, t[None]), np.zeros((len(t[" "]), aralik), bool)]
    return np.concatenate(L[:-1], 1) if L else np.zeros((len(t[" "]), 0), bool)


def _qt_satir(s, aile, boy, aralik):
    f = QFont(aile)
    f.setPixelSize(boy)
    f.setStyleStrategy(QFont.NoAntialias)
    f.setHintingPreference(QFont.PreferFullHinting)
    f.setLetterSpacing(QFont.AbsoluteSpacing, aralik - 1)  # 1 yazı tipinin kendi aralığı
    o = QFontMetrics(f)
    pay = boy  # eğik harf kutusundan taşabilir
    en = min(o.horizontalAdvance(s) + 2 * pay, 8192)
    q = QImage(en, o.height(), QImage.Format_RGBA8888)
    q.fill(0)
    c = QPainter(q)
    c.setRenderHint(QPainter.TextAntialiasing, False)
    c.setFont(f)
    c.setPen(QColor("#ffffff"))
    c.drawText(QRect(pay, 0, en, o.height()), Qt.AlignLeft | Qt.AlignTop | Qt.TextSingleLine, s)
    c.end()
    p = q.constBits()
    p.setsize(q.byteCount())
    return np.frombuffer(p, np.uint8).reshape(q.height(), q.width(), 4)[..., 3].copy() > 127


def yazi_resmi(m, renk, cizgi=None):
    """Maskeden RGBA; cizgi: çevresindeki bir piksellik çizginin rengi."""
    a = np.zeros((*m.shape, 4), np.uint8)
    a[m] = P.renk(renk)
    if cizgi:
        a = P.dis_cizgi(np.pad(a, ((1, 1), (1, 1), (0, 0))), P.renk(cizgi))
    return P.dondur(a)


# ---------- pencere ----------

class _Onizleme(QWidget):
    def __init__(self, zemin):
        super().__init__()
        self.zemin, self.im = zemin, None
        self.setMinimumSize(420, 130)

    def yaz(self, a):
        self.a = a
        self.im = None if a is None else QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888)
        self.update()

    def paintEvent(self, _):
        c = QPainter(self)
        c.fillRect(self.rect(), self.zemin)
        if self.im:
            W, H = self.im.width(), self.im.height()
            o = min((self.width() - 16) / W, (self.height() - 16) / H, 8)
            o = int(o) if o >= 1 else o
            c.drawImage(QRectF(round((self.width() - W * o) / 2), round((self.height() - H * o) / 2), W * o, H * o), self.im, QRectF(0, 0, W, H))


class YaziPenceresi(QDialog):
    son = {}  # pencere yeniden açılınca ayarlar kalsın

    def __init__(self, ebeveyn, renkler, zemin):
        super().__init__(ebeveyn)
        self.setWindowTitle("Yazı ekle")
        self.renkler, self.im = renkler, None
        f = QFormLayout(self)
        self.onizle = _Onizleme(zemin)
        self.metin = QPlainTextEdit(tabChangesFocus=True, placeholderText="Yazını buraya yaz")
        self.metin.setFixedHeight(64)
        self.tip, self.boy, self.aralik, self.satir, self.hiza = QComboBox(), QSpinBox(), QSpinBox(), QSpinBox(), QComboBox()
        for i, (ad, *_) in enumerate(KENDI):
            self.tip.addItem(ad, i)
        self.tip.insertSeparator(len(KENDI))
        for ad in QFontDatabase().families():
            self.tip.addItem(ad, ad)
        self.tip.setMaxVisibleItems(16)
        self.aralik.setRange(0, 16)
        self.aralik.setValue(1)
        self.aralik.setSuffix(" piksel")
        self.satir.setRange(-8, 32)
        self.satir.setValue(1)
        self.satir.setSuffix(" piksel")
        self.hiza.addItems(("Sola", "Ortaya", "Sağa"))
        self.cizgi = QCheckBox("Çevresine ikinci renkle çizgi")
        self.bilgi = QLabel(objectName="ipucu")
        f.addRow(self.onizle)
        f.addRow(self.metin)
        for ad, w in (("Yazı tipi", self.tip), ("Boy", self.boy), ("Harf arası", self.aralik), ("Satır arası", self.satir), ("Hizala", self.hiza), ("", self.cizgi), ("", self.bilgi)):
            f.addRow(ad, w)
        dugmeler = _dugmeler(self)
        self.tamam = next(b for b in dugmeler.buttons() if dugmeler.buttonRole(b) == dugmeler.AcceptRole)
        f.addRow(dugmeler)
        self._tip()
        for ad, v in self.son.items():
            w = getattr(self, ad)
            if ad == "tip":
                w.setCurrentIndex(max(0, w.findData(v)))
                self._tip()
            elif ad == "hiza":
                w.setCurrentIndex(v)
            elif ad == "cizgi":
                w.setChecked(v)
            else:
                w.setValue(v)
        self.tip.currentIndexChanged.connect(self._tip)
        self.hiza.currentIndexChanged.connect(self._yaz)
        self.metin.textChanged.connect(self._yaz)
        self.cizgi.toggled.connect(self._yaz)
        for k in (self.boy, self.aralik, self.satir):
            k.valueChanged.connect(self._yaz)
        self._yaz()
        self.metin.setFocus()

    def _tip(self, *_):
        kendi = isinstance(self.tip.currentData(), int)
        self.boy.blockSignals(True)
        self.boy.setRange(*((1, 16) if kendi else (5, 200)))
        self.boy.setSuffix(" kat" if kendi else " piksel")
        self.boy.setValue(1 if kendi else 12)
        self.boy.blockSignals(False)
        self._yaz()

    def _yaz(self, *_):
        m = yazi_maskesi(self.metin.toPlainText()[:500], self.tip.currentData() or 0, self.boy.value(), self.aralik.value(), self.satir.value(), self.hiza.currentIndex())
        self.im = None if m is None else yazi_resmi(m, self.renkler[0], self.renkler[1] if self.cizgi.isChecked() else None)
        self.onizle.yaz(self.im)
        self.tamam.setEnabled(self.im is not None)
        self.bilgi.setText("%d x %d piksel" % self.im.shape[1::-1] if self.im is not None else "Rengi, sol tuş rengi")

    def accept(self):
        YaziPenceresi.son = {"tip": self.tip.currentData(), "boy": self.boy.value(), "aralik": self.aralik.value(), "satir": self.satir.value(),
                             "hiza": self.hiza.currentIndex(), "cizgi": self.cizgi.isChecked()}
        super().accept()
