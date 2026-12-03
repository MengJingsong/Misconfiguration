#!/bin/bash
# Join the test JVM's printf fragments (one SubstituteLogger line each) into whole PROBE/PROBE-SUM/CONTROL lines.
grep 'SubstituteLogger.java:222 - ' "$1" | sed 's/^.*SubstituteLogger\.java:222 - //' | tr -d '\n' \
 | sed -E 's/(PROBE-SUM |PROBE W|CONTROL )/\n\1/g' | grep -E '^(PROBE|PROBE-SUM|CONTROL) ?' 
echo
