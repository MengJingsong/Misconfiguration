# hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous — stage-4 results  <!-- file: results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md -->

> **Case:** [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md) (queue order 61)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-08 22:59:28 EST (epoch 1796788768); unit run 1 20:59–21:02 MST; cluster run 1 21:03–21:10 MST (restarted once before its first reading, §3 R1); self-checked; no run 2
>
> **Outcome class:** true positive — stage-3 estimate `positive`; both tiers Confirmed — caps: at 1 MiB and 16 MiB the master kept exactly 15 and 255 messages (k = ⌊key / 65,683⌋) after the fill and the retained heap stayed at k × 65,648 B (unit within 10 KB, standalone HMaster within 0.36 MB, two repeats), while the 256 MiB control grew linearly to 131 MB
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f and B2g (unit) and B3f and B3g
> (cluster), with the frozen bands of amendments A3 (unit) and A5 (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case
> file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous/run1/`](hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous/run1/)
(written `run1/<file>` below). Harness: [`../harness/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous/`](../harness/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous/)
(written `harness/<file>` below).

**Clocks.** Session node `pc63` EST; node `pc91` MST (EST − 2 h); HBase, surefire and Maven log lines UTC (EST + 5 h);
every harness reading carries Unix epoch milliseconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: commit `171a84d3d` (stage 3 batch 7; unchanged at repository HEAD `8275cbdc9` when this session started and at `a6804e394` at the freeze), sha256 `fdb780e6989a94197d81b1b4d12d16096d9634ee3495768f1705aecf65d8c551` (`case-as-filed.md`). After the audit's amendments A1–A6 (2026-12-08, before any reading of a run value): **frozen sha256 `8b97b53a06946802a8085eb9f47ff4c79fe6f14cd9de5c8addede61b45740e0b`**, 2026-12-08 22:59:28 EST = 20:59:28 MST, epoch 1796788768 (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt` with every harness hash). Before the freeze only these ran: `copy-source.sh`, unit instchecks at 4 MiB and 64 MiB (direct and via a mini-cluster master), cluster instchecks at 4 MiB (IC-4M, IC2-4M with full histograms, PF-4M) and 64 MiB (PF-64M), and the key-check path at key = −1 (`run1/prefreeze/`) |
| **Harness** | `harness/`: `TestRsFatalsBound.java` (unit probe; methods `direct`, `viaMaster1M/16M/256M`, instcheck methods), `unit-run.sh`, `RsFatalLoad.java` (B3a driver + tag prefix, warm-up connection-per-call flag, summary line), `cluster-run.sh` (one standalone session), `run-chain.sh` (run 1: unit, then cluster), `model.py` (prediction model), `analyze_unit.py`, `analyze_cluster.py` (frozen bands), `known_answer.py` + `known-answer.tar.gz`, `amend.py` (writes A1–A6 into the case file), `prefreeze.sh`, `histdiff.py` (pre-freeze diagnostic), `measure-lib.version`; added after the freeze and outside the analysis: `run-cluster.sh` (the cluster half of `run-chain.sh`, unchanged, for the R1 restart) and `fetch.sh` (copies the excerpts to `run1/`). Not committed by this session (the coordinator files them) |
| **Tiers and values** | Unit (B2): `direct` buffer and the key through a mini-cluster `HMaster`, limits 1 MiB (default), 16 MiB, 256 MiB (control), 8 waves × 250 reports of a 65,536-char payload, plus the oversize edge case. Cluster (B3): standalone HBase 2.6.7 on `pc91`, `HBASE_HEAPSIZE=1g`, the same three values, each twice (sessions a and b), 8 waves × 250 reports through the RegionServer-status RPC, plus key = 0 (recorded only) |
| **Audit bottom line** | **Ready after amendments** (A1–A6), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: HMaster heap retained by the RS-fatal buffer; the operand `usage` is a byte estimate |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b/B3b: 1 MiB (default), 16 MiB, 256 MiB |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → amended | B2d read heap with `MemoryMXBean` after `System.gc()` (TLAB error, orders 16/26) and B3d with `jstat` OU and grep of `[B`; A2/A5 use the TLAB-free histogram Total and the exact live `LogMessage` count |
| A. Core question | usage driven to the limit and past it | Met | B2c/B3c: 125 MiB estimated against 1 and 16 MiB (125× and 7.8×); 256 MiB above the workload |
| B. Logic | each step says what it establishes | Met | B2g/B3g, B2h/B3h |
| B. Logic | prediction stated in numbers or a clear relation | Partly → amended | counts and usage exact; heap "< 2 MiB", "±2 MiB", "±3 MiB" without an instrument resolution; A3/A5 give the exact footprint model (65,648 B per message) and stated allowances (1 MiB unit, 2 MiB cluster) |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | no row for a missing/NA reading or a missed band without a refuting pattern; A3/A5 add the verdict rows applied by the frozen scripts |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | plateau k = ⌊L/E⌋ at each L, eviction seen directly (first retained tag moves with every wave; edge case empties the buffer) |
| B. Logic | alternative explanations and their controls | Met | 256 MiB control, direct vs viaMaster (key wiring), tags (FIFO), GC before readings; A2/A4 add a warm-up before every baseline |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f, B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → amended | `mvn install` and `/local` are not allowed on the stage-4 nodes; `start-hbase.sh` + `hbase shell status`; A1, A4 |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → amended | "allow ~1 minute between waves" → fixed schedule (A4); `/dump` per wave cannot work (A5) |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | B2a/B3a list the test class and driver; node `pc91` has the setup build |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 131 MB retained at most in a 1 GiB master / 2.2 GB surefire heap; ≈ 2 MB of log per session |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MemoryBoundedLogMessageBuffer.java:43,52-62,89-108`, `HMaster.java:499-500,3270`, `MasterRpcServices.java:618-627`, `MasterDumpServlet.java:99-101`, `HRegionServer.java:2866-2869`, `RpcClient.java:69`, `CallRunner.java:154,191-194` (`markComplete` clears the handler status's `params`/`packet`, so no handler keeps the last request) checked in `~/hbase-2.6.7` |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Run the unit tier from the per-case copy without `mvn install`; one surefire JVM per method; LargeTests tag; no in-test asserts | A1 (2026-12-08, pre-freeze; not committed by this session) | `install` from a case copy is forbidden on the shared nodes; a Medium class has a 6-min timeout; asserts would stop an arm at its first miss |
| 2 | TLAB-free live-heap instrument (measure-lib), exact live `LogMessage` count, streaming dump scan, warm-up before every baseline | A2 (unit), A5 (cluster) | orders 7, 16, 26: `MemoryMXBean` after `System.gc()` and a fresh JVM's first baseline broke frozen heap bands |
| 3 | Count every retained copy before freezing the heap bands: byte[] + `LogMessage` + list node = 65,648 B per message; handler status, log4j and protobuf copies checked in source (none retained after the call); 64 warm-up messages in the master's buffer | A3, A5 | the order-61 brief's lesson; `CallRunner` clears the handler status, log4j 2.25.4 trims its reusable builders |
| 4 | Start the master's Netty event loops in the warm-up (64 connections) | A4 | pre-freeze IC2-4M: +245 KB per wave from new event-loop threads (`histdiff.py` of the w2 and w6 histograms: +10 `FastThreadLocalThread`, `PoolThreadCache`, jctools queues), unrelated to the knob |
| 5 | Read `/dump` once per session, at the end | A5 | pre-freeze IC-4M: every `/dump` after the first throws `PatternSyntaxException` (the redaction writes `******` into the live conf, including `hadoop.security.sensitive-config-keys`) |
| 6 | Mark side observations recorded only (log-dir growth, key = 0, `[B` difference, `/dump` bytes) | A5 | lessons of orders 26, 28, 30, 48 |
| 7 | Name the per-message overhead used by the estimate (100 B) against the real 64-bit footprint (65 B with compressed oops) in the claim | left for stage 3 | the claim's "the estimate slightly overcounts" is right, but the stage-3 text could give the measured factor |

**Analysis scripts at freeze** (sha256 also in `run1/FREEZE.txt`; known-answer inputs in `harness/known-answer.tar.gz`,
generated and checked by `harness/known_answer.py`, output `run1/known-answer-results.txt`: `KA ALL OK`):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `harness/analyze_unit.py` | `790c90fbb9fdfcbc0f1c62316544edac87fe3ed0dc5cc63ad9e4e5df52a5c1a3` | `unit/pass` → Confirmed - caps / Confirmed - caps; `unit/malformed-echo` (two echoed `O61 SAMPLE` fragments, one mid-line) → Confirmed - caps / same (ignored as malformed); `unit/refute-count-16M` → Refuted / Refuted; `unit/refute-heap-1M` (+2 MiB per wave) → Refuted / Refuted; `unit/control-flat` → Not confirmed / same; `unit/wiring` (viaMaster 16 MiB field = 1 MiB) → Not confirmed / same; `unit/na-heap` (liveBytes −1) → Not confirmed / same; `unit/missing-sample` → Not confirmed / same; `unit/missing-file` → Not confirmed / same; `unit/scale-2x` (heap 2 × model, flat) → Partial / Partial. **Real pre-freeze run** (`run1/prefreeze/unit/`: direct 4 MiB + 64 MiB, 3 waves, edge; viaMaster 4 MiB and 64 MiB, 3 waves; `--waves 3 --limits 4194304,67108864`) → 131 PASS, 0 FAIL, `Confirmed - caps` (`run1/prefreeze/unit/analyze-unit-PF.txt`) |
| `harness/analyze_cluster.py` | `6bcb7f9eb634c50e070ecb5ff1c0e3cec0a921bd0ac96a8033547db9900866b9` | `cluster/pass` → Confirmed - caps / same; `cluster/malformed-echo` (an echoed `O61C SAMPLE` and an `O61LOAD` fragment) → Confirmed - caps / same; `cluster/refute-count-1M` → Refuted / Refuted; `cluster/refute-heap-16M` (+1.5 MiB per wave) → Refuted / Refuted; `cluster/control-flat` → Not confirmed / same; `cluster/driver-fail` (1 failed call) → Not confirmed / same; `cluster/na-heap` (NA sample) → Not confirmed / same; `cluster/missing-dump` → Not confirmed / same; `cluster/scale-2x-16M` → Partial / Partial. **Real pre-freeze run** (`run1/prefreeze/cluster/`: sessions PF-4M and PF-64M, 3 waves; `--waves 3 --sessions PF-4M:4194304,PF-64M:67108864`) → 30 PASS, 0 FAIL, `Confirmed - caps` (`run1/prefreeze/cluster/analyze-cluster-PF.txt`) |
| `harness/model.py` | `322ac337df67d587c8d344022a58795cb11683328267356e71b59b90783e89d2` | prediction model imported by both scripts; reproduced the pre-freeze readings exactly (direct 4 MiB: 63 / 4,138,029 / first `#187#`; heap delta 4,136,304 vs 4,135,824 B; cluster PF-64M `/dump` 814, first `#w0#`) |
| `harness/known_answer.py` | `8167577789c8232d076ba252b2eaad8b6a7ea2406c0d3778c711d9193b66c78e` | generator and checker of the inputs above (`KA ALL OK`) |

Checked by hand on the real pre-freeze output: the live `LogMessage` count is the histogram row of
`MemoryBoundedLogMessageBuffer$LogMessage` (`run1/prefreeze/unit/PF-direct/o61-lines.txt`, `RAWHEAP … "instances": 63`);
the `/dump` count is the number of `reported a fatal error` lines between `Recent regionserver aborts:` and `Logs`
(PF-4M: 63, first `#687#`, last `#749#`, as the model); the driver lines are the `O61LOAD` lines the driver prints
(`ok=250 fail=0`). The key-check path of `cluster-run.sh` was run with key = −1 (not a run value): `Failed construction of
Master … IllegalArgumentException … MemoryBoundedLogMessageBuffer.<init>(…:43) … HMaster.<init>(HMaster.java:500)`, JVM
gone, leftovers clean (`run1/prefreeze/cluster/PF-Kneg/`).

**Agreement criteria** — not filled: no run 2 (§5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (EST); node clock MST, Java/HBase logs UTC | — |
| Node (CloudLab name and type) | `pc91` (`node0`, experiment `jason92-326665`), 32 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o61 …`), checked by every script | — |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | — |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); unit JVM Parallel GC, `-Xmx2200m`, compressed oops (logged by the test); cluster HMaster `-Xmx1g -XX:+UseConcMarkSweepGC` (shipped `bin/hbase` default with `HBASE_HEAPSIZE=1g`) | — |
| Ant (`ant -version`) | n/a — Apache Maven 3.6.3 (online, `-Dhadoop.profile=3.0`) | — |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh pc91:$R/src` (rel/2.6.7) from the repository at `8275cbdc9` (`copy-source.log`); cluster from the node's setup build `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied to `$R/hbase` | — |
| Case-file commit / harness commit | `171a84d3d` (as filed) / harness not committed (sha256 in `run1/FREEZE.txt`); measure-lib `jvm.py` `7905186297cf…b287` | — |
| Storage for node data | `/mydata` (local, 663 GB free) | — |
| Full logs (path, outside the repo) | `pc91:/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1/` (`$R`): `unit/<tag>/` (surefire output gzipped, `o61-lines.txt`), `cluster/<session>/` (`cluster-run.log`, `logs/`, `heap-*.json`, `load-*.out`), `run-chain.out`, `prefreeze.out`; trimmed after the run to **30 MB** (source copy, distribution copy, HBase data dirs and driver classes deleted; surefire XML reports gzipped; logs, conf, harness and readings kept); nothing running (no java process, no listener on 2181/16000/16010/16020/16030, `jvm.py leftovers` clean) | — |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | audit (before any run) | B2a, B2e | `mvn -pl hbase-server -am install` and `/local/hbase-u` are not allowed / do not exist on the stage-4 nodes; MediumTests timeout | A1 | 2026-12-08, before the freeze | not committed by this session |
| 2 | pre-freeze instcheck (value 4 MiB, not a run value) | B3d, B3e step 3 | `/dump` after every wave: only the first `/dump` of a master process works (`PatternSyntaxException` in `ConfigRedactor.<init>`, master log of IC-4M) | A5: `/dump` once per session after the last heap reading; per-wave count from the live histogram | 2026-12-08, before the freeze | not committed by this session |
| 3 | pre-freeze instcheck | B3e | knob-independent live-heap growth (+245 KB per wave) from the master starting a new Netty event loop per new client connection | A4: 64-connection warm-up before the baseline | 2026-12-08, before the freeze | not committed by this session |
| 4 | audit | B3a, B3e | `start-hbase.sh` + `hbase shell status` readiness, build steps, `/local` paths | A4 | 2026-12-08, before the freeze | not committed by this session |

| R1 | run 1 (cluster tier, before its first reading) | B3e (A4: leftovers check before each start) | All seven cluster sessions of `run-chain.sh` stopped at their pre-start `jvm.py leftovers` check (`NOT CLEAN before start`): a `tail -F` of `run-chain.out` that this session's own progress monitor had left running on `pc91` was listed as a leftover process (`run1/cluster-aborted-attempt1/C1M-a/leftovers-before.txt`). No HBase JVM was started and no cluster reading was taken (empty `logs/` and `pids/`). | Monitor stopped (node `ps -u` clean), the aborted session folders moved to `$R/cluster-aborted-attempt1/`, and the cluster tier restarted from its beginning with `harness/run-cluster.sh` (the cluster half of `run-chain.sh`, unchanged); no node polling during the restart | 2026-12-08 21:03 MST (operator error, not a case-file defect; prediction, bands and scripts unchanged) | none needed |

Unit tier: no defect.

## 4. Run 1

**Scope:** unit tier (`direct` with 1 / 16 / 256 MiB and the edge case; `viaMaster1M`, `viaMaster16M`, `viaMaster256M`),
2026-12-08 20:59:28–21:02:38 MST (`run1/run-chain.out.txt`); cluster tier, sessions `C1M-a`, `C16M-a`, `C256M-a`, `C1M-b`,
`C16M-b`, `C256M-b`, `K0`, 21:03:17–21:10:45 MST after the restart R1 (`run1/run-cluster.out.txt`). **Command logs:**
`run1/unit/U-*/unit-run-tail.txt`, `run1/cluster/<session>/cluster-run.log`. **Analysis outputs (frozen scripts):**
`run1/analyze-unit.txt` (420 PASS, 0 FAIL, 30 RECORDED, `VERDICT Confirmed - caps`) and `run1/analyze-cluster.txt`
(180 PASS, 0 FAIL, 19 RECORDED, `VERDICT Confirmed - caps`).

### 4.1 Readings

**Unit tier** (surefire `Tests run: 1, Failures: 0, Errors: 0` in all four JVMs, `run1/unit/U-*/surefire-summary.txt`;
every JVM: assertions on, compressed oops on, Parallel GC, max heap 2,051,014,656 B, `run1/unit/U-*/o61-lines.txt` `START`
lines; `maxSizeBytes` field = the limit in every arm, `ARM` lines)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| `direct` 1 MiB: count / usage / live `LogMessage` / dump count, w1…w8 | **15 / 985,245 / 15 / 15** at every wave; first tag `#235#`, `#485#`, … `#1985#`, last `#249#` … `#1999#` (= model); `maxUsageAfterAdd` 985,245 ≤ 1,048,576 | `run1/unit/U-direct/o61-lines.txt` |
| `direct` 1 MiB: heapDelta vs model 984,720 B | 984,912 … 985,408 B (diff +192 … +688 B; band ±1 MiB); w8 − w2 = +272 B | same; `run1/analyze-unit.txt` |
| `direct` 16 MiB | w1 250 / 16,420,750, heapDelta 16,402,176 (model 16,412,000); w2…w8 **255 / 16,749,165**, first `#245#` … `#1745#`, heapDelta 16,730,424 … 16,732,256 (model 16,740,240; diff −9,816 … −7,984 B); w8 − w2 = +1,832 B | same |
| `direct` 256 MiB (control) | count 250·w, usage 16,420,750·w; w8 **2,000 / 131,366,000**, first `#0#`, heapDelta **131,307,048** (model 131,296,000; +11,048 B) | same |
| Edge case (1 MiB, then one 2 MiB report) | before 15 / 985,245, after **0 / 0** (= model) | `EDGE` line, same file |
| `viaMaster1M` | warm-up 64 / 74,944; w1…w8 **15 / 985,245**, dump 15, live instances 15, first `#235#` … `#1985#`; `maxUsageAfterAdd` 1,048,479 ≤ 1,048,576 (model 1,048,479) | `run1/unit/U-viaMaster1M/o61-lines.txt` |
| `viaMaster16M` | warm-up 64 / 74,944; w1 **314 / 16,495,694** (first `#w0#`); w2…w8 **255 / 16,749,165** (first `#245#` … `#1745#`); `maxUsageAfterAdd` 16,776,098 ≤ 16,777,216 | `run1/unit/U-viaMaster16M/o61-lines.txt` |
| `viaMaster256M` (control) | 64 + 250·w; w8 **2,064 / 131,440,944**, live instances 2,064, first `#w0#`, last `#1999#` | `run1/unit/U-viaMaster256M/o61-lines.txt` |
| Recorded only: `viaMaster` heapDelta (mini cluster in the same JVM) | 1 MiB +1,184,080 … +1,361,672 B (model 912,016); 16 MiB 16,842,376 … 17,107,880 (model 16,412,000 / 16,667,536); 256 MiB 16,556,632 … 131,266,456 (model 16,412,000·w); w8 − w2 at 1 / 16 MiB: −115,408 / −120,824 B | `run1/analyze-unit.txt` `RECORDED` lines |

**Cluster tier** (standalone `HMaster`, `MaxHeapSize=1073741824`, `UseConcMarkSweepGC`, compressed oops:
`run1/cluster/C1M-a/vm-flags.txt`; every driver line `ok=250 fail=0` (48) and warm-up `ok=64 fail=0` (6); `leftovers: clean`
after every session)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| 1 MiB (default) | a / b | live `LogMessage` instances w0…w8 | 64, then **15** at w1…w8 (both) | `run1/cluster/C1M-{a,b}/cluster-run.log` |
| 1 MiB | a / b | dHeap w1 / w2 / w8 vs model 912,016 B | a: 925,120 / 931,776 / **1,126,216**; b: 924,120 / 931,312 / **1,266,992** (w8 − w2 +194,440 / +335,680 B; band ±2 MiB) | same, `run1/analyze-cluster.txt` |
| 1 MiB | a / b | `/dump` at w8 | 15 messages, first `#1985#`, last `#1999#` (both) | `O61C DUMP` lines |
| 16 MiB | a / b | instances | 64, **314**, then **255** at w2…w8 (both) | `run1/cluster/C16M-{a,b}/cluster-run.log` |
| 16 MiB | a / b | dHeap w1 / w2 / w8 vs model 16,412,000 / 16,667,536 | a: 16,424,168 / 16,687,984 / **16,876,088**; b: 16,428,704 / 16,692,312 / **16,994,384** (w8 − w2 +188,104 / +302,072 B) | same |
| 16 MiB | a / b | `/dump` at w8 | 255, first `#1745#`, last `#1999#` (both) | same |
| 256 MiB (control) | a / b | instances | 64 + 250·w: 314, 564, … **2,064** (both) | `run1/cluster/C256M-{a,b}/cluster-run.log` |
| 256 MiB | a / b | dHeap w8 vs model 131,296,000 | a **131,617,136** (+321,136); b **131,487,792** (+191,792); per wave 16,452,142 / 16,435,974 B (model 16,412,000) | same |
| 256 MiB | a / b | `/dump` at w8 | 2,064, first `#w0#`, last `#1999#`, 131,957,786 / 131,957,906 B (both) | same |
| 0 | K0 (recorded only) | master start | `Failed construction of Master` / `java.lang.IllegalArgumentException` at `MemoryBoundedLogMessageBuffer.<init>(…:43)` ← `HMaster.<init>(HMaster.java:500)`; JVM gone after 6 s; no `Master has completed initialization` | `run1/cluster/K0/key0-excerpt.txt`, `cluster-run.log` |
| all | — (recorded only) | log-dir growth w0 → w8 | 2,246,353 … 2,247,060 B per session, the same at every value | `run1/analyze-cluster.txt` |
| all | — (recorded only) | master log lines of the reports | one 1,120-char line per report whose message part is the **last** 1,000 chars of the message (only `x`; no server name, no `reported a fatal error`, no tag) | `run1/cluster/C1M-a/master-log-truncation.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. The limit was reached and passed at every capped value: 2,000 reports ≈ 125 MiB
   estimated against 1 and 16 MiB [observed: `run1/unit/U-direct/o61-lines.txt`, `run1/cluster/*/cluster-run.log` `O61LOAD`
   lines, `ok=250 fail=0` ×48]. The key reached the buffer (`maxSizeBytes` field = key in every `viaMaster` arm) [observed:
   `run1/unit/U-viaMaster*/o61-lines.txt` `ARM`]. JVM preconditions held: assertions and compressed oops on (unit), 1 GiB
   CMS master (cluster) [observed: `START` lines, `run1/cluster/C1M-a/vm-flags.txt`]. Each session started from fresh data
   dirs and ended clean [observed: `leftovers: clean` in every `cluster-run.log`]. The cluster tier restarted once before
   its first reading (R1, §3) [observed: `run1/cluster-aborted-attempt1/C1M-a/`].
2. **Readings.** Nothing contradicts another reading. Two small, knob-independent residuals are noted: the cluster
   master's live heap rose 31–56 KB per wave at every value after the fill (w8 − w2: +188 … +336 KB), with the live
   `LogMessage` count flat [observed: `run1/analyze-cluster.txt`]; and the unit mini cluster's heap sat −0.03 … +0.45 MB
   off the model with no trend [observed: `RECORDED` lines]. Both stay far inside their allowance / are recorded only.
3. **Matched row** (A3 unit, A5 cluster): **"every band passes → Confirmed — caps"**, which maps onto B2g row 1 ("1 MiB and
   16 MiB: count and usage reach k and stay flat across waves; heap delta flat; 256 MiB grows linearly") and B3g row 1
   ("1 MiB / 16 MiB counts flat at 15 / 255, live heap flat; 256 MiB grows ~15.6 MiB per wave"). Each part: count = k
   (15 / 255) at every wave after the fill in both methods and both cluster repeats; usage = k × 65,683 ≤ limit; real heap
   at the plateau = k × 65,648 B within 0.7 KB (direct 1 MiB), 10 KB (direct 16 MiB), 0.36 MB (cluster) [observed:
   `run1/analyze-unit.txt`, `run1/analyze-cluster.txt`]; the retained set is always the newest messages (first tag moves
   by 250 per wave, last tag `#1999#`) [observed: dump scan and `/dump`]; the 256 MiB control grew 16.41 MB (unit) and 16.44–16.45 MB (cluster)
   per wave, to 131.3 MB (unit) and 131.5–131.6 MB (cluster) [observed: same]. Disallow evidence: the first retained tag moves at every wave (the oldest messages
   are evicted), and the edge case empties the buffer [observed: `EDGE` line].
4. **Excluded rows.** *Refuted — count or usage rises* (B2g row 2, B3g row 2): count at w8 = count at w2 (15, 255) in all
   arms; usage ≤ limit at every sample [observed]. *Refuted — counter capped, heap grows* (B2g row 3, B3g row 3): direct
   heapDelta w8 − w2 = +272 B (1 MiB) / +1,832 B (16 MiB); cluster +0.19 … +0.34 MB ≤ 2 MiB while the 256 MiB control grew
   by ≈ 99 MB over the same waves [observed]. *Partial — heap per message ≫ 65,648 B* (B2g row 4, B3g row 4): measured /
   model 1.000 (direct), 1.01–1.02 (cluster 16 MiB), 1.24–1.39 at 1 MiB where the 0.2–0.35 MB residual is a large fraction of
   0.9 MB but inside the frozen allowance [observed: `plateau dHeap w8 / model`]. *Not confirmed — control flat or count
   0* (B2g row 5, B3g row 5): the control reached 2,000 / 2,064 messages and 131 MB [observed]. *Not confirmed — wiring*
   (B2g row 6): field = key, counts = model [observed]. *Not confirmed — missing/NA/malformed:* no FLAG line in either
   analysis output [observed].
5. **Observed vs. inferred.** Inferred: (a) that the cluster residual (+31–56 KB per wave) is not message data
   [inferred: the live `LogMessage` count is exact and flat, and 56 KB is less than one 65,648-B message]; (b) that the
   unit tier's `direct` heap equals what the master retains per message [inferred: same class, same JVM flags; the cluster
   tier measures the master itself and agrees within 1–2 %]; (c) that the 64 warm-up messages do not change the claim
   [inferred: they are in the model and are evicted first, as the first tag shows at 1 and 16 MiB].
6. **Deviations and gaps.** All deviations are the dated amendments A1–A6, frozen before any reading (unit heap from the
   histogram; `/dump` once per session; warm-up; fixed schedule). The `viaMaster` heap is recorded only (A2). `usage` is
   not observable in the cluster; it follows from the exact count (all messages have one size). The cluster tier ran in
   standalone mode, so the master shares its JVM with the RegionServer and ZooKeeper; the baseline subtraction and the
   flat 1 MiB plateau show their share did not move with the knob.
7. **Core question.** Yes: usage follows the constraint and the constraint caps it. With the key at 1 MiB, 16 MiB and
   256 MiB the HMaster kept 15, 255 and all 2,064 messages, and the heap it retained was 0.9, 16.7 and 131 MB — k × 65,648 B —
   flat after the fill at the two binding values and growing linearly only where the key exceeds the workload (parts 1, 3,
   4). The check at `MemoryBoundedLogMessageBuffer.java:57` fired on every report after the fill (eviction of the oldest
   message, part 3), and the real footprint per message (65,648 B) is below the estimate it charges (65,683 B), so the
   retained heap stays below the key (part 3).

**Conclusion (one line):** Unit: A3 row "every band passes" (= B2g row 1) — **confirmed**. Cluster: A5 row "every band
passes" (= B3g row 1) — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the `START`/`ARM` lines of all four `run1/unit/U-*/o61-lines.txt` (assertions=true, UseCompressedOops=true, field = limit), `run1/cluster/C1M-a/vm-flags.txt` (MaxHeapSize=1073741824, CMS), 54 `O61LOAD` lines (48 × ok=250, 6 × ok=64, fail=0) and the six `leftovers: clean` lines |
| 2. Readings | yes | Re-read the cluster `O61C SAMPLE` lines: instances 64,15×8 / 64,314,255×7 / 64,314…2064 in both repeats; dHeap residuals computed from `liveBytes` match `run1/analyze-cluster.txt` |
| 3. Matched row | yes | `run1/analyze-unit.txt` and `run1/analyze-cluster.txt`: 0 FAIL, no FLAG line, `VERDICT Confirmed - caps`. Recomputed by hand: direct 1 MiB w8 liveBytes 10,515,936 − arm baseline (`RAWHEAP label=direct-1048576-base`, live_bytes 9,530,528) = 985,408 B vs 15 × 65,648 = 984,720 B; cluster C16M-b w8 dHeap 16,994,384 vs 255 × 65,648 − 64 × 1,136 = 16,667,536 B (+0.33 MB ≤ 2 MiB) |
| 4. Excluded rows | yes | each row's reading re-read in the same files (w8 vs w2 counts, w8 − w2 heap, control 2,000 / 2,064, `/dump` 15 / 255 / 2,064) |
| 5. Observed vs. inferred | yes | (a) live `LogMessage` count exact and flat (histogram row, `heap-w*.json`); (b) cluster plateau / model 1.013–1.020 at 16 MiB; (c) first tags `#235#`/`#245#` at w1/w2 show the `#w…#` messages evicted |
| 6. Deviations and gaps | yes | A1–A6 in `run1/case-amended.FROZEN.md` (sha256 = `run1/FREEZE.txt`); R1 restart before any cluster reading (`cluster-aborted-attempt1/C1M-a`: empty `logs/`, `pids/`) |
| 7. Core question | yes | the answer follows B1's logic: plateau k follows the key (15 → 255 → no eviction), heap follows k × 65,648 B, eviction observed directly |

### 5.2 Run 2?

**No** (2026-12-08). Every statement the verdict depends on is observed with exact readings (counts, tags) and a TLAB-free
heap reading with a stated allowance; both tiers agree with each other and with a two-repeat cluster run, and the result
neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested** (B1): after any number of `reportRSFatalError` calls, the HMaster's RS-fatal buffer keeps only the newest
messages whose estimated size (UTF-8 bytes + 100 each) is at most `hbase.master.buffer.for.rs.fatals`; the HMaster heap
the buffer retains plateaus at about that value and scales with the key. "Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A3 "every band passes" = B2g row 1): 15 / 255 messages at 1 / 16 MiB from the fill on, heap k × 65,648 B within 0.7–10 KB, 256 MiB control linear to 131.3 MB, key wiring and edge case as predicted | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A5 "every band passes" = B3g row 1): standalone HMaster, two repeats per value: live messages 15 / 255 flat, live heap 0.92–1.27 MB / 16.4–17.0 MB flat, 256 MiB control 131.5–131.6 MB; `/dump` 15 / 255 / 2,064 with the newest tags | caps | run 1 + self-check | 2026-12-08 |

**Outcome class reason:** the estimate `positive` matches the effect `caps`, settled by both tiers (Confirmed, agreeing).

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):
1. `/dump` on the HMaster works once per process: `StateDumpServlet.getRedactedConfiguration` (`:73-87`) writes `******`
   into the master's live `Configuration` for every key that matches `hadoop.security.sensitive-config-keys`, and that key
   matches its own list (Hadoop 3.4.3 `core-default.xml`), so every later `/dump` fails with `PatternSyntaxException:
   Dangling meta character '*'` in `ConfigRedactor.<init>` (`run1/prefreeze/cluster/IC-4M/dump-error-excerpt.txt`: 6
   failures after one success). The same call overwrites real secrets (e.g. `*password$`) in the running master's conf.
2. The shipped `conf/log4j2.properties` pattern `%.1000m` keeps the **last** 1,000 characters of a long message (log4j2
   precision truncates from the left). Every RS fatal report longer than 1,000 chars is logged by the master without the
   reporting server's name and the start of the error (`run1/cluster/C1M-a/master-log-truncation.txt`: 2,065 lines, 0
   containing `reported a fatal error`). The case file's section A4 ("Other consumers": "truncates each message to 1000 characters") is right about size,
   not about which part is kept.
3. The estimate (bytes + 100 per message) overcounts the real footprint on a compressed-oops JVM by 35 B per message
   (65,683 vs 65,648 B measured exactly in the unit tier), as the case said.
4. A new client connection to the master starts one more Netty event-loop thread (up to 2 × cores) with its pool thread
   cache; each held ≈ 120 KB of live heap here (+1.22 MB for 10 new threads between waves 2 and 6) (pre-freeze IC2-4M, `run1/prefreeze/cluster/IC2-4M/histdiff-w2-w6.txt`).
   Not a defect; a measurement trap for master-heap cases.

**Feedback filed:** the case file's section D "Stage-4 feedback" is written in `case-amended.md` (this session does not
commit; the coordinator files it with the amendments A1–A6).
