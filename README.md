# wbk-data-analysis

Messen, Erzeugen und Auswerten von Abstandsmessungen eines induktiven Sensors an einem schwingenden Bauteil.
Drei Teile, die über **CSV-Dateien im selben Format** zusammenhängen:

```
IO-Link Monitor  ──►  CSV (echte Messung)  ──┐
                                             ├──►  csv_analysing.ipynb  ──►  Start/Ende, harmonischer Fit, Max/Min
Generator        ──►  CSV (synthetisch)    ──┘
```

| Teil | Ordner / Datei | Aufgabe |
|---|---|---|
| **Monitor** | `IO-Link Monitor/` | Sensoren am ifm-Master live anzeigen, kalibrieren, als CSV exportieren |
| **Generator** | `Analyse/synthetische_daten.py` | Künstliche CSV mit bekannter „Wahrheit“ erzeugen, um die Auswertung zu testen |
| **Analyse** | `csv_analysing.ipynb` | Schwingung in der CSV finden, mit Sinus + Oberwellen fitten, Max/Min bestimmen |

## Aufbau des Ordners

| Pfad | Inhalt |
|---|---|
| `IO-Link Monitor/` | Monitor (Python, nur Standardbibliothek), Starter für Linux/macOS/Windows, eigene `README.md` mit allen Details |
| `Analyse/synthetische_daten.py` | Generator |
| `Analyse/synthetisch_einstellungen.json` | **Eingabe** des Generators (Werte hier ändern) |
| `Analyse/synthetisch.csv` | **Ausgabe** des Generators, wird bei jedem Lauf neu geschrieben |
| `Analyse/synthetisch_wahrheit.json` | **Ausgabe** des Generators: die echten Werte zum Gegenprüfen |
| `csv_analysing.ipynb` | Auswertung (Jupyter-Notebook, läuft in VS Code) |
| `Input_csv/inductive_1.csv` | echte Messung (ca. 2 190 Zeilen, 60 ms Raster) |
| `sensor_zahnrad_messwerte.csv`, `sensor_zahnrad_plot.png` | ältere Messdaten (`Zeit_ms,Abstand_mm,Spannung_V`, 1 000 Zeilen) samt Plot, vom Notebook nicht verwendet |

## Das gemeinsame CSV-Format

Vom Monitor exportiert und vom Generator nachgebaut: `;`-getrennt, Dezimalkomma, UTF-8 mit BOM.

| Spalte | Bedeutung |
|---|---|
| `zeitstempel` | ISO-Zeit mit Millisekunden |
| `unix_zeit` | Unix-Zeit in Sekunden (Punkt als Dezimalzeichen) – daraus rechnet das Notebook die Zeitachse |
| `abstand_mm` | kalibrierter Abstand in mm |
| `rohwert_digits`, `rohwert_hex` | Rohwert aus den IO-Link-Prozessdaten |
| `schaltausgang` | Schaltbit, falls eingestellt (sonst leer) |
| letzte Spalte | Dekodierung und Kalibrierung, mit der die Datei entstand |

Beim Monitor folgen bei aktivem Referenzsensor weitere Spalten mit Präfix `ref_`. Das Notebook braucht nur `unix_zeit` und `abstand_mm`.

## 1. IO-Link Monitor

Webdashboard (Standard `http://localhost:8080`) für IO-Link-Sensoren an einem **ifm AL1102**-Master (IoT-Core-API über HTTP).

- **Ansichten:** Temperatur (autosen AT001), Induktiv (Abstandskalibrierung), Referenz (zweiter induktiver Sensor), Verbindung (Master, Ports, Netzwerk).
- **Funktionen:** Live-Graph, Min/Max/Rauschen, Kalibrierung (Temperatur 1-/2-Punkt/manuell; induktiv stückweise linear oder Ausgleichsgerade, Nullpunkt), Prozessdaten-Dekodierung, CSV-Export.
- **Start:** `IO-Link Monitor/Start_Linux.sh`, `Start_macOS.command` oder `Start_Windows.bat`, direkt `python3 iolink_monitor.py`.
- **Grenze:** über die IoT-Core-API sind höchstens ca. **16,7 Hz** (60 ms pro Anfrage) möglich.
- Läuft der Monitor, beantwortet der Master keine zweite Verbindung.
- Hardware, Netzwerk, API, Bedienung, Teststand: **`IO-Link Monitor/README.md`**.

## 2. Generator für synthetische Daten

`Analyse/synthetische_daten.py` erzeugt eine CSV im Monitor-Format mit einem Ablauf wie in der echten Messung:
**konstanter Anfang → Einschalten (optional mit Anlauf) → Dauerbetrieb → Abschalten → konstantes Ende.**

```bash
python3 Analyse/synthetische_daten.py                # liest Analyse/synthetisch_einstellungen.json
python3 Analyse/synthetische_daten.py --phase-grad 90   # Option überschreibt nur für diesen Lauf
```

- **Einstellungen** stehen in `synthetisch_einstellungen.json` (fehlt sie, wird sie mit Standardwerten angelegt). Aktuell: 1/60 Hz, 60 ms Polling, Einschalten bei 60 s ohne Anlauf, Abschalten bei 360 s, Mittellage 2,0 mm, Amplitude 0,5 mm, Rauschen 0,004 mm.
- **Signal:** Grundwelle plus 2. und 3. Oberwelle (12 % und 5 %, also kein perfekter Sinus), Rauschen, winzige Drift (0,0002 mm/s) und Quantisierung auf 1 digit = 0,25 µm.
- **Weitere Einstellungen:** Startphase, Anlauf- und Auslaufdauer, Nachlauf, Zeitstempel-Jitter, Zufalls-Startwert (`--help` zeigt alle Optionen).
- **`synthetisch_wahrheit.json`:** Einschaltzeit, Abschaltzeit, Max/Min und deren Zeitpunkte der **rauschfreien** Kurve im Dauerbetrieb. Damit lässt sich prüfen, ob die Analyse richtig liegt (die Drift ist dort nicht enthalten).

## 3. Analyse (`csv_analysing.ipynb`)

Voraussetzung: Python mit `pandas`, `numpy`, `matplotlib` und Jupyter (z. B. VS Code mit Python-Kernel).
Die Zellen laufen **der Reihe nach** und bauen aufeinander auf.

| Zelle | Aufgabe | Einstellungen |
|---|---|---|
| 0 | CSV einlesen (`folder`, Dateiname), `zeit_ms` = ms seit Messstart, Hilfsfunktion `display_df` für alle Plots | `nur_punkte` (nur echte Messpunkte mit dünner Linie) |
| 1 | Ab der ersten Zeile unter 6 mm schneiden (Sensor „im Messbereich“) | – |
| 2 | Zeitbereich von Hand begrenzen | `manual_offset` (links), `manual_offset_ende` (rechts, `None` = bis Ende), jeweils ms seit Messstart |
| 3 | **Startpunkt und Endpunkt** finden | `sprung_mm`, `fenster_ms`, `rausch_mm`, `messfenster_ms` |
| 4 | **Harmonischer Fit** (Sinus + Oberwellen) mit Max/Min, Amplituden pro Harmonischer, Plot | `frequenz_hz`, `n_oberwellen` |
| 5 | **Perioden übereinandergelegt** (Phase = Zeit modulo Periode), Fit darübergelegt | – |
| 6 | **Position der Extremwerte** aus dem Fit: Zeitpunkte je Periode und Phase in Grad, Startpunkt = 0° | – |

**Startpunkt (Zelle 3):** Über ein gleitendes Zeitfenster wird der erste Moment gesucht, an dem die Änderung `sprung_mm` überschreitet. Von dort geht die Suche zurück zum **Knick** zwischen geradem Stück und Schwingung: Startpunkt ist der letzte Punkt, der noch höchstens `rausch_mm` vom geraden Grundniveau abweicht. Der Endpunkt ist der erste Messwert `messfenster_ms` nach dem Startpunkt. Das Fenster `fenster_ms` muss das gerade Stück vor dem Knick einschließen.

**Fit (Zelle 4):** Gefittet wird nur der Bereich zwischen Start- und Endpunkt. Weil die Frequenz bekannt ist, ist der Fit linear (Kleinste Quadrate auf Konstante plus cos/sin je Harmonischer), ohne Raten und ohne Konvergenzprobleme. Max und Min kommen aus der **gefitteten Kurve** über eine Periode, nicht aus einzelnen Messpunkten. `n_oberwellen` klein halten (z. B. 3), sonst wird Rauschen mitgefittet. Bei `frequenz_hz = None` schätzt die Zelle die Frequenz grob aus den Daten; besser selbst eintragen.

**Perioden-Plot (Zelle 5):** Jeder Punkt wird bei seiner Phase einsortiert und nach Periodennummer eingefärbt. Liegen die Farben aufeinander, stimmen Frequenz und Zeitstempel. Fächern sie auf, ist die Frequenz leicht falsch oder das Signal driftet.

### Auf echte Daten umstellen
Das Notebook liest aktuell `Analyse/synthetisch.csv`. Für echte Daten in Zelle 0 `folder = "Input_csv/"` und den Dateinamen (z. B. `inductive_1.csv`) setzen und die Frequenz in Zelle 4 anpassen. An `inductive_1.csv` mit 1/60 Hz und 3 Harmonischen ergab der Fit R² ≈ 0,998; die Spitzen steigen dort über fünf Perioden leicht an (Drift), den ein fester Sinus nicht abbildet.

## Annahmen und Grenzen
- Zeitstempel stimmen, Frequenz ist bekannt und genau eingestellt. Sonst verschmiert das Übereinanderlegen.
- Der Fit enthält keinen Trend. Max/Min sind Mittelwerte über alle Perioden, nicht pro Periode.
- Zelle 1 setzt voraus, dass die Messung unter 6 mm beginnt.
- Die Abtastung von 60 ms (16,7 Hz) begrenzt die zeitliche Auflösung schneller Signale.

## Offene Punkte
- **Einschaltzeitpunkt** bestimmen: Fit auf den stabilen Betrieb, dann die Abweichung zurückverfolgen, bis das Signal „ausbricht“. Der Generator liefert dafür die Wahrheit (`einschaltzeit_s`).
- **Zeitposition der Extrema:** der Fit liefert sie jetzt (Zelle 6); ein numerischer Vergleich mit den Extrema der Messdaten pro Periode fehlt noch.
- **Phasendifferenz** zweier nacheinander aufgenommener Messungen über den Referenzsensor (siehe `IO-Link Monitor/README.md`) ist im Notebook noch nicht eingebaut.
