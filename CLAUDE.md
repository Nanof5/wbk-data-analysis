# wbk-data-analysis: summary for Claude

- **Overview of the whole project (monitor, generator for synthetic data, analysis notebook, CSV format, open points): `README.md` in the project folder – read first.**
- Contains the **IO-Link Monitor** (`IO-Link Monitor/`): live display, calibration and CSV export for IO-Link sensors on the ifm AL1102. Full documentation and technical details: `IO-Link Monitor/README.md`.
- While the monitor is running, the master does not answer a second connection. The characteristic curve exists twice (`kal_funktion()` Python, `kalFunktion()` JS): change both.
- Language: the monitor (code, UI, docs) stays German; everything else in the repo is in English.
- Reply in German, briefly. Run commands yourself; start `sudo` in the terminal tab, Niklas types the password.

## Handover in Anytype
Project status in the Anytype space „Claude Gedächtnis“: handover „IO-Link Monitor: Stand, Hardware und Technik“ (project „IO-Link Monitor (WBK)“). At the end of larger tasks update the handover (`/uebergabe`), and the README too when the status changes.
