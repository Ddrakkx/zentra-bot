# Zentra — Telegram-бот приёма заявок (`@ZentraUa_bot`)

Лёгкий бот на `aiogram 3` + `sqlite3` для приёма коротких брифов с сайта `zentra.com.ua` и отправки карточек заявок в личку или рабочую группу (в т.ч. в нужную тему/топик).

## Запуск на сервере в 1 клик (как в Gold Auto и Volt Master)
1. Скопируйте папку `zentra-bot` на сервер (рядом с ботами Gold Auto / Volt Master — друг другу не мешают).
2. Убедитесь, что в `.env` заполнены `BOT_TOKEN`, `ADMIN_CHAT_IDS` и `GH_REPO=Ddrakkx/zentra-bot` (плюс `GH_TOKEN`, если репозиторий приватный).
3. **Один раз** запустите [install.bat](install.bat):
   - автоматически создаст `.venv` и установит зависимости;
   - добавит бота в автозагрузку Windows (`Startup\Zentra-Bot.bat`) и сразу запустит его в фоне;
   - создаст задачу в Планировщике **`Zentra-Deploy-Pull`** каждые 5 минут (`deploy-pull.py`).

### Как работает автообновление (`deploy-pull.py`)
- Каждые 5 минут сверяет локальные файлы с GitHub по git-хешу.
- Проверяет синтаксис `.py` до замены (битый код не поставит) и складывает бэкапы в `deploy-backup/`.
- `.env`, `leads.db` и логи не перезаписывает никогда.
- Если изменились файлы бота (или `requirements.txt`), тихо обновляет `.venv`, перезапускает **только Zentra Bot** через `restart.bat` и присылает отчёт в Telegram.

## Ручная проверка / остановка
- Проверить без перезаписи: `.\.venv\Scripts\python.exe deploy-pull.py --dry`
- Остановить только этот бот: `stop.bat`
- Перезапустить вручную: `restart.bat`
- Локальный запуск с консолью: `.\.venv\Scripts\python.exe bot.py`
- Тесты: `.\.venv\Scripts\python.exe -m pytest -v`
