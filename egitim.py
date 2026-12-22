# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Uygulama içi eğitim: ekranı karartır, ilgili yeri aydınlatır, kullanıcı adımı yapınca onaylar."""
import numpy as np
from PIL import Image
from PyQt5.QtCore import QPoint, QRect, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPen, QRegion
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from parcalar import VURGU


def ornek_foto(yol):
    """Denemeler için karanlık çekilmiş, üstünde birkaç leke olan bir manzara çizer."""
    w, h = 2400, 1600
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.random.default_rng(7)
    t = np.clip(y / (h * 0.68), 0, 1)[..., None]
    im = (1 - t) * np.float32([58, 84, 132]) + t * np.float32([226, 150, 104])
    uzak = np.hypot(x - w * 0.66, y - h * 0.5)[..., None]
    im += np.float32([120, 88, 46]) * np.exp(-(uzak / 330) ** 2) + np.float32([90, 80, 60]) * (uzak < 62)
    for i, (taban, boy, renk) in enumerate(((0.60, 120, (112, 92, 112)), (0.69, 150, (74, 72, 92)),
                                            (0.79, 120, (44, 56, 60)), (0.90, 90, (24, 36, 32)))):
        a = r.uniform(0, 6, 5)
        sirt = h * taban + sum(boy / (k + 1) * np.sin(x[0] / w * (2.2 * k + 3 + i) + a[k]) for k in range(5)) / 1.6
        orten = np.clip((y - sirt) / 2, 0, 1)[..., None]
        im = im * (1 - orten) + np.float32(renk) * orten
    for lx, ly, lr in ((420, 300, 17), (980, 190, 13), (1270, 430, 20), (2060, 260, 15)):
        im *= 1 - 0.55 * np.clip((lr - np.hypot(x - lx, y - ly)) / 4, 0, 1)[..., None]
    im = im * 0.72 + r.normal(0, 2.2, (h, w, 1)).astype(np.float32)
    yol.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).save(yol, quality=93)


class _Perde(QWidget):
    """Farenin altından geçtiği karartma katmanı."""

    def __init__(self, pencere):
        super().__init__(pencere)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setObjectName("perde")
        self.acik = []

    def paintEvent(self, _):
        c = QPainter(self)
        alan = QRegion(self.rect())
        for r in self.acik:
            alan -= QRegion(r)
        c.setClipRegion(alan)
        c.fillRect(self.rect(), QColor(0, 0, 0, 165))
        c.setClipping(False)
        c.setPen(QPen(VURGU, 2))
        for r in self.acik[:1]:
            c.drawRect(r.adjusted(1, 1, -1, -1))


class Egitim(QFrame):
    """adimlar: (başlık, metin, hedefler(), hazırla() | None, oldu_mu() | None). İlk hedef çerçevelenir."""

    def __init__(self, pencere, adimlar, bitince=None):
        super().__init__(pencere)
        self.setObjectName("egitim")
        eski = getattr(pencere, "acik_egitim", None)
        if eski:
            eski.kapat()
        pencere.acik_egitim = self
        self.pencere, self.adimlar, self.bitince, self.i = pencere, adimlar, bitince, 0
        self.perde = _Perde(pencere)
        self.setFixedWidth(420)
        self.sayac, self.baslik, self.metin, self.oldu = (QLabel(objectName=a) for a in ("sayac", "ebaslik", "emetin", "oldu"))
        self.metin.setWordWrap(True)
        self.atla, self.geri, self.ileri = QPushButton("Atla"), QPushButton("Geri"), QPushButton("İleri", objectName="ana")
        self.atla.clicked.connect(self.kapat)
        self.geri.clicked.connect(lambda: self.git(self.i - 1))
        self.ileri.clicked.connect(lambda: self.git(self.i + 1))
        d = QVBoxLayout(self)
        d.setContentsMargins(22, 18, 22, 18)
        d.setSpacing(8)
        for o in (self.sayac, self.baslik, self.metin, self.oldu):
            d.addWidget(o)
        s = QHBoxLayout()
        s.addWidget(self.atla)
        s.addStretch(1)
        s.addWidget(self.geri)
        s.addWidget(self.ileri)
        d.addLayout(s)
        self.saat = QTimer(self, interval=200, timeout=self._yokla)
        self.perde.show()
        self.show()
        self.git(0)
        self.saat.start()

    def git(self, i):
        if i >= len(self.adimlar):
            self.kapat()
            if self.bitince:
                self.bitince()
            return
        self.i = i
        baslik, metin, _, hazirla, kosul = self.adimlar[i]
        if hazirla:
            hazirla()
        self.sayac.setText(f"{i + 1} / {len(self.adimlar)}")
        self.baslik.setText(baslik)
        self.metin.setText(metin)
        self.oldu.setText("")
        self.tamam = kosul is None
        self.geri.setEnabled(i > 0)
        self.ileri.setText("Bitir" if i == len(self.adimlar) - 1 else "İleri" if self.tamam else "Geç")
        self.metin.setFixedHeight(self.metin.heightForWidth(self.width() - 46))
        self.adjustSize()
        self._yokla()

    def _yokla(self):
        kosul = self.adimlar[self.i][4]
        if not self.tamam and kosul():
            self.tamam = True
            self.oldu.setText("✓ Oldu, harika!")
            self.ileri.setText("İleri")
            self.ileri.setFocus()
        acik = []
        for h in self.adimlar[self.i][2]():
            if isinstance(h, QWidget):
                if not h.isVisible():
                    continue
                gorunen = h.visibleRegion().boundingRect()
                h = QRect(h.mapTo(self.pencere, gorunen.topLeft()), gorunen.size()).adjusted(-4, -4, 4, 4)
            acik.append(h)
        if self.perde.size() != self.pencere.size() or acik != self.perde.acik:
            self.perde.resize(self.pencere.size())
            self.perde.acik = acik
            self.perde.update()
        self._yerles(acik)
        self.perde.raise_()
        self.raise_()

    def _yerles(self, acik):
        """Çerçeveli yerin yanına sığan ilk konuma geçer."""
        W, H, w, h = self.pencere.width(), self.pencere.height(), self.width(), self.height()
        yer = QPoint((W - w) // 2, (H - h) // 2)
        if acik:
            r = acik[0]
            y = min(max(r.center().y() - h // 2, 8), H - h - 8)
            x = min(max(r.center().x() - w // 2, 8), W - w - 8)
            secenek = [QPoint(r.left() - w - 12, y), QPoint(r.right() + 12, y), QPoint(x, r.bottom() + 12),
                       QPoint(x, r.top() - h - 12)]
            tam = QRect(0, 0, W, H)
            yer = next((p for p in secenek if tam.contains(QRect(p, self.size()))), QPoint(W // 2 - w // 2, H - h - 24))
        if self.pos() != yer:
            self.move(yer)

    def kapat(self):
        self.saat.stop()
        self.perde.deleteLater()
        self.pencere.acik_egitim = None
        self.deleteLater()


def ana_egitim(p):
    """Ana pencerenin eğitimi; örnek fotoğraf açıkken başlar."""
    t = p.tuval

    def goster(k):
        return lambda: (p._arac("el"), p.panel_alan.ensureWidgetVisible(p.kaydiricilar[k], 0, 120))

    def dugme(e):
        return p.cubuk.widgetForAction(e) or p.ray.widgetForAction(e)

    def menu(m):
        c = p.menuBar()
        r = c.actionGeometry(m.menuAction())
        return QRect(c.mapTo(p, r.topLeft()), r.size())

    Egitim(p, [
        ("Hoş geldin!", "Birkaç dakikada fotoğraf düzenlemeyi öğreneceksin. Örnek bir fotoğraf açtım, istediğin gibi oyna. "
         "Orijinal fotoğraflar hiçbir zaman değişmez.", lambda: [], None, None),
        ("Yakınlaş", "Farenin tekerleğini fotoğrafın üstünde çevir. Çift tıklayınca %100 ile sığdır arasında geçer.",
         lambda: [t], lambda: (p._arac("el"), t.yakinlas(None)), lambda: t.oran is not None),
        ("Fotoğrafı aydınlat", "Bu fotoğraf karanlık çekilmiş. <b>Pozlama</b> kaydırıcısını sağa çek. Acelen "
         "varsa üstündeki <b>Otomatik</b> düğmesi hepsini kendi ayarlar.",
         lambda: [p.kaydiricilar["pozlama"], t], lambda: (t.yakinlas(None), goster("pozlama")()), lambda: p.p["pozlama"] >= 0.3),
        ("Karanlık yerleri aç", "<b>Gölgeler</b> yalnızca karanlık bölgeleri aydınlatır, gökyüzü bozulmaz. Sağa çek.",
         lambda: [p.kaydiricilar["golge"], t], goster("golge"), lambda: p.p["golge"] >= 15),
        ("Beğenmedin mi?", "Kaydırıcıya çift tıklarsan sıfırlanır. <b>Ctrl+Z</b> ile de her adımı geri alabilirsin.",
         lambda: [dugme(p.e_geri), t], None, None),
        ("Havayı ısıt", "<b>Sıcaklık</b> sağa gidince gün batımı, sola gidince soğuk sabah havası verir.",
         lambda: [p.kaydiricilar["sicaklik"], t], goster("sicaklik"), lambda: abs(p.p["sicaklik"]) >= 10),
        ("Kırp", "<b>Kırp</b> aracını seç. Köşelerden sürükle, sağdan oran seç. Eğri ufku da oradan düzeltirsin.",
         lambda: [dugme(p.e_arac["kirp"]), t, p.panel_alan], None, lambda: t.arac == "kirp"),
        ("Lekeyi sil", "Gökyüzündeki koyu noktalardan birine tıkla, kaybolsun. Yetmezse fırçayı büyüt. "
         "<b>Alt</b> ile tıklarsan düzeltme kalkar.", lambda: [t, dugme(p.e_arac["leke"]), p.leke_boy],
         lambda: p._arac("leke"), lambda: bool(p.p["lekeler"])),
        ("Yalnızca bir yeri düzenle", "<b>Dairesel degrade</b> ekle. Kırmızı alan, ayarın etki edeceği yeri gösterir; "
         "noktalardan taşıyıp büyütebilirsin.", lambda: [p.maske_dugme["dairesel"], t],
         lambda: p._arac("maske"), lambda: bool(p.p["maskeler"])),
        ("Maskeye ayar ver", "Maskenin kendi <b>Pozlama</b> ayarını oynat. Yalnızca o bölge değişir.",
         lambda: [p.maske_kaydirici["pozlama"], t],
         lambda: p.panel_alan.ensureWidgetVisible(p.maske_kaydirici["pozlama"], 0, 120),
         lambda: any(m["ayar"]["pozlama"] for m in p.p["maskeler"])),
        ("Öncesine bak", "<b>Öncesi</b> düğmesine bas, ilk hâliyle karşılaştır. Bir daha basınca düzenlemen geri gelir.",
         lambda: [dugme(p.e_once), t], lambda: p._arac("el"), p.e_once.isChecked),
        ("Tek tıkla görünüm", "<b>Hazır ayarlar</b> menüsünde siyah beyaz, sinematik gibi görünümler var. Kendi ayarını da "
         "oraya kaydedebilirsin.", lambda: [menu(p.hazir_menu), t], lambda: p.e_once.isChecked() and p.e_once.trigger(), None),
        ("Katman Stüdyosu", "Yazı ekleme, seçim, klon damgası ve katmanlar ayrı bölümde. Bu düğme fotoğrafı düzenlenmiş hâliyle "
         "oraya taşır, oradaki Fotoğraf düğmesi geri getirir.", lambda: [p.studyo_dugme, t], None, None),
        ("Kaydet", "Bitince <b>Dışa aktar</b> ile yeni bir dosya oluştur. Ayarların zaten kendiliğinden saklanıyor. "
         "Bu eğitimi Yardım menüsünden yeniden açabilirsin.", lambda: [dugme(p.e_aktar), t], None, None),
    ])


def studyo_egitimi(p):
    s = p.s
    baslangic = {"leke": p.leke_sayisi, "yazi": sum(bool(k.yazi) for k in s.katmanlar)}

    def dugme(k):
        return p.arac_cubugu.widgetForAction(p.e_arac[k])

    if not s.w:
        p.statusBar().showMessage("Eğitim için önce bir fotoğraf aç.", 6000)
        return
    Egitim(p, [
        ("Katman Stüdyosu", "Katmanlar üst üste konmuş saydam kâğıtlar gibidir. Birini değiştirince diğerleri bozulmaz.",
         lambda: [], None, None),
        ("Leke silme aracı", "Soldan <b>Leke silme</b> aracını seç (J).", lambda: [dugme("leke"), s], None,
         lambda: s.arac == "leke"),
        ("Lekeyi kapat", "Fırçayı lekeden biraz büyük yap (+ ve - tuşları) ve lekenin üstünü boya. Bırakınca kaybolur.",
         lambda: [s, p.boy], None, lambda: p.leke_sayisi > baslangic["leke"]),
        ("Bir yeri seç", "<b>Kement</b> aracını seç (L) ve güneşin çevresini çiz. Düz renkli yerlerde <b>Sihirli değnek</b> (W) "
         "daha hızlıdır. Seçim varken fırça dışarı taşmaz.", lambda: [dugme("kement"), s], None,
         lambda: s.secim is not None),
        ("Seçimi kullan", "<b>Ctrl+J</b> seçili yeri yeni katmana alır, <b>Delete</b> siler, <b>Ctrl+D</b> seçimi kaldırır. "
         "Hepsi Seçim menüsünde.", lambda: [s], None, lambda: s.secim is None),
        ("Yazı ekle", "<b>Yazı</b> aracını seç (T), fotoğrafa tıkla, metnini yaz ve Tamam'a bas.",
         lambda: [dugme("yazi"), s], None, lambda: sum(bool(k.yazi) for k in s.katmanlar) > baslangic["yazi"]),
        ("Taşı ve boyutlandır", "<b>Taşı</b> aracıyla (V) sürükle. Köşelerden büyür, üstteki yuvarlaktan döner.",
         lambda: [s, dugme("tasi")], lambda: p._arac("tasi"), None),
        ("Katman paneli", "Kutucuk katmanı gizler. <b>Opaklık</b> ve karışım listesi, katmanın alttakilerle nasıl "
         "birleşeceğini belirler.", lambda: [p.panel, s], None, None),
        ("İki tür kayıt", "<b>Projeyi kaydet</b> katmanları saklar, sonra devam edersin. <b>Dışa aktar</b> paylaşılacak "
         "JPEG ya da PNG'yi üretir. İkisi de Dosya menüsünde.", lambda: [], None, None),
    ])
