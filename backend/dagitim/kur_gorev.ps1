# Haftalık otomatik görevi kaydeder (kullanıcı bir kez elle çalıştırır).
#   .\dagitim\kur_gorev.ps1            görevi kur / güncelle
#   .\dagitim\kur_gorev.ps1 -Kaldir    görevi sil
# Görev yalnız kullanıcı oturum açıkken çalışır (şifre saklanmaz). Cumartesi 14:00, en çok 18 saat.
param([switch]$Kaldir)

$ErrorActionPreference = "Stop"
$GorevAdi = "KOC AI haftalik"

if ($Kaldir) {
    Unregister-ScheduledTask -TaskName $GorevAdi -Confirm:$false
    Write-Host "Görev silindi: $GorevAdi"
    return
}

$Backend = Split-Path -Parent $PSScriptRoot
$Python = Join-Path (Split-Path -Parent (Split-Path -Parent $Backend)) ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = Join-Path (Split-Path -Parent $Backend) ".venv\Scripts\python.exe"
}
if (-not (Test-Path $Python)) { throw "venv python bulunamadı: $Python" }

$Eylem = New-ScheduledTaskAction -Execute $Python -Argument "-m dagitim.haftalik_gorev" -WorkingDirectory $Backend
$Tetik = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At "14:00"
$Ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable:$false `
    -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 18)
$Kullanici = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Yetki = New-ScheduledTaskPrincipal -UserId $Kullanici -LogonType Interactive

Register-ScheduledTask -TaskName $GorevAdi -Action $Eylem -Trigger $Tetik -Settings $Ayar -Principal $Yetki -Force | Out-Null
Write-Host "Görev kaydedildi: $GorevAdi (Cumartesi 14:00, python: $Python, klasör: $Backend)"
