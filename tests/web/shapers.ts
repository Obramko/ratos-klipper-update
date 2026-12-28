// Print the shapers of Realtime Analysis for the points on stdin.
// Run by test_shapers.py inside the web app's sources.
import { readFileSync } from 'node:fs';

// shapers.ts pulls in the worker that uses it, which expects a worker's globals
(globalThis as any).onmessage = null;
const { INPUT_SHAPERS } = require('@/app/analysis/_worker/shapers') as typeof import('@/app/analysis/_worker/shapers');

const points: [string, number, number][] = JSON.parse(readFileSync(0, 'utf8'));
const known = Object.fromEntries(INPUT_SHAPERS.map((s) => [s.name, s]));
console.log(
	JSON.stringify({
		shapers: INPUT_SHAPERS.map((s) => [s.name, s.minFreq]),
		values: points.map(([name, freq, damping]) => known[name].initFunc(freq, damping)),
	}),
);
