// Stage-4 o55 cluster-tier hold coprocessor: B3a listing as filed; only the HOLD default path is set to this run's folder
// (B3a: "Adjust the HOLD default if $RUN differs"). Blocks every put while the hold file exists.
import java.io.*; import java.util.Optional;
import org.apache.hadoop.hbase.client.Put; import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.wal.WALEdit;
public class HoldPutObserver implements RegionCoprocessor, RegionObserver {
  private static final File HOLD = new File(System.getProperty("cq.hold",
    "/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1/hold"));
  public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put p, WALEdit e) throws IOException {
    while (HOLD.exists()) { try { Thread.sleep(100); } catch (InterruptedException x) { throw new InterruptedIOException(); } }
  }
}
