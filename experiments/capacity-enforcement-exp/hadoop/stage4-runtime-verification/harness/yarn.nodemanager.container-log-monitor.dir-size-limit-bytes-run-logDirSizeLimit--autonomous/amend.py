#!/usr/bin/env python3
# Inserts the dated stage-4 amendments A1-A9 (2026-12-05, before any reading) into the order-63 case file.
import sys
p = sys.argv[1]
t = open(p).read()
assert 'A1 (stage 4, 2026-12-05' not in t, 'already amended'
R = '/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit-run1'
A = {}
A['**B2b. Knobs.**'] = f"""> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc72`).** Source copy with
> `copy-source.sh {R}/src`. **No `-am install`**: it would overwrite the shared `~/.m2`, which already holds every 3.4.2 module;
> the test runs with `mvn -B test -Dtest=TestLogDirSizeLimitBoundary` inside the nodemanager module of the copy (Maven online).
> The test class is `harness/TestLogDirSizeLimitBoundary.java`, copied into the module before the run. `localLogDir` is the
> module's `target/TestLogDirSizeLimitBoundary-localLogDir` on `/mydata` (local disk).

"""
A['**B2f. Predictions.**'] = """> **A2 (stage 4, 2026-12-05, before any reading) — B2c–B2e made exact.**
> - **Arms** (test methods, one surefire JVM, run in this order): `testL1M`, `testL4M`, `testL16M` (3 repetitions each),
>   `testBoundary` (L = 1 MiB), `testControlDisabled` (L = 1 MiB, enable = false). Every repetition builds a new
>   `ContainersMonitorImpl` (init/start … stop) and a new application id (`ApplicationId.newInstance(<per-run stamp>, 1)`), so each
>   run has a fresh, empty `<localLogDir>/<appId>/<cid>` and a fresh `trackingContainers`.
> - **Writer:** a thread appends chunks of c = 65,536 bytes (`'x'`) to `<containerLogDir>/stdout` with an unbuffered
>   `FileOutputStream` in append mode, sleeping 50 ms after each chunk; before each chunk it checks a "killed" flag and stops if
>   set; it also stops once it has written 4·L bytes. Nothing else is written into the directory.
> - **Kill handler:** the dispatcher (`mock(AsyncDispatcher.class)`) returns a recording `EventHandler`; on each
>   `ContainerKillEvent` it records the time, the exit status, the message, `FileUtil.getDU(containerLogDir)` (D_handler), sets
>   the flag, and counts the events. **D_check** = the `Log Directory Size:` number parsed from the message (the operand of the
>   check at `:911`). The handler runs synchronously in the monitor thread, right after the check.
> - **End of a run:** wait until a kill was recorded and the writer has exited, or the writer has finished 4·L and 2 s (20
>   intervals) have passed, or 60 s; then `monitor.stop()`; **D_final** = `getDU` of the directory after the writer has exited.
> - **Boundary:** one `write` of exactly L bytes (dir = L), wait 1,000 ms (10 intervals), record kill events (expected 0); append
>   1 byte, wait up to 2,000 ms for a kill, record D_check and the time from the append to the kill event (t_b).
> - **Output:** one line per run, `LDS,<arm>,<rep>,L,enabled,killEvents,exitStatus,singleMsg,totalMsg,D_check,D_handler,D_final,
>   bytesWritten,chunks,tKillMs` (`singleMsg`/`totalMsg` = whether the message contains `single log directory limit` /
>   `total log limit`), plus `LDS-B` lines for the boundary. The test makes no assertions beyond running to the end; the verdict is
>   taken from the lines. Total surefire timeout 15 min.

"""
A['**B2g. Readings.**'] = """> **A3 (stage 4, 2026-12-05, before any reading) — B2f as bands; overshoot allowance fixed.** c = 65,536 B. Between a check
> that saw DU ≤ L and the next one (100 ms interval + `getDU` time) at most 3 chunks can start at 50 ms spacing, and after the
> kill at most 1 chunk is in flight, so:
> - **Enabled arms (L = 1, 4, 16 MiB; 9 runs):** exactly one kill event per run, exit status −109, `singleMsg` true and
>   `totalMsg` false; **L < D_check ≤ L + 3c** (≤ L + 196,608 B); **D_check ≤ D_final ≤ L + 4c** (overshoot allowance
>   **4c = 262,144 B**, i.e. D_final/L ≤ 1.25 / 1.0625 / 1.0156). "Scales with L" is the per-arm band itself (D_final ∈ (L, L + 4c]).
> - **Boundary:** 0 kill events while DU = L (10 intervals); after the extra byte one kill event with D_check = L + 1 and
>   t_b ≤ 300 ms (two intervals + 100 ms).
> - **Control (enable = false):** 0 kill events; D_final = 4·L = 4,194,304 B exactly.

"""
A['**B2h. Controls.**'] = """> **A4 (stage 4, 2026-12-05, before any reading) — B2g completed: order, verdict and Effect.** The first row that matches wins.
>
> | Row | Observation | Verdict | Effect on the constraint |
> |---|---|---|---|
> | U0 | The test did not run to its end, a run lacks its `LDS` line, an enabled run with no kill wrote < 2·L, the control wrote < 4·L, or any message contains `total log limit` | **Invalid** (fix and restart the tier) | — |
> | U1 | An enabled run wrote ≥ 2·L (D_final ≥ 2·L) with no kill event | **Refuted** | does not cap |
> | U2 | A kill with D_check ≤ L, a kill in the boundary while DU = L, or an exit status ≠ −109 | **Refuted** (comparison or effect not as traced) | caps |
> | U3 | The control (enable = false) records a kill event | **Refuted** (gate not as traced) | caps |
> | U4 | Every enabled run killed once with −109 by the single-dir message, but some D_check > L + 3c, D_final > L + 4c, or the boundary kill took > 300 ms | **Not confirmed** (overshoot larger than the frozen allowance) | caps |
> | U5 | All A3 bands met: enabled runs, boundary and control | **Confirmed** | caps |
> | U6 | Anything else | **Not confirmed** | undetermined |
>
> Effect `caps` (not `caps only on some paths`): the claim is conditional on `enable = true`; the default-off gate and the
> per-root limit (A3 (d)) are preconditions recorded in the case, not tested bypasses.

"""
A['**B3b. Knobs.**'] = f"""> **A5 (stage 4, 2026-12-05, before any reading) — B3a/B3e on the stage-4 node.** No `mvn package`: the run uses a copy of
> the node's built distribution, `cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $RUN/hadoop`, with
> `$RUN = {R}/cluster`. `HADOOP_CONF_DIR=$RUN/conf` (a `cp -r` of `etc/hadoop` with the B3a site files),
> `HADOOP_LOG_DIR=$RUN/logs`, `HADOOP_PID_DIR=$RUN/pids`, `JAVA_HOME` = JDK 8. SSH to `localhost` does not work on the nodes, so
> B3e step 1 is `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`, `yarn --daemon start
> resourcemanager|nodemanager`, then `hdfs dfsadmin -safemode wait` and `hdfs dfs -mkdir -p /user/$USER`; B4's stop is the
> matching `--daemon stop` calls. Ports 9000/9870/9864/9866/9867/8088/8030–8033/8040/8042 are checked free first.

"""
A['**B3d. Observables and instruments.**'] = """> **A6 (stage 4, 2026-12-05, before any reading) — B3b/B3c: the default value as a third arm; client timeout.**
> - **Arms, in order:** E50 (L = 50,000,000), E100 (L = 100,000,000), **E1G (the default: the `dir-size-limit-bytes` key is
>   left out of `yarn-site.xml`, so `yarn-default.xml`'s 1,000,000,000 applies; the kill message's `Limit:` shows it)**, C
>   (`enable = false`, L key left out). Group A needs the default among ≥ 3 values; at 1 MiB/s it takes ≈ 954 s to reach.
> - Logger iterations: 300 (E50, E100, C, as B3c) and **1,100 for E1G** (same chunk and rate; 1,100 × 1,048,577 B = 1.153 GB
>   > L). The logger script is `$RUN/logger.sh <iterations>`.
> - DS client with **`-timeout 1800000`** added (the default 600,000 ms would kill the E1G application before it reaches L).
> - Interval `2000`, total limit `1000000000000`, pmem/vmem checks off, in every arm.

"""
A['**B3f. Predictions.**'] = """> **A7 (stage 4, 2026-12-05, before any reading) — B3d/B3e made exact.**
> - **Directory size as the check sees it:** `getDU` sums file lengths and does not count directories, while `du -sb` adds each
>   directory's 4,096 B. The sampler therefore records **D_files** = sum of `find <dir> -type f -printf '%s'` (= `getDU`), plus
>   `du -sb`, `du -sB1` (allocated bytes: the real disk) and the size of `stdout`, once per second, with `date +%s.%N`, for the
>   worker container `container_*_000002` of the arm's application; and `df -B1 $RUN` every 10 s.
> - **Per arm:** write `yarn-site.xml`, (re)start the NodeManager, wait for `Container Log Monitor Enabled: true` (`false` for C)
>   in the new NM log section, start the sampler, submit DS, wait for the application to end (`yarn application -status`, poll
>   10 s; cap 1,500 s for E1G, 600 s otherwise), wait 10 s more, then record: the NM log lines `is logging beyond the container`
>   (with `Limit:` and `Log Directory Size:`, = D_check), the kill/exit lines of the container, the AM's `exitStatus=` line
>   (`AppMaster.stderr`), the final status, **D_final** (D_files after the end), the file listing of the container dir, and copy
>   the small files (`AppMaster.stderr`, `stderr`, `prelaunch.*`, `directory.info`, `launch_container.sh`) to `$RUN/arms/<arm>/`.
>   All of this before the next NM restart, because with aggregation off a restarted NM deletes old container logs.
> - **Write rate r:** slope of D_files over the samples between 10 s after the first nonzero sample and the kill (bytes/s).
> - **Times:** daemon log lines are UTC, the sampler is epoch; t_kill = kill-line time − first nonzero sample time.

"""
A['**B3g. Readings.**'] = """> **A8 (stage 4, 2026-12-05, before any reading) — B3f as bands; overshoot allowance fixed.** Chunk c = 1,048,577 B, written
> in a burst at the start of each ≈ 1 s period. Between a check that saw D ≤ L and the next (2 s interval) at most 3 bursts can
> start; from the check to the process group's death (dispatch, cleanup, SIGTERM, SIGKILL after 250 ms) the allowance is 2 s,
> i.e. 2 more bursts. So, for each enabled arm (E50, E100, E1G):
> - one kill line with the single-dir message, `Limit:` = L, and **L < D_check ≤ L + 3c** (+ 3,145,731 B);
> - container exit status −109 (NM or AM log);
> - **D_check ≤ D_final ≤ L + 5c**: overshoot allowance **5c = 5,242,885 B** (E50 ≤ 55,242,885; E100 ≤ 105,242,885;
>   E1G ≤ 1,005,242,885);
> - D_files flat after the kill: the samples from 3 s after the kill line to the end differ by ≤ 4,096 B;
> - informational, not a band: t_kill ≈ L / r, application FAILED.
> - **Control C:** no kill line; the container exits 0 after all 300 iterations; `stdout` = 300 × c = **314,573,100 B** exactly,
>   D_final ≤ 314,573,100 + 65,536 B (other small files).

"""
A['**B3h. Controls.**'] = """> **A9 (stage 4, 2026-12-05, before any reading) — B3g completed: order, verdict and Effect.** The first row that matches wins.
>
> | Row | Observation | Verdict | Effect on the constraint |
> |---|---|---|---|
> | K0 | A daemon did not start, the `Container Log Monitor Enabled:` line does not match the arm, the worker container never ran, an arm ended with D_final < L and no kill (writer short), the AM container was killed, a pmem/vmem or `total log limit` kill, or the volume filled | **Invalid** (fix and restart the tier) | — |
> | K1 | An enabled arm: no kill line and the container ran all its iterations (D_final > L + 5c) | **Refuted** | does not cap |
> | K2 | An enabled arm: a kill line but D_files keeps growing past L + 5c (the process was not stopped) | **Refuted** | does not cap |
> | K3 | A kill with D_check ≤ L or `Limit:` ≠ L, or exit status ≠ −109 | **Refuted** (comparison or effect not as traced) | caps |
> | K4 | Control C killed by the log monitor | **Refuted** (gate not as traced) | caps |
> | K5 | Every enabled arm killed by the single-dir check with −109, but some D_check > L + 3c, D_final > L + 5c, or D_files not flat | **Not confirmed** (overshoot larger than the frozen allowance) | caps |
> | K6 | All A8 bands met in E50, E100, E1G and C | **Confirmed** | caps |
> | K7 | Anything else | **Not confirmed** | undetermined |

"""
for k, v in A.items():
    assert t.count(k) == 1, k
    t = t.replace(k, v + k)
open(p, 'w').write(t)
print('amended', len(A))
