# Rex support

Optional skills for operators who run their Claude Code sessions in [Rex](https://www.superlogical.com/rex/), a terminal whose sessions, tabs and panes a script can read and drive through the `rex` CLI. They load with the plugin and do nothing without Rex.

| Skill | What it does |
|---|---|
| `atlas:rex-relay` | Multi-session mode, when the role windows are Rex tabs: the supervisor sees each role's state and reads its closing summary itself, so you carry only the prompts. Read-only: it never types into a role's tab, and a reply it reads is a report, not your approval. |
| `atlas:review-tour` | Walks a diff in Vim, in a pane beside Claude: one stop per changed hunk, each with a one-line note, and Claude answers about the line under your cursor. |

**Needs:** macOS, Rex with its `rex` CLI, and Python 3. `review-tour` also needs git and Vim; it uses Neovim when a working `nvim` is on the PATH.

**How the relay knows a turn ended:** Claude Code reports its state (working, blocked, done) to Rex through Rex's program status protocol. `rex-relay` reads that state, waits for a role's turn to end, and then reads the reply from the tab's screen. To check it on your machine, run `python3 rex-support/rex-relay/scripts/relay.py tabs`: a tab where Claude Code runs shows `app=claude-code`.
