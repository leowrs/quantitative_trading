import pandas as pd
import pytest

from quantitative_trading.lana.backtest import (
    BacktestConfig,
    StrategyParams,
    optimize_strategy,
    run_backtest,
    walk_forward_validate,
    walk_forward_validate_portfolio,
)
from quantitative_trading.lana.models import RiskConfig


def test_run_backtest_enters_next_bar_and_reports_return() -> None:
    frame = _make_trending_frame()
    params = StrategyParams(
        momentum_window=2,
        volatility_window=2,
        volume_window=2,
        oi_window=2,
        min_price_change_pct=1.0,
        max_price_change_pct=15.0,
        min_volatility_pct=0.1,
        min_oi_change_pct=1.0,
        min_volume_ratio=1.0,
        max_hold_bars=5,
    )

    result = run_backtest(
        frame,
        params=params,
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03, take_profit_pct=0.06),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert result.symbol == "SYNTH/USDT"
    assert result.trade_count >= 1
    assert result.return_pct > 0
    assert result.trades[0].entry_time == frame.index[3]


def test_run_backtest_limits_loss_when_stop_is_hit() -> None:
    frame = _make_trending_frame()
    frame.loc[frame.index[3], "open"] = 105
    frame.loc[frame.index[3], "high"] = 106
    frame.loc[frame.index[3], "low"] = 100
    frame.loc[frame.index[3], "close"] = 101
    params = StrategyParams(
        momentum_window=2,
        volatility_window=2,
        volume_window=2,
        oi_window=2,
        min_price_change_pct=1.0,
        max_price_change_pct=15.0,
        min_volatility_pct=0.1,
        min_oi_change_pct=1.0,
        min_volume_ratio=1.0,
        max_hold_bars=5,
    )

    result = run_backtest(
        frame,
        params=params,
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03, take_profit_pct=0.06),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert result.trades[0].exit_reason == "stop_loss"
    assert result.trades[0].pnl_usdt >= -100.01


def test_run_backtest_can_exit_losing_trade_before_time_exit() -> None:
    frame = _make_slow_fade_after_entry_frame()
    common = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 1.0,
        "max_price_change_pct": 15.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "max_hold_bars": 8,
    }

    baseline = run_backtest(
        frame,
        params=StrategyParams(**common),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.05, take_profit_pct=0.08),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    early = run_backtest(
        frame,
        params=StrategyParams(**common, early_exit_loss_pct=0.01),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.05, take_profit_pct=0.08),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert baseline.trades[0].exit_reason == "time_exit"
    assert early.trades[0].exit_reason == "early_loss_exit"
    assert early.trades[0].bars_held < baseline.trades[0].bars_held
    assert early.trades[0].pnl_usdt > baseline.trades[0].pnl_usdt


def test_optimize_strategy_sorts_by_test_return_before_win_rate() -> None:
    frame = _make_trending_frame(length=80)
    base = StrategyParams(
        momentum_window=2,
        volatility_window=2,
        volume_window=2,
        oi_window=2,
        min_price_change_pct=1.0,
        max_price_change_pct=20.0,
        min_volatility_pct=0.1,
        min_oi_change_pct=1.0,
        min_volume_ratio=1.0,
        take_profit_pct=0.05,
    )

    results = optimize_strategy(
        frame,
        base_params=base,
        param_grid={"take_profit_pct": [0.02, 0.08]},
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        split_ratio=0.6,
    )

    assert len(results) == 2
    assert results[0].test.return_pct >= results[1].test.return_pct


def test_optimize_strategy_can_limit_combination_count() -> None:
    frame = _make_trending_frame(length=80)

    results = optimize_strategy(
        frame,
        base_params=StrategyParams(),
        param_grid={
            "momentum_window": [2, 4, 8],
            "oi_window": [2, 4, 8],
            "take_profit_pct": [0.03, 0.06],
        },
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        split_ratio=0.6,
        max_combinations=4,
    )

    assert len(results) == 4


def test_optimize_strategy_interleaves_grouped_grid_when_limited() -> None:
    frame = _make_trending_frame(length=80)

    results = optimize_strategy(
        frame,
        base_params=StrategyParams(
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
            take_profit_pct=0.05,
        ),
        param_grid=[
            {"side": ["long"], "take_profit_pct": [0.02, 0.04, 0.06]},
            {"side": ["short"], "take_profit_pct": [0.02, 0.04, 0.06]},
        ],
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        split_ratio=0.6,
        max_combinations=2,
        min_train_return_pct=-999,
    )

    assert len(results) == 2
    assert {result.params.side for result in results} == {"long", "short"}


def test_optimize_strategy_can_filter_unstable_train_results() -> None:
    frame = _make_trending_frame(length=80)

    results = optimize_strategy(
        frame,
        base_params=StrategyParams(),
        param_grid={
            "momentum_window": [2, 4],
            "oi_window": [2],
            "take_profit_pct": [0.03],
        },
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        split_ratio=0.6,
        min_train_return_pct=0.01,
        min_train_trades=1,
    )

    assert results
    assert all(result.train.return_pct >= 0.01 for result in results)
    assert all(result.train.trade_count >= 1 for result in results)


def test_walk_forward_validate_reports_multiple_folds() -> None:
    frame = _make_trending_frame(length=120)

    validation = walk_forward_validate(
        frame,
        params=StrategyParams(
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        window_bars=40,
        step_bars=20,
    )

    assert validation["fold_count"] >= 4
    assert validation["positive_fold_count"] == validation["fold_count"]
    assert validation["total_return_pct"] > 0


def test_walk_forward_validate_portfolio_combines_strategy_returns() -> None:
    frame = _make_trending_frame(length=120)
    long_params = StrategyParams(
        momentum_window=2,
        volatility_window=2,
        volume_window=2,
        oi_window=2,
        min_price_change_pct=1.0,
        max_price_change_pct=20.0,
        min_volatility_pct=0.1,
        min_oi_change_pct=1.0,
        min_volume_ratio=1.0,
    )
    inactive_short_params = StrategyParams(
        side="short",
        momentum_window=2,
        volatility_window=2,
        volume_window=2,
        oi_window=2,
        min_price_change_pct=99.0,
        max_price_change_pct=120.0,
        min_volatility_pct=0.1,
        min_oi_change_pct=1.0,
        min_volume_ratio=1.0,
    )

    validation = walk_forward_validate_portfolio(
        frame,
        strategies=[long_params, inactive_short_params],
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        window_bars=40,
        step_bars=20,
    )

    assert validation["strategy_count"] == 2
    assert validation["fold_count"] >= 4
    assert validation["positive_fold_count"] == validation["fold_count"]
    assert validation["total_return_pct"] > 0


def test_run_backtest_can_filter_against_downtrend_regime() -> None:
    frame = _make_downtrend_with_bounce_frame()
    common = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 1.0,
        "max_price_change_pct": 20.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
    }

    unfiltered = run_backtest(
        frame,
        params=StrategyParams(**common),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    filtered = run_backtest(
        frame,
        params=StrategyParams(**common, trend_window=8, require_trend_up=True),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert unfiltered.trade_count > 0
    assert filtered.trade_count == 0


def test_run_backtest_can_require_minimum_trend_distance() -> None:
    frame = _make_shallow_uptrend_frame()
    common = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 0.2,
        "max_price_change_pct": 15.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "trend_window": 8,
        "require_trend_up": True,
        "max_hold_bars": 5,
    }

    loose = run_backtest(
        frame,
        params=StrategyParams(**common, min_trend_distance_pct=0.1),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    strict = run_backtest(
        frame,
        params=StrategyParams(**common, min_trend_distance_pct=5.0),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert loose.trade_count > 0
    assert strict.trade_count == 0


def test_run_backtest_can_require_long_breakout_confirmation() -> None:
    frame = _make_failed_bounce_frame()
    common = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 3.0,
        "max_price_change_pct": 20.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "max_hold_bars": 5,
    }

    unfiltered = run_backtest(
        frame,
        params=StrategyParams(**common),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    filtered = run_backtest(
        frame,
        params=StrategyParams(**common, breakout_window=8),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert unfiltered.trade_count > 0
    assert filtered.trade_count == 0


def test_run_backtest_can_filter_overheated_recent_volatility() -> None:
    frame = _make_trending_frame()
    common = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 1.0,
        "max_price_change_pct": 15.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "max_hold_bars": 5,
    }

    unfiltered = run_backtest(
        frame,
        params=StrategyParams(**common),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    filtered = run_backtest(
        frame,
        params=StrategyParams(**common, max_recent_volatility_pct=2.0),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert unfiltered.trade_count > 0
    assert filtered.trade_count == 0


def test_run_backtest_can_filter_choppy_directional_momentum() -> None:
    frame = _make_choppy_upward_frame()
    common = {
        "momentum_window": 4,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 1.0,
        "max_price_change_pct": 20.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "max_hold_bars": 3,
    }

    unfiltered = run_backtest(
        frame,
        params=StrategyParams(**common),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    filtered = run_backtest(
        frame,
        params=StrategyParams(**common, min_directional_efficiency=0.6),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert unfiltered.trade_count > 0
    assert filtered.trade_count == 0


def test_run_backtest_can_require_directional_taker_flow() -> None:
    frame = _make_trending_frame()
    frame["taker_buy_quote_volume"] = frame["quote_volume"] * 0.2
    common = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 1.0,
        "max_price_change_pct": 15.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "max_hold_bars": 5,
    }

    unfiltered = run_backtest(
        frame,
        params=StrategyParams(**common),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )
    filtered = run_backtest(
        frame,
        params=StrategyParams(
            **common,
            taker_flow_window=2,
            min_directional_taker_imbalance=0.1,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert unfiltered.trade_count > 0
    assert filtered.trade_count == 0


def test_run_backtest_accepts_sell_imbalance_for_short_signal() -> None:
    frame = _make_short_trending_frame()
    frame["taker_buy_quote_volume"] = frame["quote_volume"] * 0.2

    result = run_backtest(
        frame,
        params=StrategyParams(
            side="short",
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
            taker_flow_window=2,
            min_directional_taker_imbalance=0.1,
            max_hold_bars=5,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert result.trade_count > 0
    assert result.return_pct > 0


def test_run_backtest_requires_taker_data_when_flow_filter_is_enabled() -> None:
    with pytest.raises(ValueError, match="taker_buy_quote_volume"):
        run_backtest(
            _make_trending_frame(),
            params=StrategyParams(taker_flow_window=4),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000),
        )


def test_run_backtest_allows_confirmed_long_breakout() -> None:
    frame = _make_trending_frame(length=30)

    result = run_backtest(
        frame,
        params=StrategyParams(
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
            breakout_window=3,
            max_hold_bars=5,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert result.trade_count >= 1
    assert result.return_pct > 0


def test_run_backtest_allows_confirmed_short_breakout() -> None:
    frame = _make_short_trending_frame(length=30)

    result = run_backtest(
        frame,
        params=StrategyParams(
            side="short",
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
            breakout_window=3,
            trend_window=4,
            require_trend_down=True,
            max_hold_bars=5,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert result.trade_count >= 1
    assert result.return_pct > 0
    assert result.trades[0].side == "short"


def test_run_backtest_rejects_invalid_breakout_window() -> None:
    frame = _make_trending_frame(length=30)

    with pytest.raises(ValueError, match="breakout_window must be greater than 1"):
        run_backtest(
            frame,
            params=StrategyParams(breakout_window=1),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        )


def test_run_backtest_rejects_negative_min_breakout_pct() -> None:
    frame = _make_trending_frame(length=30)

    with pytest.raises(ValueError, match="min_breakout_pct must be non-negative"):
        run_backtest(
            frame,
            params=StrategyParams(breakout_window=3, min_breakout_pct=-0.1),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        )


def test_run_backtest_rejects_negative_min_trend_distance_pct() -> None:
    frame = _make_trending_frame(length=30)

    with pytest.raises(ValueError, match="min_trend_distance_pct must be non-negative"):
        run_backtest(
            frame,
            params=StrategyParams(
                trend_window=4,
                require_trend_up=True,
                min_trend_distance_pct=-0.1,
            ),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        )


def test_run_backtest_rejects_negative_early_exit_loss_pct() -> None:
    frame = _make_trending_frame(length=30)

    with pytest.raises(ValueError, match="early_exit_loss_pct must be non-negative"):
        run_backtest(
            frame,
            params=StrategyParams(early_exit_loss_pct=-0.1),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        )


def test_run_backtest_rejects_negative_max_recent_volatility_pct() -> None:
    frame = _make_trending_frame(length=30)

    with pytest.raises(ValueError, match="max_recent_volatility_pct must be non-negative"):
        run_backtest(
            frame,
            params=StrategyParams(max_recent_volatility_pct=-0.1),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        )


@pytest.mark.parametrize("threshold", [-0.1, 1.1])
def test_run_backtest_rejects_invalid_directional_efficiency(threshold: float) -> None:
    frame = _make_trending_frame(length=30)

    with pytest.raises(ValueError, match="min_directional_efficiency must be between 0 and 1"):
        run_backtest(
            frame,
            params=StrategyParams(min_directional_efficiency=threshold),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
        )


@pytest.mark.parametrize(
    ("window", "threshold", "message"),
    [
        (0, 0.1, "taker_flow_window must be positive"),
        (2, -0.1, "min_directional_taker_imbalance must be between 0 and 1"),
        (2, 1.1, "min_directional_taker_imbalance must be between 0 and 1"),
    ],
)
def test_run_backtest_rejects_invalid_taker_flow_params(
    window: int, threshold: float, message: str
) -> None:
    frame = _make_trending_frame()
    frame["taker_buy_quote_volume"] = frame["quote_volume"] * 0.6

    with pytest.raises(ValueError, match=message):
        run_backtest(
            frame,
            params=StrategyParams(
                taker_flow_window=window,
                min_directional_taker_imbalance=threshold,
            ),
            risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
            config=BacktestConfig(initial_equity=10_000),
        )


def test_run_backtest_supports_short_side_in_downtrend() -> None:
    frame = _make_short_trending_frame()

    result = run_backtest(
        frame,
        params=StrategyParams(
            side="short",
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
            trend_window=4,
            require_trend_down=True,
            max_hold_bars=5,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03, take_profit_pct=0.06),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.0),
    )

    assert result.trade_count >= 1
    assert result.return_pct > 0
    assert result.trades[0].side == "short"


def test_run_backtest_applies_adverse_slippage_to_short_entry() -> None:
    frame = _make_short_trending_frame()
    result = run_backtest(
        frame,
        params=StrategyParams(
            side="short",
            momentum_window=2,
            volatility_window=2,
            volume_window=2,
            oi_window=2,
            min_price_change_pct=1.0,
            max_price_change_pct=20.0,
            min_volatility_pct=0.1,
            min_oi_change_pct=1.0,
            min_volume_ratio=1.0,
            max_hold_bars=5,
        ),
        risk=RiskConfig(max_loss_usdt=100, stop_loss_pct=0.03),
        config=BacktestConfig(initial_equity=10_000, fee_rate=0.0, slippage_pct=0.01),
    )

    first_trade = result.trades[0]
    raw_entry_open = float(frame.loc[first_trade.entry_time, "open"])
    assert first_trade.entry_price == pytest.approx(raw_entry_open * 0.99)


def _make_trending_frame(length: int = 18) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100 + i * 1.5 for i in range(length)]
    frame = pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.03 for price in close],
            "low": [price * 0.99 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )
    return frame


def _make_slow_fade_after_entry_frame(length: int = 20) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100.0 for _ in range(length)]
    close[1] = 101.0
    close[2] = 103.0
    for i in range(3, length):
        close[i] = 103.0 - (i - 2) * 0.35
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.005 for price in close],
            "low": [price * 0.995 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )


def _make_downtrend_with_bounce_frame(length: int = 24) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [120 - i * 1.2 for i in range(length)]
    close[10] = close[9] * 1.04
    close[11] = close[10] * 1.02
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.03 for price in close],
            "low": [price * 0.99 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )


def _make_shallow_uptrend_frame(length: int = 30) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100 + i * 0.35 for i in range(length)]
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.01 for price in close],
            "low": [price * 0.99 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )


def _make_failed_bounce_frame(length: int = 30) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100.0 for _ in range(length)]
    close[5] = 112.0
    close[12] = 104.0
    close[13] = 105.0
    close[14] = 104.5
    close[15] = 104.0
    close[16] = 103.5
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.01 for price in close],
            "low": [price * 0.99 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )


def _make_short_trending_frame(length: int = 18) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [120 - i * 1.5 for i in range(length)]
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.01 for price in close],
            "low": [price * 0.97 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )


def _make_choppy_upward_frame(length: int = 24) -> pd.DataFrame:
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100 + (i // 2) * 2 + (3 if i % 2 else 0) for i in range(length)]
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.02 for price in close],
            "low": [price * 0.98 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )
