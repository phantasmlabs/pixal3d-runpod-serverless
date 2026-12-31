// Server-side RunPod client. Do not ship RUNPOD_API_KEY to a browser.
import { writeFile } from 'node:fs/promises';
import { setTimeout as wait } from 'node:timers/promises';

// Keep CLI validation aligned with sfx.options and the CPU runtime's parse_input.
function validSfxInput({ prompt, seconds, seed }) {
  return Boolean(prompt?.trim()) && [...prompt.trim()].length <= 2000 &&
    prompt.isWellFormed() && !prompt.includes('\0') &&
    Number.isInteger(seconds) && seconds >= 1 && seconds <= 120 &&
    (seed === undefined || (Number.isInteger(seed) && seed >= 0 && seed <= 0xffffffff));
}

const [prompt, file, seconds = '4', seed] = process.argv.slice(2);
const input = { prompt, seconds: Number(seconds), ...(seed !== undefined && { seed: Number(seed) }) };
if (!file || !validSfxInput(input)) throw Error('Usage: node scripts/generate-sfx.mjs "prompt" out.wav [seconds] [seed]');
const { RUNPOD_API_KEY: key, RUNPOD_SFX_ENDPOINT_ID: endpoint } = process.env;
if (!key || !/^[a-z0-9]{14}$/.test(endpoint)) throw Error('Configure RUNPOD_API_KEY and RUNPOD_SFX_ENDPOINT_ID');
const signal = AbortSignal.timeout(600_000);
async function request(path, body) {
  const response = await fetch('https://api.runpod.ai/v2/' + endpoint + '/' + path, {
    method: body ? 'POST' : 'GET', body: JSON.stringify(body), signal, redirect: 'error',
    headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
  });
  if (!response.ok) throw Error('RunPod HTTP ' + response.status);
  return response.json();
}

let job = await request('run', { input: { ...input, model: 'small-sfx' } });
console.log('Job', job.id);
while (['IN_QUEUE', 'IN_PROGRESS'].includes(job.status)) {
  await wait(2000, undefined, { signal });
  job = await request('status/' + encodeURIComponent(job.id));
}
const out = job.output;
if (job.status !== 'COMPLETED' || out?.model !== 'small-sfx' || out.mode !== 'text_to_audio' ||
    out.seconds !== input.seconds || (input.seed !== undefined && out.seed !== input.seed) ||
    new URL(out.audio_url).protocol !== 'https:') throw Error('Unexpected SFX response for ' + job.id);
const response = await fetch(out.audio_url, { signal, redirect: 'error' });
if (!response.ok) throw Error('WAV HTTP ' + response.status);
const wav = Buffer.from(await response.arrayBuffer());
if (wav.toString('ascii', 0, 4) !== 'RIFF' || wav.toString('ascii', 8, 12) !== 'WAVE' ||
    wav.readUInt32LE(4) + 8 !== wav.length) throw Error('Invalid WAV');
await writeFile(file, wav, { flag: 'wx' });
console.log({ file, seed: out.seed, seconds: out.seconds, delayMs: job.delayTime, executionMs: job.executionTime });
