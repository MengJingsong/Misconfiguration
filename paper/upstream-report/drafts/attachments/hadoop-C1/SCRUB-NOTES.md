# SCRUB NOTES — for the owner only. DO NOT ATTACH this file.

Attach: `README.txt`, `ipc_stalled_frames.py`, optionally `suggested-mitigation-Server.java.diff` (send the files, not the
folder: the folder name carries the internal case ID).
Not attached: `run.sh`, `batch.sh` (run layout, node paths), `authcheck.py`, `kcheck.py`, `verdict.py`, `summarize.py`,
`dump-analyze.sh`, `excerpt.sh`, `spec-*.txt`, `tests/`, `NnProbe.java` (victim probe; not needed to reproduce).

## Sources (prepared 2026-12-10)

| Attachment | Source |
|---|---|
| `ipc_stalled_frames.py` | `experiments/OOM-exp/hadoop/kerberos/C1/harness/stall.py` |
| `suggested-mitigation-Server.java.diff` | `experiments/OOM-exp/hadoop/cases/ipc.maximum.data.length--stalled-frame-per-connection/harness/i2/server-i2.diff` |

## Changes

`ipc_stalled_frames.py` (from `stall.py`):
- Docstring rewritten (removed "C1 attacker", "Kerberos arm (2026-12-08) change from the stage-2 copy", "run with python3 -I").
- Removed the diagnostic options `--pid` (stop when the server pid exits; needs the server's pid, i.e. same host),
  `--histo-at`, `--histo-cmd` (ran a shell command, `jcmd … GC.class_histogram`, after connection K) and the
  `subprocess`/`alive()` code. In the runs `--pid` only made the client stop early once the NameNode had exited;
  without it the client holds until `--hold` ends. Bytes sent are unaffected.
- `--host` now defaults to 127.0.0.1 (was required); `--n` defaults to 32 (was required); `--log` defaults to
  `ipc_stalled_frames.jsonl` (was required); new `--dry-run`. The `start` log event no longer records `pid`.
- Payload construction (`b"hrpc" + [9, 0, auth & 0xFF] + int32 length`), connect, gap, receive check and hold unchanged.

`suggested-mitigation-Server.java.diff` (from `server-i2.diff`): header lines `--- Server.java.orig <timestamp -0500>` /
`+++ Server.java <timestamp>` → `--- a/<repo path>` / `+++ b/<repo path>` (the timestamps carried a time zone);
the three `C1-I2:` comment tags removed (comment text kept). Code lines unchanged.

## Behaviour check (nothing connected)

- `py_compile`: OK. `--dry-run --auth -33` → `687270630900df08000000`, which is the payload recorded in the Kerberos
  runs (`kerberos/C1/RESULTS.md`, KT2G-1); `--auth 0` → `6872706309000008000000`.
- `patch -p1 --dry-run` of the diff against `systems/hadoop/source` (3.4.2) `Server.java`: applies cleanly.

## Note for the report text

The draft body calls the script `stall.py`; rename to `ipc_stalled_frames.py` there (not changed here).

## Scan

Same grep as in the hand-back report over the three attachment files: no hits.
