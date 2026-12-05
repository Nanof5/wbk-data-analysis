# -*- coding: utf-8 -*-
"""
Created on Fri Dec  4 00:10:03 2026

@author: hasan
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import json
from pathlib import Path

folder = Path(__file__).resolve().parent

# Read synthetic measurements
df = pd.read_csv(folder / "synthetic.csv",
                 sep=";", decimal=",")

# Read simulation settings
with open(folder / "synthetic_settings.json") as file:
    settings = json.load(file)

# Extract time and distance
t = df["unix_zeit"].astype(float).to_numpy()
t = t - t[0]

d = df["abstand_mm"].to_numpy()

# Calculate sampling parameters
fs = 1 / np.mean(np.diff(t))
f = settings["freq_hz"]

points_per_tooth = fs / f

print("Sampling frequency:", fs)
print("Signal frequency:", f)
print("Points per tooth:", points_per_tooth)

# Plot measurements
plt.plot(t, d)
plt.xlabel("Time [s]")
plt.ylabel("Distance [mm]")
plt.grid()
plt.show()

#%% Select steady operation

start = settings["switch_on_s"] + settings["ramp_up_s"]
end = settings["switch_off_s"]

mask = (t > start) & (t < end)

t_steady = t[mask]
d_steady = d[mask]

plt.figure()
plt.plot(t_steady, d_steady)
plt.xlabel("Time [s]")
plt.ylabel("Distance [mm]")
plt.title("Steady operation")
plt.grid()
plt.show()

#%% Harmonic fitting

def design(t, f, n):
    columns = [np.ones_like(t)]

    for k in range(1, n + 1):
        w = 2 * np.pi * k * f * t
        columns += [np.cos(w), np.sin(w)]

    return np.column_stack(columns)


def fit_harmonics(t, y, f, n):
    coefficients, *_ = np.linalg.lstsq(
        design(t, f, n), y, rcond=None
    )

    return coefficients


n_harmonics = 3

coefficients = fit_harmonics(t_steady, d_steady,
                            f, n_harmonics)

d_fit = design(t_steady, f, n_harmonics) @ coefficients

plt.figure()
plt.plot(t_steady, d_steady, ".", markersize=2,
         label="Measurements")
plt.plot(t_steady, d_fit, color="red",
         label="Harmonic fit")

plt.xlabel("Time [s]")
plt.ylabel("Distance [mm]")
plt.title("Harmonic fitting")
plt.legend()
plt.grid()
plt.show()

print("Coefficients:", coefficients)

#%% Find the maximum of the fitted curve

phase = np.linspace(0, 1, 100000, endpoint=False)

t_fine = phase / f

d_fine = design(t_fine, f, n_harmonics) @ coefficients

max_index = np.argmax(d_fine)

phase_max = phase[max_index] * 360

print("Phase of maximum:", phase_max, "degrees")

plt.figure()
plt.plot(phase * 360, d_fine)
plt.scatter(phase_max, d_fine[max_index],
            color="red", label="Maximum")

plt.xlabel("Phase [degrees]")
plt.ylabel("Distance [mm]")
plt.title("Fitted curve over one period")
plt.legend()
plt.grid()
plt.show()

#%% Compare with ground truth

with open(folder / "synthetic_truth.json") as file:
    truth = json.load(file)

t_max_true = truth["t_max_s"]

phase_true = (t_max_true * f * 360) % 360

phase_error = (phase_max - phase_true + 180) % 360 - 180

n_teeth = 23

angular_error = abs(phase_error) / n_teeth

print("True phase:", phase_true, "degrees")
print("Estimated phase:", phase_max, "degrees")
print("Signal phase error:", abs(phase_error), "degrees")
print("Physical angular error:", angular_error, "degrees")

#%% Downsampling

step = 100

t_reduced = t_steady[::step]
d_reduced = d_steady[::step]

fs_reduced = 1 / np.mean(np.diff(t_reduced))

points_reduced = fs_reduced / f

print("Original number of measurements:", len(t_steady))
print("Reduced number of measurements:", len(t_reduced))
print("Reduced sampling frequency:", fs_reduced)
print("Points per tooth:", points_reduced)

plt.figure()

plt.plot(t_steady, d_steady,
         color="gray", alpha=0.5,
         label="Original measurements")

plt.scatter(t_reduced, d_reduced,
            color="blue", s=20,
            label="Reduced measurements")

plt.xlabel("Time [s]")
plt.ylabel("Distance [mm]")
plt.title("Downsampling")
plt.legend()
plt.grid()
plt.show()

#%% Fit reduced measurements

coefficients_reduced = fit_harmonics(
    t_reduced, d_reduced, f, n_harmonics
)

d_fit_reduced = (
    design(t_steady, f, n_harmonics)
    @ coefficients_reduced
)

plt.figure()

plt.scatter(t_reduced, d_reduced,
            color="blue", s=20,
            label="Reduced measurements")

plt.plot(t_steady, d_fit_reduced,
         color="red",
         label="Harmonic fit")

plt.plot(t_steady, d_steady,
         color="gray", alpha=0.4,
         label="Original measurements")

plt.xlabel("Time [s]")
plt.ylabel("Distance [mm]")
plt.title("Harmonic fit with reduced measurements")
plt.legend()
plt.grid()
plt.show()

#%% Angular error after downsampling

d_fine_reduced = (
    design(t_fine, f, n_harmonics)
    @ coefficients_reduced
)

max_index_reduced = np.argmax(d_fine_reduced)

phase_max_reduced = phase[max_index_reduced] * 360

phase_error_reduced = (
    (phase_max_reduced - phase_true + 180) % 360 - 180
)

angular_error_reduced = abs(phase_error_reduced) / n_teeth

print("Points per tooth:", points_reduced)
print("True phase:", phase_true)
print("Estimated phase:", phase_max_reduced)
print("Original angular error:", angular_error)
print("Reduced angular error:", angular_error_reduced)

#%% Effect of sampling offset

errors = []

for offset in range(100):

    t_reduced = t_steady[offset::100]
    d_reduced = d_steady[offset::100]

    coefficients_reduced = fit_harmonics(
        t_reduced, d_reduced, f, n_harmonics
    )

    d_fine_reduced = (
        design(t_fine, f, n_harmonics)
        @ coefficients_reduced
    )

    phase_estimated = phase[np.argmax(d_fine_reduced)] * 360

    error = (phase_estimated - phase_true + 180) % 360 - 180

    errors.append(abs(error) / n_teeth)

print("Minimum error:", np.min(errors))
print("Maximum error:", np.max(errors))
print("Mean error:", np.mean(errors))
print("Standard deviation:", np.std(errors))
print("95th percentile:", np.percentile(errors, 95))

plt.figure()
plt.plot(range(100), errors, marker=".", linewidth=1)

plt.axhline(angular_error, color="red",
            linestyle="--", label="Original error")

plt.xlabel("Sampling offset")
plt.ylabel("Physical angular error [degrees]")
plt.title("Influence of sampling offset")
plt.legend()
plt.grid()
plt.show()

#%% Sampling sensitivity function

phase_grid = np.linspace(0, 1, 20000, endpoint=False)
time_grid = phase_grid / f

X_fine = design(time_grid, f, n_harmonics)


def evaluate_sampling(step, offset):

    # Reduce the measurements
    t_sample = t_steady[offset::step]
    d_sample = d_steady[offset::step]

    # Construct the design matrix
    X = design(t_sample, f, n_harmonics)

    # Check numerical stability
    condition = np.linalg.cond(X)

    if len(t_sample) < 2 * n_harmonics + 1:
        return np.nan

    if condition > 1e6:
        return np.nan

    # Harmonic fitting
    coeff = fit_harmonics(
        t_sample, d_sample, f, n_harmonics
    )

    # Find the maximum
    d_curve = X_fine @ coeff

    phase_estimated = (
        phase_grid[np.argmax(d_curve)] * 360
    )

    # Calculate physical angular error
    error = (phase_estimated - phase_true + 180) % 360 - 180

    return abs(error) / n_teeth

#%% Sampling sensitivity analysis

steps = [1, 10, 20, 40, 50, 100, 125,
         143, 167, 200, 244, 250, 251, 333]

results = []

for step in steps:

    errors = []

    for offset in range(step):

        error = evaluate_sampling(step, offset)

        errors.append(error)

    errors = np.array(errors)

    # Remove invalid results
    valid_errors = errors[np.isfinite(errors)]

    points = fs / (step * f)

    result = {
        "Points per tooth": points,
        "Downsampling step": step,
        "Total tests": len(errors),
        "Valid tests": len(valid_errors)
    }

    if len(valid_errors) > 0:

        result["Mean error"] = np.mean(valid_errors)
        result["Std error"] = np.std(valid_errors)
        result["95th percentile"] = np.percentile(valid_errors, 95)
        result["Max error"] = np.max(valid_errors)

    else:

        result["Mean error"] = np.nan
        result["Std error"] = np.nan
        result["95th percentile"] = np.nan
        result["Max error"] = np.nan

    results.append(result)

results_df = pd.DataFrame(results)

print(results_df.to_string(index=False))

#%% Sampling sensitivity plots

plt.figure(figsize=(9, 5))

plt.plot(
    results_df["Points per tooth"],
    results_df["Mean error"],
    "o-", label="Mean error"
)

plt.plot(
    results_df["Points per tooth"],
    results_df["95th percentile"],
    "s-", label="95th percentile"
)

plt.plot(
    results_df["Points per tooth"],
    results_df["Max error"],
    "^-", label="Maximum error"
)

plt.xscale("log")

plt.xlabel("Measurements per tooth")
plt.ylabel("Physical angular error [degrees]")
plt.title("Sampling sensitivity analysis")

plt.legend()
plt.grid(True, which="both", alpha=0.3)
plt.tight_layout()
plt.show()

#%% Generate synthetic data at realistic RPM

import subprocess
import sys
import tempfile
import os

fs_test = 15.57
rpm_test = 10
rotations = 3

f_test = rpm_test * n_teeth / 60

duration = rotations * 60 / rpm_test

switch_on = 2
switch_off = switch_on + duration

start_phase = 355

with tempfile.TemporaryDirectory() as temp_dir:

    output_path = Path(temp_dir) / "test.csv"

    command = [
        sys.executable,
        str(folder / "synthetic_data.py"),
        "--freq", str(f_test),
        "--polling-ms", str(1000 / fs_test),
        "--switch-on", str(switch_on),
        "--switch-off", str(switch_off),
        "--ramp-up", "0",
        "--ramp-down", "0",
        "--trailing", "1",
        "--phase-deg", str(start_phase),
        "--noise", "0.004",
        "--jitter", "0",
        "--seed", "1",
        "--output", str(output_path)
    ]

    subprocess.run(
        command,
        check=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}
    )

    df_test = pd.read_csv(
        output_path, sep=";", decimal=","
    )

t_test = df_test["unix_zeit"].astype(float).to_numpy()
t_test = t_test - t_test[0]

d_test = df_test["abstand_mm"].astype(float).to_numpy()

print("RPM:", rpm_test)
print("Tooth frequency:", f_test)
print("Points per tooth:", fs_test / f_test)
print("Rotation duration:", 60 / rpm_test)
print("Total rotation time:", duration)

plt.figure(figsize=(12, 5))
plt.plot(t_test, d_test, ".-", markersize=4)
plt.xlabel("Time [s]")
plt.ylabel("Distance [mm]")
plt.title("Synthetic measurements at realistic RPM")
plt.grid()
plt.show()

#%% Overlay tooth periods

mask_test = (t_test > switch_on) & (t_test < switch_off)

t_active = t_test[mask_test] - switch_on
d_active = d_test[mask_test]

phase_test = (t_active * f_test) % 1

plt.figure()
plt.scatter(phase_test * 360, d_active, s=12)

plt.xlabel("Signal phase [degrees]")
plt.ylabel("Distance [mm]")
plt.title("Combined tooth periods at 10 RPM")
plt.grid()
plt.show()

print("Total measurements:", len(t_active))

#%% Fit combined tooth periods

coeff_test = fit_harmonics(
    t_active, d_active, f_test, n_harmonics
)

phase_fine = np.linspace(0, 1, 100000, endpoint=False)

t_fine_test = phase_fine / f_test

d_fit_test = (
    design(t_fine_test, f_test, n_harmonics)
    @ coeff_test
)

max_index_test = np.argmax(d_fit_test)

phase_max_test = phase_fine[max_index_test] * 360

plt.figure()

plt.scatter(phase_test * 360, d_active,
            s=12, label="Measurements")

plt.plot(phase_fine * 360, d_fit_test,
         color="red", label="Harmonic fit")

plt.scatter(phase_max_test, d_fit_test[max_index_test],
            color="green", s=60, label="Maximum")

plt.xlabel("Signal phase [degrees]")
plt.ylabel("Distance [mm]")
plt.title("Harmonic fit at 10 RPM")
plt.legend()
plt.grid()
plt.show()

print("Estimated phase:", phase_max_test)

#%% Angular error at realistic RPM

p = 2 * np.pi * phase_fine + np.deg2rad(start_phase)

d_true_test = 2 + 0.5 * (
    np.sin(p)
    + 0.12 * np.sin(2 * p + 0.7)
    + 0.05 * np.sin(3 * p - 0.4)
)

phase_true_test = phase_fine[np.argmax(d_true_test)] * 360

phase_error_test = (
    (phase_max_test - phase_true_test + 180) % 360 - 180
)

angular_error_test = abs(phase_error_test) / n_teeth

print("True phase:", phase_true_test)
print("Estimated phase:", phase_max_test)
print("Signal phase error:", abs(phase_error_test))
print("Physical angular error:", angular_error_test)

#%% Effect of number of rotations

rotation_time = 60 / rpm_test

rotation_results = []

X_fine_test = design(t_fine_test, f_test, n_harmonics)

for n_rotations in [1, 2, 3]:

    duration = n_rotations * rotation_time

    mask = t_active < duration

    t_sample = t_active[mask]
    d_sample = d_active[mask]

    X = design(t_sample, f_test, n_harmonics)
    condition = np.linalg.cond(X)

    if len(t_sample) < 2 * n_harmonics + 1 or condition > 1e6:
        error = np.nan

    else:
        coeff = fit_harmonics(
            t_sample, d_sample, f_test, n_harmonics
        )

        d_curve = X_fine_test @ coeff

        estimated_phase = phase_fine[np.argmax(d_curve)] * 360

        error = (estimated_phase - phase_true_test + 180) % 360 - 180

        error = abs(error) / n_teeth

    rotation_results.append({
        "Rotations": n_rotations,
        "Time [s]": duration,
        "Measurements": len(t_sample),
        "Condition number": condition,
        "Angular error [deg]": error
    })

rotation_df = pd.DataFrame(rotation_results)

print(rotation_df.to_string(index=False))

#%% Synthetic data generation function

def generate_data(rpm, rotations, seed=1):

    frequency = rpm * n_teeth / 60

    duration = rotations * 60 / rpm

    start = 2
    end = start + duration

    with tempfile.TemporaryDirectory() as temp_dir:

        output_path = Path(temp_dir) / "test.csv"

        command = [
            sys.executable,
            str(folder / "synthetic_data.py"),
            "--freq", str(frequency),
            "--polling-ms", str(1000 / fs_test),
            "--switch-on", str(start),
            "--switch-off", str(end),
            "--ramp-up", "0",
            "--ramp-down", "0",
            "--trailing", "1",
            "--phase-deg", str(start_phase),
            "--offset", "2",
            "--amplitude", "0.5",
            "--noise", "0.004",
            "--jitter", "0",
            "--seed", str(seed),
            "--output", str(output_path)
        ]

        subprocess.run(
            command,
            check=True,
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}
        )

        data = pd.read_csv(
            output_path, sep=";", decimal=","
        )

    time = data["unix_zeit"].astype(float).to_numpy()
    time = time - time[0]

    distance = data["abstand_mm"].astype(float).to_numpy()

    mask = (time > start) & (time < end)

    return time[mask] - start, distance[mask], frequency

#%% Angular error function

X_phase = design(phase_fine, 1, n_harmonics)


def calculate_error(time, distance, frequency):

    X = design(time, frequency, n_harmonics)

    condition = np.linalg.cond(X)

    if len(time) < 2 * n_harmonics + 1:
        return np.nan, condition

    if condition > 1e6:
        return np.nan, condition

    coeff = fit_harmonics(
        time, distance, frequency, n_harmonics
    )

    curve = X_phase @ coeff

    estimated_phase = phase_fine[np.argmax(curve)] * 360

    error = (estimated_phase - phase_true_test + 180) % 360 - 180

    angular_error = abs(error) / n_teeth

    return angular_error, condition

#%% RPM and rotation sensitivity analysis

rpm_values = [2, 4, 6, 8, 10, 12, 15, 20]

rotation_values = [1, 2, 3]

results = []

for rpm in rpm_values:

    time, distance, frequency = generate_data(
        rpm, max(rotation_values)
    )

    points_per_tooth = fs_test / frequency

    for rotations in rotation_values:

        duration = rotations * 60 / rpm

        mask = time < duration

        t_sample = time[mask]
        d_sample = distance[mask]

        error, condition = calculate_error(
            t_sample, d_sample, frequency
        )

        results.append({
            "RPM": rpm,
            "Points per tooth": points_per_tooth,
            "Rotations": rotations,
            "Time [s]": duration,
            "Measurements": len(t_sample),
            "Condition number": condition,
            "Angular error [deg]": error
        })

rpm_df = pd.DataFrame(results)

print(rpm_df.round(6).to_string(index=False))

#%% RPM sensitivity plots

plt.figure(figsize=(9, 5))

for rotations in rotation_values:

    subset = rpm_df[rpm_df["Rotations"] == rotations]

    plt.plot(
        subset["RPM"],
        subset["Angular error [deg]"],
        "o-",
        label=f"{rotations} rotation(s)"
    )

plt.xlabel("Spindle speed [RPM]")
plt.ylabel("Physical angular error [degrees]")
plt.title("Influence of RPM and number of rotations")

plt.legend()
plt.grid()
plt.tight_layout()
plt.show()