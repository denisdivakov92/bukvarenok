# Букварёнок — сборка Windows .exe. Запускать НА Windows (PowerShell), из корня репо:
#     powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# Нужен установленный Python 3.11/3.12 (py -0). Результат: dist\Bukvarenok\Bukvarenok.exe
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)   # корень репо

Write-Host "== 1/5 venv ==" -ForegroundColor Cyan
if (-not (Test-Path .venv)) { py -3 -m venv .venv }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements.txt

Write-Host "== 2/5 тяжёлые ресурсы (модель Whisper + ffmpeg.exe) ==" -ForegroundColor Cyan
# модель: small (быстро) или medium (точнее по-русски) — задаётся BUKVA_WHISPER_MODEL
& $py packaging\fetch_bundle.py --ffmpeg

Write-Host "== 3/5 PyInstaller ==" -ForegroundColor Cyan
& $py -m PyInstaller packaging\bukvarenok.spec --noconfirm --clean

Write-Host "== 4/5 самопроверка бандла ==" -ForegroundColor Cyan
& ".\dist\Bukvarenok\Bukvarenok.exe" --selftest
Start-Sleep -Seconds 2
$res = Get-Content ".\dist\Bukvarenok\selftest-result.txt" -ErrorAction SilentlyContinue
Write-Host "selftest: $res"
if ($res -notmatch "^OK") { throw "Самопроверка не прошла" }

Write-Host "== 5/5 готово ==" -ForegroundColor Green
Write-Host "Приложение: dist\Bukvarenok\Bukvarenok.exe"
Write-Host "Можно создать ярлык на рабочем столе, указывающий на этот .exe."
