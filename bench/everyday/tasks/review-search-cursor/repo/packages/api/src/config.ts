/** Settings, all from the environment (docs/operations.md). */
export interface Config {
  port: number;
  catalogFile: string | null;
  cursorSecret: string;
  cacheSeconds: number;
  requestsAMinute: number;
}

function wholeNumber(env: Record<string, string | undefined>, name: string, fallback: number): number {
  const text = env[name];
  if (text === undefined || text === "") return fallback;
  if (!/^\d+$/.test(text)) throw new Error(`${name} must be a whole number, not ${JSON.stringify(text)}`);
  return Number(text);
}

export function readConfig(env: Record<string, string | undefined>): Config {
  const catalogFile = env.CATALOG_FILE || null;
  if (catalogFile !== null && !env.CURSOR_SECRET) throw new Error("CURSOR_SECRET is needed for a real catalog");
  return {
    port: wholeNumber(env, "PORT", 8080),
    catalogFile,
    cursorSecret: env.CURSOR_SECRET || "local",
    cacheSeconds: wholeNumber(env, "CACHE_SECONDS", 30),
    requestsAMinute: wholeNumber(env, "REQUESTS_A_MINUTE", 300),
  };
}
