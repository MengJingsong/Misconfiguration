# SCRUB NOTES — for the owner only. DO NOT ATTACH this file.

Attach: `README.txt`, `v5_nonreading_client.py`, `v5_preauth_check.py`, `driver_path.py` (send the files, not this
folder: the folder name carries the internal case ID; if you zip, zip the four files only).
Not attached (internal harness): `arm.sh`, `ctl.sh`, `tmpl-3b.sh`, `build.sh`, `jv.sh`, `nmt.*`, `ss.sh`, `*Sample.java`,
`B13Load.java`, `b13peaks.py`, `vsum.py`, `victim.py` (optional victim client; not needed to reproduce), `*.diff`,
the intervention patch (the report quotes its idea only).

## Sources (prepared 2026-12-10)

| Attachment | Source |
|---|---|
| `v5_nonreading_client.py` | `experiments/OOM-exp/cassandra/stage3b-client-trigger/logs/B13/harness/stall5.py` |
| `v5_preauth_check.py` | `…/logs/B13/harness/preauth5.py` |
| `driver_path.py` | `…/logs/B13/harness/drv.py` |

## Changes

`v5_nonreading_client.py` (from `stall5.py`):
- Docstring rewritten (removed "B13", "from stage-4 stall-client.py", "3-b confirm (2026-11-24)", "stage-2", "calibration arm", "pre-auth arm", "large-R arms").
- Positional args `<host> <C> <R> <w> <period> <mode> <stop-file> [burst_after burst]` → argparse options `--host`
  (default 127.0.0.1), `--port` (default 9042; was hard-coded 9042), `--conns`, `--per-conn`, `--per-wave`, `--period`,
  `--mode`, `--stop-file` (default `stop.flag`), `--burst-after`, `--burst`. Defaults = the pre-auth run (16, 2,400,000, 6,000, 1 s, stall).
- Env vars `B13_USER`/`B13_PASS`/`B13_PREAUTH`/`B13_SAME`/`B13_QUERY` → `--user`/`--password`/`--preauth`/`--same-request`/`--query`; error text adjusted.
- **Default query text** `SELECT v FROM b13.t WHERE pk = {pk}` → `SELECT v FROM ks1.t WHERE pk = {pk}` (keyspace name was
  the case ID). Same length (3 characters), so every frame has the same size (61 B per request) and the same layout;
  only those 3 bytes (and the CRC) differ. In the pre-auth runs the query is never parsed (refused as "Unexpected message
  QUERY"), so the server's behaviour is the same. To send the original bytes exactly: `--query 'SELECT v FROM b13.t WHERE pk = {pk}'` (do not put that in the README).
- `import drv` → `import driver_path`; `enc()` moved above the connect loop (definition order only); new `--dry-run`.
- Everything that builds or sends bytes (STARTUP, SASL PLAIN, segment encoding, stream ids, pacing, SO_RCVBUF, SO_LINGER close) unchanged.

`v5_preauth_check.py` (from `preauth5.py`): docstring rewritten (removed "B13 3-b confirm (2026-11-24)"); positional
`<host> [N] [query]` → `--host` (127.0.0.1), `--port` (9042, was hard-coded), `--n` (3), `--query`; default query
`… b13.t …` → `… ks1.t …` (same length, as above); `drv` → `driver_path`. Logic unchanged.

`driver_path.py` (from `drv.py`): docstring rewritten (removed "networking_cache_size case 9c"); the default
`~/cassandra-run3` (home path) removed: `CASSANDRA_HOME` is now required, with a clear error if missing or if the driver zip is not found.

## Behaviour check (nothing connected)

- `py_compile` of all three: OK (Python 3.10).
- Byte comparison: with `CASSANDRA_HOME=systems/cassandra/source` (holds `lib/cassandra-driver-internal-only-3.29.0.zip`),
  `v5_nonreading_client.py --dry-run --query 'SELECT v FROM b13.t WHERE pk = {pk}'` printed the STARTUP frame (31 B) and
  the first QUERY request (61 B); a reference script built the same two frames with the **original** `drv.py` and the
  original expressions from `stall5.py`: `diff` → identical. With the new default query: 61 B, differs only in `b13`→`ks1` and the CRC.
- `v5_preauth_check.py -h` parses.

## Note for the report text

The draft body names `stall5.py`, `drv.py`, `preauth5.py`; rename to `v5_nonreading_client.py`, `driver_path.py`,
`v5_preauth_check.py` there (not changed here).

## Scan

Same grep as in the hand-back report over the four attachment files: no hits.
