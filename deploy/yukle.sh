#!/usr/bin/env bash
# Haftalık paketi sunucuda yükler (ana makinede çalışır; ev tarafı gonder.py ssh ile çağırır).
#
# Kullanım:  /srv/kocai/deploy/yukle.sh <paket_adı> [<kod.tar.gz sha256>]      örn. 20261128_0300
#            (pakette kod.tar.gz varsa sha256 zorunludur; ev tarafı gonder.py hesaplayıp verir)
#
# Yerleşim (backend/dagitim/ayar.py başındaki tabloyla aynı): ev tarafı paketi scp ile
# /srv/kocai/veri/gelen/<ad>/ içine kopyalar. Backend konteynerine yalnız /srv/kocai/veri, /veri olarak
# (yazılabilir) bağlıdır: paket konteynerde /veri/gelen/<ad>'dır. deploy/, kod/, kod.gelen/, loglar/, yedek/,
# compose dosyası ve .env bağlı değildir. Güvenlik: veri/ içindeki hiçbir şey ana makinede açılmaz, derlenmez
# ya da çalıştırılmaz; ana makine oraya yazmaz. kod.tar.gz önce kod.gelen/<ad>/ içine kopyalanır, ev tarafının
# verdiği sha256 ile denetlenir ve orada açılır.
#
# Adımlar (önce geri alınabilenler, sonra değişim):
#   1. kod varsa: kod.gelen/<ad>/'a kopyala + sha256 denetimi + aç; kod/ -> kod.eski/, yeni kod -> kod/;
#      deploy dosyaları ve compose kodla eşitlenir; imajlar derlenir. Konteynerler ve canlı veri DEĞİŞMEZ.
#      Hata: önceki kod, deploy dosyaları ve compose geri konur, imajlar önceki koddan yeniden derlenir.
#   2. core değişimi + dosyalar (dagitim.yukle, çalışan konteynerde; yeni kodun migrations klasörü seviye
#      denetimi için konteynerin /tmp'sine kopyalanır). Hata: canlı core ve dosyalar aynen kalır (dagitim.yukle
#      'failed' kaydı yazar); kod varsa 1'deki gibi geri alınır.
#   3. konteynerler: kod varsa backend yeni imajla yeniden oluşturulur (imajı değişmese de: yeni modeller ve
#      dosyalar okunsun), değişen diğer servisler de; eski imajlar silinir. Kod yoksa backend yeniden başlatılır.
#   4. kod varsa: hesap yedeği (yedek.sh --bir-kez), hesap geçişleri (migrate.py --iz hesap), kod onayı
#   5. olay üretimi (dagitim.olay_sonrasi)
#   6. gelen/'de son 2 paket, loglar/'da son 10 günlük kalır
# 1–2'de hata: gönderim kaydı 'failed'; 3–5'te hata: veri yüklendi ama adım eksik kaldı, bu paketin gönderim
# kaydı 'partial' olur ve hangi adımın başarısız olduğu iletiye eklenir (Sistem sayfasında görünür).
# Herhangi bir adım başarısızsa çıkış kodu sıfırdan farklıdır (ev tarafı gönderimi başarısız sayar).
#
# Bağlantı kopmasına dayanıklı: SIGHUP ve SIGPIPE yok sayılır, stdin /dev/null'dır, tüm çıktı
# loglar/yukle_<ad>.log'a yazılır. Ev tarafının zaman aşımı, oturum kapanması ya da ssh kopması yüklemeyi
# yarıda kesmez; betik sonuna kadar sürer. Çıkışta bu çalışmanın günlüğü, bağlantı hâlâ açıksa çağırana da
# basılır (gonder.py kendi günlüğüne yazar).

set -euo pipefail

# Kök, betiğin kendi konumundan türetilir (<kök>/deploy/yukle.sh); gonder.py'deki SUNUCU_DIZIN ile aynı kalır
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERI="$KOK/veri"                  # konteynerde /veri
VERI_ICERDE=/veri
COMPOSE_DOSYASI=compose.sunucu.yml
KILIT="$KOK/.yukle.lock"
KOD_GELEN="$KOK/kod.gelen"        # gelen kod burada denetlenip açılır (konteynere bağlı değil)
LOG_DIZINI="$KOK/loglar"          # yükleme günlükleri (konteynere bağlı değil)
MIGRATIONS_ICERDE=/tmp/kod_migrations
SAKLANAN_PAKET=2
SAKLANAN_LOG=10

ad="${1:-}"
kod_sha="${2:-}"
if [[ ! "$ad" =~ ^[0-9]{8}_[0-9]{4}$ ]] || [[ -n "$kod_sha" && ! "$kod_sha" =~ ^[0-9a-f]{64}$ ]]; then
    echo "Kullanım: $0 <paket_adı>  (YYYYmmdd_HHMM) [<kod.tar.gz sha256, 64 küçük onaltılık>]" >&2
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

# Bağlantı kopmasına karşı (yukarıdaki açıklama). Yok sayılan sinyaller alt süreçlere (docker) de geçer.
trap '' HUP PIPE
mkdir -p "$LOG_DIZINI"
LOG="$LOG_DIZINI/yukle_$ad.log"
touch "$LOG"
log_baslangic="$(stat -c %s "$LOG")"      # aynı paket yeniden yüklenirse yalnız bu çalışmanın kısmı basılır
exec 8>&1                                  # çağıranın çıktısı
exec </dev/null >>"$LOG" 2>&1

paket="$VERI/gelen/$ad"
paket_icerde="$VERI_ICERDE/gelen/$ad"
kod_dizin=""          # kod.gelen/<ad> (çıkışta silinir)
kod_var=0
degisim_yapildi=0     # core değişimi tamam: sonraki hatalar 'partial'
kayit_yazildi=0       # bu çalışmanın hata kaydı yazıldı mı (beklenmeyen çıkışta bir kez yazılsın)

cikis() {
    local kod=$?
    trap - EXIT
    if [[ -n "$kod_dizin" && -d "$kod_dizin" ]]; then
        rm -rf -- "$kod_dizin"
    fi
    if (( kod != 0 )); then
        log "yükleme BAŞARISIZ (çıkış $kod): $ad; günlük: $LOG"
        # set -e ile beklenmedik bir komutta durulduysa da Sistem sayfasında görünsün
        if (( ! kayit_yazildi )); then
            kayit_hata "beklenmeyen_hata: yukle.sh çıkış $kod (günlük: $LOG)" "$degisim_yapildi"
        fi
    fi
    # Bağlantı koptuysa yazma hatası yok sayılır
    tail -c +"$(( log_baslangic + 1 ))" -- "$LOG" >&8 2>/dev/null || true
    exit "$kod"
}
trap cikis EXIT

log "yükleme başlıyor: $ad (kod: $([[ -n "$kod_sha" ]] && echo var || echo yok))"

# Sistem sayfasında görünsün diye gönderim kaydı: değişimden önce yeni 'failed' kaydı, sonra bu paketin
# değişim kaydı 'partial' olur. Backend'e ulaşılamazsa doğrudan veritabanına (db konteyneri) yazılır.
# Hiçbir zaman başarısız dönmez (asıl hatayı örtmesin).
kayit_hata() {
    local ileti="$1" sonra="$2" durum=failed ek=()
    kayit_yazildi=1
    if (( sonra )); then
        ek=(--degisim-sonrasi)
        durum=partial
    fi
    if compose exec -T backend python -m dagitim.yukle "$paket_icerde" --hata "$ileti" "${ek[@]}"; then
        return 0
    fi
    log "uyarı: hata kaydı backend üzerinden yazılamadı; doğrudan veritabanına yazılıyor"
    printf '%s\n' "INSERT INTO hesap.calisma (tur, durum, bitti, mesaj, ayrinti) VALUES ('gonderim', :'durum', now(), left(:'ileti', 1000), jsonb_build_object('paket', :'ad'));" \
        | compose exec -T -e "ILETI=$ileti" -e "DURUM=$durum" -e "AD=$ad" db sh -c \
            'psql -X -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ileti="$ILETI" -v durum="$DURUM" -v ad="$AD"' \
        || log "uyarı: hata kaydı yazılamadı"
    return 0
}

# Değişimden önceki hata: canlı veri ve konteynerler değişmedi
basarisiz() {
    echo "HATA: $1" >&2
    kayit_hata "$1" 0
    exit 1
}

# Değişimden sonraki hata: veri yüklendi, bu adım eksik kaldı (geri alınmaz)
adim_hatasi() {
    echo "HATA: $1 (veri yüklendi; bu adım ve sonrakiler yapılmadı)" >&2
    kayit_hata "$1" 1
    exit 1
}

deploy_degisti=0
yedeklenen=()      # BU turda .eski'si alınan dosyalar (geri_al yalnız bunları geri koyar; eski turların .eski'si dokunulmaz)
ESITLENEN_BETIKLER=(yukle.sh yedek.sh hazirla.sh)
ESITLENEN_DUZ=(Caddyfile)

# kod/deploy/ ve kod/compose.sunucu.yml -> /srv/kocai/deploy ve /srv/kocai (yalnız kod/ değişirdi; eski betik/compose
# yeni kodla çalışmasın). Her dosya önce geçici ada yazılır, sonra mv -f ile değişir: çalışan bash betiği
# artımlı okuduğundan yukle.sh yerinde yazılmaz. Güncellenen yukle.sh bir SONRAKİ gönderimde devreye girer
# (bu çalışma eski betikle sürer). Yalnız içeriği değişen dosyalar yazılır. Önceki sürümler .eski olarak saklanır
# (derleme/değişim hatasında geri konur, başarıda silinir).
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

# Kod, BU turda yedeklenen deploy dosyaları ve compose önceki hâline döner.
# Bir geri koyma başarısız olursa görünür bir hata yazılır, kalanlar yine geri konur; dönüş değeri 1.
geri_al() {
    local p hata=0
    for p in "${yedeklenen[@]}"; do
        if ! mv -f "$p.eski" "$p"; then
            echo "HATA: $p geri konamadı (önceki sürüm $p.eski içinde)" >&2
            hata=1
        fi
    done
    yedeklenen=()
    rm -f -- deploy/*.yeni "$COMPOSE_DOSYASI.yeni"
    rm -rf kod.hatali
    if ! mv kod kod.hatali; then echo "HATA: kod/ kod.hatali'ya taşınamadı" >&2; hata=1; fi
    if [[ -d kod.eski ]] && ! mv kod.eski kod; then echo "HATA: kod.eski geri konamadı" >&2; hata=1; fi
    return "$hata"
}

# Kod yolunda değişimden önceki hata: geri al; derleme başladıysa imaj etiketleri yeni koda ait olabilir,
# önceki koddan yeniden derlenir (katmanlar önbellekte, hızlı). kaydet=0: hata kaydını zaten başkası yazdı.
kodu_geri_al() {
    local ileti="$1" derlendi="$2" kaydet="$3"
    echo "HATA: $ileti; önceki kod, deploy dosyaları ve compose geri konuyor (canlı veri ve konteynerler değişmedi)" >&2
    geri_al || true
    if (( derlendi )) && [[ -d kod ]]; then
        log "imajlar önceki koddan yeniden derleniyor"
        compose build backend web \
            || echo "uyarı: önceki kodun imajları derlenemedi; elle: docker compose -f $COMPOSE_DOSYASI build" >&2
    fi
    if (( kaydet )); then
        kayit_hata "$ileti" 0
    fi
    exit 1
}

# ---------------------------------------------------------------- 0. ön denetim ve paket denetimi

# klasörler var ve KOC_UID'e ait mi (değilse burada durur; düzeltme komutu günlükte)
"$KOK/deploy/hazirla.sh" || basarisiz "hazirla: klasör sahipliği hatalı (düzeltme komutu: $LOG)"

if [[ ! -f "$paket/manifest.json" || ! -f "$paket/core.dump" ]]; then
    basarisiz "paket_eksik: $paket içinde manifest.json ya da core.dump yok"
fi

# ---------------------------------------------------------------- 1. kod: denetim, açma, eşitleme, derleme

if [[ -e "$paket/kod.tar.gz" || -n "$kod_sha" ]]; then
    if [[ -z "$kod_sha" ]]; then
        basarisiz "kod_denetimi: pakette kod.tar.gz var ama sha256 verilmedi"
    fi
    if [[ ! -f "$paket/kod.tar.gz" ]]; then
        basarisiz "kod_denetimi: sha256 verildi ama pakette kod.tar.gz yok"
    fi
    kod_var=1
    kod_dizin="$KOD_GELEN/$ad"
    rm -rf -- "$kod_dizin"
    mkdir -p "$kod_dizin/kod"

    # Kopya üzerinde çalışılır: konteyner veri/ içindeki dosyayı denetimden sonra değiştiremesin
    log "kod arşivi denetleniyor: $kod_dizin"
    cp -- "$paket/kod.tar.gz" "$kod_dizin/kod.tar.gz" || basarisiz "kod_denetimi: kod.tar.gz kopyalanamadı"
    gercek_sha="$(sha256sum "$kod_dizin/kod.tar.gz" | cut -d' ' -f1)"
    if [[ "$gercek_sha" != "$kod_sha" ]]; then
        basarisiz "kod_denetimi: kod.tar.gz sha256 uyuşmuyor (beklenen $kod_sha, gelen $gercek_sha)"
    fi
    tar -xzf "$kod_dizin/kod.tar.gz" -C "$kod_dizin/kod" || basarisiz "kod_denetimi: kod.tar.gz açılamadı"
    if [[ ! -d "$kod_dizin/kod/backend/migrations" ]]; then
        basarisiz "kod_denetimi: kod arşivinde backend/migrations yok"
    fi

    log "yeni kod kod/ klasörüne alınıyor"
    rm -rf kod.eski
    if [[ -d kod ]]; then mv kod kod.eski; fi
    mv "$kod_dizin/kod" kod

    log "deploy dosyaları ve compose kodla eşitleniyor"
    if ! deploy_esitle; then
        kodu_geri_al "deploy_esitleme: deploy dosyaları ya da compose eşitlenemedi" 0 1
    fi

    log "imajlar derleniyor (konteynerler henüz değişmiyor)"
    if ! compose build backend web; then
        kodu_geri_al "derleme: imajlar derlenemedi" 1 1
    fi
fi

# ---------------------------------------------------------------- 2. core değişimi

yukle_argumanlari=("$paket_icerde")
if (( kod_var )); then
    log "yeni kodun migrations klasörü konteynere kopyalanıyor: $MIGRATIONS_ICERDE"
    if ! tar -C kod/backend -cf - migrations | compose exec -T backend sh -c \
            "rm -rf $MIGRATIONS_ICERDE && mkdir -p $MIGRATIONS_ICERDE && tar -xf - -C $MIGRATIONS_ICERDE"; then
        kodu_geri_al "migrations_kopyalama: yeni kodun migrations klasörü konteynere kopyalanamadı" 1 1
    fi
    yukle_argumanlari+=(--migrations "$MIGRATIONS_ICERDE/migrations")
fi

log "core değişimi ve dosyalar: $ad"
if ! compose exec -T backend python -m dagitim.yukle "${yukle_argumanlari[@]}"; then
    # dagitim.yukle kendi 'failed' kaydını yazar (iletisiyle); canlı core ve dosyalar değişmedi
    kayit_yazildi=1
    if (( kod_var )); then
        kodu_geri_al "core_degisimi: dagitim.yukle başarısız" 1 0
    fi
    echo "HATA: core_degisimi: dagitim.yukle başarısız; canlı core ve dosyalar değişmedi" >&2
    exit 1
fi
degisim_yapildi=1

# ---------------------------------------------------------------- 3. konteynerler

if (( kod_var )); then
    log "backend yeni kodla yeniden oluşturuluyor"
    compose up -d --no-deps --force-recreate backend || adim_hatasi "baslatma: backend yeni kodla başlatılamadı"
    log "değişen diğer servisler başlatılıyor"
    compose up -d || adim_hatasi "baslatma: servisler başlatılamadı (compose up -d)"
    if (( deploy_degisti )); then
        # yedek.sh dizin olarak bağlı; çalışan döngü eski betiği bellekte tutar: yeni betik için yeniden oluştur
        compose up -d --no-deps --force-recreate yedek || adim_hatasi "baslatma: yedek servisi yeniden oluşturulamadı"
    fi
    eskileri_sil
    log "kullanılmayan eski imajlar siliniyor"
    docker image prune -f || echo "uyarı: eski imajlar silinemedi (elle: docker image prune -f)" >&2
else
    log "kod değişmedi: backend yeniden başlatılıyor (yeni modeller ve dosyalar okunsun)"
    compose restart backend || adim_hatasi "baslatma: backend yeniden başlatılamadı"
fi

# ---------------------------------------------------------------- 4. hesap geçişleri ve kod onayı

if (( kod_var )); then
    log "hesap yedeği (geçişlerden önce)"
    compose exec -T yedek bash /deploy/yedek.sh --bir-kez \
        || adim_hatasi "hesap_yedegi: yedek alınamadı; hesap geçişleri uygulanmadı, kod onaylanmadı"
    log "hesap geçişleri"
    compose exec -T backend python migrate.py --iz hesap \
        || adim_hatasi "hesap_gecisi: migrate.py --iz hesap başarısız; kod onaylanmadı (bakim.md: Hesap geçişleri)"
    # Kod kuruldu: son_manifest.json kod_commit'i artık bu paketinki (yoksa ev kodu yeniden gönderir)
    compose exec -T backend python -m dagitim.yukle --kod-onayla "$paket_icerde" \
        || adim_hatasi "kod_onayi: son_manifest.json'a kod sürümü yazılamadı (sonraki gönderim kodu yeniden getirir)"
fi

# ---------------------------------------------------------------- 5. olay üretimi

log "olay üretimi"
compose exec -T backend python -m dagitim.olay_sonrasi "$paket_icerde/manifest.json" \
    || adim_hatasi "olay_uretimi: dagitim.olay_sonrasi başarısız"

# ---------------------------------------------------------------- 6. temizlik

# gelen/ içinde son $SAKLANAN_PAKET paket, loglar/ içinde son $SAKLANAN_LOG günlük kalır (adlar tarih sırasıyla)
mapfile -t paketler < <(find "$VERI/gelen" -mindepth 1 -maxdepth 1 -type d -regextype posix-extended \
    -regex '.*/[0-9]{8}_[0-9]{4}' | sort)
fazla=$(( ${#paketler[@]} - SAKLANAN_PAKET ))
for (( i = 0; i < fazla; i++ )); do
    log "eski paket siliniyor: ${paketler[$i]}"
    rm -rf -- "${paketler[$i]}"
done
mapfile -t loglar < <(find "$LOG_DIZINI" -mindepth 1 -maxdepth 1 -type f -name 'yukle_*.log' | sort)
fazla=$(( ${#loglar[@]} - SAKLANAN_LOG ))
for (( i = 0; i < fazla; i++ )); do
    rm -f -- "${loglar[$i]}"
done

log "yükleme tamam: $ad"
