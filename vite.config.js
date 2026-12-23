import { defineConfig } from 'vite';
export default defineConfig({
  base: './',
  worker: { format: 'es' },
  build: { target: 'es2022', chunkSizeWarningLimit: 3000, assetsInlineLimit: 0 },
  server: { host: '127.0.0.1', port: 5199, strictPort: true, watch: { ignored: ['**/tools/**', '**/docs/**', '**/.cache/**', '**/desktop/**'] } },
});
