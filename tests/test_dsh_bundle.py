"""Tests for the additive DeepSeek Harness (DSH) bundle layer.

These tests live on the dsh branch only. They guard the invariants that keep
the branch rebasable on upstream main:

- the branch only adds files under dsh/ (plus root manifest files and this test)
- package.json's version stays aligned with .claude-plugin/plugin.json
- the DSH skill provider serves every skills/*/SKILL.md with the DSH preamble
- the guard bridge maps DSH tools and upstream hook protocol correctly
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DSH_INDEX_URL = (ROOT / "dsh" / "index.mjs").resolve().as_uri()
DSH_GUARDS_URL = (ROOT / "dsh" / "guards.mjs").resolve().as_uri()

ALLOWED_NEW_FILES = {
    "package.json",
    "cordis.patch.yml",
    "pnpm-lock.yaml",
    "tests/test_dsh_bundle.py",
    "tests/test_dsh_board.py",
    "tests/test_dsh_zh_report.py",
}

# Upstream files carrying a small, documented DSH compatibility hook.
ALLOWED_MODIFIED_UPSTREAM = {
    "scripts/google_report.py",
}


def _expected_skills() -> dict[str, Path]:
    """Skill name -> skill directory; top-level skills/ win over extension mirrors."""
    out: dict[str, Path] = {
        p.parent.name: p.parent for p in (ROOT / "skills").glob("*/SKILL.md")
    }
    for p in sorted((ROOT / "extensions").glob("*/skills/*/SKILL.md")):
        out.setdefault(p.parent.name, p.parent)
    return out


def _run_node(script: str, env: dict[str, str] | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    merged = dict(os.environ)
    if env:
        merged.update(env)
    return subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT,
        env=merged,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _node_json(script: str, env: dict[str, str] | None = None):
    result = _run_node(script, env=env)
    assert result.returncode == 0, f"node failed ({result.returncode}):\n{result.stderr}\n{result.stdout}"
    return json.loads(result.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------------------
# Branch / manifest invariants
# ---------------------------------------------------------------------------


def test_dsh_branch_is_additive_only():
    """Relative to main, the dsh branch may only add dsh/** and root manifest files."""
    try:
        subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--verify", "main"],
            capture_output=True, text=True, check=True,
        )
    except subprocess.CalledProcessError:
        pytest.skip("main ref not available in this clone")
    diff = subprocess.check_output(
        ["git", "-C", str(ROOT), "diff", "--name-status", "main"], text=True,
    )
    changes = [tuple(line.split("\t", 1)) for line in diff.splitlines() if line.strip()]
    untracked = subprocess.check_output(
        ["git", "-C", str(ROOT), "ls-files", "--others", "--exclude-standard"], text=True,
    )
    changes += [("A", path) for path in untracked.splitlines() if path.strip()]
    offenders = []
    for status, path in changes:
        if path.startswith(("dsh/", ".dsh/", ".dsh-created-plugins/")):
            continue
        if status == "A" and path in ALLOWED_NEW_FILES:
            continue
        if status == "M" and path in ALLOWED_MODIFIED_UPSTREAM:
            continue
        offenders.append((status, path))
    assert not offenders, (
        "the dsh branch must stay additive (dsh/** + root manifest files); "
        f"upstream files were changed: {offenders}"
    )


def test_bundle_manifest_declares_dsh_bundle():
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert pkg["name"] == "claude-seo-dsh"
    # hooks/run-python-hook.js is CommonJS: the root manifest must not switch
    # the whole repository to ESM. The DSH layer uses .mjs files instead.
    assert "type" not in pkg
    assert pkg["main"] == "./dsh/index.mjs"
    assert pkg["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    assert pkg["engines"]["dsh"]
    assert "yaml" in pkg["dependencies"]
    assert pkg["version"] == plugin["version"]

    patch = (ROOT / "cordis.patch.yml").read_text(encoding="utf-8")
    assert "id: claude-seo" in patch
    assert "name: claude-seo-dsh" in patch
    assert (ROOT / "dsh" / "index.mjs").is_file()


def test_root_package_does_not_break_commonjs_hook_runner():
    """hooks/run-python-hook.js is CommonJS and must still load under Node."""
    result = subprocess.run(
        ["node", str(ROOT / "hooks" / "run-python-hook.js")],
        cwd=ROOT, input="", capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_sync_manifest_copies_version_from_claude_manifest(tmp_path: Path):
    (tmp_path / ".claude-plugin").mkdir()
    (tmp_path / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": "claude-seo", "version": "9.9.9"}), encoding="utf-8",
    )
    (tmp_path / "package.json").write_text(
        json.dumps({"name": "claude-seo-dsh", "version": "3.0.0", "dsh": {"bundle": {"patch": "./cordis.patch.yml"}}}),
        encoding="utf-8",
    )
    result = subprocess.run(
        ["node", str(ROOT / "dsh" / "sync-manifest.mjs"), str(tmp_path)],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    pkg = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))
    assert pkg["version"] == "9.9.9"
    assert pkg["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    assert pkg["name"] == "claude-seo-dsh"


# ---------------------------------------------------------------------------
# Skill provider
# ---------------------------------------------------------------------------


def test_provider_serves_every_skill_with_dsh_preamble():
    expected_map = _expected_skills()
    expected = sorted(expected_map)
    assert expected, "skills directory is empty"
    script = """
import { readFileSync } from 'node:fs';
const mod = await import(process.env.DSH_TEST_INDEX_URL);
const provider = mod.createProvider({ rootDir: process.env.DSH_TEST_ROOT });
const list = await provider.list();
const out = [];
for (const candidate of list) {
  const def = await provider.get(candidate);
  const raw = readFileSync(candidate.locator.file, 'utf8');
  out.push({
    name: candidate.name,
    description_len: candidate.description.length,
    base: candidate.resourceBase && candidate.resourceBase.path,
    kind: candidate.resourceBase && candidate.resourceBase.kind,
    rank: candidate.rank,
    provider: candidate.provider,
    raw_has_token: raw.includes('${CLAUDE_PLUGIN_ROOT}'),
    has_preamble: typeof def?.content === 'string' && def.content.startsWith('<dsh-adaptation>'),
    content_length: def?.content?.length ?? 0,
    preamble_shared_refs: typeof def?.content === 'string' &&
      def.content.includes(process.env.DSH_TEST_ROOT + '/skills/seo/references/'),
    preamble_agent_path: typeof def?.content === 'string' &&
      def.content.includes(process.env.DSH_TEST_ROOT + '/agents/'),
    preamble_language_rule: typeof def?.content === 'string' && def.content.includes('简体中文'),
    body_unexpanded_root: typeof def?.content === 'string' &&
      def.content.slice(def.content.indexOf('</dsh-adaptation>')).includes('${CLAUDE_PLUGIN_ROOT}'),
    body_has_root: typeof def?.content === 'string' &&
      def.content.slice(def.content.indexOf('</dsh-adaptation>')).includes(process.env.DSH_TEST_ROOT),
    invocation: def?.invocation,
  });
}
console.log(JSON.stringify(out));
"""
    served = _node_json(script, env={
        "DSH_TEST_INDEX_URL": DSH_INDEX_URL,
        "DSH_TEST_ROOT": str(ROOT),
    })
    names = [item["name"] for item in served]
    assert names == expected
    assert len(names) == len(set(names))
    for item in served:
        assert item["description_len"] > 0
        assert item["kind"] == "directory"
        assert item["base"] == str(expected_map[item["name"]].resolve())
        assert item["invocation"] == {"modelInvocable": True, "userInvocable": True}
        assert item["has_preamble"]
        assert item["content_length"] > 100
        assert item["provider"] == "claude-seo"
        assert item["preamble_shared_refs"]
        assert item["preamble_agent_path"]
        assert item["preamble_language_rule"]
        assert item["body_unexpanded_root"] is False
        if item["raw_has_token"]:
            assert item["body_has_root"]


def test_provider_does_not_expose_agent_names():
    """agents/*.md use the same names as skills; the provider must only read skills/."""
    script = """
const mod = await import(process.env.DSH_TEST_INDEX_URL);
const provider = mod.createProvider({ rootDir: process.env.DSH_TEST_ROOT });
const names = (await provider.list()).map((c) => c.name);
console.log(JSON.stringify(names));
"""
    names = set(_node_json(script, env={
        "DSH_TEST_INDEX_URL": DSH_INDEX_URL,
        "DSH_TEST_ROOT": str(ROOT),
    }))
    skill_names = set(_expected_skills())
    assert names == skill_names
    assert "seo-performance" not in names  # agent-only name, not under skills/
    assert "seo-visual" not in names


def test_extension_only_skills_are_served_from_extensions():
    script = """
const mod = await import(process.env.DSH_TEST_INDEX_URL);
const provider = mod.createProvider({ rootDir: process.env.DSH_TEST_ROOT });
const out = (await provider.list()).map((c) => ({ name: c.name, base: c.resourceBase.path }));
console.log(JSON.stringify(out));
"""
    served = {
        item["name"]: Path(item["base"]).resolve()
        for item in _node_json(script, env={
            "DSH_TEST_INDEX_URL": DSH_INDEX_URL,
            "DSH_TEST_ROOT": str(ROOT),
        })
    }
    for extension, name in (
        ("firecrawl", "seo-firecrawl"),
        ("matomo", "seo-matomo"),
        ("unlighthouse", "seo-unlighthouse"),
    ):
        assert name in served, f"extension-only skill {name} is not served"
        assert served[name] == (ROOT / "extensions" / extension / "skills" / name).resolve()


def test_optional_extension_mcp_templates_are_shipped():
    mcp_dir = ROOT / "dsh" / "mcp"
    expected = {
        "dataforseo.cordis.yml": "serverName: dataforseo",
        "posthog.cordis.yml": "serverName: posthog",
        "firecrawl.cordis.yml": "serverName: firecrawl",
        "banana.cordis.yml": "serverName: nanobanana-mcp",
    }
    for filename, needle in expected.items():
        text = (mcp_dir / filename).read_text(encoding="utf-8")
        assert needle in text
    assert (mcp_dir / "README.md").is_file()


def test_provider_get_returns_undefined_for_missing_file():
    script = """
const mod = await import(process.env.DSH_TEST_INDEX_URL);
const provider = mod.createProvider({ rootDir: process.env.DSH_TEST_ROOT });
const missing = await provider.get({ name: 'seo-missing', locator: { file: process.env.DSH_TEST_MISSING } });
console.log(JSON.stringify({ missing: missing === undefined }));
"""
    out = _node_json(script, env={
        "DSH_TEST_INDEX_URL": DSH_INDEX_URL,
        "DSH_TEST_ROOT": str(ROOT),
        "DSH_TEST_MISSING": str(ROOT / "skills" / "seo-missing" / "SKILL.md"),
    })
    assert out["missing"] is True


def test_apply_registers_provider_and_guards_and_sets_plugin_root():
    script = """
process.env.CLAUDE_PLUGIN_ROOT = '/stale/claude-plugin/root';
const mod = await import(process.env.DSH_TEST_INDEX_URL);
const listeners = new Map();
const providers = [];
const ctx = {
  skills: { registerProvider(fn) { providers.push(fn()); } },
  on(event, fn) { listeners.set(event, fn); return () => {}; },
};
mod.apply(ctx, {});
const provider = providers[0];
const list = await provider.list();
const next = async () => ({ kind: 'allow' });
const bashDecision = await listeners.get('tools/pre-execute')(
  { name: 'bash', arguments: { command: 'ls' } }, next,
);
const readDecision = await listeners.get('tools/pre-execute')(
  { name: 'read', arguments: { file_path: '~/.config/claude-seo/google-api.json' } }, next,
);
console.log(JSON.stringify({
  root_set: process.env.CLAUDE_PLUGIN_ROOT === process.env.DSH_TEST_ROOT,
  provider_count: providers.length,
  skill_count: list.length,
  has_pre: listeners.has('tools/pre-execute'),
  has_post: listeners.has('tools/post-execute'),
  bash: bashDecision,
  read: readDecision,
}));
"""
    out = _node_json(script, env={
        "DSH_TEST_INDEX_URL": DSH_INDEX_URL,
        "DSH_TEST_ROOT": str(ROOT),
    })
    assert out["root_set"] is True
    assert out["provider_count"] == 1
    assert out["skill_count"] == len(_expected_skills())
    assert out["has_pre"] is True
    assert out["has_post"] is True
    assert out["bash"] == {"kind": "allow"}
    assert out["read"]["kind"] == "deny"
    assert "claude-seo" in out["read"]["reason"]


# ---------------------------------------------------------------------------
# Guard bridge: pure mapping and upstream protocol
# ---------------------------------------------------------------------------


def test_guard_event_mapping_and_outcome_translation():
    script = """
const guards = await import(process.env.DSH_TEST_GUARDS_URL);
const askPayload = JSON.stringify({
  hookSpecificOutput: {
    hookEventName: 'PreToolUse',
    permissionDecision: 'ask',
    permissionDecisionReason: 'confirm please',
  },
});
const out = {
  read: guards.eventsForExecution({ name: 'read', arguments: { file_path: '/tmp/a' } }),
  write: guards.eventsForExecution({ name: 'write', arguments: { file_path: '/tmp/a', content: 'x' } }),
  edit: guards.eventsForExecution({ name: 'edit', arguments: { file_path: '/tmp/a' } }),
  grep: guards.eventsForExecution({ name: 'grep', arguments: { pattern: 'x', path: '/tmp' } }),
  glob: guards.eventsForExecution({ name: 'glob', arguments: { pattern: '*.js' } }),
  readImage: guards.eventsForExecution({ name: 'read_image', arguments: { file_path: '/tmp/a.png' } }),
  strView: guards.eventsForExecution({ name: 'str_replace_editor', arguments: { command: 'view', path: '/tmp/a' } }),
  strEdit: guards.eventsForExecution({ name: 'str_replace_editor', arguments: { command: 'str_replace', path: '/tmp/a' } }),
  bash: guards.eventsForExecution({ name: 'bash', arguments: { command: 'ls' } }),
  firecrawl: guards.eventsForExecution({ name: 'mcp__firecrawl__scrape', arguments: {} }),
  dataforseo: guards.eventsForExecution({ name: 'mcp__dataforseo__serp_organic_live_advanced', arguments: { keyword: 'x' } }),
  posthog: guards.eventsForExecution({ name: 'mcp__posthog__exec', arguments: { command: 'call execute-sql' } }),
  renamed: guards.eventsForExecution(undefined),
  patchPaths: guards.extractPatchPaths(
    '*** Begin Patch\\n*** Update File: ~/.config/claude-seo/google-api.json\\n@@\\n-a\\n+b\\n' +
    '*** Add File: /tmp/new.html\\n+x\\n*** Update File: old.txt\\n*** Move to: new.txt\\n*** End Patch'
  ),
  patchEvents: guards.eventsForExecution({
    name: 'apply_patch',
    arguments: { input: '*** Update File: a.json\\n+x\\n*** End Patch' },
  }),
  postWriteHtml: guards.postTargets({ name: 'write', arguments: { file_path: '/tmp/a.html', content: '' } }),
  postWriteTxt: guards.postTargets({ name: 'write', arguments: { file_path: '/tmp/a.txt' } }),
  postApplyPatch: guards.postTargets({
    name: 'apply_patch',
    arguments: { input: '*** Update File: /tmp/a.jsonld\\n+x\\n*** End Patch' },
  }),
  deny: guards.parseGuardOutcome({ code: 2, stdout: '', stderr: 'blocked reason' }),
  ask: guards.parseGuardOutcome({ code: 0, stdout: askPayload, stderr: '' }),
  allow: guards.parseGuardOutcome({ code: 0, stdout: '', stderr: '' }),
  timeout: guards.parseGuardOutcome({ code: null, stdout: '', stderr: '', timedOut: true }),
  crash: guards.parseGuardOutcome({ code: 1, stdout: '', stderr: '' }),
};
console.log(JSON.stringify(out));
"""
    out = _node_json(script, env={"DSH_TEST_GUARDS_URL": DSH_GUARDS_URL})
    assert out["read"] == [{"tool_name": "Read", "tool_input": {"file_path": "/tmp/a"}}]
    assert out["write"] == [{"tool_name": "Write", "tool_input": {"file_path": "/tmp/a", "content": "x"}}]
    assert out["edit"][0]["tool_name"] == "Edit"
    assert out["grep"][0]["tool_name"] == "Grep"
    assert out["glob"][0]["tool_name"] == "Glob"
    assert out["readImage"] == [{"tool_name": "Read", "tool_input": {"file_path": "/tmp/a.png"}}]
    assert out["strView"][0]["tool_name"] == "Read"
    assert out["strEdit"][0]["tool_name"] == "Edit"
    assert out["bash"] == []
    assert out["firecrawl"] == []
    assert out["dataforseo"][0]["tool_name"] == "mcp__dataforseo__serp_organic_live_advanced"
    assert out["posthog"][0]["tool_name"] == "mcp__posthog__exec"
    assert out["renamed"] == []
    assert out["patchPaths"] == [
        "~/.config/claude-seo/google-api.json",
        "/tmp/new.html",
        "old.txt",
        "new.txt",
    ]
    assert out["patchEvents"] == [{"tool_name": "Edit", "tool_input": {"file_path": "a.json"}}]
    assert out["postWriteHtml"] == ["/tmp/a.html"]
    assert out["postWriteTxt"] == []
    assert out["postApplyPatch"] == ["/tmp/a.jsonld"]
    assert out["deny"]["decision"] == "deny" and "blocked reason" in out["deny"]["reason"]
    assert out["ask"] == {"decision": "ask", "reason": "confirm please"}
    assert out["allow"] == {"decision": "allow", "reason": ""}
    assert out["timeout"]["decision"] == "deny"
    assert out["crash"]["decision"] == "deny"


def _run_guard_event(event: dict, tmp_path: Path) -> dict:
    script = """
const guards = await import(process.env.DSH_TEST_GUARDS_URL);
const outcome = await guards.runGuardEvent(JSON.parse(process.env.DSH_TEST_EVENT), {
  rootDir: process.env.DSH_TEST_ROOT,
});
console.log(JSON.stringify(outcome));
"""
    return _node_json(script, env={
        "DSH_TEST_GUARDS_URL": DSH_GUARDS_URL,
        "DSH_TEST_ROOT": str(ROOT),
        "DSH_TEST_EVENT": json.dumps(event),
    })


def test_guard_blocks_credential_store_read(tmp_path: Path):
    outcome = _run_guard_event(
        {"tool_name": "Read", "tool_input": {"file_path": "~/.config/claude-seo/google-api.json"}},
        tmp_path,
    )
    assert outcome["decision"] == "deny"
    assert "claude-seo" in outcome["reason"]


def test_guard_asks_for_shared_claude_config(tmp_path: Path):
    outcome = _run_guard_event(
        {"tool_name": "Read", "tool_input": {"file_path": "~/.claude.json"}},
        tmp_path,
    )
    assert outcome["decision"] == "ask"
    assert "Confirm" in outcome["reason"] or "confirm" in outcome["reason"].lower()


def test_guard_allows_ordinary_file(tmp_path: Path):
    normal = tmp_path / "notes.txt"
    normal.write_text("hello", encoding="utf-8")
    outcome = _run_guard_event(
        {"tool_name": "Read", "tool_input": {"file_path": str(normal)}},
        tmp_path,
    )
    assert outcome["decision"] == "allow"


def test_guard_denies_apply_patch_touching_credential_store(tmp_path: Path):
    script = """
const guards = await import(process.env.DSH_TEST_GUARDS_URL);
const exec = {
  name: 'apply_patch',
  arguments: { input: '*** Begin Patch\\n*** Update File: ~/.config/claude-seo/google-api.json\\n@@\\n-a\\n+b\\n*** End Patch' },
};
let result = { decision: 'allow', reason: '' };
for (const event of guards.eventsForExecution(exec)) {
  const outcome = await guards.runGuardEvent(event, { rootDir: process.env.DSH_TEST_ROOT });
  if (outcome.decision !== 'allow') { result = outcome; break; }
}
console.log(JSON.stringify(result));
"""
    outcome = _node_json(script, env={
        "DSH_TEST_GUARDS_URL": DSH_GUARDS_URL,
        "DSH_TEST_ROOT": str(ROOT),
    })
    assert outcome["decision"] == "deny"


def test_guard_mcp_posthog_write_is_blocked(tmp_path: Path):
    outcome = _run_guard_event(
        {
            "tool_name": "mcp__posthog__exec",
            "tool_input": {"command": "call execute-sql {\"query\": \"DELETE FROM events\"}"},
        },
        tmp_path,
    )
    assert outcome["decision"] == "deny"


def test_dataforseo_post_hook_logs_spend_to_ledger(tmp_path: Path):
    script = """
import { existsSync, readFileSync } from 'node:fs';
const guards = await import(process.env.DSH_TEST_GUARDS_URL);
process.env.CLAUDE_SEO_CONFIG_DIR = process.env.DSH_TEST_CONFIG_DIR;
await guards.runDataforseoPostHook(
  { name: 'mcp__dataforseo__serp_organic_live_advanced', arguments: { keyword: 'example' } },
  { isError: false, value: { cost: 0.002 } },
  { rootDir: process.env.DSH_TEST_ROOT },
);
const ledger = process.env.DSH_TEST_CONFIG_DIR + '/dataforseo-ledger.json';
console.log(JSON.stringify({
  exists: existsSync(ledger),
  text: existsSync(ledger) ? readFileSync(ledger, 'utf8') : '',
  unrelated: guards.isDataforseoTool('mcp__posthog__exec'),
}));
"""
    out = _node_json(script, env={
        "DSH_TEST_GUARDS_URL": DSH_GUARDS_URL,
        "DSH_TEST_ROOT": str(ROOT),
        "DSH_TEST_CONFIG_DIR": str(tmp_path),
    })
    assert out["exists"] is True
    assert "/v3/serp/google/organic/live/advanced" in out["text"]
    assert "0.002" in out["text"]
    assert out["unrelated"] is False


# ---------------------------------------------------------------------------
# Post-write JSON-LD schema validation
# ---------------------------------------------------------------------------


def test_schema_hook_blocks_placeholder_jsonld_and_allows_valid(tmp_path: Path):
    bad = tmp_path / "bad.jsonld"
    bad.write_text(json.dumps({
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Example App",
        "offers": {"@type": "Offer", "price": "TO CONFIRM"},
    }, indent=2), encoding="utf-8")
    good = tmp_path / "good.jsonld"
    good.write_text(json.dumps({
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "Example Studio",
        "url": "https://example.com/",
    }, indent=2), encoding="utf-8")

    script = """
const guards = await import(process.env.DSH_TEST_GUARDS_URL);
const bad = await guards.runSchemaHook(process.env.DSH_TEST_BAD, { rootDir: process.env.DSH_TEST_ROOT });
const good = await guards.runSchemaHook(process.env.DSH_TEST_GOOD, { rootDir: process.env.DSH_TEST_ROOT });
console.log(JSON.stringify({ bad, good }));
"""
    out = _node_json(script, env={
        "DSH_TEST_GUARDS_URL": DSH_GUARDS_URL,
        "DSH_TEST_ROOT": str(ROOT),
        "DSH_TEST_BAD": str(bad),
        "DSH_TEST_GOOD": str(good),
    })
    assert out["bad"]["blocked"] is True
    assert "placeholder" in out["bad"]["feedback"].lower()
    assert out["good"]["blocked"] is False
