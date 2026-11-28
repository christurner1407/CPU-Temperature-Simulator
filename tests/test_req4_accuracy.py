from cpusim.model import Schedule, ThermalParams, simulate


def test_example_case_from_proposal():
    params = ThermalParams(idle_temp=35, full_load_temp=80, time_constant=60)
    result = simulate(35, Schedule([(100, 300)]), params)
    assert result.times[-1] == 300
    assert 79 <= result.euler[-1] <= 80
    assert 79 <= result.rk4[-1] <= 80
