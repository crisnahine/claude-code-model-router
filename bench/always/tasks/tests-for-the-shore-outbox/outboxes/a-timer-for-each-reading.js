import { OutboxClosed, OutboxFull } from './errors.js';

/**
 * An outbox made of functions. Each reading has a timer of its own, and one whose time is over is marked. What is added during a
 * flush is hurried, too. Errors have words of their own.
 */
export function Outbox({ send, clock, ...given }) {
  const { size, wait, room, tries, pause } = { size: 20, wait: 5000, room: 200, tries: 4, pause: 1000, ...given };
  let line = [];
  let away = [];
  let busy = false;
  let closed = false;
  let flushes = 0;
  let id = 1;

  const check = () => {
    if (!busy && line.length && (line.length >= size || flushes || line.some((item) => item.old))) dispatch();
  };

  const dispatch = () => {
    busy = true;
    away = line.slice(0, size);
    line = line.slice(size);
    for (const item of away) clock.clearTimeout(item.timer);
    const batch = Object.freeze({ id, readings: away.map((item) => ({ ...item.reading })), count: away.length });
    id += 1;
    attempt(batch, 1);
  };

  const attempt = (batch, number) => {
    new Promise((resolve) => { resolve(send(batch)); }).then(
      (receipt) => done((caller) => caller.resolve(receipt)),
      (error) => {
        if (number === tries || error?.final) return done((caller) => caller.reject(error));
        const ms = error?.retryAfter === undefined ? pause * 2 ** (number - 1) : error.retryAfter;
        return void clock.setTimeout(() => attempt(batch, number + 1), ms);
      },
    );
  };

  const done = (tell) => {
    const items = away;
    away = [];
    busy = false;
    check();
    for (const item of items) {
      item.callers.forEach(tell);
      item.gone();
    }
  };

  const add = (reading) => new Promise((resolve, reject) => {
    if (closed) throw new OutboxClosed(`${reading.buoy} came too late`);
    const known = line.findIndex(({ reading: { buoy, time } }) => buoy === reading.buoy && time === reading.time);
    if (known >= 0) {
      line[known].reading = reading;
      line[known].callers.push({ resolve, reject });
      return;
    }
    if (line.length === room) throw new OutboxFull(`no room for ${reading.buoy}`);
    const item = { reading, callers: [{ resolve, reject }], old: wait <= 0 };
    item.over = new Promise((gone) => { item.gone = gone; });
    if (!item.old) {
      item.timer = clock.setTimeout(() => {
        item.old = true;
        check();
      }, wait);
    }
    line.push(item);
    check();
  });

  const flush = async () => {
    const items = [...away, ...line];
    flushes += 1;
    check();
    for (const item of items) await item.over;
    flushes -= 1;
  };

  return {
    add,
    flush,
    close() {
      closed = true;
      return flush();
    },
    get waiting() {
      return line.length;
    },
  };
}
