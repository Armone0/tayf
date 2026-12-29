# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Hazır şablonlar ve şablon seçme penceresi. Katman Stüdyosu, Çizim ve Sayfa kullanır."""
from pathlib import Path

from PyQt5.QtCore import QPointF, QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPixmap, QTransform
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QMessageBox, QVBoxLayout

import dil
import ikon
from katman import Katman, bos, katmanlari_ciz, sekil_katmani, vektor_katmani, yoldan
from sayfa import BILGI, KUTU, NUMARA, Metin, sayfa_katmanlari

KUCUK = 200
METIN = ("Buraya kendi yazını yaz. Bu metin yalnızca yerini gösterir; çift tıklayıp değiştirebilirsin. "
         "Uzun yazılar kutunun genişliğinde kendiliğinden alt satıra geçer. ") * 3


def _kutu(ad, x0, y0, x1, y1, renk, tur="dikdortgen", kalinlik=6, dolu=True, gecis=None, aci=90):
    k = sekil_katmani(ad, tur, QPointF(x0, y0), QPointF(x1, y1), kalinlik, dolu, QColor(renk))
    if gecis:
        k.vektor["gecis"] = {"renk": gecis, "aci": aci, "daire": False}
    k.kilit = ad in ("Zemin", "Kapak zemini")  # Çizim ve Sayfa'da yazı seçerken altından kaymasın
    return k


def _ikon(ad, x, y, boy, renk):
    """Ortası (x, y) olan ikon."""
    r = ikon.yol(ad).boundingRect()
    o = boy / max(r.width(), r.height())
    yollar = yoldan(QTransform().translate(x, y).scale(o, o).translate(-r.center().x(), -r.center().y()).map(ikon.yol(ad)))
    for y in yollar:
        y["kapali"] = True
    return vektor_katmani(ad, yollar, renk, None, 6)


def _yazi(metin, x, y, boy, renk, kalin=False, sinif=Katman, **ek):
    metin = metin if metin == NUMARA else dil.c(metin)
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


def _indirim():
    return 1080, 1080, [_kutu("Zemin", 0, 0, 1080, 1080, "#ff5f6d", gecis="#ffc371", aci=45),
                        _yazi("BÜYÜK İNDİRİM", 540, 220, 74, "#ffffff", True, harf=20), _yazi("%50", 540, 500, 400, "#ffffff", True),
                        _kutu("Düğme", 290, 800, 790, 920, "#ffffff"), _yazi("Hemen incele", 540, 860, 54, "#ff5f6d", True)]


def _uygulama():
    return 1000, 1000, [_kutu("Zemin", 0, 0, 1000, 1000, "#4776e6", gecis="#8e54e9", aci=45), _ikon("Konuşma balonu", 500, 520, 560, "#ffffff"),
                        _ikon("Kalp", 500, 450, 230, "#8e54e9")]


def _kahveci():
    return 1200, 1000, [_ikon("Fincan", 600, 330, 380, "#6f4e37"), _yazi("KAHVE EVİ", 600, 680, 130, "#6f4e37", True, harf=15),
                        _yazi("her sabah taze", 600, 830, 58, "#a47551", harf=30)]


def _rozet():
    return 1000, 1000, [_kutu("Dış daire", 100, 100, 900, 900, "#1d3557", "elips"), _kutu("İç halka", 150, 150, 850, 850, "#f1faee", "elips", 10, False),
                        _yazi("MARKA ADI", 500, 500, 92, "#f1faee", True), _kutu("Üst çizgi", 300, 400, 700, 408, "#e63946"),
                        _kutu("Alt çizgi", 300, 592, 700, 600, "#e63946"), _yazi("2026", 500, 690, 60, "#f1faee")]


def _amblem():
    return 1600, 600, [_kutu("Kare", 120, 150, 420, 450, "#2a9d8f"), _kutu("Daire", 195, 225, 345, 375, "#ffffff", "elips"),
                       _yazi("Marka", 850, 260, 200, "#264653", True), _yazi("ne yaptığını anlatan söz", 850, 410, 60, "#2a9d8f")]


def _kutulu(metin, x, y, en, yuk, boy, renk="#222222", kalin=False, hiza="sol", **ek):
    """Sol üst köşesi verilen, satırlarını kendisi atlayan yazı."""
    return _yazi(metin, x + en / 2, y + yuk / 2, boy, renk, kalin, Metin, **{**KUTU, "en": en, "yuk": yuk, "hiza": hiza, **ek})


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


def _menu():
    b = {**BILGI, "w": 1748, "h": 2480}  # A5
    satir = "Ürün adı\nÜrün adı\nÜrün adı\nÜrün adı"
    s = [_kutu("Zemin", -40, -40, 1788, 2520, "#fdf6ec"), _ikon("Fincan", 874, 270, 230, "#7f5539"),
         _kutulu("MENÜ", 177, 420, 1394, 300, 190, "#7f5539", True, "orta", harf=20)]
    for i, baslik in enumerate(("İçecekler", "Tatlılar")):
        y = 780 + i * 780
        s += [_kutulu(baslik, 177, y, 1394, 130, 86, "#7f5539", True), _kutu("Çizgi", 177, y + 140, 1571, y + 146, "#ddb892"),
              _kutulu(satir, 177, y + 180, 1000, 480, 62, "#3b2a1f"), _kutulu("00 TL\n00 TL\n00 TL\n00 TL", 1177, y + 180, 394, 480, 62, "#3b2a1f", hiza="sag")]
    return {"bilgi": b, "ana": [], "sayfalar": [s]}


def _ozgecmis():
    x, en = 900, 1403
    s = [_kutu("Zemin", -40, -40, 780, 3548, "#22223b", gecis="#4a4e69"), _kutu("Fotoğraf yeri", 140, 200, 640, 700, "#c9ada7", "elips"),
         _kutulu("İletişim", 110, 820, 580, 110, 70, "#ffffff", True)]
    for i, (ad, metin) in enumerate((("Telefon", "telefon"), ("Zarf", "e-posta"), ("Konum", "şehir"))):
        s += [_ikon(ad, 145, 1010 + i * 120, 62, "#c9ada7"), _kutulu(metin, 220, 970 + i * 120, 470, 84, 48, "#ffffff")]
    s += [_kutulu("Beceriler", 110, 1420, 580, 110, 70, "#ffffff", True), _kutulu("Birinci beceri\nİkinci beceri\nÜçüncü beceri", 110, 1560, 580, 300, 48, "#ffffff"),
          _kutulu("Ad Soyad", x, 220, en, 230, 160, "#22223b", True), _kutulu("Meslek", x, 450, en, 110, 70, "#9a8c98", harf=10)]
    for i, baslik in enumerate(("Hakkımda", "Deneyim", "Eğitim")):
        y = 700 + i * 880
        s += [_kutulu(baslik, x, y, en, 120, 78, "#22223b", True), _kutu("Çizgi", x, y + 130, x + en, y + 136, "#c9ada7"),
              _kutulu(METIN, x, y + 180, en, 620, 46)]
    return {"bilgi": {**BILGI, "h": 3508}, "ana": [], "sayfalar": [s]}


def _sertifika():
    b = {**BILGI, "w": 3508, "h": 2480}  # A4 yatay
    return {"bilgi": b, "ana": [], "sayfalar": [[
        _kutu("Zemin", -40, -40, 3548, 2520, "#1d3557", gecis="#457b9d", aci=30), _kutu("Kâğıt", 150, 150, 3358, 2330, "#fffdf7"),
        _kutulu("SERTİFİKA", 300, 340, 2908, 300, 210, "#1d3557", True, "orta", harf=25),
        _kutulu("Bu belge", 300, 740, 2908, 120, 74, "#457b9d", hiza="orta"), _kutulu("Ad Soyad", 300, 900, 2908, 330, 230, "#1d3557", True, "orta"),
        _kutulu("adına, etkinliğe katıldığı için verilmiştir.", 300, 1280, 2908, 130, 78, "#457b9d", hiza="orta"),
        _ikon("Rozet", 1754, 1800, 380, "#e9c46a"), _ikon("Yıldız", 1754, 1800, 190, "#fffdf7"),
        _kutulu("Tarih", 400, 1960, 900, 110, 64, "#1d3557", hiza="orta"), _kutulu("İmza", 2208, 1960, 900, 110, 64, "#1d3557", hiza="orta"),
        _kutu("Tarih çizgisi", 400, 1930, 1300, 1936, "#1d3557"), _kutu("İmza çizgisi", 2208, 1930, 3108, 1936, "#1d3557")]]}


# Bölüm numarası -> {ad: üretici}. Sayfa belge sözlüğü, ötekiler (en, boy, katmanlar) döndürür.
HAZIR = {1: {"Duyuru (1080 x 1350)": _duyuru, "Hikâye (1080 x 1920)": _hikaye, "Video kapağı (1280 x 720)": _kapak, "Alıntı (1080 x 1080)": _alinti,
             "İndirim (1080 x 1080)": _indirim},
         2: {"Rozet logo": _rozet, "Amblem ve ad": _amblem, "Uygulama simgesi": _uygulama, "Kahveci logosu": _kahveci},
         3: {"Afiş (A3)": _afis, "Dergi yazısı (A4)": _dergi, "Üçe katlanan broşür (A4)": _brosur, "Kartvizit (85 x 55 mm)": _kartvizit,
             "Menü (A5)": _menu, "Özgeçmiş (A4)": _ozgecmis, "Sertifika (A4 yatay)": _sertifika}}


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
