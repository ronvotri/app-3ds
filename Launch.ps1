$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
try {
    $file=Join-Path $PSScriptRoot 'data\config.json'
    if (!(Test-Path -LiteralPath $file)) {throw 'Run SETUP.bat first.'}
    $cfg=Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json
    if (!(Test-Path -LiteralPath $cfg.python)) {throw 'Python missing. Run SETUP.bat again.'}
    $env:PYTHONUTF8='1'; $env:PYTHONIOENCODING='utf-8'
    # The embedded interpreter uses an isolated ._pth file; explicitly add this app.
    $app=Join-Path $PSScriptRoot 'app.py'
    if ($cfg.nunif) {
        $base=Split-Path -Parent $cfg.nunif
        $env:PATH=(Join-Path $base 'git\cmd')+';'+(Join-Path $base 'python')+';'+(Join-Path $base 'python\Scripts')+';'+$env:PATH
    }
    & $cfg.python -u -c "import sys,os,runpy; p=sys.argv[1]; sys.path.insert(0,os.path.dirname(p)); sys.argv=[p]; runpy.run_path(p,run_name='__main__')" $app
    exit $LASTEXITCODE
} catch {Write-Host $_ -ForegroundColor Red; exit 1}
