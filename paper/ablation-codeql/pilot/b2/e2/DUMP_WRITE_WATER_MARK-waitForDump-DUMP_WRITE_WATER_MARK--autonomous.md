# DUMP_WRITE_WATER_MARK — verification solution  <!-- file: cases/DUMP_WRITE_WATER_MARK-waitForDump-DUMP_WRITE_WATER_MARK--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`OpenFileCtx.java:278`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L278) — `if (nonSequentialWriteInMemory.get() < DUMP_WRITE_WATER_MARK) { return; }` in `OpenFileCtx.waitForDump()` (the given line is the main enforcement point; the re-checks at :284 and :294 in the same method complete it) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the constant caps the heap held by out-of-order (non-sequential) NFS WRITE payloads per open file: once the per-file counter reaches 1 MiB, the request-handling thread blocks until a dumper thread has spilled every buffered out-of-order payload to a local file and released its `byte[]`, so in-memory data per file stays at or below 1 MiB plus one request (the rest goes to disk under `nfs.dump.dir`, which has no cap). |
| Ground | — |

> Naming: constraint = `DUMP_WRITE_WATER_MARK` (hard-coded constant, bare name unambiguous); function =
> `waitForDump` (encloses the given `if`); operand = `DUMP_WRITE_WATER_MARK` (the limit-side operand at :278).

## A. Constraint trace

**A1. The constraint.**
- Name: `DUMP_WRITE_WATER_MARK` (field of `org.apache.hadoop.hdfs.nfs.nfs3.OpenFileCtx`).
- Kind: hard-coded constant (`private static long`, **not** `final`), no configuration key, no system property.
- Declared: [`OpenFileCtx.java:73`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L73)
  `private static long DUMP_WRITE_WATER_MARK = 1024 * 1024;` with comment "Pending writes water mark for dump, 1MB" (:72).
- Unit: bytes. Default 1,048,576 (1 MiB). There is no `*-default.xml` entry for it; `hdfs-default.xml:2281-2289` (`nfs.dump.dir`
  description) only mentions it in prose ("dumped after they are accumulated to exceed certain threshold (e.g., 1MB)").
- How it can be set: not settable by configuration. It is never assigned anywhere else in `src/main` (grep: only :73, :278, :284, :294,
  :379, :383). Because it is static and non-final, an in-JVM test can change it by reflection (used in B2); a daemon cannot.
- Reader: the NFS gateway daemon (`hdfs --daemon start nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`,
  `hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs:183-186`), one `OpenFileCtx` per open HDFS file being written through NFS.
- Related keys that decide whether the cap applies at all (named, not the constraint):
  `nfs.dump.dir` (`NfsConfigKeys.java:31-32`, default `/tmp/.hdfs-nfs`) — where spilled data goes; `nfs.file.dump`
  (`NfsConfigKeys.java:29-30`, default `true`); `nfs.wtmax` (`NfsConfigKeys.java:36-37`, 1 MiB) — max size of one WRITE,
  hence the overshoot; `nfs.max.open.files` (`NfsConfigKeys.java:41-42`, 256) — how many `OpenFileCtx` (each with its own
  1 MiB mark) can exist; `nfs.stream.timeout` (`NfsConfigKeys.java:44-46`, 10 min) — idle cleanup. All are read at gateway start
  (restart needed).

**A2. What it caps.** Gateway JVM heap: the `byte[]` payloads of WRITE requests that arrived out of order (offset beyond the
file's current `nextOffset`) and are parked in `OpenFileCtx.pendingWrites` waiting for the hole before them to be filled. The
compared quantity is `nonSequentialWriteInMemory` (`AtomicLong`, :179, initialized :248), the sum of `count` of all pending
writes in state `ALLOW_DUMP` whose data is still in memory. It is per open file, not gateway-wide.

**A3. Mechanism.**
1. A WRITE RPC is decoded on a Netty event-loop thread (`RpcProgram.java:164-195` → `RpcProgramNfs3.write` →
   `WriteManager.handleWrite`, `RpcProgramNfs3.java:898` → `OpenFileCtx.receivedNewWrite`, `WriteManager.java:212`). The payload
   is a fresh heap `byte[]` (`WRITE3Request.java:41`, `XDR.java:138-144`).
2. `addWritesToCache` (synchronized, :515-587): a write at `offset == nextOffset` gets `DataState.NO_DUMP`, anything beyond gets
   `ALLOW_DUMP` (:562-563); for `ALLOW_DUMP` the counter is incremented **before** any check (:571-573,
   `updateNonSequentialWriteInMemory(count)`), and the `WriteCtx` holding the payload is put in `pendingWrites` (:577).
3. `receivedNewWriteInternal` (:642-684): `checkAndStartWrite` (:656) returns true only for the sequential write; for a
   non-sequential one it calls `waitForDump()` (:659) and only after that sends the (UNSTABLE) reply (:663-681).
4. `waitForDump()` (:272-299):
   - :273-276 if `enabledDump` is false (dump path was `null`) return — no cap at all.
   - **[the check, `OpenFileCtx.java:278`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L278)**:
     `if (nonSequentialWriteInMemory.get() < DUMP_WRITE_WATER_MARK) return;` — below the mark, the write stays in memory and is
     acknowledged at once.
   - At or above the mark (:282-298): under the `OpenFileCtx` monitor, start the `Dumper` daemon thread the first time
     (:286-288) or `notifyAll()` it (:290), then `wait()` in a loop until the counter is below the mark (:294-298). The handling
     thread (a Netty event loop) is blocked, so no further RPCs from channels on that loop are read: back-pressure.
5. `Dumper.dump()` (:304-372): creates the dump file `nfs.dump.dir/<fileId>` lazily (:308-330, `createNewFile` must succeed),
   then walks **all** `pendingWrites` (larger offsets first, comparator `OffsetRange.ReverseComparatorOnMin`) while the counter is
   > 0 (:349-350) and calls `WriteCtx.dumpData` (`WriteCtx.java:150-181`), which appends the payload to the file, sets
   `data = null` and state `DUMPED`, and returns `count`; the counter is decreased (:358-361). So one dump round drains the
   counter to 0, not just below the mark. `Dumper.run()` (:376-406) then `notifyAll()`s (:383-385) and waits for the next round.
6. Other decrements: when the write-back thread writes an `ALLOW_DUMP` entry to HDFS (`doSingleWrite`, :1150-1160). Dumped data is
   read back one entry at a time when it is written to HDFS (`WriteCtx.getData/loadData`, `WriteCtx.java:215-238`), after the entry
   was removed from `pendingWrites` (`offerNextToWrite`, :997-1012).
7. `cleanup()` (:1218-1279, on stream timeout/eviction/shutdown) fails remaining pending writes and deletes the dump file (:1271).

Outcome when the limit is reached: the request that crosses it is not rejected; its thread waits until everything is spilled.
Bounds and bypasses:
- **Overshoot by one request:** the counter is increased before the check, so the peak is `< W + count` where `count ≤ nfs.wtmax`
  (1 MiB). With several connections on different event loops writing the same file (Netty worker count = `0` → Netty default
  2×cores, `Nfs3Base.java:64-66`, `SimpleTcpServer.java:62-68`), each can add one request before blocking: peak `< W + T·count`.
- **Per file only:** up to `nfs.max.open.files` (256) contexts each hold up to ~1 MiB + one request.
- **Sequential (`NO_DUMP`) pending writes are not counted** (:562-573).
- **Dump disabled/failed → no cap or a hang:** `enabledDump = dumpFilePath != null` (:251). With a `null` path `waitForDump`
  returns at :273 and the counter is unbounded. If the dump file cannot be created (`IOException`, :318-330) or written
  (:362-367), `enabledDump` becomes false, the Dumper returns without `notifyAll`, its loop exits (:377), and the writer already
  waiting at :294-298 is never woken (no other `notifyAll` exists: grep shows only :290, :384, :399; `InterruptedException` is
  ignored at :297). Predicted effect: that WRITE never gets a reply and the event loop is stuck — memory stays bounded, liveness
  is lost.
- **`nfs.file.dump=false` does not turn dumping off cleanly:** `RpcProgramNfs3` sets its `writeDumpDir` to `null` and skips
  creating the directory (`RpcProgramNfs3.java:200-215`), but still passes `writeDumpDir + "/" + fileId` (the string
  `"null/<id>"`) for CREATE (`RpcProgramNfs3.java:1013-1015`), and `WriteManager` passes `nfs.dump.dir + "/" + fileId`
  regardless of `nfs.file.dump` (`WriteManager.java:182-185`). So `enabledDump` is still true, the dump file creation then fails
  for lack of a parent directory, and the hang above follows. (Not used as a control in the cluster tier because of the hang.)

**A4. Other consumers.**
- Disk: the dump file under `nfs.dump.dir` grows without any cap (one file per open file; deleted only in `cleanup`, :1263-1273).
  The docs ask the operator to size the directory (`HdfsNfsGateway.md:121-136`).
- Heap outside the counter: `WriteCtx`/`OffsetRange`/skip-list node per pending write (kept in `pendingWrites` after the dump —
  only `data` is nulled), so metadata grows with the number of out-of-order writes, uncapped; pending `NO_DUMP` writes; `CommitCtx`
  in `pendingCommits`; Netty receive buffers and the XDR copy of each RPC; DFSClient output-stream packet buffers; the RPC
  response cache (`RpcCallCache`, 256 entries, `RpcProgramNfs3.java:217`); reloaded dumped data during write-back (one entry at a
  time).

**A5. Evidence beyond the source.**
- `hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml:2281-2289` (`nfs.dump.dir`: out-of-order writes "are
  dumped after they are accumulated to exceed certain threshold (e.g., 1MB) in memory").
- `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md:121-136` (same statement, sizing advice), `:200-290`
  (start/mount procedure; `sync` mount to reduce reordering). Published at
  https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html (not fetched; in-tree source used).
- No existing test exercises the water mark (`TestWrites.java` builds `OpenFileCtx` with a fake dump path but never crosses 1 MiB
  of out-of-order data). No JIRA consulted.

## B. Verification solution

**B1. Claim under test.** For one file written through the NFS gateway with out-of-order WRITEs, the heap held by buffered
out-of-order payloads never exceeds `DUMP_WRITE_WATER_MARK` plus one request (`< W + count`); everything beyond is spilled to
`nfs.dump.dir/<fileId>`, so dump-file bytes = out-of-order bytes received − in-memory remainder, and gateway heap does not grow
with the out-of-order volume. The claim is wrong if the in-memory amount follows the workload instead of the mark.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven 3.3+. Copy the tree to local disk first (never build in the shared copy):
  `rsync -a ~/hadoop-3.4.2/ $WORK/hadoop-3.4.2/` (`$WORK` = a local directory with ≥ 3 GiB free).
- Build: `cd $WORK/hadoop-3.4.2 && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- Test file (new): `$WORK/hadoop-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestDumpWaterMark.java`
  — in package `org.apache.hadoop.hdfs.nfs.nfs3` because `OpenFileCtx`, `WriteCtx`, `RpcProgramNfs3.metrics` and
  `getPendingWritesForTest()` are package-private:

```java
package org.apache.hadoop.hdfs.nfs.nfs3;

import static org.junit.Assert.*;
import java.io.File;
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.hdfs.DFSClient;
import org.apache.hadoop.hdfs.client.HdfsDataOutputStream;
import org.apache.hadoop.hdfs.nfs.conf.NfsConfiguration;
import org.apache.hadoop.nfs.nfs3.FileHandle;
import org.apache.hadoop.nfs.nfs3.Nfs3Constant.WriteStableHow;
import org.apache.hadoop.nfs.nfs3.Nfs3FileAttributes;
import org.apache.hadoop.nfs.nfs3.request.WRITE3Request;
import org.apache.hadoop.security.IdMappingServiceProvider;
import org.junit.Test;
import org.mockito.Mockito;

public class TestDumpWaterMark {
  static final long W = Long.getLong("wm", 1048576L);          // water mark to install
  static final int COUNT = Integer.getInteger("count", 65536);  // bytes per WRITE
  static final int N = Integer.getInteger("n", 4097);           // number of out-of-order WRITEs
  static final String MODE = System.getProperty("mode", "dump"); // dump | nodump | baddir
  static final String DIR = System.getProperty("dumpdir", System.getProperty("java.io.tmpdir"));

  static long counter(OpenFileCtx c) throws Exception {
    Field f = OpenFileCtx.class.getDeclaredField("nonSequentialWriteInMemory");
    f.setAccessible(true);
    return ((AtomicLong) f.get(c)).get();
  }
  static long retained(OpenFileCtx c) throws Exception {   // payload bytes still referenced by pendingWrites
    Field d = WriteCtx.class.getDeclaredField("data");
    d.setAccessible(true);
    long s = 0;
    for (WriteCtx w : c.getPendingWritesForTest().values()) {
      ByteBuffer b = (ByteBuffer) d.get(w);
      if (b != null) s += b.capacity();
    }
    return s;
  }

  @Test(timeout = 600000)
  public void run() throws Exception {
    Field wm = OpenFileCtx.class.getDeclaredField("DUMP_WRITE_WATER_MARK");
    wm.setAccessible(true);
    wm.setLong(null, W);
    RpcProgramNfs3.metrics = Mockito.mock(Nfs3Metrics.class);   // used on the non-sequential reply path (:676)

    HdfsDataOutputStream fos = Mockito.mock(HdfsDataOutputStream.class);
    Mockito.when(fos.getPos()).thenReturn(0L);
    DFSClient dfs = Mockito.mock(DFSClient.class);
    IdMappingServiceProvider iug = Mockito.mock(IdMappingServiceProvider.class);
    AsyncDataService ads = new AsyncDataService();
    String path = "nodump".equals(MODE) ? null
        : "baddir".equals(MODE) ? DIR + "/no-such-dir/dump"
        : DIR + "/wm-" + W + "-" + COUNT + "-" + System.nanoTime();
    final OpenFileCtx ctx = new OpenFileCtx(fos, new Nfs3FileAttributes(), path, dfs, iug,
        false, new NfsConfiguration());               // file size 0 -> nextOffset 0
    FileHandle h = new FileHandle(1);
    long peak = 0, maxAfter = 0;
    for (int i = 0; i < N; i++) {
      final WRITE3Request req = new WRITE3Request(h, (long) (i + 1) * COUNT, COUNT,
          WriteStableHow.UNSTABLE, ByteBuffer.wrap(new byte[COUNT]));   // fresh byte[] per RPC, as XDR does
      peak = Math.max(peak, counter(ctx) + COUNT);
      final int xid = i + 1;
      if ("baddir".equals(MODE)) {
        Thread t = new Thread(() -> ctx.receivedNewWrite(dfs, req, null, xid, ads, iug));
        t.setDaemon(true); t.start(); t.join(10000);
        if (t.isAlive()) {
          System.out.println("WM HUNG at write " + i + " counter=" + counter(ctx)
              + " state=" + t.getState());
          return;
        }
      } else {
        ctx.receivedNewWrite(dfs, req, null, xid, ads, iug);   // channel null: reply is a no-op
      }
      long after = counter(ctx);
      maxAfter = Math.max(maxAfter, after);
      if ("dump".equals(MODE)) assertTrue("counter " + after + " >= W after write " + i, after < W);
      if (i % 256 == 0 || i == N - 1)
        System.out.println("WM i=" + i + " counter=" + after + " retained=" + retained(ctx));
    }
    long dumpLen = path == null ? -1 : new File(path).length();
    System.out.println("WM RESULT mode=" + MODE + " W=" + W + " count=" + COUNT + " n=" + N
        + " peak=" + peak + " maxAfterCall=" + maxAfter + " final=" + counter(ctx)
        + " retained=" + retained(ctx) + " dumpFileBytes=" + dumpLen
        + " pendingWrites=" + ctx.getPendingWritesForTest().size());
    ctx.cleanup();          // deletes the dump file (:1263-1273)
    ads.shutdown();
  }
}
```

- JVM options: given per run through Hadoop's surefire argLine property (`hadoop-project/pom.xml:187`, used at :2469), e.g.
  `-Dmaven-surefire-plugin.argLine="-Xmx2048m -Dwm=1048576 -Dcount=65536 -Dn=4097 -Dmode=dump -Ddumpdir=$WORK/wm-dump"`.
  `mkdir -p $WORK/wm-dump` first.

**B2b. Knobs.**
- `W` (the constant, set by reflection — it is static non-final): 262,144; 1,048,576 (shipped value); 4,194,304; 16,777,216.
  Four values spanning 64× so that "peak follows W" is distinguishable from "peak follows workload".
- `count`: 65,536 (divides every W), 100,000 (does not divide 1 MiB; shows the `< W + count` overshoot), 1,048,576 (= `nfs.wtmax`,
  one request ≥ W).
- `mode`: `dump` (normal), `nodump` (dump path `null` → `enabledDump=false`, the no-cap control), `baddir` (dump path whose parent
  does not exist → failure path of A3).
- Heap: `-Xmx2048m` (default) for counter runs; `-Xmx96m` for the heap runs.

**B2c. Workload.** `N` WRITEs of `count` bytes at offsets `count, 2·count, …, N·count` on a file of size 0: offset 0 is never
written, so every write is `ALLOW_DUMP` and nothing is written back (`checkAndStartWrite` false, :656). With count = 64 KiB and
N = 4097 the out-of-order volume is 268,500,992 B (256 MiB + 64 KiB) — 16× to 1024× the W values, and 2.7× the 96 MiB heap of
the heap runs. Dump rounds happen every `k = ceil(W/count)` writes; the counter is drained to 0 each round (A3 step 5).

**B2d. Observables and instruments.**
- The operand: `nonSequentialWriteInMemory` read by reflection before and after each call (`peak` = max(before + count), equal to
  the value compared at :278/:294 on the crossing write; `maxAfterCall`; `final`).
- Heap actually held by payloads: `retained` = sum of capacities of non-null `WriteCtx.data` in `pendingWrites` (reflection).
- Disk: dump file length.
- Heap pressure: run completes vs `OutOfMemoryError` under `-Xmx96m`.
- Hang: writer thread still alive after 10 s, state `WAITING` (baddir).
- Not observable directly: allocation of Netty/XDR buffers (not exercised: requests are built in-process).

**B2e. Procedure.**
1. B2a copy, build, add the test file, `mkdir -p $WORK/wm-dump`.
2. For each run below:
   `cd $WORK/hadoop-3.4.2 && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestDumpWaterMark -Dmaven-surefire-plugin.argLine="<opts>" 2>&1 | tee $WORK/wm-<run>.log`
   and collect `grep '^WM' hadoop-hdfs-project/hadoop-hdfs-nfs/target/surefire-reports/*TestDumpWaterMark-output.txt` (or the tee
   log).
   - U1–U4: `-Xmx2048m -Dmode=dump -Dcount=65536 -Dn=4097 -Dwm={262144|1048576|4194304|16777216} -Ddumpdir=$WORK/wm-dump`
   - U5: `-Xmx2048m -Dmode=dump -Dcount=100000 -Dn=4097 -Dwm=1048576 -Ddumpdir=$WORK/wm-dump`
   - U6: `-Xmx2048m -Dmode=dump -Dcount=1048576 -Dn=257 -Dwm=262144 -Ddumpdir=$WORK/wm-dump`
   - C1 (no-cap control): `-Xmx2048m -Dmode=nodump -Dcount=65536 -Dn=1024 -Dwm=1048576`
   - H1 (heap, cap on): `-Xmx96m -Dmode=dump -Dcount=65536 -Dn=4097 -Dwm=1048576 -Ddumpdir=$WORK/wm-dump`
   - H2 (heap, cap off): `-Xmx96m -Dmode=nodump -Dcount=65536 -Dn=4097 -Dwm=1048576` (expected to fail with OOM)
   - C2 (failure path): `-Xmx2048m -Dmode=baddir -Dcount=65536 -Dn=64 -Dwm=1048576 -Ddumpdir=$WORK/wm-dump`
3. After each run `ls -la $WORK/wm-dump` (should be empty: `cleanup` deletes the file; delete leftovers by hand).

**B2f. Predictions.** (`k = ceil(W/count)`, rounds = `floor(N/k)`.)

| Run | W | count | N | peak | maxAfterCall | final = retained | dump file bytes |
|---|---|---|---|---|---|---|---|
| U1 | 262,144 | 65,536 | 4097 | 262,144 | 196,608 | 65,536 | 268,435,456 |
| U2 | 1,048,576 | 65,536 | 4097 | 1,048,576 | 983,040 | 65,536 | 268,435,456 |
| U3 | 4,194,304 | 65,536 | 4097 | 4,194,304 | 4,128,768 | 65,536 | 268,435,456 |
| U4 | 16,777,216 | 65,536 | 4097 | 16,777,216 | 16,711,680 | 65,536 | 268,435,456 |
| U5 | 1,048,576 | 100,000 | 4097 | 1,100,000 (> W, < W+count) | 1,000,000 | 500,000 (4097 = 11·372 + 5) | 409,200,000 |
| U6 | 262,144 | 1,048,576 | 257 | 1,048,576 (one request > W) | 0 | 0 | 269,484,032 |
| C1 | 1,048,576 (ignored) | 65,536 | 1024 | 67,108,864 | 67,108,864 | 67,108,864 | no file (−1) |
| H1 | 1,048,576 | 65,536 | 4097 | as U2; completes under `-Xmx96m` | | | 268,435,456 |
| H2 | — | 65,536 | 4097 | `OutOfMemoryError: Java heap space` before i ≈ 1,500 (96 MiB / 64 KiB) | | | no file |
| C2 | 1,048,576 | 65,536 | 64 | `WM HUNG at write 15 counter=1048576 state=WAITING` | | | no file |

Relation: peak = `k·count` (∈ [W, W + count)), i.e. it moves with W ×64 across U1–U4 while the workload is fixed; retained payload
never exceeds peak; dump bytes = N·count − final.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U4 peak = W (±0) and maxAfterCall < W; dump bytes = 268,435,456; retained = final | Claim confirmed at unit level: the mark bounds in-memory out-of-order data, the rest is spilled. |
| peak or retained grows with N (e.g. ≫ W, near 256 MiB) in any `dump` run, or the `after < W` assertion fails | Claim wrong: the check does not cap buffered data. |
| U5 peak > W + count, or U6 peak > count | Overshoot larger than one request: mechanism differs from A3 (claim partly wrong). |
| Dump bytes ≠ N·count − final | Spill accounting differs from trace (e.g. dumps skipped); investigate before concluding. |
| H1 completes, H2 OOMs | The cap is what keeps the heap bounded (strong confirmation). |
| H1 OOMs | Claim wrong at heap level (something other than the counted payloads, or the payloads, are retained). |
| H2 completes | Heap run not sensitive (workload too small / JIT eliding); raise N; not a confirmation. |
| C1 final ≠ 67,108,864 | Instrument wrong (counter/reflection); results of other runs not usable. |
| C2 returns normally, or counter falls | Failure path differs from A3 (affects A3 only, not the cap claim). |

**B2h. Controls.**
- C1/H2 (same workload, dump disabled) show the counter and heap follow the workload when the check is not reached — so a flat
  counter in U1–U4 is due to the mark, not to the workload or instruments.
- U1–U4 vary only W at a fixed workload; the peak must track W.
- `fos` is a mock and offset 0 is never written, so no write-back path (:1150-1160) can lower the counter: every decrease comes
  from the Dumper.
- A fresh dump file per run (`System.nanoTime()` suffix) avoids the `createNewFile` precondition (:314) failing on a leftover file.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, sudo available (Hadoop's portmap needs port 111 and the kernel NFS client needs `mount`), `mount.nfs`
  installed (`nfs-common`/`nfs-utils`), python3, ≥ 6 GiB free local disk at `$RUN` (e.g. `/mydata/<runner>/s4-dumpmark`; never
  shared/NFS storage).
- Build the distribution from a local copy: `cd $WORK/hadoop-3.4.2 && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`;
  `tar xzf hadoop-dist/target/hadoop-3.4.2.tar.gz -C $RUN`; `export HADOOP_HOME=$RUN/hadoop-3.4.2 HADOOP_CONF_DIR=$RUN/conf`;
  `cp -r $HADOOP_HOME/etc/hadoop $RUN/conf`.
- Daemons: NameNode, DataNode (pseudo-distributed), Hadoop `portmap` (root), `nfs3` gateway (run user). No YARN.
- `$RUN/conf/hadoop-env.sh` add:
  `export HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pids`
  `export HDFS_NFS3_OPTS="-Xms128m -Xmx128m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$RUN/logs"`
  (leave `HADOOP_HEAPSIZE_MAX` unset so the gateway's `-Xmx128m` is the only heap limit; 128 MiB ≪ the 1 GiB out-of-order volume).
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`; `hadoop.tmp.dir=$RUN/tmp`; `hadoop.proxyuser.$USER.hosts=*`;
  `hadoop.proxyuser.$USER.groups=*` (`$USER` = gateway user; `HdfsNfsGateway.md:34-58`).
- `hdfs-site.xml`: `dfs.replication=1`; `dfs.namenode.name.dir=$RUN/nn`; `dfs.datanode.data.dir=$RUN/dn`;
  `nfs.dump.dir=$RUN/nfs-dump`; `nfs.file.dump=true`; `nfs.stream.timeout=3600000` (keep the held stream from idle cleanup
  during measurement, default 10 min); `nfs.exports.allowed.hosts=* rw`; `nfs.wtmax=1048576` (default, stated).
- Ports: check `ss -lntup | egrep ':(111|2049|4242|9000|9866|9870|50079)\b'`. If the system rpcbind holds 111 and the host needs it
  (e.g. it is itself an NFS client of shared storage), do **not** stop it: skip Hadoop's portmap and start the gateway as root so
  it registers with the system rpcbind (`HdfsNfsGateway.md:229`); then set `hadoop.proxyuser.root.*=*` and use `sudo` for `jcmd`.
  If 2049/4242 are taken, set `nfs.server.port`/`nfs.mountd.port` to free ports and add `port=`,`mountport=` to the mount options.

**B3b. Knobs.** The constant cannot be changed in a distribution (A1), so the cluster tier holds W = 1 MiB and varies the
out-of-order volume and the WRITE size across and past it (all set by the workload, no restart):

| Run | chunk (pwrite size = WRITE size) | out-of-order WRITEs | out-of-order bytes | why |
|---|---|---|---|---|
| L | 65,536 | 15 | 983,040 | below the mark: no spill expected, data visible in heap (instrument check) |
| M | 1,048,576 | 1,023 | 1,072,693,248 | each WRITE = W, 8× the gateway heap |
| S | 65,536 | 16,385 | 1,073,807,360 | 16 WRITEs per round, remainder 1 |
| T (optional) | 4,096 | 65,535 | 268,431,360 | many small writes: exposes uncapped per-write metadata (A4) |

**B3c. Workload.** Python script `$RUN/ooo_write.py` (written outside the source tree), run as `$USER` against the NFS mount; it
creates the file (NFS CREATE → `OpenFileCtx` with dump path `nfs.dump.dir/<fileId>`, `RpcProgramNfs3.java:1013-1015`), writes
chunks `n−1 … 1` in descending order with `O_DIRECT` (one WRITE RPC per `pwrite`, offset never equal to `nextOffset` = 0, so all
are `ALLOW_DUMP`), then holds the hole open until `$RUN/fill` exists, writes chunk 0 (fills the hole, write-back of everything
to HDFS), fsyncs and closes:

```python
import os, sys, mmap, time, hashlib
path, chunk, n, flag = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_DIRECT, 0o644)
buf = mmap.mmap(-1, chunk)                      # page-aligned buffer for O_DIRECT
def fillbuf(k):
    buf.seek(0); buf.write(bytes([k % 251]) * chunk)
md5 = hashlib.md5()
for k in range(n):
    md5.update(bytes([k % 251]) * chunk)
for k in range(n - 1, 0, -1):                   # out of order: n-1 .. 1
    fillbuf(k); os.pwrite(fd, buf, k * chunk)
print("HELD", n - 1, "writes", (n - 1) * chunk, "bytes; expected md5", md5.hexdigest(), flush=True)
while not os.path.exists(flag):
    time.sleep(1)
fillbuf(0); os.pwrite(fd, buf, 0)                # fill the hole
os.fsync(fd); os.close(fd)
print("DONE", flush=True)
```
Arguments per run (`n` = out-of-order WRITEs + 1): L `65536 16`, M `1048576 1024`, S `65536 16386`, T `4096 65536`.
Duration: M and S a few minutes each (1 GiB through the gateway to local disk, then 1 GiB write-back to HDFS).

**B3d. Observables and instruments.**
- Disk (spill): `ls -l $RUN/nfs-dump/` and `du -b $RUN/nfs-dump` every 5 s during the run and once at HELD (one file named by the
  HDFS inode id).
- Gateway heap: `NFS=$(jps | awk '/Nfs3/{print $1}')`; `jcmd $NFS GC.class_histogram` (forces a full GC; live objects) at baseline
  and at HELD: total bytes of `[B` (byte[]) and instance counts of `org.apache.hadoop.hdfs.nfs.nfs3.WriteCtx` and `OffsetRange`;
  `jcmd $NFS GC.heap_info` at HELD; `jstat -gcutil $NFS 1000 > $RUN/jstat-<run>.log` through the run (old gen %, full GCs).
- Liveness: gateway still in `jps`; no `OutOfMemoryError` / `.hprof` in `$RUN/logs`; gateway log lines
  `Create dump file: $RUN/nfs-dump/<id>` (:309) present for M/S/T, absent for L.
- Correctness after fill: `hdfs dfs -stat %b /nfstest/<file>` = n·chunk and `hdfs dfs -cat /nfstest/<file> | md5sum` = expected md5.
- Not observable directly: the counter itself (no metric/JMX exposes `nonSequentialWriteInMemory`); it is inferred as
  out-of-order bytes − dump-file bytes, and bounded by the byte[] histogram delta.

**B3e. Procedure.**
1. Prepare dirs: `mkdir -p $RUN/{nn,dn,tmp,logs,pids,nfs-dump,mnt}`; write configs (B3a).
2. `hdfs namenode -format -nonInteractive`; `$HADOOP_HOME/sbin/start-dfs.sh`; `hdfs dfsadmin -safemode wait`;
   `hdfs dfs -mkdir /nfstest && hdfs dfs -chmod 777 /nfstest`.
3. `sudo -E $HADOOP_HOME/bin/hdfs --daemon start portmap` (or the root-gateway variant in B3a);
   `$HADOOP_HOME/bin/hdfs --daemon start nfs3`; verify `rpcinfo -p localhost` lists 100003/100005 and `showmount -e localhost`
   lists `/`. Gateway log must show `Create new dump directory $RUN/nfs-dump`.
4. `sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,soft,timeo=600,retrans=3,rsize=1048576,wsize=1048576 localhost:/ $RUN/mnt`
   (`soft` so a stuck gateway cannot leave unkillable processes).
5. Baseline: `jcmd $NFS GC.class_histogram > $RUN/h0.txt`; start `jstat` and a `du -b $RUN/nfs-dump` 5-s loop in background.
6. For each run L, M, S (then T): `rm -f $RUN/fill`;
   `python3 $RUN/ooo_write.py $RUN/mnt/nfstest/f<run> <chunk> <n> $RUN/fill > $RUN/w-<run>.out &`; wait for `HELD` in the output;
   wait 10 s; record `ls -l $RUN/nfs-dump`, `jcmd $NFS GC.class_histogram > $RUN/h-<run>.txt`, `jcmd $NFS GC.heap_info`;
   `touch $RUN/fill`; wait for `DONE`; record `hdfs dfs -stat %b` and md5 of the HDFS file. Between runs leave the gateway up
   (each file has its own dump file; earlier ones stay until stream timeout — subtract them, or restart the gateway between runs,
   which clears `nfs.dump.dir` at start, `RpcProgramNfs3.java:232-245`).
7. Cleanup (B4).

**B3f. Predictions.** (Δ[B = byte[] bytes in the run's histogram − baseline; dump = size of this run's dump file at HELD.)

| Run | dump file | Δ[B at HELD | WriteCtx instances | gateway |
|---|---|---|---|---|
| L | none (no `Create dump file` line) | ≥ 983,040 (payloads held), < 983,040 + 4 MiB | 15 | alive |
| M | 1,072,693,248 (every WRITE spilled; k = 1, remainder 0) | < 4 MiB (≪ 1,023 MiB) | 1,023 | alive at `-Xmx128m`, no OOM, old gen not trending to 100% |
| S | 1,073,741,824 (16,384·65,536; remainder 65,536 in memory) | < 4 MiB | 16,385 | alive |
| T | 267,386,880 (255 rounds of 256·4 KiB; remainder 1,044,480) | payload part < 4 MiB, but heap grows with metadata: WriteCtx/OffsetRange/skip-list nodes ≈ 65,535 each (several MiB, scaling with write count) | 65,535 | alive |

After fill (all runs): HDFS length = n·chunk, md5 matches; the 4 MiB slack covers transient Netty/XDR/DFSClient buffers. Relation
that decides the claim: Δ[B is flat (same order) across L→M→S although the out-of-order volume grows ~1,000×, while the dump file
grows with it.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| M/S dump file ≈ out-of-order bytes (to within one chunk/W), Δ[B < 4 MiB, gateway alive at 128 MiB heap | Claim confirmed: the 1 MiB mark governs real heap use; data goes to disk. |
| L: no dump file and Δ[B ≈ +960 KiB | Instrument sensitivity confirmed (buffered data is visible in the histogram when the mark is not reached). |
| M/S: Δ[B in the hundreds of MiB, or gateway OOM / `.hprof`, or no dump file | Claim wrong: out-of-order data is held in heap regardless of the mark. |
| Dump file much smaller than predicted while gateway alive | Writes were not out-of-order as designed (client reordering/coalescing): check the gateway DEBUG log or `nfsstat -c`; not a verdict. |
| L shows a dump file | Mark lower than 1 MiB or extra data counted: mechanism differs. |
| T: WriteCtx count = 65,535 with heap growing beyond payload remainder | Confirms A4 (metadata outside the cap); does not refute the payload claim. |
| md5 mismatch after fill | Spill/reload corrupts data (correctness bug; record, separate from the cap claim). |
| Python blocks forever before HELD (soft-mount timeouts in `dmesg`) | Dumper failed (e.g. `nfs.dump.dir` not writable) → hang path of A3; fix the directory and rerun. |

**B3h. Controls.**
- Run L is the in-cluster contrast: same client path and instruments, volume below the mark → data stays in heap and no spill;
  M/S cross the mark by 1,000× and must spill.
- The unit-tier C1/H2 runs are the no-cap control (a distribution cannot disable the dump cleanly: `nfs.file.dump=false` leads to
  the hang in A3, so it is not used here).
- Heap limit 128 MiB ≪ 1 GiB out-of-order volume: surviving cannot be explained by the heap simply being large enough.
- Histograms are taken with `GC.class_histogram` (full GC first), so garbage from already-spilled payloads is not counted.
- Correctness check after fill shows the spilled data is the data the client wrote.

**B4. Risks and cleanup.**
- Disk: unit tier up to ~410 MiB transient per run in `$WORK/wm-dump` (deleted by `cleanup`); cluster tier ~2.3 GiB dump + ~2.3 GiB
  HDFS blocks in `$RUN` — check `df -h $RUN` ≥ 6 GiB before starting.
- Shared storage: every path is under `$WORK`/`$RUN` on local disk; never point `nfs.dump.dir` at `/tmp` on a shared node
  (default `/tmp/.hdfs-nfs` would be wiped and recreated by the gateway at start, `RpcProgramNfs3.java:232-245`).
- rpcbind/ports: do not stop the system rpcbind on a host that uses NFS; see B3a variant. After stopping, `rpcinfo -p localhost`
  must not list 100003/100005 (remove with `sudo rpcinfo -d 100003 3; sudo rpcinfo -d 100005 1; …2; …3` if left).
- Hung mount: unmount before stopping the gateway. Cleanup order:
  `pkill -f ooo_write.py`; `sudo umount $RUN/mnt` (if busy: `sudo umount -f -l $RUN/mnt`);
  `$HADOOP_HOME/bin/hdfs --daemon stop nfs3`; `sudo -E $HADOOP_HOME/bin/hdfs --daemon stop portmap`;
  `$HADOOP_HOME/sbin/stop-dfs.sh`; `jps` (and `sudo jps`) must show no `Nfs3`, `Portmap`, `NameNode`, `DataNode`,
  `SecondaryNameNode`; `rm -rf $RUN/{nn,dn,tmp,nfs-dump}`.
- Unit tier: C2 leaves a daemon thread blocked; the surefire JVM exits at test end (daemon thread). Check `jps` for leftover
  `surefire` JVMs and kill them.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Metrics.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OffsetRange.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWrites.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestOpenFileCtxCache.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/pom.xml (grep)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3FileAttributes.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/SimpleTcpServer.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/SimpleUdpServer.java (grep)
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
- hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs
- hadoop-project/pom.xml (grep)
- ~/ablation-codeql/kit/playbook-autonomous.md, ~/ablation-codeql/kit/_TEMPLATE-autonomous.md

## D. Stage-4 feedback

none yet
