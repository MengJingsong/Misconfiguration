# Stage-4 o12: write the audit's dated amendments A1-A6 into case-amended.md (before the freeze).
import sys
p = sys.argv[1]; s = open(p).read()
B = "/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2-run1"
A1 = """
> **A1 (2026-12-08, stage-4 audit; B2a, B2d, B2e: runbook and instruments).**
> - Environment: node `pc75`, JDK 8 `1.8.0_514`, Maven 3.6.3 **online**. The source is a per-case copy made with
>   `copy-source.sh pc75:%(B)s/src`; there is **no** `mvn install -am` (the 2.6.7 artifacts are already in `~/.m2`, and a
>   case copy must never install into it). `~/hbase-2.6.7` and `$W` are not used.
> - Test code: B2e's method and helper are inserted before the last `}` of `TestAsyncProcess.java` in the copy
>   (harness `TestAsyncProcess-o12-block.java`, `insert-block.py`), with these changes only:
>   1. `CountingController`, a public static nested subclass of `SimpleRequestController`, is set as
>      `hbase.client.request.controller.impl` in place of `SimpleRequestController`. It delegates every decision to the real
>      checker (`super.newChecker()`) and counts the `ReturnCode`s per `newChecker()`, i.e. per submission on the
>      `AT_LEAST_ONE` path. This is the direct evidence that the `END` arm at `SimpleRequestController.java:328` fired, which
>      the filed recorder (rows sent only) cannot give.
>   2. It prints `ENV` (JVM, max heap, GC), `CONF` (the live controller's `maxHeapSizeSubmit`, `maxHeapSizePerRequest`,
>      `maxRowsPerRequest`, read by reflection), one `SUBMIT` line per submission (S, rows, S per server, INCLUDE/SKIP/END
>      counts) and the filed `SUBMITCAP` line plus `checkers` (number of checkers created) and `ms`. Lines go to stdout so
>      that they land in the surefire `-output.txt`. The filed assertions are kept unchanged.
> - Command (from `%(B)s/src`, script `unit-run.sh`): `mvn -B -pl hbase-client test -PrunLargeTests -Dhadoop.profile=3.0
>   -Dtest=TestAsyncProcess#testSubmittedHeapSizeCap -DfailIfNoTests=false`. Pass/fail is read from the surefire counts
>   (`Tests run / Failures / Errors`), not Maven's exit code.
""" % {'B': B}
A2 = """
> **A2 (2026-12-08, stage-4 audit; B2c, B2f: exact values).** Every Put of both layouts has `h` = **10,376** (pre-freeze
> `HCalc`, `run1/hcalc.txt`; a workload input, not a reading), so T = 800·h = **8,300,800**. With k = ceil(C/h) rows per
> full submission (the filed h ≈ 10,250 gave k = 26/103/410):
>
> | C | k | n | every non-last S (= k·h, END = 1) | last S (END = 0) |
> |---|---|---|---|---|
> | 262,144 | 26 | 31 | 269,776 | 20 rows = 207,520 |
> | 1,048,576 | 102 | 8 | 1,058,352 | 86 rows = 892,336 |
> | 4,194,304 | 405 | 2 | 4,202,280 | 395 rows = 4,098,520 |
> | 67,108,864 | — | 1 | — | 800 rows = T = 8,300,800 |
> | 1,048,576, `ALL` | — | 1 | — | T, and no checker is created (`checkers=0`) |
>
> The same n and S hold for the two-server layout (the cap is a sum across servers). **Source-traced nondeterminism:** the
> per-region task counter is decremented in the runnable's `finally` after the last action has woken `waitUntilDone()`
> (`AsyncRequestFutureImpl.java:239-246`), so the next submission can SKIP rows of a still-busy region (default
> `hbase.client.max.perregion.tasks` = 1). SKIPped rows stay in the buffer; because every row has the same h, every
> END-ended submission still takes exactly k rows. A non-last submission could fall below C only if the iterator ran out
> after skips, which would need more than 20 skipped rows in one submission; the SKIP counts are printed. Per-server shares
> are therefore a trace check only (A3).
"""
A3 = """
> **A3 (2026-12-08, stage-4 audit; B2g: verdict rows).** Checked by `analyze.py unit` against A2's exact values. V = verdict
> check; T = trace check, recorded but never deciding the verdict.
>
> | Observation | Verdict |
> |---|---|
> | In all 8 `BufferedMutator` runs (4 values of C × 2 layouts): n as in A2; every non-last S = k·h ∈ [C, C+h) with END = 1; last S = the remainder with END = 0; Σ S = T; n falls as C rises (31 > 8 > 2 > 1) | **Confirmed — caps** |
> | Any S ≥ C + h with C < T; or n and S unchanged across C = 256 KiB … 4 MiB; or no END in a non-last submission | **Refuted — does not cap** |
> | Any other V miss (a non-last S < C, a count off by one) while the `CONF` lines and Σ S = T hold | **Not confirmed** |
> | A `CONF` line without the configured limits or without `CountingController`; Σ S ≠ T; h ≠ 10,376; the test did not run | **Invalid** (fix and rerun the tier) |
>
> Trace checks: (T1) two servers: in every non-last submission both servers get rows and the larger share is ≤
> (ceil(k/2)+3)·h (the cap is a total across servers, not per server); (T2) the `ALL` control: one submission with S = T
> and `checkers=0`. T2 sets the Effect field: if it holds, the effect of a Confirmed unit tier is recorded as `caps only on
> some paths (bypass)`; if the `ALL` path splits at C instead, the bypass claim of A3 (section A) is wrong (a finding) and
> the effect is `caps`. (T3) SKIP counts per submission (the race in A2).
> Noise allowance: none. Every value is an exact integer of the checker's own operand; no heap is measured, so no warm-up
> arm is needed. Real resource: this tier reads the operand only (the summed `Mutation.heapSize()` of the actions handed to
> the RPC layer, as B2d says); the cluster tier measures request bytes.
"""
A4 = """
> **A4 (2026-12-08, stage-4 audit; B3a, B3e: runbook).** On `pc75`:
> - No build: the distribution is a copy of the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` at
>   `%(B)s/hbase` (environment.md §4); `$RUN` = `%(B)s/cluster`, data under `$RUN/data`.
> - `start-hbase.sh`/`stop-hbase.sh` need ssh to localhost, which fails on these nodes: start with `hbase-daemon.sh start`
>   zookeeper, master, regionserver; stop with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`,
>   then wait for the JVM pids themselves (a `ps | awk` on the run folder replaces `jps`).
> - `hbase-env.sh` stays as shipped; `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR`, `HBASE_HEAPSIZE=2g`,
>   `HBASE_MANAGES_ZK=true` and `JAVA_HOME` (JDK 8) are exported in the run shell. `hbase-site.xml` as filed in B3a.
> - Per run, after the daemons are up: `create 'TestTable', 'info0'` in `hbase shell` **before** the PRE reading. PE's
>   `checkTable` reuses an existing table whose family count, split policy and replica count match its options
>   (`PerformanceEvaluation.java:354-380`), so the table creation's meta writes and region-open RPCs fall outside the
>   measured window.
> - PRE is read 15 s after the create and POST 15 s after PE exits (A5). Script: `cluster-run.sh`; order and values as in
>   B3e (K1–K4 = C 1, 4, 16, 64 MiB at B = 32 MiB; K5 = C 64 MiB, B 8 MiB; K6 = the bypass run).
""" % {'B': B}
A5 = """
> **A5 (2026-12-08, stage-4 audit; B3d: observables).** `requestSize_max` is **not** cumulative.
> `MutableHistogram.snapshot` (hbase-hadoop2-compat `MutableHistogram.java:68-82`) takes `HistogramImpl.snapshot()`, which is
> `FastLongHistogram.snapshotAndReset()` (`HistogramImpl.java:81`, `FastLongHistogram.java:312`), and the JMX values are
> refreshed at most about every 10 s (metrics cache). So `_max` is the largest request since the previous refresh, while
> `_num_ops` is cumulative (`histogram.getCount()`). The attribute names are capitalised (`RequestSize_max`). Changes:
> - Primary: poll the IPC bean every 1 s from before PE starts until 15 s after it exits; the reading is the max of
>   `RequestSize_max` over the polls and the POST read (`cluster-run.sh`, `K*.poll`).
> - Added: Δ`PutBatch_num_ops` (bean `sub=Server`). `RSRpcServices` calls `updatePutBatch` once per region per Multi call
>   that holds Puts (`RSRpcServices.java:962`, `:1160-1172`), so with one region it counts the Multi calls. Added:
>   Δ`receivedBytes` (IPC), all request bytes received.
> - `queueSize` is read from the same 1 s polls (it is also a cached snapshot), trace only. `requestSize_99th_percentile` is
>   dropped.
"""
A6 = """
> **A6 (2026-12-08, stage-4 audit; B3f, B3g: exact predictions and verdict rows).** From the pre-freeze `HCalc`
> (`run1/hcalc.txt`): PE's Put has h = **10,384** and one KeyValue of 10,052 bytes, i.e. a cell-block entry of 10,056
> (the codec's 4-byte length). Rows per Multi r: k = ceil(C/h) when k < m, else m = floor(B/h) + 1 (the buffer when it
> first exceeds B goes out whole). Multi calls M = ceil(N/r): the f flushes during `mutate` plus ceil(rest/r) at `close()`
> sum to ceil(N/r). L = C when C < B, else B.
>
> | Run | r | M | V band on the RegionServer's largest request, [0.9 L, L + 2h + 4,096] | source estimate r·[10,056, 10,156] + 4,096 (T) |
> |---|---|---|---|---|
> | K1 C = 1 MiB, B = 32 MiB | 101 | 100 | [943,718, 1,073,440] | [1,015,656, 1,029,852] |
> | K2 C = 4 MiB | 404 | 25 | [3,774,873, 4,219,168] | [4,062,624, 4,107,120] |
> | K3 C = 16 MiB | 1,616 | 7 | [15,099,494, 16,802,080] | [16,250,496, 16,416,192] |
> | K4 C = 64 MiB, B = 32 MiB | 3,232 (buffer) | 4 | [30,198,988, 33,579,296] | [32,500,992, 32,828,288] |
> | K5 C = 64 MiB, B = 8 MiB (positive control) | 808 (buffer) | 13 | [7,549,747, 8,413,472] | [8,125,248, 8,210,144] |
> | K6 C = 1 MiB, `Table.put(3000)` × 3 (bypass) | 3,000 | 3 | T: ≥ 2,900 × 10,056 = 29,162,400 (≈ 28 C) | — |
>
> V checks (decide the verdict): the bands above for K1–K5; K2/K1 and K3/K2 ∈ [3.5, 4.5] and K4/K3 ∈ [1.8, 2.2]; in every
> run `count 'TestTable'` = N (10,000; 9,000 for K6), no exception in PE's output, and Δ`receivedBytes` ≥ N × 10,056.
> T checks (recorded only): the source estimate; Δ`PutBatch_num_ops` ∈ [M, M+2]; Δ`RequestSize_num_ops` ∈ [M, M+20]; polled
> `queueSize` max ≤ the band top (one writer, one call in flight); K6 ≥ 29,162,400.
> **Retained copies:** the banded quantity is one call's request size (`call.getSize()` = the request buffer's
> `buf.limit()`), held once per call on the RegionServer and mirrored by one client request (protobuf plus cell block). No heap
> total is banded, so the write buffer (B, outside this key by design) and memstore copies do not enter.
> **Noise allowance:** heap vs wire −10%% (s/h ≈ 0.973), row granularity +2h, ≤ 100 B of protobuf per action and 4 KB of
> headers per call; counts exact, +2 for any meta batch write in the window.
>
> | Observation | Verdict |
> |---|---|
> | K1–K3 in their bands and ratios ≈ 4 (follows C); K4 in its B band (flattens at B); K5 in its band (control follows B); data checks hold in every run | **Confirmed — caps** (effect `caps only on some paths (bypass)` if K6 ≥ 29,162,400) |
> | K1 ≥ 0.9 × 32 MiB (≈ the buffer at C = 1 MiB); or K2/K1 and K3/K2 < 1.5 (flat); or any K1–K3 above L + 2h + 4,096 while K4 > 4.3 MB | **Refuted — does not cap** |
> | Any other V miss of K1–K5 with valid data (for example below 0.9 L) | **Not confirmed** |
> | K4 and K5 ≤ 4.3 MB (the per-request heap cap was not lifted: the client did not read the site file) or ≈ 2,048 rows per call (row cap); count ≠ N; an exception in PE; a daemon failure | **Invalid** (fix and rerun the tier) |
""".replace('%%', '%')
def ins(s, anchor, text):
    i = s.index(anchor); return s[:i] + text.lstrip('\n') + '\n' + s[i:]
s = ins(s, "**B2b. Knobs.**", A1)
s = ins(s, "**B2g. Readings.**", A2)
s = ins(s, "### B3. Cluster tier", A3)
s = ins(s, "**B3b. Knobs.**", A4)
s = ins(s, "**B3e. Procedure.**", A5)
s = ins(s, "**B4. Risks and cleanup.**", A6)
open(p, 'w').write(s); print("amended", p)
