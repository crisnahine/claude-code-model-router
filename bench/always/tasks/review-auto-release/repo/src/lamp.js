/** The lamp over the laboratory's door. Without an address there is none. */
export function connectLamp(address) {
  return {
    async show(held) {
      if (address) await fetch(`${address}/show`, { method: "POST", body: String(held) });
    },
  };
}
