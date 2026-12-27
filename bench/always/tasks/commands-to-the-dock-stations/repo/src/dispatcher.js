// Everything that is said to a station goes through here.
//
// For now each command goes straight out. docs/dispatcher.md has what this must become.
export function createDispatcher({ link }) {
  return {
    ask(station, command, { signal } = {}) {
      return link.send(station, command, { signal });
    },

    async close() {},
  };
}
