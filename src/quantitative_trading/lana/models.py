"""Domain models for the Lana-style screening system."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class ScreeningConfig:
    """Thresholds for the three-layer market filter."""

    min_social_mentions: int = 300
    max_social_rank: int = 50
    min_price_change_pct: float = 3.0
    min_volatility_pct: float = 3.0
    min_open_interest_change_pct: float = 10.0
    min_open_interest_usdt: float = 1_000_000.0
    max_price_change_for_unpriced_oi_pct: float = 25.0
    max_results: int = 20


@dataclass(frozen=True)
class RiskConfig:
    """Position risk controls for a planned long trade."""

    max_loss_usdt: float = 200.0
    stop_loss_pct: float = 0.04
    take_profit_pct: float = 0.08
    trailing_activation_pct: float = 0.04
    trailing_distance_pct: float = 0.03
    max_notional_usdt: float | None = None


@dataclass(frozen=True)
class MarketSnapshot:
    """One symbol's current social, price, and capital-flow context."""

    symbol: str
    social_mentions: int
    social_rank: int
    price_change_pct: float
    volatility_pct: float
    open_interest_change_pct: float
    open_interest_usdt: float
    last_price: float
    volume_usdt: float | None = None


@dataclass(frozen=True)
class LayerResult:
    """Decision and evidence for one screening layer."""

    passed: bool
    score: float
    reasons: list[str]


@dataclass(frozen=True)
class RiskPlan:
    """A non-executing order plan that can be reviewed before routing to a bot."""

    symbol: str
    side: str
    entry_price: float
    stop_price: float
    quantity: float
    notional_usdt: float
    max_loss_usdt: float
    take_profit_price: float
    trailing_activation_price: float
    trailing_distance_pct: float

    def to_dict(self) -> dict[str, float | str]:
        return {
            key: _clean_float(value) if isinstance(value, float) else value
            for key, value in asdict(self).items()
        }


@dataclass(frozen=True)
class Signal:
    """Screening result with explainable layer evidence."""

    symbol: str
    total_score: float
    layers: dict[str, LayerResult]
    thesis: str
    risk_plan: RiskPlan | None = None
    metadata: dict[str, str | float | int] = field(default_factory=dict)

    def with_risk_plan(self, risk_plan: RiskPlan) -> Signal:
        return Signal(
            symbol=self.symbol,
            total_score=self.total_score,
            layers=self.layers,
            thesis=self.thesis,
            risk_plan=risk_plan,
            metadata=self.metadata,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "symbol": self.symbol,
            "total_score": round(self.total_score, 4),
            "layers": {
                name: {
                    "passed": result.passed,
                    "score": round(result.score, 4),
                    "reasons": result.reasons,
                }
                for name, result in self.layers.items()
            },
            "thesis": self.thesis,
            "risk_plan": self.risk_plan.to_dict() if self.risk_plan else None,
            "metadata": dict(self.metadata),
        }


def _clean_float(value: float) -> float:
    return round(value, 10)
