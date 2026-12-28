# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yumuşak tekerlek ve arayüz geçişleri: yakınlaşma ve kaydırma birkaç kareye yayılır ama her zaman çevrilen kadar gider. Çalıştır: python testler/test_gecis.py"""
import gc

from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QPainter, QWheelEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDockWidget, QLabel, QMainWindow, QMenu, QPushButton, QScrollArea, QToolBar, QVBoxLayout, QWidget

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


def ortuler():
    """Düğme rengi, yan panel, açılır bölüm ve menü yumuşak geçer; yerleşim hemen doğrudur, örtü kendiliğinden kalkar."""
    p, ic = QMainWindow(), QWidget()
    p.setCentralWidget(ic)
    dok, alan, panel = QDockWidget(), QScrollArea(widgetResizable=True), QWidget()
    d = QVBoxLayout(panel)
    baslik, govde, alt = QPushButton("Bölüm"), QLabel("içi"), QLabel("alttaki")
    govde.setFixedHeight(80)
    for o in (baslik, govde, alt):
        d.addWidget(o)
    d.addStretch()
    alan.setWidget(panel)
    dok.setWidget(alan)
    p.addDockWidget(Qt.RightDockWidgetArea, dok)
    p.resize(700, 400)
    p.show()
    QTest.qWait(50)
    QApplication.sendEvent(baslik, QEvent(QEvent.Enter))
    QApplication.sendEvent(baslik, QEvent(QEvent.Leave))
    assert len([s for s in baslik.findChildren(gecis.Soluk) if s.isVisible()]) == 1, "üst üste binmez"
    bekle(lambda: not baslik.findChildren(gecis.Soluk), 5)
    en = ic.width()
    for acik in (False, True, False, True):  # bitmeden yeniden basılabilir
        gecis.paneli_kaydir(p, [dok], True, lambda: dok.setVisible(acik))
        k, = p.findChildren(gecis.Kayma)
        assert dok.isVisible() == acik and (ic.width() == en) == acik and k.acik == acik and k.panel.right() == p.width() - 1
        QTest.qWait(30)
        assert not k.grab().isNull()
    bekle(lambda: not p.findChildren(gecis.Kayma), 5)
    ic.setStyleSheet("background: #ffffff")
    for sag in (True, False):  # panelin ayracı da onunla kayar, çalışma alanının üstünde iz bırakmaz
        p.addDockWidget(Qt.RightDockWidgetArea if sag else Qt.LeftDockWidgetArea, dok)
        QTest.qWait(30)
        for acik in (False, True):
            gecis.paneli_kaydir(p, [dok], sag, lambda: dok.setVisible(acik))
            k, = p.findChildren(gecis.Kayma)
            k.akis.stop()
            k._ilerle(0.2 if acik else 0.8)
            r = k.grab().toImage()
            kalan = [r.pixelColor(x, 200).lightness() for x in range(r.width())][::1 if sag else -1]
            n = round(0.8 * k.panel.width())  # panelin çekildiği yer
            assert min(kalan[:p.width() - k.panel.width() + n - 1]) == 255, (sag, acik)
            k.bitir()
    y = alt.y()
    for acik in (False, True):
        gecis.bolumu_ac(baslik, govde, acik)
        a, = alan.viewport().findChildren(gecis.Acilma)
        QTest.qWait(40)
        assert govde.isVisible() == acik and a.acik == acik and a.boy == 80 and not a.kaydi and (alt.y() == y) == acik
        bekle(lambda: not alan.viewport().findChildren(gecis.Acilma), 5)
    m = QMenu(p)
    m.addAction("a")
    for _ in range(2):
        m.popup(QPoint(10, 10))
        QTest.qWait(20)
        m.hide()
        assert m.windowOpacity() == 1, "yarıda kapanan menü soluk kalmaz"
    m.popup(QPoint(10, 10))
    bekle(lambda: m.windowOpacity() == 1, 5)
    m.hide()
    ac[0] = False
    gecis.paneli_kaydir(p, [dok], True, lambda: dok.setVisible(False))
    gecis.soldur(baslik)
    gecis.bolumu_ac(baslik, govde, False)
    assert not dok.isVisible() and govde.isHidden() and not p.findChildren(gecis._Ortu), "animasyonlar kapalıyken hemen"
    ac[0] = True


def sahipsiz():
    """Araç çubuğunun düğmesini ve panelin kaydırma çubuğunu Qt kurar, Python'da sahibi yoktur. Geçişleri yine de oynar ve kalkar;
    yoksa düğme fare geçince düz bir dikdörtgene dönüyor."""
    p, cubuk, alan, ic = QMainWindow(), QToolBar(), QScrollArea(), QWidget()
    p.setStyleSheet("QWidget { background: #203040 } QToolButton { background: #ff8800 }")
    p.addToolBar(cubuk)
    cubuk.addAction("Yeni")
    ic.setFixedSize(200, 3000)
    alan.setWidget(ic)
    p.setCentralWidget(alan)
    p.resize(400, 300)
    p.show()
    QTest.qWait(50)

    def dugme():
        return cubuk.widgetForAction(cubuk.actions()[0])
    once = dugme().grab().toImage()
    for _ in range(3):
        for t in (QEvent.Enter, QEvent.Leave):
            QApplication.sendEvent(dugme(), QEvent(t))
            gc.collect()
            assert any(o.isVisible() for o in dugme().findChildren(gecis.Soluk))
            QTest.qWait(20)
    bekle(lambda: not any(o.isVisible() for o in dugme().findChildren(QWidget)), 5)
    assert dugme().grab().toImage() == once
    QTest.qWait(20)
    assert not dugme().findChildren(QWidget) and not any(isinstance(o, gecis._Ortu) for o in gecis._yasayan.values()), "biten geçiş bellekte kalmaz"
    cevir(alan.verticalScrollBar(), -120)
    gc.collect()
    bekle(lambda: alan.verticalScrollBar().value() > 0, 5)
    n = len(gecis._yasayan)
    p.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert len(gecis._yasayan) < n, "parçasıyla birlikte silinir"


if __name__ == "__main__":
    uyg, ac = QApplication([]), [True]
    gecis.animasyon_acik = lambda: ac[0]
    gecis.bicimle(uyg)
    for f in (akici, tuval, liste, buyume, ortuler, sahipsiz):
        f()
        print("tamam", f.__name__)
