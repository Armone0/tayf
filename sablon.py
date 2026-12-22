# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Hazır şablonlar ve şablon seçme penceresi. Katman Stüdyosu, Çizim ve Sayfa kullanır."""
from pathlib import Path

from PyQt5.QtCore import QPointF, QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPixmap, QTransform
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QMessageBox, QVBoxLayout

from katman import Katman, bos, katmanlari_ciz, sekil_katmani
from sayfa import BILGI, KUTU, NUMARA, Metin, sayfa_katmanlari

KUCUK = 200
METIN = ("Buraya kendi yazını yaz. Bu metin yalnızca yerini gösterir; çift tıklayıp değiştirebilirsin. "
         "Uzun yazılar kutunun genişliğinde kendiliğinden alt satıra geçer. ") * 3


def _kutu(ad, x0, y0, x1, y1, renk, tur="dikdortgen", kalinlik=6, dolu=True):
    k = sekil_katmani(ad, tur, QPointF(x0, y0), QPointF(x1, y1), kalinlik, dolu, QColor(renk))
    k.kilit = ad in ("Zemin", "Kapak zemini")  # Çizim ve Sayfa'da yazı seçerken altından kaymasın
    return k


def _yazi(metin, x, y, boy, renk, kalin=False, sinif=Katman, **ek):
    return sinif(metin.split("\n")[0][:24], x, y,
                 yazi={"metin": metin, "font": "Segoe UI", "boy": boy, "renk": renk, "kalin": kalin, "italik": False, **ek})


def _duyuru():
    return 1080, 1350, [_kutu("Zemin", 0, 0, 1080, 1350, "#14213d"), _kutu("Şerit", 90, 300, 210, 314, "#fca311"),
                        _yazi("BÜYÜK\nDUYURU", 540, 520, 170, "#ffffff", True), _yazi("Kısa açıklaman burada dursun", 540, 800, 52, "#e5e5e5"),
                        _kutu("Düğme", 290, 1010, 790, 1140, "#fca311"), _yazi("12 Ocak · 20.00", 540, 1075, 54, "#14213d", True)]


def _hikaye():
    return 1080, 1920, [_kutu("Zemin", 0, 0, 1080, 1920, "#f4ede4"), _kutu("Daire", 140, 330, 940, 1130, "#e07a5f", "elips"),
                        _yazi("YENİ", 540, 730, 230, "#ffffff", True), _yazi("Bugün başladı", 540, 1320, 100, "#3d405b", True),
                        _yazi("Ayrıntılar profilde", 540, 1450, 54, "#3d405b")]


def _kapak():
    return 1280, 720, [_kutu("Zemin", 0, 0, 1280, 720, "#101418"), _kutu("Renkli alan", 0, 0, 40, 720, "#ff4d4d"),
                       _yazi("VİDEO\nBAŞLIĞI", 430, 320, 150, "#ffffff", True), _yazi("kısa alt başlık", 330, 580, 56, "#ffd166"),
                       _kutu("Fotoğraf yeri", 800, 120, 1200, 600, "#2b323a")]


def _alinti():
    return 1080, 1080, [_kutu("Zemin", 0, 0, 1080, 1080, "#264653"), _yazi("“", 540, 300, 360, "#e9c46a", True),
                        _yazi("Söylemek istediğin\nsöz burada dursun.", 540, 560, 84, "#ffffff"),
                        _kutu("Çizgi", 460, 760, 620, 768, "#e9c46a"), _yazi("Söyleyen kişi", 540, 850, 46, "#e9c46a")]


def _rozet():
    return 1000, 1000, [_kutu("Dış daire", 100, 100, 900, 900, "#1d3557", "elips"), _kutu("İç halka", 150, 150, 850, 850, "#f1faee", "elips", 10, False),
                        _yazi("MARKA ADI", 500, 500, 92, "#f1faee", True), _kutu("Üst çizgi", 300, 400, 700, 408, "#e63946"),
                        _kutu("Alt çizgi", 300, 592, 700, 600, "#e63946"), _yazi("2026", 500, 690, 60, "#f1faee")]


def _amblem():
    return 1600, 600, [_kutu("Kare", 120, 150, 420, 450, "#2a9d8f"), _kutu("Daire", 195, 225, 345, 375, "#ffffff", "elips"),
                       _yazi("Marka", 850, 260, 200, "#264653", True), _yazi("ne yaptığını anlatan söz", 850, 410, 60, "#2a9d8f")]


def _kutulu(metin, x, y, en, yuk, boy, renk="#222222", kalin=False, hiza="sol"):
    """Sol üst köşesi verilen, satırlarını kendisi atlayan yazı."""
    return _yazi(metin, x + en / 2, y + yuk / 2, boy, renk, kalin, Metin, **{**KUTU, "en": en, "yuk": yuk, "hiza": hiza})


def _afis():
    b = {**BILGI, "w": 3508, "h": 4961}  # A3
    return {"bilgi": b, "ana": [], "sayfalar": [[
        _kutu("Zemin", -40, -40, 3548, 5001, "#f2e9e4"), _kutu("Daire", 854, 700, 2654, 2500, "#c9184a", "elips"),
        _kutulu("ETKİNLİK ADI", 200, 2740, 3108, 600, 400, "#22223b", True, "orta"),
        _kutulu("Kısa bir tanıtım cümlesi", 200, 3380, 3108, 260, 170, "#22223b", False, "orta"),
        _kutulu("12 Ocak Cumartesi · 20.00\nMekân adı, şehir", 200, 4150, 3108, 480, 150, "#4a4e69", True, "orta")]]}


def _dergi():
    b = {**BILGI, "sutun": 2}
    kenar, sutun, x2 = 177, 1033, 1270  # 15 mm kenar, 5 mm sütun arası
    ana = [_kutu("Üst çizgi", kenar, 150, 2480 - kenar, 156, "#c9184a"), _yazi(NUMARA, 1240, 3420, 50, "#222222", sinif=Metin)]
    ilk = [_kutulu("Yazının başlığı", kenar, 220, 2126, 310, 200, "#22223b", True),
           _kutu("Fotoğraf yeri", kenar, 560, 2480 - kenar, 1760, "#d9d9d9"),
           _kutulu(METIN * 2, kenar, 1840, sutun, 1480, 44), _kutulu(METIN * 2, x2, 1840, sutun, 1480, 44)]
    iki = [_kutulu(METIN * 3, kenar, 260, sutun, 3000, 44), _kutu("Fotoğraf yeri", x2, 260, 2480 - kenar, 1560, "#d9d9d9"),
           _kutulu(METIN * 2, x2, 1660, sutun, 1600, 44)]
    return {"bilgi": b, "ana": ana, "sayfalar": [ilk, iki]}


def _brosur():
    b = {**BILGI, "w": 3508, "h": 2480, "sutun": 3, "kenar": 10.0, "aralik": 20.0}  # A4 yatay, katlama yeri aralığın ortası
    kenar, en, adim = 118, 933, 1169

    def panel(i, baslik, renk="#22223b"):
        x = kenar + i * adim
        return [_kutulu(baslik, x, 250, en, 150, 100, renk, True), _kutulu(METIN, x, 460, en, 1500, 52)]
    kapak = [_kutu("Kapak zemini", 2339, -40, 3548, 2520, "#2a9d8f"),
             _kutulu("BROŞÜR\nBAŞLIĞI", kenar + 2 * adim, 860, en, 520, 160, "#ffffff", True, "orta"),
             _kutulu("Kısa tanıtım", kenar + 2 * adim, 1400, en, 120, 70, "#ffffff", False, "orta")]
    return {"bilgi": b, "ana": [], "sayfalar": [panel(0, "Biz kimiz") + panel(1, "İletişim") + kapak,
                                                [k for i, a in enumerate(("Birinci konu", "İkinci konu", "Üçüncü konu")) for k in panel(i, a)]]}


def _kartvizit():
    b = {**BILGI, "w": 1004, "h": 650, "kenar": 5.0}  # 85 x 55 mm
    return {"bilgi": b, "ana": [], "sayfalar": [
        [_kutu("Zemin", -40, -40, 1044, 690, "#22223b"), _kutulu("Marka", 59, 230, 886, 190, 130, "#ffffff", True, "orta")],
        [_kutu("Şerit", -40, -40, 40, 690, "#c9184a"), _kutulu("Ad Soyad", 100, 120, 840, 110, 76, "#22223b", True),
         _kutulu("Görev", 100, 230, 840, 70, 42, "#4a4e69"), _kutulu("telefon\ne-posta\nadres", 100, 380, 840, 190, 38)]]}


# Bölüm numarası -> {ad: üretici}. Sayfa belge sözlüğü, ötekiler (en, boy, katmanlar) döndürür.
HAZIR = {1: {"Duyuru (1080 x 1350)": _duyuru, "Hikâye (1080 x 1920)": _hikaye, "Video kapağı (1280 x 720)": _kapak, "Alıntı (1080 x 1080)": _alinti},
         2: {"Rozet logo": _rozet, "Amblem ve ad": _amblem},
         3: {"Afiş (A3)": _afis, "Dergi yazısı (A4)": _dergi, "Üçe katlanan broşür (A4)": _brosur, "Kartvizit (85 x 55 mm)": _kartvizit}}


def kucuk_resim(w, h, katmanlar):
    o = min(KUCUK / w, KUCUK / h)
    im = bos(max(1, round(w * o)), max(1, round(h * o)))
    katmanlari_ciz(im, katmanlar, QTransform.fromScale(o, o), None, lambda k: o)
    return im


class SablonPenceresi(QDialog):
    """Seçilen şablon: secilen = (ad, üretici ya da dosya yolu)."""

    def __init__(self, ebeveyn, bolum, klasor, uzanti):
        super().__init__(ebeveyn)
        self.setWindowTitle("Şablondan yeni")
        self.resize(760, 560)
        self.secilen = None
        self.liste = QListWidget()
        self.liste.setAccessibleName("Şablonlar")
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setResizeMode(QListWidget.Adjust)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setIconSize(QSize(KUCUK, KUCUK))
        self.liste.setGridSize(QSize(KUCUK + 24, KUCUK + 44))
        self.liste.setWordWrap(True)
        for ad, uret in HAZIR[bolum].items():
            b = uret()
            self._ekle(ad, uret, kucuk_resim(*(b if bolum != 3 else (b["bilgi"]["w"], b["bilgi"]["h"], sayfa_katmanlari(b["ana"], b["sayfalar"][0], 1)))))
        for yol in sorted(klasor.glob(f"*{uzanti}")):
            self._ekle(yol.stem, yol, QImage(str(yol.with_suffix(".png"))))
        d = QVBoxLayout(self)
        d.addWidget(QLabel("Açılan şablon yeni bir iştir; şablonun kendisi değişmez."))
        d.addWidget(self.liste)
        k = QDialogButtonBox()
        self.ac = k.addButton("Aç", QDialogButtonBox.AcceptRole)
        k.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        self.sil_dugme = k.addButton("Şablonu sil", QDialogButtonBox.ResetRole)
        self.sil_dugme.clicked.connect(self.sil)
        k.accepted.connect(self.sec)
        k.rejected.connect(self.reject)
        d.addWidget(k)
        self.liste.currentItemChanged.connect(lambda o, _: self.sil_dugme.setEnabled(bool(o) and isinstance(o.data(Qt.UserRole), Path)))
        self.liste.itemDoubleClicked.connect(lambda _: self.sec())
        self.liste.setCurrentRow(0)

    def _ekle(self, ad, kaynak, im):
        zemin = QPixmap(KUCUK, KUCUK)
        zemin.fill(Qt.transparent)
        if not im.isNull():
            c = QPainter(zemin)
            x, y = (KUCUK - im.width()) // 2, (KUCUK - im.height()) // 2
            c.fillRect(x, y, im.width(), im.height(), Qt.white)  # saydam zeminli şablondaki koyu yazı görünsün
            c.drawImage(x, y, im)
            c.end()
        simge = QIcon(zemin)
        simge.addPixmap(zemin, QIcon.Selected)  # Qt seçilince resmi maviye boyamasın
        o = QListWidgetItem(simge, ad)
        o.setData(Qt.UserRole, kaynak)
        self.liste.addItem(o)

    def sec(self):
        o = self.liste.currentItem()
        if o:
            self.secilen = o.text(), o.data(Qt.UserRole)
            self.accept()

    def sil(self):
        o = self.liste.currentItem()
        if QMessageBox.question(self, "Şablonu sil", f'"{o.text()}" şablonu silinsin mi? Geri alınamaz.') != QMessageBox.Yes:
            return
        yol = o.data(Qt.UserRole)
        try:
            yol.unlink(missing_ok=True)
            yol.with_suffix(".png").unlink(missing_ok=True)
        except OSError as e:
            QMessageBox.warning(self, "Silinemedi", e.strerror or str(e))
            return
        self.liste.takeItem(self.liste.row(o))
