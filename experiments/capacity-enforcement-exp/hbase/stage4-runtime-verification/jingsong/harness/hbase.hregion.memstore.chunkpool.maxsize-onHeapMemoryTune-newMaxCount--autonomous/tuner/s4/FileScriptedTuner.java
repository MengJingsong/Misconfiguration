package s4;
// Stage-4 order 69 (B3a as filed): a scripted HeapMemoryTuner. Reads "<memstoreFraction> <blockCacheFraction>" from
// the file named by s4.tuner.file; asks for tuning only when the values differ from the current ones.
import java.nio.charset.StandardCharsets; import java.nio.file.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
public class FileScriptedTuner implements HeapMemoryTuner {
  private Configuration conf;
  public void setConf(Configuration c) { conf = c; }
  public Configuration getConf() { return conf; }
  public TunerResult tune(TunerContext ctx) {
    try {
      Path p = Paths.get(conf.get("s4.tuner.file"));
      if (!Files.exists(p)) return new TunerResult(false);
      String[] f = new String(Files.readAllBytes(p), StandardCharsets.UTF_8).trim().split("\\s+");
      float ms = Float.parseFloat(f[0]), bc = Float.parseFloat(f[1]);
      if (Math.abs(ms - ctx.getCurMemStoreSize()) < 1e-4 && Math.abs(bc - ctx.getCurBlockCacheSize()) < 1e-4)
        return new TunerResult(false);
      TunerResult r = new TunerResult(true); r.setMemStoreSize(ms); r.setBlockCacheSize(bc); return r;
    } catch (Exception e) { return new TunerResult(false); }
  }
}
