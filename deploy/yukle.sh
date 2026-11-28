#!/usr/bin/env bash
# Haftalık paketi sunucuda yükler (ana makinede çalışır; ev tarafı gonder.py ssh ile çağırır).
#
# Kullanım:  /srv/kocai/deploy/yukle.sh <paket_adı>      örn. 20261128_0300
#
# Paket ev tarafından scp ile /srv/kocai/gelen/<ad>/ içine kopyalanır. /srv/kocai backend
# konteynerinde /veri olarak bağlı olduğundan paket konteynerde /veri/gelen/<ad>'dır (taşımaya gerek yok).
# Adımlar: core değişimi + dosyalar (dagitim.yukle) -> kod arşivi varsa kod/ yenilenir ve imajlar
# derlenir (yoksa backend yeniden başlatılır) -> olay üretimi (dagitim.olay_sonrasi) -> gelen/'de son 2 paket.
# Herhangi bir adım başarısızsa çıkış kodu sıfırdan farklıdır (ev tarafı gönderimi başarısız sayar).

set -euo pipefail

KOK=/srv/kocai
COMPOSE_DOSYASI=compose.sunucu.yml
VERI_ICERDE=/veri                 # backend konteynerinde $KOK'un bağlandığı yer
SAKLANAN_PAKET=2

ad="${1:-}"
if [[ ! "$ad" =~ ^[0-9]{8}_[0-9]{4}$ ]]; then
    echo "Kullanım: $0 <paket_adı>  (YYYYmmdd_HHMM)" >&2
    exit 2
fi

cd "$KOK"
compose() { docker compose -f "$COMPOSE_DOSYASI" "$@"; }
log() { echo "$(date '+%F %T') $*"; }

paket="gelen/$ad"
if [[ ! -f "$paket/manifest.json" || ! -f "$paket/core.dump" ]]; then
    echo "Paket eksik: $KOK/$paket" >&2
    exit 1
fi

log "core değişimi ve dosyalar: $ad"
compose exec -T backend python -m dagitim.yukle "$VERI_ICERDE/gelen/$ad"

if [[ -f "$paket/kod.tar.gz" ]]; then
    log "kod arşivi açılıyor: kod/"
    yeni_kod="$(mktemp -d "$KOK/kod.yeni.XXXXXX")"
    tar -xzf "$paket/kod.tar.gz" -C "$yeni_kod"
    rm -rf kod.eski
    if [[ -d kod ]]; then mv kod kod.eski; fi
    mv "$yeni_kod" kod

    log "imajlar derleniyor"
    if ! compose build backend web; then
        echo "Derleme başarısız; önceki kod geri konuyor" >&2
        rm -rf kod.hatali
        mv kod kod.hatali
        if [[ -d kod.eski ]]; then mv kod.eski kod; fi
        exit 1
    fi
    compose up -d
    # Kod kuruldu: son_manifest.json kod_commit'i artık bu paketinki (yoksa ev kodu yeniden gönderir)
    compose exec -T backend python -m dagitim.yukle --kod-onayla "$VERI_ICERDE/gelen/$ad"
else
    log "kod değişmedi: backend yeniden başlatılıyor (yeni modeller ve dosyalar okunsun)"
    compose restart backend
fi

log "olay üretimi"
compose exec -T backend python -m dagitim.olay_sonrasi "$VERI_ICERDE/gelen/$ad/manifest.json"

# gelen/ içinde son $SAKLANAN_PAKET paket kalır (adlar tarih sırasıyla sıralanır)
mapfile -t paketler < <(find gelen -mindepth 1 -maxdepth 1 -type d -regextype posix-extended \
    -regex '.*/[0-9]{8}_[0-9]{4}' | sort)
fazla=$(( ${#paketler[@]} - SAKLANAN_PAKET ))
for (( i = 0; i < fazla; i++ )); do
    log "eski paket siliniyor: ${paketler[$i]}"
    rm -rf -- "${paketler[$i]}"
done

log "yükleme tamam: $ad"
