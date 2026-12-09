// Stage-4 o53 driver QueueFlood (adapted from the o51 QueueFlood, itself from the o43 CqFlood; B3a/B3c as amended A5/A6).
// Usage: QueueFlood <N> <C> <valueBytes> <rowPrefix> <holdSeconds> [maxOutstanding] [burst2AtSeconds]
//      | QueueFlood --selftest
// o53 change: burst2AtSeconds > 0 -> at t0 + burst2AtSeconds a SECOND burst of N puts (rows <rowPrefix>b%05d) is issued
// on the same connection(s), so "rejections keep rising while the queue stays at its plateau" is observable
// (QF BURST2 lines before/after it). Totals in QF FINAL cover both bursts (sent = 2N).
// Opens C AsyncConnections (retries 0, operation/RPC timeout 900 s); fetches the region location once per connection;
// then issues N AsyncTable.put of rows <rowPrefix>%05d (family f, qualifier q, value = one shared array of valueBytes
// random bytes) round-robin over the connections without waiting (holdSeconds < 0: sequential, each put waits for the
// previous; maxOutstanding > 0: at most that many puts in flight). Every 5 s for holdSeconds it prints one counter line
// "QF HOLD ..."; then it waits for all futures (<= 900 s) and prints "QF FINAL ...".
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class QueueFlood {
  static final AtomicInteger ok = new AtomicInteger(), tooBig = new AtomicInteger(), tooBigBytes = new AtomicInteger(),
      dropped = new AtomicInteger(), other = new AtomicInteger(), done = new AtomicInteger();
  static volatile String firstOther = "", firstTooBig = "", firstTooBigBytes = "";
  /** tooBigBytes: CallQueueTooBigException whose message names max.callqueue.size (the byte check);
   *  tooBig: any other CallQueueTooBigException / "Call queue is full"; dropped: CallDroppedException; else other. */
  static String classify(Throwable e) {
    boolean tb = false, bytes = false, dr = false;
    for (Throwable t = e; t != null; t = t.getCause()) {
      String n = t.getClass().getName(), m = String.valueOf(t.getMessage());
      if (n.endsWith(".CallQueueTooBigException") || m.contains("Call queue is full")) tb = true;
      if (m.contains("max.callqueue.size too small")) bytes = true;
      if (n.endsWith(".CallDroppedException")) dr = true;
      if (t.getCause() == t) break;
    }
    return tb ? (bytes ? "tooBigBytes" : "tooBig") : dr ? "dropped" : "other";
  }
  static void line(String tag, int n, long t0) {
    System.out.println("QF " + tag + " epoch=" + System.currentTimeMillis() / 1000.0 + " t=" + (System.currentTimeMillis() - t0) / 1000
      + " sent=" + n + " done_ok=" + ok.get() + " rejected_tooBig=" + (tooBig.get() + tooBigBytes.get())
      + " tooBig_bytes=" + tooBigBytes.get() + " dropped=" + dropped.get() + " other=" + other.get()
      + " pending=" + (n - done.get()));
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    if (a.length == 1 && a[0].equals("--selftest")) {
      Throwable[] cases = { new CallQueueTooBigException("x"),
        new RetriesExhaustedException("Failed after attempts=1", new CallQueueTooBigException("Call queue is full on h,1,2, too many items queued ?")),
        new java.io.IOException(new org.apache.hadoop.hbase.ipc.RemoteWithExtrasException(
          "org.apache.hadoop.hbase.CallQueueTooBigException", "Call queue is full on x, too many items queued ?", false)),
        new java.io.IOException(new org.apache.hadoop.hbase.ipc.RemoteWithExtrasException(
          "org.apache.hadoop.hbase.CallQueueTooBigException", "Call queue is full on x, is hbase.ipc.server.max.callqueue.size too small?", false)),
        new CompletionException(new CallDroppedException("Call dropped")),
        new java.io.IOException("Call to host failed on local exception"),
        new DoNotRetryIOException("queue is not full") };
      String[] expect = { "tooBig", "tooBig", "tooBig", "tooBigBytes", "dropped", "other", "other" };
      boolean all = true;
      for (int i = 0; i < cases.length; i++) {
        String got = classify(cases[i]);
        all &= got.equals(expect[i]);
        System.out.println("SELFTEST case" + i + " expect=" + expect[i] + " got=" + got + " " + (got.equals(expect[i]) ? "OK" : "FAIL"));
      }
      System.out.println("SELFTEST " + (all ? "ALL OK" : "FAILED"));
      System.exit(all ? 0 : 1);
    }
    final int n = Integer.parseInt(a[0]); int nc = Integer.parseInt(a[1]); int vb = Integer.parseInt(a[2]);
    String pre = a[3]; int hold = Integer.parseInt(a[4]); int maxOut = a.length > 5 ? Integer.parseInt(a[5]) : 0;
    int b2 = a.length > 6 ? Integer.parseInt(a[6]) : 0;
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 0);
    conf.setInt("hbase.rpc.timeout", 900000);
    conf.setInt("hbase.client.operation.timeout", 900000);
    byte[] value = new byte[vb]; new Random(53).nextBytes(value);
    byte[] fam = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    TableName tn = TableName.valueOf("cq");
    List<AsyncConnection> conns = new ArrayList<>();
    try {
      List<AsyncTable<AdvancedScanResultConsumer>> tabs = new ArrayList<>();
      for (int c = 0; c < nc; c++) {
        AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get();
        conns.add(conn);
        HRegionLocation loc = conn.getRegionLocator(tn).getRegionLocation(Bytes.toBytes(pre)).get();
        System.out.println("QF location conn=" + c + " " + loc);
        tabs.add(conn.getTable(tn));
      }
      final Semaphore sem = new Semaphore(maxOut > 0 ? maxOut : Integer.MAX_VALUE);
      List<CompletableFuture<Void>> fs = new ArrayList<>(n);
      final long t0 = System.currentTimeMillis();
      System.out.println("QF START epoch=" + t0 / 1000.0 + " n=" + n + " conns=" + nc + " valueBytes=" + vb + " prefix=" + pre
        + " hold=" + hold + " maxOutstanding=" + maxOut + " burst2At=" + b2);
      for (int i = 0; i < n; i++) {
        if (hold < 0 && i > 0) {
          try { fs.get(i - 1).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted */ }
        }
        sem.acquire();
        CompletableFuture<Void> f = tabs.get(i % nc).put(new Put(Bytes.toBytes(String.format("%s%05d", pre, i))).addColumn(fam, q, value));
        f.whenComplete((r, e) -> {
          if (e == null) ok.incrementAndGet();
          else {
            String c = classify(e);
            if (c.equals("tooBig")) { tooBig.incrementAndGet(); if (firstTooBig.isEmpty()) firstTooBig = String.valueOf(e); }
            else if (c.equals("tooBigBytes")) { tooBigBytes.incrementAndGet(); if (firstTooBigBytes.isEmpty()) firstTooBigBytes = String.valueOf(e); }
            else if (c.equals("dropped")) dropped.incrementAndGet();
            else { other.incrementAndGet(); if (firstOther.isEmpty()) firstOther = String.valueOf(e); }
          }
          done.incrementAndGet();
          sem.release();
        });
        fs.add(f);
      }
      line("SENT", n, t0);
      int sent = n;
      boolean b2done = b2 <= 0;
      for (int s = 5; s <= hold; s += 5) {
        long w = t0 + s * 1000L - System.currentTimeMillis();
        if (w > 0) Thread.sleep(w);
        line("HOLD", sent, t0);
        if (!b2done && s + 5 > b2) {
          long w2 = t0 + b2 * 1000L - System.currentTimeMillis();
          if (w2 > 0) Thread.sleep(w2);
          line("BURST2_BEFORE", sent, t0);
          for (int i = 0; i < n; i++) {
            sem.acquire();
            CompletableFuture<Void> f = tabs.get(i % nc).put(new Put(Bytes.toBytes(String.format("%sb%05d", pre, i))).addColumn(fam, q, value));
            f.whenComplete((r, e) -> {
              if (e == null) ok.incrementAndGet();
              else {
                String c = classify(e);
                if (c.equals("tooBig")) { tooBig.incrementAndGet(); if (firstTooBig.isEmpty()) firstTooBig = String.valueOf(e); }
                else if (c.equals("tooBigBytes")) { tooBigBytes.incrementAndGet(); if (firstTooBigBytes.isEmpty()) firstTooBigBytes = String.valueOf(e); }
                else if (c.equals("dropped")) dropped.incrementAndGet();
                else { other.incrementAndGet(); if (firstOther.isEmpty()) firstOther = String.valueOf(e); }
              }
              done.incrementAndGet();
              sem.release();
            });
            fs.add(f);
          }
          sent += n;
          line("BURST2_SENT", sent, t0);
          b2done = true;
        }
      }
      System.out.println("QF HOLD_END epoch=" + System.currentTimeMillis() / 1000.0);
      try { CompletableFuture.allOf(fs.toArray(new CompletableFuture[0])).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted per future */ }
      line("FINAL", sent, t0);
      System.out.println("QF firstTooBig=" + firstTooBig.replace('\n', ' '));
      System.out.println("QF firstTooBigBytes=" + firstTooBigBytes.replace('\n', ' '));
      System.out.println("QF firstOther=" + firstOther.replace('\n', ' '));
    } finally {
      for (AsyncConnection c : conns) c.close();
    }
    System.exit(0);
  }
}
