import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The audit service serves the built app and the /api routes on one port.
// During UI development, `npm run dev` proxies /api to that service.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
