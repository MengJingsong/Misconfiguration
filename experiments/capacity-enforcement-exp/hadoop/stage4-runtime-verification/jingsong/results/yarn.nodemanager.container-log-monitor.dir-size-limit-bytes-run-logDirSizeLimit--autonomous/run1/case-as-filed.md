# yarn.nodemanager.container-log-monitor.dir-size-limit-bytes — verification solution  <!-- file: cases/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ContainersMonitorImpl.java:911`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/ContainersMonitorImpl.java#L911) — `if (currentDirSizeBytes > logDirSizeLimit)` in `LogMonitorThread.run()` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-05 |
| Estimate | `positive` — when `yarn.nodemanager.container-log-monitor.enable=true`, a container whose log directory (under one `yarn.nodemanager.log-dirs` root) exceeds the limit is killed (exit status `KILLED_FOR_EXCESS_LOGS`, -109), so its log-disk usage stops growing at the limit plus at most one check interval of writing. Caveats: the monitor is off by default, the kill does not free the bytes already written, and overshoot scales with `interval-ms` × write rate. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `yarn.nodemanager.container-log-monitor.dir-size-limit-bytes`, a configuration key.
Declared as `YarnConfiguration.NM_CONTAINER_LOG_DIR_SIZE_LIMIT_BYTES` at
[`YarnConfiguration.java:2054-2055`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L2054-L2055)
(`NM_PREFIX + "container-log-monitor.dir-size-limit-bytes"`), Java default
`DEFAULT_NM_CONTAINER_LOG_DIR_SIZE_LIMIT_BYTES = 1000000000L` (`YarnConfiguration.java:2056-2057`);
`yarn-default.xml:1914-1918` has the same value `1000000000`, so both agree (the xml value is what `conf.getLong` returns when the default resources load; identical anyway). Unit: bytes (apparent file length). Set in `yarn-site.xml` on each NodeManager; read once in `ContainersMonitorImpl.serviceInit` (`ContainersMonitorImpl.java:151-153`) into the field `logDirSizeLimit` (`:77`), so a change needs an NM restart. Read by the NodeManager only.
Related keys (named, not the primary): the gate `yarn.nodemanager.container-log-monitor.enable` (`YarnConfiguration.java:2046-2048`, default `false`, `yarn-default.xml:1902-1903`; read at `ContainersMonitorImpl.java:239-241`; the thread starts only if true, `:314-316`); the period `yarn.nodemanager.container-log-monitor.interval-ms` (`YarnConfiguration.java:2050-2052`, default 60000, read `:148-150`, used `:944`); the sibling total limit `yarn.nodemanager.container-log-monitor.total-size-limit-bytes` (`YarnConfiguration.java:2059-2062`, default 10000000000, checked at `:919`). Documented in `hadoop-yarn-site/src/site/markdown/NodeManager.md:218-221`.

**A2. What it caps.** Local disk: the bytes in **one** per-container log directory `<log-dir>/<appId>/<containerId>` (one per `yarn.nodemanager.log-dirs` root, `ContainerLogsUtils.java:74-86`), i.e. the container's `stdout`, `stderr`, `syslog`, etc. The compared quantity is `currentDirSizeBytes = FileUtil.getDU(dir)` (`ContainersMonitorImpl.java:906`), a recursive sum of `File.length()` that skips symlinks (`FileUtil.java:713-730`) — apparent size, not allocated blocks.

**A3. Mechanism.**
1. `serviceInit` reads the limit, interval and enable flag (`ContainersMonitorImpl.java:148-156`, `:239-241`); `serviceStart` starts `LogMonitorThread` if enabled (`:314-316`).
2. Containers enter `trackingContainers` on `START_MONITORING_CONTAINER` (`:1080-1081`, `:1122-1131`), which `ContainerImpl` sends after launch (`ContainerImpl.java:1091-1094`); this is independent of the pmem/vmem monitor flag (`containersMonitorEnabled`), so log monitoring works with memory checks off.
3. `LogMonitorThread.run()` (`:893-950`) loops every `logCheckInterval` ms over tracked containers; skips ones absent from the NM context (`:898-901`); gets the container's log dirs (`:903-904`; `ContainerLogsUtils.getContainerLogDirs` throws for states NEW/LOCALIZING/SCHEDULED/LOCALIZATION_FAILED, `ContainerLogsUtils.java:149-158`, caught at `:937-940`).
4. For each dir: `getDU`, add to the running total, then the check
   [`if (currentDirSizeBytes > logDirSizeLimit)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/ContainersMonitorImpl.java#L911)
   (strict `>`), else `totalLogDataBytes > logTotalSizeLimit` (`:919`).
5. True: build a kill message (`:912-918`), remove the container from `trackingContainers` (`:928-929`, so it is killed once), log WARN, dispatch `ContainerKillEvent(containerId, KILLED_FOR_EXCESS_LOGS, msg)` (`:930-933`; `ContainerExitStatus.java:84`, value -109), break. False: nothing; re-checked next interval.
6. The kill goes through the normal container kill path (same dispatcher as the pmem/vmem kill at `:805-...`), which signals the process (SIGTERM, then SIGKILL after `yarn.nodemanager.sleep-delay-before-sigkill.ms`, default 250, `yarn-default.xml:2530-2531`).

Bypass / overshoot: (a) disabled by default — no cap at all unless `enable=true`; (b) polling: bytes written between checks (up to `interval-ms`, default 60 s) plus kill latency overshoot the limit; (c) the kill does not delete anything — the over-limit directory stays until log aggregation uploads/deletes it or `yarn.nodemanager.log.retain-seconds` (10800) expires; (d) the limit is per root dir: a container with dirs under N log-dir roots could hold up to N×limit before the total limit (`:919`) applies; (e) only the log dir is measured — writes to the container work dir (`yarn.nodemanager.local-dirs`), `/tmp` or HDFS are not counted; symlinked content is skipped (`FileUtil.java:723`); (f) exceptions (e.g. ACL check failure) silently skip a container for that round (`:937-940`); (g) files deleted-but-open are not seen by `getDU`.

**A4. Other consumers.** Same disk (the log-dir volume): other containers' logs (each capped separately), NM's own logs (`HADOOP_LOG_DIR`), local-dirs if co-located, aggregated-log staging. The NM disk health checker (`yarn.nodemanager.disk-health-checker.*`) marks a full log-dir bad, which is a separate node-level mechanism, not this cap. Log aggregation policy `LimitSizeContainerLogAggregationPolicy.java:30` treats `KILLED_FOR_EXCESS_LOGS` specially (consumer of the outcome, not of the limit).

**A5. Evidence beyond the source.** `hadoop-yarn-site/src/site/markdown/NodeManager.md:218-221` (r3.4.2 docs: https://hadoop.apache.org/docs/r3.4.2/hadoop-yarn/hadoop-yarn-site/NodeManager.html); existing tests `TestContainersMonitor.testContainerKillOnExcessLogDirectory` (`TestContainersMonitor.java:374-443`, limit 10 bytes, 35-byte file → kill event with -109) and `testContainerKillOnExcessTotalLogs` (`:445-529`).

## B. Verification solution

**B1. Claim under test.** With the log monitor enabled, a container whose single log directory grows past `dir-size-limit-bytes` = L is killed with exit status -109 within one check interval, so the directory's final size is > L and ≤ L + r·(interval + kill latency) for write rate r; at sizes ≤ L it is not killed. With the monitor disabled (default) the directory grows without bound.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+, a local copy of the tree (never the shared tree). Module `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager`. Build: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager -am install -DskipTests`. Add a test class `TestLogDirSizeLimitBoundary.java` in `src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/`, extending `BaseContainerManagerTest` like `TestContainersMonitor` (so `context`, `localLogDir`, `conf` exist), with the setup copied from `testContainerKillOnExcessLogDirectory` (`TestContainersMonitor.java:374-420`: mocked `Application`/`Container`, `NMContext` with a mocked `LocalDirsHandlerService` returning `localLogDir`, `NM_PMEM_CHECK_ENABLED=false`, `NM_VMEM_CHECK_ENABLED=false`, `NM_CONTAINER_METRICS_ENABLE=false`). Run: `mvn -pl <module> test -Dtest=TestLogDirSizeLimitBoundary`. `localLogDir` must be on local disk (`target/` of the local copy).

**B2b. Knobs.** `NM_CONTAINER_LOG_DIR_SIZE_LIMIT_BYTES` L ∈ {1048576 (1 MiB), 4194304 (4 MiB), 16777216 (16 MiB)} — three values spanning 16× so a fixed-ceiling or ignored-limit result is distinguishable; `NM_CONTAINER_LOG_TOTAL_SIZE_LIMIT_BYTES` = 10^12 (out of the way); `NM_CONTAINER_LOG_MON_INTERVAL_MS` = 100; `NM_CONTAINER_LOG_MONITOR_ENABLED` = true (and false for the control). Set on `monitorConf` before `monitor.init`.

**B2c. Workload.** A writer thread appends 65536-byte chunks to `<containerLogDir>/stdout` every 50 ms (r ≈ 1.25 MiB/s) until it is told to stop or reaches 4·L. Instead of a Mockito mock handler, the dispatcher's `EventHandler` is a small class that, on a `ContainerKillEvent`, records `System.nanoTime()`, the exit status and `FileUtil.getDU(containerLogDir)`, and sets a flag the writer checks before each chunk (simulating the process dying). Reaching L takes L/r: 0.8 s, 3.2 s, 12.8 s. Boundary sub-case: write exactly L bytes in one go, wait 10 intervals (no kill expected), then write 1 more byte (kill expected).

**B2d. Observables and instruments.** In-test: kill event (yes/no, exit status), `getDU` at kill time (D_kill), DU after the writer stops (D_final), bytes written; each L repeated 3 times. Not observable: the real process kill (mocked).

**B2e. Procedure.** 1) Build. 2) For each L: create fresh `<localLogDir>/<appId>/<cid>`, init/start monitor, put app and container into ctx, `monitor.handle(new ContainerStartMonitoringEvent(cid,1,1,1,0,0))`, start writer, wait for kill or 4·L bytes (timeout 60 s), stop writer, `monitor.stop()`, record. 3) Boundary sub-case at L = 1 MiB. 4) Control: L = 1 MiB with enable=false, writer runs to 4·L. 5) Print a table (L, D_kill, D_final, killed, exit status).

**B2f. Predictions.** Enabled: one kill event per run, exit status -109; L < D_kill ≤ L + 3·65536 (interval 100 ms ≈ 2 chunks plus one in flight), so D_final/L ≈ 1.00–1.19 at 1 MiB, ≤ 1.05 at 4 MiB, ≤ 1.012 at 16 MiB; D_final scales linearly with L. Boundary: exactly L bytes → no kill after 10 intervals; L+1 → kill within ≤ 2 intervals. Control (disabled): no kill, D_final = 4·L = 4 MiB.

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Kill with -109, L < D_final ≤ L + ~3 chunks, scaling with L | Claim confirmed (mechanism caps the dir) |
| No kill while D ≫ L (enabled) | Claim wrong: the check does not fire |
| Kill at D ≤ L | Claim wrong: comparison not as traced (e.g. `>=` or another quantity) |
| D_final ≫ L + r·interval | Overshoot not bounded as traced (e.g. interval not honoured) |
| Control: no kill, D = 4·L | Gate works; growth unbounded without the monitor |
| Control kills | Some other path enforces; enable flag not as traced |

**B2h. Controls.** Disabled-monitor run (same workload); total limit set to 10^12 so only line 911 can fire (check message text "single log directory limit"); pmem/vmem checks off so no memory kill; fresh dir per run.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode + DataNode (for DistributedShell staging) and ResourceManager + one NodeManager, from `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` built in a local copy; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop` where `$RUN` is a local-disk dir with ≥ 5 GB free. `HADOOP_HEAPSIZE_MAX=1g`, `HADOOP_LOG_DIR=$RUN/logs`. `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$RUN/tmp`. `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$RUN/nn`, `dfs.datanode.data.dir=$RUN/dn`. `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.local-dirs=$RUN/nm-local`, `yarn.nodemanager.log-dirs=$RUN/nm-logs` (single root), `yarn.nodemanager.resource.memory-mb=4096`, `yarn.log-aggregation-enable=false`, `yarn.nodemanager.log.retain-seconds=86400` (keep logs for measurement), `yarn.nodemanager.pmem-check-enabled=false`, `yarn.nodemanager.vmem-check-enabled=false`, plus the knobs below. Executor: default `DefaultContainerExecutor`.

**B3b. Knobs.** `yarn.nodemanager.container-log-monitor.enable=true`; `...dir-size-limit-bytes` L ∈ {50000000, 100000000}; `...total-size-limit-bytes=1000000000000`; `...interval-ms=2000`. Control run: `enable=false`. Each change in `yarn-site.xml` needs `yarn --daemon stop nodemanager; yarn --daemon start nodemanager`.

**B3c. Workload.** DistributedShell, one container writing ~1 MiB/s to stdout for 300 s (≈ 314 MB total, > 3·L for both L):
`$RUN/logger.sh`: `for i in $(seq 1 300); do head -c 1048576 /dev/zero | tr '\0' 'x'; echo; sleep 1; done`
`yarn jar $RUN/hadoop/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar org.apache.hadoop.yarn.applications.distributedshell.Client -jar $RUN/hadoop/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -shell_script $RUN/logger.sh -num_containers 1 -container_memory 256 -master_memory 512`
DS redirects the shell's stdout to `<LOG_DIR>/stdout` (`ApplicationMaster.java:1532`). L is reached after ≈ 48 s (50 MB) / 95 s (100 MB).

**B3d. Observables and instruments.** Per second: `du -sb $RUN/nm-logs/<appId>/<containerId_..._000002>` (apparent bytes, matches `getDU`) and `df -B1 $RUN`. Events: NM log `$RUN/logs/yarn-*-nodemanager-*.log` lines "is logging beyond the container single log directory limit" and "Container Log Monitor Enabled: true"; container exit status -109 in the NM log / `yarn logs` is unavailable (aggregation off) so use NM log and RM app diagnostics (`yarn application -status <appId>`). Write rate r from DU slope before the kill.

**B3e. Procedure.** 1) Format NN (`hdfs namenode -format`), `start-dfs.sh`, `start-yarn.sh`; `jps` shows NameNode, DataNode, ResourceManager, NodeManager. 2) Set knobs, restart NM, confirm the NM log line "Container Log Monitor Enabled: true". 3) Start a sampler (`while true; do date +%s; du -sb $RUN/nm-logs/*/*_000002 2>/dev/null; sleep 1; done > $RUN/du-L.txt &`). 4) Submit the DS job; wait for completion (≤ 6 min). 5) Stop the sampler; record max DU, kill time, exit status. 6) Repeat for the second L, then the control (`enable=false`). 7) Stop everything (B4).

**B3f. Predictions.** Enabled, L = 50 MB: container killed with -109 ~48–52 s after start; max DU in (50,000,000; 50,000,000 + r·(2 s + 0.25 s + ~1 s)] ≈ ≤ 53.5 MB; DU flat after the kill; app finishes FAILED/with failed container count 1, far short of 300 s. L = 100 MB: same with ≈ 100–103.5 MB, kill ~95–100 s. Control: no kill, DU reaches ≈ 314,573,100 bytes (300 × 1,048,577), app SUCCEEDED after ~300 s. Max DU − L ≤ r·(interval + 1.5 s) in both enabled runs.

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| Kill with -109 near L, DU flat afterwards, max DU − L ≤ ~3.5 MB, scales with L | Claim confirmed |
| Enabled but DU reaches ~314 MB, no kill | Claim wrong (cap not enforced on the real path) |
| Kill message but DU keeps growing | Kill path does not stop the writer (process not killed) |
| Max DU ≫ L + r·(interval+latency) | Overshoot larger than traced |
| Control reaches ~314 MB without kill | Positive control: workload does push the dir far past L when uncapped |
| Kill at DU < L or for another reason (pmem, total limit) | Confounded; rerun with confounders off |

**B3h. Controls.** Monitor-disabled run with the identical workload; pmem/vmem checks off (no memory kill); total limit 10^12 (only line 911 can fire; check message text); single log-dir root; AM container's own logs are < 1 MB (≪ L) so it is not killed; free-space check that the volume does not fill (disk-health-checker would intervene at 90 % used).

**B4. Risks and cleanup.** Unit: files only under the module `target/`; delete after. Cluster: up to ~320 MB of logs per run under `$RUN/nm-logs` on local disk (never shared storage); ports 9000, 9870, 8088, 8042 etc. must be free — check first. Afterwards: `stop-yarn.sh; stop-dfs.sh`, kill the sampler, `jps` must show no NameNode/DataNode/ResourceManager/NodeManager; `ps -ef | grep logger.sh` empty; `rm -rf $RUN` when results are copied out.

## C. Sources read

hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/ContainersMonitorImpl.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/webapp/ContainerLogsUtils.java
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FileUtil.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/ContainerImpl.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/api/records/ContainerExitStatus.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor/TestContainersMonitor.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-site/src/site/markdown/NodeManager.md
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/logaggregation/LimitSizeContainerLogAggregationPolicy.java (grep hit only)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-applications/hadoop-yarn-applications-distributedshell/src/main/java/org/apache/hadoop/yarn/applications/distributedshell/ApplicationMaster.java (grep hit, line 1532)

## D. Stage-4 feedback

none yet
