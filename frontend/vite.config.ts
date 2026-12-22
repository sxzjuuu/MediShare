import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwind()],
  server: { strictPort: true, proxy: { '/api': process.env.MEDISHARE_API_URL ?? 'http://localhost:8000' } },
  build: { rollupOptions: { output: { manualChunks: { charts: ['recharts'] } } } },
  test: { environment: 'jsdom', include: ['src/**/*.test.tsx'] },
})
