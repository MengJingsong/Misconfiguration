// Stage-4 o46 client (B3a QueueFill as amended A5). Usage: QueueFill <N> <S> <tag> <holdSeconds> | QueueFill --selftest
// One AsyncConnection; AsyncAdmin with maxAttempts 1 (no retry, A5), rpc/operation timeout 900 s. Issues N createTable
// calls of qfill_<tag>_<i> (family f, table value PAD = one shared random byte[S]) without waiting (holdSeconds < 0:
// sequential, each waits for the previous one; used for the warm-up). Every 5 s for holdSeconds it prints a QFILL HOLD
// line with the counters; then waits for all futures (<= 900 s) and prints FINAL, one OUTCOME line per call, and
// "SUMMARY N S held tooBig other" (tooBig = tooBigLen + tooBigSize).
// Classification by the cause chain (class names and messages): "harness: refused" -> held; "Call queue is full" with
// "too many items queued" -> tooBigLen, with "max.callqueue.size" -> tooBigSize, otherwise -> tooBigLen if the chain holds
// CallQueueTooBigException; anything else -> other (printed).
package qtest;
import java.util.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class QueueFill {
  static final AtomicInteger held = new AtomicInteger(), tooBigLen = new AtomicInteger(), tooBigSize = new AtomicInteger(),
      other = new AtomicInteger(), created = new AtomicInteger(), done = new AtomicInteger();
  static final ConcurrentLinkedQueue<String> outcomes = new ConcurrentLinkedQueue<>();
  static volatile String firstOther = "", firstTooBig = "";
  static String classify(Throwable e) {
    boolean h = false, cq = false, len = false, size = false;
    for (Throwable t = e; t != null; t = t.getCause()) {
      String m = t.getClass().getName() + ": " + t.getMessage();
      if (m.contains("harness: refused")) h = true;
      if (m.contains("CallQueueTooBigException") || m.contains("Call queue is full")) cq = true;
      if (m.contains("too many items queued")) len = true;
      if (m.contains("max.callqueue.size")) size = true;
      if (t.getCause() == t) break;
    }
    if (h) return "held";
    if (cq) return size && !len ? "tooBigSize" : "tooBigLen";
    return "other";
  }
  static void line(String tag, int n, long t0) {
    System.out.println("QFILL " + tag + " epoch=" + System.currentTimeMillis() / 1000.0 + " t=" + (System.currentTimeMillis() - t0) / 1000
      + " sent=" + n + " held=" + held.get() + " tooBigLen=" + tooBigLen.get() + " tooBigSize=" + tooBigSize.get()
      + " other=" + other.get() + " created=" + created.get() + " pending=" + (n - done.get()));
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    if (a.length == 1 && a[0].equals("--selftest")) {
      Throwable[] cases = {
        new RetriesExhaustedException("Failed after attempts=1, exceptions:\n2026-12-08T00:00:00.000Z, java.io.IOException: org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on h,16000,1, too many items queued ?",
          new CallQueueTooBigException("Call queue is full on h,16000,1, too many items queued ?")),
        new java.io.IOException(new org.apache.hadoop.hbase.ipc.RemoteWithExtrasException(
          "org.apache.hadoop.hbase.CallQueueTooBigException", "Call queue is full on h,16000,1, is hbase.ipc.server.max.callqueue.size too small?", false)),
        new CompletionException(new org.apache.hadoop.hbase.ipc.RemoteWithExtrasException(
          "org.apache.hadoop.hbase.DoNotRetryIOException", "harness: refused qfill_A_3", false)),
        new CallQueueTooBigException("x"),
        new java.io.IOException("Call to address=h:16000 failed on local exception"),
        new DoNotRetryIOException("queue is not full; harness refused nothing") };
      String[] expect = { "tooBigLen", "tooBigSize", "held", "tooBigLen", "other", "other" };
      boolean all = true;
      for (int i = 0; i < cases.length; i++) {
        String got = classify(cases[i]);
        all &= got.equals(expect[i]);
        System.out.println("SELFTEST case" + i + " expect=" + expect[i] + " got=" + got + " " + (got.equals(expect[i]) ? "OK" : "FAIL"));
      }
      System.out.println("SELFTEST " + (all ? "ALL OK" : "FAILED"));
      System.exit(all ? 0 : 1);
    }
    final int n = Integer.parseInt(a[0]); int s = Integer.parseInt(a[1]); String tag = a[2]; int hold = Integer.parseInt(a[3]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 0);
    conf.setInt("hbase.rpc.timeout", 900000);
    conf.setInt("hbase.client.operation.timeout", 900000);
    byte[] pad = new byte[s]; new Random(46).nextBytes(pad);
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncAdmin admin = conn.getAdminBuilder().setMaxAttempts(1).setOperationTimeout(900, TimeUnit.SECONDS)
        .setRpcTimeout(900, TimeUnit.SECONDS).build();
      List<CompletableFuture<Void>> fs = new ArrayList<>(n);
      final long t0 = System.currentTimeMillis();
      System.out.println("QFILL START epoch=" + t0 / 1000.0 + " n=" + n + " S=" + s + " tag=" + tag + " hold=" + hold);
      for (int i = 0; i < n; i++) {
        if (hold < 0 && i > 0) { try { fs.get(i - 1).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted */ } }
        final String name = "qfill_" + tag + "_" + i;
        TableDescriptor desc = TableDescriptorBuilder.newBuilder(TableName.valueOf(name))
          .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f")).setValue(Bytes.toBytes("PAD"), pad).build();
        CompletableFuture<Void> f = admin.createTable(desc);
        f.whenComplete((r, e) -> {
          String c = e == null ? "created" : classify(e);
          switch (c) {
            case "held": held.incrementAndGet(); break;
            case "tooBigLen": tooBigLen.incrementAndGet(); if (firstTooBig.isEmpty()) firstTooBig = String.valueOf(e); break;
            case "tooBigSize": tooBigSize.incrementAndGet(); if (firstTooBig.isEmpty()) firstTooBig = String.valueOf(e); break;
            case "created": created.incrementAndGet(); break;
            default: other.incrementAndGet(); if (firstOther.isEmpty()) firstOther = String.valueOf(e);
          }
          outcomes.add("OUTCOME epoch=" + System.currentTimeMillis() / 1000.0 + " table=" + name + " class=" + c);
          done.incrementAndGet();
        });
        fs.add(f);
      }
      line("SENT", n, t0);
      for (int k = 5; k <= hold; k += 5) {
        long w = t0 + k * 1000L - System.currentTimeMillis();
        if (w > 0) Thread.sleep(w);
        line("HOLD", n, t0);
      }
      System.out.println("QFILL HOLD_END epoch=" + System.currentTimeMillis() / 1000.0);
      try { CompletableFuture.allOf(fs.toArray(new CompletableFuture[0])).get(900, TimeUnit.SECONDS); } catch (Exception e) { /* counted per future */ }
      line("FINAL", n, t0);
      for (String o : outcomes) System.out.println(o);
      System.out.println("QFILL firstTooBig=" + firstTooBig.replace('\n', ' '));
      System.out.println("QFILL firstOther=" + firstOther.replace('\n', ' '));
      System.out.println("SUMMARY N=" + n + " S=" + s + " held=" + held.get() + " tooBig=" + (tooBigLen.get() + tooBigSize.get())
        + " other=" + (other.get() + created.get()) + " tooBigLen=" + tooBigLen.get() + " tooBigSize=" + tooBigSize.get() + " created=" + created.get());
    }
    System.exit(0);
  }
}
