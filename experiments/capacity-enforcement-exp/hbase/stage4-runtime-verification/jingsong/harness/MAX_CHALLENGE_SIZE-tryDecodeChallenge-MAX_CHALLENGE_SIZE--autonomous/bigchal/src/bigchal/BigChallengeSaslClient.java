package bigchal;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;
import org.apache.hadoop.security.UserGroupInformation;
public class BigChallengeSaslClient implements SaslClient {
  public static final AtomicLong MAX_SEEN = new AtomicLong(-1); // largest challenge delivered
  private final String mode; private final int n;
  private boolean sent, complete;
  BigChallengeSaslClient(String mode, int n) { this.mode = mode; this.n = n; }
  public String getMechanismName() { return "BIGCHAL"; }
  public boolean hasInitialResponse() { return true; }
  public byte[] evaluateChallenge(byte[] challenge) throws SaslException {
    if (!sent) {
      sent = true;
      String user;
      try { user = UserGroupInformation.getCurrentUser().getUserName(); }
      catch (IOException e) { throw new SaslException("no current user", e); }
      if (n == 0) complete = true;
      return (user + "\u0000" + mode + "\u0000" + n).getBytes(StandardCharsets.UTF_8);
    }
    MAX_SEEN.accumulateAndGet(challenge.length, Math::max);
    complete = true;
    return null;
  }
  public boolean isComplete() { return complete; }
  public byte[] unwrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public byte[] wrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public Object getNegotiatedProperty(String p) { return Sasl.QOP.equals(p) ? "auth" : null; }
  public void dispose() { }
}
