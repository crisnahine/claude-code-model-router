#!/usr/bin/env node
import { createServer } from 'node:http';
import { Box } from '../gantry/box.js';
import { clock } from '../gantry/clock.js';
import { Desk } from '../gantry/desk.js';
import { EncoderPool } from '../gantry/encoder-pool.js';
import { runNight } from '../gantry/night.js';
import { readSettings } from '../gantry/settings.js';
import { Store } from '../gantry/store.js';
import { Partner, Programme } from '../gantry/studio.js';

const [command, file, day] = process.argv.slice(2);
if (!['serve', 'files'].includes(command) || !file) {
  console.error('usage: gantry serve SETTINGS | gantry files SETTINGS DAY');
  process.exit(2);
}
const settings = readSettings(file);
const { sessions, forLive, patienceMs, idleMs } = settings.encoders;
const pool = new EncoderPool({ box: new Box(settings.box), clock, sessions, forLive, patience: patienceMs, idle: idleMs });
const store = new Store(settings.folders);
const say = (line) => console.log(line);

async function night(of) {
  const { made, failed } = await runNight(of, { pool, store, clock, say });
  say(`${of}: ${made.length} made, ${failed.length} failed`);
  return failed.length;
}

if (command === 'files') {
  process.exitCode = (await night(day)) ? 1 : 0;
  await pool.close();
} else {
  const desk = new Desk({
    pool,
    partners: Object.fromEntries(Object.entries(settings.partners).map(([name, partner]) => [name, new Partner(partner)])),
  });
  const programmes = new Map();
  // The studio's desk calls this: POST /start?programme=late-crates&partner=fairholt&port=9200, the same for /stop, and GET /on-air.
  createServer((request, response) => {
    const url = new URL(request.url, 'http://desk');
    const [id, partner, port] = ['programme', 'partner', 'port'].map((name) => url.searchParams.get(name));
    if (url.pathname === '/start') {
      programmes.set(`${id} ${partner}`, new Programme({ id, address: request.socket.remoteAddress, port: Number(port) }));
      desk.start(programmes.get(`${id} ${partner}`), partner);
    }
    if (url.pathname === '/stop' && programmes.has(`${id} ${partner}`)) desk.stop(programmes.get(`${id} ${partner}`), partner);
    response.end(JSON.stringify({ onAir: desk.onAir(), failed: desk.failed() }));
  }).listen(settings.control.port);
  const untilHalfPastOne = () => {
    const next = new Date(clock.now());
    next.setHours(1, 30, 0, 0);
    if (next.getTime() <= clock.now()) next.setDate(next.getDate() + 1);
    return next.getTime() - clock.now();
  };
  const everyNight = () => clock.setTimeout(async () => {
    const yesterday = new Date(clock.now() - 86_400_000).toISOString().slice(0, 10);
    await night(yesterday).catch((error) => say(`the night's work: ${error.message}`));
    everyNight();
  }, untilHalfPastOne());
  everyNight();
  const end = async () => {
    await desk.stopAll();
    await pool.close();
    process.exit(0);
  };
  process.on('SIGTERM', end);
  process.on('SIGINT', end);
}
