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

## 2026-06-09 Walk-Forward Check

Walk-forward settings:

```text
window_bars=480
step_bars=240
folds=11
```

### Return-First Candidate

Params: `examples/xrp_candidate_return_first.json`.

Result:

| Metric | Value |
| --- | ---: |
| Total Return | 2.3764% |
| Positive Folds | 4 / 11 |
| Median Fold Return | 0.0000% |
| Worst Fold Return | -0.7052% |
| Max Drawdown | -1.5340% |
| Trades | 12 |

### Balanced Candidate

Params: `examples/xrp_candidate_balanced.json`.

Result:

| Metric | Value |
| --- | ---: |
| Total Return | 2.0423% |
| Positive Folds | 3 / 11 |
| Median Fold Return | -0.3659% |
| Worst Fold Return | -0.8763% |
| Max Drawdown | -0.8763% |
| Trades | 23 |

### Trend-Filtered Candidate

Params: `examples/xrp_candidate_trend_filtered.json`.

Result:

| Metric | Value |
| --- | ---: |
| Total Return | 5.1884% |
| Positive Folds | 4 / 11 |
| Median Fold Return | 0.0000% |
| Worst Fold Return | -0.2523% |
| Max Drawdown | -1.5340% |
| Trades | 8 |

Interpretation: trend filtering improved total return and worst-fold loss, but the strategy is still
not proven stable because fewer than half of the rolling windows are positive and several windows
produce no trades. Next iteration should improve trade distribution and positive-fold ratio while
keeping return as the primary ranking metric.

## 2026-06-09 Portfolio Validation

### XRP Long/Short Portfolio

Params:

- `examples/xrp_candidate_trend_filtered.json`
- `examples/xrp_candidate_short_trend.json`

Result:

| Metric | Value |
| --- | ---: |
| Total Return | 5.6776% |
| Positive Folds | 5 / 11 |
| Median Fold Return | 0.0000% |
| Worst Fold Return | -0.3769% |
| Trades | 9 |

Interpretation: adding the short-side candidate slightly improved return and positive-fold count,
but the result remains too sparse.

### XRP/SOL/ETH Multi-Symbol Portfolio

Command:

```powershell
lana-research validate-multi-symbol `
  --symbols XRP/USDT:USDT SOL/USDT:USDT ETH/USDT:USDT `
  --interval 15m --days 30 `
  --params-json examples\xrp_candidate_trend_filtered.json examples\xrp_candidate_short_trend.json `
  --window-bars 480 --step-bars 240
```

Result:

| Metric | Value |
| --- | ---: |
| Total Return | 12.1454% |
| Positive Folds | 6 / 11 |
| Median Fold Return | 0.0484% |
| Worst Fold Return | -1.3597% |
| Trades | 27 |

Interpretation: the multi-symbol portfolio is the strongest result so far. It improves total return,
trade distribution, and positive-fold count, while preserving return as the primary metric. It is not
yet enough to mark the strategy as stable because only 54.5% of folds are positive and one fold loses
more than 1%. Next step: add portfolio-level symbol/risk filters to reduce weak-symbol contributions
such as early SOL losses while keeping the profitable XRP/ETH windows.

### Symbol Subset Check

Same long/short parameter files, 30d walk-forward.

| Symbols | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| XRP | 5.6776% | 5 / 11 | 0.0000% | -0.3769% | 9 |
| XRP + ETH | 8.1494% | 6 / 11 | 0.1868% | -0.9245% | 16 |
| XRP + SOL | 9.6737% | 6 / 11 | 0.3696% | -0.8121% | 20 |
| ETH + SOL | 6.4678% | 3 / 11 | 0.0000% | -1.2731% | 18 |
| XRP + SOL + ETH | 12.1454% | 6 / 11 | 0.0484% | -1.3597% | 27 |

Interpretation: XRP + SOL is currently the better stability baseline, while XRP + SOL + ETH has the
highest return. Because the objective prioritizes return, the three-symbol portfolio remains the
leader, but XRP + SOL is the cleaner candidate for the next risk-filter iteration.

### Symbol-Level Filter Check

Fixed validation window:

```text
start=2026-05-09T19:30:00Z
end=2026-06-08T19:30:00Z
interval=15m
window_bars=480
step_bars=240
```

Same long/short parameter files, with `validate-multi-symbol` symbol filters.

| Filter | Symbols Kept | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| none | XRP + SOL + ETH | 11.5198% | 6 / 11 | 0.0484% | -1.4306% | 27 |
| return >= 0%, positive fold ratio >= 0.40 | XRP | 5.0926% | 5 / 11 | 0.0000% | -0.4071% | 9 |
| return >= 4%, positive fold ratio >= 0.25 | XRP + SOL | 9.0947% | 6 / 11 | 0.3189% | -0.8363% | 20 |

Interpretation: symbol-level filtering is useful as a risk/stability lens but does not beat the
unfiltered three-symbol portfolio on the primary objective, total return. The `return >= 4%` /
`positive fold ratio >= 0.25` filter removes ETH and improves median and worst-fold returns, making
XRP + SOL the cleaner stability candidate. The unfiltered XRP + SOL + ETH portfolio remains the
return leader and should stay in the candidate set until symbol-specific parameters are tested.

### SOL Symbol-Specific Parameters

Fixed validation window:

```text
start=2026-05-09T19:30:00Z
end=2026-06-08T19:30:00Z
interval=15m
window_bars=480
step_bars=240
```

XRP and ETH used the default XRP-derived long/short parameter files. SOL used:

- `examples/sol_candidate_long_trend.json`
- `examples/sol_candidate_short_trend.json`

| Portfolio | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH, shared XRP params | 11.5198% | 6 / 11 | 0.0484% | -1.4306% | 27 |
| XRP + SOL + ETH, SOL-specific params | 29.4704% | 7 / 11 | 0.3554% | -1.0382% | 45 |

Subset ranking with SOL-specific params:

| Symbols | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH | 29.4704% | 7 / 11 | 0.3554% | -1.0382% | 45 |
| XRP + SOL | 27.0453% | 7 / 11 | 0.4204% | -1.0382% | 38 |
| SOL + ETH | 24.3778% | 5 / 11 | 0.0000% | -1.2731% | 36 |
| SOL | 21.9526% | 7 / 11 | 0.0442% | -1.0382% | 29 |

Interpretation: symbol-specific SOL parameters are the strongest improvement so far by the primary
metric, total return, and they also improve positive-fold count, median fold return, and worst fold
versus the shared-parameter three-symbol baseline. ETH-specific parameters raised total return in a
separate experiment but worsened positive-fold ratio, median fold return, and worst fold, so ETH
remains on the shared parameters for the current candidate. This is still only a 30-day, 11-fold
walk-forward result and is not enough to claim stable profitability.

### Multi-Period Validation

Fixed validation periods:

```text
period_1=2026-05-09T19:30:00Z..2026-05-19T19:30:00Z
period_2=2026-05-19T19:30:00Z..2026-05-29T19:30:00Z
period_3=2026-05-29T19:30:00Z..2026-06-08T19:30:00Z
interval=15m
window_bars=480
step_bars=240
```

Command:

```powershell
lana-research validate-multi-period `
  --symbols XRP/USDT:USDT SOL/USDT:USDT ETH/USDT:USDT `
  --interval 15m `
  --period "2026-05-09T19:30:00Z:2026-05-19T19:30:00Z" `
  --period "2026-05-19T19:30:00Z:2026-05-29T19:30:00Z" `
  --period "2026-05-29T19:30:00Z:2026-06-08T19:30:00Z" `
  --params-json examples\xrp_candidate_trend_filtered.json examples\xrp_candidate_short_trend.json `
  --symbol-params-json SOL/USDT:USDT=examples\sol_candidate_long_trend.json,examples\sol_candidate_short_trend.json `
  --window-bars 480 --step-bars 240 `
  --max-subset-size 3
```

Overall result:

| Metric | Value |
| --- | ---: |
| Total Return | 28.8551% |
| Positive Periods | 2 / 3 |
| Positive Folds | 5 / 9 |
| Median Period Return | 3.0437% |
| Worst Period Return | -2.4921% |
| Trades | 39 |

Period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-19 | 3.0437% | 2 / 3 | 0.3554% | 0.0000% | 7 |
| 2026-05-19..2026-05-29 | -2.4921% | 0 / 3 | -0.9638% | -1.0382% | 11 |
| 2026-05-29..2026-06-08 | 28.3035% | 3 / 3 | 9.7701% | 5.1137% | 21 |

Cross-period subset ranking:

| Symbols | Total Return | Positive Periods | Positive Folds | Median Period | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH | 28.8551% | 2 / 3 | 5 / 9 | 3.0437% | -1.0382% | 39 |
| XRP + SOL | 25.9669% | 2 / 3 | 5 / 9 | 3.0437% | -0.7357% | 33 |
| SOL + ETH | 24.4126% | 2 / 3 | 4 / 9 | 1.0822% | -1.0382% | 31 |
| SOL | 21.5243% | 2 / 3 | 5 / 9 | 1.0822% | -0.7357% | 25 |
| XRP + ETH | 7.3309% | 2 / 3 | 5 / 9 | 1.9615% | -1.0014% | 14 |
| XRP | 4.4426% | 2 / 3 | 4 / 9 | 1.9615% | -0.4071% | 8 |
| ETH | 2.8883% | 1 / 3 | 2 / 9 | 0.0000% | -0.5943% | 6 |

Interpretation: the three-symbol portfolio remains the return leader across fixed periods, but the
result is not stable enough to treat as a production strategy. One 10-day period is negative and none
of its three folds are positive. `XRP + SOL` sacrifices 2.8883 percentage points of return while
improving the worst fold, so it remains the cleaner robustness candidate. Next step: search for
period-robust SOL/XRP risk filters or regime gates that reduce the 2026-05-19..2026-05-29 loss
without merely overfitting the final high-return period.

### Loss-Period Diagnostics

Focused window:

```text
period=2026-05-19T19:30:00Z..2026-05-29T19:30:00Z
```

Symbol contribution:

| Symbol | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| XRP | -0.4071% | 0 / 3 | 0.0000% | -0.4071% | 1 |
| SOL | -0.8856% | 1 / 3 | -0.1903% | -0.7357% | 7 |
| ETH | -1.1993% | 0 / 3 | -0.3025% | -0.5943% | 3 |
| XRP + SOL + ETH | -2.4921% | 0 / 3 | -0.9610% | -1.0382% | 11 |

Trade-level note: all 11 trades in this window exited by `time_exit`; none hit stop loss or take
profit. This points to weak post-signal continuation rather than catastrophic downside risk.

Quick parameter sensitivity, evaluated across the same three fixed periods:

| Variant | Total Return | Positive Periods | Positive Folds | Worst Period | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| baseline | 28.8551% | 2 / 3 | 5 / 9 | -2.4921% | current candidate |
| long take-profit 5% | 30.2549% | 2 / 3 | 5 / 9 | -2.4921% | improves return, does not fix weak period |
| long max-hold 48 bars | 26.6379% | 2 / 3 | 5 / 9 | -1.4435% | improves worst period, sacrifices return |
| long max-hold 16 bars | 24.3016% | 2 / 3 | 6 / 9 | -1.5050% | improves positive folds, sacrifices return |

Interpretation: no simple hold/TP/OI/volume threshold variant tested so far produced positive returns
in all three periods. The next implementable optimization should therefore be a more explicit regime
or continuation-quality gate, then validated against the same fixed-period harness before promoting
new params. Do not replace the current candidate with the quick variants yet.

### ETH Breakout Continuation Candidate

New candidate:

- `examples/eth_candidate_long_breakout.json`
- ETH short remains on `examples/xrp_candidate_short_trend.json`
- XRP remains on the shared XRP long/short files
- SOL remains on the SOL-specific long/short files

The ETH long candidate adds:

```json
{
  "breakout_window": 4,
  "min_breakout_pct": 0.5
}
```

Validation command:

```powershell
lana-research validate-multi-period `
  --symbols XRP/USDT:USDT SOL/USDT:USDT ETH/USDT:USDT `
  --interval 15m `
  --period "2026-05-09T19:30:00Z:2026-05-19T19:30:00Z" `
  --period "2026-05-19T19:30:00Z:2026-05-29T19:30:00Z" `
  --period "2026-05-29T19:30:00Z:2026-06-08T19:30:00Z" `
  --params-json examples\xrp_candidate_trend_filtered.json examples\xrp_candidate_short_trend.json `
  --symbol-params-json SOL/USDT:USDT=examples\sol_candidate_long_trend.json,examples\sol_candidate_short_trend.json `
  --symbol-params-json ETH/USDT:USDT=examples\eth_candidate_long_breakout.json,examples\xrp_candidate_short_trend.json `
  --window-bars 480 --step-bars 240 `
  --max-subset-size 3
```

Comparison:

| Candidate | Total Return | Positive Periods | Positive Folds | Worst Period | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| SOL-specific baseline | 28.8551% | 2 / 3 | 5 / 9 | -2.4921% | 39 |
| ETH long breakout | 29.8404% | 2 / 3 | 5 / 9 | -1.2928% | 35 |

Period breakdown for ETH long breakout:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-19 | 3.0437% | 2 / 3 | 0.3554% | 0.0000% | 7 |
| 2026-05-19..2026-05-29 | -1.2928% | 0 / 3 | -0.3671% | -0.7357% | 8 |
| 2026-05-29..2026-06-08 | 28.0895% | 3 / 3 | 9.7701% | 5.1137% | 20 |

Subset ranking:

| Symbols | Total Return | Positive Periods | Positive Folds | Median Period | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH | 29.8404% | 2 / 3 | 5 / 9 | 3.0437% | -0.7357% | 35 |
| XRP + SOL | 25.9669% | 2 / 3 | 5 / 9 | 3.0437% | -0.7357% | 33 |
| SOL + ETH | 25.3979% | 2 / 3 | 5 / 9 | 1.0822% | -0.7357% | 27 |
| SOL | 21.5243% | 2 / 3 | 5 / 9 | 1.0822% | -0.7357% | 25 |

Interpretation: ETH long breakout is the current return leader and also improves the worst period and
trade count versus the SOL-specific baseline. It still does not satisfy the stability goal because
the middle period remains negative with 0 / 3 positive folds. Keep it as the current best candidate,
but continue iterating on regime or continuation filters before calling the strategy stable.

### Stable Breakout Portfolio Candidate

New stability candidate:

- XRP long: `examples/xrp_candidate_long_breakout.json`
- XRP short: `examples/xrp_candidate_short_trend.json`
- SOL long: `examples/sol_candidate_long_hold48.json`
- SOL short: `examples/sol_candidate_short_trend.json`
- ETH long: `examples/eth_candidate_long_breakout.json`
- ETH short: `examples/xrp_candidate_short_trend.json`

Validation command:

```powershell
lana-research validate-multi-period `
  --symbols XRP/USDT:USDT SOL/USDT:USDT ETH/USDT:USDT `
  --interval 15m `
  --period "2026-05-09T19:30:00Z:2026-05-19T19:30:00Z" `
  --period "2026-05-19T19:30:00Z:2026-05-29T19:30:00Z" `
  --period "2026-05-29T19:30:00Z:2026-06-08T19:30:00Z" `
  --params-json examples\xrp_candidate_trend_filtered.json examples\xrp_candidate_short_trend.json `
  --symbol-params-json XRP/USDT:USDT=examples\xrp_candidate_long_breakout.json,examples\xrp_candidate_short_trend.json `
  --symbol-params-json SOL/USDT:USDT=examples\sol_candidate_long_hold48.json,examples\sol_candidate_short_trend.json `
  --symbol-params-json ETH/USDT:USDT=examples\eth_candidate_long_breakout.json,examples\xrp_candidate_short_trend.json `
  --window-bars 480 --step-bars 240 `
  --max-subset-size 3
```

Comparison:

| Candidate | Total Return | Positive Periods | Positive Folds | Worst Period | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ETH long breakout return leader | 29.8404% | 2 / 3 | 5 / 9 | -1.2928% | -0.7357% | 35 |
| Stable breakout portfolio | 28.5293% | 3 / 3 | 7 / 9 | 0.0018% | -0.1938% | 32 |

Period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-19 | 2.3178% | 2 / 3 | 0.2688% | 0.0000% | 7 |
| 2026-05-19..2026-05-29 | 0.0018% | 2 / 3 | 0.0404% | -0.1938% | 7 |
| 2026-05-29..2026-06-08 | 26.2096% | 3 / 3 | 9.7701% | 5.1137% | 18 |

Subset ranking:

| Symbols | Total Return | Positive Periods | Positive Folds | Median Period | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH | 28.5293% | 3 / 3 | 7 / 9 | 2.3178% | -0.1938% | 32 |
| XRP + SOL | 24.6557% | 3 / 3 | 7 / 9 | 2.3178% | -0.1938% | 30 |
| SOL + ETH | 24.3228% | 3 / 3 | 6 / 9 | 0.5310% | -0.1938% | 26 |
| SOL | 20.4492% | 3 / 3 | 6 / 9 | 0.5310% | -0.1938% | 24 |

Interpretation: this is the strongest stability evidence so far: all three fixed periods are
positive, positive folds improve to 7 / 9, worst fold improves sharply, and total return remains close
to the return leader. The middle period is only barely positive, so the result still needs more
out-of-sample evidence as new Binance OI history becomes available before calling the strategy
stable.

### Five-Day Stress Validation

The stable breakout portfolio was revalidated across six fixed 5-day periods to check whether the
10-day positive-period result survives a narrower stress window.

Command:

```powershell
lana-research validate-multi-period `
  --symbols XRP/USDT:USDT SOL/USDT:USDT ETH/USDT:USDT `
  --interval 15m `
  --period "2026-05-09T19:30:00Z:2026-05-14T19:30:00Z" `
  --period "2026-05-14T19:30:00Z:2026-05-19T19:30:00Z" `
  --period "2026-05-19T19:30:00Z:2026-05-24T19:30:00Z" `
  --period "2026-05-24T19:30:00Z:2026-05-29T19:30:00Z" `
  --period "2026-05-29T19:30:00Z:2026-06-03T19:30:00Z" `
  --period "2026-06-03T19:30:00Z:2026-06-08T19:30:00Z" `
  --params-json examples\xrp_candidate_trend_filtered.json examples\xrp_candidate_short_trend.json `
  --symbol-params-json XRP/USDT:USDT=examples\xrp_candidate_long_breakout.json,examples\xrp_candidate_short_trend.json `
  --symbol-params-json SOL/USDT:USDT=examples\sol_candidate_long_hold48.json,examples\sol_candidate_short_trend.json `
  --symbol-params-json ETH/USDT:USDT=examples\eth_candidate_long_breakout.json,examples\xrp_candidate_short_trend.json `
  --window-bars 480 --step-bars 240 `
  --max-subset-size 3
```

Overall result:

| Metric | Value |
| --- | ---: |
| Total Return | 18.6868% |
| Positive Periods | 5 / 6 |
| Zero-Trade Periods | 1 |
| Nonzero Periods | 5 |
| Positive Nonzero Period Ratio | 100.0000% |
| Positive Folds | 5 / 6 |
| Median Period Return | 1.1021% |
| Worst Period Return | 0.0000% |
| Trades | 20 |

Period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-14 | 2.0491% | 1 / 1 | 2.0491% | 2.0491% | 4 |
| 2026-05-14..2026-05-19 | 0.0000% | 0 / 1 | 0.0000% | 0.0000% | 0 |
| 2026-05-19..2026-05-24 | 0.1552% | 1 / 1 | 0.1552% | 0.1552% | 2 |
| 2026-05-24..2026-05-29 | 0.0404% | 1 / 1 | 0.0404% | 0.0404% | 2 |
| 2026-05-29..2026-06-03 | 5.1090% | 1 / 1 | 5.1090% | 5.1090% | 5 |
| 2026-06-03..2026-06-08 | 11.3332% | 1 / 1 | 11.3332% | 11.3332% | 7 |

Subset ranking:

| Symbols | Total Return | Positive Periods | Positive Folds | Median Period | Worst Period | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH | 18.6868% | 5 / 6 | 5 / 6 | 1.1021% | 0.0000% | 20 |
| XRP + SOL | 16.7500% | 5 / 6 | 5 / 6 | 1.1021% | 0.0000% | 19 |
| SOL + ETH | 14.8499% | 5 / 6 | 5 / 6 | 0.3935% | 0.0000% | 16 |
| SOL | 12.9131% | 5 / 6 | 5 / 6 | 0.3935% | 0.0000% | 15 |
| XRP + ETH | 5.7737% | 3 / 6 | 3 / 6 | 0.2432% | 0.0000% | 5 |
| XRP | 3.8369% | 3 / 6 | 3 / 6 | 0.2432% | 0.0000% | 4 |
| ETH | 1.9368% | 1 / 6 | 1 / 6 | 0.0000% | 0.0000% | 1 |

Interpretation: the 5-day stress check supports the stable breakout portfolio more than the earlier
single split: all 5 periods with trades were positive and total return remains strong. However, one
full 5-day period produced no trades, so the `0.0000%` worst period is inactivity rather than a
profitable window. This is stronger evidence, not final stable-profit proof; the conclusion is still
limited by the roughly 30-day Binance public OI history window.

### ADA/LINK Short Expansion Candidate

Expanded-pool validation with shared parameters found that LINK could add return but reduced
stability, while ADA was weak under shared parameters. A grouped directional grid was then used to
search symbol-specific short candidates without mixing long-side trend filters into short-side
searches.

New candidates:

- ADA short: `examples/ada_candidate_short_trend.json`
- LINK short: `examples/link_candidate_short_trend.json`

Optimization evidence:

| Symbol | Candidate | Train Return | Train Trades | Test Return | Test Trades | Test Drawdown |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ADA | short trend | 0.5112% | 5 | 7.9924% | 5 | -1.4297% |
| LINK | short trend | 3.0772% | 3 | 3.8736% | 2 | 0.0000% |

5-day stress validation with XRP + SOL + ETH + ADA + LINK:

| Metric | Value |
| --- | ---: |
| Total Return | 26.8803% |
| Positive Periods | 5 / 6 |
| Zero-Trade Periods | 0 |
| Positive Nonzero Period Ratio | 83.3333% |
| Positive Folds | 5 / 6 |
| Worst Period Return | -0.3433% |
| Trades | 33 |

5-day period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-14 | 2.0491% | 1 / 1 | 2.0491% | 2.0491% | 4 |
| 2026-05-14..2026-05-19 | -0.3433% | 0 / 1 | -0.3433% | -0.3433% | 1 |
| 2026-05-19..2026-05-24 | 0.1771% | 1 / 1 | 0.1771% | 0.1771% | 3 |
| 2026-05-24..2026-05-29 | 3.7836% | 1 / 1 | 3.7836% | 3.7836% | 6 |
| 2026-05-29..2026-06-03 | 5.7897% | 1 / 1 | 5.7897% | 5.7897% | 7 |
| 2026-06-03..2026-06-08 | 15.4240% | 1 / 1 | 15.4240% | 15.4240% | 12 |

10-day fixed-period validation with XRP + SOL + ETH + ADA + LINK:

| Metric | Value |
| --- | ---: |
| Total Return | 50.2607% |
| Positive Periods | 3 / 3 |
| Zero-Trade Periods | 0 |
| Positive Nonzero Period Ratio | 100.0000% |
| Positive Folds | 7 / 9 |
| Worst Period Return | 3.1284% |
| Worst Fold Return | -0.3433% |
| Trades | 52 |

10-day period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-19 | 3.1284% | 2 / 3 | 1.4227% | -0.3433% | 9 |
| 2026-05-19..2026-05-29 | 3.7694% | 2 / 3 | 0.1771% | -0.1913% | 13 |
| 2026-05-29..2026-06-08 | 43.3628% | 3 / 3 | 15.4240% | 5.7897% | 30 |

Top subset comparison:

| Candidate | Window | Total Return | Positive Periods | Zero-Trade Periods | Positive Folds | Worst Period | Trades |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stable breakout XRP + SOL + ETH | 5d | 18.6868% | 5 / 6 | 1 | 5 / 6 | 0.0000% | 20 |
| Expanded XRP + SOL + ETH + ADA + LINK | 5d | 26.8803% | 5 / 6 | 0 | 5 / 6 | -0.3433% | 33 |
| Stable breakout XRP + SOL + ETH | 10d | 28.5293% | 3 / 3 | 0 | 7 / 9 | 0.0018% | 32 |
| Expanded XRP + SOL + ETH + ADA + LINK | 10d | 50.2607% | 3 / 3 | 0 | 7 / 9 | 3.1284% | 52 |

Interpretation: ADA/LINK short expansion materially improves return and removes the 5-day no-trade
window, and the 10-day fixed-period validation is the strongest evidence so far. The 5-day stress
validation still has one losing period, so this is not final stable-profit proof. Keep this expanded
portfolio as the current return leader and next test target; the next iteration should try to reduce
the 2026-05-14..2026-05-19 loss without sacrificing the large later-period contribution.

### ADA Short OI-Threshold Variant

The 5-day losing period in the expanded portfolio came from one ADA short trade during
`2026-05-14..2026-05-19`; XRP, SOL, ETH, and LINK had no trades in that window. Several ADA short
variants were tested against the same 5-day and 10-day validation harness.

| ADA Variant | 5d Return | 5d Positive Periods | 5d Zero-Trade Periods | 5d Worst Period | 10d Return | 10d Worst Period | 10d Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline OI >= 0.8 | 26.8803% | 5 / 6 | 0 | -0.3433% | 50.2607% | 3.1284% | 52 |
| OI >= 1.2 | 27.8369% | 5 / 6 | 0 | -0.3433% | 54.0514% | 2.1246% | 51 |
| price change >= 1.2 | 25.9759% | 5 / 6 | 1 | 0.0000% | 49.3563% | 3.4717% | 48 |
| breakout >= 0.5% | 25.4164% | 5 / 6 | 1 | 0.0000% | 46.8218% | 1.9495% | 48 |

Decision: promote the ADA `min_oi_change_pct=1.2` variant because the objective prioritizes total
return, and it improves both 5-day and 10-day total return while keeping zero-trade periods at zero.
It does not eliminate the small 5-day losing period, so the stability caveat remains. The `price
change >= 1.2` variant is a useful robustness fallback because it removes the losing 5-day period,
but it sacrifices return and reintroduces one 5-day zero-trade period.

### Expanded Portfolio Subset Tradeoff

After the ADA OI-threshold promotion, the highest-return full portfolio remains:

```text
XRP + SOL + ETH + ADA + LINK
```

If the ranking is constrained to 5-day subsets with no negative period, the best subset is:

```text
XRP + SOL + ETH + LINK
```

Comparison:

| Candidate | 5d Return | 5d Positive Periods | 5d Zero-Trade Periods | 5d Worst Period | 10d Return | 10d Positive Periods | 10d Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| XRP + SOL + ETH + ADA + LINK | 27.8369% | 5 / 6 | 0 | -0.3433% | 54.0514% | 3 / 3 | 51 |
| XRP + SOL + ETH + LINK | 22.5469% | 5 / 6 | 1 | 0.0000% | 37.4193% | 3 / 3 | 39 |

Decision: keep the full expanded portfolio as the return leader. The ADA-free subset is useful as a
stability fallback, but it sacrifices too much 10-day return and reintroduces a 5-day zero-trade
window. The next improvement should target the single ADA losing trade more precisely rather than
dropping ADA wholesale.

### BCH/DOT Expansion And SUI Rejection

The grouped directional grid was extended to SUI, BCH, LTC, and DOT. LTC produced no candidate under
the train/test stability filters. SUI had strong train/test optimization output but introduced a
larger 5-day loss when added to the full portfolio. BCH and DOT improved the portfolio and survived
subset validation.

Optimization evidence:

| Symbol | Candidate | Train Return | Train Trades | Test Return | Test Trades | Test Drawdown |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| SUI | short trend | 1.2666% | 7 | 9.7193% | 4 | 0.0000% |
| BCH | short trend | 0.7505% | 3 | 5.9895% | 3 | 0.0000% |
| DOT | short trend | 0.3717% | 6 | 4.5226% | 5 | -1.5366% |
| LTC | none | n/a | n/a | n/a | n/a | n/a |

8-symbol validation (`XRP + SOL + ETH + ADA + LINK + SUI + BCH + DOT`) improved raw return but
worsened the 5-day losing period:

| Window | Total Return | Positive Periods | Zero-Trade Periods | Worst Period | Positive Folds | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5d | 49.4105% | 5 / 6 | 0 | -1.1658% | 5 / 6 | 59 |
| 10d | 91.3157% | 3 / 3 | 0 | 3.5865% | 7 / 9 | 91 |

The best stability subset excludes SUI:

```text
XRP + SOL + ETH + ADA + LINK + BCH + DOT
```

7-symbol validation:

| Window | Total Return | Positive Periods | Zero-Trade Periods | Worst Period | Positive Folds | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5d | 41.2222% | 6 / 6 | 0 | 1.0289% | 6 / 6 | 48 |
| 10d | 74.2088% | 3 / 3 | 0 | 2.2152% | 8 / 9 | 73 |

5-day period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-14 | 2.0491% | 1 / 1 | 2.0491% | 2.0491% | 4 |
| 2026-05-14..2026-05-19 | 1.0289% | 1 / 1 | 1.0289% | 1.0289% | 4 |
| 2026-05-19..2026-05-24 | 2.1139% | 1 / 1 | 2.1139% | 2.1139% | 4 |
| 2026-05-24..2026-05-29 | 1.7029% | 1 / 1 | 1.7029% | 1.7029% | 9 |
| 2026-05-29..2026-06-03 | 8.8758% | 1 / 1 | 8.8758% | 8.8758% | 10 |
| 2026-06-03..2026-06-08 | 25.4516% | 1 / 1 | 25.4516% | 25.4516% | 17 |

10-day period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-19 | 4.5006% | 3 / 3 | 1.4227% | 1.0289% | 12 |
| 2026-05-19..2026-05-29 | 2.2152% | 2 / 3 | 1.7029% | -1.6017% | 18 |
| 2026-05-29..2026-06-08 | 67.4931% | 3 / 3 | 25.4516% | 8.8758% | 43 |

Decision: promote BCH and DOT short candidates and reject SUI from the current stable portfolio.
This is the strongest stability evidence so far: the 7-symbol subset is positive in every fixed
5-day and 10-day period tested, has no zero-trade periods, and materially improves total return over
the prior 5-symbol leader. It still needs future out-of-sample validation as Binance public OI
history advances before being called a stable production strategy.

### Three-Day Stress Validation

The 7-symbol stability leader was retested across ten fixed 3-day periods. This uses shorter
`window_bars=288` and `step_bars=144` windows, so it is a stricter stress check than the 5-day and
10-day validation above.

Overall result:

| Metric | Value |
| --- | ---: |
| Total Return | 28.2021% |
| Positive Periods | 8 / 10 |
| Negative Periods | 2 |
| Zero-Trade Periods | 0 |
| Positive Nonzero Period Ratio | 80.0000% |
| Positive Folds | 8 / 10 |
| Worst Period Return | -1.5549% |
| Trades | 42 |

3-day period breakdown:

| Period | Total Return | Positive Folds | Median Fold | Worst Fold | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-05-09..2026-05-12 | 0.3537% | 1 / 1 | 0.3537% | 0.3537% | 1 |
| 2026-05-12..2026-05-15 | 0.9970% | 1 / 1 | 0.9970% | 0.9970% | 4 |
| 2026-05-15..2026-05-18 | 0.8663% | 1 / 1 | 0.8663% | 0.8663% | 3 |
| 2026-05-18..2026-05-21 | 0.5096% | 1 / 1 | 0.5096% | 0.5096% | 3 |
| 2026-05-21..2026-05-24 | 1.8745% | 1 / 1 | 1.8745% | 1.8745% | 3 |
| 2026-05-24..2026-05-27 | -0.3724% | 0 / 1 | -0.3724% | -0.3724% | 4 |
| 2026-05-27..2026-05-30 | -1.5549% | 0 / 1 | -1.5549% | -1.5549% | 5 |
| 2026-05-30..2026-06-02 | 5.9952% | 1 / 1 | 5.9952% | 5.9952% | 6 |
| 2026-06-02..2026-06-05 | 16.0121% | 1 / 1 | 16.0121% | 16.0121% | 9 |
| 2026-06-05..2026-06-08 | 3.5210% | 1 / 1 | 3.5210% | 3.5210% | 4 |

Loss-window diagnostics:

| Period | Main Contributors | Notes |
| --- | --- | --- |
| 2026-05-24..2026-05-27 | DOT -0.3993%, LINK -0.0135%, SOL +0.0404% | DOT short dominates the small loss |
| 2026-05-27..2026-05-30 | BCH -0.6208%, XRP -0.5523%, ADA -0.4701%, SOL -0.2048%, DOT +0.2932% | Multi-symbol adverse window; DOT offsets part of the loss |

Interpretation: the 7-symbol candidate remains the strongest 5-day/10-day portfolio, but the stricter
3-day stress check shows it is not yet a fully stable-profit strategy. The next optimization should
target the `2026-05-24..2026-05-30` risk pocket without deleting the later high-return contribution.

### DOT/BCH Three-Day Variant Check

Single-parameter DOT and BCH variants were tested against the same 3-day stress harness to see
whether the `2026-05-24..2026-05-30` loss pocket could be reduced without broad portfolio removal.

| Variant | 3d Return | Positive Periods | Negative Periods | Worst Period | Trades | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | keep |
| DOT breakout >= 0.5% | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | no change |
| DOT price change >= 1.0 | 26.3118% | 8 / 10 | 2 | -1.5549% | 42 | lower return |
| DOT OI >= 1.2 | 24.3750% | 8 / 10 | 2 | -1.5549% | 41 | lower return |
| BCH price change >= 1.0 | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | no change |
| BCH OI >= 1.2 | 25.2644% | 7 / 10 | 3 | -2.0714% | 41 | worse |
| BCH max hold 32 | 29.3939% | 8 / 10 | 2 | -1.8270% | 42 | more return, worse loss |

Decision: do not promote any DOT/BCH single-parameter variant. The 3-day loss pocket appears to be a
broader adverse-regime issue rather than a simple threshold miss. Future work should test explicit
portfolio/regime gates instead of tightening individual symbol thresholds in isolation.

### Risk-Adjusted Subset Ranking

`validate-multi-period` now reports a second subset list, `risk_adjusted_subset_rankings`, alongside
the existing return-first `subset_rankings`. The return-first ranking is unchanged. The new
`stability_adjusted_return_pct` score is:

`total_return_pct * positive_period_ratio + min(worst_return_pct, 0)`

This keeps return important while penalizing portfolios with more negative fixed periods and deeper
worst-period losses. The goal is to make stability tradeoffs visible during research, not to replace
the primary return ranking.

3-day stress check, top return-first versus risk-adjusted subsets:

| Rank Type | Symbols | Return | Stability-Adjusted Return | Positive Periods | Negative Periods | Worst Period | Trades |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| return #1 | XRP SOL ETH ADA LINK BCH DOT | 28.2021% | 21.0068% | 8 / 10 | 2 | -1.5549% | 42 |
| return #2 | XRP SOL ADA LINK BCH DOT | 27.4962% | 20.4421% | 8 / 10 | 2 | -1.5549% | 41 |
| return #3 | XRP SOL ETH ADA BCH DOT | 26.5640% | 19.6963% | 8 / 10 | 2 | -1.5549% | 39 |
| risk-adjusted #1 | XRP SOL ETH ADA LINK BCH DOT | 28.2021% | 21.0068% | 8 / 10 | 2 | -1.5549% | 42 |
| risk-adjusted #2 | XRP SOL ADA LINK BCH DOT | 27.4962% | 20.4421% | 8 / 10 | 2 | -1.5549% | 41 |
| risk-adjusted #3 | SOL ETH ADA LINK BCH DOT | 25.9651% | 19.7696% | 8 / 10 | 2 | -1.0026% | 37 |

Interpretation: the full 7-symbol portfolio remains first under both rankings, so this change does
not justify replacing the current leader. It does reveal a useful tradeoff candidate:
`SOL+ETH+ADA+LINK+BCH+DOT` gives up about 2.2369 percentage points of total 3-day stress return
versus the full portfolio, but its worst fixed period is shallower by about 0.5523 percentage points.
This is a better diagnostic lens for the next regime-gate test than another isolated symbol
threshold tweak.

### Recent-Volatility Ceiling Gate

A reusable signal-quality gate was added as `max_recent_volatility_pct`. It caps the same rolling
high-low volatility series used by `min_volatility_pct`, so strategies can avoid entries after
overheated short-term candles while keeping the default behavior unchanged when the field is absent.

The gate was scanned on the same 7-symbol, ten-period 3-day stress harness. Variants were applied to
all shorts or to every strategy with limits from `1.2%` to `5.0%`.

| Variant | Scope | 3d Return | Positive Periods | Negative Periods | Worst Period | Trades | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | none | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | keep |
| max recent volatility 1.2% | shorts | 23.7982% | 8 / 10 | 2 | -1.5549% | 39 | reject, lower return |
| max recent volatility 1.5% to 5.0% | shorts/all | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | no change |

Decision: keep the `max_recent_volatility_pct` capability for future grid searches, but do not add it
to the current promoted parameter files. It does not repair the `2026-05-24..2026-05-30` risk pocket,
and the only active limit tested sacrifices primary return without improving negative-period count or
worst-period loss.

### Trend-Distance Gate

Trade diagnostics on the 3-day stress run showed losing trades were often closer to the 96-bar trend
moving average than winners. Losing trades had median directional MA distance of about `1.5634%`,
while winning trades had median distance of about `2.5775%`.

A reusable `min_trend_distance_pct` gate was added to trend-filtered strategies. For longs, the close
must be at least that far above the trend MA; for shorts, at least that far below it. The default is
`0.0`, so existing parameter files keep their previous behavior.

Short-side scan results:

| Window Set | Variant | Total Return | Positive Periods | Negative Periods | Worst Period | Trades | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 3d | baseline | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | keep |
| 3d | short min trend distance 2.0% | 22.0767% | 8 / 10 | 1 | -0.7572% | 31 | stress fallback only |
| 5d | baseline | 41.2222% | 6 / 6 | 0 | 1.0289% | 48 | keep |
| 5d | short min trend distance 2.0% | 27.5143% | 5 / 6 | 1 | -0.5858% | 34 | reject for primary |
| 10d | baseline | 74.2088% | 3 / 3 | 0 | 2.2152% | 73 | keep |
| 10d | short min trend distance 2.0% | 51.7040% | 3 / 3 | 0 | 2.4002% | 52 | lower return |

Decision: keep `min_trend_distance_pct` as a research/grid parameter, but do not add it to the
promoted 7-symbol strategy. It reduces the strict 3-day worst loss and negative-period count, but it
violates the primary objective on wider 5-day and 10-day windows by giving up too much return and
introducing a 5-day negative period.

### Long Early-Loss Exit

Most adverse-window losses still came from trades that drifted into `time_exit` rather than hitting
the hard stop. A reusable `early_exit_loss_pct` parameter was added to exit a position on close when
unrealized loss reaches a smaller threshold than the hard stop. The hard stop and take-profit checks
remain first.

The useful scan result was long-only `early_exit_loss_pct=0.02`; applying the same rule to shorts or
all strategies reduced return sharply.

| Window Set | Variant | Total Return | Positive Periods | Negative Periods | Worst Period | Trades | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 3d | baseline | 28.2021% | 8 / 10 | 2 | -1.5549% | 42 | replaced |
| 3d | long early loss 2.0% | 28.6936% | 8 / 10 | 2 | -1.5549% | 42 | promote |
| 5d | baseline | 41.2222% | 6 / 6 | 0 | 1.0289% | 48 | baseline |
| 5d | long early loss 2.0% | 41.2222% | 6 / 6 | 0 | 1.0289% | 48 | no regression |
| 10d | baseline | 74.2088% | 3 / 3 | 0 | 2.2152% | 73 | replaced |
| 10d | long early loss 2.0% | 74.7004% | 3 / 3 | 0 | 2.2152% | 73 | promote |

Decision: promote `early_exit_loss_pct=0.02` for the long-side XRP, SOL, and ETH candidate files.
This is a return-first improvement across the strict 3-day and wider 10-day checks, with no 5-day
regression. It still does not solve the two negative 3-day periods, so the strategy is improved but
not yet proven stable-profitable.

### SOL/ADA/BCH Short Exit Tuning

The remaining 3-day loss pockets were dominated by short-side time exits in DOT/LINK and BCH/ADA,
plus smaller XRP/SOL long losses. A small scan changed only short-side exit parameters around the
current candidates. The best cross-window result was not a global short change, but applying
`take_profit_pct=0.04` and `max_hold_bars=64` to SOL, ADA, and BCH shorts.

Promoted changes:

| Symbol | Previous TP | Previous Hold | New TP | New Hold |
| --- | ---: | ---: | ---: | ---: |
| SOL short | 0.06 | 64 | 0.04 | 64 |
| ADA short | 0.09 | 64 | 0.04 | 64 |
| BCH short | 0.06 | 48 | 0.04 | 64 |

Validation after promoting the files:

| Window Set | Prior Return | New Return | Positive Periods | Negative Periods | Worst Period | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3d | 28.6936% | 31.1274% | 8 / 10 | 2 | -1.3143% | 46 |
| 5d | 41.2222% | 44.6451% | 6 / 6 | 0 | 1.7029% | 51 |
| 10d | 74.7004% | 74.7503% | 3 / 3 | 0 | 2.2152% | 79 |

Decision: promote the SOL/ADA/BCH short exit tuning. It improves the primary return metric across
3-day, 5-day, and 10-day validation, improves the strict 3-day worst period versus the long early-loss
baseline, and keeps 5-day/10-day fixed periods all positive. The 3-day harness still has two negative
periods, so this is a stronger candidate, not final proof of stable profitability.

### XRP Long Early-Loss Tightening

A narrow scan tested symbol-specific long `early_exit_loss_pct` values for XRP and SOL while keeping
ETH long at `0.02`. SOL thresholds from `0.02` to `0.03` did not change the validation summary. XRP
`early_exit_loss_pct=0.01` improved the primary return metric on the 3-day and 10-day windows while
leaving the 5-day window unchanged.

| Window Set | Previous Return | New Return | Positive Periods | Negative Periods | Worst Period | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3d | 31.1274% | 31.1857% | 8 / 10 | 2 | -1.6592% | 46 |
| 5d | 44.6451% | 44.6451% | 6 / 6 | 0 | 1.7029% | 51 |
| 10d | 74.7503% | 75.1535% | 3 / 3 | 0 | 2.2152% | 79 |

Decision: promote XRP long `early_exit_loss_pct=0.01`. This is a small return-first improvement and
does not harm the 5-day/10-day fixed-period stability, but it makes the strict 3-day worst period
deeper. Because return is the primary objective, the tradeoff is acceptable for the current research
candidate, but the 3-day negative periods still need further work before calling the strategy stable.

### AAVE/AVAX/UNI Expansion

The next expansion scan reused existing templates instead of building new symbol-specific logic from
scratch. AAVE used the current ADA short template; AVAX and UNI used the current SOL short template.
Single-symbol additions were first checked on the same 3-day, 5-day, and 10-day fixed windows, then
the best candidates were tested together as a 10-symbol portfolio.

Promoted additions:

| Symbol | Template |
| --- | --- |
| AAVE short | ADA short trend template |
| AVAX short | SOL short trend template |
| UNI short | SOL short trend template |

Validation after adding AAVE, AVAX, and UNI:

| Window Set | Previous Return | New Return | Positive Periods | Negative Periods | Worst Period | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3d | 31.1857% | 52.9085% | 9 / 10 | 1 | -1.6592% | 66 |
| 5d | 44.6451% | 67.0929% | 6 / 6 | 0 | 1.2299% | 81 |
| 10d | 75.1535% | 119.7651% | 3 / 3 | 0 | 6.6735% | 133 |

Decision: promote AAVE, AVAX, and UNI short candidates. This is the largest return-first improvement
so far and also reduces the strict 3-day negative-period count from two to one. It still leaves one
negative 3-day period, so the system is much stronger but not yet fully proven stable-profitable.

### TIA Replacement And AVAX Early-Loss Exit

The remaining 3-day adverse period was `2026-05-27..2026-05-30`. In the 11-symbol diagnostic run,
TIA short contributed `+0.9737%` in that window, but XRP still contributed `-0.8973%`, leaving the
full `XRP + SOL + ETH + ADA + LINK + BCH + DOT + AAVE + AVAX + UNI + TIA` portfolio at one negative
3-day period. Replacing XRP with TIA fixed the 3-day stress set, but exposed a shallow 5-day loss in
`2026-05-09..2026-05-14` from AVAX short. A narrow AVAX-only scan showed
`early_exit_loss_pct=0.005` repaired that 5-day window while keeping AVAX in the portfolio.

Promoted changes:

| Symbol | Change |
| --- | --- |
| XRP | Removed from the promoted portfolio |
| TIA | Added short candidate using the ADA short trend template |
| AVAX | Added short `early_exit_loss_pct=0.005` |

Validation after promoting TIA and the AVAX early-loss exit:

| Window Set | Previous Return | New Return | Positive Periods | Negative Periods | Worst Period | Trades |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3d | 52.9085% | 53.6678% | 10 / 10 | 0 | 0.0214% | 71 |
| 5d | 67.0929% | 60.0567% | 6 / 6 | 0 | 0.2731% | 91 |
| 10d | 119.7651% | 112.1032% | 3 / 3 | 0 | 8.8038% | 147 |

Decision: promote the stability-first 10-symbol portfolio
`SOL + ETH + ADA + LINK + BCH + DOT + AAVE + AVAX + UNI + TIA`. It gives up some 5-day and 10-day
raw return versus the prior 10-symbol leader, but it improves the strict 3-day stress harness from
`9 / 10` positive periods to `10 / 10` while keeping all fixed 5-day and 10-day periods positive.
This is the strongest stable research candidate so far, still requiring broader out-of-sample and
live-paper validation before any capital is put at risk.

## 2026-07-15 Fresh OOS Audit And Directional Efficiency Factor

The promoted 10-symbol parameters were frozen and fetched over the newly available Binance OI
window requested from `2026-06-16T08:00:00Z` through `2026-07-15T08:00:00Z`. The merged data began
at `2026-06-16T08:15:00Z`. Nine complete non-overlapping `288 / 288` three-day folds were evaluated,
ending at `2026-07-13T08:00:00Z`; the remaining 192 bars were deliberately not summarized as an
incomplete fold. The audit first corrected two causal execution errors: short entries now receive
adverse downward slippage, and missing OI at the start of a frame is no longer filled from a future
observation.

### Frozen Baseline

| Metric | Value |
| --- | ---: |
| Sum of fold returns | 6.2665% |
| Positive folds | 4 / 9 |
| Median fold return | -1.0539% |
| Worst fold return | -1.8663% |
| Trades | 54 |

The strongest ex-post subset was `ADA + BCH + DOT + AAVE + AVAX + UNI` at 14.1723%, but it was
selected after observing this window and is therefore not promoted. SOL, ETH, LINK, and TIA were
negative contributors. The old claim that the 10-symbol portfolio was the strongest stable
candidate did not survive the fresh window.

These percentages remain research aggregates, not shared-account portfolio returns: each symbol
and strategy still receives its own initial equity, and the harness does not enforce portfolio-level
cash, margin, concurrency, or gross-exposure limits.

### Directional Efficiency Gate

A side-aware path-efficiency factor was added as optional `min_directional_efficiency`:

```text
directional_efficiency = directional net close change / sum(abs(close changes))
```

The calculation uses only closed bars in `momentum_window`, is bounded to `[0, 1]` for qualifying
signals, and is disabled by default. A preselected global threshold of `0.40` was tested once on the
same fresh window.

| Metric | Baseline | Efficiency >= 0.40 |
| --- | ---: | ---: |
| Sum of fold returns | 6.2665% | 0.4518% |
| Positive folds | 4 / 9 | 3 / 9 |
| Median fold return | -1.0539% | -1.5544% |
| Worst fold return | -1.8663% | -2.3402% |

Decision: reject the global `0.40` gate and keep the factor optional. It improved SOL's aggregate
contribution from -3.0430% to -1.0888%, but filtered profitable UNI and AVAX trades and worsened the
portfolio-level research summary. Do not tune a new threshold on this window. The next factor cycle
should prioritize point-in-time taker-buy imbalance combined with OI expansion, then reserve a new
unseen window for confirmation.

### Directional Taker-Flow Gate

Binance kline parsing now retains point-in-time `trade_count` and `taker_buy_quote_volume`. The
optional side-aware factor is:

```text
taker_imbalance = (2 * rolling_taker_buy_quote - rolling_quote_volume)
                  / rolling_quote_volume
directional_taker_imbalance = taker_imbalance for long, -taker_imbalance for short
```

A preselected global variant used `taker_flow_window=4` and
`min_directional_taker_imbalance=0.05`.

| Metric | Baseline | Global taker flow |
| --- | ---: | ---: |
| Sum of fold returns | 6.2665% | -7.0178% |
| Positive folds | 4 / 9 | 2 / 9 |
| Median fold return | -1.0539% | -1.5066% |
| Worst fold return | -1.8663% | -3.7012% |
| Trades | 54 | 37 |

Decision: reject the global gate. A DOT-only diagnostic was the sole clean improvement: DOT return
rose from 0.0650% to 1.3154%, its worst fold improved from -1.2504% to -0.8233%, and trades fell from
6 to 5. Holding all other symbols fixed would raise the aggregate research return to 7.5169%, keep
4 / 9 positive folds, improve the median fold from -1.0539% to -0.1540%, and leave the worst fold at
-1.8663%. Because this symbol-specific choice was made after observing the window, it is saved only
as `examples/dot_candidate_short_taker_flow.json` for a future unseen-window test and is not
promoted into the current portfolio.
