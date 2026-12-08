#!/bin/bash
# runs every "qN<TAB>JQL" line of the given TSV through b13q.sh
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/B13
while IFS=$'\t' read -r n j; do [ -n "$n" ] && $D/scripts/b13q.sh "$n" "$j"; done < "$1"
