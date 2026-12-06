import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const { CODESPACE_NAME, GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN } = process.env
const codespacesHost = CODESPACE_NAME && GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN
  ? `${CODESPACE_NAME}-5173.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}`
  : null

export default defineConfig({
  plugins: [react()],
  server: {
    host: codespacesHost ? '0.0.0.0' : 'localhost',
    port: 5173,
    strictPort: true,
    allowedHosts: codespacesHost ? [codespacesHost] : [],
    proxy: {
      '/api/': 'http://127.0.0.1:8000',
    },
  },
})
