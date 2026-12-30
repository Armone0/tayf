# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ülgen'in sade menüleri, sağ paneldeki açıklamalı düğmeleri ve resimli Efektler penceresi.
Menüde yalnız seçili katmana uyan satırlar görünür; üstüne gelince ne yaptığı yazar."""
import copy

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPixmap, QTextLayout, QTransform
from PyQt5.QtWidgets import (QAbstractButton, QCheckBox, QColorDialog, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy,
                             QStackedWidget, QStyle, QStyleOptionButton, QStylePainter, QVBoxLayout, QWidget)

import dil
import efekt
import klasor
import suzgec
import tema
from parcalar import Egri, Kaydirici, kart

IPUCLARI = {  # menü satırının adı: üstüne gelince yazan
    "Resmi katman olarak ekle": "Açık işin üstüne ikinci bir fotoğraf ya da logo koyar.",
    "Projeyi farklı kaydet": "Katmanları başka adla kaydeder; eski dosya olduğu gibi kalır.",
    "Şablon olarak kaydet": "Bu düzeni saklar. Sonra Şablondan yeni ile aynısından başlarsın.",
    "Ürünün üstünde göster": "Tasarımını tişört, kupa, telefon gibi ürünlerin fotoğrafına oturtur.",
    "Yazıyı düzenle": "Metni, yazı tipini ve boyunu değiştirir.",
    "Yazıyı şekle çevir": "Harfler noktalarıyla düzenlenen şekle döner; metni artık değiştirilemez.",
    "Resme çevir": "Yazı ya da şekil fotoğraf gibi boyanıp silinebilir olur; artık yazı ya da şekil olarak düzenlenemez.",
    "Yeni boş katman": "Saydam bir katman ekler. Fotoğrafı bozmadan üstüne boyamak için.",
    "Çoğalt": "Katmanın kopyasını üstüne koyar. Bir yer seçiliyse yalnız orasını kopyalar.",
    "Arka planı sil": "Kişiyi ya da nesneyi kendisi bulur, gerisini gizler. Hiçbir şey silinmez, geri getirebilirsin.",
    "Maske": "Katmanın bir yerini silmeden gizler.",
    "Maske ekle": "Silgiyle boyadığın yer gizlenir, fırçayla boyadığın geri gelir. Bir yer seçiliyse yalnız orası görünür kalır.",
    "Saç kenarını incelt": "Arka planı silinmiş resimde saç, tüy gibi ince yerleri düzeltir.",
    "Maskeyi ters çevir": "Gizli yerler görünür, görünenler gizlenir.",
    "Maskeyi sil": "Gizlediğin yerlerin hepsi geri gelir.",
    "Köşelerinden çek": "Dört köşe ayrı ayrı çekilir. Resmi ekrana, tabelaya ya da kutuya oturtmak için.",
    "Perspektifi sıfırla": "Köşelerinden çekilmiş katmanı düz hâline döndürür.",
    "Kukla gibi bük": "Resme iğne koy, birini çek: kol, bacak, dal gibi o yer bükülür. Aslı gizlenir, silinmez.",
    "Kumaşa ya da kâğıda uydur": "Katman, altındaki fotoğrafın kırışığını ve gölgesini alır; üstüne basılmış gibi durur. Aslı gizlenir, silinmez.",
    "Yerini ve boyunu sıfırla": "Katmanı ortaya, ilk boyuna ve düz hâline getirir.",
    "Klasöre koy": "Seçili katmanları tek klasörde toplar; birlikte taşınır ve gizlenirler.",
    "Klasörden çıkar ya da klasörü dağıt": "Katman seçiliyse klasörünün dışına çıkar. Klasör seçiliyse dağılır, katmanlar kalır.",
    "Katman ara": "Katman listesinde ada göre arar.",
    "Kilitle": "Katman yanlışlıkla taşınmaz, boyanmaz, silinmez.",
    "Alttakine kırp": "Bu katman yalnız altındakinin dolu yerinde görünür. Fotoğrafı yazının ya da şeklin içine koymak için.",
    "Alttakiyle birleştir": "Bu katmanla altındaki tek katman olur.",
    "Parlaklığa göre gizle": "Katmanın yalnız koyu ya da açık yerlerini gizler (Blend If). Pikseller silinmez.",
    "Filtre ve efekt": "Bulanıklık, gren, gölge, dış çizgi ve benzerleri. Hepsi sonradan değiştirilir ya da kaldırılır.",
    "Filtreler": "Bulanıklık, ışıltı, film greni, karakalem... Resmin kendisi değişmez, istediğin an ayarlarsın.",
    "Efektler": "Gölge, dış çizgi, parıltı, desen... Katmanın çevresine ve üstüne eklenir.",
    "Çift pozlama": "Kişinin silüeti içinde ikinci bir fotoğraf gösterir. Fotoğrafı seç, gerisini kendisi kurar; bütün katmanlar düzenlenebilir kalır.",
    "Eklentiler": "Python'la yazılmış ek süzgeçler.",
    "Tersini seç": "Seçili yer bırakılır, geri kalan her yer seçilir.",
    "Bu renkteki her yeri seç": "Resimde bir renge tıkla; o renkteki her yer seçilir.",
    "Kenarını yumuşat, büyüt, küçült": "Seçimin kenarını yumuşatır, seçimi dışa ya da içe kaydırır.",
    "Yeni katmana kopyala": "Seçili yerin kopyası ayrı katman olur.",
    "Yeni katmana kes": "Seçili yer buradan çıkar, ayrı katman olur.",
    "Renkle doldur": "Seçili yeri üst şeritteki renkle boyar.",
    "Nesneyi sil, yerini doldur": "Seçtiğin şeyi kaldırır, yerini çevresine göre kendisi tamamlar.",
    "Basınç kalınlığı değiştirsin": "Kalemi bastırdıkça fırça kalınlaşır.",
    "Basınç koyuluğu değiştirsin": "Kalemi bastırdıkça boya koyulaşır."}
ESKI_ADLAR = {  # kullanıcının eski ada verdiği kısayol yenisinde kalsın
    "Projeyi kaydet": "Kaydet", "Mockup: ürünün üstünde göster": "Ürünün üstünde göster", "Katmanı çoğalt (seçim varsa yalnızca o alan)": "Çoğalt", "Katmanı sil": "Sil",
    "Maske ekle (seçim varsa ondan)": "Maske ekle", "Yazıyı ya da şekli resme çevir": "Resme çevir",
    "Alttaki yüzeye uydur (kırışık, gölge)": "Kumaşa ya da kâğıda uydur", "Kukla bükme": "Kukla gibi bük", "Parlaklığa göre karıştır (Blend If)": "Parlaklığa göre gizle",
    "Konum ve boyutu sıfırla": "Yerini ve boyunu sıfırla", "Köşelerinden çek (perspektif)": "Köşelerinden çek", "Seçimi ters çevir": "Tersini seç",
    "Seçimi yumuşat, genişlet, daralt": "Kenarını yumuşat, büyüt, küçült", "Renk aralığından seç": "Bu renkteki her yeri seç", "Fırça rengiyle doldur": "Renkle doldur",
    "Seçili alanı sil (seçim yoksa katmanı)": "Seçili yeri sil", "Kalınlığı değiştirsin": "Basınç kalınlığı değiştirsin", "Koyuluğu değiştirsin": "Basınç koyuluğu değiştirsin"}
KARISIM_NE = {  # karışım kipinin ne yaptığı
    "Geçirgen": "Klasör yokmuş gibi: içindekiler alttakilerle kendileri karışır", "Normal": "Karışmaz, alttakini örter",
    "Çarp (koyulaştır)": "Beyazlar kaybolur, renkler alttakini koyulaştırır", "Ekran (aç)": "Siyahlar kaybolur, renkler alttakini açar",
    "Kaplama": "Açık yerler açılır, koyu yerler koyulaşır: kontrast artar", "Yumuşak ışık": "Kaplama gibi ama daha hafif",
    "Sert ışık": "Kaplama gibi ama daha güçlü; bu katmanın rengi baskındır", "Koyu olan": "İki renkten koyu olanı görünür",
    "Açık olan": "İki renkten açık olanı görünür", "Renk soldurma": "Alttakini parlatır; ışık ve parlama için", "Fark": "İki katman arasındaki fark görünür; aynı olan yer siyah kalır",
    "Renk yakma": "Alttakini koyulaştırır ve renklerini doyurur", "Doğrusal yakma": "Çarp gibi ama daha koyu", "Koyu renk": "İki renkten bütün olarak koyu olanı görünür, renkler karışmaz",
    "Işık ekle": "Işıkları toplar; alev, yıldız, parlama için", "Açık renk": "İki renkten bütün olarak açık olanı görünür, renkler karışmaz",
    "Canlı ışık": "Kontrastı çok artırır, renkler patlar", "Doğrusal ışık": "Parlaklığı artırıp azaltır; güçlü ışık etkisi", "Nokta ışık": "Yalnız çok açık ve çok koyu yerler alttakinin yerine geçer",
    "Sert karışım": "Yalnız birkaç saf renk kalır, afiş gibi durur", "Dışlama": "Fark gibi ama daha yumuşak", "Çıkar": "Bu katmanın rengi alttakinden çıkar, koyulaşır",
    "Böl": "Alttakini bu katmanın rengine böler, açılır", "Yalnız ton": "Alttakinin yalnız renk tonu değişir", "Yalnız doygunluk": "Alttakinin yalnız renk canlılığı değişir",
    "Yalnız renk": "Alttakini bu katmanın rengine boyar, ışığı aynı kalır", "Yalnız parlaklık": "Işığı bu katmandan, rengi alttakinden gelir"}
AYAR_NE = {"isik": "Karanlık fotoğrafı açar, solgun olanı canlandırır", "seviye": "En koyu ve en açık tonu seçer. Otomatik düğmesi solgun fotoğrafı tek basışta canlandırır",
           "egri": "Çizgiyi yukarı çekince açılır, aşağı çekince koyulaşır. Kırmızı, yeşil, mavi ayrı da oynar", "renk": "Renkleri başka renge kaydırır, canlandırır ya da soldurur",
           "denge": "Koyu, orta ve açık yerlerin rengini ayrı ayrı ısıtır ya da soğutur", "sb": "Siyah beyaz yapar; hangi renk ne kadar açık çıksın, sen seçersin",
           "gradyan": "Koyu yerleri bir renge, açık yerleri başka renge boyar", "kanal": "Kırmızı, yeşil ve maviyi birbirine karıştırır"}
AYAR_BOLUM = {"kanal": [f"Çıkan renk: {ad}" for _, ad in efekt.KANALLAR], "denge": [ad for _, ad in efekt.TONLAR], "egri": ["Bütün renkler", "Kırmızı", "Yeşil", "Mavi"]}
EGRI_KANAL = ("rgb", "r", "g", "b")  # AYAR_BOLUM["egri"] sırasıyla
KISA_IPUCU = {  # üst şeridin sağında
    "tasi": "Sürükle: taşı. Köşesinden çek: büyüt, küçült.", "dikdortgen": "Sürükleyerek bir yer seç", "elips": "Sürükleyerek yuvarlak bir yer seç", "kement": "Nesnenin çevresini çizerek seç",
    "miknatis": "Kenara tıkla, çevresinde gez: çizgi kenara yapışır", "degnek": "Bir renge tıkla, benzerleri seçilir", "hizli": "Nesnenin üstünü boya, kenarını kendisi bulur",
    "firca": "Seçili katmana boyar", "silgi": "Seçili katmanı siler. Maskeyi boyarken yalnız gizler.", "gecis": "Sürükle: renk ya da resim yumuşakça kaybolur", "leke": "Lekenin üstünü boya, kapanır", "klon": "Önce Alt basılı tıkla: kopyalanacak yer. Sonra boya.",
    "sivi": "Sürükle: altındaki yeri iter", "isikfirca": "Boyadığın yer açılır ya da koyulaşır", "yazi": "Tıkla ve yaz", "sekil": "Sürükleyerek çiz", "damlalik": "Tıkladığın yerin rengini alır"}
FILTRE_ALT = "Bulanık, ışıltı, gren, karakalem..."
EFEKTLER = {  # penceredeki sırası: adı, ne yaptığı, örnek resmin ayarları
    "golge": ("Gölge", "Katmanın arkasına gölge düşürür, zeminden kalkmış gibi durur.", {"uzaklik": 14, "yumusak": 14, "guc": 80}),
    "kontur": ("Dış çizgi", "Katmanın çevresine çizgi çeker. Yazıyı fotoğrafın üstünde okunur yapar.", {"kalinlik": 8, "renk": "#ffffff"}),
    "parilti": ("Parıltı", "Katmanın çevresine ışık yayar.", {"yumusak": 40, "guc": 100}),
    "kabartma": ("Kabartma", "Kenarlarına ışık ve gölge verir, kabarık görünür.", {"boyut": 14}),
    "kaplama": ("Renk", "Katmanın dolu yerlerini tek renge boyar.", {}),
    "gecis": ("Renk geçişi", "Bir renkten ötekine yumuşak geçişle boyar.", {}),
    "desen": ("Desen", "Üstüne nokta, çizgi, yıldız gibi tekrar eden desen koyar.", {"olcek": 35, "guc": 90, "renk": "#1c1c1e"}),
    "ic_golge": ("İç gölge", "Gölge içeri düşer; kâğıttan oyulmuş gibi durur.", {"uzaklik": 16, "yumusak": 14, "guc": 90}),
    "ic_parilti": ("İç parıltı", "Işık kenarlarından içeri yayılır.", {"yumusak": 30, "guc": 100}),
    "saten": ("Saten", "Üstünden kumaş gibi yumuşak ışık ve gölge geçer.", {"uzaklik": 26, "guc": 70})}
FILTRELER = {  # adı, ne yaptığı, örnek resimdeki ayarları (uzunluklar resmin eninin binde biri)
    "bulanik": ("Bulanıklık", "Resmi yumuşatır. Arka planı geri itmek için.", {"yaricap": 30}),
    "hareket": ("Hareket", "Hızla geçiyormuş gibi bir yöne doğru iz bırakır.", {"uzunluk": 110}),
    "keskin": ("Keskinleştir", "Kenarları belirginleştirir, ayrıntı netleşir.", {"guc": 260, "yaricap": 8}),
    "karakalem": ("Karakalem", "Fotoğrafı kalemle çizilmiş gibi yapar.", {"incelik": 16, "guc": 55}),
    "mozaik": ("Mozaik", "Kare kare gösterir. Yüzü ya da plakayı gizlemek için de olur.", {"boyut": 60}),
    "kayma": ("Renk kayması", "Kırmızıyla maviyi iki yana kaydırır; eski ekran ve üç boyut havası.", {"uzaklik": 22}),
    "parla": ("Işıltı", "Parlak yerlerin ışığı çevresine yayılır, rüya gibi görünür.", {"yayilma": 60, "guc": 90, "esik": 35}),
    "kose": ("Köşe karartma", "Kenarları koyulaştırır, göz ortaya gider.", {"guc": 90, "genislik": 65}),
    "gren": ("Film greni", "Eski film gibi ince taneler ekler.", {"guc": 75, "boyut": 5})}


def ipucu_ver(e, ad, metin):
    e.setToolTip(f"<b>{ad}</b><br>{metin}")


class IsDugmesi(QPushButton):
    """Simgesi, adı ve altında ne yaptığı yazan düğme. text() yalnız adıdır."""

    def __init__(self, simge, ad, alt, checkable=False):
        super().__init__(ad, checkable=checkable)
        self.simge, self.alt, self.satirlar = simge, alt, []
        self.setAccessibleDescription(alt)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self._bol()

    def yaz(self, ad, alt):
        if (ad, alt) != (self.text(), self.alt):
            self.setText(ad)
            self.alt = alt
            self.setAccessibleDescription(alt)
            self._bol()
            self.update()

    def _yazi(self, boy, kalin=False):
        f = QFont(self.font())
        f.setPixelSize(boy)
        f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
        return f

    def _bol(self):
        """Uzun açıklama alt satıra iner; düğmenin boyu ona göre değişir."""
        metin, L = dil.c(self.alt), []
        d = QTextLayout(metin, self._yazi(11))
        d.beginLayout()
        while (s := d.createLine()).isValid():
            s.setLineWidth(max(60, self.width() - 48))
            L.append(metin[s.textStart():s.textStart() + s.textLength()].strip())
        d.endLayout()
        self.satirlar = L
        self.setFixedHeight(32 + 15 * len(L))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.size().width() != e.oldSize().width():
            self._bol()

    def paintEvent(self, _):
        c, o = QStylePainter(self), QStyleOptionButton()
        self.initStyleOption(o)
        o.text, o.features = "", o.features & ~QStyleOptionButton.HasMenu
        c.drawControl(QStyle.CE_PushButton, o)
        acik = self.isEnabled()
        tema.simge(self.simge, tema.VURGU if acik else tema.KAPALI).paint(c, 11, (self.height() - 18) // 2, 18, 18)
        c.setFont(self._yazi(13, True))
        c.setPen(QColor(tema.YAZI if acik else tema.KAPALI))
        c.drawText(QRectF(39, 7, self.width() - 47, 18), Qt.AlignLeft | Qt.AlignVCenter, dil.c(self.text()))
        c.setFont(self._yazi(11))
        c.setPen(QColor(tema.YAZI2 if acik else tema.KAPALI))
        for i, s in enumerate(self.satirlar):
            c.drawText(QRectF(39, 25 + 15 * i, self.width() - 45, 15), Qt.AlignLeft | Qt.AlignVCenter, s)


class SeritIpucu(QWidget):
    """Üst şeridin sağında, seçili aracın ne yaptığı. Sığmazsa hiç yazılmaz: yarım cümle görünmez."""

    def __init__(self):
        super().__init__(objectName="bosluk")
        self.metin = ""
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def yaz(self, metin):
        self.metin = metin
        self.setAccessibleName(metin)
        self.update()

    def paintEvent(self, _):
        c, s = QPainter(self), dil.c(self.metin)
        f = QFont(self.font())
        f.setPixelSize(12)
        if QFontMetrics(f).horizontalAdvance(s) <= self.width() - 6:
            c.setFont(f)
            c.setPen(QColor(tema.YAZI2))
            c.drawText(self.rect().adjusted(0, 0, -4, 0), Qt.AlignRight | Qt.AlignVCenter, s)


class SadeUlgen:
    """Studyo'ya karışır; yalnız Ülgen'de (CIZIM kapalıyken) kullanılır."""

    # --- menüler ---

    def _katman_menusu(self, m):
        """Katman menüsü: önce seçili yazının işleri, sonra her gün kullanılanlar; gerisi adı belli alt menülerde."""
        E = self._eylem
        yazi = self.yazi_eylem = [E(m, "Yazıyı düzenle...", lambda: self._yazi_duzenle(self.s.katman())), E(m, "Yazıyı şekle çevir", self.yaziyi_cevir)]
        self.e_resme = E(m, "Resme çevir", self.resme_cevir)
        m.addSeparator()
        E(m, "Yeni boş katman", self.yeni_katman, "Ctrl+Shift+N")
        E(m, "Çoğalt", self.cogalt, "Ctrl+J")
        E(m, "Sil", self.sil, "Shift+Delete")
        m.addSeparator()
        self.e_arka = E(m, "Arka planı sil", self.arka_plan_sil, "Ctrl+Shift+B")
        a = self.maske_menu = m.addMenu("Maske")
        self.e_maske = E(a, "Maske ekle", self.maske_ekle)
        self.maske_eylem = [E(a, "Saç kenarını incelt...", self.sac_incelt), E(a, "Maskeyi ters çevir", self.maske_ters), E(a, "Maskeyi sil", self.maske_sil)]
        a = self.cevir_menu = m.addMenu("Çevir ve bük")
        self.ayna_eylem = [E(a, "Yatay çevir", lambda: self.ayna(True)), E(a, "Dikey çevir", lambda: self.ayna(False))]
        a.addSeparator()
        self.e_kose = E(a, "Köşelerinden çek", self._kose_kipi, "Ctrl+T", True)
        self.e_pers_sil = E(a, "Perspektifi sıfırla", self.perspektif_sifirla, foto=False)
        kukla = E(a, "Kukla gibi bük...", self.kukla_buk)
        self.e_uydur = E(a, "Kumaşa ya da kâğıda uydur...", self.yuzeye_uydur)
        a.addSeparator()
        sifirla = E(a, "Yerini ve boyunu sıfırla", self.konum_sifirla)
        m.addSeparator()
        a = m.addMenu("Sırala")
        E(a, "Bir üste taşı", lambda: self.sirala(1), "Ctrl+]")
        E(a, "Bir alta taşı", lambda: self.sirala(-1), "Ctrl+[")
        a = m.addMenu("Klasör ve etiket")
        E(a, "Klasöre koy", self.klasore_koy, "Ctrl+G")
        self.e_klasor_coz = E(a, "Klasörden çıkar ya da klasörü dağıt", self.klasoru_coz, "Ctrl+Shift+G")
        E(a, "Katman ara", self.katman_bul, "Ctrl+F")
        a.addSeparator()
        once = len(a.actions())
        self._renk_menusu(self.etiketle, a)
        self.foto_araclari.extend(a.actions()[once:])
        self.e_kilit = E(m, "Kilitle", self.kilitle, "Ctrl+Alt+L")
        m.addSeparator()
        self.e_kirp = E(m, "Alttakine kırp", lambda _: self.alttakine_kirp(), "Ctrl+Alt+G", True)
        self.e_birlestir = E(m, "Alttakiyle birleştir", self.alta_birlestir, "Ctrl+M")
        m.addSeparator()
        a = self.filtre_menu = m.addMenu("Filtre ve efekt")
        self.e_filtre = E(a, "Filtreler...", self.filtreler, "Ctrl+Shift+F")
        self.e_efekt = E(a, "Efektler...", self.efektler)
        self.e_cift = E(a, "Çift pozlama...", self.cift_pozlama)
        self.e_sinir = E(a, "Parlaklığa göre gizle...", self.sinirla)
        a.addSeparator()
        self.eklenti_menu = a.addMenu("Eklentiler")
        self.eklenti_menu.aboutToShow.connect(self._eklenti_menu_doldur)
        self.etiket_menu = m  # katman listesinin sağ tık menüsü
        # klasör, kilitli ya da birden çok katman seçiliyken kapalı
        self.tek_katman = [self.e_kirp, self.e_arka, self.e_maske, self.e_resme, self.e_uydur, kukla, self.e_sinir, *yazi, *self.ayna_eylem, sifirla, self.e_kose]

    def _menu_kosullari(self):
        """Açık olsa da seçili katmana uymadığı için görünmeyecek satırlar: {eylem: görünsün mü}."""
        s, k = self.s, self.s.katman()
        tek, resim = bool(k) and not s.birlikte, bool(k and k.im)
        alti = bool(k) and (s.aktif > 0 or len(s.birlikte) > 1)
        return {**dict.fromkeys(self.yazi_eylem, bool(k and k.yazi)), self.e_resme: bool(k and (k.yazi or k.vektor)), self.e_arka: resim,
                self.e_maske: tek and (resim or bool(k.ayar)) and not k.maske, **dict.fromkeys(self.maske_eylem, tek and bool(k.maske)),
                self.maske_eylem[0]: tek and resim and bool(k.maske), **dict.fromkeys(self.ayna_eylem, bool(k and (k.im or k.vektor))),
                self.cevir_menu.menuAction(): tek and not k.ayar and not k.kilit, self.e_uydur: s.aktif > 0, self.e_kirp: s.aktif > 0, self.e_birlestir: alti,
                self.eklenti_menu.menuAction(): tek and resim, self.e_filtre: resim and not s.klasor, self.e_cift: tek and resim and not s.klasor, self.e_efekt: bool(k) and not k.ayar and not s.klasor, self.e_secili_sil: s.secim is not None}

    def _uyan_satirlar(self, m):
        """Menünün seçili katmana uyan satırları; içi boş kalan alt menü de görünmez."""
        if not self.s.w:
            return [e for e in m.actions() if not e.isSeparator()]
        kosul = self._menu_kosullari()

        def uyar(e):
            if not kosul.get(e, True) or not e.isEnabled():
                return False
            return e in kosul or not e.menu() or any(uyar(x) for x in e.menu().actions() if not x.isSeparator())
        return [e for e in m.actions() if not e.isSeparator() and uyar(e)]

    def _menuleri_sadelestir(self):
        """Açılan menüde uymayan satırlar gizlenir. Kapanınca hepsi geri gelir: gizli eylemin kısayolu çalışmaz, komut arama da onu bulmaz."""
        def goster(m, acik):
            gorunen = self._uyan_satirlar(m) if acik else None
            for e in m.actions():
                if not e.isSeparator():
                    e.setVisible(gorunen is None or e in gorunen)

        def bagla(m, suz):
            m.setToolTipsVisible(True)
            if suz and m is not self.eklenti_menu:
                m.aboutToShow.connect(lambda: goster(m, True))
                m.aboutToHide.connect(lambda: goster(m, False))
            for e in m.actions():
                ad = e.text().replace("&", "").rstrip(".")
                if ad in IPUCLARI and e.toolTip() in (ad, e.text(), ""):
                    ipucu_ver(e, ad, IPUCLARI[ad])
                if e.menu():
                    bagla(e.menu(), suz)
        for a in self.menuBar().actions():
            ad = a.text().replace("&", "")
            bagla(a.menu(), ad in ("Katman", "Seçim"))
            if ad in ("Dosya", "Düzen"):  # yarısı simgeli menü dağınık duruyor
                a.menu().aboutToShow.connect(lambda m=a.menu(): [e.setIconVisibleInMenu(False) for e in m.actions()])

    # --- ayar katmanının kaydırıcı olmayan parçaları ---

    def _ayar_ek_kur(self, tur, d):
        """Seviyelerin otomatik düğmesi, eğrinin kendisi ve kısa açıklamalar."""
        def dugme(ad, ipucu, f):
            b = QPushButton(ad, toolTip=ipucu)
            b.clicked.connect(lambda: f())
            return b
        if tur == "seviye":
            d.addWidget(dugme("Otomatik ayarla", "Alttaki resmin en koyu ve en açık yerini bulup uçları oraya getirir", self.seviye_otomatik))
        elif tur == "egri":
            e = self.ayar_kutulari["egri"] = Egri()
            e.degisti.connect(self._ayar_degisti)
            d.addWidget(e)
            kap = QWidget(objectName="bosluk")
            s = QHBoxLayout(kap)
            s.setContentsMargins(0, 0, 0, 0)
            s.addWidget(dugme("Kontrastı artır", "Koyu yerleri biraz koyulaştırır, açık yerleri biraz açar", lambda: self._egri_yaz([[0, 0], [0.25, 0.18], [0.75, 0.82], [1, 1]])))
            s.addWidget(dugme("Sıfırla", "Bu çizgiyi düz hâline döndürür", lambda: self._egri_yaz([[0, 0], [1, 1]])))
            d.addWidget(kap)
        ne = {"egri": "Çizgiye basıp yukarı çek: açılır. Aşağı çek: koyulaşır. Sağ tık noktayı siler.", "denge": "Eksiye çekince kırmızı camgöbeğine, yeşil macentaya, mavi sarıya döner.",
              "sb": "Artırınca o renkteki yerler açılır, azaltınca koyulaşır."}.get(tur)
        if ne:
            d.addWidget(QLabel(ne, objectName="ipucu", wordWrap=True))

    def _ayar_degisti(self):
        self.s.update()
        self.bekle.start()

    def _egri_yaz(self, noktalar):
        self.s.katman().ayar["egri"][EGRI_KANAL[self.ayar_bolum.get("egri", 0)]] = [[float(v) for v in n] for n in noktalar]
        self._ayar_goster(self.s.katman())
        self._ayar_degisti()

    def seviye_otomatik(self):
        from katman import birlestir, dizi  # katman bu modülü kullanıyor
        s, k = self.s, self.s.katman()
        alt = s.katmanlar[:s.aktif]
        if k.kirp and (t := next((i for i in range(s.aktif - 1, -1, -1) if not s.katmanlar[i].kirp), None)) is not None:  # yalnız kırpıldığı katmanı etkiler
            alt = alt[t:]
        koyu, acik = efekt.seviye_bul(dizi(birlestir(alt, s.w, s.h))[:, :s.w])
        k.ayar.update(koyu_uc=koyu, acik_uc=acik)
        self._ayar_goster(k)
        self._ayar_degisti()

    # --- sağ panel ---

    def _is_paneli(self, d):
        """Seçili katmanla ne yapılabileceği, opaklığı ve kapalı duran öbür ayarlar."""
        v = kart(d, "Ne yapmak istersin?")
        self.is_kart = v.parentWidget()
        v.setSpacing(6)
        self.renk_d = IsDugmesi("ayarlar", "Rengini ve ışığını değiştir", "Ayar katmanı ekler, istediğinde silersin")
        m = QMenu(self)
        m.setToolTipsVisible(True)
        m.addActions(self.ayar_ekle_d.menu().actions())
        m.dugme = self.renk_d
        self.renk_d.setMenu(m)
        self.filtre_d = IsDugmesi("filtre", "Filtre ekle", FILTRE_ALT)
        self.filtre_d.setToolTip("Resmin kendisi değişmez; istediğin an ayarını değiştirir ya da kaldırırsın")
        self.filtre_d.clicked.connect(lambda: self.filtreler())
        self.katman_dugme = (self.arka_sil_d, self.maske_ekle_d, self.maske_boya, self.maske_sil_d, self.filtre_d, self.efekt_d, self.renk_d)
        for o in self.katman_dugme:
            v.addWidget(o)
        v = kart(d)
        v.addWidget(self.opaklik)
        v.addWidget(QLabel("Azalttıkça altındaki görünür", objectName="ipucu"))
        self.diger_d = QPushButton()
        self.diger_d.clicked.connect(self._ulgen_diger)
        d.addWidget(self.diger_d)
        v = kart(d, "Alttakiyle karışma")
        self.karisim_kart = v.parentWidget()
        self.karisim_satir, self.karisim_ne = QWidget(objectName="bosluk"), QLabel(objectName="ipucu", wordWrap=True)
        s = QVBoxLayout(self.karisim_satir)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(5)
        s.addWidget(self.karisim)
        s.addWidget(self.karisim_ne)
        self.sinir_d = QPushButton("Parlaklığa göre gizle...")
        self.sinir_d.setToolTip(IPUCLARI["Parlaklığa göre gizle"])
        self.sinir_d.clicked.connect(lambda: self.sinirla())
        v.addWidget(self.karisim_satir)
        v.addWidget(self.sinir_d)
        for o in self.secili_panel.findChildren(Kaydirici):  # panel kayarken kartların sağı kesilmesin
            o.cubuk.setMinimumWidth(48)
        self.ulgen_diger = None

    def _filtre_goster(self, k):
        """Düğme, katmanda hangi filtrelerin açık olduğunu da söyler."""
        self.filtre_d.setHidden(not (k and k.im) or bool(self.s.klasor))
        acik = [dil.c(FILTRELER[t][0]) for t in FILTRELER if k and k.suzgec and t in k.suzgec]
        self.filtre_d.yaz("Filtreleri değiştir" if acik else "Filtre ekle", ", ".join(acik) or FILTRE_ALT)

    def _karisim_dene_kur(self):
        """Listede gezilen kip, seçilmeden tuvalde görünür."""
        once = []

        def yaz(ad):
            if self.s.klasor:
                klasor.yaz(self.s.katmanlar, self.s.klasor, karisim=ad)
            for k in self._hedefler() if not self.s.klasor else ():
                k.karisim = ad

        def geri():
            for k, kip, bilgi in once:
                k.karisim, k.klasor = kip, bilgi
            once.clear()
            self.s.update()

        def basla():
            self._bekleyeni_yaz()
            once[:] = [(k, k.karisim, k.klasor) for k in self.s.katmanlar]
        self.karisim.doldur(KARISIM_NE)
        self.karisim.acildi.connect(basla)
        self.karisim.kapandi.connect(geri)
        self.karisim.denendi.connect(lambda ad: ad in KARISIM_NE and (yaz(ad), self.s.update()))

    def _ulgen_diger(self):
        self.ulgen_diger = not self.ulgen_diger
        self._ini("ulgen_diger", self.ulgen_diger)
        self._is_goster()
        if self.ulgen_diger:
            QTimer.singleShot(0, lambda: self.panel_alan.ensureWidgetVisible(self.karisim_kart))

    def _is_goster(self):
        """_katman_goster'in sonunda: boş kart görünmez, "Diğer ayarlar" açıksa altındaki kart da görünür."""
        if self.ulgen_diger is None:  # ayarların yeri pencere kurulduktan sonra belli olur
            self.ulgen_diger = self._ini("ulgen_diger") is True
        k, acik = self.s.katman(), self.ulgen_diger
        self.renk_d.setVisible(bool(k and k.im) and not self.s.klasor)
        self.is_kart.setHidden(all(b.isHidden() for b in self.katman_dugme))
        self.karisim_kart.setVisible(acik)
        self.karisim_ne.setText(KARISIM_NE.get(self.karisim.currentText(), ""))
        self.sinir_d.setHidden(bool(self.s.birlikte))
        self.sinir_d.setEnabled(self.e_sinir.isEnabled())
        self.diger_d.setText(" Daha az ayar" if acik else " Diğer ayarlar")
        self.diger_d.setIcon(tema.simge("ok_yukari" if acik else "ok_asagi"))


# ---------- Efektler penceresi ----------

EN, BOY = 92, 58


def ornek(tur):
    """Efektin "A" harfindeki hâli."""
    from katman import Katman, bos, katmanlari_ciz  # katman bu modülü kullanıyor
    im = bos(EN * 2, BOY * 2)
    im.fill(QColor("#4a4d55"))
    k = Katman("A", EN, BOY, yazi={"metin": "A", "font": "Inter", "boy": 200, "kalin": True, "italik": False, "renk": "#3f6fd8" if tur == "kontur" else "#e8a33d", "kenar": 0, "golge": False})
    k.stil, k.olcek = efekt.stil({tur: {"ac": True, **EFEKTLER[tur][2]}}), 0.5
    katmanlari_ciz(im, [k], QTransform())
    p = QPixmap.fromImage(im)
    p.setDevicePixelRatio(2)
    return p


class EfektKutusu(QAbstractButton):
    """Efektin resmi ve adı. Açıkken çevresi amberdir. Açık ama ayarları görünmeyen kutuya basınca önce ayarları gelir, efekt kapanmaz."""

    def __init__(self, pencere, tur):
        super().__init__(checkable=True, text=pencere.LISTE[tur][0], toolTip=pencere.LISTE[tur][1])
        self.pencere, self.tur, self.resim = pencere, tur, pencere.ornek(tur)
        self.setFixedSize(EN + 6, BOY + 26)
        self.setCursor(Qt.PointingHandCursor)

    def nextCheckState(self):
        if self.isChecked() and self.pencere.gorunen != self.tur:
            self.pencere.goster(self.tur)
        else:
            super().nextCheckState()

    def paintEvent(self, _):
        c, r = QPainter(self), QRectF(3, 3, EN, BOY)
        c.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        yol = QPainterPath()
        yol.addRoundedRect(r, 6, 6)
        c.save()
        c.setClipPath(yol)
        c.drawPixmap(QPointF(3, 3), self.resim)
        c.restore()
        if self.isChecked() or self.underMouse() or self.hasFocus():
            c.setPen(QPen(QColor(tema.VURGU if self.isChecked() or self.hasFocus() else tema.YAZI3), 2 if self.isChecked() else 1))
            c.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 7, 7)
        if self.isChecked():  # renk ayırt edemeyen de görsün
            c.setPen(Qt.NoPen)
            c.setBrush(QColor(tema.VURGU))
            c.drawEllipse(QRectF(EN - 15, 6, 15, 15))
            tema.simge("tik", tema.VURGU_YAZI).paint(c, EN - 13, 8, 11, 11)
        f = QFont(self.font())
        f.setPixelSize(11)
        f.setBold(self.pencere.gorunen == self.tur)
        c.setFont(f)
        c.setPen(QColor(tema.YAZI))
        c.drawText(QRectF(0, BOY + 7, self.width(), 17), Qt.AlignCenter, dil.c(self.text()))


class EfektPenceresi(QDialog):
    """Her değişiklikte dene(stil) çağrılır; tuval arkada canlı güncellenir. Birden çok efekt açılabilir, altta basılanın ayarları durur."""
    BASLIK, LISTE, ALANLAR, EK = "Efektler", EFEKTLER, {t: v[2] for t, v in efekt.STIL.items()}, efekt.STIL_EK
    BOS_YAZI = "Bir resme bas, efekt eklensin. Birden çoğunu seçebilirsin."
    SUTUN = 4

    def ornek(self, tur):
        return ornek(tur)

    def __init__(self, ebeveyn, d, dene):
        super().__init__(ebeveyn)
        from katman import _dugmeler
        self.setWindowTitle(self.BASLIK)
        self.d, self.dene, self.kutular, self.ayarlar, self.gorunen = d, dene, {}, {}, None
        dis, g = QVBoxLayout(self), QGridLayout()
        g.setSpacing(6)
        self.yigin = QStackedWidget()  # boyu hep en uzununki kadar: seçim değişince pencere oynamaz
        self.bos = QWidget(objectName="bosluk")
        v = QVBoxLayout(self.bos)
        v.addWidget(QLabel(self.BOS_YAZI, objectName="ipucu", wordWrap=True, alignment=Qt.AlignCenter))
        self.yigin.addWidget(self.bos)
        for i, (tur, (ad, ne, _)) in enumerate(self.LISTE.items()):
            kutu = self.kutular[tur] = EfektKutusu(self, tur)
            kutu.setChecked(d[tur]["ac"])
            kutu.toggled.connect(lambda ac, t=tur: self._ac(t, ac))
            g.addWidget(kutu, i // self.SUTUN, i % self.SUTUN)
            self.ayarlar[tur] = self._ayar_karti(tur, ad, ne)
            self.yigin.addWidget(self.ayarlar[tur])
        dis.addLayout(g)
        dis.addWidget(self.yigin)
        dis.addStretch(1)
        dis.addWidget(_dugmeler(self))
        self.setFixedWidth(self.SUTUN * (EN + 6) + (self.SUTUN - 1) * 6 + dis.contentsMargins().left() + dis.contentsMargins().right())
        self.goster(next((t for t in self.LISTE if d[t]["ac"]), None))

    def _ayar_karti(self, tur, ad, ne):
        kap = QWidget(objectName="bosluk")
        dis = QVBoxLayout(kap)
        dis.setContentsMargins(0, 4, 0, 0)
        kaldir = QPushButton("Kaldır")
        kaldir.clicked.connect(lambda: self.kutular[tur].setChecked(False))
        f = kart(dis, ad, kaldir)
        dis.addStretch(1)
        f.addWidget(QLabel(ne, objectName="ipucu", wordWrap=True))
        e = self.d[tur]
        for alan, ad2, az, cok, _ in self.ALANLAR[tur]:
            k = Kaydirici(dil.c(ad2, "efekt"), az, cok, 1, e[alan], arac=True)
            k.degisti.connect(lambda v, a=alan: self._yaz(tur, a, v))
            f.addWidget(k)
        s = QHBoxLayout()
        if "renk" in e:
            renk = QPushButton(tema.renk_simgesi(e["renk"]), " Renk")
            renk.setAccessibleName(f"{ad} rengi")
            renk.clicked.connect(lambda: self._renk(tur, renk))
            s.addWidget(renk)
        for alan, ad2, t, _ in self.EK.get(tur, ()):
            s.addWidget(self._ek(tur, alan, ad2, t))
        s.addStretch(1)
        f.addLayout(s)
        return kap

    def _ek(self, tur, alan, ad, t):
        """Sayı olmayan ayar: ikinci renk, açık kapalı ya da listeden seçme."""
        v = self.d[tur][alan]
        if t == "renk":
            o = QPushButton(tema.renk_simgesi(v), f" {ad}")
            o.clicked.connect(lambda _: self._renk(tur, o, alan))
        elif t == "ac":
            o = QCheckBox(ad, checked=v)
            o.toggled.connect(lambda v: self._yaz(tur, alan, v))
        else:
            o = QComboBox()
            for x in t:
                o.addItem(x, x)
            o.setCurrentIndex(o.findData(v))
            o.setAccessibleName(ad)
            o.activated.connect(lambda _: self._yaz(tur, alan, o.currentData()))
        return o

    def goster(self, tur):
        """O efektin ayarları alta gelir; None ise ne yapılacağı yazar."""
        self.gorunen = tur
        self.yigin.setCurrentWidget(self.ayarlar[tur] if tur else self.bos)
        for k in self.kutular.values():
            k.update()

    def _ac(self, tur, ac):
        self.d[tur]["ac"] = ac
        self.goster(tur if ac else next((t for t in self.LISTE if self.d[t]["ac"]), None))
        self.dene(copy.deepcopy(self.d))

    def _yaz(self, tur, alan, v):
        self.d[tur][alan] = v
        if not self.d[tur]["ac"]:
            self.kutular[tur].setChecked(True)  # ayarını oynatan onu görmek ister
        else:
            self.dene(copy.deepcopy(self.d))

    def _renk(self, tur, b, alan="renk"):
        r = QColorDialog.getColor(QColor(self.d[tur][alan]), self, "Renk")
        if r.isValid():
            b.setIcon(tema.renk_simgesi(r.name()))
            self._yaz(tur, alan, r.name())


class FiltrePenceresi(EfektPenceresi):
    """Efektler penceresi gibi; örnekler katmanın kendi resmindedir."""
    BASLIK, LISTE, ALANLAR, EK = "Filtreler", FILTRELER, suzgec.SUZGEC, suzgec.EK
    BOS_YAZI = "Bir resme bas, filtre eklensin. Birden çoğunu seçebilirsin; resmin kendisi değişmez."
    SUTUN = 5

    def __init__(self, ebeveyn, d, dene, k):
        self.kucuk = _kapla(k.im, EN * 2, BOY * 2)
        super().__init__(ebeveyn, d, dene)

    def ornek(self, tur):
        from katman import BICIM, dizi
        w, h = self.kucuk.width(), self.kucuk.height()
        d = suzgec.oku({tur: {"ac": True, **FILTRELER[tur][2]}})
        a = suzgec.uygula(dizi(self.kucuk)[:, :w], d, w / 1000)
        p = QPixmap.fromImage(QImage(a.data, w, h, w * 4, BICIM).copy())
        p.setDevicePixelRatio(2)
        return p


def _kapla(im, w, h):
    """im'in w x h'yi dolduran ortası; saydam yerlerin altı gri."""
    from katman import bos
    y, o = bos(w, h), max(w / im.width(), h / im.height())
    y.fill(QColor("#4a4d55"))
    r = im.scaled(max(w, round(im.width() * o)), max(h, round(im.height() * o)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    c = QPainter(y)
    c.drawImage(QPointF(-(r.width() - w) // 2, -(r.height() - h) // 2), r)
    c.end()
    return y
