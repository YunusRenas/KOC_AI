from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_scout_score_service import UnifiedScoutScoreService


class UnifiedTeamFitService:
    def _clean_value(self, value):
        if isinstance(value, Decimal):
            return float(value)

        if isinstance(value, (date, datetime)):
            return value.isoformat()

        return value

    def _rows_to_dicts(self, cursor, rows):
        columns = [description[0] for description in cursor.description]
        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                item[column] = self._clean_value(row[index])

            results.append(item)

        return results

    def _fetch_all(self, cursor, query, params=None):
        cursor.execute(query, params or ())
        rows = cursor.fetchall()
        return self._rows_to_dicts(cursor, rows)

    def _to_number(self, value, default=0):
        if value is None:
            return default

        try:
            return float(value)
        except Exception:
            return default

    def _to_text(self, value):
        if value is None:
            return ""

        return str(value).strip()

    def _normalize(self, value):
        return self._to_text(value).lower()

    def _normalize_weight_profile_mode(self, weight_profile_mode=None):
        mode = self._normalize(weight_profile_mode)

        if mode in ["", "auto", "otomatik", "position", "pozisyon"]:
            return "auto"

        if mode in ["attacking", "attack", "hucum", "hücum", "hucum_odakli", "hücum_odaklı"]:
            return "attacking"

        if mode in ["low_cost", "cheap", "budget", "dusuk_maliyet", "düşük_maliyet", "maliyet"]:
            return "low_cost"

        if mode in ["data_confidence", "data", "guven", "güven", "veri_guveni", "veri_güveni"]:
            return "data_confidence"

        if mode in ["youth", "young", "genc", "genç", "potansiyel"]:
            return "youth"

        if mode in ["safe", "guvenli", "güvenli", "risk_low", "dusuk_risk", "düşük_risk"]:
            return "safe"

        return "auto"

    def _get_custom_weight_profiles(self):
        return {
            "attacking": {
                "need_group": "custom_attacking",
                "profile_mode": "attacking",
                "profile_name": "Hücum odaklı profil",
                "description": "Skor katkısı ve hücum performansı daha yüksek ağırlıkla hesaplanır.",
                "weights": {
                    "position": 22,
                    "age": 12,
                    "market": 12,
                    "performance": 42,
                    "source": 12
                }
            },
            "low_cost": {
                "need_group": "custom_low_cost",
                "profile_mode": "low_cost",
                "profile_name": "Düşük maliyet odaklı profil",
                "description": "Piyasa değeri ve yaş/fırsat dengesi daha yüksek ağırlıkla hesaplanır.",
                "weights": {
                    "position": 20,
                    "age": 20,
                    "market": 35,
                    "performance": 15,
                    "source": 10
                }
            },
            "data_confidence": {
                "need_group": "custom_data_confidence",
                "profile_mode": "data_confidence",
                "profile_name": "Veri güveni odaklı profil",
                "description": "Kaynak güvenilirliği ve performans verisi daha yüksek ağırlıkla hesaplanır.",
                "weights": {
                    "position": 20,
                    "age": 10,
                    "market": 10,
                    "performance": 25,
                    "source": 35
                }
            },
            "youth": {
                "need_group": "custom_youth",
                "profile_mode": "youth",
                "profile_name": "Genç potansiyel profili",
                "description": "Yaş, gelişim potansiyeli ve uygun maliyet daha yüksek ağırlıkla hesaplanır.",
                "weights": {
                    "position": 20,
                    "age": 35,
                    "market": 20,
                    "performance": 15,
                    "source": 10
                }
            },
            "safe": {
                "need_group": "custom_safe",
                "profile_mode": "safe",
                "profile_name": "Güvenli tercih profili",
                "description": "Veri güveni, süreklilik ve düşük risk mantığı daha yüksek ağırlıkla hesaplanır.",
                "weights": {
                    "position": 20,
                    "age": 10,
                    "market": 10,
                    "performance": 30,
                    "source": 30
                }
            }
        }

    def get_available_weight_profiles(self):
        return {
            "ok": True,
            "data": [
                {
                    "mode": "auto",
                    "label": "Otomatik pozisyon profili",
                    "description": "Seçilen pozisyona göre otomatik ağırlıklandırma yapar."
                },
                {
                    "mode": "attacking",
                    "label": "Hücum odaklı",
                    "description": "Skor katkısı ve hücum performansını öne çıkarır."
                },
                {
                    "mode": "low_cost",
                    "label": "Düşük maliyet odaklı",
                    "description": "Piyasa değeri ve fırsat maliyetini öne çıkarır."
                },
                {
                    "mode": "data_confidence",
                    "label": "Veri güveni odaklı",
                    "description": "Kaynak ve performans verisi güvenini öne çıkarır."
                },
                {
                    "mode": "youth",
                    "label": "Genç potansiyel",
                    "description": "Yaş ve gelişim potansiyelini öne çıkarır."
                },
                {
                    "mode": "safe",
                    "label": "Güvenli tercih",
                    "description": "Süreklilik, veri güveni ve düşük risk mantığını öne çıkarır."
                }
            ],
            "message": "Kullanılabilir Team Fit ağırlık profilleri getirildi."
        }

    def _get_position_aliases(self):
        return {
            "forvet": [
                "forvet",
                "attack",
                "attacker",
                "forward",
                "striker",
                "centre-forward",
                "center-forward",
                "st",
                "cf",
                "ss"
            ],
            "striker": [
                "forvet",
                "attack",
                "attacker",
                "forward",
                "striker",
                "centre-forward",
                "center-forward",
                "st",
                "cf",
                "ss"
            ],
            "kanat": [
                "kanat",
                "wing",
                "winger",
                "left-winger",
                "right-winger",
                "left winger",
                "right winger",
                "lw",
                "rw",
                "attack",
                "attacker"
            ],
            "winger": [
                "kanat",
                "wing",
                "winger",
                "left-winger",
                "right-winger",
                "left winger",
                "right winger",
                "lw",
                "rw",
                "attack",
                "attacker"
            ],
            "orta saha": [
                "orta saha",
                "midfield",
                "midfielder",
                "central midfield",
                "defensive midfield",
                "attacking midfield",
                "cm",
                "am",
                "dm",
                "cam",
                "cdm"
            ],
            "midfield": [
                "orta saha",
                "midfield",
                "midfielder",
                "central midfield",
                "defensive midfield",
                "attacking midfield",
                "cm",
                "am",
                "dm",
                "cam",
                "cdm"
            ],
            "10 numara": [
                "10 numara",
                "attacking midfield",
                "am",
                "cam",
                "midfield",
                "midfielder"
            ],
            "ön libero": [
                "ön libero",
                "defensive midfield",
                "dm",
                "cdm",
                "midfield",
                "midfielder"
            ],
            "stoper": [
                "stoper",
                "centre-back",
                "center-back",
                "central defender",
                "cb",
                "defender",
                "defence",
                "defense"
            ],
            "defender": [
                "stoper",
                "centre-back",
                "center-back",
                "central defender",
                "cb",
                "defender",
                "defence",
                "defense",
                "left-back",
                "right-back",
                "lb",
                "rb",
                "back"
            ],
            "bek": [
                "bek",
                "left-back",
                "right-back",
                "left back",
                "right back",
                "lb",
                "rb",
                "back",
                "defender"
            ],
            "kaleci": [
                "kaleci",
                "goalkeeper",
                "keeper",
                "gk"
            ],
            "goalkeeper": [
                "kaleci",
                "goalkeeper",
                "keeper",
                "gk"
            ]
        }

    def _get_position_search_terms(self, position_need):
        if not position_need:
            return []

        normalized_need = self._normalize(position_need)
        terms = set()

        terms.add(normalized_need)

        aliases = self._get_position_aliases()

        for key, values in aliases.items():
            if key in normalized_need:
                for value in values:
                    terms.add(value)

        for key, values in aliases.items():
            if normalized_need in values:
                terms.add(key)
                for value in values:
                    terms.add(value)

        cleaned_terms = []

        for term in terms:
            clean_term = self._normalize(term)

            if clean_term and clean_term not in cleaned_terms:
                cleaned_terms.append(clean_term)

        return cleaned_terms

    def _detect_need_group(self, position_need):
        normalized_need = self._normalize(position_need)
        terms = self._get_position_search_terms(position_need)
        joined_terms = " ".join(terms)

        combined_text = f"{normalized_need} {joined_terms}"

        if any(word in combined_text for word in ["kaleci", "goalkeeper", "keeper", "gk"]):
            return "goalkeeper"

        if any(word in combined_text for word in ["stoper", "centre-back", "center-back", "central defender", "cb"]):
            return "center_back"

        if any(word in combined_text for word in ["bek", "left-back", "right-back", "left back", "right back", "lb", "rb"]):
            return "full_back"

        if any(word in combined_text for word in ["kanat", "winger", "wing", "lw", "rw"]):
            return "winger"

        if any(word in combined_text for word in ["forvet", "striker", "forward", "centre-forward", "center-forward", "st", "cf"]):
            return "striker"

        if any(word in combined_text for word in ["10 numara", "attacking midfield", "cam", "am"]):
            return "attacking_midfield"

        if any(word in combined_text for word in ["ön libero", "defensive midfield", "cdm", "dm"]):
            return "defensive_midfield"

        if any(word in combined_text for word in ["orta saha", "midfield", "midfielder", "cm"]):
            return "midfield"

        return "general"

    def _get_weight_profile(self, position_need, weight_profile_mode=None):
        normalized_mode = self._normalize_weight_profile_mode(weight_profile_mode)

        if normalized_mode != "auto":
            return self._get_custom_weight_profiles()[normalized_mode]

        need_group = self._detect_need_group(position_need)

        profiles = {
            "winger": {
                "profile_mode": "auto",
                "profile_name": "Kanat profili",
                "description": "Kanat ihtiyacında pozisyon uyumu, skor katkısı, yaş profili ve piyasa değeri dengesi öne çıkar.",
                "weights": {
                    "position": 22,
                    "age": 15,
                    "market": 15,
                    "performance": 35,
                    "source": 13
                }
            },
            "striker": {
                "profile_mode": "auto",
                "profile_name": "Forvet profili",
                "description": "Forvet ihtiyacında skor katkısı ve performans verisi en yüksek ağırlığa sahiptir.",
                "weights": {
                    "position": 22,
                    "age": 14,
                    "market": 14,
                    "performance": 38,
                    "source": 12
                }
            },
            "attacking_midfield": {
                "profile_mode": "auto",
                "profile_name": "10 numara profili",
                "description": "10 numara ihtiyacında pozisyon uyumu, skor katkısı ve teknik katkıyı temsil eden gol/asist verisi öne çıkar.",
                "weights": {
                    "position": 23,
                    "age": 15,
                    "market": 14,
                    "performance": 33,
                    "source": 15
                }
            },
            "midfield": {
                "profile_mode": "auto",
                "profile_name": "Orta saha profili",
                "description": "Orta saha ihtiyacında dakika sürekliliği, skor katkısı ve veri güveni dengeli değerlendirilir.",
                "weights": {
                    "position": 23,
                    "age": 15,
                    "market": 15,
                    "performance": 30,
                    "source": 17
                }
            },
            "defensive_midfield": {
                "profile_mode": "auto",
                "profile_name": "Ön libero profili",
                "description": "Ön libero ihtiyacında pozisyon uyumu, süreklilik, disiplin ve veri güveni daha önemlidir.",
                "weights": {
                    "position": 24,
                    "age": 14,
                    "market": 14,
                    "performance": 28,
                    "source": 20
                }
            },
            "center_back": {
                "profile_mode": "auto",
                "profile_name": "Stoper profili",
                "description": "Stoper ihtiyacında pozisyon uyumu, dakika sürekliliği, disiplin ve veri güveni skor katkısından daha önemlidir.",
                "weights": {
                    "position": 25,
                    "age": 13,
                    "market": 13,
                    "performance": 27,
                    "source": 22
                }
            },
            "full_back": {
                "profile_mode": "auto",
                "profile_name": "Bek profili",
                "description": "Bek ihtiyacında pozisyon uyumu, süreklilik, uygun maliyet ve sınırlı skor katkısı birlikte değerlendirilir.",
                "weights": {
                    "position": 24,
                    "age": 15,
                    "market": 15,
                    "performance": 29,
                    "source": 17
                }
            },
            "goalkeeper": {
                "profile_mode": "auto",
                "profile_name": "Kaleci profili",
                "description": "Kaleci ihtiyacında dakika sürekliliği, kaynak güveni ve pozisyon uyumu en kritik alanlardır.",
                "weights": {
                    "position": 25,
                    "age": 12,
                    "market": 13,
                    "performance": 25,
                    "source": 25
                }
            },
            "general": {
                "profile_mode": "auto",
                "profile_name": "Genel takım uyumu profili",
                "description": "Pozisyon ihtiyacı net değilse skor dengeli şekilde hesaplanır.",
                "weights": {
                    "position": 20,
                    "age": 18,
                    "market": 18,
                    "performance": 28,
                    "source": 16
                }
            }
        }

        profile = profiles.get(need_group, profiles["general"])

        return {
            "need_group": need_group,
            "profile_mode": profile["profile_mode"],
            "profile_name": profile["profile_name"],
            "description": profile["description"],
            "weights": profile["weights"]
        }

    def _position_matches_need(self, player, position_need):
        if not position_need:
            return True

        primary_position = self._normalize(player.get("primary_position"))
        detailed_position = self._normalize(player.get("detailed_position"))

        joined_position = f"{primary_position} {detailed_position}"
        search_terms = self._get_position_search_terms(position_need)

        if not search_terms:
            return True

        for term in search_terms:
            if term in joined_position:
                return True

        return False

    def _market_value_fit_score(self, player, max_market_value=None):
        market_value = self._to_number(player.get("latest_market_value"), None)

        if market_value is None:
            return {
                "score": 5,
                "max_score": 20,
                "message": "Piyasa değeri bilgisi eksik."
            }

        if max_market_value is not None:
            max_value = self._to_number(max_market_value, None)

            if max_value is not None and market_value > max_value:
                return {
                    "score": 0,
                    "max_score": 20,
                    "message": "Oyuncu belirlenen maksimum piyasa değerinin üzerinde."
                }

        if market_value <= 1_000_000:
            return {
                "score": 20,
                "max_score": 20,
                "message": "Düşük maliyetli fırsat profili."
            }

        if market_value <= 5_000_000:
            return {
                "score": 17,
                "max_score": 20,
                "message": "Maliyet/fırsat dengesi güçlü."
            }

        if market_value <= 15_000_000:
            return {
                "score": 12,
                "max_score": 20,
                "message": "Orta seviye piyasa değeri."
            }

        if market_value <= 40_000_000:
            return {
                "score": 7,
                "max_score": 20,
                "message": "Piyasa değeri yüksek."
            }

        return {
            "score": 3,
            "max_score": 20,
            "message": "Piyasa değeri çok yüksek."
        }

    def _age_fit_score(self, player, preferred_age_max=None):
        age = self._to_number(player.get("age"), None)

        if age is None:
            return {
                "score": 4,
                "max_score": 20,
                "message": "Yaş bilgisi eksik."
            }

        if preferred_age_max is not None:
            max_age = self._to_number(preferred_age_max, None)

            if max_age is not None and age > max_age:
                return {
                    "score": 2,
                    "max_score": 20,
                    "message": "Oyuncu tercih edilen yaş sınırının üzerinde."
                }

        if 16 <= age <= 21:
            return {
                "score": 20,
                "max_score": 20,
                "message": "Çok genç ve gelişim potansiyeli yüksek."
            }

        if 22 <= age <= 24:
            return {
                "score": 18,
                "max_score": 20,
                "message": "Genç ve gelişime açık."
            }

        if 25 <= age <= 28:
            return {
                "score": 14,
                "max_score": 20,
                "message": "Olgun performans yaşında."
            }

        if 29 <= age <= 32:
            return {
                "score": 9,
                "max_score": 20,
                "message": "Tecrübeli ama gelişim potansiyeli sınırlı."
            }

        return {
            "score": 4,
            "max_score": 20,
            "message": "Yaş profili riskli."
        }

    def _performance_fit_score_for_attacker(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(player.get("goal_contributions_per_90"), 0)

        score = 0
        messages = []

        if total_minutes >= 1800:
            score += 12
            messages.append("Düzenli süre almış.")
        elif total_minutes >= 900:
            score += 9
            messages.append("Orta-yüksek süre almış.")
        elif total_minutes >= 300:
            score += 5
            messages.append("Sınırlı ama anlamlı süre almış.")
        else:
            score += 2
            messages.append("Dakika verisi düşük.")

        if goal_contributions >= 15:
            score += 13
            messages.append("Gol/asist katkısı çok güçlü.")
        elif goal_contributions >= 8:
            score += 9
            messages.append("Skor katkısı iyi.")
        elif goal_contributions >= 3:
            score += 5
            messages.append("Skor katkısı sınırlı.")
        else:
            messages.append("Skor katkısı düşük veya veri eksik.")

        if goal_contributions_per_90 >= 0.50:
            score += 5
            messages.append("90 dakika başına katkı iyi.")
        elif goal_contributions_per_90 >= 0.25:
            score += 3
            messages.append("90 dakika başına katkı orta.")

        return {
            "score": min(score, 30),
            "max_score": 30,
            "message": " ".join(messages)
        }

    def _performance_fit_score_for_midfielder(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(player.get("goal_contributions_per_90"), 0)

        score = 0
        messages = []

        if total_minutes >= 2200:
            score += 16
            messages.append("Çok güçlü süreklilik göstermiş.")
        elif total_minutes >= 1500:
            score += 13
            messages.append("Düzenli süre almış.")
        elif total_minutes >= 800:
            score += 9
            messages.append("Anlamlı seviyede süre almış.")
        elif total_minutes >= 300:
            score += 5
            messages.append("Sınırlı süre almış.")
        else:
            score += 2
            messages.append("Dakika verisi düşük.")

        if goal_contributions >= 12:
            score += 9
            messages.append("Orta saha için skor katkısı güçlü.")
        elif goal_contributions >= 6:
            score += 6
            messages.append("Orta saha için skor katkısı iyi.")
        elif goal_contributions >= 2:
            score += 3
            messages.append("Skor katkısı sınırlı.")

        if goal_contributions_per_90 >= 0.35:
            score += 5
            messages.append("90 dakika başına katkısı dikkat çekiyor.")
        elif goal_contributions_per_90 >= 0.20:
            score += 3
            messages.append("90 dakika başına katkısı orta.")

        return {
            "score": min(score, 30),
            "max_score": 30,
            "message": " ".join(messages)
        }

    def _performance_fit_score_for_defender(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        yellow_cards = self._to_number(player.get("total_yellow_cards"), 0)
        red_cards = self._to_number(player.get("total_red_cards"), 0)

        score = 0
        messages = []

        if total_minutes >= 2400:
            score += 20
            messages.append("Savunma oyuncusu için çok güçlü süreklilik göstermiş.")
        elif total_minutes >= 1800:
            score += 17
            messages.append("Savunma oyuncusu için düzenli süre almış.")
        elif total_minutes >= 900:
            score += 12
            messages.append("Savunma oyuncusu için anlamlı süre almış.")
        elif total_minutes >= 300:
            score += 6
            messages.append("Sınırlı süre almış.")
        else:
            score += 2
            messages.append("Dakika verisi düşük.")

        if red_cards >= 2:
            messages.append("Kırmızı kart riski dikkat gerektiriyor.")
        elif red_cards == 1:
            score += 2
            messages.append("Bir kırmızı kart kaydı var.")
        elif yellow_cards <= 5:
            score += 5
            messages.append("Disiplin riski düşük görünüyor.")
        elif yellow_cards <= 10:
            score += 3
            messages.append("Kart sayısı orta seviyede.")
        else:
            score += 1
            messages.append("Kart sayısı yüksek.")

        if goal_contributions >= 5:
            score += 5
            messages.append("Savunma profiline göre skor katkısı iyi.")
        elif goal_contributions >= 2:
            score += 3
            messages.append("Savunma profiline göre sınırlı skor katkısı var.")

        return {
            "score": min(score, 30),
            "max_score": 30,
            "message": " ".join(messages)
        }

    def _performance_fit_score_for_goalkeeper(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        total_appearances = self._to_number(player.get("total_appearances"), 0)
        red_cards = self._to_number(player.get("total_red_cards"), 0)

        score = 0
        messages = []

        if total_minutes >= 2700:
            score += 25
            messages.append("Kaleci için çok güçlü süreklilik göstermiş.")
        elif total_minutes >= 1800:
            score += 21
            messages.append("Kaleci için düzenli süre almış.")
        elif total_minutes >= 900:
            score += 15
            messages.append("Kaleci için anlamlı süre almış.")
        elif total_minutes >= 300 or total_appearances >= 5:
            score += 8
            messages.append("Kaleci için sınırlı ama anlamlı veri var.")
        else:
            score += 2
            messages.append("Kaleci için dakika verisi düşük.")

        if red_cards == 0:
            score += 5
            messages.append("Disiplin riski düşük.")
        elif red_cards == 1:
            score += 2
            messages.append("Bir kırmızı kart kaydı var.")
        else:
            messages.append("Kırmızı kart riski dikkat gerektiriyor.")

        return {
            "score": min(score, 30),
            "max_score": 30,
            "message": " ".join(messages)
        }

    def _performance_fit_score(self, player, position_need=None):
        need_group = self._detect_need_group(position_need)

        if need_group in ["winger", "striker", "attacking_midfield"]:
            result = self._performance_fit_score_for_attacker(player)
            result["performance_profile"] = "attacker"
            return result

        if need_group in ["midfield", "defensive_midfield"]:
            result = self._performance_fit_score_for_midfielder(player)
            result["performance_profile"] = "midfielder"
            return result

        if need_group in ["center_back", "full_back"]:
            result = self._performance_fit_score_for_defender(player)
            result["performance_profile"] = "defender"
            return result

        if need_group == "goalkeeper":
            result = self._performance_fit_score_for_goalkeeper(player)
            result["performance_profile"] = "goalkeeper"
            return result

        result = self._performance_fit_score_for_attacker(player)
        result["performance_profile"] = "general"
        return result

    def _source_fit_score(self, player):
        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))
        data_quality_level = self._to_number(player.get("data_quality_level"), 1)

        score = 0
        messages = []

        if has_transfermarkt_source:
            score += 8
            messages.append("Transfermarkt kaynağı var.")
        else:
            messages.append("Transfermarkt kaynağı yok.")

        if has_performance_data:
            score += 8
            messages.append("Performans verisi var.")
        else:
            messages.append("Performans verisi yok.")

        if data_quality_level >= 3:
            score += 4
            messages.append("Veri kalitesi iyi.")
        elif data_quality_level == 2:
            score += 2
            messages.append("Veri kalitesi orta.")
        else:
            messages.append("Veri kalitesi düşük.")

        return {
            "score": min(score, 20),
            "max_score": 20,
            "message": " ".join(messages)
        }

    def _position_fit_score(self, player, position_need):
        if not position_need:
            return {
                "score": 10,
                "max_score": 20,
                "message": "Pozisyon ihtiyacı belirtilmediği için nötr pozisyon puanı verildi."
            }

        if self._position_matches_need(player, position_need):
            return {
                "score": 20,
                "max_score": 20,
                "message": "Oyuncu pozisyon ihtiyacıyla eşleşiyor."
            }

        return {
            "score": 3,
            "max_score": 20,
            "message": "Oyuncu pozisyon ihtiyacıyla doğrudan eşleşmiyor. Bu yüzden düşük pozisyon uyumu verildi fakat aday havuzundan çıkarılmadı."
        }

    def _build_team_fit_decision(self, final_score, confidence_level, position_match=True):
        if not position_match and final_score >= 70:
            return {
                "decision": "Güçlü ama pozisyon dışı aday",
                "recommendation": "Oyuncu genel olarak güçlü görünüyor fakat istenen pozisyonla doğrudan eşleşmediği için ikinci öncelikli alternatif olarak izlenmeli."
            }

        if final_score >= 80 and confidence_level == "High":
            return {
                "decision": "Takıma güçlü uyum",
                "recommendation": "Kısa listeye üst sıradan eklenebilir."
            }

        if final_score >= 70:
            return {
                "decision": "Takıma uygun aday",
                "recommendation": "Detaylı izleme listesine alınmalı."
            }

        if final_score >= 55:
            return {
                "decision": "Takip edilebilir aday",
                "recommendation": "Ek veri ve maç takibiyle değerlendirilmeli."
            }

        if final_score >= 40:
            return {
                "decision": "Sınırlı uyum",
                "recommendation": "Ana hedef değil; sadece alternatif havuzda tutulabilir."
            }

        return {
            "decision": "Zayıf uyum",
            "recommendation": "Bu ihtiyaç için düşük öncelikli."
        }

    def _confidence_level(self, player):
        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))
        total_minutes = self._to_number(player.get("total_minutes"), 0)

        if has_transfermarkt_source and has_performance_data and total_minutes >= 900:
            return "High"

        if has_transfermarkt_source or has_performance_data or total_minutes >= 300:
            return "Medium"

        return "Low"

    def _calculate_weighted_score(self, component_scores, weight_profile):
        weights = weight_profile.get("weights", {})

        normalized_position = component_scores["position"]["score"] / component_scores["position"]["max_score"]
        normalized_age = component_scores["age"]["score"] / component_scores["age"]["max_score"]
        normalized_market = component_scores["market"]["score"] / component_scores["market"]["max_score"]
        normalized_performance = component_scores["performance"]["score"] / component_scores["performance"]["max_score"]
        normalized_source = component_scores["source"]["score"] / component_scores["source"]["max_score"]

        weighted_position = normalized_position * weights.get("position", 0)
        weighted_age = normalized_age * weights.get("age", 0)
        weighted_market = normalized_market * weights.get("market", 0)
        weighted_performance = normalized_performance * weights.get("performance", 0)
        weighted_source = normalized_source * weights.get("source", 0)

        final_score = (
            weighted_position
            + weighted_age
            + weighted_market
            + weighted_performance
            + weighted_source
        )

        return {
            "final_score": round(max(0, min(100, final_score)), 2),
            "weighted_parts": {
                "position": round(weighted_position, 2),
                "age": round(weighted_age, 2),
                "market": round(weighted_market, 2),
                "performance": round(weighted_performance, 2),
                "source": round(weighted_source, 2)
            }
        }

    def _calculate_team_fit_score(
        self,
        player,
        team_name=None,
        position_need=None,
        max_market_value=None,
        preferred_age_max=None,
        weight_profile_mode=None
    ):
        position_match = self._position_matches_need(
            player=player,
            position_need=position_need
        )

        weight_profile = self._get_weight_profile(
            position_need=position_need,
            weight_profile_mode=weight_profile_mode
        )

        position_fit = self._position_fit_score(
            player=player,
            position_need=position_need
        )

        age_fit = self._age_fit_score(
            player=player,
            preferred_age_max=preferred_age_max
        )

        market_value_fit = self._market_value_fit_score(
            player=player,
            max_market_value=max_market_value
        )

        performance_fit = self._performance_fit_score(
            player=player,
            position_need=position_need
        )

        source_fit = self._source_fit_score(
            player=player
        )

        component_scores = {
            "position": position_fit,
            "age": age_fit,
            "market": market_value_fit,
            "performance": performance_fit,
            "source": source_fit
        }

        weighted_score = self._calculate_weighted_score(
            component_scores=component_scores,
            weight_profile=weight_profile
        )

        final_score = weighted_score["final_score"]
        confidence_level = self._confidence_level(player)

        decision = self._build_team_fit_decision(
            final_score=final_score,
            confidence_level=confidence_level,
            position_match=position_match
        )

        player_name = player.get("player_name") or "Oyuncu"
        target_team = team_name or "seçilen takım"
        target_position = position_need or "genel ihtiyaç"

        position_match_label = (
            "Pozisyon ihtiyacıyla eşleşiyor"
            if position_match
            else "Pozisyon ihtiyacıyla doğrudan eşleşmiyor"
        )

        summary = (
            f"{player_name} için {target_team} takımına uyum skoru {final_score} olarak hesaplandı. "
            f"Pozisyon ihtiyacı: {target_position}. "
            f"Ağırlık profili: {weight_profile.get('profile_name')}. "
            f"Pozisyon durumu: {position_match_label}. "
            f"Güven seviyesi: {confidence_level}."
        )

        weighted_parts = weighted_score["weighted_parts"]
        weights = weight_profile["weights"]

        return {
            "team_fit_score": final_score,
            "confidence_level": confidence_level,
            "position_match": position_match,
            "position_match_label": position_match_label,
            "weight_profile": weight_profile,
            "decision": decision,
            "summary": summary,
            "breakdown": [
                {
                    "label": "Pozisyon uyumu",
                    "score": position_fit["score"],
                    "max_score": position_fit["max_score"],
                    "weight": weights.get("position"),
                    "weighted_score": weighted_parts.get("position"),
                    "message": position_fit["message"]
                },
                {
                    "label": "Yaş uyumu",
                    "score": age_fit["score"],
                    "max_score": age_fit["max_score"],
                    "weight": weights.get("age"),
                    "weighted_score": weighted_parts.get("age"),
                    "message": age_fit["message"]
                },
                {
                    "label": "Piyasa değeri uyumu",
                    "score": market_value_fit["score"],
                    "max_score": market_value_fit["max_score"],
                    "weight": weights.get("market"),
                    "weighted_score": weighted_parts.get("market"),
                    "message": market_value_fit["message"]
                },
                {
                    "label": "Performans uyumu",
                    "score": performance_fit["score"],
                    "max_score": performance_fit["max_score"],
                    "weight": weights.get("performance"),
                    "weighted_score": weighted_parts.get("performance"),
                    "performance_profile": performance_fit.get("performance_profile"),
                    "message": performance_fit["message"]
                },
                {
                    "label": "Veri güvenilirliği",
                    "score": source_fit["score"],
                    "max_score": source_fit["max_score"],
                    "weight": weights.get("source"),
                    "weighted_score": weighted_parts.get("source"),
                    "message": source_fit["message"]
                }
            ]
        }

    def search_teams(self, keyword="", limit=20):
        safe_keyword = (keyword or "").strip()
        safe_limit = max(1, min(int(limit or 20), 50))

        where_sql = ""
        query_params = []

        if safe_keyword:
            where_sql = "WHERE LOWER(t.team_name) LIKE LOWER(%s)"
            query_params.append(f"%{safe_keyword}%")

        sql = f"""
            SELECT
                t.id,
                t.team_name,
                NULL::TEXT AS country_name,
                COALESCE(source_info.source_codes, '-') AS source_code,
                NULL::TEXT AS data_quality_level
            FROM unified_teams t
            LEFT JOIN LATERAL (
                SELECT
                    STRING_AGG(DISTINCT ds.source_code, ', ') AS source_codes
                FROM unified_external_mappings em
                LEFT JOIN unified_data_sources ds ON ds.id = em.source_id
                WHERE em.entity_type = 'team'
                  AND em.unified_entity_id = t.id
            ) source_info ON TRUE
            {where_sql}
            ORDER BY
                CASE
                    WHEN LOWER(t.team_name) = LOWER(%s) THEN 1
                    WHEN LOWER(t.team_name) LIKE LOWER(%s) THEN 2
                    ELSE 3
                END,
                t.team_name ASC
            LIMIT %s
        """

        exact_keyword = safe_keyword if safe_keyword else ""
        starts_keyword = f"{safe_keyword}%" if safe_keyword else "%"

        query_params.extend([exact_keyword, starts_keyword, safe_limit])

        conn = None
        cursor = None

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(sql, query_params)

            columns = [description[0] for description in cursor.description]
            rows = cursor.fetchall()

            teams = []

            for row in rows:
                item = {}

                for index, column in enumerate(columns):
                    value = row[index]
                    item[column] = self._clean_value(value)

                teams.append(item)

            return {
                "ok": True,
                "count": len(teams),
                "data": teams,
                "message": "Team Fit takım araması tamamlandı."
            }

        except Exception as exc:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": f"Team Fit takım araması başarısız oldu: {exc}"
            }

        finally:
            if cursor:
                cursor.close()

            if conn:
                conn.close()
    def search_candidate_players(
        self,
        keyword=None,
        position_need=None,
        limit=50,
        weight_profile_mode=None
    ):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            params = []
            where_parts = []

            if keyword:
                search_value = f"%{keyword}%"
                where_parts.append(
                    """
                    (
                        LOWER(COALESCE(p.player_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.display_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(current_team.team_name, '')) LIKE LOWER(%s)
                    )
                    """
                )
                params.extend([search_value, search_value, search_value])

            where_sql = ""

            if where_parts:
                where_sql = "WHERE " + " AND ".join(where_parts)

            params.append(limit)

            query = f"""
                WITH player_base AS (
                    SELECT
                        p.*,
                        CASE
                            WHEN p.date_of_birth IS NULL THEN NULL
                            WHEN SUBSTRING(p.date_of_birth::text FROM 1 FOR 10) ~ '^\\d{{4}}-\\d{{2}}-\\d{{2}}$'
                                THEN SUBSTRING(p.date_of_birth::text FROM 1 FOR 10)::date
                            ELSE NULL
                        END AS safe_birth_date
                    FROM unified_players p
                )

                SELECT
                    p.id,
                    p.player_name,
                    p.display_name,
                    CASE
                        WHEN p.safe_birth_date IS NULL THEN NULL
                        ELSE EXTRACT(YEAR FROM AGE(CURRENT_DATE, p.safe_birth_date))::INT
                    END AS age,
                    p.primary_position,
                    p.detailed_position,
                    p.preferred_foot,
                    p.height,
                    p.data_quality_level,

                    nationality_country.country_name AS nationality_country,
                    current_team.team_name AS current_team_name,

                    latest_value.market_value AS latest_market_value,
                    latest_value.currency AS latest_market_value_currency,
                    latest_value.market_value_date AS latest_market_value_date,

                    performance.total_appearances,
                    performance.total_minutes,
                    performance.total_goals,
                    performance.total_assists,
                    performance.total_yellow_cards,
                    performance.total_red_cards,
                    performance.goal_contributions,
                    performance.goals_per_90,
                    performance.assists_per_90,
                    performance.goal_contributions_per_90,

                    source_info.source_codes,
                    source_info.source_names,

                    CASE
                        WHEN COALESCE(source_info.source_codes, '') ILIKE '%%TRANSFERMARKT%%'
                            THEN TRUE
                        ELSE FALSE
                    END AS has_transfermarkt_source,

                    CASE
                        WHEN COALESCE(performance.total_minutes, 0) > 0
                            OR COALESCE(performance.total_appearances, 0) > 0
                            THEN TRUE
                        ELSE FALSE
                    END AS has_performance_data

                FROM player_base p

                LEFT JOIN unified_countries nationality_country
                    ON nationality_country.id = p.nationality_country_id

                LEFT JOIN LATERAL (
                    SELECT
                        t.team_name
                    FROM unified_player_team_history h
                    JOIN unified_teams t
                        ON t.id = h.team_id
                    WHERE h.player_id = p.id
                    ORDER BY h.is_current DESC, h.id DESC
                    LIMIT 1
                ) current_team ON TRUE

                LEFT JOIN LATERAL (
                    SELECT
                        mv.market_value,
                        mv.currency,
                        mv.market_value_date
                    FROM unified_player_market_values mv
                    WHERE mv.player_id = p.id
                    ORDER BY mv.id DESC
                    LIMIT 1
                ) latest_value ON TRUE

                LEFT JOIN LATERAL (
                    SELECT
                        COALESCE(SUM(s.appearances), 0)::INT AS total_appearances,
                        COALESCE(SUM(s.minutes_played), 0)::INT AS total_minutes,
                        COALESCE(SUM(s.goals), 0)::INT AS total_goals,
                        COALESCE(SUM(s.assists), 0)::INT AS total_assists,
                        COALESCE(SUM(s.yellow_cards), 0)::INT AS total_yellow_cards,
                        COALESCE(SUM(s.red_cards), 0)::INT AS total_red_cards,
                        (
                            COALESCE(SUM(s.goals), 0)
                            + COALESCE(SUM(s.assists), 0)
                        )::INT AS goal_contributions,
                        CASE
                            WHEN COALESCE(SUM(s.minutes_played), 0) > 0
                                THEN ROUND((COALESCE(SUM(s.goals), 0)::NUMERIC * 90) / COALESCE(SUM(s.minutes_played), 0), 2)
                            ELSE NULL
                        END AS goals_per_90,
                        CASE
                            WHEN COALESCE(SUM(s.minutes_played), 0) > 0
                                THEN ROUND((COALESCE(SUM(s.assists), 0)::NUMERIC * 90) / COALESCE(SUM(s.minutes_played), 0), 2)
                            ELSE NULL
                        END AS assists_per_90,
                        CASE
                            WHEN COALESCE(SUM(s.minutes_played), 0) > 0
                                THEN ROUND(((COALESCE(SUM(s.goals), 0) + COALESCE(SUM(s.assists), 0))::NUMERIC * 90) / COALESCE(SUM(s.minutes_played), 0), 2)
                            ELSE NULL
                        END AS goal_contributions_per_90
                    FROM unified_player_season_stats s
                    WHERE s.player_id = p.id
                ) performance ON TRUE

                LEFT JOIN LATERAL (
                    SELECT
                        STRING_AGG(DISTINCT ds.source_code, ', ') AS source_codes,
                        STRING_AGG(DISTINCT ds.source_name, ', ') AS source_names
                    FROM unified_external_mappings m
                    JOIN unified_data_sources ds
                        ON ds.id = m.source_id
                    WHERE m.entity_type = 'player'
                    AND m.unified_entity_id = p.id
                ) source_info ON TRUE

                {where_sql}

                ORDER BY
                    CASE
                        WHEN COALESCE(performance.total_minutes, 0) > 0
                            OR COALESCE(performance.total_appearances, 0) > 0
                            THEN 1
                        ELSE 0
                    END DESC,
                    CASE
                        WHEN COALESCE(source_info.source_codes, '') ILIKE '%%TRANSFERMARKT%%'
                            THEN 1
                        ELSE 0
                    END DESC,
                    performance.goal_contributions DESC NULLS LAST,
                    performance.total_minutes DESC NULLS LAST,
                    latest_value.market_value ASC NULLS LAST,
                    p.player_name
                LIMIT %s;
            """

            data = self._fetch_all(
                cursor=cursor,
                query=query,
                params=tuple(params)
            )

            position_terms = self._get_position_search_terms(position_need)

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "position_terms": position_terms,
                "weight_profile_mode": self._normalize_weight_profile_mode(weight_profile_mode),
                "weight_profile": self._get_weight_profile(position_need, weight_profile_mode),
                "message": "Takım uyumu için geniş aday havuzu getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "position_terms": [],
                "weight_profile_mode": self._normalize_weight_profile_mode(weight_profile_mode),
                "weight_profile": self._get_weight_profile(position_need, weight_profile_mode),
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def analyze_team_fit(
        self,
        team_name=None,
        position_need=None,
        keyword=None,
        max_market_value=None,
        preferred_age_max=None,
        limit=30,
        weight_profile_mode=None
    ):
        candidate_result = self.search_candidate_players(
            keyword=keyword,
            position_need=position_need,
            limit=max(limit, 200),
            weight_profile_mode=weight_profile_mode
        )

        if not candidate_result.get("ok"):
            return candidate_result

        players = candidate_result.get("data", [])
        score_service = UnifiedScoutScoreService()

        analyzed_players = []

        for player in players:
            scout_score = score_service.calculate_score(player)

            fit_result = self._calculate_team_fit_score(
                player=player,
                team_name=team_name,
                position_need=position_need,
                max_market_value=max_market_value,
                preferred_age_max=preferred_age_max,
                weight_profile_mode=weight_profile_mode
            )

            enriched_player = dict(player)
            enriched_player["scout_score_v2"] = scout_score.get("score")
            enriched_player["scout_grade_v2"] = scout_score.get("grade")
            enriched_player["score_level_v2"] = scout_score.get("score_level")
            enriched_player["confidence_level_v2"] = scout_score.get("confidence_level")
            enriched_player["position_match"] = fit_result.get("position_match")
            enriched_player["position_match_label"] = fit_result.get("position_match_label")
            enriched_player["weight_profile"] = fit_result.get("weight_profile")
            enriched_player["team_fit_score"] = fit_result.get("team_fit_score")
            enriched_player["team_fit_confidence"] = fit_result.get("confidence_level")
            enriched_player["team_fit_decision"] = fit_result.get("decision")
            enriched_player["team_fit_summary"] = fit_result.get("summary")
            enriched_player["team_fit_breakdown"] = fit_result.get("breakdown")

            analyzed_players.append(enriched_player)

        analyzed_players.sort(
            key=lambda item: (
                1 if item.get("position_match") else 0,
                item.get("team_fit_score") or 0,
                item.get("scout_score_v2") or 0,
                item.get("goal_contributions") or 0,
                item.get("total_minutes") or 0
            ),
            reverse=True
        )

        analyzed_players = analyzed_players[:limit]

        return {
            "ok": True,
            "count": len(analyzed_players),
            "team_name": team_name,
            "position_need": position_need,
            "position_terms": candidate_result.get("position_terms", []),
            "weight_profile_mode": candidate_result.get("weight_profile_mode"),
            "weight_profile": candidate_result.get("weight_profile"),
            "available_weight_profiles": self.get_available_weight_profiles().get("data", []),
            "keyword": keyword,
            "max_market_value": max_market_value,
            "preferred_age_max": preferred_age_max,
            "data": analyzed_players,
            "message": "Takım uyumu analizi seçilebilir ağırlık profiliyle tamamlandı."
        }