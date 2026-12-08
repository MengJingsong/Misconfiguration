// Known-answer input for HprofScan.py and the histogram parse (order 21, instrument check before the freeze).
// Keeps one byte[50331648] and one byte[9000000] live, drops a second byte[50331648], then waits for jcmd.
public class KnownAnswer {
  static byte[] keep1, keep2;
  public static void main(String[] a) throws Exception {
    keep1 = new byte[50331648];
    keep2 = new byte[9000000];
    byte[] garbage = new byte[50331648];
    garbage[0] = 1; garbage = null;
    System.out.println("READY");
    Thread.sleep(Long.parseLong(a[0]));
  }
}
