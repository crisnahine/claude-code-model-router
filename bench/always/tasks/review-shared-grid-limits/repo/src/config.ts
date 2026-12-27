export interface Config {
  port: number;
  data: string;
  journal: string;
  metrics: string | undefined;
}

/** The settings (OPS-1). */
export function readConfig(env: Record<string, string | undefined>): Config {
  const port = Number(env.GRIDHAND_PORT ?? "8080");
  if (!Number.isInteger(port) || port < 0 || port > 65535) throw new Error("GRIDHAND_PORT is not a port");
  return { port, data: env.GRIDHAND_DATA ?? "data", journal: env.GRIDHAND_JOURNAL ?? "journal.jsonl", metrics: env.GRIDHAND_METRICS || undefined };
}
