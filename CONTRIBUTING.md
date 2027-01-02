# Katkı rehberi

Küçük düzeltmeler dahil her katkı hoş gelir. Nereden başlayacağını bilmiyorsan [good first issue](https://github.com/Armone0/tayf/labels/good%20first%20issue) etiketli işlere bak. Büyük bir değişiklikten önce issue ya da [Discussions](https://github.com/Armone0/tayf/discussions) üzerinden haber ver.

## Kurulum

Windows ve Python 3.13 ile geliştiriliyor.

```powershell
git clone https://github.com/Armone0/tayf.git
cd tayf
pip install -r requirements.txt
python uygulama.py
```

Arka plan ve nesne silme modellerini indirmek isteğe bağlı, komutları [README](README.tr.md#kaynaktan-çalıştırma) içinde. Model yoksa o özelliğin testi atlanır.

## Testler

Ayrı bir test aracı yok, dosyalar doğrudan çalışır:

```powershell
$env:PYTHONUTF8 = 1
python testler/test_islem.py                                    # tek dosya
python testler/sec.py canli                                     # değişikliğine bağlı testleri listeler
Get-ChildItem testler/test_*.py | ForEach-Object { python $_ }  # hepsi
```

`test_uygulama.py`, `test_arsiv.py`, `test_cevir.py`, `test_menu.py`, `test_mockup.py`, `test_muzik.py`, `test_pdf.py`, `test_piksel.py`, `test_tahta.py`, `test_tarama.py`, `test_tasarim.py`, `test_toplu.py`, `test_video.py`, `test_yazdir.py` ve `test_katman.py` bir klasör adı alırsa ekran görüntülerini oraya kaydeder.

GitHub'da testler gruplar hâlinde yan yana çalışır:

- **Her PR'da ve gönderimde** yalnız değişen modülün testleri; birkaç modülün kullandığı ortak dosya değişince onların hepsi. Bağları `testler/sec.py` import satırlarından okur, elle liste tutulmaz. Bağı bilinmeyen bir dosya değişirse hepsi çalışır.
- **Yalnız belge** (`docs/`, `.md`) değişince hiçbiri.
- **Sürümde** (`main`'e giden PR) son sürümden beri değişen modüllerin testleri.
- **Hepsi** yalnız elle: Actions > CI > Run workflow. Modüller arası bir bozulma seçilen testlerde görülmeyebilir; büyük bir değişiklikten sonra bunu çalıştır.

Yeni test dosyası kendiliğinden çalışır; uzun sürüyorsa `sec.py` içindeki `GRUPLAR`'a yerleştir.

## Hangi dosya ne yapıyor?

Kod `tayf/`, testler `testler/` klasöründe. Kökteki `uygulama.py` yalnızca programı başlatır.

| Dosya | İşi |
|---|---|
| `islem.py` | Görüntü işleme. Önizleme ve dışa aktarma aynı yoldan geçer. |
| `uygulama.py`, `parcalar.py`, `pencereler.py`, `onizle.py` | Ana pencere, parçaları ve önizleme |
| `acilis.py` | Tayf başlarken ilk çalışan kısım ve sürümü yazan açılış penceresi; görüntü kitaplıklarını yüklemez. Modüller açılışta değil ilk istenişte yüklenir (`uygulama._sinif`), `test_acilis.py` bakar |
| `menu.py` | Ana menü: modül seçme ve açık işlerin kartları |
| `menuisik.py` | Ana menünün arkasında akan ışığın hesabı |
| `yazdir.py` | Yazdırma penceresi ve kâğıda yerleşimin hesabı; sayfaları önizlemeyle aynı `_onizlenen()` yolundan alır |
| `moduller.py` | Modüllerin adları, dalları ve yerel kanalın adı; hafif kalmalı |
| `simgehalka.py` | Masaüstü simgesinde Ctrl + sağ tıkla açılan modül halkası: ayrı, az bellekli işlem |
| `gecis.py` | Pencere geçişi ve animasyonu, yumuşak tekerlek, panel, menü ve düğme geçişleri, koyu başlık çubuğu |
| `kutucek.py` | Sayı kutularını fareyle çekerek ayarlama; geçmişe yazan işlev `kutucek.ertele` ile çekişin bitmesini bekler |
| `ders.py`, `ayzitders.py` | Dersler penceresi; Ayzıt derslerinin metinleri, örnek ayarları ve uygulama adımları |
| `guncelle.py`, `guncellepencere.py` | Uygulama içinden güncelleme: indirme, doğrulama ve klasörü değiştiren betik; penceresi. Sürüm numarası `CHANGELOG.md`'nin en üstünden okunur |
| `tepsi.py` | Ana menü kapatılınca saatin yanında bekleme; ikinci kez başlatılan Tayf bekleyeni uyandırır |
| `katman.py`, `karisim.py`, `efekt.py`, `kaplama.py`, `isikfirca.py`, `gecisarac.py`, `suzgec.py`, `sinir.py`, `miknatis.py`, `sac.py`, `klonpers.py`, `bukme.py` | Ülgen; belge, katman ve geçmiş altyapısı; karışım modları; katman efektleri, geçiş ve desen kaplama, aç / koyulaştır fırçası; geçiş aracı; değiştirilebilen filtreler; parlaklığa göre karıştırma; mıknatıslı kement; saç kenarı inceltme; perspektifli klon; kukla bükme |
| `klasor.py`, `etiket.py`, `psdoku.py` | Ülgen'in katman klasörleri; renk etiketi, kilit ve katman arama; PSD ve PSB açma |
| `mockup.py`, `mockuppencere.py`, `mockuplar/` | Tasarımı ürüne ve alttaki yüzeye oturtmanın hesabı; penceresi; ürün görselleri (kendimiz çizdik: `docs/mockup/`) |
| `cizim.py` | Tulpar, aynı altyapıyı kullanır |
| `dil.py`, `dil/en.json` | Arayüzün dili: Türkçe yazıların İngilizcesi ve Qt'ye giderken çevrilmesi |
| `egri.py` | Yolun üzerinde yürüme, yola oturan yazı, kalınlığı değişen çizgi ve noktalardan eğri uydurma hesabı |
| `desen.py`, `desenpencere.py` | Desenin döşenmesi, hazır desenler, desen ve sembol kitaplığı; Tulpar'daki kartları ve penceresi |
| `agrenk.py`, `agkart.py` | Ağ geçişinin (gradient mesh) hesabı; Tulpar'daki kartı ve noktaların tuvalde sürüklenmesi |
| `ulgenpanel.py` | Ülgen'in sade Katman menüsü ve satırların açıklamaları, sağ paneldeki açıklamalı düğmeler, resimli Efektler penceresi |
| `cizimpanel.py` | Tulpar'ın sade sağ paneli: Dolgu ve Çizgi kartları, "Diğer ayarlar", alt menülere ayrılan Katman menüsü |
| `yuzey.py`, `eps.py` | Tulpar'da birden çok çalışma yüzeyi ve listesi; çizimi EPS (PostScript) olarak yazma |
| `vektorle.py`, `vektorlepencere.py` | Resmi renklerine ayırıp şekillere çevirme; önizlemeli penceresi |
| `svgal.py` | SVG dosyasını Tulpar'ın düzenlenebilen katmanlarına çevirme; dosyanın dışına ve ağa bakmaz |
| `duzen.py` | Tulpar ve Ulukayın'ın ortak araçları: çoklu seçim, grup, kilit, hizalama, pano, ızgara, cetvel |
| `barkod.py` | Barkodların hesabı, çizimi ve penceresi |
| `slayt.py` | Ulukayın ve Umay'da tam ekran sunum ve sunucu ekranı |
| `cizelge.py` | Tablo ve grafik: çizim, veri penceresi |
| `ikon.py` | Hazır ikonların çizimleri ve seçme penceresi |
| `sayfa.py` | Ulukayın: çok sayfalı belge ve PDF, aynı altyapıyı kullanır |
| `akis.py`, `matbaa.py` | Ulukayın: kutudan kutuya akan yazının bölünmesi; PDF'in CMYK'ye çevrilmesi |
| `pikselciz.py`, `pikselkare.py`, `pikseltablo.py`, `pikselyazi.py`, `pikselfoto.py`, `pikseldonus.py`, `pikselkaro.py`, `pikselfilm.py`, `pikselcesit.py`, `pikselhazir.py`, `pikselarac.py`, `piksel.py` | Mergen: piksel çizim penceresi; animasyon şeridi ve oynatma; sprite tablosu; piksel yazı tipleri; fotoğrafı piksele çevirme; tuvalde döndürme, çokgen ve eğri; karo seti ve harita; çizim videosu; renk çeşitleri; hazır hareketler; büyük araçların hesabı; araçların ve karelerin hesabı, paletler ve dosyası |
| `cevir.py`, `cevirpencere.py`, `cevirresim.py` | Alaz: dosya çevirmenin kendisi, raflı penceresi ve küçük resimler |
| `belgeoku.py`, `belgeyaz.py` | DOCX, HTML, Markdown, düz yazı ve PDF'i belge olarak açma; belgeyi PDF, DOCX, HTML, Markdown, düz yazı yazma |
| `tasarimal.py` | Umay'ın PPTX ve PDF içe aktarması |
| `tasarimmockup.py` | Umay'ın Mockup bölümü: açık sayfa ürünlerin üstünde, küçük resimleri arka planda çizilir |
| `tasarimciz.py`, `tasarim.py`, `tasarimsablon.py` | Umay: tasarım penceresi, `sayfa.py` üstüne kurulu; öğeler, paletler ve boyuta uyarlama; hazır şablonlar |
| `belge_pdf.py`, `pdf.py`, `pdfparola.py` | Bitig: PDF penceresi; PDF'i okuyan, çizen ve yazan motor; açılış parolası |
| `tarama.py`, `taramapencere.py` | Bitig'in belge taraması: köşe bulma, düzeltme ve gölge temizlemenin hesabı; penceresi |
| `tahtaciz.py`, `tahta.py`, `tahtasekil.py`, `tahtakatman.py`, `tahtasvg.py`, `tahtatani.py`, `tahtasunum.py`, `tahtaharita.py` | Akana: beyaz tahta penceresi, hazır şekiller, elle çizilen şekli tanıma, sunum, küçük harita, Tulpar ve Ulukayın katmanına çevirme, SVG açma; öğelerin, elle çizilmiş görünümün ve bağlanan okların hesabı, dosyası |
| `muzik.py`, `muzikparca.py` | Korkut: müzik penceresi ve çizilen parçaları (kanallar, piyano, düzen, mikser) |
| `muzikoto.py`, `otomasyon.py` | Otomasyon ve Denetçiler sekmeleri; eğrilerin, denetçilerin ve formülün hesabı |
| `midigiris.py` | MIDI klavye ve düğmeler (winmm, ek paket yok) |
| `makam.py`, `muzikmakam.py` | Makamların dizileri, koma farkları, seyri; makam penceresi, kendi makamların ve ritimlerin |
| `besteci.py` | Piyano araçları: akor, arpej, ezgi... Nota listesi alır, yenisini döndürür |
| `beste.py`, `motor.py` | Müzik projesi, dosyası ve MIDI; projeyi sese çeviren motor |
| `seshizmet.py` | Motoru pencereden ayrı bir işlemde çalıştırır (`--ses-motoru`); pencere yalnız emir yollar, durumu okur |
| `videociz.py`, `videocizgi.py`, `video.py`, `videoyazi.py`, `videoefekt.py`, `videomf.py` | Tepegöz: video penceresi; önizleme ve zaman çizgisi; projenin karelerinin ve sesinin hesabı, MP4; yazılar, hareketleri ve SRT; klibin rengi, yerleşimi ve geçişler; Windows'un video parçalarıyla (Media Foundation) okuma ve yazma |
| `klip.py`, `muzikses.py` | Ses kliplerinin hesabı (hız, perde, vuruş ve tempo bulma); klip paneli, dalga düzenleyici, mikrofon, Sesler sekmesi |
| `olcum.py`, `muzikolcum.py` | Ses ölçümleri (LUFS, gerçek tepe); Ölçerler sekmesi |
| `derin.py`, `muzikderin.py` | Dalga tablosu, toplamalı, dörtlü FM, tanecikli ve yaylı çalgılar; üstünde sürüklenen resimleri |
| `vst.py`, `muzikeklenti.py` | VST3 eklentileri: her biri kendi işleminde çalışır; arama, menü ve paneli. Testlerde yerine `testler/sahte_eklenti.py` geçer |
| `modul.py`, `muzikmodul.py` | Modüller: kutu kutu bağlanan efekt, kanal ve denetçilerin hesabı; kutuların görünümü, makrolar, saklanan modüller |
| `oneri.py`, `muzikyardim.py` | Korkut'un yardımcıları: şablonlar, desenlerden düzen kurma, geçmişteki adımların adı; notlar, geçmiş, kısayol ve ses ayarı pencereleri |
| `sahne.py`, `muziksahne.py` | Sahne: canlı başlatılan kutular ve çalınanı düzene yazma; Sahne sekmesi. Çalması `motor.py` içindeki `_sahnede` |
| `yapaymuzik.py` | Yapay zekânın açık müziği okuyup değiştirmesi; alan tanımları `yapay.py`, bağlantı `canli.py` |
| `yapaytahta.py` | Yapay zekânın Akana'daki tahtayı okuyup değiştirmesi ve okların yönüne göre dizmesi; alan tanımları `yapay.py`, bağlantı `canli.py` |
| `tabnota.py`, `muziktab.py` | Gitar tabını, harfli piyano notasını, Guitar Pro ve MusicXML dosyasını notaya çevirme; yapıştırma penceresi ve nota dosyası alma |
| `muzikefekt.py` | Mikserin efekt yanı: sürüklenen eğriler, efekt zincirleri |
| `kayitli.py`, `muzikkit.py` | Çok kayıtlı çalgılar (perde ve güç bölgeleri, SF2 ve SFZ okuma); ped ekranı, seslerde arama, saklanan sesler |
| `gercek.py`, `kayitlar/` | Programla gelen gerçek çalgı kayıtları (FLAC) ve hangi notanın nerede olduğu; kaynak ve lisanslar `kayitlar/LISANS.txt` |
| `ses.py`, `calgi.py`, `sesefekt.py` | Ses hesabının temelleri ve ses dosyaları; çalgılar; efektler |
| `calisma.py` | PyQt5'ten önce Microsoft C++ kitaplığının yenisini yükler; onsuz pedalboard Windows'ta çöker |
| `kutuphane.py` | Fotoğraf kütüphanesi |
| `arsiv.py` | Kütüphanenin tarama, benzer bulma ve adlandırma işleri |
| `coklu.py` | Kolaj, HDR, odak birleştirme ve panorama |
| `toplu.py`, `toplupencere.py` | Toplu iş: adımların hesabı ve kayıtlı işler; penceresi. Sırası `uygulama.py` içindeki dışa aktarma kuyruğudur |
| `sablon.py`, `eklenti.py` | Şablonlar; eklenti çalıştırma |
| `arkaplan.py`, `zeka.py` | Arka plan silme; nesne silme ve büyütme |
| `yapay.py`, `canli.py`, `rehber.py` | Yapay zekânın Tayf'ı kullanması için MCP sunucusu; açık pencerede çalışması |
| `bilgi.py` | Yapay zekânın okuduğu, konu konu ve kaynaklı fotoğraf düzenleme bilgisi |
| `komutara.py` | Ctrl+K ile komut arama |
| `halka.py` | İmlecin çevresinde açılan halka menü: Akana'nın kalem halkası ve masaüstündeki modül halkası |
| `yuzen.py` | Seçimin üstünde duran araç çubuğu |
| `dosya.py` | Açma, kaydetme, dışa aktarma |
| `egitim.py` | Uygulama içi eğitim |

Kaydırıcılar takılmasın diye önizleme fotoğrafın küçük bir kopyasında hesaplanır; yakınlaşınca yalnızca görünen bölge tam çözünürlükte işlenir.

## Android uygulaması

`android/` klasöründe, Kotlin ile, ek kitaplık olmadan. Şimdilik Ayzıt, Akana, Umay ve Bitig var.

| Yer | İşi |
|---|---|
| `cekirdek/` | `islem.isle()`'nin karşılığı, ayar dosyası, kırpma. Android'i bilmez; sonucu masaüstüyle karşılaştırılarak denenir |
| `cekirdek/.../tahta/` | `tahta.py`'nin karşılığı: öğeler, oklar, elle çizilmiş görünüm, `.tht` dosyası |
| `cekirdek/.../umay/` | Umay'ın belgesi, hazır malzemesi, efektleri ve düz zemin silmesi. Masaüstündeki Umay'ın uyarlaması değil, yalnız telefon için |
| `uygulama/.../ortak/` | Tema, dil, kaydırıcı, pencere, saklama, paylaşma: yeni modül bunları kullanır |
| `uygulama/.../ayzit/` | Ayzıt'ın ekranı |
| `uygulama/.../akana/` | Akana'nın ekranı; duran öğeler ekran kartında hazır katmanda tutulur |
| `uygulama/.../umay/` | Umay: `Cizer` ekranı da dosyayı da çizer, `Tuval` parmakla düzenleme, `Resimler` filtreli fotoğrafların arka planda hesabı, `Paneller` araçların ayarları |
| `uygulama/.../bitig/` | Bitig: PDF görüntüleyici. Paket yok, Android'in kendi okuyucusu (`Pdf.kt`); arama, seçme ve parola için Android 11 ve güncel sistem parçası gerekir. Okuyucuya yalnız `PdfIs`'in tek iş parçacığından dokunulur. Açılan PDF'in kopyası saklanır, aslına yazılmaz |
| `uygulama/.../ortak/Gelen.kt` | Dışarıdan gelen dosyanın hangi modüle gideceği; yeni modülün dosya türü buraya eklenir |
| `en.json` | Masaüstünün sözlüğünde olmayan telefon yazılarının İngilizcesi |
| `assets/*.onnx` | Kişi ve manzara modelleri derlerken `tayf/model`'den kopyalanır. ONNX Runtime yalnız arm64 için eklenir; öykünücüde `-PtayfAbi=x86_64`. Paketin istediği internet izni `AndroidManifest.xml`'de kaldırılır, geri gelirse `EkranTest` düşer |
| `assets/umay.json` | Elle yazılmaz: hazır boylar, şablonlar ve çıkartmalar; `testler/mobil_umay.py` masaüstündeki `tasarim.py` ve `tasarimsablon.py`'den alır, `mobil_yap.py` yazar |
| `assets/tayf.json`, `assets/akana.json`, `res/drawable/s_*.xml` | Elle yazılmaz: `python testler/mobil_yap.py` ayarları, hazır ayarları, temaları, Akana'nın hazır şekillerini ve simgeleri masaüstünün kodundan alır |

Düzenleme `.duzen.json`, hazır ayar `.tayf` olarak iki tarafta da açılır. Telefonun gösteremediği ayarlar (çekim ışığı, telefonda bulunmayan LUT dosyası) silinmeden taşınır. Akana'nın `.tht` dosyası iki tarafta aynıdır. `islem.py`'de ya da `tahta.py`'de bir hesap değişirse Kotlin'deki karşılığı da değişir, yoksa GitHub'daki Android işi düşer. `tahtatani.py` ve `tahtasekil.py` için de böyledir.

Bilgisayarda Akana'ya eklenen her komut, araç ve ayar telefona da uyarlanır. Listesi `android/karsilik.json`'dadır: `var` telefonda olanlar, `sirada` daha eklenmemiş olanlar, `yok` telefonda gerekmeyenler ve nedeni. Yeni özellik bu listede yoksa `test_mobil.py` düşer.

```powershell
python testler/mobil_yap.py ornek android/build/ornek   # masaüstünün örnek çıktıları
cd android
./gradlew :cekirdek:test :uygulama:testDebugUnitTest :uygulama:assembleDebug
```

## Exe paketleme

Modeller indirilmiş olmalı:

```powershell
pip install pyinstaller
python exe_yap.py
```

Uygulama içinden güncelleme sürümde `Tayf-<numara>-windows.zip` adlı dosyayı arar; içindeki `Tayf` klasörü `dist/Tayf`'tır.

## Kod nasıl yazılıyor?

- Adlar, yorumlar ve arayüz metinleri Türkçe.
- Yeni ya da değişen arayüz metninin İngilizcesi `tayf/dil/en.json` dosyasına eklenir; `python testler/dil_topla.py` eksikleri listeler, `test_dil.py` eksik kalanda düşer. Qt'ye verilen yazılar kendiliğinden çevrilir; `QPainter` ile çizilen ya da belgeye konan yazı `dil.c("...")` ile çevrilir. Metin parçalardan birleştirilmez, bütün cümle f-string olarak yazılır.
- `islem.py`, `coklu.py`, `mockup.py`, `dosya.py`, `toplu.py` ve `arkaplan.py` arayüzü bilmez. Görüntü işlemeyi buraya, düğmeleri pencerelere koy.
- `ses.py`, `calgi.py`, `sesefekt.py`, `olcum.py`, `beste.py`, `piksel.py`, `tahta.py`, `tahtasekil.py`, `tasarim.py`, `tasarimsablon.py`, `video.py`, `videoefekt.py` ve `videomf.py` de öyle. Çalma ve dışa aktarma aynı `Motor.uret()` yolundan geçer.
- Önizleme ve dışa aktarma aynı `islem.isle()` yolundan geçer. İkisi farklı sonuç verirse hatadır.
- Orijinal fotoğrafa asla yazılmaz.
- Uzun işler `Isci` ile arka planda yürür, arayüz donmaz.
- Yeni bir paket eklemeden önce var olanlarla yapılıp yapılamadığına bak.

## Dal ve commit

- `main` üzerinden kısa adlı bir dal aç: `webp-kaydetme`, `kolaj-16-9` gibi.
- Her commit tek bir işi anlatsın.
- PR açmadan önce değişikliğine bağlı testleri çalıştır. Görünen değişikliklere ekran görüntüsü ekle.
- Yol haritasındaki bir iş başlarsa ya da biterse aynı PR'da `docs/yol-haritasi/yol.json` içindeki durumunu (`d`) da güncelle: `simdi`, `bitti`.

Katkın GPL-3.0 ile yayınlanır.
