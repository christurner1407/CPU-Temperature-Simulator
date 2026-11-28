import math

import numpy as np
import pytest

from cpusim.cli import main
from cpusim.data import Run, resample_loads, simulate_run, step_size_study
from cpusim.model import ThermalParams, exact_step, exact_temp


def lab_like_run(params):
    loads = np.concatenate([[2.0], np.full(120, 2.0), np.full(600, 100.0), np.full(600, 40.0), np.full(600, 2.0)])
    times = np.arange(len(loads), dtype=float)
    run = Run("lab_like", times, loads, np.full(len(times), params.target(2)))
    return Run("lab_like", times, loads, simulate_run(run, params))


def test_exact_step_matches_formula():
    params = ThermalParams(35, 80, 60)
    assert exact_step(35, 100, 300, params) == pytest.approx(float(exact_temp(35, 100, 300, params)))


def test_resample_averages_loads():
    run = Run("r", np.arange(5.0), np.array([0, 10, 20, 30, 40.0]), np.zeros(5))
    times, loads = resample_loads(run, 2)
    assert list(times) == [0, 2, 4]
    assert list(loads) == [15, 35]


@pytest.mark.parametrize("dt", [0, -5])
def test_rejects_bad_step(dt):
    run = lab_like_run(ThermalParams())
    with pytest.raises(ValueError, match="step size must be greater than 0"):
        step_size_study(run, ThermalParams(), [dt])


def test_error_grows_with_step_and_rk4_wins():
    params = ThermalParams(33, 63, 78)
    results = step_size_study(lab_like_run(params), params, [1, 5, 10, 30, 60])
    euler = [r.euler_error for r in results]
    rk4 = [r.rk4_error for r in results]
    assert euler == sorted(euler)
    assert rk4 == sorted(rk4)
    assert all(r < e for r, e in zip(rk4, euler))


def test_convergence_orders():
    params = ThermalParams(33, 63, 78)
    run = lab_like_run(params)
    coarse, fine = step_size_study(run, params, [60, 30])
    euler_order = math.log2(coarse.euler_error / fine.euler_error)
    rk4_order = math.log2(coarse.rk4_error / fine.rk4_error)
    assert 0.7 < euler_order < 1.5
    assert 3.5 < rk4_order < 4.5


def test_euler_goes_unstable_past_two_tau():
    params = ThermalParams(33, 63, 20)
    results = step_size_study(lab_like_run(params), params, [30, 50])
    assert results[0].euler_error < 40
    assert results[1].euler_error > 100
    assert results[1].rk4_error < results[1].euler_error


def test_steps_command(tmp_path, capsys):
    data = tmp_path / "lab.csv"
    run = lab_like_run(ThermalParams(33, 63, 78))
    with open(data, "w") as f:
        f.write("time_s,load_pct,temp_c\n")
        for t, load, temp in zip(run.times, run.loads, run.temps):
            f.write(f"{t},{load},{temp}\n")
    plot = tmp_path / "steps.png"

    code = main(["steps", str(data), "--dt", "1", "10", "60", "--show-dt", "30", "--plot", str(plot)])
    out = capsys.readouterr().out
    assert code == 0
    assert "Euler err" in out
    assert len([line for line in out.splitlines() if line.strip().split(" ")[0] in {"1", "10", "30", "60"}]) == 4
    assert plot.exists()
