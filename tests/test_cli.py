"""Tests for the ShikshaSetu offline CLI tool."""

import json
from pathlib import Path

from shiksha_setu.cli import main as cli_main


def test_cli_generate_sample_and_process_json(tmp_path: Path, capsys) -> None:
    """Test generate-sample followed by process --json."""
    sample_csv = tmp_path / "sample.csv"
    cleaned_csv = tmp_path / "cleaned.csv"

    exit_gen = cli_main(["generate-sample", "-o", str(sample_csv), "--rows", "500", "--seed", "9"])
    assert exit_gen == 0
    assert sample_csv.exists()

    capsys.readouterr()  # clear buffer
    exit_proc = cli_main(
        ["process", "-i", str(sample_csv), "-o", str(cleaned_csv), "--chunk-size", "200", "--json"]
    )
    assert exit_proc == 0
    assert cleaned_csv.exists()

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["rows_read"] == 500
    assert payload["rows_cleaned"] > 0
    assert payload["peak_memory_mb"] > 0


def test_cli_process_human_readable_and_benchmark(tmp_path: Path, capsys) -> None:
    """Test human-readable process output and benchmark --json output."""
    sample_csv = tmp_path / "sample.csv"
    cleaned_csv = tmp_path / "cleaned.csv"

    assert cli_main(["generate-sample", "-o", str(sample_csv), "--rows", "1000"]) == 0
    capsys.readouterr()

    assert cli_main(["process", "-i", str(sample_csv), "-o", str(cleaned_csv)]) == 0
    proc_out = capsys.readouterr().out
    assert "Processed 1000 rows" in proc_out

    assert cli_main(["benchmark", "-i", str(sample_csv), "--json"]) == 0
    bench_payload = json.loads(capsys.readouterr().out)
    assert bench_payload["num_rows"] == 1000
    assert bench_payload["vectorized_seconds"] > 0
    assert bench_payload["naive_seconds"] > 0
