from datetime import UTC, datetime

from quantitative_trading.lana.providers.binance_market_data import (
    BinanceFuturesMarketDataClient,
    fetch_market_frame,
    parse_klines,
    parse_open_interest_history,
)


def test_binance_market_data_client_builds_kline_url() -> None:
    requested_urls: list[str] = []

    def fake_fetch_json(url: str) -> list[list[object]]:
        requested_urls.append(url)
        return []

    client = BinanceFuturesMarketDataClient(fetch_json=fake_fetch_json)

    client.fetch_klines("BTC/USDT:USDT", interval="15m", start_ms=1, end_ms=2, limit=500)

    assert requested_urls == [
        "https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=15m&"
        "startTime=1&endTime=2&limit=500"
    ]


def test_parse_klines_and_oi_history_to_time_indexed_frames() -> None:
    klines = parse_klines(
        "BTC/USDT",
        [
            [
                1_704_067_200_000,
                "100",
                "110",
                "95",
                "108",
                "10",
                1_704_068_099_999,
                "1000",
                20,
                "6",
                "600",
                "0",
            ]
        ],
    )
    oi = parse_open_interest_history(
        [
            {
                "symbol": "BTCUSDT",
                "sumOpenInterest": "20",
                "sumOpenInterestValue": "2000",
                "timestamp": "1704067200000",
            }
        ]
    )

    assert klines.index[0] == datetime(2024, 1, 1, tzinfo=UTC)
    assert klines.iloc[0]["quote_volume"] == 1000.0
    assert oi.iloc[0]["open_interest_value"] == 2000.0


def test_fetch_market_frame_merges_klines_and_oi() -> None:
    def fake_fetch_json(url: str) -> list:
        if "openInterestHist" in url:
            return [
                {
                    "sumOpenInterest": "20",
                    "sumOpenInterestValue": "2000",
                    "timestamp": "1704067200000",
                }
            ]
        return [
            [
                1_704_067_200_000,
                "100",
                "110",
                "95",
                "108",
                "10",
                1_704_068_099_999,
                "1000",
                20,
                "6",
                "600",
                "0",
            ]
        ]

    client = BinanceFuturesMarketDataClient(fetch_json=fake_fetch_json)

    frame = fetch_market_frame(
        "BTC/USDT:USDT",
        interval="15m",
        start_ms=1_704_067_200_000,
        end_ms=1_704_068_100_000,
        client=client,
    )

    assert frame.iloc[0]["symbol"] == "BTC/USDT:USDT"
    assert frame.iloc[0]["open_interest_value"] == 2000.0
