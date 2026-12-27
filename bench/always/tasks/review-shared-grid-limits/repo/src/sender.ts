import type { Journal } from "./journal.ts";
import type { Link } from "./link.ts";
import type { Metrics } from "./metrics.ts";
import type { Connection, Park } from "./types.ts";

/** Sends set points to the parks, and knows which one each park took last. */
export class Sender {
  private readonly journal: Journal;
  private readonly link: Link;
  private readonly metrics: Metrics;
  private readonly last = new Map<string, number | null>();

  constructor(journal: Journal, link: Link, metrics: Metrics) {
    this.journal = journal;
    this.link = link;
    this.metrics = metrics;
  }

  /** The set point that a park took last, or null. */
  lastTaken(park: Park): number | null {
    return this.last.get(park.id) ?? null;
  }

  /** Sends one set point, or a release for null. Throws ControllerSilent if the park doesn't take it. */
  async send(connection: Connection, park: Park, kw: number | null, now: Date): Promise<void> {
    if (this.last.get(park.id) === kw) return; // the park has it already: spare the radio channel
    this.journal.write({ at: now.toISOString(), connection: connection.id, park: park.id, kw });
    await this.link.set(park, kw);
    this.last.set(park.id, kw);
    void this.metrics.count("set_points_sent");
  }
}
