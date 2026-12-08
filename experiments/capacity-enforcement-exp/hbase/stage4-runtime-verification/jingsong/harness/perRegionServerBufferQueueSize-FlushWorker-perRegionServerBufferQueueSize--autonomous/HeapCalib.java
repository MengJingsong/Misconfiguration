package org.apache.hadoop.hbase.client;

import java.lang.management.ManagementFactory;
import java.util.concurrent.LinkedBlockingQueue;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.util.Bytes;

/**
 * Instrument check (stage 4, before the freeze): per-entry heap of one buffered HTableMultiplexer
 * entry (Put + its cells + PutStatus + LinkedBlockingQueue node), measured as the used-heap drop
 * when a queue of n entries is cleared, and Put.heapSize() for the same Put shape.
 * Args: valueBytes rowPrefix n
 */
public class HeapCalib {
  static long heap() throws Exception {
    for (int i = 0; i < 3; i++) { System.runFinalization(); System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  public static void main(String[] a) throws Exception {
    int S = Integer.parseInt(a[0]); String pre = a[1]; int n = Integer.parseInt(a[2]);
    byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q"), V = new byte[S];
    RegionInfo ri = RegionInfoBuilder.newBuilder(TableName.valueOf("calib")).build();
    LinkedBlockingQueue<HTableMultiplexer.PutStatus> q = new LinkedBlockingQueue<>(Integer.MAX_VALUE);
    long hsFirst = new Put(Bytes.toBytes(pre + String.format("%010d", 0))).addColumn(F, Q, V).heapSize();
    for (int rep = 0; rep < 3; rep++) {
      long h0 = heap(); long hs = 0;
      for (int i = 0; i < n; i++) {
        Put p = new Put(Bytes.toBytes(pre + String.format("%010d", i))).addColumn(F, Q, V);
        hs += p.heapSize();
        q.offer(new HTableMultiplexer.PutStatus(ri, p, 16));
      }
      long h1 = heap();
      q.clear();
      long h2 = heap();
      System.out.printf("CALIB S=%d prefix=%s n=%d rep=%d putHeapSize=%d sumHeapSize=%d fill=%d clear=%d "
        + "perEntryFill=%.1f perEntryClear=%.1f gc=%s xmx=%d%n", S, pre, n, rep, hsFirst, hs, h1 - h0, h1 - h2,
        (h1 - h0) / (double) n, (h1 - h2) / (double) n,
        ManagementFactory.getGarbageCollectorMXBeans().get(0).getName(), Runtime.getRuntime().maxMemory());
    }
  }
}
