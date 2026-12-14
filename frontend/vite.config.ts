import react from '@vitejs/plugin-react'
import { resolve } from 'node:path'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const rootEnv = loadEnv(mode, resolve(process.cwd(), '..'), 'GATEWAY_PORT')
  const apiProxyTarget =
    env.VITE_API_PROXY_TARGET ||
    `http://localhost:${rootEnv.GATEWAY_PORT || '8085'}`

  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api/users': {
          target:
            env.VITE_USER_API_PROXY_TARGET ||
            apiProxyTarget,
          changeOrigin: true,
          ...(env.VITE_USER_API_PROXY_TARGET
            ? {
                rewrite: (path: string) =>
                  path.replace(/^\/api\/users/, ''),
              }
            : {}),
        },
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
