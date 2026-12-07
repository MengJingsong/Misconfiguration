#!/usr/bin/env python3
# Inserts the dated stage-4 amendments A1-A8 (2026-12-05, before any reading) into the order-62 case file.
import sys
p = sys.argv[1]
t = open(p).read()
assert 'A1 (stage 4, 2026-12-05' not in t, 'already amended'
R = '/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1'
A = {}
A['**B2b. Knobs.**'] = f"""> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc82`).** Source copy with
> `copy-source.sh {R}/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which
> already holds every 3.4.2 module; the test runs with `mvn -B test -Dtest=TestContainer#<method>` inside the nodemanager module of
> the copy (Maven online). The test methods (harness `TestContainerDiagMethods.java.part`) are inserted into the copy's
> `TestContainer.java` before `private class WrappedContainer` by `unit-run.sh`. The surefire argLine is passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx2g -XX:+UseSerialGC"` and checked from inside the test (`DIAG-JVM` line: max heap ≥ 1.8·10⁹ B,
> GC beans `Copy` + `MarkSweepCompact`).

"""
A['**B2f. Predictions.**'] = """> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
> - **Arms, one surefire JVM each, in this order:** `testDiagMax1000` (M = 1000), `testDiagMax10000` (M = 10000 set explicitly),
>   `testDiagMaxDefault` (key unset: the default must give 10000), `testDiagMax1000000` (M = 1,000,000), `testDiagNeverRetry`
>   (B2h control: `NEVER_RETRY`, M = 1,000,000, the loop stops when the container leaves `RUNNING`).
> - **Workload:** as B2c with the harness's own loop: `WrappedContainer(24, 314159265358979L, 4344, "yak",
>   ContainerRetryContext.newInstance(<policy>, null, RETRY_FOREVER, 0))`; `initContainer(); localizeResources(); launchContainer();`
>   then for n = 1…2000: `c.handle(new ContainerExitEvent(cId, CONTAINER_EXITED_WITH_FAILURE, 1, P_n))`, drain, and
>   `launchContainer()` if the state is `RELAUNCHING`. **P_n = `String.format("%06d", n)` + 494 × `x`** (500 chars, distinct per
>   attempt, for the suffix and eviction checks). Per attempt `RetryFailureTransition` makes exactly two `addDiagnostics` calls
>   (`ContainerImpl.java:1696-1700`), each followed by its own check (`:1101-1103`): `"[" + ts + "]Diagnostic message from attempt : \\n"`
>   = 25 + 35 = **60** chars, then `"[" + ts + "]" + P_n + "\\n"` = 25 + 501 = **526** chars (`ts` = `yyyy-MM-dd HH:mm:ss.SSS`,
>   `:158-159`), **586** per attempt. Nothing else appends on this path (the mock launcher runs no executor).
> - **Readings after every attempt** (`DIAG,<arm>,n,L,cap,state`): L = `cloneAndGetContainerStatus().getDiagnostics().length()` (the
>   string is not kept); cap = `capacity()` of the `diagnostics` field read by reflection (B2d's optional reading, now required).
> - **End of arm** (`DIAGSUM` line): final L and cap, max L, number of attempts with L > M, first attempt with L = M, last attempt at
>   which cap changed, final state, suffix check (string ends with `"]" + P_last + "\\n"`), eviction check (`"]" + P_1` absent),
>   number of `Diagnostic message from attempt` lines kept, and the **heap reading D_C** = live `[C` bytes of
>   `jcmd <own pid> GC.class_histogram` with the container alive, minus the same right after `setLength(0); trimToSize()` on that
>   builder (before each histogram `System.gc()` + `System.runFinalization()` ×3; one discarded histogram at arm start). D_C is the
>   real heap of the builder's backing array; `Total` bytes before − after (DT) is printed as a secondary reading.
> - **Retained copies, counted before the run:** the harness keeps no status string; the test's state store is
>   `NMNullStateStoreService` (`TestContainer.java:1368`, nothing stored); the transition listener keeps only event *types*
>   (`:1441`, `:1447`); the exit events are handed to `c.handle` directly and not kept. So the builder's array is the only retained
>   copy of the diagnostics in this tier, and D_C measures it.
> - Wall-clock cap per arm 10 min (`timeout 600`).

"""
A['**B2g. Readings.**'] = """> **A3 (stage 4, 2026-12-05, before any reading) — B2f as exact values and bands.** Derived from the source (A2) and JDK 8
> `AbstractStringBuilder` growth (new capacity = 2·old + 2, or the needed length if that is larger; `delete` keeps the array; initial
> capacity 16), simulated by harness `capsim.py` (`capsim.py M 2000 60 526`).
> - **Operand, exact:** L_n = min(M, 586·n) after every attempt n in the three retry arms; L first equals M at n = **2 / 18 / 1707**
>   for M = 1000 / 10000 / 1,000,000; final L = M in each (2000 × 586 = 1,172,000 chars appended). No attempt with L > M. The
>   default arm equals the M = 10000 arm attempt by attempt (`diagnosticsMaxSize` = 10000).
> - **Disallow evidence:** final state `RUNNING` after 2000 attempts; the string ends with `"]" + P_2000 + "\\n"`; `"]" + P_1` is gone.
> - **Capacity band (verdict):** M + 526 ≤ final cap ≤ 2·(M + 526) + 2, and cap does not change after attempt (first-at-M + 1).
>   **Exact (known-answer, recorded but not a verdict criterion):** final cap = **2350 / 18,814 / 1,204,222**, last growth at
>   attempt **3 / 17 / 1028**. B1's "proportionally" is read as this band: the retained array follows M within a factor of two (the
>   doubling makes it a step function); the exact ratio cap(1,000,000)/cap(10000) is 64.0 for a knob ratio of 100.
> - **Heap (verdict):** D_C = roundup8(16 + 2·cap) − 16 within ±16,384 B, using the arm's observed final cap; with the exact caps
>   that is **4704 / 37,632 / 2,408,448 B**.
> - **NEVER_RETRY control:** one attempt, final state `EXITED_WITH_FAILURE`, **L = 1052** (no "Diagnostic message" line; the exit
>   message is added twice, by `RetryFailureTransition` `:1700` and again by `ExitedWithFailureTransition` `:1666`), cap 1054.
> - The 500-char P is the unit tier's chunk; overshoot (B2f "capacity stays ≤ ~2·(M+600)+2") is the band above.

"""
A['**B2h. Controls.**'] = """> **A4 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or its test errored; argLine not applied (A1 check); `diagnosticsMaxSize` ≠ the arm's M (10000 for the default arm); the three explicit arms have identical L sequences (key not read) | Invalid — fix and re-run the tier |
> | U1 | positive control failed: the M = 1,000,000 arm never reaches L = 1,000,000 (workload too small), or a retry arm leaves `RUNNING` before 2000 attempts | Not confirmed — undetermined |
> | U2 | any attempt in any arm with L > M | Refuted — does not cap (check bypassed) |
> | U3 | final cap > 2·(M + 526) + 2, or cap still changes after attempt (first-at-M + 1), or D_C(1,000,000) < 10 × D_C(10000) | Refuted — does not cap (memory not bounded by the trim) |
> | U4 | every A3 operand, disallow, capacity-band and D_C band holds, the default arm = the 10000 arm, and the NEVER_RETRY control gives L = 1052 in `EXITED_WITH_FAILURE` | **Confirmed — caps** |
> | U5 | anything else (a band missed without U2/U3) | Not confirmed — undetermined |
>
> A miss of the exact known-answer capacities with every band holding stays U4 and is recorded in section D.

"""
A['**B3b. Knobs.**'] = f"""> **A5 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node (`pc82`).** No build: the distribution is a copy of the
> node's built `hadoop-base` (`cp -a …/hadoop-dist/target/hadoop-3.4.2 {R}/hadoop`), configuration in `{R}/conf`
> (`cp -r etc/hadoop`), logs/PIDs/data under the run folder (`environment.md` §4). **No HDFS:** `fs.defaultFS=file:///` and only the
> ResourceManager and NodeManager run (distributed shell stages on the local file system, case-notes lesson 7, with
> `HADOOP_CLIENT_OPTS=-Duser.home={R}/dshome`); HDFS is not on the measured path. Daemons start with `yarn --daemon start …` (SSH to
> localhost fails on the nodes). **NM heap `-Xms2g -Xmx2g -XX:+UseParallelGC`** (not 1 g): at 10,000,000 every NM heartbeat (1 s)
> copies each running container's diagnostics (8 × 20 MB `String`s plus ~80 MB of protobuf bytes) and every `addDiagnostics` writes a
> 20 MB `toString()` to the state store, on top of up to ~322 MB retained (A7); an OOM on transients in 1 g would void the arm.
> **`yarn.nodemanager.resource.memory-mb=16384` and `cpu-vcores=16`** (not 8192): the scheduler rounds each 256 MB request up to
> the 1024 MB minimum allocation, so 8 shell containers + the AM need 9216 MB and only 7 would run in 8192. Also
> `yarn.log-aggregation-enable=false`, `yarn.nodemanager.delete.debug-delay-sec=0`, `ulimit -n 4096`. The rest of B3a as filed
> (vmem check off, retry minimum interval 1000, `container.stderr.tail.bytes=65536`, recovery on under `{R}/nm-recovery`, NM address
> `0.0.0.0:45454`, local and log dirs under the run folder). Script: harness `cluster-run.sh`.

"""
A['**B3f. Predictions.**'] = """> **A6 (stage 4, 2026-12-05, before any reading) — B3b–B3e made decidable.**
> - **Values:** key = **10000 (default, set explicitly) / 1,000,000 / 10,000,000**, in this order. 1,000,000 is added so the knob has
>   three values (audit group A). Between values: stop the NM, delete `nm-recovery`, `nm-local`, `nm-logs`, write `yarn-site.xml`,
>   start the NM (the RM stays up). The effective value is read from `http://localhost:8042/conf` before submission; a mismatch stops
>   the tier (K0). The NM PID comes from its PID file and `jcmd <pid> VM.command_line` must name `NodeManager` (not the RM, B3h).
> - **Workload:** the failing command is a script file `fail70k.sh` (`head -c 70000 /dev/zero | tr '\\0' x >&2; exit 1`) passed with
>   **`-shell_script`**, not `-shell_command`: the AM appends `1><LOG_DIR>/stdout 2><LOG_DIR>/stderr` after the command text
>   (`ApplicationMaster.java:1522-1533`), which would redirect only `exit 1`. Client: `-num_containers 8 -container_memory 256
>   -master_memory 512 -container_retry_policy 1 -container_max_retries -1 -container_retry_interval 1000 -timeout 7200000` (the
>   client's default 600 s timeout would kill the app, `Client.java:591`), started in the background.
> - **Per-attempt append** (source, before any reading): three `addDiagnostics` calls — the executor's
>   `ContainerDiagnosticsUpdateEvent` ("Exception from container-launch…", a few hundred chars, `DefaultContainerExecutor.java:369-384`,
>   `ContainerImpl.java:2122`), the 60-char "Diagnostic message from attempt" line and the exit message c = timestamp + "Container
>   exited with a non-zero exit code 1. " + (prelaunch.err header) + "Last 65536 bytes of stderr :\\n" + 65,536 × `x` + "\\n" + "\\n"
>   (`ContainerLaunch.java:686-797`), **c ∈ [65,600, 66,000]** chars. The largest single call is c, so the transient length is at
>   most M + c.
> - **Duration and sampling (per value):** T = 15 min from submission. Every 30 s: NM REST `/ws/v1/node/containers` → per container
>   id, state, L = diagnostics length (`parse_containers.py`); `du -sb nm-recovery`; the NM log's `Relaunching Container` count.
>   **Heap:** baseline = 3 × `jcmd <NM pid> GC.class_histogram` after the NM has run 60 s (before submission); at t = 5, 10, 15 min
>   **5 × histogram back to back; the reading is the minimum live `[C` bytes of the five** (a transient status / state-store copy
>   live during one histogram is not live in all five; the retained arrays are). D(M, t) = reading − baseline minimum.
>   At t = 15 min, after the histograms: `jmap -dump:live,format=b` of the NM, analysed after the tier with `jhat` OQL (harness
>   `jhat-query.sh`): per `ContainerImpl`, `diagnostics.count`, `diagnostics.value.length` and `diagnosticsMaxSize` (this is B3d's
>   optional heap dump, now the direct reading of the capped object). Then `yarn application -kill`, 60 s, one sample and 3
>   histograms ("after kill", secondary).
> - **B3e steps 1/6 on the node:** no `namenode -format`/`start-dfs.sh`/`start-yarn.sh` (A5). Run data and dumps under the run folder;
>   dumps deleted after the analysis.
> - **B3h `NEVER_RETRY` comparison:** not run at this tier; the unit control (A2) covers it exactly, and a completed container leaves
>   the NM REST list once its application finishes, so its single reading is not reliably sampled.

"""
A['**B3g. Readings.**'] = """> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands** (MB = 10⁶ B; per container the retained array is 2·cap + 16 B).
> - **Operand:** every sample of every shell container has L ≤ M. Once a container has failed more than M / 66,000 times (1 / ~16 /
>   ~152 failures), L = M exactly in that and every later sample. All 8 shell containers are `RUNNING` within 3 min of submission
>   and reach L = M by t = 15 min in every arm (at 10,000,000 that needs ≥ ~152 failures in 15 min, one per ≤ 5.9 s).
> - **Captured object (jhat, t = 15 min):** for each of the 8 shell containers `count` = M and `diagnosticsMaxSize` = M;
>   `value.length` ∈ [M + 65,600, 2·(M + 66,000) + 2] = **[75,600, 152,002]** / **[1,065,600, 2,132,002]** /
>   **[10,065,600, 20,132,002]** for M = 10000 / 1,000,000 / 10,000,000. (Expected from `capsim.py` with a ~300-char executor
>   message and c ≈ 65,700: about 132,000 / 2,114,000 / 16,910,000; recorded, not a criterion.)
> - **NM heap (verdict):** 8 × (2·cap) gives 1.21–2.43 MB / 17.05–34.11 MB / 161.05–322.11 MB. Hence
>   D(10000, 15 min) ≤ **10 MB** (diagnostics plus per-container and per-application bookkeeping);
>   D(1,000,000, 15) − D(10000, 15) ∈ **[10.6, 36.9] MB**; D(10,000,000, 15) − D(10000, 15) ∈ **[150.6, 328.9] MB** (±4 / ±8 MB
>   allowance); flat at the cap: |D(M, 15) − D(M, 10)| ≤ **2 MB** for M = 10000 and 1,000,000 (both at L = M long before 10 min).
> - Disk (`nm-recovery`) and the after-kill readings are recorded, not criteria (LevelDB compaction, B3d).

"""
A['**B3h. Controls.**'] = """> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | an NM or the RM not up; `OutOfMemoryError` in the NM; effective key at `/conf` ≠ the arm's value; fewer than 8 shell containers `RUNNING` within 3 min; a baseline or a heap reading missing | Invalid — fix and re-run the tier |
> | K1 | positive control failed: at 10,000,000 no shell container passes L = 1,000,000 by t = 15 min (stderr not tailed / no retries), or D(10,000,000, 15) − D(10000, 15) ≤ 10 MB | Not confirmed — undetermined |
> | K2 | any sample with L > M | Refuted — does not cap (bypass) |
> | K3 | at 10000: D(10000, 15) − D(10000, 5) > 5 MB, or D(10000, 15) > 10 MB, while L ≤ 10000; or a jhat `value.length` above 2·(M + 66,000) + 2 | Refuted — does not cap (operand capped, NM heap not) |
> | K4 | every A7 band holds | **Confirmed — caps** |
> | K5 | every A7 band of the 10000 and 1,000,000 arms holds; at 10,000,000 L ≤ M always and above 1,000,000, but not all 8 containers reach L = M by t = 15 min (so its heap band is not applied) | Confirmed — caps (the 10,000,000 plateau not reached; to section D) |
> | K6 | anything else | Not confirmed — undetermined |

"""
for k, v in A.items():
    assert t.count(k) == 1, k
    t = t.replace(k, v + k)
open(p, 'w').write(t)
print('amended', len(A))
