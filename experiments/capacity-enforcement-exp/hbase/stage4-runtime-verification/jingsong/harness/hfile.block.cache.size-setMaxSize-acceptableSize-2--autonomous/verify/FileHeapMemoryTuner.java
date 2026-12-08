// Stage-4 o30: the case file's B3a tuner, as filed (package verify). Sets the block-cache fraction to the float in the
// file named by verify.tuner.file when the file's text changes; keeps the memstore fraction.
package verify;
import java.nio.file.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
public class FileHeapMemoryTuner implements HeapMemoryTuner {
  private Configuration conf; private String last = "";
  public Configuration getConf() { return conf; }
  public void setConf(Configuration c) { conf = c; }
  public TunerResult tune(TunerContext ctx) {
    try {
      String s = new String(Files.readAllBytes(Paths.get(conf.get("verify.tuner.file"))), "UTF-8").trim();
      if (s.isEmpty() || s.equals(last)) return new TunerResult(false);
      last = s;
      TunerResult r = new TunerResult(true);
      r.setBlockCacheSize(Float.parseFloat(s));
      r.setMemStoreSize(ctx.getCurMemStoreSize());   // memstore unchanged
      return r;
    } catch (Exception e) { return new TunerResult(false); }
  }
}
