for r in "$@"; do R=/mydata/jingsong-oom-hbase/B1/runs/$r
echo "=== $r"
grep -h "^RUN \|^READY\|HISTO_PRE\|HISTO_POST\|^STEP \|RS_GONE\|RS alive\|RS dead\|^END" $R/run.log | cut -c1-160
grep -h "APPEND_SEND\|APPEND_OK\|APPEND_FAIL" $R/client.log | cut -c1-260
grep -h "PERM user\|PERM Us" $R/grants.log | cut -c1-200
grep -h "PROBE" $R/probe.log | sed 's/ msg=.*//' 
grep -h "OutOfMemoryError\|Executing" $R/logs/rs-vm-*.log | grep -v "^-X\|Dproc"
[ -f $R/dump-info.txt ] && cat $R/dump-info.txt
[ -f $R/dump-scan.txt ] && { grep -h "^byte\[10,485,70[01]\]\|approx shallow" $R/dump-scan.txt; grep -h -A3 "is constructing" $R/dump-scan.txt; grep -h "merged-reach=[1-9]" $R/dump-scan.txt; }
SEND=$(grep -ho "^[0-9]* APPEND_SEND" $R/client.log | cut -d' ' -f1)
GONE=$(grep -ho "RS_GONE t=[0-9]*" $R/run.log | cut -d= -f2)
echo "send=$SEND gone=$GONE"
awk -v s="$SEND" -v g="$GONE" '{t=$1; ok=($3=="ok"); if (t<s) {b++; bo+=ok} else if (g=="" || t<g) {d++; do_+=ok} else {a++; ao+=ok}} END {printf "victim before: %d/%d ok; during: %d/%d ok; after kill: %d/%d ok\n", bo,b, do_,d, ao,a}' <(grep -E " (put|get) (ok|fail)" $R/victim.log)
# jstat: max old used (OU col) KB
awk 'NR>1 && $1!="Timestamp" {ou=$9+0; if (ou>m) m=ou} END {printf "jstat max OU = %.1f MB\n", m/1024}' $R/jstat.txt
done
