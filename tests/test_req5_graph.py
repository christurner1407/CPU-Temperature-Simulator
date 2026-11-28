from cpusim.model import Schedule, simulate
from cpusim.plot import plot_simulation


def test_graph_layout(tmp_path):
    result = simulate(35, Schedule([(100, 120), (20, 120)]))
    path = tmp_path / "graph.png"
    fig = plot_simulation(result, path)

    temp_ax, load_ax = fig.axes
    assert "Temperature" in temp_ax.get_ylabel() and "°C" in temp_ax.get_ylabel()
    assert load_ax.get_xlabel() == "Time (s)"
    assert temp_ax.get_shared_x_axes().joined(temp_ax, load_ax)

    labels = [line.get_label() for line in temp_ax.get_lines()]
    assert labels == ["Euler", "RK4"]
    euler_line, rk4_line = temp_ax.get_lines()
    assert list(euler_line.get_xdata()) == list(result.times)
    assert list(rk4_line.get_ydata()) == list(result.rk4)

    assert path.exists() and path.stat().st_size > 0
