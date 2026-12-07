package org.apache.hadoop.mapreduce;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hdfs.HdfsConfiguration;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.mapred.JobConf;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.Test;

/**
 * Stage-4 probe (case o48, mapreduce.job.cache.limit.max-single-resource-mb).
 * Prints one S4U line per case (A2); asserts nothing so every case runs.
 */
public class TestSingleResourceLimitProbe {
  private static MiniDFSCluster dfs;
  private static FileSystem remoteFs;
  private static File probeDir;

  static class RecordingUploader extends JobResourceUploader {
    final List<Long> lens = new ArrayList<>();
    int dirs = 0;
    RecordingUploader(FileSystem fs) { super(fs, false); }
    @Override
    FileStatus getFileStatus(Map<URI, FileStatus> statCache,
        Configuration job, Path p) throws IOException {
      FileStatus st = super.getFileStatus(statCache, job, p);
      if (st.isDirectory()) { dirs++; } else { lens.add(st.getLen()); }
      return st;
    }
  }

  @BeforeClass
  public static void setup() throws IOException {
    Configuration c = new HdfsConfiguration();
    c.setInt("dfs.replication", 1);
    dfs = new MiniDFSCluster.Builder(c).numDataNodes(1).format(true).build();
    dfs.waitActive();
    remoteFs = dfs.getFileSystem();
    probeDir = new File(System.getProperty("test.build.dir", "target/test-dir"), "probe").getAbsoluteFile();
    probeDir.mkdirs();
    System.out.println("S4U-JVM,maxMemory=" + Runtime.getRuntime().maxMemory()
        + ",java=" + System.getProperty("java.version"));
  }

  @AfterClass
  public static void teardown() {
    if (dfs != null) { dfs.shutdown(); }
  }

  private static File sparse(String name, long len) throws IOException {
    File f = new File(probeDir, name);
    f.getParentFile().mkdirs();
    try (RandomAccessFile r = new RandomAccessFile(f, "rw")) { r.setLength(len); }
    return f;
  }

  private static long dnUsed() throws IOException {
    return dfs.getDataNodes().get(0).getFSDataset().getDfsUsed();
  }

  private void runCase(String name, long limitMb, String tmpfiles, String sizes) throws Exception {
    JobConf jc = new JobConf();
    jc.set("fs.defaultFS", remoteFs.getUri().toString());
    jc.setLong(MRJobConfig.MAX_SINGLE_RESOURCE_MB, limitMb);
    jc.setInt(MRJobConfig.MAX_RESOURCES, 0);
    jc.setLong(MRJobConfig.MAX_RESOURCES_MB, 0);
    jc.setInt("mapreduce.client.submit.file.replication", 1);
    jc.set("tmpfiles", tmpfiles);
    Job job = Job.getInstance(jc);
    Configuration jconf = job.getConfiguration();
    System.out.println("S4U-CONF," + name + "," + jconf.getInt(MRJobConfig.MAX_RESOURCES, -1)
        + "," + jconf.getLong(MRJobConfig.MAX_RESOURCES_MB, -1)
        + "," + jconf.getLong(MRJobConfig.MAX_SINGLE_RESOURCE_MB, -1));
    job.setJobID(new JobID("4848", name.hashCode() & 0xffff));
    Path submitDir = new Path("/staging/job_" + name);
    long used0 = dnUsed();
    RecordingUploader up = new RecordingUploader(remoteFs);
    boolean ok = false;
    String msg = "";
    try {
      up.uploadResources(job, submitDir);
      ok = true;
    } catch (IOException e) {
      msg = e.getMessage();
    }
    long staged = remoteFs.exists(submitDir) ? remoteFs.getContentSummary(submitDir).getLength() : 0;
    long used1 = dnUsed();
    long max = 0;
    StringBuilder lens = new StringBuilder();
    for (long l : up.lens) { max = Math.max(max, l); lens.append(lens.length() == 0 ? "" : "|").append(l); }
    System.out.println("S4U," + name + "," + limitMb + "," + sizes + "," + ok + "," + max + "," + lens
        + "," + up.dirs + "," + staged + "," + (used1 - used0) + "," + msg.replace(',', ';'));
    // A11: submitDir kept (no async block deletion inside a later case)
  }

  private static String uri(File f) { return f.toURI().toString(); }

  @Test
  public void probe() throws Exception {
    File u1a = sparse("u1a.bin", 1048575L), u1b = sparse("u1b.bin", 1048576L), u1c = sparse("u1c.bin", 1048577L);
    File u2a = sparse("u2a.bin", 67108863L), u2b = sparse("u2b.bin", 67108864L), u2c = sparse("u2c.bin", 67108865L);
    File big = sparse("big.bin", 268435456L);
    File m65 = sparse("m65.bin", 68157440L), m1 = sparse("m1.bin", 1048576L);
    File dir = new File(probeDir, "dir48");
    for (int i = 0; i < 4; i++) { sparse("dir48/f" + i + ".bin", 50331648L); }

    runCase("U1a", 1, uri(u1a), "1048575");
    runCase("U1b", 1, uri(u1b), "1048576");
    runCase("U1c", 1, uri(u1c), "1048577");
    runCase("U2a", 64, uri(u2a), "67108863");
    runCase("U2b", 64, uri(u2b), "67108864");
    runCase("U2c", 64, uri(u2c), "67108865");
    runCase("U2d", 64, uri(big), "268435456");
    runCase("U3", 0, uri(big), "268435456");
    runCase("U4a", 64, uri(m65) + "," + uri(m1), "68157440|1048576");
    runCase("U4b", 64, uri(m1) + "," + uri(m65), "1048576|68157440");
    runCase("U5", 64, dir.toURI().toString().replaceAll("/$", ""), "4x50331648");
    Path hBig = new Path("/res/big.bin");
    remoteFs.copyFromLocalFile(new Path(uri(big)), hBig);
    System.out.println("S4U-U6PUT,len=" + remoteFs.getFileStatus(hBig).getLen() + ",dnUsed=" + dnUsed());
    runCase("U6", 64, remoteFs.makeQualified(hBig).toString(), "hdfs:268435456");
    System.out.println("S4U-END");
  }
}
