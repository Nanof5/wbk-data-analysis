#!/usr/bin/env python3
"""Erzeugt eine synthetische CSV im Format des IO-Link Monitors (induktiv, kalibriert).

Ablauf: konstanter Anfang -> Einschalten (Welle läuft an) -> Dauerbetrieb (leicht unsauberer Sinus) -> Abschalten -> konstantes Ende.

Dateien (alle im Ordner Analyse/):
  <name>_einstellungen.json  EINGABE. Hier die Werte ändern. Wird nie überschrieben; fehlt sie, wird sie mit Standardwerten angelegt.
  <name>.csv                 AUSGABE, wird bei jedem Lauf neu geschrieben.
  <name>_wahrheit.json       AUSGABE: die echten Werte (Einschaltzeit, Max/Min) zum Gegenprüfen, wird bei jedem Lauf neu geschrieben.
Kommandozeilen-Optionen (z. B. --phase-grad 90) überschreiben die Einstellungen nur für diesen Lauf.
"""
import argparse, csv, json, os, math, random
from datetime import datetime

# JSON-Schlüssel: (Standardwert, Kommandozeilen-Option, Beschreibung)
EINSTELLUNGEN = {
    "freq_hz":           (1 / 60, "--freq",         "Schwingfrequenz in Hz"),
    "polling_ms":        (60.0,   "--polling-ms",   "Polling-Intervall zwischen Messpunkten in ms (60 ms = 16,67 Hz wie die echten Daten)"),
    "phase_start_grad":  (0.0,    "--phase-grad",   "Startphase der Welle beim Einschalten in Grad"),
    "einschaltzeit_s":   (30.0,   "--einschalten",  "Zeitpunkt des Einschaltens in s (davor konstant)"),
    "anlauf_dauer_s":    (90.0,   "--anlauf",       "Dauer des Anlaufs in s (0 = sofort volle Amplitude)"),
    "abschalten_s":      (420.0,  "--abschalten",   "Zeitpunkt des Abschaltens in s"),
    "auslauf_dauer_s":   (10.0,   "--auslauf",      "Dauer des Abschaltens in s"),
    "nachlauf_s":        (30.0,   "--nachlauf",     "konstantes Ende nach dem Abschalten in s"),
    "offset_mm":         (2.0,    "--offset",       "Mittellage in mm"),
    "amplitude_mm":      (0.5,    "--amplitude",    "Amplitude der Grundwelle in mm"),
    "rauschen_mm":       (0.004,  "--rauschen",     "Rauschen (Standardabw.) in mm"),
    "jitter_s":          (0.0,    "--jitter",       "Zeitstempel-Jitter (Std.abw.) in s, 0 = exaktes Raster wie in den echten Daten"),
    "seed":              (1,      "--seed",         "Zufalls-Startwert"),
}

ordner = os.path.dirname(os.path.abspath(__file__))
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
for key, (std, opt, hilfe) in EINSTELLUNGEN.items():
    p.add_argument(opt, dest=key, type=type(std), default=None, help=f"{hilfe} (Standard {std:g})")
p.add_argument("--ausgabe", default="synthetisch.csv", help="Name der CSV im Ordner Analyse/")
a = p.parse_args()

csv_pfad = os.path.join(ordner, a.ausgabe)  # absolute Pfade bleiben absolut
basis = csv_pfad[:-4] if csv_pfad.endswith(".csv") else csv_pfad
einst_pfad, wahrheit_pfad = basis + "_einstellungen.json", basis + "_wahrheit.json"

if os.path.exists(einst_pfad):
    with open(einst_pfad, encoding="utf-8") as f:
        datei = json.load(f)
    einst_status = "gelesen"
else:
    datei = {k: v[0] for k, v in EINSTELLUNGEN.items()}
    with open(einst_pfad, "w", encoding="utf-8") as f:
        json.dump(datei, f, indent=2, ensure_ascii=False)
    einst_status = "neu mit Standardwerten angelegt"

s, ueberschrieben = {}, []
for key, (std, opt, _) in EINSTELLUNGEN.items():
    cli = getattr(a, key)
    s[key] = type(std)(cli if cli is not None else datei.get(key, std))
    if cli is not None:
        ueberschrieben.append(f"{opt} {cli:g}")
unbekannt = [k for k in datei if k not in EINSTELLUNGEN]
if unbekannt:
    print(f"Warnung: unbekannte Schlüssel in {os.path.basename(einst_pfad)} werden ignoriert: {', '.join(unbekannt)}")

rng = random.Random(s["seed"])
t_on = s["einschaltzeit_s"]
t_full = t_on + s["anlauf_dauer_s"]
t_off = s["abschalten_s"]
t_end = t_off + s["auslauf_dauer_s"] + s["nachlauf_s"]
if t_off < t_full:
    raise SystemExit(f"Fehler: abschalten_s ({t_off:g}) liegt vor dem Ende des Anlaufs ({t_full:g} = einschaltzeit_s + anlauf_dauer_s).")
phi0 = math.radians(s["phase_start_grad"])

def smooth(x):  # 0..1 sanfter Anstieg
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def signal(t):
    env = smooth((t - t_on) / max(s["anlauf_dauer_s"], 1e-9)) * (1 - smooth((t - t_off) / max(s["auslauf_dauer_s"], 1e-9)))
    ph = 2 * math.pi * s["freq_hz"] * (t - t_on) + phi0
    # nicht ganz perfekter Sinus: 2. und 3. Oberwelle
    wave = math.sin(ph) + 0.12 * math.sin(2 * ph + 0.7) + 0.05 * math.sin(3 * ph - 0.4)
    return s["offset_mm"] + s["amplitude_mm"] * env * wave

# Zeitachse mit (optionalem) Jitter, Start auf "echter" Unix-Zeit
dt = s["polling_ms"] / 1000
n = int(t_end / dt)
t, letzte = [], -1.0
for i in range(n):
    ti = max(i * dt + rng.gauss(0, s["jitter_s"]), letzte)
    t.append(ti)
    letzte = ti
mm = [signal(ti) + rng.gauss(0, s["rauschen_mm"]) + 0.0002 * ti for ti in t]  # winzige Drift
digits = [round(m * 4000) for m in mm]  # 16 Bit, 1 digit = 0,25 µm
mm_q = [d / 4000 for d in digits]
unix0 = datetime(2026, 12, 2, 10, 0, 0).timestamp()

dez = lambda x, d: f"{x:.{d}f}".replace(".", ",")
with open(csv_pfad, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["zeitstempel", "unix_zeit", "abstand_mm", "rohwert_digits", "schaltausgang", "rohwert_hex",
                "SYNTHETISCH: dekodierung bit 0+16 unsigned; 4000 digits = 1 mm"])
    for ti, d, m in zip(t, digits, mm_q):
        ts = unix0 + ti
        w.writerow([datetime.fromtimestamp(ts).isoformat(timespec="milliseconds"), f"{ts:.3f}",
                    dez(m, 4), d, "", f"{d:04X}"])

# Wahrheit: Max/Min der rauschfreien Kurve im Dauerbetrieb (nach dem Anlauf)
tf = [t_full + k * 0.001 for k in range(int((t_off - t_full) / 0.001))]
sv = [signal(x) for x in tf]
imax, imin = sv.index(max(sv)), sv.index(min(sv))
wahrheit = dict(einschaltzeit_s=t_on, anlauf_ende_s=t_full, abschalten_s=t_off, unix_start=unix0,
                max_mm=sv[imax], min_mm=sv[imin], t_max_s=tf[imax], t_min_s=tf[imin], verwendete_einstellungen=s)
with open(wahrheit_pfad, "w", encoding="utf-8") as f:
    json.dump(wahrheit, f, indent=2, ensure_ascii=False)

print(f"Einstellungen: {einst_pfad} ({einst_status})" + (f", überschrieben per Option: {', '.join(ueberschrieben)}" if ueberschrieben else ""))
print(f"CSV:     {csv_pfad}  ({n} Zeilen, {t_end:.0f} s, Polling {s['polling_ms']:g} ms = {1/dt:.2f} Hz, Startphase {s['phase_start_grad']:g}°)")
print(f"Wahrheit: {wahrheit_pfad}")
print(f"Max {wahrheit['max_mm']:.4f} mm bei {wahrheit['t_max_s']:.2f} s, Min {wahrheit['min_mm']:.4f} mm bei {wahrheit['t_min_s']:.2f} s, Einschalten bei {t_on:g} s")
print("✔ Generierung erfolgreich")
