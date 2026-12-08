package bigchal;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;
public class BigChallengeSaslServer implements SaslServer {
  private volatile String user; private boolean complete;
  public String getMechanismName() { return "BIGCHAL"; }
  public byte[] evaluateResponse(byte[] response) throws SaslException {
    String[] p = new String(response, StandardCharsets.UTF_8).split("\u0000", -1);
    if (p.length != 3) throw new SaslException("bad BIGCHAL initial response");
    user = p[0];
    int n = Integer.parseInt(p[2]);
    if ("error".equals(p[1]) && n > 0) {
      char[] c = new char[n]; Arrays.fill(c, 'x');
      throw new SaslException(new String(c));        // -> ERROR frame, msgLen = n
    }
    complete = true;
    return n > 0 ? new byte[n] : null;                // -> SUCCESS frame, len = n
  }
  public boolean isComplete() { return complete; }
  public String getAuthorizationID() { return user; }
  public byte[] unwrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public byte[] wrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public Object getNegotiatedProperty(String p) { return Sasl.QOP.equals(p) ? "auth" : null; }
  public void dispose() { }
}
