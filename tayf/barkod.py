# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Barkod: ürün (EAN, UPC), koli (ITF-14) ve serbest (Code 128, Code 39) kodlar; içeriğini de taşıyan tek renkli şekil katmanı ve penceresi."""
import re

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPixmap, QTransform
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout

from katman import sekil_katmani, vektor_katmani, yoldan

EN_COK = 80  # karakter; daha uzunu kâğıda sığmayacak kadar geniş olur
# ad: (açıklama, örnek, bir ince çizginin normal eni mm, soldaki ve sağdaki boşluk çizgi eni)
TURLER = {"ean13": ("Ürün barkodu (EAN-13)", "8690000000005", 0.33, 11, 7), "ean8": ("Küçük ürün barkodu (EAN-8)", "86900003", 0.33, 7, 7),
          "upca": ("Amerika ürün barkodu (UPC-A)", "036000291452", 0.33, 9, 9), "itf14": ("Koli barkodu (ITF-14)", "18690000000002", 0.5, 10, 10),
          "code128": ("Harf ve rakam (Code 128)", "TAYF-2026", 0.33, 10, 10), "code39": ("Eski okuyucular için (Code 39)", "TAYF 39", 0.33, 10, 10)}
HANE = {"ean13": 13, "ean8": 8, "upca": 12, "itf14": 14}
_SOL = "0001101 0011001 0010011 0111101 0100011 0110001 0101111 0111011 0110111 0001011".split()
_SAG = ["".join("10"[int(b)] for b in s) for s in _SOL]
_TERS = [s[::-1] for s in _SAG]  # sol yarının çift eşlikli hâli
_ESLIK = "LLLLLL LLGLGG LLGGLG LLGGGL LGLLGG LGGLLG LGGGLL LGLGLG LGLGGL LGGLGL".split()
_ITF = "00110 10001 01001 11000 00101 10100 01100 00011 10010 01010".split()
# Çizgi ve boşlukların enleri, sırayla
_128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "
        "221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "
        "231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
        "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
        "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "
        "114131 311141 411131 211412 211214 211232 2331112").split()
_39 = dict(zip("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. *$/+%", (
    "000110100 100100001 001100001 101100000 000110001 100110000 001110000 000100101 100100100 001100100 100001001 001001001 101001000 000011001 "
    "100011000 001011000 000001101 100001100 001001100 000011100 100000011 001000011 101000010 000010011 100010010 001010010 000000111 100000110 "
    "001000110 000010110 110000001 011000001 111000000 010010001 110010000 011010000 010000101 110000100 011000100 010010100 010101000 010100010 "
    "010001010 000101010").split()))


def denetim(rakamlar):
    """GS1 denetim rakamı: sağdan başlayarak rakamlar 3, 1, 3... ile çarpılır."""
    return str(-sum(int(r) * (3 if i % 2 == 0 else 1) for i, r in enumerate(reversed(rakamlar))) % 10)


def duzelt(tur, metin):
    """Yazılan içeriğin barkoda basılacak hâli; eksik denetim rakamını ekler, geçersizse nedenini söyler."""
    metin = metin.strip()
    if not metin:
        raise ValueError("Barkodun içeriği boş.")
    if n := HANE.get(tur):
        r = re.sub(r"[\s-]", "", metin)
        if not re.fullmatch(r"[0-9]+", r) or len(r) not in (n - 1, n):
            raise ValueError(f"Bu barkod {n} rakam ister; son rakamı yazmazsan ({n - 1} rakam) Tayf hesaplar.")
        d = denetim(r[:n - 1])
        if len(r) == n and r[-1] != d:
            raise ValueError(f"Son rakam tutmuyor: {r[:-1]} için {d} olmalı. Numarayı yeniden denetle.")
        return r[:n - 1] + d
    if len(metin) > EN_COK:
        raise ValueError(f"Barkodun içeriği en çok {EN_COK} karakter olur.")
    if tur == "code39":
        metin = metin.upper()
        if kotu := [h for h in metin if h not in _39 or h == "*"]:
            raise ValueError(f"Code 39 yalnız İngilizce büyük harf, rakam ve - . $ / + % alır; “{kotu[0]}” olmaz.")
    elif kotu := [h for h in metin if not " " <= h <= "~"]:
        raise ValueError(f"Code 128 yalnız İngilizce harf, rakam ve işaret alır; “{kotu[0]}” olmaz. Türkçe harf için QR kod kullan.")
    return metin


def _enler(enler):
    """Çizgi, boşluk, çizgi... enleri -> 1 ve 0'lar."""
    return "".join("10"[i % 2] * int(e) for i, e in enumerate(enler))


def _kod128(metin):
    """Uzun rakam dizileri C kümesinde ikişer ikişer yazılır, kalanı B kümesinde."""
    kod, kume, i = [], None, 0
    while i < len(metin):
        n = re.match(r"[0-9]*", metin[i:])[0]
        yeter = 2 if len(n) == len(metin) == 2 else 4 if not kod or i + len(n) == len(metin) else 6
        if kume != "C" and len(n) >= yeter and (len(n) % 2 == 0 or not kod):
            kod.append(99 if kod else 105)
            kume = "C"
        elif kume == "C" and len(n) < 2 or kume is None:
            kod.append(100 if kod else 104)
            kume = "B"
        if kume == "C":
            kod.append(int(metin[i:i + 2]))
            i += 2
        else:
            kod.append(ord(metin[i]) - 32)
            i += 1
    kod.append((kod[0] + sum(i * k for i, k in enumerate(kod))) % 103)
    return "".join(_enler(_128[k]) for k in [*kod, 106])


def cizgiler(tur, metin):
    """Barkodun ince çizgi eninde 1 (siyah) ve 0'ları. metin: duzelt'ten geçmiş."""
    if tur == "upca":
        return cizgiler("ean13", "0" + metin)
    if tur == "ean13":
        sol = "".join((_SOL if e == "L" else _TERS)[int(r)] for r, e in zip(metin[1:7], _ESLIK[int(metin[0])]))
        return f"101{sol}01010{''.join(_SAG[int(r)] for r in metin[7:])}101"
    if tur == "ean8":
        return f"101{''.join(_SOL[int(r)] for r in metin[:4])}01010{''.join(_SAG[int(r)] for r in metin[4:])}101"
    if tur == "code39":
        return "0".join(_enler("13"[int(b)] for b in _39[h]) for h in f"*{metin}*")
    if tur == "itf14":
        ic = "".join(a + b for i in range(0, 14, 2) for a, b in zip(_ITF[int(metin[i])], _ITF[int(metin[i + 1])]))
        return "1010" + _enler("13"[int(b)] for b in ic) + "11101"
    return _kod128(metin)


def _rakam(yol, metin, f, sol, sag, ust):
    """metin'i sol ile sag arasına ortalar."""
    en = QFontMetricsF(f).horizontalAdvance(metin)
    yol.addText(QPointF((sol + sag - en) / 2, ust + QFontMetricsF(f).capHeight()), f, metin)


def _yol(tur, metin, yazili):
    """Barkodun yolu; bir ince çizginin eni 1'dir. Ürün kodlarında kenar ve orta çizgiler rakamların arasına iner."""
    m, urun = cizgiler(tur, metin), tur in ("ean13", "ean8", "upca")
    n = len(m)
    boy = {"ean13": 69, "upca": 69, "ean8": 55, "itf14": 64}.get(tur, max(40, n * 0.2))
    yol, i = QPainterPath(), 0
    uzun = {*range(3), *range(n // 2 - 2, n // 2 + 3), *range(n - 3, n)} if urun and yazili else set()
    if uzun and tur == "upca":
        uzun |= {*range(10), *range(n - 10, n)}
    while i < n:
        j = i
        while j < n and m[j] == m[i] and (j in uzun) == (i in uzun):
            j += 1
        if m[i] == "1":
            yol.addRect(QRectF(i, 0, j - i, boy + (5 if i in uzun else 0)))
        i = j
    if tur == "itf14":  # koliye basılırken mürekkep eşit dağılsın diye çerçeve
        yol.addRect(QRectF(-12, -4, n + 24, 4.5))
        yol.addRect(QRectF(-12, boy - 0.5, n + 24, 4.5))
    if yazili:
        f = QFont("Segoe UI" if tur not in ("ean13", "ean8", "upca") else "Arial")
        f.setPixelSize(100)
        f.setPixelSize(max(1, round(100 * 7 / max(QFontMetricsF(f).capHeight(), 1))))  # rakam boyu 7 çizgi eni
        ust = boy + (7 if tur == "itf14" else 2.5)
        if tur == "ean13":
            _rakam(yol, metin[0], f, -10, -2, ust)
        if tur in ("ean13", "upca"):
            sol, sag = (metin[1:7], metin[7:]) if tur == "ean13" else (metin[1:6], metin[6:11])
            bas, son = (3, 95 - 3) if tur == "ean13" else (10, 95 - 10)
            if tur == "upca":
                _rakam(yol, metin[0], f, -8, -2, ust)
                _rakam(yol, metin[11], f, 97, 103, ust)
        elif tur == "ean8":
            sol, sag, bas, son = metin[:4], metin[4:], 3, 64
        if urun:
            for t, a, b in ((sol, bas, n / 2 - 2.5), (sag, n / 2 + 2.5, son)):
                for i, r in enumerate(t):
                    _rakam(yol, r, f, a + (b - a) * i / len(t), a + (b - a) * (i + 1) / len(t), ust)
        else:
            _rakam(yol, metin, f, 0, n, ust)
    return yol


def _yollar(b, x, y, ince):
    """b: {"tur", "metin", "yazili"}. x, y: ilk çizginin sol üstü; ince: bir ince çizginin eni."""
    yollar = yoldan(QTransform().translate(x, y).scale(ince, ince).map(_yol(b["tur"], duzelt(b["tur"], b["metin"]), b["yazili"])))
    for t in yollar:
        t["kapali"] = True
    return yollar


def oku(b):
    """Dosyadan gelen barkod bilgisi; bozuksa None."""
    if not isinstance(b, dict) or b.get("tur") not in TURLER or not isinstance(b.get("metin"), str):
        return None
    return {"tur": b["tur"], "metin": b["metin"][:200], "yazili": bool(b.get("yazili", True))}


def alanli(metin):
    """Listeden doldurulacak {Sütun} var; barkod ancak listeden üretirken belli olur."""
    return bool(re.search(r"\{[^{}\n]{1,60}\}", metin))


def _cizilen(b):
    """{Sütun} yazılı barkod, doldurulana dek örneğiyle görünür."""
    return {**b, "metin": TURLER[b["tur"]][1]} if alanli(b["metin"]) else b


def katmanlar(b, x, y, ince, grup=1):
    """[beyaz zemin, barkod], aynı grupta. x, y: ortası; ince: bir ince çizginin eni, piksel. Zemin okuyucunun istediği boşluğu da kaplar."""
    k = vektor_katmani("Barkod", _yollar(_cizilen(b), 0, 0, ince), "#000000", None, 1)
    k.vektor.update(barkod={**b, "ince": ince}, kural="sar")
    _, _, _, sol, sag = TURLER[b["tur"]]
    n = len(cizgiler(b["tur"], duzelt(b["tur"], _cizilen(b)["metin"])))
    w, h = k.boyut()
    a, c = min(-sol * ince, k.x - w / 2), max((n + sag) * ince, k.x + w / 2)
    ust, alt = k.y - h / 2 - 2 * ince, k.y + h / 2 + 2 * ince
    dx, dy = x - (a + c) / 2, y - (ust + alt) / 2
    k.x, k.y = k.x + dx, k.y + dy
    z = sekil_katmani("Barkod zemini", "dikdortgen", QPointF(a + dx, ust + dy), QPointF(c + dx, alt + dy), 1, True, QColor("#ffffff"))
    z.grup = k.grup = grup
    return [z, k]


def yaz(k, b, zemin=None):
    """Var olan barkodu değiştirir; ortası ve rengi kalır. zemin: beyaz zemini, yeni ene uyar.
    Zemin verilmezse (listeden üretim) barkod eski enine sığar: uzun içeriğin çizgileri incelir, kısa olan ortalanır."""
    ince, x, y, w = k.vektor["barkod"]["ince"], k.x, k.y, k.vektor["w"]
    z, yeni = katmanlar(b, 0, 0, ince)
    if not zemin and yeni.vektor["w"] > w:
        z, yeni = katmanlar(b, 0, 0, ince * (w - 2) / (yeni.vektor["w"] - 2))  # 2: oturt'un bıraktığı pay
    k.vektor = {**k.vektor, **{a: yeni.vektor[a] for a in ("yollar", "w", "h", "barkod")}}
    if zemin:
        fark = QTransform().rotate(k.aci).scale(k.olcek, k.olcek).map(QPointF(z.x - yeni.x, z.y - yeni.y))
        zemin.vektor = {**zemin.vektor, **{a: z.vektor[a] for a in ("yollar", "w", "h")}}
        zemin.x, zemin.y, zemin.olcek, zemin.aci = x + fark.x(), y + fark.y(), k.olcek, k.aci
        zemin.degisti()
    k.degisti()


class BarkodPenceresi(QDialog):
    def __init__(self, ebeveyn, b=None):
        super().__init__(ebeveyn)
        self.setWindowTitle("Barkod")
        self.setMinimumWidth(420)
        b = b or {"tur": "ean13", "metin": "", "yazili": True}
        self.tur, self.metin, self.yazili, self.gorunus, self.durum = QComboBox(), QLineEdit(b["metin"]), QCheckBox("Rakamları altına yaz"), QLabel(alignment=Qt.AlignCenter), QLabel(wordWrap=True)
        for a, (ad, *_) in TURLER.items():
            self.tur.addItem(ad, a)
        self.tur.setCurrentIndex(self.tur.findData(b["tur"]))
        self.yazili.setChecked(b["yazili"])
        self.metin.setMaxLength(200)
        self.gorunus.setFixedHeight(130)
        self.durum.setMinimumHeight(40)
        f = QFormLayout()
        f.addRow("Tür", self.tur)
        f.addRow("İçerik", self.metin)
        f.addRow("", self.yazili)
        d = QVBoxLayout(self)
        d.addLayout(f)
        d.addWidget(self.gorunus)
        d.addWidget(self.durum)
        d.addWidget(QLabel("Satılacak ürünün numarasını GS1 Türkiye verir; Tayf numara üretmez, yalnız çizer. "
                           "Listeden üretirken {Barkod} gibi bir sütun adı yazarsan her sayfanınki ayrı olur. Basmadan önce bir okuyucuyla dene.", wordWrap=True))
        k = QDialogButtonBox()
        self.tamam = k.addButton("Tamam", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        k.accepted.connect(self.accept)
        k.rejected.connect(self.reject)
        d.addWidget(k)
        self.tur.currentIndexChanged.connect(self._goster)
        self.metin.textChanged.connect(self._goster)
        self.yazili.toggled.connect(self._goster)
        self._goster()

    def deger(self):
        return {"tur": self.tur.currentData(), "metin": self.metin.text().strip(), "yazili": self.yazili.isChecked()}

    def _goster(self, *_):
        b, hata = self.deger(), ""
        self.metin.setPlaceholderText(f"Örnek: {TURLER[b['tur']][1]}")
        try:
            if not alanli(b["metin"]):
                duz = duzelt(b["tur"], b["metin"])
                if duz != b["metin"]:
                    hata = f"Basılacak: {duz}"
        except ValueError as h:
            self.tamam.setEnabled(False)
            self.gorunus.clear()
            self.durum.setText(str(h) if b["metin"] else "İçeriği yaz.")
            return
        self.tamam.setEnabled(True)
        self.durum.setText(hata or ("Görünen örnektir; içerik listeden gelecek." if alanli(b["metin"]) else ""))
        yol, o = _yol(b["tur"], duzelt(b["tur"], _cizilen(b)["metin"]), b["yazili"]), self.devicePixelRatioF()
        r = yol.boundingRect().adjusted(-10, -5, 10, 5)
        k = min(380 / r.width(), 126 / r.height())
        p = QPixmap(round(r.width() * k * o), round(r.height() * k * o))
        p.setDevicePixelRatio(o)
        p.fill(Qt.white)
        c = QPainter(p)
        c.setRenderHint(QPainter.Antialiasing)
        c.scale(k, k)
        c.translate(-r.topLeft())
        c.fillPath(yol, Qt.black)
        c.end()
        self.gorunus.setPixmap(p)
