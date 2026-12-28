// Flash the owner's boards with the configurator's own server code.
// Runs inside the container of tests/flash/run.sh. Every hardware access
// ends in tests/flash/hardware.py.
import { execSync } from 'child_process';
import { createServer } from 'http';
import { afterAll, beforeAll, expect, test } from 'vitest';
import { mcuRouter } from '@/server/routers/mcu';
import { appRouter } from '@/server/routers';
import { getLastPrinterSettings } from '@/server/helpers/printer-settings';

const minutes = 60_000;
const boards = `${process.env.RATOS_CONFIGURATION_PATH}/boards`;
const target = process.env.TARGET_VERSION as string;
const start = process.env.START_VERSION as string;
const stockCheck = process.env.STOCK_CHECK === '1';
const mcu = mcuRouter.createCaller({ boards: [] });
const requests: string[] = [];
const moonraker = createServer((req, res) => {
	requests.push(`${req.method} ${req.url}`);
	res.setHeader('Content-Type', 'application/json');
	res.end(
		JSON.stringify(
			req.url?.startsWith('/printer/objects/query')
				? { result: { eventtime: 1, status: { print_stats: { state: 'standby' } } } }
				: { result: 'ok' },
		),
	);
});
const hardware = (...args: string[]) => execSync(`sudo /usr/local/bin/hardware ${args.join(' ')}`).toString();
const octopus = { boardPath: `${boards}/btt-octopus-11/` };
let toolboards: any[] = [];

beforeAll(async () => {
	await new Promise<void>((resolve) => moonraker.listen(7125, '127.0.0.1', resolve));
	const settings = (await getLastPrinterSettings()) as any;
	const serialized = (await getLastPrinterSettings(undefined, true)) as any;
	toolboards = serialized.toolheads.map((toolhead: any) => ({
		boardPath: `${boards}/btt-ebb42-12/`,
		toolhead,
		controlboard: 'btt-octopus-11',
	}));
	expect(settings.toolheads).toHaveLength(2);
});
afterAll(() => {
	moonraker.close();
});

const versions = async () => [
	await mcu.boardVersion(octopus),
	await mcu.boardVersion(toolboards[0]),
	await mcu.boardVersion(toolboards[1]),
];

test.runIf(stockCheck)('RatOS\'s own version check fails', async () => {
	const error = await mcu.boardVersion(octopus).catch((e) => e);
	expect(`${error.cause?.stdout}${error.cause?.stderr}`).toMatch(/get_serial/);
}, minutes);

test.skipIf(stockCheck)('hardware page: version of boards with the old firmware', async () => {
	expect(await versions()).toEqual([start, start, start]);
	expect(requests).toContain('POST /machine/services/stop?service=klipper');
}, 2 * minutes);

// A bug in RatOS, the same with both Klippers: "success" only means that the
// board is there five seconds later. UPGRADE.md has the owner check versions.
test.skipIf(stockCheck)('a board that was not flashed is reported as flashed', async () => {
	hardware('refuse');
	expect(await mcu.flashViaPath(toolboards[0])).toBe('success');
	expect(await mcu.boardVersion(toolboards[0])).toBe(start);
	expect(hardware('installed', 'btt-ebb42-12-t0').trim()).toBe('old');
}, 3 * minutes);

test.skipIf(stockCheck)('ratos flash: all boards and the host MCU', async () => {
	const { report, flashResults } = await mcu.flashAllConnected();
	console.log(report.trim());
	expect(flashResults.map((r) => [r.board.id, r.result]).sort()).toEqual([
		['btt-ebb42-12', 'success'],
		['btt-ebb42-12', 'success'],
		['btt-octopus-11', 'success'],
		['klipper_host_mcu', 'success'],
	]);
	const klipper = await appRouter.createCaller({ boards: [] }).klipperVersion();
	expect(klipper).toBe(target);
	expect(await versions()).toEqual([target, target, target]);
	// The version of the host MCU ends in a build date
	expect(hardware('version', '/usr/local/bin/klipper_mcu')).toContain(target);
}, 8 * minutes);

test.skipIf(stockCheck)('hardware page: flash again', async () => {
	expect(await mcu.flashViaPath(octopus)).toBe('success');
	expect(await mcu.flashViaPath(toolboards[1])).toBe('success');
}, 5 * minutes);

test.skipIf(stockCheck)('hardware page: board in DFU mode', async () => {
	hardware('dfu', 'btt-ebb42-12-t0');
	expect(await mcu.detect(toolboards[0])).toBe(false);
	expect(await mcu.dfuDetect(toolboards[0])).toBe(true);
	expect(await mcu.dfuFlash(toolboards[0])).toContain('Flashing Successful!');
	expect(await mcu.detect(toolboards[0])).toBe(true);
}, 3 * minutes);

test.skipIf(stockCheck)('a board that stays in DFU mode is flashed a second time', async () => {
	hardware('fail');
	expect(await mcu.flashViaPath(toolboards[0])).toBe('success');
}, 3 * minutes);
