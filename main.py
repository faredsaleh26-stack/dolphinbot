import logging
import os
from typing import Dict, List

import httpx
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini").strip()
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "أنت مساعد ذكي ومفيد. أجب بوضوح وباختصار وباللغة التي يكتب بها المستخدم.",
)

MAX_HISTORY = 20
TELEGRAM_MAX_LEN = 4096

user_histories: Dict[int, List[Dict[str, str]]] = {}


async def ask_openrouter(messages: List[Dict[str, str]]) -> str:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(OPENROUTER_URL, headers=headers, json=payload)

    if response.status_code != 200:
        raise ValueError(f"خطأ من OpenRouter ({response.status_code}): {response.text}")

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        return ""
    return (choices[0].get("message", {}).get("content") or "").strip()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text("أهلاً بك! أرسل سؤالك وسأجيبك فوراً. استخدم /reset لبدء محادثة جديدة.")


async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    user_histories.pop(update.effective_user.id, None)
    await update.message.reply_text("تم مسح سجل المحادثة. يمكنك البدء من جديد.")


async def send_long_message(update: Update, text: str) -> None:
    if not update.message:
        return
    if not text:
        await update.message.reply_text("لم يصل رد من النموذج، حاول مرة أخرى.")
        return

    for i in range(0, len(text), TELEGRAM_MAX_LEN):
        await update.message.reply_text(text[i : i + TELEGRAM_MAX_LEN])


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text or not update.effective_user:
        return

    user_id = update.effective_user.id
    user_text = update.message.text.strip()

    history = user_histories.setdefault(user_id, [])
    history.append({"role": "user", "content": user_text})
    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]
        user_histories[user_id] = history

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action="typing"
    )

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history
    try:
        reply_text = await ask_openrouter(messages)
        if reply_text:
            history.append({"role": "assistant", "content": reply_text})
        await send_long_message(update, reply_text)

    except ValueError as err:
        await update.message.reply_text(str(err))
    except Exception as err:
        logger.exception("Error while handling message: %s", err)
        await update.message.reply_text("حدث خطأ أثناء الاتصال بالنموذج، حاول مرة أخرى لاحقاً.")


def main() -> None:
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Missing TELEGRAM_TOKEN environment variable.")
    if not OPENROUTER_API_KEY:
        raise RuntimeError("Missing OPENROUTER_API_KEY environment variable.")

    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("reset", reset_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()