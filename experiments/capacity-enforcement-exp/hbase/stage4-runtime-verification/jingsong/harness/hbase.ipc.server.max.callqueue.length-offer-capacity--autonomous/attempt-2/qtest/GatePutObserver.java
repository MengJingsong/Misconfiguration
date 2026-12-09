// Stage-4 o42 gate coprocessor (B3a HoldObserver as amended A4: same prePut wait loop; gate path from the RS conf key test.gate.file): holds the one general handler while the gate file exists.
package qtest;
import java.io.*; import java.nio.file.*; import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.wal.WALEdit;
public class GatePutObserver implements RegionCoprocessor, RegionObserver {
  private Path gate;
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) {
    gate = Paths.get(env.getConfiguration().get("test.gate.file", "/tmp/qtest.gate")); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e)
      throws IOException {
    while (Files.exists(gate)) {
      try { Thread.sleep(50); } catch (InterruptedException ie) {
        Thread.currentThread().interrupt(); throw new InterruptedIOException(); } } }
}
