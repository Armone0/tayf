# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın Korkut projesini okuması ve değiştirmesi. Arayüzü bilmez; canli.py açık projeyle çağırır. Alan tanımları yapay.py'dedir."""
import json

import beste
import besteci
import calgi
import oneri
import sahne
import sesefekt
from beste import ADIM, PPQ
from yapay import Hata

EFEKTLER = [t for t in sesefekt.EFEKTLER if t not in ("eklenti", "modul")]
LISTE_SINIRI = 400  # bir desenden yazılan nota


def _bul(l, x, ne):
    """Numarası ya da adıyla; aynı adlılardan sonuncusu (yeni eklenen)."""
    o = next((o for o in reversed(l) if o["id"] == x or str(o["id"]) == str(x) or o["ad"] == x), None)
    if not o:
        raise Hata(f"{ne} yok: {x}. Olanlar: {', '.join(f'{o['id']} {o['ad']}' for o in l)[:600]}")
    return o


def _kanal(v, x):
    return _bul(v["kanallar"], x, "Kanal")


def _desen(v, x):
    return _bul(v["desenler"], x, "Desen")


def _iz(v, i):
    if i >= len(v["mikser"]):
        raise Hata(f"Mikser izi yok: {i}. 0 ana çıkış, son iz {len(v['mikser']) - 1}.")
    return v["mikser"][i]


def _sayi(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")


def oku(v, desen=None, liste=None):
    """Projenin yazıyla anlatımı; desen verilirse notaları, liste verilirse seçilebilecek adlar."""
    if liste == "sesler":
        return "Hazır sesler:\n" + "\n".join(f"{g}: {', '.join(h)}" for g, h in calgi.HAZIR.items())
    if liste == "ritimler":
        return "Hazır ritimler (grup: adlar):\n" + "\n".join(f"{g}: {', '.join(h)}" for g, h in besteci.RITIMLER.items())
    if liste == "efektler":
        def alan(a):
            return f"{a[0]} ({a[1]}: {' / '.join(a[2]) if isinstance(a[2], tuple) else f'{a[2]}..{a[3]}'}, ilk {a[-1]})"
        return "Efektler:\n" + "\n".join(f"{t}, {sesefekt.EFEKTLER[t].AD}: {'; '.join(alan(a) for a in sesefekt.EFEKTLER[t].AYARLAR)}" for t in EFEKTLER)
    vurus, olcu = beste.olcu(v)
    l = [f"Tempo {_sayi(v['tempo'])}, salınım {v['salinim']}, ölçü {olcu // vurus}/{beste.OLCU // vurus} ({_sayi(olcu / PPQ)} dörtlük), gam {v['gam'][1]} (kök {v['gam'][0]})."]
    l.append("Kanallar (no, ad, ses, düzey, yön, mikser izi):")
    l += [f"  {k['id']} {k['ad']}, {calgi.hazir_adi(k['tur'], k['ayar']) or k['tur']}, {k['duzey']}, {k['pan']}, iz {k['iz']}{', susturulmuş' if k['sessiz'] else ''}" for k in v["kanallar"]]
    l.append("Desenler (no, ad, ölçü, kanal numarası: nota sayısı):")
    l += [f"  {d['id']} {d['ad']}, {_sayi(d['uzun'] / beste.olcu(v, d)[1])} ölçü, " + (", ".join(f"{k}: {len(n)}" for k, n in d["nota"].items() if n) or "boş") for d in v["desenler"]]
    adlar = {d["id"]: d["ad"] for d in v["desenler"]}
    l.append("Düzen (iz: desen no@başladığı ölçü+uzunluğu):")
    for i, z in enumerate(v["izler"]):
        p = sorted((p for p in v["parcalar"] if p["iz"] == i), key=lambda p: p["bas"])
        if p:
            l.append(f"  {i + 1} {z['ad']}: " + " ".join(f"{p['desen'] if p.get('desen') in adlar else 'ses klibi'}@{_sayi(p['bas'] / olcu + 1)}+{_sayi(p['uzun'] / olcu)}" for p in p[:60]))
    if v.get("isaretler"):
        l.append("Bölümler: " + ", ".join(f"{ad} {_sayi(t / olcu + 1)}. ölçü" for t, ad in v["isaretler"]))
    l.append("Mikser (iz, ad, düzey, yön, efektler sırasıyla):")
    l += [f"  {i} {m['ad']}, {m['duzey']}, {m['pan']}, " + (", ".join(f"{sesefekt.adi(e)}{'' if e['acik'] else ' (kapalı)'}" for e in m["efekt"]) or "efekt yok") for i, m in enumerate(v["mikser"])
          if m["efekt"] or not i or any(k["iz"] == i for k in v["kanallar"])]
    if sahne.al(v)["hucre"]:
        l.append("Sahne kutuları (satır, sütun, içerik): " + "; ".join(f"{h['yer'][0] + 1}, {h['yer'][1] + 1}, {sahne.icerik(v, h)[0]}" for h in sahne.al(v)["hucre"]))
    if v.get("not"):
        l.append("Kullanıcının notları: " + v["not"][:2000])
    if desen is not None:
        d = _desen(v, desen)
        l.append(f"{d['id']} {d['ad']} deseninin notaları, [başlangıç, uzunluk (dörtlük; 0: vurmalı), perde (MIDI), güç]:")
        kalan = LISTE_SINIRI
        for no, n in d["nota"].items():
            if n:
                n = sorted(n, key=lambda n: n[0])
                l.append(f"  kanal {no} {next((k['ad'] for k in v['kanallar'] if str(k['id']) == no), '')}: " + " ".join(f"[{_sayi(a[0] / PPQ)},{_sayi(a[1] / PPQ)},{a[2]},{a[3]}]" for a in n[:kalan]) + (" ..." if len(n) > kalan else ""))
                kalan = max(kalan - len(n), 0)
    return "\n".join(l)


# --- işlemler ---

def _ses(ad):
    if not any(ad in h for h in calgi.HAZIR.values()):
        raise Hata(f"Hazır ses yok: {ad}. Adları pencere_muzik_bak liste=sesler ile al.")
    return calgi.hazir(ad)


def _proje(v, tempo=None, salinim=None, gam=None, kok=None, notlar=None):
    if tempo is not None:
        v["tempo"] = tempo
    if salinim is not None:
        v["salinim"] = salinim
    if gam is not None:
        import muzikparca  # gamların adları piyanonun yanında
        if gam not in muzikparca.GAMLAR:
            raise Hata(f"Gam yok: {gam}. Olanlar: {', '.join(muzikparca.GAMLAR)}")
        v["gam"] = [v["gam"][0], gam]
    if kok is not None:
        v["gam"] = [kok, v["gam"][1]]
    if notlar is not None:
        v["not"] = notlar


def _kanal_yaz(v, k, ad=None, duzey=None, pan=None, sessiz=None, iz=None):
    for a, x in (("ad", ad), ("duzey", duzey), ("pan", pan), ("sessiz", sessiz)):
        if x is not None:
            k[a] = x
    if iz is not None:
        _iz(v, iz)
        k["iz"] = iz


def _kanal_ekle(v, ses, ad=None, **a):
    _kanal_yaz(v, beste.kanal_ekle(v, *_ses(ses), ad or ses), **a)


def _kanal_degistir(v, kanal, ses=None, **a):
    k = _kanal(v, kanal)
    if ses:
        k["tur"], ayar = _ses(ses)
        k["ayar"], k["kes"] = {**calgi.varsayilan(k["tur"]), **ayar}, k["tur"] == "davul"
    _kanal_yaz(v, k, **a)


def _desen_boyu(v, d, olcu):
    d["uzun"] = max(int(round(olcu * beste.olcu(v, d)[1])), ADIM)


def _desen_ekle(v, ad, olcu=1, kopya=None):
    d = beste.desen_ekle(v, None if kopya is None else _desen(v, kopya))
    d["ad"] = ad
    if kopya is None or olcu != 1:
        _desen_boyu(v, d, olcu)


def _desen_degistir(v, desen, ad=None, olcu=None):
    d = _desen(v, desen)
    if ad:
        d["ad"] = ad
    if olcu:
        _desen_boyu(v, d, olcu)


def _desen_sil(v, desen):
    if len(v["desenler"]) == 1:
        raise Hata("Son desen silinemez.")
    beste.desen_sil(v, _desen(v, desen)["id"])


def _notalar(v, desen, kanal, notalar, ekle=False):
    d, k, l = _desen(v, desen), _kanal(v, kanal), []
    for n in notalar:
        if len(n) < 3:
            raise Hata("Nota [başlangıç, uzunluk, perde, güç] olmalı; güç verilmezse 100.")
        b, u, p, g = (*n, 100)[:4]
        b, u = int(round(b * PPQ)), int(round(u * PPQ))
        if not (0 <= b < d["uzun"] and u >= 0 and 0 <= p <= 127 and 1 <= g <= 127):
            raise Hata(f"Nota sınır dışı: {n}. Desen {_sayi(d['uzun'] / PPQ)} dörtlük, perde 0-127, güç 1-127.")
        l.append([b, u, int(p), int(g), 0])
    d["nota"][str(k["id"])] = (d["nota"].get(str(k["id"]), []) if ekle else []) + l


def _adimlar(v, desen, kanal, adimlar, perde=60):
    d, k = _desen(v, desen), _kanal(v, kanal)
    if fazla := set(adimlar) - set("xo."):
        raise Hata(f"adimlar yalnız x (güçlü), o (hafif) ve . (boş) içerir; fazlası: {''.join(sorted(fazla))}")
    if len(adimlar) * ADIM > d["uzun"]:
        raise Hata(f"Desen {d['uzun'] // ADIM} adım; {len(adimlar)} adım verildi.")
    n = d["uzun"] // ADIM
    d["nota"][str(k["id"])] = [[i * ADIM, 0, perde, 100 if c == "x" else 62, 0] for i, c in enumerate((adimlar * (n // max(len(adimlar), 1) + 1))[:n]) if c != "."]


def _ritim(v, desen, grup, ad):
    if ad not in besteci.RITIMLER.get(grup, ()):
        raise Hata(f"Ritim yok: {grup}, {ad}. Adları pencere_muzik_bak liste=ritimler ile al.")
    d = _desen(v, desen)
    uzun, sesler = besteci.ritim(grup, ad)
    n = max(-(-d["uzun"] // uzun), 1)
    d["uzun"] = n * uzun
    d.pop("olcu", None)
    if "(" in ad:
        d["olcu"] = [int(x) for x in ad[ad.index("(") + 1:-1].split("/")]
    for ses, l in sesler.items():
        k = next((k for k in v["kanallar"] if k["ad"] == ses), None) or beste.kanal_ekle(v, *calgi.hazir(ses), ses)
        d["nota"][str(k["id"])] = [[x[0] + i * uzun, *x[1:]] for i in range(n) for x in l]


def _parca(v, desen, iz, bas, olcu=None):
    d, boy = _desen(v, desen), beste.olcu(v)[1]
    if iz > len(v["izler"]):
        raise Hata(f"Düzen izi yok: {iz}. Son iz {len(v['izler'])}.")
    b, u = int(round((bas - 1) * boy)), int(round(olcu * boy)) if olcu else d["uzun"]
    if any(p["iz"] == iz - 1 and p["bas"] < b + u and p["bas"] + p["uzun"] > b for p in v["parcalar"]):
        raise Hata(f"{iz}. izde {_sayi(bas)}. ölçüden başlayan yer dolu. Önce parcalari_sil kullan ya da başka iz seç.")
    v["parcalar"].append({"id": beste.yeni_no(v), "iz": iz - 1, "bas": b, "uzun": u, "ofset": 0, "desen": d["id"]})


def _parcalari_sil(v, iz=None):
    v["parcalar"] = [p for p in v["parcalar"] if iz is not None and p["iz"] != iz - 1]


def _isaret(v, bas, ad):
    t = int(round((bas - 1) * beste.olcu(v)[1]))
    v["isaretler"] = sorted([x for x in v.get("isaretler", ()) if x[0] != t] + ([[t, ad[:40]]] if ad else []))


def _duzen_oner(v, bicim):
    try:
        oneri.duzen_kur(v, bicim)
    except ValueError as e:
        raise Hata(str(e)) from None


def _iz_ayari(v, iz, duzey=None, pan=None, sessiz=None):
    m = _iz(v, iz)
    m.update({a: x for a, x in (("duzey", duzey), ("pan", pan), ("sessiz", sessiz)) if x is not None})


def _efekt_yaz(e, ayar):
    alan = {a[0]: a for a in sesefekt.EFEKTLER[e["tur"]].AYARLAR}
    for ad, x in (ayar or {}).items():
        a = alan.get(ad)
        if not a:
            raise Hata(f"{sesefekt.adi(e)} efektinde {ad} yok. Olanlar: {', '.join(alan)}")
        if isinstance(a[2], tuple):
            if x not in a[2]:
                raise Hata(f"{ad} şunlardan biri olmalı: {', '.join(a[2])}")
        elif type(x) not in (int, float) or not a[2] <= x <= a[3]:
            raise Hata(f"{ad} {a[2]} ile {a[3]} arasında olmalı.")
        e["ayar"][ad] = x


def _efekt_ekle(v, iz, tur, ayar=None):
    m = _iz(v, iz)
    if tur not in EFEKTLER:
        raise Hata(f"Efekt yok: {tur}. Olanlar: {', '.join(EFEKTLER)}")
    if len(m["efekt"]) >= beste.EN_COK_EFEKT:
        raise Hata("İzde boş efekt yuvası yok.")
    e = beste.efekt(v, tur)
    _efekt_yaz(e, ayar)
    # ana çıkışın sınırlayıcısı hep sonda kalsın
    m["efekt"].insert(len(m["efekt"]) - bool(m["efekt"] and m["efekt"][-1]["tur"] == "sinir" and not iz), e)


def _efekt(v, iz, sira):
    m = _iz(v, iz)
    if sira > len(m["efekt"]):
        raise Hata(f"{iz}. izde {sira}. efekt yok.")
    return m["efekt"], sira - 1


def _efekt_degistir(v, iz, sira, ayar=None, acik=None):
    l, i = _efekt(v, iz, sira)
    _efekt_yaz(l[i], ayar)
    if acik is not None:
        l[i]["acik"] = acik


def _efekt_sil(v, iz, sira):
    l, i = _efekt(v, iz, sira)
    del l[i]


def _sahne_kutu(v, satir, sutun, desen=None):
    if desen is None:
        sahne.sil(v, satir - 1, sutun - 1)
    else:
        sahne.koy(v, satir - 1, sutun - 1, {"desen": _desen(v, desen)["id"]})


ISLEVLER = {"proje": _proje, "kanal_ekle": _kanal_ekle, "kanal": _kanal_degistir, "kanal_sil": lambda v, kanal: beste.kanal_sil(v, _kanal(v, kanal)["id"]), "desen_ekle": _desen_ekle, "desen": _desen_degistir, "desen_sil": _desen_sil,
            "notalar": _notalar, "adimlar": _adimlar, "ritim": _ritim, "parca": _parca, "parcalari_sil": _parcalari_sil, "bolum_adi": _isaret, "duzen_oner": _duzen_oner, "iz": _iz_ayari, "efekt_ekle": _efekt_ekle,
            "efekt": _efekt_degistir, "efekt_sil": _efekt_sil, "sahne_kutu": _sahne_kutu}


def uygula(v, islemler):
    """İşlemlerin hepsi uygulanmış yeni proje; biri olmazsa Hata, v'ye dokunulmaz."""
    v = json.loads(json.dumps(v))
    for i, x in enumerate(islemler, 1):
        try:
            ISLEVLER[x["is"]](v, **{a: d for a, d in x.items() if a != "is"})
        except Hata as e:
            raise Hata(f"{i}. işlem ({x['is']}): {e} Hiçbir değişiklik yapılmadı.") from None
    try:
        return beste.denetle(v)
    except (ValueError, KeyError, TypeError) as e:
        raise Hata(f"Proje bozulurdu ({e}). Hiçbir değişiklik yapılmadı.") from None
