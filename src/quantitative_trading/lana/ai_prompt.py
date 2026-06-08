"""Prompt builder for optional AI signal review."""

from __future__ import annotations

import json

from quantitative_trading.lana.models import Signal


def build_signal_review_prompt(signal: Signal) -> str:
    """Build a bounded review prompt for Claude or another LLM."""

    signal_payload = json.dumps(signal.to_dict(), ensure_ascii=False, indent=2)
    return (
        "You are reviewing a crypto trading signal for risk and missing counter-evidence.\n"
        "Do not place orders. Do not increase max_loss_usdt, notional, leverage, or risk limits.\n"
        "Return: decision=accept|reject|needs_more_data, concise reasons, invalidation triggers, "
        "and data points to monitor next.\n\n"
        f"Signal:\n{signal_payload}\n"
    )
