/*
 * Stage-4 harness, order 82 (cluster tier, amendment A7): response-hold helper, called by hold.btm in
 * CallRunner.run AT INVOKE sendResponseIfReady, i.e. after ServerCall.setResponse has built the cellblock and the
 * protobuf header buffer of the call, before the response is handed to Netty.
 * It holds ONLY a call whose method is "Multi", and only while the flag file exists (100-ms sleeps; no lock held,
 * the call's own monitor is not taken yet). Safety: a hold ends after 50 s even if the flag stays.
 * Lines go to the RegionServer's stderr (.out file) with the prefix "O82 ".
 */
package o82;

import java.io.File;
import java.lang.reflect.Method;
import java.util.concurrent.atomic.AtomicLong;

public final class Hold {
  private static final AtomicLong CALLS = new AtomicLong();

  private Hold() {
  }

  static String methodName(Object call) {
    try {
      Method m = findMethod(call.getClass(), "getMethod");
      m.setAccessible(true);
      Object md = m.invoke(call);
      if (md == null) {
        return "";
      }
      Method g = md.getClass().getMethod("getName");
      g.setAccessible(true);
      return String.valueOf(g.invoke(md));
    } catch (Throwable t) {
      return "ERR:" + t;
    }
  }

  static Method findMethod(Class<?> c, String name) throws NoSuchMethodException {
    for (Class<?> k = c; k != null; k = k.getSuperclass()) {
      for (Method m : k.getDeclaredMethods()) {
        if (m.getName().equals(name) && m.getParameterCount() == 0) {
          return m;
        }
      }
    }
    throw new NoSuchMethodException(name);
  }

  public static void hold(String flag, Object call) {
    long c = CALLS.incrementAndGet();
    if (c == 1) {
      log("HOLD first-call (rule active) method=" + methodName(call));
    }
    File f = new File(flag);
    if (!f.exists()) {
      return;
    }
    String mn = methodName(call);
    if (!"Multi".equals(mn)) {
      return;
    }
    long t0 = System.currentTimeMillis();
    log("HOLD begin calls=" + c + " method=" + mn);
    try {
      while (f.exists() && System.currentTimeMillis() - t0 < 50000) {
        Thread.sleep(100);
      }
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      log("HOLD interrupted");
    }
    log("HOLD end calls=" + c + " heldMs=" + (System.currentTimeMillis() - t0) + " flagStill=" + f.exists());
  }

  static void log(String m) {
    System.err.println("O82 epoch=" + (System.currentTimeMillis() / 1000.0) + " thread="
      + Thread.currentThread().getName() + " " + m);
    System.err.flush();
  }
}
