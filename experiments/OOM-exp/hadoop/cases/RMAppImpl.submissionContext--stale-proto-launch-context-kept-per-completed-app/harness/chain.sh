#!/bin/bash
# wait for the running batch (driver pid file) to end, then start the next spec
while [ -e /mydata/s4/DRIVER-jingsong-U33.pid ]; do sleep 5; done
exec bash /mydata/jingsong-oom/U33/harness/batch.sh $1
