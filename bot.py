import os
import json
import firebase_admin
from firebase_admin import credentials, db
import requests
from bs4 import BeautifulSoup
import re
import hashlib
import time
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Inisialisasi Firebase (Mendukung file lokal atau Environment Variable)
if os.path.exists("serviceAccountKey.json"):
    cred = credentials.Certificate("serviceAccountKey.json")
else:
    key_dict = json.loads(os.environ.get("FIREBASE_KEY_JSON"))
    cred = credentials.Certificate(key_dict)

firebase_admin.initialize_app(cred, {
    'databaseURL': 'https://loker-majalengka-default-rtdb.asia-southeast1.firebasedatabase.app'
})

def parse_contact_info(text, original_url):
    """Mendeteksi WhatsApp, Email, atau Link Pendaftaran."""
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    phone_pattern = r'(?:08|\+?628)[0-9\s-]{8,13}'

    emails = re.findall(email_pattern, text)
    phones = re.findall(phone_pattern, text)

    if emails:
        hrd_email = emails[0]
        return {
            "type": "EMAIL",
            "info": f"Kirim CV ke Email: {hrd_email}",
            "link": f"mailto:{hrd_email}?subject=Lamaran%20Pekerjaan"
        }
    elif phones:
        clean_phone = re.sub(r'[^0-9]', '', phones[0])
        if clean_phone.startswith('08'):
            clean_phone = '628' + clean_phone[2:]
        return {
            "type": "WHATSAPP",
            "info": f"Hubungi via WA (+{clean_phone})",
            "link": f"https://api.whatsapp.com/send?phone={clean_phone}&text=Halo,%20saya%20ingin%20melamar%20pekerjaan"
        }
    else:
        return {
            "type": "WEBSITE/FORM",
            "info": "Lamar via Halaman / Web Resmi",
            "link": original_url
        }

def scrape_official_jobs(search_query, platform_label):
    print(f"\n🔍 Searching [{platform_label}]: {search_query}")
    ref = db.reference('jobs')

    search_url = "https://lite.duckduckgo.com/lite/"
    payload = {'q': search_query}
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        response = requests.post(search_url, data=payload, headers=headers, verify=False, timeout=15)
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            rows = soup.find_all('td', class_='result-snippet')
            links = soup.find_all('a', class_='result-link')

            inserted_count = 0

            for i in range(min(len(rows), len(links))):
                title = links[i].text.strip()
                link = links[i]['href']
                snippet = rows[i].text.strip()

                contact = parse_contact_info(snippet, link)
                job_id = hashlib.md5(f"{title}-{link}".encode()).hexdigest()

                clean_title = title.split("-")[0].replace("...","").strip() if "-" in title else title

                if not ref.child(job_id).get():
                    ref.child(job_id).set({
                        'title': clean_title[:70],
                        'company': platform_label,
                        'location': "Majalengka / Cirebon",
                        'description': snippet[:250] + "...",
                        'apply_type': contact['type'],
                        'apply_info': contact['info'],
                        'link': contact['link'],
                        'created_at': int(time.time() * 1000)
                    })
                    print(f"  ✅ Ditambahkan: {clean_title[:45]}...")
                    inserted_count += 1

            print(f"  🎉 Sukses menyimpan {inserted_count} loker dari {platform_label}.")
        else:
            print(f"  ⚠️ HTTP Status: {response.status_code}")

    except Exception as e:
        print(f"  ❌ Error: {e}")

def main():
    print("🚀 Bot Loker Majalengka (PT, UMKM, Cafe & Disnaker) Aktif!")
    
    # Target Pencarian: Dari PT Besar sampai Usaha Kecil/Toko/Cafe
    targets = [
        # 1. Instagram Disnaker & Pemkab Majalengka
        ("site:instagram.com disnaker majalengka loker", "Disnaker Majalengka"),
        
        # 2. Instagram PT / Pabrik / Industri Besar
        ("site:instagram.com loker pt pabrik majalengka", "Pabrik / PT Besar"),
        
        # 3. Instagram Usaha Kecil / Toko / Cafe / Resto / Olshop (UMKM)
        ("site:instagram.com loker toko cafe resto majalengka", "UMKM / Toko / Cafe"),
        ("site:instagram.com butuh karyawan toko majalengka cirebon", "Lowongan Toko & Resto"),
        
        # 4. Facebook Groups & Fanpage Loker Harian / Usaha Kecil
        ("site:facebook.com loker majalengka toko warung cafe", "Facebook Loker Usaha Lokal"),
        
        # 5. Web Resmi Pemerintah & CPNS
        ("site:majalengkakab.go.id loker disnaker", "Portal Resmi Pemkab")
    ]

    while True:
        print(f"\n[⏱️ {time.strftime('%H:%M:%S')}] --- Memulai Pemindaian Loker Semua Sektor ---")
        for query, label in targets:
            scrape_official_jobs(query, label)
            time.sleep(4)
            
        print("\n💤 Pemindaian selesai. Menunggu 1 jam untuk update berikutnya...")
        time.sleep(3600)

if __name__ == "__main__":
    main()