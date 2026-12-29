# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ctrl+K: menülerdeki komutları, modülleri ve son açılan dosyaları tek kutudan bulup çalıştırır."""
from collections import namedtuple

from PyQt5.QtCore import QEvent, QRect, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QKeySequence, QPainter
from PyQt5.QtWidgets import QFrame, QLabel, QLineEdit, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate, QStyleOption, QVBoxLayout

import dil
import tema

EN, SATIR, GORUNEN, COK = 560, 36, 10, 80  # genişlik, satır boyu, bir bakışta görünen satır, listeye giren en çok sonuç
_DUZ = str.maketrans("ıİşŞğĞüÜöÖçÇâÂîÎûÛ", "iisSgGuUoOcCaAiIuU")

# ad: yazısı; yer: hangi menüde; simge: QIcon ya da None; tus: kısayolu; islev; acik: şu an çalışır mı
Komut = namedtuple("Komut", "ad yer simge tus islev acik", defaults=(None, "", None, True))


def duz(m):
    """Aramada büyük küçük harf ve Türkçe harf farkı kalmasın: "golge" yazınca "Gölge" bulunur."""
    return m.translate(_DUZ).casefold()


def menudekiler(cubuk):
    """Menü çubuğundaki bütün komutlar; alt menüdekilerin yeri "Katman › Dönüştür" gibi yazılır."""
    L, gorulen = [], set()

    def topla(m, yer):
        for e in m.actions():
            ad = e.text().replace("&", "").strip()
            if e.menu():
                topla(e.menu(), f"{yer} › {dil.c(ad)}")
            elif ad and not e.isSeparator() and e.isVisible() and id(e) not in gorulen:
                gorulen.add(id(e))
                isaret = "✓ " if e.isCheckable() and e.isChecked() else ""
                L.append(Komut(isaret + dil.c(ad), yer, e.icon(), e.shortcut().toString(QKeySequence.NativeText), e.trigger, e.isEnabled()))
    for a in cubuk.actions():
        if a.menu():
            topla(a.menu(), dil.c(a.text().replace("&", "")))
    return L


def ara(komutlar, metin):
    """Yazılan bütün kelimeleri taşıyanlar; adı öyle başlayan önce, şu an kapalı olan en sonda gelir."""
    kelimeler, L = duz(metin).split(), []
    for i, k in enumerate(komutlar):
        ad, yer, puan = duz(k.ad).removeprefix("✓ "), duz(k.yer), 0
        for s in kelimeler:
            if ad.startswith(s):
                puan += 0
            elif f" {s}" in ad:
                puan += 1
            elif s in ad:
                puan += 3
            elif s in yer:
                puan += 5
            else:
                break
        else:
            L.append((not k.acik, puan, i, k))
    return [k for *_, k in sorted(L, key=lambda x: x[:3])]


class _Satir(QStyledItemDelegate):
    def sizeHint(self, *_):
        return QSize(EN - 40, SATIR)

    def paint(self, c, o, i):
        k, secili = i.data(Qt.UserRole), bool(o.state & QStyle.State_Selected)
        c.save()
        c.setRenderHint(QPainter.Antialiasing)
        r = o.rect.adjusted(2, 1, -2, -1)
        if secili:
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.SECILI))
            c.drawRoundedRect(r, 7, 7)
        c.setOpacity(1 if k.acik else 0.45)
        if k.simge is not None:
            k.simge.paint(c, QRect(r.x() + 10, r.center().y() - 7, 16, 16))
        c.setFont(o.font)
        olcu, sag = c.fontMetrics(), r.right() - 12
        if k.tus:
            en = olcu.horizontalAdvance(k.tus)
            c.setPen(QColor(tema.YAZI2))
            c.drawText(QRect(sag - en, r.y(), en + 2, r.height()), Qt.AlignVCenter, k.tus)
            sag -= en + 16
        x = r.x() + 36
        ad = olcu.elidedText(k.ad, Qt.ElideMiddle, max(60, sag - x))
        c.setPen(QColor(tema.YAZI))
        c.drawText(QRect(x, r.y(), sag - x, r.height()), Qt.AlignVCenter, ad)
        x += olcu.horizontalAdvance(ad) + 12
        if sag - x > 40:
            c.setPen(QColor(tema.YAZI3))
            c.drawText(QRect(x, r.y(), sag - x, r.height()), Qt.AlignVCenter, olcu.elidedText(k.yer, Qt.ElideRight, sag - x))
        c.restore()


class KomutAra(QFrame):
    """Pencerenin üst ortasında açılan arama kutusu. Seçilince kapanır, komut ondan sonra çalışır."""

    def __init__(self, ebeveyn, komutlar, oneri):
        """oneri: kutu boşken görünen kısa liste."""
        super().__init__(ebeveyn, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint, objectName="komutara")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_TranslucentBackground)  # yuvarlak köşelerin dışı görünmesin
        self.komutlar, self.oneri = komutlar, oneri
        d = QVBoxLayout(self)
        d.setContentsMargins(12, 12, 12, 10)
        d.setSpacing(8)
        self.kutu = QLineEdit(placeholderText="Komut, modül ya da dosya ara")
        self.kutu.setAccessibleName("Komut ara")
        self.kutu.addAction(tema.simge("ara", tema.YAZI2), QLineEdit.LeadingPosition)
        self.kutu.setMinimumHeight(36)
        self.kutu.textChanged.connect(self._suz)
        self.kutu.installEventFilter(self)
        self.liste = QListWidget(objectName="komutliste")
        self.liste.setItemDelegate(_Satir(self.liste))
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setUniformItemSizes(True)
        self.liste.setFocusPolicy(Qt.NoFocus)
        self.liste.setMouseTracking(True)
        self.liste.itemEntered.connect(self.liste.setCurrentItem)
        self.liste.itemClicked.connect(lambda _: self.calistir())
        self.not_ = QLabel(objectName="ipucu")
        for o in (self.kutu, self.liste, self.not_):
            d.addWidget(o)
        self.setFixedWidth(min(EN, ebeveyn.width() - 40))
        self._suz("")

    def paintEvent(self, _):
        # saydam pencerede Qt stil dosyasındaki zemini kendisi çizmez; çizilmezse arkası yazıların içinden görünür
        o = QStyleOption()
        o.initFrom(self)
        self.style().drawPrimitive(QStyle.PE_Widget, o, QPainter(self), self)

    def ac(self):
        p = self.parentWidget()
        q = p.mapToGlobal(p.rect().topLeft())
        self.move(q.x() + (p.width() - self.width()) // 2, q.y() + min(110, p.height() // 8))
        self.show()
        self.kutu.setFocus()

    def _suz(self, metin):
        L = ara(self.komutlar, metin) if metin.strip() else self.oneri
        self.liste.clear()
        for k in L[:COK]:
            o = QListWidgetItem(self.liste)
            o.setData(Qt.UserRole, k)
            o.setData(Qt.AccessibleTextRole, f"{k.ad}, {k.yer}")
            if not k.acik:
                o.setToolTip("Bu komut şu an kapalı: önce açık bir iş ya da seçim gerekir.")
        self.liste.setCurrentRow(0)
        self.liste.setFixedHeight(SATIR * min(GORUNEN, max(1, self.liste.count())) + 4)
        self.not_.setText("Yukarı ve aşağı oklarla gez, Enter ile çalıştır." if L else "Bulunamadı. Daha kısa yazmayı dene.")
        self.adjustSize()

    def eventFilter(self, o, e):
        if e.type() == QEvent.KeyPress:
            adim = {Qt.Key_Down: 1, Qt.Key_Up: -1, Qt.Key_PageDown: GORUNEN, Qt.Key_PageUp: -GORUNEN}.get(e.key())
            if adim and self.liste.count():
                n, r = self.liste.count(), self.liste.currentRow() + adim
                self.liste.setCurrentRow(r % n if abs(adim) == 1 else min(max(r, 0), n - 1))
                return True
            if e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.calistir()
                return True
            if e.key() == Qt.Key_K and e.modifiers() == Qt.ControlModifier:
                self.close()
                return True
        return super().eventFilter(o, e)

    def calistir(self):
        o = self.liste.currentItem()
        k = o.data(Qt.UserRole) if o else None
        if not k or not k.acik:
            return
        self.close()
        QTimer.singleShot(0, k.islev)  # kutu kapansın, odak pencereye dönsün
