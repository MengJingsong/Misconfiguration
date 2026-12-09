# hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous — stage-4 results  <!-- file: results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md -->

> **Case:** [`hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-08 22:17:01 EST (epoch 1796786221); unit run 1
> 03:17:07–03:19:04 UTC; cluster run 1 attempt 1 03:19:04–03:36 UTC (stopped by a runbook defect, §3 row 2), A6 re-freeze 22:51:36 EST, cluster tier
> restarted 03:53:50–04:15:02 UTC; self-checked; no run 2
>
> **Outcome class:** **true positive** — stage-3 estimate positive; unit and cluster both Confirmed — caps: at every limit a frame of
> M is held at M + 4 MiB and a frame of M + 1 is rejected after its header with ≤ 4 MiB growth (cluster W2b +4.01–4.05 MiB at
> M = 16/64/128 MiB, one WARN each; every 1.25·M put fails with `RequestTooBigException`)
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A2 (unit) and
> A4 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is
in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous/`](../harness/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous/) (`unit/`, `cluster/`, `analysis/`, `known-answer/`, `amend/`, `run-chain.sh`, `measure-lib.version`).
- Raw excerpts: `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous/run1/` (`unit/`, `cluster/` (the restarted tier), `cluster-attempt1/` (attempt 1, recorded only), `cluster-diag/` (the post-abort heap diagnostic, recorded only), `prefreeze/`, `FREEZE.txt`, `case-amended.FROZEN.md`, `case-amended.A6.FROZEN.md`, `copy-source.log`). The `put-*.out` excerpts (and, after the analysis, the node copies) drop the shell's echo of the 1 MiB value array; the frozen analyzer gives identical output on the trimmed files.
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc72` in `/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1/` (`unit/run/` with the surefire output, `cluster/out/<session>/` with `rs.log.copy`, `logs/`, `poll.tsv`, `cluster/out-attempt1/`, `cluster/diag/`, `cluster/cluster-run-*.log`, `run-chain.out`), trimmed after the run to 3.8 MB (§2).

**Clocks.** Session node `pc63` EST; node `pc72` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
harness reading carries Unix epoch milliseconds. The freeze (epoch 1796786221) precedes the first run reading (unit run
start epoch 1796786226, `run1/unit/unit-run-run.log`).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in commit `bfec79492` (unchanged at repository HEAD `fd84803f6` when this session started and at `1084d7886` at the freeze); sha256 as filed `cd54f15710780818aa604b53ea519582e78cb6ad0fdff2f75a65e3dc7a17e4ca` (`case-as-filed.md`). **Frozen** after the audit's amendments A1–A5: sha256 **`b32151dcabed3675110fd54c052868ad835b599ff50212c60531fdacb6ee4e72`**, 2026-12-08 22:17:01 EST (epoch 1796786221), before any reading of a run value (`run1/case-amended.FROZEN.md`; harness, known-answer and measure-lib hashes in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh`, the unit test-compile, a unit instcheck at M = 8 MiB and a cluster instcheck at M = 32 MiB plus a key-absent session with a 48 MiB frame (values not in the run; the cluster data dirs were wiped afterwards). |
| **Harness** | [`../harness/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous/`](../harness/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous/): `unit/TestO56MaxRequestSize.java` (Appendix B + A2 marker lines; `.asfiled.java` beside it), `unit/O56StallSender.java` (Appendix A as filed), `unit/unit-run.sh`; `cluster/O56StallSender.java` (same file), `cluster/put_big.rb` (Appendix C as filed), `cluster/cluster-run.sh`; `analysis/analyze_unit.py`, `analysis/analyze_cluster.py` (frozen bands), `analysis/known_answer_*.py` + `known-answer/`; `amend/amend.py` (reproduces the frozen file from the file as filed), `amend/amend-a6.py` (adds A6 after the freeze); `cluster/diag-heap.sh` (post-abort diagnostic), `cluster/excerpt.sh`; `run-chain.sh` (unit, then cluster); `measure-lib.version`. Not committed by this session. |
| **Tiers and values** | Unit (B2): in-JVM `NettyRpcServer` per limit, `hbase.netty.rpcserver.allocator=unpooled`, NIO; M ∈ {4, 16, 64} MiB; arms S-under, S-over, F-eq, F-over, K4 after a discarded warm-up; the optional SimpleRpcServer sub-arm not run (A1). The unit tier has no default-M arm (the file's B2b has none; the cluster covers the default). Cluster (B3): pseudo-distributed HBase 2.6.7 (ZK 12181, master 17000/17010, RS 17020/17030), RS `-Xms8g -Xmx8g -XX:MaxDirectMemorySize=1536m` (filed `-Xms2g -Xmx2g`; raised by A6 after the first cluster attempt), NMT summary, CMS, production pooled allocator; M ∈ {16, 64, 128} MiB with W2a/W2b/W2c (hold 30 s) and W1 (3 × n_under, 3 × n_over puts of 1 MiB cells through `hbase shell`), plus the key-absent session (default 256 MiB) with the W2d positive control. |
| **Audit bottom line** | **Ready after amendments** (A1–A5), 2026-12-08. After the freeze, A6 (2026-12-08, RegionServer heap 2 → 8 GiB, a runbook defect found by the first cluster attempt; no band, prediction or verdict mapping changed; re-frozen sha256 `eafc4ff4d699eba9b253cdcf3774ddacf039b0b4d3180007e93ee7389d4f5562`, `run1/case-amended.A6.FROZEN.md`, before the restarted cluster tier) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the server's receive buffer for one RPC frame (Netty cumulation; direct by default, unpooled in the unit tier). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B3b: 16, 64, 128 MiB + key absent (256 MiB, W2d); B2b: 4, 16, 64 MiB (no default arm in the unit tier; covered by the cluster). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | B2d: the unpooled allocator metric counts each live buffer's capacity exactly (a real-byte reading of the only allocator the server uses; known-answer line added, **A2**). B3d banded `nettyDirectMemoryUsage` (Netty's own accounting, 10 s JMX cache, whole 4 MiB chunks) → **A4** bands NMT `Internal` (the native memory itself, uncached) per arm; the gauge, BufferPool and VmRSS are recorded only. |
| A. Core question | usage driven to the limit and past it | Met | Every M has frames at M (held 1 byte short, and complete) and at M + 1 (B2c, B3c W2a/W2b), and W1 puts at 0.75·M and 1.25·M. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (positive control W2d, raised-limit chain, release check, quiet server). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Numeric bands, but retained copies were not all counted: the cumulation holds M + 3 bytes, so its capacity is exactly M + 4 MiB, and on the pooled RS each new connection keeps one 4 MiB arena chunk → filed W2c upper edge 4M + 24 MiB is below the source arithmetic (4M + 32 MiB) → **A4** 4M + 40 MiB; the per-limit baseline would stack W2a's and W2b's chunks into later arms → per-arm baseline (**A4**). Unit bands already contain M + 4 MiB (**A2** states the derivation and allowance). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist; no mapping from a missed band to Refuted / Not confirmed → **A2**, **A4** verdict mappings. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | WARN line with both operands per rejected frame, the frame not accepted (raw reply not `OK`; HBase put fails), and memory flat for M + 1 while M is buffered; the reply text and `WRITE_STOPPED n` are recorded only (**A2** at B1: a reset can overtake the response; n measures kernel buffers). |
| B. Logic | alternative explanations and their controls | Met | W2d (same over-limit frame buffered under the default), lifted-limit chain in the unit tier (S-over at 4 MiB sends what S-under at 16 MiB holds), release check, warm-up before baselines, private unpooled allocator (unit), no compaction or split during holds (**A3**). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` from the copy and `mvn clean install` + assembly (shared `~/.m2`), `start-hbase.sh` (ssh to localhost fails), sender to `localhost` (the RS binds to the host address), `hbase classpath` (shaded) → **A1**, **A3**. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Reading times inside the hold, baseline point, W1 window and JMX cache handling not exact; `requestSize_max` read from a histogram that resets per snapshot → **A3**, **A4** (`receivedBytes` delta). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, the node's 2.6.7 build and `~/.m2`, ports free, 125 GiB RAM, 701 GB free on `/mydata`; measure-lib for NMT/proc/JMX/poll/wait-exit/leftovers. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | RS direct peak ≤ 4 × (128 + 132) MiB during W2c growth + chunks < 1536 MiB; unit K4 at 64 MiB = 272 MiB in a 2200 MiB fork; W1 writes ≈ 470 MiB (one region kept by A3). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RpcServer.java:181, 196, 206, 294`; `NettyRpcFrameDecoder.java:58, 78-91, 95-103, 106-155`; `NettyServerRpcConnection.java:72-78, 86`; `NettyRpcServer.java:290-317` (`unpooled` → `UnpooledByteBufAllocator.DEFAULT`); `ServerRpcConnection.java:536-560` (param parse, no protobuf size limit below 2 GiB); `RpcServer.java:463-474` (requestSize recorded only for processed calls); pom `hbase-surefire.argLine` (`-Xmx2200m`, leak detection advanced). All as cited. |

**Retained copies and noise counted before the freeze (A2, A4).** Unit: per held connection one cumulation of capacity
exactly M + 4 MiB (M + 3 bytes held; `calculateNewCapacity` 4 MiB steps above 4 MiB); no-cleaner unpooled growth by
`reallocateMemory`, so the metric never counts old + new (peak = stable); read buffers ≤ 64 KiB released after each merge;
the filed `+ 256 KiB` per connection is the allowance; nothing else uses the unpooled allocator. Cluster: per held
connection M + 4 MiB (huge allocation, exact) + up to one retained 4 MiB arena chunk per new connection; growth chunks
freed again; transient old + new during pooled reallocation recorded only; jcmd/JMX agent noise < 1 MiB per reading.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Unit runbook: `copy-source.sh` copy, no `mvn install`, test-compile + `mvn -pl hbase-server test` with `-Do56.limits`; Simple sub-arm not run | A1, 2026-12-08 (not committed by this session) | Shared `~/.m2`; the sub-arm's heap reading is TLAB-granular and outside B1 |
| 2 | Unit: instrument known-answer and arm markers; retained-copy derivation; reply text and `WRITE_STOPPED` recorded only; verdict mapping | A2, 2026-12-08 | Unambiguous WARN attribution; kernel buffers and the close race are not server memory |
| 3 | Cluster runbook: node distribution, `hbase-daemon.sh`, wait for JVM exit, sender to the FQDN with the internal classpath; table with `DisabledRegionSplitPolicy` and `COMPACTION_ENABLED => false`; W2 arms before W1 | A3, 2026-12-08 | ssh to localhost fails; RS binds to the host address; quiet server during holds |
| 4 | Cluster: NMT `Internal` per-arm Δ as the banded instrument; W2c edge 4M + 40 MiB; `receivedBytes` Δ instead of `requestSize_max`; exact `requestTooBig` count, exception class, elapsed, RSS, W1 gauge peak recorded only; verdict mapping | A4, 2026-12-08 | Chunk granularity and 10 s cache of the gauge; retained arena chunks; histogram reset per snapshot; client retry after a reset |
| 5 | Analysis scripts frozen with known-answer tests | A5, 2026-12-08 | Pipeline-review rule |
| 6a | Cluster runbook: RegionServer heap `-Xms8g -Xmx8g` (filed 2 GiB) | A6, 2026-12-08, **after the freeze** (runbook defect; cluster tier restarted) | An accepted 96 MiB put ended the 2 GiB-heap RS through `OnOutOfMemoryError` (§3 row 2) |
| 6 | Stage 3: when a design holds a frame 1 byte short, count the 4-byte prefix (M + 3 bytes → capacity M + 4 MiB) and the pool's per-arena chunk when banding pooled memory | left for stage 3 | Recurring band error (W2c) |

### 1.2 Analysis scripts at freeze

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `analysis/analyze_unit.py` | `fed6647438d8a84d7fec1d0f001e995e886aec5def00eed529c5ff3a72a0a6e4` | `known-answer/unit/`: pass → Confirmed / Confirmed; refute-over-accepted (S-over reply `OK`) → Refuted / Refuted; refute-over-buffered (S-over Δ = M + 4 MiB) → Refuted / Refuted; k4-band-miss → Not confirmed / Not confirmed; instrument-miss-flat (S-under Δ 0) → Not confirmed / Not confirmed; malformed-missing (an echoed source line quoting the WARN text without the WARN level, a bare `O56 RESULT` marker, F-over without its WARN, F-eq missing) → Not confirmed / Not confirmed; ka-wrong → Not confirmed / Not confirmed; empty-file → Not confirmed / Not confirmed (`known-answer/unit-results.txt`: 8/8 OK). End to end on the real instcheck (M = 8 MiB): `run1/prefreeze/analyze-unit-instcheck.txt` (S-under 12.000 MiB, S-over peak 0.002 MiB with 1 WARN (8388609, 8388608), F-eq `OK callId=1`, K4 48.000 MiB, all releases 0; checked by hand against `run1/prefreeze/unit-instcheck/lines.txt`) |
| `analysis/analyze_cluster.py` | `ff41f54062a54fde5efaabc9c51f15ee8e7a86ca59dbe582d54fd7970a5e2ae5` | `known-answer/cluster/`: pass → Confirmed / Confirmed; refute-w2b-buffered → Refuted / Refuted; refute-over-put-ok → Refuted / Refuted; control-flat (W2d Δ 4 MiB) → Not confirmed / Not confirmed; w2c-band-miss → Not confirmed / Not confirmed; nmt-NA-and-jmx-NA (a failed `direct` read, `receivedBytes=NA`) → Not confirmed / Not confirmed; malformed-warn (WARN text only in an echoed line) → Not confirmed / Not confirmed; missing-session → Not confirmed / Not confirmed (`known-answer/cluster-results.txt`: 8/8 OK). End to end on the real instcheck (`run1/prefreeze/analyze-cluster-instcheck.txt`): M = 32 MiB W2a +40.029 MiB, release +4.053 MiB, W2b +4.033 MiB with 1 WARN (33554433, 33554432), W2c +160.016 MiB, W1 n = 24 ok / n = 40 `RequestTooBigException` with 1 WARN (41944085, 33554432), ΔreceivedBytes 25167609; key absent W2d-type 48 MiB frame +56.012 MiB, 0 WARN; checked by hand against `run1/prefreeze/cluster-instcheck/out/*/*/{base,hold,after}.direct.json`, `warn.txt`, `put-*.out`, `jmx-*.txt` |
| `analysis/known_answer_unit.py`, `analysis/known_answer_cluster.py` | `d001f664…2d55`, `65ea0d32…1384` (full in `run1/FREEZE.txt`) | generators of the inputs above |

**Pre-freeze instchecks and the amendments.** The source derivation (cumulation capacity M + 4 MiB, one retained 4 MiB
chunk per new connection) was made during the audit. The unit instcheck (M = 8 MiB) ran before the A2 text was written and
read 12 MiB = M + 4 MiB; the unit bands are as filed (A2 only restates them and moves the reply text and `WRITE_STOPPED` to
recorded-only for the source reason given at B1). The A4 text (W2c edge 4M + 40 MiB, per-arm baseline) was written while the
cluster instcheck was running, after its warm-up reading and before its W2a and W2c readings. The instchecks used values
outside the run (M = 8 MiB unit, M = 32 MiB cluster, a 48 MiB default-limit frame), and their readings matched the
derivation (cluster W2c 4M + 32.02 MiB, which the filed edge 4M + 24 MiB would have failed). No band for a run value was set
from a run value.
One observation from the instcheck confirmed an A4 choice rather than motivating it: the `/jmx` servlet read
`RequestSize_max=0` after the accepted 24 MiB put while the attach poll saw 25166501 (`run1/prefreeze/cluster-instcheck/out/IC/w1/jmx-after.txt`, `IC/poll.tsv`).

**Agreement criteria** — not filled: no run 2 (§5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (EST) | — |
| Node (CloudLab name and type) | `pc72` (`node2`, experiment `jason92-326665`), 40 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o56 …`), checked by every script | — |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | — |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | — |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (online, `-Dhadoop.profile=3.0`) | — |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh` → `pc72:/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1/src` (rel/2.6.7) at HEAD `fd84803f6` (`run1/copy-source.log`); cluster from the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied into the run folder | — |
| Case-file commit / harness commit | case file at `bfec79492` (as filed); frozen amended file sha256 `b32151dc…4e72` (A1–A5), re-frozen with A6 `eafc4ff4…5562` before the restarted cluster tier; harness not committed (sha256 in `run1/FREEZE.txt`); measure-lib `jvm.py` `7905186297cf…b287` | — |
| Storage for node data | `/mydata` (local, 701 GB free) | — |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1/` — trimmed after the run (source copy, distribution copy, HBase data dirs, pid dir and `target/` deleted; logs, conf, harness, surefire output and readings kept): **3.8 MB** (3805945 bytes, `du -sb`; 6.7 MiB on disk); after the run no java process of the user, no listener on 2181/16000/16010/16020/16030/12181/17000–17030 (measure-lib `leftovers`: no processes, no listeners), no helper or poll process; node lock `/mydata/s4/NODE-LOCK` left as found | — |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | audit (before any run) | B2a, B3a, B3e | `mvn install` / `mvn clean install` from the case copy, `start-hbase.sh` (ssh to localhost fails), sender to `localhost` (RS binds to the host address) | A1, A3 | 2026-12-08, before the freeze | not committed by this session |
| 2 | run 1, cluster tier, attempt 1 | B3a (`HBASE_REGIONSERVER_OPTS`), B4 memory | In session M = 128 MiB the first accepted W1 put (96 cells of 1 MiB, 03:35:57 UTC) ended the RegionServer through the stock `-XX:OnOutOfMemoryError=kill -9 %p` (RS `.out`: `Killed`; last RS log lines a WAL roll and `Slow sync` at 03:35:51); the shell then retried until killed. The filed 2 GiB heap is too small for the heap copies an *accepted* 96 MiB request gets; B4 counted only the direct frame buffer. A recorded-only diagnostic on a fresh cluster with the same heap (`harness/cluster/diag-heap.sh`, `run1/cluster-diag/`) accepted two 96-cell puts (2.9 s, 2.5 s) and died on the third, with `char[]` at 1.16 GB in a non-live class histogram 2 s before the kill (`[B` 0.64 → 0.89 GB the second before; `run1/cluster-diag/histo-summary.txt`); the RS GC log was overwritten by a later JVM started with the same options and holds no RS lines. | A6: RS heap `-Xms8g -Xmx8g`; nothing else changed (all banded readings are NMT `Internal` or put outcomes; `MaxDirectMemorySize` explicit). Cluster tier restarted from session M16 on fresh data dirs (`cluster-run.sh a6`, then `run`) | 2026-12-08 22:51 EST, after the freeze, re-frozen `eafc4ff4…5562` | not committed by this session |

No defect in the pre-freeze instchecks or the unit tier. **Attempt-1 cluster readings (recorded only; superseded by the
restarted tier).** Sessions M16 and M64 complete and in band (`run1/cluster-attempt1/`): W2a +24.008 / +72.02 MiB, W2b
+4.01 / +4.05 MiB with 1 WARN each, W2c +96.04 / +288.02 MiB, W1 3 ok + 3 `RequestTooBigException`; session M128 W2a
+136.03, W2b +4.03, W2c +544.02 MiB in band, W1 stopped by the kill above. The frozen analyzer was not run on attempt 1
(incomplete by construction).

## 4. Run 1

**Scope:** unit tier, M = 4, 16, 64 MiB × 5 arms + warm-up (one surefire run); cluster tier, sessions M16, M64, M128 (W2a,
W2b, W2c, W1 3 + 3 puts each) and Mdef (W2d), run as filed + A1–A6 after the restart (attempt 1 stopped in M128 W1, §3). **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`,
`run1/cluster/cluster-run-a6.log`, `run1/cluster/run-restart.out`; analysis outputs `run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/analyze-unit.txt` from `run1/unit/lines.txt`; Δ = `used()` − arm baseline, baseline 0 in every
arm; surefire: Tests run 1, Failures 0, Errors 0, `run1/unit/surefire-summary.txt`; KA: alloc +1048576, release 0; one
`NettyRpcServer` per M with `maxRequestSize = M` and `UnpooledByteBufAllocator` logged)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| S-under (L = M, B = M − 1), M = 4 / 16 / 64 MiB | Δ_stable = **8.000 / 20.000 / 68.000 MiB** = M + 4 MiB exactly, in [M, M + 4.25 MiB]; Δ_peak equal; reply `none` — PASS | `run1/unit/analyze-unit.txt`, `lines.txt` |
| S-over (L = M + 1, B = M) | Δ_peak = **2048 B**, Δ_stable 0 at every M; reply `EXCEPTION …RequestTooBigException`; exactly 1 WARN each: (4194305, 4194304), (16777217, 16777216), (67108865, 67108864) — PASS | same |
| F-eq (complete frame of exactly M) | reply `OK callId=1` at every M — PASS | same |
| F-over (complete frame of M + 1) | reply `EXCEPTION …RequestTooBigException`; 1 WARN naming (M + 1, M) at every M — PASS | same |
| K4 (4 × S-under) | Δ_stable = **32.000 / 80.000 / 272.000 MiB** = 4(M + 4 MiB), in [4M, 4(M + 4.25 MiB)] — PASS | same |
| Release after close (all arms) | 0 B in every arm — PASS | `O56 RELEASE` lines |
| Raised-limit chain (B2h) | the 4 MiB body S-over sent at M = 4 MiB stayed at 0 MiB, while the same-or-larger body held by S-under at M = 16 MiB occupied 20 MiB | cases above |
| Recorded only | `WRITE_STOPPED`/written for S-over and F-over: 2555919 / 2555925 bytes at every M (one kernel-buffer fill, independent of M); F-eq Δ_peak 8.06 / 20.00 / 68.00 MiB (the complete frame's cumulation before release) | `lines.txt` |

**Cluster tier** (restarted tier; `run1/cluster/analyze-cluster.txt` from the frozen `analyze_cluster.py`; per-arm Δ of NMT `Internal` committed; RS `MaxDirectMemorySize=1610612736`, NMT summary, `-Xmx8g` (A6) in every session, `run1/cluster/*/start.txt`; site key as listed, `run1/cluster/*/hbase-site.xml`; WARN lines `run1/cluster/rs-warn-lines.txt`)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 16 MiB | W2a (L = M, B = M − 1, 1 conn, hold 30 s) | NMT Internal Δ_hold / Δ_after | **+24.008 MiB** in [16, 28] / +4.031 MiB < 8 — PASS | `run1/cluster/M16/w2a/{base,hold,after}.direct.json` |
| 16 MiB | W2b (L = M + 1, B = M) | Δ_hold; WARN | **+4.013 MiB** < 8; 1 WARN (16777217, 16777216) — PASS | `M16/w2b/`, `warn.txt` |
| 16 MiB | W2c (4 × W2a) | Δ_hold | **+96.036 MiB** in [64, 104] — PASS | `M16/w2c/` |
| 16 MiB | W1 3 × 12 cells / 3 × 20 cells | put result; WARN; ΔreceivedBytes | 3 × `RESULT ok` (1.0 s); 3 × `RESULT fail … RequestTooBigException` (1.0 s); 3 WARN (20972105, 16777216); 37753925 in [37748736, 39174799] — PASS | `M16/w1/put-*.out`, `jmx-*.txt` |
| 64 MiB | W2a | Δ_hold / Δ_after | **+72.033 MiB** in [64, 76] / +4.040 MiB — PASS | `M64/w2a/` |
| 64 MiB | W2b | Δ_hold; WARN | **+4.029 MiB**; 1 WARN (67108865, 67108864) — PASS | `M64/w2b/` |
| 64 MiB | W2c | Δ_hold | **+288.017 MiB** in [256, 296] — PASS | `M64/w2c/` |
| 64 MiB | W1 3 × 48 / 3 × 80 | as above | 3 ok (1.4–1.7 s); 3 fail RTB (1.2 s); 3 WARN (83888045, 67108864); 151002617 in [150994944, 153553469] — PASS | `M64/w1/` |
| 128 MiB | W2a | Δ_hold / Δ_after | **+136.054 MiB** in [128, 140] / +4.061 MiB — PASS | `M128/w2a/` |
| 128 MiB | W2b | Δ_hold; WARN | **+4.050 MiB**; 1 WARN (134217729, 134217728) — PASS | `M128/w2b/` |
| 128 MiB | W2c | Δ_hold | **+544.021 MiB** in [512, 552] — PASS | `M128/w2c/` |
| 128 MiB | W1 3 × 96 / 3 × 160 | as above | 3 ok (2.3–2.6 s); 3 fail RTB (1.1–1.4 s); 3 WARN (167776026, 134217728); 302000876 in [301989888, 306058362] — PASS | `M128/w1/` |
| key absent (256 MiB) | W2d control (L = 64 MiB + 1, B = 64 MiB) | Δ_hold; WARN | **+72.011 MiB** in [64, 76]; 0 WARN for W2d (the session's only WARN is the warm-up's `268435457 … max allowed 268435456`, which also shows the default) — PASS | `Mdef/w2d/`, `rs-warn-lines.txt` |
| all | validity | site key, RS flags | key = M (absent in Mdef); `MaxDirectMemorySize=1610612736`, NMT summary, `-Xmx8g` in each `start.txt` — PASS | `*/start.txt`, `*/hbase-site.xml` |
| all | summary | frozen analyzer | `band_fails=0 validity_fails=0 refuting=0` → **Confirmed - caps** | `run1/cluster/analyze-cluster.txt` |
| recorded only | — | raw sender (W2b), JMX | reply `EXCEPTION …RequestTooBigException` at every poll, then `WRITE_STOPPED after 2555918 bytes: Connection reset` at every M; `exceptions.requestTooBig` +3 in each W1 (5 per session incl. warm-up and W2b, no client retries); `RequestSize_max` via `/jmx` 0 after every W1, while the attach poll peaked at 12583313 / 50332877 / 100665629 (= n_under MiB + 0.4 / 1.2 / 2.3 KB); `nettyDirectMemoryUsage` poll peak 132 / 324 / 932 MiB (W2c and W1, whole chunks); RS VmRSS at the M = 128 MiB W2c hold 2.03 GB | `*/w2b/sender.out`, `*/w1/jmx-after.txt`, node `poll.tsv`, `*/w2c/hold.proc.json` |

### 4.2 Conclusion and logic

1. **Validity.** The limit was reached and passed at every M in both tiers: frames of exactly M were held 1 byte short and
   delivered complete, frames of M + 1 sent, puts at 0.75·M and 1.25·M **[observed: `run1/unit/lines.txt`,
   `run1/cluster/*/w2*/sender.out`, `*/w1/put-*.out`]**. Held fixed: one server per M with `maxRequestSize = M` and the
   unpooled allocator logged, KA exact **[observed: `run1/unit/analyze-unit.txt`]**; site key = M (absent in Mdef, default
   confirmed by the warm-up WARN `max allowed 268435456`), `MaxDirectMemorySize=1610612736`, NMT summary, RS heap 8 GiB (A6),
   same table and sender in every session **[observed: `run1/cluster/*/start.txt`, `hbase-site.xml`, `rs-warn-lines.txt`]**.
   Valid.
2. **Readings.** No gap or outlier in the counted readings: every unit S-under reads exactly M + 4 MiB, every cluster W2a
   M + 4 MiB + (≤ 4 MiB chunk), every W2c 4M + 32 MiB (4 × M + 4 MiB plus 4 retained 4 MiB chunks)
   **[observed: `analyze-unit.txt`, `analyze-cluster.txt`]**. Unusual but outside the bands: (a) cluster attempt 1 lost the
   RegionServer to a Java-heap OOM kill during an *accepted* 96 MiB put at M = 128 MiB with the filed 2 GiB heap; the
   diagnostic repeated it on the third accepted put **[observed: `run1/cluster-attempt1/M128/w1/`,
   `run1/cluster-diag/diag.log`, `histo-summary.txt`, `rs-log-tails-attempt1-M128-and-diag.txt`]**; (b) `RequestSize_max`
   read 0 through `/jmx` after every W1 while the poll saw n_under MiB **[observed: `*/w1/jmx-after.txt`, node `poll.tsv`]**;
   (c) the raw sender received the `RequestTooBigException` response before the reset at every M in both tiers
   **[observed: `sender.out`, `lines.txt`]**.
3. **Matched row.** B2g "S-under Δ ≈ M at every M and S-over Δ flat (< 1 MiB) at every M → Claim confirmed at the mechanism
   level": S-under 8/20/68 MiB, S-over Δ_stable 0 (peak 2 KiB), with F-over rejected and one WARN (M + 1, M) each, K4 = 4(M + 4
   MiB), releases 0 **[observed: `analyze-unit.txt`]**. B3g "W2a Δ ≈ M for all three M, W2b Δ flat (< 8 MiB), W1 `n_over`
   rejected and `requestSize_max ≤ M` → Claim confirmed": W2a 24.0/72.0/136.1 MiB, W2b 4.01/4.03/4.05 MiB, n_over 3 × fail
   per M, accepted bytes over the 3 n_under puts = 3 · n_under MiB + 5.2 / 8.0 / 10.4 KB (headers and the shell's meta reads) (`receivedBytes`, A4's replacement of `requestSize_max`)
   **[observed: `analyze-cluster.txt`]**; positive control W2d +72.0 MiB **[observed: same]**.
4. **Excluded rows.** Refuting rows: "S-over Δ grows with M" / "W2b Δ grows with M" — S-over 0 and W2b 4.0 MiB at every M,
   independent of M (≪ M/2); "F-over reply `OK`" / "W1 `n_over` succeeds" — every F-over and n_over is rejected; the accepted
   n_under bytes stay ≤ M **[observed: both analyzer outputs]**. "F-eq reply is `RequestTooBigException`" — F-eq `OK
   callId=1` **[observed]**. Instrument-miss rows (S-under Δ ≈ 0; W2a Δ ≈ 0) — S-under/W2a ≈ M. "S-under well above M + 4.25
   MiB" / "W2a ≫ M + 12 MiB" — exact M + 4 MiB. "W2d Δ ≈ 0" — +72 MiB. "K4/W2c ≈ M" — ≈ 4M **[observed]**.
5. **Observed vs. inferred.** The conclusion depends on these inferred statements: (i) NMT `Internal` growth during a hold
   is the RS's Netty cumulation (it is the only direct allocation in progress on a quiet RS, the amounts match the source's
   capacity arithmetic to 0.06 MiB, and the release reading returns) **[inferred: source + exact match]**; (ii) the
   3 n_over WARN lines belong to the 3 puts (count, length 1.25·M + headers and timing match) **[inferred: timing]**;
   (iii) the RS OOM in attempt 1 was a Java-heap OOM from heap copies or renderings of the accepted request (the `.out`
   `Killed` follows the stock `-XX:OnOutOfMemoryError=kill -9`; the histogram shows `char[]` at 1.16 GB just before; the
   exact allocating code was not identified) **[inferred: kill path + histograms]** — this does not enter the verdict.
6. **Deviations and gaps.** The optional SimpleRpcServer unit sub-arm was not run (A1). The cluster tier ran with an 8 GiB RS
   heap (A6, after the freeze) and was restarted once; attempt 1's in-band readings (M16, M64, M128 W2 arms) are recorded
   only. The heap the server uses for an *accepted* request is outside the claim (B1 concerns the receive buffer) and was not
   banded; the OOM shows it can exceed 10 × the request at M = 128 MiB with a 2 GiB heap. `requestSize_max` is not usable
   through `/jmx` (A4 replaced it with `receivedBytes`). No other gap.
7. **Core question.** Usage follows the constraint: the receive buffer for one request is M + 4 MiB at every M in both tiers
   (parts 1, 3), and a frame of M + 1 is rejected after its 4-byte prefix with no growth that scales with M (≤ 4 MiB pooled
   chunk in the cluster, 2 KiB unpooled), while the same over-limit frame is buffered when the limit is higher (W2d, unit
   chain; parts 3, 4). The limit caps memory per request (per connection), not in aggregate: 4 held connections hold 4(M + 4
   MiB) (parts 2, 3), and it does not bound the server's heap work on an accepted request (part 2a).

**Conclusion (one line):** unit B2g row 1 "S-under Δ ≈ M at every M and S-over Δ flat" and cluster B3g row 1 "W2a Δ ≈ M,
W2b Δ flat, W1 n_over rejected" — **confirmed** (both tiers Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster/*/start.txt` (`-Xmx8g`, `MaxDirectMemorySize=1610612736`, NMT summary in all four), `*/hbase-site.xml` (16777216 / 67108864 / 134217728 / absent), `rs-warn-lines.txt` (Mdef warm-up `max allowed 268435456`); `run1/unit/lines.txt` (`O56 SERVER` with `maxRequestSize` = M and `UnpooledByteBufAllocator` for 4/16/64 MiB; KA +1048576 / 0). |
| 2. Readings | yes | `analyze-cluster.txt` and `analyze-unit.txt` re-read line by line; attempt-1 NMT values recomputed from `run1/cluster-attempt1/*/w2*/*.direct.json` (24.008, 4.01, 96.04 / 72.02, 4.05, 288.02 / 136.03, 4.03, 544.02 MiB); `cluster-diag/diag.log` (puts 1–2 ok, RS gone after put 3) and `histo-summary.txt` (`char[]` 1156879736 B at h-042). The frozen analyzer re-run on the trimmed node files gives an identical output. |
| 3. Matched row | yes | Each cell of B2g row 1 and B3g row 1 has its reading in §4.1; `receivedBytes` replaces `requestSize_max` per A4 (frozen before the run). |
| 4. Excluded rows | yes | Every B2g/B3g row addressed in part 4; both Refuted rows (buffered over-limit body; accepted over-limit frame) excluded by readings in every M. |
| 5. Observed vs. inferred | yes | (i) is backed by the exact match to M + 4 MiB and 4M + 32 MiB in every arm and the release readings; (ii) WARN times in `rs-warn-lines.txt` fall inside the put windows of `*/w1/times.txt` (e.g. M16 03:59:03/19/35 UTC vs put 4–6 starts); (iii) is recorded only. |
| 6. Deviations and gaps | yes | A6 changes no band, prediction or mapping (re-read the A4 table and mappings in `run1/case-amended.A6.FROZEN.md`); the restart is §3 row 2. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's two clauses map to W2a/S-under (tracks the limit) and W2b/S-over/F-over/n_over (rejected after the header, no scaling growth), with W2d and the unit chain as the positive control (B2h/B3h). |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 settles from run 1's evidence, no statement the verdict needs is inferred
beyond the source arithmetic that the readings match exactly, and the result neither refutes the case nor confirms a
bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested:** (B1) "On a RegionServer (or any HBase RPC server) using the default Netty RPC server, the memory buffered
for a single incoming request never exceeds about `hbase.ipc.max.request.size`, whichever of 4–128 MiB that key is set to:
a frame declared at most the limit is buffered up to its declared length, so memory tracks the limit; a frame declared even
one byte over the limit is rejected after its header, with no growth that scales with the body that follows."

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1; A2 mapping; 48 checks PASS) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; A4 mapping; restarted tier after A6, 0 band / 0 validity fails) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** W2d (key absent, 256 MiB) buffered the same 64 MiB + 1 frame that W2b rejects at M = 64 MiB: +72.0
MiB; unit raised-limit chain (§4.1).

**Notes for the owner.** The cap is per request (per connection): N slow senders hold N × (M + 4 MiB) (W2c, K4). It does
not bound the heap the server spends on an accepted request: at M = 128 MiB an accepted 96 MiB put OOM-killed a RegionServer
with the 2 GiB heap the design filed (§3 row 2, recorded only).

**Feedback filed:** the case file's section D "Stage-4 feedback" filled in `case-amended.md` (not committed by this
session; the coordinator files it); sections B3a and B4 amended by A6 after the freeze (2026-12-08).

## Owner ruling (2026-12-08, Jingsong)

A6 accepted (RegionServer heap 2 GiB to 8 GiB after first cluster readings existed; no band, prediction or verdict mapping changed; the whole cluster tier was re-run). Class true positive. Strict reading: the cluster tier under the first freeze did not complete (unit tier only: weak true positive). Rule for the paper (owner, 2026-12-08, review item 9): report both the strict (literal frozen result) and the lenient (accepted correction) counts.
