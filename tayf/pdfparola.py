# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""PDF'e açılış parolası koyma: AES-256 (PDF 2.0, 6. sürüm güvenlik). PDFium yalnız parolayı açabiliyor, koyamıyor.

sifrele() yalnız pdf.yaz()'ın verdiği dosyayı bilir: PDFium nesneleri tek tek, sıkıştırılmamış bir çapraz tabloyla yazar.
AES hesabı işletim sisteminindir: Windows'ta bcrypt.dll, ötekilerde OpenSSL.
"""
import ctypes
import ctypes.util
import hashlib
import os
import re
import sys
import unicodedata
from functools import lru_cache

ACIK_METIN = re.compile(rb"\(|<<|<|>>\s*stream\r?\n")
KACIS = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


@lru_cache(maxsize=1)
def _bcrypt():
    b, alg = ctypes.WinDLL("bcrypt"), ctypes.c_void_p()
    b.BCryptSetProperty.argtypes = ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_ulong
    b.BCryptGenerateSymmetricKey.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_ulong,
                                             ctypes.c_ulong)
    b.BCryptEncrypt.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
                                ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.c_ulong)
    b.BCryptDestroyKey.argtypes = (ctypes.c_void_p,)
    kip = "ChainingModeCBC\0".encode("utf-16-le")
    if b.BCryptOpenAlgorithmProvider(ctypes.byref(alg), ctypes.c_wchar_p("AES"), None, 0) or b.BCryptSetProperty(alg, "ChainingMode", kip, len(kip), 0):
        raise OSError("Windows'un şifreleme hizmeti açılamadı.")
    return b, alg


@lru_cache(maxsize=1)
def _openssl():
    ad = ctypes.util.find_library("crypto")
    if not ad:
        raise OSError("Parola koymak için OpenSSL gerekiyor.")
    k = ctypes.CDLL(ad)
    for f in ("EVP_CIPHER_CTX_new", "EVP_aes_128_cbc", "EVP_aes_256_cbc"):
        getattr(k, f).restype = ctypes.c_void_p
    k.EVP_EncryptInit_ex.argtypes = ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p
    k.EVP_EncryptUpdate.argtypes = ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.c_char_p, ctypes.c_int
    k.EVP_CIPHER_CTX_free.argtypes = (ctypes.c_void_p,)
    return k


def aes_cbc(anahtar, iv, veri):
    """AES-CBC, dolgusuz; veri 16 baytın katı olmalı. Anahtar 16 ya da 32 bayt."""
    if len(veri) % 16:
        raise ValueError("AES verisi 16 baytın katı olmalı.")
    if not veri:
        return b""
    cikti = ctypes.create_string_buffer(len(veri))
    if sys.platform == "win32":
        b, alg = _bcrypt()
        k, n = ctypes.c_void_p(), ctypes.c_ulong()
        if b.BCryptGenerateSymmetricKey(alg, ctypes.byref(k), None, 0, anahtar, len(anahtar), 0):
            raise OSError("Şifreleme anahtarı oluşturulamadı.")
        try:
            hata = b.BCryptEncrypt(k, veri, len(veri), None, ctypes.create_string_buffer(iv, 16), 16, cikti, len(veri), ctypes.byref(n), 0)
        finally:
            b.BCryptDestroyKey(k)
        tamam = not hata and n.value == len(veri)
    else:
        k, n = _openssl(), ctypes.c_int()
        c = k.EVP_CIPHER_CTX_new()
        try:
            tamam = (k.EVP_EncryptInit_ex(c, k.EVP_aes_128_cbc() if len(anahtar) == 16 else k.EVP_aes_256_cbc(), None, anahtar, iv) == 1
                     and k.EVP_EncryptUpdate(c, cikti, ctypes.byref(n), veri, len(veri)) == 1 and n.value == len(veri))
        finally:
            k.EVP_CIPHER_CTX_free(c)
    if not tamam:
        raise OSError("Şifreleme yapılamadı.")
    return cikti.raw


def _ozet(parola, tuz, u=b""):
    """Parolanın 6. sürümdeki özeti (ISO 32000-2, algoritma 2.B)."""
    k, i = hashlib.sha256(parola + tuz + u).digest(), 0
    while True:
        e = aes_cbc(k[:16], k[16:32], (parola + k + u) * 64)
        k = (hashlib.sha256, hashlib.sha384, hashlib.sha512)[sum(e[:16]) % 3](e).digest()
        i += 1
        if i >= 64 and e[-1] <= i - 32:
            return k[:32]


def parola_baytlari(parola):
    return unicodedata.normalize("NFKC", parola).encode("utf-8")[:127]


def _sozluk(parola, anahtar):
    """Dosyaya yazılacak /Encrypt sözlüğü. Açan her şeyi yapabilir: sahip parolası da aynıdır."""
    p, sifir = parola_baytlari(parola), bytes(16)
    t = os.urandom(32)
    u = _ozet(p, t[:8]) + t[:16]
    ue = aes_cbc(_ozet(p, t[8:16]), sifir, anahtar)
    o = _ozet(p, t[16:24], u) + t[16:32]
    oe = aes_cbc(_ozet(p, t[24:32], u), sifir, anahtar)
    izin = aes_cbc(anahtar, sifir, (-4).to_bytes(4, "little", signed=True) + b"\xff\xff\xff\xffTadb" + os.urandom(4))
    return (b"<</Filter/Standard/V 5/R 6/Length 256/P -4/EncryptMetadata true/CF<</StdCF<</CFM/AESV3/AuthEvent/DocOpen/Length 32>>>>/StmF/StdCF/StrF/StdCF"
            + b"".join(b"/%s<%s>" % (ad, x.hex().encode()) for ad, x in ((b"U", u), (b"UE", ue), (b"O", o), (b"OE", oe), (b"Perms", izin))) + b">>")


def _yazi(b, i):
    """i'deki parantezli yazının içeriği ve bittiği yer."""
    L, derin, i = bytearray(), 1, i + 1
    while True:
        c = b[i:i + 1]
        if not c:
            raise ValueError("PDF'te kapanmayan yazı var.")
        i += 1
        if c == b"\\":
            m = re.compile(rb"[0-7]{1,3}|\r\n|[\s\S]").match(b, i)
            i, x = m.end(), m[0]
            if x[:1].isdigit() and x[:1] < b"8":
                L.append(int(x, 8) & 255)
            elif x not in (b"\r\n", b"\r", b"\n"):  # satır sonundaki ters bölü yazıya girmez
                L += KACIS.get(x, x)
            continue
        derin += (c == b"(") - (c == b")")
        if not derin:
            return bytes(L), i
        L += c


def sifrele(bayt, parola):
    """pdf.yaz() çıktısı -> yalnız parolayla açılan aynı PDF."""
    if not parola:
        raise ValueError("Parola boş olamaz.")
    anahtar = os.urandom(32)

    def kapat(x):
        iv, dolgu = os.urandom(16), 16 - len(x) % 16
        return iv + aes_cbc(anahtar, iv, x + bytes([dolgu]) * dolgu)

    tablo = int(re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", bayt)[1])
    son = re.compile(rb"trailer\s*<<").search(bayt, tablo)
    if bayt[tablo:tablo + 4] != b"xref" or not son:
        raise ValueError("Bu PDF'e parola konamadı.")
    yerler, i = {}, tablo + 4
    baslik = re.compile(rb"\s*(\d+) (\d+)\s+(?=\d{10} )")
    while m := baslik.match(bayt, i):
        ilk, n, i = int(m[1]), int(m[2]), m.end()
        for j in range(n):
            satir = bayt[i + 20 * j:i + 20 * j + 20]
            if satir[17:18] == b"n":
                yerler[ilk + j] = int(satir[:10]), int(satir[11:16])
        i += 20 * n
    sirali = sorted(yerler.items(), key=lambda y: y[1][0])
    yeni, yeni_yer = [b"%PDF-2.0" + bayt[8:sirali[0][1][0]]], {}
    uzun = len(yeni[0])

    def ekle(x):
        nonlocal uzun
        yeni.append(x)
        uzun += len(x)
    for (no, (bas, nesil)), bit in zip(sirali, [y[0] for _, y in sirali[1:]] + [tablo]):
        yeni_yer[no] = uzun, nesil
        i, L = bas, []
        while m := ACIK_METIN.search(bayt, i, bit):
            L.append(bayt[i:m.start()])
            if m[0] == b"<<":
                L.append(b"<<")
                i = m.end()
            elif m[0] in (b"(", b"<"):
                if m[0] == b"(":
                    x, i = _yazi(bayt, m.start())
                else:
                    i = bayt.index(b">", m.end()) + 1
                    h = re.sub(rb"\s", b"", bayt[m.end():i - 1])
                    x = bytes.fromhex((h + b"0" * (len(h) % 2)).decode())
                L.append(b"<" + kapat(x).hex().encode() + b">")
            else:
                sozluk, k = b"".join(L), bayt.rindex(b"endstream", m.end(), bit)
                boy = re.compile(rb"/Length (\d+)(?! \d+ R)(?=[/>\s])").search(sozluk + b">")
                veri = bayt[m.end():m.end() + int(boy[1])] if boy and m.end() + int(boy[1]) <= k else re.sub(rb"\r?\n\Z", b"", bayt[m.end():k])
                veri = kapat(veri)
                sozluk, n = re.subn(rb"/Length \d+(?: \d+ R)?(?=[/>\s]|$)", b"/Length %d" % len(veri), sozluk, count=1)
                L = [sozluk, b"" if n else b"/Length %d" % len(veri), b">>stream\r\n", veri, b"\r\n"]
                i = k
        ekle(b"".join(L) + bayt[i:bit])
    no = max(yerler) + 1
    yeni_yer[no] = uzun, 0
    ekle(b"%d 0 obj\r\n" % no + _sozluk(parola, anahtar) + b"\r\nendobj\r\n")
    tablo = uzun
    ekle(b"xref\r\n0 %d\r\n" % (no + 1) + b"".join(
        b"%010d %05d n\r\n" % yeni_yer[i] if i in yeni_yer else b"0000000000 65535 f\r\n" for i in range(no + 1)))
    kuyruk = bayt[son.start():bayt.rindex(b"startxref")]
    kuyruk = re.sub(rb"/Size \d+", b"/Size %d/Encrypt %d 0 R" % (no + 1, no), kuyruk, count=1)
    if b"/Encrypt" not in kuyruk:
        raise ValueError("Bu PDF'e parola konamadı.")
    if b"/ID" not in kuyruk:
        kimlik = os.urandom(16).hex().encode()
        kuyruk = kuyruk.replace(b"/Encrypt", b"/ID[<%s><%s>]/Encrypt" % (kimlik, kimlik), 1)
    ekle(kuyruk + b"startxref\r\n%d\r\n%%%%EOF\r\n" % tablo)
    return b"".join(yeni)
