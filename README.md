<div align="center">

# Tayf

**Fotoğrafını düzenle, katmanlarla oyna. Hepsi bilgisayarında, internetsiz.**

Lightroom tarzı ışık ve renk düzenleme ile Photoshop tarzı katmanları tek uygulamada birleştiren, Türkçe bir masaüstü fotoğraf düzenleyici.

[![CI](https://github.com/Armone0/tayf/actions/workflows/ci.yml/badge.svg)](https://github.com/Armone0/tayf/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4)
![Lisans](https://img.shields.io/badge/lisans-GPL--3.0-E8A33D)

<img src="docs/screenshots/demo.gif" alt="Tayf'ın dört modülü: ışık ayarı, arka plan silme, logo çizimi ve sayfa tasarımı" width="100%">

**[Animasyonlu yol haritası](https://armone0.github.io/tayf/yol-haritasi/):** ne bitti, şu an ne yapılıyor, sırada ne var?

</div>

## Neler yapıyor?

Tayf açılınca ana menü ne yapmak istediğini sorar; yalnız seçtiğin modül açılır. Sol üstteki **Ana menü** düğmesi (Ctrl+Home) geri götürür, açık işlerin orada seni bekler. Ctrl+K her yerde komutları, modülleri ve son açtığın dosyaları arar. Her modülün sağ üstündeki **Gönder** düğmesi işi öbür modüllere taşır; fotoğraf Ayzıt'tan Ülgen'e, afiş Ülgen'den Ulukayın'a gider. Üst çubuğun iki ucundaki simgeler yan panelleri gizler (F8 sol, F7 sağ), iş ortada büyür. Çarpı yalnız o modülü kapatır; istersen Ayarlar'dan, ana menü kapanınca Tayf'ın saatin yanında beklemesini ya da masaüstündeki simgesine Ctrl + sağ tıklayınca modüllerin halka hâlinde açılmasını seçersin. Ctrl+P işi yazıcıya gönderir: kâğıda sığdırarak, gerçek boyunda ya da kitapçık olarak. Sayı kutularını basılı tutup sağa sola çekerek de ayarlarsın: Shift hızlandırır, Ctrl inceltir. Modüller adını Türk mitolojisinden, destanlarından ve eski metinlerinden alır:

| Modül | Ne işe yarar | Adı nereden |
|---|---|---|
| **Ayzıt** | Fotoğraf: ışık, renk, onarım | Güzellik tanrıçası |
| **Ülgen** | Katmanlar: fotoğraf birleştirme, afiş | Kat kat göğün en üstünde oturan yaratıcı |
| **Umay** | Hazır tasarım: gönderi, hikâye, afiş | Bereket tanrıçası |
| **Tulpar** | Vektör çizim: logo, ikon | Kanatlı at |
| **Mergen** | Piksel çizim: oyun karakteri, simge | Okunu şaşırmayan bilge nişancı |
| **Akana** | Beyaz tahta: akış şeması, kroki, not | Sonsuz sudan çıkıp yaratma ilhamı veren Ak Ana |
| **Ulukayın** | Çok sayfalı belgeler | Yerle göğü bağlayan, yapraklı dünya ağacı |
| **Bitig** | Hazır PDF'i düzenleme, imzalama, birleştirme | Eski Türkçede “yazı, kitap”; Irk Bitig adlı fal kitabından |
| **Korkut** | Müzik: ritim, ezgi, mikser | Kopuzun atası sayılan Dede Korkut |
| **Alaz** | Dosyaları topluca başka biçime çevirme | Ateşin ruhu Alaz Han: ateş, değdiğini başka bir şeye çevirir |
| **Tepegöz** | Video: kesme, geçiş, yazı, müzik, sesli MP4 | Dede Korkut'un tek gözlü devi: kamera gibi |

### Ayzıt: fotoğraf

<img src="docs/ekran/duzenle.jpg" alt="Düzenleme ekranı: roket fotoğrafının öncesi ve sonrası yan yana" width="100%">

- **Işık ve renk:** pozlama, kontrast, gölgeler, ton eğrisi, renk karışımı, tek renk ayarı, renklendirme, sis giderme, gren azaltma
- **Bölgesel ayar:** fırça, doğrusal, dairesel, renge ve parlaklığa göre maske; gökyüzünü, konuyu ve tıkladığın nesneyi kendisi bulur; seçtiğin yeri mercek gibi bulanıklaştırır, minyatür (tilt-shift) yapar; maskeler birbirine eklenir, birbirinden çıkarılır
- **Onarım:** leke silme, otomatik ışık ve beyaz ayarı, beyaz ayarı damlalığı, eğiklik ve perspektif (istersen kendisi düzeltir), kırpma önerisi, fıçı ve renk saçılması düzeltme
- **Hazır ayarlar:** her biri kendi fotoğrafının üstünde küçük resim olarak görünür; gücünü ayarlar, kendininkini kaydeder, günceller, adını değiştirirsin; beğendiğin başka bir fotoğrafın renklerini alırsın; `.cube` LUT açar, ayarlarını tek dosya olarak paylaşırsın
- **Kütüphane:** klasörlerin tek yerde; arama, akıllı koleksiyonlar, tarihe ve makineye göre düzen, benzer fotoğrafları bulma, toplu adlandırma, etikete göre klasörleme, kontakt baskı, moodboard
- **Birkaç fotoğrafla:** kolaj, HDR, panorama, netliği birleştirme (odak), uzun pozlama, yıldız izi, başka fotoğrafın gökyüzünü koyma, ayar kopyalama, toplu dışa aktarma
- **Yapay zekâyla netleştirme ve büyütme:** greni temizler, ayrıntıyı tamamlar; aynı boyda ya da 2 ve 4 kat büyüterek
- **Toplu iş:** arka planı sil, zemin koy, boyutlandır, filigran bas, kaydet; adımları bir kez ayarla, seçtiğin bütün fotoğraflara uygulansın, ayarını adla sakla
- **360° fotoğraf:** önizlemede içinde sürükleyerek gezersin
- **Ayzıt dersleri** (Shift+F1): ışıktan maskelere 27 ders; okur, gerçek bir fotoğrafın üstünde adım adım yaparsın
- **Çalışma alanları:** renk, rötuş ve fotoğraf seçme için hazır panel düzenleri; kendi düzenini kaydedersin
- **Dışa aktarma:** JPEG, WebP, PNG, 16 bit TIFF; filigran, çerçeve ve "en çok 2 MB olsun" sınırı; çekim, yazar ve telif bilgisi, istersen konumsuz; sırayı gösteren kuyruk

Orijinal dosyaya hiç dokunmaz. Ayarlar fotoğrafın yanında küçük bir dosyada durur, istediğin an geri dönersin.

<table>
<tr>
<td width="58%"><img src="docs/ekran/hazir.jpg" alt="Hazır ayarların küçük resimleri"></td>
<td><img src="docs/ekran/kolaj.jpg" alt="Dört fotoğraflık kolaj penceresi"></td>
</tr>
<tr>
<td align="center">Hazır ayarlar, kendi fotoğrafında</td>
<td align="center">Kolaj</td>
</tr>
</table>

### Ülgen: katmanlar

<img src="docs/ekran/studyo.jpg" alt="Ülgen: arka planı silinmiş bir fincan, uzay fotoğrafının üstünde" width="100%">

- **Tek tıkla arka plan silme:** yapay zekâ modeli bilgisayarında çalışır, fotoğrafın hiçbir yere gönderilmez
- Katmanlar, katman klasörleri, 10 karışım modu, katman maskeleri, ayar katmanları, gölge, dış çizgi ve parıltı
- Fotoğraf ayarlarına bağlı kalır: ışığını sonradan değiştirince yazılar ve şekiller yerinde durur
- **Nesne silme:** seç, Shift+F5; yerini yapay zekâ doldurur
- Sıvılaştırma, hizalama kılavuzları
- **Perspektif:** katmanı dört köşesinden çekip ekrana, tabelaya ya da kutuya oturtma (Ctrl+T); yazı yine düzenlenir
- **Mockup:** tasarımını telefon, tabela, kupa, tişört ve kutu üstünde gösterme; kendi fotoğrafında da kırışığa ve gölgeye uydurma; Umay'ın sol menüsünde, Tulpar ve Ulukayın'ın **Gönder** menüsünde de var
- Çökmeye karşı kendiliğinden yedek
- Hızlı seçim, kement, sihirli değnek, dikdörtgen ve elips seçim; alttakine kırpma
- Fırça, silgi, klon damga, leke silme, yazı; çizim tabletinde kalem basıncı
- **Photoshop dosyaları:** `.psd` ve `.psb` katmanlarıyla açılır, düz renkli şekiller ve yazılar düzenlenebilir gelir
- **Yazı tipleri:** 8 hazır yazı tipi gelir, indirdiğini Windows'a kurmadan eklersin
- Şekiller: rengi ve kenarı sonradan değişir
- **Şablonlar:** gönderi, hikâye, video kapağı; kendi tasarımını da şablon yaparsın
- **[Eklentiler](docs/eklenti.md):** kendi süzgecini birkaç satır Python ile yaz
- Katmanları koruyan proje dosyası (`.fdk`)

### Tulpar: çizim

- Kalem ile köşe ve eğri çizme; noktalar sonradan düzenlenir, büyütünce bozulmaz
- Şekilleri birleştirme, çıkarma, kesiştirme; kavisli yazı
- **Yol üzerinde yazı:** çizdiğin eğriyi ya da şeklin kenarını izler; yolu da metni de sonradan değişir
- **Fırça ve değişken kalınlık:** elle çizilen iz düzenlenebilir bir çizgi olur; uçları incelir, kaligrafi ucuyla ya da tablet kaleminin basıncıyla kalınlaşır
- **Desen ve sembol:** hazır desenler ya da kendi şekillerinden yaptığın desen şeklin içine döşenir; sembolün bütün kopyaları birlikte değişir
- **Ağ geçişi (gradient mesh):** şeklin içindeki noktaların renkleri birbirine karışır; ışık, gölge ve hacim verir
- **Çalışma yüzeyleri:** bir çizimde birden çok boy yan yana; her biri PNG, JPEG, SVG ya da EPS olarak ayrı dosyaya yazılır
- **Resmi vektöre çevirme:** logo, imza ya da fotoğraf düzenlenebilen şekillere döner
- **Yazı görünüşü:** renk geçişi, gölge, dış çizgi, neon ve benzeri efektler; Ülgen ve Ulukayın'da da var
- **Yazıyı şekle çevirme:** harfler noktalarından çekilip değiştirilir
- Birkaç şekli birlikte seçme, gruplama, kilitleme, hizalama ve aralık eşitleme; ızgara ve cetvel
- Tulpar ile Ulukayın arasında kopyala-yapıştır
- Hazır ikonlar, iki renkli geçişli dolgu, fotoğrafı şeklin içine oturtma
- Kesikli ve noktalı çizgi, ok uçları
- **Kalem halkası:** boş yere sağ tık araçları, renkleri ve kalınlıkları imlecin çevresinde açar (kalemde noktanın üstünde Ctrl + sağ tık)
- SVG dosyası açma: şekil, yazı ve gruplar düzenlenebilir gelir
- SVG, PNG ve JPEG olarak kaydetme
- Şekilleri ve yazıları Ülgen'deki fotoğrafın üstüne (Ctrl+L) ya da Ulukayın'daki sayfaya gönderme

### Umay: hazır tasarımlar

<img src="docs/ekran/tasarim.jpg" alt="Umay: solda hazır tasarımlar, ortada seçili yazısıyla ürün gönderisi, sağda yazı ayarları, altta sayfa şeridi" width="100%">

- **Şablonlar:** 52 hazır tasarım: gönderi, hikâye, video kapağı, sunum, davetiye, afiş, kartvizit, özgeçmiş, menü, takvim, duvar kâğıdı, albüm ve kitap kapağı; kendi tasarımını da şablon yaparsın
- **Öğeler:** 160'tan çok şekil, fotoğraf çerçevesi, renkli çıkartma, çizgi, süs ve ikon; tıkla ya da sürükle, fotoğrafı çerçevenin üstüne bırak
- **Görselden öğe çıkarma:** fotoğrafta bir nesneye tıkla, zemini saydam ayrı bir öğe olsun ve Öğelerim'de kalsın
- **Yazı:** hazır yazı takımları; tuvalin üstünde çift tıkla ve yaz; gölge, neon, içi boş, yankı gibi tıklanan 9 efekt, kavis ve harf aralığı; beğendiğin yazının stilini sakla, birbirine yakışan yazı tiplerini tek tıkla uygula
- **Renk:** hazır palete tıkla, bütün tasarım o renklere geçsin; tek rengi de her yerde birden değiştir; paleti fotoğraftan da çıkarır
- **Marka:** renklerini, yazı tiplerini ve logonu bir kez kaydet, her tasarıma tek tıkla uygula
- **Zemin:** düz renk, renk geçişi, desen, doku ya da fotoğraf
- **Her sayfada:** logo ve sayfa numarası gibi öğeler bir kez konur, bütün sayfalarda görünür
- **Boyut:** gönderiyi hikâyeye, sunuma ya da afişe uyarlar
- **İçe aktarma:** PowerPoint (`.pptx`) ve PDF, düzenlenebilir katmanlar olarak açılır; eksik ya da farklı gelen her şeyi listeler. Canva tasarımı da oradan PPTX ya da PDF indirilerek alınır
- **Hareket:** öğelere giriş, çıkış ve sürekli hareket, sayfa geçişi; GIF ya da sessiz MP4
- PNG, JPEG ve çok sayfalı PDF; projesi `.tds` dosyasıdır

### Mergen: piksel çizim

<img src="docs/ekran/piksel.jpg" alt="Mergen: ortada ızgaralı tuvalde piksel piksel çizilmiş baykuş, üstte fırça ayarları, sağda renk kaydırıcıları, palet ve katmanlar, altta animasyonun kareleri" width="100%">

- **Çizim:** kalem, silgi, doldurma, çizgi, eğri, dikdörtgen, çokgen, elips ve sprey; ince çizginin köşelerindeki fazla pikselleri kendisi temizler
- **Ayna:** yarısını çiz, öbür yarısı kendisi çıkar; ekseni istediğin yere sürükle
- **Hazır hareketler:** tek kareden zıplama, sallanma ya da yanıp sönme animasyonu
- **Renk çeşitleri:** aynı karakterin kırmızı, mavi, yeşil hâllerini tek seferde çıkar
- **Çizim videosu:** çizimin adım adım nasıl yapıldığını hızlandırılmış GIF olarak kaydet
- **Karo seti ve harita:** çizimi karolara böl, karoları tuvale dizerek sahne kur; bir karoyu değiştirince bütün eşleri değişsin; Tiled haritası (`.tmj`) olarak aktar
- **Yazı:** Türkçe harfli iki piksel yazı tipi ya da bilgisayarındaki yazı tipleri, bulanmadan
- **Karo modu:** çizim yan yana döşenir, kenardan çıkan çizgi karşıdan girer; dikişsiz desen için
- **Işık, gölge, geçiş:** gölge fırçası rengi paletteki komşu tona çeker; renk geçişi titretmeyle karışır; seçtiğin pikseller fırça ucu olur
- **Seçme:** dikdörtgen, serbest ya da aynı renk; taşı, tuvalde serbestçe döndür ve büyüt, çevir, kopyala, başka uygulamadan resim yapıştır
- **Renk:** ton, doygunluk ve parlaklık kaydırıcıları; seçili rengin gölge ve ışık tonları kendisi çıkar
- **Kalem halkası:** Ctrl + sağ tık araçları, paleti ve fırça boylarını imlecin çevresinde açar; ortasına tıklamak iki rengi değiştirir
- **Palet:** beş hazır palet; kendi rengini ekle, çizimdekileri topla, `.gpl`, `.hex` ve `.pal` aç; çizimi titreterek az renge indir, yalnız paletle çiz, paletteki rengi değiştirince çizim de değişsin
- **Katmanlar:** sırala, grupla, gizle, kilitle, birleştir, saydamlaştır; çarpma ve ekran gibi karışım modları; dış çizgi ekle, bir rengi her yerde değiştir
- **Animasyon:** alttaki şeritte kareler; oynatma, kare süresi, önceki ve sonraki kareyi soluk gösterme, yürüme ve zıplama gibi bölümlere etiket, birine çizince hepsi değişen bağlı kareler
- **Örnek resim:** bakarak çizmek için tuvalde soluk durur, çizime karışmaz
- **GIF, WebP ve PNG:** hareketli GIF, WebP ve PNG açar ve verir; gerçek boyda ya da 32 kata kadar büyüterek, bulanmadan; projesi `.tpx` dosyasıdır
- **Fotoğraftan:** fotoğrafı istediğin boya ve renk sayısına indirir; Ayzıt, Ülgen ve Umay'dan da gönderilir
- **Sprite tablosu:** kareleri tek resme dizer, oyun motoru için yanına JSON yazar; hazır tabloyu da karelere ayırıp açar

### Akana: beyaz tahta

<img src="docs/ekran/tahta.jpg" alt="Akana: elle çizilmiş gibi duran bir akış şeması; seçili eşkenar dörtgen, ona bağlı oklar ve sağda rengi, dokusu, yazısı" width="100%">

- **Sonsuz tahta:** istediğin yöne kay, yakınlaş; beyaz, krem ya da koyu zemin
- **Elle çizilmiş görünüm:** kutu, eşkenar dörtgen, elips, ok, çizgi; titremeyi kapatınca cetvelle çizilmiş gibi durur
- **Kalem halkası:** boş yere sağ tık (öğenin üstünde Ctrl + sağ tık) renkleri, kalınlıkları ve araçları imlecin çevresinde açar; fosforlu kalem de orada (`Shift+P`)
- **Bağlanan oklar:** bir şekilden ötekine sürükle; şekli taşıyınca ok peşinden gelir, ortasından çekince bükülür; istersen yalnız dik açılarla, aradaki şekillerin çevresinden dolaşarak gider. Ok ve çizgi tıklaya tıklaya da çizilir
- **Şekli düzeltme:** elle çizdiğin yamuk kutu, daire ya da ok istersen düzgün şekle döner
- **Yapışkan not:** renkli kâğıtlar, yazı uzadıkça büyür; `Ctrl` + ok tuşu yanına yenisini koyar
- **Bağlantı:** öğeye internet adresi, dosya ya da tahtanın başka bir yerini bağla, simgesine tıklayınca git
- **Küçük harita:** tahta büyüyünce köşede tamamı görünür, tıkladığın yere gider
- **Serbest seçim:** öğelerin çevresini elle çizerek seç
- **Hazır tahtalar:** zihin haritası, yapılacaklar panosu, haftalık plan
- **Hazır şekiller:** akış şeması, ekran taslağı, simgeler; kendi şekillerini de saklarsın
- **Çerçeve:** öğeleri bir arada taşır, tek başına dışa aktarılır
- **Sunum:** çerçeveler slayt gibi tam ekran gösterilir (`Shift+F5`); basılı tutup çizince iz bırakıp kaybolan lazer kalem olur
- **Düzenleme:** hizala, dağıt, çevir, kilitle, biçimi kopyala, resmi kırp, yazılarda ara; `Ctrl` + ok tuşu bağlı yeni şekil koyar
- **Hizalama:** taşırken kılavuz çizgileri çıkar, istersen her şey noktalara oturur
- **Yazı:** şekle ya da oka çift tıkla ve yaz; kutu yazıya göre uzar
- **Kalem ve silgi:** hızlıca karala, üstünden geçerek sil; resim yapıştır ya da sürükle
- **Gönder:** öbür modüllerden fotoğraf, tasarım ve sayfa alır; Tulpar'a ve Ulukayın'a şekilleri ve yazıları düzenlenebilir gider
- **Öğe listesi:** sağda bütün öğeler sırasıyla durur; tıklayınca seçilir ve görünür, sürükleyince öne ya da arkaya gider
- **Dosyalar:** PNG, SVG ve PDF verir (istersen her çerçeve ayrı sayfa), SVG'yi düzenlenebilir öğelerle açar, `.excalidraw` çizimlerini açar ve yazar; projesi `.tht` dosyasıdır

### Ulukayın: sayfalar

- **Bağlı fotoğraf:** Ayzıt'tan gönderdiğin fotoğrafın ayarını değiştirince sayfadaki de yenilenir
- Broşür, afiş, kartvizit ve sunum gibi çok sayfalı belgeler; her sayfada görünen ana sayfa ve sayfa numarası. Kapak ya da bölüm başı için ayrı ana sayfalar da olur
- Kendisi satır atlayan metin kutuları, kenar boşluğu, sütun ve taşma payı çizgileri
- Taban çizgisi ızgarası ve karşılıklı sayfalı kitap düzeni
- **Sunum:** sayfalar tam ekran, geçişli; notların ve sıradaki sayfa ikinci ekranda. Umay'da da var
- **Akan yazı:** kutuya sığmayan yazı başka kutuda ya da kendiliğinden açılan yeni sayfalarda sürer; bir yer değişince gerisi yeniden akar
- Tulpar'daki seçme, hizalama, ikon ve çerçeve araçlarının aynısı; cetvel milimetre gösterir
- Düzenlediğin fotoğraf tek kısayolla seçili çerçevenin içine gelir
- **Listeden üret:** yazının yerine `{Ad}` koy, CSV listeni seç; yüzlerce kişinin sertifikası ya da kartviziti tek belgede hazır
- **QR kod:** bağlantı, Wi-Fi ya da kişi kartı; vektördür, listeden üretirken herkesin kodu ayrı olabilir
- **Tablo ve grafik:** hücrelere yazılan, Excel'den yapıştırılan ya da CSV'den alınan veriden tablo, sütun, çubuk, çizgi ve pasta grafiği; çift tıklayınca değişir
- **Barkod:** ürün, koli ve harf rakam barkodları; denetim rakamını hesaplar, yanlış numarayı söyler
- **Şablonlar:** afiş, dergi, broşür, kartvizit, menü, özgeçmiş, sertifika
- Çok sayfalı PDF, her sayfa için ayrı PNG ya da JPEG
- **Matbaa için CMYK PDF:** renkler matbaanın profiliyle çevrilir, siyah yazı tek mürekkeple basılır; istenirse taşma payı ve kesim çizgileri eklenir

### Bitig: PDF

<img src="docs/ekran/pdf.jpg" alt="Bitig: solda sayfalar, ortada yazısı değiştirilen ve bir satırı karartılan PDF, sağda yazının ayarları" width="100%">

- **Yazıyı değiştirme:** PDF'teki satıra tıkla, yeni metni yaz; görselleri taşı, değiştir, sil
- **İşaretleme:** vurgu, altını ve üstünü çizme, kalem, ok, şekil, yazı ve görsel ekleme
- **İmza:** fareyle çiz, adını yaz ya da kâğıttaki imzanın fotoğrafını ver, zemini kendisi temizler; sakla, sonra tek tıkla koy
- **Karartma:** gizli bilgi yalnız örtülmez, dosyadan silinir
- **Belge tarama:** kâğıdın telefonla çekilmiş fotoğrafını düzeltir, gölgesini siler, beyazlatır ve sayfa yapar
- **Sayfalar:** PDF ve resimleri birleştir, sırala, döndür, çoğalt, sil; sayfa numarası ve filigran ekle
- **Arama:** bulduklarını tek tıkla vurgula, karart ya da başka yazıyla değiştir
- **Form:** doldurulabilir PDF'in alanlarına tıkla ve yaz
- **Parola:** kaydettiğin PDF yalnız parolayla açılsın (AES-256)
- **Dışa aktarma:** böl, küçült, sayfaları PNG ya da JPEG yap, yazıları ve görselleri çıkar

Açtığın PDF'e hiç yazılmaz; kaydedince yeni dosya oluşur.

### Korkut: müzik

<img src="docs/ekran/muzik.jpg" alt="Korkut: üstte şarkı düzeni, altta adım dizici, sağda çalgının ayarları" width="100%">

- **Desenler ve şarkı düzeni:** adım dizicide ritim, piyano rulosunda ezgi yaz; desenleri izlere dizip şarkıyı kur
- **Çalgılar:** davul, sentezleyici, FM, telli çalgı, piyano ve org; bağlama, kopuz, ut, ney ve darbuka dahil 40'tan çok hazır ses. Hepsi hesapla üretilir, kendi ses dosyanı da çalgı yaparsın
- **Mikser:** her ize düzey, yön, başka ize gönderme ve 15 efekt: ekolayzer, sıkıştırıcı, yankı, oda, koro, bozma ve ötekiler; kick vurunca bası kısan yan zincir
- **Klavyeyle çalma:** bilgisayarın klavyesi piyano olur, çaldığın notalar desene yazılır
- **Otomasyon:** düğmeleri zamanla oynatan eğriler; kayıt açıkken çalarken oynattığın düğmeler de eğri olur
- **Dosyalar:** WAV, MP3, FLAC ve OGG aç, kaydet; mikser izlerini ayrı ayrı ver; MIDI al, MIDI ver

### Alaz: dosya çevirici

- Dosyaları ya da klasörü sürükle; türüne göre raflara ayrılır, her rafta ne olacağını bir düğmeyle seçersin. Asıl dosya hiç değişmez, yenisi ayrı klasöre yazılır
- **Görsel:** JPEG, PNG, WebP, TIFF, BMP, GIF, ICO, SVG ve RAW aç; JPEG, PNG, WebP, TIFF, BMP, ICO ya da PDF yap. Saydamlık ve çekim bilgisi korunur, uzun kenar küçültülebilir
- **Belge:** Word (DOCX), HTML, Markdown ve düz yazıyı PDF, DOCX, HTML, Markdown, düz yazı ya da sayfa resmi yap. Word kurulu olması gerekmez; birebir çevrilemeyen yerler rafın altında yazar
- **PDF:** sayfaları resim, Word belgesi ya da düz yazı yap, PDF'i küçült
- **Ses:** MP3, WAV, FLAC, OGG, M4A, AAC ve WMA aç; MP3, WAV, FLAC ya da OGG yap (44,1 kHz, stereo)
- **Video:** MP4 yap, boyunu küçült, GIF'e çevir ya da yalnız sesini al
- **Tek PDF:** görselleri, belgeleri ve PDF'leri raftaki sırayla tek belgede birleştir

### Tepegöz: video

- Videolarını sürükle, art arda dizilsin; sesiyle birlikte izle, klibi tutup sırasını değiştir
- **Kesme:** çubuğun yerinden böl (S), klibi kenarından çekerek kısalt, istemediğin yeri at; arkası kendiliğinden kapanır
- **Yazı ve altyazı:** hazır biçimler, gölge ya da kutu, giriş hareketleri; SRT dosyası aç ve kaydet. Klibi kesince üstündeki yazı görüntüsünü izler
- **Geçiş, hız, renk:** erime, silinme, kayma gibi altı geçiş; yavaşlatma ve hızlandırma (sesin perdesi bozulmaz), kareyi dondurma; hazır görünümler ve renk ayarı
- **Müzik ve seslendirme:** MP3, WAV, FLAC, OGG, M4A ekle ya da şarkını Korkut'tan gönder; konuşma varken kendiliğinden kısılır. Mikrofondan seslendirme kaydet, klibin sesini ayır
- **Anahtar kareler (keyframe):** klip, fotoğraf ve yazı istediğin anda yer ve boy değiştirir; klip döner, saydamlaşır; klibin ve müziğin sesi yükselir, alçalır
- **Üst katman:** videonun üstüne video, fotoğraf ya da logo; sekiz karışım biçimi
- **Yeşil perde:** düz renkli zemin tek tıkla silinir
- **Efektler:** bulanıklık, mozaik, parlama, film greni ve öbürleri; hepsi zamanla değişebilir
- **Gelişmiş renk:** eğriler, gölge/orta/parlak tekerlekleri, LUT, bütün klipleri birden renklendiren ayar katmanı ve renk göstergeleri.
- **Maske:** daire, kutu, kalem ya da kendiliğinden bulunan kişi; klibin bir parçasını gösterir ya da efekti yalnız oraya uygular, hareket eden şeyi izler.
- **Geriye oynatma ve değişen hız:** klip tersten oynar, hız klibin içinde anahtar karelerle değişir.
- **Kesme araçları:** sınır ve içerik kaydırma (Alt), birlikte seçme (Ctrl), kopyala yapıştır, görünüş yapıştırma, işaretler (M), sesin görüntüden önce başlaması ya da sonra bitmesi.
- **Ses ayarları:** gürültü azaltma, ton, sıkıştırma, oda, yankı, ses yüksekliğini eşitleme ve hazır ayarlar.
- **Titreme giderme:** elde çekilmiş videonun kamera hareketini yumuşatır.
- **Hazır başlık ve şekiller:** Yazı menüsünden bir başlık ya da şekil seç; her parçasını sonra değiştirebilirsin.
- **Bölüm, GIF ve ses kaydetme:** I bölümün başını, O sonunu işaretler; Dışa aktar'da türü seç.
- **Grup:** klipleri Ctrl ile seçip Ctrl+G'ye bas; çift tıklayınca içini düzenlersin.
- **Çok kamera:** aynı anı çeken videoları seç, Klip menüsünden eşleştir; oynatırken 1, 2, 3... ile kamera değiştir.
- **Kayıp dosyalar ve paket:** taşıdığın videolar tek klasör seçmekle yeniden bağlanır; proje, kullandığı dosyalarla başka bilgisayara taşınır.
- **Parça seçme:** listedeki videonun istediğin yerini işaretleyip araya ekle ya da alttakinin üzerine yaz; listede ara, etiketle, süz.
- **Sahnelere bölme:** tek parça bir videoyu görüntünün değiştiği yerlerden kendisi böler.
- **Tek renk:** yalnız maviyi koyulaştır, yeşili canlandır ya da tek rengi bırakıp kalanı siyah beyaz yap.
- **Renk eşitleme:** iki klibi yan yana koy, birinin ışığını ve rengini öbürüne benzet.
- **Akıcı ağır çekim:** yavaşlatılan klibin ara karelerini Tepegöz çizer.
- **Ses yüksekliği:** videonun sesini ölçüp yayınlanacağı yerin düzeyine getirir.
- **Müziği uydurma:** şarkıyı videonun süresine göre, başını ve sonunu bozmadan kısaltır ya da uzatır.
- **Ham videonun rengi:** bir videoyu kaç parçaya bölersen böl, rengini tek yerden ayarla.
- **Gizleme ve kilitleme:** bir öğeyi silmeden kapat ya da değişmesin diye kilitle.
- **İzleyen kadraj:** yatay videoyu dikey yaparken kadraj seçtiğin kişiyi ya da nesneyi izler.
- **Resim dizisi:** numaralı resimler tek video gibi eklenir, video da PNG dizisi olarak kaydedilir. Zaman çizgisi XML ve EDL olarak öbür kurgu programlarına aktarılır.
- **İkinci ekran ve ses düğmeleri:** önizleme ikinci ekranı kaplar; videoların, müziğin ve seslendirmenin sesi tek yerden ayrı ayrı ayarlanır.
- **Yatay, dikey, kare ya da 4:5:** görüntü sığar, çerçeveyi doldurur ya da kenarları bulanık dolar; fotoğraf da eklenir, yavaşça yakınlaşır
- Telefonun dik videosu dik gelir; farklı boydaki videolar ortalanır
- Zaman çizgisinde küçük resimler ve ses dalgası; klibin sesini açıp kısma
- Sesli MP4 (H.264): özgün boy, 1080p, 720p ya da 480p
- Beğendiğin kareyi resim olarak kaydet ya da başka bir modüle gönder
- Videolarının kendisi değişmez; proje dosyası (`.tvd`) yalnız yerlerini tutar

## İndir ve dene

PowerShell'e tek satır:

```powershell
irm https://raw.githubusercontent.com/Armone0/tayf/main/install.ps1 | iex
```

[Betik](install.ps1) son sürümü indirir, SHA-256 özetiyle doğrular ve yalnızca senin kullanıcına kurar. Yönetici izni istemez.

Elle kurmak istersen:

1. **[Son sürümün sayfasını](https://github.com/Armone0/tayf/releases/latest)** aç, *Assets* altındaki `-windows.zip` ile biten dosyayı indir. Python gerekmez, yapay zekâ modelleri içindedir.
2. Zip'i bir klasöre çıkar. Zip'in içinden doğrudan açma.
3. `Tayf.exe`'yi çalıştır. Bir modülü ilk açtığında kısa bir eğitim önerir.

Sonraki sürümlere *Yardım > Güncellemeleri denetle* ile geçersin.

> Windows "bilgisayarınızı korudu" uyarısı gösterebilir, çünkü uygulama dijital olarak imzalı değil. Devam etmek istersen **Ek bilgi > Yine de çalıştır**. İçin rahat etmezse aşağıdaki gibi kaynaktan çalıştırabilirsin.

## Yapay zekâyla kullanma (MCP)

Claude gibi MCP destekleyen uygulamalar Tayf'ı arka planda kullanabilir: fotoğrafa bakar, ışığını ve rengini ayarlar, arka planını ya da istemediğin bir nesneyi siler, büyütür, şablon doldurur, PDF yapar. Her adımda sonucu resim olarak görür ve beğenmezse düzeltir. Portre, manzara, yemek, eski fotoğraf gibi 15 konuda, kaynaklı bir düzenleme bilgisi de Tayf'ın içindedir; yapay zekâ düzenlemeden önce fotoğrafa uyanı okur. Tayf'ın penceresi açılmaz.

Claude Code için (yolları kendine göre değiştir):

```powershell
claude mcp add --scope user tayf -- "$env:LOCALAPPDATA\Programs\Tayf\Tayf.exe" --mcp "$HOME\Pictures"
```

Ayar dosyası kullanan uygulamalar için:

```json
{"mcpServers": {"tayf": {"command": "C:\\Tayf\\Tayf.exe", "args": ["--mcp", "C:\\Fotograflar"]}}}
```

**Açık pencerede:** Tayf'ta **Araçlar > Yapay zekâ bu pencerede çalışabilsin**'i işaretlersen yapay zekâ Ayzıt, Ülgen, Tulpar, Ulukayın ve Umay'da açık olan işini görür, ekrandakini sen izlerken düzenler. Gökyüzünü ve konuyu kendisi bulur; zemin, bayrak ya da lamba gibi bir yeri de ayrıca seçip yalnız orayı değiştirir. Her değişiklik tek **Ctrl+Z** ile geri alınır. İstersen fotoğrafın kalitesini artırır: bu, fotoğrafın yanına yeni dosya yazar ve Ctrl+Z ile geri alınmaz. Ülgen'de yazı, şekil, efekt ve ayar katmanı ekler, arka planı gizler; Tulpar'da serbest eğrilerle logo ve şekil çizer. Fotoğraf ayarları her zamanki gibi fotoğrafın yanına kendiliğinden yazılır; Ülgen, Tulpar ve Ulukayın'daki işi kaydetmek sana kalır. İzin her açılışta kapalı gelir; izin yokken Tayf bu bilgisayardaki yapay zekâ aracına yalnız açık olduğunu belli eder. Kilitlediğin öğeleri yerinden oynatamaz, silemez. Korkut'ta açık müziğe kanal, nota, ritim, düzen ve efekt ekler; sesi duyamaz, nasıl duyulduğunu ona sen söylersin.

- Dosyalarda yalnızca `--mcp`'den sonra yazdığın klasörlerde çalışır; birden çok klasör yazabilirsin. Pencere izni verirsen bu beş modülde ve Korkut'ta açık olan işin bu klasörlerin dışında olsa da görünür.
- Orijinal fotoğrafların üstüne yazmaz, dosya silmez.
- Tayf internete bağlanmaz, ama yapay zekânın baktığı resimler kullandığın yapay zekâ hizmetine gider.
- Tayf'ı güncellemeden önce yapay zekâ uygulamasını kapat; arka planda çalışan Tayf dosyaları kilitler.

## Kaynaktan çalıştırma

Windows'ta, Python 3.13 ile denendi.

```powershell
pip install -r requirements.txt
python uygulama.py
```

Arka plan silmek (179 MB), nesne silmek (93 MB) ve tıkladığın nesneyi seçmek (45 MB) için modelleri bir kez indir. Modeller olmadan uygulamanın geri kalanı çalışır; büyütme ve kişi bulma modelleri depodadır.

```powershell
curl.exe -L -o tayf/model/isnet-general-use.onnx https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx
curl.exe -L -o tayf/model/nesne.onnx https://huggingface.co/opencv/inpainting_lama/resolve/main/inpainting_lama_2025jan.onnx
curl.exe -L -o tayf/model/tikla-kodlayici.onnx https://huggingface.co/Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8/mobile_sam_image_encoder.onnx
curl.exe -L -o tayf/model/tikla-cozucu.onnx https://huggingface.co/Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8/sam_mask_decoder_single.onnx
```

Kodun nasıl düzenlendiği, testler ve exe paketleme [katkı rehberinde](CONTRIBUTING.md).

## Katkı

Hata bildirmek, fikir vermek ya da kod yazmak istersen [katkı rehberine](CONTRIBUTING.md) bak. Kolay işler [good first issue](https://github.com/Armone0/tayf/labels/good%20first%20issue) etiketinde. Değişiklikler [CHANGELOG](CHANGELOG.md) dosyasında.

## Bilinen sınırlar

- Geçmiş yalnız fotoğraf açıkken durur ve en çok 100 adım tutar; kalıcı olsun istediğin hâl için kopya aç. Dışa aktarma ve şerit, kopyalardan yalnız açık olanı kullanır.
- Mor ve yeşil saçak giderme yalnız renge ve kenara bakar: parlak göğün önündeki yaprağın ya da mor bir nesnenin kenarı da biraz solabilir.
- Fotoğrafın üstünde sürükleyerek renk değiştirme, o rengi fotoğrafın her yerinde değiştirir; yalnız bir yer için renk maskesi kullan.
- Otomatik beyaz ayarı, tek rengin kapladığı fotoğrafta (yakın çekim çiçek, gün batımı) konunun rengini ışık sanıp biraz soldurabilir.
- Eğikliği kendisi düzeltirken düz çizgilere bakar: yukarı doğru daralan kule gibi gerçekten eğik yapıları da dikleştirmeye çalışabilir.
- Başka fotoğraftan renk alırken konu tanınmaz, bütün karenin renk dağılımı eşlenir: iki fotoğraf çok ayrıysa ten ya da gök boyanmış görünebilir, gücünü azalt.
- RAW açma ve çekim ışığı gerçek dosyalarla yalnız iki telefonun DNG'lerinde sınandı; Gün ışığı ve Bulutlu gece fotoğrafını çok sarartabilir.
- HDR, odak birleştirme, panorama, uzun pozlama ve yıldız izi yalnızca yapay görüntülerle denendi. HDR'de hareket eden şey ortadaki çekimde bembeyaz ya da simsiyahsa iz yine kalabilir.
- Büyütme eksik ayrıntıyı tahmin eder: yazı, plaka ya da yüz gibi yerlerde gerçekte olmayan bir şey çizebilir. Büyük fotoğrafta dakikalar sürer. Odağı kaçmış fotoğrafı düzeltmez; kumaş gibi çok sık desenleri değiştirebilir.
- Kişi maskesi fotoğraftaki bütün kişileri birlikte seçer; saç telini tek tek, gözü ve dudağı ayrıca seçemez. Kedi gibi hayvanları da kişi sanabilir.
- Manzara maskesi yeşilliği, suyu, dağı, binayı ve yolu kabaca ayırır: yakın çekimde ve iç mekânda yanılır, bulanık arka planı su sanabilir.
- Derinlik tek fotoğraftan tahmin edilir; metre değil, fotoğrafın içindeki yakın ve uzak sırasıdır. Ayna ve cam yanıltabilir.
- Gökyüzü renginden ve düzlüğünden tanınır: gece göğü dört gerçek fotoğrafla denendi, gündüz göğü yalnız yapay görüntüyle. Pürüzsüz, karanlık bir tavanı da gökyüzü sanabilir.
- Gökyüzü değiştirme bu tanımaya dayanır. Kafes kule ve sık dal arasındaki gökyüzü eski hâliyle kalabilir, gökyüzünün önündeki açık renkli ince nesne silinebilir; sudaki yansıma değişmez.
- Toplu işte arka planı yapay zekâ siler, tek tek düzeltilmez: ince tel, saç ve cam eksik kalabilir. Belirgin konusu olmayan fotoğraf kaydedilmez, iş bitince adı ve nedeni yazar.
- Eklentiler sınırlanmaz: bilgisayarında her şeyi yapabilirler. Yalnızca güvendiğini çalıştır.
- Tepegöz videoları tek görüntü katmanında art arda dizer; görüntü üstüne görüntü yok. Hangi videonun açılacağı Windows'un çözücülerine bağlıdır; bazı bilgisayarlarda HEVC için Microsoft Store'daki uzantı gerekir. Önizleme küçültülmüş boyda oynar.
- Korkut'ta çok çalgılı, çok efektli şarkıda yavaş bilgisayar yetişemeyebilir; sağ altta işlemci yükü yazar.
- Bitig'de kaydettiğin yazı, ok ve imza sayfanın parçası olur; dosyayı yeniden açınca ayrı öğe olarak seçilmez. Eğik duran yazı ve taranmış sayfadaki yazı değiştirilemez. Değiştirilen satır bilgisayarındaki en yakın yazı tipiyle yazılır.
- Bitig'de karartma olan belge kaydedilince o sayfalar resme dönüşür, bütün belgede form alanları ve bağlantılar kaybolur.
- Yazdırırken renkler yazıcının kendi ayarıyla basılır, renk profili uygulanmaz. Çift tarafı kendisi basmayan yazıcıda önce ön yüzler, kâğıdı çevirince arka yüzler basılır.
- Belge tarama köşeleri, kâğıt masayla aynı renkteyse ya da bir köşesi fotoğrafın dışındaysa bulamayabilir; noktaları elle sürükle. Kıvrık sayfayı düzleştirmez, taranan yazı resim olarak kalır.
- Ulukayın'ın kitap düzeninde PDF'e sayfalar yan yana değil, tek tek yazılır. İki sayfaya birden yayılan bir fotoğraf iki sayfaya ayrı ayrı konur. Döndürülmüş kutunun satırları taban çizgisine oturmaz.
- Baskı rengi önizlemesi ekranının ayarı kadar doğrudur ve kâğıdın kendi rengini göstermez; kesin sonuç için matbaadan basılı prova iste. Bir renk profili gerekir: Windows'ta hazır gelen kullanılır, *Dosya > Matbaa renk profili* ile matbaanınkini seçersin.
- Tablonun ve grafiğin yazıları vektördür: PDF'te seçilip kopyalanmaz, *Listeden üret* bunların içindeki {Sütun} yazılarını doldurmaz. Tablo en çok 200 satır, 20 sütun ve 4.000 harftir; sayfaya sığmayan tablo kendisi bölünmez.
- Sunumda geçiş bütün belge için birdir (yok, solma, kaydırma). Umay'da sunarken çıkış hareketleri oynamaz, sayfa seni bekler. Notlar PDF'e ve resme girmez.
- Umay'ın MP4'ü sessizdir; GIF en çok 30 saniye, 720 piksel olur. İçe aktarılan tasarımda gölge, animasyon ve grafik gelmez, renk geçişi sadeleşebilir, bilgisayarında olmayan yazı tipinin yerine benzeri kullanılır; PDF'te bazı yazılar görsel olarak gelir. Boyut değişince öğeler kendisi yerleşir, sonucu yine de gözden geçir.
- Mergen'de tuval en çok 1024 x 1024 piksel, animasyon en çok 500 kare; GIF 255 renk taşır, yarı saydam pikseli yoktur.
- Akana'da çizim Tulpar ve Ulukayın dışındaki modüllere resim olarak gider. `.excalidraw` dosyasında yazı tipi iki yönde de değişir, orada aynalanmış resim düz gelir.
- Kalın Bahnschrift yazı tipinde Windows bazı harfleri ince çizer; başka bir yazı tipi seç.
- Bebas Neue ve Playfair Display'de ₺ işareti yok; Windows onu başka yazı tipinden tamamlar.
- PSD'de iç içe klasörler tek klasör olur; eğriler, seviyeler gibi bizde olmayan ayar katmanları, desen ve kabartma efektleri gelmez. PSD olarak kaydetmez.
- WebP'nin bir kenarı en çok 16383 piksel olabilir; daha uzun fotoğrafı WebP olarak kaydetmez, nedenini söyler.

## Teşekkürler

<details>
<summary>Kullanılan parçalar ve lisansları</summary>

| Parça | Lisans |
|---|---|
| [PyQt5](https://www.riverbankcomputing.com/software/pyqt/) | GPL-3.0 |
| [Qt 5](https://www.qt.io) | LGPL-3.0 |
| [OpenCV](https://opencv.org) | Apache-2.0 |
| [NumPy](https://numpy.org) | BSD-3-Clause |
| [Pillow](https://python-pillow.org) | MIT-CMU |
| [rawpy](https://github.com/letmaik/rawpy) / [LibRaw](https://www.libraw.org) | MIT / LGPL-2.1 veya CDDL-1.0 |
| [ONNX Runtime](https://onnxruntime.ai) | MIT |
| [Pedalboard](https://github.com/spotify/pedalboard) (MP3, FLAC ve OGG okuma, yazma) | GPL-3.0 |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) / [PDFium](https://pdfium.googlesource.com/pdfium/) (PDF okuma ve yazma) | Apache-2.0 veya BSD-3-Clause / Apache-2.0 ve BSD-3-Clause |
| [IS-Net](https://github.com/xuebinqin/DIS) (arka plan modeli, [rembg](https://github.com/danielgatis/rembg) üzerinden) | Apache-2.0 |
| [LaMa](https://github.com/advimman/lama) (nesne silme modeli, [OpenCV](https://huggingface.co/opencv/inpainting_lama) üzerinden) | Apache-2.0 |
| [MobileSAM](https://github.com/ChaoningZhang/MobileSAM) (tıklanan nesneyi bulma modeli, [ONNX kopyası](https://huggingface.co/Acly/MobileSAM) üzerinden) | Apache-2.0 |
| [MediaPipe Selfie Multiclass](https://ai.google.dev/edge/mediapipe/solutions/vision/image_segmenter) (kişi bulma modeli, ONNX'e çevrildi) | [Apache-2.0](tayf/model/kisi-LISANS.txt) |
| [DeepLabv3+](https://github.com/tensorflow/models/tree/master/research/deeplab) (manzara modeli, ONNX'e çevrildi) | [Apache-2.0](tayf/model/manzara-LISANS.txt) |
| [Depth Anything V2 Small](https://github.com/DepthAnything/Depth-Anything-V2) (derinlik modeli, [ONNX kopyası](https://github.com/fabio-sim/Depth-Anything-ONNX) üzerinden) | [Apache-2.0](tayf/model/derinlik-LISANS.txt) |
| [Montserrat, Poppins, Oswald, Bebas Neue, Playfair Display, Lora, Caveat, Pacifico](tayf/yazi_tipi) (yazı tipleri, [Google Fonts](https://github.com/google/fonts) üzerinden) | OFL-1.1 |
| [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (büyütme modeli, ONNX'e çevrildi) | [BSD-3-Clause](tayf/model/buyut-LISANS.txt) |
| [VCSL](https://github.com/sgossner/VCSL) (piyano, arp, klavsen, davul, darbuka ve def kayıtları) | [CC0-1.0](tayf/kayitlar/LISANS.txt) |
| Derslerin fotoğrafları ([Wikimedia Commons](https://commons.wikimedia.org), çekenler listede) | [CC0-1.0](tayf/ders_foto/LISANS.txt) |
| [FreePats](https://freepats.zenvoid.org) naylon gitar ve bas kayıtları | [CC0-1.0](tayf/kayitlar/LISANS.txt) |
| [FreePats](https://freepats.zenvoid.org/Guitar/steel-acoustic-guitar.html) çelik gitar kayıtları (FlameStudios) | [GPL-3.0 ve sonrası, besteler için özel istisna](tayf/kayitlar/LISANS.txt) |

</details>

Ekran görüntülerindeki fotoğraflar: roket (SpaceX, kamu malı), uzay (NASA, Hubble), fincan (Rachel Michetti, CC0), kedi (Stefan van der Walt, CC0).

Kod [Claude Code](https://claude.com/claude-code) yardımıyla yazıldı.

## Lisans

[GPL-3.0](LICENSE)
