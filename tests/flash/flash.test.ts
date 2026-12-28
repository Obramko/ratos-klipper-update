// Flash the owner's boards with the configurator's own server code.
// Runs inside the container of tests/flash/run.sh. Every hardware access
// ends in tests/flash/hardware.py.
import { execSync, spawnSync } from 'child_process';
import { appendFileSync, readFileSync, writeFileSync } from 'fs';
import { createServer } from 'http';
import { afterAll, beforeAll, beforeEach, expect, test } from 'vitest';
import { mcuRouter } from '@/server/routers/mcu';
import { appRouter } from '@/server/routers';
import { runSudoScript } from '@/server/helpers/run-script';
import { getLastPrinterSettings } from '@/server/helpers/printer-settings';

const minutes = 60_000;
const boards = `${process.env.RATOS_CONFIGURATION_PATH}/boards`;
const target = process.env.TARGET_VERSION as string;
const start = process.env.START_VERSION as string;
const stockCheck = process.env.FLASH_MODE === 'stock';
// Our patches are there. The other modes run RatOS's own scripts.
const patched = process.env.FLASH_MODE === 'new';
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
const t0 = 'btt-ebb42-12-t0';
const klipper = () => hardware('klipper').trim();
const scripts = [
	`${process.env.RATOS_SCRIPT_DIR}/flash-path.sh`,
	`${process.env.RATOS_CONFIGURATION_PATH}/scripts/flash-path.sh`,
	`${process.env.RATOS_SCRIPT_DIR}/dfu-flash.sh`,
];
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
beforeEach(() => {
	execSync('sudo service klipper start');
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
// board is there five seconds later. Patch 0013.
test.runIf(process.env.FLASH_MODE === 'old')('RatOS reports a board as flashed that was not', async () => {
	hardware('refuse', t0);
	expect(await mcu.flashViaPath(toolboards[0])).toBe('success');
	expect(hardware('installed', t0).trim()).toBe('old');
}, 3 * minutes);

test.runIf(patched)('nothing written: toolboard, control board and DFU mode report a failure', async () => {
	hardware('refuse', t0);
	const toolboard = await mcu.flashViaPath(toolboards[0]).catch((e) => e);
	hardware('refuse', 'btt-octopus-11');
	const controlboard = await mcu.flashViaPath(octopus).catch((e) => e);
	hardware('dfu', t0);
	hardware('refuse', t0);
	const dfu = await mcu.dfuFlash(toolboards[0]).catch((e) => e);
	expect([toolboard, controlboard, dfu].map((e) => e instanceof Error)).toEqual([true, true, true]);
	expect(toolboard.message).toContain('no sign that the firmware was written');
	expect(controlboard.message).toContain('no sign that the firmware was written');
	expect(await versions()).toEqual([start, start, start]);
	expect(klipper()).toBe('running');
}, 6 * minutes);

test.runIf(patched)('ratos flash: a refused board and a firmware that does not compile are failures', async () => {
	const source = `${process.env.KLIPPER_DIR}/src/linux/main.c`;
	const original = readFileSync(source);
	hardware('refuse', t0);
	hardware('leave-error', 'btt-ebb42-12-t1');
	appendFileSync(source, '#error broken on purpose\n');
	try {
		const { report, flashResults } = await mcu.flashAllConnected();
		console.log(report.slice(0, 200));
		expect(flashResults.map((r) => [r.board.id, r.result]).sort()).toEqual([
			['btt-ebb42-12', 'error'],
			['btt-ebb42-12', 'success'],
			['btt-octopus-11', 'success'],
			['klipper_host_mcu', 'error'],
		]);
	} finally {
		writeFileSync(source, original);
	}
	expect(await versions()).toEqual([target, start, target]);
	expect(klipper()).toBe('running');
}, 8 * minutes);

test.runIf(patched)('written, but dfu-util ends with an error: success', async () => {
	hardware('leave-error', 'btt-octopus-11');
	expect(await mcu.flashViaPath(octopus)).toBe('success');
	hardware('dfu', t0);
	hardware('leave-error', t0);
	expect(await mcu.dfuFlash(toolboards[0])).toContain('Flashing Successful!');
	expect(await mcu.boardVersion(toolboards[0])).toBe(target);
}, 5 * minutes);

// Patch 0014
test.runIf(patched)('Klipper runs again when the board is not there', async () => {
	for (const board of ['/dev/RatOS/missing', '/dev/missing']) {
		const script = board.includes('RatOS') ? scripts[0] : scripts[1];
		expect(spawnSync('sudo', [script, board]).status).toBe(1);
		expect([script, klipper()]).toEqual([script, 'running']);
	}
	expect(await runSudoScript('dfu-flash.sh', '/dev/RatOS/missing').catch(() => 'failed')).toBe('failed');
	expect(klipper()).toBe('running');
}, minutes);

test.runIf(patched)('Klipper is not stopped when its folder is not there', () => {
	for (const script of scripts) {
		const { status, stderr } = spawnSync('sudo', ['KLIPPER_DIR=/missing', script, '/dev/RatOS/missing']);
		expect([script, status, stderr.toString()]).toEqual([script, 1, expect.stringContaining('/missing: No such file')]);
		expect(klipper()).toBe('running');
	}
}, minutes);

test.runIf(patched)('without root or without a board the scripts report a failure', () => {
	for (const script of [...scripts, `${process.env.RATOS_SCRIPT_DIR}/klipper-compile.sh`]) {
		expect([script, spawnSync(script, ['/dev/RatOS/missing']).status]).toEqual([script, 1]);
	}
	for (const script of scripts) {
		expect([script, spawnSync('sudo', [script]).status]).toEqual([script, 1]);
	}
}, minutes);

test.skipIf(stockCheck)('ratos flash: all boards and the host MCU', async () => {
	const { report, flashResults } = await mcu.flashAllConnected();
	console.log(report.trim());
	expect(flashResults.map((r) => [r.board.id, r.result]).sort()).toEqual([
		['btt-ebb42-12', 'success'],
		['btt-ebb42-12', 'success'],
		['btt-octopus-11', 'success'],
		['klipper_host_mcu', 'success'],
	]);
	const klipperVersion = await appRouter.createCaller({ boards: [] }).klipperVersion();
	expect(klipperVersion).toBe(target);
	expect(await versions()).toEqual([target, target, target]);
	// The version of the host MCU ends in a build date
	expect(hardware('version', '/usr/local/bin/klipper_mcu')).toContain(target);
}, 8 * minutes);

test.skipIf(stockCheck)('hardware page: flash again', async () => {
	expect(await mcu.flashViaPath(octopus)).toBe('success');
	expect(await mcu.flashViaPath(toolboards[1])).toBe('success');
}, 5 * minutes);

test.skipIf(stockCheck)('hardware page: board in DFU mode', async () => {
	hardware('dfu', t0);
	expect(await mcu.detect(toolboards[0])).toBe(false);
	expect(await mcu.dfuDetect(toolboards[0])).toBe(true);
	expect(await mcu.dfuFlash(toolboards[0])).toContain('Flashing Successful!');
	expect(await mcu.detect(toolboards[0])).toBe(true);
}, 3 * minutes);

test.skipIf(stockCheck)('a board that stays in DFU mode is flashed a second time', async () => {
	hardware('fail', t0);
	expect(await mcu.flashViaPath(toolboards[0])).toBe('success');
}, 3 * minutes);
