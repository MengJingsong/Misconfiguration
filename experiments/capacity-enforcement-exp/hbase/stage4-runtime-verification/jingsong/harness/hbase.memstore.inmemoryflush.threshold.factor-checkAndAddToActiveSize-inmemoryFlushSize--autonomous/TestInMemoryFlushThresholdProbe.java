package org.apache.hadoop.hbase.regionserver;

// Order 71 (stage 4), B2a probe as filed, with the dated amendments of 2026-12-10 marked "A<n>":
//   A1: walReplayBypass expects the replay segment to be pushed at S = N*c (not (N+1)*c) and the new cell to
//       land in the new active segment (CompactingMemStore.java:430/444: the post-replay writer's check fails,
//       the line-444 branch pushes the over-T segment, the writer retries on the new active).
//   A2: N is read from -Dprobe.n (default 50,000 as filed; the pre-freeze instcheck uses a smaller N).
//   A3: thresholdSweep also asserts T against the A1 table and the max active size after a Put ((n-1)*c);
//       every PROBE line also prints the distinct S values with their counts and the min/max heap per cell.
//   A4: the region's WAL is on the local filesystem, whose stream lacks hflush; set
//       hbase.unsafe.stream.capability.enforce=false (as B3a does for the cluster), else open() fails with
//       StreamLacksCapabilityException (pre-freeze instcheck, 2026-12-10).
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestInMemoryFlushThresholdProbe {
  static final byte[] FAM = Bytes.toBytes("f"), QUAL = Bytes.toBytes("q");
  static final int N = Integer.getInteger("probe.n", 50_000); // A2
  static final int VALUE = 1024;
  static final HBaseTestingUtility UTIL = new HBaseTestingUtility();

  /** Records {dataSize, heapSize, cellsCount} of every segment pushed by an in-memory flush. */
  public static class ProbeMemStore extends CompactingMemStore {
    static final List<long[]> FLUSHED = Collections.synchronizedList(new ArrayList<>());
    public ProbeMemStore(Configuration conf, CellComparatorImpl c, HStore store,
      RegionServicesForStores rs, MemoryCompactionPolicy p) throws IOException {
      super(conf, c, store, rs, p); // same signature as TestHStore.MyCompactingMemStore2
    }
    @Override
    protected void flushInMemory(MutableSegment a) {
      FLUSHED.add(new long[] { a.getDataSize(), a.getHeapSize(), a.getCellsCount() });
      super.flushInMemory(a);
    }
  }

  long maxActiveAfterPut;

  HRegion open(String name, Double factor) throws IOException {
    Configuration conf = HBaseConfiguration.create();
    conf.set(HStore.MEMSTORE_CLASS_NAME, ProbeMemStore.class.getName());
    conf.setBoolean("hbase.unsafe.stream.capability.enforce", false); // A4
    if (factor != null) {
      conf.setDouble(CompactingMemStore.IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY, factor);
    }
    TableName tn = TableName.valueOf(name);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn).setColumnFamily(
      ColumnFamilyDescriptorBuilder.newBuilder(FAM)
        .setInMemoryCompaction(MemoryCompactionPolicy.BASIC).build()).build();
    ProbeMemStore.FLUSHED.clear();
    maxActiveAfterPut = 0;
    return HBaseTestingUtility.createRegionAndWAL(RegionInfoBuilder.newBuilder(tn).build(),
      UTIL.getDataTestDir(name), conf, td);
  }

  CompactingMemStore ms(HRegion r) { return (CompactingMemStore) r.getStore(FAM).memstore; }

  void load(HRegion r, int from, int n) throws IOException {
    byte[] v = new byte[VALUE];
    for (int i = from; i < from + n; i++) {
      Put p = new Put(Bytes.toBytes(String.format("%010d", i)));
      p.addColumn(FAM, QUAL, v);
      p.setDurability(Durability.SKIP_WAL); // WAL not under test; keeps the run fast
      r.put(p);
      maxActiveAfterPut = Math.max(maxActiveAfterPut, ms(r).getActive().getDataSize());
    }
  }

  void report(String tag, HRegion r, long c) {
    long T = ms(r).getInmemoryFlushSize();
    long n = T / c + 1;
    long min = Long.MAX_VALUE, max = 0;
    StringBuilder hpc = new StringBuilder();
    Map<Long, Integer> sdist = new TreeMap<>(); // A3
    double hmin = Double.MAX_VALUE, hmax = 0;  // A3
    synchronized (ProbeMemStore.FLUSHED) {
      for (long[] s : ProbeMemStore.FLUSHED) {
        min = Math.min(min, s[0]); max = Math.max(max, s[0]);
        sdist.merge(s[0], 1, Integer::sum);
        if (s[2] > 0) {
          double h = (double) s[1] / s[2];
          hmin = Math.min(hmin, h); hmax = Math.max(hmax, h);
        }
      }
      if (!ProbeMemStore.FLUSHED.isEmpty()) {
        long[] s = ProbeMemStore.FLUSHED.get(0);
        hpc.append(s[1] / Math.max(1, s[2]));
      }
    }
    StringBuilder sd = new StringBuilder();
    for (Map.Entry<Long, Integer> e : sdist.entrySet()) {
      sd.append(sd.length() == 0 ? "" : ",").append(e.getKey()).append('x').append(e.getValue());
    }
    System.out.printf("PROBE %s T=%d c=%d predictedS=%d predictedF=%d F=%d minS=%d maxS=%d "
      + "maxActiveAfterPut=%d activeNow=%d heapPerCell=%s N=%d Sdist=%s hpcMin=%.3f hpcMax=%.3f%n",
      tag, T, c, n * c, N / n, ProbeMemStore.FLUSHED.size(), min, max, maxActiveAfterPut,
      ms(r).getActive().getDataSize(), hpc, N, sd.length() == 0 ? "-" : sd,
      hmin == Double.MAX_VALUE ? -1.0 : hmin, hmax);
  }

  long cellLen() {
    return new KeyValue(Bytes.toBytes("0000000000"), FAM, QUAL, 1L, new byte[VALUE])
      .getSerializedSize();
  }

  @Test
  public void thresholdSweep() throws IOException {
    long c = cellLen();
    assertEquals(1056, c);
    Double[] factors = { null, 0.01, 0.05, 0.10 };
    long[] expectedT = { 2_097_148L, 1_342_177L, 6_710_886L, 13_421_772L }; // A3 (case A1 table)
    for (int k = 0; k < factors.length; k++) {
      Double f = factors[k];
      HRegion r = open("sweep_" + (f == null ? "default" : f.toString().replace('.', '_')), f);
      try {
        load(r, 0, N);
        report("sweep factor=" + f, r, c);
        long T = ms(r).getInmemoryFlushSize();
        long n = T / c + 1;
        assertEquals(expectedT[k], T); // A3
        assertEquals(N / n, ProbeMemStore.FLUSHED.size());
        for (long[] s : ProbeMemStore.FLUSHED) {
          assertEquals(n * c, s[0]);
        }
        assertEquals((n - 1) * c, maxActiveAfterPut); // A3
      } finally {
        HBaseTestingUtility.closeRegionAndWAL(r);
      }
    }
  }

  @Test
  public void concurrentWriters() throws Exception {
    long c = cellLen();
    HRegion r = open("concurrent", 0.01);
    try {
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < 8; t++) {
        final int from = t * (N / 8);
        ts.add(new Thread(() -> {
          try { load(r, from, N / 8); } catch (IOException e) { throw new RuntimeException(e); }
        }));
      }
      for (Thread t : ts) t.start();
      for (Thread t : ts) t.join();
      report("concurrent", r, c);
      long T = ms(r).getInmemoryFlushSize();
      for (long[] s : ProbeMemStore.FLUSHED) {
        assertTrue(s[0] > T && s[0] <= T + c, "segment " + s[0]);
      }
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(r);
    }
  }

  @Test
  public void walReplayBypass() throws IOException {
    long c = cellLen();
    HRegion r = open("replay", 0.01);
    try {
      HStore s = r.getStore(FAM);
      s.startReplayingFromWAL();
      load(r, 0, N);
      report("replay-on", r, c);
      assertEquals(0, ProbeMemStore.FLUSHED.size());
      assertEquals((long) N * c, ms(r).getActive().getDataSize());
      s.stopReplayingFromWAL();
      load(r, N, 1);
      report("replay-off+1", r, c);
      assertEquals(1, ProbeMemStore.FLUSHED.size());
      assertEquals((long) N * c, ProbeMemStore.FLUSHED.get(0)[0]); // A1 (filed: (N + 1) * c)
      assertEquals(c, ms(r).getActive().getDataSize());             // A1
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(r);
    }
  }
}
