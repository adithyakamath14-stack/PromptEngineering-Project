import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // /api (the optional account endpoints) is passed on to the API, so the sign-in cookie is same-origin.
  const proxy = { '/api': loadEnv(mode, process.cwd(), 'VITE_').VITE_API_URL || 'http://127.0.0.1:8001' }
  return {
    plugins: [react()],
    // A fixed port: the API only accepts requests from the origins in FRONTEND_ORIGINS.
    server: { port: 5180, strictPort: true, proxy },
    preview: { port: 5180, strictPort: true, proxy },
  }
})
