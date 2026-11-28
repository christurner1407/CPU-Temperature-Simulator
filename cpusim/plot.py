import matplotlib.pyplot as plt


def _two_panel(title):
    fig, (top, bottom) = plt.subplots(
        2, 1, sharex=True, figsize=(9, 6), gridspec_kw={"height_ratios": [3, 1]}
    )
    top.set_title(title)
    top.set_ylabel("Temperature (°C)")
    top.grid(alpha=0.3)
    bottom.set_ylabel("Workload (%)")
    bottom.set_xlabel("Time (s)")
    bottom.set_ylim(-5, 105)
    bottom.grid(alpha=0.3)
    return fig, top, bottom


def plot_simulation(result, path=None):
    fig, top, bottom = _two_panel("Simulated CPU temperature")
    top.plot(result.times, result.euler, label="Euler")
    top.plot(result.times, result.rk4, label="RK4", linestyle="--")
    top.legend()
    bottom.step(result.times, result.loads, where="post", color="gray")
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=120)
    return fig


def plot_step_sizes(run, results, show_dt, path=None):
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5))

    dts = [r.dt for r in results]
    left.loglog(dts, [max(r.euler_error, 1e-16) for r in results], "o-", label="Euler")
    left.loglog(dts, [max(r.rk4_error, 1e-16) for r in results], "s--", label="RK4")
    left.set_title("Error vs step size")
    left.set_xlabel("Step size (s)")
    left.set_ylabel("Max error vs exact ODE solution (°C)")
    left.grid(alpha=0.3, which="both")
    left.legend()

    shown = next(r for r in results if r.dt == show_dt)
    right.plot(run.times, run.temps, ".", markersize=2, color="0.65", label="Measured")
    right.plot(shown.times, shown.exact, color="black", label="Exact ODE")
    right.plot(shown.times, shown.euler, "o-", markersize=4, label="Euler")
    right.plot(shown.times, shown.rk4, "s--", markersize=4, label="RK4")
    right.set_title(f"{run.name} with a {show_dt:g} s step")
    right.set_xlabel("Time (s)")
    right.set_ylabel("Temperature (°C)")
    right.grid(alpha=0.3)
    right.legend()

    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=120)
    return fig


def plot_comparison(run, comparison, path=None):
    fig, top, bottom = _two_panel(f"{run.name}: measured vs ODE")
    top.plot(run.times, run.temps, ".", markersize=3, color="black", label="Measured")
    top.plot(run.times, comparison.euler, label=f"Euler (RMSE {comparison.euler_rmse:.2f} °C)")
    top.plot(run.times, comparison.rk4, label=f"RK4 (RMSE {comparison.rk4_rmse:.2f} °C)", linestyle="--")
    top.legend()
    bottom.step(run.times, run.loads, where="pre", color="gray")
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=120)
    return fig
