import { defineConfig } from 'vite';
import { resolve } from 'path';

export default defineConfig({
  build: {
    lib: {
      entry: resolve(__dirname, 'src/widget.ts'),
      name: 'HumoniqWidget',
      fileName: 'widget',
      formats: ['iife'],
    },
    outDir: 'dist',
    minify: 'terser',
    rollupOptions: {
      output: {
        // Single file output
        inlineDynamicImports: true,
      },
    },
  },
  define: {
    'process.env.NODE_ENV': JSON.stringify('production'),
  },
});
