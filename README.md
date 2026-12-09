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
| `Analysis/synthetic_truth.json` | **Output** of the generator: the true values for cross-checking |
| `csv_analysing.ipynb` | Analysis (Jupyter notebook, runs in VS Code) |
| `Input_csv/inductive_1.csv` | Real measurement (about 2,190 rows, 60 ms grid) |
| `Input_csv/referenz.csv` | **Reference** for the phase comparison (currently synthetic, start phase 0°; replace it with a real measurement) |
| `Analysis/test_phase_60.csv`, `test_phase_150.csv` | Synthetic test files: no ramp-up, same frequency, start phase 60° / 150° |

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

- **Views:** Temperatur (temperature, autosen AT001), Induktiv (inductive, distance calibration), Referenz (reference, second inductive sensor), Verbindung (connection: master, ports, network).
- **Features:** live graph, min/max/noise, calibration (temperature 1-/2-point/manual; inductive piecewise linear or best-fit line, zero point), process data decoding, CSV export.
- **Start:** `IO-Link Monitor/Start_Linux.sh`, `Start_macOS.command` or `Start_Windows.bat`, or directly `python3 iolink_monitor.py`.
- **Limit:** the IoT Core API allows at most about **16.7 Hz** (60 ms per request).
- While the monitor is running, the master does not answer a second connection.
- Hardware, network, API, operation, test status: **`IO-Link Monitor/README.md`** (German).

## 2. Generator for synthetic data

`Analysis/synthetic_data.py` creates a CSV in the monitor format with a sequence like in the real measurement:
**constant start → switch-on (optionally with ramp-up) → steady operation → switch-off → constant end.**

```bash
python3 Analysis/synthetic_data.py                  # reads Analysis/synthetic_settings.json
python3 Analysis/synthetic_data.py --phase-deg 90   # option overrides for this run only
```

- **Settings** are in `synthetic_settings.json` (if missing, it is created with default values). Currently: 1/60 Hz, 60 ms polling, switch-on at 60 s without ramp-up, switch-off at 360 s, center position 2.0 mm, amplitude 0.5 mm, noise 0.004 mm.
- **Signal:** fundamental plus 2nd and 3rd harmonic (12 % and 5 %, so not a perfect sine), noise, tiny drift (0.0002 mm/s) and quantization to 1 digit = 0.25 µm.
- **Further settings:** start phase, ramp-up and ramp-down duration, trailing time, timestamp jitter, random seed (`--help` shows all options).
- **`synthetic_truth.json`:** switch-on time, switch-off time, max/min and their times for the **noise-free** curve in steady operation. This lets you check whether the analysis is correct (the drift is not included there).

## 3. Analysis (`csv_analysing.ipynb`)

Requirement: Python with `pandas`, `numpy`, `matplotlib` and Jupyter (e.g. VS Code with a Python kernel).
The cells run **in order** and build on each other.

| Cell | Purpose | Settings |
|---|---|---|
| 0 | Read the CSV (`folder`, file name), `time_ms` = ms since measurement start, helper function `display_df` for the plots | `points_only` (only real samples with a thin line) |
| 1 | Cut from the first row below 6 mm (sensor "in measuring range") | – |
| 2 | Limit the time range by hand | `manual_offset` (left), `manual_offset_end` (right, `None` = until the end), both in ms since measurement start |
| 3 | Find **start point and end point** | `step_mm`, `search_window_ms`, `noise_mm`, `measure_window_ms` |
| 4 | **Harmonic fit** (sine + overtones) with max/min, amplitude per harmonic, plot | `frequency_hz`, `n_harmonics` |
| 5 | **Periods overlaid** (phase = time modulo period), fit drawn on top | – |
| 6 | **Position of the extrema** from the fit: times per period and phase in degrees, start point = 0° | – |
| 7 | **Phase shift to the reference** (`Input_csv/referenz.csv`): one line with the shift of max and min in degrees (negative = earlier than the reference); runs the reference through the same pipeline | `reference_file` |
| 8 | Test: `test_phase_60` / `test_phase_150` against the reference, expected −60° / −150° (measured: within about 2°) | – |

**Start point (cell 3):** A sliding time window is used to find the first moment at which the change exceeds `step_mm`. From there the search goes back to the **knee** between the flat part and the oscillation: the start point is the last point that deviates at most `noise_mm` from the flat base level. The end point is the first sample `measure_window_ms` after the start point. The window `search_window_ms` must include the flat part before the knee.

**Fit (cell 4):** Only the section between start and end point is fitted. Because the frequency is known, the fit is linear (least squares on a constant plus cos/sin per harmonic), without guessing and without convergence problems. Max and min come from the **fitted curve** over one period, not from individual samples. Keep `n_harmonics` small (e.g. 3), otherwise noise gets fitted. With `frequency_hz = None` the cell roughly estimates the frequency from the data; better enter it yourself.

**Period plot (cell 5):** Every point is sorted in at its phase and colored by period number. If the colors lie on top of each other, frequency and timestamps are correct. If they fan out, the frequency is slightly wrong or the signal drifts.

### Switching between data sources
The notebook currently reads `Input_csv/inductive_1.csv`. For synthetic data set `folder = "Analysis/"` and the file name `synthetic.csv` in cell 0, and adjust the frequency in cell 4 if needed. On `inductive_1.csv` with 1/60 Hz and 3 harmonics the fit gave R² ≈ 0.998; the peaks there rise slightly over five periods (drift), which a fixed sine does not model.

## Assumptions and limits
- Timestamps are correct, the frequency is known and set precisely. Otherwise the overlay smears.
- The fit contains no trend. Max/min are averages over all periods, not per period.
- Cell 1 assumes that the measurement starts below 6 mm.
- Sampling at 60 ms (16.7 Hz) limits the time resolution of fast signals.

## Open points
- Determine the **switch-on time**: fit the stable operation, then trace the deviation backwards until the signal "breaks away". The generator provides the truth for this (`switch_on_s`).
- **Time position of the extrema:** the fit now provides it (cell 6); a numerical comparison with the extrema of the measured data per period is still missing.
- The phase shift to `referenz.csv` is built in (cells 7-8). Its accuracy is limited by the start point (knee detection, about 2° on synthetic data). Still missing: the phase difference of two measurements recorded simultaneously via the reference sensor (see `IO-Link Monitor/README.md`).
