/** One entry of a gateway's file, see docs/gateway-files.md. */
export interface Entry {
  meter: number;
  at: string;
  wh: number;
  replaces?: number;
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
  meter: number;
  gateway: string;
  replaces: number | null;
  readings: Reading[];
}

export interface Book {
  version: 1;
  meters: MeterPage[];
}
