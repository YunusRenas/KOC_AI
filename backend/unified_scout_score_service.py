class UnifiedScoutScoreService:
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

    def _detect_position_group(self, player):
        primary_position = self._to_text(player.get("primary_position")).lower()
        detailed_position = self._to_text(player.get("detailed_position")).lower()

        joined_position = f"{primary_position} {detailed_position}"

        if any(word in joined_position for word in ["attack", "forward", "winger", "striker", "centre-forward"]):
            return "attack"

        if any(word in joined_position for word in ["midfield", "am", "dm", "cm"]):
            return "midfield"

        if any(word in joined_position for word in ["defender", "back", "centre-back", "left-back", "right-back"]):
            return "defender"

        if any(word in joined_position for word in ["goalkeeper", "keeper"]):
            return "goalkeeper"

        return "unknown"

    def _score_age(self, player):
        age = self._to_number(player.get("age"), None)

        if age is None:
            return {
                "score": 4,
                "max_score": 15,
                "label": "Yaş puanı",
                "message": "Yaş bilgisi eksik olduğu için düşük yaş puanı verildi."
            }

        if 16 <= age <= 21:
            score = 15
            message = "Çok genç ve gelişim potansiyeli yüksek."
        elif 22 <= age <= 24:
            score = 13
            message = "Genç ve gelişim potansiyeli güçlü."
        elif 25 <= age <= 27:
            score = 10
            message = "Fiziksel olgunluk ve performans dengesi iyi."
        elif 28 <= age <= 31:
            score = 7
            message = "Tecrübeli ama gelişim potansiyeli sınırlı."
        elif 32 <= age <= 35:
            score = 4
            message = "Yaş riski artıyor."
        else:
            score = 2
            message = "Yaş profili scout önceliği açısından riskli."

        return {
            "score": score,
            "max_score": 15,
            "label": "Yaş puanı",
            "message": message
        }

    def _score_data_quality(self, player):
        data_quality_level = self._to_number(player.get("data_quality_level"), 1)
        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))

        score = 0
        messages = []

        if data_quality_level >= 3:
            score += 8
            messages.append("Veri kalite seviyesi iyi.")
        elif data_quality_level == 2:
            score += 5
            messages.append("Veri kalite seviyesi orta.")
        else:
            score += 2
            messages.append("Veri kalite seviyesi düşük.")

        if has_transfermarkt_source:
            score += 6
            messages.append("Transfermarkt kaynağı var.")
        else:
            messages.append("Transfermarkt kaynağı yok.")

        if has_performance_data:
            score += 6
            messages.append("Performans verisi var.")
        else:
            messages.append("Performans verisi yok.")

        return {
            "score": min(score, 20),
            "max_score": 20,
            "label": "Veri güvenilirliği puanı",
            "message": " ".join(messages)
        }

    def _score_market_value(self, player):
        market_value = self._to_number(player.get("latest_market_value"), None)

        if market_value is None:
            return {
                "score": 3,
                "max_score": 15,
                "label": "Piyasa değeri puanı",
                "message": "Piyasa değeri bilgisi eksik."
            }

        if market_value <= 1_000_000:
            score = 15
            message = "Düşük maliyetli fırsat oyuncusu olabilir."
        elif market_value <= 5_000_000:
            score = 13
            message = "Maliyet/fırsat dengesi iyi görünüyor."
        elif market_value <= 15_000_000:
            score = 9
            message = "Orta seviye piyasa değeri."
        elif market_value <= 40_000_000:
            score = 6
            message = "Piyasa değeri yüksek; transfer maliyeti artabilir."
        else:
            score = 3
            message = "Çok yüksek piyasa değeri; fırsat oyuncusu profili zayıf."

        return {
            "score": score,
            "max_score": 15,
            "label": "Piyasa değeri puanı",
            "message": message
        }

    def _score_performance_attack(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        total_goals = self._to_number(player.get("total_goals"), 0)
        total_assists = self._to_number(player.get("total_assists"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(player.get("goal_contributions_per_90"), 0)

        score = 0
        messages = []

        if total_minutes >= 1800:
            score += 10
            messages.append("Düzenli süre almış.")
        elif total_minutes >= 900:
            score += 7
            messages.append("Orta seviyede süre almış.")
        elif total_minutes >= 300:
            score += 4
            messages.append("Sınırlı ama anlamlı süre almış.")
        else:
            score += 1
            messages.append("Süre düşük.")

        if goal_contributions >= 25:
            score += 12
            messages.append("Gol/asist katkısı çok güçlü.")
        elif goal_contributions >= 15:
            score += 9
            messages.append("Gol/asist katkısı iyi.")
        elif goal_contributions >= 8:
            score += 6
            messages.append("Skor katkısı takip edilebilir.")
        elif goal_contributions >= 3:
            score += 3
            messages.append("Skor katkısı düşük-orta.")
        else:
            messages.append("Skor katkısı zayıf veya veri eksik.")

        if goal_contributions_per_90 >= 0.75:
            score += 8
            messages.append("90 dakika başına katkı çok iyi.")
        elif goal_contributions_per_90 >= 0.45:
            score += 6
            messages.append("90 dakika başına katkı iyi.")
        elif goal_contributions_per_90 >= 0.25:
            score += 3
            messages.append("90 dakika başına katkı orta.")
        else:
            messages.append("90 dakika başına katkı zayıf veya yok.")

        if total_goals >= 10:
            score += 3
            messages.append("Gol üretimi olumlu.")
        elif total_assists >= 10:
            score += 3
            messages.append("Asist üretimi olumlu.")

        return {
            "score": min(score, 35),
            "max_score": 35,
            "label": "Hücum performansı puanı",
            "message": " ".join(messages)
        }

    def _score_performance_midfield(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        total_assists = self._to_number(player.get("total_assists"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        assists_per_90 = self._to_number(player.get("assists_per_90"), 0)

        score = 0
        messages = []

        if total_minutes >= 2200:
            score += 13
            messages.append("Orta saha için süre çok güçlü.")
        elif total_minutes >= 1200:
            score += 10
            messages.append("Orta saha için süre iyi.")
        elif total_minutes >= 500:
            score += 6
            messages.append("Orta seviye süre almış.")
        else:
            score += 2
            messages.append("Süre düşük.")

        if total_assists >= 10:
            score += 10
            messages.append("Asist katkısı güçlü.")
        elif total_assists >= 5:
            score += 7
            messages.append("Asist katkısı iyi.")
        elif total_assists >= 2:
            score += 4
            messages.append("Asist katkısı sınırlı.")
        else:
            messages.append("Asist katkısı yok veya veri eksik.")

        if goal_contributions >= 15:
            score += 7
            messages.append("Toplam skor katkısı iyi.")
        elif goal_contributions >= 8:
            score += 5
            messages.append("Toplam skor katkısı takip edilebilir.")
        elif goal_contributions >= 3:
            score += 3
            messages.append("Skor katkısı düşük-orta.")

        if assists_per_90 >= 0.30:
            score += 5
            messages.append("90 dakika başına asist etkisi iyi.")
        elif assists_per_90 >= 0.15:
            score += 3
            messages.append("90 dakika başına asist etkisi orta.")

        return {
            "score": min(score, 35),
            "max_score": 35,
            "label": "Orta saha performansı puanı",
            "message": " ".join(messages)
        }

    def _score_performance_defender(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        total_yellow_cards = self._to_number(player.get("total_yellow_cards"), 0)
        total_red_cards = self._to_number(player.get("total_red_cards"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)

        score = 0
        messages = []

        if total_minutes >= 2500:
            score += 18
            messages.append("Defans oyuncusu için çok yüksek süre.")
        elif total_minutes >= 1500:
            score += 14
            messages.append("Defans oyuncusu için iyi süre.")
        elif total_minutes >= 700:
            score += 8
            messages.append("Orta seviye süre.")
        elif total_minutes >= 300:
            score += 4
            messages.append("Sınırlı süre.")
        else:
            score += 1
            messages.append("Süre çok düşük.")

        if total_red_cards == 0:
            score += 6
            messages.append("Kırmızı kart riski görünmüyor.")
        elif total_red_cards == 1:
            score += 2
            messages.append("Kırmızı kart riski sınırlı.")
        else:
            messages.append("Kırmızı kart riski yüksek.")

        if total_yellow_cards <= 5:
            score += 5
            messages.append("Sarı kart seviyesi düşük.")
        elif total_yellow_cards <= 10:
            score += 3
            messages.append("Sarı kart seviyesi orta.")
        else:
            messages.append("Kart riski yüksek olabilir.")

        if goal_contributions >= 5:
            score += 6
            messages.append("Defans için skor katkısı olumlu.")
        elif goal_contributions >= 2:
            score += 3
            messages.append("Defans için sınırlı skor katkısı var.")

        return {
            "score": min(score, 35),
            "max_score": 35,
            "label": "Defans performansı puanı",
            "message": " ".join(messages)
        }

    def _score_performance_goalkeeper(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        total_appearances = self._to_number(player.get("total_appearances"), 0)

        score = 0
        messages = []

        if total_minutes >= 2500:
            score += 25
            messages.append("Kaleci için çok güçlü süre.")
        elif total_minutes >= 1500:
            score += 18
            messages.append("Kaleci için iyi süre.")
        elif total_minutes >= 700:
            score += 10
            messages.append("Kaleci için orta seviye süre.")
        elif total_appearances >= 5:
            score += 6
            messages.append("Sınırlı maç tecrübesi var.")
        else:
            score += 2
            messages.append("Kaleci performans verisi yetersiz.")

        score += 5
        messages.append("Kaleci özel metrikleri henüz sınırlı olduğu için temel süre verisi kullanıldı.")

        return {
            "score": min(score, 35),
            "max_score": 35,
            "label": "Kaleci performansı puanı",
            "message": " ".join(messages)
        }

    def _score_performance_unknown(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)

        score = 0
        messages = []

        if total_minutes >= 1800:
            score += 15
            messages.append("Süre güçlü.")
        elif total_minutes >= 900:
            score += 10
            messages.append("Süre iyi.")
        elif total_minutes >= 300:
            score += 6
            messages.append("Süre sınırlı.")
        else:
            score += 2
            messages.append("Süre düşük.")

        if goal_contributions >= 15:
            score += 12
            messages.append("Skor katkısı iyi.")
        elif goal_contributions >= 5:
            score += 7
            messages.append("Skor katkısı takip edilebilir.")
        elif goal_contributions >= 1:
            score += 3
            messages.append("Skor katkısı düşük.")

        score += 5
        messages.append("Pozisyon belirsiz olduğu için genel performans hesabı kullanıldı.")

        return {
            "score": min(score, 35),
            "max_score": 35,
            "label": "Genel performans puanı",
            "message": " ".join(messages)
        }

    def _score_performance(self, player, position_group):
        if position_group == "attack":
            return self._score_performance_attack(player)

        if position_group == "midfield":
            return self._score_performance_midfield(player)

        if position_group == "defender":
            return self._score_performance_defender(player)

        if position_group == "goalkeeper":
            return self._score_performance_goalkeeper(player)

        return self._score_performance_unknown(player)

    def _calculate_risk_penalty(self, player):
        penalty = 0
        messages = []

        total_minutes = self._to_number(player.get("total_minutes"), 0)
        age = self._to_number(player.get("age"), None)
        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))

        if not has_transfermarkt_source:
            penalty += 6
            messages.append("Transfermarkt kaynağı yok.")

        if not has_performance_data:
            penalty += 8
            messages.append("Performans verisi yok.")

        if total_minutes == 0:
            penalty += 6
            messages.append("Dakika verisi yok.")

        if age is None:
            penalty += 3
            messages.append("Yaş bilgisi eksik.")
        elif age >= 34:
            penalty += 4
            messages.append("Yaş riski yüksek.")

        return {
            "score": penalty,
            "max_score": 20,
            "label": "Risk eksi puanı",
            "message": " ".join(messages) if messages else "Belirgin büyük veri riski yok."
        }

    def _grade_score(self, score):
        if score >= 85:
            return "A"
        if score >= 75:
            return "B+"
        if score >= 65:
            return "B"
        if score >= 55:
            return "C+"
        if score >= 45:
            return "C"

        return "D"

    def _decision_from_score(self, score, grade, risk_penalty):
        if score >= 80 and risk_penalty <= 8:
            return {
                "decision": "Güçlü scout adayı",
                "recommendation": "Detaylı izleme listesine üst sıradan eklenebilir."
            }

        if score >= 65:
            return {
                "decision": "Takip edilebilir aday",
                "recommendation": "Ek maç verisi ve güncel form kontrolüyle izlenmeli."
            }

        if score >= 50:
            return {
                "decision": "Sınırlı ama izlenebilir",
                "recommendation": "Veri kalitesi artırılırsa yeniden değerlendirilmeli."
            }

        return {
            "decision": "Düşük öncelik / veri yetersiz",
            "recommendation": "Şu an güçlü transfer/scout kararı için yeterli sinyal yok."
        }

    def calculate_score(self, player):
        position_group = self._detect_position_group(player)

        age_score = self._score_age(player)
        data_quality_score = self._score_data_quality(player)
        market_value_score = self._score_market_value(player)
        performance_score = self._score_performance(player, position_group)
        risk_penalty = self._calculate_risk_penalty(player)

        raw_score = (
            age_score["score"]
            + data_quality_score["score"]
            + market_value_score["score"]
            + performance_score["score"]
        )

        final_score = raw_score - risk_penalty["score"]

        if final_score < 0:
            final_score = 0

        if final_score > 100:
            final_score = 100

        final_score = round(final_score, 2)
        grade = self._grade_score(final_score)
        decision = self._decision_from_score(
            score=final_score,
            grade=grade,
            risk_penalty=risk_penalty["score"]
        )

        return {
            "ok": True,
            "score": final_score,
            "grade": grade,
            "position_group": position_group,
            "raw_score": round(raw_score, 2),
            "risk_penalty": risk_penalty["score"],
            "breakdown": [
                age_score,
                data_quality_score,
                market_value_score,
                performance_score,
                risk_penalty
            ],
            "decision": decision,
            "message": "Scout Score v2 hesaplandı."
        }

    def score_players(self, players):
        scored_players = []

        for player in players:
            score_result = self.calculate_score(player)

            enriched_player = dict(player)
            enriched_player["scout_score_v2"] = score_result["score"]
            enriched_player["scout_grade_v2"] = score_result["grade"]
            enriched_player["position_group_v2"] = score_result["position_group"]
            enriched_player["score_breakdown_v2"] = score_result["breakdown"]
            enriched_player["score_decision_v2"] = score_result["decision"]

            scored_players.append(enriched_player)

        scored_players.sort(
            key=lambda item: (
                item.get("scout_score_v2") or 0,
                item.get("goal_contributions") or 0,
                item.get("total_minutes") or 0
            ),
            reverse=True
        )

        return scored_players