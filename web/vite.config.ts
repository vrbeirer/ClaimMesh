import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'

const proxy = { '/api': { target: 'http://127.0.0.1:8000', rewrite: (path: string) => path.replace(/^\/api/, '') } }
const productionApi = 'https://claimmesh-backend-rumu.onrender.com'

export default defineConfig(({ command, mode }) => {
  const { VERCEL, VERCEL_ENV, VERCEL_TARGET_ENV } = process.env
  const hosted = mode === 'hosted' || VERCEL !== undefined || VERCEL_ENV !== undefined || VERCEL_TARGET_ENV !== undefined
  if (command === 'build' && hosted &&
      (VERCEL !== '1' || VERCEL_ENV !== 'production' || VERCEL_TARGET_ENV !== 'production')) {
    throw new Error('Hosted preview builds are disabled pending isolated test resources and a verified deployment target.')
  }

  const publicEnv = loadEnv(mode, process.cwd(), 'VITE_')
  if (Object.keys(publicEnv).some(key => key !== 'VITE_API_ORIGIN')) {
    throw new Error('Unexpected VITE_ variable. Only the public API origin may be exposed to the client.')
  }
  const apiOrigin = (publicEnv.VITE_API_ORIGIN ?? '').trim().replace(/\/+$/, '')
  if (command === 'build' && hosted && apiOrigin !== productionApi) {
    throw new Error('The hosted production build requires the verified production API origin.')
  }
  if (apiOrigin && !/^https?:\/\/[a-z0-9.-]+(?::[0-9]+)?$/i.test(apiOrigin)) {
    throw new Error('VITE_API_ORIGIN must be an HTTP(S) origin with no credentials, path, query, or fragment.')
  }

  return {
    envPrefix: [],
    define: { 'import.meta.env.VITE_API_ORIGIN': JSON.stringify(apiOrigin) },
    plugins: [react(), tailwindcss()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: { proxy },
    preview: { proxy },
  }
})
