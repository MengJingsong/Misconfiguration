# yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb — verification solution  <!-- file: cases/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | helper unit: helper method `isDiskFreeSpaceUnderLimit`, comparison [`DirectoryCollection.java:577`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/DirectoryCollection.java#L577) (`return freeSpace < freeSpaceCutoff;`), called from `testDirs` at [`DirectoryCollection.java:549`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/DirectoryCollection.java#L548-L549) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-05 |
| Estimate | `positive` — the key sets a free-space floor on every NodeManager local-dir / log-dir disk: once usable space falls below it the dir leaves the good list, so the NM stops placing new localization, container work and log data there, and if too few dirs stay good the node goes UNHEALTHY and the RM kills its containers; so NM-driven disk usage is capped at (usable space − N MB), coarsely (periodic check, default every 2 min, so overshoot by whatever is written between checks). |
| Ground | — |

Name parts: constraint `yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb`; function `isDiskFreeSpaceUnderLimit` (the helper that encloses the comparison; the enclosing if is in `testDirs`, :548-549); operand `freeSpaceCutoff` (the limit-side operand at :577; at the call site :549 it is `diskFreeSpaceCutoff`).

## A. Constraint trace

**A1. The constraint.** `yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb`, a configuration key, declared as `YarnConfiguration.NM_MIN_PER_DISK_FREE_SPACE_MB` at [`YarnConfiguration.java:2159`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L2159-L2160) (prefix `yarn.nodemanager.disk-health-checker.`, :2086-2087). Default `DEFAULT_NM_MIN_PER_DISK_FREE_SPACE_MB = 0` (YarnConfiguration.java:2187); `yarn-default.xml:2011-2019` also gives `0` — they agree ("the entire disk can be used"). Unit: MB (MiB; the operand is `getUsableSpace()/(1024*1024)`, DirectoryCollection.java:576). Set in `yarn-site.xml` of the NodeManager; read once in `LocalDirsHandlerService.MonitoringTimerTask` (LocalDirsHandlerService.java:144-146) during `serviceInit` (:224-230), so a change needs an NM restart; no refresh command.
Related sources (secondary):
- `yarn.nodemanager.disk-health-checker.min-free-space-per-disk-watermark-high-mb` (`NM_WM_HIGH_PER_DISK_FREE_SPACE_MB`, YarnConfiguration.java:2181; yarn-default.xml:2029-2030, default 0, falls back to the low value, LocalDirsHandlerService.java:147-158) — the cutoff used for a dir that is already bad (hysteresis, DirectoryCollection.java:535-536).
- `yarn.nodemanager.disk-health-checker.disk-free-space-threshold.enabled` (YarnConfiguration.java:2166-2171, default true) — gates the check (:548). Note it is read from a fresh `new YarnConfiguration()` in the DirectoryCollection constructor (:232, :250-253), i.e. from `yarn-site.xml` on the classpath, not from the Configuration object passed to the NM service.
- `yarn.nodemanager.disk-health-checker.min-healthy-disks` (default 0.25, YarnConfiguration.java:2106-2112) decides when bad dirs make the node unhealthy.
- `yarn.nodemanager.disk-health-checker.interval-ms` (default 120000, :2096-2100) — check period.
Clamped in `setDiskUtilizationSpaceCutoff` (DirectoryCollection.java:660-665): low = max(0, low), high = max(low, high). Reader: NodeManager.

**A2. What it caps.** Disk: the filesystem(s) holding `yarn.nodemanager.local-dirs` (localized resources, container work dirs, NM private files) and `yarn.nodemanager.log-dirs` (container logs). The compared quantity is `dir.getUsableSpace()/(1024*1024)` (free MiB available to the JVM user on the filesystem of the dir, :576) — the whole filesystem's free space, not usage by YARN only. It is a free-space floor, i.e. a cap on used space of `usable_total − N`.

**A3. Mechanism.**
1. NM `LocalDirsHandlerService.serviceInit` builds two `DirectoryCollection`s (local, log) with low/high free-space cutoffs (LocalDirsHandlerService.java:160-175 → DirectoryCollection.java:230-268), runs `checkDirs()` immediately (:254) and then on a `Timer` every `interval-ms` (`MonitoringTimerTask.run`, :200-207).
2. `DirectoryCollection.checkDirs()` (DirectoryCollection.java:431) calls `testDirs` (:451; method at :524ff). Per dir: disk validator, then cutoff choice — a currently good dir uses `diskFreeSpaceCutoffLow` (the key), a bad dir uses `diskFreeSpaceCutoffHigh` (:535-536). The utilization-percentage check runs first (:538-547, default 90 %, enabled) and `continue`s if it fires, so with defaults it can pre-empt this check.
3. `else if (diskFreeSpaceThresholdEnabled && isDiskFreeSpaceUnderLimit(testDir, diskFreeSpaceCutoff))` ([:548-549](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/DirectoryCollection.java#L548-L549)) → helper computes `freeSpace = getUsableSpace()/MiB` and returns [`freeSpace < freeSpaceCutoff`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/DirectoryCollection.java#L577) (strict; with N=0 it can never fire).
4. True → dir recorded as `DISK_FULL` "free space below limit of N MB" (:550-554); `checkDirs` moves it to `fullDirs`, out of `localDirs` (good list), listeners notified (:451-519). False → dir is (re)added to the good list.
5. `LocalDirsHandlerService.checkDirs` → `updateDirsAfterTest` rewrites `NM_GOOD_LOCAL_DIRS` / `NM_GOOD_LOG_DIRS` (:503-517), which the `LocalDirAllocator`s use (:178-193, `getLocalPathForWrite` :633-655) — new NM-placed files avoid the full dir.
6. `areDisksHealthy()` (:445-466): good/total < `min-healthy-disks` (0.25) for local or log dirs → NM unhealthy → new container launch fails with `DISKS_FAILED` (ContainerLaunch.java:308-311), localizer refuses ("All disks failed", ResourceLocalizationService.java:1264), a container whose work dir is not good cannot launch (ContainerLaunch.java:1831-1836); the RM marks the node UNHEALTHY (RMNodeImpl.java:1396-1406) and the scheduler removes it, killing its containers as LOST (CapacityScheduler.java:2263-2296), after which their dirs are deleted.
Bypasses / overshoot: the check is periodic, not per write — anything written between checks overshoots; already-running containers keep writing into their existing work/log dirs on a full disk as long as the node stays healthy (e.g. one full dir of four: 3/4 ≥ 0.25, no kill); non-YARN writers on the same filesystem also lower free space. Recovery needs free ≥ watermark-high (hysteresis).

**A4. Other consumers.** Any other process on the same filesystem (HDFS DataNode volumes, OS, other users) — counted in `getUsableSpace` but not controlled. The localizer cache cap `yarn.nodemanager.localizer.cache.target-size-mb` (separate). Log aggregation/deletion (`yarn.nodemanager.log.retain-seconds`, DeletionService) frees space independently. The 90 % utilization check (`max-disk-utilization-per-disk-percentage`) on the same dirs.

**A5. Evidence beyond the source.** `NodeManager.md:39-43` (hadoop-yarn-site, "Disk Checker" table: "minimum amount of free space that must be available on the disk for the disk checker service to mark the disk as healthy … default 0"); `yarn-default.xml:2011-2031`; existing tests `TestDirectoryCollection#testDiskSpaceUtilizationLimit` (:121-175) and `#testDiskLimitsCutoffSetters` (:277ff) exercise the cutoff against the real `getUsableSpace`. No JIRA relied on.

## B. Verification solution

**B1. Claim under test.** With `min-free-space-per-disk-mb = N` (> 0) and the utilization-percentage check disabled, a NodeManager local/log dir is marked full exactly when its filesystem's usable space drops below N MiB, and YARN-driven writes onto that filesystem stop (the dir leaves the good list; with one dir the node turns UNHEALTHY and its containers are killed), so the filesystem's used space peaks at ≈ (usable_at_start − N) plus at most what is written in one check interval. With N = 0 the check never fires and the disk fills.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk (`rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`), never build in the shared copy. `cd /mydata/<run>/src && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager -am install -DskipTests`. New test `src/test/java/org/apache/hadoop/yarn/server/nodemanager/TestFreeSpaceCutoffVerify.java` in that module (same package: `getGoodDirs/getFullDirs/getDirectoryErrorInfo` are package-private, DirectoryCollection.java:289, 314, 359). Test dir: a directory on a local filesystem of known size. Preferred: a loopback ext4 image `truncate -s 2G /mydata/<run>/u.img; mkfs.ext4 -F -m 0 /mydata/<run>/u.img; sudo mount -o loop /mydata/<run>/u.img /mydata/<run>/umnt; sudo chown $USER /mydata/<run>/umnt` (no other writers → stable free space). Fallback without sudo: a dir under `/mydata/<run>/` (cutoffs set relative to measured free space; see B2h). Default JVM options.

**B2b. Knobs.** Low cutoff L and high cutoff H passed to `new DirectoryCollection(dirs, 100F, 100F, L, H)` (the same constructor the NM uses) and via `LocalDirsHandlerService` + `yarn-site` key in a second sub-test. Values relative to measured F0 = `getUsableSpace()/MiB` at start: L ∈ {0, F0 − 256, F0 + 1}, H = L (and H = L + 128 for the hysteresis step). Free-space check enabled (default); to isolate it, put a `yarn-site.xml` in the test's `target/test-classes` (classpath; read by `new YarnConfiguration()`, :232) with `…disk-utilization-threshold.enabled=false`, or keep percentage at 100F (only the `>= 100 %` sub-check stays).

**B2c. Workload.** Write a file of S = 512 MiB into the dir (`FileOutputStream` 1 MiB blocks, `getFD().sync()`), so free drops from F0 to ≈ F0 − 512 < F0 − 256 = L; then delete it. For H = L + 128: after delete, free returns to ≈ F0 ≥ H → good again; also test a partial delete leaving free in [L, H) → stays full.

**B2d. Observables and instruments.** Before each `checkDirs()`: the operand `testDir.getUsableSpace()/(1024*1024)` (the helper's exact computation, logged); after: `getGoodDirs().size()`, `getFullDirs().size()`, `getDirectoryErrorInfo(dir).cause/message` ("free space below limit of L MB"). Sub-test 2: `LocalDirsHandlerService` init with `NM_LOCAL_DIRS`, `NM_LOG_DIRS` = the dir, `NM_MIN_PER_DISK_FREE_SPACE_MB` = L; call `checkDirs()`; observe `getLocalDirs()`, `areDisksHealthy()`, `getLocalPathForWrite("x")` (expect IOException when no good dir). Not observable: per-process writers.

**B2e. Procedure.** 1) Mount/choose dir, record F0. 2) L = 0: write S, `checkDirs` → good. 3) L = F0 − 256: before write `checkDirs` → good; write S, `checkDirs` → full; delete, `checkDirs` → good. 4) L = F0 + 1 (no write) → full immediately. 5) Hysteresis: L = F0 − 256, H = F0 − 128; write S → full; truncate file to 200 MiB (free ≈ F0 − 200, in [L,H)) → still full; delete → good. 6) Sub-test 2 with LocalDirsHandlerService at L = F0 − 256 before/after the write. Run: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager test -Dtest=TestFreeSpaceCutoffVerify`. Delete the file and unmount at the end.

**B2f. Predictions.** Dir full ⇔ logged operand < cutoff in effect (L for a good dir, H for a bad dir), every step. Step 2: good (operand ≈ F0 − 512 ≥ 0). Step 3: good / full / good. Step 4: full. Step 5: full / full / good. Sub-test 2: after the write `getLocalDirs()` empty, `areDisksHealthy()` false, `getLocalPathForWrite` throws.

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| full ⇔ operand < cutoff at every step | mechanism works as traced (claim supported at unit level) |
| dir stays good with operand < L (free-space check enabled, percentage check off) | claim wrong: the cutoff does not gate the dir |
| dir full while operand ≥ L and percentage check disabled | another check (validator, `>=100 %`) fired; reading invalid, inspect `message` |
| step 5 middle reading good | hysteresis not as traced (H not applied to bad dirs) |
| step 4 not full | cutoff not applied (e.g. clamping or enabled flag off via classpath yarn-site) |

**B2h. Controls.** L = 0 control (never fires). Operand logged next to each verdict so drift by other writers on a shared disk is visible (loopback fs removes it; on a shared disk keep margins ≥ 256 MiB and repeat any step whose F changed > 64 MiB between measure and check). Error message must name the free-space cause, not the utilization one.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed YARN (RM + 1 NM), `fs.defaultFS=file:///` (no HDFS needed; if distributed-shell staging fails on the local FS, run HDFS with NN/DN dirs under `/mydata/<run>/hdfs`, not on the small fs). Build from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. Small NM disk: `truncate -s 2G /mydata/<run>/nm.img; mkfs.ext4 -F -m 0 …; sudo mount -o loop … /mydata/<run>/nmdisk; sudo chown $USER …` (`-m 0` so `getUsableSpace` ≈ `df` Avail). `yarn-site.xml`: `yarn.nodemanager.local-dirs=/mydata/<run>/nmdisk/local`, `yarn.nodemanager.log-dirs=/mydata/<run>/nmdisk/logs`, `yarn.nodemanager.disk-health-checker.interval-ms=5000`, `…disk-utilization-threshold.enabled=false` (isolate this check), `…min-free-space-per-disk-mb=N`, `yarn.nodemanager.resource.memory-mb=4096`, `yarn.scheduler.minimum-allocation-mb=256`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.delete.debug-delay-sec=0`, `yarn.log-aggregation-enable=false`. `HADOOP_LOG_DIR=/mydata/<run>/daemon-logs`, `hadoop.tmp.dir=/mydata/<run>/tmp` (both off the small fs). `HADOOP_HEAPSIZE_MAX=1g`.

**B3b. Knobs.** N ∈ {0, 512, 1024} MiB (with fs usable ≈ 1.9–2.0 GiB: 0 = control, no floor; 512 and 1024 put the floor at two distinct, well-separated levels). Positive control run: N = 0 with `…disk-utilization-threshold.enabled=true`, `max-disk-utilization-per-disk-percentage=50`. Each change in `yarn-site.xml` → restart NM (`yarn --daemon stop nodemanager; yarn --daemon start nodemanager`); wipe `nmdisk/local` and `nmdisk/logs` between runs.

**B3c. Workload.** One distributed-shell container writing into its work dir (on local-dirs) at ≈ 20 MiB/s up to 1900 MiB:
`yarn jar $H/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -jar $H/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -num_containers 1 -container_memory 256 -master_memory 512 -timeout 600000 -shell_command 'for i in $(seq 1 1900); do dd if=/dev/zero of=fill bs=1M count=1 oflag=append conv=notrunc status=none || exit 3; sleep 0.05; done; sleep 120'`.
1900 MiB > usable − 512 and > usable − 1024, so both floors are reached in ≈ 50–75 s; per 5 s check at most ≈ 100 MiB is written. Duration ≤ 3 min per run.

**B3d. Observables and instruments.** `df -B1M --output=avail,used /mydata/<run>/nmdisk` every 1 s (`while sleep 1; do date +%s; df …; done > df-N.log`) — the actual resource and the operand. NM log lines `free space below limit of N MB` / `Disk(s) failed` / `Most of the disks failed` (`$HADOOP_LOG_DIR/*nodemanager*.log`). Node state: `yarn node -list -all` (or RM REST `/ws/v1/cluster/nodes`) every 2 s. Container/app outcome: `yarn application -status`, AM log (container exit status, e.g. -100 ABORTED / lost node). Not directly observable: exact instant of the check (only via log timestamps).

**B3e. Procedure.** 1) Mount nmdisk, record usable U0 (`df -B1M`). 2) For N in 0, 512, 1024: write yarn-site, `yarn --daemon start resourcemanager; yarn --daemon start nodemanager`, wait until `yarn node -list` shows RUNNING; start samplers; run the workload; wait for the app to finish or 3 min; stop samplers; record min avail, node states, NM log lines, app final status; stop daemons; `rm -rf nmdisk/local/* nmdisk/logs/*`. 3) Positive-control run (utilization 50 %). 4) Cleanup (B4).

**B3f. Predictions.** Let U0 ≈ usable at start (≈ 1.9–2.0 GiB).
- N = 0: no "free space below limit" line; `dd` fails with ENOSPC (exit 3); min avail ≈ 0; node stays RUNNING (percentage check disabled; the `>=100 %` branch is also gated by the disabled flag).
- N = 512: log line "free space below limit of 512MB" within ≤ 5 s of avail crossing 512; node → UNHEALTHY, container killed; min avail in [512 − ~100, 512) MiB (never ≈ 0); afterwards avail recovers (dirs deleted) and node → RUNNING.
- N = 1024: same with min avail in [1024 − ~100, 1024) MiB.
- Relation: (U0 − min avail) for N=512 exceeds that for N=1024 by ≈ 512 MiB (±100).
- Positive control: dir marked full at ≈ 50 % used ("used space above threshold of 50.0%"), min avail ≈ U0/2.

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| min avail tracks N (≈ N − ≤100 MiB) and node UNHEALTHY / container killed at the crossing | claim confirmed: the key caps YARN disk usage (coarse, interval-bounded) |
| N = 512/1024 runs reach avail ≈ 0 like N = 0 | claim wrong: the floor does not stop writes |
| log line appears but container keeps writing and node stays RUNNING | dir marked full but no enforcement on running writers (check `min-healthy-disks` / dir counts); partial support only |
| overshoot below N ≫ 100 MiB at 5 s interval | enforcement slower than traced (heartbeat/kill latency); record lag |
| positive control does not stop near 50 % | workload/setup invalid (writes not on the NM dirs, or checker not running); runs inconclusive |
| floor never reached (app ended early) | not confirmed; raise write size |

**B3h. Controls.** N = 0 run (no floor) and 50 % utilization run (known binding cap) with identical workload; dedicated loopback fs so only the workload changes free space; daemon logs and `hadoop.tmp.dir` off the small fs; utilization check disabled in the N runs so the message must be the free-space one.

**B4. Risks and cleanup.** Only the 2 GiB image fills, never `/mydata` itself or shared storage; build in `/mydata/<run>/src`, not the shared tree. Ports: default RM 8030-8033/8088, NM 8040/8042 — check free first (`ss -ltn`), or offset them. Stop: `yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager` (and `stop-dfs.sh` if HDFS was used), `jps` must show none; kill sampler loops; `sudo umount /mydata/<run>/nmdisk /mydata/<run>/umnt`; `rm -f` the images and `/mydata/<run>/` run data when done.

## C. Sources read

hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/DirectoryCollection.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/LocalDirsHandlerService.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerLaunch.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerRelaunch.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/localizer/ResourceLocalizationService.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmnode/RMNodeImpl.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/scheduler/capacity/CapacityScheduler.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/test/java/org/apache/hadoop/yarn/server/nodemanager/TestDirectoryCollection.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-site/src/site/markdown/NodeManager.md

## D. Stage-4 feedback

none yet
