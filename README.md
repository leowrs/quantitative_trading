# Quantitative Trading

A modular Python workspace for quantitative research, multi-layer market screening, walk-forward backtesting, and risk planning.

The core module implements a four-layer crypto market screening and validation pipeline (`lana`):

- Social layer: use external hotness data, such as mentions and ranks from your own source.
- Price layer: require visible price movement and volatility without chasing overextended moves.
- Capital layer: require open interest growth while price has not fully reflected the move.
- Risk layer: produce a non-executing plan with per-trade max loss, stop, take profit, and trailing exit.

Execution and backtesting are intentionally delegated to public frameworks instead of being rebuilt here:

- Freqtrade for strategy execution, backtesting, dry-run, stoploss, trailing exits, and protections.
- CCXT as an optional exchange abstraction layer.
- Binance USD-M Futures public open-interest APIs for OI history.

## Getting Started

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

To install optional market/execution integrations:

```powershell
python -m pip install -e ".[market]"
python -m pip install -e ".[freqtrade]"
```

## Lana Screener

Run the sample screener:

```powershell
lana screen examples\lana_market_snapshot.csv --max-loss-usdt 200
```

If the console script is not refreshed yet, use:

```powershell
python -m quantitative_trading.lana.cli screen examples\lana_market_snapshot.csv --max-loss-usdt 200
```

The command outputs:

- ranked signals with explainable layer checks;
- a risk plan capped by the configured max loss;
- a conservative Freqtrade pairlist-only config patch with `dry_run: true`.

The generated Freqtrade patch does not execute the `RiskPlan` automatically. It marks
`risk_plan_execution: manual_review_required` because Freqtrade needs a tested strategy callback
or stake-sizing implementation before the 200 USDT risk plan can be enforced downstream.

Input CSV columns:

```text
symbol,social_mentions,social_rank,price_change_pct,volatility_pct,
open_interest_change_pct,open_interest_usdt,volume_usdt,last_price
```

Use [examples/freqtrade/LanaSignalStrategy.py](examples/freqtrade/LanaSignalStrategy.py) as a Freqtrade strategy shell. It keeps entries disabled by default; add tested indicator rules before dry-run or live use.

## Backtest And Optimize

Run a real Binance USD-M Futures optimization:

```powershell
lana-research optimize `
  --symbol BTC/USDT:USDT `
  --interval 15m `
  --days 30 `
  --grid-json examples\lana_param_grid_small.json `
  --output reports\btc_15m_lana_optimization.json
```

The optimizer ranks by sample-out return first. Win rate is reported as a secondary diagnostic.

Validate a multi-symbol candidate across fixed periods while overriding one symbol's parameter files:

```powershell
lana-research validate-multi-period `
  --symbols SOL/USDT:USDT ETH/USDT:USDT ADA/USDT:USDT LINK/USDT:USDT BCH/USDT:USDT DOT/USDT:USDT AAVE/USDT:USDT AVAX/USDT:USDT UNI/USDT:USDT TIA/USDT:USDT `
  --interval 15m `
  --period "2026-05-09T19:30:00Z:2026-05-19T19:30:00Z" `
  --period "2026-05-19T19:30:00Z:2026-05-29T19:30:00Z" `
  --period "2026-05-29T19:30:00Z:2026-06-08T19:30:00Z" `
  --params-json examples\xrp_candidate_trend_filtered.json examples\xrp_candidate_short_trend.json `
  --symbol-params-json SOL/USDT:USDT=examples\sol_candidate_long_hold48.json,examples\sol_candidate_short_trend.json `
  --symbol-params-json ETH/USDT:USDT=examples\eth_candidate_long_breakout.json,examples\xrp_candidate_short_trend.json `
  --symbol-params-json ADA/USDT:USDT=examples\ada_candidate_short_trend.json `
  --symbol-params-json LINK/USDT:USDT=examples\link_candidate_short_trend.json `
  --symbol-params-json BCH/USDT:USDT=examples\bch_candidate_short_trend.json `
  --symbol-params-json DOT/USDT:USDT=examples\dot_candidate_short_trend.json `
  --symbol-params-json AAVE/USDT:USDT=examples\aave_candidate_short_trend.json `
  --symbol-params-json AVAX/USDT:USDT=examples\avax_candidate_short_trend.json `
  --symbol-params-json UNI/USDT:USDT=examples\uni_candidate_short_trend.json `
  --symbol-params-json TIA/USDT:USDT=examples\tia_candidate_short_trend.json `
  --window-bars 480 --step-bars 240 `
  --output reports\promoted_tia_avax_early_10d.json
```

This applies the current promoted symbol-specific candidates, including TIA short and the AVAX
short early-loss exit. Treat these reports as research evidence, not live-trading approval; the
multi-period report includes cross-period subset rankings and missing-period counts.

## Framework Boundaries

```text
Your data sources
  -> CSV / provider adapters
  -> Lana three-layer screener
  -> risk plan + AI review prompt
  -> Freqtrade pair whitelist / strategy shell
  -> Freqtrade backtest and dry-run
```

Binance Square is not used as a signal source in this MVP. Public Square tooling is treated as an output/posting surface, not a reliable read API for heat, comments, or likes.

## Project Layout

```text
src/quantitative_trading/  # Application and research code
tests/                     # Automated tests
examples/                  # Sample input data and Freqtrade shell
data/                      # Local market data, ignored by Git
```

## Notes

- Keep API keys and account credentials in environment variables or a local `.env` file.
- Keep raw data and generated reports out of Git unless there is a deliberate reason to version them.
 - Add strategies with tests that cover signal generation, risk controls, and edge cases before using real capital.
- Start with backtesting and Freqtrade dry-run. This repository does not place orders by itself.
