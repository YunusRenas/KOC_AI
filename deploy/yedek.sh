#!/usr/bin/env bash
# Gece yedeği (postgres:17 imajında, yedek servisi olarak çalışır).
#
# Her gün 03:00'te (TZ=Europe/Istanbul) hesap şemasını (kullanıcılar, oturumlar, sorular, çalışma kayıtları)
# /yedek/hesap_<YYYYmmdd>.dump olarak alır; 7 günden eski yedekleri siler; sonucu hesap.calisma tablosuna
# (tur='yedek', durum ok/failed, mesaj) yazar. core şeması haftalık paketle ev tarafından yeniden yazıldığı
# için burada yedeklenmez.
#
# Bağlantı ortamı (compose verir): PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE.
# Kullanım:  yedek.sh            her gün 03:00'te döner
#            yedek.sh --bir-kez  hemen bir yedek alıp çıkar (elle deneme)

set -uo pipefail

YEDEK_DIZINI="${YEDEK_DIZINI:-/yedek}"
SAKLAMA_GUN=7
SAAT="03:00"

log() { echo "$(date '+%F %T') yedek: $*"; }

# hesap.calisma'ya sonuç yazar; veritabanına ulaşılamıyorsa yalnız günlüğe düşer
kayit_yaz() {
    local durum="$1" mesaj="$2" basladi="$3"
    psql -X -q -v ON_ERROR_STOP=1 -v durum="$durum" -v mesaj="$mesaj" -v basladi="$basladi" <<'SQL' \
        || log "calisma kaydı yazılamadı"
INSERT INTO hesap.calisma (tur, durum, basladi, bitti, mesaj)
VALUES ('yedek', :'durum', :'basladi'::timestamptz, now(), :'mesaj');
SQL
}

yedek_al() {
    local basladi gun dosya gecici boyut silinen hata
    basladi="$(date -Iseconds)"
    gun="$(date +%Y%m%d)"
    dosya="$YEDEK_DIZINI/hesap_${gun}.dump"
    gecici="$YEDEK_DIZINI/.hesap_${gun}.dump.tmp"      # noktalı ad: ev tarafı ls ile yarım dosyayı görmez

    log "başlıyor: $dosya"
    if ! hata="$(pg_dump -n hesap -Fc -f "$gecici" 2>&1)"; then
        rm -f -- "$gecici"
        log "BAŞARISIZ: $hata"
        kayit_yaz failed "pg_dump hatası: ${hata:0:500}" "$basladi"
        return 1
    fi
    mv -f -- "$gecici" "$dosya"
    boyut="$(stat -c %s "$dosya")"

    # Yalnız başarılı yedekten sonra eskiler silinir (yedek bozulduysa eldeki yedekler korunur)
    silinen="$(find "$YEDEK_DIZINI" -maxdepth 1 -type f -name 'hesap_*.dump' -mtime +"$SAKLAMA_GUN" -print -delete | wc -l)"
    log "tamam: $dosya ($boyut bayt), silinen eski yedek: $silinen"
    kayit_yaz ok "hesap_${gun}.dump, ${boyut} bayt, silinen eski yedek: ${silinen}" "$basladi"
}

bekle_03() {
    local simdi hedef
    simdi="$(date +%s)"
    hedef="$(date -d "today $SAAT" +%s)"
    if (( hedef <= simdi )); then
        hedef="$(date -d "tomorrow $SAAT" +%s)"
    fi
    log "sonraki yedek: $(date -d "@$hedef" '+%F %T') ($(( hedef - simdi )) sn sonra)"
    sleep $(( hedef - simdi ))
}

if [[ "${1:-}" == "--bir-kez" ]]; then
    yedek_al
    exit $?
fi

while true; do
    bekle_03
    yedek_al || true        # bir gecenin hatası döngüyü durdurmaz; kayıt failed olarak yazıldı
done
