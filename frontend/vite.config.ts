import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  // Relative asset paths: the production build is served from inside a Home
  // Assistant Ingress path prefix (e.g. /api/hassio_ingress/<token>/), not
  // from the domain root, so absolute "/assets/..." paths 404 there.
  base: './',
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8010',
    },
  },
})
