import java.net.URI;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

/**
 * B30 builder of w/wide (design §2.3, §2.5): one ordinary output stream, no concat. Stock FileSystem API, run with
 * HADOOP_USER_NAME=attacker. fs.create(path, overwrite, 65536, replication 1, blockSize) and nBlocks x blockSize bytes,
 * then close(). The block size 1,048,576 = dfs.namenode.fs-limits.min-block-size is an ordinary create() argument;
 * nBlocks 10,000 = max-blocks-per-file (the 10,000th addBlock is allowed: the check is `length >= max`).
 * Usage: WriteWide <fsUri> <path> <nBlocks> <blockSize>. One JSON line per 1,000 blocks and at the end.
 */
public class WriteWide {
  static void log(String ev, String kv) {
    System.out.println("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"" + ev + "\"" + (kv.isEmpty() ? "" : "," + kv) + "}");
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    URI uri = new URI(a[0]); Path p = new Path(a[1]);
    long n = Long.parseLong(a[2]); long bs = Long.parseLong(a[3]);
    Configuration conf = new Configuration();
    conf.set("dfs.client.block.write.locateFollowingBlock.initial.delay.ms", "20");
    FileSystem fs = FileSystem.get(uri, conf);
    byte[] buf = new byte[1 << 20];
    for (int i = 0; i < buf.length; i++) buf[i] = (byte) i;
    long t0 = System.currentTimeMillis();
    log("start", "\"path\":\"" + p + "\",\"blocks\":" + n + ",\"blockSize\":" + bs);
    try (FSDataOutputStream o = fs.create(p, true, 65536, (short) 1, bs)) {
      long total = n * bs, done = 0;
      while (done < total) {
        int k = (int) Math.min(buf.length, total - done);
        o.write(buf, 0, k); done += k;
        if (done % (1000L * bs) == 0) log("progress", "\"bytes\":" + done + ",\"blocks\":" + (done / bs) + ",\"s\":" + (System.currentTimeMillis() - t0) / 1000);
      }
    }
    long len = fs.getFileStatus(p).getLen();
    int nb = fs.getFileBlockLocations(p, 0, len).length;
    log("done", "\"len\":" + len + ",\"blocks\":" + nb + ",\"elapsed_s\":" + (System.currentTimeMillis() - t0) / 1000);
    System.exit(0);
  }
}
