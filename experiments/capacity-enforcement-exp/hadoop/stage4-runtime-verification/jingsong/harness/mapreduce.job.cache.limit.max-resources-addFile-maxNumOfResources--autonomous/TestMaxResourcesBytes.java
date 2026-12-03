package org.apache.hadoop.mapreduce;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Random;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.Test;

/**
 * Stage-4 unit tier for order 50 (mapreduce.job.cache.limit.max-resources), B2 + A2 of 2026-12-03.
 * Records, per arm, whether uploadResources accepts or rejects the job and how many bytes land in HDFS
 * staging (logical) and in the DataNode's block files (real disk). Asserts nothing.
 */
public class TestMaxResourcesBytes {
  private static final long MIB = 1048576L;
  private static MiniDFSCluster dfs;
  private static FileSystem dfsFs;
  private static File root;
  private static File jar;

  @BeforeClass
  public static void setup() throws IOException {
    root = new File(System.getProperty("o50.root", "target/o50-tmp"));
    root.mkdirs();
    Configuration conf = new Configuration();
    dfs = new MiniDFSCluster.Builder(conf).numDataNodes(1).format(true).build();
    dfs.waitActive();
    dfsFs = dfs.getFileSystem();
    jar = new File(root, "o50-job.jar");
    try (JarOutputStream jos = new JarOutputStream(new FileOutputStream(jar))) {
      jos.putNextEntry(new JarEntry("o50/data.bin"));
      byte[] b = new byte[1024];
      new Random(1).nextBytes(b);
      jos.write(b);
      jos.closeEntry();
    }
    System.out.println("O50-SETUP,dfs=" + dfsFs.getUri() + ",dataDir=" + dfs.getDataDirectory()
        + ",jarBytes=" + jar.length() + ",maxMemory=" + Runtime.getRuntime().maxMemory()
        + ",java=" + System.getProperty("java.version"));
  }

  @AfterClass
  public static void teardown() {
    if (dfs != null) {
      dfs.shutdown();
    }
  }

  private static long blockBytes(File d) {
    long s = 0;
    File[] fs = d.listFiles();
    if (fs == null) {
      return 0;
    }
    for (File f : fs) {
      if (f.isDirectory()) {
        s += blockBytes(f);
      } else if (f.getName().matches("blk_-?[0-9]+")) {
        s += f.length();
      }
    }
    return s;
  }

  private static File makeFile(File f, long mib) throws IOException {
    byte[] buf = new byte[(int) MIB];
    new Random(50).nextBytes(buf);
    try (FileOutputStream os = new FileOutputStream(f)) {
      for (long i = 0; i < mib; i++) {
        os.write(buf);
      }
      os.getFD().sync();
    }
    return f;
  }

  private void run(int n, int k, long s, long cap) throws Exception {
    File in = new File(root, "in");
    in.mkdirs();
    StringBuilder tmpfiles = new StringBuilder();
    for (int i = 1; i <= 3; i++) {
      File f = makeFile(new File(in, "f" + i), s);
      if (i > 1) {
        tmpfiles.append(',');
      }
      tmpfiles.append(f.toURI().toString());
    }
    Configuration conf = new Configuration(dfsFs.getConf());
    conf.set("fs.defaultFS", dfsFs.getUri().toString());
    conf.setInt(MRJobConfig.MAX_RESOURCES, k);
    if (cap > 0) {
      conf.setLong(MRJobConfig.MAX_RESOURCES_MB, cap);
    }
    conf.set("tmpfiles", tmpfiles.toString());
    Job job = Job.getInstance(conf);
    job.setJar(jar.getAbsolutePath());
    job.setJobID(new JobID("o50", n));
    Path staging = new Path("/staging/o50-" + n);
    String outcome = "accepted";
    String msg = "-";
    try {
      new JobResourceUploader(dfsFs, false).uploadResources(job, staging);
    } catch (IOException e) {
      outcome = "rejected";
      msg = e.getClass().getSimpleName() + ": " + e.getMessage();
    } catch (Throwable t) {
      outcome = "error";
      msg = t.getClass().getName() + ": " + t.getMessage();
    }
    long stagingBytes = dfsFs.exists(staging) ? dfsFs.getContentSummary(staging).getLength() : 0;
    long dn = blockBytes(new File(dfs.getDataDirectory()));
    System.out.println("O50," + n + "," + k + "," + s + "," + cap + "," + outcome + "," + stagingBytes + ","
        + dn + "," + jar.length() + "," + msg.replace(',', ';'));
    dfsFs.delete(staging, true);
    for (int i = 1; i <= 3; i++) {
      new File(in, "f" + i).delete();
    }
    long end = System.currentTimeMillis() + 60000;
    while (blockBytes(new File(dfs.getDataDirectory())) > 0 && System.currentTimeMillis() < end) {
      Thread.sleep(500);
    }
    System.out.println("O50-DRAIN," + n + ",dnBlockBytesAfterDelete=" + blockBytes(new File(dfs.getDataDirectory())));
  }

  @Test
  public void testArms() throws Exception {
    run(1, 0, 1, 0);
    run(2, 0, 16, 0);
    run(3, 0, 128, 0);
    run(4, 4, 1, 0);
    run(5, 4, 16, 0);
    run(6, 4, 128, 0);
    run(7, 8, 128, 0);
    run(8, 3, 1, 0);
    run(9, 0, 16, 100);
    run(10, 0, 128, 100);
  }
}
