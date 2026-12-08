# MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous — stage-4 results  <!-- file: results/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md -->

> **Case:** [`MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 03:19:58 EST (08:19:58 UTC); unit run 1 03:20–03:21 EST
> (node clock 01:20–01:21 MST); cluster attempt 1 03:21–03:24 EST stopped by a probe defect (A12), cluster run 1 03:24–03:29 EST
> (node clock 01:24–01:29 MST; HBase daemon and client log4j lines in UTC, 08:24–08:29); self-checked; no run 2
>
> **Outcome class:** **undetermined** — estimate `positive`; unit **Not confirmed** and cluster **Not confirmed**, each only
> because one positive-control criterion missed (unit: the blocking control's heap-pool peak read 0–1.76 MB for 1–4 MiB
> allocations; cluster: the 8 MiB SASL error message never reached the blocking control because the server closes the
> connection right after writing it). Every criterion on the capped Netty path held in every run (unit 105 of 110 criteria,
> cluster 67 of 70; no Refuted reading); the unit tier does not settle, so the class is undetermined (tier rule, 2026-12-07).
> Owner call below.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table:
> B2f and B2g (unit), B3f and B3g (cluster), as amended by A4/A5 and A10; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/`](../harness/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/);
raw excerpts are in [`MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed (last changed in `e66a5b3e4`; repository HEAD `94111fb6e` at the start, `1b06574d4` at the freeze, file unchanged), sha256 `e1d45b243b809feae1d75dfa2eae9ce3eb9a3bdc83d2b04daa13decaf4749e53`. After the audit's amendments A1–A11 (dated 2026-12-08, frozen 03:19:58 EST = 08:19:58 UTC, before any reading; only compile checks had run), whole-file sha256 **`76812ea98bfdf94da3d9b42c109f0df0bc1dd3a11f82a8d30dc5ad4e1d83a13f`** (read-only copy: [`run1/case-amended.FROZEN.md`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/case-amended.FROZEN.md); freeze record with harness md5s: [`run1/FREEZE.txt`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/FREEZE.txt)). A12 (03:25 EST, a runbook-defect fix to the probe after cluster attempt 1, no prediction or criterion changed) gives sha256 `a0435ff65d2a2857f91309e5cfcfc5d55a476668e9a838762b9cd28a06f043d4` ([`run1/case-amended.A12.md`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/case-amended.A12.md)); the filed file adds section D after that. The frozen hash goes in `_INDEX.md`. |
| **Harness** | [`../harness/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/`](../harness/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/): `TestSaslChallengeDecoderCap.java` (B2 listing + A3, md5 `ed263166…`), `unit-run.sh`, `predict-unit.py` (A4 source model of Netty's cumulation), `check-unit.py` (A5 criteria), `bigchal/src/bigchal/*.java` (B3a plugin and probe; `SaslProbe.java` = listing + A8 + A12, md5 `bfce3790…`), `cluster-run.sh`, `hbase-site.xml`, `hbase-env.append.sh`, `log4j2-server.append.properties`, `log4j2-client.properties`, `check-cluster.py` (A10 criteria). All written before the freeze (A12's one-line fix after attempt 1). Uncommitted at run time (the coordinator files them). Instrument checks before the freeze: `mvn -pl hbase-client test-compile` BUILD SUCCESS ([`run1/`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/) `unit/unit-run.out` header); `javac` of plugin and probe against `lib/*` ([`run1/probe-compile.out`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/probe-compile.out)); `check-cluster.py` parse-checked on a synthetic line. |
| **Tiers and values** | Unit (B2 + A1–A5): EmbeddedChannel feed of SASL frames; constant L ∈ {262144, 1048576 (default), 4194304} by source patch in the case copy; per L, declared N ∈ {L/2, L, L+1, 8L, 64 MiB} (challenge), M ∈ {L/2, L+1, 8L} (error message), classLen L+1, no-close 8L; controls: uncapped `LengthFieldBasedFrameDecoder` and the blocking `HBaseSaslRpcClient` (N ∈ {L+1, 8L, 64 MiB}); three runs at L = 1 MiB, one per patched L. Cluster (B3 + A6–A12): standalone HBase 2.6.7 with `hbase.security.authentication=kerberos` and the test-only BIGCHAL SASL provider (no Kerberos), server heap 2 GiB; one client JVM per run (G1, 512 MiB heap, 1 MiB regions, unpooled Netty, direct ceiling 16 MiB for Netty runs, 512 MiB for blocking runs); Netty challenge N ∈ {524288, 1048576, 1048577, 8388608, 134217728}, blocking challenge N ∈ {1048577, 8388608, 134217728}, Netty error M ∈ {524288, 1048577, 8388608}, blocking error 8388608; three repetitions. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client memory buffered for one SASL frame (Netty cumulation, direct; heap `byte[len]`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met | Hard-coded constant (A1). B2b varies it by source patch but B2e marked it optional; **A2** makes L ∈ {256 KiB, 1 MiB, 4 MiB} mandatory. Cluster: N varied against the fixed constant plus the uncapped blocking path (B3b); the distribution is not rebuilt (optional row not run). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit: cumulation capacity and allocator heap metric; cluster: G1 old-gen peak, Netty direct counter, (A8) JDK direct pool. Gaps named in B2d/B3d. |
| A. Core question | usage driven to the limit and past it | Met | N up to 64 MiB (unit) and 128 MiB (cluster), against L = 1 MiB. |
| B. Logic | each step says what it establishes | Met | B2h/B3h controls and B2e/B3e steps. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Two arithmetic errors (`CLS` is 33 bytes, so the error header is 45 bytes; sampled `peakCumCap` of the admitted error frame) — **A4**, with an exact source model (`predict-unit.py`). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g rows had no verdict names; **A5/A10** add Confirmed / Refuted / Not confirmed / Partial with numbered criteria. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: the exception text with N and L (unit `err=`, cluster `rejectText`); ceiling follows the patched constant (unit). |
| B. Logic | alternative explanations and their controls | Met | Uncapped decoder and blocking client controls; server-side log of the sent size (stimulus). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2g, B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Full listings for test, plugin and probe. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The probe truncated messages at 300 chars, which can hide the rejection text inside a `RetriesExhaustedException` (**A8**); the server-log `awk` did not fit the line (**A9**). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met | B2/B3 build with `mvn install` (forbidden on the shared `~/.m2`) — **A1/A6**: per-case copy, no install, copy the node's distribution; the plugin does not compile against `hbase classpath` (shaded client) — **A6**. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly → Met | The blocking client's 128 MiB read needs a 128 MiB JDK temporary direct buffer, which the filed 16 MiB direct ceiling forbids — **A7** (blocking arm 512 MiB). Heap and disk otherwise fit. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `SaslChallengeDecoder.java:36, 42-57, 61-92, 95-110`; `NettyRpcConnection.java:137-143, 209-221, 223-293, 398-407`; `NettyHBaseSaslRpcClientHandler.java:88-109, 162-203`; `HBaseSaslRpcClient.java:78-84, 92-144`; `NettyHBaseSaslRpcServerHandler.java:54-95`; `ServerRpcConnection.java:324-341`; Netty 4.1.131 `ByteToMessageDecoder.java:83-116, 249-255, 285-330, 574-591` (sources jar) — as cited. |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Per-case copy, no `mvn install`, online `-pl hbase-client test`, `grep -a`, surefire counts | A1, 2026-12-08 (uncommitted; coordinator files) | runbook defect (shared `~/.m2`; NUL bytes in a row) |
| 2 | Patched-constant variants mandatory | A2 | group A: the constraint itself must vary |
| 3 | Unwrap the delivered slice fully; CAP-ENV line; finalization before GC | A3 | leak-aware wrappers under `leakDetection.level=advanced`; confirm heap/GC inside the test |
| 4 | 45-byte error header; admitted-error sampled capacity; exact source model | A4 | arithmetic errors in B2c/B2f |
| 5 | Verdict criteria U1–U5, INFO items, verdict rows | A5 | B2g had no verdict mapping |
| 6 | No build; copy distribution; compile plugin against `lib/*` | A6 | shared `~/.m2`; shaded `hbase classpath` lacks hbase-server |
| 7 | Blocking arm `MaxDirectMemorySize=512m`; log4j on the probe | A7 | JDK temporary direct buffer of N on the blocking read |
| 8 | Untruncated chain analysis; ENV line; JDK direct sampler | A8 | rejection text cut by the 300-char truncation |
| 9 | Server-log extraction by `grep -o` over all master logs; JMX auth counters | A9 | the filed `awk` fields do not fit the log line |
| 10 | Bands counted from source with allowances; criteria C0–C5; verdict rows | A10 | every retained copy counted (error-frame copies ≫ filed 1–4 MiB); G1 region granularity |
| 11 | Cleanup and trimming of the run folder | A11 | stage-4 rules |
| 12 | (after attempt 1) skip null causes in the A8 chain walk | A12, 03:25 EST; cluster tier restarted | the probe died with an NPE on the first failed run |
| 13 | Stage 3: the blocking controls' observables need resolution allowances (TLAB, server close) — see §8 retry | left for the retry design | found by run 1 |

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08, 03:20–03:29 EST (node 01:20–01:29 MST) | not done |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665…`, 40 cores, 125 GiB RAM) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, tests, daemons and probes | |
| Ant (`ant -version`) | n/a (Maven 3.6.3) | |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh pc75:<run>/src` at HEAD `94111fb6e` (rel/2.6.7 baseline); distribution: copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, `-Dhadoop.profile=3.0`) | |
| Case-file commit / harness commit | case `e66a5b3e4` (file unchanged at HEAD `1b06574d4`); harness uncommitted at run time | |
| Storage for node data | `/mydata` local disk on pc75 | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1/` (`unit/`, `unit-run.out`, `cluster/`, `cluster-run.out`, `logs/`, `cluster-attempt1/`); trimmed to 972 KB (source, distribution and data deleted; `x…` runs in logs shortened, A11) | |

Heap/GC confirmed in run: unit test JVM `-Xmx1g -Xms1000m`, `PS Scavenge;PS MarkSweep`, leak level `advanced` (`CAP-ENV` lines in `run1/unit/rows-*.txt`);
HMaster `-Xmx2G -XX:+UseConcMarkSweepGC` (`run1/cluster/cluster-run.out`); probe `ENV` lines: `UnpooledByteBufAllocator`, Netty direct
counter active, limit 16777216 (Netty) / 536870912 (blocking), max heap 536870912 (`run1/cluster/cluster-readings.txt`).

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | cluster attempt 1 (03:21–03:24 EST) | B3e step 6 (probe, A8 instrument) | The A8 chain walk added a null cause to an `ArrayDeque`; every failed run died with `NullPointerException` before its `PROBE` line ([`run1/cluster-attempt1-excerpt.txt`](MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/cluster-attempt1-excerpt.txt)) | Add a cause only when not null (A12); claim, predictions and criteria unchanged | A12, 2026-12-08 03:25 EST; cluster tier restarted from the beginning with fresh data dirs and logs; attempt 1 not used | uncommitted (coordinator files) |

Defects found in the audit and fixed before the freeze are A1, A6, A7, A9 (§1.1).

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command log:** `MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous/run1/unit/unit-run.out`, `…/run1/cluster/cluster-run.out`.

### 4.1 Readings

**Unit tier** (criteria A5; `run1/unit/unit-check.txt` applies them to `run1/unit/rows-<run>.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire, 5 runs | Tests run 1, Failures 0, Errors 0 in each | `run1/unit/unit-run.out`, `run1/unit/unit-mvn-excerpt.txt` |
| U4 limit read by reflection | 1048576 (r1–r3), 262144, 4194304; 16 rows each | `unit-check.txt` |
| U1 disallow at the header | every N/M > L row, every run: `err=IOException:Sasl challenge too large(N), max allowed is L` (and the class-name / message-length texts), `fedAtError` 8 (45 for the message-length rows), `frames=0` — e.g. L=1M N=64 MiB `fed=8 … fedAtError=8 peakCumCap=8 peakAllocHeap=0` | `rows-L1M-r1.txt`; `rows-L256K.txt`, `rows-L4M.txt` |
| U2 nothing buffered past the header | every such row `peakCumCap` 8 or 45, `peakAllocHeap=0`, for N from L+1 to 64 MiB | `unit-check.txt` (30 PASS) |
| U3 admitted up to L | N=L/2, L: `frames=1`, `maxFrame=4+N` (e.g. 1048580 at L=1M; 4194308 at L=4M); error M=L/2 `RemoteException…(len=L/2)` | `unit-check.txt` |
| U5 uncapped decoder control | `frames=1`, `maxFrame=N+8`, `peakCumCap` 2097152 / 12582912 / 71303168 and `peakAllocHeap` 2097152 / 8388608 / 67108864 at N = L+1 / 8L / 64 MiB (L=1M); same pattern at 256 KiB and 4 MiB | `rows-*.txt` |
| U5 blocking control, `seenBySaslClient` | = N in all 15 rows | `rows-*.txt` |
| U5 blocking control, `heapPeakDelta ≥ N` | **MISS** at the smallest N in every run: 0 at N=1048577 (r1, r2, r3); 1758480 at N=2097152 (L256K 8L row); 283480 at N=4194305 (L4M). Met at 8 MiB (10147104–10890056), 32 MiB (34870192), 64 MiB (67108880–67851832) and at 262145 (1758480) | `unit-check.txt` (5 MISS) |
| INFO exact source model | all 65 checked rows (13 per run) equal `predict-unit.py` in `fed`, `frames`, `maxFrame`, `fedAtError`, `peakCumCap`, `peakAllocHeap`; no-close row grows to 12582912 at L=1M (the close dependence) | `unit-check.txt`, `run1/unit-predicted.txt` |

**Cluster tier** (criteria A10; `run1/cluster/cluster-check.txt` applies them; readings `run1/cluster/cluster-readings.txt`, 36 PROBE lines; identical across the three repetitions except where a range is given)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| N = 524288 | Netty challenge | outcome / seen / old / direct | OK / 524288 / 0 B / 1049067–1114523 B | `cluster-readings.txt` |
| N = 1048576 | Netty challenge | outcome / seen / old / direct | OK / 1048576 / 16 B / 2097563–2097643 B | same |
| N = 1048577 | Netty challenge | outcome / rejectText / seen / old / direct | FAIL / `Sasl challenge too large(1048577), max allowed is 1048576` / -1 / 0 / 2459 B (35227 B once) | same |
| N = 8388608 | Netty challenge | same | FAIL / `…too large(8388608)…` / -1 / 0 / 2459 B | same |
| N = 134217728 | Netty challenge | same | FAIL / `…too large(134217728)…` / -1 / 0 / 2459 B; no OOM with a 16 MiB direct ceiling | same |
| M = 524288 | Netty error | outcome / maxXRun / old (INFO) / direct | FAIL with the delivered 524288-char message / 524288 / 19409024 B / 1114523 B | same |
| M = 1048577, 8388608 | Netty error | outcome / rejectText / old / direct | FAIL / `Exception message length too large(M), max allowed is 1048576` / 0 / 2459 B | same |
| N = 1048577 | blocking challenge (control) | outcome / seen / old / JDK direct | OK / 1048577 / 24 B / 1048402 B | same |
| N = 8388608 | blocking challenge (control) | same | OK / 8388608 / 7340048 B / 8388433 B | same |
| N = 134217728 | blocking challenge (control) | same | OK / 134217728 / 133169168 B / 134217553 B | same |
| M = 8388608 | blocking error (control) | outcome / message delivered / old / JDK direct | FAIL with `EOFException` in `WritableUtils.readString` / **no** (`remoteMsgLen=-1`, `maxXRun=1`) / 7340048 B / 8380278 B | `cluster-readings.txt`, `probe-stderr-blocking-error.txt` |
| all N > 0 | server (stimulus) | `Will send token of size N` | 524288 ×3, 1048576 ×3, 1048577 ×6, 8388608 ×6, 134217728 ×6 | `server-sent.txt`, `server-log-excerpt.txt` |
| all M | server (stimulus) | SASL error entries, message length | 12 entries: 524288 ×3, 1048577 ×3, 8388608 ×6 | `server-errors.txt` |
| — | server JMX | authentication successes / failures | 62 / 12 (IPC) | `jmx-auth.txt` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: all five surefire runs ran the test (Tests run 1, Failures 0, Errors 0) and printed 16 rows each, with the
   reflected limit equal to the patched constant [observed: `run1/unit/unit-run.out`, `unit-check.txt` U4]; JVM heap and GC as
   in §2 [observed: `rows-*.txt` CAP-ENV]. Cluster: HBase came up with BIGCHAL SASL on internal connections (`Read input token of
   size=19`), the shell saw 1 server [observed: `run1/cluster/cluster-run.out`]; every one of the 36 runs printed a PROBE line;
   the server sent every declared N and M [observed: `server-sent.txt`, `server-errors.txt`]; the limit was passed by up to 128×.
   Both runs are valid.
2. **Readings** — Unusual: (a) unit blocking control `heapPeakDelta` 0 B for a 1 MiB `byte[]` [observed: `rows-L1M-r1..3.txt`]
   [inferred: Parallel GC's eden pool counts a TLAB as used when it is handed out, so an array allocated inside an already-counted
   TLAB adds nothing; the same instrument reads ≥ N from 8 MiB up]; (b) cluster blocking error control: the client failed with
   `EOFException` inside `WritableUtils.readString` after allocating `byte[M]` (old +7340048 B) and an 8380278-byte JDK
   temporary direct buffer [observed: `probe-stderr-blocking-error.txt`, `cluster-readings.txt`] [inferred: the server writes the
   error frame and closes the channel at once (`NettyHBaseSaslRpcServerHandler.java:87-94`, `NettyServerRpcConnection.java:118-120`),
   and Netty fails unflushed writes on close, so an 8 MiB frame arrives truncated]; (c) G1 Old Gen reads 0–24 B for 0.5–1 MiB
   humongous arrays and ≈ N − 1 MiB at 8 and 128 MiB [observed] — INFO only (A10).
3. **Matched row** — Unit, A5 "**Not confirmed (undetermined)**: a U5 control fails": U5's blocking `heapPeakDelta ≥ N` missed
   in all five runs [observed: `unit-check.txt`, 5 MISS]. Cluster, A10 "**Not confirmed**: C1 (stimulus) or C5 (control) fails":
   C5's blocking-error criterion (delivered message, `remoteMsgLen` or `maxXRun` = 8388608) missed in all three repetitions
   [observed: `cluster-check.txt`, 3 MISS].
4. **Excluded rows** — **Refuted — does not cap** (both tiers): no Netty / capped row with N or M > L delivered a frame, was
   accepted, raised an OOM, or grew with N — unit `frames=0`, `peakCumCap` ≤ 45, `peakAllocHeap=0` up to 64 MiB; cluster
   `REF` screen "NONE", direct 2459 B and old 0 B from 1 MiB to 128 MiB [observed: `unit-check.txt`, `cluster-check.txt`].
   **Confirmed — caps**: needs U1–U5 / C0–C5 all to hold; U5 and C5 each missed one item. **Partial — caps**: needs U5 / C5 to
   hold. So neither tier can be Confirmed or Partial under the frozen mapping.
5. **Observed vs. inferred** — The verdicts rest only on observed criterion results. Inferred: the two explanations in part 2 (TLAB
   granularity; server close truncating the error frame). They bear on the owner call, not on the filed verdicts.
6. **Deviations and gaps** — Cluster attempt 1 was stopped by the A12 defect and is not used. The optional distribution rebuild with a
   patched constant (B3b) was not run; the unit tier varies the constant. No run 2.
7. **Core question** — On the capped Netty path the readings answer it: the client rejects every frame whose declared length exceeds
   the constant at the 8-byte (or 45-byte) header, buffers nothing past it (flat from L+1 to 64 MiB unit and to 128 MiB cluster),
   admits frames up to exactly L, and the boundary moves with the patched constant (256 KiB, 1 MiB, 4 MiB) [parts 3, 4]; the uncapped
   decoder and the blocking client hold memory that follows N [part 4, U5/C5 rows that held]. But the frozen design required each
   positive-control observable to meet its band, and one did not in each tier, so by the protocol neither tier is Confirmed.

**Conclusion (one line):** Unit: A5 "Not confirmed" — not confirmed (blocking-control heap peak below N at 1–4 MiB). Cluster: A10
"Not confirmed" — not confirmed (blocking-control error message not delivered). Every cap criterion held in both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit-run.out` (5× "Tests run: 1, Failures: 0, Errors: 0", restored constant, 0 leftover java), `cluster-run.out` (initialised 19 s, shell 1 server, 4 BIGCHAL reads), `server-sent.txt`. |
| 2. Readings | yes | Re-read `rows-L1M-r1..3.txt` (`heapPeakDelta=0` at 1048577), `rows-L256K.txt`, `rows-L4M.txt`; `probe-stderr-blocking-error.txt` shows `EOFException at WritableUtils.readString(WritableUtils.java:126)` three times; `cluster-readings.txt` lines 12, 24, 36. |
| 3. Matched row | yes | `unit-check.txt`: "SUMMARY unit criteria: 110 checked, 5 missed", all five U5 blocking; `cluster-check.txt`: "70 checked, 3 missed", all C5 blocking error; A5/A10 verdict rows in `run1/case-amended.FROZEN.md` map a U5/C5 miss to Not confirmed. |
| 4. Excluded rows | yes | `cluster-check.txt` "NONE REF"; every Netty N > L PROBE line has `seen=-1`, `oom=none`, direct ≤ 35227 B, old 0. Unit U1/U2 PASS lines for all 30 rejected rows. |
| 5. Observed vs. inferred | yes | The verdicts use criterion results only; the TLAB and server-close explanations are marked inferred. Server close checked in source (`NettyHBaseSaslRpcServerHandler.java:84-95`, `ServerRpcConnection.java:324-341`, `NettyServerRpcConnection.java:118-120`). |
| 6. Deviations and gaps | yes | Attempt 1 kept aside (`run1/cluster-attempt1-excerpt.txt`); A12 recorded in `FREEZE.txt`. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | The answer separates what the readings show (cap holds) from what the frozen mapping allows (Not confirmed), and does not re-band after the readings. One note: C5's blocking N = 1048577 lower bound (old ≥ N − 1 MiB = 1 B) passed with 24 B, so that C5 item is informative only at 8 and 128 MiB, where old ≥ N − 1 MiB held with ≈ 16 B to spare. |

### 5.2 Run 2?

**No** — 2026-12-08. The verdicts follow directly from frozen criteria applied by script to deterministic readings (unit rows
equal the source model exactly; cluster readings identical across three repetitions); a run 2 with the same harness would repeat
the same misses. What could change the class is an owner ruling or a redesigned control (retry row), not a repeat.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — the unit tier does not settle (Not confirmed), so the
class is undetermined whatever the cluster shows (tier rule, 2026-12-07).

**Claim tested:** During SASL negotiation, the default Netty HBase client rejects any server SASL frame whose declared challenge
length (or error class/message length) exceeds `MAX_CHALLENGE_SIZE` = 1,048,576 bytes before buffering the body, so the client's
buffered bytes and heap copy for that frame stay at about ≤ 2 MiB whatever the declared length, while the uncapped
`BlockingRpcClient` path holds `len` bytes. "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Not confirmed** (A5: a U5 control item missed — blocking `heapPeakDelta` < N at the smallest N in all 5 runs; U1–U4 and the uncapped-decoder control held, all exact) | undetermined | run 1 + self-check | 2026-12-08 |
| Cluster | **Not confirmed** (A10: a C5 control item missed — the blocking client never received the 8 MiB error message; C0–C4 and the blocking challenge controls held) | undetermined | run 1 + self-check | 2026-12-08 |

**Owner call.** Both misses are on the positive controls' secondary observables, not on the capped path:
- *Reading 1 (frozen criteria, filed):* unit and cluster Not confirmed → **undetermined**.
- *Reading 2 (misses read as instrument/stimulus artefacts):* the unit blocking control delivered exactly N in all 15 rows and its
  heap reading met ≥ N from 8 MiB up; the 0 B at 1 MiB is the eden pool's TLAB granularity. The cluster blocking error control
  allocated `byte[8 MiB]` (+7340048 B old gen) and an 8380278-byte JDK direct buffer, i.e. usage that follows M, and failed only
  because the server truncated its own reply. With those two items set aside every criterion holds → unit **Confirmed — caps**,
  cluster **Confirmed — caps** → **true positive**.

**Retry (redesign-playbook entry rule: undetermined, and the verdict hinged on a design defect — two control bands set without a
resolution allowance).** Attempt 2 should keep everything else and change only the controls' observables: measure the unit blocking
control with `ThreadMXBean.getThreadAllocatedBytes` (or `-XX:-UseTLAB`), and judge the cluster blocking error control by client
allocation (`oldGenPeakDelta ≥ M − 1 MiB`, `jdkDirectPeakDelta ≥ M − 64 KiB`) or use an M the server can flush before it closes.

**Findings beyond the verdict.**
- The HBase server truncates large SASL ERROR replies: `NettyHBaseSaslRpcServerHandler.exceptionCaught` writes the frame
  (`doRawSaslReply` → `writeAndFlush`) and closes the channel at once (`:87-94`); with an 8 MiB message the blocking client saw
  `EOFException` 3/3 instead of the server's error.
- The uncapped blocking SASL path holds the declared length twice: `byte[N]` on the heap plus a JDK temporary direct buffer of N
  (Hadoop `SocketInputStream` reads into the heap array through `SocketChannel.read`): at N = 128 MiB, old gen +133169168 B and JDK
  direct +134217553 B; with a 16 MiB direct ceiling (as filed) it would fail with `OutOfMemoryError: Direct buffer memory`.
- An admitted Netty error frame of M = 512 KiB cost 19409024 B of old gen (≈ 37 × M), from the message being copied into every
  exception wrapper's text; the 1 MiB cap bounds the buffered frame (1114523 B direct) but not this heap amplification (INFO, A10).

**Feedback filed:** the case file's section D (in `case-amended.md`; the coordinator files it with the amendments A1–A12).
