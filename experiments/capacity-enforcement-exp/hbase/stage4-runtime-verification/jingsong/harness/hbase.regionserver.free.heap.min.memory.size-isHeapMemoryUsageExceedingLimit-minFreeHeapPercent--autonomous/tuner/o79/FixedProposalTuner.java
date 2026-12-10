// Stage-4 order 79 (B3a as filed): a HeapMemoryTuner that proposes fixed fractions every period.
package o79;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;

public class FixedProposalTuner implements HeapMemoryTuner {
  private Configuration conf;
  private float m = 0.30f, b = 0.30f;

  @Override
  public Configuration getConf() {
    return conf;
  }

  @Override
  public void setConf(Configuration c) {
    conf = c;
    if (c != null) {
      m = c.getFloat("o79.tuner.memstore", 0.30f);
      b = c.getFloat("o79.tuner.blockcache", 0.30f);
    }
  }

  @Override
  public TunerResult tune(TunerContext ctx) {
    TunerResult r = new TunerResult(true);
    r.setMemStoreSize(m);
    r.setBlockCacheSize(b);
    return r;
  }
}
