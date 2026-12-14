---
name: review-tour
description: Walk the operator through a diff in Vim, in a Rex pane beside Claude, with one stop per changed hunk and a one-line note on each, and answer questions about wherever their cursor is. Use when the operator asks for a review tour, or to walk or step through the changes, a diff, a branch or a PR with Claude beside them.
---

# Review tour

A tour is a Vim quickfix list: one stop per changed hunk, each with your one-line note. The operator steps through it in a pane to the right of yours and asks you about the code under their cursor.

Script: `python3 <this skill's directory>/scripts/tour.py`. Run it inside the repository: `cd` there first.

## Steps

1. **Make the tour.** `tour.py make [RANGE]`. With no RANGE: the staged and unstaged changes, plus untracked files. A branch: `BASE...HEAD` with the branch checked out. A PR: run it in the PR's worktree or checkout. It prints each stop as `path:line:col: +added -removed`.
2. **Write the notes.** Edit `<git dir>/review-tour/tour.qf` (the path is printed). Replace each message after `path:line:col: ` with one plain line: what changed, and why it matters. Keep the prefix. Reorder lines if another order tells the story better, for example from where the data enters. Drop stops that are noise, such as lockfiles.
3. **Open it.** `tour.py open`. Then tell the operator the keys: `]q` next stop, `[q` previous stop, Enter on a line of the stop list jumps there, `:qa` closes the tour (a plain `:q` closes only one of Vim's two windows). In Rex, alt+cmd+left and alt+cmd+right move between your pane and the tour.
   - If you are not in a Rex pane (no `REX_BLOCK`, for example a session in the Claude desktop app), pass `--session NAME` to open the tour as a new tab in that Rex session.
   - Pass `--no-focus` when the operator is typing to you and should keep the focus.
4. **Answer questions.** Before each answer about "this", "here" or the current stop, run `tour.py where`. It prints the current stop, the file and line under the cursor, and the code around it. Read more of the file when you need it.
5. **Move the tour only when asked.** `tour.py go N`, `go next` or `go prev` types the jump into the tour pane.
6. **Close it** when the operator is done, or before a new tour: `tour.py close`. It closes the pane and deletes the tour files.

## Rules

- The tour is read-only (Vim runs with `-R` and no swap files). Make no edits during a tour unless the operator asks. Then close the tour, make the edit, and make a new tour.
- One tour per repository at a time.
- It uses a working `nvim` if there is one, else `/usr/bin/vim`.
