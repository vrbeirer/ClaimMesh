import assert from 'node:assert/strict'
import { test } from 'node:test'
import { loadConfigFromFile } from 'vite'

const productionApi = 'https://claimmesh-backend-rumu.onrender.com'
const production = { VERCEL: '1', VERCEL_ENV: 'production', VERCEL_TARGET_ENV: 'production' }
const configEnv = { command: 'build', mode: 'hosted', isPreview: false, isSsrBuild: false }

async function buildConfig(overrides) {
  const keys = [...new Set([...Object.keys(production), 'VITE_API_ORIGIN', ...Object.keys(overrides)])]
  const original = Object.fromEntries(keys.map(key => [key, process.env[key]]))
  try {
    for (const key of keys) {
      if (overrides[key] === undefined) delete process.env[key]
      else process.env[key] = overrides[key]
    }
    return await loadConfigFromFile(configEnv)
  } finally {
    for (const key of keys) {
      if (original[key] === undefined) delete process.env[key]
      else process.env[key] = original[key]
    }
  }
}

test('hosted builds fail closed with missing identity or preview configuration', async () => {
  await assert.rejects(buildConfig({}), /preview builds are disabled/)
  await assert.rejects(buildConfig({ ...production, VERCEL_ENV: 'preview', VERCEL_TARGET_ENV: 'preview' }),
    /preview builds are disabled/)
  await assert.rejects(buildConfig({ ...production, VERCEL_ENV: 'preview', VERCEL_TARGET_ENV: 'preview', VITE_API_ORIGIN: productionApi }),
    /preview builds are disabled/)
  await assert.rejects(buildConfig({ ...production, VERCEL_TARGET_ENV: 'staging', VITE_API_ORIGIN: productionApi }),
    /preview builds are disabled/)
})

test('production permits only its API origin and rejects accidental VITE_ secrets', async () => {
  await assert.rejects(buildConfig(production), /requires the verified production API origin/)
  await assert.rejects(buildConfig({ ...production, VITE_API_ORIGIN: productionApi, VITE_TAVILY_API_KEY: 'synthetic' }),
    /Unexpected VITE_ variable/)
  const { config } = await buildConfig({ ...production, VITE_API_ORIGIN: productionApi, GROQ_API_KEY: 'synthetic' })
  assert.deepEqual(config.envPrefix, [])
  assert.deepEqual(config.define, { 'import.meta.env.VITE_API_ORIGIN': JSON.stringify(productionApi) })
})
