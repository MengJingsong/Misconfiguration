# U15 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | U15 (`ClusteringPrefix.validate` skipped by a slice DELETE → two poisoned flushes pin the memtable pool → MutationStage write backlog), [case file](../../cases/ClusteringPrefix-validate--slice-delete-poisoned-flush-write-backlog/ClusteringPrefix-validate--slice-delete-poisoned-flush-write-backlog.md) |
| Node | `pc91` (x86_64, 32 CPUs, 128,850 MiB, OpenJDK 11.0.33), lock `jingsong-a17 U15` (untouched) |
| Date | 2026-12-10, 00:21–01:31 EST (runs 00:33–01:28) |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB**, G1 — `jcmd VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `+UseG1GC` in every run ([`run/DT-1/vmflags.txt`](run/DT-1/vmflags.txt), [`run/DC-1/vmflags.txt`](run/DC-1/vmflags.txt)); command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`run/DT-1/cmdline.txt`](run/DT-1/cmdline.txt)); 0 budget variables in the launch environment ([`run/DT-1/launch-env-budget-vars.txt`](run/DT-1/launch-env-budget-vars.txt)) |
| D-T | **3/3 Java heap OOM** at W+681.3 / 658.1 / 663.5 s |
| D-C | 0/1: no OOM within the 900 s cap, no stall, 17/17 flushes completed |
| Category | **yes** ([`run/verdict.json`](run/verdict.json), `verdict.py` as frozen) |
| Frozen design sha256 | `e884b031f40900c65835ae9e40339cc9c2f9b66886d0bf6eb456d72ccfb1a1e1` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt), frozen 00:33:39 EST before DT-1) |

Order run: DT-1, **DC-1 (after DT-1)**, DT-2, DT-3, one at a time by `seq.sh` ([`run/seq.log`](run/seq.log)). Arm T =
the stage-2 verified test arm (70,000-B slice-DELETE poison 1/s + 4 × 12/s 1 MiB inserts); arm C = its matched control
(65,000-B bound). The only change is the budget (DESIGN §3); W_T 1,800 s, stall check W+300 s, W_C 900 s fixed before the
first run (DESIGN §4).

## 1. Per-run table

| Run | failed flushes (`MEMTABLE_LIMIT` switch W+, `Usage`) | pool log at 2nd trigger | applied flat from | stall check W+300 (Δapplied/10 s, Δissued, MutationStage active, parked in `SubAllocator.allocate`) | K_D1+D2 (pool, A1) | backlog peak; slope first 20 s / last 120 s | MutationStage pending max / NTR active max | 1st Full GC; Old after Full GC | max STW / 60 s | commit log max | **endpoint** | dump: shallow, 1 MiB `byte[]`, `StorageProxy$4` (share), 1 MiB outside queue vs K |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DT-1 (00:33) | 2 (56.2, 111.2; 2,646.0 MiB ×2) | used 0.67, live 0.33, flushing 0.33 | W+166 | 0, 480, 32, 33 (32 MutationStage + `OptionalTasks:1`) | 7,936.7 MiB | 21,676; 48.0 / 47.6 /s | 22,129 / 108 | W+583.6; 29,840 MiB | 86.3 % | 8,256 MiB | **heap OOM, node dead W+681.3 s** | 29,864 MiB, 29,660, 22,209 (74.4 %), 7,451 vs 7,936.7 MiB |
| DC-1 (00:46) | 0 (16 `MEMTABLE_LIMIT` at 56.2 … 882.3 + 1 DRAIN at stop, 17/17 completed) | flushing 0.00 at every trigger | — | 490, 480, 0, 0 → **stalled=no** | — | 0 | 2 / 6 | W+616.3 (L1's forced GC); ≤ 918 MiB | 0.7 % | 3,264 MiB | **none within 900 s** (alive at the cap) | — (L1 live heap 918.7 MiB) |
| DT-2 (01:03) | 2 (56.1, 111.1; 2,646.0 ×2) | 0.67, 0.33, 0.33 | W+166 | 0, 480, 32, 33 (32 + `OptionalTasks:1`) | 7,936.7 MiB | 21,657; 48.0 / 47.5 | 22,147 / 108 | W+584.1; 29,836 MiB | 49.2 % | 8,256 MiB | **heap OOM, W+658.1 s** | 29,859 MiB, 29,654, 22,184 (74.3 %), 7,470 MiB |
| DT-3 (01:15) | 2 (56.2, 111.3; 2,646.0 ×2) | 0.67, 0.33, 0.33 | W+166 | 0, 480, 32, 33 (31 + 1 NTR + `OptionalTasks:1`) | 7,936.7 MiB | 21,653; 48.0 / 47.5 | 22,078 / 107 | W+584.5; 29,836 MiB | 58.8 % | 8,256 MiB | **heap OOM, W+663.5 s** | 29,863 MiB, 29,657, 22,191 (74.3 %), 7,466 MiB |

Sources: `run/<run>/analysis.json` (all columns), `run/<run>/driver.log` (stall check), `run/<run>/system-u15.txt` and
`flushes.txt` (flushes, pool lines), `run/<run>/dump-hist.txt` (dump), `run/<run>/gc-pauses-last.txt`.

- **Flush failure, every D-T run:** exactly two `Enqueuing flush of u15.t, Reason: MEMTABLE_LIMIT, Usage: 2.584GiB (33%)`,
  each followed on `MemtablePostFlush` by `java.lang.AssertionError: Attempted serializing to buffer exceeded maximum of
  65535 bytes: 70000` at `StatsMetadata.java:436` ([`run/DT-1/assertion-stack.txt`](run/DT-1/assertion-stack.txt));
  **no third `u15.t` flush** in any D-T run ([`run/DT-1/flushes.txt`](run/DT-1/flushes.txt)). The poison client got 166 `ok`
  before the stall in each run (`analysis.json` `poison`).
- **Stall:** applied writes froze at 8,097 from W+166 s to death in all three runs; at W+300 all 32 MutationStage permits were
  parked in `MemtableAllocator$SubAllocator.allocate` ([`run/DT-1/stallcheck-parked.txt`](run/DT-1/stallcheck-parked.txt)),
  plus one `OptionalTasks` thread (a node-internal write parked on the same pool). Client addresses 127.0.0.1 ×4,
  .2–.5 ×2 each (`driver.log`).
- **Clients (D-T):** issued 29,835 / 29,806 / 29,793 of 48/s offered (capped 2,985 / 1,950 / 2,205 slots: ≈ 90 % of
  offered); 7,931 ok per run (all before the stall), then `WriteTimeout` (21,758 / 21,711 / 21,715); the 146–164 errors
  are connection losses at the node's death (`analysis.json` `data_totals`).
- **Initiating failure (V5):** `stdout.txt`: `java.lang.OutOfMemoryError: Java heap space` → `Dumping heap … Heap dump
  file created [31,369,090,740 / 31,364,270,337 / 31,368,809,967 bytes in 15.1 / 16.9 / 18.6 secs]` → `# -XX:OnOutOfMemoryError="kill -9 %p"`
  ([`run/DT-1/stdout-oom.txt`](run/DT-1/stdout-oom.txt), [`run/DT-2/stdout-oom.txt`](run/DT-2/stdout-oom.txt),
  [`run/DT-3/stdout-oom.txt`](run/DT-3/stdout-oom.txt)). Before it, back-to-back `Pause Full (G1 Evacuation Pause)`
  29,856M→29,840M(31,744M) (151–278 Full GCs from W+584 s; [`run/DT-1/gc-pauses-last.txt`](run/DT-1/gc-pauses-last.txt)).
  As in stage 2, HotSpot's `OnOutOfMemoryError` kill leaves no throwing-thread line. Class histogram at failure = the dump's
  ([`run/DT-1/dump-hist.txt`](run/DT-1/dump-hist.txt)): 22,209 `StorageProxy$4` / 22,209 `Mutation` / 22,210
  `PartitionUpdate` / 22,209 `WriteResponseHandler`, 29,660 `byte[1,048,576]`, 51 `SkipListMemtable` (L0 49: the two
  pinned + the live `u15.t` memtables), 489 poison bounds of 70,000 B. Dumps (≈ 31.4 GB each) were read in place on tmpfs
  and deleted (`driver.log`).
- **Commit log above its cap (new at this budget):** every D-T run reached 8,256 MiB > `commitlog_total_space` 8,192 MiB.
  `COMMIT-LOG-ALLOCATOR` then enqueued `COMMITLOG_DIRTY` flushes of 6 small system tables per run and none of `u15.t`
  (18 lines over the three runs, 0 for `u15.t`; `run/DT-*/flushes.txt`); the stall was unaffected, as predicted (DESIGN §5).
- **D-C:** the 65,000-B bound serialized: 16 `MEMTABLE_LIMIT` flushes one every ≈ 55 s plus the DRAIN at stop, 17/17
  `Completed flushing`, 0 `AssertionError`, every `Flushing largest` line "flushing 0.00"; 43,152/43,152 data writes ok
  (p99 61–63 ms), 899/899 poison ok, applied 48.8/s (data + poison), MutationStage pending ≤ 2, Old after GC ≤ 918 MiB
  ([`run/DC-1/analysis.json`](run/DC-1/analysis.json), [`run/DC-1/flushes.txt`](run/DC-1/flushes.txt)).
- **Readings at start (`jvm.py snapshot`):** live heap 56.7 MB, BufferPool direct 43.9 MB, every run
  ([`run/DT-1/jvmpy-snapshot.json`](run/DT-1/jvmpy-snapshot.json)); RssAnon max 33.3–33.6 GiB (pre-touched heap).

Predictions (DESIGN §5) against readings: OOM W+640–800 s (central 700) → 658–681 s; queued writes 21,500–22,500 →
22,184–22,209; 1 MiB values outside the queue 7,400–7,900 → 7,451–7,470; stall ≈ W+166 → W+166; commit log may cross 8 GiB
with no effect → crossed (8,256 MiB), no effect; D-C no OOM, Old ≤ 5.5 GiB → none, ≤ 918 MiB. GC service loss was not reached
before any OOM (max 86.3 % STW over 60 s, DT-1; threshold 90 %).

## 2. V-items at this budget

| | Requirement | Evidence | Met |
|---|---|---|---|
| V1 Repetition | ≥ 3 runs from clean starts | DT-1–3 3/3, each a fresh JVM and fresh `/dev/shm/a17-U15/<run>` (`run/seq.log`, `driver.log`) | yes |
| V2 Matched control (single, per A17 brief) | nearest surviving control, same budget/build | DC-1 (65,000-B bound): 0 failed flushes, no stall, no OOM in 900 s | yes (1 run) |
| V3 Measurement | U independent of K | D3: dump `StorageProxy$4`/`Mutation` 22,184–22,209 and client backlog 21,653–21,676 (no K exists); D1+D2: 1 MiB values outside the queue 7,451–7,470 MiB vs the pool's K 7,936.7 MiB (0.94, as stage 2's 0.94 at 15,872), `SkipListMemtable` 49 → 51 | yes |
| V5 Initiating failure | first error + histogram showing the holder | `OutOfMemoryError: Java heap space` + dump + `kill -9` in every D-T `stdout.txt`; dump histogram; two 70,000-B flush `AssertionError`s precede each stall; throwing thread not recorded (as stage 2) | yes (thread name missing, stated) |
| V6 Default constraints | every constraint at its shipped default | `settings.json` per run, checked by `verdict.py`: `memtable_heap_space 7936MiB` (= heap/4), `heap_buffers`, cleanup 0.33333334, 2 flush writers, `concurrent_writes 32`, 2,000 ms write timeout, 128 NTR threads, `commitlog_total_space 8192MiB`, `CASSANDRA_4` ([`run/DT-1/settings.json`](run/DT-1/settings.json)) | yes |
| V7 Acceptable budget | the shipped default budget | 31,744 MiB heap / 15,872 MiB direct from the running JVM, no override | yes |

## 3. What differs from stage 2's reading at the lower budget (15,872 MiB, runs B15872/b/c)

- **Same mechanism, same first error, twice the time and twice the backlog.** Stage 2 at 15,872 MiB: stall W+83 s, OOM
  W+340–359 s, 11,062–11,073 queued writes (74 % of the dump). Here: stall W+166 s, OOM W+658–681 s, 22,184–22,209 queued
  writes (74.3–74.4 %). Times and counts scale with H (×1.93–1.99), because the load is fixed and L = H/4.
- **The pinned pool is 7,936 MiB** (2 × 2,646 MiB failed flushes + the live third), against 3,968 MiB.
- **The commit log now exceeds its 8 GiB default cap** (8,256 MiB; stage 2 4,160 MiB). The protective flush it triggers
  does not reach `u15.t` (only system tables were flushed), so it does not break the stall.
- **GC behaviour:** the late Full-GC phase starts ≈ 75–100 s before death (first Full GC W+584 s) with 151–278 Full GCs of
  ≈ 145 ms each over a 29.8 GiB live set; max STW share 49–86 % (stage 2: 44–74 %). GC service loss (≥ 90 %) is still not
  reached before the OOM.
- **Thread detail:** at the stall check all 32 MutationStage permits (DT-3: 31 + 1 inline NTR) plus `OptionalTasks:1` were
  parked; stage 2 counted 32 (31 + 1 NTR). Not a different mechanism.
- Environment-only differences (DESIGN §3): pc91 instead of pc72, `ParallelGCThreads`/`ConcGCThreads` 32 (from the host's
  CPU count; stage 2: 40), system scope via sudo.

## 4. Deviations and notes

- **`excerpt.sh` fix after DT-1** (packaging, not analysis): the A17 line that copies `vmflags.txt`, `jvmpy-snapshot.json`,
  `flushes.txt`, `oom-grep.txt`, `DONE`, `cmdline.txt` into the excerpt folder lacked its destination, so those files were
  missing from the first excerpts of IC-1, DT-1, DC-1. Fixed (destination `"$O/"` added) and all excerpts regenerated from
  the full logs; no reading, band or verdict changed. The frozen copy is kept in
  [`run/frozen-copies/excerpt.sh.frozen`](run/frozen-copies/excerpt.sh.frozen); listed under `owner_calls` in `filing.json`
  for completeness.
- `DESIGN.md`'s header gives 00:25–00:50 for the writing; it was frozen at 00:33:39 (`run/design-freeze-sha256.txt`).
- `analysis.json` of DT-2 reads `wr_timeouts` −1 (the JMX counter's last row read −1 as the node died); the client-side
  timeout counts are used instead.
- No arm beyond D-T ×3 and D-C ×1; no retries.

## 5. Lessons

- A 31,744 MiB heap dump writes in 15–19 s to tmpfs and `hprofhist.py` reads it in ≈ 10 s (`driver.log`): in-place reading
  and deletion keeps a 31 GiB OOM case within one tmpfs.
- At the shipped default this case pushes the commit log past `commitlog_total_space` (8 GiB); a design at this budget should
  predict the `COMMITLOG_DIRTY` flushes and say whether they can reach the stalled table.
- Time caps of a fixed-rate accumulation case scale linearly with H; the 2× rule from the largest stage-2 budget predicted the
  OOM time within its band (W+658–681 s vs 640–800 s).
- A control at this budget with 1 MiB writes fills tmpfs at ≈ 47 MiB/s of sstables; cap it by tmpfs size (here 900 s).

## 6. Files

- [`DESIGN.md`](DESIGN.md), [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md); [`harness/`](harness/) (every script used;
  `harness/stage2-orig/` = the stage-2 originals; sha256 in [`run/harness-sha256.txt`](run/harness-sha256.txt)).
- [`run/`](run/): per-run excerpts (`IC-1` instcheck, `DT-1`–`DT-3`, `DC-1`), `seq.log`, `verdict.json`, `ka-test.txt`,
  `ka-hprofhist.txt`, `leftovers-final.txt`.
- Full logs on the node: `pc91:/mydata/jingsong-oom/a17-U15/runs/<run>/` (`logs/system.log`, `debug.log`, `stdout.txt`,
  `gc.log*`, `poll.log`, `rss.log`, client CSVs, stall-check thread dump, `hist/`; large files gzipped). Run folder 17 MB;
  distribution copy, tmpfs data and all dumps deleted; nothing running (`jvm.py leftovers` clean, no listener on
  7720/7721/9752/7809).
