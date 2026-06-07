import asyncio
import os
import random

from loguru import logger
from playwright.async_api import async_playwright

from parser.challenge import looks_like_challenge, save_debug_html
from parser.http_client import USER_AGENTS


async def fetch_html_with_playwright(url: str, timeout: int = 30, retries: int = 3) -> str | None:
    for attempt in range(1, retries + 1):
        await asyncio.sleep(random.uniform(2, 8))
        browser = None
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    locale="ru-RU",
                    extra_http_headers={"Accept-Language": "ru-RU,ru;q=0.9,en;q=0.7"},
                )
                page = await context.new_page()
                response = await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=timeout * 1000,
                )
                await page.wait_for_timeout(2000)
                html = await page.content()

                if response and response.status in {429, 503}:
                    logger.warning("Playwright got {}, retrying after cooldown", response.status)
                    await asyncio.sleep(30)
                    continue

                if looks_like_challenge(html):
                    save_debug_html(html, os.getenv("KWORK_DEBUG_HTML"))
                    logger.warning("CAPTCHA or Cloudflare challenge detected for {}", url)
                    return None

                return html
        except Exception as exc:
            logger.warning("Playwright parser failed on attempt {}: {}", attempt, exc)
        finally:
            if browser is not None:
                await browser.close()

    return None
