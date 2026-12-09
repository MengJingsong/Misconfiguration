// Stage-4 o44 client (B3a as amended A4; adapted from o41's QFill). Usage: QFill <N> <valueBytes> <rowPrefix> <holdSeconds> | QFill --selftest
// One AsyncConnection; the region location is fetched once and all N Put objects are built BEFORE the burst; then N
// AsyncTable.put of rows <rowPrefix>%05d (family f, qualifier q, value = one shared array of valueBytes random bytes)
// are issued without waiting (holdSeconds < 0: sequential, each put waits for the previous one; used for warm-ups).
// Every 5 s for holdSeconds it prints one QFILL line (counters); then it waits for all futures (<= 900 s) and prints FINAL.
package qtest;
import java.util.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class QFill {
  static final AtomicInteger ok = new AtomicInteger(), tooBig = new AtomicInteger(), dropped = new AtomicInteger(),
      other = new AtomicInteger(), done = new AtomicInteger();
  static volatile String firstOther = "", firstTooBig = "";
  /** tooBig if the cause chain holds CallQueueTooBigException or "Call queue is full"; dropped if CallDroppedException. */
  static String classify(Throwable e) {
    boolean tb = false, dr = false;
    for (Throwable t = e; t != null; t = t.getCause()) {
      String n = t.getClass().getName(), m = String.valueOf(t.getMessage());
      if (n.endsWith(".CallQueueTooBigException") || m.contains("Call queue is full")) tb = true;
      if (n.endsWith(".CallDroppedException")) dr = true;
      if (t.getCause() == t) break;
    }
    return tb ? "tooBig" : dr ? "dropped" : "other";
  }
  static void line(String tag, int n, long t0) {
    System.out.println("QFILL " + tag + " epoch=" + System.currentTimeMillis() / 1000.0 + " t=" + (System.currentTimeMillis() - t0) / 1000
      + " sent=" + n + " done_ok=" + ok.get() + " rejected_tooBig=" + tooBig.get() + " dropped=" + dropped.get()
      + " other=" + other.get() + " pending=" + (n - done.get()));
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    if (a.length == 1 && a[0].equals("--selftest")) {
      Throwable[] cases = { new CallQueueTooBigException("x"),
        new RetriesExhaustedException("Failed after attempts=1", new CallQueueTooBigException("Call queue is full on h,1,2, too many items queued ?")),
        new java.io.IOException(new org.apache.hadoop.hbase.ipc.RemoteWithExtrasException(
          "org.apache.hadoop.hbase.CallQueueTooBigException", "Call queue is full on x", false)),
        new CompletionException(new CallDroppedException("Call dropped")),
        new java.io.IOException("Call to host failed on local exception"),
        new DoNotRetryIOException("queue is not full") };
      String[] expect = { "tooBig", "tooBig", "tooBig", "dropped", "other", "other" };
      boolean all = true;
      for (int i = 0; i < cases.length; i++) {
        String got = classify(cases[i]);
        all &= got.equals(expect[i]);
        System.out.println("SELFTEST case" + i + " expect=" + expect[i] + " got=" + got + " " + (got.equals(expect[i]) ? "OK" : "FAIL"));
      }
      System.out.println("SELFTEST " + (all ? "ALL OK" : "FAILED"));
      System.exit(all ? 0 : 1);
    }
    final int n = Integer.parseInt(a[0]); int vb = Integer.parseInt(a[1]); String pre = a[2]; int hold = Integer.parseInt(a[3]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 0);
    conf.setInt("hbase.rpc.timeout", 900000);
    conf.setInt("hbase.client.operation.timeout", 900000);
    byte[] value = new byte[vb]; new Random(44).nextBytes(value);
    byte[] fam = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    TableName tn = TableName.valueOf("qtest");
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      HRegionLocation loc = conn.getRegionLocator(tn).getRegionLocation(Bytes.toBytes(pre)).get();
      System.out.println("QFILL location " + loc);
      AsyncTable<AdvancedScanResultConsumer> t = conn.getTable(tn);
      List<Put> puts = new ArrayList<>(n);
      for (int i = 0; i < n; i++) puts.add(new Put(Bytes.toBytes(String.format("%s%05d", pre, i))).addColumn(fam, q, value));
      List<CompletableFuture<Void>> fs = new ArrayList<>(n);
      final long t0 = System.currentTimeMillis();
      System.out.println("QFILL START epoch=" + t0 / 1000.0 + " n=" + n + " valueBytes=" + vb + " prefix=" + pre + " hold=" + hold);
      for (int i = 0; i < n; i++) {
        if (hold < 0 && i > 0) { // sequential mode (warm-up): wait for the previous put first
          try { fs.get(i - 1).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted */ }
        }
        CompletableFuture<Void> f = t.put(puts.get(i));
        f.whenComplete((r, e) -> {
          if (e == null) ok.incrementAndGet();
          else {
            String c = classify(e);
            if (c.equals("tooBig")) { tooBig.incrementAndGet(); if (firstTooBig.isEmpty()) firstTooBig = String.valueOf(e); }
            else if (c.equals("dropped")) dropped.incrementAndGet();
            else { other.incrementAndGet(); if (firstOther.isEmpty()) firstOther = String.valueOf(e); }
          }
          done.incrementAndGet();
        });
        fs.add(f);
      }
      line("SENT", n, t0);
      for (int s = 5; s <= hold; s += 5) {
        long w = t0 + s * 1000L - System.currentTimeMillis();
        if (w > 0) Thread.sleep(w);
        line("HOLD", n, t0);
      }
      System.out.println("QFILL HOLD_END epoch=" + System.currentTimeMillis() / 1000.0);
      try { CompletableFuture.allOf(fs.toArray(new CompletableFuture[0])).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted per future */ }
      line("FINAL", n, t0);
      puts.clear();
      System.out.println("QFILL firstTooBig=" + firstTooBig.replace('\n', ' '));
      System.out.println("QFILL firstOther=" + firstOther.replace('\n', ' '));
    }
    System.exit(0);
  }
}
