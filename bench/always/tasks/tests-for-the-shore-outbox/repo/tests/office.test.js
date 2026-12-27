import assert from 'node:assert/strict';
import { test } from 'node:test';
import { office } from '../lib/office.js';

const answer = (status, body = {}, headers = {}) => async () => new Response(JSON.stringify(body), { status, headers });
const batch = { id: 7, readings: [{ buoy: 'KB4', time: '2026-12-03T04:10:00Z', wave: 2.4 }] };
const sender = (fetch) => office({ url: 'https://office.example/batches', key: 'k', fetch });

test('a batch is one request', async () => {
  const seen = [];
  const send = sender(async (url, options) => {
    seen.push([url, options.method, options.headers['idempotency-key'], JSON.parse(options.body)]);
    return new Response('{"receipt":"r-1"}');
  });
  assert.equal(await send(batch), 'r-1');
  assert.deepEqual(seen, [['https://office.example/batches', 'POST', '7', batch.readings]]);
});

test('the errors say what to do', async () => {
  await assert.rejects(sender(answer(429, {}, { 'retry-after': '3' }))(batch), { name: 'OfficeError', retryAfter: 3000, final: false });
  await assert.rejects(sender(answer(422))(batch), { name: 'OfficeError', final: true });
  await assert.rejects(sender(answer(503))(batch), { name: 'OfficeError', final: false });
  await assert.rejects(sender(async () => { throw new Error('no line'); })(batch), { name: 'OfficeError', final: false });
});
