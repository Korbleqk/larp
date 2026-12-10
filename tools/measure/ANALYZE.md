# analyze.py: a redacted report of one measurement run

`analyze.py` reads the files one `tools/measure/Measure-Scene.ps1` run writes (`<tag>.summary.json`,
`<tag>.presentmon.csv`, `<tag>.log`; the scripts are in #664) and needs nothing else: Python 3.10+, standard
library only, no title, GPU or PresentMon.

`analyze.py` (optional, Python 3.10+, standard library only) checks one run's evidence and writes a redacted
`<tag>.report.json` (schema `larp-measure-report@1`, see `report.schema.json`) plus a short `<tag>.summary.md`
that is safe to review before attaching. It never starts the title and never parses or runs a game file. The
identity hashes (`--game`, `--save`, ...) read the whole files you name, locally; only their SHA-256 digests go into
the report.

If you plan to share a Windows capture, run `analyze.py` on the PC that recorded it.
`host.cpu`, `host.gpu`, `host.driver` and `host.ram_bytes` describe the PC running the analyzer,
not proof of which processor or GPU rendered the title. Copying the same three input files to
another PC can therefore change those fields while the captured frame times stay the same.
For a log you received from someone else, its startup `cpu` line names the original processor.
The first number on its `memory` line gives physical RAM in whole MiB. The later commit-limit
number includes the page file.

GPU discovery first uses `nvidia-smi`: it accepts one complete name/driver pair, including
several NVIDIA rows with exactly the same identity, and never combines fields from different
sources. Different or incomplete identities across several NVIDIA adapters are ambiguous. If
NVIDIA discovery is unavailable, fails or is incomplete, a bounded, non-interactive PowerShell
CIM query reads `Win32_VideoController.Name` and `DriverVersion` as JSON. CIM is accepted only
when it enumerates exactly one adapter with both values; multiple adapters, even identical ones,
are not disambiguated by vendor, order or apparent activity. An ambiguous or unreadable identity
stays `null` and does not change the capture verdict.

On a multi-adapter PC, or when analyzing the capture elsewhere, explicitly identify the analyzer
host with both overrides (neither value is executed or combined with discovered values):

```powershell
python tools\measure\analyze.py --summary measure-out\main-1.summary.json `
  --scene-id town --measure-sec 300 --presentmon-exit 0 `
  --host-gpu "AMD Radeon RX 7900 XTX" --host-driver "32.0.12033.1030"
```

These host fields are metadata only. NAT-002 comparison tooling remains responsible for rejecting
or qualifying comparisons with missing or differing identity; these options do not relax its checks.

```powershell
python tools\measure\analyze.py --summary measure-out\main-1.summary.json `
  --scene-id town --measure-sec 300 --presentmon-exit 0 `
  --game D:\game\<title>.exe --save D:\larp-measure\data\<title id>\saves\<save> `
  --presentmon C:\tools\PresentMon.exe
```

The CSV and log are inferred beside the summary (`--csv` / `--log` override). PresentMon v2 (`TimeInMs` /
`CPUStartTimeInMs` / `CPUStartTime`), v1 (`TimeInSeconds`) and older CSVs are all read; without a usable time
column the duration is the sum of the frame gaps. When both the summary and the CSV give a duration,
the report uses the shorter one to check how much of the requested window was captured. Exit code and `status`:

- **pass (0)** — summary `valid`, usable PresentMon capture, recognized log, no crash or device removal,
  log not stale, full timing versus `--measure-sec`.
- **fail (1)** — a confirmed crash or GPU device removal in the log or exit code.
- **inconclusive (2)** — the evidence does not support a verdict: unreadable/invalid summary, black/menu
  run, missing or unusable CSV/log, unknown or stale log, incomplete timing, non-zero PresentMon exit.

Usernames, absolute paths, hostnames, e-mails and IPs are stripped from the report; version fields and
hashes are kept. Metrics are observations, not gates. Tests: `python -m unittest discover -s tools/measure/tests -v`.
