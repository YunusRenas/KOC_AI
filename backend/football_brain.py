ROLE_KNOWLEDGE = {
    "Advanced Playmaker": {
        "turkish_name": "İleri Oyun Kurucu",
        "description": "Hücum bölgesinde pas, vizyon ve yaratıcılıkla oyunu yönlendiren oyuncu.",
        "ideal_attributes": ["passing", "vision", "first_touch", "decision_making", "dribbling"],
        "strength_explanation": "Bu rol için pas kalitesi, oyun görüşü ve ilk kontrol çok önemlidir.",
        "risk_explanation": "Fiziksel temas, savunma katkısı ve topsuz koşu kalitesi ayrıca izlenmelidir."
    },
    "Inverted Winger": {
        "turkish_name": "İçe Kat Eden Kanat",
        "description": "Kanattan merkeze kat ederek şut, pas ve yaratıcı aksiyon üreten oyuncu.",
        "ideal_attributes": ["dribbling", "finishing", "acceleration", "shooting", "vision"],
        "strength_explanation": "Bu rol için dripling, hızlanma, bitiricilik ve iç koridor kullanımı önemlidir.",
        "risk_explanation": "Çizgi oyunu, savunma dönüşleri ve fiziksel temas ayrıca kontrol edilmelidir."
    },
    "Creative Winger": {
        "turkish_name": "Yaratıcı Kanat",
        "description": "Kanatta dripling, orta, kilit pas ve asist üretimiyle fark yaratan oyuncu.",
        "ideal_attributes": ["dribbling", "crossing", "key_passes", "xa", "vision"],
        "strength_explanation": "Bu rol için adam eksiltme, kilit pas ve asist üretimi kritiktir.",
        "risk_explanation": "Gol tehdidi ve savunma katkısı düşükse takım dengesini etkileyebilir."
    },
    "Goal Scoring Winger": {
        "turkish_name": "Golcü Kanat",
        "description": "Kanattan ceza sahasına girerek gol tehdidi oluşturan oyuncu.",
        "ideal_attributes": ["goals", "xg", "finishing", "shooting", "acceleration"],
        "strength_explanation": "Bu rol için bitiricilik, ceza sahası koşuları ve şut kalitesi önemlidir.",
        "risk_explanation": "Yaratıcılık ve pas katkısı düşükse tek yönlü kalabilir."
    },
    "Box to Box Midfielder": {
        "turkish_name": "İki Yönlü Orta Saha",
        "description": "Hem hücuma hem savunmaya katkı veren, geniş alanda çalışan orta saha.",
        "ideal_attributes": ["stamina", "passing", "tackling", "decision_making", "leadership"],
        "strength_explanation": "Bu rol için dayanıklılık, pas, top kapma ve karar verme önemlidir.",
        "risk_explanation": "Pozisyon disiplini zayıfsa takım savunmasında boşluk yaratabilir."
    },
    "Ball Winning Midfielder": {
        "turkish_name": "Top Kazanan Orta Saha",
        "description": "Pres, müdahale ve top kazanma üzerinden oyunu bozan orta saha.",
        "ideal_attributes": ["tackling", "pressing", "stamina", "strength", "positioning"],
        "strength_explanation": "Bu rol için top kapma, pres, dayanıklılık ve pozisyon alma kritiktir.",
        "risk_explanation": "Pas kalitesi düşükse kazanılan toplar verimli kullanılamayabilir."
    }
}


def rol_bilgisi_getir(role_name):
    return ROLE_KNOWLEDGE.get(role_name)