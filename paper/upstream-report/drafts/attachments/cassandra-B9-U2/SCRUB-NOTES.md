# SCRUB NOTES — for the owner only. DO NOT ATTACH this file.

One folder for the merged B9 + U2 thread. Attach: `README.txt`, `v4_frames_client.py`, `cql_v4.py`,
`prelogin_stall_client.py`, and optionally `v4_preauth_probe.py` (send the files, not the folder: the folder name
carries internal case IDs; if you zip, zip the files only). If you send B9 and U2 separately after all: B9 needs
`v4_frames_client.py` + `cql_v4.py`; U2 needs `prelogin_stall_client.py` (+ optional `v4_preauth_probe.py`); split the README's steps 1–2 / 3 accordingly.
Not attached (internal harness): `run3b.sh` (hostname, `/mydata` paths), `ctl.sh`, `queue1.sh`, `selfcheck.py`,
`victim.py`, `victimsum.py`, `admin.py`, `peaks.py`, `vsum.py`, `nmt.*`, `B9Sample.java`, `ntfr.btm`, `probe/`.

## Sources (prepared 2026-12-10)

| Attachment | Source |
|---|---|
| `v4_frames_client.py` | `experiments/OOM-exp/cassandra/stage3b-client-trigger/logs/B9/harness/atk.py` |
| `cql_v4.py` | `…/logs/B9/harness/cql4.py` |
| `prelogin_stall_client.py` | `…/logs/U2/harness/stall_client.py` |
| `v4_preauth_probe.py` | `…/logs/U2/harness/preauth_probe.py` |

## Changes

`v4_frames_client.py` (from `atk.py`):
- Docstring rewritten (removed "B9 3-b confirm attacker", "stage 2's prepared INSERT", "stage 2's T burst", "stage 2's sustain", "connection stage AUTHENTICATING/ESTABLISHED").
- `from cql4 import *` → `import cql_v4` + `from cql_v4 import *`.
- New options `--host` (default 127.0.0.1; the target was the module constant `127.0.0.81`), `--port` (9042),
  `--src-prefix` (default `127.0.1.`, i.e. the original source binding 127.0.1.(i//per_src+1); `none` = no bind), `--dry-run`.
  `probe` used the literal `'127.0.1.1'`; now `src_of(0, 8)` = the same address by default.
- First output line `ATTACK …` → `START …`; local variable `t2` → `t_resp` (name only).
- Frame construction (`mkframe`, EXECUTE/OPTIONS bodies, random statement id, stream ids, pacing, barrier, limiter, half-send, probes p1–p4 incl. the `vks.kv` query text) unchanged.

`cql_v4.py` (from `cql4.py`): docstring rewritten (removed "B9 3-b confirm (2026-11-24)", `admin.py`, `victim.py`);
`HOST` `127.0.0.81` → `127.0.0.1` (overridden by `--host`); `sock()` default `host=HOST` (bound at definition) →
`host=None` meaning the current module `HOST`/`PORT`; removed the unused `login()` and the RESULT-rows parser (used only by `admin.py`/`victim.py`).

`prelogin_stall_client.py` (from `stall_client.py`): header comment rewritten (removed "U2 stage 2 (2026-11-17)",
"derived from the stage-4 recheck hold_prelogin.py (case §2.5 item 2)", "Harness detail (not in the design text)");
the 7 positional arguments are now optional with defaults `partial 127.0.0.1 9042 1120 16777207 10 60` (the
automatic-budget run's values); `--dry-run` added. Sending logic unchanged (checked by `diff`: only the argument lines differ).

`v4_preauth_probe.py` (from `preauth_probe.py`): docstring rewritten (removed "U2 3-b confirm (2026-11-24)", "victim");
`<host> <port> <victim_password>` → `[host] [port] [--user ROLE --password PW]`; the role name `victim` was hard-coded
in P5/P6 and is now `--user`; P5/P6 run only when `--user` and `--password` are given (to send the original bytes:
`--user victim --password <pw>`). P1–P4 and P7 unchanged.

## Behaviour check (nothing connected)

- `py_compile` of all four: OK (Python 3.10).
- Loaded the original `atk.py` and the new `v4_frames_client.py` side by side with `os.urandom` fixed: `mkframe('exec')`
  and `mkframe('opt')` byte-identical (15,728,684 B each); STARTUP frame, the p3 QUERY frame identical; `src_of(i, 8)`
  identical for i = 0, 7, 8, 1099 (127.0.1.1 … 127.0.1.138).
- `prelogin_stall_client.py --dry-run`: header `040000010500fffff7` (v4, stream 1, OPTIONS, length 16,777,207) + 16,777,206 zero bytes, as in the original.
- `v4_frames_client.py burst --mode exec|opt --dry-run`: frame sizes 15,728,684 B.

## Note for the report text

The B9 draft calls the files `atk.py` / `cql4.py` and the U2 draft `stall_client.py`; update the names in the report
bodies to `v4_frames_client.py` / `cql_v4.py` / `prelogin_stall_client.py` when you merge them (not changed here).

## Scan

Same grep as in the hand-back report over the five attachment files: no hits (one false hit, the local variable `t2`, renamed).
