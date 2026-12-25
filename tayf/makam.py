# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Makamlar: dizileri, durağı, güçlüsü ve seyriyle. Bir sekizli 53 komadır. Arayüzü bilmez.

Dizi, durağın üstüne konan alt ve üst çeşniden (dörtlü, beşli) kurulur. Piyano on iki perdeli olduğu için her ses en yakın
yarım sese yazılır, aradaki fark notanın ince perdesinde (sent) durur.
"""
KOMA = 53
CESNILER = {"Çargâh dörtlüsü": (9, 9, 4), "Buselik dörtlüsü": (9, 4, 9), "Kürdi dörtlüsü": (4, 9, 9), "Rast dörtlüsü": (9, 8, 5), "Uşşak dörtlüsü": (8, 5, 9), "Hicaz dörtlüsü": (5, 12, 5),
            "Çargâh beşlisi": (9, 9, 4, 9), "Buselik beşlisi": (9, 4, 9, 9), "Kürdi beşlisi": (4, 9, 9, 9), "Rast beşlisi": (9, 8, 5, 9), "Hüseyni beşlisi": (8, 5, 9, 9),
            "Hicaz beşlisi": (5, 12, 5, 9), "Nikriz beşlisi": (9, 5, 12, 5), "Segâh beşlisi": (5, 9, 8, 9), "Hüzzam beşlisi": (5, 9, 5, 12), "Saba dörtlüsü": (8, 5, 5)}
SEYIR = ("Çıkıcı", "İnici", "Çıkıcı-inici")
# ad: (alışılmış durak (0 = Do), durağın adı, alt çeşni, üst çeşni ya da aralıklar, güçlü kaçıncı ses, seyir)
MAKAMLAR = {
    "Rast": (7, "Rast", "Rast beşlisi", "Rast dörtlüsü", 5, "Çıkıcı"),
    "Mahur": (7, "Rast", "Çargâh beşlisi", "Çargâh dörtlüsü", 5, "İnici"),
    "Suzinak": (7, "Rast", "Rast beşlisi", "Hicaz dörtlüsü", 5, "Çıkıcı-inici"),
    "Nihavend": (7, "Rast", "Buselik beşlisi", "Kürdi dörtlüsü", 5, "Çıkıcı-inici"),
    "Nikriz": (7, "Rast", "Nikriz beşlisi", "Rast dörtlüsü", 5, "Çıkıcı-inici"),
    "Hicazkâr": (7, "Rast", "Hicaz beşlisi", "Hicaz dörtlüsü", 5, "İnici"),
    "Kürdilihicazkâr": (7, "Rast", "Kürdi dörtlüsü", "Buselik beşlisi", 4, "İnici"),
    "Uşşak": (9, "Dügâh", "Uşşak dörtlüsü", "Buselik beşlisi", 4, "Çıkıcı"),
    "Beyati": (9, "Dügâh", "Uşşak dörtlüsü", "Buselik beşlisi", 4, "Çıkıcı-inici"),
    "Hüseyni": (9, "Dügâh", "Hüseyni beşlisi", "Uşşak dörtlüsü", 5, "Çıkıcı-inici"),
    "Muhayyer": (9, "Dügâh", "Hüseyni beşlisi", "Uşşak dörtlüsü", 5, "İnici"),
    "Neva": (9, "Dügâh", "Uşşak dörtlüsü", "Rast beşlisi", 4, "Çıkıcı-inici"),
    "Karcığar": (9, "Dügâh", "Uşşak dörtlüsü", "Hicaz beşlisi", 4, "Çıkıcı-inici"),
    "Hicaz": (9, "Dügâh", "Hicaz dörtlüsü", "Rast beşlisi", 4, "Çıkıcı-inici"),
    "Hümayun": (9, "Dügâh", "Hicaz dörtlüsü", "Buselik beşlisi", 4, "Çıkıcı-inici"),
    "Uzzal": (9, "Dügâh", "Hicaz beşlisi", "Uşşak dörtlüsü", 5, "Çıkıcı-inici"),
    "Zirgüleli hicaz": (9, "Dügâh", "Hicaz beşlisi", "Hicaz dörtlüsü", 5, "Çıkıcı-inici"),
    "Kürdi": (9, "Dügâh", "Kürdi dörtlüsü", "Buselik beşlisi", 4, "Çıkıcı-inici"),
    "Buselik": (9, "Dügâh", "Buselik beşlisi", "Kürdi dörtlüsü", 5, "Çıkıcı-inici"),
    "Saba": (9, "Dügâh", "Saba dörtlüsü", (12, 5, 9, 9), 3, "Çıkıcı-inici"),
    "Segâh": (11, "Segâh", "Segâh beşlisi", "Hicaz dörtlüsü", 3, "Çıkıcı-inici"),
    "Hüzzam": (11, "Segâh", "Hüzzam beşlisi", "Hicaz dörtlüsü", 3, "Çıkıcı-inici"),
    "Acemaşiran": (5, "Acemaşiran", "Çargâh beşlisi", "Çargâh dörtlüsü", 5, "İnici"),
}
SON = " makamı"  # listede "Hicaz makamı" yazar; Hicaz adında on iki perdeli bir gam da var


def aralik(ad):
    return CESNILER[ad] if isinstance(ad, str) else tuple(ad)


def yeni(ad, alt, ust, guclu, seyir, durak=9):
    """Kendi makamın: projede ve ayarlarda duran hâli. Çeşniler sekizliyi doldurmazsa hata verir."""
    a = aralik(alt) + aralik(ust)
    m = {"ad": str(ad).strip()[:30], "aralik": list(a), "guclu": guclu, "seyir": seyir, "durak": durak}
    return denetle(m)


def denetle(m):
    a, ad = m["aralik"], m["ad"]
    if not isinstance(ad, str) or not ad or len(ad) > 30:
        raise ValueError("Makama bir ad ver.")
    if not 3 <= len(a) <= 12 or any(type(x) is not int or x < 2 for x in a) or sum(a) != KOMA:
        raise ValueError(f"Dizinin aralıkları {KOMA} koma etmeli; şu an {sum(a)}.")
    if type(m["guclu"]) is not int or not 2 <= m["guclu"] <= len(a) or m["seyir"] not in SEYIR or type(m["durak"]) is not int or not 0 <= m["durak"] < 12:
        raise ValueError("Güçlü ya da seyir yanlış.")
    if len({round(k * 12 / KOMA) for k in yerler(a)}) < len(a):
        raise ValueError("İki ses piyanoda aynı tuşa düşüyor.")
    return {"ad": ad, "aralik": list(a), "guclu": m["guclu"], "seyir": m["seyir"], "durak": m["durak"]}


def yerler(a):
    """Dizinin seslerinin duraktan uzaklığı, koma."""
    c = [0]
    for x in a[:-1]:
        c.append(c[-1] + x)
    return c


def liste(ozel=()):
    return [m["ad"] + SON for m in ozel] + [ad + SON for ad in MAKAMLAR]


def bul(ad, ozel=()):
    """Listedeki ad -> makam, makam değilse None. gam: yarım sesler, sent: her sesin yarım sesten farkı, guclu: kaçıncı ses (0'dan)."""
    if not ad.endswith(SON):
        return None
    ad = ad[:-len(SON)]
    m = next((m for m in ozel if m["ad"] == ad), None)
    if m:
        a, guclu, seyir, durak, durak_ad, cesni = m["aralik"], m["guclu"], m["seyir"], m["durak"], "", ""
    elif ad in MAKAMLAR:
        durak, durak_ad, alt, ust, guclu, seyir = MAKAMLAR[ad]
        a = aralik(alt) + aralik(ust)
        cesni = alt + (f" ve {ust}" if isinstance(ust, str) else "")
    else:
        return None
    k = yerler(a)
    gam = tuple(round(x * 12 / KOMA) for x in k)
    return {"ad": ad, "aralik": tuple(a), "gam": gam, "sent": tuple(round(x * 1200 / KOMA - 100 * g) for x, g in zip(k, gam)), "guclu": guclu - 1, "seyir": seyir,
            "durak": durak, "durak_ad": durak_ad, "cesni": cesni}


def ince(m, kok, p):
    """Tuşun makamdaki ince perdesi (sent); makamın dışındaysa 0."""
    y = (p - kok) % 12
    return m["sent"][m["gam"].index(y)] if y in m["gam"] else 0


def gorev(m, kok, p):
    """Sesin makamdaki yeri: Karar, Güçlü, Yeden ya da boş."""
    y = (p - kok) % 12
    return "Karar" if not y else "Güçlü" if y == m["gam"][m["guclu"]] else "Yeden" if y == m["gam"][-1] else ""
