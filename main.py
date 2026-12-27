import os, requests
from urllib.parse import quote
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.environ["BOT_TOKEN"]
OPENROUTER_KEY = os.environ["OPENROUTER_API_KEY"]
MODEL = "cognitivecomputations/dolphin3.0-mistral-24b:free"

SYSTEM = "أنت مساعد ذكي ودود. جاوب بالعربية دائماً إلا إذا طلب المستخدم غير ذلك. كن مباشراً ومفيداً بدون محاضرات زائدة."
history = {}

def ask_ai(user_id, text):
    msgs = history.setdefault(user_id, [{"role": "system", "content": SYSTEM}])
    msgs.append({"role": "user", "content": text})
    try:
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENROUTER_KEY}"},
            json={"model": MODEL, "messages": msgs[-21:]},
            timeout=90,
        )
        data = r.json()
        if "choices" in data:
            reply = data["choices"][0]["message"]["content"]
            msgs.append({"role": "assistant", "content": reply})
            return reply
        print(data)
    except Exception as e:
        print(e)
    return "النموذج مشغول الحين، جرّب بعد شوية."

def translate(text):
    try:
        r = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": "en", "dt": "t", "q": text},
            timeout=20,
        )
        return "".join(part[0] for part in r.json()[0])
    except Exception:
        return text

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك 👋\n"
        "ارسل أي سؤال وأجاوبك.\n"
        "/img وصف الصورة: أرسم لك صورة\n"
        "/clear: مسح ذاكرة المحادثة"
    )

async def clear(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    history.pop(update.effective_user.id, None)
    await update.message.reply_text("تم مسح الذاكرة ✅")

async def img(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(ctx.args)
    if not prompt:
        await update.message.reply_text("اكتب وصف بعد الأمر، مثال:\n/img قط فوق سطح بيت يمني وقت الغروب")
        return
    await update.message.reply_text("جاري رسم الصورة 🎨")
    english = translate(prompt)
    url = f"https://image.pollinations.ai/prompt/{quote(english)}?width=1024&height=1024&nologo=true"
    await update.message.reply_photo(photo=url, caption=prompt)

async def chat(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    reply = ask_ai(update.effective_user.id, update.message.text)
    await update.message.reply_text(reply)

app = Application.builder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", start))
app.add_handler(CommandHandler("clear", clear))
app.add_handler(CommandHandler("img", img))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
print("Bot is running...")
app.run_polling()