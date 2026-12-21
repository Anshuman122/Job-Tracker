import fs from 'node:fs'
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

// In `npm run dev`, serve the repo's data/jobs.json at /data/jobs.json, so the app
// reads the same local file as the old `python -m http.server` setup.
function localData(): Plugin {
  const file = path.resolve(__dirname, '../data/jobs.json')
  return {
    name: 'local-jobs-json',
    configureServer(server) {
      server.middlewares.use('/data/jobs.json', (_req, res) => {
        res.setHeader('Content-Type', 'application/json')
        res.setHeader('Cache-Control', 'no-store')
        fs.createReadStream(file).pipe(res)
      })
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  // Relative asset paths: the build is served from Render's root and from /site/ locally.
  base: './',
  plugins: [react(), tailwindcss(), localData()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  build: {
    // Render publishes ./site, so the build goes there (no build step on Render).
    outDir: '../site',
    emptyOutDir: true,
  },
})
