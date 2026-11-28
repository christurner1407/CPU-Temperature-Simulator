import pytest

from cpusim.cli import main
from cpusim.model import Schedule, simulate


@pytest.mark.parametrize("start", [20.0, 35.0, 52.5])
@pytest.mark.parametrize("load", [0, 45.5, 100])
@pytest.mark.parametrize("seconds", [1, 60, 600])
def test_accepts_valid_inputs(start, load, seconds):
    result = simulate(start, Schedule([(load, seconds)]))
    assert result.times[-1] == seconds
    assert result.euler[0] == start
    assert result.rk4[0] == start


def test_cli_accepts_inputs(tmp_path, capsys):
    out = tmp_path / "sim.png"
    code = main(["simulate", "--start", "40", "--load", "75:90", "--plot", str(out)])
    assert code == 0
    assert out.exists()
    assert "RK4" in capsys.readouterr().out


def test_interactive_prompts(tmp_path, monkeypatch, capsys):
    answers = iter(["38", "100:30", "0:30", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    code = main(["simulate", "--plot", str(tmp_path / "sim.png")])
    assert code == 0
    assert "60" in capsys.readouterr().out
