import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')

  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api/users': {
          target:
            env.VITE_USER_API_PROXY_TARGET ||
            env.VITE_API_PROXY_TARGET ||
            'http://localhost:8080',
          changeOrigin: true,
          ...(env.VITE_USER_API_PROXY_TARGET
            ? {
                rewrite: (path: string) =>
                  path.replace(/^\/api\/users/, ''),
              }
            : {}),
        },
        '/api': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8080',
          changeOrigin: true,
        },
      },
    },
  }
})
