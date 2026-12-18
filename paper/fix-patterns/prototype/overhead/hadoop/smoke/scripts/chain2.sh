cd /mydata/jingsong-oom/a18-proto/overhead
export RUNS_DIR=$PWD/smoke SMOKE=1
B2G="B_NN=1163565260 B_NM=1178556620"
r() { env RUN=$1 "${@:2}" timeout 3000 bash harness/oh-run.sh < /dev/null > smoke/$1.console 2>&1; }
r sm-nnbench-2g-B1 WL=nnbench HEAP=2g ARM=B1 NB_FILES=100000 NB_DIRS=100000
r sm-nnbench-2g-ON WL=nnbench HEAP=2g ARM=ON $B2G NB_FILES=100000 NB_DIRS=100000
r sm-cfail-2g-B1 WL=cfail HEAP=2g ARM=B1
r sm-cfail-2g-ON WL=cfail HEAP=2g ARM=ON $B2G
r sm-terasort-2g-B1 WL=terasort HEAP=2g ARM=B1 TS_ROWS=20000000
r sm-terasort-2g-ON WL=terasort HEAP=2g ARM=ON $B2G TS_ROWS=20000000
for i in 1 2 3; do
  r sm-aa-hdd-$i WL=nnbench HEAP=2g ARM=B1 NB_FILES=100000 NB_DIRS=100000
  r sm-aa-tmpfs-$i WL=nnbench HEAP=2g ARM=B1 NN_TMPFS=1 NB_FILES=100000 NB_DIRS=100000
done
echo done > smoke/chain2.done
