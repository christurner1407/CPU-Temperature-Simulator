import numpy as np

from cpusim.model import (
    Schedule,
    ThermalParams,
    euler_step,
    exact_temp,
    integrate,
    rk4_step,
    simulate,
)


def test_one_step_per_second():
    result = simulate(35, Schedule([(100, 300)]))
    assert len(result.times) == 301
    assert np.all(np.diff(result.times) == 1.0)
    assert len(result.euler) == len(result.rk4) == 301


def test_euler_and_rk4_differ():
    result = simulate(35, Schedule([(100, 60)]))
    assert not np.allclose(result.euler, result.rk4)


def test_rk4_closer_to_exact_than_euler():
    params = ThermalParams()
    result = simulate(35, Schedule([(100, 300)]), params)
    exact = exact_temp(35, 100, result.times, params)
    euler_err = np.max(np.abs(result.euler - exact))
    rk4_err = np.max(np.abs(result.rk4 - exact))
    assert rk4_err < euler_err / 1000


def error_at(step, dt, params):
    times = np.arange(0, 20 + dt / 2, dt)
    loads = np.full(len(times) - 1, 100.0)
    temps = integrate(step, 35.0, times, loads, params)
    return abs(temps[-1] - exact_temp(35.0, 100, 20, params))


def test_order_of_accuracy():
    params = ThermalParams(time_constant=10.0)
    euler_ratio = error_at(euler_step, 2.0, params) / error_at(euler_step, 1.0, params)
    rk4_ratio = error_at(rk4_step, 2.0, params) / error_at(rk4_step, 1.0, params)
    assert 1.7 < euler_ratio < 2.6
    assert 12 < rk4_ratio < 20
