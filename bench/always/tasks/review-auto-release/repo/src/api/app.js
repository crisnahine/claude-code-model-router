import { Refused } from "../errors.js";
import { registerSample, takeMessage } from "../intake/intake.js";
import { figures } from "../reports/figures.js";
import { wardList } from "../reports/ward-list.js";
import { correct, release } from "../results/service.js";
import { isWaiting } from "../results/states.js";

const LAB = ["lab", "lead"];
const LEAD = ["lead"];

function json(text) {
  try {
    return JSON.parse(text);
  } catch {
    throw new Refused(400, "the body isn't JSON");
  }
}

function dayFrom(text) {
  const day = Date.parse(`${text}T00:00:00Z`);
  if (Number.isNaN(day)) throw new Refused(400, `${text} is no day`);
  return day;
}

// [method, path, roles, what it does with ({store, user, body, now}, ...the groups of the path)]
const ROUTES = [
  ["POST", /^\/samples$/, LAB, async ({ store, body, now }) => registerSample(store, json(body), now)],
  [
    "POST",
    /^\/messages$/,
    LAB,
    async ({ store, body, now }) => {
      const lines = body.split("\n").filter(Boolean);
      for (const line of lines) await takeMessage(store, line, now);
      return { taken: lines.length };
    },
  ],
  ["GET", /^\/worklist$/, LAB, async ({ store }) => store.results(isWaiting)],
  ["POST", /^\/results\/(\d+)\/release$/, LAB, async ({ store, user, now }, id) => release(store, Number(id), user.name, now)],
  [
    "POST",
    /^\/results\/(\d+)\/correct$/,
    LAB,
    async ({ store, user, body, now }, id) => correct(store, Number(id), json(body).value, user.name, now),
  ],
  ["GET", /^\/calls$/, LAB, async ({ store }) => store.calls()],
  [
    "GET",
    /^\/wards\/([a-z]+)\/results$/,
    [...LAB, "ward"],
    async ({ store, user }, ward) => {
      if (user.role === "ward" && user.ward !== ward) throw new Refused(403, "this is another ward");
      return wardList(store, ward);
    },
  ],
  ["GET", /^\/patients\/([A-Za-z0-9-]+)\/([A-Z]+)$/, LAB, async ({ store }, patient, test) => store.history(patient, test)],
  ["GET", /^\/figures\/(\d{4}-\d{2}-\d{2})$/, LAB, async ({ store }, day) => figures(store, dayFrom(day))],
  ["GET", /^\/auto-release$/, LAB, async ({ store }) => ({ on: (await store.settings()).autoRelease, queue: await store.queueLength() })],
  [
    "POST",
    /^\/auto-release$/,
    LEAD,
    async ({ store, body }) => {
      const { on } = json(body);
      if (typeof on !== "boolean") throw new Refused(400, "on is true or false");
      await store.change({ autoRelease: on });
      return { on };
    },
  ],
];

export function createApp({ store, users, clock }) {
  async function answer({ method, path, token, body = "" }) {
    const user = users.get(token);
    if (!user) throw new Refused(401, "who are you?");
    for (const [verb, pattern, roles, does] of ROUTES) {
      const match = verb === method ? pattern.exec(path) : null;
      if (!match) continue;
      if (!roles.includes(user.role)) throw new Refused(403, "you may not do this");
      return does({ store, user, body, now: clock() }, ...match.slice(1));
    }
    throw new Refused(404, "there is nothing here");
  }

  return {
    async handle(request) {
      try {
        return { status: 200, body: (await store.transaction(() => answer(request))) ?? {} };
      } catch (error) {
        if (!(error instanceof Refused)) throw error;
        return { status: error.status, body: { error: error.message } };
      }
    },
  };
}
