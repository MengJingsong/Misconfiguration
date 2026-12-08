package bigchal;
import java.lang.management.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hbase.thirdparty.io.netty.util.internal.PlatformDependent;
public class SaslProbe {
  static long direct() {
    long d = PlatformDependent.usedDirectMemory();
    if (d >= 0) return d;
    for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
      if ("direct".equals(b.getName())) return b.getMemoryUsed();
    return -1;
  }
  // A9 (2026-12-08): facts taken from the whole, untruncated failure chain of the last run
  static String rejectText = "-";
  static long remoteMsgLen = -1, maxXRun = -1;
  static String oom = "none";
  static void analyse(Throwable e) {
    java.util.regex.Pattern rp = java.util.regex.Pattern.compile(
      "(Sasl challenge too large\\(\\d+\\), max allowed is \\d+|Exception (message|class name) length too large\\(\\d+\\), max allowed is \\d+)");
    java.util.Set<Throwable> seen = java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<>());
    java.util.Deque<Throwable> q = new java.util.ArrayDeque<>();
    q.add(e);
    while (!q.isEmpty()) {
      Throwable x = q.poll();
      if (x == null || !seen.add(x)) continue;
      String m = String.valueOf(x.getMessage());
      java.util.regex.Matcher mm = rp.matcher(m);
      if ("-".equals(rejectText) && mm.find()) rejectText = mm.group(1);
      if (x.getClass().getName().equals("org.apache.hadoop.ipc.RemoteException")) remoteMsgLen = Math.max(remoteMsgLen, m.length());
      int run = 0;
      for (int i = 0; i < m.length(); i++) { run = m.charAt(i) == 'x' ? run + 1 : 0; if (run > maxXRun) maxXRun = run; }
      if (x.getClass().getSimpleName().contains("OutOf") || m.contains("OutOfDirectMemoryError") || m.contains("OutOfMemoryError")) oom = x.getClass().getSimpleName();
      if (x.getCause() != null) q.add(x.getCause()); // A12 (2026-12-08): ArrayDeque rejects null
      for (Throwable s : x.getSuppressed()) q.add(s);
    }
  }
  static long jdkDirect() {
    for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
      if ("direct".equals(b.getName())) return b.getMemoryUsed();
    return -1;
  }
  static String run(String impl, String mode, int n) {
    Configuration c = HBaseConfiguration.create();
    c.set(BigChallengeAuth.MODE_KEY, mode);
    c.setInt(BigChallengeAuth.BYTES_KEY, n);
    if ("blocking".equals(impl)) c.set("hbase.rpc.client.impl", "org.apache.hadoop.hbase.ipc.BlockingRpcClient");
    c.setInt("hbase.client.retries.number", 1);
    c.setInt("hbase.rpc.timeout", 20000);
    c.setInt("hbase.client.operation.timeout", 30000);
    c.setInt("hbase.client.meta.operation.timeout", 30000);
    try (Connection conn = ConnectionFactory.createConnection(c);
      Table t = conn.getTable(TableName.META_TABLE_NAME)) {
      t.get(new Get(Bytes.toBytes("bigchal-probe")));
      return "OK";
    } catch (Throwable e) {
      analyse(e);
      StringBuilder sb = new StringBuilder("FAIL");
      for (Throwable x = e; x != null; x = x.getCause()) {
        String m = String.valueOf(x.getMessage());
        sb.append(" | ").append(x.getClass().getSimpleName()).append(": ")
          .append(m.length() > 300 ? m.substring(0, 300) + "...(len=" + m.length() + ")" : m);
      }
      return sb.toString().replace('\n', ' ');
    }
  }
  public static void main(String[] a) throws Exception {
    String impl = a[0], mode = a[1]; int n = Integer.parseInt(a[2]);
    System.out.println("WARMUP " + run(impl, "challenge", 0));
    rejectText = "-"; remoteMsgLen = -1; maxXRun = -1; oom = "none";
    System.out.println("ENV alloc=" + org.apache.hbase.thirdparty.io.netty.buffer.ByteBufAllocator.DEFAULT.getClass().getName()
      + " nettyDirectCounter=" + (PlatformDependent.usedDirectMemory() >= 0) + " nettyMaxDirect=" + PlatformDependent.maxDirectMemory()
      + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
    System.runFinalization(); System.gc(); System.runFinalization(); System.gc(); Thread.sleep(500);
    List<MemoryPoolMXBean> heap = new ArrayList<>();
    long oldBase = 0, heapBase = 0;
    for (MemoryPoolMXBean p : ManagementFactory.getMemoryPoolMXBeans()) {
      if (p.getType() != MemoryType.HEAP) continue;
      heap.add(p); p.resetPeakUsage();
      long u = p.getUsage().getUsed(); heapBase += u;
      if (p.getName().contains("Old") || p.getName().contains("Tenured")) oldBase += u;
    }
    BigChallengeSaslClient.MAX_SEEN.set(-1);
    long directBase = direct();
    AtomicLong directPeak = new AtomicLong(directBase);
    long jdkBase = jdkDirect();
    AtomicLong jdkPeak = new AtomicLong(jdkBase);
    Thread s = new Thread(() -> {
      while (!Thread.currentThread().isInterrupted()) {
        directPeak.accumulateAndGet(direct(), Math::max);
        jdkPeak.accumulateAndGet(jdkDirect(), Math::max);
        try { Thread.sleep(1); } catch (InterruptedException e) { return; }
      }
    });
    s.setDaemon(true); s.start();
    String outcome = run(impl, mode, n);
    s.interrupt(); s.join();
    long oldPeak = 0, heapPeak = 0;
    for (MemoryPoolMXBean p : heap) {
      long u = p.getPeakUsage().getUsed(); heapPeak += u;
      if (p.getName().contains("Old") || p.getName().contains("Tenured")) oldPeak += u;
    }
    System.out.printf("PROBE impl=%s mode=%s n=%d maxChallengeSeen=%d oldGenPeakDelta=%d "
      + "heapPeakDelta=%d directBase=%d directPeakDelta=%d jdkDirectPeakDelta=%d rejectText=[%s] "
      + "remoteMsgLen=%d maxXRun=%d oom=%s outcome=%s%n", impl, mode, n,
      BigChallengeSaslClient.MAX_SEEN.get(), oldPeak - oldBase, heapPeak - heapBase,
      directBase, directPeak.get() - directBase, jdkPeak.get() - jdkBase, rejectText, remoteMsgLen,
      maxXRun, oom, outcome);
  }
}
