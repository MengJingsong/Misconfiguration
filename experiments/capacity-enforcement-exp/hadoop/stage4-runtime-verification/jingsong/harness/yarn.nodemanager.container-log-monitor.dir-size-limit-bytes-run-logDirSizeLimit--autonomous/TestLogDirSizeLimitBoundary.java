/*
 * Stage-4 harness, order 63 (yarn.nodemanager.container-log-monitor.dir-size-limit-bytes,
 * ContainersMonitorImpl.java:911). Case file B2 + amendments A1-A3 (2026-12-05).
 * Not upstream; copied into the nodemanager module of a per-run source copy.
 */
package org.apache.hadoop.yarn.server.nodemanager.containermanager.monitor;

import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.Collections;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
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
import org.apache.hadoop.yarn.event.Event;
import org.apache.hadoop.yarn.event.EventHandler;
import org.apache.hadoop.yarn.server.nodemanager.ContainerExecutor;
import org.apache.hadoop.yarn.server.nodemanager.Context;
import org.apache.hadoop.yarn.server.nodemanager.LocalDirsHandlerService;
import org.apache.hadoop.yarn.server.nodemanager.NodeManager.NMContext;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.BaseContainerManagerTest;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.application.Application;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.container.Container;
import org.apache.hadoop.yarn.server.nodemanager.containermanager.container.ContainerKillEvent;
import org.apache.hadoop.yarn.util.LinuxResourceCalculatorPlugin;
import org.apache.hadoop.yarn.util.ResourceCalculatorPlugin;
import org.junit.Before;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runners.MethodSorters;
import org.slf4j.LoggerFactory;

@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class TestLogDirSizeLimitBoundary extends BaseContainerManagerTest {

  static final int CHUNK = 65536;
  static final long INTERVAL_MS = 100;
  static final long WRITER_SLEEP_MS = 50;
  static final Pattern SIZE = Pattern.compile("Log Directory Size: (\\d+)");
  static final AtomicLong STAMP = new AtomicLong(System.currentTimeMillis());

  public TestLogDirSizeLimitBoundary() throws UnsupportedFileSystemException {
    super();
  }

  static {
    LOG = LoggerFactory.getLogger(TestLogDirSizeLimitBoundary.class);
  }

  @Before
  public void setup() throws IOException {
    conf.setClass(YarnConfiguration.NM_MON_RESOURCE_CALCULATOR,
        LinuxResourceCalculatorPlugin.class, ResourceCalculatorPlugin.class);
    conf.setBoolean(YarnConfiguration.NM_MEMORY_RESOURCE_ENFORCED, false);
    super.setup();
  }

  /** Records kill events; runs synchronously in the log monitor thread. */
  static class KillRecorder implements EventHandler<Event> {
    final File dir;
    final AtomicBoolean killed = new AtomicBoolean(false);
    final AtomicInteger events = new AtomicInteger();
    volatile long tKillNanos = -1;
    volatile int exitStatus = Integer.MIN_VALUE;
    volatile String msg = "";
    volatile long dHandler = -1;

    KillRecorder(File dir) {
      this.dir = dir;
    }

    @Override
    public void handle(Event event) {
      if (event instanceof ContainerKillEvent) {
        ContainerKillEvent k = (ContainerKillEvent) event;
        if (events.incrementAndGet() == 1) {
          tKillNanos = System.nanoTime();
          exitStatus = k.getContainerExitStatus();
          msg = k.getDiagnostic();
          dHandler = FileUtil.getDU(dir);
        }
        killed.set(true);
      }
    }

    long dCheck() {
      Matcher m = SIZE.matcher(msg);
      return m.find() ? Long.parseLong(m.group(1)) : -1;
    }
  }

  class Run {
    final ApplicationId appId;
    final ContainerId cid;
    final File dir;
    final KillRecorder rec;
    final ContainersMonitorImpl monitor;

    Run(long limit, boolean enabled) throws Exception {
      appId = ApplicationId.newInstance(STAMP.incrementAndGet(), 1);
      ApplicationAttemptId attemptId =
          ApplicationAttemptId.newInstance(appId, 1);
      cid = ContainerId.newContainerId(attemptId, 1);
      final String user = "someuser";
      Application app = mock(Application.class);
      doReturn(user).when(app).getUser();
      doReturn(appId).when(app).getAppId();
      Container container = mock(Container.class);
      doReturn(cid).when(container).getContainerId();
      doReturn(user).when(container).getUser();
      dir = new File(new File(localLogDir, appId.toString()), cid.toString());
      FileUtil.fullyDelete(dir);
      if (!dir.mkdirs()) {
        throw new IOException("mkdirs " + dir);
      }
      LocalDirsHandlerService dirsHandler = mock(LocalDirsHandlerService.class);
      doReturn(Collections.singletonList(localLogDir.getAbsolutePath()))
          .when(dirsHandler).getLogDirsForRead();
      Context ctx = new NMContext(context.getContainerTokenSecretManager(),
          context.getNMTokenSecretManager(), dirsHandler,
          context.getApplicationACLsManager(), context.getNMStateStore(),
          false, conf);
      Configuration mc = new Configuration(conf);
      mc.setBoolean(YarnConfiguration.NM_PMEM_CHECK_ENABLED, false);
      mc.setBoolean(YarnConfiguration.NM_VMEM_CHECK_ENABLED, false);
      mc.setBoolean(YarnConfiguration.NM_CONTAINER_METRICS_ENABLE, false);
      mc.setBoolean(YarnConfiguration.NM_CONTAINER_LOG_MONITOR_ENABLED,
          enabled);
      mc.setLong(YarnConfiguration.NM_CONTAINER_LOG_DIR_SIZE_LIMIT_BYTES,
          limit);
      mc.setLong(YarnConfiguration.NM_CONTAINER_LOG_TOTAL_SIZE_LIMIT_BYTES,
          1000000000000L);
      mc.setLong(YarnConfiguration.NM_CONTAINER_LOG_MON_INTERVAL_MS,
          INTERVAL_MS);
      rec = new KillRecorder(dir);
      AsyncDispatcher dispatcher = mock(AsyncDispatcher.class);
      doReturn(rec).when(dispatcher).getEventHandler();
      monitor = new ContainersMonitorImpl(mock(ContainerExecutor.class),
          dispatcher, ctx);
      monitor.init(mc);
      monitor.start();
      ctx.getApplications().put(appId, app);
      ctx.getContainers().put(cid, container);
      monitor.handle(new ContainerStartMonitoringEvent(cid, 1, 1, 1, 0, 0));
    }
  }

  private static void out(String s) {
    System.out.println(s);
    System.out.flush();
  }

  /** One streaming run (A2). */
  private void streamRun(String arm, int rep, long limit, boolean enabled)
      throws Exception {
    final Run r = new Run(limit, enabled);
    final long stopAt = 4 * limit;
    final AtomicLong written = new AtomicLong();
    final AtomicInteger chunks = new AtomicInteger();
    final byte[] buf = new byte[CHUNK];
    Arrays.fill(buf, (byte) 'x');
    final File stdout = new File(r.dir, "stdout");
    final long t0 = System.nanoTime();
    Thread writer = new Thread(() -> {
      try (FileOutputStream fos = new FileOutputStream(stdout, true)) {
        while (!r.rec.killed.get() && written.get() < stopAt) {
          int n = (int) Math.min(CHUNK, stopAt - written.get());
          fos.write(buf, 0, n);
          written.addAndGet(n);
          chunks.incrementAndGet();
          Thread.sleep(WRITER_SLEEP_MS);
        }
      } catch (Exception e) {
        out("LDS-WRITER-ERROR," + arm + "," + rep + "," + e);
      }
    }, "lds-writer");
    writer.start();
    long deadline = System.currentTimeMillis() + 60000;
    long writerDoneAt = -1;
    while (System.currentTimeMillis() < deadline) {
      if (r.rec.killed.get() && !writer.isAlive()) {
        break;
      }
      if (!writer.isAlive()) {
        if (writerDoneAt < 0) {
          writerDoneAt = System.currentTimeMillis();
        } else if (System.currentTimeMillis() - writerDoneAt >= 2000) {
          break;
        }
      }
      Thread.sleep(10);
    }
    writer.join(5000);
    r.monitor.stop();
    long dFinal = FileUtil.getDU(r.dir);
    String m = r.rec.msg;
    long tKillMs = r.rec.tKillNanos < 0 ? -1
        : (r.rec.tKillNanos - t0) / 1000000;
    out("LDS," + arm + "," + rep + "," + limit + "," + enabled + ","
        + r.rec.events.get() + "," + r.rec.exitStatus + ","
        + m.contains("single log directory limit") + ","
        + m.contains("total log limit") + "," + r.rec.dCheck() + ","
        + r.rec.dHandler + "," + dFinal + "," + written.get() + ","
        + chunks.get() + "," + tKillMs);
    if (!m.isEmpty()) {
      out("LDS-MSG," + arm + "," + rep + "," + m.replace('\n', ' '));
    }
  }

  @Test
  public void testL1M() throws Exception {
    for (int rep = 1; rep <= 3; rep++) {
      streamRun("L1M", rep, 1048576L, true);
    }
  }

  @Test
  public void testL4M() throws Exception {
    for (int rep = 1; rep <= 3; rep++) {
      streamRun("L4M", rep, 4194304L, true);
    }
  }

  @Test
  public void testL16M() throws Exception {
    for (int rep = 1; rep <= 3; rep++) {
      streamRun("L16M", rep, 16777216L, true);
    }
  }

  @Test
  public void testControlDisabled() throws Exception {
    streamRun("CONTROL", 1, 1048576L, false);
  }

  @Test
  public void testBoundary() throws Exception {
    final long limit = 1048576L;
    Run r = new Run(limit, true);
    File stdout = new File(r.dir, "stdout");
    byte[] buf = new byte[(int) limit];
    Arrays.fill(buf, (byte) 'x');
    try (FileOutputStream fos = new FileOutputStream(stdout, true)) {
      fos.write(buf);
    }
    long duAtL = FileUtil.getDU(r.dir);
    Thread.sleep(10 * INTERVAL_MS);
    int eventsAtL = r.rec.events.get();
    long tAppend = System.nanoTime();
    try (FileOutputStream fos = new FileOutputStream(stdout, true)) {
      fos.write('x');
    }
    long duAtL1 = FileUtil.getDU(r.dir);
    long deadline = System.currentTimeMillis() + 2000;
    while (!r.rec.killed.get() && System.currentTimeMillis() < deadline) {
      Thread.sleep(1);
    }
    Thread.sleep(3 * INTERVAL_MS);
    r.monitor.stop();
    long tb = r.rec.tKillNanos < 0 ? -1
        : (r.rec.tKillNanos - tAppend) / 1000000;
    out("LDS-B,BOUNDARY,1," + limit + ",duAtL=" + duAtL + ",eventsAtL="
        + eventsAtL + ",duAtL+1=" + duAtL1 + ",eventsTotal="
        + r.rec.events.get() + ",exitStatus=" + r.rec.exitStatus
        + ",singleMsg=" + r.rec.msg.contains("single log directory limit")
        + ",dCheck=" + r.rec.dCheck() + ",tbMs=" + tb);
    if (!r.rec.msg.isEmpty()) {
      out("LDS-MSG,BOUNDARY,1," + r.rec.msg.replace('\n', ' '));
    }
  }
}
