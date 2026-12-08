# U11 I1: apply the kill-diagnostics cut to ClientRMService.java of a source copy (argv[1] = that file)
import sys
p = sys.argv[1]; s = open(p).read()
old = """        .trimToNull(request.getDiagnostics());
    if (diagnostics != null) {"""
new = """        .trimToNull(request.getDiagnostics());
    // U11 I1 (diagnostic build): keep only the last
    // yarn.app.attempt.diagnostics.limit.kc x 1024 characters of the client's
    // kill diagnostics (the cut BoundedAppender applies to attempt diagnostics)
    if (diagnostics != null) {
      int u11Cap = getConfig().getInt(
          YarnConfiguration.APP_ATTEMPT_DIAGNOSTICS_LIMIT_KC,
          YarnConfiguration.DEFAULT_APP_ATTEMPT_DIAGNOSTICS_LIMIT_KC) * 1024;
      if (diagnostics.length() > u11Cap) {
        diagnostics = diagnostics.substring(diagnostics.length() - u11Cap);
      }
    }
    if (diagnostics != null) {"""
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new))
