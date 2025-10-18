import requests
from bs4 import BeautifulSoup
import os
from urllib.parse import urljoin, urlparse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from src.utils.logger import get_logger
import time

logger = get_logger(__name__)

class WebScraper:
    def __init__(self, use_selenium: bool = True, timeout: int = 10):
        self.use_selenium = use_selenium
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })

    def _fetch_with_requests(self, url: str) -> str:
        try:
            resp = self.session.get(url, timeout=self.timeout)
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            logger.warning(f"Requests failed for {url}: {e}")
            return ""

    def _fetch_with_selenium(self, url: str) -> str:
        options = Options()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        try:
            driver = webdriver.Chrome(options=options)
            driver.get(url)
            time.sleep(2)
            html = driver.page_source
            driver.quit()
            return html
        except Exception as e:
            logger.error(f"Selenium failed for {url}: {e}")
            return ""

    def scrape(self, url: str):
        html = self._fetch_with_selenium(url) if self.use_selenium else self._fetch_with_requests(url)
        if not html:
            return {"text": "", "images": []}

        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove scripts/styles
        for script in soup(["script", "style"]):
            script.decompose()

        text = soup.get_text(separator=' ', strip=True)

        # Extract image URLs
        images = []
        for img in soup.find_all('img', src=True):
            src = img['src']
            full_url = urljoin(url, src)
            if self._is_valid_image(full_url):
                images.append(full_url)

        return {"text": text, "images": images}

    def _is_valid_image(self, url: str) -> bool:
        parsed = urlparse(url)
        return any(parsed.path.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.webp'])