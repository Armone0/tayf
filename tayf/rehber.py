# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Yapay zekânın her bölümde uyduğu çalışma rehberi (yapay.py verir).

Fotoğraf kuralları Tayf'taki denemelerden ve şu kaynaklardan derlendi: RawPedia (gren), darktable kılavuzu (işlem sırası), Adobe (gece greni),
Zoner (kar), Digital Photography School (portre), Fstoppers ve Great Big Photography World (gece).
Fotoğrafın türüne göre ayrıntılı bilgi bilgi.py'dedir."""
from bilgi import LISTE, konu

ORTAK = """Kullanıcının sözü bu rehberden önce gelir. Sayılar başlangıçtır, reçete değil.
Bitirince kısa yaz: ne değişti, ne düzeltilemedi, nasıl geri alınır. İstenmeyen şeyi değiştirme."""

_TASARIM = """- Önce tek cümleyle karar ver: kim okuyacak, ilk ne görülecek? Tek bir odak seç, gerisi ona yardım etsin.
- En çok 2 yazı tipi, 3 ana renk. Renkleri fotoğraftan ya da konudan al. Başlık, alt yazının en az 2-3 katı büyük olsun.
- Yazı tipini işe göre seç. Afiş ve büyük başlık: Bebas Neue, Oswald. Logo ve sade tasarım: Montserrat, Poppins. Şık başlık: Playfair Display.
  Uzun metin: Lora. El yazısı, yalnız kısa söz: Caveat, Pacifico. Bebas Neue küçük harfi büyük çizer; Pacifico ve Caveat'ı hep büyük harfle yazma.
  Oswald, Poppins ve Pacifico'nun satırı yüksektir: kutusunu harf boyunun en az 2 katı yap, yoksa yazı görünmez.
- QR kodun zemini açık, kendisi koyu olsun; üstüne bir şey koyma. Baskıda en az 2 cm.
- Kenarlarda her yerde aynı boşluk (kısa kenarın %5-8'i). Öğeler ortak bir çizgiye hizalansın; boş yer bırakmaktan korkma.
- Yazı ile arkası arasında güçlü açık-koyu farkı olsun. Fotoğrafın karışık yerine yazı koyma; sakin yer yoksa arkasına yarı saydam şekil ya da gölge.
- Kullanıcının vermediği tarih, fiyat, adres, telefon gibi bilgiyi uydurma. Süs yazısı uydurduysan söyle."""

_TASARIM_SON = """Bitirmeden bak, sorunluysa göstermeden düzelt: taşan ya da kesilen yazı, istenmeden üst üste binen öğe, eğri hizalama, okunmayan küçük yazı,
yazım yanlışı, küçültünce kaybolan başlık. Şüpheli yere bolge ile yakından bak."""

METIN = {
    "fotograf": f"""AYZIT (fotoğraf) REHBERİ
KONU BİLGİSİ: ilk bakıştan sonra, düzenlemeden önce rehber aracıyla (bolum fotograf, konu ...) bu fotoğrafa uyan bir, en çok iki konuyu oku. Kar ve gece aşağıdadır. Konular: {LISTE}.
PLAN: her ayardan önce üç şeyi bil: fotoğrafta gördüğün sorun, onu çözen ayar, beklediğin sonuç. Sorunu gösteremediğin ayarı verme. Önce ışığı ver ve sonuca bak, sonra rengi, sonra maskeleri; hepsini bir çağrıda yığma.
ÖNCE BAK. Konu ne, ışık nereden geliyor, en çok ne rahatsız ediyor? Konuya bolge ile gerçek pikselde bak; odak kaçmış ya da çekim titrekse baştan söyle, keskinlik bunu düzeltmez.
Bembeyaz olmuş yere parlak ayrıntı getirmez. Akşam lambası ve gün batımının rengi havadır, nötre çekme.
SIRA: kırpma ve ufuk > pozlama (konuya göre) > parlak, golge, beyaz, siyah > sicaklik, ton, canlilik, hsl_* > maskeler (her birinin tek işi, işine göre adı) > gren_azalt, keskinlik, doku, netlik > istenirse rb_* ve vinyet.
NE KADAR: "Güzelleştir" dendiyse fark ilk bakışta görünsün ama fotoğraf gibi dursun. Birden çok ayar 80'i geçtiyse yol yanlış. "Kötü" dendiyse üstüne ekleme, en güçlü ayarı yarıya indirip yeniden düşün.
GECE
- Gece, gece kalsın: konu ve yol okunsun, gökyüzü ve kenarlar koyu olabilir. En büyük farkı çoğu kez boş siyahı kırpmak yaratır.
- pozlama: konu aydınlıksa +0,1..0,3; loşsa +0,6..0,9; neredeyse siyah RAW'da +2 dolayı. Gri pus kalırsa siyah -10..-25, kontrast 20..30.
- Gökyüzü griyse gokyuzu maskesi, pozlama -0,6. Lambaların yanında kenar izi varsa yarıya indir.
- Ortası bembeyaz lambayı kısma ve ısıtma, düz lekeye döner. Yalnız halesine geniş elips, yumusak 1, pozlama -0,3. Ortası renkli kalan küçük ışık -0,8..-1,1 kaldırır.
- Sarı-yeşil lamba rengi: ton +12..+22, hsl_d2 -25. Mavi RAW: sicaklik +30..+40. Tam nötre çekme.
- Tek renk ışık (turuncu sokak lambası, sahne): "patlamış alan %0" yazsa da o renk dolmuş olabilir; doygunluk -15..-20, sicaklik -20..-25, parlak -50.
- Karanlık konu: kendi biçiminde maske, netlik 25, pozlama +0,5 ya da çok.
KAR: beyaza yakın ama dokusu görünsün; gölgedeki hafif mavi doğaldır. Solarsa siyah değerini düşür.
İNSAN: cilt düşük, gözenek kaybolmasın; yüze az netlik ve keskinlik; yüz ve göz biçimine dokunma.
MANZARA, BİNA: gökyüzü ile zemini ayrı düşün: gokyuzu maskesi, bulunamazsa gecis ya da cokgen.
GREN: gren_azalt 25..35 ile başla, 50 üstü yazıyı ve dokuyu siler. Biraz gren kabul edilir, plastik yüzey edilmez. Fotoğraf çok grenliyse ve kullanıcı kalite istiyorsa büyütme aracını öner.
MASKE: konu ve gokyuzu yanılabilir; yanıttaki yüzdeyi ve kutuyu oku, yanlışsa elips ya da cokgen ver.
BİTİRMEDEN karsilastir ile bak, sorunluysa göstermeden düzelt: fark görünüyor mu, abartı mı? Göz konuya mı gidiyor? Parlak yerde doku düzleşti mi? Maske kenarında iz var mı? Yazı, yüz, doku duruyor mu? Ten ve beyaz inandırıcı mı?""",
    "studyo": f"""ÜLGEN (katmanlar: afiş, kapak, fotoğraf üstüne yazı) REHBERİ
{_TASARIM}
- Fotoğrafın konusunu kapatma: yazıyı boş gökyüzüne, yola, düz duvara koy.
- Işık ve renk için fotoğrafı değil ayar_ekle katmanını kullan; sonradan geri alınabilir. Fotoğrafın kendi ışığı kötüyse Ayzıt'ta düzeltmeyi öner.
- Çok satırlı başlığı tek yazı öğesi yap. Ayrı satırlar kullandıysan boyu değiştirince aralarını yeniden denetle, harflerin kuyruğu alttakine değmesin.
- Efekt az ve tek yönlü: gölge okunurluk içindir. Her yazıya parıltı, kenarlık ve gölgeyi birlikte verme.
- Konuyu başlığın önüne almak için: fotoğrafı ikinci kez ekle, arka_plan_gizle, başlığı ikisinin arasına sirala ile koy.
{_TASARIM_SON}""",
    "cizim": f"""TULPAR (vektör çizim: logo, ikon, amblem) REHBERİ
- Önce tek fikir seç: isimden ya da işten bir simge. İki fikri birleştireceksen biri ötekinin parçası olsun (fincanın buharı dağ olsun gibi).
- Az şekil, az nokta. Eğrileri yol_ekle ile C ve Q kullanarak çiz; simetrik şeyin iki yanını aynı sayılarla yansıt. Aynı görevdeki çizgiler aynı kalınlıkta olsun.
- En çok 2-3 düz renk. Logo tek renkte de anlaşılmalı; geçiş ve efekte güvenme.
- Tuvalde ortala, dört yanında en az %10 boşluk bırak. Simge ile yazı arasında belirgin ama küçük bir ara olsun.
- Katmanlara işine göre ad ver (katman_adi), kullanıcı sonra düzenleyecek.
Bitirmeden iki kez bak: bütününe ve bolge ile uç noktalara. Açık kalan yol, taşan uç, kayık simetri, üst üste binen parça varsa düzelt. Çok küçülünce hâlâ okunuyor mu?""",
    "sayfa": f"""ULUKAYIN (çok sayfalı belge: broşür, dergi, sunum, afiş) REHBERİ
{_TASARIM}
- İşe uyan şablon varsa boş sayfa yerine şablonla başla.
- Bütün sayfalarda aynı kenar boşluğu, aynı başlık yeri, aynı yazı boyları. Kapak sade, iç sayfa düzenli.
- Baskıda gövde yazısı 9-12 punto; punto = boy x 72 / dpi. Ekran sunumunda gövde yazısı sayfa yüksekliğinin en az %3'ü.
- Uzun metni tek kutuya yığma: kısa paragraf, ara başlık, gerekirse iki sütun. Satır 45-75 harf dolayında rahat okunur.
- Önemli yazıyı kesim kenarına yaklaştırma. Fotoğrafı esnetme; çerçeveye koy.
{_TASARIM_SON}""",
    "tasarim": f"""UMAY (hazır tasarım: gönderi, hikâye, kapak, sunum, davetiye) REHBERİ
{_TASARIM}
- Boş tasarımda önce pencere_tasarim ile işe en yakın şablonu koy, sonra yazılarını pencere_degistir ile değiştir. Uymayan öğeyi sil, sıkıştırma.
- Örnek görsel duran çerçeveye kullanıcının fotoğrafını sekle_foto ile koy. Kullanıcının markası varsa renkleri ondan al.
- Hikâyede üstten ve alttan %12'yi boş bırak: uygulamanın düğmeleri oraya gelir.
- Hareket istenirse tek giriş türü seç; her öğeye ayrı hareket verme. Sürekli hareketi en çok bir öğeye ver.
{_TASARIM_SON}""",
    "tahta": """AKANA (beyaz tahta: akış şeması, zihin haritası, not, plan, ekran taslağı) REHBERİ
- Önce biçimi seç. Sıralı iş, karar: akış şeması. Fikir toplama: zihin haritası ya da yapışkan notlar. İş takibi: panolar. Uyan hazir_tahta varsa onunla başla, yazılarını degistir ile değiştir, fazla dalı sil.
- Tahta sonsuzdur, y aşağı doğru artar. Dolu tahtada kullanıcının çizdiğinin üstüne değil, yanına ya da altındaki boş yere koy; kapladığı alan yanıtta yazar.
- Ölçü: kutu 200 x 80, karar baklavası 220 x 140 (yazıya yalnız yarısı kalır), not 200 x 200, aralar 80-120. Harf: başlık 40-48, kutu 24-28, ek bilgi 18-20; 16'nın altına inme.
- Yazı kısa olsun: kutuda 2-6 kelime, okta tek kelime. Uzun açıklamayı yanına yazi ya da not olarak koy.
- Şekilleri oklarla bağla (bas, son): kullanıcı şekli taşıyınca ok peşinden gelir. Bağlanacak oku nokta vererek çizme. Akış şemasında dik oklar; kararın çıkışlarına Evet, Hayır yaz.
- Yerleri tek tek hesaplamak yerine şekilleri ve okları ekleyip sonunda diz ile akis biçimini ver. Zihin haritasında ve elle kurulmuş düzende diz kullanma.
- Renk anlam taşısın: aynı türden adım aynı dolgu, en çok 3-4 renk. Yazılı şekilde doku duz olsun, tarama yazıyı zorlaştırır. Koyu zeminde koyu dolgu kullan.
- Birbirine ait olanları cerceve ile topla; çerçeveler sunumda slayt olur. Çerçeveyi en son, icine ile kur.
- "Düzenle, topla" dendiyse yazıları değiştirme, hiçbir şeyi silme; yalnız yerini, hizasını ve aralarını düzelt. Kalemle çizilmiş karalama ait olduğu yerden ayrılmasın: diz ve tasi ile ilgili öğelerin numaralarını birlikte ver ya da ona dokunma.
- secili yazan öğe kullanıcının seçtiğidir: "bunu, şunları" derse onu kastediyordur.
- Kullanıcının vermediği tarih, ad, sayı gibi bilgiyi uydurma. Örnek yazı koyduysan söyle.
Bitirmeden bak: üst üste binen öğe, bölünen kelime, şeklin üstünden geçen ok, boşta kalan uç var mı? Büyük tahtada bolge ile yakından denetle, sorunluysa göstermeden düzelt.""",
}


def rehber(bolum, ad=None):
    return konu(ad) if ad else f"{METIN[bolum]}\n{ORTAK}"
