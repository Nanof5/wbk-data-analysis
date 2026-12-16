# IO-Link Monitor

Live-Anzeige, Kalibrierung und CSV-Export für IO-Link-Sensoren an einem **ifm AL1102** IO-Link-Master (PROFINET, IoT-Core-API).
Ansichten im Dashboard: **Induktiv** (Messsensor und Referenzsensor zusammen: Graphen untereinander, darunter in zwei Spalten
Abstandskalibrierung und Dekodierung je Sensor) und **Verbindung** (Master-Status, IP wechseln, Ports, PC-Netzwerk). Startet auch ohne angeschlossenen Master.
Nur Python-Standardbibliothek, läuft auf Linux, macOS und Windows.

*Stand: 2026-12-16 (Windows-Stolperstellen behoben; davor 2026-12-09: Temperatur-Ansicht entfernt, Messsensor und Referenz in einer Ansicht mit zwei Spalten)*

## Ziel und nächste Schritte

- IO-Link-Sensoren vom PC aus lesen, live anzeigen, kalibrieren, als CSV exportieren.
- **Anwendung:** induktiver Sensor misst ein rotierendes Zahnrad; gesucht ist die Phasendifferenz zweier **nacheinander**
  aufgenommener Messungen. Bezug ist ein zweiter induktiver Sensor an der Maschinenachse (siehe *Referenzsensor*).
  Auswertung in `../csv_analysing.ipynb`; die Phasenberechnung ist dort noch nicht eingebaut.

## Hardware und Netzwerk (verifiziert)

| | |
|---|---|
| Master | ifm **AL1102** (PROFINET), SN 000214715827, FW `AL1x0x_cn_pn_v2.3.23`, MAC 00:02:01:67:1F:67/68 |
| Master-IP | `169.254.33.228` / 255.255.0.0 (Link-Local, kein DHCP) |
| Sensoren | zwei induktive Abstandssensoren **Baumer IR12.D06L-F50.GP1I.7BF** (Messsensor und Referenzsensor, Referenz ist als gleicher Typ angenommen) an frei wählbaren Ports; Messsensor zuletzt an Port 1 |
| PC (Linux) | Zorin OS, Ethernet `enp14s0` direkt am Master |

Der PC braucht eine Adresse im selben Netz, z. B. `169.254.33.10/16`:

- **Linux:** `nmcli dev modify enp14s0 ipv4.method manual ipv4.addresses 169.254.33.10/16`
  (gilt nur bis zum nächsten Neuverbinden). Der Monitor setzt sie automatisch, sobald der Master nicht erreichbar ist –
  aber nur an einem Ethernet-Anschluss mit Kabel, der **gar keine** IPv4-Adresse hat (abschaltbar im Reiter *Verbindung*).
- **macOS:** meist automatisch (selbst zugewiesene 169.254.x.x), sonst manuell unter Netzwerk → Adapter → TCP/IP.
- **Windows:** vergibt ohne DHCP nach ca. 1 Minute selbst eine 169.254.x.x-Adresse. Sonst als Administrator:
  `netsh interface ipv4 set address name="Ethernet" static 169.254.33.10 255.255.0.0`

IP des Masters unbekannt? Er sendet sie per LLDP: `sudo tcpdump -i <iface> -nn -vv -c 1 ether proto 0x88cc`

## Starten

| System | Starter |
|---|---|
| Linux | `Start_Linux.sh` – Rechtsklick → *Als Programm ausführen* (oder `./Start_Linux.sh`) |
| macOS | `Start_macOS.command` – Doppelklick im Finder |
| Windows mit Python | `Start_Windows.bat` – Doppelklick. Python 3 von python.org, bei Installation *Add python.exe to PATH* ankreuzen. |
| Windows ohne Python | `IO-Link-Monitor.exe` – Doppelklick. Vorher einmalig auf einem Windows-PC mit Python `Windows_EXE_bauen.bat` ausführen. |
| Direkt | `python3 iolink_monitor.py` |

- Alle Starter öffnen nur das Dashboard, wenn der Monitor schon läuft.
- Dashboard: http://localhost:8080 (Induktiv, mit Referenz), …/#verb (Verbindung).
  Belegt ein anderes Programm den Port 8080, nimmt der Monitor den nächsten freien (bis 8089); die Adresse steht im Konsolenfenster.
- Startet auch ohne Master; der Master kann später eingesteckt werden, der Monitor verbindet von selbst.
- Optionen (Starter reichen sie durch): `--master` (überschreibt die IP aus `verbindung.json`), `--induktiv-port`, `--ref-port` (Referenzsensor, 0 = aus), `--intervall`, `--web`, `--max`, `--kein-browser`.
- Windows: Das Konsolenfenster bleibt offen, solange der Monitor läuft. Schließen beendet ihn.
  Die `.exe` löst beim ersten Start evtl. SmartScreen aus („Weitere Informationen“ → „Trotzdem ausführen“).
  Einstellungen liegen neben der `.exe`; sie lässt sich mit den JSON-Dateien in jeden Ordner kopieren.
  Alte Dateinamen (`kalibrierung.json`, `induktiv.json`) werden beim Start automatisch umbenannt.

## Bedienung

### Allgemein
- Oben Umschalten zwischen **Induktiv** und **Verbindung**. In *Induktiv*: Port Messung, Port Referenz, Zeitfenster, Abtastung (60 ms … 10 s), Pause.
- **CSV exportieren:** `;`-getrennt, Dezimalkomma, UTF-8 mit BOM (Excel-tauglich), inkl. Rohwert-Hex.
- **Daten löschen** und **Beenden** brauchen einen zweiten Klick. Messwerte liegen nur im RAM – vor dem Beenden exportieren.

### Verbindung
- Kacheln: verbunden/getrennt (seit wann, Ursache), Antwortzeit, Werte/s, Abbrüche seit Start.
- **Master:** IP eintragen → *Verbinden* (wird in `verbindung.json` gespeichert). *Master suchen* prüft alle 169.254.x.x-Adressen
  aus der ARP-Tabelle des PCs, also Geräte, mit denen der PC schon Kontakt hatte; eine ganz unbekannte IP findet nur LLDP (siehe oben).
  Darunter Gerät, Seriennummer, Firmware.
- **Ports:** Modus, Status und Gerät aller 8 Ports (alle 5 s), mit Zuordnung zu den Ansichten.
- **PC-Netzwerk:** zeigt die 169.254.x.x-Adresse des PCs bzw. warnt, wenn keine da ist. Linux: automatische PC-IP an/aus,
  *PC-IP jetzt setzen*. Windows/macOS: Anleitung zum manuellen Setzen.
- **Ereignisprotokoll:** verbunden, getrennt (mit Ursache), IP gewechselt, PC-IP gesetzt.
- In den anderen Ansichten erscheint bei getrenntem Master ein roter Hinweis; Messwerte bleiben erhalten, der Graph zeigt eine Lücke.

### Induktiv
Die Ansicht hat oben die Kacheln und den Graphen des **Messsensors**, direkt darunter den **Referenzsensor**. Unter den Graphen stehen
**zwei Spalten**: links der Messsensor, rechts der Referenzsensor, jeweils mit eigener Kalibrierung (Kennlinie, Nullpunkt, bei Punktkalibrierung die Punkte) und der eingeklappten Dekodierung
(gleiche Funktionen, eigene Einstellungen). Die folgende Anleitung gilt für jede der beiden Spalten.

1. Sensor anstecken, oben bei **Port Messung** bzw. **Port Referenz** den Port wählen.
2. **Prozessdaten dekodieren** (in der Spalte): Startbit, Bitlänge, Vorzeichen, Faktor, Einheit und Schaltbit laut Datenblatt/IODD
   (*ProcessDataIn*, Bit-Offset gezählt ab dem niederwertigsten Bit). Die Bitanzeige zeigt live, welche Bits gelesen werden
   (blau = Wert, orange = Schaltbit). Eine Dekodierung, die nicht in die Prozessdaten passt, wird abgelehnt.
3. **Abstandskalibrierung:** Messobjekt auf bekannte Abstände bringen (Fühlerlehre, Endmaß, Mikrometertisch),
   mm eintragen, *Punkt aufnehmen* – gespeichert wird der Mittelwert des Rohwerts über 1/2/5 s (mit Streuung σ).
   Punkte auch von Hand möglich. Ab 2 Punkten Anzeige in mm, besser 5–10 Punkte über den ganzen Messbereich.
   - Kennlinie *stückweise linear* (durch alle Punkte, passt zur gekrümmten Kennlinie induktiver Sensoren) oder *Ausgleichsgerade*.
   - Spalte *Abw. Gerade* zeigt die Linearität; daneben die Kennlinie mit dem aktuellen Wert.
   - Außerhalb der kalibrierten Punkte wird extrapoliert und gewarnt.
4. **Nullpunkt:** *Auf 0 setzen* zeigt Wege relativ zur aktuellen Position.
5. **Herstellerwerte (Baumer IR12):** Knopf *Herstellerwerte laden* in der Dekodierung setzt beide Dinge auf einmal: 16 Bit ab Bit 16 (vorzeichenbehaftet), Faktor 1, kein Schaltbit, Rohwerte ab 32760 („kein Objekt“, `0x7FF8`) werden als Maximalwert 32759 = 6 mm angezeigt (Feld *Kein Objekt ab*), und die Kennlinie *Herstellerkalibrierung*: feste Gerade mm = Rohwert × 6/32759. Die Kalibrierpunkte werden dann nicht benutzt (und beim Laden gelöscht), der Punkt-Bereich ist ausgeblendet. Der Hersteller nennt keine mm-Formel (siehe Technik); die Gerade ist **nominell** und taugt für konstante, vergleichbare Werte, nicht für absolute mm.

Kacheln: Abstand, Min, Max, Spanne, Rauschen σ; der Schaltausgang erscheint als grünes Band unten im Graph.
Unter dem Graph steht der **Messwert des Referenzsensors** (aktueller Wert, Schaltausgang und eigener Zeitverlauf mit demselben Zeitfenster), sobald oben bei *Port Referenz* ein Port gewählt ist.
Eine Änderung von Startbit/Länge/Vorzeichen/Faktor löscht die Kalibrierpunkte (zweiter Klick nötig);
gespeicherte Messwerte werden dabei neu ausgewertet.

#### Referenzsensor (Index)
Zweiter induktiver Sensor, der eine Marke an der Achse erfasst. Er liefert den gemeinsamen Nullpunkt, um nacheinander
aufgenommene Messungen zu vergleichen.

1. Rechte Spalte unter den Graphen: dieselben Funktionen wie links (Dekodierung, Abstandskalibrierung, Nullpunkt),
   aber eigene Einstellungen. Das Schaltbit ist standardmäßig aus (-1); die Referenz zeigt zunächst nur den Abstand.
2. **Abtastung auf 60 ms** stellen (Standard ist 1 s) und nicht benötigte Ports abschalten.
3. Sein Messwert erscheint unter dem Graph des Messsensors (Wert, Schaltausgang, Zeitverlauf), sein Schaltsignal zusätzlich als orangefarbenes Band oben im Messgraph.
   Unter dem Referenz-Graph: Anzahl der Impulse, Periode (Median), Drehzahl bei einer Marke und kürzeste Marke in Messwerten
   (Warnung, wenn nur 1 Messwert). Die Impulse brauchen ein eingestelltes Schaltbit.
4. CSV (eine Datei für beide Sensoren): nach den Spalten des Messsensors folgen dieselben mit Präfix `ref_`:
   `ref_abstand_mm` (nur wenn kalibriert), `ref_rohwert_<einheit>`, `ref_schaltausgang`, `ref_rohwert_hex`.
   Sie fehlen, wenn kein Referenzwert aufgezeichnet wurde. Beide Sensoren haben denselben Zeitstempel; Dekodierung und
   Kalibrierung beider stehen in der letzten Kopfspalte. Ist der Port des Messsensors aus, bleiben dessen Spalten leer.

*Daten löschen* leert Mess- und Referenzkanal gemeinsam.

Voraussetzungen für die Phasenauswertung:
- Referenzsensor ist ein **IO-Link-Gerät** an einem IO-Link-Port (reiner Schaltausgang im DI-Modus wird nicht gelesen).
- Marke starr mit dem Zahnrad gekoppelt, **eine** pro Umdrehung, zwischen den Messungen nicht verändert; beide Sensoren nicht versetzen.
- Marke mindestens ~130 ms (2 Messwerte) sichtbar, Markenwinkel also ≥ ca. 0,8° × U/min.
- Zahnfrequenz (Zähne × U/min / 60) deutlich unter 8 Hz, besser 1–2 Hz.
- Phase je Messung: φ = 360° × Δt / T (T = Abstand der Referenzimpulse, Δt = Referenzimpuls → Zahnflanke), gemittelt;
  gesucht ist φ₂ − φ₁.

## Dateien

| Datei | Inhalt |
|---|---|
| `iolink_monitor.py` | Monitor: Webserver + Dashboard (HTML/JS eingebettet), alle Ansichten |
| `Start_Linux.sh` / `Start_macOS.command` / `Start_Windows.bat` | Starter Linux / macOS / Windows |
| `Windows_EXE_bauen.bat` | baut `IO-Link-Monitor.exe` mit PyInstaller (`--onefile`) |
| `iolink_auslesen.py` | einmalige Übersicht: Master-Infos und alle 8 Ports |
| `kalibrierung_induktiv.json` | Induktiv: Port, Dekodierung, Abstandskalibrierung, Nullpunkt des Messsensors; dasselbe für den Referenzsensor unter `referenz` (vom Monitor angelegt) |
| `verbindung.json` | Master-IP, PC-IP, automatische PC-IP an/aus (vom Monitor angelegt, sobald im Reiter *Verbindung* etwas geändert wird) |

## Technik

### ifm IoT Core API (HTTP POST JSON an `http://169.254.33.228/`)
- Einzelwert: `{"code":"request","cid":1,"adr":"/iolinkmaster/port[1]/iolinkdevice/pdin/getdata"}` → `data.value` (Hex-String)
- Mehrere: `adr:"/getdatamulti"`, `data:{"datatosend":[...]}` – Pfade **ohne** `/getdata`; leerer Port → Code 503
- ISDU lesen: `adr:"/iolinkmaster/port[1]/iolinkdevice/iolreadacyclic"`, `data:{"index":16,"subindex":0}`
  (16 = Hersteller, 18 = Produkt, 20 = Text, 21 = Seriennr.)
- Baum: `adr:"/gettree"`

### Sensor Baumer IR12.D06L-F50.GP1I.7BF (IODD `Baumer-IRxxDxxL_ID2001-20190628-IODD1.1`, IODD-Finder, Vendor 350, Device 2001)
- Datenblatt: linearisiert (End-of-Line-Kalibrierung), Messbereich 0 … 6 mm, Auflösung < 0,003 mm, Wiederholgenauigkeit 0,01 mm, Linearitätsfehler ±25 µm (0 … 4 mm) bzw. ±60 µm (0 … 6 mm), Temperaturdrift ±2 % (0 … 4 mm) bzw. ±3 % (0 … 6 mm) vom Messbereichsende.
- ProcessDataIn, 32 Bit: Bits 16–31 Messwert (Int16), Bits 8–15 Skalierung (Int8, im Betrieb 0), Bit 0 SSC1 (Abstand), Bit 1 SSC2, Bit 3 Alarm, Bit 4 SSC3 (Frequenz), Bit 5 SSC4 (Zähler).
- **Einheit des Messwerts: keine** (Messwert-Descriptor ISDU 16512, Einheiten-Code 1997 = „None“). Die Eingangsskala (ISDU 200, im Sensor per Teach einstellbar) hat Werte 0 … 32759, Standard Ein-/Ausgang gleich (0 → 0, 32759 → 32759). Werte ab 32760 sind Sonderwerte (`0x7FF8` = 32760 sobald kein Objekt im Messbereich ist).
- Eine mm-Formel steht weder in der IODD noch im Datenblatt. Die nominelle Zuordnung 0 … 32759 Digits = 0 … 6 mm ist eine **Annahme** (nicht belegt) und im Monitor als *Herstellerkalibrierung* hinterlegt. Echte mm gibt nur eine Kalibrierung mit bekannten Abständen.
- Weitere ISDU: 88 Messwerte (Abstand, Frequenz, Amplitude), 208 Gerätetemperatur, 1000 Baumer-Kommando.

### Gemessene Grenzen
- IO-Link-Zyklus Port 1: **3,9 ms** (COM2).
- IoT-Core-API: **max. ~16,7 Hz** (fest ~60 ms pro Anfrage mit Keep-Alive). `getdatamulti` mit 2 Ports: 64 ms.
- Parallele Verbindungen helfen nicht (2–8 Verbindungen: ~14,7 Hz + Fehler). Ohne Keep-Alive gelegentlich Connect-Timeouts von mehreren Sekunden.
- **Solange eine Keep-Alive-Verbindung offen ist (Monitor läuft), beantwortet der Master keine zweite Verbindung** (Timeout).
  Deshalb läuft im Monitor alles über eine gemeinsame Verbindung mit Lock, und `iolink_auslesen.py`
  funktioniert nur, wenn der Monitor beendet ist.

### Aufbau von `iolink_monitor.py`
- Eine einzige Keep-Alive-Verbindung (`master`, mit Lock; Host im laufenden Betrieb änderbar). Ein Polling-Thread liest alle aktiven Ports in **einer** `getdatamulti`-Anfrage.
  Ansichten auf demselben Port teilen sich die Daten. Produktname wird nachgeladen (nach Start/Portwechsel/Umstecken).
- Pro Kanal (`ind`, `ref`) ein Ringpuffer `(ts, wert_unkalibriert, hex, schaltbit)`, max. 500 000 Werte. Ein Zähler `gen`
  signalisiert dem Browser „neu laden“ (Löschen, Portwechsel, neue Dekodierung).
- Alle Werte einer Abfragerunde bekommen denselben Zeitstempel und werden unter einem Lock angehängt.
- `ind` und `ref` sind gleich aufgebaut: `sensor(kid)` liefert Port, Dekoder und Kalibrierung, die Befehle `/api/ind/*`
  wirken je nach `k` im Body auf `ind` oder `ref`, die Browser-Ansicht `v_ind` zeigt beide: pro Sensor ein Zustandsobjekt `Z.ind` / `Z.ref` (Dekodierung, Kalibrierfunktion, Rohdaten-Hex), die Spalten werden von `spaltenHtml()` mit Element-Präfix `i_` bzw. `r_` erzeugt.
  `ref` wird `ind` über den Zeitstempel zugeordnet (CSV und `/api/daten?k=ind`, Zeilen `[ts, wert, schaltbit,
  ref_schaltbit|null, ref_wert|null]`; `cfg.ref` enthält Dekodierung und Kalibrierung des Referenzsensors für die Anzeige unter dem Graph). Alte Dateien mit nur `referenz.port`/`schaltbit` werden beim Laden übernommen.
- Kalibrierung wird angewandt bei Anzeige und CSV, gespeichert werden Rohwerte. Kennlinienfunktion existiert doppelt:
  `kal_funktion()` (Python, CSV) und `kalFunktion()` (JS, Anzeige) – bei Änderungen beide anpassen.
- Verbindungsüberwachung im Polling-Thread: auch ohne aktiven Port eine Anfrage (`/deviceinfo/productcode`), damit der Status stimmt.
  Zustand `vstat` + Protokoll `vlog`; bei getrenntem Master Wiederholung höchstens 1×/s, Linux-Auto-IP höchstens alle 10 s.
  Master-Infos und Port-Übersicht alle 5 s (eine `getdatamulti`-Anfrage mit 29 Pfaden).
- Starter übergeben keine `--master`-IP mehr (sonst würde die im Dashboard gewählte IP überschrieben) und setzen keine PC-IP mehr – das macht der Monitor.
- Induktiv- und Referenz-Port stehen in `kalibrierung_induktiv.json`.
- Browser fragt im Takt der Abtastung inkrementell ab (`/api/daten?k=ind|ref&seit=…`); Graph zeichnet pro Pixelspalte Min/Max.
- Zwei-Klick-Bestätigung im Knopf, weil `confirm()` im eingebetteten Browser blockiert ist.
- Bei `sys.frozen` (PyInstaller) liegen die JSON-Dateien neben der `.exe`. Läuft auf dem Web-Port schon ein Monitor (`monitor_laeuft()`), öffnet ein zweiter Start nur das Dashboard (Exit 1); bei fremden Programmen geht es mit dem nächsten Port weiter.
- Windows-Besonderheiten: `SO_EXCLUSIVEADDRUSE` statt `SO_REUSEADDR` (sonst könnten zwei Monitore denselben Port belegen);
  `uhr()` liefert vor Python 3.13 feine Zeitstempel über `perf_counter()`, weil `time.time()` dort nur ca. 16 ms auflösen kann.
- `.bat`-Dateien bewusst nur ASCII + CRLF (cmd-Codepage); `../.gitattributes` schützt die Zeilenenden.

## Status
- Auf Linux getestet (bis 2026-11): Ansichten, CSV, Starter `Start_Linux.sh`, Doppelstart. Die Temperatur-Ansicht (autosen AT001, Kalibrierung, coF) wurde am 2026-12-09 entfernt.
- 2026-12-09: Herstellerkalibrierung (Knopf, Kennlinie, Sonderwert ab 32760 als 6 mm anzeigen, aufgeräumte Spalten) nur mit simuliertem Master (Prozessdaten wie der Baumer-Sensor, mit „kein Objekt“-Phasen) geprüft; die Einstellungen für beide Sensoren stehen in `kalibrierung_induktiv.json`, die alte Kalibrierung (32 Bit, zwei Punkte, 6-mm-Punkt = Sonderwert) wurde dabei ersetzt (steht in der Git-Historie).
- 2026-12-09: Entfernen der Temperatur, Referenz-Messwert unter dem Induktiv-Graph, zwei Spalten für Messsensor und Referenz (Reiter *Referenz* entfällt) nur mit simuliertem Master (lokaler Testserver) im Browser geprüft (Induktiv, Referenz, Verbindung, CSV), **nicht mit dem echten AL1102**.
- Verbindung (2026-11-15): Start ohne Master, Anzeige/Protokoll, IP wechseln, Suche, *PC-IP jetzt setzen* (ohne Änderung) mit dem echten PC getestet;
  Abziehen/Wiedereinstecken nur mit simuliertem Master (lokaler Testserver), **nicht mit dem echten AL1102**. Auto-IP hat bisher nie etwas gesetzt.
- Induktiv-Ansicht (vor 2026-12) nur mit dem AT001 an Port 1 als Ersatz getestet (Dekodierung, Kalibrierung, Nullpunkt, Schaltbit, CSV,
  Speichern über Neustart). **Noch kein induktiver Sensor angeschlossen**; `kalibrierung_induktiv.json` enthält noch keine Kalibrierpunkte.
- Referenzsensor inkl. eigener Dekodierung/Kalibrierung (2026-11-27, macOS): API, CSV und Oberfläche **nur mit simuliertem
  Master** (lokaler Testserver) getestet, **nicht mit AL1102 und echten Sensoren**.
- 2026-12-16: Windows-Anpassungen (Doppelstart, Port-Ausweichen, Zeitstempel, Fehlertext 10060, `netsh`-Hinweis). Auf Windows per
  GitHub Actions (`windows-latest`) mit **simuliertem Master** geprüft: Skript (Python 3.12 und 3.13), `Start_Windows.bat`,
  `Windows_EXE_bauen.bat` und die fertige `.exe` – jeweils Messwerte (~16,6/s), CSV, Doppelstart, belegter Port.
  Wiederholen: Workflow `../.github/workflows/windows-test.yml` (Push auf Branch `windows-test`), Testskript `../.github/windows_test.py`.
- Ungetestet: Windows mit echtem AL1102 (auch automatische 169.254-Adresse und SmartScreen), `Start_macOS.command` (macOS), echte 2-Punkt-Kalibrierung.
- Git-Repo ist der übergeordnete Ordner `wbk-data-analysis` (VS Code GitDoc committet beim Speichern).

## Arbeitsweise (für Claude)
- Deutsch, knapp. Befehle selbst ausführen statt den Nutzer tippen zu lassen; Sicherheitssperren nicht umgehen.
  Befehle mit `sudo` im Terminal-Tab starten, der Nutzer tippt das Passwort.
- Nach längeren Aufgaben (> ~3 min) PushNotification mit dem Ergebnis vorne.
