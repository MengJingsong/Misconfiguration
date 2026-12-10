// Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), queue order 83, case
// hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous, cluster tier B3 as amended
// (A5-A7, 2026-12-10). A RegionServer coprocessor loaded with hbase.coprocessor.region.classes (jar on
// HBASE_CLASSPATH). For tables whose name starts with "capprobe" it
//  (1) appends one line per scan RPC with cells (postScannerNext = end of RSRpcServices.scan for that RPC):
//      "RPC <epochMs> <table> heap=<sum cell.heapSize()> data=<sum estimatedSerializedSizeOf> cells=<n>
//       results=<n> maxCellHeap=<b> class=<cell class>" to <capprobe.dir>/rpc.log; this is the check's own operand;
//  (2) holds the handler (sleep loop, lock-free) on the N-th cell-bearing RPC counted since the flag file
//      <capprobe.dir>/HOLD appeared (N = the file's content), until HOLD is removed or 30 s pass, so the RS keeps
//      that RPC's List<Result> and the HFile blocks its cells reference while the runner reads the live heap.
//      It writes <capprobe.dir>/HELD (epoch, heap, cells) when the hold starts. The count resets on any RPC
//      seen while HOLD is absent.
// Not upstream code.
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CoprocessorEnvironment;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.regionserver.InternalScanner;

public class HoldObserver implements RegionCoprocessor, RegionObserver {
  private static final AtomicInteger COUNT = new AtomicInteger();
  private static final Object LOCK = new Object();
  private Path dir;

  @Override
  public void start(CoprocessorEnvironment env) throws IOException {
    dir = Paths.get(env.getConfiguration().get("capprobe.dir", "/tmp/capprobe"));
    Files.createDirectories(dir);
  }

  @Override
  public Optional<RegionObserver> getRegionObserver() {
    return Optional.of(this);
  }

  private void append(String s) {
    synchronized (LOCK) {
      try (FileOutputStream o = new FileOutputStream(dir.resolve("rpc.log").toFile(), true)) {
        o.write((s + "\n").getBytes(StandardCharsets.UTF_8));
      } catch (IOException e) {
        // the runner sees the missing line
      }
    }
  }

  @Override
  public boolean postScannerNext(ObserverContext<RegionCoprocessorEnvironment> c, InternalScanner s,
    List<Result> results, int limit, boolean hasNext) {
    String tn = c.getEnvironment().getRegionInfo().getTable().getNameAsString();
    if (!tn.startsWith("capprobe")) {
      return hasNext;
    }
    long heap = 0, data = 0, cells = 0, maxCell = 0;
    String cls = "-";
    for (Result r : results) {
      for (Cell cell : r.rawCells()) {
        heap += cell.heapSize();
        data += PrivateCellUtil.estimatedSerializedSizeOf(cell);
        maxCell = Math.max(maxCell, cell.heapSize());
        cells++;
        cls = cell.getClass().getSimpleName();
      }
    }
    if (cells == 0) {
      return hasNext;
    }
    long now = System.currentTimeMillis();
    append("RPC " + now + " " + tn + " heap=" + heap + " data=" + data + " cells=" + cells + " results="
      + results.size() + " maxCellHeap=" + maxCell + " class=" + cls);
    Path hold = dir.resolve("HOLD");
    if (!Files.exists(hold)) {
      COUNT.set(0);
      return hasNext;
    }
    int target;
    try {
      target = Integer.parseInt(new String(Files.readAllBytes(hold), StandardCharsets.UTF_8).trim());
    } catch (Exception e) {
      target = -1;
    }
    int n = COUNT.incrementAndGet();
    if (n == target) {
      try {
        Files.write(dir.resolve("HELD"), ("HELD " + now + " " + tn + " n=" + n + " heap=" + heap + " cells="
          + cells + "\n").getBytes(StandardCharsets.UTF_8));
      } catch (IOException e) {
        // the runner times out waiting
      }
      long t0 = System.currentTimeMillis();
      while (Files.exists(hold) && System.currentTimeMillis() - t0 < 30000) {
        try {
          Thread.sleep(50);
        } catch (InterruptedException e) {
          Thread.currentThread().interrupt();
          break;
        }
      }
      append("RELEASED " + System.currentTimeMillis() + " " + tn + " n=" + n + " heldMs="
        + (System.currentTimeMillis() - t0) + " results=" + results.size());
    }
    return hasNext;
  }
}
