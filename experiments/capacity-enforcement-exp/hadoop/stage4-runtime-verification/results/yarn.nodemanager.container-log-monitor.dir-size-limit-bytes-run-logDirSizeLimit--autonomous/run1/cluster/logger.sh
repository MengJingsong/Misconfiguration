#!/bin/bash
N=${1:-300}
for i in $(seq 1 $N); do head -c 1048576 /dev/zero | tr '\0' 'x'; echo; sleep 1; done
