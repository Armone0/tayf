# Video ve ses bölümü: değerlendirme

> **Güncelleme, 25 Aralık 2026:** ses tarafında karar değişti: müzik modülü (Korkut) yapılıyor, ilk aşaması eklendi. 
>
> **Güncelleme, 28 Aralık 2026:** video modülü de (Tepegöz) yapılıyor. PyAV ya da FFmpeg gerekmedi: Windows'un Media Foundation parçaları sesi de okuyup yazıyor (`tayf/videomf.py`).

Aralık 2026. Henüz kod yok; bu sayfa neyin mümkün olduğunu ve ne getireceğini anlatır. Süreler tek bir bilgisayarda ölçüldü.

## Bugünkü parçalarla ne olur?

| | Bulgu |
|---|---|
| 1080p kareye pozlama, kontrast ve doygunluk uygulama | kare başına yaklaşık 92 ms |
| 1080p H.264 yazma / okuma (OpenCV, Windows'un kendi kodlayıcısı) | kare başına yaklaşık 4 ms / 6 ms |
| 10 saniyelik 30 kare/sn klibi renklendirme | yaklaşık 30 saniye |
| Canlı önizleme | tam boyda olmaz; kare başına 33 ms gerekir. Küçültülmüş görüntüde denenmeli |
| Ses | OpenCV sesi hiç yazmaz: çıkan video sessiz olur |

MP4 (H.264) için Windows'un kendi kodlayıcısı yetti. Başka biçimler denenmedi; onlar için paketten çıkardığımız OpenCV video dosyası (30 MB) gerekebilir.

## Seçenekler

1. **Küçük video araçları:** kısa klibi kesme, Fotoğraf ayarlarını ve LUT'u klibe uygulama, kareyi fotoğraf olarak çıkarma, GIF yapma. Var olan işleme kodunu kullanır. Sesin korunması için [PyAV](https://pypi.org/project/av/) (30 MB) gerekir.
2. **Tam video bölümü:** zaman çizelgesi, geçişler, anahtar kareler, altyazı. Tayf'ın katman ve geçmiş yapısında zaman kavramı yok; ayrı bir uygulama kadar iş.
3. **Ses bölümü:** dalga formu, kesme, ses düzeyi eşitleme, açılma ve kısılma. [soundfile](https://pypi.org/project/soundfile/) ve [sounddevice](https://pypi.org/project/sounddevice/) (birer MB) yeter, ama fotoğraf işiyle ortak kodu yok.

## Öneri

Yalnızca 1. seçenek, o da istek olursa. 2 ve 3 için [DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve) ve [Audacity](https://www.audacityteam.org) gibi ücretsiz programlar var; Tayf'ın bunlara yetişmesi fotoğraf tarafını yıllarca durdurur.
