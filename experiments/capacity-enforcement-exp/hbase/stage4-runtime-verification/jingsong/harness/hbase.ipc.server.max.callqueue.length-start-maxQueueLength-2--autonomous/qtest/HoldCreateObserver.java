// Stage-4 o46 master coprocessor (B3a as filed; release-file semantics as filed). Holds the master's general RPC handler
// in preCreateTable for tables named qfill_* while the release file is ABSENT (<= harness.max.hold.ms, default 600000),
// then throws DoNotRetryIOException("harness: refused <table>") so that no table or procedure is created.
package qtest;
import java.io.IOException; import java.io.InterruptedIOException;
import java.nio.file.*; import java.util.Optional;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.DoNotRetryIOException;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.coprocessor.*;
public class HoldCreateObserver implements MasterCoprocessor, MasterObserver {
  private Path release; private long maxHoldMs;
  @Override public Optional<MasterObserver> getMasterObserver() { return Optional.of(this); }
  @Override public void start(CoprocessorEnvironment env) {
    release = Paths.get(env.getConfiguration().get("harness.release.file", "/tmp/o46.release"));
    maxHoldMs = env.getConfiguration().getLong("harness.max.hold.ms", 600000L); }
  @Override public void preCreateTable(ObserverContext<MasterCoprocessorEnvironment> ctx, TableDescriptor desc,
      RegionInfo[] regions) throws IOException {
    if (!desc.getTableName().getNameAsString().startsWith("qfill_")) return;
    long t0 = System.currentTimeMillis();
    while (!Files.exists(release) && System.currentTimeMillis() - t0 < maxHoldMs) {
      try { Thread.sleep(100); } catch (InterruptedException ie) {
        Thread.currentThread().interrupt(); throw new InterruptedIOException(); } }
    throw new DoNotRetryIOException("harness: refused " + desc.getTableName()); }
}
