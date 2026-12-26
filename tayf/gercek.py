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
CALGILAR = ("Naylon gitar", "Çelik gitar", "Parmakla bas", "Penayla bas", "Kuyruklu piyano", "Duvar piyanosu", "Konser arpı", "Fransız klavseni")
DAVULLAR = ("Bas davul", "Orkestra davulu", "Telli trampet", "Telsiz trampet", "Trampet kenarı", "Kapalı hi-hat", "Açık hi-hat", "Tiz tom", "Pes tom", "Asma zil", "Çubukla zil",
            "Zil çanı", "Tef", "Tef sallama", "Parmak zili", "Gerçek düm", "Gerçek tek", "Gerçek ke", "Kapalı darbuka", "Gerçek def", "Küçük def", "Kısık def")
# kayıt açılamazsa çalan hesaplanmış ses
YEDEK = {"Naylon gitar": "Gitar", "Çelik gitar": "Çelik telli gitar", "Parmakla bas": "Parmak bas", "Penayla bas": "Parmak bas", "Kuyruklu piyano": "Piyano", "Duvar piyanosu": "Piyano",
         "Konser arpı": "Arp", "Fransız klavseni": "Klavsen", "Bas davul": "Kick", "Orkestra davulu": "Derin kick", "Telli trampet": "Trampet", "Telsiz trampet": "Trampet",
         "Trampet kenarı": "Kenar", "Kapalı hi-hat": "Kapalı zil", "Açık hi-hat": "Açık zil", "Tiz tom": "Tom", "Pes tom": "Tom", "Asma zil": "Çarpma zili", "Çubukla zil": "Ride",
         "Zil çanı": "Ride", "Tef": "Def", "Tef sallama": "Marakas", "Parmak zili": "Çıngırak", "Gerçek düm": "Darbuka düm", "Gerçek tek": "Darbuka tek", "Gerçek ke": "Darbuka tek",
         "Kapalı darbuka": "Darbuka tek", "Gerçek def": "Def", "Küçük def": "Def", "Kısık def": "Def"}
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
                    x = f.read(f.frames)
                _sesler[dosya] = np.clip(np.round(x * 32768), -32768, 32767).astype(np.int16)
            except (OSError, ValueError, RuntimeError):
                _sesler[dosya] = None
        return _sesler[dosya]
