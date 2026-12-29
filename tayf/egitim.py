# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Uygulama içi eğitim: ekranı karartır, ilgili yeri aydınlatır, kullanıcı adımı yapınca onaylar."""
import numpy as np
from PIL import Image
from PyQt5.QtCore import QPoint, QRect, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPen, QRegion
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import efekt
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
        for yan in pencere.e_panel:  # adımların gösterdiği yerler görünsün
            pencere.panel_goster(yan, True)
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
        ("Öncesiyle karşılaştır", "<b>Yan yana</b> düğmesine bas: solda ilk hâli, sağda düzenlediğin. Ortadaki çizgiyi sürükleyebilirsin.",
         lambda: [dugme(p.e_bolme), t], lambda: p._arac("el"), p.e_bolme.isChecked),
        ("Tek tıkla görünüm", "<b>Hazır ayarlar</b> menüsünde siyah beyaz, sinematik gibi görünümler var. Kendi ayarını da "
         "oraya kaydedebilirsin.", lambda: [menu(p.hazir_menu), t], lambda: p.e_bolme.isChecked() and p.e_bolme.trigger(), None),
        ("Öbür modüller", "<b>Ana menü</b> düğmesi modülleri açar: katman ve yazı için <b>Ülgen</b>, logo için <b>Tulpar</b>, broşür için <b>Ulukayın</b>. "
         "İşin burada durur. <b>Gönder</b> düğmesi fotoğrafı düzenlenmiş hâliyle öbür modüllere taşır.", lambda: [p.menu_d, p.gonder_d, t], None, None),
        ("Kaydet", "Bitince <b>Dışa aktar</b> ile yeni bir dosya oluştur. Ayarların zaten kendiliğinden saklanıyor. "
         "Bu eğitimi Yardım menüsünden yeniden açabilirsin.", lambda: [p.ust_ana, t], None, None),
    ])


def studyo_egitimi(p):
    s = p.s
    baslangic = {"leke": p.leke_sayisi, "yazi": sum(bool(k.yazi) for k in s.katmanlar)}

    def dugme(k):
        return p.arac_dugmesi(k)

    if not s.w:
        p.statusBar().showMessage("Eğitim için önce bir fotoğraf aç.", 6000)
        return
    Egitim(p, [
        ("Ülgen", "Katmanlar üst üste konmuş saydam kâğıtlar gibidir. Birini değiştirince diğerleri bozulmaz.",
         lambda: [], None, None),
        ("Leke silme aracı", "Soldaki düğmeye bas, açılan listeden <b>Leke silme</b>'yi seç (J).", lambda: [dugme("leke"), s], None,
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
        ("Katman paneli", "Göz katmanı gizler. <b>Opaklık</b> ve karışım listesi, katmanın alttakilerle nasıl "
         "birleşeceğini belirler.", lambda: [p.panel, s], None, None),
        ("İki tür kayıt", "<b>Projeyi kaydet</b> katmanları saklar, sonra devam edersin. <b>Dışa aktar</b> paylaşılacak "
         "JPEG ya da PNG'yi üretir. İkisi de Dosya menüsünde.", lambda: [], None, None),
    ])


def cizim_egitimi(p):
    s = p.s

    def dugme(k):
        return p.arac_dugmesi(k)

    def sekil():
        return [k for k in s.katmanlar if k.vektor]
    ilk = len(sekil())
    Egitim(p, [
        ("Tulpar: çizim", "Burada çizdiğin her şey noktalardan oluşur. Büyütünce bozulmaz, istediğin zaman değiştirirsin.",
         lambda: [], None, None),
        ("Kalemle çiz", "Sayfada üç yere tıkla, sonra <b>ilk noktaya</b> tıklayıp şekli kapat. Tıklarken sürüklersen eğri olur.",
         lambda: [s, dugme("kalem")], lambda: p._arac("kalem"),
         lambda: len(sekil()) > ilk and sekil()[-1].vektor["yollar"][0]["kapali"]),
        ("Rengini ver", "<b>Dolgu</b> kutusunu işaretle, yanındaki düğmeden rengini seç.",
         lambda: [p.vektor_panel, s], None, lambda: any(k.vektor["dolgu"] for k in sekil())),
        ("Şekilleri birleştir", "<b>Şekil</b> aracıyla (U) üstüne bir elips çiz. <b>Birleştir</b>, <b>Çıkar</b> ve "
         "<b>Kesiştir</b> onu alttaki şekille işler.", lambda: [s, dugme("sekil")], None, None),
        ("Fotoğrafa koy", "<b>Ülgen'e gönder</b> çizimini Ülgen'deki fotoğrafın üstüne ekler. Tek başına kaydetmek "
         "için Dışa aktar'a bas.", lambda: [], None, None),
    ])


def sayfa_egitimi(p):
    s = p.s

    def kutular():
        return [k.yazi for k in s.katmanlar if k.yazi and k.yazi.get("en")]
    ilk, sayfa = len(kutular()), len(p.sayfalar)
    Egitim(p, [
        ("Ulukayın: sayfalar", "Burası broşür, dergi ve sunum gibi birkaç sayfalık belgeler için. Her sayfanın kendi katmanları olur.",
         lambda: [], None, None),
        ("Metin kutusu koy", "<b>Yazı</b> aracını seç (T), mavi çerçevenin içine tıkla ve metnini yaz. Kutu sütun genişliğinde "
         "açılır, metin kendisi satır atlar.", lambda: [p.arac_dugmesi("yazi"), s],
         lambda: p._arac("yazi"), lambda: len(kutular()) > ilk),
        ("Kutuyu ayarla", "Köşesinden çekince yazı büyümez, kutu genişler. Hizalama ve satır aralığı sağda. Köşede <b>kırmızı +</b> "
         "görürsen metin kutuya sığmıyor demektir.", lambda: [p.kutu_panel, s], lambda: p._arac("tasi"), None),
        ("Birlikte taşı", "<b>Shift</b> ile tıklayarak ya da boş yerden sürükleyerek birkaç şeyi birden seç. Ctrl+G gruplar; hizalama "
         "düğmeleri ve yeri sayıyla girme burada. Izgara ve cetvel Görünüm menüsünde.", lambda: [p.yer_panel, s], None, None),
        ("Fotoğrafı şekle koy", "Bir şekil seçip Katman menüsünden <b>Şekle fotoğraf koy</b>'u aç: fotoğraf şeklin içini doldurur. Çift tıklayınca "
         "çerçevenin içinde kaydırırsın. Ayzıt'taki <b>Gönder</b> düğmesi de fotoğrafı seçili şekle koyar.",
         lambda: _menu_yeri(p, "Katman"), None, None),
        ("Yeni sayfa ekle", "Sayfa listesinin altındaki <b>+</b> düğmesine bas. Yanındakiler sayfayı çoğaltır, siler ve sırasını değiştirir.",
         lambda: [p.sayfa_kap], None, lambda: len(p.sayfalar) > sayfa),
        ("Ana sayfa", "<b>Ana sayfa</b> düğmesine bas. Buraya koyduğun her şey bütün sayfalarda görünür. Sayfa menüsündeki "
         "<b>Sayfa numarası ekle</b> her sayfaya kendi numarasını yazar.", lambda: [p.ana_d, s], None, lambda: p.yer < 0),
        ("Belge ayarları", "Sayfa boyutu, kenar boşluğu, sütun ve taşma payı Sayfa menüsündeki <b>Belge ayarları</b>'nda. "
         "Sürüklediğin her şey bu çizgilere yapışır.", lambda: _menu_yeri(p, "Sayfa"), None, None),
        ("Listeden üret", "Yazıda değişecek yere <b>{Ad}</b> gibi sütun adı koy, Sayfa menüsünden <b>Listeden üret</b> ile CSV listeni seç: "
         "her satır için ayrı sayfa çıkar. Sertifika, kartvizit ve etiket için.", lambda: _menu_yeri(p, "Sayfa"), None, None),
        ("PDF al", "<b>Dışa aktar</b> bütün sayfaları tek PDF yapar; istersen her sayfayı ayrı PNG ya da JPEG kaydeder.",
         lambda: [p.ust_ana], lambda: p.sayfaya_git(max(p.yer, 0)), None),
    ])


# ---------- yenilikler turu: Fotoğraf -> Katman Stüdyosu -> Çizim ----------

def muzik_egitimi(p):
    """Örnek ritim boş bir desende yapılır; açık şarkının öbür desenleri değişmez."""
    k = p.v["kanallar"]
    ilk = {}

    def adimlar():
        p.sekme.setCurrentIndex(0)
        if "desen" not in ilk:
            if any(p.desen()["nota"].values()):
                p.desen_ekle()
            ilk["desen"] = p.desen_no
        p.kip(False)

    def sayi():
        return sum(len(l) for l in p.desen()["nota"].values())

    def parca():
        ilk["parca"] = len(p.v["parcalar"])
    Egitim(p, [
        ("Korkut", "Burası müzik stüdyosu. Önce kısa <b>desenler</b> yaparsın, sonra onları <b>şarkı düzeninde</b> yan yana dizersin.", lambda: [], None, None),
        ("Ritim kur", "Her satır bir çalgı, her kutu bir adım. Kutulara tıkla: en az <b>dört adım</b> koy. Sağ tık siler.",
         lambda: [p.raf_kay], adimlar, lambda: sayi() >= 4),
        ("Dinle", "<b>Boşluk</b> tuşuna bas ya da çal düğmesine tıkla. Desen döner, çalarken de adım ekleyebilirsin.",
         lambda: [p.menu_d.parent()], None, lambda: p.caliyor),
        ("Klavyenle çal", f"Bir çalgının adına tıkla, sonra <b>Z</b> ile <b>M</b> arasındaki tuşlara bas: bilgisayarın klavyesi piyano olur. "
         f"{'Son kanalı dene.' if k else ''}", lambda: [p.raf_kay], None, lambda: bool(p.basili)),
        ("Ezgi yaz", "<b>Piyano</b> sekmesi seçili çalgının notalarını gösterir. Tıkla: nota koy, sağ kenarından çek: uzat, sağ tık: sil. Alttaki çubuklar notanın gücüdür.",
         lambda: [p.sekme], lambda: p.sekme.setCurrentIndex(1), None),
        ("Şarkıyı diz", "Üstteki alana tıkla: açık desen oraya yerleşir. Kenarından çekersen tekrarlanır.", lambda: [p.duzen], parca, lambda: len(p.v["parcalar"]) > ilk["parca"]),
        ("Sesi biçimlendir", "Seçili çalgının bütün ayarları sağda. En üstteki düğme başka bir çalgı seçtirir.", lambda: [p.panel], lambda: p.sekme.setCurrentIndex(0), None),
        ("Karıştır", "<b>Mikser</b> sekmesinde her çalgının kendi izi var: düzeyini ayarla, sağdan yankı, oda, ekolayzer gibi <b>efektler</b> ekle.",
         lambda: [p.sekme, p.panel], lambda: p.sekme.setCurrentIndex(2), None),
        ("Dosyaya ver", "<b>Dışa aktar</b> şarkını WAV, MP3, FLAC ya da OGG yapar. Kaydet ise projeyi saklar, sonra kaldığın yerden sürersin. Hepsi bu!",
         lambda: [p.menu_d.parent()], lambda: p.sekme.setCurrentIndex(0), None),
    ])


def pdf_egitimi(p):
    """Belge yoksa küçük bir örnekle yapılır; açık belgede yapılan her adım geri alınabilir."""
    if not p.sayfalar:
        p.ornek_ac()

    def say(f):
        return sum(bool(f(e)) for s in p.sayfalar for e in s.ekler)
    silinen, vurgu, resim = sum(len(s.silinen) for s in p.sayfalar), say(lambda e: e["tur"] == "vurgu"), say(lambda e: e["tur"] in ("resim", "kalem"))

    def dugme(k):
        return p.arac_grubu.get(k) or p.arac_cubugu.widgetForAction(p.e_arac[k])
    Egitim(p, [
        ("Bitig: PDF", "Burada PDF'in yazısını değiştirir, sayfalarını düzenler, imzalarsın. Açtığın dosya değişmez, kaydedince yenisi oluşur.",
         lambda: [], None, None),
        ("Yazıyı değiştir", "<b>Yazıyı değiştir</b> aracı seçili. Sayfadaki bir satıra tıkla, yeni metni sağdaki kutuya yaz.",
         lambda: [p.s, dugme("duzenle"), p.panel], lambda: p._arac("duzenle"), lambda: sum(len(s.silinen) for s in p.sayfalar) > silinen),
        ("Vurgu", "Yazının üstünde sürükle, fosforlu kalem gibi boyanır. Düğmenin okunda altını ve üstünü çizme de var.",
         lambda: [p.s, dugme("vurgu")], lambda: p._arac("vurgu"), lambda: say(lambda e: e["tur"] == "vurgu") > vurgu),
        ("İmzala", "<b>I</b> tuşuna ya da soldaki imza düğmesine bas: fareyle çiz, adını yaz ya da kâğıttaki imzanın fotoğrafını seç.",
         lambda: [p.s, p.arac_cubugu], lambda: p._arac("tasi"), lambda: say(lambda e: e["tur"] in ("resim", "kalem")) > resim),
        ("Gizli bilgiyi karart", "Karartılan yer yalnız örtülmez: kaydedince altındaki yazı dosyadan silinir. O sayfa resme dönüşür.",
         lambda: [dugme("karart")], None, None),
        ("Sayfaları düzenle", "Sayfaları sürükleyip sırala. Alttaki düğmeler sayfa ekler, çoğaltır, döndürür ve siler. <b>+</b> başka bir PDF'i de ekler.",
         lambda: [p.sayfa_kap], None, None),
        ("Kaydet ya da böl", "<b>Dışa aktar</b> PDF'i böler, küçültür ya da sayfaları resim yapar. <b>Kaydet</b> düzenlenmiş kopyayı yazar. Hepsi bu!",
         lambda: [p.ust_ana], None, None),
    ])


def piksel_egitimi(p):
    """Boş tuvalde ya da açık çizimin üstünde yapılır; her adım geri alınabilir."""
    if not p.b:
        p.yeni(beyaz=True)
    ilk = {"adim": p.sira, "renk": None}

    def cizildi():
        return p.sira > ilk["adim"]

    def basla(arac):
        def f():
            p._arac(arac)
            ilk["adim"], ilk["renk"] = p.sira, list(p.s.renkler)
        return f

    def ayna(v):
        p.kutular["ayna_x"].setChecked(v)

    def dugme(k):
        return p.arac_cubugu.widgetForAction(p.e_arac[k])
    Egitim(p, [
        ("Mergen: piksel çizim", "Burada kare kare çizersin: oyun karakteri, simge, desen. Her kare bir pikseldir, büyütünce de keskin kalır.",
         lambda: [], None, None),
        ("Renk seç", "Paletten bir renge tıkla. Sol tık birinci, sağ tık ikinci rengi seçer.",
         lambda: [p.palet], basla("kalem"), lambda: p.s.renkler != ilk["renk"]),
        ("Çiz", "Tuvalde sürükle. Sağ tuş ikinci renkle çizer. <b>Shift</b> ile tıklarsan son noktadan düz çizgi çeker.",
         lambda: [p.s, dugme("kalem")], basla("kalem"), cizildi),
        ("Aynalı çiz", "Üstteki şeritte <b>ayna</b> açık: yarısını çiz, öbür yarısı kendisi çıkar. Kesikli çizgiyi yuvarlağından sürükleyip taşıyabilirsin.",
         lambda: [p.s, p.kutular["ayna_x"]], lambda: (basla("kalem")(), ayna(True)), cizildi),
        ("Doldur", "Kapalı bir alana tıkla, seçtiğin renkle dolsun.",
         lambda: [p.s, dugme("doldur")], lambda: (ayna(False), basla("doldur")()), cizildi),
        ("Katmanlar", "Gölgeyi, yüzü, zemini ayrı katmana çiz ki sonra tek tek değiştirebilesin. Göz simgesi katmanı gizler.",
         lambda: [p.liste], None, None),
        ("Hareket ver", "Alttaki şeritte <b>Yeni kare</b> düğmesine bas ya da Alt+N: çizimin kopyası gelir. Üstünde küçük bir değişiklik yap, "
         "<b>Enter</b> ile oynat. <b>Önceki ve sonraki kare</b> düğmesi (F3) komşu kareleri soluk gösterir.",
         lambda: [p.kare_kap], lambda: (p.e_kareler.isChecked() or p.e_kareler.trigger(), basla("kalem")()), lambda: len(p.b.kareler) > 1),
        ("Kaydet ve paylaş", "<b>Dışa aktar</b> PNG ve hareketli GIF yapar; paylaşmak için 8 ya da 10 kat büyüt. <b>Gönder</b> çizimi öbür modüllere taşır. Hepsi bu!",
         lambda: [p.ust_ana], None, None),
    ])


def video_egitimi(p):
    """Kendi videosuyla yapılır; yalnız klip eklenir ve seçilir."""
    Egitim(p, [
        ("Tepegöz: video", "Burada videolarını art arda koyar, tek video olarak kaydedersin. Videolarının kendisi değişmez.", lambda: [], None, None),
        ("Video ekle", "<b>Video ekle</b> düğmesine bas ya da dosyayı buraya sürükle; fotoğraf da olur. Birkaçını birden seçebilirsin, sırayla dizilirler.",
         lambda: [p.ekle_d], None, lambda: bool(p.p["klipler"])),
        ("Zaman çizgisi", "Her kutu bir klip, altındaki dalga sesi. <b>Cetvelde</b> sürükle: o ana git. Klibi tutup sürüklersen sırası değişir, <b>kenarından</b> çekersen kısalır. Ctrl + tekerlek yakınlaştırır.",
         lambda: [p.cizgi], None, None),
        ("Oynat", "<b>Boşluk</b> tuşu oynatır ve durdurur. Sağ ve sol ok tuşları kare kare gezdirir.", lambda: [p.cal_serit], None, lambda: p.caliyor or not p.p["klipler"]),
        ("Böl ve at", "<b>S</b> çubuğun durduğu yerden böler; istemediğin parçaya tıklayıp <b>Delete</b> ile sil, arkası kendiliğinden kapanır. <b>Q</b> klibin başını, <b>W</b> sonunu atar.", lambda: [p.cal_serit], None, None),
        ("Yazı ve altyazı", "<b>T</b> çubuğun durduğu yere yazı, <b>Shift + T</b> altyazı koyar. Yazıyı görüntünün üstünde sürükle; zaman çizgisindeki kutusunun kenarından çekince süresi değişir.",
         lambda: [p.ust_cubuk.widgetForAction(p.e_yazi), p.ust_cubuk.widgetForAction(p.e_altyazi)], None, None),
        ("Klibin ayarları", "Tıkladığın klibin sesi sağdan açılıp kısılır. <b>Geçiş</b>, hız, yerleşim ve renk de orada. Videonun yatay, dikey ya da kare olacağını en alttaki <b>Video</b> bölümünden seçersin.", lambda: [p.panel], None, None),
        ("Hareket ettir", "Ayarın yanındaki küçük elmas, o andaki değeri tutar. Çubuğu ileri götürüp değeri değiştir: arada kendiliğinden hareket eder. Elmasları klibin üstünde sürükleyip zamanını değiştirirsin.", lambda: [p.panel], None, None),
        ("Müzik", "<b>Müzik</b> düğmesi çubuğun durduğu yere müzik koyar, kliplerin altında durur. Korkut'ta yaptığın şarkıyı onun Dosya menüsünden buraya gönderebilirsin.",
         lambda: [p.ust_cubuk.widgetForAction(p.e_muzik)], None, None),
        ("Büyük işler", "Klipleri Ctrl ile seçip <b>Ctrl + G</b>'ye basınca tek klip olurlar; çift tıklayınca içi açılır. Aynı anı çeken videoları <b>Klip</b> menüsündeki <b>Çok kamera</b> seslerinden eşleştirir.", lambda: [p.cizgi], None, None),
        ("Dışa aktar", "<b>Dışa aktar</b> hepsini sesiyle tek video yapar; GIF ya da yalnız ses de olur. <b>I</b> ve <b>O</b> kaydedilecek bölümü işaretler. Beğendiğin bir kareyi de <b>Gönder</b> ile Ayzıt'a ya da Ülgen'e yollarsın.", lambda: [p.ust_ana], None, None),
    ])


def cevir_egitimi(p):
    """Kendi dosyalarıyla yapılır; bir şey yazılması çevir düğmesine kalır."""
    Egitim(p, [
        ("Alaz: dosya çevirici", "Burada dosyalarını topluca başka biçime çevirirsin. Asılları hiç değişmez, yenileri ayrı klasöre yazılır.", lambda: [], None, None),
        ("Dosya ekle", "Dosyaları ya da bir klasörü buraya sürükle; <b>Dosya ekle</b> düğmesi de olur. Türleri karışık olabilir.",
         lambda: [p.s], None, lambda: bool(p.isler)),
        ("Ne olacağını seç", "Dosyaların türüne göre raflara ayrılır. Her rafta <b>Ne olsun?</b> yanından biçimi seç; kalitesi ve boyu rafın sağ üstünde. Kaydedilecek yer altta.",
         lambda: [p.alan], None, None),
        ("Tek PDF", "İki ve daha çok dosya PDF olacaksa <b>Hepsi tek PDF olsun</b> çıkar: hepsi tek rafta toplanır. Sırasını raftaki oklar ya da <b>Alt</b> ile ok tuşları değiştirir.", lambda: [p.serit], None, None),
        ("Çevir", "Düğmeye bas; her dosyanın durumu altında yazar. Birebir çevrilemeyen bir şey varsa rafının altına yazılır. Dosyaya çift tıklayınca klasörü açılır. Hepsi bu!",
         lambda: [p.baslat_d], None, None),
    ])


def tahta_egitimi(p):
    """Boş tahtada ya da açık işin üstünde yapılır; her adım geri alınabilir."""
    if not p.b:
        p.yeni()
    ilk = {}

    def say(f):
        return sum(map(f, p.b.ogeler))

    def basla(arac, f):
        def g():
            p._arac(arac)
            ilk["n"] = say(f)
        return g

    def adim(baslik, metin, arac, f):
        return (baslik, metin, lambda: [p.s, p.arac_cubugu.widgetForAction(p.e_arac[arac])], basla(arac, f), lambda: say(f) > ilk["n"])
    Egitim(p, [
        ("Akana: beyaz tahta", "Burası ucu bucağı olmayan bir tahta. Akış şeması, kroki, fikir haritası: kâğıda çizer gibi.", lambda: [], None, None),
        adim("Kutu çiz", "Tahtada sürükle. Bir tane daha istersen <b>R</b> tuşuna bas.", "kutu", lambda o: o.tur in ("kutu", "baklava", "elips")),
        adim("Bir şekil daha", "Biraz uzağına bir elips çiz; birazdan okla bağlayacağız.", "elips", lambda o: o.tur in ("kutu", "baklava", "elips")),
        adim("Okla bağla", "Bir şeklin üstünden ötekine sürükle. Kenarları parlayınca bırak: ok ikisine bağlanır, şekli taşısan da kopmaz.", "ok",
             lambda o: bool(o.bas and o.son)),
        adim("İçine yaz", "Şeklin üstüne çift tıkla, yaz, sonra boş bir yere tıkla. Oka da böyle yazılır.", "sec", lambda o: bool(o.metin)),
        ("Görünümünü değiştir", "Bir öğe seçiliyken sağda rengi, dolgusu ve el titremesi çıkar. Hiçbir şey seçili değilken tahtanın rengini değiştirirsin.",
         lambda: [p.panel], None, None),
        ("Kalem halkası", "Tahtanın boş yerine <b>sağ tıkla</b>: renkler, kalınlıklar ve araçlar imlecin çevresinde açılır.",
         lambda: [p.s], None, None),
        ("Gezin", "Tekerlek yakınlaştırır. Boşluk tuşuna basılı tutup sürüklersen tahta kayar. <b>Ctrl+0</b> her şeyi ekrana sığdırır.", lambda: [p.s], None, None),
        ("Paylaş", "<b>Dışa aktar</b> PNG ve SVG yapar, <b>Gönder</b> çizimi öbür modüllere taşır. Hepsi bu!", lambda: [p.ust_ana], None, None),
    ])


def tasarim_egitimi(p):
    """Açık tasarımın üstünde yapılır; her adım geri alınabilir."""
    if not p.s.w:
        p.bos_belge()
    ilk = {}

    def basla(bolum):
        def f():
            p.panel_goster("sol", True)
            p.bolum_ac(bolum)
            ilk.update(adim=p.sira, sayfa=len(p.sayfalar))
        return f

    def yapildi():
        return p.sira > ilk["adim"]
    Egitim(p, [
        ("Umay: hazır tasarımlar", "Gönderi, hikâye, afiş ve sunum için. Boş sayfadan değil, hazır bir tasarımdan başlarsın.", lambda: [], None, None),
        ("Şablon seç", "Soldan beğendiğin tasarıma tıkla. Sayfanın yerine geçer, boyutuna kendisi uyar.",
         lambda: [p.yigin], basla("sablon"), yapildi),
        ("Yazıyı değiştir", "Tasarımdaki bir yazıya <b>çift tıkla</b> ve yaz. Yazı tipi, rengi, kavisi ve hazır <b>efektler</b> sağda.",
         lambda: [p.s, p.panel], basla("yazi"), yapildi),
        ("Öğe ekle", "Bir şekle, ikona ya da çerçeveye tıkla ya da tasarıma sürükle. Fotoğrafı çerçevenin üstüne bırakırsan içine oturur.",
         lambda: [p.yigin, p.s], basla("oge"), yapildi),
        ("Renkleri değiştir", "Bir palete tıkla, bütün tasarım o renklere geçsin. Tek bir rengi de her yerde birden değiştirebilirsin.",
         lambda: [p.yigin], basla("renk"), yapildi),
        ("Sayfa ekle", "Alttaki <b>+</b> yeni sayfa açar; kaydırmalı gönderi ve sunum böyle hazırlanır.",
         lambda: [p.sayfa_kap], basla("sablon"), lambda: len(p.sayfalar) > ilk["sayfa"]),
        ("Boyutu değiştir", "Üstteki <b>Boyut</b>, gönderini hikâyeye ya da afişe uyarlar.", lambda: [p.ust_ana], None, None),
        ("Paylaş", "<b>Dışa aktar</b> PNG, JPEG ya da PDF yapar. <b>Gönder</b> tasarımı öbür modüllere taşır, soldaki <b>Mockup</b> ürünün üstünde gösterir. Hepsi bu!",
         lambda: [p.ust_ana], None, None),
    ])


def _menu_yeri(p, ad):
    c = p.menuBar()
    e = next((e for e in c.actions() if e.text().replace("&", "") == ad), None)
    if not e:
        return []
    r = c.actionGeometry(e)
    return [QRect(c.mapTo(p, r.topLeft()), r.size())]


def _acilinca(p, kosul, islev):
    """Öteki bölüm açılıp hazır olunca turu orada sürdürür; 20 saniyede açılmazsa vazgeçer."""
    saat, kalan = QTimer(p, interval=200), [100]

    def bak():
        kalan[0] -= 1
        if kosul():
            islev()
        if kosul() or kalan[0] <= 0:
            saat.stop()
    saat.timeout.connect(bak)
    saat.start()


def yenilik_fotograf(p):
    """Örnek fotoğraf açıkken başlar."""
    t = p.tuval

    def goster(o):
        return lambda: p.panel_alan.ensureWidgetVisible(o, 0, 120)

    def ac(bolum, o):
        return lambda: (p._arac("el"), bolum.baslik.setChecked(True), QTimer.singleShot(50, goster(o)))
    bozulma = p.kaydiricilar["bozulma"]

    def bitince():
        p.studyoya_gonder()
        _acilinca(p, lambda: bool(p.studyo and p.studyo.isVisible() and p.studyo.s.w), lambda: yenilik_studyo(p.studyo, p))
    Egitim(p, [
        ("Yenilikler turu", "Yeni gelen özellikleri üç modülde de birlikte deneyelim: Ayzıt (fotoğraf), Ülgen (katmanlar) ve Tulpar (çizim). "
         "Örnek bir fotoğraf açtım, kendi fotoğrafların değişmez.", lambda: [], None, None),
        ("Gökyüzünü kendisi bulsun", "<b>Gökyüzü</b> düğmesine bas. Bulduğu yer kırmızı görünür. Yanındaki <b>Kişi</b> yüzü, "
         "saçı ya da kıyafeti, <b>Konu</b> öne çıkan nesneyi bulur.", lambda: [p.maske_dugme["Gökyüzü"], t],
         lambda: (p._arac("maske"), QTimer.singleShot(50, goster(p.maske_dugme["Gökyüzü"]))),
         lambda: any(m["tur"] == "resim" for m in p.p["maskeler"])),
        ("Yalnız gökyüzünü değiştir", "Maskenin <b>Pozlama</b> ayarını sola çek: gökyüzü koyulaşır, tepeler aynı kalır.",
         lambda: [p.maske_kaydirici["pozlama"], t], goster(p.maske_kaydirici["pozlama"]),
         lambda: any(m["ayar"]["pozlama"] for m in p.p["maskeler"])),
        ("Nesneye tıkla", "Yalnız bir nesneyi değiştirmek için <b>Nesneye tıkla</b> düğmesine bas, sonra fotoğrafta o nesneye tıkla. "
         "Eksik yere yine tıkla, fazlasını <b>Alt</b> + tıkla ile çıkar.", lambda: [p.maske_dugme["Nesneye tıkla"], t],
         lambda: (p._arac("maske"), QTimer.singleShot(50, goster(p.maske_dugme["Nesneye tıkla"]))),
         lambda: any("noktalar" in m for m in p.p["maskeler"])),
        ("Renk tekerlekleri", "Soldaki teker <b>gölgelerin</b> rengidir. Noktayı maviye doğru sürükle; ortadaki orta tonlar, sağdaki "
         "parlak yerler. Çift tıklama sıfırlar.", lambda: [p.tekerler["golge"], t], ac(p.renk_bolum, p.tekerler["golge"]),
         lambda: any(p.p[f"rb_{b}_d"] for b in p.tekerler)),
        ("Tek bir rengi değiştir", "<b>Nokta rengi</b> düğmesine basıp fotoğrafta bir renge tıkla. Altında açılan "
         "<b>Ton</b> ile kırmızı arabayı mavi yapabilirsin; <b>Yayılım</b> benzer renkleri de katar.", lambda: [p.nokta_renk, t], ac(p.hsl_bolum, p.nokta_renk), lambda: bool(p.p["renkler"])),
        ("Objektif düzeltme", "Geniş açıda dışa bombe yapan çizgileri <b>Fıçı düzeltme</b> doğrultur. Kenarlarda renkli çizgi "
         "varsa altındaki iki ayar onu siler. Biraz oynat.", lambda: [bozulma, t], ac(p.objektif_bolum, bozulma),
         lambda: p.p["bozulma"] != 0),
        ("Beyaz ayarı ve eğiklik", "Fotoğraf menüsündeki <b>Otomatik beyaz ayarı</b> ışığın sarısını ya da mavisini giderir. Altındaki <b>Eğikliği "
         "düzelt</b> ufku ve bina çizgilerini doğrultur.", lambda: _menu_yeri(p, "Fotoğraf"), None, None),
        ("Maskeleri birleştir", "Bir maske seçiliyken çıkan <b>Birleştir</b> düğmesi ona yer ekler ya da ondan çıkarır. Gökyüzünü seçip "
         "ağacı fırçayla çıkarmak gibi.", lambda: [p.maske_dugme["Gökyüzü"], t],
         lambda: (p._arac("maske"), QTimer.singleShot(50, goster(p.maske_dugme["Gökyüzü"]))), None),
        ("Maskenin kendi rengi", "Seçili maskenin ayarlarının altındaki <b>Ton eğrisi</b> ve <b>Renklendirme</b> yalnız o yeri değiştirir: "
         "gökyüzünü ısıtır, yüzü olduğu gibi bırakırsın.", lambda: [p.maske_ek["Ton eğrisi"][0], p.maske_ek["Renklendirme"][0], t],
         lambda: (p._arac("maske"), QTimer.singleShot(50, goster(p.maske_ek["Ton eğrisi"][0]))), None),
        ("Toz lekelerini göster", "Leke silerken bu kutuyu işaretle: fotoğraf siyaha döner, zor görülen toz ve lekeler beyaz nokta olur. "
         "Tıklayıp silersin.", lambda: [p.toz, t], lambda: (p._arac("leke"), QTimer.singleShot(50, goster(p.toz))), None),
        ("Kamera, parıltı, vektörskop", "Renk karışımındaki <b>Kamera</b> sekmesi bütün renkleri birlikte kaydırır. <b>Yumuşak parıltı</b> Detay ve "
         "efekt bölümünde, renk kaymasını gösteren <b>Vektörskop</b> Görünüm menüsünde.", lambda: [p.hsl_bolum.baslik, t],
         ac(p.hsl_bolum, p.hsl_bolum.baslik), None),
        ("Kopyalar ve geçmiş", "<b>Yeni kopya</b> aynı fotoğrafın ikinci bir düzenlemesini açar, dosya çoğalmaz. Altındaki <b>Geçmiş</b> "
         "bölümünde tıkladığın adıma dönersin.", lambda: [p.kopya_bolum.baslik, t], ac(p.kopya_bolum, p.kopya_bolum.baslik), None),
        ("Seç, işaretle, karşılaştır", "<b>S</b> seçildi, <b>X</b> reddedildi der, <b>6-9</b> renk etiketi verir. <b>Shift+K</b> iki "
         "fotoğrafı yan yana koyar, ikisi birlikte yakınlaşır.", lambda: _menu_yeri(p, "Fotoğraf"), None, None),
        ("LUT", "Film renkleri için hazır tablolardır. İnternetten indirdiğin <b>.cube</b> dosyasını buradan seçersin, "
         "gücünü alttaki çubukla ayarlarsın.", lambda: [p.lut_ad.parentWidget(), t], ac(p.lut_bolum, p.lut_sec_d), None),
        ("Hazır ayarı kıs", "<b>Hazır ayarlar</b> bölümünde birine tıkla, altında çıkan <b>Gücü</b> çubuğuyla hafiflet. Kendi kaydettiklerini "
         "<b>Düzenle</b> düğmesinden günceller, adını değiştirirsin.", lambda: [p.hazir_bolum.baslik], None, None),
        ("Tarifini paylaş", "<b>Hazır ayarlar</b> menüsündeki <b>Paylaşmak için dosyaya kaydet</b>, bütün ayarlarını (LUT dahil) tek "
         "dosya yapar. Arkadaşın aynı menüden ekler.", lambda: _menu_yeri(p, "Hazır ayarlar"), None, None),
        ("Kütüphane", "<b>Ctrl+Shift+K</b> ile açılır (Dosya menüsünde). Klasörlerini ekle; ara, sırala, aramanı <b>koleksiyon</b> olarak sakla. "
         "Benzer fotoğrafları yan yana getirebilir, seçtiklerinin adını topluca değiştirebilirsin.",
         lambda: _menu_yeri(p, "Dosya"), None, None),
        ("Portre ve panorama", "<b>Cilt yumuşatma</b> Detay ve efekt bölümünde. Yan yana çektiğin kareleri alttaki şeritte Ctrl ile seçip "
         "<b>Fotoğraf > Birleştir</b> menüsünden <b>panorama</b> yaparsın.", lambda: _menu_yeri(p, "Fotoğraf"), None, None),
        ("Netleştir ve büyüt", "<b>Netleştir ve büyüt</b> düğmesi greni temizler ve ayrıntıyı tamamlar; aynı boyda ya da büyüterek. Sonucu yeni dosyaya yazar. Yakın çekimde farklı "
         "yerlere netlediğin kareleri <b>Birleştir</b> menüsündeki <b>netliği birleştir</b> ile tek fotoğraf yaparsın.", lambda: _menu_yeri(p, "Fotoğraf"), None, None),
        ("Önizle", "<b>Önizle</b> düğmesi ya da <b>F5</b>, elinde kalacak sonucu tam ekran gösterir. Dört modülde de var. <b>Esc</b> ile çıkarsın.",
         lambda: _menu_yeri(p, "Görünüm"), None, None),
        ("Çalışma alanı", "Görünüm menüsündeki <b>Çalışma alanı</b>, işine göre yalnız gereken bölümleri açar: renk, rötuş ya da fotoğraf "
         "seçme. Kendi düzenini de kaydedersin.", lambda: _menu_yeri(p, "Görünüm"), None, None),
        ("Yapay zekâyla birlikte", "<b>Araçlar</b> menüsünde <b>Yapay zekâ bu pencerede çalışabilsin</b>'i işaretlersen, bağladığın yapay zekâ "
         "uygulaması Ayzıt, Ülgen, Tulpar ve Ulukayın'da sen izlerken çalışır. Beğenmezsen Ctrl+Z. İzin her açılışta kapalı gelir.", lambda: _menu_yeri(p, "Araçlar"), None, None),
        ("Dışa aktarma kuyruğu", "Çok fotoğraf aktarırken <b>Ctrl+Shift+E</b> ile sırayı görür, bekleyenleri tek tek iptal edersin.",
         lambda: _menu_yeri(p, "Dosya"), None, None),
        ("Toplu iş", "<b>Ctrl+Shift+T</b>: arka planı silme, zemin, boyut, filigran ve kaydetme bir kez ayarlanır, şeritte seçtiğin bütün "
         "fotoğraflara uygulanır. Ayarını adla kaydeder, sonra listeden seçersin.", lambda: _menu_yeri(p, "Dosya"), None, None),
        ("Ana menü ve Gönder", "<b>Ana menü</b> (Ctrl+Home) modülleri açar, işin burada açık kalır. <b>Gönder</b> düğmesi açık işi öbür "
         "modüle taşır.", lambda: [p.menu_d, p.gonder_d], None, None),
        ("Yeni modüller", "<b>Ana menü</b>'de beyaz tahta için <b>Akana</b>, hazır tasarımlar için <b>Umay</b>, piksel çizim için <b>Mergen</b>, müzik için <b>Korkut</b>, PDF için <b>Bitig</b> var. Hepsinin kendi kısa eğitimi var.",
         lambda: [p.menu_d], None, None),
        ("Sırada Ülgen", "Bitir'e basınca bu fotoğraf Ülgen'e geçer, tur orada sürer.",
         lambda: [], None, None),
    ], bitince)


def yenilik_studyo(p, ana=None):
    """ana: Fotoğraf penceresi; verilirse tur sonunda Çizim'e geçer."""
    s = p.s
    if not s.w:
        p.statusBar().showMessage("Tur için önce bir fotoğraf aç.", 6000)
        return

    def ayarli():
        return [k for k in s.katmanlar if k.ayar]

    def oynadi():
        return any(k.ayar != efekt.ayar(k.ayar["tur"], k.ayar["w"], k.ayar["h"]) for k in ayarli())

    def bitince():
        p.bolume_git.emit(2)
        _acilinca(ana, lambda: bool(ana.cizim and ana.cizim.isVisible() and ana.cizim.s.w), lambda: yenilik_cizim(ana.cizim))
    ilk = len(ayarli())
    Egitim(p, [
        ("Fotoğraf bağlı kalıyor", "Buraya gelen fotoğraf, Ayzıt'taki ayarlarına bağlı. <b>Ana menü</b>'den oraya dönüp ışığını değiştirirsen "
         "yalnız o katman yenilenir; yazıların ve şekillerin yerinde kalır. Üstünü fırçayla boyarsan bağ kopar.",
         lambda: [p.menu_d, s], None, None),
        ("Ayar katmanı ekle", "<b>Ayar katmanı</b> düğmesinden <b>Ton ve doygunluk</b> seç. Altındaki her şeyin rengini değiştirir, "
         "ama fotoğrafa dokunmaz.", lambda: [p.ayar_ekle_d, s], None, lambda: len(ayarli()) > ilk),
        ("Ayarını ver", "Kaydırıcıları oynat. İstediğin an yeniden değiştirir, gizler ya da silersin. <b>Maske ekle</b> ile "
         "yalnız bir yerde gösterebilirsin.", lambda: [p.ayar_panel, s], None, oynadi),
        ("Katman efektleri", "<b>Yazı</b> aracıyla (T) bir yazı ekle, sonra <b>Efektler</b>'e basıp gölge, dış çizgi ya da parıltı ver.",
         lambda: [p.arac_dugmesi("yazi") if p.efekt_d.isHidden() else p.efekt_d, s],  # ayar katmanında Efektler gizli
         None, lambda: any(k.stil for k in s.katmanlar)),
        ("Alttakine kırp", "Listeden <b>Ton ve doygunluk</b> katmanını seç, <b>Ctrl+Alt+G</b>'ye bas: artık yalnız altındaki katmanı "
         "etkiler. Bir fotoğrafı yazının üstüne koyup kırparsan da yalnız harflerin içinde görünür.",
         lambda: [p.liste, s], None, lambda: any(k.kirp for k in s.katmanlar)),
        ("Sıvılaştır", "Listeden fotoğraf katmanını seç, <b>Sıvılaştır</b> aracını al (Y) ve sürükle: altındaki yer fareyle birlikte kayar.",
         lambda: [p.arac_dugmesi("sivi"), s], None, lambda: s.arac == "sivi"),
        ("Nesneyi kaldır", "Kement ile istemediğin şeyin çevresini çiz, <b>Shift+F5</b>'e bas. Yerini yapay zekâ çevresine göre "
         "doldurur; birkaç saniye sürer.", lambda: _menu_yeri(p, "Seçim"), None, None),
        ("Hizalama kılavuzları", "Bir katmanı taşırken ortaya ya da başka katmanın kenarına yaklaşınca pembe çizgi çıkar ve oturur. "
         "<b>Ctrl</b> basılıyken oturmaz.", lambda: [p.arac_dugmesi("tasi"), s], lambda: p._arac("tasi"), None),
        ("Şablonlar", "Dosya menüsündeki <b>Şablondan yeni</b> hazır tasarımla başlatır; Tulpar ve Ulukayın'da da var. Kendi işini "
         "<b>Şablon olarak kaydet</b> ile saklarsın.", lambda: _menu_yeri(p, "Dosya"), None, None),
        ("Eklentiler", "<b>Katman > Eklentiler</b> ile Python'da yazılmış süzgeç eklersin. Eklenti bir programdır: yalnız güvendiğin "
         "kişininkini çalıştır.", lambda: _menu_yeri(p, "Katman"), None, None),
        ("İşin kaybolmaz", "Kaydetmediğin iş dakikada bir yedeklenir. Bilgisayar kapanırsa Tayf açılışta geri getirmeyi sorar.",
         lambda: [], None, None),
    ], bitince if ana else None)


def yenilik_cizim(p):
    s = p.s

    def nokta():
        return sum(len(y["n"]) for k in s.katmanlar if k.vektor for y in k.vektor["yollar"])

    def sekil_koy():
        if not any(k.vektor for k in s.katmanlar):
            sekil = p.ornek_sekil()
            p.katman_ekle(sekil)
        p._arac("kalem")
        ilk[0] = nokta()
    def sekil_say():
        ilk[1] = len(s.katmanlar)
    ilk = [0, 0]
    Egitim(p, [
        ("Tulpar", "Logo ve şekiller için ayrı modül. Çizdiklerin noktalardan oluşur, büyütünce bozulmaz.", lambda: [], None, None),
        ("Çizgiye nokta ekle", "Seçili şeklin <b>kenar çizgisine</b> tıkla: oraya yeni nokta gelir, basılı tutup sürüklersen şekil değişir. "
         "Sağ tık noktayı siler.", lambda: [p.arac_dugmesi("kalem"), s], sekil_koy, lambda: nokta() > ilk[0]),
        ("Yazıyı kavisle", "<b>Yazı</b> aracını seç (T), sayfaya tıkla, metnini yaz ve <b>Kavis</b> değerini 40 yap.",
         lambda: [p.arac_dugmesi("yazi"), s], lambda: p._arac("yazi"),
         lambda: any(k.yazi and k.yazi.get("kavis") for k in s.katmanlar)),
        ("İkon ekle", "<b>Katman > Ekle</b> menüsünden <b>İkon ekle</b>'yi aç ve birini seç. İkon da şekildir: rengini ve noktalarını "
         "değiştirebilirsin. Sağdaki <b>Geçiş</b> dolguyu iki renkli yapar.", lambda: _menu_yeri(p, "Katman"), sekil_say,
         lambda: len(s.katmanlar) > ilk[1]),
        ("SVG kaydet", "Dosya menüsündeki <b>SVG olarak kaydet</b>, çizimini web siteleri ve başka çizim programları için verir.",
         lambda: _menu_yeri(p, "Dosya"), None, None),
        ("Fotoğrafa koy", "<b>Ülgen'e gönder</b> çizimini fotoğrafın üstüne ekler.", lambda: _menu_yeri(p, "Dosya"), None, None),
        ("Birkaçını birden seç", "<b>Shift</b> ile tıkla, boş yerden sürükle ya da <b>Ctrl+A</b> bas. Seçtiklerin birlikte taşınır, "
         "hizalanır, gruplanır (Ctrl+G) ve kopyalanır (Ctrl+C).", lambda: [p.liste, s], lambda: p._arac("tasi"),
         lambda: len(s.secililer()) > 1),
        ("QR kod", "<b>Katman > Ekle</b> menüsündeki <b>QR kod</b> bağlantı, Wi-Fi ya da kişi kartı için kod koyar. Seçiliyken yeniden açarsan içeriği değişir.",
         lambda: _menu_yeri(p, "Katman"), None, None),
        ("Bir de Ulukayın var", "Dördüncü modül, <b>Ana menü</b>'den açılır: birkaç sayfalık broşür, dergi ya da sunum hazırlayıp PDF alırsın. Onun turu kendi "
         "Yardım menüsünde: <b>Sayfa eğitimi</b>. Tur bitti!", lambda: [p.menu_d], None, None),
    ])

