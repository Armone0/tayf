# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yazdırma: kâğıda yerleşim, kitapçık sırası ve basılan sayfa. Yazıcı yerine PDF'e basar. Çalıştır: python testler/test_yazdir.py [görüntü klasörü]"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QKeySequence, QPainter
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import belge_pdf
import pdf
import sayfa as S
import uygulama
import yazdir as Y

CIKTI = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def test_hesap():
    assert Y.dagit([0, 1, 2], 2) == [[0, 1], [2, None]] and Y.dagit([4], 1) == [[4]]
    # Kitapçık: kâğıtlar üst üste konup katlanınca sayfalar sırayla gelir
    for n in (1, 4, 5, 8, 13):
        L = Y.dagit(list(range(n)), 0)
        kagit, sira = len(L) // 2, []
        for k in range(kagit):  # her kâğıdın sağ yarısı: önü, sonra arkasının sol yarısı
            sira += [L[2 * k][1], L[2 * k + 1][0]]
        for k in reversed(range(kagit)):
            sira += [L[2 * k + 1][1], L[2 * k][0]]
        assert sira == [*range(n), *[None] * (-n % 4)], (n, sira)
    alan = QRectF(5, 5, 200, 287)
    assert [len(Y.gozler(alan, k)) for k in (1, 2, 4, 9, 0)] == [1, 2, 4, 9, 2] and all(alan.contains(g) for g in Y.gozler(alan, 9))
    r = Y.yer(alan, 100, 50, "gercek")
    assert (r.width(), r.height()) == (100, 50) and r.center() == alan.center()
    assert Y.yer(alan, 100, 50, "sigdir").width() == 200 and Y.yer(alan, 100, 50, "doldur").height() == 287 and Y.yer(alan, 100, 50, "en", 80).height() == 40
    assert Y.yatay_mi(300, 200, 1) and not Y.yatay_mi(200, 300, 1) and Y.yatay_mi(210, 297, 2) and not Y.yatay_mi(210, 297, 4)


def pdfe(yol):
    y = QPrinter(QPrinter.HighResolution)
    y.setOutputFormat(QPrinter.PdfFormat)
    y.setOutputFileName(str(yol))
    return y


def oku(yol):
    with pdfium.PdfDocument(yol) as p:
        return [np.asarray(s.render(scale=1).to_pil().convert("RGB")).astype(int) for s in p]


def test_baski(d):
    """Gerçek boyda basılan sayfa kâğıtta gerçek boyundadır; saydam yer beyaz, siyah beyaz baskı renksizdir."""
    renkler = "#ff0000", "#00ff00", "#0000ff"

    def ciz(i):
        im = QImage(1000, 500, QImage.Format_ARGB32_Premultiplied)
        im.fill(Qt.transparent)
        c = QPainter(im)
        c.fillRect(20, 0, 980, 500, QColor(renkler[i]))
        c.end()
        return im
    p = Y.YazdirPenceresi(None, "deneme", ciz, 3, 0, 254, pdfe(d / "a.pdf"))  # 254 dpi: 100 x 50 mm
    p.kagit.setCurrentIndex(next(i for i in range(p.kagit.count()) if "A4" in p.kagit.itemText(i)))
    p.boylar.setCurrentIndex(p.boylar.findData("gercek"))
    assert p.tamam.isEnabled() and p.yatay() and len(p.yuzler()) == 3
    p.yon.setCurrentIndex(1)
    assert p.bas(p.yuzler())
    L = oku(d / "a.pdf")
    assert len(L) == 3 and abs(L[0].shape[0] - 842) <= 1
    kirmizi = np.argwhere((L[0][..., 0] > 200) & (L[0][..., 1] < 60))
    en, boy = np.ptp(kirmizi[:, 1]) + 1, np.ptp(kirmizi[:, 0]) + 1
    assert abs(en - 98 / 25.4 * 72) < 3 and abs(boy - 50 / 25.4 * 72) < 3, (en, boy)
    assert (L[0][421, 300 - 141] > 200).all(), "saydam yer beyaz basılır"
    assert L[1][421, 300].argmax() == 1 and L[2][421, 300].argmax() == 2
    p._yazici = pdfe(d / "b.pdf")
    p.hangi.setCurrentIndex(2)
    p.aralik.setText("7")
    p._goster()
    assert not p.tamam.isEnabled() and "anlaşılamadı" in p.durum.text()
    p.aralik.setText("3, 1")
    p.kac.setCurrentIndex(p.kac.findData(2))
    p.renk.setCurrentIndex(1)
    p._goster()
    assert p.tamam.isEnabled() and p.yuzler() == [[2, 0]] and p.bas(p.yuzler())
    b, = oku(d / "b.pdf")
    assert np.ptp(b, axis=2).max() < 4 and b.min() < 90, "siyah beyaz"
    p._yazici = pdfe(d / "c.pdf")
    assert p.bas(p.yuzler(), lambda i: False) is False, "durdurulunca basılmaz"
    p.boylar.setCurrentIndex(p.boylar.findData("en"))
    p.en.setValue(90)
    assert "sığmıyor" in p.durum.text()
    p.close()


def test_moduller(d):
    """Her modülün Dosya menüsünde Ctrl+P var; basılan, önizlemenin aynısıdır."""
    for p in (S.Sayfa(), belge_pdf.PdfPenceresi()):
        e = next(a for a in p.findChildren(QAction) if a.text() == "Yazdır...")
        assert e.shortcut() == QKeySequence("Ctrl+P")
        if isinstance(p, S.Sayfa):
            p.bos_belge({**S.BILGI, "dpi": 72, "w": 595, "h": 842})
            p.sayfa_ekle()
        else:
            p.ornek_ac()
        ad, ciz, adet, no, dpi = p._basilacak()
        assert adet == 2 and abs(ciz(1).width() / dpi * 25.4 - 210) < 1
        y = Y.YazdirPenceresi(p, ad, ciz, adet, no, dpi, pdfe(d / "m.pdf"))
        assert not y.yatay()
        if CIKTI:
            for kac, ek in ((0, "kitapcik"), (2, "iki")):
                y.kac.setCurrentIndex(y.kac.findData(kac))
                y.setAttribute(Qt.WA_DontShowOnScreen)
                y.show()
                QTest.qWait(200)
                y.grab().save(str(CIKTI / f"yazdir_{type(p).__name__}_{ek}.png"))
        y.close()
        p.kayitli = p.sira
        if not isinstance(p, S.Sayfa):
            p.bitir()
        p.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        uygulama.VERI = Path(d) / "veri"
        a = uygulama.uygulama()
        for ad, f in (("hesap", test_hesap), ("baski", lambda: test_baski(Path(d))), ("moduller", lambda: test_moduller(Path(d)))):
            f()
            print("tamam", ad)
