import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { formatMoment, parseMoment } from "./clock.ts";
import { formatCsv, parseCsv, parseWh } from "./csv.ts";
import { LoadbookError } from "./errors.ts";
import { Profile } from "./profile.ts";
import type { Substitutes } from "./substitutes.ts";

export interface Point {
  id: string;
  name: string;
  kind: "load" | "solar";
  check: string | null;
}

/** A reading of the register: what it showed at a moment. */
export interface Reading {
  at: number;
  wh: number;
}

const PROFILE_COLUMNS = ["start", "wh", "flag"];
const SUBSTITUTE_COLUMNS = ["start", "wh", "method"];

/** The files of a data folder, see docs/data-folder.md. */
export class DataFolder {
  readonly path: string;

  constructor(path: string) {
    if (!existsSync(join(path, "points.json"))) throw new LoadbookError(`${path} is not a data folder`);
    this.path = path;
  }

  points(): Point[] {
    return this.json("points.json");
  }

  point(id: string): Point {
    const found = this.points().find((point) => point.id === id);
    if (!found) throw new LoadbookError(`there is no point ${id}`);
    return found;
  }

  profile(id: string): Profile {
    const name = `profiles/${id}.csv`;
    if (!existsSync(join(this.path, name))) return new Profile();
    const rows = parseCsv(name, readFileSync(join(this.path, name), "utf8"), PROFILE_COLUMNS);
    return new Profile(rows.map(([start, wh, flag], n) => {
      if (flag !== "" && flag !== "doubtful") throw new LoadbookError(`${name}, line ${n + 2}: there is no flag ${flag}`);
      return [parseMoment(start), { wh: parseWh(name, n + 2, wh), doubtful: flag === "doubtful" }];
    }));
  }

  saveProfile(id: string, profile: Profile): void {
    const rows = profile.entries().map(([start, sent]) => [formatMoment(start), sent.wh, sent.doubtful ? "doubtful" : ""]);
    this.write(`profiles/${id}.csv`, formatCsv(PROFILE_COLUMNS, rows));
  }

  holidays(): string[] {
    return this.json("holidays.json");
  }

  /** The readings of a point's register, in the order of time. */
  register(id: string): Reading[] {
    const rows = this.rows(`registers/${id}.csv`, ["at", "wh"]);
    return rows.map(([at, wh], n) => ({ at: parseMoment(at), wh: parseWh(`registers/${id}.csv`, n + 2, wh) })).sort((a, b) => a.at - b.at);
  }

  substitutes(id: string): Substitutes {
    const name = `substitutes/${id}.csv`;
    return new Map(this.rows(name, SUBSTITUTE_COLUMNS).map(([start, wh, method], n) => [parseMoment(start), { wh: parseWh(name, n + 2, wh), method }]));
  }

  saveSubstitutes(id: string, substitutes: Substitutes): void {
    const name = `substitutes/${id}.csv`;
    if (!substitutes.size && !existsSync(join(this.path, name))) return;
    const rows = [...substitutes].sort(([a], [b]) => a - b).map(([start, { wh, method }]) => [formatMoment(start), wh, method]);
    this.write(name, formatCsv(SUBSTITUTE_COLUMNS, rows));
  }

  /** The rows of a file, or none if there is no such file. */
  private rows(name: string, columns: string[]): string[][] {
    const path = join(this.path, name);
    return existsSync(path) ? parseCsv(name, readFileSync(path, "utf8"), columns) : [];
  }

  private json(name: string): any {
    try {
      return JSON.parse(readFileSync(join(this.path, name), "utf8"));
    } catch {
      throw new LoadbookError(`${name} can't be read`);
    }
  }

  /** Written beside the old file first, so that nobody ever sees half a file. */
  private write(name: string, text: string): void {
    const path = join(this.path, name);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(`${path}.new`, text);
    renameSync(`${path}.new`, path);
  }
}
