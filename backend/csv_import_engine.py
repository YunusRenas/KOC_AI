import csv
from player_insert_service import yeni_oyuncu_ekle


def csv_oyunculari_ice_aktar(dosya_yolu):
    eklenen_sayi = 0

    try:
        with open(dosya_yolu, mode="r", encoding="utf-8") as dosya:
            okuyucu = csv.DictReader(dosya)

            for satir in okuyucu:
                yeni_id = yeni_oyuncu_ekle(
                    full_name=satir["full_name"],
                    age=int(satir["age"]),
                    nationality_id=int(satir["nationality_id"]),
                    height_cm=int(satir["height_cm"]),
                    weight_kg=int(satir["weight_kg"]),
                    preferred_foot=satir["preferred_foot"],
                    primary_position=satir["primary_position"],
                    secondary_position=satir["secondary_position"],
                    current_team_id=int(satir["current_team_id"]),
                    shirt_number=int(satir["shirt_number"]),
                    market_value_eur=int(satir["market_value_eur"])
                )

                if yeni_id is not None:
                    eklenen_sayi += 1

        return {
            "success": True,
            "message": f"{eklenen_sayi} oyuncu başarıyla eklendi."
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"CSV aktarım hatası: {repr(e)}"
        }