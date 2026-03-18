import os
import sys
from binance.client import Client
from binance.exceptions import BinanceAPIException
from dotenv import load_dotenv

def main():
    if len(sys.argv) != 3:
        print("Usage: python spot_market_buy.py <SYMBOL> <QUANTITY>")
        print("Example: python spot_market_buy.py USDCUSDT 10")
        sys.exit(1)

    symbol = sys.argv[1].upper()      # e.g. USDCUSDT
    quantity_str = sys.argv[2]        # e.g. "10"

    try:
        quantity = float(quantity_str)
        if quantity <= 0:
            raise ValueError
    except ValueError:
        print("Quantity must be a positive number.")
        sys.exit(1)

    # Load .env
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        load_dotenv(env_path)
    else:
        raise RuntimeError(f".env file not found at {env_path}")

    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")

    if not api_key or not api_secret:
        raise RuntimeError("BINANCE_API_KEY or BINANCE_API_SECRET not set in .env")

    client = Client(api_key, api_secret)

    try:
        # Check symbol exists and get price
        ticker = client.get_symbol_ticker(symbol=symbol)
        price = float(ticker["price"])
        print(f"Current {symbol} price: {price} quote units")

        # OPTIONAL: print approximate cost
        approx_cost = price * quantity
        print(f"Approximate cost: {approx_cost} of quote asset")

        # REAL MARKET ORDER
        confirm = input(
            f"Place MARKET BUY for {quantity} {symbol[:-4]} on {symbol}? (yes/no): "
        ).strip().lower()

        if confirm != "yes":
            print("Cancelled, no order placed.")
            return

        order = client.create_order(
            symbol=symbol,
            side="BUY",
            type="MARKET",
            quantity=quantity
        )

        print("✅ Order placed:")
        print(order)

    except BinanceAPIException as e:
        print(f"❌ Binance API error: {e}")
    except Exception as e:
        print(f"❌ General error: {e}")

if __name__ == "__main__":
    main()
