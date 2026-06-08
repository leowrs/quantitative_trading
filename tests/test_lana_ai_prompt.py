from quantitative_trading.lana.ai_prompt import build_signal_review_prompt
from quantitative_trading.lana.models import LayerResult, RiskPlan, Signal


def test_build_signal_review_prompt_preserves_risk_guardrails() -> None:
    signal = Signal(
        symbol="HIGH/USDT",
        total_score=3.2,
        layers={"social": LayerResult(True, 1.0, ["hot"])},
        thesis="Social heat, volatility, and OI expansion are aligned.",
        risk_plan=RiskPlan(
            symbol="HIGH/USDT",
            side="long",
            entry_price=0.2833,
            stop_price=0.272,
            quantity=10_000,
            notional_usdt=2_833,
            max_loss_usdt=113,
            take_profit_price=0.306,
            trailing_activation_price=0.2946,
            trailing_distance_pct=0.03,
        ),
    )

    prompt = build_signal_review_prompt(signal)

    assert "Do not increase max_loss_usdt" in prompt
    assert "HIGH/USDT" in prompt
    assert "Social heat" in prompt
