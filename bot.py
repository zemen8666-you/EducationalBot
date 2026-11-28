import os
import sqlite3
import logging
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

load_dotenv()
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")

# ---------------------------------------------------------
# 1. SQLite Database Setup
# ---------------------------------------------------------
conn = sqlite3.connect("bot_data.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    lang TEXT DEFAULT 'am',
    score INTEGER DEFAULT 0
)
""")
conn.commit()


def set_user_lang(user_id: int, lang: str):
    cursor.execute(
        "INSERT INTO users (user_id, lang) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET lang = excluded.lang",
        (user_id, lang),
    )
    conn.commit()


def get_user_lang(user_id: int) -> str:
    cursor.execute("SELECT lang FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else "am"


def add_score(user_id: int, points: int = 1):
    cursor.execute(
        "INSERT INTO users (user_id, score) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET score = score + excluded.score",
        (user_id, points),
    )
    conn.commit()


def get_score(user_id: int) -> int:
    cursor.execute("SELECT score FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else 0


# ---------------------------------------------------------
# 2. Spiritual Q&A Data (Amharic & Afaan Oromoo)
# ---------------------------------------------------------
QUESTIONS = {
    "am": [
        {
            "q": "1. በመጽሐፍ ቅዱስ መሠረት የመጀመሪያው ትእዛዝ የትኛው ነው?",
            "options": [
                "ጌታ አምላክህን በፍጹም ልብህ ውደድ",
                "አትስረቅ",
                "ሰንበትን አክብር",
                "አትሐስድ",
            ],
            "answer": 0,
        },
        {
            "q": "2. 'ጸሎት የነፍስ እስትንፋስ ነው' የሚለው ሐሳብ ምንን ያመለክታል?",
            "options": [
                "ከእግዚአብሔር ጋር ያለንን ግንኙነት እና የመንፈስ ሕይወት",
                "የአካል እንቅስቃሴን ብቻ",
                "የጽሑፍ ንባብን ብቻ",
                "የዕለት ተዕለት ስራን ብቻ",
            ],
            "answer": 0,
        },
    ],
    "om": [
        {
            "q": "1. Akka Macaafa Qulqulluutti ajajni jalqabaa isa kami?",
            "options": [
                "Waaqayyo Gooftaa keetii garaa kee guutuun jaalladhu",
                "Hin hatin",
                "Guyyaa Sanbataa kabaji",
                "Hin hinaafin",
            ],
            "answer": 0,
        },
        {
            "q": "2. 'Kadhannaan hafuura lubbuuti' jechuun maal agarsiisa?",
            "options": [
                "Walitti dhufeenya Waaqayyoo wajjin qabnuu fi jireenya hafuuraa",
                "Sochii qaamaa qofa",
                "Dubbisa qofa",
                "Hojii guyyaa guyyaa qofa",
            ],
            "answer": 0,
        },
    ],
}


def main_menu_keyboard(lang: str) -> ReplyKeyboardMarkup:
    if lang == "om":
        buttons = [
            ["❓ Gaaffii Jalqabi", "📊 Qabxii Koo"],
            ["🌐 Afaan Jijjiiri", "ℹ️ Waa'ee Bootii"],
        ]
    else:
        buttons = [
            ["❓ ጥያቄ ጀምር", "📊 ነጥቤን እይ"],
            ["🌐 ቋንቋ ቀይር", "ℹ️ ስለ ቦቱ"],
        ]
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)


def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("አማርኛ 🇪🇹", callback_data="lang_am"),
                InlineKeyboardButton("Afaan Oromoo 🌳", callback_data="lang_om"),
            ]
        ]
    )


def question_keyboard(lang: str, q_index: int) -> InlineKeyboardMarkup:
    q_data = QUESTIONS[lang][q_index]
    rows = []
    for idx, opt in enumerate(q_data["options"]):
        rows.append(
            [InlineKeyboardButton(opt, callback_data=f"ans_{lang}_{q_index}_{idx}")]
        )
    return InlineKeyboardMarkup(rows)


# ---------------------------------------------------------
# 3. Command & Message Handlers
# ---------------------------------------------------------
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    lang = get_user_lang(user.id)
    set_user_lang(user.id, lang)

    text = (
        f"ሰላም {user.first_name}! ወደ መንፈሳዊ ጥያቄና መልስ ቦት እንኳን ደህና መጡ።\n"
        "እባክዎ የመረጡትን ቋንቋ ይምረጡ / Maaloo afaan filadhu:"
    )
    await message.reply_text(text, reply_markup=language_keyboard())
    await message.reply_text("ዋና ማውጫ / Main Menu:", reply_markup=main_menu_keyboard(lang))


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not message.text or not user:
        return

    user_id = user.id
    msg = message.text.strip()
    lang = get_user_lang(user_id)

    if msg in ["🌐 ቋንቋ ቀይር", "🌐 Afaan Jijjiiri"]:
        await message.reply_text("ቋንቋ ይምረጡ / Afaan filadhu:", reply_markup=language_keyboard())

    elif msg in ["❓ ጥያቄ ጀምር", "❓ Gaaffii Jalqabi"]:
        q_item = QUESTIONS[lang][0]
        await message.reply_text(q_item["q"], reply_markup=question_keyboard(lang, 0))

    elif msg in ["📊 ነጥቤን እይ", "📊 Qabxii Koo"]:
        score = get_score(user_id)
        if lang == "om":
            await message.reply_text(f"📊 Qabxiin keessan amma: {score}", reply_markup=main_menu_keyboard(lang))
        else:
            await message.reply_text(f"📊 የአሁኑ ነጥብዎ: {score}", reply_markup=main_menu_keyboard(lang))

    elif msg in ["ℹ️ ስለ ቦቱ", "ℹ️ Waa'ee Bootii"]:
        if lang == "om":
            await message.reply_text(
                "ℹ️ Bootiin kun gaaffiiwwanii fi deebiiwwan hafuuraa barnootaaf gargaarudha.",
                reply_markup=main_menu_keyboard(lang),
            )
        else:
            await message.reply_text(
                "ℹ️ ይህ ቦት ለመንፈሳዊ ትምህርትና እውቀት የሚረዳ የጥያቄና መልስ ቦት ነው።",
                reply_markup=main_menu_keyboard(lang),
            )
    else:
        if lang == "om":
            await message.reply_text("Maaloo menu gadii fayyadamaa.", reply_markup=main_menu_keyboard(lang))
        else:
            await message.reply_text("እባክዎ ከታች ያሉትን ቁልፎች ይጠቀሙ።", reply_markup=main_menu_keyboard(lang))


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query or not query.data:
        return

    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "lang_am":
        set_user_lang(user_id, "am")
        await query.edit_message_text("ቋንቋ ወደ አማርኛ ተቀይሯል። 🇪🇹")
        if query.message:
            await query.message.reply_text("ዋና ማውጫ:", reply_markup=main_menu_keyboard("am"))

    elif data == "lang_om":
        set_user_lang(user_id, "om")
        await query.edit_message_text("Afaan gara Afaan Oromootti jijjiirameera. 🌳")
        if query.message:
            await query.message.reply_text("Maaddii guddaa:", reply_markup=main_menu_keyboard("om"))

    elif data.startswith("ans_"):
        _, lang, q_idx_str, chosen_str = data.split("_")
        q_idx = int(q_idx_str)
        chosen = int(chosen_str)
        q_data = QUESTIONS[lang][q_idx]

        if chosen == q_data["answer"]:
            add_score(user_id, 1)
            feedback = "Sirriidha! (+1) ✅" if lang == "om" else "ትክክል ነው! (+1) ✅"
        else:
            correct_text = q_data["options"][q_data["answer"]]
            feedback = (
                f"Dogoggora. Deebii sirrii: {correct_text} ❌"
                if lang == "om"
                else f"ትክክል አይደለም። ትክክለኛው መልስ: {correct_text} ❌"
            )

        await query.edit_message_text(f"{q_data['q']}\n\n{feedback}")

        if query.message:
            next_idx = q_idx + 1
            if next_idx < len(QUESTIONS[lang]):
                next_q = QUESTIONS[lang][next_idx]
                await query.message.reply_text(next_q["q"], reply_markup=question_keyboard(lang, next_idx))
            else:
                score = get_score(user_id)
                done_msg = (
                    f"Gaaffiiwwan xumuramaniiru! Qabxii waliigalaa: {score}"
                    if lang == "om"
                    else f"ጥያቄዎቹ ተጠናቀዋል! አጠቃላይ ነጥብዎ: {score}"
                )
                await query.message.reply_text(done_msg, reply_markup=main_menu_keyboard(lang))


# ---------------------------------------------------------
# 4. Run Bot
# ---------------------------------------------------------
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is not set!")

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
