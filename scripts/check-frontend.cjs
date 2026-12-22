const { readFileSync } = require('node:fs')
const { createRequire } = require('node:module')
const { join } = require('node:path')

const cwd = process.cwd()
const read = path => JSON.parse(readFileSync(join(cwd, path), 'utf8'))
try {
  const manifest = read('package.json')
  const expected = read('package-lock.json').packages
  const installed = read('node_modules/.package-lock.json').packages
  const direct = { ...manifest.dependencies, ...manifest.devDependencies }
  for (const [name, version] of Object.entries(direct)) {
    const path = 'node_modules/' + name
    if (expected[path]?.version !== version || read(path + '/package.json').version !== version) process.exit(1)
  }
  for (const [path, value] of Object.entries(expected)) {
    if (!path || (value.optional && !installed[path])) continue
    if (installed[path]?.version !== value.version) process.exit(1)
  }
  const localRequire = createRequire(join(cwd, 'package.json'))
  localRequire('lightningcss')
  localRequire('esbuild').transformSync('let check = true')
} catch {
  process.exitCode = 1
}
