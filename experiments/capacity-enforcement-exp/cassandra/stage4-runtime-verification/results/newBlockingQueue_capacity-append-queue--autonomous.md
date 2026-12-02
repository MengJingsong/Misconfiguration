# newBlockingQueue_capacity-append-queue--autonomous — stage-4 results  <!-- file: results/newBlockingQueue_capacity-append-queue--autonomous.md (kept outside the repo: ~/writeup-ext/out/o181/results.md) -->

> **Case:** `cassandra/stage3-ai-deep-read/cases/newBlockingQueue_capacity-append-queue--autonomous.md` (Cassandra extension set, order 181)
>
> **Status:** verdict filed (run 1 + self-check, both tiers), 2026-11-29
>
> **Outcome class:** **true negative** — estimate `negative`; unit **Confirmed — does not cap**, cluster **Confirmed — does not cap**
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" = B2a–B2e / B3a–B3e; feedback = section D.
>
> **Node:** `pc72` (UMass, x86_64), JDK 11.0.33, Ant 1.10.12. Run data `/mydata/jingsong-cass-s4/o181/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed at commit `fbf13e8c0` (repository HEAD at the run: `b846356ca`); sha256 as filed `540ecf0d431030f17a4dae109643f773c6044a2894ee804eb4341a8c8be79ba4`. Frozen after the audit's environment amendment, before any reading: `80cd9c5f50ef4c0755add4454de65408db03c52061278203a061ebdcc99162d8`. Each runbook-defect fix (§3) added a dated amendment that leaves B2f/B2g/B3f/B3g unchanged; final version `678f40fe65fde3bdbd53c9ea2b02b1182d9238b08d4775ec20d2289a13ac0141` (`~/writeup-ext/out/o181/case-amended.md`, outside the repo; all hashes in `frozen-sha256.txt`). |
| **Harness** | `~/writeup-ext/out/o181/harness/` (outside the repo, not committed): `AsyncStreamingInputPlusCapacityTest.java`, `patch_asip.py`, `sampler.sh` (the three verbatim listings of B2a/B3a/B3d, extracted with awk from the frozen file), `unit-run.sh` (B2e), `cluster-run.sh` (B3e: `prep`, `data`, `arms`, `half`), `analyze.py` (B3e step 3). Copied to the node at `/mydata/jingsong-cass-s4/o181/harness/`. |
| **Tiers and values** | Unit (B2): capacity default (2^31−1) / 16 / 2, flow control on/off, consumer delay none/0/1/10 ms, volume 64/256 MiB, read size adaptive/1 MiB, NIO and epoll. Cluster (B3): arms N0, N1, N2, N3 (capacity 8), P1 (autoread on), P2 (autoread on, capacity 64), N2h (D/2). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 (one environment-only amendment: the node's source copy and `$WORK` path). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A1/A2: a count of `ByteBuf` elements; each element's bytes (`readableBytes()`) are measured, so the byte size is derived, not assumed (B2d, B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Not configurable (A1 "How set"); varied by reflection swap (unit: default, 16, 2) and a `-D` probe build (cluster: default, 8, and 64 under P2). Cluster has two values under flow control (default, 8); with the unit tier's three, and the reason stated in B3b, this is accepted. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit: the child allocator's `usedDirectMemory()` (B2d). Cluster: NMT `Other`, `java.nio` direct `MemoryUsed`, networking pool, RSS (B3d). Kernel socket buffers named as not observable (B2d, B3d). |
| A. Core question | usage driven to the limit and past it | Partly (justified) | The default limit (2^31−1 elements, ≥ 128 GiB) is unreachable by arithmetic (B2c, B3c); reachable capacities (16, 64) are driven past only with flow control removed (P2). For a negative claim this is the correct shape, and positive controls P1 (usage moves) and P2 (a reachable capacity binds) are present (B2h, B3h). |
| B. Logic | each step says what it establishes | Met | B2c arms and B3b table each state what they test. |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f and B3f give byte ceilings (≤ 131,072; ≤ 393,216; = 268,435,456; = 16/64), ise counts, and Δ bands. Unit predictions are JUnit assertions. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover confirmed, flow-control refuted, capacity refuted, positive control flat (Not confirmed), P2 not binding, probe disturbance, more connections. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (negative form) | Confirmed requires flat across capacity values plus P1 moving; P2's `ise > 0` / "Queue full" shows the disallow branch of :75 is live and observable. |
| B. Logic | alternative explanations and their controls | Met | N0 vs N1 (probe disturbance), N2 vs N3 (only the constraint), N2 vs N2h (only volume), P1 (instruments see growth), NIO vs epoll (B2h, B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Header Estimate/Ground and B1 state the claim; B2g/B3g read directly. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Verbatim test source, patch script with anchor checks, sampler and shell procedure. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly | Exact, except the node-specific source path (`~/cassandra-5.0.9`, absent on the node; amended) and, found in run 1, the stress data-set step and the probe-line grep (defects 1 and 2, §3). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | All instruments listed verbatim; JDK 11/Ant 1.10.12 present on `pc72`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: 256 MiB ≫ 16 × 64 KiB (P2); 1 GiB test-JVM direct limit (`build.xml:1153`) > P1's 256 MiB. Cluster: D ≈ 2 GiB ≥ 512 MiB P1 floor, under the 4 GiB direct cap; 706 GB free on `/mydata`, 125 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `AsyncStreamingInputPlus.java:49,54-63,70-77,96-97,219` and `BlockingQueues.java:37-47` checked against `systems/cassandra/source` (`newBlockingQueue()` → `new LinkedBlockingQueue<>()`; `setAutoRead(false)`; `queue.add(buf)`; `channel.read()` only when empty). md5 of both files on the node copy equals the repo source. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Use the node's pre-built source copy (`/mydata/s4/cassandra-base`, `cp -a`) and `$WORK=/mydata/jingsong-cass-s4/o181` | Applied, amendment 2026-11-29 in B2a/B3a/B2e/B3a listing (outside the repo, `case-amended.md`) | `~/cassandra-5.0.9` does not exist on the node; environment-only. |
| 2 | `start_node` should also wait for `nodetool statusbinary` = running (environment.md §6) and fail at once if the daemon dies | Applied in the script as an environment practice (deviation, §4.2 part 6); left for stage 3 as a text change | A client started between `UN` and the native port fails with "Cannot connect". |
| 3 | Raise `ulimit -n` before `bin/cassandra` (soft limit 1024 on the UMass nodes) | Applied in the script (environment.md §7); left for stage 3 | Environment practice. |
| 4 | The per-arm schema step (`cassandra-stress write n=1` without `-col`) creates a 5-column `standard1` while the data set has 1 column | Left for stage 3 | Harmless here (loads succeeded with live space = D), but the same `-col` would be cleaner. |
| 5 | The sampler's 1 Hz claim does not hold: each `nodetool sjk` call starts a JVM, so samples with the pool/`java.nio` columns come every ~11–14 s and NMT/RSS every ~2–3 s | Left for stage 3 | Peaks between samples can be missed; P1's growth is slow enough to be seen. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (21:52–23:30 EST) |
| Node (CloudLab name and type) | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, **x86_64**, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2, `5.15.0-203-generic` (environment.md, 2026-11-25 row for `pc72`) |
| JDK | OpenJDK 11.0.33 (2026-10-20) |
| Ant | Apache Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` (copy of repo `systems/cassandra/source/`, `cassandra-5.0.9`); md5 of `AsyncStreamingInputPlus.java` (`dae41319…`) and `BlockingQueues.java` (`9ea29cf0…`) equal to the repo at `b846356ca` |
| Case-file commit / harness commit | case `fbf13e8c0` (amended copy outside the repo); harness not committed (outside the repo by instruction) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 706 GB free); run data `/mydata/jingsong-cass-s4/o181/` |
| Full logs (outside the repo) | node: `/mydata/jingsong-cass-s4/o181/` (3 MB of logs and harness left; builds, data sets and node data deleted); excerpts: `~/writeup-ext/out/o181/run1/` |
| Node lock | `/mydata/s4/NODE-LOCK` held as `jingsong-c181-stage4` for the whole session, released at the end |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| 1 | 1 | B3e step 1 (data set) | `cassandra-stress write n=2000000 … threads=32` ended `FAILURE` (WriteTimeoutException after retries during a 23.7 s first commit-log sync); D = 729,711,876 B < 1.5 GiB (`run1/cluster-pass1/defect1-stress-prep.log`, `defect1-cluster-driver.log`) | `-errors ignore` on the data-set stress; B3c's append becomes a new key range (`-pop seq=2000001..3000000`) | applied 2026-11-29; cluster tier restarted from step 1 | sha256 `4a403317…` |
| 2 | 1 | B3d/B3e (probe readout) | the probe's lines do not contain `ASIP-PROBE`: logback's pattern prints thread and file, not the logger name, so `grep ASIP-PROBE` found nothing (the lines read `INFO [asip-probe] … AsyncStreamingInputPlus.java:72 - live=…`). Found after pass 1's N1–N3 (`run1/cluster-pass1/N1/probe-last.txt` empty; `N1/system.log` has 86 `[asip-probe]` lines) | grep the thread tag `\[asip-probe\]` | applied 2026-11-29; cluster tier restarted from step 1 (pass 1's arms kept as `run1/cluster-pass1/`, not used for the verdict) | sha256 `88b2c701…` |
| 3 | 1 | B3e `stop_node` | Cassandra deletes its pid file on exit (`CassandraDaemon.java:729`); `stop_node` re-reads it, so it returned while the JVM still held port 7199, and the next `start_node` died with "Port already in use: 7199" (`run1/aborted-pass2/N0-start-system.log`) | read the PID once; wait on it; wait until 7000/9042/7199 are free; `start_node` refuses busy ports | applied 2026-11-29; cluster tier restarted from step 1 (pass 3, the verdict pass) | sha256 `1b3b6ee7…` |
| 4 | 1 | B2e step 6 | the JUnit XML holds no system-out, so `unit-results.txt` was empty (`run1/unit-pass1/unit-results.txt`, 0 bytes); the lines are in `build/test/logs/_jdk11/TEST-…log` (`run1/unit-pass1/TEST-…log`) | grep that log | applied 2026-11-29; unit tier restarted from step 1 (fresh copy `stock-unit2`) | sha256 `678f40fe…` (final frozen version) |

All four fixes leave B2f/B2g/B3f/B3g unchanged. Final frozen case version: sha256 `678f40fe65fde3bdbd53c9ea2b02b1182d9238b08d4775ec20d2289a13ac0141` (`~/writeup-ext/out/o181/case-amended.md`; the list of hashes is in `frozen-sha256.txt`).

## 4. Run 1

**Scope:** unit tier, all 12 JUnit methods (6 arms × NIO/epoll); cluster tier, arms N0, N1, N2, N3, P1, P2 and the optional N2h.
**Command logs:** `run1/unit/unit-driver.log`, `run1/unit/unit-run.log`; `run1/cluster/cluster-driver.log` (data set + arms + half, pass 3).

### 4.1 Readings

**Unit tier** (restart after defect 4; `run1/unit/unit-results.txt`, `run1/unit/unit-testcases.txt`). JUnit: 12 run, 0 failures, 0 errors, 0 skipped (`run1/unit/unit-run.log`). The pre-defect pass gave identical readings for every arm except P1/P2 byte peaks within a few KiB (`run1/unit-pass1/TEST-…log`).

| Arm (each NIO and epoll) | maxQueueSize | maxQueuedBytes | ise | maxDirectBytes | other | B2f | JUnit |
|---|---|---|---|---|---|---|---|
| U1 d=0, T=256 MiB | 1 / 1 | 65,536 / 65,536 | 0 | 65,536 | received = T | as predicted | u1Nio, u1Epoll pass |
| U1 d=1 ms, T=64 MiB | 1 | 65,536 | 0 | 65,536 | received = T | as predicted | (same) |
| U1 d=1 ms, T=256 MiB | 1 | 65,536 | 0 | 65,536 | received = T | as predicted | (same) |
| U1 d=10 ms, T=64 MiB | 1 | 65,536 | 0 | 65,536 | received = T | as predicted | (same) |
| U2 C=2 | 1 | 65,536 | 0 | 65,536 | received = 64 MiB | as predicted | u2Nio, u2Epoll pass |
| U2 C=16 | 1 | 65,536 | 0 | 65,536 | received = 64 MiB | as predicted | (same) |
| U3 no consumer, flow on | 0 | 0 | 0 | 0 | sent = 2,555,904 (stalled) | as predicted | u3 pass |
| P1 flow off, C default | 4,098 (NIO) / 4,099 (epoll) | 268,435,456 | 0 | 268,470,272 / 268,535,808 | sent = T | as predicted | p1 pass |
| P2 flow off, C=16 | 16 | 950,191 (NIO) / 884,709 (epoll) | 4,082 / 4,794 | 1,017,856 | sent = T | as predicted | p2 pass |
| U5 1 MiB reads | 1 | 1,048,576 | 0 | 1,048,576 | received = 64 MiB | as predicted | u5 pass |

**Cluster tier** (pass 3; `run1/cluster/summary.tsv` from `analyze.py`, raw files under `run1/cluster/<arm>/`). D = 2,157,210,316 B (`run1/cluster/D_bytes`); N2h used 1,169,934,656 B (54 %, `Dhalf_bytes`). Δ = peak in [load_start, load_end+15 s] − median before load_start.

| Arm | capacity / autoread / sleep (probe line) | max live | max_queue_size | max_queued_bytes | ise / "Queue full" | Δ NMT Other | Δ nio direct | Δ RSS | loader exit, duration, live space |
|---|---|---|---|---|---|---|---|---|---|
| N0 (stock) | n/a | n/a | n/a | n/a | – / 0 | 32.0 MiB | 0.0 MiB | 4.9 MiB | 0, 58.7 s, 2,154,592,171 |
| N1 | default / false / 0 | 3 | 1 | 131,072 | 0 / 0 | 32.0 MiB | 0.0 MiB | 5.3 MiB | 0, 70.8 s, same |
| N2 | default / false / 2 | 3 | 1 | 131,072 | 0 / 0 | 48.0 MiB | 0.0 MiB | 6.3 MiB | 0, 117.2 s, same |
| **N3** | **8** / false / 2 | 3 | 1 | 131,072 | 0 / 0 | 32.0 MiB | 0.0 MiB | 5.4 MiB | 0, 106.6 s, same |
| N2h (D/2) | default / false / 2 | 3 | 1 | 131,072 | 0 / 0 | 32.0 MiB | 0.0 MiB | 5.3 MiB | 0, 71.3 s, 1,168,503,485 |
| **P1** | default / **true** / 2 | 3 | 13,988 | 1,376,191,539 | 0 / 0 | **1,238.5 MiB** | **1,268.4 MiB** | 1,348.4 MiB | 0, 70.8 s, 2,154,592,171 |
| **P2** | **64** / **true** / 2 | 1 | 64 | 7,572,712 | **2 / 4** | 40.0 MiB | 8.0 MiB | 11.8 MiB | **1**, ~6 s, **0** |

P2's `system.log` has two `WARN … NettyStreamingChannel.java:234 - exception occurred while in processing streaming data` with `java.lang.IllegalStateException: Queue full` at `AbstractQueue.add` ← `AsyncStreamingInputPlus.append` (`run1/cluster/P2/system.log`); the loader logs "Streaming error occurred on session with peer 127.0.0.1:7000" (`run1/cluster/P2/loader.log`).
Networking-pool column: `UsedSize` + `OverflowSize` (B3e step 3) reads 2,404 MiB in P1, but `UsedSize` alone peaked at 1,249,443,840 B and `OverflowSize` at 1,271,431,168 B (`run1/cluster/P1/samples.tsv`), so `UsedSize` already includes the overflow and the sum double-counts; that column is not used below. In N0–N3/N2h both stayed ≤ 131,072 B.
Pass 1 (before defect 2, same procedure otherwise; `run1/cluster-pass1/summary-pass1.tsv`) gave the same pattern: N1–N3 131,072 B / size 1, P1 1,333,046,829 B / Δ NMT 1,160 MiB, P2 ise 2 / exit 1 / live 0.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Every arm ran on both transports (no epoll skip) [observed: `run1/unit/unit-testcases.txt`, 12 testcases, no `<skipped>`]. The positive controls moved: P1 held all 268,435,456 B and P2 hit capacity 16 with thousands of `ise` [observed: `run1/unit/unit-results.txt`]. The default capacity cannot be reached (2^31−1 elements ≥ 128 GiB) [inferred: arithmetic of B2c].
2. **Readings** — nothing unusual. U1/U2 identical across d, T, C and transport. U3's sender stalled at 2,555,904 B (socket buffers). P1's `maxQueueSize` 4,098/4,099 = 4,096 × 64 KiB reads plus 2–3 smaller (the adaptive allocator's ramp) [inferred].
3. **Matched row** — B2g row 1: "U1 and U2 flat (≤ 2 × 64 KiB, the same for every C, T and d), while P1 holds all 256 MiB → Claim confirmed". U1/U2 `maxQueuedBytes` = 65,536 for every C ∈ {2, 16, default}, T ∈ {64, 256 MiB}, d ∈ {0, 1, 10 ms}, and P1 = 268,435,456 [observed: `run1/unit/unit-results.txt`]. U5 (1,048,576) matches the "bound follows the read size" row, consistent with the claim.
4. **Excluded rows** — "U1 grows with T or d" (Refuted): 65,536 in all four (d, T). "U2 C=2 shows ise > 0 or less memory" (Refuted): ise 0, same 65,536. "P1 does not reach 256 MiB" (Not confirmed): reached exactly. "P2 ise = 0 or size ≠ 16": ise 4,082/4,794, size 16. "U3 > 0": 0. Epoll skip: none [all observed: `run1/unit/unit-results.txt`].
5. **Observed vs. inferred** — the conclusion rests on observed counters; the inferred parts are (a) the default capacity is unreachable (arithmetic), and (b) `maxDirectBytes` from the harness allocator stands for the real direct memory of the received buffers (the child channel's only allocator).
6. **Deviations and gaps** — step 6's readout file (defect 4) — fixed and the tier rerun. The reflection swap replaces the queue after the stock constructor, as designed.
7. **Core question** — Usage did not follow the constraint: changing the capacity from 2^31−1 to 16 or 2 left the queued bytes and the direct memory at exactly one 64 KiB read (parts 3–4), and the default was never approached. What caps usage is the read-on-demand flow control: removing it let the same workload put all 256 MiB in the queue (P1), and only then could a small capacity bind (P2).

**Conclusion (unit, one line):** B2g row 1 — **Confirmed** (does not cap).

**Cluster tier**

1. **Validity** — valid. Each arm's settings reached the JVM (probe lines print `capacity/autoread/sleep_ms`; `ps` shows `-Dasip.test.*`) [observed: `run1/cluster/<arm>/probe-last.txt`, `run1/cluster/cluster-driver.log`]. Every arm started on a fresh `run/` and ended `clean` [observed: `cluster-driver.log`]. Positive controls moved: P1 Δ NMT 1,238.5 MiB, P2 ise 2 [observed: `summary.tsv`]. Autocompaction disabled per arm [observed: driver log].
2. **Readings** — NMT `Other` jumps once, at the start of each load, and then stays flat; N2's peak (450,640 KB) is exactly N0's (450,640 KB), and its larger Δ (48 vs 32 MiB) comes from a 16 MiB lower pre-load baseline (401,449 KB vs 417,835 KB) [observed: `N0/samples.tsv`, `N2/samples.tsv`]. `java.nio` direct stays within 58.73–58.77 MB in N2 and N3 (±41 KB) [observed: `N2/samples.tsv`, `N3/samples.tsv`]. P2 failed within ~6 s, so its max live is 1. The pool-column double count is noted in §4.1. N2h took 71 s vs N2's 117 s (61 %) for 54 % of the bytes: "about half" in shape, with a fixed per-session overhead.
3. **Matched row** — B3g row 1: "N1, N2, N3 and N2h all have Δ ≤ 64 MiB and max_queued_bytes ≤ about 400 KiB, while P1's Δ is ≥ 512 MiB → Claim confirmed". N1/N2/N3/N2h Δ NMT 32/48/32/32 MiB, Δ nio direct 0.0, max_queued_bytes 131,072; P1 Δ NMT 1,238.5 MiB and Δ nio 1,268.4 MiB, tracking max_queued_bytes 1,376,191,539 B [observed: `run1/cluster/summary.tsv`, `<arm>/samples.tsv`, `<arm>/probe-last.txt`].
4. **Excluded rows** — "N2 grows with D (N2h ≈ half of N2) or reaches hundreds of MiB" (Refuted): N2 and N2h both 131,072 B and Δ nio 0. "N3 ise > 0, a failed load, or lower Δ than N2" (Refuted): N3 ise 0, exit 0, live space = D; its Δ NMT (32 MiB) is lower than N2's (48 MiB) only because N2's baseline was lower (part 2), while Δ nio direct is 0.0 in both and max_queued_bytes is identical (131,072) [observed: `summary.tsv`; inferred: see part 5]. "P1 Δ flat" (Not confirmed): 1,238.5 MiB. "P2 ise = 0" (Not confirmed): ise 2, "Queue full" ×4. "N1 differs from N0 by > ±32 MiB": 32 vs 32. "live > 3": max 3 [observed: `summary.tsv`, `<arm>/system.log`].
5. **Observed vs. inferred** — the conclusion depends on: (a) the reading of N3's "lower Δ than N2" row: the 16 MiB difference is a baseline difference (part 2), within B3f's ±32 MiB, with Δ nio direct and the operand identical, so it is not "usage follows the capacity"; (b) NMT `Other` and `java.nio` direct are the node's direct memory (B3d's instruments); (c) the default capacity is unreachable (arithmetic).
6. **Deviations and gaps** — three runbook defects (§3), each fixed and the tier restarted; the verdict uses pass 3 only. Script additions that do not touch the measured path: `ulimit -n 100000`, a wait for `statusbinary`, a port check. The sampler cadence is ~2.5 s for NMT/RSS and ~12 s for the pool/`java.nio` columns, not 1 Hz (recommendation 5); P1's growth over ~70 s is seen in both. The probe is node-wide (no per-connection split), as B3d states.
7. **Core question** — On a real node, lowering the capacity from 2^31−1 to 8 changed nothing (N2 vs N3: same operand, no `Queue full`, same load), and halving the volume changed nothing (N2 vs N2h): each queue held one read and the node's direct memory did not move. Removing the read-on-demand flow control with the same workload grew direct memory by ~1.2 GiB (P1), and only then did a reachable capacity (64) bind, failing the stream through the `add` at :75 (P2). The capacity does not cap usage; the flow control does.

**Conclusion (cluster, one line):** B3g row 1 — **Confirmed** (does not cap).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/unit-testcases.txt` (12 testcases, no failure/skipped elements) and `unit-run.log` ("Tests run: 12, Failures: 0, Errors: 0, Skipped: 0"); `run1/cluster/cluster-driver.log` shows `-Dasip.test.*` on each probe arm and `clean` after each of the 7 arms, no `LEFTOVER`; each `probe-last.txt` prints the arm's settings. |
| 2. Readings | yes (after one fix) | Re-computed P1 pool columns from `P1/samples.tsv` (Used 1,249,443,840, Overflow 1,271,431,168) — the double count is real. A first draft called N2's extra 16 MiB an "NMT step"; re-reading `N0/N2/N3/samples.tsv` showed it is a lower baseline (N2 and N0 peaks are both 450,640 KB). Corrected in parts 2, 4, 5; the conclusion is unchanged. |
| 3. Matched row | yes | `summary.tsv` and each `probe-last.txt` re-read: N1/N2/N3/N2h max_queued_bytes 131,072 ≤ 393,216; Δ NMT ≤ 48 MiB ≤ 64; P1 Δ NMT 1,238.5 MiB ≥ 512. Unit: `unit-results.txt` re-read line by line (20 lines; U1/U2 65,536 everywhere; P1 268,435,456). |
| 4. Excluded rows | yes | N3: `N3/probe-last.txt` ise=0, `N3/queue_full_count` 0, `N3/loader_exit` 0, `N3/tablestats.txt` live 2,154,592,171. P2: `P2/system.log` two WARN + `Queue full`, `P2/loader_exit` 1, live 0. |
| 5. Observed vs. inferred | yes | The one judgement (N3 vs N2 NMT Δ) was checked against `N2/samples.tsv` and `N3/samples.tsv`: `java.nio` direct stays at 58,733,294–58,774,679 B through both loads; NMT `Other` makes a single jump at load start in N0, N2 and N3 alike (+32,805 KB in N0 and N3, +49,191 KB in N2 from a lower baseline to N0's peak). |
| 6. Deviations and gaps | yes | Defects 1–4 each recorded with evidence files; pass 1 and the aborted pass kept separately and not used. |
| 7. Core question | yes | Both tiers answer "does the constraint cap usage?" with no: flat across capacity values and volumes, positive control moving under the same instruments, and a reachable capacity binding only without flow control. |

### 5.2 Run 2?

**No** — 2026-11-29. The conclusion rests on observed counters in both tiers, the positive controls moved by orders of magnitude, pass 1 of the cluster tier (before defect 2's readout fix) and pass 1 of the unit tier gave the same readings, and the result confirms the case rather than refuting it or confirming a bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (estimate `negative`, effect `does not cap` in both tiers).

**Claim tested (B1):** the default capacity of `AsyncStreamingInputPlus.queue` (Integer.MAX_VALUE elements, checked at `AsyncStreamingInputPlus.java:75`) does not cap memory; the queued bytes and direct memory stay at about one socket read per connection whatever the capacity, consumer speed or volume, grow only when read-on-demand flow control is removed, and a capacity binds only when that removal makes it reachable.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (B2g row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** (B3g row 1) | does not cap | run 1 + self-check | 2026-11-29 |

**Positive control:** unit P1 (flow control removed) held all 268,435,456 B of direct memory and P2 (capacity 16) bound with 4,082/4,794 `IllegalStateException`s; cluster P1 grew direct memory by 1,238.5 MiB (NMT `Other`) / 1,268.4 MiB (`java.nio` direct) with 1,376,191,539 B queued, and P2 (capacity 64) failed the load with `IllegalStateException: Queue full` through `AsyncStreamingInputPlus.append`.

**Outcome-class reason:** stage 3 estimated `negative` and both tiers found usage flat across the capacity (default, 16, 2; default, 8) under stock flow control, with the positive controls moving.

**Feedback filed:** section D of the amended case file (`~/writeup-ext/out/o181/case-amended.md`, outside the repo), plus the four dated runbook amendments (B2a, B2e step 7, B3a, B3d, B3e) and the audit's environment amendment. Not committed (repo not edited, by instruction).
