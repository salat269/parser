import requests
import json
import time
import random
from datetime import datetime
from urllib.parse import quote_plus
import logging
from typing import List, Dict, Optional
from dataclasses import dataclass
import gspread
from google.oauth2.service_account import Credentials

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class AdData:
    """Структура данных объявления"""
    title: str
    price: str
    location: str
    date: str
    url: str
    description: str = ""
    images: List[str] = None
    seller: str = ""
    phone: str = ""

class OLXParser:
    def __init__(self, use_api: bool = False, api_token: str = None):
        self.base_url = "https://www.olx.kz"
        self.search_url = f"{self.base_url}/list/"
        self.use_api = use_api
        self.api_token = api_token
        
        # Заголовки для имитации браузера
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
        # Настройки для предотвращения бана
        self.min_delay = 2  # минимальная задержка между запросами (секунды)
        self.max_delay = 5  # максимальная задержка между запросами (секунды)
        self.request_count = 0
        self.max_requests_per_minute = 10

    def _random_delay(self):
        """Случайная задержка между запросами"""
        delay = random.uniform(self.min_delay, self.max_delay)
        time.sleep(delay)
        
    def _rate_limit_check(self):
        """Проверка лимита запросов"""
        self.request_count += 1
        if self.request_count >= self.max_requests_per_minute:
            logger.info("Достигнут лимит запросов, ожидание 60 секунд...")
            time.sleep(60)
            self.request_count = 0

    def search_by_keywords(self, keywords: List[str], limit: int = 50) -> List[AdData]:
        """Поиск объявлений по ключевым словам"""
        all_ads = []
        
        for keyword in keywords:
            logger.info(f"Поиск по ключевому слову: {keyword}")
            
            if self.use_api and self.api_token:
                ads = self._search_via_api(keyword, limit)
            else:
                ads = self._search_via_scraping(keyword, limit)
            
            all_ads.extend(ads)
            
            # Задержка между поисками по разным ключевым словам
            if keyword != keywords[-1]:  # если не последнее ключевое слово
                self._random_delay()
        
        return all_ads

    def _search_via_api(self, keyword: str, limit: int) -> List[AdData]:
        """Поиск через API OLX (когда будет доступен)"""
        # Заглушка для будущего API
        logger.info("Использование API OLX (функция в разработке)")
        # Здесь будет код для работы с API OLX когда он станет доступен
        return []

    def _search_via_scraping(self, keyword: str, limit: int) -> List[AdData]:
        """Поиск через скрапинг веб-страниц"""
        ads = []
        page = 1
        
        while len(ads) < limit:
            self._rate_limit_check()
            
            # Формируем URL для поиска
            search_query = quote_plus(keyword)
            url = f"{self.search_url}q-{search_query}?page={page}"
            
            try:
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                
                # Парсинг HTML (упрощенная версия)
                page_ads = self._parse_search_page(response.text, keyword)
                
                if not page_ads:
                    logger.info(f"Нет больше объявлений для '{keyword}' на странице {page}")
                    break
                
                ads.extend(page_ads)
                page += 1
                
                logger.info(f"Найдено {len(page_ads)} объявлений на странице {page-1}")
                
                self._random_delay()
                
            except requests.RequestException as e:
                logger.error(f"Ошибка при запросе: {e}")
                break
            
            if len(ads) >= limit:
                break
        
        return ads[:limit]

    def _parse_search_page(self, html: str, keyword: str) -> List[AdData]:
        """Парсинг страницы поиска (упрощенная версия)"""
        # В реальной реализации здесь будет парсинг HTML с помощью BeautifulSoup
        # Сейчас возвращаем пример данных
        ads = []
        
        # Пример структуры данных (в реальности будет парсинг HTML)
        sample_ads = [
            AdData(
                title=f"Пример объявления для '{keyword}'",
                price="10000 тг",
                location="Алматы",
                date=datetime.now().strftime("%Y-%m-%d"),
                url=f"{self.base_url}/d/obyavlenie/example-1",
                description=f"Описание товара по запросу {keyword}",
                seller="Продавец 1"
            ),
            AdData(
                title=f"Еще одно объявление '{keyword}'",
                price="15000 тг",
                location="Нур-Султан",
                date=datetime.now().strftime("%Y-%m-%d"),
                url=f"{self.base_url}/d/obyavlenie/example-2",
                description=f"Другое описание для {keyword}",
                seller="Продавец 2"
            )
        ]
        
        return sample_ads

    def get_ad_details(self, ad_url: str) -> Dict:
        """Получение детальной информации об объявлении"""
        self._rate_limit_check()
        
        try:
            response = self.session.get(ad_url, timeout=10)
            response.raise_for_status()
            
            # Здесь будет парсинг детальной страницы
            details = {
                'full_description': 'Полное описание товара...',
                'seller_info': 'Информация о продавце',
                'contact_info': 'Контактная информация',
                'images': []
            }
            
            self._random_delay()
            return details
            
        except requests.RequestException as e:
            logger.error(f"Ошибка при получении деталей объявления: {e}")
            return {}

    def to_json(self, ads: List[AdData]) -> str:
        """Конвертация данных в JSON"""
        json_data = []
        for ad in ads:
            ad_dict = {
                'title': ad.title,
                'price': ad.price,
                'location': ad.location,
                'date': ad.date,
                'url': ad.url,
                'description': ad.description,
                'seller': ad.seller,
                'images': ad.images or []
            }
            json_data.append(ad_dict)
        
        return json.dumps(json_data, ensure_ascii=False, indent=2)

class GoogleSheetsUploader:
    def __init__(self, credentials_file: str, spreadsheet_id: str):
        self.credentials_file = credentials_file
        self.spreadsheet_id = spreadsheet_id
        self.client = None
        self._authenticate()

    def _authenticate(self):
        """Аутентификация в Google Sheets API"""
        try:
            scope = [
                'https://www.googleapis.com/auth/spreadsheets',
                'https://www.googleapis.com/auth/drive'
            ]
            
            credentials = Credentials.from_service_account_file(
                self.credentials_file, scopes=scope
            )
            self.client = gspread.authorize(credentials)
            logger.info("Успешная аутентификация в Google Sheets API")
            
        except Exception as e:
            logger.error(f"Ошибка аутентификации Google Sheets: {e}")

    def upload_data(self, ads: List[AdData], worksheet_name: str = "OLX_Data"):
        """Загрузка данных в Google Sheets"""
        if not self.client:
            logger.error("Не удалось аутентифицироваться в Google Sheets")
            return False

        try:
            # Открываем таблицу
            spreadsheet = self.client.open_by_key(self.spreadsheet_id)
            
            # Создаем или открываем лист
            try:
                worksheet = spreadsheet.worksheet(worksheet_name)
            except gspread.WorksheetNotFound:
                worksheet = spreadsheet.add_worksheet(
                    title=worksheet_name, rows="1000", cols="10"
                )

            # Подготавливаем данные для загрузки
            headers = ['Название', 'Цена', 'Местоположение', 'Дата', 'URL', 'Описание', 'Продавец']
            data = [headers]
            
            for ad in ads:
                row = [
                    ad.title,
                    ad.price,
                    ad.location,
                    ad.date,
                    ad.url,
                    ad.description,
                    ad.seller
                ]
                data.append(row)

            # Очищаем лист и загружаем новые данные
            worksheet.clear()
            worksheet.update('A1', data)
            
            logger.info(f"Данные успешно загружены в Google Sheets. Загружено {len(ads)} объявлений")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке в Google Sheets: {e}")
            return False

def main():
    """Основная функция для запуска парсера"""
    
    # Конфигурация
    KEYWORDS = [
        "Nintendo Switch"
    ]
    
    # Настройки Google Sheets (замените на свои)
    CREDENTIALS_FILE = "path/to/your/service-account-key.json"
    SPREADSHEET_ID = "your-spreadsheet-id"
    
    # Инициализация парсера
    parser = OLXParser(use_api=False)  # пока API недоступен
    
    # Поиск объявлений
    logger.info("Начинаем парсинг OLX.kz...")
    ads = parser.search_by_keywords(KEYWORDS, limit=20)
    
    # Сохранение в JSON
    json_data = parser.to_json(ads)
    with open('data/olx_data.json', 'w', encoding='utf-8') as f:    
      f.write(json_data)
    logger.info("Данные сохранены в olx_data.json")
    
    # Загрузка в Google Sheets
    uploader = GoogleSheetsUploader(CREDENTIALS_FILE, SPREADSHEET_ID)
    uploader.upload_data(ads)
    
    logger.info(f"Парсинг завершен. Найдено {len(ads)} объявлений")

if __name__ == "__main__":
    main()
