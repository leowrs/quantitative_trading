from quantitative_trading.lana.freqtrade_bridge import build_config_patch, build_pair_whitelist
from quantitative_trading.lana.models import LayerResult, Signal


def test_build_pair_whitelist_formats_binance_futures_pairs() -> None:
    signals = [
        Signal(
            symbol="HIGH/USDT",
            total_score=3.0,
            layers={"social": LayerResult(True, 1.0, ["ok"])},
            thesis="test",
        )
    ]

    assert build_pair_whitelist(signals, trading_mode="futures") == ["HIGH/USDT:USDT"]
    assert build_pair_whitelist(signals, trading_mode="spot") == ["HIGH/USDT"]


def test_build_config_patch_keeps_freqtrade_in_dry_run() -> None:
    patch = build_config_patch(["HIGH/USDT:USDT"], stake_currency="USDT", trading_mode="futures")

    assert patch["dry_run"] is True
    assert patch["stake_amount"] == "unlimited"
    assert patch["risk_plan_execution"] == "manual_review_required"
    assert patch["trading_mode"] == "futures"
    assert patch["margin_mode"] == "isolated"
    assert patch["exchange"]["pair_whitelist"] == ["HIGH/USDT:USDT"]
