/*
 * Stage 4, case cdc_total_space-visitFile-size--autonomous (extension order 202), unit tier B2.
 * B2a verbatim, with amendments S4-A2 (override beforeTest/afterTest; println(String.format)) and
 * S4-A3 (apparent() via walkFileTree that continues past unreadable directories),
 * S4-A9 (cleanup restores write permission on U4's directory; PRE line lists foreign entries at each start),
 * S4-A10 (sub-directories of cdc_raw are removed before CommitLog.stopUnsafe, which deletes cdc_raw entries itself).
 */
package org.apache.cassandra.db.commitlog;

import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.*;

import org.apache.cassandra.ServerTestUtils;
import org.apache.cassandra.io.util.File;

import org.junit.After;
import org.junit.Assert;
import org.junit.Before;
import org.junit.BeforeClass;
import org.junit.Test;

import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.cql3.CQLTester;
import org.apache.cassandra.db.Keyspace;
import org.apache.cassandra.db.RowUpdateBuilder;
import org.apache.cassandra.exceptions.CDCWriteException;
import org.apache.cassandra.schema.TableMetadata;
import org.apache.cassandra.utils.DirectorySizeCalculator;

public class CDCCapProbeTest extends CQLTester
{
    static int SEG; // set after daemonInitialization; 5 MiB in test conf
    @BeforeClass public static void setUpClass()
    { ServerTestUtils.daemonInitialization(); SEG = DatabaseDescriptor.getCommitLogSegmentSize(); DatabaseDescriptor.setCDCEnabled(true);
      DatabaseDescriptor.setCDCTotalSpaceInMiB(1024); CQLTester.setUpClass(); }

    // S4-A2: override the annotated CQLTester methods (as CommitLogSegmentManagerCDCTest does) instead of adding new ones
    @Before @Override public void beforeTest() throws Throwable
    { CommitLog.instance.start(); super.beforeTest(); mgr().updateCDCTotalSize();
      // S4-A9: record that cdc_raw holds no foreign entry at the start of each method (B2h "starts from an empty cdc_raw")
      System.out.println(String.format("PRE foreign=%s", Arrays.toString(Arrays.stream(raw().tryList()).map(File::name).filter(n -> !n.startsWith("CommitLog-")).toArray()))); }
    @After @Override public void afterTest() throws Throwable
    { super.afterTest();
      // S4-A10: CommitLog.stopUnsafe(true) itself deletes every cdc_raw entry (CommitLog.java:553-556) and fails on U4's
      // non-empty directory, so restore permissions and remove sub-directories first
      for (File f : raw().tryList()) if (f.isDirectory()) { f.toJavaIOFile().setReadable(true); f.toJavaIOFile().setExecutable(true); f.toJavaIOFile().setWritable(true); f.deleteRecursive(); }
      CommitLog.instance.stopUnsafe(true);
      for (File f : raw().tryList()) { if (f.isDirectory()) { f.toJavaIOFile().setReadable(true); f.toJavaIOFile().setExecutable(true); f.toJavaIOFile().setWritable(true); /* S4-A9 */ f.deleteRecursive(); } else f.deleteIfExists(); } }

    static CommitLogSegmentManagerCDC mgr() { return (CommitLogSegmentManagerCDC) CommitLog.instance.segmentManager; }
    static File raw() { return new File(DatabaseDescriptor.getCDCLogLocation()); }
    static long apparent() throws IOException   // independent sum, regular files only, readable tree (S4-A3)
    {
        final long[] sum = { 0 };
        Files.walkFileTree(raw().toPath(), new SimpleFileVisitor<Path>()
        {
            @Override public FileVisitResult visitFile(Path p, BasicFileAttributes a) { if (a.isRegularFile()) sum[0] += a.size(); return FileVisitResult.CONTINUE; }
            @Override public FileVisitResult visitFileFailed(Path p, IOException e) { return FileVisitResult.CONTINUE; }
        });
        return sum[0];
    }

    /** writes 1/3-segment CDC mutations until rejected or 1000 tries; prints one result line */
    void fill(String label, int limitMiB) throws Throwable
    {
        DatabaseDescriptor.setCDCTotalSpaceInMiB(limitMiB);
        mgr().updateCDCTotalSize();
        String t = createTable("CREATE TABLE %s (idx int, data text, primary key(idx)) WITH cdc=true;");
        TableMetadata m = Keyspace.open(keyspace()).getColumnFamilyStore(t).metadata();
        int accepted = 0; boolean rejected = false;
        try { for (int i = 0; i < 1000; i++) {
                byte[] b = new byte[SEG / 3]; new Random(i).nextBytes(b);
                new RowUpdateBuilder(m, 0, i).add("data", ByteBuffer.wrap(b)).build().applyFuture().get(); accepted++; } }
        catch (CDCWriteException e) { rejected = true; }
        long walked = mgr().updateCDCTotalSize();          // = getAllocatedSize(), the sum built at line 47-48
        long links = Arrays.stream(raw().tryList()).filter(f -> f.name().endsWith(".log")).count();
        System.out.println(String.format("PROBE %s limitMiB=%d accepted=%d rejected=%b walked=%d apparent=%d logLinks=%d state=%s",
                          label, limitMiB, accepted, rejected, walked, apparent(), links,
                          CommitLog.instance.segmentManager.allocatingFrom().getCDCState()));
    }

    @Test public void u1_limit20() throws Throwable { fill("U1", 20); }
    @Test public void u1_limit40() throws Throwable { fill("U1", 40); }
    @Test public void u1_limit80() throws Throwable { fill("U1", 80); }
    @Test public void u1_limit1024_uncapped() throws Throwable { fill("U1ctl", 1024); }

    @Test public void u2_foreignDenseFile() throws Throwable
    { byte[] z = new byte[1 << 20]; try (java.io.FileOutputStream o = new java.io.FileOutputStream(new java.io.File(raw().toJavaIOFile(), "junk.bin")))
      { for (int i = 0; i < 30; i++) o.write(z); } fill("U2", 80); }

    @Test public void u3_foreignSparseFile() throws Throwable
    { try (RandomAccessFile r = new RandomAccessFile(new java.io.File(raw().toJavaIOFile(), "sparse.bin"), "rw")) { r.setLength(1L << 30); }
      fill("U3", 80); }

    @Test public void u4_unreadableSubdir() throws Throwable
    { java.io.File d = new java.io.File(raw().toJavaIOFile(), "hidden"); d.mkdir();
      byte[] z = new byte[1 << 20]; try (java.io.FileOutputStream o = new java.io.FileOutputStream(new java.io.File(d, "h.bin"))) { for (int i = 0; i < 30; i++) o.write(z); }
      Files.setPosixFilePermissions(d.toPath(), PosixFilePermissions.fromString("---------"));
      fill("U4", 80); }

    @Test public void u5_bareCalculator() throws Throwable
    { Path tmp = Files.createTempDirectory(java.nio.file.Paths.get(System.getProperty("java.io.tmpdir")), "dsc");
      long want = 0; for (int k = 1; k <= 3; k++) { byte[] b = new byte[k << 20]; Files.write(tmp.resolve("f" + k), b); want += b.length; }
      try (RandomAccessFile r = new RandomAccessFile(tmp.resolve("sp").toFile(), "rw")) { r.setLength(64L << 20); } want += 64L << 20;
      DirectorySizeCalculator c = new DirectorySizeCalculator(); Files.walkFileTree(tmp, c);
      System.out.println(String.format("PROBE U5 walked=%d expectedApparent=%d", c.getAllocatedSize(), want));
      Assert.assertEquals(want, c.getAllocatedSize()); }
}
