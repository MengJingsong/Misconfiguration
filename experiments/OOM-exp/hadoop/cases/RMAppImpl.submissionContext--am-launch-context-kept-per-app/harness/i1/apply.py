# U12 I1: insert the 1 MB ApplicationSubmissionContext size check after the tokensConf check (ClientRMService.java:653)
import sys
p = sys.argv[1]; s = open(p).read()
anchor = """                + tokenConf.capacity() + " bytes.");
      }
    }
"""
assert s.count(anchor) == 1
add = """    // U12 I1 (diagnostic build): the Router's ApplicationSubmissionContext size check (YARN-8972,
    // RouterServerUtil.checkAppSubmissionContext, yarn.router.asc-interceptor-max-size = 1MB) applied in the RM.
    if (submissionContext instanceof
        org.apache.hadoop.yarn.api.records.impl.pb.ApplicationSubmissionContextPBImpl) {
      int u12AscSize = ((org.apache.hadoop.yarn.api.records.impl.pb.ApplicationSubmissionContextPBImpl)
          submissionContext).getProto().getSerializedSize();
      if (u12AscSize >= 1048576) {
        String errMsg = String.format("The size of the ApplicationSubmissionContext of the application %s is "
            + "above the limit %s, size = %s.", applicationId, "1 MB", u12AscSize + " B");
        LOG.error(errMsg);
        throw new YarnException(errMsg);
      }
    }
"""
open(p, "w").write(s.replace(anchor, anchor + add))
