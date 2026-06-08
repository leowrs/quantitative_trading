import pytest

from quantitative_trading.lana.models import RiskConfig
from quantitative_trading.lana.risk import build_long_risk_plan


def test_build_long_risk_plan_caps_loss_at_configured_usdt() -> None:
    plan = build_long_risk_plan(
        "HIGH/USDT",
        entry_price=0.2833,
        config=RiskConfig(max_loss_usdt=200),
    )

    assert plan.symbol == "HIGH/USDT"
    assert plan.side == "long"
    assert plan.stop_price == pytest.approx(0.271968)
    assert plan.quantity == pytest.approx(17_649.1352)
    assert plan.max_loss_usdt == pytest.approx(200.0)
    assert plan.take_profit_price > plan.entry_price
    assert plan.trailing_activation_price > plan.entry_price


def test_build_long_risk_plan_respects_max_notional_cap() -> None:
    plan = build_long_risk_plan(
        "HIGH/USDT",
        entry_price=1.0,
        config=RiskConfig(max_loss_usdt=200, stop_loss_pct=0.04, max_notional_usdt=1_000),
    )

    assert plan.quantity == pytest.approx(1_000.0)
    assert plan.notional_usdt == pytest.approx(1_000.0)
    assert plan.max_loss_usdt == pytest.approx(40.0)


def test_build_long_risk_plan_rejects_invalid_prices() -> None:
    with pytest.raises(ValueError, match="entry_price"):
        build_long_risk_plan("HIGH/USDT", entry_price=0.0, config=RiskConfig())
