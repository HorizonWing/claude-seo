# Optional DSH MCP templates for claude-seo extensions

The DSH bundle serves **33 skills**: the 30 skills under `skills/` plus the
three extension-only skills `seo-firecrawl`, `seo-matomo` and
`seo-unlighthouse` from `extensions/*/skills/` (mirrored extension skills are
deduplicated in favor of `skills/`). The templates in this directory add the
optional MCP servers those skills use.

## Enable a template

Each `*.cordis.yml` file is a complete top-level patch list (`- insert: ...`).
Append its contents to the profile's `cordis.patch.yml`, or paste the row under
an existing `- insert:` list:

- Desktop app: `~/.dsh/profiles/desktop/cordis.patch.yml`
- `dsh web`: `~/.dsh/profiles/web/cordis.patch.yml`

DSH reloads profile patches with HMR, or restart the app. You can also manage
the same servers from DSH Settings → MCP.

| Template | serverName | Credential / setting |
|---|---|---|
| `dataforseo.cordis.yml` | `dataforseo` (required for the guard) | `DATAFORSEO_USERNAME`, `DATAFORSEO_PASSWORD`; replace `FIELD_CONFIG_PATH` with the absolute path to `extensions/dataforseo/field-config.json` in this checkout |
| `posthog.cordis.yml` | `posthog` (required for the guard) | PostHog MCP endpoint auth, if your workspace requires it |
| `firecrawl.cordis.yml` | `firecrawl` | `FIRECRAWL_API_KEY` |
| `banana.cordis.yml` | `nanobanana-mcp` | `GOOGLE_AI_API_KEY` (optional `NANOBANANA_MODEL`) |

Plain `${credential:NAME}` templates resolve through the DSH credential store.
If a credential is not stored yet, either add it there or replace the value
with a local literal env value in your profile (kept out of version control).

## Matomo and Unlighthouse need no MCP server

- **Matomo**: after `/seo setup`, run the credential setup once with
  `"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" run matomo_auth.py --setup`
  (or export `MATOMO_URL`, `MATOMO_API_TOKEN`, `MATOMO_SITE_ID`). The config
  lives in `~/.config/claude-seo/matomo.json`.
- **Unlighthouse**: requires Node 22+ and the `unlighthouse` npm package
  (`npx --yes unlighthouse` pre-warms it). The skill runs
  `unlighthouse_run.py` through the bundled launcher.

## Do not run the Claude Code extension installers for DSH

`extensions/*/install.sh` and `install.ps1` copy mirrors into
`~/.claude/skills/seo` and write MCP servers into `~/.claude.json`. Those are
Claude Code locations. For DSH the bundle already exposes every skill; only the
optional MCP rows above (and your own API credentials) remain to be configured.
