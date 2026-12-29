# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Arayüzün İngilizcesi: sözlük eksiksiz mi, Qt'ye giden yazı çevriliyor mu, kod yine Türkçesini mi okuyor.

Çalıştır: python testler/test_dil.py
Sözlük eksikse yazılar listelenir; İngilizceleri tayf/dil/en.json'a eklenir, çevrilmeyecek olana null yazılır.
"""
import json
import os
import re
import sys
from pathlib import Path

import ortam  # noqa: F401

os.environ["TAYF_DIL"] = "en"

import dil  # noqa: E402
import dil_topla  # noqa: E402
from PyQt5.QtWidgets import QAction, QComboBox, QLabel, QListWidget, QMenuBar, QMessageBox, QPushButton, QSpinBox, QTabWidget, QTreeWidgetItem, QWidget  # noqa: E402

SOZLUK = json.loads(dil_topla.SOZLUK.read_text(encoding="utf-8"))


def eksiksiz():
    e = dil_topla.eksikler()
    assert not e, "İngilizcesi yazılmamış (tayf/dil/en.json):\n" + "\n".join(f"  {f}: {s!r}" for s, f in e.items())
    for tr, en in SOZLUK.items():
        if en is None:
            continue
        assert en.strip(), tr
        yer = re.findall(r"\{(\d*)\}", en)
        assert len(set(yer)) == len(yer) if any(yer) else True, tr
        assert len(yer) == tr.count("{}") or "{}" not in tr, (tr, en)
        assert tr.count("\n") == en.count("\n") or "\n" not in en, (tr, en)
        for ek in re.findall(r"</?\w+[^>]*>", tr):
            assert tr.count(ek) == en.count(ek) or ek.startswith("<br"), (tr, en)


def ceviri():
    for tr, en in (("Dışa aktar", "Export"), ("Dışa aktar...", "Export..."), ("  Dışa aktar", "  Export"), ("IŞIK", "LIGHT"), ("✓ 2 fotoğraf aktarıldı", "✓ 2 photos exported"),
                   ("✓ 1 fotoğraf aktarıldı", "✓ 1 photo exported"), ("✓ Aktarıldı: a.pdf ve 1 dosya daha", "✓ Exported: a.pdf and 1 more file"), ("* Yeni belge - Ulukayın", "* New document - Ulukayın"),
                   ("%50", "50%"), ("0,5 sn", "0.5 s"), ("tatil.jpg", "tatil.jpg"), ("Xyzq wvut", "Xyzq wvut"), ("", "")):
        assert dil.c(tr) == en, (tr, dil.c(tr))
    assert dil.c("Sol", "yan") == "Left" and dil.c("Sol") == "G"
    assert dil.ikisi("Dışa aktar") == "Dışa aktar Export"


def pencere():
    """Ekranda İngilizce, koda Türkçe."""
    def gorunen(o, ad="text"):
        return o.property(ad)
    e, b, a = QLabel("Işık"), QPushButton(" Dışa aktar"), QAction("Kaydet", None)
    for o, tr, en in ((e, "Işık", "Light"), (b, " Dışa aktar", " Export"), (a, "Kaydet", "Save")):
        assert o.text() == tr and gorunen(o) == en
    e.setText("Benim yazım")
    assert e.text() == gorunen(e) == "Benim yazım"
    b.setToolTip("Kaydet")
    assert b.toolTip() == "Kaydet" and gorunen(b, "toolTip") == "Save"
    cubuk = QMenuBar()
    m = cubuk.addMenu("&Dosya")
    assert m.title() == "&Dosya" and gorunen(m, "title") == "&File" and m.menuAction().text() == "&Dosya"

    k, gelen = QComboBox(), []
    k.currentTextChanged.connect(gelen.append)
    k.addItem("Kare", "Kare")  # veri çevrilmez
    k.addItems(["Daire", "Benim"])
    assert k.model().index(0, 0).data() == "Square" and k.itemData(0) == "Kare" and k.currentText() == "Kare"
    k.setCurrentText("Daire")
    assert k.currentIndex() == 1 and gelen[-1] == "Daire" and k.findText("Kare") == 0

    l = QListWidget()
    l.addItems(["Kare", "Benim"])
    assert l.item(0).text() == "Kare" and l.model().index(0, 0).data() == "Square"
    t = QTreeWidgetItem(["Kare", "x"])
    assert t.text(0) == "Kare" and t.data(0, 0) == "Square"
    s = QTabWidget()
    s.addTab(QWidget(), "Işık")
    assert s.tabText(0) == "Işık"
    y = QSpinBox(value=50)
    y.setPrefix("%")
    assert y.text() == "50%"
    q = QMessageBox()
    d = q.addButton("Vazgeç", QMessageBox.RejectRole)
    assert d.text() == "Vazgeç" and gorunen(d) == "Cancel"


def secim():
    ilk = os.environ.pop("TAYF_DIL")
    try:
        assert dil.secili("tr") == "tr" and dil.secili("en") == "en" and dil.secili("") in dil.DILLER and dil.secili("xx") in dil.DILLER
        os.environ["TAYF_DIL"] = "tr"
        assert dil.secili("en") == "tr"
    finally:
        os.environ["TAYF_DIL"] = ilk


def ayar():
    """Ayarlar'daki dil seçimi saklanır ve yeniden açmayı ister."""
    import ayarpencere
    w = uygulama.Pencere()
    p = ayarpencere.AyarPenceresi(w, w, lambda *a: None)
    k = next(k for k in p.findChildren(QComboBox) if k.findData("en") >= 0 and k.findData("tr") >= 0)
    assert k.currentData() == ""
    k.setCurrentIndex(k.findData("tr"))
    k.activated.emit(k.currentIndex())
    assert uygulama.ayarlar().value("dil") == "tr" and not p.serit.isHidden()
    k.setCurrentIndex(k.findData(""))
    k.activated.emit(k.currentIndex())
    assert not uygulama.ayarlar().value("dil", "")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    eksiksiz()
    import tempfile

    import uygulama
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        uygulama.VERI = Path(gecici)
        uyg = uygulama.uygulama()
        for f in (ceviri, pencere, secim, ayar):
            f()
            print("tamam", f.__name__, flush=True)
        sys.stdout.flush()
        os._exit(0)
