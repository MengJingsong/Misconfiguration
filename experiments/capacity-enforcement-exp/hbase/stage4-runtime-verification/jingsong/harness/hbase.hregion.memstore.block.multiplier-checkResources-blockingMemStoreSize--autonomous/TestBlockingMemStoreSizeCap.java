package org.apache.hadoop.hbase.regionserver;

// Order 75 stage-4 harness: the case file's B2e test class, with the audit amendments marked
// [A1] (capability-enforce off on the local FS WAL), [A2] (h0 = the region's heap accounting at open, i.e. one
// MutableSegment.DEEP_OVERHEAD; m = 0 expectations corrected from source), [A3] (instcheck subset via
// -Dprobe.cases / -Dprobe.threads; defaults = the frozen values), [A4] (extra CAPROW fields, all printed before any
// assertion; ratio checks are done by analyze_unit.py, not here).

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.RegionTooBusyException;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Mutation;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestBlockingMemStoreSizeCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] FAM = Bytes.toBytes("f");
  private static final byte[] Q = Bytes.toBytes("q");
  private static final long MB = 1024L * 1024L;

  private static long heap(HRegion r) {
    return r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize();
  }

  private static Put put(String row, byte[] v) {
    Put p = new Put(Bytes.toBytes(row));
    p.addColumn(FAM, Q, v);
    p.setDurability(Durability.SKIP_WAL);
    return p;
  }

  private HRegion open(long flush, long mult, String name) throws IOException {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    conf.setBoolean("hbase.unsafe.stream.capability.enforce", false); // [A1]
    conf.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, flush);
    conf.setLong(HConstants.HREGION_MEMSTORE_BLOCK_MULTIPLIER, mult);
    TableName tn = TableName.valueOf(name);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(FAM)).build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(tn).build();
    HRegion r = HBaseTestingUtility.createRegionAndWAL(ri, UTIL.getDataTestDir(name), conf, td);
    assertNull(r.getRegionServerServices()); // no flusher: requestFlush() is a no-op
    assertEquals(flush, r.getMemStoreFlushSize());
    return r;
  }

  // [A3] default = the frozen case list of B2b
  private static long[][] cases() {
    String s = System.getProperty("probe.cases", "1:1,1:2,1:4,1:8,2:4,1:0");
    String[] parts = s.split(",");
    long[][] out = new long[parts.length][];
    for (int i = 0; i < parts.length; i++) {
      String[] fm = parts[i].split(":");
      out[i] = new long[] { Long.parseLong(fm[0]) * MB, Long.parseLong(fm[1]) };
    }
    return out;
  }

  @Test
  public void sweepSingleWriter() throws Exception {
    long[][] cases = cases();
    byte[] v = new byte[1024];
    new Random(42).nextBytes(v);
    for (long[] c : cases) {
      long flush = c[0], mult = c[1], b = flush * mult;
      HRegion r = open(flush, mult, "cap_s_" + flush + "_" + mult);
      try {
        long h0 = heap(r); // [A2]
        long accepted = 0, lastDelta = 0;
        String msg = null;
        int i = 0;
        while (i < 200_000) {
          long before = heap(r);
          try {
            r.put(put(String.format("row%09d", i), v));
          } catch (RegionTooBusyException e) {
            msg = e.getMessage();
            break;
          }
          lastDelta = heap(r) - before;
          accepted++;
          i++;
        }
        long hFinal = heap(r);
        int rejected = 0;
        for (int k = 0; k < 100; k++) {
          try {
            r.put(put(String.format("row%09d", i + 1 + k), v));
          } catch (RegionTooBusyException e) {
            rejected++;
          }
        }
        long hAfterRejects = heap(r);
        r.flush(true);
        long hAfterFlush = heap(r);
        boolean acceptedAfterFlush = true;
        try {
          r.put(put("after-flush", v));
        } catch (RegionTooBusyException e) {
          acceptedAfterFlush = false;
        }
        System.out.println(String.format(
          "CAPROW mode=single flush=%d mult=%d B=%d flushRead=%d h0=%d accepted=%d lastDelta=%d hFinal=%d over=%d"
            + " rejected=%d/100 hAfterRejects=%d hAfterFlush=%d acceptedAfterFlush=%b msg=%s",
          flush, mult, b, r.getMemStoreFlushSize(), h0, accepted, lastDelta, hFinal, hFinal - b, rejected,
          hAfterRejects, hAfterFlush, acceptedAfterFlush, msg));
        System.out.flush();
        assertNotNull(msg, "never rejected");
        assertTrue(hFinal > b, "rejected below the cap");
        assertEquals(100, rejected);
        assertEquals(hFinal, hAfterRejects);
        if (mult > 0) {
          assertTrue(hFinal - lastDelta <= b, "accepted a write while already over the cap");
          assertTrue(acceptedAfterFlush);
        } else { // [A2] cap 0 < h0: the first put is already rejected, and a flush cannot go below h0
          assertEquals(0, accepted);
          assertEquals(h0, hFinal);
          assertTrue(!acceptedAfterFlush);
        }
      } finally {
        HBaseTestingUtility.closeRegionAndWAL(r);
      }
    }
  }

  @Test
  public void concurrentBatches() throws Exception {
    final long flush = MB, mult = 4, b = flush * mult;
    final int threads = Integer.getInteger("probe.threads", 8), batch = 100; // [A3]
    final HRegion r = open(flush, mult, "cap_c");
    final byte[] v = new byte[1024];
    new Random(7).nextBytes(v);
    final AtomicLong busy = new AtomicLong();
    final AtomicLong batchesOk = new AtomicLong();
    try {
      long h0 = heap(r);
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < threads; t++) {
        final int tid = t;
        Thread th = new Thread(() -> {
          for (int n = 0;; n++) {
            Mutation[] ms = new Mutation[batch];
            for (int k = 0; k < batch; k++) {
              ms[k] = put(String.format("t%02d-%09d", tid, n * batch + k), v);
            }
            try {
              r.batchMutate(ms);
              batchesOk.incrementAndGet();
            } catch (RegionTooBusyException e) {
              busy.incrementAndGet();
              return;
            } catch (IOException e) {
              throw new RuntimeException(e);
            }
          }
        });
        ts.add(th);
        th.start();
      }
      for (Thread th : ts) {
        th.join(120_000);
      }
      long hFinal = heap(r);
      System.out.println(String.format(
        "CAPROW mode=concurrent threads=%d batch=%d B=%d h0=%d hFinal=%d over=%d busyThreads=%d batchesOk=%d",
        threads, batch, b, h0, hFinal, hFinal - b, busy.get(), batchesOk.get()));
      System.out.flush();
      assertEquals(threads, busy.get());
      assertTrue(hFinal > b);
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(r);
    }
  }
}
