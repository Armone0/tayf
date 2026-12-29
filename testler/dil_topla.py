# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Koddaki ekrana çıkabilecek yazıları toplar. Çevrilmemişleri görmek için: python testler/dil_topla.py

Yalnız ekran yazısına benzeyenler alınır: Türkçe harf, boşluk ya da büyük harfle başlayan söz. f-metinlerin değişen yerleri {} olur.
"""
import ast
import json
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
SOZLUK = KOK / "tayf" / "dil" / "en.json"
# Ekrana yazmayanlar: yapay zekânın okuduğu araç tanımları ve bilgisi
DISARIDA = {"yapay.py", "yapaymuzik.py", "yapaytahta.py", "rehber.py", "bilgi.py", "dil.py"}
_YER = re.compile(r"\{[A-Za-z_]\w*(?:[!:][^{}]*)?\}")

# Ekrana çıkmayan metinler: XML, EPS, stil, kısayol, tek parça İngilizce ad
_TEKNIK = re.compile(r"""\S*</?(?!(?:b|i|u|p|br|h\d|a|ul|ol|li|td|tr|table|small|center)\b)[?!<\w]|%%|/\w+ \S|/\w+ \{|q \{|param\(|\d+ dict |.*\b(?:rg|bind def|rectfill|rectclip|scale|filter>>)\b
    |Q[A-Z]\w+[ :,{]|[a-z-]+:[ ]?[^;]+;?$|(?:(?:Ctrl|Shift|Alt)\+)+\S+$|(?:\./+)?(?:\{\}[A-Za-z]\w*/?)+$|[A-Za-z]*[a-z\d][A-Z]\w*$""", re.X | re.S)


# Parçaları kodda ayrı duran, ekranda birleşen yazılar
EK = {"{} makamı": "makam.py", "Düz yazı": "cevir.py", "{} dikey": "uygulama.py", "{} yatay": "uygulama.py", "Çizginin başı": "katman.py", "Çizginin sonu": "katman.py",
      "Kalite {}": "cevirpencere.py", "gizli": "uygulama.py", "Kare {}/{}": "pikselciz.py", " kat": "pikselyazi.py", "notun için N": "tahtasunum.py", "Sağ tık: araçlar ve renkler": "cizim.py", "Boş yere sağ tık: araçlar ve renkler": "cizim.py", "VST3 efektleri": "muzik.py",
      **{f"{a} {b}": "parcalar.py" for a in ("Sağ paneli", "Sol paneli", "Araç çubuğunu") for b in ("gizle", "göster")},
      **{f"{a} {b}": "pikselciz.py" for a in ("Üst", "Orta", "Alt") for b in ("sol", "orta", "sağ")}}


def benziyor(s):
    s = s.strip()
    if _TEKNIK.match(s) and not re.search("[çğışöüÇĞİÖŞÜ]", s):
        return False
    if not re.search(r"[^\W\d_]{2}", s) or re.search(r"[;{]\s*\n\s*(?:[\w-]+\s*:|\}|Q[A-Z])|^\s*#[0-9a-fA-F]{6}|^[MmLl][-\d. ]", s):
        return False
    return bool(re.search("[çğıöşüâîÇĞİÖŞÜ]", s) or re.match(r"[^\w{]*[A-Z][a-z]", s) or re.search(r"[^\W\d_]{2,}[,.:]? +\S", s) or re.search(r"\{\}['’]?\s*[^\W\d_]", s))


def dosyadaki(yol):
    agac, atla, L = ast.parse(yol.read_text(encoding="utf-8")), set(), []
    for d in ast.walk(agac):
        if isinstance(d, (ast.Module, ast.FunctionDef, ast.ClassDef)) and d.body and isinstance(d.body[0], ast.Expr) and isinstance(d.body[0].value, ast.Constant):
            atla.add(id(d.body[0].value))
        elif isinstance(d, ast.JoinedStr):
            atla.update(id(v) for v in d.values)
            atla.update(id(v) for x in d.values if isinstance(x, ast.FormattedValue) and x.format_spec for v in ast.walk(x.format_spec))

    def gez(d):
        if id(d) not in atla:
            s = d.value if isinstance(d, ast.Constant) and isinstance(d.value, str) else None
            if isinstance(d, ast.JoinedStr):
                s = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in d.values)
            elif s:
                s = _YER.sub("{}", s)
            for x in (s or "").split(";;"):  # dosya türleri tek tek çevrilir
                x = x.strip().replace("&", "", 1) if re.search(r"&\w", x) else x.strip()
                if benziyor(x):
                    L.append(x)
        for c in ast.iter_child_nodes(d):
            gez(c)
    gez(agac)
    return L


def yazilar():
    """{yazı: ilk geçtiği dosya}"""
    d = {}
    for f in sorted((KOK / "tayf").glob("*.py")):
        if f.name not in DISARIDA:
            for s in dosyadaki(f):
                d.setdefault(s, f.name)
    return {**EK, **d}


def eksikler():
    var = json.loads(SOZLUK.read_text(encoding="utf-8")) if SOZLUK.exists() else {}
    return {s: f for s, f in yazilar().items() if s not in var}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for s, f in eksikler().items():
        print(f"{f}\t{s!r}")
