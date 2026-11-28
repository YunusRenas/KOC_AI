# Haftalık otomatik görevi kaydeder (kullanıcı bir kez elle çalıştırır).
#   .\dagitim\kur_gorev.ps1            görevi kur / güncelle
#   .\dagitim\kur_gorev.ps1 -Kaldir    görevi sil
# Görev yalnız kullanıcı oturum açıkken çalışır (şifre saklanmaz). Cumartesi 14:00 ve oturum açılışında,
# en çok 18 saat. pythonw.exe ile çalışır: konsol penceresi açılmaz (açık pencereyi kapatmak taramayı
# öldürürdü); ilerleme data_lake/logs/haftalik_gorev_<tarih>.log içindedir.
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
# Konsolsuz yorumlayıcı (aynı venv); yoksa python.exe ile (konsol penceresi açılır, kapatmayın)
$Pythonw = Join-Path (Split-Path -Parent $Python) "pythonw.exe"
if (Test-Path $Pythonw) {
    $Python = $Pythonw
} else {
    Write-Warning "pythonw.exe bulunamadı; görev python.exe ile konsol penceresinde çalışacak (pencereyi kapatmayın)"
}

$Kullanici = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Eylem = New-ScheduledTaskAction -Execute $Python -Argument "-m dagitim.haftalik_gorev" -WorkingDirectory $Backend
# İkinci tetik: oturum açılışı. Tarama yarıda kaldıysa (kapanma) açılışta kaldığı yerden sürer;
# bu hafta zaten tamamsa görev kendisi hemen çıkar (data_lake/haftalik_gorev.son).
$Tetik = @(
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At "14:00"),
    (New-ScheduledTaskTrigger -AtLogOn -User $Kullanici)
)
$Ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable:$false `
    -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 18)
$Yetki = New-ScheduledTaskPrincipal -UserId $Kullanici -LogonType Interactive

Register-ScheduledTask -TaskName $GorevAdi -Action $Eylem -Trigger $Tetik -Settings $Ayar -Principal $Yetki -Force | Out-Null
Write-Host "Görev kaydedildi: $GorevAdi (Cumartesi 14:00 ve oturum açılışında; python: $Python, klasör: $Backend)"
