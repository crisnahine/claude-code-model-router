# Writing a part

A part is a file in `src/parts/` that exports `start(hut)`. There it adds its listeners:

```js
export function start({ bus, config, stock }) {
  bus.on('part.used', 'stock.count-down', (facts) => { … }, { rank: 20, when: (facts) => facts.count > 0 });
}
```

The second argument is the name of the listener, `<part>.<what it does>`. Names are for people, for the log, and for
the settings of a hut. The rank and `when` can be left out. `src/bus.js` says what they do.

Put the part into `config/parts.json`, or into the `with` of a hut if only that one needs it.

A listener may emit events itself. Say in the name of the event what has happened, not what should be done about it.
