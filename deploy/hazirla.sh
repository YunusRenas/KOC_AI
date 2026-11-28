#!/usr/bin/env bash
# Sunucu ön denetimi / ilk kurulum: gerekli klasörleri açar ve sahipliklerini denetler.
# yukle.sh her çalışmada başında çağırır; ilk kurulumda elle de çalıştırılabilir:  /srv/kocai/deploy/hazirla.sh
#
# Backend konteyneri (ve yedek servisi) KOC_UID ile çalışır (.env, varsayılan 1000). veri/ ve yedek/ bu
# kullanıcıya ait değilse konteyner yazamaz (paket yükleme / yedek sessizce başarısız olur): burada
# açık bir iletiyle durulur.

set -euo pipefail

KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$KOK"

mkdir -p veri/gelen veri/data_lake yedek

# .env'den KOC_UID (kaynak olarak yüklenmez: yalnız bu satır okunur)
uid=1000
if [[ -f .env ]]; then
    okunan="$(grep -E '^KOC_UID=' .env | tail -n1 | cut -d= -f2- | tr -d '"'"'"' \r' || true)"
    if [[ -n "$okunan" ]]; then uid="$okunan"; fi
fi

hata=0
for klasor in veri yedek; do
    sahip="$(stat -c %u "$klasor")"
    if [[ "$sahip" != "$uid" ]]; then
        echo "HATA: $KOK/$klasor sahibi uid $sahip, beklenen KOC_UID=$uid." >&2
        echo "      Düzeltme:  sudo chown -R $uid:$uid $KOK/$klasor" >&2
        hata=1
    fi
done
exit "$hata"
