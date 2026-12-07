/*
 * Stage-4 probe for yarn.nodemanager.container-log-monitor.total-size-limit-bytes (order 64), case file B2 + A2.
 * Arms U1-U7; prints LTL-CONF / LTL / LTL-END lines; asserts nothing about the outcome.
 */
package org.apache.hadoop.yarn.server.nodemanager.containermanager.monitor;

import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.fs.UnsupportedFileSystemException;
import org.apache.hadoop.yarn.api.records.ApplicationAttemptId;
import org.apache.hadoop.yarn.api.records.ApplicationId;
import org.apache.hadoop.yarn.api.records.ContainerId;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.event.AsyncDispatcher;
import org.apache.hadoop.yarn.event.EventHandler;
import org.apache.hadoop.yarn.server.nodemanager.ContainerExecutor;
import org.apache.hadoop.yarn.server.nodemanager.Context;
import org.apache.hadoop.yarn.server.nodemanager.LocalDirsHandlerService;
import org.apache.hadoop.yarn.server.nodemanager.NodeManager.NMContext;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.BaseContainerManagerTest;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.application.Application;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.container.Container;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.container.ContainerKillEvent;
import org.junit.Test;
import org.mockito.Mockito;
import org.mockito.invocation.Invocation;
import org.slf4j.LoggerFactory;

public class TestLogTotalLimitProbe extends BaseContainerManagerTest {

  public TestLogTotalLimitProbe() throws UnsupportedFileSystemException {
    super();
  }

  static {
    LOG = LoggerFactory.getLogger(TestLogTotalLimitProbe.class);
  }

  private static final Pattern LIMIT = Pattern.compile("Limit: (\\d+)");
  private static final Pattern TOTAL_N = Pattern.compile("Total Size: >=(\\d+)");
  private static final Pattern DIR_N = Pattern.compile("Log Directory Size: (\\d+)");
  private static final byte[] ZEROS = new byte[1 << 20];

  /** Arm parameters. dirLimit/totalLimit < 0 means "not set" (yarn-default.xml). */
  private void runArm(String arm, int appNum, int nDirs, boolean enabled, long dirLimit,
      long totalLimit, long chunk, int maxSteps) throws Exception {
    final String user = "someuser";
    ApplicationId appId = ApplicationId.newInstance(1, appNum);
    ApplicationAttemptId attemptId = ApplicationAttemptId.newInstance(appId, 1);
    ContainerId cid = ContainerId.newContainerId(attemptId, 1);
    Application app = mock(Application.class);
    doReturn(user).when(app).getUser();
    doReturn(appId).when(app).getAppId();
    Container container = mock(Container.class);
    doReturn(cid).when(container).getContainerId();
    doReturn(user).when(container).getUser();

    File armDir = new File(localLogDir, arm).getAbsoluteFile();
    List<String> logDirs = new ArrayList<>();
    List<File> clogDirs = new ArrayList<>();
    StringBuilder logDirsCsv = new StringBuilder();
    for (int i = 1; i <= nDirs; i++) {
      File d = new File(armDir, "dir" + i);
      logDirs.add(d.getAbsolutePath());
      File c = new File(new File(d, appId.toString()), cid.toString());
      c.mkdirs();
      clogDirs.add(c);
      if (i > 1) {
        logDirsCsv.append(',');
      }
      logDirsCsv.append(d.getAbsolutePath());
    }
    LocalDirsHandlerService mockDirsHandler = mock(LocalDirsHandlerService.class);
    doReturn(logDirs).when(mockDirsHandler).getLogDirsForRead();
    Context ctx = new NMContext(context.getContainerTokenSecretManager(),
        context.getNMTokenSecretManager(), mockDirsHandler,
        context.getApplicationACLsManager(), context.getNMStateStore(), false, conf);

    Configuration monitorConf = new Configuration(conf);
    monitorConf.setBoolean(YarnConfiguration.NM_PMEM_CHECK_ENABLED, false);
    monitorConf.setBoolean(YarnConfiguration.NM_VMEM_CHECK_ENABLED, false);
    monitorConf.setBoolean(YarnConfiguration.NM_CONTAINER_METRICS_ENABLE, false);
    monitorConf.setBoolean(YarnConfiguration.NM_CONTAINER_LOG_MONITOR_ENABLED, enabled);
    if (dirLimit >= 0) {
      monitorConf.setLong(YarnConfiguration.NM_CONTAINER_LOG_DIR_SIZE_LIMIT_BYTES, dirLimit);
    }
    if (totalLimit >= 0) {
      monitorConf.setLong(YarnConfiguration.NM_CONTAINER_LOG_TOTAL_SIZE_LIMIT_BYTES, totalLimit);
    }
    monitorConf.setLong(YarnConfiguration.NM_CONTAINER_LOG_MON_INTERVAL_MS, 10);
    monitorConf.set(YarnConfiguration.NM_LOG_DIRS, logDirsCsv.toString());

    EventHandler mockHandler = mock(EventHandler.class);
    AsyncDispatcher mockDispatcher = mock(AsyncDispatcher.class);
    doReturn(mockHandler).when(mockDispatcher).getEventHandler();
    ContainersMonitorImpl monitor = new ContainersMonitorImpl(
        mock(ContainerExecutor.class), mockDispatcher, ctx);
    monitor.init(monitorConf);
    long L = (Long) field(monitor, "logTotalSizeLimit");
    System.out.println("LTL-RAW," + arm + ",total-key=" + monitorConf.getRaw(
        YarnConfiguration.NM_CONTAINER_LOG_TOTAL_SIZE_LIMIT_BYTES) + ",dir-key=" + monitorConf.getRaw(
        YarnConfiguration.NM_CONTAINER_LOG_DIR_SIZE_LIMIT_BYTES));
    System.out.println("LTL-CONF," + arm + ",logTotalSizeLimit=" + L
        + ",logDirSizeLimit=" + field(monitor, "logDirSizeLimit")
        + ",logCheckInterval=" + field(monitor, "logCheckInterval")
        + ",logMonitorEnabled=" + field(monitor, "logMonitorEnabled")
        + ",nDirs=" + nDirs + ",chunk=" + chunk + ",maxSteps=" + maxSteps);
    monitor.start();
    try {
      ctx.getApplications().put(appId, app);
      ctx.getContainers().put(cid, container);
      monitor.handle(new ContainerStartMonitoringEvent(cid, 1, 1, 1, 0, 0));
      long total = 0;
      for (int step = 1; step <= maxSteps; step++) {
        File target = new File(clogDirs.get((step - 1) % nDirs), "log");
        append(target, chunk);
        Thread.sleep(100);
        total = 0;
        long maxDir = 0;
        for (File c : clogDirs) {
          long du = FileUtil.getDU(c);
          total += du;
          maxDir = Math.max(maxDir, du);
        }
        List<ContainerKillEvent> evs = killEvents(mockHandler);
        String line = "LTL," + arm + "," + L + "," + step + "," + total + "," + maxDir + ","
            + evs.size();
        if (!evs.isEmpty()) {
          line += "," + describe(evs.get(0));
        } else {
          line += ",,,,";
        }
        System.out.println(line);
        if (!evs.isEmpty()) {
          for (int i = 0; i < evs.size(); i++) {
            System.out.println("LTL-DIAG," + arm + "," + i + ","
                + evs.get(i).getDiagnostic().replace('\n', '|'));
          }
          break;
        }
      }
      Thread.sleep(500);
      List<ContainerKillEvent> after = killEvents(mockHandler);
      int otherEvents = Mockito.mockingDetails(mockHandler).getInvocations().size() - after.size();
      System.out.println("LTL-END," + arm + "," + after.size() + "," + total + ",otherEvents="
          + otherEvents);
    } finally {
      monitor.stop();
      FileUtil.fullyDelete(armDir);
    }
  }

  private static Object field(Object o, String name) throws Exception {
    Field f = ContainersMonitorImpl.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }

  private static void append(File f, long n) throws IOException {
    try (FileOutputStream out = new FileOutputStream(f, true)) {
      long left = n;
      while (left > 0) {
        int k = (int) Math.min(left, ZEROS.length);
        out.write(ZEROS, 0, k);
        left -= k;
      }
    }
  }

  private static List<ContainerKillEvent> killEvents(EventHandler h) {
    List<ContainerKillEvent> out = new ArrayList<>();
    for (Invocation inv : Mockito.mockingDetails(h).getInvocations()) {
      for (Object a : inv.getArguments()) {
        if (a instanceof ContainerKillEvent) {
          out.add((ContainerKillEvent) a);
        }
      }
    }
    return out;
  }

  private static String describe(ContainerKillEvent e) {
    String d = e.getDiagnostic();
    String kind = d.contains("container total log limit") ? "TOTAL"
        : d.contains("single log directory limit") ? "DIR" : "OTHER";
    Matcher m = LIMIT.matcher(d);
    String lim = m.find() ? m.group(1) : "";
    Matcher n = (kind.equals("DIR") ? DIR_N : TOTAL_N).matcher(d);
    String nv = n.find() ? n.group(1) : "";
    return e.getContainerExitStatus() + "," + kind + "," + lim + "," + nv;
  }

  @Test
  public void testU1Total1000() throws Exception {
    runArm("U1", 11, 2, true, 10000L, 1000L, 100L, 25);
  }

  @Test
  public void testU2Total100000() throws Exception {
    runArm("U2", 12, 2, true, 1000000L, 100000L, 10000L, 25);
  }

  @Test
  public void testU3Total10000000() throws Exception {
    runArm("U3", 13, 2, true, 100000000L, 10000000L, 1000000L, 25);
  }

  @Test
  public void testU4Disabled() throws Exception {
    runArm("U4", 14, 2, false, 1000000L, 100000L, 10000L, 25);
  }

  @Test
  public void testU5SingleDirTotalBelowDir() throws Exception {
    runArm("U5", 15, 1, true, 1000000L, 100000L, 10000L, 25);
  }

  @Test
  public void testU6SingleDirTotalAboveDir() throws Exception {
    runArm("U6", 16, 1, true, 100000L, 1000000L, 10000L, 25);
  }

  @Test
  public void testU7Default12Dirs() throws Exception {
    runArm("U7", 17, 12, true, -1L, -1L, 100000000L, 110);
  }
}
