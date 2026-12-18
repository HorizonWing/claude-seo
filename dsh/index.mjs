/**
 * DeepSeek Harness bundle entry for claude-seo.
 *
 * Registers all skills under ../skills plus the extension-only skills under
 * ../extensions/<ext>/skills as a DSH skill provider, exports CLAUDE_PLUGIN_ROOT
 * for the bundled launcher scripts, and installs the DSH guards that bridge
 * to the existing Claude Code hook scripts.
 *
 * Every skill body is served with a short DSH preamble prepended at load
 * time, so upstream updates to skills/*.md never need DSH-specific edits.
 */
import { readFile, readdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parse as parseYaml } from 'yaml'
import { registerGuards } from './guards.mjs'
import { createBoardCommand, createBoardService } from './board-service.mjs'

export const name = 'claude-seo'
export const inject = ['skills']

const PROVIDER = 'claude-seo'
const SKILL_RANK = 600
const NAME_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
const LEGACY_INVOCATION_KEYS = ['disableModelInvocation', 'modelInvocable', 'userInvocable']
const PACKAGE_ROOT = path.resolve(fileURLToPath(new URL('..', import.meta.url)))

function preambleFor(rootDir) {
  return [
    '<dsh-adaptation>',
    'You are running under DeepSeek Harness (DSH).',
    '- 语言：除非用户明确要求其他语言，所有面向用户的回复和交付文档一律使用简体中文，包括聊天总结、FULL-AUDIT-REPORT.md、ACTION-PLAN.md、FIX-LOG.md、fix-kit 说明、报告正文/结论/建议。技能或参考模板里的英文栏目标题、表头和套话也要译成中文；JSON 键名、枚举值（如 severity 的 Critical/High/Medium/Low/Info、status、type、dimension）、URL、代码、命令和工具名保持英文，不要改动机器可读字段。',
    '- DSH tool names are lowercase: read, write, edit, bash, glob, grep. Treat Claude Code names in this text (Read, Write, Edit, Bash, Glob, Grep) as the same tools.',
    `- In bash, \${CLAUDE_PLUGIN_ROOT} is exported and points at ${rootDir}; run bundled tools exactly as written.`,
    `- Shared reference files: when a relative \`references/<file>\` is not in this skill's base directory, read it from ${rootDir}/skills/seo/references/<file> (search under ${rootDir}/skills if it is still missing).`,
    '- A `/seo ...` or `/seo-<name>` token in the user message loaded this skill; the rest of that message supplies the command and URL. Where this text says `$ARGUMENTS`, read that remainder.',
    `- For specialist delegation, call DSH's \`subagent\` tool (or \`workflow\`) and give the child the role instructions from ${rootDir}/agents/<name>.md. DSH does not auto-load Claude Code subagent definitions. Start independent specialists in the same assistant message so they run in parallel, and respect DSH's subagent depth/active limits.`,
    `- Optional MCP extension templates live in ${rootDir}/dsh/mcp/; DSH exposes MCP tools as \`mcp__<serverName>__<tool>\` (match a skill's shorthand such as \`firecrawl_map\` to the corresponding MCP tool name). Ignore extension install.sh/install.ps1 steps that target ~/.claude — this DSH bundle already serves the extension skills.`,
    '- Claude-specific wording (Agent tool, hook paths, plugin manifests) is compatibility text; the rules above win.',
    '</dsh-adaptation>',
    '',
  ].join('\n')
}

function parseFrontmatter(raw) {
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/)
  if (!match) return undefined
  let data
  try {
    data = parseYaml(match[1])
  } catch {
    return undefined
  }
  if (typeof data !== 'object' || data === null || Array.isArray(data)) return undefined
  return { data, body: raw.slice(match[0].length).trim() }
}

function boolField(data, key) {
  if (!Object.hasOwn(data, key)) return undefined
  const value = data[key]
  if (typeof value === 'boolean') return value
  if (value === 1 || value === '1') return true
  if (value === 0 || value === '0') return false
  if (typeof value === 'string') {
    switch (value.toLowerCase()) {
      case 'true':
      case 'yes':
      case 'on':
        return true
      case 'false':
      case 'no':
      case 'off':
        return false
      default:
        break
    }
  }
  throw new TypeError(`frontmatter field "${key}" must be a boolean`)
}

function parseSkillFile(raw) {
  const parsed = parseFrontmatter(raw)
  if (!parsed) return undefined
  const { data, body } = parsed
  if (typeof data.name !== 'string' || !NAME_RE.test(data.name)) return undefined
  if (typeof data.description !== 'string' || data.description.length === 0) return undefined
  if (LEGACY_INVOCATION_KEYS.some((key) => Object.hasOwn(data, key))) return undefined
  let invocation
  try {
    invocation = {
      modelInvocable: boolField(data, 'disable-model-invocation') !== true,
      userInvocable: boolField(data, 'user-invocable') !== false,
    }
  } catch {
    return undefined
  }
  const metadata = data.metadata
  return {
    name: data.name,
    description: data.description,
    ...(typeof data.whenToUse === 'string' && data.whenToUse.length > 0 ? { whenToUse: data.whenToUse } : {}),
    invocation,
    ...(typeof metadata === 'object' && metadata !== null && !Array.isArray(metadata) ? { metadata } : {}),
    body,
  }
}

/** Discover the skill bundles under `<rootDir>/skills` in name order. */
export async function discoverSkills(skillsDir) {
  const out = []
  let entries
  try {
    entries = await readdir(skillsDir, { withFileTypes: true })
  } catch {
    return out
  }
  for (const entry of entries) {
    if (!entry.isDirectory()) continue
    const dir = path.join(skillsDir, entry.name)
    const file = path.join(dir, 'SKILL.md')
    let raw
    try {
      raw = await readFile(file, 'utf8')
    } catch {
      continue
    }
    const parsed = parseSkillFile(raw)
    if (!parsed) continue
    out.push({ ...parsed, dir, file })
  }
  out.sort((a, b) => a.name.localeCompare(b.name))
  return out
}

/**
 * Discover extension-only skills under `<extensionsDir>/<ext>/skills/<name>/SKILL.md`.
 * Skills already present in `seen` (normally the top-level skills/) are skipped,
 * so mirrored extension copies never duplicate or shadow the top-level skill.
 */
export async function discoverExtensionSkills(extensionsDir, seen = new Set()) {
  const out = []
  let extensions
  try {
    extensions = await readdir(extensionsDir, { withFileTypes: true })
  } catch {
    return out
  }
  extensions.sort((a, b) => a.name.localeCompare(b.name))
  for (const extension of extensions) {
    if (!extension.isDirectory()) continue
    const skillsDir = path.join(extensionsDir, extension.name, 'skills')
    let entries
    try {
      entries = await readdir(skillsDir, { withFileTypes: true })
    } catch {
      continue
    }
    entries.sort((a, b) => a.name.localeCompare(b.name))
    for (const entry of entries) {
      if (!entry.isDirectory()) continue
      const dir = path.join(skillsDir, entry.name)
      const file = path.join(dir, 'SKILL.md')
      let raw
      try {
        raw = await readFile(file, 'utf8')
      } catch {
        continue
      }
      const parsed = parseSkillFile(raw)
      if (!parsed || seen.has(parsed.name)) continue
      seen.add(parsed.name)
      out.push({ ...parsed, dir, file })
    }
  }
  return out
}

async function discoverAllSkills(rootDir) {
  const skills = await discoverSkills(path.join(rootDir, 'skills'))
  const seen = new Set(skills.map((skill) => skill.name))
  skills.push(...await discoverExtensionSkills(path.join(rootDir, 'extensions'), seen))
  skills.sort((a, b) => a.name.localeCompare(b.name))
  return skills
}

/** Build the DSH skill provider for one claude-seo checkout. */
export function createProvider({ rootDir = PACKAGE_ROOT, preamble } = {}) {
  const skillsDir = path.join(rootDir, 'skills')
  const header = preamble ?? preambleFor(rootDir)
  return {
    name: PROVIDER,
    async list() {
      const skills = await discoverAllSkills(rootDir)
      return skills.map((skill) => ({
        name: skill.name,
        description: skill.description,
        ...(skill.whenToUse !== undefined ? { whenToUse: skill.whenToUse } : {}),
        invocation: skill.invocation,
        provider: PROVIDER,
        source: 'bundled',
        rank: SKILL_RANK,
        resourceBase: { kind: 'directory', path: skill.dir },
        locator: { file: skill.file },
        ...(skill.metadata !== undefined ? { metadata: skill.metadata } : {}),
      }))
    },
    async get(candidate) {
      const file = candidate?.locator?.file
        ?? path.join(skillsDir, String(candidate?.name ?? ''), 'SKILL.md')
      let raw
      try {
        raw = await readFile(file, 'utf8')
      } catch {
        return undefined
      }
      const parsed = parseSkillFile(raw)
      if (!parsed || parsed.name !== candidate.name) return undefined
      return {
        name: parsed.name,
        description: parsed.description,
        ...(parsed.whenToUse !== undefined ? { whenToUse: parsed.whenToUse } : {}),
        invocation: parsed.invocation,
        provider: PROVIDER,
        source: 'bundled',
        resourceBase: { kind: 'directory', path: path.dirname(file) },
        path: file,
        ...(parsed.metadata !== undefined ? { metadata: parsed.metadata } : {}),
        // Expand the plugin-root token at load time so the served body does not
        // depend on any inherited CLAUDE_PLUGIN_ROOT value (for example a stale
        // value exported for another Claude Code plugin marketplace).
        content: header + parsed.body.replaceAll('${CLAUDE_PLUGIN_ROOT}', rootDir),
      }
    },
  }
}

/** Cordis plugin entry. */
export function apply(ctx, config = {}) {
  const rootDir = config?.rootDir ?? PACKAGE_ROOT
  // Always claim CLAUDE_PLUGIN_ROOT for this DSH host: an inherited value from
  // another Claude Code installation would point the bundled launcher at the
  // wrong directory (agent role files rely on it too).
  process.env.CLAUDE_PLUGIN_ROOT = rootDir
  if (!process.env.CLAUDE_SEO_REPORT_LANG) process.env.CLAUDE_SEO_REPORT_LANG = 'zh-CN'
  const provider = createProvider({ rootDir })
  ctx.skills.registerProvider(() => provider)
  registerGuards(ctx, { rootDir })
  const board = createBoardService()
  if (typeof ctx.effect === 'function') {
    ctx.effect(() => () => {
      void board.stop()
    })
  }
  if (typeof ctx.inject === 'function') {
    ctx.inject(['commands'], (scope) => {
      scope.commands.register(createBoardCommand({ ctx, board }))
    })
  }
}
