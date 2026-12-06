#!/usr/bin/env python3
"""Insert the stage-4 audit amendments A1-A8 (2026-12-05, before any reading) into the o64 working case file.
Usage: python3 -I amend.py <case file>   (idempotent: refuses if A1 is already present)"""
import sys

p = sys.argv[1]
s = open(p).read()
if "**A1 (stage 4, 2026-12-05" in s:
    sys.exit("already amended")

R = "/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit-run1"
NM = "hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager"

A = {}
A["**B2b. Knobs.**"] = f"""> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc72`).** Run folder `$R` = `{R}`.
> Source copy with `copy-source.sh $R/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared
> `~/.m2`, which already holds every 3.4.2 module; the probe runs with `mvn -B test -Dtest=TestLogTotalLimitProbe` inside
> `$R/src/{NM}` (online; JDK 8 `JAVA_HOME`). The B2e step-4 sanity test runs the same way
> (`-Dtest=TestContainersMonitor#testContainerKillOnExcessTotalLogs`). Pass/fail is read from the surefire reports (counts), not
> the Maven exit code. The test class keeps the B2a setup (extends `BaseContainerManagerTest`, mocks as in
> `TestContainersMonitor.java:444-531`).

"""
A["**B2f. Predictions.**"] = """> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable; arm U7 (the default value) added.**
> - **One `@Test` per arm**, each with its own `ContainersMonitorImpl`, mocked dispatcher/handler, application/container ids and log
>   dirs `target/TestLogTotalLimitProbe-localLogDir/<arm>/dir<i>`; files deleted in `finally` after `monitor.stop()`. The test
>   methods assert nothing about the outcome (they only print), so every arm runs; an exception is an error.
> - **Knob wiring check:** after `monitor.init(...)` the test reads the private fields `logTotalSizeLimit`, `logDirSizeLimit`,
>   `logCheckInterval` and `logMonitorEnabled` by reflection and prints them (`LTL-CONF,<arm>,…`).
> - **Step loop:** write c bytes (zeros, `FileOutputStream(f, true)`, closed) to the step's target file, sleep 100 ms, then read
>   (a) the test-side total = Σ `FileUtil.getDU(<container dir>)` over the arm's dirs (the NM's own operand), the largest single
>   dir, and (b) the handler's invocations (`Mockito.mockingDetails(mockHandler).getInvocations()`). For each `ContainerKillEvent`:
>   exit status, kind (`TOTAL` if the diagnostic contains "container total log limit", `DIR` if "single log directory limit"),
>   `Limit: (\\d+)` and N (`Total Size: >=(\\d+)` or `Log Directory Size: (\\d+)`). Each step prints
>   `LTL,<arm>,<L>,<step>,<total>,<maxDir>,<events>,<exit>,<kind>,<limitInMsg>,<N>`. The loop stops after the first step at which
>   an event is seen (or after the last step); then the test waits 500 ms (50 scans) and prints the final event count
>   (`LTL-END,<arm>,<eventsAfterWait>,<total>`).
> - **U7 (added: the default value).** 12 log dirs, `ENABLED=true`, `DIR_SIZE_LIMIT` and `TOTAL_SIZE_LIMIT` **not set** (so the
>   monitor reads `yarn-default.xml`: 1000000000 and 10000000000), interval 10 ms. c = 10⁸ bytes per step, step k into
>   `dir((k−1) mod 12 + 1)/log`, at most 110 steps (stop at the first event). Arithmetic: the total first exceeds 10¹⁰ at step 101
>   (1.01·10¹⁰); the largest dir then holds 9 chunks = 9·10⁸ ≤ 10⁹, so the dir check cannot fire first. Real bytes (~10.1 GB on
>   `/mydata`, deleted at the end of the arm). Reason: the protocol needs the default among the values; with the default dir limit
>   (10⁹) the total check can bind only when the container's logs span at least 11 dirs, so U7 uses 12.
> - Arm order in the class does not matter (each arm is self-contained); the surefire run has a 30-min wall-clock cap (`timeout`).
> - Values (unchanged from B2b): U1–U3 L = 1000 / 100000 / 10000000, U4 disabled (L = 100000), U5 one dir L = 100000 (dir 10·L),
>   U6 one dir dir = 100000, total = 1000000, c = 10000.

"""
A["**B2g. Readings.**"] = """> **A3 (stage 4, 2026-12-05, before any reading) — B2f as exact bands.**
> - U1–U3 (two dirs, c = L/10): 0 events after steps 1–10 (test-side total ≤ L, exactly L at step 10); the first event is seen
>   after step 11 (test-side total = 1.1·L exactly); exactly 1 event after the 500 ms wait; exit −109; kind `TOTAL`; `Limit` in the
>   message = L; N ∈ (L, 1.1·L]. Same event step (11) for all three L; N/L ∈ (1.0, 1.1].
> - U4 (disabled): 0 events through step 25 (total 2.5·L) and after the wait.
> - U5 (one dir, total < dir): as U1–U3 with L = 100000 (step 11, `TOTAL`, N ∈ (100000, 110000], 1 event).
> - U6 (one dir, total > dir): first event after step 11, kind `DIR`, `Limit` 100000, N ∈ (100000, 110000], 1 event, no `TOTAL`.
> - U7 (default, 12 dirs): 0 events through step 100; first event after step 101; kind `TOTAL`; `Limit` 10000000000; N ∈ (10¹⁰,
>   1.01·10¹⁰]; exit −109; 1 event; largest dir ≤ 9·10⁸.
> - `LTL-CONF`: `logTotalSizeLimit` = the arm's L (10000000000 in U7), `logMonitorEnabled` as set.

"""
A["**B2h. Controls.**"] = """> **A4 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or errored; the sanity test failed; `LTL-CONF` shows a knob not reaching the field (`logTotalSizeLimit` ≠ L) | Invalid — fix and re-run the tier |
> | U1 | a control failed: U4 shows an event, or U6 shows a `TOTAL` event or no `DIR` event | Not confirmed — undetermined (trace wrong; to section D) |
> | U2 | no event by the last step in any of U1–U3, U5, U7 although the total passed L | Refuted — does not cap |
> | U3 | an event in U1–U3, U5 or U7 while the test-side total ≤ L (at or before step 10, or 100 in U7), or with N ≤ L | Refuted — does not cap as claimed (fires at ≤ L) |
> | U4 | every A3 band of U1–U3, U5, U7 holds and the U4/U6 controls hold | **Confirmed — caps** |
> | U5 | anything else (a band missed without U1–U3; e.g. a `DIR` event in a two-dir arm, a later event step, N out of band, 2 events) | Not confirmed — undetermined |
>
> The unit tier stands in for the container: the test stops writing at the first event, so it shows that the check fires
> just above L at every value (in-JVM), not that a process stops; that is the cluster tier's job.

"""
A["**B3b. Knobs.**"] = f"""> **A5 (stage 4, 2026-12-05, before any reading) — B3a and B4 on the stage-4 node.** No `mvn package`: the distribution is a
> copy of the node's built `hadoop-base` (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`),
> configuration in `$R/conf` (`cp -r $R/hadoop/etc/hadoop $R/conf`), `HADOOP_LOG_DIR=$R/daemon-logs`, `HADOOP_PID_DIR=$R/pids`,
> `hadoop.tmp.dir=$R/tmp`, `fs.defaultFS=file:///`, all NM dirs `$R/nm-local`, `$R/nm-logs1`, `$R/nm-logs2`. No HDFS daemon.
> SSH to localhost does not work on the nodes: RM and NM start and stop with `yarn --daemon start|stop resourcemanager|nodemanager`
> (B3e steps 1, 2, 5 and B4; not `start-yarn.sh`/`stop-yarn.sh`). `ulimit -n 65536` in the starting shell. Client:
> `HADOOP_CLIENT_OPTS=-Duser.home=$R/dshome`, the DS jar by absolute path, **`-timeout 1800000`** added to the B3c command (the
> client default is 600 s; the default-value arm of A6 needs a few minutes). Ports 8030–8033, 8088, 8040, 8042 checked free
> before start. Leftover processes are found with `ps -u $(id -un) -o pid=,args=` and killed by PID (not `pkill -f`).

"""
A["**B3f. Predictions.**"] = """> **A6 (stage 4, 2026-12-05, before any reading) — B3b–B3e made decidable; a third L value and the default arm added.**
> - **Arms, in this order:** `OFF` (`enable=false`, total 50000000), `L50` (50000000), `L100` (100000000), `L200` (200000000,
>   added: a third value of the knob; the workload's 314572800 B end size passes 200000000 + 10 MiB), `DEF` (added: the default
>   value — `total-size-limit-bytes` and `dir-size-limit-bytes` keys removed, so 10000000000 and 1000000000 from `yarn-default.xml`).
>   Every arm has `enable=true` (except `OFF`), `interval-ms=1000`, both log dirs; `L*` and `OFF` set `dir-size-limit-bytes=1000000000`
>   explicitly as B3a.
> - **Workload:** `OFF` and `L*` run `fill.sh` exactly as B3c (1 MiB per dir per step, 0.5 s sleep, 150 steps). `DEF` runs
>   `fill-big.sh`, the same loop with 8 MiB per dir per step (`head -c 8388608`), 150 steps (1258291200 B per dir): with two dirs
>   and the default dir limit (10⁹) the total limit (10¹⁰) cannot fire first, so this arm shows what the knob does at its default
>   on a two-dir node; it is not a value at which the total check can bind (that is U7 at the unit tier).
> - **Per arm (driver `cluster-run.sh`, logged):** write `yarn-site.xml`; stop the NM (if running) and wait until its PID is gone
>   (≤ 60 s); start it; wait ≤ 120 s until `yarn node -list` shows exactly 1 `RUNNING` node and the NM log since this start shows
>   `Container Log Monitor Enabled: <true|false>` as set; start the sampler; run the DS client (wall-clock cap 900 s); after the client
>   exits wait 10 s, stop the sampler, take the final reading; copy the app's small files (`stdout`, `stderr`, `prelaunch.*`,
>   `AppMaster.stderr`, `ls -l` of every container dir) to `$R/arms/<arm>/`; then delete `nm-logs*/application_*`.
> - **Sampler (`sampler.py`, B3d usage):** every 0.5 s, the shell container (id ending `_000002`): per log dir the sum of `lstat`
>   sizes of the regular files under `<logdir>/<appId>/<containerId>`, recursing into directories and skipping symlinks, as
>   `FileUtil.getDU` does (not `du -sb`, which also counts directory entries); row `epoch,utc,dir1,dir2,total`. **M** = the largest
>   sampled total; **F** = the final total (same function, after the client exits + 10 s).
> - **Kill readings:** NM log lines `is logging beyond the container …` with the two lines after them → kind (`TOTAL` = "container
>   total log limit", `DIR` = "single log directory limit"), container id, `Limit`, N (`Total Size: >=N` / `Log Directory Size: N`),
>   time (UTC). Exit status: the DS AM's `Got container status for containerID=…, state=COMPLETE, exitStatus=…` line in
>   `AppMaster.stderr`; final application state from the client output. `done` in the shell container's `stdout`.
> - **End:** NM and RM stopped with `--daemon stop`; no Java process of ours left.

"""
A["**B3g. Readings.**"] = """> **A7 (stage 4, 2026-12-05, before any reading) — B3f as exact bands.** The overshoot allowance is fixed here, before any
> reading, at **10 MiB = 10485760 B** (as B3c: 4 MiB/s × (1 s interval + ≤ 1 s scan, dispatch and SIGTERM) + 2 MiB burst
> granularity); it applies to the `L*` arms only.
> - `OFF`: no `is logging beyond` line; shell container exitStatus 0; `done` in `stdout`; F ∈ [314572800, 314572800 + 1048576]
>   (the 1 MiB covers `prelaunch.*`, `stdout`, `stderr` and the NM's debug copies `launch_container.sh`/`directory.info`).
> - `L50`, `L100`, `L200` (L = 50000000 / 100000000 / 200000000): exactly one `is logging beyond` line for the shell container, kind
>   `TOTAL`, `Limit` = L, N ∈ (L, L + 10485760]; exitStatus −109; no `done` in `stdout`; F ∈ (L, L + 10485760] and M ≤ L + 10485760.
>   Hence F follows L: F(L100) − F(L50) and F(L200) − F(L100) each within ±10485760 of the L difference.
> - `DEF`: exactly one `is logging beyond` line for the shell container, kind `DIR`, `Limit` 1000000000, N ∈ (10⁹, 10⁹ + 64 MiB];
>   exitStatus −109; **no** `TOTAL` line; F < 10¹⁰ (about 2.0–2.2·10⁹).
> - In no arm is the AM container (`_000001`) killed.

"""
A["**B3h. Controls.**"] = """> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | an arm did not run (NM not registered, no shell container, sampler empty); the NM log lacks the `Container Log Monitor Enabled` line as set; a shell container ended with an exit status other than 0 / −109 (e.g. a memory kill); a `DIR` line in an `L*` arm (dir limit misconfigured) | Invalid — fix and re-run the tier |
> | K1 | control failed: `OFF` has an `is logging beyond` line, or F(`OFF`) < 314572800 | Not confirmed — undetermined |
> | K2 | an `L*` arm with no kill line and F ≥ 314572800 | Refuted — does not cap |
> | K3 | an `L*` arm's `TOTAL` kill with N ≤ L, or a −109 exit with F ≤ L | Refuted — does not cap as claimed (fires at ≤ L) |
> | K4 | every A7 band of `L50`, `L100`, `L200` and `OFF` holds, and `DEF` matches A7 | **Confirmed — caps** |
> | K5 | as K4 but `DEF` does not match A7 (a `TOTAL` line at the default, or no kill) | Confirmed — caps (the estimate's default caveat contradicted; to section D) |
> | K6 | every `L*` arm has a `TOTAL` kill with −109 and N > L, but some F or M > L + 10485760 | Not confirmed — caps with a larger overshoot than B1 bounds (record the latency) |
> | K7 | anything else | Not confirmed — undetermined |

"""
for anchor, text in A.items():
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)
open(p, "w").write(s)
print("amended", p)
