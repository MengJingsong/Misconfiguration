// Instrument check (before the freeze, order 29): the unit test's liveTotal() method (jcmd <self> GC.class_histogram
// Total) on a known answer: retain one 50 MiB byte[] -> delta must be ~52,428,816 B; drop it -> back to ~0.
import java.io.*; import java.lang.management.ManagementFactory;
public class InstCheckHist {
  static long liveTotal() throws Exception {
    System.runFinalization(); System.gc(); System.runFinalization(); System.gc();
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    Process p = new ProcessBuilder("/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd", pid, "GC.class_histogram").redirectErrorStream(true).start();
    long total = -1;
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"))) {
      String l; while ((l = r.readLine()) != null) { l = l.trim(); if (l.startsWith("Total")) { String[] f = l.split("\\s+"); total = Long.parseLong(f[f.length-1]); } }
    }
    p.waitFor(); return total;
  }
  static byte[] keep;
  public static void main(String[] a) throws Exception {
    liveTotal(); long t0 = liveTotal(); keep = new byte[50 << 20]; long t1 = liveTotal(); keep = null; long t2 = liveTotal();
    System.out.printf("INSTCHECK t0=%d t1=%d t2=%d d1=%d (expect 52428816) d2=%d (expect ~0)%n", t0, t1, t2, t1 - t0, t2 - t0);
  }
}
