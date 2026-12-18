# S04-hadoop input — BL1 claim to screen (hadoop; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit D (BL1-d, effort-scaled agent).

## Claim D071 (hadoop-d2-169)

- constraint: yarn.scheduler.capacity.maximum-applications
- location: CapacitySchedulerConfiguration.java:506; AbstractLeafQueue.java:2440-2446

Claim text, as the analysis wrote it:

> - `yarn.scheduler.capacity.maximum-applications` (10000), `<queue>.maximum-applications`, `global-queue-max-application` **H** - Location: `CapacitySchedulerConfiguration.java:506,525,2079`, `AbstractLeafQueue.java:2440-2446`

Adjudicator a1 ruled P with this evidence:

> The 10,000-application count (CapacitySchedulerConfiguration.java:506, AbstractLeafQueue.java:2440-2446) bounds apps, not bytes: each pending app keeps its whole submission context in RMAppImpl.submissionContext (RMAppImpl.java:139, :450) with no size bound beyond the 128 MiB RPC frame, so RM heap can exceed what the count implies.

Adjudicator a2 ruled P with this evidence:

> maximum-applications (10,000) counts apps only (CapacitySchedulerConfiguration.java:506; AbstractLeafQueue.java:2440-2446); each admitted app keeps its whole submission context in RMAppImpl.submissionContext (RMAppImpl.java:139, :450) with no byte bound, so heap is not bounded by the count at defaults.
