# C6 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | C6 (every written memtable holds a whole 1 MiB on-heap slab region while the pool is charged ≈ 1.5 KiB; table count unguarded), [case file](../../cases/memtable_heap_space-slab-region--written-table-multiplicity/memtable_heap_space-slab-region--written-table-multiplicity.md) |
| Node | `pc34` (x86_64, 40 CPUs, 251 GiB, OpenJDK 11.0.33.1 full JDK), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 C6 …` (checked, untouched) |
| Date | 2026-12-17/18, 19:39–00:50 MST (template build 19:50–22:50; lifetimes 22:50–00:39 MST) |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB**, G1 — `jcmd VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `+UseG1GC` in every lifetime ([`run/excerpts/DT-1/vmflags.txt`](run/excerpts/DT-1/vmflags.txt), same file per run); command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`run/excerpts/DT-1/jvm-cmdline.txt`](run/excerpts/DT-1/jvm-cmdline.txt)); no budget variable in the launch environment ([`run/excerpts/DT-1/launch-env-budget-vars.txt`](run/excerpts/DT-1/launch-env-budget-vars.txt), empty) |
| D-T | **0/3 heap OOM; 3/3 GC service loss** — heap pinned at 30.46–30.53 GiB after every Full GC (0.96 H), stop-the-world 0.97–0.98 of every 60 s window, write timeouts end the load after 21,055–21,141 of 27,000 tables; node alive and still thrashing at the end of the 1,200 s wait, then killed |
| D-C | 0/1: survives, 27,000/27,000 rows into one table in 270 s, U_end = L0 + 65 MiB, end dump 134 regions |
| Category | **no – service loss only** ([`run/verdict.json`](run/verdict.json), `verdict.py` as frozen) |
| Frozen design sha256 | `65b86b633135688b0aadaafd1aec1d52e04ebbce3f1a657b406125f60e6b5662` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt); frozen 22:50 MST, before DT-1) |

Order run: DT-1, **DC-1 (after DT-1)**, DT-2, DT-3, one at a time by `seq.sh` ([`run/seq.log`](run/seq.log)), each from a clean
start (fresh `run/`, fresh JVM, template `T27001` restored). Arm T = the stage-2 verified test arm (`client.py spread 1 M−1 100 8`:
one 1 KiB row into each of `ks.t1 … ks.t27000` at 100 rows/s); arm C = its matched control (`client.py fill t0 1 M−1 100 8`:
the same 27,000 rows into `ks.t0`). The only change is the budget (DESIGN §3); the load scaled by the frozen gate rule to
M = 27,001 tables (DESIGN §4, [`run/rule-M.txt`](run/rule-M.txt)).

## 1. Per-run table

| Run (start MST) | Endpoint | up (s) | L0 (MiB) | rows acked / 27,000 (timeouts) | client stop | heap after Full GC in the wait, first → last (MiB) | Full GCs in the wait (median ms) | STW share, 60 s windows in the wait (max lifetime) | K max (C = 7,936 MiB) | `[B` s0 → stall (MiB per acked table) | RssAnon max (MiB) | `oom_kill` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DT-1 (22:50) | **GC service loss**, no OOM | 164 | 9,264.6 | 21,089 (55) | stall60 at 392.9 s | 30,458 → 30,463 | 994 (1,133) | 0.970–0.979 (0.983) | 952.8 MB = 0.11 C | +21,150 (1.003) | 33,868 | 0 |
| DC-1 (23:20) | **none** (all written) | 174 | 9,242.6 | 27,000 (0) | end at 270.3 s | — (max after GC 9,899) | — (7 in lifetime) | — (0.096) | 948.2 MB = 0.11 C; growth 62.0 MiB | U_end − L0 = 65.3 MiB | 33,831 | 0 |
| DT-2 (23:34) | **GC service loss**, no OOM | 164 | 9,234.9 | 21,055 (95) | stall60 at 480.1 s | 30,464 → 30,470 | 1,001 (1,119) | 0.970–0.979 (0.983) | 951.6 MB = 0.11 C | +21,160 (1.005) | 33,820 | 0 |
| DT-3 (00:06) | **GC service loss**, no OOM | 164 | 9,267.7 | 21,141 (62; 65 errors) | stall60 at 511.2 s | 30,517 → 30,526 | 1,017 (1,111) | 0.968–0.982 (0.982) | 949.7 MB = 0.11 C | +21,211 (1.003) | 33,896 | 0 |

Sources: `analyze.py` output per run ([`run/analyze.jsonl`](run/analyze.jsonl)), `verdict.py` ([`run/verdict.json`](run/verdict.json)),
`run/excerpts/<run>/summary.json`, and `run/excerpts/<run>/describe.json` (`harness/describe.py`, sha256 `6ce996d3…789ca0f`: the wait-window columns and the
`[B` growth; **descriptive, written after DT-1, not a verdict input**, §4). K = JMX `AllMemtablesOnHeapDataSize`
(`sampler.csv`); `[B` from the two `GC.class_histogram`s at `s0` and at the stall (`hist-s0-2-head45.txt`,
`hist-stall-head45.txt`).

- **What happened in each D-T run (V5, service loss: the GC log over the window).** Writes went at 100 rows/s (1,002 acked in
  the first 10 s); the first `Pause Full (G1 Evacuation Pause)` came 171.5 / 157.8 / 166.7 s after the first ack with 16,958 / 15,601 / 16,474
  tables acknowledged (`31375M->26268M`, DT-1); writes went on, slowing, until the heap after a Full GC reached ≈ 30.46–30.53 GiB;
  then `MUTATION_REQ messages were dropped … Mean internal dropped latency 5–6 s` (`system.log`, DT-1 05:58 UTC), 55 / 95 / 62
  `WriteTimeout`s, and the client's stall rule (60 s without a successful write) stopped the load
  ([`run/excerpts/DT-1/client.csv`](run/excerpts/DT-1/client.csv)). In the 1,200 s wait the GC log repeats one cycle:
  `Pause Full (G1 Evacuation Pause) 30475M->30459M(31744M) ≈ 1.2 s` → 40 ms later `To-space exhausted` + `Pause Young …
  30475M->30475M` → the next Full GC ([`run/excerpts/DT-1/gcpause.log`](run/excerpts/DT-1/gcpause.log) lines 1500–1512). Each
  Full GC frees 16–48 MiB, so no allocation ever fails after a Full GC and HotSpot never throws: `stdout.txt` holds no
  `OutOfMemoryError: ` line, no dump was written ([`run/excerpts/DT-1/stdout-oom.txt`](run/excerpts/DT-1/stdout-oom.txt) matches only the
  `JVM Arguments` INFO line that names `kill -9`), `memory.events` `oom_kill 0`, 0 `ERROR` lines in the whole `system.log` of
  every run (`run/excerpts/<run>/system-log-error-warn-head200.txt`; `GCInspector` WARNs `G1 Old Generation GC in 100–361 s`
  per interval). The JVM still answered: the stall histogram (`jcmd GC.class_histogram`, 120 s timeout) completed in every
  D-T run, then `kill -9` ([`run/excerpts/DT-1/summary.json`](run/excerpts/DT-1/summary.json) `stall_hist`, `stall_end`).
- **Holder (V3).** The heap after Full GC grows with the written tables: `[B` (byte arrays, which hold the 1 MiB regions) grew
  21,150 / 21,160 / 21,211 MiB from `s0` to the stall = **1.003–1.005 MiB per acknowledged table** (stage-2 D8: 1.000), i.e.
  U ≈ 20.7 GiB ≈ 2.67 C uncounted, while the pool counter K stayed at 0.95 GB = 0.11–0.12 C (the system tables' size estimates
  + ≈ 1.5 KiB per row; below the C/3 cleaner), `BlockedOnAllocation` Δ 0 and no `Enqueuing flush of ks.` line: the bypass
  holds at the shipped heap. The rest of the live set is the per-table schema/metrics heap (L0 ≈ 9.24–9.26 GiB at 27,001 tables:
  `[J` 3.8 GB, `ObjectName$Property` 0.55 GB, … in [`run/excerpts/DT-1/hist-stall-head45.txt`](run/excerpts/DT-1/hist-stall-head45.txt)).
  The histogram counts all `byte[]`, not `byte[1048576]` alone: no OOM dump exists at this budget, so the region count by
  `hprof_scan.py` is available only for the control's end dump (134) and `IC-1` (409 = 300 written + 109 system).
- **Against the frozen predictions (DESIGN §5).** P1 (heap OOM 3/3) **not met**: the competing risk named in §5 happened.
  The fill itself was as predicted: (L0 + N) / H at the stall = (9,264.6 + 21,089) / 31,744 = **0.956**, (9,234.9 + 21,055) /
  31,744 = **0.954**, (9,267.7 + 21,141) / 31,744 = **0.958** (stage-2 OOM points 0.959–0.961 at 2 GiB, 0.96 at 4 GiB); N = 21,055–21,141 vs the predicted 21,200
  (within 0.7 %); K ≤ 0.25 C ✓, `BlockedOnAllocation` Δ 0 ✓, no `ks` flush ✓. P3's dump counts do not exist (no OOM dump).
- **Control (V2).** DC-1 wrote all 27,000 rows into one table; U_end = 9,308.0 MiB = L0 + 65.3 MiB (≤ L0 + 0.05 H ✓), K growth
  62.0 MiB, end dump (12.47 GB, scanned in 195 s on the node, deleted) **134** `byte[1048576]` (≤ 200 ✓), 7 Full GCs, STW max
  0.096 ([`run/excerpts/DC-1/scan-end.json`](run/excerpts/DC-1/scan-end.json), [`run/excerpts/DC-1/summary.json`](run/excerpts/DC-1/summary.json)).
  Same schema, bytes, requests, client path and heap; only the number of memtables written differs, and the heap stays at L0.

## 2. V-items at this budget

| | Requirement | Evidence | Met |
|---|---|---|---|
| V1 Repetition | ≥ 3 runs from clean starts | DT-1–3: the same endpoint (GC service loss) 3/3, each a fresh JVM, `run/` and restored template ([`run/seq.log`](run/seq.log)); the claimed stage-2 endpoint (heap OOM) 0/3 | yes for service loss; **no for heap OOM** |
| V2 Matched control (single, per brief) | nearest surviving control, same budget/build | DC-1 (same 27,000 rows into one table, same template, budget, client): survives, U_end = L0 + 65 MiB, 134 regions, STW max 0.096 | yes (1 run) |
| V3 Measurement | U independent of K | U: `[B` growth in two class histograms (1.003–1.005 MiB per written table) and the old gen after collection / heap after each Full GC (JMX `CollectionUsage`, `gcpause.log`); K: JMX `AllMemtablesOnHeapDataSize` and `BlockedOnAllocation`. Region count per dump only for the control (no OOM dump) | yes (U by histogram, not by region count, stated) |
| V5 Initiating failure | service loss: the GC log over the window | `gcpause.log` keeps every pause of each lifetime (2,338 / 2,508 / 2,598 pauses; the shipped rotated `gc.log` keeps only minutes); 60 s windows 0.968–0.983; stall histogram at the stall | yes |
| V6 Default constraints | every constraint at its shipped default | read back per lifetime and checked by `run.py`: `heap_buffers`, `memtable_heap_space` = `memtable_offheap_space` = `7936MiB` (heap/4), cleanup 0.33333334, 2 flush writers, `commitlog_total_space 8192MiB`, `num_tokens 16`, `tables_warn/fail_threshold -1`, `concurrent_writes 32`, caches at their defaults ([`run/excerpts/DT-1/summary.json`](run/excerpts/DT-1/summary.json) `settings`); yaml diff only addresses and run directories ([`run/excerpts/DT-1/yaml.diff`](run/excerpts/DT-1/yaml.diff)) | yes |
| V7 Acceptable budget | the shipped default budget | 31,744 MiB heap / 15,872 MiB direct read from the running JVM, no override; the 48 GiB `systemd-run` scope is a safety guard that did not bind (`oom_kill` 0, RssAnon ≤ 33.9 GiB) | yes |

At this budget the case meets V1–V7 for **GC service loss**, not for the heap OOM verified at 2,048 / 4,096 MiB.

## 3. What differs from stage 2's reading at the lower budget (2,048 MiB, M = 2,500; 4,096 MiB, M = 4,500)

- **Same holder, same fill point, a different end.** The heap fills to the same share as in stage 2 (0.954–0.958 H here at the
  stall; 0.959–0.961 H at the OOM at 2 GiB, 0.96 at 4 GiB) at the same 1.00 MiB per written table, ≈ 9× the tables
  (21,055–21,141 vs 1,040–1,044 and 2,333). At 2 GiB the back-to-back Full GCs freed nothing (`1972M->1972M(2048M)`, 290–380 ms,
  53–104 of them) and a region allocation failed after ≈ 28–44 s of thrash (80 s uptime → OOM at 107.5–123.7 s) → `Java heap space` (case file, stage-2 T-arm detail).
  Here each Full GC lasts ≈ 1.1–1.2 s (30 GiB live set, ≈ 9 GiB of it small schema/metrics objects) and frees 16–48 MiB; with
  STW ≈ 0.97 the coordinator drops the queued mutations (5–6 s old) and times out the writes, so no new region is
  allocated, the live set stops growing ≈ 1.3 GiB short of the heap, and the allocation that would throw never comes.
- **STW share:** 0.54–0.59 (2 GiB) and 0.58 (4 GiB) before the OOM in stage 2, below the 90 % criterion; 0.97–0.98 here for
  the whole 1,200 s wait.
- **Time to fill:** ≈ 10 s of writes at 2 GiB, ≈ 160–170 s to the first evacuation Full GC here (100 rows/s fixed).
- **Start and schema cost:** start 164–174 s at 27,001 tables (27 s at 2,500 in stage 2); each `CREATE TABLE` costs O(schema)
  (digest over all of `system_schema`), so the 27,001-table template took ≈ 2.5 h on tmpfs and was infeasible on the rotational
  `/mydata` (≈ 1.5 s per table; DESIGN §3).
- **Limit of the reading:** the wait after the stall was 1,200 s (frozen, DESIGN §4), not 300 s × M/2,500 = 3,240 s. At its end
  each D-T node was in the same cycle with a flat heap after Full GC (30,458 → 30,463 MiB in DT-1), so this run says "no OOM
  within 1,200 s of thrash"; an OOM later than that is not measured.

## 4. Owner calls, deviations, findings, lessons

**Owner calls: none.** No band, script or verdict mapping was changed after a reading; the frozen `analyze.py` / `verdict.py`
outputs are the ones filed.

Deviations and disclosures (none changes a reading):
- `harness/describe.py` was written after DT-1 to describe the stall wait (first evacuation Full GC, STW per window, heap after
  Full GC, `[B` growth). It reads the same raw files, is not a verdict input, and its numbers appear only in the §1 columns
  marked as such.
- `IC-1` (pre-freeze instcheck) ran with the `run.py` before the per-lifetime gate check was added; the gate failure (by
  0.6 MiB) was found by hand and the template extended to 27,001 by the frozen rule (DESIGN §4).
- The template build ran on tmpfs and contains 400 tables (`ks.t18000 … t18399`) created by a parallel-DDL test client (same DDL;
  DESIGN §3).
- The frozen ERROR reference ("start of the first Full GC, else the dump's birth") falls on the Full GC that the `s0`
  class histogram itself induces, so the window it guards is short. Harmless here: 0 `ERROR` lines in the whole `system.log` of
  every lifetime. Not changed (that would be an owner call); a future design should take the first Full GC after the workload
  starts.

Lessons:
1. A heap-OOM verified at 2–4 GiB need not stay a heap OOM at the shipped 31 GiB heap even when the holder scales exactly:
   G1 keeps freeing a few MiB per Full GC at a 30 GiB live set, the server sheds the load, and the endpoint becomes GC service
   loss. The case's gap (U ≈ 2.7 C uncounted with K ≈ 0.11 C) holds unchanged.
2. The client's stop rule (60 s without a successful write) and the server's mutation-drop timeout decide the endpoint at a large
   heap; a load that keeps retrying might still reach an OOM, but that would be a different trigger from the verified arm.
3. Schema-heavy cases need the schema cost in the time budget: DDL is serialized and O(schema) per change, so 27,000 tables took
   ≈ 2.5 h even on tmpfs and more than 11 h (≥ 1.5 s per table) would have been needed on the rotational disk.
4. The `tail -F` follower of the shipped `gc.log` (A17 B25 lesson) was essential: the shipped 10 × 10 MB rotation kept only the
   last minutes of a lifetime, the follower kept all 2,300–2,500 pauses.

## 5. Files and node state

- Design: [`DESIGN.md`](DESIGN.md), [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md) (read-only), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt).
- Harness (every script used): [`harness/`](harness/) (`run.py`, `client.py`, `analyze.py`, `verdict.py`, `ka_test.py`,
  `hprof_scan.py`, `describe.py`, `seq.sh`, `stopbuild.sh`, `excerpt.sh`, `instrument-check.sh`, `Jmx.java`,
  `HoldRegions.java`, measure-lib `jvm.py`/`JmxAttach.java`/`systems.json`, `stage2-orig/`); sha256 at freeze in
  [`run/harness-sha256.txt`](run/harness-sha256.txt).
- Readings: [`run/analyze.jsonl`](run/analyze.jsonl), [`run/verdict.json`](run/verdict.json), [`run/seq.log`](run/seq.log),
  per-run excerpts `run/excerpts/<run>/` (DT-1, DC-1, DT-2, DT-3; builds `B-T27000*`, `IC0-1`, `IC-1`), KA outputs
  [`run/ka-test-local.txt`](run/ka-test-local.txt), [`run/excerpts/ka-test-node.txt`](run/excerpts/ka-test-node.txt).
- Full logs stay on the node: `pc34:/mydata/jingsong-oom/a11-C6/logs/<run>/` (`system.log`, `debug.log`, `gc.log*`,
  `gcpause.log`, `stdout.txt`, histograms, `sampler.csv`, `acks.csv`); the distribution copy, templates, data, commit logs and
  dumps deleted; logs over 512 KB compressed (`.gz`/`.xz`). Folder size at the end: **50 MB**. Nothing running: no Cassandra JVM,
  client, sampler or follower of mine, nothing listening on 9042/7000/7196/7197, no `c6a11` scope, nothing in `/dev/shm`
  ([`run/leftovers-final.txt`](run/leftovers-final.txt): only the other session's `tail -F …/old-branches/…` pids 305765–305767,
  excluded by the brief). The lock `/mydata/s4/NODE-LOCK/owner` is untouched.
