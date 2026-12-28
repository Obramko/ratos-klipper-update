// RatOS's own vitest setup would load a test environment. Here the
// configurator has to see the same environment as on a printer.
import { defineConfig } from 'vitest/config';

export default defineConfig({
	test: { dir: '__tests__', include: ['**/flash.test.ts'], cache: false, bail: 1 },
	resolve: { alias: { '@': __dirname, 'server-only': `${__dirname}/empty.ts` } },
});
