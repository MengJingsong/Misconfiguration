package s4;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.io.Text;

/**
 * Amendment A5: Text ordering unchanged; pauses the reduce thread at listed call numbers so the
 * sampler can read the aggregator at its largest size.
 */
public class S4PauseComparator extends Text.Comparator {
  private long calls = 0;
  private long[] at = new long[0];
  private long ms = 8000;

  @Override
  public void setConf(Configuration conf) {
    super.setConf(conf);
    if (conf == null) {
      return;
    }
    String s = conf.get("s4.pause.at", "").trim();
    if (!s.isEmpty()) {
      String[] p = s.split(",");
      at = new long[p.length];
      for (int i = 0; i < p.length; i++) {
        at[i] = Long.parseLong(p[i].trim());
      }
    }
    ms = conf.getLong("s4.pause.ms", 8000);
    System.out.println("S4PAUSE-CONF at=" + s + " ms=" + ms + " t=" + System.currentTimeMillis());
    System.out.flush();
  }

  @Override
  public int compare(byte[] b1, int s1, int l1, byte[] b2, int s2, int l2) {
    calls++;
    for (long a : at) {
      if (a == calls) {
        System.out.println("S4PAUSE-START k=" + calls + " t=" + System.currentTimeMillis());
        System.out.flush();
        try {
          Thread.sleep(ms);
        } catch (InterruptedException e) {
          Thread.currentThread().interrupt();
        }
        System.out.println("S4PAUSE-END k=" + calls + " t=" + System.currentTimeMillis());
        System.out.flush();
      }
    }
    return super.compare(b1, s1, l1, b2, s2, l2);
  }
}
