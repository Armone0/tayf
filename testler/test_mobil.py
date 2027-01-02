# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Android uygulamasındaki ortak bilgi masaüstüyle aynı mı? islem.py, moduller.py ya da tema.py değişince çalışır.

Hesabın kendisini GitHub'daki Android işi karşılaştırır: android/cekirdek testleri.
"""
import json

import mobil_yap  # tayf/ klasörünü de yola ekler
import islem

for yol, icerik in mobil_yap.uret().items():
    assert yol.exists() and yol.read_text(encoding="utf-8") == icerik, f"{yol.name} eskimiş: python testler/mobil_yap.py çalıştır"

# Telefonun yazdığı biçimi masaüstü aynen okur: sayıların hepsi, kırpma ve tanınmayan alanlar
d = {**islem.varsayilan(), "pozlama": 0.35, "hsl_t3": -20, "yildiz": 4, "maskeler": [islem.yeni_maske("dairesel")],
     "kirp": {"don": 1, "yatay": True, "dikey": False, "aci": 2.5, "dikey_p": 0, "yatay_p": 10, "kutu": [0, 0.1, 1, 0.9]}}
p = islem.temizle(json.loads(json.dumps(d)))
assert p == d and islem.temizle(p) == p
print("test_mobil: tamam")
