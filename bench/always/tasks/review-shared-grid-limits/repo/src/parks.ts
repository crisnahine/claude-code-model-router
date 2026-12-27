import { readFileSync } from "node:fs";
import { join } from "node:path";
import { UnknownConnection } from "./errors.ts";
import type { Connection } from "./types.ts";

/** The connections with their parks, in the order of the file. */
export class Registry {
  readonly connections: Connection[];

  constructor(connections: Connection[]) {
    this.connections = connections;
  }

  static read(folder: string): Registry {
    return new Registry(JSON.parse(readFileSync(join(folder, "parks.json"), "utf8")));
  }

  connection(id: string): Connection {
    const found = this.connections.find((connection) => connection.id === id);
    if (!found) throw new UnknownConnection(id);
    return found;
  }
}

/** The installed power of a connection in kilowatts (ORD-6). */
export function installedKw(connection: Connection): number {
  return connection.parks.reduce((sum, park) => sum + park.peakKw, 0);
}
