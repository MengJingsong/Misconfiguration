#!/usr/bin/env bash
# prints sha256 of every attempt-2 harness file (for the "Analysis scripts at freeze" table and FREEZE.txt)
cd "$(dirname "$0")" && sha256sum analyze.py known-answer.py jmxread.py o45/Flood.java o45/GateObserver.java TestFifoCallQueueLengthMemoryA2.java unit-run.sh cluster-run.sh prefreeze-chain.sh run-chain.sh fetch.sh sha-table.sh
