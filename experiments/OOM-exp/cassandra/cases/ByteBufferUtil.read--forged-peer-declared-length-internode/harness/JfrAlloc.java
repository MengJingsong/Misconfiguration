import java.nio.file.Paths;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

/**
 * U18 (stage 2, 2026-12-07): list allocation events >= min bytes (default 1 MiB) from a JFR file (JDK 11 has no `jfr` tool).
 *   java JfrAlloc.java <file.jfr> [minBytes]
 * Events: jdk.ObjectAllocationOutsideTLAB and jdk.ObjectAllocationInNewTLAB. Prints time, event, allocationSize,
 * objectClass, thread and the top 8 frames; then a count line. Identical events (same start nanos, size, thread) are printed
 * once: a recording dumped with JFR.dump and then written again at JVM exit repeats its chunks (R0, 2026-12-07).
 */
public class JfrAlloc
{
    public static void main(String[] a) throws Exception
    {
        long min = a.length > 1 ? Long.parseLong(a[1]) : (1L << 20);
        int n = 0, all = 0, dup = 0;
        Set<String> seen = new HashSet<>();
        for (RecordedEvent e : RecordingFile.readAllEvents(Paths.get(a[0])))
        {
            String t = e.getEventType().getName();
            if (!t.equals("jdk.ObjectAllocationOutsideTLAB") && !t.equals("jdk.ObjectAllocationInNewTLAB"))
                continue;
            all++;
            long sz = e.hasField("allocationSize") ? e.getLong("allocationSize") : e.getLong("tlabSize");
            if (sz < min)
                continue;
            String th = e.getThread() == null ? "?" : e.getThread().getJavaName();
            if (!seen.add(e.getStartTime().getEpochSecond() + ":" + e.getStartTime().getNano() + ":" + sz + ":" + th))
            {
                dup++;
                continue;
            }
            n++;
            System.out.println(e.getStartTime().toEpochMilli() + " " + t + " allocationSize=" + sz + " class="
                               + e.getClass("objectClass").getName() + " thread=" + th);
            RecordedStackTrace st = e.getStackTrace();
            if (st != null)
            {
                List<RecordedFrame> fr = st.getFrames();
                for (int i = 0; i < Math.min(8, fr.size()); i++)
                {
                    RecordedFrame f = fr.get(i);
                    System.out.println("    at " + f.getMethod().getType().getName() + "." + f.getMethod().getName()
                                       + " line " + f.getLineNumber());
                }
            }
        }
        System.out.println("JFRALLOC events>=" + min + ": " + n + " distinct (" + dup + " duplicate records skipped; allocation events in file: " + all + ")");
    }
}
