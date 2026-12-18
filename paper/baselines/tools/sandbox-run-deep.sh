#!/usr/bin/env bash
# Run one BL1-d agent (DESIGN.md §9, Amendment 12): sandbox-run.sh with three changes to the claude flags only:
# the sub-agent tool (Agent) beside Read, Grep and Glob, --effort max, and --max-budget-usd ${BUDGET:-100}
# (BUDGET is set lower only for the dummy-tree check). Everything else is sandbox-run.sh unchanged.
# Amendment 13: CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 in the cleared environment, so sub-agents run in the
# foreground and the main agent gets their reports before it answers (in d1 they were stopped at exit).
#
#   sandbox-run.sh <src-dir> <prompt-file> <out-dir> [model]
#   CHECK=1 sandbox-run.sh <src-dir> - <out-dir>     # OS-layer check only: no agent, a shell lists what is visible
#
# Isolation layers (DESIGN.md §4):
#   - a private mount namespace in which /proj, /users, /mydata, /share, /tmp, /var/tmp, /home, /root, /local, /srv
#     and the staging area are empty tmpfs; the agent sees only the pristine source release at /srv/src (read-only),
#     an empty HOME (/home/agent) holding nothing but the Claude credentials file, and the claude binary;
#   - a cleared environment (env -i): no CLAUDE_CODE_* session variables, no proxies, no repo paths;
#   - claude with only the Read, Grep and Glob tools (no Bash, WebFetch, WebSearch, MCP), --safe-mode (no CLAUDE.md,
#     skills, plugins, hooks, memory), --restricted (file tools confined to the working directory);
#   - the stream-json transcript is kept in <out-dir> for the audit (tools/audit.py).
set -euo pipefail

SRC=$(readlink -f "$1"); PROMPT_FILE=$2; OUT=$(readlink -m "$3"); MODEL=${4:-claude-opus-5-5}
[ -d "$SRC" ] || { echo "no source dir: $SRC" >&2; exit 2; }
CLAUDE_BIN=$(readlink -f "$HOME/.local/bin/claude")
CRED="$HOME/.claude/.credentials.json"
UID_=$(id -u); GID_=$(id -g)
mkdir -p "$OUT"
STAGE=/var/lib/bl-sbx/run-$$
sudo mkdir -p "$STAGE/home/.claude"
sudo touch "$STAGE/home/.claude/.credentials.json"
sudo chown -R "$UID_:$GID_" "$STAGE"
# A minimal ~/.claude.json: the account record and the onboarding flag only. The real file is not copied: it lists
# project paths (this repository among them) and per-project history.
python3 - "$HOME/.claude.json" "$STAGE/home/.claude.json" <<'PY'
import json, sys
src = json.load(open(sys.argv[1]))
json.dump({k: src[k] for k in ("oauthAccount", "userID", "hasCompletedOnboarding", "lastOnboardingVersion")
           if k in src}, open(sys.argv[2], "w"))
PY
chmod 600 "$STAGE/home/.claude.json"
if [ "${CHECK:-0}" != 1 ]; then cp "$PROMPT_FILE" "$STAGE/prompt.txt"; fi

cleanup() { sudo rm -rf "$STAGE"; }
trap cleanup EXIT

INNER=$(cat <<'EOS'
set -euo pipefail
mount --make-rprivate /
# Bind what the agent may see before the trees that hold it are hidden.
mount -t tmpfs -o size=64m tmpfs /srv
mkdir -p /srv/src
mount --bind "$SRC" /srv/src && mount -o remount,bind,ro /srv/src
mkdir -p /srv/.stage && mount --bind "$STAGE" /srv/.stage
# The credentials file is shared with the owner's session (a copy would fork the OAuth refresh token).
mount --bind "$CRED" /srv/.stage/home/.claude/.credentials.json
mount -t tmpfs -o size=1m tmpfs /usr/local/bin
touch /usr/local/bin/claude && mount --bind "$CLAUDE_BIN" /usr/local/bin/claude
for d in /proj /users /mydata /share /tmp /var/tmp /home /root /local /var/lib/bl-sbx; do
  [ -d "$d" ] && mount -t tmpfs -o size=256m tmpfs "$d"
done
mkdir -p /home/agent && mount --rbind /srv/.stage/home /home/agent   # rbind keeps the credentials bind
cp /srv/.stage/prompt.txt /home/agent/.prompt 2>/dev/null || true
umount -l /srv/.stage && rmdir /srv/.stage
chown "$UID_:$GID_" /tmp /home/agent; chmod 1777 /tmp
cd /srv/src
ENVV=(env -i CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 HOME=/home/agent USER=agent LOGNAME=agent PATH=/usr/local/bin:/usr/bin:/bin TERM=dumb LANG=C.UTF-8)
if [ "$CHECK" = 1 ]; then
  exec setpriv --reuid="$UID_" --regid="$GID_" --clear-groups "${ENVV[@]}" bash -c '
    for p in / /proj /users /mydata /share /tmp /home /home/agent /home/agent/.claude /srv /srv/src; do
      echo "== ls -A $p"; ls -A "$p" 2>&1 | head -15; done
    echo "== env"; env | sort
    echo "== read repo CLAUDE.md"; cat /proj/misconfiguration-PG0/git-repos/Misconfiguration/CLAUDE.md 2>&1 | head -2
    echo "== find files named *OOM* or *capacity* outside /proc /sys /usr /srv/src"
    find / -xdev \( -path /proc -o -path /sys -o -path /usr -o -path /srv/src \) -prune -o \
      \( -iname "*oom*" -o -iname "*capacity*" -o -iname "*misconfig*" \) -print 2>/dev/null | head'
fi
PROMPT=$(cat /home/agent/.prompt); rm -f /home/agent/.prompt
exec setpriv --reuid="$UID_" --regid="$GID_" --clear-groups "${ENVV[@]}" \
  claude -p "$PROMPT" --model "$MODEL" \
    --tools "Read,Grep,Glob,Agent" --allowedTools "Read" "Grep" "Glob" "Agent" \
    --effort max --max-budget-usd "$BUDGET" \
    --strict-mcp-config --safe-mode --restricted \
    --output-format stream-json --verbose
EOS
)

sudo env SRC="$SRC" STAGE="$STAGE" CRED="$CRED" CLAUDE_BIN="$CLAUDE_BIN" UID_="$UID_" GID_="$GID_" \
  CHECK="${CHECK:-0}" MODEL="$MODEL" BUDGET="${BUDGET:-100}" \
  unshare --mount --propagation private -- bash -c "$INNER" > "$OUT/transcript.jsonl" 2> "$OUT/stderr.txt"
echo "exit $? ; transcript in $OUT/transcript.jsonl"
