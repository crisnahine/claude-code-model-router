// A link whose answers come when the test says so, and a clock that goes when the test says so.
export function fakeLink() {
  const sent = [];
  return {
    sent,
    send(station, command, { signal } = {}) {
      return new Promise((resolve, reject) => {
        sent.push({ station, command, signal, resolve, reject });
      });
    },
  };
}

export function fakeClock() {
  let time = 0;
  let timers = [];
  return {
    get running() {
      return timers.length;
    },
    after(ms, fn) {
      const timer = { at: time + ms, fn };
      timers.push(timer);
      return () => {
        timers = timers.filter((one) => one !== timer);
      };
    },
    async pass(ms) {
      const end = time + ms;
      for (;;) {
        const next = timers.filter((one) => one.at <= end).sort((a, b) => a.at - b.at)[0];
        if (!next) break;
        timers = timers.filter((one) => one !== next);
        time = next.at;
        next.fn();
        await quiet();
      }
      time = end;
    },
  };
}

// Until all that is ready to run has run.
export async function quiet() {
  for (let i = 0; i < 5; i++) await new Promise((resolve) => setImmediate(resolve));
}
