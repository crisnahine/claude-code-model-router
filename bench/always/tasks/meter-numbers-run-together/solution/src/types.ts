/** One entry of a gateway's file, see docs/gateway-files.md. */
export interface Entry {
  meter: bigint;
  at: string;
  wh: number;
  replaces?: bigint;
  note?: string;
}

export interface GatewayFile {
  gateway: string;
  sent_at: string;
  readings: Entry[];
}

export interface Reading {
  at: string;
  wh: number;
  note?: string;
}

/** What the book has on one meter, see docs/book.md. */
export interface MeterPage {
  meter: bigint;
  gateway: string;
  replaces: bigint | null;
  readings: Reading[];
}

export interface Book {
  version: 1;
  meters: MeterPage[];
}
