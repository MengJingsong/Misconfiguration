# C1 Kerberos arm at the shipped heap — results (2026-12-12)

Design: [`DESIGN.md`](DESIGN.md) (frozen 2026-12-12 10:14 MST before the counted batch, which started 10:14:18; sha256 of §1–§7
`5c0ab315…11ecf3`; frozen files §8). Extends the 2 GiB Kerberos arm [`../C1/`](../C1/RESULTS.md). Kit: [`../README.md`](../README.md)
(unchanged). Node **`pc72`**; full run data `/mydata/jingsong-oom/kerberos-shipped/C1/runs/<run>/` (no heap dumps); excerpts in
[`logs/<run>/`](logs/), analysis outputs in [`logs/analysis/`](logs/analysis/) (`summary.jsonl`, `kcheck.jsonl`, `auth.jsonl`,
`verdict.jsonl`), driver log [`logs/batch.log`](logs/batch.log), pilots [`logs/pilot/`](logs/pilot/), kit smoke [`logs/setup/`](logs/setup/).
Times: node clock MST; Hadoop log stamps UTC (+7 h).

## Verdict (frozen rule, `verdict-shipped.py`)

| Arm | Runs | Result |
|---|---|---|
| **K-TDEF** (SASL auth byte `0xDF`, no credential, NN at the JVM-default heap, **30.0 GiB**) | KTDEF-1, -2, -3 | **PASS 3/3** (0 FAIL, 0 INVALID, no rerun) |
| **K-NONE** (auth byte NONE, negative check, same heap) | KNONE-D1 | **PASS 1/1** |
| **Label** | | **`CONFIRMED: unauthenticated client under Kerberos at the shipped heap`** |

Strict reading: on a Kerberos-secured NameNode (`hadoop.security.authentication=kerberos`, SIMPLE disabled, service-level authorization
on, `hadoop.rpc.protection=authentication`) started **without any heap setting** (no `-Xmx`, no `HADOOP_HEAPSIZE*`; JVM-resolved
`MaxHeapSize` 32,210,157,568 B = 30.0 GiB on a 125.8 GiB node, the same value as stage 2 T-def), a client **with no principal and no
ticket** that sends `hrpc` 09 00 **DF** + a 134,217,728-byte frame length per connection and stalls drives the IPC Reader to
`OutOfMemoryError: Java heap space` at `Server.java:2544`, and the NameNode exits (status 1), **3/3**, at **k ≈ 206, 206, 201**
connections (exit-heap estimate; stage 2 T-def under `simple` auth: 209, 206, 209). The same bytes with auth byte NONE are refused at
once without any buffer. **No owner call**: no frozen script was found defective, so strict and lenient counts are the same.

## Environment (recorded per run)

`pc72` (`pc72.cloudlab.umass.edu`, Ubuntu 22.04, kernel 5.15.0-203, 40 cores, 125.8 GiB, 8 GiB swap partition), OpenJDK `1.8.0_514`,
Hadoop 3.4.2 (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`, built on pc72 2026-11-24; case source files sha256-equal
to the repo pin). MiniKdc realm `EXAMPLE.COM`, **one KDC** for the pilots and all counted runs of both shipped arms (pid 2105450,
`localhost:38041`, started 10:03 MST by the pilot `batch.sh`). Per run (`getconf.txt`, `vmflags.txt`, `cmdline.txt`, `env.txt`):
`hadoop.security.authentication=kerberos`, `hadoop.security.authorization=true`, `hadoop.rpc.protection=authentication`,
`ipc.maximum.data.length=134217728`, `ipc.server.max.connections=0`, all other IPC capacity settings shipped; **NN command line without
`-Xmx`/`-Xms`**; NN `MaxHeapSize` **32,210,157,568 B**, `InitialHeapSize` 2,111,832,064 B, `NewSize` 10,736,369,664 B, `+UseParallelGC`,
`MaxDirectMemorySize` 0 (= stage 2 T-def); DN 1 GiB; both in a transient scope with `memory.max = max`, `memory.swap.max = 0`, `VmSwap`
0 kB throughout; `ulimit -n` 4096; NN audit on (`-Dhadoop.security.logger=INFO,RFAS`), NN log `Login successful for user
nn/pc72.cloudlab.umass.edu@EXAMPLE.COM using keytab file all.keytab`; probe `login victim@EXAMPLE.COM (auth:KERBEROS) security=true
kerberos=true`. Fresh run folder and format per run. No kernel or cgroup OOM kill (`dmesg`).

## Per-run results

k = connections whose 128 MiB buffer was live when the heap ran out, from the exit heap printout (`summarize.py`
`k_est_from_exit_heap` = (used − 45 MiB) / 134,217,744 + 1; the stage-2 T-def method). "Sent at OOM" = the attacker's count when the
OOM line was written (upper bound: the Listener keeps accepting while the single Reader is in full GCs). Probe = OK / calls.

| Run | Window (MST) | Attacker | NN endpoint | k (exit heap) | OOM after attack start / exit after OOM line | Holder (histogram 3 s after connection 150) | Victim probe | Auth evidence (NN) | Rule |
|---|---|---|---|---|---|---|---|---|---|
| **KNONE-D1** | 10:14:18–10:21:22 | auth 0 (`6872706309000008000000`), 32 sent, hold 300 s | **none**: NN alive, no `OutOfMemoryError` | — | — | histogram after connection 32: live `byte[]` **12,321,712 B** (no 128 MiB buffer); old gen 448 MiB flat (0.0 MiB/min) | baseline 29/29 (p50 11 ms); attack + hold **312/312 OK** | 32/32 replies `…SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]` + EOF; 32/32 NN-log refusals on the attacker ports, each **≤ 0.014 s** after the send | **PASS** (N1–N4) |
| **KTDEF-1** | 10:21:22–10:24:11 (attack 10:22:37) | auth −33 (`687270630900df08000000`), 307 sent; **0 bytes** from the NN on any connection; 0 closed before the OOM | **O1**: `Bug in read selector!` 17:23:54,815 UTC, `OutOfMemoryError: Java heap space` at `ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Listener.doRead` ← `Reader.doRunLoop`; `Exiting with status 1`; `SHUTDOWN_MSG` | **206** (exit heap 26,349 MiB; old gen 20,405 MiB) | 77.6 s (sent 286) / 3.7 s | `byte[]` 16,107,900,712 B = **120** × 134,217,744 + 1.8 MB, 97.2 % of the histogram; 154 `Server$Connection` | baseline 29/29; first error 30 s before the OOM; before the OOM 30/31; **after 0/9** | audit `Auth successful` only dn ×2, nn ×7, **victim (KERBEROS) ×2**; **0** lines on any of the 307 attacker ports; 0 NN-log exceptions on attacker ports | **PASS** (P1–P3) |
| **KTDEF-2** | 10:24:11–10:29:21 (attack 10:25:26) | same; **500 sent (cap)**, 0 NN bytes, 0 closed before the OOM | **O1**, same stack, 17:27:27,566 UTC; exit 1 after **71.4 s** (20 JVM pauses logged in the full-GC phase), `SHUTDOWN_MSG` | **206** (26,297 MiB; old 20,405 MiB) | 121.2 s (sent 392) / 71.4 s | **150** × 134,217,744 + 1.7 MB, 97.8 %; 152 `Server$Connection` (histogram took 19 s) | baseline 29/29; first error 50 s before; before 36/37; **after 0/9** | dn ×3, nn ×7, victim ×2; **0** on attacker ports | **PASS** |
| **KTDEF-3** | 10:29:21–10:32:21 (attack 10:30:35) | same; 360 sent, 0 NN bytes, 0 closed before the OOM | **O1**, same stack, 17:32:08,747 UTC; exit 1 after 0.009 s; `SHUTDOWN_MSG` | **201** (25,597 MiB; old 20,406 MiB) | 93.2 s (sent 353) / 0.009 s | **150** × 134,217,744 + 1.6 MB, 97.8 %; 152 `Server$Connection` | baseline 29/29; first error 41 s before; before 41/42; **after 0/9** | dn ×1, nn ×7, victim ×1; **0** on attacker ports | **PASS** |

Comparison with stage 2 T-def (`simple` auth, `pc99`, same JVM default heap): old gen at the end **20,405 MiB** in both (stage 2: "old gen
20,405 MiB = 99 % of its 20,479 MiB"); exit heap 25.6–26.3 GiB here vs 26.2–26.7 GiB; k 201–206 vs 206–209; attacker sent at the OOM 286–392
vs 277–317; exit 1 in every run. The 2 GiB Kerberos arm (k = 15, = stage 2) and this arm (k ≈ 204 mean, stage 2 ≈ 208) both show that the
Kerberos NameNode loses its heap to the same per-connection 128 MiB buffers, before any SASL step, at an unchanged multiplicity.

**Victim probe effect.** A legitimate Kerberos user works normally (p50 ≈ 10 ms) until 30–50 s before the OOM; then calls hang (p99
10–21 s) while the 30 GiB heap goes through full GCs, and after the OOM the NameNode is gone for every user (**0/9 OK in each run**, connection
refused / reset). Under K-NONE the probe was unaffected (312/312).

## Predictions (DESIGN.md §4) vs readings

| Prediction | Reading | |
|---|---|---|
| `MaxHeapSize` 32,210,157,568 B, no `-Xmx` | all 4 runs | hit |
| OOM at `:2544` in the Reader, `Bug in read selector!`, exit 1, `SHUTDOWN_MSG` (O1) | 3/3 | hit |
| k ≈ 207, scored 190–225 | 206, 206, 201 | hit |
| exit heap ≈ 26.2–26.7 GiB | 26,349 / 26,297 / 25,597 MiB (25.0–25.7 GiB) | near miss (KTDEF-3 0.6 GiB lower; old gen identical, eden smaller at exit) |
| OOM 60–150 s after attack start; sent ≈ 250–330 by then | 77.6 / 121.2 / 93.2 s; sent 286 / **392** / 353 | time hit; count **miss** in KTDEF-2 and -3 (Listener kept accepting during long full GCs; KTDEF-2 reached the cap of 500 before the exit) |
| histogram at 150: m 120–150, ≥ 97 % of total, `Server$Connection` ≥ m | 120 / 150 / 150; 97.2–97.8 %; 154 / 152 / 152 | hit |
| no NN byte on any attacker connection before the OOM; no audit line on attacker ports; no NN-log exception on attacker ports | 0 / 0 / 0 ×3 (audit live) | hit |
| probe baseline ≥ 28/29; hangs ≈ 15–25 s before the OOM; 0 OK after | 29/29; first error **30–50 s** before; 0/9 ×3 | degradation earlier than predicted (miss on the window), rest hit |
| exit ≤ 1 s (scored) | 3.7 / 71.4 / 0.009 s | miss in KTDEF-1 and -2 (process still exited by itself: O1) |
| no kernel/cgroup OOM kill, `VmSwap` 0 | none; 0 | hit |
| K-NONE: 32/32 refused and closed; NN-log ≤ 1.0 s; no OOM; `byte[]` < 128 MiB; probe ≥ 99 % | 32/32; ≤ 0.014 s; none; 12.3 MB; 100 % | hit |

## Deviations and notes

1. **Node pc72, not pc26** (the 2 GiB arm's node): chosen so the JVM default heap resolves to 30.0 GiB like stage 2 T-def (pc26 has
   251 GiB → ≈ 62.7 GiB). The kit was set up on pc72 under `KR=/mydata/jingsong-oom/kerberos-shipped` with the kit's own scripts (smoke a–e
   PASS, `logs/setup/`); the kit README still says "node pc26 only" (owner rule of 2026-12-08), superseded for this arm by the owner's
   2026-12-12 instruction. Not modified.
2. **Heap unset via `start-hdfs-shipped.sh`** (a copy of the kit's `start-hdfs.sh` that omits `HADOOP_HEAPSIZE_MAX` for `def`; the kit maps an
   empty value to `2g`). Verified: command line without `-Xmx`, `MaxHeapSize=32210157568` in every run.
3. **No heap dump; P3 from a histogram** taken 3 s after connection 150 (the attacker pauses for it, 3 s + 0.8–19 s). The histogram's full GC
   and the pause are an instrument effect; k (201–206) stayed within 2–8 of stage 2 T-def, which had no histogram (stage 2 D-def with one
   histogram: k ≈ 204).
4. **Pilots before the freeze** (DESIGN §8, not counted): a 2 GiB known-answer pilot (k = 15, PASS with `--p3-min=5`) and K-NONE at the
   default heap (PASS). No shipped-heap SASL pilot was run.
5. `summarize.py`'s `k_est_from_exit_heap` for KNONE-D1 (7) is meaningless for a run without OOM (stage-2 field).
6. KNONE-D1's attacker-side `reply_delay_max_s` 3.003 is the 3 s pause before the histogram (as in the 2 GiB arm); the rule uses the NN-side time.

## Cleanup

Each `run.sh` stopped its daemons by PID (every `run.log` ends `done; leftover: 0`). The KDC was kept for the B32-shipped batch that
followed on the same node; final cleanup (KDC stop, process and port check, lock removal) is recorded in [`../B32-shipped/RESULTS.md`](../B32-shipped/RESULTS.md)
§Cleanup. Left on `pc72`: `/mydata/jingsong-oom/kerberos-shipped/C1/` (harness copy, `pilot/`, `runs/`, `tests-work/`, analysis JSONL, `batch.log`).
