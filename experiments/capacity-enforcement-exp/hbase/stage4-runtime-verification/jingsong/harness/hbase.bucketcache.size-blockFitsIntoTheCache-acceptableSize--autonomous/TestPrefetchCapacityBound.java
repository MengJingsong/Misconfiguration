/*
 * Stage-4 unit-tier probe (B2, as amended A1-A3) for the case
 * hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous (queue order 40).
 * Not upstream code. Based on the filed B2e class, with the A2 changes:
 *   - a discarded warm-up arm first (method order fixed with @Order);
 *   - physical bytes of the sparse cache file (stat %b x %B) at time 0 and after the drain;
 *   - failed inserts and allocation failures (validity), the first/last data block's on-disk size b and
 *     cached serialized length;
 *   - a bounded wait for prefetch (600 s) and a drain wait (>= 3 s and inserted stable for 2 s);
 *   - no banded assertion: every band is judged by analyze.py from the O40U lines.
 * Every reading is one line prefixed O40U.
 */
package org.apache.hadoop.hbase.io.hfile;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.fs.HFileSystem;
import org.apache.hadoop.hbase.io.ByteBuffAllocator;
import org.apache.hadoop.hbase.io.hfile.bucket.BucketCache;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(IOTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestPrefetchCapacityBound {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final int ITEM = 73728, NUM_KVS = 130_000;

  static void out(String s) {
    System.out.println(s);
    System.out.flush();
  }

  /** physical bytes (st_blocks * st_blksize unit) and apparent size, via stat(1) */
  static String stat(File f) {
    if (!f.exists()) {
      return "NA NA";
    }
    try {
      Process p = new ProcessBuilder("stat", "-c", "%b %B %s", f.getAbsolutePath()).start();
      String line;
      try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
        line = r.readLine();
      }
      p.waitFor();
      String[] a = line.trim().split("\\s+");
      return (Long.parseLong(a[0]) * Long.parseLong(a[1])) + " " + a[2];
    } catch (Exception e) {
      return "ERR ERR";
    }
  }

  // discarded warm-up: same code path, 300 KVs (5 blocks), 64 MB cache, nothing is judged
  @Test @Order(1) public void warmup() throws Exception { run("warmup", 64, 0.95f, 0.85f, false, 300); }
  @Test @Order(2) public void u1() throws Exception { run("u1", 64, 0.95f, 0.85f, false, NUM_KVS); }
  @Test @Order(3) public void u2() throws Exception { run("u2", 64, 0.50f, 0.45f, false, NUM_KVS); }
  @Test @Order(4) public void u3() throws Exception { run("u3", 32, 0.95f, 0.85f, false, NUM_KVS); }
  @Test @Order(5) public void cFit() throws Exception { run("cfit", 256, 0.95f, 0.85f, false, NUM_KVS); }
  @Test @Order(6) public void cInMem() throws Exception { run("cinmem", 64, 0.95f, 0.85f, true, NUM_KVS); }

  private void run(String name, int mb, float accept, float min, boolean inMem, int numKvs)
    throws Exception {
    out("O40U ARM-START " + name + " epoch=" + System.currentTimeMillis());
    Configuration conf = new Configuration(UTIL.getConfiguration());
    File dir = new File(UTIL.getDataTestDir(name).toUri().getPath());
    dir.mkdirs();
    File cacheFile = new File(dir, "bucket.cache");
    conf.setBoolean(CacheConfig.PREFETCH_BLOCKS_ON_OPEN_KEY, true);
    conf.set(HConstants.BUCKET_CACHE_IOENGINE_KEY, "file:" + cacheFile.getAbsolutePath());
    conf.setInt(HConstants.BUCKET_CACHE_SIZE_KEY, mb);
    conf.set(BlockCacheFactory.BUCKET_CACHE_BUCKETS_KEY, String.valueOf(ITEM));
    conf.setFloat("hbase.bucketcache.acceptfactor", accept);
    conf.setFloat("hbase.bucketcache.minfactor", min);
    conf.setInt(BlockCacheFactory.BUCKET_CACHE_WRITER_THREADS_KEY, 1);
    conf.setInt(BlockCacheFactory.BUCKET_CACHE_WRITER_QUEUE_KEY, 1);
    conf.setLong(BucketCache.QUEUE_ADDITION_WAIT_TIME, 10000);
    FileSystem fs = HFileSystem.get(conf);
    Path p = new Path(UTIL.getDataTestDir(name), "hfile");
    HFileContext ctx = new HFileContextBuilder().withBlockSize(65536).withIncludesMvcc(false)
      .withIncludesTags(false).build();
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q"), v = new byte[1000];
    try (HFile.Writer w = HFile.getWriterFactory(conf, CacheConfig.DISABLED).withPath(fs, p)
      .withFileContext(ctx).create()) {
      for (int i = 0; i < numKvs; i++) {
        w.append(new KeyValue(Bytes.toBytes(String.format("row%012d", i)), f, q, 1L, v));
      }
    }
    BlockCache cache = BlockCacheFactory.createBlockCache(conf);
    CacheConfig cc = inMem
      ? new CacheConfig(conf, ColumnFamilyDescriptorBuilder.newBuilder(f).setInMemory(true).build(),
        cache, ByteBuffAllocator.HEAP)
      : new CacheConfig(conf, cache);
    BucketCache bc = BucketCache.getBucketCacheFromCacheConfig(cc).get();
    String phys0 = stat(cacheFile);
    AtomicLong hwm = new AtomicLong();
    AtomicBoolean stop = new AtomicBoolean();
    Thread s = new Thread(() -> {
      while (!stop.get()) {
        hwm.accumulateAndGet(bc.getCurrentSize(), Math::max);
        LockSupport.parkNanos(200_000);
      }
    });
    s.setDaemon(true);
    s.start();
    long t0 = System.currentTimeMillis();
    HFile.Reader r = HFile.createReader(fs, p, cc, true, conf);
    boolean timedOut = false;
    while (!r.prefetchComplete()) {
      if (System.currentTimeMillis() - t0 > 600_000) {
        timedOut = true;
        break;
      }
      Thread.sleep(100);
    }
    long tPrefetch = System.currentTimeMillis() - t0;
    // drain wait: at least 3 s, and inserted (blockCount + evicted) unchanged for 2 s
    long last = -1, stableSince = System.currentTimeMillis(), tw = System.currentTimeMillis();
    while (true) {
      long ins = bc.getBlockCount() + bc.getStats().getEvictedCount();
      long now = System.currentTimeMillis();
      if (ins != last) {
        last = ins;
        stableSince = now;
      }
      if (now - tw >= 3000 && now - stableSince >= 2000) {
        break;
      }
      if (now - tw > 120_000) {
        break;
      }
      Thread.sleep(50);
    }
    stop.set(true);
    s.join();
    String physEnd = stat(cacheFile);
    long dataBlocks = 0, otherBlocks = 0, off = 0, bFirst = -1, serFirst = -1, bLast = -1,
      serLast = -1;
    while (off < r.getTrailer().getLoadOnOpenDataOffset()) {
      HFileBlock blk = r.readBlock(off, -1, false, true, false, false, null, null);
      if (blk.getBlockType().isData()) {
        dataBlocks++;
        // readBlock returns the block in its cached form (no checksum; BlockCacheUtil.getBlockForCaching was
        // already applied by HFileReaderImpl.readBlock), so its serialized length is what the cache writes.
        // (A6: calling getBlockForCaching again divided by bytesPerChecksum = 0.)
        if (bFirst < 0) {
          bFirst = blk.getOnDiskSizeWithHeader();
          serFirst = blk.getSerializedLength();
        }
        bLast = blk.getOnDiskSizeWithHeader();
        serLast = blk.getSerializedLength();
      } else {
        otherBlocks++;
      }
      off += blk.getOnDiskSizeWithHeader();
      blk.release();
    }
    long T = bc.getCurrentSize() + bc.getFreeSize(), A = bc.acceptableSize();
    long inserted = bc.getBlockCount() + bc.getStats().getEvictedCount();
    out(String.format("O40U RESULT %s mb=%d accept=%.2f min=%.2f inMem=%b T=%d A=%d hwm=%d "
      + "hwmItems=%d final=%d finalItems=%d inserted=%d blockCount=%d dataBlocks=%d otherBlocks=%d "
      + "evictedBlocks=%d freeSpaceRuns=%d fullyCached=%d failedInserts=%d allocFail=%d "
      + "phys0=%s physEnd=%s bFirst=%d serFirst=%d bLast=%d serLast=%d prefetchMs=%d timedOut=%b "
      + "epoch=%d",
      name, mb, accept, min, inMem, T, A, hwm.get(), hwm.get() / ITEM, bc.getCurrentSize(),
      bc.getCurrentSize() / ITEM, inserted, bc.getBlockCount(), dataBlocks, otherBlocks,
      bc.getStats().getEvictedCount(), bc.getStats().getEvictionCount(),
      bc.getFullyCachedFiles().get().size(), bc.getStats().getFailedInserts(),
      ((org.apache.hadoop.hbase.io.hfile.bucket.BucketCacheStats) bc.getStats())
        .getAllocationFailCount(),
      phys0.replace(' ', '/'), physEnd.replace(' ', '/'), bFirst, serFirst, bLast, serLast,
      tPrefetch, timedOut, System.currentTimeMillis()));
    r.close(false);
    cache.shutdown();
    cacheFile.delete();
    fs.delete(p, false);
    out("O40U ARM-END " + name + " epoch=" + System.currentTimeMillis());
    assertTrue(!timedOut, "prefetch did not complete within 600 s");
  }
}
