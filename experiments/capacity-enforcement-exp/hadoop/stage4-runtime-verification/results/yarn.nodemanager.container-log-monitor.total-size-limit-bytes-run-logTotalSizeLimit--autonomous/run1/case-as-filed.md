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

**B2f. Predictions.**
- U1–U3: no event at steps 1–10 (total ≤ L; step 10 is exactly L, strict `>` → no event); exactly one `ContainerKillEvent` after step 11, exit -109, message "container total log limit", `N` ∈ (L, 1.1·L] (N may be only dir1's or the full sum, both > L). Event step does not change with L beyond the fixed 11 (scales linearly in bytes).
- U4: no event through step 25 (2.5·L).
- U5: total-limit message at step 11 (single dir, total < dir).
- U6: dir-limit message ("single log directory limit") at the first step with dir > 100000 (step 11); never a total-limit message.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3 event first at step 11, -109, total message, N ∈ (L, 1.1L] | claim holds in-JVM |
| Event at or before step 10 | check fires at ≤ L: claim wrong (off-by-one or another source) |
| No event in U1–U3 by step 25 | total check not enforcing: claim wrong |
| U4 shows an event | the enable flag is not the gate: trace wrong |
| U6 shows a total message | `else if` ordering traced wrong |
| Event step varies with L at fixed ratio c=L/10 | unexpected non-linear threshold; investigate |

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

**B3f. Predictions.**
- L=50 MB: kill line with `Total Size: >=N`, N > 50000000; exit -109; final total ∈ (50000000, 50000000 + 10 MiB] ≈ (50.0 MB, 60.5 MB]; never "done" in the container stdout.
- L=100 MB: same with (100000000, 110485760]; kill ≈ 12 s later than the 50 MB arm.
- Disabled: no kill; container exits 0, "done" in stdout; final total = 314572800 B.
- Each dir stays ≈ half the total (≤ ~55 MB) — well below the 1 GB dir limit, so only the total message appears.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Kill (-109, total message) and final total within (L, L+10 MiB] for both L; disabled arm reaches 300 MiB | claim holds: usage follows L |
| Final total > L + 10 MiB with a total-limit kill | cap binds but overshoot larger than modelled (kill latency); claim partly wrong — record latency |
| No kill and total reaches 300 MiB with enable=true | constraint does not cap: claim wrong |
| Kill with total ≤ L | something else kills (memory monitor, dir limit): investigate message kind |
| Dir-limit message instead of total | dir limit misconfigured; arm invalid |
| Disabled arm also killed | kill not caused by this check |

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

none yet
