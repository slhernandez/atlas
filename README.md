# Atlas

**The supervised software factory for AI-assisted engineering.**

A Claude Code plugin. A read-only research team scopes a work item before anyone edits;
three AI roles (supervisor, planner, implementor) then run it from research to open PR with
fresh-context verification at every handoff — and a human signature on everything that
matters. Merge is never automated.

> **Site:** <https://slhernandez.github.io/atlas/> — the quick start, how it works, and the Deck.
> Installable now (`/atlas:setup` is the front door). Version `0.2.0` (2026-12-13) carries
> everything merged since the launch release, including `/atlas:grade` and the optional Rex
> skills. Install from `main`; the `v0.1.0` tag keeps the launch release (2026-09-15).

## Structure

```
.claude-plugin/     plugin + marketplace manifests
skills/             setup (first-run wizard) · research (rung one: scope before you build) ·
                    feature-workflow (single-session subagent mode, phases 0-7) ·
                    launch-supervisor (multi-session kickoff generator)
rex-support/        optional skills for Rex terminal users: rex-relay (the supervisor reads
                    role tabs itself, read-only) · review-tour (walk a diff in Vim beside Claude)
agents/             workflow-planner · workflow-implementor (fresh-context roles) · skeptic · the
                    research team: codebase-locator · codebase-analyzer ·
                    journal-locator · journal-analyzer
templates/          plan · research · review · scorecard · HOUSE_RULES seed · dossier
                    (the multi-session supervisor's durable memory) · ledger (plain-language
                    commit tables + QA/Product summary for integration-branch work)
references/         explainer.md (the short explainer every gate message opens with, in the
                    STE-80 or plain-language register set in HOUSE_RULES)
scripts/            atlas-workflow.sh launcher · lint-isms.sh scrub gate
docs/               the companion site (index · how-it-works · the Deck · cards/ · glossary/) ·
                    two-modes guide · permissions · patterns/
```

## Install

Three commands in any Claude Code session, run from inside a git repository. The marketplace
and the plugin are both named `atlas`, so the install string is exactly `atlas@atlas`:

```
/plugin marketplace add slhernandez/atlas
/plugin install atlas@atlas
/atlas:setup
```

**Or the one-paste install** — paste this into Claude Code and let it do the first two for
you (every command still asks your permission; the wizard's questions stay yours to answer):

```
Install the Atlas plugin for me: run `claude plugin marketplace add slhernandez/atlas`,
then `claude plugin install atlas@atlas --yes`. When the install succeeds, tell me that
/atlas:setup is ready — it is available in this same session, no restart needed. That's the
first-run wizard, which checks this machine, asks me a few questions, and verifies the setup
with a real tracker read. Don't run the wizard
yourself; I want to answer its questions.
```

After setup, the ladder: `/atlas:research <item>` for bugs and small tasks (then fix
in-session or escalate), `/atlas:feature-workflow <item>` for features, `/atlas:launch-supervisor`
for multi-week work. `docs/two-modes.md` has the decision table. After a run, `/atlas:grade <item>`
in a fresh session grades it independently: Part 3 of the scorecard, its cost and time, and the grade.

## Configuration

`/atlas:setup` — the first-run wizard — configures everything below interactively and
verifies the tracker with a real read. The file it writes, for reference (`$ATLAS_JOURNAL`
overrides the journal path):

```json
{ "journal": "~/AtlasJournal", "tracker": "github", "tracker_detail": "owner/repo" }
```

`tracker` is `jira-mcp` | `github` | `manual`; `tracker_detail` is the Jira project key or
the GitHub repo that holds issues (omit for `manual`).

## The journal

Everything Atlas produces lives outside your repos, in one place the wizard creates:

```
~/AtlasJournal/
├── HOUSE_RULES.md   your standing rules — every skill obeys them, they outrank the plugin's
│                    defaults, and they survive plugin updates (fold frictions in here)
├── research/        research docs — what the code actually does, verified at file:line
├── plans/           implementation plans (status handshake in frontmatter) + kickoff prompts
├── reviews/         the supervisor's PR reviews
├── dossiers/        multi-session feature dossiers + commit ledgers
└── scorecards/      graded runs — the friction log is where improvements come from
```

Skills consult the journal before starting anything, so the system's inputs get richer with
every run you complete. `_template.md` files are plugin-owned and refreshed by setup; your
own documents are never overwritten.

## Explainers

Every message that asks you to decide opens with a short labelled explainer: what is happening, what you decide, and the recommendation. A diagram follows when a flow, a state change or a screen is easier to see than to read. That covers research findings, the scope questions, the plan gate, READY FOR YOU, feedback triage, RUN COMPLETE, and the supervisor window's gates in multi-session mode. One line in `HOUSE_RULES.md` picks how explainers are written:

```
Explainer register: STE-80
```

`STE-80` follows most of the writing rules of ASD-STE100, the Simplified Technical English of aerospace maintenance manuals. `plain-language` is jargon-free prose. A missing line means STE-80. Try both: the scorecard has a row for your verdict. The format and the full list of gates are in `references/explainer.md`.

## Docs

The same pages, rendered: <https://slhernandez.github.io/atlas/>.

- [The Atlas Glossary](https://slhernandez.github.io/atlas/glossary/) — every concept on its own inter-linked page, in four themes; the second edition of these docs

- `docs/cards/quick-start-card.md` — what to type, from an empty machine to your first scorecard
- `docs/two-modes.md` — the ladder (research → single-session → multi-session) and when to use which
- `docs/permissions.md` — the doorman pattern and the recommended deny rail
- `references/explainer.md` — the explainer block, the STE-80 and plain-language registers, and where each gate's explainer appears
- `docs/patterns/` — generated-client dependency order for multi-repo work; domain-owned content
- `rex-support/README.md` — optional skills for Rex terminal users: the relay reader and the review tour

## Maintainers

`scripts/lint-isms.sh` guards this tree against origin-specific terms. It requires
`ATLAS_ISMS_BLOCKLIST_FILE` to point at your private blocklist (never committed here);
CI supplies it from the `ATLAS_ISMS_BLOCKLIST` repository secret. The check fails
closed — including on fork PRs, which cannot see the secret. That is deliberate: a
maintainer runs the check locally against a fork PR before merging it.
