import { ControllerSilent } from "./errors.ts";
import type { Park } from "./types.ts";

export interface Link {
  /** Gives a park its set point, or a release for null. Throws ControllerSilent if there is no answer. */
  set(park: Park, kw: number | null): Promise<void>;
}

const TRIES = 3;
const PATIENCE = 2000;

/** The controllers in the parks, which take a set point as `PUT /set-point`. */
export class ControllerLink implements Link {
  async set(park: Park, kw: number | null): Promise<void> {
    for (let n = 0; n < TRIES; n += 1) {
      if (await this.tryOnce(park, kw)) return;
    }
    throw new ControllerSilent(park.id);
  }

  private async tryOnce(park: Park, kw: number | null): Promise<boolean> {
    try {
      const answer = await fetch(new URL("/set-point", park.controller), {
        method: "PUT", body: JSON.stringify({ kw }), headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(PATIENCE),
      });
      return answer.ok;
    } catch {
      return false;
    }
  }
}
