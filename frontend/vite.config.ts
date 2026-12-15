import { sveltekit } from '@sveltejs/kit/vite';
import { sveltePhosphorOptimize } from 'phosphor-svelte/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [sveltePhosphorOptimize(), sveltekit()],
  optimizeDeps: {
    exclude: ['phosphor-svelte'],
  },
  server: {
    port: 3001,
    strictPort: false,
    host: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8045',
        changeOrigin: true,
        secure: false,
      },
      '/ws': {
        target: 'ws://127.0.0.1:8045',
        ws: true,
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 3001,
    host: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8045',
        changeOrigin: true,
        secure: false,
      },
      '/ws': {
        target: 'ws://127.0.0.1:8045',
        ws: true,
        changeOrigin: true,
      },
    },
  },
});

