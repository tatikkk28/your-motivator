
import os
import json
import random
import logging

from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

# ==============================
# НАСТРОЙКИ
# ==============================

BOT_TOKEN = os.getenv("BOT_TOKEN")

TIMEZONE = os.getenv("TIMEZONE", "Europe/Moscow")

DAILY_HOUR = int(os.getenv("DAILY_HOUR", "9"))
DAILY_MINUTE = int(os.getenv("DAILY_MINUTE", "0"))

BASE_DIR = Path(__file__).resolve().parent

QUOTES_FILE = BASE_DIR / "quotes.txt"
SUBSCRIBERS_FILE = BASE_DIR / "subscribers.json"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# ==============================
# РАБОТА С ЦИТАТАМИ
# ==============================

def load_quotes():
    """Загружает цитаты из quotes.txt."""

    if not QUOTES_FILE.exists():
        logger.error("Файл quotes.txt не найден!")
        return []

    with open(QUOTES_FILE, "r", encoding="utf-8") as file:
        quotes = [
            line.strip()
            for line in file
            if line.strip()
        ]

    return quotes

# ==============================
# РАБОТА С ПОДПИСЧИКАМИ
# ==============================

def load_subscribers():
    """Загружает список подписчиков."""

    if not SUBSCRIBERS_FILE.exists():
        return {}

    try:
        with open(
            SUBSCRIBERS_FILE,
            "r",
            encoding="utf-8"
        ) as file:
            return json.load(file)

    except (json.JSONDecodeError, OSError):
        logger.exception("Ошибка чтения subscribers.json")
        return {}

def save_subscribers(subscribers):
    """Сохраняет подписчиков."""

    temp_file = SUBSCRIBERS_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(
            subscribers,
            file,
            ensure_ascii=False,
            indent=4
        )

    temp_file.replace(SUBSCRIBERS_FILE)

# ==============================
# ВЫБОР ЦИТАТЫ БЕЗ ПОВТОРОВ
# ==============================

def get_random_quote(user_id):
    """Выбирает цитату, которая ещё не показывалась пользователю
    в текущем цикле."""

    quotes = load_quotes()

    if not quotes:
        return "Пока нет доступных цитат."

    subscribers = load_subscribers()
    user_id = str(user_id)

    if user_id not in subscribers:
        subscribers[user_id] = {
            "remaining": list(range(len(quotes)))
        }

    user_data = subscribers[user_id]

    remaining = user_data.get("remaining", [])

    # Удаляем некорректные индексы, если файл цитат изменился
    remaining = [
        index for index in remaining
        if isinstance(index, int)
        and 0 <= index < len(quotes)
    ]

    # Если все цитаты закончились, начинаем новый цикл
    if not remaining:
        remaining = list(range(len(quotes)))
        random.shuffle(remaining)

    # Выбираем случайную цитату
    index = random.choice(remaining)

    remaining.remove(index)

    user_data["remaining"] = remaining

    save_subscribers(subscribers)

    return quotes[index]

# ==============================
# КОМАНДА /START
# ==============================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = str(update.effective_user.id)

    subscribers = load_subscribers()

    if user_id not in subscribers:
        subscribers[user_id] = {
            "remaining": list(range(len(load_quotes())))
        }

    save_subscribers(subscribers)

    keyboard = [
        [
            InlineKeyboardButton(
                "Показать мотивацию ✨",
                callback_data="show_quote"
            )
        ]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "Привет! 🌷\n\n"
        "Добро пожаловать в «Твой мотиватор»!\n\n"
        "Здесь ты будешь получать небольшую порцию "
        "мотивации каждый день.\n\n"
        "Нажимай на кнопку ниже, чтобы получить "
        "свою первую цитату! 💫\n\n"
        "Ежедневные напоминания уже включены!",
        reply_markup=reply_markup
    )

# ==============================
# ПОКАЗ ЦИТАТЫ
# ==============================

async def show_quote(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id

    quote = get_random_quote(user_id)

    await query.edit_message_text(
        text="✨ ТВОЯ МОТИВАЦИЯ ✨\n\n"
             f"«{quote}»\n\n"
             "Верь в себя и продолжай двигаться вперёд! 💗"
    )

# ==============================
# ЕЖЕДНЕВНАЯ РАССЫЛКА
# ==============================

async def daily_motivation(context: ContextTypes.DEFAULT_TYPE):

    subscribers = load_subscribers()

    keyboard = [
        [
            InlineKeyboardButton(
                "Показать ✨",
                callback_data="show_quote"
            )
        ]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    for user_id in list(subscribers.keys()):

        try:
            await context.bot.send_message(
                chat_id=int(user_id),
                text=(
                    "🌸 Доброе утро!\n\n"
                    "Посмотри твою мотивацию на сегодня.\n\n"
                    "Пусть этот день принесёт тебе "
                    "что-то хорошее! 💗"
                ),
                reply_markup=reply_markup
            )

        except Exception:
            logger.exception(
                "Не удалось отправить сообщение пользователю %s",
                user_id
            )

# ==============================
# КОМАНДА /STOP
# ==============================

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = str(update.effective_user.id)

    subscribers = load_subscribers()

    if user_id in subscribers:
        del subscribers[user_id]
        save_subscribers(subscribers)

        await update.message.reply_text(
            "Ты отписалась от ежедневной рассылки. 💗\n\n"
            "Если захочешь вернуться, просто напиши /start."
        )
    else:
        await update.message.reply_text(
            "Ты ещё не подписана на рассылку."
        )

# ==============================
# КОМАНДА /TODAY
# ==============================

async def today(update: Update, context: ContextTypes.DEFAULT_TYPE):

    quote = get_random_quote(update.effective_user.id)

    await update.message.reply_text(
        "✨ ТВОЯ МОТИВАЦИЯ ✨\n\n"
        f"«{quote}»\n\n"
        "У тебя всё получится! 💗"
    )

# ==============================
# ЗАПУСК БОТА
# ==============================

def main():

    if not BOT_TOKEN:
        raise ValueError(
            "Не найден BOT_TOKEN! "
            "Добавь токен в переменные окружения."
        )

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    # Команды
    application.add_handler(
        CommandHandler("start", start)
    )

    application.add_handler(
        CommandHandler("stop", stop)
    )

    application.add_handler(
        CommandHandler("today", today)
    )

    # Кнопка показа цитаты
    application.add_handler(
        CallbackQueryHandler(
            show_quote,
            pattern="^show_quote$"
        )
    )

    # Ежедневная рассылка
    application.job_queue.run_daily(
        daily_motivation,
        time=time(
            hour=DAILY_HOUR,
            minute=DAILY_MINUTE,
            tzinfo=ZoneInfo(TIMEZONE)
        ),
        name="daily_motivation"
    )

    logger.info("Бот «Твой мотиватор» запущен!")

    application.run_polling()

if __name__ == "__main__":
    main()