# Ideas (not built yet)

## Second analysis: static measurement against the reference curve (idea of 2026-12-09)

Instead of measuring an oscillation, the second notebook would measure only a **constant distance** (gear wheel not rotating) and read the **phase off the reference curve**: the reference (full oscillation, fitted with sine + overtones) acts as a scale "phase ↔ distance", the static measurement is a pointer on it.

- **Why:** no start point detection needed; averaging many samples of a constant distance gives a very precise distance. On a flank of the curve (amplitude 0.5 mm ≈ 9 µm per degree) fractions of a degree are possible.
- **Same structure as now:** reference file plus measurement file(s), phase shift in degrees as result. With a known phase shift between reference and measurement it also shows which phase produces which distance.
- **Pitfalls:**
  - A distance belongs to **two phases** (rising and falling flank). The flank has to be known, e.g. from the known start side.
  - Near max and min the curve is flat: the phase is hardly determined there. Prefer positions on the flanks and warn in the notebook.
  - The phase of the reference is only "after the start point" until it is tied to the physical rotation angle. Anchor: rest level before switch-on = curve value at the start phase (fixed relation, e.g. 90° ↔ 4 mm).
  - Same setup, same sensor distance and same calibration for reference and measurement, otherwise the scale shifts.
- **Planned structure:** new notebook `csv_analysing_static.ipynb`; shared functions (load, cut, fit) move into a module `analysis_functions.py` that both notebooks import.
- **Open question:** what does the static measurement look like (one CSV with a constant distance, or several positions in one file)?

## Better start point for the oscillation analysis

**Built (2026-12-09):** coarse start from the knee, then refined start where the fit, extended backwards, meets the rest level (see README, cell 3). The generator now starts at the rest level = curve value at the start phase. Not built: threshold from the measured noise, local extrapolation of the first seconds, trigger signal.

Problem: if the rest level equals the curve value at the start phase, the oscillation starts without a kink. Tested with a simulated continuous start (true start 60 s, `noise_mm = 0.02`): start found too late by 0.4 s (0°), 1.8 s (45°), 1.7 s (90°), 0.5 s (180°), 4.3 s (270°), i.e. a phase error of 2° to 26°.

- Take `noise_mm` from the measured noise of the flat part (sensor noise at rest is about 0, quantization 0.25 µm) instead of a fixed 0.02 mm; remove a possible drift of the flat part first.
- Fit the first seconds after the first deviation (line or parabola) and extrapolate back to the rest level.
- Model fit: extrapolate the harmonic fit backwards to the rest level (rising/falling side from the coarse estimate); poorly conditioned near the extrema.
- A trigger signal for the motor start (e.g. the switching output column) or a simultaneous measurement with the reference sensor avoids the start point detection altogether.
