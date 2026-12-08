# DUMP_WRITE_WATER_MARK — verification solution  <!-- file: cases/DUMP_WRITE_WATER_MARK-run-DUMP_WRITE_WATER_MARK--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`OpenFileCtx.java:379`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L379) — `if (nonSequentialWriteInMemory.get() >= DUMP_WRITE_WATER_MARK)` in `OpenFileCtx.Dumper.run()`. The blocking half of the same mechanism is `OpenFileCtx.waitForDump()` ([`OpenFileCtx.java:278`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L278), 284, 294); the case file is named after the given check (`run`). |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: per open file, the NFS gateway's heap held by out-of-order (non-sequential) WRITE payloads is kept at about `DUMP_WRITE_WATER_MARK` (1 MiB). Once the counter reaches the mark, the RPC thread blocks and the Dumper writes the buffered payloads to the local dump file. The overshoot is limited to the WRITE requests already accepted when the mark was crossed (one per Netty event-loop thread working on the file, each ≤ `nfs.wtmax`). |
| Ground | — |

> Link rule followed: declaration (A1) and check (Entry pointer, A3) are permalinks at the tag.

## A. Constraint trace

**A1. The constraint.**
- Name: `DUMP_WRITE_WATER_MARK` (field of `org.apache.hadoop.hdfs.nfs.nfs3.OpenFileCtx`).
- Kind: a hard-coded constant. It is `private static long`, not `final`, and no configuration key, system property or setter reads or writes it. A grep of the whole tree finds it only in `OpenFileCtx.java`, at lines 73, 278, 284, 294, 379 and 383. No test changes it.
- Declaration: [`OpenFileCtx.java:73`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L73) `private static long DUMP_WRITE_WATER_MARK = 1024 * 1024;` with the comment "Pending writes water mark for dump, 1MB" (line 72).
- `*-default.xml`: none for the mark. It is only mentioned in prose in the `nfs.dump.dir` description, `hadoop-hdfs/src/main/resources/hdfs-default.xml:2281-2289` ("dumped after they are accumulated to exceed certain threshold (e.g., 1MB) in memory"), and in `HdfsNfsGateway.md:121-130`.
- Unit and default: bytes; 1,048,576 (1 MiB).
- How to set it: it cannot be set in production. In a test JVM it can be changed by reflection (`Field.setAccessible(true); setLong(null, v)`), which works because the field is not `final`. In a distribution it can only be changed by rebuilding `hadoop-hdfs-nfs` with a different literal and restarting the gateway.
- Reader: the NFS gateway (`hdfs nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`). The RPC (Netty event-loop) thread reads it in `waitForDump()`, and each open file's `Dumper` daemon thread reads it in `run()`.
- Related keys, which are not the mark:
  - `nfs.dump.dir` (`NfsConfigKeys.java:31-32`, default `/tmp/.hdfs-nfs`) is where the spill goes.
  - `nfs.file.dump` (`NfsConfigKeys.java:29-30`, default `true`) only nulls `RpcProgramNfs3.writeDumpDir` (`RpcProgramNfs3.java:200-215`). See A3 for why it does not cleanly turn dumping off.
  - `nfs.wtmax` (default 1048576, `hdfs-default.xml:2301-2309`) caps one WRITE's payload and therefore the overshoot.
  - `nfs.max.open.files` (default 256, `NfsConfigKeys.java:41-42`) caps how many `OpenFileCtx`, and so how many 1 MiB budgets, can exist.

**A2. What it caps.** Gateway JVM heap: the `byte[]` payloads of WRITE requests whose offset is past the file's current write-back offset (`nextOffset`). These are kept per file in `OpenFileCtx.pendingWrites` while waiting for the missing earlier bytes. The quantity compared with the mark is `OpenFileCtx.nonSequentialWriteInMemory` (an `AtomicLong`, line 179). It is the byte count of `WriteCtx` entries in state `ALLOW_DUMP` whose data is still on heap. The budget is per `OpenFileCtx`, i.e. per open file, not per gateway. The mechanism trades heap for local disk: bytes above the mark go to `<nfs.dump.dir>/<fileId>`, and nothing caps the size of that file.

**A3. Mechanism.**
1. **Payload copy.** `WRITE3Request.deserialize` copies each WRITE's payload into a fresh `byte[count]` (`WRITE3Request.java:41`, `XDR.java:138-143`). `RpcProgramNfs3.write` → `WriteManager.handleWrite` → `OpenFileCtx.receivedNewWrite` → `receivedNewWriteInternal` run synchronously on the Netty worker thread (`WriteManager.java:122-213`, `OpenFileCtx.java:426-468`, `642-684`).
2. **Counting.** `addWritesToCache` (synchronized, `OpenFileCtx.java:515-587`) builds a `WriteCtx`. If `offset == nextOffset` its state is `NO_DUMP`, otherwise `ALLOW_DUMP` (lines 562-563). For `ALLOW_DUMP` it adds `count` to the counter (lines 570-573, `updateNonSequentialWriteInMemory` at 211-220) and puts the entry into `pendingWrites` (line 577).
3. **Blocking the writer.** If the write cannot start write-back (`checkAndStartWrite` returns false because `offset != nextOffset`, lines 623-640, 656-657), the RPC thread calls `waitForDump()` (line 659):
   - It returns at once if dumping is disabled (273-276) or if the counter is below the mark ([`OpenFileCtx.java:278`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L278)).
   - Otherwise it starts the `Dumper` daemon the first time, or `notifyAll()`s it (lines 283-292).
   - It then **blocks in `wait()` while `counter >= DUMP_WRITE_WATER_MARK`** ([`OpenFileCtx.java:294-299`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L294-L299)).
   - Only after that does it send the WRITE reply (lines 673-681). This is back-pressure: the event-loop thread that serves the client's TCP connection does not read further requests until the counter drops.
4. **The given check (the Dumper loop).** `Dumper.run()` loops while `activeState && enabledDump` (line 377). **The given if statement**, [`OpenFileCtx.java:379`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L379), calls `dump()` when the counter is at or above the mark.
   - **True:** `dump()` (lines 306-373):
     - creates `dumpFilePath` with `createNewFile` (lines 308-331) and opens a `RandomAccessFile` reader (334-343);
     - walks `pendingWrites`, largest offset first (comparator, lines 234-238), while the counter is `> 0` (348-350);
     - for each entry calls `WriteCtx.dumpData`, which appends the payload to the dump file, sets `data = null` and the state to `DUMPED`, and returns `count` (`WriteCtx.java:150-183`);
     - subtracts the returned count (`OpenFileCtx.java:358-361`).

     So one dump drains the counter to 0, not just below the mark.
   - **False, or after the dump:** under the `OpenFileCtx` monitor, if the counter is below the mark it `notifyAll()`s the blocked writer and `wait()`s (lines 382-393).
5. **Release paths.**
   - When the missing earlier bytes arrive, write-back (`executeWriteBack` line 1020, `doSingleWrite` 1123-1165) writes each entry to HDFS. Write-back moves a still-`ALLOW_DUMP` entry to `NO_DUMP` and subtracts its count (lines 1152-1156).
   - A `DUMPED` entry is read back into a new `byte[count]` just before it is written (`WriteCtx.loadData`, `WriteCtx.java:229-242`).
   - `cleanup()` (line 1218) deletes the dump file (lines 1262-1272).
   - Expected per-file heap held by `ALLOW_DUMP` payloads: `< DUMP_WRITE_WATER_MARK` between requests. The peak while the mark is being crossed is `≤ DUMP_WRITE_WATER_MARK − 1 + k × nfs.wtmax`, where k is the number of WRITEs to this file processed at once on different Netty worker threads. The workers are a `NioEventLoopGroup(0)`, i.e. Netty's default of 2 × cores (`Nfs3Base.java:65-66`, `SimpleTcpServer.java:68`). One client connection gives k = 1.
6. **Bypasses and overshoots.**
   - (a) **Per-file only.** Total gateway heap for out-of-order data can reach about `nfs.max.open.files × (mark + wtmax)`, around 512 MiB at the defaults.
   - (b) **Uncounted data.** `NO_DUMP` entries (sequential data queued behind a slow write-back to HDFS) and read-back `DUMPED` data are not counted.
   - (c) **Repeated-request race.** A request that is found to repeat a range inside `addWritesToCache` has already been counted (line 572) but is not inserted (575-584). That leaks phantom bytes into the counter, which over-counts and does not under-count.
   - (d) **Failure modes hang instead of letting heap grow.** If dumping fails, `dump()` sets `enabledDump = false` (lines 321, 340, 366): for example `createNewFile` throws because the directory is missing or read-only, or the write throws an `IOException`. If the Dumper dies on a `Throwable` it sets `activeState = false` (403). In either case the Dumper loop exits without lowering the counter. The writer's `while (counter >= mark) wait()` (294-299) never re-checks `enabledDump` or `activeState`, so the RPC thread stays blocked. Its connection stalls instead of buffering more. This is a liveness defect, not a memory leak.
   - (e) **`nfs.file.dump=false` does not cleanly disable dumping.**
     - Files opened through CREATE get the dump path `"null/<fileId>"` (string concatenation at `RpcProgramNfs3.java:1013-1015` with `writeDumpDir == null`). That path is non-null, so `enabledDump` starts `true` (`OpenFileCtx.java:250-251`). The first dump then fails on a relative `null/` directory, unless one exists in the gateway's working directory, and so falls into (d).
     - Files reopened through `WriteManager.handleWrite` read `nfs.dump.dir` directly and ignore `nfs.file.dump` (`WriteManager.java:182-185`).
     - So no configuration in 3.4.2 lets the gateway buffer out-of-order data without this mark.

**A4. Other consumers.** In the gateway:
- `NO_DUMP` pending writes;
- `DUMPED` data reloaded for write-back;
- `DFSOutputStream` packet buffers for each open stream (`hadoop-hdfs-client`);
- Netty receive buffers for frames being decoded;
- the READ path (`nfs.rtmax`);
- the `RpcCallCache` (256 entries, `RpcProgramNfs3.java:217`);
- `OpenFileCtxCache` itself.

On disk, the dump files under `nfs.dump.dir` are not limited by anything in this code. They grow with the out-of-order volume and are deleted only on `cleanup()`, either at stream timeout (`nfs.stream.timeout`, default 10 min) or on error.

**A5. Evidence beyond the source.**
- `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md:121-136`: the dump threshold "(e.g., 1MB)" and dump-directory sizing advice. Mount and daemon steps are at lines 202-227 and 271-282; proxy-user configuration is at 38-60. Published as https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html.
- Tests: `TestWrites#testOOOWrites` (`TestWrites.java:569-640`) drives out-of-order writes in one JVM with `MiniDFSCluster` + `Nfs3`, but its 3 × 32 bytes never reach the mark. `TestOutOfOrderWrite.java` is a wire-level client sketch; its `write()` wrongly uses `NFSPROC3.CREATE` as the procedure (line 80), so it is not usable as is.
- HDFS-7259 is cited in the source comment (`OpenFileCtx.java:97`) for commit handling. No JIRA was consulted for the mark itself.

## B. Verification solution

**B1. Claim under test.** For one open file on the NFS gateway, the heap held by out-of-order WRITE payloads, and the counter `nonSequentialWriteInMemory` that measures it, never exceeds `DUMP_WRITE_WATER_MARK` plus the WRITEs already in flight when it was crossed. Everything above that is spilled to `<nfs.dump.dir>/<fileId>`. Raising the mark raises the held heap and lowers the dump-file size by the same amount. The claim is false if held bytes or retained heap grow past `mark + k·S` (S = WRITE size) while out-of-order data keeps arriving, or if they do not change when the mark changes.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+. Work in a private copy: `rsync -a ~/hadoop-3.4.2/ $RUN/src/`, where `$RUN` is local disk with ≥ 5 GiB free.
- Add one test class `$RUN/src/hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestDumpWaterMark.java`. It must be in package `org.apache.hadoop.hdfs.nfs.nfs3` to reach the package-private `OpenFileCtx`, `WriteCtx`, `RpcProgramNfs3.getWriteManager()`, `WriteManager.getOpenFileCtxCache()` and `OpenFileCtx.getPendingWritesForTest()`.
- Build with `cd $RUN/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- Run with `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestDumpWaterMark`.
- The surefire JVM gets `-Xmx2048m` from `hadoop-project/pom.xml:187`, which is enough.

**B2b. Knobs.** `DUMP_WRITE_WATER_MARK` is set by reflection before each file is created. The Dumper and `waitForDump` read the static on every check, so a new value applies to the next writes.

| Run | mark | S (bytes per WRITE) | N (writes) | Why |
|---|---|---|---|---|
| m256K | 262,144 | 65,536 | 1,024 | below default |
| m1M | 1,048,576 | 65,536 | 1,024 | default |
| m4M | 4,194,304 | 65,536 | 1,024 | above default |
| m16M | 16,777,216 | 65,536 | 1,024 | well above default |
| ovs1M | 1,048,576 | 100,000 | 640 | S does not divide the mark, so the overshoot is visible |
| ctrl | `Long.MAX_VALUE` | 65,536 | 1,024 | positive control: mark never reached, so no dumping |
| (optional) m1M-k4 | 1,048,576 | 65,536 | 1,024 | 4 writer threads on disjoint offsets, to show the k·S overshoot |

**B2c. Workload.**
- Start a `MiniDFSCluster` (1 DataNode) and `Nfs3` in-JVM, as in `TestWrites#testOOOWrites`. Use the same proxy-user settings and ports 0, and set `nfs.dump.dir` to `GenericTestUtils.getTestDir("nfs-dump")`.
- For each run, CREATE a new file. Send N−1 UNSTABLE WRITEs of S bytes at offsets `(N−1)·S, (N−2)·S, …, 1·S`, all past `nextOffset = 0` and therefore `ALLOW_DUMP`. Pause, then send the offset-0 WRITE.
- Arithmetic: m1M has 1,023 × 65,536 = 67,043,328 B out of order, which is 64× the mark. The mark is reached every ⌈mark/S⌉ writes.

Test skeleton (each `@Test(timeout = 600000)` calls `run(name, mark, S, N)`):

```java
static void setMark(long v) throws Exception {
  Field f = OpenFileCtx.class.getDeclaredField("DUMP_WRITE_WATER_MARK");
  f.setAccessible(true); f.setLong(null, v);
}
static long counter(OpenFileCtx c) throws Exception {
  Field f = OpenFileCtx.class.getDeclaredField("nonSequentialWriteInMemory");
  f.setAccessible(true); return ((AtomicLong) f.get(c)).get();
}
static long heldAllowDump(OpenFileCtx c) {            // bytes still on heap in ALLOW_DUMP entries
  long s = 0;
  for (WriteCtx w : c.getPendingWritesForTest().values())
    if (w.getDataState() == WriteCtx.DataState.ALLOW_DUMP) s += w.getCount();
  return s;
}
static long usedHeapAfterGc() {
  for (int i = 0; i < 3; i++) System.gc();
  return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
}
void run(String name, long mark, int S, int N) throws Exception {
  setMark(mark);
  GenericTestUtils.setLogLevel(OpenFileCtx.LOG, org.slf4j.event.Level.DEBUG);
  LogCapturer logs = LogCapturer.captureLogs(OpenFileCtx.LOG);
  FileHandle h = create(name);                          // CREATE3Request as in testOOOWrites
  OpenFileCtx ctx = nfsd.getWriteManager().getOpenFileCtxCache().get(h);
  long base = usedHeapAfterGc(), maxAfter = 0;
  for (int i = N - 1; i >= 1; i--) {
    write(h, (long) i * S, S);                          // nfsd.write(xdr, null channel, xid, sh, addr)
    long c = counter(ctx); maxAfter = Math.max(maxAfter, c);
    assertEquals(c, heldAllowDump(ctx));
  }
  long atPause = counter(ctx);
  long dumpLen = new File(dumpDir, Long.toString(h.getFileId())).length();
  long retained = usedHeapAfterGc() - base;
  long peak = maxOf(logs.getOutput(), "new value: (\\d+)");   // regex over "Update nonSequentialWriteInMemory by .. new value: .."
  System.out.printf("RESULT,%s,%d,%d,%d,%d,%d,%d,%d,%d%n",
      name, mark, S, N, peak, maxAfter, atPause, dumpLen, retained);
  write(h, 0, S);
  waitPendingEmpty(ctx, 120000);                        // as TestWrites#waitWrite
  assertEquals((long) N * S, ctx.getNextOffset());
  logs.stopCapturing();
}
```

`ctrl` sets the mark to `Long.MAX_VALUE`, so the Dumper is never started (line 278 returns). The test JVM then keeps all 64 MiB.

**B2d. Observables and instruments.**
1. `peak`: the largest "new value" in the DEBUG line logged by `updateNonSequentialWriteInMemory` (`OpenFileCtx.java:213-214`). This is the exact counter after each increment, so it records the crossing value that never survives to a write's return.
2. `maxAfter` / `atPause`: the counter via reflection after each WRITE returns.
3. `heldAllowDump`: the sum of `ALLOW_DUMP` counts in `pendingWrites`. This is the bytes actually still referenced and should equal the counter.
4. `dumpLen`: the size of `<nfs.dump.dir>/<fileId>`.
5. `retained`: heap used after GC at the pause, minus the baseline. This is coarse; MiniDFSCluster noise is about ±8 MiB.

Not observable directly: the in-flight `byte[]` of the request currently being processed. The peak in (1) includes it.

**B2e. Procedure.**
1. Copy the tree and add the test class: `rsync -a ~/hadoop-3.4.2/ $RUN/src/`.
2. Run the install command from B2a.
3. `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestDumpWaterMark 2>&1 | tee $RUN/unit.log`.
4. `grep '^RESULT,' $RUN/unit.log` (in the surefire `-output.txt` if redirected) gives one line per run.
5. Check that no stray JVM is left: `jps` shows no `surefirebooter`.

**B2f. Predictions** (written before any run; the deterministic values follow from A3 with k = 1):

| Run | peak (B) | maxAfter (B) | atPause = heldAllowDump (B) | dumpLen at pause (B) | retained Δ heap |
|---|---|---|---|---|---|
| m256K | 262,144 | 196,608 | 196,608 (1023 = 255×4 + 3) | 66,846,720 | ≈ 0 (< 8 MiB) |
| m1M | 1,048,576 | 983,040 | 983,040 (1023 = 63×16 + 15) | 66,060,288 | ≈ 0 (< 8 MiB) |
| m4M | 4,194,304 | 4,128,768 | 4,128,768 (1023 = 15×64 + 63) | 62,914,560 | ≈ 4 MiB |
| m16M | 16,777,216 | 16,711,680 | 16,711,680 (1023 = 3×256 + 255) | 50,331,648 | ≈ 16 MiB |
| ovs1M | 1,100,000 (= 11 × 100,000 > mark) | 1,000,000 | 100,000 (639 = 58×11 + 1) | 63,800,000 | ≈ 0 |
| ctrl | 67,043,328 | 67,043,328 | 67,043,328 | 0 (file absent) | ≈ +64 MiB |
| m1M-k4 (optional) | ≤ 1,048,576 + 3×65,536 = 1,245,184 | < 1,048,576 | < 1,048,576 | ≈ 64 MiB − atPause | ≈ 0 |

In every non-control run: `peak ≤ mark − 1 + k·S`, `maxAfter < mark`, and `dumpLen + atPause = (N−1)·S`. After the offset-0 write, `nextOffset = N·S`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| peak, atPause and dumpLen match the table and scale with the mark; ctrl holds 64 MiB | Claim confirmed: the mark governs the out-of-order heap and moves the excess to disk |
| `peak > mark − 1 + k·S`, or `maxAfter ≥ mark` in any non-control run | Claim wrong: the counter exceeds the mark beyond in-flight data |
| `heldAllowDump ≠ counter` | The counter does not track what is really on heap (e.g. leak path A3 6c); the claim about the operand is wrong |
| retained Δ heap grows with N in m1M (e.g. tens of MiB) while the counter stays < 1 MiB | Memory is held outside the counter. Usage does not follow the constraint even though the operand does. Investigate (A4) |
| Same results for m256K…m16M | The mark does not govern; claim refuted |
| ctrl does not reach ≈ 64 MiB retained or dumpLen ≠ 0 | Workload or instrument broken; nothing confirmed |
| Test times out in a non-control run | The Dumper failed and the writer hung (A3 6d); check the dump dir and the log for "Dump data failed"/"Dumper got Throwable" |

**B2h. Controls.**
- ctrl shows that the workload and the heap instrument move when no cap applies.
- The `dumpLen + atPause = (N−1)·S` identity shows that bytes are moved, not dropped.
- The final `nextOffset = N·S` shows that data integrity is unaffected.
- The ovs1M run separates "counter capped" from "S happens to divide the mark".
- Each run uses a new file and a new `OpenFileCtx`, so earlier runs do not carry over.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host and privileges.** One Linux host with root for `portmap` and the NFS mount (HdfsNfsGateway.md:209-211, 280), and the `nfs-common`/`nfs-utils` client.
- **Build.** JDK 8. In `$RUN/src` (private copy), run `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` and unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop`.
- **Daemons.** Pseudo-distributed NameNode, one DataNode, the NFS gateway (`hdfs --daemon start nfs3`) and Hadoop's `portmap`. Started as root: `hdfs --daemon start portmap`. If the host already runs `rpcbind` on port 111, use the docs' alternative instead (HdfsNfsGateway.md:227): start `nfs3` as root with `HDFS_NFS3_SECURE_USER=$USER` against the system rpcbind, and do not stop host services.
- **JVM options.** In `$RUN/hadoop/etc/hadoop/hadoop-env.sh`, set `export HDFS_NFS3_OPTS="-Xmx1g"` (the control holds about 256 MiB), and `HADOOP_LOG_DIR=$RUN/logs`, `HADOOP_PID_DIR=$RUN/pids`.
- **Configuration (all on local disk under `$RUN`):**
  - `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$RUN/tmp`, `hadoop.proxyuser.$USER.groups=*`, `hadoop.proxyuser.$USER.hosts=*`.
  - `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$RUN/nn`, `dfs.datanode.data.dir=$RUN/dn`, `nfs.dump.dir=$RUN/nfs-dump`. Keep `nfs.wtmax=1048576` and `nfs.stream.timeout=600000`, which must stay longer than the pause.
  - If port 2049 or 4242 is taken on the host, also set `nfs.server.port=12049` and `nfs.mountd.port=14242` and add `port=12049,mountport=14242` to the mount.
  - `log4j.properties`: add `log4j.logger.org.apache.hadoop.hdfs.nfs.nfs3.OpenFileCtx=DEBUG`.
- **Variant builds for the knob.**
  - `rsync -a $RUN/src/ $RUN/src-wm64/`, then `sed -i '73s/1024 \* 1024;/64L * 1024 * 1024;/' $RUN/src-wm64/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java`.
  - Likewise `src-wmctl` with `1L << 40` (1 TiB, which is never reached).
  - Build each with `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am package -DskipTests -Dmaven.javadoc.skip=true`. Keep the resulting `hadoop-hdfs-nfs-3.4.2.jar` under `$RUN/jars/{wm64,wmctl}/`.
  - The gateway jar in the distribution is `$RUN/hadoop/share/hadoop/hdfs/hadoop-hdfs-nfs-3.4.2.jar`; back it up to `$RUN/jars/default/` first.

**B3b. Knobs.** The mark, through which gateway jar is installed. Each change means `hdfs --daemon stop nfs3`, a jar copy and `hdfs --daemon start nfs3`. NN and DN keep running; the mount must be redone after the gateway restarts.

| Run | Jar | mark |
|---|---|---|
| C-default | stock | 1 MiB |
| C-64M | wm64 | 64 MiB |
| C-ctrl | wmctl | 1 TiB (positive control: no dumping) |

**B3c. Workload.**
- **Mount.** `sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync,wsize=65536 localhost:/ /mnt/hdfs-nfs`. The `sync` option makes each `write(2)` go out as one WRITE RPC in program order.
- **HDFS directory.** `hdfs dfs -mkdir /nfs-test && hdfs dfs -chmod 777 /nfs-test`.
- **Writer.** As `$USER` (not root), run `python3 $RUN/ooo.py /mnt/hdfs-nfs/nfs-test/f-<run> 65536 4096 90`. It creates the file, pwrites 64 KiB blocks at offsets 4095·S down to 1·S, sleeps 90 s, then writes offset 0 and closes:
  ```python
  import os, sys, time
  path, S, N, pause = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
  buf = b'\xab' * S
  fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
  for i in range(N - 1, 0, -1):
      os.pwrite(fd, buf, i * S)
  print("OOO-DONE", time.time(), flush=True); time.sleep(pause)
  os.pwrite(fd, buf, 0); os.close(fd); print("DONE", time.time(), flush=True)
  ```
- **Arithmetic.** 4,095 × 65,536 = 268,369,920 B out of order (256× the default mark, 4× the 64 MiB variant). Commits from the client are answered `COMMIT_SPECIAL_SUCCESS` for non-sequential data (`OpenFileCtx.java:875-893` in `checkCommitInternal`), so the client does not stall.
- **Duration.** About 2–5 min per run.
- **Fallback.** If the DEBUG log shows offsets not descending (the client reordered or merged writes), reopen with `os.O_DIRECT` and an `mmap`-allocated, page-aligned buffer.

**B3d. Observables and instruments.**
1. **Counter.** `grep 'Update nonSequentialWriteInMemory' $RUN/logs/hadoop-*-nfs3-*.log` gives the exact value per WRITE. Take its max as the peak and the last value before `OOO-DONE` as `atPause`. `grep 'requested offset='` confirms the arrival order.
2. **Heap.** Get the gateway pid with `jps | grep Nfs3`. Run `jmap -histo:live <pid> | awk '$4=="[B"'` once after mounting (baseline) and once 30 s into the pause, and report the `[B` bytes delta. `jstat -gc <pid> 1000` runs throughout, for trend only.
3. **Disk.** `while sleep 1; do date +%s; du -sb $RUN/nfs-dump; done > $RUN/du-<run>.log`.
4. **RSS.** `grep VmRSS /proc/<pid>/status` at the pause, as a coarse cross-check.

Not observable directly: which `byte[]` belong to `pendingWrites`. The `[B` delta is attributed by subtracting the baseline and comparing across runs.

**B3e. Procedure.**
1. Build and configure as in B3a. Then `hdfs namenode -format -force`, `start-dfs.sh`, `sudo $RUN/hadoop/bin/hdfs --daemon start portmap` (or the rpcbind alternative), `hdfs --daemon start nfs3`, `rpcinfo -p localhost` shows `nfs` and `mountd`, then mount.
2. For each run (C-default, C-64M, C-ctrl):
   1. Install the jar and restart nfs3 (unmount first, remount after).
   2. Take the baseline histogram and start the `du`/`jstat` loops.
   3. Run `ooo.py` with a new file name.
   4. At `OOO-DONE` + 30 s, take the second histogram and read `du`.
   5. After `DONE`, check `hdfs dfs -ls /nfs-test` shows 268,435,456 B. Wait for commit; the length may lag until the stream closes.
   6. Stop the loops.
3. Restore the stock jar.

**B3f. Predictions** (before any run):

| Run | peak counter (log) | atPause counter | dump file at pause (B) | `[B` live delta at pause |
|---|---|---|---|---|
| C-default | 1,048,576 | 983,040 | 267,386,880 (4095 = 255×16 + 15) | ≤ ~4 MiB |
| C-64M | 67,108,864 | 67,043,328 | 201,326,592 (4095 = 3×1024 + 1023) | ≈ 64 MiB (60–72 MiB) |
| C-ctrl | 268,369,920 | 268,369,920 | 0 (no file) | ≈ 256 MiB (250–270 MiB) |

The relation held is: `dump size + atPause = 268,369,920`, and the held heap rises with the mark.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C-default holds ≤ ~4 MiB while about 255 MiB goes to the dump file; C-64M holds about 64 MiB; C-ctrl about 256 MiB | Claim confirmed on a real gateway |
| C-default `[B` delta ≫ 4 MiB (e.g. ≥ 32 MiB) while the counter stays < 1 MiB | Gateway heap is not governed by the mark (other consumers, A4); claim refuted for actual usage |
| peak > 1,048,576 + 65,535 in C-default with one client connection | Overshoot beyond the in-flight request; claim wrong |
| C-default and C-64M look the same | The mark does not govern; refuted |
| C-ctrl does not hold about 256 MiB, or the log shows ascending offsets | Workload did not produce out-of-order data; nothing confirmed (use the O_DIRECT fallback) |
| The writer hangs at a fixed offset and the dump file does not grow | Dump failure (A3 6d), e.g. `nfs.dump.dir` not writable; fix and rerun, and record as a liveness finding |

**B3h. Controls.**
- C-ctrl uses the same workload and the same daemons with the cap effectively removed, and must show heap following the data.
- The baseline histogram on the same pid removes static heap.
- The `du` + counter sum identity shows the spill.
- The HDFS file length after `DONE` shows data was not dropped.
- Using a new file per run avoids `OpenFileCtx` reuse.
- One client connection keeps k = 1.

**B4. Risks and cleanup.**
- **Disk:** the dump directory takes up to 256 MiB per run and HDFS about 256 MiB per file; all of it is under `$RUN` on local disk. Never use the default `/tmp/.hdfs-nfs` or shared storage.
- **Ports:** 111 (portmap), 2049/4242 (or the alternates), 9000/9866/9870. Check them first with `ss -ltnp`. Do not stop host rpcbind or nfsd; use the alternates instead.
- **Cleanup:**
  - `sudo umount /mnt/hdfs-nfs`;
  - `hdfs --daemon stop nfs3`;
  - `sudo $RUN/hadoop/bin/hdfs --daemon stop portmap`;
  - `stop-dfs.sh`;
  - `jps` shows no `Nfs3`, `Portmap`, `NameNode`, `DataNode` or `SecondaryNameNode`;
  - `rm -rf $RUN/nfs-dump $RUN/nn $RUN/dn $RUN/tmp`.
- **Unit tier:** surefire JVMs exit. Remove `$RUN/src/hadoop-hdfs-project/hadoop-hdfs-nfs/target/test-dir`.
- **Hang risk:** if a writer hangs (A3 6d), `umount -f -l` the mount and stop nfs3.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWrites.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/SimpleTcpServer.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java
- hadoop-common-project/hadoop-common/src/test/java/org/apache/hadoop/test/GenericTestUtils.java
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
- hadoop-project/pom.xml (surefire argLine)
- https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html (same content as the markdown above; not fetched separately)

## D. Stage-4 feedback

none yet
