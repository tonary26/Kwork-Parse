import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from loguru import logger

from parser.challenge import looks_like_challenge
from parser.http_client import fetch_html
from parser.playwright_client import fetch_html_with_playwright


KWORK_BASE_URL = "https://kwork.ru"


@dataclass(frozen=True)
class Order:
    order_id: str
    title: str
    description: str
    budget: int | None
    category: str
    published_at: str | None
    link: str


def build_projects_url(keywords: str, max_price: int | None = None) -> str:
    url = f"{KWORK_BASE_URL}/projects?q={quote_plus(_normalize_filter_words(keywords))}"
    if max_price is not None:
        url += f"&price_to={max_price}"
    return url


async def parse_orders(keywords: str, max_price: int | None = None, timeout: int = 30) -> list[Order] | None:
    url = build_projects_url(keywords, max_price)
    html = await fetch_html_with_playwright(url, timeout=timeout)
    if html is None:
        logger.info("Falling back to requests parser for {}", url)
        html = fetch_html(url, timeout=timeout)

    if not html:
        return None

    if looks_like_challenge(html):
        logger.warning("CAPTCHA detected, skipping current parser iteration")
        return None

    return parse_orders_from_html(html)


def parse_orders_from_html(html: str) -> list[Order]:
    soup = BeautifulSoup(html, "html.parser")
    cards = _find_order_cards(soup)
    orders: list[Order] = []
    seen_ids: set[str] = set()

    for card in cards:
        link = _extract_link(card)
        title = _extract_title(card)
        if not link or not title:
            continue

        order_id = _extract_order_id(card, link)
        if not order_id or order_id in seen_ids:
            continue

        seen_ids.add(order_id)
        orders.append(
            Order(
                order_id=order_id,
                title=_clean_text(title),
                description=_extract_description(card),
                budget=_extract_budget(card),
                category=_extract_category(card),
                published_at=_extract_published_at(card),
                link=link,
            )
        )

    return orders


def order_matches_filter(
    order: Order,
    keywords: str,
    min_price: int | None,
    max_price: int | None,
    exclude_words: str | None,
) -> bool:
    haystack = f"{order.title} {order.description}".lower()
    required = [word.lower() for word in _normalize_filter_words(keywords).split()]
    excluded = [word.lower() for word in _normalize_filter_words(exclude_words or "").split()]

    if required and not all(word in haystack for word in required):
        return False
    if excluded and any(word in haystack for word in excluded):
        return False
    if order.budget is not None and min_price is not None and order.budget < min_price:
        return False
    if order.budget is not None and max_price is not None and order.budget > max_price:
        return False
    return True


def format_published_at(value: str | None) -> str:
    if not value:
        return "неизвестно"

    for fmt in ("%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            parsed = datetime.strptime(value, fmt)
            return parsed.strftime("%d.%m.%Y %H:%M")
        except ValueError:
            continue
    return value


def _normalize_filter_words(value: str) -> str:
    return " ".join(value.replace(",", " ").split())


def _find_order_cards(soup: BeautifulSoup):
    selectors = [
        "[data-project-id]",
        "[data-id][class*=project]",
        ".project-card",
        ".want-card",
        ".card",
        ".wants-card",
        "div[class*=project]",
    ]
    cards = []
    for selector in selectors:
        cards = soup.select(selector)
        if cards:
            return cards

    links = soup.select('a[href*="/projects/"], a[href*="/new_offer"]')
    return [link.find_parent(["div", "article", "li"]) for link in links if link.find_parent(["div", "article", "li"])]


def _extract_link(card) -> str | None:
    link = card.select_one('a[href*="/projects/"], a[href*="/new_offer"], a[href*="/project/"]')
    if not link or not link.get("href"):
        return None
    return urljoin(KWORK_BASE_URL, link["href"])


def _extract_title(card) -> str | None:
    for selector in ("h1", "h2", "h3", ".title", "[class*=title]", "a[href*='/projects/']"):
        node = card.select_one(selector)
        if node:
            text = _clean_text(node.get_text(" ", strip=True))
            if text:
                return text
    return None


def _extract_description(card) -> str:
    for selector in (".description", "[class*=description]", ".text", "[class*=desc]", "p"):
        node = card.select_one(selector)
        if node:
            return _clean_text(node.get_text(" ", strip=True))
    return _clean_text(card.get_text(" ", strip=True))


def _extract_budget(card) -> int | None:
    text = _clean_text(card.get_text(" ", strip=True))
    matches = re.findall(r"(\d[\d\s]*)\s*(?:₽|руб|р\.)", text, flags=re.IGNORECASE)
    if not matches:
        matches = re.findall(r"(?:до|бюджет)\s*(\d[\d\s]*)", text, flags=re.IGNORECASE)
    if not matches:
        return None
    return int(re.sub(r"\D", "", matches[-1]))


def _extract_category(card) -> str:
    for selector in ("[class*=category]", ".breadcrumb", "[class*=breadcrumbs]"):
        node = card.select_one(selector)
        if node:
            text = _clean_text(node.get_text(" ", strip=True))
            if text:
                return text
    return "неизвестно"


def _extract_published_at(card) -> str | None:
    time_node = card.select_one("time")
    if time_node:
        return time_node.get("datetime") or _clean_text(time_node.get_text(" ", strip=True))

    text = _clean_text(card.get_text(" ", strip=True))
    match = re.search(r"\d{2}\.\d{2}\.\d{4}(?:\s+\d{2}:\d{2})?", text)
    return match.group(0) if match else None


def _extract_order_id(card, link: str) -> str | None:
    for attr in ("data-project-id", "data-id", "id"):
        value = card.get(attr)
        if value:
            digits = re.search(r"\d+", str(value))
            return digits.group(0) if digits else str(value)

    match = re.search(r"/(?:projects|project|new_offer)/([^/?#]+)", link)
    if match:
        return match.group(1)
    return None


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
