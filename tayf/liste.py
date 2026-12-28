# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Listeden toplu üretim: belgedeki {Sütun adı} yerlerine tablonun her satırı yazılır (sertifika, kartvizit, davetiye)."""
import csv
import io
import re
from pathlib import Path

import akis
import barkod
import qr
from arsiv import duz
from sayfa import EN_COK, NUMARA

ALAN = re.compile(r"\{([^{}\n]{1,60})\}")


def satirlar(yol):
    """CSV -> dolu satırlar. Excel'in Türkçe kaydettiği (noktalı virgüllü, cp1254) dosyalar da açılır."""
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
        sonuc = [[h.strip() for h in s] for s in csv.reader(io.StringIO(t, newline=""), delimiter=max(";\t,", key=ilk.count))]
    except csv.Error as e:
        raise ValueError(f"Liste okunamadı: {e}") from e
    if not (sonuc := [s for s in sonuc if any(s)]):
        raise ValueError("Listede yazı yok.")
    return sonuc


def oku(yol):
    """CSV -> (sütun adları, satırlar)."""
    L = satirlar(yol)
    if len(L) < 2:
        raise ValueError("Listede ilk satır sütun adları, altında en az bir satır olmalı.")
    return tablo(L[0], L[1:])


def tablo(sutunlar, satirlar):
    adlar = [duz(s) for s in sutunlar if s]
    if len(set(adlar)) < len(adlar):
        raise ValueError("Listede aynı adlı iki sütun var; birinin adını değiştir.")
    return [s for s in sutunlar if s], [{duz(a): v for a, v in zip(sutunlar, [*s, *[""] * len(sutunlar)]) if a} for s in satirlar]


def _metni(k):
    """Akan yazıda bütün metin: alan iki kutuya bölünmüş olabilir."""
    return k.yazi.get("akis", {}).get("tam", k.yazi["metin"]) if k.yazi else (v := k.vektor or {}).get("qr") or v.get("barkod", {}).get("metin", "")


def alanlar(katmanlar):
    """Yazılarda, QR kodlarda ve barkodlarda geçen {ad}'lar; sayfa numarası sayılmaz."""
    return list(dict.fromkeys(a for k in katmanlar for a in ALAN.findall(_metni(k)) if f"{{{a}}}" != NUMARA))


def eslesme(belge, sutunlar):
    """(listede olan alanlar, olmayan alanlar)"""
    var = {duz(s) for s in sutunlar}
    if any(duz(a.strip()) in var for L in (belge["ana"], *(L for _, L in belge.get("analar") or [])) for a in alanlar(L)):
        raise ValueError("Ana sayfadaki yazı herkeste aynıdır. {} içindeki yazıyı ana sayfadan kesip sayfaya yapıştır.")
    L = alanlar(k for s in belge["sayfalar"] for k in s)
    return [a for a in L if duz(a.strip()) in var], [a for a in L if duz(a.strip()) not in var]


def _doldur(k, satir, no=0):
    if k.yazi and k.yazi.get("akis"):  # her satırın akışı ayrıdır; kutulara akis.akit böler
        a, k = k.yazi["akis"], k.kopya()
        k.yazi = {**k.yazi, "metin": "", "akis": {**a, "id": f"{a['id'][:30]}-{no}", "tam": ALAN.sub(lambda m: satir.get(duz(m[1].strip()), m[0]), a["tam"]), "bas": 0, "uz": 0}}
        k.degisti()
        return k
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
    elif k.vektor.get("qr"):
        qr.yaz(k, yeni)
    else:
        try:
            barkod.yaz(k, {**k.vektor["barkod"], "metin": yeni})
        except ValueError as h:
            raise ValueError(f"Listenin {no + 1}. satırındaki barkod “{yeni}” çizilemedi. {h}") from h
    return k


def uret(belge, satirlar):
    """Her satır için belgenin bütün sayfaları; şablona dokunmaz."""
    n = len(satirlar) * len(belge["sayfalar"])
    if n > EN_COK:
        raise ValueError(f"{n} sayfa çıkıyor, bir belgede en çok {EN_COK} sayfa olur. Listeyi böl.")
    h = [*(belge.get("hangi") or []), *[0] * len(belge["sayfalar"])][:len(belge["sayfalar"])]
    return {"bilgi": dict(belge["bilgi"]), "ana": belge["ana"], "analar": list(belge.get("analar") or []), "hangi": h * len(satirlar),
            "notlar": (belge.get("notlar") or []) * len(satirlar),
            "sayfalar": akis.akit([[_doldur(k, r, i) for k in s] for i, r in enumerate(satirlar) for s in belge["sayfalar"]])}
