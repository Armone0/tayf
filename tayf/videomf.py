# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Windows'un kendi video parçaları (Media Foundation) ile okuma ve MP4 yazma; ek paket istemez. Yalnız Windows'ta içe aktarılır.

Hangi dosyanın açıldığı bilgisayarda kurulu çözücülere bağlıdır: H.264 her Windows'ta, HEVC çoğunda vardır.
Nesneler açıldıkları iş parçacığında kullanılır."""
import ctypes
import threading
import uuid
from ctypes import POINTER, byref, c_int32, c_int64, c_uint32, c_uint64, c_void_p, c_wchar_p

import cv2
import numpy as np

from ses import HIZ

HR = c_int32
_p, _u, _q = c_void_p, c_uint32, c_int64
# arayüzlerin yöntemleri: (tablodaki sırası, aldıkları)
YONTEM = {
    "Release": (2, ()),
    "GetUINT32": (7, (_p, _p)), "GetUINT64": (8, (_p, _p)), "SetUINT32": (21, (_p, _u)), "SetUINT64": (22, (_p, c_uint64)), "SetGUID": (24, (_p, _p)),
    # IMFSample
    "GetSampleTime": (35, (_p,)), "SetSampleTime": (36, (_q,)), "SetSampleDuration": (38, (_q,)), "ConvertToContiguousBuffer": (41, (_p,)), "AddBuffer": (42, (_p,)),
    # IMFMediaBuffer
    "Lock": (3, (_p, _p, _p)), "Unlock": (4, ()), "SetCurrentLength": (6, (_u,)),
    # IMFSourceReader
    "SetStreamSelection": (4, (_u, c_int32)), "GetNativeMediaType": (5, (_u, _u, _p)), "GetCurrentMediaType": (6, (_u, _p)), "SetCurrentMediaType": (7, (_u, _p, _p)),
    "SetCurrentPosition": (8, (_p, _p)), "ReadSample": (9, (_u, _u, _p, _p, _p, _p)), "GetPresentationAttribute": (12, (_u, _p, _p)),
    # IMFSinkWriter
    "AddStream": (3, (_p, _p)), "SetInputMediaType": (4, (_u, _p, _p)), "BeginWriting": (5, ()), "WriteSample": (6, (_u, _p)), "Finalize": (11, ()),
}


def _g(metin):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(metin).bytes_le)


def _bicim(kod):
    """FourCC'den ya da ses biçimi sayısından alt tür kimliği."""
    n = int.from_bytes(kod.encode(), "little") if isinstance(kod, str) else kod
    return _g(f"{n:08x}-0000-0010-8000-00aa00389b71")


VIDEO, SES = _bicim("vids"), _bicim("auds")
TUR, ALT_TUR = _g("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"), _g("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
BOY, KARE_HIZI, PIKSEL_ORANI = _g("1652c33d-d6b2-4012-b834-72030849a37d"), _g("c459a2e8-3d2c-4e44-b132-fee5156c7bb0"), _g("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")
TARAMA, BIT_HIZI, ADIM = _g("e2724bb8-e676-4806-b4b2-a8d6efb44ccd"), _g("20332624-fb0d-4d9e-bd0d-cbf6786c102e"), _g("644b4e48-1e02-4516-b0eb-c01ca9d49ac6")
DONUS, PROFIL = _g("c380465d-2271-428c-9b83-ecea3b4a85c1"), _g("ad76a80b-2d5c-4e0b-b375-64e520137036")
ARALIK, MATRIS = _g("c21b8ee5-b956-4071-8daf-325edf5cab11"), _g("3e23d450-2c75-4d25-a00e-b91670d12327")
KANAL, ORNEK_HIZI, BAYT_HIZI = _g("37e48bf5-645e-4c5b-89de-ada9e29b696a"), _g("5faeeae7-0290-4c31-9e8a-c534f68d9dba"), _g("1aab75c8-cfef-451c-ab95-ac034b8e1731")
BLOK_BAYT, ORNEK_BIT = _g("322de230-9eeb-43bd-ab7a-ff412251541d"), _g("f2deb57f-40fa-4764-aa33-ed4f2d1ff669")
SURE = _g("6c990d33-bb8e-477a-8598-0d5d96fcd88a")
EN_UZUN_ARA = _g("c16eb52b-73a1-476f-8d62-839d6a020652")  # iki anahtar kare arası
B_KARE = _g("8d390aac-dc5c-4200-b57f-814d04babab2")
GELISMIS_CEVIRI, DONANIM = _g("0f81da2c-b537-4672-a8b2-a681b17307a3"), _g("a634a91c-822b-41b9-a494-4de4643612b0")
ILK_VIDEO, ILK_SES, HEPSI, KAYNAK = 0xFFFFFFFC, 0xFFFFFFFD, 0xFFFFFFFE, 0xFFFFFFFF
BITTI, TUR_DEGISTI = 2, 0x20
SANIYE = 10_000_000  # Media Foundation süreyi 100 nanosaniyeyle sayar
HATALAR = {0xC00D36C4: "Bu dosya türü açılamıyor.", 0xC00D5212: "Windows'ta bu videonun çözücüsü yok. HEVC ise Microsoft Store'daki HEVC Video Uzantıları gerekir.",
           0xC00D36B4: "Bu videonun biçimi desteklenmiyor.", 0x80070002: "Dosya bulunamadı.", 0x80070003: "Dosya bulunamadı.", 0x80070020: "Dosyayı başka bir program kullanıyor.",
           0x80070070: "Diskte yer kalmadı."}


class MfHata(OSError):
    pass


def _bak(hr, ne=""):
    if hr < 0:
        kod = hr & 0xFFFFFFFF
        raise MfHata(HATALAR.get(kod, f"Windows videoyu işleyemedi ({ne} 0x{kod:08X})."))


class Nesne:
    """Bir COM nesnesi; bırakılınca kendini serbest bırakır."""

    def __init__(self, p):
        self.p = p

    def __getattr__(self, ad):
        no, tur = YONTEM[ad]
        tablo = ctypes.cast(self.p, POINTER(POINTER(c_void_p)))[0]
        f = ctypes.WINFUNCTYPE(HR, c_void_p, *tur)(tablo[no])

        def cagir(*a, p=self.p):  # self tutulmaz: yoksa nesne kendini tutar, kareler ve açık dosyalar bırakılmaz
            _bak(f(p, *(x.p if isinstance(x, Nesne) else x for x in a)), ad)  # Nesne olarak verilen, çağrı bitene dek yaşar
        self.__dict__[ad] = cagir
        return cagir

    def birak(self):
        if self.p:
            tablo = ctypes.cast(self.p, POINTER(POINTER(c_void_p)))[0]
            ctypes.WINFUNCTYPE(c_uint32, c_void_p)(tablo[2])(self.p)
            self.p = None

    __del__ = birak


class PropVariant(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_uint16), ("bos", ctypes.c_uint16 * 3), ("deger", c_int64), ("fazla", c_int64)]


_plat = _rw = None
_yerel, _kilit = threading.local(), threading.Lock()


def _basla():
    """Her iş parçacığında bir kez COM, programda bir kez Media Foundation."""
    global _plat, _rw
    if not getattr(_yerel, "acik", False):
        ctypes.windll.ole32.CoInitializeEx(None, 0)  # Qt'nin iş parçacığında zaten başka kipte açıktır; hata sayılmaz
        _yerel.acik = True
    with _kilit:
        if _plat is None:
            try:
                plat, rw = ctypes.windll.mfplat, ctypes.windll.mfreadwrite
            except OSError as e:
                raise MfHata("Windows'un medya özellikleri kurulu değil (Windows N sürümünde Medya Özellik Paketi gerekir).") from e
            _bak(plat.MFStartup(0x00020070, 0), "başlatma")
            _plat, _rw = plat, rw


def _yeni(islev, *a):
    p = c_void_p()
    islev.restype = HR
    _bak(islev(*a, byref(p)), islev.__name__)
    return Nesne(p.value)


def _oznitelikler(*ciftler):
    p = c_void_p()  # öbürlerinden farklı: sonuç ilk sırada
    _plat.MFCreateAttributes.restype = HR
    _bak(_plat.MFCreateAttributes(byref(p), c_uint32(4)), "MFCreateAttributes")
    o = Nesne(p.value)
    for a, d in ciftler:
        o.SetUINT32(a, d)
    return o


def _al(yontem, *a):
    p = c_void_p()
    yontem(*a, byref(p))
    return Nesne(p.value) if p.value else None



def _sayi(o, anahtar, yoksa=None, uzun=False):
    d = (c_uint64 if uzun else c_uint32)()
    try:
        (o.GetUINT64 if uzun else o.GetUINT32)(anahtar, byref(d))
    except MfHata:
        return yoksa
    return d.value


def _cift(o, anahtar, yoksa):
    d = _sayi(o, anahtar, None, True)
    return (d >> 32, d & 0xFFFFFFFF) if d is not None else yoksa


def _paket(a, b):
    return a << 32 | b


def _yaz(o, anahtar, deger):
    if isinstance(deger, tuple):
        o.SetUINT64(anahtar, _paket(*deger))
    elif isinstance(deger, int):
        o.SetUINT32(anahtar, deger & 0xFFFFFFFF)
    else:
        o.SetGUID(anahtar, deger)


def _medya_turu(*ciftler):
    t = _yeni(_plat.MFCreateMediaType)
    for a, d in ciftler:
        _yaz(t, a, d)
    return t


def _oku_ac(yol, ceviri):
    _basla()
    oz = _oznitelikler((GELISMIS_CEVIRI, int(ceviri)))
    return _yeni(_rw.MFCreateSourceReaderFromURL, c_wchar_p(str(yol)), c_void_p(oz.p))


class _Akis:
    """Kaynaktan sıradaki örneği okur."""

    def __init__(self, r, no):
        self.r, self.no, self.degisti = r, no, False

    def oku(self):
        """(saniye, bayt dizisi, serbest bırakma işlevi) ya da bitince None."""
        while True:
            gercek, bayrak, zaman, ornek = c_uint32(), c_uint32(), c_int64(), c_void_p()
            self.r.ReadSample(self.no, 0, byref(gercek), byref(bayrak), byref(zaman), byref(ornek))
            o = Nesne(ornek.value) if ornek.value else None
            if bayrak.value & TUR_DEGISTI:
                self.degisti = True
            if o:
                return zaman.value / SANIYE, o
            if bayrak.value & BITTI:
                return None


def _baytlar(ornek, islev):
    """Örneğin belleğini kilitleyip islev(dizi) sonucunu döndürür; dizi yalnız islev içinde geçerlidir."""
    t = _al(ornek.ConvertToContiguousBuffer)
    p, n = c_void_p(), c_uint32()
    t.Lock(byref(p), None, byref(n))
    try:
        return islev(np.ctypeslib.as_array(ctypes.cast(p, POINTER(ctypes.c_uint8)), (n.value,)) if n.value else np.zeros(0, np.uint8))
    finally:
        t.Unlock()


def bilgi(yol):
    """{"en", "boy", "fps", "sure", "ses", "donus"}; en ve boy ekranda göründüğü hâliyle. Görüntüsü olmayan dosyada hata verir."""
    r = _oku_ac(yol, False)
    try:
        t = _al(r.GetNativeMediaType, ILK_VIDEO, 0)
    except MfHata as e:
        raise MfHata("Bu dosyada görüntü yok.") from e
    en, boy = _cift(t, BOY, (0, 0))
    if not en or not boy:
        raise MfHata("Videonun boyu okunamadı.")
    a, b = _cift(t, KARE_HIZI, (30, 1))
    pa, pb = _cift(t, PIKSEL_ORANI, (1, 1))
    if pa and pb and pa != pb:
        en = round(en * pa / pb)
    donus = _sayi(t, DONUS, 0) % 360
    if donus in (90, 270):
        en, boy = boy, en
    v = PropVariant()
    r.GetPresentationAttribute(KAYNAK, SURE, byref(v))
    try:
        ses = bool(_al(r.GetNativeMediaType, ILK_SES, 0))
    except MfHata:
        ses = False
    return {"en": en, "boy": boy, "fps": a / b if a and b else 30.0, "sure": v.deger / SANIYE, "ses": ses, "donus": donus}


class Kareler:
    """Videonun karelerini sırayla, istenen boyda verir; telefonun yan yazdığı dik videoyu Windows çevirir (DONUS 0). ileri() -> (saniye, BGRX dizi)."""

    def __init__(self, yol, b, en, boy):
        self.en, self.boy = en, boy
        self.r = _oku_ac(yol, True)
        self.r.SetStreamSelection(HEPSI, 0)
        self.r.SetStreamSelection(ILK_VIDEO, 1)
        self.r.SetCurrentMediaType(ILK_VIDEO, None, _medya_turu((TUR, VIDEO), (ALT_TUR, _bicim(22)), (BOY, (en, boy)), (PIKSEL_ORANI, (1, 1)), (DONUS, 0)))
        self.akis = _Akis(self.r, ILK_VIDEO)
        self._bicimi_oku()

    def _bicimi_oku(self):
        t = _al(self.r.GetCurrentMediaType, ILK_VIDEO)
        self.gen, self.yuk = _cift(t, BOY, (self.en, self.boy))
        adim = _sayi(t, ADIM, self.gen * 4)
        self.adim = adim - (1 << 32) if adim > 0x7FFFFFFF else adim

    def ileri(self):
        x = self.akis.oku()
        if x is None:
            return None
        if self.akis.degisti:
            self.akis.degisti = False
            self._bicimi_oku()
        im = _baytlar(x[1], self._al)
        return x[0], im

    def _al(self, a):
        im = a[:abs(self.adim) * self.yuk].reshape(self.yuk, -1, 4)[:, :self.gen]
        if self.adim < 0:
            im = im[::-1]
        return im.copy()

    def sar(self, t):
        """t'den önceki anahtar kareye gider."""
        v = PropVariant(vt=20, deger=int(t * SANIYE))
        self.r.SetCurrentPosition(bytes(16), byref(v))

    def kapat(self):
        self.akis = None
        self.r.birak()


def ses_coz(yol, dosya, dur=lambda: False):
    """Videonun sesini stereo, 16 bit, HIZ örnekli ham veri olarak açık dosyaya yazar. Durdurulursa False."""
    r = _oku_ac(yol, False)
    r.SetStreamSelection(HEPSI, 0)
    r.SetStreamSelection(ILK_SES, 1)
    r.SetCurrentMediaType(ILK_SES, None, _medya_turu((TUR, SES), (ALT_TUR, _bicim(1)), (KANAL, 2), (ORNEK_HIZI, HIZ), (ORNEK_BIT, 16), (BLOK_BAYT, 4), (BAYT_HIZI, HIZ * 4)))
    akis, yazilan = _Akis(r, ILK_SES), 0
    while (x := akis.oku()) is not None:
        if dur():
            return False
        bosluk = round(x[0] * HIZ) - yazilan
        if bosluk > HIZ // 50:  # ses videodan geç başlıyor ya da arada kesik var
            dosya.write(bytes(bosluk * 4))
            yazilan += bosluk
        b = _baytlar(x[1], lambda a: a.tobytes())
        dosya.write(b)
        yazilan += len(b) // 4
    return True


def _hd(boy):
    """Renk ölçüsünü yazmayan videoda Windows ve oynatıcılar yüksekliğe bakar: 576'ya kadar BT.601, üstü BT.709. Biz de aynı ölçüyle yazarız."""
    return boy > 576


def _matris(kr, kb):
    """BGR'den sınırlı aralıklı (16-235) YUV'ye."""
    kg = 1 - kr - kb
    y = np.array([kb, kg, kr])
    return np.array([[*y * 219 / 255, 16], [*(np.array([1, 0, 0]) - y) / (2 - 2 * kb) * 224 / 255, 128], [*(np.array([0, 0, 1]) - y) / (2 - 2 * kr) * 224 / 255, 128]], np.float32)


_NV12 = {False: _matris(0.299, 0.114), True: _matris(0.2126, 0.0722)}


def _nv12(im, hedef):
    """BGRX kareyi NV12 olarak hedef diziye yazar."""
    boy, en = im.shape[:2]
    y = cv2.transform(cv2.cvtColor(im, cv2.COLOR_BGRA2BGR), _NV12[_hd(boy)])
    hedef[:en * boy].reshape(boy, en)[:] = y[..., 0]
    hedef[en * boy:].reshape(boy // 2, en)[:] = cv2.resize(y, (en // 2, boy // 2), interpolation=cv2.INTER_AREA)[..., 1:].reshape(boy // 2, en)


class Yazici:
    """MP4: H.264 ya da HEVC görüntü, istenirse AAC ses. Kareler ve ses zaman sırasıyla, iç içe verilir. sik: anahtar kareler sık olur, dosyada gezmek hızlanır."""

    def __init__(self, yol, en, boy, fps, sesli, bit_hizi, hevc=False, sik=False):
        _basla()
        self.hevc, self.sik = hevc, sik
        self.en, self.boy, self.fps, self.kare_no, self.ornek_no = en, boy, fps, 0, 0
        for donanim in (1, 0):  # ekran kartının kodlayıcısı bu boyu almazsa Windows'unki
            try:
                self._ac(yol, sesli, bit_hizi, donanim)
                return
            except MfHata:
                self.kapat()
                if not donanim:
                    raise

    def _ac(self, yol, sesli, bit_hizi, donanim):
        oz = _oznitelikler((DONANIM, donanim))
        self.w = _yeni(_rw.MFCreateSinkWriterFromURL, c_wchar_p(str(yol)), None, c_void_p(oz.p))
        ortak = ((TUR, VIDEO), (BOY, (self.en, self.boy)), (KARE_HIZI, (round(self.fps * 1000), 1000)), (PIKSEL_ORANI, (1, 1)), (TARAMA, 2), (MATRIS, 1 if _hd(self.boy) else 2), (ARALIK, 2))
        self.video = self._akis(_medya_turu(*ortak, (ALT_TUR, _bicim("HEVC" if self.hevc else "H264")), (BIT_HIZI, bit_hizi), (PROFIL, 1 if self.hevc else 100), *([(EN_UZUN_ARA, 10)] if self.sik else ())), _medya_turu(*ortak, (ALT_TUR, _bicim("NV12")), (ADIM, self.en)), _oznitelikler((B_KARE, 0)))  # B karesi olunca görüntü sesten bir kare geç yazılıyor
        ortak = ((TUR, SES), (KANAL, 2), (ORNEK_HIZI, HIZ), (ORNEK_BIT, 16))
        self.ses = self._akis(_medya_turu(*ortak, (ALT_TUR, _bicim(0x1610)), (BAYT_HIZI, 24000)), _medya_turu(*ortak, (ALT_TUR, _bicim(1)), (BLOK_BAYT, 4), (BAYT_HIZI, HIZ * 4))) if sesli else None
        self.w.BeginWriting()

    def _akis(self, cikti, girdi, kodlayici=None):
        no = c_uint32()
        self.w.AddStream(cikti.p, byref(no))
        self.w.SetInputMediaType(no.value, girdi.p, kodlayici and kodlayici.p)
        return no.value

    def _ver(self, akis, bayt, doldur, bas, son):
        t = _yeni(_plat.MFCreateMemoryBuffer, c_uint32(bayt))
        p = c_void_p()
        t.Lock(byref(p), None, None)
        try:
            doldur(np.ctypeslib.as_array(ctypes.cast(p, POINTER(ctypes.c_uint8)), (bayt,)))
        finally:
            t.Unlock()
        t.SetCurrentLength(bayt)
        o = _yeni(_plat.MFCreateSample)
        o.AddBuffer(t.p)
        o.SetSampleTime(bas)
        o.SetSampleDuration(son - bas)
        self.w.WriteSample(akis, o.p)

    def kare(self, im):
        i, self.kare_no = self.kare_no, self.kare_no + 1
        self._ver(self.video, self.en * self.boy * 3 // 2, lambda h: _nv12(im, h), round(i * SANIYE / self.fps), round((i + 1) * SANIYE / self.fps))

    def ses_ver(self, x):
        """x: (n, 2) int16."""
        i, self.ornek_no = self.ornek_no, self.ornek_no + len(x)
        b = np.frombuffer(np.ascontiguousarray(x, "<i2"), np.uint8)
        self._ver(self.ses, len(b), lambda h: np.copyto(h, b), i * SANIYE // HIZ, self.ornek_no * SANIYE // HIZ)

    def bitir(self):
        self.w.Finalize()
        self.kapat()

    def kapat(self):
        if getattr(self, "w", None):
            self.w.birak()
            self.w = None
