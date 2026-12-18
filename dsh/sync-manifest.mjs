#!/usr/bin/env node
/**
 * Keep package.json's version aligned with .claude-plugin/plugin.json.
 *
 * Usage: node dsh/sync-manifest.mjs [rootDir]
 */
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const root = path.resolve(process.argv[2] ?? path.join(here, '..'))
const claudePath = path.join(root, '.claude-plugin', 'plugin.json')
const pkgPath = path.join(root, 'package.json')

const claude = JSON.parse(await readFile(claudePath, 'utf8'))
const pkg = JSON.parse(await readFile(pkgPath, 'utf8'))

if (typeof claude.version !== 'string' || !claude.version) {
  console.error(`No version found in ${claudePath}`)
  process.exit(1)
}

if (pkg.version !== claude.version) {
  pkg.version = claude.version
  await writeFile(pkgPath, `${JSON.stringify(pkg, null, 2)}\n`, 'utf8')
  console.log(`package.json version -> ${pkg.version}`)
} else {
  console.log(`package.json version already in sync (${pkg.version})`)
}
