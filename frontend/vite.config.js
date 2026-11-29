import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // A fixed port: the API only accepts requests from the origins in FRONTEND_ORIGINS.
  server: { port: 5180, strictPort: true },
  preview: { port: 5180, strictPort: true },
})
