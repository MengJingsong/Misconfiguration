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

> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node.** Node `pc72`, run folder
> `R=/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1`. Source copy with `copy-source.sh $R/src` (not `rsync` of
> `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which already holds every 3.4.2 module; the test
> runs with `mvn -B test -Dtest=TestFreeSpaceCutoffVerify` inside the nodemanager module of the copy. Test filesystem: **ext2, not
> ext4** (`truncate -s 2G $R/u.img; mkfs.ext2 -F -q -m 0 $R/u.img; sudo mount -o loop $R/u.img $R/umnt; sudo chown …`): ext4 keeps
> reserved clusters even with `-m 0` (case-notes, environment lesson 11). Test dir `$R/umnt/t`, passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx1g -Dverify.dir=$R/umnt/t"` (surefire ignores `-DargLine`, lesson 1). **No `yarn-site.xml`
> on the test classpath:** the module has none in `src/test/resources`, so `new YarnConfiguration()` (DirectoryCollection.java:232)
> gives both enable flags their defaults (`true`, YarnConfiguration.java:2139, :2171); with percentage cutoffs 100F/100F only the
> `>= 100 %` sub-check (:571) stays, which a disk with free space never meets. The test logs both flags (by reflection) and both
> cutoffs for every `DirectoryCollection` it builds. Harness: `harness/TestFreeSpaceCutoffVerify.java`, `unit-run.sh`, `unit-eval.py`.

**B2b. Knobs.** Low cutoff L and high cutoff H passed to `new DirectoryCollection(dirs, 100F, 100F, L, H)` (the same constructor the NM uses) and via `LocalDirsHandlerService` + `yarn-site` key in a second sub-test. Values relative to measured F0 = `getUsableSpace()/MiB` at start: L ∈ {0, F0 − 256, F0 + 1}, H = L (and H = L + 128 for the hysteresis step). Free-space check enabled (default); to isolate it, put a `yarn-site.xml` in the test's `target/test-classes` (classpath; read by `new YarnConfiguration()`, :232) with `…disk-utilization-threshold.enabled=false`, or keep percentage at 100F (only the `>= 100 %` sub-check stays).

**B2c. Workload.** Write a file of S = 512 MiB into the dir (`FileOutputStream` 1 MiB blocks, `getFD().sync()`), so free drops from F0 to ≈ F0 − 512 < F0 − 256 = L; then delete it. For H = L + 128: after delete, free returns to ≈ F0 ≥ H → good again; also test a partial delete leaving free in [L, H) → stays full.

**B2d. Observables and instruments.** Before each `checkDirs()`: the operand `testDir.getUsableSpace()/(1024*1024)` (the helper's exact computation, logged); after: `getGoodDirs().size()`, `getFullDirs().size()`, `getDirectoryErrorInfo(dir).cause/message` ("free space below limit of L MB"). Sub-test 2: `LocalDirsHandlerService` init with `NM_LOCAL_DIRS`, `NM_LOG_DIRS` = the dir, `NM_MIN_PER_DISK_FREE_SPACE_MB` = L; call `checkDirs()`; observe `getLocalDirs()`, `areDisksHealthy()`, `getLocalPathForWrite("x")` (expect IOException when no good dir). Not observable: per-process writers.

**B2e. Procedure.** 1) Mount/choose dir, record F0. 2) L = 0: write S, `checkDirs` → good. 3) L = F0 − 256: before write `checkDirs` → good; write S, `checkDirs` → full; delete, `checkDirs` → good. 4) L = F0 + 1 (no write) → full immediately. 5) Hysteresis: L = F0 − 256, H = F0 − 128; write S → full; truncate file to 200 MiB (free ≈ F0 − 200, in [L,H)) → still full; delete → good. 6) Sub-test 2 with LocalDirsHandlerService at L = F0 − 256 before/after the write. Run: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager test -Dtest=TestFreeSpaceCutoffVerify`. Delete the file and unmount at the end.

> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made exact.** One test method, one JVM, on the ext2 volume of A1.
> - **Cutoffs relative to Fs**, the operand measured right before each step's `DirectoryCollection` is built (not one F0 for the
>   whole test), so a step is not shifted by what an earlier step left behind. Steps: **2** L = H = 0 (pre / after writing 512 MiB /
>   after delete); **3** L = H = Fs − 256 (pre / written / deleted); **4a** L = H = Fs + 1 (no write); **4b** L = H = Fs (no write;
>   added: the strict comparison at :577 keeps the dir good at operand = cutoff); **5** L = Fs − 256, H = Fs − 128 (pre / written /
>   truncated to 200 MiB / deleted); **6** `LocalDirsHandlerService` (`init` only, which runs `checkDirs()` once, LocalDirsHandlerService.java:254;
>   no timer) with `NM_LOCAL_DIRS` = `<volume>/t/local`, `NM_LOG_DIRS` = `<volume>/t/logs`, `NM_MIN_PER_DISK_FREE_SPACE_MB` = Fs − 256,
>   `NM_MAX_PER_DISK_UTILIZATION_PERCENTAGE` = 100; readings after init, after writing 512 MiB + `checkDirs()`, after delete + `checkDirs()`.
>   The file `<volume>/t/fill.bin` is written in 1 MiB blocks with `getFD().sync()`; truncation by `RandomAccessFile.setLength`.
> - **One reading line per `checkDirs()`:** `FSV,<step>,low,high,wasGood,cutoffInEffect,operand,usableBytes,operandAfter,good,full,failed,cause,msg,opLtCutoff`,
>   where `cutoffInEffect` = L if the dir was in the good list before the check, else H (:535-536), `operand` =
>   `getUsableSpace()/(1024*1024)` right before `checkDirs()` (the helper's computation, :576) and `operandAfter` right after. Step 6
>   prints `FSV-SVC,<step>,L,operandNow,localDirs,logDirs,areDisksHealthy,getLocalPathForWrite,report`.
> - The test asserts nothing about the predictions; it fails only on an exception. `unit-eval.py` applies A3.

**B2f. Predictions.** Dir full ⇔ logged operand < cutoff in effect (L for a good dir, H for a bad dir), every step. Step 2: good (operand ≈ F0 − 512 ≥ 0). Step 3: good / full / good. Step 4: full. Step 5: full / full / good. Sub-test 2: after the write `getLocalDirs()` empty, `areDisksHealthy()` false, `getLocalPathForWrite` throws.

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| full ⇔ operand < cutoff at every step | mechanism works as traced (claim supported at unit level) |
| dir stays good with operand < L (free-space check enabled, percentage check off) | claim wrong: the cutoff does not gate the dir |
| dir full while operand ≥ L and percentage check disabled | another check (validator, `>=100 %`) fired; reading invalid, inspect `message` |
| step 5 middle reading good | hysteresis not as traced (H not applied to bad dirs) |
| step 4 not full | cutoff not applied (e.g. clamping or enabled flag off via classpath yarn-site) |

> **A3 (stage 4, 2026-12-05, before any reading) — B2f exact and B2g complete, in this order; the first row that applies is the verdict.**
> B2f per step (full = 1): 2a/2b/2c 0/0/0; 3a/3b/3c 0/1/0; 4a 1; 4b 0; 5a/5b/5c/5d 0/1/1/0; step 6: after init 1 local + 1 log dir,
> healthy, allocator returns a path; after the write 0 + 0 dirs, `areDisksHealthy()` false, `getLocalPathForWrite` throws
> `IOException`; after delete as after init. Every full reading has cause `DISK_FULL` and message `free space below limit of <cutoffInEffect>MB`.
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | test error or a step missing; a `DirectoryCollection` with the free-space flag not `true`; a full reading whose cause/message is not the free-space one, or `failed` ≠ `full` (another error); `operandAfter` − `operand` > 1 MiB | Invalid — fix and re-run the tier |
> | U1 | a reading with operand < cutoff in effect and the dir in the good list; or step 6 after the write with a good dir or a successful allocation | **Refuted — does not cap** |
> | U2 | every reading full ⇔ operand < cutoff in effect, every step as B2f, step 6 as B2f | **Confirmed — caps** |
> | U3 | as U2 except step 5c and/or 4b (hysteresis or boundary not as traced) | Confirmed — caps (the miss to section D) |
> | U4 | anything else | Not confirmed — undetermined |

**B2h. Controls.** L = 0 control (never fires). Operand logged next to each verdict so drift by other writers on a shared disk is visible (loopback fs removes it; on a shared disk keep margins ≥ 256 MiB and repeat any step whose F changed > 64 MiB between measure and check). Error message must name the free-space cause, not the utilization one.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed YARN (RM + 1 NM), `fs.defaultFS=file:///` (no HDFS needed; if distributed-shell staging fails on the local FS, run HDFS with NN/DN dirs under `/mydata/<run>/hdfs`, not on the small fs). Build from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. Small NM disk: `truncate -s 2G /mydata/<run>/nm.img; mkfs.ext4 -F -m 0 …; sudo mount -o loop … /mydata/<run>/nmdisk; sudo chown $USER …` (`-m 0` so `getUsableSpace` ≈ `df` Avail). `yarn-site.xml`: `yarn.nodemanager.local-dirs=/mydata/<run>/nmdisk/local`, `yarn.nodemanager.log-dirs=/mydata/<run>/nmdisk/logs`, `yarn.nodemanager.disk-health-checker.interval-ms=5000`, `…disk-utilization-threshold.enabled=false` (isolate this check), `…min-free-space-per-disk-mb=N`, `yarn.nodemanager.resource.memory-mb=4096`, `yarn.scheduler.minimum-allocation-mb=256`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.delete.debug-delay-sec=0`, `yarn.log-aggregation-enable=false`. `HADOOP_LOG_DIR=/mydata/<run>/daemon-logs`, `hadoop.tmp.dir=/mydata/<run>/tmp` (both off the small fs). `HADOOP_HEAPSIZE_MAX=1g`.

> **A4 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built on `pc72` 2026-11-24) at `$R/hadoop`; configuration in
> `$R/conf` (`cp -r` of its `etc/hadoop`), `HADOOP_LOG_DIR=$R/logs/daemons`, `HADOOP_PID_DIR=$R/pids`, `hadoop.tmp.dir=$R/tmp`,
> `HADOOP_HEAPSIZE_MAX=1g`, `HADOOP_CLIENT_OPTS=-Duser.home=$R/dshome` (distributed-shell staging on `file:///`). Daemons start and
> stop with `yarn --daemon start|stop resourcemanager|nodemanager` (no SSH to localhost). NM volume: **ext2** `-m 0` (not ext4,
> lesson 11), `truncate -s 2G $R/nm.img; mkfs.ext2 -F -q -m 0 …; sudo mount -o loop … $R/nmdisk`. Added to `yarn-site.xml`:
> `yarn.resourcemanager.hostname=localhost`, `yarn.nodemanager.resource.cpu-vcores=8`,
> `yarn.resourcemanager.am.max-attempts=1`, and `…max-disk-utilization-per-disk-percentage` written explicitly (90 in the N arms,
> where the utilization check is off; 50 in the positive control). The NM reads both enable flags from `new YarnConfiguration()`,
> i.e. from `$R/conf/yarn-site.xml` on its classpath (DirectoryCollection.java:232). Harness: `harness/cluster-run.sh`, `fill.sh`,
> `cluster-eval.py`, `driver.sh`.

**B3b. Knobs.** N ∈ {0, 512, 1024} MiB (with fs usable ≈ 1.9–2.0 GiB: 0 = control, no floor; 512 and 1024 put the floor at two distinct, well-separated levels). Positive control run: N = 0 with `…disk-utilization-threshold.enabled=true`, `max-disk-utilization-per-disk-percentage=50`. Each change in `yarn-site.xml` → restart NM (`yarn --daemon stop nodemanager; yarn --daemon start nodemanager`); wipe `nmdisk/local` and `nmdisk/logs` between runs.

**B3c. Workload.** One distributed-shell container writing into its work dir (on local-dirs) at ≈ 20 MiB/s up to 1900 MiB:
`yarn jar $H/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -jar $H/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar -num_containers 1 -container_memory 256 -master_memory 512 -timeout 600000 -shell_command 'for i in $(seq 1 1900); do dd if=/dev/zero of=fill bs=1M count=1 oflag=append conv=notrunc status=none || exit 3; sleep 0.05; done; sleep 120'`.
1900 MiB > usable − 512 and > usable − 1024, so both floors are reached in ≈ 50–75 s; per 5 s check at most ≈ 100 MiB is written. Duration ≤ 3 min per run.

> **A5 (stage 4, 2026-12-05, before any reading) — B3c workload sized to the volume.** On ext2 `-m 0` a 2 GiB image has about
> 2,000 MiB usable, more than the 1,900 MiB B3c writes, so the N = 0 control could not reach ENOSPC. The loop runs **2,200** steps
> (`harness/fill.sh`: `dd if=/dev/zero of=fill bs=1M count=1 oflag=append conv=notrunc` then `sleep 0.05`, exit 3 on a `dd` failure,
> a progress line every 100 MiB, `sleep 120` at the end), passed with **`-shell_script`** instead of `-shell_command` (no quoting through
> the AM). The 0.05 s sleep bounds the write rate below 20 MiB/s.

**B3d. Observables and instruments.** `df -B1M --output=avail,used /mydata/<run>/nmdisk` every 1 s (`while sleep 1; do date +%s; df …; done > df-N.log`) — the actual resource and the operand. NM log lines `free space below limit of N MB` / `Disk(s) failed` / `Most of the disks failed` (`$HADOOP_LOG_DIR/*nodemanager*.log`). Node state: `yarn node -list -all` (or RM REST `/ws/v1/cluster/nodes`) every 2 s. Container/app outcome: `yarn application -status`, AM log (container exit status, e.g. -100 ABORTED / lost node). Not directly observable: exact instant of the check (only via log timestamps).

**B3e. Procedure.** 1) Mount nmdisk, record usable U0 (`df -B1M`). 2) For N in 0, 512, 1024: write yarn-site, `yarn --daemon start resourcemanager; yarn --daemon start nodemanager`, wait until `yarn node -list` shows RUNNING; start samplers; run the workload; wait for the app to finish or 3 min; stop samplers; record min avail, node states, NM log lines, app final status; stop daemons; `rm -rf nmdisk/local/* nmdisk/logs/*`. 3) Positive-control run (utilization 50 %). 4) Cleanup (B4).

> **A6 (stage 4, 2026-12-05, before any reading) — B3d–B3e made exact.**
> - **Samplers:** `stat -f -c '%a,%S,%b,%f' $R/nmdisk` every 0.5 s with epoch ms (`df-<arm>.csv`; avail bytes = `%a`×`%S`, the
>   statfs value `getUsableSpace()` returns, in exact bytes instead of `df`'s rounded MiB); RM REST `/ws/v1/cluster/nodes` every 1 s
>   (`node-<arm>.csv`: state and health report). Min avail = min over the arm of ⌊bytes/MiB⌋.
> - **Arm window:** start RM + NM, wait for the node RUNNING (≤ 120 s), start samplers, record U0 (avail at submission), submit the
>   distributed shell, then end the arm when the client exits, or 15 s after the node returns RUNNING following an UNHEALTHY state,
>   or after 300 s; then kill any running application (a container lost with the node exits ABORTED, which does not count as an AM
>   attempt failure, RMAppAttemptImpl.java:1587-1600, so a new attempt may wait for the node), wait 10 s, stop samplers, copy the
>   container logs, stop the daemons, wipe `nmdisk/local` and `nmdisk/logs`. Arms in order N0, N512, N1024, PC.
> - **Daemon log clock:** NM/RM log lines are UTC (case-notes lesson 9); `cluster-eval.py` aligns them to the epoch samplers.

> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands.** Overshoot allowance **A = 200 MiB**, fixed from the traced chain:
> ≤ 5 s until the next check (interval 5000 ms), ≤ 1 s until the NM heartbeat carries `isHealthy()` (NodeStatusUpdaterImpl.java:514-515;
> heartbeat 1000 ms), RM marks the node UNHEALTHY and removes it, killing its containers (RMNodeImpl.java:1396-1406,
> CapacityScheduler.java:2263-2280), ≤ 1 s until the cleanup reaches the NM in the next heartbeat, then SIGTERM; ≤ 8 s in all at
> < 20 MiB/s (A5) = 160 MiB, plus 40 MiB for sampling and AM/NM files.
> - **N = 0:** no `free space below limit` line; min avail < 64 MiB; the shell container logs `dd failed` (ENOSPC). Node state is
>   **not** a criterion: the default disk validator writes a 1-byte file on every check (DiskChecker.java:255-290), which fails on a
>   full disk and marks the dir bad with cause OTHER — not this check.
> - **N = 512 and N = 1024:** a `free space below limit of <N>MB` line at most 6 s after the first sample below N; node UNHEALTHY;
>   min avail ∈ [N − 200, N) MiB; no `dd failed` line; afterwards avail ≥ N and the node RUNNING again.
> - **Relation:** D(N) = U0 − min avail; D(512) − D(1024) ∈ [312, 712] MiB.
> - **Positive control (N = 0, utilization 50 %):** a `used space above threshold of 50.0%` line; min avail ∈ [T/2 − 200, T/2) MiB,
>   T = the volume's total (`%b`×`%S`).
> - **Validity:** U0 ∈ [1,800, 2,100] MiB in every arm; every arm's avail falls by ≥ 300 MiB; no utilization line in the N arms.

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

> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | an arm missing or the node never RUNNING; a validity band of A7 missed | Invalid — fix and re-run the tier |
> | K1 | a control failed: N = 0 min avail ≥ 64 MiB or a free-space line at N = 0; positive control without its line or outside its band | Not confirmed — undetermined |
> | K2 | N = 512 or N = 1024 min avail < 64 MiB (the disk filled as with N = 0) | **Refuted — does not cap** |
> | K4 | every A7 band of N = 512, N = 1024 and the relation holds | **Confirmed — caps** |
> | K5 | not K4, but at both N the line appears, min avail ≥ 64 MiB, no `dd failed`, and min avail(1024) − min avail(512) ≥ 256 MiB | Confirmed — caps (soft: overshoot, lag or recovery outside A7; to section D) |
> | K6 | anything else | Not confirmed — undetermined |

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

**2026-12-05 — stage 4, run 1 on `pc72` (Jingsong), results `~/writeup-hadoop/out/o61/results.md`.** Unit **Confirmed — caps** (U2);
cluster **Confirmed — caps** (K4); outcome class **true positive**. Not committed by the worker (case file and results outside the
repository; repository HEAD at the run `54bfe83b6`).

- **Amendments before run 1:** A1–A8 (node paths, `copy-source.sh`, no `-am install`, ext2 instead of ext4 loop volumes, cutoffs
  relative to the operand measured per step with a strict-boundary step, `--daemon` starts, `am.max-attempts=1`, statfs and REST
  samplers, the arm end condition, overshoot allowance A = 200 MiB from the traced chain, complete conclusions tables). No runbook
  defect after the freeze.
- **B3c workload too small (A5):** a 2 GiB ext2 `-m 0` volume has 2,012 MiB usable, more than the 1,900 MiB written, so the N = 0
  control could not reach ENOSPC; raised to 2,200 MiB, passed with `-shell_script`.
- **Readings:** unit — the dir is full exactly when `getUsableSpace()/MiB` < the cutoff in effect, strict (operand 2012 vs cutoff 2012
  stays good, 2013 goes full), the bad dir is judged against the high watermark (1812 MiB free stays full under H = 1884), and
  `LocalDirsHandlerService` then reports 0 good dirs, `areDisksHealthy()` false and `getLocalPathForWrite` throws. Cluster — minimum free
  space 0 / 485 / 941 MiB at N = 0 / 512 / 1024 (D(512) − D(1024) = 456 MiB); `free space below limit of NMB` 0.5 s and 4.4 s after the
  crossing, node UNHEALTHY, every container on the node killed (`Container released on a *lost* node`), node RUNNING again ≈ 5 s later;
  overshoot 27 / 83 MiB at a 5 s interval and 18 MiB/s. Positive control (utilization 50 %): minimum 946 MiB against a 1,006 MiB
  threshold.
- **B3f N = 0:** "node stays RUNNING" is not a property of this check — the default disk validator writes a 1-byte file on every check
  (DiskChecker.java:255-290), which can fail on a full disk and mark the dir bad for another cause (A7); in the run the node stayed
  RUNNING. The `dd failed` message could not be written either (container stderr is on the full volume); exit status 3 showed ENOSPC.
- **Estimate wording:** the cap is enforced by killing every container on the node (the AM included) once too few dirs stay good, not by
  refusing writes; with one dir the application fails. With several dirs a full dir only leaves the good list, and a container already
  writing into it is not stopped while the node stays healthy (A3 bypass) — not exercised here; a multi-dir arm would test it.
- **Finding (doc candidate):** the NM health report for this failure says `usable space is below configured utilization percentage/no more
  usable space` (LocalDirsHandlerService.java:64) even with the utilization check disabled.
