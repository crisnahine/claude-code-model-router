// Everything that is said to a station goes through here. docs/dispatcher.md has the rules.
import { DispatcherClosed, DockTimeout } from './errors.js';

const TIME_LIMIT = 8000;
const PAUSE = 1000;
const MOST_SENDS = 3;

const WAITS = 'waits';
const ON_THE_LINE = 'on the line';
const PAUSES = 'pauses';
const PAUSE_OVER = 'pause over';

export function createDispatcher({ link, clock, lines = 4 }) {
  // station → { taker, queue }: the command that takes the station, or null, and those that wait for it.
  const stations = new Map();
  let turns = 0;
  let linesInUse = 0;
  let closed = false;
  let whenIdle = [];

  function stationOf(name) {
    if (!stations.has(name)) stations.set(name, { name, taker: null, queue: [] });
    return stations.get(name);
  }

  // One signal can end many commands. While its listeners run, those that haven't had theirs yet are here still.
  function isWanted(command) {
    return [...command.askers].some(({ signal }) => !signal?.aborted);
  }

  // The command that has its turn at a station, if it may be sent now.
  function next({ taker, queue }) {
    if (taker === null) return queue.find(isWanted);
    return taker.state === PAUSE_OVER && isWanted(taker) ? taker : undefined;
  }

  function sendWhatMay() {
    while (!closed && linesInUse < lines) {
      let first;
      for (const station of stations.values()) {
        const command = next(station);
        if (command && (!first || command.turn < first.turn)) first = command;
      }
      if (!first) return;
      send(first);
    }
  }

  async function send(command) {
    const { station } = command;
    if (command.state === WAITS) station.queue.splice(station.queue.indexOf(command), 1);
    station.taker = command;
    command.state = ON_THE_LINE;
    command.sends += 1;
    command.stop = new AbortController();
    linesInUse += 1;
    command.stopTimer = clock.after(TIME_LIMIT, () => {
      command.stopTimer = null;
      command.stop.abort(new DockTimeout(station.name));
      settle(command, (asker) => asker.reject(new DockTimeout(station.name)));
    });
    let tell;
    let busy = false;
    try {
      const answer = await link.send(station.name, command.what, { signal: command.stop.signal });
      tell = (asker) => asker.resolve(answer);
    } catch (error) {
      tell = (asker) => asker.reject(error);
      busy = error?.code === 'BUSY';
    }
    command.stopTimer?.();
    command.stopTimer = null;
    linesInUse -= 1;
    if (busy && command.askers.size > 0 && command.sends < MOST_SENDS && !closed) {
      command.state = PAUSES;
      command.stopTimer = clock.after(PAUSE, () => {
        command.stopTimer = null;
        command.state = PAUSE_OVER;
        sendWhatMay();
      });
    } else {
      station.taker = null;
      settle(command, tell);
    }
    sendWhatMay();
    if (linesInUse === 0) {
      for (const resolve of whenIdle) resolve();
      whenIdle = [];
    }
  }

  function settle(command, tell) {
    for (const asker of command.askers) {
      asker.signal?.removeEventListener('abort', asker.giveUp);
      tell(asker);
    }
    command.askers.clear();
  }

  function giveUp(command, asker) {
    command.askers.delete(asker);
    asker.reject(asker.signal.reason);
    if (command.askers.size > 0) return;
    if (command.state === ON_THE_LINE) {
      command.stop.abort(asker.signal.reason);
      command.stopTimer?.();
      command.stopTimer = null;
    } else {
      drop(command);
      sendWhatMay();
    }
  }

  // Takes out a command that isn't on the line.
  function drop(command) {
    const { station } = command;
    command.stopTimer?.();
    command.stopTimer = null;
    if (command.state === WAITS) station.queue.splice(station.queue.indexOf(command), 1);
    else station.taker = null;
  }

  function commandFor(name, what) {
    const station = stationOf(name);
    const last = station.queue.at(-1);
    if (what.do === 'state' && last?.what.do === 'state') return last;
    const command = { station, what, turn: ++turns, state: WAITS, sends: 0, askers: new Set(), stop: null, stopTimer: null };
    station.queue.push(command);
    return command;
  }

  return {
    ask(name, what, { signal } = {}) {
      return new Promise((resolve, reject) => {
        if (signal?.aborted) return reject(signal.reason);
        if (closed) return reject(new DispatcherClosed());
        const command = commandFor(name, what);
        const asker = { resolve, reject, signal, giveUp: () => giveUp(command, asker) };
        command.askers.add(asker);
        signal?.addEventListener('abort', asker.giveUp, { once: true });
        sendWhatMay();
      });
    },

    close() {
      closed = true;
      for (const { taker, queue } of stations.values()) {
        const turnedDown = [...queue];
        if (taker && taker.state !== ON_THE_LINE) turnedDown.push(taker);
        for (const command of turnedDown) {
          drop(command);
          settle(command, (asker) => asker.reject(new DispatcherClosed()));
        }
      }
      return new Promise((resolve) => {
        if (linesInUse === 0) resolve();
        else whenIdle.push(resolve);
      });
    },
  };
}
