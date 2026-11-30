import jdk.jfr.consumer.*;
import java.nio.file.Paths;

public class JfrDob
{
    public static void main(String[] a) throws Exception
    {
        long max = 0; int n = 0;
        for (RecordedEvent e : RecordingFile.readAllEvents(Paths.get(a[0])))
        {
            String t = e.getEventType().getName();
            if (!t.equals("jdk.ObjectAllocationOutsideTLAB") && !t.equals("jdk.ObjectAllocationInNewTLAB")) continue;
            RecordedStackTrace st = e.getStackTrace();
            if (st == null) continue;
            boolean dob = st.getFrames().stream().anyMatch(f -> f.getMethod().getType().getName()
                              .equals("org.apache.cassandra.io.util.DataOutputBuffer") && f.getMethod().getName().equals("expandToFit"));
            if (!dob) continue;
            long sz = e.getLong("allocationSize");
            System.out.println(e.getStartTime() + " " + (e.getThread() == null ? "-" : e.getThread().getJavaName()) + " " + sz);
            max = Math.max(max, sz); n++;
        }
        System.out.println("DOB_GROWTH_ALLOCS=" + n + " MAX_ALLOCATION_SIZE=" + max);
    }
}
