<div align="center">

# Tayf

**Fotoğraf, tasarım, çizim, PDF, müzik ve video tek bir ücretsiz Windows uygulamasında. Hepsi kendi bilgisayarında çalışır.**

[![Windows için indir](https://img.shields.io/badge/Windows_için_indir-E8A33D?style=for-the-badge)](https://github.com/Armone0/tayf/releases/latest)

[![CI](https://github.com/Armone0/tayf/actions/workflows/ci.yml/badge.svg)](https://github.com/Armone0/tayf/actions/workflows/ci.yml)
[![Son sürüm](https://img.shields.io/github/v/release/Armone0/tayf?label=sürüm&color=E8A33D)](https://github.com/Armone0/tayf/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4)
[![Lisans](https://img.shields.io/badge/lisans-GPL--3.0-3DA66B)](LICENSE)

<img src="docs/screenshots/demo.gif" alt="Tayf turu: ana menü, sonra fotoğraf, katman, tasarım, çizim, piksel, beyaz tahta, sayfa, PDF, müzik, dosya çevirme ve video modülleri" width="100%">

[Bütün özellikler](docs/ozellikler.md) · [Yapay zekâyla kullanma](docs/yapay-zeka.md) · [Animasyonlu yol haritası](https://armone0.github.io/tayf/yol-haritasi/) · **[English](README.md)**

</div>

## Neler yapıyor?

Tayf açılınca ana menü ne yapmak istediğini sorar; yalnız seçtiğin modül açılır. **Gönder** düğmesi işini öbür modüllere taşır: fotoğraf Ayzıt'tan Ülgen'e, afiş Ülgen'den Ulukayın'a, şarkı Korkut'tan Tepegöz'e gider.

Arayüz Türkçe ve İngilizce. Tayf, Windows'un diline uyar; dili **Ayarlar > Genel ve Dosyalar > Dil** bölümünden değiştirirsin.

Modüller adını Türk mitolojisinden, destanlarından ve eski metinlerinden alır:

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

<table>
<tr>
<td width="50%"><img src="docs/ekran/duzenle.jpg" alt="Ayzıt: dağ gölü fotoğrafının öncesi ve sonrası yan yana"></td>
<td width="50%"><img src="docs/ekran/studyo.jpg" alt="Ülgen: arka planı silinmiş fincan, şehir ışıklarının üstünde"></td>
</tr>
<tr>
<td><img src="docs/ekran/video.jpg" alt="Tepegöz: göl videosunun üstünde başlık, altta klipler ve müzik"></td>
<td><img src="docs/ekran/tasarim.jpg" alt="Umay: konser afişi, solda hazır tasarımlar"></td>
</tr>
</table>

## Neden Tayf?

- **Dosyaların sende kalır.** Arka plan silme, nesne silme, büyütme ve otomatik maskeler bilgisayarında çalışan yapay zekâ modelleriyle yapılır. Hesap açılmaz, bir şey yüklenmez.
- **Asıl dosyan değişmez.** Fotoğraf ayarları fotoğrafın yanında küçük bir dosyada durur. Bitig, PDF'ini hep yeni dosya olarak kaydeder.
- **Bilinen biçimleri açar.** RAW fotoğraf, PSD, SVG, PPTX, PDF, MIDI ve `.excalidraw`.
- **Ücretsiz ve açık kaynak.** GPL-3.0, paralı sürümü yok.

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

## Teşekkürler ve lisans

Tayf [GPL-3.0](LICENSE) ile lisanslıdır. Kullandığı kitaplıklar, modeller, kayıtlar ve fotoğraflar [teşekkür sayfasında](docs/credits.md) (İngilizce). Kod [Claude Code](https://claude.com/claude-code) yardımıyla yazıldı.
