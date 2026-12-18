cd /mydata/jingsong-oom/a18-proto/overhead
until [ -e smoke/chain3.done ]; do sleep 10; done
export RUNS_DIR=$PWD/smoke SMOKE=1
r() { env RUN=$1 "${@:2}" timeout 3000 bash harness/oh-run.sh < /dev/null > smoke/$1.console 2>&1; }
for i in 2 3 4; do r sm-aa-full-$i WL=nnbench HEAP=2g ARM=B1 NB_FILES=300000 NB_DIRS=600000; done
echo done > smoke/chain4.done
