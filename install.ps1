# Tayf'ın son sürümünü indirir, doğrular ve yalnızca bu kullanıcı için kurar. Yönetici izni istemez.
#   irm https://raw.githubusercontent.com/Armone0/tayf/main/install.ps1 | iex
# TAYF_KLASOR ve TAYF_KISAYOL ortam değişkenleri kurulum ve kısayol klasörünü değiştirir.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # PowerShell 5.1'de ilerleme çubuğu indirmeyi çok yavaşlatır
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $hedef = if ($env:TAYF_KLASOR) { $env:TAYF_KLASOR } else { Join-Path $env:LOCALAPPDATA 'Programs\Tayf' }
    $kisayol = if ($env:TAYF_KISAYOL) { $env:TAYF_KISAYOL } else { [Environment]::GetFolderPath('Programs') }
    $gecici = Join-Path ([IO.Path]::GetTempPath()) ('tayf-' + [Guid]::NewGuid().ToString('N'))

    if ((Test-Path $hedef) -and (Get-ChildItem $hedef -Force) -and -not (Test-Path (Join-Path $hedef 'Tayf.exe'))) {
        throw "$hedef dolu ve Tayf'a ait görünmüyor. Hiçbir şey değiştirilmedi."
    }
    # --simge-halkasi: masaüstü halkasının arkada bekleyen parçası, aşağıda kendiliğinden kapanıp yeniden başlar
    $acik = Get-CimInstance Win32_Process -Filter "Name='Tayf.exe'" | Where-Object { $_.ExecutablePath -eq (Join-Path $hedef 'Tayf.exe') -and $_.CommandLine -notlike '*--simge-halkasi*' }
    if ($acik) { throw 'Tayf açık. Kapatıp yeniden dene.' }

    New-Item -ItemType Directory $gecici | Out-Null
    try {
        $surum = Invoke-RestMethod 'https://api.github.com/repos/Armone0/tayf/releases/latest' -Headers @{ 'User-Agent' = 'tayf-kurulum' }
        $zip = $surum.assets | Where-Object name -like '*-windows.zip' | Select-Object -First 1
        $ozet = $surum.assets | Where-Object name -eq "$($zip.name).sha256" | Select-Object -First 1
        if (-not $zip -or -not $ozet) { throw 'Sürümde kurulum dosyası ya da doğrulama özeti yok.' }

        Write-Host ("{0} indiriliyor ({1:N0} MB)..." -f $surum.name, ($zip.size / 1MB))
        $dosya = Join-Path $gecici $zip.name
        Invoke-WebRequest $zip.browser_download_url -OutFile $dosya -UseBasicParsing
        $beklenen = ((New-Object Net.WebClient).DownloadString($ozet.browser_download_url).Trim() -split '\s+')[0]
        if ((Get-FileHash $dosya -Algorithm SHA256).Hash -ne $beklenen) { throw 'İndirilen dosya doğrulanamadı. Hiçbir şey kurulmadı.' }

        Write-Host 'Dosya doğrulandı, kuruluyor...'
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($dosya, $gecici)
        $yeni = Join-Path $gecici 'Tayf'
        if (-not (Test-Path (Join-Path $yeni 'Tayf.exe'))) { throw 'Paketin içinde Tayf.exe yok. Hiçbir şey kurulmadı.' }

        New-Item -ItemType Directory (Split-Path $hedef) -Force | Out-Null
        $eski = "$hedef.eski"
        if (Test-Path $eski) { Remove-Item $eski -Recurse -Force }
        $halka = (Start-Process (Join-Path $yeni 'Tayf.exe') '--simge-halkasi kapat' -Wait -PassThru).ExitCode -eq 0
        if (Test-Path $hedef) { Move-Item $hedef $eski }
        try { Move-Item $yeni $hedef }
        catch {
            if (Test-Path $hedef) { Remove-Item $hedef -Recurse -Force }
            if (Test-Path $eski) { Move-Item $eski $hedef }  # yarım kalırsa eski sürüm geri gelir
            throw
        }
        if (Test-Path $eski) { Remove-Item $eski -Recurse -Force }

        $k = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $kisayol 'Tayf.lnk'))
        $k.TargetPath = Join-Path $hedef 'Tayf.exe'
        $k.WorkingDirectory = $hedef
        $k.Save()
        if ($halka) { Start-Process (Join-Path $hedef 'Tayf.exe') '--simge-halkasi' }
        Write-Host "$($surum.name) kuruldu: $hedef"
        Write-Host 'Başlat menüsünde Tayf yazarak açabilirsin.'
    }
    finally { Remove-Item $gecici -Recurse -Force -ErrorAction SilentlyContinue }
}
