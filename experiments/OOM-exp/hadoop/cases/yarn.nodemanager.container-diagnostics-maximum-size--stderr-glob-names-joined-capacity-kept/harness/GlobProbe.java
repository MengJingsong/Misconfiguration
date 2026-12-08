// B13 R0a (case file §2.5): the NM's glob, name extraction and join on a directory, in a separate JVM.
// java GlobProbe <dir> <holdSeconds>: prints "HOLD <stage>" and sleeps holdSeconds while holding each result
// (the driver takes jcmd GC.class_histogram at each hold). Stages: base, glob (FileStatus[]), names (+String[]),
// join (+joined String); every result stays referenced until END, as in handleContainerExitWithFailure.
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.util.StringUtils;
public class GlobProbe {
  static void hold(String s, int sec) throws Exception { System.out.println("HOLD " + s + " " + System.currentTimeMillis()); System.out.flush(); Thread.sleep(sec * 1000L); }
  public static void main(String[] a) throws Exception {
    String dir = a[0]; int hs = Integer.parseInt(a[1]);
    FileSystem fs = FileSystem.getLocal(new Configuration()).getRaw();
    hold("base", hs);
    long t0 = System.nanoTime();
    FileStatus[] st = fs.globStatus(new Path(dir, "{*stderr*,*STDERR*}"));
    long t1 = System.nanoTime();
    System.out.println("E " + st.length + " globMs " + (t1 - t0) / 1000000 + " perEntryUs " + ((t1 - t0) / 1000.0 / Math.max(1, st.length)) + " class " + st[0].getClass().getName() + " pathLen " + st[0].getPath().toString().length());
    hold("glob", hs);
    String[] names = new String[st.length];
    for (int i = 0; i < st.length; i++) names[i] = st[i].getPath().getName();
    hold("names", hs);
    String joined = StringUtils.join(", ", names);
    System.out.println("joinedLen " + joined.length() + " distinctNames " + new java.util.HashSet<String>(java.util.Arrays.asList(names)).size());
    hold("join", hs);
    System.out.println("END " + st.length + " " + names.length + " " + joined.length());
  }
}
