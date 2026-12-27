import { compareLines } from "./compare.ts";
import { dayLines } from "./day.ts";
import { LoadbookError } from "./errors.ts";
import { exportLines } from "./export.ts";
import { fillLines } from "./fill.ts";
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
  fill: { needs: ["<month>"], lines: (folder, month) => fillLines(folder, month, false) },
  take: { needs: ["<file>"], lines: takeLines },
};

/** Runs one command and returns the lines that it prints. */
export function run(argv: string[]): string[] {
  const dryRun = argv[0] === "fill" && argv.includes("--dry-run");
  const [name, folder, ...given] = dryRun ? argv.filter((word) => word !== "--dry-run") : argv;
  const command = Object.hasOwn(COMMANDS, name ?? "") ? COMMANDS[name] : undefined;
  if (!command || folder === undefined || given.length !== command.needs.length) throw new LoadbookError(usage());
  if (dryRun) return fillLines(new DataFolder(folder), given[0], true);
  return command.lines(new DataFolder(folder), ...given);
}

function usage(): string {
  return `usage: ${Object.entries(COMMANDS).map(([name, { needs }]) => [name, "<folder>", ...needs].join(" ")).join(", ")}; fill takes --dry-run`;
}
