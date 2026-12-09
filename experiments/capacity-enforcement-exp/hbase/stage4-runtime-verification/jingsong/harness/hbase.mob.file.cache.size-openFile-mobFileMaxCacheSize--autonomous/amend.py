#!/usr/bin/env python3
"""Builds case-amended.md from case-as-filed.md by inserting the dated stage-4 audit amendments A1-A13
(2026-12-08, before any reading of run 1) next to the text they change. Usage: amend.py <as-filed> <out>"""
import sys

src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()
D = '2026-12-08'


def after(anchor, block, nth=1):
    global t
    i = -1
    for _ in range(nth):
        i = t.index(anchor, i + 1)
    j = i + len(anchor)
    t = t[:j] + '\n\n' + block.strip('\n') + '\n' + t[j:]


A = lambda n, body: '> **Amendment A%d (%s, stage-4 audit, before any reading of run 1).** ' % (n, D) + body

after("The claim is wrong if, with serial reads, the count or heap grows with F beyond `size + 1` readers.",
      A(1, "The concurrent clause is corrected from source: the bound `size + T` holds for the *settled* size after all "
        "concurrent reads (every trim leaves at most `floor(size × ratio)` survivors plus the puts after its snapshot, "
        "≤ T), but not for the transient size: a thread whose `evict()` loses `tryLock` (`MobFileCache.java:139-141`) "
        "returns and puts its file anyway, and up to T − 1 such puts can land before the winner's trim of a map that "
        "already holds up to `size + T` entries, so the transient count is ≤ `size + 2T − 1`. Claim as amended: serial "
        "use never exceeds `size + 1` open readers and the retained heap is proportional to the cached count, "
        "`min(F, …)` as modelled by `cachesim.py`; with T concurrent readers the settled count is ≤ `size + T`, the "
        "transient count ≤ `size + 2T − 1`, and every evicted reader is closed (live `CachedMobFile` = cache size, "
        "open MOB fds = cache size) once the reads end. In no case does the count grow with F."))

after("- JVM options for the surefire fork: `-Dsurefire.firstPartForkCount=1 -DargLine=\"-Xms2g -Xmx2g -XX:+UseSerialGC\"`; test data under `-Dtest.build.data.basedirectory=/mydata/<run>/testdata/` (HBaseTestingUtility uses it as the base of `getDataTestDir()`).",
      A(2, "Build and run (replaces the `install` build and the `-DargLine` options above). No `mvn install` from a case "
        "copy (the shared `~/.m2` already holds 2.6.7). Source copy: `copy-source.sh pc75:<RUN>/src`; the probe "
        "(`harness/TestMobFileCacheBound.java`) is copied to `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/` "
        "by `harness/unit-run.sh`, which runs one surefire fork per arm: `mvn -B -pl hbase-server test -Dhadoop.profile=3.0 "
        "-Dtest=TestMobFileCacheBound#<method> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` with env "
        "`MOBCACHE_SIZE=S` (the knob), `O58_F`, `O58_FW`, `O58_ROUNDS`, `O58_OUT`. No `-DargLine` (it would replace "
        "`${hbase-surefire.argLine}`, order 43): the fork runs with the pom's `-Xmx2200m`, Parallel GC (JDK 8 default); "
        "the probe prints both (`O58-CONF`). Test data stay in the copy's `target/` on `/mydata`. Surefire counts "
        "(Tests run / Failures / Errors) are read, not Maven's exit code. `unit-run.sh` raises `ulimit -n` to 65536 (at F = 200 the "
        "fork holds ~800 file streams — MOB and reference files with their `.crc` streams — plus its jars; the node's soft "
        "limit is 1024). <RUN> = "
        "`/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1` on `pc75`."))

after("4. Concurrent read (S = 10 only, separate test method, fresh region): 32 threads, a `CyclicBarrier(32)`; in each of 6 rounds thread t reads row `r = round*32 + t` (distinct files, 192 total).",
      A(3, "Workload details. (a) Load: each round's K = 1000 puts go through one `region.batchMutate` with "
        "`Durability.SKIP_WAL` (the WAL is not on the measured path; 200 × 1000 single synced puts would take minutes), "
        "then `region.flush(true)`; the probe checks the MOB family directory holds F files (`O58-LOAD mobFiles`). "
        "(b) Discarded warm-up arm (order 7): a second region `mobwarm` with its **own** `MobFileCache` of the same S, "
        "FW = 12 MOB files of the same shape, read serially (12 Gets) before every baseline, so class loading and the "
        "MOB read path are warm; its cache and readers stay constant through baseline and end (separate cache; its fds "
        "are excluded by path). (c) The concurrent method loads the same F = 200 files, then 32 threads × 6 rounds "
        "(`CyclicBarrier`), row `r = round*32 + t`; it is run 3 times (separate forks). Row keys are "
        "`r%03d-k%04d` (measured) and `w%03d-k%04d` (warm-up)."))

after("- Print all values in one line per S: `S=<S> F=200 maxSize=.. finalSize=.. evicted=.. mobFds=.. cachedMobFile=.. preadReaderDelta=.. heapDelta=..`.",
      A(4, "Instruments (replace O3/O4). Heap and objects: measure-lib `jvm.py live-heap <own pid> --classes "
        "mob.CachedMobFile, io.hfile.HFilePreadReader, regionserver.HStoreFile, regionserver.StoreFileReader`, called by "
        "the probe through `python3` (GC + finalization + `GC.class_histogram`: live bytes = histogram Total and exact "
        "live instance counts; resolution 1 B / 1 instance; it forces full GCs, so it is called only outside the read "
        "window). `MemoryMXBean` after `System.gc()` is dropped (TLAB/eden, orders 16/26). Readings: baseline after the "
        "warm-up arm, end after the read phase; deltas `dLive`, `dCached`, `dPread`. Fds: `/proc/self/fd` links that "
        "contain `/mobdir/` and `/mobbound/`, split into data files and `.crc` files (resolution 1 fd). In the unit tier "
        "the region's FS is a plain `LocalFileSystem`, which `FSDataInputStreamWrapper` (`:115-123`) wraps in `new "
        "HFileSystem(fs)` with FS checksums on, so one `.crc` stream per open reader is expected and is **recorded "
        "only**; the band uses data-file fds (one per reader). Fds and `getCacheSize()` are read after every serial Get "
        "(exact between Gets). Disallow-branch record: `evict()` logs one INFO line `MobFileCache Statistics …` per call "
        "(`MobFileCache.java:142`, `:320-330`) and is called only on a miss with `map.size() > S` (`:219-220`; the "
        "periodic thread runs every 86400 s here), so the number of such lines between the probe's `O58-MARK "
        "measured-start/-end` log lines counts the disallow branch. Concurrent: one thread spins on `getCacheSize()` "
        "(sampled max, final value included), one samples fds every ~1 ms (recorded only). Every reading line starts "
        "`O58-`; the summary file holds only the probe's own lines. measure-lib version recorded in "
        "`harness/measure-lib.version`."))

after("Concurrent (S = 10, T = 32): max sampled cacheSize between 11 and 42 (= S + T), typically > 11; final < 43.",
      A(5, "Frozen unit bands (F = 200, K = 1000, ratio 0.5; serial counts from `harness/cachesim.py`, a line-by-line "
        "model of `MobFileCache.java:136-170` and `:204-235`, which reproduces the filed table and "
        "`TestMobFileCache`'s 2 → 3 → 1):\n\n"
        "| S | U1 max size | U2 final size | U3 evicted | U4 Statistics lines in window | U5 dCached = dPread | U6 data fds end / max |\n"
        "|---|---|---|---|---|---|---|\n"
        "| 0 | 0 | 0 | 0 | 0 | 0 | 0 / 0 |\n"
        "| 10 | 11 | 8 | 192 | 32 | 8 | 8 / 11 |\n"
        "| 50 | 51 | 44 | 156 | 6 | 44 | 44 / 51 |\n"
        "| 1000 | 200 | 200 | 0 | 0 | 200 | 200 / 200 |\n\n"
        "All exact (resolution: integer counts read between Gets or after full GC). Validity (V): surefire 1 run / 0 "
        "failures / 0 errors per arm; `confSize = S`; 200 MOB files loaded; 200 Gets each returning a 1100-byte value; "
        "miss count 200 for S > 0, and for S = 0 miss 0 plus the `MobFileCache disabled` log line; two valid live-heap "
        "readings. Heap: **U7 (positive control moves)** dLive(1000) ≥ 200 × 40 KiB = 8,192,000 B (floor from source: "
        "each reader keeps a root data index of ~1000 entries, one per 1 KiB data block, each a `KeyOnlyKeyValue` + key "
        "`byte[]` + offset/size ≥ 40 B; `HFileBlockIndex.java:420-433`); **U8** for S ∈ {10, 50}: |dLive(S) − "
        "final(S)/200 × dLive(1000)| ≤ 2 MiB + 10 % of the prediction, and |dLive(0)| ≤ 2 MiB (2 MiB: JVM noise "
        "between two full-GC histograms in the quiet fork — logging, map tables; 10 %: per-file index-key length "
        "differences). Concurrent (S = 10, T = 32, 6 rounds, each of 3 repeats): **P1** sampled max (final included) ≤ "
        "S + 2T − 1 = 73; **P2** final ≤ S + T = 42; **P3** dCached = dPread = final; **P4** data fds at end = final; "
        "validity: 192 Gets, 0 bad, 0 errors, miss 192. Recorded only (no band): `.crc` fds, sampled fd max, concurrent "
        "evicted count and Statistics lines, concurrent dLive, `dHStoreFile`, `dSFReader`. Bands are applied only by "
        "`harness/analyze_unit.py`."))

after("| Values of 1100-byte length not returned / cacheSize stays 0 for S > 0 | Reads did not go through the MOB path; run invalid (not confirmed). |",
      A(6, "Verdict mapping (applied by `analyze_unit.py`). **Not confirmed:** any validity band fails, U7 fails (the "
        "positive control did not move, so heap-follows-count cannot be shown), or any band reads NA/missing. "
        "**Refuted — does not cap:** for S ∈ {10, 50} the max of (max size, final size, dCached, data fds at end) "
        "exceeds S + 1; or a reader leak (U5, U6-end, P3 or P4 fails: readers dropped from the map but not closed); or "
        "dLive(S) ≥ ½ dLive(1000) for S ∈ {10, 50} (heap flat across the knob although the control moved). **Partial:** "
        "no refutation, but an exact count band (U1–U4, U6-max), a heap band U8, or P1/P2 misses. **Confirmed — caps:** "
        "every band holds. The row 'heapDelta does not shrink with S' above maps to Refuted (flat), and 'positive "
        "control did not move' to Not confirmed."))

after("- One Linux host, ≥ 8 GB RAM, ≥ 20 GB free on local disk `/mydata`. JDK 8.",
      A(7, "Environment (replaces the build and `start-hbase.sh`). Node `pc75`; the node's built distribution "
        "`/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied to `<RUN>/hbase` (no build from a case copy); conf in "
        "`<RUN>/conf` (`hbase-site.xml` as below plus `hbase.tmp.dir=<RUN>/tmp`, `hbase.rootdir=file://<RUN>/data/hbase`); "
        "daemons started with `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost does not work on "
        "the nodes) and stopped with `hbase master stop --shutDownCluster` (master + RS; ZooKeeper stays up between "
        "arms) waiting for each JVM pid to exit (measure-lib `wait-exit`). `hbase-env.sh` adds `HBASE_OPTS=-XX:+UseG1GC` "
        "(without it `bin/hbase` adds CMS and the RS's `-XX:+UseG1GC` conflicts), `HBASE_REGIONSERVER_OPTS=-Xms3g -Xmx3g` "
        "plus a GC log, `HBASE_HEAPSIZE=1G` for master/ZK. `ulimit -n 65536` before starting daemons (the node's soft "
        "limit is 1024; the RS holds 2000 reference-file readers plus up to 2003 MOB readers). Client: "
        "`harness/MobCacheLoad.java`, compiled with JDK 8 `javac` against `hbase classpath`. Everything is scripted in "
        "`harness/cluster-run.sh` (log `<RUN>/cluster/cluster-run.log`) and `harness/chain.sh`."))

after("Duration: load ~15–30 min once; each read phase < 5 min.",
      A(8, "Workload details. Tables are created by the client (`create` mode) instead of the shell: `mobt` with 20 regions "
        "(splits 01…19), `COMPACTION_ENABLED=false`, split policy `DisabledRegionSplitPolicy` (orders 5–6), family `f` "
        "MOB threshold 1000, BLOCKSIZE 1024, BLOOMFILTER ROW; and a warm-up table `mobw` (1 region, same family) with "
        "3 MOB files of 10 rows. Load once (S = 1000), before the freeze: 100 rounds × 20 regions × 1000 rows, one "
        "`admin.flush` per round → 2000 MOB files in `mobt`, 3 in `mobw` (counted with `find`). Per arm (serial S ∈ {0, "
        "20, 200, 1000, 5000}, then the concurrent arm S = 20): stop master + RS, set S, start, wait for master "
        "initialization and both tables available, wait 30 s, **discarded warm-up arm**: 3 Gets on `mobw` (3 MOB-cache "
        "misses), wait 20 s, baseline, start the 1 s sampler, wait 3 s, read (serial: 2000 Gets of `%02d-%03d-0000`, "
        "one per MOB file; concurrent: 32 client threads over disjoint slices of the same 2000 rows, started together; "
        "the RS serves them with its 30 default handlers, so T = 30 server-side), wait 25 s, stop the sampler, end "
        "readings. Load and reads use one client JVM per step."))

after("- Not observable directly: bytes held by each reader; derived as k = ΔM4 / ΔM3(`CachedMobFile`) from the S = 5000 run.",
      A(9, "Instruments (replace M1–M4 sampling and M3/M4 commands). `harness/sampler.py` every 1 s: RS `/jmx` "
        "`mobFileCacheCount`, `…EvictedCount`, `…MissCount`, `…AccessCount` (NA when unreadable; values refresh every "
        "5 s and the JMX bean caches ~10 s, so sampled maxima are lower bounds and only ceilings are banded) and the RS's "
        "`/proc/<pid>/fd` links into `mobdir/data/` (data files, any table: `allMobFds`; `mobt` data and `.crc` "
        "recorded). Baseline: 1.5 s of samples after 20 s quiet (warm-up state settled), then measure-lib `live-heap <RS> "
        "--classes CachedMobFile,HFilePreadReader,HStoreFile,StoreFileReader` (histogram Total and exact live counts; "
        "resolution 1 B / 1 instance). End: 25 s after the last Get (≥ one 5 s refresh + 10 s cache), 1.5 s of samples, "
        "then `live-heap`. Disallow-branch record: `MobFileCache Statistics` INFO lines appended to the RS log between "
        "the baseline and the end (line-count window; one line per `evict()` call, see A4); the RS start line "
        "`MobFileCache disabled` for S = 0. RS JVM flags and open-file limit recorded per arm."))

after("Concurrent (S = 20, 32 client threads, 30 handlers): sampled max mobFileCacheCount / fds may exceed 21 but stay ≤ 20 + 30 = 50.",
      A(10, "Frozen cluster bands (n = 2000 measured misses after W = 3 warm-up misses; counts from `cachesim.py` with "
        "the warm-up included, so the filed 20 / 182 / 998 / 2000 become):\n\n"
        "| S | K1 final count | base count | K2 evicted | K4 Statistics lines | K5 live CachedMobFile end (base) | K5 dHFilePreadReader | K6 MOB data fds end (base) | K7 sampled max count / fds ≤ |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
        "| 0 | 0 | 0 | 0 | 0 | 0 (0) | 0 | 0 (0) | 0 / 1 |\n"
        "| 20 | 12 | 3 | 1991 | 181 | 12 (3) | 9 | 12 (3) | 21 / 21 |\n"
        "| 200 | 185 | 3 | 1818 | 18 | 185 (3) | 182 | 185 (3) | 201 / 201 |\n"
        "| 1000 | 1001 | 3 | 1002 | 2 | 1001 (3) | 998 | 1001 (3) | 1001 / 1001 |\n"
        "| 5000 | 2003 | 3 | 0 | 0 | 2003 (3) | 2000 | 2003 (3) | 5001 / 2003 |\n\n"
        "One data fd per cached reader in the RS (`FSDataInputStreamWrapper.java:140-155`: with `HFileSystem` on the "
        "local FS the FS-checksum stream is closed after the trailer and one no-checksum stream is kept). Validity (V): "
        "2000 MOB files in `mobt` and 3 in `mobw`; per arm 3 warm-up Gets and 2000 Gets with 1100-byte values, 0 bad; "
        "miss count base 3 and end − base = 2000 for S > 0; for S = 0 the `MobFileCache disabled` start line and miss 0; "
        "two live-heap readings. Heap: the block cache holds the reference-file data and bloom blocks the Gets read, the "
        "same in every arm (MOB data blocks are not cached, `MobUtils.java:242-249`), so heap is compared against the S = "
        "0 arm: D'(S) = dLive(S) − dLive(0). **K8 (positive control moves)** D'(5000) ≥ 2000 × 40 KiB = 81,920,000 B "
        "(the per-reader floor of A5). **K9** for S ∈ {20, 200, 1000}: |D'(S) − (K5 delta(S)/2000) × D'(5000)| ≤ 8 MiB + "
        "10 % of the prediction (8 MiB: RS background allocation between two full-GC histograms — metrics, RPC/connection "
        "objects, chores; 10 %: per-file index differences). dLive(0) itself is recorded only. Concurrent arm (S = 20, "
        "T = 30 handlers): **P1** settled final count ≤ S + T = 50; **P2** sampled max count ≤ S + 2T − 1 = 79 and "
        "sampled max MOB data fds ≤ S + 3T − 1 = 109 (an evicted reader still used by an in-flight read stays open until "
        "its `closeFile`); **P3** live `CachedMobFile` at end = final count; **P4** MOB data fds at end = final count; "
        "validity: 2000 Gets, 0 bad, 0 errors, miss end − base = 2000. Recorded only: evicted count and Statistics "
        "lines of the concurrent arm, `mobt` `.crc` fds, dLive(0), dLive of the concurrent arm. Bands are applied only by "
        "`harness/analyze_cluster.py`."))

after("| `mobFileCacheMissCount` ≪ 2000 or values not 1100 bytes | Reads did not resolve MOB files (e.g. cells below threshold); not confirmed, rerun. |",
      A(11, "Verdict mapping (applied by `analyze_cluster.py`). **Not confirmed:** any validity band fails, K8 fails, or "
        "any band reads NA/missing. **Refuted — does not cap:** for S ∈ {20, 200, 1000} the max of (final count, live "
        "`CachedMobFile`, MOB data fds at end) exceeds S + 1; or a leak (K5, K6, P3 or P4 fails); or D'(S) ≥ ½ D'(5000) "
        "for S ∈ {20, 200, 1000} (flat). **Partial:** no refutation, but an exact count band (K1, K2, K4), a ceiling K7, "
        "a heap band K9, or P1/P2 misses. **Confirmed — caps:** every band holds."))

after("- Cleanup: `bin/stop-hbase.sh`; if anything remains, `bin/hbase-daemon.sh stop regionserver|master|zookeeper`; `jps` must list no HQuorumPeer/HMaster/HRegionServer/surefire process; `rm -rf /mydata/<run>/{hbase,zk,tmp,testdata}`.",
      A(12, "Cleanup: `cluster-run.sh stopall` (master + RS, then ZooKeeper, each JVM waited for); then no java process "
        "of this user, no listener on 2181/16000/16010/16020/16030, no helper process (sampler, tail) on the node or "
        "waiter on the session node. The run folder is trimmed, not deleted: the source copy, distribution copy, HBase "
        "data/WAL/ZK and `target/` are deleted; logs, conf, harness, readings and gzipped surefire outputs are kept "
        "(< 50 MB)."))

after("## D. Stage-4 feedback",
      A(13, "Analysis-script freeze: `harness/analyze_unit.py`, `harness/analyze_cluster.py` and `harness/cachesim.py` "
        "are part of this design; they were tested on known-answer inputs and end to end on the real pre-freeze "
        "instcheck outputs before the freeze, and their sha256 are recorded with the frozen hash in the results file."))

open(dst, 'w').write(t)
print('ok', len(t))
