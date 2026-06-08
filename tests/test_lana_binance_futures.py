from quantitative_trading.lana.providers.binance_futures import BinanceFuturesOpenInterestClient


def test_binance_open_interest_client_builds_official_endpoint() -> None:
    requested_urls: list[str] = []

    def fake_fetch_json(url: str) -> list[dict[str, str]]:
        requested_urls.append(url)
        return [
            {"sumOpenInterestValue": "1000", "timestamp": "1"},
            {"sumOpenInterestValue": "1250", "timestamp": "2"},
        ]

    client = BinanceFuturesOpenInterestClient(fetch_json=fake_fetch_json)

    change_pct = client.fetch_change_pct("HIGHUSDT", period="5m", limit=2)

    assert change_pct == 25.0
    assert requested_urls == [
        "https://fapi.binance.com/futures/data/openInterestHist?symbol=HIGHUSDT&period=5m&limit=2"
    ]


def test_binance_open_interest_client_sorts_by_timestamp() -> None:
    def fake_fetch_json(url: str) -> list[dict[str, str]]:
        return [
            {"sumOpenInterestValue": "1250", "timestamp": "2"},
            {"sumOpenInterestValue": "1000", "timestamp": "1"},
        ]

    client = BinanceFuturesOpenInterestClient(fetch_json=fake_fetch_json)

    assert client.fetch_change_pct("HIGH/USDT:USDT", period="5m", limit=2) == 25.0


def test_binance_open_interest_client_rejects_rows_without_timestamp() -> None:
    def fake_fetch_json(url: str) -> list[dict[str, str]]:
        return [
            {"sumOpenInterestValue": "1000"},
            {"sumOpenInterestValue": "1250", "timestamp": "2"},
        ]

    client = BinanceFuturesOpenInterestClient(fetch_json=fake_fetch_json)

    try:
        client.fetch_change_pct("HIGH/USDT", period="5m", limit=2)
    except ValueError as exc:
        assert "timestamp" in str(exc)
    else:
        raise AssertionError("expected ValueError")
