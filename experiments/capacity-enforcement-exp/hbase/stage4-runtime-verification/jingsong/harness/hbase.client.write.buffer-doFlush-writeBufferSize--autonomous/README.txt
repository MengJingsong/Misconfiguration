Harness for hbase.client.write.buffer-doFlush-writeBufferSize--autonomous (stage 4, run 1, pc75, 2026-12-07/08)
HeapSizeCheck.java          instrument check before the freeze: Mutation.heapSize() of the two workload puts (A3, A10)
predict.py                  frozen predictions from source arithmetic (A3, A10); output run1/predictions.txt
TestWriteBufferCapProbe.java  unit test as run (filed text + A2 JVM line); .filed.java = text in the case file; .diff
unit-run.sh                 unit tier, three class runs (A1, A2)
WriteBufferProbe.java       cluster probe as run (filed + A6); .filed.java; .diff
cluster-run.sh              cluster tier C0-C4 with census loop, count, teardown (A5, A7-A9)
analyze.py                  reads unit and cluster raw files, applies A4 and A11 checks
