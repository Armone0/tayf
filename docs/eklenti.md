# Eklenti yazmak

Eklenti, Ülgen'de (katmanlar) seçili resim katmanına uygulanan tek dosyalık bir Python süzgecidir. Seçim varsa yalnız seçili yer değişir ve işlem geri alınabilir.

```python
import numpy as np


def uygula(rgb):
    return 255 - rgb
```

- `rgb`: yükseklik x genişlik x 3 boyutunda NumPy `uint8` dizisi (0-255). Saydamlık gelmez, Tayf korur.
- Aynı boyutta bir `uint8` dizi döndür.
- `numpy`, `cv2` ve `PIL` kullanabilirsin. Hazır exe'de başka paketler ve Python'un bazı standart modülleri bulunmayabilir.
- Büyük görüntüde Python döngüsü çok yavaştır, NumPy ya da OpenCV işlemleri kullan. Eklenti çalışırken Tayf bekler; bitmeyen bir döngü Tayf'ı kilitler.

## Eklemek

**Katman > Eklentiler > Eklenti ekle...** ile `.py` dosyasını seç. Dosyanın adı menüde görünür, alt çizgiler boşluk olur. **Örnek eklentiyi ekle** başlangıç için çalışan bir dosya koyar.

## Güvenlik

Eklenti bir programdır, bilgisayarında senin yapabildiğin her şeyi yapabilir. Tayf onu sınırlamaz; ilk çalıştırmada ve dosya her değiştiğinde sorar. Yalnızca yazana güveniyorsan çalıştır.
