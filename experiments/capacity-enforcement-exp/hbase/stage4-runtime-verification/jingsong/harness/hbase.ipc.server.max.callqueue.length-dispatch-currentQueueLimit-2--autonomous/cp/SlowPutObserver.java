// Stage-4 o54: the filed coprocessor (B3a), verbatim except this comment. Sleeps o54.sleep.ms in prePut on table o54.
package o54;
import java.io.*; import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.wal.WALEdit;
public class SlowPutObserver implements RegionCoprocessor, RegionObserver {
  private long sleepMs;
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) { sleepMs = env.getConfiguration().getLong("o54.sleep.ms", 500); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, WALEdit edit) throws IOException {
    if (!"o54".equals(c.getEnvironment().getRegionInfo().getTable().getNameAsString())) return;
    try { Thread.sleep(sleepMs); } catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new InterruptedIOException(); }
  }
}
