/*
 * Stage-4 probe for yarn.app.attempt.diagnostics.limit.kc (case
 * yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous, B2 + A3/A4).
 * Not upstream. Copied into the ResourceManager module of a per-run source copy only.
 */
package org.apache.hadoop.yarn.server.resourcemanager;

import java.lang.reflect.Field;
import java.lang.management.ManagementFactory;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.yarn.api.protocolrecords.FinishApplicationMasterRequest;
import org.apache.hadoop.yarn.api.records.ApplicationAttemptId;
import org.apache.hadoop.yarn.api.records.ApplicationId;
import org.apache.hadoop.yarn.api.records.FinalApplicationStatus;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.server.resourcemanager.recovery.MemoryRMStateStore;
import org.apache.hadoop.yarn.server.resourcemanager.recovery.records.ApplicationAttemptStateData;
import org.apache.hadoop.yarn.server.resourcemanager.recovery.records.ApplicationStateData;
import org.apache.hadoop.yarn.server.resourcemanager.recovery.records.impl.pb.ApplicationAttemptStateDataPBImpl;
import org.apache.hadoop.yarn.server.resourcemanager.rmapp.RMApp;
import org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.RMAppAttempt;
import org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.RMAppAttemptEvent;
import org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.RMAppAttemptImpl;
import org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.RMAppAttemptState;
import org.apache.hadoop.yarn.util.BoundedAppender;
import org.junit.Test;

public class TestDiagLimitProbe {

  static final int[] LS = {1, 64, 1024, 2097151};
  static final int[] MS_A = {512, 1024, 65536, 1048576};
  static final int[] MS_B = {0, 512, 1024, 65536, 1048576};

  static String msg(int n) {
    StringBuilder sb = new StringBuilder(Math.max(n, 1));
    for (int i = 0; i < n - 8 && i >= 0; i++) {
      sb.append((char) ('a' + i % 26));
    }
    if (n >= 8) {
      sb.append("TAIL-END");
    }
    return sb.toString();
  }

  static Object field(Object o, Class<?> c, String name) throws Exception {
    Field f = c.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }

  static int capacityOf(BoundedAppender a) throws Exception {
    return ((StringBuilder) field(a, BoundedAppender.class, "messages")).capacity();
  }

  static void jvmLine() {
    System.out.println("DIAG-JVM,java.version=" + System.getProperty("java.version")
        + ",maxMemory=" + Runtime.getRuntime().maxMemory()
        + ",vm=" + ManagementFactory.getRuntimeMXBean().getVmName());
  }

  @Test
  public void testPartA() throws Exception {
    jvmLine();
    StringBuilder f = new StringBuilder(1000);
    for (int i = 0; i < 1000; i++) {
      f.append((char) ('0' + i % 10));
    }
    String filler = f.toString();
    for (int l : LS) {
      for (int m : MS_A) {
        BoundedAppender a = new BoundedAppender(l * 1024);
        a.append(msg(m));
        int capFirst = capacityOf(a);
        for (int k = 0; k < 1000; k++) {
          a.append(filler);
        }
        long t = (long) m + 1000000L;
        System.out.println("DIAG-A," + l + "," + m + "," + t + "," + a.length() + ","
            + a.toString().length() + "," + capFirst + "," + capacityOf(a));
      }
    }
  }

  @Test
  public void testPartB() throws Exception {
    jvmLine();
    for (int l : LS) {
      for (int m : MS_B) {
        runB(l, m);
      }
    }
  }

  private void runB(int l, int m) throws Exception {
    Configuration conf = new YarnConfiguration();
    conf.setInt(YarnConfiguration.APP_ATTEMPT_DIAGNOSTICS_LIMIT_KC, l);
    conf.setBoolean(YarnConfiguration.RECOVERY_ENABLED, true);
    conf.set(YarnConfiguration.RM_STORE, MemoryRMStateStore.class.getName());
    MemoryRMStateStore store = new MemoryRMStateStore();
    store.init(conf);
    MockRM rm = new MockRM(conf, store);
    try {
      rm.start();
      MockNM nm = rm.registerNode("h1:1234", 8192);
      RMApp app = MockRMAppSubmitter.submitWithMemory(1024, rm);
      MockAM am = MockRM.launchAndRegisterAM(app, rm, nm);
      String d = msg(m);
      am.unregisterAppAttempt(FinishApplicationMasterRequest.newInstance(
          FinalApplicationStatus.SUCCEEDED, d, ""), true);
      ApplicationAttemptId attemptId = am.getApplicationAttemptId();
      rm.waitForState(attemptId, RMAppAttemptState.FINISHING);
      ApplicationId appId = app.getApplicationId();
      RMAppAttempt attempt = rm.getRMContext().getRMApps().get(appId).getCurrentAppAttempt();
      BoundedAppender live = (BoundedAppender) field(attempt, RMAppAttemptImpl.class, "diagnostics");
      RMAppAttemptEvent ev = (RMAppAttemptEvent) field(attempt, RMAppAttemptImpl.class,
          "eventCausingFinalSaving");
      String evClass = ev == null ? "null" : ev.getClass().getSimpleName();
      int evLen = (ev == null || ev.getDiagnosticMsg() == null) ? -1 : ev.getDiagnosticMsg().length();
      ApplicationStateData appState = store.getState().getApplicationState().get(appId);
      ApplicationAttemptStateData as = appState.getAttempt(attemptId);
      String stored = as.getDiagnostics() == null ? "" : as.getDiagnostics();
      int storedBytes = ((ApplicationAttemptStateDataPBImpl) as).getProto().getSerializedSize();
      System.out.println("DIAG-B," + l + "," + m + "," + live.length() + "," + capacityOf(live) + ","
          + attempt.getDiagnostics().length() + "," + stored.length() + "," + stored.endsWith("TAIL-END")
          + "," + storedBytes + "," + evClass + "," + evLen);
    } finally {
      rm.stop();
    }
  }
}
