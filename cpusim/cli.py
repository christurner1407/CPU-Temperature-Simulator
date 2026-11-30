import argparse
import sys
from pathlib import Path

import numpy as np

from . import plot
from .data import compare_run, fit_params, load_run, step_size_study
from .model import Schedule, ThermalParams, simulate


def parse_period(text):
    try:
        load, seconds = text.split(":")
        return float(load), float(seconds)
    except ValueError:
        raise ValueError(f"'{text}' should look like LOAD:SECONDS, for example 100:120") from None


def period_arg(text):
    try:
        return parse_period(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError(str(err))


def ask_for_inputs():
    try:
        start = float(input("Starting temperature (C): "))
    except ValueError:
        raise ValueError("starting temperature has to be a number") from None
    print("Enter workload periods as LOAD:SECONDS (e.g. 100:120). Leave blank when done.")
    periods = []
    while True:
        line = input(f"  period {len(periods) + 1}: ").strip()
        if not line:
            break
        periods.append(parse_period(line))
    return start, periods


def add_param_args(parser):
    parser.add_argument("--idle", type=float, default=35.0, help="steady temperature at 0%% load (C)")
    parser.add_argument("--full", type=float, default=80.0, help="steady temperature at 100%% load (C)")
    parser.add_argument("--tau", type=float, default=60.0, help="time constant in seconds")


def build_parser():
    parser = argparse.ArgumentParser(prog="cpusim", description="CPU temperature ODE simulator")
    sub = parser.add_subparsers(dest="command", required=True)

    sim = sub.add_parser("simulate", help="run the model for a workload schedule")
    sim.add_argument("--start", type=float, default=35.0, help="starting temperature (C)")
    sim.add_argument("--load", type=period_arg, action="append", metavar="LOAD:SECONDS",
                     help="workload period, repeat for more periods. Prompts if left out")
    add_param_args(sim)
    sim.add_argument("--plot", default="simulation.png", help="where to save the graph")
    sim.add_argument("--csv", help="also save the results as a CSV")
    sim.add_argument("--show", action="store_true", help="open the graph in a window")
    sim.set_defaults(func=run_simulate)

    cmp_ = sub.add_parser("compare", help="compare the ODE against measured data")
    cmp_.add_argument("data", help="CSV with time_s, load_pct, temp_c")
    cmp_.add_argument("--holdout", help="second CSV to test the fitted model on")
    cmp_.add_argument("--no-fit", action="store_true", help="use --idle/--full/--tau instead of fitting")
    add_param_args(cmp_)
    cmp_.add_argument("--plot", default="comparison.png", help="where to save the graph")
    cmp_.add_argument("--show", action="store_true", help="open the graph in a window")
    cmp_.set_defaults(func=run_compare)

    steps = sub.add_parser("steps", help="compare Euler and RK4 at bigger step sizes on lab data")
    steps.add_argument("data", help="CSV with time_s, load_pct, temp_c")
    steps.add_argument("--fit", help="CSV to fit the parameters on (default: the data file)")
    steps.add_argument("--dt", type=float, nargs="+", default=[1, 5, 10, 30, 60, 120],
                       help="step sizes in seconds")
    steps.add_argument("--show-dt", type=float, default=60, help="step size to draw on the right graph")
    steps.add_argument("--plot", default="step_size.png", help="where to save the graph")
    steps.add_argument("--show", action="store_true", help="open the graph in a window")
    steps.set_defaults(func=run_steps)

    rec = sub.add_parser("record", help="log real load and temperature on a Linux machine")
    rec.add_argument("--load", type=period_arg, action="append", required=True, metavar="LOAD:SECONDS")
    rec.add_argument("--out", required=True, help="CSV file to write")
    rec.add_argument("--sensor", help="psutil sensor name, e.g. coretemp or k10temp")
    rec.add_argument("--workers", type=int, help="number of load processes (default: all cores)")
    rec.set_defaults(func=run_record)
    return parser


def print_simulation(result, schedule):
    print(f"{'time (s)':>9} {'load (%)':>9} {'Euler (C)':>10} {'RK4 (C)':>9}")
    for t in schedule.boundaries():
        i = int(t)
        print(f"{result.times[i]:9.0f} {result.loads[i]:9.0f} {result.euler[i]:10.2f} {result.rk4[i]:9.2f}")
    gap = np.max(np.abs(result.euler - result.rk4))
    print(f"\nlargest gap between Euler and RK4: {gap:.3f} C")


def run_simulate(args):
    params = ThermalParams(args.idle, args.full, args.tau)
    if args.load:
        start, periods = args.start, args.load
    else:
        start, periods = ask_for_inputs()
    schedule = Schedule(periods)
    result = simulate(start, schedule, params)
    print_simulation(result, schedule)

    if args.csv:
        result.save_csv(args.csv)
        print(f"saved data to {args.csv}")
    plot.plot_simulation(result, args.plot)
    print(f"saved graph to {args.plot}")
    if args.show:
        plot.plt.show()
    return 0


def report(run, params, plot_path):
    result = compare_run(run, params)
    print(f"\n{run.name} ({len(run.times)} samples, {run.times[-1]:.0f} s)")
    print(f"  Euler  RMSE {result.euler_rmse:6.3f} C   max error {result.euler_max_error:6.3f} C")
    print(f"  RK4    RMSE {result.rk4_rmse:6.3f} C   max error {result.rk4_max_error:6.3f} C")
    plot.plot_comparison(run, result, plot_path)
    print(f"  graph saved to {plot_path}")


def run_compare(args):
    run = load_run(args.data)
    if args.no_fit:
        params = ThermalParams(args.idle, args.full, args.tau)
        print("using the given parameters")
    else:
        params = fit_params(run)
        print(f"fitted on {run.name}")
    print(f"  idle temp  {params.idle_temp:.2f} C")
    print(f"  full load  {params.full_load_temp:.2f} C")
    print(f"  tau        {params.time_constant:.1f} s")

    report(run, params, args.plot)
    if args.holdout:
        plot_path = Path(args.plot)
        holdout_plot = plot_path.with_name(f"{plot_path.stem}_holdout{plot_path.suffix}")
        report(load_run(args.holdout), params, holdout_plot)
    if args.show:
        plot.plt.show()
    return 0


def run_steps(args):
    run = load_run(args.data)
    fit_run = load_run(args.fit) if args.fit else run
    params = fit_params(fit_run)
    print(f"parameters fitted on {fit_run.name}: idle {params.idle_temp:.2f} C, "
          f"full {params.full_load_temp:.2f} C, tau {params.time_constant:.1f} s")

    step_sizes = sorted(set(args.dt) | {args.show_dt})
    results = step_size_study(run, params, step_sizes)

    print(f"\nstep sizes on {run.name}")
    print(f"{'dt (s)':>7} {'steps':>6} {'Euler err (C)':>14} {'RK4 err (C)':>12} "
          f"{'Euler RMSE':>11} {'RK4 RMSE':>9}")
    for r in results:
        print(f"{r.dt:7g} {len(r.times) - 1:6d} {r.euler_error:14.4f} {r.rk4_error:12.2e} "
              f"{r.euler_rmse:11.3f} {r.rk4_rmse:9.3f}")
    print("\nerr = largest gap from the exact ODE solution, RMSE = against the measured temperatures")

    plot.plot_step_sizes(run, results, args.show_dt, args.plot)
    print(f"graph saved to {args.plot}")
    if args.show:
        plot.plt.show()
    return 0


def run_record(args):
    from .record import record

    schedule = Schedule(args.load)
    print(f"recording {schedule.duration} s to {args.out}, ctrl+c to stop early")
    try:
        record(schedule, args.out, args.sensor, args.workers)
    except KeyboardInterrupt:
        print("stopped early, rows so far were saved")
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, RuntimeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
