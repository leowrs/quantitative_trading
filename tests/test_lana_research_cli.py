import json
from pathlib import Path

import pandas as pd

from quantitative_trading.lana import research_cli


def test_research_cli_returns_optimization_report(monkeypatch, capsys) -> None:
    frame = _market_frame_for_cli()

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        return frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)

    exit_code = research_cli.main(
        [
            "optimize",
            "--symbol",
            "SYNTH/USDT:USDT",
            "--days",
            "1",
            "--min-bars",
            "10",
            "--top",
            "1",
            "--max-combinations",
            "2",
            "--min-train-return-pct",
            "-999",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["symbol"] == "SYNTH/USDT:USDT"
    assert report["ranking_metric"].startswith("test.return_pct")
    assert len(report["top"]) == 1


def test_research_cli_accepts_grouped_optimization_grid(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    frame = _market_frame_for_cli()
    grid_path = tmp_path / "grid.json"
    grid_path.write_text(
        json.dumps(
            [
                {
                    "side": ["long"],
                    "require_trend_up": [True],
                    "require_trend_down": [False],
                    "trend_window": [8],
                    "momentum_window": [2],
                },
                {
                    "side": ["short"],
                    "require_trend_up": [False],
                    "require_trend_down": [True],
                    "trend_window": [8],
                    "momentum_window": [4],
                },
            ]
        ),
        encoding="utf-8",
    )

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        return frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)

    exit_code = research_cli.main(
        [
            "optimize",
            "--symbol",
            "SYNTH/USDT:USDT",
            "--days",
            "1",
            "--min-bars",
            "10",
            "--top",
            "10",
            "--grid-json",
            str(grid_path),
            "--min-train-return-pct",
            "-999",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["grid_combinations_requested"] == 2
    optimized_params = [item["params"] for item in report["top"]]
    assert {item["side"] for item in optimized_params} <= {"long", "short"}
    assert all(
        (item["side"] == "long" and item["require_trend_up"])
        or (item["side"] == "short" and item["require_trend_down"])
        for item in optimized_params
    )


def test_research_cli_returns_walk_forward_validation(monkeypatch, tmp_path: Path, capsys) -> None:
    frame = _market_frame_for_cli()
    params_path = tmp_path / "params.json"
    params_path.write_text(
        json.dumps(
            {
                "momentum_window": 2,
                "volatility_window": 2,
                "volume_window": 2,
                "oi_window": 2,
                "min_price_change_pct": 1.0,
                "max_price_change_pct": 20.0,
                "min_volatility_pct": 0.1,
                "min_oi_change_pct": 1.0,
                "min_volume_ratio": 1.0,
                "max_hold_bars": 8,
                "take_profit_pct": 0.03,
            }
        ),
        encoding="utf-8",
    )

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        return frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)

    exit_code = research_cli.main(
        [
            "validate",
            "--symbol",
            "SYNTH/USDT:USDT",
            "--params-json",
            str(params_path),
            "--window-bars",
            "30",
            "--step-bars",
            "15",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["walk_forward"]["fold_count"] > 1
    assert report["walk_forward"]["total_return_pct"] > 0


def test_research_cli_returns_portfolio_validation(monkeypatch, tmp_path: Path, capsys) -> None:
    frame = _market_frame_for_cli()
    params_path = tmp_path / "params.json"
    params_path.write_text(
        json.dumps(
            {
                "momentum_window": 2,
                "volatility_window": 2,
                "volume_window": 2,
                "oi_window": 2,
                "min_price_change_pct": 1.0,
                "max_price_change_pct": 20.0,
                "min_volatility_pct": 0.1,
                "min_oi_change_pct": 1.0,
                "min_volume_ratio": 1.0,
                "max_hold_bars": 8,
                "take_profit_pct": 0.03,
            }
        ),
        encoding="utf-8",
    )

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        return frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)

    exit_code = research_cli.main(
        [
            "validate-portfolio",
            "--symbol",
            "SYNTH/USDT:USDT",
            "--params-json",
            str(params_path),
            str(params_path),
            "--window-bars",
            "30",
            "--step-bars",
            "15",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["walk_forward"]["strategy_count"] == 2
    assert report["walk_forward"]["fold_count"] > 1


def test_research_cli_returns_multi_symbol_validation(monkeypatch, tmp_path: Path, capsys) -> None:
    frame = _market_frame_for_cli()
    params_path = tmp_path / "params.json"
    params_path.write_text(
        json.dumps(
            {
                "momentum_window": 2,
                "volatility_window": 2,
                "volume_window": 2,
                "oi_window": 2,
                "min_price_change_pct": 1.0,
                "max_price_change_pct": 20.0,
                "min_volatility_pct": 0.1,
                "min_oi_change_pct": 1.0,
                "min_volume_ratio": 1.0,
                "max_hold_bars": 8,
                "take_profit_pct": 0.03,
            }
        ),
        encoding="utf-8",
    )

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = frame.copy()
        next_frame["symbol"] = symbol
        return next_frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)

    exit_code = research_cli.main(
        [
            "validate-multi-symbol",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--params-json",
            str(params_path),
            "--window-bars",
            "30",
            "--step-bars",
            "15",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["walk_forward"]["symbol_count"] == 2
    assert report["walk_forward"]["fold_count"] > 1
    assert report["subset_rankings"][0]["symbols"]


def test_research_cli_filters_multi_symbol_validation(monkeypatch, tmp_path: Path, capsys) -> None:
    params_path = _write_params(tmp_path)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        symbol = str(frame["symbol"].iloc[0])
        if symbol == "AAA/USDT:USDT":
            return _portfolio_validation_summary([2.0, 1.5], [1, 1])
        return _portfolio_validation_summary([-1.0, 0.2], [1, 0])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-symbol",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--params-json",
            str(params_path),
            "--window-bars",
            "30",
            "--step-bars",
            "15",
            "--min-symbol-total-return-pct",
            "0",
            "--min-symbol-positive-fold-ratio",
            "0.5",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["input_symbols"] == ["AAA/USDT:USDT", "BBB/USDT:USDT"]
    assert report["symbols"] == ["AAA/USDT:USDT"]
    assert report["walk_forward"]["symbol_count"] == 1
    assert report["symbols_detail"][0]["symbol"] == "AAA/USDT:USDT"
    assert report["excluded_symbols"][0]["symbol"] == "BBB/USDT:USDT"


def test_research_cli_supports_symbol_specific_params(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    default_params_path = _write_params(tmp_path, name="default.json", min_price_change_pct=1.0)
    symbol_params_path = _write_params(tmp_path, name="bbb.json", min_price_change_pct=5.0)
    seen_price_thresholds: dict[str, list[float]] = {}

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        symbol = str(frame["symbol"].iloc[0])
        seen_price_thresholds[symbol] = [
            params.min_price_change_pct for params in kwargs["strategies"]
        ]
        return _portfolio_validation_summary([1.0, 1.0], [1, 1])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-symbol",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--params-json",
            str(default_params_path),
            "--symbol-params-json",
            f"BBB/USDT:USDT={symbol_params_path}",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert seen_price_thresholds == {
        "AAA/USDT:USDT": [1.0],
        "BBB/USDT:USDT": [5.0],
    }
    assert report["symbol_params"]["AAA/USDT:USDT"][0]["min_price_change_pct"] == 1.0
    assert report["symbol_params"]["BBB/USDT:USDT"][0]["min_price_change_pct"] == 5.0


def test_research_cli_returns_multi_period_validation(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        symbol = str(frame["symbol"].iloc[0])
        if symbol == "AAA/USDT:USDT":
            return _portfolio_validation_summary([2.0, 1.0], [1, 1])
        return _portfolio_validation_summary([-1.0, 0.5], [1, 1])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--interval",
            "15m",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-01T00:00:00Z:2026-01-02T00:00:00Z",
            "--period",
            "2026-01-02T00:00:00Z:2026-01-03T00:00:00Z",
            "--window-bars",
            "30",
            "--step-bars",
            "15",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["period_count"] == 2
    assert report["summary"]["period_count"] == 2
    assert report["summary"]["positive_period_count"] == 2
    assert report["summary"]["negative_period_count"] == 0
    assert report["summary"]["zero_trade_period_count"] == 0
    assert report["summary"]["nonzero_period_count"] == 2
    assert report["summary"]["positive_nonzero_period_ratio"] == 1.0
    assert report["summary"]["fold_count"] == 4
    assert report["summary"]["total_return_pct"] == 5.0
    assert report["periods"][0]["walk_forward"]["total_return_pct"] == 2.5
    assert report["subset_rankings"][0]["symbols"] == ["AAA/USDT:USDT"]
    assert report["subset_rankings"][0]["period_count"] == 2
    assert report["subset_rankings"][0]["positive_period_count"] == 2
    assert report["subset_rankings"][0]["negative_period_count"] == 0
    assert report["subset_rankings"][0]["total_return_pct"] == 6.0
    assert report["subset_rankings"][0]["positive_fold_count"] == 4
    assert report["subset_rankings"][0]["fold_count"] == 4
    assert report["subset_rankings"][1]["symbols"] == ["AAA/USDT:USDT", "BBB/USDT:USDT"]
    assert report["subset_rankings"][1]["total_return_pct"] == 5.0


def test_research_cli_counts_missing_multi_period_subsets(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)
    first_period_start_ms = int(pd.Timestamp("2026-01-01T00:00:00Z").timestamp() * 1000)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        next_frame["period_start_ms"] = start_ms
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        symbol = str(frame["symbol"].iloc[0])
        period_start_ms = int(frame["period_start_ms"].iloc[0])
        if symbol == "BBB/USDT:USDT" and period_start_ms == first_period_start_ms:
            return _portfolio_validation_summary([-2.0, -1.0], [1, 1])
        if symbol == "BBB/USDT:USDT":
            return _portfolio_validation_summary([3.0, 3.0], [1, 1])
        return _portfolio_validation_summary([1.0, 1.0], [1, 1])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-01T00:00:00Z:2026-01-02T00:00:00Z",
            "--period",
            "2026-01-02T00:00:00Z:2026-01-03T00:00:00Z",
            "--window-bars",
            "30",
            "--step-bars",
            "15",
            "--min-symbol-total-return-pct",
            "0",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    rankings = {tuple(item["symbols"]): item for item in report["subset_rankings"]}

    bbb = rankings[("BBB/USDT:USDT",)]
    assert bbb["period_count"] == 2
    assert bbb["observed_period_count"] == 1
    assert bbb["missing_period_count"] == 1
    assert bbb["positive_period_count"] == 1
    assert bbb["negative_period_count"] == 0
    assert bbb["positive_period_ratio"] == 0.5
    assert bbb["fold_count"] == 4
    assert bbb["observed_fold_count"] == 2
    assert bbb["missing_fold_count"] == 2
    assert bbb["positive_fold_ratio"] == 0.5
    assert bbb["median_return_pct"] == 3.0
    assert bbb["worst_return_pct"] == 0.0


def test_research_cli_reports_stability_adjusted_multi_period_rankings(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)
    first_period_start_ms = int(pd.Timestamp("2026-01-01T00:00:00Z").timestamp() * 1000)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        next_frame["period_start_ms"] = start_ms
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        symbol = str(frame["symbol"].iloc[0])
        period_start_ms = int(frame["period_start_ms"].iloc[0])
        if symbol == "AAA/USDT:USDT":
            return _portfolio_validation_summary([2.0], [1])
        if period_start_ms == first_period_start_ms:
            return _portfolio_validation_summary([-3.0], [1])
        return _portfolio_validation_summary([8.0], [1])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-01T00:00:00Z:2026-01-02T00:00:00Z",
            "--period",
            "2026-01-02T00:00:00Z:2026-01-03T00:00:00Z",
            "--window-bars",
            "30",
            "--step-bars",
            "15",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["subset_rankings"][0]["symbols"] == ["AAA/USDT:USDT", "BBB/USDT:USDT"]

    risk_adjusted = report["risk_adjusted_subset_rankings"]
    assert risk_adjusted[0]["symbols"] == ["AAA/USDT:USDT"]
    assert risk_adjusted[0]["negative_period_count"] == 0
    assert risk_adjusted[0]["stability_adjusted_return_pct"] == 4.0
    assert risk_adjusted[1]["symbols"] == ["AAA/USDT:USDT", "BBB/USDT:USDT"]
    assert risk_adjusted[1]["negative_period_count"] == 1
    assert risk_adjusted[1]["stability_adjusted_return_pct"] == 3.5


def test_research_cli_reports_zero_trade_multi_periods(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)
    first_period_start_ms = int(pd.Timestamp("2026-01-01T00:00:00Z").timestamp() * 1000)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["period_start_ms"] = start_ms
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        period_start_ms = int(frame["period_start_ms"].iloc[0])
        if period_start_ms == first_period_start_ms:
            return _portfolio_validation_summary([0.0], [0])
        return _portfolio_validation_summary([1.0], [1])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-01T00:00:00Z:2026-01-02T00:00:00Z",
            "--period",
            "2026-01-02T00:00:00Z:2026-01-03T00:00:00Z",
            "--window-bars",
            "30",
            "--step-bars",
            "15",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["summary"]["period_count"] == 2
    assert report["summary"]["positive_period_count"] == 1
    assert report["summary"]["negative_period_count"] == 0
    assert report["summary"]["zero_trade_period_count"] == 1
    assert report["summary"]["nonzero_period_count"] == 1
    assert report["summary"]["positive_nonzero_period_ratio"] == 1.0
    top_subset = report["subset_rankings"][0]
    assert top_subset["zero_trade_period_count"] == 1
    assert top_subset["negative_period_count"] == 0
    assert top_subset["nonzero_period_count"] == 1
    assert top_subset["positive_nonzero_period_ratio"] == 1.0


def test_research_cli_rejects_invalid_multi_period_window(tmp_path: Path, capsys) -> None:
    params_path = _write_params(tmp_path)

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-02T00:00:00Z:2026-01-01T00:00:00Z",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "period start must be before period end" in captured.err


def test_research_cli_accepts_date_only_multi_period_window(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        return next_frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        lambda frame, **kwargs: _portfolio_validation_summary([1.0], [1]),
    )

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-01:2026-01-02",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["periods"][0]["start"] == "2026-01-01T00:00:00+00:00"
    assert report["periods"][0]["end"] == "2026-01-02T00:00:00+00:00"


def test_research_cli_accepts_offset_aware_multi_period_window(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        return next_frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        lambda frame, **kwargs: _portfolio_validation_summary([1.0], [1]),
    )

    exit_code = research_cli.main(
        [
            "validate-multi-period",
            "--symbols",
            "AAA/USDT:USDT",
            "--params-json",
            str(params_path),
            "--period",
            "2026-01-01T08:00:00+08:00:2026-01-02T08:00:00+08:00",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["periods"][0]["start"] == "2026-01-01T00:00:00+00:00"
    assert report["periods"][0]["end"] == "2026-01-02T00:00:00+00:00"


def test_research_cli_rejects_unknown_symbol_specific_params(
    tmp_path: Path,
    capsys,
) -> None:
    default_params_path = _write_params(tmp_path, name="default.json")
    symbol_params_path = _write_params(tmp_path, name="unknown.json")

    exit_code = research_cli.main(
        [
            "validate-multi-symbol",
            "--symbols",
            "AAA/USDT:USDT",
            "--params-json",
            str(default_params_path),
            "--symbol-params-json",
            f"BBB/USDT:USDT={symbol_params_path}",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "unknown symbol params override" in captured.err


def test_research_cli_errors_when_symbol_filters_remove_all(
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    params_path = _write_params(tmp_path)

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        next_frame = _market_frame_for_cli()
        next_frame["symbol"] = symbol
        return next_frame

    def fake_walk_forward_validate_portfolio(frame, **kwargs):
        return _portfolio_validation_summary([-1.0, 0.0], [1, 0])

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)
    monkeypatch.setattr(
        research_cli,
        "walk_forward_validate_portfolio",
        fake_walk_forward_validate_portfolio,
    )

    exit_code = research_cli.main(
        [
            "validate-multi-symbol",
            "--symbols",
            "AAA/USDT:USDT",
            "BBB/USDT:USDT",
            "--params-json",
            str(params_path),
            "--min-symbol-total-return-pct",
            "0",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "all symbols were filtered out" in captured.err


def _write_params(tmp_path: Path, name: str = "params.json", **overrides: object) -> Path:
    params_path = tmp_path / name
    payload = {
        "momentum_window": 2,
        "volatility_window": 2,
        "volume_window": 2,
        "oi_window": 2,
        "min_price_change_pct": 1.0,
        "max_price_change_pct": 20.0,
        "min_volatility_pct": 0.1,
        "min_oi_change_pct": 1.0,
        "min_volume_ratio": 1.0,
        "max_hold_bars": 8,
        "take_profit_pct": 0.03,
    }
    payload.update(overrides)
    params_path.write_text(
        json.dumps(payload),
        encoding="utf-8",
    )
    return params_path


def _portfolio_validation_summary(
    returns: list[float],
    trade_counts: list[int],
) -> dict[str, object]:
    positives = [value for value in returns if value > 0]
    return {
        "strategy_count": 1,
        "fold_count": len(returns),
        "positive_fold_count": len(positives),
        "positive_fold_ratio": len(positives) / len(returns),
        "total_return_pct": sum(returns),
        "median_return_pct": sum(returns) / len(returns),
        "worst_return_pct": min(returns),
        "max_drawdown_pct": min(min(returns), 0.0),
        "trade_count": sum(trade_counts),
        "folds": [
            {"return_pct": return_pct, "trade_count": trade_count}
            for return_pct, trade_count in zip(returns, trade_counts, strict=True)
        ],
    }


def _market_frame_for_cli():
    length = 80
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100 + i * 1.5 for i in range(length)]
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
