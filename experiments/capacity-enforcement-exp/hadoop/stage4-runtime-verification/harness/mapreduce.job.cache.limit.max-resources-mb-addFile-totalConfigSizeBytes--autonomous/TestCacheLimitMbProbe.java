package org.apache.hadoop.mapreduce;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.ContentSummary;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.Test;

/** Stage-4 probe (o49): mapreduce.job.cache.limit.max-resources-mb, B2 + A1-A3. Prints readings; never asserts. */
public class TestCacheLimitMbProbe {
  static final long MIB = 1048576L;
  static MiniDFSCluster cluster;
  static FileSystem dfs;
  static FileSystem localFs;
  static File data;
  static File res;

  static void mk(String name, long size, long seed) throws IOException {
    File f = new File(res, name);
    Random r = new Random(seed);
    byte[] buf = new byte[65536];
    long left = size;
    try (FileOutputStream o = new FileOutputStream(f)) {
      while (left > 0) {
        r.nextBytes(buf);
        int n = (int) Math.min(buf.length, left);
        o.write(buf, 0, n);
        left -= n;
      }
    }
    System.out.println("CACHELIM-FILE," + name + "," + f.length());
  }

  @BeforeClass
  public static void setUp() throws Exception {
    data = new File(System.getenv().getOrDefault("CACHELIM_DATA", "target/cachelim-data"));
    res = new File(data, "res");
    res.mkdirs();
    Configuration conf = new Configuration();
    cluster = new MiniDFSCluster.Builder(conf, new File(data, "dfs")).numDataNodes(1).build();
    cluster.waitActive();
    dfs = cluster.getFileSystem();
    localFs = FileSystem.getLocal(conf);
    for (int i = 1; i <= 7; i++) {
      mk("f" + i, 16 * MIB, 1000 + i);
    }
    mk("job.jar", MIB, 2000);
    mk("fX", 15728640L, 3000);
    mk("fXp", 15728641L, 3001);
    System.out.println("CACHELIM-JVM," + System.getProperty("java.version") + "," + Runtime.getRuntime().maxMemory());
  }

  @AfterClass
  public static void tearDown() {
    if (cluster != null) {
      cluster.shutdown();
    }
  }

  static String uri(String name) {
    return new File(res, name).toURI().toString();
  }

  static long len(Path p) throws IOException {
    return dfs.exists(p) ? dfs.getContentSummary(p).getLength() : 0;
  }

  void arm(String arm, long limitMb, String... files) throws Exception {
    Configuration conf = new Configuration(cluster.getConfiguration(0));
    Job job = Job.getInstance(conf);
    Configuration jc = job.getConfiguration();
    jc.setLong(MRJobConfig.MAX_RESOURCES_MB, limitMb);
    jc.setInt(MRJobConfig.MAX_RESOURCES, 0);
    jc.setLong(MRJobConfig.MAX_SINGLE_RESOURCE_MB, 0);
    jc.setInt(Job.SUBMIT_REPLICATION, 1);
    List<String> uris = new ArrayList<>();
    long sum = 0;
    for (String f : files) {
      uris.add(uri(f));
      sum += localFs.getFileStatus(new Path(uri(f))).getLen();
    }
    jc.set("tmpfiles", String.join(",", uris));
    job.setJar(uri("job.jar"));
    sum += localFs.getFileStatus(new Path(uri("job.jar"))).getLen();
    JobResourceUploader up = new JobResourceUploader(dfs, false);
    Path submitDir = new Path("/staging/" + arm);
    String outcome = "accepted";
    String msg = "";
    String top = "";
    try {
      up.uploadResources(job, submitDir);
    } catch (IOException e) {
      outcome = "IOException";
      msg = String.valueOf(e.getMessage()).replace(',', ';');
      StackTraceElement s = e.getStackTrace()[0];
      top = s.getClassName() + "#" + s.getMethodName() + ":" + s.getLineNumber();
    }
    ContentSummary cs = dfs.exists(submitDir) ? dfs.getContentSummary(submitDir) : null;
    long staged = cs == null ? 0 : cs.getLength();
    long space = cs == null ? 0 : cs.getSpaceConsumed();
    long filesLen = len(new Path(submitDir, "files"));
    long jarLen = len(new Path(submitDir, "job.jar"));
    System.out.println("CACHELIM," + arm + "," + limitMb + "," + sum + "," + (limitMb * MIB) + "," + outcome + ","
        + msg + "," + top + "," + staged + "," + space + "," + filesLen + "," + jarLen
        + ",readLimit=" + jc.getLong(MRJobConfig.MAX_RESOURCES_MB, -1));
  }

  @Test
  public void probe() throws Exception {
    String[] arms = {"U64", "A64", "O64", "O2-64", "O64@0", "A16", "O16", "A128", "O128", "O128@0"};
    for (String a : arms) {
      try {
        switch (a) {
          case "U64": arm(a, 64, "f1", "f2", "f3"); break;
          case "A64": arm(a, 64, "f1", "f2", "f3", "fX"); break;
          case "O64": arm(a, 64, "f1", "f2", "f3", "fXp"); break;
          case "O2-64": arm(a, 64, "fXp", "f1", "f2", "f3"); break;
          case "O64@0": arm(a, 0, "f1", "f2", "f3", "fXp"); break;
          case "A16": arm(a, 16, "fX"); break;
          case "O16": arm(a, 16, "fXp"); break;
          case "A128": arm(a, 128, "f1", "f2", "f3", "f4", "f5", "f6", "f7", "fX"); break;
          case "O128": arm(a, 128, "f1", "f2", "f3", "f4", "f5", "f6", "f7", "fXp"); break;
          case "O128@0": arm(a, 0, "f1", "f2", "f3", "f4", "f5", "f6", "f7", "fXp"); break;
          default: throw new IllegalStateException(a);
        }
      } catch (Throwable t) {
        System.out.println("CACHELIM-ERROR," + a + "," + t);
        t.printStackTrace(System.out);
      }
    }
    System.out.println("CACHELIM-DONE");
  }
}
