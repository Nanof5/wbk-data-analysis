#!/usr/bin/env python3
"""Erzeugt eine synthetische CSV im Format des IO-Link Monitors (induktiv, kalibriert).

Ablauf: konstanter Anfang -> Einschalten (Welle läuft an) -> Dauerbetrieb (leicht unsauberer Sinus) -> konstantes Ende.
Dazu eine *_wahrheit.json mit den echten Werten (Einschaltzeit, Max/Min) zum Gegenprüfen späterer Auswertungen.
"""
import argparse, csv, json, os
from datetime import datetime
import math, random

p = argparse.ArgumentParser()
p.add_argument("--phase-grad", type=float, default=0.0, help="Startphase der Welle beim Einschalten in Grad")
p.add_argument("--freq", type=float, default=1 / 60, help="Schwingfrequenz in Hz")
p.add_argument("--polling-ms", type=float, default=60.0, help="Polling-Intervall zwischen Messpunkten in ms (60 ms = 16,67 Hz wie die echten Daten)")
p.add_argument("--vorlauf", type=float, default=30.0, help="konstanter Anfang in s")
p.add_argument("--anlauf", type=float, default=90.0, help="Dauer des Anlaufs in s")
p.add_argument("--betrieb", type=float, default=300.0, help="Dauerbetrieb in s")
p.add_argument("--auslauf", type=float, default=10.0, help="Dauer des Abschaltens in s")
p.add_argument("--nachlauf", type=float, default=30.0, help="konstantes Ende in s")
p.add_argument("--offset", type=float, default=2.0, help="Mittellage in mm")
p.add_argument("--amplitude", type=float, default=0.5, help="Amplitude Grundwelle in mm")
p.add_argument("--rauschen", type=float, default=0.004, help="Rauschen (Standardabw.) in mm")
p.add_argument("--jitter", type=float, default=0.004, help="Zeitstempel-Jitter (Std.abw.) in s")
p.add_argument("--seed", type=int, default=1)
p.add_argument("--ausgabe", default="synthetisch.csv")
a = p.parse_args()
# relative Ausgabepfade gelten immer relativ zu diesem Ordner (Analyse/), egal von wo das Skript gestartet wird
a.ausgabe = os.path.join(os.path.dirname(os.path.abspath(__file__)), a.ausgabe)
rng = random.Random(a.seed)

t_on = a.vorlauf
t_full = t_on + a.anlauf
t_off = t_full + a.betrieb
t_end = t_off + a.auslauf + a.nachlauf
phi0 = math.radians(a.phase_grad)

def smooth(x):  # 0..1 sanfter Anstieg
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def signal(t):
    env = smooth((t - t_on) / a.anlauf) * (1 - smooth((t - t_off) / a.auslauf))
    ph = 2 * math.pi * a.freq * (t - t_on) + phi0
    # nicht ganz perfekter Sinus: 2. und 3. Oberwelle, leichte Asymmetrie
    wave = (math.sin(ph) + 0.12 * math.sin(2 * ph + 0.7) + 0.05 * math.sin(3 * ph - 0.4))
    return a.offset + a.amplitude * env * wave

# Zeitachse mit Jitter, Start auf "echter" Unix-Zeit
dt = a.polling_ms / 1000
n = int(t_end / dt)
t, letzte = [], -1.0
for i in range(n):
    ti = max(i * dt + rng.gauss(0, a.jitter), letzte)
    t.append(ti)
    letzte = ti
mm = [signal(ti) + rng.gauss(0, a.rauschen) + 0.0002 * ti for ti in t]  # winzige Drift
digits = [round(m * 4000) for m in mm]  # 16 Bit, 1 digit = 0,25 µm
mm_q = [d / 4000 for d in digits]
unix0 = datetime(2026, 12, 2, 10, 0, 0).timestamp()

dez = lambda x, d: f"{x:.{d}f}".replace(".", ",")
with open(a.ausgabe, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["zeitstempel", "unix_zeit", "abstand_mm", "rohwert_digits", "schaltausgang", "rohwert_hex",
                "SYNTHETISCH: dekodierung bit 0+16 unsigned; 4000 digits = 1 mm"])
    for ti, d, m in zip(t, digits, mm_q):
        ts = unix0 + ti
        w.writerow([datetime.fromtimestamp(ts).isoformat(timespec="milliseconds"), f"{ts:.3f}",
                    dez(m, 4), d, "", f"{d:04X}"])

# Wahrheit: Max/Min der rauschfreien Kurve im Dauerbetrieb
tf = [t_full + k * 0.001 for k in range(int((t_off - t_full) / 0.001))]
sv = [signal(x) for x in tf]
imax, imin = sv.index(max(sv)), sv.index(min(sv))
wahrheit = dict(freq_hz=a.freq, polling_ms=a.polling_ms, phase_start_grad=a.phase_grad, einschaltzeit_s=t_on, anlauf_ende_s=t_full,
                abschalten_s=t_off, unix_start=unix0, max_mm=sv[imax], min_mm=sv[imin],
                t_max_s=tf[imax], t_min_s=tf[imin], offset_mm=a.offset)
json_pfad = a.ausgabe.replace(".csv", "_wahrheit.json")
if os.path.exists(json_pfad):  # vorhandene Wahrheitsdatei nie überschreiben
    json_status = "bereits vorhanden, NICHT überschrieben (löschen, wenn neu erzeugt werden soll)"
else:
    with open(json_pfad, "w", encoding="utf-8") as f:
        json.dump(wahrheit, f, indent=2)
    json_status = "neu angelegt"
print(f"CSV:  {a.ausgabe}  ({n} Zeilen, {t_end:.0f} s, Polling {a.polling_ms:g} ms = {1/dt:.2f} Hz, Startphase {a.phase_grad:g}°)")
print(f"JSON: {json_pfad}  ({json_status})")
print(f"Wahrheit der Datei: Max {wahrheit['max_mm']:.4f} mm bei {wahrheit['t_max_s']:.2f} s, Min {wahrheit['min_mm']:.4f} mm bei {wahrheit['t_min_s']:.2f} s, Einschalten bei {t_on:g} s")
print("✔ Generierung erfolgreich")
