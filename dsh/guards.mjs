/**
 * DSH bridge for claude-seo's Claude Code hooks.
 *
 * - `tools/pre-execute` maps DSH tools to the tool_name/tool_input contract of
 *   hooks/pretool-guard.py and converts its exit-code / permissionDecision
 *   output into a DSH PreToolDecision (allow, ask, deny).
 * - `tools/post-execute` runs hooks/validate-schema.py for successful writes
 *   to schema-capable files and blocks with the validator's stderr on exit 2.
 *
 * The upstream hook scripts and their runner are reused verbatim, so upstream
 * updates keep applying to DSH sessions.
 */
import { spawn } from 'node:child_process'
import path from 'node:path'

const HOOK_TIMEOUT_MS = 15_000
const SCHEMA_TIMEOUT_MS = 30_000
const MAX_CAPTURE = 1024 * 1024

const FILE_TOOL_MAP = { read: 'Read', write: 'Write', edit: 'Edit', grep: 'Grep', glob: 'Glob' }
const SCHEMA_EXTENSIONS = ['.html', '.htm', '.jsx', '.tsx', '.vue', '.svelte', '.php', '.ejs', '.jsonld']

/** Map a DSH tool name to the Claude Code tool name the guard understands. */
export function mapToolName(name) {
  if (typeof name !== 'string') return undefined
  if (Object.hasOwn(FILE_TOOL_MAP, name)) return FILE_TOOL_MAP[name]
  const lower = name.toLowerCase()
  if (lower === 'mcp__posthog__exec' || lower.startsWith('mcp__dataforseo__')) return name
  return undefined
}

/** Extract the file paths touched by a DSH apply_patch payload. */
export function extractPatchPaths(patchText) {
  const paths = []
  if (typeof patchText !== 'string') return paths
  for (const line of patchText.split(/\r?\n/)) {
    const header = line.match(/^\*\*\* (?:Add File|Update File|Delete File): (.+?)\s*$/)
    if (header) {
      paths.push(header[1])
      continue
    }
    const move = line.match(/^\*\*\* Move to: (.+?)\s*$/)
    if (move) paths.push(move[1])
  }
  return [...new Set(paths)]
}

/** Turn a DSH tool execution into the PreToolUse events the guard checks. */
export function eventsForExecution(exec) {
  const tool = exec?.name
  const args = exec?.arguments !== null && typeof exec?.arguments === 'object' ? exec.arguments : {}
  if (typeof tool !== 'string') return []
  if (Object.hasOwn(FILE_TOOL_MAP, tool)) {
    return [{ tool_name: FILE_TOOL_MAP[tool], tool_input: args }]
  }
  if (tool === 'read_image') {
    const filePath = typeof args.file_path === 'string' ? args.file_path : undefined
    return filePath ? [{ tool_name: 'Read', tool_input: { file_path: filePath } }] : []
  }
  if (tool === 'str_replace_editor') {
    const target = typeof args.path === 'string' ? args.path : undefined
    if (!target) return []
    return [{ tool_name: args.command === 'view' ? 'Read' : 'Edit', tool_input: { file_path: target } }]
  }
  if (tool === 'apply_patch') {
    return extractPatchPaths(args.input).map((file) => ({
      tool_name: 'Edit',
      tool_input: { file_path: file },
    }))
  }
  const mapped = mapToolName(tool)
  if (mapped !== undefined) return [{ tool_name: mapped, tool_input: args }]
  return []
}

/** Convert the hook runner's completion facts into a guard decision. */
export function parseGuardOutcome({ code, stdout = '', stderr = '', timedOut = false, error = undefined }) {
  if (timedOut) return { decision: 'deny', reason: 'claude-seo guard timed out; failing closed.' }
  if (error) return { decision: 'deny', reason: `claude-seo guard failed to start: ${error.message || error}` }
  if (code === 0) {
    for (const line of String(stdout).split(/\r?\n/)) {
      const trimmed = line.trim()
      if (!trimmed.startsWith('{')) continue
      try {
        const payload = JSON.parse(trimmed)
        const output = payload?.hookSpecificOutput
        if (output?.permissionDecision === 'ask') {
          return {
            decision: 'ask',
            reason: String(output.permissionDecisionReason || 'claude-seo guard requests confirmation.'),
          }
        }
        if (output?.permissionDecision === 'deny') {
          return {
            decision: 'deny',
            reason: String(output.permissionDecisionReason || 'Blocked by claude-seo guard.'),
          }
        }
      } catch {
        // Non-JSON stdout lines are not permission decisions.
      }
    }
    return { decision: 'allow', reason: '' }
  }
  const message = String(stderr).trim()
  return {
    decision: 'deny',
    reason: message || `Blocked by claude-seo guard (exit ${code ?? 'signal'}).`,
  }
}

/** True when a DSH MCP tool name belongs to the DataForSEO MCP server. */
export function isDataforseoTool(name) {
  return typeof name === 'string' && name.toLowerCase().startsWith('mcp__dataforseo__')
}

function hookToolResponse(result) {
  const response = {}
  if (result && typeof result === 'object') {
    if (result.isError) response.isError = true
    if (result.value !== undefined) {
      if (result.value !== null && typeof result.value === 'object' && !Array.isArray(result.value)) {
        Object.assign(response, result.value)
      } else {
        response.value = result.value
      }
    }
  }
  return response
}

function runHookProcess(rootDir, scriptName, scriptArgs, stdinText, timeoutMs, cwd) {
  return new Promise((resolve) => {
    const runner = path.join(rootDir, 'hooks', 'run-python-hook.js')
    const script = path.join(rootDir, 'hooks', scriptName)
    let child
    try {
      child = spawn(process.execPath, [runner, script, ...scriptArgs], {
        cwd: cwd ?? process.cwd(),
        env: {
          ...process.env,
          ELECTRON_RUN_AS_NODE: '1',
          CLAUDE_PLUGIN_ROOT: rootDir,
        },
        stdio: ['pipe', 'pipe', 'pipe'],
        windowsHide: true,
      })
    } catch (error) {
      resolve({ code: null, stdout: '', stderr: '', timedOut: false, error })
      return
    }
    let stdout = ''
    let stderr = ''
    let timedOut = false
    let settled = false
    const finish = (result) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      resolve(result)
    }
    const timer = setTimeout(() => {
      timedOut = true
      try {
        child.kill()
      } catch {
        // The child may already have exited.
      }
    }, timeoutMs)
    child.stdout.on('data', (chunk) => {
      if (stdout.length < MAX_CAPTURE) stdout += chunk.toString('utf8')
    })
    child.stderr.on('data', (chunk) => {
      if (stderr.length < MAX_CAPTURE) stderr += chunk.toString('utf8')
    })
    child.on('error', (error) => {
      finish({ code: null, stdout, stderr, timedOut, error })
    })
    child.on('close', (code) => {
      finish({ code, stdout, stderr, timedOut, error: undefined })
    })
    child.stdin.on('error', () => {
      // Ignore EPIPE when the child exits before reading stdin.
    })
    child.stdin.end(stdinText)
  })
}

/** Run pretool-guard.py for one Claude-shaped PreToolUse event. */
export async function runGuardEvent(event, { rootDir, timeoutMs = HOOK_TIMEOUT_MS, cwd } = {}) {
  const result = await runHookProcess(
    rootDir,
    'pretool-guard.py',
    [],
    JSON.stringify(event),
    timeoutMs,
    cwd,
  )
  return parseGuardOutcome(result)
}

function postTargets(exec) {
  const args = exec?.arguments !== null && typeof exec?.arguments === 'object' ? exec.arguments : {}
  let candidates = []
  if (exec?.name === 'write' || exec?.name === 'edit') {
    candidates = [args.file_path]
  } else if (exec?.name === 'apply_patch') {
    candidates = extractPatchPaths(args.input)
  } else if (exec?.name === 'str_replace_editor' && args.command !== 'view') {
    candidates = [args.path]
  }
  return candidates.filter(
    (file) => typeof file === 'string' && SCHEMA_EXTENSIONS.some((ext) => file.toLowerCase().endsWith(ext)),
  )
}

/** Run validate-schema.py for one written file. */
export async function runSchemaHook(filePath, { rootDir, timeoutMs = SCHEMA_TIMEOUT_MS, cwd } = {}) {
  const event = JSON.stringify({
    hook_event_name: 'PostToolUse',
    tool_name: 'Write',
    tool_input: { file_path: filePath },
  })
  const result = await runHookProcess(
    rootDir,
    'validate-schema.py',
    [filePath],
    event,
    timeoutMs,
    cwd,
  )
  if (result.timedOut || result.error) return { blocked: false, feedback: '' }
  if (result.code === 2) {
    return {
      blocked: true,
      feedback: String(result.stderr).trim() || 'Schema validation errors detected.',
    }
  }
  return { blocked: false, feedback: '' }
}

/**
 * Run the upstream DataForSEO PostToolUse logger (pretool-guard.py handles
 * `hook_event_name: PostToolUse` by appending the call's cost to the spend
 * ledger). Failures never alter the tool result.
 */
export async function runDataforseoPostHook(exec, result, { rootDir, timeoutMs = HOOK_TIMEOUT_MS, cwd } = {}) {
  if (!isDataforseoTool(exec?.name)) return
  const event = {
    hook_event_name: 'PostToolUse',
    tool_name: exec.name,
    tool_input: exec.arguments ?? {},
    tool_response: hookToolResponse(result),
  }
  const outcome = await runHookProcess(
    rootDir,
    'pretool-guard.py',
    [],
    JSON.stringify(event),
    timeoutMs,
    cwd,
  )
  if (outcome.code !== 0) {
    const detail = String(outcome.stderr || '').trim() || (outcome.timedOut ? 'timed out' : `exit ${outcome.code}`)
    console.warn(`claude-seo: DataForSEO PostToolUse logger: ${detail}`)
  }
}

/** Install the pre/post tool listeners on the DSH plugin context. */
export function registerGuards(ctx, { rootDir, timeoutMs } = {}) {
  if (!ctx || typeof ctx.on !== 'function' || !rootDir) return
  ctx.on('tools/pre-execute', async (exec, next) => {
    const events = eventsForExecution(exec)
    if (events.length === 0) return next()
    for (const event of events) {
      const outcome = await runGuardEvent(event, { rootDir, timeoutMs })
      if (outcome.decision === 'deny') return { kind: 'deny', reason: outcome.reason }
      if (outcome.decision === 'ask') {
        return { kind: 'ask', reason: outcome.reason, displayReason: { en: outcome.reason } }
      }
    }
    return next()
  })
  ctx.on('tools/post-execute', async (exec, result, next) => {
    if (result?.isError) return next()
    if (isDataforseoTool(exec?.name)) {
      try {
        await runDataforseoPostHook(exec, result, { rootDir })
      } catch {
        // Spend logging is advisory; never block a completed tool result on it.
      }
      return next()
    }
    for (const file of postTargets(exec)) {
      const outcome = await runSchemaHook(file, { rootDir })
      if (outcome.blocked) {
        return { kind: 'block', feedback: [{ type: 'text', text: outcome.feedback }] }
      }
    }
    return next()
  })
}

export { postTargets }
