"""
╔══════════════════════════════════════════════════════╗
║       OpenClaw AI Assistant — Binance Edition        ║
║  Contest Entry: Build the future of Crypto AI 🏆    ║
╚══════════════════════════════════════════════════════╝

Features:
  - 📊 Market Overview (top gainers/losers, BTC dominance)
  - 💼 Portfolio Tracker (live wallet + USDT valuation)
  - 📈 AI Scout (RSI signal scanner across top pairs)
  - 📉 Smart Trade (market buy/sell from Telegram inline)
  - 🔔 Price Alerts (set alerts, get notified automatically)
  - 📰 Crypto News (live headlines from CoinTelegraph & CoinDesk)
"""

import logging
import os
import time
import asyncio
import urllib.request
import xml.etree.ElementTree as ET
from decimal import Decimal
from datetime import datetime

from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ====================== CONFIG ======================

load_dotenv()

BOT_TOKEN   = "8666983172:AAFcEgXznlnkdagWXMSmSrn6hE1lqM38_wI"
API_KEY     = os.getenv("BINANCE_API_KEY")
API_SECRET  = os.getenv("BINANCE_API_SECRET")

# In-memory alert store: { chat_id: [ {symbol, direction, price} ] }
ALERTS: dict[int, list] = {}

# Conversation state: { chat_id: state_string }
USER_STATE: dict[int, str] = {}

# ====================== LOGGING =====================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ====================== BINANCE CLIENT ==============

def get_client() -> Client:
    if not API_KEY or not API_SECRET:
        raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_API_SECRET in .env")
    client = Client(API_KEY, API_SECRET)
    # Sync time offset
    server_time = client.get_server_time()["serverTime"]
    client.timestamp_offset = server_time - int(time.time() * 1000)
    return client

# ====================== SYMBOL HELPER ===============

def normalize_symbol(raw: str, client: Client) -> str | None:
    """
    Try to resolve a user-typed symbol to a valid Binance symbol.
    Accepts:  BNB  →  BNBUSDT
              bnbusdt  →  BNBUSDT
              BNB/USDT  →  BNBUSDT
    Returns the valid symbol string, or None if it cannot be resolved.
    """
    s = raw.upper().replace("/", "").replace("-", "").replace("_", "")
    candidates = [s] if s.endswith("USDT") else [s, s + "USDT"]
    for candidate in candidates:
        try:
            client.get_symbol_ticker(symbol=candidate)
            return candidate          # valid!
        except BinanceAPIException:
            continue
    return None

# ====================== RSI HELPER ==================

def compute_rsi(closes: list[float], period: int = 14) -> float:
    """Compute RSI from a list of closing prices."""
    if len(closes) < period + 1:
        return 50.0
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains  = [d for d in deltas if d > 0]
    losses = [-d for d in deltas if d < 0]
    avg_gain = sum(gains[-period:]) / period if gains else 0
    avg_loss = sum(losses[-period:]) / period if losses else 0.0001
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)

# ====================== MAIN MENU ===================

MAIN_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("📊 Market Overview", callback_data="menu:market"),
        InlineKeyboardButton("💼 Portfolio",        callback_data="menu:portfolio"),
    ],
    [
        InlineKeyboardButton("🤖 AI Scout",         callback_data="menu:scout"),
        InlineKeyboardButton("📉 Smart Trade",      callback_data="menu:trade"),
    ],
    [
        InlineKeyboardButton("🔔 Price Alerts",     callback_data="menu:alerts"),
        InlineKeyboardButton("🎓 Crypto Educator",  callback_data="menu:educator"),
    ],
    [
        InlineKeyboardButton("📰 Crypto News",      callback_data="menu:news"),
        InlineKeyboardButton("ℹ️ About OpenClaw",   callback_data="menu:about"),
    ],
])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    USER_STATE.pop(update.effective_chat.id, None)
    await update.message.reply_text(
        "🦅 *OpenClaw AI Assistant*\n\n"
        "Your intelligent Binance companion — trade smarter, track better, learn faster.\n\n"
        "Choose an action below:",
        parse_mode="Markdown",
        reply_markup=MAIN_KEYBOARD,
    )

# ====================== MARKET OVERVIEW =============

async def handle_market(query) -> None:
    try:
        client = get_client()
        tickers = client.get_ticker()          # all 24h tickers

        # Sort by price change %
        sorted_tickers = sorted(
            [t for t in tickers if t["symbol"].endswith("USDT")],
            key=lambda x: float(x["priceChangePercent"]),
            reverse=True,
        )
        top_gainers = sorted_tickers[:5]
        top_losers  = sorted_tickers[-5:][::-1]

        # BTC dominance approximation via BTC market cap vs total
        btc = next((t for t in tickers if t["symbol"] == "BTCUSDT"), None)
        btc_price  = float(btc["lastPrice"])  if btc else 0
        btc_volume = float(btc["quoteVolume"]) if btc else 0

        total_volume = sum(float(t["quoteVolume"]) for t in tickers if t["symbol"].endswith("USDT"))
        dominance = round((btc_volume / total_volume * 100), 1) if total_volume else 0

        lines = [f"📊 *Market Overview* — {datetime.utcnow().strftime('%H:%M UTC')}\n"]
        lines.append(f"₿ BTC: *${btc_price:,.2f}* | Vol-Dominance: *{dominance}%*\n")

        lines.append("🟢 *Top 5 Gainers (USDT pairs)*")
        for t in top_gainers:
            pct = float(t["priceChangePercent"])
            lines.append(f"  +{pct:.2f}%  {t['symbol']}  @ ${float(t['lastPrice']):,.4f}")

        lines.append("\n🔴 *Top 5 Losers (USDT pairs)*")
        for t in top_losers:
            pct = float(t["priceChangePercent"])
            lines.append(f"  {pct:.2f}%  {t['symbol']}  @ ${float(t['lastPrice']):,.4f}")

        await query.message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")]]),
        )
    except Exception as e:
        await query.message.reply_text(f"❌ Market fetch failed: {e}")

# ====================== PORTFOLIO ===================

async def handle_portfolio(query) -> None:
    try:
        client = get_client()
        account  = client.get_account(recvWindow=60000)
        balances = account.get("balances", [])

        nonzero = [(b["asset"], Decimal(b["free"]), Decimal(b["locked"]))
                   for b in balances
                   if Decimal(b["free"]) + Decimal(b["locked"]) > 0]

        if not nonzero:
            await query.message.reply_text("Your wallet is empty.")
            return

        lines = ["💼 *Portfolio Summary*\n"]
        total_usdt = Decimal("0")

        for asset, free, locked in nonzero:
            total = free + locked
            if asset == "USDT":
                usdt_val = total
            else:
                try:
                    ticker = client.get_symbol_ticker(symbol=f"{asset}USDT")
                    usdt_val = total * Decimal(ticker["price"])
                except Exception:
                    usdt_val = Decimal("0")
            total_usdt += usdt_val
            lock_str = f" (🔒{locked})" if locked > 0 else ""
            usdt_str = f" ≈ ${usdt_val:,.2f}" if usdt_val > 0 else ""
            lines.append(f"  • *{asset}*: {free}{lock_str}{usdt_str}")

        lines.append(f"\n💵 *Total ≈ ${total_usdt:,.2f} USDT*")

        await query.message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")]]),
        )
    except Exception as e:
        await query.message.reply_text(f"❌ Portfolio fetch failed: {e}")

# ====================== AI SCOUT ====================

SCOUT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT",
]

async def handle_scout(query) -> None:
    await query.message.reply_text("🤖 Running AI Scout... please wait ⏳")
    try:
        client  = get_client()
        signals = []

        for symbol in SCOUT_SYMBOLS:
            klines = client.get_klines(symbol=symbol, interval=Client.KLINE_INTERVAL_1HOUR, limit=30)
            closes = [float(k[4]) for k in klines]
            rsi    = compute_rsi(closes)

            # Simple moving averages
            ma7  = sum(closes[-7:])  / 7
            ma20 = sum(closes[-20:]) / 20
            last = closes[-1]

            trend = "📈" if ma7 > ma20 else "📉"

            if rsi < 35:
                signal = "🟢 BUY SIGNAL (Oversold)"
            elif rsi > 70:
                signal = "🔴 SELL SIGNAL (Overbought)"
            elif ma7 > ma20 and rsi < 60:
                signal = "🟡 BULLISH BIAS"
            elif ma7 < ma20 and rsi > 45:
                signal = "🟡 BEARISH BIAS"
            else:
                signal = "⚪ NEUTRAL"

            signals.append(f"{trend} *{symbol}*: RSI={rsi} — {signal}")

        lines = ["🤖 *AI Scout Report* (1H candles)\n"] + signals + [
            "\n_RSI<35 = oversold buy zone | RSI>70 = overbought sell zone_",
            "_MA7 vs MA20 trend filter applied._",
        ]
        await query.message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")]]),
        )
    except Exception as e:
        await query.message.reply_text(f"❌ Scout failed: {e}")

# ====================== SMART TRADE =================

TRADE_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("🟢 Market BUY",  callback_data="trade:buy"),
        InlineKeyboardButton("🔴 Market SELL", callback_data="trade:sell"),
    ],
    [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")],
])

async def handle_trade_menu(query) -> None:
    await query.message.reply_text(
        "📉 *Smart Trade*\n\nChoose a direction:",
        parse_mode="Markdown",
        reply_markup=TRADE_KEYBOARD,
    )

async def handle_trade_direction(query, context, direction: str) -> None:
    chat_id = query.message.chat_id
    USER_STATE[chat_id] = f"await_trade_{direction}"
    context.user_data["trade_direction"] = direction
    await query.message.reply_text(
        f"✏️ *{direction.upper()} Order*\n\n"
        "Send me the order in this format:\n"
        "`SYMBOL QUANTITY`\n\n"
        "Example: `BNBUSDT 0.1`\n\n"
        "Type /cancel to abort.",
        parse_mode="Markdown",
    )

async def execute_trade(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    state   = USER_STATE.get(chat_id, "")
    if not state.startswith("await_trade_"):
        return

    direction = context.user_data.get("trade_direction", "buy")
    parts     = update.message.text.strip().split()

    if len(parts) != 2:
        await update.message.reply_text(
            "❌ Format: `SYMBOL QUANTITY`\n"
            "Examples: `BNB 0.1`  or  `BNBUSDT 0.1`",
            parse_mode="Markdown"
        )
        return

    raw_symbol, qty_str = parts[0], parts[1]
    try:
        qty = float(qty_str)
        if qty <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Invalid quantity. Must be a positive number.")
        return

    try:
        client = get_client()

        # Auto-resolve the symbol (BNB → BNBUSDT, etc.)
        symbol = normalize_symbol(raw_symbol, client)
        if symbol is None:
            await update.message.reply_text(
                f"❌ *Invalid symbol:* `{raw_symbol.upper()}`\n\n"
                "Tips:\n"
                "  • Use base asset only: `BNB`, `BTC`, `ETH`\n"
                "  • Or full pair: `BNBUSDT`, `BTCUSDT`\n"
                "  • Only USDT pairs are supported",
                parse_mode="Markdown"
            )
            return

        ticker = client.get_symbol_ticker(symbol=symbol)
        price  = float(ticker["price"])
        side   = "BUY" if direction == "buy" else "SELL"

        # Ask for confirmation
        USER_STATE[chat_id] = f"confirm_trade_{direction}"
        context.user_data["pending_trade"] = {
            "symbol": symbol, "qty": qty, "side": side, "price": price
        }

        cost = price * qty
        await update.message.reply_text(
            f"⚠️ *Confirm {side}?*\n\n"
            f"  Symbol: *{symbol}*\n"
            f"  Quantity: *{qty}*\n"
            f"  Last Price: *${price:,.4f}*\n"
            f"  Est. {'Cost' if side=='BUY' else 'Proceeds'}: *${cost:,.2f} USDT*\n\n"
            "Reply *YES* to confirm or *NO* to cancel.",
            parse_mode="Markdown",
        )
    except BinanceAPIException as e:
        USER_STATE.pop(chat_id, None)
        await update.message.reply_text(f"❌ Binance error: {e}")
    except Exception as e:
        USER_STATE.pop(chat_id, None)
        await update.message.reply_text(f"❌ Error: {e}")

async def confirm_trade(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    state   = USER_STATE.get(chat_id, "")
    if not state.startswith("confirm_trade_"):
        return

    answer  = update.message.text.strip().upper()
    trade   = context.user_data.get("pending_trade")

    if answer == "YES" and trade:
        try:
            client = get_client()
            order = client.create_order(
                symbol=trade["symbol"],
                side=trade["side"],
                type="MARKET",
                quantity=trade["qty"],
            )
            fill_price = float(order["fills"][0]["price"]) if order.get("fills") else trade["price"]
            await update.message.reply_text(
                f"✅ *{trade['side']} executed!*\n\n"
                f"  Symbol: *{trade['symbol']}*\n"
                f"  Qty: *{trade['qty']}*\n"
                f"  Fill Price: *${fill_price:,.4f}*\n"
                f"  Order ID: `{order['orderId']}`",
                parse_mode="Markdown",
                reply_markup=MAIN_KEYBOARD,
            )
        except BinanceAPIException as e:
            await update.message.reply_text(f"❌ Order failed: {e}", reply_markup=MAIN_KEYBOARD)
    else:
        await update.message.reply_text("🚫 Trade cancelled.", reply_markup=MAIN_KEYBOARD)

    USER_STATE.pop(chat_id, None)
    context.user_data.pop("pending_trade", None)

# ====================== PRICE ALERTS ================

ALERTS_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("➕ Set Alert",   callback_data="alert:set"),
        InlineKeyboardButton("📋 My Alerts",   callback_data="alert:list"),
    ],
    [
        InlineKeyboardButton("🗑️ Clear Alerts", callback_data="alert:clear"),
        InlineKeyboardButton("⬅️ Main Menu",    callback_data="menu:main"),
    ],
])

async def handle_alerts_menu(query) -> None:
    await query.message.reply_text(
        "🔔 *Price Alerts*\n\nGet notified when a coin hits your target.",
        parse_mode="Markdown",
        reply_markup=ALERTS_KEYBOARD,
    )

async def handle_alert_set(query, context) -> None:
    chat_id = query.message.chat_id
    USER_STATE[chat_id] = "await_alert"
    await query.message.reply_text(
        "✏️ Set an alert in this format:\n"
        "`SYMBOL ABOVE|BELOW PRICE`\n\n"
        "Examples:\n"
        "  `BTCUSDT ABOVE 90000`\n"
        "  `ETHUSDT BELOW 2000`\n\n"
        "Type /cancel to abort.",
        parse_mode="Markdown",
    )

async def handle_alert_list(query) -> None:
    chat_id = query.message.chat_id
    alerts  = ALERTS.get(chat_id, [])
    if not alerts:
        await query.message.reply_text("You have no active alerts.", reply_markup=ALERTS_KEYBOARD)
        return
    lines = ["🔔 *Your Active Alerts*\n"]
    for i, a in enumerate(alerts, 1):
        lines.append(f"  {i}. *{a['symbol']}* {a['direction'].upper()} ${a['price']:,}")
    await query.message.reply_text("\n".join(lines), parse_mode="Markdown", reply_markup=ALERTS_KEYBOARD)

async def handle_alert_clear(query) -> None:
    chat_id = query.message.chat_id
    ALERTS.pop(chat_id, None)
    await query.message.reply_text("🗑️ All alerts cleared.", reply_markup=ALERTS_KEYBOARD)

async def save_alert(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if USER_STATE.get(chat_id) != "await_alert":
        return
    parts = update.message.text.strip().split()
    if len(parts) != 3:
        await update.message.reply_text(
            "❌ Format: `SYMBOL ABOVE|BELOW PRICE`\n"
            "Example: `BTC ABOVE 90000`",
            parse_mode="Markdown"
        )
        return
    raw_symbol, direction, price_str = parts[0], parts[1].upper(), parts[2]
    if direction not in ("ABOVE", "BELOW"):
        await update.message.reply_text("❌ Direction must be ABOVE or BELOW.")
        return
    try:
        price = float(price_str)
    except ValueError:
        await update.message.reply_text("❌ Invalid price.")
        return

    # Auto-resolve symbol
    try:
        client = get_client()
        symbol = normalize_symbol(raw_symbol, client)
    except Exception:
        symbol = None

    if symbol is None:
        await update.message.reply_text(
            f"❌ *Invalid symbol:* `{raw_symbol.upper()}`\n"
            "Use base asset like `BTC`, `ETH`, `BNB` or full pair `BTCUSDT`.",
            parse_mode="Markdown"
        )
        return

    ALERTS.setdefault(chat_id, []).append({"symbol": symbol, "direction": direction.lower(), "price": price})
    USER_STATE.pop(chat_id, None)
    await update.message.reply_text(
        f"✅ Alert set: *{symbol}* {direction} *${price:,}*",
        parse_mode="Markdown",
        reply_markup=ALERTS_KEYBOARD,
    )

# ====================== CRYPTO EDUCATOR =============

EDUCATOR_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("₿ BTC",   callback_data="edu:BTCUSDT"),
        InlineKeyboardButton("Ξ ETH",   callback_data="edu:ETHUSDT"),
        InlineKeyboardButton("🔶 BNB",  callback_data="edu:BNBUSDT"),
    ],
    [
        InlineKeyboardButton("◎ SOL",   callback_data="edu:SOLUSDT"),
        InlineKeyboardButton("✕ XRP",   callback_data="edu:XRPUSDT"),
        InlineKeyboardButton("⬡ LINK",  callback_data="edu:LINKUSDT"),
    ],
    [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")],
])

COIN_INFO = {
    "BTCUSDT":  ("Bitcoin (BTC)", "The original cryptocurrency. Store of value, \"digital gold\". Fixed supply of 21M coins. Best for long-term holding."),
    "ETHUSDT":  ("Ethereum (ETH)", "Smart-contract platform powering DeFi & NFTs. Proof-of-Stake since 2022. Look for gas fee trends as a demand signal."),
    "BNBUSDT":  ("BNB", "Binance's native token. Used for tx fee discounts, Launchpad participation, and BNB Chain gas. Supply is deflationary via quarterly burns."),
    "SOLUSDT":  ("Solana (SOL)", "High-speed L1 with 65k TPS. Popular for memecoins & DeFi. Watch validator uptime history as a risk factor."),
    "XRPUSDT":  ("XRP", "Fast cross-border payment protocol. Long legal battle with SEC resolved. Watch central bank CBDC partnerships."),
    "LINKUSDT": ("Chainlink (LINK)", "Leading oracle network connecting smart contracts to real-world data. Essential infrastructure for DeFi protocols."),
}

async def handle_educator_menu(query) -> None:
    await query.message.reply_text(
        "🎓 *Crypto Educator*\n\nChoose a coin to learn about it + live stats:",
        parse_mode="Markdown",
        reply_markup=EDUCATOR_KEYBOARD,
    )

async def handle_educator_coin(query, symbol: str) -> None:
    name, info = COIN_INFO.get(symbol, ("Unknown", "No data."))
    try:
        client = get_client()
        ticker = client.get_ticker(symbol=symbol)
        price  = float(ticker["lastPrice"])
        change = float(ticker["priceChangePercent"])
        high   = float(ticker["highPrice"])
        low    = float(ticker["lowPrice"])
        vol    = float(ticker["quoteVolume"])

        # RSI from 4H candles
        klines = client.get_klines(symbol=symbol, interval=Client.KLINE_INTERVAL_4HOUR, limit=30)
        closes = [float(k[4]) for k in klines]
        rsi    = compute_rsi(closes)
        rsi_tag = "Oversold 🟢" if rsi < 35 else ("Overbought 🔴" if rsi > 70 else "Neutral ⚪")

        text = (
            f"🎓 *{name}*\n\n"
            f"📌 {info}\n\n"
            f"━━━━ Live Stats (4H) ━━━━\n"
            f"  💲 Price:  *${price:,.4f}*\n"
            f"  📅 24h:    *{change:+.2f}%*\n"
            f"  🔼 High:   ${high:,.4f}\n"
            f"  🔽 Low:    ${low:,.4f}\n"
            f"  📦 Volume: ${vol/1e6:.1f}M USDT\n"
            f"  📊 RSI(14): *{rsi}* — {rsi_tag}"
        )
    except Exception as e:
        text = f"🎓 *{name}*\n\n{info}\n\n❌ Could not fetch live data: {e}"

    await query.message.reply_text(text, parse_mode="Markdown", reply_markup=EDUCATOR_KEYBOARD)

# ====================== CRYPTO NEWS =================

NEWS_SOURCES = {
    "cointelegraph": ("CoinTelegraph",  "https://cointelegraph.com/rss"),
    "coindesk":      ("CoinDesk",        "https://feeds.feedburner.com/CoinDesk"),
    "binance":       ("Binance Blog",    "https://feeds.feedburner.com/BinanceBlog"),
}

NEWS_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("📡 CoinTelegraph", callback_data="news:cointelegraph"),
        InlineKeyboardButton("📰 CoinDesk",      callback_data="news:coindesk"),
    ],
    [
        InlineKeyboardButton("🟡 Binance Blog",  callback_data="news:binance"),
    ],
    [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")],
])

def fetch_rss_news(url: str, max_items: int = 7) -> list[dict]:
    """Fetch and parse an RSS feed, return list of {title, link, date}."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "OpenClawBot/1.0 (Telegram crypto assistant)"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
    root = ET.fromstring(raw)
    ns   = {"atom": "http://www.w3.org/2005/Atom"}
    items = root.findall(".//item")  # RSS 2.0
    if not items:                    # Atom feed fallback
        items = root.findall(".//atom:entry", ns)
    results = []
    for item in items[:max_items]:
        title = item.findtext("title") or item.findtext("atom:title", namespaces=ns) or "(no title)"
        link  = item.findtext("link")  or item.findtext("atom:link", namespaces=ns) or ""
        date  = item.findtext("pubDate") or item.findtext("atom:published", namespaces=ns) or ""
        # Clean up date — keep only first 16 chars (date + time)
        date = date[:16].strip() if date else ""
        results.append({"title": title.strip(), "link": link.strip(), "date": date})
    return results

async def handle_news_menu(query) -> None:
    await query.message.reply_text(
        "📰 *Crypto News*\n\nChoose a news source:",
        parse_mode="Markdown",
        reply_markup=NEWS_KEYBOARD,
    )

async def handle_news_source(query, source_key: str) -> None:
    source_name, url = NEWS_SOURCES.get(source_key, ("Unknown", ""))
    if not url:
        await query.message.reply_text("❌ Unknown news source.")
        return

    await query.message.reply_text(f"📡 Fetching latest *{source_name}* headlines...")
    try:
        loop    = asyncio.get_event_loop()
        articles = await loop.run_in_executor(None, fetch_rss_news, url)

        if not articles:
            await query.message.reply_text(
                f"⚠️ No articles found from {source_name}.",
                reply_markup=NEWS_KEYBOARD,
            )
            return

        lines = [f"📰 *{source_name}* — Top Headlines\n"]
        for i, art in enumerate(articles, 1):
            date_str = f" _{art['date']}_" if art["date"] else ""
            lines.append(f"{i}. [{art['title']}]({art['link']}){date_str}")

        await query.message.reply_text(
            "\n\n".join(lines),
            parse_mode="Markdown",
            disable_web_page_preview=True,
            reply_markup=NEWS_KEYBOARD,
        )
    except Exception as e:
        await query.message.reply_text(
            f"❌ Could not fetch news from *{source_name}*: `{e}`",
            parse_mode="Markdown",
            reply_markup=NEWS_KEYBOARD,
        )

# ====================== ABOUT =======================

async def handle_about(query) -> None:
    await query.message.reply_text(
        "🦅 *OpenClaw AI Assistant* — Binance Edition\n\n"
        "Built for the *Binance Crypto AI Contest 2026* 🏆\n\n"
        "This bot is an all-in-one AI-enhanced Binance companion:\n"
        "  📊 Market Overview — top movers & BTC vol-dominance\n"
        "  💼 Portfolio Tracker — live wallet with USDT valuation\n"
        "  🤖 AI Scout — RSI + MA trend signals across top pairs\n"
        "  📉 Smart Trade — market buy/sell directly from Telegram\n"
        "  🔔 Price Alerts — get notified at your target prices\n"
        "  🎓 Crypto Educator — learn fundamentals + live stats\n\n"
        "Powered by *Binance API* & *OpenClaw AI* 🚀",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Main Menu", callback_data="menu:main")]]),
    )

# ====================== ALERT CHECKER (background) ==

async def alert_checker(app) -> None:
    """Background job: check price alerts every 60 seconds."""
    while True:
        await asyncio.sleep(60)
        if not ALERTS:
            continue
        try:
            client = get_client()
            for chat_id, alerts in list(ALERTS.items()):
                remaining = []
                for alert in alerts:
                    try:
                        ticker = client.get_symbol_ticker(symbol=alert["symbol"])
                        price  = float(ticker["price"])
                        triggered = (
                            (alert["direction"] == "above" and price >= alert["price"]) or
                            (alert["direction"] == "below" and price <= alert["price"])
                        )
                        if triggered:
                            await app.bot.send_message(
                                chat_id=chat_id,
                                text=(
                                    f"🔔 *Alert Triggered!*\n\n"
                                    f"  *{alert['symbol']}* is now *${price:,.4f}*\n"
                                    f"  Your target: {alert['direction'].upper()} ${alert['price']:,}"
                                ),
                                parse_mode="Markdown",
                            )
                        else:
                            remaining.append(alert)
                    except Exception:
                        remaining.append(alert)
                ALERTS[chat_id] = remaining
                if not remaining:
                    ALERTS.pop(chat_id, None)
        except Exception as e:
            logger.warning(f"Alert checker error: {e}")

# ====================== CANCEL COMMAND ==============

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    USER_STATE.pop(chat_id, None)
    context.user_data.pop("pending_trade", None)
    context.user_data.pop("trade_direction", None)
    await update.message.reply_text("🚫 Cancelled.", reply_markup=MAIN_KEYBOARD)

# ====================== BUTTON ROUTER ===============

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data

    # ----- Main menu -----
    if data == "menu:main":
        USER_STATE.pop(query.message.chat_id, None)
        await query.message.reply_text(
            "🦅 *OpenClaw AI Assistant* — Main Menu",
            parse_mode="Markdown",
            reply_markup=MAIN_KEYBOARD,
        )
    elif data == "menu:market":
        await handle_market(query)
    elif data == "menu:portfolio":
        await handle_portfolio(query)
    elif data == "menu:scout":
        await handle_scout(query)
    elif data == "menu:trade":
        await handle_trade_menu(query)
    elif data == "menu:alerts":
        await handle_alerts_menu(query)
    elif data == "menu:educator":
        await handle_educator_menu(query)
    elif data == "menu:news":
        await handle_news_menu(query)
    elif data == "menu:about":
        await handle_about(query)

    # ----- Trade -----
    elif data == "trade:buy":
        await handle_trade_direction(query, context, "buy")
    elif data == "trade:sell":
        await handle_trade_direction(query, context, "sell")

    # ----- Alerts -----
    elif data == "alert:set":
        await handle_alert_set(query, context)
    elif data == "alert:list":
        await handle_alert_list(query)
    elif data == "alert:clear":
        await handle_alert_clear(query)

    # ----- News -----
    elif data.startswith("news:"):
        source_key = data.split(":", 1)[1]
        await handle_news_source(query, source_key)

    # ----- Educator -----
    elif data.startswith("edu:"):
        symbol = data.split(":", 1)[1]
        await handle_educator_coin(query, symbol)

    else:
        await query.message.reply_text(f"Unknown action: {data}")

# ====================== MESSAGE ROUTER ==============

async def message_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route free-text messages to the correct handler based on USER_STATE."""
    chat_id = update.effective_chat.id
    state   = USER_STATE.get(chat_id, "")

    if state.startswith("await_trade_"):
        await execute_trade(update, context)
    elif state.startswith("confirm_trade_"):
        await confirm_trade(update, context)
    elif state == "await_alert":
        await save_alert(update, context)
    else:
        await update.message.reply_text(
            "Use /start to open the main menu, or /cancel to reset.",
        )

# ====================== MAIN ========================

def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set.")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start",  start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_router))

    # Start background alert checker
    async def on_startup(application):
        asyncio.create_task(alert_checker(application))

    app.post_init = on_startup

    logger.info("🦅 OpenClaw AI Assistant is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
