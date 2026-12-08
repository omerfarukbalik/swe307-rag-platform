import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Dev:   npm run dev     → http://localhost:5173, /api is proxied to Spring Boot (8080)
// Build: npm run build   → writes the app into Spring Boot's static folder, so the
//                          backend jar serves the UI at http://localhost:8080
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8080' },
  },
  build: {
    outDir: '../backend/src/main/resources/static',
    emptyOutDir: true,
  },
})
