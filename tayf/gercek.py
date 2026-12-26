"""Programla gelen gerçek çalgı kayıtları (tayf/kayitlar).

Bir çalgının bütün kayıtları tek FLAC dosyasında uç uca durur; kayitlar.json hangi perdenin ve gücün nerede olduğunu yazar
(kayitli.py'nin bölgeleri). Dosya ilk kez gerektiğinde açılır ve bellekte 16 bit durur. Proje dosyasına girmez.
"""
import json
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

import kayitli
import ses

KLASOR = Path(__file__).parent / "kayitlar"
GRUPLAR = {"Gerçek çalgılar": ("Naylon gitar", "Çelik gitar", "Temiz elektro gitar", "Distorsiyonlu gitar", "Sert distorsiyonlu gitar",
                               "Parmakla bas", "Penayla bas", "Kuyruklu piyano", "Duvar piyanosu", "Konser arpı", "Fransız klavseni"),
           "Gerçek yaylılar": ("Solo keman", "Keman grubu", "Viyola grubu", "Viyolonsel grubu", "Solo kontrbas", "Titrek kemanlar", "Çekme keman", "Çekme kontrbas"),
           "Gerçek üflemeliler": ("Flüt", "Blok flüt", "Obua", "Klarnet", "Fagot", "Tenor saksafon", "Trompet", "Trombon", "Korno", "Tuba"),
           "Gerçek org ve çanlar": ("Boru orgu", "Akordeon", "Boru çanlar", "Marimba", "Vibrafon", "Ksilofon", "Glockenspiel", "Kalimba")}
CALGILAR = tuple(ad for l in GRUPLAR.values() for ad in l)
DAVULLAR = ("Bas davul", "Orkestra davulu", "Telli trampet", "Telsiz trampet", "Trampet kenarı", "Kapalı hi-hat", "Açık hi-hat", "Tiz tom", "Pes tom", "Asma zil", "Çubukla zil",
            "Zil çanı", "Tef", "Tef sallama", "Parmak zili", "Gerçek düm", "Gerçek tek", "Gerçek ke", "Kapalı darbuka", "Gerçek def", "Küçük def", "Kısık def",
            "El çırpma", "Gerçek marakas", "İnek çanı", "Çarpışan zil", "Üçgen zil", "Tiz bongo", "Pes bongo", "Konga", "Kahon bas", "Kahon tiz", "Timpani")
# kayıt açılamazsa çalan hesaplanmış ses
YEDEK = {"Naylon gitar": "Gitar", **dict.fromkeys(("Çelik gitar", "Temiz elektro gitar", "Distorsiyonlu gitar", "Sert distorsiyonlu gitar"), "Çelik telli gitar"),
         "Parmakla bas": "Parmak bas", "Penayla bas": "Parmak bas", "Kuyruklu piyano": "Piyano", "Duvar piyanosu": "Piyano",
         "Konser arpı": "Arp", "Fransız klavseni": "Klavsen", "Bas davul": "Kick", "Orkestra davulu": "Derin kick", "Telli trampet": "Trampet", "Telsiz trampet": "Trampet",
         "Trampet kenarı": "Kenar", "Kapalı hi-hat": "Kapalı zil", "Açık hi-hat": "Açık zil", "Tiz tom": "Tom", "Pes tom": "Tom", "Asma zil": "Çarpma zili", "Çubukla zil": "Ride",
         "Zil çanı": "Ride", "Tef": "Def", "Tef sallama": "Marakas", "Parmak zili": "Çıngırak", "Gerçek düm": "Darbuka düm", "Gerçek tek": "Darbuka tek", "Gerçek ke": "Darbuka tek",
         "Kapalı darbuka": "Darbuka tek", "Gerçek def": "Def", "Küçük def": "Def", "Kısık def": "Def",
         "Solo keman": "Keman", "Keman grubu": "Yaylı topluluğu", "Viyola grubu": "Viyola", "Viyolonsel grubu": "Viyolonsel", "Solo kontrbas": "Kontrbas", "Titrek kemanlar": "Titrek yaylılar",
         "Çekme keman": "Parmakla keman", "Çekme kontrbas": "Parmakla kontrbas", **dict.fromkeys(GRUPLAR["Gerçek üflemeliler"], "Üflemeliler"), "Boru orgu": "Kilise orgu", "Akordeon": "Org",
         "Boru çanlar": "Çan", "Vibrafon": "Elektrikli piyano", **dict.fromkeys(("Marimba", "Ksilofon", "Glockenspiel", "Kalimba"), "Ağaç tokmak"),
         "El çırpma": "Alkış", "Gerçek marakas": "Marakas", "İnek çanı": "Çıngırak", "Çarpışan zil": "Çarpma zili", "Üçgen zil": "Ride", "Tiz bongo": "Darbuka tek", "Pes bongo": "Darbuka düm",
         "Konga": "Darbuka düm", "Kahon bas": "Kick", "Kahon tiz": "Trampet", "Timpani": "Derin kick"}
_kilit, _sesler = threading.Lock(), {}


@lru_cache(1)
def liste():
    """{çalgı: (dosya, bölgeler)}; kayıtlar yoksa boş."""
    try:
        d = json.loads((KLASOR / "kayitlar.json").read_text(encoding="utf-8"))
        return {ad: (x["dosya"], kayitli.denetle(x["bolge"])) for ad, x in d.items()}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def bolgeler(ad):
    return liste().get(ad, ("", ()))[1]


def al(ad):
    """Çalgının dosyasındaki ses, int16 (1 ya da 2, n); açılamıyorsa None. Aynı dosya bir kez okunur."""
    dosya = liste().get(ad, ("",))[0]
    if not dosya:
        return None
    with _kilit:
        if dosya not in _sesler:
            try:
                with ses._ses_dosyasi()(str(KLASOR / f"{dosya}.flac")) as f:
                    x = np.empty((f.num_channels, f.frames), np.int16)
                    for i in range(0, f.frames, 1 << 18):  # parça parça: 32 bitlik hâli belleği şişirmesin
                        y = f.read(1 << 18)
                        x[:, i:i + y.shape[1]] = np.clip(np.round(y * 32768), -32768, 32767)
                _sesler[dosya] = x
            except (OSError, ValueError, RuntimeError):
                _sesler[dosya] = None
        return _sesler[dosya]
