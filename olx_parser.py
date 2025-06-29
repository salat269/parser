import requests
import json
import time
import random
import hashlib
from datetime import datetime
from urllib.parse import quote_plus
import logging
from typing import List
from dataclasses import dataclass
import os
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

import gspread
from google.oauth2.service_account import Credentials
from bs4 import BeautifulSoup

# Логирование
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class AdData:
    title: str
    price: str
    location: str
    date: str
    url: str

class OLXParser:
    def __init__(self):
        self.base_url = "https://www.olx.kz"
        self.search_url = f"{self.base_url}/list/"

        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3',
            'Referer': 'https://www.olx.kz/',
        }

        self.session = requests.Session()
        self.session.headers.update(self.headers)

        self.min_delay = 4
        self.max_delay = 9
        self.request_count = 0
        self.max_requests_per_minute = 10

    def _random_delay(self):
        time.sleep(random.uniform(self.min_delay, self.max_delay))

    def _rate_limit_check(self):
        self.request_count += 1
        if self.request_count >= self.max_requests_per_minute:
            logger.info("Достигнут лимит запросов, ожидание 60 секунд...")
            time.sleep(60)
            self.request_count = 0

    def search_by_keywords(self, keywords: List[str]) -> List[AdData]:
        all_ads = []
        for keyword in keywords:
            logger.info(f"Поиск по ключевому слову: {keyword}")
            ads = self._search_via_scraping(keyword)
            all_ads.extend(ads)
            if keyword != keywords[-1]:
                self._random_delay()
        return all_ads

    def _search_via_scraping(self, keyword: str) -> List[AdData]:
        ads = []
        page = 1
        while True:
            self._rate_limit_check()
            search_query = quote_plus(keyword)
            url = f"{self.search_url}q-{search_query}?page={page}"
            try:
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                page_ads = self._parse_search_page(response.text)
                if not page_ads:
                    logger.info(f"Нет больше объявлений на странице {page}")
                    break
                ads.extend(page_ads)
                logger.info(f"Найдено {len(page_ads)} объявлений на странице {page}")
                page += 1
                self._random_delay()
            except requests.RequestException as e:
                logger.error(f"Ошибка при запросе: {e}")
                break
        return ads

    def _parse_search_page(self, html: str) -> List[AdData]:
        ads = []
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select("div[data-cy='ad-card-title']")

        for card in cards:
            try:
                a_tag = card.select_one("a[href]")
                title_tag = card.select_one("h4")
                price_tag = card.select_one("p[data-testid='ad-price']")
                location_tag = card.find_next("p", {"data-testid": "location-date"})

                title = title_tag.text.strip() if title_tag else None
                price = price_tag.text.strip() if price_tag else None
                url = self.base_url + a_tag['href'] if a_tag and a_tag.get("href") else None
                location_date = location_tag.text.strip() if location_tag else None

                if not (title and price and location_date and url):
                    continue

                if " - " in location_date:
                    location, date = location_date.split(" - ", 1)
                else:
                    location, date = location_date, ""

                ads.append(AdData(
                    title=title,
                    price=price,
                    location=location.strip(),
                    date=date.strip(),
                    url=url
                ))
            except Exception as e:
                logger.warning(f"Ошибка при парсинге карточки: {e}")
        return ads

    def to_json(self, ads: List[AdData]) -> str:
        json_data = []
        for ad in ads:
            ad_dict = {k: v for k, v in ad.__dict__.items() if v}
            json_data.append(ad_dict)
        return json.dumps(json_data, ensure_ascii=False, indent=2)

def hash_ad(ad):
    return hashlib.sha256(f"{ad.title}_{ad.price}".encode("utf-8")).hexdigest()

class GoogleSheetsUploader:
    def __init__(self, credentials_file: str, spreadsheet_id: str):
        self.credentials_file = credentials_file
        self.spreadsheet_id = spreadsheet_id
        self.client = None
        self._authenticate()

    def _authenticate(self):
        try:
            scope = [
                'https://www.googleapis.com/auth/spreadsheets',
                'https://www.googleapis.com/auth/drive'
            ]
            credentials = Credentials.from_service_account_file(
                self.credentials_file, scopes=scope
            )
            logger.info(f"Email сервисного аккаунта: {credentials.service_account_email}")
            logger.info(f"GOOGLE_CREDENTIALS_FILE: {self.credentials_file}")
            logger.info(f"SPREADSHEET_ID: {self.spreadsheet_id}")
            self.client = gspread.authorize(credentials)
            logger.info("Успешная аутентификация в Google Sheets API")
        except Exception as e:
            logger.error(f"Ошибка аутентификации Google Sheets: {e}")

    def upload_data_if_changed(self, ads: List[AdData], worksheet_name: str = "OLX_Data"):
        if not self.client:
            logger.error("Не удалось аутентифицироваться в Google Sheets")
            return False

        try:
            spreadsheet = self.client.open_by_key(self.spreadsheet_id)
            try:
                worksheet = spreadsheet.worksheet(worksheet_name)
            except gspread.WorksheetNotFound:
                worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows="1000", cols="10")
                worksheet.append_row(['Название', 'Цена', 'Местоположение', 'Дата', 'URL', 'Хеш'])

            existing = worksheet.get_all_values()
            existing_hashes = set(row[5] for row in existing[1:] if len(row) > 5)

            new_rows = []
            for ad in ads:
                h = hash_ad(ad)
                if h not in existing_hashes:
                    new_rows.append([
                        ad.title,
                        ad.price,
                        ad.location,
                        ad.date,
                        ad.url,
                        h
                    ])

            if new_rows:
                for row in new_rows:
                    worksheet.append_row(row)
                    time.sleep(1.5)
                logger.info(f"Добавлено {len(new_rows)} новых или изменённых объявлений в Google Sheets.")
            else:
                logger.info("Нет новых или изменённых объявлений.")

            return True

        except Exception as e:
            logger.error(f"Ошибка при загрузке в Google Sheets: {e}")
            return False

def main():
    KEYWORDS = ["Nintendo Switch"]
    CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "/app/config/your-key.json")
    SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "your-spreadsheet-id")

    parser = OLXParser()
    logger.info("Начинаем парсинг OLX.kz...")
    ads = parser.search_by_keywords(KEYWORDS)

    json_data = parser.to_json(ads)
    os.makedirs("data", exist_ok=True)
    with open('data/olx_data.json', 'w', encoding='utf-8') as f:
        f.write(json_data)
    logger.info("Данные сохранены в data/olx_data.json")

    uploader = GoogleSheetsUploader(CREDENTIALS_FILE, SPREADSHEET_ID)
    uploader.upload_data_if_changed(ads)

    logger.info(f"Парсинг завершен. Найдено {len(ads)} объявлений")

if __name__ == "__main__":
    main()

