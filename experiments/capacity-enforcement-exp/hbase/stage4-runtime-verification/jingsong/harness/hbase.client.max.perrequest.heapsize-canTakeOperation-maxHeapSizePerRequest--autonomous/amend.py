#!/usr/bin/env python3
# Stage-4 o13: inserts the dated audit amendments A1-A7 into case-amended.md after the text they change (pre-freeze).
import sys
p = sys.argv[1]
s = open(p).read()
B = '/mydata/jingsong-s4-hbase/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest-run1'
ins = [
("- JVM options: the surefire default is enough. If the default fork heap is smaller, add `-DargLine=\"-Xmx3g\"`.\n",
f"""
> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc99`, run folder `$B` = `{B}`.
> The source copy is `copy-source.sh pc99:$B/src` (from the repository's `systems/hbase/source/`, `rel/2.6.7`), not an rsync
> of `~/hbase-2.6.7`. **No `mvn install`** from the copy (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which the
> node build already installed): the two files go to `$B/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client/`
> and the test runs with `mvn -B -pl hbase-server test -Dtest=TestPerRequestHeapSizeCap -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.Xmx=3g -Dsurefire.timeout=2400` (Maven online). The default fork heap is
> `-Xmx${{surefire.Xmx}}` = 2200m (root `pom.xml:728,739`), smaller than 3g, so the filed fallback applies; it is set through
> `surefire.Xmx`, because `-DargLine` would replace the whole `hbase-surefire.argLine`. The class is `MediumTests`, so it
> runs in surefire's second part. `-Dtest.build.data.basedirectory` is dropped: test data stay in
> `$B/src/hbase-server/target/test-data` on local disk. Script: harness `unit-run.sh`; a `precheck` mode test-compiles only.
> The result is read from the surefire counts and the `CHECK` lines, not from Maven's exit code.
>
> **A2 (2026-12-08, stage-4 audit; instruments).** (1) `RecordingRequestController` keeps the filed `ROUNDS`/`ROWS` and adds
> `SKIPS`: a shadow `SimpleRequestController.RequestHeapSizeChecker(L)` is fed exactly what the real one gets
> (`canTakeOperation`, then `notifyFinal` with the combined code, `reset` with `reset`), so each `SKIP` the real checker
> returns is attributed: `heapSkip` (the per-request heap checker's own disallow arm, `SimpleRequestController.java:514-517`)
> or `otherSkip` (another checker; the task-count race below). This is the direct evidence of the disallow branch that group B
> requires; the wrapper still returns the inner code unchanged. (2) `TestPerRequestHeapSizeCap` prints `ENV` (Java, max heap,
> GC), per run a `CONF` line with the limits read from the live controller of the `BufferedMutatorImpl`'s `AsyncProcess`
> (and the controller class), `PLACE` lines, one `ROUND` line per non-empty round (per server: heap, rows, heapSkip,
> otherSkip), a `RUN` summary and one `CHECK` line per frozen band (A3); it asserts only after printing them.
"""),
("- Contrast run, the ALL path: on a fresh connection with L = 65536, `table.put(allPuts)` with the same 3200 puts (`HTable.java:502`).\n",
"""
> **A2 (cont., 2026-12-08; workload).** Before **every** run the table is dropped and re-created (split at `"m"`,
> `DisabledRegionSplitPolicy`), the balancer is switched off, region `''` is moved to the first and region `m` to the
> second RegionServer (sorted `ServerName`s), and the test asserts 2 distinct servers. The filed `truncateTable` is replaced
> because a truncate re-assigns the regions and can put both on one server. The 10,000-byte values come from
> `new Random(42)`. Exact sizes from the pinned code (`HCalc`, run before the freeze): **h = `Put.heapSize()` = 10,336 B**
> for every key; the KeyValueCodec cell-block bytes per Put are **10,035 B** (4-byte length + 10,031-byte KeyValue, no tags,
> `KeyValueCodec.java:58-62`). Σ heap = 3200·h = 33,075,200 B. Rows are counted with a `FirstKeyOnlyFilter` scan.
"""),
("The operand is observed directly. RegionServer-side buffer memory is not observed in this tier; B3 measures it.\n",
"""
> **A2 (cont., 2026-12-08; observables).** Added: 4. `heapSkip`/`otherSkip` per round and server (A2 (1)). 5. `roundsBeforeFlush`
> = rounds recorded after `mutate(allPuts)` and before `flush()` (must be 0: nothing is sent before the flush). Recorded only, not
> banded: `wireCount`, `wireMean`, the number of per-server requests, `otherSkip`. The `reqHist` reservoir holds 1028 samples;
> the largest run sends ≤ 2·267 + a few Multi calls, so its max is exact.
"""),
("3. Collect the lines from `hbase-server/target/surefire-reports/*TestPerRequestHeapSizeCap*-output.txt`.\n",
"""
> **A1 (cont., 2026-12-08).** Steps 1–3 are `unit-run.sh` (A1). `capFollowsL` runs the four L values in one test method
> and checks after all four; `firstRowOvershoot` and `allPathBypasses` as filed. Raw lines: `$B/unit/unit-lines.txt`
> (`ENV|CONF|PLACE|ROUND|RUN|CHECK`), surefire counts from `$B/unit/mvn-test.log`; bands checked again by harness `analyze.py unit`.
"""),
("- The row count is N in every run.\n",
"""
> **A3 (2026-12-08, stage-4 audit, before any reading; frozen bands of the unit tier).** The filed h ≈ 10,350 and k
> values are replaced by the exact ones (h = 10,336, A2), which leaves k = 6 / 25 / 101 / 405 as filed. Bands (each is a
> `CHECK` line; all must hold):
>
> | Run | k | Mmax (exact) | max rows per request | rounds | wireMax band | other |
> |---|---|---|---|---|---|---|
> | L = 65,536 | 6 | = 62,016 | = 6 | ≥ 267 | [6·10,035, L + 4096] = [60,210, 69,632] | heapSkip > 0; roundsBeforeFlush = 0; rows = 3200 |
> | L = 262,144 | 25 | = 258,400 | = 25 | ≥ 64 | [250,875, 266,240] | same |
> | L = 1,048,576 | 101 | = 1,043,936 | = 101 | ≥ 16 | [1,013,535, 1,052,672] | same |
> | L = 4,194,304 | 405 | = 4,186,080 | = 405 | ≥ 4 | [4,064,175, 4,198,400] | same |
> | L = 4,096, N = 400 | 1 | = h = 10,336 (> L) | = 1 | ≥ 200 | [10,035, h + 4096 = 14,432] | heapSkip > 0; rows = 400 |
> | ALL path, L = 65,536 | — | no checker round (`ROUNDS` empty) | — | 0 | ≥ 1600·10,035 = 16,056,000 (≫ L) | rows = 3200 |
>
> Every run also checks h = 10,336. "Scales with L": across the four capped runs k, Mmax and wireMax all strictly increase
> (with the per-L bands above this is a 4× step within 1%). `Mmax = k·h` exactly is the filed "Mmax ≤ L and Mmax > L − h" made
> exact (uniform rows). **Rounds** are banded only from below: `ceil(1600/k)` is exact unless a round finds a region still
> counted busy (`decTaskCounters` runs after the actions complete, so the next round can race it and `TaskCountChecker`
> returns SKIP; it then lands in `otherSkip`), which only adds rounds with fewer rows. **Retained copies:** this tier bands the
> checker's operand and the per-call request bytes the client writes (`NettyRpcDuplexHandler.java:83-106`: header + `MultiRequest`
> + cell block, without the 4-byte frame length); no heap band is set, so no client copy enters a band. **Noise allowance:**
> none on the exact counts; on wire bytes the lower bound is the cell block alone and the upper bound L + 4096 covers the
> request header and the per-action protobuf (≈ 30–50 B per action, less than h − 10,035 = 301 B per row).
"""),
("| Row count ≠ N | Data loss or errors; run invalid |\n",
"""
> **A3 (cont., 2026-12-08; verdict words, unit tier).** Effect wording is fixed here, before any reading.
>
> | Readings | Verdict (unit) | Effect |
> |---|---|---|
> | Surefire 3 tests, 0 failures/errors, and every `CHECK` PASS (capped runs, L = 4096, ALL path) | **Confirmed** | caps only on some paths (bypass): the BufferedMutator path is capped per server request; `Table.put(List)` (ALL) is not checked, as B1 states |
> | Mmax > L for some L ≥ h, or max rows > k | **Refuted** | does not cap |
> | Mmax ≤ L but wireMax > L + 4096 | **Refuted** (memory part) | does not cap (the request bytes are not bounded by L) |
> | Mmax and wireMax flat across L, or heapSkip = 0 in a capped run | **Not confirmed** (another limit binds, or no disallow evidence) | undetermined |
> | ALL-path wireMax ≤ L or ALL path creates checker rounds | **Partial** (cap holds, bypass statement refuted) | caps |
> | Any other single band missed with the cap bands (Mmax, max rows, wireMax upper) held | **Partial** | caps |
> | Row count ≠ N, regions not on 2 servers, test error | **Invalid** | undetermined |
"""),
("- The tested key is client-only. It is passed on the `hbase pe` command line, so no daemon config change or restart is needed between runs.\n",
f"""
> **A4 (2026-12-08, stage-4 audit; runbook only).** No build: the distribution is a copy of the node's built
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` (same `rel/2.6.7`, `-Dhadoop.profile=3.0`, environment.md §3) at `$B/cluster/hbase`;
> a second full build from the case copy would only reproduce it. Config: `$B/cluster/conf` (`HBASE_CONF_DIR`), the shipped
> `hbase-site.xml` with `hbase.tmp.dir=$B/cluster/tmp`, `hbase.cluster.distributed=true`, `hbase.rootdir=file://$B/cluster/hbase-root`,
> `hbase.wal.dir=file://$B/cluster/hbase-wal`, `hbase.zookeeper.quorum=localhost`, `hbase.zookeeper.property.dataDir=$B/cluster/zk`
> (literal paths; `hbase.unsafe.stream.capability.enforce=false` is shipped). `hbase-env.sh` stays as shipped; the four filed
> lines are exported in the run shell instead (`HBASE_HEAPSIZE=2G`, `HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR`, `HBASE_PID_DIR`), which
> `bin/hbase` reads the same way. JDK 8 (`1.8.0_514`) runs everything. Script: harness `cluster-run.sh`.
"""),
("- Second control, write buffer binding. L = 16777216 with `--bufferSize=2097152`: the request size is set by the 2 MiB buffer, not by L.\n",
"""
> **A5 (2026-12-08, stage-4 audit; workload).** PE's family is `info0` (`FAMILY_ZERO`, `PerformanceEvaluation.java:143-144,
> 2404`), not `info`; the row is `format(i)`, 26 digits (`:2572-2580`); `SYNC_WAL` (`:2425`). Exact sizes (`HCalc`, before the
> freeze): **h = 10,384 B**, cell-block bytes per Put **10,056 B**. Every PE run adds
> `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`: each run writes 80,000·10,056 ≈ 804 MB into
> one region, above the 256 MiB first split of the default `SteppingSplitPolicy`, and a split would turn the run's rounds into
> retries (lesson of orders 5–6). The table is dropped before each run and PE re-creates it (`PerformanceEvaluation.java:360-470`).
> Each thread has its own connection (`connCount` = threads, `:488-517`). Expected rows per full round: k = floor(L/h) =
> 25 / 100 / 403 / 1615; buffer control: floor(2,097,152/h) + 1 = 202 rows per round (the round starts once the buffer
> exceeds 2 MiB and then takes the whole buffer, `BufferedMutatorImpl.java:288-313`); ALL control: 1000 rows per request.
"""),
("- Not observable directly: the per-round heap sum (that is the B2 operand), and the client's serialisation buffer.\n",
"""
> **A5 (cont., 2026-12-08; observables).** The RegionServer `/jmx` names are `RequestSize_max`, `RequestSize_num_ops`,
> `queueSize`, `receivedBytes` (IPC bean) and `rpcMultiRequestCount` (Server bean); values are refreshed about every 10 s,
> so the poller runs every 1 s from just before PE starts until 30 s after it exits, and the run's value is the maximum over
> all samples. `queueSize` is a gauge read only at those refreshes, so it is a sampled, one-sided check. Secondary,
> recorded only: RS `jstat -gc` (1 s) and RS `VmRSS` per sample. The optional client-side JMX read is not run (the unit tier
> measures the client's per-call wire bytes directly).
"""),
("5. `$HBASE_HOME/bin/stop-hbase.sh`. Wait, then run `jps`. Kill any leftover `HMaster`/`HRegionServer`/`HQuorumPeer`/`PerformanceEvaluation` with `$HBASE_HOME/bin/hbase-daemon.sh stop <role>` or `kill`.\n",
"""
> **A4 (cont., 2026-12-08; procedure).** Step 2: `hbase-daemon.sh start zookeeper|master|regionserver` (`start-hbase.sh` ssh-es
> to localhost in distributed mode, which fails on these nodes). Step 3.2 also passes `--splitPolicy` (A5); step 3.5:
> `count 'TestTable', INTERVAL => 100000, CACHE => 1000`; step 3.6 happens before the next run. Step 5: `hbase master stop
> --shutDownCluster`, `hbase-daemon.sh stop zookeeper`, then wait for the JVM pids (not the pid files) and check with
> `ps -eo user,pid,comm` (no `jps` on PATH for JDK 8) and `ss -ltn`. The run order is the four L values ascending, then the ALL
> control, then the buffer control; each run is dropped and re-created, so a run's 30 s tail plus the count separates it from
> the next by more than two metric refreshes.
"""),
("- The claim is wrong if `requestSize_max > L + 4 KiB` for any L in the list, or if it stays flat across L while the controls behave as predicted.\n",
"""
> **A6 (2026-12-08, stage-4 audit, before any reading; frozen bands of the cluster tier).**
>
> | Run | predicted `RequestSize_max` (k·(10,056 + ≈ 51) + header) | band (max over polls) | `queueSize` max |
> |---|---|---|---|
> | L = 262,144 | ≈ 252.7 KB | [0.85·L, L + 4096] = [222,822, 266,240] | ≤ 8·(L + 4096) = 2,129,920 |
> | L = 1,048,576 | ≈ 1.011 MB | [891,289, 1,052,672] | ≤ 8,421,376 |
> | L = 4,194,304 | ≈ 4.073 MB | [3,565,158, 4,198,400] | ≤ 33,587,200 |
> | L = 16,777,216 | ≈ 16.32 MB | [14,260,633, 16,781,312] | ≤ 134,250,496 |
> | ALL control (`--autoFlush=true --multiPut=1000`, L = 262,144) | ≈ 10.11 MB | [1000·10,056, 1000·h + 4096] = [10,056,000, 10,388,096] | recorded |
> | buffer control (L = 16 MiB, `--bufferSize=2097152`) | ≈ 2.04 MB | [202·10,056, 202·h + 4096] = [2,031,312, 2,101,664] | recorded |
>
> Every run: PE exit 0 and `count` = 80,000. Scaling: each ratio of successive L-run maxima in [3.7, 4.3] (k ratios 4.00 /
> 4.03 / 4.01). The filed "max `queueSize` grows with L" is dropped as a requirement (sampled gauge, A5): only the one-sided bound
> is checked. **Retained copies:** the RegionServer reads each call into one buffer of the call's size and counts it once in
> `queueSize` until the call finishes (`CallRunner.java:69,148`); the BufferedMutator's write buffer and the memstore are
> outside this key (file A4) and not banded. **Noise allowance:** `RequestSize_max` is the maximum over every call the
> RegionServer received in a window; the other calls (meta lookups, PE's table check) are KB-scale, far below 0.85·L, so
> they cannot move a run's maximum into or past its band. The + 4096 above L covers the request header and per-action
> protobuf (≈ 51 B per action, less than h − 10,056 = 328 B per row). Recorded only: Δ`rpcMultiRequestCount`,
> Δ`receivedBytes`, Δ`RequestSize_num_ops`, RS `VmRSS`/`jstat`, the idle-baseline deltas. Checked by harness `analyze.py cluster`.
"""),
("| Row count ≠ 80,000 or PE errors | Run invalid |\n",
"""
> **A6 (cont., 2026-12-08; verdict words, cluster tier).**
>
> | Readings | Verdict (cluster) | Effect |
> |---|---|---|
> | Every A6 band holds (four L runs, ratios, both controls, exit and count) | **Confirmed** | caps only on some paths (bypass): the BufferedMutator requests follow L; the `put(List)` control is not capped by L |
> | `RequestSize_max` > L + 4096 in an L run, or `queueSize` max > 8·(L + 4096) | **Refuted** | does not cap |
> | Maxima flat across L (a ratio < 1.5) | **Not confirmed** (another limit binds) | undetermined |
> | ALL control ≤ L | **Partial** (cap holds; bypass statement refuted) | caps |
> | Any other band missed with every L-run upper band held | **Partial** | caps |
> | PE exit ≠ 0 or count ≠ 80,000 in an L run | **Invalid** for that run; the tier is **Not confirmed** if a capped run is lost | undetermined |
"""),
("- Processes: after each tier, run `jps` and make sure there is no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire `ForkedBooter`. Stop leftovers with `stop-hbase.sh`, `hbase-daemon.sh stop …` or `kill`. Stop the poller loop.\n",
f"""
> **A7 (2026-12-08, stage-4 audit; cleanup).** All run data stay under `{B}` (source copy, distribution copy, conf, logs,
> pids, data). The node lock `/mydata/s4/NODE-LOCK` (held for o13) is not touched. After the tiers: no java process and no
> listener on 2181/16000/16010/16020/16030; then the source copy, distribution copy, `target/` trees and data dirs are deleted
> and only logs, conf, harness and small readings are kept (< 50 MB).
"""),
]
for anchor, text in ins:
    assert s.count(anchor) == 1, ('anchor not unique/found', anchor[:60], s.count(anchor))
    s = s.replace(anchor, anchor + text)
open(p, 'w').write(s)
print('inserted', len(ins))
