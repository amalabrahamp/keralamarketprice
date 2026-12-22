import requests
from bs4 import BeautifulSoup
import json
import re
from datetime import datetime
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def get_live_data():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    data = {
        "rss4_kg": 276.5,
        "rss5_kg": 271.5,
        "rss4_quintal": 27650.0,
        "rss5_quintal": 27150.0,
        "gold_22k_1g": 0,
        "status": "offline_fallback",
        "gold_status": "offline",
        "last_updated": datetime.now().strftime("%d-%m-%Y %I:%M %p")
    }

    # 1. റബ്ബർ ബോർഡിൽ നിന്ന് റബ്ബർ വില എടുക്കുന്നു
    try:
        r_url = "https://rubberboard.gov.in/public?lang=E"
        response = requests.get(r_url, headers=headers, timeout=15, verify=False)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            rows = soup.find_all('tr')
            found_rss4 = False
            found_rss5 = False
            for row in rows:
                cols = row.find_all(['td', 'th'])
                if len(cols) >= 2:
                    category = cols[0].get_text(strip=True).upper().replace(" ", "").replace("-", "")
                    price_text = cols[1].get_text(strip=True).replace(",", "")
                    if category == "RSS4" and not found_rss4:
                        match = re.search(r'(\d+\.?\d*)', price_text)
                        if match:
                            val = float(match.group(1))
                            data["rss4_quintal"] = val
                            data["rss4_kg"] = round(val / 100, 2)
                            found_rss4 = True
                    elif category == "RSS5" and not found_rss5:
                        match = re.search(r'(\d+\.?\d*)', price_text)
                        if match:
                            val = float(match.group(1))
                            data["rss5_quintal"] = val
                            data["rss5_kg"] = round(val / 100, 2)
                            found_rss5 = True
                if found_rss4 and found_rss5:
                    break
            if found_rss4 or found_rss5:
                data["status"] = "live"
    except Exception as e:
        print("റബ്ബർ വില എടുക്കുന്നതിൽ പിശക്:", e)

    # 2. Yahoo Finance (Gold USD) + Exchange Rate API (INR) വഴി 22K സ്വർണ്ണവില എടുക്കുന്നു
    try:
        g_url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1d&range=1d"
        g_res = requests.get(g_url, headers=headers, timeout=15)

        fx_url = "https://open.er-api.com/v6/latest/USD"
        fx_res = requests.get(fx_url, headers=headers, timeout=15)

        if g_res.status_code == 200 and fx_res.status_code == 200:
            xau_usd = g_res.json()["chart"]["result"][0]["meta"]["regularMarketPrice"]
            usd_to_inr = fx_res.json()["rates"]["INR"]

            price_24k_1g_inr = (xau_usd * usd_to_inr) / 31.1034768
            data["gold_22k_1g"] = round(price_24k_1g_inr * (22 / 24))
            data["gold_status"] = "live"
            print(f"✅ സ്വർണ്ണവില ലഭിച്ചു: ₹{data['gold_22k_1g']}/g (22K ഏകദേശ നിരക്ക്)")
        else:
            print(f"API Status - Gold: {g_res.status_code}, FX: {fx_res.status_code}")
    except Exception as e:
        print("സ്വർണ്ണവില എടുക്കുന്നതിൽ പിശക്:", e)

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    print("data.json അപ്ഡേറ്റ് ചെയ്തു:", json.dumps(data, indent=4, ensure_ascii=False))

if __name__ == "__main__":
    get_live_data()