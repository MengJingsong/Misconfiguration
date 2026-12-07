// C5 arm L (design §2.5, supporting): stock DFSClient writers with dfs.client-write-packet-size = 16777216.
// For i = 1..N: create /tmp/c5/w<i> (block size 33554432), write 16,646,656 B (one full first packet), hflush, keep open.
// Phases as XceiverStall: A until N or the first writer whose write/hflush fails; P hold `hold` s, one new writer every
// `post` s; R close all (60 s limit), wait `recover` s.
// Usage: java HflushWriters --nn hdfs://H:8020 --n N --gap 0.25 --hold 300 --post 5 --recover 60 --log writers.jsonl
import java.io.*;
import java.net.URI;
import java.util.*;
import java.util.concurrent.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;

public class HflushWriters {
  static PrintWriter LOG;
  static synchronized void log(String s) { LOG.println(s); LOG.flush(); }
  static double now() { return System.currentTimeMillis() / 1000.0; }
  static String q(String s) { return "\"" + String.valueOf(s).replace("\\", "\\\\").replace("\"", "'").replace("\n", " ") + "\""; }
  static final int BYTES = 32513 * 512; // 16,646,656
  static byte[] buf = new byte[BYTES];
  static List<FSDataOutputStream> open = new ArrayList<>();

  public static void main(String[] a) throws Exception {
    Map<String, String> o = new HashMap<>();
    for (int k = 0; k + 1 < a.length; k += 2) o.put(a[k].replaceFirst("^--", ""), a[k + 1]);
    String nn = o.get("nn");
    int n = Integer.parseInt(o.getOrDefault("n", "1"));
    double gap = Double.parseDouble(o.getOrDefault("gap", "0.25"));
    int hold = Integer.parseInt(o.getOrDefault("hold", "300"));
    double post = Double.parseDouble(o.getOrDefault("post", "5"));
    int recover = Integer.parseInt(o.getOrDefault("recover", "60"));
    LOG = new PrintWriter(new FileWriter(o.get("log"), true));
    Configuration conf = new Configuration();
    conf.set("fs.defaultFS", nn);
    conf.setInt("dfs.client-write-packet-size", 16777216);
    FileSystem fs = FileSystem.get(URI.create(nn), conf);
    new Random(1).nextBytes(buf);
    log("{\"ev\":\"start\",\"t\":" + now() + ",\"n\":" + n + ",\"packet\":" + conf.get("dfs.client-write-packet-size") + "}");
    int fails = 0, i;
    String stop = "cap";
    for (i = 1; i <= n; i++) {
      if (!one(fs, i, "A")) { fails++; stop = "writer_fail"; break; }
      Thread.sleep((long) (gap * 1000));
    }
    if (i > n) i = n;
    log("{\"ev\":\"phaseA_end\",\"t\":" + now() + ",\"sent\":" + i + ",\"stop\":" + q(stop) + ",\"open\":" + open.size() + "}");
    double pEnd = now() + hold, next = post > 0 ? now() + post : Double.MAX_VALUE; int j = i;
    while (now() < pEnd) {
      if (now() >= next) { j++; if (!one(fs, j, "P")) fails++; next += post; }
      Thread.sleep(200);
    }
    log("{\"ev\":\"phaseP_end\",\"t\":" + now() + ",\"opened_total\":" + j + ",\"open\":" + open.size() + ",\"fails\":" + fails + "}");
    ExecutorService ex = Executors.newFixedThreadPool(32);
    List<Future<?>> fl = new ArrayList<>();
    for (FSDataOutputStream s : open) fl.add(ex.submit(() -> { try { s.close(); } catch (Throwable e) { } }));
    long deadline = System.currentTimeMillis() + 60000; int closed = 0;
    for (Future<?> f : fl) try { f.get(Math.max(1, deadline - System.currentTimeMillis()), TimeUnit.MILLISECONDS); closed++; } catch (Exception e) { }
    log("{\"ev\":\"phaseR_closed\",\"t\":" + now() + ",\"closed\":" + closed + ",\"of\":" + open.size() + "}");
    Thread.sleep(recover * 1000L);
    log("{\"ev\":\"end\",\"t\":" + now() + ",\"sent\":" + i + ",\"opened_total\":" + j + ",\"fails\":" + fails + ",\"stop_reason\":" + q(stop) + "}");
    System.out.println("sent=" + i + " opened_total=" + j + " fails=" + fails + " stop=" + stop);
    System.exit(0);
  }

  static boolean one(FileSystem fs, int i, String phase) {
    double t0 = now();
    FSDataOutputStream s = null;
    try {
      s = fs.create(new Path("/tmp/c5/w" + i), true, 4096, (short) 1, 33554432L);
      s.write(buf);
      s.hflush();
      open.add(s);
      log("{\"ev\":\"open\",\"t\":" + t0 + ",\"i\":" + i + ",\"phase\":" + q(phase) + ",\"ms\":" + (long) ((now() - t0) * 1000) + "}");
      return true;
    } catch (Throwable e) {
      log("{\"ev\":\"writer_fail\",\"t\":" + now() + ",\"i\":" + i + ",\"phase\":" + q(phase) + ",\"ms\":" + (long) ((now() - t0) * 1000)
          + ",\"err\":" + q(e.toString()) + "}");
      if (s != null) { final FSDataOutputStream ss = s; Thread t = new Thread(() -> { try { ss.close(); } catch (Throwable x) { } }); t.setDaemon(true); t.start(); }
      return false;
    }
  }
}
