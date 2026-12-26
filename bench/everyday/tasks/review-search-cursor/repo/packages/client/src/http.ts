/** Gets JSON, and is patient with a busy server (docs/client.md). */
const TRIES = 5;

export type Fetch = (url: string) => Promise<Response>;
export type Sleep = (ms: number) => Promise<void>;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const sleepFor: Sleep = (ms) => new Promise((done) => setTimeout(done, ms));

function waitMs(response: Response): number {
  const seconds = Number(response.headers.get("retry-after") ?? "1");
  return (Number.isFinite(seconds) && seconds > 0 ? seconds : 1) * 1000;
}

async function errorOf(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null) as { error?: { code?: string; message?: string } } | null;
  return new ApiError(response.status, body?.error?.code ?? "unknown", body?.error?.message ?? `status ${response.status}`);
}

export async function getJson<T>(url: string, fetchUrl: Fetch = fetch, sleep: Sleep = sleepFor): Promise<T> {
  for (let tried = 1; ; tried += 1) {
    const response = await fetchUrl(url);
    if (response.ok) return await response.json() as T;
    const busy = response.status === 429 || response.status === 503;
    if (!busy || tried === TRIES) throw await errorOf(response);
    await response.body?.cancel();
    await sleep(waitMs(response));
  }
}
