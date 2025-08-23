import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  base: process.env.GH_PAGES ? '/smr-dt-platform/' : '/', // adjust if using GH Pages under a repo name
})
