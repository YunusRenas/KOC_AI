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
"$KOK/deploy/hazirla.sh"        # klasörler var ve KOC_UID'e ait mi (değilse burada durur)
compose() { docker compose -f "$COMPOSE_DOSYASI" "$@"; }
log() { echo "$(date '+%F %T') $*"; }

# Aynı anda tek yükleme
exec 9>"$KILIT"
if ! flock -n 9; then
    echo "Başka bir yükleme sürüyor" >&2
    exit 1
fi

deploy_degisti=0
yedeklenen=()      # BU turda .eski'si alınan dosyalar (geri_al yalnız bunları geri koyar; eski turların .eski'si dokunulmaz)
ESITLENEN_BETIKLER=(yukle.sh yedek.sh hazirla.sh)
ESITLENEN_DUZ=(Caddyfile)

# kod/deploy/ ve kod/compose.sunucu.yml -> /srv/kocai/deploy ve /srv/kocai (yalnız kod/ değişirdi; eski betik/compose
# yeni kodla çalışmasın). Her dosya önce geçici ada yazılır, sonra mv -f ile değişir: çalışan bash betiği
# artımlı okuduğundan yukle.sh yerinde yazılmaz. Güncellenen yukle.sh bir SONRAKİ gönderimde devreye girer
# (bu çalışma eski betikle sürer). Yalnız içeriği değişen dosyalar yazılır. Önceki sürümler .eski olarak saklanır
# (derleme hatasında geri konur, başarıda silinir).
# `if ! deploy_esitle` içinde set -e çalışmaz: her komut açıkça `|| return 1` ile denetlenir.
deploy_esitle() {
    local f yeni_ad
    mkdir -p deploy || return 1
    for f in "${ESITLENEN_BETIKLER[@]}" "${ESITLENEN_DUZ[@]}"; do
        if [[ ! -f "kod/deploy/$f" ]]; then
            echo "uyarı: kod/deploy/$f yok, atlanıyor" >&2
            continue
        fi
        if [[ -f "deploy/$f" ]] && cmp -s "kod/deploy/$f" "deploy/$f"; then
            continue
        fi
        if [[ -f "deploy/$f" ]]; then
            cp -p "deploy/$f" "deploy/$f.eski" || return 1
            yedeklenen+=("deploy/$f")
        fi
        cp "kod/deploy/$f" "deploy/$f.yeni" || return 1
        if [[ " ${ESITLENEN_BETIKLER[*]} " == *" $f "* ]]; then
            chmod 755 "deploy/$f.yeni" || return 1
        fi
        mv -f "deploy/$f.yeni" "deploy/$f" || return 1
        deploy_degisti=1
    done

    if [[ ! -f kod/compose.sunucu.yml ]]; then
        echo "kod/compose.sunucu.yml yok" >&2
        return 1
    fi
    if [[ -f "$COMPOSE_DOSYASI" ]] && cmp -s kod/compose.sunucu.yml "$COMPOSE_DOSYASI"; then
        return 0
    fi
    yeni_ad="$COMPOSE_DOSYASI.yeni"
    cp kod/compose.sunucu.yml "$yeni_ad" || return 1
    if ! docker compose -f "$yeni_ad" config -q; then
        echo "Yeni compose dosyası geçersiz" >&2
        rm -f "$yeni_ad"
        return 1
    fi
    if [[ -f "$COMPOSE_DOSYASI" ]]; then
        cp -p "$COMPOSE_DOSYASI" "$COMPOSE_DOSYASI.eski" || return 1
        yedeklenen+=("$COMPOSE_DOSYASI")
    fi
    mv -f "$yeni_ad" "$COMPOSE_DOSYASI" || return 1
    deploy_degisti=1
}

# Başarıdan sonra bu turun .eski kopyaları silinir (bir sonraki turda eski kalıntı geri konmasın)
eskileri_sil() {
    local p
    for p in "${yedeklenen[@]}"; do
        rm -f -- "$p.eski"
    done
    yedeklenen=()
}

# Derleme/eşitleme hatasında kod, BU turda yedeklenen deploy dosyaları ve compose önceki hâline döner.
# Bir geri koyma başarısız olursa görünür bir hata yazılır, kalanlar yine geri konur; dönüş değeri 1.
geri_al() {
    local p hata=0
    for p in "${yedeklenen[@]}"; do
        if ! mv -f "$p.eski" "$p"; then
            echo "HATA: $p geri konamadı (önceki sürüm $p.eski içinde)" >&2
            hata=1
        fi
    done
    rm -f -- deploy/*.yeni "$COMPOSE_DOSYASI.yeni"
    rm -rf kod.hatali
    if ! mv kod kod.hatali; then echo "HATA: kod/ kod.hatali'ya taşınamadı" >&2; hata=1; fi
    if [[ -d kod.eski ]] && ! mv kod.eski kod; then echo "HATA: kod.eski geri konamadı" >&2; hata=1; fi
    return "$hata"
}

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

    log "deploy dosyaları ve compose kodla eşitleniyor"
    if ! deploy_esitle; then
        echo "Deploy eşitlemesi başarısız; önceki kod ve dosyalar geri konuyor" >&2
        geri_al || true
        exit 1
    fi

    log "imajlar derleniyor"
    if ! compose build backend web; then
        echo "Derleme başarısız; önceki kod, deploy dosyaları ve compose geri konuyor, konteynerler değiştirilmedi" >&2
        geri_al || true
        exit 1
    fi
    compose up -d
    eskileri_sil
    if (( deploy_degisti )); then
        # yedek.sh dizin olarak bağlı; çalışan döngü eski betiği bellekte tutar: yeni betik için yeniden oluştur
        compose up -d --force-recreate yedek
    fi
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
