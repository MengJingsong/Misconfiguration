package capexp;
// Flush-stall coprocessor of the case file's B3a, verbatim apart from this comment (order 85, stage 4).
import java.io.IOException; import java.util.Optional;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.regionserver.FlushLifeCycleTracker;
public class SlowFlushObserver implements RegionCoprocessor, RegionObserver {
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void preFlush(ObserverContext<RegionCoprocessorEnvironment> c, FlushLifeCycleTracker t)
      throws IOException {
    long d = c.getEnvironment().getConfiguration().getLong("capexp.delay.ms", 0);
    if (d > 0) { try { Thread.sleep(d); } catch (InterruptedException e) { Thread.currentThread().interrupt(); } }
  }
}
