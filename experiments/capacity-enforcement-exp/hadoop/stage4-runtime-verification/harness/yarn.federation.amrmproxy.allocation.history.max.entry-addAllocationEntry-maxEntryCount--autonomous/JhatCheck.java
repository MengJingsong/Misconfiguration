// Stage-4 instrument check (order 60, 2026-12-05): a JVM that holds a LinkedList with 123 SimpleEntry objects in a
// field named relaxableG of a class with an int maxEntryCount = 77, so jhat's OQL can be checked against a known answer
// (expected "77,123") before it is used on the NodeManager heap dump. Run: java -cp <dir> jhatcheck.JhatCheck <seconds>
package jhatcheck;

import java.util.AbstractMap;
import java.util.LinkedList;
import java.util.Map;
import java.util.Queue;

public class JhatCheck {
  private int maxEntryCount = 77;
  private Queue<Map.Entry<Long, Long>> relaxableG = new LinkedList<>();

  public static void main(String[] args) throws Exception {
    JhatCheck c = new JhatCheck();
    for (int i = 0; i < 123; i++) {
      c.relaxableG.add(new AbstractMap.SimpleEntry<>(System.nanoTime(), 1000L + i));
    }
    System.out.println("JhatCheck ready size=" + c.relaxableG.size());
    Thread.sleep(Long.parseLong(args[0]) * 1000L);
    System.out.println("JhatCheck done " + c.maxEntryCount + "," + c.relaxableG.size());
  }
}
