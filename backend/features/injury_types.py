"""Transfermarkt sakatlık metinlerini vücut bölgesi + türe çevirir (saf fonksiyonlar).

Kurallar sıralıdır: ilk eşleşen kazanır. Bu yüzden daha özel kalıplar ("achilles tendon
rupture", "cruciate ligament") genel olanlardan ("tendon", "knee") önce gelir.

Şiddet sınıfları futbol sakatlık çalışmalarındaki uzlaşı tanımıdır (Fuller ve ark. 2006,
UEFA Elite Club Injury Study): minimal 1-3, hafif 4-7, orta 8-28, ciddi >28 gün.
"""

import re


# (kalıp, vücut bölgesi) — sıra önemli
BOLGE_KURALLARI = [
    (r"achilles", "achilles"),
    (r"hamstring", "hamstring"),
    (r"adductor|groin|pubic|pubalgia|inguinal|hernia", "groin"),
    (r"cruciate|menisc|knee|patell|collateral ligament|inner ligament|lateral knee", "knee"),
    (r"ankle|syndesmo", "ankle"),
    (r"calf|soleus", "calf"),
    (r"thigh|quadriceps|rectus femoris|dead leg|gluteal", "thigh"),
    (r"metatars|toe|heel|plantar|foot|tarsal|sesamoid", "foot"),
    (r"hip|flexor", "hip"),
    (r"back|lumbago|lumbar|spine|spinal|vertebra|disc|sciatic", "back"),
    (r"shoulder|collarbone|clavicle|acromio", "shoulder"),
    (r"concussion|head|nose|eye|cheek|jaw|facial|skull|orbital|tooth|teeth", "head"),
    (r"hand|wrist|finger|thumb|elbow|arm|metacarpal|forearm|scaphoid", "arm"),
    (r"abdom|stomach|appendic|appendectomy|kidney|spleen", "abdomen"),
    (r"rib|chest|lung|sternum", "chest"),
    (r"shin|fibula|tibia|leg|lower leg", "leg"),
]

# (kalıp, tür) — sıra önemli
TUR_KURALLARI = [
    (r"corona|covid|quarantine|\bill\b|illness|flu|influenza|fever|virus|cold\b|tonsil|infection|"
     r"stomach (flu|problems|bug)|intestinal|gastro|appendic|appendectomy|malaria|bronchitis|"
     r"pneumonia|food poisoning|sick", "illness"),
    (r"surgery|operation|arthroscop", "surgery"),
    (r"fracture|broken|stress reaction|bone|crack", "bone"),
    (r"achilles|tendon|tendin|tendon", "tendon"),
    (r"cruciate|ligament|menisc|sprain|capsul|cartilage|dislocat|syndesmo|torn .*ligament", "ligament"),
    (r"knock|bruise|bruised|contusion|dead leg|concussion|laceration|cut\b|blow", "impact"),
    (r"fitness|rest|fatigue|stiffness|overload|load management|exhaust|contracture", "load"),
    (r"muscle|muscular|hamstring|strain|tear|torn|fibre|fiber|adductor|calf|thigh|groin|pull", "muscle"),
]

SIDDET_SINIRLARI = [(3, "minimal"), (7, "mild"), (28, "moderate")]


def _ara(kurallar, metin):
    for kalip, etiket in kurallar:
        if re.search(kalip, metin):
            return etiket
    return None


def normalize_injury(ham):
    """'Hamstring muscle injury' → ('hamstring', 'muscle'). Bilinmeyen → ('general', 'unknown')."""

    metin = (ham or "").lower().strip()

    if not metin or metin in ("unknown injury", "injury", "unknown"):
        return "general", "unknown"

    tur = _ara(TUR_KURALLARI, metin)

    # Hastalığın vücut bölgesi anlamsız (ör. 'stomach flu' karın sakatlığı değil)
    if tur == "illness":
        return "general", "illness"

    bolge = _ara(BOLGE_KURALLARI, metin) or "general"

    return bolge, tur or "unknown"


def severity(days_out):
    """Kaçırılan gün → şiddet sınıfı (None = bilinmiyor)."""

    if days_out is None:
        return None

    for sinir, etiket in SIDDET_SINIRLARI:
        if days_out <= sinir:
            return etiket

    return "severe"


def kapsama(sayimlar):
    """{ham_metin: adet} → (bilinen tür oranı, bilinen bölge oranı), kayıt ağırlıklı."""

    toplam = sum(sayimlar.values()) or 1
    tur_bilinen = sum(n for m, n in sayimlar.items() if normalize_injury(m)[1] != "unknown")
    bolge_bilinen = sum(n for m, n in sayimlar.items()
                        if normalize_injury(m)[0] != "general" or normalize_injury(m)[1] == "illness")
    return tur_bilinen / toplam, bolge_bilinen / toplam


def uygula(conn, sadece_bos=True):
    """core.player_injuries'te body_part / category / severity alanlarını doldurur."""

    from psycopg2.extras import execute_values

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, injury_raw, days_out FROM core.player_injuries"
            + (" WHERE body_part IS NULL OR severity IS NULL" if sadece_bos else "")
        )
        satirlar = [(i, *normalize_injury(ham), severity(gun)) for i, ham, gun in cur.fetchall()]

        if satirlar:
            execute_values(
                cur,
                """
                UPDATE core.player_injuries AS p
                SET body_part = v.body_part, category = v.category, severity = v.severity
                FROM (VALUES %s) AS v(id, body_part, category, severity)
                WHERE p.id = v.id
                """,
                satirlar,
                page_size=5000,
            )
    conn.commit()
    return len(satirlar)


if __name__ == "__main__":
    import sys

    from db import get_connection

    baglanti = get_connection()

    try:
        adet = uygula(baglanti, sadece_bos="--hepsi" not in sys.argv)
        print(f"{adet:,} sakatlık kaydı sınıflandırıldı")
    finally:
        baglanti.close()
