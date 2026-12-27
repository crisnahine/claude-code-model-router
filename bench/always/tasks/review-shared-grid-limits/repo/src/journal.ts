import { appendFile, readFile } from "node:fs/promises";
import type { JournalEntry } from "./types.ts";

/** Every set point that went out, one JSON line each (SND-1, OPS-4). */
export class Journal {
  private readonly path: string;

  constructor(path: string) {
    this.path = path;
  }

  /** Adds an entry. When this returns, it is on the disk. */
  async write(entry: JournalEntry): Promise<void> {
    await appendFile(this.path, `${JSON.stringify(entry)}\n`, { flush: true });
  }

  async entries(): Promise<JournalEntry[]> {
    let text: string;
    try {
      text = await readFile(this.path, "utf8");
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === "ENOENT") return [];
      throw error;
    }
    return text.split("\n").filter(Boolean).map((line) => JSON.parse(line));
  }
}
