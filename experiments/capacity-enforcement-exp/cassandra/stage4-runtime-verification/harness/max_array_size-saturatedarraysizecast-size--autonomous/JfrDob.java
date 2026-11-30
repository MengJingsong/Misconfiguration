// $S4/client/JfrDob.java   usage: java JfrDob.java <file.jfr>   (JDK 11 single-file launch)
import jdk.jfr.consumer.*;
import java.nio.file.Path;
public class JfrDob {
    public static void main(String[] a) throws Exception {
        long max = 0;
        for (RecordedEvent e : RecordingFile.readAllEvents(Path.of(a[0]))) {
            if (!e.getEventType().getName().equals("jdk.ObjectAllocationOutsideTLAB")) continue;
            long size = e.getLong("allocationSize");
            RecordedStackTrace st = e.getStackTrace();
            if (size < (16L << 20) || st == null) continue;
            boolean dob = false; StringBuilder sb = new StringBuilder();
            for (RecordedFrame f : st.getFrames()) {
                String m = f.getMethod().getType().getName() + "." + f.getMethod().getName();
                if (m.startsWith("org.apache.cassandra.io.util.DataOutputBuffer")) dob = true;
                if (sb.length() < 400) sb.append(" <- ").append(m);
            }
            if (!dob) continue;
            max = Math.max(max, size);
            System.out.println("DOB_ALLOC " + e.getStartTime() + " size=" + size + sb);
        }
        System.out.println("DOB_ALLOC_MAX " + max);
    }
}
