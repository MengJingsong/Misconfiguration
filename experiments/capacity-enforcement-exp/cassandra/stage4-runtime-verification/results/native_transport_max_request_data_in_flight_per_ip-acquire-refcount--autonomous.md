# native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous — stage-4 results  <!-- file: results/native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous.md -->

> **Case:** [`native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous`](../../stage3-ai-deep-read/cases/native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous.md) (extension set, order 70, band A)
>
> **Status:** **Verdict filed 2026-11-29 (outside the repo) — unit Confirmed, cluster Confirmed — caps only on some paths (bypass)** (estimate negative); run 1 + self-check; no run 2
>
> **Outcome class:** **false negative** — stage-3 estimate `negative` against the stage-4 effect `caps only on some paths (bypass)`, which the README counts as `caps` ([definition](../../../stage4-runtime-verification/README.md#outcome-class)); the file's own claim was **Confirmed** at both tiers. Mapping fixed before any reading (S4-A10). See §8 "Overrule point".
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Drafted outside the repository (`~/writeup-ext/out/o70/results.md`) by a fresh stage-4 session working as Jingsong on
2026-11-29 (local; UTC 2026-11-30). Earlier attempts (2026-11-24, 2026-11-25) were interrupted; their node folder was moved
to `/mydata/jingsong-cass-s4/o70-partial-2026-11-25/` (its 469 MB source copy deleted, logs kept) and their local drafts
are in `~/writeup-ext/out/o70/partial-2026-11-25/`. **None of their readings were opened or used**: only their harness code and
their pre-reading amendment text (written before their run 1) were reused, after a fresh check.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | repository commit `20a31663b` holds the case file as filed (sha256 `6e62dd56885b035d0d41ff9d97e81ff57bd045cb9dbb207cab4e243d5b2067d6`, matching `_INDEX.md`). After the audit's amendments S4-A1…S4-A10 (all dated 2026-11-29, before any reading): **sha256 `3550c593f62dd850f3464e288f9ed67c4efda451e4a8bb7446498459601f6b8a`**, frozen 2026-11-30T01:28:22Z; prediction/conclusion extract sha256 `a924704ba2d82cfeb0b080a049740639ecedb332fcd8b6b123e6ecb47a5d1948` (`harness/frozen-sha256.txt`, `harness/freeze-pred-original.txt`, copy `harness/case-amended-frozen.md`). The cluster tier ran on this version. **After runbook fix S4-A11** (defect D1, B2e step 3 only; B2f/B2g/B3f/B3g unchanged): sha256 **`266f8926e836ac46f4274652ebb7be7aae3d7a4d37aebb7fa3b402be9fdf47eb`** (2026-11-30T01:50:43Z; extract `33990d7303b5dc114779d6824029011144094e590ca87dffae97abf503ad8c3e`, `harness/freeze-pred-after-A11.txt`, `harness/frozen-sha256-after-A11.txt`, copy `harness/case-amended-after-A11.md`); the unit tier was restarted on it. The amended file with section D is `case-amended.md` (its sha256 changes again with section D, which is outside the frozen design). |
| **Harness** | `~/writeup-ext/out/o70/harness/` (not committed; outside the repo by instruction): `AllocatorRefCountTest.java` (B2e), `run-unit.sh`, `gen.py` (B3c client, as filed), `slow.btm` (B3a rule, as filed), `JmxPoll.java` (S4-A3), `yamledit.py` (B3a yaml), `run-b3.sh` (one B3e run), `all-b3.sh` (the seven runs, S4-A8 order), `prep.sh`, `amend.py`, `freeze.sh`, `unit-reassemble.py` (S4-A11), `analyze.py` (B3 summary). **Instrument checks (before run 1, `run1/prep.log`):** Byteman `TestScript` parsed and type-checked `slow.btm` against the built classes ("no errors"); `gen.py` parses; `yamledit.py` output parses as YAML with the run's keys and no duplicate top-level keys; `JmxPoll` compiled and, in every run, its baseline `RequestsSize` (0) matched the `nodetool sjk mx` read (0) and the knob values read over JMX matched the yaml (`run1/b3/*/command.log`). Same files on the node under `/mydata/jingsong-cass-s4/o70/harness/`. |
| **Tiers and values** | Unit: L ∈ {600 B, 1 MiB, 64 MiB}, G = 10·L (main) / 1.5·L (control), k = 1..3. Cluster: L ∈ {32 MiB, 64 MiB, default `maxMemory()/40`}, G ∈ {1 GiB, 96 MiB}, k ∈ {1, 3}, anchor absent/present — seven runs (S4-A5, S4-A8). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: bytes of admitted native request bodies per client IP (`Concurrent.using`), heap + direct. |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met after S4-A5 | B2b: three values (no default; the unit tier tests the mechanism, default adds nothing there). B3b: 32/64 MiB only; S4-A5 adds the default as run 7. |
| A. Core question | real resource measured, not only the counter | Met | B3d: NMT `Other` (direct, Netty via Unsafe) and heap after full GC; gap named (per-retired-allocator usage only by difference; Netty arena retention). Unit tier is counter-only by design (B2d says so). |
| A. Core question | usage driven to the limit and past it | Met | B2c fills L exactly then +1; B3c sends 80 msgs against 63 admissible per generation. |
| A. Core question | positive control (negative estimate) | Met | B2: in-generation `tryAllocate(1)`, `globalStillBinds`; B3: global control G = 96 MiB, k = 1 runs, anchor run. |
| B. Logic | each step says what it establishes | Met | B2e/B3e with B2h/B3h. |
| B. Logic | prediction in numbers or a clear relation | Met | B2f exact (k·L); B3f `≥ 2·L` with expected range. B2f `getMax()` column inconsistent → S4-A2. |
| B. Logic | every plausible outcome has a row | Partly → Met after S4-A6, S4-A9 | Missing: overshoot > L but < 2·L with full admits (S4-A6); memory rising but below the 0.8 relation (S4-A9). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: `INSUFFICIENT_ENDPOINT` (unit), client ERROR frames (OverloadedException) per generation (cluster). |
| B. Logic | alternative explanations and their controls | Met | B3h: anchor isolates line 167; throw mode removes pause-mode overshoot; V4 removes V5 queue allowance. |
| C. Specific | a human can follow it | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run it without re-deriving | Partly → Met after S4-A1, S4-A3, S4-A4, S4-A7, S4-A8 | Paths, sampling cadence on the m400, GC-at-peak timing for k = 1, unit-test details for anchor/global tests, start/stop/drain conditions. |
| C. Specific | knob, values, workload, commands, observables, stop conditions exact | Met (after the same amendments) | |
| D. Runnable | harness and environment exist or are listed | Met | ms0640: JDK 11.0.33, Ant 1.10.12, built base copied (md5 = repo source except generated `conf/hotspot_compiler`); Byteman jar at `build/lib/jars/` (S4-A1). |
| D. Runnable | workload arithmetic reaches the limit | Met | 63 msgs × 1 048 638 B per gen; ≤ 190 MiB data/run; 2 GiB heap; 16 GB free on `/mydata`, 62 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked | Met | `ClientResourceLimits.java:50-60,148-178,221-224`; `PreV5Handlers.java:91-110,153-187,256-264` (throw mode rejects at `tryAllocate != SUCCESS`; `release()` on `channelInactive`); `Dispatcher.java:342-349` (`hasQueueCapacity` is true at the default `Double.MAX_VALUE` threshold, so throw mode does not add QUEUE_TIME rejections), `:459` (Byteman target, erasure `Object`); `Flusher.java:248-250` (release runs for every processed item, closed channel or not); `DatabaseDescriptor.java:649-657`. All match. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node, paths, Byteman jar path, no `realclean` | S4-A1, 2026-11-29 | runnable as written on ms0640 |
| 2 | `getMax()` read live and after release; ≈ L tolerance | S4-A2 | B2f internally inconsistent |
| 3 | One JMX poller at 0.25 s; NMT/heap loops | S4-A3 | each `nodetool`/`jcmd` JVM takes 1–3 s on the m400 |
| 4 | GC-at-peak at last gen start + 1.5 s | S4-A4 | B3d's 9.5 s is not the k = 1 peak |
| 5 | Default L as run 7 | S4-A5 | group A ≥ 3 values incl. default |
| 6 | Row for overshoot < 2·L with full admits | S4-A6 | unstated outcome |
| 7 | Unit test details | S4-A7 | anchor/global tests' expected outcomes and cleanup |
| 8 | Procedure details (ports, start/stop, drain, run order) | S4-A8 | stop conditions |
| 9 | Row for memory between k = 1 level and 0.8 relation | S4-A9 | unstated outcome |
| 10 | Effect field per row fixed in advance | S4-A10 | the verdict wording needs an Effect; decided before any reading |
| 11 | Unit tier at the default L | left for stage 3 | adds nothing to the mechanism test; the cluster tier carries the default |
| 12 | B2a's `rsync` from a shared tree and `/local/<you>` paths | left for stage 3 (worked around by S4-A1) | site-specific |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (local) / 2026-11-30 UTC |
| Node | `ms0640` = `node1.jason92-326377.misconfiguration-pg0.utah.cloudlab.us` (Utah m400), **aarch64**, 8 cores, 62 GiB |
| OS and kernel | Ubuntu 22.04.1 LTS / `5.15.0-191-generic` |
| JDK | OpenJDK 11.0.33 (2026-10-20) |
| Ant | Apache Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` → `/mydata/jingsong-cass-s4/o70/src` (cassandra-5.0.9); md5 of `src/java`, `test/unit`, `test/conf`, `conf` = repo `systems/cassandra/source/` at `20a31663b` except the generated `conf/hotspot_compiler` (`md5-diff.txt`) |
| Case-file commit / harness | `20a31663b` + amendments (sha256 above) / harness outside the repo |
| Storage for node data | `/mydata` (local LVM, ext4), `$S4/run/` emptied between runs |
| Full logs | `ms0640:/mydata/jingsong-cass-s4/o70/run1/` (small logs kept); excerpts in `~/writeup-ext/out/o70/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, unit tier | B2e step 3 | The test's `System.out` values are not in the XML (no `<system-out>`); this build logs each print fragment as an `INFO [main]` line in `build/test/logs/_jdk11/TEST-…AllocatorRefCountTest.log`. Values were not lost, but the step could not be read as written. | Read the test log (fragments joined, split at `READ`/`CHECK`: `harness/unit-reassemble.py`); XML for pass/fail only. | S4-A11, 2026-11-29; B2f/B2g unchanged; **unit tier restarted** from its beginning (`ant testsome` again). The first pass is kept as `run1/unit-first-D1/`; its readings are identical to the restart's. | sha256 `266f8926…47eb` |

No cluster-tier defect: all seven runs ran as written (with S4-A1…A8), each ended `RUN-DONE` with rc 0 (`run1/b3-driver.out`).

## 4. Run 1

**Scope:** unit tier, L ∈ {600 B, 1 MiB, 64 MiB} (4 tests, run after D1's fix); cluster tier, seven runs: r1 L64 k1, r2 L64 k3, r3 L64 k3 anchor, r4 L64 k3 G96, r5 L32 k1, r6 L32 k3, r7 L=default k3 (G = 1 GiB unless stated). Node `ms0640` (aarch64), 2026-11-30 01:29–01:51 UTC.
**Command logs:** `run1/unit/command.log`, `run1/prep.log`, `run1/b3/<run>/command.log`, `run1/b3-driver.out`. Readings summary `run1/b3-summary.txt` (from `harness/analyze.py`), unit readings `run1/unit/readings.txt`. System-log excerpts `run1/logs-excerpt/`. Full node logs: `ms0640:/mydata/jingsong-cass-s4/o70/run1/`.

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`, `TEST-…AllocatorRefCountTest.xml`: tests 4, failures 0, errors 0; 126 CHECK PASS, 0 FAIL). Same values for every L ∈ {600, 1 048 576, 67 108 864}:

| Test / assertion | Result | Evidence |
|---|---|---|
| `sharingWhileLive`: refCount after a, b | 1, 2; `a == b` | readings.txt |
| `sharingWhileLive`: `a.tryAllocate(L)`, `b.tryAllocate(1)` | SUCCESS, INSUFFICIENT_ENDPOINT (one budget) | readings.txt |
| `sharingWhileLive`: after last `release()` | refCount −1; `acquire()` false, count stays −1; next `get` is a new allocator | readings.txt |
| `reconnectGenerations` g = 1, 2, 3: `tryAllocate(L)` / `tryAllocate(1)` | SUCCESS / INSUFFICIENT_ENDPOINT in every generation | readings.txt |
| `reconnectGenerations`: global usage after g = 1, 2, 3 | **1·L, 2·L, 3·L** exactly (e.g. L = 64 MiB: 67 108 864 / 134 217 728 / 201 326 592); Σ `endpointUsing` = same | readings.txt |
| `reconnectGenerations`: allocators | all distinct; refCount −1 after each release | readings.txt |
| `reconnectGenerations`: `getMax()` live / after release | bucket ≈ 1.07–1.12·L (642 / 1 131 752 / 74 975 550) / 0 | readings.txt |
| `anchorKeepsCap`: g = 1..3 | every `get` = anchor (refCount 2); g1 SUCCESS, g2–g3 `tryAllocate(L)` INSUFFICIENT_ENDPOINT; global stays L; `getMax()` ≈ L live and after | readings.txt |
| `globalStillBinds` (G = 1.5·L) | g1 SUCCESS + INSUFFICIENT_ENDPOINT; g2 new allocator, `tryAllocate(L)` INSUFFICIENT_GLOBAL, `tryAllocate(L/2)` SUCCESS; global = 1.5·L exactly | readings.txt |
| cleanup | global back to 0 after every test | readings.txt |

**Cluster tier** (`run1/b3-summary.txt`; raw: `run1/b3/<run>/{poll.tsv,nmt.txt,baseline-*.txt,peak-heap.txt,gen*.log,schedule.txt}`). "msg" = 1 048 638 B. Every run: baseline `RequestsSize` 0 (poller and `sjk`), `clientstats` 0 connections before gen 1, `RequestsSize` back to 0 at the end, Byteman agent on the JVM command line, 0.5 s per large request (r2: ≈ 189 requests drained in 96.7 s).

| Run | L (JMX) | G | `RequestsSize` peak | `ByIp.Max` peak | NMT `Other` peak − base | heap after GC at peak − base | admitted per gen (80 − ERROR) | conn after each kill |
|---|---|---|---|---|---|---|---|---|
| r1 k1 | 67 108 864 | 1 GiB | 66 064 194 B = 63 msg = **0.98 L** | 74 975 550 (1.12 L, bucket) | 192.0 MiB | 65.2 MiB | 64 | — |
| r2 k3 | 67 108 864 | 1 GiB | 181 414 374 B = 173 msg = **2.70 L** (T0+8.5 s) | 74 975 550 (1.12 L) | 560.0 MiB (3.24 × RS) | 175.0 MiB (1.01 × RS; RS at GC 171 MiB) | 63 / 63 / 63 | 0 / 0 (≤ 0.28 s) |
| r3 k3 anchor | 67 108 864 | 1 GiB | 66 064 194 B = 63 msg = **0.98 L** | 74 975 550 | 576.1 MiB | 97.1 MiB | 64 / 7 / 8 | 1 / 1 (anchor) |
| r4 k3 G96 | 67 108 864 | 100 663 296 | 99 620 610 B = 95 msg = **1.48 L** (≤ 96 MiB) | 74 975 550 | 560.0 MiB | 113.0 MiB (RS at GC 94 MiB) | 63 / 40 / 8 | 0 / 0 |
| r5 k1 | 33 554 432 | 1 GiB | 32 507 778 B = 31 msg = **0.97 L** | 36 157 190 (1.08 L) | 192.0 MiB | 33.2 MiB | 32 | — |
| r6 k3 | 33 554 432 | 1 GiB | 82 842 402 B = 79 msg = **2.47 L** | 36 157 190 (1.08 L) | 560.0 MiB (7.09 × RS) | 112.0 MiB (1.42 × RS) | 32 / 31 / 31 | 0 / 0 |
| r7 k3 default | **53 687 091** (= 2 GiB/40) | 1 GiB | 143 663 406 B = 137 msg = **2.68 Ld** | 62 479 625 (1.16 Ld) | 560.0 MiB (4.09 × RS) | 171.0 MiB (1.25 × RS) | 51 / 51 / 51 | 0 / 0 |

NMT baselines 162.5 MiB in every run; heap baselines alternate 63.3 / 47.4 MiB (one 16 MiB G1 region). Side observation: r2 and r7 each logged one Netty `LEAK: ByteBuf.release() was not called` (a `ByteToMessageDecoder` cumulation buffer, most likely of a connection killed mid-frame) (`run1/logs-excerpt/r2-…`, `r7-…`); no other `ERROR`.

### 4.2 Conclusion and logic

1. **Validity.** Unit: the limits were set as intended (in-generation `tryAllocate(1)` → INSUFFICIENT_ENDPOINT; `globalStillBinds` stops at 1.5·L) **[observed: `run1/unit/readings.txt`]**. Cluster: the knobs were in effect (JMX L/G match the yaml; k = 1 runs stop at 63 / 31 msg ≤ L; r4 stops at 95 MiB ≤ G = 96 MiB) **[observed: `run1/b3/*/command.log`, `b3-summary.txt`]**; the limit was reached in every generation (16–17 ERROR frames per unanchored generation at L = 64 MiB, 48–49 at 32 MiB) **[observed: `gen*.log`]**; no other native client (0 connections before gen 1) **[observed: command.log clientstats]**; the Byteman slow-down was active (agent on the JVM line; ≈ 0.51 s per request) **[observed: logs-excerpt, gen3.log timestamps]**. Valid.
2. **Readings.** (a) NMT `Other` rises by the same 560–576 MiB in every three-generation run, whether the accounting reached 2.7·L (r2), stayed at L (r3) or was capped at 1.5·L (r4), and by 192 MiB in both k = 1 runs whatever L **[observed: b3-summary.txt]** — it follows the bytes *received* (80 msgs per generation, rejected ones included, plus Netty pool retention), not the bytes admitted **[inferred: identical deltas across runs with different admitted totals]**. (b) Generation 1 of r1, r3 and r5 admitted one more message than floor(L/msg) (64, 64, 32) while `RequestsSize` never exceeded 63 / 31 msg **[observed]** — the first request finished before the last frames were read **[inferred: 0.5 s service time vs. ≈ 0.6 s to receive 80 MiB]**. (c) Heap after full GC includes the on-heap memtable of executed writes (`memtable_allocation_type: heap_buffers`; ≈ 18–19 executed by T0+9.5 s) **[inferred: config + 0.5 s/request]**.
3. **Matched row — B3g row 1:** "k = 3 `RequestsSize` peak ≥ 2·L while `ByIp.Max` ≤ L, with memory rising with it; anchor run ≤ L; global control ≤ 1.5·L → Claim confirmed". k = 3 peaks 2.70 L (64 MiB), 2.47 L (32 MiB), 2.68 Ld (default) ≥ 2·L, inside the expected ranges (160–175 MiB: 173; 70–80 MiB: 79; ≈ 135 MiB: 137) **[observed]**; `ByIp.Max` ≤ 1.16·L (S4-A2 tolerance 1.25) **[observed]**; memory: heap after GC 175.0 / 112.0 / 171.0 MiB = 1.01 / 1.42 / 1.25 × the peak (≥ 0.8; still ≥ 0.8 with 19 MiB memtable removed: 156 / 93 / 152 MiB) and NMT ≥ 3 × the peak **[observed; memtable figure inferred]**; anchor run 63 msg ≤ L **[observed]**; global control 95 MiB ≤ 1.5·L **[observed]**. Each unanchored generation admitted the full count after the previous connection was seen closed (63/63/63, 31/31, 51/51/51) — the direct evidence that the per-IP counter was new **[observed: gen logs, schedule.txt]**. Unit tier: **B2g row 1** — global k·L with distinct allocators, `anchorKeepsCap` at L, `globalStillBinds` at 1.5·L **[observed: readings.txt]**.
4. **Excluded rows.** B3g row 2 (**Refuted**: k = 3 peak ≤ L + 1 msg/conn): peaks are 2.47–2.70 L. Row 3 (partial: memory not above k = 1): heap 175.0 vs 65.2 MiB (L64), 112.0 vs 33.2 MiB (L32); NMT 560 vs 192. S4-A9 (memory between k = 1 and 0.8×): both columns ≥ 0.8×. Row 4 (anchor ≥ 2·L): anchor 0.98 L. Row 5 (positive control failed): G-control 95 MiB ≤ 96 MiB, k = 1 ≤ L. Row 6 (limit never reset): connections 0 within 0.28 s of each kill; gens 2–3 admitted the full count. S4-A6 (overshoot < 2·L): peaks ≥ 2·L. Unit B2g row 2 (**Refuted**): `get` after release returned a new allocator and generation 2 got SUCCESS; row 3: `anchorKeepsCap` stayed at L; row 4: controls moved.
5. **Observed vs. inferred** the conclusion depends on: (i) NMT is not discriminating (2a) — so the memory part of row 1 rests on heap after GC; (ii) the memtable share of heap (2c) — checked above, the relation holds without it; (iii) the extra admit in some generation 1s (2b) — does not touch any B3g condition.
6. **Deviations and gaps.** Recorded numeric misses in B3f cells that are not B3g conditions: NMT k = 1 (192 vs ≈ 63 ± 16 / ≈ 31 MiB), NMT anchor (576 vs ≈ k = 1), NMT global control (560 vs ≤ 112 MiB), heap anchor (97.1 vs 65.2 ± 16 MiB, 16 MiB over; equal to the 16 MiB baseline shift), heap global control (113.0 vs ≤ 112 MiB; memtable), client admits 64 / 32 in three generation 1s (vs 63 / 31), and B3f's "(≤ 91 msg)" for the global control, which is an arithmetic slip in the cell (floor(96 MiB / msg) = 95; the cell's "≤ 96 MiB" holds). The retired allocators' usage is only seen as `RequestsSize − ByIp.Max` (as B3d says). Direct memory per request could not be separated from Netty pool retention.
7. **Core question.** Per-IP in-flight request data did **not** follow `native_transport_max_request_data_in_flight_per_ip` across reconnect generations: with every connection from the IP closed between generations, each new connection got a new allocator at `using = 0` (unit: distinct allocators, global k·L; cluster: full admits per generation), and the node held 2.5–2.7 × L of that IP's request data, with live heap following it, at three knob values; only the global limit bound it (unit 1.5·L, cluster 95 MiB). On the normal path the knob does cap (k = 1 and anchor runs ≤ L; in-generation INSUFFICIENT_ENDPOINT). So the constraint caps per-IP usage only while a connection from the IP stays open: a bypass, as B1 claims.

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — **confirmed** (claim held; effect `caps only on some paths (bypass)`).

## 5. Self-check of run 1 — AI

Re-read from the raw files, not from `analyze.py`'s output: an independent `awk` pass over each run's `poll.tsv`, `nmt.txt`, `baseline-*.txt`, `peak-heap.txt`, last line of each `gen*.log` and `schedule.txt`, plus `grep` of the unit log and node system logs.

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `command.log`: JMX L/G = 67 108 864 / 33 554 432 / 53 687 091 and 1 073 741 824 / 100 663 296 as the yaml; clientstats "Total connected clients: 0" before every run; system log JVM line carries `-javaagent:…byteman-4.0.20.jar=script:…/slow.btm` in all seven runs; `poll.tsv` last `RequestsSize` = 0 in all runs. |
| 2. Readings | yes | awk maxima equal the table (e.g. r2 181 414 374, r6 82 842 402, r7 143 663 406; r3 66 064 194); NMT peaks 362 975 KB (k1) and 739 839–756 239 KB (all k3 runs) against base ≈ 166 353 KB — the non-discrimination of NMT is real. |
| 3. Matched row | yes | Each part of B3g row 1 re-checked (peaks ≥ 2·L, ByIp ≤ 1.25·L, heap ≥ 0.8× in r2/r6/r7, anchor 63 msg, G-control 95 MiB); unit `reconnectGenerations` global 1·L/2·L/3·L, distinct, `anchorKeepsCap` global = L, `globalStillBinds` 1.5·L for all three L. |
| 4. Excluded rows | yes | Both Refuted rows ruled out by readings far from their thresholds (2.47–2.70 L vs ≤ ~1.03 L). |
| 5. Observed vs. inferred | yes, with a note | Memory evidence for row 1 is carried by heap after full GC, not NMT; the heap relation holds even after removing the inferred memtable share. "Matching heap plus direct memory" in B1 is shown for heap only; direct memory is a stated gap, not a contradiction. |
| 6. Deviations and gaps | yes | All B3f cell misses are on control/baseline memory cells or the client-admit footnote, none on a B3g condition; recorded in §4.2.6. D1 fixed and the unit tier restarted (identical readings). |
| 7. Core question | yes | Usage follows the knob only within one allocator generation; across generations it follows k·L up to G. Steps: unit mechanism (B2) → cluster accounting + heap (B3) → controls (anchor, G, k = 1). |

### 5.2 Run 2?

**No (decided 2026-11-29).** The README suggests run 2 when a result confirms a bypass. Not done in this session: run 2 has to be a fresh session, and the cap for this unit was 3 h. The self-check settles every part from run 1's raw files, and the margins are wide (2.47–2.70 L against a 2·L threshold at three knob values; unit tier exact). Left as optional for the owner (see §8).

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; an override is recorded here with its date and reason.

**Stage-3 estimate:** negative. **Outcome class:** **false negative** (negative estimate, effect `caps only on some paths (bypass)`, which the README counts as `caps`). The mapping from row to Effect was fixed before any reading (S4-A10).

**Claim tested (B1):** the per-IP in-flight request data that the line-167 allocator lifecycle hands out is **not** held to `native_transport_max_request_data_in_flight_per_ip = L`: after all connections from an IP close with requests still queued and the client reconnects k times, the node holds up to ≈ k·L of that IP's request data, bounded only by the global limit. "Confirmed" below means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (B2g row 1: global k·L with distinct allocators for k = 1..3 at L = 600 B / 1 MiB / 64 MiB; `anchorKeepsCap` holds at L; `globalStillBinds` at 1.5·L) | caps only on some paths (bypass) | run 1 (restarted after D1) + self-check | 2026-11-29 |
| Cluster | **Confirmed** (B3g row 1: k = 3 `RequestsSize` peak 2.70 L / 2.47 L / 2.68 L at L = 64 MiB / 32 MiB / default 51.2 MiB with `ByIp.Max` ≤ 1.16 L and heap after GC 1.0–1.4 × the peak; anchor 0.98 L; global control 95 MiB ≤ 1.5 L) | caps only on some paths (bypass) | run 1 + self-check | 2026-11-29 |

Recorded numeric misses (none on a B3g condition): NMT `Other` cells of the k = 1, anchor and global-control rows (NMT follows bytes received, not admitted); heap cells of the anchor (+16 MiB) and global-control (+1 MiB) rows; client admits 64/32 in three generation 1s; B3f's "(≤ 91 msg)" is 95 by its own arithmetic.

**Positive control:** unit — in-generation `tryAllocate(1)` → INSUFFICIENT_ENDPOINT on every live allocator, `globalStillBinds` stops at exactly 1.5·L; cluster — global control (G = 96 MiB) capped the same three-generation workload at 95 msg = 95 MiB, and the anchor run (one idle connection keeps the allocator live) capped it at 63 msg ≤ L, with generations 2–3 admitting only 7 and 8.

**Outcome class reason:** stage-3 estimate `negative`; both tiers found the effect `caps only on some paths (bypass)` (the per-IP cap binds while any connection from the IP is open and is bypassed by reconnect generations); the README counts a recorded bypass as `caps`, so the class is false negative although the file's own claim was confirmed. **Overrule point:** reading the effect as `does not cap` (the estimate's sense: per-IP usage is bounded only by the global limit once reconnects happen) would give **true negative**; this session keeps the README's rule, fixed before the run. Precedent: `results/max-compaction-threshold-getCandidatesFor-candidatesSize--autonomous.md` (negative estimate, closed 2026-10-26 "unit Confirmed, cluster Confirmed — caps only on some paths (bypass)") was classed false negative the same way.

**Feedback filed:** section D of the amended case file (`~/writeup-ext/out/o70/case-amended.md`) with S4-A1…S4-A11; recommendations for stage 3 in §1 (#11, #12) plus: correct B3f's "(≤ 91 msg)" to 95; say that NMT `Other` follows received bytes under this workload (use heap after GC, or count only admitted direct buffers, as the memory observable); B2e step 3's output location (S4-A11). Nothing in the repo was edited (by instruction); `_INDEX.md` (§4 row and sha256 `266f8926…47eb`), HANDOFF and FLOWCHART are for the filing session.
