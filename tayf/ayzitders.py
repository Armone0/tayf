# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Ayzıt'ın dersleri: metinleri, örnek görüntülerinin ayarları ve uygulama adımları. Pencere ders.py'dedir.

Bir dersin parçaları:
  "yazı"                                  paragraf (<b> gibi basit etiketler olur)
  ("baslik", yazı)                        ara başlık
  ("ipucu", yazı)                         vurgulu kutu
  ("karsi", önce, sonra, alt yazı)        ortadaki çizgisi sürüklenen iki görüntü; önce ve sonra: ad, ayarlar
  ("dagilim", (ad, ayarlar)..., alt yazı) yan yana görüntüler, altlarında histogramları
  ("egri", (ad, noktalar)..., alt yazı)   yan yana ton eğrileri
Görüntüler örnek fotoğraftan Ayzıt'ın kendi hesabıyla çizilir: ayarın etkisi değişirse ders de değişir.
Uygulama adımları egitim.Egitim'in beklediği biçimdedir."""
from collections import namedtuple

Kurs = namedtuple("Kurs", "ad dersler")
Ders = namedtuple("Ders", "kod ad dakika ozet icerik adimlar")  # kod: bittiği ayarlara bununla yazılır, değiştirme

S_EGRI = [[0, 0], [0.25, 0.17], [0.75, 0.84], [1, 1]]
SOLUK = [[0, 0.12], [0.3, 0.3], [1, 0.94]]
ACIK = [[0, 0], [0.45, 0.62], [1, 1]]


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
        ("Önce bak", "Dağılım sola yığılmış: fotoğrafın çoğu karanlık. Sağ taraf boş, yani hiçbir yer gerçekten parlak değil.",
         lambda: [p.histogram, p.tuval], lambda: p._arac("el"), None),
        _ayar(p, "pozlama", "Sağa taşı", "<b>Pozlama</b>'yı en az +1 yap ve histograma bak: bütün dağ sağa kayar.", lambda v: v >= 1),
        ("Patlayanı göster", "<b>P</b> tuşuna bas. Bembeyaz olan yer kırmızı, simsiyah olan yer mavi boyanır. Bu boya dosyaya geçmez.",
         lambda: [p.tuval, p.histogram], None, p.e_patlama.isChecked),
        _ayar(p, "pozlama", "Bilerek boz", "Pozlamayı +2,5'in üstüne çıkar. Güneşin çevresi kırmızıya döner: orada ayrıntı kalmadı.", lambda v: v >= 2.5),
        _ayar(p, "pozlama", "Geri çek", "Kırmızı kaybolana kadar pozlamayı azalt, +1,5'in altına in.", lambda v: v <= 1.5),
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
        _ayar(p, "pozlama", "Konuyu aydınlat", "Ön plandaki tepelere bak, gökyüzüne değil. Tepeler seçilene kadar <b>Pozlama</b>'yı aç (+0,5 ile +1,2 arası).",
              lambda v: 0.5 <= v <= 1.2),
        _ayar(p, "kontrast", "Kontrast ekle", "<b>Kontrast</b>'ı +10 ile +35 arasına getir. Tepelerin kat kat ayrıldığını göreceksin.", lambda v: 10 <= v <= 35),
        _ayar(p, "kontrast", "Fazlasını gör", "Şimdi +80'e çık. Ön plan simsiyah lekeye döner: fazla kontrastın işareti budur.", lambda v: v >= 80),
        _ayar(p, "kontrast", "Yerine dön", "Kontrastı yeniden +35'in altına al.", lambda v: v <= 35),
        ("Karşılaştır", "<b>Y</b> ilk hâlini gösterir. Bas, bak, yeniden bas.", lambda: [p.tuval], None, p.e_once.isChecked)]


def _golge(p):
    return [
        _ayar(p, "pozlama", "Genel ışık", "<b>Pozlama</b>'yı +0,5 dolayına getir.", lambda v: v >= 0.4),
        _ayar(p, "parlak", "Gökyüzünü geri getir", "<b>Parlak alanlar</b>'ı -40 ya da daha aşağı çek. Güneşin çevresindeki renk geri gelir, tepeler değişmez.", lambda v: v <= -40),
        _ayar(p, "golge", "Tepeleri aç", "<b>Gölgeler</b>'i +30 ile +60 arasına getir.", lambda v: 30 <= v <= 60),
        _ayar(p, "kontrast", "Gücünü geri ver", "İkisi birlikte fotoğrafı biraz düzleştirir. <b>Kontrast</b>'a +10 ver.", lambda v: v >= 10)]


def _uclar(p):
    return [
        _ayar(p, "pozlama", "Genel ışık", "<b>Pozlama</b>'yı +0,5 dolayına getir.", lambda v: v >= 0.4),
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
            ("dagilim", ("Karanlık", {"pozlama": -0.6}), ("Dengeli", {"pozlama": 0.8, "golge": 25, "parlak": -25}), ("Çok açık", {"pozlama": 2.6}),
             "Aynı fotoğraf, üç pozlama. Tepelerin nereye yığıldığına bak."),
            ("baslik", "Nasıl okunur?"),
            "Tepeler <b>sola</b> yığılmışsa fotoğraf karanlıktır. <b>Sağa</b> yığılmışsa çok açıktır. Ortada dar bir tümsek varsa fotoğraf soluktur, siyahı ve beyazı eksiktir.",
            "Doğru bir şekil yoktur. Gece fotoğrafının solda, karlı bir tarlanın sağda yığılması beklenir. Histogram sana doğruyu değil, <b>neyin olduğunu</b> söyler.",
            ("baslik", "Kenara dayanan tepeye dikkat"),
            "Tepe sağ kenara dik bir duvar gibi yapışıyorsa o yerler bembeyaz olmuştur. Buna <b>patlama</b> denir. İçinde ayrıntı kalmayan yeri hiçbir ayar geri getiremez, "
            "en iyisi pozlamayı baştan ölçülü vermektir. RAW dosyada pay daha geniştir, JPEG'de dardır.",
            ("ipucu", "<b>P</b> tuşu patlayan yerleri fotoğrafın üstünde boyar: kırmızı bembeyaz, mavi simsiyah demektir. Güneşin ya da bir ampulün ortası kırmızı kalabilir, yüz ve bulut kalmamalı.")), _histogram),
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
            ("karsi", ("Çekildiği gibi", {}), ("Pozlama +0,8", {"pozlama": 0.8}), "Pozlama her yeri aynı oranda açar, gökyüzü de tepeler de değişir."),
            ("baslik", "Neye göre ayarlanır?"),
            "Fotoğrafın <b>konusuna</b> göre. Portrede yüze, manzarada ön plana bak. Konu iyi görünürken gökyüzü fazla açıldıysa pozlamayı geri çekme, sonraki derste gökyüzünü ayrıca toplayacaksın.",
            ("baslik", "Kontrast"),
            "<b>Kontrast</b> açık yerleri daha açık, koyu yerleri daha koyu yapar. Artırınca fotoğraf canlanır ve sertleşir, azaltınca yumuşar ve solar. Çoğu fotoğrafa <b>+10 ile +30</b> arası yeter.",
            ("karsi", ("Kontrast yok", {"pozlama": 0.8}), ("Kontrast +25", {"pozlama": 0.8, "kontrast": 25}), "Tepelerin birbirinden ayrılmasına bak."),
            ("ipucu", "Sıra önemli: önce pozlama, sonra kontrast. Karanlık bir fotoğrafa kontrast eklersen daha da kararır.")), _pozlama),
        Ders("golge", "Gölgeler ve parlak alanlar", 6, "Parlak gökyüzünü ve karanlık ön planı aynı karede kurtar.", (
            "Gözün parlak gökyüzünü de gölgedeki ağacı da aynı anda görür, fotoğraf makinesi görmez. Bu iki kaydırıcı arayı kapatır: her biri yalnız <b>kendi bölgesine</b> dokunur.",
            ("baslik", "Parlak alanlar"),
            "<b>Sola</b> çekince gökyüzü, bulut, beyaz gömlek gibi açık yerler koyulaşır ve içlerindeki renk ortaya çıkar. Karanlık yerler yerinde kalır.",
            ("karsi", ("Parlak alanlar 0", {"pozlama": 0.8}), ("Parlak alanlar -70", {"pozlama": 0.8, "parlak": -70}), "Güneşin çevresine bak, tepeler neredeyse aynı kalır."),
            ("baslik", "Gölgeler"),
            "<b>Sağa</b> çekince karanlıkta kalan ayrıntı açılır. Karanlık yerde her zaman biraz <b>gren</b> (pürüz) saklıdır, çok açınca o da görünür.",
            ("karsi", ("Gölgeler 0", {"pozlama": 0.8, "parlak": -70}), ("Gölgeler +50", {"pozlama": 0.8, "parlak": -70, "golge": 50}), "Bu kez ön plan açılır, gökyüzü yerinde durur."),
            ("baslik", "Birlikte kullanım"),
            "Manzarada en sık kullanılan ikili budur: parlak alanlar aşağı, gölgeler yukarı. İkisini de sonuna çekersen fotoğraf düz ve yapay görünür, çünkü ışığın geldiği yön kaybolur. "
            "Gölgeyi <b>+30 ile +50</b> arasında tut, ardından biraz kontrast ver.",
            ("ipucu", "Bembeyaz olmuş yere parlak alanlar ayrıntı getirmez, orayı yalnız griye çevirir. <b>P</b> ile önce patlamış mı diye bak.")), _golge),
        Ders("uclar", "Beyaz ve siyah noktası", 5, "Soluk fotoğrafa gücünü geri ver.", (
            "Bir fotoğrafta gerçekten beyaz ve gerçekten siyah birer küçük yer yoksa göz onu puslu görür. <b>Beyazlar</b> ve <b>Siyahlar</b> bu iki ucu yerine koyar.",
            ("karsi", ("Uçlar boş", {"pozlama": 0.5}), ("Beyazlar +45, Siyahlar -45", {"pozlama": 0.5, "beyaz": 45, "siyah": -45}), "Aynı ışık, ama sağdaki daha derin duruyor."),
            ("baslik", "Öbür kaydırıcılardan farkı"),
            "Parlak alanlar ve gölgeler geniş bölgeleri yönetir. Beyazlar ve siyahlar histogramın <b>iki ucunu</b> çeker. Kısacası önce bölgeleri dengele, uçları en son yerleştir.",
            ("baslik", "Nereye kadar?"),
            "<b>P</b> uyarısını aç. Beyazları kırmızı görünene kadar artır, sonra kırmızı kaybolana kadar geri gel. Siyahlarda en koyu birkaç noktanın mavi kalması zarar vermez, "
            "fotoğrafa taban olur.",
            ("dagilim", ("Önce", {"pozlama": 0.5}), ("Sonra", {"pozlama": 0.5, "beyaz": 45, "siyah": -45}), "Tepeler iki uca doğru açıldı."),
            ("ipucu", "Sisli sabah, dumanlı sahne gibi fotoğraflarda soluk durmak havanın kendisidir. Orada uçları zorlama.")), _uclar),
        Ders("egri", "Ton eğrisi", 7, "Işığı kaydırıcıların yetmediği yerde elinle çiz.", (
            "Ton eğrisinde yatay eksen fotoğrafın <b>şimdiki</b> parlaklığı, dikey eksen <b>olacağı</b> parlaklıktır. Solda koyular, sağda parlaklar durur. "
            "Düz köşegen çizgi hiçbir şeyi değiştirmez. Çizgiyi bir yerde yukarı çekersen o parlaklıktaki her yer açılır.",
            ("egri", ("Kontrast (S)", S_EGRI), ("Soluk film", SOLUK), ("Orta tonları aç", ACIK), "En çok işine yarayacak üç biçim."),
            ("baslik", "S eğrisi"),
            "Parlaklar biraz yukarı, koyular biraz aşağı: kontrast kaydırıcısının yaptığı işi yapar, ama nerede ve ne kadar olacağını sen seçersin.",
            ("karsi", ("Düz çizgi", {"pozlama": 0.8}), ("S eğrisi", {"pozlama": 0.8, "egri": S_EGRI}), "Küçük bir S bile belli olur."),
            ("baslik", "Soluk film"),
            "Sol uçtaki noktayı yukarı kaldırınca siyahlar griye döner. Eski baskı havası buradan gelir.",
            ("karsi", ("Düz çizgi", {"pozlama": 0.8}), ("Soluk film", {"pozlama": 0.8, "egri": SOLUK}), "En koyu yer artık siyah değil."),
            ("baslik", "Renk kanalları"),
            "Üstteki düğmelerden kırmızı, yeşil ya da mavi kanalı seçince eğri yalnız o rengi değiştirir. Maviyi koyularda kaldırıp parlaklarda indirmek gölgeyi soğutur, ışığı ısıtır.",
            ("ipucu", "Eğride hangi noktanın nereye denk geldiğini kestiremiyorsan Araçlar menüsünden Fotoğrafın üstünde sürükle, sonra <b>Ton eğrisini değiştir</b>'i seç. "
             "Fotoğrafta bir yere basıp yukarı ya da aşağı çek, eğri kendisi bükülür.")), _egri))),
)
