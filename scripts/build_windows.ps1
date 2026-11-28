param(
    [Parameter(Mandatory = $true)]
    [string]$LicensePublicKeyPath
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

$publicKey = (Resolve-Path $LicensePublicKeyPath).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    python -m venv .venv
}

& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }
& $python -m pip install -e ".[virtual-camera,build]"
if ($LASTEXITCODE -ne 0) { throw "Project dependency installation failed" }

$appName = "YL-Video-Assistant"
$publicKeyData = "$publicKey;yl_video_assistant"
& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name $appName `
    --paths src `
    --collect-all cv2 `
    --collect-all mediapipe `
    --collect-all pyvirtualcam `
    --add-data $publicKeyData `
    --add-data "src\yl_video_assistant\models\face_landmarker.task;yl_video_assistant\models" `
    src\yl_video_assistant\__main__.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

$bundle = Join-Path $root "dist\$appName"
Copy-Item README.md $bundle
Copy-Item LICENSE $bundle
Copy-Item third_party\NOTICE.md $bundle
Copy-Item third_party\APACHE-2.0.txt $bundle
$zip = Join-Path $root "dist\$appName-windows-x64.zip"
Compress-Archive -Path $bundle -DestinationPath $zip -Force
Write-Output "Windows package created: $zip"
