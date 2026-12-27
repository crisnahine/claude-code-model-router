/** Counters for the screens in the office (OPS-3). */
export class Metrics {
  private readonly address: string | undefined;

  constructor(address?: string) {
    this.address = address;
  }

  /** Adds one to a counter. Never throws. */
  async count(name: string): Promise<void> {
    if (!this.address) return;
    try {
      await fetch(this.address, { method: "POST", body: `${name}:1|c`, signal: AbortSignal.timeout(1000) });
    } catch {
      // A lost counter doesn't matter.
    }
  }
}
