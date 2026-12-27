import { OfficeError } from './errors.js';

/** Returns the `send` of an outbox: one request to the weather office for each batch. */
export function office({ url, key, fetch = globalThis.fetch }) {
  return async function send(batch) {
    let answer;
    try {
      answer = await fetch(url, {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-station-key': key, 'idempotency-key': String(batch.id) },
        body: JSON.stringify(batch.readings),
      });
    } catch (error) {
      throw new OfficeError(`the office can't be reached: ${error.message}`);
    }
    if (answer.ok) return (await answer.json()).receipt;
    const seconds = Number(answer.headers.get('retry-after') ?? Number.NaN);
    throw new OfficeError(`the office answered with ${answer.status}`, {
      retryAfter: answer.status === 429 && seconds >= 0 ? seconds * 1000 : undefined,
      final: answer.status >= 400 && answer.status < 500 && answer.status !== 429,
    });
  };
}
