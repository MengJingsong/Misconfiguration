head -c 70000 /dev/zero | tr '\0' x >&2
exit 1
