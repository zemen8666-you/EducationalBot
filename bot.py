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
# 2. Spiritual Q&A Data (Amharic & Afaan Oromoo + Optional Photo)
# ---------------------------------------------------------
QUESTIONS = {
    "am": [
        {
            "q": "1. ጾማችን ፍጹም እንዲሆን ከምግብ መከልከል በተጨማሪ ምን ያስፈልጋል?",
            "photo": None,
            "options": [
                "ልብን ከቂምና ከተንኮል ማንጻትና መፋቀር",
                "የምግብ ሰዓት መቀየር ብቻ",
                "ዝምታን ብቻ መያዝ",
                "ከሰው መራቅ ብቻ",
            ],
            "answer": 0,
        },
        {
            "q": "2. በጽሑፉ መሠረት የእግዚአብሔር ቁጣና ምሕረት እንዴት ናቸው?",
            "photo": None,
            "options": [
                "ቁጣው ጊዜያዊ ነው፤ ምሕረቱ ለዘላለም ነው",
                "ቁጣው ለዘላለም ነው፤ ምሕረቱ ጊዜያዊ ነው",
                "ምሕረት የለውም፤ ቁጣ ብቻ አለ",
                "ምንም አይቆጣምም አይምርምም",
            ],
            "answer": 0,
        },
        {
            "q": "3. የፈጣሪን የቁጣ እሳት ማጥፋት የሚቻለው በምንድን ነው?",
            "photo": None,
            "options": [
                "በዕንባና በንስሓ በመለመን",
                "በክርክርና በፍርድ",
                "በራስ ጽድቅ ብቻ",
                "በመሸሸግ ብቻ",
            ],
            "answer": 0,
        },
        {
            "q": "4. የአብነት ትምህርትና መንፈሳዊ ትጋት ዋና ዓላማ ምንድን ነው?",
            "photo": None,
            "options": [
                "በእውቀት፣ በትሕትናና በፍቅር ማደግ",
                "ለታይታና ለክርክር ብቻ",
                "ለራስ ጥቅም ብቻ",
                "ምንም ዓላማ የለውም",
            ],
            "answer": 0,
        },
        {
            "q": "5. በበደል ወቅት ወደ እግዚአብሔር ስንመለስ ምን ባሕርይ ይጠብቀናል?",
            "photo": None,
            "options": [
                "በንስሓ የሚቀበል መሐሪ አባት",
                "ሁልጊዜ የሚበቀል ጠላት",
                "የማይሰማ አምላክ",
                "በፍርሃት የሚያባርር",
            ],
            "answer": 0,
        },
    ],
    "om": [
        {
            "q": "1. Soomni keenya guutuu akka ta'uuf nyaata irraa of qusachuu malee maaltu barbaachisa?",
            "photo": None,
            "options": [
                "Garaa haaloo fi hammeenya irraa qulqulleeffachuu",
                "Sa'aatii nyaataa jijjiiruu qofa",
                "Callisuu qofa",
                "Nama irraa fagaachuu qofa",
            ],
            "answer": 0,
        },
        {
            "q": "2. Akka barreeffama kanaatti dheekkamsiifi araarri Waaqayyoo akkamiti?",
            "photo": None,
            "options": [
                "Dheekkamsi yeroof; araarri bara baraati",
                "Dheekkamsi bara baraa; araarri yeroof",
                "Araara hin qabu; dheekkamsa qofa",
                "Hin dheekkamu hin araaramus",
            ],
            "answer": 0,
        },
        {
            "q": "3. Ibidda dheekkamsa Uumaa dhaamsuun maaliin danda'ama?",
            "photo": None,
            "options": [
                "Imimmaaniifi yaada garaa geddarannaan kadhachuu",
                "Falmii fi murtii qofaan",
                "Qajeelummaa ofii qofaan",
                "Dhokachuu qofaan",
            ],
            "answer": 0,
        },
        {
            "q": "4. Kaayyoon ijoo barnoota abnetii fi tattaaffii hafuuraa maali dha?",
            "photo": None,
            "options": [
                "Beekumsa, gad of qabuu fi jaalalaan guddachuu",
                "Of mul'isuu fi falmiif qofa",
                "Faayidaa ofii qofaaf",
                "Kaayyoo hin qabu",
            ],
            "answer": 0,
        },
        {
            "q": "5. Yeroo cubbuu booda gara Waaqayyootti deebinu maal eegganna?",
            "photo": None,
            "options": [
                "Yaada garaa geddarannaan kan simatu Abbaa araaraa",
                "Yeroo hunda kan haaloo ba'u",
                "Kan hin dhageenye",
                "Sodaa fi ari'atamaan",
            ],
            "answer": 0,
        },
    ],
}

# ---------------------------------------------------------
# 3. Group Advice Data (Amharic & Afaan Oromoo)
# ---------------------------------------------------------
ADVICE_LIST = {
    "am": [
        "🕊️ ምክር፦ ጾምን እንጹም፣ ባልንጀራችንንም እንውደድ። ዓይን፣ አንደበትና ጆሮ ከክፉ ይጹሙ፤ ልባችን ከቂምና ከተንኮል ይንጻ።",
        "📖 ምክር፦ የእግዚአብሔር ቁጣ ጊዜያዊ፣ ምሕረቱ ግን ለዘላለም ነው። በንስሓና በዕንባ ወደ መሐሪው አባታችን እንቅረብ።",
        "🙏 ምክር፦ «አቤቱ ቅጣኝ ነገር ግን እንዳታዋርደኝ» ብለን በትሕትና በመለመን እና በፍቅር በመኖር እግዚአብሔርን ደስ እናሰኝ።",
        "📚 ምክር፦ በትምህርትና በጸሎት መትጋት የተማርነውን በሕይወት እንድንገልጽና ለሌሎች በፍቅር እንድናካፍል ያግዘናል።",
        "💛 ምክር፦ ፍቅርና ትሕትና ካሉን መንፈሳዊ ሕይወታችን ፍሬያማና ሰላማዊ ይሆናል፤ እርስ በርሳችን እንተጋገዝ።",
    ],
    "om": [
        "🕊️ Gorsa፦ Haa soomnu, ollaa keenyas haa jaallannu. Iji, arrabniifi gurri hammeenya irraa haa sooman; garaanis haaloo irraa haa qulqullaa'u.",
        "📖 Gorsa፦ Dheekkamsi Waaqayyoo yeroof, araarri isaa garuu bara baraati. Yaada garaa geddarannaa fi imimmaan dhaan gara Abbaa araaraa haa dhihaannu.",
        "🙏 Gorsa፦ «Yaa Waaqayyo na adabi, garuu na hin salphisin» jedhanii gad of qabuun kadhachuu fi jaalalaan jiraachuun Waaqayyoon haa gammachiisnu.",
        "📚 Gorsa፦ Barnootaa fi kadhannaa irratti jabaachuun wanta baranne jireenyaan akka argisiisnuufi warra kaaniif jaalalaan akka qoodnu nu gargaara.",
        "💛 Gorsa፦ Jaalalaa fi gad of qabuu yoo qabaanne jireenyi hafuuraa keenya firii qabeessaa fi nagaa ta'a; waliif haa gargaarru.",
    ],
}


# ---------------------------------------------------------
# 4. Keyboards & Question Sender
# ---------------------------------------------------------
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


async def send_question(message, lang: str, q_index: int):
    q_item = QUESTIONS[lang][q_index]
    photo = q_item.get("photo")

    if photo:
        try:
            if photo.startswith(("http://", "https://")):
                await message.reply_photo(
                    photo=photo,
                    caption=q_item["q"],
                    reply_markup=question_keyboard(lang, q_index),
                )
                return
            elif os.path.exists(photo):
                with open(photo, "rb") as img_file:
                    await message.reply_photo(
                        photo=img_file,
                        caption=q_item["q"],
                        reply_markup=question_keyboard(lang, q_index),
                    )
                return
            else:
                logging.warning(f"Photo not found: {photo}")
        except Exception as e:
            logging.error(f"Failed to send photo for question {q_index}: {e}")

    await message.reply_text(q_item["q"], reply_markup=question_keyboard(lang, q_index))


# ---------------------------------------------------------
# 5. Commands (Private & Group)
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


async def group_message_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return

    text_body = " ".join(context.args).strip() if context.args else ""
    if not text_body:
        await message.reply_text(
            "እባክዎ ከ `/message` ቀጥሎ መልዕክቱን ያስገቡ።\nምሳሌ፦ `/message ሰላም ለሁሉም`"
        )
        return

    await message.reply_text(f"📢 መልዕክት:\n\n{text_body}")


async def group_question_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return

    lang = "am"
    if context.args and context.args[0].lower() in ["am", "om"]:
        lang = context.args[0].lower()

    await send_question(message, lang, 0)


async def group_advice_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message:
        return

    lang = "am"
    if context.args and context.args[0].lower() in ["am", "om"]:
        lang = context.args[0].lower()
    elif user:
        lang = get_user_lang(user.id)

    advices = ADVICE_LIST.get(lang, ADVICE_LIST["am"])
    idx = (message.message_id or 0) % len(advices)
    await message.reply_text(advices[idx])


# ---------------------------------------------------------
# 6. Text & Callback Handlers
# ---------------------------------------------------------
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
        await send_question(message, lang, 0)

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
        if message.chat and message.chat.type == "private":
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

        if query.message and query.message.photo:
            await query.edit_message_caption(caption=f"{q_data['q']}\n\n{feedback}")
        else:
            await query.edit_message_text(f"{q_data['q']}\n\n{feedback}")

        if query.message:
            next_idx = q_idx + 1
            if next_idx < len(QUESTIONS[lang]):
                await send_question(query.message, lang, next_idx)
            else:
                score = get_score(user_id)
                done_msg = (
                    f"Gaaffiiwwan xumuramaniiru! Qabxii waliigalaa: {score}"
                    if lang == "om"
                    else f"ጥያቄዎቹ ተጠናቀዋል! አጠቃላይ ነጥብዎ: {score}"
                )
                await query.message.reply_text(done_msg, reply_markup=main_menu_keyboard(lang))


# ---------------------------------------------------------
# 7. Run Bot
# ---------------------------------------------------------
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is not set!")

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("message", group_message_command))
    app.add_handler(CommandHandler("question", group_question_command))
    app.add_handler(CommandHandler("advice", group_advice_command))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
