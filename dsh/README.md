# claude-seo for DeepSeek Harness (DSH)

This directory is a **DSH-only add-on layer**. It is additive except for one
small documented compatibility hook in `scripts/google_report.py` (Chinese
report localisation, enabled only by `CLAUDE_SEO_REPORT_LANG`). Nothing else in
`skills/`, `agents/`, `scripts/`, `hooks/` or the Claude Code / Codex manifests
is modified, so upstream `main` updates can be merged into the `dsh` branch
without conflicts.

## What it provides

- **A DSH bundle** (`package.json` + `cordis.patch.yml` + `dsh/index.mjs`) that
  registers all `skills/*/SKILL.md` plus the extension-only skills under
  `extensions/*/skills/` as a DSH skill provider (33 skills; mirrored extension
  copies are deduplicated). DSH does not scan `skills/` on its own, and its
  filesystem provider only scans skill roots that contain `<name>/SKILL.md`.
- **A load-time DSH preamble** prepended to every skill body. It maps Claude
  Code tool names to DSH tool names, explains `/seo <command> <url>` argument
  passing, and explains specialist delegation through DSH's `subagent` tool
  with the role text from `agents/<name>.md`.
- **`CLAUDE_PLUGIN_ROOT`** is claimed for the DSH host environment (overriding
  any stale value inherited from another plugin marketplace), and the token
  `${CLAUDE_PLUGIN_ROOT}` is also expanded to the checkout path inside every
  served skill body. Every existing
  `"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" run ...` command therefore works
  unchanged. `scripts/claude-seo` picks Python 3.11-3.14 automatically (it
  prefers `python3`, then versioned interpreters).
- **Guard hooks**: `tools/pre-execute` bridges to `hooks/pretool-guard.py`
  (credential-store isolation, DataForSEO budget gate, PostHog read-only gate)
  and `tools/post-execute` bridges to `hooks/validate-schema.py` (blocks with
  the validator's errors on critical JSON-LD problems). The upstream hook
  scripts are reused verbatim.

## Install

The bundle lives at the repository root and is installed with a `link:` to the
`dsh` checkout. Keep a separate `main` worktree for the Claude Code version so
switching either side never removes the files the link points at:

```bash
cd /path/to/claude-seo              # the checkout on the dsh branch
pnpm install --prod                 # provides the single `yaml` dependency for the link
dsh plugin --profile desktop add /absolute/path/to/claude-seo
# use --profile web (or another profile name) when you boot that profile instead
```

Restart DSH after installing or updating the bundle. A profile-managed
`plugin_manager` install of a git spec (`github:<owner>/claude-seo#<commit>`)
also works because `package.json` declares `dsh.bundle.patch`; the link workflow
above is the recommended one for local development.

## Use

- **新手教程**：不懂 SEO 的使用者请先读 [dsh/docs/BEGINNER-GUIDE.zh.md](docs/BEGINNER-GUIDE.zh.md)（中文零基础使用指南：怎么对话、怎么读报告、怎么看任务板）。
- Call a skill with `/seo`, `/seo-audit <url>`, `/seo-technical <url>`, etc.
  The `/name` token loads the skill; everything after it is the command and URL
  (DSH does not substitute `$ARGUMENTS` itself, which the preamble explains).
- Python dependencies install into the platform user data directory via
  `runtime.py`; run `"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" setup` once if
  the first tool call asks for setup.
- Optional MCP extensions are configured in DSH, not `~/.claude.json`: ready
  `@deepseek-ai/dsh-mcp-client` rows live in `dsh/mcp/` for DataForSEO, PostHog,
  Firecrawl and Banana (see `dsh/mcp/README.md`; Matomo and Unlighthouse need no
  MCP server). Append a template to the profile's `cordis.patch.yml` or use
  Settings → MCP. Name the servers `dataforseo` and `posthog` so the guard's
  `mcp__dataforseo__*` / `mcp__posthog__exec` matching applies.
- **Workspace SEO audit board (`/seo-board`)**: the bundle registers a
  human-facing slash command that starts/stops a local HTTP service on
  `127.0.0.1` and opens the board in the default browser.

  ```text
  /seo-board on [workspace]   # start (defaults to the current session workspace) and open
  /seo-board open             # reopen the running board / start it first
  /seo-board status           # show the running URL and workspace
  /seo-board off              # stop the service
  ```

  The board scans the workspace for `*-audit/` directories, reads
  `audit-data.json`, `ACTION-PLAN.md` and `FULL-AUDIT-REPORT.md`, and shows each
  project's SEO health score, category scores, severity counts, findings and
  report files. It also derives a task/todo list from quick wins, findings and
  markdown checkboxes; task states (`pending` / `in_progress` / `done` /
  `ignored`) and manually added tasks are persisted per workspace under
  `$DSH_HOME/claude-seo-board/`. New audits still start from DSH with
  `/seo audit <url>` (or `/seo-audit <url>`); the board refreshes from the
  workspace artifacts.
- **Chinese reports**: the DSH preamble instructs every skill to write
  user-facing replies and deliverables in Simplified Chinese (`FULL-AUDIT-REPORT.md`,
  `ACTION-PLAN.md`, `FIX-LOG.md`, fix-kit notes) while keeping JSON keys,
  enum values, URLs, code and commands in English. The bundle also sets
  `CLAUDE_SEO_REPORT_LANG=zh-CN`; `scripts/google_report.py` then localises the
  fixed HTML/PDF/XLSX report UI labels and sheet names through
  `dsh/zh_report.py`. Set `CLAUDE_SEO_REPORT_LANG=en` before launching DSH to
  keep the upstream English templates.

## Updating from `main`

```bash
DSH_DIR=/path/to/claude-seo         # this checkout, on the dsh branch
MAIN_DIR=/path/to/claude-seo-main   # the separate worktree on main

git -C "$MAIN_DIR" fetch upstream
git -C "$MAIN_DIR" merge --ff-only upstream/main
git -C "$MAIN_DIR" push origin main
git -C "$DSH_DIR" rebase main
node "$DSH_DIR/dsh/sync-manifest.mjs"   # keep package.json version in sync
# commit package.json if it changed, then restart DSH
python3.14 -m pytest "$DSH_DIR/tests/test_dsh_bundle.py" -q
```

The DSH tests enforce that the `dsh` branch only adds files (`dsh/**` plus
root manifest files and `tests/test_dsh_bundle.py`), that the bundle version
stays aligned, that every `skills/*/SKILL.md` is served with the DSH preamble,
and that the guard bridge still maps the upstream hook protocol correctly.

## Known limits

- DSH does not auto-load Claude Code subagent definitions under `agents/`.
  Specialist delegation passes the `agents/<name>.md` instructions to DSH's
  `subagent` tool instead. Independent specialists can be started in one
  assistant message to run in parallel; DSH's depth/active limits come from the
  profile (`@deepseek-ai/dsh-subagent`: default depth 1, active children 8; the
  Desktop profile in this setup already raises active children to 20).
- `tools/post-execute` schema validation blocks on critical errors; validator
  warnings are not surfaced as DSH context in this version.
- DSH caps skill-catalog descriptions at 500 characters by default; `seo` and
  `seo-publish` are longer upstream and appear truncated in the catalog only
  (their loaded bodies are complete). Raise `catalogDescriptionMaxLength` in
  the profile if the full descriptions are wanted.
- Guard bridge matching depends on DSH tool names (`read`/`write`/`edit`/
  `grep`/`glob`, `read_image`, `str_replace_editor`, `apply_patch`) and on MCP
  server names `dataforseo` / `posthog`.
