import os
import logging
import requests

from io import BytesIO
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SOURCES = {
    "Instagram": "instagram.com",
    "ВКонтакте": "vk.com",
    "Одноклассники": "ok.ru",
    "Facebook": "facebook.com",
    "X (Twitter)": "x.com",
    "TikTok": "tiktok.com",
    "Pinterest": "pinterest.com",
    "Другие источники": None,
}


def menu():
    return ReplyKeyboardMarkup(
        [
            ["🔎 Новый поиск"],
            ["📸 Мои источники", "ℹ️ Помощь"],
        ],
        resize_keyboard=True,
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я PhotoFinder AI 📸\n\n"
        "Я помогаю находить и просматривать фотографии "
        "из публичных источников, предоставленных владельцем "
        "или доступных с его согласия.\n\n"
        "Нажми «Новый поиск».",
        reply_markup=menu(),
    )


async def search_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting"] = True
    await update.message.reply_text(
        "Пришли ссылки на публичные профили или страницы "
        "с фотографиями, которые разрешено просматривать."
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if text == "🔎 Новый поиск":
        await search_start(update, context)
        return

    if text == "ℹ️ Помощь":
        await update.message.reply_text(
            "Отправь публичную ссылку на страницу с фотографиями. "
            "Закрытые профили и поиск скрытых данных не поддерживаются."
        )
        return

    if text == "📸 Мои источники":
        await update.message.reply_text(
            "Поддерживаемые разделы:\n\n"
            + "\n".join(SOURCES.keys())
        )
        return

    if not context.user_data.get("waiting"):
        return

    context.user_data["waiting"] = False

    if not text.startswith(("https://", "http://")):
        await update.message.reply_text(
            "Пожалуйста, отправь публичную ссылку, начинающуюся с https://."
        )
        return

    try:
        response = requests.get(
            text,
            timeout=10,
            headers={"User-Agent": "PhotoFinderAI/1.0"},
            allow_redirects=True,
        )
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "")

        if not content_type.startswith("image/"):
            await update.message.reply_text(
                "Эта ссылка не ведёт непосредственно к изображению. "
                "Попробуй отправить прямую ссылку на фотографию."
            )
            return

        if len(response.content) > 10 * 1024 * 1024:
            await update.message.reply_text("Изображение слишком большое.")
            return

        await update.message.reply_photo(
            photo=BytesIO(response.content),
            caption=f"📸 Фото из предоставленного источника:\n{text}"
        )

    except Exception:
        logger.exception("Ошибка получения изображения")
        await update.message.reply_text(
            "Не удалось получить фотографию. "
            "Проверь ссылку и попробуй ещё раз."
        )


def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    app.run_polling()


if __name__ == "__main__":
    main()
