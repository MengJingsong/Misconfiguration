package bigchal;
import java.net.InetAddress;
import java.util.Map;
import javax.security.sasl.SaslClient;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.hbase.security.provider.SaslClientAuthenticationProvider;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.UserInformation;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.security.token.TokenIdentifier;
public class BigChallengeClientProvider implements SaslClientAuthenticationProvider {
  public SaslAuthMethod getSaslAuthMethod() { return BigChallengeAuth.METHOD; }
  public String getTokenKind() { return BigChallengeAuth.TOKEN_KIND; }
  @Override
  public SaslClient createClient(Configuration conf, InetAddress serverAddr, String serverPrincipal,
    Token<? extends TokenIdentifier> token, boolean fallbackAllowed, Map<String, String> saslProps) {
    return new BigChallengeSaslClient(conf.get(BigChallengeAuth.MODE_KEY, "challenge"),
      conf.getInt(BigChallengeAuth.BYTES_KEY, 0));
  }
  public UserInformation getUserInfo(User user) {
    return UserInformation.newBuilder().setEffectiveUser(user.getUGI().getUserName()).build();
  }
}
