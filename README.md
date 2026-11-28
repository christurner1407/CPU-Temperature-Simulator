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

The main goal of this project was to see if an ODE could accurately predict CPU temperature based on workload percentage. After comparing the model to actual data, I found that it worked pretty well for predicting the overall temperature but struggled with sudden changes in workload.

I collected data from an Intel i5 6500 running Proxmox during two separate 32 minute tests. I used the first run to fit the model and the second run to see how well it worked with new data. The fitted model predicted an idle temperature of 33.17°C, a full load temperature of 63.21°C and a time constant of 78.1 seconds.

For the first run, the model had an RMSE of 2.54°C. When I tested it on the second run, the RMSE increased to 3.40°C. This was only an increase of about 0.9°C even though the second test had a different workload pattern. The actual temperatures in the second run ranged from about 31°C to 65°C, so the error was around 10% of that temperature range. This showed that the model could still make reasonable predictions using data it had not been fitted on.

The biggest problem I noticed was how the model handled sudden workload changes. The maximum errors were 11.35°C for the first run and 10.96°C for the second run. Most of these errors happened right after the CPU workload increased or decreased. Looking at the first run, the CPU went from about 34°C to 52°C during the first minute at 100% load. Over the next nine minutes, it only increased another 13°C before reaching about 65°C. The model could not capture both of these heating rates with only one time constant. It reacted too slowly at first and leveled off too early.

The results at partial workloads were also less consistent. At 20%, 40% and 70% load, the temperature readings could change by several degrees from one second to the next, and once by as much as 10°C. The workload generator was running in 0.1 second bursts at full speed, so the temperature sensor may have been catching some of those bursts. The sensor also only reported whole degrees. Because of this, the model produced a smoother temperature curve instead of following every change in the measured data.

I also compared Euler's method and fourth order Runge Kutta (RK4) to see how accurately they solved the ODE. At a step size of one second, Euler's method had a maximum numerical error of 0.068°C compared to the exact solution, while RK4 had an error of about 0.0000000024°C. Both were much smaller than the 3.40°C error between the model and actual CPU temperatures. The RMSE values against the measured data were also almost identical at 3.400°C for Euler and 3.399°C for RK4. This showed that most of the error came from the model itself rather than the numerical methods.

I tested larger step sizes to see how each method behaved.

| Step size | Euler error | RK4 error |
|---|---|---|
| 1 second | 0.068°C | 2.4 × 10⁻⁹°C |
| 10 seconds | 0.72°C | 2.6 × 10⁻⁵°C |
| 60 seconds | 5.78°C | 0.055°C |
| 120 seconds | 16.7°C | 1.20°C |
| 180 seconds | 31.7°C | 7.33°C |

As the step size increased, Euler's method became much less accurate. Increasing the step size from 1 to 10 seconds made its error about ten times larger. RK4 was much more accurate and stayed below 0.1°C of numerical error through a 60 second step size. At 180 seconds, Euler's method became unstable because the step size was more than twice the model's time constant. Its error increased to over 30°C. Although RK4 sometimes had a slightly lower RMSE against the measured data at larger step sizes, this was likely because the larger steps smoothed out some of the noisy temperature readings. It did not mean that the larger steps were more accurate.

There were also some limitations with how I collected the data. I only tested one computer and completed two runs. The room temperature and fan speed were not controlled during testing. The Proxmox host also had other applications running during the test, which could have affected CPU usage. I shut down the Home Assistant VM during the tests to reduce some of that extra activity.

Overall, I found that a first order ODE can give a reasonable prediction of CPU temperature based on workload percentage, especially when estimating the temperature the CPU will settle at and how long it takes to get there. However, it does not accurately capture the quick temperature changes that happen when workload suddenly increases or decreases. I think the main reason is that the CPU die heats up much faster than the heatsink, while my model treats both as one thermal system. A possible improvement would be to use two ODEs, one for the CPU die and another for the heatsink. This could allow the model to account for the different heating and cooling rates and potentially give better predictions.

### Graphs

Run 1, used to fit the model:

![run1](results/comparison.png)

Run 2, new data:

![run2](results/comparison_holdout.png)

Step size test:

![step size](results/step_size.png)

The raw data is in `data/run1.csv` and `data/run2.csv`.

## Acknowledgements

Claude (Anthropic's AI assistant) helped write the code, the tests and the GitHub Actions workflow, ran the data recording on my home lab machine over SSH, and helped analyze the results.

TODO: add anything else, and anyone else who helped.
