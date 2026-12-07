  // stage-4 harness (case B2a + amendment A2, 2026-12-03)
  @Test(timeout = 300000)
  public void testSingleDiskLimitBoundary() throws Exception {
    final long L = Long.getLong("s4.limit", 1048576L);
    final boolean kill = Boolean.parseBoolean(System.getProperty("s4.kill", "true"));
    final long intervalMs = Long.getLong("s4.interval", 100L);
    final long stopMult = Long.getLong("s4.stopmult", 4L);
    System.out.println("S4 cfg L=" + L + " kill=" + kill + " interval=" + intervalMs + " stopmult=" + stopMult);
    final int chunk = 16 * 1024;
    File d1 = new File(TEST_DIR, "s4-d1"), d2 = new File(TEST_DIR, "s4-d2");
    FileUtil.fullyDelete(d1); FileUtil.fullyDelete(d2); d1.mkdirs(); d2.mkdirs();
    JobConf conf = new JobConf();
    conf.setStrings(MRConfig.LOCAL_DIR, "file://" + d1.getAbsolutePath(), "file://" + d2.getAbsolutePath());
    conf.setLong(MRJobConfig.JOB_SINGLE_DISK_LIMIT_BYTES, L);
    conf.setBoolean(MRJobConfig.JOB_SINGLE_DISK_LIMIT_KILL_LIMIT_EXCEED, kill);
    conf.setLong(MRJobConfig.JOB_SINGLE_DISK_LIMIT_CHECK_INTERVAL_MS, intervalMs);
    conf.setLong(MRJobConfig.TASK_PROGRESS_REPORT_INTERVAL, intervalMs);
    ExitUtil.disableSystemExit(); ExitUtil.resetFirstExitException();
    final AtomicBoolean exited = new AtomicBoolean(false);
    Task task = new DummyTask(); task.setConf(conf);
    DummyTaskReporter reporter = new DummyTaskReporter(task);
    reporter.startDiskLimitCheckerThreadIfNeeded();
    Thread t = new Thread(reporter);
    t.setUncaughtExceptionHandler((th, ex) -> { if (ex instanceof ExitUtil.ExitException) exited.set(true); });
    t.start();
    long cap = (L > 0 ? L : 1048576L);
    byte[] b = new byte[chunk];
    try (FileOutputStream o1 = new FileOutputStream(new File(d1, "f1"));
         FileOutputStream o2 = new FileOutputStream(new File(d2, "f2"))) {
      for (long w = 0; w < cap * 3 / 4; w += chunk) { o1.write(b); o2.write(b); }
    }
    for (int i = 0; i < 10; i++) { reporter.setProgressFlag(); Thread.sleep(intervalMs); }
    System.out.println("S4 phase1 du1=" + FileUtil.getDU(d1) + " du2=" + FileUtil.getDU(d2) + " exited=" + exited.get());
    long crossNs = -1, exitNs = -1, duCross = -1, writes = 0;
    long t2 = System.nanoTime();
    try (FileOutputStream o1 = new FileOutputStream(new File(d1, "f1"), true)) {
      while (!exited.get() && FileUtil.getDU(d1) < stopMult * cap) {
        o1.write(b); o1.flush(); reporter.setProgressFlag(); writes++;
        if (crossNs < 0 && L >= 0 && FileUtil.getDU(d1) > L) { crossNs = System.nanoTime(); duCross = FileUtil.getDU(d1); }
        Thread.sleep(10);
      }
    }
    if (exited.get()) exitNs = System.nanoTime();
    System.out.println("S4 phase2 L=" + L + " kill=" + kill + " du1_at_stop=" + FileUtil.getDU(d1)
        + " exited=" + exited.get() + " lag_ms=" + (crossNs > 0 && exitNs > 0 ? (exitNs - crossNs) / 1000000 : -1)
        + " du_cross=" + duCross + " writes=" + writes + " phase2_ms=" + (System.nanoTime() - t2) / 1000000);
    task.done(fakeUmbilical, reporter); reporter.resetDoneFlag(); t.join(1000L);
    FileUtil.fullyDelete(d1); FileUtil.fullyDelete(d2);
  }
}
