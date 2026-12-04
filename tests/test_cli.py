from pathlib import Path

import pytest

from cloudpurge.cli import build_parser, main


@pytest.mark.parametrize("command", ["scan", "delete"])
def test_live_scan_and_delete_commands_are_not_available(command):
    with pytest.raises(SystemExit):
        build_parser().parse_args([command])


def test_demo_command_uses_local_sample_data():
    args = build_parser().parse_args(["demo"])
    assert str(args.input) == "data/sample_inventory.json"
    assert args.command == "demo"


def test_demo_prints_dashboard_and_safety_banner(tmp_path: Path, capsys):
    report = tmp_path / "demo-report.json"
    database = tmp_path / "cloudpurge.db"

    exit_code = main([
        "demo",
        "--input", "data/sample_inventory.json",
        "--output", str(report),
        "--database", str(database),
    ])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "CLOUDPURGE | RESOURCE HYGIENE REVIEW" in output
    assert "SIMULATION ONLY" in output
    assert "NO AZURE CONNECTION" in output
    assert "NO DELETION" in output
    assert "RESOURCE ASSESSMENTS" in output
    assert "APPROVAL WORKFLOW SUMMARY" in output
    assert "PENDING REVIEW" in output
    assert report.is_file()
    assert database.is_file()


def test_candidates_and_approvals_use_readable_tables(tmp_path: Path, capsys):
    database = tmp_path / "cloudpurge.db"

    assert main([
        "demo", "--input", "data/sample_inventory.json",
        "--output", str(tmp_path / "report.json"),
        "--database", str(database),
    ]) == 0
    capsys.readouterr()

    assert main(["candidates", "--database", str(database)]) == 0
    candidates_output = capsys.readouterr().out
    assert "RESOURCE ID" in candidates_output
    assert "PENDING_REVIEW" in candidates_output

    assert main(["approvals", "--database", str(database)]) == 0
    approvals_output = capsys.readouterr().out
    assert "RESOURCE ID" in approvals_output
