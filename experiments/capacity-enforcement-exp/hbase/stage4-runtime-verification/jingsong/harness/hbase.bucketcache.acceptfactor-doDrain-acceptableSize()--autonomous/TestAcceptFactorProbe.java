/*
 * Stage-4 unit-tier probe (B2, as amended A1-A3) for the case
 * hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous (queue order 39).
 * Not upstream code. This is the class filed in the case's B2a, with the additions of amendment A2:
 *   - the cache file's physical bytes right after construction (fileAllocatedT0, the sparse-file check of B2g row 3);
 *   - minUsedAtCheck next to maxUsedAtCheck;
 *   - the scratch directory from PROBE_DIR (the per-case run folder on the node).
 * It lives in package org.apache.hadoop.hbase.io.hfile.bucket to reach the package-private freeSpace(String) and
 * ramCache. One run = one (acceptfactor, capacity) arm, set by environment variables; unit-run.sh runs the arms.
 * Asserts encode nothing banded: every banded number is judged by analyze.py from the PROBE line.
 */
package org.apache.hadoop.hbase.io.hfile.bucket;

import java.io.File;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils.HFileBlockPair;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(MediumTests.TAG)
public class TestAcceptFactorProbe {
  static final int SLOT = 66560; // single bucket size (64K + 1K, multiple of 256)

  static final class ProbeCache extends BucketCache {
    final AtomicLong maxUsedAtCheck = new AtomicLong(), minUsedAtCheck = new AtomicLong(Long.MAX_VALUE),
        usedChecks = new AtomicLong(), fullCalls = new AtomicLong();

    ProbeCache(String eng, long cap, Configuration c) throws java.io.IOException {
      super(eng, cap, 65536, new int[] { SLOT }, 1 /* writer threads */, 64 /* queue */, null, 60000,
        c);
    }

    @Override
    void freeSpace(String why) { // called from doDrain:1552 ("Used=") and :1494 ("Full!")
      if (why.startsWith("Used=")) { // exact 'used' operand at the check
        long u = Long.parseLong(why.substring(5, why.indexOf(' ')));
        maxUsedAtCheck.accumulateAndGet(u, Math::max);
        minUsedAtCheck.accumulateAndGet(u, Math::min);
        usedChecks.incrementAndGet();
      } else if (why.startsWith("Full!")) {
        fullCalls.incrementAndGet();
      }
      super.freeSpace(why);
    }
  }

  static long allocatedBytes(String f) throws Exception { // st_blocks * 512
    Process p = new ProcessBuilder("stat", "-c", "%b %B", f).start();
    String[] s;
    try (java.util.Scanner sc = new java.util.Scanner(p.getInputStream())) {
      s = sc.nextLine().trim().split(" ");
    }
    p.waitFor();
    return Long.parseLong(s[0]) * Long.parseLong(s[1]);
  }

  @Test
  public void probe() throws Exception {
    float af = Float.parseFloat(System.getenv().getOrDefault("PROBE_AF", "0.95"));
    float mf = Float.parseFloat(System.getenv().getOrDefault("PROBE_MF", "0.25"));
    long capMiB = Long.parseLong(System.getenv().getOrDefault("PROBE_CAP_MIB", "256"));
    String eng = System.getenv().getOrDefault("PROBE_ENGINE", "file");
    String dir = System.getenv().getOrDefault("PROBE_DIR", "target/o39-unit");
    String label = System.getenv().getOrDefault("PROBE_LABEL", "-");
    new File(dir).mkdirs();
    String f = dir + "/probe.cache";
    Configuration c = HBaseConfiguration.create();
    c.setFloat("hbase.bucketcache.acceptfactor", af);
    c.setFloat("hbase.bucketcache.minfactor", mf);
    c.setLong("hbase.bucketcache.queue.addition.waittime", 30000); // no dropped inserts
    long tStart = System.currentTimeMillis();
    ProbeCache bc = new ProbeCache(eng.equals("file") ? "file:" + f : "offheap", capMiB * 1024 * 1024, c);
    long allocT0 = eng.equals("file") ? allocatedBytes(f) : -1;
    long total = bc.getAllocator().getTotalSize();
    long nBlocks = 3 * total / SLOT; // 3x the cache
    long maxSampled = 0;
    int serLen = -1;
    for (long i = 0; i < nBlocks; i += 32) {
      for (HFileBlockPair p : CacheTestUtils.generateHFileBlocks(65536, 32)) {
        serLen = p.getBlock().getSerializedLength();
        bc.cacheBlock(p.getBlockName(), p.getBlock(), false, true);
      }
      maxSampled = Math.max(maxSampled, bc.getCurrentSize());
    }
    long offered = ((nBlocks + 31) / 32) * 32;
    while (!bc.ramCache.isEmpty()) {
      Thread.sleep(100);
    }
    Thread.sleep(1000);
    long alloc = eng.equals("file") ? allocatedBytes(f) : -1;
    long minAt = bc.minUsedAtCheck.get() == Long.MAX_VALUE ? 0 : bc.minUsedAtCheck.get();
    System.out.println("PROBE label=" + label + " engine=" + eng + " af=" + af + " mf=" + mf + " capMiB="
      + capMiB + " total=" + total + " acceptable=" + bc.acceptableSize() + " blocksOffered=" + offered
      + " serializedLength=" + serLen + " maxUsedAtCheck=" + bc.maxUsedAtCheck + " minUsedAtCheck=" + minAt
      + " usedChecks=" + bc.usedChecks + " fullCalls=" + bc.fullCalls + " maxSampled=" + maxSampled
      + " finalUsed=" + bc.getCurrentSize() + " evictions=" + bc.getStats().getEvictionCount()
      + " evictedBlocks=" + bc.getStats().getEvictedCount() + " failedInserts="
      + bc.getStats().getFailedInserts() + " allocFail="
      + ((BucketCacheStats) bc.getStats()).getAllocationFailCount() + " fileAllocatedT0=" + allocT0
      + " fileAllocatedBytes=" + alloc + " fileApparent=" + new File(f).length() + " millis="
      + (System.currentTimeMillis() - tStart));
    System.out.flush();
    bc.shutdown();
    new File(f).delete();
  }
}
