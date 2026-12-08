import java.net.URI;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

/**
 * B30 builder: S1's/B9's BuildConcat with one change: <name> may be a comma-separated list of target names, built one
 * after the other in the same JVM and directory (B30 G: f00,...,f99, each total 10,000 = 1 + one concat of 9,999).
 * S1 builder (copied unchanged from B9; S1 design §2.5): stock FileSystem API, run with HADOOP_USER_NAME=attacker.
 * Creates <dir>/<name> with 1 byte (one 1-byte block), then repeats: P threads write k one-byte files
 * <dir>/s<batch>-<i> (create, write 1 byte, close; default block size and site replication), then
 * fs.concat(target, srcs) with those k paths, k = min(batch, total - blocks). Ends with exactly `total` blocks.
 * Usage: BuildConcat <fsUri> <dir> <name> <total> <batch> <threads> [maxHours]
 * If the projected build after the first 20,000 files exceeds maxHours (3), total is lowered to 2^19 (design §2.5).
 * One JSON line per batch on stdout (epoch ms in "t").
 */
public class BuildConcat {
  static void log(String ev, String kv) {
    System.out.println("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"" + ev + "\"" + (kv.isEmpty() ? "" : "," + kv) + "}");
    System.out.flush();
  }

  public static void main(String[] a) throws Exception {
    URI uri = new URI(a[0]); String dir = a[1];
    long total0 = Long.parseLong(a[3]); int batch = Integer.parseInt(a[4]); int P = Integer.parseInt(a[5]);
    double maxHours = a.length > 6 ? Double.parseDouble(a[6]) : 3.0;
    Configuration conf = new Configuration();
    conf.set("dfs.client.block.write.locateFollowingBlock.initial.delay.ms", "20");
    final FileSystem fs = FileSystem.get(uri, conf);
    ExecutorService ex = Executors.newFixedThreadPool(P, r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    for (String name : a[2].split(",")) {
    long total = total0;
    final Path target = new Path(dir, name);
    if (!fs.exists(target)) {
      try (FSDataOutputStream o = fs.create(target, false)) { o.write(1); }
      log("target_created", "\"path\":\"" + target + "\"");
    }
    // leftovers of an interrupted batch are deleted (each batch's sources are all concatenated or none)
    for (org.apache.hadoop.fs.FileStatus st : fs.listStatus(new Path(dir)))
      if (st.getPath().getName().startsWith("s")) fs.delete(st.getPath(), false);
    long blocks = fs.getFileStatus(target).getLen();
    log("start", "\"blocks\":" + blocks + ",\"total\":" + total + ",\"batch\":" + batch + ",\"threads\":" + P);
    long t0 = System.currentTimeMillis(); long files = 0; int b = 0; boolean checked = false;
    while (blocks < total) {
      final int k = (int) Math.min(batch, total - blocks);
      final String[] srcs = new String[k];
      final AtomicLong errs = new AtomicLong();
      long tb = System.currentTimeMillis();
      List<Future<?>> fu = new ArrayList<>();
      final int bb = b;
      for (int i = 0; i < k; i++) {
        final int ii = i;
        srcs[i] = dir + "/s" + bb + "-" + i;
        fu.add(ex.submit(() -> {
          Path p = new Path(srcs[ii]);
          for (int tr = 0; ; tr++) {
            try (FSDataOutputStream o = fs.create(p, true)) { o.write(1); return null; }
            catch (Exception e) { errs.incrementAndGet(); if (tr >= 60) throw e; Thread.sleep(500L * Math.min(tr + 1, 6)); }
          }
        }));
      }
      for (Future<?> f : fu) f.get();
      long tw = System.currentTimeMillis();
      Path[] ps = new Path[k]; for (int i = 0; i < k; i++) ps[i] = new Path(srcs[i]);
      String cerr = "";
      try { fs.concat(target, ps); }
      catch (Exception e) { cerr = e.getClass().getName() + ": " + String.valueOf(e.getMessage()).replace('"', '\'').replace('\n', ' '); }
      long tc = System.currentTimeMillis();
      long nb = fs.getFileStatus(target).getLen();
      files += k;
      log("batch", "\"b\":" + b + ",\"k\":" + k + ",\"write_ms\":" + (tw - tb) + ",\"files_per_s\":" + (k * 1000L / Math.max(1, tw - tb))
          + ",\"concat_ms\":" + (tc - tw) + ",\"blocks\":" + nb + ",\"write_retries\":" + errs.get()
          + (cerr.isEmpty() ? "" : ",\"concat_error\":\"" + cerr + "\""));
      if (!cerr.isEmpty()) { log("stop", "\"reason\":\"concat_error\",\"blocks\":" + nb); ex.shutdownNow(); System.exit(3); }
      blocks = nb; b++;
      if (!checked && files >= 20000) {
        checked = true;
        double rate = files * 1000.0 / (System.currentTimeMillis() - t0);
        double projH = total / rate / 3600.0;
        log("rate_check", "\"files\":" + files + ",\"files_per_s\":" + String.format("%.1f", rate) + ",\"projected_h\":" + String.format("%.2f", projH));
        if (projH > maxHours && total > 524288) { total = 524288; log("lowered_total", "\"total\":" + total); }
      }
    }
    log("done", "\"name\":\"" + name + "\",\"blocks\":" + blocks + ",\"len\":" + fs.getFileStatus(target).getLen() + ",\"files\":" + files + ",\"elapsed_s\":" + (System.currentTimeMillis() - t0) / 1000);
    }
    ex.shutdown();
    System.exit(0);
  }
}
