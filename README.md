# wbk-data-analysis

Measuring, generating and analyzing distance measurements of an inductive sensor on an oscillating part.
Three parts, connected through **CSV files in the same format**:

```
IO-Link Monitor  ──►  CSV (real measurement)  ──┐
                                                ├──►  csv_analysing.ipynb  ──►  start/end, harmonic fit, max/min
Generator        ──►  CSV (synthetic)         ──┘
```

| Part | Folder / file | Purpose |
|---|---|---|
| **Monitor** | `IO-Link Monitor/` | Show sensors on the ifm master live, calibrate them, export as CSV (UI and docs in German) |
| **Generator** | `Analysis/synthetic_data.py` | Create an artificial CSV with a known "truth" to test the analysis |
| **Analysis** | `csv_analysing.ipynb` | Find the oscillation in the CSV, fit it with sine + overtones, determine max/min |

## Folder structure

| Path | Content |
|---|---|
| `IO-Link Monitor/` | Monitor (Python, standard library only), launchers for Linux/macOS/Windows, its own `README.md` with all details |
| `Analysis/synthetic_data.py` | Generator |
| `Analysis/synthetic_settings.json` | **Input** of the generator (change values here) |
| `Analysis/synthetic.csv` | **Output** of the generator, rewritten on every run |
| `csv_analysing.ipynb` | Analysis (Jupyter notebook, runs in VS Code) |
| `Input_csv/inductive_1.csv` | Real measurement (about 2,190 rows, 60 ms grid) |
| `Input_csv/referenz.csv` | **Reference** for the phase comparison (currently synthetic, start phase 0°; replace it with a real measurement) |
| `Analysis/test_phase_10.csv`, `test_phase_20.csv` | Synthetic test files: no ramp-up, same frequency, lag the reference by 10° / 20° (start phase 350° / 340°) |

## The shared CSV format

Exported by the monitor and replicated by the generator: `;`-separated, decimal comma, UTF-8 with BOM.
The column names are German because the monitor writes them that way.

| Column | Meaning |
|---|---|
| `zeitstempel` | Timestamp: ISO time with milliseconds |
| `unix_zeit` | Unix time in seconds (dot as decimal separator); the notebook derives the time axis from it |
| `abstand_mm` | Distance: calibrated, in mm |
| `rohwert_digits`, `rohwert_hex` | Raw value from the IO-Link process data |
| `schaltausgang` | Switching output bit, if configured (otherwise empty) |
| last column | Decoding and calibration the file was created with |

With an active reference sensor, the monitor adds further columns with the prefix `ref_`. The notebook only needs `unix_zeit` and `abstand_mm`.

## 1. IO-Link Monitor

Web dashboard (default `http://localhost:8080`) for IO-Link sensors on an **ifm AL1102** master (IoT Core API over HTTP).

- **Views:** Induktiv (inductive, distance calibration; the value of the reference sensor is shown below the chart), Referenz (reference, settings of the second inductive sensor), Verbindung (connection: master, ports, network).
- **Features:** live graph, min/max/noise, calibration (inductive: piecewise linear or best-fit line, zero point), process data decoding, CSV export.
- **Start:** `IO-Link Monitor/Start_Linux.sh`, `Start_macOS.command` or `Start_Windows.bat`, or directly `python3 iolink_monitor.py`.
- **Limit:** the IoT Core API allows at most about **16.7 Hz** (60 ms per request).
- While the monitor is running, the master does not answer a second connection.
- Hardware, network, API, operation, test status: **`IO-Link Monitor/README.md`** (German).

## 2. Generator for synthetic data

`Analysis/synthetic_data.py` creates a CSV in the monitor format with a sequence like in the real measurement:
**constant start (at the value of the curve at the start phase) → switch-on (optionally with ramp-up) → steady operation → switch-off → constant end.**

```bash
python3 Analysis/synthetic_data.py                  # reads Analysis/synthetic_settings.json
python3 Analysis/synthetic_data.py --phase-deg 90   # option overrides for this run only
```

- **Settings** are in `synthetic_settings.json` (if missing, it is created with default values). Currently: 1/60 Hz, 60 ms polling, switch-on at 60 s without ramp-up, switch-off at 360 s, center position 2.0 mm, amplitude 0.5 mm, noise 0.004 mm.
- **Signal:** fundamental plus 2nd and 3rd harmonic (12 % and 5 %, so not a perfect sine), noise, tiny drift (0.0002 mm/s) and quantization to 1 digit = 0.25 µm.
- **Further settings:** start phase, ramp-up and ramp-down duration, trailing time, timestamp jitter, random seed (`--help` shows all options).
- **Console output:** max/min and their times for the **noise-free** curve in steady operation, to check the analysis against (the drift is not included).

## 3. Analysis (`csv_analysing.ipynb`)

Requirement: Python with `pandas`, `numpy`, `matplotlib` and Jupyter (e.g. VS Code with a Python kernel).
The cells run **in order** and build on each other.

| Cell | Purpose | Settings |
|---|---|---|
| 0 | **All functions** (no output): `load_csv`, `trim_to_range`, `find_start_end`, `refine_start`, `fit_section`, `evaluate_fit`, `extrema_times`, `phase_shift` and the plot helpers; the containers `Curve` (one measurement) and `Fit` (fit result) | – |
| 1 | **Settings and data:** reads the reference and the measurement into the list `curves` | files, `below_mm`, `manual_offset(_end)`, `step_mm`, `search_window_ms`, `noise_mm`, `start_method`, `teeth`, `measure_duration_s`, `n_harmonics`, `trend` |
| 2 | **Step 1, initial state:** both data frames and the raw curves | – |
| 3 | **Step 2, start and end point:** cut to the measuring range, start point from the knee or from the fit (see below), end point, overview plot and zoom on the start | see cell 1 |
| 4 | **Step 3, fit:** sine + overtones between start and end point, max/min with phase in degrees, plot with extrema, periods overlaid (drift subtracted), table with RMSE, R² and phases for 1 to 6 harmonics | see cell 1 |
| 5 | **Step 4, phase shift:** shift of max and min of the measurement relative to the reference, in degrees (always counted in positive direction = extrema earlier than the reference), the resulting rotation of the whole gear as text, i.e. how far it has to be turned back, plus a table of the phases of max and min of both files, each per tooth (one oscillation period) and per rotation (divided by `teeth`; 0 … 360°/`teeth`, assuming the rotation is positive and smaller than one tooth) | – |

Cells 2-4 treat reference and measurement identically, one subplot each. Everything is set in cell 1; the cells only call the functions from cell 0.

- **Reference:** `Input_csv/referenz.csv` (currently synthetic, start phase 0°).
- **Measurement:** `measurement_file` in cell 1. Test files: `Analysis/test_phase_10.csv` (they lag the reference, so with `teeth = 1` expected 350°) and `Analysis/test_phase_20.csv` (expected 340°); measured within about 0.1° on these synthetic files, and the notebook currently shows `test_phase_20`.
- **Cut (cell 3):** from the first row below `below_mm`, then the manual limits `manual_offset` (left) and `manual_offset_end` (right, `None` = until the end), in ms since measurement start.
- **Start point (cell 3):** *Coarse:* a sliding time window finds the first moment at which the change exceeds `step_mm`; from there the search goes back to the **knee**, the last point that deviates at most `noise_mm` from the flat base level (rest level). `search_window_ms` must include the flat part before the knee. *Refined:* the oscillation starts without a jump, i.e. the rest level equals the value of the curve at the start phase, so the knee is only a soft transition and is found too late (up to about 25° of phase, depending on the start phase). The fit does not depend on the exact start point, so it is extended backwards to the rest level: the start point is where it meets the rest level (`refine_start`; of all crossings and extrema around the coarse start the one is taken whose model "rest level before, fit after" matches the data best). The start point may lie between two samples. `start_method` in cell 1 selects which of the two is used for the fit and the phases: `"change"` = the knee (measured change), `"intersection"` = the refined point (default). The end point is the first sample `measure_duration_s` after the coarse start point.
- **Fit (cell 4):** Only the section between start and end point is fitted. Because the frequency is known, the fit is linear (least squares on a constant plus cos/sin per harmonic), without guessing and without convergence problems. Max and min come from the **fitted curve** over one period, not from individual samples. Keep `n_harmonics` small (e.g. 3), otherwise noise gets fitted. The frequency is not entered directly: it is `teeth / measure_duration_s` (printed below cell 1), so `measure_duration_s` must be the real duration of the oscillation (one revolution of the gear).
- **Choosing `n_harmonics` (table in cell 4):** the table fits every curve with 1 to 6 harmonics. Increase `n_harmonics` until the RMSE hardly drops any more (about the noise of the sensor) and the phases of max/min stay stable; the used value is printed in bold. On the synthetic files 3 is enough (the generator contains 2 overtones).
- **Period plot (cell 4):** Every point is sorted in at its phase and colored by period number. If the colors lie on top of each other, frequency and timestamps are correct. If they fan out, the frequency is slightly wrong or the signal drifts.
- **Phase shift (cell 5):** shift = phase of the reference − phase of the measurement, taken modulo 360° (0° … 360°). The phase is measured from each file's own start point (0°), so the result depends on how precisely the start point is found.

### Switching between data sources
Change `measurement_file` in cell 1 (e.g. `Analysis/synthetic.csv` or `Input_csv/inductive_1.csv`). Note that `inductive_1.csv` needs its own cut and start point settings: with the settings for the synthetic files the fit there is poor (R² ≈ 0.89, end point missing).

## Assumptions and limits
- Timestamps are correct, the frequency is known and set precisely. Otherwise the overlay smears.
- The fit contains a linear drift term (`trend`), but no other trend. Max/min are averages over all periods, not per period. The flat part before the oscillation is assumed to drift with the same rate.
- Cell 1 assumes that the measurement starts below 6 mm.
- Sampling at 60 ms (16.7 Hz) limits the time resolution of fast signals.

## Open points
- Determine the **switch-on time**: fit the stable operation, then trace the deviation backwards until the signal "breaks away". The switch-on time is a generator setting (`switch_on_s`).
- **Time position of the extrema:** the fit now provides it (cell 4, plot and printed phases); a numerical comparison with the extrema of the measured data per period is still missing.
- The phase shift to `referenz.csv` is built in (cell 5). Its accuracy is limited by the start point: on simulated continuous starts the refined start point is within about 0.3° without drift and within about 2° with the generator's drift and noise; the worst case is a start in the extremum (270° in the simulation, about 8° with drift). Real data is still untested. Still missing: the phase difference of two measurements recorded simultaneously via the reference sensor (see `IO-Link Monitor/README.md`).
