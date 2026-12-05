#!/bin/bash
# U2: one line per outside-TLAB allocation >= $2 MB from a JFR file: time size class thread | first frames
J=/usr/lib/jvm/java-8-openjdk-amd64/bin/jfr
$J print --events ObjectAllocationOutsideTLAB --stack-depth 8 $1 | awk -v min=${2:-50} '
/^jdk.ObjectAllocationOutsideTLAB/{t="";sz=0;cls="";th="";fr="";n=0}
/startTime =/{t=$3}
/objectClass =/{cls=$3}
/allocationSize =/{sz=$3; u=$4; if(u=="kB")sz/=1024; if(u=="GB")sz*=1024; if(u=="bytes")sz/=1048576}
/eventThread =/{th=$0; sub(/.*eventThread = "/,"",th); sub(/".*/,"",th)}
/line: /{f=$1; if(f !~ /^java\.(util\.Arrays|lang\.(AbstractStringBuilder|String\.<init>))/ && n<3){fr=fr" < "f" "$NF; n++}}
/^}/{if(sz>=min) printf "%s %.1fMB %s [%s]%s\n",t,sz,cls,th,fr}'
