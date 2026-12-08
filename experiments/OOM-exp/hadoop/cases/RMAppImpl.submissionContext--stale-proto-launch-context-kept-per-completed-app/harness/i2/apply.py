# U12 I2: release at completion. clearUnusedFields also rebuilds the proto (dropping the stale parsed message that still
# holds the AM spec) and drops the decoded AM environment (RMAppImpl.java:1897-1900).
import sys
p = sys.argv[1]; s = open(p).read()
anchor = """    this.submissionContext.setAMContainerSpec(null);
    this.submissionContext.setLogAggregationContext(null);
"""
assert s.count(anchor) == 1
add = """    // U12 I2 (diagnostic build): rebuild the proto so that the stale parsed message (with the whole AM spec)
    // is released, and drop the decoded AM environment.
    if (this.submissionContext instanceof
        org.apache.hadoop.yarn.api.records.impl.pb.ApplicationSubmissionContextPBImpl) {
      ((org.apache.hadoop.yarn.api.records.impl.pb.ApplicationSubmissionContextPBImpl)
          this.submissionContext).getProto();
    }
    this.applicationSchedulingEnvs = new HashMap<>();
"""
open(p, "w").write(s.replace(anchor, anchor + add))
