# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Tayf'ı güncelleme: GitHub'daki son sürüme bakma, indirip doğrulama, eski sürümün yerine koyma. Yalnız kullanıcı isteyince çalışır; penceresi guncellepencere.py.

Çalışan program kendi klasörünü değiştiremez. Yeni sürüm kurulu klasörün yanındaki "<klasör>.yeni" içinde hazırlanır, değiştirmeyi Tayf kapanınca BETIK yapar:
eskisini "<klasör>.eski" yapar, yenisini yerine koyup açar. Yenisi acildi() ile haber vermezse eskisi geri gelir.
Eski sürümler yenisini böyle açar: --kontrol, --guncellendi ve paketteki CHANGELOG.md sonraki sürümlerde de durmalı.
"""
import ctypes
import hashlib
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

SON_SURUM = "https://api.github.com/repos/Armone0/tayf/releases/latest"
INDIRME = "https://github.com/Armone0/tayf/releases/download/"
SAYFA = "https://github.com/Armone0/tayf/releases/latest"
IM = "tayf-guncelleme"  # çalışma klasörünün bizim olduğunu gösteren dosya; bunun olmadığı klasör silinmez
PARCA = 1 << 20
DENEME = 5  # indirme hiç ilerlemeden bu kadar kez koparsa vazgeçilir


class Hata(Exception):
    """Kullanıcıya olduğu gibi gösterilir."""


class Durduruldu(Exception):
    pass


class Surum(NamedTuple):
    no: str
    notlar: str
    url: str
    boy: int
    ozet: str  # sha256


# --- sürüm numarası ---

def surum(kok=None):
    """Değişiklik listesindeki en üst sürüm. Numara başka yere yazılmaz ki sürüm çıkarken unutulmasın."""
    kod = Path(__file__).resolve().parent
    yol = Path(kok) / "CHANGELOG.md" if kok else next(y for y in (kod / "CHANGELOG.md", kod.parent / "CHANGELOG.md") if y.exists())
    with open(yol, encoding="utf-8") as f:
        return next(m[1] for s in f if (m := re.match(r"## \[(\d[\d.]*)\]", s)))


def _sayi(no):
    L = [int(x) for x in no.split(".")]
    while L and not L[-1]:  # 2.32 ile 2.32.0 aynı
        L.pop()
    return L


def yeni_mi(no, simdiki):
    return _sayi(no) > _sayi(simdiki)


# --- ağ ---

def _izinli(url):
    p = urlsplit(url)
    ad = p.hostname or ""
    return p.scheme == "https" and (ad in ("api.github.com", "github.com") or ad.endswith(".githubusercontent.com"))


class _Yonlendirme(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, istek, fp, kod, ileti, baslik, url):
        if not _izinli(url):
            raise Hata("İndirme GitHub dışında bir adrese yönlendirildi, durduruldu.")
        return super().redirect_request(istek, fp, kod, ileti, baslik, url)


def _baglan(url, bas=0):
    """bas: dosyanın kaçıncı baytından başlanacağı. Kimlik ya da kişisel bilgi gönderilmez."""
    if not _izinli(url):
        raise Hata("Güncelleme yalnız GitHub'dan indirilir.")
    guven = ssl.create_default_context()
    guven.verify_flags &= ~ssl.VERIFY_X509_STRICT  # bazı virüs koruyucuların kök sertifikası bu ek kurala uymuyor; imza ve alan adı yine denetlenir
    istek = urllib.request.Request(url, headers={"User-Agent": "Tayf"} | ({"Range": f"bytes={bas}-"} if bas else {}))
    return urllib.request.build_opener(_Yonlendirme, urllib.request.HTTPSHandler(context=guven)).open(istek, timeout=30)


def son_surum():
    try:
        with _baglan(SON_SURUM) as y:
            v = json.loads(y.read(4 * PARCA))
    except urllib.error.HTTPError as e:
        raise Hata(f"GitHub şu an yanıt vermiyor (kod {e.code}). Biraz sonra yeniden dene.") from e
    except (OSError, ValueError) as e:
        raise Hata("GitHub'a bağlanılamadı. İnternet bağlantını denetle.") from e
    return coz(v)


def coz(v):
    """GitHub'ın yanıtından sürüm. Adresi, boyu ya da özeti beklendiği gibi değilse kurulmaz."""
    try:
        etiket = v["tag_name"]
        no = re.fullmatch(r"v?(\d+(?:\.\d+)*)", etiket)[1]
        ad = f"Tayf-{no}-windows.zip"
        d = next((d for d in v["assets"] if d["name"] == ad), None)
        notlar = str(v.get("body") or "")
        if d is None:
            return Surum(no, notlar, "", 0, "")
        ozet = re.fullmatch(r"sha256:([0-9a-f]{64})", d["digest"])[1]
        if d["browser_download_url"] != f"{INDIRME}{etiket}/{ad}" or type(d["size"]) is not int or d["size"] <= 0:
            raise ValueError
        return Surum(no, notlar, d["browser_download_url"], d["size"], ozet)
    except (KeyError, TypeError, ValueError) as e:
        raise Hata("Son sürümün bilgisi okunamadı.") from e


# --- kurulu klasör ---

def klasor():
    """Kurulu Tayf'ın klasörü; kaynaktan çalışırken ya da Windows dışında None."""
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) and sys.platform == "win32" else None


def yeni_yeri(k):
    return k.with_name(k.name + ".yeni")


def eski_yeri(k):
    return k.with_name(k.name + ".eski")


def engel(k):
    """Bu kurulum neden kendiliğinden güncellenemez; engel yoksa boş."""
    if k is None:
        return "Tayf kaynak koddan çalışıyor. Yeni sürümü kendin indirmen gerekir."
    if k == k.parent or not (k / "Tayf.exe").exists():
        return "Tayf'ın klasörü beklendiği gibi değil. Yeni sürümü kendin indirmen gerekir."
    if eski_yeri(k).exists() and not (eski_yeri(k) / "Tayf.exe").exists():
        return f"{eski_yeri(k)} klasörü Tayf'a ait görünmüyor. Adını değiştir ya da başka yere taşı."
    y = yeni_yeri(k)
    if y.exists() and not (y / IM).exists():
        return f"{y} klasörü Tayf'a ait görünmüyor. Adını değiştir ya da başka yere taşı."
    try:
        for yer in (k, k.parent):
            with tempfile.TemporaryFile(dir=yer):
                pass
    except OSError:
        return f"Tayf'ın bu klasöre yazma izni yok: {k.parent}. Yeni sürümü kendin indirmen gerekir."
    return ""


def temizle(k):
    """Yarım kalmış ya da biten güncellemenin çalışma klasörünü siler."""
    y = yeni_yeri(k)
    if (y / IM).exists():
        for x in y.iterdir():
            if x.name != IM:
                shutil.rmtree(x, ignore_errors=True) if x.is_dir() else x.unlink(missing_ok=True)
        shutil.rmtree(y, ignore_errors=True)  # im en son gider: silme yarım kalırsa klasör yine bizim


# --- indirme ve hazırlama ---

def _yer_var(yer, gereken):
    bos = shutil.disk_usage(yer).free
    if bos < gereken:
        raise Hata(f"Diskte yer yetmiyor: {gereken / 1e9:.1f} GB gerekiyor, {bos / 1e9:.1f} GB boş.".replace(".", ","))


def indir(s, hedef, ilerle, dur):
    """Dosyayı indirir; bağlantı koparsa kaldığı yerden sürer. Boyu ya da özeti tutmazsa Hata."""
    ozet, n, bos = hashlib.sha256(), 0, 0
    with open(hedef, "wb") as f:
        while n < s.boy:
            once = n
            try:
                with _baglan(s.url, n) as y:
                    if n and (y.status != 206 or not (y.headers.get("Content-Range") or "").startswith(f"bytes {n}-")):  # sunucu baştan gönderiyor
                        f.seek(0)
                        f.truncate()
                        ozet, n = hashlib.sha256(), 0
                    while b := y.read(PARCA):
                        if dur():
                            raise Durduruldu
                        n += len(b)
                        if n > s.boy:
                            raise Hata("İnen dosyanın boyu tutmuyor. Hiçbir şey kurulmadı.")
                        try:
                            f.write(b)
                        except OSError as e:
                            raise Hata("İndirilen dosya diske yazılamadı. Diskte yer olduğuna bak.") from e
                        ozet.update(b)
                        ilerle(n / s.boy)
            except urllib.error.HTTPError as e:
                if e.code < 500:
                    raise Hata(f"Dosya indirilemedi (kod {e.code}). Biraz sonra yeniden dene.") from e
            except (OSError, http.client.HTTPException):  # bağlantı koptu
                pass
            if n < s.boy:
                bos = 0 if n > once else bos + 1
                if bos >= DENEME:
                    raise Hata("Bağlantı koptu, indirme tamamlanamadı. İnternetini denetleyip yeniden dene.")
                for _ in range(20):
                    if dur():
                        raise Durduruldu
                    time.sleep(BEKLEME / 20)
    if ozet.hexdigest() != s.ozet:
        raise Hata("İnen dosya doğrulanamadı: GitHub'daki özetle aynı değil. Hiçbir şey kurulmadı.")


BEKLEME = 2.0  # kopan bağlantıyı yeniden denemeden önce, saniye


def _cikar(zip_yolu, yer, ilerle, dur):
    with zipfile.ZipFile(zip_yolu) as z:
        L = z.infolist()
        if any(".." in x.filename.split("/") or not x.filename.startswith("Tayf/") for x in L):
            raise Hata("Paketin içi beklendiği gibi değil. Hiçbir şey kurulmadı.")
        toplam, n = sum(x.file_size for x in L), 0
        _yer_var(yer, toplam + 100_000_000)
        for x in L:
            if dur():
                raise Durduruldu
            z.extract(x, yer)
            n += x.file_size
            ilerle(n / max(1, toplam))


def _ortam(k):
    """Başlatılacak programın ortam değişkenleri: bu Tayf'ın klasörünü gösterenler çıkarılır, yoksa yeni sürüm eskisinin kitaplıklarını yükler."""
    ic = str(k).lower()
    d = {a: v for a, v in os.environ.items() if not a.startswith("_PYI") and a != "QT_SCALE_FACTOR" and (a.upper() == "PATH" or not v.lower().startswith(ic + os.sep))}
    return {a: os.pathsep.join(x for x in v.split(os.pathsep) if x.lower() != ic and not x.lower().startswith(ic + os.sep)) if a.upper() == "PATH" else v for a, v in d.items()}


def _baslat(komut, k):
    """Ayrı ve penceresiz işlem. Paketin kitaplık klasörü alt işlemlere geçmesin: geçerse eski klasörün dosyaları açık kalır."""
    if sys.platform != "win32":
        return subprocess.Popen(komut, env=_ortam(k), cwd=k.parent)
    f = ctypes.WinDLL("kernel32").SetDllDirectoryW
    f.argtypes = [ctypes.c_wchar_p]
    f(None)
    try:
        return subprocess.Popen(komut, env=_ortam(k), cwd=k.parent, creationflags=subprocess.CREATE_NO_WINDOW, close_fds=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        if getattr(sys, "frozen", False):
            f(sys._MEIPASS)


def _dene(yeni, k, dur, sure=300):
    """Yeni sürüm bu bilgisayarda çalışıyor mu: kendi denetimi 0 ile bitmeli."""
    p = _baslat([str(yeni / "Tayf.exe"), "--kontrol"], k)
    son = time.monotonic() + sure
    try:
        while p.poll() is None and time.monotonic() < son:
            if dur():
                raise Durduruldu
            time.sleep(0.1)
        if p.returncode != 0:
            raise Hata("Yeni sürüm bu bilgisayarda denendi ama çalışmadı. Hiçbir şey değiştirilmedi.")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def hazirla(s, k, ilerle, dur):
    """İndirir, doğrular, çıkarır ve dener. Kurulu klasöre dokunmaz. ilerle(aşama, 0-1); dur() True olursa Durduruldu."""
    temizle(k)
    y = yeni_yeri(k)
    try:
        _yer_var(k.parent, s.boy * 3)
        y.mkdir(exist_ok=True)
        (y / IM).touch()
        z = y / "tayf.zip"
        indir(s, z, lambda o: ilerle("İndiriliyor", o), dur)
        _cikar(z, y, lambda o: ilerle("Dosyalar çıkarılıyor", o), dur)
        z.unlink()
        try:
            tam = (y / "Tayf" / "Tayf.exe").exists() and surum(y / "Tayf" / "_internal") == s.no
        except (OSError, StopIteration):  # değişiklik listesi yok ya da içinde sürüm yazmıyor
            tam = False
        if not tam:
            raise Hata("Paketin içi beklendiği gibi değil. Hiçbir şey kurulmadı.")
        ilerle("Yeni sürüm deneniyor", None)
        _dene(y / "Tayf", k, dur)
    except BaseException as e:
        temizle(k)
        if isinstance(e, (OSError, zipfile.BadZipFile, StopIteration)):
            raise Hata(f"Güncelleme hazırlanamadı: {e}") from e
        raise


# --- yerine koyma ---

# İşlev adları PowerShell'in kısa adlarıyla çakışmamalı (Ac = Add-Content); kısa ad öne geçer.
# Windows PowerShell 5.1. ASCII kalmalı: BOM'suz dosyada Türkçe harfler bozulur.
BETIK = r"""param([int]$No, [string]$Hedef, [int]$Sure = 180)
$ErrorActionPreference = 'Stop'
$is = "$Hedef.yeni"; $eski = "$Hedef.eski"; $yeni = Join-Path $is 'Tayf'
function Var($ad) { Test-Path -LiteralPath (Join-Path $is $ad) }
function Yaz($ad, $metin) {
    [IO.File]::WriteAllText((Join-Path $is "$ad.gecici"), $metin)
    [IO.File]::Move((Join-Path $is "$ad.gecici"), (Join-Path $is $ad))
}
function Acik {
    @(Get-CimInstance Win32_Process -Filter "Name='Tayf.exe'" | Where-Object {
        $_.ExecutablePath -and $_.ExecutablePath.StartsWith("$Hedef\", [StringComparison]::OrdinalIgnoreCase) })
}
function Tasi($a, $b) {  # virus koruyucu dosyalari kisa sure tutabiliyor
    for ($i = 0; ; $i++) {
        try { [IO.Directory]::Move($a, $b); return }
        catch { if ($i -ge 40) { throw }; Start-Sleep -Milliseconds 500 }
    }
}
function Sil($d) {
    for ($i = 0; (Test-Path -LiteralPath $d); $i++) {
        try { Remove-Item -LiteralPath $d -Recurse -Force }
        catch { if ($i -ge 10) { throw }; Start-Sleep -Milliseconds 500 }
    }
}
function Calistir($klasor, $secenek) {
    $b = New-Object Diagnostics.ProcessStartInfo
    $b.FileName = Join-Path $klasor 'Tayf.exe'
    $b.Arguments = $secenek
    $b.WorkingDirectory = $klasor
    $b.UseShellExecute = $false
    [Diagnostics.Process]::Start($b)
}

$tayf = Get-Process -Id $No -ErrorAction SilentlyContinue
$baska = @(Acik | Where-Object { $_.ProcessId -ne $No -and $_.ParentProcessId -ne $No -and $_.CommandLine -notmatch '--(simge-halkasi|ses-motoru|eklenti)' })
if ($baska.Count) { Yaz 'hazir' 'mesgul'; exit }
Yaz 'hazir' 'tamam'
while ($tayf -and -not $tayf.HasExited) {
    if (Var 'vazgec') { exit }
    Start-Sleep -Milliseconds 200
}
if (-not (Var 'kur')) { exit }

$y = $null; $tasindi = $false; $neden = 'mesgul'
try {
    for ($i = 0; @(Acik).Count; $i++) {
        if ($i -ge 60) { throw 'mesgul' }
        Start-Sleep -Milliseconds 500
    }
    $neden = 'tasinamadi'
    Sil $eski
    Tasi $Hedef $eski
    $tasindi = $true
    Tasi $yeni $Hedef
    # Tayf'in klasorune konmus baska dosyalar yerinde kalsin
    Get-ChildItem -LiteralPath $eski -Force | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Hedef $_.Name)) } |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $Hedef -Recurse -Force }
    $neden = 'acilmadi'
    $y = Calistir $Hedef '--guncellendi'
    $son = (Get-Date).AddSeconds($Sure)
    while (-not (Var 'acildi')) {
        if ($y.HasExited -or (Get-Date) -gt $son) { throw 'acilmadi' }
        Start-Sleep -Milliseconds 200
    }
}
catch {
    $yer = $Hedef; $ayrinti = $_
    try {
        if ($y -and -not $y.HasExited) { & "$env:SystemRoot\System32\taskkill.exe" /PID $y.Id /T /F 2>&1 | Out-Null }
    } catch { }
    if ($tasindi) {
        try {
            if (Test-Path -LiteralPath $Hedef) { Tasi $Hedef (Join-Path $is 'bozuk') }
            Tasi $eski $Hedef
        } catch { $yer = $eski }  # yerine donemedi ama calisir durumda
    }
    try { Yaz 'hata' "${neden}: $ayrinti" } catch { }
    Calistir $yer "--guncellenemedi $neden" | Out-Null
    exit
}
try { Sil $is } catch { }
"""


def betigi_baslat(k, no=None, sure=180):
    """Değiştirmeyi yapacak ayrı işlemi başlatır; o, 'kur' yazılıp bu Tayf kapanana dek bekler."""
    y = yeni_yeri(k)
    for ad in ("hazir", "vazgec", "kur"):
        (y / ad).unlink(missing_ok=True)
    (y / "kur.ps1").write_text(BETIK, encoding="ascii")
    p = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return _baslat([str(p), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(y / "kur.ps1"),
                    "-No", str(no or os.getpid()), "-Hedef", str(k), "-Sure", str(sure)], k)


def betik_durumu(k):
    """'tamam', 'mesgul' ya da daha yazmadıysa boş."""
    try:
        return (yeni_yeri(k) / "hazir").read_text()
    except OSError:
        return ""


def betige_yaz(k, ad):
    (yeni_yeri(k) / ad).touch()


# --- güncellemeden sonraki açılış ---

NEDENLER = {"mesgul": "Tayf'ın klasörünü başka bir program kullanıyordu.", "tasinamadi": "Tayf'ın klasörü değiştirilemedi; başka bir program kullanıyor olabilir.",
            "acilmadi": "Yeni sürüm açılmadı."}


def acilis(argv):
    """Güncellemeden sonra mı açıldı: (oldu mu, neden) ya da None. Seçeneği argv'den çıkarır ki dosya adı sanılmasın."""
    if "--guncellendi" in argv:
        argv.remove("--guncellendi")
        return True, ""
    if "--guncellenemedi" in argv:
        i = argv.index("--guncellenemedi")
        neden = argv[i + 1] if len(argv) > i + 1 else ""
        del argv[i:i + 2]
        return False, NEDENLER.get(neden, "")
    return None


def acildi(k):
    """Pencere ekranda: BETIK bunu görünce eski sürüme dönmez."""
    if k and yeni_yeri(k).exists():
        betige_yaz(k, "acildi")
