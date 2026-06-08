import json
from pathlib import Path

from quantitative_trading.lana.cli import main


def test_cli_screen_outputs_ranked_signal_json(tmp_path: Path, capsys) -> None:
    csv_path = tmp_path / "markets.csv"
    csv_path.write_text(
        "\n".join(
            [
                "symbol,social_mentions,social_rank,price_change_pct,volatility_pct,"
                "open_interest_change_pct,open_interest_usdt,volume_usdt,last_price",
                "HIGH/USDT,850,8,8.5,7.2,22,7275000,97380000,0.2833",
            ]
        ),
        encoding="utf-8",
    )

    exit_code = main(["screen", str(csv_path), "--max-loss-usdt", "200"])

    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["signals"][0]["symbol"] == "HIGH/USDT"
    assert output["signals"][0]["risk_plan"]["max_loss_usdt"] == 200.0
    assert output["freqtrade_config_patch"]["risk_plan_execution"] == "manual_review_required"


def test_cli_rejects_invalid_risk_arguments(tmp_path: Path) -> None:
    csv_path = tmp_path / "markets.csv"
    csv_path.write_text(
        "symbol,social_mentions,social_rank,price_change_pct,volatility_pct,"
        "open_interest_change_pct,open_interest_usdt,last_price\n",
        encoding="utf-8",
    )

    exit_code = main(["screen", str(csv_path), "--max-loss-usdt", "-1"])

    assert exit_code == 2


def test_cli_reports_bad_csv_without_traceback(tmp_path: Path, capsys) -> None:
    missing_path = tmp_path / "missing.csv"

    exit_code = main(["screen", str(missing_path)])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "error:" in captured.err
    assert "Traceback" not in captured.err
