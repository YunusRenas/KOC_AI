"""Toplanan anlık görüntüleri (Parquet) temiz core tablolarına yükler.

Kullanım:  python -m ingest.loader BUL1 SRB1
           python -m ingest.loader --hepsi

Adımlar (lig başına):
  1. Transfermarkt kadrosu → core.clubs + core.players (ana kimlik: tm_id)
  2. FotMob kadrosu TM ile eşleştirilir (doğum tarihi + isim) → fotmob_id yazılır;
     eşleşmeyen FotMob oyuncuları tm_id'siz eklenir
  3. Sakatlık geçmişi → core.player_injuries (oyuncu başına yenilenir)
  4. FotMob sezon istatistikleri → core.player_season_stats
  5. is_active / last_seen_date güncellenir
"""

import json
import sys
from datetime import date, timedelta

import pandas as pd
from psycopg2.extras import execute_values

from db import get_connection
from features.injury_types import normalize_injury, severity
from ingest.leagues import BY_KEY, LEAGUES, sync_competitions
from ingest.matching import (
    match_clubs,
    match_players,
    match_players_from_lineups,
    match_players_same_birthday,
    match_players_same_club,
)
from ingest.parquet_store import latest_snapshot, snapshot_path
from ingest.runs import ingest_run


AKTIFLIK_GUN = 45
HAFIF = "HAFIF"          # günlük hafif güncellemenin anlık görüntü anahtarı (lig dosyalarından ayrı)

POZISYON_GRUBU = {
    "Goalkeeper": "Goalkeeper",
    "Centre-Back": "Defender", "Left-Back": "Defender", "Right-Back": "Defender",
    "Defender": "Defender",
    "Defensive Midfield": "Midfield", "Central Midfield": "Midfield",
    "Attacking Midfield": "Midfield", "Left Midfield": "Midfield",
    "Right Midfield": "Midfield", "Midfield": "Midfield",
    "Centre-Forward": "Attack", "Left Winger": "Attack", "Right Winger": "Attack",
    "Second Striker": "Attack", "Attack": "Attack",
}

FOTMOB_GRUBU = {"keepers": "Goalkeeper", "defenders": "Defender",
                "midfielders": "Midfield", "attackers": "Attack"}


def _oku(source, dataset, key):
    yol = latest_snapshot(source, dataset, key)

    if yol is None:
        return None, None

    gun = date.fromisoformat(yol.parent.name.removeprefix("date="))
    return pd.read_parquet(yol), gun


def _deger(x):
    """pandas NaN/NaT → None; numpy sayıları → Python sayıları."""

    if x is None:
        return None

    try:
        if pd.isna(x):
            return None
    except (TypeError, ValueError):
        pass

    if hasattr(x, "item"):
        return x.item()

    return x


def _tarih(x):
    x = _deger(x)

    if x is None:
        return None

    return x if isinstance(x, date) else pd.Timestamp(x).date()


# ---------------- 1. Transfermarkt kadrosu ----------------

def load_tm_squad(cur, key, tm, gun):
    kulupler = tm[["club_tm_id", "club_name"]].drop_duplicates("club_tm_id")

    execute_values(
        cur,
        """
        INSERT INTO core.clubs (tm_id, name, country, competition_key)
        VALUES %s
        ON CONFLICT (tm_id) DO UPDATE SET
            name = EXCLUDED.name, competition_key = EXCLUDED.competition_key, updated_at = now()
        """,
        [(int(r.club_tm_id), r.club_name, BY_KEY[key].country, key) for r in kulupler.itertuples()],
    )

    cur.execute("SELECT tm_id, id FROM core.clubs WHERE tm_id = ANY(%s);",
                ([int(x) for x in kulupler.club_tm_id],))
    kulup_id = dict(cur.fetchall())

    satirlar = []

    for r in tm.drop_duplicates("tm_id").itertuples():
        satirlar.append((
            int(r.tm_id), r.name, _tarih(r.date_of_birth), _deger(r.nationality),
            POZISYON_GRUBU.get(r.sub_position), _deger(r.sub_position), _deger(r.foot),
            _deger(r.height_cm), kulup_id.get(int(r.club_tm_id)), _tarih(r.contract_until),
            _deger(r.market_value_eur), gun,
        ))

    execute_values(
        cur,
        """
        INSERT INTO core.players
            (tm_id, name, date_of_birth, nationality, position, sub_position, foot,
             height_cm, current_club_id, contract_until, market_value_eur, last_seen_date)
        VALUES %s
        ON CONFLICT (tm_id) DO UPDATE SET
            name = EXCLUDED.name,
            date_of_birth = COALESCE(EXCLUDED.date_of_birth, core.players.date_of_birth),
            nationality = COALESCE(EXCLUDED.nationality, core.players.nationality),
            position = COALESCE(EXCLUDED.position, core.players.position),
            sub_position = COALESCE(EXCLUDED.sub_position, core.players.sub_position),
            foot = COALESCE(EXCLUDED.foot, core.players.foot),
            height_cm = COALESCE(EXCLUDED.height_cm, core.players.height_cm),
            current_club_id = EXCLUDED.current_club_id,
            contract_until = EXCLUDED.contract_until,
            market_value_eur = EXCLUDED.market_value_eur,
            last_seen_date = GREATEST(EXCLUDED.last_seen_date, core.players.last_seen_date),
            updated_at = now()
        """,
        satirlar,
    )

    return len(satirlar)


# ---------------- 2. FotMob eşleştirme ----------------

def load_fotmob_squad(cur, key, fm, tm, gun):
    fm = fm.drop_duplicates("fotmob_id")

    kaynak = [{"id": int(r.fotmob_id), "name": r.name, "date_of_birth": _tarih(r.date_of_birth),
               "club": r.team_name} for r in fm.itertuples()]
    hedef = []
    tm_kulup = {}

    if tm is not None:
        for r in tm.drop_duplicates("tm_id").itertuples():
            hedef.append({"id": int(r.tm_id), "name": r.name,
                          "date_of_birth": _tarih(r.date_of_birth), "club": r.club_name})
            tm_kulup[int(r.tm_id)] = int(r.club_tm_id)

    eslesme = match_players(kaynak, hedef)

    # Kulüp eşleştirme (çoğunluk oyu) → core.clubs.fotmob_id
    fm_kulup = {int(r.fotmob_id): int(r.team_fotmob_id) for r in fm.itertuples()}
    kulup_eslesme = match_clubs(eslesme, fm_kulup, tm_kulup)

    # İkinci tur: aynı kulüpte, doğum tarihi kaynaklar arasında kaymış olanlar
    eslesen_tm = {tm_id for tm_id, _ in eslesme.values()}
    kalan_kaynak = [{**k, "club": kulup_eslesme.get(fm_kulup[k["id"]])}
                    for k in kaynak if k["id"] not in eslesme]
    kalan_hedef = [{**h, "club": tm_kulup[h["id"]]} for h in hedef if h["id"] not in eslesen_tm]
    eslesme.update(match_players_same_club(kalan_kaynak, kalan_hedef))

    # Üçüncü tur: aynı kulüp + aynı doğum tarihi, isimleri farklı yazılmış (lakap, çift soyadı)
    eslesen_tm = {tm_id for tm_id, _ in eslesme.values()}
    eslesme.update(match_players_same_birthday(
        [k for k in kalan_kaynak if k["id"] not in eslesme],
        [h for h in kalan_hedef if h["id"] not in eslesen_tm],
    ))

    _eslesmeleri_yaz(cur, kulup_eslesme, eslesme, gun)

    # TM karşılığı bulunamayan FotMob takımları kendi kaydıyla eklenir
    eslesmeyen_takimlar = fm[~fm.team_fotmob_id.isin(list(kulup_eslesme))][
        ["team_fotmob_id", "team_name"]].drop_duplicates("team_fotmob_id")

    for r in eslesmeyen_takimlar.itertuples():
        cur.execute(
            """
            INSERT INTO core.clubs (fotmob_id, name, country, competition_key) VALUES (%s, %s, %s, %s)
            ON CONFLICT (fotmob_id) DO UPDATE SET name = EXCLUDED.name, updated_at = now();
            """,
            (int(r.team_fotmob_id), r.team_name, BY_KEY[key].country, key),
        )

    # Eşleşmeyenler: sadece FotMob kimliğiyle ekle
    cur.execute("SELECT fotmob_id, id FROM core.clubs WHERE fotmob_id = ANY(%s);",
                ([int(x) for x in fm.team_fotmob_id.unique()],))
    fm_kulup_id = dict(cur.fetchall())

    satirlar = []

    for r in fm.itertuples():
        if int(r.fotmob_id) in eslesme:
            continue

        satirlar.append((
            int(r.fotmob_id), r.name, _tarih(r.date_of_birth), _deger(r.country),
            FOTMOB_GRUBU.get(r.position_group), _deger(r.height_cm),
            fm_kulup_id.get(int(r.team_fotmob_id)), _deger(r.market_value_eur), gun,
        ))

    if satirlar:
        execute_values(
            cur,
            """
            INSERT INTO core.players
                (fotmob_id, name, date_of_birth, nationality, position, height_cm,
                 current_club_id, market_value_eur, last_seen_date)
            VALUES %s
            ON CONFLICT (fotmob_id) DO UPDATE SET
                name = EXCLUDED.name, current_club_id = EXCLUDED.current_club_id,
                market_value_eur = EXCLUDED.market_value_eur,
                last_seen_date = GREATEST(EXCLUDED.last_seen_date, core.players.last_seen_date),
                updated_at = now()
            """,
            satirlar,
        )

    return len(eslesme), len(satirlar), len(kulup_eslesme)


def _eslesmeleri_yaz(cur, kulup_eslesme, eslesme, gun):
    """Kulüp ve oyuncu eşleşmelerini TM kayıtlarına fotmob_id olarak yazar."""

    for fm_takim, tm_kulup_id in kulup_eslesme.items():
        cur.execute("UPDATE core.clubs SET fotmob_id = NULL WHERE fotmob_id = %s AND tm_id <> %s;",
                    (fm_takim, tm_kulup_id))
        cur.execute("UPDATE core.clubs SET fotmob_id = %s WHERE tm_id = %s;", (fm_takim, tm_kulup_id))

    # Eşleşen oyuncular: TM kaydına fotmob_id yaz (varsa eski tm_id'siz kopyayı temizle)
    for fm_id, (tm_id, _) in eslesme.items():
        cur.execute("DELETE FROM core.players WHERE fotmob_id = %s AND tm_id IS NULL;", (fm_id,))
        cur.execute("UPDATE core.players SET fotmob_id = NULL WHERE fotmob_id = %s AND tm_id <> %s;",
                    (fm_id, tm_id))
        cur.execute("UPDATE core.players SET fotmob_id = %s, last_seen_date = GREATEST(last_seen_date, %s) "
                    "WHERE tm_id = %s;", (fm_id, gun, tm_id))


def kadro_maclardan(lineups, info, haric_takimlar=()):
    """Maç kadroları → eşleştirme kaynağı: her oyuncu en son maçındaki takımıyla (doğum tarihi yok)."""

    if lineups is None or not len(lineups):
        return []

    df = lineups[~lineups.team_fotmob_id.isin(list(haric_takimlar))]
    df = df.merge(info[["match_id", "date"]], on="match_id", how="left").sort_values("date")
    son = df.drop_duplicates("player_fotmob_id", keep="last")

    return [{"id": int(r.player_fotmob_id), "name": r.name, "club": int(r.team_fotmob_id), "date_of_birth": None}
            for r in son.itertuples()]


def load_fotmob_lineups(cur, key, lineups, info, tm, fm, gun):
    """Kadro sayfası yayınlanmayan takımlar (FotMob TUR2 vb.): maç kadrolarından eşleştirme.

    Eşleşmeyen oyuncular eklenmez: doğum tarihi/mevki olmadan ayrı kayıt açmak profili bozar.
    """

    if tm is None or not len(tm):
        return 0, 0

    kadrolu = set(fm.team_fotmob_id.astype(int)) if fm is not None and len(fm) else set()
    kaynak = kadro_maclardan(lineups, info, kadrolu)

    if not kaynak:
        return 0, 0

    # Kadro sayfasından zaten FotMob takımına bağlanmış TM kulüpleri hedef dışı
    cur.execute("SELECT tm_id FROM core.clubs WHERE competition_key = %s AND fotmob_id = ANY(%s);",
                (key, list(kadrolu)))
    bagli = {r[0] for r in cur.fetchall()}
    hedef = [{"id": int(r.tm_id), "name": r.name, "club": int(r.club_tm_id), "date_of_birth": None}
             for r in tm.drop_duplicates("tm_id").itertuples() if int(r.club_tm_id) not in bagli]

    eslesme, kulup_eslesme = match_players_from_lineups(kaynak, hedef)
    _eslesmeleri_yaz(cur, kulup_eslesme, eslesme, gun)

    return len(eslesme), len(kulup_eslesme)


# ---------------- 3. Sakatlıklar ----------------

def load_injuries(cur, injuries):
    tm_idleri = [int(x) for x in injuries.player_tm_id.unique()]
    cur.execute("SELECT tm_id, id FROM core.players WHERE tm_id = ANY(%s);", (tm_idleri,))
    oyuncu_id = dict(cur.fetchall())

    if not oyuncu_id:
        return 0

    cur.execute("DELETE FROM core.player_injuries WHERE source = 'transfermarkt' AND player_id = ANY(%s);",
                (list(oyuncu_id.values()),))

    satirlar = {}

    for r in injuries.itertuples():
        pid = oyuncu_id.get(int(r.player_tm_id))

        if pid is None or not r.injury_raw:
            continue

        anahtar = (pid, r.injury_raw, _tarih(r.date_from))
        bolge, tur = normalize_injury(r.injury_raw)
        satirlar[anahtar] = (
            pid, _deger(r.season), r.injury_raw, _tarih(r.date_from), _tarih(r.date_until),
            _deger(r.days_out), _deger(r.games_missed), bolge, tur, severity(_deger(r.days_out)),
        )

    if satirlar:
        execute_values(
            cur,
            """
            INSERT INTO core.player_injuries
                (player_id, season, injury_raw, date_from, date_until, days_out, games_missed,
                 body_part, category, severity)
            VALUES %s
            """,
            list(satirlar.values()),
        )

    return len(satirlar)


# ---------------- 4. Sezon istatistikleri ----------------

def load_season_stats(cur, stats):
    lig_anahtari = {lg.fotmob_id: lg.key for lg in LEAGUES if lg.fotmob_id}
    fm_idleri = [int(x) for x in stats.fotmob_id.unique()]
    cur.execute("SELECT fotmob_id, id FROM core.players WHERE fotmob_id = ANY(%s);", (fm_idleri,))
    oyuncu_id = dict(cur.fetchall())

    satirlar = []

    for r in stats.itertuples():
        pid = oyuncu_id.get(int(r.fotmob_id))
        lig = _deger(r.league_fotmob_id)

        if pid is None or lig is None or not _deger(r.season):
            continue

        satirlar.append((
            pid, "fotmob", lig_anahtari.get(int(lig), f"fotmob:{int(lig)}"), r.season,
            _deger(r.minutes), json.dumps(json.loads(r.stats)),
        ))

    if satirlar:
        execute_values(
            cur,
            """
            INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats)
            VALUES %s
            ON CONFLICT (player_id, source, league_ref, season) DO UPDATE SET
                minutes = EXCLUDED.minutes, stats = EXCLUDED.stats, updated_at = now()
            """,
            satirlar,
        )

    return len(satirlar)


# ---------------- 5. FotMob detayları: maçlar, şutlar, pozisyonlar ----------------

def _fotmob_oyuncu_idleri(cur, fotmob_idleri):
    cur.execute("SELECT fotmob_id, id FROM core.players WHERE fotmob_id = ANY(%s);",
                ([int(x) for x in fotmob_idleri],))
    return dict(cur.fetchall())


def _lig_ref(fotmob_lig_id):
    fotmob_lig_id = _deger(fotmob_lig_id)

    if fotmob_lig_id is None:
        return None

    for lg in LEAGUES:
        if lg.fotmob_id == int(fotmob_lig_id):
            return lg.key

    return f"fotmob:{int(fotmob_lig_id)}"


def _fm_ref(takim_id):
    takim_id = _deger(takim_id)
    return f"fotmob:{int(takim_id)}" if takim_id is not None else None


def load_fotmob_details(cur, matches, shots, positions, stats):
    rapor = {}

    if matches is not None and len(matches):
        oyuncu = _fotmob_oyuncu_idleri(cur, matches.fotmob_id.unique())
        satirlar = {}

        for r in matches.itertuples():
            pid, mac = oyuncu.get(int(r.fotmob_id)), _deger(r.match_id)

            if pid is None or mac is None:
                continue

            satirlar[(pid, int(mac))] = (
                pid, "fotmob", int(mac), _tarih(r.date), _lig_ref(r.league_fotmob_id),
                _deger(getattr(r, "league_name", None)),
                _fm_ref(r.team_fotmob_id), _fm_ref(r.opponent_fotmob_id), _deger(r.is_home),
                _deger(r.minutes), _deger(r.goals), _deger(r.assists),
                _deger(r.yellow_cards), _deger(r.red_cards), _deger(r.rating), _deger(r.on_bench),
            )

        if satirlar:
            execute_values(
                cur,
                """
                INSERT INTO core.player_matches
                    (player_id, source, match_id, date, league_ref, league_name, team_ref, opponent_ref, is_home,
                     minutes, goals, assists, yellow_cards, red_cards, rating, on_bench)
                VALUES %s
                ON CONFLICT (player_id, source, match_id) DO UPDATE SET
                    league_name = COALESCE(EXCLUDED.league_name, core.player_matches.league_name),
                    minutes = EXCLUDED.minutes, goals = EXCLUDED.goals, assists = EXCLUDED.assists,
                    yellow_cards = EXCLUDED.yellow_cards, red_cards = EXCLUDED.red_cards,
                    rating = EXCLUDED.rating, on_bench = EXCLUDED.on_bench
                """,
                list(satirlar.values()),
            )

        rapor["mac"] = len(satirlar)

    if shots is not None and len(shots):
        oyuncu = _fotmob_oyuncu_idleri(cur, shots.fotmob_id.unique())
        sezon = {}

        if stats is not None and len(stats):
            sezon = {int(r.fotmob_id): _deger(r.season) for r in stats.itertuples()}

        # Şut haritası güncel sezonun tamamıdır → oyuncu başına yenilenir
        cur.execute("DELETE FROM core.player_shots WHERE source = 'fotmob' AND player_id = ANY(%s);",
                    (list(oyuncu.values()),))
        satirlar = {}

        for r in shots.itertuples():
            pid, sut = oyuncu.get(int(r.fotmob_id)), _deger(r.shot_id)

            if pid is None or sut is None:
                continue

            satirlar[(pid, int(sut))] = (
                pid, int(sut), sezon.get(int(r.fotmob_id)), _deger(r.minute), _deger(r.x), _deger(r.y),
                _deger(r.xg), _deger(r.xgot), _deger(r.result), _deger(r.shot_type), _deger(r.situation),
            )

        if satirlar:
            execute_values(
                cur,
                """
                INSERT INTO core.player_shots
                    (player_id, shot_id, season, minute, x, y, xg, xgot, result, shot_type, situation)
                VALUES %s
                """,
                list(satirlar.values()),
            )

        rapor["sut"] = len(satirlar)

    if positions is not None and len(positions):
        oyuncu = _fotmob_oyuncu_idleri(cur, positions.fotmob_id.unique())
        cur.execute("DELETE FROM core.player_positions WHERE source = 'fotmob' AND player_id = ANY(%s);",
                    (list(oyuncu.values()),))
        satirlar = {}

        for r in positions.itertuples():
            pid = oyuncu.get(int(r.fotmob_id))

            if pid is None or not _deger(r.position):
                continue

            satirlar[(pid, r.position)] = (
                pid, r.position, _deger(r.label), _deger(r.matches), _deger(r.is_main),
                _deger(r.pitch_x), _deger(r.pitch_y),
            )

        if satirlar:
            execute_values(
                cur,
                """
                INSERT INTO core.player_positions
                    (player_id, position, label, matches, is_main, pitch_x, pitch_y)
                VALUES %s
                """,
                list(satirlar.values()),
            )

        rapor["pozisyon"] = len(satirlar)

    return rapor


# ---------------- 6. Aktiflik ----------------

def refresh_active_flags(cur, bugun=None):
    sinir = (bugun or date.today()) - timedelta(days=AKTIFLIK_GUN)
    # Sadece durumu değişen satırlar (daha az kilit, daha hızlı)
    cur.execute(
        """
        UPDATE core.players SET is_active = NOT is_active
        WHERE is_active IS DISTINCT FROM (last_seen_date IS NOT NULL AND last_seen_date >= %s);
        """,
        (sinir,),
    )


# ---------------- ana akış ----------------

def load_league(conn, key):
    tm, tm_gun = _oku("transfermarkt", "squads", key)
    fm, fm_gun = _oku("fotmob", "squads", key)
    injuries, _ = _oku("transfermarkt", "injuries", key)
    stats, _ = _oku("fotmob", "season_stats", key)
    matches, _ = _oku("fotmob", "matches", key)
    shots, _ = _oku("fotmob", "shots", key)
    positions, _ = _oku("fotmob", "positions", key)
    lineups, lineups_gun = _oku("fotmob", "match_lineups", key)
    info, _ = _oku("fotmob", "match_info", key)

    rapor = {}

    with conn.cursor() as cur:
        # Yüklemeler sırayla: hepsi core.players'a dokunuyor (aktiflik güncellemesi tüm tabloyu
        # kapsıyor), lig başına kilit kilitlenmeyi (deadlock) önlemiyordu. Commit'te bırakılır.
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('loader:core'));")

        if tm is not None and len(tm):
            rapor["tm_oyuncu"] = load_tm_squad(cur, key, tm, tm_gun)

        if fm is not None and len(fm):
            eslesen, sadece_fm, kulup = load_fotmob_squad(cur, key, fm, tm, fm_gun)
            rapor.update(fm_eslesen=eslesen, fm_eslesmeyen=sadece_fm, kulup_eslesen=kulup)

        if lineups is not None and info is not None:
            eslesen, kulup = load_fotmob_lineups(cur, key, lineups, info, tm, fm, lineups_gun)

            if eslesen or kulup:
                rapor.update(kadrodan_eslesen=eslesen, kadrodan_kulup=kulup)

        if injuries is not None and len(injuries):
            rapor["sakatlik"] = load_injuries(cur, injuries)

        if stats is not None and len(stats):
            rapor["sezon_istatistik"] = load_season_stats(cur, stats)

        rapor.update(load_fotmob_details(cur, matches, shots, positions, stats))
        refresh_active_flags(cur)

    conn.commit()
    return rapor


def load_hafif(conn, gun):
    """Günlük hafif güncellemenin o günkü 'HAFIF' anlık görüntülerini yükler (briefing.guncelle).

    Yalnız o güne ait dosyalar okunur: eski bir hafif dosyanın haftalık taramadan sonra yeniden
    yüklenip yeni veriyi ezmesi önlenir. TM kadro satırları kulübün kendi ligiyle yüklenir.
    """

    def oku(source, dataset):
        yol = snapshot_path(source, dataset, HAFIF, gun)
        return pd.read_parquet(yol) if yol.exists() else None

    tm, injuries = oku("transfermarkt", "squads"), oku("transfermarkt", "injuries")
    stats, matches = oku("fotmob", "season_stats"), oku("fotmob", "matches")
    shots, positions = oku("fotmob", "shots"), oku("fotmob", "positions")
    rapor = {}

    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('loader:core'));")

        if tm is not None and len(tm):
            rapor["tm_oyuncu"] = sum(load_tm_squad(cur, key, grup, gun)
                                     for key, grup in tm.groupby("competition_key") if key in BY_KEY)

        if injuries is not None and len(injuries):
            rapor["sakatlik"] = load_injuries(cur, injuries)

        if stats is not None and len(stats):
            rapor["sezon_istatistik"] = load_season_stats(cur, stats)

        rapor.update(load_fotmob_details(cur, matches, shots, positions, stats))

    conn.commit()
    return rapor


def load_league_tekrarli(conn, key, deneme=3):
    """Kilitlenme (deadlock) olursa geri alıp kısa bekleyerek tekrar dener.

    Eski kodla çalışan bir süreç genel kilidi almıyorsa çakışma hâlâ mümkündür.
    """

    import time

    from psycopg2 import errors

    for i in range(deneme):
        try:
            return load_league(conn, key)
        except errors.DeadlockDetected:
            conn.rollback()

            if i == deneme - 1:
                raise

            time.sleep(5 * (i + 1))


def main(argv):
    ligler = [lg.key for lg in LEAGUES] if "--hepsi" in argv else [a for a in argv if not a.startswith("--")]

    if not ligler:
        print(__doc__)
        return

    conn = get_connection()

    try:
        sync_competitions(conn)

        for key in ligler:
            with ingest_run("loader", "core", key) as run:
                rapor = load_league_tekrarli(conn, key)
                run.ok()

            print(f"{key}: {rapor or 'yüklenecek veri yok'}")
    finally:
        conn.close()


if __name__ == "__main__":
    main(sys.argv[1:])
