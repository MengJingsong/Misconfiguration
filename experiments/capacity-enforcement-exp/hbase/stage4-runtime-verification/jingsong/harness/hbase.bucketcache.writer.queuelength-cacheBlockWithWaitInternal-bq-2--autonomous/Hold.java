/*
 * Stage-4 harness, order 38 (A4): writer-stall helper called by stall.btm at BucketCache.doDrain entry (adapted from the
 * order-37 harness, renamed o37 -> o38; logic unchanged).
 * While the flag file exists the calling writer thread sleeps in 200-ms steps (it holds its batch, the
 * "receptacle", which stays in ramCache); the stall ends <= 0.2 s after the flag is removed, or on interrupt
 * (RegionServer shutdown, BucketCache.java:1854-1856). It touches nothing in the admission code (BucketCache.java:609-631).
 * Every line goes to the RegionServer's stderr (.out file) with the prefix "O38 ".
 */
package o38;

import java.io.File;
import java.util.concurrent.atomic.AtomicLong;

public final class Hold {
  private static final AtomicLong CALLS = new AtomicLong();

  private Hold() {
  }

  public static void hold(String flag, int entries) {
    long c = CALLS.incrementAndGet();
    if (c == 1) {
      log("HOLD first-call (rule active) entries=" + entries);
    }
    File f = new File(flag);
    if (!f.exists()) {
      return;
    }
    long t0 = System.currentTimeMillis();
    log("HOLD begin entries=" + entries + " calls=" + c);
    try {
      while (f.exists()) {
        Thread.sleep(200);
      }
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      log("HOLD interrupted");
    }
    log("HOLD end entries=" + entries + " heldMs=" + (System.currentTimeMillis() - t0));
  }

  static void log(String m) {
    System.err.println("O38 epoch=" + (System.currentTimeMillis() / 1000.0) + " thread="
      + Thread.currentThread().getName() + " " + m);
    System.err.flush();
  }
}
