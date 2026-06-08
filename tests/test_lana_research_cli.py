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
