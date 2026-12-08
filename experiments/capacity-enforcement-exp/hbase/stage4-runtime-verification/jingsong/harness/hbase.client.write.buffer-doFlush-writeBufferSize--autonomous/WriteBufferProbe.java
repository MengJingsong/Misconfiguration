package org.apache.hadoop.hbase.client;

import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

public class WriteBufferProbe extends Configured implements Tool {
  static long usedAfterGc() throws Exception {
    System.gc(); Thread.sleep(200); System.gc(); Thread.sleep(200);
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  public int run(String[] a) throws Exception {
    long totalBytes = Long.parseLong(a[0]);   // target sum of estimated heap, e.g. 536870912
    long cpEvery = Long.parseLong(a[1]);      // checkpoint every this many estimated bytes, e.g. 33554432
    int pauseSec = Integer.parseInt(a[2]);    // pause at each checkpoint for jcmd, e.g. 8
    byte[] cf = Bytes.toBytes("f"), cq = Bytes.toBytes("q"), v = new byte[10240];
    new java.util.Random(42).nextBytes(v);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    try (Connection conn = ConnectionFactory.createConnection(getConf())) {
      BufferedMutatorImpl m = (BufferedMutatorImpl) conn.getBufferedMutator(TableName.valueOf("wbcap"));
      System.out.printf("START pid=%s L=%d%n", pid, m.getWriteBufferSize());
      System.out.printf("JVM maxMemory=%d gc=%s args=%s%n", Runtime.getRuntime().maxMemory(), // A6(b)
        ManagementFactory.getGarbageCollectorMXBeans().stream().map(b -> b.getName()).collect(java.util.stream.Collectors.toList()),
        ManagementFactory.getRuntimeMXBean().getInputArguments());
      for (int i = 0; i < 100; i++) m.mutate(new Put(Bytes.toBytes(String.format("warm%04d", i))).addColumn(cf, cq, v));
      m.flush();
      Thread.sleep(5000); // A6(a): settle before the baseline
      long b0 = usedAfterGc();
      long h = new Put(Bytes.toBytes(String.format("row%09d", 0))).addColumn(cf, cq, v).heapSize();
      long n = totalBytes / h, perCp = Math.max(1, cpEvery / h);
      System.out.printf("BASE b0=%d h=%d n=%d perCp=%d%n", b0, h, n, perCp);
      for (long i = 1; i <= n; i++) {
        m.mutate(new Put(Bytes.toBytes(String.format("row%09d", i))).addColumn(cf, cq, v));
        if (i % perCp == 0) {
          long cur = m.getCurrentWriteBufferSize();
          long used = usedAfterGc();
          System.out.printf("CP k=%d written=%d cur=%d used=%d delta=%d%n", i / perCp, i * h, cur, used, used - b0);
          System.out.printf("PAUSE k=%d pid=%s%n", i / perCp, pid); System.out.flush();
          Thread.sleep(pauseSec * 1000L);
        }
      }
      m.close();
      long bEnd = usedAfterGc(); // A6(c): diagnostic only
      System.out.printf("END bEnd=%d deltaEnd=%d%n", bEnd, bEnd - b0);
      System.out.println("DONE");
    }
    return 0;
  }
  public static void main(String[] a) throws Exception {
    System.exit(ToolRunner.run(HBaseConfiguration.create(), new WriteBufferProbe(), a));
  }
}
