/*
 * Stage-4 unit-tier probe (B2, as amended A1-A3) for the case
 * hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous (queue order 35).
 * Not upstream code. Lives in package org.apache.hadoop.hbase.io.hfile.bucket so it can reach the
 * package-private BucketAllocator(long,int[]) constructor, BucketCache.backingMap and BucketEntry.offset().
 *
 * Every reading is printed as one line prefixed O35U (see A2 for the fields). Methods run in a fixed order:
 *   1 warmup              discarded arm (offheap K=32 and file K=32, 100 blocks each)
 *   2 offheapPrealloc     U3: direct pool before/after construction and after B blocks, K = 64, 128
 *   3 allocatorBelowMinimum  K = 28 must throw BucketAllocatorException
 *   4 allocatorDefaultSizes  U1 and U1c, K = 32, 64, 128
 *   5 allocatorSingleSize    U1b, bucket sizes {66560}, K = 32, 64, 128
 *   6 fileCacheBound         U2, file engine, K = 32, 64, 128 and control 512
 * Asserts encode only the hard bound (maxEnd <= totalSize, physical <= totalSize) and the K = 28 guard;
 * every banded number is judged by analyze.py from the O35U lines.
 */
package org.apache.hadoop.hbase.io.hfile.bucket;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.logging.Log4jUtils;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(IOTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestBucketCacheSizeBound {

  static final long MIB = 1024L * 1024L;
  static final long BUCKET_CAPACITY = 4L * 525312L; // FEWEST_ITEMS_IN_BUCKET * largest default size
  static final int CLASS7 = 66560;
  static final int BLOCK = 65536;

  static void out(String s) {
    System.out.println(s);
    System.out.flush();
  }

  static File scratch() {
    String d = System.getenv("O35_SCRATCH");
    File f = new File(d != null ? d : "target/o35-scratch");
    f.mkdirs();
    return f;
  }

  static long direct() {
    for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
      if ("direct".equals(b.getName())) {
        return b.getMemoryUsed();
      }
    }
    return -1;
  }

  static long directCount() {
    for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
      if ("direct".equals(b.getName())) {
        return b.getCount();
      }
    }
    return -1;
  }

  static void gcSettle() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.gc();
      System.runFinalization();
      Thread.sleep(300);
    }
  }

  /** physical bytes (st_blocks * st_blksize unit) and apparent size, from stat(1). */
  static long[] stat(File f) throws Exception {
    Process p = new ProcessBuilder("stat", "-c", "%b %B %s", f.getAbsolutePath()).start();
    String line;
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      line = r.readLine();
    }
    p.waitFor();
    String[] t = line.trim().split("\\s+");
    return new long[] { Long.parseLong(t[0]) * Long.parseLong(t[1]), Long.parseLong(t[2]) };
  }

  static Configuration waitConf() {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(BucketCache.QUEUE_ADDITION_WAIT_TIME, 10000);
    return conf;
  }

  static long nBuckets(long k) {
    return (k * MIB) / BUCKET_CAPACITY;
  }

  static long maxEnd(BucketCache cache) {
    long m = 0;
    for (BucketEntry be : cache.backingMap.values()) {
      m = Math.max(m, be.offset() + be.getLength());
    }
    return m;
  }

  /** [class-7 buckets, class-7 buckets with !hasFreeSpace(), all buckets with !hasFreeSpace()] */
  static int[] bucketCounts(BucketAllocator a) {
    int c7 = 0, c7full = 0, full = 0;
    for (BucketAllocator.Bucket b : a.getBuckets()) {
      if (b.isUninstantiated()) {
        continue;
      }
      if (!b.hasFreeSpace()) {
        full++;
      }
      if (b.getItemAllocationSize() == CLASS7) {
        c7++;
        if (!b.hasFreeSpace()) {
          c7full++;
        }
      }
    }
    return new int[] { c7, c7full, full };
  }

  static int push(BucketCache cache, int n) {
    CacheTestUtils.HFileBlockPair[] blocks = CacheTestUtils.generateHFileBlocks(BLOCK, n);
    for (CacheTestUtils.HFileBlockPair p : blocks) {
      cache.cacheBlock(p.getBlockName(), p.getBlock(), false, true);
    }
    return blocks[0].getBlock().getSerializedLength();
  }

  @Test
  @Order(1)
  public void warmup() throws Exception {
    Log4jUtils.setLogLevel(BucketCache.class.getName(), "DEBUG");
    gcSettle();
    long d0 = direct();
    BucketCache oc = new BucketCache("offheap", 32 * MIB, BLOCK, null, 1, 64, null, 60000, waitConf());
    long d1 = direct();
    push(oc, 100);
    TestBucketCache.waitUntilAllFlushedToBucket(oc);
    long d2 = direct();
    oc.shutdown();
    oc = null;
    gcSettle();
    File f = new File(scratch(), "bc-warmup.data");
    f.delete();
    BucketCache fc = new BucketCache("file:" + f.getAbsolutePath(), 32 * MIB, BLOCK, null, 1, 64, null,
      60000, waitConf());
    push(fc, 100);
    TestBucketCache.waitUntilAllFlushedToBucket(fc);
    long[] st = stat(f);
    fc.shutdown();
    f.delete();
    fc = null;
    gcSettle();
    out("O35U WARMUP discarded d0=" + d0 + " d1=" + d1 + " d2=" + d2 + " filePhysical=" + st[0]
      + " fileApparent=" + st[1] + " directAfterGc=" + direct());
  }

  @Test
  @Order(2)
  public void offheapPrealloc() throws Exception {
    for (long k : new long[] { 64, 128 }) {
      gcSettle();
      long d0 = direct();
      long c0 = directCount();
      BucketCache cache =
        new BucketCache("offheap", k * MIB, BLOCK, null, 1, 64, null, 60000, waitConf());
      long d1 = direct();
      long c1 = directCount();
      long n = nBuckets(k);
      int b = (int) (3 * 31 * (n - 13));
      int pushed = 0;
      while (pushed < b) {
        int m = Math.min(100, b - pushed);
        push(cache, m);
        pushed += m;
      }
      TestBucketCache.waitUntilAllFlushedToBucket(cache);
      long d2 = direct();
      long used = cache.getAllocator().getUsedSize();
      long evictions = cache.getStats().getEvictionCount();
      long failed = cache.getStats().getFailedInserts();
      cache.shutdown();
      cache = null;
      out("O35U U3 K=" + k + " d0=" + d0 + " d1=" + d1 + " d2=" + d2 + " deltaConstruct=" + (d1 - d0)
        + " deltaAfterBlocks=" + (d2 - d1) + " countBefore=" + c0 + " countAfter=" + c1 + " B=" + b
        + " usedSize=" + used + " evictions=" + evictions + " failedInserts=" + failed);
      // wait until the engine's buffers are released before the next K (cleaner after GC)
      for (int i = 0; i < 20 && direct() > d0 + MIB; i++) {
        gcSettle();
      }
      out("O35U U3RELEASE K=" + k + " directAfterRelease=" + direct());
    }
  }

  @Test
  @Order(3)
  public void allocatorBelowMinimum() {
    BucketAllocatorException e =
      assertThrows(BucketAllocatorException.class, () -> new BucketAllocator(28 * MIB, null));
    out("O35U U1 K=28 constructorThrows=BucketAllocatorException message=\"" + e.getMessage() + "\"");
  }

  @Test
  @Order(4)
  public void allocatorDefaultSizes() throws Exception {
    for (long k : new long[] { 32, 64, 128 }) {
      BucketAllocator a = new BucketAllocator(k * MIB, null);
      List<Long> offs = new ArrayList<>();
      long maxEnd = 0;
      String exc = "none";
      while (offs.size() < 1000000) {
        long off;
        try {
          off = a.allocateBlock(BLOCK);
        } catch (CacheFullException e) {
          exc = e.getClass().getSimpleName() + ":" + e.getMessage();
          break;
        }
        offs.add(off);
        maxEnd = Math.max(maxEnd, off + a.sizeOfAllocation(off));
      }
      int[] bc = bucketCounts(a);
      long minFreeC7 = Long.MAX_VALUE, maxFreeC7 = -1;
      for (BucketAllocator.Bucket bk : a.getBuckets()) {
        if (bk.getItemAllocationSize() == CLASS7) {
          minFreeC7 = Math.min(minFreeC7, bk.freeCount());
          maxFreeC7 = Math.max(maxFreeC7, bk.freeCount());
        }
      }
      out("O35U U1 K=" + k + " N=" + a.getBuckets().length + " totalSize=" + a.getTotalSize()
        + " allocs=" + offs.size() + " usedSize=" + a.getUsedSize() + " maxEnd=" + maxEnd
        + " class7Buckets=" + bc[0] + " class7NoFreeSpace=" + bc[1] + " allNoFreeSpace=" + bc[2]
        + " class7FreeCountMin=" + minFreeC7 + " class7FreeCountMax=" + maxFreeC7 + " exception=\""
        + exc + "\"");
      // U1c: free 10 random allocations (fixed seed), reallocate 10, the 11th must throw
      Random rnd = new Random(35);
      Set<Integer> pick = new HashSet<>();
      while (pick.size() < 10) {
        pick.add(rnd.nextInt(offs.size()));
      }
      for (int i : pick) {
        a.freeBlock(offs.get(i), BLOCK);
      }
      int[] bcFreed = bucketCounts(a);
      int realloc = 0;
      long maxEnd2 = maxEnd;
      for (int i = 0; i < 10; i++) {
        try {
          long off = a.allocateBlock(BLOCK);
          realloc++;
          maxEnd2 = Math.max(maxEnd2, off + a.sizeOfAllocation(off));
        } catch (CacheFullException e) {
          break;
        }
      }
      String eleventh = "allocated";
      try {
        long off = a.allocateBlock(BLOCK);
        maxEnd2 = Math.max(maxEnd2, off + a.sizeOfAllocation(off));
      } catch (CacheFullException e) {
        eleventh = "CacheFullException";
      }
      out("O35U U1c K=" + k + " freed=10 class7NoFreeSpaceAfterFree=" + bcFreed[1] + " realloc=" + realloc
        + " eleventh=" + eleventh + " maxEndBefore=" + maxEnd + " maxEndAfter=" + maxEnd2
        + " usedSize=" + a.getUsedSize());
    }
  }

  @Test
  @Order(5)
  public void allocatorSingleSize() throws Exception {
    for (long k : new long[] { 32, 64, 128 }) {
      BucketAllocator a = new BucketAllocator(k * MIB, new int[] { CLASS7 });
      long n = 0, maxEnd = 0;
      String exc = "none";
      while (n < 1000000) {
        long off;
        try {
          off = a.allocateBlock(BLOCK);
        } catch (CacheFullException e) {
          exc = e.getClass().getSimpleName();
          break;
        }
        n++;
        maxEnd = Math.max(maxEnd, off + a.sizeOfAllocation(off));
      }
      out("O35U U1b K=" + k + " N1=" + a.getBuckets().length + " totalSize=" + a.getTotalSize()
        + " allocs=" + n + " usedSize=" + a.getUsedSize() + " maxEnd=" + maxEnd + " exception=" + exc);
    }
  }

  @Test
  @Order(6)
  public void fileCacheBound() throws Exception {
    for (long k : new long[] { 32, 64, 128, 512 }) {
      File f = new File(scratch(), "bc-" + k + ".data");
      f.delete();
      BucketCache cache = new BucketCache("file:" + f.getAbsolutePath(), k * MIB, BLOCK, null, 1, 64,
        null, 60000, waitConf());
      long total = cache.getAllocator().getTotalSize();
      long n = nBuckets(k);
      long fillAt = 31 * (n - 13);
      int b = k == 512 ? 1674 : (int) (3 * fillAt);
      long[] st0 = stat(f);
      out("O35U U2T0 K=" + k + " N=" + n + " totalSize=" + total + " physical=" + st0[0] + " apparent="
        + st0[1] + " B=" + b + " fillAt=" + fillAt + " path=" + f.getAbsolutePath());
      int pushed = 0, batch = 0, serLen = 0;
      long maxPhys = 0, maxUsed = 0, maxEndAll = 0;
      while (pushed < b) {
        int m = Math.min(100, b - pushed);
        serLen = push(cache, m);
        pushed += m;
        batch++;
        TestBucketCache.waitUntilAllFlushedToBucket(cache);
        long[] st = stat(f);
        long used = cache.getAllocator().getUsedSize();
        long me = maxEnd(cache);
        int[] bc = bucketCounts(cache.getAllocator());
        maxPhys = Math.max(maxPhys, st[0]);
        maxUsed = Math.max(maxUsed, used);
        maxEndAll = Math.max(maxEndAll, me);
        out("O35U U2S K=" + k + " batch=" + batch + " cum=" + pushed + " physical=" + st[0]
          + " apparent=" + st[1] + " usedSize=" + used + " maxEnd=" + me + " evictions="
          + cache.getStats().getEvictionCount() + " evictedBlocks=" + cache.getStats().getEvictedCount()
          + " failedInserts=" + cache.getStats().getFailedInserts() + " blockCount="
          + cache.getBlockCount() + " class7Buckets=" + bc[0] + " class7NoFreeSpace=" + bc[1]
          + " serializedLen=" + serLen);
      }
      long[] st = stat(f);
      out("O35U U2 K=" + k + " N=" + n + " totalSize=" + total + " B=" + b + " t0Physical=" + st0[0]
        + " finalPhysical=" + st[0] + " apparent=" + st[1] + " maxPhysical=" + maxPhys + " maxUsedSize="
        + maxUsed + " maxEnd=" + maxEndAll + " evictions=" + cache.getStats().getEvictionCount()
        + " evictedBlocks=" + cache.getStats().getEvictedCount() + " failedInserts="
        + cache.getStats().getFailedInserts() + " allocationFailCount="
        + ((BucketCacheStats) cache.getStats()).getAllocationFailCount());
      cache.shutdown();
      f.delete();
      assertTrue(maxEndAll <= total, "maxEnd " + maxEndAll + " > totalSize " + total);
      assertTrue(maxPhys <= total, "physical " + maxPhys + " > totalSize " + total);
    }
  }
}
