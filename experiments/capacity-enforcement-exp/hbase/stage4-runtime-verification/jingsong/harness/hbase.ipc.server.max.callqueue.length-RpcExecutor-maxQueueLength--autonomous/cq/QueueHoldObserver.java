// Stage-4 o53 (copied from o51) hold coprocessor (B3a as filed, default package): prePut sleeps in 100 ms steps while the file named by
// qhold.flag.path (read from the table-coprocessor arguments / configuration in start()) EXISTS, at most 900 s, then
// calls c.bypass(), so nothing is written to the memstore or WAL. Flag present = hold; flag absent = pass at once.
import java.io.File;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.wal.WALEdit;
public class QueueHoldObserver implements RegionCoprocessor, RegionObserver {
  private String flag;
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) { flag = env.getConfiguration().get("qhold.flag.path"); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e) throws IOException {
    long t0 = System.currentTimeMillis();
    while (flag != null && new File(flag).exists() && System.currentTimeMillis() - t0 < 900_000L) {
      try { Thread.sleep(100); } catch (InterruptedException ie) {
        Thread.currentThread().interrupt(); throw new InterruptedIOException(); }
    }
    c.bypass();
  }
}
