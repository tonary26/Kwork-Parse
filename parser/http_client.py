import random
import time

import requests
from loguru import logger


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]


def fetch_html(url: str, timeout: int = 30, retries: int = 3) -> str | None:
    for attempt in range(1, retries + 1):
        time.sleep(random.uniform(2, 8))
        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.7",
        }
        try:
            response = requests.get(url, headers=headers, timeout=timeout)
        except requests.RequestException as exc:
            logger.warning("HTTP parser request failed on attempt {}: {}", attempt, exc)
            continue

        if response.status_code in {429, 503}:
            logger.warning("Kwork returned {}, retrying after cooldown", response.status_code)
            time.sleep(30)
            continue

        if response.status_code >= 400:
            logger.warning("Kwork returned unexpected status {}", response.status_code)
            return None

        return response.text

    return None
