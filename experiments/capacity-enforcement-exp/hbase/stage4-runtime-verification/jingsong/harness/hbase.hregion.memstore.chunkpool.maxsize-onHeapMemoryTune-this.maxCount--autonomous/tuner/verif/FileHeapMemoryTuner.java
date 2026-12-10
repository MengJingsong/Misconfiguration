/*
 * Order 68 (B3a as amended A5, 2026-12-10): deterministic heap-memory tuner, plugged in through the documented key
 * hbase.regionserver.heapmemory.tuner.class (HeapMemoryManager.java:269-271); RegionServer code is not changed.
 * Reads "<memstoreFraction> <blockCacheFraction>" from the file named by verif.tuner.file. File absent or unreadable
 * -> no tuning. Same values as the current fractions -> no tuning (so each target is applied once, and
 * onHeapMemoryTune runs once per change). Logs every decision it returns.
 */
package verif;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class FileHeapMemoryTuner implements HeapMemoryTuner {
  private static final Logger LOG = LoggerFactory.getLogger(FileHeapMemoryTuner.class);
  private Configuration conf;

  @Override
  public Configuration getConf() {
    return conf;
  }

  @Override
  public void setConf(Configuration c) {
    conf = c;
  }

  @Override
  public TunerResult tune(TunerContext ctx) {
    String file = conf.get("verif.tuner.file");
    try {
      if (file == null || !Files.exists(Paths.get(file))) {
        return new TunerResult(false);
      }
      String[] v = new String(Files.readAllBytes(Paths.get(file)), StandardCharsets.US_ASCII).trim()
        .split("\\s+");
      float m = Float.parseFloat(v[0]);
      float b = Float.parseFloat(v[1]);
      if (m == ctx.getCurMemStoreSize() && b == ctx.getCurBlockCacheSize()) {
        return new TunerResult(false);
      }
      LOG.info("VERIF-TUNER target memstore={} blockcache={} (current memstore={} blockcache={})", m, b,
        ctx.getCurMemStoreSize(), ctx.getCurBlockCacheSize());
      TunerResult r = new TunerResult(true);
      r.setMemStoreSize(m);
      r.setBlockCacheSize(b);
      return r;
    } catch (Exception e) {
      LOG.warn("VERIF-TUNER cannot read " + file, e);
      return new TunerResult(false);
    }
  }
}
