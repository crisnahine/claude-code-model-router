import { compareLines } from "./compare.ts";
import { dayLines } from "./day.ts";
import { LoadbookError } from "./errors.ts";
import { exportLines } from "./export.ts";
import { DataFolder } from "./folder.ts";
import { gapLines } from "./gaps.ts";
import { monthLines } from "./month.ts";
import { peakLines } from "./peak.ts";
import { takeLines } from "./take.ts";

type Command = { needs: string[]; lines: (folder: DataFolder, ...given: string[]) => string[] };

const COMMANDS: Record<string, Command> = {
  day: { needs: ["<point>", "<date>"], lines: dayLines },
  month: { needs: ["<month>"], lines: monthLines },
  gaps: { needs: ["<month>"], lines: gapLines },
  export: { needs: ["<point>", "<month>"], lines: exportLines },
  peak: { needs: ["<month>"], lines: peakLines },
  compare: { needs: ["<month>"], lines: compareLines },
  take: { needs: ["<file>"], lines: takeLines },
};

/** Runs one command and returns the lines that it prints. */
export function run(argv: string[]): string[] {
  const [name, folder, ...given] = argv;
  const command = Object.hasOwn(COMMANDS, name ?? "") ? COMMANDS[name] : undefined;
  if (!command || folder === undefined || given.length !== command.needs.length) throw new LoadbookError(usage());
  return command.lines(new DataFolder(folder), ...given);
}

function usage(): string {
  return `usage: ${Object.entries(COMMANDS).map(([name, { needs }]) => [name, "<folder>", ...needs].join(" ")).join(", ")}`;
}
