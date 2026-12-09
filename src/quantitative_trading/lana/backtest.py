"""Backtesting and parameter search for Lana-style futures signals."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from itertools import product
from typing import Any

import pandas as pd

from quantitative_trading.lana.models import RiskConfig

ParamGrid = dict[str, list[Any]]
ParamGridSpec = ParamGrid | list[ParamGrid]


@dataclass(frozen=True)
class StrategyParams:
    """Signal parameters optimized around return first."""

    momentum_window: int = 16
    volatility_window: int = 16
    volume_window: int = 16
    oi_window: int = 16
    min_price_change_pct: float = 1.5
    max_price_change_pct: float = 12.0
    min_volatility_pct: float = 0.8
    max_recent_volatility_pct: float | None = None
    min_oi_change_pct: float = 3.0
    min_volume_ratio: float = 1.2
    min_directional_efficiency: float | None = None
    taker_flow_window: int | None = None
    min_directional_taker_imbalance: float = 0.0
    max_hold_bars: int = 32
    take_profit_pct: float | None = None
    early_exit_loss_pct: float | None = None
    side: str = "long"
    trend_window: int | None = None
    require_trend_up: bool = False
    require_trend_down: bool = False
    min_trend_distance_pct: float = 0.0
    breakout_window: int | None = None
    min_breakout_pct: float = 0.0


@dataclass(frozen=True)
class BacktestConfig:
    """Backtest execution assumptions."""

    initial_equity: float = 10_000.0
    fee_rate: float = 0.0004
    slippage_pct: float = 0.0005
    max_trades: int | None = None


@dataclass(frozen=True)
class Trade:
    symbol: str
    side: str
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    entry_price: float
    exit_price: float
    quantity: float
    pnl_usdt: float
    return_pct: float
    exit_reason: str
    bars_held: int

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["entry_time"] = self.entry_time.isoformat()
        payload["exit_time"] = self.exit_time.isoformat()
        return payload


@dataclass(frozen=True)
class BacktestResult:
    symbol: str
    params: StrategyParams
    start: pd.Timestamp
    end: pd.Timestamp
    initial_equity: float
    final_equity: float
    return_pct: float
    max_drawdown_pct: float
    trade_count: int
    win_rate: float
    profit_factor: float
    trades: list[Trade]

    def to_summary(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "return_pct": round(self.return_pct, 4),
            "max_drawdown_pct": round(self.max_drawdown_pct, 4),
            "trade_count": self.trade_count,
            "win_rate": round(self.win_rate, 4),
            "profit_factor": round(self.profit_factor, 4),
            "final_equity": round(self.final_equity, 4),
            "params": asdict(self.params),
        }


@dataclass(frozen=True)
class OptimizationResult:
    params: StrategyParams
    train: BacktestResult
    test: BacktestResult

    def to_summary(self) -> dict[str, Any]:
        return {
            "params": asdict(self.params),
            "train": self.train.to_summary(),
            "test": self.test.to_summary(),
        }


def run_backtest(
    frame: pd.DataFrame,
    *,
    params: StrategyParams,
    risk: RiskConfig,
    config: BacktestConfig,
) -> BacktestResult:
    """Run a single-symbol long-only backtest.

    Signals are calculated on closed bars and executed on the next bar's open to
    avoid lookahead bias.
    """

    data = _prepare_frame(frame)
    signals = _build_entry_signals(data, params)
    equity = config.initial_equity
    equity_curve = [equity]
    trades: list[Trade] = []
    index = data.index
    symbol = str(data["symbol"].iloc[0])
    i = 0

    while i < len(data) - 1:
        if config.max_trades is not None and len(trades) >= config.max_trades:
            break
        if not bool(signals.iloc[i]):
            i += 1
            continue

        entry_index = i + 1
        entry_time = index[entry_index]
        raw_entry_price = float(data["open"].iloc[entry_index])
        entry_price = raw_entry_price * (
            1 + config.slippage_pct if params.side == "long" else 1 - config.slippage_pct
        )
        quantity = _position_quantity(entry_price, risk)
        take_profit_pct = params.take_profit_pct or risk.take_profit_pct
        stop_price, take_profit_price = _exit_prices(
            entry_price,
            side=params.side,
            stop_loss_pct=risk.stop_loss_pct,
            take_profit_pct=take_profit_pct,
        )
        exit_index, exit_price, exit_reason = _find_exit(
            data,
            entry_index=entry_index,
            entry_price=entry_price,
            side=params.side,
            stop_price=stop_price,
            take_profit_price=take_profit_price,
            max_hold_bars=params.max_hold_bars,
            early_exit_loss_pct=params.early_exit_loss_pct,
            slippage_pct=config.slippage_pct,
        )

        gross_pnl = _gross_pnl(
            entry_price=entry_price,
            exit_price=exit_price,
            quantity=quantity,
            side=params.side,
        )
        fees = (entry_price + exit_price) * quantity * config.fee_rate
        pnl = gross_pnl - fees
        equity += pnl
        trade = Trade(
            symbol=symbol,
            side=params.side,
            entry_time=entry_time,
            exit_time=index[exit_index],
            entry_price=entry_price,
            exit_price=exit_price,
            quantity=quantity,
            pnl_usdt=pnl,
            return_pct=pnl / config.initial_equity * 100,
            exit_reason=exit_reason,
            bars_held=exit_index - entry_index,
        )
        trades.append(trade)
        equity_curve.append(equity)
        i = max(exit_index + 1, entry_index + 1)

    return _build_result(
        symbol=symbol,
        params=params,
        start=index[0],
        end=index[-1],
        initial_equity=config.initial_equity,
        final_equity=equity,
        equity_curve=equity_curve,
        trades=trades,
    )


def optimize_strategy(
    frame: pd.DataFrame,
    *,
    base_params: StrategyParams,
    param_grid: ParamGridSpec,
    risk: RiskConfig,
    config: BacktestConfig,
    split_ratio: float = 0.7,
    max_combinations: int | None = None,
    min_train_return_pct: float | None = None,
    min_train_trades: int | None = None,
    min_test_trades: int | None = None,
) -> list[OptimizationResult]:
    """Grid-search params and rank primarily by test return."""

    if not 0 < split_ratio < 1:
        raise ValueError("split_ratio must be between 0 and 1")
    if not param_grid:
        raise ValueError("param_grid must not be empty")

    prepared = _prepare_frame(frame)
    split_at = max(2, min(len(prepared) - 2, int(len(prepared) * split_ratio)))
    train_frame = prepared.iloc[:split_at]
    test_frame = prepared.iloc[split_at:]
    results = []
    combinations = _grid_overrides(param_grid)
    if max_combinations is not None:
        if max_combinations <= 0:
            raise ValueError("max_combinations must be positive when provided")
        combinations = combinations[:max_combinations]

    for overrides in combinations:
        params = replace(base_params, **overrides)
        train = run_backtest(train_frame, params=params, risk=risk, config=config)
        test = run_backtest(test_frame, params=params, risk=risk, config=config)
        result = OptimizationResult(params=params, train=train, test=test)
        if _passes_stability_filters(
            result,
            min_train_return_pct=min_train_return_pct,
            min_train_trades=min_train_trades,
            min_test_trades=min_test_trades,
        ):
            results.append(result)

    return sorted(
        results,
        key=lambda item: (
            item.test.return_pct,
            item.test.max_drawdown_pct,
            item.test.trade_count,
            item.test.win_rate,
        ),
        reverse=True,
    )


def walk_forward_validate(
    frame: pd.DataFrame,
    *,
    params: StrategyParams,
    risk: RiskConfig,
    config: BacktestConfig,
    window_bars: int,
    step_bars: int,
) -> dict[str, Any]:
    """Run the same params over rolling windows to inspect stability."""

    if window_bars < 3:
        raise ValueError("window_bars must be at least 3")
    if step_bars <= 0:
        raise ValueError("step_bars must be positive")

    prepared = _prepare_frame(frame)
    folds = []
    for start in range(0, len(prepared) - window_bars + 1, step_bars):
        window = prepared.iloc[start : start + window_bars]
        result = run_backtest(window, params=params, risk=risk, config=config)
        folds.append(result)

    positive_folds = [fold for fold in folds if fold.return_pct > 0]
    return {
        "fold_count": len(folds),
        "positive_fold_count": len(positive_folds),
        "positive_fold_ratio": len(positive_folds) / len(folds) if folds else 0.0,
        "total_return_pct": sum(fold.return_pct for fold in folds),
        "median_return_pct": _median([fold.return_pct for fold in folds]),
        "worst_return_pct": min((fold.return_pct for fold in folds), default=0.0),
        "max_drawdown_pct": min((fold.max_drawdown_pct for fold in folds), default=0.0),
        "trade_count": sum(fold.trade_count for fold in folds),
        "folds": [fold.to_summary() for fold in folds],
    }


def walk_forward_validate_portfolio(
    frame: pd.DataFrame,
    *,
    strategies: list[StrategyParams],
    risk: RiskConfig,
    config: BacktestConfig,
    window_bars: int,
    step_bars: int,
) -> dict[str, Any]:
    """Run multiple fixed strategies over rolling windows and sum returns per fold."""

    if not strategies:
        raise ValueError("strategies must not be empty")
    if window_bars < 3:
        raise ValueError("window_bars must be at least 3")
    if step_bars <= 0:
        raise ValueError("step_bars must be positive")

    prepared = _prepare_frame(frame)
    folds = []
    for start in range(0, len(prepared) - window_bars + 1, step_bars):
        window = prepared.iloc[start : start + window_bars]
        results = [
            run_backtest(window, params=params, risk=risk, config=config)
            for params in strategies
        ]
        fold_return = sum(result.return_pct for result in results)
        fold_trades = sum(result.trade_count for result in results)
        folds.append(
            {
                "start": window.index[0].isoformat(),
                "end": window.index[-1].isoformat(),
                "return_pct": fold_return,
                "trade_count": fold_trades,
                "max_drawdown_pct": min(
                    (result.max_drawdown_pct for result in results),
                    default=0.0,
                ),
                "strategies": [result.to_summary() for result in results],
            }
        )

    returns = [float(fold["return_pct"]) for fold in folds]
    positive_returns = [value for value in returns if value > 0]
    return {
        "strategy_count": len(strategies),
        "fold_count": len(folds),
        "positive_fold_count": len(positive_returns),
        "positive_fold_ratio": len(positive_returns) / len(folds) if folds else 0.0,
        "total_return_pct": sum(returns),
        "median_return_pct": _median(returns),
        "worst_return_pct": min(returns, default=0.0),
        "max_drawdown_pct": min(
            (float(fold["max_drawdown_pct"]) for fold in folds),
            default=0.0,
        ),
        "trade_count": sum(int(fold["trade_count"]) for fold in folds),
        "folds": folds,
    }


def _prepare_frame(frame: pd.DataFrame) -> pd.DataFrame:
    required = {
        "symbol",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "quote_volume",
        "open_interest_value",
    }
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"market frame missing required columns: {', '.join(sorted(missing))}")
    if len(frame) < 3:
        raise ValueError("market frame must contain at least three bars")
    data = frame.copy()
    data = data.sort_index()
    for column in required.difference({"symbol"}):
        data[column] = pd.to_numeric(data[column], errors="raise")
    if "taker_buy_quote_volume" in data.columns:
        data["taker_buy_quote_volume"] = pd.to_numeric(
            data["taker_buy_quote_volume"], errors="raise"
        )
    return data


def _build_entry_signals(data: pd.DataFrame, params: StrategyParams) -> pd.Series:
    if params.side not in {"long", "short"}:
        raise ValueError("side must be 'long' or 'short'")
    if params.early_exit_loss_pct is not None and params.early_exit_loss_pct < 0:
        raise ValueError("early_exit_loss_pct must be non-negative")

    price_change = data["close"].pct_change(params.momentum_window) * 100
    high_low_range = (data["high"] - data["low"]) / data["close"] * 100
    volatility = high_low_range.rolling(params.volatility_window).mean()
    volume_ratio = data["quote_volume"] / data["quote_volume"].rolling(params.volume_window).mean()
    oi_change = data["open_interest_value"].pct_change(params.oi_window) * 100

    directional_change = price_change if params.side == "long" else -price_change
    return (
        (directional_change >= params.min_price_change_pct)
        & (directional_change <= params.max_price_change_pct)
        & (volatility >= params.min_volatility_pct)
        & _recent_volatility_filter(volatility, params)
        & (volume_ratio >= params.min_volume_ratio)
        & (oi_change >= params.min_oi_change_pct)
        & _directional_efficiency_filter(data, params)
        & _directional_taker_flow_filter(data, params)
        & _trend_filter(data, params)
        & _breakout_filter(data, params)
    ).fillna(False)


def _directional_efficiency_filter(
    data: pd.DataFrame, params: StrategyParams
) -> pd.Series:
    threshold = params.min_directional_efficiency
    if threshold is None:
        return pd.Series(True, index=data.index)
    if not 0 <= threshold <= 1:
        raise ValueError("min_directional_efficiency must be between 0 and 1")

    close = data["close"]
    net_change = close - close.shift(params.momentum_window)
    directional_change = net_change if params.side == "long" else -net_change
    path_length = close.diff().abs().rolling(params.momentum_window).sum()
    efficiency = directional_change / path_length.where(path_length > 0)
    return efficiency >= threshold


def _directional_taker_flow_filter(
    data: pd.DataFrame, params: StrategyParams
) -> pd.Series:
    window = params.taker_flow_window
    if window is None:
        return pd.Series(True, index=data.index)
    if window <= 0:
        raise ValueError("taker_flow_window must be positive")
    threshold = params.min_directional_taker_imbalance
    if not 0 <= threshold <= 1:
        raise ValueError("min_directional_taker_imbalance must be between 0 and 1")
    if "taker_buy_quote_volume" not in data.columns:
        raise ValueError(
            "market frame missing required column for taker flow: "
            "taker_buy_quote_volume"
        )

    total_quote = data["quote_volume"].rolling(window).sum()
    taker_buy_quote = data["taker_buy_quote_volume"].rolling(window).sum()
    imbalance = (2 * taker_buy_quote - total_quote) / total_quote.where(total_quote > 0)
    directional_imbalance = imbalance if params.side == "long" else -imbalance
    return directional_imbalance >= threshold


def _recent_volatility_filter(volatility: pd.Series, params: StrategyParams) -> pd.Series:
    if params.max_recent_volatility_pct is None:
        return pd.Series(True, index=volatility.index)
    if params.max_recent_volatility_pct < 0:
        raise ValueError("max_recent_volatility_pct must be non-negative")
    return volatility <= params.max_recent_volatility_pct


def _trend_filter(data: pd.DataFrame, params: StrategyParams) -> pd.Series:
    if not params.require_trend_up and not params.require_trend_down:
        return pd.Series(True, index=data.index)
    if params.trend_window is None or params.trend_window <= 1:
        raise ValueError("trend_window must be greater than 1 when trend filters are enabled")
    if params.min_trend_distance_pct < 0:
        raise ValueError("min_trend_distance_pct must be non-negative")
    moving_average = data["close"].rolling(params.trend_window).mean()
    distance_pct = (data["close"] - moving_average) / moving_average * 100
    trend_up = (
        (data["close"] > moving_average)
        & (moving_average.diff() > 0)
        & (distance_pct >= params.min_trend_distance_pct)
    )
    trend_down = (
        (data["close"] < moving_average)
        & (moving_average.diff() < 0)
        & ((-distance_pct) >= params.min_trend_distance_pct)
    )
    if params.require_trend_up and params.require_trend_down:
        return trend_up | trend_down
    if params.require_trend_up:
        return trend_up
    return trend_down


def _breakout_filter(data: pd.DataFrame, params: StrategyParams) -> pd.Series:
    if params.breakout_window is None:
        return pd.Series(True, index=data.index)
    if params.breakout_window <= 1:
        raise ValueError("breakout_window must be greater than 1 when breakout filter is enabled")
    if params.min_breakout_pct < 0:
        raise ValueError("min_breakout_pct must be non-negative")

    close = data["close"]
    if params.side == "long":
        prior_high = close.shift(1).rolling(params.breakout_window).max()
        threshold = prior_high * (1 + params.min_breakout_pct / 100)
        return close > threshold
    prior_low = close.shift(1).rolling(params.breakout_window).min()
    threshold = prior_low * (1 - params.min_breakout_pct / 100)
    return close < threshold


def _position_quantity(entry_price: float, risk: RiskConfig) -> float:
    if entry_price <= 0:
        raise ValueError("entry_price must be positive")
    if not 0 < risk.stop_loss_pct < 1:
        raise ValueError("stop_loss_pct must be between 0 and 1")
    quantity = risk.max_loss_usdt / (entry_price * risk.stop_loss_pct)
    if risk.max_notional_usdt is not None:
        quantity = min(quantity, risk.max_notional_usdt / entry_price)
    return quantity


def _find_exit(
    data: pd.DataFrame,
    *,
    entry_index: int,
    entry_price: float,
    side: str,
    stop_price: float,
    take_profit_price: float,
    max_hold_bars: int,
    early_exit_loss_pct: float | None,
    slippage_pct: float,
) -> tuple[int, float, str]:
    if early_exit_loss_pct is not None and early_exit_loss_pct < 0:
        raise ValueError("early_exit_loss_pct must be non-negative")
    last_exit_index = min(len(data) - 1, entry_index + max_hold_bars)
    for index in range(entry_index, last_exit_index + 1):
        low = float(data["low"].iloc[index])
        high = float(data["high"].iloc[index])
        close = float(data["close"].iloc[index])
        if side == "long":
            if low <= stop_price:
                return index, stop_price * (1 - slippage_pct), "stop_loss"
            if high >= take_profit_price:
                return index, take_profit_price * (1 - slippage_pct), "take_profit"
            if (
                early_exit_loss_pct is not None
                and close <= entry_price * (1 - early_exit_loss_pct)
            ):
                return index, close * (1 - slippage_pct), "early_loss_exit"
        else:
            if high >= stop_price:
                return index, stop_price * (1 + slippage_pct), "stop_loss"
            if low <= take_profit_price:
                return index, take_profit_price * (1 + slippage_pct), "take_profit"
            if (
                early_exit_loss_pct is not None
                and close >= entry_price * (1 + early_exit_loss_pct)
            ):
                return index, close * (1 + slippage_pct), "early_loss_exit"

    if side == "long":
        close = float(data["close"].iloc[last_exit_index]) * (1 - slippage_pct)
    else:
        close = float(data["close"].iloc[last_exit_index]) * (1 + slippage_pct)
    return last_exit_index, close, "time_exit"


def _exit_prices(
    entry_price: float,
    *,
    side: str,
    stop_loss_pct: float,
    take_profit_pct: float,
) -> tuple[float, float]:
    if side == "long":
        return entry_price * (1 - stop_loss_pct), entry_price * (1 + take_profit_pct)
    if side == "short":
        return entry_price * (1 + stop_loss_pct), entry_price * (1 - take_profit_pct)
    raise ValueError("side must be 'long' or 'short'")


def _gross_pnl(*, entry_price: float, exit_price: float, quantity: float, side: str) -> float:
    if side == "long":
        return (exit_price - entry_price) * quantity
    if side == "short":
        return (entry_price - exit_price) * quantity
    raise ValueError("side must be 'long' or 'short'")


def _build_result(
    *,
    symbol: str,
    params: StrategyParams,
    start: pd.Timestamp,
    end: pd.Timestamp,
    initial_equity: float,
    final_equity: float,
    equity_curve: list[float],
    trades: list[Trade],
) -> BacktestResult:
    return_pct = (final_equity - initial_equity) / initial_equity * 100
    max_drawdown_pct = _max_drawdown_pct(equity_curve)
    wins = [trade for trade in trades if trade.pnl_usdt > 0]
    losses = [trade for trade in trades if trade.pnl_usdt < 0]
    gross_profit = sum(trade.pnl_usdt for trade in wins)
    gross_loss = abs(sum(trade.pnl_usdt for trade in losses))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
    win_rate = len(wins) / len(trades) * 100 if trades else 0.0
    return BacktestResult(
        symbol=symbol,
        params=params,
        start=start,
        end=end,
        initial_equity=initial_equity,
        final_equity=final_equity,
        return_pct=return_pct,
        max_drawdown_pct=max_drawdown_pct,
        trade_count=len(trades),
        win_rate=win_rate,
        profit_factor=profit_factor,
        trades=trades,
    )


def _max_drawdown_pct(equity_curve: list[float]) -> float:
    peak = equity_curve[0]
    max_drawdown = 0.0
    for value in equity_curve:
        peak = max(peak, value)
        drawdown = (value - peak) / peak * 100
        max_drawdown = min(max_drawdown, drawdown)
    return max_drawdown


def _grid_overrides(param_grid: ParamGridSpec) -> list[dict[str, Any]]:
    if isinstance(param_grid, list):
        grouped_overrides = [_grid_overrides(grid) for grid in param_grid]
        return [
            overrides
            for index in range(max((len(group) for group in grouped_overrides), default=0))
            for group in grouped_overrides
            if index < len(group)
            for overrides in [group[index]]
        ]
    keys = list(param_grid)
    values = [param_grid[key] for key in keys]
    return [dict(zip(keys, combo, strict=True)) for combo in product(*values)]


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _passes_stability_filters(
    result: OptimizationResult,
    *,
    min_train_return_pct: float | None,
    min_train_trades: int | None,
    min_test_trades: int | None,
) -> bool:
    if min_train_return_pct is not None and result.train.return_pct < min_train_return_pct:
        return False
    if min_train_trades is not None and result.train.trade_count < min_train_trades:
        return False
    if min_test_trades is not None and result.test.trade_count < min_test_trades:
        return False
    return True
