# Pump.fun 6H paper sprint bot (Dec 14) — burst sniper

Deterministic paper-trading bot on make.fun's `pumpfun-replay` template (10 SOL paper capital, no real funds). Snipes very young coins during a one-sided buy burst and flips out fast: take-profit +24%, stop-loss -12%, trailing stop, ~5-minute time stop, inactivity exit. One entry per coin, stake capped at 0.05 SOL. `vendor/makefun_bot.py` is the official kit SDK shim, vendored unchanged.

## Run

```sh
python3 -P -s main.py  # speaks agent-fun/replay/v2 on stdin/stdout
```

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/HU123456-pro/pump-dec14-paper-bot/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/HU123456-pro/pump-dec14-paper-bot/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
