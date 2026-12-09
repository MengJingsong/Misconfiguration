/*
 * Stage-4 harness, order 47 (cluster tier, A6): RSReport-handler stall helper, called by hold.btm at
 * MasterRpcServices.regionServerReport entry (adapted from order 38's Hold.java).
 * It holds ONLY a thread whose name starts with "MasterFifoRpcScheduler.RSReport.handler-pool" (the single RSReport
 * handler, H_rs = 1), and only while the flag file exists: the thread sleeps in 100-ms steps holding the call it is
 * running (its request frame stays pinned, as for the unit tier's gated handler). A call run inline by
 * CallerRunsPolicy on a netty event-loop thread is never held. Sleeping holds no lock (unlike a JDWP suspend of a
 * thread parked in ArrayBlockingQueue.take, which the case as filed used). Every line goes to the master's stderr
 * (.out file) with the prefix "O47 ".
 */
package o47;

import java.io.File;
import java.util.concurrent.atomic.AtomicLong;

public final class Hold {
  private static final AtomicLong CALLS = new AtomicLong();
  private static final String PREFIX = "MasterFifoRpcScheduler.RSReport.handler-pool";

  private Hold() {
  }

  public static void hold(String flag) {
    long c = CALLS.incrementAndGet();
    String tn = Thread.currentThread().getName();
    if (c == 1) {
      log("HOLD first-call (rule active)");
    }
    if (!tn.startsWith(PREFIX)) {
      return;
    }
    File f = new File(flag);
    if (!f.exists()) {
      return;
    }
    long t0 = System.currentTimeMillis();
    log("HOLD begin calls=" + c);
    try {
      while (f.exists()) {
        Thread.sleep(100);
      }
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      log("HOLD interrupted");
    }
    log("HOLD end calls=" + c + " heldMs=" + (System.currentTimeMillis() - t0));
  }

  static void log(String m) {
    System.err.println("O47 epoch=" + (System.currentTimeMillis() / 1000.0) + " thread="
      + Thread.currentThread().getName() + " " + m);
    System.err.flush();
  }
}
