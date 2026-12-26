// Renders RatOS's own default configuration for every V-Core 4 and 4.1 model and
// size. Runs inside RatOS's vitest setup only because its import aliases need it.
// The defaults are assembled the same way as in RatOS's own server.test.ts.
import { deserializePrinterConfiguration, getFilesToWrite, getPrinters } from '@/server/routers/printer';
import { SerializedPrinterConfiguration } from '@/zods/printer-configuration';
import fs from 'fs';
import path from 'path';
import { describe, expect, test } from 'vitest';

const OUT = '/out';

describe('generate V-Core 4 configs', async () => {
	const printers = (await getPrinters()).filter((p) => p.id.startsWith('v-core-4'));
	test('finds all six models', () => expect(printers.length).toBe(6));

	const cases = printers.flatMap((printer) =>
		Object.entries(printer.sizes ?? {}).map(([name, size]) => ({ id: `${printer.id}-${name}`, printer, size })),
	);
	test.each(cases)('$id', async ({ id, printer, size }) => {
		const serialized = SerializedPrinterConfiguration.strip().parse({
			...printer,
			...printer.defaults,
			toolheads: printer.defaults.toolheads.map((t) => ({
				...t,
				xAccelerometer: t.xAccelerometer ?? 'toolboard',
				yAccelerometer: t.yAccelerometer ?? 'toolboard',
			})),
			size,
			controlboard: printer.defaults.board,
			printer: printer.id,
			performanceMode: true,
			standstillStealth: false,
			stealthchop: false,
			controllerFan: printer.defaults.controllerFan ?? '2pin',
		});
		const config = await deserializePrinterConfiguration(serialized);
		for (const file of await getFilesToWrite(config)) {
			expect(file.content).not.toMatch(/undefined|\[object /);
			const target = path.join(OUT, id, file.fileName);
			fs.mkdirSync(path.dirname(target), { recursive: true });
			fs.writeFileSync(target, file.content.trimEnd() + '\n');
		}
	});
});
