"""Tests for the claude-seo DSH workspace SEO board service and slash command."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARD_URL = (ROOT / "dsh" / "board-service.mjs").resolve().as_uri()
INDEX_URL = (ROOT / "dsh" / "index.mjs").resolve().as_uri()


def _node_json(script: str, env: dict[str, str]) -> dict:
    merged = dict(os.environ)
    merged.update(env)
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT, env=merged, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, f"node failed:\n{result.stderr}\n{result.stdout}"
    return json.loads(result.stdout.strip().splitlines()[-1])


def _make_workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "workspace"
    audit = workspace / "acme-audit"
    audit.mkdir(parents=True)
    (audit / "audit-data.json").write_text(json.dumps({
        "meta": {"canonical_url": "https://acme.example/", "pages_crawled": 148},
        "summary": {
            "health_score": 75,
            "business_type": "B2B SaaS",
            "quick_wins": ["Deploy Organization JSON-LD on homepage"],
            "top_findings": [{"title": "Canonical tag points to staging host", "severity": "Critical"}],
        },
        "categories": [
            {
                "name": "Technical SEO", "score": 68, "weight": 35,
                "findings": [
                    {"title": "Canonical tag points to staging host", "severity": "Critical", "description": "Bad canonical."},
                    {"title": "Minor redirect chain", "severity": "Low"},
                ],
            },
            {
                "name": "Content Quality", "score": 84, "weight": 55,
                "findings": [{"title": "Pricing FAQ lacks direct answers", "severity": "Medium"}],
            },
            {
                "name": "Schema / Structured Data", "score": 52, "weight": 10,
                "findings": [{"title": "Missing Organization JSON-LD", "severity": "High"}],
            },
        ],
    }), encoding="utf-8")
    (audit / "ACTION-PLAN.md").write_text(
        "# Action Plan\n\n"
        "- [x] Completed legacy task\n"
        "- [ ] Add author bios to blog posts\n",
        encoding="utf-8",
    )
    (audit / "FULL-AUDIT-REPORT.md").write_text("# Acme Full Audit Report\n\nBody line.\n", encoding="utf-8")
    partial = workspace / "partial-audit"
    partial.mkdir()
    (partial / "FULL-AUDIT-REPORT.md").write_text("# Partial report only\n", encoding="utf-8")
    return workspace


def test_board_service_scans_audits_and_persists_tasks(tmp_path: Path):
    workspace = _make_workspace(tmp_path)
    state_dir = tmp_path / "state"
    script = r"""
const { createBoardService } = await import(process.env.DSH_TEST_BOARD_URL);
const svc = createBoardService({ stateDir: process.env.DSH_TEST_STATE });
const info = await svc.start(process.env.DSH_TEST_WS);
const base = info.url.replace(/\/$/, '');
const get = async (p) => { const r = await fetch(base + p); return { status: r.status, text: await r.text() }; };
const post = async (p, body) => {
  const r = await fetch(base + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  return { status: r.status, json: await r.json() };
};
const html = await get('/');
const data = JSON.parse((await get('/api/status')).text);
const critical = data.tasks.find((t) => t.origin === 'finding' && t.severity === 'Critical');
const upd = await post('/api/tasks', { action: 'set-status', id: critical.id, status: 'done' });
const added = await post('/api/tasks', { action: 'add', title: '手动跟进任务' });
const acme = data.projects.find((p) => p.name === 'acme');
const report = await get('/api/report?project=' + acme.id + '&file=FULL-AUDIT-REPORT.md');
const bad = await get('/api/report?project=' + acme.id + '&file=' + encodeURIComponent('../secret.txt'));
await svc.stop();
let closed = false;
try { await fetch(base + '/api/status'); } catch { closed = true; }
const svc2 = createBoardService({ stateDir: process.env.DSH_TEST_STATE });
const info2 = await svc2.start(process.env.DSH_TEST_WS);
const data2 = await fetch(info2.url.replace(/\/$/, '') + '/api/status').then((r) => r.json());
const persisted = data2.tasks.find((t) => t.id === critical.id).status;
const customExists = data2.tasks.some((t) => t.origin === 'custom' && t.title === '手动跟进任务');
await svc2.stop();
console.log(JSON.stringify({
  htmlStatus: html.status, htmlTitle: html.text.includes('项目 SEO 审计看板'),
  data, updOk: upd.json.ok, reportStatus: report.status,
  reportHasTitle: report.text.includes('Acme Full Audit Report'), badStatus: bad.status,
  closed, persisted, customExists, customId: added.json.tasks.find((t) => t.origin === 'custom')?.id,
}));
"""
    out = _node_json(script, env={
        "DSH_TEST_BOARD_URL": BOARD_URL,
        "DSH_TEST_STATE": str(state_dir),
        "DSH_TEST_WS": str(workspace),
    })
    assert out["htmlStatus"] == 200 and out["htmlTitle"] is True
    assert out["updOk"] is True
    assert out["reportStatus"] == 200 and out["reportHasTitle"] is True
    assert out["badStatus"] == 400
    assert out["closed"] is True
    assert out["persisted"] == "done"
    assert out["customExists"] is True and out["customId"]

    data = out["data"]
    assert data["ok"] is True
    assert [p["name"] for p in data["projects"]] == ["acme", "partial"]
    acme = data["projects"][0]
    assert acme["healthScore"] == 75
    assert acme["businessType"] == "B2B SaaS"
    assert acme["severityCounts"] == {"Critical": 1, "High": 1, "Medium": 1, "Low": 1}
    assert len(acme["categories"]) == 3
    assert acme["files"] == {"report": True, "plan": True, "auditData": True, "findingsDir": False, "fixesDir": False}
    partial = data["projects"][1]
    assert partial["partial"] is True and partial["healthScore"] is None

    titles = [t["title"] for t in data["tasks"]]
    assert "Deploy Organization JSON-LD on homepage" in titles
    assert "Add author bios to blog posts" in titles
    legacy = next(t for t in data["tasks"] if t["title"] == "Completed legacy task")
    assert legacy["defaultStatus"] == "done"
    assert all(t["status"] in {"pending", "in_progress", "done", "ignored"} for t in data["tasks"])
    assert (state_dir).is_dir() and any(state_dir.iterdir())


def test_board_slash_command_lifecycle(tmp_path: Path):
    workspace = _make_workspace(tmp_path)
    state_dir = tmp_path / "state"
    script = r"""
process.env.CLAUDE_SEO_BOARD_NO_OPEN = '1';
const mod = await import(process.env.DSH_TEST_INDEX_URL);
let registered = null;
let disposer = null;
const ctx = {
  skills: { registerProvider() {} },
  on() { return () => {}; },
  effect(fn) { disposer = fn(); return () => {}; },
  inject(deps, cb) {
    if (deps.includes('commands')) {
      cb({ commands: { register(cmd) { registered = cmd; } } });
    }
  },
  get(name) {
    if (name === 'workingDirectory') return { get() { return process.env.DSH_TEST_WS; } };
    return undefined;
  },
};
mod.apply(ctx, {});
if (!registered || registered.name !== 'seo-board') throw new Error('seo-board command not registered');
const agent = { session: 's1' };
const before = await registered.handler({ agent, rawInput: 'status' });
const on = await registered.handler({ agent, rawInput: 'on' });
const match = on.text.match(/http:\/\/127\.0\.0\.1:[0-9]+\//);
if (!match) throw new Error('no url in on text: ' + on.text);
const url = match[0];
const boardData = await fetch(url + 'api/status').then((r) => r.json());
const status = await registered.handler({ agent, rawInput: 'status' });
const opened = await registered.handler({ agent, rawInput: 'open' });
const off = await registered.handler({ agent, rawInput: 'off' });
let closed = false;
try { await fetch(url + 'api/status'); } catch { closed = true; }
const after = await registered.handler({ agent, rawInput: 'status' });
if (typeof disposer === 'function') disposer();
console.log(JSON.stringify({
  before, on, status, opened, off, after, closed,
  boardOk: boardData.ok, projectCount: boardData.projects.length, url,
}));
"""
    out = _node_json(script, env={
        "DSH_TEST_INDEX_URL": INDEX_URL,
        "DSH_TEST_WS": str(workspace),
        "DSH_TEST_STATE": str(state_dir),
        "CLAUDE_SEO_BOARD_STATE_DIR": str(state_dir),
    })
    assert out["before"]["kind"] == "success" and "未启动" in out["before"]["text"]
    assert out["on"]["kind"] == "success" and "SEO 看板已启动" in out["on"]["text"]
    assert out["status"]["kind"] == "success" and out["url"] in out["status"]["text"]
    assert out["opened"]["kind"] == "success" and out["url"] in out["opened"]["text"]
    assert out["off"]["kind"] == "success" and "已关闭" in out["off"]["text"]
    assert out["closed"] is True
    assert out["after"]["kind"] == "success" and "未启动" in out["after"]["text"]
    assert out["boardOk"] is True and out["projectCount"] == 2
