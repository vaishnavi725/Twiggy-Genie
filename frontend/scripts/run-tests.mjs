// Runs Vitest with isolated frontend config and skips the mlly parent-directory probe
// that causes spurious EPERM errors on restricted Windows sandboxes.
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const __dirname = dirname(fileURLToPath(import.meta.url))
const vitestBin = join(__dirname, '..', 'node_modules', 'vitest', 'vitest.mjs')

const result = spawnSync(
  process.execPath,
  [vitestBin, 'run', '--config', 'vitest.config.ts'],
  {
    cwd: join(__dirname, '..'),
    stdio: 'inherit',
    env: { ...process.env, VITEST_SKIP_INSTALL_CHECKS: '1' },
  },
)

process.exit(result.status ?? 1)
