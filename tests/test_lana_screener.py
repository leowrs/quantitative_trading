from quantitative_trading.lana.models import MarketSnapshot, ScreeningConfig
from quantitative_trading.lana.screener import screen_markets


def test_screen_markets_requires_all_three_layers() -> None:
    snapshots = [
        MarketSnapshot(
            symbol="HIGH/USDT",
            social_mentions=850,
            social_rank=8,
            price_change_pct=8.5,
            volatility_pct=7.2,
            open_interest_change_pct=22.0,
            open_interest_usdt=7_275_000,
            volume_usdt=97_380_000,
            last_price=0.2833,
        ),
        MarketSnapshot(
            symbol="QUIET/USDT",
            social_mentions=20,
            social_rank=400,
            price_change_pct=12.0,
            volatility_pct=8.0,
            open_interest_change_pct=28.0,
            open_interest_usdt=900_000,
            volume_usdt=4_000_000,
            last_price=1.25,
        ),
    ]

    signals = screen_markets(snapshots, ScreeningConfig())

    assert [signal.symbol for signal in signals] == ["HIGH/USDT"]
    assert signals[0].layers["social"].passed is True
    assert signals[0].layers["price"].passed is True
    assert signals[0].layers["capital"].passed is True
    assert "OI increased" in signals[0].thesis


def test_screen_markets_rejects_overpriced_oi_move() -> None:
    snapshot = MarketSnapshot(
        symbol="CHASE/USDT",
        social_mentions=900,
        social_rank=5,
        price_change_pct=42.0,
        volatility_pct=12.0,
        open_interest_change_pct=25.0,
        open_interest_usdt=4_000_000,
        volume_usdt=80_000_000,
        last_price=2.0,
    )

    signals = screen_markets([snapshot], ScreeningConfig(max_price_change_for_unpriced_oi_pct=25.0))

    assert signals == []


def test_screen_markets_sorts_by_score_descending() -> None:
    strong = MarketSnapshot(
        symbol="STRONG/USDT",
        social_mentions=2_000,
        social_rank=2,
        price_change_pct=9.0,
        volatility_pct=8.0,
        open_interest_change_pct=40.0,
        open_interest_usdt=10_000_000,
        last_price=1.0,
    )
    weaker = MarketSnapshot(
        symbol="WEAKER/USDT",
        social_mentions=450,
        social_rank=35,
        price_change_pct=6.0,
        volatility_pct=5.0,
        open_interest_change_pct=15.0,
        open_interest_usdt=1_500_000,
        last_price=1.0,
    )

    signals = screen_markets([weaker, strong], ScreeningConfig())

    assert [signal.symbol for signal in signals] == ["STRONG/USDT", "WEAKER/USDT"]
