# SCRUB NOTES — for the owner only. DO NOT ATTACH this file.

Attach: `README.txt`, `sasl_preauth_frame_client.py`, optionally `suggested-fix-NettyRpcServerPreambleHandler.java.diff`
(send the files, not the folder: the folder name carries the internal case ID; if you zip, zip the three files only).
Not attached (internal harness): `run.sh`, `batch.sh`, `spec.txt` (run layout, node paths, arm list), `analyze.py`,
`build-patched.sh`, `hprof-stacks.py`, `u12_sampler.py`, `U12Control.java` (victim probe; not needed to reproduce),
`log4j2-quiet.properties`, `kat/`, and the Kerberos kit `experiments/OOM-exp/hbase/kerberos/` (MiniKdc, node names, paths).

## Sources (prepared 2026-12-12)

| Attachment | Source |
|---|---|
| `sasl_preauth_frame_client.py` | `experiments/OOM-exp/hbase/cases/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB/harness/u12_attacker.py` |
| `suggested-fix-NettyRpcServerPreambleHandler.java.diff` | `…/harness/u12-sasl-cap.diff` |

## Changes

`sasl_preauth_frame_client.py` (from `u12_attacker.py`):
- Docstring rewritten as one neutral paragraph (what each connection sends, the two modes, when a connection counts as
  held, log/dry-run). Removed "OOM-exp hbase:U12 attacker", "design §2.5/§2.8", arm names T-D/C-D/I-D/T-H/C-H/I-H,
  "(A2)", "the C-D control", "C-H: 8 x 256 MiB frames", and the per-rung internal detail (now summarised as
  "1 GiB down to 16 KiB").
- Comment in `alive()` rewritten: removed "A2 (stage 2, 2026-12-10)", the "Before A2 …" history line and the run ID
  "T-D-S-1 attempt 1" with its counts. The logic is unchanged.
- No other line changed: `diff` of the two files from the `import` line on shows only that comment. The original
  already had only the `complete` and `hold` modes; all its options affect what is sent or when the client stops
  (none is diagnostic-only), so all were kept, with the same defaults (`--host` still required, port 16020).
  `import os` (unused) left in place to keep the code identical.

`suggested-fix-NettyRpcServerPreambleHandler.java.diff` (from `u12-sasl-cap.diff`): the three comment lines
"U12 intervention (diagnostic build only): bound the pre-authentication SASL frame by the same
hbase.ipc.max.request.size … (failFast: …)" removed; one leading context line (`// resp == PreambleResponse.SUCCEED`)
dropped so that leading and trailing context are both 3 lines; hunk header `@@ -80,8 +80,11 @@` → `@@ -81,7 +81,7 @@`.
The one changed code line (`Integer.MAX_VALUE` → `rpcServer.maxRequestSize`) is unchanged.

`README.txt`: new. Numbers taken from the report body only (2,147,483,632; 256 MiB; heap 2 GiB / `HBASE_OFFHEAPSIZE=8g`;
about 3 s; 3 GiB / 4 GiB; about 1,270 connections, about 27 minutes; 4 GiB/4 GiB about 11 minutes; 256 KiB / 5 MiB
Puts; eight 256 MiB frames). Command options taken from the run script: complete arm `--mode complete --auth 81 --k 1`;
control `--decl 268435456 --repeat 8`; hold arm `--mode hold --auth 81 --eloops 2×nproc --ladder-max 2700 --hold 180`
(`--cmax` was a per-node file-descriptor bound, left at the script default 20000). Two values are illustrative, not
what the runs passed: `--bulk-fixed 1270` in the SIMPLE control (the runs used a per-run predicted count from
`analyze.py`), and `HBASE_HEAPSIZE=2g` as the way to set the heap (the kit set exactly that env var for the RS).
The report's "≈ 30 GiB" default heap is stated as "about 30 GiB"; the 32-core / 125 GiB machine is not named.

## Behaviour check (nothing connected)

- `py_compile`: OK. `--dry-run` output of both scripts for `--mode hold` and `--mode complete`: identical.
- Byte comparison (script in `/tmp/u12verify/verify.py`, not in the repo): both modules loaded; constants `DECL_MAX`,
  `JUNK`, `RUNGS`, `TOPUP` equal; `socket.create_connection` replaced by an in-memory fake socket that records the
  SHA-256 and length of everything passed to `sendall` (and answers the liveness peek as "held" or "closed"),
  `time.sleep` stubbed; `main()` of both run with the same arguments:
  - complete, default 2 GiB frame, `--k 1`: 1 stream of 2,147,483,642 B (6 + 4 + 2,147,483,632), identical;
  - complete control `--decl 268435456 --repeat 8`: 8 streams of 268,435,466 B, identical;
  - complete `--k 3 --repeat 2`, small `--decl`; complete `--auth 80`: identical;
  - hold, all held up to `--cmax 5` (`--bulk-workers 1`): identical;
  - hold with server refusals after N connections (bulk, then ladder rungs, 16-worker rungs) and hold `--auth 80
    --bulk-fixed 4` (all refused): the set of distinct per-connection streams is identical (the number of attempts per
    16-worker rung varies from run to run in both scripts, because the workers race on the stop flag);
  - one stream checked against an independent construction `b'HBas' + [0, 81] + int32 length + JUNK per 1 MiB chunk`: equal.
- `git apply --check` of the diff in `~/hbase-2.6.7` (rel/2.6.7 source tree, `pom.xml` revision 2.6.7, not a git
  checkout): OK. `patch -p1 --dry-run`: applies at line 81 without fuzz.

## Report text

Body sentence updated to name `sasl_preauth_frame_client.py` and `suggested-fix-NettyRpcServerPreambleHandler.java.diff`.

## Scan

grep (case-insensitive) over the three attachment files for `U12`, `OOM-exp`, `stage`, `design`, `pc[0-9]`,
`cloudlab`, `jason`, `jingsong`, `/mydata`, `/users`, `umass`, `minikdc`, `kerberos/`, `/proj`, `/tmp`, `~/`, `T-D`,
`C-D`, `I-H`, `A2`, `yang`: no hits, apart from one false positive in the script, the log state name
`stalled-at-decl-1` (matches `t-d` case-insensitively; neutral, kept).
