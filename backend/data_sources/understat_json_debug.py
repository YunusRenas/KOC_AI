import re
import urllib.request


def understat_json_kontrol_et(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,tr;q=0.8"
    }

    request = urllib.request.Request(url, headers=headers)

    with urllib.request.urlopen(request, timeout=20) as response:
        html = response.read().decode("utf-8", errors="ignore")

    print("Sayfa okundu.")
    print("HTML uzunluğu:", len(html))

    print("\nJSON.parse sayısı:", html.count("JSON.parse"))

    print("\n--- JSON.parse geçen yerler ---")

    eslesmeler = list(re.finditer("JSON.parse", html))

    for index, eslesme in enumerate(eslesmeler, start=1):
        baslangic = max(0, eslesme.start() - 300)
        bitis = min(len(html), eslesme.end() + 500)

        parca = html[baslangic:bitis]

        print("\n==============================")
        print(f"JSON.parse örnek {index}")
        print("==============================")
        print(parca)


if __name__ == "__main__":
    understat_json_kontrol_et(
        "https://understat.com/league/EPL/2024"
    )