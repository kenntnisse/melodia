/**
 * Vite Configuration for Melodia Frontend
 * ----------------------------------------
 * Configures the development server, plugins, and API proxying.
 */

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  
  // Configure the dev server to proxy API requests to the backend
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8001', // Backend URL (updated port)
        changeOrigin: true,
        // Don't rewrite the path - keep /api/upload as /api/upload
      }
    }
  }
})
