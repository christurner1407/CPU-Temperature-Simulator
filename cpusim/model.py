import csv
import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ThermalParams:
    idle_temp: float = 35.0
    full_load_temp: float = 80.0
    time_constant: float = 60.0

    def __post_init__(self):
        if not self.time_constant > 0:
            raise ValueError(f"time constant must be greater than 0 seconds, got {self.time_constant}")

    def target(self, load):
        return self.idle_temp + (self.full_load_temp - self.idle_temp) * load / 100.0


def check_start_temp(temp):
    temp = float(temp)
    if not math.isfinite(temp) or temp < -273.15:
        raise ValueError(f"starting temperature must be a real temperature in Celsius, got {temp}")
    return temp


def check_load(load):
    load = float(load)
    if not 0 <= load <= 100:
        raise ValueError(f"workload must be between 0% and 100%, got {load:g}%")
    return load


def check_duration(seconds):
    seconds = float(seconds)
    if not seconds > 0:
        raise ValueError(f"simulation length must be greater than 0 seconds, got {seconds:g}")
    if seconds != int(seconds):
        raise ValueError(f"simulation length must be a whole number of seconds, got {seconds:g}")
    return int(seconds)


class Schedule:
    def __init__(self, periods):
        periods = list(periods)
        if not periods:
            raise ValueError("at least one workload period is needed")
        self.periods = [(check_load(load), check_duration(seconds)) for load, seconds in periods]

    @property
    def duration(self):
        return sum(seconds for _, seconds in self.periods)

    def boundaries(self):
        return list(np.cumsum([0] + [seconds for _, seconds in self.periods]))

    def step_loads(self, dt=1.0):
        loads = []
        for load, seconds in self.periods:
            loads.extend([load] * int(round(seconds / dt)))
        return np.array(loads, dtype=float)


def derivative(temp, load, params):
    return (params.target(load) - temp) / params.time_constant


def euler_step(temp, load, dt, params):
    return temp + dt * derivative(temp, load, params)


def rk4_step(temp, load, dt, params):
    k1 = derivative(temp, load, params)
    k2 = derivative(temp + dt * k1 / 2, load, params)
    k3 = derivative(temp + dt * k2 / 2, load, params)
    k4 = derivative(temp + dt * k3, load, params)
    return temp + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6


def exact_step(temp, load, dt, params):
    target = params.target(load)
    return target + (temp - target) * math.exp(-dt / params.time_constant)


def integrate(step, start_temp, times, step_loads, params):
    temps = np.empty(len(times))
    temps[0] = start_temp
    for k in range(len(times) - 1):
        temps[k + 1] = step(temps[k], step_loads[k], times[k + 1] - times[k], params)
    return temps


def exact_temp(start_temp, load, t, params):
    target = params.target(load)
    return target + (start_temp - target) * np.exp(-np.asarray(t, dtype=float) / params.time_constant)


@dataclass
class SimulationResult:
    times: np.ndarray
    loads: np.ndarray
    euler: np.ndarray
    rk4: np.ndarray

    def save_csv(self, path):
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["time_s", "load_pct", "euler_c", "rk4_c"])
            for row in zip(self.times, self.loads, self.euler, self.rk4):
                writer.writerow([f"{row[0]:g}", f"{row[1]:g}", f"{row[2]:.4f}", f"{row[3]:.4f}"])


def simulate(start_temp, schedule, params=ThermalParams(), dt=1.0):
    start_temp = check_start_temp(start_temp)
    step_loads = schedule.step_loads(dt)
    times = np.arange(len(step_loads) + 1) * dt
    euler = integrate(euler_step, start_temp, times, step_loads, params)
    rk4 = integrate(rk4_step, start_temp, times, step_loads, params)
    loads = np.append(step_loads, step_loads[-1])
    return SimulationResult(times, loads, euler, rk4)
