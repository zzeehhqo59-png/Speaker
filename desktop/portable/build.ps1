# Builds a self-contained zip using a Python.org runtime, not a custom EXE.
$ErrorActionPreference = "Stop"
$version = "3.13.14"
$root = Join-Path (Get-Location) "portable-build\Speaker-Portable"
$runtime = Join-Path $root "runtime"
$packages = Join-Path $root "packages"
New-Item -ItemType Directory -Force $runtime,$packages | Out-Null
$url = "https://www.python.org/ftp/python/$version/python-$version-embed-amd64.zip"
$archive = Join-Path (Get-Location) "python-embed.zip"
Write-Host "Downloading CPython from python.org: $url"
Invoke-WebRequest -Uri $url -OutFile $archive
Expand-Archive -LiteralPath $archive -DestinationPath $runtime -Force
$signature = Get-AuthenticodeSignature (Join-Path $runtime "python.exe")
Write-Host "Official Python signature: $($signature.Status) / $($signature.SignerCertificate.Subject)"
if ($signature.Status -ne 'Valid') {
    throw "Python interpreter is not Authenticode-signed with a trusted signature; refusing to package."
}
python -m pip install --disable-pip-version-check --no-input --target $packages -r "desktop/requirements.txt"
Copy-Item "desktop/server.py" (Join-Path $root "server.py")
Copy-Item "desktop/portable/START_SPEAKER.cmd" (Join-Path $root "START_SPEAKER.cmd")
Copy-Item "desktop/portable/README_TH.txt" (Join-Path $root "README_TH.txt")
# Embedded Python normally uses an isolated path; add only our packaged dependencies.
Set-Content -Path (Join-Path $runtime "python313._pth") -Value @(
    "python313.zip"
    "."
    "..\packages"
    "import site"
) -Encoding ASCII
& (Join-Path $runtime "python.exe") -c "import numpy, soundcard, psutil; print('Runtime import test passed'); print('NumPy', numpy.__version__)"
if ($LASTEXITCODE -ne 0) { throw "Embedded runtime imports failed." }
& (Join-Path $runtime "python.exe") (Join-Path $root "server.py") --help
if ($LASTEXITCODE -ne 0) { throw "Speaker server failed to launch." }
$zip = Join-Path (Get-Location) "speaker-windows-portable.zip"
Compress-Archive -Path $root -DestinationPath $zip -CompressionLevel Optimal -Force
Write-Host "Done: $zip"
