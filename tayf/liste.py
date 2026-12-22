# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Listeden toplu üretim: belgedeki {Sütun adı} yerlerine tablonun her satırı yazılır (sertifika, kartvizit, davetiye)."""
import csv
import io
import re
from pathlib import Path

import qr
from arsiv import duz
from sayfa import EN_COK, NUMARA

ALAN = re.compile(r"\{([^{}\n]{1,60})\}")


def oku(yol):
    """CSV -> (sütun adları, satırlar). Excel'in Türkçe kaydettiği (noktalı virgüllü, cp1254) dosyalar da açılır."""
    b = Path(yol).read_bytes()
    if b[:2] == b"PK":
        raise ValueError("Bu bir Excel dosyası. Excel'de Farklı Kaydet > CSV UTF-8 ile kaydedip onu seç.")
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        t = b.decode("utf-16", "replace")
    else:
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp1254", "replace")
    ilk = t.lstrip().split("\n")[0]
    try:
        satirlar = [[h.strip() for h in s] for s in csv.reader(io.StringIO(t, newline=""), delimiter=max(";\t,", key=ilk.count))]
    except csv.Error as e:
        raise ValueError(f"Liste okunamadı: {e}") from e
    satirlar = [s for s in satirlar if any(s)]
    if len(satirlar) < 2:
        raise ValueError("Listede ilk satır sütun adları, altında en az bir satır olmalı.")
    return tablo(satirlar[0], satirlar[1:])


def tablo(sutunlar, satirlar):
    adlar = [duz(s) for s in sutunlar if s]
    if len(set(adlar)) < len(adlar):
        raise ValueError("Listede aynı adlı iki sütun var; birinin adını değiştir.")
    return [s for s in sutunlar if s], [{duz(a): v for a, v in zip(sutunlar, [*s, *[""] * len(sutunlar)]) if a} for s in satirlar]


def _metni(k):
    return k.yazi["metin"] if k.yazi else (k.vektor or {}).get("qr", "")


def alanlar(katmanlar):
    """Yazılarda ve QR kodlarda geçen {ad}'lar; sayfa numarası sayılmaz."""
    return list(dict.fromkeys(a for k in katmanlar for a in ALAN.findall(_metni(k)) if f"{{{a}}}" != NUMARA))


def eslesme(belge, sutunlar):
    """(listede olan alanlar, olmayan alanlar)"""
    var = {duz(s) for s in sutunlar}
    if any(duz(a.strip()) in var for a in alanlar(belge["ana"])):
        raise ValueError("Ana sayfadaki yazı herkeste aynıdır. {} içindeki yazıyı ana sayfadan kesip sayfaya yapıştır.")
    L = alanlar(k for s in belge["sayfalar"] for k in s)
    return [a for a in L if duz(a.strip()) in var], [a for a in L if duz(a.strip()) not in var]


def _doldur(k, satir):
    eski = _metni(k)
    yeni = ALAN.sub(lambda m: satir.get(duz(m[1].strip()), m[0]), eski)
    if yeni == eski:
        return k  # değişmeyen katman bütün sayfalarda aynı nesnedir, bellek kişi sayısıyla büyümez
    k = k.kopya()
    if not yeni.strip():
        k.gorunur = False  # hücre boşsa yeri boş kalır
    elif k.yazi:
        k.yazi["metin"] = yeni
        k.degisti()
    else:
        qr.yaz(k, yeni)
    return k


def uret(belge, satirlar):
    """Her satır için belgenin bütün sayfaları; şablona dokunmaz."""
    n = len(satirlar) * len(belge["sayfalar"])
    if n > EN_COK:
        raise ValueError(f"{n} sayfa çıkıyor, bir belgede en çok {EN_COK} sayfa olur. Listeyi böl.")
    return {"bilgi": dict(belge["bilgi"]), "ana": belge["ana"], "sayfalar": [[_doldur(k, r) for k in s] for r in satirlar for s in belge["sayfalar"]]}
