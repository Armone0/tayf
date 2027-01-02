# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Android uygulamasının masaüstüyle ortak bilgisini yazar: ayarların adları ve aralıkları, hazır ayarlar, temalar, simgeler, İngilizce.

Çalıştır: python testler/mobil_yap.py                  android/ içindeki üretilen dosyaları yeniler
          python testler/mobil_yap.py ornek <klasör>   islem.isle()'nin örnek çıktılarını yazar; Kotlin testi onlarla karşılaştırır
"""
import ast
import json
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tayf"))
import islem  # noqa: E402
import moduller  # noqa: E402

UYGULAMA = KOK / "android" / "uygulama" / "src" / "main"
KODLAR = UYGULAMA / "kotlin"
SIMGELER = ("geri", "ileri", "kirp", "oncesi", "diger", "sola", "saga", "cevir", "yeni", "ayarlar",
            "parlaklik", "filtre", "damlalik", "kapali", "acik", "aktar", "egri", "palet", "ogeler", "faderler", "gecis", "maske", "kamera", "sil", "otomatik")
MOBIL_YOL = {"kamera": "M2.500 6h3.500l1.500-2.500h5L14 6h3.500v10.500h-15z M10 8a3 3 0 1 0 0 6a3 3 0 1 0 0-6z"}  # masaüstünde olmayan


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
    return {"gruplar": gruplar, "renkler": islem.RENKLER, "bolgeler": islem.BOLGELER, "bagli": islem.BAGLI, "nokta": islem.NOKTA_RENK, "kopya": islem.KOPYA, "yerel": islem.YEREL,
            "hazir": list(islem.HAZIR.items())}


def temalar():
    sonuc = []
    for anahtar, t in _sabit("tema.py", "TEMALAR").items():
        vurgu = t.get("amber") or _sabit("tema.py", "VURGULAR")["amber"]["koyu" if t["koyu"] else "acik"]
        renkler = {ad: d for ad, d in t.items() if ad.isupper() and isinstance(d, str)}
        renkler.update(zip(("VURGU", "VURGU_UZERI", "VURGU_BASILI", "VURGU_YAZI"), vurgu))
        renkler["DAL"] = t["DAL"][0]  # ana menüde Görsel dalının rengi
        sonuc.append({"id": anahtar, "ad": t["ad"], "koyu": t["koyu"], "renkler": renkler})
    return sonuc


def yazilar(d):
    """Telefonda görünen bütün Türkçe yazılar: katalogdaki adlar ve Kotlin kodundaki c("...")."""
    y = {k[1] for ad, g in d["gruplar"].items() if ad != "diger" for k in g} | {r[0] for r in d["renkler"]} | {n[1] for n in d["nokta"]} | {k[0] for k in d["kopya"]} | {b[1] for b in d["bolgeler"]} | {h[0] for h in d["hazir"]}
    y |= {t["ad"] for t in d["temalar"]} | {m[i] for m in d["moduller"] for i in (1, 2)}
    for f in sorted(KODLAR.rglob("*.kt")) + [KOK / "android" / "cekirdek" / "src" / "main" / "kotlin" / "tayf" / "cekirdek" / "Ayar.kt"]:
        kod = f.read_text(encoding="utf-8")
        y |= {json.loads(s) for s in re.findall(r'\bc\(("(?:[^"\\]|\\.)*")', kod)}
        if f.name == "Ayar.kt":  # gosterilmeyen() adları
            y |= {json.loads(s) for s in re.findall(r'(?:add\(| to )("(?:[^"\\]|\\.)*")', kod)}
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
    d["moduller"] = [[m[0], m[2], m[3]] for m in moduller.MODULLER[:1]]  # telefondaki modüller, masaüstündeki sırayla
    d["en"] = ingilizce(d)
    yollar = _sabit("tema.py", "YOLLAR")
    sonuc = {UYGULAMA / "assets" / "tayf.json": json.dumps(d, ensure_ascii=False, indent=1) + "\n"}
    for ad in SIMGELER:
        sonuc[UYGULAMA / "res" / "drawable" / f"s_{ad}.xml"] = simge(MOBIL_YOL.get(ad) or yollar[ad])
    return sonuc


# ---------- örnek çıktılar ----------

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
    yield "egik", 1200, {"kirp": {"don": 3, "yatay": False, "dikey": True, "aci": 7.3, "dikey_p": 25.0, "yatay_p": -10.0, "kutu": [0.2, 0.1, 0.9, 0.8]}, "pozlama": 0.3}, None


def ornek_yaz(klasor):
    import cv2
    import numpy as np
    klasor.mkdir(parents=True, exist_ok=True)
    foto = cv2.cvtColor(cv2.imdecode(np.fromfile(KOK / "tayf" / "ders_foto" / "kopek.jpg", np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)

    def boy(uzun):
        return cv2.resize(foto, (uzun, round(foto.shape[0] * uzun / foto.shape[1])) if foto.shape[1] >= foto.shape[0] else
                          (round(foto.shape[1] * uzun / foto.shape[0]), uzun), interpolation=cv2.INTER_AREA)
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
    (klasor / "ornekler.json").write_text(json.dumps({
        "liste": liste, "otomatik": islem.otomatik_isik(im, islem.varsayilan()["kirp"]),
        "beyaz": [islem.otomatik_beyaz(im, islem.varsayilan()["kirp"]), islem.beyaz_ayari(im, (0.3, 0.3))], "donus": donus,
        "yarim_sinematik": islem.hafiflet(h, 0.4)}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["ornek"]:
        ornek_yaz(Path(sys.argv[2]))
    else:
        for yol, icerik in uret().items():
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text(icerik, encoding="utf-8", newline="\n")
