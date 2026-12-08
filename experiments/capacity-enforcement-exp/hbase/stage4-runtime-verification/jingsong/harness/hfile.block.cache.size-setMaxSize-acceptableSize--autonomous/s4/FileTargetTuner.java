// Stage-4 o25 (B3a as filed): a deterministic HeapMemoryTuner that sets the block-cache fraction to the float in
// the file named by s4.tuner.target.file and keeps the memstore fraction; copied from the case file's B3a.
package s4;
import java.nio.file.*; import java.nio.charset.StandardCharsets;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
public class FileTargetTuner implements HeapMemoryTuner {
  private Configuration conf;
  public void setConf(Configuration c) { conf = c; }
  public Configuration getConf() { return conf; }
  public TunerResult tune(TunerContext ctx) {
    try {
      float t = Float.parseFloat(new String(Files.readAllBytes(
        Paths.get(conf.get("s4.tuner.target.file"))), StandardCharsets.UTF_8).trim());
      if (Math.abs(t - ctx.getCurBlockCacheSize()) < 1e-4f) return new TunerResult(false);
      TunerResult r = new TunerResult(true);
      r.setBlockCacheSize(t); r.setMemStoreSize(ctx.getCurMemStoreSize());
      return r;
    } catch (Exception e) { return new TunerResult(false); }
  }
}
