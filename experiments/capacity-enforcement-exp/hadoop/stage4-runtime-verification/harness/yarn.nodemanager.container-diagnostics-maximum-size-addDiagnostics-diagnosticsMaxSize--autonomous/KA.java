// Known-answer target for the jhat OQL instrument: a StringBuilder with count 600 and capacity 1000.
public class KA {
  static StringBuilder sb = new StringBuilder();
  public static void main(String[] a) throws Exception {
    for (int i = 0; i < 1000; i++) sb.append('a');
    sb.delete(0, 400);
    System.out.println("KA ready count=" + sb.length() + " capacity=" + sb.capacity());
    Thread.sleep(600000);
  }
}
