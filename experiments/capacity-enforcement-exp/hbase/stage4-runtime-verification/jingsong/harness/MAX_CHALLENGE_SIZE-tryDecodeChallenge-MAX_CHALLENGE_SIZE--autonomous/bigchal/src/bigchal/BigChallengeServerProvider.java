package bigchal;
import java.util.Map;
import org.apache.hadoop.hbase.security.provider.AttemptingUserProvidingSaslServer;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.hbase.security.provider.SaslServerAuthenticationProvider;
import org.apache.hadoop.security.UserGroupInformation;
import org.apache.hadoop.security.token.SecretManager;
import org.apache.hadoop.security.token.TokenIdentifier;
public class BigChallengeServerProvider implements SaslServerAuthenticationProvider {
  public SaslAuthMethod getSaslAuthMethod() { return BigChallengeAuth.METHOD; }
  public String getTokenKind() { return BigChallengeAuth.TOKEN_KIND; }
  public AttemptingUserProvidingSaslServer createServer(SecretManager<TokenIdentifier> sm,
    Map<String, String> props) {
    BigChallengeSaslServer s = new BigChallengeSaslServer();
    return new AttemptingUserProvidingSaslServer(s, () -> s.getAuthorizationID() == null ? null
      : UserGroupInformation.createRemoteUser(s.getAuthorizationID()));
  }
  public boolean supportsProtocolAuthentication() { return false; }
  public UserGroupInformation getAuthorizedUgi(String authzId, SecretManager<TokenIdentifier> sm) {
    return UserGroupInformation.createRemoteUser(authzId);
  }
}
