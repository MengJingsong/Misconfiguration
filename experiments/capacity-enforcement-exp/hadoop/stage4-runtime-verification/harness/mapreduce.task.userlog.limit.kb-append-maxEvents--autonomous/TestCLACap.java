package org.apache.hadoop.yarn;

import java.io.*;
import java.lang.reflect.Field;
import java.nio.file.*;
import java.util.*;
import org.apache.log4j.*;
import org.junit.jupiter.api.Test;

public class TestCLACap {
  static void run(long totalBytes, int n, int m) throws Exception {
    String dir = "target/clacap/" + totalBytes + "-" + m;
    new File(dir, "syslog").delete();
    ContainerLogAppender a = new ContainerLogAppender();
    a.setName("cap"); a.setLayout(new PatternLayout("%m%n"));
    a.setContainerLogDir(dir); a.setContainerLogFile("syslog");
    a.setTotalLogFileSize(totalBytes); a.activateOptions();
    Logger l = Logger.getLogger("clacap." + totalBytes + "." + m);
    l.setAdditivity(false); l.setLevel(Level.INFO); l.addAppender(a);
    StringBuilder pad = new StringBuilder(); for (int i = 8; i < m; i++) pad.append('x');
    for (int i = 0; i < n; i++) l.info(String.format("%08d", i) + pad);
    File f = new File(dir, "syslog");
    long before = f.length();
    Field fb = ContainerLogAppender.class.getDeclaredField("eventBuffer"); fb.setAccessible(true);
    Field fm = ContainerLogAppender.class.getDeclaredField("maxEvents"); fm.setAccessible(true);
    Deque<?> buf = (Deque<?>) fb.get(a);
    int bufSize = buf == null ? -1 : buf.size();
    a.close();
    List<String> lines = Files.readAllLines(f.toPath());
    System.out.println("CLACAP totalBytes=" + totalBytes + " m=" + m + " maxEvents=" + fm.get(a)
        + " bufSize=" + bufSize + " beforeClose=" + before + " afterClose=" + f.length()
        + " lines=" + lines.size() + " first=" + (lines.isEmpty() ? "-" : lines.get(0).substring(0, 8)));
  }
  @Test void cap() throws Exception {
    for (long t : new long[]{0, 99, 100, 10240, 102400, 1048576}) run(t, 20000, 99);
    run(10240, 20000, 999);
  }
}
