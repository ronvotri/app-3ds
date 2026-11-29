$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.Windows.Forms
function PickFolder($title) {
    $d = New-Object System.Windows.Forms.FolderBrowserDialog
    $d.Description = $title
    if ($d.ShowDialog() -eq 'OK') { return $d.SelectedPath }
    throw 'No folder selected.'
}
function FindEngine($root) {
    $candidates = @($root)
    $candidates += @(Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue | ForEach-Object {$_.FullName})
    foreach ($p in $candidates) {
        $py = Join-Path $p 'python\python.exe'; $repo = Join-Path $p 'nunif'
        if ((Test-Path -LiteralPath $py) -and (Test-Path -LiteralPath (Join-Path $repo 'iw3'))) {
            return @{python=$py;nunif=$repo}
        }
    }
    return $null
}
function Get-Zip($url,$zip) {
    Write-Host "Downloading $url" -ForegroundColor Cyan
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
    if (!(Test-Path -LiteralPath $zip)) {throw 'Download failed.'}
}
try {
    Write-Host '3DS AI Movie Converter - initial setup (Windows 10/11 x64)' -ForegroundColor Cyan
    Write-Host 'Uses upstream nunif / iw3 and FFmpeg. Downloads may be several GB.'
    Write-Host '1 = Download official nunif installer and FFmpeg; 2 = Use installed nunif; 3 = SBS only (existing Python 3.10+)'
    $mode = Read-Host 'Choose 1, 2 or 3'
    $base = Join-Path $PSScriptRoot 'engine'; $data=Join-Path $PSScriptRoot 'data'; $tools=Join-Path $PSScriptRoot 'tools'
    New-Item -ItemType Directory -Force -Path $base,$data,$tools | Out-Null
    $cfg=@{}
    if ($mode -eq '1') {
        $cfg=FindEngine $base
        if (!$cfg) {
            $zip=Join-Path $base 'nunif-windows.zip'; $dest=Join-Path $base 'nunif-windows'
            Get-Zip 'https://github.com/nagadomi/nunif/releases/download/0.0.0/nunif-windows.zip' $zip
            Expand-Archive -LiteralPath $zip -DestinationPath $dest -Force
            $installer=Get-ChildItem -LiteralPath $dest -Recurse -File -Filter 'install.bat' | Sort-Object {$_.FullName.Length} | Select-Object -First 1
            if (!$installer) {throw 'Official install.bat not found.'}
            Write-Host 'Follow upstream installer prompts. Install Visual C++ Redistributable if required.' -ForegroundColor Yellow
            Push-Location -LiteralPath $installer.Directory.FullName
            try { & cmd.exe /d /c install.bat; if ($LASTEXITCODE -ne 0) {throw 'nunif installation failed.'} } finally {Pop-Location}
            $cfg=FindEngine $installer.Directory.FullName
            if (!$cfg) {throw 'Could not locate installed Python and nunif. Run setup option 2.'}
        }
    } elseif ($mode -eq '2') {
        $p=PickFolder 'Select the installed nunif-windows folder (contains python and nunif)'
        $cfg=FindEngine $p
        if (!$cfg) {throw 'Installed nunif folder not recognized. Select the parent of python and nunif folders.'}
    } elseif ($mode -eq '3') {
        $p=Get-Command python.exe -ErrorAction SilentlyContinue
        if (!$p) {throw 'Install Python 3.10+ from python.org or select option 1.'}
        $cfg=@{python=$p.Source;nunif=''}
    } else {throw 'Choose 1, 2 or 3.'}
    & $cfg.python -c "import sys; assert sys.version_info >= (3,10); print(sys.version)"
    if ($LASTEXITCODE -ne 0) {throw 'Python 3.10+ not available.'}
    if ($cfg.nunif) {
        Push-Location -LiteralPath $cfg.nunif
        try { & $cfg.python -c "import torch; import iw3; print('torch',torch.__version__)"; if ($LASTEXITCODE -ne 0) {throw 'iw3/Torch unavailable. Complete upstream installation first.'} } finally {Pop-Location}
    }
    $ff=Join-Path $tools 'ffmpeg'; $bin=Join-Path $ff 'bin'
    if (!(Test-Path -LiteralPath (Join-Path $bin 'ffmpeg.exe')) -or !(Test-Path -LiteralPath (Join-Path $bin 'ffprobe.exe'))) {
        Write-Host 'FFmpeg: 1 = download automatically (official FFmpeg-Builds ZIP); 2 = choose existing folder containing ffmpeg.exe and ffprobe.exe.'
        $fmode=Read-Host 'Choose 1 or 2'
        if ($fmode -eq '2') { $bin=PickFolder 'Select FFmpeg bin folder' }
        elseif ($fmode -eq '1') {
            $zip=Join-Path $tools 'ffmpeg.zip'; $temp=Join-Path $tools 'ffmpeg-extract'
            Get-Zip 'https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/ffmpeg-n8.1-latest-win64-gpl-8.1.zip' $zip
            Expand-Archive -LiteralPath $zip -DestinationPath $temp -Force
            $exe=Get-ChildItem -LiteralPath $temp -Recurse -File -Filter 'ffmpeg.exe' | Select-Object -First 1
            if (!$exe) {throw 'ffmpeg.exe not found.'}
            New-Item -ItemType Directory -Force -Path $bin | Out-Null
            Copy-Item -LiteralPath $exe.FullName -Destination $bin -Force
            Copy-Item -LiteralPath (Join-Path $exe.Directory.FullName 'ffprobe.exe') -Destination $bin -Force
        } else {throw 'Choose 1 or 2.'}
    }
    $cfg.ffmpeg=Join-Path $bin 'ffmpeg.exe'; $cfg.ffprobe=Join-Path $bin 'ffprobe.exe'
    if (!(Test-Path -LiteralPath $cfg.ffmpeg) -or !(Test-Path -LiteralPath $cfg.ffprobe)) {throw 'FFmpeg/FFprobe missing.'}
    $filters=(& $cfg.ffmpeg -hide_banner -filters 2>&1 | Out-String)
    $encoders=(& $cfg.ffmpeg -hide_banner -encoders 2>&1 | Out-String)
    if ($filters -notmatch '\bsubtitles\b' -or $encoders -notmatch '\blibx264\b') {throw 'FFmpeg build must include libass (subtitles) and libx264.'}
    $cfg | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $data 'config.json') -Encoding UTF8
    Write-Host 'Setup complete. Run START.bat.' -ForegroundColor Green
} catch {Write-Host $_ -ForegroundColor Red; exit 1}
