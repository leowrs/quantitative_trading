# Research Log

## 2026-06-09 Baseline And First Candidate

Objective: find a Binance perpetual strategy inspired by the screenshot method: price movement,
volatility, OI expansion, and strict risk control. The primary metric is return; win rate is only a
secondary diagnostic.

### Data And Tools

- Venue: Binance USD-M Futures public market data.
- Interval: 15m.
- OI source: `/futures/data/openInterestHist`, available for roughly the latest 30 days only.
- Backtest assumption: long-only, signal on closed bar, entry at next bar open, fee 0.04% per side,
  slippage 0.05%, max notional 5,000 USDT, max loss 200 USDT.

### Multi-Symbol 30d Scan

Command shape:

```powershell
lana-research optimize --symbol <PAIR> --interval 15m --days 30 `
  --grid-json examples\lana_param_grid_small.json --top 1 --min-bars 1000
```

Results:

| Pair | Train Return | Train Trades | Test Return | Test Trades | Test Drawdown | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| BTC/USDT:USDT | 0.0867% | 1 | 0.6871% | 1 | 0.0000% | Too few trades |
| ETH/USDT:USDT | 0.0000% | 0 | 1.4337% | 1 | 0.0000% | No train trades |
| SOL/USDT:USDT | -0.4440% | 10 | 1.0914% | 4 | -0.8599% | Train loss |
| BNB/USDT:USDT | 1.8199% | 10 | -1.2917% | 5 | -2.1503% | Test loss |
| XRP/USDT:USDT | 0.0330% | 9 | 1.7956% | 4 | -0.2525% | Best initial candidate |

### XRP 30d Stable-Filtered Search

Command:

```powershell
lana-research optimize --symbol XRP/USDT:USDT --interval 15m --days 30 `
  --grid-json examples\lana_param_grid_xrp_wide.json --max-combinations 2000 `
  --min-train-return-pct 0.01 --min-train-trades 3 --min-test-trades 3 `
  --top 10 --min-bars 1000
```

Best return-first candidate:

```text
momentum_window=4
oi_window=4
min_price_change_pct=2.0
max_price_change_pct=6.0
min_oi_change_pct=1.2
take_profit_pct=0.04
max_hold_bars=64
```

Performance:

| Segment | Return | Trades | Win Rate | Profit Factor | Max Drawdown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train | 0.1748% | 4 | 50.0000% | 1.0726 | -1.5468% |
| Test | 1.6919% | 3 | 66.6667% | 3.3838 | -0.7098% |

More balanced lower-return candidate:

```text
momentum_window=4
oi_window=4
min_price_change_pct=0.5
max_price_change_pct=6.0
min_oi_change_pct=1.2
take_profit_pct=0.09
max_hold_bars=32
```

Performance:

| Segment | Return | Trades | Win Rate | Profit Factor | Max Drawdown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train | 0.6687% | 9 | 44.4444% | 1.4000 | -1.1853% |
| Test | 0.7193% | 5 | 60.0000% | 1.8642 | -0.6526% |

### Status

Current evidence shows promising XRP/USDT:USDT candidates, but it does not yet prove a stable
profitable strategy. The sample is only 30 days because Binance's public OI history endpoint rejects
older start times, and the trade count remains small. Next required step: add walk-forward validation
across rolling windows inside the available 30-day OI window and prefer candidates that are positive
across multiple folds, not just one train/test split.
