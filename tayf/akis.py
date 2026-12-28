# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Kutudan kutuya, sayfadan sayfaya akan yazı. Zincirdeki her kutu bütün metni ("tam") ve kendi payının yerini taşır;
kutu silinince yazısı kaybolmaz, kalan kutulara akar. yazi["akis"] = {"id", "sira", "tam", "bas", "uz", "ek"}."""
import math
import uuid

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFontMetricsF, QTextLayout, QTextOption


def _duz_ek(metin):
    """Paragrafın ortasında bölünen kutunun son satırı da iki yana yaslansın diye ardından gelen sözcük."""
    return (metin.split(None, 1) or [""])[0][:80]


def satir_yeri(k, boy, cikis):
    """(ilk satırın üstü, satırdan satıra iniş), kutunun pikseliyle. boy, cikis: harf yüksekliği ve taban çizgisinin satır üstüne uzaklığı.
    Kutu ızgaraya oturuyorsa taban çizgileri sayfadaki çizgilere denk gelir; satır aralığı çizginin en yakın katı olur."""
    y = k.yazi
    inis, g = boy * y["aralik"] / 100, y.get("izgara")
    if not g or k.aci % 360 or k.pers:
        return 0.0, inis
    adim, bas = g
    ust = k.y - y["yuk"] / 2 * k.olcek  # yazının üst kenarı sayfada
    ilk = math.ceil((ust + cikis * k.olcek - bas) / adim - 1e-6) * adim + bas
    return (ilk - ust) / k.olcek - cikis, max(1, math.ceil(inis * k.olcek / adim - 0.25)) * adim / k.olcek


def sigan(k, metin):
    """k kutusuna metnin başından kaç harf sığar? Bir satır bile sığmazsa 0."""
    y, f = k.yazi, k._font()
    olcu, i = QFontMetricsF(f), 0
    ust, inis = satir_yeri(k, olcu.height(), olcu.ascent())
    secenek = QTextOption(Qt.AlignLeft)
    secenek.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    while i <= len(metin):
        son = metin.find("\n", i)
        son = len(metin) if son < 0 else son
        d = QTextLayout(metin[i:son], f)
        d.setTextOption(secenek)
        d.beginLayout()
        while (s := d.createLine()).isValid():
            s.setLineWidth(y["en"])
            if ust + olcu.height() > y["yuk"] + 0.5:
                d.endLayout()
                return i + s.textStart()
            ust += inis
        d.endLayout()
        i = son + 1
    return len(metin)


def yeni(k, sira=0, kimlik=None, tam=None):
    m = k.yazi["metin"]
    k.yazi = {**k.yazi, "akis": {"id": kimlik or uuid.uuid4().hex[:12], "sira": sira, "tam": m if tam is None else tam, "bas": 0, "uz": len(m), "ek": ""}}


def zincirler(sayfalar):
    """{id: [(sayfa, katman sırası, katman)]}, akış sırasıyla. Aynı yerin kopyası (çoğaltılan sayfa, yapıştırılan kutu) zincire girmez; onlar ikinci sonuçtadır."""
    d, kopya = {}, []
    for i, L in enumerate(sayfalar):
        for j, k in enumerate(L):
            if k.yazi and k.yazi.get("akis"):
                a = k.yazi["akis"]
                z = d.setdefault(a["id"], {})
                if a["sira"] in z:
                    kopya.append((i, j, k))
                else:
                    z[a["sira"]] = i, j, k
    return {kimlik: [z[s] for s in sorted(z)] for kimlik, z in d.items()}, kopya


def _tam(L):
    """Zincirin bütün metni: kutularda elle değiştirilen paylar yerine konmuş."""
    a = next((k.yazi["akis"] for *_, k in L if k.yazi["akis"].get("yeni")), None)
    if a:
        return a["tam"]
    tam = L[0][2].yazi["akis"]["tam"]
    for *_, k in sorted(L, key=lambda x: -x[2].yazi["akis"]["bas"]):
        a = k.yazi["akis"]
        if k.yazi["metin"] != tam[a["bas"]:a["bas"] + a["uz"]]:
            tam = tam[:a["bas"]] + k.yazi["metin"] + tam[a["bas"] + a["uz"]:]
    return tam


def akit(sayfalar, acik=-1):
    """Zincirleri yeniden böler; değişen sayfaların yeni listeleriyle birlikte sayfaları döndürür. acik: katmanları yerinde
    değişebilen sayfa. Öbür sayfalar geçmişle paylaşılır, değişecek katmanı kopyalanır."""
    zincir, kopya = zincirler(sayfalar)
    sonuc, acilan = list(sayfalar), {acik}

    def yaz(i, j, k, yazi):
        if i not in acilan:
            sonuc[i] = list(sonuc[i])
            acilan.add(i)
        if i != acik:
            k = sonuc[i][j] = k.kopya()
        k.yazi = yazi
        k.degisti()
    for i, j, k in kopya:
        yaz(i, j, k, {a: v for a, v in k.yazi.items() if a != "akis"})
    for L in zincir.values():
        tam, bas = _tam(L), 0
        for n, (i, j, k) in enumerate(L):
            kalan = tam[bas:]
            son = n == len(L) - 1 or not k.kutulu()
            uz = len(kalan) if son else sigan(k, kalan)
            ek = _duz_ek(kalan[uz:]) if 0 < uz < len(kalan) and kalan[uz - 1] != "\n" else ""
            a = {"id": k.yazi["akis"]["id"], "sira": k.yazi["akis"]["sira"], "tam": tam, "bas": bas, "uz": uz, "ek": ek}
            if a != k.yazi["akis"] or k.yazi["metin"] != kalan[:uz]:
                yaz(i, j, k, {**k.yazi, "metin": kalan[:uz], "akis": a})
            bas += uz
    return sonuc


def ayir(k, L):
    """k zincirden çıkar, kendi payı onda kalır ve zincirden silinir. L: zincirin kutuları (canlı ya da kopyalanabilir)."""
    a = k.yazi["akis"]
    tam = _tam(L)
    tam = tam[:a["bas"]] + tam[a["bas"] + len(k.yazi["metin"]):]
    k.yazi = {x: v for x, v in k.yazi.items() if x != "akis"}
    k.degisti()
    return tam


def oku(a):
    """Dosyadan gelen akış bilgisi; bozuksa None (yazı kutuda düz yazı olarak kalır)."""
    try:
        d = {"id": str(a["id"])[:40], "sira": float(a["sira"]), "tam": str(a["tam"]), "bas": int(a["bas"]), "uz": int(a["uz"]), "ek": str(a.get("ek") or "")[:80]}
    except (KeyError, TypeError, ValueError):
        return None
    return d if math.isfinite(d["sira"]) and 0 <= d["bas"] <= len(d["tam"]) and 0 <= d["uz"] <= len(d["tam"]) - d["bas"] else None
