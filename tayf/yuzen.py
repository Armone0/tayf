# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Seçili öğenin üstünde duran küçük araç çubuğu: sık kullanılan işler için sağ panele gitmek gerekmez."""
from PyQt5.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QAction, QFrame, QHBoxLayout, QMenu, QToolButton, QWidgetAction

import tema

ARA, KENAR = 12, 8  # seçimle çubuk arası, tuvalin kenarından en az uzaklık


def noktalar_kutusu(L):
    """Ekrandaki noktaları (tutamaçlar, köşeler) saran dikdörtgen; nokta yoksa None."""
    if not L:
        return None
    x, y = [p.x() for p in L], [p.y() for p in L]
    return QRectF(min(x), min(y), max(max(x) - min(x), 1), max(max(y) - min(y), 1))


def yer_bul(secim, boy, alan):
    """Çubuğun sol üst köşesi: seçimin üstü, sığmazsa altı, o da olmazsa seçimin içinde yukarısı. Seçim görünmüyorsa None."""
    r = secim.toAlignedRect()
    if not r.intersects(alan):
        return None
    a = alan.adjusted(KENAR, KENAR, -KENAR, -KENAR)
    x = max(a.left(), min(round(secim.center().x() - boy.width() / 2), a.right() - boy.width()))
    for y in (r.top() - ARA - boy.height(), r.bottom() + 1 + ARA):
        if a.top() <= y <= a.bottom() - boy.height():
            return QPoint(x, y)
    return QPoint(x, max(a.top(), r.top() + ARA))


class YuzenCubuk(QFrame):
    """yer(): seçimin tuvaldeki dikdörtgeni ya da None (çubuk gizlenir). duzenle(self): gösterilmeden önce düğmeleri seçime uydurur."""
    acik = True  # Görünüm menüsündeki seçenek; bütün modüllerde ortaktır

    def __init__(self, tuval, yer, duzenle):
        super().__init__(tuval, objectName="yuzen")
        self.setAttribute(Qt.WA_NoMousePropagation)  # boşluğuna tıklamak tuvaldeki seçimi bırakmasın
        self.setCursor(Qt.ArrowCursor)
        self.tuval, self.yer, self.duzenle, self.suruyor = tuval, yer, duzenle, False
        self.d, self.e, self.renk, self.halkalar = {}, {}, {}, set()  # düğmeler, üç noktanın satırları, gösterilen renkler, çizgi rengini gösterenler
        self.ic = QHBoxLayout(self)
        self.ic.setContentsMargins(4, 4, 4, 4)
        self.ic.setSpacing(2)
        self.saat = QTimer(self, singleShot=True, interval=30, timeout=self.yerles)
        tuval.installEventFilter(self)
        self.hide()

    def ekle(self, ad, simge, ipucu, islev=None):
        b = self.d[ad] = QToolButton(autoRaise=True, toolTip=ipucu, focusPolicy=Qt.NoFocus)
        b.setAccessibleName(ipucu)
        b.setIcon(tema.simge(simge))
        b.setIconSize(QSize(18, 18))
        b.setFixedSize(32, 32)
        if islev:
            b.clicked.connect(lambda _: islev())
        self.ic.addWidget(b)
        return b

    def ayrac(self):
        a = QFrame(objectName="yuzenayrac")
        a.setFixedSize(1, 18)
        self.ic.addSpacing(3)
        self.ic.addWidget(a)
        self.ic.addSpacing(3)

    def diger_ekle(self, satirlar):
        """Üç nokta: az kullanılan işler adıyla yazar. satır: (ad, simge, yazı, kısayol, işlev) ya da None (çizgi)."""
        b = self.ekle("diger", "diger", "Diğer işler")
        m = QMenu(b)
        for s in satirlar:
            if s is None:
                m.addSeparator()
                continue
            ad, simge, yazi, kisayol, islev = s
            # kısayol yalnız yazılır: iki kez tanımlanırsa Qt ikisini de çalıştırmaz
            self.e[ad] = m.addAction(tema.simge(simge), f"{yazi}\t{kisayol}", islev)
        b.setMenu(m)
        b.setPopupMode(QToolButton.InstantPopup)

    def kilit_goster(self, kilit, gizli=()):
        """Kilitli seçimde yalnız kilidi açan düğme kalır. gizli: seçimde işe yaramayan düğmeler."""
        for ad, b in self.d.items():
            b.setVisible((ad == "kilit") == kilit and ad not in gizli)
        for a in self.findChildren(QFrame, "yuzenayrac"):
            a.setVisible(not kilit)

    def renk_ekle(self, ad, ipucu, parca, halka=False):
        """halka: çizgi rengi, dolgudan ayrılsın diye ortası boş yuvarlakla gösterilir. parca(menü): açılan küçük pencerenin içi; her açılışta yeniden kurulur."""
        b = self.ekle(ad, "damla", ipucu)
        m = QMenu(b)

        def doldur():
            m.clear()
            e = QWidgetAction(m)
            e.setDefaultWidget(parca(m))
            m.addAction(e)
        m.aboutToShow.connect(doldur)
        b.setMenu(m)
        b.setPopupMode(QToolButton.InstantPopup)
        b.setIconSize(QSize(16, 16))
        if halka:
            self.halkalar.add(ad)
        return b

    def renk_yaz(self, ad, renk):
        yeni = renk, tema.YAZI3
        if self.renk.get(ad) == yeni:
            return  # simge her çizimde yenilenirse tuval durmadan yeniden çizilir
        self.renk[ad] = yeni
        self.d[ad].setIcon(tema.renk_simgesi(QColor(renk).name() if renk else None, ad in self.halkalar))

    def eventFilter(self, _, e):
        t = e.type()
        if t == QEvent.MouseMove and e.buttons() and not self.suruyor:
            self.suruyor = True  # sürüklerken çubuk araya girmez
            self.hide()
        elif t == QEvent.MouseButtonRelease:
            self.suruyor = False
            self.saat.start()
        elif t in (QEvent.Paint, QEvent.Resize) and not self.saat.isActive():
            self.saat.start()  # seçim, yakınlık ya da yer değişince tuval yeniden çizilir
        return False

    def yerles(self):
        r = self.yer() if self.acik and not self.suruyor and self.tuval.isVisible() else None
        if r is None:
            self.hide()
            return
        self.duzenle(self)
        self.adjustSize()
        q = yer_bul(r, self.sizeHint(), self.tuval.rect())
        if q is None:
            self.hide()
            return
        if q != self.pos() or self.size() != self.sizeHint():
            self.setGeometry(QRect(q, self.sizeHint()))
        if self.isHidden():
            self.show()
            self.raise_()


def menuye_ekle(P, m, cubuk):
    """Görünüm menüsüne açma kapama satırı koyar; seçim saklanır ve öbür modüllerde de geçerli olur."""
    e = QAction("Seçimin üstünde araç çubuğu", P, checkable=True)

    def oku():
        YuzenCubuk.acik = P._ini("yuzen") is not False
        e.setChecked(YuzenCubuk.acik)

    def degis(v):
        YuzenCubuk.acik = v
        P._ini("yuzen", v)
        cubuk.yerles()
    e.triggered.connect(degis)
    m.aboutToShow.connect(oku)
    m.addAction(e)
    oku()
    return e
