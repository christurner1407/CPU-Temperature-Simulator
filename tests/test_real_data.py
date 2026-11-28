import math

import numpy as np
import pytest

from cpusim.cli import main
from cpusim.data import (
    Run,
    compare_run,
    fit_params,
    golden_section,
    load_run,
    rmse,
    simulate_run,
)
from cpusim.model import Schedule, ThermalParams


def synthetic_run(params, noise=0.0, seed=0):
    schedule = Schedule([(5, 60), (100, 300), (30, 300), (5, 300)])
    step_loads = schedule.step_loads()
    times = np.arange(len(step_loads) + 1, dtype=float)
    loads = np.concatenate([[step_loads[0]], step_loads])
    run = Run("synthetic", times, loads, np.full(len(times), params.target(5)))
    temps = simulate_run(run, params)
    temps += np.random.default_rng(seed).normal(0, noise, len(temps))
    return Run("synthetic", times, loads, temps)


def write_csv(path, run):
    with open(path, "w") as f:
        f.write("time_s,load_pct,temp_c\n")
        for t, load, temp in zip(run.times, run.loads, run.temps):
            f.write(f"{t + 1000},{load},{temp}\n")


def test_golden_section_finds_minimum():
    assert golden_section(lambda x: (x - 2.5) ** 2 + 1, 0, 10) == pytest.approx(2.5, abs=1e-5)
    assert golden_section(math.cos, 2, 4) == pytest.approx(math.pi, abs=1e-5)


def test_rmse():
    assert rmse([1, 2, 3], [1, 2, 3]) == 0
    assert rmse([0, 0], [3, 4]) == pytest.approx(math.sqrt(12.5))


def test_fit_recovers_known_parameters():
    true = ThermalParams(38.0, 84.0, 95.0)
    fitted = fit_params(synthetic_run(true, noise=0.4))
    assert fitted.time_constant == pytest.approx(95.0, rel=0.1)
    assert fitted.idle_temp == pytest.approx(38.0, abs=1.0)
    assert fitted.full_load_temp == pytest.approx(84.0, abs=1.0)


def test_perfect_model_has_tiny_error():
    true = ThermalParams(40.0, 75.0, 50.0)
    result = compare_run(synthetic_run(true), true)
    assert result.rk4_rmse < 1e-9
    assert result.euler_rmse < 0.5


def test_load_run_reads_and_shifts_time(tmp_path):
    path = tmp_path / "lab.csv"
    write_csv(path, synthetic_run(ThermalParams()))
    run = load_run(path)
    assert run.name == "lab"
    assert run.times[0] == 0
    assert len(run.times) == len(run.loads) == len(run.temps)


def test_load_run_rejects_missing_columns(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("time,temp\n0,40\n1,41\n2,42\n")
    with pytest.raises(ValueError, match="missing column"):
        load_run(path)


def test_load_run_rejects_unsorted_time(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("time_s,load_pct,temp_c\n0,10,40\n2,10,41\n1,10,42\n")
    with pytest.raises(ValueError, match="strictly increasing"):
        load_run(path)


def test_compare_command(tmp_path, capsys):
    train, test = tmp_path / "train.csv", tmp_path / "test.csv"
    write_csv(train, synthetic_run(ThermalParams(36, 82, 70), noise=0.3, seed=1))
    write_csv(test, synthetic_run(ThermalParams(36, 82, 70), noise=0.3, seed=2))
    plot = tmp_path / "cmp.png"

    code = main(["compare", str(train), "--holdout", str(test), "--plot", str(plot)])
    out = capsys.readouterr().out
    assert code == 0
    assert "RMSE" in out and "tau" in out
    assert plot.exists()
    assert (tmp_path / "cmp_holdout.png").exists()
