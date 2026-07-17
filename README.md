# Telegram-бот для мониторинга заказов Kwork

Бот отслеживает новые проекты на Kwork по пользовательским фильтрам и отправляет уведомления о подходящих заказах.

## Возможности

- Команды на aiogram 3.x
- Хранение данных в SQLite через aiosqlite
- Мониторинг по расписанию через APScheduler
- Основной парсер на Playwright и резервный парсер на requests + BeautifulSoup
- Защита от повторных уведомлений через `seen_orders`
- Очистка истории найденных заказов через 30 дней
- Команды паузы, возобновления, интервала, статуса и полного отключения

## Команды

```text
/start
/filter <ключевые_слова>
/filter сайт
/filter python bot
/filter python,bot
/filter python bot --min 1000 --max 5000 --exclude wordpress,php
/filters
/delete <номер>
/pause
/resume
/interval <минуты>
/status
/stop
```

Ограничения:

- Максимум 20 активных фильтров на пользователя.
- Интервал мониторинга должен быть от 3 до 60 минут.
- Ключевые слова можно разделять пробелами или запятыми: `python bot` и `python,bot` работают одинаково.
- После создания фильтра первый успешный проход только запоминает текущую выдачу; уведомления отправляются по объявлениям, появившимся позже.

## Установка

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
```

Заполните `.env`:

```text
BOT_TOKEN=ваш_telegram_bot_token
DATABASE_PATH=kwork_bot.sqlite3
ALLOWED_USER_IDS=123456789,987654321
```

`ALLOWED_USER_IDS` необязателен. Если указать два Telegram ID через запятую, бот будет отвечать только этим пользователям. У каждого пользователя фильтры, история найденных заказов, пауза и интервал хранятся отдельно.

Запуск:

```bash
python bot.py
```

## Запуск через Docker Compose

Скопируйте пример переменных окружения и заполните токен:

```bash
cp .env.example .env
```

Запустите бота:

```bash
docker compose up -d --build
```

В Docker Compose база SQLite хранится в volume `kwork-data`, а диагностический HTML, если включить `KWORK_DEBUG_HTML=/app/debug/kwork-last.html`, будет сохраняться в volume `kwork-debug`.

Полезные команды:

```bash
docker compose logs -f bot
docker compose down
```

## Деплой на VPS через systemd

Создайте `/etc/systemd/system/kwork-bot.service`:

```ini
[Unit]
Description=Kwork order monitoring Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/tonary/PycharmProjects/kwork_parse
Environment=PYTHONUNBUFFERED=1
ExecStart=/home/tonary/PycharmProjects/kwork_parse/.venv/bin/python /home/tonary/PycharmProjects/kwork_parse/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Включите и запустите сервис:

```bash
sudo systemctl daemon-reload
sudo systemctl enable kwork-bot
sudo systemctl start kwork-bot
sudo systemctl status kwork-bot
```

Логи:

```bash
journalctl -u kwork-bot -f
```

## Примечания

Kwork может менять разметку страниц или показывать Cloudflare/CAPTCHA. Парсер использует несколько резервных селекторов и пропускает итерацию, если обнаруживает CAPTCHA-подобную страницу. Если разметка Kwork существенно изменится, обновите селекторы в `parser/kwork.py`.

Для диагностики CAPTCHA/Cloudflare можно включить сохранение последней challenge-страницы:

```text
KWORK_DEBUG_HTML=debug/kwork-last.html
```
