// Built from classic by tools/bundle.sh. Change the source there and build it again.

// classic/main.ts
import { homedir } from "node:os";
import { dirname as dirname6 } from "node:path";
import { fileURLToPath } from "node:url";

// hooks/core/text.ts
var HIDDEN = "not a plain name";
var PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/;
var isDict = (value) => !!value && typeof value === "object" && !Array.isArray(value);
var isPlain = (value) => typeof value === "string" && PLAIN_NAME.test(value);
var plain = (value) => isPlain(value) ? value : HIDDEN;
var given = (value) => !!value;
var strip = (value) => value.replace(/^[\s\x1c-\x1f\x85]+|[\s\x1c-\x1f\x85]+$/g, "");
var truthy = (value) => typeof value === "string" && ["1", "true", "yes", "on"].includes(strip(value).toLowerCase());
var bareName = (model) => typeof model === "string" ? strip(model).toLowerCase().split("[")[0] : "";
var withNote = (held2, note) => held2 ? `${held2}; ${note}` : note;
var listed = (items) => items.length < 3 ? items.join(" and ") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
function choose(items, size) {
  if (size === 0) return [[]];
  return items.flatMap((item, at) => choose(items.slice(at + 1), size - 1).map((rest) => [item, ...rest]));
}

// hooks/core/levels.ts
var LEVELS = ["lookup", "standard", "complex", "hardest", "frontier"];
var EFFORTS = ["low", "medium", "high", "xhigh", "max"];
var DEFAULT_EFFORT = "medium";
var rank = (level) => LEVELS.indexOf(level);
var parseLevel = (value) => LEVELS.find((level) => level === value) ?? null;
var isEffort = (value) => typeof value === "string" && EFFORTS.includes(value);
var step = (effort) => EFFORTS.indexOf(effort);
function above(effort, than) {
  return isEffort(effort) && isEffort(than) && step(effort) > step(than);
}
var oneStep = (effort) => isEffort(effort) ? EFFORTS[Math.min(step(effort) + 1, EFFORTS.length - 1)] : null;
var below = (effort) => EFFORTS[Math.max(step(effort) - 1, step("medium"))];
var lowest = (efforts2) => efforts2.reduce((a, b) => step(b) < step(a) ? b : a);
var highest = (efforts2) => efforts2.reduce((a, b) => step(b) > step(a) ? b : a);
function capped(effort, cap, lock = null) {
  if (isEffort(lock) && isEffort(effort)) {
    const level = capped(lock, cap)[0];
    return level === effort ? [effort, ""] : [level, `; effort set to ${level} by lockedEffortLevel`];
  }
  if (isEffort(effort) && isEffort(cap) && step(effort) > step(cap)) return [cap, `; effort held to ${cap} by maxEffortLevel`];
  return [effort, ""];
}

// hooks/core/claude.ts
var SESSION = "session";
var CHANGES = ["Edit", "Write", "NotebookEdit", "Bash", "PowerShell", "Monitor"];
var READERS = ["Explore", "Plan", "web-fetch", "claude-code-guide"];
var OWN = { "web-fetch": "haiku", "claude-code-guide": "haiku", "statusline-setup": "sonnet" };
function readOnly(definition) {
  if (definition.source === "builtin") return READERS.includes(definition.name ?? "");
  const bare = (tools) => tools.map((tool) => strip(tool.split("(")[0]));
  const names2 = definition.tools ? bare(definition.tools) : null;
  const can = !names2 || names2.includes("*") ? CHANGES : [...CHANGES.filter((tool) => names2.includes(tool)), ...given(definition.memory) ? ["Write", "Edit"] : []];
  const gone = bare(definition.disallowed ?? []);
  return can.every((tool) => gone.includes(tool));
}
var blind = (definition) => !!(definition?.unread || definition?.modelUnread);
var authored = ({ definition, toolInput }, { cap, floor }) => blind(definition) && ["user", "plugin"].includes(definition.source ?? "") && !given(toolInput.model) && !cap && !floor;
var unseen = (name) => ({ source: "project", name, unread: true });
var isFork = (agent, definition) => agent === "fork" && (!definition || definition.source === "builtin");
function placed(reg, model) {
  const found = reg.family(model);
  return found || bareName(model) !== "default" ? found : reg.strongest(reg.names.filter((n) => reg.trusted(n)));
}
function runsAs(reg, facts, model) {
  const found = placed(reg, model);
  if (!found || typeof model !== "string") return found;
  const name = bareName(model);
  if (name === "opusplan") {
    return reg.strongest(["opus", "sonnet"].filter((m) => reg.family(m)).map((m) => runsAs(reg, facts, m) ?? m)) ?? found;
  }
  const alias = reg.has(name) || reg.data.aliases.has(name) || name === "default";
  return facts.runs.get(alias ? found : name) ?? found;
}
function builtInModel(reg, facts) {
  const { agent, definition, parent } = facts;
  if (definition?.source !== "builtin") return void 0;
  if (agent === "Explore" || agent === "Plan") return agent === "Explore" && parent === "fable" ? null : parent;
  return OWN[agent] && runsAs(reg, facts, OWN[agent]);
}
var unmoved = (facts) => facts.projectMoves.size ? { ...facts, runs: new Map([...facts.runs, ...facts.projectMoves]) } : facts;
function movedKey(reg, model) {
  const name = bareName(model);
  return reg.has(name) || reg.data.aliases.has(name) ? placed(reg, model) ?? "" : name;
}
function mover(reg, facts, model) {
  const found = placed(reg, model);
  return found && runsAs(reg, facts, model) !== found ? facts.movedBy.get(movedKey(reg, model)) ?? "" : "";
}
function movedText(reg, facts, model) {
  const by = mover(reg, facts, model);
  return by ? `, which ${by} runs on ${runsAs(reg, facts, model)}` : "";
}
function claudeRuns(reg, facts, settings, model) {
  const definition = facts.definition;
  if (!definition) return null;
  const text2 = (value) => typeof value === "string" && value ? value : null;
  const set = text2(settings.subagentModel);
  const variable = set && set.toLowerCase() !== "inherit" ? set : null;
  const pin = facts.workflow ? text2(settings.workflowModel) : null;
  const shut = (name) => {
    const family = reg.family(name);
    return family ? facts.closed.has(family) : facts.blocked.has(strip(name));
  };
  const order = settings.force ? [variable] : builtInModel(reg, facts) !== void 0 ? [text2(model), text2(OWN[facts.agent])] : [pin && !shut(pin) ? pin : null, text2(model), pin, definition.inherits ? SESSION : text2(definition.model), variable];
  const asked = order.find((name) => name) ?? SESSION;
  if (asked === SESSION || !shut(asked)) return runsAs(reg, facts, asked) ?? asked;
  return variable === null || shut(variable) ? SESSION : runsAs(reg, facts, variable) ?? variable;
}
function runsAt(effort, facts, definition, settings) {
  const env = (settings.effortLevel ?? "").toLowerCase();
  if (env) return isEffort(env) ? env : null;
  const mate = facts.teammate;
  const chosen2 = [
    effort,
    facts.toolInput.effort,
    definition?.effort,
    mate ? null : facts.spawnerEffort,
    mate ? null : facts.turnEffort,
    mate ? null : settings.subagentEffort
  ];
  return chosen2.filter(given).map((value) => String(value).toLowerCase()).find(isEffort) ?? null;
}
var envEffort = (settings, teammate) => !!(settings.effortLevel || settings.subagentEffort && !teammate);
var sendsNone = (decision) => decision.action !== "deny" && decision.model === null && decision.noModel;

// hooks/core/ids.ts
var escaped = (text2) => text2.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
function version(id, family) {
  const [name, text2] = [escaped(family), (id ?? "").toLowerCase()];
  const found = new RegExp(`${name}-(\\d{1,2})(?:-(\\d{1,2}))?(?!\\d)`).exec(text2) ?? new RegExp(`claude-(\\d{1,2})(?:-(\\d{1,2}))?-${name}`).exec(text2);
  return found ? found.slice(1).filter((part) => part !== void 0).map(Number) : [];
}
function compare(a, b) {
  const at = a.findIndex((part, i) => part !== b[i]);
  if (at < 0) return a.length - b.length;
  return at < b.length ? a[at] - b[at] : 1;
}
var afterLast = (text2, mark) => text2.includes(mark) ? text2.slice(text2.lastIndexOf(mark) + mark.length) : text2;
var claudeForm = (entry) => afterLast(afterLast(entry, "/"), "anthropic.").replace(/-v\d+(:\d+)?$/, "").replace(/(-\d{1,2}-\d{1,2})[-@]20\d{6}$/, "$1");
var formOf = (id) => /^(.*)claude-/.exec(id.toLowerCase())?.[1] ?? "";
var undated = (id) => id.replace(/-\d{8}$/, "");
var isSame = (a, b) => undated(claudeForm(bareName(a))) === undated(claudeForm(bareName(b)));
var familyIn = (reg, id) => reg.family(id, false);

// hooks/core/lists.ts
var PRECEDENCE = ["policy", "flag", "local", "project", "user"];
var JOINED = ["user", "project", "local", "flag"];
var MODES = ["best", "opusplan", "default"];
var [ENTRIES, CHARS] = [200, 200];
var LEVELS_OF = { maxEffortLevel: EFFORTS, effortLevel: EFFORTS.slice(0, 4), lockedEffortLevel: EFFORTS.slice(0, 4) };
var strings = (raw) => raw.filter((e) => typeof e === "string").map(strip);
var cut = (raw) => strings(raw).filter((e) => e && e.length <= CHARS).slice(0, ENTRIES);
function efforts(raw, keys) {
  return Object.fromEntries(keys.flatMap((key) => {
    const value = raw[key];
    return isEffort(value) && LEVELS_OF[key].includes(value) ? [[key, value]] : [];
  }));
}
function layerOf(raw, policy = false) {
  if (!isDict(raw)) return {};
  const { availableModels: allow, deniedModels: deny, modelOverrides: map, modelSettings } = raw;
  const denied2 = Array.isArray(deny) ? strings(deny).filter((e) => e) : null;
  const cropped = !!denied2 && (denied2.length > ENTRIES || denied2.some((e) => e.length > CHARS));
  const odd = policy && [["availableModels", allow], ["deniedModels", deny]].some(([key, value]) => key in raw && !Array.isArray(value));
  const ids = isDict(map) ? new Map(Object.entries(map).flatMap(([key, to]) => key && key === strip(key).toLowerCase() && typeof to === "string" && strip(to) ? [[key, strip(to)]] : [])) : void 0;
  const models = new Map(Object.entries(isDict(modelSettings) ? modelSettings : {}).flatMap(([key, value]) => {
    const kept2 = isDict(value) ? efforts(value, ["maxEffortLevel", "effortLevel"]) : {};
    return key && key.length <= CHARS && Object.keys(kept2).length ? [[key, kept2]] : [];
  }).slice(0, ENTRIES));
  return {
    ...Array.isArray(allow) ? { allow: cut(allow) } : {},
    ...denied2 && !cropped ? { deny: denied2 } : {},
    ...cropped || odd ? { unreadable: true } : {},
    ...raw.availableModelsMatch === "exact" ? { exact: true } : {},
    ...Array.isArray(raw.fallbackModel) ? { fallback: cut(raw.fallbackModel) } : {},
    ...ids ? { ids } : {},
    ...efforts(raw, ["maxEffortLevel", "effortLevel", ...policy ? ["lockedEffortLevel"] : []]),
    // only managed settings lock
    ...models.size ? { models } : {}
  };
}
var overridesOf = (layers, skip = []) => new Map([...PRECEDENCE].reverse().filter((source) => !skip.includes(source)).flatMap((source) => [...layers[source]?.ids ?? []]));
var Lists = class {
  allow;
  // null: no source sets availableModels
  deny;
  exact;
  layers;
  ids;
  reg;
  pins;
  // family: its ANTHROPIC_DEFAULT_<FAMILY>_MODEL
  /** A policy list applies alone, else the others join; deniedModels and availableModelsMatch count only in policy. */
  constructor(reg, layers, pins) {
    const policy = layers.policy?.unreadable ? { allow: [] } : layers.policy ?? {};
    const joined = JOINED.flatMap((source) => layers[source]?.allow ? [layers[source].allow] : []);
    const allow = policy.allow ?? (joined.length ? joined.flat() : null);
    this.exact = !!policy.exact;
    this.allow = allow && this.exact ? allow.filter((e) => !MODES.includes(bareName(e))) : allow;
    this.deny = policy.deny ?? null;
    this.layers = layers;
    this.ids = overridesOf(layers);
    this.reg = reg;
    this.pins = pins;
  }
  /** The allow entries as Claude Code applies them: one naming a version turns off the one naming its family. */
  effective() {
    const isAlias = (e) => this.reg.has(bareName(e)) || this.reg.data.aliases.has(bareName(e));
    const specific = new Set((this.allow ?? []).filter((e) => !isAlias(e) && /\d|^claude-|^[\w-]+[./]/.test(bareName(e))).map((e) => familyIn(this.reg, e)));
    return (this.allow ?? []).filter((e) => !specific.has(bareName(e)));
  }
  /** Whether `name`, a name the user's own settings give a model, is an allow entry as a whole. */
  names(name) {
    return !!name && (this.allow ?? []).some((e) => bareName(e) === bareName(name));
  }
  /** The registry model a deny entry blocks whole: one naming the family with no version. */
  blocks(entry) {
    const name = bareName(entry);
    if (MODES.includes(name)) return null;
    if (this.reg.has(name)) return name;
    return new RegExp("\\p{Nd}", "u").test(name) ? null : familyIn(this.reg, name);
  }
  /** The registry models the lists leave open. Any allow entry that names a family opens it, and so does one that equals the family's pin
   *  or what modelOverrides runs it as. Only a deny entry for the whole family closes it: Claude Code moves an alias off a version alone. */
  permitted() {
    const { reg, allow } = this;
    const opened = allow && /* @__PURE__ */ new Set([
      ...allow.map((e) => familyIn(reg, e)),
      ...[...this.ids].filter(([, to]) => this.names(to)).map(([id]) => familyIn(reg, id)),
      ...reg.names.filter((name) => this.names(this.pins.get(name)))
    ]);
    const blocked = new Set((this.deny ?? []).map((e) => this.blocks(e)).filter((name) => name !== null));
    return new Set(reg.names.filter((name) => (!opened || opened.has(name)) && !blocked.has(reg.family(name) ?? "")));
  }
  /** The allow entries that name family `name`, but for a mode that only runs on it. */
  entriesOf(name) {
    return this.effective().filter((e) => !MODES.includes(bareName(e)) && familyIn(this.reg, e) === name);
  }
  /** What to name in place of family `name`'s alias where the lists permit only versions of it: those they name, the newest first, in the
   *  form of `near` where some are. Empty where the alias itself can go out, as it can where they permit the user's pin. */
  versionsOf(name, near) {
    const [entries2, pin] = [this.entriesOf(name), this.pins.get(name)];
    if (entries2.some((e) => !version(e, name).length) || pin && this.takes(name, pin)) return [];
    const open3 = entries2.filter((e) => this.permits(name, e.toLowerCase()));
    const alike = open3.filter((e) => formOf(e) === formOf(near));
    return (alike.length ? alike : open3).sort((a, b) => compare(version(b, name), version(a, name)));
  }
  /** Whether the lists let family `name` run as `given`, the user's own name for its model. */
  takes(name, given2) {
    return this.allow === null || this.names(given2) ? this.undenied(name, given2) : this.permits(name, strip(given2).toLowerCase());
  }
  /** Whether the lists name `given`, what modelOverrides runs `id` of family `name` as, and deny neither. */
  permitsTarget(name, id, given2) {
    return this.names(given2) && this.undenied(name, id, given2);
  }
  /** Whether deniedModels leaves open every one of `ids`, each a name of one model of family `name`. One that holds no Claude ID,
   *  such as a deployment's, is closed only by an entry that names it whole. */
  undenied(name, ...ids) {
    const whole = (this.deny ?? []).map(bareName);
    return ids.every((id) => id.toLowerCase().includes("claude-") ? !this.denies(name, id.toLowerCase()) : !whole.includes(bareName(id)));
  }
  /** Whether a `turn.step` hook can name family `name`'s alias, whichever version it runs: Claude Code moves no alias there, and drops one
   *  whose version the lists block. So a deny entry for any version of the family rules it out, and each name modelOverrides gives must
   *  pass. Beside a managed list, one that managed settings give passes whatever it is, and any other only where a listed family's name
   *  stands alone in it (measured on 2.1.357). */
  permitsStep(name) {
    const pin = this.pins.get(name);
    if (pin) return this.takes(name, pin);
    const isOpen = this.allow === null || this.entriesOf(name).some((e) => !version(e, name).length);
    if (!isOpen || (this.deny ?? []).some((e) => !MODES.includes(bareName(e)) && familyIn(this.reg, e) === name)) return false;
    const { allow, ids: own2 } = this.layers.policy ?? {};
    const families = this.effective().map(bareName);
    const shows = (id, to) => !allow || !!own2?.has(id) || to.toLowerCase().split(/[^a-z0-9]+/).some((word2) => families.includes(word2));
    return [...this.ids].every(([id, to]) => familyIn(this.reg, id) !== name || (this.names(to) || shows(id, to)) && this.undenied(name, id, to));
  }
  /** Past an entry and a hyphen, `prefix` takes any ID, else only the entry's dated one. */
  matches(name, entry, asked, prefix) {
    return entry === asked || entry === name && familyIn(this.reg, asked) === name || asked.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(asked.slice(entry.length + 1)));
  }
  denies(name, id) {
    const [denied2, plain2] = [(this.deny ?? []).map(bareName).flatMap((e) => [e, claudeForm(e)]), id.split("[")[0]];
    return [plain2, claudeForm(plain2)].some((asked) => denied2.some((e) => this.matches(name, e, asked, true)));
  }
  /** Whether availableModels and deniedModels let the full ID `id` of family `name` run. Both drop a [1m] suffix from the entry and the
   *  request. */
  permits(name, id) {
    const plain2 = id.split("[")[0];
    return (this.allow === null || this.effective().some((e) => this.matches(name, bareName(e), plain2, !this.exact))) && !this.denies(name, id);
  }
  /** The levels a source's modelSettings give family `name` running as `id`. Claude Code keys an entry by the model's canonical
   *  ID, so one for another version doesn't apply, and with no version known each one of the family does. */
  levelsFor(layer, key, name, id) {
    const ran2 = name ? version(id, name) : [];
    return [...layer.models ?? []].flatMap(([entry, set]) => {
      if (!name || !set[key] || familyIn(this.reg, entry) !== name) return [];
      const own2 = version(entry, name);
      return !ran2.length || !own2.length || compare(own2, ran2) === 0 ? [set[key]] : [];
    });
  }
  /** The highest effort `name`'s family may run at as `id`, or null: the lowest cap of any source, where its modelSettings entry
   *  replaces its top-level one and "max" sets none. */
  effortCap(name, id) {
    const found = Object.values(this.layers).flatMap((layer) => {
      const own2 = this.levelsFor(layer, "maxEffortLevel", name, id);
      const cap = own2.length ? highest(own2) : layer.maxEffortLevel;
      return cap && cap !== "max" ? [cap] : [];
    });
    return found.length ? lowest(found) : null;
  }
  /** The level managed settings lock every request to, before any cap holds it. */
  get lockedEffort() {
    return this.layers.policy?.lockedEffortLevel ?? null;
  }
  /** The effort the settings set for `name`'s family running as `id`, leaving out the sources in `skip`: the first source in
   *  precedence order with a level for that model, else a top-level one, which Claude Code ignores in the user's own file. */
  savedEffort(name, id, skip = []) {
    for (const source of PRECEDENCE) {
      const layer = this.layers[source];
      if (!layer || skip.includes(source)) continue;
      const own2 = this.levelsFor(layer, "effortLevel", name, id);
      if (own2.length) return highest(own2);
      if (layer.effortLevel && source !== "user") return layer.effortLevel;
    }
    return null;
  }
};

// hooks/core/limits.ts
var FORCE = "CLAUDE_CODE_SUBAGENT_MODEL_FORCE";
var VARIABLE = "CLAUDE_CODE_SUBAGENT_MODEL";
var WORKFLOW = "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL";
var EFFORT = "CLAUDE_CODE_SUBAGENT_EFFORT";
var LEVEL = "CLAUDE_CODE_EFFORT_LEVEL";
function blank(facts) {
  return {
    agent: facts.agent,
    action: "keep",
    model: null,
    effort: null,
    level: null,
    source: null,
    was: null,
    reason: "",
    escalatedFrom: facts.redoes,
    version: null,
    held: null,
    noStep: false,
    bound: null,
    noModel: false
  };
}
var denied = (out, reason, more = {}) => Object.assign(out, { action: "deny", effort: null, ...more, reason: `Model Router: ${reason}` });
function bounds(reg, { cap, floor }, model) {
  if (model && cap && reg.stronger(model, cap)) return `above the max_tier the user set (${cap})`;
  if (model && floor && reg.stronger(floor, model)) return `below the min_tier the user set (${floor})`;
  return "";
}
var boundText = ({ cap }, limit) => cap ? `${cap}, the max_tier the user set` : limit ? `${limit}, the most this call may run on` : null;
function keptBy(facts, pins) {
  if (pins.every((pin) => facts.managed.has(pin))) return "managed settings set it";
  return facts.policyUnread && !pins.some((pin) => facts.projectPins.has(pin)) ? "managed settings could not be read" : "";
}
function outside(out, reg, settings, pin, model, kept2, closed2 = /* @__PURE__ */ new Set()) {
  const named2 = pin.named || model;
  if (named2 && closed2.has(named2)) {
    return Object.assign(out, { action: "deny", was: named2, reason: `Model Router: ${pin.name} runs every ${pin.scope} on ${named2}, which availableModels and deniedModels close, so this agent can't start. Ask the user to unset ${pin.name} or to open ${named2} in availableModels or deniedModels.` });
  }
  const where = bounds(reg, settings, model);
  if (!where) return "";
  const runs3 = `${pin.name} runs every ${pin.scope} on ${named2}${pin.moved ?? ""}, ${where}`;
  if (kept2) return `; ${runs3}, and ${kept2}, so it is kept`;
  const setting = pin.moved ? pin.mover : "";
  return Object.assign(out, { action: "deny", was: model, reason: `Model Router: ${runs3}, so this agent can't start. Ask the user to ` + (setting ? `change ${setting}, or to unset ${pin.name}` : `unset ${pin.name} in this folder's settings or their environment`) + ", or to change max_tier or min_tier in /config." });
}
function projectAbove(out, reg, facts, pin, model, variable, value) {
  const theirs = !!pin.moved && facts.projectMoves.has(movedKey(reg, value));
  const shown2 = theirs || !pin.moved ? model : placed(reg, value);
  if (!((facts.projectPins.has(variable) || theirs) && shown2 && facts.bound && reg.stronger(shown2, facts.bound))) return false;
  const setting = theirs ? mover(reg, facts, value) : variable;
  Object.assign(out, { action: "deny", was: shown2, reason: `Model Router: ${pin.name} runs every ${pin.scope} on ${shown2}, which ${theirs ? `${setting} sets` : "a project's settings set"}, above ${facts.bound}, the most a subagent runs on with no max_tier set, so this agent can't start. Ask the user to ${theirs ? "change" : "unset"} ${setting}${theirs ? "" : " in this folder's settings"}, or to set max_tier in /config.` });
  return true;
}
function refused(out, model, bound2, usable, known = true) {
  const closes = !model ? "leave nothing open" : known ? `close ${model}, and leave nothing open at or under it` : `block ${model}`;
  return denied(out, `availableModels and deniedModels ${closes}` + (bound2 && model ? ` or above it up to ${bound2}` : bound2 ? ` up to ${bound2}` : "") + `, so ${out.agent} can't start (open here: ${usable.join(", ") || "none"}). ` + (usable.length ? "Call it again and name a model they leave open, or ask" : "Ask") + " the user to open one in availableModels or deniedModels.");
}
function unplacedForce(out, facts, settings, variable) {
  const project2 = [VARIABLE, FORCE].filter((name) => facts.projectPins.has(name));
  const shown2 = plain(variable);
  if ((settings.cap || settings.floor) && project2.length && !project2.every((name) => facts.managed.has(name))) {
    return denied(out, `this folder's settings set ${project2.join(" and ")}, which run every subagent on ${shown2}, a model the registry can't place, so it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the user to unset ${project2.join(" and ")} in this folder's settings.`, { was: null });
  }
  return Object.assign(out, { was: null, reason: `${FORCE} pins every subagent's model to ${shown2}, which the registry can't place, so it is kept` });
}
function unknownForce(out, facts) {
  if (facts.projectPins.has(FORCE) && !facts.managed.has(FORCE)) {
    return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on the session's model, not known here, so it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the user to unset ${FORCE} in this folder's settings.`, { was: null });
  }
  return Object.assign(out, { was: null, reason: `${FORCE} runs every subagent on the session's model, which isn't known here, so the max_tier or min_tier set can't hold it and it is kept` });
}
function onSession(out, facts, model, effort, level, why, held2, pin = false) {
  return Object.assign(out, {
    action: effort || facts.toolInput.model ? "rewrite" : "keep",
    model: null,
    was: facts.parent,
    effort,
    level,
    source: "router",
    version: null,
    noModel: true,
    reason: `${why}; availableModels and deniedModels close ${model}${pin ? "" : " and leave nothing open at or under it"}, so this runs on the session's model${held2}`
  });
}
function movedWhy(reg, { cap, floor }, target, final, closed2) {
  const short = !!floor && reg.stronger(floor, final);
  if (floor && !short && reg.stronger(floor, target)) {
    return final === floor ? `; raised to the floor the user set (${floor})` : `; raised to ${final} for the floor the user set (${floor})`;
  }
  const moved = final === target ? "" : closed2.has(target) && !(cap && reg.stronger(target, cap)) ? `; availableModels and deniedModels don't allow ${target} here, so it runs on ${final}, ` + (reg.stronger(target, final) ? "the strongest usable model under it" : "the next one up, as nothing usable is at or under it") : `; ${target} is over the cap or unavailable here`;
  return moved + (short ? `; the floor the user set (${floor}) could not be held` : "");
}
function sessionFloor(effort, model, facts) {
  const floor = facts.sessionEffort;
  return isEffort(effort) && isEffort(floor) && model && model === facts.parent && step(floor) > step(effort) ? [floor, `; at least the session's ${floor} on its own model`] : [effort, ""];
}
function pinned(out, pin, model, level, effort, facts, redo = "", kept2 = "") {
  Object.assign(out, { was: model, reason: `${pin.name} pins every ${pin.scope}'s model${kept2}` });
  if (!effort) return out;
  const [raised, floor] = sessionFloor(effort, model, facts);
  const [final, held2] = capped(raised, facts.effortCaps.get(model ?? ""), facts.effortLock);
  return Object.assign(out, {
    action: "rewrite",
    effort: final,
    source: "router",
    reason: `${level} subtask; the model is pinned by ${pin.name}, so only effort is set${redo}${floor}${held2}${kept2}`
  });
}
function sessionLine(reg, facts, settings, model) {
  if (model === null) return "which the router can't tell here and can't hold to the max_tier or min_tier the user set";
  const where = bounds(reg, settings, runsAs(reg, facts, model) || model);
  return where ? `${model}${movedText(reg, facts, model)}, ${where}` : "";
}
var unreadLine = (files, what, limited = true) => `this folder's ${files.join(" and ")} can't be read, so the router can't tell whether its modelOverrides or the model variables in its env run a model ${limited ? "outside the max_tier or min_tier the user set" : "above the session's model"}, and ${what}. Ask the user to fix the file.`;

// hooks/core/registry.ts
var Registry = class _Registry {
  data;
  constructor(data) {
    this.data = data;
  }
  with(change) {
    return new _Registry({ ...this.data, ...change });
  }
  get names() {
    return [...this.data.models.keys()];
  }
  has(name) {
    return typeof name === "string" && this.data.models.has(name);
  }
  trusted(name) {
    const model = this.data.models.get(name);
    return !!model && !model.project;
  }
  strength(name) {
    return this.data.models.get(name ?? "")?.strength ?? 0;
  }
  stronger(a, b) {
    return this.strength(a) > this.strength(b);
  }
  byStrength(names2 = this.names) {
    return [...names2].sort((a, b) => this.strength(a) - this.strength(b) || (a < b ? -1 : a > b ? 1 : 0));
  }
  /** The strongest of `names`, the first of equals; null for none. */
  strongest(names2) {
    return names2.reduce((best, n) => n && (best === null || this.stronger(n, best)) ? n : best, null);
  }
  weakest(names2) {
    return names2.reduce((best, n) => best === null || this.stronger(best, n) ? n : best, null);
  }
  /** An alias or a full model ID as a registry name; null when unknown. A project's own names match only exactly, so
   *  they can't capture an ID outside the registry. Without `twins` a model only another name places (Mythos for Fable) is
   *  unknown, as Claude Code's lists match by name. */
  family(model, twins = true) {
    if (!model || typeof model !== "string") return null;
    const lower2 = model.toLowerCase().split("[")[0];
    const name = this.data.aliases.get(lower2) ?? lower2;
    if (this.data.models.has(name)) return name;
    const own2 = this.names.filter((n) => this.trusted(n));
    const others = twins ? own2.flatMap((n) => this.data.models.get(n).twins.map((t) => [t, n])) : [];
    const texts = [...own2.map((n) => [n, n]), ...others];
    return texts.sort((a, b) => b[0].length - a[0].length).find(([text2]) => name.includes(text2))?.[1] ?? null;
  }
  /** `name` if usable, else the strongest usable model no stronger than it, else the weakest above it. */
  clamp(name, usable) {
    if (usable.includes(name) || !usable.length) return name;
    const own2 = usable.filter((n) => this.trusted(n));
    const trusted = own2.length ? own2 : usable;
    return trusted.filter((n) => this.strength(n) <= this.strength(name)).at(-1) ?? trusted[0];
  }
  /** The cheapest model strong enough for `needs`, else the strongest; never one a repository added. */
  select(needs, from = this.byStrength()) {
    const usable = from.filter((n) => this.trusted(n));
    if (!usable.length) return null;
    const least = Math.min(needs, Math.max(...usable.map((n) => this.strength(n))));
    const cost = (n) => this.data.models.get(n).cost ?? this.strength(n);
    return usable.filter((n) => this.strength(n) >= least).sort((a, b) => cost(a) - cost(b) || this.strength(a) - this.strength(b) || (a < b ? -1 : 1))[0];
  }
  effort(level) {
    return this.data.levels.get(level).effort;
  }
  modelFor(level) {
    return this.select(this.data.levels.get(level).needs);
  }
  /** The model `level` runs on without a project's file. */
  trustedModel(level) {
    return level ? this.select(this.data.trustedLevels.get(level).needs) : null;
  }
  /** The level `model` stands for: its lowest rung, or the lowest whose effort reaches `named`. */
  rung(model, named2 = null) {
    if (!model) return null;
    let own2 = LEVELS.filter((level) => this.trustedModel(level) === model);
    if (!own2.length) own2 = [LEVELS.filter((level) => this.data.trustedLevels.get(level).needs <= this.strength(model)).at(-1) ?? LEVELS[0]];
    if (!isEffort(named2)) return own2[0];
    return own2.find((level) => step(this.effort(level) || DEFAULT_EFFORT) >= step(named2)) ?? own2.at(-1);
  }
  /** The effort `level` gets on `model`: its own, and one step more, up to xhigh, on a model weaker than it needs. */
  effortOn(level, model) {
    const value = this.effort(level);
    if (model && isEffort(value) && this.strength(model) < this.data.levels.get(level).needs && step(value) < step("xhigh")) {
      return EFFORTS[step(value) + 1];
    }
    return value;
  }
  /** Whether a project's file changes any level. */
  get levelsRaised() {
    return LEVELS.some((level) => {
      const [now, own2] = [this.data.levels.get(level), this.data.trustedLevels.get(level)];
      return now.needs !== own2.needs || now.effort !== own2.effort;
    });
  }
};
var lower = (a, b) => a === null || rank(a) < rank(b);

// hooks/core/pick.ts
var PLUGIN = "model-router";
var JUDGES = [`${PLUGIN}:reviewer`, `${PLUGIN}:architect`];
var exactly = (reg, facts, named2, final) => typeof named2 === "string" && named2.toLowerCase() !== final && reg.family(named2) === final && !reg.stronger(runsAs(reg, facts, named2), runsAs(reg, facts, final)) ? named2 : null;
function noModel(reg, facts, settings) {
  if (blind(facts.definition)) return false;
  return facts.sentBare ?? claudeRuns(reg, facts, settings, null) === SESSION;
}
var leftAlone = (facts, reg) => reg.data.rules.get(facts.agent)?.route === false && facts.definition?.source !== "project";
var effortOf = (done) => isEffort(done.effort) ? done.effort : DEFAULT_EFFORT;
var heldClause = (out) => out.held ? `; ${out.held}` : "";
function standardHeld(reg, facts, model) {
  return !reg.data.ownStandard && model === reg.trustedModel("standard") && reg.has(facts.session) && reg.stronger(model, facts.session) ? facts.session : model;
}
function topOf(reg, facts, by) {
  if (!facts.bound) return null;
  return reg.strongest([
    facts.bound,
    by.implementer || facts.definition?.source === "project" ? null : by.pinned,
    reg.family(by.rule.model),
    facts.projectPins.has(VARIABLE) ? null : by.variable,
    by.inherits ? facts.parent : null,
    reg.trustedModel(by.rule.level),
    by.pick === "standard" && !reg.data.ownStandard ? null : reg.trustedModel(by.pick),
    facts.teammate ? standardHeld(reg, facts, reg.trustedModel("standard")) : null
  ]);
}
function firstLine(reg, facts, by) {
  const main = facts.session;
  const under = reg.strongest(reg.has(main) ? facts.usable.filter((n) => reg.trusted(n) && reg.stronger(main, n)) : []);
  if (!under || !reg.stronger(under, reg.weakest(reg.names.filter((n) => reg.trusted(n))))) return null;
  const theirs = facts.definition?.source === "user";
  return reg.strongest([
    under,
    reg.family(facts.asked),
    reg.family(by.rule.model),
    reg.trustedModel(by.rule.level),
    reg.trustedModel(by.pick),
    facts.teammate ? reg.trustedModel("standard") : null,
    theirs ? by.pinned : null,
    by.inherits && theirs ? facts.parent : null,
    facts.projectPins.has(VARIABLE) ? null : by.variable
  ]);
}
function unnamedModel(reg, facts) {
  const model = reg.data.unnamed ? reg.select(reg.data.unnamed.needs) : null;
  return model && facts.usable.includes(model) && reg.has(facts.session) && reg.stronger(facts.session, model) ? model : null;
}
function floorLifts(reg, rule, floor, level, runsOn2, usable) {
  if (rule.level) return lower(level, floor);
  const lift = reg.clamp(reg.modelFor(floor) ?? "", usable);
  if (runsOn2 === null) return !reg.names.some((n) => reg.trusted(n) && reg.stronger(n, lift));
  return lower(level, floor) && reg.stronger(lift, runsOn2);
}
var redoLevel = (reg, model, effort, done) => LEVELS[Math.max(rank(reg.rung(model, effort) ?? done), Math.min(rank(done), rank("standard")))];
function nothingUsable(out, facts, reg, settings) {
  if (reg.names.every((n) => facts.closed.has(n))) {
    out.reason = "availableModels and deniedModels leave no registry model open here, so the call is left as it is";
    return out;
  }
  const cap = settings.cap;
  const opened = reg.byStrength().filter((n) => !facts.closed.has(n));
  const moved = cap ? opened.find((n) => facts.runs.has(n) && !reg.stronger(n, cap)) : void 0;
  if (moved) {
    const by = facts.movedBy.get(moved);
    return denied(out, `max_tier is ${cap}, and ${by} runs ${moved} on ${facts.runs.get(moved)}, so no model runs at or under it and ${facts.agent} can't start. Ask the user to change ${by}, or to raise max_tier in /config.`);
  }
  if (opened.length && cap && opened.every((n) => reg.stronger(n, cap))) {
    return denied(out, `max_tier is ${cap}, and availableModels and deniedModels leave open only models above it (${opened.join(", ")}), so ${facts.agent} can't start. Ask the user to raise max_tier to ${opened[0]} or higher in /config, or to open a model at or under ${cap} in availableModels or deniedModels.`);
  }
  return refused(out, out.was || cap, boundText(settings, null), facts.usable);
}
function forced(out, facts, reg, settings, { effort: named2, decided }, redo) {
  const variable = reg.family(settings.subagentModel) ? runsAs(reg, facts, settings.subagentModel) : null;
  const model = variable || facts.parent;
  const set = settings.subagentModel;
  if (set && !["", "inherit"].includes(strip(set).toLowerCase()) && !variable) return unplacedForce(out, facts, settings, set);
  const pin = { name: FORCE, scope: "subagent", named: reg.family(set), moved: movedText(reg, facts, set), mover: mover(reg, facts, set) };
  if (variable && projectAbove(out, reg, facts, pin, variable, VARIABLE, set)) return out;
  if (variable && facts.bound && facts.projectPins.has(FORCE) && !facts.managed.has(FORCE) && reg.stronger(variable, facts.bound)) {
    const free = { ...settings, force: false };
    const plain2 = pickFor({ ...facts, earlier: null }, reg, free);
    if (plain2.action === "deny" || reg.stronger(variable, claudeRuns(reg, facts, free, plain2.model ?? facts.toolInput.model))) {
      return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on ${variable}, above ${facts.bound}, the most this call may run on, so it can't start. Ask the user to unset ${FORCE} in this folder's settings, or to set max_tier in /config.`, { was: variable });
    }
  }
  const ran2 = variable ? [variable] : [.../* @__PURE__ */ new Set([facts.parent, facts.session])].filter((n) => reg.has(n));
  if (!ran2.length && (settings.cap || settings.floor)) return unknownForce(out, facts);
  let kept2 = "";
  for (const each of ran2.length ? ran2 : [model]) {
    const got = outside(out, reg, settings, pin, each, keptBy(facts, set ? [FORCE, VARIABLE] : [FORCE]), facts.closed);
    if (typeof got !== "string") return got;
    kept2 ||= got;
  }
  let level = reg.rung(model, named2);
  let effort = decided || given(facts.toolInput.model) || !level ? null : reg.effort(level);
  let said = "";
  if (redo) {
    const before = effortOf(redo.done);
    effort = redo.done.noEffort ? null : redo.free ? oneStep(before) : redo.keeps ? before : null;
    const gains = above(capped(effort, facts.effortCaps.get(model ?? ""), facts.effortLock)[0], before);
    level = redoLevel(reg, model, effort, redo.level);
    Object.assign(out, { escalatedFrom: redo.level, noStep: !gains });
    said = `; a redo of the ${redo.level} run, ${gains ? "one effort step up" : `and ${model || "its model"} gets no more effort`}`;
  }
  out.level = level;
  return pinned(out, pin, model, level, effort, facts, said, kept2);
}
function workflowPin(out, facts, reg, settings, { effort: named2, decided }) {
  const set = facts.workflow ? settings.workflowModel : null;
  if (!set) return null;
  const family = reg.family(set);
  const pin = {
    name: WORKFLOW,
    scope: "workflow agent",
    named: family,
    moved: family ? movedText(reg, facts, set) : "",
    mover: family ? mover(reg, facts, set) : ""
  };
  const model = runsAs(reg, facts, set);
  const shut = !!family && facts.closed.has(family);
  const kept2 = keptBy(facts, [WORKFLOW]);
  if (shut && given(facts.toolInput.model)) return null;
  const bound2 = facts.bound || settings.cap;
  const main = facts.session;
  const within2 = !!(bound2 && main && !facts.closed.has(main) && !reg.stronger(main, bound2) && !bounds(reg, settings, main));
  if (shut && (within2 || !(settings.cap || facts.bound)) && noModel(reg, facts, settings)) {
    const level2 = reg.rung(within2 ? main : model, named2);
    return onSession(
      out,
      facts,
      model,
      decided || !level2 ? null : reg.effort(level2),
      level2,
      `${WORKFLOW} runs every workflow agent on ${model}`,
      "",
      true
    );
  }
  if (projectAbove(out, reg, facts, pin, model, WORKFLOW, set)) return out;
  const got = outside(out, reg, settings, pin, model, kept2, facts.closed);
  if (typeof got !== "string") return got;
  const level = out.level = reg.rung(model, named2);
  return pinned(out, pin, model, level, decided || !level ? null : reg.effort(level), facts, "", got);
}
function askedOf(facts, reg, settings) {
  const { toolInput, agent, definition } = facts;
  const ownModel = definition?.model || null;
  const family = reg.family(ownModel);
  const pinned2 = family && (definition?.source !== "project" || reg.trusted(family)) ? runsAs(reg, facts, ownModel) : null;
  const builtIn = builtInModel(reg, facts);
  const inherits = !!definition?.inherits;
  const unsure = blind(definition) && !given(toolInput.model);
  const isBuilder = !!pinned2 && agent === `${PLUGIN}:implementer`;
  const isMoot = isBuilder && !given(toolInput.effort) && (settings.force || facts.workflow && !!settings.workflowModel);
  const effort = isMoot ? void 0 : [toolInput.effort, definition?.effort].find(given);
  return {
    rule: reg.data.rules.get(agent) ?? {},
    requested: runsAs(reg, facts, toolInput.model),
    ownModel,
    pinned: pinned2,
    builtIn,
    inherits,
    unsure,
    isBuilder,
    envDefault: builtIn === void 0 && !inherits && !unsure && reg.family(settings.subagentModel) ? runsAs(reg, facts, settings.subagentModel) : null,
    decided: "effort" in toolInput || !isMoot && !!definition?.effort || envEffort(settings, facts.teammate),
    effort: effort === void 0 ? null : String(effort).toLowerCase()
  };
}
function redoOf({ earlier: done, teammate }, reg, settings) {
  const level = done && parseLevel(done.level);
  if (!level || !reg.family(done.model)) return null;
  return {
    done,
    level,
    free: !envEffort(settings, teammate),
    // A call's effort beats CLAUDE_CODE_SUBAGENT_EFFORT, so a redo left on its model can keep the effort it redoes.
    keeps: !!(settings.subagentEffort && !settings.effortLevel && !teammate)
  };
}
var BY_RULE = "a rule in model-router.json sets this agent's model";
function suggested(facts, reg, { rule, pinned: pinned2, envDefault, isBuilder }, pick, was) {
  if (!reg.family(rule.suggested)) return null;
  const model = runsAs(reg, facts, rule.suggested);
  const own2 = isBuilder && pick !== null ? null : pinned2;
  const base2 = own2 || (pick ? reg.clamp(reg.modelFor(pick) ?? "", facts.usable) : was);
  const runsOn2 = isBuilder || pick === "standard" ? standardHeld(reg, facts, base2) : base2;
  const asked = `a project rule names ${model} for ${facts.agent}`;
  if (!reg.trusted(model)) return { held: `${asked}, a model only that file vouches for` };
  if (reg.clamp(model, facts.usable) === runsOn2) return null;
  if (!runsOn2) return { held: `${asked}, and the model the call would run on isn't known` };
  if (!reg.stronger(runsOn2, model)) return { model };
  const basis = own2 ? "the agent's own model" : pick ? `the ${pick} level's` : envDefault && runsOn2 === envDefault ? "the CLAUDE_CODE_SUBAGENT_MODEL default" : "the parent's model";
  return { held: `${asked}, weaker than ${basis} ${runsOn2}` };
}
function unnamedStart(facts, reg, { decided, isBuilder }, pick, floor) {
  const { definition, teammate, workflow } = facts;
  const reads = !!definition && readOnly(definition);
  const isRaised = !!floor && lower(pick, floor);
  const level = isRaised ? floor : pick;
  const unnamed = pick === "standard" && !(decided || teammate || workflow || isRaised) ? unnamedModel(reg, facts) : null;
  const why = teammate && reads ? "no model is named, and a teammate starts no lower than standard, since its model is fixed for all its tasks" : isBuilder ? "the agent runs at the standard level" : definition.unread && !reads ? `no model is named, and no file for this agent could be read here, so it counts as one that can change files: ${pick}` : `no model is named, and this agent ${reads ? "only reads" : "can change files"}: ${pick}`;
  return {
    target: unnamed || reg.modelFor(level),
    level,
    source: isRaised ? "rule" : isBuilder ? "pin" : "router",
    chosen: true,
    unnamed,
    why: isRaised ? `${why}; a rule in model-router.json raises it to ${floor}` : why
  };
}
function inheritedStart(facts, reg, { rule, effort }, runsOn2, level, floor, first) {
  const { usable, agent, teammate } = facts;
  if (floor && floorLifts(reg, rule, floor, level, runsOn2, usable)) {
    return { start: { target: reg.modelFor(floor), level: floor, source: "rule", chosen: true, why: `a rule in model-router.json raises this agent to ${floor}` } };
  }
  const held2 = floor && !rule.level && lower(level, floor) ? `a project rule raises ${agent} to ${floor}, ${runsOn2 ? `whose model here is no stronger than the parent's ${runsOn2}` : "and the model the call would run on isn't known"}` : void 0;
  const standard = reg.modelFor("standard");
  const on = `the agent's definition says inherit`;
  let start = null;
  if (runsOn2 && teammate && reg.stronger(standardHeld(reg, facts, standard), runsOn2)) {
    start = { target: standard, level: "standard", source: "router", chosen: true, why: `a teammate starts no lower than ${standard}, since its model is fixed for all its tasks` };
  } else if (runsOn2 && reg.clamp(runsOn2, usable) !== runsOn2) {
    start = { target: runsOn2, level: reg.rung(reg.clamp(runsOn2, usable), effort), source: "router", chosen: false, why: `${on}, and the parent's ${runsOn2}` };
  } else if (runsOn2 && first && reg.stronger(runsOn2, first)) {
    start = { target: runsOn2, level, source: "router", chosen: false, why: `${on}, the parent's ${runsOn2}` };
  }
  return { start, ...held2 ? { held: held2 } : {} };
}
function namedElsewhere(facts, reg, settings, { ownModel, pinned: pinned2, envDefault }, isOurs, limits) {
  if (!facts.definition) return "this agent's definition wasn't found, so it is left alone";
  if (ownModel && !pinned2) {
    return `the agent names a model outside the registry (${plain(ownModel)})${facts.blocked.has(strip(ownModel)) ? `, which availableModels and deniedModels block, so it runs on ${shown(claudeRuns(reg, facts, settings, null))}` : ""}`;
  }
  if (pinned2 && !isOurs) return { target: pinned2, source: "pin", why: "the agent names its own model" };
  if (!envDefault) return null;
  const why = `${VARIABLE} sets the model for agents without one`;
  const where = bounds(reg, settings, envDefault);
  if (where && facts.managed.has(VARIABLE)) return `${why}, ${where}, and managed settings set it, so it is kept`;
  const isPast = facts.projectPins.has(VARIABLE) && limits.some((limit) => limit && reg.stronger(envDefault, limit));
  return where || facts.closed.has(envDefault) || isPast ? { target: envDefault, source: "router", why } : why;
}
function pickFor(facts, reg, settings) {
  const { toolInput, agent, definition, usable } = facts;
  const out = blank(facts);
  const left = (reason, more = {}) => Object.assign(out, { ...more, reason });
  if (isFork(agent, definition)) return left("a fork runs on its conversation's model");
  const asked = askedOf(facts, reg, settings);
  const { rule, requested: requested2, ownModel, pinned: pinned2, envDefault, builtIn, inherits, isBuilder, decided } = asked;
  if (requested2 || pinned2) out.was = requested2 || pinned2;
  else if (definition && !ownModel) out.was = builtIn === void 0 ? envDefault || facts.parent : builtIn;
  if (settings.mode !== "auto") return left(`routing is ${settings.mode}`);
  if (!usable.length) return nothingUsable(out, facts, reg, settings);
  if (leftAlone(facts, reg)) return left("a rule in model-router.json leaves this agent alone");
  const redo = redoOf(facts, reg, settings);
  if (settings.force) return forced(out, facts, reg, settings, asked, redo);
  const pin = workflowPin(out, facts, reg, settings, asked);
  if (pin) return pin;
  if (given(toolInput.model) && !requested2) return left(`the call names a model outside the registry (${plain(toolInput.model)})`, { was: null });
  const ruleModel = reg.family(rule.model) ? runsAs(reg, facts, rule.model) : null;
  const pick = definition && !requested2 && (!ownModel || isBuilder) && !inherits && !envDefault && !ruleModel ? facts.teammate || !readOnly(definition) ? "standard" : "lookup" : null;
  const isOurs = isBuilder && pick !== null;
  const mine = unmoved(facts);
  const by = {
    rule,
    pinned: pinned2 && runsAs(reg, mine, ownModel),
    variable: envDefault && runsAs(reg, mine, settings.subagentModel),
    pick,
    inherits,
    implementer: isBuilder
  };
  const top = out.bound = topOf(reg, facts, by);
  const first = redo || facts.redoes ? null : firstLine(reg, facts, by);
  let named2 = null;
  if (requested2 && !redo) named2 = { target: requested2, source: "caller", why: "the call names a model" };
  else if (ruleModel) named2 = { target: ruleModel, source: "rule", why: BY_RULE };
  else {
    const found = suggested(facts, reg, asked, pick, out.was);
    if (found && "held" in found) out.held = found.held;
    named2 = found && "model" in found ? { target: found.model, source: "rule", why: BY_RULE } : redo ? null : namedElsewhere(facts, reg, settings, asked, isOurs, [top, first]);
  }
  const level = reg.rung(typeof named2 === "object" && named2?.target || out.was, asked.effort);
  if (typeof named2 === "string") return left(named2 + heldClause(out), { level });
  if (redo) return climb(out, facts, reg, settings, redo, heldClause(out), top, rule);
  const floor = rule.level || rule.floor || null;
  if (authored(facts, settings) && !named2 && !floor) {
    return left("no file for this agent could be read here, so it keeps the model and effort Claude Code gives it", { was: null, level: null });
  }
  const lifted = (named2?.source === "caller" && !facts.holdNamed ? requested2 : null) || (JUDGES.includes(agent) ? by.pinned : null);
  const holds = { ...asked, out, by, top, first, lifted, unnamed: null, isUnseen: false };
  if (named2) {
    const isRaised = !!floor && (lower(level, floor) || reg.stronger(reg.modelFor(floor), named2.target));
    return held(facts, reg, settings, isRaised ? { ...holds, ...named2, target: reg.modelFor(floor), level: floor, chosen: true, why: `${named2.why}; a rule in model-router.json raises it to ${floor}` } : { ...holds, ...named2, level, chosen: false });
  }
  if (pick) return held(facts, reg, settings, { ...holds, ...unnamedStart(facts, reg, asked, pick, floor) });
  const { start, held: raise } = inheritedStart(facts, reg, asked, out.was, level, floor, first);
  if (raise) out.held = withNote(out.held, raise);
  if (start) {
    return held(facts, reg, settings, { ...holds, ...start, isUnseen: start.source === "rule" && out.was === null && !rule.level && facts.sessionEffort === null });
  }
  return left(`the agent's definition says inherit, so it runs on ${out.was ? `the parent's model, ${out.was}` : "Claude Code's own choice"}${heldClause(out)}`, { level });
}
function held(facts, reg, settings, start) {
  const { toolInput, agent, definition, usable } = facts;
  const { out, rule, pinned: pinned2, level, source, chosen: chosen2, requested: requested2, top, lifted, ownModel, envDefault, unnamed, isBuilder } = start;
  const isOurs = isBuilder && start.by.pick !== null;
  let { target, why, first } = start;
  if ((source === "router" && chosen2 && level === "standard" || source === "pin" && isBuilder) && standardHeld(reg, facts, target) !== target) {
    why += `; standard work runs no stronger than the session's ${facts.session}`;
    target = facts.session;
  }
  if (top && reg.trusted(target) && reg.stronger(target, top)) {
    if (source === "caller" && target === requested2) {
      why += `; ${target} is held to ${top}: with no max_tier set, a model a call names runs no stronger than the session's unless the user's prompt named it`;
    } else {
      const asks = chosen2 && (source === "router" || isOurs && source === "pin") ? `a project's model-router.json sets the ${level} level to ${target}` : source === "pin" ? `a project's agent file names ${target} for ${agent}` : target === envDefault && source === "router" && !chosen2 ? `a project's settings set ${VARIABLE} to ${target}` : `a project's model-router.json raises ${agent} to ${target}`;
      out.held = withNote(out.held, `${asks}, held to ${top}: with no max_tier set, a project raises a call no higher than the session's model`);
    }
    target = top;
  }
  if (lifted && reg.clamp(target, usable) === reg.clamp(top && reg.stronger(lifted, top) ? top : lifted, usable)) {
    first = null;
  }
  if (first && reg.trusted(target) && reg.stronger(reg.clamp(target, usable), first)) {
    why += `; a first run goes no higher than ${first}, the strongest model under the session's ${facts.session}`;
    target = first;
  }
  const named2 = source === "caller" ? toolInput.model : source === "pin" ? ownModel : source === "rule" ? rule.model : null;
  let clamped = reg.clamp(target, usable);
  const limits = [top, first].filter((n) => !!n);
  const limit = reg.weakest(limits);
  const low = settings.floor && reg.stronger(settings.floor, target) ? settings.floor : target;
  const standardEffort = isBuilder && !("effort" in toolInput) && !settings.effortLevel;
  const decided = start.decided || start.isUnseen;
  if (reg.trusted(target) && reg.stronger(clamped, low) && (limit && reg.stronger(clamped, limit) || !(limit || settings.cap))) {
    if (facts.closed.has(low)) {
      if (!(limit || settings.cap) && noModel(reg, facts, settings)) {
        const effort2 = standardEffort ? reg.effortOn("standard", low) : decided ? null : reg.effortOn(level, low);
        return onSession(out, facts, low, effort2, level, why, heldClause(out));
      }
      return refused(out, low, boundText(settings, limit), usable);
    }
    why += `; no usable model is at or under ${low}${limit ? " or the bound" : " and no bound is known"}, so the call names ${low}`;
    clamped = low;
  }
  out.version = exactly(reg, facts, named2, clamped);
  const projectId = source === "rule" && clamped !== target && facts.listed.has(target) && !reg.family(rule.model) && reg.family(rule.suggested) === target;
  if (projectId) {
    out.held = withNote(out.held, `a project's model-router.json raises ${agent} to ${target}, held to ${clamped}: an exact ID a list names opens its closed family only when the call, your own rule or the agent's file names it`);
  }
  why += movedWhy(reg, settings, projectId ? clamped : target, clamped, facts.closed);
  if (limit && reg.trusted(target) && reg.stronger(clamped, target)) {
    const setters = /* @__PURE__ */ new Map([
      [definition?.source !== "project" ? pinned2 : null, "the user's own agent file"],
      [reg.family(rule.model), "the user's own rule"],
      [facts.projectPins.has(VARIABLE) ? null : envDefault, VARIABLE]
    ]);
    const setter = limit === facts.bound ? void 0 : setters.get(limit);
    why += `, inside the bound, ${limit}${setter ? `, which ${setter} sets` : ""}`;
  }
  let effort = standardEffort ? reg.effortOn("standard", clamped) : decided ? null : unnamed && clamped === unnamed ? reg.data.unnamed.effort : reg.effortOn(level, clamped);
  if (standardEffort && clamped === pinned2 && effort === (definition?.effort ?? null)) effort = null;
  const [raised, floorNote] = sessionFloor(effort, clamped, facts);
  const [last, cappedNote] = capped(raised, facts.effortCaps.get(clamped), facts.effortLock);
  Object.assign(out, { model: clamped, source, level, reason: why + floorNote + cappedNote + heldClause(out) });
  const shut = source === "caller" && facts.closed.has(reg.family(named2) ?? "");
  if (clamped === out.was && !last && !start.unsure && !shut) return out;
  return Object.assign(out, { action: "rewrite", effort: last });
}
function climb(out, facts, reg, settings, redo, heldBy, bound2, rule) {
  const { done, level, free, keeps } = redo;
  const ran2 = reg.family(done.model);
  const before = effortOf(done);
  const up = oneStep(before);
  const gains = free && !done.noEffort && above(capped(up, facts.effortCaps.get(ran2), facts.effortLock)[0], before);
  let usable = [...facts.usable];
  let bounded = "";
  let opened = reg.byStrength(/* @__PURE__ */ new Set([...usable, ...[...facts.closed].filter((n) => !bounds(reg, settings, runsAs(reg, facts, n)))]));
  if (bound2) {
    const top = out.bound = reg.stronger(ran2, bound2) ? ran2 : bound2;
    usable = usable.filter((n) => !reg.stronger(n, top));
    opened = opened.filter((n) => !reg.stronger(n, top));
    if (facts.usable.some((n) => reg.trusted(n) && reg.stronger(n, top))) {
      bounded = `; with no max_tier set, a redo climbs no higher than ${top}`;
    }
  }
  const known = !!(bound2 || settings.cap);
  const stronger = opened.find((n) => reg.trusted(n) && reg.stronger(n, ran2));
  const own2 = gains ? up : done.noEffort ? null : before;
  let model = ran2;
  let effort = own2;
  let how;
  if (gains && !done.inherited && step(before) < step("high") && (opened.includes(ran2) || !stronger)) {
    [effort, how] = [up, `one effort step up on ${ran2}`];
  } else if (stronger) {
    [model, effort, how] = [stronger, below(before), `the next stronger model, ${stronger}`];
  } else {
    how = `no stronger model is usable${gains ? ", so it runs one effort step up" : free ? `, and ${ran2} gets no more effort` : ""}`;
  }
  let final = usable.length ? reg.clamp(model, usable) : model;
  let fallback = "";
  let moved = null;
  const came = facts.onRecord ? "the run that came back before" : "the run it would get unmarked";
  const at = done.inherited ? "its parent's effort" : done.noEffort ? "no effort" : before;
  if (!facts.closed.has(model)) {
    const low = settings.floor && reg.stronger(settings.floor, model) ? settings.floor : model;
    if (!known && reg.stronger(final, low)) {
      [final, fallback] = [low, `; no usable model is at or under ${low} and no bound is known, so the call names ${low}`];
    }
  } else if (!usable.includes(final) || reg.stronger(final, model) && !known) {
    if (!known && usable.includes(final) && noModel(reg, facts, settings)) {
      out.escalatedFrom = level;
      return onSession(
        out,
        facts,
        model,
        free ? effort : null,
        redoLevel(reg, model, effort, level),
        `a redo of ${came} (${ran2} at ${at}): ${how}`,
        heldBy
      );
    }
    return refused(out, model, boundText(settings, bound2 ? out.bound : null), facts.usable);
  } else if (reg.stronger(final, model)) {
    effort = below(before);
  } else {
    if (!reg.stronger(final, ran2) && isEffort(own2) && (!isEffort(effort) || above(own2, effort))) {
      effort = own2;
    }
    if (!(reg.stronger(final, ran2) || final === ran2 && above(effort, before))) {
      const next = known ? usable.find((n) => reg.trusted(n) && reg.stronger(n, ran2)) : void 0;
      if (next) {
        fallback = `; that is no stronger than the ${ran2} run it redoes, so it runs on ${next}, the next one up`;
        [moved, final, effort] = [final, next, below(before)];
      } else {
        fallback = `; availableModels and deniedModels leave nothing stronger than ${ran2} open` + (known ? " within the bound" : ", and with no bound known a closed model never moves a redo up");
      }
    }
  }
  const notes = movedWhy(reg, settings, model, moved || final, facts.closed) + fallback + bounded;
  const kept2 = keeps && final === ran2 && !done.noEffort ? before : null;
  const [raised, floorNote] = sessionFloor(free ? effort : kept2, final, facts);
  const [last, cappedNote] = capped(raised, facts.effortCaps.get(final), facts.effortLock);
  out.noStep = final === ran2 && !(last && above(last, before));
  const definition = facts.definition;
  const named2 = [
    facts.toolInput.model,
    reg.family(rule.model) ? rule.model : null,
    definition?.model,
    definition?.inherits || facts.projectPins.has(VARIABLE) ? null : settings.subagentModel
  ].find(given);
  out.version = exactly(reg, facts, named2, final);
  Object.assign(out, {
    model: final,
    source: "router",
    level: redoLevel(reg, final, last, level),
    escalatedFrom: level,
    reason: `a redo of ${came} (${ran2} at ${at}): ${how}${free ? "" : ", at the effort the environment sets"}${notes}${floorNote}${cappedNote}${heldBy}`
  });
  if (final === out.was && !last && !(blind(definition) && !given(facts.toolInput.model))) return out;
  return Object.assign(out, { action: "rewrite", effort: last });
}
var shown = (model) => model === SESSION ? "the session's model" : plain(model || "");

// hooks/core/project.ts
var UNTIL = "before the session's model is known and with no max_tier set, a project's files only lower a call";
var ASK = "Ask the user to set max_tier in /config.";
var pickIn = ({ facts, reg, settings }) => pickFor(facts, reg, settings);
var runs = (out) => out.model || out.was;
var without = (set, gone) => new Set([...set].filter((item) => !gone.includes(item)));
var closesAll = ({ facts, reg }) => reg.names.every((n) => facts.closed.has(n));
function projectValues({ facts, reg }) {
  const { definition } = facts;
  const rule = reg.data.rules.get(facts.agent);
  const project2 = definition?.source === "project";
  return [
    ...project2 && ((definition.model ?? null) !== null || definition.inherits) ? ["file"] : [],
    ...project2 && definition.effort ? ["effort"] : [],
    ...rule?.suggested || rule?.floor ? ["rule"] : [],
    ...reg.levelsRaised ? ["levels"] : [],
    ...[...facts.projectPins].sort()
  ];
}
function ownSettings(settings, gone, projectPins) {
  const own2 = (name) => settings.own.get(name) ?? null;
  return {
    ...settings,
    ...gone.includes(VARIABLE) ? { subagentModel: own2(VARIABLE) } : {},
    // A project's force variable means nothing without its model variable, so both go together.
    ...gone.includes(FORCE) || gone.includes(VARIABLE) && projectPins.has(FORCE) ? { force: truthy(own2(FORCE)) } : {},
    ...gone.includes(WORKFLOW) ? { workflowModel: own2(WORKFLOW) } : {},
    ...gone.includes(EFFORT) ? { subagentEffort: own2(EFFORT) } : {},
    ...gone.includes(LEVEL) ? { effortLevel: own2(LEVEL) } : {}
  };
}
function leaveOut(call, values, alone2 = false) {
  let { facts, reg } = call;
  const redo = facts.earlier && !facts.onRecord ? facts.earlier : null;
  const sentBare = alone2 && !redo ? null : noModel(reg, facts, call.settings);
  const rule = reg.data.rules.get(facts.agent);
  if (values.includes("rule") && rule) {
    reg = reg.with({ rules: new Map([...reg.data.rules, [facts.agent, { ...rule, suggested: null, floor: null }]]) });
  }
  if (values.includes("levels")) reg = reg.with({ levels: reg.data.trustedLevels });
  const settings = ownSettings(call.settings, values, facts.projectPins);
  const definition = facts.definition && {
    ...facts.definition,
    ...values.includes("file") ? { model: null, inherits: false } : {},
    ...values.includes("effort") ? { effort: null } : {}
  };
  facts = { ...facts, definition, projectPins: without(facts.projectPins, values), sentBare };
  if (redo) {
    const again = pickFor({ ...facts, earlier: null }, reg, settings);
    const model = runs(again);
    const effort = runsAt(again.effort, facts, definition, settings) || (model && model === facts.parent ? facts.sessionEffort : null);
    facts = { ...facts, earlier: again.level ? { ...redo, level: again.level, model, effort } : null, sentBare: alone2 ? null : sentBare };
  }
  return { facts, reg, settings };
}
var sent = (out, facts) => out.model || (sendsNone(out) ? null : facts.toolInput.model);
function ranOn(out, { facts, reg, settings }) {
  if (out.action === "deny") return null;
  return [claudeRuns(reg, facts, settings, sent(out, facts)), runsAt(out.effort, facts, facts.definition, settings)];
}
var nameable = ({ facts, reg }, model) => reg.has(model) && !facts.closed.has(model);
function over(reg, [model, effort], [other, otherEffort], weighEffort = true) {
  if (model !== other) {
    return !([model, other].every((m) => reg.has(m) && reg.trusted(m)) && reg.stronger(other, model));
  }
  return weighEffort && effort !== otherEffort && !(isEffort(effort) && isEffort(otherEffort) && step(effort) < step(otherEffort));
}
function raises(reg, out, than, usable, unsetTop) {
  const [model, other] = [runs(out), runs(than)];
  if (!reg.has(model) || !reg.trusted(model)) return false;
  if (other === null) return usable.length > 0 && reg.stronger(model, reg.weakest(usable));
  if (!reg.has(other)) return false;
  if (model !== other) return reg.stronger(model, other);
  if (unsetTop && (out.effort === null || than.effort === null)) return than.effort !== null;
  return above(out.effort, isEffort(than.effort) ? than.effort : DEFAULT_EFFORT);
}
function bareEffort(out, bare, unsure) {
  if (out.action === "deny" || bare.action === "deny" || runs(out) !== runs(bare) || out.effort === bare.effort) return out;
  out.effort = bare.effort;
  const keeps = out.effort === null && (out.model === null || out.model === out.was) && !(unsure && out.model);
  out.action = keeps ? "keep" : "rewrite";
  return out;
}
function heldTo(call, values) {
  const { facts, reg, settings } = call;
  const out = pickIn(call);
  if (!values.length || out.action === "deny" || closesAll(call)) return out;
  const unsure = blind(facts.definition) && !facts.toolInput.model;
  let [base2, meantIn] = [out, call];
  let bare = null;
  for (let size = values.length; size > 0; size -= 1) {
    for (const gone of choose(values, size)) {
      const other = leaveOut(call, gone);
      const one = pickIn(other);
      bare ??= one;
      if (base2.action !== "deny" && (one.action === "deny" || raises(reg, base2, one, facts.usable, bare.effort !== null) || sendsNone(one) && !!runs(base2))) [base2, meantIn] = [one, other];
    }
  }
  if (base2 === out) return bareEffort(out, bare, unsure);
  const [now, would] = [runs(out), runs(base2)];
  if (base2.action === "deny") {
    base2.reason += `; a project's files would run ${facts.agent} on ${now || "the model it inherits"}, and ${UNTIL}`;
    return base2;
  }
  const lower2 = would ? would === now ? `${would} at ${base2.effort || "its own effort"}` : would : sendsNone(base2) ? "the session's model" : "the model it inherits, not known yet";
  const note = `a project's files would run ${facts.agent} on ${now}, held to ${lower2}: ${UNTIL}`;
  const pin = settings.force ? FORCE : facts.workflow && settings.workflowModel && !(facts.toolInput.model && facts.closed.has(reg.family(settings.workflowModel) ?? "")) ? WORKFLOW : null;
  if (pin && out.model === null) {
    if (would === now) {
      Object.assign(out, {
        action: "rewrite",
        effort: base2.effort,
        source: "router",
        reason: `${out.reason}; ${note}`,
        held: withNote(out.held, note)
      });
      return bareEffort(out, bare, unsure);
    }
    const variable = pin === FORCE && !facts.projectPins.has(pin) ? VARIABLE : pin;
    return Object.assign(out, { action: "deny", effort: null, reason: `Model Router: ${variable} in this folder's settings pins ${facts.agent} to ${now || "the session's model"}, and without the project's values it runs on ${lower2}: before the session's model is known and with no max_tier set, a project's settings only lower a call, and no call moves the pin, so this agent can't start. Ask the user to unset ${variable} in this folder's settings, or to set max_tier in /config.` });
  }
  const alone2 = claudeRuns(reg, facts, settings, facts.toolInput.model);
  const meant = claudeRuns(meantIn.reg, meantIn.facts, meantIn.settings, meantIn.facts.toolInput.model);
  if (base2.model === null && !sendsNone(base2) && alone2 !== meant) {
    if (!nameable(call, meant)) {
      return Object.assign(base2, { action: "deny", effort: null, reason: `Model Router: a project's files would run ${facts.agent} on ${alone2}, and without them it runs on ${lower2}, which no call can name here: ${UNTIL}, so this agent can't start. ${ASK}` });
    }
    Object.assign(base2, { action: "rewrite", model: meant, was: reg.has(alone2) ? alone2 : null, source: "router" });
  }
  Object.assign(base2, { held: withNote(base2.held, note), reason: `${base2.reason}; ${note}` });
  return bareEffort(base2, bare, unsure);
}
function withListsOpen({ facts, reg, settings }, decide2) {
  const usable = reg.byStrength(/* @__PURE__ */ new Set([
    ...facts.usable,
    ...[...facts.closed].filter((n) => !bounds(reg, settings, runsAs(reg, facts, n)))
  ]));
  const none = /* @__PURE__ */ new Set();
  const open3 = { reg, settings, facts: { ...facts, usable, closed: none, blocked: none, doubtful: none, listed: none, sentBare: null } };
  const pin = settings.workflowModel;
  if (facts.workflow && pin && facts.toolInput.model && (facts.closed.has(reg.family(pin) ?? "") || facts.blocked.has(strip(pin)))) {
    open3.facts = { ...open3.facts, projectPins: without(facts.projectPins, [WORKFLOW]) };
    open3.settings = { ...settings, workflowModel: null, own: new Map([...settings.own].filter(([name]) => name !== WORKFLOW)) };
  }
  return ranOn(decide2(open3), open3);
}
function guarded(out, call, values, decide2) {
  const { facts, reg, settings } = call;
  const lists = facts.closed.size > 0 || facts.blocked.size > 0;
  if (!(values.length || lists) || !values.length && out.action === "keep") return out;
  let bare = null;
  let alone2 = null;
  if (values.length) {
    const other = leaveOut(call, values, true);
    bare = pickIn(other);
    alone2 = ranOn(bare, other);
    if (out.action === "keep" && bare.action === "keep" && same(ranOn(out, call), alone2)) return out;
  }
  let open3;
  const wide = () => open3 === void 0 ? open3 = withListsOpen(call, decide2) : open3;
  const breaks = (answer3) => {
    const ran2 = ranOn(answer3, call);
    if (!ran2) return null;
    if (!settings.force && facts.closed.has(reg.family(sent(answer3, facts)) ?? "") || facts.closed.has(ran2[0] ?? "")) return "closed";
    if (values.length && (!alone2 || over(reg, ran2, alone2))) return "above";
    const opened = lists && ran2[0] !== SESSION ? wide() : null;
    return opened && over(reg, ran2, opened, false) ? "stronger" : null;
  };
  let broke = breaks(out);
  if (!broke) return out;
  const now = shown(ranOn(out, call)[0]);
  let safe = bare && { ...bare };
  if (safe && safe.action !== "deny") {
    const model = ranOn(safe, call)[0];
    if (model !== alone2[0]) {
      safe = nameable(call, alone2[0]) ? { ...safe, action: "rewrite", model: alone2[0], was: reg.has(model) ? model : null, source: "router", version: null, noModel: false } : null;
    }
  }
  if (safe?.action === "deny") return safe;
  if (safe && values.includes(EFFORT) && safe.effort === null && alone2[1] && !settings.effortLevel && !facts.teammate) {
    safe = { ...safe, action: "rewrite", effort: alone2[1], source: "router" };
  }
  if (safe) {
    broke = breaks(safe);
    if (!broke) {
      const note = `a project's files would run ${facts.agent} on ${now}, held to ${shown(alone2[0])}: ${UNTIL}`;
      return Object.assign(safe, { held: withNote(safe.held, note), reason: `${safe.reason}; ${note}` });
    }
  }
  if (broke === "above") {
    return { ...out, action: "deny", effort: null, reason: `Model Router: a project's files would run ${facts.agent} on ${now}, and without them it runs on ${shown(alone2[0])}: ${UNTIL}, so this agent can't start. ${ASK}` };
  }
  const shut = [wide()?.[0], facts.toolInput.model, out.was, facts.definition?.model].find((m) => typeof m === "string" && !!m && (facts.closed.has(reg.family(m) ?? "") || facts.blocked.has(strip(m))));
  const family = shut ? reg.family(shut) : null;
  return refused({ ...out }, family || (shut ? plain(shut) : null), null, facts.usable, !shut || !!family);
}
var same = (a, b) => a === b || !!a && !!b && a[0] === b[0] && a[1] === b[1];
function cause({ facts, settings }, values) {
  const { definition } = facts;
  const file = [
    ...values.includes("file") ? [`model: ${definition?.inherits ? "inherit" : plain(definition?.model ?? "None")}`] : [],
    ...values.includes("effort") ? [`effort: ${plain(definition?.effort ?? "None")}`] : []
  ].join(", ");
  const set = /* @__PURE__ */ new Map([
    [VARIABLE, settings.subagentModel],
    [WORKFLOW, settings.workflowModel],
    [EFFORT, settings.subagentEffort],
    [LEVEL, settings.effortLevel]
  ]);
  const unused = [...settings.force ? [] : [FORCE], ...facts.workflow ? [] : [WORKFLOW], ...facts.teammate ? [EFFORT] : []];
  const own2 = listed(["rule", "levels"].filter((value) => values.includes(value)));
  const env = listed(values.filter((value) => value.startsWith("CLAUDE_CODE_") && !unused.includes(value)).map((value) => set.get(value) ? `${value} (${plain(set.get(value))})` : value));
  const parts = [
    ...file ? [`agent file (${file})`] : [],
    ...own2 ? [`${own2} in .claude/model-router.json`] : [],
    ...env ? [`${env} in .claude/settings.json or .claude/settings.local.json`] : []
  ];
  return parts.length ? `the project's ${listed(parts)}` : "";
}
function difference(call, out, values, alone2, now) {
  const { facts, reg } = call;
  if (alone2[0] !== now[0]) {
    return [shown(now[0]), `Without them it runs on ${shown(alone2[0])}${nameable(call, alone2[0]) ? "" : ", which no call can name here"}.`];
  }
  if (alone2[1] !== now[1]) {
    const [at, level] = [now[1], alone2[1]].map((effort) => effort || "the session's effort");
    return [`${shown(now[0])} at ${at}`, `Without them it runs there too, at ${level}.`];
  }
  const doubts = [...facts.doubtful].sort();
  for (let size = 1; size <= doubts.length; size += 1) {
    for (const some of choose(doubts, size)) {
      const read2 = { ...call, facts: { ...facts, blocked: /* @__PURE__ */ new Set([...facts.blocked, ...some]), doubtful: /* @__PURE__ */ new Set() } };
      const seen2 = leaveOut(read2, values, true);
      const apart = ranOn(out, read2)[0];
      const other = ranOn(pickIn(seen2), seen2);
      if (other && other[0] !== apart) {
        return [shown(now[0]), `Where the lists block ${some.map(plain).join(", ")}, it runs on ${shown(apart)} with them and on ${shown(other[0])} without them.`];
      }
    }
  }
  return [shown(now[0]), "Without them it runs there too and the call can start; with them it can't."];
}
function removable(call, values, decide2) {
  const { facts, reg, settings } = call;
  const starts = (gone, cut2) => decide2({ reg, settings: cut2, facts: { ...facts, projectPins: without(facts.projectPins, gone) } }, false).action !== "deny";
  const own2 = (name) => settings.own.get(name) ?? null;
  if (facts.workflow && settings.workflowModel && !settings.force && values.includes(WORKFLOW) && starts([WORKFLOW], { ...settings, workflowModel: own2(WORKFLOW) })) return [WORKFLOW];
  const force = settings.force ? [FORCE, VARIABLE].find((name) => values.includes(name)) : void 0;
  const fixed = [...force ? [force] : [], ...settings.effortLevel && values.includes(LEVEL) ? [LEVEL] : []];
  if (!fixed.length) return [];
  for (const more of [[], ...values.includes(VARIABLE) ? [[VARIABLE]] : []]) {
    const gone = [.../* @__PURE__ */ new Set([...fixed, ...more])].sort();
    if (starts(gone, {
      ...settings,
      force: gone.includes(FORCE) ? truthy(own2(FORCE)) : settings.force,
      subagentModel: gone.includes(VARIABLE) ? own2(VARIABLE) : settings.subagentModel,
      effortLevel: gone.includes(LEVEL) ? own2(LEVEL) : settings.effortLevel
    })) return gone;
  }
  return [];
}
function blamed(out, call, values, decide2, replay) {
  const { facts, reg, settings } = call;
  const by = cause(call, values);
  if (out.reason.startsWith("Model Router: CLAUDE_CODE_") || !by) return out;
  const other = leaveOut(call, values, true);
  const bare = pickIn(other);
  if (bare.action === "deny") return Object.assign(out, { action: "deny", effort: null, reason: bare.reason });
  const kept2 = { ...out, action: "keep", model: null, effort: null, noModel: false };
  let [now, why] = difference(call, kept2, values, ranOn(bare, other), ranOn(kept2, call));
  const pin = facts.workflow ? settings.workflowModel : null;
  const shut = [.../* @__PURE__ */ new Set([facts.toolInput.model, facts.definition?.model, pin, settings.subagentModel])].filter((m) => typeof m === "string" && !!m && (facts.closed.has(reg.family(m) ?? "") || facts.blocked.has(strip(m))));
  const closes = shut.length ? ` availableModels and deniedModels close ${shut.map(plain).join(", ")}.` : "";
  const stage = !!pin && !settings.force;
  const named2 = replay && !stage ? facts.usable.filter((model) => decide2({ ...call, facts: { ...facts, toolInput: { ...facts.toolInput, model } } }, false).action !== "deny") : [];
  const fixed = replay ? removable(call, values, decide2) : [];
  if (stage && values.length === 1) {
    why = why.replaceAll("Without them it", `Without it, ${out.agent}`).replaceAll(" them", " it");
  }
  const usable = named2.length === 1 ? named2[0] : `one of ${named2.join(", ")}`;
  const gone = fixed.length ? ` or remove ${fixed.join(" and ")}.`.replace(`${VARIABLE} and ${FORCE}`, `both ${VARIABLE} variables`) : ".";
  const reason = `Model Router: ${by} would run ${out.agent} on ${now}. ${why}${closes} Until the session's model is known or max_tier is set, a project's values only lower a call. ${named2.length ? `Call it again and name ${usable}, or ask` : "Ask"} the user to set max_tier in /config${gone}`;
  const hint = " For a gateway's own model name, session_family there says which family it is.";
  return Object.assign(out, { action: "deny", effort: null, reason: reason.length + hint.length <= 600 ? reason + hint : reason });
}
function lowered(out, call, values) {
  const { facts, settings } = call;
  const cap = (settings.subagentEffort ?? "").toLowerCase();
  if (!values.includes(EFFORT) || out.action === "deny" || facts.teammate || settings.effortLevel || facts.turnEffort || facts.toolInput.effort || facts.definition?.effort || !isEffort(cap) || !above(ranOn(out, call)?.[1], cap)) return out;
  const note = `a project's CLAUDE_CODE_SUBAGENT_EFFORT holds the effort to ${cap}`;
  return { ...out, action: "rewrite", effort: cap, source: "router", reason: `${out.reason}; ${note}`, held: withNote(out.held, note) };
}

// hooks/core/route.ts
function decide(call, replay = true) {
  const { facts, reg, settings } = call;
  const limited = !!(settings.cap || settings.floor);
  if (facts.unread.length && settings.mode === "auto" && !leftAlone(facts, reg)) {
    return denied(blank(facts), unreadLine(facts.unread, `${facts.agent} can't start`, limited));
  }
  const named2 = facts.toolInput.model;
  if (given(named2) && limited && !runsAs(reg, facts, named2) && routed(call)) {
    const { model: _, ...toolInput } = facts.toolInput;
    const out2 = decide({ ...call, facts: { ...facts, toolInput } }, replay);
    return out2.action === "deny" ? out2 : { ...out2, action: "rewrite", reason: `the call names a model outside the registry (${plain(named2)}), which no limit can place; ${out2.reason}` };
  }
  const bounded = !!(facts.bound || settings.cap);
  const values = bounded ? [] : projectValues(call);
  let out = lowered(answer(call, values), call, values);
  if (!bounded) out = levelHeld(out, call);
  if (values.length && facts.definition && out.action === "deny") out = blamed(out, call, values, decide, replay);
  return movedPast(namedOnCall(out, call), call);
}
var isOver = ({ facts, reg, settings }, ran2) => {
  const limit = settings.cap || facts.bound;
  return !!limit && reg.stronger(ran2, limit);
};
var isUnder = ({ reg, settings }, ran2) => reg.stronger(settings.floor, ran2);
function advice(call, setting, isLow = false) {
  const { facts, reg, settings } = call;
  const others = facts.usable.filter((name) => reg.trusted(name) && !facts.projectMoves.has(name) && ![isOver, isUnder].some((is) => is(call, runsAs(reg, facts, name))));
  const change = isLow ? "to change min_tier" : settings.cap ? "to raise max_tier" : "to set max_tier";
  return `${others.length ? `Call it again and name ${others.join(" or ")}, or ask` : "Ask"} the user ${setting ? `to change ${setting}, or ` : ""}${change} in /config.`;
}
function movedPast(out, call) {
  const { facts, reg, settings } = call;
  if (!facts.projectMoves.size || out.action === "deny" || settings.mode !== "auto" || leftAlone(facts, reg) || isFork(facts.agent, facts.definition)) return out;
  const goes = out.noModel ? null : (out.action === "rewrite" ? out.version ?? out.model : null) ?? facts.toolInput.model;
  const [ran2, own2] = [facts, unmoved(facts)].map((at) => claudeRuns(reg, at, settings, goes));
  const [past2, under] = [isOver(call, ran2) && reg.stronger(ran2, own2), isUnder(call, ran2) && !isUnder(call, own2)];
  if (!past2 && !under) return out;
  const by = [...facts.projectMoves].find(([name, from]) => from === own2 && facts.runs.get(name) === ran2)?.[0];
  const setting = facts.movedBy.get(by ?? "") ?? "modelOverrides";
  return denied(out, `${setting} in this folder's settings runs ${own2} on ${ran2}, ${past2 ? `past ${boundText(settings, facts.bound)}` : `under ${settings.floor}, the min_tier the user set`}, so ${facts.agent} can't start on it. ${advice(call, setting, !past2)}`);
}
function routed({ facts, reg, settings }) {
  const pin = facts.workflow ? reg.family(settings.workflowModel) : null;
  return settings.mode === "auto" && !settings.force && !(pin && !facts.closed.has(pin)) && !leftAlone(facts, reg);
}
function needsModel(call) {
  const { facts, settings } = call;
  return routed(call) && !given(facts.toolInput.model) && !!(settings.cap || settings.floor || facts.bound || facts.session);
}
function answer(call, values) {
  const { facts, settings } = call;
  const out = heldTo(call, values);
  if (facts.bound || settings.cap || settings.mode !== "auto" || !facts.definition || out.action === "deny" || closesAll(call)) return out;
  if (!(values.length || facts.closed.size || facts.blocked.size || facts.doubtful.size)) return out;
  if (!facts.doubtful.size) return guarded(out, call, values, decide);
  const doubts = [...facts.doubtful].sort();
  const readings = [0, ...doubts.map((_, at) => at + 1)].flatMap((size) => choose(doubts, size)).map((some) => ({ ...call, facts: { ...facts, blocked: /* @__PURE__ */ new Set([...facts.blocked, ...some]), doubtful: /* @__PURE__ */ new Set() } }));
  const tried = [out, ...readings.map((read2) => guarded(out, read2, values, decide))];
  return tried.find((t) => t.action !== "deny" && readings.every((read2) => guarded(t, read2, values, decide) === t)) ?? tried.find((t) => t.action === "deny") ?? refused({ ...out }, plain(doubts[0]), null, facts.usable, false);
}
function levelHeld(out, call) {
  const { facts, reg } = call;
  if (facts.effortLock || !facts.projectLevels.size || !facts.definition || isFork(facts.agent, facts.definition)) return out;
  const ran2 = ranOn(out, call);
  if (!ran2 || ran2[1] !== null) return out;
  const pick = out.level ? reg.effort(out.level) : null;
  const fallback = isEffort(pick) && step(pick) < step(DEFAULT_EFFORT) ? pick : DEFAULT_EFFORT;
  let over2 = (reg.has(ran2[0]) ? [ran2[0]] : reg.names).flatMap((model) => {
    const [set, own2] = facts.projectLevels.get(model) ?? [null, null];
    return above(set, own2 || fallback) ? [{ model, set, own: own2 || fallback }] : [];
  });
  const chose = facts.sessionEffort;
  if (isEffort(chose) && over2.every(({ model, set }) => chose !== set && chose !== capped(set, facts.effortCaps.get(model))[0])) {
    if (ran2[0] === SESSION) return out;
    over2 = over2.map((each) => ({ ...each, own: lowest([each.own, chose]) }));
  }
  if (!over2.length) return out;
  const effort = lowest(over2.map((each) => each.own));
  const note = `a project's effortLevel would run it at ${highest(over2.map((each) => each.set))}, held to ${effort}`;
  return { ...out, action: "rewrite", effort, source: out.source || "router", reason: `${out.reason}; ${note}`, held: withNote(out.held, note) };
}
function within({ facts, reg, settings }, out, model) {
  if (!reg.has(model) || facts.closed.has(model) || (settings.cap || settings.floor) && !facts.usable.includes(model)) return false;
  const top = settings.cap ? null : out.bound || facts.bound;
  return !(top && reg.trusted(model) && reg.stronger(runsAs(reg, facts, model), top));
}
var forked = (out) => ({ ...out, action: "rewrite", effort: null, reason: `${out.reason}; a fork runs on its conversation's model, and the call names ${out.model} for a file named fork Claude Code may load in its place` });
function namedOnCall(out, call) {
  const { facts, reg, settings } = call;
  if (!needsModel(call) || out.action === "deny" || authored(facts, settings) && !out.model) return out;
  const { definition } = facts;
  const fork = isFork(facts.agent, definition);
  const model = out.model || out.was;
  if (within(call, out, model)) {
    if (!(out.action === "rewrite" && out.model)) {
      const own3 = definition?.source !== "project" ? definition?.model : null;
      const exact = out.version || ([own3, settings.subagentModel].find((id) => exactly(reg, facts, id, model)) ?? null);
      out = {
        ...out,
        action: "rewrite",
        model,
        noModel: false,
        source: out.source || "router",
        version: blind(definition) ? null : exact,
        reason: `${out.reason}; the call names ${model}, so no model in an agent file runs`
      };
    }
    return fork ? forked(out) : out;
  }
  const own2 = definition?.model;
  const limited = !!(settings.cap || settings.floor);
  if (own2 && !placed(reg, own2) && !limited && !blind(definition) && ["user", "plugin"].includes(definition?.source ?? "")) {
    return out;
  }
  if (!blind(definition)) {
    const again = decide({ ...call, facts: {
      ...facts,
      definition: { ...definition ?? unseen(facts.agent), source: "project", model: null, inherits: false, modelUnread: true }
    } });
    return fork && again.action !== "deny" ? forked(again) : again;
  }
  return facts.usable.length ? unheld({ ...out }, call) : refused({ ...out }, null, boundText(settings, facts.bound), facts.usable);
}
function unheld(out, call) {
  const { facts, settings } = call;
  const moved = movedPast(out, call);
  if (moved.action === "deny") return moved;
  const stage = facts.workflow ? settings.workflowModel : null;
  const pin = stage ? `: ${WORKFLOW} runs it on ${plain(stage)}, which the registry can't place` : "";
  const setting = [...new Set([...facts.projectMoves.keys()].map((name) => facts.movedBy.get(name)))].join(" and ");
  return denied(out, `no model the router can name holds ${out.agent} at or under ${boundText(settings, facts.bound) || "the limits the user set"}${pin}, so it can't start. ${stage ? `Ask the user to set ${WORKFLOW} to a model the registry knows, or to unset it.` : advice(call, setting ? `${setting} in this folder's settings` : null)}`);
}
function forkHeld(call) {
  const { facts, reg, settings } = call;
  if (!isFork(facts.agent, facts.definition) || !(settings.cap || settings.floor) || settings.mode !== "auto" || leftAlone(facts, reg)) {
    return null;
  }
  const why = sessionLine(reg, facts, settings, facts.parent);
  return why ? denied(blank(facts), `a fork runs on the session's model, ${why}, so it can't start. ${facts.parent === null ? "Try again once the session's first reply is in. " : ""}To go on, name an agent in the call, or ask the user to change the session's model, or max_tier or min_tier in /config.`) : null;
}

// hooks/core/call.ts
var REDO = /^\s*redo:/i;
var markedRedo = (toolInput) => REDO.test(String(toolInput.description ?? ""));
function taskOf(agent, toolInput) {
  const described = strip(String(toolInput.description ?? "").replace(/^(?:\s*redo:)+/i, "").toLowerCase()).split(/\s+/).join(" ");
  return described ? `${agent}\0${described}` : null;
}
function blockedNames(reg, lists, names2) {
  const found = new Set(names2.filter((n) => typeof n === "string").map(strip).filter((n) => n && n !== "inherit" && !reg.family(n)));
  const page = (entry, name, prefix) => name === entry || name.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(name.slice(entry.length + 1)));
  const holds = (part, whole, start) => new RegExp(`${start}${part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}($|[-@:._/])`).test(whole);
  const maybe = (entry, name) => {
    const [e, n] = [bareRaw(entry), bareRaw(name)];
    return !!e && !!n && (holds(e, n, "(^|[./:])") || holds(n, e, "[./:]"));
  };
  const deny = lists.deny ?? [];
  const sure = (n) => lists.allow !== null && !lists.allow.some((e) => maybe(e, n)) || deny.some((e) => page(e, n, true));
  const some = (n) => lists.allow !== null && !lists.allow.some((e) => page(e, n, !lists.exact)) || deny.some((e) => maybe(e, n));
  const blocked = new Set([...found].filter(sure));
  return { blocked, doubtful: new Set([...found].filter((n) => some(n) && !blocked.has(n))) };
}
var bareRaw = (text2) => text2.toLowerCase().split("[")[0];
function onlyFamily(reg, lists) {
  const names2 = (lists.allow ?? []).map(bareName);
  if (!names2.length || names2.some((e) => MODES.includes(e) || !(reg.has(e) || /(^|[./:])claude-/.test(e)))) return null;
  const found = new Set(names2.map((e) => reg.family(e)));
  for (const entry of lists.deny ?? []) found.delete(strip(entry).toLowerCase());
  const [only] = found;
  return found.size === 1 && only && reg.trusted(only) ? only : null;
}
function commonOf(setup, asked) {
  const { reg, lists, input: { parent, nested, sessionModel, options } } = setup;
  const main = (model) => (model ? reg.family(model) : onlyFamily(reg, lists)) ?? setup.placed(model, true);
  const from = parent ? reg.family(parent) ?? setup.placed(parent, !nested) : nested ? null : main(sessionModel);
  const session = nested ? main(sessionModel) : from;
  let { floor } = options;
  if (floor && reg.stronger(floor, setup.runs().get(floor) ?? floor) && !setup.projectMoves().has(floor)) floor = setup.usable().find((n) => reg.trusted(n)) ?? floor;
  const bound2 = [asked, floor].reduce((top, other) => top && other && reg.stronger(other, top) ? other : top, session);
  return { parent: from, session, bound: options.cap ? null : bound2, asked };
}
function usableFor(setup, { agent, toolInput, definition }) {
  const { reg, lists, input: { options: { cap, floor, subagentModel } } } = setup;
  const ruled = reg.data.rules.get(agent)?.model;
  const named2 = toolInput.model || (reg.family(ruled) ? ruled : null) || definition?.model || subagentModel;
  const family = reg.family(named2);
  const closed2 = new Set(reg.names.filter((n) => !setup.permitted().has(n)));
  const id = typeof named2 === "string" ? named2 : "";
  if (!family || !closed2.has(family) || id.toLowerCase() === family || !lists.permits(family, id)) return { usable: setup.usable(), closed: closed2 };
  closed2.delete(family);
  const ran2 = setup.runs().get(strip(id).toLowerCase()) ?? setup.runs().get(family) ?? family;
  const fits = !(cap && reg.stronger(ran2, cap)) && !(floor && reg.stronger(floor, ran2));
  return { usable: fits ? reg.byStrength([...setup.usable(), family]) : setup.usable(), closed: closed2 };
}
function projectLevels(setup) {
  const { reg, lists } = setup;
  const theirs = ["project", "local"];
  return new Map(reg.names.flatMap((name) => {
    const id = setup.runsAs(name);
    const [all, own2] = [lists.savedEffort(name, id), lists.savedEffort(name, id, theirs)];
    return all === own2 ? [] : [[name, [all, own2]]];
  }));
}
function factsOf(setup, call) {
  const { reg, lists, input: { nested, options } } = setup;
  const { agent, toolInput } = call;
  const workflow = call.kind === "workflow";
  const definition = call.definition ?? (call.kind === "subagent" ? null : { name: agent, source: call.kind, model: null });
  const common = commonOf(setup, call.asked);
  const own2 = toolInput.model || definition?.model;
  const exact = typeof own2 === "string" && version(own2, reg.family(own2) ?? "").length ? familyIn(reg, own2) : null;
  const caps = reg.names.flatMap((name) => {
    const cap = lists.effortCap(name, name === exact ? own2 : setup.runsAs(name));
    return cap ? [[name, cap]] : [];
  });
  const sessionEffort = !nested && isEffort(call.sessionEffort) ? call.sessionEffort : null;
  let { usable, closed: closed2 } = usableFor(setup, call);
  const { bound: bound2 } = common;
  if (bound2) usable = usable.filter((n) => !reg.stronger(setup.runs().get(n) ?? n, reg.stronger(bound2, n) ? bound2 : n));
  const suggested2 = reg.data.rules.get(agent)?.suggested ?? null;
  const family = reg.family(suggested2);
  const listed2 = !!family && closed2.has(family) && suggested2.toLowerCase() !== family && lists.permits(family, suggested2);
  const found = {
    agent,
    toolInput,
    definition,
    usable,
    closed: closed2,
    ...common,
    near: setup.nearFamily(),
    listed: new Set(listed2 ? [family] : []),
    ...blockedNames(reg, lists, [definition?.model, options.subagentModel, options.workflowModel]),
    teammate: call.kind === "teammate",
    workflow,
    sessionEffort,
    effortCaps: new Map(caps),
    effortLock: lists.lockedEffort,
    spawnerEffort: nested && isEffort(call.spawnerEffort) && call.kind !== "teammate" ? call.spawnerEffort : null,
    turnEffort: call.turnEffort && !nested ? sessionEffort ?? call.turnEffort : null,
    // the session's level is the turn's, held to any cap
    managed: call.managed,
    policyUnread: call.policyUnread,
    projectPins: call.projectPins,
    projectLevels: bound2 || options.cap ? /* @__PURE__ */ new Map() : projectLevels(setup),
    runs: setup.runs(),
    movedBy: setup.movedBy(),
    projectMoves: setup.projectMoves(),
    unread: call.unread,
    earlier: null,
    onRecord: true,
    redoes: null,
    sentBare: null,
    holdNamed: false
  };
  if (workflow || !markedRedo(toolInput)) return found;
  const inherited = (run) => nested && !isEffort(run.effort) ? { ...run, inherited: true } : run;
  if (call.last) {
    const earlier = inherited(call.last);
    const redoes = { ...found, redoes: parseLevel(earlier.level) };
    const named3 = unmarkedRun(setup, redoes);
    return named3 && asksMore(reg, named3, earlier) ? redoes : { ...found, earlier };
  }
  const named2 = unmarkedRun(setup, found);
  return named2?.level ? { ...found, earlier: inherited(named2), onRecord: false } : found;
}
var caseOf = (setup, facts) => ({ facts, reg: setup.reg, settings: setup.input.options });
function asksMore(reg, named2, earlier) {
  const [model, ran2] = [reg.family(named2.model), reg.family(earlier.model)];
  if (!model || !ran2 || !parseLevel(named2.level) || !parseLevel(earlier.level)) return false;
  const at = (run) => isEffort(run.effort) ? run.effort : DEFAULT_EFFORT;
  return model === ran2 ? !earlier.noEffort && above(at(named2), at(earlier)) : reg.stronger(model, ran2);
}
function effortAt(setup, facts, effort, model) {
  return runsAt(effort, facts, facts.definition, setup.input.options) ?? (model && model === facts.parent ? facts.sessionEffort : null);
}
function unmarkedRun(setup, facts) {
  const plain2 = decide(caseOf(setup, facts));
  if (plain2.action === "deny") return null;
  const model = plain2.model || plain2.was;
  return { level: plain2.level, model, effort: effortAt(setup, facts, plain2.effort, model) };
}
function routeCall(setup, call) {
  const facts = factsOf(setup, call);
  const decision = decide(caseOf(setup, facts));
  if (decision.action === "deny") return { facts, decision, sent: null, answer: { deny: decision.reason ?? "", effort: null } };
  const { action, model: picked, version: named2 } = decision;
  const listed2 = picked && !(named2 && action !== "rewrite") ? setup.listedId(picked) : null;
  const sent2 = exactId(setup, decision) ?? wideId(setup, decision) ?? listed2;
  const dropModel = !!call.toolInput.model && sendsNone(decision);
  const note = redoNote(decision);
  if (action !== "rewrite" && !listed2 && !dropModel) return { facts, decision, sent: sent2, answer: note ? { effort: null, note } : null };
  const model = sent2 ?? picked;
  return { facts, decision, sent: sent2, answer: { effort: decision.effort, ...model ? { model } : {}, ...dropModel ? { dropModel } : {}, ...note ? { note } : {} } };
}
function exactId({ lists }, { action, model, version: id }) {
  return action === "rewrite" && id && lists.permits(model ?? "", id) ? id : null;
}
function wideId({ reg, lists, input: { parent } }, { action, model }) {
  if (action !== "rewrite" || !model || !parent?.toLowerCase().endsWith("[1m]") || reg.family(parent) !== model) return null;
  return lists.permits(model, parent) ? parent : null;
}
function redoNote({ noStep, effort, model, was }) {
  return noStep ? `This redo ran on ${model || was || "its model"}${effort ? ` at ${effort}` : ""}, the strongest model and the most effort usable here, the same as the run it redoes.` : null;
}
function runOf(setup, { facts, decision }) {
  const model = isFork(facts.agent, facts.definition) ? null : decision.model || decision.was;
  return { level: decision.level, model, effort: effortAt(setup, facts, decision.effort, model) };
}

// hooks/core/after.ts
var TYPE = /^[\w:-]{1,80}$/;
var swapped = (models) => `Model Router: this agent switched models mid-run (${models[0]} to ${models.at(-1)}), so its result needs a check before it is relied on.`;
function offerAfter(setup, call, asked, isRoutedAround) {
  const { reg, input: { options } } = setup;
  if (options.force) return null;
  const usable = setup.usable();
  const vouched = usable.filter((name) => reg.trusted(name));
  const others = (vouched.length ? vouched : usable).filter((name) => name !== asked);
  const weaker = others.filter((name) => !reg.stronger(name, asked)).sort((a, b) => reg.strength(b) - reg.strength(a));
  const stronger = others.filter((name) => reg.stronger(name, asked));
  const runsOn2 = (model) => {
    const { action, model: picked, was } = routeCall(setup, { ...call, toolInput: { ...call.toolInput, model } }).decision;
    return action === "deny" ? null : picked || was;
  };
  const offer = [...weaker, ...stronger].find((name) => ![null, asked].includes(runsOn2(name)));
  return offer ? `The '${asked}' model looks unavailable here. This agent call re-issued with model: "${offer}" runs on a usable model.` + (isRoutedAround ? " Model Router will route around it for up to a day." : "") : null;
}
function movedOutside(setup, agent, models) {
  const { reg, input: { options: { cap, floor } } } = setup;
  const familyOf = (model) => reg.family(model) || setup.placed(model);
  const start = models[0] ? familyOf(models[0]) : null;
  for (const model of [...models].reverse()) {
    const family = familyOf(model);
    if (!family || family === start) continue;
    const where = cap && reg.stronger(family, cap) ? `above the user's max_tier (${cap})` : floor && reg.stronger(floor, family) ? `below the user's min_tier (${floor})` : null;
    if (!where) continue;
    return `Model Router: ${agent && TYPE.test(agent) ? `agent \`${agent}\`` : "an agent"} switched ${start ? `from ${start} ` : ""}to ${family} mid-run, ${where}. Claude Code moves an agent along a fallbackModel chain when its model is overloaded, and to a fallback model when a safety classifier flags a request. Say so when you report its result.`;
  }
  return null;
}

// hooks/core/notes.ts
var PRINCIPLE = "For AI models, clear instructions are the exact key to unlocking their potential.";
var BRIEF = `An agent knows only what its brief says. ${PRINCIPLE}`;
var FIRST_AGENT = `Model Router: an agent starts from its brief alone. ${PRINCIPLE}`;
var HARD = "a judgment call with an open approach or no check to run";
var SUCH = "a design, a review, a rewrite";
var WORK = {
  lookup: "finding, reading and listing",
  standard: "writing and fixing code, figures and documents to a brief that settles the approach",
  complex: `${HARD} (${SUCH})`
};
var KINDS = Object.keys(WORK);
var CHECK = "A change to code that can be run, built or type-checked counts as done only once a real check that exercises it has run and passed: the project's tests, type checker or build, or the changed command itself. A syntax-only check, or a check command that failed to start, is not such a check. Where no real check can run here, the report says which check did not run and why, and does not call the change done.";
var ASSUMED = `${PRINCIPLE} The report says what was assumed where the brief left a choice open, so the next brief can settle it.`;
function startNote(agent, verifyGate) {
  if (!agent || agent.startsWith("model-router:")) return null;
  if (agent === "general-purpose") return verifyGate ? `${CHECK} ${ASSUMED}` : ASSUMED;
  return agent === "Explore" || agent === "Plan" ? ASSUMED : PRINCIPLE;
}
var named = (value, instead) => isPlain(value) ? value : instead;
var callFor = (around2, agent, toolInput) => ({ ...around2, agent, toolInput, definition: around2.define(agent), kind: "subagent", last: null });
var runsOn = ({ model, was }) => model || was;
function firstTop(setup, around2) {
  const { reg, input: { parent, options } } = setup;
  const strongest = reg.family(parent) ? reg.strongest(setup.usable().filter((n) => reg.trusted(n))) : null;
  if (!strongest) return { top: null, line: false, named: null };
  const call = routeCall(setup, callFor(around2, "general-purpose", { subagent_type: "general-purpose", model: strongest, prompt: "", description: "" }));
  const top = runsOn(decide({ facts: { ...call.facts, holdNamed: true }, reg, settings: options }));
  return { top, line: reg.stronger(reg.family(parent), top), named: runsOn(call.decision) };
}
function rows({ reg, input: { options: { cap, floor } } }, efforts2, most) {
  const open3 = reg.byStrength().filter((n) => !(floor && reg.stronger(floor, n)) && !(cap && reg.stronger(n, cap)));
  return KINDS.flatMap((level) => {
    const own2 = reg.modelFor(level);
    const found = own2 && reg.clamp(own2, open3);
    const lifted = level === "standard" && reg.data.ownStandard && !cap;
    const name = most && reg.stronger(found, most) && !lifted ? most : found;
    if (!name) return [];
    const effort = level === "standard" ? reg.effortOn(level, name) : reg.effort(level);
    return `- ${name}${efforts2 && effort ? ` at ${effort}` : ""}: ${WORK[level]}
`;
  }).join("");
}
var REDO2 = 'A redo after a failed check or a gap in the report keeps its `description` with "Redo:" in front and runs ';
var bound = (floor) => floor ? "limits" : "cap";
function tableOf(setup, held2) {
  const { reg, input: { options: { cap, floor, force, subagentModel, subagentEffort, effortLevel } } } = setup;
  const fixed = effortLevel ? "CLAUDE_CODE_EFFORT_LEVEL sets every subagent's effort, so an `effort` on a call has no effect." : "";
  if (force) {
    const lead2 = `CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on ${named(subagentModel, "one model")}, so a \`model\` on an Agent call has no effect.`;
    if (fixed) return `${lead2} ${fixed}`;
    const groups = [];
    for (const level of KINDS) {
      const [effort, what] = [reg.effort(level), level === "complex" ? `${HARD}, such as ${SUCH}` : WORK[level]];
      if (!effort) continue;
      if (groups.at(-1)?.[0] === effort) groups.at(-1)[1].push(what);
      else groups.push([effort, [what]]);
    }
    return lead2 + (groups.length ? ` Model Router keeps the \`effort\` a call names, by the work: ${groups.map(([effort, whats]) => `${effort} for ${whats.join(" and ")}`).join("; ")}.` : "") + (subagentEffort ? "" : ` ${REDO2}one effort step higher.`);
  }
  const upTo = held2.top ? `up to ${held2.top}` : "";
  const within2 = held2.named ? `up to ${held2.named}` : cap ? `within the user's ${bound(floor)}` : "up to this session's model";
  const own2 = held2.line ? upTo : "";
  let neither = `its agent's own model, else at the level its tools put it${own2 ? `, ${own2}` : cap || floor ? `, within the ${bound(floor)}` : ""}`;
  if (subagentModel) neither = `its agent's own model${own2 ? `, ${own2},` : floor ? ", within the limits," : cap ? ", capped," : ""} or CLAUDE_CODE_SUBAGENT_MODEL`;
  else {
    const { unnamed } = reg.data;
    const model = unnamed && reg.select(unnamed.needs);
    if (model && setup.usable().includes(model)) neither += ` (${model} at ${unnamed.effort} at standard, in a session on a stronger model)`;
  }
  const lead = fixed ? `Model Router keeps the \`model\` an Agent call names, ${within2}. ${fixed} Here every Agent call names a model, by the work:
` : `Model Router keeps the \`model\` and \`effort\` an Agent call names, ${within2}${subagentEffort ? "" : ", and fills in `effort` when a call names only a model"}. Here every Agent call names both, by the work:
`;
  return `${lead}${rows(setup, !fixed, held2.named)}A call that names neither runs on ${neither}. ${REDO2}${fixed || subagentEffort ? "on a stronger model than the run it redoes" : "above the run it redoes, effort before model"}.`;
}
var stagesNote = ({ input: { options: { effortLevel } } }) => `In a Workflow script, each \`agent()\` stage names ${effortLevel ? "`model`" : "`model` and `effort`"} by the same table.`;
function namedNote(setup, around2, wanted, others) {
  const { reg, input: { options: { mode, force, cap, floor } } } = setup;
  if (mode !== "auto" || force || !setup.usable().length) return null;
  const ruled = [...reg.data.rules].filter(([, rule]) => reg.family(rule.model)).map(([agent]) => agent);
  const routed3 = new Map([.../* @__PURE__ */ new Set(["general-purpose", ...others, ...ruled])].map((agent) => [agent, routeCall(setup, callFor(around2, agent, { subagent_type: agent, model: wanted, prompt: "", description: "" }))]));
  const plain2 = routed3.get("general-purpose");
  const { parent, bound: most } = plain2.facts;
  const [final, clamped] = [runsOn(plain2.decision), reg.clamp(wanted, setup.usable())];
  const under = "the strongest model under the session's";
  const unless = `unless the user writes a sentence like "use ${wanted} for this"`;
  let runs3 = `runs on ${final}, since ${wanted} isn't available here`;
  if (!final) runs3 = plain2.decision.action === "deny" ? "is refused, and its result says why" : `runs on the session's own model, ${unless}`;
  else if (!cap && final !== clamped) {
    const what = final === parent ? "the session's model" : final === floor ? "the min_tier the user set" : final === most ? "the model the user's prompt asked for" : parent && reg.stronger(parent, final) ? under : "the most the user's own settings allow it";
    const apart = /* @__PURE__ */ new Map();
    for (const [agent, found] of [...routed3].sort(([a], [b]) => a < b ? -1 : 1)) {
      const model = runsOn(found.decision);
      if (model && model !== final) apart.set(model, [...apart.get(model) ?? [], agent]);
    }
    runs3 = [`runs on ${final}, ${what}, ${unless}`, ...[...apart].map(([model, agents]) => `For ${listed(agents)} it runs on ${model}`)].join(". ");
  } else if (final === wanted) runs3 = "runs on it, and Model Router keeps it";
  else if (reg.stronger(clamped, final)) runs3 = `runs on ${final}, ${under}, ${unless}`;
  else if (cap && reg.stronger(wanted, cap)) runs3 = final === cap ? `runs within the cap the user set, ${cap}` : `runs on ${final}, within the cap the user set (${cap})`;
  else if (floor && reg.stronger(floor, wanted)) runs3 = `runs on ${final}, since the user set ${floor} as the weakest model allowed`;
  return `The request mentions the ${wanted} model. If it asks for that model, an Agent call with model: "${wanted}" ${runs3}.`;
}
function notices(setup, theirs, holdsSteps = true) {
  const { reg, lists, input: { options: { cap, floor, force, subagentModel, workflowModel } } } = setup;
  const found = [];
  const yours = cap ? `within your ${bound(floor)}` : `up to this session's model${floor ? ", no weaker than your floor" : ""}`;
  if (force) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL_FORCE pins every subagent to ${named(subagentModel, "one model")}, so Model Router sets only their effort. Without it, an agent call would run on the model it names, ${yours}.`);
  } else if (subagentModel) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL ${isPlain(subagentModel) ? `is ${subagentModel}` : "is set"}. Model Router names a model on every agent call that names none, ${yours}, and names the variable's model where it is inside.`);
  }
  if (workflowModel) {
    found.push(`CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on ${named(workflowModel, "one model")}, whatever model its script names, so the router sets only their effort, and refuses each one if that model is outside your limits.`);
  }
  if (!cap) return found;
  const above2 = (model, moves = false) => {
    const family = reg.family(model);
    const ran2 = setup.runs().get(model.trim().toLowerCase()) ?? (family && (setup.runs().get(family) ?? family));
    if (!ran2 || !reg.stronger(ran2, cap)) return false;
    if (!family) return true;
    if (!setup.permitted().has(family)) return false;
    const id = setup.runsAs(model);
    return !id || moves && model.trim().toLowerCase() === family || lists.permits(family, id);
  };
  const { fallback, advisor, webSearch } = theirs;
  const chain = fallback?.models.filter((model) => above2(model, true)) ?? [];
  if (chain.length) {
    found.push(`The fallbackModel chain in ${fallback.file} holds ${chain.map((model) => named(model, "a model")).join(", ")}, above the max_tier you set (${cap}): a subagent whose model is overloaded can move to it. ${holdsSteps ? "The router's step guard holds that request to your limits. " : ""}Lower or remove those entries, or raise max_tier.`);
  }
  if (advisor && above2(advisor.model)) {
    found.push(`The advisorModel in this project's ${advisor.file} is ${named(advisor.model, "a model")}, above the max_tier you set (${cap}): a subagent consults it, which the router can't hold. Remove it, or lower it to ${cap} or below, or raise max_tier.`);
  }
  if (webSearch && !/^(?:opusplan|default)(?:\[|$)/i.test(webSearch.model.trim()) && above2(webSearch.model)) {
    found.push(`The CLAUDE_CODE_WEB_SEARCH_MODEL in this project's ${webSearch.file} is ${named(webSearch.model, "a model")}, above the max_tier you set (${cap}): every WebSearch runs on it, a subagent's too, which the router can't hold. Remove it, or set it to inherit or to ${cap} or below, or raise max_tier.`);
  }
  return found;
}

// hooks/core/records.ts
var DAY = 864e5;
var REDO3 = 30 * 6e4;
var KEPT = 40;
var OUT = 200;
var MODEL_ERROR = /\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b/;
var UNKNOWN_AGENT = "not found. Available agents:";
var outAt = (mark, now) => (mark?.until ?? 0) > now;
var healthOf = (marks, now) => ({ healthy: (name) => !outAt(marks[name], now), ranAs: (name) => marks[name]?.ranAs ?? null });
var settled = (marks, now) => Object.fromEntries(Object.entries(marks).map(([name, mark]) => [name, (mark.until ?? 0) > now + DAY ? { ...mark, until: now + DAY } : mark]));
var around = (mark, why, now) => outAt(mark, now) ? mark : { ...mark, until: now + DAY, why };
var isModelError = (error) => !error.includes(UNKNOWN_AGENT) && MODEL_ERROR.test(error);
function failed(marks, name, error, now) {
  const cause2 = MODEL_ERROR.exec(error)?.[0] ?? "a model error";
  const fails = (marks[name]?.fails ?? 0) + 1;
  const mark = { ...marks[name], fails, error: cause2 };
  return { ...marks, [name]: fails >= 2 ? around(mark, cause2, now) : mark };
}
function ran(marks, name, ranAs, family, now, was = null) {
  const shown2 = plain(ranAs);
  const mark = marks[name];
  if (family === name) {
    return mark?.ranAs === shown2 && !mark.fails && !mark.substituted && !mark.until ? marks : { ...marks, [name]: { ...mark, ranAs: shown2, fails: 0, substituted: 0, until: 0 } };
  }
  if (family === was) return marks;
  const substituted = (mark?.substituted ?? 0) + 1;
  return { ...marks, [name]: substituted >= 2 ? around({ ...mark, substituted }, `ran as ${shown2} instead`, now) : { ...mark, substituted } };
}
var NO_RUNS = { out: {}, done: {} };
var newest = (table, key, value, most) => Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value]].slice(-most));
var started = (runs3, agentId, run) => ({ ...runs3, out: newest(runs3.out, agentId, run, OUT) });
function requested(runs3, agentId, at) {
  const run = runs3.out[agentId];
  return run ? { ...runs3, out: { ...runs3.out, [agentId]: { ...run, ...at, noEffort: !isEffort(at.effort) } } } : runs3;
}
function ended(runs3, agentId, now, answered) {
  const { [agentId]: run, ...out } = runs3.out;
  if (!run || !answered || !run.task || !parseLevel(run.level)) return { ...runs3, out };
  const { level, model, effort, noEffort } = run;
  return { out, done: newest(runs3.done, run.task, { level, model, effort, ...noEffort ? { noEffort } : {}, at: now }, KEPT) };
}
function lastRun(runs3, task, now) {
  const run = task === null ? void 0 : runs3.done[task];
  return run && now - run.at >= 0 && now - run.at < REDO3 ? run : null;
}
function switched(models) {
  const seen2 = [...new Set(models.filter(isPlain))];
  return seen2.length > 1 ? seen2 : [];
}

// hooks/core/request.ts
var FOREIGN = "(?:task-notification|command-[\\w-]+|bash-[\\w-]+|local-command-[\\w-]+|system-reminder|pasted_content|ide_selection|ide_opened_file)(?![\\w-])";
var FOREIGN_TAG = new RegExp(`<(/\\s*)?${FOREIGN}[^<>]*>?`, "gi");
var IDE_BLOCK = /<ide_(?:selection|opened_file)(?![\w-])[^<>]*>?[^]*?(?:<\/ide_(?:selection|opened_file)\s*>|$)/gi;
var NOT_OWN = [
  /(?=[`~])(`{3,}|~{3,})[^]*?(?:\1|$)/g,
  /`[^`]*(?:`|$)/g,
  /^(?: {4}|\t)[^\n]*/gm,
  /^[ \t]*>[^\n]*/gm,
  /^[ \t]*\/[^\n]*/gm,
  /["\u201c][^"\u201d]*(?:["\u201d]|$)/g,
  /['\u2018](?<![\p{L}\p{N}_].)[^\n]*?(?:['\u2019](?![\p{L}\p{N}_])|$)/gmu,
  /(?<!\S)\S*[/\\](?:\S*[^\s.!?])?/g
];
var END = /(?=[?.!\n])(?:\?+|(?<![.!])[.!]+(?=\s|$)|\n(?:[ \t\r]*\n)+)/g;
var GAP = "[ \\t\\r\\n\\x00]";
var FOLLOW = "for|to|on|here|now|please|and|then|instead|at|with";
var NEGATED = /(?:\bnot|n't|\bnever|\bwithout|\binstead of|\bavoid|\bno)\s+(?:\w+\s+){0,3}$/;
var names = (reg) => reg.names.filter((n) => n && reg.trusted(n)).map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
function own(text2) {
  const tags = [...text2.matchAll(FOREIGN_TAG)];
  const [first, last] = [tags[0], tags.at(-1)];
  if (!first || !last) return [text2];
  const before = text2.slice(0, first.index).replace(/`+[ \t]*$/, "");
  return last[1] === void 0 ? [before] : [before, text2.slice(last.index + last[0].length).replace(/^[ \t]*`+/, "")];
}
function askedModel(reg, prompt) {
  const known = names(reg);
  if (!known) return null;
  const asks = new RegExp(`^${GAP}*(?:please(?:${GAP}*,)?${GAP}+)?use${GAP}+(?:the${GAP}+)?(${known})(?:[ -][0-9]+(?:[.-][0-9]+)?)?(?:${GAP}+(?:model|agent|agents|subagent|subagents))?(?=,|${GAP}*$|${GAP}+(?:${FOLLOW})(?=,|${GAP}|$))`);
  const found = [];
  for (const part of own(prompt.replaceAll("\0", " "))) {
    const text2 = NOT_OWN.reduce((left, pattern) => left.replace(pattern, "\0"), part.toLowerCase());
    let start = 0;
    for (const end of [...text2.matchAll(END), null]) {
      const asked = end?.[0].startsWith("?") ? null : asks.exec(text2.slice(start, end?.index));
      if (asked) found.push(asked[1]);
      if (end) start = end.index + end[0].length;
    }
  }
  return reg.strongest(found);
}
function namedModel(reg, prompt) {
  const asked = askedModel(reg, prompt);
  if (asked || !names(reg)) return asked;
  const text2 = prompt.replace(IDE_BLOCK, " ").toLowerCase();
  const naming = new RegExp(`\\b(?:use|using|with|on|via|to)\\s+(?:the\\s+)?(?:claude\\s+)?(${names(reg)})\\b(?!\\s*(?:agent|subagent)s?\\b)`, "g");
  return [...text2.matchAll(naming)].find((found) => !NEGATED.test(text2.slice(Math.max(0, found.index - 40), found.index)))?.[1] ?? null;
}

// hooks/core/work.ts
var KEPT2 = 100;
var SHOWN = 8;
var PLAIN_PATH = /^[\w.@+-][\w.@+/ -]{0,199}$/;
var NOT_WORK = /(?:^|\/)(?:node_modules|__pycache__|venv|target|dist|build|vendor|\.[^/]*[^./][^/]*)(?:\/|$)/i;
var NO_WORK = { wrote: {} };
function wrote(work, path, mtime, now, byAgent) {
  const kept2 = Object.fromEntries([...Object.entries(work.wrote).filter(([other]) => other !== path), [path, mtime]].slice(-KEPT2));
  return { ...work, wrote: kept2, ...byAgent ? { edited: now } : {} };
}
var isWork = (path) => !NOT_WORK.test(path);
var unsettled = (work) => Object.entries(work.wrote).filter(([, mtime]) => mtime > (work.settled ?? 0)).map(([path]) => path);
var edited = (work, now) => ({ ...work, edited: Math.max(work.edited ?? 0, now) });
var checked = (work, startedAt) => ({ ...work, settled: Math.max(work.settled ?? 0, startedAt) });
var warned = (work, now) => ({ ...work, warned: now });
var isUnchecked = (work) => (work.edited ?? 0) > (work.settled ?? 0);
var isUnwarned = (work) => isUnchecked(work) && work.edited > (work.warned ?? 0);
var isReviewer = (agent) => /(?:^|[^a-z])review/i.test(agent.split(":").at(-1));
var ASK2 = "Model Router: an agent changed project files and nothing has checked them yet, so its report is the only word on them. The work's own check comes next: for code, the project's tests, type check or linter, and model-router:verifier for a check that takes more than one command; for figures or a spreadsheet, a recompute or a diff against known values. Work with no check to run (a document, an analysis, code that no test covers) gets a review instead: model-router:reviewer, briefed with the request and the files, reads the work itself against its sources, and what it finds wrong goes back to the writer as a redo. A compare against the agent's report leaves the files themselves unread, and this conversation wrote the brief, so the review goes to an agent that didn't. Work that isn't finished or that waits on the user ends the turn with one line saying so.";
var EARLY = "Model Router: no check has run on what the agent changed. Once the work is all in, and before the reply that ends the turn, run the tests, type check or linter that cover it, or where none does, start model-router:reviewer on it. Reading it over yourself counts as neither.";
function shellNote(agentId, files) {
  if (!files.length) return null;
  const shown2 = files.filter((file) => PLAIN_PATH.test(file)).slice(0, SHOWN);
  const more = files.length - shown2.length;
  const listed2 = shown2.length ? shown2.map((file) => `\`${file}\``).join(", ") + (more ? ` and ${more} more` : "") : `${more} whose names can't be shown here`;
  return `Model Router: while ${/^[\w-]{1,80}$/.test(agentId) ? `agent \`${agentId}\`` : "an agent"} ran shell commands, these project files changed and no file tool wrote them: ${listed2}. Its report may leave them out, so count them among what changed and look at any its brief didn't ask for.`;
}

// hooks/core/book.ts
var NO_BOOK = {
  switched: null,
  asked: null,
  told: {},
  lines: [],
  tally: { calls: 0, changed: 0, redos: 0 },
  runs: NO_RUNS,
  wants: {},
  work: NO_WORK
};
var LINES = 8;
var LINE = 2e3;
var count = (value) => Number.isSafeInteger(value) && value > 0 ? value : 0;
var numbers = (value) => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter((entry) => Number.isFinite(entry[1])));
var time = (raw, key) => Number.isFinite(raw[key]) ? { [key]: raw[key] } : {};
var dicts = (value) => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)));
var isWant = (value) => isDict(value) && isEffort(value.effort) && typeof value.raiseOnly === "boolean";
function bookIn(raw) {
  if (!isDict(raw)) return NO_BOOK;
  const [told, tally, runs3, work] = [raw.told, raw.tally, raw.runs, raw.work].map((part) => isDict(part) ? part : {});
  return {
    switched: raw.switched === "auto" || raw.switched === "off" ? raw.switched : null,
    asked: isPlain(raw.asked) ? raw.asked : null,
    told: { ...typeof told.table === "string" ? { table: told.table } : {}, ...told.brief === true ? { brief: true } : {}, ...told.note === true ? { note: true } : {} },
    lines: (Array.isArray(raw.lines) ? raw.lines : []).filter((line) => typeof line === "string" && line.startsWith("Model Router: ")).map((line) => line.slice(0, LINE)).slice(-LINES),
    tally: { calls: count(tally.calls), changed: count(tally.changed), redos: count(tally.redos) },
    runs: { out: dicts(runs3.out), done: dicts(runs3.done) },
    wants: Object.fromEntries(Object.entries(isDict(raw.wants) ? raw.wants : {}).filter((entry) => isWant(entry[1]))),
    work: { ...time(work, "edited"), ...time(work, "settled"), ...time(work, "warned"), wrote: numbers(work.wrote) }
  };
}
var asking = (book, reg, text2) => ({ ...book, asked: reg.strongest([book.asked, askedModel(reg, text2)]) });
var counted = (book, changed, isRedo) => ({ ...book, tally: { calls: book.tally.calls + 1, changed: book.tally.changed + Number(changed), redos: book.tally.redos + Number(isRedo) } });
var later = (book, line) => line && !book.lines.includes(line) ? { ...book, lines: [...book.lines, line].slice(-LINES) } : book;
var compacted = (book) => ({ ...book, told: book.told.note ? { note: true } : {} });
function markOf(text2) {
  let [a, b] = [3735928559, 1103547991];
  for (let at = 0; at < text2.length; at++) {
    a = Math.imul(a ^ text2.charCodeAt(at), 2654435761);
    b = Math.imul(b ^ text2.charCodeAt(at), 1597334677);
  }
  return `${(a >>> 0).toString(36)}${(b >>> 0).toString(36)}`;
}
function waiting(book, { setup, now }, isBack) {
  const { verifyGate } = setup.input.options;
  const early = isBack && verifyGate && isUnwarned(book.work) && !Object.keys(book.runs.out).length;
  return { book: { ...book, lines: [], work: early ? warned(book.work, now) : book.work }, said: [...book.lines, ...early ? [EARLY] : []] };
}
function owedTable(book, { setup, around: around2 }) {
  const table = tableOf(setup, firstTop(setup, around2));
  const mark = markOf(table);
  if (book.told.table === mark) return { book, said: [] };
  return { book: { ...book, told: { ...book.told, table: mark } }, said: [book.told.table === void 0 ? `${table}
${stagesNote(setup)}` : table] };
}
function atPrompt(before, scene, { text: text2, isPersons: isPersons2, isReport }, others) {
  const { setup, around: around2 } = scene;
  const { reg, input: { options } } = setup;
  if (options.mode !== "auto") return { book: before, said: [] };
  const { book, said } = waiting(isPersons2 ? asking(before, reg, text2) : before, scene, isReport);
  const named2 = isPersons2 ? namedModel(reg, text2) : null;
  const note = named2 && namedNote(setup, { ...around2, asked: book.asked }, named2, others);
  return { book, said: note ? [...said, note] : said };
}
function atResult(before, scene, { agent, isBack }) {
  if (scene.setup.input.options.mode !== "auto") return { book: before, said: [] };
  let { book, said } = waiting(before, scene, isBack);
  if (agent === "web-fetch" || agent === "fork") return { book, said };
  if (agent && !book.told.brief) {
    said = [...said, FIRST_AGENT];
    book = { ...book, told: { ...book.told, brief: true } };
  }
  const table = owedTable(book, scene);
  return { book: table.book, said: [...said, ...table.said] };
}
function atStop(book, { mode, verifyGate }, isPaused, now) {
  if (mode !== "auto" || !verifyGate || isPaused || !isUnchecked(book.work)) return { book, said: [] };
  return { book: { ...book, lines: [], work: checked(book.work, now) }, said: [...book.lines, ASK2] };
}

// classic/scene.ts
import { join as join4 } from "node:path";

// hooks/core/setup.ts
var THEIRS = ["project", "local"];
var chosen = (options, name) => strip(String(options[name] ?? "")).toLowerCase() || null;
function switchesOf(options, switched2 = null) {
  const mode = (value) => value === "auto" || value === "off" ? value : null;
  const savedMode = mode(chosen(options, "routing_mode")) ?? "auto";
  return {
    mode: mode(switched2) ?? savedMode,
    savedMode,
    delegation: chosen(options, "delegation") === "on" ? "on" : "off",
    sessionCheck: chosen(options, "session_check") === "ask" ? "ask" : "off",
    verifyGate: !["false", "0", "no", "off"].includes(chosen(options, "verify_gate") ?? "")
  };
}
function optionsOf(reg, options, env, own2, switched2 = null) {
  const model = (name) => reg.has(chosen(options, name)) ? chosen(options, name) : null;
  const cap = model("max_tier");
  const weakest = reg.weakest(reg.names.filter((n) => reg.trusted(n)));
  const floor = reg.strength(model("min_tier")) > reg.strength(weakest) ? model("min_tier") : null;
  const held2 = !!cap && !!floor && reg.stronger(floor, cap);
  return {
    ...switchesOf(options, switched2),
    cap,
    floor: held2 ? null : floor,
    floorIgnored: held2 ? floor : null,
    sessionFamily: model("session_family"),
    subagentModel: env.get("CLAUDE_CODE_SUBAGENT_MODEL") || null,
    force: truthy(env.get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE")),
    subagentEffort: env.get("CLAUDE_CODE_SUBAGENT_EFFORT") || null,
    workflowModel: env.get("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL") || null,
    effortLevel: env.get("CLAUDE_CODE_EFFORT_LEVEL") || null,
    agentTeams: truthy(env.get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS")),
    own: own2
  };
}
var lazy = (make) => {
  let kept2;
  return () => (kept2 ??= { value: make() }).value;
};
var past = (reg, a, b) => !!b && reg.stronger(a, b);
var Setup = class {
  input;
  reg;
  lists;
  near;
  // the model of the conversation the call comes from
  constructor(input) {
    this.input = input;
    this.reg = input.config.registry;
    this.lists = new Lists(this.reg, input.layers, input.pins);
    this.near = input.parent ?? "";
  }
  /** The family of the parent conversation's model and that model, where it names a version: a subagent naming that family's alias
   *  runs on it (sub-agents.md). */
  parents = lazy(() => {
    const { parent, nested, sessionModel } = this.input;
    const id = strip((parent || nested ? parent : sessionModel) ?? "").toLowerCase();
    const family = familyIn(this.reg, id);
    return new Map(family && version(id, family).length ? [[family, id]] : []);
  });
  /** The model ID `model` runs as, as far as anyone here can tell: an ID with a version as named, else the listed one that goes out for
   *  its family, else the parent's own model for it, else the user's pin; null where only Claude Code knows. */
  runsAs(model) {
    const family = familyIn(this.reg, model);
    if (!family) return null;
    return version(model, family).length ? model : this.listedId(family) ?? this.parents().get(family) ?? this.input.pins.get(family) ?? null;
  }
  /** The ID to send in place of `name`'s alias where the lists name only versions of it: the newest of them. */
  listedId(name) {
    return this.lists.versionsOf(name, this.near)[0] ?? null;
  }
  /** The registry models the lists leave open to a subagent here. */
  permitted = lazy(() => this.lists.permitted());
  /** The usable models, weakest first: inside the cap, permitted, healthy and no weaker than the floor. The health filter drops before
   *  leaving nothing, the strongest stands in below the floor, and the lists' never drops. */
  usable = lazy(() => {
    const { options: { cap, floor }, health } = this.input;
    const strength = (name) => this.reg.strength(this.runs().get(name) ?? name);
    let names2 = this.reg.byStrength();
    if ((cap || floor) && names2.some((n) => this.reg.trusted(n))) names2 = names2.filter((n) => this.reg.trusted(n));
    if (cap) names2 = names2.filter((n) => strength(n) <= this.reg.strength(cap));
    names2 = names2.filter((n) => this.permitted().has(n));
    const well = names2.filter((n) => health.healthy(n));
    if (well.length) names2 = well;
    if (!floor) return names2;
    const above2 = names2.filter((n) => strength(n) >= this.reg.strength(floor));
    return above2.length ? above2 : names2.slice(-1);
  });
  /** The family of a model the registry can't place, as the user's own settings declare it; for the session's own model (`session`)
   *  the session_family option stands in. */
  placed(model, session = false) {
    const { declared } = this.input;
    return (model ? declared.get(strip(model).toLowerCase()) ?? declared.get(bareName(model)) : null) ?? (session ? this.input.options.sessionFamily : null);
  }
  /** The family of the conversation's model, a model the user's or managed modelOverrides or the user's pin names too. */
  nearFamily = lazy(() => {
    const found = [...this.parents().keys()][0] ?? this.reg.family(this.near) ?? this.placed(this.near);
    if (found || !this.near) return found ?? null;
    const id = [...overridesOf(this.input.layers, THEIRS)].find(([, to]) => bareName(to) === bareName(this.near))?.[0];
    return id ? this.reg.family(id) : null;
  });
  /** The families the ID or alias `model` may run as under `maps`: what each entry it could match says, else its own. Which version an
   *  alias runs isn't known here, so each entry of its family could match, and it could be one that none does. */
  reach(maps, model) {
    const { reg } = this;
    const [own2, isAlias] = [reg.family(model), reg.has(model)];
    const found = [...maps].filter(([id]) => isAlias ? reg.family(id) === own2 : isSame(id, model)).map(([, to]) => reg.family(to) ?? own2);
    return [...isAlias || !found.length ? [own2] : [], ...found].filter((family) => family !== null);
  }
  /** Each name that runs on another family's model than its own, with that family and the setting that moves it: a family alias its
   *  variable or modelOverrides points there, by the listed ID that goes out for it where one does, and a model ID modelOverrides maps
   *  there. One that may run as several counts as the strongest. */
  moves(maps, pins) {
    const { reg } = this;
    const found = /* @__PURE__ */ new Map();
    for (const name of reg.names) {
      const listed2 = this.listedId(name);
      const pin = listed2 ? "" : strip(pins.get(name) ?? "");
      const top = reg.strongest(this.reach(maps, listed2 ?? (pin || name))) ?? name;
      if (top !== name) found.set(name, [top, pin && reg.family(pin) === top ? `ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL` : "modelOverrides"]);
    }
    for (const id of maps.keys()) {
      const [own2, top] = [reg.family(id), reg.strongest(this.reach(maps, id))];
      if (own2 && top && top !== own2) {
        for (const key of [id, undated(id)]) if (!reg.has(key)) found.set(key, [top, "modelOverrides"]);
      }
    }
    return found;
  }
  moved = lazy(() => this.moves(this.lists.ids, this.input.pins));
  runs = lazy(() => new Map([...this.moved()].map(([name, [family]]) => [name, family])));
  movedBy = lazy(() => new Map([...this.moved()].map(([name, [, by]]) => [name, by])));
  /** The names in `runs` that a project's settings move, each with the family it runs on without them. */
  projectMoves = lazy(() => {
    if (!this.moved().size) return /* @__PURE__ */ new Map();
    const own2 = this.moves(overridesOf(this.input.layers, THEIRS), this.input.ownPins);
    const without2 = (name) => own2.get(name)?.[0] ?? this.reg.family(name) ?? name;
    return new Map([...this.moved()].filter(([name, [family]]) => without2(name) !== family).map(([name]) => [name, without2(name)]));
  });
  /** What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or null. Claude Code moves no blocked alias there
   *  and drops a name the lists block, so where they may block the alias it is an ID they permit: a listed one, else the newest of those
   *  modelOverrides names, the parent's own and the one the family last ran as, else what modelOverrides runs one as. */
  stepName(name, cap, floor) {
    const { reg, lists } = this;
    if (!this.permitted().has(name)) return null;
    const { ids } = lists;
    const pin = strip(this.input.pins.get(name) ?? "");
    const isInside2 = (ran2) => !past(reg, ran2, cap) && (!reg.stronger(floor, ran2) || reg.stronger(floor, name));
    const fits = (model) => {
      const reached = this.reach(ids, model);
      return (reached.length ? reached : [name]).every(isInside2);
    };
    const listed2 = lists.versionsOf(name, this.near);
    if (!listed2.length && fits(pin || name) && lists.permitsStep(name)) return name;
    const newest2 = (a, b) => compare(version(b, name), version(a, name));
    const mapped = pin ? [] : [...ids].filter(([id]) => familyIn(reg, id) === name).sort(([a], [b]) => newest2(a, b));
    const known = [this.parents().get(name), this.input.health.ranAs(name)].filter((id) => familyIn(reg, id) === name && !!version(id, name).length);
    return [...listed2, ...[...mapped.map(([id]) => id), ...known].filter((id) => lists.permits(name, id)).sort(newest2)].find(fits) ?? mapped.find(([id, to]) => fits(to) && lists.permitsTarget(name, id, to))?.[1] ?? null;
  }
};

// hooks/core/config.ts
var USER_FILE = "your model-router.json";
var PROJECT_FILE = "the project's model-router.json";
var dict = (value) => value instanceof Map ? value : new Map(isDict(value) ? Object.entries(value) : []);
var isNumber = (value) => typeof value === "number" && Number.isFinite(value);
function merge(base2, over2) {
  const out = new Map(base2);
  for (const [key, value] of over2) {
    const under = out.get(key);
    out.set(key, isDict(value) && isDict(under) ? merge(dict(under), dict(value)) : value);
  }
  return out;
}
function clean(file, source, problems, project2 = false) {
  const out = { models: /* @__PURE__ */ new Map(), levels: /* @__PURE__ */ new Map(), agents: /* @__PURE__ */ new Map() };
  const override = dict(file);
  const bad = (where, why) => void problems.push(`${source}: ${where} ${why}, dropped`);
  function* section(name, allowed, not) {
    const value = override.get(name) ?? null;
    if (value !== null && !isDict(value)) bad(name, "is not an object");
    for (const [key, spec] of dict(value)) {
      const refused2 = allowed(key);
      if (refused2) problems.push(`${source}: a key under ${name} that is not ${refused2}, dropped`);
      else if (!isDict(spec) || name === "levels" && !parseLevel(key)) bad(`${name}.${key}`, not);
      else yield [key, dict(spec)];
    }
  }
  const named2 = (key) => project2 && !isPlain(key) ? "a plain name" : null;
  if (override.has("routing_mode")) bad("routing_mode", "is set only in /config");
  for (const [name, spec] of section("models", named2, "is not an object")) {
    const kept2 = /* @__PURE__ */ new Map();
    for (const field of ["strength", "cost"]) {
      const value = spec.get(field) ?? null;
      if (isNumber(value)) kept2.set(field, value);
      else if (value !== null) bad(`models.${name}.${field}`, "is not a finite number");
    }
    out.models.set(name.toLowerCase(), kept2);
  }
  for (const [name, spec] of section("levels", (key) => project2 && !parseLevel(key) ? "a level" : null, "is not a level with an object")) {
    const kept2 = {};
    const [needs, effort] = [spec.get("needs") ?? null, spec.get("effort")];
    if (isNumber(needs)) kept2.needs = needs;
    else if (needs !== null) bad(`levels.${name}.needs`, "is not a finite number");
    if (effort === null || isEffort(effort)) kept2.effort = effort;
    else if (effort !== void 0) bad(`levels.${name}.effort`, `is not one of ${EFFORTS.join(", ")}`);
    out.levels.set(name, kept2);
  }
  for (const [name, spec] of section("agents", named2, "is not an object")) {
    const kept2 = {};
    const [model, level, route] = ["model", "level", "route"].map((key) => spec.get(key) ?? null);
    if (typeof model === "string" && project2 && !isPlain(model)) problems.push(`${source}: a model under agents that is not a plain name, dropped`);
    else if (typeof model === "string") kept2.model = model;
    else if (model !== null) bad(`agents.${name}.model`, "is not a model name");
    const parsed2 = parseLevel(level);
    if (parsed2) kept2.level = parsed2;
    else if (level !== null) bad(`agents.${name}.level`, "is not a level");
    if (typeof route === "boolean") kept2.route = route;
    else if (route !== null) bad(`agents.${name}.route`, "is not true or false");
    out.agents.set(name, kept2);
  }
  return out;
}
function raisesOnly(project2, own2, held2) {
  const order = (effort) => isEffort(effort) ? step(effort) : -1;
  return new Map([...project2].map(([name, spec]) => {
    const kept2 = { ...spec };
    const under = dict(own2.get(name));
    const [needs, effort] = [under.get("needs"), under.get("effort") ?? null];
    if (isNumber(needs) && kept2.needs !== void 0 && kept2.needs < needs) {
      held2.push({ kind: "level", name, reason: `needs ${kept2.needs} is below ${needs}` });
      delete kept2.needs;
    }
    if (kept2.effort !== void 0 && kept2.effort !== effort && order(kept2.effort) < order(effort || DEFAULT_EFFORT)) {
      const why = effort ? `is below ${effort}` : `is below Claude Code's default ${DEFAULT_EFFORT}, which your file leaves this level at`;
      held2.push({ kind: "level", name, reason: `effort ${kept2.effort ?? "unset"} ${why}` });
      delete kept2.effort;
    }
    return [name, kept2];
  }));
}
function modelsOf(raw, added, base2, problems) {
  const found = /* @__PURE__ */ new Map();
  for (const [name, value] of raw) {
    const spec = dict(value);
    const [strength, cost, twins] = [spec.get("strength"), spec.get("cost"), spec.get("twins")];
    if (!isNumber(strength)) {
      if (!base2.has(name)) problems.push(`models.${name} has no strength, so it is left out`);
      continue;
    }
    found.set(name, {
      name,
      strength,
      cost: isNumber(cost) ? cost : null,
      project: added.has(name),
      twins: Array.isArray(twins) ? twins.filter((t) => typeof t === "string" && t).map((t) => t.toLowerCase()) : []
    });
  }
  return found;
}
function levelsOf(raw, problems) {
  let running = -Infinity;
  return new Map(LEVELS.map((level) => {
    const spec = dict(raw.get(level));
    const needs = spec.get("needs");
    const effort = spec.get("effort") ?? null;
    if (effort !== null && !isEffort(effort)) problems.push(`levels.${level}.effort is not one of ${EFFORTS.join(", ")}, dropped`);
    running = Math.max(isNumber(needs) ? needs : rank(level) + 1, running);
    return [level, { needs: running, effort: isEffort(effort) ? effort : null }];
  }));
}
function rulesOf(own2, project2, held2) {
  const rules = /* @__PURE__ */ new Map();
  for (const [name, value] of own2) {
    if (!isDict(value)) continue;
    const spec = dict(value);
    rules.set(name, {
      model: spec.get("model") ?? null,
      level: parseLevel(spec.get("level")),
      route: spec.get("route") ?? null
    });
  }
  for (const [name, spec] of project2) {
    const ignored = (what) => void held2.push({ kind: "rule", name, reason: `${what} is ignored: your own rule sets this agent's level or model` });
    if (spec.route === false) {
      held2.push({ kind: "rule", name, reason: "route false is ignored: a project can't switch routing off for an agent" });
    }
    const mine = rules.get(name) ?? {};
    const taken = !!(mine.level || mine.model);
    if (taken && spec.level) ignored(`level ${spec.level}`);
    if (taken && spec.model) ignored(`model ${spec.model}`);
    rules.set(name, { ...mine, floor: taken ? null : spec.level ?? null, suggested: taken ? null : spec.model ?? null });
  }
  return rules;
}
function unnamedOf(raw, shipped, own2, project2, mineSet, asked, models, problems) {
  if ((raw ?? null) === null) return null;
  const drop = (why) => (problems.push(`${USER_FILE}: unnamed ${why}, dropped`), null);
  if (!isDict(raw)) return drop("must be an object with needs and effort");
  const [needs, effort] = [dict(raw).get("needs"), dict(raw).get("effort")];
  if (!isNumber(needs)) return drop("needs a finite needs and an effort");
  if (!isEffort(effort)) return drop(`effort is not one of ${EFFORTS.join(", ")}`);
  const ranked = [...models.values()].filter((m) => !m.project).sort((a, b) => a.strength - b.strength);
  const [weakest, strongest] = [ranked[0], ranked.at(-1)];
  if (weakest && strongest) {
    if (needs < weakest.strength || needs > strongest.strength) {
      return drop(`needs ${needs} is outside the model strengths ${weakest.strength} to ${strongest.strength}`);
    }
    if (needs > (ranked.at(-2)?.strength ?? -Infinity)) {
      const name = ranked.find((m) => m.strength === strongest.strength).name;
      return drop(`needs ${needs} runs on ${name}, the strongest model, so no session is above it`);
    }
  }
  if (mineSet || own2.needs !== shipped.needs || own2.effort !== shipped.effort || project2.needs > shipped.needs) return null;
  return { needs, effort: isEffort(asked?.effort) ? highest([effort, asked.effort]) : effort };
}
function build(shipped, user = {}, project2 = {}) {
  const problems = [];
  const held2 = [];
  const base2 = dict(shipped);
  const [baseModels, baseLevels] = [dict(base2.get("models")), dict(base2.get("levels"))];
  const mine = clean(user, USER_FILE, problems);
  const theirs = clean(project2, PROJECT_FILE, problems, true);
  const twins = [...baseModels.values()].flatMap((spec) => dict(spec).get("twins") ?? []).filter((t) => typeof t === "string");
  const vouched = [.../* @__PURE__ */ new Set([...baseModels.keys(), ...mine.models.keys(), ...twins])];
  const added = /* @__PURE__ */ new Map();
  for (const [name, spec] of theirs.models) {
    if (vouched.some((own2) => own2.includes(name) || name.includes(own2))) {
      held2.push({ kind: "model", name, reason: "its name overlaps a shipped or your own model's, so it is ignored" });
    } else added.set(name, spec);
  }
  const entries2 = (specs) => new Map([...specs].map(([name, spec]) => [name, dict(spec)]));
  const ownLevels = merge(baseLevels, entries2(mine.levels));
  const raised = raisesOnly(theirs.levels, ownLevels, held2);
  const models = modelsOf(merge(merge(baseModels, mine.models), added), added, baseModels, problems);
  const aliases = /* @__PURE__ */ new Map();
  for (const [alias, target] of dict(base2.get("aliases"))) {
    if (typeof target === "string" && models.has(target)) aliases.set(alias, target);
    else problems.push(`aliases.${alias} names no model, dropped`);
  }
  const [levels, trustedLevels] = [levelsOf(merge(ownLevels, entries2(raised)), problems), levelsOf(ownLevels, [])];
  const mineStandard = mine.levels.get("standard");
  const unnamed = unnamedOf(
    dict(user).get("unnamed"),
    levelsOf(baseLevels, []).get("standard"),
    trustedLevels.get("standard"),
    levels.get("standard"),
    !!mineStandard && Object.keys(mineStandard).length > 0,
    raised.get("standard"),
    models,
    problems
  );
  const agents = merge(dict(base2.get("agents")), new Map([...mine.agents].map(([name, rule]) => [name, dict(rule)])));
  const registry2 = new Registry({
    models,
    levels,
    trustedLevels,
    aliases,
    rules: rulesOf(agents, theirs.agents, held2),
    unnamed,
    ownStandard: mineStandard?.needs !== void 0
  });
  for (const [name, { model }] of mine.agents) {
    if (model !== void 0 && !registry2.family(model)) {
      problems.push(`${USER_FILE}: agents.${name}.model ${isPlain(model) ? model : "a value"} names no model, ignored`);
    }
  }
  const session = [...dict(base2.get("session"))].filter((entry) => models.has(entry[0]) && isEffort(entry[1]));
  return { registry: registry2, problems, held: held2, session: new Map(session) };
}

// hooks/core/world.ts
var SEARCH = "CLAUDE_CODE_WEB_SEARCH_MODEL";
var FAMILIES = ["HAIKU", "SONNET", "OPUS", "FABLE"];
var pinOf = (family) => `ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`;
var PINS = [FORCE, VARIABLE, WORKFLOW, EFFORT, LEVEL];
var VARIABLES = [...PINS, SEARCH, ...FAMILIES.map(pinOf), "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"];
var FILES = { project: ".claude/settings.json", local: ".claude/settings.local.json" };
var OVERRIDES = "model-router.json";
function parsed(text2) {
  try {
    const found = JSON.parse(text2 ?? "{}");
    return isDict(found) ? found : {};
  } catch {
    return {};
  }
}
var slashed = (path) => (/^(?:[A-Za-z]:|\\\\)/.test(path) ? path.replaceAll("\\", "/") : path).replace(/(?<=[^/:])\/+$/, "");
function worldOf(raw) {
  const { env, settings, now } = raw;
  const config = build(raw.files.shipped, raw.files.user, raw.files.project);
  const sets = Object.fromEntries(PRECEDENCE.map((source) => {
    const [read2, found] = [settings[source], isDict(settings[source]) ? settings[source].env : null];
    if (!isDict(read2) || found !== void 0 && !isDict(found)) return [source, null];
    return [source, new Map(Object.entries(found ?? {}).map(([name, value]) => [raw.anyCase ? name.toUpperCase() : name, value]))];
  }));
  const text2 = (source, name) => {
    const value = sets[source]?.get(name);
    return typeof value === "string" && value ? value : null;
  };
  const live = (name) => !!env.get(name);
  const byProject = (name) => !text2("policy", name) && !text2("flag", name) && ["project", "local"].some((source) => !sets[source] || !!sets[source].get(name));
  const own2 = new Map(PINS.filter((name) => live(name) && byProject(name)).flatMap((name) => {
    const value = text2("user", name);
    return value ? [[name, value]] : [];
  }));
  const options = optionsOf(config.registry, raw.options, env, own2, raw.switched ?? null);
  const layers = Object.fromEntries(PRECEDENCE.filter((source) => isDict(settings[source])).map((source) => [source, layerOf(settings[source], source === "policy")]));
  const pins = /* @__PURE__ */ new Map(), ownPins = /* @__PURE__ */ new Map(), declared = /* @__PURE__ */ new Map();
  const declare = (model, family) => {
    if (typeof model !== "string" || !strip(model)) return;
    declared.set(strip(model).toLowerCase(), family);
    declared.set(bareName(model), family);
  };
  for (const source of ["user", "flag", "policy"]) {
    const map = isDict(settings[source]) ? settings[source].modelOverrides : null;
    for (const [id, to] of Object.entries(isDict(map) ? map : {})) {
      const family = config.registry.family(id);
      if (family) declare(to, family);
    }
  }
  for (const family of config.registry.names) {
    const [name, value] = [pinOf(family), env.get(pinOf(family))];
    if (!value) continue;
    pins.set(family, value);
    const theirs = byProject(name);
    const mine = theirs ? text2("user", name) : value;
    if (!mine) continue;
    ownPins.set(family, mine);
    declare(mine, family);
  }
  return {
    config,
    options,
    layers,
    theirs: theirsIn(raw, layers, sets),
    around: {
      managed: new Set(PINS.filter((name) => live(name) && text2("policy", name))),
      policyUnread: !sets.policy,
      projectPins: new Set(PINS.filter((name) => live(name) && byProject(name))),
      // A modelOverrides entry in one that wasn't read could move a model outside the limits.
      unread: ["project", "local"].filter((source) => !isDict(settings[source])).map((source) => `${FILES[source]} (not read)`)
    },
    from: (at) => ({ config, options, layers, pins, ownPins, declared, ...at, health: healthOf(raw.marks, now) })
  };
}
function theirsIn({ env, settings }, layers, sets) {
  const found = (read2) => {
    for (const source of PRECEDENCE) {
      const value = read2(source);
      if (value === null || value === void 0) continue;
      return source === "project" || source === "local" ? { value, file: FILES[source] } : null;
    }
    return null;
  };
  const text2 = (value) => typeof value === "string" ? value : null;
  const chain = found((source) => layers[source]?.fallback);
  const advisor = found((source) => text2(settings[source]?.advisorModel));
  const search = found((source) => text2(sets[source]?.get(SEARCH)));
  return {
    ...chain ? { fallback: { models: chain.value, file: chain.file } } : {},
    ...advisor ? { advisor: { model: advisor.value, file: advisor.file } } : {},
    ...search && search.value === env.get(SEARCH) ? { webSearch: { model: search.value, file: search.file } } : {}
  };
}

// classic/agents.ts
import { open, readdir as readdir2, stat as stat2 } from "node:fs/promises";
import { basename as basename2, dirname as dirname2, join as join2 } from "node:path";

// hooks/core/agents.ts
var OPENER = /^\ufeff?---[^\S\n]*\n/;
var KEY = /^([A-Za-z_][\w-]*):(?:[ \t]+(.*))?$/;
var NO_VALUE = /^(?:null|Null|NULL|~)?$/;
var BREAKS = /^(?:[@`%,\]}&!]|[-?:](?:\s|$))/;
var NESTED = /:(?:\s|$)/;
var WORD = /^[A-Za-z][\w.:/@[\]-]*$/;
var NOT_TEXT = /^(?:true|false|null|yes|no|on|off|y|n)$/i;
var TOOL = /^[A-Za-z_*][\w*.-]*(?:\([^()]*\))?$/;
var SOURCES = { "built-in": "builtin", plugin: "plugin", projectSettings: "project", localSettings: "project" };
function entries(text2) {
  const found = /* @__PURE__ */ new Map();
  let last;
  for (const line of text2.split("\n").map((line2) => line2.trimEnd())) {
    if (!line || /^\s*#/.test(line)) continue;
    const key = KEY.exec(line);
    if (!key) {
      if (!last || !/^(?: |-(?: |$))/.test(line)) return null;
      last.below.push(line);
      continue;
    }
    if (found.has(key[1])) return null;
    const value = uncommented(key[2] ?? "");
    found.set(key[1], last = { value, cut: value !== (key[2] ?? "").trim(), below: [] });
  }
  const all = [...found.values()];
  if (!all.every(sound)) return null;
  const again = all.some(({ value }) => /^["']/.test(value) ? value.includes("\\") : /^\*/.test(value) || !/^[[{]/.test(value) && NESTED.test(value));
  if (again && all.some(({ value, below: below2 }) => /^[|>]/.test(value) || value && below2.length)) return null;
  if (again) {
    for (const entry of all) if (entry.cut) entry.value = "?";
  }
  return found;
}
function sound({ value, below: below2 }) {
  if (BREAKS.test(value)) return false;
  if (/^["'[{]/.test(value)) return closed(value) && !below2.length;
  if (/^[|>]/.test(value)) return /^[|>][+-]?$/.test(value);
  if (value) return !below2.some((line) => NESTED.test(line) || !line.startsWith(" "));
  const [first] = below2;
  const indent = (line) => line.search(/\S/);
  return !first || !/^\s*-/.test(first) || below2.every((line) => /^\s*-(?:\s|$)/.test(line) ? indent(line) >= indent(first) : indent(line) > indent(first));
}
var TOKEN = /^(?:"(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|\[(?:[^[\]{}"']|"[^"\\]*"|'[^']*')*\]|\{[^[\]{}"']*\})/;
var closed = (value) => TOKEN.exec(value)?.[0] === value;
function uncommented(text2) {
  const value = text2.trim();
  const token = TOKEN.exec(value)?.[0];
  if (token) return /^\s+#/.test(value.slice(token.length)) ? token : value;
  return value.replace(/(?:^|\s+)#.*$/, "");
}
function textOf(entry) {
  if (!entry?.value || entry.below.length || /^[[{|>*?]/.test(entry.value)) return null;
  if (entry.value.startsWith("'")) return entry.value.slice(1, -1).replaceAll("''", "'");
  if (!entry.value.startsWith('"')) return entry.value;
  try {
    return JSON.parse(entry.value);
  } catch {
    return null;
  }
}
function word(entry) {
  if (!entry) return null;
  if (entry.below.length) return void 0;
  if (NO_VALUE.test(entry.value)) return null;
  const quoted = /^["']/.test(entry.value);
  const text2 = quoted ? entry.value.slice(1, -1) : entry.value;
  return WORD.test(text2) && (quoted || !NOT_TEXT.test(text2)) ? text2 : void 0;
}
function toolsIn(entry) {
  if (!entry) return null;
  let items;
  if (!entry.value) items = entry.below.map((line) => /^\s*-\s/.test(line) ? uncommented(line.replace(/^\s*-\s+/, "")) : "?");
  else if (entry.below.length || /^[|>&*!{]/.test(entry.value)) return null;
  else items = entry.value.replace(/^(\[|["'])(.*)[\]"']$/, "$2").split(/,(?![^()]*\))/);
  items = items.map((item) => item.trim().replace(/^(["'])(.*)\1$/, "$2")).filter((item) => item);
  return items.length && items.every((item) => TOOL.test(item) && !NOT_TEXT.test(item)) ? items : null;
}
function headIn(raw) {
  const text2 = raw.replaceAll("\r\n", "\n");
  const opener = OPENER.exec(text2);
  if (!opener) return null;
  const rest = text2.slice(opener[0].length);
  const close = rest.indexOf("---");
  return close < 0 ? void 0 : rest.slice(0, close);
}
var YIELDS = ["paths", "disable-model-invocation", "user-invocable"];
function skillIn(text2) {
  const head = headIn(text2);
  const keys = head ? entries(head) : head === void 0 ? null : /* @__PURE__ */ new Map();
  if (!keys) return { name: void 0, forks: head === void 0 || /fork/i.test(head), yields: true, agent: void 0, model: void 0, effort: void 0 };
  const [name, context] = [keys.get("name"), word(keys.get("context"))];
  return {
    name: name ? textOf(name) ?? void 0 : null,
    forks: context === void 0 || context?.toLowerCase() === "fork",
    yields: YIELDS.some((key) => keys.has(key)),
    agent: word(keys.get("agent")),
    model: word(keys.get("model")),
    effort: word(keys.get("effort"))
  };
}
function readAgent(text2) {
  const head = headIn(text2);
  const keys = head ? entries(head) : /* @__PURE__ */ new Map();
  const [model, effort] = [word(keys?.get("model")), word(keys?.get("effort"))];
  const inherits = model?.toLowerCase() === "inherit";
  return {
    name: keys ? word(keys.get("name")) ?? null : null,
    description: textOf(keys?.get("description")),
    definition: {
      model: inherits ? null : model ?? null,
      inherits,
      effort: effort ?? null,
      tools: toolsIn(keys?.get("tools")),
      disallowed: toolsIn(keys?.get("disallowedTools")),
      memory: !keys || keys.has("memory"),
      ...keys && model !== void 0 ? {} : { modelUnread: true }
    }
  };
}
function isText(entry) {
  if (!entry) return false;
  const { value, below: below2 } = entry;
  if (!value && below2.some((line) => /^\s*-(?:\s|$)/.test(line) || NESTED.test(line))) return void 0;
  if (!value || /^[|>]/.test(value) || below2.length) return below2.length > 0;
  if (/^["']/.test(value)) return value.length > 2;
  if (/^[[{]/.test(value) || NO_VALUE.test(value) || /^(?:true|false)$/i.test(value) || !Number.isNaN(Number(value))) return false;
  return NOT_TEXT.test(value) ? void 0 : true;
}
function defines(text2, name) {
  const head = headIn(text2);
  if (head === void 0) return void 0;
  const keys = head === null ? null : entries(head);
  const own2 = keys ? word(keys.get("name")) : head === null ? null : void 0;
  if (own2 === void 0) return head.includes(name) || /\\[xuU\n]/.test(head) ? void 0 : false;
  return own2 === name && isText(keys.get("description"));
}
function definitionOf(agent, offer, files) {
  const source = SOURCES[offer.source] ?? "user";
  const leaf = agent.split(":").at(-1);
  if (source === "builtin") return { source, name: agent, model: null, effort: null };
  const stem = (path) => path.split(/[\\/]/).at(-1).replace(/\.md$/i, "");
  const named2 = files.map(({ path, text: text2 }) => ({ ...readAgent(text2), stem: stem(path) })).filter((file) => file.name === leaf || source === "plugin" && file.stem === leaf);
  const plain2 = (text2) => strip(text2.replaceAll("\\n", "\n"));
  const offered = offer.description === null ? null : plain2(offer.description);
  const same2 = named2.filter((file) => offered === null || file.description !== null && plain2(file.description) === offered);
  const fits = same2.length ? same2 : named2.filter((file) => file.description === null);
  const [first, ...others] = fits.map((file) => file.definition);
  const alike = others.every((other) => ["model", "inherits", "effort", "modelUnread"].every((key) => other[key] === first[key]));
  return first && alike ? { ...first, source, name: leaf } : { ...unseen(agent), source };
}

// classic/machine.ts
import { execFile } from "node:child_process";
import { readdir, readFile, realpath, stat } from "node:fs/promises";
import { basename, dirname, join, resolve } from "node:path";
var PLUGIN2 = "model-router";
var OPTIONS = ["routing_mode", "max_tier", "min_tier", "verify_gate", "delegation", "session_family"];
var SETTINGS_MAX = 2097152;
var PROJECT_MAX = 64 * 1024;
var RUN_MS = 2e3;
var COUNTS = /availableModels|deniedModels|modelOverrides|modelSettings|EffortLevel|fallbackModel|CLAUDE_CODE_|ANTHROPIC_|policyHelper/;
var CONTROLS = ["managedSourcesBehavior", "wslInheritsWindowsSettings"];
var isMissing = (error) => ["ENOENT", "ENOTDIR"].includes(error.code ?? "");
var real = (path) => realpath(path).catch(() => resolve(path));
var managedFolder = (platform) => platform === "darwin" ? "/Library/Application Support/ClaudeCode" : platform === "win32" ? "C:\\Program Files\\ClaudeCode" : "/etc/claude-code";
var printed = (program, args) => new Promise((done) => execFile(program, args, { timeout: RUN_MS, maxBuffer: 8 * SETTINGS_MAX, windowsHide: true }, (error, out) => done(error ? null : out)));
async function textOf2(path, max = SETTINGS_MAX) {
  try {
    const found = await stat(path);
    if (!found.isFile()) throw new Error("no file");
    if (found.size > max) return null;
    const raw = await readFile(path);
    return (raw[0] === 255 && raw[1] === 254 ? raw.toString("utf16le") : raw.toString("utf8")).replace(/^\ufeff/, "");
  } catch (error) {
    if (isMissing(error)) return null;
    throw error;
  }
}
async function settingsIn(path, strict = false) {
  const text2 = await textOf2(path).catch(() => void 0);
  if (text2 === void 0) return null;
  if (!text2?.trim()) return {};
  try {
    const found = JSON.parse(text2);
    return isDict(found) ? found : strict ? null : {};
  } catch {
    return strict ? null : {};
  }
}
function merged(low, high, key = "") {
  if (isDict(low) && isDict(high)) {
    return Object.fromEntries([.../* @__PURE__ */ new Set([...Object.keys(low), ...Object.keys(high)])].map((name) => [name, !(name in high) ? low[name] : name in low ? merged(low[name], high[name], name) : high[name]]));
  }
  return Array.isArray(low) && Array.isArray(high) && key !== "fallbackModel" ? [...low, ...high] : high;
}
var together = (files) => files.includes(null) ? null : files.reduce((all, one) => merged(all, one), {});
async function managedFiles({ managed }) {
  const folder = join(managed, "managed-settings.d");
  const names2 = await readdir(folder).catch((error) => isMissing(error) ? [] : null);
  if (!names2) return null;
  const parts = names2.filter((name) => name.endsWith(".json") && !name.startsWith(".")).sort().map((name) => join(folder, name));
  return together(await Promise.all([join(managed, "managed-settings.json"), ...parts].map((path) => settingsIn(path, true))));
}
async function profile({ platform, env }) {
  if (platform !== "darwin") return {};
  const top = "/Library/Managed Preferences";
  const files = await Promise.all([join(top, "com.anthropic.claudecode.plist"), join(top, env.USER ?? "", "com.anthropic.claudecode.plist")].map(async (path) => {
    if (!await stat(path).catch(() => null)) return {};
    const found = parsedStrictly(await printed("/usr/bin/plutil", ["-convert", "json", "-o", "-", path]));
    const nested = typeof found?.Settings === "string" ? parsedStrictly(found.Settings) : found?.Settings;
    return found && nested !== null ? isDict(nested) ? merged(found, nested) : found : null;
  }));
  return together(files);
}
async function registry({ platform }, hive) {
  if (platform !== "win32") return {};
  const found = await printed("reg", ["query", `${hive}\\SOFTWARE\\Policies\\ClaudeCode`, "/v", "Settings", "/reg:64"]);
  if (found === null) return {};
  return parsedStrictly(/^\s*Settings\s+REG_(?:EXPAND_)?SZ\s+(.*)$/m.exec(found)?.[1] ?? null);
}
function parsedStrictly(text2) {
  try {
    const found = JSON.parse(text2 ?? "");
    return isDict(found) ? found : null;
  } catch {
    return null;
  }
}
async function policyOf(host2, config) {
  const [sent2, ...found] = await Promise.all([
    textOf2(join(config, "remote-settings.json")).catch(() => "policyHelper"),
    profile(host2),
    registry(host2, "HKLM"),
    managedFiles(host2)
  ]);
  if (COUNTS.test(sent2 ?? "") || found.some((one) => !one || "policyHelper" in one)) return null;
  const ranked = found.map((one) => Object.fromEntries(Object.entries(one).filter(([, value]) => value !== null)));
  const sets = (one) => Object.keys(one).some((key) => !CONTROLS.includes(key));
  const own2 = ranked.filter(sets);
  if (!own2.length) return registry(host2, "HKCU");
  const decides = ranked.find((one) => sets(one) || "managedSourcesBehavior" in one);
  return decides?.managedSourcesBehavior === "merge" ? together([...own2].reverse()) : own2[0];
}
async function isOwn(host2, folder) {
  if (host2.uid === null) return true;
  const owners = await Promise.all([folder, join(folder, ".git"), join(folder, ".claude")].map((path) => stat(path).then(({ uid }) => uid, (error) => isMissing(error) ? host2.uid : null)));
  return owners.every((uid) => uid === host2.uid);
}
async function mainOf(top) {
  const link = /^gitdir:\s*(.+?)\s*$/m.exec(await textOf2(join(top, ".git")).catch(() => null) ?? "")?.[1];
  if (!link) return null;
  const folder = resolve(top, link);
  const shared = resolve(folder, (await textOf2(join(folder, "commondir")).catch(() => null) ?? "").trim());
  if (join(shared, "worktrees", basename(folder)) !== folder) return null;
  const common = await real(shared);
  return basename(common) === ".git" ? dirname(common) : common;
}
function ownFolders({ env, home }) {
  const usual = join(home, ".claude");
  const plugins = /^(.+)[\\/]data[\\/][^\\/]+[\\/]?$/.exec(env.CLAUDE_PLUGIN_DATA ?? "")?.[1];
  const moved = env.CLAUDE_CODE_PLUGIN_CACHE_DIR?.replace(/^~(?=[\\/])/, home);
  const holder = plugins && /^(.+)[\\/]plugins$/.exec(plugins)?.[1];
  const config = holder && (holder === usual || !moved || resolve(moved) !== resolve(plugins)) ? holder : env.CLAUDE_CONFIG_DIR || usual;
  return { config, plugins: plugins ?? join(config, "plugins") };
}
async function placeOf(host2, root) {
  const place = { ...await projectOf(host2, root), ...ownFolders(host2) };
  const { local } = await projectSettings(host2, place);
  const listed2 = isDict(local?.permissions) ? local.permissions.additionalDirectories : null;
  const added = (Array.isArray(listed2) ? listed2 : []).filter((path) => typeof path === "string" && path).map((path) => resolve(root, path.replace(/^~(?=[\\/]|$)/, host2.home)));
  return { ...place, added };
}
async function projectOf(host2, root) {
  const home = await real(host2.home);
  const near = [];
  for (let folder = root; ; folder = dirname(folder)) {
    if (await real(folder) === home) break;
    near.push(folder);
    if (await stat(join(folder, ".git")).catch(() => null)) return await isOwn(host2, folder) ? { root, near, main: await mainOf(folder) } : { root, near: [root], main: null };
    if (dirname(folder) === folder) break;
  }
  return { root, near: [root], main: null };
}
async function projectSettings(host2, { root, near, main, config }) {
  const own2 = await real(config);
  const top = main ?? near.at(-1);
  const read2 = async (folder, name) => {
    const path = join(folder, ".claude");
    return await real(path) === own2 ? {} : settingsIn(join(path, name));
  };
  const far = top !== root && host2.platform !== "win32" && await isOwn(host2, top);
  const [project2, near_, top_] = await Promise.all([read2(root, "settings.json"), read2(root, "settings.local.json"), far ? read2(top, "settings.local.json") : {}]);
  return { project: project2, local: together([near_, top_]) };
}
function optionsIn(host2, { policy, user, project: project2, local }) {
  const saved = [user, policy].reduce((all, one) => {
    const configs = isDict(one?.pluginConfigs) ? Object.entries(one.pluginConfigs) : [];
    return configs.reduce((held2, [id, entry]) => id.split("@")[0] === PLUGIN2 && isDict(entry) && isDict(entry.options) ? { ...held2, ...entry.options } : held2, all);
  }, {});
  return Object.fromEntries(OPTIONS.map((name) => {
    const variable = `CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`;
    const isTheirs = [project2, local].some((one) => !one || one.env !== void 0 && !isDict(one.env) || Object.keys(one.env ?? {}).some((key) => (host2.platform === "win32" ? key.toUpperCase() : key) === variable));
    return [name, isTheirs ? saved[name] : host2.env[variable]];
  }));
}
async function overrides({ near, config }) {
  const own2 = join(config, OVERRIDES);
  const user = parsed(await textOf2(own2).catch(() => null));
  for (const folder of near) {
    const path = join(folder, ".claude", OVERRIDES);
    if (!(await stat(path).catch(() => null))?.isFile()) continue;
    return await real(path) === await real(own2) ? { user } : { user, project: parsed(await textOf2(path, PROJECT_MAX).catch(() => null)) };
  }
  return { user };
}
async function readMachine(host2, place) {
  const env = new Map(VARIABLES.flatMap((name) => host2.env[name] ? [[name, host2.env[name]]] : []));
  const [policy, user, theirs, files, shipped] = await Promise.all([
    policyOf(host2, place.config),
    settingsIn(join(place.config, "settings.json")),
    projectSettings(host2, place),
    overrides(place),
    readFile(join(host2.plugin, "config/models.json"), "utf8")
  ]);
  const settings = Object.fromEntries(Object.entries({ policy, user, ...theirs }).filter(([, found]) => found));
  return {
    files: { shipped: JSON.parse(shipped), ...files },
    options: optionsIn(host2, { policy, user, ...theirs }),
    env,
    settings,
    anyCase: host2.platform === "win32"
  };
}

// classic/agents.ts
var MANIFEST = ".claude-plugin/plugin.json";
var HEAD = 24e3;
var MOST = 500;
var DEEP = 6;
var BUILT_IN = ["general-purpose", "Explore", "Plan", "web-fetch", "claude", "claude-code-guide", "statusline-setup"];
async function headOf(path) {
  const file = await open(path).catch(() => null);
  if (!file) return null;
  try {
    const { buffer, bytesRead } = await file.read(Buffer.alloc(HEAD), 0, HEAD, 0);
    return buffer.toString("utf8", 0, bytesRead).replaceAll("\r\n", "\n");
  } catch {
    return null;
  } finally {
    await file.close();
  }
}
async function filesIn(folder, depth = 0) {
  if (/\.md$/i.test(folder)) return [folder];
  const entries2 = await readdir2(folder, { withFileTypes: true }).catch((error) => isMissing(error) ? [] : null);
  if (!entries2 || entries2.length > MOST) return null;
  const found = await Promise.all(entries2.map(async (entry) => {
    const path = join2(folder, entry.name);
    const kind = entry.isSymbolicLink() ? await stat2(path).catch(() => null) : entry;
    if (kind?.isDirectory()) return depth < DEEP ? filesIn(path, depth + 1) : [];
    return kind?.isFile() && /\.md$/i.test(entry.name) ? [path] : [];
  }));
  return found.includes(null) || found.flat().length > MOST ? null : found.flat();
}
var jsonIn = async (path) => parsed(await textOf2(path).catch(() => null));
var dictOf = (value) => isDict(value) ? value : {};
var isPath = (value) => typeof value === "string" && !!value;
async function sourceOf(market, plugin) {
  const { source: kind, path } = dictOf(dictOf(market).source);
  if (!isPath(path) || kind !== "directory" && kind !== "file") return [];
  const top = kind === "file" ? dirname2(dirname2(path)) : path;
  const { plugins, metadata } = await jsonIn(kind === "file" ? path : join2(top, ".claude-plugin/marketplace.json"));
  const base2 = dictOf(metadata).pluginRoot;
  return (Array.isArray(plugins) ? plugins : []).filter((one) => one?.name === plugin && isPath(one.source)).flatMap(({ source }) => [join2(top, source), ...isPath(base2) ? [join2(top, base2, source)] : []]);
}
async function amongSkills(folders) {
  const listed2 = await Promise.all([...new Set(folders)].map((folder) => readdir2(join2(folder, "skills")).then((names2) => names2.map((name) => join2(folder, "skills", name)), () => [])));
  const held2 = await Promise.all(listed2.flat().map(async (root) => ({ root, text: await textOf2(join2(root, MANIFEST)).catch(() => null) })));
  return held2.flatMap(({ root, text: text2 }) => text2 === null ? [] : [{ root, name: String(parsed(text2).name ?? basename2(root)) }]);
}
async function rootsOf(host2, { config, plugins, near, main }, plugin) {
  if (plugin === "model-router") return [host2.plugin];
  const projects = [...near, ...main ? [main] : []].map((folder) => join2(folder, ".claude"));
  const [installed, markets, loose] = await Promise.all([jsonIn(join2(plugins, "installed_plugins.json")), jsonIn(join2(plugins, "known_marketplaces.json")), amongSkills([config, ...projects])]);
  const roots = await Promise.all(Object.entries(dictOf(installed.plugins)).map(async ([id, copies]) => {
    const [name = "", market = ""] = id.split("@");
    if (plugin !== null && name !== plugin) return [];
    return [...Array.isArray(copies) ? copies.map((copy) => copy?.installPath) : [], ...await sourceOf(markets[market], name)];
  }));
  return [.../* @__PURE__ */ new Set([...roots.flat().filter(isPath), ...loose.filter(({ name }) => plugin === null || name === plugin).map(({ root }) => root)])];
}
async function pluginFiles(root, kind) {
  const value = (await jsonIn(join2(root, MANIFEST)))[kind];
  const listed2 = isDict(value) ? Object.entries(value).map(([name, one]) => [isDict(one) ? one.source : one, name]) : (Array.isArray(value) ? value : [value]).map((one) => [one]);
  return [{ path: join2(root, kind) }, ...listed2.flatMap(([path, name]) => typeof path === "string" && !path.includes("..") ? [{ path: join2(root, path), ...name ? { name } : {} }] : [])];
}
function finder(host2, place) {
  const read2 = /* @__PURE__ */ new Map();
  const textsIn = (folder) => {
    if (!read2.has(folder)) {
      read2.set(folder, filesIn(folder).then(async (paths) => {
        const found = paths && await Promise.all(paths.map(async (path) => ({ path, text: await headOf(path) })));
        return found && found.every(({ text: text2 }) => text2 !== null) ? found : null;
      }));
    }
    return read2.get(folder);
  };
  const folders = [
    [join2(host2.managed, ".claude/agents"), "policySettings"],
    ...[...place.near, ...place.main ? [place.main] : []].map((folder) => [join2(folder, ".claude/agents"), "projectSettings"]),
    ...place.added.map((folder) => [join2(folder, ".claude/agents"), null]),
    [join2(place.config, "agents"), "userSettings"]
  ];
  return async (agent) => {
    const [plugin, leaf] = agent.includes(":") ? [agent.split(":")[0], agent.split(":").at(-1)] : [null, agent];
    if (plugin) {
      const texts = await Promise.all((await Promise.all((await rootsOf(host2, place, plugin)).map((root) => pluginFiles(root, "agents")))).flat().map(({ path }) => textsIn(path)));
      return texts.includes(null) ? unseen(agent) : definitionOf(agent, { source: "plugin", description: null }, texts.flat());
    }
    for (const [folder, source] of folders) {
      const texts = await textsIn(folder);
      if (!texts) return unseen(agent);
      const own2 = texts.filter(({ text: text2 }) => defines(text2, leaf) !== false);
      if (own2.some(({ text: text2 }) => !source || !defines(text2, leaf))) return unseen(agent);
      if (own2.length) return definitionOf(agent, { source, description: null }, own2);
    }
    if (agent === "fork") return null;
    return BUILT_IN.includes(agent) ? { source: "builtin", name: agent, model: null, effort: null } : unseen(agent);
  };
}

// classic/store.ts
import { mkdir, open as open2, readdir as readdir3, readFile as readFile2, rename, stat as stat3, unlink, writeFile } from "node:fs/promises";
import { dirname as dirname3, join as join3 } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
var WAIT = 1500;
var STALE = 2e3;
var PAUSE = 8;
var KEPT3 = 100;
var DAYS = 14;
var DAY2 = 864e5;
var text = (value) => typeof value === "string" && value ? value : null;
var dicts2 = (value) => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)));
function sessionIn(raw) {
  const found = isDict(raw) ? raw : {};
  const turn = isDict(found.turn) && isPlain(found.turn.prompt) && isPlain(found.turn.effort) ? { prompt: found.turn.prompt, effort: found.turn.effort } : null;
  return { book: bookIn(found.book), isOpen: found.isOpen === true, model: text(found.model), effort: text(found.effort), turn, sent: dicts2(found.sent), ends: dicts2(found.ends) };
}
var sharedIn = (raw) => ({ marks: dicts2(isDict(raw) ? raw.marks : null), told: isDict(raw) && Number.isFinite(raw.told) ? raw.told : 0 });
var kept = (table, key, value) => Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value]].slice(-KEPT3));
async function read(path) {
  try {
    return JSON.parse(await readFile2(path, "utf8"));
  } catch {
    return void 0;
  }
}
async function alone(path, task) {
  const lock = `${path}.lock`;
  const until = Date.now() + WAIT;
  let isHeld = false;
  while (Date.now() < until) {
    const failed2 = await open2(lock, "wx").then((file) => file.close().then(() => ""), (error) => String(error.code));
    isHeld = !failed2;
    if (failed2 !== "EEXIST") break;
    const made = await stat3(lock).then(({ mtimeMs }) => mtimeMs, () => Date.now());
    if (Date.now() - made > STALE) await unlink(lock).catch(() => {
    });
    else await sleep(PAUSE);
  }
  try {
    return await task();
  } finally {
    if (isHeld) await unlink(lock).catch(() => {
    });
  }
}
async function update(path, shape, change) {
  await mkdir(dirname3(path), { recursive: true, mode: 448 }).catch(() => {
  });
  return alone(path, async () => {
    const was = shape(await read(path));
    const now = change(was);
    if (now === was) return now;
    const part = `${path}.${process.pid}.tmp`;
    await writeFile(part, JSON.stringify(now), { mode: 384 }).then(() => rename(part, path)).catch(() => unlink(part).catch(() => {
    }));
    return now;
  });
}
var Store = class {
  folder;
  session;
  shared;
  constructor(data, sessionId) {
    this.folder = join3(data, "sessions");
    this.session = typeof sessionId === "string" && /^[\w-]{1,100}$/.test(sessionId) ? join3(this.folder, `${sessionId}.json`) : null;
    this.shared = join3(data, "health.json");
  }
  async load() {
    return sessionIn(this.session ? await read(this.session) : null);
  }
  async loadShared() {
    return sharedIn(await read(this.shared));
  }
  async edit(change) {
    return this.session ? update(this.session, sessionIn, change) : change(sessionIn(null));
  }
  async editShared(change) {
    return update(this.shared, sharedIn, change);
  }
  /** Drops the files of sessions long over, and what a stopped hook left. */
  async sweep(now) {
    const names2 = await readdir3(this.folder).catch(() => []);
    await Promise.all(names2.map(async (name) => {
      const path = join3(this.folder, name);
      const made = await stat3(path).then(({ mtimeMs }) => mtimeMs, () => now);
      if (now - made > (name.endsWith(".json") ? DAYS * DAY2 : DAY2)) await unlink(path).catch(() => {
      });
    }));
  }
};

// classic/scene.ts
var OWN2 = ["scout", "implementer", "verifier", "architect", "reviewer"].map((name) => `model-router:${name}`);
async function hookOf(host2, input, now) {
  const text2 = (value) => typeof value === "string" && value ? value : null;
  const place = await placeOf(host2, host2.env.CLAUDE_PROJECT_DIR || text2(input.cwd) || process.cwd());
  const level = isDict(input.effort) ? input.effort.level : host2.env.CLAUDE_EFFORT;
  return {
    host: host2,
    input,
    place,
    now,
    store: new Store(host2.env.CLAUDE_PLUGIN_DATA || join4(place.plugins, "data/model-router"), input.session_id),
    agentId: text2(input.agent_id),
    model: text2(input.model),
    effort: isEffort(level) ? level : null
  };
}
async function look({ host: host2, store, place, now, agentId, model }) {
  const [machine, session, shared] = await Promise.all([readMachine(host2, place), store.load(), store.loadShared()]);
  const marks = settled(shared.marks, now);
  const world = worldOf({ ...machine, marks, now, switched: session.book.switched });
  const sessionModel = agentId ? session.model : model ?? session.model;
  const from = world.from({ parent: agentId ? model : sessionModel, nested: !!agentId, sessionModel });
  return { world, setup: new Setup(from), session, marks, define: finder(host2, place) };
}
var withMarks = ({ setup }, marks, now) => new Setup({ ...setup.input, health: healthOf(marks, now) });
var aroundOf = ({ input, agentId, effort }, { world, session }) => ({
  sessionEffort: agentId ? null : effort ?? session.effort,
  spawnerEffort: agentId ? effort : null,
  turnEffort: session.turn && session.turn.prompt === input.prompt_id ? session.turn.effort : null,
  asked: session.book.asked,
  ...world.around
});
async function sceneOf(hook, found, names2 = []) {
  const { setup, define } = found;
  const known = new Map(await Promise.all([.../* @__PURE__ */ new Set(["general-purpose", ...names2, ...setup.reg.data.rules.keys()])].map(async (name) => [name, await define(name)])));
  return { setup, now: hook.now, around: { ...aroundOf(hook, found), define: (name) => known.get(name) ?? null } };
}
var seen = ({ agentId, model, effort }, session) => {
  if (agentId || (!model || model === session.model) && (!effort || effort === session.effort)) return session;
  return { ...session, model: model ?? session.model, effort: effort ?? session.effort };
};

// classic/calls.ts
var agentOf = (toolInput) => String(toolInput.subagent_type || "general-purpose");
async function callOf(hook, found, toolInput) {
  const agent = agentOf(toolInput);
  const { agentTeams } = found.world.options;
  const isTeammate = agentTeams && !hook.agentId && !toolInput.isolation && typeof toolInput.name === "string" && !!toolInput.name.trim();
  return {
    agent,
    toolInput,
    definition: await found.define(agent),
    kind: isTeammate ? "teammate" : "subagent",
    ...aroundOf(hook, found),
    last: lastRun(found.session.book.runs, taskOf(agent, toolInput), hook.now)
  };
}
function runsUnwritten(setup, { facts, decision, sent: sent2 }) {
  const { toolInput, definition } = facts;
  const { cap, floor, subagentModel } = setup.input.options;
  if (!sent2 || !decision.model || sent2 !== decision.version || blind(definition)) return false;
  const own2 = !toolInput.model && definition?.model === sent2 && definition.source !== "project";
  if (!needsModel({ facts, reg: setup.reg, settings: setup.input.options })) return own2 || toolInput.model === sent2;
  const theirs = sent2 === subagentModel && !!definition && !definition.model && !definition.inherits && !facts.projectPins.has(VARIABLE);
  return !cap && !floor && (own2 || theirs);
}
function rewritten(setup, routed3) {
  const { decision, answer: answer3, facts: { toolInput } } = routed3;
  if (!answer3 || answer3.deny !== void 0) return null;
  const { model, ...rest } = toolInput;
  const next = answer3.dropModel ? rest : decision.action === "rewrite" && decision.model && !runsUnwritten(setup, routed3) ? { ...toolInput, model: decision.model } : { ...toolInput };
  if (answer3.effort) next.effort = answer3.effort;
  return next.model === model && next.effort === toolInput.effort ? null : next;
}
function routed2(setup, call) {
  const found = routeCall(setup, call);
  const held2 = forkHeld({ facts: found.facts, reg: setup.reg, settings: setup.input.options });
  return held2 ? { ...found, decision: held2, answer: { deny: held2.reason, effort: null } } : found;
}
function versionOf({ reg }, { facts, decision }, updated, runsOn2) {
  const named2 = facts.toolInput.model || facts.definition?.model;
  if (typeof named2 !== "string" || !runsOn2 || updated && updated.model !== facts.toolInput.model || decision.action === "deny" || reg.family(named2) !== runsOn2) return null;
  return named2.toLowerCase() === runsOn2 || reg.data.aliases.get(named2.toLowerCase()) === runsOn2 ? null : named2;
}
async function beforeAgent(hook) {
  const { input: { tool_input: toolInput, tool_use_id }, store } = hook;
  if (!isDict(toolInput)) return null;
  const found = await look(hook);
  const { setup, world } = found;
  if (world.options.mode !== "auto") return null;
  const call = await callOf(hook, found, toolInput);
  const route = routed2(setup, call);
  const { decision, answer: answer3 } = route;
  const updated = rewritten(setup, route);
  const run = runOf(setup, route);
  const id = typeof tool_use_id === "string" ? tool_use_id : "";
  await store.edit((was) => {
    const now = { ...seen(hook, was), book: counted(was.book, !!updated, !!decision.escalatedFrom) };
    if (answer3?.deny !== void 0 || !id) return now;
    const { model, effort } = toolInput;
    const sent2 = {
      asked: run.model ?? null,
      was: decision.was,
      version: versionOf(setup, route, updated, run.model ?? null),
      given: { ...model ? { model } : {}, ...effort ? { effort } : {} }
    };
    const runs3 = isFork(call.agent, call.definition) ? now.book.runs : started(now.book.runs, id, { ...run, task: taskOf(call.agent, toolInput) });
    return { ...now, book: { ...now.book, runs: runs3 }, sent: kept(now.sent, id, sent2) };
  });
  if (answer3?.deny !== void 0) return { deny: answer3.deny };
  return { ...updated ? { updated } : {}, ...answer3?.note ? { said: [answer3.note] } : {} };
}
function settle(runs3, call, agentId, end, isBack, now) {
  const { [call]: run, ...out } = runs3.out;
  if (!run) return runs3;
  const next = started({ ...runs3, out }, agentId, run);
  if (!end && !isBack) return next;
  return ended(end?.ran ? requested(next, agentId, end.ran) : next, agentId, end?.at ?? now, end?.answered ?? true);
}
function judged(shared, { setup, world }, { asked, was }, ranAs, now) {
  const family = setup.reg.family(ranAs, false);
  if (!asked || !family || world.options.force) return shared;
  const marks = ran(shared.marks, asked, ranAs, family, now, was);
  return marks === shared.marks ? shared : { ...shared, marks };
}
async function afterAgent(hook) {
  const { input: { tool_input, tool_response, tool_use_id }, store, now, agentId: caller } = hook;
  const result = isDict(tool_response) ? tool_response : {};
  const call = String(tool_use_id);
  const found = await look(hook);
  if (found.world.options.mode !== "auto") return null;
  const sent2 = found.session.sent[call];
  const models = switched(Array.isArray(result.modelsUsed) ? result.modelsUsed : []);
  if (sent2 && typeof result.resolvedModel === "string" && !models.length) {
    const ranAs = result.resolvedModel;
    await store.editShared((was) => judged(was, found, sent2, ranAs, now));
  }
  const own2 = models.length ? [swapped(models)] : [];
  const isBack = result.status === "completed";
  const scene = caller ? null : await sceneOf(hook, found);
  let said = [];
  await store.edit((was) => {
    const { [call]: _, ...rest } = was.sent;
    const agentId = typeof result.agentId === "string" ? result.agentId : call;
    const book = { ...was.book, runs: settle(was.book.runs, call, agentId, was.ends[agentId], isBack, now) };
    const done = scene ? atResult(book, scene, { agent: agentOf(isDict(tool_input) ? tool_input : {}), isBack }) : { book, said: [] };
    said = done.said;
    return { ...seen(hook, was), sent: rest, book: done.book };
  });
  return { said: [...own2, ...said] };
}
async function afterFailure(hook) {
  const { input: { tool_input: toolInput, tool_use_id, error }, store, now } = hook;
  const call = String(tool_use_id);
  const { sent: { [call]: sent2 } } = await store.edit((was) => {
    const { [call]: _, ...out } = was.book.runs.out;
    return call in was.book.runs.out ? { ...was, book: { ...was.book, runs: { ...was.book.runs, out } } } : was;
  });
  if (!sent2?.asked || sent2.version || typeof error !== "string" || !isModelError(error) || !isDict(toolInput)) return null;
  const { asked, given: given2 } = sent2;
  const found = await look(hook);
  if (found.world.options.mode !== "auto") return null;
  const { marks } = await store.editShared((was) => ({ ...was, marks: failed(was.marks, asked, error, now) }));
  const { model: _model, effort: _effort, ...rest } = toolInput;
  const offer = offerAfter(withMarks(found, marks, now), await callOf(hook, found, { ...rest, ...given2 }), asked, (marks[asked]?.fails ?? 0) >= 2);
  return offer ? { said: [offer] } : null;
}
async function afterWorkflow(hook) {
  if (hook.agentId) return null;
  const scene = await sceneOf(hook, await look(hook));
  let said = [];
  await hook.store.edit((was) => {
    const done = atResult(was.book, scene, { agent: null, isBack: false });
    said = done.said;
    return { ...seen(hook, was), book: done.book };
  });
  return { said };
}

// classic/runs.ts
import { execFile as execFile2 } from "node:child_process";
import { readdir as readdir4, realpath as realpath2, stat as stat4 } from "node:fs/promises";
import { dirname as dirname4, join as join5 } from "node:path";

// hooks/core/checks.ts
var words = (text2) => new Set(text2.trim().split(/\s+/));
var RUNNERS = words(`pytest py.test unittest tox nox jest vitest mocha rspec phpunit ctest tsc mypy pyright ruff eslint flake8 pylint clippy
  golangci-lint rubocop basedpyright bandit behave ava jasmine oxlint stylelint vue-tsc svelte-check staticcheck gotestsum ginkgo govulncheck
  standardrb brakeman cucumber phpstan psalm phpcs pest ktlint detekt clang-tidy cppcheck swiftlint hlint shellcheck bats tflint hadolint
  actionlint yamllint markdownlint markdownlint-cli2 invoke-pester`);
var SUBCOMMANDS = new Map(Object.entries({
  playwright: "test",
  cypress: "run",
  "pre-commit": "run",
  biome: "check lint ci",
  ty: "check",
  srb: "tc typecheck",
  pyre: "check",
  ng: "test lint e2e",
  dbt: "test",
  dune: "test runtest",
  gleam: "test check",
  lein: "test check"
}).map(([tool, checks]) => [tool, words(checks)]));
var NOT_CHECKS = /* @__PURE__ */ new Map([
  ["ruff", words("clean rule linter config version server analyze help format")],
  ["tox", words("list l config c quickstart q depends de devenv d")],
  ["vitest", words("list")]
]);
var FORMATTERS = /^(?:black|prettier|isort|rustfmt|(?:cargo|terraform|deno) fmt|(?:ruff|dotnet|mix|gleam) format)$/;
var FORMAT_CHECKS = words("--check -check --check-only --check-formatted --verify-no-changes");
var TASK_FIRST = words("cargo go dotnet swift mix deno bazel bazelisk flutter dart rails manage.py artisan hatch stack cabal meson terraform task mage composer");
var TASK_ANY = words("make gmake just mvn mvnw gradle gradlew rake sbt zig turbo nx lerna xcodebuild ninja");
var PACKAGES = words("npm pnpm yarn bun");
var SHELLS = words("sh bash zsh dash ksh");
var RUNS_FILES = words("tsx ts-node bun deno go perl lua julia Rscript java swift");
var WRAPPERS = new Map([
  ...[...words(`sudo env time nice nohup stdbuf npx pnpx bunx uvx nyc c8 if then else elif do while until ! { command exec eval watch xvfb-run cross-env
    caffeinate unbuffer chronic ionice arch poe`)].map((name) => [name, 0]),
  ...[
    "elixir -S",
    "devbox run",
    "mise run",
    "deno task",
    "uv run",
    "uv tool run",
    "pipx run",
    "poetry run",
    "pipenv run",
    "pdm run",
    "hatch run",
    "rye run",
    "conda run",
    "mamba run",
    "pixi run",
    "bundle exec",
    "rbenv exec",
    "asdf exec"
  ].map((name) => [name, 0]),
  ...[
    "timeout",
    "gtimeout",
    "rvm",
    "nvm exec",
    "mise exec",
    "mise x",
    "docker exec",
    "docker run",
    "docker compose run",
    "docker compose exec",
    "docker-compose run",
    "docker-compose exec",
    "podman exec",
    "podman run",
    "kubectl exec",
    "direnv exec",
    "nix develop",
    "nix shell",
    "flock",
    "script"
  ].map((name) => [name, 1])
]);
var RUNS_TASKS = words("poe");
var VALUED = words(`-C -f -I -o -W -d -t -c -F -p -b -g -x -r -u -w --directory --file --makefile --exclude-task --tests --project-dir --build-file --config --justfile
  --working-directory --working-dir --manifest-path --color --dir --taskfile --workspace --prefix --filter --package --cwd --env-file --profiles-dir --configuration --dependency --task --loglevel --reporter`);
var TASK = /^(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen|bundle|autofix|fixall|write|staged)(?![a-z\d]))(?!(?!check[:_-])[\w:.-]*[:_-]format(?![a-z\d]))(?:tests?|lint|type-?check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer|detekt)(?:[:_-][\w:.-]*)?$/i;
var SUITE = /^(?:(?:unit|e2e)(?:[_:-]tests?)?|integration[_:-]tests?)$/;
var GRADLE = /^(?!(?:clean|compile|process|assemble|bundle|install|package|pre|prepare|uninstall|validateSigning|generate|publish|merge|copy|build|write|setup|skip|list|print|watch)(?![a-z]))(?!\w*(?:Classes|Jar|Resources|Fixtures|Fix|Baseline|Watch|Compile)(?![a-z]))(?:(?:test|lint)(?![a-z])\w*|\w*(?:Tests?|Check))$/;
var SCRIPT = /^(?:\S*\/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate|runtests)\.(?:py|[cm]?[jt]s|rb|sh|ps1|cmd|bat)$/;
var BARE_SCRIPT = /^(?!-|\w*=|\/(?:usr\/(?:local\/)?)?bin\/test$)\S*\/(?:tests?|lint|check|run[_-]?tests)$/;
var MODULE_FILE = /(?:^|\/)node_modules\/([\w.-]+)\/bin\/\1\.[cm]?js$/;
var LINE2 = /^(?:\/[ckr]|-c|-command)$/i;
var POWERSHELL = /^(?:-(?:no\w+|sta|mta|login|(?:ex\w*|ep|w|windowstyle|wd|workingdirectory) \S+) )*(-(?:c|command|f|file)) ([^]+)$/i;
var PYTHON = /^(?:py|python[\d.]*|\$\{?\w+\}?)$/;
var ASSIGN = /^[A-Za-z_]\w*\+?=/;
var PRINTS = /^(?:-h|-list|-help|--(?:version|help|collect-?only|co|no-run|dry-run|just-print|recon|init|install-types|setup-(?:only|plan)|fixtures|markers|clear-?[cC]ache|list(?!-different$)[\w-]*|list[A-Z]\w*|show-?(?:only|[cC]onfig|settings|files)|print-(?:config|labels)|env-info|long-help|help-msg|generate-[\w-]+|auto-gen-config|summary|graph))(?:=|$)/;
var PRINTS_FOR = /* @__PURE__ */ new Map([
  ["tox", /^-[vqr]*[la]\w*$|^--notest$/],
  ["nox", /^-[vrR]*l/],
  ["ctest", /^-V*N/],
  ["go", /^--?[nc]$/],
  ["jest", /^-v$/],
  ["eslint", /^-v$/],
  ["pytest", /^-V$/],
  ["py.test", /^-V$/],
  ["task", /^-[a-zA-Z]*[nlaih]|^--(?:status|json)$/],
  ["rake", /^-[nPTWD]$|^--(?:prereqs|tasks|where|describe)$/],
  ["just", /^-[nls]$|^--(?:show|evaluate|dump|variables)$/],
  ["ninja", /^-[nt]$/],
  ["make", /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/],
  ["gmake", /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/],
  ["mvn", /^-D(?:skipTests|maven\.test\.skip)(?:=true)?$|^test-compile$/],
  ["mvnw", /^-D(?:skipTests|maven\.test\.skip)(?:=true)?$|^test-compile$/],
  ["gradle", /^-m$/],
  ["gradlew", /^-m$/],
  ["cargo", /^(?:archive|show-config|list)$/],
  ["mage", /^-(?:l|clean)$/],
  ["composer", /^-l$/]
]);
var CODE_CHECKS = /(?:^|[\n;:])\s*assert\b|\b(?:unittest\.(?:main|TextTestRunner)|pytest\.main|doctest\.testmod)\b/;
var CODE_WRITES = /\b(?:write\w*|open|dump|save\w*|remove|unlink|rename|replace|mkdir|makedirs|rmtree|copy\w*|move|touch|system|popen|run|call|check_call|check_output|exec\w*|eval|spawn\w*|to_\w+|setattr|getattr|__\w+__|subprocess|shutil|sqlite3|socket|requests|urllib|importlib|ctypes|venv|mailbox|tempfile|fileinput|asyncio|runpy|ensurepip|timeit|logging|zipapp|py_compile|compileall|zipfile|tarfile|gzip|bz2|lzma|cProfile|distutils|tkinter|readline|tofile|memmap|imwrite|mknod|l?chown|chmod)\b/i;
function commandsOf(text2, posix) {
  const found = [];
  const outer = [];
  let [command, word2, quoted, drop] = [{ words: [], piped: false }, null, false, false];
  let heredocs = [];
  const endWord = () => {
    if (word2 !== null && !drop) command.words.push(word2);
    if (word2 !== null) drop = false;
    word2 = null;
  };
  const endCommand = (piped = false) => {
    endWord();
    if (command.words.length) found.push(command);
    [command, drop] = [{ words: [], piped }, false];
  };
  const open3 = (joined) => {
    if (!joined) endCommand();
    outer.push({ command, word: joined ? word2 ?? "" : null, quoted, joined });
    [command, word2, quoted, drop] = [{ words: [], piped: false }, null, false, false];
  };
  const escape = posix ? "\\" : "`";
  for (let i = 0; i < text2.length; i++) {
    const [c, next] = [text2[i], text2[i + 1]];
    if (c === escape && next !== void 0) {
      i++;
      if (next !== "\n") word2 = (word2 ?? "") + (quoted && posix && !'$`"\\'.includes(next) ? c + next : next);
    } else if (/^\$?\(\(/.test(text2.slice(i, i + 3)) && text2.includes("))", i)) [word2, i] = [`${word2 ?? ""}0`, text2.indexOf("))", i) + 1];
    else if (c === "$" && next === "(") [i] = [i + 1, open3(true)];
    else if (c === '"') [quoted, word2] = [!quoted, word2 ?? ""];
    else if (quoted) word2 += c;
    else if (c === "'") {
      const end = text2.indexOf("'", i + 1);
      if (end < 0) return null;
      [word2, i] = [(word2 ?? "") + text2.slice(i + 1, end), end];
    } else if (c === "`") {
      const end = text2.indexOf("`", i + 1);
      if (end < 0) return null;
      [word2, i] = [(word2 ?? "") + text2.slice(i, end + 1), end];
    } else if (c === "#" && word2 === null) i = (text2.indexOf("\n", i) + 1 || text2.length + 1) - 2;
    else if (/[<>]/.test(c) || c === "&" && next === ">") {
      const here = c === "<" && next === "<" && text2[i + 2] !== "<" ? /^<<(-?)[ \t]*(?:'([^']+)'|"([^"]+)"|\\?([\w.!@%+-]+))(?=[\s;&|<>()]|$)/.exec(text2.slice(i, i + 200)) : void 0;
      if (here === null) return null;
      if (/^\d+$/.test(word2 ?? "")) word2 = null;
      endWord();
      if (here) {
        heredocs.push({ command, tag: here[2] ?? here[3] ?? here[4], tabs: here[1] === "-" });
        i += here[0].length - 1;
      } else if (/^[<>]\(/.test(text2.slice(i, i + 2))) [i] = [i + 1, open3(true)];
      else [i, drop] = [i + /^(?:<<<|&>>?|[<>]&|>>|>\||<>|[<>])/.exec(text2.slice(i, i + 3))[0].length - 1, true];
    } else if (c === "(" && word2?.endsWith("=")) {
      i = text2.indexOf(")", i);
      if (i < 0) return null;
    } else if (c === "(") open3(false);
    else if (c === ")") {
      const back = outer.pop();
      if (!back) [command, word2] = [{ words: [], piped: false }, null];
      else {
        endCommand();
        ({ command, word: word2, quoted } = back);
      }
    } else if (c === "\n") {
      endCommand();
      for (const { command: reader, tag, tabs } of heredocs) {
        const lines = text2.slice(i + 1).split("\n");
        const end = lines.findIndex((line) => (tabs ? line.replace(/^\t+/, "") : line) === tag);
        if (end < 0) return null;
        reader.input = lines.slice(0, end).join("\n");
        i += lines.slice(0, end + 1).join("\n").length + 1;
      }
      heredocs = [];
    } else if (/[;&|]/.test(c)) {
      const pipe = c === "|" && next !== "|";
      endCommand(pipe);
      if (next === c || pipe && next === "&") i++;
    } else if (/\s/.test(c)) endWord();
    else word2 = (word2 ?? "") + (c === "\\" ? "/" : c);
  }
  endCommand();
  return quoted || outer.length || heredocs.length ? null : found;
}
var base = (word2) => word2.replace(/^.*\//, "").replace(/\.(?:exe|cmd|bat)$/i, "");
var isTool = (word2) => {
  const name = base(word2);
  return RUNNERS.has(name.toLowerCase()) || SUBCOMMANDS.has(name) || TASK_FIRST.has(name) || TASK_ANY.has(name) || PACKAGES.has(name) || SHELLS.has(name) || WRAPPERS.has(name) || PYTHON.test(name) || FORMATTERS.test(name) || /^(?:node|ruby|php|coverage|docker(?:-compose)?|podman|kubectl|uv|poetry|bundle|cmd|pwsh|powershell)$/.test(name);
};
var isKnown = (word2) => isTool(word2) || SCRIPT.test(word2);
var prints = (args, tool = "") => {
  const own2 = args.includes("--") ? args.slice(0, args.indexOf("--")) : args;
  return args.some((arg) => PRINTS.test(arg)) || own2.some((arg) => PRINTS_FOR.get(tool)?.test(arg));
};
var isTask = (word2) => word2 !== void 0 && (TASK.test(word2) || SUITE.test(word2));
function afterFlags(args, valued = VALUED) {
  let i = 0;
  while (i < args.length && /^(?:-|\+\w)/.test(args[i])) i += args[i] === "--" ? 1 : valued.has(args[i]) ? 2 : 1;
  return args.slice(i);
}
function unwrapped(from) {
  let [rest, task] = [from, false];
  for (; ; ) {
    while (rest.length && ASSIGN.test(rest[0])) rest = rest.slice(1);
    if (!rest.length) return { rest, task };
    const name = base(rest[0]);
    const run = /^(?:docker(?:-compose)?|podman|kubectl)$/.test(name) ? rest.findIndex((word2) => word2 === "run" || word2 === "exec") : -1;
    if (run > 0 && rest.slice(1, run).some((word2) => /^--(?:dry-run|version|help)$/.test(word2))) return { rest: [], task };
    if (run > 0) rest = [name, ...rest.slice(0, run).includes("compose") ? ["compose"] : [], ...rest.slice(run)];
    const key = [3, 2, 1].map((n) => [name, ...rest.slice(1, n)].join(" ")).find((words2) => WRAPPERS.has(words2));
    if (key === void 0) {
      const dashes = isKnown(name) ? -1 : rest.indexOf("--");
      if (dashes < 0 || !isTool(rest[dashes + 1] ?? "")) return { rest, task };
      [rest, task] = [rest.slice(dashes + 1), false];
      continue;
    }
    if (key === "command" && /^-[vV]/.test(rest[1] ?? "")) return { rest: [], task };
    let [i, own2] = [key.split(" ").length, WRAPPERS.get(key)];
    for (; i < rest.length; i++) {
      const word2 = rest[i];
      if (word2 === "--") own2 = 0;
      else if (/^[-+]./.test(word2)) {
        if (!word2.includes("=") && !/^[-+]/.test(rest[i + 1] ?? "-") && !isKnown(rest[i + 1]) && (VALUED.has(word2) || !/x$/.test(key))) i++;
      } else if (!ASSIGN.test(word2) && (!own2-- || isKnown(word2))) break;
    }
    ;
    [rest, task] = [rest.slice(i), RUNS_TASKS.has(key) || / (?:run|task)$/.test(key)];
    if (key === "hatch run" && rest[0]?.includes(":")) rest = [rest[0].replace(/^.*:/, ""), ...rest.slice(1)];
  }
}
function resolve2(path, { cwd, home }) {
  const full = path.startsWith("~") ? `${home ?? "~"}/${path.slice(1)}` : /^(?:\/|[A-Za-z]:)/.test(path) ? path : `${cwd}/${path}`;
  const parts = [];
  for (const part of full.split("/")) if (part === "..") parts.pop();
  else if (part && part !== ".") parts.push(part);
  return `${full.startsWith("/") ? "/" : ""}${parts.join("/")}`;
}
var isInside = (path, where) => !where || /^\$/.test(path) || `${resolve2(path, where)}/`.startsWith(`${where.root.replace(/\/$/, "")}/`);
var isChanged = (path, where) => !!where?.changed?.has(resolve2(path, where));
var codeChecks = (code) => code.length < 32e3 && CODE_CHECKS.test(code) && !CODE_WRITES.test(code);
function scriptChecks([script, ...args], where) {
  if (!script || prints(args)) return false;
  return isChanged(script, where) || isInside(script, where) && (SCRIPT.test(script) || BARE_SCRIPT.test(script) || script.endsWith(".sh") && args.some((arg) => SCRIPT.test(arg.split(/[:[]/)[0])));
}
function packageChecks(name, args, where, deep) {
  const valued = name === "pnpm" ? new Set([...VALUED].filter((flag) => flag !== "-w" && flag !== "-r")) : VALUED;
  let rest = afterFlags(args, valued);
  if (name === "yarn" && rest[0] === "workspace") rest = rest.slice(2);
  if (name === "yarn" && rest[0] === "workspaces") rest = rest.slice(rest[1] === "foreach" ? 2 : 1);
  const verb = rest[0] ?? "";
  if (/^(?:run|run-script|exec|x|dlx)$/.test(verb)) rest = afterFlags(rest.slice(1), valued);
  const named2 = verb !== rest[0];
  if (name === "npm" && !named2) return /^(?:t|tst|test)$/.test(verb) && !prints(rest.slice(1));
  if (isTask(rest[0]) || rest[0] === "t") return !prints(rest.slice(1));
  return named2 || name !== "npm" ? isTool(rest[0] ?? "") && runs2({ words: [...rest], piped: false }, where, deep) : false;
}
function runs2(command, where, deep) {
  const { rest, task } = unwrapped(command.words);
  const [word2 = "", ...args] = rest;
  const [name, second = ""] = [base(word2), args[0] ?? ""];
  const again = (more) => runs2({ ...command, words: [...more] }, where, deep);
  if (!word2) return false;
  if (task && isTask(word2)) return !prints(args);
  if (name === "nix-shell") return args.some((arg, n) => /^--(?:run|command)$/.test(arg) && runsCheck(args[n + 1] ?? "", where, true, deep + 1));
  if (SHELLS.has(name)) {
    const code = args.findIndex((arg) => /^-\w*c\w*$/.test(arg));
    const script = args.findIndex((arg, n) => !/^[-+]/.test(arg) && !/^[-+]\w*o$/.test(args[n - 1] ?? ""));
    if (args.some((arg) => /^-\w*n/.test(arg))) return false;
    if (code >= 0 && (script < 0 || code < script)) return runsCheck(args[code + 1] ?? "", where, true, deep + 1);
    if (script >= 0 && !args.some((arg, n) => n < script && /^-\w*s/.test(arg))) return scriptChecks(args.slice(script), where);
    return command.input !== void 0 && runsCheck(command.input, where, true, deep + 1);
  }
  if (/^(?:cmd|powershell|pwsh)$/i.test(name)) {
    const given2 = args.map((arg, n) => n && /[\s&|;<>()]/.test(arg) && !args[n - 1].match(LINE2) ? `'${arg}'` : arg).join(" ");
    const [, flag = "", line = ""] = (/^cmd$/i.test(name) ? /^(?:\/[a-bd-jl-qs-z](?::\w+)? )*(\/[ckr]) ([^]+)$/i : POWERSHELL).exec(given2) ?? [];
    return /^-f/i.test(flag) ? /^\S+\.ps1(?:\s|$)/i.test(line) && scriptChecks(line.replaceAll("\\", "/").split(" "), where) : runsCheck(line, where, false, deep + 1);
  }
  if (PYTHON.test(name) || name === "coverage" && second === "run") {
    const given2 = name === "coverage" ? args.slice(1) : args;
    const at = given2.findIndex((arg, n) => !/^-[WX]$/.test(given2[n - 1] ?? "") && (/^-[A-Za-z]*[cm]$/.test(arg) || !arg.startsWith("-") || arg === "-"));
    const [flag = "-", what = ""] = given2.slice(at < 0 ? given2.length : at);
    if (/^-\w*c$/.test(flag)) return codeChecks(what);
    if (/^-\w*m$/.test(flag)) return isTool(what) && again(given2.slice(at + 1));
    return flag === "-" ? !command.piped && codeChecks(command.input ?? "") : again(given2.slice(at)) && (isKnown(flag) || isChanged(flag, where));
  }
  if (name === "node" || name === "ruby" || name === "php") {
    if (name === "node" && args.includes("--test")) return !prints(args);
    if (args.some((arg) => /^(?:-[wvdlpa]*c|--check|-\w*e|-r|--eval|--print|-p)$/.test(arg) && !(name === "node" && arg === "-r"))) return false;
    const [file = "", ...rest2] = afterFlags(args);
    return again([MODULE_FILE.exec(file)?.[1] ?? file, ...rest2]);
  }
  if (RUNS_FILES.has(name) && isChanged(afterFlags(args[0] === "run" ? args.slice(1) : args)[0] ?? "", where)) return !prints(args);
  if (PACKAGES.has(name)) return packageChecks(name, args, where, deep);
  if (FORMATTERS.test(name) || FORMATTERS.test(`${name} ${second}`)) return !prints(args) && args.some((arg) => FORMAT_CHECKS.has(arg));
  if (prints(args, name)) return false;
  const first = afterFlags(args)[0] ?? "";
  if (RUNNERS.has(name.toLowerCase())) return !NOT_CHECKS.get(name)?.has(first);
  if (SUBCOMMANDS.has(name)) return SUBCOMMANDS.get(name).has(first);
  if (name === "composer") {
    const named2 = /^run(?:-script)?$/.test(first) ? afterFlags(args.slice(args.indexOf(first) + 1))[0] : first === "validate" ? "" : first;
    return TASK.test(named2 ?? "");
  }
  if (TASK_FIRST.has(name)) return TASK.test(first) || name === "task" && SUITE.test(first);
  if (TASK_ANY.has(name)) {
    const targets = args.filter((_, n) => !VALUED.has(args[n - 1] ?? "") || name === "nx" && args[n - 1] === "-t").flatMap((arg) => name === "nx" ? arg.replace(/^--?t(?:argets?)?=/, "").split(",") : [arg]);
    return targets.some((target, n) => {
      const own2 = target.replace(/^.*:/, "");
      return TASK.test(target) || TASK.test(own2) || name.startsWith("gradle") && (own2 === "build" || GRADLE.test(own2)) || SUITE.test(target) && (/^g?make$/.test(name) || name === "just" && !n) || name === "sbt" && /^(?:[\w.-]+[/:])*test(?:Only|Quick)?(?:\s|$)/.test(target);
    });
  }
  return scriptChecks(rest, where);
}
function runsCheck(line, where = null, posix = true, deep = 0) {
  let at = where;
  const commands = (deep > 3 ? null : commandsOf(line, posix)) ?? [];
  for (const [n, command] of commands.entries()) {
    const before = commands[n - 1];
    const fed = command.piped && before?.input !== void 0 && before.words.join(" ") === "cat";
    if (runs2(fed ? { ...command, input: before.input, piped: false } : command, at, deep)) return true;
    const { rest } = unwrapped(command.words);
    if (at && /^(?:cd|pushd|chdir|Set-Location|sl|Push-Location)$/i.test(rest[0] ?? "")) at = { ...at, cwd: resolve2(afterFlags(rest.slice(1))[0] ?? "~", at) };
  }
  return false;
}
var NOT_STARTED = [
  /^(?:.{0,200}: )?command not found(?:: \S+)?$/m,
  /^\S*python\S*: No module named \S+$/m,
  /^\S*sh: .{0,200}(?:syntax error|No such file or directory|Permission denied)/m,
  /^zsh: parse error/m,
  /is not recognized as (?:an internal or external command|the name of a cmdlet)/,
  /^npm (?:error|ERR!) Missing script/m,
  /^(?:g?make|just)\S*: \*\*\* No rule to make target/m,
  /^=* ?no tests ran\b/m,
  /^Ran 0 tests\b/m
];
var neverRan = (text2) => NOT_STARTED.some((line) => line.test(text2.length > 4e4 ? `${text2.slice(0, 2e4)}
${text2.slice(-2e4)}` : text2));

// classic/log.ts
import { open as openFile } from "node:fs/promises";
var TAIL = 4 * 1024 * 1024;
var WHOLE = 48 * 1024 * 1024;
var OUTPUT = 4e4;
async function lastLines(path, most) {
  const file = await openFile(path).catch(() => null);
  if (!file) return [];
  try {
    const { size } = await file.stat();
    const from = Math.max(0, size - most);
    const { buffer, bytesRead } = await file.read(Buffer.alloc(size - from), 0, size - from, from);
    return buffer.toString("utf8", 0, bytesRead).split("\n").slice(from ? 1 : 0);
  } catch {
    return [];
  } finally {
    await file.close();
  }
}
function textIn(content) {
  const parts = Array.isArray(content) ? content.map((part) => isDict(part) && typeof part.text === "string" ? part.text : "") : [typeof content === "string" ? content : ""];
  const all = parts.join("\n");
  return all.length > OUTPUT ? `${all.slice(0, OUTPUT / 2)}
${all.slice(-OUTPUT / 2)}` : all;
}
async function logOf(path, since = 0, most = WHOLE) {
  const log = { startedAt: 0, models: [], effort: null, steps: [] };
  if (typeof path !== "string") return log;
  const open3 = /* @__PURE__ */ new Map();
  for (const line of await lastLines(path, most)) {
    if (!/"type":\s*"(?:assistant|user)"/.test(line)) continue;
    let row;
    try {
      row = JSON.parse(line);
    } catch {
      continue;
    }
    const at = Date.parse(String(row.timestamp));
    if (!isDict(row.message) || !(at > since) || row.type !== "assistant" && row.type !== "user") continue;
    log.startedAt ||= at;
    if (row.type === "assistant") {
      for (const model of [row.requestedModel, row.message.model]) if (typeof model === "string" && !model.startsWith("<")) log.models.push(model);
      log.effort = typeof row.effort === "string" ? row.effort : null;
    }
    for (const part of Array.isArray(row.message.content) ? row.message.content : []) {
      if (!isDict(part)) continue;
      if (part.type === "tool_use") open3.set(String(part.id), { tool: String(part.name), input: isDict(part.input) ? part.input : {}, at, cwd: typeof row.cwd === "string" ? row.cwd : "" });
      const call = part.type === "tool_result" ? open3.get(String(part.tool_use_id)) : void 0;
      if (call) log.steps.push({ ...call, end: at, isError: part.is_error === true, output: textIn(part.content) });
    }
  }
  return log;
}

// classic/runs.ts
var EDITS = ["Edit", "Write", "NotebookEdit"];
var SHELLS2 = ["Bash", "PowerShell"];
var LOOKS = ["Read", "Grep", "Glob", ...SHELLS2];
var READS = /^\s*(?:cat|head|tail|ls|pwd|wc|grep|rg|git\s+(?:status|diff|log|show))\b[^>;&|`$]*$/;
var MOST2 = 200;
var SIBLINGS = 20;
var SLACK = 20;
async function agentStarts(hook) {
  const { options: { mode, verifyGate } } = (await look(hook)).world;
  const note = mode === "auto" && hook.input.agent_type !== "fork" ? startNote(String(hook.input.agent_type ?? ""), verifyGate) : null;
  return note ? { said: [note] } : null;
}
var fileOf = ({ input }) => {
  const path = input.file_path ?? input.notebook_path;
  return typeof path === "string" ? path : null;
};
var editsIn = ({ steps }) => steps.filter((step2) => EDITS.includes(step2.tool) && !step2.isError && fileOf(step2));
var real2 = async (path) => slashed(await realpath2(path).catch(() => path));
async function project({ place }) {
  const root = await real2(place.near.at(-1));
  return { root, within: async (path) => {
    const full = await real2(path);
    return full.startsWith(`${root}/`) ? full.slice(root.length + 1) : null;
  } };
}
async function writesIn(log, within2) {
  const found = await Promise.all(editsIn(log).map(async (step2) => ({ path: await within2(fileOf(step2)), at: step2.end })));
  return found.filter((one) => one.path !== null);
}
async function checksIn({ host: host2, input }, { steps }, root, writes, work) {
  const before = unsettled(work);
  const found = await Promise.all(steps.map(async ({ tool, input: { command }, cwd, output, at }) => {
    if (!SHELLS2.includes(tool) || typeof command !== "string") return [];
    const changed = new Set([...before, ...writes.filter((one) => one.at <= at).map(({ path }) => path)].map((path) => `${root}/${path}`));
    const where = { cwd: await real2(cwd || String(input.cwd ?? root)), root, home: slashed(host2.home), changed };
    return runsCheck(command, where, tool === "Bash") && !neverRan(output) ? [at] : [];
  }));
  return found.flat();
}
var changedIn = (root) => new Promise((done) => {
  const args = ["-c", "core.fsmonitor=false", "-C", root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames"];
  execFile2("git", args, { timeout: 4e3, maxBuffer: 16 * 1024 * 1024, windowsHide: true, env: { ...process.env, GIT_OPTIONAL_LOCKS: "0" } }, (error, out) => done(error ? [] : out.split("\0").filter((row) => row && !row.slice(0, 2).includes("D")).map((row) => row.slice(3)).filter(isWork).slice(0, MOST2)));
});
async function writtenByOthers({ input }, since) {
  const own2 = String(input.agent_transcript_path);
  const folder = dirname4(own2);
  const names2 = (await readdir4(folder).catch(() => [])).filter((name) => name.endsWith(".jsonl") && join5(folder, name) !== own2);
  const live = await Promise.all(names2.map(async (name) => ({ path: join5(folder, name), at: await stat4(join5(folder, name)).then(({ mtimeMs }) => mtimeMs, () => 0) })));
  const paths = live.filter(({ at }) => at >= since).sort((a, b) => b.at - a.at).slice(0, SIBLINGS).map(({ path }) => path);
  const logs = await Promise.all([input.transcript_path, ...paths].map((path) => logOf(path, since, TAIL)));
  return logs.flatMap((log) => editsIn(log).map((step2) => fileOf(step2)));
}
async function byItsShell(hook, log, root, within2) {
  const ran2 = log.steps.filter(({ tool, input: { command } }) => SHELLS2.includes(tool) && !READS.test(String(command)));
  if (!ran2.length) return [];
  const files = await Promise.all((await changedIn(root)).map(async (path) => ({ path, at: await stat4(join5(root, path)).then(({ mtimeMs }) => mtimeMs, () => 0) })));
  const inside = files.filter(({ at }) => ran2.some((step2) => at >= step2.at - SLACK && at <= step2.end + SLACK));
  if (!inside.length) return [];
  const tools = [...editsIn(log).map((step2) => fileOf(step2)), ...await writtenByOthers(hook, log.startedAt)];
  const written2 = new Set(await Promise.all(tools.map(within2)));
  return inside.filter(({ path }) => !written2.has(path));
}
async function agentStops(hook) {
  const { input, store, now, agentId, model, effort } = hook;
  if (!agentId) return null;
  const { setup, world: { options }, session } = await look(hook);
  const { reg } = setup;
  const log = await logOf(input.agent_transcript_path, session.ends[agentId]?.at ?? 0);
  const isAuto = options.mode === "auto";
  const watches = isAuto && options.verifyGate;
  const name = typeof input.agent_type === "string" ? input.agent_type : null;
  const answered = typeof input.last_assistant_message === "string" && !!input.last_assistant_message.trim();
  const { root, within: within2 } = await project(hook);
  const edits = watches ? await writesIn(log, within2) : [];
  const shell = watches ? await byItsShell(hook, log, root, within2) : [];
  const reviewed = answered && !!name && isReviewer(name) && log.steps.some(({ tool }) => LOOKS.includes(tool));
  const checks = watches ? [...await checksIn(hook, log, root, edits, session.book.work), ...reviewed ? [log.startedAt] : []] : [];
  const lines = isAuto ? [options.cap || options.floor ? movedOutside(setup, name, log.models) : null, watches ? shellNote(agentId, shell.map(({ path }) => path).sort()) : null] : [];
  const family = reg.family(model ?? log.models.at(-1));
  const at = log.effort ?? effort;
  const isOneModel = new Set(log.models.map((one) => reg.family(one) ?? one)).size <= 1;
  const end = { at: now, ran: family ? { model: family, effort: at, level: reg.rung(family, at) } : null, answered: answered && isOneModel };
  await store.edit((was) => {
    let work = was.book.work;
    for (const { path, at: at2 } of edits) work = wrote(work, path, at2, at2, false);
    for (const { at: at2 } of [...edits, ...shell]) work = edited(work, at2);
    for (const started2 of checks) work = checked(work, started2);
    const runs3 = end.ran ? requested(was.book.runs, agentId, end.ran) : was.book.runs;
    const book = { ...was.book, runs: ended(runs3, agentId, now, end.answered), work };
    return { ...was, ends: kept(was.ends, agentId, end), book: lines.reduce(later, book) };
  });
  return null;
}
async function ownChecks(hook, book) {
  const { root, within: within2 } = await project(hook);
  const log = await logOf(hook.input.transcript_path, (book.work.edited ?? 0) - 1, TAIL);
  return checksIn(hook, log, root, await writesIn(log, within2), book.work);
}

// hooks/core/report.ts
var floorText = ({ cap, floor, floorIgnored }) => floorIgnored ? ` Floor **${floorIgnored}** is ignored, because the cap (${cap}) is weaker.` : floor ? ` Floor: **${floor}**.` : "";
function unnamedText(setup) {
  const { reg } = setup;
  const { unnamed } = reg.data;
  if (!unnamed) return "";
  const model = reg.select(unnamed.needs);
  if (!model || !setup.usable().includes(model)) {
    return ` Your \`unnamed\` setting names ${model}, which isn't usable here, so a subagent call that names neither model nor effort runs at standard.`;
  }
  return ` Your \`unnamed\` setting runs a subagent call at standard that names no effort either on ${model} at ${unnamed.effort} in a session on a model stronger than ${model}.`;
}
function atLevel(setup, level) {
  const { reg, lists } = setup;
  const [own2, usable] = [reg.modelFor(level), setup.usable()];
  const model = own2 && usable.length ? reg.clamp(own2, usable) : null;
  const cap = lists.effortCap(model, setup.runsAs(model));
  const [effort, held2] = capped(reg.effortOn(level, model), cap, lists.lockedEffort);
  return { model, effort, held: held2.replace("; ", "") };
}
function policyText(setup, agents) {
  const { reg, input: { options } } = setup;
  const [usable, off] = [setup.usable(), reg.byStrength().filter((name) => !setup.usable().includes(name))];
  const rows2 = LEVELS.map((level) => {
    const { model, effort, held: held2 } = atLevel(setup, level);
    return `| ${level} | ${model ?? "left as it is"} | ${effort ?? "as the agent or session sets it"}${held2 ? ` (${held2})` : ""} |`;
  });
  return [
    `Routing: **${options.mode}**. Cap: **${options.cap ?? "none"}**.${floorText(options)} Models in use: ${listed(usable) || "none"}${off.length ? ` (not in use: ${listed(off)})` : ""}. Delegation: **${options.delegation}**.`,
    "",
    "A model named on a call, by a rule or by the agent stands for the lowest level it runs, and runs at that level's effort when nobody chose one. A call that names none runs on its agent's own model (the parent's, for `inherit`), else on CLAUDE_CODE_SUBAGENT_MODEL when it is set, else at the level its tools put it: lookup for an agent that can't edit, write or run commands and for the built-in Explore, Plan, web-fetch and claude-code-guide, standard for any other, raised to a rule's level." + unnamedText(setup),
    "",
    "| Level | Model | Effort |",
    "| :- | :- | :- |",
    ...rows2,
    "",
    "| A call that names no model, to | Runs on | Effort |",
    "| :- | :- | :- |",
    ...agents.map((call) => {
      const { decision } = routeCall(setup, call);
      return `| ${plain(call.agent)} | ${decision.action === "deny" ? "refused" : decision.model ?? decision.was ?? "the session's model"} | ${decision.effort ?? "as the agent or session sets it"} |`;
    })
  ].join("\n");
}

// classic/skills.ts
import { readdir as readdir5 } from "node:fs/promises";
import { basename as basename3, dirname as dirname5, join as join6, relative } from "node:path";
var SKILLS = 2e3;
var FOLDERS = 2e4;
var DEPENDENCIES = "node_modules";
async function filesAt(paths) {
  const texts = await Promise.all(paths.map(async (path) => ({ path, text: await headOf(path) })));
  return texts.flatMap(({ path, text: text2 }) => text2 === null ? [] : [{ path, skill: skillIn(text2) }]);
}
async function skillFolders(top) {
  const found = [];
  const last = [];
  let left = FOLDERS;
  for (let level = [top]; level.length && left > 0; ) {
    const now = level.slice(0, left);
    left -= now.length;
    const listed2 = await Promise.all(now.map((folder) => readdir5(folder, { withFileTypes: true }).then((entries2) => entries2.filter((one) => one.isDirectory() || one.name === ".claude").map((one) => join6(folder, one.name)), () => [])));
    level = [];
    for (const path of listed2.flat()) {
      const name = basename3(path);
      if (name === ".claude") found.push(join6(path, "skills"));
      else if (name !== ".git") (name === DEPENDENCIES ? last : level).push(path);
    }
    if (!level.length) level = last.splice(0);
  }
  return found;
}
async function skillsIn(folder) {
  const names2 = await readdir5(folder).catch((error) => isMissing(error) ? [] : null);
  return names2 && names2.length <= SKILLS ? [join6(folder, "SKILL.md"), ...names2.map((name) => join6(folder, name, "SKILL.md"))] : null;
}
var commandIn = (folder, parts) => /\.md$/i.test(folder) ? basename3(folder).slice(0, -3) === parts.at(-1) ? [folder] : [] : parts.some((part) => /[\\/]|^\.\.?$/.test(part)) ? [] : [`${join6(folder, ...parts)}.md`];
var answers = ({ path, skill: { name } }, names2) => name === void 0 || names2.some((one) => [basename3(dirname5(path)), name].some((own2) => own2?.toLowerCase() === one.toLowerCase()));
async function filesOf({ host: host2, place }, name, isWide) {
  const parts = name.split(":");
  const names2 = [name, parts.at(-1)];
  const own2 = [join6(host2.managed, ".claude"), place.config];
  const settled2 = /[\\/:]|^\.\.?$/.test(name) ? [] : await filesAt(own2.map((folder) => join6(folder, "skills", name, "SKILL.md")));
  if (settled2[0] && !settled2[0].skill.yields) return settled2.slice(0, 1);
  const starts = [...place.near, ...place.main ? [place.main] : [], ...place.added].map((folder) => join6(folder, ".claude"));
  const named2 = parts.length > 1 ? await rootsOf(host2, place, parts[0]) : [];
  const roots = named2.length ? named2 : await rootsOf(host2, place, null);
  const [below2, pluginSkills, pluginCommands] = await Promise.all([
    isWide ? skillFolders(place.near.at(-1)) : [],
    Promise.all(roots.map((root) => pluginFiles(root, "skills"))),
    Promise.all(roots.map((root) => pluginFiles(root, "commands")))
  ]);
  const folders = [.../* @__PURE__ */ new Set([...starts.map((folder) => join6(folder, "skills")), ...below2, ...own2.map((folder) => join6(folder, "skills")), ...pluginSkills.flat().map(({ path }) => path)])];
  const listed2 = await Promise.all(folders.map(skillsIn));
  if (listed2.includes(null)) return null;
  const commands = [
    ...[...own2, ...starts].flatMap((folder) => commandIn(join6(folder, "commands"), parts)),
    ...pluginCommands.flat().flatMap(({ path, name: own3 }) => own3 === parts.at(-1) ? [path] : commandIn(path, named2.length ? parts.slice(1) : parts))
  ];
  const [skills, typed] = await Promise.all([filesAt(listed2.flat()), filesAt(commands)]);
  return [...skills.filter((file) => answers(file, names2)), ...typed];
}
var HOW = "max_tier or min_tier in /config";
async function outside2(hook, found, { path, skill: { agent, model } }) {
  const { setup } = found;
  const { reg, input: { options: { cap, floor } } } = setup;
  const isParents = model?.toLowerCase() === "inherit";
  const type = isParents ? "fork" : agent ?? "general-purpose";
  const toolInput = { subagent_type: type, prompt: "", description: "", ...model && !isParents ? { model } : {} };
  const definition = isParents ? null : await found.define(type);
  const { answer: answer3, decision, facts } = routeCall(setup, { agent: type, toolInput, definition, kind: "subagent", ...aroundOf(hook, found), last: null });
  const ran2 = isParents ? facts.parent : decision.was;
  const under = relative(hook.place.near.at(-1), path);
  const file = under.startsWith("..") ? path : under;
  const change = `Another \`model\` in ${/^[\w@.:/\\ -]{1,200}$/.test(file) ? file : "the skill's file"} lets it, or ${HOW}.`;
  const isHidden = model === void 0 || !isParents && (agent === void 0 || !model && blind(definition));
  if (isHidden || !reg.has(ran2)) {
    const isEarly = !isHidden && !setup.input.sessionModel;
    return `Model Router: this skill starts an agent of its own on a model that can't be told${isEarly ? " before this session has answered once" : ""}, so nothing shows it stays inside your max_tier and min_tier, and it can't run${isEarly ? " yet. Send another prompt first" : ""}. ${change}`;
  }
  if (cap && reg.stronger(ran2, cap)) return `Model Router: this skill starts an agent of its own on ${ran2}, above the max_tier you set (${cap}), so it can't run. ${change}`;
  if (floor && reg.stronger(floor, ran2)) return `Model Router: this skill starts an agent of its own on ${ran2}, below the min_tier you set (${floor}), so it can't run. ${change}`;
  return answer3?.deny ?? null;
}
async function startsSkill(hook, name) {
  const found = await look(hook);
  const { mode, cap, floor } = found.world.options;
  if (mode !== "auto") return null;
  const isHeld = !!cap || !!floor;
  const files = await filesOf(hook, name, isHeld);
  if (isHeld) {
    if (!files) return `Model Router: a folder of skills here can't be read, or holds over ${SKILLS} of them, so nothing shows whether this one stays inside your max_tier and min_tier, and it can't run. Change ${HOW} to run it.`;
    for (const file of files) {
      const refused2 = file.skill.forks ? await outside2(hook, found, file) : null;
      if (refused2) return refused2;
    }
  }
  const { forks, effort } = files?.[0]?.skill ?? {};
  const prompt = hook.input.prompt_id;
  if (!forks && isEffort(effort) && !hook.agentId && typeof prompt === "string") await hook.store.edit((was) => ({ ...was, turn: { prompt, effort } }));
  return null;
}

// classic/turns.ts
var WEEK = 7 * 864e5;
var ROUTE = "model-router:route";
var MODLESS = "Model Router runs from settings hooks here, since its mod isn't loaded: your organization may allow only its own mods. Each agent's model and effort, your limits and the check before finishing work as usual. The pane, the session check, the note about agents and the hold on agents already running need the mod.";
var DELIVERED = /^\s*Another Claude session sent a message:\s*<(?:teammate|cross-session)-message/;
var MACHINE = /^\s*<(?:task-notification|command-[\w-]+|bash-[\w-]+|local-command-[\w-]+|system-reminder)(?![\w-])/;
var REPORT = /^\s*<task-notification(?![\w-])/;
var isPersons = (source, text2) => (source === void 0 || source === "user" || source === "sdk") && !DELIVERED.test(text2) && !MACHINE.test(text2);
async function tell(hook, change) {
  let said = [];
  await hook.store.edit((was) => {
    const done = change(was);
    said = done.said;
    return { ...seen(hook, was), isOpen: true, book: done.book };
  });
  return said;
}
async function greeting({ store, now }, { setup, world }) {
  void store.sweep(now);
  const lines = notices(setup, world.theirs, false);
  await store.editShared((was) => {
    if (Math.abs(now - was.told) < WEEK) return was;
    lines.push(MODLESS);
    return { ...was, told: now };
  });
  return lines.length ? lines.map((line) => line.startsWith("Model Router") ? line : `Model Router: ${line}`).join("\n") : void 0;
}
async function withOwnChecks(hook, { book }) {
  return isUnchecked(book.work) ? ownChecks(hook, book) : [];
}
var counting = (was, checks) => ({ ...was.book, work: checks.reduce(checked, was.book.work) });
async function onPrompt(hook) {
  const { input: { prompt, source } } = hook;
  const text2 = typeof prompt === "string" ? prompt : "";
  const found = await look(hook);
  if (found.world.options.mode !== "auto") return null;
  const shown2 = found.session.isOpen ? void 0 : await greeting(hook, found);
  const isReport = REPORT.test(text2);
  const [scene, checks] = await Promise.all([sceneOf(hook, found, OWN2), isReport ? withOwnChecks(hook, found.session) : []]);
  const said = await tell(hook, (was) => atPrompt(counting(was, checks), scene, { text: text2, isPersons: isPersons(source, text2), isReport }, OWN2));
  return { said, ...shown2 ? { shown: shown2 } : {} };
}
async function onModel(hook) {
  const { to_model: to } = hook.input;
  await hook.store.edit((was) => seen(typeof to === "string" && to ? { ...hook, model: to } : hook, was));
  return null;
}
async function onCommand(hook) {
  const name = String(hook.input.command_name ?? "");
  const refused2 = await startsSkill(hook, name);
  if (refused2) return { deny: refused2 };
  if (name !== ROUTE) return null;
  const found = await look(hook);
  const { around: { define, ...around2 } } = await sceneOf(hook, found, OWN2);
  const calls = [.../* @__PURE__ */ new Set(["general-purpose", ...OWN2, ...found.setup.reg.data.rules.keys()])].map((agent) => ({ ...around2, agent, toolInput: { subagent_type: agent, prompt: "", description: "" }, definition: define(agent), kind: "subagent", last: null }));
  return { said: [`Model Router's policy here:

${policyText(found.setup, calls)}`] };
}
async function onSkill(hook) {
  const { tool_input: toolInput } = hook.input;
  const refused2 = isDict(toolInput) && typeof toolInput.skill === "string" ? await startsSkill(hook, toolInput.skill.replace(/^\//, "")) : null;
  return refused2 ? { deny: refused2 } : null;
}
async function onCompact(hook) {
  await hook.store.edit((was) => ({ ...seen(hook, was), isOpen: true, book: compacted(was.book) }));
  return null;
}
async function onStop(hook) {
  const { input: { stop_hook_active, background_tasks }, agentId } = hook;
  if (agentId) return null;
  const found = await look(hook);
  const tasks = (Array.isArray(background_tasks) ? background_tasks : []).filter(isDict);
  const isPaused = !!stop_hook_active || tasks.some(({ type }) => type !== "shell" && type !== "monitor");
  const checks = isPaused ? [] : await withOwnChecks(hook, found.session);
  const working = new Set(tasks.map(({ id }) => id));
  return { said: await tell(hook, (was) => {
    const book = counting(was, checks);
    const out = Object.fromEntries(Object.entries(book.runs.out).filter(([id]) => working.has(id)));
    return atStop({ ...book, runs: { ...book.runs, out } }, found.world.options, isPaused, hook.now);
  }) };
}

// classic/events.ts
var MOST3 = 1e4;
var EVENTS = {
  agent: [beforeAgent, "PreToolUse"],
  skill: [onSkill, "PreToolUse"],
  answered: [afterAgent, "PostToolUse"],
  failed: [afterFailure, "PostToolUseFailure"],
  workflow: [afterWorkflow, "PostToolUse"],
  started: [agentStarts, "SubagentStart"],
  stopped: [agentStops, "SubagentStop"],
  prompt: [onPrompt, "UserPromptSubmit"],
  command: [onCommand, "UserPromptExpansion"],
  stop: [onStop, "Stop"],
  compacted: [onCompact, "SessionStart"],
  opened: [onModel, "SessionStart"],
  switched: [onModel, "PostModelSwitch"]
};
function written(answer3, name) {
  const { deny, updated, said = [], shown: shown2 } = answer3 ?? {};
  if (deny !== void 0 && name !== "PreToolUse") return { decision: "block", reason: deny };
  const own2 = {
    ...deny === void 0 ? {} : { permissionDecision: "deny", permissionDecisionReason: deny },
    ...updated ? { updatedInput: updated } : {},
    ...said.length ? { additionalContext: said.join("\n\n").slice(0, MOST3) } : {}
  };
  const out = { ...shown2 ? { systemMessage: shown2 } : {}, ...Object.keys(own2).length ? { hookSpecificOutput: { hookEventName: name, ...own2 } } : {} };
  return Object.keys(out).length ? out : null;
}
async function answer2(event, input, host2, now = Date.now()) {
  const [run, name] = EVENTS[event] ?? [];
  if (!run || !name || !isDict(input)) throw new Error(`no event ${event} with this input`);
  return written(await run(await hookOf(host2, input, now)), name);
}

// classic/main.ts
var DEADLINE = 6e3;
var host = {
  env: process.env,
  platform: process.platform,
  uid: process.getuid?.() ?? null,
  managed: managedFolder(process.platform),
  home: homedir(),
  plugin: dirname6(dirname6(fileURLToPath(import.meta.url)))
};
function giveUp(why) {
  process.stderr.write(`Model Router: ${why instanceof Error ? why.stack : why}
`);
  process.exit(1);
}
var timer = setTimeout(giveUp, DEADLINE, "no answer in time");
try {
  const parts = [];
  for await (const part of process.stdin) parts.push(part);
  const out = await answer2(process.argv[2] ?? "", JSON.parse(Buffer.concat(parts).toString("utf8")), host);
  if (out) process.stdout.write(`${JSON.stringify(out)}
`);
} catch (error) {
  giveUp(error);
}
clearTimeout(timer);
