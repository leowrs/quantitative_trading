"""Command line interface for Lana-style screening."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from quantitative_trading.lana.data import read_snapshots_csv
from quantitative_trading.lana.freqtrade_bridge import build_config_patch, build_pair_whitelist
from quantitative_trading.lana.models import RiskConfig, ScreeningConfig
from quantitative_trading.lana.risk import build_long_risk_plan
from quantitative_trading.lana.screener import screen_markets


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)

    if args.command == "screen":
        validation_error = _validate_screen_args(args)
        if validation_error:
            _print_error(validation_error)
            return 2

        try:
            snapshots = read_snapshots_csv(args.csv_path)
        except (OSError, ValueError) as exc:
            _print_error(str(exc))
            return 1

        screening_config = ScreeningConfig(max_results=args.max_results)
        risk_config = RiskConfig(
            max_loss_usdt=args.max_loss_usdt,
            stop_loss_pct=args.stop_loss_pct,
            max_notional_usdt=args.max_notional_usdt,
        )
        signals = [
            signal.with_risk_plan(
                build_long_risk_plan(
                    signal.symbol,
                    float(signal.metadata["last_price"]),
                    risk_config,
                )
            )
            for signal in screen_markets(snapshots, screening_config)
        ]
        pairs = build_pair_whitelist(signals, trading_mode=args.trading_mode)
        output = {
            "signals": [signal.to_dict() for signal in signals],
            "freqtrade_config_patch": build_config_patch(
                pairs, stake_currency=args.stake_currency, trading_mode=args.trading_mode
            ),
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 0

    _print_error(f"unknown command: {args.command}")
    return 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lana", description="Lana-style crypto market screener")
    subparsers = parser.add_subparsers(dest="command", required=True)

    screen = subparsers.add_parser("screen", help="screen markets from a CSV snapshot")
    screen.add_argument("csv_path", help="CSV with social, price, and open-interest columns")
    screen.add_argument("--max-results", type=int, default=20)
    screen.add_argument("--max-loss-usdt", type=float, default=200.0)
    screen.add_argument("--stop-loss-pct", type=float, default=0.04)
    screen.add_argument("--max-notional-usdt", type=float, default=None)
    screen.add_argument("--stake-currency", default="USDT")
    screen.add_argument("--trading-mode", choices=["spot", "futures"], default="futures")
    return parser


def _validate_screen_args(args: argparse.Namespace) -> str | None:
    if args.max_results <= 0:
        return "--max-results must be positive"
    if args.max_loss_usdt <= 0:
        return "--max-loss-usdt must be positive"
    if not 0 < args.stop_loss_pct < 1:
        return "--stop-loss-pct must be between 0 and 1"
    if args.max_notional_usdt is not None and args.max_notional_usdt <= 0:
        return "--max-notional-usdt must be positive when provided"
    return None


def _print_error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
