# hbase.server.keyvalue.maxsize — verification solution  <!-- file: cases/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HRegion.java:4109`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4109): `if (newCellSize > region.maxCellSize)`, inside `MutationBatchOperation.reckonDeltasByStore` (the merged-cell check for Append/Increment) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The check rejects (with `DoNotRetryIOException`) any Append/Increment whose merged result cell is larger than `hbase.server.keyvalue.maxsize`, before the cell reaches WAL or memstore. So repeated appends cannot grow a stored cell past the limit, and the limit caps the heap and disk bytes of any single cell. It is a per-cell cap only: it does not bound total memstore, WAL or HFile bytes. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.server.keyvalue.maxsize` (exact key, no placeholder).
- **Kind:** configuration key (server side).
- **Declared:** [`HRegion.java:245-247`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L245-L247):
  `HBASE_MAX_CELL_SIZE_KEY = ConfigKey.LONG("hbase.server.keyvalue.maxsize")`,
  `DEFAULT_MAX_CELL_SIZE = 10485760`.
- **Default entry:** `hbase-common/src/main/resources/hbase-default.xml:590-598`, value `10485760`. The doc text says "A value of 0 or less disables the check ... a safety setting to protect the server from OOM situations."
- **Unit:** bytes. The value is compared with `PrivateCellUtil.estimatedSerializedSizeOf(cell)`, which is KeyValue serialized length + 4 (see A2).
- **Default and how it is derived:** the Java constant and the `hbase-default.xml` value are the same (10 MiB). At runtime `HBaseConfiguration.create()` loads `hbase-default.xml`, so the XML value is what `conf.getLong` normally returns. The constant is used only if the key is missing from every resource. Because the two match, which one wins makes no difference.
- **Field and read site:** stored in the `final long maxCellSize` field (`HRegion.java:415`). It is read once, in the HRegion constructor: `this.maxCellSize = conf.getLong(HBASE_MAX_CELL_SIZE_KEY, DEFAULT_MAX_CELL_SIZE)` (`HRegion.java:908`).
  - Here `conf` is `new CompoundConfiguration().add(confParam).addBytesMap(htd.getValues())` (`HRegion.java:795`). A **table-descriptor value overrides the site configuration**.
  - Column-family `CONFIGURATION` is **not** in this compound configuration, so a CF-level setting has no effect.
- **How to set it:**
  - (a) In `hbase-site.xml` on the RegionServer. This needs a region reopen, in practice an RS restart.
  - (b) Per table, as a table attribute. In the shell: `create 't', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => 'N'}` or `alter 't', CONFIGURATION => {...}`; `set_descriptor_config` → `HTableDescriptor.setConfiguration` → `setValue` (`hbase-shell/src/main/ruby/hbase/admin.rb:1379-1385`, `hbase-client/.../HTableDescriptor.java:905-907`). In Java: `TableDescriptorBuilder.setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, ...)` (as in `FromClientSideTest5.java:1119`). `alter` reopens the table's regions, so the change applies online.
  - `update_config` / `update_all_config` does **not** change it. The field is final, and `HRegion.onConfigurationChange` (`HRegion.java:8527-8540`) does not touch it.
- **Process that reads it:** the RegionServer (each HRegion instance).
- **Related, separate keys:** the client-side `hbase.client.keyvalue.maxsize` (`ConnectionConfiguration.java:48-49,155`, checked in `ConnectionUtils.validateMutation`, `ConnectionUtils.java:517-537`) checks only the cells the client sends, that is the append *delta*, never the merged cell.

**A2. What it caps.**
- **Quantity compared:** the size of a single result cell produced by an Append (old value concatenated with the delta) or an Increment (8-byte value plus carried-forward tags). The value compared is `PrivateCellUtil.estimatedSerializedSizeOf(newCell) = cell.getSerializedSize() + 4` (`PrivateCellUtil.java:2749-2751`).
  - The serialized size is `8 + (12 + rowLen + famLen + qualLen) + valueLen` without tags (`KeyValue.java:125-141,152-175`, `ExtendedCell.java:84-87`, `KeyValueUtil.java:52-57`).
  - So for row `r`, family `f`, qualifier `q` (one byte each) and no tags, the compared size is **`valueLen + 27`**.
- **Resources:** this cell is what goes to the WAL edit, the memstore (RS heap or MSLAB chunk), the HFile on `hbase.rootdir` after flush, and the block cache and RPC response heap when it is read back. A cell cannot be split across blocks, results or regions, so its size is the floor for those per-read allocations.
- **What it does not cap:** the limit bounds the **largest single cell**. It does not bound the aggregate memstore, WAL or disk bytes.

**A3. Mechanism.**
1. An Append or Increment reaches the RS. `RSRpcServices.append`/`increment` (`RSRpcServices.java:750-753, 773-776`) and the multi/atomic paths (`:687,701,709,1062,3088,3104,3123`) call `checkCellSizeLimit` (`RSRpcServices.java:967-980`). That method checks only the **cells carried in the request** (the delta).
2. `HRegion.append` (`HRegion.java:7893-7905`) runs `mutate` → `batchMutate` → `MutationBatchOperation.prepareMiniBatchOperations` (`HRegion.java:3867ff`). That calls `reckonDeltas` (`HRegion.java:3918`, `4007-4030`), which calls `reckonDeltasByStore` per family (`HRegion.java:4044`).
3. `reckonDeltasByStore` reads the current value under the row lock with a RegionScanner (`HRegion.java:4071-4074`). It then builds the merged cell. For Append that is a new `byte[old + delta]` holding old‖delta (`HRegion.java:4098-4104`); for Increment it is `Bytes.toBytes(sum)` (`:4093-4097`). `reckonDelta` (`:4130-4153`) carries forward the tags.
4. The check:
   - `if (region.maxCellSize > 0)` (`HRegion.java:4107`), then `newCellSize = PrivateCellUtil.estimatedSerializedSizeOf(newCell)` (`:4108`), then **[`if (newCellSize > region.maxCellSize)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4109)**.
   - When the size is over the limit, it logs at DEBUG `"Cell with size N exceeds limit of L bytes in region ..."` and throws `DoNotRetryIOException` (`:4110-4113`). The exception escapes `prepareMiniBatchOperations`, so the mutation writes nothing to the WAL or the memstore. The client gets the exception and does not retry.
   - When the size is within the limit, the cell is added to `cellPairs` (`:4116`) and is applied to the WAL and memstore later.
   - A limit of `<= 0` disables the check (`:4107`). HBASE-24401 fixed the earlier behaviour, where 0 rejected every append.

Overshoot and bypass paths:
- **Transient heap before the check.** The merged `byte[old+delta]` is allocated *before* the comparison (`:4100`), so a rejected append still allocates it once. This is bounded by about 2×L, because the old cell is at most L and the delta is at most L via step 1.
- **Coprocessors after the check.** `postAppendBeforeWAL` / `postIncrementBeforeWAL` run *after* the check (`HRegion.java:4122-4127`) and may replace the cell with a larger one that is not checked.
- **Puts and deletes are not checked in HRegion.** Puts, deletes and in-process callers that call `HRegion.put/batchMutate` directly (coprocessors, region-local code) bypass the cell-size check entirely. Only `RSRpcServices.checkCellSizeLimit` checks Puts.
- **Other paths that skip the check:** bulk-loaded HFiles, WAL replay and replication sinks writing pre-built cells (replication sink goes through the client and RPC, so it is subject only to step 1).
- **No retroactive effect.** Lowering the limit does not shrink cells already stored. It only makes the next append to them fail.
- **Increment growth.** Increment values are fixed at 8 bytes. They can grow only through carried-forward tags (`TagUtil.carryForwardTags`, `HRegion.java:4134-4136`).

**A4. Other consumers.**
- **Memstore.** It holds every version written since the last flush. With `n` appends to one cell, memstore data is Σ(cell sizes), which is quadratic in `n` and limited only by `hbase.hregion.memstore.flush.size`, the blocking multiplier and the global memstore limit, not by this key.
- **WAL.** It receives every appended version, Σ over all appends. Size is governed by WAL roll and archive settings.
- **HFiles.** They hold up to VERSIONS cells per column, and arbitrarily many columns or rows per region.
- **Block cache and scanner results.** Governed by their own limits (`hbase.client.scanner.max.result.size`, block cache size).
- **Puts.** Single-cell Put size is limited by the RPC-layer check on the same key (`RSRpcServices.java:967`), plus `hbase.client.keyvalue.maxsize` and `hbase.ipc.max.request.size`.

**A5. Evidence beyond the source.**
- HBASE-22274, "Cell size limit check on append should consider cell's previous size": https://issues.apache.org/jira/browse/HBASE-22274. It introduced this merged-cell check in `reckonDeltas` (fixed in 2.1.5/2.2.0/2.3.0).
- HBASE-24401, "Cell size limit check on append should consider 0 or less value to disable the check": https://issues.apache.org/jira/browse/HBASE-24401. It added the `> 0` guard.
- Test `hbase-server/src/test/java/org/apache/hadoop/hbase/client/FromClientSideTest5.java:1116-1161` (`testCellSizeLimit`, `testCellSizeNoLimit`). With a 10 KiB limit, a 9 KiB put plus a 2 KiB append fails. With the limit at 0, the same pattern succeeds.
- `hbase-default.xml:590-598` description.

## B. Verification solution

**B1. Claim under test.** With `hbase.server.keyvalue.maxsize = L > 0`, repeated Appends of a delta `d` to one cell succeed exactly while `valueLen + 27 ≤ L` (row/family/qualifier of 1 byte each, no tags). The first Append that would make it larger fails with `DoNotRetryIOException` from the HRegion check, and the stored cell (in memstore and, after flush, in the HFile) never exceeds `L − 27` value bytes. With `L ≤ 0`, the same workload grows the cell without bound. The claim is wrong if a stored cell's value ever exceeds `L − 27`, if appends fail earlier than predicted, or if the cap does not move with `L`.

### B2. Unit tier

**B2a. Environment and build.**
- Software: JDK 8, Maven ≥ 3.5.
- Copy the source to local disk, for example `rsync -a ~/hbase-2.6.7/ /mydata/hbase-s4/src/`, and work only there.
- Build: `cd /mydata/hbase-s4/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestAppendCellSizeCap.java`. It goes in the same package as `HRegion`, so the package-private `region.maxCellSize` can be printed.
- JVM: surefire default (`-Xmx2200m`, `pom.xml:728`). That is enough, because the largest memstore below is about 80 MB.

**B2b. Knobs.** All runs use delta `d = 1000` bytes. The table name is unique per run.

| Run | How L is set | Effective `maxCellSize` | Why |
|---|---|---|---|
| U0 | table value `0` | 0 (disabled) | positive control: no cap |
| U1 | table value `4096` | 4096 | small cap |
| U2 | table value `65536` | 65536 | middle |
| U3 | table value `262144` | 262144 | larger; scaling |
| U4 | `Configuration` (site path) `65536`, no table value | 65536 | site-level path |
| U5 | conf `65536` + table value `0` | 0 | precedence: table overrides site |
| U6 | no setting | 10485760 (default) | default far above this workload |

**B2c. Workload.** Create a local HRegion with `HBaseTestingUtility.createRegionAndWAL(ri, UTIL.getDataTestDir(label), conf, td)` (`HBaseTestingUtility.java:2657`). Call `region.append(new Append(r).addColumn(f, q, new byte[1000]))` up to `maxAppends = 400` times, stopping at the first `IOException`.
- Calling `HRegion.append` directly skips `RSRpcServices.checkCellSizeLimit`, so the only cell-size check exercised is line 4109.
- Arithmetic: after `k` successful appends, the compared size is `27 + 1000k`. The last success is `K = floor((L − 27)/1000)`.
- With `maxAppends = 400`, the final size of 400,027 exceeds every finite L above except the default.
- Memstore stays below the 512 MB blocking size (128 MB × 4): it is at most Σ ≈ 80 MB in U0.

**B2d. Observables and instruments.** Printed by the test, one `CAP ...` line per run:
- `region.maxCellSize`: the operand itself, which confirms the knob reached the check.
- `ok`: the number of successful appends.
- The first exception's class and message.
- `estimatedSerializedSizeOf` and `getValueLength()` of the latest cell from `region.get(new Get(r).addColumn(f,q))`.
- `region.getMemStoreDataSize()` before flush.
- `region.getStore(f).getStorefilesSize()` after `region.flush(true)`.

What cannot be observed directly is the transient `byte[]` allocated before the check (A3). It is not measured.

**B2e. Procedure.**
1. Create the test class:

```java
package org.apache.hadoop.hbase.regionserver;

import java.io.IOException;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.ClassRule;
import org.junit.Test;
import org.junit.experimental.categories.Category;

@Category({ RegionServerTests.class, MediumTests.class })
public class TestAppendCellSizeCap {
  @ClassRule
  public static final HBaseClassTestRule CLASS_RULE =
    HBaseClassTestRule.forClass(TestAppendCellSizeCap.class);
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] R = Bytes.toBytes("r"), F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");

  private void run(String label, Long siteLimit, Long tableLimit, int delta, int maxAppends)
    throws IOException {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    if (siteLimit != null) conf.setLong(HRegion.HBASE_MAX_CELL_SIZE_KEY, siteLimit);
    TableDescriptorBuilder b = TableDescriptorBuilder.newBuilder(TableName.valueOf("t_" + label))
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F));
    if (tableLimit != null) b.setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, Long.toString(tableLimit));
    TableDescriptor td = b.build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(td.getTableName()).build();
    HRegion region = HBaseTestingUtility.createRegionAndWAL(ri, UTIL.getDataTestDir(label), conf, td);
    try {
      int ok = 0; String fail = "none";
      for (int i = 1; i <= maxAppends; i++) {
        try { region.append(new Append(R).addColumn(F, Q, new byte[delta])); ok++; }
        catch (IOException e) { fail = e.getClass().getSimpleName() + ": " + e.getMessage(); break; }
      }
      Cell c = region.get(new Get(R).addColumn(F, Q)).getColumnLatestCell(F, Q);
      long mem = region.getMemStoreDataSize();
      region.flush(true);
      long sf = region.getStore(F).getStorefilesSize();
      System.out.printf("CAP label=%s maxCellSize=%d ok=%d storedSize=%d valueLen=%d memstore=%d storefiles=%d fail=%s%n",
        label, region.maxCellSize, ok, c == null ? 0 : PrivateCellUtil.estimatedSerializedSizeOf(c),
        c == null ? 0 : c.getValueLength(), mem, sf, fail);
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(region);
    }
  }

  @Test public void u0() throws IOException { run("u0", null, 0L, 1000, 400); }
  @Test public void u1() throws IOException { run("u1", null, 4096L, 1000, 400); }
  @Test public void u2() throws IOException { run("u2", null, 65536L, 1000, 400); }
  @Test public void u3() throws IOException { run("u3", null, 262144L, 1000, 400); }
  @Test public void u4() throws IOException { run("u4", 65536L, null, 1000, 400); }
  @Test public void u5() throws IOException { run("u5", 65536L, 0L, 1000, 400); }
  @Test public void u6() throws IOException { run("u6", null, null, 1000, 400); }
  // Bypass control: HRegion.put is not size-checked in HRegion (only RSRpcServices checks Puts).
  @Test public void putBypass() throws IOException {
    TableDescriptor td = TableDescriptorBuilder.newBuilder(TableName.valueOf("t_put"))
      .setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, "65536").setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build();
    HRegion region = HBaseTestingUtility.createRegionAndWAL(
      RegionInfoBuilder.newBuilder(td.getTableName()).build(), UTIL.getDataTestDir("put"), UTIL.getConfiguration(), td);
    try {
      region.put(new Put(R).addColumn(F, Q, new byte[100000]));
      Cell c = region.get(new Get(R).addColumn(F, Q)).getColumnLatestCell(F, Q);
      System.out.printf("CAP label=put maxCellSize=%d valueLen=%d%n", region.maxCellSize, c.getValueLength());
    } finally { HBaseTestingUtility.closeRegionAndWAL(region); }
  }
}
```

2. Run it with `cd /mydata/hbase-s4/src && mvn -pl hbase-server test -Dtest=TestAppendCellSizeCap -Dhadoop.profile=3.0 2>&1 | tee /mydata/hbase-s4/unit.log`.
3. Extract the results: `grep '^CAP ' hbase-server/target/surefire-reports/*TestAppendCellSizeCap-output.txt` (or from `unit.log`).
4. Remove `hbase-server/target/test-data/` afterwards.

**B2f. Predictions.** `K = floor((L−27)/1000)`, stored value = `1000·K`, first failing size = `27 + 1000(K+1)`. Memstore before flush ≈ Σ_{k=1..K}(23 + 1000k) bytes (KeyValue length without the +4), ±2%.

| Run | maxCellSize printed | ok | valueLen | storedSize | fail message | memstore ≈ |
|---|---|---|---|---|---|---|
| U0 | 0 | 400 | 400,000 | 400,027 | none | 80.2 MB |
| U1 | 4096 | 4 | 4,000 | 4,027 | `DoNotRetryIOException: Cell with size 5027 exceeds limit of 4096 bytes in region ...` | 10.1 KB |
| U2 | 65536 | 65 | 65,000 | 65,027 | `... size 66027 exceeds limit of 65536 ...` | 2.15 MB |
| U3 | 262144 | 262 | 262,000 | 262,027 | `... size 263027 exceeds limit of 262144 ...` | 34.5 MB |
| U4 | 65536 | 65 | 65,000 | 65,027 | as U2 | 2.15 MB |
| U5 | 0 | 400 | 400,000 | 400,027 | none | 80.2 MB |
| U6 | 10485760 | 400 | 400,000 | 400,027 | none | 80.2 MB |
| put | 65536 | — | 100,000 (accepted) | — | none | — |

- `storefiles` after flush is at least `valueLen`, plus HFile overhead of a few KB. Flush keeps only the latest version (VERSIONS=1), so it is not Σ.
- Across U1–U3, `storedSize ≤ L` always holds, and `L − storedSize < 1000` (one delta).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `ok` and `valueLen` match the table, and `storedSize ≤ L` for U1–U4 | Claim confirmed: the check at 4109 caps the merged cell at L |
| `storedSize > L` in any capped run | Claim refuted: a cell larger than the limit was stored |
| Failure earlier than K (for example at the first append) | Mis-trace, or the disabled/0 behaviour regressed (HBASE-24401); claim refuted as stated |
| `maxCellSize` printed differs from the intended L (U4/U5) | The knob did not reach the operand; precedence is not as traced in A1 |
| U0/U5/U6 grow to 400,000 while U1–U3 stop at K | Positive control moved; the cap depends on L |
| U0 also stops early | Something other than this key limits the cell; not confirmed |
| The fail message lacks "in region" (RPC-style "Cell[...]" message) | A different check fired; the test is not exercising line 4109 |
| `put` accepted at 100,000 > 65,536 | Confirms the HRegion check covers only Append/Increment (bypass in A3) |

**B2h. Controls.**
- U0 and U5 (disabled) use the identical workload and show growth past every L.
- U6 shows the default does not interfere.
- Printing `region.maxCellSize` rules out a mis-set knob.
- Calling `HRegion.append` directly excludes the RPC-layer check, and the failure message text distinguishes the two checks.
- The memstore numbers show that aggregate memory grows with appends even while each cell is capped, which separates per-cell from aggregate effects.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, at least 4 GB free RAM and at least 10 GB free on a local disk (here `/mydata`).
- **Build** from the local copy (B2a):
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/hbase-s4/` (gives `HBASE_HOME=/mydata/hbase-s4/hbase-2.6.7`).
- **Mode:** standalone, a single `HMaster` JVM hosting the master, RegionServer and ZooKeeper, on the local filesystem. JDK 8 or 11.
- **`conf/hbase-env.sh`:**
  - `export HBASE_HEAPSIZE=2G`
  - `export HBASE_LOG_DIR=/mydata/hbase-s4/run/logs`
  - `export HBASE_PID_DIR=/mydata/hbase-s4/run/pids`
- **`conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=false`
  - `hbase.rootdir=file:///mydata/hbase-s4/run/hbase`
  - `hbase.tmp.dir=/mydata/hbase-s4/run/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/hbase-s4/run/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - The WAL defaults to `<rootdir>/WALs`, on the same local disk.
  - Phase 1: do **not** set `hbase.server.keyvalue.maxsize` (default 10 MiB).
- **Client:** `AppendLoop.java`, compiled with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d /mydata/hbase-s4/client AppendLoop.java`:

```java
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class AppendLoop {
  public static void main(String[] a) throws Exception {
    String table = a[0]; int delta = Integer.parseInt(a[1]); int max = Integer.parseInt(a[2]);
    byte[] R = Bytes.toBytes("r"), F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 1);   // appends are not idempotent
    try (Connection c = ConnectionFactory.createConnection(conf);
         Table t = c.getTable(TableName.valueOf(table))) {
      int ok = 0; String fail = "none";
      for (int i = 1; i <= max; i++) {
        try { t.append(new Append(R).addColumn(F, Q, new byte[delta]).setReturnResults(false)); ok++; }
        catch (java.io.IOException e) { fail = e.getClass().getName() + ": " + e.getMessage(); break; }
      }
      Cell cell = t.get(new Get(R).addColumn(F, Q)).getColumnLatestCell(F, Q);
      System.out.println("APPEND table=" + table + " ok=" + ok + " valueLen="
        + (cell == null ? 0 : cell.getValueLength()) + " fail=" + fail.replace('\n', ' '));
    }
  }
}
```

Run it with `java -cp "$($HBASE_HOME/bin/hbase classpath):/mydata/hbase-s4/client" AppendLoop <table> 10000 150`.

**B3b. Knobs.** Delta `d = 10,000` bytes, up to 150 appends per table.

| Table / phase | How set | L | Purpose |
|---|---|---|---|
| `t_off` (phase 1) | `create 't_off','f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '0'}` | 0 | positive control (uncapped) |
| `t_256k` (phase 1) | `create ... => '262144'` | 262144 | cap |
| `t_1m` (phase 1) | `create ... => '1048576'` | 1048576 | cap, scaling |
| `t_def` (phase 1) | `create 't_def','f'` | 10485760 (default) | default |
| `t_1m` online change (phase 1, after its run) | `alter 't_1m', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '262144'}` (region reopen, no restart) | 262144 | online change; no retroactive shrink |
| `t_site` (phase 2) | `hbase-site.xml`: `hbase.server.keyvalue.maxsize=262144`, **restart** (`stop-hbase.sh; start-hbase.sh`) | 262144 | site-level path |
| `t_off` (phase 2) | still table value 0 | 0 | precedence: table overrides site |

The RPC-layer and client checks see only the 10,027-byte delta, which is below every L and below `hbase.client.keyvalue.maxsize`. So only the HRegion check can reject.

**B3c. Workload.**
- One row, one column, appends of 10,000 bytes. Compared size after `k` appends is `27 + 10000k`, so `K = floor((L−27)/10000)`:
  - L=262144: K=26 (260,027), and the 27th append would be 270,027.
  - L=1048576: K=104 (1,040,027), and the 105th would be 1,050,027.
  - Uncapped: 150 appends give 1,500,027.
- Memstore and WAL bytes per table ≈ Σ_{k=1..K}(23+10000k): 3.5 MB (K=26), 54.6 MB (K=104), 113.3 MB (150). Each is below the 128 MB flush size, so no automatic flush interferes. Each table is flushed manually before the next, so the global memstore (0.4 × 2 GB ≈ 800 MB) is never approached.
- Duration: a few minutes per table.

**B3d. Observables and instruments.**
- **Client:** the `APPEND` line gives `ok`, `valueLen` and the exception (expected `org.apache.hadoop.hbase.DoNotRetryIOException` with text `Cell with size N exceeds limit of L bytes in region`).
- **Heap (memstore):** before flush, `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions' | grep -E 'table_<t>_region_.*_metric_memStoreSize'`. The metric name format is from `MetricsRegionSourceImpl.java:84-86`. In standalone mode all MBeans are in the one JVM.
- **Disk:**
  1. In `hbase shell`, run `flush '<t>'` then `major_compact '<t>'`, and wait until `compaction_state '<t>'` is `NONE`.
  2. Measure with `du -b /mydata/hbase-s4/run/hbase/data/default/<t>/*/f/*`.
  3. Read the largest cell's value length with `$HBASE_HOME/bin/hbase hfile -s -f file:///mydata/hbase-s4/run/hbase/data/default/<t>/<enc>/f/<hfile>`: the "Val length" `max` line (`HFilePrettyPrinter.java:147,670-689`).
- **WAL:** `du -sb /mydata/hbase-s4/run/hbase/WALs /mydata/hbase-s4/run/hbase/oldWALs` before and after each table, for A4 context.
- **Optional:** set `log4j.logger.org.apache.hadoop.hbase.regionserver.HRegion=DEBUG` (in `conf/log4j2.properties`: `logger.hregion.name=org.apache.hadoop.hbase.regionserver.HRegion`, `logger.hregion.level=DEBUG`) to see the RS-side message.
- **Not directly observable:** the per-append transient `byte[]` before the check.

**B3e. Procedure.**
1. `mkdir -p /mydata/hbase-s4/run/{logs,pids,tmp,zk} /mydata/hbase-s4/client`, then `df -h /mydata` (need ≥ 10 GB free).
2. Write `hbase-env.sh` and `hbase-site.xml` as in B3a. Run `$HBASE_HOME/bin/start-hbase.sh`, then `jps` (expect `HMaster`), and wait for `status` in `hbase shell` to show 1 server.
3. Create the tables in `hbase shell -n` from a file:
   ```
   create 't_off','f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '0'}
   create 't_256k','f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '262144'}
   create 't_1m','f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '1048576'}
   create 't_def','f'
   ```
   Check with `describe 't_256k'`, which should show `CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '262144'}`.
4. For each `t` in `t_256k t_1m t_def t_off`, in this order:
   1. `du -sb .../WALs`.
   2. `java ... AppendLoop $t 10000 150`.
   3. Record the region `memStoreSize` from `/jmx`.
   4. `echo "flush '$t'; major_compact '$t'" | hbase shell -n`, then poll `compaction_state` until it is `NONE`.
   5. `du -b` the store files, and `hbase hfile -s -f <file>`.
   6. `du -sb .../WALs` again.
5. Online change: `alter 't_1m', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '262144'}`, then `java ... AppendLoop t_1m 10000 5` (expect 0 ok, first failing size 1,050,027 > 262,144). Then `get 't_1m','r'` and check the value length is still 1,040,000.
6. Phase 2:
   1. `stop-hbase.sh`, then `jps` (no HMaster).
   2. Add `<property><name>hbase.server.keyvalue.maxsize</name><value>262144</value></property>` to `hbase-site.xml`.
   3. `start-hbase.sh`, then `create 't_site','f'`.
   4. Run step 4 for `t_site`. Then `disable 't_off'; drop 't_off'`, recreate it with table value 0, and run step 4 for `t_off`.
7. Stop: `stop-hbase.sh`; `jps` must list no `HMaster`/`HRegionServer`/`HQuorumPeer`. If one remains, `kill <pid>`.

**B3f. Predictions.** Phase 1, d = 10,000:

| Table | ok | valueLen (client get) | first failure | memStoreSize before flush ≈ | HFile "Val length" max | HFile `du -b` |
|---|---|---|---|---|---|---|
| t_256k | 26 | 260,000 | DoNotRetryIOException, size 270,027 > 262,144 | 3.5 MB | 260,000 | 260,000 + < 64 KiB |
| t_1m | 104 | 1,040,000 | size 1,050,027 > 1,048,576 | 54.6 MB | 1,040,000 | 1,040,000 + < 64 KiB |
| t_def | 150 | 1,500,000 | none | 113.3 MB | 1,500,000 | 1,500,000 + < 64 KiB |
| t_off | 150 | 1,500,000 | none | 113.3 MB | 1,500,000 | 1,500,000 + < 64 KiB |
| t_1m after `alter` to 262144 | 0 | 1,040,000 (unchanged) | size 1,050,027 > 262,144 | ≈ 0 added | — | — |

Phase 2:

| Table | ok | valueLen | first failure | memStoreSize before flush ≈ |
|---|---|---|---|---|
| t_site | 26 | 260,000 | size 270,027 > 262,144 | 3.5 MB |
| t_off | 150 | 1,500,000 | none (table 0 overrides site 262144) | 113.3 MB |

- WAL growth per table ≈ that table's memstore Σ (±10%, for WAL entry headers). It is not capped per table by this key.
- The general relation: the largest stored value on disk is `min(150·d, d·floor((L−27)/d))` for L > 0.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| HFile max Val length and `du` follow L (260 KB / 1.04 MB) while t_off/t_def reach 1.5 MB | Claim confirmed: the constraint caps the on-disk and in-memory cell size |
| Any capped table stores a value > L − 27 | Claim refuted |
| Capped tables also reach 1.5 MB | The cap does not bind (refuted); check whether `describe` shows the value and whether the region was reopened |
| t_off also stops early | Something else limits the cell (for example an RPC size); not confirmed; inspect the exception text |
| Failure text is `Cell[...] with size ...` (no "in region") | The RPC-layer delta check fired, not line 4109; workload mis-sized |
| t_site stops at 26 in phase 2 and t_off does not | Site path and table-over-site precedence confirmed (A1) |
| After `alter`, the stored value is still 1,040,000 and the next append fails | Online change works; the cap is not retroactive (A3) |
| memStoreSize and WAL grow quadratically with ok even under the cap | Expected (A4): per-cell cap only; does not refute the claim |

**B3h. Controls.**
- t_off and t_def (same workload, no binding cap) are the positive control: cell, memstore and disk usage grow past each L.
- `describe` confirms each table's setting.
- The failure message distinguishes the HRegion check from the RPC-layer check.
- The delta (10,027 B) is below every L and below `hbase.client.keyvalue.maxsize`, so client and RPC checks cannot be the cause.
- `major_compact` removes older versions, so the HFile size reflects one cell.
- One table at a time with flushes in between keeps global-memstore pressure and auto-flush out of the readings.

**B4. Risks and cleanup.**
- **Disk:** WAL plus HFiles total less than 1 GB over all runs. Everything is under `/mydata/hbase-s4/` on local disk; nothing goes on shared storage or in the shared source tree.
- **Ports:** standalone uses 2181 (ZK), 16000/16010 (master), 16020/16030 (RS). Check with `ss -ltn | grep -E ':(2181|1601[0-9]|1602[0-9]|1603[0-9])'` before starting. If another HBase or ZK uses them, stop, or set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free ports in `hbase-site.xml`.
- **Memory:** 2 GB heap for the daemon, plus about 2.2 GB for the unit-test JVM. Do not run both at once on a small host.
- **Cleanup:**
  1. `stop-hbase.sh`, then `jps` (no HMaster/HRegionServer/HQuorumPeer/AppendLoop; kill stragglers).
  2. `rm -rf /mydata/hbase-s4/run /mydata/hbase-s4/src/hbase-server/target/test-data`.
  3. Unit tier: surefire forks exit with Maven; check `jps` for leftover `surefirebooter` processes.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (lines 240-250, 410-418, 780-800, 900-912, 3860-3945, 4005-4180, 5009-5025, 7885-7915, 8520-8545)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 675-715, 740-790, 960-980)
- hbase-common/src/main/resources/hbase-default.xml (lines 579-598)
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java (2749-2762)
- hbase-common/src/main/java/org/apache/hadoop/hbase/CellUtil.java (996-1035)
- hbase-common/src/main/java/org/apache/hadoop/hbase/ExtendedCell.java (70-93)
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (125-180)
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValueUtil.java (52-57)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (48-49, 155)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java (515-545)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (565-568)
- hbase-client/src/main/java/org/apache/hadoop/hbase/HTableDescriptor.java (903-908)
- hbase-shell/src/main/ruby/hbase/admin.rb (1183, 1375-1395, 1530-1546)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/FromClientSideTest5.java (1116-1161)
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (404-411, 2084-2160, 2657-2669)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePrettyPrinter.java (136-158, 670-703)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionSourceImpl.java (84-86)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (227-234)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionAggregateSource.java (33)
- conf/hbase-site.xml, conf/hbase-env.sh
- pom.xml (surefire settings, lines 716-785)
- https://issues.apache.org/jira/browse/HBASE-22274 (search-result summary)
- https://issues.apache.org/jira/browse/HBASE-24401 (search-result summary)

## D. Stage-4 feedback

none yet
