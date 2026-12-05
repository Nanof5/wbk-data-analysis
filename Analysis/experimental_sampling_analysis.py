"""wbk gear sensor: experimental waveform extraction and sampling study.

Run in Spyder (F5). Place the original CSV next to this file, or set CSV_PATH.
Dependencies: numpy, pandas, scipy, matplotlib. No hardware needed.

The manual recording has NO synchronized angle reference. Extracted profiles
are time-normalized proxies, not measured angle profiles or CNC ground truth.
The simulation compares a fitted maximum with a known maximum of a chosen
proxy. It measures common tooth-phase error modulo one tooth pitch only.
Harmonic design and least squares follow Niklas's csv_analysing.ipynb.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import find_peaks
from scipy.interpolate import PchipInterpolator

#%% Settings: edit these if needed
CSV_PATH = None  # e.g. r'D:\wbk-data-analysis\wbk-data-analysis\Input_csv\inductive_1.csv'
N_TEETH = 23
FS = 15.57  # requested nominal acquisition rate [Hz]
ROTATIONS = (1, 2, 3)
N_TRIALS = 300  # independent random phase/noise trials for each scenario and RPM
N_HARMONICS = 3
SEED = 42
# Times below are relative to the FIRST reading below 6 mm, not recording start.
# Chosen by inspecting this particular manual recording; review plot for other CSVs.
MOTION_WINDOW = (20.0, 38.4)
QUIET_WINDOW = (16.0, 19.8)
PROMINENCE = 0.11  # mm
MIN_INTERVALS = 10  # prefer cycles with >=11 raw points including both endpoints
MAX_ENDPOINT_CHANGE = 0.15  # mm; reject conspicuous baseline shifts
MIN_RISE = 0.15  # mm above both endpoint distances
MAX_CONDITION = 1e6  # numerical screen only, not an accuracy requirement
RPM_ERROR = 0.001  # illustrative +/-0.1% actual speed error; NOT measured
TOLERANCES = (0.02, 0.05, 0.10, 0.20)  # illustrative physical degrees; not CNC specifications
SHOW_PLOTS = True
GRID = np.linspace(0, 1, 4097)  # normalized tooth period, includes endpoints


def locate_csv():
    here = Path(__file__).resolve().parent
    if CSV_PATH is not None:
        return Path(CSV_PATH).expanduser().resolve()
    name = 'induktiv_2026-11-26_12-23-07(2).csv'
    for path in (here / name, here / 'inductive_1.csv',
                 here.parent / 'Input_csv' / 'inductive_1.csv'):
        if path.is_file():
            return path
    raise FileNotFoundError('Put the original CSV next to this script or edit CSV_PATH.')


def read_recording(path):
    # Timestamp uses decimal DOT, distance uses decimal COMMA.
    df = pd.read_csv(path, sep=';', decimal=',', encoding='utf-8-sig')
    t = df['unix_zeit'].astype(float).to_numpy()
    t = t - t[0]
    d = df['abstand_mm'].astype(float).to_numpy()
    if not (np.isfinite(t).all() and np.isfinite(d).all() and np.all(np.diff(t) > 0)):
        raise ValueError('Nonfinite readings or non-increasing timestamps; inspect CSV.')
    active = np.flatnonzero(d < 6)
    if len(active) == 0:
        raise ValueError('No measurements below 6 mm.')
    first = active[0]
    # Do NOT remove individual saturated readings: retain original time gaps.
    return t, d, first


def robust_sigma(x):
    # MAD is less sensitive to occasional outliers than standard deviation.
    return 1.4826 * np.median(np.abs(x - np.median(x)))


def design(t, f, n):
    """Niklas's harmonic design: constant, cos/sin for each harmonic."""
    columns = [np.ones_like(t)]
    for k in range(1, n + 1):
        w = 2 * np.pi * k * f * t
        columns += [np.cos(w), np.sin(w)]
    return np.column_stack(columns)


def fit_harmonics(t, y, f, n=N_HARMONICS):
    """Same linear least-squares estimator, with rank/conditioning diagnostics."""
    X = design(t, f, n)
    if len(t) < X.shape[1]:
        return None, np.inf
    coeff, _, rank, singular = np.linalg.lstsq(X, y, rcond=None)
    cond = singular[0] / singular[-1] if singular[-1] > 0 else np.inf
    if rank < X.shape[1] or cond > MAX_CONDITION:
        return None, cond
    return coeff, cond


def circular_error(estimated, true):
    # Both phases are in cycles (0..1). Convert to physical spindle degrees.
    return ((estimated - true + 0.5) % 1 - 0.5) * 360 / N_TEETH


def extract_cycles(t, d):
    """Use trough-to-trough intervals; keep raw points and rejection reasons."""
    idx = np.flatnonzero((t >= MOTION_WINDOW[0]) & (t <= MOTION_WINDOW[1]))
    if len(idx) < 20:
        raise ValueError('Motion window too short; review settings.')
    troughs = idx[find_peaks(-d[idx], prominence=PROMINENCE, distance=4)[0]]
    peaks = idx[find_peaks(d[idx], prominence=PROMINENCE, distance=4)[0]]
    rows, profiles, raw_cycles = [], [], []
    for k, (i, j) in enumerate(zip(troughs[:-1], troughs[1:]), 1):
        tt, yy = t[i:j+1], d[i:j+1]
        duration = tt[-1] - tt[0]
        u = (tt - tt[0]) / duration
        inside_peaks = peaks[(peaks > i) & (peaks < j)]
        rise = yy.max() - max(yy[0], yy[-1])
        reasons = []
        if j-i < MIN_INTERVALS: reasons.append('too few raw intervals')
        if abs(yy[-1]-yy[0]) > MAX_ENDPOINT_CHANGE: reasons.append('endpoint shift')
        if len(inside_peaks) != 1: reasons.append('not one prominent peak')
        if rise < MIN_RISE: reasons.append('low rise')
        if np.any(yy >= 6): reasons.append('out of range')
        # Remove a linear endpoint baseline. This makes the two trough endpoints
        # match when the waveform is repeated. It does NOT correct angular motion.
        baseline = yy[0] + (yy[-1] - yy[0]) * u
        centered = yy - baseline
        rows.append(dict(cycle=k, start_s=tt[0], end_s=tt[-1], period_s=duration,
                         apparent_rpm=60/(N_TEETH*duration), raw_points=len(tt),
                         endpoint_change_mm=yy[-1]-yy[0], rise_mm=rise,
                         accepted=not reasons, reason='; '.join(reasons)))
        if not reasons:
            # Shape-preserving interpolation avoids spline overshoot. Dense points
            # are NOT extra measured samples. Retain raw data for the overlay.
            q = PchipInterpolator(u, centered)(GRID)
            q[0] = q[-1] = 0
            profiles.append(q)
            raw_cycles.append((k, u, centered, (yy[0]+yy[-1])/2))
    if len(profiles) < 3:
        raise ValueError('Too few accepted cycles; inspect motion window and thresholds.')
    return pd.DataFrame(rows), np.array(profiles), raw_cycles, troughs, peaks


def peak_phase(profile):
    # Sub-grid quadratic refinement around maximum of a dense periodic waveform.
    # Works for the smooth harmonic fit; interpolated template truth is defined
    # by its dense representation. Exclude duplicate phase=1.
    y = profile[:-1]
    i = int(np.argmax(y))
    a, b, c = y[(i-1)%len(y)], y[i], y[(i+1)%len(y)]
    den = a - 2*b + c
    shift = np.clip(0.5*(a-c)/den, -0.5, 0.5) if den < -1e-14 else 0.0
    return ((i+shift)/len(y)) % 1


def save_plot(fig, out, name):
    fig.tight_layout()
    fig.savefig(out / name, dpi=170, bbox_inches='tight')
    if not SHOW_PLOTS:
        plt.close(fig)


def make_experimental_plots(t, d, first, cycles, raw, profiles, template,
                            troughs, peaks, out):
    a_t, a_d = t[first:]-t[first], d[first:]
    fig, ax = plt.subplots(2, 1, figsize=(11, 6.5))
    ax[0].plot(t, d, lw=.9)
    ax[0].axvline(t[first], color='black', ls='--', label='First reading <6 mm')
    ax[0].set(xlabel='Time since recording start [s]', ylabel='Distance [mm]', title='Full recording')
    ax[0].legend()
    ax[1].plot(a_t, a_d, '.-', ms=2, lw=.8)
    ax[1].axvspan(*MOTION_WINDOW, alpha=.12, color='tab:orange', label='Candidate motion')
    ax[1].axvspan(*QUIET_WINDOW, alpha=.15, color='tab:green', label='Quiet noise proxy')
    ax[1].set(xlabel='Time since first reading <6 mm [s]', ylabel='Distance [mm]', title='Positioning, motion and final pause')
    ax[1].legend()
    for a in ax: a.grid(alpha=.22)
    save_plot(fig,out,'01_recording.png')

    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.plot(a_t, a_d, '.-', ms=3, lw=1, color='0.25', label='Raw samples')
    for _, row in cycles.iterrows():
        ax.axvspan(row.start_s, row.end_s, color='tab:green' if row.accepted else 'tab:red', alpha=.12)
    ax.scatter(a_t[troughs], a_d[troughs], marker='v', color='tab:blue', s=25, label='Detected troughs')
    ax.scatter(a_t[peaks], a_d[peaks], marker='^', color='tab:orange', s=25, label='Detected peaks')
    ax.set(xlim=MOTION_WINDOW, ylim=(.15,1.12), xlabel='Time since first reading <6 mm [s]', ylabel='Distance [mm]', title='Cycle screening (green: accepted, red: rejected)')
    ax.grid(alpha=.22); ax.legend(ncol=3, loc='lower right')
    save_plot(fig,out,'02_cycle_selection.png')

    fig, ax = plt.subplots(figsize=(9,4.7))
    for k,u,y,_ in raw:
        ax.scatter(u*360,y,s=12,alpha=.4,color='0.35')
    for profile in profiles: ax.plot(GRID*360,profile,color='0.65',alpha=.4,lw=.8)
    ax.fill_between(GRID*360,np.percentile(profiles,10,axis=0),np.percentile(profiles,90,axis=0),alpha=.18,label='10–90% across proxy profiles')
    ax.plot(GRID*360,template,lw=2,label='Median empirical proxy')
    coeff,_=fit_harmonics(GRID[:-1],template[:-1],1)
    fitted=design(GRID,1,N_HARMONICS) @ coeff
    ax.plot(GRID*360,fitted,'--',lw=1.6,label='Three-harmonic fit to proxy')
    ax.axvline(360*peak_phase(template),color='black',ls=':',label='Proxy maximum')
    ax.set(xlabel='Normalized time phase [deg] (not encoder angle)',ylabel='Distance above endpoint baseline [mm]',title='Accepted experimental cycles and waveform proxy')
    ax.legend(fontsize=9); ax.grid(alpha=.22)
    save_plot(fig,out,'03_empirical_profiles.png')

    fig, ax = plt.subplots(figsize=(9,4))
    for accepted,g in cycles.groupby('accepted'):
        ax.scatter(g.cycle,g.period_s,label='Accepted' if accepted else 'Rejected',marker='o' if accepted else 'x')
    ax.set(xlabel='Candidate cycle number',ylabel='Trough-to-trough duration [s]',title='Manual rotation is not constant-speed')
    ax.grid(alpha=.22); ax.legend()
    save_plot(fig,out,'04_period_variation.png')
    return fitted


def sampling_times(rng, duration, interval_pool, irregular):
    # Uniform: random start within one sample interval. Empirical: bootstrap
    # observed CSV arrival intervals (not a measurement of hardware latency).
    start = rng.uniform(0, 1/FS)
    if irregular:
        n = int(np.ceil(duration / interval_pool.min())) + 3
        dt = rng.choice(interval_pool, n, replace=True)
        t = start + np.r_[0, np.cumsum(dt)]
    else:
        t = start + np.arange(int(np.ceil(duration*FS))+2)/FS
    return t[t < duration]


def monte_carlo(profiles, template, noise_sigma, interval_pool):
    # Add integer-points-per-tooth resonances explicitly; rounded RPM grids can miss them.
    rpm_values = sorted(set([2.,4.,6.,8.,10.,12.,15.,20.] +
                            [60*FS/(N_TEETH*k) for k in (2,4,5,6,7,10)]))
    scenarios = [
        ('A_uniform_median', False, False, False),
        ('B_recorded_cadence', True, False, False),
        ('C_profile_variation', True, True, False),
        ('D_speed_mismatch', True, True, True),
    ]
    # Profiles repeat within a trial. Profile variability is across trials,
    # not a measured model of tooth-to-tooth differences in a single gear.
    phase_peaks = np.array([peak_phase(x) for x in profiles])
    median_peak = peak_phase(template)
    Xfine = design(GRID, 1, N_HARMONICS)
    # Dense-model reference: separates limited sampling from model-shape bias.
    # A phase shift of the waveform shifts both its physical and fitted maxima.
    def dense_fit_peak(wave):
        c, _ = fit_harmonics(GRID[:-1], wave[:-1], 1)
        return peak_phase(np.einsum('ij,j->i', Xfine, c))
    dense_peaks = np.array([dense_fit_peak(w) for w in profiles])
    dense_median_peak = dense_fit_peak(template)
    rng = np.random.default_rng(SEED)
    rows = []
    for label, irregular, bank, mismatch in scenarios:
        print('Running', label, flush=True)
        for rpm in rpm_values:
            f = rpm*N_TEETH/60
            end = max(ROTATIONS)*60/rpm
            for trial in range(N_TRIALS):
                shift = rng.uniform(0,1)
                profile_id = int(rng.integers(len(profiles))) if bank else -1
                waveform = profiles[profile_id] if bank else template
                true_peak = phase_peaks[profile_id] if bank else median_peak
                true_phase = (true_peak - shift)%1
                dense_phase = ((dense_peaks[profile_id] if bank else dense_median_peak) - shift)%1
                relative_speed_error = rng.uniform(-RPM_ERROR,RPM_ERROR) if mismatch else 0.0
                t = sampling_times(rng,end,interval_pool,irregular)
                # Time stamps supplied to the fit are assumed accurate. Actual
                # angular speed may differ from nominal in scenario D only.
                u = (t*f*(1+relative_speed_error) + shift)%1
                y = np.interp(u, GRID, waveform) + rng.normal(0,noise_sigma,len(t))
                for rotations in ROTATIONS:
                    duration = rotations*60/rpm
                    mask = t < duration
                    coeff,cond = fit_harmonics(t[mask],y[mask],f)
                    if coeff is None:
                        error = sampling_error = np.nan
                    else:
                        estimated = peak_phase(np.einsum('ij,j->i', Xfine, coeff))
                        error = circular_error(estimated, true_phase)
                        sampling_error = circular_error(estimated, dense_phase)
                    rows.append((label,rpm,FS/f,rotations,duration,trial,profile_id,
                                 shift,relative_speed_error,int(mask.sum()),cond,error,sampling_error))
    return pd.DataFrame(rows,columns=['scenario','rpm','points_per_tooth','rotations','duration_s','trial','profile_index','initial_phase_cycles','relative_speed_error','samples','condition_number','signed_error_deg','signed_error_vs_dense_fit_deg'])


def summarize_trials(trials):
    trials['absolute_error_deg'] = trials.signed_error_deg.abs()
    rows=[]
    for key,g in trials.groupby(['scenario','rpm','points_per_tooth','rotations','duration_s'],sort=True):
        err=g.absolute_error_deg.dropna().to_numpy()
        incremental=g.signed_error_vs_dense_fit_deg.dropna().abs().to_numpy()
        row=dict(zip(['scenario','rpm','points_per_tooth','rotations','duration_s'],key))
        row.update(trials=len(g),valid=len(err),valid_pct=100*len(err)/len(g),
                   mean_abs_deg=np.mean(err) if len(err) else np.nan,
                   p95_abs_deg=np.percentile(err,95) if len(err) else np.nan,
                   max_abs_deg=np.max(err) if len(err) else np.nan,
                   median_condition=np.median(g.condition_number),
                   p95_vs_dense_fit_deg=np.percentile(incremental,95) if len(incremental) else np.nan,
                   mean_vs_dense_fit_deg=np.mean(incremental) if len(incremental) else np.nan)
        # Failed fits count as misses, not dropped from tolerance denominators.
        for tol in TOLERANCES:
            row[f'within_{tol:g}deg_pct']=100*np.sum(err<=tol)/len(g)
        rows.append(row)
    return pd.DataFrame(rows)


def make_simulation_plots(summary,out):
    scenarios=summary.scenario.unique()
    titles=['A: uniform sampling, median proxy','B: observed interval distribution, median proxy',
            'C: observed intervals, varying proxy shape','D: C + illustrative ±0.1% speed mismatch']
    fig, axes=plt.subplots(2,2,figsize=(12,8),sharex=True)
    for a,scenario,title in zip(axes.flat,scenarios,titles):
        s=summary[summary.scenario==scenario]
        for r in ROTATIONS:
            g=s[s.rotations==r].sort_values('rpm')
            # Markers rather than continuous lines across narrow resonance failures.
            a.plot(g.rpm,g.p95_abs_deg,'o',ms=4,label=f'{r} rotation(s)')
        a.set(title=title,xlabel='Nominal RPM',ylabel='P95 absolute angle error [deg]')
        a.grid(alpha=.22); a.legend(fontsize=8)
    save_plot(fig,out,'05_monte_carlo_errors.png')

    fig,axes=plt.subplots(2,2,figsize=(12,8),sharex=True,sharey=True)
    for a,scenario,title in zip(axes.flat,scenarios,titles):
        s=summary[summary.scenario==scenario]
        for r in ROTATIONS:
            g=s[s.rotations==r].sort_values('rpm')
            a.plot(g.rpm,g.valid_pct,'o',ms=4,label=f'{r} rotation(s)')
        a.set(title=title,xlabel='Nominal RPM',ylabel='Numerically valid fits [%]',ylim=(-5,105))
        a.grid(alpha=.22);a.legend(fontsize=8)
    save_plot(fig,out,'06_fit_validity.png')

    fig,axes=plt.subplots(1,2,figsize=(11,4.7),sharey=True)
    tol=.05  # display only; all thresholds are exported
    for a,scenario in zip(axes,['C_profile_variation','D_speed_mismatch']):
        s=summary[summary.scenario==scenario]
        for r in ROTATIONS:
            g=s[s.rotations==r]
            a.scatter(g.duration_s,g[f'within_{tol:g}deg_pct'],s=25,label=f'{r} rotation(s)')
        a.axhline(95,color='0.4',ls='--',lw=1)
        a.set(title=scenario,xlabel='Nominal measurement time [s]',ylabel=f'Trials within {tol:g}° [%]',ylim=(-5,105))
        a.grid(alpha=.22);a.legend(fontsize=8)
    save_plot(fig,out,'07_duration_vs_accuracy.png')

    fig,axes=plt.subplots(2,2,figsize=(12,8),sharex=True)
    for a,scenario,title in zip(axes.flat,scenarios,titles):
        s=summary[summary.scenario==scenario]
        for r in ROTATIONS:
            g=s[s.rotations==r].sort_values('rpm')
            a.plot(g.rpm,g.p95_vs_dense_fit_deg,'o',ms=4,label=f'{r} rotation(s)')
        a.set(title=title,xlabel='Nominal RPM',ylabel='P95 error vs dense harmonic fit [deg]')
        a.grid(alpha=.22);a.legend(fontsize=8)
    save_plot(fig,out,'08_sampling_only_error.png')


def main():
    path=locate_csv()
    out=Path(__file__).resolve().parent/'experimental_sampling_results'
    out.mkdir(exist_ok=True)
    t,d,first=read_recording(path)
    a_t,a_d=t[first:]-t[first],d[first:]
    cycles,profiles,raw,troughs,peaks=extract_cycles(a_t,a_d)
    template=np.median(profiles,axis=0)
    template[0]=template[-1]=0
    # Proxy for short-time variation in a quiet interval: first differences
    # suppress slow drift. Not a calibrated sensor noise measurement.
    quiet=a_d[(a_t>=QUIET_WINDOW[0])&(a_t<=QUIET_WINDOW[1])]
    if len(quiet)<10: raise ValueError('Quiet window too short.')
    sigma=robust_sigma(np.diff(quiet))/np.sqrt(2)
    # Quantization/noise floor for a degenerate quiet window only.
    sigma=max(float(sigma),0.00025/np.sqrt(12))
    intervals=np.diff(a_t[(a_t>=MOTION_WINDOW[0])&(a_t<=MOTION_WINDOW[1])])
    intervals=intervals/intervals.mean()/FS  # maintain nominal mean rate
    fitted=make_experimental_plots(t,d,first,cycles,raw,profiles,template,troughs,peaks,out)
    dense_bias=circular_error(peak_phase(fitted),peak_phase(template))
    cycles.to_csv(out/'cycles.csv',index=False)
    pd.DataFrame(dict(phase=GRID,median_proxy_mm=template,three_harmonic_mm=fitted,
                      **{f'cycle_{k}_mm':prof for (k,*_),prof in zip(raw,profiles)})).to_csv(out/'empirical_profiles.csv',index=False)
    bias=[]
    for (k,*_),prof in zip(raw,profiles):
        c,_=fit_harmonics(GRID[:-1],prof[:-1],1)
        y=design(GRID,1,N_HARMONICS)@c
        bias.append(dict(cycle=k,proxy_peak_phase_deg=peak_phase(prof)*360,
                         fit_peak_phase_deg=peak_phase(y)*360,
                         dense_model_bias_deg=circular_error(peak_phase(y),peak_phase(prof)),
                         dense_fit_rmse_mm=np.sqrt(np.mean((y-prof)**2))))
    pd.DataFrame(bias).to_csv(out/'dense_model_bias.csv',index=False)
    dt=np.diff(t); dt_active=np.diff(a_t)
    info=(f'CSV: {path.name}\nRows: {len(t)}; initial 6 mm rows: {first}; later >=6 mm rows: {int(np.sum(a_d>=6))}\n'
          f'Full duration: {t[-1]:.3f} s; post-initial duration: {a_t[-1]:.3f} s\n'
          f'Full mean recording rate: {1/dt.mean():.5f} Hz; post-initial: {1/dt_active.mean():.5f} Hz\n'
          f'Full interval min/median/max: {1000*dt.min():.2f}/{1000*np.median(dt):.2f}/{1000*dt.max():.2f} ms\n'
          f'Candidate motion: {MOTION_WINDOW} s after first below-6-mm reading\n'
          f'Candidate cycles: {len(cycles)}; accepted: {int(cycles.accepted.sum())}\n'
          f'Candidate periods min/max: {cycles.period_s.min():.3f}/{cycles.period_s.max():.3f} s\n'
          f'Accepted raw points min/max: {cycles.loc[cycles.accepted,"raw_points"].min()}/{cycles.loc[cycles.accepted,"raw_points"].max()}\n'
          f'Quiet first-difference MAD noise proxy: {sigma:.6f} mm (not calibrated noise)\n'
          f'Median proxy peak: {peak_phase(template)*360:.3f} normalized phase deg\n'
          f'Median proxy dense-model signed bias: {dense_bias:.6f} physical deg\n'
          f'Trials per RPM per scenario: {N_TRIALS}; nominal rate: {FS} Hz\n'
          'No encoder ground truth. Manual time normalization can distort shape.\n'
          'Profiles repeat within each simulation; no individual-tooth or reference-sensor accuracy claim.\n'
          'Speed mismatch, noise model and tolerance thresholds are assumptions, not measured CNC specs.\n'
          'Error vs dense fit measures incremental sampling/noise/speed effects; absolute error also includes model-shape bias.\n')
    print(info,flush=True)
    (out/'recording_summary.txt').write_text(info,encoding='utf-8')
    trials=monte_carlo(profiles,template,sigma,intervals)
    summary=summarize_trials(trials)
    trials.to_csv(out/'monte_carlo_trials.csv',index=False)
    summary.to_csv(out/'monte_carlo_summary.csv',index=False)
    options=[]
    for scenario,g in summary.groupby('scenario'):
        for tol in TOLERANCES:
            col=f'within_{tol:g}deg_pct'
            passed=g[g[col]>=95].sort_values(['duration_s','rpm'])
            if passed.empty:
                options.append(dict(scenario=scenario,tolerance_deg=tol,qualifies=False))
            else:
                best=passed.iloc[0]
                options.append(dict(scenario=scenario,tolerance_deg=tol,qualifies=True,rpm=best.rpm,
                                    rotations=best.rotations,duration_s=best.duration_s,
                                    points_per_tooth=best.points_per_tooth,within_tolerance_pct=best[col]))
    pd.DataFrame(options).to_csv(out/'illustrative_operating_options.csv',index=False)
    make_simulation_plots(summary,out)
    print('Finished. Results:',out)
    if SHOW_PLOTS: plt.show()


if __name__=='__main__':
    main()
