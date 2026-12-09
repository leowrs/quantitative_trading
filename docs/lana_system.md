# Lana-Style Quant System

This module implements the system described in the screenshot as a conservative MVP.

## What It Does

1. Screens symbols through three layers:
   - social heat: mentions and rank;
   - price action: current gain and volatility;
   - capital flow: open interest growth and open-interest size.
2. Rejects names where OI is growing but price has already moved too far.
3. Builds a long-side risk plan with a configurable max loss, defaulting to 200 USDT.
4. Generates a Freqtrade pair whitelist and dry-run, pairlist-only config patch.
5. Builds a bounded AI review prompt for Claude or another model.

## What It Does Not Do

- It does not place orders.
- It does not manage exchange credentials.
- It does not automatically enforce the `RiskPlan` inside Freqtrade.
- It does not scrape Binance Square for hotness data.
- It does not claim backtest profitability.

## Public Frameworks Used

- Freqtrade owns backtesting, dry-run, strategy callbacks, stoploss, trailing stop, and execution.
- CCXT is the optional exchange abstraction layer.
- Binance USD-M Futures public endpoints provide open-interest history and current OI.

## Data Contract

The MVP expects CSV rows with:

```text
symbol,social_mentions,social_rank,price_change_pct,volatility_pct,
open_interest_change_pct,open_interest_usdt,volume_usdt,last_price
```

`volume_usdt` is optional. All other columns are required.

## Typical Flow

```powershell
lana screen examples\lana_market_snapshot.csv --max-loss-usdt 200
```

Then:

1. Review the returned signal theses and risk plans.
2. Merge the pairlist portion of `freqtrade_config_patch` into a complete Freqtrade config.
3. Put screened pairs into a Freqtrade `StaticPairList`.
4. Add tested indicator rules and stake/stop callbacks to `examples/freqtrade/LanaSignalStrategy.py`.
5. Run Freqtrade backtests, lookahead checks, and dry-run before considering live trading.

## Risk Notes

The 200 USDT cap is represented as:

```text
quantity = max_loss_usdt / (entry_price * stop_loss_pct)
```

If `max_notional_usdt` is set, quantity is capped by notional and realized max loss can be below the configured cap.

For futures, the live Freqtrade strategy should also account for leverage, exchange minimums, fee/slippage, and liquidation distance. Keep `dry_run` enabled until those checks are verified.

The Freqtrade config patch includes `risk_plan_execution: manual_review_required` on purpose. The
MVP exports a risk plan for review, but execution-layer enforcement needs an additional, tested
Freqtrade strategy implementation that consumes stop prices, stake sizing, leverage, exchange
precision, and minimum order constraints.

## Research Backtesting

The research CLI fetches Binance USD-M Futures candles plus OI history, splits the data into
train/test segments, and ranks parameter sets by sample-out return first. Win rate is reported but
used only after return, drawdown, and trade count.

```powershell
lana-research optimize `
  --symbol BTC/USDT:USDT `
  --interval 15m `
  --days 30 `
  --grid-json examples\lana_param_grid_small.json `
  --output reports\btc_15m_lana_optimization.json
```

The default parameter-selection ranking is:

```text
test.return_pct desc, then max_drawdown_pct, trade_count, win_rate
```

`stable_profit_candidate` is a validation-screen flag, not a final sample-out claim. It requires
both train and validation returns to be positive, at least three validation trades, and validation
drawdown above -15%. Because validation return participates in parameter ranking, a separate frozen
holdout or forward paper-trading window is still required.

`walk_forward` summaries describe the distribution of fixed-parameter rolling-window results. Use
`step_bars >= window_bars` when interpreting summed fold returns so market intervals are not counted
more than once. Multi-strategy and multi-symbol percentages are not shared-capital account returns;
the current research harness does not yet model portfolio-level cash, margin, concurrent exposure,
funding, or mark-to-market drawdown.

## Source References

- [Freqtrade documentation](https://www.freqtrade.io/en/stable/) for the public trading bot,
  backtesting, dry-run, and strategy-management boundary.
- [Freqtrade strategy callbacks](https://www.freqtrade.io/en/stable/strategy-callbacks/) for
  stake sizing, custom stoploss, custom ROI, and related execution hooks.
- [CCXT manual](https://github.com/ccxt/ccxt/wiki/manual) for unified exchange methods and
  contract-market open-interest support.
- [Binance USD-M Open Interest Statistics](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics)
  for `/futures/data/openInterestHist`, `sumOpenInterestValue`, and timestamped OI rows.
- [Binance Square Post skill](https://www.binance.com/cs/skills/detail/binance/square-post) for
  Square's publish-only scope and non-support for reading/searching existing posts.
