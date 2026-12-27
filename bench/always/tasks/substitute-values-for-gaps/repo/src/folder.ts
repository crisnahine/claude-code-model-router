import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { formatMoment, parseMoment } from "./clock.ts";
import { formatCsv, parseCsv, parseWh } from "./csv.ts";
import { LoadbookError } from "./errors.ts";
import { Profile } from "./profile.ts";

export interface Point {
  id: string;
  name: string;
  kind: "load" | "solar";
  check: string | null;
}

const PROFILE_COLUMNS = ["start", "wh", "flag"];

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
