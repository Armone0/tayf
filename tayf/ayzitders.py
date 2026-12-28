# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayzıt'ın dersleri: metinleri, örnek görüntülerinin ayarları ve uygulama adımları. Pencere ders.py'dedir.

Bir dersin parçaları:
  "yazı"                                  paragraf (<b> gibi basit etiketler olur)
  ("baslik", yazı)                        ara başlık
  ("ipucu", yazı)                         vurgulu kutu
  ("karsi", önce, sonra, alt yazı)        ortadaki çizgisi sürüklenen iki görüntü; önce ve sonra: ad, ayarlar
  ("resimler", (ad, ayarlar)..., alt yazı) yan yana aynı boyda görüntüler; kırpılmış ve başka fotoğraftan olanlar için
  ("dagilim", (ad, ayarlar)..., alt yazı) yan yana görüntüler, altlarında histogramları
  ("egri", (ad, noktalar)..., alt yazı)   yan yana ton eğrileri
Görüntüler dersin fotoğrafından (FOTOLAR) Ayzıt'ın kendi hesabıyla çizilir: ayarın etkisi değişirse ders de değişir.
Ayarların arasındaki "foto" o görüntü için başka bir fotoğraf, "yakin" gösterilecek parçayı (sol, üst, sağ, alt; 0..1) seçer. Fotoğrafların kaynağı ve lisansı ders_foto/LISANS.txt'dedir.
Uygulama adımları egitim.Egitim'in beklediği biçimdedir."""
from collections import namedtuple

from PyQt5.QtWidgets import QApplication

import islem

Kurs = namedtuple("Kurs", "ad dersler")
Ders = namedtuple("Ders", "kod ad dakika ozet icerik adimlar foto", defaults=["gunbatimi"])  # kod: bittiği ayarlara bununla yazılır, değiştirme
FOTOLAR = {ad: f"{ad}.jpg" for ad in ("gunbatimi", "gol", "kizak", "meyve", "kopek", "bina", "gece", "sis")}

S_EGRI = [[0, 0], [0.25, 0.17], [0.75, 0.84], [1, 1]]
SOLUK = [[0, 0.12], [0.3, 0.3], [1, 0.94]]
ACIK = [[0, 0], [0.45, 0.62], [1, 1]]
KIRP = {"kutu": [0.36, 0.0, 0.76, 0.75]}  # köpek, 4:5
YUZ, KARANLIK, DUVAR_YERI = [0.5, 0.26, 0.66, 0.42], [0.5, 0.76, 0.66, 0.92], [0.08, 0.28, 0.38, 0.73]  # yakından bakılan yerler
LEKELER = [{"n": [[0.2, 0.3625]], "r": 0.0075, "k": [0.0, -0.025]},
           {"n": [[0.2401, 0.4724]], "r": 0.008, "k": [0.0, 0.0286]},
           {"n": [[0.3422, 0.2422]], "r": 0.007, "k": [0.0, 0.024]},
           {"n": [[0.1057, 0.4193]], "r": 0.013, "k": [-0.0641, -0.063]},
           {"n": [[0.3422, 0.2052]], "r": 0.009, "k": [0.0, -0.0307]}]  # duvardaki budaklar
DIK = {"dikey_p": 80}


def _maske(tur, ayar, **yer):
    """Dersin görüntüleri için hazır maske; yerler uzun kenara bölünmüş koordinatlardır."""
    m = {**islem.yeni_maske(tur), **yer}
    m["ayar"].update(ayar)
    return m


GOK = _maske("dogrusal", {"pozlama": -0.9, "doygunluk": 20}, a=[0.6, 0.12], b=[0.55, 0.36])
ISIK_HAVUZU = _maske("dairesel", {"pozlama": 1.5}, m=[0.5, 0.45], rx=0.3, ry=0.12, yumusak=0.8)
DUVAR = _maske("renk", {"ton_kay": 150}, renk=[0.9, 0.85, 0.5], tolerans=0.12)
GOK_HEPSI = _maske("resim", {"pozlama": -1.2}, bul="Gökyüzü")
GOK_SAG = _maske("dogrusal", {}, a=[0.85, 0.2], b=[0.5, 0.2], birles="kesis")


def _bolum(p, ad):
    return next(b for b, _ in p.bolumler if b.text() == ad)


def _git(p, w, bolum):
    """Bölümünü açar, parçayı panelde görünür yere kaydırır."""
    p._arac("el")
    _bolum(p, bolum).setChecked(True)
    p.panel_ic.layout().activate()
    p.panel_alan.ensureWidgetVisible(w, 0, 120)


def _ayar(p, k, baslik, metin, kosul, bolum="Işık"):
    """Tek kaydırıcılık adım."""
    w = p.kaydiricilar[k]
    return baslik, metin, lambda: [w, p.tuval], lambda: _git(p, w, bolum), lambda: kosul(p.p[k])


def _ekran(p):
    return [
        ("Fotoğraf alanı", "Ortada fotoğrafın durur. Tekerlekle yakınlaş. Yakınken sürükleyerek gezinirsin, <b>Ctrl+0</b> yeniden sığdırır.",
         lambda: [p.tuval], lambda: (p._arac("el"), p.tuval.yakinlas(None)), lambda: p.tuval.oran is not None),
        ("Araç şeridi", "Soldaki şeritte el, kırpma, leke silme, beyaz ayarı ve maske var. <b>Kırp</b> aracını seç (R).",
         lambda: [p.ray, p.tuval], lambda: p.tuval.yakinlas(None), lambda: p.tuval.arac == "kirp"),
        ("Aracı bırak", "Kırpma açıkken sağda kendi ayarları çıktı. <b>El</b> aracına dön (V).",
         lambda: [p.ray, p.panel_alan], None, lambda: p.tuval.arac == "el"),
        ("Ayar paneli", "Ayarlar başlıkların altında toplanır. Başlığa tıklayınca açılır, yeniden tıklayınca kapanır. <b>Detay ve efekt</b> bölümünü aç.",
         lambda: [_bolum(p, "Detay ve efekt"), p.panel_alan], lambda: (_bolum(p, "Detay ve efekt").setChecked(False), _kaydir(p, "Detay ve efekt")),
         lambda: _bolum(p, "Detay ve efekt").isChecked()),
        ("Yer aç", "Paneller yer kaplıyorsa <b>F7</b> sağdakini gizler, yeniden basınca geri getirir. <b>F6</b> alttaki fotoğraf şeridi içindir.",
         lambda: [p.panel_alan], None, None)]


def _kaydir(p, ad):
    p.panel_ic.layout().activate()
    p.panel_alan.ensureWidgetVisible(_bolum(p, ad), 0, 120)


def _histogram(p):
    return [
        ("Önce bak", "İki tepe var. Soldaki yüksek tepe karanlık dağ ve orman, sağdaki gökyüzü. En sağ boş: hiçbir yer bembeyaz değil.",
         lambda: [p.histogram, p.tuval], lambda: p._arac("el"), None),
        _ayar(p, "pozlama", "Sağa taşı", "<b>Pozlama</b>'yı en az +1 yap ve histograma bak: bütün tepeler sağa kayar.", lambda v: v >= 1),
        ("Patlayanı göster", "<b>P</b> tuşuna bas. Bembeyaz olan yer kırmızı, simsiyah olan yer mavi boyanır. Gökyüzü şimdiden patlamaya başlamış. Bu boya dosyaya geçmez.",
         lambda: [p.tuval, p.histogram], None, p.e_patlama.isChecked),
        _ayar(p, "pozlama", "Bilerek boz", "Pozlamayı +2,5'in üstüne çıkar. Gökyüzünün tamamı ve göldeki yansıması kırmızıya döner: orada ayrıntı kalmadı.", lambda v: v >= 2.5),
        _ayar(p, "pozlama", "Geri çek", "Kırmızı neredeyse kaybolana kadar pozlamayı azalt, +0,4'ün altına in. Dağ yine karanlık kaldı, onu ayrıca açmayı Gölgeler dersinde göreceksin.", lambda v: v <= 0.4),
        ("Boyayı kapat", "<b>P</b> ile uyarıyı kapat.", lambda: [p.tuval], None, lambda: not p.e_patlama.isChecked())]


def _guvenli(p):
    p.p["kopyalar"], p.p["kopya"] = [], 0  # dersi önceki yapışından kalanlar; burada hep örnek fotoğraf açıktır
    return [
        _ayar(p, "pozlama", "Bir ayar ver", "<b>Pozlama</b>'yı biraz aç.", lambda v: v >= 0.3),
        _ayar(p, "pozlama", "Tek ayarı sıfırla", "Kaydırıcıya <b>çift tıkla</b>: yalnız bu ayar başa döner.", lambda v: v == 0),
        ("Geri al", "Sıfırlamayı <b>Ctrl+Z</b> ile geri al. <b>Ctrl+Y</b> yeniden uygular.",
         lambda: [p.cubuk.widgetForAction(p.e_geri), p.tuval], None, lambda: p.p["pozlama"] > 0),
        ("Geçmişe bak", "<b>Geçmiş</b> bölümü yaptığın her adımı listeler. Birine tıklayınca fotoğraf o ana döner. Bölümü aç.",
         lambda: [p.gecmis_bolum.baslik, p.panel_alan], lambda: (p.gecmis_bolum.baslik.setChecked(False), _kaydir(p, "Geçmiş")), p.gecmis_bolum.baslik.isChecked),
        ("Kopya aç", "İkinci bir yorum denemek için <b>Ctrl+Shift+N</b>'ye bas. Fotoğraf dosyası çoğalmaz, yalnız ayarların ikinci bir takımı olur.",
         lambda: [p.tuval, p.panel_alan], None, lambda: bool(p.p["kopyalar"])),
        ("Karşılaştır", "<b>K</b> ile ilk hâlini yan yana gör. Yeniden K kapatır.", lambda: [p.tuval, p.cubuk.widgetForAction(p.e_bolme)],
         None, p.e_bolme.isChecked)]


def _pozlama(p):
    return [
        _ayar(p, "pozlama", "Konuyu aydınlat", "Dağa ve ormana bak, gökyüzüne değil. Kayalar seçilene kadar <b>Pozlama</b>'yı aç (+0,5 ile +1,2 arası).",
              lambda v: 0.5 <= v <= 1.2),
        _ayar(p, "kontrast", "Kontrast ekle", "<b>Kontrast</b>'ı +10 ile +35 arasına getir. Kayaların çizgileri ayrılır.", lambda v: 10 <= v <= 35),
        _ayar(p, "kontrast", "Fazlasını gör", "Şimdi +80'e çık. Orman simsiyah bir lekeye döner: fazla kontrastın işareti budur.", lambda v: v >= 80),
        _ayar(p, "kontrast", "Yerine dön", "Kontrastı yeniden +35'in altına al.", lambda v: v <= 35),
        ("Karşılaştır", "<b>Y</b> ilk hâlini gösterir. Bas, bak, yeniden bas.", lambda: [p.tuval], None, p.e_once.isChecked)]


def _golge(p):
    return [
        _ayar(p, "pozlama", "Genel ışık", "<b>Pozlama</b>'yı +0,5 dolayına getir.", lambda v: v >= 0.4),
        _ayar(p, "parlak", "Gökyüzünü geri getir", "<b>Parlak alanlar</b>'ı -40 ya da daha aşağı çek. Ufuktaki renk geri gelir, ön plan değişmez.", lambda v: v <= -40),
        _ayar(p, "golge", "Ön planı aç", "<b>Gölgeler</b>'i +30 ile +60 arasına getir. Kayalar ve otlar seçilir.", lambda v: 30 <= v <= 60),
        _ayar(p, "kontrast", "Gücünü geri ver", "İkisi birlikte fotoğrafı biraz düzleştirir. <b>Kontrast</b>'a +10 ver.", lambda v: v >= 10)]


def _uclar(p):
    return [
        _ayar(p, "parlak", "Önce bölgeler", "Gökyüzüne pay bırak: <b>Parlak alanlar</b>'ı -30 ya da altına indir.", lambda v: v <= -30),
        ("Uyarıyı aç", "<b>P</b> ile patlayan yerleri göster. Uç noktaları ona bakarak ayarlayacaksın.", lambda: [p.tuval], None, p.e_patlama.isChecked),
        _ayar(p, "beyaz", "Beyaz noktayı koy", "<b>Beyazlar</b>'ı sağa çek (en az +15). Kırmızı görünmeye başladığında biraz geri gel.", lambda v: v >= 15),
        _ayar(p, "siyah", "Siyah noktayı koy", "<b>Siyahlar</b>'ı sola çek (en az -10). Yalnız en koyu köşelerde mavi görünmesi olağandır.", lambda v: v <= -10),
        ("Uyarıyı kapat", "<b>P</b> ile kapat ve sonuca bak.", lambda: [p.tuval, p.histogram], None, lambda: not p.e_patlama.isChecked())]


def _egri(p):
    def ortada(alt, ust, n):
        return any(alt < x < ust and n(x, y) for x, y in p.p["egri"]["rgb"][1:-1])
    e = p.egri
    return [
        _ayar(p, "pozlama", "Genel ışık", "Eğriden önce pozlama düzelmeli. <b>Pozlama</b>'yı +0,5 dolayına getir.", lambda v: v >= 0.4),
        ("Parlakları yükselt", "Çizginin <b>sağ üst çeyreğine</b> tıkla ve noktayı biraz yukarı sürükle.", lambda: [e, p.tuval],
         lambda: _git(p, e, "Ton eğrisi"), lambda: ortada(0.55, 1, lambda x, y: y > x + 0.02)),
        ("Koyuları indir", "Şimdi <b>sol alt çeyreğe</b> tıkla ve biraz aşağı sürükle. Çizgi hafif bir S oldu: kontrast eğrisi budur.",
         lambda: [e, p.tuval], None, lambda: ortada(0, 0.45, lambda x, y: y < x - 0.02)),
        ("Noktayı sil", "Beğenmediğin noktaya <b>sağ tıkla</b>, kalkar. <b>Bu kanalı sıfırla</b> çizgiyi düzleştirir. Birini dene.",
         lambda: [e, p.tuval], None, lambda: len(p.p["egri"]["rgb"]) < 4)]


def _duzlem(p, bolum):
    """Bölümü açık, araç el: bir adımın hazırlığı."""
    return lambda: (p._arac("el"), _bolum(p, bolum).setChecked(True), _kaydir(p, bolum))


def _maskeler(p):
    _bolum(p, "Maskeler").setChecked(True)
    _kaydir(p, "Maskeler")


def _maske_ayar(p, k, baslik, metin, kosul, tur=None):
    """Seçili maskenin bir kaydırıcısı. kosul, listedeki herhangi bir maskenin değerine bakar."""
    w = p.maske_kaydirici[k]

    def hazirla():
        p.panel_ic.layout().activate()
        p.panel_alan.ensureWidgetVisible(w, 0, 120)
    return baslik, metin, lambda: [w, p.tuval], hazirla, lambda: any(kosul(m["ayar"][k]) for m in p.p["maskeler"])


def _maske_ac(p, dugme, baslik, metin, kosul):
    return baslik, metin, lambda: [p.maske_dugme[dugme], p.tuval], lambda: _maskeler(p), kosul


def _yuzde_yuz(p, metin):
    return "Yüzde yüze gel", metin, lambda: [p.tuval], lambda: (p._arac("el"), p.tuval.yakinlas(None)), lambda: (p.tuval.oran or 0) >= 1


def _y(p, metin="<b>Y</b> ile ilk hâline bak, yeniden basınca döner."):
    return "Karşılaştır", metin, lambda: [p.tuval], lambda: p._arac("el"), p.e_once.isChecked


def _beyaz(p):
    return [
        ("Damlalığı al", "Kar gölgede mavi çıkmış. <b>W</b> tuşuna bas, damlalık eline gelsin.", lambda: [p.beyaz_d, p.tuval],
         lambda: _git(p, p.beyaz_d, "Renk"), lambda: p.tuval.arac == "beyaz"),
        ("Kara tıkla", "Ön plandaki <b>düz kara</b> tıkla. Güneşin çevresine tıklama, orası bembeyaz.", lambda: [p.tuval, p.beyaz_d], None,
         lambda: p.p["sicaklik"] != 0),
        _ayar(p, "sicaklik", "Gözüne göre ayarla", "Şimdi <b>Sıcaklık</b>'ı biraz sola çek (+15'in altına). Kar yeniden hafif soğuk durur, kış hissi geri gelir.",
              lambda v: v < 15, "Renk"),
        _y(p)]


def _canlilik(p):
    return [
        _ayar(p, "doygunluk", "Önce fazlasını gör", "<b>Doygunluk</b>'u +70'e çıkar. Yapraklara bak: tek tek seçilmez oldular.", lambda v: v >= 70, "Renk"),
        _ayar(p, "doygunluk", "Sıfırla", "Kaydırıcıya <b>çift tıkla</b>.", lambda v: v == 0, "Renk"),
        _ayar(p, "canlilik", "Canlılığı dene", "<b>Canlılık</b>'ı +25 ile +45 arasına getir. Renk geldi, yapraklar yerinde.", lambda v: 25 <= v <= 45, "Renk"),
        _ayar(p, "doygunluk", "Sakin bir hava", "Şimdi <b>Doygunluk</b>'u -20 dolayına indir. İkisi birlikte yumuşak ama soluk olmayan bir renk verir.", lambda v: -35 <= v <= -10, "Renk"),
        _y(p)]


def _hsl(p):
    def sekme(k, i, *a):
        baslik, metin, hedef, hazirla, kosul = _ayar(p, k, *a, "Renk karışımı (HSL)")
        return baslik, metin, hedef, lambda: (p.hsl_sekme.setCurrentIndex(i), hazirla()), kosul
    return [
        _ayar(p, "pozlama", "Genel ışık", "Önce <b>Pozlama</b>'yı +0,4 dolayına getir.", lambda v: v >= 0.3),
        sekme("hsl_d4", 1, "Gölü güçlendir", "<b>Doygunluk</b> sekmesinde <b>Camgöbeği</b>'ni +30 ya da üstüne çek. Yalnız göl değişir.", lambda v: v >= 30),
        sekme("hsl_p4", 2, "Gölü aydınlat", "<b>Parlaklık</b> sekmesinde <b>Camgöbeği</b>'ni +20 ya da üstüne çek.", lambda v: v >= 20),
        ("Rengi fotoğraftan seç", "<b>Nokta rengi</b> düğmesine bas, sonra gökyüzündeki <b>pembe buluta</b> tıkla.", lambda: [p.nokta_renk, p.tuval],
         lambda: _git(p, p.nokta_renk, "Renk karışımı (HSL)"), lambda: bool(p.p["renkler"])),
        ("Pembeyi güçlendir", "Açılan <b>Doygunluk</b> kaydırıcısını +30 ya da üstüne çek. Yalnız tıkladığın renk canlanır.", lambda: [p.nokta_kutu, p.tuval],
         lambda: _git(p, p.nokta_kutu, "Renk karışımı (HSL)"), lambda: any(r["doygunluk"] >= 30 for r in p.p["renkler"])),
        _y(p)]


def _renklendirme(p):
    def teker(b, *a):
        baslik, metin, kosul = a
        w = p.tekerler[b]
        return baslik, metin, lambda: [w, p.tuval], lambda: _git(p, w, "Renklendirme"), kosul
    return [
        _ayar(p, "pozlama", "Genel ışık", "<b>Pozlama</b>'yı +0,5 dolayına getir.", lambda v: v >= 0.4),
        teker("golge", "Gölgeye mavi", "<b>Gölgeler</b> tekerinde noktayı merkezden <b>maviye</b> doğru sürükle. Ön plan soğur.",
              lambda: p.p["rb_golge_d"] >= 10 and 185 <= p.p["rb_golge_t"] <= 265),
        teker("parlak", "Işığa turuncu", "<b>Parlak alanlar</b> tekerinde noktayı <b>turuncuya</b> sürükle. Ufuk ısınır.",
              lambda: p.p["rb_parlak_d"] >= 10 and 15 <= p.p["rb_parlak_t"] <= 65),
        _ayar(p, "rb_denge", "Dengeyi oynat", "<b>Denge</b>'yi bir sağa, bir sola çek. Sınırın nasıl kaydığını gör ve beğendiğin yerde bırak.", lambda v: v != 0, "Renklendirme"),
        _y(p)]


def _kirpma(p):
    return [
        ("Aracı al", "<b>R</b> tuşuna bas. Fotoğrafın üstünde çerçeve ve üçte bir çizgileri çıkar.", lambda: [p.tuval, p.panel_alan], lambda: p._arac("el"),
         lambda: p.tuval.arac == "kirp"),
        ("Oranı seç", "<b>Oran</b> kutusundan <b>4:5 dikey</b>'i seç.", lambda: [p.oran, p.tuval], None, lambda: p.oran.currentText().startswith("4:5")),
        ("Çerçeveyi yerleştir", "Köşeden tutup küçült, içinden tutup taşı. Köpeği bir <b>kesişme noktasına</b> getir, altta biraz duvar kalsın.", lambda: [p.tuval, p.oran],
         None, lambda: (lambda k: 0.05 < (k[2] - k[0]) * (k[3] - k[1]) < 0.4 and k[0] < 0.57 < k[2] and k[1] < 0.35 < k[3])(p.p["kirp"]["kutu"])),
        ("Bitir", "<b>Bitti</b>'ye bas ya da V ile el aracına dön.", lambda: [p.tuval, p.panel_alan], None, lambda: p.tuval.arac == "el"),
        ("Fikir al", "İstersen <b>Kırpma öner</b> düğmesini dene. Beğenmezsen Ctrl+Z.", lambda: [p.kirp_oner_d, p.tuval],
         lambda: (_bolum(p, "Kırpma").setChecked(True), p.panel_ic.layout().activate(), p.panel_alan.ensureWidgetVisible(p.kirp_oner_d, 0, 120)), None)]


def _ufuk(p):
    def kirp(w, *a):
        baslik, metin, kosul = a
        return baslik, metin, lambda: [w, p.tuval], lambda: (_bolum(p, "Kırpma").setChecked(True), p.panel_ic.layout().activate(),
                                                              p.panel_alan.ensureWidgetVisible(w, 0, 120)), lambda: kosul(p.p["kirp"])
    return [
        kirp(p.aci, "Önce boz", "<b>Ufuk düzeltme</b>'yi 5 dereceye getir. Eğik fotoğrafın ne kadar rahatsız ettiğini gör.", lambda k: k["aci"] >= 4),
        kirp(p.aci, "Düzelt", "Çift tıkla ya da 0'a yaklaştır.", lambda k: abs(k["aci"]) <= 1.5),
        kirp(p.perspektif["dikey_p"], "Binayı dikleştir", "<b>Dikey perspektif</b>'i sağa çek (en az +40). Sütunlar fotoğrafın kenarına paralel olunca dur.", lambda k: k["dikey_p"] >= 40),
        kirp(p.duzelt_d, "Ayzıt yapsın", "<b>Kendisi düzeltsin</b> menüsünden <b>Devrilen dik çizgileri düzelt</b>'i seç, kendi ayarınla karşılaştır.", lambda k: True)[:4] + (None,),
        _y(p)]


def _leke(p):
    return [
        ("Aracı al", "<b>J</b> tuşuna bas. Fare bir daireye dönüşür.", lambda: [p.tuval, p.panel_alan], lambda: p._arac("el"), lambda: p.tuval.arac == "leke"),
        ("Yakınlaş", "Tekerlekle sarı duvara, pencerenin <b>soluna</b> yakınlaş. Tahtaların üstünde koyu budaklar var.", lambda: [p.tuval], None,
         lambda: (p.tuval.oran or 0) > 0),
        ("Boyu ayarla", "<b>Fırça boyutu</b>'nu lekeden biraz büyük yap.", lambda: [p.leke_boy, p.tuval],
         lambda: (_bolum(p, "Leke silme").setChecked(True), _kaydir(p, "Leke silme")), None),
        ("Üç budak sil", "Üç ayrı budağa tıkla. Beğenmediğini <b>Alt + tıkla</b> ile kaldır.", lambda: [p.tuval, p.panel_alan], None, lambda: len(p.p["lekeler"]) >= 3),
        ("Sonuca bak", "<b>Ctrl+0</b> ile uzaklaş. Duvarda iz kalmadıysa oldu.", lambda: [p.tuval], None, lambda: p.tuval.oran is None)]


def _objektif(p):
    return [
        _ayar(p, "bozulma", "Çizgileri bük", "<b>Fıçı düzeltme</b>'yi -40'a çek ve duvarın tahtalarına bak: kenarlara doğru yay gibi oldular.", lambda v: v <= -35, "Objektif düzeltme"),
        _ayar(p, "bozulma", "Öbür yana geç", "Şimdi +40 yap. Bu kez içe doğru büküldü.", lambda v: v >= 35, "Objektif düzeltme"),
        _ayar(p, "bozulma", "Düz yeri bul", "En alttaki tahta düz görünene kadar geri gel (-10 ile +10 arası).", lambda v: -10 <= v <= 10, "Objektif düzeltme"),
        _yuzde_yuz(p, "Pencerenin beyaz çerçevesine <b>%100</b> yakınlaş (tekerlek ya da Ctrl+1). Mor ya da yeşil bir şerit arıyoruz."),
        ("Saçakları tanı", "Şerit görürsen <b>Mor saçak</b> ya da <b>Yeşil saçak</b> kaybettirir. Görmüyorsan sıfırda bırak.", lambda: [p.kaydiricilar["sacak_mor"], p.tuval],
         lambda: _git(p, p.kaydiricilar["sacak_mor"], "Objektif düzeltme"), None)]


def _degrade(p):
    def tur(t):
        return lambda: any(m["tur"] == t for m in p.p["maskeler"])
    return [
        _ayar(p, "pozlama", "Ön planı aç", "<b>Pozlama</b>'yı +0,7 ya da üstüne getir. Dağ açıldı, gökyüzü soldu.", lambda v: v >= 0.7),
        _maske_ac(p, "dogrusal", "Doğrusal degrade", "<b>Doğrusal</b> düğmesine bas. Kırmızı alan üstten aşağı azalır. Noktalarını sürükleyip bitişini dağın sırtına getir.", tur("dogrusal")),
        _maske_ayar(p, "pozlama", "Gökyüzünü karart", "Bu maskenin <b>Pozlama</b>'sını -0,6 ya da altına indir.", lambda v: v <= -0.6),
        _maske_ac(p, "dairesel", "Dairesel degrade", "<b>Dairesel</b> düğmesine bas ve daireyi gölün üstüne sürükle.", tur("dairesel")),
        _maske_ayar(p, "pozlama", "Gölü aydınlat", "Dairenin <b>Pozlama</b>'sını +0,3 ile +1 arasına getir.", lambda v: 0.3 <= v <= 1),
        _y(p)]


def _yapayzeka(p):
    def var(ad):
        return lambda: any(m.get("ad") == ad for m in p.p["maskeler"])
    return [
        _maske_ac(p, "Konu", "Köpekleri bul", "<b>Konu</b> düğmesine bas ve birkaç saniye bekle. Seçilen yer kırmızı olur.", var("Konu")),
        _maske_ayar(p, "pozlama", "Köpekleri aç", "<b>Pozlama</b>'yı +0,4 ya da üstüne getir. Köpekler açıldı, çevredeki kar değişmedi.", lambda v: v >= 0.4),
        _maske_ac(p, "Gökyüzü", "Gökyüzünü bul", "Şimdi <b>Gökyüzü</b> düğmesine bas.", var("Gökyüzü")),
        _maske_ayar(p, "parlak", "Bulutu geri getir", "<b>Parlak alanlar</b>'ı -40 ya da altına indir.", lambda v: v <= -40),
        _y(p)]


def _firca(p):
    def tur(t):
        return lambda: any(m["tur"] == t for m in p.p["maskeler"])
    return [
        _maske_ac(p, "renk", "Renk maskesi", "<b>Renk</b> düğmesine bas, sonra <b>sarı duvara</b> tıkla.",
                  lambda: any(m["tur"] == "renk" and m["renk"] for m in p.p["maskeler"])),
        _maske_ayar(p, "ton_kay", "Duvarı boya", "<b>Rengi kaydır</b>'ı istediğin yöne en az 60 çek. Duvar yeni renginde. Ama köpeğin yüzü de biraz boyandı, çünkü tüyü duvara benziyor.", lambda v: abs(v) >= 60),
        ("Köpeği kurtar", "<b>Renk aralığı</b>'nı 10 dolayına indir. Küçük bir iz kalırsa dert etme, onu sonraki dersteki Maskeden çıkar temizler.", lambda: [p.tolerans, p.tuval],
         lambda: (p.panel_ic.layout().activate(), p.panel_alan.ensureWidgetVisible(p.tolerans, 0, 120)),
         lambda: any(m["tur"] == "renk" and m["tolerans"] <= 0.15 for m in p.p["maskeler"])),
        _maske_ac(p, "firca", "Fırça maskesi", "<b>Fırça</b> düğmesine bas ve <b>köpeğin yüzünü</b> boya.",
                  lambda: any(m["tur"] == "firca" and m["vuruslar"] for m in p.p["maskeler"])),
        _maske_ayar(p, "pozlama", "Yüzünü aydınlat", "<b>Pozlama</b>'yı +0,3 ya da üstüne getir.", lambda v: v >= 0.3),
        _maske_ac(p, "parlaklik", "Parlaklık maskesi", "<b>Parlaklık</b> düğmesine bas. En açık yerler seçilir, <b>En koyu</b> ve <b>En açık</b> aralığı değiştirir.", tur("parlaklik")),
        _y(p)]


def _birlestir(p):
    return [
        _maske_ac(p, "Gökyüzü", "Asıl maske", "<b>Gökyüzü</b> düğmesine bas.", lambda: any(m.get("ad") == "Gökyüzü" for m in p.p["maskeler"])),
        ("Ortak yer", "<b>Birleştir</b> düğmesinden <b>Yalnız ortak yer kalsın</b>, sonra <b>Doğrusal degrade</b>'yi seç. Kırmızı yalnız gökyüzünde ve yumuşak geçişli kaldı.",
         lambda: [p.maske_ayar, p.tuval], lambda: (p.panel_ic.layout().activate(), p.panel_alan.ensureWidgetVisible(p.ters_kutu, 0, 160)),
         lambda: any(m["birles"] == "kesis" for m in p.p["maskeler"])),
        _maske_ayar(p, "pozlama", "Karart", "<b>Pozlama</b>'yı -0,6 ya da altına indir. Dağın sırtına bak, kararmadı.", lambda v: v <= -0.6),
        ("Gizle ve göster", "Listede maskenin solundaki <b>göze</b> tıkla. Maskesiz hâliyle karşılaştır, yeniden aç.", lambda: [p.maske_liste, p.tuval],
         lambda: (p.panel_ic.layout().activate(), p.panel_alan.ensureWidgetVisible(p.maske_liste, 0, 120)), lambda: any(m["gizli"] for m in p.p["maskeler"]))]


def _keskinlik(p):
    b = "Detay ve efekt"
    return [
        _yuzde_yuz(p, "Köpeğin yüzüne <b>%100</b> yakınlaş: tekerleği çevir ya da <b>Ctrl+1</b>'e bas, sonra sürükle."),
        _ayar(p, "keskinlik", "Fazlasını gör", "<b>Keskinlik</b>'i 100 yap. Tüylerin ve pencerenin kenarında sert çizgiler çıkar.", lambda v: v >= 95, b),
        _ayar(p, "keskinlik", "Yerini bul", "30 ile 60 arasına in.", lambda v: 30 <= v <= 60, b),
        _ayar(p, "kes_maske", "Düz yerleri koru", "<b>Yalnız kenarlar</b>'ı 40 ya da üstüne çıkar. Duvarın düz yerleri yeniden sakinleşir.", lambda v: v >= 40, b),
        _y(p)]


def _grenazalt(p):
    b = "Detay ve efekt"
    return [
        _ayar(p, "pozlama", "Karanlığı aç", "<b>Pozlama</b>'yı +1 ya da üstüne getir. Gölgedeki pürüz ortaya çıkar.", lambda v: v >= 1),
        _yuzde_yuz(p, "Karanlık bir köşeye <b>%100</b> yakınlaş (Ctrl+1)."),
        _ayar(p, "renk_gren", "Renkli lekeler", "<b>Renk greni azaltma</b>'yı 40 ya da üstüne çıkar.", lambda v: v >= 40, b),
        _ayar(p, "gren_azalt", "Gri pürüz", "<b>Gren azaltma</b>'yı 25 ile 60 arasına getir. İnce ayrıntı silinmeye başlarsa geri gel.", lambda v: 25 <= v <= 60, b),
        _ayar(p, "keskinlik", "Biraz geri ver", "<b>Keskinlik</b>'e 20 ile 50 arası ver.", lambda v: 20 <= v <= 50, b)]


def _sis(p):
    b = "Detay ve efekt"
    return [
        _ayar(p, "sis", "Pusu kaldır", "<b>Sis giderme</b>'yi +30 ya da üstüne çek. Arkadaki ağaçlar belirir.", lambda v: v >= 30, b),
        _ayar(p, "sis", "Sis ekle", "Şimdi -30 ya da altına in. Orman yeniden kaybolur.", lambda v: v <= -30, b),
        _ayar(p, "sis", "Seç", "Hangisini sevdiysen ona dön, ama -20 ile +25 arasında kal.", lambda v: -20 <= v <= 25, b),
        _ayar(p, "netlik", "Netlik", "<b>Netlik</b>'i +20 ile +50 arasına getir. Ağaçların kat kat ayrıldığını göreceksin.", lambda v: 20 <= v <= 50, b),
        _y(p)]


def _vinyet(p):
    b = "Detay ve efekt"
    return [
        _ayar(p, "vinyet", "Fazlasını gör", "<b>Vinyet</b>'i -80'e çek. Köşeler tünel gibi karardı.", lambda v: v <= -75, b),
        _ayar(p, "vinyet", "Belli olmasın", "-10 ile -35 arasına dön.", lambda v: -35 <= v <= -10, b),
        _ayar(p, "doygunluk", "Siyah beyaz yap", "<b>Doygunluk</b>'u -100 yap.", lambda v: v <= -100, "Renk"),
        _ayar(p, "gren", "Film greni", "<b>Film greni</b>'ni 30 ya da üstüne çıkar.", lambda v: v >= 30, b),
        _y(p)]


def _ayikla(p):
    ilk = p.yol
    return [
        ("Şeride bak", "Alttaki şeritte derslerin bütün fotoğrafları duruyor. Açık olan çerçeveli.", lambda: [p.serit, p.tuval], None, None),
        ("Seç", "Bu fotoğrafı beğendin. <b>S</b> tuşuna bas, adının başına ✓ gelir.", lambda: [p.serit, p.tuval], None, lambda: p.p["bayrak"] == 1),
        ("Yıldız ver", "<b>4</b>'e bas, dört yıldız ver.", lambda: [p.serit, p.tuval], None, lambda: p.p["yildiz"] == 4),
        ("Sıradaki", "<b>PgDown</b> ya da PgUp ile başka fotoğrafa geç.", lambda: [p.serit, p.tuval], None, lambda: p.yol != ilk),
        ("Reddet", "Bunu eleyelim: <b>X</b>. Şeritte soluklaşır, dosyası silinmez.", lambda: [p.serit, p.tuval], None, lambda: p.p["bayrak"] == -1),
        ("Süz", "Şeridin solundaki <b>huniye</b> bas ve yalnız <b>seçilenleri</b> göster.", lambda: [p.b_suz, p.serit], None, lambda: bool(p.suzgec["bayrak"]) or p.suzgec["yildiz"] > 0),
        ("Süzgeci kaldır", "Aynı menüden süzgeci kaldır, bütün fotoğraflar geri gelir.", lambda: [p.b_suz, p.serit], None, lambda: not p.suzgec["bayrak"] and not p.suzgec["yildiz"])]


def _kopyala(p):
    ilk = p.yol
    p.pano = None
    return [
        ("Hazır ayar uygula", "<b>Hazır ayarlar</b> bölümünde <b>Sıcak akşam</b> resmine tıkla.", lambda: [p.hazir_liste, p.tuval], lambda: _git(p, p.hazir_liste, "Hazır ayarlar"),
         lambda: p.p["sicaklik"] > 5),
        ("Hafiflet", "Hemen altındaki <b>Gücü</b> kaydırıcısını %40 ile %80 arasına getir.", lambda: [p.hazir_guc, p.tuval], lambda: _git(p, p.hazir_guc, "Hazır ayarlar"),
         lambda: 0 < p.p["sicaklik"] <= 23),
        ("Kopyala", "<b>Ctrl+Shift+C</b> ile bu fotoğrafın ayarlarını kopyala.", lambda: [p.tuval], None, lambda: bool(p.pano)),
        ("Başka fotoğrafa geç", "Şeritte <b>başka bir fotoğrafa</b> tıkla.", lambda: [p.serit, p.tuval], None, lambda: p.yol != ilk),
        ("Yapıştır", "<b>Ctrl+Shift+V</b> ile yapıştır. Aynı hava bu fotoğrafa da geldi.", lambda: [p.tuval, p.serit], None, lambda: p.yol != ilk and p.p["sicaklik"] > 0),
        _ayar(p, "pozlama", "Işığını uydur", "Her fotoğrafın ışığı ayrıdır. <b>Pozlama</b>'yı bu fotoğrafa göre biraz değiştir.", lambda v: v != 0)]


def _kopyalar(p):
    p.p["kopyalar"], p.p["kopya"] = [], 0
    return [
        _ayar(p, "canlilik", "Birinci yorum", "<b>Canlılık</b>'ı +20 ya da üstüne getir. Renkli hâli bu olsun.", lambda v: v >= 20, "Renk"),
        ("Kopya aç", "<b>Ctrl+Shift+N</b>'ye bas. Şimdi aynı ayarların ikinci takımındasın.", lambda: [p.tuval, p.panel_alan], None, lambda: bool(p.p["kopyalar"])),
        _ayar(p, "doygunluk", "İkinci yorum", "<b>Doygunluk</b>'u -100 yap. Bu da siyah beyazı.", lambda v: v <= -100, "Renk"),
        ("Aralarında geç", "<b>Kopyalar</b> bölümünde ilk resme tıkla. Renkli hâlin olduğu gibi duruyor.", lambda: [p.kopya_liste, p.tuval],
         lambda: _git(p, p.kopya_liste, "Kopyalar"), lambda: bool(p.p["kopyalar"]) and p.p["doygunluk"] > -100)]


def _disaaktar(p):
    from pencereler import DisaAktarPenceresi
    return [
        _ayar(p, "pozlama", "Son düzeltme", "Kaydetmeden önce <b>Pozlama</b>'yı +0,4 dolayına getir.", lambda v: v >= 0.3),
        ("Pencereyi aç", "<b>Ctrl+E</b>'ye bas. Biçim, kalite ve uzun kenarı incele, <b>Çekim bilgisi</b>'nden konumu dışarıda bırakabildiğini gör. "
         "Kaydetmek istemiyorsan <b>Vazgeç</b>'e bas.", lambda: [p.tuval, p.cubuk.widgetForAction(p.e_ust_aktar)], None,
         lambda: isinstance(QApplication.activeModalWidget(), DisaAktarPenceresi)),
        ("Hepsi bu", "Artık Ayzıt'ı baştan sona kullanabiliyorsun. Kendi fotoğrafınla başla, takıldığında <b>Shift+F1</b> ile derslere dön.", lambda: [p.tuval], lambda: p._arac("el"), None)]


KURSLAR = (
    Kurs("1. Başlangıç", (
        Ders("ekran", "Ekranı tanı", 4, "Neyin nerede durduğunu öğren, sonraki dersler hızlansın.", (
            "Ayzıt'ta ekran dört yere ayrılır. <b>Ortada</b> fotoğraf, <b>solda</b> araçlar, <b>sağda</b> ayarlar, <b>altta</b> açtığın klasördeki öteki fotoğraflar durur.",
            ("baslik", "Sol: araçlar"),
            "Araç, fotoğrafın üstünde ne yapacağını belirler. Elinde her zaman bir araç vardır: gezerken <b>El</b> (V), çerçeveyi değiştirirken <b>Kırp</b> (R), "
            "leke silerken <b>Leke silme</b> (J), renk düzeltirken <b>Beyaz ayarı damlalığı</b> (W), tek bir yeri seçerken <b>Maske</b> (M).",
            ("baslik", "Sağ: ayarlar"),
            "En üstte <b>histogram</b>, altında bölümler var. Bölümler kabaca iş sırasıyla dizilmiştir. Bir kaydırıcıyı üç yolla değiştirebilirsin: çubuğu sürükle, sağındaki sayıya "
            "tıklayıp değer yaz ya da sayının üstünde fareyi basılı tutup çek.",
            ("ipucu", "Kaydırıcıya <b>çift tıklamak</b> onu sıfırlar. Bir ayarın ne yaptığını merak ediyorsan sonuna kadar çek, bak, çift tıkla."),
            ("baslik", "Alt: fotoğraf şeridi"),
            "Aynı klasördeki fotoğraflar burada sıralanır. <b>PgUp</b> ve <b>PgDown</b> öncekine ve sonrakine geçer. Yaptığın ayarlar sen kaydetmeden saklanır, "
            "fotoğraf değiştirince kaybolmaz.",
            ("baslik", "Aklında kalsın"),
            "<b>Ctrl+K</b> komut arama kutusunu açar. Bir şeyin yerini unuttuğunda adını yazman yeter."), _ekran),
        Ders("histogram", "Histogramı oku", 5, "Gözün ekrana aldanır, histogram aldanmaz.", (
            "Sağ üstteki renkli tepeler <b>histogramdır</b>. Soldan sağa karanlıktan aydınlığa gider, yükseklik o parlaklıkta ne kadar piksel olduğunu söyler. "
            "Kırmızı, yeşil ve mavi ayrı çizilir, üst üste geldikleri yerler açık görünür.",
            ("dagilim", ("Karanlık", {"pozlama": -0.6}), ("Dengeli", {"pozlama": 0.7, "golge": 35, "parlak": -60}), ("Çok açık", {"pozlama": 2.6}),
             "Aynı fotoğraf, üç pozlama. Tepelerin nereye yığıldığına bak."),
            ("baslik", "Nasıl okunur?"),
            "Tepeler <b>sola</b> yığılmışsa fotoğraf karanlıktır. <b>Sağa</b> yığılmışsa çok açıktır. Ortada dar bir tümsek varsa fotoğraf soluktur, siyahı ve beyazı eksiktir.",
            "Doğru bir şekil yoktur. Gece fotoğrafının solda, karlı bir tarlanın sağda yığılması beklenir. Histogram sana doğruyu değil, <b>neyin olduğunu</b> söyler.",
            ("baslik", "Kenara dayanan tepeye dikkat"),
            "Tepe sağ kenara dik bir duvar gibi yapışıyorsa o yerler bembeyaz olmuştur. Buna <b>patlama</b> denir. İçinde ayrıntı kalmayan yeri hiçbir ayar geri getiremez, "
            "en iyisi pozlamayı baştan ölçülü vermektir. RAW dosyada pay daha geniştir, JPEG'de dardır.",
            ("ipucu", "<b>P</b> tuşu patlayan yerleri fotoğrafın üstünde boyar: kırmızı bembeyaz, mavi simsiyah demektir. Güneşin ya da bir ampulün ortası kırmızı kalabilir, yüz ve bulut kalmamalı.")), _histogram, "gol"),
        Ders("guvenli", "Korkmadan dene", 4, "Hiçbir şeyi bozamazsın. Geri dönmenin beş yolu var.", (
            "Ayzıt fotoğraf dosyana <b>hiç dokunmaz</b>. Yaptıkların fotoğrafın yanında duran küçük bir ayar dosyasına yazılır. "
            "Yeni bir resim ancak <b>Dışa aktar</b> dediğinde oluşur. Bu yüzden abartmaktan çekinme, öğrenmenin yolu odur.",
            ("baslik", "Geri dönmenin yolları"),
            "<b>Tek ayar:</b> kaydırıcıya çift tıkla.",
            "<b>Son adım:</b> Ctrl+Z geri alır, Ctrl+Y yeniden uygular.",
            "<b>Daha eski bir an:</b> Geçmiş bölümünde o adıma tıkla.",
            "<b>Her şey:</b> Düzen menüsündeki Tüm ayarları sıfırla (Ctrl+Shift+R).",
            "<b>İki yorum birden:</b> Ctrl+Shift+N fotoğrafın kopyasını açar. Birini renkli, ötekini siyah beyaz yapabilirsin. Dosya çoğalmaz.",
            ("baslik", "Gözünü dinlendir"),
            "Uzun bakınca göz yaptığın değişikliğe alışır ve hep biraz daha istersin. Arada <b>Y</b> ile ilk hâline ya da <b>K</b> ile ikisine yan yana bak.",
            ("karsi", ("Ölçülü", {"pozlama": 0.7, "golge": 30, "parlak": -30, "canlilik": 15}),
             ("Abartılı", {"pozlama": 1, "golge": 100, "parlak": -100, "netlik": 90, "doygunluk": 80}), "Çizgiyi sürükle. Sağdaki ilk anda çarpıcı, ikinci bakışta yorucudur."),
            ("ipucu", "Bitirdiğini sandığında en güçlü ayarını yarıya indir ve bir daha bak. Çoğu zaman daha iyi durur.")), _guvenli))),
    Kurs("2. Işık", (
        Ders("pozlama", "Pozlama ve kontrast", 5, "Her düzenlemenin ilk iki adımı.", (
            "<b>Pozlama</b> bütün fotoğrafı birlikte açar ya da koyulaştırır. Fotoğraf makinesindeki ışık birimiyle ölçülür: <b>+1</b> ışığı iki katına çıkarır, <b>-1</b> yarıya indirir.",
            ("karsi", ("Çekildiği gibi", {}), ("Pozlama +0,8", {"pozlama": 0.8}), "Pozlama her yeri aynı oranda açar, gökyüzü de dağ da değişir."),
            ("baslik", "Neye göre ayarlanır?"),
            "Fotoğrafın <b>konusuna</b> göre. Portrede yüze, manzarada ön plana bak. Konu iyi görünürken gökyüzü fazla açıldıysa pozlamayı geri çekme, sonraki derste gökyüzünü ayrıca toplayacaksın.",
            ("baslik", "Kontrast"),
            "<b>Kontrast</b> açık yerleri daha açık, koyu yerleri daha koyu yapar. Artırınca fotoğraf canlanır ve sertleşir, azaltınca yumuşar ve solar. Çoğu fotoğrafa <b>+10 ile +30</b> arası yeter.",
            ("karsi", ("Kontrast yok", {"pozlama": 0.8}), ("Kontrast +25", {"pozlama": 0.8, "kontrast": 25}), "Dağın katmanlarına ve göle bak."),
            ("ipucu", "Sıra önemli: önce pozlama, sonra kontrast. Karanlık bir fotoğrafa kontrast eklersen daha da kararır.")), _pozlama, "gol"),
        Ders("golge", "Gölgeler ve parlak alanlar", 6, "Parlak gökyüzünü ve karanlık ön planı aynı karede kurtar.", (
            "Gözün parlak gökyüzünü de gölgedeki ağacı da aynı anda görür, fotoğraf makinesi görmez. Bu iki kaydırıcı arayı kapatır: her biri yalnız <b>kendi bölgesine</b> dokunur.",
            ("baslik", "Parlak alanlar"),
            "<b>Sola</b> çekince gökyüzü, bulut, beyaz gömlek gibi açık yerler koyulaşır ve içlerindeki renk ortaya çıkar. Karanlık yerler yerinde kalır.",
            ("karsi", ("Parlak alanlar 0", {"pozlama": 0.8}), ("Parlak alanlar -70", {"pozlama": 0.8, "parlak": -70}), "Ufkun üstündeki beyazlık gitti, renk geri geldi. Kayalar neredeyse aynı."),
            ("baslik", "Gölgeler"),
            "<b>Sağa</b> çekince karanlıkta kalan ayrıntı açılır. Karanlık yerde her zaman biraz <b>gren</b> (pürüz) saklıdır, çok açınca o da görünür.",
            ("karsi", ("Gölgeler 0", {"pozlama": 0.8, "parlak": -70}), ("Gölgeler +50", {"pozlama": 0.8, "parlak": -70, "golge": 50}), "Bu kez kayalar ve tepeler açılır, gökyüzü yerinde durur."),
            ("baslik", "Birlikte kullanım"),
            "Manzarada en sık kullanılan ikili budur: parlak alanlar aşağı, gölgeler yukarı. İkisini de sonuna çekersen fotoğraf düz ve yapay görünür, çünkü ışığın geldiği yön kaybolur. "
            "Gölgeyi <b>+30 ile +50</b> arasında tut, ardından biraz kontrast ver.",
            ("ipucu", "Bembeyaz olmuş yere parlak alanlar ayrıntı getirmez, orayı yalnız griye çevirir. <b>P</b> ile önce patlamış mı diye bak.")), _golge),
        Ders("uclar", "Beyaz ve siyah noktası", 5, "Soluk fotoğrafa gücünü geri ver.", (
            "Bir fotoğrafta gerçekten beyaz ve gerçekten siyah birer küçük yer yoksa göz onu puslu görür. <b>Beyazlar</b> ve <b>Siyahlar</b> bu iki ucu yerine koyar.",
            ("karsi", ("Uçlar boş", {"parlak": -40}), ("Beyazlar +45, Siyahlar -30", {"parlak": -40, "beyaz": 45, "siyah": -30}), "Aynı ışık, ama sağdaki daha derin duruyor."),
            ("baslik", "Öbür kaydırıcılardan farkı"),
            "Parlak alanlar ve gölgeler geniş bölgeleri yönetir. Beyazlar ve siyahlar histogramın <b>iki ucunu</b> çeker. Kısacası önce bölgeleri dengele, uçları en son yerleştir.",
            ("baslik", "Nereye kadar?"),
            "<b>P</b> uyarısını aç. Beyazları kırmızı görünene kadar artır, sonra kırmızı kaybolana kadar geri gel. Siyahlarda en koyu birkaç noktanın mavi kalması zarar vermez, "
            "fotoğrafa taban olur.",
            ("dagilim", ("Önce", {"parlak": -40}), ("Sonra", {"parlak": -40, "beyaz": 45, "siyah": -30}), "Tepeler iki uca doğru açıldı."),
            ("ipucu", "Sisli sabah, dumanlı sahne gibi fotoğraflarda soluk durmak havanın kendisidir. Orada uçları zorlama.")), _uclar, "gol"),
        Ders("egri", "Ton eğrisi", 7, "Işığı kaydırıcıların yetmediği yerde elinle çiz.", (
            "Ton eğrisinde yatay eksen fotoğrafın <b>şimdiki</b> parlaklığı, dikey eksen <b>olacağı</b> parlaklıktır. Solda koyular, sağda parlaklar durur. "
            "Düz köşegen çizgi hiçbir şeyi değiştirmez. Çizgiyi bir yerde yukarı çekersen o parlaklıktaki her yer açılır.",
            ("egri", ("Kontrast (S)", S_EGRI), ("Soluk film", SOLUK), ("Orta tonları aç", ACIK), "En çok işine yarayacak üç biçim."),
            ("baslik", "S eğrisi"),
            "Parlaklar biraz yukarı, koyular biraz aşağı: kontrast kaydırıcısının yaptığı işi yapar, ama nerede ve ne kadar olacağını sen seçersin.",
            ("karsi", ("Düz çizgi", {"pozlama": 0.4}), ("S eğrisi", {"pozlama": 0.4, "egri": S_EGRI}), "Küçük bir S bile belli olur."),
            ("baslik", "Soluk film"),
            "Sol uçtaki noktayı yukarı kaldırınca siyahlar griye döner. Eski baskı havası buradan gelir.",
            ("karsi", ("Düz çizgi", {"pozlama": 0.4}), ("Soluk film", {"pozlama": 0.4, "egri": SOLUK}), "En koyu yer artık siyah değil."),
            ("baslik", "Renk kanalları"),
            "Üstteki düğmelerden kırmızı, yeşil ya da mavi kanalı seçince eğri yalnız o rengi değiştirir. Maviyi koyularda kaldırıp parlaklarda indirmek gölgeyi soğutur, ışığı ısıtır.",
            ("ipucu", "Eğride hangi noktanın nereye denk geldiğini kestiremiyorsan Araçlar menüsünden Fotoğrafın üstünde sürükle, sonra <b>Ton eğrisini değiştir</b>'i seç. "
             "Fotoğrafta bir yere basıp yukarı ya da aşağı çek, eğri kendisi bükülür.")), _egri, "gol"))),
    Kurs("3. Renk", (
        Ders("beyaz", "Beyaz ayarı", 6, "Beyaz gerçekten beyaz olunca öbür renkler de yerine oturur.", (
            "Gölgedeki kar mavi, ampulün altındaki masa sarı çıkar. Gözün bunu kendisi düzeltir, fotoğraf makinesi her zaman düzeltemez. <b>Beyaz ayarı</b> bu renk kaymasını geri alır.",
            ("karsi", ("Çekildiği gibi", {}), ("Düzeltilmiş", {"sicaklik": 28, "ton": -26}), "Kara bak: soldaki mavi, sağdaki kar rengi."),
            ("baslik", "İki kaydırıcı"),
            "<b>Sıcaklık</b> sola mavi, sağa sarı ekler. <b>Renk tonu</b> sola yeşil, sağa mor ekler. Önce sıcaklığı, sonra gerekiyorsa tonu düzelt.",
            ("baslik", "Damlalıkla tek tıkta"),
            "<b>W</b> ile damlalığı al ve gri ya da beyaz olması gereken bir yere tıkla: kar, beton, beyaz gömlek, kâğıt. Bembeyaz patlamış yere tıklama, orada renk bilgisi kalmamıştır.",
            ("baslik", "Doğru olan her zaman güzel değildir"),
            "Gün batımını tamamen nötr yaparsan akşam hissi gider. Mum ışığı da biraz sarı kalmalı. Önce damlalıkla doğrusunu bul, sonra sıcaklığı <b>gözüne göre</b> biraz oynat.",
            ("karsi", ("Doğru", {"sicaklik": 28, "ton": -26}), ("Soğuk bırakılmış", {"sicaklik": -5, "ton": -14}), "Aynı kar. Sağdaki daha soğuk bir gün anlatıyor, bu da bir tercihtir."),
            ("ipucu", "Aynı ışıkta çekilmiş on fotoğrafın birini düzelt, ayarı ötekilere yapıştır. Nasıl yapılacağı İş akışı kursunda.")), _beyaz, "kizak"),
        Ders("canlilik", "Canlılık ve doygunluk", 4, "İkisi de renk ekler, biri daha dikkatlidir.", (
            "<b>Doygunluk</b> bütün renkleri aynı oranda güçlendirir. <b>Canlılık</b> önce soluk renklere gider, zaten güçlü olanlara ve ten rengine az dokunur.",
            ("karsi", ("Canlılık +70", {"canlilik": 70}), ("Doygunluk +70", {"doygunluk": 70}), "Sayılar aynı. Sağda güçlü renkler boya gibi durmaya başlar."),
            ("baslik", "Hangisini ne zaman?"),
            "Önce <b>Canlılık</b>'ı dene, +15 ile +35 arası çoğu fotoğrafa yeter. Doygunluğu daha çok <b>azaltmak</b> için kullan: -20 dolayı sakin, film gibi bir hava verir, -100 siyah beyaz yapar.",
            ("karsi", ("Doygunluk -35", {"doygunluk": -35, "kontrast": 10}), ("Siyah beyaz", {"doygunluk": -100, "kontrast": 25}), "Rengi azaltmak da bir ayardır."),
            ("baslik", "Fazlası nasıl anlaşılır?"),
            "Renkli yerin içindeki ayrıntı kaybolur: yaprak tek parça yeşile, çiçek tek parça kırmızıya döner. Bunu gördüğünde yarıya in.",
            ("ipucu", "Kontrast eklemek renkleri de güçlendirir. Bu yüzden rengi ışıktan sonra ayarla.")), _canlilik, "meyve"),
        Ders("hsl", "Tek bir rengi değiştir", 7, "Gölü daha turkuaz, yeşili daha sakin yap. Öteki renkler yerinde kalsın.", (
            "<b>Renk karışımı (HSL)</b> fotoğrafı sekiz renk ailesine ayırır: kırmızı, turuncu, sarı, yeşil, camgöbeği, mavi, mor, macenta. Her ailenin üç ayarı vardır.",
            "<b>Ton</b> rengi komşusuna kaydırır, yeşil sarıya ya da camgöbeğine döner. <b>Doygunluk</b> o rengi güçlendirir ya da soldurur. <b>Parlaklık</b> o rengi açar ya da koyulaştırır.",
            ("karsi", ("Çekildiği gibi", {"pozlama": 0.4}), ("Yalnız göl", {"pozlama": 0.4, "hsl_d4": 70, "hsl_p4": 70}), "Değişen tek şey camgöbeği. Dağa ve gökyüzüne bak, aynı."),
            ("baslik", "Sık işe yarayanlar"),
            "Gökyüzü solgunsa <b>Mavi</b>'nin parlaklığını azalt. Çimen neon gibi duruyorsa <b>Yeşil</b>'in doygunluğunu düşür, tonunu hafifçe sarıya kaydır. Ten kızarıksa <b>Kırmızı</b>'nın doygunluğunu biraz indir.",
            ("karsi", ("Göl turkuaz", {"pozlama": 0.4, "hsl_d4": 30, "hsl_p4": 20}), ("Göl mavi", {"pozlama": 0.4, "hsl_t4": 70, "hsl_d4": 30, "hsl_p4": 20}), "Ton kaydırıcısı rengin kendisini değiştirir."),
            ("baslik", "Rengin adını bilmiyorsan"),
            "Bölümün altındaki <b>Nokta rengi</b> düğmesine bas ve fotoğrafta o renge tıkla. Yalnız tıkladığın renk için üç kaydırıcı açılır. <b>Yayılım</b> ona ne kadar benzeyen renklerin de değişeceğini söyler.",
            ("ipucu", "Bir rengi çok zorlarsan kenarlarda lekelenme olur. Yakınlaşıp bak, görürsen azalt.")), _hsl, "gol"),
        Ders("renklendirme", "Renklendirme", 6, "Gölgeye bir renk, ışığa başka bir renk ver.", (
            "Sinemada gölgelerin mavimsi, ışığın turuncu olduğunu görmüşsündür. <b>Renklendirme</b> bunu yapar: gölgelere, orta tonlara ve parlak alanlara ayrı ayrı renk katar.",
            ("karsi", ("Renksiz", {"pozlama": 0.6}), ("Mavi gölge, turuncu ışık",
             {"pozlama": 0.6, "rb_golge_t": 225, "rb_golge_d": 35, "rb_parlak_t": 38, "rb_parlak_d": 30}), "Işığın geldiği yer ısındı, ön plan soğudu."),
            ("baslik", "Tekerler nasıl kullanılır?"),
            "Her teker bir bölge içindir. Noktayı <b>merkezden uzaklaştırdıkça</b> renk güçlenir, <b>çevresinde döndürdükçe</b> renk değişir. Altındaki sekmelerde aynı şeyin kaydırıcıları durur: Renk, Miktar, Parlaklık.",
            ("baslik", "Uyumlu iki renk"),
            "Tekerde karşı karşıya duran renkler birbirini öne çıkarır: mavi ile turuncu, camgöbeği ile kırmızı. Miktarı <b>10 ile 30</b> arasında tut. İzleyen rengi fark etmemeli, havayı hissetmeli.",
            ("karsi", ("Sıcak anı", {"pozlama": 0.6, "rb_genel_t": 35, "rb_genel_d": 28, "doygunluk": -20}),
             ("Soğuk sabah", {"pozlama": 0.6, "rb_genel_t": 215, "rb_genel_d": 28, "doygunluk": -20}), "Genel teker bütün fotoğrafa tek renk katar."),
            ("ipucu", "<b>Denge</b> kaydırıcısı sınırı oynatır: sağa çekince daha çok yer parlak sayılır.")), _renklendirme, "gunbatimi"))),
    Kurs("4. Çerçeve ve onarım", (
        Ders("kirpma", "Kırpma ve oran", 5, "Fotoğrafı güzelleştirmenin en ucuz yolu, fazlasını atmaktır.", (
            "İyi bir kırpma izleyene nereye bakacağını söyler. Kendine sor: bu fotoğraf <b>neyin</b> fotoğrafı? Ona hizmet etmeyen kenarı at.",
            ("resimler", ("Çekildiği gibi", {}), ("Kırpılmış", {"kirp": KIRP}), "Köpek aynı köpek, ama artık fotoğrafın konusu o."),
            ("baslik", "Üçler kuralı"),
            "Kırpma açıkken fotoğrafın üstünde iki yatay, iki dikey çizgi görünür. Konuyu tam ortaya değil bu çizgilerin <b>kesiştiği yere</b> koymak çoğu zaman daha canlı durur. "
            "Baktığı ya da yürüdüğü yönde boşluk bırak.",
            ("baslik", "Oran nereye göre seçilir?"),
            "<b>1:1</b> ve <b>4:5</b> telefonda akışta büyük görünür. <b>9:16</b> hikâye içindir. <b>16:9</b> ekrana ve videoya uyar. <b>3:2</b> çoğu fotoğraf makinesinin ve 10x15 baskının oranıdır.",
            ("baslik", "Kırpma öner"),
            "Karar veremiyorsan <b>Kırpma öner</b>'e bas. Ayzıt konuyu bulup bir çerçeve önerir, yeniden basınca sıradakini gösterir.",
            ("ipucu", "Kırpılan yer silinmez. Aracı yeniden açınca bütün fotoğraf oradadır. Ama küçük bir parçayı büyütürsen baskıda bulanık çıkar.")), _kirpma, "kopek"),
        Ders("ufuk", "Ufuk ve perspektif", 6, "Eğik ufuk ve devrilen bina ilk bakışta göze batar.", (
            "Deniz, göl ve ufuk düz durmalı. Bir derecelik eğiklik bile fark edilir. <b>Ufuk düzeltme</b> fotoğrafı döndürür, boşta kalan köşeleri kendisi kırpar.",
            ("resimler", ("Eğik", {"foto": "gol", "pozlama": 0.4, "kirp": {"aci": 4}}), ("Düz", {"foto": "gol", "pozlama": 0.4}), "Yalnız dört derece."),
            ("baslik", "Binalar neden arkaya devrilir?"),
            "Yüksek bir binayı çekmek için makineyi yukarı kaldırınca dik çizgiler tepede birbirine yaklaşır. <b>Dikey perspektif</b> onları yeniden dikleştirir. "
            "Yandan çektiysen <b>Yatay perspektif</b> aynı işi sağ sol için yapar.",
            ("resimler", ("Çekildiği gibi", {}), ("Düzeltilmiş", {"kirp": DIK}), "Sütunlara bak: soldakiler geriye yatıyor, sağdakiler ayakta."),
            ("baslik", "Kendisi düzeltsin"),
            "<b>Kendisi düzeltsin</b> menüsü fotoğraftaki düz çizgileri bulup ufku ya da dik çizgileri hesaplar. Doğada düz çizgi azdır, orada bulamazsa kaydırıcıyla sen düzelt.",
            ("ipucu", "Her şeyi milim milim dikleştirme. Çok yüksek binalarda az bir devrilme doğal görünür.")), _ufuk, "bina"),
        Ders("leke", "Leke silme", 5, "Toz, sivilce, tabela, kablo: dikkati dağıtan ne varsa.", (
            "<b>Leke silme</b> aracıyla (J) lekeye tıklarsın, Ayzıt yakından benzer bir yer bulup üstüne kopyalar ve kenarını eritir. Uzun şeyleri, örneğin kabloyu, basılı tutup boyarsın.",
            ("karsi", ("Budaklı", {"yakin": DUVAR_YERI}), ("Silinmiş", {"yakin": DUVAR_YERI, "lekeler": LEKELER}), "Duvarın sol yanı, yakından. Beş tıklama."),
            ("baslik", "Fırçanın boyu"),
            "Fırça lekeden <b>biraz büyük</b> olsun. Çok büyük seçersen gereksiz yeri de değiştirir, küçük kalırsa lekenin kenarı halka gibi durur.",
            ("baslik", "Görünmeyen tozlar"),
            "Makinenin içine giren toz, gökyüzünde soluk gri nokta olur. Ekranda kaçar, baskıda çıkar. <b>Toz lekelerini göster</b> kutusu fotoğrafı karartır, tozları beyaz nokta yapar.",
            ("baslik", "Sırası"),
            "Önce büyükleri, sonra küçükleri sil. Her birinden sonra uzaklaşıp bak: desen tekrar ediyorsa <b>Alt + tıkla</b> ile o düzeltmeyi kaldır, başka boyda dene.",
            ("ipucu", "İnsan yüzünde yalnız geçici olanı sil. Sivilce bir hafta sonra gider, ben gitmez.")), _leke, "kopek"),
        Ders("objektif", "Objektif düzeltme", 4, "Eğilen düz çizgiler ve renkli kenarlar.", (
            "Her objektif biraz kusur bırakır. Geniş açı düz çizgileri dışa doğru büker, parlak gökyüzünün önündeki ince kenarlarda mor ya da yeşil bir şerit kalır.",
            ("resimler", ("Eğilmiş", {"bozulma": -45}), ("Düz", {}), "Duvarın tahtalarına bak. Soldaki eğrilik göstermek için abartıldı."),
            ("baslik", "Eğilen çizgiler"),
            "<b>Fıçı düzeltme</b>'yi çizgiler düzelene kadar oynat. Fotoğrafın kenarına yakın bir çizgi seç, eğrilik en çok orada belli olur. Ortadaki çizgiye bakarak ayarlama.",
            ("baslik", "Renkli kenarlar"),
            "Yakınlaş ve gökyüzünün önündeki dal, çatı, direk gibi yerlere bak. Mor şerit görürsen <b>Mor saçak</b>'ı, yeşilse <b>Yeşil saçak</b>'ı kaybolana kadar artır, daha ileri gitme.",
            ("ipucu", "Manzarada küçük bir eğrilik zarar vermez. Mimaride ve ürün fotoğrafında ilk düzeltilecek şeylerden biridir.")), _objektif, "kopek"))),
    Kurs("5. Maskeler", (
        Ders("degrade", "Degradeler", 6, "Yalnız gökyüzünü karart, yalnız bir yeri aydınlat.", (
            "Şimdiye kadarki ayarlar bütün fotoğrafı değiştirdi. <b>Maske</b> ayarı yalnız seçtiğin yere verir. En kolay iki maske degradelerdir: yumuşak geçişli oldukları için izleri belli olmaz.",
            ("karsi", ("Maskesiz", {"pozlama": 0.9}), ("Üstte doğrusal degrade", {"pozlama": 0.9, "maskeler": [GOK]}), "Ön plan aydınlık kaldı, gökyüzü rengini geri aldı."),
            ("baslik", "Doğrusal"),
            "Bir kenardan başlar, iki nokta arasında yavaşça azalır. Gökyüzü ve zemin içindir. Noktaların arası <b>açıldıkça</b> geçiş yumuşar.",
            ("baslik", "Dairesel"),
            "Yuvarlak bir alandır. Yüzü ya da konuyu biraz aydınlatmak için bire birdir. <b>Tersini seç</b> dersen dışı ayarlanır, böylece kenarları karartıp ortayı öne çıkarırsın.",
            ("karsi", ("Maskesiz", {"pozlama": 0.4}), ("Gölde ışık", {"pozlama": 0.4, "maskeler": [ISIK_HAVUZU]}), "Göz aydınlık yere gider."),
            ("ipucu", "<b>O</b> tuşu maskenin yerini kırmızı gösterir. İlk ayarı verince kırmızı kendiliğinden kapanır.")), _degrade, "gol"),
        Ders("yapayzeka", "Yapay zekâyla seçme", 5, "Konuyu ve gökyüzünü sen boyama, Ayzıt bulsun.", (
            "<b>Yapay zekâ seçsin</b> başlığındaki düğmeler fotoğrafa bakıp yeri kendileri bulur. Hepsi bilgisayarında çalışır, fotoğrafın internete gitmez.",
            "<b>Konu:</b> öne çıkan kişi, hayvan ya da nesne.",
            "<b>Kişi:</b> kişinin tamamı ya da yalnız yüzü, saçı, teni, kıyafeti.",
            "<b>Gökyüzü:</b> dağın ve ağacın çevresinden dolaşır.",
            "<b>Nesne:</b> tıkladığın şeyi seçer. Alt ile tıkladığın yeri çıkarır.",
            "<b>Manzara:</b> ağaç ve çimen, su, dağ, bina ya da yol.",
            "<b>Derinlik:</b> yakındakiler ya da uzaktakiler.",
            ("karsi", ("Çekildiği gibi", {}), ("Yalnız gökyüzü", {"maskeler": [_maske("resim", {"parlak": -80, "netlik": 40}, bul="Gökyüzü")]}),
             "Gökyüzü düğmesiyle seçildi. Dağın sırtı ve kar aynı kaldı."),
            ("baslik", "Konu ve arkası"),
            "En çok işe yarayan ikili: konuya biraz ışık, arkaya biraz karanlık. Konuyu seçip aydınlat, sonra <b>Diğer</b> menüsünden <b>Tersini ayrı maske yap</b> de ve onu koyulaştır.",
            ("baslik", "Kenarına bak"),
            "Seçim saçta ve ince dallarda şaşabilir. Yakınlaşıp kırmızı alanın kenarına bak. Taşan yeri <b>Birleştir</b> menüsündeki <b>Maskeden çıkar</b> ile fırçayla düzeltirsin.",
            ("ipucu", "Maskede küçük sayılar yeter. Konuya +0,3 pozlama, arkaya -0,3 zaten yarım duraktan fazla fark eder.")), _yapayzeka, "kizak"),
        Ders("firca", "Fırça, renk ve parlaklık maskesi", 7, "Yeri kendin tarif etmenin üç yolu.", (
            "Yapay zekânın bilmediği bir yer istiyorsan sen tarif edersin: ya boyayarak, ya rengini göstererek, ya da ne kadar aydınlık olduğunu söyleyerek.",
            ("baslik", "Fırça"),
            "Boyadığın yer seçilir. <b>Kenar yumuşaklığı</b> yüksekken iz belli olmaz. Taşırırsan <b>Silgi</b> kutusunu işaretleyip geri al.",
            ("baslik", "Renk"),
            "Fotoğrafta bir renge tıklarsın, o renkteki her yer seçilir. <b>Renk aralığı</b> ne kadar benzeyenlerin gireceğini belirler. Duvar, çiçek, kıyafet için en hızlı yol budur.",
            ("karsi", ("Sarı duvar", {}), ("Mavi duvar", {"maskeler": [DUVAR]}), "Duvarın rengine tıklandı, <b>Rengi kaydır</b> ile değişti. Köpek ve pencere yerinde."),
            ("baslik", "Parlaklık"),
            "Yalnız aydınlık, orta ya da karanlık yerleri seçer. Aralığı <b>En koyu</b> ve <b>En açık</b> ile verirsin. Bütün gölgeleri soğutmak ya da yalnız ışığı ısıtmak için uygundur.",
            ("ipucu", "Renk maskesi aynı rengi başka yerde de bulur. İstemediğin yeri çıkarmayı sonraki derste göreceksin.")), _firca, "kopek"),
        Ders("birlestir", "Maskeleri birleştir", 6, "Ekle, çıkar, ortak yeri bırak.", (
            "Tek bir maske bazen fazla, bazen eksik seçer. Bir maskeyi seçip <b>Birleştir</b> menüsünü açınca ona ikinci bir parça katarsın. Ayarlar ortak kalır.",
            "<b>Maskeye ekle:</b> iki yer birden seçilir. Gökyüzü ve sudaki yansıması gibi.",
            "<b>Maskeden çıkar:</b> ikinci yer dışarıda kalır. Bütün üst yarı, ama dağ olmasın.",
            "<b>Yalnız ortak yer kalsın:</b> ikisinin üst üste geldiği yer seçilir. Gökyüzünün yalnız sağ yanı gibi.",
            ("karsi", ("Bütün gökyüzü", {"foto": "gol", "pozlama": 0.6, "maskeler": [GOK_HEPSI]}),
             ("Yalnız sağ yanı", {"foto": "gol", "pozlama": 0.6, "maskeler": [GOK_HEPSI, GOK_SAG]}), "İki maskenin ortak yeri: gökyüzü ve sağdan gelen degrade."),
            ("baslik", "Listeyi okumak"),
            "Asıl maskeler numaralıdır. Parçalar altlarında <b>Eklenen</b>, <b>Çıkarılan</b> ya da <b>Ortak yer</b> diye yazar. Soldaki göz maskeyi gizler, Delete seçili olanı siler.",
            ("ipucu", "En sık iş: Gökyüzü seç, sonra doğrusal degradeyle ortak yerini al. Gökyüzü yukarı doğru yavaşça koyulaşır, dağlara dokunulmaz.")), _birlestir, "gol"))),
    Kurs("6. Detay", (
        Ders("keskinlik", "Keskinlik", 5, "Net fotoğrafı daha net göster, bulanığı kurtarmayı bekleme.", (
            "<b>Keskinlik</b> kenarların iki yanındaki farkı artırır. Net çekilmiş fotoğrafı toparlar. Titremiş ya da odağı kaçmış fotoğrafı düzeltmez.",
            ("baslik", "Yüzde yüzde bak"),
            "Keskinlik küçültülmüş görüntüde yanıltır. Önce fotoğrafı <b>%100</b>'e getir, sonra ayarla.",
            ("baslik", "Üç kaydırıcı"),
            "<b>Keskinlik</b> gücüdür, 30 ile 60 arası çoğu zaman yeter. <b>Keskinlik genişliği</b> kenarın kalınlığıdır: ince dokuda sola, yumuşak konuda sağa. "
            "<b>Yalnız kenarlar</b> düz yerleri korur, böylece gökyüzü ve ten pürüzlenmez.",
            ("karsi", ("Keskinlik 0", {"yakin": YUZ}), ("Keskinlik 60", {"yakin": YUZ, "keskinlik": 60, "kes_maske": 30}), "Yakından. Tüylere ve pencerenin kenarına bak."),
            ("baslik", "Fazlası"),
            "Kenarların çevresinde ince beyaz çizgi görüyorsan geçtin demektir. Kaybolana kadar azalt.",
            ("ipucu", "Dışa aktarırken <b>Keskinleştir</b> seçeneğinde Ekran için ya da Baskı için dersen küçülen resim de kendi boyuna göre toparlanır.")), _keskinlik, "kopek"),
        Ders("grenazalt", "Gren azaltma", 5, "Karanlıkta çekilmiş fotoğrafın pürüzünü yumuşat.", (
            "Işık azken makine sinyali güçlendirir, pürüz de güçlenir. İki türü vardır: gri noktalar ve renkli lekeler. İkisinin kaydırıcısı ayrıdır.",
            ("baslik", "Önce renkli lekeler"),
            "<b>Renk greni azaltma</b> yeşil ve mor lekeleri siler, ayrıntıya az dokunur. Çekinmeden kullanabilirsin.",
            ("baslik", "Sonra gri pürüz"),
            "<b>Gren azaltma</b> yüzeyi yumuşatır, ama fazlası ince ayrıntıyı da siler ve ten plastik gibi durur. 20 ile 50 arasında kal.",
            ("karsi", ("Çekildiği gibi", {"yakin": KARANLIK, "pozlama": 1.2}), ("Gren azaltılmış", {"yakin": KARANLIK, "pozlama": 1.2, "gren_azalt": 45, "renk_gren": 60}), "Fotoğrafın karanlık bir köşesi, yakından."),
            ("baslik", "Sırası"),
            "Önce ışığı düzelt. Gölgeyi açtıkça gren ortaya çıkar, bu yüzden grenle en son uğraş. Ardından biraz keskinlik ver.",
            ("ipucu", "Biraz gren kötü değildir. Baskıda ve telefonda çoğu görünmez, eski film havası da ondan gelir.")), _grenazalt, "gece"),
        Ders("sis", "Doku, netlik ve sis giderme", 5, "Üçü de belirginlik verir, ama farklı boydaki ayrıntıya.", (
            "<b>Doku</b> en ince ayrıntıyı öne çıkarır: kumaş, taş, yaprak. <b>Netlik</b> daha geniş yerlerin kontrastını artırır: bulut, dağ, kaslı bir yüz. <b>Sis giderme</b> uzaktaki pusu kaldırır.",
            ("karsi", ("Puslu", {}), ("Sis giderme +45", {"sis": 45}), "Uzaktaki ağaçlar yeniden seçiliyor."),
            ("baslik", "Eksi yönleri"),
            "Üçü de sola çekilebilir. Eksi doku teni yumuşatır. Eksi netlik rüya gibi bir hava verir. Eksi sis giderme fotoğrafa <b>sis ekler</b>.",
            ("karsi", ("Netlik -90", {"netlik": -90}), ("Netlik +90", {"netlik": 90}), "Aynı orman, iki ayrı hava."),
            ("baslik", "Dikkat"),
            "Sis giderme fotoğrafı koyulaştırır ve rengi güçlendirir. Ardından pozlamayı biraz aç. Netliği portrede az kullan, yaşlandırır.",
            ("ipucu", "Sis bazen fotoğrafın ta kendisidir. Kaldırmadan önce bir de artırmayı dene.")), _sis, "sis"),
        Ders("vinyet", "Vinyet ve film greni", 4, "Son dokunuş: bakışı ortaya topla, yüzeye doku ver.", (
            "<b>Vinyet</b> köşeleri karartır ya da aydınlatır. Göz aydınlık yere gittiği için hafif bir karartma bakışı konuya toplar.",
            ("karsi", ("Vinyet yok", {"sicaklik": 20}), ("Vinyet -30", {"sicaklik": 20, "vinyet": -30}), "Köşelere bak. İlk bakışta fark etmiyorsan doğru yerdesin."),
            ("baslik", "Ne kadar?"),
            "<b>-10 ile -30</b> arası belli olmaz, işini görür. <b>Vinyet genişliği</b> karartmanın ortaya ne kadar yaklaşacağını belirler.",
            ("baslik", "Film greni"),
            "<b>Film greni</b> fotoğrafa bilerek ince bir pürüz katar. Fazla temiz duran, dijital görünen fotoğrafı yumuşatır, siyah beyaza çok yakışır. <b>Gren boyutu</b> filmin inceliğidir.",
            ("karsi", ("Renkli", {"sicaklik": 20}), ("Siyah beyaz, vinyet ve gren", {"doygunluk": -100, "kontrast": 25, "vinyet": -30, "gren": 45}), "Üç küçük ayar birlikte eski bir baskıyı andırır."),
            ("ipucu", "Vinyet kırpmadan sonra çizilir. Çerçeveyi değiştirsen de köşelerde kalır.")), _vinyet, "kizak"))),
    Kurs("7. İş akışı", (
        Ders("ayikla", "Ayıklama", 5, "Yüz fotoğraftan en iyi onunu dakikalar içinde seç.", (
            "Düzenlemeye başlamadan önce <b>seç</b>. Kötü fotoğrafa harcanan zaman iyisinden çalınır. İlk turda düşünme, ilk hissine güven.",
            ("resimler", ("★★★★ seçildi", {"foto": "gunbatimi"}), ("★★★ seçildi", {"foto": "kizak"}), ("✕ reddedildi", {"foto": "gece"}), "Önce ele, sonra yalnız kalanlarla uğraş."),
            ("baslik", "Birinci tur: bayrak"),
            "<b>S</b> seçer, <b>X</b> reddeder, <b>U</b> bayrağı kaldırır. PgDown ile sıradakine geç. Bulanık, gözü kapalı, tekrar olanlara X. Hiçbir dosya silinmez, yalnız işaretlenir.",
            ("baslik", "İkinci tur: yıldız"),
            "Seçtiklerine <b>1 ile 5</b> arası yıldız ver, <b>0</b> kaldırır. 5'i cimri kullan: yalnız göstereceğin fotoğraflar.",
            ("baslik", "Süz"),
            "Şeridin solundaki <b>huni</b> düğmesi yalnız seçilenleri, yıldızlıları ya da bir renk etiketini gösterir. Düzenlemeye bu kısa listeyle başla.",
            ("baslik", "İki benzer kare"),
            "Kararsız kaldığında <b>%100</b>'e yakınlaşıp göze ve kenarlara bak. Aynı anın iki karesinden netini tut, ötekini reddet.",
            ("ipucu", "Bir gün bekleyip yeniden bak. Çekerken yaşadığın an fotoğrafı olduğundan güzel gösterir.")), _ayikla, "kizak"),
        Ders("kopyala", "Hazır ayar ve kopyalama", 6, "Bir kez yap, yüz fotoğrafa uygula.", (
            "Aynı yerde, aynı ışıkta çekilen fotoğraflar aynı ayarı ister. Birini düzelt, ayarı ötekilere taşı.",
            ("baslik", "Kopyala, yapıştır"),
            "<b>Ctrl+Shift+C</b> açık fotoğrafın ayarlarını kopyalar. Şeritte Ctrl ile birkaç fotoğraf seç, <b>Ctrl+Shift+V</b> hepsine yapıştırır. "
            "Kırpma, maske ve leke o fotoğrafa özel olduğu için taşınmaz. Onları da istersen <b>Ayarları seçerek kopyala</b> (Ctrl+Alt+C).",
            ("baslik", "Hazır ayarlar"),
            "Sık kullandığın görünümü <b>Hazır ayarlar</b> bölümünde <b>Kaydet</b> ile sakla. Resimlerine bakıp tek tıkla uygularsın, <b>Gücü</b> kaydırıcısı hafifletir.",
            ("karsi", ("Sıcak akşam", {"foto": "gol", "pozlama": 0.4, "sicaklik": 28, "golge": 20, "canlilik": 15, "rb_parlak_t": 42, "rb_parlak_d": 25}),
             ("Soğuk sabah", {"foto": "gol", "pozlama": 0.4, "sicaklik": -25, "kontrast": 8, "rb_golge_t": 215, "rb_golge_d": 25}), "Ayzıt'la gelen iki hazır ayar, aynı fotoğrafta."),
            ("baslik", "Hazır ayar sihir değildir"),
            "Her fotoğrafın ışığı ayrıdır. Hazır ayarı uyguladıktan sonra <b>pozlamayı ve sıcaklığı</b> yeniden ayarla. Kendi hazır ayarını kaydederken pozlamayı 0'da bırakman bu yüzden iyidir.",
            ("ipucu", "Toplu yapıştırmayı beğenmezsen Düzen menüsünden geri alınır, her fotoğraf önceki hâline döner.")), _kopyala, "gol"),
        Ders("kopyalar", "Kopyalar", 4, "Tek fotoğraf, birkaç yorum.", (
            "<b>Kopya</b> fotoğrafın ikinci bir ayar takımıdır. Dosya çoğalmaz, diskte yer kaplamaz. Renklisini ve siyah beyazını yan yana saklayabilirsin.",
            ("karsi", ("1. kopya", {"pozlama": 0.6, "canlilik": 20}), ("2. kopya", {"pozlama": 0.6, "doygunluk": -100, "kontrast": 30, "hsl_p5": -30}), "Aynı dosya, iki ayrı fotoğraf."),
            ("baslik", "Ne zaman işe yarar?"),
            "Müşteriye iki seçenek göstermek, aynı fotoğrafı hem kare hem hikâye oranında kırpmak, elindeki güzel hâli bozmadan başka bir şey denemek için.",
            ("baslik", "Nasıl yönetilir?"),
            "<b>Ctrl+Shift+N</b> şu anki hâlden yeni bir kopya açar. <b>Kopyalar</b> bölümünde resmine tıklayınca ona geçersin. Düzenle menüsünden adını değiştirir ya da silersin.",
            ("ipucu", "Geçmiş bir andan kopya da açabilirsin: önce Geçmiş'te o adıma dön, sonra yeni kopya de.")), _kopyalar, "gunbatimi"),
        Ders("disaaktar", "Dışa aktar", 6, "Nereye gidecekse ona göre kaydet.", (
            "Ayzıt'taki ayarlar ancak <b>Dışa aktar</b> (Ctrl+E) deyince yeni bir resme dönüşür. Asıl fotoğraf yerinde kalır, istediğin kadar farklı boyda çıkarabilirsin.",
            ("baslik", "Biçim"),
            "<b>JPEG</b> her yerde açılır, paylaşmak için bunu seç. <b>PNG</b> yazı ve çizimde keskin kalır, dosyası büyüktür. <b>WebP</b> internet sitesinde küçük durur. "
            "<b>TIFF</b> başka bir programda düzenlemeye devam edeceksen.",
            ("baslik", "Boyut ve kalite"),
            "Paylaşım için uzun kenar <b>2048 px</b>, kalite <b>85 ile 92</b> yeter. Baskı için orijinal boyutu bırak. Yükleme sınırı varsa en büyük dosya boyutunu yaz, Ayzıt kaliteyi ona göre ayarlar.",
            ("resimler", ("3:2 baskı", {"pozlama": 0.4}), ("4:5 akış", {"pozlama": 0.4, "kirp": {"kutu": [0.22, 0.0, 0.753, 1.0]}}),
             ("9:16 hikâye", {"pozlama": 0.4, "kirp": {"kutu": [0.3, 0.0, 0.675, 1.0]}}), "Aynı fotoğraftan üç dosya: gideceği yere göre kırp, sonra dışa aktar."),
            ("baslik", "Konum bilgisi"),
            "Telefon, fotoğrafın içine <b>nerede</b> çekildiğini yazar. Evinde çektiğin fotoğrafı paylaşırken Çekim bilgisi'nden <b>Konum hariç hepsi</b> ya da <b>Ekleme</b> seç.",
            ("baslik", "Çok fotoğraf"),
            "Şeritte birkaç fotoğraf seçiliyken pencere hepsini birden çıkarmayı önerir. Her seferinde aynı adımları yapıyorsan Dosya menüsündeki <b>Toplu iş</b>'e bak.",
            ("ipucu", "Paylaştığın dosyayı yeniden düzenleme. JPEG her kayıtta biraz bozulur. Ayzıt'taki asıla dön, oradan yeniden çıkar.")), _disaaktar, "gunbatimi"))),
)
