#!/usr/bin/env python3
"""Generates a synthetic CSV in the format of the IO-Link Monitor (inductive, calibrated).

Sequence: constant start -> switch-on (wave starts) -> steady operation (slightly imperfect sine) -> switch-off -> constant end.

Files (all in the Analysis/ folder):
  <name>_settings.json  INPUT. Change the values here. Never overwritten; if missing, it is created with default values.
  <name>.csv            OUTPUT, rewritten on every run.
  <name>_truth.json     OUTPUT: the true values (switch-on time, max/min) for cross-checking, rewritten on every run.
Command line options (e.g. --phase-deg 90) override the settings for this run only.
"""
import argparse, csv, json, os, math, random
from datetime import datetime

# JSON key: (default value, command line option, description)
SETTINGS = {
    "freq_hz":         (1 / 60, "--freq",       "oscillation frequency in Hz"),
    "polling_ms":      (60.0,   "--polling-ms", "polling interval between samples in ms (60 ms = 16.67 Hz like the real data)"),
    "start_phase_deg": (0.0,    "--phase-deg",  "start phase of the wave at switch-on in degrees"),
    "switch_on_s":     (30.0,   "--switch-on",  "switch-on time in s (constant before)"),
    "ramp_up_s":       (90.0,   "--ramp-up",    "duration of the ramp-up in s (0 = full amplitude immediately)"),
    "switch_off_s":    (420.0,  "--switch-off", "switch-off time in s"),
    "ramp_down_s":     (10.0,   "--ramp-down",  "duration of the switch-off in s"),
    "trailing_s":      (30.0,   "--trailing",   "constant end after switch-off in s"),
    "offset_mm":       (2.0,    "--offset",     "center position in mm"),
    "amplitude_mm":    (0.5,    "--amplitude",  "amplitude of the fundamental in mm"),
    "noise_mm":        (0.004,  "--noise",      "noise (standard deviation) in mm"),
    "jitter_s":        (0.0,    "--jitter",     "timestamp jitter (std. dev.) in s, 0 = exact grid like in the real data"),
    "seed":            (1,      "--seed",       "random seed"),
}

folder = os.path.dirname(os.path.abspath(__file__))
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
for key, (default, opt, help_text) in SETTINGS.items():
    p.add_argument(opt, dest=key, type=type(default), default=None, help=f"{help_text} (default {default:g})")
p.add_argument("--output", default="synthetic.csv", help="name of the CSV in the Analysis/ folder")
a = p.parse_args()

csv_path = os.path.join(folder, a.output)  # absolute paths stay absolute
base = csv_path[:-4] if csv_path.endswith(".csv") else csv_path
settings_path, truth_path = base + "_settings.json", base + "_truth.json"

if os.path.exists(settings_path):
    with open(settings_path, encoding="utf-8") as f:
        file_settings = json.load(f)
    settings_status = "read"
else:
    file_settings = {k: v[0] for k, v in SETTINGS.items()}
    with open(settings_path, "w", encoding="utf-8") as f:
        json.dump(file_settings, f, indent=2, ensure_ascii=False)
    settings_status = "newly created with default values"

s, overridden = {}, []
for key, (default, opt, _) in SETTINGS.items():
    cli = getattr(a, key)
    s[key] = type(default)(cli if cli is not None else file_settings.get(key, default))
    if cli is not None:
        overridden.append(f"{opt} {cli:g}")
unknown = [k for k in file_settings if k not in SETTINGS]
if unknown:
    print(f"Warning: unknown keys in {os.path.basename(settings_path)} are ignored: {', '.join(unknown)}")

rng = random.Random(s["seed"])
t_on = s["switch_on_s"]
t_full = t_on + s["ramp_up_s"]
t_off = s["switch_off_s"]
t_end = t_off + s["ramp_down_s"] + s["trailing_s"]
if t_off < t_full:
    raise SystemExit(f"Error: switch_off_s ({t_off:g}) is before the end of the ramp-up ({t_full:g} = switch_on_s + ramp_up_s).")
phi0 = math.radians(s["start_phase_deg"])

def smooth(x):  # smooth rise from 0 to 1
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def signal(t):
    env = smooth((t - t_on) / max(s["ramp_up_s"], 1e-9)) * (1 - smooth((t - t_off) / max(s["ramp_down_s"], 1e-9)))
    ph = 2 * math.pi * s["freq_hz"] * (t - t_on) + phi0
    # not quite perfect sine: 2nd and 3rd harmonic
    wave = math.sin(ph) + 0.12 * math.sin(2 * ph + 0.7) + 0.05 * math.sin(3 * ph - 0.4)
    return s["offset_mm"] + s["amplitude_mm"] * env * wave

# time axis with (optional) jitter, starting at a "real" Unix time
dt = s["polling_ms"] / 1000
n = int(t_end / dt)
t, last = [], -1.0
for i in range(n):
    ti = max(i * dt + rng.gauss(0, s["jitter_s"]), last)
    t.append(ti)
    last = ti
mm = [signal(ti) + rng.gauss(0, s["noise_mm"]) + 0.0002 * ti for ti in t]  # tiny drift
digits = [round(m * 4000) for m in mm]  # 16 bit, 1 digit = 0.25 µm
mm_q = [d / 4000 for d in digits]
unix0 = datetime(2026, 12, 2, 10, 0, 0).timestamp()

# decimal comma and German column names: same format as the IO-Link Monitor export
dec = lambda x, d: f"{x:.{d}f}".replace(".", ",")
with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["zeitstempel", "unix_zeit", "abstand_mm", "rohwert_digits", "schaltausgang", "rohwert_hex",
                "SYNTHETIC: decoding bit 0+16 unsigned; 4000 digits = 1 mm"])
    for ti, d, m in zip(t, digits, mm_q):
        ts = unix0 + ti
        w.writerow([datetime.fromtimestamp(ts).isoformat(timespec="milliseconds"), f"{ts:.3f}",
                    dec(m, 4), d, "", f"{d:04X}"])

# truth: max/min of the noise-free curve in steady operation (after the ramp-up)
tf = [t_full + k * 0.001 for k in range(int((t_off - t_full) / 0.001))]
sv = [signal(x) for x in tf]
imax, imin = sv.index(max(sv)), sv.index(min(sv))
truth = dict(switch_on_s=t_on, ramp_up_end_s=t_full, switch_off_s=t_off, unix_start=unix0,
             max_mm=sv[imax], min_mm=sv[imin], t_max_s=tf[imax], t_min_s=tf[imin], used_settings=s)
with open(truth_path, "w", encoding="utf-8") as f:
    json.dump(truth, f, indent=2, ensure_ascii=False)

print(f"Settings: {settings_path} ({settings_status})" + (f", overridden by option: {', '.join(overridden)}" if overridden else ""))
print(f"CSV:      {csv_path}  ({n} rows, {t_end:.0f} s, polling {s['polling_ms']:g} ms = {1/dt:.2f} Hz, start phase {s['start_phase_deg']:g}°)")
print(f"Truth:    {truth_path}")
print(f"Max {truth['max_mm']:.4f} mm at {truth['t_max_s']:.2f} s, min {truth['min_mm']:.4f} mm at {truth['t_min_s']:.2f} s, switch-on at {t_on:g} s")
print("✔ Generation successful")
