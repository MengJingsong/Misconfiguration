// Stage-4 o43 gate coprocessor, as filed in B3c (default package): prePut sleeps in 200 ms steps while the file named by
// the table-coprocessor argument gate.file does NOT exist, then returns. Gate file present = open; absent = closed.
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
public class SlowPutGate implements RegionCoprocessor, RegionObserver {
  private String gate;
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) { gate = env.getConfiguration().get("gate.file"); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e) throws IOException {
    while (!new File(gate).exists()) {
      try { Thread.sleep(200); } catch (InterruptedException ie) {
        Thread.currentThread().interrupt(); throw new InterruptedIOException(); }
    }
  }
}
