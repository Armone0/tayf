# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tab ve nota yazılarını Korkut'un notalarına çevirir: yapıştırılan gitar tabı ve harfli piyano notası (metin_oku),
Guitar Pro ve MusicXML dosyası (dosya_oku). Arayüzü ve projeyi bilmez; sonucu beste.nota_ekle projeye koyar.

İkisi de aynı sözlüğü döndürür: {"tur", "tempo", "tempolar", "olcu", "uzun", "uyari", "izler": [{"ad", "davul", "program", "nota"}]}.
Notalar beste.py'dekiler gibidir: [başlangıç, uzunluk, perde, güç, 0]. program: General MIDI çalgı numarası ya da None.
"""
import re
import struct
import zipfile
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree

PPQ, ADIM, OLCU = 96, 24, 384  # beste.py'dekilerle aynı
EN_UZUN, EN_COK_NOTA, EN_BUYUK = 256 * OLCU, 60000, 64 << 20
GP, XML = (".gp", ".gp3", ".gp4", ".gp5", ".gpx"), (".musicxml", ".mxl", ".xml")
UZANTILAR = (*GP, *XML)
TAB, HARF = "Gitar tabı", "Harfli piyano notası"
DO = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _sonuc(tur, izler, **ek):
    return {"tur": tur, "tempo": None, "tempolar": [], "olcu": None, "uyari": [], "izler": izler, **ek}


def _tempo(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, 2) if 20 <= x <= 400 else None


# --- yapıştırılan yazı ---

GITAR = (64, 59, 55, 50, 45, 40)
TELLER = {4: (43, 38, 33, 28), 5: (43, 38, 33, 28, 23), 6: GITAR, 7: (*GITAR, 35), 8: (*GITAR, 35, 30)}  # incesinden kalınına
AKORTLAR = {"Standart": GITAR, "Yarım ses pes": tuple(p - 1 for p in GITAR), "Tam ses pes": tuple(p - 2 for p in GITAR), "Drop D": (*GITAR[:5], 38), "Drop C": (62, 57, 53, 48, 43, 36),
            "DADGAD": (62, 57, 55, 50, 45, 38), "Açık G": (62, 59, 55, 50, 43, 38), "Bas gitar": TELLER[4], "5 telli bas": TELLER[5], "Ukulele": (69, 64, 60, 67), "7 telli gitar": TELLER[7]}
_ADLI = re.compile(r"\s*([A-Ga-g][#b]?)\d?\s*(?=[|:\]\-])")
_KEZ = re.compile(r"\s*[(\[]?\s*(?:[x×]\s*(\d{1,2})|(\d{1,2})\s*[x×])\s*[)\]]?\s*$", re.I)
_DOGUSKAN = {12: 12, 7: 19, 19: 19, 5: 24, 24: 24, 4: 28, 9: 28, 3: 31}


def _perde_sinifi(ad):
    return (DO[ad[0].upper()] + (ad[1:2] == "#") - (ad[1:2] == "b")) % 12


def _yakin(sinif, p):
    """p'ye en yakın, verilen perde sınıfındaki ses."""
    return p + (sinif - p + 6) % 12 - 6


def _tab_satiri(s):
    """(telin adı ya da "", notaların yazdığı kısım, satır sonundaki tekrar sayısı); tab satırı değilse None."""
    m = _ADLI.match(s)
    ad, g = (m[1], s[m.end():]) if m else ("", s.strip())
    kez = 1
    son = g.rfind("|")
    if son > 0 and (k := _KEZ.match(g, son + 1)):
        kez, g = int(k[1] or k[2]), g[:son + 1]
    g = re.sub(r"\s[^-|]*$", "", g.rstrip())  # satırın yanına yazılmış açıklama
    dolu = [c for c in g if c != " "]
    if g.count("-") < 3 or sum(c in "-|0123456789" for c in dolu) < 0.6 * len(dolu):
        return None
    return ad, re.sub(r"^[|:\]]?", "", g) if g[0] in "|:]" else g, min(max(kez, 1), 16)


def _bloklar(satirlar):
    """Alt alta gelen tab satırları; her blok bir porte: [(ad, gövde, kez), ...]. Satır araları boş yapıştırılmışsa birleştirir."""
    kume, l = [], []
    for s in [*satirlar, ""]:
        t = _tab_satiri(s)
        if t:
            l.append(t)
        elif l:
            kume.append(l)
            l = []
    if len(kume) > 3 and all(len(k) == 1 for k in kume):
        kume = [[k[0] for k in kume]]
    c = []
    for k in kume:
        adlar = [a for a, _, _ in k]
        n = len(k)
        if n > 8 or n in TELLER and n > 6 and adlar[0] and adlar[0] == adlar[n // 2]:
            n = next((b for b in (6, 4, 7, 5, 8) if n % b == 0 and all(adlar[i].upper() == adlar[i % b].upper() for i in range(n))), 6)
        parca = [k[i:i + n] for i in range(0, len(k), n)]
        c += [p for p in parca if len(p) in TELLER or all(a for a, _, _ in p)]
    return c


def _akort_bul(blok, metin, akort):
    """(tellerin sesleri, blok ters mi): teller adlarından, ad yoksa yazıdaki akorttan bulunur."""
    n, adlar = len(blok), [a for a, _, _ in blok]
    if akort:
        t = AKORTLAR[akort]
        return (t if len(t) >= n else (*t, *TELLER.get(n, GITAR)[len(t):]))[:n], False
    if n not in TELLER:  # yalnız çalınan teller yazılmış
        return tuple({"e": 64, "E": 40, "A": 45, "a": 45, "D": 50, "d": 50, "G": 55, "g": 55, "B": 59, "b": 59}.get(a, _yakin(_perde_sinifi(a), 50)) for a in adlar), False
    std = TELLER[n]
    if all(adlar):
        s = [_perde_sinifi(a) for a in adlar]
        if n == 4 and s == [9, 4, 0, 7]:
            return AKORTLAR["Ukulele"], False
        if n == 5 and s == [2, 11, 7, 2, 7]:  # banjo
            return (62, 59, 55, 50, 67), False
        duz, ters = ([_yakin(x, p) for x, p in zip(l, std)] for l in (s, s[::-1]))
        cevrik = sum(abs(a - b) for a, b in zip(ters, std)) < sum(abs(a - b) for a, b in zip(duz, std))
        t = tuple(ters if cevrik else duz)
        if t != std:
            return t, cevrik
    else:
        t, cevrik = std, False
    kucuk = metin.lower()
    m = re.search(r"(?:tuning|akort)[^\n|:]{0,12}[:=]?\s*((?:[A-Ga-g][#b]?[\s\-,]*){%d})(?![a-z])" % n, metin, re.I)
    if m:
        l = [_perde_sinifi(x) for x in re.findall(r"[A-Ga-g][#b]?", m[1])][:n]  # kalından inceye yazılır
        if len(l) == n:
            t = tuple(_yakin(x, p) for x, p in zip(l[::-1], std))
    elif re.search(r"(?:half|1/2)[ -]step (?:down|lower)|yarım (?:ses|perde) (?:pes|aşağı|düşük)", kucuk):
        t = tuple(p - 1 for p in std)
    elif re.search(r"(?:full|whole)[ -]step (?:down|lower)|tam (?:ses|perde) (?:pes|aşağı|düşük)", kucuk):
        t = tuple(p - 2 for p in std)
    elif n == 6 and re.search(r"\bdrop(?:ped)?[ -]?d\b", kucuk):
        t = AKORTLAR["Drop D"]
    return t, cevrik


def _vurmalar(govdeler):
    """Bir ölçünün vuruşları: [(sütun, [(tel, perde, güç, doğuşkan mı)])]. Aynı sütuna düşenler birlikte çalar."""
    l = []
    for tel, g in enumerate(govdeler):
        for m in re.finditer(r"\d+", g):
            i, s = m.start(), m[0]
            parcalar = [(i, s)] if len(s) < 3 and int(s) < 28 else [(i + j, x) for j, x in enumerate(s)]
            once, sonra = g[i - 1:i], g[m.end():m.end() + 1]
            guc = 70 if once == "(" else 84 if once in ("h", "p", "H", "P") else 100
            l += [(a, a + len(x), tel, int(x), guc, once == "<" and sonra == ">") for a, x in parcalar]
    c, son = [], -1
    for a, b, *n in sorted(l):
        if a >= son or any(n[0] == x[0] for x in c[-1][1]):
            c.append((a, []))
            son = b
        c[-1][1].append(n)
    return c


def _yerlestir(sutun, boy, adet):
    """Ölçüdeki sütunları adet adıma oturtur; adımlar artan ve ayrıdır (kesirli olabilir). Yazan soluna boşluk bırakmış olabilir: en düzgün oturan pay seçilir."""
    n = len(sutun)
    if n == 1 and sutun[0] < 0.45 * boy:  # ölçüde tek vuruş ortaya yazılsa da başta çalınır
        return [0]
    for kat in (1, 2):
        g, en = adet * kat, None
        for pay in range(min(sutun[0], 2) + 1):
            for w in {boy - pay, boy - pay - 1, boy}:
                if w <= sutun[-1] - pay:
                    continue
                x = [(s - pay) * g / w for s in sutun]
                y = [round(a) for a in x]
                if len(set(y)) < n or y[-1] >= g:
                    continue
                ceza = 4 * sum(abs(a - b) for a, b in zip(x, y)) / n + 0.15 * sum(b / kat % 2 != 0 for b in y) / n + 0.05 * sum(b / kat % 4 != 0 for b in y) / n + 0.02 * pay
                if en is None or ceza < en[0] - 1e-9:
                    en = ceza, y
        if en:
            return [y / kat for y in en[1]]
    return [i * adet / n for i in range(n)]


def _hucreler(blok):
    """Bloğun ölçüleri: [(gövdeler, tekrar başı mı, tekrar sonu mu)]."""
    G = [g for _, g, _ in blok]
    l = [[x for x in re.split(r"\|+", g) if x.strip()] for g in G]
    if len({len(x) for x in l}) != 1:  # çizgiler her satırda yok: çoğunun durduğu sütundan bölünür
        en = max(map(len, G))
        G = [g.ljust(en, "-") for g in G]
        kes = [-1, *(i for i in range(en) if sum(g[i] == "|" for g in G) * 2 >= len(G)), en]
        l = [[g[a + 1:b].replace("|", "-") for a, b in zip(kes, kes[1:]) if b > a + 1] for g in G]
    c = []
    for h in zip(*l):
        en = max(map(len, h))
        h = [x.ljust(en, "-") for x in h]
        ac, kapa = any(x[0] in ":*o" for x in h), any(x[-1] in ":*o" and not x[-2:-1].isdigit() for x in h)
        if ac or kapa:
            h = [("-" if x[0] in ":*o" else x[0]) + x[1:-1] + ("-" if x[-1] in ":*o" else x[-1]) for x in h if x]
        c.append((h, ac, kapa))
    return c


def _tab(metin, bloklar, aralik, akort):
    m = re.search(r"(?<![\d/])([2-9]|1[0-2])/([48])(?![\d/])", "\n".join(s for s in metin.splitlines() if not _tab_satiri(s)))
    olcu = (int(m[1]), int(m[2])) if m else (4, 4)
    adet, uyari = olcu[0] * 16 // olcu[1], []
    kapo = re.search(r"\b[ck]apo[^\d\n|]{0,12}(\d{1,2})", metin, re.I)
    kapo = int(kapo[1]) if kapo and int(kapo[1]) < 13 else 0
    if kapo:
        uyari.append(f"Kapo {kapo}. perdede sayıldı.")
    olculer, porteler = [], []
    for blok in bloklar:
        ses, ters = _akort_bul(blok, metin, akort)
        blok = blok[::-1] if ters else blok
        porteler.append((max(k for _, _, k in blok), [
            ([(s, [(tel, ses[tel] + kapo + (_DOGUSKAN.get(p, p) if d else p), guc) for tel, p, guc, d in l]) for s, l in _vurmalar(g)], len(g[0]), ac, kapa)
            for g, ac, kapa in _hucreler(blok)]))
    cizgisiz = [len(satir) == 1 and satir[0][1] > 40 for _, satir in porteler]
    for (kez, satir), cizgi_yok in zip(porteler, cizgisiz):
        if any(kapa for *_, kapa in satir):  # satır sonundaki sayı tekrar işaretinindir
            kapa_kez, kez = max(2, kez), 1
        for _ in range(kez):
            for v, boy, ac, kapa in satir:
                o = {"ac": ac, "kapa": kapa_kez if kapa else 0, "secenek": set(), "uzun": adet}
                if not v:
                    o["yer"] = []
                elif cizgi_yok:  # ölçü çizgisi yazılmamış: en sık görülen ara sekizlik sayılır
                    aralar = [y[0] - x[0] for x, y in zip(v, v[1:])]
                    sik = max(set(aralar), key=lambda x: (aralar.count(x), -x)) if aralar else 1
                    o["yer"] = [0]
                    for x in aralar:
                        o["yer"].append(o["yer"][-1] + max(1, round(2 * x / sik)))
                    o["uzun"] = o["yer"][-1] + 2
                    if not all(cizgisiz):
                        o["uzun"] = -(-o["uzun"] // adet) * adet
                else:
                    o["yer"] = _yerlestir([s for s, _ in v], boy, adet)
                olculer.append({**o, "ses": [l for _, l in v]})
    sirali, t0 = [], 0
    for j in _ac(olculer):
        o = olculer[j]
        if aralik:
            sirali += [(t0 + i * aralik / ADIM, l) for i, l in enumerate(o["ses"])]
            t0 += len(o["ses"]) * aralik / ADIM
        else:
            sirali += [(t0 + y, l) for y, l in zip(o["yer"], o["ses"])]
            t0 += o["uzun"]
    nota, bitis = [], {}
    for t, l in reversed(sirali):  # ses, aynı tele yeniden vurulana ya da ölçü bitene dek uzar
        for tel, p, guc in l:
            b = round(t * ADIM)
            son = min(bitis.get(tel, 1e9), (t // adet + 1) * adet * ADIM)
            nota.append([b, max(ADIM // 2, round(son) - b), p, guc, 0])
            bitis[tel] = b
    bas = max(len(b) for b in bloklar) in (4, 5) and nota and min(n[2] for n in nota) < 40
    return nota, {"olcu": olcu, "uyari": uyari, "program": 33 if bas else 25, "ad": "Bas tabı" if bas else "Gitar tabı", "uzun": round(t0 * ADIM)}


KLAVYE = {c: 36 + i for i, c in enumerate("1!2@34$5%6^78*9(0qQwWeErtTyYuiIoOpPasSdDfgGhHjJklLzZxcCvVbBnm")}  # Virtual Piano: Do 2 - Do 7
_KARALAMA = set("[]{}|-–—.,_~ \t") | set(KLAVYE)


def _harf_satirlari(metin):
    """(nota satırları, atlanan satır sayısı). Şarkı adı, bağlantı ve açıklama satırları nota sayılmaz."""
    c, atlanan = [], 0
    for s in metin.splitlines():
        k = s.strip()
        kelime = re.findall(r"[a-zçğıöşü]{3,}", re.sub(r"\[[^\]]*\]", " ", k.lower()))
        yazi = "[" not in k and "|" not in k and len(kelime) > 1 and sum(map(len, kelime)) > 0.8 * len(re.sub(r"\s", "", k)) and len(set(kelime) & _SOZ) > 0
        if k and (set(k) - _KARALAMA or yazi):
            atlanan += 1
            c.append(None if not re.search(r"transpos", k, re.I) else k)
        else:
            c.append(k)
    return c, atlanan


_SOZ = {"the", "and", "you", "for", "with", "sheet", "song", "piano", "part", "intro", "verse", "chorus", "repeat", "slow", "fast", "play", "this", "bir", "ile", "nakarat", "giriş", "tekrar"}


def _harfli_mi(metin):
    l = [s for s in _harf_satirlari(metin)[0] if s]
    m = " ".join(l)
    obek = re.sub(r"\[[^\]]*\]", " a ", m).replace("|", " ").split()
    return len(obek) > 2 and ("[" in m or "|" in m or sum(map(len, obek)) / len(obek) < 2.6)


def _harfli(metin, aralik):
    satirlar, atlanan = _harf_satirlari(metin)
    bosluk = (aralik or 2 * ADIM)
    t, notalar, kay, ara = 0, [], 0, None  # ara: son notadan sonra okunan boşluk; None yok, 0 bitişik
    for k in satirlar:
        if k and "transpos" in k.lower() and set(k) - _KARALAMA:
            m = re.search(r"transpos\w*[^\d+\-]{0,14}([+-]?\s*\d{1,2})", k, re.I)
            kay = int(m[1].replace(" ", "")) if m else kay
            continue
        if k is None:
            continue
        if not k:
            ara = None if ara is None else max(ara, 4 * bosluk)  # boş satır
            continue
        for s in re.findall(r"\[[^\]]*\]|\{[^}]*\}|[^\[\]{}]", k):
            if s in " \t.,_~":
                ara = None if ara is None else max(ara, bosluk)
            elif s in "|-–—":
                ara = None if ara is None else (ara if ara >= 2 * bosluk else 0) + 2 * bosluk
            else:
                p = [KLAVYE[c] + kay for c in s if c in KLAVYE]
                if not p:
                    continue
                t += 0 if ara is None else ara or bosluk / 2
                ara = 0
                if " " in s.strip("[]{} ") and len(p) > 1:  # [a s d]: çok hızlı arka arkaya
                    notalar += [(t + i * bosluk / 4, [x]) for i, x in enumerate(p)]
                    t += (len(p) - 1) * bosluk / 4
                else:
                    notalar.append((t, p))
        ara = None if ara is None else max(ara, 2 * bosluk)  # satır sonu
    nota = []
    for i, (b, p) in enumerate(notalar):
        son = min(notalar[i + 1][0] if i + 1 < len(notalar) else b + 2 * bosluk, b + OLCU)
        nota += [[round(b), max(ADIM // 4, round(son) - round(b)), x, 96, 0] for x in p]
    return nota, {"olcu": None, "program": 0, "ad": "Piyano notası", "uzun": 0,
                  "uyari": [f"{atlanan} satır nota sayılmadı (başlık, açıklama)."] if atlanan else []}


def metin_oku(metin, tur="", aralik=0, akort="", kaydir=0):
    """Yapıştırılan tab ya da harfli notayı çevirir. tur: TAB, HARF ya da boş (kendisi bulur). aralik: notaların arası (vuruş); 0 yazıdan tahmin eder. kaydir: yarım ses."""
    metin = metin[:400000].translate({0x2013: "-", 0x2014: "-", 0x2015: "-", 0x2212: "-", 0x2502: "|", 0x2551: "|", 0x266F: "#", 0x266D: "b", 0xA0: " ", 0x2019: "'"}).expandtabs(4)
    if not metin.strip():
        raise ValueError("Önce tabı ya da notayı kutuya yapıştır.")
    bloklar = _bloklar(metin.splitlines()) if tur != HARF else []
    if bloklar:
        tur, (nota, b) = TAB, _tab(metin, bloklar, aralik, akort)
    elif tur != TAB and (tur == HARF or _harfli_mi(metin)):
        tur, (nota, b) = HARF, _harfli(metin, aralik)
    elif tur == TAB:
        raise ValueError("Yazıda tab bulunamadı. Her tel ayrı satırda, e|--0--3--| gibi olmalı.")
    else:
        raise ValueError("Bu yazı tab ya da harfli nota gibi görünmüyor. Yalnız akor adları (Am, G) ve şarkı sözü çevrilemez.")
    nota = sorted({(n[0], n[2] + kaydir): [n[0], n[1], n[2] + kaydir, n[3], 0] for n in nota if 0 <= n[2] + kaydir <= 127}.values())
    if not nota:
        raise ValueError("Yazıda nota bulunamadı.")
    tempo = re.search(r"(?:bpm|tempo)\D{0,6}(\d{2,3})|(\d{2,3})\s*bpm", metin, re.I)
    s = _sonuc(tur, [{"ad": b["ad"], "davul": False, "program": b["program"], "nota": nota}], olcu=b["olcu"] if b["olcu"] != (4, 4) else None,
               uyari=b["uyari"], tempo=_tempo(tempo and (tempo[1] or tempo[2])))
    return _kisalt(s, b["uzun"])


# --- ortak: tekrarlar, bağlar ---

def _ac(olculer, en_cok=2000):
    """Tekrar işaretlerini açar: ölçülerin çalınış sırası. ac: tekrar başı, kapa: toplam kaç kez çalınır (0 yok), secenek: yalnız bu geçişlerde çalınan ölçü."""
    n, etkin = len(olculer), []
    for i, o in enumerate(olculer):  # seçenek, sonraki ölçülerde kapanana dek sürer
        s = o["secenek"]
        if not s and i and etkin[-1] and not olculer[i - 1]["kapa"] and not o["ac"]:
            s = etkin[-1]
        etkin.append(s)
    c, i, bas, tur = [], 0, 0, 1
    while i < n and len(c) < en_cok:
        o, s = olculer[i], etkin[i]
        if o["ac"] and i != bas:
            bas, tur = i, 1
        if s and tur not in s:
            i += 1
            continue
        c.append(i)
        if o["kapa"]:
            toplam, j = o["kapa"], i
            while s and j < n and etkin[j]:
                toplam = max(toplam, *etkin[j])
                j += 1
            if tur < min(toplam, 32):
                tur, i = tur + 1, bas
                continue
            bas, tur = i + 1, 1
        i += 1
    return c


def _birlestir(tur, olculer, izler, ilk_tempo, uyari):
    """Ölçü ölçü okunan parçayı uç uca dizer. olculer: {"uzun", "ac", "kapa", "secenek", "tempo": [(yer, tempo)], "olcu"}.
    izler: {"ad", "davul", "program", "olcu": ölçü başına [(yer, uzunluk, perde ya da None, güç, anahtar, bağlı mı)]}. Bağlı nota aynı anahtarın son sesini uzatır."""
    sira, yer, t = _ac(olculer), [], Fraction(0)
    for j in sira:
        yer.append(t)
        t += olculer[j]["uzun"]
    tempolar = []
    for b, j in zip(yer, sira):
        for y, x in olculer[j]["tempo"]:
            if (x := _tempo(x)) and x != (tempolar[-1][1] if tempolar else ilk_tempo):
                if round(b + y) == 0:
                    ilk_tempo = x
                else:
                    tempolar.append([round(b + y), x, 0])
    sonuc, adet = [], 0
    for z in izler:
        l, son = [], {}
        for b, j in zip(yer, sira):
            for y, u, p, g, a, bagli in sorted(z["olcu"][j], key=lambda n: n[0]) if j < len(z["olcu"]) else ():
                bas, bit = round(b + y), round(b + y + u)
                if bagli and a in son and son[a][0] + son[a][1] >= bas - 2:
                    son[a][1] = max(son[a][1], bit - son[a][0])
                elif p is not None and 0 <= p <= 127 and u > 0:
                    son[a] = [bas, max(1, bit - bas), int(p), min(127, max(1, int(g))), 0]
                    l.append(son[a])
        adet += len(l)
        if adet > EN_COK_NOTA:
            raise ValueError("Bu dosyada çok fazla nota var.")
        if l:
            sonuc.append({"ad": z["ad"], "davul": z["davul"], "program": z["program"], "nota": sorted({(n[0], n[2]): n for n in l}.values())})
    if not sonuc:
        raise ValueError("Bu dosyada nota yok.")
    olcu = next((o["olcu"] for o in olculer if o["olcu"]), None)
    return _kisalt(_sonuc(tur, sonuc, tempo=ilk_tempo, tempolar=tempolar, olcu=olcu if olcu and olcu != (4, 4) and olcu[1] in (2, 4, 8, 16) and 1 <= olcu[0] <= 32 else None, uyari=uyari), round(t))


def _kisalt(s, uzun=0):
    """Deseni ölçüye tamamlar; bir desene sığmayanı keser."""
    pay, payda = s["olcu"] or (4, 4)
    o = pay * OLCU // payda
    en = EN_UZUN // o * o
    son = max(uzun, *(n[0] + n[1] for z in s["izler"] for n in z["nota"]))
    s["uzun"] = min(max(o, -(-son // o) * o), en)
    if son > en:
        for z in s["izler"]:
            z["nota"] = [n for n in z["nota"] if n[0] < en]
        s["izler"] = [z for z in s["izler"] if z["nota"]]
        s["tempolar"] = [x for x in s["tempolar"] if x[0] < en]
        s["uyari"].append(f"Parça çok uzun, ilk {en // o} ölçüsü alındı.")
    return s


# --- dosyalar ---

def dosya_oku(yol):
    """Guitar Pro (3-8) ya da MusicXML dosyasını okur."""
    yol = Path(yol)
    if yol.stat().st_size > EN_BUYUK:
        raise ValueError("Dosya çok büyük.")
    b = yol.read_bytes()
    try:
        if b[:4] in (b"BCFZ", b"BCFS"):
            return _gpif(_gpx(b))
        if b[:2] == b"PK":
            with zipfile.ZipFile(yol) as z:
                adlar = z.namelist()
                gp = next((a for a in adlar if a.endswith("score.gpif")), None)
                return _gpif(_uye(z, gp)) if gp else _musicxml(_uye(z, _mxl_yolu(z, adlar)))
        if b"FICHIER GUITAR PRO" in b[:32]:
            return _GuitarPro(b).oku()
        if b.lstrip()[:1] == b"<" or b[:2] in (b"\xff\xfe", b"\xfe\xff") or b[:3] == b"\xef\xbb\xbf":
            return _musicxml(b)
    except (struct.error, IndexError, KeyError, TypeError, AttributeError, OverflowError, ZeroDivisionError, zipfile.BadZipFile, ElementTree.ParseError, NotImplementedError, RuntimeError, EOFError) as e:
        raise ValueError("Dosya bozuk ya da bu biçimi okunamıyor.") from e
    raise ValueError("Bu dosya Guitar Pro ya da MusicXML değil.")


def _uye(z, ad):
    if z.getinfo(ad).file_size > EN_BUYUK:
        raise ValueError("Dosya çok büyük.")
    return z.read(ad)


def _xml(b):
    if b"<!ENTITY" in b.replace(b"\0", b""):  # iç içe varlıklarla belleği şişiren dosya
        raise ValueError("Dosya bozuk ya da bu biçimi okunamıyor.")
    k = ElementTree.fromstring(b)
    for o in k.iter():
        if isinstance(o.tag, str):
            o.tag = o.tag.rpartition("}")[2]
    return k


def _tam(x, yoksa=0):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return yoksa


class _GuitarPro:
    """.gp3, .gp4, .gp5: sırayla okunan ikili dosya. Kullanılmayan alanlar da okunur, yoksa yer kayar."""

    def __init__(self, b):
        self.b, self.i, self.kapo = b, 31, 0
        m = re.search(rb"v?(\d)\.(\d\d)", b[:31])
        self.s = int(m[1]) * 100 + int(m[2]) if m else 0
        if not 300 <= self.s < 600:
            raise ValueError("Guitar Pro 1 ve 2 dosyaları okunamıyor. Guitar Pro'da GP5 olarak kaydet.")

    def _al(self, bicim, n):
        x = struct.unpack_from("<" + bicim, self.b, self.i)[0]
        self.i += n
        return x

    def u8(self): return self._al("B", 1)
    def i8(self): return self._al("b", 1)
    def i16(self): return self._al("h", 2)
    def i32(self): return self._al("i", 4)

    def atla(self, n):
        if n < 0 or self.i + n > len(self.b):
            raise EOFError
        self.i += n

    def yazi(self, boy=None):
        """boy: sabit alanlı yazı; yoksa alanın boyu başında yazar."""
        boy = self.i32() - 1 if boy is None else boy
        if boy < 0:
            self.atla(0 if boy == -1 and self.b[self.i:self.i + 1] != b"\0" else 1)
            return ""
        n, bas = self.u8(), self.i
        self.atla(boy)
        x = self.b[bas:bas + min(n, boy)]
        try:
            return x.decode()
        except UnicodeDecodeError:
            return x.decode("cp1254", "replace")

    def oku(self):
        s = self.s
        for _ in range(9 if s >= 500 else 8):
            self.yazi()
        for _ in range(self.i32()):
            self.yazi()
        if s < 500:
            self.atla(1)
        if s >= 400:
            self._sozler()
        if s > 500:
            self.atla(8 + 11)
        if s >= 500:
            self.atla(7 * 4 + 2)
            for _ in range(11):  # sayfa üstü ve altı yazıları; telif iki satırdır
                self.yazi()
        tempo = self.i32()
        self.atla((1 if s > 500 else 0) + (5 if s >= 400 else 4))
        kanallar = []
        for _ in range(64):
            kanallar.append(self.i32())
            self.atla(8)
        if s >= 500:
            self.atla(19 * 2 + 4)
        olcu_n, iz_n = self.i32(), self.i32()
        if not 0 < olcu_n < 10000 or not 0 < iz_n < 256:
            raise EOFError
        olculer = self._olculer(olcu_n)
        izler = [self._iz(i, kanallar) for i in range(iz_n)]
        if s >= 500:
            self.atla(2 if s == 500 else 1)
        for o in olculer:
            for z in izler:
                z["olcu"].append(l := [])
                for ses in range(2 if s >= 500 else 1):
                    t = Fraction(0)
                    for _ in range(self.i32()):
                        t += self._vurus(z, o, t, ses, l)
                if s >= 500 and self.i < len(self.b):
                    self.atla(1)
        return _birlestir("Guitar Pro", olculer, izler, _tempo(tempo), [])

    def _sozler(self):
        self.i32()
        for _ in range(5):
            self.i32()
            self.atla(self.i32())

    def _olculer(self, n):
        c, pay, payda = [], 4, 4
        for i in range(n):
            if self.s >= 500 and i:
                self.atla(1)
            f = self.u8()
            pay = self.i8() if f & 1 else pay
            payda = self.i8() if f & 2 else payda
            kapa, secenek = self.i8() if f & 8 else 0, 0
            if f & 8 and self.s < 500:
                kapa += 1
            if f & 16 and self.s < 500:  # dosyada geçiş sayısı yazar; öncekilerin almadığı geçişler kalır
                secenek = (1 << min(self.u8(), 8)) - 1
                for o in reversed(c):
                    secenek &= ~o["bit"]
                    if o["ac"]:
                        break
            if f & 32:
                self.yazi()
                self.atla(4)
            if f & 64:
                self.atla(2)
            if self.s >= 500:
                if f & 16:
                    secenek = self.u8()
                if f & 3:
                    self.atla(4)
                self.atla(1 if f & 16 else 2)
            if pay < 1 or payda < 1:
                raise EOFError
            c.append({"uzun": Fraction(pay * OLCU, payda), "ac": bool(f & 4), "kapa": kapa, "bit": secenek, "secenek": {k + 1 for k in range(8) if secenek >> k & 1}, "tempo": [], "olcu": (pay, payda)})
        return c

    def _iz(self, i, kanallar):
        s = self.s
        if s == 500 or s > 500 and i == 0:
            self.atla(1)
        davul = bool(self.u8() & 1)
        ad = self.yazi(40)
        n, l = self.i32(), [self.i32() for _ in range(7)]
        self.i32()
        kan = self.i32() - 1
        self.atla(8)
        kapo = self.i32()
        self.atla(4)
        if s >= 500:
            self.atla(2 + 3 + 12 + 12 + 12)
            if s == 500:
                self.atla(3)
            else:
                self.atla(4 + 4)
                self.yazi(), self.yazi()
        davul = davul or kan % 16 == 9
        return {"ad": ad.strip(), "davul": davul, "program": kanallar[kan] if 0 <= kan < 64 and not davul else None, "tel": l[:max(0, min(n, 7))], "kapo": 0 if davul else kapo, "olcu": []}

    def _vurus(self, z, o, t, ses, l):
        s, f = self.s, self.u8()
        durum = self.u8() if f & 64 else 1
        u = Fraction(OLCU, 1) / (1 << min(max(self.i8() + 2, 0), 8))
        if f & 1:
            u *= Fraction(3, 2)
        if f & 32:
            k = self.i32()
            u *= Fraction({3: 2, 5: 4, 6: 4, 7: 4}.get(k, 8), k) if k in (3, 5, 6, 7, 9, 10, 11, 12, 13) else 1
        if f & 2:
            self._akor()
        if f & 4:
            self.yazi()
        dogal = f & 8 and self._vurus_efekti()
        if f & 16:
            x = self._degisim()
            if x > 0:
                o["tempo"].append((t, x))
        teller = self.u8()
        for i, akort in enumerate(z["tel"]):
            if teller >> (6 - i) & 1:
                self._nota(z, t, u, (ses, i), akort, dogal, l)
        if s >= 500 and self.i16() & 2048:
            self.atla(1)
        return u if durum else 0

    def _akor(self):
        if not self.u8():
            self.yazi()
            if self.i32():
                self.atla(24)
        else:
            self.atla(106 if self.s >= 400 else 124)

    def _vurus_efekti(self):
        """Bütün vuruş doğal doğuşkan mı (yalnız gp3'te burada yazar)."""
        f = self.u8()
        if self.s >= 400:
            f2 = self.u8()
            if f & 32:
                self.atla(1)
            if f2 & 4:
                self._bukme()
            if f & 64:
                self.atla(2)
            if f2 & 2:
                self.atla(1)
            return False
        if f & 32:
            self.atla(5)
        if f & 64:
            self.atla(2)
        return bool(f & 4)

    def _bukme(self):
        self.atla(5)
        self.atla(self.i32() * 9)

    def _degisim(self):
        """Çalgı, düzey ve tempo değişimi; yeni tempoyu ya da -1 döndürür."""
        s = self.s
        self.atla(1)
        if s >= 500:
            self.atla(16)
        l = [self.i8() for _ in range(6)]
        if s >= 500:
            self.yazi()
        x = self.i32()
        self.atla(sum(a >= 0 for a in l) + (0 if x < 0 else 2 if s > 500 else 1))
        if s >= 400:
            self.atla(1)
        if s >= 500:
            self.atla(1)
        if s > 500:
            self.yazi(), self.yazi()
        return x

    def _nota(self, z, t, u, anahtar, akort, dogal, l):
        s, f = self.s, self.u8()
        tur = self.u8() if f & 32 else 1
        if f & 1 and s < 500:
            self.atla(2)
        guc = 16 * self.i8() - 1 if f & 16 else 95
        p = self.i8() if f & 32 else 0
        if f & 128:
            self.atla(2)
        if s >= 500:
            self.atla(9 if f & 1 else 1)
        if f & 8:
            dogal = self._nota_efekti() or dogal
        if tur == 3 and not z["davul"]:  # sönük vuruş: perdesi yok
            return
        if f & 4:
            guc -= 24
        ses = p if z["davul"] and akort <= 0 else akort + z["kapo"] + (_DOGUSKAN.get(p, p) if dogal else p)
        l.append((t, u, None if tur == 2 else ses, guc, anahtar, tur == 2 and not z["davul"]))

    def _nota_efekti(self):
        """Doğal doğuşkan mı."""
        s, f = self.s, self.u8()
        f2 = self.u8() if s >= 400 else 0
        if f & 1:
            self._bukme()
        if f & 16:
            self.atla(5 if s >= 500 else 4)
        if f2 & 4:
            self.atla(1)
        if f2 & 8:
            self.atla(1)
        k = 0
        if f2 & 16:
            k = self.i8()
            if s >= 500:
                self.atla({2: 3, 3: 1}.get(k, 0))
        if f2 & 32:
            self.atla(2)
        return k == 1


def _gpx(b):
    """Guitar Pro 6 dosyasının içindeki score.gpif: sıkıştırılmış (BCFZ) bir dosya düzeni (BCFS), 4 KB'lık dilimler."""
    if b[:4] == b"BCFZ":
        boy = struct.unpack_from("<i", b, 4)[0]
        if not 0 < boy <= EN_BUYUK:
            raise ValueError("Dosya çok büyük.")
        c, i, son = bytearray(), 64, len(b) * 8

        def bit(n):
            nonlocal i
            if i + n > son:
                raise EOFError
            ilk = i >> 3
            x = int.from_bytes(b[ilk:ilk + 4].ljust(4, b"\0"), "big") >> (32 - (i & 7) - n) & (1 << n) - 1
            i += n
            return x

        def ters(n):
            x = bit(n)
            return int(f"{x:0{n}b}"[::-1], 2) if n else 0
        try:
            while len(c) < boy:
                if bit(1):
                    n = bit(4)
                    geri, uz = ters(n), ters(n)
                    bas = len(c) - geri
                    if bas < 0:
                        raise IndexError
                    c += c[bas:bas + min(geri, uz)]
                else:
                    for _ in range(ters(2)):
                        c.append(bit(8))
        except EOFError:
            pass  # sondaki doldurma baytları eksik olabilir
        b = bytes(c)
    b, D = b[4:], 4096
    for o in range(D, len(b) - 151, D):
        if struct.unpack_from("<i", b, o)[0] == 2 and b[o + 4:o + 131].split(b"\0")[0] == b"score.gpif":
            boy, c, i = struct.unpack_from("<i", b, o + 140)[0], [], o + 148
            while (d := struct.unpack_from("<i", b, i)[0]) > 0 and len(c) * D < boy:
                c.append(b[d * D:d * D + D])
                i += 4
            return b"".join(c)[:boy]
    raise KeyError("score.gpif")


_GPIF_BOY = {"Whole": 1, "Half": 2, "Quarter": 4, "Eighth": 8, "16th": 16, "32nd": 32, "64th": 64, "128th": 128, "256th": 256}
_GPIF_GUC = {a: 15 + 16 * i for i, a in enumerate(("PPP", "PP", "P", "MP", "MF", "F", "FF", "FFF"))}
# Guitar Pro 6'da davulun parçası ve vuruş biçimi -> General MIDI sesi
_GP6_DAVUL = ((36, 36, 36), (38, 38, 37), (56, 56, 56), (56, 56, 56), (56, 56, 56), (43, 43, 43), (45, 45, 45), (47, 47, 47), (48, 48, 48), (50, 50, 50), (42, 46, 46), (44, 44, 44),
              (57, 57, 57), (49, 49, 49), (55, 55, 55), (51, 59, 53), (52, 52, 52))
_GP7_DAVUL = {91: 38, 92: 46, 93: 59, 94: 55, 95: 55, 96: 52, 97: 49, 98: 57, 99: 56, 100: 56, 101: 56, 102: 56, 103: 56, 104: 56, 126: 59, 127: 53}


def _alan(o, yol, yoksa=""):
    x = o.findtext(yol) if o is not None else None
    return x.strip() if x else yoksa


def _ozellik(o, ad):
    return next((p for p in o.iterfind("./Properties/Property") if p.get("name") == ad), None)


def _gpif(b):
    """Guitar Pro 6, 7 ve 8'in notası: birbirine numarayla bağlanan ölçü, ses, vuruş ve nota listeleri."""
    k = _xml(b)
    T = {ad: {o.get("id"): o for o in k.iterfind(f"./{ad}s/{ad}")} for ad in ("Bar", "Voice", "Beat", "Rhythm", "Note")}
    boylar = {}
    for no, r in T["Rhythm"].items():
        u = Fraction(OLCU, _GPIF_BOY.get(_alan(r, "NoteValue"), 4))
        d = r.find("AugmentationDot")
        u *= 2 - Fraction(1, 2 ** min(4, _tam(d.get("count"), 1))) if d is not None else 1
        for x in (r.find("PrimaryTuplet"), r.find("SecondaryTuplet")):
            if x is not None:
                u *= Fraction(_tam(x.get("den"), 1) or 1, _tam(x.get("num"), 1) or 1)
        boylar[no] = u
    izler, porteler, uyari = [], [], []
    for t in k.iterfind("./Tracks/Track"):
        calgi = t.find("Instrument")
        calgi = calgi.get("ref", "") if calgi is not None else ""
        gm = t.find("GeneralMidi")
        davul = _alan(t, "InstrumentSet/Type") == "drumKit" or gm is not None and gm.get("table") == "Percussion" or _tam(_alan(gm, "PrimaryChannel"), -1) == 9
        z = {"ad": _alan(t, "Name"), "davul": davul, "olcu": [], "program": None if davul else _tam(_alan(gm, "Program") or _alan(t, "Sounds/Sound/MIDI/Program"), 25),
             "vurma": [_tam(a.text) for a in t.iterfind(".//Articulation/OutputMidiNumber")]}
        izler.append(z)
        for p in t.findall("./Staves/Staff") or [t] * (2 if calgi.endswith(("-gs", "GrandStaff")) else 1):
            akort, kapo = _ozellik(p, "Tuning"), _ozellik(p, "CapoFret")
            porteler.append((z, [_tam(x) for x in _alan(akort, "Pitches").split()], _tam(_alan(kapo, "Fret"))))
    olculer, son = [], None
    cubuklar = k.findall("./MasterBars/MasterBar")
    for c in cubuklar:
        zaman = re.match(r"(\d+)/(\d+)", _alan(c, "Time")) if _alan(c, "Time") else None
        son = (int(zaman[1]), int(zaman[2])) if zaman and int(zaman[1]) and int(zaman[2]) else son or (4, 4)
        r = c.find("Repeat")
        r = {} if r is None else r.attrib
        olculer.append({"uzun": Fraction(son[0] * OLCU, son[1]), "ac": r.get("start", "").lower() == "true", "kapa": max(2, _tam(r.get("count"), 2)) if r.get("end", "").lower() == "true" else 0,
                        "secenek": {_tam(x) for x in _alan(c, "AlternateEndings").split()} - {0}, "tempo": [], "olcu": son})
    ilk = None
    for a in k.iterfind("./MasterTrack/Automations/Automation"):
        if _alan(a, "Type") == "Tempo":
            l = _alan(a, "Value").split()
            x, birim, o = float(l[0]), _tam(l[1], 2) if len(l) > 1 else 2, _tam(_alan(a, "Bar"))
            x *= {1: 0.5, 3: 1.5, 4: 2, 5: 3}.get(birim, 1)  # sayı hangi notaya göre yazılmış
            ilk = ilk or _tempo(x)
            if 0 <= o < len(olculer):
                olculer[o]["tempo"].append((olculer[o]["uzun"] * Fraction(float(_alan(a, "Position", "0"))).limit_denominator(960), x))
    for o in olculer:
        o["tempo"].sort()
    for o, c in enumerate(cubuklar):
        for z in izler:
            z["olcu"].append([])
        en = Fraction(0)
        for i, ((z, akort, kapo), no) in enumerate(zip(porteler, _alan(c, "Bars").split())):
            for sn, ses in enumerate(_alan(T["Bar"].get(no), "Voices").split()):
                t = Fraction(0)
                for vn in _alan(T["Voice"].get(ses), "Beats").split():
                    v = T["Beat"][vn]
                    if v.find("GraceNotes") is not None:
                        continue
                    r = v.find("Rhythm")
                    u, guc = boylar.get(r.get("ref") if r is not None else "", Fraction(PPQ)), _GPIF_GUC.get(_alan(v, "Dynamic"), 95)
                    for nn in _alan(v, "Notes").split():
                        if (n := _gpif_nota(T["Note"][nn], z, akort, kapo, (i, sn))) is not None:
                            z["olcu"][o].append((t, u, n[0], guc - 24 * (_alan(T["Note"][nn], "AntiAccent") != ""), n[1], n[2]))
                    t += u
                en = max(en, t)
        if o == 0 and k.find("./MasterTrack/Anacrusis") is not None and en:
            olculer[0]["uzun"] = min(en, olculer[0]["uzun"])
    if any(z["davul"] and not z["vurma"] for z in izler):
        uyari.append("Davul vuruşları yaklaşık çevrildi, kulağınla denetle.")
    return _birlestir("Guitar Pro", olculer, izler, ilk, uyari)


def _gpif_nota(n, z, akort, kapo, yer):
    """(perde, anahtar, bağlı mı); çalınmıyorsa None."""
    o = {p.get("name"): p for p in n.iterfind("./Properties/Property")}
    bag = n.find("Tie")
    bag = bag is not None and bag.get("destination", "").lower() == "true"
    if z["davul"]:
        a = _tam(_alan(n, "InstrumentArticulation"), -1)
        if a >= 0:
            p = z["vurma"][a] if a < len(z["vurma"]) else _GP7_DAVUL.get(a, a)
        elif "Element" in o:
            e, b = _tam(_alan(o["Element"], "Element")), _tam(_alan(o.get("Variation"), "Variation"))
            p = _GP6_DAVUL[e][min(max(b, 0), 2)] if 0 <= e < len(_GP6_DAVUL) else 38
        else:
            p = _tam(_alan(o.get("Midi"), "Number"), _tam(_alan(o.get("Fret"), "Fret"), 38))
        return None if bag else (p, (yer, p), False)
    if "Muted" in o and o["Muted"].find("Enable") is not None:
        return None
    if "String" in o and "Fret" in o and 0 <= (t := _tam(_alan(o["String"], "String"), -1)) < len(akort):
        f = _tam(_alan(o["Fret"], "Fret"))
        if _alan(o.get("HarmonicType"), "HType").lower() == "natural":
            f = _DOGUSKAN.get(_tam(_alan(o.get("HarmonicFret"), "HFret"), f), f)
        return akort[t] + kapo + f, (yer, t), bag
    if "Tone" in o:
        p = _tam(_alan(o["Tone"], "Step")) + 12 * _tam(_alan(o.get("Octave"), "Number"))
    elif "Midi" in o:
        p = _tam(_alan(o["Midi"], "Number"))
    else:
        return None
    return p, (yer, p), bag


def _mxl_yolu(z, adlar):
    if "META-INF/container.xml" in adlar:
        for r in _xml(_uye(z, "META-INF/container.xml")).iter("rootfile"):
            if r.get("full-path") in adlar and "xml" in (r.get("media-type") or "xml"):
                return r.get("full-path")
    return next(a for a in adlar if a.lower().endswith((".xml", ".musicxml")) and not a.startswith("META-INF"))


_XML_GUC = {"pppp": 15, "ppp": 20, "pp": 36, "p": 50, "mp": 66, "mf": 82, "f": 98, "ff": 112, "fff": 122, "ffff": 127, "sf": 112, "sfz": 112, "fp": 98}


def _musicxml(b):
    k = _xml(b)
    if k.tag == "score-timewise":
        raise ValueError("Bu MusicXML ölçü sırasıyla yazılmış, okunamıyor. Nota programından yeniden dışa aktar.")
    if k.tag != "score-partwise":
        raise ValueError("Bu dosya MusicXML değil.")
    olculer, izler = [], []
    liste = {p.get("id"): p for p in k.iterfind("./part-list/score-part")}
    for part in k.iterfind("part"):
        p = liste.get(part.get("id"))
        midi = {} if p is None else {m.get("id"): m for m in p.iterfind("midi-instrument")}
        kanal = {_tam(_alan(m, "midi-channel")) for m in midi.values()}
        davul = 10 in kanal or part.find(".//note/unpitched") is not None and part.find(".//note/pitch") is None
        z = {"ad": _alan(p, "part-name"), "davul": davul, "olcu": [], "program": None if davul else next((_tam(_alan(m, "midi-program"), 1) - 1 for m in midi.values()), 0)}
        izler.append(z)
        _xml_part(part, z, midi, olculer)
    for o in olculer:
        o["uzun"] = o["uzun"] or Fraction(o["olcu"][0] * OLCU, o["olcu"][1])
        o["tempo"].sort()
    ilk = olculer[0]["tempo"][0][1] if olculer and olculer[0]["tempo"] and olculer[0]["tempo"][0][0] == 0 else None
    return _birlestir("MusicXML", olculer, izler, _tempo(ilk), [])


def _xml_part(part, z, midi, olculer):
    bolen, zaman, kay, guc, secenek = 1, (4, 4), 0, 90, set()
    for i, m in enumerate(part.iterfind("measure")):
        if i == len(olculer):
            olculer.append({"uzun": Fraction(0), "ac": False, "kapa": 0, "secenek": set(), "tempo": [], "olcu": zaman})
        o, l, t, onceki, en, kapanan = olculer[i], [], Fraction(0), Fraction(0), Fraction(0), False
        z["olcu"].append(l)
        for e in m:
            u = Fraction(_alan(e, "duration", "0")) * PPQ / bolen if e.tag in ("note", "backup", "forward") else 0
            if e.tag == "attributes":
                bolen = Fraction(_alan(e, "divisions", "0")) or bolen
                pay, payda = _alan(e, "time/beats"), _tam(_alan(e, "time/beat-type"))
                if pay and payda > 0:
                    zaman = max(1, sum(_tam(x) for x in pay.split("+"))), payda
                    o["olcu"] = zaman
                if e.find("transpose") is not None:
                    kay = _tam(_alan(e, "transpose/chromatic")) + 12 * _tam(_alan(e, "transpose/octave-change"))
            elif e.tag == "backup":
                t = max(Fraction(0), t - u)
            elif e.tag == "forward":
                t += u
            elif e.tag in ("direction", "sound"):
                s = e if e.tag == "sound" else e.find("sound")
                if s is not None and s.get("tempo") and _tempo(s.get("tempo")) and all(y != t for y, _ in o["tempo"]):
                    o["tempo"].append((t, float(s.get("tempo"))))
                d = e.find("direction-type/dynamics")
                if d is not None and len(d):
                    guc = _XML_GUC.get(d[0].tag, guc)
            elif e.tag == "barline":
                r, s = e.find("repeat"), e.find("ending")
                if r is not None and r.get("direction") == "forward":
                    o["ac"] = True
                elif r is not None:
                    o["kapa"] = max(2, _tam(r.get("times"), 2))
                if s is not None:
                    if s.get("type") == "start":
                        secenek = {_tam(x) for x in re.findall(r"\d+", s.get("number", ""))}
                    else:
                        kapanan = True
            elif e.tag == "note" and e.find("grace") is None and e.find("cue") is None:
                b = onceki if e.find("chord") is not None else t
                if e.find("chord") is None:
                    onceki = t
                    t += u
                ses, a = _xml_perde(e, midi), 0
                if ses is not None and u:
                    ses += 0 if z["davul"] else kay
                    a = any(x.get("type") == "stop" for x in e.iterfind("tie"))
                    l.append((b, u, ses, guc, ses, a and not z["davul"]))
            en = max(en, t)
        o["secenek"] |= secenek
        if kapanan:
            secenek = set()
        o["uzun"] = max(o["uzun"], en)


def _xml_perde(e, midi):
    p = e.find("pitch")
    if p is not None:
        return DO[_alan(p, "step")] + round(float(_alan(p, "alter", "0"))) + 12 * (_tam(_alan(p, "octave")) + 1)
    if e.find("unpitched") is None:
        return None
    c = e.find("instrument")
    m = midi.get(c.get("id")) if c is not None else None
    return _tam(_alan(m, "midi-unpitched"), 39) - 1
