import csv
import multiprocessing as mp
import os
import time

SENSOR_NAMES = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz")
PREFERRED_LABELS = ("Package id 0", "Tctl", "Tdie")


def read_cpu_temp(sensor=None):
    import psutil

    if not hasattr(psutil, "sensors_temperatures"):
        raise RuntimeError("psutil can't read CPU temperatures on this OS, run the recorder on Linux")
    readings = psutil.sensors_temperatures()
    for name in [sensor] if sensor else SENSOR_NAMES:
        entries = readings.get(name)
        if not entries:
            continue
        for entry in entries:
            if entry.label in PREFERRED_LABELS:
                return entry.current
        return entries[0].current
    found = ", ".join(readings) or "none"
    raise RuntimeError(f"couldn't find a CPU temperature sensor (found: {found}), pick one with --sensor")


def burn(level, stop, window=0.1):
    while not stop.is_set():
        busy = window * level.value / 100.0
        end = time.perf_counter() + busy
        while time.perf_counter() < end:
            pass
        time.sleep(window - busy)


def record(schedule, out_path, sensor=None, workers=None):
    import psutil

    read_cpu_temp(sensor)
    level = mp.Value("d", 0.0)
    stop = mp.Event()
    procs = [
        mp.Process(target=burn, args=(level, stop), daemon=True)
        for _ in range(workers or os.cpu_count() or 1)
    ]
    for p in procs:
        p.start()

    step_loads = schedule.step_loads()
    try:
        with open(out_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["time_s", "load_pct", "temp_c"])
            psutil.cpu_percent(None)
            start = time.monotonic()
            writer.writerow([0.0, 0.0, read_cpu_temp(sensor)])

            for k, target in enumerate(step_loads, start=1):
                level.value = target
                wait = start + k - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                load = psutil.cpu_percent(None)
                temp = read_cpu_temp(sensor)
                writer.writerow([round(time.monotonic() - start, 3), load, temp])
                f.flush()
                if k % 10 == 0:
                    print(f"{k:5d}/{len(step_loads)} s  target {target:5.1f}%  load {load:5.1f}%  {temp:5.1f} C")
    finally:
        stop.set()
        for p in procs:
            p.join(timeout=1)
