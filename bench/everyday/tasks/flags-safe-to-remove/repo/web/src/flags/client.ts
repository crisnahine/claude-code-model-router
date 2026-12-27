/** Flags in the browser. The page comes with the state in it, and the client refreshes it every 20 seconds. */
export interface FlagOptions {
  /** The answer when the page came without flags, because the server couldn't reach the flag service. Default: false. */
  fallback?: boolean;
}

interface FlagState {
  on: Record<string, boolean>;
  formerly: Record<string, string>;
}

declare global {
  interface Window {
    __FLAGS__?: FlagState;
  }
}

const REFRESH_MS = 20_000;
let state: FlagState | undefined = typeof window === "undefined" ? undefined : window.__FLAGS__;

export function isOn(key: string, options: FlagOptions = {}): boolean {
  if (!state) return options.fallback ?? false;
  return state.on[state.formerly[key] ?? key] ?? false;
}

export function setForTest(on: Record<string, boolean>): void {
  state = { on, formerly: {} };
}

export function startRefreshing(fetchState: () => Promise<FlagState>): () => void {
  const timer = setInterval(() => {
    fetchState()
      .then((next) => {
        state = next;
      })
      .catch(() => {
        /* keep what we have; the next round tries again */
      });
  }, REFRESH_MS);
  return () => clearInterval(timer);
}
