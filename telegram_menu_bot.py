import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# ====================== CONFIG ======================

# ضع هنا توكن البوت من BotFather:
BOT_TOKEN = "8666983172:AAFcEgXznlnkdagWXMSmSrn6hE1lqM38_wI"

# ====================== LOGGING =====================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ====================== HANDLERS ====================

# /start → يرسل الأزرار
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = [
        [
            InlineKeyboardButton(
                "Scout اليومي", callback_data="my-daily-scout:run-report"
            )
        ],
        [
            InlineKeyboardButton(
                "تحقق توكن", callback_data="my-daily-scout:token-check"
            )
        ],
        [
            InlineKeyboardButton(
                "رصيدي", callback_data="my-daily-scout:show-balance"
            )
        ],
        [
            InlineKeyboardButton(
                "Trade", callback_data="my-daily-scout:trade"
            )
        ],
        [
            InlineKeyboardButton(
                "مساعدة", callback_data="my-daily-scout:help"
            )
        ],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text("اختر ما تريد:", reply_markup=reply_markup)


# التعامل مع ضغط الأزرار
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    data = query.data  # مثل: my-daily-scout:run-report

    if data == "my-daily-scout:run-report":
        await query.message.reply_text("scout")
    elif data == "my-daily-scout:token-check":
        await query.message.reply_text("token-check")
    elif data == "my-daily-scout:show-balance":
        await query.message.reply_text("balance")
    elif data == "my-daily-scout:trade":
        await query.message.reply_text("Trading feature is selected. Please specify what you want to trade.")
    elif data == "my-daily-scout:help":
        await query.message.reply_text("help")
    else:
        await query.message.reply_text(f"Unknown action: {data}")


# ====================== MAIN ========================

def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "PUT_YOUR_BOT_TOKEN_HERE":
        raise RuntimeError("Please set your Telegram bot token in BOT_TOKEN.")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))

    logger.info("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
