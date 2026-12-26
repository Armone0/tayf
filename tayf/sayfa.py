# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Sayfa bölümü: çok sayfalı belge, ana sayfa, kılavuzlar, metin kutusu ve PDF. Katman ve geçmiş altyapısı stüdyoyla ortaktır."""
import io
import json
import math
import zipfile
from pathlib import Path

from PyQt5.QtCore import QBuffer, QMarginsF, QPointF, QRectF, QSize, QSizeF, Qt
from PyQt5.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QIcon, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen, QPixmap,
                         QTextLayout, QTextOption, QTransform)
from PyQt5.QtWidgets import (QAction, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout,
                             QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QSpinBox,
                             QVBoxLayout, QWidget)

import dosya
import tema
from duzen import DuzenStudyo, DuzenTuvali
from katman import HIZALAR, KARISIM, Katman, YaziPenceresi, birlestir, bos, katmanlari_ciz, kirpma_gizli, proje_bayt, proje_oku, yol_kirpmasi
from onizle import Onizleme
from parcalar import Kaydirici, KartCizer, ayrac, kart

# ad: (birim, en, boy, dpi). Baskı boyları mm'dir, piksel karşılığı dpi'ye göre bulunur.
BOYUTLAR = {"A4 (210 x 297 mm)": ("mm", 210, 297, 300), "A5 (148 x 210 mm)": ("mm", 148, 210, 300),
            "Kare (1080 x 1080)": ("px", 1080, 1080, 96), "Dikey gönderi (1080 x 1350)": ("px", 1080, 1350, 96),
            "Hikâye (1080 x 1920)": ("px", 1080, 1920, 96)}
SINIR = {"w": (1, 30000), "h": (1, 30000), "dpi": (30, 1200), "kenar": (0, 500), "sutun": (1, 12), "aralik": (0, 200), "tasma": (0, 50)}
EK_SINIR = {"sure": (0.5, 60), "gecis": (0, 2)}  # Umay'ın hareketli tasarımı: sayfanın saniyesi, sayfa geçişi (hareket.GECISLER); olmayabilir
BILGI = {"w": 2480, "h": 3508, "dpi": 300, "kenar": 15.0, "sutun": 1, "aralik": 5.0, "tasma": 3.0}  # kenar, aralik, tasma: mm
EN_COK = 500  # belgedeki sayfa
NUMARA = "{sayfa}"
HIZA = dict(zip(HIZALAR, ((Qt.AlignLeft, "Sola yasla"), (Qt.AlignHCenter, "Ortala"), (Qt.AlignRight, "Sağa yasla"),
                          (Qt.AlignJustify, "İki yana yasla"))))
KUTU = {"en": 0, "yuk": 0, "aralik": 120, "hiza": "sol"}


def px(bilgi, mm):
    return mm / 25.4 * bilgi["dpi"]


def sutunlar(bilgi):
    """Sütunların (sol, sağ) kenarları, piksel. Kenar boşluğu sayfaya sığmıyorsa boş."""
    kenar, ara, n = px(bilgi, bilgi["kenar"]), px(bilgi, bilgi["aralik"]), bilgi["sutun"]
    en = (bilgi["w"] - 2 * kenar - ara * (n - 1)) / n
    return [(kenar + i * (en + ara), kenar + i * (en + ara) + en) for i in range(n)] if en > 0 else []


class Metin(Katman):
    """Yazı katmanı. yazi'da "en" varsa metin o genişlikte kendisi satır atlar; "yuk"a sığmayan satırlar görünmez."""
    harfler = None  # hareketli yazıda (Daktilo) o an görünen harf sayısı

    def _font(self):
        f = super()._font()
        f.setHintingPreference(QFont.PreferFullHinting)  # öteki yolda (DirectWrite) Qt, PDF'e harfleri yanlış boyda yazıyor
        return f

    def kutulu(self):
        return bool(self.yazi and self.yazi.get("en") and not self.yazi.get("kavis"))

    def duzen(self):
        """(sığan satırlar, bütün metnin yüksekliği, taştı mı)"""
        if "duzen" not in self._kucuk:
            y, f = self.yazi, self._font()
            olcu, ust, satirlar, duzenler = QFontMetricsF(f), 0.0, [], []
            secenek = QTextOption(HIZA[y["hiza"]][0])
            secenek.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
            for parca in y["metin"].split("\n"):
                d = QTextLayout(parca, f)
                d.setTextOption(secenek)
                d.beginLayout()
                while (s := d.createLine()).isValid():
                    s.setLineWidth(y["en"])
                    s.setPosition(QPointF(0, ust))
                    satirlar.append((s, ust + olcu.height()))
                    ust += olcu.height() * y["aralik"] / 100
                d.endLayout()
                duzenler.append(d)  # satırlar düzen yaşadıkça geçerli
            sigan = [s for s, alt in satirlar if alt <= y["yuk"] + 0.5]
            self._kucuk["duzen"] = sigan, satirlar[-1][1], len(sigan) < len(satirlar), duzenler
        return self._kucuk["duzen"][:3]

    def tasti(self):
        return self.kutulu() and self.duzen()[2]

    def boyut(self):
        if not self.kutulu():
            return super().boyut()
        return self.yazi["en"] + 2 * self._pay(), self.yazi["yuk"] + 2 * self._pay()

    def _yazi_yolu(self):
        if not self.kutulu():
            return super()._yazi_yolu()
        yol, kalan = QPainterPath(), math.inf if self.harfler is None else self.harfler
        yol.setFillRule(Qt.WindingFill)
        for s in self.duzen()[0]:
            for g in s.glyphRuns():
                f = g.rawFont()
                for i, q in zip(g.glyphIndexes(), g.positions()):
                    harf = f.pathForGlyph(i)
                    if not harf.isEmpty():  # boşluk sayılmaz
                        kalan -= 1
                        if kalan < 0:
                            return yol
                    yol.addPath(harf.translated(q + QPointF(self._pay(), self._pay())))
        return yol

    def _satir_kutulari(self):
        if not self.kutulu():
            return super()._satir_kutulari()
        return [r.translated(self._pay(), self._pay()) for s in self.duzen()[0] if (r := s.naturalTextRect()).width() > 0]

    def ciz(self, c, ekran_orani=1.0):
        y, kutulu = self.yazi, self.kutulu()
        ozel = y and (self._pay() or y.get("kavis"))  # tuvalde görüntü olarak çizilir
        # PDF'te kenarlı ve kavisli yazı da vektör kalır; gölge bulanık, yarı saydam kenar ise üst üste bindiği için resim olur
        vektor = ozel and isinstance(c.device(), QPdfWriter) and not y.get("golge") and not y.get("efekt") and (self.opaklik == 1 or not y.get("kenar"))
        if not vektor and (ozel or not kutulu):
            super().ciz(c, ekran_orani)
            return
        c.save()
        c.setTransform(self.matris(), True)
        c.setOpacity(self.opaklik)
        c.setCompositionMode(KARISIM[self.karisim])
        if vektor:
            yol = self._yazi_yolu()
            if y.get("kenar"):
                c.strokePath(yol, QPen(QColor(y["kenar_renk"]), 2 * y["kenar"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.fillPath(yol, QColor(y["renk"]))
        elif self.harfler is not None:
            c.fillPath(self._yazi_yolu(), QColor(y["renk"]))
        else:
            c.setPen(QColor(y["renk"]))
            for s in self.duzen()[0]:
                s.draw(c, QPointF(0, 0))
        c.restore()


def sayfa_katmanlari(ana, sayfa, no):
    """Sayfada görünenler: önce ana sayfa (numarası yazılmış), üstünde sayfanın kendisi."""
    alt = []
    for k in ana:
        if k.yazi and NUMARA in k.yazi["metin"]:
            k = k.kopya()
            k.yazi["metin"] = k.yazi["metin"].replace(NUMARA, str(no))
            k.degisti()
        alt.append(k)
    return alt + sayfa


# ---------- belge dosyası (.tsf) ----------

def belge_yaz(yol, belge):
    """Zip: belge.json ile her dolu sayfa için bir .fdk. Boş sayfanın dosyası olmaz."""
    b, t = belge["bilgi"], io.BytesIO()
    with zipfile.ZipFile(t, "w") as z:
        for ad, katmanlar in [("ana", belge["ana"]), *((str(i), s) for i, s in enumerate(belge["sayfalar"]))]:
            if katmanlar:
                z.writestr(f"{ad}.fdk", proje_bayt(b["w"], b["h"], katmanlar))
        z.writestr("belge.json", json.dumps({"surum": 1, "bilgi": b, "ana": bool(belge["ana"]), "sayfalar": [bool(s) for s in belge["sayfalar"]]}))
    dosya.bayt_yaz(yol, t.getbuffer())


def belge_oku(yol):
    try:
        with zipfile.ZipFile(yol) as z:
            d = json.loads(z.read("belge.json"))
            if d["surum"] != 1:
                raise ValueError("belge daha yeni bir Tayf sürümüyle kaydedilmiş")
            bilgi = {}
            for a, (az, cok) in SINIR.items():
                v = d["bilgi"][a]
                if type(v) not in (int, float) or not az <= v <= cok:  # NaN da burada elenir
                    raise ValueError(f"belge ayarı geçersiz: {a}")
                bilgi[a] = type(BILGI[a])(v)
            for a, (az, cok) in EK_SINIR.items():
                v = d["bilgi"].get(a)
                if type(v) in (int, float) and az <= v <= cok:
                    bilgi[a] = int(v) if a == "gecis" else float(v)
            dolu = d["sayfalar"]
            if not isinstance(dolu, list) or not 1 <= len(dolu) <= EN_COK:
                raise ValueError("sayfa sayısı geçersiz")

            def oku(ad, var):
                if not var:
                    return []
                w, h, katmanlar = proje_oku(io.BytesIO(z.read(f"{ad}.fdk")), Metin)
                if (w, h) != (bilgi["w"], bilgi["h"]):
                    raise ValueError("sayfa boyutları uyuşmuyor")
                return katmanlar
            return {"bilgi": bilgi, "ana": oku("ana", d["ana"]), "sayfalar": [oku(i, v) for i, v in enumerate(dolu)]}
    except (zipfile.BadZipFile, KeyError, TypeError, ValueError) as e:
        raise ValueError(f"Belge okunamadı: {e}") from e


def pdf_yaz(yol, belge, tasma=False):
    """Bütün sayfaları gerçek boyunda PDF'e yazar; yazı ve şekiller vektör kalır. tasma: kesim payı da sayfaya katılır."""
    b = belge["bilgi"]
    t = px(b, b["tasma"]) if tasma else 0
    w, h = b["w"] + 2 * t, b["h"] + 2 * t
    tampon = QBuffer()
    tampon.open(QBuffer.WriteOnly)
    y = QPdfWriter(tampon)
    y.setCreator("Tayf")
    y.setResolution(b["dpi"])
    # shortcut: Qt sayfayı tam punto (0,35 mm) yazar ve kesim çizgisi (TrimBox) koymaz, matbaa isterse PDF'e sonradan eklenir
    y.setPageSize(QPageSize(QSizeF(w, h) * 72 / b["dpi"], QPageSize.Point, "", QPageSize.ExactMatch))
    y.setPageMargins(QMarginsF(0, 0, 0, 0))
    kagit, c = y.pageLayout().fullRectPoints(), QPainter()
    if not c.begin(y):
        raise OSError("PDF oluşturulamadı.")
    for i, sayfa in enumerate(belge["sayfalar"]):
        if i:
            y.newPage()
        c.save()
        c.scale(kagit.width() * b["dpi"] / 72 / w, kagit.height() * b["dpi"] / 72 / h)
        c.translate(t, t)
        katmanlar = sayfa_katmanlari(belge["ana"], sayfa, i + 1)
        # shortcut: Qt'nin PDF'i karışım modu ve yumuşak kırpma bilmez; öyle bir katman ve altındakiler belge çözünürlüğünde tek resim olur
        n = max((j + 1 for j, k in enumerate(katmanlar) if k.gorunur and (k.ayar or k.stil or k.kirp and yol_kirpmasi(katmanlar, j) is None or k.karisim != "Normal")), default=0)
        if n:
            im = bos(math.ceil(w), math.ceil(h))
            if any(k.gorunur and k.karisim != "Normal" for k in katmanlar[:n]):
                im.fill(Qt.white)  # ekrandaki gibi kâğıtla karışsın
            katmanlari_ciz(im, katmanlar[:n], QTransform().translate(t, t))
            c.drawImage(QPointF(-t, -t), im)
        for j, k in enumerate(katmanlar[n:], n):
            if k.gorunur and not kirpma_gizli(katmanlar, j):
                c.save()
                if k.kirp:
                    c.setClipPath(yol_kirpmasi(katmanlar, j))
                k.ciz(c, max(1, 300 / b["dpi"]))
                c.restore()
        c.restore()
    c.end()
    dosya.bayt_yaz(yol, bytes(tampon.data()))


# ---------- tuval ----------

class SayfaTuvali(DuzenTuvali):
    en_az = 0

    def __init__(self):
        super().__init__()
        self.kareli = QBrush(Qt.white)  # kâğıt
        self.altlik, self.bilgi, self.karsi = [], BILGI, None

    def alan(self):
        t = px(self.bilgi, self.bilgi["tasma"])
        return QRectF(-t, -t, self.w + 2 * t, self.h + 2 * t)

    def cizilecek(self):
        return self.altlik + self.katmanlar

    def mousePressEvent(self, e):
        q = self.tuvale(e.localPos()) if self.w else None
        if q and self.arac == "damlalik" and e.button() == Qt.LeftButton:  # kâğıt ve ana sayfa da görünen renktir
            im = bos(1, 1)
            im.fill(Qt.white)
            katmanlari_ciz(im, self.cizilecek(), QTransform().translate(-math.floor(q.x()), -math.floor(q.y())))
            self.renk_alindi.emit(im.pixelColor(0, 0))
            return
        super().mousePressEvent(e)
        k = self.tutulan
        if self.tut == "boyut" and not self.toplu and isinstance(k, Metin) and k.kutulu():
            w, h = k.boyut()
            koseler = [k.matris().map(QPointF(x, y)) for x in (0, w) for y in (0, h)]
            self.karsi = max(koseler, key=lambda n: math.hypot(n.x() - q.x(), n.y() - q.y()))
            fark = 2 * QPointF(k.x, k.y) - self.karsi - q  # ekrandan taşan kutunun tutamacı gerçek köşesinden uzakta durur
            self.tutus = fark if fark.manhattanLength() * self.olcek() > 20 else QPointF()

    def mouseMoveEvent(self, e):
        k = self.tutulan
        if not (self.tut == "boyut" and not self.toplu and isinstance(k, Metin) and k.kutulu()):
            super().mouseMoveEvent(e)
            return
        # Metin kutusunun köşesi yazıyı büyütmez, kutuyu genişletir; karşı köşe yerinde kalır.
        T = QTransform().rotate(k.aci).scale(k.olcek, k.olcek)
        d, pay, boy = T.inverted()[0].map(self.tuvale(e.localPos()) + self.tutus - self.karsi), 2 * k._pay(), k.yazi["boy"]
        en, yuk = min(max(abs(d.x()) - pay, boy), 30000), min(max(abs(d.y()) - pay, boy), 30000)
        k.yazi.update(en=en, yuk=yuk)
        k.degisti()
        orta = self.karsi + T.map(QPointF(math.copysign(en + pay, d.x()), math.copysign(yuk + pay, d.y())) / 2)
        k.x, k.y = orta.x(), orta.y()
        self.update()

    def paintEvent(self, e):
        if not self.w:
            QPainter(self).fillRect(self.rect(), QColor(tema.TUVAL))
            return
        super().paintEvent(e)

    def ust_ciz(self, c, T):
        b = self.bilgi
        kenar = px(b, b["kenar"])
        self._tasanlari_ciz(c, T)
        if b["tasma"]:
            c.setPen(QPen(QColor("#e5484d"), 1))
            c.drawRect(T.mapRect(self.alan()))
            c.setPen(QPen(QColor("#5a5a5a"), 1))
            c.drawRect(T.mapRect(QRectF(0, 0, self.w, self.h)))
        c.setPen(QPen(QColor("#4a90d9"), 1, Qt.DashLine))
        for sol, sag in sutunlar(b):
            if self.h > 2 * kenar:
                c.drawRect(T.mapRect(QRectF(sol, kenar, sag - sol, self.h - 2 * kenar)))

    def _tasanlari_ciz(self, c, T):
        for k in self.cizilecek():
            if k.gorunur and isinstance(k, Metin) and k.tasti():
                w, h = k.boyut()
                q = (k.matris() * T).map(QPointF(w, h))
                r = QRectF(q.x() - 9, q.y() - 9, 18, 18)
                c.fillRect(r, QColor("#e5484d"))
                c.setPen(QPen(Qt.white, 2))
                c.drawText(r, Qt.AlignCenter, "+")


class BelgePenceresi(QDialog):
    """Yeni belge ve belge ayarları."""

    def __init__(self, ebeveyn, baslik, bilgi):
        super().__init__(ebeveyn)
        self.setWindowTitle(baslik)
        self.boyut, self.olcu = QComboBox(), QLabel()
        self.boyut.addItems([*BOYUTLAR, "Özel"])
        self.k, f = {}, QFormLayout(self)
        f.addRow("Sayfa boyutu", self.boyut)
        for a, ad in (("w", "Genişlik (px)"), ("h", "Yükseklik (px)"), ("dpi", "Çözünürlük (dpi)"), ("kenar", "Kenar boşluğu (mm)"),
                      ("sutun", "Sütun"), ("aralik", "Sütun arası (mm)"), ("tasma", "Taşma payı (mm)")):
            o = self.k[a] = QDoubleSpinBox() if isinstance(BILGI[a], float) else QSpinBox()
            o.setRange(*SINIR[a])
            o.setValue(bilgi[a])
            f.addRow(ad, o)
            if a == "dpi":
                f.addRow("Basılı boyut", self.olcu)
        self.k["w"].setMinimum(50)
        self.k["h"].setMinimum(50)
        self.k["tasma"].setToolTip("Kâğıt kesilirken kenarda beyaz kalmasın diye sayfanın dışına taşan pay. Baskıda çoğunlukla 3 mm.")
        self.boyut.setCurrentText(next((ad for ad in BOYUTLAR if self._px(ad, bilgi["dpi"]) == (bilgi["w"], bilgi["h"])), "Özel"))
        self.boyut.currentTextChanged.connect(lambda ad: ad in BOYUTLAR and self.k["dpi"].setValue(BOYUTLAR[ad][3]))
        self.boyut.currentTextChanged.connect(self._goster)
        for a in ("w", "h", "dpi"):
            self.k[a].valueChanged.connect(self._goster)
        d = QDialogButtonBox()
        d.addButton("Tamam", QDialogButtonBox.AcceptRole)
        d.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        d.accepted.connect(self.accept)
        d.rejected.connect(self.reject)
        f.addRow(d)
        self._goster()

    @staticmethod
    def _px(ad, dpi):
        birim, w, h, _ = BOYUTLAR[ad]
        return (w, h) if birim == "px" else (round(w / 25.4 * dpi), round(h / 25.4 * dpi))

    def _goster(self, *_):
        ad, dpi = self.boyut.currentText(), self.k["dpi"].value()
        for a, v in zip("wh", self._px(ad, dpi) if ad in BOYUTLAR else (None, None)):
            self.k[a].setEnabled(v is None)
            if v:
                self.k[a].setValue(v)
        self.olcu.setText(" x ".join(f"{self.k[a].value() / dpi * 25.4:.0f}" for a in "wh") + " mm")

    def deger(self):
        return {a: o.value() for a, o in self.k.items()}


# ---------- pencere ----------

class Sayfa(DuzenStudyo):
    """s.katmanlar açık sayfanın canlı kopyasıdır. sayfalar ve ana'daki katmanlar hiç değişmez, geçmişle paylaşılır."""
    AD, BOLUM, RENK_ADI, CIZIM = "Ulukayın", 3, "Çizim rengi", True
    UZANTI, TUR, SAHNE = ".tsf", "Sayfa belgesi (*.tsf)", SayfaTuvali
    METIN = Metin
    ACMA = ("Belge aç", "klasor")
    OZET = "Sayfa özeti"
    VARSAYILAN = BILGI  # yeni belgenin ayarları
    CIKTI = ("pdf", "png", "jpg")  # dışa aktarma türleri, ilki önerilen
    GONDER = (("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"), ("Ülgen'deki işe katman olarak", "katman", "yeni"),
              ("Akana'daki tahtaya", "tahta", "tahta"))

    def __init__(self):
        super().__init__()
        self._renk_yaz(QColor("#222222"))
        self._arac("tasi")

    def _panel_kur(self):
        self.sayfalar, self.ana, self.yer, self.bilgi = [], [], 0, BILGI  # yer: açık sayfa, -1 ana sayfa
        self.belgeler, self._resimler = {}, {}  # geçmiş adımı -> belgenin o anki hâli; sayfa sırası -> küçük resim
        super()._panel_kur()
        f = kart(self.secili_ic, "Metin kutusu")
        self.kutu_panel = f.parentWidget()

        def satir(ad, o):
            s, e = QHBoxLayout(), QLabel(ad, objectName="ad")
            e.setFixedWidth(108)  # kaydırıcıların adlarıyla aynı hizada
            s.setSpacing(4)
            s.addWidget(e)
            s.addWidget(o, 1)
            o.setAccessibleName(ad)
            f.addLayout(s)
        self.kutu_en, self.kutu_yuk, self.kutu_hiza = QSpinBox(), QSpinBox(), QComboBox()
        for o, ad, alan in ((self.kutu_en, "Genişlik (px)", "en"), (self.kutu_yuk, "Yükseklik (px)", "yuk")):
            o.setRange(0 if alan == "en" else 1, 30000)
            o.setKeyboardTracking(False)
            o.valueChanged.connect(lambda v, a=alan: self._kutu_yaz(**{a: v}))
            satir(ad, o)
        self.kutu_en.setSpecialValueText("Serbest")
        self.kutu_en.setToolTip("Metin bu genişlikte kendisi satır atlar. 0: kutusuz, serbest yazı")
        for a in HIZALAR:
            self.kutu_hiza.addItem(HIZA[a][1], a)
        self.kutu_hiza.activated.connect(lambda _: self._kutu_yaz(hiza=self.kutu_hiza.currentData()))
        satir("Hizalama", self.kutu_hiza)
        self.kutu_aralik = Kaydirici("Satır aralığı %", 80, 250, 5, 120, arac=True)
        self.kutu_aralik.degisti.connect(lambda v: self._kutu_yaz(aralik=v))
        f.addWidget(self.kutu_aralik)
        self.kutu_uydur = QPushButton(tema.simge("sigdir"), " Kutuyu metne uydur")
        self.kutu_uydur.clicked.connect(lambda: self._kutu_yaz(yuk=0))
        self.kutu_tasti = QLabel("Metin kutuya sığmıyor, sonu görünmüyor.", wordWrap=True)
        self.kutu_tasti.setObjectName("hata")
        f.addWidget(self.kutu_uydur)
        f.addWidget(self.kutu_tasti)
        d = self.secili_ic
        d.insertWidget(d.indexOf(self.vektor_panel), self.kutu_panel)
        self._sayfa_paneli()

    def _ozet_boyutu(self):
        mm = 25.4 / self.bilgi["dpi"]
        return f"{self.s.w} × {self.s.h} px\n{self.s.w * mm:.0f} × {self.s.h * mm:.0f} mm, {self.bilgi['dpi']} dpi"

    def _ozet_rengi(self):
        import tasarim
        return tasarim.zemin_rengi(self.s.katmanlar)

    def zemin_boya(self, renk):
        """Sayfanın en altına kilitli, düz renkli bir zemin koyar; varsa onun yerine."""
        import tasarim
        self._bekleyeni_yaz()
        self.s.katmanlar = tasarim.zemin_koy(self.s.katmanlar, [tasarim.zemin(self.s.w, self.s.h, renk)], (tasarim.ZEMIN,))
        self.s.aktif, self.s.ek = -1, []
        self.adim()

    def _sayfa_paneli(self):
        self.sayfa_kap = QWidget()
        self.sayfa_kap.setFixedWidth(150)
        d = QVBoxLayout(self.sayfa_kap)
        d.setContentsMargins(8, 10, 8, 10)
        d.addWidget(QLabel("Sayfalar", objectName="altbaslik"))
        self.ana_d = QPushButton(tema.simge("katmanlar"), " Ana sayfa", checkable=True)
        self.ana_d.setToolTip("Buraya koyduğun her şey bütün sayfaların altında görünür")
        self.ana_d.clicked.connect(lambda: self.sayfaya_git(-1 if self.yer >= 0 else 0))
        d.addWidget(self.ana_d)
        d.addSpacing(4)
        ayrac(d, 4)
        self.sayfa_liste = QListWidget(objectName="maskeler")
        self.sayfa_liste.setIconSize(QSize(64, 90))
        self.sayfa_liste.setItemDelegate(KartCizer(self.sayfa_liste))
        self.sayfa_liste.setAccessibleName("Sayfalar")
        self.sayfa_liste.currentRowChanged.connect(lambda i: i >= 0 and self.sayfaya_git(i))
        d.addWidget(self.sayfa_liste, 1)
        s = QHBoxLayout()
        s.setSpacing(4)
        self._sayfa_dugmeleri(s)
        d.addLayout(s)
        dok = QDockWidget("Sayfalar", self)
        dok.setTitleBarWidget(QWidget())
        dok.setWidget(self.sayfa_kap)
        self.addDockWidget(Qt.LeftDockWidgetArea, dok)

    def _sayfa_dugmeleri(self, s):
        for ad, ipucu, islev in (
                ("yeni", "Yeni sayfa", self.sayfa_ekle), ("kopyala", "Sayfayı çoğalt", self.sayfa_cogalt),
                ("yukari", "Sayfayı öne al", lambda: self.sayfa_tasi(-1)), ("asagi", "Sayfayı arkaya al", lambda: self.sayfa_tasi(1)),
                ("sil", "Sayfayı sil", self.sayfa_sil)):
            b = QPushButton(tema.simge(ad), "")
            b.setToolTip(ipucu)
            b.setAccessibleName(ipucu)
            b.clicked.connect(lambda _, f=islev: f())
            s.addWidget(b)

    def _menu_kur(self):
        super()._menu_kur()
        e = {x.text(): x for x in self.findChildren(QAction)}
        for eski, yeni in (("Yeni tuval...", "Yeni belge..."), ("Fotoğraf aç...", "Belge aç..."), ("Çizim eğitimi", "Sayfa eğitimi")):
            e[eski].setText(yeni)
            e[eski].setToolTip(f"{yeni.rstrip('.')} ({e[eski].shortcut().toString()})")
        for ad in ("Proje aç...", "Yenilikler turu"):  # ilki Belge aç ile aynı iş, ikincisi bu bölümü gezmiyor
            e[ad].setVisible(False)
        m, E = QMenu("&Sayfa", self), self._eylem
        self.menuBar().insertMenu(next(x for x in self.menuBar().actions() if x.text() == "&Katman"), m)
        E(m, "Yeni sayfa", self.sayfa_ekle, "Ctrl+Shift+N")
        E(m, "Sayfayı çoğalt", self.sayfa_cogalt, "Ctrl+Shift+J")
        E(m, "Sayfayı sil", self.sayfa_sil)
        m.addSeparator()
        E(m, "Önceki sayfa", lambda: self.sayfaya_git(max(0, self.yer - 1)), "PgUp")
        E(m, "Sonraki sayfa", lambda: self.sayfaya_git(min(len(self.sayfalar) - 1, self.yer + 1)), "PgDown")
        E(m, "Sayfayı öne al", lambda: self.sayfa_tasi(-1), "Ctrl+Shift+PgUp")
        E(m, "Sayfayı arkaya al", lambda: self.sayfa_tasi(1), "Ctrl+Shift+PgDown")
        m.addSeparator()
        E(m, "Ana sayfayı düzenle", lambda: self.sayfaya_git(-1))
        E(m, "Sayfa numarası ekle", self.numara_ekle)
        m.addSeparator()
        E(m, "Listeden üret...", self.listeden_uret)
        E(m, "Belge ayarları...", self.belge_ayarlari)

    # --- belge ---

    def belge_ac(self, w, h, katmanlar, ad, kaynak=None, proje=None, belge=None):
        belge = belge or {"bilgi": {**self.VARSAYILAN, "w": w, "h": h}, "ana": [], "sayfalar": [katmanlar]}
        self.bilgi, self.ana, self.sayfalar, self.yer = belge["bilgi"], belge["ana"], belge["sayfalar"], 0
        super().belge_ac(w, h, katmanlar, ad, kaynak, proje)

    def bos_belge(self, bilgi=None):
        bilgi = bilgi or self.VARSAYILAN
        self.belge_ac(bilgi["w"], bilgi["h"], [], "Yeni belge", belge={"bilgi": dict(bilgi), "ana": [], "sayfalar": [[]]})

    def yeni_tuval(self):
        d = BelgePenceresi(self, "Yeni belge", BILGI)
        if d.exec_() == QDialog.Accepted and self.birakilabilir():
            self.bos_belge(d.deger())

    def fotograf_ac(self):
        self.proje_ac()

    def _belge(self):
        return {"bilgi": self.bilgi, "ana": self.ana, "sayfalar": self.sayfalar, "yer": self.yer}

    def _yazici(self, w, h, katmanlar):
        b = {"bilgi": self.bilgi, "ana": [k.kopya() for k in self.ana], "sayfalar": [[k.kopya() for k in s] for s in self.sayfalar]}
        return lambda yol: belge_yaz(yol, b)

    def _projeyi_ac(self, yol, ad, proje=None):
        self._hazir_ac(belge_oku(yol), ad, proje)

    def _hazir_ac(self, b, ad, proje=None):
        self.belge_ac(b["bilgi"]["w"], b["bilgi"]["h"], [k.kopya() for k in b["sayfalar"][0]], ad, None, proje, b)

    def _kapak_resmi(self):
        import sablon
        return sablon.kucuk_resim(self.s.w, self.s.h, sayfa_katmanlari(self.ana, self.sayfalar[0], 1))

    def belge_ayarlari(self):
        d = BelgePenceresi(self, "Belge ayarları", self.bilgi)
        if d.exec_() == QDialog.Accepted:
            self.belge_ayarla(d.deger())

    def belge_ayarla(self, bilgi):
        """Boyut değişirse bütün sayfaların içeriği yeni sayfaya sığdırılıp ortalanır."""
        self._bitir()
        bilgi = {**{a: self.bilgi[a] for a in EK_SINIR if a in self.bilgi}, **bilgi}
        if bilgi == self.bilgi:
            return
        w, h, w2, h2 = self.bilgi["w"], self.bilgi["h"], bilgi["w"], bilgi["h"]
        if (w, h) != (w2, h2):
            self.ana, self.sayfalar = self._uydur(self.ana, w, h, w2, h2), [self._uydur(s, w, h, w2, h2) for s in self.sayfalar]
            self.s.w, self.s.h, self.s.oran = w2, h2, None
        self.bilgi = bilgi
        self._yukle(self.yer)
        self.adim()

    @staticmethod
    def _uydur(katmanlar, w, h, w2, h2):
        o, yeni = min(w2 / w, h2 / h), [k.kopya() for k in katmanlar]
        for k in yeni:
            k.x, k.y, k.olcek = w2 / 2 + (k.x - w / 2) * o, h2 / 2 + (k.y - h / 2) * o, k.olcek * o
        return yeni

    # --- sayfalar ---

    def _bitir(self):
        """Süren çizimi ve bekleyen değişikliği açık sayfaya yazar."""
        self.s.kalem_birak()
        self._bekleyeni_yaz()

    def _yukle(self, yer):
        s = self.s
        self.yer = yer
        s.katmanlar = [k.kopya() for k in (self.ana if yer < 0 else self.sayfalar[yer])]
        s.aktif = len(s.katmanlar) - 1
        s.kalem = s.nokta = s.tut = s.tutulan = s.sekil = s.toplu = s.lastik = s.tek = None

    def sayfaya_git(self, yer):
        """yer: sayfa sırası, -1 ana sayfa. Geçiş geri alınacak bir adım sayılmaz."""
        self._bitir()
        if yer != self.yer:
            self._yukle(yer)
        self._yenile()

    def _sayfalari_yaz(self, sayfalar, yer):
        self.sayfalar = sayfalar
        self._yukle(yer)
        self.adim()

    def _yeni_sayfa(self, katmanlar):
        if len(self.sayfalar) >= EN_COK:
            self.statusBar().showMessage(f"Bir belgede en çok {EN_COK} sayfa olur.", 6000)
            return
        yer = self.yer + 1 if self.yer >= 0 else len(self.sayfalar)
        self._sayfalari_yaz([*self.sayfalar[:yer], katmanlar, *self.sayfalar[yer:]], yer)

    def sayfa_ekle(self):
        self._bitir()
        self._yeni_sayfa([])

    def _sayfada(self):
        """Sayfa işlemleri açık sayfaya uygulanır; ana sayfa açıkken yapılacak iş yoktur."""
        self._bitir()
        if self.yer < 0:
            self.statusBar().showMessage("Önce soldaki listeden bir sayfa seç.", 6000)
        return self.yer >= 0

    def sayfa_cogalt(self):
        if self._sayfada():
            self._yeni_sayfa(self.sayfalar[self.yer])

    def sayfa_sil(self):
        if not self._sayfada():
            return
        if len(self.sayfalar) < 2:
            self.statusBar().showMessage("Son sayfa silinemez.", 5000)
            return
        kalan = self.sayfalar[:self.yer] + self.sayfalar[self.yer + 1:]
        self._sayfalari_yaz(kalan, min(self.yer, len(kalan) - 1))

    def sayfa_tasi(self, yon):
        if self._sayfada() and 0 <= self.yer + yon < len(self.sayfalar):
            s, i, j = list(self.sayfalar), self.yer, self.yer + yon
            s[i], s[j] = s[j], s[i]
            self._sayfalari_yaz(s, j)

    def numara_ekle(self):
        """Ana sayfanın altına, ortaya sayfa numarası koyar."""
        self.sayfaya_git(-1)
        b = self.bilgi
        self.katman_ekle(Metin("Sayfa numarası", b["w"] / 2, b["h"] - max(px(b, b["kenar"]) / 2, b["w"] / 40), yazi={
            "metin": NUMARA, "font": "Segoe UI", "boy": max(4, round(b["w"] / 50)), "renk": self.s.renk.name(), "kalin": False, "italik": False}))

    def listeden_uret(self):
        """Seçilen CSV'nin her satırı için sayfaları çoğaltır; sonuç yeni belgedir, şablon değişmez."""
        import liste  # liste bu modülü kullanıyor
        self._bitir()
        self._yenile()
        yol, _ = QFileDialog.getOpenFileName(self, "Listeyi seç", "", "Liste (*.csv *.txt *.tsv)")
        if not yol:
            return
        belge = self._belge()
        try:
            sutunlar, satirlar = liste.oku(yol)
            var, yok = liste.eslesme(belge, sutunlar)
        except (OSError, ValueError) as h:
            QMessageBox.warning(self, "Listeden üret", str(h))
            return
        adlar = ", ".join(f"{{{s}}}" for s in sutunlar)
        if not var:
            QMessageBox.information(self, "Listeden üret", f"Sayfada listeden doldurulacak yer yok.\n\nListendeki sütunlar: {adlar}\n\n"
                                    "Değişecek yazının yerine sütunun adını süslü ayraçla yaz, sonra yeniden dene.")
            return
        soru = f"{len(satirlar)} satırdan {len(satirlar) * len(self.sayfalar)} sayfalık yeni bir belge açılacak.\n\nDoldurulacak: " + ", ".join(var)
        if yok:
            soru += "\nListede olmadığı için olduğu gibi kalacak: " + ", ".join(f"{{{a}}}" for a in yok)
        if QMessageBox.question(self, "Listeden üret", soru, QMessageBox.Ok | QMessageBox.Cancel) != QMessageBox.Ok or not self.birakilabilir():
            return

        def ac():
            self._hazir_ac(liste.uret(belge, satirlar), f"{self.ad} (liste)")
            self.kayitli = -1  # henüz hiçbir dosyada yok: kapatırken sorulsun
        if self._dene("Üretilemedi", ac):
            self._yenile()
            tasan = sum(self._sayfa_resmi(i)[1] for i in range(len(self.sayfalar)))
            self.bildir(f"✓ {len(self.sayfalar)} sayfa hazır" + (f"; {tasan} sayfada metin kutusuna sığmıyor" if tasan else ". Dışa aktar ile PDF yap"))

    # --- geçmiş ---

    def git(self, yon):
        """Belgenin tamamı geri döner; değişikliğin yapıldığı sayfa ekrana gelir."""
        self._bekleyeni_yaz()
        i = self.sira + yon
        if not 0 <= i < len(self.gecmis):
            return
        yer = self.belgeler[id(self.gecmis[max(self.sira, i)])][1]["yer"]
        b = self.belgeler[id(self.gecmis[i])][1]
        self.bilgi, self.ana, self.sayfalar, self.yer = b["bilgi"], b["ana"], b["sayfalar"], b["yer"]
        if (self.s.w, self.s.h) != (self.bilgi["w"], self.bilgi["h"]):
            self.s.w, self.s.h, self.s.oran = self.bilgi["w"], self.bilgi["h"], None
        super().git(yon)
        yer = min(yer, len(self.sayfalar) - 1)
        if yer != self.yer:
            self._yukle(yer)
            self._yenile()

    def _bellek(self):
        listeler = {id(x): x for g in self.gecmis for b in [self.belgeler.get(id(g), (g, self._belge()))[1]]
                    for x in (g[0], b["ana"], *b["sayfalar"])}
        return sum({im.cacheKey(): im.sizeInBytes() for x in listeler.values() for k in x for im in (k.im, k.maske) if im}.values())

    # --- görünüm eşitleme ---

    def _yenile(self):
        s = self.s
        if not self.gecmis:
            self.sayfalar, self.ana, self.yer, self.belgeler = [], [], 0, {}
        elif id(g := self.gecmis[self.sira]) not in self.belgeler:  # yeni adım: açık sayfanın değişmez kopyası belgeye girer
            if self.yer < 0:
                self.ana = g[0]
            else:
                self.sayfalar = [*self.sayfalar[:self.yer], g[0], *self.sayfalar[self.yer + 1:]]
            self.belgeler = {id(x): self.belgeler[id(x)] for x in self.gecmis if x is not g}
            self.belgeler[id(g)] = g, self._belge()  # g de saklanır: yaşadıkça kimliği başkasına geçmez
        if not s.katmanlar:
            s.aktif = -1
        b = s.bilgi = self.bilgi
        s.birim = (1.0, "px", 20) if b["dpi"] == 96 else (b["dpi"] / 25.4, "mm", 5)  # 96 dpi: ekran için tasarım
        s.altlik = [] if self.yer < 0 else sayfa_katmanlari(self.ana, [], self.yer + 1)
        kenar, t = px(b, b["kenar"]), px(b, b["tasma"])
        s.ek_kilavuz = {"x": [-t, b["w"] + t, *(x for i in sutunlar(b) for x in i)], "y": [-t, b["h"] + t, kenar, b["h"] - kenar]}
        super()._yenile()
        self.sayfa_kap.setEnabled(bool(s.w))
        self._sayfa_listesi()

    def _sayfa_listesi(self):
        self._resimler = {i: r for i, r in self._resimler.items() if i < len(self.sayfalar)}
        l = self.sayfa_liste
        l.blockSignals(True)
        while l.count() > len(self.sayfalar):
            l.takeItem(l.count() - 1)
        for i in range(len(self.sayfalar)):  # satırlar yerinde yenilenir: liste, kendi tıklaması sürerken boşaltılmasın
            if i == l.count():
                l.addItem(QListWidgetItem())
            resim, tasti = self._sayfa_resmi(i)
            l.item(i).setIcon(resim)
            l.item(i).setText(f"{i + 1}" + ("\nMetin taşıyor" if tasti else ""))
        l.setCurrentRow(self.yer)
        l.blockSignals(False)
        self.ana_d.setChecked(self.yer < 0)

    def _sayfa_resmi(self, i):
        """(küçük resim, metin taştı mı); sayfa, ana sayfa ve boyut değişmedikçe yeniden çizilmez."""
        anahtar, eski = (self.sayfalar[i], self.ana, self.bilgi), self._resimler.get(i)
        if not eski or any(a is not b for a, b in zip(anahtar, eski[0])):
            w, h = self.bilgi["w"], self.bilgi["h"]
            kutu = self.sayfa_liste.iconSize()
            o = min(kutu.width() / w, kutu.height() / h) * self.devicePixelRatioF()
            # açık sayfanın canlı katmanları: küçültülmüş kopyaları önbellekte durur
            katmanlar = sayfa_katmanlari(self.ana, self.s.katmanlar if i == self.yer else self.sayfalar[i], i + 1)
            ara = bos(max(1, round(w * o)), max(1, round(h * o)))
            katmanlari_ciz(ara, katmanlar, QTransform.fromScale(o, o), None, lambda k: o)
            r = QPixmap(ara.size())
            r.fill(Qt.white)
            c = QPainter(r)
            c.drawImage(0, 0, ara)
            c.end()
            simge = QIcon(r)
            simge.addPixmap(r, QIcon.Selected)  # seçili sayfanın resmi maviye boyanmasın
            eski = self._resimler[i] = anahtar, simge, any(isinstance(k, Metin) and k.gorunur and k.tasti() for k in katmanlar)
        return eski[1:]

    def _katman_goster(self):
        super()._katman_goster()
        k = self.s.katman()
        for o in (self.karisim, self.opaklik):
            o.setEnabled(bool(k))
        self.kutu_panel.setVisible(bool(k and k.yazi))
        if k and k.yazi:
            y, kutulu = {**KUTU, **k.yazi}, k.kutulu()
            for o, v in ((self.kutu_en, y["en"]), (self.kutu_yuk, y["yuk"])):
                o.blockSignals(True)
                o.setValue(round(v))
                o.blockSignals(False)
            self.kutu_hiza.setCurrentIndex(HIZALAR.index(y["hiza"]))
            self.kutu_aralik.yaz(y["aralik"])
            for o in (self.kutu_yuk, self.kutu_hiza, self.kutu_aralik, self.kutu_uydur):
                o.setEnabled(kutulu)
            self.kutu_en.setEnabled(not y.get("kavis"))
            self.kutu_tasti.setVisible(k.tasti())

    # --- metin kutusu ---

    def _kutu_yaz(self, **d):
        """Kutunun alanlarını değiştirir; sol üst köşesi yerinde kalır. yuk=0: metne uyan yükseklik."""
        self._kutu_uygula(self.s.katman(), d)
        self.s.update()
        self.bekle.start()
        self._katman_goster()

    @staticmethod
    def _kutu_uygula(k, d):
        once = k.matris().map(QPointF(k._pay(), k._pay()))
        k.yazi = {**KUTU, **k.yazi, **d}
        k.degisti()
        if k.kutulu() and not k.yazi["yuk"]:
            k.yazi["yuk"] = min(math.ceil(k.duzen()[1]), 30000)
            k.degisti()
        fark = once - k.matris().map(QPointF(k._pay(), k._pay()))
        k.x, k.y = k.x + fark.x(), k.y + fark.y()

    def _yazi_tikla(self, q):
        if any(k.yazi and k.gorunur and k.isabet(q, 0) for k in self.s.katmanlar):
            super()._yazi_tikla(q)
            return
        d = YaziPenceresi(self, {"metin": "Yazı", "font": "Segoe UI", "boy": max(4, round(self.s.w / 50)),
                                 "renk": self.s.renk.name(), "kalin": False, "italik": False})
        if d.exec_() == QDialog.Accepted and d.deger()["metin"]:
            self.yazi_ekle(d.deger(), q)

    def yazi_ekle(self, y, q):
        """Tıklanan sütunun genişliğinde kutu açar; uzun metnin kutusu alt kenar boşluğunda biter."""
        kenar = px(self.bilgi, self.bilgi["kenar"])
        sol, sag = next(((a, b) for a, b in sutunlar(self.bilgi) if a <= q.x() <= b), (q.x(), q.x() + self.s.w / 2))
        k = Metin(y["metin"].split("\n")[0][:24], 0, 0, yazi={**KUTU, "en": sag - sol, **y})
        if k.kutulu():
            k.yazi["yuk"] = math.ceil(max(min(k.duzen()[1], self.s.h - kenar - q.y()), y["boy"] * 1.5))
            k.degisti()
            k.x, k.y = (sol + sag) / 2, q.y() + k.boyut()[1] / 2
        else:
            k.x, k.y = q.x(), q.y()
        self.katman_ekle(k)
        self._arac("tasi")

    # --- dışa aktarma ---

    def disa_aktar(self):
        self._bitir()
        self._yenile()
        tasan = [str(i + 1) for i in range(len(self.sayfalar)) if self._sayfa_resmi(i)[1]]
        if tasan and QMessageBox.question(self, "Metin taşıyor", f"Şu sayfalarda metin kutusuna sığmıyor: {', '.join(tasan)}\n"
                                          "Sığmayan kısım çıktıda görünmez. Yine de dışa aktarılsın mı?") != QMessageBox.Yes:
            return
        adlar = {"pdf": "PDF, bütün sayfalar", "png": "PNG, her sayfa ayrı dosya", "jpg": "JPEG, her sayfa ayrı dosya"}
        turler = {f"{adlar[u]} (*.{u})": f".{u}" for u in self.CIKTI}
        payli = f"PDF, {self.bilgi['tasma']:g} mm taşma payıyla (*.pdf)"
        if self.bilgi["tasma"]:
            turler[payli] = ".pdf"
        sirali = sorted(turler, key=lambda t: t != self.son_tur)  # son kullanılan tür önce gelir ki ad da ona göre önerilsin
        ilk = self._bos_cikti((Path(self.proje) if self.proje else Path.home() / "belge").with_suffix(turler[sirali[0]]))
        yol, secilen = QFileDialog.getSaveFileName(self, "Dışa aktar", str(ilk), ";;".join(sirali))
        if not yol:
            return
        self.son_tur = secilen
        if Path(yol).suffix.lower() not in (".pdf", ".png", ".jpg", ".jpeg"):
            yol += turler.get(secilen, f".{self.CIKTI[0]}")
        yol = Path(yol)
        if yol.suffix.lower() == ".pdf":
            yollar, yaz = [yol], lambda: pdf_yaz(yol, self._belge(), secilen == payli)
        else:
            yollar = self.resim_yollari(yol)
            var = [y.name for y in yollar if y.exists()]
            if len(yollar) > 1 and var and QMessageBox.question(self, "Dosya var", f"{len(var)} dosyanın üstüne yazılsın mı?\n"
                                                                + "\n".join(var[:8])) != QMessageBox.Yes:
                return
            yaz = lambda: self.resimleri_yaz(yollar)
        if self._dene("Dışa aktarılamadı", yaz):
            self.bildir(f"✓ Aktarıldı: {yollar[0].name}" + (f" ve {len(yollar) - 1} sayfa daha" if len(yollar) > 1 else ""), yollar[0])

    def _bos_cikti(self, yol):
        """Önerilen ad doluysa sonuna (1), (2) ekler; her sayfası ayrı dosya olan çıktıda sayfaların adına bakar."""
        aday, n = yol, 1
        while any(y.exists() for y in ([aday] if yol.suffix == ".pdf" else self.resim_yollari(aday))):
            aday, n = yol.with_name(f"{yol.stem} ({n}){yol.suffix}"), n + 1
        return aday

    def resim_yollari(self, yol):
        n = len(self.sayfalar)
        return [yol] if n == 1 else [yol.with_name(f"{yol.stem}-{i:0{len(str(n))}d}{yol.suffix}") for i in range(1, n + 1)]

    def _tek_resim(self):
        self._bitir()
        self._yenile()
        if self.yer < 0:
            self.bildir("Ana sayfa gönderilmez. Önce göndereceğin sayfaya geç.")
            self.bildirim_sure.start()
            return None
        return self.sayfa_ciktisi(self.yer)

    def sayfa_ciktisi(self, i):
        """i. sayfanın kesilmiş hâli, beyaz kâğıtta."""
        w, h = self.bilgi["w"], self.bilgi["h"]
        im = bos(w, h)
        im.fill(Qt.white)
        c = QPainter(im)
        c.drawImage(0, 0, birlestir(sayfa_katmanlari(self.ana, self.sayfalar[i], i + 1), w, h))
        c.end()
        return im

    def resimleri_yaz(self, yollar):
        for i, yol in enumerate(yollar):
            self.resim_yaz(str(yol), self.sayfa_ciktisi(i))

    def onizle(self):
        self._bitir()
        dpi = self.bilgi["dpi"]
        Onizleme(self, self.ad, self.sayfa_ciktisi, len(self.sayfalar), max(0, self.yer), None if dpi == 96 else dpi).exec_()  # 96: ekran için

    def egitim(self):
        from egitim import sayfa_egitimi
        sayfa_egitimi(self)


def _katmanla(ad):
    """Sayfa boş olabilir: seçili katman isteyen işler o zaman yalnız uyarır."""
    def f(self, *a):
        if self.s.katman():
            return getattr(DuzenStudyo, ad)(self, *a)
        self.statusBar().showMessage("Bu sayfada seçili bir katman yok.", 5000)
    return f


for _ad in ("cogalt", "sil", "sirala", "sekil_islem", "ayna", "konum_sifirla", "_yazi_duzenle"):
    setattr(Sayfa, _ad, _katmanla(_ad))
