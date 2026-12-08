/*
 * Stage-4 JFR reader (capacity-enforcement-exp, HBase, order 18), cluster tier B3d (as amended A5/A6).
 * Not upstream code. Compiled and run with JDK 8 (1.8.0_514, JFR backport: jdk.jfr.consumer in the JDK).
 * Usage: java JfrExtract <file.jfr> <t0 epoch ms> <t1 epoch ms> <label>
 * Prints, for allocation events (jdk.ObjectAllocationOutsideTLAB, jdk.ObjectAllocationInNewTLAB) with start time in
 * [t0, t1]:
 *   ALLOC <label> <type> size=<allocationSize> tlab=<tlabSize|-> class=<objectClass> thread=<name> t=<epoch ms>
 *         top=<frame0> stack=<frames containing RotateFile/FSReplicationPeerStorage/ReplicationPeers...>
 *     for every event whose stack contains org.apache.hadoop.hbase.util.RotateFile;
 *   BIG <label> ... for every other event of >= 1 MiB (unattributed large allocations);
 *   SUMMARY <label> rotateEvents=<n> rotateMax=<bytes> rotateLine80=<n> line80Max=<bytes> big=<n> bigMax=<bytes>
 */
import java.io.File;
import java.util.List;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

public class JfrExtract {
  public static void main(String[] a) throws Exception {
    File f = new File(a[0]);
    long t0 = Long.parseLong(a[1]);
    long t1 = Long.parseLong(a[2]);
    String label = a[3];
    long rotN = 0, rotMax = 0, l80N = 0, l80Max = 0, bigN = 0, bigMax = 0, all = 0;
    try (RecordingFile rf = new RecordingFile(f.toPath())) {
      while (rf.hasMoreEvents()) {
        RecordedEvent e = rf.readEvent();
        String type = e.getEventType().getName();
        if (!type.equals("jdk.ObjectAllocationOutsideTLAB")
          && !type.equals("jdk.ObjectAllocationInNewTLAB")) {
          continue;
        }
        long t = e.getStartTime().toEpochMilli();
        if (t < t0 || t > t1) {
          continue;
        }
        all++;
        long size = e.getLong("allocationSize");
        String tlab = type.endsWith("InNewTLAB") ? String.valueOf(e.getLong("tlabSize")) : "-";
        String cls = e.getClass("objectClass") == null ? "?" : e.getClass("objectClass").getName();
        String thread = e.getThread() == null ? "?" : e.getThread().getJavaName();
        RecordedStackTrace st = e.getStackTrace();
        boolean rot = false;
        boolean line80 = false;
        StringBuilder sb = new StringBuilder();
        String top = "?";
        if (st != null) {
          List<RecordedFrame> fr = st.getFrames();
          for (int i = 0; i < fr.size(); i++) {
            RecordedFrame x = fr.get(i);
            String tn = x.getMethod().getType().getName();
            String m = tn + "." + x.getMethod().getName() + x.getMethod().getDescriptor() + ":"
              + x.getLineNumber();
            if (i == 0) {
              top = m;
            }
            if (tn.equals("org.apache.hadoop.hbase.util.RotateFile")) {
              rot = true;
              if (i == 0 && x.getMethod().getName().equals("read") && x.getLineNumber() == 80) {
                line80 = true;
              }
            }
            if (tn.contains("RotateFile") || tn.contains("ReplicationPeerStorage")
              || tn.contains("ReplicationPeerManager") || tn.contains("ReplicationPeers")
              || tn.contains("PeerProcedure") || tn.contains("ReplicationSourceManager")) {
              sb.append(tn.substring(tn.lastIndexOf('.') + 1)).append('.')
                .append(x.getMethod().getName()).append(':').append(x.getLineNumber()).append(' ');
            }
          }
        }
        if (rot) {
          rotN++;
          rotMax = Math.max(rotMax, size);
          if (line80) {
            l80N++;
            l80Max = Math.max(l80Max, size);
          }
          System.out.println("ALLOC " + label + " " + type + " size=" + size + " tlab=" + tlab
            + " class=" + cls + " thread=" + thread + " t=" + t + " line80=" + line80 + " top=" + top
            + " stack=" + sb);
        } else if (size >= 1048576) {
          bigN++;
          bigMax = Math.max(bigMax, size);
          System.out.println("BIG " + label + " " + type + " size=" + size + " tlab=" + tlab + " class="
            + cls + " thread=" + thread + " t=" + t + " top=" + top + " stack=" + sb);
        }
      }
    }
    System.out.println("SUMMARY " + label + " window=[" + t0 + "," + t1 + "] allocEvents=" + all
      + " rotateEvents=" + rotN + " rotateMax=" + rotMax + " rotateLine80=" + l80N + " line80Max="
      + l80Max + " big=" + bigN + " bigMax=" + bigMax);
  }
}
