"""Burst-sniper paper bot for the Dec 14 pump.fun 6h sprint.

Different bet from a patient breakout bot: the edge, if any, is in the first
minutes, while a fresh curve is being bought in a one-sided burst. Enter
very young coins on a strong recent buy burst, keep the stake smaller, and
flip out fast -- tight take-profit, tight stop, short time stop. Coins that
stall are sold on inactivity instead of being ridden down. One entry per
coin, deterministic, paper money only.
"""

import os
import sys
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot  # noqa: E402

STAKE = 50_000_000            # 0.05 SOL max per coin
MAX_ADDS = 1                  # one entry per coin (dev replay: pyramiding hurt)
MAX_TOTAL = 100_000_000       # 0.15 SOL max cost per coin
ADD_RATIO = 1.06
MIN_BUY = 11_000_000          # above the 0.01 SOL round-trip floor
MAX_AGE = 700                 # slots since creation (~5 min)
MIN_REAL = 1_050_000_000      # real SOL reserve: also makes the 1% cap >= 0.0105
MIN_TRADES = 6
BURST_WINDOW = 12             # recent trades inspected for one-sidedness
MIN_BURST_BUYS = 9            # of the last up-to-12 trades
MIN_BUY_SHARE = 0.75          # buy volume share since creation
MIN_MOMENTUM = 1.08           # price vs first price
TAKE_PROFIT = 1.24
STOP_LOSS = 0.88
TRAIL_ARM = 1.12
TRAIL_GIVEBACK = 0.90
MAX_HOLD = 700                # slots (~5 min): flip, do not hold
MAX_IDLE = 350
BUY_SLIP = 900
SELL_SLIP = 1200

coins = {}        # mint -> dict(born, first, peak, buy_vol, sell_vol, trades, last_trade, recent)
buy_count = {}
last_buy = {}
positions_seen = {}   # mint -> dict(since, peak_ratio)
entries = 0
start_slot = None


def spot(curve):
    if curve is None or curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def on_batch(state, batch):
    global entries, start_slot
    slot = batch["slot"]
    if start_slot is None:
        start_slot = slot
    active = []
    for e in batch["events"]:
        mint = e["mint"]
        curve = state.curves.get(mint)
        if e["event"] == "CreateEvent":
            p = spot(curve)
            coins[mint] = dict(born=slot, first=p, peak=p, buy_vol=0, sell_vol=0,
                               trades=0, last_trade=slot, recent=deque(maxlen=BURST_WINDOW))
        elif e["event"] == "TradeEvent":
            c = coins.get(mint)
            if c is None:
                p = spot(curve)
                c = coins[mint] = dict(born=slot, first=p, peak=p, buy_vol=0, sell_vol=0,
                                       trades=0, last_trade=slot,
                                       recent=deque(maxlen=BURST_WINDOW))
            vol = int(e["quote_amount"])
            c["buy_vol" if e["is_buy"] else "sell_vol"] += vol
            c["trades"] += 1
            c["last_trade"] = slot
            c["recent"].append(1 if e["is_buy"] else 0)
            p = spot(curve)
            c["peak"] = max(c["peak"], p)
            active.append(mint)

    in_flight = {p.order["mint"] for p in state.pending.values()}
    orders = []

    # exits: fast ladder, sells before buys
    for mint, pos in list(state.positions.items()):
        h = positions_seen.setdefault(mint, dict(since=slot, peak_ratio=1.0))
        curve = state.curves.get(mint)
        if mint in in_flight or curve is None or curve.complete:
            continue
        ratio = pos.token_amount * spot(curve) / pos.cost_lamports if pos.cost_lamports else 0.0
        h["peak_ratio"] = max(h["peak_ratio"], ratio)
        idle = slot - coins.get(mint, {}).get("last_trade", slot)
        if (ratio >= TAKE_PROFIT or ratio <= STOP_LOSS
                or (h["peak_ratio"] >= TRAIL_ARM and ratio <= h["peak_ratio"] * TRAIL_GIVEBACK)
                or slot - h["since"] >= MAX_HOLD or idle >= MAX_IDLE):
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": pos.token_amount,
                           "max_slippage_bps": SELL_SLIP})
            in_flight.add(mint)
    for mint in list(positions_seen):
        if mint not in state.positions and mint not in in_flight:
            del positions_seen[mint]

    # entries: young + bursting. If the 20-coin guardrail looks out of reach
    # late in the window, widen the age window and soften the burst bar.
    elapsed = slot - start_slot
    desperate = (elapsed > 30000 and entries < 16) or (elapsed > 15000 and entries < 8)
    max_age = MAX_AGE * (4 if desperate else 1)
    min_burst = MIN_BURST_BUYS - (3 if desperate else 0)
    room = state.hello["caps"]["max_open_positions"] - state.committed_position_count()
    free = state.free_cash_lamports()
    tx = state.tx_fee_lamports()
    ranked = []
    for mint in dict.fromkeys(active):
        n = buy_count.get(mint, 0)
        if n >= MAX_ADDS or mint in in_flight:
            continue
        if n:
            pos = state.positions.get(mint)
            curve0 = state.curves.get(mint)
            if (pos is None or curve0 is None or pos.cost_lamports >= MAX_TOTAL
                    or slot - last_buy.get(mint, 0) < 30
                    or pos.token_amount * spot(curve0) / pos.cost_lamports < ADD_RATIO):
                continue
        c = coins[mint]
        curve = state.curves.get(mint)
        if curve is None or curve.complete or not c["first"]:
            continue
        if slot - c["born"] > max_age or c["trades"] < MIN_TRADES:
            continue
        if curve.real_quote_reserves < MIN_REAL:
            continue
        if sum(c["recent"]) < min(min_burst, len(c["recent"])):
            continue
        total = c["buy_vol"] + c["sell_vol"]
        if not total or c["buy_vol"] / total < (0.60 if desperate else MIN_BUY_SHARE):
            continue
        momentum = spot(curve) / c["first"]
        if momentum < MIN_MOMENTUM:
            continue
        ranked.append((sum(c["recent"]), momentum, mint))
    ranked.sort(key=lambda t: (-t[0], -t[1], t[2]))
    for _, _, mint in ranked:
        if len(orders) >= state.hello["caps"]["max_orders_per_batch"]:
            break
        is_new = mint not in state.positions
        if is_new and room <= 0:
            continue
        spent = state.positions[mint].cost_lamports if not is_new else 0
        amount = min(state.max_buy_lamports(mint), STAKE, MAX_TOTAL - spent)
        if amount < MIN_BUY or free < amount + tx:
            continue
        orders.append({"side": "buy", "mint": mint, "quote_lamports": amount,
                       "max_slippage_bps": BUY_SLIP})
        if buy_count.get(mint, 0) == 0:
            entries += 1
        buy_count[mint] = buy_count.get(mint, 0) + 1
        last_buy[mint] = slot
        if is_new:
            room -= 1
        free -= amount + tx
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
