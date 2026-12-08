package org.apache.hadoop.hbase.client;   // same package: reads MetricsConnection.CallTracker.reqHist
// Stage-4 harness o10: the case file's B3a probe, as amended A4 (2026-12-08): compiled and run on the unshaded
// internal classpath; prints the configured caps, the mutator class and every sampled per-call value.
import com.codahale.metrics.Histogram; import com.codahale.metrics.Snapshot;
import java.util.*; import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*; import org.apache.hadoop.hbase.util.Bytes;
public class SubmitCapProbe {
  // args: mode(bm|putlist) nPuts valueLen writeBuffer buckets [key=value ...]
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String mode = a[0]; int n = Integer.parseInt(a[1]); int vlen = Integer.parseInt(a[2]);
    long w = Long.parseLong(a[3]); int buckets = Integer.parseInt(a[4]);
    for (int i = 5; i < a.length; i++) { String[] kv = a[i].split("=", 2); conf.set(kv[0], kv[1]); }
    conf.setBoolean("hbase.client.metrics.enable", true);
    System.out.println("CONF mode=" + mode + " n=" + n + " vlen=" + vlen + " W=" + w + " buckets=" + buckets
      + " submit=" + conf.get("hbase.client.max.submit.heapsize", "default")
      + " perreq=" + conf.get("hbase.client.max.perrequest.heapsize", "default")
      + " perrows=" + conf.get("hbase.client.max.perrequest.rows", "default"));
    TableName t = TableName.valueOf("capprobe");
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    try (Connection c = ConnectionFactory.createConnection(conf)) {
      List<Put> puts = new ArrayList<>(n);
      for (int i = 0; i < n; i++) {
        byte[] row = Bytes.add(new byte[] { (byte) ('a' + i % buckets) }, Bytes.toBytes(i));
        Put p = new Put(row).addColumn(f, q, new byte[vlen]); p.setDurability(Durability.SKIP_WAL);
        puts.add(p);
      }
      System.out.println("h=" + puts.get(0).heapSize());
      long t0 = System.nanoTime();
      if (mode.equals("bm")) {
        try (BufferedMutator m = c.getBufferedMutator(new BufferedMutatorParams(t).writeBufferSize(w))) {
          System.out.println("MUTATOR " + m.getClass().getName() + " writeBufferSize=" + m.getWriteBufferSize());
          for (Put p : puts) m.mutate(p);
          m.flush();
        }
      } else {
        try (Table tb = c.getTable(t)) { tb.put(puts); }
      }
      MetricsConnection mc = ((ClusterConnection) c).getConnectionMetrics();
      Histogram rq = mc.getMultiTracker().reqHist; Snapshot s = rq.getSnapshot();
      Histogram nah = mc.getNumActionsPerServerHist(); Snapshot na = nah.getSnapshot();
      System.out.printf("multiCalls=%d reqMax=%d reqMin=%d reqMedian=%.0f actionsMax=%d actionsMedian=%.0f ms=%d%n",
        rq.getCount(), s.getMax(), s.getMin(), s.getMedian(), na.getMax(), na.getMedian(),
        (System.nanoTime() - t0) / 1000000);
      System.out.println("REQVALUES count=" + rq.getCount() + " sampled=" + s.size() + " " + Arrays.toString(s.getValues()));
      System.out.println("ACTVALUES count=" + nah.getCount() + " sampled=" + na.size() + " " + Arrays.toString(na.getValues()));
    }
  }
}
