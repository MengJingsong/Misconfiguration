// Stage-4 o45 flood client (B3a as amended A5; adapted from order 44's QFill). Usage:
//   Flood <N> <valueBytes> <rowPrefix> <holdSeconds>   |   Flood --selftest
// One AsyncConnection (hbase.client.retries.number=0, rpc/operation timeout 900 s); the region location is fetched once
// (warm) and all N Put objects (one shared value array) are built BEFORE the burst; then N AsyncTable.put are issued
// without waiting (holdSeconds < 0: sequential, each put waits for the previous one; used for warm-ups). Every 5 s up
// to holdSeconds it prints one FLOOD HOLD line; then it waits for all futures (<= 900 s) and prints FLOOD FINAL.
// Failures are classified: tooBigLen (CallQueueTooBigException "too many items queued", the length check),
// tooBigBytes (CallQueueTooBigException "max.callqueue.size too small", the byte check), tooBigOther, other.
package o45;
import java.util.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class Flood {
  static final AtomicInteger ok = new AtomicInteger(), len = new AtomicInteger(), bytes = new AtomicInteger(),
      tbo = new AtomicInteger(), other = new AtomicInteger(), done = new AtomicInteger();
  static volatile String firstOther = "", firstLen = "", firstBytes = "";
  static String classify(Throwable e) {
    for (Throwable t = e; t != null; t = t.getCause()) {
      String n = t.getClass().getName(), m = String.valueOf(t.getMessage());
      if (t instanceof org.apache.hadoop.ipc.RemoteException) n = ((org.apache.hadoop.ipc.RemoteException) t).getClassName();
      boolean tb = n.endsWith(".CallQueueTooBigException") || m.contains("CallQueueTooBigException") || m.contains("Call queue is full");
      if (tb) {
        if (m.contains("too many items queued")) return "tooBigLen";
        if (m.contains("max.callqueue.size too small")) return "tooBigBytes";
        if (n.endsWith(".CallQueueTooBigException")) {
          // the message may sit on a nested cause: keep looking, else tooBigOther
          for (Throwable u = t.getCause(); u != null && u != u.getCause(); u = u.getCause()) {
            String mu = String.valueOf(u.getMessage());
            if (mu.contains("too many items queued")) return "tooBigLen";
            if (mu.contains("max.callqueue.size too small")) return "tooBigBytes";
          }
          return "tooBigOther";
        }
      }
      if (t.getCause() == t) break;
    }
    return "other";
  }
  static void line(String tag, int n, long t0) {
    System.out.println("FLOOD " + tag + " epoch=" + System.currentTimeMillis() / 1000.0 + " t=" + (System.currentTimeMillis() - t0) / 1000
      + " sent=" + n + " ok=" + ok.get() + " tooBigLen=" + len.get() + " tooBigBytes=" + bytes.get() + " tooBigOther=" + tbo.get()
      + " other=" + other.get() + " pending=" + (n - done.get()));
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    if (a.length == 1 && a[0].equals("--selftest")) {
      String lenMsg = "Call queue is full on h,16020,1, too many items queued ?";
      String byteMsg = "Call queue is full on h,16020,1, is hbase.ipc.server.max.callqueue.size too small?";
      Throwable[] cases = {
        new RetriesExhaustedException("Failed after attempts=1, exceptions: x, org.apache.hadoop.hbase.CallQueueTooBigException: " + lenMsg, new CallQueueTooBigException(lenMsg)),
        new java.io.IOException(new org.apache.hadoop.hbase.ipc.RemoteWithExtrasException("org.apache.hadoop.hbase.CallQueueTooBigException", byteMsg, false)),
        new CompletionException(new CallQueueTooBigException(byteMsg)),
        new CallQueueTooBigException("no text"),
        new java.io.IOException("Call to host failed on local exception"),
        new DoNotRetryIOException("queue is not full") };
      String[] expect = { "tooBigLen", "tooBigBytes", "tooBigBytes", "tooBigOther", "other", "other" };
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
    byte[] value = new byte[vb]; new Random(45).nextBytes(value);
    byte[] fam = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    TableName tn = TableName.valueOf("gate");
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      HRegionLocation loc = conn.getRegionLocator(tn).getRegionLocation(Bytes.toBytes(pre)).get();
      System.out.println("FLOOD location " + loc);
      AsyncTable<AdvancedScanResultConsumer> t = conn.getTable(tn);
      List<Put> puts = new ArrayList<>(n);
      for (int i = 0; i < n; i++) puts.add(new Put(Bytes.toBytes(String.format("%s%05d", pre, i))).addColumn(fam, q, value));
      List<CompletableFuture<Void>> fs = new ArrayList<>(n);
      final long t0 = System.currentTimeMillis();
      System.out.println("FLOOD START epoch=" + t0 / 1000.0 + " n=" + n + " valueBytes=" + vb + " prefix=" + pre + " hold=" + hold);
      for (int i = 0; i < n; i++) {
        if (hold < 0 && i > 0) {
          try { fs.get(i - 1).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted */ }
        }
        CompletableFuture<Void> f = t.put(puts.get(i));
        f.whenComplete((r, e) -> {
          if (e == null) ok.incrementAndGet();
          else {
            String c = classify(e);
            if (c.equals("tooBigLen")) { len.incrementAndGet(); if (firstLen.isEmpty()) firstLen = String.valueOf(e); }
            else if (c.equals("tooBigBytes")) { bytes.incrementAndGet(); if (firstBytes.isEmpty()) firstBytes = String.valueOf(e); }
            else if (c.equals("tooBigOther")) tbo.incrementAndGet();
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
      System.out.println("FLOOD HOLD_END epoch=" + System.currentTimeMillis() / 1000.0);
      try { CompletableFuture.allOf(fs.toArray(new CompletableFuture[0])).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted per future */ }
      line("FINAL", n, t0);
      puts.clear();
      System.out.println("FLOOD firstLen=" + firstLen.replace('\n', ' '));
      System.out.println("FLOOD firstBytes=" + firstBytes.replace('\n', ' '));
      System.out.println("FLOOD firstOther=" + firstOther.replace('\n', ' '));
    }
    System.exit(0);
  }
}
