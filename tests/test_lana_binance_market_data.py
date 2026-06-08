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


def test_fetch_market_frame_paginates_klines_and_oi() -> None:
    calls: list[str] = []

    def fake_fetch_json(url: str) -> list:
        calls.append(url)
        if "openInterestHist" in url:
            if "startTime=1000" in url:
                return [
                    {
                        "sumOpenInterest": "20",
                        "sumOpenInterestValue": "2000",
                        "timestamp": "1000",
                    }
                ]
            return [
                {
                    "sumOpenInterest": "21",
                    "sumOpenInterestValue": "2100",
                    "timestamp": "61000",
                }
            ]
        if "startTime=1000" in url:
            return [
                [1000, "100", "110", "95", "108", "10", 60999, "1000", 20, "6", "600", "0"]
            ]
        return [[61000, "108", "112", "107", "111", "11", 120999, "1100", 20, "6", "600", "0"]]

    client = BinanceFuturesMarketDataClient(fetch_json=fake_fetch_json)

    frame = fetch_market_frame(
        "BTC/USDT:USDT",
        interval="1m",
        start_ms=1000,
        end_ms=121000,
        client=client,
        page_limit=1,
    )

    assert len(frame) == 2
    assert frame.iloc[-1]["open_interest_value"] == 2100.0
    assert len([call for call in calls if "/fapi/v1/klines" in call]) == 2
    assert len([call for call in calls if "openInterestHist" in call]) == 2
