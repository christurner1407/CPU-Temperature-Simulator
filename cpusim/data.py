import csv
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .model import ThermalParams, euler_step, exact_step, integrate, rk4_step

COLUMNS = ("time_s", "load_pct", "temp_c")


@dataclass
class Run:
    name: str
    times: np.ndarray
    loads: np.ndarray
    temps: np.ndarray


@dataclass
class Comparison:
    euler: np.ndarray
    rk4: np.ndarray
    euler_rmse: float
    rk4_rmse: float
    euler_max_error: float
    rk4_max_error: float


@dataclass
class StepSizeResult:
    dt: float
    times: np.ndarray
    exact: np.ndarray
    euler: np.ndarray
    rk4: np.ndarray
    euler_error: float
    rk4_error: float
    euler_rmse: float
    rk4_rmse: float


def load_run(path):
    path = Path(path)
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name} is missing column(s): {', '.join(missing)}")
        rows = [(float(r["time_s"]), float(r["load_pct"]), float(r["temp_c"])) for r in reader]

    if len(rows) < 3:
        raise ValueError(f"{path.name} needs at least 3 rows of data")

    times, loads, temps = (np.array(col) for col in zip(*rows))
    if np.any(np.diff(times) <= 0):
        raise ValueError(f"time_s in {path.name} must be strictly increasing")
    if loads.min() < 0 or loads.max() > 100:
        raise ValueError(f"load_pct in {path.name} must stay between 0 and 100")

    return Run(path.stem, times - times[0], loads, temps)


def simulate_run(run, params, step=rk4_step):
    return integrate(step, run.temps[0], run.times, run.loads[1:], params)


def rmse(predicted, measured):
    diff = np.asarray(predicted) - np.asarray(measured)
    return float(np.sqrt(np.mean(diff ** 2)))


def golden_section(f, a, b, tol=1e-6, max_iter=200):
    ratio = (math.sqrt(5) - 1) / 2
    c = b - ratio * (b - a)
    d = a + ratio * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(max_iter):
        if b - a < tol:
            break
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - ratio * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + ratio * (b - a)
            fd = f(d)
    return (a + b) / 2


def best_params_for_tau(run, tau, step=rk4_step):
    base = simulate_run(run, ThermalParams(0.0, 0.0, tau), step)
    shifted = Run(run.name, run.times, run.loads, np.zeros_like(run.temps))
    idle_part = simulate_run(shifted, ThermalParams(1.0, 0.0, tau), step)
    load_part = simulate_run(shifted, ThermalParams(0.0, 1.0, tau), step)

    a = np.column_stack([idle_part, load_part])
    coef, *_ = np.linalg.lstsq(a, run.temps - base, rcond=None)
    fitted = base + a @ coef
    return ThermalParams(float(coef[0]), float(coef[1]), tau), float(np.mean((fitted - run.temps) ** 2))


def fit_params(run, step=rk4_step, tau_range=(1.0, 3000.0)):
    def mse(log_tau):
        return best_params_for_tau(run, math.exp(log_tau), step)[1]

    grid = np.linspace(math.log(tau_range[0]), math.log(tau_range[1]), 60)
    errors = [mse(g) for g in grid]
    i = int(np.argmin(errors))
    lo = grid[max(i - 1, 0)]
    hi = grid[min(i + 1, len(grid) - 1)]
    best = golden_section(mse, lo, hi, tol=1e-5)
    return best_params_for_tau(run, math.exp(best), step)[0]


def resample_loads(run, dt):
    if not dt > 0:
        raise ValueError(f"step size must be greater than 0 seconds, got {dt:g}")
    times = np.arange(0, run.times[-1] + 1e-9, dt)
    if len(times) < 2:
        raise ValueError(f"step size {dt:g} s is longer than the {run.times[-1]:g} s of data")
    step_loads = []
    for a, b in zip(times[:-1], times[1:]):
        inside = (run.times > a) & (run.times <= b)
        if inside.any():
            step_loads.append(run.loads[inside].mean())
        else:
            step_loads.append(np.interp(b, run.times, run.loads))
    return times, np.array(step_loads)


def step_size_study(run, params, step_sizes):
    results = []
    for dt in step_sizes:
        times, loads = resample_loads(run, dt)
        start = run.temps[0]
        exact = integrate(exact_step, start, times, loads, params)
        euler = integrate(euler_step, start, times, loads, params)
        rk4 = integrate(rk4_step, start, times, loads, params)
        measured = np.interp(times, run.times, run.temps)
        results.append(StepSizeResult(
            dt=float(dt),
            times=times,
            exact=exact,
            euler=euler,
            rk4=rk4,
            euler_error=float(np.max(np.abs(euler - exact))),
            rk4_error=float(np.max(np.abs(rk4 - exact))),
            euler_rmse=rmse(euler, measured),
            rk4_rmse=rmse(rk4, measured),
        ))
    return results


def compare_run(run, params):
    euler = simulate_run(run, params, euler_step)
    rk4 = simulate_run(run, params, rk4_step)
    return Comparison(
        euler=euler,
        rk4=rk4,
        euler_rmse=rmse(euler, run.temps),
        rk4_rmse=rmse(rk4, run.temps),
        euler_max_error=float(np.max(np.abs(euler - run.temps))),
        rk4_max_error=float(np.max(np.abs(rk4 - run.temps))),
    )
