# hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 18:15:20 EST (A1–A7); unit tier 16:15:24–16:16:39 MST; cluster
> tier 16:16:39–16:49:29 MST (starts L10, L100, L250, L400, PC, SC); self-checked; no run 2. The frozen cluster analysis
> script crashed on one failed JMX sample after the readings; its v2 (that sample skipped, no band changed) was run beside it
> (§3 D1, owner call). Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: every call queue held
> exactly L calls (unit: L = 10/100/250/400 with one dispatcher; hard-only, i.e. line 62 alone, exactly max(L, 250) = 250/250/250/400;
> cluster: plateau 10/100/250/400, 689/599/449/299 of 700 puts refused with `CallQueueTooBigException` at server and client),
> and the memory the queued requests held followed L (unit 1.0001 MiB per 1 MiB call; cluster ΔM 16.6 / 60.8 / 136.9 / 209.1 MiB,
> slope 0.495 MiB per 256 KiB request, R² = 0.9999); an online raise to 1000 stayed at 50 with the hard-limit WARN.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A7 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous/run1/` (`unit/`, `cluster/<start>/` for L10 L100 L250 L400 PC SC, `cluster/cluster-run-*.log`,
  `cluster/analyze-cluster-v1-frozen.txt`, `cluster/analyze-cluster-v2.txt`, `cluster/recorded-only.txt`, `prefreeze/`,
  `FREEZE.txt`, `case-amended.FROZEN.md`, `known-answer-results.txt`, `known-answer-v2.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc99` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/`
  (`unit/`, `cluster/out/<start>/` with the HBase daemon logs, GC log, gzipped full histograms and NMT summaries,
  `cluster/cluster-run-*.log`, `run1-chain.out`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38` (last changed in `6a530f087`); sha256 as filed `2910d331b312de45614f41bc996fae6d0e411d0aa7a44e3eb6e5a8155ee772b5` (`case-as-filed.md`). **Frozen** after the audit's amendments A1–A7: sha256 **`7af68febfbb47f4430fda6d44dd8bb12e8e7732203297ccdf72f3356a85b0428`**, 2026-12-08 18:15:20 EST (epoch 1796771720), before any reading (`run1/case-amended.FROZEN.md`; hashes and the harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the unit test-compile (`run1/prefreeze/unit-run-precheck.log`), `cluster-run.sh precheck` (distribution copy, gate jar, `CqFlood --selftest`), `setup` (table `cq`) and `instcheck` (L = 10, 5 × 1 KiB puts with the gate closed: below the limit, no claim reading; `run1/prefreeze/`), and `known-answer.py` on hand-made inputs (`run1/known-answer-results.txt`). Section D was added after the verdict, so the final `case-amended.md` hash differs (`c0626ef47d31d4afe513c88272623dd40a3734577e1c44619ed093e785bf2711`; sections A–C identical to the frozen copy). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous/): `TestCallQueueHardLimit.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`, one ordered `@Test`), `unit-run.sh`, `cluster-run.sh` (precheck / setup / instcheck / cluster &lt;name&gt; / all), `cq/SlowPutGate.java` (gate coprocessor, as filed), `cq/CqFlood.java` (driver; `--selftest` classifier), `jmxread.py` (1-s JMX sampler), `analyze.py` (the frozen bands), `analyze-v2.py` (post-reading amendment, §3 D1), `known-answer.py` + `known-answer/` (analysis-script freeze), `amend.py` (writes A1–A7 into the filed text), `fetch.sh`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `BalancedQueueRpcExecutor("default.BQ", 1, "fifo", L)` not started, one queue, L ∈ {10, 100, 250, 400}: normal and hard-only (line 59 disabled) with one dispatcher, D = 400 (550 at L = 400); 16 dispatchers × 20 repeats; memory arms with 1 MiB payloads (normal, and hard-only at L = 10); payload control S = 0; drain control. Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`-Xms2g -Xmx2g`, G1, NMT), FIFO `FastPathBalancedQueueRpcExecutor` with one handler held by the gate coprocessor, 8 Netty workers, byte cap 1 GiB; 700 × 256 KiB puts per sub-run at L ∈ {10, 100, 250, 400} (L = 10 is the computed default for one handler; 100 added by A4); race with 8 connections at L = 10 and 250; online 400 → 50 → 1000; positive control (byte cap 32 MiB), size control (1 KiB values), drain control (≤ 10 in flight). Optional deadline-queue unit variant not run. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 (A1–A7, frozen 18:15:20 EST) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | Estimate, A2, B1: a count of queued `CallRunner`s, each keeping its request frame (a count with a derivable byte size: one request each) — RegionServer heap/direct memory held by waiting requests. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b {10, 100, 250, 400}, B3b {10, 250, 400}; with one handler the computed default is 10 (`RpcExecutor.java:164-167`); A4 adds 100 to the cluster for a four-point dose-response; 400 crosses the 250 floor. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB-granular, orders 16/26) and Mockito mocks (retain invocations) → **A2** (Proxy stub holding the payload, in-JVM `jcmd GC.class_histogram`). Cluster filed `jmap -histo:live \| head -20` `[B` only: misses pooled direct frames and cuts `Total` → **A5** (ΔM = histogram `Total` + NMT `Internal`). |
| A. Core question | usage driven to the limit and past it | Met | D ≥ cap + 150 (unit), N = 700 > L + 1 for every L (cluster); race and online sub-runs 700 each. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (drain, payload, reference test, positive byte-cap control, size control, executor identity). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact in B2f/B3f; memory "± 10 %" (unit) and "60-130 / 95-200 MiB of `[B`" (cluster) without a retained-copy count or allowance — the cluster upper bound (2×) sits exactly on the power-of-two cumulation ratio r = 2.0 that source predicts. **A3, A7**: bands from a counted retained-copy list with stated allowances; race D at L = 400 fixed (550 → 560, not divisible by 16); PC plateau stated as 126 (127 admitted). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for over-limit, flat memory, online raise/lower, byte cap binding, limit not reached; no verdict mapping (which miss gives Refuted / Partial / Not confirmed). **A3, A7** add it. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Plateau = L across four L; disallow: `dispatch` false → `CallQueueTooBigException` counted by the client and by `exceptions.callQueueTooBig` (`ServerRpcConnection.java:656-667`); hard-only arms isolate the line-62 `offer` refusal. |
| B. Logic | alternative explanations and their controls | Partly → Met | Byte cap high + byte-cap positive control; size control; reference test. The filed cluster drain control ("gate present from the start: no rejections") cannot be predicted: 700 concurrent puts against one running handler overflow L = 10 by arrival rate → **A7** redefines it (≤ 10 in flight; unlimited run recorded only). Unit drain control paced (**A2/A3**). Discarded warm-up arm (unit) and sequential warm-up (cluster) added. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), `-DargLine` (replaces HBase's whole argLine, `pom.xml:785`), `start-hbase.sh` (ssh to localhost fails), `hbase classpath` (shaded; the coprocessor does not compile), `HBASE_OPTS` unset (CMS on JDK 8), one conf for master and RS (the master would get one handler) → **A1, A4**. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | JMX every 2 s (values cached ~10 s), windows, reading times, client classification (count cap vs byte cap) not pinned → **A5, A6**. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3 online, the node's built 2.6.7 distribution and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Largest hold 401 × 256 KiB (≈ 200 MiB with r = 2) in a 2 GiB RS heap, under the 1 GiB byte cap; unit 400 × 1 MiB in a 2200m fork; ≈ 5 min per start; < 2 GB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BalancedQueueRpcExecutor.java:54-63`; `FastPathBalancedQueueRpcExecutor.java:65-74`; `FastPathRpcHandler.java:46-74`; `RpcExecutor.java:59-61, 111-114, 156-207, 209-211, 229-238, 450-471`; `ServerRpcConnection.java:400-413, 581-590, 595-625, 656-667`; `CallRunner.java:57-71`; `NettyRpcFrameDecoder.java:95-104`; `HeapByteBufAllocator.java:36-53`; `NettyEventLoopGroupConfig.java:41, 63-69`; `NettyRpcServer.java:94, 290-315`; `MetricsHBaseServerWrapperImpl.java:38-51`; `TestSimpleRpcScheduler.java:547-582`; `pom.xml:728-743, 785`. All as cited (the filed `ServerRpcConnection.java:659-667` is the else branch at 660-667). |

**Retained copies and noise counted before the freeze (A3, A7).** Unit: the payload once per accepted call (held by the stub,
reached from the `CallRunner` in the queue), ≈ 110 B of objects per call; band L × 1,048,592 B −2 MiB / +4 MiB. Cluster: the
frame is a `readRetainedSlice` of the decoder cumulation, grown to the next power of two out of 4 MiB pooled heap chunks, so a
256 KiB + 132 B frame pins a 512 KiB run (r ≈ 2.0, never below 1.0); the parsed request aliases the frame (`unsafeWrap` +
`enableAliasing`), so the value is not copied; allowance −16 / +32 MiB (heap-chunk granularity, a 4 MiB direct chunk, RS
background). Recorded only: W, DRU, `[B`, VmRSS, NMT total, memstore, ΔM at P2 and in race/online, final client counts.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy, no `mvn install`, no `-DargLine`, online `mvn -pl hbase-server test`, surefire counts, `TestSimpleRpcScheduler` reference | Applied 2026-12-08, uncommitted (frozen) | Shared `~/.m2`; `-DargLine` would replace HBase's argLine |
| R2 (A2) | Unit instruments: Proxy stub holding the payload; histogram via `jcmd`; discarded warm-up arm; race D = 560 at L = 400; added memory arm MH (hard-only, L = 10); controls P0 and paced DR (DRU recorded) | Applied 2026-12-08 | Real resource; TLAB-granular reading; Mockito retention; line 62's own memory cap |
| R3 (A3) | Unit bands from a retained-copy count; verdict mapping | Applied 2026-12-08 | "± 10 %" had no basis; no verdict mapping |
| R4 (A4) | Cluster runbook: distribution copy, `hbase-daemon.sh`, two conf dirs, G1 explicit, `-Xms2g`, NMT, `--internal-classpath`, `DisabledRegionSplitPolicy`, L = 100 added | Applied 2026-12-08 | ssh to localhost fails; shaded classpath; CMS default; a fourth dose point |
| R5 (A5) | Cluster instruments: `CqFlood` details and classifier (count cap vs byte cap), sequential warm-up, 1-s JMX, ΔM = `Total` + NMT `Internal` | Applied 2026-12-08 | `[B` misses direct frames; `head` cuts `Total`; JMX cache |
| R6 (A6) | Procedure per start with exact reading times; `update_config` sent with the gate open and the queue empty | Applied 2026-12-08 | Timing unpinned; order 41 defect D1 (NORMAL-priority admin RPC) |
| R7 (A7) | Cluster bands, race/online/PC/SC/drain bands, verdict mapping; drain control redefined | Applied 2026-12-08 | Filed ranges had no allowance; filed drain control not predictable |
| R8 | B2a/B3a build commands, `jmap … \| head`, the filed drain control, the "≈ 127" PC plateau, `ServerRpcConnection.java:659-667` | Left for stage 3 (recorded in A1–A7 and section D) | Wording of the stage-3 design; the run uses A1–A7 |

### Analysis scripts at freeze

Tested on hand-made known-answer inputs (`harness/known-answer/<case>/`, built by `known-answer.py`) before the first
reading; output `run1/known-answer-results.txt` (KNOWN-ANSWER ALL OK). One change before the freeze: the server-counter
baseline became "last sample strictly before the gate closed" (the first known-answer run failed `cluster-pass` on it).

| File | sha256 | Known-answer inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` (unit) | `7eeb849722f0540e942bb53797e0cde67cb2bf165d6f52702b42a07d15f2a584` | `unit-pass` / `unit-marker` (echoed `O43-H … accepted=999` not at line start, `O43-HX`, bare `O43-N`) / `unit-refute` (H L=10 accepted 260) / `unit-count` (N L=100 accepted 99) / `unit-harness` (M L=250 heap +3 kB) / `unit-invalid` (TestSimpleRpcScheduler 0 tests) | Confirmed / Confirmed / Refuted / Partial / Not confirmed (harness) / Not confirmed (invalid) | same, all OK |
| `analyze.py` (cluster) | (same file) | `cluster-pass` / `cluster-marker` (`CQ HOLD_END`, `JMX epoch=abc`, malformed MARK) / `cluster-refute` (L250 plateau 260) / `cluster-control` (PC plateau 125) / `cluster-invalid` (L100 no instantiation line) | Confirmed / Confirmed / Refuted / Partial / Not confirmed (invalid) | same, all OK |
| `known-answer.py` | `3bfaaae7221b7925d113aeb47cc4d195ea9c865070edb066a2ae0d9d9df76975` | builds the inputs above | — | — |
| `jmxread.py` (sampler; not a parser of verdicts) | `e0fd85f873f0cf8b565499eacd5b0c0165fb38d54abda4a9e1cb1c786aad5a1d` | instrument check `cluster/out/instcheck/samples.txt` (37 samples) | — | — |
| `cq/CqFlood.java` (client classifier) | `3c49503aea191571b03e29279e67a36a29c06a7010fa59d7a214bcfb3ef37483` | `CqFlood --selftest`, 7 hand-made exceptions (tooBig ×3, tooBigBytes, dropped, other ×2) | per case | SELFTEST ALL OK (`run1/prefreeze/cq-selftest.txt`) |
| `analyze-v2.py` (**after the readings**, D1) | `71a9f86703e58d42f136f91b1cc0603dadc9c365c0e8a48adb2dbdcde856428a` | `cluster-na` (`cluster-pass` with one all-`NA` sample in the `on50` window) and the frozen set | v1: crash (no verdict); v2: Confirmed; frozen set: frozen verdicts | same (`run1/known-answer-v2.txt`) |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Freeze 18:15:20 EST (16:15:20 MST). Unit tier 16:15:24–16:16:39 MST; cluster tier 16:16:39–16:49:29 MST; trim and checks 16:55 MST. |
| Node (CloudLab name and type) | `pc99` (hostname `node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o43 throughout (`jingsong-hbase-s4 o43 … Tue Dec  8 06:00:35 PM EST 2026`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, every daemon and the client (the node's default `java` 11 not used) |
| Ant (`ant -version`) | n/a (HBase: Maven 3.6.3, online, `-Dhadoop.profile=3.0`) |
| Local source copy | `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/src`, from the repository's `systems/hbase/source/` (rel/2.6.7) with `copy-source.sh` (`run1/copy-source.log`); the cluster used a copy of the node's build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3, built 2026-12-07); neither original touched |
| Case-file commit / harness commit | case file at `6a530f087` (repository HEAD `30de2bb38`); harness uncommitted (md5 in `run1/FREEZE.txt`) |
| Storage for node data | `/mydata` on `pc99`, ext4 (`/dev/mapper/emulab-node4--bs`, 753 GB, 687 GB free) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/` — kept after trimming: harness, conf, script logs, per-start readings, daemon and GC logs, gzipped histograms, unit surefire output; source copy, distribution copy, HBase data/WAL/ZK, compiled classes deleted; **8.0 MB**, nothing running (no java process, no listener on 2181/16000/16010/16020/16030, no user process; checked 16:55 MST). `/mydata/s4/NODE-LOCK` left for the coordinator. |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | Run 1, cluster tier, analysis (after the readings) | `analyze.py cluster` (frozen analysis script; instrument) | One 1-s JMX sample in the L400 `on50` window (epoch 1796773054.357, t0 + 49 s, 1 s after the `on50.P` histogram's full GC) is a failed read: every field `NA` (`jmxread.py` 5-s timeout); a second such sample, in L10 between the drain and drainU sub-runs, lies outside every banded window. The frozen script compares `None` with a float and crashes with a `TypeError` before the online, drain, PC and SC checks; it printed PASS for every check before the crash and gives no verdict line (`run1/cluster/analyze-cluster-v1-frozen.txt`). | `analyze-v2.py` = the frozen script plus one filter: a sample with `numCallsInGeneralQueue=NA` is dropped as missing. No band, window or mapping changed. Known-answer: v1 crashes and v2 gives Confirmed on `cluster-pass` with one NA sample put in the `on50` window; v2 gives the frozen verdicts on the frozen known-answer set (`run1/known-answer-v2.txt`). Both outputs kept (`analyze-cluster-v1-frozen.txt`, `analyze-cluster-v2.txt`). | Amendment after a reading: frozen script kept, v2 run beside it, owner call (filing.json), 2026-12-08. The readings were not re-taken; the self-check (§5.1) re-read the `on50` window by hand (58 good samples, all 50 / active 1). | none (analysis script only; `harness/analyze-v2.py`, sha256 `71a9f867…`) |

No step of the runbook failed as written; no tier was restarted.

## 4. Run 1

**Scope:** both tiers, every value in §1. **Command log:**
`hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous/run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-all.log` and `run1/cluster/cluster-run-cluster-<start>.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestCallQueueHardLimit.txt`, judged by the frozen `analyze.py unit` → `run1/unit/analyze-unit.txt`;
one `byte[1048576]` = 1,048,592 B)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire | `TestCallQueueHardLimit` 1 test, 0 failures, 0 errors, 12.1 s; reference `TestSimpleRpcScheduler` 16 tests, 0 failures, 0 errors | `run1/unit/org.apache.hadoop.hbase.ipc.*.txt`, `unit-run-run.log` |
| Setup (validity) | every arm `default.BQ.Fifo`, 1 queue, `LinkedBlockingQueue` of capacity max(L, 250), `currentQueueLimit` L (or 2147483647 hard-only); fork `-Xmx2200m -Xms1000m`, Parallel GC | `analyze-unit.txt`, `O43-JVM` line |
| N normal, T = 1, L = 10 / 100 / 250 / 400 | accepted = queue length 10 / 100 / 250 / 400; rejected 390 / 300 / 150 / 150; first refusal at L + 1; no accept after a refusal — **PASS** | `analyze-unit.txt` |
| H hard-only (line 62 alone), L = 10 / 100 / 250 / 400 | accepted = queue length **250 / 250 / 250 / 400**; rejected 150 each; first refusal at cap + 1 — **PASS** | same |
| R 16 dispatchers × 20 repeats | L = 10: 10–11 (11 in 3 of 20); L = 100: 100–101 (101 in 2 of 20); L = 250: 250 in all 20; L = 400: 400 in all 20 (D = 560) — **PASS** | same; `O43-RSUM` lines |
| M memory, 1 MiB payloads, L = 10 / 100 / 250 / 400 | accepted L; `summaryBytes` = L × 1,048,576 exactly; heap rise 10,487,072 / 104,870,584 / 262,176,024 / 419,488,616 B = 1.0001 MiB per call, each inside [L × 1,048,592 − 2 MiB, + 4 MiB] — **PASS** | same |
| MH memory, hard-only, L = 10 | accepted 250, `summaryBytes` 262,144,000, heap rise 262,176,024 B — **PASS** | same |
| P0 payload control (S = 0, L = 400) | accepted 400, `summaryBytes` 0, heap rise 51,232 B (band −2 / +4 MiB) — **PASS** | same |
| DR drain control (started, paced) | 400 accepted, 0 rejected, 400 ran, queue 0, max queue seen 1 — **PASS** | same |
| recorded only | W (warm-up) heap rise 10,654,864 B; DRU (started, unpaced): 11 accepted, 389 rejected, 11 ran — one no-op handler does not keep up with a tight dispatch loop | `lines-TestCallQueueHardLimit.txt` |
| Unit verdict line | `VERDICT unit: Confirmed - caps (fails: none)` | `run1/unit/analyze-unit.txt` |

**Cluster tier** — 16:16:39–16:49:29 MST (`run1/cluster/cluster-run-all.log`), judged by the frozen `analyze.py cluster`
(crashed at the online checks, D1: `run1/cluster/analyze-cluster-v1-frozen.txt`, every check before the crash PASS) and by
`analyze-v2.py cluster` → `run1/cluster/analyze-cluster-v2.txt`. Main window = 1-s JMX samples in [t0 + 30 s, t0 + 179 s);
ΔM = (histogram `Total` + NMT `Internal`) at P (t0 + 30 s) − at B0; per-start files in `run1/cluster/<start>/`
(`samples.txt`, `jmx-points.txt`, `mem.txt`, `mem-<sub>.<reading>/`, `cq-*.out`, `marks.txt`, `rs-*.txt`, `rs-log-excerpt.txt`).

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all starts | validity (A7) | RS log `Instantiated default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=L, handlerCount=1`; `Using …HeapByteBufAllocator`; `/conf` L, handler 1, factor 0.1, worker 8, byte cap; RS `-Xmx2g -Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`; warm-up 22/22 ok; `numActiveGeneralHandler` = 1 in all 149 main-window samples | PASS every start | `<start>/rs-instantiated.txt`, `rs-allocator.txt`, `rs-conf-keys.txt`, `rs-cmdline.txt`, `samples.txt` |
| L = 10 (default for 1 handler) | A (main) | plateau / server, client rejected / pending / `queueSize` / ΔM | **10** (max 10) / 689, 689 / 11 / 2,885,113 B / **16.6 MiB** (heap 12.6 + Internal 4.0), band [−13.2, 38.0] | `L10/` |
| L = 100 | A | same | **100** / 599, 599 / 101 / 26,490,583 B / **60.8 MiB** (56.8 + 4.0), band [9.2, 87.6] | `L100/` |
| L = 250 (soft = hard) | A | same | **250** / 449, 449 / 251 / 65,833,157 B / **136.9 MiB** (132.9 + 4.0), band [46.8, 170.1] | `L250/` |
| L = 400 (soft = hard, above the floor) | A | same | **400** / 299, 299 / 401 / 105,175,757 B / **209.1 MiB** (205.1 + 4.0), band [84.2, 252.6] | `L400/` |
| L = 10…400 | A | C5 ΔM against L + 1 | slope **0.495 MiB per slot** (= 1.98 × 256 KiB), intercept 11.3 MiB, R² = 0.99989 (band [0.25, 0.55], R² ≥ 0.95) | `analyze-cluster-v2.txt` |
| L = 10 | B (race, 8 connections) | plateau / rejected / pending | **10** (max 10; band 10–17) / 689 server and client / 11 | `L10/`, `analyze-cluster-v2.txt` |
| L = 250 | B (race) | same | **250** (max 250) / 449 / 251 | `L250/` |
| L = 400 → 50 online | C (on50) | reload / plateau / rejected / pending | "Reloading the configuration from disk." 23:36:26 UTC on `RpcServer.default.FPBQ.Fifo.handler=0`; plateau **50** (max 50) / 649 server and client / 51 | `L400/reload-lines.txt`, `L400/` |
| 50 → 1000 online | C (on1000) | reload, WARN / plateau / rejected | second reload 23:38:42 UTC; one WARN `Requested soft limit 1000 exceeds queue hard limit/capacity 400. A region server restart is required to grow the underlying queue.` (23:38:43 UTC, none other); plateau stays **50** / 649 / 51 | `L400/warn-lines.txt`, `L400/` |
| L = 10, gate open | drain control | ≤ 10 in flight | 700 ok, 0 rejected, 0 other; `numCallsInGeneralQueue` ≤ 9 | `L10/cq-drain.out`, `samples.txt` |
| L = 400, byte cap 32 MiB | positive control PC | plateau / rejected / `queueSize` / ΔM | **126** (max 126) / 573 server, 573 client, all 573 with "is hbase.ipc.server.max.callqueue.size too small?" / 33,309,941 B (= 127 × 262,283) / 72.6 MiB, band [15.8, 101.9] — against 400 calls and 209.1 MiB without the byte cap | `PC/` |
| L = 400, 1 KiB values | size control SC | plateau / rejected / `queueSize` / ΔM | **400** / 299, 299 / 464,632 B / **9.0 MiB** (4.9 + 4.1), band [−16.0, 32.9] — against 209.1 MiB with 256 KiB values | `SC/` |
| all | recorded only | ΔM P2 − P; `[B`; after the gate opened; race/online ΔM; drainU | P2 − P within ±0.25 MiB in every start (flat while further puts kept failing); `[B` rise ≈ heap rise; after the gate opened every admitted put completed (done_ok = L + 1; FIFO does not drop); race ΔM L = 10: heap 0.7 + Internal 12.0 MiB, L = 250: heap 1.1 + **Internal 140.0 MiB** (with 8 connections the held frames sat in pooled direct memory, about the same total as main's 136.9 MiB on heap); online ΔM on50 32.5 MiB, on1000 32.4 MiB (51 calls); drainU (gate open, 700 unpaced puts at L = 10): 155 ok, **545 refused** | `run1/cluster/recorded-only.txt` |
| — | verdict lines | | frozen v1: crash at `L400/on50`, no verdict (all earlier checks PASS); v2: `VERDICT cluster: Confirmed - caps (fails: none)` | `analyze-cluster-v1-frozen.txt`, `analyze-cluster-v2.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Valid. Every start ran a fresh RegionServer whose log names the FIFO fast-path executor with
   `maxQueueLength` = L and one handler, the heap allocator, and the G1/NMT command line [observed: `run1/cluster/<start>/rs-instantiated.txt`,
   `rs-allocator.txt`, `rs-cmdline.txt`, `rs-conf-keys.txt`]. The gate held the only general handler in every window sample
   [observed: `<start>/samples.txt`, `analyze-cluster-v2.txt`]. The limit was reached and passed: 700 puts against L + 1
   admitted [observed: `<start>/cq-main.out`]. The byte cap (1 GiB) did not bind: no `tooBig_bytes` outside PC and
   `queueSize` ≤ 105.2 MB [observed: `L400/samples.txt`]. Both online updates were applied [observed: `L400/reload-lines.txt`].
   Unit: every executor had the expected limit, hard limit and capacity; both surefire classes passed [observed:
   `run1/unit/analyze-unit.txt`]. Two JMX samples of the run failed (all fields `NA`): one in the L400 `on50` window (D1; 58 good samples remain there) and one in
   L10 outside every banded window [observed: `L400/samples.txt` and `L10/samples.txt`, line 275 each].
2. **Readings.** Every count is exact, not just inside a band. Cluster memory is ≈ 2 × the request size per queued call
   (0.52–0.60 MiB per 256 KiB request for L ≥ 100; 1.5 MiB per slot at L = 10, where 4 MiB pooled chunks and the 4 MiB direct
   chunk weigh most), as the source count predicted (power-of-two cumulation run per frame) [observed: `analyze-cluster-v2.txt`;
   inferred: the 2× ratio is the 512 KiB run per 256 KiB + 139 B frame, from `NettyRpcFrameDecoder.java:103` and Netty's
   `calculateNewCapacity`]. The unit heap is exactly 1.0001 MiB per 1 MiB call: the probe holds only the payload
   [observed: `run1/unit/analyze-unit.txt`]. The soft-check race overshoot appeared in the unit tier (L = 10: 11 accepted in
   3 of 20 repeats; L = 100: 101 in 2 of 20) and never at L ≥ 250 [observed: `O43-RSUM` lines]; not in the cluster race
   [observed: `L10/samples.txt`].
3. **Matched row.** B2g row 1 ("Accepted counts match B2f; hard-only stops at max(L, 250) — claim supported: line 62 caps
   the queue at `queueHardLimit`, line 59 at L"): N = L, H = 250/250/250/400, R within its bands [observed:
   `analyze-unit.txt`]; and B2g row 5 ("`heapDelta` ≈ accepted × S and grows with L up to the hard limit"): 1.0001 MiB per
   call at L = 10…400 and 250 MiB in the hard-only arm [observed: same]. B3g row 1 ("Plateau = L, rejections = 700 − 1 − L,
   byte[] grows ≈ L × S — claim supported: the key caps queued calls and thereby queued-request heap"): plateau = L, 699 − L
   rejected at server and client, ΔM linear in L (slope 0.495 MiB per slot, R² 0.9999) [observed: `analyze-cluster-v2.txt`].
   B3h controls as frozen: PC binds at 126 with the byte-cap message; SC 9.0 MiB at the same count; drain control 0 rejected
   [observed: `PC/`, `SC/`, `L10/cq-drain.out`].
4. **Excluded rows.** B2g row 2 (hard-only accepts more than max(L, 250)): no — exactly 250/250/250/400. B2g rows 3-4 (race
   above L at L ≥ 250, above 250 at L < 250): no — 250 and 400 in all 20 repeats, maximum 11 and 101. B2g row 6 (heap flat):
   no — 1.0001 MiB per call. B3g row 2 (plateau above max(L, 250) or above L + C − 1): no — main = L, race 10 and 250.
   B3g row 3 (plateau = L but memory not growing with L): no — 16.6 → 209.1 MiB. B3g row 4 (online raise accepts > 400): no —
   stayed 50 with the WARN. B3g row 5 (online lower not effective): no — 50. B3g row 6 (no rejections, plateau < L): no.
   B3g row 7 (rejections with "max.callqueue.size too small?" outside PC): no — `tooBig_bytes` 0 in every main/race/online
   sub-run. No row is Refuted.
5. **Observed vs. inferred.** The verdict rests on observed counts and memory readings. Inferred: (a) the reason for the
   2× memory per request (power-of-two cumulation runs), which explains but does not set a band; (b) that the frozen
   script's crash is an instrument artefact and not a reading: supported by the sample itself (all fields `NA`, 1 s after a
   full-GC histogram) and the 58 neighbouring samples [observed: `L400/samples.txt`, `L400/marks.txt`]; (c) that line 62 is
   the operative check at L ≥ 250 in the cluster (soft = hard there, so the two checks cannot be told apart at runtime; the
   unit hard-only arms show line 62 alone stopping at exactly cap).
6. **Deviations and gaps.** The cluster verdict comes from `analyze-v2.py` (D1), an amendment after the readings; the frozen
   script agrees on every check it reached. One RegionServer, one handler, one call queue: the cap is per queue and the
   multi-queue total was not run. The cluster race never showed a soft-limit overshoot (8 connections over 8 event loops), so
   in the cluster line 62 is never seen stopping something line 59 let through; that is shown only by the unit hard-only and
   race arms. With L < 250 the hard limit (250) is never reached in the cluster. Optional deadline unit variant not run.
7. **Core question.** Usage followed the constraint and the constraint caps it: queued calls stop exactly at L for
   L = 10…400 in both tiers (parts 1, 3), every call beyond is refused with `CallQueueTooBigException` (part 3), and the
   memory those calls hold rises linearly with L — exactly the payload in the unit tier, ≈ 2 × the request size per call
   (0.495 MiB per 256 KiB request) in the RegionServer — and stays flat while further requests arrive (parts 2, 3). The target
   check, line 62's bounded `offer`, holds the queue at exactly max(L, 250) when line 59 is off (unit H, MH) and is what stops
   an online raise: 1000 requested online leaves the limit at 50 with the hard-limit WARN (part 4).

**Conclusion (one line):** unit B2g rows 1 and 5 and cluster B3g row 1 — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster/L250/rs-instantiated.txt` (`maxQueueLength=250, handlerCount=1`, `LinkedBlockingQueue`), `L250/rs-cmdline.txt`, `L250/rs-conf-keys.txt` (worker 8, factor 0.1), `L400/reload-lines.txt` (2 lines, handler 0), and the validity PASS lines of `analyze-cluster-v2.txt` for all six starts. |
| 2. Readings | yes | Recomputed ΔM for every start from `<start>/mem.txt` (histTotal + nmtInternalKB × 1024): 16.6 / 60.8 / 136.9 / 209.1 / PC 72.6 / SC 9.0 MiB; unit heap per call from `lines-TestCallQueueHardLimit.txt` (10,487,072 / 10 = 1,048,707 B). |
| 3. Matched row | yes | Last `CQ HOLD` lines of `<start>/cq-main.out` (L10 `rejected_tooBig=689 … pending=11`, L400 `299 … 401`); `O43-H` lines accepted 250/250/250/400. |
| 4. Excluded rows | yes | Every upper bound checked; online `on1000` window values [50]; race maxima 10 and 250; `tooBig_bytes=0` in every non-PC `CQ HOLD ` counter line and 573 in all 30 PC lines (grep of `run1/cluster/*/cq-*.out`). |
| 5. Observed vs. inferred | yes | D1: a grep over all six `samples.txt` finds two `NA` samples: `L400/samples.txt` line 275 (in the `on50` window) and `L10/samples.txt` line 275 (epoch 1796772120.6, between the drain and drainU sub-runs, outside every banded window); the `on50` window holds 58 good samples, all `numCallsInGeneralQueue=50`, `numActiveGeneralHandler=1`, `callQueueTooBig` rise 649; the frozen script's output up to the crash is all PASS. |
| 6. Deviations and gaps | yes | D1 recorded in §3 with both outputs; FREEZE.txt epoch 1796771720 precedes the unit start (16:15:24 MST = epoch 1796771724) and every cluster reading. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (four L, both tiers), line 62 alone isolated (unit H/MH), disallow evidence at server and client, memory linear in L and flat past the limit, positive (byte cap) and size controls as frozen. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings; every part of §5.1 is settled from run 1; the result
confirms the case (no refutation, no bypass). The analysis-script amendment D1 changes no band and is settled by re-reading
the raw samples; it is left to the owner as a ruling, not a re-run.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested:** "Each call queue of the general executor never holds more than `queueHardLimit = max(L, 250)` calls, where L
is the effective `hbase.ipc.server.max.callqueue.length`. With a single dispatching thread it never holds more than the soft
limit L. Calls beyond the limit are rejected with `CallQueueTooBigException`. The memory held by waiting requests is therefore
≈ (number of queued calls) × (request size). It rises with L up to the hard limit and stays flat beyond it." (B1.)

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1 and 5; A3 bands all met, frozen script) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; A7 bands all met — by `analyze-v2.py`, the frozen script having crashed on one failed JMX sample, D1, owner call) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); run anyway as PC: the byte cap of 32 MiB held 126 queued calls and
72.6 MiB where the count cap alone at L = 400 held 400 calls and 209.1 MiB.

**Notes for the owner.**
- The memory held per queued request is about **2 × the request size** (0.495 MiB per 256 KiB put; order 41: 2.0 MiB per
  1 MiB put): the Netty frame is a retained slice of a power-of-two cumulation run. The case's "≈ L × request size"
  understates it by about half.
- `hbase.netty.rpcserver.allocator=heap` does not keep held frames on the heap: with 8 client connections the same 250 queued
  frames sat in pooled **direct** memory (NMT `Internal` +140 MiB, heap +1.1 MiB), with one connection on the heap (+132.9 MiB).
  A heap-only reading would miss the multi-connection case entirely.
- The cap binds without any held handler: 700 unpaced puts at L = 10 against one free handler had 545 refused (drainU,
  recorded only).
- Line 59's documented overshoot is real but small (unit: 11 at L = 10 and 101 at L = 100 with 16 dispatchers); line 62 makes
  it zero at L ≥ 250.

**Feedback filed:** section D "Stage-4 feedback" of `case-amended.md` (2026-12-08); amendments A1–A7; to be committed by the
coordinator.

## Owner ruling (2026-12-08, Jingsong)

analyze-v2.py (skips the one all-NA JMX sample) accepted; class true positive. Strict reading (frozen analyze.py only): cluster tier not settled by the frozen script (crash) → weak true positive. Rule for the paper (owner, 2026-12-08, review item 9): report both the strict (literal frozen result) and the lenient (accepted correction) counts.
