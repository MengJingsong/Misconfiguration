# Collaboration folder: Yang ↔ Jingsong (phase-2 wave 2)

*Set up 2026-12-11 (Jingsong, with the AI coordinator session). Lives on the branch `branch-yang`; it reaches `main`
with each merge.* The task, the Mac setup, git and owner-call rules are in [`../../HANDOFF-Yang.md`](../../HANDOFF-Yang.md);
this folder is how the two sides exchange work while Yang's AI runs the cases one after another.

| File | Written by | What |
|---|---|---|
| [`QUEUE.md`](QUEUE.md) | rows and order: Jingsong; Status … Commit columns: Yang's AI | the cases, in order, and their state |
| [`to-jingsong.md`](to-jingsong.md) | Yang's AI only, append only | reports (DONE), questions (QUESTION, BLOCKING), STOPPED |
| [`to-yang.md`](to-yang.md) | Jingsong only, append only | answers, queue changes, PAUSE / RESUME |

Each side appends only to its own message file and changes only its own columns of `QUEUE.md`, so merges never
conflict there.

## The loop (Yang's AI)

**At the start of a session and before each pick:**
1. `git fetch origin && git merge origin/main && git pull --rebase origin branch-yang`.
2. Read `to-yang.md` entries newer than the last one acted on; apply them (an ANSWER unblocks its case; PAUSE stops the
   loop until a RESUME).
3. If a row is `running` from an interrupted session, resume it (stop any left-over daemon first) instead of picking.

**Stop conditions** (any one: append a `STOPPED` entry to `to-jingsong.md`, commit and push, tell Yang, stop):
- no `todo` row left (and no `reserve` row whose condition holds);
- the date is after **2026-12-31** (no new stage-1 design) — a case already past stage 1 may still finish until
  **2027-01-05**, after which nothing new is run;
- the Hours in `QUEUE.md` (setup + cases) add up to **≥ 40**;
- a row is `blocked` and one further row has already been started since (or none is left): wait for the ANSWER;
- the last `to-yang.md` entry of type PAUSE has no later RESUME.

**Pick and claim:** take the first `todo` row from the top (a `reserve` row only when its condition holds). Set it to
`running` with Started = today, **commit and push that change alone** (message `Yang wave 2: claim <OC>`), then start
stage 1.

**Run the case** per HANDOFF-Yang.md §1–§5: one fresh subagent per stage (1 design, 2 counted runs, 3-a, 3-b);
subagents work only under `~/yang-oom/`, the top-level session copies files into the repo; every owner call and
every scope-rule question goes to Jingsong (HANDOFF-Yang.md §5): a `BLOCKING` entry with the options and a
recommendation, the row `blocked` at that stage, Yang told that a call is waiting. Then go on with the next row (at
most one further row may be started while any row is `blocked`); resume the blocked row as soon as `to-yang.md`
answers it.

**Finish the case:**
1. Fill the row: Status `done` (or `skipped` / `blocked`), Case ID, Finished, Hours, Verdict.
2. Append a `DONE` entry to `to-jingsong.md`.
3. Append the case line to HANDOFF-Yang.md §7.
4. Commit everything of the case (HANDOFF-Yang.md §4 list), push, then put the commit hash in the row's Commit cell
   and in the DONE entry, commit and push again (message `Yang wave 2: <case ID> (<OC>) <verdict>`).
5. Back to "At the start … before each pick".

## Jingsong's side

The shared checkout on the cluster stays on `main`. Jingsong's sessions read the branch with
`git fetch origin branch-yang && git show origin/branch-yang:collab/yang/to-jingsong.md` (and `QUEUE.md`), and write
`to-yang.md` / `QUEUE.md` rows in the separate worktree `~/branch-yang-wt` (branch `branch-yang`; plain commit, then
`git pull --rebase origin branch-yang && git push origin branch-yang`), never through `tools/git-sync.sh`. After a
`DONE`, Jingsong merges `branch-yang` into `main`, updates FLOWCHART, TODO A20 and PAPER-PLAN, and runs the
shipped-default-heap arm on a Linux node.

## Options menu

Yang does not type or remember any prompt. He says **"this is Yang"** (the root `CLAUDE.md` rule catches it); the AI
replies with the one-line menu below and asks for a number. When Yang picks a number, the AI carries out that option's
**Instructions** in full. "List my options" / "what can I do now" → show the menu again.

**Menu to show Yang (one line each):**
```
1. Set up the environment (first time only)
2. Start or resume running the cases
3. Show me the progress
4. Save my work (before I close the laptop)
```

If the environment is not set up yet (no `~/yang-oom/ENVIRONMENT.md`), say option 1 comes first; otherwise option 2 is
the usual one. Each session, before acting on 2, 3 or 4, the AI still syncs and reads `to-yang.md` as "The loop" says.

**Interrupting:** there is no menu option to stop — Yang presses `Esc` to interrupt the current step, or closes
Claude to stop for the day (option 4 first, to save finished work). A case stopped mid-run leaves its data under
`~/yang-oom/`; **option 2 on the same Mac resumes it** (the loop stops any left-over daemon first). Nothing is lost as
long as he resumes on the same machine.

### Option 1 — set up the environment (once)
Instructions:
```
Phase-2 wave 2, on Yang's 32 GB MacBook (Apple Silicon), in the clone on branch branch-yang. Read HANDOFF-Yang.md and
collab/yang/README.md first, then the files HANDOFF-Yang.md §1 lists; they override older documents. Do only the
environment setup of HANDOFF-Yang.md §3 (no case yet): JDK 8 arm64 + Maven, Hadoop 3.4.2 and HBase 2.6.7 sources under
~/yang-oom/src/, full builds, a smoke test of each with a small explicit heap, then stop everything. Ask Yang before
any system-wide install. Write ~/yang-oom/ENVIRONMENT.md, record the setup hours in collab/yang/QUEUE.md, commit and
push that per HANDOFF-Yang.md §4 (branch-yang only), and report what works and how long each part took.
```

### Option 2 — start or resume running the cases
Instructions:
```
Phase-2 wave 2. Run the queue: follow "The loop" above, with HANDOFF-Yang.md for everything else. Sync first, read
collab/yang/to-yang.md, resume a `running` row, or a `blocked` row that a to-yang.md ANSWER has unblocked (from the stage the ANSWER names), if there is one; otherwise claim the next row and run it through all
stages; after each case commit, push, report in to-jingsong.md, and go on to the next row until a stop condition holds.
File every owner call or scope question for Jingsong as a BLOCKING entry in collab/yang/to-jingsong.md (with a
recommendation), tell Yang, and continue as the loop says; ask Yang only about installs on his Mac. Push only to
branch-yang, never to main, never force-push.
```

### Option 3 — show the progress (runs nothing)
Instructions:
```
Phase-2 wave 2. Without running anything: sync branch-yang, then summarize collab/yang/QUEUE.md (each row's status,
hours so far vs the 40 h budget), unanswered BLOCKING/QUESTION entries, new entries in to-yang.md, and whether any
daemon or run is still active under ~/yang-oom/.
```

### Option 4 — save the work now (commit and push)
Instructions:
```
Phase-2 wave 2. Commit and push the work now, per HANDOFF-Yang.md §4: stage only the files of Yang's cases, collab/yang/
and HANDOFF-Yang.md §7 (no run data, heap dumps, FLOWCHART, TODO, PAPER-PLAN, HANDOFF.md, CLAUDE.md); show Yang the
list; commit "Yang wave 2: <what>"; git fetch origin && git merge origin/main; git pull --rebase origin branch-yang;
git push origin branch-yang; report the hash.
```
