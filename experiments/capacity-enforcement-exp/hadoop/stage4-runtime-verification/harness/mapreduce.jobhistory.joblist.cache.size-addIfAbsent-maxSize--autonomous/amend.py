#!/usr/bin/env python3
# Inserts the dated stage-4 amendments A1-A8 (2026-12-03, before any reading) into the order-56 case file.
import sys
p = sys.argv[1]
t = open(p).read()
assert 'A1 (stage 4, 2026-12-03)' not in t, 'already amended'
R = '/mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1'
A = {}
A['**B2b. Knobs.**'] = f"""> **A1 (stage 4, 2026-12-03, before any reading) — B2a on the stage-4 node.** Source copy with
> `copy-source.sh {R}/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which
> already holds every 3.4.2 module; the test runs with `mvn -B test` inside the hs module of the copy. The surefire argLine is
> passed as `-Dmaven-surefire-plugin.argLine="-Xmx3g -XX:+UseSerialGC"` and checked from inside the test (max heap ≥ 2.5 GB, GC
> beans `Copy` + `MarkSweepCompact`).

"""
A['**B2f. Predictions.**'] = """> **A2 (stage 4, 2026-12-03, before any reading) — B2b–B2e made decidable.**
> - **One JVM per arm.** Each method runs in its own surefire JVM (`mvn -B test -Dtest=TestJobListCacheHeap#<method>`, one
>   invocation per arm, order: Baseline, Cap1000, Cap10000, Cap100000, Uncapped, IntermediateBypass), because before/after
>   readings in one shared JVM carry earlier arms' objects. `testCap*`/`testUncapped`/`testBaseline` keep their B2e names.
> - **Inside each JVM:** warm-up (2,000 `IN_DONE` entries into a throw-away `JobListCache(100, maxAge)`, then dropped, so the
>   classes and the eviction path are loaded); reading **before**; inserts; reading **after** while the test still holds the
>   cache (not the entries). A reading = `jcmd <own pid> GC.class_histogram` (forces a full GC) → instance counts of
>   `HistoryFileManager$HistoryFileInfo`, `org.apache.hadoop.fs.Path`, `java.net.URI`, `JobIndexInfo`, `JobIdPBImpl`,
>   `ConcurrentSkipListMap$Node` and the histogram `Total` bytes; then `System.gc()` ×3 and `MemoryMXBean` used heap.
> - **Heap delta D** (the B2d (3) observable for the verdict) = histogram `Total` bytes after − before in the same JVM (live
>   bytes after a full GC); the `MemoryMXBean` delta is printed as a secondary reading. b = D / `size()`.
> - **Entries** as B2c, except that the cached `JobIndexInfo` is `FileNameIndexUtils.getIndexInfo(<done file name>)`, as the
>   server builds it (`HistoryFileManager.java:859`), so its strings are per entry, not shared literals. Intermediate entries use
>   `.../history/done_intermediate/user01/<name>`.
> - **Bypass arm N = 20,000** (not 50,000), fixed by arithmetic before running: every insert above the cap walks all keys with
>   a `get` each, about 40,000 × 30,000 = 1.2·10⁹ skip-list lookups at 50,000 against 1.5·10⁸ at 20,000.
> - The test also prints the lowest and highest job sequence number left in the cache (oldest-first eviction) and
>   `PRINT JLC,<arm>,maxSize,N,size,valuesSize,hfi0,hfi1,path0,path1,uri0,uri1,jii0,jii1,jid0,jid1,node0,node1,total0,total1,D,used0,used1,Du,b,minSeq,maxSeq,insertMs,maxMemory,gc`.
> - Wall-clock cap per arm 20 min (`timeout`); the IN_INTERMEDIATE warnings are counted in the surefire output after the
>   arm's `JLC-BEGIN` marker.

"""
A['**B2g. Readings.**'] = """> **A3 (stage 4, 2026-12-03, before any reading) — B2f as bands.** `≈` replaced by:
> - Capped arms (1000, 10000, 100000; one thread, so the B2 race cannot occur): `size()` = `values().size()` = maxSize exactly;
>   live `HistoryFileInfo` after − before ∈ [maxSize, maxSize + 10]; `Path` after − before ∈ [3·maxSize, 3·maxSize + 30];
>   lowest sequence left = N − maxSize + 1, highest = N.
> - Uncapped: `size()` = 200,000; `HistoryFileInfo` delta ∈ [200,000, 200,010].
> - Heap: D(10000)/D(1000) ∈ [8, 12]; D(100000)/D(10000) ∈ [8, 12]; D(uncapped)/D(100000) ∈ [1.8, 2.2]; b of each of the four
>   arms within ±25 % of their median b. b = 1–4 KB is the filed estimate: a b outside it is recorded in section D as a miss of
>   the A2 sizing, not as a verdict criterion.
> - Baseline (N = 0): |D| ≤ 5 % of D(1000) (instrument offset).
> - Bypass (maxSize 10000, N = 20,000 `IN_INTERMEDIATE`): `size()` = 20,000; `HistoryFileInfo` delta ∈ [20,000, 20,010];
>   10,000 `Waiting to remove IN_INTERMEDIATE` warnings, the last with `Total count is 20000`.

"""
A['**B2h. Controls.**'] = """> **A4 (stage 4, 2026-12-03, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or its test errored; argLine not applied (A1 check); baseline \\|D\\| > 5 % of D(1000) | Invalid — fix and re-run the tier |
> | U1 | positive control failed: uncapped `size()` ≠ 200,000 or D(uncapped) ≤ 1.1 × D(100000) | Not confirmed — undetermined |
> | U2 | a capped arm has `size()` > maxSize | Refuted — does not cap (enforcement broken) |
> | U3 | a capped arm's `HistoryFileInfo` delta > 1.1 × maxSize, or D(100000) < 2 × D(1000) | Refuted — does not cap (heap does not follow the cap) |
> | U4 | every A3 capped/uncapped band holds **and** the bypass arm keeps `size()` > 10000 with the warnings | **Confirmed — caps only on some paths (bypass)** |
> | U5 | every A3 capped/uncapped band holds, the bypass arm `size()` ≤ 10000 | Confirmed — caps (B1's bypass sentence refuted; to section D) |
> | U6 | anything else (a band missed without U2/U3) | Not confirmed — undetermined |
>
> `caps only on some paths (bypass)` counts as `caps` for the outcome class (README "Outcome class").

"""
A['**B3b. Knobs.**'] = f"""> **A5 (stage 4, 2026-12-03, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a .../hadoop-dist/target/hadoop-3.4.2 {R}/hadoop`), configuration in `{R}/conf`
> (`cp -r etc/hadoop`), logs/PIDs/data under `{R}`. SSH to localhost does not work on the nodes: every daemon starts and stops
> with `hdfs --daemon …`, `yarn --daemon …`, `mapred --daemon … historyserver` (also in B3e steps 1 and 7 and B4). `ulimit -n
> 65536` in the starting shell; `hdfs dfsadmin -safemode wait` before writing. Added settings: `yarn.nodemanager.vmem-check-enabled=false`,
> `HADOOP_MAPRED_HOME` in `yarn.app.mapreduce.am.env`/`mapreduce.map.env`/`mapreduce.reduce.env`. `MAPRED_HISTORYSERVER_OPTS="-Xms1g
> -Xmx1g -XX:+UseSerialGC"` and `HDFS_NAMENODE_OPTS=-Xmx1g` go in the run's `mapred-env.sh`/`hadoop-env.sh`.

"""
A['**B3f. Predictions.**'] = """> **A6 (stage 4, 2026-12-03, before any reading) — B3c–B3e made decidable.**
> - **Generator** `GenJh.java` as B3c (8 writer threads; `mode=done` for step 4, `mode=intermediate` for step 6), finish time
>   = now − 60 s, so the date directory is the node's local date. Check after step 4: `hdfs dfs -count` of `done` shows
>   100,000 `.jhist` + 100,000 `_conf.xml` files.
> - **Step 2:** the JobHistory server is started before the pi job; after the job, a REST call (reading 4) triggers the
>   intermediate scan; wait (≤ 180 s) until the pi `.jhist` is under `done`; then stop the server. Step 3's baseline is then
>   taken with all four readings, like every arm (the REST count is 0).
> - **Readings per arm (and baseline):** wait ≤ 300 s for the B3d (1) log line and the web port; then three rounds 60 s apart,
>   each (2) histogram (`jcmd … GC.class_histogram`: counts of `HistoryFileInfo`, `Path`, `URI`, `JobIndexInfo`, `JobIdPBImpl`,
>   `ConcurrentSkipListMap$Node`, and the `Total` bytes), (3) `GC.run` + 5 s + JMX `HeapMemoryUsage.used`, (4) REST count.
> - **Heap delta D** for the verdict = median over the three rounds of the histogram `Total` bytes − the baseline's median
>   (live bytes after a full GC, the same procedure in every arm, so like is compared with like); the JMX delta is secondary
>   (it carries young-generation allocations made in the 5 s). b = D / live `HistoryFileInfo` count.
> - **Step 6 (overshoot), run, at cap 2000, amended:** the JobHistory server runs as the HDFS superuser, so `chmod 555` would not
>   make moves fail. Instead a namespace quota equal to the current name count is set on `done`
>   (`hdfs dfsadmin -setQuota <count> …/done`; quotas apply to the superuser), so `makeDoneSubdir`/rename fail and the
>   entries become `MOVE_FAILED`. 5,000 new jobs (sequence 200,001–205,000, finish now − 60 s, `.jhist` + `_conf.xml`, no
>   summary) are written to `done_intermediate/$USER/`; then reading (4) (scan), wait 60 s, then readings (2) and (4) and
>   the counts of `Error while trying to move a job to done` and `Waiting to remove MOVE_FAILED`/`IN_INTERMEDIATE` lines. Quota
>   cleared and the server stopped afterwards.
> - Every wait has a timeout; the whole tier runs from `cluster-run.sh` with a log.

"""
A['**B3h. Controls.**'] = """> **A7 (stage 4, 2026-12-03, before any reading) — B3f as bands.**
> - Log occupancy (B3d 1): `100.0%` at 2000 and 20000, `50.0%` at 200000.
> - Live `HistoryFileInfo` (median of three): [2000, 2010], [20000, 20010], [100000, 100010]. REST count exactly 2000 / 20000 /
>   100000.
> - Heap: D(20000)/D(2000) ∈ [7.5, 12.5]; D(200000)/D(20000) ∈ [4, 6]; b of each arm within ±30 % of the median of the three b.
>   b = 1–4 KB is the filed estimate (recorded in section D if missed, not a verdict criterion).
> - Step 6: REST count and live `HistoryFileInfo` after the scan = 5000 (every new entry `MOVE_FAILED` and kept, the 2000
>   `IN_DONE` entries evicted), > 2000; `Error while trying to move a job to done` for the new jobs; at least one
>   `Waiting to remove` warning.
>
> **A8 (stage 4, 2026-12-03, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | generator count ≠ 100,000 `.jhist`; a server did not log the B3d (1) line or open its port within 300 s; baseline missing | Invalid — fix and re-run the tier |
> | K1 | occupancy < 100 % at cap 2000 | Invalid — file names not parsed; fix the generator |
> | K2 | positive control failed: REST count at 200000 ≠ 100000, or D(200000) ≤ 1.1 × D(20000) | Not confirmed — undetermined |
> | K3 | live `HistoryFileInfo` > 1.1 × cap at cap 2000 or 20000 | Refuted — does not cap |
> | K4 | REST count > cap at 2000 or 20000 (nothing move-pending in steps 3–5) | Refuted — does not cap (enforcement broken) |
> | K5 | every A7 band of steps 3–5 holds and step 6 keeps more than 2000 entries | **Confirmed — caps only on some paths (bypass)** |
> | K6 | every A7 band of steps 3–5 holds; step 6 keeps ≤ 2000 or could not make moves fail | Confirmed — caps (bypass not shown at this tier; to section D) |
> | K7 | anything else | Not confirmed — undetermined |

"""
for anchor, text in A.items():
    i = t.index(anchor)
    t = t[:i] + text + t[i:]
open(p, 'w').write(t)
print('ok')
