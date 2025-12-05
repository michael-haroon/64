import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  // Configure Vite for development or production
  return {
    plugins: [react()],
    // Only configure test in test mode
    ...(mode === 'test' && {
      test: {
        globals: true,
        environment: 'jsdom',
        setupFiles: './src/setupTests.ts',
        coverage: {
          reporter: ['text', 'json', 'html'],
          exclude: [
            'node_modules/',
            'src/setupTests.ts',
          ],
        },
      },
    }),
  };
});
