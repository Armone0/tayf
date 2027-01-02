# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Android uygulamasının masaüstüyle ortak bilgisini yazar: ayarların adları ve aralıkları, hazır ayarlar, temalar, simgeler, İngilizce.

Çalıştır: python testler/mobil_yap.py                  android/ içindeki üretilen dosyaları yeniler
          python testler/mobil_yap.py ornek <klasör>   islem.isle()'nin örnek çıktılarını yazar; Kotlin testi onlarla karşılaştırır
"""
import ast
import json
import math
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tayf"))
import arkaplan  # noqa: E402
import islem  # noqa: E402
import moduller  # noqa: E402
import tahta  # noqa: E402
import tahtasekil  # noqa: E402

UYGULAMA = KOK / "android" / "uygulama" / "src" / "main"
KODLAR = UYGULAMA / "kotlin"
SIMGELER = ("geri", "ileri", "kirp", "oncesi", "diger", "sola", "saga", "cevir", "yeni", "ayarlar",
            "parlaklik", "filtre", "damlalik", "kapali", "acik", "aktar", "egri", "palet", "ogeler", "faderler", "gecis", "maske", "kamera", "sil", "otomatik", "firca", "silgi", "dogrusal", "elips", "ters", "goz", "leke", "objektif", "yildiz",
            "tahta", "imlec", "kalem", "sekil", "kutu", "daire", "baklava", "ok", "cizgi", "yazi", "not", "resim", "kement", "sigdir", "kopyala", "yukari", "asagi", "grup", "kilit", "klasor", "tik", "ok_sag", "gonder", "katmanlar", "kesistir", "histogram", "sifirla", "yapistir", "eksi",
            "vurgu", "degnek", "sablon", "igne", "baglanti", "makas", "olcu", "noktalar", "cerceve", "sunum", "ara", "harita", "carpi", "belge", "en_on", "en_arka", "ayna_x", "ayna_y", "hiza_sol", "hiza_orta", "hiza_sag", "hiza_ust", "hiza_dikey", "hiza_alt", "dagit_x", "dagit_y",
             "hedef", "gecmis", "minyatur", "lut", "izgara", "kisi", "gokyuzu", "manzara", "tasarim", "cikartma", "pikseller", "metin_duzenle", "video", "nota", "ay", "yazici")
MOBIL_YOL = {"cikartma": "M17 11V5.500A2.500 2.500 0 0 0 14.500 3h-9A2.500 2.500 0 0 0 3 5.500v9A2.500 2.500 0 0 0 5.500 17H11z M17 11h-3.500a2.500 2.500 0 0 0-2.500 2.500V17 M7 7.500h0.010 M12 7.500h0.010 M7 10.500c1 1.500 3 1.800 4.500 0.800",
             "sunum": "M2.500 4h15v10h-15z M8.500 6.500l4 2.500-4 2.500z M7 17h6", "harita": "M3 4h14v12H3z M9.500 9.500h5v4h-5z", "carpi": "M5 5l10 10 M15 5L5 15",
             "olcu": "M3 7h14v6H3z M6 7v2.500 M9 7v3.500 M12 7v2.500 M15 7v2.500", "en_on": "M5 3.500h10 M10 17V7 M6 11l4-4 4 4", "en_arka": "M5 16.500h10 M10 3v10 M6 9l4 4 4-4",
             "noktalar": "M5 5h0.010 M10 5h0.010 M15 5h0.010 M5 10h0.010 M10 10h0.010 M15 10h0.010 M5 15h0.010 M10 15h0.010 M15 15h0.010", "histogram": "M3 17h14 M4.500 14v-3 M7.500 14v-7 M10.500 14V4 M13.500 14V8.500 M16 14v-2", "sifirla": "M4 10a6 6 0 1 0 2-4.500 M6.500 2.500L5.500 6l3.500 1", "eksi": "M4 10h12",
             "hedef": "M10 1.500v4.500 M7.800 3.700L10 1.500l2.200 2.200 M10 18.500v-4.500 M7.800 16.300L10 18.500l2.200-2.200 M10 7.500a2.500 2.500 0 1 0 0 5a2.500 2.500 0 1 0 0-5z",
             "izgara": "M3 3h6.500v8H3z M12 3h5v5h-5z M12 10.500h5V17h-5z M3 13.500h6.500V17H3z",
             "gecmis": "M3.500 10a6.500 6.500 0 1 0 2.200-4.900 M3.500 3v3.500H7 M10 6.500V10l2.500 2", "minyatur": "M3 4h14 M3 16h14 M4.500 12V8.500h11V12z M7 12v1.500 M13 12v1.500",
             "lut": "M10 2.500l6.500 3.700v7.600L10 17.500l-6.500-3.700V6.200z M3.500 6.200L10 10l6.500-3.800 M10 10v7.500",
             "yapistir": "M7 4H5v13h10V4h-2 M7 2.500h6v3H7z M7.500 9.500h5 M7.500 12.500h5", "kamera": "M2.500 6h3.500l1.500-2.500h5L14 6h3.500v10.500h-15z M10 8a3 3 0 1 0 0 6a3 3 0 1 0 0-6z", "yildiz": "M10 2.500l2.300 4.900 5.200 0.700-3.800 3.700 0.900 5.300-4.600-2.600-4.600 2.600 0.900-5.300-3.800-3.700 5.200-0.700z", "objektif": "M10 2.500a7.500 7.500 0 1 0 0 15a7.500 7.500 0 1 0 0-15z M10 6.500a3.500 3.500 0 1 0 0 7a3.500 3.500 0 1 0 0-7z"}  # masaüstünde olmayan


def _sabit(dosya, ad):
    """Modülü yüklemeden (PyQt5 istemesin) içindeki sabit."""
    for n in ast.parse((KOK / "tayf" / dosya).read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == ad for t in n.targets):
            return ast.literal_eval(n.value)
    raise KeyError(ad)


def katalog():
    detay = islem.DETAY
    gruplar = {"isik": islem.ISIK, "renk": islem.RENK, "detay": detay, **{f"hsl_{t}": islem.HSL[t] for t in "tdp"}, "renklendirme": islem.RENKLENDIRME,
               "objektif": islem.OBJEKTIF + islem.SACAK, "kalibrasyon": islem.KALIBRASYON, "diger": islem.LUT}
    assert {k[0] for g in gruplar.values() for k in g} == {k[0] for k in islem.KAYDIRICILAR}, "islem.py'de yeni bir kaydırıcı grubu var, telefona da ekle"
    return {"gruplar": gruplar, "renkler": islem.RENKLER, "bolgeler": islem.BOLGELER, "bagli": islem.BAGLI, "nokta": islem.NOKTA_RENK, "maske": islem.MASKE_AYAR, "maske_renk": islem.MASKE_RENK, "kopya": islem.KOPYA, "yerel": islem.YEREL,
            "hazir": list(islem.HAZIR.items())}


def temalar():
    sonuc = []
    for anahtar, t in _sabit("tema.py", "TEMALAR").items():
        vurgu = t.get("amber") or _sabit("tema.py", "VURGULAR")["amber"]["koyu" if t["koyu"] else "acik"]
        renkler = {ad: d for ad, d in t.items() if ad.isupper() and isinstance(d, str)}
        renkler.update(zip(("VURGU", "VURGU_UZERI", "VURGU_BASILI", "VURGU_YAZI"), vurgu))
        renkler.update(zip(("DAL", "DAL2", "DAL3", "DAL4"), t["DAL"]))  # ana menüde ışığın kolları, soldan sağa
        sonuc.append({"id": anahtar, "ad": t["ad"], "koyu": t["koyu"], "renkler": renkler})
    return sonuc


def sekiller():
    """Akana'nın hazır şekilleri ve tahtaları; her biri tahta dosyası biçiminde."""
    def belge(L):
        if len({o.id for o in L}) < len(L):
            L = [o._replace(id=i) for i, o in enumerate(L, 1)]
        # Windows ile Linux'un sinüsü son basamakta ayrılır; yuvarlanmazsa dosya iki yerde iki türlü çıkar
        return json.loads(tahta.yaz(tahta.Belge(tuple(L))), parse_float=lambda x: round(float(x), 6) + 0.0)
    return {"sekiller": [[bolum, [[ad, belge(L)] for ad, L in S]] for bolum, S in tahtasekil.SEKILLER], "tahtalar": [[ad, belge(kur())] for ad, _, kur in tahtasekil.TAHTALAR]}


def umay():
    """Telefondaki Umay'ın malzemesi; çizimleri Qt kurar, o yüzden yalnız gerekince yüklenir."""
    import mobil_umay
    return mobil_umay


def yazilar(d):
    """Telefonda görünen bütün Türkçe yazılar: katalogdaki adlar ve Kotlin kodundaki c("...")."""
    y = {k[1] for ad, g in d["gruplar"].items() if ad != "diger" for k in g} | {r[0] for r in d["renkler"]} | {n[1] for n in d["nokta"] + d["maske"]} | {k[0] for k in d["kopya"]} | {b[1] for b in d["bolgeler"]} | {h[0] for h in d["hazir"]}
    y |= {t["ad"] for t in d["temalar"]} | {m[i] for m in d["moduller"] for i in (1, 2)}
    for ad, b in [x for _, L in d["akana"]["sekiller"] for x in L] + d["akana"]["tahtalar"]:
        y |= {ad} | {o["metin"] for o in b["ogeler"] if o.get("metin")}
    y |= {b[0] for b in d["akana"]["sekiller"]} | umay().yazilar(d["umay"])
    y |= {*arkaplan.KISI_YERI, *arkaplan.MANZARA_YERI, "Gökyüzü", "Konu", "Derinlik"}  # bulunan maskelerin adı
    for f in sorted(KODLAR.rglob("*.kt")) + [KOK / "android" / "cekirdek" / "src" / "main" / "kotlin" / "tayf" / "cekirdek" / "Ayar.kt"]:
        kod = f.read_text(encoding="utf-8")
        y |= {json.loads(s) for s in re.findall(r'\bc\(("(?:[^"\\]|\\.)*")', kod)}
        if f.name == "Ayar.kt":  # gosterilmeyen() adları
            y |= {json.loads(s) for s in re.findall(r'(?:add\(| to )("(?:[^"\\]|\\.)*")', kod)}
        if f.parent.name == "umay":  # filtrelerin, karışımların, yazı stillerinin adları
            y |= {s for s in re.findall(r'"([^"]+)" to (?:BlendMode|"""|\{ k)', kod)}
    kod = (KOK / "android" / "cekirdek" / "src" / "main" / "kotlin" / "tayf" / "cekirdek" / "umay" / "Efekt.kt").read_text(encoding="utf-8")
    y |= {"Bulanık", *re.findall(r'"([^"]+)" to \d', kod)}
    return y


def ingilizce(d):
    masaustu = json.loads((KOK / "tayf" / "dil" / "en.json").read_text(encoding="utf-8"))
    mobil = json.loads((KOK / "android" / "en.json").read_text(encoding="utf-8"))
    y = sorted(yazilar(d))
    eksik = [s for s in y if s not in mobil and not masaustu.get(s)]
    if eksik:
        raise SystemExit("İngilizcesi eksik, android/en.json'a ekle:\n" + "\n".join(eksik))
    bos = [s for s in mobil if s not in y]
    if bos:
        raise SystemExit("android/en.json'da artık kullanılmayan yazı var:\n" + "\n".join(bos))
    return {s: mobil.get(s) or masaustu[s] for s in y}


def simge(yol):
    return ('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="20" android:viewportHeight="20">\n'
            f'    <path android:pathData="{yol}" android:strokeColor="#fff" android:strokeWidth="1.5" android:strokeLineCap="round" android:strokeLineJoin="round" />\n</vector>\n')


def uret():
    """{dosya: içerik}"""
    d = katalog()
    d["temalar"] = temalar()
    d["moduller"] = [[m[0], m[2], m[3]] for m in moduller.MODULLER if m[0] in ("Ayzıt", "Umay", "Akana", "Bitig")]  # telefondaki modüller, masaüstündeki sırayla
    d["akana"] = sekiller()
    d["umay"] = umay().uret()
    d["en"] = ingilizce(d)
    yollar = _sabit("tema.py", "YOLLAR")
    akana, tasarim = d.pop("akana"), d.pop("umay")
    sonuc = {UYGULAMA / "assets" / "umay.json": json.dumps(tasarim, ensure_ascii=False, separators=(",", ":")) + "\n",
             UYGULAMA / "assets" / "akana.json": json.dumps(akana, ensure_ascii=False, separators=(",", ":")) + "\n", UYGULAMA / "assets" / "tayf.json": json.dumps(d, ensure_ascii=False, indent=1) + "\n"}
    for ad in SIMGELER:
        sonuc[UYGULAMA / "res" / "drawable" / f"s_{ad}.xml"] = simge(MOBIL_YOL.get(ad) or yollar[ad])
    return sonuc


# ---------- örnek çıktılar ----------

def ornek_resim():
    import numpy as np
    y, x = np.mgrid[:80, :120]
    return (np.clip(1.5 - np.hypot(x - 50, y - 40) / 25, 0, 1) * 255).astype(np.uint8)


def ornekler():
    """(ad, uzun kenar, ayar, bölge)"""
    for ad, h in islem.HAZIR.items():
        yield ad, 1200, {k: v for k, v in h.items() if k != "gren"}, None  # taneciklerin yeri telefonda başka
    yield "isik", 1200, {"pozlama": 0.7, "kontrast": -30, "parlak": -70, "golge": 60, "beyaz": 30, "siyah": -40}, None
    yield "renk", 1200, {"sicaklik": 35, "ton": -40, "canlilik": 50, "doygunluk": -20}, None
    yield "egri", 400, {"egri": {"rgb": [[0, 0.05], [0.3, 0.2], [0.7, 0.85], [1, 1]], "b": [[0, 0.1], [1, 0.9]]}}, None
    yield "hsl", 1200, {"hsl_t1": 40, "hsl_t3": -60, "hsl_d5": 50, "hsl_d2": -70, "hsl_p5": -60, "hsl_p7": 30}, None
    yield "renklendirme", 400, {"rb_orta_t": 300, "rb_orta_d": 40, "rb_genel_p": 20, "rb_golge_p": -40, "rb_genel_t": 90, "rb_genel_d": 15, "rb_denge": 50}, None
    yield "detay", 1200, {"doku": 60, "netlik": -40, "sis": 40, "keskinlik": 60, "kes_yari": 30}, None
    yield "keskin_kenar", 1200, {"keskinlik": 80, "kes_maske": 60, "sis": -50}, None
    yield "gren_azalt", 1200, {"gren_azalt": 70, "renk_gren": 40}, None
    yield "cilt_parilti", 1200, {"cilt": 80, "parilti": 60, "vinyet": 50, "vinyet_gen": 40}, None
    yield "buyuk_bolge", 3000, {"golge": 50, "netlik": 40, "doku": 30, "vinyet": -60}, (1000, 600, 1700, 1100)
    yield "kirp", 1200, {"kirp": {"don": 1, "yatay": True, "dikey": False, "aci": 0.0, "dikey_p": 0.0, "yatay_p": 0.0, "kutu": [0.1, 0.2, 0.83, 0.9]}}, None
    yield "objektif", 1200, {"bozulma": 60, "sac_k": 80, "sac_m": -50, "pozlama": 0.2}, None
    yield "sacak", 1200, {"sacak_mor": 100, "sacak_yesil": 80}, None
    yield "kalibrasyon", 1200, {"kal_golge": 60, "kal_t0": 40, "kal_d1": -50, "kal_t2": -70, "kal_d2": 60}, None
    yield "tek_renk", 1200, {"golge": 20, "renkler": [{"renk": [0.85, 0.75, 0.42], "ton": 120, "doygunluk": 30, "parlaklik": -40, "yayilim": 35},
                                                      {"renk": [0.6, 0.35, 0.15], "ton": -40, "doygunluk": -60, "parlaklik": 50, "yayilim": 20}]}, None
    def maske(tur, ayar=None, **ek):
        return {**islem.yeni_maske(tur), "ayar": ayar or {}, **ek}
    vurus = {"n": [[0.3, 0.3], [0.5, 0.35], [0.6, 0.2]], "r": 0.06, "y": 0.5, "sil": False}
    yield "maske_degrade", 1200, {"maskeler": [maske("dogrusal", {"pozlama": -1.5, "sicaklik": 40, "golge": 50}), maske("dairesel", {"pozlama": 1, "kontrast": 40, "beyaz": 30, "siyah": -30, "netlik": 50}, guc=0.7)]}, None
    yield "maske_firca", 1200, {"kirp": {"don": 0, "yatay": True, "dikey": False, "aci": 5.0, "dikey_p": 10.0, "yatay_p": 0.0, "kutu": [0, 0, 1, 1]}, "maskeler": [
        maske("firca", {"doygunluk": -80, "ton_kay": 60, "doku": 50, "keskinlik": -60}, vuruslar=[vurus, {"n": [[0.45, 0.33]], "r": 0.03, "y": 0.2, "sil": True}])]}, None
    yield "maske_grup", 1200, {"maskeler": [maske("parlaklik", {"pozlama": -1, "rb_golge_t": 200, "rb_golge_d": 80, "parlak": -40}, alt=0.5, ust=0.9), maske("dairesel", birles="cikar"),
                                            maske("renk", birles="ekle", renk=[0.6, 0.35, 0.15], tolerans=0.3), maske("dogrusal", birles="kesis", ters=True)], "golge": 30}, None
    yield "maske_egri", 1200, {"maskeler": [maske("dairesel", ters=True, egri={"rgb": [[0, 0], [0.5, 0.3], [1, 1]], "b": [[0, 0.1], [1, 1]]}), maske("dogrusal", {"gren_azalt": 80, "canlilik": 60, "sis": 30, "ton": 30})]}, None
    yield "maske_bulanik", 1200, {"maskeler": [maske("dairesel", {"bulanik": 80}, ters=True)]}, None
    yield "maske_resim", 1200, {"maskeler": [maske("resim", {"pozlama": 1}, **{k: v for k, v in islem.resim_maskesi("Deneme", ornek_resim()).items() if k in ("ad", "png")})]}, None
    yield "leke", 1200, {"lekeler": [{"n": [[0.25, 0.35]], "r": 0.02, "k": [0.05, 0.1]}, {"n": [[0.7, 0.4], [0.75, 0.42]], "r": 0.012, "k": [-0.06, 0.0]}]}, None
    yield "lut", 1200, {"lut": "ornek.cube", "lut_guc": 70, "pozlama": 0.4, "vinyet": -20}, None
    yield "egik", 1200, {"kirp": {"don": 3, "yatay": False, "dikey": True, "aci": 7.3, "dikey_p": 25.0, "yatay_p": -10.0, "kutu": [0.2, 0.1, 0.9, 0.8]}, "pozlama": 0.3}, None


def tahta_ornekleri():
    """Akana: rastgele kurulan tahtalar, üstlerinde yapılan işler ve çıkan belge ile çizim. Kotlin'deki karşılığı aynısını vermeli."""
    import random
    import tahta as T
    r = random.Random(7)

    def belge(n, dik):
        L = []
        for i in range(1, n + 1):
            tur = r.choice(("kutu", "baklava", "elips", "kalem", "yazi", "cizgi", "cerceve"))
            o = T.Oge(i, tur, x=r.uniform(-600, 600), y=r.uniform(-600, 600), w=r.uniform(20, 260), h=r.uniform(20, 200), cizgi=r.choice(T.KOYULAR), dolgu=r.choice(("", *T.DOLGULAR)),
                      doku=r.choice(T.DOKULAR), kalinlik=r.choice((1.0, 2.0, 4.0)), stil=r.choice(T.STILLER), puruz=r.choice((0, 1, 2)), yuvarlak=r.random() < 0.6, tohum=r.randrange(1, 2 ** 31),
                      aci=0.0 if tur == "cerceve" else r.choice((0.0, 0.0, 30.0, 215.5)), metin=r.choice(("", "Çay\nkahve")), grup=r.choice((0, 0, 1, 2)), kagit=tur == "kutu" and r.random() < 0.3)
            if tur in T.CIZGILER:
                N = [(r.uniform(-400, 400), r.uniform(-400, 400)) for _ in range(r.choice((2, 3, 5, 9)) if tur == "cizgi" else 25)]
                o = T.noktali(o._replace(aci=0.0, grup=0, metin=""), N + N[:1] * (tur == "cizgi" and len(N) > 3))
            L.append(o)
        b = T.Belge(tuple(L))
        for i in range(n + 1, 2 * n + 1):  # şekillere bağlı oklar
            p, q = [(r.uniform(-600, 600), r.uniform(-600, 600)) for _ in range(2)]
            s = [o for o in L if not T.cizgi_mi(o) and o.tur != "cerceve"]
            if len(s) > 1:
                p, q = (T.dondur((o.x + o.w * r.uniform(0, 1), o.y + o.h * r.uniform(0, 1)), T.orta(o), o.aci) for o in r.sample(s, 2))
            bas = T.bag_bul(b, p, 14)
            d = dik and r.random() < 0.8
            o = T.Oge(i, "ok", tohum=i, puruz=r.choice((0, 1)), yuvarlak=r.random() < 0.7, uc_bas=r.choice(T.UCLAR), uc_son=r.choice(T.UCLAR), dik=d, dirsek=r.choice((0.0, 0.0, 15.0)) if d else 0.0,
                      bas=bas, son=T.bag_bul(b, q, 14, (bas.id,) if bas else ()))
            b = b._replace(ogeler=(*b.ogeler, T.noktali(o, [p, q] if d or r.random() < 0.7 else [p, (r.uniform(-600, 600), r.uniform(-600, 600)), q])))
        return T.oku(T.yaz(T.oturt(b)))  # dosyadan açılmış gibi
    sonuc = []
    for no in range(40):
        b = belge(r.choice((3, 5, 8)), no % 2)
        adim = [["", json.loads(T.yaz(b))]]
        for _ in range(4):
            no_lar = r.sample([o.id for o in b.ogeler], min(r.choice((2, 2, 4)), len(b.ogeler)))
            S = [o for o in b.ogeler if o.id in no_lar]
            x, y, k = r.uniform(-200, 200), r.uniform(-200, 200), r.uniform(0.4, 2)
            is_ = r.choice(("tasi", "sil", "ekle", "sirala", "grupla", "boyla", "olcekle", "cevrele", "zemin", "hizala", "dagit", "cevir", "boyutla"))
            yon, sx, sy, oran = r.choice((-2, -1, 1, 2)), *r.choice(((-1, -1), (1, 0), (0, 1), (1, 1))), r.random() < 0.5
            idler = T.grubuyla(b, no_lar)
            idler |= T.icindekiler(b, idler)
            if is_ == "tasi":
                b = T.tasi(b, idler, x, y)
            elif is_ == "sil":
                b = T.sil(b, no_lar)
            elif is_ == "ekle":
                b, _ = T.ekle(b, S, x, y)
            elif is_ == "sirala":
                b = T.sirala(b, no_lar, yon)
            elif is_ == "grupla":
                b = T.grupla(b, no_lar)
            elif is_ == "hizala":
                b = T.hizala(b, no_lar, oran, sx / 2 + 0.5)
            elif is_ == "dagit":
                b = T.dagit(b, no_lar, oran)
            elif is_ == "cevir":
                b = T.cevir(b, no_lar, oran)
            elif is_ == "zemin":
                b = T.zemin_yaz(b, r.choice(("#22252b", "#ffffff")))
            else:
                f = {"boyla": lambda o: T.boyla(o, sx, sy, (x, y), oran), "olcekle": lambda o: T.olcekle(o, k, (x, y)), "cevrele": lambda o: T.cevrele(o, (x, y), k * 50), "boyutla": lambda o: T.boyutla(o, k * 90, k * 70)}[is_]
                b = T.degistir(b, [f(o) for o in S])
            p = r.uniform(-600, 600), r.uniform(-600, 600)
            bulunan, bag = T.bul(b, p, 8), T.bag_bul(b, p, 14)
            o = r.choice(b.ogeler)
            kutu, kutular = T.kutusu(o), [T.kutusu(q) for q in b.ogeler if q.id != o.id]
            uclar = r.choice((((0, 0.5, 1), (0, 0.5, 1)), ((0,), ()), ((1,), (1,))))
            kement = [(p[0] + 350 * math.cos(i / 3), p[1] + 300 * math.sin(i / 3)) for i in range(19)]
            adim.append([is_, json.loads(T.yaz(b)), {"idler": no_lar, "x": x, "y": y, "k": k, "yon": yon, "sx": sx, "sy": sy, "oran": oran, "zemin": b.zemin,
                                                     "p": p, "bul": bulunan.id if bulunan else -1, "bag": bag, "kement": kement, "yasla": [kutu, kutular, 30, uclar, T.yasla(kutu, kutular, 30, *uclar)], "ara": T.ara(b, "ÇAY"), "cevrilen": [o.id for o in T.cevrilenler(b, kement)]}])
            if len(b.ogeler) < 4:
                break
        cizim = [[[v.renk, v.kalinlik, list(v.kesik), "".join(k[0] for k in v.yol), [round(x, 4) for k in v.yol for x in k[1:]]] for v in T.cizim(o)] for o in b.ogeler]
        sonuc.append({"adim": adim, "cizim": cizim})
    return sonuc


def sekil_ornekleri():
    """Akana: elle çizilmişe benzeyen izler ve tanınan şekil; resim kırpma."""
    import random
    import tahta as T
    import tahtatani
    r = random.Random(3)
    daire = [(math.cos(i / 40 * math.tau), math.sin(i / 40 * math.tau)) for i in range(41)]
    SEKIL = {"cizgi": [(-1, -0.3), (1, 0.3)], "duz": [(-1, 0), (1, 0.02)], "kutu": [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)], "baklava": [(0, -1), (1, 0), (0, 1), (-1, 0), (0, -1)],
             "ucgen": [(0, -1), (1, 1), (-1, 1), (0, -1)], "elips": daire, "ok": [(-1, 0), (1, 0), (0.7, -0.25), (1, 0), (0.7, 0.25)], "harf": [(-1, -1), (-0.5, 1), (0, -1), (0.5, 1), (1, -1)],
             "yay": daire[:22], "uc": [(0.6, -0.3), (1, 0), (0.6, 0.3)]}
    izler = []
    for no in range(120):
        ad, sx, sy, g, aci = r.choice(list(SEKIL)), r.uniform(20, 200), r.uniform(20, 200), r.uniform(0, 4), r.choice((0, 0, 5, 20))
        K, L = [T.dondur((x * sx, y * sy), (0, 0), aci) for x, y in SEKIL[ad]], []
        for a, c in zip(K, K[1:]):
            n = max(2, int(math.dist(a, c) / 8))
            L += [(a[0] + (c[0] - a[0]) * i / n + r.uniform(-g, g), a[1] + (c[1] - a[1]) * i / n + r.uniform(-g, g)) for i in range(n)]
        iz = T.noktali(T.Oge(2, "kalem", tohum=5), [*L, K[-1]])
        govde = T.noktali(T.Oge(1, "cizgi", tohum=4), [(-3 * sx, 0), (sx, 0)])
        b = T.oku(T.yaz(T.Belge((govde, iz) if ad == "uc" or r.random() < 0.3 else (iz,))))
        c = tahtatani.cevir(b, 2)
        izler.append([json.loads(T.yaz(b)), c and json.loads(T.yaz(c))])
    kirpma = []
    for no in range(30):
        o = T.Oge(1, "resim", r.uniform(-50, 50), r.uniform(-50, 50), 200, 120, aci=r.choice((0, 30, 200)), resim=b"x")
        sx, sy, p, q = r.choice((-1, 0, 1)), r.choice((-1, 1)), (r.uniform(-60, 160), r.uniform(-60, 120)), (r.uniform(-60, 60), r.uniform(-60, 60))
        a = T.kirp(o, sx, sy, p)
        c = T.kirpik_kaydir(a, *q)
        kirpma.append([o.x, o.y, o.aci, sx, sy, p, q] + [[x.x, x.y, x.w, x.h, *(x.kirp or (0, 0, 1, 1))] for x in (a, c, T.kirp(c, -sx, -sy, q), T.kirpmasiz(c))])
    hazir = []
    for no, (_, L) in enumerate(x for _, S in tahtasekil.SEKILLER for x in S):
        stil = {**{k: T.Oge._field_defaults[k] for k in ("stil", "puruz", "opaklik")}, "cizgi": T.KOYULAR[2], "kalinlik": 4.0, "dolgu": T.DOLGULAR[1], "doku": "capraz", "tip": "duz"}
        zemin = ("#ffffff", "#22252b")[no % 2]
        hazir.append([zemin, json.loads(T.yaz(T.Belge(tuple(tahtasekil.hazirla(L, stil, zemin)))))])
    kurulan = [json.loads(T.yaz(T.Belge(tuple(tahtasekil.tahta_kur(kur, "#22252b"))))) for _, _, kur in tahtasekil.TAHTALAR]
    return {"izler": izler, "kirpma": kirpma, "hazir": hazir, "tahtalar": kurulan, "excalidraw": excalidraw_ornekleri()}


def excalidraw_ornekleri():
    """Akana tahtaları .excalidraw olarak yazılıp geri okunur; bir de o programın kendi yazdığı gibi bir dosya."""
    import tahta as T
    O, B = T.Oge, T.Bag
    L = [O(1, "kutu", 0, 0, 200, 100, 30.0, dolgu="#ffd8a8", doku="duz", metin="Bir\niki", grup=2, adres="https://ornek.com"), O(2, "baklava", 300, 20, 90, 90, yuvarlak=False, metin="a", hiza="sol", dikey="ust", tip="duz"),
         T.noktali(O(3, "ok", bas=B(1, 0.5, 1.0, True), son=B(2, 0.4, 0.3), uc_son="ok", uc_bas="daire", metin="evet", stil="kesik"), [(100, 110), (200, 200), (320, 60)]),
         T.noktali(O(4, "ok", dik=True, uc_son="ucgen", son=B(8, 0.5, 0.5)), [(0, 300), (50, 300), (50, 360), (120, 360)]), T.noktali(O(5, "cizgi", metin="ad", grup=2, bas=B(1, 0.1, 0.1)), [(5, 5), (80, 40), (90, 90)]),
         T.noktali(O(6, "kalem", kalinlik=4.0, opaklik=0.4), [(0, 0), (5, 9), (12, 3)]), O(7, "yazi", 10, 400, 80, 36, metin="Yazı", sarma=80.0, hiza="sag", kilitli=True, adres="oge:1"),
         T.noktali(O(8, "cizgi", dolgu="#b2f2bb"), [(0, 0), (40, 0), (40, 40), (0, 0)]), O(9, "resim", 500, 0, 60, 40, resim=b"\xff\xd8abc", kirp=(0.1, 0.2, 0.9, 1.0)), O(10, "elips", 510, 200, 20, 20, puruz=3, kagit=False),
         T._cerceve(O(11, "cerceve", -20, -20, 480, 300), "İlk  çerçeve")]
    b = T.oku(T.yaz(T.Belge(tuple(L), "#faf6ec")))
    yazilan = T.excalidraw_yaz(b, lambda o: (1.5, 2.0, 30.0, 40.0, o.metin.upper()), lambda o: (600, 400)).decode()
    temel = {"x": 10, "y": 20, "width": 100, "height": 50, "angle": 0.5, "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "strokeWidth": 2, "roughness": 1, "opacity": 100, "seed": -7, "groupIds": [], "boundElements": None}
    el = json.dumps({"type": "excalidraw", "version": 2, "elements": [
        {**temel, "id": "a", "type": "rectangle", "roundness": {"type": 3}, "fillStyle": "solid", "link": "dosya:C:\\a.exe"}, {**temel, "id": "b", "type": "line", "points": [[0, 0], [50, -20], [90, 30]], "strokeStyle": "dotted"},
        {**temel, "id": "c", "type": "arrow", "points": [[0, 0], [100, 50]], "startBinding": {"elementId": "a", "fixedPoint": [0.2, 0.9]}, "endBinding": {"elementId": "yok"}, "endArrowhead": "crowfoot_one", "startArrowhead": None, "strokeWidth": 0},
        {**temel, "id": "d", "type": "text", "text": "iç", "originalText": "", "fontSize": 20, "fontFamily": 2, "containerId": "a", "verticalAlign": "bottom", "textAlign": "left"}, {**temel, "id": "s", "type": "ellipse", "isDeleted": True},
        {**temel, "id": "e", "type": "text", "text": "dış", "fontSize": 20, "fontFamily": 5, "containerId": None, "autoResize": False, "textAlign": "center"}, {**temel, "id": "f", "type": "embeddable"},
        {**temel, "id": "g", "type": "image", "fileId": "yok"}, {**temel, "id": "h", "type": "arrow", "points": [[0, 0]]}, {**temel, "id": "i", "type": "frame", "name": None, "opacity": None}, {**temel, "id": "j", "type": "freedraw", "points": [[0, 0], [9, 9]], "opacity": 0},
        {**temel, "id": "k", "type": "text", "text": "kalemin", "fontSize": 10, "containerId": "j"}], "appState": {"viewBackgroundColor": "#fff"}, "files": {}})
    okunan = [T.excalidraw_oku(x) for x in (yazilan, el)]
    return {"tahta": json.loads(T.yaz(b)), "yazilan": json.loads(yazilan), "okunan": [[x, json.loads(T.yaz(c)), n] for x, (c, n) in zip((yazilan, el), okunan)],
            "adres": [[x, T.adres_yazilan(x)] for x in ("ornek.com", " a@b.co ", "https://x.y/z?q=1", "javascript:alert(1)", "file:///a", "ornek.com:80/a b", "yok", "oge:5", "HTTP://A.B")]}


def ornek_yaz(klasor):
    import coklu
    import cv2
    import dosya
    import numpy as np
    klasor.mkdir(parents=True, exist_ok=True)
    foto = cv2.cvtColor(cv2.imdecode(np.fromfile(KOK / "tayf" / "ders_foto" / "kopek.jpg", np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)

    def boy(uzun):
        return cv2.resize(foto, (uzun, round(foto.shape[0] * uzun / foto.shape[1])) if foto.shape[1] >= foto.shape[0] else
                          (round(foto.shape[1] * uzun / foto.shape[0]), uzun), interpolation=cv2.INTER_AREA)
    islem.LUT_KLASOR = klasor
    (klasor / "ornek.cube").write_text("TITLE \"ornek\"\nLUT_3D_SIZE 5\n" + "".join(f"{(r / 4) ** 1.4:.5f} {0.1 + 0.8 * g / 4:.5f} {min(1, b / 4 + 0.1 * r / 4):.5f}\n" for b in range(5) for g in range(5) for r in range(5)), encoding="utf-8")
    liste = []
    for n, (ad, uzun, p, bolge) in enumerate(ornekler()):
        im = boy(uzun)
        im.tofile(klasor / f"kaynak{uzun}.rgb")
        c = islem.sekiz_bit(islem.isle(im, islem.temizle(p), bolge))
        c.tofile(klasor / f"{n}.rgb")
        liste.append({"ad": ad, "kaynak": f"kaynak{uzun}.rgb", "en": im.shape[1], "boy": im.shape[0], "ayar": p, "bolge": bolge,
                      "sonuc": f"{n}.rgb", "sen": c.shape[1], "sboy": c.shape[0]})
    im = boy(400)
    p = islem.varsayilan()
    donus = []
    for is_ in ("sag", "yatay", "sol", "sol", "dikey", "sag"):  # sırayla uygulanınca aynı kırpmaya varılmalı
        islem.dondur(p, 1 if is_ == "sag" else -1) if is_ in ("sag", "sol") else islem.cevir(p, is_)
        donus.append([is_, dict(p["kirp"], kutu=list(p["kirp"]["kutu"]))])
        if len(donus) == 1:
            p["kirp"]["kutu"], p["kirp"]["aci"], p["kirp"]["dikey_p"] = [0.1, 0.2, 0.7, 0.95], 5.0, 20.0
            donus[-1][1].update(kutu=[0.1, 0.2, 0.7, 0.95], aci=5.0, dikey_p=20.0)
    h = {**islem.varsayilan(), **islem.HAZIR["Sinematik"]}
    duz = []  # eğilmiş fotoğrafta bulunan düzeltme
    for n, aci in enumerate((0.0, 6.0, -4.0)):
        e = boy(1200)
        g, y = e.shape[1], e.shape[0]
        e = cv2.warpAffine(e, cv2.getRotationMatrix2D((g / 2, y / 2), aci, 1.25), (g, y), flags=cv2.INTER_CUBIC)
        e.tofile(klasor / f"egik{n}.rgb")
        duz.append({"dosya": f"egik{n}.rgb", "en": g, "boy": y, **{t: islem.duzelt(e, islem.varsayilan()["kirp"], t) for t in islem.DUZELT}})
    k = islem.yeni_kopya({**islem.varsayilan(), "pozlama": 1.0, "yildiz": 3})  # aynı adımlar telefonda da aynı düzenlemeye varmalı
    k = islem.yeni_kopya({**k, "pozlama": 2.0})
    k = islem.kopyaya_gec({**k, "golge": 30.0}, 0)
    obur = cv2.resize(cv2.cvtColor(cv2.imdecode(np.fromfile(sorted((KOK / "tayf" / "ders_foto").glob("*.jpg"))[0], np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB), (400, 300), interpolation=cv2.INTER_AREA)
    obur.tofile(klasor / "obur.rgb")
    q = islem.temizle({"pozlama": 0.5, "sicaklik": 20})
    noktalar = [(0.1, 0.1), (0.5, 0.35), (0.3, 0.5), (0.72, 0.2)]
    olcek = max(im.shape) / islem.TUVAL
    islem.toz_goster(im, olcek).tofile(klasor / "toz.rgb")
    dosya.keskinlestir(im, "ekran").tofile(klasor / "ekran.rgb")
    dosya.keskinlestir(im, "baski").tofile(klasor / "baski.rgb")
    mini = islem.minyatur(im.shape[1], im.shape[0], {"kirp": {**islem.varsayilan()["kirp"], "aci": 5.0, "kutu": [0.1, 0.2, 0.9, 0.8]}})
    kolajlar = []
    for oran, W, H, b in (([1.5, 0.75, 1.0], 3000, 3000, 30), ([1.5] * 5, 3000, 2000, 0), ([1.5, 0.67] * 6, 2400, 3000, 60)):
        oran = np.array(oran)
        y, d = coklu._diz(oran, W, H, b), coklu._diz(1 / oran, H, W, b)
        kolajlar.append([oran.tolist(), W, H, b, [[int(v) for v in k] for k in (y[1] if y[0] <= d[0] else [(y0, x0, y1, x1) for x0, y0, x1, y1 in d[1]])]])
    oneri = {"kirpma": [islem.kirpma_onerileri(im), islem.kirpma_onerileri(im, oran=1.0), islem.kirpma_onerileri(obur)],
             "aktar": islem.renk_aktar(im, islem.varsayilan()["kirp"], obur.astype(np.float32) / 255), "noktalar": noktalar,
             "pay": [{str(i): v for i, v in islem.renk_paylari(im, q, n).items()} for n in noktalar], "egri_yeri": [islem.egri_yeri(im, q, n) for n in noktalar],
             "minyatur": mini, "kolaj": kolajlar,
             "cerceve": [[w, h, c, k, *dosya._cerceve_boyut(w, h, {"cerceve": c, "kenar": k})] for w, h in ((3000, 2000), (900, 1600)) for c in ("yok", "kenar", "1:1", "4:5", "9:16") for k in (0, 5)]}
    # Modeller Java'da çalıştırılmaz: girdileri ve çıktıları da yazılır, telefonun önceki ve sonraki adımları sınanır
    bul, ac = [], arkaplan.oturum_ac

    class Kayit:
        def __init__(s, yol):
            s.o, s.get_inputs = ac(yol), ac(yol).get_inputs

        def run(s, _, g):
            y = s.o.run(None, g)
            n = len(bul[-1]["kos"])
            next(iter(g.values())).astype("<f4").tofile(klasor / f"bul{len(bul)}-{n}.girdi")
            y[0].astype("<f4").tofile(klasor / f"bul{len(bul)}-{n}.cikti")
            bul[-1]["kos"].append(f"bul{len(bul)}-{n}")
            return y
    arkaplan.oturum_ac = Kayit
    for ad, yer, f in (("gunbatimi.jpg", "Bütün kişi", arkaplan.kisi_maskesi), ("gunbatimi.jpg", "Dağ ve kaya", arkaplan.manzara_maskesi), ("kopek.jpg", "Su", arkaplan.manzara_maskesi)):
        g = islem.kucult(cv2.cvtColor(cv2.imdecode(np.fromfile(KOK / "tayf" / "ders_foto" / ad, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB), 700)
        bul.append({"yer": yer, "en": g.shape[1], "boy": g.shape[0], "kos": []})
        g.tofile(klasor / f"bul{len(bul)}.rgb")
        m = f(g, yer)
        bul[-1]["var"] = m is not None
        if m is not None:
            m.tofile(klasor / f"bul{len(bul)}.maske")
    arkaplan.oturum_ac = ac
    (klasor / "ornekler.json").write_text(json.dumps({
        "liste": liste, "bul": bul, "oneri": oneri, "otomatik": islem.otomatik_isik(im, islem.varsayilan()["kirp"]),
        "beyaz": [islem.otomatik_beyaz(im, islem.varsayilan()["kirp"]), islem.beyaz_ayari(im, (0.3, 0.3))], "donus": donus, "duzelt": duz, "kopya": [k, islem.kopya_sil(k, 0)],
        "yarim_sinematik": islem.hafiflet(h, 0.4)}, ensure_ascii=False), encoding="utf-8")
    (klasor / "sekil.json").write_text(json.dumps(sekil_ornekleri(), ensure_ascii=False), encoding="utf-8")
    (klasor / "tahta.json").write_text(json.dumps(tahta_ornekleri(), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["ornek"]:
        ornek_yaz(Path(sys.argv[2]))
    else:
        for yol, icerik in uret().items():
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text(icerik, encoding="utf-8", newline="\n")
