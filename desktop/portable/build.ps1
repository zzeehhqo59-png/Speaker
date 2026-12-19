# Bundle verified python.org embedded CPython without custom executable or Tkinter.
$ErrorActionPreference = "Stop"
$version = "3.13.14"
$root = Join-Path (Get-Location) "portable-build\Speaker-Portable"
$runtime = Join-Path $root "runtime"
$packages = Join-Path $root "packages"
New-Item -ItemType Directory -Force $runtime,$packages | Out-Null
$url = "https://www.python.org/ftp/python/$version/python-$version-embed-amd64.zip"
$archive = Join-Path (Get-Location) "python-embed.zip"
Invoke-WebRequest -Uri $url -OutFile $archive
Expand-Archive -LiteralPath $archive -DestinationPath $runtime -Force
foreach ($binary in @("python.exe","pythonw.exe")) {
 $signature = Get-AuthenticodeSignature (Join-Path $runtime $binary)
 Write-Host "$binary signature: $($signature.Status) / $($signature.SignerCertificate.Subject)"
 if ($signature.Status -ne 'Valid') { throw "Unsigned/untrusted Python runtime: $binary" }
}
python -m pip install --disable-pip-version-check --no-input --target $packages -r "desktop/requirements.txt"
Copy-Item "desktop/server.py" (Join-Path $root "server.py")
Copy-Item "desktop/gui.py" (Join-Path $root "gui.py")
Copy-Item "desktop/portable/START_SPEAKER.cmd" (Join-Path $root "START_SPEAKER.cmd")
Copy-Item "desktop/portable/README_TH.txt" (Join-Path $root "README_TH.txt")
Set-Content -Path (Join-Path $runtime "python313._pth") -Value @(
 "python313.zip"
 "."
 "..\packages"
 "import site"
) -Encoding ASCII
& (Join-Path $runtime "python.exe") -c "import json,http.server,webbrowser,numpy,soundcard,psutil; print('Browser GUI dependencies passed')"
if ($LASTEXITCODE -ne 0) { throw "Portable dependencies failed." }
& (Join-Path $runtime "python.exe") -m py_compile (Join-Path $root "server.py") (Join-Path $root "gui.py")
if ($LASTEXITCODE -ne 0) { throw "Python compile failed." }
& (Join-Path $runtime "python.exe") (Join-Path $root "server.py") --help
if ($LASTEXITCODE -ne 0) { throw "Speaker server failed." }
$zip = Join-Path (Get-Location) "speaker-windows-portable.zip"
Compress-Archive -Path $root -DestinationPath $zip -CompressionLevel Optimal -Force
Write-Host "Done: $zip"
