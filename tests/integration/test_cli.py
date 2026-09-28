"""Integration smoke tests for the Typer CLI."""

from typer.testing import CliRunner

from cli.main import app

CYRILLIC_A = "а"

runner = CliRunner()


def test_check_spoof_reports_high_and_exits_1() -> None:
    result = runner.invoke(app, ["check", f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"])
    assert result.exit_code == 1
    assert "HIGH" in result.output
    assert "paypal.com" in result.output
    assert "trusted_name_skeleton_match" in result.output


def test_check_benign_exits_0() -> None:
    result = runner.invoke(app, ["check", "paypal.com"])
    assert result.exit_code == 0
    assert "LOW" in result.output


def test_check_json_output() -> None:
    result = runner.invoke(app, ["check", "paypal.com", "--json"])
    assert result.exit_code == 0
    assert '"risk": "low"' in result.output


def test_batch_and_evaluate(tmp_path) -> None:
    batch_file = tmp_path / "inputs.txt"
    batch_file.write_text(
        f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com\npaypal.com\n", encoding="utf-8"
    )
    result = runner.invoke(app, ["batch", str(batch_file)])
    assert result.exit_code == 0
    assert "high=1" in result.output

    dataset = tmp_path / "dataset.csv"
    dataset.write_text(
        "text,label\n"
        f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com,attack\n"
        "paypal.com,benign\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["evaluate", str(dataset)])
    assert result.exit_code == 0
    assert "Precision: 1.0000" in result.output
    assert "Recall:    1.0000" in result.output
