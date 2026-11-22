import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// host: true binds to the LAN interface, not just localhost — the iPhone
// needs to reach this dev server over wifi during capture (see ARCHITECTURE.md
// sec. 4: one responsive frontend, reached both from the Tauri desktop
// webview and from Safari over LAN).
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8420',
        changeOrigin: true,
      },
    },
  },
})
