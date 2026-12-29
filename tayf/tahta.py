# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana'nın hesabı: tahtadaki öğeler, elle çizilmiş görünüm, şekle bağlanan oklar ve dosyası. Arayüzü bilmez."""
import base64
import hashlib
import heapq
import json
import math
import random
import re
from functools import lru_cache
from typing import NamedTuple

SEKILLER = ("kutu", "baklava", "elips")
CIZGILER = ("cizgi", "ok", "kalem")
TURLER = (*SEKILLER, *CIZGILER, "yazi", "resim", "cerceve")
DOKULAR, STILLER, UCLAR, HIZALAR = ("tarama", "capraz", "duz"), ("duz", "kesik", "nokta"), ("", "ok", "ucgen", "daire", "cubuk", "baklava"), ("sol", "orta", "sag")
DIKEYLER = "ust", "orta", "alt"
YAZI_TIPLERI = {"el": "Caveat", "duz": "Poppins", "kitap": "Lora"}
# Mürekkepler, açık ve koyu zeminde; zemin değişince aynı sıradaki karşılığına döner. İlki varsayılandır.
KOYULAR = "#22252b", "#c2412d", "#c77d12", "#2f7d4f", "#23767f", "#3b5fc0", "#8a4aa8"
ACIKLAR = "#f1efe9", "#f08a78", "#f0b658", "#7fcb9b", "#74c7d1", "#98b1f5", "#d09ce6"
DOLGULAR = "#f6c5b8", "#f8dd9e", "#bfe3c8", "#b5dfe3", "#c6d3f7", "#e3cdf0"
KOYU_DOLGULAR = "#7a3b30", "#6b5120", "#2f5c40", "#28575c", "#3a4a7d", "#5c3f70"  # koyu zeminde üstündeki açık yazı okunsun
KOYU, ACIK = KOYULAR[0], ACIKLAR[0]
CERCEVE = "#8a9099"  # açık ve koyu zeminde okunur
SINIR = 1_000_000  # tahta bundan uzağa gitmez
EN_COK_OGE, EN_COK_NOKTA = 20_000, 20_000


class Bag(NamedTuple):
    """Okun ya da çizginin ucunun bağlı olduğu öğe; u, v öğenin kutusundaki yer (0..1). sabit: uç tam o noktada durur; değilse ok oraya bakar, kenarda biter."""
    id: int
    u: float = 0.5
    v: float = 0.5
    sabit: bool = False


class Oge(NamedTuple):
    """x, y, w, h öğenin dönmemiş kutusudur; açı kutunun ortasında döndürür (derece). Çizgilerin noktaları kutunun köşesine göredir ve açıları yoktur."""
    id: int
    tur: str
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    aci: float = 0.0
    cizgi: str = KOYU
    dolgu: str = ""
    doku: str = "tarama"
    kalinlik: float = 2.0
    stil: str = "duz"
    puruz: int = 1
    yuvarlak: bool = True
    opaklik: float = 1.0
    tohum: int = 1
    noktalar: tuple = ()
    bas: Bag = None
    son: Bag = None
    uc_bas: str = ""
    uc_son: str = ""
    metin: str = ""
    tip: str = "el"
    boy: float = 28.0
    hiza: str = "orta"
    grup: int = 0
    resim: bytes = b""
    dik: bool = False  # dik açılı ok: ara noktaları kendisi bulur
    dirsek: float = 0.0  # dik açılı okun orta parçası kendi yerinden kaç birim kaydırıldı
    dikey: str = "orta"  # yazının şeklin içinde yukarıdan aşağı yeri
    sarma: float = 0.0  # yazı öğesinde satırın bölündüğü en; 0 ise satır bölünmez
    kilitli: bool = False  # tıklanmaz, taşınmaz, silinmez
    adres: str = ""  # bağlantı: internet adresi, "dosya:yolu" ya da "oge:numara" (tahtadaki bir öğe)
    kagit: bool = False  # kutu, köşesi kıvrık yapışkan not olarak çizilir; bunu bilmeyen yerde düz kutudur
    kirp: tuple = ()  # resmin görünen parçası: x0, y0, x1, y1 (0..1); boşsa tamamı


class Belge(NamedTuple):
    ogeler: tuple = ()  # alttan üste
    zemin: str = "#ffffff"


class Vurus(NamedTuple):
    """Çizilecek tek parça. yol: ("M", x, y), ("L", x, y), ("C", x1, y1, x2, y2, x, y) komutları. kalinlik 0 ise içi doldurulur."""
    yol: tuple
    renk: str
    kalinlik: float = 0.0
    kesik: tuple = ()


def yeni_id(b):
    return max((o.id for o in b.ogeler), default=0) + 1


def koyu_mu(renk):
    r, g, b = (int(renk[i:i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b < 110


def zemin_yaz(b, renk):
    """Zemini değiştirir. Açıktan koyuya geçerken hazır renkler okunur kalsın diye karşılıklarına döner."""
    return Belge(tuple(o._replace(cizgi=uyan(o.cizgi, renk), dolgu=uyan(o.dolgu, renk)) for o in b.ogeler), renk)


def uyan(r, zemin):
    """Hazır rengin o zemindeki karşılığı; başka renk olduğu gibi kalır."""
    acikta, koyuda = KOYULAR + DOLGULAR, ACIKLAR + KOYU_DOLGULAR
    eski, yeni = (acikta, koyuda) if koyu_mu(zemin) else (koyuda, acikta)
    return yeni[eski.index(r)] if r in eski else r


def kapali(o):
    """Son noktası ilkine dönen çizgi: içi boyanır, yazılır ve ona ok bağlanır."""
    return o.tur == "cizgi" and len(o.noktalar) > 3 and math.dist(o.noktalar[0], o.noktalar[-1]) < 0.5


def cizgi_mi(o):
    return o.tur in CIZGILER and not kapali(o)


def yazi_rengi(o):
    """Düz boyalı şeklin içindeki yazı, çizgi rengiyle okunmayacaksa siyaha ya da beyaza döner."""
    if not cizgi_mi(o) and o.dolgu and o.doku == "duz" and koyu_mu(o.dolgu) == koyu_mu(o.cizgi):
        return ACIK if koyu_mu(o.dolgu) else KOYU
    return o.cizgi


# ---------- yer ----------

def dondur(p, orta, derece):
    if not derece:
        return p
    a = math.radians(derece)
    x, y = p[0] - orta[0], p[1] - orta[1]
    return orta[0] + x * math.cos(a) - y * math.sin(a), orta[1] + x * math.sin(a) + y * math.cos(a)


def orta(o):
    return o.x + o.w / 2, o.y + o.h / 2


def yerel(o, p):
    """Tahtadaki nokta -> öğenin dönmemiş hâlindeki yeri."""
    return dondur(p, orta(o), -o.aci)


def kutusu(o):
    """Dönmüş öğeyi saran x0, y0, x1, y1."""
    L = [dondur(p, orta(o), o.aci) for p in ((o.x, o.y), (o.x + o.w, o.y), (o.x + o.w, o.y + o.h), (o.x, o.y + o.h))]
    if o.tur in ("cizgi", "ok") and len(o.noktalar) > 2:
        L += [(o.x + x, o.y + y) for x, y in ornekle(o)]  # eğri, noktalarının dışına taşabilir
    return min(x for x, _ in L), min(y for _, y in L), max(x for x, _ in L), max(y for _, y in L)


def kapsam(ogeler):
    L = [kutusu(o) for o in ogeler]
    return (min(k[0] for k in L), min(k[1] for k in L), max(k[2] for k in L), max(k[3] for k in L)) if L else None


def mutlak(o):
    return [(o.x + x, o.y + y) for x, y in o.noktalar]


def noktali(o, L):
    """Noktaları tahtadaki yerleriyle değiştirir; kutuyu yeniden hesaplar."""
    x, y = min(p[0] for p in L), min(p[1] for p in L)
    return o._replace(x=x, y=y, w=max(p[0] for p in L) - x, h=max(p[1] for p in L) - y, noktalar=tuple((p[0] - x, p[1] - y) for p in L))


def _koseler(o):
    """Köşeli şeklin her köşesi için (giriş, köşe, çıkış); köşe keskinse üçü aynı."""
    w, h = o.w, o.h
    if o.tur == "baklava":
        L, r = [(w / 2, 0), (w, h / 2), (w / 2, h), (0, h / 2)], min(math.hypot(w, h) * 0.08, 32)
    else:
        L, r = [(0, 0), (w, 0), (w, h), (0, h)], min(min(w, h) * 0.25, 32)
    if not o.yuvarlak or o.tur not in SEKILLER or r < 1:
        return [(p, p, p) for p in L]
    sonuc = []
    for i, p in enumerate(L):
        uclar = []
        for q in (L[i - 1], L[(i + 1) % 4]):
            t = min(r / (math.dist(p, q) or 1), 0.5)
            uclar.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        sonuc.append((uclar[0], p, uclar[1]))
    return sonuc


def cevre(o):
    """Şeklin çevresi, kutunun köşesine göre noktalar."""
    if o.noktalar:
        return list(ornekle(o))[:-1]
    if o.tur == "elips":
        return [(o.w / 2 * (1 + math.cos(i * math.tau / 60)), o.h / 2 * (1 + math.sin(i * math.tau / 60))) for i in range(60)]
    L = []
    for a, k, b in _koseler(o):
        L += [a] if a == b else [tuple((1 - t) ** 2 * a[j] + 2 * t * (1 - t) * k[j] + t * t * b[j] for j in (0, 1)) for t in (0, 0.2, 0.4, 0.6, 0.8, 1)]
    return L


def _egri(L):
    """Noktalardan geçen yumuşak eğrinin komutları; ilk nokta yazılmaz."""
    yol, tur = [], L[0] == L[-1]  # kapalı eğri başladığı yerden de yumuşak geçer
    for i in range(len(L) - 1):
        a, b, c, d = L[-2 if tur and not i else max(i - 1, 0)], L[i], L[i + 1], L[1 if tur and i == len(L) - 2 else min(i + 2, len(L) - 1)]
        yol.append(("C", b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6, *c))
    return yol


@lru_cache(2048)
def _ornekle(L, egri):
    if not egri or len(L) < 3:
        return L
    sonuc, a = [L[0]], L[0]
    for _, x1, y1, x2, y2, x, y in _egri(L):
        for i in range(1, 11):
            t = i / 10
            k = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
            sonuc.append((k[0] * a[0] + k[1] * x1 + k[2] * x2 + k[3] * x, k[0] * a[1] + k[1] * y1 + k[2] * y2 + k[3] * y))
        a = x, y
    return tuple(sonuc)


def ornekle(o):
    """Çizginin göründüğü yol, kutunun köşesine göre sık noktalar."""
    return _ornekle(o.noktalar, o.yuvarlak and not o.dik and o.tur != "kalem")


def yol_ortasi(o):
    """Çizginin uzunluğunun ortasındaki nokta; yazısı oraya gelir."""
    L = ornekle(o)
    kalan = sum(math.dist(a, b) for a, b in zip(L, L[1:])) / 2
    for a, b in zip(L, L[1:]):
        d = math.dist(a, b)
        if d and d >= kalan:
            return a[0] + (b[0] - a[0]) * kalan / d, a[1] + (b[1] - a[1]) * kalan / d
        kalan -= d
    return L[-1]


def _uzaklik(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _icinde(p, L):
    ic = False
    for a, b in zip(L, L[1:] + L[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            ic = not ic
    return ic


def degdi(o, p, pay):
    """2: çizginin ya da dolu yerin üstünde, 1: boş şeklin içinde, 0: değmiyor."""
    x, y = yerel(o, p)
    q = x - o.x, y - o.y
    if cizgi_mi(o):
        L = ornekle(o)
        return 2 * (min((_uzaklik(q, a, b) for a, b in zip(L, L[1:])), default=math.dist(q, L[0])) <= pay + o.kalinlik)
    if o.tur == "cerceve" and o.metin and 0 <= q[0] <= len(o.metin) * o.boy * 0.7 and -o.boy * 1.7 <= q[1] <= 0:
        return 2  # adı
    if not (-pay <= q[0] <= o.w + pay and -pay <= q[1] <= o.h + pay):
        return 0
    if o.tur in ("yazi", "resim"):
        return 2
    if o.tur == "cerceve":  # içi tıklanmaz: içindekiler rahat seçilsin
        return 0 if pay < q[0] < o.w - pay and pay < q[1] < o.h - pay else 2
    L = cevre(o)
    if any(_uzaklik(q, a, b) <= pay + o.kalinlik / 2 for a, b in zip(L, L[1:] + L[:1])):
        return 2
    return (2 if o.dolgu or o.metin else 1) if _icinde(q, L) else 0


def bul(b, p, pay, kilitli=False):
    """Noktadaki öğe: önce üstte duran çizgi ya da dolu yer, yoksa içi boş şekillerin en küçüğü. Kilitliler yalnız istenirse bulunur."""
    bos = []
    for o in reversed(b.ogeler):
        if o.kilitli and not kilitli:
            continue
        d = degdi(o, p, pay)
        if d == 2:
            return o
        if d:
            bos.append(o)
    return min(bos, key=lambda o: o.w * o.h, default=None)


def cevrilenler(b, L):
    """Elle çizilen kapalı eğrinin (tahtadaki noktalar) içinde en az yarısı kalan öğeler; çerçevenin tamamı içeride olmalıdır."""
    if len(L) < 3:
        return []
    x0, y0, x1, y1 = min(p[0] for p in L), min(p[1] for p in L), max(p[0] for p in L), max(p[1] for p in L)
    sonuc = []
    for o in b.ogeler:
        k = kutusu(o)
        if o.kilitli or k[0] > x1 or k[2] < x0 or k[1] > y1 or k[3] < y0:
            continue
        if cizgi_mi(o):
            N = [(o.x + x, o.y + y) for x, y in ornekle(o)]
        else:  # kenarların üstünden eşit aralıklı noktalar
            C, m = cevre(o), orta(o)
            N = [dondur((o.x + a[0] + (c[0] - a[0]) * i / 4, o.y + a[1] + (c[1] - a[1]) * i / 4), m, o.aci) for a, c in zip(C, C[1:] + C[:1]) for i in range(4)]
        ic = sum(_icinde(p, L) for p in N[::max(1, len(N) // 40)])
        if ic >= len(N[::max(1, len(N) // 40)]) * (1 if o.tur == "cerceve" else 0.5):
            sonuc.append(o)
    return sonuc


def alandakiler(b, x0, y0, x1, y1):
    """Bütünüyle alanın içinde kalan öğeler."""
    return [o for o in b.ogeler if not o.kilitli and (k := kutusu(o))[0] >= x0 and k[1] >= y0 and k[2] <= x1 and k[3] <= y1]


# ---------- hizalama ----------

IZGARA = 20  # noktalı zeminin aralığı


def izgarada(p):
    return round(p[0] / IZGARA) * IZGARA, round(p[1] / IZGARA) * IZGARA


def _eksende(k, kutular, i, uclar, pay):
    """Kutunun i ekseninde (0 yatay, 1 dikey) kaç birim kayarsa hizaya geleceği; yakınında hiza yoksa None. uclar: denenecek kenarlar (0 baş, 0.5 orta, 1 son)."""
    en, j = k[i + 2] - k[i], 1 - i
    aday = []
    for o in kutular:
        for u in uclar:
            aday += [o[i] + (o[i + 2] - o[i]) * v - (k[i] + en * u) for v in (0, 0.5, 1)]
    if len(uclar) == 3:  # taşırken: aynı sıradaki komşularla eşit aralık
        S = sorted((o for o in kutular if o[j] < k[j + 2] and o[j + 2] > k[j]), key=lambda o: o[i])
        for a, b in zip(S, S[1:]):
            ara = b[i] - a[i + 2]
            if ara > 0:
                aday += [b[i + 2] + ara - k[i], a[i] - ara - k[i + 2]]
            if ara > en:
                aday.append((a[i + 2] + b[i] - en) / 2 - k[i])
    d = min(aday, key=abs, default=None)
    return d if d is not None and abs(d) <= pay else None


def yasla(k, kutular, pay, x=(0, 0.5, 1), y=(0, 0.5, 1)):
    """k kutusunu ötekilerin kenar ve ortalarına yaslar: (dx, dy, kılavuz çizgileri). x, y: hizalanacak kenarlar; boyutlarken yalnız çekilen kenar."""
    d = [(_eksende(k, kutular, i, u, pay) if u else None) for i, u in enumerate((x, y))]
    k = [k[0] + (d[0] or 0), k[1] + (d[1] or 0), k[2] + (d[0] or 0), k[3] + (d[1] or 0)]
    cizgiler = []
    for i, u in enumerate((x, y)):
        if d[i] is None:
            continue
        j, bulundu = 1 - i, {}
        for o in kutular:
            for yer in {k[i] + (k[i + 2] - k[i]) * t for t in u}:
                if any(abs(o[i] + (o[i + 2] - o[i]) * v - yer) < 0.01 for v in (0, 0.5, 1)):
                    a, b = bulundu.get(round(yer, 2), (k[j], k[j + 2]))
                    bulundu[round(yer, 2)] = min(a, o[j]), max(b, o[j + 2])
        for yer, (a, b) in bulundu.items():
            cizgiler.append(((yer, a), (yer, b)) if i == 0 else ((a, yer), (b, yer)))
        if not bulundu:  # eşit aralık: aradaki boşluklar çizilir
            S = sorted([o for o in kutular if o[j] < k[j + 2] and o[j + 2] > k[j]] + [k], key=lambda o: o[i])
            n = S.index(k)
            bosluk = lambda m: S[m + 1][i] - S[m][i + 2] if 0 <= m < len(S) - 1 else None
            for ikili in ((n - 1, n), (n - 2, n - 1), (n, n + 1)):
                if None not in (b := [bosluk(m) for m in ikili]) and abs(b[0] - b[1]) < 0.01:
                    orta_ = (k[j] + k[j + 2]) / 2
                    for m in ikili:
                        a, c = S[m][i + 2], S[m + 1][i]
                        cizgiler.append(((a, orta_), (c, orta_)) if i == 0 else ((orta_, a), (orta_, c)))
                    break
    return d[0] or 0, d[1] or 0, cizgiler


# ---------- bağlı oklar ----------

def _kenarda(o, q):
    """Şeklin çevresinde q'ya (kutunun köşesine göre) en yakın nokta: (uzaklık, x, y)."""
    L, sonuc = cevre(o), []
    for a, c in zip(L, L[1:] + L[:1]):
        dx, dy = c[0] - a[0], c[1] - a[1]
        t = max(0, min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy or 1)))
        x, y = a[0] + t * dx, a[1] + t * dy
        sonuc.append((math.dist(q, (x, y)), x, y))
    return min(sonuc)


def tutunmalar(o):
    """Şeklin kenar ortaları: uçlar en kolay oraya yapışır."""
    if o.noktalar:
        return []
    L = [_kenarda(o, (o.w * u, o.h * v)) for u, v in ((0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5))]
    return [Bag(o.id, x / (o.w or 1), y / (o.h or 1), True) for _, x, y in L]


def bag_bul(b, p, pay, haric=(), cizgi=False):
    """Ucun bağlanacağı öğe. Kenara yaklaşan uç kenarın o noktasına, kenar ortasına yakınsa tam ortaya yapışır.
    İçeri bırakılan ok şeklin içine bakar, ortasına yakınsa tam ortasına; içeri bırakılan çizgi bağlanmaz."""
    for o in reversed(b.ogeler):
        if o.id in haric or cizgi_mi(o) or o.tur == "cerceve" or cizgi and o.tur == "yazi":
            continue
        x, y = yerel(o, p)
        q = x - o.x, y - o.y
        if not (-pay <= q[0] <= o.w + pay and -pay <= q[1] <= o.h + pay):
            continue
        ic, (uzak, kx, ky) = _icinde(q, cevre(o)), _kenarda(o, q)
        if uzak <= (min(pay, 0.2 * min(o.w, o.h)) if ic else pay):  # küçük şeklin içi de tutulabilsin
            t = min(((math.dist(q, (t.u * o.w, t.v * o.h)), t) for t in tutunmalar(o)), default=(pay + 1, None))
            return t[1] if t[0] <= pay else Bag(o.id, min(max(kx / (o.w or 1), 0.0), 1.0), min(max(ky / (o.h or 1), 0.0), 1.0), True)
        if ic and not cizgi:
            u, v = q[0] / (o.w or 1) - 0.5, q[1] / (o.h or 1) - 0.5
            return Bag(o.id) if math.hypot(u, v) < 0.2 else Bag(o.id, 0.5 + u * 0.6, 0.5 + v * 0.6)
    return None


def bag_yeri(o, bag):
    if bag.sabit:  # köşesi yumuşayan ya da türü değişen şekilde de kenarda kalsın
        _, x, y = _kenarda(o, (o.w * bag.u, o.h * bag.v))
        return dondur((o.x + x, o.y + y), orta(o), o.aci)
    return dondur((o.x + o.w * bag.u, o.y + o.h * bag.v), orta(o), o.aci)


def _kenar(o, dis, hedef, pay=0.0):
    """dis noktasından hedefe giden çizginin şekle değdiği yer; pay kadar dışarıda."""
    a, b, L = yerel(o, dis), yerel(o, hedef), [(o.x + x, o.y + y) for x, y in cevre(o)]
    if _icinde(a, L):
        return hedef
    ilk, rx, ry = 1.0, b[0] - a[0], b[1] - a[1]
    for c, d in zip(L, L[1:] + L[:1]):
        sx, sy = d[0] - c[0], d[1] - c[1]
        payda = rx * sy - ry * sx
        if payda:
            t, u = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / payda, ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / payda
            if 0 <= t < ilk and 0 <= u <= 1:
                ilk = t
    t = max(0.0, ilk - pay / (math.hypot(rx, ry) or 1))
    return dondur((a[0] + rx * t, a[1] + ry * t), orta(o), o.aci)


def _uc_payi(ok, bas, oge):
    """Uçsuz ok şeklin çizgisine birleşir; ucu olanın ucu çizginin dış yanına değer."""
    return (ok.kalinlik + oge.kalinlik) / 2 if (ok.uc_bas if bas else ok.uc_son) else 0.0


def _uc_yeri(oge, bag, dis, hedef, pay):
    if not bag.sabit:
        return _kenar(oge, dis, hedef, pay)
    uz = math.dist(dis, hedef) or 1
    return tuple(h + (x - h) / uz * min(pay, uz) for h, x in zip(hedef, dis))


YONLER = ((1, 0), (0, 1), (-1, 0), (0, -1))
DIRSEK = 24  # dik açılı ok şekilden bu kadar uzaklaşmadan dönmez
UZAK = 16  # dolaştığı öteki şekillere bu kadar yaklaşır


def _kesen(L, kutular):
    """Yolun içinden geçtiği kutular."""
    P = [(*sorted((a[0], b[0])), *sorted((a[1], b[1]))) for a, b in zip(L, L[1:])]
    return [k for k in kutular if any(x1 > k[0] and x0 < k[2] and y1 > k[1] and y0 < k[3] for x0, x1, y0, y1 in P)]


def dolasan_yol(a, b, ak=None, bk=None, au=None, bu=None, kutular=()):
    """dik_yol; önüne çıkan öteki şekillerin (kutular) de çevresinden dolaşır. Geçecek yer yoksa üstlerinden gider."""
    ilk = L = dik_yol(a, b, ak, bk, au, bu)
    engel = []
    for _ in range(12):  # yalnız yola çıkanlar hesaba katılır: kalabalık tahtada da hızlı
        yeni = []
        for k in _kesen(L, kutular):
            ucta = any(k[0] < p[0] < k[2] and k[1] < p[1] < k[3] if not u else k[0] < u[2] and u[0] < k[2] and k[1] < u[3] and u[1] < k[3] for p, u in ((a, ak), (b, bk)))
            if not ucta and k not in engel:  # ucun içinde durduğu ya da şekliyle üst üste binen kutudan kaçılmaz
                yeni.append(k)
        if not yeni:
            return L
        engel += yeni
        L = dik_yol(a, b, ak, bk, au, bu, engel)
        if not L:
            break
    return ilk


def dik_yol(a, b, ak=None, bk=None, au=None, bu=None, oteki=()):
    """a'dan b'ye yalnız yatay ve dikey giden en kısa, en az dönen yol. ak, bk: ucun bağlı olduğu şeklin kutusu; au, bu: yön -> okun şekle değdiği yer.
    oteki: içinden geçilmeyecek başka kutular; onlar yüzünden yol kalmazsa None."""
    ana = (1 if b[0] >= a[0] else -1, 0) if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else (0, 1 if b[1] >= a[1] else -1)
    au, bu = au or {ana: (a, 0)}, bu or {(-ana[0], -ana[1]): (b, 0)}
    K = ak or (*a, *a), bk or (*b, *b)
    engel = [k for k, var, uc in ((K[0], ak, b), (K[1], bk, a)) if var and not (k[0] < uc[0] < k[2] and k[1] < uc[1] < k[3])]
    if len(engel) == 2 and all(K[0][i] < K[1][i + 2] and K[1][i] < K[0][i + 2] for i in (0, 1)):
        engel = []  # üst üste binen şekillerin arasından geçilecek yer yok
    cizgi, orta_, dis = ({a[0], b[0]}, {a[1], b[1]}), [{a[0], b[0]}, {a[1], b[1]}], []
    for ben, o, bagli in ((K[0], K[1], ak), (K[1], K[0], bk)):
        d = [ben[i] + (DIRSEK if i > 1 else -DIRSEK) * bool(bagli) for i in range(4)]
        for i in (0, 1):
            if o[i] > ben[i + 2]:
                m = (o[i] + ben[i + 2]) / 2
                d[i + 2] = min(d[i + 2], m)
                orta_[i].add(m)
            elif o[i + 2] < ben[i]:
                m = (o[i + 2] + ben[i]) / 2
                d[i] = max(d[i], m)
                orta_[i].add(m)
            cizgi[i].update(orta_[i])
        for k in oteki:  # şeklin dibinde duran engele girmeden dönülsün
            for i in (0, 1):
                if k[1 - i] < d[3 - i] and k[3 - i] > d[1 - i]:
                    if k[i] >= ben[i + 2]:
                        d[i + 2] = min(d[i + 2], (k[i] + ben[i + 2]) / 2)
                    elif k[i + 2] <= ben[i]:
                        d[i] = max(d[i], (k[i + 2] + ben[i]) / 2)
        for i in (0, 1):
            cizgi[i].update((d[i], d[i + 2]))
        dis.append(d)
    if oteki:
        engel = [*engel, *oteki]
        hepsi = [*oteki, *(k for k, var in ((K[0], ak), (K[1], bk)) if var)]
        for i in (0, 1):
            for k in oteki:
                cizgi[i].update((k[i] - UZAK, k[i + 2] + UZAK))
                cizgi[i].update((k[i + 2] + o[i]) / 2 for o in hepsi if 0 < o[i] - k[i + 2] < 2 * UZAK)
                cizgi[i].update((o[i + 2] + k[i]) / 2 for o in hepsi if 0 < k[i] - o[i + 2] < 2 * UZAK)
    X, Y = sorted(cizgi[0]), sorted(cizgi[1])

    def cikis(d, yon, p):
        return (d[2] if yon[0] > 0 else d[0], p[1]) if yon[0] else (p[0], d[3] if yon[1] > 0 else d[1])

    kuyruk, varis, n = [], {}, 0
    for yon, (p, ek) in au.items():
        q = cikis(dis[0], yon, p)
        if oteki and _kesen((p, q), oteki):
            continue
        heapq.heappush(kuyruk, (math.dist(p, q) + ek, n, X.index(q[0]), Y.index(q[1]), yon, (q, p)))
        n += 1
    for yon, (p, ek) in bu.items():
        q = cikis(dis[1], yon, p)
        if oteki and _kesen((p, q), oteki):
            continue
        varis[X.index(q[0]), Y.index(q[1]), yon] = math.dist(p, q) + ek, q, p
    gorulen = set()
    while kuyruk:
        tutar, _, i, j, yon, iz = heapq.heappop(kuyruk)
        if yon is None:
            return _sadele(_ac(iz))
        if (i, j, yon) in gorulen:
            continue
        gorulen.add((i, j, yon))
        for bitis in YONLER:
            v = varis.get((i, j, bitis))
            if v and bitis != yon:
                n += 1
                heapq.heappush(kuyruk, (tutar + v[0] + (50 if bk else 60) * (yon != (-bitis[0], -bitis[1])), n, i, j, None, (v[2], iz)))
        for yeni in YONLER:
            i2, j2 = i + yeni[0], j + yeni[1]
            if yeni == (-yon[0], -yon[1]) or not (0 <= i2 < len(X) and 0 <= j2 < len(Y)):
                continue
            x0, x1, y0, y1 = *sorted((X[i], X[i2])), *sorted((Y[j], Y[j2]))
            if any(x1 > k[0] and x0 < k[2] and y1 > k[1] and y0 < k[3] for k in engel):
                continue
            kenarda = (Y[j] not in orta_[1]) if yeni[0] else (X[i] not in orta_[0])
            n += 1
            heapq.heappush(kuyruk, (tutar + x1 - x0 + y1 - y0 + (60 if not ak and iz[0] == a else 50) * (yeni != yon) + kenarda, n, i2, j2, yeni, ((X[i2], Y[j2]), iz)))
    if oteki:
        return None
    p, q = next(iter(au.values()))[0], next(iter(bu.values()))[0]
    return _sadele([p, (q[0], p[1]), q])


def _ac(iz):
    L = []
    while len(iz) == 2 and isinstance(iz[1][0], tuple):
        L.append(iz[0])
        iz = iz[1]
    return [*L, *iz][::-1]


def _sadele(L):
    """Aynı doğru üstündeki ara noktaları atar."""
    S = L[:1]
    for p in L[1:]:
        if math.dist(p, S[-1]) < 1e-6:
            continue
        if len(S) > 1 and any(abs(S[-2][i] - S[-1][i]) < 1e-6 and abs(p[i] - S[-1][i]) < 1e-6 for i in (0, 1)):
            S.pop()
        S.append(p)
    return S if len(S) > 1 else [L[0], L[-1]]


def _dik_oturt(o, bas, son, kutular=()):
    def deg(oge, p, y, pay):
        q = _kenar(oge, (p[0] + y[0] * 1e5, p[1] + y[1] * 1e5), p, pay)
        return (q[0], p[1]) if y[0] else (p[0], q[1])  # döndürmenin yuvarlaması yolu eğmesin

    L, uclar = mutlak(o), []
    for oge, bag, p in ((bas, o.bas, L[0]), (son, o.son, L[-1])):
        if not oge:
            uclar.append((p, None, None))
            continue
        p, u, v = bag_yeri(oge, bag), bag.u - 0.5, bag.v - 0.5
        if bag.sabit:  # tuttuğu kenardan dışarı çıkar
            k, m, pay = kutusu(oge), orta(oge), _uc_payi(o, not uclar, oge)
            x, y = (p[0] - m[0]) / (k[2] - k[0] or 1), (p[1] - m[1]) / (k[3] - k[1] or 1)
            yon = (1 if x > 0 else -1, 0) if abs(x) >= abs(y) else (0, 1 if y > 0 else -1)
            uclar.append((p, k, {yon: ((p[0] + yon[0] * pay, p[1] + yon[1] * pay), 0)}))
            continue
        # kenara yakın bırakılan ok o kenardan çıkmayı yeğler
        istenen = None if not (u or v) else (math.copysign(1, u), 0) if abs(u) >= abs(v) else (0, math.copysign(1, v))
        uclar.append((p, kutusu(oge), {y: (deg(oge, p, y, _uc_payi(o, not uclar, oge)), 0 if istenen in (None, y) else 120) for y in YONLER}))
    (a, ak, au), (b, bk, bu) = uclar
    L = dolasan_yol(a, b, ak, bk, au, bu, [k for no, k in kutular if no not in (bas and bas.id, son and son.id)])
    if o.dirsek and len(L) == 4:
        i = 0 if abs(L[1][0] - L[2][0]) < 1e-6 else 1
        for n in (1, 2):
            L[n] = tuple(x + o.dirsek * (k == i) for k, x in enumerate(L[n]))
    return noktali(o, L)._replace(bas=o.bas if bas else None, son=o.son if son else None)


def ok_oturt(o, ogeler, kutular=()):
    """Bağlı uçları şekillerinin kenarına getirir. ogeler: id -> öğe, kutular: dik açılı okun dolaşacağı şekillerin (id, kutu) listesi."""
    bas, son = (x and ogeler.get(x.id) for x in (o.bas, o.son))
    if o.dik:
        return _dik_oturt(o, bas, son, kutular)
    if not (bas or son):
        return o._replace(bas=None, son=None) if o.bas or o.son else o
    L = mutlak(o)
    if kapali(o):
        return o._replace(bas=None, son=None)
    A, B = bas and bag_yeri(bas, o.bas), son and bag_yeri(son, o.son)
    iki = len(L) == 2
    ilk, sonki = L[0], L[-1]
    if bas:
        ilk = _uc_yeri(bas, o.bas, (B or sonki) if iki else L[1], A, _uc_payi(o, True, bas))
    if son:
        sonki = _uc_yeri(son, o.son, (A or L[0]) if iki else L[-2], B, _uc_payi(o, False, son))
    return noktali(o, [ilk, *L[1:-1], sonki])._replace(bas=o.bas if bas else None, son=o.son if son else None)


def _engel_mi(o):
    return not cizgi_mi(o) and o.tur not in ("yazi", "cerceve")  # okun üstüne konan yazı onun etiketidir, oku itmez


def oturt(b, idler=None, eski=()):
    """Verilen öğelere bağlı okları (idler None ise hepsini) ve öğelerin yolunu kestiği dik açılı okları yeniden oturtur. eski: o öğelerin önceki hâlleri."""
    d = {o.id: o for o in b.ogeler}
    dikler = any(o.dik for o in b.ogeler)
    kutular = [(o.id, kutusu(o)) for o in b.ogeler if _engel_mi(o)] if dikler else ()
    yer = [k for no, k in kutular if no in idler] + [kutusu(o) for o in eski if _engel_mi(o)] if dikler and idler is not None else []

    def yakin(o):  # engel çekilince ok, şekillerinin arasındaki kısa yola dönebilsin
        x0, y0, x1, y1 = kapsam([o, *(d[x.id] for x in (o.bas, o.son) if x and x.id in d)])
        return any(x0 < k[2] + DIRSEK and x1 > k[0] - DIRSEK and y0 < k[3] + DIRSEK and y1 > k[1] - DIRSEK for k in yer)

    def gerek(o):
        return (o.bas or o.son or o.dik) and (idler is None or o.id in idler or any(x and x.id in idler for x in (o.bas, o.son)) or o.dik and yer and yakin(o))
    return b._replace(ogeler=tuple(ok_oturt(o, d, kutular) if gerek(o) else o for o in b.ogeler))


# ---------- işler ----------

def degistir(b, yeniler):
    """Aynı numaralı öğelerin yerine yenilerini koyar ve onlara bağlı okları düzeltir."""
    d = {o.id: o for o in yeniler}
    return oturt(b._replace(ogeler=tuple(d.get(o.id, o) for o in b.ogeler)), set(d), [o for o in b.ogeler if o.id in d])


def tasi(b, idler, dx, dy):
    """Ok tek başına taşınırsa taşınmayan şekillerden kopar; şekliyle birlikte taşınırsa bağlı kalır."""
    L = []
    for o in b.ogeler:
        if o.id in idler:
            o = o._replace(x=o.x + dx, y=o.y + dy, bas=o.bas if o.bas and o.bas.id in idler else None, son=o.son if o.son and o.son.id in idler else None)
            L.append(o)
    return degistir(b, L)


def sil(b, idler):
    return oturt(b._replace(ogeler=tuple(o for o in b.ogeler if o.id not in idler)))


def ekle(b, ogeler, dx=0, dy=0):
    """Öğelerin kopyasını yeni numaralarla en üste koyar; aralarındaki bağlar ve gruplar korunur. (belge, yeni numaralar) döner."""
    n, g = yeni_id(b), max((o.grup for o in b.ogeler), default=0) + 1
    yeni = {o.id: n + i for i, o in enumerate(ogeler)}
    gruplar = {k: g + i for i, k in enumerate(sorted({o.grup for o in ogeler if o.grup}))}
    bag = lambda x: x._replace(id=yeni[x.id]) if x and x.id in yeni else None
    adres = lambda a: f"oge:{yeni[int(a[4:])]}" if a.startswith("oge:") and int(a[4:]) in yeni else a
    L = [o._replace(id=yeni[o.id], adres=adres(o.adres), x=o.x + dx, y=o.y + dy, grup=gruplar.get(o.grup, 0), bas=bag(o.bas), son=bag(o.son), tohum=o.tohum + 1) for o in ogeler]
    return oturt(b._replace(ogeler=b.ogeler + tuple(L)), set(yeni.values())), frozenset(yeni.values())


def sirala(b, idler, yon):
    """yon: 2 en öne, 1 bir öne, -1 bir arkaya, -2 en arkaya."""
    L = list(b.ogeler)
    if abs(yon) == 2:
        L.sort(key=lambda o: (o.id in idler) == (yon > 0))
    else:
        for i in range(len(L) - 2, -1, -1) if yon > 0 else range(1, len(L)):
            if L[i].id in idler and L[i + yon].id not in idler:
                L[i], L[i + yon] = L[i + yon], L[i]
    return b._replace(ogeler=tuple(L))


def grupla(b, idler, coz=False):
    g = 0 if coz else max((o.grup for o in b.ogeler), default=0) + 1
    return b._replace(ogeler=tuple(o._replace(grup=g) if o.id in idler else o for o in b.ogeler))


def grubuyla(b, idler):
    g = {o.grup for o in b.ogeler if o.id in idler and o.grup}
    return frozenset(o.id for o in b.ogeler if o.id in idler or o.grup in g)


def icindekiler(b, idler):
    """Verilen çerçevelerin içinde duran öğelerin numaraları: ortası içeride olan içindedir."""
    C = [o for o in b.ogeler if o.tur == "cerceve" and o.id in idler]
    if not C:
        return frozenset()
    ic = set()
    for o in b.ogeler:
        k = kutusu(o)
        x, y = (k[0] + k[2]) / 2, (k[1] + k[3]) / 2
        if any(o.id != c.id and c.x <= x <= c.x + c.w and c.y <= y <= c.y + c.h for c in C):
            ic.add(o.id)
    hepsi = ic | set(idler)  # dışarıdaki şekle bağlı ok taşınmaz, şekillerine uyar
    return frozenset(o.id for o in b.ogeler if o.id in ic and all(not x or x.id in hepsi for x in (o.bas, o.son)))


def birimler(b, idler):
    """Seçimin birlikte duran parçaları: her grup ve gruptaki olmayan her öğe. Şekle bağlı ok hizaya girmez, şekline uyar. [(numaralar, kutu)] döner."""
    gruplar, ic = {}, icindekiler(b, idler)
    for o in b.ogeler:
        if o.id in idler and o.id not in ic:
            gruplar.setdefault(("g", o.grup) if o.grup else ("o", o.id), []).append(o)
    L = []
    for G in gruplar.values():
        S = [o for o in G if not (o.bas or o.son)]
        if S:
            n = {o.id for o in G}
            L.append((n | icindekiler(b, n) if ic else n, kapsam(S)))
    return L


def _kaydir(b, L):
    """L: (numaralar, dx, dy). Taşımadan farkı: oklar bağını korur."""
    yer = {no: (dx, dy) for idler, dx, dy in L for no in idler if dx or dy}
    return degistir(b, [o._replace(x=o.x + yer[o.id][0], y=o.y + yer[o.id][1]) for o in b.ogeler if o.id in yer]) if yer else b


def hizala(b, idler, i, oran):
    """i: 0 yatay, 1 dikey. oran: 0 baş, 0.5 orta, 1 son; hepsini saran kutuya göre."""
    B = birimler(b, idler)
    if len(B) < 2:
        return b
    bas, son = min(k[i] for _, k in B), max(k[i + 2] for _, k in B)
    fark = [(n, (bas - k[i]) * (1 - oran) + (son - k[i + 2]) * oran) for n, k in B]
    return _kaydir(b, [(n, 0 if i else f, f if i else 0) for n, f in fark])


def dagit(b, idler, i):
    """Uçtakiler yerinde kalır, aradaki boşluklar eşitlenir."""
    B = sorted(birimler(b, idler), key=lambda x: x[1][i] + x[1][i + 2])
    if len(B) < 3:
        return b
    bas, son = min(k[i] for _, k in B), max(k[i + 2] for _, k in B)
    ara, yer, L = (son - bas - sum(k[i + 2] - k[i] for _, k in B)) / (len(B) - 1), bas, []
    for n, k in B:
        f = yer - k[i]
        L.append((n, 0 if i else f, f if i else 0))
        yer += k[i + 2] - k[i] + ara
    return _kaydir(b, L)


def cevir(b, idler, i):
    """Seçimi ortasından yatay (i 0) ya da dikey (i 1) çevirir; yazılar okunur kalır, resmin içi çevrilmez."""
    k = kapsam([o for o in b.ogeler if o.id in idler])
    if k is None:
        return b
    t = k[i] + k[i + 2]
    ters = lambda x: x and (x._replace(**{"uv"[i]: 1 - x[i + 1]}) if x.id in idler else x)
    L = []
    for o in b.ogeler:
        if o.id in idler:
            if o.noktalar:
                N = mutlak(o)
                yatay = len(N) == 4 and abs(N[1][0] - N[2][0]) < 1e-6
                o = noktali(o, [(t - x, y) if i == 0 else (x, t - y) for x, y in N])
                o = o._replace(dirsek=-o.dirsek if yatay == (i == 0) else o.dirsek)
            else:
                x0, y0, x1, y1 = o.kirp or (0, 0, 1, 1)
                o = o._replace(aci=-o.aci % 360, kirp=o.kirp and ((1 - x1, y0, 1 - x0, y1) if i == 0 else (x0, 1 - y1, x1, 1 - y0)), **({"x": t - o.x - o.w} if i == 0 else {"y": t - o.y - o.h}))
        L.append(o._replace(bas=ters(o.bas), son=ters(o.son)))
    return oturt(b._replace(ogeler=tuple(L)), set(idler), [o for o in b.ogeler if o.id in idler])


def cevrele(o, m, aci):
    """Öğeyi m noktasının çevresinde döndürür."""
    if o.noktalar:
        return noktali(o, [dondur(p, m, aci) for p in mutlak(o)])
    x, y = dondur(orta(o), m, aci)
    return o._replace(x=x - o.w / 2, y=y - o.h / 2, aci=0.0 if o.tur == "cerceve" else (o.aci + aci) % 360)


def butun(o):
    """Kırpılmış resmin kırpılmamış hâlinin kutusu, dönmemiş: x, y, w, h."""
    x0, y0, x1, y1 = o.kirp or (0, 0, 1, 1)
    w, h = o.w / (x1 - x0), o.h / (y1 - y0)
    return o.x - x0 * w, o.y - y0 * h, w, h


def kirp(o, sx, sy, p):
    """Resmin (sx, sy) kenarını p'ye kadar açar ya da kapatır; resmin kendisi yerinden oynamaz."""
    q, (X, Y, W, H) = yerel(o, p), butun(o)
    kenar = [o.x, o.y, o.x + o.w, o.y + o.h]
    for i, (s, en_az, boy) in enumerate(((sx, X, W), (sy, Y, H))):
        dar = min(8.0, boy)
        if s < 0:
            kenar[i] = min(max(q[i], en_az), kenar[i + 2] - dar)
        elif s > 0:
            kenar[i + 2] = max(min(q[i], en_az + boy), kenar[i] + dar)
    w, h = kenar[2] - kenar[0], kenar[3] - kenar[1]
    c = dondur((kenar[0] + w / 2, kenar[1] + h / 2), orta(o), o.aci)
    k = tuple(min(max(x, 0.0), 1.0) for x in ((kenar[0] - X) / W, (kenar[1] - Y) / H, (kenar[2] - X) / W, (kenar[3] - Y) / H))
    return o._replace(x=c[0] - w / 2, y=c[1] - h / 2, w=w, h=h, kirp=() if max(k[0], k[1], 1 - k[2], 1 - k[3]) < 1e-3 else k)


def kirpik_kaydir(o, dx, dy):
    """Çerçeve yerinde dururken resmi içinde kaydırır."""
    if not o.kirp:
        return o
    (dx, dy), (_, _, W, H), (x0, y0, x1, y1) = dondur((dx, dy), (0, 0), -o.aci), butun(o), o.kirp
    fx, fy = min(max(-dx / W, -x0), 1 - x1), min(max(-dy / H, -y0), 1 - y1)
    return o._replace(kirp=(x0 + fx, y0 + fy, x1 + fx, y1 + fy))


def kirpmasiz(o):
    x, y, w, h = butun(o)
    c = dondur((x + w / 2, y + h / 2), orta(o), o.aci)
    return o._replace(x=c[0] - w / 2, y=c[1] - h / 2, w=w, h=h, kirp=())


YANLAR = {"sag": (1, 0), "sol": (-1, 0), "ust": (0, -1), "alt": (0, 1)}


def yanina(b, o, yan, ok):
    """Şeklin yanına aynısından bağlı bir şekil koyar; yer doluysa yana kayar. Yapışkan notun yenisi oksuz ve bitişik gelir.
    ok: okun ayarlarını taşıyan öğe. (belge, yeni numara) döner."""
    (yx, yy), k, ara, n = YANLAR[yan], kutusu(o), 20 if o.kagit else 100, yeni_id(b)
    en, boy = k[2] - k[0], k[3] - k[1]
    dolu = [d for x in b.ogeler if not cizgi_mi(x) and x.tur != "cerceve" for d in [kutusu(x)]
            if x.id == o.id or not (d[0] <= k[0] and d[1] <= k[1] and d[2] >= k[2] and d[3] >= k[3])]  # içinde durduğu şekil yer kaplamaz
    for i in range(200):
        s = (i + 1) // 2 * (1 if i % 2 else -1)  # 0, 1, -1, 2, -2...
        dx, dy = yx * (en + ara) + bool(yy) * s * (en + 40), yy * (boy + ara) + bool(yx) * s * (boy + 40)
        if not any(k[0] + dx < d[2] and k[2] + dx > d[0] and k[1] + dy < d[3] and k[3] + dy > d[1] for d in dolu):
            break
    yeni = o._replace(id=n, x=o.x + dx, y=o.y + dy, metin="", tohum=o.tohum + n, grup=0)
    if o.kagit:
        return b._replace(ogeler=(*b.ogeler, yeni)), n
    a = noktali(ok, [orta(o), orta(yeni)])._replace(id=n + 1, bas=Bag(o.id), son=Bag(n))
    return oturt(b._replace(ogeler=(*b.ogeler, yeni, a)), {n, n + 1}), n


def komsu(b, o, yan):
    """Okla bağlı şekillerden o yönde duranın numarası; yoksa None."""
    (yx, yy), m, d = YANLAR[yan], orta(o), {x.id: x for x in b.ogeler}
    aday = []
    for a in b.ogeler:
        uclar = [x.id for x in (a.bas, a.son) if x and x.id in d]
        if len(uclar) == 2 and o.id in uclar:
            n = uclar[uclar[0] == o.id]
            x, y = orta(d[n])[0] - m[0], orta(d[n])[1] - m[1]
            uz = math.hypot(x, y)
            if n != o.id and uz and (x * yx + y * yy) / uz > 0.5:
                aday.append((uz * (2 - (x * yx + y * yy) / uz), n))
    return min(aday, default=(0, None))[1]


def ara(b, soz):
    """Yazısında söz geçen öğelerin numaraları, okunuş sırasıyla. Büyük küçük harf ve ı/i ayrılmaz."""
    sade = lambda s: s.translate(str.maketrans("İIı", "iii")).lower()
    soz = sade(soz.strip())
    return [o.id for o in sorted(b.ogeler, key=lambda o: (round(o.y / 60), o.x)) if soz in sade(o.metin)] if soz else []


def boyutla(o, w, h):
    """Sol üst köşesi yerinde kalarak yeni en ve boy."""
    kx, ky = w / o.w if o.w else 1, h / o.h if o.h else 1
    return o._replace(w=w if o.w else 0.0, h=h if o.h else 0.0, noktalar=tuple((x * kx, y * ky) for x, y in o.noktalar))


def olcekle(o, k, sabit):
    """Sabit noktaya göre her yönde k kat."""
    return o._replace(x=sabit[0] + (o.x - sabit[0]) * k, y=sabit[1] + (o.y - sabit[1]) * k, w=o.w * k, h=o.h * k, boy=o.boy * k, dirsek=o.dirsek * k, sarma=o.sarma * k,
                      noktalar=tuple((x * k, y * k) for x, y in o.noktalar))


def boyla(o, sx, sy, p, oranli=False):
    """Kutunun (sx, sy) tutamacını p noktasına çeker; karşı kenar yerinde kalır. sx, sy: -1, 0 ya da 1."""
    q = yerel(o, p)
    kenar = [o.x, o.y, o.x + o.w, o.y + o.h]
    for i, s in enumerate((sx, sy)):
        if s:
            kenar[i if s < 0 else i + 2] = q[i]
    w, h = kenar[2] - kenar[0], kenar[3] - kenar[1]
    if oranli and o.w and o.h:
        k = max(abs(w) / o.w if sx else 0, abs(h) / o.h if sy else 0, 0.01)
        w, h = math.copysign(o.w * k, w), math.copysign(o.h * k, h)
        if sx:
            kenar[0], kenar[2] = (kenar[2] - w, kenar[2]) if sx < 0 else (kenar[0], kenar[0] + w)
        else:
            kenar[0], kenar[2] = o.x + o.w / 2 - abs(w) / 2, o.x + o.w / 2 + abs(w) / 2
        if sy:
            kenar[1], kenar[3] = (kenar[3] - h, kenar[3]) if sy < 0 else (kenar[1], kenar[1] + h)
        else:
            kenar[1], kenar[3] = o.y + o.h / 2 - abs(h) / 2, o.y + o.h / 2 + abs(h) / 2
    x0, x1, y0, y1 = min(kenar[0], kenar[2]), max(kenar[0], kenar[2]), min(kenar[1], kenar[3]), max(kenar[1], kenar[3])
    w, h = max(x1 - x0, 1), max(y1 - y0, 1)
    c = dondur((x0 + w / 2, y0 + h / 2), orta(o), o.aci)  # dönmüş öğe ortasında döner: yeni ortası da birlikte dönsün
    if o.noktalar:
        ters = [(-1 if (kenar[i + 2] < kenar[i]) else 1) for i in (0, 1)]
        kx, ky = w / (o.w or 1), h / (o.h or 1)
        o = o._replace(noktalar=tuple((x * kx if ters[0] > 0 else w - x * kx, y * ky if ters[1] > 0 else h - y * ky) for x, y in o.noktalar))
    k = h / o.h if o.tur == "yazi" and o.h else 1
    return o._replace(x=c[0] - w / 2, y=c[1] - h / 2, w=w, h=h, boy=o.boy * k, sarma=o.sarma * k)


# ---------- elle çizilmiş görünüm ----------

def _el_cizgisi(rnd, a, b, g):
    """a'dan b'ye, elle çekilmiş gibi hafif bükülen çizgi. g: titremenin gücü, piksel."""
    uz = math.dist(a, b)
    g *= min(1.0, uz / 40) * (1 if uz < 250 else max(0.5, 250 / uz))
    j = lambda k=1.0: rnd.uniform(-g, g) * k
    nx, ny = (b[1] - a[1]) / (uz or 1), (a[0] - b[0]) / (uz or 1)
    bukum, t = rnd.uniform(-1, 1) * min(uz * 0.012, 5) * min(g, 1.5), rnd.uniform(0.3, 0.45)
    orta1 = a[0] + (b[0] - a[0]) * t + nx * bukum + j(0.5), a[1] + (b[1] - a[1]) * t + ny * bukum + j(0.5)
    orta2 = a[0] + (b[0] - a[0]) * (t + 0.3) + nx * bukum + j(0.5), a[1] + (b[1] - a[1]) * (t + 0.3) + ny * bukum + j(0.5)
    return [("M", a[0] + j(), a[1] + j()), ("C", *orta1, *orta2, b[0] + j(), b[1] + j())]


def _cevre_yolu(rnd, o, g):
    """Şeklin çevresinden bir geçiş; g 0 ise cetvelle çizilmiş gibi düzgün."""
    j = lambda: rnd.uniform(-g, g) if g else 0.0
    if o.tur == "elips":
        rx, ry = o.w / 2, o.h / 2
        if not g:
            k = 0.5523
            L = [("M", 2 * rx, ry)]
            for (cx, cy), (sx, sy) in zip(((1, 0), (0, 1), (-1, 0), (0, -1)), ((0, 1), (-1, 0), (0, -1), (1, 0))):
                L.append(("C", rx * (1 + cx + k * sx), ry * (1 + cy + k * sy), rx * (1 + sx + k * cx), ry * (1 + sy + k * cy), rx * (1 + sx), ry * (1 + sy)))
            return L
        ilk, n = rnd.uniform(0, math.tau), 10
        s = min(g, min(rx, ry) * 0.12)
        P = [(rx + (rx + rnd.uniform(-s, s)) * math.cos(ilk + i * math.tau / n), ry + (ry + rnd.uniform(-s, s)) * math.sin(ilk + i * math.tau / n)) for i in range(n + 2)]
        return [("M", *P[0]), *_egri(P)]
    K = _koseler(o)
    if all(a == b for a, _, b in K) and g:
        return [x for i in range(4) for x in _el_cizgisi(rnd, K[i][1], K[(i + 1) % 4][1], g)]
    L = [("M", K[0][2][0] + j(), K[0][2][1] + j())]
    for i in range(4):
        a, k, b = K[(i + 1) % 4]
        if g:
            L.append(_el_cizgisi(rnd, K[i][2], a, g)[1])
        else:
            L.append(("L", *a))
        if a != b:
            s = L[-1][-2:]
            u = b[0] + j(), b[1] + j()
            L.append(("C", s[0] + (k[0] - s[0]) * 2 / 3, s[1] + (k[1] - s[1]) * 2 / 3, u[0] + (k[0] - u[0]) * 2 / 3, u[1] + (k[1] - u[1]) * 2 / 3, *u))
    return L


def _tara(rnd, L, derece, ara, g):
    """Çokgenin içini eğik çizgilerle doldurur."""
    P = [dondur(p, (0, 0), -derece) for p in L]
    y0, y1 = min(p[1] for p in P), max(p[1] for p in P)
    ara, yol = max(ara, (y1 - y0) / 400), []
    y = y0 + ara / 2
    while y < y1:
        X = sorted(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(P, P[1:] + P[:1]) if (a[1] > y) != (b[1] > y))
        for x0, x1 in zip(X[::2], X[1::2]):
            if x1 - x0 > 1:
                yol += _el_cizgisi(rnd, dondur((x0, y), (0, 0), derece), dondur((x1, y), (0, 0), derece), g)
        y += ara
    return yol


def _murekkep(L, kalinlik):
    """Kalem izi: hızlı giden yerde incelen dolu şerit."""
    r0 = kalinlik * 1.1
    if len(L) < 3 and math.dist(L[0], L[-1]) < 1:
        x, y = L[0]
        return [("M", x + r0, y), *(("L", x + r0 * math.cos(i * math.tau / 16), y + r0 * math.sin(i * math.tau / 16)) for i in range(1, 17))]
    P, r = [L[0]], [r0 * 0.7]
    for p in L[1:]:  # titremeyi süz
        q = P[-1][0] + (p[0] - P[-1][0]) * 0.6, P[-1][1] + (p[1] - P[-1][1]) * 0.6
        d = math.dist(q, P[-1])
        if d > 0.05:
            P.append(q)
            r.append(r[-1] + (r0 * (1.15 - 0.6 * min(1, d / (kalinlik * 8))) - r[-1]) * 0.3)
    P.append(L[-1])
    r.append(r[-1] * 0.7)
    sol, sag, onceki = [], [], None
    for i, p in enumerate(P):
        a, b = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
        d = math.dist(a, b)
        if not d:
            continue
        aci = math.atan2(b[1] - a[1], b[0] - a[0])
        if onceki is not None and abs(math.remainder(aci - onceki, math.tau)) > 1.2:  # keskin dönüşün dışı yuvarlak kalsın
            for t in (0.33, 0.66):
                ara = onceki + math.remainder(aci - onceki, math.tau) * t
                sol.append((p[0] + r[i] * math.sin(ara), p[1] - r[i] * math.cos(ara)))
                sag.append((p[0] - r[i] * math.sin(ara), p[1] + r[i] * math.cos(ara)))
        sol.append((p[0] + r[i] * math.sin(aci), p[1] - r[i] * math.cos(aci)))
        sag.append((p[0] - r[i] * math.sin(aci), p[1] + r[i] * math.cos(aci)))
        onceki = aci
    if not sol:
        return _murekkep([L[0]], kalinlik)

    def yay(m, bas, yari):  # uçları yuvarla
        return [(m[0] + yari * math.cos(bas + i * math.pi / 6), m[1] + yari * math.sin(bas + i * math.pi / 6)) for i in range(1, 6)]
    son, ilk = math.atan2(sol[-1][1] - P[-1][1], sol[-1][0] - P[-1][0]), math.atan2(sag[0][1] - P[0][1], sag[0][0] - P[0][0])
    tum = sol + yay(P[-1], son, r[-1]) + sag[::-1] + yay(P[0], ilk, r[0])
    ort = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    bas = ort(tum[-1], tum[0])
    yol = [("M", *bas)]
    for i, k in enumerate(tum):
        u, s = ort(k, tum[(i + 1) % len(tum)]), yol[-1][-2:]
        yol.append(("C", s[0] + (k[0] - s[0]) * 2 / 3, s[1] + (k[1] - s[1]) * 2 / 3, u[0] + (k[0] - u[0]) * 2 / 3, u[1] + (k[1] - u[1]) * 2 / 3, *u))
    return yol


def _cizgi_yolu(rnd, o, g):
    L = o.noktalar
    if o.dik and o.yuvarlak and len(L) > 2:
        yol, once = [], L[0]
        for o_, p, q in zip(L, L[1:], [*L[2:], None]):
            giris = p
            if q:
                giris, cikis = (tuple(p[i] + (x[i] - p[i]) * min(14 / (math.dist(p, x) or 1), 0.5) for i in (0, 1)) for x in (o_, q))
            parca = _el_cizgisi(rnd, once, giris, g) if g else [("M", *once), ("L", *giris)]
            yol += parca[1:] if yol else parca
            if q:
                s = yol[-1][-2:]
                yol.append(("C", *(s[i] + (p[i] - s[i]) * 2 / 3 for i in (0, 1)), *(cikis[i] + (p[i] - cikis[i]) * 2 / 3 for i in (0, 1)), *cikis))
                once = cikis
        return yol
    if o.yuvarlak and not o.dik and len(L) > 2:
        P = [(x + rnd.uniform(-g, g), y + rnd.uniform(-g, g)) for x, y in L] if g else L
        if kapali(o):
            P = [*P[:-1], P[0]]
        return [("M", *P[0]), *_egri(P)]
    if g:
        return [x for a, b in zip(L, L[1:]) for x in _el_cizgisi(rnd, a, b, g)]
    return [("M", *L[0]), *(("L", *p) for p in L[1:])]


def _uc(o, bas, tur="ok"):
    """Ok ucunun köşeleri. ok, ucgen: iki kanat ve ortada uç; cubuk: iki uç; baklava: dört köşe; daire: çevresi."""
    L = ornekle(o)
    L = L if bas else L[::-1]
    boy = min(12 + o.kalinlik * 4, sum(math.dist(a, b) for a, b in zip(L, L[1:])) * 0.5)
    geri = L[1] if o.dik else next((p for p in L if math.dist(p, L[0]) >= boy * 0.7), L[-1])
    aci = math.atan2(geri[1] - L[0][1], geri[0] - L[0][0])

    def yer(ileri, yan):  # uçtan geriye ve yana
        return L[0][0] + ileri * math.cos(aci) - yan * math.sin(aci), L[0][1] + ileri * math.sin(aci) + yan * math.cos(aci)
    if tur == "cubuk":
        return [yer(0, -boy * 0.45), yer(0, boy * 0.45)]
    if tur == "baklava":
        return [L[0], yer(boy * 0.5, -boy * 0.32), yer(boy, 0), yer(boy * 0.5, boy * 0.32)]
    if tur == "daire":
        r = boy * 0.32
        return [yer(r - r * math.cos(i * math.tau / 24), r * math.sin(i * math.tau / 24)) for i in range(24)]
    return [(L[0][0] + boy * math.cos(aci + s), L[0][1] + boy * math.sin(aci + s)) for s in (-0.42, 0.42)] + [L[0]]


@lru_cache(8192)
def _cizim(o):
    if o.tur in ("yazi", "resim"):
        return ()
    if o.tur == "kalem":
        return (Vurus(tuple(_murekkep(o.noktalar, o.kalinlik)), o.cizgi),)
    if o.tur == "cerceve":
        return (Vurus((("M", 0.0, 0.0), ("L", o.w, 0.0), ("L", o.w, o.h), ("L", 0.0, o.h), ("L", 0.0, 0.0)), o.cizgi, o.kalinlik),)
    if o.kagit:
        w, h, renk = o.w, o.h, o.dolgu or DOLGULAR[1]
        k = min(24.0, 0.2 * min(w, h))
        koyu = "#" + "".join(f"{int(int(renk[i:i + 2], 16) * 0.84):02x}" for i in (1, 3, 5))
        kose, uc = ((w, h - k), (w - k, h)), (w - k, h - k)
        return (Vurus((("M", 0.0, 0.0), ("L", w, 0.0), *(("L", *p) for p in kose), ("L", 0.0, h), ("L", 0.0, 0.0)), renk),
                Vurus((("M", *kose[0]), ("L", *kose[1]), ("L", *uc), ("L", *kose[0])), koyu))
    rnd, g, k = random.Random(o.tohum), o.puruz * 1.1, o.kalinlik
    kesik = {"duz": (), "kesik": (4.0, 3.5), "nokta": (0.1, 2.5)}[o.stil]  # çizgi kalınlığının katı
    kat = range(2 if g and not kesik else 1)
    if o.tur in SEKILLER:
        sonuc = []
        if o.dolgu and o.doku == "duz":
            sonuc.append(Vurus(tuple(_cevre_yolu(rnd, o, 0)), o.dolgu))
        elif o.dolgu:
            L = cevre(o)
            for derece in (-41, 49) if o.doku == "capraz" else (-41,):
                sonuc.append(Vurus(tuple(_tara(rnd, L, derece, 5 + k * 2.2, g * 0.8)), o.dolgu, max(1.2, k * 0.8)))
        return (*sonuc, *(Vurus(tuple(_cevre_yolu(rnd, o, g)), o.cizgi, k, kesik) for _ in kat))
    sonuc = []
    if o.dolgu and kapali(o):
        L = cevre(o)
        if o.doku == "duz":
            sonuc.append(Vurus((("M", *L[0]), *(("L", *p) for p in L[1:])), o.dolgu))
        else:
            for derece in (-41, 49) if o.doku == "capraz" else (-41,):
                sonuc.append(Vurus(tuple(_tara(rnd, L, derece, 5 + k * 2.2, g * 0.8)), o.dolgu, max(1.2, k * 0.8)))
    sonuc += [Vurus(tuple(_cizgi_yolu(rnd, o, g)), o.cizgi, k, kesik) for _ in kat]
    for bas, tur in ((True, o.uc_bas), (False, o.uc_son)):
        if tur:
            P = _uc(o, bas, tur)
            if tur in ("ucgen", "baklava", "daire"):
                yol = (("M", *P[-1]), *(("L", *p) for p in P))
                sonuc += [Vurus(yol, o.cizgi), Vurus(yol, o.cizgi, k)]
            elif tur == "cubuk":
                sonuc += [Vurus(tuple(_el_cizgisi(rnd, *P, g * 0.6)), o.cizgi, k) for _ in kat]
            else:
                a, b, u = P
                for _ in kat:
                    sonuc.append(Vurus((*_el_cizgisi(rnd, a, u, g * 0.6), *_el_cizgisi(rnd, u, b, g * 0.6)), o.cizgi, k))
    return tuple(v for v in sonuc if v.yol)


def cizim(o):
    """Öğenin çizilecek parçaları, kutusunun köşesine göre. Aynı öğe her seferinde aynı çizilir; yeri değişince yeniden hesaplanmaz."""
    return _cizim(o._replace(id=0, x=0.0, y=0.0, aci=0.0, dirsek=0.0, opaklik=1.0, bas=None, son=None, metin="", tip="", boy=0.0, hiza="", grup=0, resim=b"", dikey="", sarma=0.0, kilitli=False, kirp=(), adres=""))


def svg_yolu(yol):
    return " ".join(k[0] + " ".join(f"{x:.2f}".rstrip("0").rstrip(".") for x in k[1:]) for k in yol)


# ---------- dosya ----------

def yaz(b):
    L = []
    for o in b.ogeler:
        d = {k: v for k, v in o._asdict().items() if k in ("id", "tur") or v != Oge._field_defaults[k]}
        if o.resim:
            d["resim"] = base64.b64encode(o.resim).decode()
        L.append(d)
    surum = 2 if any(o.tur == "cerceve" or o.kirp for o in b.ogeler) else 1  # bunları eski sürüm yanlış gösterir
    return json.dumps({"tur": "tayf-tahta", "surum": surum, "zemin": b.zemin, "ogeler": L}, ensure_ascii=False).encode()


def _sayi(x, az=-SINIR, cok=SINIR):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError("sayı bekleniyordu")
    return min(max(float(x), az), cok)


def _renk(x, yoksa=KOYU):
    x = x.lower() if isinstance(x, str) else ""
    if re.fullmatch(r"#[0-9a-f]{3}", x):
        x = "#" + "".join(c * 2 for c in x[1:])
    return x[:7] if re.fullmatch(r"#[0-9a-f]{6}([0-9a-f]{2})?", x) else yoksa


def _noktalar(L):
    if not 1 <= len(L) <= EN_COK_NOKTA:
        raise ValueError("nokta sayısı")
    return [(_sayi(p[0]), _sayi(p[1])) for p in L]


def _kirp_oku(k):
    k = tuple(_sayi(x, 0, 1) for x in k or ())
    return k if len(k) == 4 and k[2] - k[0] > 1e-4 and k[3] - k[1] > 1e-4 else ()


def adres_oku(x):
    """Bağlantının dosyaya yazılan hâli; tanınmayan ya da güvenli olmayan adres boş döner."""
    x = x.strip()[:2000] if isinstance(x, str) else ""
    if not x.isprintable():
        return ""
    return x if re.fullmatch(r"(https?://|mailto:)[^\s]+|dosya:.+|oge:\d{1,9}", x, re.I) else ""


def adres_yazilan(x):
    """Elle yazılan adres: başında https:// yoksa eklenir. Anlaşılmıyorsa boş."""
    x = x.strip()
    if re.fullmatch(r"[^\s@:/]+@[^\s@/]+\.[^\s@/]+", x):
        x = "mailto:" + x
    elif re.fullmatch(r"[^\s:/]+\.[^\s:/]{2,}([:/?#]\S*)?", x):
        x = "https://" + x
    return adres_oku(x)


def _duzelt(o):
    """Dosyadan gelen öğeyi denetler; anlaşılmayan ayarın yerine varsayılanı koyar."""
    V = Oge._field_defaults
    sec = lambda x, L, k: x if x in L else V[k]
    if o.tur not in TURLER:
        raise ValueError("bilinmeyen öğe")
    bag = lambda x: Bag(int(x[0]), _sayi(x[1], 0, 1), _sayi(x[2], 0, 1), len(x) > 3 and bool(x[3])) if x and o.tur in ("ok", "cizgi") else None
    o = o._replace(id=int(o.id), x=_sayi(o.x), y=_sayi(o.y), w=_sayi(o.w, 0), h=_sayi(o.h, 0), aci=_sayi(o.aci) % 360, cizgi=_renk(o.cizgi), dolgu=_renk(o.dolgu, ""),
                   doku=sec(o.doku, DOKULAR, "doku"), kalinlik=_sayi(o.kalinlik, 0.5, 100), stil=sec(o.stil, STILLER, "stil"), puruz=int(_sayi(o.puruz, 0, 3)),
                   yuvarlak=bool(o.yuvarlak), opaklik=_sayi(o.opaklik, 0, 1), tohum=int(_sayi(o.tohum, 0, 2 ** 31)), bas=bag(o.bas), son=bag(o.son),
                   uc_bas=sec(o.uc_bas, UCLAR, "uc_bas"), uc_son=sec(o.uc_son, UCLAR, "uc_son"), metin=str(o.metin)[:20_000], tip=sec(o.tip, YAZI_TIPLERI, "tip"),
                   boy=_sayi(o.boy, 1, 5000), hiza=sec(o.hiza, HIZALAR, "hiza"), grup=int(o.grup), dik=bool(o.dik) and o.tur == "ok", dirsek=_sayi(o.dirsek),
                   dikey=sec(o.dikey, DIKEYLER, "dikey"), sarma=_sayi(o.sarma, 0), kilitli=bool(o.kilitli), kirp=_kirp_oku(o.kirp) if o.tur == "resim" else (), kagit=bool(o.kagit) and o.tur == "kutu", adres=adres_oku(o.adres))
    if o.tur == "cerceve":
        o = o._replace(aci=0.0, metin=tek_satir(o.metin))
    if o.tur in CIZGILER:
        L = _noktalar(o.noktalar)
        if len(L) < 2 and o.tur != "kalem":
            raise ValueError("nokta sayısı")
        return noktali(o._replace(aci=0.0), [dondur((o.x + x, o.y + y), orta(o), o.aci) for x, y in L])
    return o._replace(noktalar=(), w=max(o.w, 1.0), h=max(o.h, 1.0))


def oku(veri):
    """Kendi dosyamız. Bozuksa ValueError."""
    try:
        d = json.loads(veri)
        if d["tur"] != "tayf-tahta" or not isinstance(d["ogeler"], list):
            raise ValueError
        if d["surum"] > 2:
            raise ArithmeticError
        L = []
        for x in d["ogeler"][:EN_COK_OGE]:
            x = {k: v for k, v in x.items() if k in Oge._fields}
            x["resim"] = base64.b64decode(x.get("resim", ""))
            L.append(_duzelt(Oge(**x)))
        if len({o.id for o in L}) != len(L):
            raise ValueError
        return Belge(tuple(L), _renk(d.get("zemin"), "#ffffff"))
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, RecursionError, OverflowError):
        raise ValueError("Dosya bozuk ya da bir Tayf tahtası değil.") from None
    except ArithmeticError:
        raise ValueError("Bu tahta Tayf'ın daha yeni bir sürümünde kaydedilmiş.") from None


def _sabit_nokta(p):
    """Dosyadaki bağlanma oranı kenara kadar gider, okun baktığı yer ise kenardan içeride kalır. Kenar ortası olduğu gibi alınır."""
    if isinstance(p, list) and len(p) >= 2:
        u, v = (_sayi(x, 0, 1) for x in p[:2])
        if any(abs(a - 0.5) < 0.02 and abs(c - 0.5) > 0.48 for a, c in ((u, v), (v, u))):
            return u, v, True
    return [0.5 + (_sayi(x, 0, 1) - 0.5) * 0.6 for x in p[:2]] if isinstance(p, list) and len(p) >= 2 else (0.5, 0.5)


def resim_turu(veri):
    return "jpeg" if veri[:2] == b"\xff\xd8" else "webp" if veri[8:12] == b"WEBP" else "gif" if veri[:3] == b"GIF" else "png"


def tek_satir(ad):
    """Çerçevenin adı: satır sonları boşluk olur."""
    return " ".join(ad.split())


def _cerceve(o, ad):
    return o._replace(metin=tek_satir(ad), cizgi=CERCEVE, dolgu="", kalinlik=1.5, opaklik=1.0, tip="duz", boy=14.0, hiza="sol")


EX_UCLAR = {None: "", "triangle": "ucgen", "triangle_outline": "ucgen", "dot": "daire", "circle": "daire", "circle_outline": "daire",
            "bar": "cubuk", "diamond": "baklava", "diamond_outline": "baklava"}


def _web(x):
    """Başka programlarla yalnız internet adresi paylaşılır."""
    return "" if (x := adres_oku(x)).startswith(("dosya:", "oge:")) else x


def excalidraw_oku(veri):
    """.excalidraw dosyası -> (belge, alınamayan öğe sayısı). Biçim herkese açık JSON'dur."""
    try:
        d = json.loads(veri)
        if d["type"] != "excalidraw" or not isinstance(d["elements"], list):
            raise ValueError
        ham = [e for e in d["elements"][:EN_COK_OGE] if not e.get("isDeleted")]
        no = {e["id"]: i for i, e in enumerate(ham, 1)}
        dosyalar, gruplar = d.get("files") or {}, {}
        zemin = _renk((d.get("appState") or {}).get("viewBackgroundColor"), "#ffffff")
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise ValueError("Dosya bozuk ya da bir .excalidraw çizimi değil.") from None
    turler = {"rectangle": "kutu", "diamond": "baklava", "ellipse": "elips", "arrow": "ok", "line": "cizgi", "freedraw": "kalem", "text": "yazi", "image": "resim",
              "frame": "cerceve", "magicframe": "cerceve"}
    sonuc, yazilar, eksik = {}, [], 0
    for e in ham:
        try:
            tur = turler[e["type"]]
            uc = lambda k: EX_UCLAR.get(e.get(k), "ok") if tur == "ok" else ""
            bag = lambda k: (no[e[k]["elementId"]], *_sabit_nokta(e[k].get("fixedPoint"))) if tur == "ok" and e.get(k) and e[k].get("elementId") in no else None
            g = e.get("groupIds") or []
            o = Oge(no[e["id"]], tur, e["x"], e["y"], abs(e.get("width") or 0), abs(e.get("height") or 0), math.degrees(_sayi(e.get("angle") or 0)),
                    e.get("strokeColor"), e.get("backgroundColor"), {"cross-hatch": "capraz", "solid": "duz"}.get(e.get("fillStyle"), "tarama"),
                    e.get("strokeWidth") or 2, {"dashed": "kesik", "dotted": "nokta"}.get(e.get("strokeStyle"), "duz"), e.get("roughness") or 0, bool(e.get("roundness") or e.get("elbowed")),
                    (100 if e.get("opacity") is None else e["opacity"]) / 100, abs(int(e.get("seed") or 1)) % 2 ** 31, e.get("points") or (),
                    bag("startBinding"), bag("endBinding"), uc("startArrowhead"), uc("endArrowhead"),
                    grup=gruplar.setdefault(g[-1], len(gruplar) + 1) if g else 0, dik=bool(e.get("elbowed")), kilitli=bool(e.get("locked")), adres=_web(e.get("link")))
            if tur == "resim":
                o = o._replace(resim=base64.b64decode(dosyalar[e["fileId"]]["dataURL"].split(",", 1)[1]))
                if k := e.get("crop"):
                    W, H = _sayi(k["naturalWidth"], 1), _sayi(k["naturalHeight"], 1)
                    o = o._replace(kirp=(k["x"] / W, k["y"] / H, (k["x"] + k["width"]) / W, (k["y"] + k["height"]) / H))
            elif tur == "cerceve":
                o = _cerceve(o, str(e.get("name") or "Çerçeve"))
            elif tur == "yazi":
                tip = {2: "duz", 6: "duz", 3: "duz", 8: "duz"}.get(e.get("fontFamily"), "el")
                o = o._replace(metin=e.get("originalText") or e["text"], tip=tip, boy=e["fontSize"] * (1.25 if tip == "el" else 0.9),
                               hiza={"left": "sol", "right": "sag"}.get(e.get("textAlign"), "orta"),
                               dikey={"top": "ust", "bottom": "alt"}.get(e.get("verticalAlign"), "orta") if e.get("containerId") else "orta",
                               sarma=float(e["width"]) if e.get("autoResize") is False and not e.get("containerId") else 0.0)
                if e.get("containerId") in no:
                    yazilar.append((no[e["containerId"]], _duzelt(o)))
                    continue
            elif tur == "kalem":
                o = o._replace(kalinlik=o.kalinlik * 1.6)
            elif tur in ("ok", "cizgi"):  # noktalar ilk noktaya göredir; kutunun ortası öyle bulunur
                L = _noktalar(o.noktalar)
                m = (min(p[0] for p in L) + max(p[0] for p in L)) / 2 + o.x, (min(p[1] for p in L) + max(p[1] for p in L)) / 2 + o.y
                o = noktali(o, [dondur((o.x + x, o.y + y), m, o.aci) for x, y in L])._replace(aci=0)
            sonuc[o.id] = _duzelt(o)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError, OverflowError):
            eksik += 1
    for kap, y in yazilar:
        if kap in sonuc and sonuc[kap].tur != "kalem":
            sonuc[kap] = sonuc[kap]._replace(metin=y.metin, tip=y.tip, boy=y.boy, hiza=y.hiza, dikey=y.dikey)
        else:
            sonuc[y.id] = y
    var = lambda x: x if x and x.id in sonuc and not cizgi_mi(sonuc[x.id]) and sonuc[x.id].tur != "cerceve" else None
    return Belge(tuple(o._replace(bas=var(o.bas), son=var(o.son)) for o in sonuc.values()), zemin), eksik


def excalidraw_yaz(b, yazi, resim_boyu):
    """Tahtayı .excalidraw olarak yazar. yazi(o) -> (kutusunun köşesine göre x, y, en, boy, satırlarına bölünmüş metin), resim_boyu(o) -> resmin pikseli (en, boy)."""
    turler = {"kutu": "rectangle", "baklava": "diamond", "elips": "ellipse", "ok": "arrow", "cizgi": "line", "kalem": "freedraw", "yazi": "text", "resim": "image", "cerceve": "frame"}
    cerceveler = {no: f"o{o.id}" for o in b.ogeler if o.tur == "cerceve" for no in icindekiler(b, {o.id}) if o.id != no}
    d, L, dosyalar = {o.id: o for o in b.ogeler}, [], {}
    baglilar = {}
    for o in b.ogeler:
        for x in (o.bas, o.son) if o.tur == "ok" else ():  # orada çizgi şekle bağlanmaz
            if x and x.id in d and d[x.id].tur not in CIZGILER:
                baglilar.setdefault(x.id, []).append({"id": f"o{o.id}", "type": "arrow"})

    def bag(x):
        if o.tur != "ok" or not x or x.id not in d or d[x.id].tur in CIZGILER:
            return None  # orada kapalı çizgiye ok bağlanmaz
        return {"elementId": f"o{x.id}", "mode": "orbit", "focus": 0, "gap": 1, "fixedPoint": [round(k if x.sabit else (k - 0.5) / 0.6 + 0.5, 4) for k in (x.u, x.v)]}

    def oge(o, tur, **ek):
        return {"id": f"o{o.id}", "type": tur, "x": o.x, "y": o.y, "width": o.w, "height": o.h, "angle": math.radians(o.aci), "strokeColor": o.cizgi,
                "backgroundColor": o.dolgu or "transparent", "fillStyle": {"capraz": "cross-hatch", "duz": "solid"}.get(o.doku, "hachure"), "strokeWidth": o.kalinlik,
                "strokeStyle": {"kesik": "dashed", "nokta": "dotted"}.get(o.stil, "solid"), "roughness": min(o.puruz, 2), "opacity": round(o.opaklik * 100),
                "groupIds": [f"g{o.grup}"] if o.grup else [], "frameId": cerceveler.get(o.id) if o.tur != "cerceve" else None, "roundness": None, "seed": o.tohum, "version": 1, "versionNonce": o.tohum, "isDeleted": False,
                "boundElements": baglilar.get(o.id, []), "updated": 1, "link": _web(o.adres) or None, "locked": o.kilitli, **ek}

    for o in b.ogeler:
        tur, ek = turler[o.tur], {}
        if o.tur in ("kutu", "baklava") and o.yuvarlak:
            ek["roundness"] = {"type": 3 if o.tur == "kutu" else 2}
        elif o.tur in CIZGILER:
            a = o.noktalar[0]
            ek = {"x": o.x + a[0], "y": o.y + a[1], "points": [[x - a[0], y - a[1]] for x, y in o.noktalar], "lastCommittedPoint": None}
            if o.tur == "kalem":
                ek |= {"pressures": [], "simulatePressure": True, "strokeWidth": o.kalinlik / 1.6}
            else:
                uc = lambda u: {"ok": "arrow", "ucgen": "triangle", "daire": "circle", "cubuk": "bar", "baklava": "diamond"}.get(u) if o.tur == "ok" else None
                ek |= {"startBinding": bag(o.bas), "endBinding": bag(o.son), "startArrowhead": uc(o.uc_bas), "endArrowhead": uc(o.uc_son)}
                if o.yuvarlak and not o.dik:
                    ek["roundness"] = {"type": 2}
                if o.tur == "ok":
                    ek["elbowed"] = o.dik
                    if o.dik:
                        ek |= {"fixedSegments": None, "startIsSpecial": None, "endIsSpecial": None}
        elif o.tur == "resim":
            no = hashlib.sha1(o.resim).hexdigest()
            mime = f"image/{resim_turu(o.resim)}"
            dosyalar[no] = {"mimeType": mime, "id": no, "dataURL": f"data:{mime};base64,{base64.b64encode(o.resim).decode()}", "created": 1}
            ek = {"fileId": no, "status": "saved", "scale": [1, 1], "strokeColor": "transparent"}
            if o.kirp:
                (w, h), (x0, y0, x1, y1) = resim_boyu(o), o.kirp
                ek["crop"] = {"x": x0 * w, "y": y0 * h, "width": (x1 - x0) * w, "height": (y1 - y0) * h, "naturalWidth": w, "naturalHeight": h}
        elif o.tur == "cerceve":
            ek = {"name": o.metin or None, "strokeWidth": 2, "roughness": 0}
        e = oge(o, tur, **ek)
        if o.metin and o.tur not in ("resim", "cerceve"):
            x, y, w, h, metin = yazi(o)
            ek_en = w * 0.35  # oradaki yazı tipi daha geniştir, dar kutuda son harfler kesilir
            x, w = x - ek_en * {"sol": 0, "orta": 0.5, "sag": 1}[o.hiza], w + ek_en
            m = dondur((o.x + x + w / 2, o.y + y + h / 2), orta(o), o.aci)
            t = {"strokeColor": yazi_rengi(o), "backgroundColor": "transparent", "text": metin, "originalText": o.metin, "fontSize": o.boy / 1.25 if o.tip == "el" else o.boy / 0.9,
                 "fontFamily": 5 if o.tip == "el" else 6, "textAlign": {"sol": "left", "sag": "right"}.get(o.hiza, "center"), "lineHeight": 1.25, "autoResize": not o.sarma,
                 "x": m[0] - w / 2, "y": m[1] - h / 2, "width": w, "height": h, "verticalAlign": "top", "containerId": None}
            if o.tur == "yazi":
                L.append({**e, **t})
                continue
            t |= {"id": f"y{o.id}", "type": "text", "boundElements": [], "angle": e["angle"], "verticalAlign": {"ust": "top", "alt": "bottom"}.get(o.dikey, "middle")}
            if o.tur in ("cizgi", "kalem"):  # orada çizginin yazısı olmaz: yanında durur, birlikte taşınır
                e["groupIds"] = [f"y{o.id}", *e["groupIds"]]
            else:
                t["containerId"] = e["id"]
                e["boundElements"] = [*e["boundElements"], {"id": t["id"], "type": "text"}]
            L += [e, {**oge(o, "text"), **t, "groupIds": e["groupIds"]}]
            continue
        L.append(e)
    return json.dumps({"type": "excalidraw", "version": 2, "source": "Tayf", "elements": L,
                       "appState": {"viewBackgroundColor": b.zemin, "gridSize": None}, "files": dosyalar}, ensure_ascii=False).encode()
