// hbase:B2 known-answer dump for hprof_big.py: thread "KA-holder" holds char[3 MiB] (6 MiB) in a local and a String
// whose value is char[2 MiB] (4 MiB); a static holds byte[5 MiB]; a garbage byte[7 MiB] is unreachable. Prints its
// pid and waits for the file in arg 0 (the dump is taken with jmap -dump:format=b,file=... <pid>, all objects).
import java.io.File;
public class KnownAnswer {
  static byte[] STATIC = new byte[5 << 20];
  public static void main(String[] a) throws Exception {
    final File stop = new File(a[0]);
    byte[] garbage = new byte[7 << 20];
    garbage = null;
    Thread t = new Thread(() -> {
      char[] local = new char[3 << 20];
      char[] v = new char[2 << 20];
      java.util.Arrays.fill(v, 'x');
      String s = new String(v);
      v = null;
      try { while (!stop.exists()) Thread.sleep(100); } catch (InterruptedException e) { }
      System.out.println(local.length + s.length());
    }, "KA-holder");
    t.start();
    System.out.println("PID " + java.lang.management.ManagementFactory.getRuntimeMXBean().getName());
    t.join();
  }
}
