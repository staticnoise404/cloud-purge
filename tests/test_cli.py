import pytest

from cloudpurge.cli import build_parser


@pytest.mark.parametrize("command", ["scan", "delete"])
def test_live_scan_and_delete_commands_are_not_available(command):
    with pytest.raises(SystemExit):
        build_parser().parse_args([command])


def test_demo_command_uses_local_sample_data():
    args = build_parser().parse_args(["demo"])
    assert str(args.input) == "data/sample_inventory.json"
    assert args.command == "demo"
