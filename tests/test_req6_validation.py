import pytest

from cpusim.cli import main
from cpusim.model import Schedule, ThermalParams, simulate


@pytest.mark.parametrize("load", [-1, -0.01, 100.01, 150])
def test_rejects_bad_workload(load):
    with pytest.raises(ValueError, match="workload must be between 0% and 100%"):
        Schedule([(load, 60)])


@pytest.mark.parametrize("seconds", [0, -1, -300])
def test_rejects_bad_length(seconds):
    with pytest.raises(ValueError, match="simulation length must be greater than 0 seconds"):
        Schedule([(50, seconds)])


def test_rejects_bad_period_after_a_good_one():
    with pytest.raises(ValueError, match="between 0% and 100%"):
        Schedule([(100, 120), (101, 120)])


def test_rejects_empty_schedule():
    with pytest.raises(ValueError, match="at least one workload period"):
        Schedule([])


def test_rejects_bad_start_temp():
    with pytest.raises(ValueError, match="starting temperature"):
        simulate(float("nan"), Schedule([(50, 10)]))


def test_rejects_bad_time_constant():
    with pytest.raises(ValueError, match="time constant"):
        ThermalParams(time_constant=0)


@pytest.mark.parametrize(
    "period, message",
    [
        ("--load=-10:60", "between 0% and 100%"),
        ("--load=120:60", "between 0% and 100%"),
        ("--load=50:0", "greater than 0 seconds"),
        ("--load=50:-5", "greater than 0 seconds"),
    ],
)
def test_cli_prints_clear_error(tmp_path, capsys, period, message):
    code = main(["simulate", period, "--plot", str(tmp_path / "x.png")])
    err = capsys.readouterr().err
    assert code != 0
    assert err.startswith("error:")
    assert message in err
    assert not (tmp_path / "x.png").exists()


def test_cli_rejects_bad_format(capsys):
    with pytest.raises(SystemExit):
        main(["simulate", "--load", "fast"])
    assert "LOAD:SECONDS" in capsys.readouterr().err
