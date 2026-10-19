# KOÇ AI - veri toplamayı başlatır (Transfermarkt ve FotMob iki ayrı pencerede, paralel)
#
# Kullanım (PowerShell'de, backend klasöründen):
#     .\veri_topla.ps1                 tüm ligler
#     .\veri_topla.ps1 BUL1 SRB1       sadece seçilen ligler
#
# Durdurmak: açılan iki pencereyi kapat (veya Ctrl+C).
# Devam etmek: bu scripti tekrar çalıştır. Daha önce indirilen sayfalar
# önbellekten okunur, sadece eksikler indirilir.
# İlerleme: data_lake\logs\ klasöründeki .log dosyaları
#           veya API açıksa http://localhost:8000/api/v2/data/health

$backend = $PSScriptRoot
$python = Join-Path $backend "..\..\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "Python bulunamadı: $python" -ForegroundColor Red
    exit 1
}

$ligler = $args -join " "

foreach ($kaynak in @("tm", "fm")) {
    $baslik = "KOC AI veri toplama - $kaynak"
    $komut = "`$host.UI.RawUI.WindowTitle = '$baslik'; `$env:PYTHONIOENCODING = 'utf-8'; " +
             "& '$python' -m ingest.pipeline haftalik --kaynak $kaynak $ligler; " +
             "Write-Host 'Bitti. Pencereyi kapatabilirsin.'; Read-Host"

    Start-Process powershell -WorkingDirectory $backend -WindowStyle Minimized `
        -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $komut

    Write-Host "Başlatıldı: $baslik" -ForegroundColor Green
}

Write-Host "İlerleme: $backend\data_lake\logs\"
