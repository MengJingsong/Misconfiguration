import java.net.URI;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.ContentSummary;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

/** V3 golden-image builder (design §2.5), adapted from U6's MkTree. Run as HADOOP_USER_NAME=mallory after the superuser
 *  created /user/mallory (owner mallory). Creates /user/mallory/empty and /user/mallory/t/dNNNN/eNNNN
 *  (D x E leaf directories) with T threads (FileSystem.mkdirs), then prints getContentSummary of both.
 *  Usage: MkTree <fsuri> <D> <E> <threads> */
public class MkTree {
  public static void main(String[] a) throws Exception {
    final URI uri = new URI(a[0]); final int D = Integer.parseInt(a[1]); final int E = Integer.parseInt(a[2]);
    final int T = Integer.parseInt(a[3]);
    final Configuration conf = new Configuration();
    final FileSystem fs0 = FileSystem.get(uri, conf);
    fs0.mkdirs(new Path("/user/mallory/empty"));
    long t0 = System.currentTimeMillis();
    ExecutorService ex = Executors.newFixedThreadPool(T);
    final AtomicLong done = new AtomicLong();
    for (int t = 0; t < T; t++) {
      final int tt = t;
      ex.submit(() -> {
        try {
          FileSystem fs = FileSystem.newInstance(uri, conf);
          for (int d = tt; d < D; d += T) {
            String dp = String.format("/user/mallory/t/d%04d", d);
            if (!fs.mkdirs(new Path(dp))) throw new RuntimeException("mkdirs " + dp);
            for (int e = 0; e < E; e++) {
              if (!fs.mkdirs(new Path(dp + String.format("/e%04d", e)))) throw new RuntimeException("mkdirs " + dp + " " + e);
            }
            long c = done.incrementAndGet();
            if (c % 50 == 0) System.out.println("dirs_done " + c + " ms " + (System.currentTimeMillis() - t0));
          }
          fs.close();
        } catch (Exception e) { e.printStackTrace(); System.exit(2); }
        return null;
      });
    }
    ex.shutdown(); ex.awaitTermination(2, TimeUnit.HOURS);
    System.out.println("mktree_ms " + (System.currentTimeMillis() - t0));
    long c0 = System.currentTimeMillis();
    ContentSummary cs = fs0.getContentSummary(new Path("/user/mallory/t"));
    System.out.println("cs(/user/mallory/t) dirs " + cs.getDirectoryCount() + " files " + cs.getFileCount() + " ms "
        + (System.currentTimeMillis() - c0));
    ContentSummary ce = fs0.getContentSummary(new Path("/user/mallory/empty"));
    System.out.println("cs(/user/mallory/empty) dirs " + ce.getDirectoryCount());
    long want = 1L + D + (long) D * E;
    if (cs.getDirectoryCount() != want || ce.getDirectoryCount() != 1) { System.out.println("CHECK FAILED want " + want); System.exit(1); }
    fs0.close();
  }
}
