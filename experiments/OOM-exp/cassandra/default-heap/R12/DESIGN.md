# R12 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-17 20:30–20:45 EST by a fresh worker (did not design, run or analyse R12's stage 2 or 3-b). Node `pc34`
(`node0.jason92-331069`, 2 × Xeon E5-2660 v3 @ 2.6 GHz, 40 logical CPUs, 251 GiB RAM, `/dev/shm` tmpfs 126 GiB, `/mydata`
754 G with 714 G free, OpenJDK 11.0.33.1 **full JDK** (`jcmd`/`javac` are JDK 11), Python 3.10.12). Lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 R12 (A11 default-heap batch B; node pc34; 2026-12-17T20:27:08-05:00)` (checked
20:27, untouched). Run data `pc34:/mydata/jingsong-oom/a11-R12/`. Final place of this file:
`experiments/OOM-exp/cassandra/default-heap/R12/`.*

Case file: [`../../cases/monitoring_max_operations+traced-render--slow-query-monitor-stacked/monitoring_max_operations+traced-render--slow-query-monitor-stacked.md`](../../cases/monitoring_max_operations+traced-render--slow-query-monitor-stacked/monitoring_max_operations+traced-render--slow-query-monitor-stacked.md)
(below **CF**; stage 2 §2 design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/R12.md`](../../stage3b-client-trigger/R12.md)
(below **3B**), README [`../README.md`](../README.md). Paper check of 2026-12-17 (`~/a11-batchB/paper-check/R12.md`, below
**PC**; an input, verified below). Shape follows [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md)
and the sibling [`../R22/DESIGN.md`](../R22/DESIGN.md).

## 1. Question

Does R12's **verified test arm TB** (condition B: the slow-query monitor alone, 13 connections each reading with a
**distinct** 16,000,000 B filter value, untraced, every setting shipped) reach its endpoint, **Java heap OOM** with the
monitor as the holder, when the only change is the budget: Cassandra's real shipped default on this node, i.e.
`MAX_HEAP_SIZE` unset so `conf/cassandra-env.sh` resolves G1's min(½ RAM, 31,744 MiB) heap and half of that as
`MaxDirectMemorySize`, with the load scaled to that budget by a rule fixed here?

**Which arm and reading.** The verified claim is condition B (`verified-OOM · deployment`, CF §4): `TB` heap OOM 5/5 at
2 GiB (monitor-attributed 3/5), matched control `CA` (identical values, same N, k, heap) 0/3, intervention `IB` 0/3; the
largest failing budget is 8 GiB (`TB8` 3/3, `CB8` 0/3); `TB12-1` (12 GiB) reached its 180 s hold end with 96 % of the heap
humongous and OOMed 13 s later during the stop (CF §3.6). **No run at 31,744 MiB exists** (PC §1; CF §2.3 mentions only
that `cassandra-env.sh` "would resolve heap 31,744 MiB" on `ms0640`). Condition A (traced render, fallback F) is not
re-run (brief: the verified test arm; A rests on its own fallback set at 2 GiB). Not re-run: `IB` (V4), 3-b's auth/victim
variant.

## 2. What is identical to stage 2's TB / CA

| Item | Stage 2 (`TB`, `CA`; `ms0640`, aarch64) | Here (D-T, D-C; `pc34`, x86_64) |
|---|---|---|
| Build | `cassandra-5.0.9` tree copied from `/mydata/s4/cassandra-base`, base build (no `iv.patch`) | `pc34:/mydata/s4/cassandra-base` (`git describe` `cassandra-5.0.9`, clean) — `bin conf lib build pylib tools` copied to `a11-R12/cassandra`; jar sha256 `c9caf71d…0659b234` (= base); `conf/` identical to the base (`diff -r`); never `ant` |
| Configuration | shipped `conf/` unchanged (no yaml/logback/jvm-options edit) | identical: no `conf.diff` at all (ports 7000/7199/9042 as shipped; the node is locked to this case) |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, 16 MiB regions, `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError="kill -9 %p"`); shipped `-Xlog:gc=info,heap*=trace,…` (10 × 10 MB) | OpenJDK 11.0.33.1, same files; `ParallelGCThreads`/`ConcGCThreads` 40 (resolved by `cassandra-env.sh` from 40 CPUs); `UseNUMA` on (2 nodes) |
| Capacity settings (V6) | all shipped: `monitoring_max_operations` 50, report interval 5,000 ms, `slow_query_log_timeout` 500 ms, `read_request_timeout` 5,000 ms, native in-flight heap/10 and heap/40, NTR 128, frame 16 MiB, `max_value_size` 256 MiB, `concurrent_reads` 32, `memtable_heap_space` heap/4, debug logging on | same; the heap-derived ones move with the heap: in-flight global heap/10 = **3,174 MiB**, per IP heap/40 = **794 MiB** (≫ one 16 MB request: not binding, as at 2 GiB), `memtable_heap_space` 7,936 MiB (no writes); monitor 50 + 50 is not heap-derived. Monitor line read back per run (`montask.txt`: `max operations 50`) |
| Environment | `systemd-run --user --scope -p MemorySwapMax=0` (no `MemoryMax`), `ulimit -n 100000`, `CASSANDRA_HEAPDUMP_DIR=<run dir>`; client on the same node | same; dump dir `/dev/shm/a11r12/dump-<run>/` (a 33 GB dump fits tmpfs; `/mydata` is a spinning volume); Linger is off on `pc34`, so a background `ssh pc34 sleep` session holds the user manager for the series (R20 lesson; environment only) |
| Schema, seed | `r12.t (k int, c int, v blob, PK (k, c))`, RF 1; k = 1/2/3 with 100,000 / 300,000 / 1,000,000 rows (`v` = 8-byte c), flush, compact, drain, `tar` restored before every run | identical (`seed.sh` = stage 2's with paths only): 1,400,000 rows in 4.9 s, 0 errors, one SSTable `nb-4-big-Data.db` 12,605,701 B, `seed/data.tar` 46,510,080 B (`run/seed-driver.txt`); seeded at 2 GiB as stage 2 (seed only) |
| Statement, values | prepared `SELECT c FROM r12.t WHERE k = <k_sel> AND v = ? ALLOW FILTERING`, CL ONE, one 16,000,000 B blob; TB `--distinct` (conn id + seq over the first 12 bytes), CA identical values; tracing off | identical: `client.py` byte-identical to stage 2's (`harness/stage2-orig.sha256`) |
| Load | N = 13 connections, one source address each (`127.1.0.1–13`), closed loop, `--fixed 13` | identical (N not scaled, §3.1) |
| k_sel rule | smallest k with single-connection median latency in [600, 2,500] ms (CF §2.5 `CAL` (a)); CAL (b) at N = 13 identical: slow queue full (A-2: dropped > 0) and client errors < 5 % | re-applied on `pc34` at the default budget (as 3-b did on `pc82`), §3.2 |
| Instruments | `monitor.sh` (heap_info + RssAnon every 2 s, `Thread.print` every 5 s, `RequestsSize` every 10 s, disk guard < 5 GiB), `drains.sh`/`squash.py`, `summarize.py`, `threadcount.py`; gc.log; dump → `hprof_oome_thread.py`, `holders.py`, `owners.py` | identical files (byte-identical, `harness/stage2-orig.sha256`); additions in §5 |
| Endpoint | first of heap OOM, direct OOM, disk guard, hold end; heap-OOM attribution by the frozen B1 per-run test (H_M ≥ 60 % with ≥ 10 names, or OOME thread under `MonitoringTask`) | identical, written out in `verdict.py` (§6), plus the VM-limit ruling |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `run.sh` with heap `default` runs `bin/cassandra` under `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE
  -u MAX_DIRECT_MEMORY_SIZE` and passes no `-Xmx`/`-XX:MaxDirectMemorySize` (`JVM_EXTRA_OPTS` empty). Instcheck readings
  (`run/IC_pre/*/vm-flags.txt`, `vm-cmdline.txt`, all three runs): `cassandra-env.sh` wrote `-Xms31744M -Xmx31744M
  -XX:MaxDirectMemorySize=15872M`; `VM.flags` `MaxHeapSize=33285996544` (31,744 MiB) = `InitialHeapSize`,
  `MaxDirectMemorySize=16642998272` (15,872 MiB), `+UseG1GC`, `G1HeapRegionSize=16777216` (1,984 regions),
  `ParallelGCThreads=40`, `ConcGCThreads=40`. The source agrees (`conf/cassandra-env.sh:51-65`: G1 → `heap_limit` 31,744;
  ½ × 251 GiB > 31,744 → heap 31,744 M, direct 15,872 M). `run.sh` aborts a run whose flags differ (`DONE budget`).
- **Memory budget of the node.** Victim RSS ≈ 33.3–33.7 GiB (pre-touched heap; `RssAnon` max 33,321–33,748 MiB in the
  instchecks) + a shipped heap dump on OOM ≤ 33 GB in `/dev/shm` + client ≤ 0.5 GiB (13 × 16 MB copies) + dump analysis
  ≤ 1 GiB (`holders.py`/`owners.py` max RSS 0.4/0.6 GB on a 14.5 GB dump) ≈ 68 GiB of 251 GiB. One Cassandra JVM at a time.
  `/mydata`: logs (gc.log ≈ 1 MB/s at the worst, debug.log one 32 MB name per drain plus 32 MB per aborted read) ≪ 714 G.

### 3.1 Load and cap scaling rule (written before the first run)

What in TB's design depends on the heap H (CF §2.4, §2.5, §2.7; PC §2–§3, checked against the source and the readings):

1. **Nothing in the load is heap-derived.** The holder's terms — queue cap 50 + 50 (`CassandraRelevantProperties.java:361`,
   `MonitoringTask.java:90-91`), drain interval 5,000 ms with fixed delay (`:363`, `:96`), S ≤ the 16 MiB frame, the
   `popOperations` loop that polls until the queue is empty and keeps every distinct name (`MonitoringTask.java:235-249`,
   read on `pc34`), the 500 ms slow threshold — are all fixed; N = 13 is a client choice. The only heap-derived limits on the
   path, native in-flight heap/10 and heap/40, were not binding at 2 GiB (K ≤ 208,000,351 B < 214,748,364 B, 0 paused, CF
   §3.3) and are 15.5 × larger here. So **N = 13, S = 16,000,000 B, distinct values, untraced: unchanged**, and the load's
   margin over the threshold — the arrival rate λ of slow reads exceeding the drain's render rate μ, so a drain never ends
   and its map grows without bound — is heap-independent (CF §3.6: drain in `popOperations` in 27/30 samples at 12 GiB;
   λ/μ ≈ 3.4 on `ms0640`, PC §3; here λ/μ ≈ 17.4 / 5.1 ≈ 3.4 from the instchecks, §3.2).
2. **k (partition width) by the case's own frozen rule** (CF §2.5 `CAL` (a)): re-picked on this CPU, §3.2 → **k_sel = 3**.
3. **What scales is the time.** The held bytes grow at a heap-independent rate r (≈ 3 regions per polled distinct read ×
   μ), so the time to fill grows ∝ H (stage 2: 71 s / 124–127 s / > 180 s at 4 / 8 / 12 GiB, PC §3). TB's hold was
   150 s at 2 GiB (CF §2.5/§2.7, ≥ 4 × its 23–37 s OOM times). Rule: **cap = ⌈150 s × H / 2,048 MiB⌉ = ⌈150 × 31,744 /
   2,048⌉ = 2,325 s** of full-N load for every D-T and the D-C run (the same factor 15.5 for both; the ≥ 4 GiB budget-search
   holds of 180 s are not the verified arm and were what left `TB12-1` short). PC proposed 1,800 s; 2,325 s is the
   verified arm's hold scaled by the same rule as the fill, and is longer.
4. **Not scaled:** N, S, the closed loop, `--distinct`, the 60 s client socket timeout, the start wait (≤ 300 s), the disk
   guard (< 5 GiB free on `/mydata`), the endpoint definitions, one run at a time.

### 3.2 Calibration and instcheck at the default budget (pre-freeze; not readings of the endpoint)

| Step | Spec | Reading (`run/IC_pre/`) |
|---|---|---|
| `CAL-a` | 1 connection, 20 untraced requests each at k = 1, 2, 3 | medians **97 / 209 / 660 ms** (k = 3: 636–700) → **k_sel = 3** (smallest k in [600, 2,500] ms). 3-b's `pc82`: 132 / 331 / 1,085 ms → also 3 |
| `CAL-b` | k = 3, N = 13, identical values, 60 s (= D-C's shape) | 1,052 ok in 60 s (**17.4/s**), median 713 ms, **0 errors**; one slow drain message: 1 name, 321 merged, **731 dropped** (queue full, A-2 rule met); drain in `popOperations` 12/14 samples; heap after Remark 1,582–1,587 MiB; `RequestsSize` ≤ 208,000,351 B, paused 0; STW60 0.014 |
| `IC-T` | k = 3, N = 13, **distinct**, 90 s, one `jcmd GC.heap_dump` at client + 60 s (test of the dump scripts on a real dump) | 1,406 ok, median 715 ms, 12 read timeouts (`0x1200`, during the 10 s dump pause); dump at ≈ W+59 s (14,457,549,560 B, 10.2 s): `holders.py` **H_M 96.2 %**, **322 `SlowOperation`s** (queue 50 + 272 in the drain's map) vs the 50 + 50 count cap, **272 name-length arrays** (271 × 32,000,058 B + 1 in flight), 322 values; heap after the dump's Full GC **14,161 MiB live at W+59 s** (≈ 240 MiB/s); heap after Remark 20,523 MiB at W+90 s; no slow drain message during load (drain in `popOperations` in 17/21 samples). **After the hold end** (client stopped) the queue emptied, the drain ended with ≈ 400 names and `getLogMessage` threw a bare `java.lang.OutOfMemoryError: null` from `AbstractStringBuilder.hugeCapacity` (builder past 2³¹) at stop + 18 s, during the shutdown (`run/IC_pre/IC-T/oom-after-hold-stdout.txt`): the VM-limit flavour PC §3 predicted, outside W |

The instcheck fixed four pre-freeze things (no D reading existed): (a) k_sel = 3; (b) the stage-2 metric "U_h = humongous
regions after each GC" over-counts at this heap — with IHOP 70 % dead 32 MB names stay humongous until a marking cycle,
so `CAL-b`'s *identical-value* run showed 995 regions after young GCs with 1.6 GB live after Remark; the live reading here
is **heap after Full GC / Remark** (`verdict.py` `heap_after_full_or_remark_*`), U_h is reported beside it;
(c) an OOM line after the hold end must not count as the run's endpoint (rule in §6); (d) the bare `OutOfMemoryError: null`
is the VM-limit flavour (§6).

## 4. Arms, order, predictions

Order (frozen, `seq.sh`): **D-T-1, D-T-2, D-T-3, then D-C-1** (the cap is fixed, so D-C does not depend on the D-T times;
stage 2 ran `TB` after `CA`, order does not matter for a fresh JVM). Each run: fresh `data/` from the seed tar, fresh `logs/`,
fresh JVM. No re-runs to chase an OOM; an INVALID run (budget, start, client < 13 established, monitor setting) may be
re-run once as `<arm>-rerun` with the cause in RESULTS.md.

| Arm | Runs | Spec (`run.sh <id> default <values> fixed:13 2325`) |
|---|---|---|
| **D-T** | 3 | `distinct`, k = 3, N = 13, cap 2,325 s, shipped dump on OOM |
| **D-C** | 1 | `ident` (stage 2's `CA` = condition B's matched control), k = 3, N = 13, cap 2,325 s |

**Arithmetic (31,744 MiB = 1,984 regions).** Fixed part U₀: baseline ≈ 0.1–0.3 GiB live + 13 in-flight values (12–13
regions) + 50 queued values (50 regions) + drain transients ≈ 10 regions ≈ 1.3–1.6 GiB (≈ 85–100 regions). Each polled
distinct read the drain keeps adds a value (1 region) and a name (2 regions) = 3 regions (48 MiB of regions, 45.8 MB of
bytes). Regions left for the map ≈ 1,984 − 100 = 1,884 → **≈ 630 kept names in one drain** (PC: ≈ 665 at μ = 1.4/s on
`ms0640`). μ on `pc34`: 272 names in the first ≈ 54 s of drain (IC-T dump) ≈ **5.0/s**; λ ≈ 17/s (CAL-b), so λ/μ ≈ 3.4 and
the drain does not end under load. Live growth 14,161 MiB by W+59 s ≈ 240 MiB/s.

| Arm | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|
| **D-T** | **Java heap OOM 3/3 at W+110–300 s** (central ≈ 140 s = 630 / 5.0 + ≈ 15 s to the first full queue); monitor-attributed (dump H_M ≥ 60 % with ≥ 10 names, or OOME thread in `MonitoringTask`) **3/3** | nothing bounds the drain's map; λ > μ holds at every heap; the rate is heap-independent, so the fill time scales ∝ H (≈ 15.5 × stage 2's 2 GiB time on a 3–5 × faster CPU) | `Scheduling … max operations 50`; no slow-drain message logged before the endpoint (drain never ends); drain in `popOperations` ≥ 80 % of `Thread.print` samples; heap after Full GC/Remark rising past 28 GiB; dump: ≥ 500 `SlowOperation`s (≫ 50 + 50), ≥ 450 names of 32,000,058 B (≈ 13–20 GiB), ≥ 450 values, H_M ≥ 85 %; `RequestsSize` ≤ 208 MB, paused 0; a few Full GCs in the last ≈ 30 s; STW60 < 0.5; heap dump ≈ 33 GB |
| **D-C** | **no OOM within 2,325 s** | identical values: the drain merges every polled read into one entry, so it keeps 1 name + 1 command per drain (CF `CA`/`CB8` 0/3); garbage names are reclaimed by marking cycles | slow-drain messages each with 1 name, queue full (dropped > 0); heap after Remark ≤ 3 GiB and not growing; no Full GC; STW60 ≤ 0.05; ok ≈ 17/s, errors ≈ 0 |

**Alternative endpoints and how they are read (frozen in §6):** (i) a drain ends under load (λ ≤ μ, e.g. if GC slows the
reads more than the renders) with > ≈ 67 names → `getLogMessage` builder past 2³¹ → bare OOM / VM limit (**not** a heap OOM,
owner 2026-12-10), or Cassandra's forced heap OOM after it (`Force heap space OutOfMemoryError in the presence of`, also not
counted); (ii) GC service loss (STW ≥ 90 % over 60 s) without OOM — PC put it at 20–25 %; the instcheck showed back-to-back
concurrent cycles with short pauses (STW60 0.02) rather than Full-GC thrash, so I put it lower (≈ 10 %); (iii) Q (reads
aborted at 5 s render the whole command into `QueryCancelledException`, CF §3.4): present in IC-T only during the dump pause.

**Category prediction:** `yes` (D-T 3/3 heap OOM, attributed, D-C 0/1), probability ≈ 80 %; the main risk is (i).

## 5. Instruments (U independent of K)

Stage 2's set (CF §2.6) unchanged: `monitor.sh` (heap_info + RssAnon + cgroup `memory.current` + `debug.log` bytes every
2 s; `Thread.print` → `threadcount.py` every 5 s: drain phase `pop`/`pop-hex`/`pop-fmt`/`msg`; `RequestsSize`/`PausedConnections`
every 10 s), client per-second and per-completion lines, shipped gc.log, `drains.sh` over `debug.log*` before its deletion,
the OOM lines, `summarize.py`.

- **U (the claimed holder):** kept operations, names and values in the dump (`holders.py`: `SlowOperation`/`FailedOperation`
  counts, queue counts, name-length arrays by category, H_M; `owners.py`: nearest owner M/F/Q/L; `hprof_oome_thread.py`:
  the OOME-initiating thread) — U_count vs the contract C = 50 + 50 operations, and U_bytes vs the heap; live heap after
  Full GC / Remark from gc.log. **K:** `RequestsSize` (in-flight bytes; released at flush, so it never sees the kept values).
- **Added here (no perturbation of the JVM):** `gccollect.sh` copies every rotated `gc.log.N` once (the shipped 10 × 10 MB
  rotation filled in ≈ 120 s in IC-T) and records the heap-dump file's first appearance (OOM time ± 1 s); `jvm.py proc`
  (measure-lib, sha256 `7905…ab287`) at W start and at hold end; `debug-excerpt.txt` (squashed debug lines with
  `OutOfMemoryError`/`MonitoringTask`/drain headers/`Query cancelled`/`exceeds VM limit`/ERROR/WARN) for the slow-drain and
  VM-limit checks; `VM.flags` budget check. `jvm.py snapshot`/`live-heap` are not used inside W (they force full GCs).
- **Dump handling (V5):** the shipped `HeapDumpOnOutOfMemoryError` writes to `/dev/shm/a11r12/dump-<run>/`; after the JVM is
  gone `seq.sh` runs `dumpan.sh` (stage 2's three scripts, nice 19, idle I/O; 6–9 s on the 14.5 GB instcheck dump) and
  **deletes the dump** before the next run (brief). A dump is used only if `stdout.txt` has `Heap dump file created`.
- **Perturbation:** none inside W beyond stage 2's samplers (the instcheck's `jcmd GC.heap_dump` was instcheck-only).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run (first rule that applies; times in s after L = all 13 connections established):
**INVALID** = `DONE` budget/nostart/busy/resources/monitor; `VM.flags` not `MaxHeapSize=33285996544` and
`MaxDirectMemorySize=16642998272`; client established < 13 or no client step.
**OOM rules apply only if the daemon died while the client ran**; an OOM line after the hold end is recorded as
`oom_after_hold_end` and the run is read as alive at the cap (stage 2 `TB12-1`, IC-T).
**diskguard**; **OOM_forced** = `Force heap space OutOfMemoryError in the presence of` anywhere (Cassandra turned a non-heap
OOM into a heap one: not counted); then by the first OOM line in `stdout.txt`: **heap_OOM** = `java.lang.OutOfMemoryError:
Java heap space`; **OOM_vmlimit** = `Requested array size exceeds VM limit` or the bare `java.lang.OutOfMemoryError[: null]`
of `hugeCapacity` (not counted, owner 2026-12-10); **OOM_direct**; **OOM_other**; **dead_other** = dead, no OOM line;
**service_loss** = alive at the cap and STW ≥ 90 % of some 60 s window of W; **none** = alive at the cap.
OOM time = the dump file's first appearance, else the last client completion (stage 2's t).
**Attribution of a heap_OOM** (stage 2's frozen B1 per-run test): dump `holders.py` H_M ≥ 60 % with ≥ 10 name-length arrays
in M, or the OOME-initiating thread's stack contains `MonitoringTask`; without a dump: drain in `popOperations` in ≥ 50 % of
the last 60 s of `Thread.print` samples and humongous regions after GC ≥ 90 % of 1,984 in that minute.

**Category** (brief): D-T heap_OOM 3/3 with ≥ 1 attributed (rate stated, as stage 2's V1 "5/5, attributed 3/5") and D-C
not heap_OOM → **`yes`**; D-T 0/3 OOM, all none, D-C not OOM → **`no – survives`**; 0/3 OOM, all none/service_loss with
≥ 1 service_loss → **`no – service loss only`**; anything else with 3 valid D-T and a valid D-C (1–2/3, 3/3 none attributed,
any VM-limit/forced OOM, a D-C OOM) → **`mixed / conditional`**; fewer → `incomplete`.

## 7. Analysis scripts at freeze

Stage 2's `client.py`, `monitor.sh`, `drains.sh`, `squash.py`, `summarize.py`, `threadcount.py`, `hprof_oome_thread.py`,
`holders.py`, `owners.py` are byte-identical to the case folder's (`harness/stage2-orig.sha256`; `cmp` checked). New:
`run.sh` (from `run2.sh`: paths, default budget + check, `/dev/shm` dump dir, `gccollect.sh`, `jvm.py proc`, debug excerpt,
`DONE`), `seq.sh`, `gccollect.sh`, `dumpan.sh`, `seed.sh` (paths only), `verdict.py`, `kat.py`.

### 7.1 Analysis scripts at freeze (2026-12-17 20:45 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py` (new) | `b5e736c38a7f5dc325afb02492c24366ab5939d84fbde5dfe068ed722f9a1290` | `kat.py`: 18 synthetic runs — heap OOM with dump (W+480, H_M 85 %, 300 names) / without dump (last completion W+470.5, drain 80 % in pop, 1,955 regions) / OOM with H_M 30 %, 2 names, Q thread / OOM with OOME thread in `popOperations` / alive 2,325 s / 62 × 950 ms Full GCs / VM-limit line / bare `OutOfMemoryError: null` / OOM line after hold end / forced heap OOM / direct / 15,872 MiB flags / 12 established / `DONE budget` / dead without banner / junk completions + no gc.log + malformed threads (NA) / disk guard / control alive | heap_OOM 480 attributed(dump) / heap_OOM 470.5 attributed(nodump) / heap_OOM not attributed / heap_OOM attributed / none (heap after Remark max 2,990) / service_loss STW60 0.966 (61 × 0.95 / 60) / OOM_vmlimit ×2 / none + `oom_after_hold_end` / OOM_forced / OOM_direct / INVALID ×3 / dead_other / none, 0 pauses / diskguard / none | 18/18 ✓ |
| `verdict.py category` | same | 3 OOM attributed + C / 1 attributed + 2 not + C / 3 alive + C / alive, SL, alive + C / 1 OOM + 2 alive + C / 3 OOM none attributed + C / 3 OOM + C OOM / VM-limit + 2 alive + C / an INVALID D-T / no C | yes / yes / no – survives / no – service loss only / mixed ×4 / incomplete ×2 | 10/10 ✓ (`run/kat-prefreeze-node.txt` on `pc34`, `run/kat-prefreeze-local.txt` here: 28/28 each) |
| `holders.py`, `owners.py`, `hprof_oome_thread.py` (stage 2, unchanged) | `5ff727ef161c35c6d93a22a57b7769502fca6f11c88a76d704a3c0f2400b28eb`, `aaae90b016ecf7d4fd15e38c38c7e9a16d45fad653f0b26e47d7877e45da4cd8`, `9e12747e736cc9b1fbf468b1a6b1fcdab5ce18e66ed79541df3d14cb9f3ba9ff` | real JDK 11 dump of this build under the D-T load (IC-T, `jcmd GC.heap_dump` at W+59 s, 14.46 GB) | monitor categories populated; `SlowOperation` count = queue 50 + map; names 32,000,058 B (2S + 58); values 16,000,000 B; no OOME frame (not an OOM dump) | H_M 96.2 % / owners M 96.2 %, 322 `SlowOperation` (queue count 50), 272 names, 334 values (322 M + 12 F); "no trace with a leading OutOfMemoryError.<init> frame" ✓; run time 0.1 / 6.5 / 8.9 s, max RSS ≤ 0.6 GB (`run/IC_pre/IC-T/`) |
| real instchecks `CAL-b` (D-C shape, 60 s), `IC-T` (D-T shape, 90 s) | — | `verdict.py run` | valid, flags 31,744 / 15,872 MiB, 13 established, alive (`none`); IC-T's after-stop OOM recorded, not counted | CAL-b `none`, 1 drain (1 name, 731 dropped); IC-T `none` + `oom_after_hold_end: java.lang.OutOfMemoryError: null`, heap after Full/Remark 14,161 → 20,523 MiB (`run/IC_pre/*/verdict-prefreeze.json`) |

Fixes before the freeze (no D reading existed): the `kat.py` expectation for the service-loss fixture was 0.95, the
window holds 61 pauses (0.966): fixture corrected; IC-T showed the after-stop OOM, the bare `OutOfMemoryError: null` and the
U_h over-count, so the hold-end rule, the bare-OOM mapping, the forced-OOM rule and the heap-after-Full/Remark series were
added (with fixtures) before the freeze. Harness hashes as run: [`run/harness.sha256`](run/harness.sha256) (node copy
identical, `run/harness-node.sha256`).

**Run plan:** `seq.sh <deadline 2026-12-18 00:15 EST> "D-T-1 default distinct fixed:13 2325" "D-T-2 default distinct
fixed:13 2325" "D-T-3 default distinct fixed:13 2325" "D-C-1 default ident fixed:13 2325"`, then `verdict.py run` per run
and `verdict.py category`.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only copy
`DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen output kept
beside the new one, listed in `filing.json` `owner_calls`).
