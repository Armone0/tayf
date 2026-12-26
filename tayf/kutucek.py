# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Sayı kutularını fareyle çekerek ayarlama: kutuya basılı tutup sağa çekince değer artar, sola çekince azalır.
Shift hızlandırır, Ctrl inceltir. Yalnız tıklanınca kutuya eskisi gibi elle yazılır, çift tıklama yazıyı seçer."""
from PyQt5 import sip
from PyQt5.QtCore import QEvent, QPoint, Qt
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import QApplication, QDoubleSpinBox, QLineEdit, QSpinBox, QWidget

ESIK = 4  # bu kadar piksel oynamadan tıklama sayılır


class _Cekim:
    """Basılan kutu. deger yuvarlanmadan tutulur, ince ayarda küçük adımlar kaybolmasın."""

    def __init__(self, kutu, x):
        self.kutu, self.x, self.deger, self.basladi, self.sonra = kutu, x, None, False, {}
        self.adim = min(kutu.singleStep(), (kutu.maximum() - kutu.minimum()) / 200)  # dar aralık birkaç pikselde bitmesin

    def oynat(self, x, tuslar):
        k = self.kutu
        if not self.basladi:
            if abs(x - self.x) < ESIK:
                return
            self.basladi, self.x = True, x
            k.interpretText()  # yazılıp onaylanmamış sayı kaybolmasın
            self.deger = float(k.value())
            return
        ekran = QApplication.screenAt(QPoint(x, QCursor.pos().y())) or QApplication.primaryScreen()
        r, fark, self.x = ekran.geometry(), x - self.x, x
        if abs(fark) > r.width() / 2:  # imleç karşı kenara atlatılırken yolda kalmış eski konum
            return
        self.deger += fark * self.adim * (10 if tuslar & Qt.ShiftModifier else 0.1 if tuslar & Qt.ControlModifier else 1)
        self.deger = min(max(self.deger, k.minimum()), k.maximum())  # sınırdan dönerken boşa çekilmesin
        k.setValue(self.deger if isinstance(k, QDoubleSpinBox) else round(self.deger))
        if x <= r.left() or x >= r.right():  # kutular ekranın kenarında: imleç öbür kenardan sürer
            self.x = r.right() - 2 if x <= r.left() else r.left() + 2
            QCursor.setPos(self.x, QCursor.pos().y())


_cekim = None


def ertele(f):
    """Kutu çekilirken geçmişe yazılmaz: f bırakılınca bir kez çalışır. Çekilmiyorsa False."""
    if _cekim and _cekim.basladi:
        _cekim.sonra[f] = True
        return True
    return False


def _bitir():
    global _cekim
    c, _cekim = _cekim, None
    if not c or not c.basladi:
        return False
    for f in c.sonra:
        f()
    if not sip.isdeleted(c.kutu):
        p = c.kutu.window()
        if getattr(p, "anahtar", None):
            p.anahtar = ""  # sonraki çekiş ayrı geri alma adımı olsun
        c.kutu.lineEdit().deselect()
        c.kutu.clearFocus()  # Ctrl+Z kutunun yazısını değil işi geri alsın
        if isinstance(getattr(p, "s", None), QWidget):
            p.s.setFocus()
    return True


def olay(o, e):
    """Uygulama süzgecinden gelen olay. True: kutuya iletilmez."""
    global _cekim
    t = e.type()
    if t not in (QEvent.Polish, QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.MouseButtonRelease) or not isinstance(o, QLineEdit):
        return False
    kutu = o.parent()
    if not isinstance(kutu, (QSpinBox, QDoubleSpinBox)):
        return False
    if t == QEvent.Polish:
        o.setCursor(Qt.SizeHorCursor)
    elif t == QEvent.MouseButtonPress:
        _bitir()
        if e.button() == Qt.LeftButton and not kutu.isReadOnly():
            _cekim = _Cekim(kutu, e.globalX())
    elif _cekim and _cekim.kutu is kutu:
        if t == QEvent.MouseButtonRelease:
            return e.button() == Qt.LeftButton and _bitir()
        if e.buttons() & Qt.LeftButton:
            _cekim.oynat(e.globalX(), e.modifiers())
            return True
        _bitir()
    return False
