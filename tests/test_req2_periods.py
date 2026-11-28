import numpy as np

from cpusim.model import Schedule, simulate


def test_two_periods_from_proposal():
    schedule = Schedule([(100, 120), (20, 120)])
    result = simulate(35, schedule)

    assert schedule.duration == 240
    assert np.all(result.loads[:120] == 100)
    assert np.all(result.loads[120:] == 20)

    for temps in (result.euler, result.rk4):
        peak = int(np.argmax(temps))
        assert peak == 120
        assert np.all(np.diff(temps[:121]) > 0)
        assert np.all(np.diff(temps[120:]) < 0)


def test_more_than_two_periods():
    schedule = Schedule([(0, 30), (100, 60), (50, 60), (0, 30)])
    result = simulate(35, schedule)
    assert len(result.times) == 181
    assert schedule.boundaries() == [0, 30, 90, 150, 180]
