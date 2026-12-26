# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Umay'da öğelerin hareketi: hangi anda nerede, ne kadar büyük ve görünür oldukları. Çizim bilmez."""
import math

GIRISLER = ("Belirme", "Yükselme", "Alçalma", "Soldan", "Sağdan", "Büyüme", "Küçülme", "Zıplama", "Dönerek", "Daktilo")
SUREKLILER = ("Nabız", "Salınım", "Süzülme", "Dönme")
GECISLER = ("Yok", "Solma", "Kaydırma")
GECIS_SURE = 0.5
SURE = 4.0  # bir sayfanın süresi, saniye
DURGUN = {"dx": 0.0, "dy": 0.0, "olcek": 1.0, "aci": 0.0, "opak": 1.0, "harf": 1.0}


def oku(d):
    """Dosyadan gelen hareket; tanınmayan ad düşer, hiç hareket kalmazsa None."""
    if not isinstance(d, dict):
        return None

    def sayi(a, az, cok, ilk):
        v = d.get(a)
        return float(min(max(v, az), cok)) if type(v) in (int, float) and math.isfinite(v) else ilk
    y = {a: d.get(a) if d.get(a) in adlar else None for a, adlar in (("giris", GIRISLER), ("cikis", GIRISLER), ("surekli", SUREKLILER))}
    return {**y, "bas": sayi("bas", 0, 30, 0.0), "sure": sayi("sure", 0.1, 10, 0.7)} if any(y.values()) else None


def _hali(ad, u, r, w, h):
    """Girişin u anındaki (0 görünmüyor, 1 yerinde) hâli. r: öğenin (sol, üst, sağ, alt) yeri."""
    if u >= 1:
        return {}
    e = 1 - (1 - u) ** 3  # hızlı başlar, yumuşak durur
    if ad == "Belirme":
        return {"opak": u}
    if ad in ("Yükselme", "Alçalma"):
        return {"dy": (1 - e) * 0.1 * h * (1 if ad == "Yükselme" else -1), "opak": min(1, u * 2)}
    if ad == "Soldan":
        return {"dx": -(1 - e) * r[2]}
    if ad == "Sağdan":
        return {"dx": (1 - e) * (w - r[0])}
    if ad == "Büyüme":
        return {"olcek": 0.4 + 0.6 * e, "opak": min(1, u * 2)}
    if ad == "Küçülme":
        return {"olcek": 1.7 - 0.7 * e, "opak": min(1, u * 2)}
    if ad == "Zıplama":  # yerini biraz aşıp geri gelir
        return {"olcek": max(0.01, 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2), "opak": min(1, u * 5)}
    if ad == "Dönerek":
        return {"olcek": 0.3 + 0.7 * e, "aci": -120 * (1 - e), "opak": min(1, u * 2)}
    return {"harf": u}  # Daktilo


def hal(d, t, sayfa, r, w, h):
    """Öğenin, sayfa açıldıktan t saniye sonraki hâli; sayfa: sayfanın süresi. d None ise durur."""
    s = dict(DURGUN)
    if not d:
        return s

    def kat(y):
        for a, v in y.items():
            s[a] = s[a] + v if a in ("dx", "dy", "aci") else s[a] * v
    if d["giris"]:
        u = (t - d["bas"]) / d["sure"]
        if u < 0:
            return {**s, "opak": 0.0}
        kat(_hali(d["giris"], u, r, w, h))
    if d["cikis"]:
        kat(_hali(d["cikis"], max(0, min(1, (sayfa - t) / d["sure"])), r, w, h))
    if d["surekli"] == "Nabız":
        s["olcek"] *= 1 + 0.05 * math.sin(t * 2 * math.pi / 1.4)
    elif d["surekli"] == "Salınım":
        s["aci"] += 5 * math.sin(t * 2 * math.pi / 2)
    elif d["surekli"] == "Süzülme":
        s["dy"] += 0.012 * h * math.sin(t * 2 * math.pi / 2.6)
    elif d["surekli"] == "Dönme":
        s["aci"] += t * 45
    return s
