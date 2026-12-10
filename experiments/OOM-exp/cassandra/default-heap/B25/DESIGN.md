# B25 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 ≈ 01:30–02:00 EST by a fresh worker that did not design or run B25's stage 2. Node `pc91` only (lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 B25 Wed Dec  9 11:30:51 PM MST 2026`, held by the coordinator, untouched); run
data `pc91:/mydata/jingsong-oom/a17-B25/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/B25/`.*

Case: [B25 case file](../../cases/profileload-capacity--read-sampler-pins-slab-regions/profileload-capacity--read-sampler-pins-slab-regions.md)
(stage 2: true positive, `verified-OOM · deployment`, bypass — accounting omission; T 3/3 at 2,048 MiB, ladder 4,096 / 8,192
MiB 1/1, 15,872 MiB 3/3, C at 15,872 MiB survives 124 sessions); stage 3-b:
[`../../stage3b-client-trigger/B25.md`](../../stage3b-client-trigger/B25.md). Why this arm: [`../README.md`](../README.md).
Shape followed: [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md) and the A17 sibling
[`../U15/DESIGN.md`](../U15/DESIGN.md).

## 1. Question

Does B25's verified OOM — an operator runs `nodetool profileload b25 t<k>` with every default option (10 s, `-s 256`, `-k 10`,
all eight samplers) on one table after another while a client writes ≈ 1.06 MiB partitions into the profiled table and reads
each one back; the read samplers keep each memtable key's slab slice, so every retained sample pins a whole 1 MiB slab region
after flush, uncounted by the memtable pool, and the regions stack table after table until `java.lang.OutOfMemoryError: Java
heap space` — hold at Cassandra 5.0.9's **real shipped default budget** on a 125 GiB node, i.e. heap **31,744 MiB** and direct
**15,872 MiB** as `conf/cassandra-env.sh` resolves them under the shipped G1?

**Where the README's "reading so far" comes from (traced before re-running).** README row 6 reads "OOM up to 15,872 MiB". In
the case file that is §3.4's budget search: lifetimes `L16`, `L16b`, `L16c` — arm **T** on build **U** (the verified test arm:
same build, client, rate, session schedule, nodetool command) with only `MAX_HEAP_SIZE=15872M` and `K_max` 124 — heap OOM in
session k = 54 / 53 / 53 at 920 / 878 / 894 s, 3/3; and `LC16`, arm **C** at 15,872 MiB, survives 124 sessions + tail. Not a
diagnostic arm (arm D and build P are not used here). Stage 2 never ran heap 31,744 MiB; its direct limit was 15,872 MiB in
every lifetime (`summary.json` `start.MaxDirectMemorySize`, [`L16`](../../cases/profileload-capacity--read-sampler-pins-slab-regions/logs/L16/summary.json)).

## 2. What is identical to the stage-2 verified test arm (arm T) and its control (arm C)

- **Build U:** Cassandra 5.0.9 unpatched: `bin conf lib build pylib tools` of `pc91:/mydata/s4/cassandra-base` copied to
  `/mydata/jingsong-oom/a17-B25/cassandra`; jar `apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `570b5249…0176e` (= stage 2);
  `javap` of `Sampler.addSample` shows no `minimalBufferFor` (checked by `run.py` at every lifetime start, as stage 2). Base
  never touched. Build P (the stage-2 intervention) is not used.
- **Harness:** stage-2 `RawGen.java`, `Jmx.java`, `client.py`, `hprof_reach.py`, `hprof_scan.py`, `ReachCheck.java`,
  `logback-client.xml`, `table.py` **byte-identical** (originals in `harness/stage2-orig/`); `run.py`, `analyze.py`,
  `reach-check.sh` are the stage-2 scripts with the changes in §3 marked `A17`; `verdict.py`, `ka_test.py` are new; measure-lib
  `jvm.py`, `JmxAttach.java`, `systems.json` copied unchanged.
- **Topology and config:** one node on loopback, RF 1, default ports (7000 / 9042 / JMX 7199, all free on pc91); yaml diff =
  `cluster_name`, `listen_address`, `rpc_address`, seeds and the five run directories under
  `/mydata/jingsong-oom/a17-B25/run/` (local rotational disk, as stage 2's `/mydata/s4/b25/run`). **Every capacity setting at its
  shipped default (V6)**, read back per lifetime from `system_views.settings` and checked by `run.py` (stage-2 list):
  `heap_buffers`, default `skiplist` memtable, `memtable_heap_space`/`offheap` = heap/4, cleanup 0.33333334, 2 flush writers,
  segment 32 MiB, `max_mutation_size 16384KiB`, `commitlog_total_space 8192MiB`, `concurrent_reads/writes 32`,
  `native_transport_max_request_data_in_flight`/`_per_ip` heap/10, heap/40, frame 16 MiB, key cache 100 MiB, row cache 0,
  table guardrails −1, `read_thresholds_enabled false`. JVM options as shipped (G1, `G1HeapRegionSize=16m`, IHOP 70,
  `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p`, `AlwaysPreTouch`), GC log as shipped (10 × 10 MB rotation).
- **Trigger and client (arm T):** `RawGen` one writer thread, source 127.0.0.11, 28 partitions/s, each `k<k>-<seq>` with
  9 × 122,880 random bytes (1,105,920 B, so every key sits in its own 1 MiB slab region), insert then read back (CL ONE);
  control file names the hot table. **Session schedule:** for k = 0 … K_max − 1: hot table `t<k>`; at +1 s `bin/nodetool
  profileload b25 t<k>` (all defaults); next phase at max(s_k + 16 s, return + 2 s); nodetool killed after 90 s; after the last
  session a 60 s tail on `ttail` with no profileload. **Matched control (arm C):** identical with `nodetool profileload -a
  WRITES,WRITE_SIZE,LOCAL_READ_TIME,CAS_CONTENTIONS b25 t<k>` (write-side samplers only; capacity stays 256).
- **Instruments:** 500 ms JMX sampler (`sampler.csv`: heap, old gen after collection, GC counts, K_pool =
  `AllMemtablesOnHeapDataSize`, ReadStage/MutationStage completed, dropped `_SAMPLE`), RssAnon + scope `memory.events` 1 s,
  `gc.log`, `system.log`, `stdout.txt`, `RawGen` CSV (per-read log → n_k), nodetool output per session. **Dumps:** HotSpot's
  OOM dump (shipped flag) → `hprof_scan.py` (pool `SubPool.allocated`, allocators) + `hprof_reach.py` (R_s = 1 MiB regions
  reachable only through `MaxSampler.queue` / `FrequencySampler.summary` / `Sampler$$Lambda`), then deleted. Surviving
  lifetime: stop the client, 10 s, two `GC.class_histogram` and one live `GC.heap_dump` (R_s of the survivor; this is how stage 2
  read C), analysed and deleted. No histogram or dump during a lifetime before its endpoint.
- **Endpoint definitions and outcome rows:** stage-2 §2.7, unchanged (§6).

## 3. The one change: the budget

`run.py life <label> U <arm> auto <K_max>` writes a per-lifetime `run/launch.sh` that **unsets `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`,
`MAX_DIRECT_MEMORY_SIZE`, `JVM_OPTS`, `JVM_EXTRA_OPTS`** and sets no `-Xmx`/`-XX:MaxDirectMemorySize`, so `cassandra-env.sh:51-67`
resolves: G1 → `heap_limit` 31,744; ½ × RAM > 31,744 → **heap 31,744 MiB, direct 15,872 MiB**. `run.py` refuses the lifetime
unless the command line carries `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M`, `jcmd VM.flags` reads
`MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272` with `+UseG1GC`, and the launch environment holds no budget
variable (`vmflags.txt`, `launch-env-budget-vars.txt`, `summary.json` `vmflags`). **Confirmed before the freeze** in instcheck
`IC-1` (§8): exactly these values; `ParallelGCThreads = ConcGCThreads = 32` (pc91's CPU count).

Heap-derived shipped defaults follow the budget by themselves (not changes; read back): `memtable_heap_space` = heap/4 =
**7,936 MiB**; cleanup trigger ⅓ of it; `native_transport_max_request_data_in_flight` 3,328,599,654 B, per IP heap/40
(not binding: one outstanding request).

**Environment-only differences from stage 2 (none is a capacity setting):** node pc91 (x86_64, 32 CPUs, 125 GiB, kernel
5.15.0-203, OpenJDK 11.0.33 full JDK: `jcmd` is JDK 11, `jvm.py` works — the B19 quirk does not apply) instead of pc99 (32 CPUs);
run root `/mydata/jingsong-oom/a17-B25`; node and client scopes are **system** scopes (`sudo -n systemd-run --scope --uid --gid`,
node `MemorySwapMax=0` and no `MemoryMax` as stage 2; client `MemoryMax=4G`) because pc91 has no user linger (B13/U15
lesson), and the node's environment is carried by `launch.sh` because sudo drops it; one `jvm.py snapshot` right after start
(forces full GCs on the idle node, before schema and load); OOM dump wait 1,200 s (600 at 15,872 MiB; a 31 GiB dump on a
rotational disk); `analyze.py` adds the budget, the GC STW share over 60 s windows, `system.log` ERROR lines, and reads the logs
folder from `$B25_LOGS` (for the known-answer test).

## 4. Scaling of load and caps (written before the first run)

Stage 2 kept the load fixed (28 partitions/s × 1.06 MiB, one writer, 9 cells, default nodetool options, 16 s phases) at every
budget and scaled one thing with the heap: the **session cap K_max** (number of tables profiled), 16 / 32 / 64 / 124 at 2,048 /
4,096 / 8,192 / 15,872 MiB, i.e. **K_max = heap MiB / 128** (§2.7 ladder; the mechanism's OOM session is proportional to the heap
at fixed per-table pinning). The same rule here:

| Quantity | Stage 2 at 15,872 MiB | Rule | This arm (31,744 MiB) |
|---|---|---|---|
| K_max (session cap, D-T and D-C) | 124 (+ 125 tables incl. `ttail`) | heap MiB / 128 | **248** (249 tables) |
| Time cap per lifetime (consequence) | ≤ 124 × ≈ 16.5 s + 60 s tail ≈ 2,100 s (LC16: 2,072 s) | K_max × phase + tail | ≈ 248 × 16.5 + 60 ≈ **4,150 s** |
| OOM dump wait | 600 s | — (instrument) | 1,200 s |
| Rate, partition size, cells, writer threads, nodetool options, phase 16 s, tail 60 s, nodetool kill 90 s | as §2 | not heap-derived | unchanged |

A lifetime that completes all 248 sessions and the tail without the endpoint is a result ("no OOM within 248 sessions"): its
old-gen floor, end-dump R_s, K_pool, GC share are recorded and the node is stopped. No retries to chase an OOM.

**Disk check:** at 29.5 MiB/s a 4,150 s lifetime writes ≈ 120 GiB of sstables (+ compaction); `/mydata` has 663 GB free.
`run.py` refuses to start below 40 GiB `MemAvailable`.

## 5. Arms, order, predictions (before any reading)

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after DT-1), one at a time by `seq.sh`, each from a clean start (`run/` recreated, fresh
JVM, fresh schema). Commands: `run.py life DT-n U T auto 248`, `run.py life DC-1 U C auto 248`. No start after 06:30 EST (≈ 5 h
after this design's start); everything stopped and written by ≈ 07:30 EST.

**Arithmetic** (stage-2 readings scaled; one table pins P ≈ 245–250 regions: least-squares floor slope 245–250 MiB/session at
2 GiB, 13,403–13,461 R_s / 54–55 sessions at 15,872 MiB). At 15,872 MiB the OOM came when R_s ≈ 0.845 × heap (13.1 GiB of 15.5;
pool 1.25–1.30 GiB and ≈ 0.2 GiB baseline the rest). At 31,744 MiB the baseline is about the same and the pool about doubles,
so R_s at the OOM ≈ 0.84–0.86 × 31,744 ≈ 26,700–27,300 regions → **k\* ≈ 107–111**; the stage-2 ladder in sessions per GiB
(3.4–3.6 for 4, 8, 15.5 GiB) gives 105–113. **Band for k\*: 95–125** (central 108). Phase length 16.4–17.0 s average in stage 2
(incl. the GC-bound last sessions), so the OOM time is **≈ 1,600–2,200 s** after workload start (central ≈ 1,830 s). Full GCs of a
≈ 30 GiB live set on 32 GC threads last seconds to tens of seconds, so the last 2–6 sessions before the OOM are GC-bound (low
n_k, maybe nodetool timeouts) — the reason for the 120 s exemption in §7.

| Arm | Runs | Prediction (reason) |
|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 | **Java heap OOM 3/3** (`java.lang.OutOfMemoryError: Java heap space` → `Dumping heap` → `Heap dump file created` → `kill -9` in `stdout.txt`), in session **k\* ∈ [95, 125]**, at ≈ 1,600–2,200 s; `oom_kill` 0; n_k median 285–310; OOM dump: **R_s ≥ 0.75 × heap regions (≥ 23,800)** and **R_s ≥ 0.85 × live regions**, uncounted regions (live − non-discarded allocators' `regionCount`) = R_s ± 1 %, K_pool (dump `SubPool.allocated`) ≤ 7,936 MiB (pool contract; expected ≈ 2–3 GiB), K_s (`Sampler$Sample` + `Counter`) ≤ 8 × 256 × (k\* + 1) and ≈ 600 per table (stage 2: 37.9 k + 26.6 k at k = 54). The pinning scales with tables, not heap, so nothing in the mechanism changes at the larger heap. **Competing risk:** GC service loss (≥ 90 % STW over 60 s) before the OOM line — with G1 Full GCs of 30 GiB it may be flagged; recorded; the OOM remains the endpoint if it comes within 248 sessions. |
| **D-C** matched control (V2, one run) | DC-1 | Survives all **248** sessions + tail (no OOM, `oom_kill` 0); end dump **R_s ≤ 8**; end live regions ≤ the pool's non-discarded regions + 8; K_pool ≤ 7,936 MiB; old-gen floor has no upward trend (stage-2 LC16 at 15,872: floor up/down 762–13,528 MiB without trend, falling to 1.2–1.5 GiB after each mixed cycle; end dump 641 live regions, R_s 0); n_k median within ± 15 % of D-T's; GC STW share < 0.9. |

## 6. Endpoint definitions (stage-2 §2.7, unchanged)

Java heap OOM: `java.lang.OutOfMemoryError: Java heap space` in `stdout.txt` (HotSpot's `OnOutOfMemoryError` kill leaves no
`system.log` line, as in stage 2) + the dump + node death — **claimed endpoint**; other OOM kinds or death without an OOM line =
competing; kernel kill (`memory.events` `oom_kill` > 0); none (all K_max sessions + tail). Recorded alongside: GC service loss =
≥ 90 % STW over a 60 s window from `gc.log` pause lines (a pause line is logged at its end; only the overlap with the window
counts; rotation keeps the last ≈ 100 MB, which covers the end of every lifetime). U independent of K (V3): R_s and live regions
from the dump by reachability (`hprof_reach.py`), old-gen floor per phase (gc.log / JMX); K = sampler entry counts
(`Sampler$Sample`, `Counter`; nodetool's 256-per-sampler contract) and the pool's own counter (`SubPool.allocated`, JMX
`AllMemtablesOnHeapDataSize`).

## 7. Verdict mapping (`verdict.py`, applied mechanically)

Per lifetime: **INVALID** if the budget is not heap 33,285,996,544 B / direct 16,642,998,272 B / G1 with no budget variable,
the summary has `FAIL` or no `DONE`, settings read-back failed, no session ran, n_k ≥ 256 in < 80 % of completed sessions (stage
2), a completed session's nodetool returned ≠ 0 or without `t<k>` keys (stage 2: every call) — **A17 adaptation: sessions that
start < 120 s before the OOM session's start are exempt** (GC-bound, see §5; listed in RESULTS) — or `system.log` has `ERROR`
lines before the endpoint (stage 2); else **KERNEL_KILL** (`oom_kill` > 0); **HEAP_OOM** (endpoint oom + `Java heap space`
line); **COMPETING**(`other-OOM` / `death-without-OOM-line`); **NONE** (all sessions + tail) with flag `gc_loss` (STW share ≥ 0.90).
Category: **yes** = 3 valid D-T, 3/3 HEAP_OOM, D-C valid NONE; **no – survives** = 3 valid D-T, all NONE, no `gc_loss`;
**no – service loss only** = 3 valid D-T, all NONE, ≥ 1 `gc_loss`; **mixed / conditional** = anything else. The holder readings
(R_s etc.) are reported against the §5 bands but do not change the category.

## 8. Analysis scripts at freeze

All in [`harness/`](harness/). `ka_test.py` builds synthetic lifetime folders (set **P** pass: 3 × heap OOM in sessions 107 / 105 /
108, DT-2's session 104 nodetool rc 1 inside the 120 s exemption, D-C survives 248; **F** fail: 3 × survive 248; **S**: as F with
9.5 s Full GCs every 10 s for 300 s in DT-2; **M** malformed/NA: garbled `gc.log`, missing `memory.events` and `system.log`, a
nodetool failure outside the exemption, wrong budget (heap 15,872 MiB), a `FAIL` summary with no sessions, an empty folder) and
checks `analyze.py` and `verdict.py`. `reach-check.sh` is stage 2's known-answer check of `hprof_reach.py` (real `MaxSampler` /
`FrequencySampler` holding 10 slab slices only via the samplers, 5 also via a static list, 7 arrays only via the list; expected
reachable 22, R_s 10). Real pre-freeze instcheck at the default budget: **`IC-1`** = `run.py life IC-1 U T auto 3` (3 sessions +
tail + end histogram/dump; not a reading).

Known-answer and instcheck outputs: [`run/known-answer/ka-test.txt`](run/known-answer/ka-test.txt) (**KA PASS 31/31** locally and on
pc91), [`run/known-answer/reach-check-summary.txt`](run/known-answer/reach-check-summary.txt), [`run/IC-1/`](run/IC-1/) (IC-1 ran
2026-12-10 01:35–01:39 EST).

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `analyze.py` (stage 2 + A17) | `86890f978a917462d315903927646e65a1cb0b4de1c937bb62394acdaa8fc8e6` | P / F / S / M synthetic sets | budget 33,285,996,544 read; n_k median 300; STW share 0.01 (P D-C) and 0.951 (S DT-2, 30 Full GCs); garbled gc.log → 0 pauses, rc 0; empty folder → error object, rc 0 / **same** |
| | | real `IC-1` (default budget, 3 sessions) | flags 33,285,996,544 / 16,642,998,272 / G1, no budget variable; settings ok (`memtable_heap_space 7936MiB`); n_k 291 / 291 / 317; nodetool rc 0 with keys; endpoint done; `oom_kill` 0; ERROR 0 / **same**; gc.log 12 pauses in 176 s (young GCs are rare at this heap: the per-phase floor exists only for phases with a GC — the JMX sampler covers the rest, as stage-2 gap (a)); end dump R_s **0**, 2,270 live regions = 2,270 regions of non-discarded allocators (no b25 memtable flushed yet in 113 s: pool 2,123 MiB < ⅓ × 7,936), K_s 2,196 + 1,536 (= 3 tables × 732 + 512, as stage-2 DU) |
| `verdict.py` (new) | `2eeab0dab6f77f9ffb153d01c3f461c4ec17c0419d85b1a545e023d71a4bcee8` | P | HEAP_OOM ×3 (DT-2 session 104 nodetool failure exempt) + NONE → **yes** / **same** |
| | | F | NONE ×4 → **no – survives** / **same** |
| | | S | NONE ×4, `gc_loss` on DT-2 → **no – service loss only** / **same** |
| | | M | INVALID(nodetool; system.log ERROR or missing), INVALID(budget), INVALID(FAIL…), INVALID(analyze error) → **mixed / conditional** / **same** |
| | | real `IC-1` as a D-T run | NONE (3 sessions + tail) / **same** |
| `ka_test.py` (new) | `e988004edd26fb0b1a6b141dda39edcf3b1de434c61b8e2cf8e4017b9ff496fa` | — | KA PASS 31/31 |
| `hprof_reach.py` (stage 2, unchanged) | `a8b460689aec5b9eeda63c03d9a03590464c78e42c0a649e32a2a7dd1e75c336` | `reach-check.sh` on pc91 (real sampler classes, U jar) | reachable 22, R_s 10 / **reachable 22, R_s 10**, 2 cut refs, 8 `Sampler$Sample` + 7 `Counter`, 0.41 s |
| | | `IC-1` end dump (2.48 GB) | R_s 0 (no flushed b25 memtable) / **0**, 4.6 s |
| `hprof_scan.py` (stage 2, unchanged) | `c49370f27b6975ab0ca103bff73778aa7d281038d2df9f70478acc8f3d1c9112` | `IC-1` end dump | pool `allocated` = JMX `AllMemtablesOnHeapDataSize` / **2,226,617,202 = 2,226,617,202**, 1.5 s |
| `reach-check.sh` (stage 2, paths + launcher) | `c5478483badb357ef575f40093aa10be2174d320cb6c8f1521abc6d2f4ea1da7` | — | ok |
| `table.py` (stage 2, unchanged) | `5452f3be91791a29143cd77b22c91dd5c417405849148a57f150c14bb29749ae` | — | — |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`JmxAttach.java` `1a1f993c…`, `systems.json` `1c1b295a…`) | `IC-1` `snapshot` | **live heap 63.2 MB, BufferPool direct 48.6 MB, mapped 67.1 MB, RssAnon 34.8 GB** (pre-touched heap; NMT off as shipped) |

Run scripts (not analysis): `run.py` `567a2d0fbdd75776575b88cbe3133eabadca03bb86c58293042448f6b859e9cc`, `seq.sh`
`f85b7f663fc65337e3aab216a3f977b6bc651a89dd59cf689f0dbc5c07d39aae`; `RawGen.java` `7075ae87…2bb13d2a`, `Jmx.java` `e645d03f…0066005`,
`client.py` `298861c2…23184a01`, `ReachCheck.java`, `logback-client.xml` byte-identical to stage 2. The node copy
(`/mydata/jingsong-oom/a17-B25/h/`) equals `harness/` file for file (sha256 compared before the freeze).

## 9. Resources and time

pc91 alone (lock). Node JVM ≈ 33 GiB RSS (pre-touched heap; `IC-1` RssAnon 32.4 GiB at start) + client ≤ 4 GiB scope (`-Xmx3g`)
+ JMX poller and nodetool (short-lived) ≈ 0.5 GiB → ≈ 38 GiB of 125 GiB; one ≈ 31 GB OOM dump on `/mydata` per D-T run, analysed
(`hprof_scan.py` + `hprof_reach.py`: stage 2 took 3 + 9 s at 15.7 GB) and deleted before the next lifetime. Time: D-T ≈ 1 min start
+ ≈ 30–37 min sessions + dump (≈ 2–5 min) + analysis ≈ 40 min each; D-C ≈ 70 min sessions + tail + end histogram/dump ≈ 75 min →
≈ 3.3 h of node time. Nothing left running; the run folder trimmed at the end (distribution copy, data, commit log, dumps
deleted; logs, conf, harness, readings kept, large logs gzipped).
