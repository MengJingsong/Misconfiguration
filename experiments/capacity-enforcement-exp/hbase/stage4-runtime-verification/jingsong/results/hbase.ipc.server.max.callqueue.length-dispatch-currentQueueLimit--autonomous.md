# hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 21:28:09 EST (A1–A6); unit tier 19:28:13–19:29:46 MST; cluster
> tier 19:29:46–19:55:11 MST (starts L10, L50, U100, L200, PC, SC); self-checked; no run 2. Clocks: session node `pc63` EST;
> node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every reading carries Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: the general call
> queue held exactly L calls at every value (unit L = 0/5/unset→10/50/100/200/300 with 1 handler; cluster plateau
> 10/50/100/200 with 10 handlers, 380/340/290/190 of 400 puts refused with `CallQueueTooBigException` at server and
> client), and the memory those calls held followed L (unit 1.0001–1.0003 × payload; cluster ΔM 30.1 / 70.1 / 120.2 /
> 220.2 MiB, slope 1.0003 MiB per unit of L, R² = 1.0000); an online lowering to 20 took effect and a raise to 400 was
> refused (> hard 250).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A6 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous/run1/` (`unit/`, `cluster/<start>/` for L10 L50 U100 L200 PC SC,
  `cluster/cluster-run-*.log`, `cluster/analyze-cluster.txt`, `cluster/recorded-only.txt`, `prefreeze/`, `FREEZE.txt`,
  `case-amended.FROZEN.md`, `known-answer-results.txt`, `copy-source.log`, `results-prefreeze-draft.md`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc75` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1/`
  (`unit/`, `cluster/out/<start>/` with the HBase daemon logs, GC log, gzipped full histograms and NMT summaries,
  `cluster/cluster-run-*.log`, `run1-chain.out`), trimmed after the run (§2).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38` (last changed in `bfec79492`); sha256 as filed `329c3d83d64fbdb415215c216638274e8dbb5f403f1a43d7695d1accd1a82cd8` (`case-as-filed.md`). **Frozen** after the audit's amendments A1–A6: sha256 **`8e8d4f1f354389d3c8dcb69c57031471c2bb6acee4d326763d9b7322ecb85e17`**, 2026-12-08 21:28:09 EST (epoch 1796783289), before any reading of the claim (`run1/case-amended.FROZEN.md`; hashes and the harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the unit test-compile and the reduced unit instrument run `O52_MODE=instcheck` (D = 60, 64 KiB payloads; `run1/prefreeze/unit-instcheck/`), `cluster-run.sh precheck` (distribution copy, gate jar, `CqFlood --selftest`), `setup` (table `cq`) and the cluster instrument starts IC (L = 5) and ICP (byte cap 1,100,000 B) with 40 × 64 KiB puts (`run1/prefreeze/cluster-instcheck/`), and `known-answer.py` (`run1/known-answer-results.txt`). Section D was added after the verdict, so the final `case-amended.md` hash differs (sections A–C identical to the frozen copy). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous/): `TestCallQueueLengthCap.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`, one ordered `@Test`), `unit-run.sh` (precheck / instcheck / run), `cluster-run.sh` (precheck / setup / instcheck / cluster &lt;start&gt; / all), `cq/SlowPutGate.java` (gate coprocessor with `bypass`, replaces the filed `SleepObserver`, A4), `cq/CqFlood.java` (driver and failure classifier, from order 43), `jmxread.py` (1-s JMX sampler, from order 44), `analyze.py` (the frozen bands, both tiers), `known-answer.py` + `known-answer.tar.gz` (analysis-script freeze), `amend.py` (writes A1–A6 into the filed text), `fetch.sh` (copies readings to pc63). Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `SimpleRpcScheduler(conf, 1 handler)` started, FIFO fast-path executor, one queue, the handler held by the first task; one dispatcher offers 400 × 1 MiB tasks at L ∈ {0, 5, unset (→ 10), 50, 100, 200, 300}; concurrent variant at L = 50 (8 threads × 100, 20 repeats); online sub-case 100 → 20 → 400; controls DC (no blocked handler, paced) and PH (512 KiB at L = 100). Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`SimpleRpcServer`, allocator pool off, 10 handlers → 1 queue, `-Xms3g -Xmx3g` G1, NMT), all 10 handlers held by the gate; 400 × 1 MiB puts per sub-run on one connection at L ∈ {10, 50, unset (= 100), 200}; race (8 connections) at L = 10; online 100 → 20 → 400; positive control PC (L = 200, byte cap 50 MiB); size control SC (unset, 512 KiB); drain control (gate open, ≤ 10 in flight). The optional 50-thread and Netty variants were not run. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 (A1–A6, frozen 21:28:09 EST) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | Estimate, A2, B1: a count of queued `CallRunner`s, each keeping its whole request frame alive until a handler runs it — RegionServer memory held by waiting requests (a count with a derivable byte size). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b seven values incl. 0, the derived default (10 for 1 handler) and 300 (> 250 floor); B3b {10, 50, unset = 100, 200}, the derived default for 10 handlers included. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean.getUsed()` after `System.gc()` (TLAB-granular, orders 16/26) and Mockito mocks (retain invocations) → **A2** (Proxy stub, anonymous `PriorityFunction`, in-JVM `jcmd GC.class_histogram`, discarded warm-up arm). Cluster filed `[B` of the live histogram — kept, plus NMT `Internal` for any direct buffer (order 45) → **A5**. |
| A. Core question | usage driven to the limit and past it | Met | Unit D = 400 > L + 1 for every L; cluster 400 offered > L + 10 admitted at every L. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (no blocked handler, payload halved, byte-cap positive control, size control, `Instantiated` line, memstore). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Unit counts exact; unit heap "≈ (L + 1) ± 3…15 MiB" without a copy count; cluster "≈ L + 10 MiB" misses the value copy each running put holds (`ProtobufUtil.toPut`, order 44), PC "≈ 40" / "≈ 50 MiB", SC "≈ 55 MiB" likewise; no allowance for instrument resolution → **A3, A6** (bands from a counted retained-copy list with stated allowances). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for over-limit, flat memory, wrong default, wrong hard capacity, online raise/lower, limit not reached, broken byte-cap control, size control; no verdict mapping (which miss gives Refuted / Partial / Not confirmed) → **A3, A6** add it. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Plateau = L across four (cluster) and seven (unit) values; disallow: `dispatch` false → `CallQueueTooBigException` counted at client and server (`exceptions.callQueueTooBig`, `ServerRpcConnection.java:656-667`). |
| B. Logic | alternative explanations and their controls | Partly → Met | Byte-cap positive control, size control, `bypass` keeps memstore flat, idle baseline. The filed unit control "latch released first" cannot be predicted unpaced (one free handler can be outrun, order 43) → **A2/A3** pace it (DC) and record the unpaced DCU only. Filed online "drains within 10 s" relies on the 1-s turnover → **A6** tests the lowering on a refill. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), `-DargLine` (replaces HBase's whole argLine, `pom.xml:785`), `start-hbase.sh` (ssh to localhost fails), `hbase classpath` (shaded; the coprocessor does not compile), `HBASE_OPTS` unset (CMS on JDK 8), one conf for master and RS, PE (`hbase pe` retries hide rejections and recreate the table) → **A1, A4, A5**. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | JMX every 5 s (values cached ~10 s), histogram times, client classification and the stub's `getRequestUser()` (dereferenced at `SimpleRpcScheduler.java:218`) not pinned → **A2, A5, A6**. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3 online, the node's built 2.6.7 distribution and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit largest hold 301 MiB in a 2200m fork; cluster largest hold 210 frames + 10 copies ≈ 220 MiB in a 3 GiB RS heap; client 400 MiB in 4 GiB; ≈ 4 min per start; puts bypassed, < 1 GB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RpcExecutor.java:59-61, 111-114, 156-169, 199-207, 213-238, 450-471`; `BalancedQueueRpcExecutor.java:54-63`; `FastPathBalancedQueueRpcExecutor.java:65-74`; `SimpleRpcScheduler.java:65-103, 145-150, 214-235, 336-346`; `CallRunner.java:57-71, 156`; `RpcHandler.java:70-110`; `ServerRpcConnection.java:400-413, 578-591, 650-667`; `SimpleServerRpcConnection.java:286-300, 356-359`; `SimpleRpcServer.java:376`; `ByteBuffAllocator.java:162-199, 292-312`; `RpcServer.java:114, 284-286, 321-326, 376-388`; `TestSimpleRpcScheduler.java:546-583`; `pom.xml:725-743, 785`. All as cited; the filed `RpcExecutor.java:168` is the `currentQueueLimit = maxQueueLength;` line. `max.callqueue.size` is not reloaded online (`RpcServer.onConfigurationChange` → `initReconfigurable` re-reads only the insecure-fallback key, `RpcServer.java:376-388`), so PC needs its own start, as filed. |

**Retained copies and noise counted before the freeze (A3, A6).** Unit: the payload once per accepted task (the task's own
field, reached from the queue or the blocked handler), ≈ 150 B of objects per task; band accepted × 1,048,592 B −2 MiB /
+4 MiB. Cluster: one heap request frame of exactly its length (S + ≈ 140 B) per admitted call (L queued + 10 running;
the protobuf aliases it), plus one copy of the value per running handler (`ProtobufUtil.toPut`, before `prePut`), ≤ 4 KiB
of non-`[B` objects per call; ΔM ≈ (L + 20) × S, allowance −8 / +16 MiB (NMT `Internal` takes whole pooled chunks; a
4 MiB Netty direct chunk on the RS's own client side; background `[B`). Recorded only: W, DCU, histogram `Total` and `[C`
(the RegionServer report renders running calls as text every 3 s), VmRSS, P2, memstore, race and online ΔM, drainU.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy, no `mvn install`, no `-DargLine`, online `mvn -pl hbase-server test`, surefire counts, `TestSimpleRpcScheduler` reference; reduced pre-freeze instrument run | Applied 2026-12-08, uncommitted (frozen) | Shared `~/.m2`; `-DargLine` would replace HBase's argLine |
| R2 (A2) | Unit instruments: Proxy `RpcCall` stub and anonymous `PriorityFunction` (no Mockito), deterministic held handler, in-JVM histogram, discarded warm-up arm, exact online steps, paced DC control | Applied 2026-12-08 | Real resource; TLAB-granular reading; Mockito retention; unpaced control not predictable |
| R3 (A3) | Unit bands from a retained-copy count; verdict mapping | Applied 2026-12-08 | "± 3…15 MiB" had no basis; no verdict mapping |
| R4 (A4) | Cluster runbook: distribution copy, `hbase-daemon.sh`, two conf dirs, G1 explicit, `--internal-classpath`, `DisabledRegionSplitPolicy`; gate coprocessor (with `bypass`) instead of the 1-s sleep | Applied 2026-12-08 | ssh to localhost fails; shaded classpath; CMS default; a sleeping handler pool turns the queue over and hides the plateau |
| R5 (A5) | Cluster workload/instruments: `CqFlood` (retries 0, classifier) instead of PE, sequential warm-up, 1-s JMX, ΔM = `[B` + NMT `Internal` | Applied 2026-12-08 | PE retries hide rejections; JMX cache; RS report inflates `Total` with `char[]` |
| R6 (A6) | Cluster procedure, bands (main, PC, SC, race, online, drain), verdict mapping | Applied 2026-12-08 | Filed predictions miss the running-put value copies; no allowances; online drain step not testable with a gate |
| R7 | B2a/B3a build commands, `-DargLine`, Mockito stubs, PE, the `≈` memory predictions (L + 10, PC 50 MiB, SC 55 MiB), the online "drains within 10 s" | Left for stage 3 (recorded in A1–A6 and section D) | Wording of the stage-3 design; the run uses A1–A6 |

### Analysis scripts at freeze

Tested before the first reading on hand-made known-answer inputs (`harness/known-answer.tar.gz`, built by
`known-answer.py`; output `run1/known-answer-results.txt`: KNOWN-ANSWER ALL OK) and end to end on the real pre-freeze
instrument runs (`run1/prefreeze/analyze-unit-instcheck.txt`, `run1/prefreeze/analyze-cluster-instcheck.txt`, both
`Confirmed - caps (fails: none)`, every band read by hand against the raw files). One change before the freeze, after the
first known-answer pass: malformed `O52-` lines are dropped field by field, and the unit "over the limit" test compares
with the limit the executor itself reports (two known-answer cases failed before it).

| File | sha256 | Known-answer inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` (unit) | `4a0194d0b76238bc08990b6d8a30492f8c29740043556fdfd8d0fc36791ac851` | `unit-pass` / `unit-marker` (echoed `O52-U` not at line start, `O52-UX`, bare `O52-U`, a fieldless `O52-C`) / `unit-refute` (U L=50 queue 51) / `unit-count` (derived default 12) / `unit-harness` (U L=200 heap +3 kB) / `unit-invalid` (TestSimpleRpcScheduler 1 failure) / `unit-missing` (no U L=300 line) / `unit-online-refute` (O2 admits 5 after lowering) | Confirmed / Confirmed / Refuted / Partial / Not confirmed (harness) / Not confirmed / Not confirmed / Refuted | same, all OK |
| `analyze.py` (cluster) | (same file) | `cluster-pass` / `cluster-marker` (`MARK … epoch=abc`, a `JMX epoch=abc` line, a mid-line MARK) / `cluster-na` (all-`NA` samples inside the L200 and U100 windows) / `cluster-refute` (L50 plateau 60) / `cluster-memory` (L200 ΔM 30 MiB low) / `cluster-instrument` (PC plateau 190, no byte message) / `cluster-limit` (L200 plateau 150) / `cluster-invalid` (L50 no instantiation line) / `cluster-missing-mem` (L10 no P reading) / `cluster-online-refute` (on20 plateau 40) | Confirmed / Confirmed / Confirmed / Refuted / Partial / Not confirmed (instrument) / Not confirmed / Not confirmed / Not confirmed / Refuted | same, all OK |
| `analyze.py` on real pre-freeze runs | (same file) | unit `O52_MODE=instcheck` (L 0/3/unset/20, C at 5, O, DC, PH; 64 KiB); cluster IC (L = 5: main, race, online 3 → 400, drain; 40 × 64 KiB) and ICP (byte cap 1,100,000 B: 6 queued + 10 running, 24 rejected with the byte message) | Confirmed (every band exercised once, incl. rejections, the WARN and a byte-cap refusal) | Confirmed - caps, both tiers |
| `known-answer.py` | `7c879e25b55f9bfd177cda12d7c30aaa51365853fa46a1a382f669940fe21e09` | builds the inputs above (archived as `known-answer.tar.gz`, sha256 `10d2d6bc327c7cf68de8699aacbd6ce67e51088bfafebf7bdbdd9f531b70a54f`) | — | — |
| `jmxread.py` (sampler) | `2c2eb976a79b178dae8f1c850d756e3a74ba1dc6894620995998647e7ffd6b13` | real IC/ICP `samples.txt` (273 samples in IC) | — | — |
| `cq/CqFlood.java` (client classifier) | `527c2f6b4e51a5de78868eafd5fb83b46bb4c75f5149d75a2d789ea3c680198e` | `CqFlood --selftest` (7 hand-made exceptions) and the real ICP byte-cap refusals (24 `tooBig_bytes`) | per case | SELFTEST ALL OK (`run1/prefreeze/cq-selftest.txt`) |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Freeze 21:28:09 EST (19:28:09 MST). Unit tier 19:28:13–19:29:46 MST; cluster tier 19:29:46–19:55:11 MST; trim and checks 19:56 MST. |
| Node (CloudLab name and type) | `pc75` (hostname `node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK/` (directory; its `owner` file reads `jingsong-hbase-s4 o52 hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit Tue Dec  8 09:09:01 PM EST 2026`) taken by the coordinator, checked by every script run, left in place. |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, every daemon and the client (the node's default `java` 11 not used) |
| Ant (`ant -version`) | n/a (HBase: Maven 3.6.3, online, `-Dhadoop.profile=3.0`) |
| Local source copy | `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1/src`, from the repository's `systems/hbase/source/` (rel/2.6.7) with `copy-source.sh` (`run1/copy-source.log`); the cluster used a copy of the node's build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3, built 2026-12-07); neither original touched |
| Case-file commit / harness commit | case file at `bfec79492` (repository HEAD `30de2bb38`); harness uncommitted (md5 in `run1/FREEZE.txt`) |
| Storage for node data | `/mydata` on `pc75`, ext4 (`/dev/mapper/emulab-node3--bs`, 753 GB, 692 GB free) |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1/` — kept after trimming: harness, confs, script logs, per-start readings, daemon and GC logs, gzipped histograms, unit surefire output; source copy, distribution copy, HBase data/WAL/ZK, compiled classes and pid files deleted; **9.2 MB**, nothing running (no java process, no listener on 2181/16000/16010/16020/16030, no user process; checked 19:56 MST). `/mydata/s4/NODE-LOCK/` left for the coordinator. |

## 3. Runbook defects

None. Every step ran as written; no tier was restarted, and no analysis script was changed after the first reading.

## 4. Run 1

**Scope:** both tiers, every value in §1. **Command log:**
`hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous/run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-all.log`, `run1/cluster/cluster-run-cluster-<start>.log` and `run1/run1-chain-summary.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestCallQueueLengthCap.txt`, judged by the frozen `analyze.py unit` → `run1/unit/analyze-unit.txt`;
one `byte[1048576]` = 1,048,592 B)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire | `TestCallQueueLengthCap` 1 test, 0 failures, 0 errors, 18.6 s; reference `TestSimpleRpcScheduler` 16 tests, 0 failures, 0 errors | `run1/unit/org.apache.hadoop.hbase.ipc.*.txt`, `unit-run-run.log` |
| Setup (validity) | every arm `default.FPBQ.Fifo`, 1 queue, 1 handler, `LinkedBlockingQueue`; fork `-Xmx2200m -Xms1000m`, Parallel GC; 32 `Instantiated default.FPBQ.Fifo … numCallQueues=1, maxQueueLength=<L>, handlerCount=1` lines | `analyze-unit.txt`, `O52-JVM` line, `run1/unit/instantiated-lines.txt` |
| U, L = 0 / 5 / unset / 50 / 100 / 200 / 300 | limit 0 / 5 / **10** / 50 / 100 / 200 / 300; hard limit = capacity 250 ×6, **300** at L = 300; accepted **0 / 6 / 11 / 51 / 101 / 201 / 301**, queue length = L, first refusal at L + 2 (1 at L = 0), no accept after a refusal, queued bytes = L × 1 MiB exactly — **PASS** | `analyze-unit.txt` |
| U heap (live histogram `Total`) | 112 B / 6,293,032 / 11,536,264 / 53,484,744 / 105,922,088 / 210,791,784 / 315,662,736 B = 1.0001–1.0003 × the held payload ((L + 1) × 1 MiB), each inside [accepted × 1,048,592 − 2 MiB, + 4 MiB] — **PASS** | same |
| C, 8 threads × 100 at L = 50, 20 repeats | queue length 50 in 15 repeats, **51** in 5 (band 50–57); accepted = queue length — **PASS** | same; `O52-CSUM` line |
| O online | fill at 100: 101 / 100; lowered to 20: 0 accepted, queue stays 100 (no eviction); after the drain refill stops at 21 / 20; raise to 400: 0 accepted, limit stays 20; one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250` — **PASS** | same; `run1/unit/warn-lines.txt` |
| DC control (no blocked handler, paced) | 400 accepted, 0 rejected, 400 ran, queue 0, heap +608 B — **PASS** | same |
| PH control (512 KiB at L = 100) | 101 / 100, queued bytes 52,428,800, heap 52,967,224 B; PH / U(100) = **0.5001** — **PASS** | same |
| recorded only | W (warm-up) heap +11,850,736 B (+316 KB over its payload, the first-arm noise the warm-up absorbs); DCU (unpaced, L = 100): 400 accepted, 0 rejected, max queue 0 | `lines-TestCallQueueLengthCap.txt` |
| Unit verdict line | `VERDICT unit: Confirmed - caps (fails: none)` | `run1/unit/analyze-unit.txt` |

**Cluster tier** — 19:29:46–19:55:11 MST (`run1/cluster/cluster-run-all.log`), judged by the frozen `analyze.py cluster`
→ `run1/cluster/analyze-cluster.txt`. Main window = 1-s JMX samples in [t0 + 30 s, t0 + 119 s) (89 per start, no failed
sample in any start); ΔM = (histogram `[B` + NMT `Internal`) at P (t0 + 30 s) − at B0; per-start files in `run1/cluster/<start>/`
(`samples.txt`, `jmx-points.txt`, `mem.txt`, `mem-<sub>.<reading>/`, `cq-*.out`, `marks.txt`, `rs-*.txt`, `rs-log-excerpt.txt`).
S = 1 MiB; one request frame s = S + 137 to 143 B (`queueSize` / admitted).

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all starts | validity (A6) | RS log `Instantiated default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=L, handlerCount=10`; `Creating org.apache.hadoop.hbase.ipc.SimpleRpcServer`, 10 readers; `/conf` pool off, handler 10, factor 0.1; RS `-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`; warm-up 22/22 ok; `numActiveGeneralHandler` = 10 in every window sample; `bbaPoolAlloc` 0; `memStoreSize` constant (bypass) | PASS every start | `<start>/rs-instantiated.txt`, `rs-rpcserver.txt`, `rs-conf-keys.txt`, `rs-cmdline.txt`, `samples.txt` |
| L = 10 | A (main) | plateau / server, client rejected / pending / `queueSize` / ΔM | **10** (max 10) / 380, 380 / 20 / 20,974,300 B / **30.10 MiB** (`[B` 30.01 + Internal 0.09), band [22, 46] | `L10/` |
| L = 50 | A | same | **50** / 340, 340 / 60 / 62,922,900 B / **70.13 MiB** (70.02 + 0.11), band [62, 86] | `L50/` |
| unset (derived 100) | A | same | **100** / 290, 290 / 110 / 115,358,650 B / **120.16 MiB** (120.03 + 0.14), band [112, 136] | `U100/` |
| L = 200 | A | same | **200** / 190, 190 / 210 / 220,230,233 B / **220.16 MiB** (220.04 + 0.11), band [212, 236] | `L200/` |
| L = 10…200 | A | ΔM against L | slope **1.0003 MiB per unit of L**, intercept 20.11 MiB (= 10 running frames + 10 value copies), R² = 1.00000 (band [0.8, 2.2], R² ≥ 0.95) | `analyze-cluster.txt` |
| L = 10 | B (race, 8 connections) | plateau / rejected / pending | **10** (max 10; band 10–17) / 380 server and client / 20 | `L10/` |
| unset → 20 online | C (on20) | reload / plateau / rejected / pending | "Reloading the configuration from disk." 02:41:31 UTC; plateau **20** / 370 server and client / 30 | `U100/reload-lines.txt`, `U100/` |
| 20 → 400 online | C (on400) | reload, WARN / plateau / rejected | second reload 02:43:14 UTC; one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250. A region server restart is required …` (none other); plateau stays **20** / 370 / 30 | `U100/warn-lines.txt`, `U100/` |
| L = 10, gate open | drain control | ≤ 10 in flight | 400 ok, 0 rejected, 0 other; `numCallsInGeneralQueue` max 0 | `L10/cq-drain.out`, `samples.txt` |
| L = 200, byte cap 50 MiB | positive control PC | plateau / rejected / `queueSize` / ΔM | **39** (max 39) / 351 server, 351 client, all 351 with "is hbase.ipc.server.max.callqueue.size too small?" / 51,387,035 B (= 49 × 1,048,715) / **59.18 MiB**, band [51, 75] — against 200 calls and 220.2 MiB without the byte cap | `PC/` |
| unset (100), 512 KiB values | size control SC | plateau / rejected / `queueSize` / ΔM | **100** / 290, 290 / 57,686,970 B / **60.64 MiB** (60.53 + 0.11), band [52, 76]; SC / U100 = **0.5046** (band 0.4–0.6) | `SC/` |
| all | recorded only | P2 − P; `Total`, `[C`; VmRSS; race/online ΔM; drainU | `[B` at P2 within ±0.5 MiB of P (flat while further puts kept failing); `Total` at P2 rose 59.2 MiB (L10) and 11.4 MiB (L200) and at P of SC 22.0 MiB above `[B`, all in `[C` (the RegionServer report renders the running puts as text); VmRSS +2.1–2.3 GiB at P (heap pages first touched by the rejected frames; not informative); race ΔM 30.5 MiB, online ΔM 40.1 / 40.1 MiB (= (20 + 10) frames + 10 copies); drainU (unpaced) 400 ok, 0 refused; after the gate opened every admitted put completed (done_ok = L + 10; FIFO drops nothing) | `run1/cluster/recorded-only.txt` |
| — | verdict line | | `VERDICT cluster: Confirmed - caps (fails: none)` | `analyze-cluster.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Valid. Every start ran a fresh RegionServer whose log names the FIFO fast-path executor with
   `maxQueueLength` = L (100 when unset) and 10 handlers, `SimpleRpcServer` with 10 readers, and the G1/NMT/3 GiB command line
   [observed: `run1/cluster/<start>/rs-instantiated.txt`, `rs-rpcserver.txt`, `rs-cmdline.txt`, `rs-conf-keys.txt`]. The
   gate held all 10 general handlers in every window sample, the pool allocator was never used (`bbaPoolAlloc` 0) and the
   memstore did not move [observed: `<start>/samples.txt`, `recorded-only.txt`]. The limit was reached and passed: 400 puts
   against L + 10 admitted [observed: `<start>/cq-main.out`]. The byte cap (4 GiB) did not bind outside PC: `tooBig_bytes` 0
   [observed: `cq-main.out` of L10–L200, SC]. Both online updates were applied [observed: `U100/reload-lines.txt`].
   Unit: every executor had the expected name, queue and handler count, both surefire classes passed [observed:
   `run1/unit/analyze-unit.txt`]. The freeze (epoch 1796783289) precedes the unit start (1796783293) and every cluster reading
   [observed: `run1/FREEZE.txt`, `unit-run-run.log`].
2. **Readings.** Every count is exact, not just inside a band. The memory per held call matches the source count to within
   0.2 %: unit 1.0001–1.0003 × the payload; cluster ΔM − (L + 20) MiB = +0.10 / +0.13 / +0.16 / +0.16 MiB, i.e. one heap frame
   per admitted call plus one value copy per running put [observed: `analyze-unit.txt`, `analyze-cluster.txt`; inferred:
   the 20 MiB intercept is 10 running frames + 10 `toPut` copies, from `ProtobufUtil.toPut` and the intercept itself]. The
   documented race overshoot appeared in the unit tier (51 at L = 50 in 5 of 20 repeats) and not in the cluster race (8
   connections, plateau 10) [observed: `O52-CSUM` line, `L10/samples.txt`]. No JMX sample failed.
3. **Matched row.** B2g row 1 ("queue length = limit and queued bytes = limit × 1 MiB at every knob value; heap delta
   tracks it within the band — mechanism works as traced; claim supported at unit level"): U arms exact at seven values, heap
   in band [observed: `analyze-unit.txt`]; B2h controls DC and PH as frozen. B3g row 1 ("Queue length plateaus at L and
   live heap delta rises ≈ 1 MiB per unit L across 10→200 — claim confirmed: the key caps memory held by queued calls"):
   plateau = L, 390 − L rejected at server and client, ΔM slope 1.0003 MiB per unit L [observed: `analyze-cluster.txt`];
   B3h controls PC (byte cap binds at 39 with the byte message, 59.2 MiB), SC (half the memory at the same count) and the
   drain control as frozen [observed: `PC/`, `SC/`, `L10/cq-drain.out`].
4. **Excluded rows.** B2g row 2 (queue above the limit): no — exactly L single-threaded, ≤ 51 concurrent at L = 50. B2g row 3
   (unset ≠ 10): no — 10. Row 4 (300 accepts only 251): no — 301. Row 5 (online 400 accepted beyond 250): no — refused, limit
   20. Row 6 (heap far below queued bytes): no — 1.0001×. B3g row 2 (heap flat across L): no — 30 → 220 MiB. Row 3 (queue above
   L by more than the reader count): no — main = L, race 10. Row 4 (queue never reaches L): no. Row 5 (online 20 does not
   lower): no — 20. Row 6 (byte-cap control does not cap): no — 39 calls, 59 MiB. Row 7 (half-size values do not halve): no —
   0.5046. No row is Refuted.
5. **Observed vs. inferred.** The verdict rests on observed counts and memory readings. Inferred: (a) the composition of the
   20 MiB intercept (10 running frames + 10 value copies), which explains but does not set a band; (b) that the `Total`/`[C`
   jumps at P2 and in SC are the RegionServer report rendering running calls as text (order 44 traced it; here they are all
   `[C` and absent from `[B`) [observed: `recorded-only.txt`].
6. **Deviations and gaps.** Workload and instruments were changed before the freeze (A2, A4, A5: gate instead of a 1-s
   sleep, `CqFlood` instead of PE, histogram instead of `MemoryMXBean`), so the cluster tier measures held, not turning-over,
   queues; the filed "drains to ≤ 20 within 10 s" was replaced by a refill test (A6). One RegionServer, one call queue: the cap
   is per queue and the multi-queue total was not run. The optional 50-thread and Netty variants were not run (Netty is
   covered by orders 41–43). The cluster race showed no overshoot, so the non-atomic check's overshoot is shown only by the
   unit C arm.
7. **Core question.** Usage followed the constraint and the constraint caps it: the general call queue stops at exactly L in
   both tiers for every value tried, including the derived defaults (10 for one handler, 100 for ten) (parts 1, 3); every call
   beyond is refused with `CallQueueTooBigException` at the line-59 check (part 3); and the memory those calls hold rises
   by exactly one request (1 MiB) per unit of L and stays flat while further requests arrive (parts 2, 3). Lowering the key
   online takes effect on the next arrivals without evicting queued calls, and a raise above the hard limit is refused
   (part 3).

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster/L200/rs-instantiated.txt` (`maxQueueLength=200, handlerCount=10`, `LinkedBlockingQueue`), `L200/rs-rpcserver.txt` (`SimpleRpcServer`), `L10/rs-cmdline.txt` (`-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`), `U100/reload-lines.txt` (2 lines), the validity PASS lines of `analyze-cluster.txt` for all six starts, and FREEZE epoch 1796783289 < unit start 1796783293 (`unit-run-run.log`). |
| 2. Readings | yes | Recomputed ΔM from `<start>/mem.txt` (`bytesB` + `nmtInternalKB` × 1024, P − B0): 30.10 / 70.13 / 120.16 / 220.16 / PC 59.18 / SC 60.64 MiB (`recorded-only.txt` gives the same `[B` parts); unit heap per call from `lines-TestCallQueueLengthCap.txt` (L = 200: 210,791,784 / 201 = 1,048,715 B). |
| 3. Matched row | yes | `CQ HOLD` lines of `L200/cq-main.out` (`rejected_tooBig=190 … pending=210`), `PC/cq-main.out` (`351 tooBig_bytes=351 … pending=49`, first message "is hbase.ipc.server.max.callqueue.size too small?"); `L200/samples.txt` 121 samples with `numCallsInGeneralQueue=200`. |
| 4. Excluded rows | yes | Every upper bound re-checked: window maxima equal the plateaus (L, 10, 20, 20, 39, 100); `O52-CSUM` max 51; `O52-O2`/`O4` accepted 0; L50 first refusal "too many items queued ?" (count check, not byte check). |
| 5. Observed vs. inferred | yes | `recorded-only.txt`: `[B` P2 − P within ±0.5 MiB everywhere while `[C` moved by up to 59.2 MiB; the frozen ΔM never used `Total`. |
| 6. Deviations and gaps | yes | All changes are pre-freeze amendments A1–A6 in `run1/case-amended.FROZEN.md`; no post-reading change to any script (md5 in `FREEZE.txt` equal on both machines). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (seven unit values, four cluster values), disallow evidence at server and client, memory exactly one request per unit of L and flat past the limit, positive (byte cap) and size controls as frozen, online lowering and refused raise. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings; every part of §5.1 is settled from run 1; the result
confirms the case (no refutation, no bypass).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested:** "When the RPC handlers are saturated and the clients offer more concurrent requests than the queue admits:
the number of calls waiting in a general call queue stays at most `hbase.ipc.server.max.callqueue.length` (plus at most the
number of concurrent dispatching threads); the RegionServer memory held by those queued requests is therefore proportional
to the key: about `numQueues × limit × request size`; lowering or raising the key, at restart or online within the hard
limit, lowers or raises that memory accordingly." (B1.)

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1; A3 bands all met, frozen script) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; A6 bands all met, frozen script) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); run anyway as PC: the byte cap of 50 MiB held 39 queued calls and
59.2 MiB where the count cap alone at L = 200 held 200 calls and 220.2 MiB.

**Notes for the owner.**
- With `SimpleRpcServer` and the allocator pool off, each queued 1 MiB put holds exactly one heap frame (1,048,576 + ≈ 140 B),
  so the memory capped is L × request size per call queue, as the case says; with the default `NettyRpcServer` orders 41 and
  43 measured ≈ 2 × (power-of-two cumulation runs). The server implementation sets the per-call factor, the key sets the count.
- The case's memory figures leave out the value copy each **running** put holds (`ProtobufUtil.toPut`): 10 handlers × 1 MiB =
  the 20 MiB intercept (10 frames + 10 copies). It does not depend on L.
- `update_config` (AdminService) is executed by a general-queue handler (`RpcServer.default.FPBQ.Fifo.handler=5/6` in the
  reload lines): on a RegionServer whose general queue is full it would itself be refused or wait, so lowering the limit
  online under overload needs a free slot (as order 41 found).
- The non-atomic check overshoots by one in practice (unit: 51 at L = 50 in 5 of 20 repeats with 8 dispatchers), far below
  the documented bound.

**Feedback filed:** section D "Stage-4 feedback" of `case-amended.md` (2026-12-08); amendments A1–A6; to be committed by the
coordinator.
