// Stage-4 o45 coprocessor (B3a as amended A5): holds the handler in prePut while the gate file exists (the file path is
// the RS configuration key test.gate.file), then bypasses the put (as filed) so that memstore and WAL do not grow.
// Adapted from order 44's GateBypassObserver.
package o45;
import java.io.*; import java.nio.file.*; import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.wal.WALEdit;
public class GateObserver implements RegionCoprocessor, RegionObserver {
  private Path gate;
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) {
    gate = Paths.get(env.getConfiguration().get("test.gate.file", "/tmp/o45.gate")); }
  @Override public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e)
      throws IOException {
    while (Files.exists(gate)) {
      try { Thread.sleep(50); } catch (InterruptedException ie) {
        Thread.currentThread().interrupt(); throw new InterruptedIOException(); } }
    c.bypass(); }
}
