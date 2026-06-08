"""Research CLI for real-data backtests and return-first optimization."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd

from quantitative_trading.lana.backtest import (
    BacktestConfig,
    StrategyParams,
    optimize_strategy,
    walk_forward_validate,
    walk_forward_validate_portfolio,
)
from quantitative_trading.lana.models import RiskConfig
from quantitative_trading.lana.providers.binance_market_data import fetch_market_frame

ParamGrid = dict[str, list[Any]]
ParamGridSpec = ParamGrid | list[ParamGrid]


DEFAULT_PARAM_GRID: ParamGrid = {
    "momentum_window": [8, 16, 32],
    "oi_window": [8, 16, 32],
    "min_price_change_pct": [0.8, 1.5, 2.5],
    "max_price_change_pct": [8.0, 12.0, 18.0],
    "min_oi_change_pct": [1.5, 3.0, 5.0],
    "take_profit_pct": [0.03, 0.06, 0.10],
    "max_hold_bars": [16, 32, 64],
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)

    try:
        if args.command == "optimize":
            report = _run_optimize(args)
        elif args.command == "validate":
            report = _run_validate(args)
        elif args.command == "validate-portfolio":
            report = _run_validate_portfolio(args)
        elif args.command == "validate-multi-symbol":
            report = _run_validate_multi_symbol(args)
        elif args.command == "validate-multi-period":
            report = _run_validate_multi_period(args)
        else:
            _print_error(f"unknown command: {args.command}")
            return 2
    except (OSError, ValueError) as exc:
        _print_error(str(exc))
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def _run_optimize(args: argparse.Namespace) -> dict[str, Any]:
    end = _parse_datetime(args.end) if args.end else datetime.now(tz=UTC)
    start = _parse_datetime(args.start) if args.start else end - timedelta(days=args.days)
    if start >= end:
        raise ValueError("start must be before end")

    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    frame = fetch_market_frame(
        args.symbol,
        interval=args.interval,
        start_ms=start_ms,
        end_ms=end_ms,
    )
    if len(frame) < args.min_bars:
        raise ValueError(f"not enough merged bars for backtest: {len(frame)} < {args.min_bars}")

    grid = _grid_from_args(args)
    risk = RiskConfig(
        max_loss_usdt=args.max_loss_usdt,
        stop_loss_pct=args.stop_loss_pct,
        max_notional_usdt=args.max_notional_usdt,
    )
    config = BacktestConfig(
        initial_equity=args.initial_equity,
        fee_rate=args.fee_rate,
        slippage_pct=args.slippage_pct,
    )
    base_params = StrategyParams(
        volatility_window=args.volatility_window,
        volume_window=args.volume_window,
        min_volatility_pct=args.min_volatility_pct,
        min_volume_ratio=args.min_volume_ratio,
    )
    results = optimize_strategy(
        frame,
        base_params=base_params,
        param_grid=grid,
        risk=risk,
        config=config,
        split_ratio=args.split_ratio,
        max_combinations=args.max_combinations,
        min_train_return_pct=args.min_train_return_pct,
        min_train_trades=args.min_train_trades,
        min_test_trades=args.min_test_trades,
    )
    top = results[: args.top]
    return {
        "symbol": args.symbol,
        "interval": args.interval,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "bars": len(frame),
        "grid_combinations_requested": _count_combinations(grid),
        "grid_combinations_evaluated": min(
            _count_combinations(grid),
            args.max_combinations or _count_combinations(grid),
        ),
        "filters": {
            "min_train_return_pct": args.min_train_return_pct,
            "min_train_trades": args.min_train_trades,
            "min_test_trades": args.min_test_trades,
        },
        "ranking_metric": "test.return_pct desc, then max_drawdown_pct/trade_count/win_rate",
        "stable_profit_candidate": _is_stable_candidate(top[0]) if top else False,
        "top": [result.to_summary() for result in top],
    }


def _run_validate(args: argparse.Namespace) -> dict[str, Any]:
    end = _parse_datetime(args.end) if args.end else datetime.now(tz=UTC)
    start = _parse_datetime(args.start) if args.start else end - timedelta(days=args.days)
    if start >= end:
        raise ValueError("start must be before end")

    frame = fetch_market_frame(
        args.symbol,
        interval=args.interval,
        start_ms=int(start.timestamp() * 1000),
        end_ms=int(end.timestamp() * 1000),
    )
    params = _params_from_json(args.params_json)
    risk = RiskConfig(
        max_loss_usdt=args.max_loss_usdt,
        stop_loss_pct=args.stop_loss_pct,
        max_notional_usdt=args.max_notional_usdt,
    )
    config = BacktestConfig(
        initial_equity=args.initial_equity,
        fee_rate=args.fee_rate,
        slippage_pct=args.slippage_pct,
    )
    validation = walk_forward_validate(
        frame,
        params=params,
        risk=risk,
        config=config,
        window_bars=args.window_bars,
        step_bars=args.step_bars,
    )
    return {
        "symbol": args.symbol,
        "interval": args.interval,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "bars": len(frame),
        "params": params.__dict__,
        "walk_forward": validation,
    }


def _run_validate_multi_symbol(args: argparse.Namespace) -> dict[str, Any]:
    end = _parse_datetime(args.end) if args.end else datetime.now(tz=UTC)
    start = _parse_datetime(args.start) if args.start else end - timedelta(days=args.days)
    if start >= end:
        raise ValueError("start must be before end")

    return _run_validate_multi_symbol_window(args, start=start, end=end)


def _run_validate_multi_period(args: argparse.Namespace) -> dict[str, Any]:
    periods = [_parse_period(value) for value in args.period]
    period_reports = [
        _run_validate_multi_symbol_window(args, start=start, end=end)
        for start, end in periods
    ]
    subset_rankings = _summarize_period_subset_rankings(period_reports)
    return {
        "symbols": args.symbols,
        "interval": args.interval,
        "period_count": len(period_reports),
        "params_json": args.params_json,
        "symbol_params_json": args.symbol_params_json or [],
        "summary": _summarize_period_reports(period_reports),
        "subset_rankings": subset_rankings,
        "risk_adjusted_subset_rankings": _rank_risk_adjusted_subsets(subset_rankings),
        "periods": period_reports,
    }


def _run_validate_multi_symbol_window(
    args: argparse.Namespace,
    *,
    start: datetime,
    end: datetime,
) -> dict[str, Any]:
    default_strategies = [_params_from_json(path) for path in args.params_json]
    symbol_strategies = _symbol_strategies_from_args(
        symbols=args.symbols,
        default_strategies=default_strategies,
        overrides=args.symbol_params_json,
    )
    risk = RiskConfig(
        max_loss_usdt=args.max_loss_usdt,
        stop_loss_pct=args.stop_loss_pct,
        max_notional_usdt=args.max_notional_usdt,
    )
    config = BacktestConfig(
        initial_equity=args.initial_equity,
        fee_rate=args.fee_rate,
        slippage_pct=args.slippage_pct,
    )
    symbol_reports = []
    for symbol in args.symbols:
        frame = fetch_market_frame(
            symbol,
            interval=args.interval,
            start_ms=int(start.timestamp() * 1000),
            end_ms=int(end.timestamp() * 1000),
        )
        validation = walk_forward_validate_portfolio(
            frame,
            strategies=symbol_strategies[symbol],
            risk=risk,
            config=config,
            window_bars=args.window_bars,
            step_bars=args.step_bars,
        )
        symbol_reports.append({"symbol": symbol, "bars": len(frame), "walk_forward": validation})

    selected_symbol_reports, excluded_symbols = _filter_symbol_reports(
        symbol_reports,
        min_total_return_pct=args.min_symbol_total_return_pct,
        min_positive_fold_ratio=args.min_symbol_positive_fold_ratio,
        min_trade_count=args.min_symbol_trades,
    )
    if not selected_symbol_reports:
        raise ValueError("all symbols were filtered out by symbol-level thresholds")

    combined = _combine_symbol_walk_forward(selected_symbol_reports)
    subset_rankings = _rank_symbol_subsets(
        selected_symbol_reports,
        max_subset_size=args.max_subset_size,
    )
    return {
        "input_symbols": args.symbols,
        "symbols": [report["symbol"] for report in selected_symbol_reports],
        "interval": args.interval,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "params": [params.__dict__ for params in default_strategies],
        "symbol_params": {
            symbol: [params.__dict__ for params in strategies]
            for symbol, strategies in symbol_strategies.items()
        },
        "symbol_filters": {
            "min_total_return_pct": args.min_symbol_total_return_pct,
            "min_positive_fold_ratio": args.min_symbol_positive_fold_ratio,
            "min_trade_count": args.min_symbol_trades,
        },
        "walk_forward": combined,
        "subset_rankings": subset_rankings,
        "symbols_detail": selected_symbol_reports,
        "excluded_symbols": excluded_symbols,
    }


def _run_validate_portfolio(args: argparse.Namespace) -> dict[str, Any]:
    end = _parse_datetime(args.end) if args.end else datetime.now(tz=UTC)
    start = _parse_datetime(args.start) if args.start else end - timedelta(days=args.days)
    if start >= end:
        raise ValueError("start must be before end")

    frame = fetch_market_frame(
        args.symbol,
        interval=args.interval,
        start_ms=int(start.timestamp() * 1000),
        end_ms=int(end.timestamp() * 1000),
    )
    strategies = [_params_from_json(path) for path in args.params_json]
    risk = RiskConfig(
        max_loss_usdt=args.max_loss_usdt,
        stop_loss_pct=args.stop_loss_pct,
        max_notional_usdt=args.max_notional_usdt,
    )
    config = BacktestConfig(
        initial_equity=args.initial_equity,
        fee_rate=args.fee_rate,
        slippage_pct=args.slippage_pct,
    )
    validation = walk_forward_validate_portfolio(
        frame,
        strategies=strategies,
        risk=risk,
        config=config,
        window_bars=args.window_bars,
        step_bars=args.step_bars,
    )
    return {
        "symbol": args.symbol,
        "interval": args.interval,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "bars": len(frame),
        "params": [params.__dict__ for params in strategies],
        "walk_forward": validation,
    }


def _grid_from_args(args: argparse.Namespace) -> ParamGridSpec:
    if args.grid_json:
        path = Path(args.grid_json)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            grid = _validate_param_grid(payload)
        elif isinstance(payload, list):
            grid = [_validate_param_grid(item) for item in payload]
            if not grid:
                raise ValueError("grid JSON list must contain at least one object")
        else:
            raise ValueError("grid JSON must contain a non-empty object")
        return grid
    return DEFAULT_PARAM_GRID


def _validate_param_grid(payload: object) -> ParamGrid:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("grid JSON must contain a non-empty object")
    grid: ParamGrid = {}
    for key, value in payload.items():
        if not isinstance(key, str):
            raise ValueError("grid JSON keys must be strings")
        if not isinstance(value, list) or not value:
            raise ValueError("grid JSON values must be non-empty lists")
        grid[key] = value
    return grid


def _params_from_json(path: str) -> StrategyParams:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("params JSON must contain an object")
    return StrategyParams(**payload)


def _symbol_strategies_from_args(
    *,
    symbols: list[str],
    default_strategies: list[StrategyParams],
    overrides: list[str] | None,
) -> dict[str, list[StrategyParams]]:
    symbol_set = set(symbols)
    symbol_strategies = {symbol: default_strategies for symbol in symbols}
    for override in overrides or []:
        symbol, paths = _parse_symbol_params_override(override)
        if symbol not in symbol_set:
            raise ValueError(f"unknown symbol params override: {symbol}")
        symbol_strategies[symbol] = [_params_from_json(path) for path in paths]
    return symbol_strategies


def _parse_symbol_params_override(value: str) -> tuple[str, list[str]]:
    if "=" not in value:
        raise ValueError("symbol params override must use SYMBOL=path[,path...]")
    symbol, raw_paths = value.split("=", 1)
    paths = [path for path in raw_paths.split(",") if path]
    if not symbol or not paths:
        raise ValueError("symbol params override must use SYMBOL=path[,path...]")
    return symbol, paths


def _is_stable_candidate(result: Any) -> bool:
    return (
        result.train.return_pct > 0
        and result.test.return_pct > 0
        and result.test.trade_count >= 3
        and result.test.max_drawdown_pct > -15
    )


def _count_combinations(grid: ParamGridSpec) -> int:
    if isinstance(grid, list):
        return sum(_count_combinations(item) for item in grid)
    total = 1
    for values in grid.values():
        total *= len(values)
    return total


def _combine_symbol_walk_forward(symbol_reports: list[dict[str, Any]]) -> dict[str, Any]:
    if not symbol_reports:
        raise ValueError("symbol_reports must not be empty")
    fold_count = min(
        len(report["walk_forward"]["folds"])
        for report in symbol_reports
    )
    folds = []
    for index in range(fold_count):
        symbol_folds = [
            {
                "symbol": report["symbol"],
                **report["walk_forward"]["folds"][index],
            }
            for report in symbol_reports
        ]
        fold_return = sum(float(fold["return_pct"]) for fold in symbol_folds)
        fold_trades = sum(int(fold["trade_count"]) for fold in symbol_folds)
        folds.append(
            {
                "fold_index": index,
                "return_pct": fold_return,
                "trade_count": fold_trades,
                "symbols": symbol_folds,
            }
        )
    returns = [float(fold["return_pct"]) for fold in folds]
    positives = [value for value in returns if value > 0]
    return {
        "symbol_count": len(symbol_reports),
        "fold_count": len(folds),
        "positive_fold_count": len(positives),
        "positive_fold_ratio": len(positives) / len(folds) if folds else 0.0,
        "total_return_pct": sum(returns),
        "median_return_pct": _median(returns),
        "worst_return_pct": min(returns, default=0.0),
        "trade_count": sum(int(fold["trade_count"]) for fold in folds),
        "folds": folds,
    }


def _filter_symbol_reports(
    symbol_reports: list[dict[str, Any]],
    *,
    min_total_return_pct: float | None,
    min_positive_fold_ratio: float | None,
    min_trade_count: int | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if min_positive_fold_ratio is not None and not 0 <= min_positive_fold_ratio <= 1:
        raise ValueError("min_symbol_positive_fold_ratio must be between 0 and 1")
    if min_trade_count is not None and min_trade_count < 0:
        raise ValueError("min_symbol_trades must be non-negative")

    selected = []
    excluded = []
    for report in symbol_reports:
        reasons = _symbol_filter_reasons(
            report,
            min_total_return_pct=min_total_return_pct,
            min_positive_fold_ratio=min_positive_fold_ratio,
            min_trade_count=min_trade_count,
        )
        if reasons:
            excluded.append({"symbol": report["symbol"], "reasons": reasons, "report": report})
        else:
            selected.append(report)
    return selected, excluded


def _symbol_filter_reasons(
    report: dict[str, Any],
    *,
    min_total_return_pct: float | None,
    min_positive_fold_ratio: float | None,
    min_trade_count: int | None,
) -> list[str]:
    walk_forward = report["walk_forward"]
    reasons = []
    if (
        min_total_return_pct is not None
        and float(walk_forward["total_return_pct"]) < min_total_return_pct
    ):
        reasons.append("total_return_pct")
    if (
        min_positive_fold_ratio is not None
        and float(walk_forward["positive_fold_ratio"]) < min_positive_fold_ratio
    ):
        reasons.append("positive_fold_ratio")
    if min_trade_count is not None and int(walk_forward["trade_count"]) < min_trade_count:
        reasons.append("trade_count")
    return reasons


def _rank_symbol_subsets(
    symbol_reports: list[dict[str, Any]],
    *,
    max_subset_size: int | None = None,
) -> list[dict[str, Any]]:
    if max_subset_size is not None and max_subset_size <= 0:
        raise ValueError("max_subset_size must be positive when provided")
    upper = max_subset_size or len(symbol_reports)
    rankings = []
    for size in range(1, min(len(symbol_reports), upper) + 1):
        for subset in combinations(symbol_reports, size):
            combined = _combine_symbol_walk_forward(list(subset))
            rankings.append(
                {
                    "symbols": [report["symbol"] for report in subset],
                    "total_return_pct": combined["total_return_pct"],
                    "positive_fold_count": combined["positive_fold_count"],
                    "fold_count": combined["fold_count"],
                    "positive_fold_ratio": combined["positive_fold_ratio"],
                    "median_return_pct": combined["median_return_pct"],
                    "worst_return_pct": combined["worst_return_pct"],
                    "trade_count": combined["trade_count"],
                }
            )
    return sorted(
        rankings,
        key=lambda item: (
            item["total_return_pct"],
            item["positive_fold_ratio"],
            item["median_return_pct"],
            item["worst_return_pct"],
        ),
        reverse=True,
    )


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _parse_datetime(value: str) -> datetime:
    parsed = pd.Timestamp(value)
    if parsed.tzinfo is None:
        parsed = parsed.tz_localize("UTC")
    return parsed.to_pydatetime().astimezone(UTC)


def _parse_period(value: str) -> tuple[datetime, datetime]:
    start_text, end_text = _split_period(value)
    start = _parse_datetime(start_text)
    end = _parse_datetime(end_text)
    if start >= end:
        raise ValueError("period start must be before period end")
    return start, end


def _split_period(value: str) -> tuple[str, str]:
    for separator in ("|", ",", "/"):
        if separator in value:
            start_text, end_text = value.split(separator, 1)
            return start_text, end_text
    valid_colon_splits = _candidate_period_splits(value)
    if len(valid_colon_splits) == 1:
        return valid_colon_splits[0]
    if len(valid_colon_splits) > 1:
        raise ValueError("ambiguous period; use START|END instead")
    raise ValueError("period must use START:END, START|END, START,END, or START/END")


def _candidate_period_splits(value: str) -> list[tuple[str, str]]:
    candidates = []
    for index, character in enumerate(value):
        if character != ":":
            continue
        start_text = value[:index]
        end_text = value[index + 1 :]
        if (
            _looks_like_iso_date_start(end_text)
            and _is_parseable_datetime(start_text)
            and _is_parseable_datetime(end_text)
        ):
            candidates.append((start_text, end_text))
    return candidates


def _looks_like_iso_date_start(value: str) -> bool:
    return (
        len(value) >= 10
        and value[0:4].isdigit()
        and value[4] == "-"
        and value[5:7].isdigit()
        and value[7] == "-"
        and value[8:10].isdigit()
    )


def _is_parseable_datetime(value: str) -> bool:
    if not value:
        return False
    try:
        _parse_datetime(value)
    except (TypeError, ValueError):
        return False
    return True


def _summarize_period_reports(period_reports: list[dict[str, Any]]) -> dict[str, Any]:
    returns = [float(report["walk_forward"]["total_return_pct"]) for report in period_reports]
    trade_counts = [int(report["walk_forward"]["trade_count"]) for report in period_reports]
    fold_count = sum(int(report["walk_forward"]["fold_count"]) for report in period_reports)
    positive_fold_count = sum(
        int(report["walk_forward"]["positive_fold_count"])
        for report in period_reports
    )
    positive_period_count = len([value for value in returns if value > 0])
    negative_period_count = len([value for value in returns if value < 0])
    zero_trade_period_count = len([count for count in trade_counts if count == 0])
    nonzero_period_count = len(period_reports) - zero_trade_period_count
    return {
        "period_count": len(period_reports),
        "positive_period_count": positive_period_count,
        "negative_period_count": negative_period_count,
        "positive_period_ratio": positive_period_count / len(period_reports)
        if period_reports
        else 0.0,
        "zero_trade_period_count": zero_trade_period_count,
        "nonzero_period_count": nonzero_period_count,
        "positive_nonzero_period_ratio": positive_period_count / nonzero_period_count
        if nonzero_period_count
        else 0.0,
        "fold_count": fold_count,
        "positive_fold_count": positive_fold_count,
        "positive_fold_ratio": positive_fold_count / fold_count if fold_count else 0.0,
        "total_return_pct": sum(returns),
        "median_return_pct": _median(returns),
        "worst_return_pct": min(returns, default=0.0),
        "trade_count": sum(trade_counts),
    }


def _summarize_period_subset_rankings(
    period_reports: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    summaries: dict[tuple[str, ...], dict[str, Any]] = {}
    period_count = len(period_reports)
    total_fold_count = sum(int(report["walk_forward"]["fold_count"]) for report in period_reports)
    for report in period_reports:
        for ranking in report["subset_rankings"]:
            symbols = tuple(ranking["symbols"])
            summary = summaries.setdefault(
                symbols,
                {
                    "symbols": list(symbols),
                    "period_count": period_count,
                    "observed_period_count": 0,
                    "positive_period_count": 0,
                    "negative_period_count": 0,
                    "zero_trade_period_count": 0,
                    "fold_count": total_fold_count,
                    "observed_fold_count": 0,
                    "total_return_pct": 0.0,
                    "period_returns": [],
                    "positive_fold_count": 0,
                    "trade_count": 0,
                    "worst_return_pct": None,
                },
            )
            total_return_pct = float(ranking["total_return_pct"])
            worst_return_pct = float(ranking["worst_return_pct"])
            summary["observed_period_count"] += 1
            summary["positive_period_count"] += 1 if total_return_pct > 0 else 0
            summary["negative_period_count"] += 1 if total_return_pct < 0 else 0
            summary["zero_trade_period_count"] += 1 if int(ranking["trade_count"]) == 0 else 0
            summary["total_return_pct"] += total_return_pct
            summary["period_returns"].append(total_return_pct)
            summary["positive_fold_count"] += int(ranking["positive_fold_count"])
            summary["observed_fold_count"] += int(ranking["fold_count"])
            summary["trade_count"] += int(ranking["trade_count"])
            if summary["worst_return_pct"] is None:
                summary["worst_return_pct"] = worst_return_pct
            else:
                summary["worst_return_pct"] = min(summary["worst_return_pct"], worst_return_pct)

    rankings = []
    for summary in summaries.values():
        missing_period_count = period_count - int(summary["observed_period_count"])
        period_returns = [
            *summary["period_returns"],
            *([0.0] * missing_period_count),
        ]
        observed_fold_count = int(summary["observed_fold_count"])
        missing_fold_count = total_fold_count - observed_fold_count
        zero_trade_period_count = int(summary["zero_trade_period_count"])
        nonzero_period_count = int(summary["observed_period_count"]) - zero_trade_period_count
        worst_return_pct = summary["worst_return_pct"]
        if missing_period_count:
            worst_return_pct = min(worst_return_pct or 0.0, 0.0)
        worst_return_pct = worst_return_pct or 0.0
        positive_period_ratio = (
            summary["positive_period_count"] / period_count if period_count else 0.0
        )
        rankings.append(
            {
                "symbols": summary["symbols"],
                "period_count": period_count,
                "observed_period_count": summary["observed_period_count"],
                "missing_period_count": missing_period_count,
                "positive_period_count": summary["positive_period_count"],
                "negative_period_count": summary["negative_period_count"],
                "positive_period_ratio": positive_period_ratio,
                "zero_trade_period_count": zero_trade_period_count,
                "nonzero_period_count": nonzero_period_count,
                "positive_nonzero_period_ratio": summary["positive_period_count"]
                / nonzero_period_count
                if nonzero_period_count
                else 0.0,
                "total_return_pct": summary["total_return_pct"],
                "median_return_pct": _median(period_returns),
                "worst_return_pct": worst_return_pct,
                "stability_adjusted_return_pct": _stability_adjusted_return_pct(
                    total_return_pct=float(summary["total_return_pct"]),
                    positive_period_ratio=positive_period_ratio,
                    worst_return_pct=worst_return_pct,
                ),
                "positive_fold_count": summary["positive_fold_count"],
                "fold_count": total_fold_count,
                "observed_fold_count": observed_fold_count,
                "missing_fold_count": missing_fold_count,
                "positive_fold_ratio": summary["positive_fold_count"] / total_fold_count
                if total_fold_count
                else 0.0,
                "trade_count": summary["trade_count"],
            }
        )
    return sorted(
        rankings,
        key=lambda item: (
            item["total_return_pct"],
            item["positive_nonzero_period_ratio"],
            item["positive_period_ratio"],
            item["positive_fold_ratio"],
            item["median_return_pct"],
            item["worst_return_pct"],
            -item["zero_trade_period_count"],
        ),
        reverse=True,
    )


def _rank_risk_adjusted_subsets(rankings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        rankings,
        key=lambda item: (
            item["stability_adjusted_return_pct"],
            -item["negative_period_count"],
            item["positive_nonzero_period_ratio"],
            item["positive_period_ratio"],
            item["positive_fold_ratio"],
            item["total_return_pct"],
            item["median_return_pct"],
            item["worst_return_pct"],
            -item["zero_trade_period_count"],
        ),
        reverse=True,
    )


def _stability_adjusted_return_pct(
    *,
    total_return_pct: float,
    positive_period_ratio: float,
    worst_return_pct: float,
) -> float:
    return total_return_pct * positive_period_ratio + min(worst_return_pct, 0.0)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lana-research", description="Optimize Lana strategy")
    subparsers = parser.add_subparsers(dest="command", required=True)
    optimize = subparsers.add_parser(
        "optimize",
        help="fetch Binance futures data and optimize params",
    )
    optimize.add_argument("--symbol", default="BTC/USDT:USDT")
    optimize.add_argument("--interval", default="15m")
    optimize.add_argument("--days", type=int, default=30)
    optimize.add_argument("--start", default=None)
    optimize.add_argument("--end", default=None)
    optimize.add_argument("--split-ratio", type=float, default=0.7)
    optimize.add_argument("--initial-equity", type=float, default=10_000)
    optimize.add_argument("--max-loss-usdt", type=float, default=200)
    optimize.add_argument("--stop-loss-pct", type=float, default=0.03)
    optimize.add_argument("--max-notional-usdt", type=float, default=5_000)
    optimize.add_argument("--fee-rate", type=float, default=0.0004)
    optimize.add_argument("--slippage-pct", type=float, default=0.0005)
    optimize.add_argument("--volatility-window", type=int, default=16)
    optimize.add_argument("--volume-window", type=int, default=16)
    optimize.add_argument("--min-volatility-pct", type=float, default=0.2)
    optimize.add_argument("--min-volume-ratio", type=float, default=1.0)
    optimize.add_argument("--min-bars", type=int, default=200)
    optimize.add_argument("--grid-json", default=None)
    optimize.add_argument("--max-combinations", type=int, default=None)
    optimize.add_argument("--min-train-return-pct", type=float, default=None)
    optimize.add_argument("--min-train-trades", type=int, default=None)
    optimize.add_argument("--min-test-trades", type=int, default=None)
    optimize.add_argument("--top", type=int, default=10)
    optimize.add_argument("--output", default=None)

    validate = subparsers.add_parser(
        "validate",
        help="walk-forward validate fixed params on Binance futures data",
    )
    validate.add_argument("--symbol", default="BTC/USDT:USDT")
    validate.add_argument("--interval", default="15m")
    validate.add_argument("--days", type=int, default=30)
    validate.add_argument("--start", default=None)
    validate.add_argument("--end", default=None)
    validate.add_argument("--params-json", required=True)
    validate.add_argument("--window-bars", type=int, default=480)
    validate.add_argument("--step-bars", type=int, default=240)
    validate.add_argument("--initial-equity", type=float, default=10_000)
    validate.add_argument("--max-loss-usdt", type=float, default=200)
    validate.add_argument("--stop-loss-pct", type=float, default=0.03)
    validate.add_argument("--max-notional-usdt", type=float, default=5_000)
    validate.add_argument("--fee-rate", type=float, default=0.0004)
    validate.add_argument("--slippage-pct", type=float, default=0.0005)
    validate.add_argument("--output", default=None)

    portfolio = subparsers.add_parser(
        "validate-portfolio",
        help="walk-forward validate multiple fixed params on Binance futures data",
    )
    portfolio.add_argument("--symbol", default="BTC/USDT:USDT")
    portfolio.add_argument("--interval", default="15m")
    portfolio.add_argument("--days", type=int, default=30)
    portfolio.add_argument("--start", default=None)
    portfolio.add_argument("--end", default=None)
    portfolio.add_argument("--params-json", nargs="+", required=True)
    portfolio.add_argument("--window-bars", type=int, default=480)
    portfolio.add_argument("--step-bars", type=int, default=240)
    portfolio.add_argument("--initial-equity", type=float, default=10_000)
    portfolio.add_argument("--max-loss-usdt", type=float, default=200)
    portfolio.add_argument("--stop-loss-pct", type=float, default=0.03)
    portfolio.add_argument("--max-notional-usdt", type=float, default=5_000)
    portfolio.add_argument("--fee-rate", type=float, default=0.0004)
    portfolio.add_argument("--slippage-pct", type=float, default=0.0005)
    portfolio.add_argument("--output", default=None)

    multi = subparsers.add_parser(
        "validate-multi-symbol",
        help="walk-forward validate a fixed strategy portfolio across multiple symbols",
    )
    multi.add_argument("--symbols", nargs="+", required=True)
    multi.add_argument("--interval", default="15m")
    multi.add_argument("--days", type=int, default=30)
    multi.add_argument("--start", default=None)
    multi.add_argument("--end", default=None)
    multi.add_argument("--params-json", nargs="+", required=True)
    multi.add_argument("--symbol-params-json", action="append", default=None)
    multi.add_argument("--window-bars", type=int, default=480)
    multi.add_argument("--step-bars", type=int, default=240)
    multi.add_argument("--initial-equity", type=float, default=10_000)
    multi.add_argument("--max-loss-usdt", type=float, default=200)
    multi.add_argument("--stop-loss-pct", type=float, default=0.03)
    multi.add_argument("--max-notional-usdt", type=float, default=5_000)
    multi.add_argument("--fee-rate", type=float, default=0.0004)
    multi.add_argument("--slippage-pct", type=float, default=0.0005)
    multi.add_argument("--max-subset-size", type=int, default=None)
    multi.add_argument("--min-symbol-total-return-pct", type=float, default=None)
    multi.add_argument("--min-symbol-positive-fold-ratio", type=float, default=None)
    multi.add_argument("--min-symbol-trades", type=int, default=None)
    multi.add_argument("--output", default=None)

    multi_period = subparsers.add_parser(
        "validate-multi-period",
        help="validate a multi-symbol portfolio across fixed date ranges",
    )
    multi_period.add_argument("--symbols", nargs="+", required=True)
    multi_period.add_argument("--interval", default="15m")
    multi_period.add_argument("--period", action="append", required=True)
    multi_period.add_argument("--params-json", nargs="+", required=True)
    multi_period.add_argument("--symbol-params-json", action="append", default=None)
    multi_period.add_argument("--window-bars", type=int, default=480)
    multi_period.add_argument("--step-bars", type=int, default=240)
    multi_period.add_argument("--initial-equity", type=float, default=10_000)
    multi_period.add_argument("--max-loss-usdt", type=float, default=200)
    multi_period.add_argument("--stop-loss-pct", type=float, default=0.03)
    multi_period.add_argument("--max-notional-usdt", type=float, default=5_000)
    multi_period.add_argument("--fee-rate", type=float, default=0.0004)
    multi_period.add_argument("--slippage-pct", type=float, default=0.0005)
    multi_period.add_argument("--max-subset-size", type=int, default=None)
    multi_period.add_argument("--min-symbol-total-return-pct", type=float, default=None)
    multi_period.add_argument("--min-symbol-positive-fold-ratio", type=float, default=None)
    multi_period.add_argument("--min-symbol-trades", type=int, default=None)
    multi_period.add_argument("--output", default=None)
    return parser


def _print_error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
