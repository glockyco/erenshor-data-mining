import { defineConfig } from 'vitest/config';

export default defineConfig({
	test: {
		// Playwright owns tests/e2e.
		include: ['src/**/*.test.ts'],
		globalSetup: ['./vitest.setup.ts'],
	},
});
