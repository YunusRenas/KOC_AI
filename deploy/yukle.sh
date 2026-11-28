#!/usr/bin/env bash
# Haftalık paketi sunucuda yükler (ana makinede çalışır; ev tarafı gonder.py ssh ile çağırır).
#
# Kullanım:  /srv/kocai/deploy/yukle.sh <paket_adı>      örn. 20261128_0300
#
# Yerleşim (backend/dagitim/ayar.py başındaki tabloyla aynı): ev tarafı paketi scp ile
# /srv/kocai/veri/gelen/<ad>/ içine kopyalar. Backend konteynerine yalnız /srv/kocai/veri, /veri olarak
# bağlıdır: paket konteynerde /veri/gelen/<ad>'dır. deploy/, kod/, yedek/, compose dosyası ve .env bağlı değildir.
#
# Adımlar:
#   1. kod.tar.gz varsa paketin içine (kod_acik/) açılır: yeni kodun migrations klasörü seviye denetimine verilir
#   2. core değişimi + dosyalar (dagitim.yukle)
#   3. kod varsa kod_acik/ -> kod/ (eskisi kod.eski/), imajlar derlenir, up -d, kod onaylanır;
#      derleme başarısızsa önceki kod geri konur, up -d yapılmaz (eski konteynerler çalışmaya devam eder)
#      kod yoksa backend yeniden başlatılır (yeni modeller ve dosyalar okunsun)
#   4. olay üretimi (dagitim.olay_sonrasi)
#   5. gelen/'de son 2 paket kalır
# Herhangi bir adım başarısızsa çıkış kodu sıfırdan farklıdır (ev tarafı gönderimi başarısız sayar).

set -euo pipefail

# Kök, betiğin kendi konumundan türetilir (<kök>/deploy/yukle.sh); gonder.py'deki SUNUCU_DIZIN ile aynı kalır
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERI="$KOK/veri"                  # konteynerde /veri
VERI_ICERDE=/veri
COMPOSE_DOSYASI=compose.sunucu.yml
KILIT="$KOK/.yukle.lock"
SAKLANAN_PAKET=2

ad="${1:-}"
if [[ ! "$ad" =~ ^[0-9]{8}_[0-9]{4}$ ]]; then
    echo "Kullanım: $0 <paket_adı>  (YYYYmmdd_HHMM)" >&2
    exit 2
fi

cd "$KOK"
compose() { docker compose -f "$COMPOSE_DOSYASI" "$@"; }
log() { echo "$(date '+%F %T') $*"; }

# Aynı anda tek yükleme
exec 9>"$KILIT"
if ! flock -n 9; then
    echo "Başka bir yükleme sürüyor" >&2
    exit 1
fi

paket="$VERI/gelen/$ad"
paket_icerde="$VERI_ICERDE/gelen/$ad"
kod_acik=""

temizle() {
    # Başarısız çıkışta (ya da başarıda taşınmamışsa) açılmış kod kalmasın
    if [[ -n "$kod_acik" && -d "$kod_acik" ]]; then
        rm -rf -- "$kod_acik"
    fi
}
trap temizle EXIT

if [[ ! -f "$paket/manifest.json" || ! -f "$paket/core.dump" ]]; then
    echo "Paket eksik: $paket" >&2
    exit 1
fi

yukle_argumanlari=("$paket_icerde")
if [[ -f "$paket/kod.tar.gz" ]]; then
    log "kod arşivi açılıyor: $paket/kod_acik"
    kod_acik="$paket/kod_acik"
    rm -rf -- "$kod_acik"
    mkdir -p "$kod_acik"
    tar -xzf "$paket/kod.tar.gz" -C "$kod_acik"
    if [[ ! -d "$kod_acik/backend/migrations" ]]; then
        echo "Kod arşivinde backend/migrations yok" >&2
        exit 1
    fi
    yukle_argumanlari+=(--migrations "$paket_icerde/kod_acik/backend/migrations")
fi

log "core değişimi ve dosyalar: $ad"
compose exec -T backend python -m dagitim.yukle "${yukle_argumanlari[@]}"

if [[ -n "$kod_acik" ]]; then
    log "yeni kod kod/ klasörüne alınıyor"
    rm -rf kod.eski
    if [[ -d kod ]]; then mv kod kod.eski; fi
    mv "$kod_acik" kod
    kod_acik=""

    log "imajlar derleniyor"
    if ! compose build backend web; then
        echo "Derleme başarısız; önceki kod geri konuyor, konteynerler değiştirilmedi" >&2
        rm -rf kod.hatali
        mv kod kod.hatali
        if [[ -d kod.eski ]]; then mv kod.eski kod; fi
        exit 1
    fi
    compose up -d
    # Kod kuruldu: son_manifest.json kod_commit'i artık bu paketinki (yoksa ev kodu yeniden gönderir)
    compose exec -T backend python -m dagitim.yukle --kod-onayla "$paket_icerde"
else
    log "kod değişmedi: backend yeniden başlatılıyor (yeni modeller ve dosyalar okunsun)"
    compose restart backend
fi

log "olay üretimi"
compose exec -T backend python -m dagitim.olay_sonrasi "$paket_icerde/manifest.json"

# gelen/ içinde son $SAKLANAN_PAKET paket kalır (adlar tarih sırasıyla sıralanır)
mapfile -t paketler < <(find "$VERI/gelen" -mindepth 1 -maxdepth 1 -type d -regextype posix-extended \
    -regex '.*/[0-9]{8}_[0-9]{4}' | sort)
fazla=$(( ${#paketler[@]} - SAKLANAN_PAKET ))
for (( i = 0; i < fazla; i++ )); do
    log "eski paket siliniyor: ${paketler[$i]}"
    rm -rf -- "${paketler[$i]}"
done

log "yükleme tamam: $ad"
