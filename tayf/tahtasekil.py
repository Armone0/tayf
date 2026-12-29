# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Akana'nın hazır şekilleri ve kullanıcının kendi şekillerinin dosyası. Şekiller tahtanın kendi öğelerinden kurulur; arayüzü bilmez."""
import json
import math

import dil
import tahta as T

SARI, MAVI, YESIL, PEMBE = T.DOLGULAR[1], T.DOLGULAR[4], T.DOLGULAR[2], T.DOLGULAR[0]
EN_COK_KENDI = 200


def _k(x, y, w, h, tur="kutu", **d):
    return T.Oge(1, tur, x, y, w, h, **d)


def _c(*L, **d):
    """Köşeli çizgi; ilk noktasına dönerse kapalı şekildir."""
    return T.noktali(T.Oge(1, "cizgi", **{"yuvarlak": False, **d}), list(L))


def _yay(cx, cy, rx, ry, a, b, n=6):
    return [(cx + rx * math.cos(math.radians(a + (b - a) * i / n)), cy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]


def _kapat(L, **d):
    return _c(*L, L[0], **d)


def _yildiz(n=5):
    return [(60 + r * math.sin(i * math.pi / n), 60 - r * math.cos(i * math.pi / n)) for i in range(2 * n) for r in ((60, 26)[i % 2],)]


def _hap():
    return _kapat([*_yay(34, 34, 34, 34, 90, 270), (90, 0), *_yay(146, 34, 34, 34, -90, 90), (90, 68)], yuvarlak=True)


def _belge():
    return _kapat([(0, 0), (160, 0), (160, 88), *((160 - i * 10, 88 + 12 * math.sin(i * math.pi / 8)) for i in range(1, 16)), (0, 88)])


def _silindir():
    return [_kapat([*_yay(60, 18, 60, 18, 180, 360, 10), *_yay(60, 112, 60, 18, 0, 180, 10)]), _c(*_yay(60, 18, 60, 18, 0, 180, 8), yuvarlak=True)]


def _bulut():
    L = []
    for cx, cy, r, a, b in ((38, 72, 28, 90, 235), (62, 42, 30, 195, 300), (104, 38, 26, 225, 330), (132, 68, 30, 290, 450)):
        L += _yay(cx, cy, r, r, a, b, 4)
    return _kapat([*L, (85, 99)], yuvarlak=True)


def _kalp():
    P = [(16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) for t in (i * math.tau / 28 for i in range(28))]
    return _kapat([(60 + x * 3.6, 45 - y * 3.6) for x, y in P])


def _balon():
    return _kapat([(12, 0), (148, 0), (160, 12), (160, 78), (148, 90), (70, 90), (36, 118), (42, 90), (12, 90), (0, 78), (0, 12)])


def _ampul():
    return [_kapat([*_yay(45, 42, 40, 40, 130, 410, 14), (62, 92), (28, 92)]), _c((30, 102), (60, 102)), _c((36, 111), (54, 111)), _c((34, 50), (41, 60), (45, 50), (49, 60), (56, 50))]


# bölüm -> [(ad, öğeler)]; dolgusu yazılmayan şekil eldeki dolguyu alır
SEKILLER = [
    ("Akış şeması", [
        ("Başla ya da bitir", [_hap()]),
        ("Veri", [_kapat([(28, 0), (170, 0), (142, 80), (0, 80)])]),
        ("Belge", [_belge()]),
        ("Veritabanı", _silindir()),
        ("Hazırlık", [_kapat([(28, 0), (142, 0), (170, 40), (142, 80), (28, 80), (0, 40)])]),
        ("Alt işlem", [_k(0, 0, 170, 80, yuvarlak=False), _c((16, 0), (16, 80)), _c((154, 0), (154, 80))]),
        ("Birleşme", [_k(0, 0, 60, 60, "elips"), _c((30, 12), (30, 48)), _c((12, 30), (48, 30))]),
        ("Bulut", [_bulut()])]),
    ("Ekran taslağı", [
        ("Tarayıcı", [_k(0, 0, 320, 210), _c((0, 34), (320, 34)), *(_k(14 + i * 18, 12, 10, 10, "elips") for i in range(3)), _k(80, 9, 220, 16)]),
        ("Telefon", [_k(0, 0, 130, 250), _c((0, 28), (130, 28)), _c((0, 218), (130, 218)), _k(58, 227, 14, 14, "elips")]),
        ("Düğme", [_k(0, 0, 130, 44, metin="Tamam", dolgu=MAVI, doku="duz")]),
        ("Yazı kutusu", [_k(0, 0, 220, 44, yuvarlak=False), _c((14, 10), (14, 34))]),
        ("Onay kutusu", [_k(0, 0, 28, 28, yuvarlak=False), _c((6, 14), (12, 21), (24, 4)), _c((42, 14), (150, 14))]),
        ("Resim yeri", [_k(0, 0, 180, 120, yuvarlak=False), _k(24, 20, 24, 24, "elips"), _c((8, 112), (62, 60), (92, 88), (126, 46), (172, 112))]),
        ("Sunucu", [x for i in range(3) for x in (_k(0, i * 40, 130, 34), _k(12, i * 40 + 12, 10, 10, "elips"), _c((60, i * 40 + 17), (116, i * 40 + 17)))]),
        ("Bilgisayar", [_k(0, 0, 160, 104), _c((80, 104), (80, 126)), _c((44, 128), (116, 128))])]),
    ("Simgeler", [
        ("Kişi", [_k(22, 0, 46, 46, "elips"), _c(*_yay(45, 112, 45, 56, 180, 360, 10), (0, 112), yuvarlak=False)]),
        ("Not kâğıdı", [_kapat([(0, 0), (140, 0), (140, 108), (108, 140), (0, 140)], dolgu=SARI, doku="duz"), _c((108, 140), (112, 110), (140, 108))]),
        ("Konuşma balonu", [_balon()]),
        ("Ampul", _ampul()),
        ("Zarf", [_k(0, 0, 140, 90, yuvarlak=False), _c((2, 2), (70, 54), (138, 2))]),
        ("Takvim", [_k(0, 10, 120, 110), _c((0, 40), (120, 40)), _c((32, 0), (32, 20)), _c((88, 0), (88, 20)),
                    *(_k(20 + i * 32, 54 + j * 28, 14, 14, yuvarlak=False) for j in (0, 1) for i in (0, 1, 2))]),
        ("Kilit", [_k(0, 50, 90, 70), _c((18, 50), *_yay(45, 30, 27, 30, 180, 360, 8), (72, 50)), _k(37, 72, 16, 16, "elips"), _c((45, 88), (45, 104))]),
        ("Yıldız", [_kapat(_yildiz())]),
        ("Kalp", [_kalp()]),
        ("Kalın ok", [_kapat([(0, 26), (90, 26), (90, 0), (150, 45), (90, 90), (90, 64), (0, 64)])]),
        ("Tik", [_c((0, 40), (28, 70), (84, 0), cizgi=T.KOYULAR[3], kalinlik=4.0)]),
        ("Çarpı", [_c((0, 0), (64, 64), cizgi=T.KOYULAR[1], kalinlik=4.0), _c((64, 0), (0, 64), cizgi=T.KOYULAR[1], kalinlik=4.0)])]),
]


# ---------- hazır tahtalar ----------

def _zihin():
    """Ortada konu; iki yanında ona bağlı dallar, her dalın ucunda iki alt başlık. Şekiller taşınınca çizgiler peşinden gelir."""
    orta = T.Oge(1, "elips", -140, -65, 280, 130, dolgu=SARI, doku="duz", metin="Konu", boy=40.0)
    kutular, cizgiler = [orta], []

    def bagla(a, b, yon, renk, kalinlik):
        x0, x1 = a.x + (a.w if yon > 0 else 0), b.x + (0 if yon > 0 else b.w)
        y0, y1 = a.y + a.h / 2, b.y + b.h / 2
        o = T.noktali(T.Oge(0, "cizgi", cizgi=renk, kalinlik=kalinlik), [(x0, y0), ((x0 + x1) / 2, y0 + (y1 - y0) * 0.6), (x1, y1)])
        cizgiler.append(o._replace(bas=T.Bag(a.id, 1.0 if yon > 0 else 0.0, 0.5, True), son=T.Bag(b.id, 0.0 if yon > 0 else 1.0, 0.5, True)))
    for i, (yon, y, koyu, acik) in enumerate(((1, -150, 5, 4), (1, 150, 3, 2), (-1, -150, 1, 0), (-1, 150, 6, 5))):
        cizgi, dolgu = T.KOYULAR[koyu], T.DOLGULAR[acik]
        dal = T.Oge(len(kutular) + 1, "kutu", 260 if yon > 0 else -460, y - 36, 200, 72, cizgi=cizgi, dolgu=dolgu, doku="duz", metin=f"Dal {i + 1}")
        kutular.append(dal)
        bagla(orta, dal, yon, cizgi, 4.0)
        for dy in (-55, 55):
            alt = T.Oge(len(kutular) + 1, "kutu", 560 if yon > 0 else -740, y + dy - 28, 180, 56, cizgi=cizgi, metin="Alt başlık", boy=20.0)
            kutular.append(alt)
            bagla(dal, alt, yon, cizgi, 2.0)
    return [o._replace(id=100 + i) for i, o in enumerate(cizgiler)] + kutular


def _panolar(baslik, sutunlar, en, boy, ic):
    """Çerçevenin içinde yan yana sütunlar: renkli başlık, altında gövde. ic(sütun sırası, x, y): gövdenin üstüne konacaklar."""
    L = [T._cerceve(_k(0, 0, len(sutunlar) * (en + 20) + 40, boy + 130, "cerceve"), baslik)]
    for i, (ad, dolgu) in enumerate(sutunlar):
        x = 30 + i * (en + 20)
        L += [_k(x, 30, en, 56, dolgu=dolgu, doku="duz", metin=ad, boy=28.0 if en > 200 else 22.0), _k(x, 98, en, boy, hiza="sol", dikey="ust", boy=20.0), *ic(i, x, 98)]
    return L


def _yapilacak():
    kart = lambda x, y, metin, dolgu: _k(x + 16, y, 248, 74, dolgu=dolgu, doku="duz", metin=metin, boy=20.0, hiza="sol", kalinlik=1.0, puruz=0, yuvarlak=False, kagit=True)
    isler = (("İlk iş", "İkinci iş", "Üçüncü iş"), ("Üstünde çalıştığım iş",), ("Biten iş",))
    renk = SARI, MAVI, YESIL
    return _panolar("Yapılacaklar", [("Yapılacak", SARI), ("Yapılıyor", MAVI), ("Bitti", YESIL)], 280, 480,
                    lambda i, x, y: [kart(x, y + 16 + j * 90, m, renk[i]) for j, m in enumerate(isler[i])])


def _hafta():
    gunler = "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"
    return _panolar("Haftalık plan", [(g, MAVI if i < 5 else PEMBE) for i, g in enumerate(gunler)], 180, 420, lambda *_: [])


# ad, ne işe yaradığı, kuran işlev
TAHTALAR = [
    ("Zihin haritası", "Ortada konu, çevresinde dallar. Bir şekli seçip Ctrl + ok tuşuna basınca yanına bağlı yenisi gelir.", _zihin),
    ("Yapılacaklar panosu", "Yapılacak, yapılıyor, bitti. Kartı çift tıklayıp yaz, sütunlar arasında sürükle.", _yapilacak),
    ("Haftalık plan", "Yedi gün yan yana. Günün kutusuna çift tıklayıp yaz.", _hafta)]


def tahta_kur(kur, zemin):
    """Hazır tahtanın öğeleri; zemin koyuysa renkleri ona uyar."""
    L = kur()
    if len({o.id for o in L}) < len(L):
        L = [o._replace(id=i) for i, o in enumerate(L, 1)]
    return [o._replace(metin=dil.c(o.metin), tohum=o.id * 7919, cizgi=T.uyan(o.cizgi, zemin), dolgu=T.uyan(o.dolgu, zemin)) for o in L]


def hazirla(ogeler, stil, zemin):
    """Hazır şekli eldeki ayarlarla kurar: kendi rengi yazılmamışsa elindeki renk ve kalınlık. Parçaları tek gruptur."""
    V, L = T.Oge._field_defaults, []
    for i, o in enumerate(ogeler, 1):
        d = {k: stil[k] for k in ("cizgi", "kalinlik", "stil", "puruz", "opaklik") if getattr(o, k) == V[k]}
        if not o.dolgu and not T.cizgi_mi(o) and o.w * o.h > 0.4 * ogeler[0].w * ogeler[0].h:  # ekrandaki düğme gibi küçük parçalar boş kalır
            d.update(dolgu=stil["dolgu"], doku=stil["doku"])
        o = o._replace(id=i, metin=dil.c(o.metin), tohum=i * 7919, tip=stil["tip"], grup=1 if len(ogeler) > 1 else 0, **d)
        L.append(o._replace(cizgi=T.uyan(o.cizgi, zemin), dolgu=T.uyan(o.dolgu, zemin)))
    return L


# ---------- kendi şekillerin ----------

def kendi_oku(yol):
    """[(ad, öğeler)]; dosya yoksa ya da okunmuyorsa boş. Bozuk şekil atlanır."""
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
        ham = [(str(x["ad"])[:60], x["sekil"]) for x in d["sekiller"][:EN_COK_KENDI]]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    L = []
    for ad, s in ham:
        try:
            b = T.oku(json.dumps(s))
        except ValueError:
            continue
        if b.ogeler:
            L.append((ad, b.ogeler))
    return L


def kendi_yaz(L):
    return json.dumps({"surum": 1, "sekiller": [{"ad": ad, "sekil": json.loads(T.yaz(T.Belge(tuple(o))))} for ad, o in L]}, ensure_ascii=False).encode()
