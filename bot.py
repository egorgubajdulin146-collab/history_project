import logging
import os
from html import escape
from typing import Optional
from urllib.parse import quote

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from history_data import COUNTRIES, EPOCHS, QUIZ, ROUTES


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)


def commons_file_url(filename: str) -> str:
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(filename)}?width=1200"


def commons_page_url(filename: str) -> str:
    return f"https://commons.wikimedia.org/wiki/File:{quote(filename.replace(' ', '_'))}"


async def show_message(
    query,
    text: str,
    reply_markup: InlineKeyboardMarkup,
    photo_url: Optional[str] = None,
) -> None:
    message = query.message
    if not message:
        return

    if photo_url:
        try:
            await message.delete()
        except TelegramError:
            pass

        try:
            await message.chat.send_photo(
                photo=photo_url,
                caption=text,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            await message.chat.send_message(
                text,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        return

    if message.photo:
        try:
            await message.delete()
        except TelegramError:
            pass
        await message.chat.send_message(
            text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return

    await query.edit_message_text(
        text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


def keyboard(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(text, callback_data=data) for text, data in row] for row in rows]
    )


def main_menu() -> InlineKeyboardMarkup:
    return keyboard(
        [
            [("🌍 Выбрать страну", "countries"), ("🏛 Выбрать эпоху", "epochs")],
            [("🗺 Готовые маршруты", "routes"), ("🎓 Мини-викторина", "quiz:0")],
            [("ℹ️ О проекте", "about")],
        ]
    )


def back_menu(target: str = "menu") -> InlineKeyboardMarkup:
    return keyboard([[("⬅️ Назад", target), ("🏠 Меню", "menu")]])


def country_menu() -> InlineKeyboardMarkup:
    rows = []
    for key, country in COUNTRIES.items():
        rows.append([(country["name"], f"country:{key}")])
    rows.append([("🏠 Меню", "menu")])
    return keyboard(rows)


def epoch_menu() -> InlineKeyboardMarkup:
    rows = []
    for key, epoch in EPOCHS.items():
        rows.append([(epoch["name"], f"epoch:{key}")])
    rows.append([("🏠 Меню", "menu")])
    return keyboard(rows)


def country_places_menu(country_key: str) -> InlineKeyboardMarkup:
    country = COUNTRIES[country_key]
    rows = []
    for index, place in enumerate(country["places"]):
        rows.append([(place["title"], f"place:{country_key}:{index}")])
    rows.append([("⬅️ Страны", "countries"), ("🏠 Меню", "menu")])
    return keyboard(rows)


def route_menu() -> InlineKeyboardMarkup:
    rows = []
    for index, route in enumerate(ROUTES):
        rows.append([(route["title"], f"route:{index}")])
    rows.append([("🏠 Меню", "menu")])
    return keyboard(rows)


def quiz_keyboard(index: int) -> InlineKeyboardMarkup:
    question = QUIZ[index]
    rows = [[(option, f"quiz_answer:{index}:{option}")] for option in question["options"]]
    rows.append([("🏠 Меню", "menu")])
    return keyboard(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "<b>Исторический гид</b>\n\n"
        "Я помогу подобрать музей, страну или маршрут для исторической экскурсии. "
        "Выбери, с чего начнем:"
    )
    if update.message:
        await update.message.reply_text(text, reply_markup=main_menu(), parse_mode=ParseMode.HTML)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "<b>Как пользоваться ботом</b>\n\n"
        "1. Нажми /start.\n"
        "2. Выбери страну, эпоху или готовый маршрут.\n"
        "3. Открой карточку музея или экскурсии и используй ее для проекта.\n\n"
        "Команды: /start, /help"
    )
    if update.message:
        await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=main_menu())


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return

    await query.answer()
    data = query.data or "menu"

    if data == "menu":
        await show_message(
            query,
            "<b>Исторический гид</b>\n\nВыбери раздел:",
            reply_markup=main_menu(),
        )
        return

    if data == "countries":
        await show_message(
            query,
            "<b>Выбор страны</b>\n\nГде хочешь изучать историю?",
            reply_markup=country_menu(),
        )
        return

    if data == "epochs":
        await show_message(
            query,
            "<b>Выбор эпохи</b>\n\nКакая историческая тема тебе ближе?",
            reply_markup=epoch_menu(),
        )
        return

    if data == "routes":
        await show_message(
            query,
            "<b>Готовые маршруты</b>\n\nМожно взять как идею для школьного проекта или презентации:",
            reply_markup=route_menu(),
        )
        return

    if data == "about":
        await show_message(
            query,
            "<b>О проекте</b>\n\n"
            "Этот бот подбирает исторические музеи, страны и экскурсионные маршруты. "
            "Идея проекта: показать, что историю можно изучать не только по учебнику, "
            "но и через реальные места, экспозиции и путешествия.",
            reply_markup=back_menu(),
        )
        return

    if data.startswith("country:"):
        country_key = data.split(":", maxsplit=1)[1]
        country = COUNTRIES[country_key]
        await show_message(
            query,
            f"<b>{escape(country['name'])}</b>\n\n"
            f"{escape(country['intro'])}\n\n"
            "Выбери музей или историческое место:",
            reply_markup=country_places_menu(country_key),
        )
        return

    if data.startswith("place:"):
        _, country_key, index_text = data.split(":")
        place = COUNTRIES[country_key]["places"][int(index_text)]
        text = (
            f"<b>{escape(place['title'])}</b>\n"
            f"Город: {escape(place['city'])}\n"
            f"Эпоха: {escape(place['period'])}\n\n"
            f"<b>Почему стоит выбрать:</b>\n{escape(place['why'])}\n\n"
            f"<b>Идея экскурсии:</b>\n{escape(place['route'])}"
        )
        photo_file = place.get("photo_file")
        if photo_file:
            text += f'\n\n<a href="{commons_page_url(photo_file)}">Источник фото: Wikimedia Commons</a>'

        await show_message(
            query,
            text,
            reply_markup=back_menu(f"country:{country_key}"),
            photo_url=commons_file_url(photo_file) if photo_file else None,
        )
        return

    if data.startswith("epoch:"):
        epoch_key = data.split(":", maxsplit=1)[1]
        epoch = EPOCHS[epoch_key]
        lines = [
            f"<b>{escape(epoch['name'])}</b>",
            "",
            escape(epoch["description"]),
            "",
            "<b>Подходящие направления:</b>",
        ]
        rows = []
        for country_key in epoch["country_keys"]:
            country = COUNTRIES[country_key]
            lines.append(f"• {escape(country['name'])}")
            rows.append([(country["name"], f"country:{country_key}")])
        rows.append([("⬅️ Эпохи", "epochs"), ("🏠 Меню", "menu")])

        await show_message(
            query,
            "\n".join(lines),
            reply_markup=keyboard(rows),
        )
        return

    if data.startswith("route:"):
        index = int(data.split(":", maxsplit=1)[1])
        route = ROUTES[index]
        steps = "\n".join(f"{number}. {escape(step)}" for number, step in enumerate(route["steps"], 1))
        text = (
            f"<b>{escape(route['title'])}</b>\n"
            f"Длительность: {escape(route['days'])}\n\n"
            f"{escape(route['idea'])}\n\n"
            f"<b>План:</b>\n{steps}"
        )
        await show_message(
            query,
            text,
            reply_markup=back_menu("routes"),
        )
        return

    if data.startswith("quiz:"):
        index = int(data.split(":", maxsplit=1)[1])
        question = QUIZ[index]
        await show_message(
            query,
            f"<b>Вопрос {index + 1}/{len(QUIZ)}</b>\n\n{escape(question['question'])}",
            reply_markup=quiz_keyboard(index),
        )
        return

    if data.startswith("quiz_answer:"):
        _, index_text, selected = data.split(":", maxsplit=2)
        index = int(index_text)
        question = QUIZ[index]
        is_correct = selected == question["answer"]
        result = "Верно!" if is_correct else f"Не совсем. Правильный ответ: {question['answer']}."

        if index + 1 < len(QUIZ):
            markup = keyboard([[("Следующий вопрос", f"quiz:{index + 1}")], [("🏠 Меню", "menu")]])
        else:
            markup = keyboard([[("Пройти еще раз", "quiz:0"), ("🏠 Меню", "menu")]])

        await show_message(
            query,
            f"<b>{escape(result)}</b>",
            reply_markup=markup,
        )
        return

    logger.warning("Unknown callback data: %s", data)
    await show_message(query, "Не понял кнопку. Вернемся в меню.", reply_markup=main_menu())


def run() -> None:
    load_dotenv()
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN is not set. Create .env from .env.example and paste your token.")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(on_button))

    logger.info("History guide bot is running")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    run()
