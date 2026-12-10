// Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), queue order 83, case
// hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous, cluster tier B3 as amended
// (A5-A7, 2026-12-10). The case file's B3a ScanProbe:
//   load <table> <N>   creates <table> (family f, DisabledRegionSplitPolicy) and writes N rows row-%08d with one
//                      10,240-byte random value f:q each through a BufferedMutator, then flushes the table.
//   scan <table> <CLIENTMAX> <tag>
//                      AsyncConnection, getTable(tn).scan(scan, AdvancedScanResultConsumer) with
//                      Scan().setAllowPartialResults(true).setCacheBlocks(false).setCaching(MAX).setMaxResultSize(
//                      CLIENTMAX); onNext (once per RPC response) prints "ONNEXT idx cells ser heap"; onHeartbeat
//                      prints "HEARTBEAT idx"; at the end "DONE tag=... rpcs=... cells=... ser=... maxSer=...".
// Not upstream code.
import java.lang.management.ManagementFactory;
import java.util.Random;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.AdvancedScanResultConsumer;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.BufferedMutator;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.util.Bytes;

public class ScanProbe {
  static final byte[] F = Bytes.toBytes("f");

  public static void main(String[] a) throws Exception {
    System.out.println("JVM " + ManagementFactory.getRuntimeMXBean().getName() + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " t=" + System.currentTimeMillis());
    Configuration conf = HBaseConfiguration.create();
    TableName tn = TableName.valueOf(a[1]);
    if (a[0].equals("load")) {
      int n = Integer.parseInt(a[2]);
      try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
        if (!admin.tableExists(tn)) {
          admin.createTable(TableDescriptorBuilder.newBuilder(tn)
            .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
            .setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy")
            .build());
        }
        Random rnd = new Random(83);
        try (BufferedMutator m = c.getBufferedMutator(tn)) {
          for (int r = 0; r < n; r++) {
            byte[] v = new byte[10240];
            rnd.nextBytes(v);
            m.mutate(new Put(Bytes.toBytes(String.format("row-%08d", r))).addColumn(F, Bytes.toBytes("q"), v));
          }
        }
        admin.flush(tn);
        System.out.println("LOADED table=" + tn + " rows=" + n + " t=" + System.currentTimeMillis());
      }
      return;
    }
    long clientMax = Long.parseLong(a[2]);
    String tag = a[3];
    Scan scan = new Scan().setAllowPartialResults(true).setCacheBlocks(false).setCaching(Integer.MAX_VALUE)
      .setMaxResultSize(clientMax);
    CompletableFuture<Void> done = new CompletableFuture<>();
    final long[] tot = new long[5]; // rpcs, cells, ser, heap, maxSer
    final int[] idx = new int[1];
    try (AsyncConnection ac = ConnectionFactory.createAsyncConnection(conf).get()) {
      long t0 = System.currentTimeMillis();
      System.out.println("START tag=" + tag + " table=" + tn + " clientMax=" + clientMax + " t=" + t0);
      ac.getTable(tn).scan(scan, new AdvancedScanResultConsumer() {
        @Override
        public void onNext(Result[] results, ScanController controller) {
          long cells = 0, ser = 0, heap = 0;
          for (Result r : results) {
            for (Cell c : r.rawCells()) {
              cells++;
              ser += c.getSerializedSize();
              heap += c.heapSize();
            }
          }
          System.out.println("ONNEXT " + idx[0]++ + " cells=" + cells + " ser=" + ser + " heap=" + heap + " t="
            + System.currentTimeMillis());
          tot[0]++;
          tot[1] += cells;
          tot[2] += ser;
          tot[3] += heap;
          tot[4] = Math.max(tot[4], ser);
        }

        @Override
        public void onHeartbeat(ScanController controller) {
          System.out.println("HEARTBEAT " + idx[0]++ + " t=" + System.currentTimeMillis());
        }

        @Override
        public void onError(Throwable error) {
          System.out.println("ERROR " + error);
          done.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
          done.complete(null);
        }
      });
      done.get(300, TimeUnit.SECONDS);
      System.out.println("DONE tag=" + tag + " rpcs=" + tot[0] + " cells=" + tot[1] + " ser=" + tot[2] + " heap="
        + tot[3] + " maxSer=" + tot[4] + " ms=" + (System.currentTimeMillis() - t0));
    }
  }
}
