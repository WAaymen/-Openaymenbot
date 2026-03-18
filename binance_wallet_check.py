import os
import time
from decimal import Decimal
from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv

# Load variables from .env in the same folder
load_dotenv()

# Read keys from environment variables
api_key = os.getenv("BINANCE_API_KEY")
api_secret = os.getenv("BINANCE_API_SECRET")

if not api_key or not api_secret:
    print("Missing BINANCE_API_KEY or BINANCE_API_SECRET in environment variables.")
    raise SystemExit(1)

# Create Binance client
client = Client(api_key, api_secret)

# Sync local offset with Binance server time
server_time = client.get_server_time()["serverTime"]
local_time = int(time.time() * 1000)
time_offset = server_time - local_time
print(f"Time offset vs Binance (ms): {time_offset}")

def binance_timestamp():
    """Binance-compatible timestamp with server offset."""
    return int(time.time() * 1000) + time_offset

# --- BTCUSDT price section ---
try:
    btc_ticker = client.get_ticker(symbol="BTCUSDT")
    btc_last_price = Decimal(btc_ticker["lastPrice"])
    btc_change_pct = Decimal(btc_ticker["priceChangePercent"])
    print(f"BTC/USDT price: {btc_last_price} (24h change: {btc_change_pct}%)")
except BinanceAPIException as e:
    print("Failed to fetch BTCUSDT ticker:", e)

# --- Spot account balances section ---
try:
    account = client.get_account(
        recvWindow=60000,
        timestamp=binance_timestamp()
    )
except BinanceAPIException as e:
    print("Binance API error:", e)
    raise SystemExit(1)

balances = account.get("balances", [])

total_nonzero = []

for b in balances:
    asset = b["asset"]
    free = Decimal(b["free"])
    locked = Decimal(b["locked"])
    total = free + locked
    if total > 0:
        total_nonzero.append((asset, total))

if not total_nonzero:
    print("No non-zero balances found.")
    raise SystemExit(0)

print("Your Binance wallet (non-zero balances):")

approx_total_usdt = Decimal("0")

for asset, total in total_nonzero:
    # Print raw asset balance
    print(f"- {asset}: {total}")

    # Try to estimate value in USDT when possible
    if asset == "USDT":
        approx_total_usdt += total
    else:
        # Try direct {ASSET}USDT symbol first
        symbol = f"{asset}USDT"
        try:
            ticker = client.get_symbol_ticker(symbol=symbol)
            price = Decimal(ticker["price"])
            approx_total_usdt += total * price
        except Exception:
            # If there's no direct USDT pair or call fails, skip valuation for this asset
            pass

print("\nApproximate total spot wallet value in USDT (only assets with direct USDT pairs counted):")
print(f"~ {approx_total_usdt} USDT")
