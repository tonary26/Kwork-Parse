from pathlib import Path

from bs4 import BeautifulSoup


CHALLENGE_MARKERS = (
    "cf-challenge",
    "cf-turnstile",
    "cf_captcha_kind",
    "g-recaptcha",
    "h-captcha",
    "data-sitekey",
    "just a moment",
    "checking your browser",
    "verify you are human",
    "проверка безопасности",
    "проверяем ваш браузер",
    "подтвердите, что вы человек",
)


def looks_like_challenge(html: str) -> bool:
    lowered = html.lower()
    if any(marker in lowered for marker in CHALLENGE_MARKERS):
        return True

    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True).lower() if soup.title else ""
    if title in {"just a moment...", "attention required!", "проверка безопасности"}:
        return True

    captcha_inputs = soup.select(
        "input[name='cf-turnstile-response'], "
        "input[name='g-recaptcha-response'], "
        "textarea[name='g-recaptcha-response'], "
        "iframe[src*='captcha'], "
        "iframe[src*='turnstile']"
    )
    return bool(captcha_inputs)


def save_debug_html(html: str, path: str | Path | None) -> None:
    if not path:
        return
    debug_path = Path(path)
    debug_path.parent.mkdir(parents=True, exist_ok=True)
    debug_path.write_text(html, encoding="utf-8")
