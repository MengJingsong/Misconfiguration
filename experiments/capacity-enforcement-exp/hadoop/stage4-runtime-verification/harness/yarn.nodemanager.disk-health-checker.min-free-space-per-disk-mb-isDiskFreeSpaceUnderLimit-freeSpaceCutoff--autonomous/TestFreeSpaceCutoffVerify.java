/*
 * Stage-4 unit tier, Hadoop capacity-enforcement-exp order 61 (Jingsong, 2026-12-05).
 * Case: yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff
 * B2b-B2e as amended by A1-A3. The test prints readings only (lines starting "FSV,"); the verdict is
 * computed from them by unit-eval.py against B2f/B2g (A2/A3). It fails only on an exception.
 * The test directory (-Dverify.dir) must be on a dedicated ext2 (-m 0) loop filesystem.
 */
package org.apache.hadoop.yarn.server.nodemanager;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.lang.reflect.Field;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.junit.Test;

public class TestFreeSpaceCutoffVerify {
  private static final long MIB = 1024L * 1024L;
  private final String dirName = System.getProperty("verify.dir");

  /** The helper's exact computation (DirectoryCollection.java:576). */
  private long operand(File d) {
    return d.getUsableSpace() / (1024 * 1024);
  }

  private static Object field(Object o, String name) throws Exception {
    Field f = DirectoryCollection.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }

  private void writeMiB(File f, int mib) throws IOException {
    byte[] buf = new byte[(int) MIB];
    try (FileOutputStream out = new FileOutputStream(f)) {
      for (int i = 0; i < mib; i++) {
        out.write(buf);
      }
      out.getFD().sync();
    }
  }

  private void truncateMiB(File f, int mib) throws IOException {
    try (RandomAccessFile raf = new RandomAccessFile(f, "rw")) {
      raf.setLength(mib * MIB);
      raf.getFD().sync();
    }
  }

  /** One reading: operand before checkDirs, the cutoff in effect, then the dir lists. */
  private void check(DirectoryCollection dc, String step, String dir, long low, long high)
      throws Exception {
    File d = new File(dir);
    boolean wasGood = dc.getGoodDirs().contains(dir);
    long inEffect = wasGood ? low : high;
    long op = operand(d);
    long bytes = d.getUsableSpace();
    dc.checkDirs();
    long opAfter = operand(d);
    List<String> good = dc.getGoodDirs();
    List<String> full = dc.getFullDirs();
    List<String> failed = dc.getFailedDirs();
    DirectoryCollection.DiskErrorInformation info = dc.getDirectoryErrorInfo(dir);
    String cause = info == null ? "-" : String.valueOf(info.cause);
    String msg = info == null ? "-" : info.message.replace(',', ';');
    System.out.println("FSV," + step + ",low=" + low + ",high=" + high + ",wasGood=" + wasGood
        + ",cutoffInEffect=" + inEffect + ",operand=" + op + ",usableBytes=" + bytes
        + ",operandAfter=" + opAfter + ",good=" + good.size() + ",full=" + full.size()
        + ",failed=" + failed.size() + ",cause=" + cause + ",msg=" + msg
        + ",opLtCutoff=" + (op < inEffect));
  }

  private DirectoryCollection newDc(String dir, long low, long high, String label)
      throws Exception {
    // Same constructor as LocalDirsHandlerService (:166-172); 100F/100F leaves only the
    // ">= 100 %" part of the utilization check, which a disk with free space never meets.
    DirectoryCollection dc = new DirectoryCollection(new String[] {dir}, 100F, 100F, low, high);
    System.out.println("FSV-DC," + label + ",low=" + low + ",high=" + high
        + ",cutoffLow=" + dc.getDiskUtilizationSpaceCutoffLow()
        + ",cutoffHigh=" + dc.getDiskUtilizationSpaceCutoffHigh()
        + ",diskFreeSpaceThresholdEnabled=" + field(dc, "diskFreeSpaceThresholdEnabled")
        + ",diskUtilizationThresholdEnabled=" + field(dc, "diskUtilizationThresholdEnabled"));
    return dc;
  }

  @Test
  public void testFreeSpaceCutoff() throws Exception {
    if (dirName == null) {
      throw new IllegalStateException("-Dverify.dir not set");
    }
    File root = new File(dirName);
    File dcDir = new File(root, "dc");
    dcDir.mkdirs();
    String dir = dcDir.getAbsolutePath();
    File fill = new File(root, "fill.bin");
    fill.delete();
    System.out.println("FSV-ENV,java=" + System.getProperty("java.version") + ",maxMemory="
        + Runtime.getRuntime().maxMemory() + ",dir=" + dir + ",totalBytes=" + root.getTotalSpace()
        + ",usableBytes=" + root.getUsableSpace() + ",F0=" + operand(root));

    // Step 2: L = 0 (control; the strict comparison can never fire).
    long fs = operand(root);
    DirectoryCollection dc = newDc(dir, 0, 0, "step2");
    check(dc, "2a-pre", dir, 0, 0);
    writeMiB(fill, 512);
    check(dc, "2b-written", dir, 0, 0);
    fill.delete();
    check(dc, "2c-deleted", dir, 0, 0);

    // Step 3: L = H = Fs - 256.
    fs = operand(root);
    long l = fs - 256;
    dc = newDc(dir, l, l, "step3,Fs=" + fs);
    check(dc, "3a-pre", dir, l, l);
    writeMiB(fill, 512);
    check(dc, "3b-written", dir, l, l);
    fill.delete();
    check(dc, "3c-deleted", dir, l, l);

    // Step 4: L = Fs + 1 (full without any write); 4b: L = Fs (strict boundary, stays good).
    fs = operand(root);
    dc = newDc(dir, fs + 1, fs + 1, "step4,Fs=" + fs);
    check(dc, "4a-Fs+1", dir, fs + 1, fs + 1);
    fs = operand(root);
    dc = newDc(dir, fs, fs, "step4b,Fs=" + fs);
    check(dc, "4b-Fs", dir, fs, fs);

    // Step 5: hysteresis, L = Fs - 256, H = Fs - 128.
    fs = operand(root);
    l = fs - 256;
    long h = fs - 128;
    dc = newDc(dir, l, h, "step5,Fs=" + fs);
    check(dc, "5a-pre", dir, l, h);
    writeMiB(fill, 512);
    check(dc, "5b-written", dir, l, h);
    truncateMiB(fill, 200);
    check(dc, "5c-truncated200", dir, l, h);
    fill.delete();
    check(dc, "5d-deleted", dir, l, h);

    // Step 6 (sub-test 2): LocalDirsHandlerService with the yarn-site key, L = Fs - 256.
    fs = operand(root);
    l = fs - 256;
    Configuration conf = new YarnConfiguration();
    conf.set(YarnConfiguration.NM_LOCAL_DIRS, new File(root, "local").getAbsolutePath());
    conf.set(YarnConfiguration.NM_LOG_DIRS, new File(root, "logs").getAbsolutePath());
    conf.setLong(YarnConfiguration.NM_MIN_PER_DISK_FREE_SPACE_MB, l);
    conf.setFloat(YarnConfiguration.NM_MAX_PER_DISK_UTILIZATION_PERCENTAGE, 100F);
    LocalDirsHandlerService svc = new LocalDirsHandlerService();
    svc.init(conf); // runs checkDirs() once (:254); the timer starts only in serviceStart
    report(svc, "6a-init", root, l);
    writeMiB(fill, 512);
    long op = operand(root);
    svc.checkDirs();
    report(svc, "6b-written,operandBefore=" + op, root, l);
    fill.delete();
    op = operand(root);
    svc.checkDirs();
    report(svc, "6c-deleted,operandBefore=" + op, root, l);
    svc.stop();
    System.out.println("FSV-END");
  }

  private void report(LocalDirsHandlerService svc, String step, File root, long l) {
    String alloc;
    try {
      Path p = svc.getLocalPathForWrite("fsv-probe");
      alloc = "ok:" + p;
    } catch (IOException e) {
      alloc = "IOException:" + e.getMessage().replace(',', ';');
    }
    System.out.println("FSV-SVC," + step + ",L=" + l + ",operandNow=" + operand(root)
        + ",localDirs=" + svc.getLocalDirs().size() + ",logDirs=" + svc.getLogDirs().size()
        + ",areDisksHealthy=" + svc.areDisksHealthy() + ",getLocalPathForWrite=" + alloc
        + ",report=" + svc.getDisksHealthReport(false).replace(',', ';'));
  }
}
