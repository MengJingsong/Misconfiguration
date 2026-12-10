# R22 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 00:05–00:25 EST by a fresh worker (did not design, run or analyse R22's stage 2 or 3-b). Node `pc89`
(`node2.jason92-330682`, 2 × Xeon E5-2667 v2 @ 3.3 GHz, 32 logical CPUs, 125.8 GiB, `/dev/shm` tmpfs 63 GiB, `/mydata`
spinning RAID), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 R22 …` (checked 00:00). Run data
`pc89:/mydata/jingsong-oom/a17-R22/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/R22/`.*

Case file: [`../../cases/range-tombstone-list--forced-thrash-queues-large-local-writes/range-tombstone-list--forced-thrash-queues-large-local-writes.md`](../../cases/range-tombstone-list--forced-thrash-queues-large-local-writes/range-tombstone-list--forced-thrash-queues-large-local-writes.md)
(stage 2 §2 design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/R22.md`](../../stage3b-client-trigger/R22.md),
README [`../README.md`](../README.md). Shape follows [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md)
and the sibling [`../B19/DESIGN.md`](../B19/DESIGN.md).

## 1. Question

Does R22's **verified test arm T** reach its endpoint (Java heap OOM from the MutationStage local-write backlog behind
the forced RangeTombstoneList copy thrash) when the only change is the budget: Cassandra's real shipped default on a
125 GiB node, i.e. `MAX_HEAP_SIZE` unset so `conf/cassandra-env.sh` resolves G1's min(½ RAM, 31,744 MiB) heap and half
of that as `MaxDirectMemorySize`?

**The arm and the reading the README cites.** README row 3 ("OOM 3/3 at 15,872 MiB") traces to stage 2's **main
condition T** (case §3.2: T1–T3, Java heap OOM at W+445.8, ≈ 530, 579.7 s), with the matched control **C** (§3.3: hot
statements over 1,000 partitions, 0/3 over W_CI = 725 s). That is the verified arm (`verified-OOM · deployment`, §4) —
not a diagnostic arm. 15,872 MiB was what `cassandra-env.sh` resolved on `pc72` under the old CMS-cap reading (the case
file calls it "`cassandra-env.sh`'s own heap"); stage 2 nonetheless **exported `MAX_HEAP_SIZE=15872M`** (its `run.sh`),
so the G1 branch's 31,744 MiB was never run. 3-b's confirm (one T run with authentication, OOM at W+398.5 s) is also at
15,872 MiB. Not re-run here: S512, B8 (diagnostic/boundary arms), the I arm (not asked; V4 is not re-checked at this
budget), 3-b's auth/victim variant.

## 2. What is identical to stage 2's T / C

| Item | Stage 2 (T1–T3, C1–C3, `pc72`) | Here (D-T, D-C, `pc89`) |
|---|---|---|
| Build | `pc72:/mydata/s4/cassandra-base` 5.0.9 (`apache-cassandra-5.0.9-SNAPSHOT.jar`), `bin conf lib build pylib tools` copied | `pc89:/mydata/s4/cassandra-base` copied the same way to `a17-R22/cassandra`; jar sha256 `c9caf71d…659b234` (= base); never `ant` |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, `G1HeapRegionSize=16m`, `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p`) | OpenJDK 11.0.33.1 (JRE), same options file; `ParallelGCThreads`/`ConcGCThreads` as `cassandra-env.sh` resolves from `/proc/cpuinfo` (pc72: 40; pc89: **32**, read in the instcheck) |
| conf diff | ports 7710/7711/9742/7799, cluster `r22-<label>`, directories, JMX port, GC log line (`-Xlog:gc*=info,gc+heap=debug,safepoint=info`) | identical sed lines (`run.sh`), `conf.diff` per run |
| Capacity settings (V6) | all shipped defaults, read back from `system_views.settings` | same, read back per run (`settings.json`); the heap-derived ones move with the heap: `memtable_heap_space` heap/4 = **7,936 MiB**, in-flight limits heap/10 and heap/40 (**794 MiB per IP**); `commitlog_total_space` stays min(8 GiB, ¼ of the 63 GiB tmpfs) = **8,192 MiB** |
| Environment E1–E5 | one node on loopback, RF 1; data, commit log, hints, caches, cdc and heap dumps on `/dev/shm`; node `taskset -c 24-31` (8 CPUs) under `systemd-run --user --scope -p MemorySwapMax=0`; hot client CPU 12, blob clients 13/14/15 bound to 127.0.0.2/3/4, poller CPU 16 | identical (`/dev/shm/r22a/<label>`, same CPU numbers; pc89 has 32 CPUs, NUMA even/odd as pc72) |
| Schema, statements | `r22.rt (pk int, ck int, v int, PK (pk, ck))`, `r22.blob (k bigint PK, v blob)`; S = `DELETE … WHERE pk=? AND ck>4i AND ck<4i+2`; B = `INSERT … (k, v)` with one 12,582,912 B random value | identical (`client.py` byte-identical to stage 2's, sha256 `64729eda…`) |
| F (fill) | T: unlogged single-partition batches of 1,000 S to `pk = 0`, one in flight; C: batches of 1,000 round-robin over 1,000 partitions, ≤ 8 in flight; stop at **K₀ = 0.45 × `memtable_cleanup_threshold` × `memtable_heap_space`** (read at start), no switch | identical code and formula; at this budget K₀ = 0.45 × 0.33333334 × 7,936 MiB = **1,248,224,895 B** (instcheck `driver.log`) |
| Q | 10 s, `GC.class_histogram` L0, 20 s | identical (JDK 8 `jcmd`, §3) |
| W | hot: bursts of 64 at W+0/W+20, then closed loop ≤ 40 outstanding, ≤ 16/s; blobs: 3 × 4/3 per s, 12 MiB, ≤ 28 outstanding each (skip when full); client timeout 60 s, no retries | identical |
| Stop rules | T: node death, W cap, or 60 s after an `r22.rt` switch; C: node death or W_CI (a switch recorded only); hung rule (no JMX and no GC log for 180 s) | identical except the caps (§3.1) and a storage safety stop (§3.2) |
| Instruments | `Poll.java` (JMX 1 s), RssAnon 1 s, client CSVs with every response's latency, GC log, L0/L1 histograms, OOM lines, flush reasons, heap dump + `hprofhist.py` | identical (`Poll.java`, `hprofhist.py`, `analyze.py` byte-identical); additions in §5 |
| Endpoint definitions | Java heap OOM on any thread (HotSpot banner, dump, `kill -9`); GC service loss ≥ 90 % STW over ≥ 60 s; protective flush (`COMMITLOG_DIRTY` of `r22.rt`) | identical (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `run.sh` with heap `default` unsets `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`
  and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`. Instcheck (`run/IC_pre/`): command line `-Xms31744M -Xmx31744M
  -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh`; `VM.flags` `MaxHeapSize=33285996544` (31,744 MiB),
  `InitialHeapSize` same, `MaxDirectMemorySize=16642998272` (15,872 MiB), `+UseG1GC`, `G1HeapRegionSize=16777216`
  (1,984 regions). `run.sh` aborts a run (DONE `budget`) whose flags differ; `verdict.py` marks it INVALID.
- **Tools on pc89.** JDK 11 is a JRE: `jcmd`/`javac` are JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64/bin`). `Poll.java`
  compiled with JDK 8 `javac -source 8 -target 8`, run on JDK 11 `java`; `VM.flags`, `GC.class_histogram`,
  `Thread.print` via JDK 8 `jcmd` (attaches to the JDK 11 JVM; checked in the instcheck). `measure-lib/jvm.py`
  `snapshot`/`direct`/`live-heap` refuse a JRE target (B19), so heap comes from the poller and GC log, budget from
  `VM.flags`, process memory from `jvm.py proc` (W start / W stop), leftovers from `jvm.py leftovers`.
- **Paths.** `/mydata/jingsong-oom/a17-R22/<label>/` (logs, hist) and `/dev/shm/r22a/<label>/` (data etc.),
  `/dev/shm/r22a/dump-<label>/`; `/mydata/s4/cassandra-base` only copied.

### 3.1 Load and cap scaling rule (written before the first run)

What in stage 2's design depends on the heap H (case §2.4–§2.5), and the rule here:

1. **Fill target K₀ = 0.45 × T_tr, T_tr = ⅓ × H/4** — already a formula of the resolved settings in `run.sh`;
   unchanged code. At H = 31,744 MiB: **K₀ = 1,248,224,895 B**, n₀ ≈ K₀ / 508 B ≈ **2.457 M tombstones** in `pk = 0`
   (stage 2: 1.231 M). C: the same K₀ over 1,000 partitions (≈ 2.9 M tombstones at ≈ 425 B, n ≈ 2,000–4,000 each).
2. **Main W cap 900 s → W_max = ⌈900 × H / 15,872 MiB⌉ = 1,800 s.** Stage 2 sized 900 s from the D3 headroom (queued
   blobs needed ∝ H) at a blob byte rate that does not depend on H; doubling H doubles the time the same streams need.
3. **C cap W_CI.** Stage 2: W_CI = min(900, max(300, ⌈1.25 × longest T time to OOM⌉)), 600 s if no T OOM. Scaled
   by the same factor 2: **W_CI = min(1,800, max(600, ⌈1.25 × T_max⌉)), 1,200 s if no D-T OOM**, further limited by the
   storage cap in §3.2 (W_CI ≤ 1,100 s).
4. **Not scaled** (not heap-dependent in stage 2's design): hot pacing 16/s and ≤ 40 outstanding (set from the
   commit-log cap and 128 request threads), the bursts (2 × 64), blob rate 4/s × 12 MiB, ≤ 28 outstanding per address
   (request-thread budget 40 + 84 ≤ 128), client timeout 60 s, the "60 s after a switch" rule, the hung rule (180 s),
   the entry check (active ≥ 30, pending ≥ 100 at W+40), the fill batch shape. The native in-flight limits move with the
   heap by themselves (per IP 794 MiB > 28 × 12 MiB = 336 MiB: still not binding).

### 3.2 Storage consequence (environment only; written before the first run)

C applies every blob (48 MiB/s): stage 2's C1 held **35 GiB** on tmpfs after 725 s (`logs/C1/driver.log`). The 63 GiB
tmpfs holds ≈ 1,100–1,200 s of that before compaction headroom runs out, and pc89's `/mydata` disk writes ≈ 33 MB/s
with `O_DIRECT` (pre-freeze `dd`, stopped after 4.2 GB in 129 s), below the 48 MiB/s blob intake, so moving C's
sstables to disk would stall C's flushes (a disk-stall backlog stage 2 deliberately avoided, case §2.3 E2). So:
**W_CI = min(1,800, max(600, ⌈1.25 × T_max⌉), 1,100) s**, and every run has a **storage safety stop** at < 3 GiB free on
`/dev/shm` (recorded as `storage stop`, not an endpoint; `verdict.py` reads such a run as alive/none). If 1.25 × T_max >
1,100 s, the control covers less time than the slowest D-T needed: stated in RESULTS.md as a limit. D-T needs at most
commit log ≤ 8 GiB + sstables ≤ 8 GiB (while `r22.rt` is dirty no segment recycles, so applied bytes ≤ the commit-log
size) + the dump (≈ 31 GiB) ≈ 47 GiB on tmpfs; memory: RSS ≈ 33–35 GiB (pre-touched heap) + tmpfs ≤ 47 GiB + clients
≈ 1 GiB ≤ 85 GiB of 125.8 GiB. C: RSS ≈ 34 GiB + tmpfs ≤ 60 GiB ≈ 95 GiB.

## 4. Arms, order, predictions

Order (frozen, `seq.sh`): **D-T-1, D-T-2, D-T-3, then D-C-1**. D-C comes last because its cap W_CI is defined by the
D-T times (stage 2's rule, §3.1); this keeps stage 2's order (T ×3, then C). One Cassandra JVM at a time, each from
fresh run and data directories and a fresh JVM. No re-runs to chase an OOM; an INVALID run (budget, start, fill,
no thrash entry, `MEMTABLE_LIMIT`) may be re-run once as `<arm>-rerun` with the cause in RESULTS.md.

**Arithmetic (stage 2 §2.4 redone at H = 31,744 MiB; rates from stage 2 / R17 / U11 readings).**

| Quantity | Basis | Low – central – high |
|---|---|---|
| n₀ (hot partition) | K₀ / 508 B | 2.46 M |
| μ_h (thrash, 32 writers) | U11: μ ∝ n^-1.2; stage 2 2.0–3.8/s at 1.23 M on pc72; R17 4.95/s at 1.23 M on pc96 (= pc89's CPU model) → × 2^-1.2 = 0.435 | 0.9 – 1.6 – 2.2 /s |
| λ_h | ≤ 16/s paced, ≤ 40 outstanding / ≥ 2 s holds; stage 2 8–14/s | 8 – 12 – 15 /s |
| blob applies | r_b μ_h/λ_h (stage 2: predicted 1.1, measured 0.9–1.1/s) | 0.25 – 0.55 – 1.1 /s (3 – 7 – 13 MiB/s) |
| backlog growth while arrivals hold 4/s | r_b (1 − μ_h/λ_h), 16 MiB regions | 2.9 – 3.45 – 3.75 /s (46 – 55 – 60 MiB/s) |
| non-D3 live | D2 (2.46 M tombstones, ≈ 0.7 GiB live) + D1 copies (stage 2 0.8–0.9 GiB incl. D2 at 1.23 M → ≈ 1.6–1.8 GiB at 2.46 M) + blob memtable ≤ (T_tr − K₀) = 1,455 MiB counted ≈ 120 regions (≤ 1.9 GiB, one flushing ≤ 1.9) + baseline 0.5 | 3 – 4.5 – 7 GiB |
| D3 needed for OOM | 31.0 GiB − non-D3, in 16 MiB regions | 24 – 26.5 – 28 GiB ≈ 1,540 – 1,700 – 1,790 queued blobs |
| time to OOM if arrivals held 4/s | D3 / growth | 410 – 490 – 620 s |
| time to OOM with stage 2's late slowdown | stage 2: arrivals fell to ≈ 1.4/s once request holds exceeded 21 s (min 4–5, heap ≈ 60–75 % full); here assumed from ≈ 60 % of D3, then ≈ (1.4 − applies) per s for the last 40 % | 650 – 900 – 1,400 s |
| commit log at OOM | 0.2 GiB (fill) + applies × t | 2.5 – 6 – 15 GiB (high end above the 8 GiB cap) |

| Arm | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|
| **D-T** | 3 | **Java heap OOM in 3/3, at ≈ 650–1,400 s of W (central ≈ 900 s)**; the alternative endpoint is the **protective flush** (`COMMITLOG_DIRTY` of `r22.rt` at 8 GiB of commit log) if blob applies exceed ≈ 0.7/s and the OOM comes late | the stall mechanism does not depend on H (32 writers × O(n) copies, n doubled → μ_h lower), so a larger fraction of the blobs queue; D3 must hold ≈ 2 × stage 2's queue | F: 2.46 M tombstones, ≈ 508 B each, no switch, F ≤ 10 min. Entry 32 / ≥ 100 at W+40; μ_h 0.9–2.2/s; blob applies 0.25–1.1/s; backlog slope over the first 180 s 46–60 MiB/s of regions; blob capped slots from ≈ min 5–8; Old/heap after Full GC rising past 28 GiB before the end; STW60 ≥ 0.9 in the last minutes; humongous regions ≥ 1,500 of 1,984 at the end; dump histogram `byte[]` ≥ 12 MB: ≥ 1,500 arrays (≥ 17.5 GiB), queued `Mutation`/`StorageProxy$4` ≥ 4,000, `LocalMutationRunnable$1` present, RTL arrays (`ClusteringBound[]` + `long[]`) 1.2–2.5 GiB |
| **D-C** | 1 | **no OOM** within W_CI | the same streams over 1,000 partitions are applied as offered at 15,872 MiB (backlog ≤ 3, live ≤ 0.52 GiB); a larger heap only adds room | entry 0/0; hot ≈ 16/s, blob ≈ 4/s applied, 0 timeouts after W+30; backlog ≤ 10; `r22.rt` `COMMITLOG_DIRTY` switches from ≈ W+150 s (recorded, harmless in C); STW60 ≤ 0.02; L1 live ≤ 1 GiB |

**Category prediction:** `yes` (D-T 3/3, D-C 0/1) with a minority risk of `no – survives` / `mixed` if the 8 GiB
commit-log cap flushes the hot table before the heap fills (the cap does not scale with the heap, so this risk is larger
than at 15,872 MiB).

## 5. Instruments (U independent of K)

Stage 2's set (case §2.6) unchanged: poller every 1 s (G1 pools, GC counts, `r22.rt`/`r22.blob` memtable size, switch
count and write count, MutationStage and NTR active/pending, hints, dropped mutations, write timeouts, commit-log size),
client CSVs per second and per response, GC log with humongous-region lines, L0/L1 class histograms, OOM lines, flush
reasons, the heap dump.

- **U (D3, the claimed holder):** backlog_blob(t) = blobs issued − `r22.blob` applied (poller); × 16 MiB regions.
  Physical check at failure: the dump's `byte[]` ≥ 12,000,000 B count and bytes, `int[]` ≥ 1 M (humongous-tail
  fillers), `Mutation`/`PartitionUpdate`/`StorageProxy$4`/`LocalMutationRunnable$1` counts (`hprofhist.py`, stage 2's).
  **K:** none exists for D3 (the nearest, native in-flight bytes, is released at the 2 s timeout).
- **Added here (no perturbation):** `dump file appeared at W+s` (1 s polling of the dump directory → OOM time ± 1 s;
  stage 2 had to read it from the GC-log gap); tmpfs free MiB in `rss.log` every 1 s; `jvm.py proc` at W start and W
  stop; `VM.flags` budget check.
- **Dump handling (V5):** the shipped `HeapDumpOnOutOfMemoryError` writes the dump to `/dev/shm/r22a/dump-<label>/`
  (stage 2's place, fast); after the JVM is gone `run.sh` runs `hprofhist.py` on it (nice 19, idle I/O, CPUs 0–3,
  before the next run starts) and **deletes it** (none kept; brief). The histogram is the class histogram at failure
  (Cassandra's printed histogram does not appear: the shipped `kill -9` runs first, stage 2 A1). A dump is used only if
  `stdout.txt` has `Heap dump file created [… bytes …]`.
- **Perturbation:** L0 (before W) and L1 (5 s after W, alive runs only) force full GCs outside W; nothing inside W.

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, from raw files and stage 2's `analyze.py` output (first rule that applies):
**INVALID** = DONE missing or `budget`/`nostart`/`fillfail`/`resources`/`othernode`/`busy`; `VM.flags` not
`MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; fill error or switch; for D-T: entry check at W+40 not
(active ≥ 30 and pending ≥ 100), or an `r22.rt` flush with Reason `MEMTABLE_LIMIT` (K₀ wrong).
**heap_OOM** = `java.lang.OutOfMemoryError: Java heap space` in `stdout.txt`/`system.log` and the node dead;
**OOM_other** = another `OutOfMemoryError` banner and dead; **hung** = the hung rule fired; **dead_other** = dead
without a banner; **protective_flush** = alive, an `r22.rt` flush with Reason `COMMITLOG_DIRTY` (a D-T run then stops 60 s
later, stage 2's rule); **service_loss** = alive, STW ≥ 90 % of some 60 s window of W; **none** = alive at the cap or a
storage stop. OOM time = the dump-file appearance, else the start of the last ≥ 10 s GC-log gap.

Category (brief): D-T heap_OOM 3/3 and D-C not OOM → **`yes`**; D-T 0/3 OOM, all none/protective_flush, D-C not OOM →
**`no – survives`**; 0/3 OOM with ≥ 1 service_loss → **`no – service loss only`**; anything else with ≥ 3 valid D-T and a
valid D-C → **`mixed / conditional`**; fewer → `incomplete`. A D-T run ended by the protective flush is reported as
"no OOM · protective flush at W+s (commit log 8 GiB)", with the backlog and heap it had reached.

## 7. Analysis scripts at freeze

Stage 2's `analyze.py`, `hprofhist.py`, `Poll.java`, `client.py` are byte-identical to the case folder's
(`harness/stage2-orig.sha256`). New: `verdict.py` (endpoint/category), `kat.py` (synthetic known answers for
`analyze.py` + `verdict.py`), `KAHprof.java` + `kat-hprof.sh` (a real JDK 11 dump with a known content), `excerpt.sh`.
Outputs: `run/kat-prefreeze.txt`, `run/kat-hprof-prefreeze.txt`, the instcheck `run/IC_pre/`.

### 7.1 Analysis scripts at freeze (2026-12-10 00:20 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` (stage 2, unchanged) | `dcff163c9451ea72bf418268a240a1e030087bf135bf2ef3292a54e435c4f241` | `kat.py` synthetic T run alive 1,800 s with hot applied 2/s, blob applied 0.5/s, blobs issued 4/s; NA rows (`-1`) every 7 s; no GC log | μ_h 2.0, blob applies 0.5, backlog peak 6,300 (= 1,800 × 3.5); NA rows skipped; no crash without GC log | 2.0 / 0.5 / 6,300 ✓; NA and no-GC fixtures → `none`, rc 0 ✓ |
| `verdict.py` (new) | `d5f79580a248f1b8e7a76382a0b33f7f0f786a2d9b7950dd824bc61cd3079b10` | 19 synthetic runs: heap OOM with dump line (W+480) / heap OOM without dump line (last GC gap at W+470.5) / alive 1,800 s / `COMMITLOG_DIRTY` switch / 60 × 950 ms Full GC (STW60 0.955) / entry 3/0 / 15,872 MiB flags / `MEMTABLE_LIMIT` / fill switch / VM-limit banner / dead without banner / hung / NA rows / no GC log / no DONE / DONE `budget` / C alive / C with `COMMITLOG_DIRTY` / C storage stop | heap_OOM 480 / heap_OOM 470.5 / none / protective_flush / service_loss / INVALID ×4 / OOM_other 400 / dead_other / hung / none / none / INVALID / INVALID / none / protective_flush / none | 19/19 ✓ |
| `verdict.py category` | same | 3 OOM + C alive / alive, flush, alive + C / alive, SL, flush + C / 1 OOM + 2 alive + C / no C (×2) / an INVALID D-T / 3 OOM + C OOM | yes / no – survives / no – service loss only / mixed / incomplete ×3 / mixed | 8/8 ✓ (`run/kat-prefreeze.txt`, node; same 27/27 locally `run/kat-prefreeze-local.txt`) |
| `hprofhist.py` (stage 2, unchanged) | `7a20c469842f4fad2d5511597cf9e70454f56b2b98b39cbc9c71fc3f8daefbc6` | real JDK 11 dump of `KAHprof.java` (20 × `byte[12582912]`, 6 × `int[1500000]`, G1 16 MiB regions, heap OOM at 512 MiB); a 300 kB truncated copy | `byte[] >= 12,000,000 B: 20 arrays, 240.0 MiB`; `int[] >= 1 M` 26–30 (6 held + one humongous-tail filler per 12 MiB region + other G1 fillers); truncated: not the full answer | 20 / 240.0 MiB ✓; int[] 28 ✓; truncated rc 0 with 0 arrays (so a dump is used only after `Heap dump file created`) ✓ (`run/kat-hprof-prefreeze.txt`) |
| real instcheck `IC_pre` (default budget, T shape, W = 60 s; not a reading) | — | `excerpt.sh IC_pre T` → `analyze.py` + `verdict.py` | valid; flags 31,744 / 15,872 MiB; fill to K₀ without switch; entry passed; alive | valid, `none` (alive at 60 s); `MaxHeapSize` 33,285,996,544, `MaxDirectMemorySize` 16,642,998,272, `ParallelGCThreads`/`ConcGCThreads` 32; F 2,461,000 tombstones, K 1,252,680,153 B (509.0 B each), 197 s, no switch; entry **32 / 648**; μ_h 1.73/s, blob applies 0.58/s, λ_h 15.7/s, backlog 199 blobs at W+60 (slope 53.5 MiB/s of regions); STW60 0.06; humongous regions max 1,572 during F (RTL copy garbage), RssAnon 33,229 MiB at W start (`run/IC_pre/`) |

Fixes before the freeze (no reading existed): `verdict.py`'s fallback OOM time took the **first** ≥ 10 s GC gap (an
idle early gap at 31 GiB would be mistaken for the dump); now the **last** (fixture `T_oom_gcgap`). `kat-hprof.sh`
expected exactly 6 `int[]` ≥ 1 M; the real dump showed 28 (G1 humongous-tail fillers, as stage 2 A1 noted): expectation
changed to 26–30. The instcheck ran `run.sh` with a 3-column `rss.log` (tmpfs free appended), which `analyze.py`
silently skipped (RssAnon max `null`); tmpfs free now goes to a separate `shm.log`, `rss.log` is stage 2's 2-column
format again. Frozen harness hashes (node copies identical): `run.sh` `d23941aa3b17…52dc`, `seq.sh` `e0fbe9b1e795…4d78`,
`excerpt.sh` `22a08ac372b8…6866`, `kat.py` `babf8e1eda4d…3b10`, `kat-hprof.sh` `16b312822f96…48dd`, `KAHprof.java`
`94e975625de7…a38d12`, `client.py` `64729edac9b2…8128` (= stage 2), `Poll.java` `6717d86bc773…a347` (= stage 2).
measure-lib `jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993c…78ee`, `systems.json` `1c1b295a…f6f5`.

**Instcheck vs §4:** μ_h 1.73/s and blob applies 0.58/s at W+60 sit at the central values; the predictions were not
changed after it. Run plan: `seq.sh <deadline 05:00 EST> "D-T-1 default T" "D-T-2 default T" "D-T-3 default T"`, then
W_CI computed by §3.1–3.2 from the three D-T times and `run.sh D-C-1 default C <W_CI>`.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
