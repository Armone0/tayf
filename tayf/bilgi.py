# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Fotoğraf düzenleme bilgisi: konu konu, kaynaklı. Yapay zekâ fotoğrafın türüne uyanı okur (rehber aracı, konu alanı).

Kaynaklar kendi cümlelerimizle özetlendi. Kaydırıcı sayıları kaynaklardan değil, Tayf'ta örnek fotoğraflarla yapılan denemelerdendir:
başka programların sayıları burada aynı sonucu vermez. Metinde yalnız MCP araçlarının yapabildiği ayarlar geçer (test_yapay.py denetler)."""

# konu: (ne zaman okunur, metin, kaynaklar)
KONULAR = {
    "isik": ("karanlık, parlak, soluk ya da sert ışıklı fotoğraf", """TANI: ölçüm satırı yardımcıdır, hedef değildir; tek doğru parlaklık yoktur. Önce sahneye sor: gece, sis ve siluet koyu ya da soluk olabilir; kar ve beyaz duvar parlak olmalıdır.
- Konu karanlık, arkası parlak (ters ışık): bütün fotoğrafı değil konuyu aç. golge +20..+45, yetmezse konu maskesi, pozlama +0,3..+0,7. Arkası biraz parlak kalsın.
- Her yer karanlık: pozlama. Her yer gri ve soluk: kontrast +10..+25, siyah -10..-30, beyaz +5..+20.
- Parlak yerler yanıyor: parlak -20..-50. -60'tan sonra beyaz griye döner, güneşin çevresinde kirli halka çıkar.
- Sert öğle ışığı: parlak -30, golge +25, kontrast 0 ya da eksi.
KIRPILAN IŞIK: güneş, lamba, sudaki ve metaldeki parıltı bembeyaz kalabilir. Yüzde, gelinlikte, bulutta kalmamalı; ama tam beyaz olmuş yer geri gelmez, kullanıcıya söyle.
TAYF'TA KAYDIRICILAR: pozlama +1 orta griyi 128'den 175'e çıkarır. golge yalnız koyuları açar, siyahı fazla kaldırmaz. sis fotoğrafı koyultur: sis +30 ile pozlama +0,2 ver. Kontrast rengi de güçlendirir: +20'yi geçtiysen doygunluk -5.
AŞIRI: golge +60 üstünde koyu yerler grileşir, gren çıkar, derinlik gider. Gölge kalsın; ışığın yönü okunmalı.""",
             (("Cambridge in Colour, histogram", "https://cdn.cambridgeincolour.com/tutorials/histograms1.htm"),
              ("darktable kılavuzu, işlem sırası", "https://docs.darktable.org/usermanual/5.8/en/overview/workflow/process/"),
              ("MIT-Adobe FiveK, beş uzmanın düzeltmeleri", "https://people.csail.mit.edu/vladb/photoadjust/"))),
    "renk": ("renk sapması, soluk ya da fazla canlı renk", """SIRA: önce ışık, sonra renk sapması, sonra canlılık, en son tek renkler. Renklendirme bozuk rengi düzeltmez, üstüne eklenir.
SAPMAYI BUL: beyaz, gri ya da siyah olması gereken bir yere bolge ile bak (tabak, gömlek, bulut, asfalt). Sarıysa sicaklik eksi, maviyse artı; yeşilse ton artı, macentaysa ton eksi.
- Ev lambası: sicaklik -25..-45. Floresan yeşili: ton +8..+20. Gölgede mavi: sicaklik +10..+25.
- Beyaz inandırıcı olunca dur; biraz sıcak kalan lamba ışığı doğaldır. İki ayrı ışık varsa geneli konuya göre ayarla, öteki yeri maskeyle (sicaklik, ton) düzelt.
CANLILIK: önce canlilik +10..+25; soluk renkleri açar, dolu renge az dokunur. doygunluk +10'u seyrek geçsin.
TEK RENK: geneli bozan bir renkse yalnız onu değiştir. Neon yeşil çimen: hsl_d3 -15..-30, hsl_t3 -10 (sarıya). Fazla turuncu ahşap ve ten: hsl_d1 -10..-20. hsl_* 40'ı geçerse renk sınırında leke ve bant çıkar; bolge ile bak.
DENETLE: bilinen renkler doğru mu (ten, çimen, gökyüzü, ekmek)? Renkler birbirinden ayrı duruyor mu, yoksa hepsi aynı sarıya mı boyandı?""",
             (("PetaPixel, manzara düzenlemede altı hata", "https://petapixel.com/2024/02/04/6-photo-editing-mistakes-i-wish-i-was-warned-about-earlier"),
              ("Fstoppers, canlılık ve doygunluk", "https://fstoppers.com/lightroom/vibrance-vs-saturation-mistake-makes-sunsets-look-fake-719262"),
              ("Amateur Photographer, doğa fotoğrafı", "https://amateurphotographer.com/technique/photo_editing/how-to-edit-your-wildlife-photos/"))),
    "portre": ("yüzün önemli olduğu her fotoğraf: portre, aile, düğün, grup", """AMAÇ: kişi kendisi gibi görünsün, göz yüze gitsin. Yüz ve vücut biçimine dokunma.
SIRA: yüzün ışığı > ten rengi > arkayı sakinleştir > gözler > cilt > az keskinlik.
- Yüz loşsa: yüze elips, yumusak 0,8, pozlama +0,2..+0,4. Kenarı belli oluyorsa elipsi büyüt, değeri düşür.
- Ten: önce genel sicaklik ve ton. Hâlâ kızarık ya da turuncuysa hsl_d0 ya da hsl_d1 -8..-15. Çimenden yansıyan yeşili yalnız o yerdeki maskeyle al (ton +10).
- KOYU TEN: ten rengini açma, gerçek tonu koru. Çamurlu görünüyorsa sebep çoğu kez az ışıktır: pozlama ve golge ver. Kül rengi duruyorsa sicaklik +5..+10; doygunluğu düşürme. Sert kontrast teni olduğundan koyu gösterir.
- Arka: göz çalan yer varsa arka_plan maskesi, pozlama -0,2..-0,4, doygunluk -10..-20. Konu kesilip yapıştırılmış gibi durursa azalt.
- Gözler: iki göze ayrı küçük elips, yumusak 0,7, pozlama +0,1..+0,25, netlik +10. Göz akını bembeyaz yapma. Diş: elips, doygunluk -15..-25, pozlama +0,1.
- Cilt: cilt 15..30. 50 üstünde gözenek gider, plastik durur. Sivilce geçicidir; ben, yara izi, çil kişinindir, istenmeden silme. Yüze artı doku ve netlik verme.
- keskinlik 15..25, kes_maske 60: göz ve kirpik keskinleşir, ten düz kalır.
GRUP: en karanlık yüze de en parlak yüze de bak. Gelinlikte dantel görünmeli: parlak -20..-40.
KIRPMA: konu kirpma'ya bak; eklemden kesme.""",
               (("Fstoppers, portre teknikleri", "https://fstoppers.com/lightroom/essential-lightroom-techniques-editing-portraits-695840"),
                ("Shotkit, portre düzenleme", "https://shotkit.com/edit-portraits-lightroom/"),
                ("HoneyBook, koyu ten", "https://www.honeybook.com/blog/how-to-edit-melanated-skin"))),
    "manzara": ("doğa, deniz, dağ, şehir manzarası", """AMAÇ: derinlik ve ışığın yönü. Ön, orta ve uzak birbirinden ayrılsın.
SIRA: ufku düzelt (aci) > genel ışık > gökyüzü ayrı, zemin ayrı > sis ve netlik > renk.
- Gökyüzü solgun ama yanmamış: gokyuzu maskesi, pozlama -0,3..-0,6, sis +5..+15. -1'e yaklaşınca ufukta çizgi, çatı ve ağaç kenarında ışıklı iz çıkar. Ufku sert kesiyorsa gokyuzu yerine gecis kullan.
- Gökyüzü yerden koyu olmasın; suyun yansıması da gökyüzünden parlak durmaz.
- Zemin karanlıksa golge +20..+35. Uzaktaki pusu bütünüyle alma: uzaklığı o anlatır. sis +10..+25, maviye kayarsa sicaklik +5.
- netlik +8..+20, doku +10..+20. Fazlası bulutu kirli, ağacı çıtır çıtır yapar.
- Renk: canlilik +10..+25. Neon yeşili hsl_d3 -15 ile sakinleştir. Gökyüzü mavisi mora kayarsa hsl_t5 -5..-10.
- Derinlik için aydınlatılacak tek bir yer seç (yol, ağaç, ev): elips, yumusak 1, pozlama +0,2..+0,3.
DENETLE: ufuk düz mü? Kenarda ışıklı iz var mı? Gökyüzünde gren ya da bant çıktı mı? Gökyüzü ile zemin aynı günün ışığında mı?""",
                (("PetaPixel, altı düzenleme hatası", "https://petapixel.com/2024/02/04/6-photo-editing-mistakes-i-wish-i-was-warned-about-earlier"),
                 ("Fstoppers, gökyüzü hataları", "https://fstoppers.com/landscapes/6-common-mistakes-landscape-photographers-make-when-editing-skies-654427"))),
    "gun_batimi": ("gün doğumu, gün batımı, altın saat, siluet", """AMAÇ: sıcak ışığı koru; onu "düzeltip" nötre çekme.
- Işığı gökyüzüne göre ayarla: parlak -30..-50, gerekirse pozlama -0,2. Güneşin kendisi beyaz kalabilir; çevresinde gri halka belirdiyse parlak ayarını geri aç.
- Siluet güzelse siluet kalsın: golge verme, siyah -5..-15. Ön yer anlatılacaksa golge +20..+35.
- sicaklik +5..+20 yeter. Ön yer de sapsarı olduysa sıcaklığı yalnız gökyüzü maskesine ver.
- canlilik +10..+20; doygunluk verme, turuncu ve kırmızı düz lekeye döner. Bozulan renk varsa hsl_d1 ya da hsl_d0 -10.
- Işıltı isteniyorsa güneşe geniş elips, yumusak 1, sicaklik +15, netlik -15, pozlama +0,15.
- Renklendirme: rb_parlak_t 35..45, rb_parlak_d 8..12. Gölgeler hafif mavi kalırsa sıcak yer daha sıcak görünür.
DENETLE: turuncunun içinde hâlâ ton farkı var mı? Mavi ve mor yerler duruyor mu?""",
                   (("Fstoppers, sahte görünen gün batımı", "https://fstoppers.com/lightroom/vibrance-vs-saturation-mistake-makes-sunsets-look-fake-719262"),
                    ("Fstoppers, gün batımında ışıltı", "https://fstoppers.com/landscapes/why-raising-blacks-can-make-lightroom-sunset-glow-905015"))),
    "yemek": ("yemek, içecek, menü", """AMAÇ: yenecek gibi, taze ve gerçek. Son soru: bunu yemek ister miydin?
SIRA: kadraj > beyaz ayarı > ışık > doku > renk.
- Beyaz ayarı en önemlisi: tabağın ya da fincanın beyazına bak. Lokanta lambasında sicaklik -20..-45. Biraz sıcak kalsın; mavi yemek iştah kapatır.
- pozlama +0,2..+0,5, golge +15..+25, parlak -15..-30 (sos ve cam parıltısı kalsın, tabak yanmasın).
- doku +10..+20, netlik +5..+15; yalnız yemekte istiyorsan elips maske. Fazlası yemeği kuru ve eski gösterir.
- canlilik +5..+15, doygunluk 0. Yeşillik soluksa hsl_p3 +10, neonsa hsl_d3 -15. Ahşap masa bağırıyorsa hsl_d1 -10..-15, ama ekmek ve kızartma da aynı renktedir, onlara bak.
- Göz çalan arkayı arka_plan maskesiyle -0,2..-0,3 kıs ya da vinyet -8..-15.
- Kırıntı ve leke: kullanıcı isterse nesne_sil (yeni dosya yazar).""",
              (("Digital Photography School, yemek düzenleme", "https://digital-photography-school.com/how-edit-food-photography-images-using-lightroom"),)),
    "urun": ("satış için ürün, ilan, katalog", """AMAÇ: alıcı ne gelecekse onu görsün. Renk doğruluğu güzellikten önce gelir; ürünün kusurunu gizleme, rengini değiştirme.
- Beyaz ayarını zeminin beyazına göre yap; sonra ürünün rengini kullanıcıya doğrulat, bilmiyorsan söyle.
- pozlama ile zemini açık yap, ürünün açık yerleri kaybolmasın. Koyu üründe golge +15..+30. Hazır görünüm, renklendirme, vinyet kullanma.
- doku +10, keskinlik 20..30, kes_maske 50. Yazı ve etiket okunmalı: bolge ile bak.
- Bembeyaz zemin isteniyorsa: arka_plan_sil saydam PNG verir; onu Ulukayın ya da Ülgen'de beyaz sayfaya koy. Kenarda kalan izi ve kaybolan ince parçayı (sap, ip, cam) denetle.
- Pazar yerlerinin çoğu ana görselde düz beyaz zemin ister. Amazon ayrıca ürünün karenin en az %85'ini doldurmasını ve her kenarın tercihen 1000 pikselden büyük olmasını önerir. Kurallar değişir; satılacak yerin güncel kuralını kullanıcıya hatırlat.
- Bir dizi üründe hepsine aynı ayarı, aynı kırpma oranını ve aynı boşluğu ver.""",
             (("Amazon, ürün fotoğrafı", "https://sell.amazon.com/blog/product-photos"),)),
    "mekan": ("iç mekân, ev ilanı, bina, mimari", """AMAÇ: düz duran, aydınlık, gerçek bir yer. Odayı olduğundan büyük ya da yeni gösterme.
- Dikeyler önce: duvar ve kapı kenarları dik mi? aci yalnız döndürür. Duvarlar yukarı doğru birbirine yaklaşıyorsa bu perspektiftir, sen düzeltemezsin: kullanıcıya Ayzıt'ta Kırpma bölümündeki "Kendisi düzeltsin" düğmesini söyle. Fıçı gibi bombeyse bozulma ile dene.
- pozlama +0,3..+0,7, golge +20..+40, parlak -30..-50. Köşelerde biraz gölge kalsın, yoksa oda düz görünür.
- Pencere: parlak yetmezse pencereye cokgen maske, pozlama -0,4..-0,8. Dışarısı bembeyazsa geri gelmez; uydurma.
- Karışık ışık: geneli odanın ana ışığına göre ayarla, sarı lambanın yerine elips maske, sicaklik -15..-30, doygunluk -10. Beyaz duvar beyaz, ahşap sıcak kalsın.
- netlik +5..+15. canlilik +5..+10.
- Bina dışı: gökyüzü için konu manzara. Prizi, kabloyu, eşyayı yalnız istenirse sil; ilanda kalıcı kusuru silme.""",
              (("PhotoUp, iç mekân düzenleme", "https://www.photoup.net/learn/how-to-edit-interiors-in-real-estate-photo-editing"),)),
    "hayvan": ("evcil hayvan, kuş, yaban hayatı", """AMAÇ: göz canlı, tüy gerçek, arkası sakin.
- Göze bak: odak gözde mi? Göze elips, yumusak 0,6, pozlama +0,2..+0,35, netlik +10..+15. Gözün rengini değiştirme.
- Siyah tüy: golge +25..+45, siyah ayarına dokunma; tüy siyah kalmalı, gri değil. Beyaz tüy: parlak -20..-40, pozlama artırma.
- doku +10..+25 ve keskinlik 20..30, kes_maske 50. Tüyde fazla keskinlik çıtırdar, tel tel iz bırakır.
- Gren: gren_azalt 20..35; tüy balmumu gibi olduysa indir. Yalnız arka grenliyse arka_plan maskesine gren_azalt ver.
- Arka: pozlama -0,15..-0,3. Arkaya eksi doku ve netlik verme, hayaletli leke bırakır.
- Kırpma: baktığı ya da gittiği yönde boşluk bırak; kulak, kuyruk ve kanat kenara değmesin.
DENETLE: önce gerçek pikselde tüye ve kenara, sonra bütününe bak. Hayvan çıkartma gibi duruyorsa maskeleri yarıya indir.""",
               (("Fstoppers, doğal yaban hayatı düzenlemesi", "https://fstoppers.com/nature/what-separates-natural-wildlife-edit-overcooked-one-905317"),
                ("Amateur Photographer, doğa fotoğrafı", "https://amateurphotographer.com/technique/photo_editing/how-to-edit-your-wildlife-photos/"))),
    "sokak": ("sokak, haber, belgesel, etkinlik", """AMAÇ: anı anlatmak. Az düzenle; fotoğrafın havası ve gölgesi kalsın.
- Konu gölgede kaybolduysa golge +15..+30; çok parlaksa parlak -20..-40. kontrast +10..+20, netlik +5..+15.
- Dağınıklığı önce kırpmayla çöz: kenardan giren yarım insan, tabela, direk. Çok kırpmak greni ve bulanıklığı büyütür.
- Kısık vinyet (-8..-15) gözü içeri toplar. Renk karmaşası konuyu boğuyorsa siyah beyazı öner.
- Biraz gren bu türe yakışır; temizlemek için yüzleri düzleştirme.
HABER VE BELGE: içerik değişmez. İnsan, nesne, gölge, yansıma silinmez ve eklenmez; ayna çevirmesi yapılmaz; renk gerçeğinden uzaklaştırılmaz; bir şeyi gizleyecek kadar karartılmaz. Işık, ölçülü renk, siyah beyaz ve kırpma olur. Yarışmaya girecekse büyütme aracını da kullanma ve kuralları kullanıcıya sor.""",
              (("World Press Photo, neler manipülasyon sayılır", "https://www.worldpressphoto.org/contest/verification-process/what-counts-as-manipulation"),
               ("Digital Photo Mentor, sokak fotoğrafı", "https://www.digitalphotomentor.com/how-to-edit-your-street-photography/"))),
    "siyah_beyaz": ("siyah beyaza çevirme", """NE ZAMAN: ışık, biçim, doku ya da ifade renkten güçlüyse; renk karmaşası konuyu boğuyorsa. Bozuk rengi saklamak için tek başına yetmez.
- doygunluk -100. Sonra asıl iş gri tonları ayırmak: renkliyken ayrı duran kırmızı ile yeşil aynı griye düşebilir.
- hsl_p* siyah beyazda da çalışır ve renk süzgecinin yerini tutar: o rengi eksi koyultur, artı açar.
  Mavi gökyüzünü koyult: hsl_p5 ve hsl_p4 -30..-60. Teni aç: hsl_p1 ve hsl_p0 +10..+25 (dudak ve çil de silikleşir). Yaprağı aç: hsl_p3 ve hsl_p2 +15..+30.
  Soluk renkte etkisi azdır; gökyüzü solgunsa gokyuzu maskesine pozlama -0,4..-0,7 ver.
- Ton: kontrast +15..+30, beyaz +5..+15, siyah -10..-25. Bir yerde gerçek siyah, bir yerde gerçek beyaz, arada bol gri olsun. Sis, bebek, yumuşak portre düşük kontrast ister.
- netlik +10..+20 (yüzde değil). gren 10..25 yakışır.
- Sıcak baskı havası: rb_golge_t 35, rb_golge_d 8..15, rb_parlak_t 40, rb_parlak_d 5..10.
DENETLE: konu arkasından gri farkıyla ayrılıyor mu? hsl_p* yüzünden gökyüzünde gren ya da kenar izi çıktı mı?""",
                    (("35mmc, siyah beyazda renk süzgeçleri", "https://www.35mmc.com/31/05/2021/colour-theory-for-black-and-white-photography-part-1-digital-and-analogue-filters-by-sroyon/"),)),
    "eski_foto": ("solmuş, sararmış, taranmış eski fotoğraf", """AMAÇ: solan tonu ve rengi geri getirmek; kişiyi yeniden çizmek değil. Önce kullanıcıya hedefi sor: temiz mi olsun, eski havası mı kalsın?
SIRA: kırpma (albüm kenarı, eğrilik) > ton > renk > leke > hafif keskinlik.
- Solukluk: siyahlar griyse siyah ayarı tek başına yetmez. sis +40..+60 perdeyi kaldırır, ardından pozlama +0,2..+0,4, beyaz +10..+25, kontrast +10..+20.
- Sararma: sicaklik -40..-70; bu iş için yüksek değer olağandır. Yeşile dönerse ton +5..+10. Rengin bir kısmı kâğıttan silinmiştir, tam dönmez; ten inandırıcı olunca dur.
- Renk düzelmiyorsa iki seçenek sun: temiz siyah beyaz (doygunluk -100) ya da sıcak tek ton (konu siyah_beyaz).
- Çizik ve toz: dosyada küçük kutularla nesne_sil. Yüzün üstündeki çiziği silme, yüz değişebilir; kullanıcıya Leke silme aracını (J) öner.
- Tarama greni dokudur: gren_azalt en çok 20. foto_buyut yüz ayrıntısını uydurabilir; kullanırsan söyle ve yüzü önceki hâliyle karşılaştır.""",
                  (("TechRadar, eski baskıları kurtarma", "https://www.techradar.com/how-to/photography-video-capture/cameras/restore-old-photos-how-to-rescue-vintage-prints-and-family-pictures-1320889"),)),
    "kirpma": ("kadraj, kırpma, ufuk, sosyal medya boyu", """KARAR: kırpma en güçlü ayardır. Tek cümleyle söyle: konu ne, hangi yer ona yardım etmiyor? Yardım etmeyeni at; kadraj zaten iyiyse dokunma.
- Önce ufuk ve dikeyler (aci). Su ufku tam düz olmalı. Bilerek eğik çekilmişse bırak.
- Konuyu ya üçte bir çizgilerine ya da bilerek tam ortaya koy (simetri, yansıma, tek yüz). Ufuk ortayı bölmesin; gökyüzü güzelse altta, zemin güzelse üstte dursun.
- Bakılan ya da gidilen yönde daha çok boşluk bırak.
- İnsanı eklemden kesme: boyun, omuz, dirsek, bilek, diz, ayak bileği. Bel üstü, kol ya da uyluk ortası olur. Çeneyi kesme; çok yakın portrede saçın üstü kesilebilir. Gözler karenin üst yarısında olsun.
- Kenarları dolaş: yarım kalan nesne, parlak leke, kafadan çıkan direk. Konu kenara değmesin.
- Oran: baskı 3:2 ya da 4:3, gönderi 4:5 ya da 1:1, hikâye 9:16, kapak 16:9. kutu orandır, piksel değildir: genişlik/yükseklik hesabını fotoğrafın pikseliyle yap.
- Çok kırpınca piksel azalır: kalan uzun kenar 1500 pikselin altındaysa söyle.
- Kullanıcı istemeden başka birini ya da anlamlı bir şeyi kadrajdan çıkarma.""",
               (("ExpertPhotography, portre kırpma", "https://expertphotography.com/cropping-photos-portraits"),
                ("Fstoppers, yaban hayatında kadraj", "https://fstoppers.com/nature/what-separates-natural-wildlife-edit-overcooked-one-905317"))),
    "detay": ("gren, bulanıklık, keskinlik, telefon fotoğrafı", """TANI: bolge ile gerçek piksele bak. Bütünde güzel duran fotoğraf yakında bozuk olabilir; bütünde görünmeyen gren de dert değildir.
- Her yer aynı yöne çift: çekim titremiş. Başka yer net, konu değil: odak kaçmış. İkisini de keskinlik düzeltmez, dürüstçe söyle.
- Renkli noktalar: renk_gren 20..40, ayrıntıya az dokunur. Gri kumlanma: gren_azalt 20..35.
SIRA: önce gren, sonra keskinlik. Keskinlik greni de büyütür.
- keskinlik 20..35, kes_maske 50..70: yalnız kenarlar keskinleşir, gökyüzü ve ten düz kalır. İnce ayrıntıda (tüy, yaprak) kes_yari -30, yumuşak fotoğrafta +20.
- doku ince yüzeyi, netlik iri biçimi, keskinlik kenarı öne çıkarır. Üçünü birden yükseltme.
- Kenarda açık renk çizgi (hale) çıktıysa keskinlik ya da netlik fazladır; yarıya indir.
- Parlak gökyüzü önündeki dalda mor ya da yeşil şerit: sacak_mor, sacak_yesil 40..70.
- Telefon fotoğrafı çoğu kez zaten keskinleştirilmiştir: keskinlik 0..15, netlik az.
- Paylaşım küçültülünce gren de azalır: uzun_kenar ile küçült, sonucu o boyda değerlendir.""",
              (("Cambridge in Colour, keskinleştirme", "https://cdn.cambridgeincolour.com/tutorials/image-sharpening.htm"),
               ("darktable kılavuzu, işlem sırası", "https://docs.darktable.org/usermanual/5.8/en/overview/workflow/process/"))),
    "gorunum": ("sinematik, film, sıcak, soğuk gibi bir hava isteği", """SIRA: önce ışığı ve rengi düzelt, havayı sonra ver. Bozuk fotoğrafa verilen hava bozukluğu büyütür.
KULLANICININ SÖZÜNÜ AYARA ÇEVİR
- Sinematik: kontrast +10..+18, parlak -20, doygunluk -8..-12, gölge camgöbeği (rb_golge_t 195..210), parlak yer turuncu (rb_parlak_t 35..45), miktarlar 8..15.
- Eski film: siyah +20..+40, kontrast -10, doygunluk -10..-15, gren 15..25.
- Sıcak, samimi: sicaklik +8..+18, golge +10, netlik -5. Soğuk, sakin: sicaklik -8..-18, doygunluk -5..-10.
- Aydınlık, ferah: pozlama +0,3..+0,5, golge +20..+30, kontrast -5..-10. Koyu, ağır: pozlama -0,2..-0,4, siyah -10, vinyet -10..-20; konu yine okunsun.
- Canlı: canlilik +20..+30, kontrast +10.
RENKLENDİRME: renk çarkında karşılıklı iki renk (mavi-turuncu) ayırır, yan yana renkler sakinleştirir. rb_*_d 8..15 sezilir, 30 üstü bağırır ve siyahı boyar. İnsan varsa tene bak: yeşile ya da turuncuya kaydıysa azalt.
HAZIR: hazir seçeneği başlangıç olur ama kullanıcının önceki ayarını sıfırlar; açık pencerede kullanıcı istemeden kullanma.
Kararsızsan tek fotoğrafta iki farklı hava öner, kullanıcı seçsin. Bir dizide hepsine aynı havayı ver, ışığı her fotoğrafta ayrı düzelt.""",
                (("Adorama, renklendirme rehberi", "https://www.adorama.com/alc/guide-to-color-grading/"),
                 ("Fstoppers, tamamlayıcı renkler", "https://fstoppers.com/education/how-color-grade-photos-lightroom-using-complementary-colors-902459"))),
}

LISTE = "; ".join(f"{ad}: {ne}" for ad, (ne, _, _) in KONULAR.items())


def konu(ad):
    ne, metin, kaynaklar = KONULAR[ad]
    return f"KONU: {ad} ({ne})\n{metin}\nKaynaklar: " + "; ".join(f"{k} {url}" for k, url in kaynaklar)
