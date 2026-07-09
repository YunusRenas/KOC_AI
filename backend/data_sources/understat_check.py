import json
import re
import urllib.request


def understat_oyuncu_verisini_cek(url):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,tr;q=0.8"
        }

        request = urllib.request.Request(url, headers=headers)

        with urllib.request.urlopen(request, timeout=20) as response:
            html = response.read().decode("utf-8", errors="ignore")

        print("Understat sayfası başarıyla okundu.")
        print("HTML uzunluğu:", len(html))

        print("\nKontrol:")
        print("playersData kelimesi var mı?:", "playersData" in html)
        print("JSON.parse kelimesi var mı?:", "JSON.parse" in html)

        # Daha esnek arama
        desenler = [
            r"var\s+playersData\s*=\s*JSON\.parse\('([^']+)'\)",
            r"playersData\s*=\s*JSON\.parse\('([^']+)'\)",
            r"playersData\s*=\s*JSON\.parse\(\"([^\"]+)\"\)"
        ]

        ham_veri = None

        for desen in desenler:
            eslesme = re.search(desen, html, re.DOTALL)

            if eslesme:
                ham_veri = eslesme.group(1)
                break

        if ham_veri is None:
            print("\nplayersData yine bulunamadı.")

            print("\nHTML içinde ilk 2000 karakter:")
            print(html[:2000])

            print("\nHTML içinde 'Data' geçen yerlerden örnek:")
            for kelime in ["players", "Data", "teamsData", "datesData"]:
                index = html.find(kelime)

                if index != -1:
                    print(f"\n'{kelime}' bulunduğu yer:")
                    print(html[index:index + 500])
                else:
                    print(f"\n'{kelime}' bulunamadı.")

            return None

        temiz_json = ham_veri.encode("utf-8").decode("unicode_escape")
        oyuncular = json.loads(temiz_json)

        print("\nOyuncu verisi başarıyla çözüldü.")
        print("Oyuncu sayısı:", len(oyuncular))

        print("\nİlk 10 oyuncu:")
        for oyuncu in oyuncular[:10]:
            print(
                oyuncu.get("player_name"),
                "| Takım:",
                oyuncu.get("team_title"),
                "| Maç:",
                oyuncu.get("games"),
                "| Dakika:",
                oyuncu.get("time"),
                "| Gol:",
                oyuncu.get("goals"),
                "| Asist:",
                oyuncu.get("assists"),
                "| xG:",
                oyuncu.get("xG"),
                "| xA:",
                oyuncu.get("xA"),
                "| Şut:",
                oyuncu.get("shots"),
                "| Key Pass:",
                oyuncu.get("key_passes")
            )

        return oyuncular

    except Exception as e:
        print("Understat verisi okunurken hata oluştu:")
        print(repr(e))
        return None


if __name__ == "__main__":
    understat_oyuncu_verisini_cek(
        "https://understat.com/league/EPL/2024"
    )