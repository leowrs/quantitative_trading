"""Risk plan builders for screened signals."""

from __future__ import annotations

from quantitative_trading.lana.models import RiskConfig, RiskPlan


def build_long_risk_plan(
    symbol: str,
    entry_price: float,
    config: RiskConfig | None = None,
) -> RiskPlan:
    """Build a long-side plan capped by max loss and optional max notional."""

    if entry_price <= 0:
        raise ValueError("entry_price must be positive")

    active_config = config or RiskConfig()
    if active_config.max_loss_usdt <= 0:
        raise ValueError("max_loss_usdt must be positive")
    if not 0 < active_config.stop_loss_pct < 1:
        raise ValueError("stop_loss_pct must be between 0 and 1")

    stop_distance = entry_price * active_config.stop_loss_pct
    uncapped_quantity = active_config.max_loss_usdt / stop_distance
    capped_quantity = _cap_quantity_by_notional(
        uncapped_quantity, entry_price, active_config.max_notional_usdt
    )
    stop_price = entry_price - stop_distance
    notional = capped_quantity * entry_price
    max_loss = capped_quantity * stop_distance

    return RiskPlan(
        symbol=symbol,
        side="long",
        entry_price=entry_price,
        stop_price=stop_price,
        quantity=capped_quantity,
        notional_usdt=notional,
        max_loss_usdt=max_loss,
        take_profit_price=entry_price * (1 + active_config.take_profit_pct),
        trailing_activation_price=entry_price * (1 + active_config.trailing_activation_pct),
        trailing_distance_pct=active_config.trailing_distance_pct,
    )


def _cap_quantity_by_notional(
    quantity: float, entry_price: float, max_notional_usdt: float | None
) -> float:
    if max_notional_usdt is None:
        return quantity
    if max_notional_usdt <= 0:
        raise ValueError("max_notional_usdt must be positive when provided")
    return min(quantity, max_notional_usdt / entry_price)
