# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın Akana'daki tahtayı okuması ve değiştirmesi. Pencereye dokunmaz; canli.py açık tahtayla çağırır. Alan tanımları yapay.py'dedir."""
import json
import math
import random

import cv2
import numpy as np
from PyQt5.QtCore import QBuffer, QRectF

import tahta as T
import tahtaciz as C
import tahtasekil
import yapay
from katman import dizi
from yapay import Hata

LISTE_SINIRI = 400  # yanıtta yazılan öğe
EN_COK_DIZ = 1000
# işlemdeki alan -> öğenin ayarı
AYARLAR = {"renk": "cizgi", "dolgu": "dolgu", "doku": "doku", "kalinlik": "kalinlik", "cizgi_stili": "stil", "puruz": "puruz", "opaklik": "opaklik", "yuvarlak": "yuvarlak",
           "yazi_tipi": "tip", "boy": "boy", "hiza": "hiza", "dikey": "dikey", "uc_bas": "uc_bas", "uc_son": "uc_son", "dik": "dik"}
KENARLAR = {"sol": (0, 0), "yatay_orta": (0, 0.5), "sag": (0, 1), "ust": (1, 0), "dikey_orta": (1, 0.5), "alt": (1, 1)}


# ---------- okuma ----------

def _anlat(o, cerceveler, secim, adlar):
    k = [round(x) for x in T.kutusu(o)]
    d = {"no": o.id, "tur": "not" if o.kagit else o.tur, "x": k[0], "y": k[1], "en": k[2] - k[0], "yuk": k[3] - k[1]}
    if o.id in adlar:
        d["ad"] = adlar[o.id]
    if o.metin:
        d["metin"] = o.metin[:600] + ("... (devamı var)" if len(o.metin) > 600 else "")
        if o.tur != "cerceve":
            d["boy"] = round(o.boy, 1)
    if o.tur in ("ok", "cizgi"):
        d |= {a: x.id for a, x in (("bas", o.bas), ("son", o.son)) if x}
        if len(d.keys() & {"bas", "son"}) < 2 and len(o.noktalar) <= 12:
            d["noktalar"] = [[round(x), round(y)] for x, y in T.mutlak(o)]
    if o.tur not in ("resim", "cerceve"):
        d["renk"] = o.cizgi
    d |= {a: v for a, v in (("dolgu", o.dolgu), ("aci", round(o.aci, 1)), ("grup", o.grup)) if v}
    if o.adres:
        d["baglanti"] = "bilgisayardaki dosya" if o.adres.startswith("dosya:") else o.adres[:300]  # kullanıcının klasörleri görünmesin
    x, y = (k[0] + k[2]) / 2, (k[1] + k[3]) / 2
    if c := next((c for c in cerceveler if c.id != o.id and c.x <= x <= c.x + c.w and c.y <= y <= c.y + c.h), None):
        d["cerceve"] = c.id
    d |= {a: True for a, v in (("kilitli", o.kilitli), ("secili", o.id in secim)) if v}
    return json.dumps(d, ensure_ascii=False)


def _uyarilar(b, degisen):
    """Değişen öğelerden yazısı sığmayanlar ve başkasıyla kısmen üst üste binenler."""
    L, D = [], [(o, T.kutusu(o)) for o in b.ogeler if not T.cizgi_mi(o)]
    for o, k in D:
        if o.id not in degisen:
            continue
        if o.metin and o.tur not in ("resim", "cerceve") and (en := C._satir_eni(o)) and any(C.yazi_yolu(s, o.tip, o.boy, "sol", 0)[1] > en for s in o.metin.split()):
            L.append(f"{o.id}: bir kelimesi sığmayıp bölündü; genişlet ya da harfi küçült.")
        for p, q in D:
            if p.id == o.id or p.id in degisen and p.id < o.id or o.grup and o.grup == p.grup:
                continue
            ust = min(k[2], q[2]) - max(k[0], q[0]) > 3 and min(k[3], q[3]) - max(k[1], q[1]) > 3
            icinde = any(x[0] <= y[0] + 3 and x[1] <= y[1] + 3 and x[2] >= y[2] - 3 and x[3] >= y[3] - 3 for x, y in ((k, q), (q, k)))
            if ust and not icinde:
                L.append(f"{o.id} ile {p.id} kısmen üst üste.")
        if len(L) > 20:
            return [*L[:20], "..."]
    return L


def oku(b, bolge=None, degisen=None, adlar=None, secim=(), gorunen=None):
    """(tahtanın yazıyla anlatımı, resmi). bolge: tahtanın bütününü gösteren resme göre oran. degisen verilirse yalnız o öğeler listelenir."""
    yuvarla = lambda k: f"x {round(k[0])}..{round(k[2])}, y {round(k[1])}..{round(k[3])}"
    on = f"Zemin {b.zemin}. " + (f"Kullanıcının ekranında görünen yer: {yuvarla(gorunen)}. " if gorunen else "")
    if not b.ogeler:
        return on + "Tahta boş.", None
    alan = C._alan(b.ogeler)
    if bolge:
        x0, y0, x1, y1 = bolge
        if x1 - x0 < 0.001 or y1 - y0 < 0.001:
            raise Hata("bolge [sol, üst, sağ, alt] olmalı ve boş olmamalı.")
        alan = QRectF(alan.x() + x0 * alan.width(), alan.y() + y0 * alan.height(), (x1 - x0) * alan.width(), (y1 - y0) * alan.height())
    icerde = [o for o in b.ogeler if C._boyali(o).intersects(alan)] if bolge else b.ogeler
    kat = min(yapay.ONIZLEME / max(alan.width(), alan.height()), 3.0)
    resim = cv2.cvtColor(np.ascontiguousarray(dizi(C.resme(icerde, b.zemin, kat, alan))[..., :3]), cv2.COLOR_BGR2RGB)
    on += f"{len(b.ogeler)} öğe, kapladığı alan {yuvarla(T.kapsam(b.ogeler))}. Resimde görünen: {yuvarla((alan.left(), alan.top(), alan.right(), alan.bottom()))}.\n"
    L = [o for o in icerde if degisen is None or o.id in degisen]
    if degisen is None:
        on += "Bölgedeki öğeler" if bolge else "Öğeler"
    else:
        on += "Değişen öğeler" if L else "Listelenecek yeni ya da değişen öğe yok."
    if L:
        on += " (alttan üste; x, y sol üst köşe):"
    C_ = [o for o in b.ogeler if o.tur == "cerceve"]
    satirlar = [_anlat(o, C_, secim, adlar or {}) for o in L[:LISTE_SINIRI]]
    if len(L) > LISTE_SINIRI:
        satirlar.append(f"... {len(L) - LISTE_SINIRI} öğe daha var; bolge vererek bak.")
    if degisen and (U := _uyarilar(b, degisen)):
        satirlar += ["Denetle:", *U]
    return "\n".join([on, *satirlar]), resim


# ---------- değiştirme ----------

def _renk(x):
    r = T._renk(x, None)
    if not r:
        raise Hata(f"Renk #rrggbb olmalı: {x}")
    return r


class Is:
    """Bir isteğin işlemleri: b her işlemde yenilenir, adlar yeni öğelere verilen geçici adlardır."""

    def __init__(self, b):
        self.b, self.adlar = b, {}

    # --- ortak ---

    def no(self, x):
        n = self.adlar.get(x, int(x) if x.isascii() and x.isdigit() else None)
        if n is None or not any(o.id == n for o in self.b.ogeler):
            raise Hata(f"Öğe yok: {x}. Numarasını pencere_bak bolum=tahta ile gör; bu istekte eklediğine ad ver.")
        return n

    def oge(self, x):
        n = self.no(x)
        return next(o for o in self.b.ogeler if o.id == n)

    def _acik(self, idler):
        """Kilitli öğeye dokunulmaz."""
        if k := [str(o.id) for o in self.b.ogeler if o.id in idler and o.kilitli]:
            raise Hata(f"Kullanıcı bu öğeyi kilitlemiş: {', '.join(k[:10])}. İstersen kilidini açmasını iste.")
        return idler

    def kume(self, nolar):
        """Öğeler, gruplarıyla."""
        return self._acik(T.grubuyla(self.b, {self.no(x) for x in nolar}))

    def _adla(self, ad, no):
        if ad is None:
            return
        if ad.isdigit() or not ad.strip():
            raise Hata("ad yalnız rakam ya da boş olamaz; numarayla karışır.")
        if ad in self.adlar:
            raise Hata(f"Bu ad bu istekte zaten var: {ad}")
        self.adlar[ad] = no

    def _yeni(self, tur, **d):
        return T.Oge(T.yeni_id(self.b), tur, tohum=random.randrange(1, 2 ** 31), **{"cizgi": T.uyan(T.KOYU, self.b.zemin), "doku": "duz", **d})

    def _koy(self, o, ad):
        self._adla(ad, o.id)
        self.b = T.oturt(self.b._replace(ogeler=(*self.b.ogeler, o)), {o.id})

    def _ayarla(self, o, ayar):
        """Görünüm alanlarını öğeye verir; işine yaramayan alan hatadır."""
        d = {}
        for a, v in ayar.items():
            k = AYARLAR[a]
            if not (C.ilgili(k, o) or k in C.YAZILI and o.tur not in ("resim", "cerceve", "kalem")):
                raise Hata(f"{a} bu öğede işe yaramaz ({'not' if o.kagit else o.tur}).")
            if k in ("cizgi", "dolgu"):
                if not v and (k == "cizgi" or o.kagit):
                    raise Hata(f"{a} boş olamaz.")
                v = v and _renk(v)
            d[k] = v / 100 if k == "opaklik" else float(v) if k in ("kalinlik", "boy") else v
        if d.get("dik", o.dik) != o.dik:  # düz oka dönünce dirsekler kalmasın
            o = T.noktali(o, [T.mutlak(o)[0], T.mutlak(o)[-1]])._replace(dirsek=0.0)
        return o._replace(**d)

    # --- ekleyenler ---

    def sekil(self, x, y, en, yuk, tur="kutu", metin="", ad=None, **ayar):
        self._koy(C.sigdir(self._ayarla(self._yeni(tur, x=float(x), y=float(y), w=float(en), h=float(yuk), metin=metin), ayar)), ad)

    def not_(self, x, y, metin, en=C.NOT_BOYU, yuk=C.NOT_BOYU, kagit=None, ad=None, **ayar):
        dolgu = _renk(kagit) if kagit else T.uyan(T.DOLGULAR[1], self.b.zemin)
        o = self._yeni("kutu", x=float(x), y=float(y), w=float(en), h=float(yuk), metin=metin, dolgu=dolgu, kalinlik=1.0, puruz=0, yuvarlak=False, kagit=True)
        self._koy(C.sigdir(self._ayarla(o, ayar)), ad)

    def yazi(self, x, y, metin, en=0, hiza="sol", ad=None, **ayar):
        if not metin.strip():
            raise Hata("metin boş olamaz.")
        o = self._ayarla(self._yeni("yazi", x=float(x), y=float(y), metin=metin, sarma=float(en), hiza="sol"), ayar)
        self._koy(C.sigdir(o)._replace(hiza=hiza), ad)  # sola yaslı ölçülür ki x hep sol kenar olsun

    def _uc(self, x):
        o = self.oge(x)
        if T.cizgi_mi(o) or o.tur == "cerceve":
            raise Hata(f"{x}: oka, çizgiye ve çerçeveye bağlanılmaz; bir şekle bağla.")
        return o

    def _cizgi(self, tur, bas=None, son=None, noktalar=(), kapali=False, metin="", dik=False, uc_son=None, ad=None, **ayar):
        A, B = (x is not None and self._uc(x) for x in (bas, son))
        if A and B and A.id == B.id:
            raise Hata("Ok aynı şekilden çıkıp ona dönemez.")
        N = [tuple(map(float, p)) for p in noktalar]
        if kapali:
            if A or B or len(N) < 3:
                raise Hata("Kapalı çizgi en az 3 nokta ister ve şekle bağlanmaz.")
            N.append(N[0])
        L = [*([T.orta(A)] if A else ()), *N, *([T.orta(B)] if B else ())]
        if len(L) < 2 or not (A and B) and all(math.dist(L[0], p) < 1 for p in L):
            raise Hata("Çizginin iki ucu olmalı: bas, son ya da farklı noktalar ver.")
        if dik and len(L) > 2:
            raise Hata("dik ok yolunu kendisi bulur; ara nokta verme.")
        o = T.noktali(self._yeni(tur, metin=metin, yuvarlak=not kapali), L)
        if tur == "ok":
            ayar["uc_son"] = "ok" if uc_son is None else uc_son
            o = o._replace(dik=dik, boy=22.0)
        self._koy(self._ayarla(o, ayar)._replace(bas=T.Bag(A.id) if A else None, son=T.Bag(B.id) if B else None), ad)

    def ok(self, **d):
        self._cizgi("ok", **d)

    def cizgi(self, **d):
        self._cizgi("cizgi", **d)

    def cerceve(self, metin, icine=None, x=None, y=None, en=None, yuk=None, ad=None):
        verilen = [v is not None for v in (x, y, en, yuk)]
        if icine and any(verilen) or not icine and not all(verilen):
            raise Hata("Çerçeveye ya icine ya da x, y, en ve yuk'un hepsi verilir.")
        if icine:
            k = T.kapsam([o for o in self.b.ogeler if o.id in T.grubuyla(self.b, {self.no(n) for n in icine})])
            x, y, en, yuk = k[0] - 40, k[1] - 40, k[2] - k[0] + 80, k[3] - k[1] + 80
        if not metin.strip():
            raise Hata("Çerçevenin adı boş olamaz.")
        self._koy(T._cerceve(self._yeni("cerceve", x=float(x), y=float(y), w=float(en), h=float(yuk)), metin), ad)

    def _ekle(self, L, x, y):
        """Öğeleri sol üst köşeleri (x, y) olacak biçimde koyar, numaraları sırayla döner."""
        k, n = T.kapsam(L), T.yeni_id(self.b)
        self.b = T.ekle(self.b, L, x - k[0], y - k[1])[0]
        return [n + i for i in range(len(L))]

    def hazir_sekil(self, sekil, x, y, en=None, metin=None, renk=None, dolgu="", ad=None):
        V = T.Oge._field_defaults
        stil = {k: V[k] for k in ("kalinlik", "stil", "puruz", "opaklik", "tip")} | {"cizgi": _renk(renk) if renk else T.KOYU, "dolgu": dolgu and _renk(dolgu), "doku": "duz"}
        L = tahtasekil.hazirla(next(o for _, S in tahtasekil.SEKILLER for a, o in S if a == sekil), stil, self.b.zemin)
        k = T.kapsam(L)
        if en:
            L = [T.olcekle(o, en / max(k[2] - k[0], 1), k[:2]) for o in L]
        i = next((i for i, o in enumerate(L) if not T.cizgi_mi(o)), 0)
        if metin:
            if T.cizgi_mi(L[i]):
                raise Hata(f"{sekil} yazı almaz; yanına yazi ekle.")
            L[i] = L[i]._replace(metin=metin)
        self._adla(ad, self._ekle(L, x, y)[i])

    def hazir_tahta(self, tahta):
        L = [C.sigdir(o) for o in tahtasekil.tahta_kur(next(f for a, _, f in tahtasekil.TAHTALAR if a == tahta), self.b.zemin)]
        k = T.kapsam(self.b.ogeler) if self.b.ogeler else None
        self._ekle(L, *((k[2] + 120, k[1]) if k else (0, 0)))

    def resim(self, yol, x, y, en, ad=None):
        im, t = yapay._foto(yol).im, QBuffer()
        t.open(QBuffer.WriteOnly)
        im.save(t, "PNG" if im.hasAlphaChannel() and yol.lower().endswith((".png", ".webp", ".gif")) else "JPEG", 92)
        veri, w, h = C.resim_hazirla(bytes(t.data()))
        self._koy(self._yeni("resim", x=float(x), y=float(y), w=float(en), h=en * h / w, resim=veri), ad)

    # --- değiştirenler ---

    def degistir(self, no, x=None, y=None, en=None, yuk=None, aci=None, metin=None, bas=None, son=None, baglanti=None, **ayar):
        o = self.oge(no)
        self._acik({o.id})
        if (x is not None or y is not None) and (o.bas or o.son):
            raise Hata(f"{no} bağlı bir ok: yeri şekillerinden gelir, şekilleri taşı.")
        if metin is not None:
            if o.tur in ("resim", "kalem"):
                raise Hata(f"{no} yazı almaz.")
            if o.tur in ("yazi", "cerceve") and not metin.strip():
                raise Hata("metin boş olamaz; öğeyi kaldırmak için sil kullan.")
            o = o._replace(metin=T.tek_satir(metin) if o.tur == "cerceve" else metin)
        o = self._ayarla(o, ayar)
        if en or yuk:
            if o.bas or o.son:
                raise Hata(f"{no} bağlı bir ok: boyu şekillerinden gelir.")
            if o.tur == "yazi":
                if yuk:
                    raise Hata("Yazı öğesinde yuk verilmez; harf için boy, satır genişliği için en.")
                o = o._replace(sarma=float(en), w=float(en))
            else:
                w, h = en or (o.w * yuk / o.h if o.tur == "resim" else o.w), yuk or (o.h * en / o.w if o.tur == "resim" else o.h)
                o = T.boyutla(o, float(w), float(h))
        if aci is not None:
            if o.noktalar or o.tur == "cerceve":
                raise Hata("Çizgi ve çerçeve döndürülmez.")
            o = o._replace(aci=aci % 360)
        for a, v in (("bas", bas), ("son", son)):
            if v is not None:
                if o.tur not in ("ok", "cizgi") or T.kapali(o):
                    raise Hata(f"{a} yalnız ok ve çizgi içindir.")
                if (u := self._uc(v)).id == getattr(getattr(o, "son" if a == "bas" else "bas"), "id", None):
                    raise Hata("Ok aynı şekilden çıkıp ona dönemez.")
                o = o._replace(**{a: T.Bag(u.id)})
        if baglanti is not None:
            adres = T.adres_yazilan(baglanti)
            if adres.startswith("oge:"):
                self.no(adres[4:])
            elif baglanti and not adres.lower().startswith(("http://", "https://", "mailto:")):
                raise Hata("baglanti https adresi ya da oge:numara olmalı.")
            o = o._replace(adres=adres)
        self.b = T.degistir(self.b, [C.sigdir(o)])
        if x is not None or y is not None:
            idler = {o.id} | T.icindekiler(self.b, {o.id})
            k = T.kutusu(self.oge(str(o.id)))  # listedeki x, y dönmüş öğeyi saran kutunundur
            self.b = T._kaydir(self.b, [(self._acik(idler), 0 if x is None else x - k[0], 0 if y is None else y - k[1])])

    def tasi(self, nolar, dx, dy):
        idler = self.kume(nolar)
        self.b = T._kaydir(self.b, [(self._acik(idler | T.icindekiler(self.b, idler)), dx, dy)])

    def sil(self, nolar):
        self.b = T.sil(self.b, self._acik({self.no(x) for x in nolar}))

    def sirala(self, nolar, yer):
        self.b = T.sirala(self.b, self.kume(nolar), 2 if yer == "on" else -2)

    def _parcalar(self, idler, en_az):
        P = T.birimler(self.b, idler)
        if len(P) < en_az:
            raise Hata(f"En az {en_az} ayrı şekil gerekir; bağlı oklar sayılmaz, bir grup ve bir çerçeve içindekilerle tek sayılır.")
        for n, _ in P:
            self._acik(n)
        return P

    def hizala(self, nolar, kenar):
        idler = self.kume(nolar)
        self._parcalar(idler, 2)
        self.b = T.hizala(self.b, idler, *KENARLAR[kenar])

    def dagit(self, nolar, yon):
        idler = self.kume(nolar)
        self._parcalar(idler, 3)
        self.b = T.dagit(self.b, idler, 0 if yon == "yatay" else 1)

    def grupla(self, nolar, coz=False):
        idler = self.kume(nolar)
        if not coz and len(idler) < 2:
            raise Hata("Gruplamak için en az 2 öğe gerekir.")
        self.b = T.grupla(self.b, idler, coz)

    def zemin(self, renk):
        self.b = T.zemin_yaz(self.b, _renk(renk))

    # --- dizme ---

    def diz(self, bicim, nolar=None, sutun=None, yon="asagi", aralik=None):
        if nolar:
            idler = self.kume(nolar)
        else:  # serbest çizgiler ve kalem izleri nereye aitse orada kalsın
            idler = T.grubuyla(self.b, {o.id for o in self.b.ogeler if not T.cizgi_mi(o) and not o.kilitli})
            idler = {i for n, _ in T.birimler(self.b, idler) if not any(o.kilitli for o in self.b.ogeler if o.id in n) for i in n}
        P = sorted(self._parcalar(idler, 2), key=lambda p: (round(p[1][1] / 60), p[1][0]))
        if len(P) > EN_COK_DIZ:
            raise Hata(f"Bir kerede en çok {EN_COK_DIZ} öğe dizilir; nolar ile böl.")
        x0, y0 = min(k[0] for _, k in P), min(k[1] for _, k in P)
        yerler, dallar = (self._izgara(P, sutun, 40 if aralik is None else aralik), ()) if bicim == "izgara" else self._akis(P, yon, 90 if aralik is None else aralik)
        self.b = T._kaydir(self.b, [(n, x0 + x - k[0], y0 + y - k[1]) for (n, k), (x, y) in zip(P, yerler)])
        L = []
        for no, cikis, giris in dallar:
            o = self.oge(str(no))
            A, B = (T.tutunmalar(self.oge(str(x.id))) for x in (o.bas, o.son))  # üst, sağ, alt, sol
            if A and B and not o.kilitli:
                L.append(o._replace(bas=A[cikis], son=B[giris]))
        self.b = T.degistir(self.b, L)

    def _izgara(self, P, sutun, ara):
        n = sutun or math.ceil(math.sqrt(len(P)))
        enler = [max(k[2] - k[0] for _, k in P[i::n]) for i in range(min(n, len(P)))]
        L, y = [], 0
        for i in range(0, len(P), n):
            L += [(sum(enler[:j]) + j * ara, y) for j in range(len(P[i:i + n]))]
            y += max(k[3] - k[1] for _, k in P[i:i + n]) + ara
        return L

    def _akis(self, P, yon, ara):
        """Okların yönünde basamaklar: her parça, kendisine ok gelen parçaların bir sonrasına konur. (yerler, dallanan dik okların kenarları) döner."""
        kimin = {i: s for s, (n, _) in enumerate(P) for i in n}
        oklar = [o for o in self.b.ogeler if o.bas and o.son and o.bas.id in kimin and o.son.id in kimin and kimin[o.bas.id] != kimin[o.son.id]]
        if not oklar:
            raise Hata("Bu öğeleri bağlayan ok yok; önce ok ekle ya da bicim izgara kullan.")
        # Yol artık düz: ara noktalar ve eski yerlere göre seçilmiş kenarlar kalmasın
        self.b = T.degistir(self.b, [(o if o.dik else T.noktali(o, [T.mutlak(o)[0], T.mutlak(o)[-1]]))._replace(dirsek=0.0, bas=T.Bag(o.bas.id), son=T.Bag(o.son.id)) for o in oklar if not o.kilitli])
        once, sonra = [set() for _ in P], [set() for _ in P]
        for o in oklar:
            a, s = kimin[o.bas.id], kimin[o.son.id]
            once[s].add(a)
            sonra[a].add(s)
        kat, kalan = {}, [i for i in range(len(P)) if once[i] or sonra[i]]
        while kalan:  # döngü varsa en erken ulaşılan yerinden açılır
            i = min(kalan, key=lambda i: (len(once[i] - kat.keys()) > 0, not once[i] & kat.keys(), i))
            kat[i] = max((kat[a] + 1 for a in once[i] if a in kat), default=0)
            kalan.remove(i)
        tekler = [i for i in range(len(P)) if i not in kat]
        K = [[i for i in kat if kat[i] == n] for n in range(max(kat.values()) + 1)]
        for L in K:
            L.sort()
        for tur in range(6):  # komşularının ortasına göre sıralamak okların kesişmesini azaltır
            sira = {i: (j + 0.5) / len(L) for L in K for j, i in enumerate(L)}
            for L in K if tur % 2 == 0 else K[::-1]:
                komsu = once if tur % 2 == 0 else sonra
                L.sort(key=lambda i: sum(sira[a] for a in komsu[i]) / len(komsu[i]) if komsu[i] else sira[i])
                sira |= {i: (j + 0.5) / len(L) for j, i in enumerate(L)}
        boy = 1 if yon == "asagi" else 0  # ilerlenen eksen
        olcu = lambda i, e: P[i][1][e + 2] - P[i][1][e]
        for o in oklar:  # okun yazısı araya sığsın
            if y := C.yazi_yeri(o):
                ara = max(ara, (y[1].height() if boy else y[1].width()) + 60)
        ileriye = [(o, kimin[o.bas.id], kimin[o.son.id]) for o in oklar if o.dik and kat[kimin[o.bas.id]] < kat[kimin[o.son.id]]]
        yan = max(40, ara * 0.6)
        for i in range(len(P)):  # kararın iki kolu yanlarından çıkıp aşağı insin: yazıları üst üste binmez
            C2 = {c for _, a, c in ileriye if a == i}
            if len(C2) == 2:
                yan = max(yan, olcu(i, 1 - boy) + 80 - min(olcu(c, 1 - boy) for c in C2))
        enler = [sum(olcu(i, 1 - boy) for i in L) + yan * (len(L) - 1) for L in K]
        yer, ileri = {}, 0
        for L, en in zip(K, enler):
            kalin, s = max(olcu(i, boy) for i in L), (max(enler) - en) / 2
            for i in L:
                yer[i] = s, ileri + (kalin - olcu(i, boy)) / 2
                s += olcu(i, 1 - boy) + yan
            ileri += kalin + ara
        s = 0
        for i in tekler:  # hiçbir oka bağlı olmayanlar sona, tek sıra
            yer[i] = s, ileri
            s += olcu(i, 1 - boy) + yan
        dallar = []
        for o, a, c in ileriye:
            if len({y for _, x, y in ileriye if x == a}) > 1:
                fark = yer[c][0] + olcu(c, 1 - boy) / 2 - yer[a][0] - olcu(a, 1 - boy) / 2
                duz, geri, ileri_ = (2, 3, 1) if boy else (1, 0, 2)
                dallar.append((o.id, duz if abs(fark) <= olcu(a, 1 - boy) / 2 else geri if fark < 0 else ileri_, 0 if boy else 3))
        return [yer[i] if boy else yer[i][::-1] for i in range(len(P))], dallar


def uygula(b, islemler):
    """İşlemleri sırayla uygular; biri hatalıysa tahta değişmez. (yeni belge, numara -> geçici ad) döner."""
    s = Is(b)
    for i, d in enumerate(islemler):
        ad = d["is"]
        try:
            getattr(s, "not_" if ad == "not" else ad)(**{k: v for k, v in d.items() if k != "is"})
        except Hata as e:
            raise Hata(f"{i + 1}. işlem ({ad}): {e} Hiçbir değişiklik yapılmadı.") from None
        if len(s.b.ogeler) > T.EN_COK_OGE:
            raise Hata("Tahta bu kadar öğeyi almaz. Hiçbir değişiklik yapılmadı.")
    if any(max(map(abs, T.kutusu(o))) > T.SINIR for o in s.b.ogeler):
        raise Hata("Öğeler tahtanın sınırının dışına çıkıyor. Hiçbir değişiklik yapılmadı.")
    return s.b, {no: ad for ad, no in s.adlar.items()}
