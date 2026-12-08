package bigchal;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.security.UserGroupInformation.AuthenticationMethod;
public final class BigChallengeAuth {
  public static final SaslAuthMethod METHOD =
    new SaslAuthMethod("BIGCHAL", (byte) 99, "BIGCHAL", AuthenticationMethod.TOKEN);
  public static final String TOKEN_KIND = "BIGCHAL_TOKEN";
  public static final String MODE_KEY = "bigchal.mode";          // challenge | error
  public static final String BYTES_KEY = "bigchal.request.bytes"; // N
  private BigChallengeAuth() { }
}
