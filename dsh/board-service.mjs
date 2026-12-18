/**
 * Local workspace SEO audit board for DeepSeek Harness.
 *
 * The service is controlled by the `/seo-board` slash command registered by
 * dsh/index.mjs. It binds to 127.0.0.1 on an ephemeral port, reads the
 * claude-seo `*-audit/` artifacts in one workspace, and persists manual task
 * statuses per workspace under `$DSH_HOME/claude-seo-board/`.
 */
import http from 'node:http'
import { createHash } from 'node:crypto'
import { promises as fs } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const SKIP_DIRS = new Set([
  'node_modules', '.git', '.venv', 'venv', 'dist', 'build', '.next',
  '__pycache__', 'coverage', '.dsh', '.idea', '.vscode',
])
const SEVERITIES = ['Critical', 'High', 'Medium', 'Low']
const VALID_STATUSES = new Set(['pending', 'in_progress', 'done', 'ignored'])
const REPORT_FILES = new Set(['FULL-AUDIT-REPORT.md', 'ACTION-PLAN.md', 'audit-data.json'])
const MAX_BODY_BYTES = 256 * 1024

function hashId(...parts) {
  return createHash('sha1').update(parts.join('|')).digest('hex').slice(0, 12)
}

function normalizeSeverity(value) {
  const text = String(value ?? '').trim().toLowerCase()
  if (text === 'critical') return 'Critical'
  if (text === 'high') return 'High'
  if (text === 'medium') return 'Medium'
  if (text === 'low' || text === 'info') return 'Low'
  return 'Low'
}

function defaultStateDir() {
  if (process.env.CLAUDE_SEO_BOARD_STATE_DIR) return process.env.CLAUDE_SEO_BOARD_STATE_DIR
  const home = process.env.DSH_HOME || path.join(os.homedir(), '.dsh')
  return path.join(home, 'claude-seo-board')
}

function stateFileFor(stateDir, workspace) {
  return path.join(stateDir, `${createHash('sha1').update(workspace).digest('hex')}.json`)
}

async function loadState(stateDir, workspace) {
  try {
    const raw = JSON.parse(await fs.readFile(stateFileFor(stateDir, workspace), 'utf8'))
    if (raw && typeof raw === 'object') {
      return {
        statuses: raw.statuses && typeof raw.statuses === 'object' ? { ...raw.statuses } : {},
        customTasks: Array.isArray(raw.customTasks) ? raw.customTasks.filter((t) => t && t.id && t.title) : [],
      }
    }
  } catch {
    // Missing or malformed state starts empty.
  }
  return { statuses: {}, customTasks: [] }
}

async function saveState(stateDir, workspace, state) {
  await fs.mkdir(stateDir, { recursive: true })
  const file = stateFileFor(stateDir, workspace)
  const tmp = `${file}.${process.pid}.tmp`
  await fs.writeFile(tmp, `${JSON.stringify({ version: 1, workspace, ...state }, null, 2)}\n`, 'utf8')
  await fs.rename(tmp, file)
}

async function exists(p) {
  try {
    await fs.access(p)
    return true
  } catch {
    return false
  }
}

async function readProject(dirAbs, workspace) {
  const rel = path.relative(workspace, dirAbs).split(path.sep).join('/')
  const auditPath = path.join(dirAbs, 'audit-data.json')
  const planPath = path.join(dirAbs, 'ACTION-PLAN.md')
  const reportPath = path.join(dirAbs, 'FULL-AUDIT-REPORT.md')
  let data = null
  let auditTime = null
  try {
    const stat = await fs.stat(auditPath)
    data = JSON.parse(await fs.readFile(auditPath, 'utf8'))
    auditTime = stat.mtime.toISOString()
  } catch {
    data = null
  }
  let actionPlan = ''
  try {
    actionPlan = await fs.readFile(planPath, 'utf8')
  } catch {
    actionPlan = ''
  }
  const hasReport = await exists(reportPath)
  const hasFindings = await exists(path.join(dirAbs, 'findings'))
  const hasFixKit = await exists(path.join(dirAbs, 'fixes'))
  if (!data && !actionPlan && !hasReport && !hasFindings) return null

  const summary = data?.summary && typeof data.summary === 'object' ? data.summary : {}
  const meta = data?.meta && typeof data.meta === 'object' ? data.meta : {}
  const categories = []
  const findings = []
  const categoriesRaw = Array.isArray(data?.categories) ? data.categories : []
  for (const category of categoriesRaw) {
    if (!category || typeof category !== 'object') continue
    const catFindings = Array.isArray(category.findings) ? category.findings : []
    categories.push({
      name: String(category.name ?? '未分类'),
      score: typeof category.score === 'number' ? category.score : null,
      weight: typeof category.weight === 'number' ? category.weight : null,
      findingCount: catFindings.length,
    })
    for (const finding of catFindings) {
      if (!finding || typeof finding !== 'object') continue
      findings.push({
        title: String(finding.title ?? '未命名问题'),
        severity: normalizeSeverity(finding.severity),
        description: String(finding.description ?? ''),
        recommendation: String(finding.recommendation ?? ''),
        category: String(category.name ?? ''),
      })
    }
  }
  if (findings.length === 0 && Array.isArray(data?.issues)) {
    for (const issue of data.issues) {
      if (!issue || typeof issue !== 'object') continue
      findings.push({
        title: String(issue.title ?? issue.message ?? '未命名问题'),
        severity: normalizeSeverity(issue.severity),
        description: String(issue.description ?? ''),
        recommendation: String(issue.recommendation ?? ''),
        category: String(issue.category ?? ''),
      })
    }
  }
  const severityCounts = { Critical: 0, High: 0, Medium: 0, Low: 0 }
  for (const finding of findings) severityCounts[finding.severity] += 1

  const projectId = hashId(rel)
  const name = path.basename(dirAbs).replace(/-audit$/, '')
  const project = {
    id: projectId,
    name,
    dir: rel,
    dirAbs,
    canonicalUrl: String(meta.canonical_url ?? ''),
    healthScore: typeof summary.health_score === 'number' ? summary.health_score : null,
    businessType: String(summary.business_type ?? ''),
    pagesCrawled: typeof meta.pages_crawled === 'number' ? meta.pages_crawled : null,
    auditTime,
    categories,
    severityCounts,
    findings: findings.slice(0, 50),
    topFindings: Array.isArray(summary.top_findings) ? summary.top_findings.slice(0, 10) : [],
    quickWins: Array.isArray(summary.quick_wins) ? summary.quick_wins.map(String).slice(0, 20) : [],
    files: {
      report: hasReport,
      plan: Boolean(actionPlan),
      auditData: Boolean(data),
      findingsDir: hasFindings,
      fixesDir: hasFixKit,
    },
    partial: !data,
  }

  const tasks = []
  const seen = new Set()
  const addTask = (task) => {
    const key = task.title.trim().toLowerCase()
    if (!key || seen.has(key)) return
    seen.add(key)
    tasks.push({
      id: `derived:${hashId(rel, task.origin, task.title)}`,
      projectId,
      projectName: name,
      origin: task.origin,
      title: task.title,
      severity: task.severity ?? null,
      category: task.category ?? '',
      detail: task.detail ?? '',
      recommendation: task.recommendation ?? '',
      defaultStatus: task.defaultStatus ?? 'pending',
    })
  }
  for (const win of project.quickWins) {
    addTask({ origin: 'quick-win', title: win, category: 'Quick Win' })
  }
  for (const finding of findings) {
    addTask({
      origin: 'finding',
      title: finding.title,
      severity: finding.severity,
      category: finding.category,
      detail: finding.description,
      recommendation: finding.recommendation,
    })
  }
  const checkbox = /^\s*[-*]\s+\[([ xX])\]\s+(.+?)\s*$/
  for (const line of actionPlan.split(/\r?\n/)) {
    const match = line.match(checkbox)
    if (!match) continue
    addTask({
      origin: 'plan',
      title: match[2].replace(/[*_`]/g, '').trim(),
      category: 'ACTION-PLAN',
      defaultStatus: match[1].toLowerCase() === 'x' ? 'done' : 'pending',
    })
  }
  return { project, tasks }
}

/** Scan a workspace for claude-seo audit directories. */
export async function scanWorkspace(workspace) {
  const projects = []
  const tasks = []
  async function walk(dir, depth) {
    if (depth > 4) return
    let entries
    try {
      entries = await fs.readdir(dir, { withFileTypes: true })
    } catch {
      return
    }
    for (const entry of entries) {
      if (!entry.isDirectory() || SKIP_DIRS.has(entry.name)) continue
      const full = path.join(dir, entry.name)
      if (entry.name.endsWith('-audit')) {
        const found = await readProject(full, workspace)
        if (found) {
          projects.push(found.project)
          tasks.push(...found.tasks)
          continue
        }
      }
      await walk(full, depth + 1)
    }
  }
  await walk(workspace, 0)
  projects.sort((a, b) => a.name.localeCompare(b.name))
  return { projects, tasks }
}

/** Build the board snapshot for one workspace. */
export async function buildBoard(workspace, stateDir) {
  const state = await loadState(stateDir, workspace)
  const { projects, tasks: derived } = await scanWorkspace(workspace)
  const tasks = derived.map((task) => ({
    ...task,
    status: VALID_STATUSES.has(state.statuses[task.id]) ? state.statuses[task.id] : task.defaultStatus,
  }))
  for (const custom of state.customTasks) {
    tasks.push({
      id: custom.id,
      projectId: null,
      projectName: '',
      origin: 'custom',
      title: custom.title,
      severity: null,
      category: '自定义',
      detail: '',
      recommendation: '',
      defaultStatus: 'pending',
      status: VALID_STATUSES.has(custom.status) ? custom.status : 'pending',
      createdAt: custom.createdAt,
    })
  }
  return {
    workspace,
    generatedAt: new Date().toISOString(),
    projects,
    tasks,
  }
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0
    const chunks = []
    req.on('data', (chunk) => {
      size += chunk.length
      if (size > MAX_BODY_BYTES) {
        reject(new Error('request body too large'))
        req.destroy()
        return
      }
      chunks.push(chunk)
    })
    req.on('end', () => {
      try {
        resolve(chunks.length === 0 ? {} : JSON.parse(Buffer.concat(chunks).toString('utf8')))
      } catch {
        reject(new Error('invalid JSON body'))
      }
    })
    req.on('error', reject)
  })
}

function sendJson(res, status, data) {
  const body = JSON.stringify(data)
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Length': Buffer.byteLength(body),
  })
  res.end(body)
}

function sendText(res, status, text, type = 'text/plain; charset=utf-8') {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store' })
  res.end(text)
}

/** Create the local HTTP board service. */
export function createBoardService({ stateDir = defaultStateDir(), rootDir = HERE } = {}) {
  let server = null
  let port = null
  let workspace = null

  const info = () => (server
    ? { running: true, url: `http://127.0.0.1:${port}/`, port, workspace }
    : { running: false, url: null, port: null, workspace: null })

  async function handle(req, res) {
    const url = new URL(req.url ?? '/', 'http://127.0.0.1')
    if (req.method === 'GET' && url.pathname === '/') {
      try {
        const html = await fs.readFile(path.join(rootDir, 'board.html'), 'utf8')
        sendText(res, 200, html, 'text/html; charset=utf-8')
      } catch {
        sendText(res, 500, 'board.html is missing')
      }
      return
    }
    if (req.method === 'GET' && url.pathname === '/api/status') {
      sendJson(res, 200, { ok: true, ...(await buildBoard(workspace, stateDir)) })
      return
    }
    if (req.method === 'POST' && url.pathname === '/api/tasks') {
      let body
      try {
        body = await readBody(req)
      } catch (error) {
        sendJson(res, 400, { ok: false, error: error.message })
        return
      }
      const state = await loadState(stateDir, workspace)
      const action = body?.action
      if (action === 'add') {
        const title = typeof body.title === 'string' ? body.title.trim().slice(0, 300) : ''
        if (!title) {
          sendJson(res, 400, { ok: false, error: 'title is required' })
          return
        }
        state.customTasks.push({
          id: `custom:${hashId(String(Date.now()), title, String(Math.random()))}`,
          title,
          status: VALID_STATUSES.has(body.status) ? body.status : 'pending',
          createdAt: new Date().toISOString(),
        })
        await saveState(stateDir, workspace, state)
        sendJson(res, 200, { ok: true, ...(await buildBoard(workspace, stateDir)) })
        return
      }
      if (action === 'set-status') {
        const id = typeof body.id === 'string' ? body.id : ''
        const status = typeof body.status === 'string' ? body.status : ''
        if (!id || !VALID_STATUSES.has(status)) {
          sendJson(res, 400, { ok: false, error: 'valid id and status are required' })
          return
        }
        const custom = state.customTasks.find((task) => task.id === id)
        if (custom) custom.status = status
        else state.statuses[id] = status
        await saveState(stateDir, workspace, state)
        sendJson(res, 200, { ok: true, ...(await buildBoard(workspace, stateDir)) })
        return
      }
      if (action === 'delete') {
        const id = typeof body.id === 'string' ? body.id : ''
        const index = state.customTasks.findIndex((task) => task.id === id)
        if (index < 0) {
          sendJson(res, 404, { ok: false, error: 'custom task not found' })
          return
        }
        state.customTasks.splice(index, 1)
        delete state.statuses[id]
        await saveState(stateDir, workspace, state)
        sendJson(res, 200, { ok: true, ...(await buildBoard(workspace, stateDir)) })
        return
      }
      sendJson(res, 400, { ok: false, error: 'unknown action' })
      return
    }
    if (req.method === 'GET' && url.pathname === '/api/report') {
      const projectId = url.searchParams.get('project') ?? ''
      const file = url.searchParams.get('file') ?? ''
      if (!REPORT_FILES.has(file)) {
        sendText(res, 400, 'file is not allowed')
        return
      }
      const { projects } = await scanWorkspace(workspace)
      const project = projects.find((item) => item.id === projectId)
      if (!project) {
        sendText(res, 404, 'project not found')
        return
      }
      try {
        const text = await fs.readFile(path.join(project.dirAbs, file), 'utf8')
        sendText(res, 200, text)
      } catch {
        sendText(res, 404, 'report file not found')
      }
      return
    }
    sendJson(res, 404, { ok: false, error: 'not found' })
  }

  async function start(targetWorkspace) {
    const target = path.resolve(String(targetWorkspace ?? ''))
    let stat
    try {
      stat = await fs.stat(target)
    } catch {
      throw new Error(`workspace not found: ${target}`)
    }
    if (!stat.isDirectory()) throw new Error(`workspace is not a directory: ${target}`)
    if (server) {
      if (workspace === target) return info()
      await stop()
    }
    await fs.mkdir(stateDir, { recursive: true })
    const next = http.createServer((req, res) => {
      handle(req, res).catch((error) => {
        sendJson(res, 500, { ok: false, error: error?.message || String(error) })
      })
    })
    await new Promise((resolve, reject) => {
      next.once('error', reject)
      next.listen(0, '127.0.0.1', resolve)
    })
    const address = next.address()
    server = next
    port = typeof address === 'object' && address ? address.port : null
    workspace = target
    return info()
  }

  async function stop() {
    if (!server) return
    const current = server
    server = null
    port = null
    workspace = null
    await new Promise((resolve) => current.close(() => resolve()))
  }

  return { start, stop, info }
}

function resolveWorkspace(ctx, agent) {
  try {
    const wd = ctx?.workingDirectory ?? (typeof ctx?.get === 'function' ? ctx.get('workingDirectory') : undefined)
    const dir = wd?.get?.(agent?.session)
    if (typeof dir === 'string' && dir.trim()) return dir
  } catch {
    // Fall through to the remaining candidates.
  }
  if (typeof agent?.workingDirectory === 'function') {
    try {
      const dir = agent.workingDirectory()
      if (typeof dir === 'string' && dir.trim()) return dir
    } catch {
      // Ignore and fall through.
    }
  }
  if (typeof agent?.cwd === 'string' && agent.cwd.trim()) return agent.cwd
  return process.cwd()
}

function openBrowser(url) {
  if (process.env.CLAUDE_SEO_BOARD_NO_OPEN === '1') return
  try {
    let command
    let args
    if (process.platform === 'darwin') {
      command = 'open'
      args = [url]
    } else if (process.platform === 'win32') {
      command = 'cmd'
      args = ['/c', 'start', '', url]
    } else {
      command = 'xdg-open'
      args = [url]
    }
    const child = spawn(command, args, { detached: true, stdio: 'ignore' })
    child.on('error', () => {})
    child.unref()
  } catch {
    // Opening the browser is best-effort; the command still prints the URL.
  }
}

/** Create the `/seo-board` command definition for a board service. */
export function createBoardCommand({ ctx, board }) {
  return {
    name: 'seo-board',
    description: 'Open or close the workspace claude-seo SEO audit board',
    input: { hint: 'on|off|open|status [workspace]' },
    async handler({ agent, rawInput }) {
      const parts = String(rawInput ?? '').trim().split(/\s+/).filter(Boolean)
      const sub = (parts.shift() || 'status').toLowerCase()
      try {
        if (sub === 'status') {
          const current = board.info()
          if (!current.running) {
            return { kind: 'success', text: 'SEO 看板服务未启动。使用 /seo-board on 启动。' }
          }
          return {
            kind: 'success',
            text: `SEO 看板运行中：${current.url}\n工作区：${current.workspace}`,
          }
        }
        if (sub === 'off' || sub === 'stop' || sub === 'close') {
          const wasRunning = board.info().running
          await board.stop()
          return { kind: 'success', text: wasRunning ? 'SEO 看板服务已关闭。' : 'SEO 看板服务本来就未启动。' }
        }
        if (sub === 'on' || sub === 'start' || sub === 'open') {
          let ws = parts.length > 0 ? path.resolve(parts.join(' ')) : resolveWorkspace(ctx, agent)
          const info = await board.start(ws)
          if (sub !== 'status') openBrowser(info.url)
          return {
            kind: 'success',
            text: `SEO 看板已启动：${info.url}\n工作区：${info.workspace}\n（/seo-board off 可关闭；新审计仍用 /seo audit <url> 发起）`,
          }
        }
        return { kind: 'error', text: '用法：/seo-board on|off|open|status [工作区路径]' }
      } catch (error) {
        return { kind: 'error', text: `SEO 看板命令失败：${error?.message || error}` }
      }
    },
  }
}
