// Stage-4 order 70 (B3a as filed): a deterministic HeapMemoryTuner. Returns one decrease of the global memstore
// fraction to o70.stepdown.memstore, keeping the current block cache fraction, once the trigger file exists.
package o70;

import java.io.File;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;

public class StepDownTuner implements HeapMemoryTuner {
  private Configuration conf;
  private boolean done;

  @Override
  public void setConf(Configuration c) {
    conf = c;
  }

  @Override
  public Configuration getConf() {
    return conf;
  }

  @Override
  public TunerResult tune(TunerContext ctx) {
    if (done || !new File(conf.get("o70.stepdown.trigger.file")).exists()) {
      return new TunerResult(false);
    }
    TunerResult r = new TunerResult(true);
    r.setMemStoreSize(conf.getFloat("o70.stepdown.memstore", 0.10f));
    r.setBlockCacheSize(ctx.getCurBlockCacheSize());
    done = true;
    return r;
  }
}
