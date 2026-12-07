# yarn.nodemanager.container-log-monitor.total-size-limit-bytes — verification solution  <!-- file: cases/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ContainersMonitorImpl.java:919`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/ContainersMonitorImpl.java#L919) — `} else if (totalLogDataBytes > logTotalSizeLimit) {` in `LogMonitorThread.run()` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-05 |
| Estimate | `positive` — when `yarn.nodemanager.container-log-monitor.enable=true`, the NodeManager kills a container (exit status -109) once the summed size of its log directories across all NM log dirs exceeds the limit, so the container's log disk usage stops growing at about the limit plus what it writes in one check interval (+ kill latency). Caveats: off by default; reactive (overshoot, files are not deleted); with one log dir it only binds when it is below `dir-size-limit-bytes`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `yarn.nodemanager.container-log-monitor.total-size-limit-bytes`, a configuration key.
Declared as `YarnConfiguration.NM_CONTAINER_LOG_TOTAL_SIZE_LIMIT_BYTES`
([`YarnConfiguration.java:2059-2060`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L2059-L2060)),
default constant `DEFAULT_NM_CONTAINER_LOG_TOTAL_SIZE_LIMIT_BYTES = 10000000000L` (`YarnConfiguration.java:2061-2062`);
`yarn-default.xml:1921-1925` gives the same value `10000000000` ("The disk space limit, in bytes, for all of a container's logs"). They agree; the
`yarn-default.xml` value is what `conf.getLong` returns at runtime (it is loaded as a default resource), the Java constant is the fallback.
Unit: bytes (decimal default = 10 GB). Set in `yarn-site.xml` of each NodeManager; read once in `ContainersMonitorImpl.serviceInit`
(`ContainersMonitorImpl.java:154-156`) into the field `logTotalSizeLimit` (`:78`), so a change needs an NM restart. Not per-job.
Related keys that gate or shape it (all NM, `yarn-site.xml`, restart):
`yarn.nodemanager.container-log-monitor.enable` (default `false`, `YarnConfiguration.java:2046-2048`, `yarn-default.xml:1902-1903`; read `ContainersMonitorImpl.java:239-241`; thread started only if true, `:314-316`),
`yarn.nodemanager.container-log-monitor.interval-ms` (default 60000, `:148-150`, `yarn-default.xml:1909-1910`),
`yarn.nodemanager.container-log-monitor.dir-size-limit-bytes` (default 1000000000, `:151-153`) — the per-directory sibling check evaluated first,
and `yarn.nodemanager.log-dirs` (which directories are summed).

**A2. What it caps.** Local disk used by **one container's log files**, summed over that container's directory
`<log-dir>/<appId>/<containerId>` in every NM log dir. The compared quantity is `totalLogDataBytes`, a running sum of
`FileUtil.getDU(dir)` (`ContainersMonitorImpl.java:907-909`), where `getDU` recursively sums `File.length()` (apparent size) and skips
symlinks (`hadoop-common/.../fs/FileUtil.java:713-730`). It is a per-container cap, not per-application or per-node.

**A3. Mechanism.**
1. `serviceInit` reads the limit (`ContainersMonitorImpl.java:154-156`); `serviceStart` starts `LogMonitorThread` only if the monitor is enabled (`:314-316`).
2. A container enters `trackingContainers` on `START_MONITORING_CONTAINER` (`:1080-1081`, `:1122-1132`) regardless of whether the memory monitor is enabled; it leaves on `STOP_MONITORING_CONTAINER` (`:1115-1120`).
3. Every `logCheckInterval` ms (`:944`), for each tracked container that is still in the NM context (`:898-901`), it gets the container's log dirs from `ContainerLogsUtils.getContainerLogDirs` (`:903-904`; one `<logDir>/<appId>/<containerId>` per `getLogDirsForRead()` entry, `webapp/ContainerLogsUtils.java:74-86`; it throws for states NEW/LOCALIZING/SCHEDULED/LOCALIZATION_FAILED, `:149-158`, which is caught at `ContainersMonitorImpl.java:937-940`).
4. For each dir in order: add its `getDU` to `totalLogDataBytes` (`:907-909`); if that dir alone exceeds `logDirSizeLimit` → dir message (`:911`); **else** the check
   [`if (totalLogDataBytes > logTotalSizeLimit)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/ContainersMonitorImpl.java#L919)
   → total message (`:920-926`). Strict `>`: a total equal to the limit passes.
5. On either message, and if this thread is the one that removes the container from `trackingContainers` (`:928-929`), it dispatches
   `ContainerKillEvent(containerId, KILLED_FOR_EXCESS_LOGS (-109), msg)` (`:931-933`; `ContainerExitStatus.java:84`) and stops scanning that container (`:935`).
   `ContainerImpl` RUNNING→KILLING on `KILL_CONTAINER` (`container/ContainerImpl.java:440-441`, `KillTransition :1898`), exit code set from the event (`:1912`); the launcher then signals the process (SIGTERM, then SIGKILL after `yarn.nodemanager.sleep-delay-before-sigkill.ms`).
6. Below the limit: nothing happens; the container keeps writing.

Bypass / overshoot:
- Reactive, not preventive: the container can write `rate × (interval + kill latency)` past the limit; default interval is 60 s.
- Nothing is deleted at kill time; the bytes stay on disk until normal log handling (aggregation upload + delete, or `yarn.nodemanager.log.retain-seconds` without aggregation).
- Because the dir check comes first and `totalLogDataBytes` includes the current dir, with a **single log dir** the total check can fire only when `logTotalSizeLimit < logDirSizeLimit`; with defaults (10 GB > 1 GB) it is unreachable then. It binds independently only with several log dirs and a container that writes into more than one of them (the container gets all of them in `$LOG_DIRS`, `launcher/ContainerLaunch.java:299-303,1632-1633`; the executor creates the per-container dir in each, `DefaultContainerExecutor.java:1011-1028`; stdout/stderr go to one chosen dir, `ContainerLaunch.java:249-251`).
- Partial sum: the loop breaks at the first dir where the running sum crosses; dirs later in the list are not counted for that scan.
- Symlinked files/dirs are skipped by `getDU`; hard links are counted per link; sparse files counted by apparent size.
- Disabled by default (`enable=false`): then no check at all.
- Containers not in `context.getContainers()` (finished/removed) are skipped; data written into non-log locations (container work dir in `local-dirs`, `/tmp`) is invisible to it.

**A4. Other consumers.** Same log-dir disks: other containers' logs (each with its own limit), NM disk health checker thresholds on log dirs
(`yarn.nodemanager.disk-health-checker.*`), retained logs of finished containers, NM's own logs if under the same disk. Same container,
outside this cap: container work dir and localized resources in `yarn.nodemanager.local-dirs`, any absolute path the process writes.
Logs of containers killed for this reason are not aggregated when `LimitSizeContainerLogAggregationPolicy` is used
(`logaggregation/LimitSizeContainerLogAggregationPolicy.java:27-31`).

**A5. Evidence beyond the source.** Existing unit test `TestContainersMonitor#testContainerKillOnExcessTotalLogs`
(`hadoop-yarn-server-nodemanager/src/test/java/.../monitor/TestContainersMonitor.java:444-531`): two log dirs, dir limit 100000, total limit 15, 10 bytes in dir1 → no event after 1 s, 10 more bytes in dir2 → `ContainerKillEvent` with -109. Also `testContainerKillOnExcessLogDirectory` (`:373-442`). Docs: `yarn-default.xml:1900-1925`. (The feature is from YARN JIRA "prevent container logs from becoming larger than a configurable size", recalled as YARN-10471; not opened in this session.)

## B. Verification solution

**B1. Claim under test.** With the container log monitor enabled and two NM log dirs, a container writing continuously into both of
its log directories is killed with exit status -109 ("container total log limit") once the summed size exceeds
`total-size-limit-bytes = L`, and its total log bytes stop growing at ≤ L + (write rate × (interval + kill latency)); with the monitor
disabled the same workload grows to its own end size. Refuted if usage passes L + that bound without a kill, or a kill occurs while the total is ≤ L.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk (`rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`), then
`cd /mydata/<run>/src && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager -am install -DskipTests -Dmaven.javadoc.skip=true`.
New test class `TestLogTotalLimitProbe` in `hadoop-yarn-server-nodemanager/src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/`,
`extends BaseContainerManagerTest`, built by copying the setup of `testContainerKillOnExcessTotalLogs` (`TestContainersMonitor.java:444-531`):
mock `Application`/`Container`, mock `LocalDirsHandlerService.getLogDirsForRead()` returning the log-dir list, `NMContext`, mock `AsyncDispatcher` whose
`getEventHandler()` returns a Mockito mock, `NM_PMEM/VMEM_CHECK_ENABLED=false`, `NM_CONTAINER_METRICS_ENABLE=false`, `NM_CONTAINER_LOG_MON_INTERVAL_MS=10`.

> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc72`).** Run folder `$R` = `/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit-run1`.
> Source copy with `copy-source.sh $R/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared
> `~/.m2`, which already holds every 3.4.2 module; the probe runs with `mvn -B test -Dtest=TestLogTotalLimitProbe` inside
> `$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager` (online; JDK 8 `JAVA_HOME`). The B2e step-4 sanity test runs the same way
> (`-Dtest=TestContainersMonitor#testContainerKillOnExcessTotalLogs`). Pass/fail is read from the surefire reports (counts), not
> the Maven exit code. The test class keeps the B2a setup (extends `BaseContainerManagerTest`, mocks as in
> `TestContainersMonitor.java:444-531`).

**B2b. Knobs.** (per test method, set on `monitorConf`)
- U1–U3: two log dirs, `ENABLED=true`, `DIR_SIZE_LIMIT=10·L` (so the dir check never fires first), `TOTAL_SIZE_LIMIT=L ∈ {1000, 100000, 10000000}` bytes (three decades).
- U4 (disabled control): as U2 but `ENABLED=false`.
- U5 (single dir, total < dir): one log dir, `DIR=10·L`, `TOTAL=L=100000`.
- U6 (single dir, defaults order): one log dir, `DIR=100000`, `TOTAL=1000000` (total > dir).

**B2c. Workload.** After `ContainerStartMonitoringEvent`, write chunks of `c = L/10` bytes alternately to `clogDir1/log` and `clogDir2/log`
(append via `FileOutputStream(f, true)`), one chunk per step, sleeping 100 ms (= 10 × interval) after each step, for 25 steps (2.5·L total), stopping at the first
captured event. Arithmetic: total after step k = k·c, so it first exceeds L at step 11 (11·c = 1.1·L); per dir it is ≤ 1.25·L < 10·L, so the dir check cannot fire.
U5: all chunks into the single dir. U6: chunks of 10000 bytes into the single dir.

**B2d. Observables and instruments.** Per step: `FileUtil.getDU` sum of both container dirs (test-side, the same operand as `:907-909`), and
`Mockito.mockingDetails(mockHandler).getInvocations()` → whether a `ContainerKillEvent` arrived, its `getContainerExitStatus()` and `getDiagnostic()`
(parse `Total Size: >=N` or `Log Directory Size: N`). Log each step as `step,totalBytes,eventSeen,exitStatus,messageKind,N` to stdout / surefire output.
Not observable: the exact scan instant (only bounded by 10 ms interval).

**B2e. Procedure.**
1. Write the test class (above), one `@Test` per U1–U6.
2. `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager test -Dtest=TestLogTotalLimitProbe`
3. Collect the step lines from `target/surefire-reports/*TestLogTotalLimitProbe-output.txt`.
4. Also run the existing `-Dtest=TestContainersMonitor#testContainerKillOnExcessTotalLogs` as a sanity check.

> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable; arm U7 (the default value) added.**
> - **One `@Test` per arm**, each with its own `ContainersMonitorImpl`, mocked dispatcher/handler, application/container ids and log
>   dirs `target/TestLogTotalLimitProbe-localLogDir/<arm>/dir<i>`; files deleted in `finally` after `monitor.stop()`. The test
>   methods assert nothing about the outcome (they only print), so every arm runs; an exception is an error.
> - **Knob wiring check:** after `monitor.init(...)` the test reads the private fields `logTotalSizeLimit`, `logDirSizeLimit`,
>   `logCheckInterval` and `logMonitorEnabled` by reflection and prints them (`LTL-CONF,<arm>,…`).
> - **Step loop:** write c bytes (zeros, `FileOutputStream(f, true)`, closed) to the step's target file, sleep 100 ms, then read
>   (a) the test-side total = Σ `FileUtil.getDU(<container dir>)` over the arm's dirs (the NM's own operand), the largest single
>   dir, and (b) the handler's invocations (`Mockito.mockingDetails(mockHandler).getInvocations()`). For each `ContainerKillEvent`:
>   exit status, kind (`TOTAL` if the diagnostic contains "container total log limit", `DIR` if "single log directory limit"),
>   `Limit: (\d+)` and N (`Total Size: >=(\d+)` or `Log Directory Size: (\d+)`). Each step prints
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

**B2f. Predictions.**
- U1–U3: no event at steps 1–10 (total ≤ L; step 10 is exactly L, strict `>` → no event); exactly one `ContainerKillEvent` after step 11, exit -109, message "container total log limit", `N` ∈ (L, 1.1·L] (N may be only dir1's or the full sum, both > L). Event step does not change with L beyond the fixed 11 (scales linearly in bytes).
- U4: no event through step 25 (2.5·L).
- U5: total-limit message at step 11 (single dir, total < dir).
- U6: dir-limit message ("single log directory limit") at the first step with dir > 100000 (step 11); never a total-limit message.

> **A3 (stage 4, 2026-12-05, before any reading) — B2f as exact bands.**
> - U1–U3 (two dirs, c = L/10): 0 events after steps 1–10 (test-side total ≤ L, exactly L at step 10); the first event is seen
>   after step 11 (test-side total = 1.1·L exactly); exactly 1 event after the 500 ms wait; exit −109; kind `TOTAL`; `Limit` in the
>   message = L; N ∈ (L, 1.1·L]. Same event step (11) for all three L; N/L ∈ (1.0, 1.1].
> - U4 (disabled): 0 events through step 25 (total 2.5·L) and after the wait.
> - U5 (one dir, total < dir): as U1–U3 with L = 100000 (step 11, `TOTAL`, N ∈ (100000, 110000], 1 event).
> - U6 (one dir, total > dir): first event after step 11, kind `DIR`, `Limit` 100000, N ∈ (100000, 110000], 1 event, no `TOTAL`.
> - U7 (default, 12 dirs): 0 events through step 100; first event after step 101; kind `TOTAL`; `Limit` 10000000000; N ∈ (10¹⁰,
>   1.01·10¹⁰]; exit −109; 1 event; largest dir ≤ 9·10⁸.
> - `LTL-CONF`: `logTotalSizeLimit` = the arm's L (10000000000 in U7), `logMonitorEnabled` as set.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3 event first at step 11, -109, total message, N ∈ (L, 1.1L] | claim holds in-JVM |
| Event at or before step 10 | check fires at ≤ L: claim wrong (off-by-one or another source) |
| No event in U1–U3 by step 25 | total check not enforcing: claim wrong |
| U4 shows an event | the enable flag is not the gate: trace wrong |
| U6 shows a total message | `else if` ordering traced wrong |
| Event step varies with L at fixed ratio c=L/10 | unexpected non-linear threshold; investigate |

> **A4 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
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

**B2h. Controls.** U4 (disabled) rules out kills from anything else; U6 separates the dir check from the total check; dir limit = 10·L
keeps the dir check out of U1–U3; mock handler records every event so a kill from another path would show its exit status.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: ResourceManager + one NodeManager (no HDFS needed: `fs.defaultFS=file:///`; alternatively NN+DN if the distributed-shell client needs HDFS staging — with `file:///` it stages locally). Build the distribution from the local copy:
`mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`.
`HADOOP_HEAPSIZE_MAX=1g`, `HADOOP_LOG_DIR=/mydata/<run>/daemon-logs`, `hadoop.tmp.dir=/mydata/<run>/tmp` (core-site.xml).
`yarn-site.xml`:
- `yarn.nodemanager.aux-services` = (empty), `yarn.resourcemanager.hostname=localhost`
- `yarn.nodemanager.resource.memory-mb=4096`, `yarn.nodemanager.vmem-check-enabled=false`
- `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`
- `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs1,/mydata/<run>/nm-logs2` (both on local disk with ≥ 2 GB free, disk utilization < 80%)
- `yarn.log-aggregation-enable=false`, `yarn.nodemanager.log.retain-seconds=3600`
- `yarn.nodemanager.container-log-monitor.enable=true`
- `yarn.nodemanager.container-log-monitor.interval-ms=1000`
- `yarn.nodemanager.container-log-monitor.dir-size-limit-bytes=1000000000` (default; per-dir max in the workload is 150 MiB < 1 GB)
- `yarn.nodemanager.container-log-monitor.total-size-limit-bytes=L` (knob)

> **A5 (stage 4, 2026-12-05, before any reading) — B3a and B4 on the stage-4 node.** No `mvn package`: the distribution is a
> copy of the node's built `hadoop-base` (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`),
> configuration in `$R/conf` (`cp -r $R/hadoop/etc/hadoop $R/conf`), `HADOOP_LOG_DIR=$R/daemon-logs`, `HADOOP_PID_DIR=$R/pids`,
> `hadoop.tmp.dir=$R/tmp`, `fs.defaultFS=file:///`, all NM dirs `$R/nm-local`, `$R/nm-logs1`, `$R/nm-logs2`. No HDFS daemon.
> SSH to localhost does not work on the nodes: RM and NM start and stop with `yarn --daemon start|stop resourcemanager|nodemanager`
> (B3e steps 1, 2, 5 and B4; not `start-yarn.sh`/`stop-yarn.sh`). `ulimit -n 65536` in the starting shell. Client:
> `HADOOP_CLIENT_OPTS=-Duser.home=$R/dshome`, the DS jar by absolute path, **`-timeout 1800000`** added to the B3c command (the
> client default is 600 s; the default-value arm of A6 needs a few minutes). Ports 8030–8033, 8088, 8040, 8042 checked free
> before start. Leftover processes are found with `ps -u $(id -un) -o pid=,args=` and killed by PID (not `pkill -f`).

**B3b. Knobs.** `L ∈ {50000000, 100000000}` (50 MB, 100 MB), and a control run with `container-log-monitor.enable=false`. Each change: edit `yarn-site.xml` on the NM, restart NM (`yarn --daemon stop nodemanager; yarn --daemon start nodemanager`).

**B3c. Workload.** Distributed shell, one container, 256 MB: script `/mydata/<run>/fill.sh`:
```bash
#!/bin/bash
# writes 1 MiB every 0.5 s into each container log dir, until 150 MiB per dir
IFS=',' read -ra D <<< "$LOG_DIRS"
for i in $(seq 1 150); do
  for d in "${D[@]}"; do head -c 1048576 /dev/zero >> "$d/fill.log"; done
  sleep 0.5
done
echo done
```
Rate: 2 dirs × 1 MiB / 0.5 s = 4 MiB/s total; run length 75 s; end size 300 MiB (314572800 B). Both L values are reached at ≈12 s and ≈24 s.
Overshoot bound: 4 MiB/s × (1 s interval + ≤ 1 s scan/dispatch/SIGTERM) ≈ ≤ 8 MiB (+ 1 MiB granularity per dir → allow 10 MiB).
Command:
`yarn jar $HADOOP_HOME/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -jar $HADOOP_HOME/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -shell_script /mydata/<run>/fill.sh -num_containers 1 -container_memory 256 -master_memory 512`

**B3d. Observables and instruments.**
- Usage: every 0.5 s, `du -sb /mydata/<run>/nm-logs{1,2}/<appId>/<containerId>` summed (apparent bytes, matching `getDU`), the shell container being the non-`_000001` container id; log timestamp, total.
- Kill: NM log (`$HADOOP_LOG_DIR/*nodemanager*.log`) line "is logging beyond the container total log limit" with `Total Size: >=N`; container exit status -109 in the NM log / `yarn logs` not available (aggregation off) → read `stderr`/diagnostics via `yarn container -status` while the app runs, or the DS AM log line for the completed container's exit status.
- Not directly observable: the scan instant (bounded by the 1 s interval); bytes written between kill dispatch and process death.

**B3e. Procedure.**
1. Format nothing (no HDFS); write config; `start-yarn.sh`; `jps` shows ResourceManager, NodeManager.
2. For each knob value (L=50 MB, L=100 MB, disabled): set `yarn-site.xml`, restart NM, wait for it to register (`yarn node -list`).
3. Start the sampler loop in background writing `/mydata/<run>/samples-<arm>.csv`, run the DS command, wait for the app to finish, stop the sampler.
4. Record max total bytes, time of kill line, N from the kill line, container exit status.
5. `stop-yarn.sh`; `jps` shows no Hadoop process; `rm -rf /mydata/<run>/nm-logs*/application_*` between arms (after recording).

> **A6 (stage 4, 2026-12-05, before any reading) — B3b–B3e made decidable; a third L value and the default arm added.**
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

**B3f. Predictions.**
- L=50 MB: kill line with `Total Size: >=N`, N > 50000000; exit -109; final total ∈ (50000000, 50000000 + 10 MiB] ≈ (50.0 MB, 60.5 MB]; never "done" in the container stdout.
- L=100 MB: same with (100000000, 110485760]; kill ≈ 12 s later than the 50 MB arm.
- Disabled: no kill; container exits 0, "done" in stdout; final total = 314572800 B.
- Each dir stays ≈ half the total (≤ ~55 MB) — well below the 1 GB dir limit, so only the total message appears.

> **A7 (stage 4, 2026-12-05, before any reading) — B3f as exact bands.** The overshoot allowance is fixed here, before any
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

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Kill (-109, total message) and final total within (L, L+10 MiB] for both L; disabled arm reaches 300 MiB | claim holds: usage follows L |
| Final total > L + 10 MiB with a total-limit kill | cap binds but overshoot larger than modelled (kill latency); claim partly wrong — record latency |
| No kill and total reaches 300 MiB with enable=true | constraint does not cap: claim wrong |
| Kill with total ≤ L | something else kills (memory monitor, dir limit): investigate message kind |
| Dir-limit message instead of total | dir limit misconfigured; arm invalid |
| Disabled arm also killed | kill not caused by this check |

> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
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

**B3h. Controls.** Disabled arm (same workload, no cap) is the positive/negative control that growth would continue; two L values show
the stop point moves with L; dir limit kept far above per-dir size; vmem check off and 256 MB container so no memory kill; one NM so
the kill is unambiguously local; message kind and exit status distinguish this check from others.

**B4. Risks and cleanup.** Disk: at most ~300 MiB per arm under `/mydata/<run>/nm-logs*`, plus the build (~several GB) on local disk; never the shared tree or NFS.
Ports: RM 8030-8033/8088, NM 8040/8042/ephemeral — check none in use (`ss -ltn`) or move them. After each arm and at the end: `stop-yarn.sh`, `jps` empty,
`pkill -f fill.sh` if any script survived, `rm -rf /mydata/<run>/nm-logs* /mydata/<run>/nm-local /mydata/<run>/tmp` when done. Unit tier: test writes only under the surefire target dir; `monitor.stop()` in `finally`.

## C. Sources read

- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/ContainersMonitorImpl.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/webapp/ContainerLogsUtils.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerLaunch.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/DefaultContainerExecutor.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/ContainerImpl.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/logaggregation/LimitSizeContainerLogAggregationPolicy.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/api/records/ContainerExitStatus.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FileUtil.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/TestContainersMonitor.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-applications/hadoop-yarn-applications-distributedshell/src/main/java/org/apache/hadoop/yarn/applications/distributedshell/Client.java (options only)

## D. Stage-4 feedback

**2026-12-05/06 — stage 4, run 1 on `pc72` (Jingsong), results `~/writeup-hadoop/out/o64/results.md`.** Unit **Confirmed — caps**
(U4); cluster **Confirmed — caps** (K4); outcome class **true positive**. Not committed by the worker (case file and results outside
the repository; repository HEAD at the run `1ba4ca441`).

- **Amendments before run 1:** A1–A8 (node paths, no `-am install`, `--daemon` starts, DS `-timeout 1800000`, step loop and event
  parsing, a `getDU`-style sampler, exact bands with the 10 MiB overshoot allowance fixed before any reading, complete conclusions
  tables); added the default value (unit U7: 12 log dirs, default limits) and, at the cluster tier, L = 200 MB and a default-value arm
  (`DEF`). No runbook defect.
- **Readings:** unit — the first `container total log limit` event (−109) came after step 11 at L = 10³ / 10⁵ / 10⁷ (N = 1.1·L), and
  after step 101 at the default 10¹⁰ with 12 dirs (N = 1.00097·L); none when disabled; the single-dir arm with total > dir got the
  dir message. Cluster — final container log bytes 50,339,578 / 100,671,226 / 203,431,674 for L = 50 / 100 / 200 MB (excess 0.34 /
  0.67 / 3.43 MB against a 10 MiB allowance), each with one total-limit kill line and exit −109; monitor off: 314,580,735 B, exit 0.
- **The default caveat holds and is sharper than the Estimate states:** at the shipped defaults (1 GB per dir, 10 GB total) the total
  check can fire only when a container's logs span ≥ 11 log dirs; with two dirs the `DEF` arm was killed by the per-dir check at
  1,015,029,498 B in one dir (2.03 GB total). Effective cap: `min(total, n_dirs × dir-limit)`. Worth one line in B1 / the Estimate.
- **Overshoot** was far below the model (kill 25 ms after the line, before the next 0.5 s burst); B3c's bound is conservative.
- **B2a/B3a:** use `copy-source.sh`, not `rsync` of a home-directory tree; do not `-am install` into the shared `~/.m2`; start daemons
  with `yarn --daemon` (no SSH to localhost); pass DS `-timeout`. Sum file lengths like `getDU`, not `du -sb`.
