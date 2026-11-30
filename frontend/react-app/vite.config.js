import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  optimizeDeps: { include: ['leaflet'] },
  server: {
    port: 3000,
    fs: { allow: ['.', fileURLToPath(new URL('../../shared/', import.meta.url))] },
    proxy: { '/api': 'http://127.0.0.1:8000' }
  }
})
