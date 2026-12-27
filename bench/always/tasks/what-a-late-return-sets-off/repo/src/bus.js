// The events of a hut.

// A listener that gives this back has dealt with the event.
export const DONE = Symbol('done');

const matches = (pattern, event) => (pattern.endsWith('*') ? event.startsWith(pattern.slice(0, -1)) : pattern === event);

export function createBus({ ranks = {} } = {}) {
  const listeners = [];
  const pending = [];
  let busy = false;

  function on(pattern, name, run, { rank = 50, when = () => true } = {}) {
    listeners.push({ pattern, name, run, when, rank: ranks[name] ?? rank });
  }

  function emit(event, facts) {
    pending.push([event, facts]);
    if (busy) return;
    busy = true;
    try {
      while (pending.length > 0) call(...pending.shift());
    } finally {
      busy = false;
      pending.length = 0;
    }
  }

  function call(event, facts) {
    const wanted = listeners.filter((one) => matches(one.pattern, event)).sort((a, b) => a.rank - b.rank);
    for (const { run, when } of wanted) {
      if (when(facts) && run(facts, event) === DONE) return;
    }
  }

  return { on, emit };
}
