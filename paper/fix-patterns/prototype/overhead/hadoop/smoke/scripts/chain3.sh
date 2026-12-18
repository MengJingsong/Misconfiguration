cd /mydata/jingsong-oom/a18-proto/overhead
export RUNS_DIR=$PWD/smoke SMOKE=1
B2G="B_NN=1163565260 B_NM=1178556620"
BDEF="B_NN=17747681894 B_NM=18129163878"
r() { env RUN=$1 "${@:2}" timeout 3000 bash harness/oh-run.sh < /dev/null > smoke/$1.console 2>&1; }
r sm-nnbench-2g-B1-full WL=nnbench HEAP=2g ARM=B1 NB_FILES=300000 NB_DIRS=600000
r sm-nnbench-2g-ON-full WL=nnbench HEAP=2g ARM=ON $B2G NB_FILES=300000 NB_DIRS=600000
r sm-nnbench-default-ON-full WL=nnbench HEAP=default ARM=ON $BDEF NB_FILES=300000 NB_DIRS=600000
r sm-terasort-default-ON-full WL=terasort HEAP=default ARM=ON $BDEF
echo done > smoke/chain3.done
