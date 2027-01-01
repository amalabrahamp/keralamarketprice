import requests
from bs4 import BeautifulSoup
import json
import re
import os
from datetime import datetime
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def get_live_data():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    data = {
        "rss4_kg": 0.0,
        "rss5_kg": 0.0,
        "rss4_quintal": 0.0,
        "rss5_quintal": 0.0,
        "gold_22k_1g": 0,
        "gold_24k_1g": 0,
        "gold_18k_1g": 0,
        "status": "offline_fallback",
        "gold_status": "offline",
        "gold_source": "Kerala Rate",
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
                print(f"✅ റബ്ബർ വില ലഭിച്ചു: RSS-4 ₹{data['rss4_kg']}/kg")
    except Exception as e:
        print("റബ്ബർ വില എടുക്കുന്നതിൽ പിശക്:", e)

    # 2. ജോസ് ആലുക്കാസ് വെബ്സൈറ്റിൽ നിന്ന് 22K, 24K, 18K കേരള സ്വർണ്ണവില എടുക്കുന്നു
    try:
        j_url = "https://www.josalukkasonline.com/gold-rate-today/kerala"
        j_res = requests.get(j_url, headers=headers, timeout=15, verify=False)
        if j_res.status_code == 200:
            soup = BeautifulSoup(j_res.text, 'html.parser')
            page_text = soup.get_text(" ", strip=True)

            m22 = re.search(r'22K\s*Gold\s*/?\s*gram[^\d]*₹?\s*([\d,]+)', page_text, re.IGNORECASE)
            if not m22:
                m22 = re.search(r'22K[^\d]{0,30}₹?\s*([\d,]{4,6})', page_text, re.IGNORECASE)

            m24 = re.search(r'24K\s*Gold\s*/?\s*gram[^\d]*₹?\s*([\d,]+)', page_text, re.IGNORECASE)
            if not m24:
                m24 = re.search(r'24K[^\d]{0,30}₹?\s*([\d,]{4,6})', page_text, re.IGNORECASE)

            m18 = re.search(r'18K\s*Gold\s*/?\s*gram[^\d]*₹?\s*([\d,]+)', page_text, re.IGNORECASE)
            if not m18:
                m18 = re.search(r'18K[^\d]{0,30}₹?\s*([\d,]{4,6})', page_text, re.IGNORECASE)

            if m22:
                data["gold_22k_1g"] = int(m22.group(1).replace(",", ""))
                data["gold_status"] = "live"
                data["gold_source"] = "Kerala Rate"
            if m24:
                data["gold_24k_1g"] = int(m24.group(1).replace(",", ""))
            elif data["gold_22k_1g"] > 0:
                data["gold_24k_1g"] = round(data["gold_22k_1g"] * (24 / 22))
            if m18:
                data["gold_18k_1g"] = int(m18.group(1).replace(",", ""))
            elif data["gold_22k_1g"] > 0:
                data["gold_18k_1g"] = round(data["gold_22k_1g"] * (18 / 22))

            print(f"✅ സ്വർണ്ണവില ലഭിച്ചു: 22K ₹{data['gold_22k_1g']}, 24K ₹{data['gold_24k_1g']}, 18K ₹{data['gold_18k_1g']}")
    except Exception as e:
        print("സ്വർണ്ണവില സ്ക്രാപ്പിംഗിൽ പിശക്:", e)

    # 3. ഫാൾബാക്ക്: Yahoo Finance + FX
    if data["gold_22k_1g"] == 0:
        try:
            g_url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1d&range=1d"
            g_res = requests.get(g_url, headers=headers, timeout=15)
            fx_url = "https://open.er-api.com/v6/latest/USD"
            fx_res = requests.get(fx_url, headers=headers, timeout=15)

            if g_res.status_code == 200 and fx_res.status_code == 200:
                xau_usd = g_res.json()["chart"]["result"][0]["meta"]["regularMarketPrice"]
                usd_to_inr = fx_res.json()["rates"]["INR"]
                price_24k_1g_inr = (xau_usd * usd_to_inr) / 31.1034768
                data["gold_24k_1g"] = round(price_24k_1g_inr)
                data["gold_22k_1g"] = round(price_24k_1g_inr * (22 / 24))
                data["gold_18k_1g"] = round(price_24k_1g_inr * (18 / 24))
                data["gold_status"] = "live"
                data["gold_source"] = "Kerala Rate (approx)"
                print(f"✅ ഫാൾബാക്ക് സ്വർണ്ണവില ലഭിച്ചു: ₹{data['gold_22k_1g']}/g")
        except Exception as e:
            print("ഫാൾബാക്ക് സ്വർണ്ണവില എടുക്കുന്നതിൽ പിശക്:", e)

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    # 4. history.json അപ്ഡേറ്റ് ചെയ്യുന്നു
    history_file = "history.json"
    today_str = datetime.now().strftime("%Y-%m-%d")

    if os.path.exists(history_file):
        with open(history_file, "r", encoding="utf-8") as hf:
            try:
                history = json.load(hf)
            except json.JSONDecodeError:
                history = []
    else:
        history = []

    new_entry = {
        "date": today_str,
        "rss4": data["rss4_kg"],
        "rss5": data["rss5_kg"],
        "gold_22k": data["gold_22k_1g"]
    }

    updated = False
    for entry in history:
        if entry["date"] == today_str:
            entry.update(new_entry)
            updated = True
            break
    if not updated:
        history.append(new_entry)

    history = sorted(history, key=lambda x: x["date"])[-365:]

    with open(history_file, "w", encoding="utf-8") as hf:
        json.dump(history, hf, ensure_ascii=False, indent=4)

    print("data.json അപ്ഡേറ്റ് ചെയ്തു:", json.dumps(data, indent=4, ensure_ascii=False))

if __name__ == "__main__":
    get_live_data()
