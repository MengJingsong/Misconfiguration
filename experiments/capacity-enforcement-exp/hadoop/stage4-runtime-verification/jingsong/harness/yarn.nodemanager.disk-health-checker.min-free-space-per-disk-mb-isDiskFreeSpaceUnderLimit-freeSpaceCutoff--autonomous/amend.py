#!/usr/bin/env python3
"""Writes the stage-4 amendments A1-A8 (2026-12-05, before any reading) into the order-61 case file. Usage: amend.py <case file>"""
import sys
p = sys.argv[1]; s = open(p).read()
STEM = 'yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff'
A = {}
A['**B2b. Knobs.**'] = r"""> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node.** Node `pc72`, run folder
> `R=/mydata/jingsong-s4/""" + STEM + r"""-run1`. Source copy with `copy-source.sh $R/src` (not `rsync` of
> `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which already holds every 3.4.2 module; the test
> runs with `mvn -B test -Dtest=TestFreeSpaceCutoffVerify` inside the nodemanager module of the copy. Test filesystem: **ext2, not
> ext4** (`truncate -s 2G $R/u.img; mkfs.ext2 -F -q -m 0 $R/u.img; sudo mount -o loop $R/u.img $R/umnt; sudo chown …`): ext4 keeps
> reserved clusters even with `-m 0` (case-notes, environment lesson 11). Test dir `$R/umnt/t`, passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx1g -Dverify.dir=$R/umnt/t"` (surefire ignores `-DargLine`, lesson 1). **No `yarn-site.xml`
> on the test classpath:** the module has none in `src/test/resources`, so `new YarnConfiguration()` (DirectoryCollection.java:232)
> gives both enable flags their defaults (`true`, YarnConfiguration.java:2139, :2171); with percentage cutoffs 100F/100F only the
> `>= 100 %` sub-check (:571) stays, which a disk with free space never meets. The test logs both flags (by reflection) and both
> cutoffs for every `DirectoryCollection` it builds. Harness: `harness/TestFreeSpaceCutoffVerify.java`, `unit-run.sh`, `unit-eval.py`.

"""
A['**B2f. Predictions.**'] = r"""> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made exact.** One test method, one JVM, on the ext2 volume of A1.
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

"""
A['**B2h. Controls.**'] = r"""> **A3 (stage 4, 2026-12-05, before any reading) — B2f exact and B2g complete, in this order; the first row that applies is the verdict.**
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

"""
A['**B3b. Knobs.**'] = r"""> **A4 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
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

"""
A['**B3d. Observables and instruments.**'] = r"""> **A5 (stage 4, 2026-12-05, before any reading) — B3c workload sized to the volume.** On ext2 `-m 0` a 2 GiB image has about
> 2,000 MiB usable, more than the 1,900 MiB B3c writes, so the N = 0 control could not reach ENOSPC. The loop runs **2,200** steps
> (`harness/fill.sh`: `dd if=/dev/zero of=fill bs=1M count=1 oflag=append conv=notrunc` then `sleep 0.05`, exit 3 on a `dd` failure,
> a progress line every 100 MiB, `sleep 120` at the end), passed with **`-shell_script`** instead of `-shell_command` (no quoting through
> the AM). The 0.05 s sleep bounds the write rate below 20 MiB/s.

"""
A['**B3f. Predictions.**'] = r"""> **A6 (stage 4, 2026-12-05, before any reading) — B3d–B3e made exact.**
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

"""
A['**B3h. Controls.**'] = r"""> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | an arm missing or the node never RUNNING; a validity band of A7 missed | Invalid — fix and re-run the tier |
> | K1 | a control failed: N = 0 min avail ≥ 64 MiB or a free-space line at N = 0; positive control without its line or outside its band | Not confirmed — undetermined |
> | K2 | N = 512 or N = 1024 min avail < 64 MiB (the disk filled as with N = 0) | **Refuted — does not cap** |
> | K4 | every A7 band of N = 512, N = 1024 and the relation holds | **Confirmed — caps** |
> | K5 | not K4, but at both N the line appears, min avail ≥ 64 MiB, no `dd failed`, and min avail(1024) − min avail(512) ≥ 256 MiB | Confirmed — caps (soft: overshoot, lag or recovery outside A7; to section D) |
> | K6 | anything else | Not confirmed — undetermined |

"""
for anchor, text in A.items():
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)
open(p, 'w').write(s)
print('inserted', len(A))
