package org.apache.hadoop.hbase.client;

import java.io.File;
import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.util.Bytes;

/**
 * Stage-4 cluster-tier client for perRegionServerBufferQueueSize (case B3e step 3, as amended A7):
 * in package org.apache.hadoop.hbase.client so it can read the worker queue (getQueue, the operand)
 * and clear it for the END heap reading. Args: C N valueBytes flushMs W runDir modeB(true|false)
 */
public class MuxCap {
  static void waitFor(File f) throws Exception {
    while (!f.exists()) Thread.sleep(50);
  }

  static long heap() throws Exception {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static String ts() {
    return String.format("%.3f", System.currentTimeMillis() / 1000.0);
  }

  public static void main(String[] a) throws Exception {
    int C = Integer.parseInt(a[0]), N = Integer.parseInt(a[1]), S = Integer.parseInt(a[2]);
    long flush = Long.parseLong(a[3]);
    int W = Integer.parseInt(a[4]);
    File run = new File(a[5]);
    boolean modeB = Boolean.parseBoolean(a[6]);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    System.out.println("JVM pid=" + pid + " maxMemory=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName());
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, flush);
    TableName t = TableName.valueOf("muxcap");
    byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q"), V = new byte[S];
    new java.util.Random(1).nextBytes(V);
    Connection conn = ConnectionFactory.createConnection(conf);
    HRegionLocation loc;
    try (RegionLocator rl = conn.getRegionLocator(t)) {
      rl.getAllRegionLocations();
      loc = rl.getRegionLocation(Bytes.toBytes("r"));
    }
    try (Table tb = conn.getTable(t)) { // A7: warm the RPC path before any baseline
      tb.exists(new Get(Bytes.toBytes("warm-get")));
    }
    HTableMultiplexer m = new HTableMultiplexer(conn, conf, C);
    System.out.println("START C=" + C + " N=" + N + " S=" + S + " flush=" + flush + " W=" + W + " modeB="
      + modeB + " loc=" + loc);
    if (modeB) {
      m.put(t, new Put(Bytes.toBytes("warm")).addColumn(F, Q, V));
      Thread.sleep(2000);
      System.out.println("WARM buffered=" + m.getHTableMultiplexerStatus().getTotalBufferedCounter()
        + " failed=" + m.getHTableMultiplexerStatus().getTotalFailedCounter());
      System.out.println("READY-TO-STOP pid=" + pid + " t=" + ts());
      waitFor(new File(run, "stopped"));
    } else {
      Thread.sleep(3000); // settle
    }
    long hB = heap();
    System.out.println("BASELINE pid=" + pid + " heapUsed=" + hB + " t=" + ts());
    waitFor(new File(run, "b.go"));
    long acc = 0, rej = 0, hs = 0, accW1 = -1;
    long t0 = System.nanoTime();
    for (int i = 0; i < N; i++) {
      if (modeB && i == W) {
        accW1 = acc;
        System.out.println("WAVE1 accepted=" + acc + " ms=" + (System.nanoTime() - t0) / 1_000_000);
        Thread.sleep(1000);
      }
      Put p = new Put(Bytes.toBytes(String.format("r%010d", i))).addColumn(F, Q, V);
      long phs = p.heapSize();
      if (m.put(t, p)) {
        acc++;
        hs += phs;
      } else {
        rej++;
      }
    }
    long loopMs = (System.nanoTime() - t0) / 1_000_000;
    int q = m.getQueue(loc).size();
    HTableMultiplexer.HTableMultiplexerStatus st = m.getHTableMultiplexerStatus();
    long buffered = st.getTotalBufferedCounter();
    long hM = heap();
    System.out.println("MEASURE pid=" + pid + " C=" + C + " accepted=" + acc + " acceptedWave1=" + accW1
      + " rejected=" + rej + " queue=" + q + " buffered=" + buffered + " inFlight_k=" + (buffered - q)
      + " failed=" + st.getTotalFailedCounter() + " workers=" + st.getBufferedCounterForEachRegionServer()
      + " sumHeapSize=" + hs + " heapUsed=" + hM + " d0=" + (hM - hB) + " loopMs=" + loopMs + " t=" + ts());
    waitFor(new File(run, "m.go"));
    if (!modeB) {
      m.getQueue(loc).clear();
      long hE = heap();
      System.out.println("END queueAfterClear=" + m.getQueue(loc).size() + " heapUsed=" + hE + " dEnd="
        + (hM - hE) + " t=" + ts());
    } else if (C < N) {
      long end = System.currentTimeMillis() + 90_000;
      while (m.getHTableMultiplexerStatus().getTotalBufferedCounter() > 0
        && System.currentTimeMillis() < end) {
        Thread.sleep(500);
      }
      Thread.sleep(1000);
      st = m.getHTableMultiplexerStatus();
      System.out.println("AFTER buffered=" + st.getTotalBufferedCounter() + " failed="
        + st.getTotalFailedCounter() + " t=" + ts());
    } else {
      System.out.println("AFTER skipped (control, A8) t=" + ts());
    }
    System.out.println("DONE t=" + ts());
    System.exit(0);
  }
}
