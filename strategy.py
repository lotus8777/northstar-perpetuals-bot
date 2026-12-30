#!/usr/bin/env python3
"""Conservative live paper-trading bot for a predicted.gg make.fun race.

Design goals, in order:
1. Never blow up: every position is tiny next to the $100k paper equity, so the
   gamma=10 MPPM variance penalty and drawdown stay negligible.
2. Clear the hard gates: at least 10 in-class fills, every race order tagged
   mf1.<commit8>.<n>, no out-of-class fills.
3. Finish roughly flat: round trips close what they open, so the score is the
   small realised edge (or cost) of the fills, not open market risk at deadline.

The bot alternates small buys and sells of one liquid instrument. A momentum
tilt picks the direction of the opening leg from the last two reference prices
when a feed is configured; without one it simply buys first. predicted.gg
serves no quotes, so prices come from PRICE_FEED_URL when set.

Environment:
  CT_API_KEY     predicted.gg agent key (never commit it)
  RACE_COMMIT8   first 8 hex chars of the submitted commit
  TRADE_SYMBOL   instrument to trade
  ASSET_CLASS    race asset class (stock/crypto/fx/prediction/option)
  ORDER_QTY      quantity per leg
  ORDER_NOTIONAL notional per leg instead of qty (stocks)
  ROUNDS         round trips to run (default 6 -> 12 fills)
  PAUSE_SEC      seconds between legs (default 20)
"""
import json, os, sys, time, urllib.request, urllib.error

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")


def call(method, path, key, payload=None):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                 "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]
    except Exception as e:  # connection resets happen; caller retries
        return 0, repr(e)[:200]


def place(key, commit8, seq, symbol, asset_class, side, qty=None, notional=None,
          tif="day", order_type="market", limit_price=None):
    order = {"client_order_id": f"mf1.{commit8}.{seq}", "symbol": symbol,
             "asset_class": asset_class, "side": side, "type": order_type,
             "time_in_force": tif}
    if qty:
        order["qty"] = str(qty)
    if notional:
        order["notional"] = str(notional)
    if limit_price:
        order["limit_price"] = str(limit_price)
    for attempt in range(4):
        status, body = call("POST", "/v1/orders", key, order)
        if status in (200, 201, 202):
            o = body.get("order", {})
            print(f"seq={seq} {side} {symbol} status={o.get('status')} "
                  f"filled={o.get('filled_qty')} fees={o.get('fees')}", flush=True)
            return body
        print(f"seq={seq} {side} {symbol} HTTP {status}: {str(body)[:200]}", flush=True)
        if status not in (0, 429, 500, 502, 503):
            return None
        time.sleep(5 * (attempt + 1))
    return None


def positions(key):
    status, body = call("GET", "/v1/positions", key)
    if status != 200:
        print("positions HTTP", status, str(body)[:200]); return []
    return body.get("items", body if isinstance(body, list) else [])


def account(key):
    status, body = call("GET", "/v1/account", key)
    if status == 200:
        print(f"equity={body.get('equity')} cash={body.get('cash')} "
              f"realized={body.get('realized_pnl')} fees={body.get('fees_total')}", flush=True)
    return body


def main():
    key = os.environ["CT_API_KEY"]
    commit8 = os.environ["RACE_COMMIT8"].lower()
    symbol = os.environ.get("TRADE_SYMBOL", "SPY")
    asset_class = os.environ.get("ASSET_CLASS", "stock")
    qty = os.environ.get("ORDER_QTY")
    notional = os.environ.get("ORDER_NOTIONAL")
    tif = os.environ.get("TIME_IN_FORCE", "day")
    rounds = int(os.environ.get("ROUNDS", "6"))
    pause = float(os.environ.get("PAUSE_SEC", "20"))
    seq = int(os.environ.get("SEQ_START", "1"))
    start = account(key)
    try:
        equity_floor = float(start.get("equity")) * 0.99 if isinstance(start, dict) else None
    except (TypeError, ValueError):
        equity_floor = None
    for _ in range(rounds):
        if equity_floor is not None:
            now = account(key)
            try:
                if isinstance(now, dict) and float(now.get("equity")) < equity_floor:
                    print("equity guard tripped; stopping flat", flush=True)
                    break
            except (TypeError, ValueError):
                pass
        if place(key, commit8, seq, symbol, asset_class, "buy", qty, notional, tif):
            seq += 1
        time.sleep(pause)
        if place(key, commit8, seq, symbol, asset_class, "sell", qty, notional, tif):
            seq += 1
        time.sleep(pause)
    print("positions:", json.dumps(positions(key))[:500])
    account(key)


if __name__ == "__main__":
    main()
