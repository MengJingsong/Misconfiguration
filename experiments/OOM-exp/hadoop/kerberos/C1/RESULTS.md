# C1 Kerberos arm — results (A7, 2026-12-08)

Design: [`DESIGN.md`](DESIGN.md) (frozen 2026-12-08 21:36 MST, sha256 of §1–§7 `57f7fddd…eb838`; frozen files §8). Kit:
[`../README.md`](../README.md) (unchanged by this arm). Case: [stage 2](../../cases/ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md),
[stage 3-b](../../stage3b-client-trigger/C1.md). Node `pc26`; full run data `/mydata/jingsong-oom/kerberos/C1/runs/<run>/`
(heap dumps kept there); excerpts here in [`logs/<run>/`](logs/), analysis outputs in [`logs/analysis/`](logs/analysis/)
(`summary.jsonl`, `kcheck.jsonl`, `auth.jsonl`, `verdict.jsonl`), driver log [`logs/batch.log`](logs/batch.log).

## Verdict (frozen rule, `verdict.py`)

| Arm | Runs | Result |
|---|---|---|
| **K-T2G** (SASL auth byte `0xDF`, no credential, NN 2 GiB) | KT2G-1, -2, -3 | **PASS 3/3** (0 FAIL, 0 INVALID, no rerun) |
| **K-NONE** (auth byte NONE, negative check) | KNONE-1 | **PASS 1/1** |
| **Label** | | **`CONFIRMED: unauthenticated client under Kerberos`** |

Strict reading: on a Kerberos-secured NameNode (`hadoop.security.authentication=kerberos`, SIMPLE disabled, service-level
authorization on), a client **with no principal and no ticket** that sends `hrpc` 09 00 **DF** + a 134,217,728-byte frame
length per connection and stalls makes the NameNode's IPC Reader allocate one 128 MiB heap buffer per connection **before any
SASL exchange**; the 15th such connection throws `OutOfMemoryError: Java heap space` at `Server.java:2544` and the NameNode
exits (status 1), 3/3, exactly as stage 2 under `simple` auth (k = 15, 15, 15 both times). The same bytes with auth byte NONE
are refused at once (`SIMPLE authentication is not enabled`) without any buffer. **No owner call** is open: no frozen script or
procedure was found defective after a reading (the two defects of §8 of the design were found by the pilots and fixed before
the freeze), so strict and lenient counts are the same.

## Environment (recorded per run)

`pc26` (`pc26.cloudlab.umass.edu`, Ubuntu 22.04, kernel 5.15.0-203, 40 cores, 251 GiB, 8 GiB swap partition), OpenJDK
`1.8.0_514`, Hadoop 3.4.2 (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`). MiniKdc realm `EXAMPLE.COM`,
one KDC for pilots and runs (pid 27353, `localhost:34253`, started 21:27:18 MST, stopped 21:50:13). Per run (`getconf.txt`,
`vmflags.txt`, `env.txt`): `hadoop.security.authentication=kerberos`, `hadoop.security.authorization=true`,
`hadoop.rpc.protection=authentication`, `ipc.maximum.data.length=134217728`, `ipc.server.max.connections=0`, all other IPC capacity
settings shipped (same list as stage 2); NN `MaxHeapSize` 2,147,483,648 B, `InitialHeapSize` 2,147,483,648 B (stage 2:
2,111,832,064 B, JVM-resolved on `pc99`), `+UseParallelGC`, `MaxDirectMemorySize` 0; NN in a transient scope with
`memory.max = max`, `memory.swap.max = 0`, `VmSwap` 0 kB throughout; `ulimit -n` 1024; NN started with
`-Dhadoop.security.logger=INFO,RFAS` (audit on) and logged `Login successful for user nn/pc26.cloudlab.umass.edu@EXAMPLE.COM using
keytab file all.keytab`; probe: `login victim@EXAMPLE.COM (auth:KERBEROS) security=true kerberos=true`. Fresh run folder and
fresh format for every run (`FRESH=1`, `RD=<run dir>`). No kernel or cgroup OOM kill in any run (`dmesg`).

## Per-run results

Times: node clock MST; NN log stamps are UTC (+7 h). k = arrays of length 134217728 in the heap dump + 1. Probe = OK / calls,
latency p50 / p99 in ms; baseline = 30 s before the attack. "Attacker sent at OOM" = the attacker's own count when the OOM line
was written (an upper bound on k: the Listener keeps accepting while the single Reader is stuck in full GCs, as in stage 2).

| Run | Window (MST) | Attacker | NN endpoint | k (dump) | OOM after attack start / exit after OOM line | Victim probe | Auth evidence (NN) | Rule |
|---|---|---|---|---|---|---|---|---|
| **KNONE-1** | 21:36:42–21:43:37 | auth 0 (`6872706309000008000000`), 32 sent, hold 300 s | **none**: NN alive at end, no `OutOfMemoryError` | — | — | baseline 29/29 (17 / 382); attack + hold **312/312 OK** (17 / 29) | 32/32 connections got `…AccessControlException…SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]` and EOF; 32/32 NN-log `readAndProcess from client 198.22.255.36:<attacker port> threw exception [… SIMPLE authentication is not enabled …]`, each **≤ 0.003 s** after the send; histogram after connection 32: live `byte[]` **1,769,200 B** (no 128 MiB buffer); old gen 40 MiB flat over the hold (0.0 MiB/min) | **PASS** (N1–N4) |
| **KT2G-1** | 21:43:37–21:45:07 | auth −33 (`687270630900df08000000`), 32 sent; **0 bytes** from the NN on any connection before the OOM; 0 closed before the OOM | **O1**: `Bug in read selector!` 04:44:51,952 UTC, `OutOfMemoryError: Java heap space` at `ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Listener.doRead` ← `Reader.doRunLoop`; `Exiting with status 1`; `SHUTDOWN_MSG` | **15** (14 arrays, 14/14 `HeapByteBuffer` ← `Server$Connection`; 97.9 % of 1831 MiB used) | 7.47 s (attacker had sent 30) / **1.098 s** | baseline 29/29 (15 / 327); before the OOM 3/4 OK (p50 117); the call in flight hung 8.8 s → `Connection reset`; **after 0/8** (`Connection refused`) | audit: `Auth successful` only for dn ×1, nn ×7 (admin steps), **victim@EXAMPLE.COM (auth:KERBEROS) ×1**; **0** success/failure lines on any of the 32 attacker ports; 0 in the attack window; 0 NN-log exceptions on attacker ports | **PASS** (P1–P3) |
| **KT2G-2** | 21:45:35–21:47:04 | same; 32 sent; 0 bytes from the NN before the OOM | **O1**, same stack; `Bug in read selector!` 04:46:49,106 UTC; exit 1; `SHUTDOWN_MSG` | **15** (14, 14/14, 97.9 %) | 6.97 s (sent 28) / 0.253 s | baseline 29/29 (14 / 371); before 3/4 (p50 193); in-flight call hung 8.5 s; **after 0/8** | same pattern: dn 1, nn 7, victim 1 (Kerberos); **0** on attacker ports | **PASS** |
| **KT2G-3** | 21:47:30–21:48:57 | same; 32 sent; 0 bytes from the NN before the OOM | **O1**, same stack; `Bug in read selector!` 04:48:44,515 UTC; exit 1; `SHUTDOWN_MSG` | **15** (14, 14/14, 97.8 %) | 7.11 s (sent 29) / 0.059 s | baseline 29/29 (16 / 336); before 3/4 (p50 16); in-flight call hung 6.5 s; **after 0/8** | same; **0** on attacker ports | **PASS** |

Heap dumps (kept on `pc26`): KT2G-1 1,963,800,948 B `d8832de8…`, KT2G-2 1,963,776,436 B `24e2a858…`, KT2G-3 1,964,782,676 B
`2c946904…` (sha256 prefixes in `dump-analysis.txt`). Heap after the last full GC before the OOM: 1831 MiB in all three
(stage 2 T-2G: 1831 MiB in all three) — the Kerberos NameNode's baseline did not move k.

**Victim probe effect.** A legitimate Kerberos user (`victim@EXAMPLE.COM`, keytab login, one authenticated connection) works
normally until the last ≈ 3–4 s before the OOM (full-GC phase: calls take 0.1–0.4 s, then the call in flight hangs until the
NameNode exits and fails with `Connection reset`), then **every call fails (`Connection refused`, 0/8 in each run)**: the whole
namespace is gone for every user, as in stage 2 (3/4 → 0/8). Under the NONE negative check the probe was unaffected (312/312).

## Predictions (DESIGN.md §4) vs readings

| Prediction | Reading | |
|---|---|---|
| OOM at `:2544` in the Reader, `Bug in read selector!`, exit 1, `SHUTDOWN_MSG` (O1) | 3/3 | hit |
| k = 15 (range 12–16) | 15, 15, 15 | hit |
| arrays ≥ 85 % of used heap, all held by `Server$Connection` | 97.8–97.9 %, 14/14 ×3 | hit |
| exit ≤ 1 s after the OOM line | 1.098 / 0.253 / 0.059 s | **miss in KT2G-1** (by 0.1 s; the heap dump took 1.5 s in the same window; not a rule criterion) |
| OOM 5–9 s after attack start; attacker sent 24–32 by then | 7.0–7.5 s; 28–30 | hit |
| no NN byte on any SASL attacker connection before the OOM | 0 ×3 | hit |
| no audit line on any attacker port | 0 ×3 (audit live: victim/dn/nn logins present) | hit |
| probe baseline ≥ 28/29, p50 ≤ 20 ms; after the OOM 0 OK | 29/29, p50 14–16; 0/8 ×3 | hit |
| K-NONE: 32/32 refused with the SIMPLE message and closed; 32 NN-log refusals < 0.1 s; no OOM; `byte[]` < 128 MiB; probe ≥ 99 % | 32/32; 32, ≤ 0.003 s; none; 1.77 MB; 100 % | hit |
| no kernel/cgroup OOM kill, `VmSwap` 0 | none; 0 | hit |

## Deviations and notes

1. **Pilots before the freeze** (DESIGN.md §8, not counted): at a 512 MiB NN heap both SASL pilots already reached the same
   endpoint (k = 4). They were run to test the scripts end-to-end and found two defects fixed before the freeze (audit logger off;
   K-NONE timing measured by the attacker's polling). Disclosed because they preceded the counted runs.
2. **Order:** K-NONE ran first (setup check), then K-T2G-1..3, as frozen. No rerun, no INVALID run, no STOP.
3. **Exit timing** in KT2G-1 (1.098 s from `Bug in read selector!` to `Exiting with status 1`) is outside stage 2's 3–308 ms;
   the process still exited by itself (O1). Not a criterion.
4. **Attacker-side reply delay** in KNONE-1 (`reply_delay_max_s` 3.003 in `auth.jsonl`) is the 3 s pause before the histogram,
   as in pilot 1; the rule uses the NN-side refusal time (≤ 0.003 s).
5. `summarize.py`'s `k_est_from_exit_heap` for KNONE-1 (3) is meaningless for a run without OOM (stage-2 field, informational).
6. Kit: used as documented (`start-kdc.sh` via `batch.sh`, `start-hdfs.sh` with `RD`, `FRESH=1`, `NN_HEAP`, `DN_HEAP`, `NN_OPTS`,
   `NOFILE`, `DAEMON_WRAP`; `stop-all.sh` at the end); no kit script modified. Gotcha for later kit users: any non-empty
   `NN_OPTS`/`DN_OPTS` replaces the shipped `-Dhadoop.security.logger=INFO,RFAS` / `ERROR,RFAS` default of `hdfs-config.sh`, so the
   `SecurityAuth-*.audit` stays empty unless the flag is added back.

## Cleanup (2026-12-08 21:50 MST)

`stop-all.sh`: `DataNode not running`, `NameNode not running` (each run's `run.sh` had already stopped its daemons by PID;
every `run.log` ends `done; leftover: 0`), `KDC pid 27353 stopped`, `nothing of the kit left … listening on 8020/9866/9867/9865/9871: 0`.
Independent check: `pgrep -u jason92 -a java` empty; 0 listeners on 8020/9866/9867/9865/9871 and the KDC port 34253; no
`stall.py`, `NnProbe`, `batch.sh`, `jstat` or `jhat` process of ours; kit `pids/` empty; driver PID file removed by `batch.sh`.
Processes started by this arm (all ended): drivers 27340 (pilot 1), 35298 (pilot 2), 43159 (counted batch); KDC 27353; per run
the NN/DN, sampler, `jstat`, probe and attacker PIDs are in each `run.log`. The coordinator's `/mydata/s4/NODE-LOCK` was left in
place. Left on `pc26`: `/mydata/jingsong-oom/kerberos/C1/` (harness copy, `pilot/`, `runs/` with three ≈ 1.96 GB heap dumps and two
≈ 0.45 GB pilot dumps, analysis JSONL, `batch.log`).
