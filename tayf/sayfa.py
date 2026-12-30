# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Sayfa bölümü: çok sayfalı belge, ana sayfa, kılavuzlar, metin kutusu ve PDF. Katman ve geçmiş altyapısı stüdyoyla ortaktır."""
import io
import json
import math
import zipfile
from functools import cmp_to_key
from pathlib import Path

import cv2
from PyQt5.QtCore import QBuffer, QLineF, QMarginsF, QPointF, QRectF, QSize, QSizeF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QIcon, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen, QPixmap, QPolygonF,
                         QTextLayout, QTextOption, QTransform)
from PyQt5.QtWidgets import (QAction, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout,
                             QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
                             QVBoxLayout, QWidget)

import akis
import dil
import dosya
import hareket
import matbaa
import tema
import yaziefekt
from duzen import DuzenStudyo, DuzenTuvali
from katman import HIZALAR, TUM_KARISIM, Katman, YaziPenceresi, birlestir, bos, dizi, katmanlari_ciz, kirpma_gizli, maske_resmi, proje_bayt, proje_oku, taban, yol_kirpmasi
from onizle import Onizleme
from parcalar import Kaydirici, KartCizer, ayrac, kart

# ad: (birim, en, boy, dpi). Baskı boyları mm'dir, piksel karşılığı dpi'ye göre bulunur.
BOYUTLAR = {"A4 (210 x 297 mm)": ("mm", 210, 297, 300), "A5 (148 x 210 mm)": ("mm", 148, 210, 300),
            "Kare (1080 x 1080)": ("px", 1080, 1080, 96), "Dikey gönderi (1080 x 1350)": ("px", 1080, 1350, 96),
            "Hikâye (1080 x 1920)": ("px", 1080, 1920, 96)}
SINIR = {"w": (1, 30000), "h": (1, 30000), "dpi": (30, 1200), "kenar": (0, 500), "sutun": (1, 12), "aralik": (0, 200), "tasma": (0, 50)}
EK_SINIR = {"sure": (0.5, 60), "gecis": (0, 2), "ustte": (0, 1),  # Umay'ın hareketli tasarımı: sayfanın saniyesi, sayfa geçişi (hareket.GECISLER)
            "izgara": (0, 200), "kitap": (0, 1), "cilt": (0, 100)}  # taban çizgilerinin arası (punto, 0: yok), karşılıklı sayfalar, iç kenarın payı (mm); hepsi olmayabilir
BILGI = {"w": 2480, "h": 3508, "dpi": 300, "kenar": 15.0, "sutun": 1, "aralik": 5.0, "tasma": 3.0}  # kenar, aralik, tasma: mm
EN_COK = 500  # belgedeki sayfa
EN_COK_ANA = 40
EN_COK_NOT = 10000  # bir slaydın notu, harf
ISARET = 6  # kesim çizgilerinin sayfanın dört yanına eklediği pay, mm
NUMARA = "{sayfa}"
HIZA = dict(zip(HIZALAR, ((Qt.AlignLeft, "Sola yasla"), (Qt.AlignHCenter, "Ortala"), (Qt.AlignRight, "Sağa yasla"),
                          (Qt.AlignJustify, "İki yana yasla"))))
KUTU = {"en": 0, "yuk": 0, "aralik": 120, "hiza": "sol"}


def px(bilgi, mm):
    return mm / 25.4 * bilgi["dpi"]


def solda(bilgi, yer):
    """Kitap düzeninde i. sayfa sol sayfa mı? İlk sayfa (kapak) sağdadır; ana sayfa da sağ sayfa gibi düzenlenir."""
    return bool(bilgi.get("kitap")) and yer > 0 and yer % 2 == 1


def sutunlar(bilgi, yer=0):
    """yer. sayfadaki sütunların (sol, sağ) kenarları, piksel. Kenar boşluğu sayfaya sığmıyorsa boş."""
    kenar, ara, n = px(bilgi, bilgi["kenar"]), px(bilgi, bilgi["aralik"]), bilgi["sutun"]
    cilt = px(bilgi, bilgi.get("cilt", 0)) if bilgi.get("kitap") else 0
    en, bas = (bilgi["w"] - 2 * kenar - cilt - ara * (n - 1)) / n, kenar + (0 if solda(bilgi, yer) else cilt)
    return [(bas + i * (en + ara), bas + i * (en + ara) + en) for i in range(n)] if en > 0 else []


def izgara(bilgi):
    """Taban çizgisi ızgarası: (çizgilerin arası, ilk çizgi), piksel; yoksa None."""
    adim = bilgi.get("izgara", 0) / 72 * bilgi["dpi"]
    return (adim, px(bilgi, bilgi["kenar"])) if adim >= 1 else None


class Metin(Katman):
    """Yazı katmanı. yazi'da "en" varsa metin o genişlikte kendisi satır atlar; "yuk"a sığmayan satırlar görünmez."""
    harfler = None  # hareketli yazıda (Daktilo) o an görünen harf sayısı

    def _font(self):
        f = super()._font()
        f.setHintingPreference(QFont.PreferFullHinting)  # öteki yolda (DirectWrite) Qt, PDF'e harfleri yanlış boyda yazıyor
        return f

    def kutulu(self):
        return bool(self.yazi and self.yazi.get("en") and not self.egrili())

    def _izgara_bak(self):
        """Izgaraya oturan kutunun satırları sayfadaki yerine bağlıdır: kutu taşındıysa eski dizilişi bırakır."""
        faz = (self.y, self.olcek, self.aci, self.pers) if self.yazi and self.yazi.get("izgara") else None
        if self._kucuk.get("faz") != faz:
            self._kucuk.clear()
            self._kucuk["faz"] = faz

    def duzen(self):
        """(sığan satırlar, bütün metnin yüksekliği, taştı mı)"""
        self._izgara_bak()
        if "duzen" not in self._kucuk:
            y, f = self.yazi, self._font()
            olcu, satirlar, duzenler = QFontMetricsF(f), [], []
            ust, inis = akis.satir_yeri(self, olcu.height(), olcu.ascent())
            secenek = QTextOption(HIZA[y["hiza"]][0])
            secenek.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
            parcalar, a = y["metin"].split("\n"), y.get("akis")
            if a and len(parcalar) > 1 and not parcalar[-1] and a["bas"] + a["uz"] < len(a["tam"]):
                parcalar.pop()  # yazı sonraki kutuda yeni paragrafla sürüyor: buradaki satır sonu boş satır açmaz
            for i, parca in enumerate(parcalar):
                ek = y.get("akis", {}).get("ek", "") if i == len(parcalar) - 1 else ""  # paragraf sonraki kutuda sürüyor
                d = QTextLayout(parca + ek, f)
                d.setTextOption(secenek)
                d.beginLayout()
                while (s := d.createLine()).isValid():
                    s.setLineWidth(y["en"])
                    if ek and s.textStart() >= len(parca):
                        break
                    s.setPosition(QPointF(0, ust))
                    satirlar.append((s, ust + olcu.height()))
                    ust += inis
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
        self._izgara_bak()
        y, kutulu = self.yazi, self.kutulu()
        ozel = y and (self._pay() or self.egrili())  # tuvalde görüntü olarak çizilir
        # PDF'te kenarlı ve kavisli yazı da vektör kalır; gölge bulanık, yarı saydam kenar ise üst üste bindiği için resim olur
        vektor = ozel and isinstance(c.device(), QPdfWriter) and not y.get("golge") and (y.get("efekt") or {"tur": "gecis"})["tur"] == "gecis" and (self.opaklik == 1 or not y.get("kenar"))
        if not vektor and (ozel or not kutulu):
            super().ciz(c, ekran_orani)
            return
        c.save()
        c.setTransform(self.matris(), True)
        c.setOpacity(self.opaklik)
        c.setCompositionMode(TUM_KARISIM[self.karisim])
        if vektor:
            yol = self._yazi_yolu()
            if y.get("kenar"):
                c.strokePath(yol, QPen(QColor(y.get("kenar_renk", "#000000")), 2 * y["kenar"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.fillPath(yol, yaziefekt.dolgu(yol, y))
        elif self.harfler is not None:
            c.fillPath(self._yazi_yolu(), QColor(y["renk"]))
        else:
            c.setPen(QColor(y["renk"]))
            for s in self.duzen()[0]:
                s.draw(c, QPointF(0, 0))
        c.restore()


_BOS = []  # ana sayfası olmayan sayfa; hep aynı liste ki küçük resim boşuna yeniden çizilmesin


def ana_sayfasi(belge, i):
    """i. sayfanın ana sayfasındaki katmanlar. hangi: sayfa sayfa 0 asıl ana sayfa, 1 ve üstü analar'daki, -1 hiçbiri; olmayabilir."""
    h = belge.get("hangi") or ()
    n, analar = h[i] if 0 <= i < len(h) else 0, belge.get("analar") or ()
    return belge["ana"] if n == 0 else analar[n - 1][1] if 0 < n <= len(analar) else _BOS


def sayfa_katmanlari(ana, sayfa, no, ayna=0):
    """Sayfada görünenler: önce ana sayfa (numarası yazılmış), üstünde sayfanın kendisi. ayna: sol sayfanın eni; öğeler karşı kenara geçer."""
    alt = []
    for k in ana:
        if ayna:
            k = k.kopya()
            k.x, k.aci = ayna - k.x, -k.aci % 360
            if k.yazi and k.yazi.get("hiza") in ("sol", "sag"):
                k.yazi["hiza"] = "sag" if k.yazi["hiza"] == "sol" else "sol"
                k.degisti()
        if k.yazi and NUMARA in k.yazi["metin"]:
            k = k if ayna else k.kopya()
            k.yazi["metin"] = k.yazi["metin"].replace(NUMARA, str(no))
            k.degisti()
        alt.append(k)
    return alt + sayfa


def sayfada(belge, i, sayfa=None):
    """i. sayfada görünen bütün katmanlar. sayfa: açık sayfanın canlı katmanları. bilgi["ustte"]: ana sayfa öğeleri üstte durur (Umay)."""
    sayfa = belge["sayfalar"][i] if sayfa is None else sayfa
    ana = sayfa_anasi(belge, i)
    return sayfa + ana if belge["bilgi"].get("ustte") else ana + sayfa


def sayfa_anasi(belge, i):
    """i. sayfaya ana sayfasından gelenler."""
    return sayfa_katmanlari(ana_sayfasi(belge, i), [], i + 1, belge["bilgi"]["w"] if solda(belge["bilgi"], i) else 0)


# ---------- belge dosyası (.tsf) ----------

def belge_yaz(yol, belge):
    """Zip: belge.json ile her dolu sayfa için bir .fdk. Boş sayfanın dosyası olmaz."""
    b, t, analar = belge["bilgi"], io.BytesIO(), belge.get("analar") or []
    hangi = [*(belge.get("hangi") or []), *[0] * len(belge["sayfalar"])][:len(belge["sayfalar"])]
    ek = {"analar": [{"ad": ad, "dolu": bool(L)} for ad, L in analar], "hangi": hangi} if analar or any(hangi) else {}
    if any(belge.get("notlar") or ()):
        ek["notlar"] = belge["notlar"][:len(belge["sayfalar"])]
    with zipfile.ZipFile(t, "w") as z:
        for ad, katmanlar in [("ana", belge["ana"]), *((f"ana{i}", L) for i, (_, L) in enumerate(analar, 1)), *((str(i), s) for i, s in enumerate(belge["sayfalar"]))]:
            if katmanlar:
                z.writestr(f"{ad}.fdk", proje_bayt(b["w"], b["h"], katmanlar))
        z.writestr("belge.json", json.dumps({"surum": 1, "bilgi": b, "ana": bool(belge["ana"]), "sayfalar": [bool(s) for s in belge["sayfalar"]], **ek}))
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
                    bilgi[a] = int(v) if a in ("gecis", "kitap") else float(v)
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
            b = {"bilgi": bilgi, "ana": oku("ana", d["ana"]), "sayfalar": [oku(i, v) for i, v in enumerate(dolu)]}
            if isinstance(notlar := d.get("notlar"), list):
                b["notlar"] = [str(n)[:EN_COK_NOT] for n in [*notlar, *[""] * len(dolu)][:len(dolu)]]
            analar, hangi = d.get("analar"), d.get("hangi")
            if isinstance(analar, list) and isinstance(hangi, list) and len(analar) <= EN_COK_ANA:
                b["analar"] = [(str(a["ad"])[:40], oku(f"ana{i}", a["dolu"])) for i, a in enumerate(analar, 1)]
                b["hangi"] = [n if type(n) is int and -1 <= n <= len(analar) else 0 for n in [*hangi, *[0] * len(dolu)][:len(dolu)]]
            return b
    except (zipfile.BadZipFile, KeyError, TypeError, ValueError) as e:
        raise ValueError(f"Belge okunamadı: {e}") from e


def pdf_yaz(yol, belge, tasma=False, cmyk=False, profil=None, isaret=False):
    """Bütün sayfaları gerçek boyunda PDF'e yazar; yazı ve şekiller vektör kalır. tasma: kesim payı da sayfaya katılır.
    cmyk: renkler matbaa için çevrilir (profil: matbaa.profil_ac). isaret: sayfanın dışına köşe kesim çizgileri eklenir."""
    b = belge["bilgi"]
    pay = px(b, b["tasma"]) if tasma else 0
    t = pay + (px(b, ISARET) if isaret else 0)
    w, h = b["w"] + 2 * t, b["h"] + 2 * t
    tampon = QBuffer()
    tampon.open(QBuffer.WriteOnly)
    y = QPdfWriter(tampon)
    y.setCreator("Tayf")
    y.setResolution(b["dpi"])
    # shortcut: Qt sayfayı tam punto (0,35 mm) yazar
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
        if isaret:
            _isaret_ciz(c, b, pay)
            c.setClipRect(QRectF(-pay, -pay, b["w"] + 2 * pay, b["h"] + 2 * pay))
        katmanlar = sayfada(belge, i)
        # shortcut: Qt'nin PDF'i karışım modu ve yumuşak kırpma bilmez; öyle bir katman ve altındakiler belge çözünürlüğünde tek resim olur
        n = max((j + 1 for j, k in enumerate(katmanlar) if k.gorunur and (k.ayar or k.stil or k.kirp and yol_kirpmasi(katmanlar, j) is None or k.karisim != "Normal")), default=0)
        if n:
            im = bos(math.ceil(b["w"] + 2 * pay), math.ceil(b["h"] + 2 * pay))
            if any(k.gorunur and k.karisim != "Normal" for k in katmanlar[:n]):
                im.fill(Qt.white)  # ekrandaki gibi kâğıtla karışsın
            katmanlari_ciz(im, katmanlar[:n], QTransform().translate(pay, pay))
            c.drawImage(QPointF(-pay, -pay), im)
        for j, k in enumerate(katmanlar[n:], n):
            if k.gorunur and not kirpma_gizli(katmanlar, j):
                c.save()
                if k.kirp:
                    c.setClipPath(yol_kirpmasi(katmanlar, j), Qt.IntersectClip)
                k.ciz(c, max(1, 300 / b["dpi"]))
                c.restore()
        c.restore()
    c.end()
    veri = bytes(tampon.data())
    if cmyk:
        punto = 72 / b["dpi"]
        veri = matbaa.cevir(veri, profil, (t * punto, (t - pay) * punto))
    dosya.bayt_yaz(yol, veri)


def _isaret_ciz(c, b, pay):
    """Köşelerde kesim yerini gösteren çizgiler; taşma payının dışında kalır, kesilince gider."""
    uz, bosluk = px(b, ISARET - 1), pay + px(b, 0.5)
    c.setPen(QPen(Qt.black, px(b, 0.1), cap=Qt.FlatCap))
    for x, sx in ((0, -1), (b["w"], 1)):
        for y, sy in ((0, -1), (b["h"], 1)):
            c.drawLine(QLineF(x + sx * bosluk, y, x + sx * (bosluk + uz), y))
            c.drawLine(QLineF(x, y + sy * bosluk, x, y + sy * (bosluk + uz)))


# ---------- tuval ----------

def fotograf_degistir(L, i, im):
    """L'deki i. katmanın fotoğrafı im olur: ortası ve kapladığı alan aynı kalır, çerçevesini dolduruyorsa yine doldurur. Kırpma değişmiş olabilir."""
    k = L[i]
    (w, h), (w2, h2) = k.boyut(), (im.width(), im.height())

    def tasma():  # çerçevenin fotoğraftan taşma oranı; 1'den küçükse fotoğraf çerçeveyi dolduruyor
        c, (gw, gh) = L[taban(L, i)], k.boyut()
        n = [k.matris().inverted()[0].map(p) for p in c.koseler()]
        return max(max(abs(p.x() / gw - 0.5), abs(p.y() / gh - 0.5)) * 2 for p in n)
    cerceveli = k.kirp and not k.pers and taban(L, i) is not None
    dolu = cerceveli and tasma() < 1.01
    if k.maske and (w, h) != (w2, h2):
        k.maske = maske_resmi(cv2.resize(dizi(k.maske)[:, :w], (w2, h2)))
    if k.pers:  # aynı dört köşeye oturur
        a, b, c, d, e, f = k.pers
        k.pers = a * w / w2, b * w / w2, c * w / w2, d * h / h2, e * h / h2, f * h / h2
    else:
        k.olcek *= math.sqrt(w * h / (w2 * h2))
    k.im = im
    k.degisti()
    if dolu:
        k.olcek *= max(1, tasma())


class SayfaTuvali(DuzenTuvali):
    en_az = 0
    komsu_tiklandi = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.kareli = QBrush(Qt.white)  # kâğıt
        self.altlik, self.ustluk, self.bilgi, self.karsi, self.akis_no = [], [], BILGI, None, {}  # akis_no: id(katman) -> zincirdeki sırası
        self.yer, self.komsu, self.komsu_resmi = 0, None, None  # komsu: kitap düzeninde karşı sayfa (yönü, sırası); resmi: boyalı hâli

    def alan(self):
        t = px(self.bilgi, self.bilgi["tasma"])
        return QRectF(-t, -t, self.w + 2 * t, self.h + 2 * t)

    def sigdir_orani(self):
        return min(max(self.width() - 40, 1) / (2 * self.w), super().sigdir_orani()) if self.komsu else super().sigdir_orani()

    def sigdir_merkezi(self):
        return QPointF(self.w * (1 + self.komsu[0]) / 2, self.h / 2) if self.komsu else super().sigdir_merkezi()

    def _komsu_yeri(self):
        return QRectF(self.w * self.komsu[0], 0, self.w, self.h)

    def yan_ciz(self, c, T):
        """Karşı sayfa soluk görünür; tıklanınca açılır."""
        if self.komsu and self.komsu_resmi:
            r = T.mapRect(self._komsu_yeri())
            c.fillRect(r, Qt.white)
            c.setRenderHint(QPainter.SmoothPixmapTransform)
            c.setOpacity(0.55)
            c.drawPixmap(r, self.komsu_resmi, QRectF(self.komsu_resmi.rect()))
            c.setOpacity(1)
            x = r.left() if self.komsu[0] > 0 else r.right()
            c.setPen(QPen(QColor(0, 0, 0, 90), 1))  # cilt yeri
            c.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))

    def cizilecek(self):
        return self.altlik + self.katmanlar + self.ustluk

    def mousePressEvent(self, e):
        q = self.tuvale(e.localPos()) if self.w else None
        if q and self.arac == "damlalik" and e.button() == Qt.LeftButton:  # kâğıt ve ana sayfa da görünen renktir
            im = bos(1, 1)
            im.fill(Qt.white)
            katmanlari_ciz(im, self.cizilecek(), QTransform().translate(-math.floor(q.x()), -math.floor(q.y())))
            self.renk_alindi.emit(im.pixelColor(0, 0))
            return
        if q and self.komsu and self.arac == "tasi" and e.button() == Qt.LeftButton and self._komsu_yeri().contains(q) \
                and self._tutulan_yer(e.localPos()) == "tasi" and self._altindaki(q) is None:
            self.komsu_tiklandi.emit()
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
        kutular, g = sutunlar(b, self.yer), izgara(b)
        if g and kutular and g[0] * T.m11() >= 4:  # uzaktan bakınca çizgiler birbirine girmesin
            c.setPen(QPen(QColor(74, 144, 217, 90), 1))
            for i in range(int(max(0, self.h - 2 * kenar) / g[0] + 1e-6) + 1):
                a = T.map(QPointF(kutular[0][0], g[1] + i * g[0]))
                c.drawLine(a, QPointF(T.map(QPointF(kutular[-1][1], 0)).x(), a.y()))
        c.setPen(QPen(QColor("#4a90d9"), 1, Qt.DashLine))
        for sol, sag in kutular:
            if self.h > 2 * kenar:
                c.drawRect(T.mapRect(QRectF(sol, kenar, sag - sol, self.h - 2 * kenar)))

    def _tasanlari_ciz(self, c, T):
        c.setBrush(Qt.NoBrush)
        for k in self.katmanlar:  # akan yazının kutuları: boşsa da yeri ve sırası belli olsun
            if k.gorunur and k.yazi and k.yazi.get("akis"):
                w, h = k.boyut()
                kose = (k.matris() * T).map(QPolygonF(QRectF(0, 0, w, h)))
                c.setPen(QPen(QColor("#4a90d9"), 1, Qt.DotLine))
                c.drawPolygon(kose)
                r = QRectF(kose[0].x(), kose[0].y() - 16, 34, 15)
                c.fillRect(r, QColor("#4a90d9"))
                c.setPen(Qt.white)
                c.drawText(r, Qt.AlignCenter, f"≫ {self.akis_no.get(id(k), '')}")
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
        self.eski = bilgi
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
        self.k["izgara"] = o = QDoubleSpinBox()
        o.setRange(*EK_SINIR["izgara"])
        o.setSpecialValueText("Yok")
        o.setValue(bilgi.get("izgara", 0))
        o.setToolTip("Yan yana sütunların satırları aynı hizada dursun diye sayfaya çizilen çizgiler. Yazının satır aralığı kadar ver, örneğin 14.")
        f.addRow("Taban çizgisi ızgarası (punto)", o)
        self.kitap = QCheckBox("Kitap düzeni: sayfalar karşılıklı")
        self.kitap.setToolTip("İlk sayfa kapaktır, sonrakiler ikişer ikişer yan yana görünür. Ana sayfadaki öğeler sol sayfada karşı kenara geçer.")
        self.kitap.setChecked(bool(bilgi.get("kitap")))
        f.addRow(self.kitap)
        self.k["cilt"] = o = QDoubleSpinBox()
        o.setRange(*EK_SINIR["cilt"])
        o.setValue(bilgi.get("cilt", 0))
        o.setEnabled(self.kitap.isChecked())
        o.setToolTip("Cildin yuttuğu yer: iki sayfanın birleştiği kenara eklenen boşluk")
        self.kitap.toggled.connect(o.setEnabled)
        f.addRow("Cilt payı (mm)", o)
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
        d = {**{a: o.value() for a, o in self.k.items()}, "kitap": int(self.kitap.isChecked())}
        return {a: v for a, v in d.items() if v or a in BILGI or a in self.eski}  # kullanılmayan yeni ayar belgeye yazılmaz


# ---------- pencere ----------

class Sayfa(DuzenStudyo):
    """s.katmanlar açık sayfanın canlı kopyasıdır. sayfalar ve ana'daki katmanlar hiç değişmez, geçmişle paylaşılır."""
    AD, BOLUM, RENK_ADI, CIZIM = "Ulukayın", 3, "Çizim rengi", True
    UZANTI, TUR, SAHNE = ".tsf", "Sayfa belgesi (*.tsf)", SayfaTuvali
    METIN = Metin
    ACMA = ("Belge aç", "klasor")
    OZET = "Sayfa özeti"
    VARSAYILAN = BILGI  # yeni belgenin ayarları
    ana_sec = None  # ana sayfa listesi; Umay'da yok
    belge_acildi = pyqtSignal()  # dosyadan
    CIKTI = ("pdf", "png", "jpg")  # dışa aktarma türleri, ilki önerilen
    GONDER = (("Ülgen'e, yeni tuval olarak", "tuval", "katmanlar"), ("Ülgen'deki işe katman olarak", "katman", "yeni"),
              ("Akana'daki tahtaya", "tahta", "tahta"), ("Mockup'a: ürünün üstünde göster", "mockup", "mockup"))

    def __init__(self):
        super().__init__()
        self._renk_yaz(QColor("#222222"))
        self._arac("tasi")

    def _panel_kur(self):
        self.sayfalar, self.ana, self.yer, self.bilgi = [], [], 0, BILGI  # yer: açık sayfa, -1 ana sayfa, -2 ve altı öbür ana sayfalar
        self.analar, self.hangi = [], []  # öbür ana sayfalar (ad, katmanlar); her sayfanın ana sayfası (ana_sayfasi)
        self.notlar = []  # sayfaların sunum notları; hiç not yoksa boş
        self.not_bekle = QTimer(self, singleShot=True, interval=700, timeout=self._notu_yaz)
        self._komsu_eski = None
        self.s.komsu_tiklandi.connect(self._komsuya_git)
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
        self.akis_d = QPushButton(tema.simge("saga_ok"), " Akan yazı")
        self.akis_d.setToolTip("Sığmayan yazıyı başka kutuya ya da yeni sayfalara akıtır")
        if self.BOLUM == 3:
            m = QMenu(self.akis_d)
            tema.menu_tak(self.akis_d, m)
            self._akis_eylemleri(m)
        f.addWidget(self.akis_d)
        self.kutu_tasti = QLabel("Metin kutuya sığmıyor, sonu görünmüyor.", wordWrap=True)
        self.kutu_tasti.setObjectName("hata")
        f.addWidget(self.kutu_uydur)
        f.addWidget(self.kutu_tasti)
        d = self.secili_ic
        self.kutu_izgara = QCheckBox("Taban çizgisine oturt")
        self.kutu_izgara.setToolTip("Satırlar sayfadaki ızgaraya oturur, yan yana sütunlar aynı hizada durur")
        self.kutu_izgara.clicked.connect(self.izgaraya_oturt)
        f.insertWidget(f.indexOf(self.kutu_aralik) + 1, self.kutu_izgara)
        if self.BOLUM != 3:
            self.kutu_izgara.hide()
        d.insertWidget(d.indexOf(self.vektor_panel), self.kutu_panel)
        self._sayfa_paneli()

    # --- sunum ---

    def _ozet_kur(self):
        super()._ozet_kur()
        if self.BOLUM == 3:
            d = kart(self.ozellikler.layout(), "Sunum")
            self.sunum_kart = d.parentWidget()
            self.ozellikler.layout().insertWidget(1, self.sunum_kart)
            self.gecis_sec = QComboBox()
            self.gecis_sec.setAccessibleName("Sayfa geçişi")
            self.gecis_sec.addItems([f"Geçiş: {a.lower()}" for a in hareket.GECISLER])
            self.gecis_sec.activated.connect(self._sayfa_gecisi_yaz)
            d.addWidget(self.gecis_sec)
            self._sunum_bolumu(d)
            self.sunum_kart.hide()

    def _sunum_bolumu(self, d):
        """Açık sayfanın notu ve başlatma düğmesi."""
        self.not_kutu = QPlainTextEdit(tabChangesFocus=True)
        self.not_kutu.setAccessibleName("Bu sayfanın notu")
        self.not_kutu.setPlaceholderText("Bu sayfanın notu. Sunarken ikinci ekranda ya da N tuşuyla görünür, çıktıya girmez.")
        self.not_kutu.setFixedHeight(96)
        self.not_kutu.textChanged.connect(self.not_bekle.start)
        d.addWidget(self.not_kutu)
        b = QPushButton(tema.simge("goz"), " Sunumu başlat")
        b.setToolTip("Sayfalar açık olandan başlayarak tam ekran gösterilir")
        b.clicked.connect(lambda: self.sunum())
        d.addWidget(b)

    def _ozet_goster(self):
        super()._ozet_goster()
        if self.BOLUM == 3:
            self.sunum_kart.setVisible(not self.ozet_kart.isHidden())
            self.gecis_sec.setCurrentIndex(self.bilgi.get("gecis", 0))
            self._not_goster()

    def _not_goster(self):
        metin = self._notlar()[self.yer] if 0 <= self.yer < len(self.sayfalar) else ""
        self.not_kutu.setEnabled(0 <= self.yer < len(self.sayfalar))
        if not self.not_bekle.isActive() and self.not_kutu.toPlainText() != metin:
            self.not_kutu.blockSignals(True)
            self.not_kutu.setPlainText(metin)
            self.not_kutu.blockSignals(False)

    def _notu_yaz(self):
        """Yazılan not tek adımda belgeye girer."""
        self.not_bekle.stop()
        n, metin = self._notlar(), self.not_kutu.toPlainText()[:EN_COK_NOT]
        if 0 <= self.yer < len(n) and n[self.yer] != metin:
            n[self.yer] = metin
            self.notlar = n if any(n) else []
            self.adim()

    def _bekleyeni_yaz(self):
        if self.not_bekle.isActive():
            self._notu_yaz()
        super()._bekleyeni_yaz()

    def _sayfa_gecisi_yaz(self, i):
        if self.s.w and i != self.bilgi.get("gecis", 0):
            self._bitir()
            self.bilgi = {**self.bilgi, "gecis": i}
            self.adim()

    def sunum(self):
        import slayt  # slayt bu modülü kullanıyor
        if self.s.w:
            self._bitir()
            slayt.Slayt(self, self._belge(), max(0, self.yer)).exec_()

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
        self.ana_d.clicked.connect(lambda: self.sayfaya_git(self._ana_yeri(self.yer) if self.yer >= 0 else 0))
        d.addWidget(self.ana_d)
        self.ana_sec = QComboBox()
        self.ana_sec.setAccessibleName("Bu sayfanın ana sayfası")
        self.ana_sec.activated.connect(self._ana_secildi)
        d.addWidget(self.ana_sec)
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
        if self.BOLUM == 3:
            dosya_menu = next(x for x in self.menuBar().findChildren(QMenu) if e["Dışa aktar..."] in x.actions())
            profil = QAction("Matbaa renk profili...", self)
            profil.triggered.connect(lambda: self.profil_sec())
            dosya_menu.insertAction(dosya_menu.actions()[dosya_menu.actions().index(e["Dışa aktar..."]) + 1], profil)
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
        E(m, "Ana sayfayı düzenle", lambda: self.sayfaya_git(self._ana_yeri(self.yer)))
        if self.BOLUM == 3:
            E(m, "Yeni ana sayfa...", self.ana_ekle)
            self.e_ana_ad = E(m, "Ana sayfanın adını değiştir...", self.ana_adla)
            self.e_ana_sil = E(m, "Ana sayfayı sil", self.ana_sil)
        E(m, "Sayfa numarası ekle", self.numara_ekle)
        m.addSeparator()
        if self.BOLUM == 3:
            a = self.akis_menu = m.addMenu("Akan yazı")
            self._akis_eylemleri(a)
            E(m, "Yazıyı taban çizgisine oturt", lambda: self.izgaraya_oturt())
            E(m, "Kitap düzeni", lambda: self.s.w and self.belge_ayarla({**self.bilgi, "kitap": 1 - self.bilgi.get("kitap", 0)})).setToolTip("Sayfalar karşılıklı görünür")
            m.addSeparator()
        E(m, "Sunumu başlat", self.sunum, "Ctrl+F5").setToolTip("Sayfalar sırayla tam ekran gösterilir; notların ikinci ekranda ya da N tuşuyla görünür")
        E(m, "Listeden üret...", self.listeden_uret)
        E(m, "Belge ayarları...", self.belge_ayarlari)

    # --- belge ---

    def belge_ac(self, w, h, katmanlar, ad, kaynak=None, proje=None, belge=None):
        belge = belge or {"bilgi": {**self.VARSAYILAN, "w": w, "h": h}, "ana": [], "sayfalar": [katmanlar]}
        self.bilgi, self.ana, self.sayfalar, self.yer = belge["bilgi"], belge["ana"], belge["sayfalar"], 0
        self.analar, self.hangi = list(belge.get("analar") or []), list(belge.get("hangi") or [])
        self.notlar = list(belge.get("notlar") or [])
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
        return {"bilgi": self.bilgi, "ana": self.ana, "sayfalar": self.sayfalar, "yer": self.yer, "analar": self.analar, "hangi": self.hangi, "notlar": self.notlar}

    def _yazici(self, w, h, katmanlar):
        b = {"bilgi": self.bilgi, "ana": [k.kopya() for k in self.ana], "sayfalar": [[k.kopya() for k in s] for s in self.sayfalar],
             "analar": [(ad, [k.kopya() for k in L]) for ad, L in self.analar], "hangi": self.hangi, "notlar": self.notlar}
        return lambda yol: belge_yaz(yol, b)

    def _projeyi_ac(self, yol, ad, proje=None):
        self._hazir_ac(belge_oku(yol), ad, proje)
        self.belge_acildi.emit()

    def _hazir_ac(self, b, ad, proje=None):
        self.belge_ac(b["bilgi"]["w"], b["bilgi"]["h"], [k.kopya() for k in b["sayfalar"][0]], ad, None, proje, b)

    def _kapak_resmi(self):
        import sablon
        return sablon.kucuk_resim(self.s.w, self.s.h, sayfada(self._belge(), 0))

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
            self.analar = [(ad, self._uydur(L, w, h, w2, h2)) for ad, L in self.analar]
            self.s.w, self.s.h, self.s.oran = w2, h2, None
        if izgara(bilgi) != izgara(self.bilgi):
            self.ana, self.sayfalar = self._izgarala(self.ana, bilgi), [self._izgarala(s, bilgi) for s in self.sayfalar]
            self.analar = [(ad, self._izgarala(L, bilgi)) for ad, L in self.analar]
        self.bilgi = bilgi
        self._yukle(self.yer)
        self.adim()

    @staticmethod
    def _izgarala(L, bilgi):
        """Izgaraya oturan kutular belgenin yeni ızgarasına geçer. Geçmişle paylaşılan katman kopyalanır."""
        g, yeni = izgara(bilgi), []
        for k in L:
            if k.yazi and k.yazi.get("izgara"):
                k = k.kopya()
                k.yazi = {a: v for a, v in k.yazi.items() if a != "izgara"} | ({"izgara": g} if g else {})
                k.degisti()
            yeni.append(k)
        return yeni

    def _komsuya_git(self):
        s, (yon, yer) = self.s, self.s.komsu
        if s.oran:  # yakından bakarken görünen yer kaymasın
            s.merkez = s.merkez - QPointF(yon * s.w, 0)
        self.sayfaya_git(yer)

    def _komsu_kur(self):
        """Kitap düzeninde karşı sayfayı bulur; resmi yalnız değiştiyse yeniden çizilir."""
        i, s = self.yer, self.s
        j = (i + 1 if i % 2 else i - 1) if self.bilgi.get("kitap") and i > 0 else -1
        s.komsu = (1 if j > i else -1, j) if 0 < j < len(self.sayfalar) else None
        if not s.komsu:
            s.komsu_resmi = self._komsu_eski = None
            return
        anahtar = self.sayfalar[j], ana_sayfasi(self._belge(), j), self.bilgi, j
        if not self._komsu_eski or any(a is not b for a, b in zip(anahtar, self._komsu_eski)):
            self._komsu_eski, o = anahtar, min(1, 1400 / max(s.w, s.h))
            im = bos(max(1, round(s.w * o)), max(1, round(s.h * o)))
            katmanlari_ciz(im, sayfada(self._belge(), j), QTransform.fromScale(o, o), None, lambda k: o)
            s.komsu_resmi = QPixmap.fromImage(im)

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
        s.katmanlar = [k.kopya() for k in (self.sayfalar[yer] if yer >= 0 else self.ana if yer == -1 else self.analar[-yer - 2][1])]
        s.aktif = len(s.katmanlar) - 1
        s.kalem = s.nokta = s.tut = s.tutulan = s.sekil = s.toplu = s.lastik = s.tek = None

    def sayfaya_git(self, yer):
        """yer: sayfa sırası, -1 ana sayfa. Geçiş geri alınacak bir adım sayılmaz."""
        self._bitir()
        if yer != self.yer:
            self._yukle(yer)
        self._yenile()

    # --- Ayzıt'a bağlı fotoğraflar ---

    def _butun_listeler(self):
        """Belgedeki bütün katman listeleri; açık olanın canlı hâli."""
        return [self.s.katmanlar, *(L for i, L in enumerate(self.sayfalar) if i != self.yer), *([self.ana] if self.yer != -1 else []),
                *(L for i, (_, L) in enumerate(self.analar) if -i - 2 != self.yer)]

    def bagli_fotograflar(self):
        """{fotoğrafın yolu: belgedeki kopyalarının ayarları}"""
        d = {}
        for k in (k for L in self._butun_listeler() for k in L if k.bagli):
            d.setdefault(k.bagli["yol"], []).append(k.bagli["ayar"])
        return d

    def fotograflari_tazele(self, gelenler):
        """gelenler: [(yol, ayar, resim)]. Bütün sayfalardaki eski kopyalar tek adımda yenilenir; yerleri ve çerçeveleri değişmez."""
        yeni, sayi = {yol: (ayar, im) for yol, ayar, im in gelenler}, 0

        def eski(k):
            return bool(k.bagli) and k.bagli["yol"] in yeni and k.bagli["ayar"] != yeni[k.bagli["yol"]][0]

        def tazele(L, canli=False):
            nonlocal sayi
            if not any(map(eski, L)):
                return L
            L = L if canli else [k.kopya() if eski(k) else k for k in L]  # geçmişteki sayfalar olduğu gibi kalır
            for i, k in enumerate(L):
                if eski(k):
                    ayar, im = yeni[k.bagli["yol"]]
                    fotograf_degistir(L, i, im)
                    k.bagli = {"yol": k.bagli["yol"], "ayar": ayar}
                    sayi += 1
            return L
        self._bekleyeni_yaz()
        temiz = self.sira == self.kayitli
        tazele(self.s.katmanlar, True)
        self.sayfalar = [L if i == self.yer else tazele(L) for i, L in enumerate(self.sayfalar)]
        self.ana = self.ana if self.yer == -1 else tazele(self.ana)
        self.analar = [(ad, L if -i - 2 == self.yer else tazele(L)) for i, (ad, L) in enumerate(self.analar)]
        if not sayi:
            return
        self.adim()
        if temiz:  # dosya da açılınca kendisi yenilenir, kaydetmek zorunlu değil
            self.kayitli = self.sira
            self._yenile()
        self.bildir("✓ Fotoğraf Ayzıt'taki yeni hâliyle güncellendi" if sayi == 1 else f"✓ {sayi} fotoğraf Ayzıt'taki yeni hâliyle güncellendi")
        self.bildirim_sure.start()

    def bagli_adlandir(self, yeni):
        """Fotoğrafın dosya adı değişti: {eski yol: yeni yol}. Geri alma adımlarındaki kopyalar da izler."""
        belgeler = [self._belge(), *(b for _, b in self.belgeler.values())]
        for k in (k for L in (self.s.katmanlar, *(L for b in belgeler for L in (b["ana"], *b["sayfalar"], *(x for _, x in b["analar"])))) for k in L):
            if k.bagli and k.bagli["yol"] in yeni:
                k.bagli = {**k.bagli, "yol": yeni[k.bagli["yol"]]}

    def _sayfalari_yaz(self, sayfalar, yer, hangi=None, eski=None):
        """hangi: sayfaların ana sayfaları; sayfa sayısı değişmediyse verilmez. eski: her sayfanın önceki sırası, yeni sayfada None; notlar onu izler."""
        if eski is not None and self.notlar:
            n = self._notlar()
            self.notlar = [n[i] if i is not None else "" for i in eski]
        self.sayfalar = sayfalar
        if hangi is not None:
            self.hangi = hangi if any(hangi) else []
        self._yukle(yer)
        self.adim()

    def _yeni_sayfa(self, katmanlar, asil=None):
        if len(self.sayfalar) >= EN_COK:
            self.statusBar().showMessage(f"Bir belgede en çok {EN_COK} sayfa olur.", 6000)
            return
        yer = self.yer + 1 if self.yer >= 0 else len(self.sayfalar)
        h = self._hangiler()  # yeni sayfa, yanında açıldığı sayfanın ana sayfasını alır
        self._sayfalari_yaz([*self.sayfalar[:yer], katmanlar, *self.sayfalar[yer:]], yer, [*h[:yer], h[yer - 1] if yer else 0, *h[yer:]],
                             [*range(yer), asil, *range(yer, len(h))])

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
            self._yeni_sayfa(self.sayfalar[self.yer], self.yer)

    def sayfa_sil(self):
        if not self._sayfada():
            return
        if len(self.sayfalar) < 2:
            self.statusBar().showMessage("Son sayfa silinemez.", 5000)
            return
        kalan = self.sayfalar[:self.yer] + self.sayfalar[self.yer + 1:]
        h = self._hangiler()
        self._sayfalari_yaz(kalan, min(self.yer, len(kalan) - 1), h[:self.yer] + h[self.yer + 1:],
                             [i for i in range(len(h)) if i != self.yer])

    def sayfa_tasi(self, yon):
        if self._sayfada() and 0 <= self.yer + yon < len(self.sayfalar):
            s, i, j = list(self.sayfalar), self.yer, self.yer + yon
            h = self._hangiler()
            sira = list(range(len(s)))
            s[i], s[j], h[i], h[j], sira[i], sira[j] = s[j], s[i], h[j], h[i], j, i
            self._sayfalari_yaz(s, j, h, sira)

    def _notlar(self):
        return [*self.notlar, *[""] * len(self.sayfalar)][:len(self.sayfalar)]

    # --- ana sayfalar ---

    def _hangiler(self):
        return [*self.hangi, *[0] * len(self.sayfalar)][:len(self.sayfalar)]

    def _ana_yeri(self, yer):
        """Sayfanın ana sayfasını düzenlemek için gidilecek yer; ana sayfası yoksa asıl ana sayfa."""
        return yer if yer < 0 else -1 - max(0, self._hangiler()[yer] if yer < len(self.sayfalar) else 0)

    def _ana_adlari(self):
        return ["Ana sayfa", *(ad for ad, _ in self.analar)]

    def _ana_secildi(self, i):
        """Listeden seçim: sayfa açıkken o sayfanın ana sayfası olur, ana sayfa açıkken düzenlenecek olan açılır."""
        v = self.ana_sec.itemData(i)
        if v == "yeni":
            self.ana_ekle()
        elif self.yer < 0:
            self.sayfaya_git(-1 - v)
        else:
            self.ana_ver(v)
        self._ana_goster()

    def ana_ver(self, n):
        """Açık sayfanın ana sayfası: 0 asıl, 1 ve üstü öbürleri, -1 yok."""
        self._bitir()
        h = self._hangiler()
        if h[self.yer] != n:
            h[self.yer] = n
            self.hangi = h if any(h) else []
            self.adim()

    def ana_ekle(self):
        if len(self.analar) >= EN_COK_ANA:
            self.statusBar().showMessage(f"Bir belgede en çok {EN_COK_ANA + 1} ana sayfa olur.", 6000)
            return
        ad, tamam = QInputDialog.getText(self, "Yeni ana sayfa", "Adı (kapak, bölüm başı gibi):", text=f"Ana sayfa {len(self.analar) + 2}")
        if tamam and ad.strip():
            self.ana_yaz(ad.strip()[:40])

    def ana_yaz(self, ad, katmanlar=()):
        """Yeni ana sayfa ekler, açık sayfaya verir ve düzenlemek için açar."""
        self._bitir()
        self.analar = [*self.analar, (ad, list(katmanlar))]
        if self.yer >= 0:
            self.hangi = self._hangiler()
            self.hangi[self.yer] = len(self.analar)
        self._yukle(-1 - len(self.analar))
        self.adim()

    def _oteki_anada(self):
        if self.yer > -2:
            self.statusBar().showMessage("Önce soldaki listeden eklediğin ana sayfalardan birini aç.", 6000)
        return self.yer <= -2

    def ana_adla(self):
        if self._oteki_anada():
            i = -self.yer - 2
            ad, tamam = QInputDialog.getText(self, "Ana sayfanın adı", "Adı:", text=self.analar[i][0])
            if tamam and ad.strip():
                self._bitir()
                self.analar = [*self.analar[:i], (ad.strip()[:40], self.analar[i][1]), *self.analar[i + 1:]]
                self.adim()

    def ana_sil(self):
        """Silinen ana sayfayı kullanan sayfalar asıl ana sayfaya döner."""
        if self._oteki_anada():
            self._bitir()
            n = -self.yer - 1
            self.analar = self.analar[:n - 1] + self.analar[n:]
            h = [0 if x == n else x - (x > n) for x in self._hangiler()]
            self.hangi = h if any(h) else []
            self._yukle(-1)
            self.adim()

    def _ana_goster(self):
        o = self.ana_sec
        o.clear()
        for i, ad in enumerate(self._ana_adlari()):
            o.addItem(ad if self.yer < 0 else f"Ana: {ad[0].lower() + ad[1:] if not i else ad}", i)
        if self.yer >= 0:
            o.addItem("Ana: yok", -1)
        o.addItem("Yeni ana sayfa...", "yeni")
        o.setToolTip("Düzenlenen ana sayfa" if self.yer < 0 else "Bu sayfanın altında görünen ana sayfa")
        o.setCurrentIndex(o.findData(-1 - self.yer if self.yer < 0 else (self._hangiler() or [0])[min(self.yer, max(len(self.sayfalar) - 1, 0))]))
        for e in (self.e_ana_ad, self.e_ana_sil):
            e.setEnabled(self.yer <= -2)

    # --- akan yazı ---

    def _akis_eylemleri(self, m):
        for x in (("Taşanı yeni sayfalara akıt", "Kutuya sığmayan yazı için aynı yerde kutusu olan sayfalar açar", self.akis_sayfalara),
                             ("Taşanı yeni kutuya akıt", "Bu sayfaya bir kutu daha koyar, yazı orada sürer", self.akis_kutuya),
                             ("Seçili kutuları bağla", "Seçtiğin metin kutularını soldan sağa, yukarıdan aşağı tek yazı yapar", self.akis_bagla), None,
                             ("Önceki kutuya git", "", lambda: self.akis_git(-1)), ("Sonraki kutuya git", "", lambda: self.akis_git(1)), None,
                             ("Akıştan çıkar", "Kutu kendi yazısıyla kalır, öbürleri aralarında akmayı sürdürür", self.akis_cikar)):
            if not x:
                m.addSeparator()
            else:
                self._eylem(m, x[0], x[2]).setToolTip(x[1] or x[0])
        m.setToolTipsVisible(True)

    def _akis_kutusu(self):
        """Seçili metin kutusu; akışa uygun değilse nedenini yazar."""
        self._bitir()
        k = self.s.katman()
        neden = ("Ana sayfadaki yazı akmaz; önce bir sayfaya geç." if self.yer < 0 else "Önce bir metin kutusu seç." if not k or not k.yazi else
                 "Yazıya önce genişlik ver: sağda Metin kutusu > Genişlik." if not k.kutulu() else "Öğe kilitli." if k.kilit else "")
        if neden:
            self.statusBar().showMessage(neden, 7000)
            return None
        return k

    def _canli_sayfalar(self):
        return [self.s.katmanlar if i == self.yer else L for i, L in enumerate(self.sayfalar)]

    def _zincir(self, k):
        """k'nin akışındaki kutular, sırayla: [(sayfa, sıra, katman)]."""
        return akis.zincirler(self._canli_sayfalar())[0].get(k.yazi["akis"]["id"], []) if k.yazi.get("akis") else [(self.yer, 0, k)]

    def _tasan(self, k):
        """Akışın son kutusu ve ona sığmayan yazı."""
        son = self._zincir(k)[-1]
        return son, son[2].yazi["metin"][akis.sigan(son[2], son[2].yazi["metin"]):]

    def _yeni_halka(self, son, i):
        """Zincirin sonuna eklenecek kutu, son kutunun kopyası."""
        y, a = son.kopya(), son.yazi["akis"]
        y.yazi = {**y.yazi, "metin": "", "akis": {**a, "sira": a["sira"] + i, "bas": len(a["tam"]), "uz": 0, "ek": ""}}
        y.degisti()
        return y

    def akis_sayfalara(self):
        k = self._akis_kutusu()
        if not k:
            return
        (sayfa, _, son), kalan = self._tasan(k)
        if not kalan:
            self.statusBar().showMessage("Bütün yazı sığıyor, akacak bir şey yok.", 6000)
            return
        if not son.yazi.get("akis"):
            akis.yeni(son)
        yeni = []
        while kalan and len(self.sayfalar) + len(yeni) < EN_COK:
            n = akis.sigan(son, kalan)
            if not n:
                self.statusBar().showMessage("Kutu bir satır bile almıyor; önce yüksekliğini artır.", 7000)
                return
            yeni.append([self._yeni_halka(son, len(yeni) + 1)])
            kalan = kalan[n:]
        h, L = self._hangiler(), self._canli_sayfalar()
        L[self.yer] = [x.kopya() for x in L[self.yer]]
        self._sayfalari_yaz([*L[:sayfa + 1], *yeni, *L[sayfa + 1:]], self.yer, [*h[:sayfa + 1], *[h[sayfa]] * len(yeni), *h[sayfa + 1:]],
                             [*range(sayfa + 1), *[None] * len(yeni), *range(sayfa + 1, len(h))])
        self.bildir(f"✓ Yazı {len(yeni)} yeni sayfaya aktı" + (f"; belge {EN_COK} sayfaya ulaştı, kalanı sığmadı" if kalan else ""))
        self.bildirim_sure.start()

    def akis_kutuya(self):
        k = self._akis_kutusu()
        if not k:
            return
        (sayfa, _, son), _ = self._tasan(k)
        if not son.yazi.get("akis"):
            akis.yeni(son)
        if sayfa != self.yer:
            self.sayfaya_git(sayfa)
            son = self._zincir(next(x for x in self.s.katmanlar if x.yazi and x.yazi.get("akis", {}).get("id") == son.yazi["akis"]["id"]))[-1][2]
        y, (w, h) = self._yeni_halka(son, 1), (v * son.olcek for v in son.boyut())
        ara = max(px(self.bilgi, self.bilgi["aralik"]), 4)
        if son.x + w * 1.5 + ara <= self.s.w:  # yanına, sığmıyorsa altına, o da olmazsa biraz kaydırıp üstüne
            y.x += w + ara
        elif son.y + h * 1.5 + ara <= self.s.h:
            y.y += h + ara
        else:
            y.x, y.y = y.x + ara, y.y + ara
        self.katman_ekle(y)
        self._arac("tasi")

    def akis_bagla(self):
        self._bitir()
        L = [k for k in self.s.secililer() if isinstance(k, Metin) and k.kutulu()]
        if self.yer < 0 or len(L) < 2:
            self.statusBar().showMessage("Bir sayfada en az iki metin kutusu seç: Shift ile tıkla.", 7000)
            return

        def once(a, b):
            r, q = (x.matris().mapRect(QRectF(0, 0, *x.boyut())) for x in (a, b))
            return -1 if r.right() <= q.left() + 0.1 * r.width() else 1 if q.right() <= r.left() + 0.1 * q.width() else -1 if r.top() <= q.top() else 1
        L.sort(key=cmp_to_key(once))
        if any(k.yazi.get("akis") for k in L[1:]) or L[0].yazi.get("akis") and self._zincir(L[0])[-1][2] is not L[0]:
            self.statusBar().showMessage("Bu kutulardan biri başka bir akışta. Önce onu akıştan çıkar.", 7000)
            return
        if not L[0].yazi.get("akis"):
            akis.yeni(L[0])
        a = L[0].yazi["akis"]
        tam = "\n".join([a["tam"], *(k.yazi["metin"] for k in L[1:] if k.yazi["metin"].strip())])
        L[0].yazi = {**L[0].yazi, "akis": {**a, "tam": tam, "yeni": True}}
        for i, k in enumerate(L[1:], 1):
            akis.yeni(k, a["sira"] + i, a["id"], tam)
        self.adim()

    def akis_git(self, yon):
        k = self._akis_kutusu()
        if k and k.yazi.get("akis"):
            L = self._zincir(k)
            i = next(i for i, x in enumerate(L) if x[2] is k) + yon
            if 0 <= i < len(L):
                sayfa, j, _ = L[i]
                self.sayfaya_git(sayfa)
                self.s.aktif, self.s.ek = j, []
                self._yenile()

    def akis_cikar(self):
        k = self._akis_kutusu()
        if k and k.yazi.get("akis"):
            kimlik, L = k.yazi["akis"]["id"], self._zincir(k)
            tam = akis.ayir(k, L)
            self._zincire_yaz(kimlik, lambda y, ilk: {**y, "akis": {**y["akis"], "tam": tam, "yeni": ilk}})
            self.adim()

    def _zincire_yaz(self, kimlik, f):
        """Akıştaki bütün kutuların yazısını f(yazı, ilk kutu mu) ile değiştirir; öbür sayfalardakiler kopyalanır."""
        P = self._canli_sayfalar()
        for n, (i, j, k) in enumerate(akis.zincirler(P)[0].get(kimlik, [])):
            if i != self.yer:
                P[i] = list(P[i])
                k = P[i][j] = k.kopya()
            k.yazi = f(k.yazi, not n)
            k.degisti()
        P[self.yer] = self.sayfalar[self.yer]
        self.sayfalar = P

    def _akisi_duzenle(self, k):
        """Akan yazıda pencere bütün metni açar; yazı tipi ve rengi bütün kutulara işler."""
        tam, kimlik = k.yazi["akis"]["tam"], k.yazi["akis"]["id"]
        d = YaziPenceresi(self, {**k.yazi, "metin": tam})
        d.metin.setFixedHeight(260)
        if d.exec_() == QDialog.Accepted and d.deger()["metin"]:
            v = d.deger()
            tam = v.pop("metin")
            self._zincire_yaz(kimlik, lambda y, ilk: {**y, **v, "akis": {**y["akis"], "tam": tam, "yeni": ilk}})
            self.adim()

    def adim(self):
        if self.yer >= 0 and self.s.w and self.yer < len(self.sayfalar):
            P = self._canli_sayfalar()
            if any(k.yazi and k.yazi.get("akis") for L in P for k in L):
                P = akis.akit(P, self.yer)
                P[self.yer] = self.sayfalar[self.yer]
                self.sayfalar = P
        super().adim()

    def numara_ekle(self):
        """Ana sayfanın altına, ortaya sayfa numarası koyar."""
        self.sayfaya_git(self._ana_yeri(self.yer))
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
        self.analar, self.hangi, self.notlar = b["analar"], b["hangi"], b["notlar"]
        if (self.s.w, self.s.h) != (self.bilgi["w"], self.bilgi["h"]):
            self.s.w, self.s.h, self.s.oran = self.bilgi["w"], self.bilgi["h"], None
        super().git(yon)
        yer = min(yer, len(self.sayfalar) - 1) if yer > -2 - len(self.analar) else -1
        if yer != self.yer:
            self._yukle(yer)
            self._yenile()

    def _bellek(self):
        listeler = {id(x): x for g in self.gecmis for b in [self.belgeler.get(id(g), (g, self._belge()))[1]]
                    for x in (g[0], b["ana"], *(L for _, L in b["analar"]), *b["sayfalar"])}
        return sum({im.cacheKey(): im.sizeInBytes() for x in listeler.values() for k in x for im in (k.im, k.maske) if im}.values())

    # --- görünüm eşitleme ---

    def _yenile(self):
        s = self.s
        if not self.gecmis:
            self.sayfalar, self.ana, self.yer, self.belgeler, self.analar, self.hangi, self.notlar = [], [], 0, {}, [], [], []
        elif id(g := self.gecmis[self.sira]) not in self.belgeler:  # yeni adım: açık sayfanın değişmez kopyası belgeye girer
            if self.yer == -1:
                self.ana = g[0]
            elif self.yer < 0:
                i = -self.yer - 2
                self.analar = [*self.analar[:i], (self.analar[i][0], g[0]), *self.analar[i + 1:]]
            else:
                self.sayfalar = [*self.sayfalar[:self.yer], g[0], *self.sayfalar[self.yer + 1:]]
            self.belgeler = {id(x): self.belgeler[id(x)] for x in self.gecmis if x is not g}
            self.belgeler[id(g)] = g, self._belge()  # g de saklanır: yaşadıkça kimliği başkasına geçmez
        if not s.katmanlar:
            s.aktif = -1
        b = s.bilgi = self.bilgi
        s.birim = (1.0, "px", 20) if b["dpi"] == 96 else (b["dpi"] / 25.4, "mm", 5)  # 96 dpi: ekran için tasarım
        ana = [] if self.yer < 0 else sayfa_anasi(self._belge(), self.yer)
        s.yer = self.yer
        self._komsu_kur()
        s.altlik, s.ustluk = (self.sayfalar[0] if self.yer < 0 and self.sayfalar else [], ana) if b.get("ustte") else (ana, [])
        s.akis_no = {id(k): n for L in akis.zincirler([s.katmanlar if i == self.yer else L for i, L in enumerate(self.sayfalar)])[0].values()
                     for n, (i, _, k) in enumerate(L, 1) if i == self.yer} if self.yer >= 0 else {}
        kenar, t = px(b, b["kenar"]), px(b, b["tasma"])
        s.ek_kilavuz = {"x": [-t, b["w"] + t, *(x for i in sutunlar(b, self.yer) for x in i)], "y": [-t, b["h"] + t, kenar, b["h"] - kenar]}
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
        if self.ana_sec is not None:
            self._ana_goster()

    def _sayfa_resmi(self, i):
        """(küçük resim, metin taştı mı); sayfa, ana sayfa ve boyut değişmedikçe yeniden çizilmez."""
        ana = ana_sayfasi(self._belge(), i)
        anahtar, eski = (self.sayfalar[i], ana, self.bilgi), self._resimler.get(i)
        if not eski or any(a is not b for a, b in zip(anahtar, eski[0])):
            w, h = self.bilgi["w"], self.bilgi["h"]
            kutu = self.sayfa_liste.iconSize()
            o = min(kutu.width() / w, kutu.height() / h) * self.devicePixelRatioF()
            # açık sayfanın canlı katmanları: küçültülmüş kopyaları önbellekte durur
            katmanlar = sayfada(self._belge(), i, self.s.katmanlar if i == self.yer else None)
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
            self.kutu_izgara.setChecked(bool(y.get("izgara")))
            for o in (self.kutu_izgara, self.kutu_yuk, self.kutu_hiza, self.kutu_aralik, self.kutu_uydur):
                o.setEnabled(kutulu)
            self.kutu_en.setEnabled(not k.egrili())
            self.kutu_tasti.setVisible(k.tasti())
            no = self.s.akis_no.get(id(k))
            self.akis_d.setText(f" Akan yazı: {no}. kutu" if no else " Akan yazı")
            self.akis_d.setEnabled(kutulu and self.yer >= 0)

    # --- metin kutusu ---

    def _kutu_yaz(self, **d):
        """Kutunun alanlarını değiştirir; sol üst köşesi yerinde kalır. yuk=0: metne uyan yükseklik."""
        self._kutu_uygula(self.s.katman(), d)
        self.s.update()
        self.bekle.start()
        self._katman_goster()

    def izgaraya_oturt(self, *_):
        """Seçili metin kutusunu ızgaraya oturtur ya da ızgaradan çıkarır; belgede ızgara yoksa 14 puntoluk açılır."""
        k = self.s.katman()
        if not k or not k.yazi or not k.kutulu() or k.kilit:
            self.statusBar().showMessage("Önce kilitsiz bir metin kutusu seç.", 6000)
            self._katman_goster()
            return
        if k.yazi.get("izgara"):
            self._kutu_yaz(izgara=None)
            return
        if not izgara(self.bilgi):
            self._bitir()
            self.bilgi = self.s.bilgi = {**self.bilgi, "izgara": 14.0}
        self._kutu_yaz(izgara=izgara(self.bilgi))

    @staticmethod
    def _kutu_uygula(k, d):
        if k.yazi.get("yol"):
            k.yazi = {**k.yazi, **d}
            k.oturt()
            return
        once = k.matris().map(QPointF(k._pay(), k._pay()))
        k.yazi = {**KUTU, **k.yazi, **d}
        k.degisti()
        if k.kutulu() and not k.yazi["yuk"]:
            if k.yazi.get("izgara"):
                k.y = once.y()  # satırların yeri sayfadaki üst kenara bağlı
            k.yazi["yuk"] = min(math.ceil(k.duzen()[1]), 30000)
            k.degisti()
        fark = once - k.matris().map(QPointF(k._pay(), k._pay()))
        k.x, k.y = k.x + fark.x(), k.y + fark.y()

    def _yazi_uygula(self, k, d):
        """Akan yazıda görünüş zincirin bütün kutularında aynı olur."""
        if k.yazi.get("akis") and self.yer >= 0:
            self._zincire_yaz(k.yazi["akis"]["id"], lambda y, ilk: {**y, **d})
        else:
            self._kutu_uygula(k, d)

    def _cevrilmez(self, k):
        return super()._cevrilmez(k) or ("Akan yazı şekle çevrilmez. Önce Akan yazı > Akıştan çıkar." if k.yazi.get("akis") else
                                         "Sayfa numarası her sayfada değişir, şekle çevrilmez." if self.yer < 0 and NUMARA in k.yazi["metin"] else
                                         "Metin kutuya sığmıyor. Önce kutuyu metne uydur." if k.tasti() else "")

    def _yazi_duzenle(self, k):
        if not self.s.katman():
            self.statusBar().showMessage("Bu sayfada seçili bir katman yok.", 5000)
        elif k.yazi and k.yazi.get("akis") and self.yer >= 0:
            self._akisi_duzenle(k)
        else:
            super()._yazi_duzenle(k)

    def _yazi_tikla(self, q):
        if any(k.yazi and k.gorunur and k.isabet(q, 0) for k in self.s.katmanlar):
            super()._yazi_tikla(q)
            return
        d = YaziPenceresi(self, {"metin": dil.c("Yazı"), "font": "Segoe UI", "boy": max(4, round(self.s.w / 50)),
                                 "renk": self.s.renk.name(), "kalin": False, "italik": False})
        if d.exec_() == QDialog.Accepted and d.deger()["metin"]:
            self.yazi_ekle(d.deger(), q)

    def yazi_ekle(self, y, q):
        """Tıklanan sütunun genişliğinde kutu açar; uzun metnin kutusu alt kenar boşluğunda biter."""
        kenar = px(self.bilgi, self.bilgi["kenar"])
        sol, sag = next(((a, b) for a, b in sutunlar(self.bilgi, self.yer) if a <= q.x() <= b), (q.x(), q.x() + self.s.w / 2))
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
        cmyk, isaretli = "PDF, matbaa için CMYK (*.pdf)", "PDF, matbaa için CMYK, kesim çizgili (*.pdf)"
        if self.BOLUM == 3:
            turler[cmyk] = turler[isaretli] = ".pdf"
        sirali = sorted(turler, key=lambda t: t != self.son_tur)  # son kullanılan tür önce gelir ki ad da ona göre önerilsin
        ilk = self._bos_cikti((Path(self.proje) if self.proje else Path.home() / "belge").with_suffix(turler[sirali[0]]))
        yol, secilen = QFileDialog.getSaveFileName(self, "Dışa aktar", str(ilk), ";;".join(sirali))
        if not yol:
            return
        self.son_tur = secilen
        if Path(yol).suffix.lower() not in (".pdf", ".png", ".jpg", ".jpeg"):
            yol += turler.get(secilen, f".{self.CIKTI[0]}")
        yol = Path(yol)
        baski, not_ = secilen in (cmyk, isaretli) and yol.suffix.lower() == ".pdf", ""
        if baski:
            profil = matbaa.profil_bul(self.VERI)
            not_ = f", renk profili: {matbaa.profil_adi(profil)}" if profil else ". Renk profili yok, renkler yaklaşık: Dosya > Matbaa renk profili"
            yollar, yaz = [yol], lambda: pdf_yaz(yol, self._belge(), True, True, profil, secilen == isaretli)
        elif yol.suffix.lower() == ".pdf":
            yollar, yaz = [yol], lambda: pdf_yaz(yol, self._belge(), secilen == payli)
        else:
            yollar = self.resim_yollari(yol)
            var = [y.name for y in yollar if y.exists()]
            if len(yollar) > 1 and var and QMessageBox.question(self, "Dosya var", f"{len(var)} dosyanın üstüne yazılsın mı?\n"
                                                                + "\n".join(var[:8])) != QMessageBox.Yes:
                return
            yaz = lambda: self.resimleri_yaz(yollar)
        if self._dene("Dışa aktarılamadı", yaz):
            self.bildir(f"✓ Aktarıldı: {yollar[0].name}" + (f" ve {len(yollar) - 1} sayfa daha" if len(yollar) > 1 else "") + not_, yollar[0])

    def profil_sec(self):
        """Matbaanın verdiği renk profili ayar klasörüne kopyalanır, bundan sonraki CMYK çıktılarda kullanılır."""
        su_an = matbaa.profil_adi(matbaa.profil_bul(self.VERI)) or "yok"
        yol, _ = QFileDialog.getOpenFileName(self, f"Matbaa renk profili (şu an: {su_an})", str(Path.home()), "Renk profili (*.icc *.icm)")
        if yol and self._dene("Profil alınamadı", lambda: (matbaa.profil_ac(yol), dosya.bayt_yaz(self.VERI / matbaa.AD, Path(yol).read_bytes()))):
            self.bildir(f"✓ Renk profili: {matbaa.profil_adi(matbaa.profil_bul(self.VERI))}")
            self.bildirim_sure.start()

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
        c.drawImage(0, 0, birlestir(sayfada(self._belge(), i), w, h))
        c.end()
        return im

    def resimleri_yaz(self, yollar):
        for i, yol in enumerate(yollar):
            self.resim_yaz(str(yol), self.sayfa_ciktisi(i))

    def onizle(self):
        p = matbaa.profil_bul(self.VERI) if self.BOLUM == 3 else None
        Onizleme(self, *self._onizlenen(), prova=(p, matbaa.profil_adi(p)) if self.BOLUM == 3 else None).exec_()

    def _onizlenen(self):
        self._bitir()
        dpi = self.bilgi["dpi"]
        return self.ad, self.sayfa_ciktisi, len(self.sayfalar), max(0, self.yer), None if dpi == 96 else dpi  # 96: ekran için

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


for _ad in ("cogalt", "sil", "sirala", "sekil_islem", "ayna", "konum_sifirla"):
    setattr(Sayfa, _ad, _katmanla(_ad))
