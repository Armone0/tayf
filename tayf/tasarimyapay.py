# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın Umay'daki işleri: şablon, öğe, yazı takımı, zemin, palet, marka, boyut, hareket, sayfa. Girdinin biçimini yapay.UMAY denetler."""
import hareket as H
import tasarim as T
from sayfa import EN_COK
from tasarimhareket import birimler, sirayla
from tasarimsablon import SABLONLAR
from yapay import Hata, renk_oku

SABLON = {ad: uret for ad, _, uret in SABLONLAR}


class Is:
    """Tasarımın kopyası üstünde sırayla işler; hata olursa pencereye hiçbir şey yazılmaz."""

    def __init__(self, bilgi, sayfalar, yer, markalar):
        self.bilgi, self.sayfalar, self.yer, self.markalar = dict(bilgi), [[k.kopya() for k in s] for s in sayfalar], yer, markalar

    @property
    def L(self):
        return self.sayfalar[self.yer]

    @L.setter
    def L(self, v):
        self.sayfalar[self.yer] = v

    @property
    def wh(self):
        return self.bilgi["w"], self.bilgi["h"]

    def _ekle(self, yeni):
        n = max((k.grup for k in self.L), default=0)
        for k in yeni:
            k.grup = k.grup and k.grup + n
        self.L = [*self.L, *yeni]

    def sablon(self, ad):
        b = SABLON[ad]()
        w, h = b["bilgi"]["w"], b["bilgi"]["h"]
        if not any(self.sayfalar):
            self.bilgi, self.sayfalar, self.yer = b["bilgi"], b["sayfalar"], 0
            return
        if len(self.sayfalar) + len(b["sayfalar"]) - 1 > EN_COK:
            raise Hata(f"Bir tasarımda en çok {EN_COK} sayfa olur.")
        yeni = [T.uyarla(s, w, h, *self.wh) if (w, h) != self.wh else s for s in b["sayfalar"]]
        self.sayfalar[self.yer:self.yer + 1] = yeni

    def oge(self, ad, x, y, boy, renk=None):
        tur = next(t for t, d in T.OGELER.items() if ad in d)
        self._ekle(T.oge(tur, ad, x, y, boy, renk_oku(renk) if renk else T.vurgu_rengi(self.L)))

    def yazi_takimi(self, ad, x, y, en, renk=None, vurgu=None):
        self._ekle(T.kombin(ad, x, y, en, renk_oku(renk) if renk else T.yazi_rengi(self.L), renk_oku(vurgu) if vurgu else T.vurgu_rengi(self.L)))

    def zemin(self, renk, gecis=None, aci=45, butun_sayfalar=False):
        for i in range(len(self.sayfalar)) if butun_sayfalar else (self.yer,):
            self.sayfalar[i] = T.zemin_koy(self.sayfalar[i], [T.zemin(*self.wh, renk_oku(renk), renk_oku(gecis) if gecis else None, aci)], (T.ZEMIN,))

    def desen(self, ad=None):
        self.L = T.zemin_koy(self.L, [T.desen(ad, *self.wh, T.zit(T.zemin_rengi(self.L)))] if ad else [], (T.DESEN,))

    def palet(self, ad=None, renkler=None):
        if not (ad or renkler):
            raise Hata("ad ya da renkler gerekli.")
        var = T.renkler(self.sayfalar)
        if not var:
            raise Hata("Tasarım boş; önce şablon ya da öğe ekle.")
        self.sayfalar = T.renk_degistir(self.sayfalar, T.palet_esle(var, [renk_oku(r) for r in renkler] if renkler else T.PALETLER[ad]))

    def yazi_tipleri(self, baslik, metin):
        self.sayfalar = T.yazi_tipi_ver(self.sayfalar, baslik, metin)

    def marka(self, ad):
        m = next((m for m in self.markalar if m["ad"] == ad), None)
        if not m:
            raise Hata(f"Bu adla marka yok. Olanlar: {', '.join(m['ad'] for m in self.markalar) or 'hiç yok'}")
        if m["renkler"] and T.renkler(self.sayfalar):
            self.palet(renkler=m["renkler"])
        self.yazi_tipleri(m["baslik"], m["govde"])

    def boyut(self, en, yuk):
        if (en, yuk) != self.wh:
            self.sayfalar = [T.uyarla(s, *self.wh, en, yuk) for s in self.sayfalar]
            self.bilgi = {**self.bilgi, "w": en, "h": yuk}

    def hareket(self, oge=None, sayfa_suresi=None, gecis=None, **alan):
        if sayfa_suresi:
            self.bilgi["sure"] = float(sayfa_suresi)
        if gecis:
            self.bilgi["gecis"] = H.GECISLER.index(gecis)
        alan = {a: None if v == "Yok" else v for a, v in alan.items()}
        if not alan:
            return
        if oge is None and alan.get("giris"):
            sirayla(self.L, alan.pop("giris"), self.bilgi.get("sure", H.SURE))
        if oge is not None and oge >= len(self.L):
            raise Hata(f"{oge} numaralı öğe yok.")
        for b in birimler(self.L):
            if any(k is self.L[oge] for k in b) if oge is not None else not any(k.kilit for k in b):
                for k in b:
                    k.hareket = H.oku({**(k.hareket or {}), **alan})

    def sayfa(self, ne, no=None):
        if ne in ("ekle", "cogalt"):
            if len(self.sayfalar) >= EN_COK:
                raise Hata(f"Bir tasarımda en çok {EN_COK} sayfa olur.")
            self.yer += 1
            self.sayfalar.insert(self.yer, [k.kopya() for k in self.sayfalar[self.yer - 1]] if ne == "cogalt" else [])
            return
        if ne == "git":
            if not no or no > len(self.sayfalar):
                raise Hata(f"no 1 ile {len(self.sayfalar)} arasında olmalı.")
            self.yer = no - 1
        elif len(self.sayfalar) == 1:
            raise Hata("Tek kalan sayfa silinemez.")
        else:
            del self.sayfalar[self.yer]
            self.yer = min(self.yer, len(self.sayfalar) - 1)


def uygula(bilgi, sayfalar, yer, markalar, islemler):
    """(bilgi, sayfalar, açık sayfa)"""
    s = Is(bilgi, sayfalar, yer, markalar)
    for n, i in enumerate(islemler, 1):
        try:
            getattr(s, i["is"])(**{a: v for a, v in i.items() if a != "is"})
        except Hata as e:
            raise Hata(f"{n}. işlem ({i['is']}): {e} Hiçbir değişiklik yapılmadı.") from e
    return s.bilgi, s.sayfalar, s.yer
