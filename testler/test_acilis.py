# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Açılış: ana menü ekrana gelene kadar geçen süre; modüller ve Ayzıt'ın parçaları menüden sonra yüklenir. Çalıştır: python testler/test_acilis.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DENENEN = "acilis.py", "uygulama.py"  # ayrı işlemde çalıştıkları için sec.py bağı buradan görür
# Ana menü bunları beklemez; açılışta yüklenen biri çıkarsa uygulama.py'nin başındaki bir import onu getiriyordur
GEC = {"katman", "cizim", "sayfa", "muzik", "motor", "belge_pdf", "pdf", "pikselciz", "tasarimciz", "tahtaciz", "video", "videociz", "cevir", "cevirpencere",
       "yapay", "canli", "coklu", "ayarpencere", "kutuphane", "guncelle", "ssl", "pypdfium2", "onnxruntime", "pedalboard", "rawpy"}
# Ayrı işlemde çalışır: bu testin yükledikleri ölçüye karışmasın
COCUK = """
import time
t = [time.perf_counter()]
olc = lambda ad: (t.append(time.perf_counter()), sure.__setitem__(ad, round((t[-1] - t[-2]) * 1000)))
sure = {}
import json, os, sys
sys.path.insert(0, sys.argv.pop(1))
import acilis
erken = sorted(sys.modules)
import uygulama as u
olc("yükleme")
a = u.uygulama()
olc("tema ve yazılar")
p = u.Pencere()
olc("pencere")
p.menu_goster()
a.processEvents()
olc("ana menü")
p.tepsi.dinle(u.VERI)
p.kurtarma_baslat()
olc("kalan")
sure["toplam"] = round((t[-1] - t[0]) * 1000)
yuklenen = sorted(sys.modules)
assert p.kurulum and "canli" not in p.__dict__ and p.menu.isVisible()
if len(sys.argv) > 1:  # menü beklerken modül seçilir: gerisi o an kurulur
    p.kur(2)
    assert p.kurulum and "tuval" in p.__dict__ and "hazir_menu" not in p.__dict__
    p.bolume_git(0)
    assert p.kurulum is None and p.isVisible() and len(p.kaydiricilar) > 50 and p.e_yapay and not hasattr(p, "yok_boyle")
else:
    adimlar, asil = [], u.QTimer.singleShot
    def say(ms, f):
        def g():
            n = time.perf_counter()
            f()
            adimlar.append(round((time.perf_counter() - n) * 1000))
        asil(0, g)
    u.QTimer.singleShot = say
    p.isin()
    son = time.perf_counter() + 60
    while "cevirpencere" not in sys.modules and time.perf_counter() < son:
        a.processEvents()
    assert p.kurulum is None and "canli" in p.__dict__ and "muzik" in sys.modules
    print("menü beklerken adımlar (ms)", adimlar)
print(json.dumps([sure, yuklenen, erken]))
sys.stdout.flush()
os._exit(0)
"""

# Tayf'ın kendisi başlar; açılış penceresi görüntü kitaplıklarından önce çizilmeli, menü gelince gitmeli
PENCERE = """
import time
bas = time.perf_counter()
import json, os, runpy, sys
kok = sys.argv.pop(1)
sys.path.insert(0, kok)
import acilis
from PyQt5.QtWidgets import QApplication
gecen = lambda: round((time.perf_counter() - bas) * 1000)
P, kareler = acilis.AcilisPenceresi, []
class Olcen(P):
    def paintEvent(self, e):
        super().paintEvent(e)
        kareler.append((gecen(), self.oran, "cv2" in sys.modules))
P = acilis.AcilisPenceresi = Olcen
def bitti(*_):
    sys.excepthook = sys.__excepthook__  # uygulamanınki hatayı günlüğe yazar, burada görünmez
    acik = [type(w).__name__ for w in QApplication.topLevelWidgets() if w.isVisible()]
    assert acilis.AcilisPenceresi.acik is None and "Olcen" not in acik and "AnaMenu" in acik, acik
    print("açılış penceresi (ms)", kareler[0][0], "ana menü (ms)", gecen(), "adımlar", [k[1] for k in kareler])
    print(json.dumps(kareler))
    sys.stdout.flush()
    os._exit(0)
QApplication.exec_ = bitti
runpy.run_path(os.path.join(kok, "uygulama.py"), run_name="__main__")
"""


def ac(ev, *ek, kod=COCUK):
    ortam = {**os.environ, "USERPROFILE": str(ev), "HOME": str(ev), "PYTHONUTF8": "1", "TAYF_DIL": "tr"}
    r = subprocess.run([sys.executable, "-c", kod, str(KOK / "tayf"), *ek], env=ortam, capture_output=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr
    print(*r.stdout.splitlines()[:-1], sep="\n")
    return json.loads(r.stdout.splitlines()[-1])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for ek in ((), (), ("modul",)):
            sure, yuklenen, erken = ac(Path(d), *ek)
            print("açılış (ms)", sure)
            assert not GEC & set(yuklenen), GEC & set(yuklenen)
            assert not {"cv2", "PIL", "islem"} & set(erken), "acilis.py görüntü kitaplıklarını yüklememeli"
        for _ in range(2):
            kareler = ac(Path(d), kod=PENCERE)
            assert not kareler[0][2], "pencere cv2'den önce çizilmeli"
            assert kareler[-1][1] == 0.85 and [k[1] for k in kareler] == sorted(k[1] for k in kareler), kareler
    print("tamam açılış")
