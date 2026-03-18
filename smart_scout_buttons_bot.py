import logging
import subprocess
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# =============== CONFIG ===============

# ضع هنا توكن البوت من BotFather (للبوت الجديد فقط)
BOT_TOKEN = "8637290655:AAH8IpDHbLjYidxoxkh4B8kl0WzJP-1YBzk"

# =============== LOGGING ==============

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# =============== HANDLERS =============

# /start → يرسل الأزرار
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = [
        [
            InlineKeyboardButton(
                "Wallet", callback_data="wallet:run"
            ),
            InlineKeyboardButton(
                "Token Check", callback_data="token-check:start"
            ),
        ],
        [
            InlineKeyboardButton(
                "Contest", callback_data="contest:info"
            ),
            InlineKeyboardButton(
                "Help", callback_data="menu:help"
            ),
        ],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text("Choose an action:", reply_markup=reply_markup)


# ضغط الأزرار → يرسل رد بسيط (مؤقتًا)
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    data = query.data

    # Wallet button → run existing Binance wallet script
    if data == "wallet:run":
        try:
            result = subprocess.run(
                ["python", "binance_wallet_check.py"],
                cwd="C:/Users/wayme/.openclaw/workspace",
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode == 0:
                output = result.stdout.strip()
                lines = output.splitlines()
                if len(lines) > 30:
                    lines = lines[-30:]
                await query.message.reply_text("\n".join(lines))
            else:
                await query.message.reply_text(
                    f"Wallet script error (code {result.returncode}):\n" + result.stderr[:1000]
                )
        except Exception as e:
            await query.message.reply_text(f"Failed to run wallet script: {e}")

    # Token Check button → ask for a token symbol (basic prompt for now)
    elif data == "token-check:start":
        await query.message.reply_text(
            "Send token symbol or contract (e.g. BTCB, WBTC, 0x...):\n(Reply in chat and I will inspect it in a future version.)"
        )

    # Contest button → send Binance contest info
    elif data == "contest:info":
        await query.message.reply_text(
            "Calling all builders. 👷\n\n"
            "Build the future of Crypto AI and win a share of 48.6 BNB.\n\n"
            "Create your own OpenClaw AI assistant. This could be a trading bot, crypto educator, "
            "or a tool that improves the Binance user experience.\n\n"
            "To join:\n"
            "👉 Build anything that enhances Binance product ecosystem\n"
            "👉 Quote the official Binance post to show your project\n"
            "👉 Submit your entry: https://binance.com/en/survey/c707e12435d44eaba19cdbc6bbe6f21d\n\n"
            "Campaign period: Mar 4 to Mar 18, 2026"
        )

    # Help button → explain buttons
    elif data == "menu:help":
        await query.message.reply_text(
            "Buttons:\n"
            "- Wallet: show BTC price and your Spot wallet summary (via Binance API).\n"
            "- Token Check: (upcoming) inspect a token by symbol or contract.\n"
            "- Contest: info and link for the Binance Crypto AI builder campaign.\n"
            "- Help: this menu."
        )

    else:
        await query.message.reply_text(f"Unknown action: {data}")


# =============== MAIN =================

def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "PUT_YOUR_NEW_BOT_TOKEN_HERE":
        raise RuntimeError("Please set your Telegram bot token in BOT_TOKEN.")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))

    logger.info("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
