
import os
import re
import logging
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
PORT = int(os.getenv("PORT", "10000"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("PhotoFinderAI")


PLATFORMS = [
    ("ВКонтакте", "vk"),
    ("Instagram", "instagram"),
    ("Telegram", "telegram"),
    ("Viber", "viber"),
    ("WhatsApp", "whatsapp"),
    ("Facebook", "facebook"),
    ("X (Twitter)", "twitter"),
    ("Одноклассники", "ok"),
]


# Пока ни одна платформа не подключена
# к разрешённому поиску по номеру.

PLATFORM_STATUS = {
    code: "not_connected"
    for _, code in PLATFORMS
}


# HTTP-сервер для Render

class HealthHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"PhotoFinder AI is running")

    def log_message(self, *args):
        pass


def start_server():

    server = ThreadingHTTPServer(
        ("0.0.0.0", PORT),
        HealthHandler
    )

    logger.info(
        "HTTP server listening on port %s",
        PORT
    )

    server.serve_forever()


# Главное меню

def main_menu():

    return ReplyKeyboardMarkup(
        [
            ["🔎 Новый поиск"],
            ["ℹ️ Помощь"],
        ],
        resize_keyboard=True
    )


# Клавиатура платформ

def platform_keyboard():

    rows = []

    for i in range(0, len(PLATFORMS), 2):

        row = [
            InlineKeyboardButton(
                PLATFORMS[i][0],
                callback_data="platform:" + PLATFORMS[i][1]
            )
        ]

        if i + 1 < len(PLATFORMS):

            row.append(
                InlineKeyboardButton(
                    PLATFORMS[i + 1][0],
                    callback_data="platform:" + PLATFORMS[i + 1][1]
                )
            )

        rows.append(row)

    rows.append([
        InlineKeyboardButton(
            "🔄 Проверить другой номер",
            callback_data="new_search"
        )
    ])

    return InlineKeyboardMarkup(rows)


# Команда /start

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    context.user_data.clear()

    await update.message.reply_text(
        "Привет! Я PhotoFinder AI 📸\n\n"
        "Введи международный номер телефона, "
        "чтобы открыть каталог платформ.\n\n"
        "Поиск возможен только в пределах "
        "разрешённых способов доступа.",
        reply_markup=main_menu()
    )


# Начало поиска

async def begin_search(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    context.user_data.clear()
    context.user_data["waiting_phone"] = True

    await update.message.reply_text(
        "🌍 Введи номер в международном формате.\n\n"
        "Пример: +380XXXXXXXXX\n\n"
        "Для поиска чужого номера необходимо согласие "
        "его владельца."
    )


# Обработка сообщений

async def handle_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    text = update.message.text.strip()

    if text == "🔎 Новый поиск":

        await begin_search(update, context)
        return

    if text == "ℹ️ Помощь":

        await update.message.reply_text(
            "Как пользоваться PhotoFinder AI:\n\n"
            "1. Нажми «Новый поиск».\n"
            "2. Введи международный номер.\n"
            "3. Подтверди наличие согласия владельца номера.\n"
            "4. Выбери платформу.\n\n"
            "Бот показывает только результаты, "
            "полученные разрешёнными способами."
        )

        return

    if not context.user_data.get("waiting_phone"):
        return

    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", text):

        await update.message.reply_text(
            "❗ Неверный формат.\n"
            "Используй международный формат, например +380XXXXXXXXX."
        )

        return

    context.user_data["phone"] = text
    context.user_data["waiting_phone"] = False

    await update.message.reply_text(
        "Номер принят.\n\n"
        "Подтверди, что владелец номера согласен "
        "на поиск публичной информации по нему.",

        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "✅ Согласие получено",
                    callback_data="consent"
                )
            ],
            [
                InlineKeyboardButton(
                    "❌ Отмена",
                    callback_data="cancel"
                )
            ]
        ])
    )


# Обработка кнопок

async def handle_buttons(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    if query.data == "cancel":

        context.user_data.clear()

        await query.edit_message_text(
            "Поиск отменён."
        )

        return

    if query.data == "new_search":

        context.user_data.clear()
        context.user_data["waiting_phone"] = True

        await query.edit_message_text(
            "Введи новый международный номер телефона."
        )

        return

    if query.data == "consent":

        if not context.user_data.get("phone"):

            await query.edit_message_text(
                "Сначала введи номер телефона."
            )

            return

        context.user_data["consent_confirmed"] = True

        await query.edit_message_text(
            "Выбери платформу для проверки:"
        )

        await query.message.reply_text(
            "📱 Платформы:",
            reply_markup=platform_keyboard()
        )

        return

    if query.data.startswith("platform:"):

        if not context.user_data.get("consent_confirmed"):

            await query.message.reply_text(
                "Сначала необходимо подтвердить согласие."
            )

            return

        code = query.data.split(":", 1)[1]

        name = next(
            (
                title
                for title, platform_code in PLATFORMS
                if platform_code == code
            ),
            None
        )

        if not name:
            return

        status = PLATFORM_STATUS.get(code)

        if status == "not_connected":

            await query.message.reply_text(
                f"📱 {name}\n\n"
                "⚙️ Интеграция пока не подключена.\n\n"
                "Эта платформа ещё не проверена через "
                "разрешённый интерфейс поиска по номеру.\n\n"
                "Это не означает, что фотографий нет."
            )

            return

        await query.message.reply_text(
            f"📱 {name}: проверка завершена."
        )


# Запуск приложения

def main():

    if not TOKEN:

        raise RuntimeError(
            "Не задан BOT_TOKEN в Environment Variables"
        )

    # Сначала запускаем HTTP-сервер.
    # Render должен обнаружить открытый порт.

    http_thread = Thread(
        target=start_server,
        daemon=True,
        name="HealthServer"
    )

    http_thread.start()

    logger.info(
        "PhotoFinder AI HTTP server started on port %s",
        PORT
    )

    # Затем запускаем Telegram-бота.

    app = (
        Application.builder()
        .token(TOKEN)
        .build()
    )

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CallbackQueryHandler(handle_buttons)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_text
        )
    )

    logger.info(
        "PhotoFinder AI Telegram bot starting..."
    )

    app.run_polling()


if __name__ == "__main__":

    main()
