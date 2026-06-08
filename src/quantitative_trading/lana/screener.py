"""Three-layer screening logic inspired by the provided Lana description."""

from __future__ import annotations

from collections.abc import Iterable

from quantitative_trading.lana.models import (
    LayerResult,
    MarketSnapshot,
    ScreeningConfig,
    Signal,
)


def screen_markets(
    snapshots: Iterable[MarketSnapshot], config: ScreeningConfig | None = None
) -> list[Signal]:
    """Return markets that pass social, price, and capital-flow filters."""

    active_config = config or ScreeningConfig()
    signals = [_build_signal(snapshot, active_config) for snapshot in snapshots]
    passed = [signal for signal in signals if all(layer.passed for layer in signal.layers.values())]
    return sorted(passed, key=lambda signal: signal.total_score, reverse=True)[
        : active_config.max_results
    ]


def _build_signal(snapshot: MarketSnapshot, config: ScreeningConfig) -> Signal:
    layers = {
        "social": _score_social(snapshot, config),
        "price": _score_price(snapshot, config),
        "capital": _score_capital(snapshot, config),
    }
    total_score = sum(layer.score for layer in layers.values())
    thesis = _build_thesis(snapshot, layers)
    return Signal(
        symbol=snapshot.symbol,
        total_score=total_score,
        layers=layers,
        thesis=thesis,
        metadata={
            "last_price": snapshot.last_price,
            "price_change_pct": snapshot.price_change_pct,
            "open_interest_change_pct": snapshot.open_interest_change_pct,
        },
    )


def _score_social(snapshot: MarketSnapshot, config: ScreeningConfig) -> LayerResult:
    passed = (
        snapshot.social_mentions >= config.min_social_mentions
        and snapshot.social_rank <= config.max_social_rank
    )
    mention_score = min(snapshot.social_mentions / config.min_social_mentions, 3.0)
    rank_score = max(
        (config.max_social_rank - snapshot.social_rank + 1) / config.max_social_rank,
        0,
    )
    score = mention_score * 0.35 + rank_score * 0.65
    reasons = [
        f"social mentions {snapshot.social_mentions} >= {config.min_social_mentions}",
        f"social rank {snapshot.social_rank} <= {config.max_social_rank}",
    ]
    return LayerResult(passed=passed, score=score if passed else 0.0, reasons=reasons)


def _score_price(snapshot: MarketSnapshot, config: ScreeningConfig) -> LayerResult:
    enough_movement = snapshot.price_change_pct >= config.min_price_change_pct
    enough_volatility = snapshot.volatility_pct >= config.min_volatility_pct
    not_overextended = snapshot.price_change_pct <= config.max_price_change_for_unpriced_oi_pct
    passed = enough_movement and enough_volatility and not_overextended
    movement_score = min(snapshot.price_change_pct / config.min_price_change_pct, 3.0)
    volatility_score = min(snapshot.volatility_pct / config.min_volatility_pct, 3.0)
    extension_penalty = (
        0.0
        if not_overextended
        else snapshot.price_change_pct / config.max_price_change_for_unpriced_oi_pct
    )
    score = movement_score * 0.45 + volatility_score * 0.55 - extension_penalty
    reasons = [
        f"price change {snapshot.price_change_pct:.2f}% >= {config.min_price_change_pct:.2f}%",
        f"volatility {snapshot.volatility_pct:.2f}% >= {config.min_volatility_pct:.2f}%",
        "price move has not exceeded the unpriced-OI threshold",
    ]
    return LayerResult(passed=passed, score=max(score, 0.0) if passed else 0.0, reasons=reasons)


def _score_capital(snapshot: MarketSnapshot, config: ScreeningConfig) -> LayerResult:
    passed = (
        snapshot.open_interest_change_pct >= config.min_open_interest_change_pct
        and snapshot.open_interest_usdt >= config.min_open_interest_usdt
    )
    oi_change_score = min(
        snapshot.open_interest_change_pct / config.min_open_interest_change_pct, 4.0
    )
    oi_size_score = min(snapshot.open_interest_usdt / config.min_open_interest_usdt, 4.0)
    score = oi_change_score * 0.65 + oi_size_score * 0.35
    reasons = [
        f"OI increased {snapshot.open_interest_change_pct:.2f}%",
        f"open interest value {snapshot.open_interest_usdt:.2f} USDT",
    ]
    return LayerResult(passed=passed, score=score if passed else 0.0, reasons=reasons)


def _build_thesis(snapshot: MarketSnapshot, layers: dict[str, LayerResult]) -> str:
    if not all(layer.passed for layer in layers.values()):
        failed = ", ".join(name for name, layer in layers.items() if not layer.passed)
        return f"{snapshot.symbol} failed {failed} layer checks."

    return (
        f"{snapshot.symbol}: social heat is elevated, price is moving with visible volatility, "
        f"and OI increased {snapshot.open_interest_change_pct:.2f}% while the move is still "
        "within the unpriced-OI guardrail."
    )
