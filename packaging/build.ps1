# Build the Windows installer: packaging\dist\HomePodLink-Setup-<version>.exe
# Needs: .venv set up as in the README and Inno Setup 6
#   winget install JRSoftware.InnoSetup
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$root = Split-Path $here -Parent
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "No venv at $python - see README" }

$version = (Select-String -Path (Join-Path $root "pyproject.toml") -Pattern '^version\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
Write-Host "Building HomePod Link $version"

& $python -m pip install --quiet "pyinstaller>=6"
if ($LASTEXITCODE) { throw "pip install failed" }

& $python (Join-Path $here "make_icon.py") (Join-Path $here "build\homepod-link.ico")
if ($LASTEXITCODE) { throw "icon failed" }

& $python -m PyInstaller --noconfirm --clean `
    --distpath (Join-Path $here "dist") `
    --workpath (Join-Path $here "build\pyinstaller") `
    (Join-Path $here "homepod-link.spec")
if ($LASTEXITCODE) { throw "PyInstaller failed" }

$iscc = @(
    (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source,
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 not found: winget install JRSoftware.InnoSetup" }

& $iscc "/DAppVersion=$version" (Join-Path $here "installer.iss")
if ($LASTEXITCODE) { throw "Inno Setup failed" }

Write-Host "Done: $(Join-Path $here "dist\HomePodLink-Setup-$version.exe")"
