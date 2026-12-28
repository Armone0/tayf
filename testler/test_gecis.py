# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yumuşak tekerlek: yakınlaşma ve kaydırma birkaç kareye yayılır ama her zaman çevrilen kadar gider. Çalıştır: python testler/test_gecis.py"""
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QPainter, QWheelEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QScrollArea, QWidget

import ortam  # noqa: F401  tayf/ yolunu ekler, ilk sırada kalmalı
import gecis
from parcalar import Tuval
from test_uygulama import bekle


def cevir(w, yon, tus=Qt.NoModifier):
    q = QPointF(w.width() * 0.6, w.height() * 0.4)
    QApplication.sendEvent(w, QWheelEvent(q, QPointF(w.mapToGlobal(q.toPoint())), QPoint(), QPoint(0, yon), Qt.NoButton, tus, Qt.NoScrollPhase, False))


def akici():
    p, gelen = QWidget(), []
    a = gecis.Akici(p, lambda adim, yer: gelen.append((adim, yer)))
    for _ in range(3):
        a.ekle(1, "yer")
    a.ekle(-1, "son")
    bekle(lambda: not a.adimla.isActive(), 5)
    assert len(gelen) > 3 and abs(sum(x for x, _ in gelen) - 2) < 1e-9 and gelen[-1][1] == "son"
    gelen.clear()
    a.ekle(1)
    a.kes()
    QTest.qWait(60)
    assert not gelen, "bırakılan adım sonradan uygulanmaz"
    a.ekle(0.1, None, True)
    assert gelen == [(0.1, None)], "dokunmatik yüzeyin küçük adımı bekletilmez"
    ac[0] = False
    a.ekle(1)
    assert gelen[1:] == [(1, None)] and not a.adimla.isActive(), "animasyonlar kapalıyken hemen"
    ac[0] = True


def tuval():
    """İmlecin altındaki yer yakınlaşırken de sonunda da yerinde kalır; %100'e basınca kalan adım karışmaz."""
    t = Tuval()
    t.resize(600, 400)
    t.kaynak = 3000, 2000
    t.p = {"kirp": {"kutu": [0, 0, 1, 1]}}
    t._donusum = lambda: (None, (3000, 2000))
    t.kaynaga = t._uv
    t.yakinlas(1)
    q = QPointF(360, 160)
    once = t._uv(q)
    for _ in range(3):
        cevir(t, 120)
    while t.tekerlek.adimla.isActive():
        QTest.qWait(8)
        assert all(abs(a - b) < 1e-6 for a, b in zip(t._uv(q), once))
    assert abs(t.oran - 1.25 ** 3) < 1e-6
    cevir(t, 120)
    t.yakinlas(1)
    QTest.qWait(80)
    assert t.oran == 1


def liste():
    """Panel yumuşak kayar, Qt'nin gittiği yere varır; sonuna gelince tekerleği bırakır."""
    def alan(boy, ic):
        a = QScrollArea()
        a.setWidget(ic)
        a.resize(200, boy)
        return a

    def kutu(boy):
        k = QLabel()
        k.resize(150, boy)
        return k
    a = alan(300, kutu(4000))
    a.show()
    c = a.verticalScrollBar()
    ac[0] = False
    for _ in range(3):
        cevir(a.viewport(), -120)
    varis = c.value()
    c.setValue(0)
    ac[0] = True
    for _ in range(3):
        cevir(a.viewport(), -120)
    QTest.qWait(20)
    assert 0 <= c.value() < varis
    bekle(lambda: c.value() == varis, 5)
    cevir(a.viewport(), -120)
    QTest.qWait(20)
    c.setValue(2000)  # başkası oynatırsa ona karışmaz
    QTest.qWait(150)
    assert c.value() == 2000, c.value()
    c.setValue(c.maximum())
    e = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    assert not gecis.cubugu_kaydir(c, e), "sonunda olan çubuk tekerleği Qt'ye bırakır"


def buyume():
    """Mergen: tuval hemen yeni katına geçer, üstündeki görüntü ona doğru büyür ve kendiliğinden kalkar."""
    class T(QWidget):
        n = 4

        def paintEvent(self, _):
            c = QPainter(self)
            c.fillRect(self.rect(), Qt.black)
            c.fillRect(0, 0, 10 * self.n, 10 * self.n, Qt.red)
    t = T()
    t.resize(400, 300)
    t.show()
    g = gecis.OlcekGecisi(t)

    def gec(n):
        g.gec((t.n, 0, 0), (n, 0, 0), lambda: setattr(t, "n", n))
    for n in (8, 16, 6):
        eski = g.simdi()[0] if g.isVisible() else t.n
        gec(n)
        assert t.n == n and g.isVisible() and abs(g.simdi()[0] - eski) < 1.5, "kaldığı büyüklükten sürer"
        QTest.qWait(40)
        en = g.simdi()[0] * 10
        im = g.grab().toImage()
        o = im.devicePixelRatio()
        assert im.pixelColor(round((en - 12) * o), 5).red() > 200 and im.pixelColor(round((en + 25) * o), 5).red() < 50
    bekle(lambda: not g.isVisible(), 5)
    gec(8)
    QTest.mousePress(t, Qt.LeftButton)
    assert not g.isVisible(), "basınca hemen yerine oturur"


if __name__ == "__main__":
    uyg, ac = QApplication([]), [True]
    gecis.animasyon_acik = lambda: ac[0]
    gecis.bicimle(uyg)
    for f in (akici, tuval, liste, buyume):
        f()
        print("tamam", f.__name__)
