import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// `npm run dev` forwards /api to the Python API on port 8000.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
})
