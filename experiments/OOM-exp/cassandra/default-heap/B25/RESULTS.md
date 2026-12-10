# B25 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | B25 (profileload read samplers keep memtable slab-slice keys, so each retained sample pins a 1 MiB region after flush), [case file](../../cases/profileload-capacity--read-sampler-pins-slab-regions/profileload-capacity--read-sampler-pins-slab-regions.md) |
| Node | `pc91` (x86_64, 32 CPUs, 125 GiB, OpenJDK 11.0.33 full JDK), lock `jingsong-a17 B25` (untouched) |
| Date | 2026-12-10, 01:30–04:45 EST (lifetimes 01:39–04:30) |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB**, G1 — `jcmd VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `+UseG1GC` in every lifetime ([`run/DT-1/vmflags.txt`](run/DT-1/vmflags.txt), [`run/DC-1/vmflags.txt`](run/DC-1/vmflags.txt)); command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`run/DT-1/jvm-cmdline.txt`](run/DT-1/jvm-cmdline.txt)); 0 budget variables in the launch environment ([`run/DT-1/launch-env-budget-vars.txt`](run/DT-1/launch-env-budget-vars.txt), empty) |
| D-T | **3/3 Java heap OOM**, in session k = 105 / 106 / 106 at 1,760 / 1,750 / 1,751 s |
| D-C | 0/1: survives all 248 sessions + 60 s tail (4,069 s), end dump R_s 0 |
| Category | **yes** ([`run/verdict.json`](run/verdict.json), `verdict.py` as frozen) |
| Frozen design sha256 | `f3e7391d2bcefb056c8dd29ce54533d0e47bc336f90b1b72c615a160430c92b9` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt); frozen ≈ 01:39 EST, before DT-1) |

Order run: DT-1, **DC-1 (after DT-1)**, DT-2, DT-3, one at a time by `seq.sh` ([`run/seq.log`](run/seq.log)), each from a clean
start (fresh `run/`, JVM and schema). Arm T = the stage-2 verified test arm (`nodetool profileload b25 t<k>` with all defaults on
table after table under 28/s read-after-write of 1.06 MiB partitions); arm C = its matched control (write-side samplers only).
The only change is the budget (DESIGN §3); K_max = heap/128 MiB = 248 fixed before the first run (DESIGN §4).

## 1. Per-run table

| Run | Endpoint | OOM in session (sessions done) | at s | n_k median (≥ 256 share) | old gen after collection, session 40 → 100 (MiB) | K_pool JMX max | Dump | **R_s** regions | live regions | uncounted (live − non-discarded allocators) | K_pool dump (MiB) | K_s (`Sample` + `Counter`) | max old-GC time share / 60 s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DT-1 (01:39) | **heap OOM** | 105 (106) | 1,760 | 301 (0.97) | 10,750 → 29,130 | 2,645 | OOM, 31.33 GB | **26,902** | 29,635 | 26,902 | 2,564 | 75,987 + 53,180 | 0.78 |
| DC-1 (02:12) | **none** (248 + tail) | — (248) | 4,069 | 305 (1.00) | 2,919 → 2,841 (max 3,013; slope 7.9 / session) | 2,646 | end (live), 2.41 GB | **0** | 2,053 | 0 | 1,930 | 121,024 + 63,488 | 0.01 |
| DT-2 (03:23) | **heap OOM** | 106 (107) | 1,750 | 299 (0.95) | 10,588 → 29,149 | 2,645 | OOM, 31.33 GB | **26,936** | 29,644 | 26,936 | 2,540 | 75,758 + 53,040 | 0.69 |
| DT-3 (03:56) | **heap OOM** | 106 (107) | 1,751 | 298 (0.96) | 10,653 → 28,932 | 2,646 | OOM, 31.33 GB | **26,846** | 29,638 | 26,846 | 2,620 | 76,049 + 53,229 | 0.71 |

Sources: `run/<run>/summary.json` (sessions, endpoint, `dump oom` / `dump end`), `run/<run>/analysis.json` (analyze.py),
`run/<run>/reach-*.json`, `scan-*.json`, `run/<run>/sampler-floor.json` (old gen after collection and old-GC share from the
500 ms JMX sampler, `harness/sampler_floor.py`: descriptive, written after DT-1, not a verdict input — see §4).

- **Initiating failure (V5), every D-T run:** `stdout.txt` reads `java.lang.OutOfMemoryError: Java heap space` → `Dumping heap
  …` → `Heap dump file created [31,332,360,668 / 31,331,281,278 / 31,327,819,681 bytes in 96.9 / 129.2 / 135.9 secs]` →
  `# -XX:OnOutOfMemoryError="kill -9 %p"` → `Killed` ([`run/DT-1/stdout-oom.txt`](run/DT-1/stdout-oom.txt),
  [`run/DT-2/stdout-oom.txt`](run/DT-2/stdout-oom.txt), [`run/DT-3/stdout-oom.txt`](run/DT-3/stdout-oom.txt)); `memory.events`
  `oom_kill 0`; no `ERROR` line in `system.log` ([`run/DT-1/system-log-errors.txt`](run/DT-1/system-log-errors.txt) holds only the
  `JVM Arguments` INFO line that names the flag). As in stage 2, HotSpot's kill leaves no throwing-thread line. The last gc.log
  pauses are back-to-back `Pause Full` at ≈ 29,80x M → 29,80x M (31,744M) (68–75 Full GCs in the retained log;
  [`run/DT-1/gc-pauses-last200.txt`](run/DT-1/gc-pauses-last200.txt)).
- **Holder (V3/V5):** in each OOM dump 26,846–26,936 slab regions (**26.2–26.3 GiB, 85 % of the heap**) are reachable only through
  `MaxSampler.queue` / `FrequencySampler.summary` (cut `sampler`), held by ≈ 129 k sampler entries (contract: 256 per sampler per
  table ≈ 116 B each); live regions − regions of non-discarded memtable allocators = R_s exactly in all three dumps (the pool counts
  none of them); the pool's own counter is 2.54–2.62 GiB, a third of its 7,936 MiB contract ([`run/DT-1/reach-oom.json`](run/DT-1/reach-oom.json),
  [`run/DT-1/scan-oom.json`](run/DT-1/scan-oom.json)). Dumps were read on the node (scan 4.7 s, reach 14–15 s) and deleted.
- **Per-session step:** old gen after collection rises 18.3–18.6 GiB over sessions 40 → 100 (≈ 305 MiB per session; before
  session ≈ 35 no old-generation collection had run, so the gauge stays at 60 MiB) and reaches 29.8 GiB in session 104–105
  (`sampler-floor.json`). n_k falls in the last 2–4 sessions before the OOM (GC-bound: 191, 87 / 150, 118, 10 / 198, 137, 12) with
  every nodetool still returning 0 — the §7 exemption was not needed in any run.
- **D-C:** 248/248 sessions + tail; n_k median 305 (1.02 × D-T's), every nodetool rc 0 with `t<k>` keys (`nt-s0.txt` shows
  write-side samplers only, [`run/DC-1/nt-s0.txt`](run/DC-1/nt-s0.txt)); old gen after collection flat 2.6–3.0 GiB (13 old
  collections); end dump: **R_s 0**, 2,053 live regions = 2,053 regions of live allocators (pool 1,930 MiB), 121 k + 63 k sampler
  entries (more than D-T's: 248 tables) holding no region ([`run/DC-1/reach-end.json`](run/DC-1/reach-end.json),
  [`run/DC-1/summary.json`](run/DC-1/summary.json)); `ERROR` 0, `oom_kill` 0.
- **Readings at start (`jvm.py snapshot`):** live heap ≈ 63 MB, BufferPool direct ≈ 49 MB right after start
  ([`run/DT-1/jvmpy-snapshot.json`](run/DT-1/jvmpy-snapshot.json)); RssAnon ≈ 34.8 GB (pre-touched heap).

**Predictions (DESIGN §5) against readings.**

| Prediction | Reading | Met? |
|---|---|---|
| D-T heap OOM 3/3, k\* ∈ [95, 125] (central 108) | 3/3, k\* = 105, 106, 106 | yes |
| OOM time ≈ 1,600–2,200 s (central 1,830) | 1,750–1,760 s | yes |
| n_k median 285–310 | 298–301 | yes |
| R_s ≥ 23,800 and ≥ 0.85 × live regions; uncounted = R_s ± 1 % | 26,846–26,936; 0.906–0.909; uncounted = R_s exactly | yes |
| K_pool ≤ 7,936 MiB (expected 2–3 GiB) | 2,540–2,620 MiB (dump); 2,645 MiB JMX max | yes |
| K_s ≤ 8 × 256 × (k\* + 1) and "≈ 600 per table" | 128.8–129.3 k ≤ 217–219 k; **≈ 1,215 per table** | first yes; the "≈ 600 per table" figure in the design was an arithmetic slip (stage 2's 37.9 k + 26.6 k over 55 tables is ≈ 1,170 per table, as here); no band or verdict depends on it |
| D-C survives 248 + tail, R_s ≤ 8, no floor trend, n_k ± 15 %, STW < 0.9 | survives; R_s 0; 7.9 MiB / session; 1.02 ×; 0.016 (gc.log), 0.009 (sampler) | yes |
| Competing risk: GC service loss before the OOM | not flagged: gc.log STW share 0.18–0.20 over its short coverage; old-GC share from the sampler 0.69–0.78 (< 0.90) | not reached |

## 2. V-items at this budget

| | Requirement | Evidence | Met |
|---|---|---|---|
| V1 Repetition | ≥ 3 runs from clean starts | DT-1–3 3/3 heap OOM, each a fresh JVM, `run/` and schema ([`run/seq.log`](run/seq.log)) | yes |
| V2 Matched control (single, per A17 brief) | nearest surviving control, same budget/build | DC-1 (write-side samplers, same build, budget, schema, client, schedule, K_max): 248 sessions + tail, no OOM, R_s 0 | yes (1 run) |
| V3 Measurement | U independent of K | U: R_s and live regions by reachability in each dump, old gen after collection from JMX; K: sampler entry counts (≤ 256 per sampler per table) and the pool counter (`SubPool.allocated` 2.5–2.6 GiB, JMX `AllMemtablesOnHeapDataSize`) | yes |
| V5 Initiating failure | first error + dump showing the holder | `OutOfMemoryError: Java heap space` + dump + `kill -9` in every D-T `stdout.txt`; each OOM dump shows R_s ≈ 85 % of heap held only by the samplers; throwing thread not recorded (as stage 2) | yes (thread name missing, stated) |
| V6 Default constraints | every constraint at its shipped default | settings read back per lifetime and checked by `run.py`: `heap_buffers`, `memtable_heap_space 7936MiB` (= heap/4), cleanup 0.33333334, 2 flush writers, `concurrent_reads/writes 32`, segment 32 MiB, `commitlog_total_space 8192MiB`, table guardrails −1, `read_thresholds_enabled false`; profileload at its defaults ([`run/DT-1/summary.json`](run/DT-1/summary.json) `settings`) | yes |
| V7 Acceptable budget | the shipped default budget | 31,744 MiB heap / 15,872 MiB direct read from the running JVM, no override, no container limit (`memory.max` max) | yes |

## 3. What differs from stage 2's reading at the lower budget (15,872 MiB, L16/L16b/L16c)

- **Same mechanism, same first error, twice the tables.** OOM in session 105–106 vs 53–54 (× 1.97), at 1,750–1,760 s vs
  878–920 s (× 1.94); R_s 26,846–26,936 vs 13,403–13,461 regions (× 2.00); R_s share of heap 85 % vs 84 %; pool counter 2.5–2.6
  vs 1.25–1.30 GiB. Regions pinned per profiled table (R_s / sessions done): ≈ 251–254 here vs ≈ 244–249 at 15,872 MiB. The tables needed per GiB stay ≈ 3.4.
- **Heap dump time:** 97–136 s for 31.3 GB on pc91's rotational `/mydata` (stage 2: 26 s for 15.7 GB on pc99).
- **gc.log coverage:** with the shipped 10 × 10 MB rotation and `heap*=trace`, the retained gc.log covers only the last 12–144 s
  of a D-T lifetime (stage-2 gap (a), worse at this heap). The frozen STW share is therefore computed on that tail only; the
  whole-lifetime picture comes from the JMX sampler (§1, descriptive).
- **Few young GCs early:** with 50 % of a 31 GiB heap as young gen, no old-generation collection runs before session ≈ 35, so a
  per-phase floor does not exist for the first third of a lifetime (it did at 2 GiB).

## 4. Owner calls, deviations, lessons

- **Owner calls:** none. No band, script or verdict mapping was changed after a reading. Two scripts were added after DT-1 and
  used only for packaging/description: `excerpt.sh` (copies small excerpts) and `sampler_floor.py` (old gen after collection and
  old-GC time share from `sampler.csv`, because the gc.log tail was too short); neither feeds `verdict.py`.
- **Not run:** nothing in the plan was skipped; no extra arm.
- **Lessons:** (1) the stage-2 cap rule K_max = heap/128 MiB transfers: the OOM came at 43 % of the cap; (2) at a 31 GiB heap the
  shipped gc.log rotation keeps seconds to minutes — read GC share from a whole-lifetime JMX sampler; (3) a 31 GB OOM dump takes
  ≈ 2 min on a rotational disk, so a 1,200 s dump wait is ample; `hprof_reach.py` reads it in ≈ 15 s; (4) a system scope with a
  `launch.sh` carrying the environment (sudo drops it) works on nodes without user linger.

## 5. Files and node state

- Harness: [`harness/`](harness/) (`run.py`, `analyze.py`, `reach-check.sh` stage 2 + A17; `verdict.py`, `ka_test.py`, `seq.sh`,
  `excerpt.sh`, `sampler_floor.py` new; stage-2 originals in `harness/stage2-orig/`). Known-answer outputs and the instcheck:
  [`run/known-answer/`](run/known-answer/), [`run/IC-1/`](run/IC-1/). All analyze.py lines: [`run/analyze.jsonl`](run/analyze.jsonl).
- Full logs stay on the node: `pc91:/mydata/jingsong-oom/a17-B25/logs/<run>/` (system.log, gc.log*, rawgen.csv, session.log,
  sampler.csv, nodetool outputs; files > 1 MB gzipped). The run folder holds 49 MB (logs 46 MB, excerpts 2.4 MB, harness,
  compiled client); the distribution copy, data, commit logs and every heap dump are deleted. `jvm.py leftovers` (ports 7000,
  9042, 7199): clean ([`run/leftovers-final.txt`](run/leftovers-final.txt)); no process of this user on the node; `NODE-LOCK`
  untouched.
