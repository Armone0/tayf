# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Android uygulamasındaki ortak bilgi masaüstüyle aynı mı? islem.py, moduller.py ya da tema.py değişince çalışır.

Hesabın kendisini GitHub'daki Android işi karşılaştırır: android/cekirdek testleri.
"""
import ast
import json

import mobil_yap  # tayf/ klasörünü de yola ekler
import islem

for yol, icerik in mobil_yap.uret().items():
    eski = yol.read_text(encoding="utf-8") if yol.exists() else ""
    assert eski == icerik or yol.name == "umay.json" and mobil_yap.umay().ayni(json.loads(eski or "0"), json.loads(icerik)), f"{yol.name} eskimiş: python testler/mobil_yap.py çalıştır"

# Telefonun yazdığı biçimi masaüstü aynen okur: sayıların hepsi, kırpma ve tanınmayan alanlar
d = {**islem.varsayilan(), "pozlama": 0.35, "hsl_t3": -20, "yildiz": 4, "maskeler": [islem.yeni_maske("dairesel")],
     "kirp": {"don": 1, "yatay": True, "dikey": False, "aci": 2.5, "dikey_p": 0, "yatay_p": 10, "kutu": [0, 0.1, 1, 0.9]}}
p = islem.temizle(json.loads(json.dumps(d)))
assert p == d and islem.temizle(p) == p


# Masaüstüne eklenen özellik telefonda unutulmasın: her komutun, aracın ve ayarın android/karsilik.json'da yeri var mı?
def ozellikler(modul):
    agac = ast.parse((mobil_yap.KOK / "tayf" / f"{modul}.py").read_text(encoding="utf-8"))
    L = {n.args[1].value for n in ast.walk(agac)
         if isinstance(n, ast.Call) and len(n.args) > 2 and (getattr(n.func, "id", "") == "E" or getattr(n.func, "attr", "") == "_eylem") and isinstance(n.args[1], ast.Constant)}
    for n in agac.body:
        if isinstance(n, ast.Assign):
            ad = getattr(n.targets[0], "id", "")
            if ad == "ARACLAR":
                L |= {x.elts[1].value for x in n.value.elts if isinstance(x, ast.Tuple)}
            elif ad == "ILGILI":
                L |= {k.value for k in n.value.keys}
    return L


for modul, k in json.loads((mobil_yap.KOK / "android" / "karsilik.json").read_text(encoding="utf-8")).items():
    bilinen, L = [*k["var"], *k["sirada"], *k["yok"]], ozellikler(modul)
    assert len(L) > 20 and len(bilinen) == len(set(bilinen)), modul
    assert not (yeni := L - set(bilinen)), f"{modul}.py'ye eklenen, telefonda karşılığı yazılmamış: {sorted(yeni)}. Telefona da ekle ve android/karsilik.json'da \"var\"a yaz; sonraya kalıyorsa \"sirada\"ya, telefonda gerekmiyorsa nedeniyle \"yok\"a."
    assert not (eski := set(bilinen) - L), f"{modul}.py'de artık yok, android/karsilik.json'dan sil: {sorted(eski)}"
print("test_mobil: tamam")
