# CPU Temperature Simulator

![tests](../../actions/workflows/tests.yml/badge.svg)

Final project for Numerical Methods. The question this project tries to answer:

> Does an ODE accurately model CPU temperature as a function of workload percentage?

The program simulates CPU temperature with a first order ODE, solves it with Euler's method and RK4, then fits the same model to temperature data logged on my home lab machine to see how close it actually gets.

## The model

The CPU temperature moves toward a target temperature that depends on the workload:

```
dT/dt = (T_target(w) - T) / tau

T_target(w) = T_idle + (T_full - T_idle) * w / 100
```

- `w` is workload in percent
- `T_idle` is the steady temperature at 0% load
- `T_full` is the steady temperature at 100% load
- `tau` is the time constant in seconds (how fast it heats up or cools down)

Defaults are `T_idle = 35`, `T_full = 80`, `tau = 60`.

## Numerical methods used

- **Euler's method** and **4th order Runge-Kutta** with a 1 second step to solve the ODE
- **Linear least squares** to find `T_idle` and `T_full` for a given `tau` (the solution is linear in those two)
- **Golden section search** over `log(tau)` to find the time constant that gives the smallest error
- **RMSE and max error** to measure how well the ODE matches the real measurements

## Setup

Python 3.10 or newer.

```
pip install -r requirements.txt
```

## Usage

### Simulate

```
python -m cpusim simulate --start 35 --load 100:120 --load 20:120
```

Each `--load` is `PERCENT:SECONDS`, and you can add as many as you want. If you leave out `--load` the program asks for the inputs instead. It prints the temperatures at each period change and saves a graph to `simulation.png`.

Other options: `--idle`, `--full`, `--tau` to change the model, `--csv out.csv` to save the numbers, `--show` to open the graph window.

### Record real data (Linux)

Run this on the home lab machine. It runs a load generator on every core following the schedule and logs the actual CPU usage and temperature once a second.

```
python -m cpusim record --load 0:120 --load 100:600 --load 40:600 --load 0:600 --out data/run1.csv
```

It looks for the `coretemp` (Intel) or `k10temp` (AMD) sensor. If yours is named something else, run `sensors` and pass `--sensor NAME`. Windows doesn't work for this because psutil can't read CPU temperatures there.

Close other heavy programs while recording, and let the machine idle for a few minutes first so the starting temperature is stable.

### Compare against real data

```
python -m cpusim compare data/run1.csv --holdout data/run2.csv
```

This fits `T_idle`, `T_full` and `tau` to `run1.csv`, then reports the RMSE and max error for both methods on that run and on `run2.csv`, which the model never saw. Graphs go to `comparison.png` and `comparison_holdout.png`. Use `--no-fit` with `--idle/--full/--tau` to test fixed parameters instead.

### Step size test

```
python -m cpusim steps data/run2.csv --fit data/run1.csv --dt 1 5 10 30 60 120 180 --show-dt 60
```

Fits the parameters on `run1.csv`, then runs Euler and RK4 on `run2.csv`'s workload with bigger and bigger step sizes. Because the load is held constant during each step, the ODE has an exact solution, so the numerical error of each method can be measured directly. It prints the error for each step size and saves `step_size.png` with an error vs step size plot (log scale) and the curves at the `--show-dt` step size.

CSV format:

```
time_s,load_pct,temp_c
0.0,1.2,38.0
1.001,99.8,39.0
...
```

## Requirements and tests

| # | Requirement | Test file |
|---|---|---|
| 1 | Accepts a starting temperature (C), a workload from 0 to 100% and a positive length in seconds | `tests/test_req1_inputs.py` |
| 2 | At least two workload periods, e.g. 100% for 120 s then 20% for 120 s | `tests/test_req2_periods.py` |
| 3 | Temperature calculated once per second with both Euler and RK4 | `tests/test_req3_methods.py` |
| 4 | Start 35 C, 100% load, target 80 C, tau 60 s: both methods between 79 and 80 C after 300 s | `tests/test_req4_accuracy.py` |
| 5 | Graph with time (s) on the x axis, temperature (C) on the y axis, one line per method | `tests/test_req5_graph.py` |
| 6 | Rejects workloads outside 0 to 100% and lengths of 0 or less with a clear error | `tests/test_req6_validation.py` |
| - | Loading lab data, fitting the model and comparing to measurements | `tests/test_real_data.py` |
| - | Step size study: error grows with step size, Euler is 1st order, RK4 is 4th order | `tests/test_step_size.py` |

Run them with:

```
pytest -v
```

GitHub Actions runs the tests on every push to `main`.

## Results

Data was recorded on a Proxmox host with an Intel i5-6500 (4 cores), reading the `coretemp` package sensor once a second. The raw data is in `data/`.

- `run1.csv`: idle 2 min, 100% 10 min, 40% 10 min, idle 10 min (used to fit the model)
- `run2.csv`: idle 2 min, then 70%, 20%, 100%, 0% for 7.5 min each (used to test the model)

Fitted parameters: idle 33.17 C, full load 63.21 C, tau 78.1 s.

| | run1 (fit) | run2 (test) |
|---|---|---|
| RK4 RMSE | 2.54 C | 3.40 C |
| RK4 max error | 11.35 C | 10.96 C |

![run1](results/comparison.png)
![run2](results/comparison_holdout.png)

### Step size

| Step (s) | Euler max error (C) | RK4 max error (C) |
|---|---|---|
| 1 | 0.068 | 2.4e-09 |
| 5 | 0.349 | 1.6e-06 |
| 10 | 0.719 | 2.6e-05 |
| 30 | 2.43 | 2.6e-03 |
| 60 | 5.78 | 0.055 |
| 120 | 16.7 | 1.20 |
| 180 | 31.7 | 7.33 |

![step size](results/step_size.png)

TODO: answer the main question in my own words.

## Acknowledgements

TODO: list anyone (or any tool) that helped with which parts.
