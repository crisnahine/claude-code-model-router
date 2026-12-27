/** See docs/parks.md. */
export interface Park {
  id: string;
  name: string;
  peakKw: number;
  acKw: number;
  rank: number;
  inService: boolean;
  controller: string;
}

export interface Connection {
  id: string;
  operator: string;
  parks: Park[];
}

/** See docs/orders.md. The times are in UTC, as 2026-11-03T09:30:00Z. */
export interface Order {
  id: string;
  revision: number;
  connection: string;
  percent: number;
  from: string;
  until: string | null;
}

/** Whether a park took what it was sent in a round. */
export interface Outcome {
  park: string;
  taken: boolean;
}

/** One line of the journal. `kw` is null for a release. */
export interface JournalEntry {
  at: string;
  connection: string;
  park: string;
  kw: number | null;
}
