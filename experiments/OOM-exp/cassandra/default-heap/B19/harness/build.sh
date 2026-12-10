#!/usr/bin/env bash
# Compile B19Client / B19Sample (client side only; lz4-java from the build copy's lib). The node's JDK 11 is a JRE
# (no javac); the PATH javac is JDK 8, so compile with -source/-target 8 and run on the JDK 11 java.
R=/mydata/jingsong-oom/a17-B19; H=$(cd "$(dirname "$0")" && pwd)
mkdir -p $R/cls $R/cls2 && javac -nowarn -source 8 -target 8 -cp "$R/dist/lib/lz4-java-1.10.1.jar" -d $R/cls2 "$H/B19Client.java" \
 && javac -nowarn -source 8 -target 8 -cp "$R/dist/lib/lz4-java-1.10.1.jar" -d $R/cls "$H/B19Client.java" "$H/B19Sample.java" && echo built
