"""Takip edilen liglerin tek kaynağı.

tm_code     : Transfermarkt yarışma kodu (2026-10-19'da doğrulandı)
fotmob_id   : FotMob lig kimliği (2026-10-19'da doğrulandı; None = FotMob kapsamıyor)
data_level  : FotMob veri seviyesi — A: xG dahil tam, B: xG yok, C: sadece gol/asist/kart,
              None: henüz ölçülmedi (bkz. docs/veri_kaynaklari.md)
in_kaggle   : Kaggle Transfermarkt veri setinde var mı (yoksa kendi toplayıcımızla çekilir)
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class League:
    key: str
    name: str
    country: str
    tier: int
    region: str
    tm_code: str | None
    fotmob_id: int | None
    data_level: str | None
    in_kaggle: bool


LEAGUES = [
    # Top 5 + Türkiye
    League("ENG1", "Premier League", "England", 1, "top5", "GB1", 47, "A", True),
    League("ESP1", "LaLiga", "Spain", 1, "top5", "ES1", 87, "A", True),
    League("ITA1", "Serie A", "Italy", 1, "top5", "IT1", 55, "A", True),
    League("GER1", "Bundesliga", "Germany", 1, "top5", "L1", 54, "A", True),
    League("FRA1", "Ligue 1", "France", 1, "top5", "FR1", 53, "A", True),
    League("TUR1", "Süper Lig", "Türkiye", 1, "turkey", "TR1", 71, "A", True),
    League("TUR2", "1. Lig", "Türkiye", 2, "turkey", "TR2", 165, "B", False),

    # Avrupa 2. ligleri
    League("ENG2", "Championship", "England", 2, "europe2", "GB2", 48, "A", False),
    League("GER2", "2. Bundesliga", "Germany", 2, "europe2", "L2", 146, "A", False),
    League("ITA2", "Serie B", "Italy", 2, "europe2", "IT2", 86, "A", False),
    League("ESP2", "LaLiga2", "Spain", 2, "europe2", "ES2", 140, "A", False),
    League("FRA2", "Ligue 2", "France", 2, "europe2", "FR2", 110, "A", False),

    # Balkanlar
    League("SRB1", "Super Liga", "Serbia", 1, "balkans", "SER1", 182, "B", True),
    League("CRO1", "HNL", "Croatia", 1, "balkans", "KR1", 252, "B", True),
    League("ROU1", "SuperLiga", "Romania", 1, "balkans", "RO1", 189, "B", True),
    League("GRE1", "Super League 1", "Greece", 1, "balkans", "GR1", 135, "A", True),
    League("BUL1", "efbet Liga", "Bulgaria", 1, "balkans", "BU1", 270, "C", False),
    League("BIH1", "Premijer Liga", "Bosnia and Herzegovina", 1, "balkans", "BOS1", 267, "C", False),
    League("SVN1", "Prva Liga", "Slovenia", 1, "balkans", "SL1", 173, "C", False),
    League("MKD1", "Prva Liga", "North Macedonia", 1, "balkans", "MAZ1", 249, "C", False),
    League("ALB1", "Kategoria Superiore", "Albania", 1, "balkans", "ALB1", 260, "C", False),
    League("MNE1", "1. CFL", "Montenegro", 1, "balkans", "MNE1", 232, "C", False),
    # FotMob Kosova ligini kapsamıyor (site haritasında yok) → sadece Transfermarkt
    League("KOS1", "Superliga", "Kosovo", 1, "balkans", "KO1", None, None, False),

    # Güney Amerika
    League("BRA1", "Série A", "Brazil", 1, "south_america", "BRA1", 268, "A", True),
    League("ARG1", "Liga Profesional", "Argentina", 1, "south_america", "ARG1", 112, "A", True),
    League("COL1", "Primera A", "Colombia", 1, "south_america", "COL1", 274, "A", False),
    League("CHI1", "Liga de Primera", "Chile", 1, "south_america", "CLPD", 273, "B", False),
    League("ECU1", "LigaPro Serie A", "Ecuador", 1, "south_america", "EC1N", 246, "B", False),
    League("PAR1", "División Profesional", "Paraguay", 1, "south_america", "PR1A", 199, "B", False),
    League("URU1", "Liga AUF", "Uruguay", 1, "south_america", "URU1", 161, "C", False),
]

BY_KEY = {league.key: league for league in LEAGUES}


def sync_competitions(conn):
    """Kayıt defterini core.competitions tablosuna yazar (ekle / güncelle)."""

    with conn.cursor() as cursor:
        for lg in LEAGUES:
            cursor.execute(
                """
                INSERT INTO core.competitions
                    (key, name, country, tier, region, tm_code, fotmob_id, data_level)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (key) DO UPDATE SET
                    name = EXCLUDED.name, country = EXCLUDED.country, tier = EXCLUDED.tier,
                    region = EXCLUDED.region, tm_code = EXCLUDED.tm_code,
                    fotmob_id = EXCLUDED.fotmob_id, data_level = EXCLUDED.data_level;
                """,
                (lg.key, lg.name, lg.country, lg.tier, lg.region,
                 lg.tm_code, lg.fotmob_id, lg.data_level),
            )
    conn.commit()
