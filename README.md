<div align="center">

# Tayf

**Fotoğrafını düzenle, katmanlarla oyna. Hepsi bilgisayarında, internetsiz.**

Lightroom tarzı ışık ve renk düzenleme ile Photoshop tarzı katmanları tek uygulamada birleştiren, Türkçe bir masaüstü fotoğraf düzenleyici.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4)
![Lisans](https://img.shields.io/badge/lisans-GPL--3.0-E8A33D)

<img src="docs/ekran/studyo.jpg" alt="Katman Stüdyosu: arka planı silinmiş bir fincan, uzay fotoğrafının üstünde" width="100%">

</div>

## Neler yapıyor?

### Fotoğraf bölümü

<img src="docs/ekran/duzenle.jpg" alt="Düzenleme ekranı: roket fotoğrafının öncesi ve sonrası yan yana" width="100%">

- **Işık ve renk:** pozlama, kontrast, gölgeler, ton eğrisi, renk karışımı, renklendirme, sis giderme, gren azaltma
- **Bölgesel ayar:** fırça, doğrusal, dairesel ve renge göre maske
- **Onarım:** leke silme, beyaz ayarı damlalığı, otomatik ışık, eğiklik ve perspektif düzeltme
- **Hazır ayarlar:** her biri kendi fotoğrafının üstünde küçük resim olarak görünür
- **Birkaç fotoğrafla:** kolaj, HDR birleştirme, ayar kopyalama, toplu dışa aktarma
- **Dışa aktarma:** JPEG, PNG, 16 bit TIFF; filigran, çerçeve ve "en çok 2 MB olsun" sınırı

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

### Katman Stüdyosu

- **Tek tıkla arka plan silme:** yapay zekâ modeli bilgisayarında çalışır, fotoğrafın hiçbir yere gönderilmez
- Katmanlar, 10 karışım modu, katman maskeleri
- Kement, sihirli değnek, dikdörtgen ve elips seçim
- Fırça, silgi, klon damga, leke silme, yazı, şekiller
- Katmanları koruyan proje dosyası (`.fdk`)

## İndir ve dene

1. **[Tayf-1.0-windows.zip](https://github.com/Armone0/tayf/releases/latest/download/Tayf-1.0-windows.zip)** dosyasını indir. Python gerekmez, arka plan silme modeli içindedir.
2. Zip'i bir klasöre çıkar. Zip'in içinden doğrudan açma.
3. `Tayf.exe`'yi çalıştır. İlk açılışta kısa bir eğitim gelir.

> Windows "bilgisayarınızı korudu" uyarısı gösterebilir, çünkü uygulama dijital olarak imzalı değil. Devam etmek istersen **Ek bilgi > Yine de çalıştır**. İçin rahat etmezse aşağıdaki gibi kaynaktan çalıştırabilirsin.

## Kaynaktan çalıştırma

Windows'ta, Python 3.13 ile denendi.

```powershell
pip install -r requirements.txt
python uygulama.py
```

Arka plan silmek için modeli (179 MB) bir kez indir. Model olmadan uygulamanın geri kalanı çalışır.

```powershell
mkdir model
curl.exe -L -o model/isnet-general-use.onnx https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx
```

<details>
<summary>Testler ve exe paketleme</summary>

```powershell
python test_islem.py
python test_coklu.py
python test_uygulama.py
python test_katman.py
```

Exe için model indirilmiş olmalı:

```powershell
pip install pyinstaller
python exe_yap.py
```

</details>

## Nasıl çalışıyor?

| Dosya | İşi |
|---|---|
| `islem.py` | Görüntü işleme. Önizleme ve dışa aktarma aynı yoldan geçer. |
| `uygulama.py`, `parcalar.py`, `pencereler.py` | Ana pencere ve parçaları |
| `katman.py` | Katman Stüdyosu |
| `coklu.py` | Kolaj ve HDR |
| `arkaplan.py` | Arka plan silme |
| `dosya.py` | Açma, kaydetme, dışa aktarma |
| `egitim.py` | Uygulama içi eğitim |

Kaydırıcılar takılmasın diye önizleme fotoğrafın küçük bir kopyasında hesaplanır; yakınlaşınca yalnızca görünen bölge tam çözünürlükte işlenir.

## Bilinen sınırlar

- RAW açma var, ama henüz gerçek RAW dosyalarıyla sınanmadı.
- HDR yalnızca yapay görüntülerle denendi; çekimler arasında hareket eden şeyler iz bırakabilir.
- PSD dosyalarını açmaz.

## Teşekkürler

[PyQt5](https://www.riverbankcomputing.com/software/pyqt/), [OpenCV](https://opencv.org), [NumPy](https://numpy.org), [Pillow](https://python-pillow.org), [rawpy](https://github.com/letmaik/rawpy), [ONNX Runtime](https://onnxruntime.ai), [rembg](https://github.com/danielgatis/rembg) ve [IS-Net](https://github.com/xuebinqin/DIS).

Ekran görüntülerindeki fotoğraflar: roket (SpaceX, kamu malı), uzay (NASA, Hubble), fincan (Rachel Michetti, CC0), kedi (Stefan van der Walt, CC0).

Kod [Claude Code](https://claude.com/claude-code) yardımıyla yazıldı.

## Lisans

[GPL-3.0](LICENSE)
