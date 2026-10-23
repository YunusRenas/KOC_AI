"""Panelden gelen bağlamı asistan.sor'un beklediği bağlama çevirir.

Öncelik: sorudaki ad (sor içinde) > sayfa etiketi > sohbet bağlamı. Etiket ekranda göründüğü için
asistanın neyi varsaydığı hep görünür; kullanıcı etiketi kapatırsa sohbet bağlamı kullanılır.
"""

# sayfa türü → sor bağlamındaki anahtar ve etiketteki alan
SAYFA_TURLERI = {"player": ("player_id", "id"), "club": ("club_id", "id"), "players": ("player_ids", "ids")}
ISTEMCIYE_GITMEZ = ("page", "resolve", "player_ids")


def baglam_kur(context):
    b = {"lang": context.get("lang") or "tr"}
    for anahtar in ("my_club_id", "player_id", "club_id", "resolve"):
        if context.get(anahtar):
            b[anahtar] = context[anahtar]

    sayfa = context.get("page") or {}
    if sayfa.get("type") in SAYFA_TURLERI:
        anahtar, alan = SAYFA_TURLERI[sayfa["type"]]
        if sayfa.get(alan):
            b[anahtar] = sayfa[alan]
    return b


def sayfa_metni(page):
    """Kayıt için kısa metin: "player:123", "club:140", "players:1,2"."""

    if not page or page.get("type") not in SAYFA_TURLERI:
        return None
    _, alan = SAYFA_TURLERI[page["type"]]
    deger = page.get(alan)
    if not deger:
        return None
    return f"{page['type']}:{','.join(map(str, deger)) if isinstance(deger, list) else deger}"


def donen_baglam(context):
    """Bir sonraki soruyla geri gönderilecek sohbet bağlamı (etiket ve seçimler hariç)."""

    return {k: v for k, v in context.items() if k not in ISTEMCIYE_GITMEZ}
