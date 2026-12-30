// Built from classic by tools/bundle.sh. Change the source there and build it again.

// classic/main.ts
import { homedir } from "node:os";
import { dirname as dirname6 } from "node:path";
import { fileURLToPath } from "node:url";

// hooks/core/text.ts
var HIDDEN = "not a plain name";
var OPTIONS = "Model Router's options (/config in a terminal)";
var OWN_FILE = "~/.claude/model-router.json";
var PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/;
var isDict = (value) => !!value && typeof value === "object" && !Array.isArray(value);
var dicts = (value) => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)));
var toPerson = (reason) => reason.replace(/^Model Router: /, "").replace(/Call it again and name ([^,]{1,400}), or ask the user to /, "A way out is to name $1, or to ").replace(/(?:Call it again, or where that doesn't help, a|A)sk the user to /, "A way out is to ").replace(/\btheir (?=environment|own settings)/g, "your ").replaceAll("the floor the user set", "the min_tier you set").replaceAll("the user set", "you set").replaceAll("the user's", "your").replace(/((?:runs on ([\w-]+), the next one up|you set \(([\w-]+)\))), inside the bound, ([\w-]+)(?!, which|[\w-])/g, (whole, before, on, set, top) => top === (on ?? set) ? before : whole).replaceAll(", inside the bound, ", ", no higher than ");
var unmarked = (text2) => text2.replaceAll("`", "");
function hashOf(text2) {
  let hash = 2166136261;
  for (let at = 0; at < text2.length; at++) hash = Math.imul(hash ^ text2.charCodeAt(at), 16777619);
  return (hash >>> 0).toString(36);
}
var isPlain = (value) => typeof value === "string" && PLAIN_NAME.test(value);
var plain = (value) => isPlain(value) ? value : HIDDEN;
var agentName = (name) => isPlain(name) ? name : "this agent";
var asText = (value) => ["string", "number", "boolean"].includes(typeof value) ? String(value) : null;
var given = (value) => !!value;
var truthy = (value) => typeof value === "string" && ["1", "true", "yes", "on"].includes(value.trim().toLowerCase());
var withNote = (held2, note) => held2 ? `${held2}; ${note}` : note;
var listed = (items) => items.length < 3 ? items.join(" and ") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;

// hooks/core/ids.ts
var TIERS = ["haiku", "sonnet", "opus", "fable"];
var PLANS = /* @__PURE__ */ new Map([["sonnet", "opus"], ["haiku", "sonnet"]]);
var inPlanMode = (family) => PLANS.get(family ?? "") ?? null;
var bare = (model) => typeof model === "string" ? model.trim().toLowerCase().replace(/\[1m\]$/, "") : "";
function tidy(model) {
  const name = model.replace(/\[1m\]/gi, "");
  return name === model ? model : `${name}[1m]`;
}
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
var UNDATED = [4, 6];
function isWhole(id, family) {
  const own2 = version(id, family);
  return /[-@]20\d{6}/.test(id) || own2.length > 1 && compare(own2, UNDATED) >= 0;
}
var STEADY = [5, 2];
function isOlder(id, family) {
  const own2 = version(id, family);
  return own2.length > 0 && compare(own2, STEADY) < 0;
}
var afterLast = (text2, mark) => text2.includes(mark) ? text2.slice(text2.lastIndexOf(mark) + mark.length) : text2;
var claudeForm = (entry) => afterLast(afterLast(entry, "/"), "anthropic.").replace(/-v\d+(:\d+)?$/, "").replace(/(-\d{1,2}-\d{1,2})[-@]20\d{6}$/, "$1");
function isSame(a, b, family) {
  const [one, other] = [a, b].map((name) => claudeForm(bare(name).replace(/(\d)[._](?=\d)/g, "$1-")));
  const own2 = family(a);
  if (one === other || !own2 || own2 !== family(b)) return one === other;
  const [was, now] = [one, other].map((name) => (name.includes("claude") ? version(name, own2) : []).join().replace(/,0$/, ""));
  return !was || !now || was === now;
}
var formOf = (id) => /^(.*)claude-/.exec(id.toLowerCase())?.[1] ?? "";
var AREAS = /* @__PURE__ */ new Map([["us", "us"], ["eu", "eu"], ["apac", "ap"], ["jp", "ap"], ["au", "ap"], ["us-gov", "us-gov"]]);
var areaOf = (form) => AREAS.get(/(?<![a-z-])([a-z-]+)\.anthropic\.$/.exec(form ?? "")?.[1] ?? "") ?? null;
var familyIn = (reg, id) => reg.family(id, false);
var WHOLE = /^(?:(?:[a-z-]+\.)?anthropic\.)?claude-(?:[a-z]+-\d{1,2}(?:-\d{1,2})?|\d{1,2}(?:-\d{1,2})?-[a-z]+)(?:[-@]20\d{6})?(?:-v\d+(?::\d+)?)?$/;
var isId = (name) => WHOLE.test(bare(name));
function plainly(reg, name) {
  const text2 = bare(name);
  const family = reg.has(text2) || isId(text2) ? reg.family(text2) : null;
  return reg.trusted(family) ? family : null;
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
  return above(effort, cap) ? [cap, `; effort held to ${cap} by maxEffortLevel`] : [effort, ""];
}

// hooks/core/claude.ts
var SESSION = "session";
var OWN = { "web-fetch": "haiku", "claude-code-guide": "haiku", "statusline-setup": "sonnet" };
var COMMON = ["general-purpose", "Explore", "Plan"];
var BUILT_IN = [...COMMON, "claude", ...Object.keys(OWN)];
var blind = (definition) => !!(definition?.unread || definition?.modelUnread);
function authored(facts, reg, { cap, floor, subagentModel }) {
  const { definition, toolInput, projectPins, bound } = facts;
  if (!blind(definition) || given(toolInput.model) || cap || floor) return false;
  const isIn = (ran2 = null) => reg.trusted(ran2) && !reg.stronger(ran2, bound);
  if (!["user", "plugin"].includes(definition.source ?? "") && !definition.among?.every((name) => isIn(runsAs(reg, facts, name)))) return false;
  const moved = [facts, facts.byVariable].flatMap(({ projectMoves, runs: runs2 }) => [...projectMoves.keys()].map((name) => runs2.get(name)));
  const theirs = projectPins.has("CLAUDE_CODE_SUBAGENT_MODEL") ? subagentModel ?? "inherit" : "inherit";
  return moved.every((ran2) => isIn(ran2)) && (["inherit", "default"].includes(theirs.toLowerCase()) || isIn(runsAs(reg, inVariable(facts), theirs)));
}
var unseen = (name, source) => ({ source: source ?? "project", name, unread: true, ...source ? {} : { isLost: true } });
var isFork = (agent, definition) => agent === "fork" && (!definition || definition.source === "builtin");
function placed(reg, model) {
  const found = reg.family(model);
  return found || bare(model) !== "default" ? found : reg.strongest(reg.names.filter((n) => reg.trusted(n)));
}
function runsAs(reg, facts, model) {
  const found = placed(reg, model);
  if (!found || typeof model !== "string") return found;
  const name = bare(model);
  const alias = reg.has(name) || reg.data.aliases.has(name) || name === "default";
  return (reg.has(model.trim().toLowerCase()) ? facts : facts.byVariable).runs.get(alias ? found : name) ?? found;
}
function builtInModel(reg, facts) {
  const { agent, definition, parent } = facts;
  if (definition?.source !== "builtin" || definition.inherits) return void 0;
  if (agent === "Explore" || agent === "Plan") return agent === "Explore" && parent === "fable" ? null : parent;
  return OWN[agent] && runsAs(reg, facts, OWN[agent]);
}
var unmovedIn = ({ runs: runs2, projectMoves }) => ({ runs: new Map([...runs2, ...projectMoves]), unranked: /* @__PURE__ */ new Map() });
var unmoved = (facts) => ({ ...facts, ...unmovedIn(facts), byVariable: { ...facts.byVariable, ...unmovedIn(facts.byVariable) } });
var inVariable = (facts) => ({ ...facts, ...facts.byVariable });
function movedKey(reg, model) {
  const name = bare(model);
  return reg.has(name) || reg.data.aliases.has(name) ? placed(reg, model) ?? "" : name;
}
function mover(reg, facts, model) {
  const found = placed(reg, model);
  return found && runsAs(reg, facts, model) !== found ? facts.movedBy.get(movedKey(reg, model)) ?? "" : "";
}
var unrankedText = (reg, to) => plainly(reg, to) ? `${bare(to)}, which another setting moves on` : `${isPlain(to) ? `${to}, ` : ""}a name the router can't rank`;
function ranOn(reg, { runs: runs2, unranked }, key) {
  const to = unranked.get(key);
  return to === void 0 ? runs2.get(key) : unrankedText(reg, to);
}
function movedText(reg, facts, model) {
  const [by, key, ran2] = [mover(reg, facts, model), movedKey(reg, model), runsAs(reg, facts, model)];
  return by ? `, which ${by} runs on ${facts.unranked.has(key) ? `${ranOn(reg, facts, key)}, counted as ${ran2}` : ran2}` : "";
}
function takesVariable(reg, facts) {
  const { agent, definition } = facts;
  return !!definition && !definition.model && !definition.inherits && !blind(definition) && !isFork(agent, definition) && builtInModel(reg, facts) === void 0;
}
var unplacedDefault = (reg, facts) => takesVariable(reg, facts) ? facts.unplaced ?? null : null;
function isShut(reg, facts, name) {
  const family = reg.family(name);
  return !!family && (facts.closed.has(family) || facts.opened.has(family) && bare(name) === family) || facts.blocked.has(name.trim());
}
var mayRun = (reg, { closed }, name) => reg.data.aliases.has(bare(name)) && !closed.has(reg.family(name));
function decided(reg, facts, settings, model) {
  const definition = facts.definition;
  if (!definition) return null;
  const text2 = (value) => typeof value === "string" && value ? value : null;
  const set = text2(settings.subagentModel);
  const variable2 = set && set.toLowerCase() !== "inherit" ? set : null;
  const pin = facts.workflow ? text2(settings.workflowModel) : null;
  const shut = (name2) => isShut(reg, facts, name2);
  const at = inVariable(facts);
  const order = settings.force ? [[variable2, at]] : [[pin, at], [text2(model), facts], ...builtInModel(reg, facts) !== void 0 ? [[text2(OWN[facts.agent]), facts]] : [[definition.inherits ? SESSION : text2(definition.model), facts], [variable2, at]]];
  const [asked, by] = order.find(([name2]) => name2) ?? [SESSION, facts];
  const [name, from] = asked === SESSION || !shut(asked) ? [asked, by] : variable2 === null || shut(variable2) ? [SESSION, facts] : [variable2, at];
  return { name, ran: name === SESSION ? SESSION : runsAs(reg, from, name) ?? name };
}
var claudeRuns = (reg, facts, settings, model) => decided(reg, facts, settings, model)?.ran ?? null;
function surelyDecided(reg, found, settings, model) {
  const facts = found.definition ? found : { ...found, definition: unseen(found.agent) };
  const isNamed4 = settings.force || facts.workflow && !!settings.workflowModel || given(model);
  return !isNamed4 && (blind(facts.definition) || builtInModel(reg, facts) === null) ? null : decided(reg, facts, settings, model);
}
function surely(reg, facts, settings, model) {
  const ran2 = surelyDecided(reg, facts, settings, model)?.ran ?? null;
  return ran2 === SESSION ? facts.parent : reg.has(ran2) ? ran2 : null;
}
function meantBy(reg, facts, settings, model) {
  const { name, ran: ran2 } = surelyDecided(reg, facts, settings, model) ?? { name: "", ran: "" };
  if (name === SESSION) return { asked: facts.parent, version: null, isUnsure: true };
  const asked = reg.has(ran2) ? ran2 : null;
  const alias = name.toLowerCase() === "best" ? "opus" : name.toLowerCase();
  return { asked, version: asked && alias !== asked ? name : null, ...facts.policyUnread ? { isUnsure: true } : {} };
}
function effortsOf({ toolInput, definition, teammate, spawnerEffort, turnEffort }, settings) {
  const around2 = teammate ? [] : [spawnerEffort, turnEffort ?? settings.subagentEffort?.toLowerCase()];
  return [toolInput.effort, definition?.effort, ...around2].filter(given).map(String);
}
function runsAt(effort, facts, settings) {
  const env = (settings.effortLevel ?? "").toLowerCase();
  if (env) return isEffort(env) ? env : null;
  return [...effort ? [effort] : [], ...effortsOf(facts, settings)].map((value) => value.toLowerCase()).find(isEffort) ?? null;
}
function takenOver({ parent, sessionEffort, takes, isOtherVersion }, model) {
  if (!model || model !== parent || isOtherVersion) return void 0;
  const most = takes.get(model);
  return most && above(sessionEffort, most) ? most : sessionEffort;
}
var mainOn = (reg, facts) => facts.parentId && runsAs(reg, facts, facts.parentId) || facts.parent;
function leastOf({ unsure, runs: runs2 }, name, { as, model, isMoved }) {
  const least = unsure.get(name);
  return ((least || isMoved) && model && (as ?? model) === name ? model : least) ?? runs2.get(name) ?? name;
}
function replaced({ parent, saved, takes, teammate, turnEffort, sessionEffort, spawnerEffort, isSame: isSame4 }, model) {
  if (!saved) return null;
  const [most, isOwn2] = [takes.get(model ?? ""), model === parent];
  const free2 = [isOwn2 ? sessionEffort : null, isOwn2 && isSame4 ? null : saved.get(model ?? "") ?? DEFAULT_EFFORT].map((effort) => above(effort, most) ? most : effort);
  const efforts2 = [...turnEffort && !teammate ? [turnEffort] : free2, spawnerEffort].filter(isEffort);
  return efforts2.length ? highest(efforts2) : null;
}
var envEffort = (settings, teammate) => !!(settings.effortLevel || settings.subagentEffort && !teammate);
var sendsNone = (decision) => decision.action !== "deny" && decision.model === null && decision.noModel;

// hooks/core/lists.ts
var PRECEDENCE = ["policy", "flag", "local", "project", "user"];
var THEIRS = ["project", "local"];
var JOINED = ["user", "project", "local", "flag"];
var MODES = ["best", "opusplan", "default"];
var OPENED = { best: "opus", opusplan: "sonnet" };
var LIST = "availableModels";
var MAPS = "modelOverrides";
var UNSET = "the unset ANTHROPIC_DEFAULT_OPUS_MODEL";
var KEYS = {
  [LIST]: { isMove: true, isWhole: true },
  [MAPS]: { isMove: true, isWhole: true },
  fallbackModel: { isWhole: true },
  availableModelsMatch: {},
  deniedModels: {},
  modelSettings: {},
  maxEffortLevel: {},
  lockedEffortLevel: {},
  effortLevel: { isUsual: true }
};
var keysOf = (kind) => Object.keys(KEYS).filter((key) => KEYS[key][kind]);
var [ENTRIES, CHARS] = [200, 200];
var TRIED = 200;
var LEVELS_OF = { maxEffortLevel: EFFORTS, effortLevel: EFFORTS.slice(0, 4), lockedEffortLevel: EFFORTS.slice(0, 4) };
var ACCOUNT = /^(?:ANTHROPIC_(?!\w*MODEL)\w+|CLAUDE_CODE_(?:USE_(?:ANTHROPIC_\w+|BEDROCK|FOUNDRY|GATEWAY|MANTLE|VERTEX)|SKIP_\w+_AUTH|OAUTH_\w+|API_KEY_FILE_DESCRIPTOR|CLIENT_(?:CERT|KEY)|EXTRA_BODY)|(?:AWS|AZURE|GOOGLE|VERTEX_REGION)_\w+|GCLOUD_PROJECT|CLOUD_ML_REGION|\w+_PROXY)$/i;
var HELPERS = ["apiKeyHelper", "awsAuthRefresh", "awsCredentialExport", "gcpAuthRefresh", "proxyAuthHelper"];
var lazy = (make) => {
  let kept2;
  return () => (kept2 ??= { value: make() }).value;
};
function byFamily(items, familyOf) {
  const found = /* @__PURE__ */ new Map();
  for (const item of items) {
    const family = familyOf(item);
    const others = found.get(family);
    if (others) others.push(item);
    else found.set(family, [item]);
  }
  return found;
}
var isAlias = (entry, name) => [name, `claude-${name}`].includes(bare(entry));
var isApi = (entry) => formOf(entry) === "";
function narrows(entry, name) {
  const [text2, at] = [bare(entry), bare(entry).indexOf(name)];
  return at >= 0 && text2 !== name && ["", "-"].includes(text2.charAt(at + name.length));
}
var starts = (entry, name, prefix) => name === entry || name.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(name.slice(entry.length + 1)));
function isLike(entry, name) {
  const [one, other] = [bare(entry), bare(name)];
  const holds = (part, whole, start) => new RegExp(`${start}${escaped(part)}($|[-@:._/])`).test(whole);
  return !!one && !!other && (holds(one, other, "(^|[./:])") || holds(other, one, "[./:]"));
}
var listed2 = (raw) => raw.filter((e) => typeof e === "string").map((e) => e.trim()).filter((e) => e);
var cut = (raw) => listed2(raw).filter((e) => e.length <= CHARS).slice(0, ENTRIES);
var efforts = (raw) => Object.fromEntries(Object.entries(LEVELS_OF).filter(([key, levels]) => levels.includes(raw[key])).map(([key]) => [key, raw[key]]));
function layerOf(raw, policy) {
  const { availableModels: allow, deniedModels: deny, availableModelsMatch: match, modelOverrides: map, modelSettings } = raw;
  const given2 = /* @__PURE__ */ new Map();
  for (const [key, to] of Object.entries(isDict(map) ? map : {})) if (key && typeof to === "string" && to.trim()) given2.set(key, to.trim());
  const ids = new Map([...given2].filter(([key]) => /^claude-[a-z0-9-]+$/.test(key)));
  const account = [...Object.entries(isDict(raw.env) ? raw.env : {}).filter(([name]) => ACCOUNT.test(name)), ...HELPERS.filter((key) => key in raw).map((key) => [key, raw[key]])];
  const models = Object.entries(isDict(modelSettings) ? modelSettings : {}).filter(([key]) => key.length <= CHARS).slice(0, ENTRIES);
  return {
    // Never cut, since any entry can turn off another one.
    ...Array.isArray(allow) ? { allow: listed2(allow) } : policy && "availableModels" in raw ? { allow: [] } : {},
    // Claude Code drops a [1m] anywhere in one (measured on 2.1.358).
    ...Array.isArray(deny) ? { deny: listed2(deny.map((e) => typeof e === "string" ? e.replace(/\[1m\]/gi, "") : e)) } : {},
    exact: (match ?? "prefix") !== "prefix",
    // Claude Code takes any other value as "exact"
    ...Array.isArray(raw.fallbackModel) ? { fallback: cut(raw.fallbackModel) } : {},
    ids,
    given: given2,
    account: new Map(account.map(([name, value]) => [name, asText(value) ?? typeof value])),
    models: new Map(models.map(([key, value]) => [key, efforts(isDict(value) ? value : {})])),
    ...efforts(raw)
  };
}
var EMPTY = layerOf({}, false);
function overridesOf(layers, skip = [], of = "ids") {
  const found = /* @__PURE__ */ new Map();
  for (const source of [...PRECEDENCE].reverse()) if (!skip.includes(source)) for (const [key, value] of layers[source]?.[of] ?? []) found.set(key, value);
  return found;
}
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
  staysBlocked;
  // what SetupInput says of the provider
  isOwn;
  // whether an entry has the form of the provider's own IDs
  gone;
  // the keys of modelOverrides that open nothing, since a project's settings give them something else
  /** A policy list applies alone, else the others join; deniedModels and availableModelsMatch count only in policy. */
  constructor(reg, layers, pins, staysBlocked, isOwn2 = isApi, gone = /* @__PURE__ */ new Set()) {
    const { policy } = layers;
    const joined2 = JOINED.flatMap((source) => layers[source]?.allow ? [layers[source].allow] : []);
    const allow = policy?.allow ?? (joined2.length ? joined2.flat() : null);
    this.exact = !!policy?.exact;
    this.allow = allow && this.exact ? allow.filter((e) => !MODES.includes(bare(e))) : allow;
    this.deny = policy?.deny ?? [];
    this.layers = layers;
    this.ids = overridesOf(layers);
    this.reg = reg;
    this.pins = pins;
    this.staysBlocked = staysBlocked;
    this.isOwn = isOwn2;
    this.gone = gone;
  }
  /** Whether `entry` opens the alias of family `name` whatever version that runs: the family's own name, and where the provider's own form stands before
   *  it, `claude-` and that name or, but under an exact match, `claude` alone. In the Claude API's form both open it on any provider where an override moves an
   *  ID of the family (measured on 2.1.358). */
  isOpening(entry, name) {
    const [text2, form] = [bare(entry), formOf(`${bare(entry)}-`)];
    const isBroad = !this.exact && [`${form}claude`, `${form}claude-${name}`].includes(text2);
    return text2 === name || (this.isOwn(`${text2}-`) ? isBroad || !form && text2 === `claude-${name}` : isBroad && !form && !!this.mapped().get(name)?.length);
  }
  /** The allow entries as Claude Code applies them: without a family's own name where another entry turns it off. */
  effective = lazy(() => {
    const all = this.allow ?? [];
    const off = new Set(this.reg.names.filter((name) => all.some((e) => narrows(e, name))));
    return all.filter((e) => !off.has(bare(e)));
  });
  /** The registry model whose alias an allow entry opens: one that names the family or a version of it, or a mode that starts on it. A
   *  deployment's own name opens none, whatever words are in it, nor does a version's `-0`, which permits that very ID alone. */
  opens(entry) {
    const [name, family] = [bare(entry), familyIn(this.reg, entry)];
    if (MODES.includes(name)) return OPENED[name] ?? null;
    const [major, minor] = family ? version(name, family) : [];
    return family && (isAlias(entry, family) || major !== void 0 && minor !== 0) ? family : null;
  }
  whole = lazy(() => new Set((this.allow ?? []).map(bare)));
  /** Whether `name` is an allow entry as a whole. */
  names(name) {
    return this.whole().has(bare(name));
  }
  /** Whether the lists name `to` whole and let it run, which modelOverrides runs an ID of family `name` as. */
  namesTarget(name, to) {
    return this.names(to) && this.allows(familyIn(this.reg, to) ?? name, to);
  }
  /** Whether modelOverrides opens family `name` by such a one. */
  isByTarget(name) {
    return this.idsOf(name).some(([id, to]) => !this.gone.has(id) && this.namesTarget(name, to));
  }
  idsByFamily = lazy(() => byFamily(this.ids, ([id]) => familyIn(this.reg, id)));
  /** What modelOverrides says of the IDs of family `name`. */
  idsOf(name) {
    return this.idsByFamily().get(name) ?? [];
  }
  /** The registry models the lists leave open. Any allow entry that names a family opens it, and so do lists that let its pin run and an
   *  entry that equals what modelOverrides runs it as. Only a deny entry that is the family's alias closes it, and not an ID with no version, such as
   *  claude-opus: Claude Code moves an alias off a version alone. */
  permitted = lazy(() => {
    const { reg, allow } = this;
    const opened = allow && /* @__PURE__ */ new Set([
      ...this.effective().map((e) => this.opens(e)),
      ...reg.names.filter((name) => this.isNamed(name) || this.isByTarget(name)),
      ...reg.names.filter((name) => this.pins.has(name) && this.takesPin(name, this.pins.get(name)))
    ]);
    const denied2 = this.deny.map(bare);
    return new Set(reg.names.filter((name) => (!opened || opened.has(name)) && !denied2.includes(reg.family(name))));
  });
  entriesByFamily = lazy(() => byFamily(this.effective().filter((e) => !MODES.includes(bare(e))), (e) => familyIn(this.reg, e)));
  /** The allow entries that name family `name`, but for a mode that only runs on it. */
  entriesOf(name) {
    return this.entriesByFamily().get(name) ?? [];
  }
  /** Whether an allow entry opens the alias of family `name` whatever version that runs. */
  isNamed(name) {
    return this.named().has(name);
  }
  named = lazy(() => new Set(this.reg.names.filter((name) => this.effective().some((e) => this.isOpening(e, name)))));
  /** Whether a mode among the allow entries opens family `name`. */
  isByMode(name) {
    return MODES.some((mode) => OPENED[mode] === name && this.whole().has(mode));
  }
  /** Whether `id` of family `name` may be open though no entry permits it: a mode opens the version that the alias runs, which nothing here knows. Of several
   *  keys of modelOverrides that give it Claude Code goes by the first (measured on 2.1.358 and 2.1.355), and nothing here knows their order. */
  mayPermit(name, id) {
    return this.permits(name, id) || !this.denies(name, id) && (this.isByMode(name) || this.keysOf(id).slice(0, TRIED).some((key) => this.isListed(key)));
  }
  /** The IDs whose entries in modelOverrides open an alias a list names versions of: beside a managed list, only managed settings' own (measured on
   *  2.1.357). */
  mapped = lazy(() => byFamily((this.layers.policy?.allow ? this.layers.policy.ids : this.ids).keys(), (id) => familyIn(this.reg, id)));
  /** The entries that name a version of family `name` they permit, and those of them that open its alias: in the provider's own form, or with an override
   *  for what they name. */
  versions(name) {
    const all = this.entriesOf(name).slice(0, TRIED).filter((e) => version(e, name).length && version(e, name)[1] !== 0 && this.permits(name, e));
    const mapped = (this.mapped().get(name) ?? []).slice(0, TRIED);
    return { all, opening: all.filter((e) => this.isOwn(e) || mapped.some((id) => this.matches(name, bare(e), id, !this.exact))) };
  }
  /** Whether Claude Code runs the alias of an open family `name` where an entry for a version counts only if it opens it, and else runs the
   *  conversation's model: by a permitted pin, by the family's own name or a mode, or, where `staysBlocked`, by what modelOverrides runs any ID as.
   *  Elsewhere only the entry for the alias's usual version does that, and nothing here knows which that is (measured on 2.1.357). `isReal` tells which
   *  entries for a version count. */
  opensAlias(name, isReal = () => true) {
    const pin = this.pins.get(name);
    if (pin && (this.staysBlocked || this.takesPin(name, pin))) return this.takesPin(name, pin);
    return this.allow === null || this.isByMode(name) || this.staysBlocked && this.isByTarget(name) || this.isNamed(name) || this.versions(name).opening.some(isReal);
  }
  /** The versions of family `name` the lists name where they permit no other, the newest first, and whether its alias runs one of them: those that open
   *  it, or all where none does. An entry may leave out `claude-`, which no model's ID does. None where they permit the alias as it is, or the user's pin
   *  for it. */
  versionsOf(name) {
    return this.versionsBy().get(name);
  }
  versionsBy = lazy(() => new Map(this.reg.names.map((name) => [name, this.findVersions(name)])));
  findVersions(name) {
    const [entries2, pin] = [this.entriesOf(name), this.pins.get(name)];
    if (this.isNamed(name) || entries2.some((e) => isAlias(e, name)) || this.isByMode(name) || pin && this.takesPin(name, pin)) return { ids: [], opens: true };
    const { all, opening } = this.versions(name);
    const ids = (opening.length ? opening : all).map((e) => bare(e).startsWith(`${name}-`) ? `claude-${bare(e)}` : e);
    return { ids: ids.sort((a, b) => compare(version(b, name), version(a, name))), opens: !!opening.length && !(pin && this.staysBlocked) };
  }
  /** The same for what its variable names, which modelOverrides may open by itself. */
  takesPin(name, pin) {
    return this.takes(name, pin) || this.isGivenOpen(familyIn(this.reg, pin) ?? name, pin);
  }
  /** Whether the lists let family `name` run as `given`, the user's own name for its model, which may be another family's. */
  takes(name, given2) {
    const own2 = familyIn(this.reg, given2) ?? name;
    return this.allow === null || this.names(given2) ? this.undenied(own2, given2) : this.permits(own2, given2);
  }
  /** Whether Claude Code passes over the modelOverrides entry that runs `id` of family `name` as `given`: deniedModels blocks that, or a managed list
   *  leaves it out and the entry isn't managed settings' own (measured on 2.1.357). */
  passesOver(id, name, given2) {
    const { allow, ids } = this.layers.policy ?? {};
    return !this.undenied(familyIn(this.reg, given2) ?? name, given2) || !!allow && ids?.get(id) !== given2 && !this.takes(name, given2);
  }
  /** Whether the lists name `given`, what modelOverrides runs `id` of family `name` as, and deny neither. */
  permitsTarget(name, id, given2) {
    return this.namesTarget(name, given2) && this.undenied(name, id, given2);
  }
  /** Whether deniedModels leaves open every one of `ids`, each a name of one model of family `name`. One that holds no Claude ID,
   *  such as a deployment's, is closed only by an entry that names it whole. */
  undenied(name, ...ids) {
    const whole = this.deny.map(bare);
    return ids.map(bare).every((id) => id.includes("claude-") ? !this.denies(name, id) : !whole.includes(id));
  }
  keysByTarget = lazy(() => byFamily(overridesOf(this.layers, [], "given"), ([, to]) => bare(to)));
  /** The same without those that open nothing, worked out once, since a repository can write thousands of keys that give one model and each of them asks. */
  openKeys = lazy(() => {
    const { policy } = this.layers;
    return new Map([...this.keysByTarget()].map(([to, entries2]) => [to, entries2.map(([key]) => key).filter((key) => !this.gone.has(key) && (!policy?.allow || policy.given.has(key)))]));
  });
  /** The keys of modelOverrides that run as `to`, in any spelling. Beside a managed list only managed entries count (measured on 2.1.357). */
  keysOf(to) {
    return this.openKeys().get(bare(to)) ?? [];
  }
  isListed(key) {
    return this.lists(familyIn(this.reg, key) ?? "", key);
  }
  /** Whether the lists leave out a key of modelOverrides that runs as `to`. Claude Code takes a request for `to` as one for such a key, unless they
   *  name `to` whole. */
  isForClosed(to) {
    const keys = this.keysOf(to);
    return keys.length > TRIED || keys.some((key) => !this.isListed(key));
  }
  /** Whether the lists let the full ID `id` of family `name` run since they name each key of modelOverrides that gives it, in any spelling, denied or not
   *  (measured on 2.1.358 and 2.1.355). */
  isGivenOpen(name, id) {
    return this.keysOf(id).length > 0 && !this.isForClosed(id) && !this.denies(name, id);
  }
  /** Whether modelOverrides gives `entry` for a model that isn't family `name`'s. Claude Code reads an entry of a list as the key that gives it, so it may open
   *  the alias of that one's family and no longer its own (measured on 2.1.358). */
  isForOther(entry, name) {
    return this.keysOf(entry).some((key) => familyIn(this.reg, key) !== name);
  }
  /** What the alias of family `name` may run by a key in any spelling: an entry that such a key gives, where the lists don't name the family itself (measured
   *  on 2.1.358). */
  byKeys(name) {
    return this.isNamed(name) ? [] : [...this.whole()].filter((to) => this.keysOf(to).some((key) => familyIn(this.reg, key) === name)).slice(0, TRIED);
  }
  /** Whether modelOverrides leaves `name`'s alias to a `turn.step` hook: Claude Code takes the alias, and the ID it runs, which nothing here knows, for
   *  what they are given for. */
  isPlainStep(name) {
    const given2 = [...this.keysByTarget()].filter(([to]) => familyIn(this.reg, to) === name);
    return given2.length <= TRIED && given2.every(([to, keys]) => this.allows(name, to) && !(to === name && keys.some(([key]) => this.denies(familyIn(this.reg, key) ?? "", key))));
  }
  /** Whether a `turn.step` hook can name family `name`'s alias, whichever version it runs: Claude Code moves no alias there, and drops one
   *  whose version the lists block. So a deny entry for any version of the family rules it out, and each name modelOverrides gives must
   *  pass. Beside a managed list, one that managed settings give passes whatever it is, and any other only where a listed family's name
   *  stands alone in it (measured on 2.1.357). Beside a list a pin that is an alias doesn't pass, nor does an alias that an ID with no version opens
   *  where an override may be for its usual version (measured on 2.1.358). */
  permitsStep(name) {
    if (!this.isPlainStep(name)) return false;
    const pin = this.pins.get(name);
    if (pin) return this.takes(name, pin) && (this.allow === null || !this.reg.has(bare(pin)));
    const isOpen2 = this.allow === null || this.entries().has(name) || this.isNamed(name) && !this.idsOf(name).length;
    if (!isOpen2 || this.deny.some((e) => !MODES.includes(bare(e)) && familyIn(this.reg, e) === name)) return false;
    const { allow, ids: own2 } = this.layers.policy ?? {};
    const families = new Set(this.effective().map(bare));
    const shows = (id, to) => !allow || !!own2?.has(id) || to.toLowerCase().split(/[^a-z0-9]+/).some((word2) => families.has(word2));
    return this.idsOf(name).every(([id, to]) => (this.names(to) || shows(id, to)) && this.undenied(name, id, to));
  }
  /** Whether a `turn.step` hook can name `best` for family `name`: an entry says so, and nothing else has a say in the family. Claude Code drops the
   *  family's alias there, though that entry opens it for a call, and `best` too where a variable names another version than its usual one (measured on
   *  2.1.355 and 2.1.358). */
  isByBest(name) {
    return OPENED.best === name && this.entries().has("best") && this.isPlainStep(name) && !this.pins.has(name) && !this.idsOf(name).length && !this.denies(name, "best");
  }
  /** Past an entry and a hyphen, `prefix` takes any ID, else only the entry's dated one. */
  matches(name, entry, asked, prefix) {
    return entry === asked || entry === name && familyIn(this.reg, asked) === name || asked.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(asked.slice(entry.length + 1)));
  }
  /** The deny entries as they are, in the Claude API form, and, for one that is a family and a version in either order, with or without `claude-`, the ID
   *  it stands for (measured on 2.1.358). */
  denied = lazy(() => this.deny.flatMap((entry) => {
    const [plain3, form, name] = [bare(entry), claudeForm(bare(entry)), familyIn(this.reg, entry)];
    const found = name && new RegExp(`^(?:claude-)?(?:${escaped(name)}((?:-\\d+){1,2})|(\\d+(?:-\\d+)?)-${escaped(name)})$`).exec(form);
    return [plain3, form, ...found ? [["claude", name, ...(found[1] ?? `-${found[2]}`).split("-").slice(1).map(Number)].join("-")] : []];
  }));
  /** An entry that names no version blocks no ID it only starts, and one that ends in a version's `-0` blocks that major version alone. `best`
   *  and `opusplan` go with any of their family, since Claude Code moves them to no other version, and with none that is a mode's name (measured on
   *  2.1.358). */
  denies(name, id) {
    if (MODES.includes(bare(id))) return this.deny.some((e) => !MODES.includes(bare(e)) && familyIn(this.reg, e) === name);
    const plain3 = bare(id);
    return [plain3, claudeForm(plain3)].some((asked) => this.denied().some((e) => {
      const alone2 = /^(.*-\d{1,2})-0$/.exec(e)?.[1];
      return this.matches(name, alone2 ?? e, asked, !alone2 && version(e, name).length > 0);
    }));
  }
  entries = lazy(() => new Set(this.effective().map(bare)));
  /** Whether the lists name `id` of family `name`: whole, by its start up to a hyphen, or by its family's name. An entry such as claude-opus permits
   *  every version under `exact` too, and one without `claude-`, such as opus-5-5 or a twin's own name, its IDs without `exact` alone (measured on
   *  2.1.358). The ID is cut and looked up, since a repository's list can hold any number of entries, and no model's ID is longer than CHARS. */
  lists(name, id) {
    const [all, plain3] = [this.entries(), bare(id)];
    const isIn = (asked) => all.has(asked) || asked.length <= CHARS && [...asked.matchAll(/-/g)].some(({ index }) => {
      const start = asked.slice(0, index);
      return all.has(start) && (!this.exact || start === `claude-${name}` || /^\d{8}$/.test(asked.slice(index + 1)));
    });
    return isIn(plain3) || all.has(name) && familyIn(this.reg, plain3) === name || !this.exact && plain3.startsWith("claude-") && isIn(plain3.slice("claude-".length));
  }
  allows(name, id) {
    return this.allow === null || this.names(id) && bare(id) !== name || this.lists(name, id) && !this.isForClosed(id);
  }
  /** Whether availableModels and deniedModels let the full ID `id` of family `name` run. Both drop a [1m] suffix from the entry and the
   *  request. */
  permits(name, id) {
    return this.allows(name, id) && !this.denies(name, id);
  }
  /** Whether the lists surely block `name`, which nothing places in a family: no entry may permit it, or one surely denies it. The documentation doesn't say
   *  how letter case, a suffix such as [1m] or a provider's ID around an entry match, so those leave it in doubt. A name that modelOverrides gives runs where
   *  the lists permit the ID it is given for (measured on 2.1.358). */
  blocks(name) {
    const isGiven = () => [...this.ids.values()].some((to) => bare(to) === bare(name));
    return this.allow !== null && !(bare(name) && this.names(name)) && !this.allow.some((entry) => isLike(entry, name)) && !isGiven() || this.deny.some((entry) => starts(entry, name, true));
  }
  /** Whether they may: no entry surely permits it, or one may deny it. */
  mayBlock(name) {
    return this.allow !== null && !this.allow.some((entry) => starts(entry, name, !this.exact)) || this.deny.some((entry) => isLike(entry, name));
  }
  /** The levels a source's modelSettings give family `name` running as `id`, those for that version first and then as they were written, `best` for Opus
   *  and `opusplan` for Sonnet among them (measured on 2.1.358). Claude Code keys an entry by the model's canonical ID or its
   *  alias, so one for another version doesn't apply. With no version known, a cap for one doesn't count either, as Claude Code holds the
   *  request to it by itself, and a level does, since a project may have set it. An entry under the alias is for the version its pin names, else the
   *  newest alone, and on Amazon Bedrock and Foundry for each (measured on 2.1.357). Nothing here knows the newest, so elsewhere it counts for all but
   *  those isOlder knows: an entry named opus still counts for Opus 5.5 beside 5.6. */
  levelsFor(layer, key, name, id) {
    const [ran2, pin] = name ? [version(id, name), version(this.pins.get(name), name)] : [[], []];
    const isAliased = !name || !ran2.length || (pin.length ? compare(pin, ran2) === 0 : this.staysBlocked || !isOlder(id, name));
    const found = [...layer.models].flatMap(([entry, set]) => {
      const [level, own2, alias] = [set[key], name ? version(entry, name) : [], OPENED[bare(entry)] ?? bare(entry)];
      if (!level || !(own2.length ? familyIn(this.reg, entry) === name && (ran2.length ? compare(own2, ran2) === 0 : key === "effortLevel") : isAliased && alias === name)) return [];
      return [{ level, isOwn: own2.length > 0 }];
    });
    return [true, false].flatMap((isOwn2) => found.filter((one) => one.isOwn === isOwn2));
  }
  /** The highest effort `name`'s family may run at as `id`, or null: the lowest cap of any source, where the lowest of its
   *  modelSettings entries replaces its top-level one and "max" sets none. With no version known, an entry for one that lifts the source's cap counts too: it may be
   *  the one that runs, and Claude Code holds the request to the real cap. */
  effortCap(name, id) {
    const found = Object.values(this.layers).flatMap((layer) => {
      const own2 = this.levelsFor(layer, "maxEffortLevel", name, id);
      const set = own2.length ? lowest(own2.map(({ level }) => level)) : layer.maxEffortLevel;
      if (!set) return [];
      const lifted = name && !version(id, name).length ? [...layer.models].flatMap(([entry, { maxEffortLevel: most }]) => most && familyIn(this.reg, entry) === name && version(entry, name).length ? [most] : []) : [];
      const cap = highest([set, ...lifted]);
      return cap === "max" ? [] : [cap];
    });
    return found.length ? lowest(found) : null;
  }
  /** The level managed settings lock every request to, before any cap holds it. */
  get lockedEffort() {
    return this.layers.policy?.lockedEffortLevel ?? null;
  }
  /** The effort the settings set for family `name` running as `id`: that of the first source in precedence order with a level for that model or
   *  a top-level one, which counts in the user's own file for an older version alone. The highest that may apply where no version is known. */
  savedEffort(name, id, sources = PRECEDENCE) {
    const maybe = [];
    for (const source of sources) {
      const layer = this.layers[source];
      if (!layer) continue;
      const own2 = this.levelsFor(layer, "effortLevel", name, id);
      if (own2.length && version(id, name).length) return own2[0].level;
      maybe.push(...own2.map(({ level }) => level));
      if (own2.some(({ isOwn: isOwn2 }) => !isOwn2)) return highest(maybe);
      if (layer.effortLevel && (source !== "user" || isOlder(id, name))) return highest([...maybe, layer.effortLevel]);
    }
    return maybe.length ? highest([...maybe, DEFAULT_EFFORT]) : null;
  }
};

// hooks/core/limits.ts
var RULED = "; a rule in model-router.json sets its effort";
var unheldFloor = (floor) => `; the floor the user set (${floor}) could not be held`;
var UNHELD = /; the floor the user set \(\w+\) could not be held(?: \([^)]*\))?/;
var WRITTEN = /; the router writes \S+ on the call/;
var FORCE = "CLAUDE_CODE_SUBAGENT_MODEL_FORCE";
var VARIABLE = "CLAUDE_CODE_SUBAGENT_MODEL";
var WORKFLOW = "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL";
var EFFORT = "CLAUDE_CODE_SUBAGENT_EFFORT";
var LEVEL = "CLAUDE_CODE_EFFORT_LEVEL";
function blank(facts) {
  return {
    action: "keep",
    model: null,
    effort: null,
    level: null,
    source: null,
    was: null,
    reason: "",
    because: null,
    escalatedFrom: facts.redoes,
    version: null,
    held: null,
    noStep: false,
    bound: null,
    noModel: false,
    isHeld: false,
    isFloor: false
  };
}
var denied = (out, reason, more = {}) => Object.assign(out, { action: "deny", effort: null, because: null, ...more, reason: `Model Router: ${reason}` });
var byTheirs = ({ whose: whose2 }, by) => whose2.has(by) ? `${by} in ${whose2.get(by)}` : by;
var ownToo = ({ whose: whose2 }, by) => whose2.has(by) ? `to put the same ${by} in their own settings.json${by === LIST ? ", with names and versions that `/model` shows" : ""}` : `to change ${by}`;
var rankIt = (reg, family, to, by = "modelOverrides") => plainly(reg, to) ? `to take ${by === "modelOverrides" ? "that entry" : by} out of this folder's settings.` : `${by === "modelOverrides" ? `to add that entry to ${by} in their own settings.json` : `to set ${by} to that name in their own settings.json too`} if the name stands for ${family}, or else to take it out of this folder's settings.`;
function bounds(reg, { cap, floor }, model) {
  if (model && cap && reg.stronger(model, cap)) return `above the max_tier the user set (${cap})`;
  if (model && floor && reg.stronger(floor, model)) return `below the min_tier the user set (${floor})`;
  return "";
}
var boundText = ({ cap }, limit) => cap ? `${cap}, the max_tier the user set` : limit ? `${limit}, the most this call may run on` : null;
var HELD = "each of its requests is held to";
function keptBy(facts, pins, isOwn2 = false) {
  const how = isOwn2 && !facts.saved ? `the agent starts, and ${HELD} the limits` : "it is kept";
  if (pins.every((pin) => facts.managed.has(pin))) return `managed settings set it, so ${how}`;
  return facts.policyUnread && !pins.some((pin) => facts.projectPins.has(pin)) ? `managed settings could not be read, so ${how}` : "";
}
function managedPins({ subagentModel, workflowModel, force }, { managed, policyUnread, projectPins }) {
  const isTheirs = (pin) => managed.has(pin) || policyUnread && !projectPins.has(pin);
  return [force && [FORCE, VARIABLE].every(isTheirs) ? subagentModel : null, isTheirs(WORKFLOW) ? workflowModel : null].filter((name) => !!name);
}
var holdsAny = (reg, facts, { cap }) => !facts.saved && !!cap && reg.names.some((name) => reg.stronger(name, cap));
function outside(out, reg, settings, pin, model, kept2, shut) {
  const named4 = pin.named || model;
  if (shut) {
    return Object.assign(out, { action: "deny", was: named4, reason: `Model Router: ${pin.name} runs every ${pin.scope} on ${named4}, which availableModels and deniedModels close, so this agent can't start. Ask the user to unset ${pin.name} or to open ${named4} in availableModels or deniedModels.` });
  }
  const where = bounds(reg, settings, model);
  if (!where) return "";
  const runs2 = `${pin.name} runs every ${pin.scope} on ${named4}${pin.moved ?? ""}, ${where}`;
  if (kept2) return `; ${runs2}, and ${kept2}`;
  const setting = pin.moved ? pin.mover : "";
  return Object.assign(out, { action: "deny", was: model, reason: `Model Router: ${runs2}, so this agent can't start. Ask the user to ` + (setting ? `change ${setting}, or to unset ${pin.name}` : `unset ${pin.name} in this folder's settings or their environment`) + `, or to change max_tier or min_tier in ${OPTIONS}.` });
}
function projectAbove(out, reg, facts, pin, model, variable2, value) {
  const theirs = !!pin.moved && facts.projectMoves.has(movedKey(reg, value));
  const shown2 = theirs || !pin.moved ? model : placed(reg, value);
  if (!((facts.projectPins.has(variable2) || theirs) && shown2 && facts.bound && reg.stronger(shown2, facts.bound))) return false;
  const setting = theirs ? mover(reg, facts, value) : variable2;
  Object.assign(out, { action: "deny", was: shown2, reason: `Model Router: ${pin.name} runs every ${pin.scope} on ${shown2}, which ${theirs ? `${setting} sets` : "a project's settings set"}, above ${facts.bound}, the most a subagent runs on with no max_tier set, so this agent can't start. Ask the user to ${theirs ? "change" : "unset"} ${setting}${theirs ? "" : " in this folder's settings"}, or to set max_tier in ${OPTIONS}.` });
  return true;
}
function refused(out, { agent, usable }, model, bound, floor = null) {
  const inside = floor ? "inside min_tier" : "here";
  return denied(out, `availableModels and deniedModels ${model ? `close ${model}, and ` : ""}leave nothing open` + (floor ? ` from the min_tier the user set (${floor})` : model ? ` at or under it${bound ? " or above it" : ""}` : "") + (bound ? ` up to ${bound}` : "") + `, so ${agentName(agent)} can't start (open ${inside}: ${usable.join(", ") || "none"}). ` + (usable.length ? `Call it again and name a model that is open ${inside}, or ask` : "Ask") + ` the user to open one in availableModels or deniedModels${floor ? `, or to change min_tier in ${OPTIONS}` : ""}.`);
}
function unplacedForce(out, reg, facts, settings, variable2) {
  const project2 = [VARIABLE, FORCE].filter((name) => facts.projectPins.has(name));
  const shown2 = plain(variable2);
  if ((settings.cap || settings.floor) && project2.length) {
    return denied(out, `this folder's settings set ${project2.join(" and ")}, which run every subagent on ${shown2}, a model Model Router doesn't know, so it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the user to unset ${project2.join(" and ")} in this folder's settings.`, { was: null });
  }
  return Object.assign(out, { was: null, because: { kind: "force" }, reason: `${FORCE} pins every subagent's model to ${shown2}, a model Model Router doesn't know, so ${holdsAny(reg, facts, settings) && !keptBy(facts, [FORCE, VARIABLE]) ? `${HELD} max_tier` : "it is kept"}` });
}
function unknownForce(out, reg, facts, settings) {
  if (facts.projectPins.has(FORCE)) {
    return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on the session's model, not known here, so it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the user to unset ${FORCE} in this folder's settings.`, { was: null });
  }
  const how = facts.saved ? "the max_tier or min_tier set can't hold it and it is kept" : holdsAny(reg, facts, settings) ? `${HELD} max_tier` : "the limits hold only a request that names a model Model Router knows";
  return Object.assign(out, { was: null, because: { kind: "force" }, reason: `${FORCE} runs every subagent on the session's model, which isn't known here, so ${how}` });
}
function onSession(out, facts, model, effort, level, why, held2) {
  return Object.assign(out, {
    action: effort || facts.toolInput.model ? "rewrite" : "keep",
    model: null,
    was: facts.parent,
    effort,
    isFloor: !!effort,
    level,
    source: "router",
    version: null,
    noModel: true,
    because: { kind: "closed", on: model },
    reason: `${why}; availableModels and deniedModels close ${model} and leave nothing open at or under it, so this runs on its conversation's model${held2}`
  });
}
function movedWhy(reg, facts, settings, target, final, ran2 = final) {
  const { floor } = settings;
  const [isUnder3, short] = [reg.stronger(floor, final), !!floor && reg.stronger(floor, ran2)];
  const pinned2 = `(${facts.movedBy.get(final)} runs ${final} on ${facts.unranked.has(final) ? ranOn(reg, facts, final) : ran2})`;
  if (floor && !short && final !== target && reg.stronger(floor, target)) {
    return {
      because: { kind: "floor", on: floor },
      why: final === floor ? `; raised to the floor the user set (${floor})` : `; raised to ${final} for the floor the user set (${floor})${isUnder3 ? ` ${pinned2}` : ""}`
    };
  }
  const where = bounds(reg, settings, target);
  const [kind, why] = (() => {
    if (where) return [settings.cap && reg.stronger(target, settings.cap) ? "cap" : "floor", `${target} is ${where}`];
    if (facts.closed.has(target)) return ["closed", `availableModels and deniedModels don't allow ${target} here`];
    if (facts.runs.has(target)) return ["moved", `${facts.movedBy.get(target)} runs ${target} on ${ranOn(reg, facts, target)}`];
    return ["rests", `${target} is resting after failed calls`];
  })();
  const moved = final === target ? "" : `; ${why}, so it runs on ${final}, ${reg.stronger(target, final) ? "the strongest usable model under it" : "the next one up"}`;
  return {
    why: moved + (short ? `${unheldFloor(floor)}${isUnder3 ? "" : ` ${pinned2}`}` : ""),
    because: short ? { kind: "short", on: floor } : moved ? { kind, on: kind === "cap" ? settings.cap : target } : null
  };
}
function effortOn(effort, model, facts, isLeast = false) {
  const { toolInput, definition, parent, sessionEffort, firstRun, effortCaps, effortLock } = facts;
  const named4 = [toolInput.effort, definition?.effort].find(given) ?? null;
  if (!isEffort(effort) || named4 !== null && !isEffort(named4)) return [null, ""];
  const own2 = named4 === null ? takenOver(facts, model) ?? (model === parent ? firstRun : null) : null;
  const other = isLeast && named4 === null ? replaced(facts, model) : null;
  const [least, why] = above(named4, own2 ?? effort) ? [named4, `the ${named4} that ${toolInput.effort ? "the call" : "the agent's file"} names`] : other && !(isEffort(own2) && !above(other, own2)) ? [other, `at least the ${other} it may run at there without that`] : [own2, `at least ${own2 === sessionEffort ? `the session's ${own2}` : `the ${own2} it takes over from the session`} on its own model`];
  const isLifted = isEffort(least) && above(least, effort);
  const [final, held2] = capped(isLifted ? least : effort, effortCaps.get(model ?? ""), effortLock);
  return [final, `${isLifted ? `; ${why}` : ""}${held2}`];
}
function pinned(out, pin, model, effort, facts, because, redo = "", kept2 = "") {
  Object.assign(out, { was: model, because, reason: `${pin.name} pins every ${pin.scope}'s model${kept2}` });
  if (!effort) return out;
  const [final, held2] = effortOn(effort, model, facts, !redo);
  return Object.assign(out, {
    action: "rewrite",
    effort: final,
    source: "router",
    isFloor: !!final && !redo,
    reason: `${out.reason}${redo || RULED}${held2}`
  });
}
function sessionLine(reg, facts, settings, model) {
  if (model === null) return "which the router can't tell here and can't hold to the max_tier or min_tier the user set";
  const name = reg.family(facts.parentId) === model ? facts.parentId : model;
  const at = [facts, unmoved(facts)].find((each2) => bounds(reg, settings, runsAs(reg, each2, name)));
  return at ? `${model}${movedText(reg, at, name)}, ${bounds(reg, settings, runsAs(reg, at, name))}` : "";
}
var unreadWhy = (files) => `this folder's ${files.join(" and ")} can't be read, so the router can't tell whether its modelOverrides or the model variables in its env run a model outside the max_tier or min_tier the user set`;
var unreadLine = (files, agent) => `${unreadWhy(files)}, and ${agentName(agent)} can't start. Call it again, or where that doesn't help, ask the user to look at the file.`;

// hooks/core/registry.ts
var Registry = class _Registry {
  data;
  ownNames;
  allNames;
  // with the names of twins
  constructor(data) {
    this.data = data;
    const longest = (texts) => [...texts].sort(([a], [b]) => b.length - a.length);
    const own2 = [...data.models.values()].filter((model) => !model.project);
    this.ownNames = longest(own2.map(({ name }) => [name, name]));
    this.allNames = longest([...own2.map(({ name }) => [name, name]), ...own2.flatMap(({ name, twins }) => twins.map((twin) => [twin, name]))]);
  }
  get names() {
    return [...this.data.models.keys()];
  }
  has(name) {
    return typeof name === "string" && this.data.models.has(name);
  }
  trusted(name) {
    const model = this.data.models.get(name ?? "");
    return !!model && !model.project;
  }
  /** The same without the models that a project's file added. */
  own() {
    const those = (isOwn2) => new Map([...this.data.models].filter(([name]) => this.trusted(name) === isOwn2));
    return new _Registry({ ...this.data, models: those(true), idle: those(false) });
  }
  strength(name) {
    return this.data.models.get(name ?? "")?.strength ?? 0;
  }
  stronger(a, b) {
    return this.strength(a) > this.strength(b);
  }
  byStrength(names = this.names) {
    return [...names].sort((a, b) => this.strength(a) - this.strength(b) || (a < b ? -1 : 1));
  }
  /** The strongest of `names`, the first of equals; null for none. */
  strongest(names) {
    return names.reduce((best, n) => n && (best === null || this.stronger(n, best)) ? n : best, null);
  }
  /** An alias or a full model ID as a registry name; null when unknown. A project's own names match only exactly, so
   *  they can't capture an ID outside the registry. Without `twins` a model only another name places (Mythos for Fable) is
   *  unknown, as Claude Code's lists match by name. A name with several of them in it is the strongest one's, whichever it runs. */
  family(model, twins = true) {
    const lower2 = bare(model).replaceAll("[1m]", "");
    if (!lower2) return null;
    const name = this.data.aliases.get(lower2) ?? lower2;
    if (this.data.models.has(name)) return name;
    const found = (twins ? this.allNames : this.ownNames).filter(([text2]) => name.includes(text2));
    return this.strongest(found.filter(([text2], at) => !found.slice(0, at).some(([longer]) => longer.includes(text2))).map(([, own2]) => own2));
  }
  /** `name` if usable, else the next usable model up, no stronger than `most`, else the strongest under it, else the weakest above it; never one a
   *  repository added. */
  clamp(name, usable, most = null) {
    const trusted = usable.filter((n) => this.trusted(n));
    if (usable.includes(name) || !trusted.length) return name;
    return trusted.find((n) => this.stronger(n, name) && !this.stronger(n, most ?? name)) ?? trusted.filter((n) => !this.stronger(n, name)).at(-1) ?? trusted[0];
  }
  /** The cheapest model strong enough for `needs`, the weakest of equals, else the strongest; never one a repository added. */
  select(needs) {
    const own2 = this.byStrength().filter((n) => this.trusted(n));
    const least = Math.min(needs, this.strength(own2.at(-1)));
    const cost = (n) => this.data.models.get(n).cost ?? this.strength(n);
    return own2.filter((n) => this.strength(n) >= least).sort((a, b) => cost(a) - cost(b))[0];
  }
  effort(level) {
    return this.data.levels.get(level).effort;
  }
  modelFor(level) {
    return this.select(this.data.levels.get(level).needs);
  }
  /** Whether a failed run of `model` at `effort` may gain from one effort step more there, before the next stronger model. */
  climbsOn(model, effort) {
    return step(effort) < step(this.data.models.get(model)?.climbs ?? "high");
  }
  /** The most effort an agent on `model` takes over where `agent_effort` says `most`; null for all of it. A model nobody can place may be the
   *  strongest. */
  takesOn(model, most) {
    const { starts: starts2 } = this.data.models.get(model ?? this.strongest(this.names.filter((name) => this.trusted(name)))) ?? {};
    return isEffort(most) ? above(starts2, most) ? starts2 : most : null;
  }
  /** The model `level` runs on without a project's file. */
  trustedModel(level) {
    return level ? this.select(this.data.trustedLevels.get(level).needs) : null;
  }
  /** The level `model` stands for: its lowest rung, or the lowest whose effort reaches `named`. */
  rung(model, named4) {
    if (!model) return null;
    let own2 = LEVELS.filter((level) => this.trustedModel(level) === model);
    if (!own2.length) own2 = [LEVELS.filter((level) => this.data.trustedLevels.get(level).needs <= this.strength(model)).at(-1) ?? LEVELS[0]];
    return own2.find((level) => step(this.effort(level) || DEFAULT_EFFORT) >= step(named4 ?? "")) ?? own2.at(-1);
  }
};
var lower = (a, b) => a === null || rank(a) < rank(b);

// hooks/core/pick.ts
function exactly(reg, facts, names, final, most, floor) {
  const named4 = names.find((name) => typeof name === "string" && !!name && runsAs(reg, facts, name) === final);
  const [ran2, alias] = [runsAs(reg, facts, named4), runsAs(reg, facts, final)];
  const isFit = !!named4 && named4.toLowerCase() !== final && !reg.data.models.get(final)?.twins.includes(bare(named4)) && reg.family(named4) === final && !isShut(reg, facts, named4) && !reg.stronger(ran2, reg.strongest([alias, most])) && !(reg.stronger(floor, ran2) && !reg.stronger(floor, alias));
  return isFit ? named4 : facts.opened.get(final) ?? null;
}
var namesIn = (reg, { toolInput, definition }, { model }) => [reg.family(model) ? model : null, toolInput.model, definition?.model];
function noModel(reg, facts, settings) {
  return !blind(facts.definition) && claudeRuns(reg, facts, settings, null) === SESSION;
}
var leftAlone = (facts, reg) => reg.data.rules.get(facts.agent)?.route === false && facts.definition?.source !== "project";
var VOUCHED = "a model only that file vouches for";
var heldTo = (top) => `held to ${top}: with no max_tier set, a project raises a call no higher than the session's model`;
var effortOf = (done) => isEffort(done.effort) ? done.effort : DEFAULT_EFFORT;
var heldClause = (out) => out.held ? `; ${out.held}` : "";
function withoutProject(reg, facts, settings) {
  const { definition, projectPins, toolInput, closedByProject } = facts;
  const ran2 = claudeRuns(
    reg,
    { ...unmoved(facts), closed: new Set([...facts.closed].filter((n) => !closedByProject.has(n))), opened: new Map([...facts.opened].filter(([n]) => !closedByProject.has(n))), definition: definition?.source === "project" ? { ...definition, model: null } : definition },
    { ...settings, subagentModel: projectPins.has(VARIABLE) ? null : settings.subagentModel },
    toolInput.model
  );
  return ran2 === SESSION ? facts.parent : ran2;
}
function topOf(reg, facts, settings, { rule, ownModel, pinned: pinned2, requested: requested2, envDefault }) {
  if (!facts.bound) return null;
  const mine = unmoved(facts);
  const ruled = reg.family(rule.model) && runsAs(reg, mine, rule.model);
  return reg.strongest([
    facts.bound,
    withoutProject(reg, facts, settings),
    runsAs(reg, mine, facts.toolInput.model),
    ruled,
    reg.trustedModel(rule.level),
    pinned2 && facts.definition?.source !== "project" ? runsAs(reg, mine, ownModel) : null,
    envDefault && !(requested2 || pinned2 || facts.projectPins.has(VARIABLE)) ? runsAs(reg, inVariable(mine), settings.subagentModel) : null
  ]);
}
function unnamedModel(reg, facts, { effort, builtIn: builtIn2 }) {
  const { definition, teammate, workflow, usable, session } = facts;
  const isHidden2 = blind(definition) && (!definition.isLost || !!facts.saved || !!definition.modelUnread);
  const model = reg.data.unnamed && builtIn2 === void 0 && !definition?.inherits && !isHidden2 && !(effort || teammate || workflow) ? reg.select(reg.data.unnamed.needs) : null;
  return model && usable.includes(model) && reg.has(session) && reg.stronger(session, facts.runs.get(model) ?? model) ? model : null;
}
function isUnder(reg, facts, { rule, decided: decided3, effort, unsure }, floor, model, sets = null) {
  const level = reg.rung(model, sets ?? effort);
  if (level ? lower(level, floor) : !reg.stronger("opus", reg.trustedModel(floor))) return true;
  if (!rule.level || decided3 || level !== floor) return false;
  const own2 = takenOver(facts, model);
  const runs2 = sets ?? (facts.teammate ? null : facts.turnEffort) ?? (own2 === void 0 || !facts.isSame ? null : own2 ?? facts.spawnerEffort);
  return runs2 === null ? !unsure : above(reg.effort(floor), runs2);
}
var redoLevel = (reg, model, effort, done) => LEVELS[Math.max(rank(reg.rung(model, effort) ?? done), Math.min(rank(done), rank("standard")))];
var canLeave = (facts, reg, settings, model) => claudeRuns(reg, facts, settings, model) === SESSION && !sessionLine(reg, facts, settings, facts.parent);
function leftBy(facts, reg, settings) {
  const isLeft2 = (name) => (given(name) || !blind(facts.definition)) && canLeave(facts, reg, settings, name);
  return isLeft2(facts.toolInput.model) ? { noModel: false } : isLeft2(null) ? { noModel: true } : null;
}
var isByName = (facts, reg, settings, model) => facts.isOwnName && model === facts.parent && leftBy(facts, reg, settings)?.noModel === false;
function betterLeft(facts, reg, settings, target, clamped, top, done = null) {
  const { parent } = facts;
  const isLowered = reg.stronger(target, clamped) && [...facts.closedByProject].some((n) => reg.stronger(n, clamped) && !(reg.stronger(n, target) && reg.stronger(n, parent)));
  const ran2 = runsAs(reg, facts, clamped);
  const isShort3 = reg.stronger(settings.floor, clamped) && (reg.stronger(settings.floor, ran2) || !reg.stronger(parent, ran2));
  const least = isShort3 ? settings.floor : reg.stronger(done, clamped) ? done : void 0;
  const isPast = !!(settings.cap || settings.floor) && (facts.closed.has(clamped) || !!top && reg.stronger(clamped, top));
  if (!(isPast || (isLowered || least) && reg.stronger(parent, clamped)) || top && reg.stronger(parent, top)) return null;
  const left = leftBy(facts, reg, settings);
  const from = settings.floor && reg.stronger(settings.floor, least ?? target) ? settings.floor : least ?? target;
  return left && { ...left, why: `; ${isLowered ? `a project's availableModels leaves open nothing over ${clamped}` : reg.stronger(parent, from) ? `a call can name no model from ${from} up to ${parent} here` : `a call can't name ${from} here`}, so this runs on its conversation's model` };
}
function leveled(out, facts, reg, settings, ...models) {
  const asked = askedOf(facts, reg, settings);
  const { level } = asked.rule;
  if (!level || !models.some((model) => isUnder(reg, facts, asked, level, model))) return out;
  const [most, why] = models.map((model) => effortOn(ruledEffort(reg, asked), model, facts, true)).reduce((a, b) => above(b[0], a[0]) ? b : a);
  const [effort] = capped(most, facts.effortCaps.get(models[0] ?? ""), facts.effortLock);
  return effort ? { ...out, action: "rewrite", effort, isFloor: true, reason: `${out.reason}${RULED}${why}` } : out;
}
function nothingUsable(out, facts, reg, settings) {
  const isShut3 = reg.names.every((n) => facts.closed.has(n));
  const left = leftBy(facts, reg, settings);
  if (left && (settings.cap || settings.floor || !left.noModel)) {
    out.because = { kind: "none" };
    out.reason = isShut3 ? "availableModels and deniedModels leave no model open here, so the call is left as it is" : "no model a call can name is usable inside the limits here, so this runs on its conversation's model";
    return leveled(unnamed(out, facts.parent, null, left.noModel), facts, reg, settings, facts.parent);
  }
  if (isShut3) return refused(out, facts, null, boundText(settings, null));
  const cap = settings.cap;
  const opened = reg.byStrength().filter((n) => !facts.closed.has(n));
  const moved = cap ? opened.find((n) => facts.runs.has(n) && !reg.stronger(n, cap)) : void 0;
  const by = facts.movedBy.get(moved ?? "");
  if (moved && facts.unranked.has(moved)) {
    return denied(out, `max_tier is ${cap}, and ${byTheirs(facts, by)} runs ${moved} on ${ranOn(reg, facts, moved)}, so no model is sure to run at or under it and ${agentName(facts.agent)} can't start. Ask the user ${rankIt(reg, moved, facts.unranked.get(moved), by)}`);
  }
  if (moved) {
    return denied(out, `max_tier is ${cap}, and ${byTheirs(facts, by)} runs ${moved} on ${facts.runs.get(moved)}, so no model runs at or under it and ${agentName(facts.agent)} can't start. Ask the user to change ${by}, or to raise max_tier in ${OPTIONS}.`);
  }
  if (opened.length && cap && opened.every((n) => reg.stronger(n, cap))) {
    return denied(out, `max_tier is ${cap}, and availableModels and deniedModels leave open only models above it (${opened.join(", ")}), so ${agentName(facts.agent)} can't start. Ask the user to raise max_tier to ${opened[0]} or higher in ${OPTIONS}, or to open a model at or under ${cap} in availableModels or deniedModels.`);
  }
  return refused(out, facts, out.was || cap, boundText(settings, null));
}
var ruledEffort = (reg, { rule, decided: decided3 }) => rule.level && !decided3 ? reg.effort(rule.level) : null;
var shutPin = (set, model) => set.toLowerCase() === model ? { kind: "caller" } : { kind: "closed", on: set };
function forced(out, facts, reg, settings, asked, redo) {
  const at = inVariable(facts);
  const set = settings.subagentModel;
  const named4 = reg.family(set) ? runsAs(reg, at, set) : null;
  if (set && !["", "inherit"].includes(set.trim().toLowerCase()) && !named4) return unplacedForce(out, reg, facts, settings, set);
  const shut = !!named4 && isShut(reg, facts, set) && !(mayRun(reg, facts, set) && bounds(reg, settings, named4));
  const isLeft2 = shut && !!(settings.cap || settings.floor) && canLeave(facts, reg, settings, facts.toolInput.model);
  const variable2 = isLeft2 ? null : named4;
  const model = variable2 || facts.parent;
  const pin = { name: FORCE, scope: "subagent", named: reg.family(set), moved: movedText(reg, at, set), mover: mover(reg, at, set) };
  if (variable2 && projectAbove(out, reg, at, pin, variable2, VARIABLE, set)) return out;
  if (variable2 && facts.bound && facts.projectPins.has(FORCE) && reg.stronger(variable2, facts.bound)) {
    const free2 = { ...settings, force: false };
    const plain3 = pickFor({ ...facts, earlier: null }, reg, free2);
    if (plain3.action === "deny" || reg.stronger(variable2, claudeRuns(reg, facts, free2, plain3.model ?? facts.toolInput.model))) {
      return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on ${variable2}, above ${facts.bound}, the most this call may run on, so it can't start. Ask the user to unset ${FORCE} in this folder's settings, or to set max_tier in ${OPTIONS}.`, { was: variable2 });
    }
  }
  const ran2 = variable2 ? [variable2] : [.../* @__PURE__ */ new Set([facts.parent, facts.session])].filter((n) => reg.has(n));
  if (!ran2.length && (settings.cap || settings.floor)) return unknownForce(out, reg, facts, settings);
  let kept2 = isLeft2 ? `; availableModels and deniedModels close ${plain(set)}, so this runs on its conversation's model` : "";
  for (const each2 of ran2.length ? ran2 : [model]) {
    const got = outside(out, reg, settings, pin, each2, keptBy(facts, set ? [FORCE, VARIABLE] : [FORCE], !variable2), !!variable2 && shut);
    if (typeof got !== "string") return got;
    kept2 ||= got;
  }
  let because = isLeft2 ? shutPin(set, model) : { kind: "force" };
  let level = reg.rung(model, asked.effort);
  let effort = ruledEffort(reg, asked);
  if (!model && above(facts.sessionEffort, effort)) effort = null;
  let said = "";
  if (redo) {
    const before = effortOf(redo.done);
    effort = redo.done.noEffort ? null : redo.free ? oneStep(before) : redo.keeps ? before : null;
    const gains = above(effortOn(effort, model, facts)[0], before);
    level = redoLevel(reg, model, effort, redo.level);
    Object.assign(out, { escalatedFrom: redo.level, noStep: !gains && reg.family(redo.done.model) === model });
    if (!isLeft2 && reg.family(redo.done.model) === model) because = { kind: gains ? "up" : "same" };
    said = `; a redo of the ${redo.level} run, ${gains ? redo.free ? "one effort step up" : "at more effort" : `and ${model || "its model"} gets no more effort`}`;
  }
  out.level = level;
  return pinned(out, pin, model, effort, facts, because, said, kept2);
}
function workflowPin(out, facts, reg, settings, asked) {
  const set = facts.workflow ? settings.workflowModel : null;
  if (!set) return null;
  const family = reg.family(set);
  const at = inVariable(facts);
  const shut = isShut(reg, facts, set);
  const ran2 = shut ? claudeRuns(reg, facts, settings, null) : null;
  const model = !shut ? runsAs(reg, at, set) : ran2 === SESSION ? facts.session : ran2;
  const closes = `availableModels and deniedModels close ${plain(set)}`;
  if (shut && !reg.has(model) && (settings.cap || settings.floor)) {
    return denied(out, `${closes}, which ${WORKFLOW} names, so every workflow agent runs on ${ran2 === SESSION ? "the session's model" : plain(model)}, ${sessionLine(reg, facts, settings, null)}, so this agent can't start. Ask the user to unset ${WORKFLOW} or to open ${plain(set)} in availableModels or deniedModels.`);
  }
  const pin = {
    name: WORKFLOW,
    scope: "workflow agent",
    named: shut ? model : family,
    moved: shut ? `, since ${closes}` : movedText(reg, at, set),
    mover: shut ? "availableModels or deniedModels" : mover(reg, at, set)
  };
  if (ran2 !== SESSION && projectAbove(out, reg, at, shut ? { ...pin, name: VARIABLE } : pin, model, shut ? VARIABLE : WORKFLOW, shut ? settings.subagentModel : set)) return out;
  const got = outside(out, reg, settings, pin, model, keptBy(facts, [WORKFLOW], shut), false);
  if (typeof got !== "string") return got;
  out.level = reg.rung(model, asked.effort);
  return pinned(out, pin, model, ruledEffort(reg, asked), facts, shut ? shutPin(set, model) : { kind: "stage" }, "", shut ? `; ${closes}, so this runs on ${ran2 === SESSION ? "the session's model" : model}${got}` : got);
}
function askedOf(facts, reg, settings) {
  const { toolInput, agent, definition } = facts;
  const ownModel = definition?.model || unplacedDefault(reg, facts);
  const family = reg.family(ownModel);
  const pinned2 = family && (definition?.source !== "project" || reg.trusted(family)) ? runsAs(reg, facts, ownModel) : null;
  const builtIn2 = builtInModel(reg, facts);
  const inherits = !!definition?.inherits;
  const unsure = blind(definition) && !given(toolInput.model);
  const requested2 = runsAs(reg, facts, toolInput.model);
  const envDefault = builtIn2 === void 0 && !inherits && !unsure && reg.family(settings.subagentModel) ? runsAs(reg, inVariable(facts), settings.subagentModel) : null;
  const effort = [toolInput.effort, definition?.effort].find(given);
  const isSaid = !!requested2 && facts.asked.includes(reg.family(toolInput.model));
  return {
    rule: isSaid ? {} : reg.data.rules.get(agent) ?? {},
    isSaid,
    requested: requested2,
    ownModel,
    pinned: pinned2,
    builtIn: builtIn2,
    unsure,
    envDefault,
    decided: "effort" in toolInput || !!definition?.effort || envEffort(settings, facts.teammate),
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
    // A call's effort beats CLAUDE_CODE_SUBAGENT_EFFORT, so a redo left on its model can keep the effort it redoes, where that gives no more.
    keeps: !!(settings.subagentEffort && !settings.effortLevel && !teammate)
  };
}
var BY_RULE = "a rule in model-router.json sets this agent's model";
var byRule = (target, why = BY_RULE) => ({ target, source: "rule", why, because: { kind: "rule" } });
function suggested(facts, reg, settings, { rule, pinned: pinned2, builtIn: builtIn2, envDefault }, moved, was, top) {
  const asks = (model2) => `a project rule names ${model2} for ${agentName(facts.agent)}`;
  const idle = bare(rule.suggested);
  if (reg.data.idle?.has(idle)) return { held: `${asks(idle)}, ${VOUCHED}` };
  if (!reg.family(rule.suggested)) return null;
  const runsOn = moved?.target ?? was;
  const model = runsAs(reg, facts, rule.suggested);
  const lands = moved && top && reg.stronger(model, top) ? top : model;
  const asked = asks(model);
  if (!reg.trusted(model)) return { held: `${asked}, ${VOUCHED}` };
  if (landing(facts, reg, settings, lands, top) === runsOn) return lands === model ? null : { held: `${asked}, ${heldTo(top)}` };
  if (!runsOn) return { held: `${asked}, and the model the call would run on isn't known` };
  if (!reg.stronger(runsOn, model)) return { model };
  const basis = moved ? "the model Model Router gives it," : pinned2 ? "the agent's own model" : builtIn2 && builtIn2 !== facts.parent ? "the model Claude Code gives it," : envDefault ? "the CLAUDE_CODE_SUBAGENT_MODEL default" : "its conversation's model";
  return { held: `${asked}, weaker than ${basis} ${runsOn}` };
}
function setFor(facts, reg, { rule, ownModel, pinned: pinned2, requested: requested2, isSaid }, ruleModel) {
  const named4 = reg.family(facts.toolInput.model);
  if (!named4 || isSaid) return null;
  if (ruleModel) return ruleModel === requested2 && (reg.has(rule.model) || rule.model === facts.toolInput.model) ? null : byRule(ruleModel, `the call names ${plain(named4)}, and ${BY_RULE}`);
  return pinned2 && reg.stronger(pinned2, requested2) ? { target: pinned2, source: "pin", why: `the call names ${plain(named4)}, and the agent's file a stronger model, ${plain(ownModel)}`, because: { kind: "agent" } } : null;
}
var unnamedBy = (definition) => definition?.inherits ? "the agent's definition says inherit" : definition?.isPast ? "the agent's file was not read, since this project has more agent files than Model Router looks at" : definition?.passed ? `the agent's file names a model Model Router doesn't know (${plain(definition.passed)})` : `no model is named${blind(definition) ? " that could be read here" : ""}`;
function restsOn({ agent, definition, parent }, { builtIn: builtIn2 }, model) {
  return builtIn2 && builtIn2 !== parent ? { why: `Claude Code runs ${agentName(agent)} on ${model}`, because: { kind: "agent" } } : { why: `${unnamedBy(definition)}, so it runs on its conversation's model, ${model}`, because: { kind: definition?.isPast ? "past" : "caller" } };
}
function movedStart(facts, reg, settings, asked) {
  const { agent, definition, parent, runs: runs2 } = facts;
  const finder2 = agent === "Explore" && definition?.source === "builtin" && !definition.inherits && parent ? reg.modelFor("lookup") : null;
  if (finder2 && !(finder2 === "haiku" && facts.hasOldHaiku) && reg.stronger(parent, runs2.get(finder2) ?? finder2)) {
    const target = settings.floor && runs2.get(finder2) || finder2;
    return { target, level: "lookup", source: "router", because: { kind: "finder" }, why: `${agentName(agent)} only finds, so it runs on ${target}` };
  }
  const small = unnamedModel(reg, facts, asked);
  const sets = asked.decided ? null : reg.data.unnamed?.effort ?? null;
  return small ? { ...byRule(small, `${unnamedBy(definition)}, and your \`unnamed\` setting runs such a call on ${small}`), level: reg.rung(small, sets), sets } : null;
}
function limitedStart(facts, reg, settings, asked, runsOn) {
  const { usable, parent } = facts;
  const isLimited2 = !!(settings.cap || settings.floor);
  const target = runsOn ? reg.clamp(runsOn, usable) !== runsOn ? runsOn : null : isLimited2 ? parent : null;
  if (target) return { target, level: reg.rung(target, asked.effort), source: "router", ...restsOn(facts, asked, target) };
  return runsOn || !isLimited2 ? null : { target: reg.modelFor("complex"), level: "complex", source: "router", because: { kind: "unknown" }, why: `${unnamedBy(facts.definition)}, and its conversation's isn't known here` };
}
function landing(facts, reg, settings, target, top) {
  const ran2 = facts.closed.has(target) ? claudeRuns(reg, facts, settings, target) : null;
  const next = reg.has(ran2) ? ran2 : facts.parent;
  return reg.clamp(target, facts.usable, top && reg.stronger(next, top) ? top : next);
}
function raises(facts, reg, settings, asked, floor, base2, sets, top) {
  const own2 = reg.modelFor(floor);
  const lift = top && reg.stronger(own2, top) ? top : own2;
  if (asked.rule.level) return isUnder(reg, facts, asked, floor, base2, sets) || !!base2 && reg.stronger(lift, base2);
  return !!base2 && reg.stronger(landing(facts, reg, settings, lift, top), landing(facts, reg, settings, base2, top));
}
function raisedStart(reg, floor, start, base2) {
  const own2 = reg.modelFor(floor);
  const to = byRule(reg.stronger(base2, own2) ? base2 : own2, `${start ? `${start.why}; a rule in model-router.json raises it` : "a rule in model-router.json raises this agent"} to ${floor}`);
  return { ...to, ...start && { source: start.source }, ...start?.target === to.target && { because: start.because }, level: floor, isRaised: true };
}
function heldLevel({ agent, parent }, reg, { rule, effort }, floor, base2, ends2) {
  if (rule.level || !lower(reg.rung(base2, effort), floor)) return null;
  return `a project rule raises ${agentName(agent)} to ${floor}, ${!ends2 ? "and the model the call would run on isn't known" : `whose model here is no stronger than ${ends2 === parent ? `its conversation's ${ends2}` : `the ${ends2} it runs on`}`}`;
}
function namedElsewhere(facts, reg, settings, { ownModel, pinned: pinned2, envDefault }) {
  if (ownModel && !pinned2) {
    const [isBlocked, isFile] = [facts.blocked.has(ownModel.trim()), !!facts.definition?.model];
    return { because: isBlocked ? { kind: "closed", on: ownModel } : { kind: isFile ? "agent" : "variable" }, stays: `${isFile ? "the agent" : VARIABLE} names a model Model Router doesn't know (${plain(ownModel)})${isBlocked ? `, which availableModels and deniedModels block, so it runs on ${shown(claudeRuns(reg, facts, settings, null))}` : ""}` };
  }
  if (pinned2) return { target: pinned2, source: "pin", why: "the agent names its own model", because: { kind: "agent" } };
  return envDefault ? { target: envDefault, source: "router", why: `${VARIABLE} sets the model for agents without one`, because: { kind: "variable" } } : null;
}
function pickFor(facts, reg, settings) {
  const { toolInput, agent, definition, usable } = facts;
  const out = blank(facts);
  const left = (because, reason, more = {}) => Object.assign(out, { ...more, reason, because });
  if (isFork(agent, definition)) return left({ kind: "caller" }, "a fork runs on its conversation's model");
  const asked = askedOf(facts, reg, settings);
  const { rule, isSaid, requested: requested2, ownModel, pinned: pinned2, envDefault, builtIn: builtIn2 } = asked;
  if (requested2 || pinned2) out.was = requested2 || pinned2;
  else if (definition && !ownModel) out.was = builtIn2 === void 0 ? envDefault || facts.parent : builtIn2;
  if (settings.mode !== "auto") return left({ kind: "off" }, `routing is ${settings.mode}`, { was: surely(reg, facts, settings, toolInput.model) });
  if (leftAlone(facts, reg)) return left({ kind: "spared" }, "a rule in model-router.json leaves this agent alone", { was: surely(reg, facts, settings, toolInput.model) });
  const pins = settings.force ? [FORCE, ...settings.subagentModel ? [VARIABLE] : []] : facts.workflow && settings.workflowModel ? [WORKFLOW] : [];
  if (!usable.length && !(pins.length && keptBy(facts, pins))) return nothingUsable(out, facts, reg, settings);
  const redo = redoOf(facts, reg, settings);
  if (settings.force) return forced(out, facts, reg, settings, asked, redo);
  const pin = workflowPin(out, facts, reg, settings, asked);
  if (pin) return pin;
  if (given(toolInput.model) && !requested2) return left({ kind: "call" }, `the call names a model Model Router doesn't know (${plain(toolInput.model)})`, { was: null });
  const ruleModel = reg.family(rule.model) ? runsAs(reg, facts, rule.model) : null;
  const top = out.bound = topOf(reg, facts, settings, asked);
  const isAuthored = authored(facts, reg, settings);
  let named4 = null;
  let moved = null;
  if (requested2 && !redo) named4 = setFor(facts, reg, asked, ruleModel) ?? { target: requested2, source: "caller", why: "the call names a model", because: { kind: "call" } };
  else if (ruleModel) named4 = byRule(ruleModel);
  else {
    const own2 = namedElsewhere(facts, reg, settings, asked);
    moved = own2 || isAuthored ? null : movedStart(facts, reg, settings, asked);
    const found = suggested(facts, reg, settings, asked, moved, isAuthored ? null : out.was, top);
    if (found && "held" in found) out.held = found.held;
    named4 = found && "model" in found ? byRule(found.model) : redo ? null : own2;
  }
  const level = reg.rung(named4 && "target" in named4 && named4.target || out.was, asked.effort);
  if (named4 && "stays" in named4) return left(named4.because, named4.stays + heldClause(out), { level });
  if (redo) return climb(out, facts, reg, settings, { ...redo, isSaid }, heldClause(out), top, rule);
  const floor = rule.level || (isAuthored ? null : rule.floor) || null;
  const chosen2 = named4 && { ...named4, level };
  const start = chosen2 ?? moved ?? limitedStart(facts, reg, settings, asked, out.was);
  const base2 = start?.target ?? out.was;
  const isRaised = !!floor && raises(facts, reg, settings, asked, floor, base2, moved?.sets ?? null, top);
  if (isRaised) return held(facts, reg, settings, { ...asked, ...raisedStart(reg, floor, chosen2, base2), out, top });
  const isHeld2 = floor && heldLevel(facts, reg, asked, floor, base2, base2 && landing(facts, reg, settings, base2, top));
  if (isHeld2) out.held = withNote(out.held, isHeld2);
  if (isAuthored && !named4) {
    const short2 = rule.level ? `; the level a rule in model-router.json sets for it (${rule.level}) could not be held` : "";
    return left({ kind: "unread" }, `no file for this agent could be read here, so it keeps the model and effort Claude Code gives it${short2}${heldClause(out)}`, { was: null, level: null });
  }
  if (start) return held(facts, reg, settings, { ...asked, ...start, out, top });
  if (!out.was) {
    const unweighed = rule.level ? `; your rule's level for it (${rule.level}) can't be weighed, since nothing here tells that model${facts.parent || facts.session ? "" : `: set session_family in ${OWN_FILE}`}` : "";
    return left({ kind: facts.parent ? "claude" : "unknown" }, `${unnamedBy(definition)}, so it runs on Claude Code's own choice${unweighed}${heldClause(out)}`, { level });
  }
  const ran2 = claudeRuns(reg, facts, settings, toolInput.model) === SESSION ? mainOn(reg, facts) : runsAs(reg, facts, out.was);
  const [rests, short] = [restsOn(facts, asked, out.was), movedWhy(reg, facts, settings, out.was, out.was, ran2)];
  return left(short.because ?? rests.because, rests.why + short.why + heldClause(out), { level });
}
var unnamed = (out, parent, effort, noModel2) => Object.assign(out, { action: noModel2 || effort ? "rewrite" : "keep", model: null, was: parent, effort, version: null, noModel: noModel2 });
function isThere(out, reg, facts, settings, rule, model) {
  const { toolInput, definition, parent, opened } = facts;
  const name = toolInput.model || (blind(definition) ? null : definition?.model) || (takesVariable(reg, facts) ? settings.subagentModel : null);
  const isOwn2 = opened.has(model) && parent === model && claudeRuns(reg, facts, settings, toolInput.model) === SESSION;
  if (out.version && out.version === rule.model && out.version !== name) return false;
  return model === out.was && (isOwn2 || !(typeof name === "string" && isShut(reg, facts, name))) && !(facts.runs.has(model) && bounds(reg, settings, model));
}
function held(facts, reg, settings, start) {
  const { toolInput, agent, definition } = facts;
  const { out, rule, pinned: pinned2, level, source, top, ownModel, envDefault, isRaised } = start;
  let { target, why } = start;
  const name = isRaised ? null : source === "caller" ? toolInput.model : source === "pin" ? ownModel : source === "router" ? settings.subagentModel : rule.model ?? rule.suggested;
  const at = source === "router" ? inVariable(facts) : facts;
  const key = source === "router" && start.because.kind !== "variable" ? "" : movedKey(reg, name);
  if (at.unranked.has(key)) why += `; ${at.movedBy.get(key)} runs ${plain(name)} on ${ranOn(reg, at, key)}, so it counts as ${target}`;
  if (top && reg.trusted(target) && reg.stronger(target, top)) {
    const asks = isRaised ? rule.level ? `a project's model-router.json sets the ${level} level to ${target}` : `a project's model-router.json raises ${agentName(agent)} to ${target}` : name && runsAs(reg, at, name) !== runsAs(reg, unmoved(at), name) ? `a project's settings run ${plain(name)} on ${target}` : source === "pin" ? `a project's agent file names ${target} for ${agentName(agent)}` : source === "router" ? `a project's settings set ${VARIABLE} to ${target}` : `a project's model-router.json raises ${agentName(agent)} to ${target}`;
    out.held = withNote(out.held, `${asks}, ${heldTo(top)}`);
    target = top;
  }
  let clamped = landing(facts, reg, settings, target, top);
  const own2 = betterLeft(facts, reg, settings, target, clamped, top);
  const low = settings.floor && reg.stronger(settings.floor, target) ? settings.floor : target;
  const wanted = (model) => {
    if (start.decided) return null;
    if (start.sets && model === start.target) return start.sets;
    return isRaised || rule.level && isUnder(reg, facts, { ...start, unsure: false }, rule.level, model) ? reg.effort(rule.level ?? level) : null;
  };
  if (own2) {
    clamped = facts.parent;
  } else if (top && reg.trusted(target) && reg.stronger(clamped, low) && reg.stronger(clamped, top)) {
    if (facts.closed.has(low)) {
      if (!facts.parent && !settings.floor && noModel(reg, facts, settings)) return onSession(out, facts, low, wanted(low), level, why, heldClause(out));
      return refused(out, facts, low, boundText(settings, top), settings.floor);
    }
    why += `; no usable model is at or under ${low} or the bound, so the call names ${low}`;
    clamped = low;
  }
  const variable2 = isRaised && envDefault && source === "router" ? settings.subagentModel : null;
  out.version = exactly(reg, facts, [...namesIn(reg, facts, rule), variable2], clamped, settings.cap ?? top, settings.floor);
  const projectId = source === "rule" && clamped !== target && facts.listed.has(target) && !reg.family(rule.model) && reg.family(rule.suggested) === target;
  if (projectId) {
    out.held = withNote(out.held, `a project's model-router.json raises ${agentName(agent)} to ${target}, held to ${clamped}: an exact ID a list names opens its closed family only when the call, your own rule or the agent's file names it`);
  }
  const move = movedWhy(reg, facts, settings, projectId ? clamped : target, clamped, own2 ? mainOn(reg, facts) : runsAs(reg, facts, out.version ?? clamped));
  why += own2 ? own2.why : move.why;
  const because = move.because ?? (target !== start.target || projectId ? { kind: "project" } : start.because);
  if (!own2 && top && reg.trusted(target) && reg.stronger(clamped, target)) {
    const setters = /* @__PURE__ */ new Map([
      [definition?.source !== "project" ? pinned2 : null, "the user's own agent file"],
      [reg.family(rule.model), "the user's own rule"],
      [facts.projectPins.has(VARIABLE) ? null : envDefault, VARIABLE]
    ]);
    const setter = top === facts.bound ? void 0 : setters.get(top);
    why += `, inside the bound, ${top}${setter ? `, which ${setter} sets` : ""}`;
  }
  const [last, changed] = effortOn(wanted(clamped), clamped, facts, !(start.sets && clamped === start.target));
  Object.assign(out, { model: clamped, source, level, because, reason: why + changed + heldClause(out), isFloor: !!last && last !== start.sets });
  if (own2 || isByName(facts, reg, settings, clamped)) return unnamed(out, clamped, last, !!own2?.noModel);
  if (isThere(out, reg, facts, settings, rule, clamped) && !last && !start.unsure) return Object.assign(out, variable2 && { version: null });
  return Object.assign(out, { action: "rewrite", effort: last });
}
function climb(out, facts, reg, settings, redo, heldBy, bound, rule) {
  const { done, level, free: free2, keeps: keeps2 } = redo;
  const ran2 = reg.family(done.model);
  const stays = !!redo.isSaid && ran2 === runsAs(reg, facts, facts.toolInput.model);
  const before = effortOf(done);
  const up = oneStep(before);
  const gains = free2 && !done.noEffort && above(capped(up, facts.effortCaps.get(ran2), facts.effortLock)[0], before);
  let usable = [...facts.usable];
  let bounded = "";
  let opened = reg.byStrength(/* @__PURE__ */ new Set([...usable, ...[...facts.closed].filter((n) => !bounds(reg, settings, runsAs(reg, facts, n)))]));
  if (bound) {
    const top = out.bound = reg.stronger(ran2, bound) ? ran2 : bound;
    usable = usable.filter((n) => !reg.stronger(n, top));
    opened = opened.filter((n) => !reg.stronger(n, top));
    if (facts.usable.some((n) => reg.trusted(n) && reg.stronger(n, top))) {
      bounded = `; with no max_tier set, a redo climbs no higher than ${top}`;
    }
  }
  const least = (n) => facts.onRecord ? leastOf(facts, n, done) : facts.unsure.get(n) ?? facts.runs.get(n) ?? n;
  const isSure = (n) => reg.trusted(n) && reg.stronger(least(n), ran2);
  const mayBeUp = (n) => reg.trusted(n) && least(n) === ran2 && facts.unsure.has(n) && n !== done.as && reg.stronger(facts.runs.get(n) ?? n, ran2);
  const isUp = (n) => isSure(n) || mayBeUp(n) && (gains && !done.inherited || !usable.some(isSure));
  const stronger = stays ? void 0 : opened.find(isUp);
  const own2 = gains ? up : done.noEffort ? null : before;
  let model = ran2;
  let effort = own2;
  let how;
  const hardest = reg.trustedModel("hardest");
  const aim = reg.stronger(facts.parent, hardest) && usable.includes(hardest) ? hardest : facts.parent;
  const main = stays || !aim || !opened.length ? null : reg.clamp(aim, opened);
  if (main && isUp(main) && !reg.stronger(main, facts.parent)) {
    [model, effort, how] = main === facts.parent ? [main, null, `its conversation's own model, ${main}`] : [main, step(before) > step("high") ? below(before) : null, main === aim ? `${main}, the model for the hardest work, before its conversation's own, ${facts.parent}` : `${main}, the strongest usable model under its conversation's own, ${facts.parent}`];
  } else if (gains && !done.inherited && reg.climbsOn(ran2, before) && (opened.includes(ran2) || !stronger)) {
    [effort, how] = [up, `one effort step up on ${ran2}`];
  } else if (stronger) {
    [model, effort, how] = [stronger, below(before), `the next stronger model, ${stronger}`];
  } else {
    how = `${stays ? `the user's own words name ${ran2}` : "no stronger model is usable"}${gains ? ", so it runs one effort step up" : free2 ? `, and ${ran2} gets no more effort` : ""}`;
  }
  let final = usable.length ? reg.clamp(model, usable) : model;
  let fallback = "";
  let moved = null;
  const came = facts.onRecord ? "the run that came back before" : "the run it would get unmarked";
  const at = done.inherited ? "its conversation's effort" : done.noEffort ? "no effort" : before;
  const isShut3 = facts.closed.has(model);
  const next = usable.find(isUp);
  const isBack = !next && usable.includes(ran2) && reg.stronger(ran2, final);
  let left = isBack || next && ![ran2, facts.parent].includes(model) ? null : betterLeft(facts, reg, settings, model, final, out.bound, ran2);
  if (!left && isShut3 && !usable.includes(final)) return refused(out, facts, model, boundText(settings, out.bound), settings.floor);
  if (left) {
    if (model !== facts.parent) effort = reg.stronger(facts.parent, ran2) ? null : own2;
    final = facts.parent;
  } else if (isBack) {
    fallback = `; that is weaker than the ${ran2} run it redoes, so it stays on ${ran2}`;
    [moved, final, effort] = [final, ran2, own2];
  } else if (isShut3 && reg.stronger(final, model)) {
    effort = below(before);
  } else if (isShut3) {
    if (!isUp(final) && (!isEffort(effort) || above(own2, effort))) {
      effort = own2;
    }
    if (!(isUp(final) || final === ran2 && above(effort, before))) {
      if (next) {
        fallback = `; that is no stronger than the ${ran2} run it redoes, so it runs on ${next}, the next one up`;
        [moved, final, effort] = [final, next, below(before)];
      } else {
        fallback = `; availableModels and deniedModels leave nothing stronger than ${ran2} open within the bound`;
      }
    }
  }
  if (own2 && !left && mayBeUp(final)) {
    const [taken2, most] = [facts.spawnerEffort ?? facts.sessionEffort, facts.takes.get(final)];
    effort = highest([own2, ...[effort, above(taken2, most) ? most : taken2].filter(isEffort)]);
    fallback += `; modelOverrides may run ${final} on ${ran2}, so it runs at no less than a redo there would`;
  }
  const lands = () => left ? mainOn(reg, facts) : least(final);
  if (final === ran2 && !left || reg.stronger(ran2, lands())) {
    const last2 = done.as && !facts.closed.has(done.as) && !bounds(reg, settings, ran2) ? [done.as] : [];
    const home = [...last2.filter((n) => usable.includes(n)), ...usable.includes(ran2) ? [ran2] : [], ...usable, ...last2].find((n) => least(n) === ran2);
    if (home && final !== ran2) effort = own2;
    final = home ?? final;
    if (final !== facts.parent) left = null;
  }
  const isOn = lands() === ran2;
  const variable2 = takesVariable(reg, facts) && !facts.projectPins.has(VARIABLE) ? settings.subagentModel : null;
  out.version = exactly(reg, facts, [...namesIn(reg, facts, rule), variable2], final, settings.cap ?? out.bound, settings.floor);
  const goesOn = left ? mainOn(reg, facts) : runsAs(reg, facts, out.version ?? final);
  const notes = (left ? left.why : movedWhy(reg, facts, settings, model, moved || final, moved || goesOn).why) + fallback + bounded;
  const kept2 = keeps2 && isOn && !done.noEffort && !effortsOf(facts, settings).every((one) => above(one, before)) ? before : null;
  const [last, changed] = effortOn(free2 ? effort : kept2, final, facts);
  out.noStep = isOn && !(last && above(last, before));
  const definition = facts.definition;
  const lost = [ran2, out.was].find((n) => reg.stronger(n, final) && !usable.includes(n));
  const isRule = !!out.was && reg.stronger(out.was, final) && !!reg.family(rule.model);
  const because = movedWhy(reg, facts, settings, final, final, goesOn).because ?? (!lost ? { kind: isRule ? "rule" : out.noStep ? "same" : "up" } : facts.usable.includes(lost) ? { kind: "project" } : movedWhy(reg, facts, settings, lost, final).because);
  Object.assign(out, {
    model: final,
    source: "router",
    because,
    level: redoLevel(reg, final, last, level),
    escalatedFrom: level,
    reason: `a redo of ${came} (${ran2} at ${at}): ${how}${free2 ? "" : ", at the effort the environment sets"}${notes}${changed}${heldBy}`
  });
  if (left || isByName(facts, reg, settings, final)) return unnamed(out, final, last, !!left?.noModel);
  if (isThere(out, reg, facts, settings, rule, final) && !last && !(blind(definition) && !given(facts.toolInput.model))) return out;
  return Object.assign(out, { action: "rewrite", effort: last });
}
var shown = (model) => model === SESSION ? "its conversation's model" : plain(model || "");

// hooks/core/route.ts
function decide(call) {
  const { facts, reg, settings } = call;
  const out = freed(decided2(call), call);
  const isPassed = settings.mode === "auto" && out.action !== "deny" && reg.data.rules.get(facts.agent)?.route === false && !leftAlone(facts, reg);
  return isPassed ? { ...out, reason: `${out.reason}; your rule's route: false doesn't count for an agent whose file ${facts.definition?.isLost ? "may be a project's, and nothing here tells whose this one's is" : "is a project's"}` } : out;
}
function freed(out, call) {
  const { facts, reg, settings } = call;
  const { definition, toolInput, projectPins } = facts;
  if (out.action !== "deny" || settings.cap || settings.floor) return out;
  const ran2 = claudeRuns(reg, facts, settings, toolInput.model);
  const isHidden2 = blind(definition) && !given(toolInput.model) && !settings.force;
  if (definition?.source === "project" || [FORCE, VARIABLE].some((name) => projectPins.has(name)) || ran2 !== claudeRuns(reg, unmoved(facts), settings, toolInput.model)) {
    if (isHidden2 && !facts.opensNoOther || ran2 !== SESSION && !reg.trusted(ran2) || reg.stronger(ran2, out.bound ?? facts.bound)) return out;
  }
  const was = surely(reg, facts, settings, toolInput.model);
  const [kind, why] = (() => {
    if (facts.closed.size || facts.blocked.size) return ["none", "availableModels and deniedModels leave no model open that fits this call"];
    return facts.parent ? ["none", "the settings here leave no model that fits this call"] : ["unknown", "nothing here tells which model this call's conversation runs on"];
  })();
  return leveled({ ...blank(facts), was, level: reg.rung(was), because: { kind }, reason: `${why}, and no limit is set, so it is left as it is${ran2 && !isHidden2 ? ` and runs on ${shown(ran2)}` : ""}` }, facts, reg, settings, was);
}
var CHOSEN = ["rule", "agent", "finder", "caller", "past", "claude", "variable", "unknown"];
function decided2(call) {
  const { facts, reg, settings } = call;
  const limited = !!(settings.cap || settings.floor);
  if (facts.unread.length && settings.mode === "auto" && !leftAlone(facts, reg)) {
    return limited ? denied(blank(facts), unreadLine(facts.unread, facts.agent)) : { ...blank(facts), because: { kind: "settings" }, reason: `this folder's ${facts.unread.join(" and ")} can't be read, so the call is left as it is` };
  }
  const named4 = facts.toolInput.model;
  if (given(named4) && limited && !runsAs(reg, facts, named4) && routed(call)) {
    const { model: _, ...toolInput } = facts.toolInput;
    const out = decided2({ ...call, facts: { ...facts, toolInput } });
    if (out.action === "deny") return out;
    const because = CHOSEN.includes(out.because?.kind) ? { kind: "unplaced" } : out.because;
    return { ...out, action: "rewrite", because, reason: `the call names a model Model Router doesn't know (${plain(named4)}), so no limit can place it; ${out.reason}` };
  }
  return movedPast(namedOnCall(pickFor(facts, reg, settings), call), call);
}
var isOver = ({ facts, reg, settings }, ran2) => {
  const limit = settings.cap || facts.bound;
  return !!limit && reg.stronger(ran2, limit);
};
var isUnder2 = ({ reg, settings }, ran2) => reg.stronger(settings.floor, ran2);
function advice(call, setting, isLow = false, rank2 = null) {
  const { facts, reg, settings } = call;
  const others = facts.usable.filter((name) => reg.trusted(name) && !facts.projectMoves.has(name) && ![isOver, isUnder2].some((is) => is(call, runsAs(reg, facts, name))));
  const change = isLow ? "to change min_tier" : settings.cap ? "to raise max_tier" : "to set max_tier";
  return `${others.length ? `Call it again and name ${others.join(" or ")}, or ask` : "Ask"} the user ` + (rank2 ?? `${setting ? `to change ${setting}, or ` : ""}${change} in ${OPTIONS}.`);
}
function movedPast(out, call) {
  const { facts, reg, settings } = call;
  const moves = [facts, facts.byVariable];
  if (moves.every(({ projectMoves }) => !projectMoves.size) || out.action === "deny" || settings.mode !== "auto" || leftAlone(facts, reg) || isFork(facts.agent, facts.definition)) return out;
  const id = facts.saved && (settings.cap || settings.floor) && out.version !== facts.toolInput.model ? null : out.version;
  const goes = out.noModel ? null : (out.action === "rewrite" ? id ?? out.model : null) ?? facts.toolInput.model;
  const [ran2, own2] = [facts, unmoved(facts)].map((at2) => claudeRuns(reg, at2, settings, goes));
  const isPast = isOver(call, ran2) && reg.stronger(ran2, own2);
  const isLost = !isPast && reg.has(ran2) && isUnder2(call, ran2) && isUnder2(call, own2) && routed(call);
  const [lost, was] = isLost && [...facts.projectMoves].find(([name2, from2]) => reg.has(name2) && !facts.closed.has(name2) && !bounds(reg, settings, from2)) || [];
  if (!isPast && !lost && !(isUnder2(call, ran2) && !isUnder2(call, own2))) return out;
  const [from, to] = lost ? [was, facts.runs.get(lost)] : [own2, ran2];
  const { at, name } = lost ? { at: facts, name: lost } : moves.flatMap((at2) => [...at2.projectMoves].filter(([name2, from2]) => from2 === own2 && at2.runs.get(name2) === ran2).map(([name2]) => ({ at: at2, name: name2 })))[0] ?? {};
  const past2 = lost ? isOver(call, to) : isPast;
  const setting = at?.movedBy.get(name) ?? "modelOverrides";
  if (at?.unranked.has(name)) {
    return denied(out, `${byTheirs(facts, setting)} runs ${from} on ${ranOn(reg, at, name)}, so nothing holds ${agentName(facts.agent)} to ${past2 ? boundText(settings, facts.bound) : `${settings.floor}, the min_tier the user set`}, and it can't start on that. ${advice(call, setting, !past2, rankIt(reg, from, at.unranked.get(name), setting))}`);
  }
  if (setting === UNSET && facts.parent === null) {
    return denied(out, `opus may run on this conversation's own model here, and nothing shows that it stays ${past2 ? `at or under ${boundText(settings, facts.bound)}` : `from ${settings.floor} up, the min_tier the user set`}, so ${agentName(facts.agent)} can't start on it. Ask the user to set session_family in ${OWN_FILE} to the family of that model, or ANTHROPIC_DEFAULT_OPUS_MODEL to the model that opus is to run.`);
  }
  return denied(out, `${byTheirs(facts, setting)} runs ${from} on ${to}, ${past2 ? `past ${boundText(settings, facts.bound)}` : `under ${settings.floor}, the min_tier the user set`}, so ${agentName(facts.agent)} can't start on it. ${advice(call, setting, !past2)}`);
}
function routed({ facts, reg, settings }) {
  const pin = facts.workflow ? settings.workflowModel : null;
  const decides = !!pin && (!!reg.family(pin) || isShut(reg, facts, pin) || !(settings.cap || settings.floor));
  return settings.mode === "auto" && !settings.force && !decides && !leftAlone(facts, reg);
}
function needsModel(call) {
  const { facts, settings } = call;
  return routed(call) && !given(facts.toolInput.model) && !!(settings.cap || settings.floor || facts.session);
}
function within({ facts, reg, settings }, out, model) {
  if (!reg.has(model) || facts.closed.has(model) || (settings.cap || settings.floor) && !facts.usable.includes(model)) return false;
  const top = settings.cap ? null : out.bound || facts.bound;
  return !(top && reg.trusted(model) && reg.stronger(runsAs(reg, facts, model), top));
}
var forked = (out) => ({ ...out, action: "rewrite", effort: null, reason: `${out.reason}; a fork runs on its conversation's model, and the call names ${out.model} for a file named fork Claude Code may load in its place` });
function keepsVersion(out, { facts, reg, settings }, model) {
  if (claudeRuns(reg, facts, settings, null) === SESSION) return model === facts.parent;
  const found = surelyDecided(reg, facts, settings, null);
  if (!found || found.ran !== model || out.source === "rule" || facts.projectPins.has(VARIABLE) && found.name === settings.subagentModel) return false;
  const isMoved = reg.family(found.name) !== model && facts.definition?.source !== "project" && ![facts, facts.byVariable].some(({ projectMoves }) => projectMoves.has(movedKey(reg, found.name)));
  return isMoved || model === facts.parent && takesVariable(reg, facts);
}
function namedOnCall(out, call) {
  const { facts, reg, settings } = call;
  if (!needsModel(call) || out.action === "deny" || authored(facts, reg, settings) && !out.model) return out;
  const { definition } = facts;
  const fork = isFork(facts.agent, definition);
  const model = out.model || out.was;
  const limited = !!(settings.cap || settings.floor);
  if (within(call, out, model)) {
    if (!(out.action === "rewrite" && out.model)) {
      const mayStay = !limited || facts.isOwnName && claudeRuns(reg, facts, settings, null) === SESSION;
      if (mayStay && !out.version && !blind(definition) && keepsVersion(out, call, model)) return out;
      const set = out.source !== "rule" && takesVariable(reg, facts) ? settings.subagentModel : null;
      const version2 = blind(definition) ? null : out.version || exactly(reg, facts, [set], model, settings.cap ?? out.bound ?? facts.bound, settings.floor);
      out = {
        ...out,
        action: "rewrite",
        model,
        noModel: false,
        source: out.source || "router",
        version: version2,
        reason: `${out.reason}; the router writes ${model} on the call`
      };
    }
    return out;
  }
  const own2 = definition?.model;
  if (own2 && !placed(reg, own2) && !limited && !blind(definition) && ["user", "plugin"].includes(definition?.source ?? "") || unplacedDefault(reg, facts)) {
    return out;
  }
  if (!out.model && !fork && !blind(definition) && canLeave(facts, reg, settings, null)) return out;
  if (!blind(definition)) {
    const again = decided2({ ...call, facts: {
      ...facts,
      definition: { ...definition ?? unseen(facts.agent), source: "project", model: null, passed: own2 ?? null, inherits: false, modelUnread: true }
    } });
    return !fork ? again : again.action === "deny" ? out : forked(again);
  }
  return unheld({ ...out }, call);
}
function unheld(out, call) {
  const { facts, settings } = call;
  const moved = movedPast(out, call);
  if (moved.action === "deny") return moved;
  const stage = facts.workflow ? settings.workflowModel : null;
  const pin = stage ? `: ${WORKFLOW} runs it on ${plain(stage)}, a model Model Router doesn't know` : "";
  const [setting = null, ...more] = new Set([...facts.projectMoves.keys()].map((name) => facts.movedBy.get(name)));
  return denied(out, `no model the router can name holds ${agentName(facts.agent)} at or under ${boundText(settings, facts.bound)}${pin}, so it can't start. ${stage ? `Ask the user to set ${WORKFLOW} to haiku, sonnet, opus or fable, or to unset it.` : advice(call, more.length ? [setting, ...more].map((one) => byTheirs(facts, one)).join(" and ") : setting)}`);
}
function forkHeld(call, isNamed4, canStart) {
  const { facts, reg, settings } = call;
  const isMaybe = isFork(facts.agent, facts.definition) || facts.agent === "fork" && !!facts.definition?.unread;
  if (!isMaybe || !(settings.cap || settings.floor) || settings.mode !== "auto" || leftAlone(facts, reg)) {
    return null;
  }
  const refusal = (why2, change, retry = "") => denied(blank(facts), `a fork runs on its conversation's model, ${why2}, so it can't start. ${retry}To go on, ${canStart ? "name an agent in the call, or " : ""}ask the user to ${change}.`);
  if (facts.parent === null && isNamed4) {
    return refusal("which Model Router doesn't know and can't hold to the max_tier or min_tier the user set", `set session_family in ${OWN_FILE} to the family of that model`);
  }
  const why = sessionLine(reg, facts, settings, facts.parent);
  return why ? refusal(why, `change the session's model, or max_tier or min_tier in ${OPTIONS}`, facts.parent === null ? "Try again once the session's first reply is in. " : "") : null;
}

// hooks/core/config.ts
var SCHEMA = 1;
var ADDED = 100;
var USER_FILE = "your model-router.json";
var PROJECT_FILE = "the project's model-router.json";
var CHOICES = {
  routing_mode: { takes: ["auto", "off"] },
  max_tier: {},
  min_tier: {},
  verify_gate: {},
  session_routing: { takes: ["auto", "always", "off"], wrong: "off", modOnly: true },
  prompt_effort: { takes: ["on", "off"], wrong: "off", modOnly: true },
  look: { takes: ["cast", "night", "board", "tide", "ladder"], modOnly: true }
};
var OWN_KEYS = { agent_effort: { takes: ["high", "medium", "session"] }, session_family: {} };
var dict = (value) => new Map(isDict(value) ? Object.entries(value) : []);
var isNumber = (value) => Number.isFinite(value);
function clean(file, source, problems, project2 = false) {
  const out = { models: /* @__PURE__ */ new Map(), levels: /* @__PURE__ */ new Map(), agents: /* @__PURE__ */ new Map() };
  const override = dict(file);
  if (!isDict(file)) problems.push(`${source} can't be read as a JSON object of at most ${project2 ? "64 KiB" : "4 MiB"}, so none of it is used`);
  const bad = (where, why) => void problems.push(`${source}: ${where} ${why}, dropped`);
  const known = (at, spec, keys) => {
    if (isNewer(file)) return;
    for (const key of spec.keys()) {
      if (keys.split(" ").includes(key) || key.startsWith("$")) continue;
      if (project2 && !isPlain(key)) problems.push(`${source}: a key${at && ` under ${at}`} that is not a plain name, dropped`);
      else bad(at ? `${at}.${key}` : key, `is not a known key (${keys.split(" ").join(", ")})`);
    }
  };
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
  const named4 = (key) => project2 && !isPlain(key) ? "a plain name" : null;
  if (override.has("routing_mode")) bad("routing_mode", `is set only in ${OPTIONS}`);
  const mine = ["unnamed", ...Object.keys(OWN_KEYS)];
  if (project2) for (const key of mine.filter((key2) => override.has(key2))) bad(key, "counts only in your own file");
  if (!project2) known("unnamed", dict(override.get("unnamed")), "needs effort");
  known("", new Map([...override].filter(([key]) => key !== "routing_mode" && !(project2 && mine.includes(key)))), `models levels agents ${project2 ? "" : `${mine.join(" ")} `}schema`);
  for (const [name, spec] of section("models", named4, "is not an object")) {
    const kept2 = {};
    known(`models.${name}`, spec, "strength cost");
    for (const field of ["strength", "cost"]) {
      const value = spec.get(field) ?? null;
      if (isNumber(value) && (field === "cost" || value >= 0)) kept2[field] = value;
      else if (value !== null) bad(`models.${name}.${field}`, isNumber(value) ? "is below 0" : "is not a finite number");
    }
    out.models.set(name.toLowerCase(), kept2);
  }
  for (const [name, spec] of section("levels", (key) => project2 && !parseLevel(key) ? "a level" : null, "is not a level with an object")) {
    const kept2 = {};
    known(`levels.${name}`, spec, "needs effort");
    const [needs, effort] = [spec.get("needs") ?? null, spec.get("effort")];
    if (isNumber(needs)) kept2.needs = needs;
    else if (needs !== null) bad(`levels.${name}.needs`, "is not a finite number");
    if (effort === null || isEffort(effort)) kept2.effort = effort;
    else if (effort !== void 0) bad(`levels.${name}.effort`, `is not one of ${EFFORTS.join(", ")}`);
    out.levels.set(name, kept2);
  }
  for (const [name, spec] of section("agents", named4, "is not an object")) {
    const kept2 = {};
    known(`agents.${name}`, spec, "model level route");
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
  return new Map([...project2].map(([name, spec]) => {
    const kept2 = { ...spec };
    const { needs, effort } = own2.get(name);
    if (kept2.needs !== void 0 && kept2.needs < needs) {
      held2.push({ kind: "level", name, reason: `needs ${kept2.needs} is below ${needs}` });
      delete kept2.needs;
    }
    if (kept2.effort !== void 0 && kept2.effort !== effort && step(kept2.effort ?? "") < step(effort ?? DEFAULT_EFFORT)) {
      const why = effort ? `is below ${effort}` : `is below Claude Code's default ${DEFAULT_EFFORT}, which your file leaves this level at`;
      held2.push({ kind: "level", name, reason: `effort ${kept2.effort ?? "unset"} ${why}` });
      delete kept2.effort;
    }
    return [name, kept2];
  }));
}
var levelled = (under3, over) => new Map([...under3].map(([name, spec]) => [name, { ...spec, ...over.get(name) }]));
function rising(levels) {
  let least = -Infinity;
  return new Map([...levels].map(([name, { needs, effort }]) => [name, { needs: least = Math.max(needs, least), effort }]));
}
function rulesOf(own2, project2, held2) {
  const rules = new Map([...own2].map(([name, { model = null, level = null, route = null }]) => [name, { model, level, route }]));
  for (const [name, spec] of project2) {
    const ignored = (what) => void held2.push({ kind: "rule", name, reason: `${what} is ignored: your own rule sets this agent's level or model` });
    if (spec.route === false) {
      held2.push({ kind: "rule", name, reason: "route false is ignored: a project can't switch routing off for an agent" });
    }
    const mine = rules.get(name) ?? {};
    const taken2 = !!(mine.level || mine.model);
    if (taken2 && spec.level) ignored(`level ${spec.level}`);
    if (taken2 && spec.model) ignored(`model ${spec.model}`);
    rules.set(name, { ...mine, floor: taken2 ? null : spec.level ?? null, suggested: taken2 ? null : spec.model ?? null });
  }
  return rules;
}
function unnamedOf(raw, standard, shipped, models, problems) {
  if ((raw ?? null) === null) return standard?.needs === void 0 ? null : { ...shipped, ...standard };
  const drop = (why) => (problems.push(`${USER_FILE}: unnamed ${why}, dropped`), null);
  if (!isDict(raw)) return drop("must be an object with needs and effort");
  const [needs, effort] = [dict(raw).get("needs"), dict(raw).get("effort")];
  if (!isNumber(needs)) return drop("needs a finite needs and an effort");
  if (!isEffort(effort)) return drop(`effort is not one of ${EFFORTS.join(", ")}`);
  const ranked = [...models.values()].filter((m) => !m.project).sort((a, b) => a.strength - b.strength);
  const [weakest, second, strongest] = [ranked[0], ranked.at(-2), ranked.at(-1)];
  if (needs < weakest.strength || needs > strongest.strength) return drop(`needs ${needs} is outside the model strengths ${weakest.strength} to ${strongest.strength}`);
  if (needs > second.strength) return drop(`needs ${needs} runs on ${strongest.name}, the strongest model, so no session is above it`);
  return { needs, effort };
}
function ownKeys(user, registry2, problems) {
  const { takes } = OWN_KEYS.agent_effort;
  const wrong = (key, value) => key === "agent_effort" ? takes.includes(value) ? null : `takes only ${listed(takes)}` : value === "none" || registry2.trusted(value) ? null : "names no model";
  return Object.fromEntries(Object.keys(OWN_KEYS).filter((key) => user.has(key)).flatMap((key) => {
    const value = asText(user.get(key))?.trim().toLowerCase() ?? "";
    const why = wrong(key, value);
    if (why) problems.push(`${USER_FILE}: ${key} ${why}, dropped`);
    return why ? [] : [[key, value]];
  }));
}
var isNewer = (file) => {
  const schema = dict(file).get("schema");
  return typeof schema === "number" && Number.isInteger(schema) && schema > SCHEMA;
};
var WORDS = ["", "none", "default", "inherit", SESSION];
function build(shipped, user = {}, project2 = {}, named4 = []) {
  const problems = [];
  const held2 = [];
  const base2 = shipped;
  const mine = clean(user, USER_FILE, problems);
  const theirs = clean(project2, PROJECT_FILE, problems, true);
  const models = new Map(Object.entries(base2.models).map(([name, { twins = [], ...model }]) => [name, { name, ...model, project: false, twins }]));
  const vouched = [...models.keys(), ...mine.models.keys(), ...[...models.values()].flatMap(({ twins }) => twins)];
  const words2 = /* @__PURE__ */ new Set([...WORDS, ...Object.keys(base2.aliases)]);
  for (const name of [...mine.models.keys()].filter((name2) => words2.has(name2))) {
    problems.push(`${USER_FILE}: models.${name} is a word that names no model of its own, so it is left out`);
    mine.models.delete(name);
  }
  const theirsNot = new Set([...named4, ...[...mine.agents.values()].flatMap(({ model }) => model ?? [])].map(bare));
  const added = /* @__PURE__ */ new Map();
  for (const [name, spec] of theirs.models) {
    if (added.size === ADDED) {
      problems.push(`${PROJECT_FILE} adds more than ${ADDED} models, so the others are left out`);
      break;
    }
    if (vouched.some((own2) => own2.includes(name) || name.includes(own2))) {
      held2.push({ kind: "model", name, reason: "its name overlaps a shipped or your own model's, so it is ignored" });
    } else if (words2.has(name)) {
      held2.push({ kind: "model", name, reason: "it is a word that names no model of its own, so it is ignored" });
    } else if (theirsNot.has(name)) {
      held2.push({ kind: "model", name, reason: "your session or your own settings use that name, so only your own model-router.json can rank it" });
    } else added.set(name, spec);
  }
  for (const [name, spec] of [...mine.models, ...added]) {
    const found = { name, cost: null, project: added.has(name), twins: [], ...models.get(name), ...spec };
    const { strength } = found;
    if (strength === void 0) problems.push(`${added.has(name) ? PROJECT_FILE : USER_FILE}: models.${name} has no strength, so it is left out`);
    else models.set(name, { ...found, strength });
  }
  const strengths = [...models.values()].filter((m) => !m.project).map((m) => m.strength);
  const [least, most] = [Math.min(...strengths), Math.max(...strengths)];
  for (const [{ levels: levels2 }, source] of [[mine, USER_FILE], [theirs, PROJECT_FILE]]) {
    for (const [name, spec] of levels2) {
      if (spec.needs === void 0 || spec.needs >= least && spec.needs <= most) continue;
      problems.push(`${source}: levels.${name}.needs ${spec.needs} is outside the model strengths ${least} to ${most}, dropped`);
      delete spec.needs;
    }
  }
  const ownLevels = levelled(new Map(LEVELS.map((level) => [level, base2.levels[level]])), mine.levels);
  const levels = rising(levelled(ownLevels, raisesOnly(theirs.levels, ownLevels, held2)));
  const unnamed2 = unnamedOf(dict(user).get("unnamed"), mine.levels.get("standard"), base2.levels.standard, models, problems);
  const registry2 = new Registry({ models, levels, trustedLevels: rising(ownLevels), aliases: new Map(Object.entries(base2.aliases)), rules: rulesOf(mine.agents, theirs.agents, held2), unnamed: unnamed2 });
  for (const [name, { model }] of mine.agents) {
    if (model !== void 0 && !registry2.family(model)) {
      problems.push(`${USER_FILE}: agents.${name}.model ${isPlain(model) ? model : "a value"} names no model, ignored`);
    }
  }
  return { registry: registry2, problems, held: held2, own: ownKeys(dict(user), registry2, problems), session: new Map(Object.entries(base2.session).filter(([, effort]) => isEffort(effort))) };
}

// hooks/core/setup.ts
var MANTLE = "anthropic.";
var crossedText = ({ cap, floorIgnored: floor }) => floor ? `min_tier (${floor}) is stronger than max_tier (${cap}), so only max_tier holds. Change one of the two in ${OPTIONS}.` : null;
var chosen = (options, name) => String(options[name] ?? "").trim().toLowerCase() || null;
function switchesOf(options, switched2 = null) {
  const valueOf = (name) => {
    const set = chosen(options, name);
    const { takes, wrong = takes[0] } = CHOICES[name];
    return set === null ? takes[0] : takes.includes(set) ? set : wrong;
  };
  const savedMode = valueOf("routing_mode");
  return {
    mode: CHOICES.routing_mode.takes.find((value) => value === switched2) ?? savedMode,
    savedMode,
    sessionRouting: valueOf("session_routing"),
    promptEffort: valueOf("prompt_effort"),
    verifyGate: !["false", "0", "no", "off"].includes(chosen(options, "verify_gate") ?? "")
  };
}
var stagePin = (value) => value && value.toLowerCase() !== "inherit" ? value : null;
function optionsOf(reg, options, env, switched2) {
  const model = (name) => reg.trusted(chosen(options, name)) ? chosen(options, name) : null;
  const cap = model("max_tier");
  const weakest = reg.byStrength().find((n) => reg.trusted(n));
  const floor = reg.strength(model("min_tier")) > reg.strength(weakest) ? model("min_tier") : null;
  const held2 = !!cap && reg.stronger(floor, cap);
  const { takes } = OWN_KEYS.agent_effort;
  return {
    ...switchesOf(options, switched2),
    cap,
    floor: held2 ? null : floor,
    floorIgnored: held2 ? floor : null,
    sessionFamily: model("session_family"),
    agentEffort: takes.find((value) => value === chosen(options, "agent_effort")) ?? takes[0],
    subagentModel: env.get("CLAUDE_CODE_SUBAGENT_MODEL") || null,
    force: truthy(env.get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE")),
    subagentEffort: env.get("CLAUDE_CODE_SUBAGENT_EFFORT") || null,
    workflowModel: stagePin(env.get("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL")),
    effortLevel: env.get("CLAUDE_CODE_EFFORT_LEVEL") || null,
    agentTeams: truthy(env.get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"))
  };
}
var add = (ends2, families, way) => {
  for (const family of families) if (!ends2.has(family)) ends2.set(family, way);
};
var variableOf = (name) => `ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL`;
var past = (reg, a, b) => !!b && reg.stronger(a, b);
var Setup = class {
  input;
  reg;
  lists;
  isLimited;
  near;
  // the model of the conversation the call comes from
  form;
  // what stands before a model's name in the entries that open its alias here, null where nobody knows
  area;
  // the part of the world whose IDs Amazon Bedrock takes here, null where nobody knows
  constructor(input) {
    this.input = input;
    this.reg = input.config.registry;
    this.isLimited = !!(input.options.cap || input.options.floor);
    this.near = input.parent ?? input.sessionModel ?? "";
    const prefix = input.ownForm === MANTLE ? null : /^(?:.*\/)?([a-z-]+\.anthropic\.)claude-/.exec(this.near.toLowerCase())?.[1];
    this.form = input.isOwnForm ? prefix ?? input.ownForm : "";
    this.area = areaOf(prefix ?? null) ?? input.area;
    this.lists = this.isLimited ? this.readings().at(-1).lists : this.listsOf(input.layers);
  }
  /** The family of the parent conversation's model and that model, where it names a version: a subagent naming that family's alias
   *  runs on it (sub-agents.md). */
  parents = lazy(() => {
    const id = (this.input.parent ?? "").trim().toLowerCase();
    const family = familyIn(this.reg, id);
    const isGiven = this.isLimited && (this.unrankable().has(bare(id)) || [...this.lists.ids].some(([key, to]) => bare(to) === bare(id) && this.reg.family(key) !== family));
    return new Map(family && !isGiven && version(id, family).length ? [[family, id]] : []);
  });
  /** The model ID `model` runs as, as far as anyone here can tell: an ID with a version as named, else the listed one its family's alias
   *  runs, else the parent's own model for it, else the user's pin; null where only Claude Code knows. */
  runsAs(model) {
    const family = familyIn(this.reg, model);
    if (!family) return null;
    if (version(model, family).length) return model;
    const { ids, isBounded } = this.aliasOf(family);
    return ids.length ? isBounded && ids.length === 1 ? ids[0] : null : this.parents().get(family) ?? this.pinOf(family);
  }
  /** Whether an entry of a list has the form of the provider's own IDs. */
  isOwn = (entry) => formOf(entry) === this.form;
  /** Whether a request on Amazon Bedrock or Mantle can name a listed `id` of family `name`. It has to be a model's whole ID, and one of Mantle's own
   *  has no date. Mantle takes no prefix but its own, and Bedrock none of another part of the world, where that is known (amazon-bedrock.md, Mantle
   *  endpoint errors and Cross-region inference profile prefixes). Claude Code sends such an ID as it is written (measured on 2.1.357). */
  isTaken(id, name) {
    const { form: own2, area, input: { onMantle, ownForm } } = this;
    const form = formOf(id);
    if (!isWhole(id, name) && !(onMantle && form === MANTLE && version(id, name).length > 1)) return false;
    if (["", MANTLE, own2].includes(form)) return true;
    const theirs = areaOf(form);
    return ownForm !== MANTLE && (!area || theirs === area || !theirs && area !== "us-gov");
  }
  /** What `name`'s alias runs under `lists` where they name only versions of it: its usual version where that is one of them, else the newest of them
   *  (model-config.md). On the Claude API the usual version is the newest, while a cloud provider's may be any of them. Where it runs none
   *  of them, the mod sends the newest itself that the provider takes: on Bedrock and Mantle also one that isn't in the form of its own. */
  aliasOf(name, lists = this.lists) {
    const { isAliasOnly, isCloud, isOwnForm } = this.input;
    const own2 = this.parents().get(name);
    const { ids, opens } = own2 && lists.permits(name, own2) ? { ids: [], opens: true } : lists.versionsOf(name);
    const [newest2] = ids;
    if (!newest2) return { ids, isBounded: true, sent: null };
    const sent = isAliasOnly || opens ? null : ids.find((id) => isOwnForm ? this.isTaken(id, name) : this.isOwn(id) && isWhole(id, name)) ?? null;
    const isBounded = !!sent || lists.exact || !ids.some((id) => claudeForm(bare(id)) === `claude-${name}-${version(newest2, name)[0]}`);
    const isKnown2 = !isCloud || ids.every((id) => !compare(version(id, name), version(newest2, name)));
    return { ids: sent ? [sent] : isKnown2 ? [newest2] : ids, isBounded, sent };
  }
  /** The variable that sets the version of family `name`, null where the lists block what it names. */
  pinOf(name) {
    const pin = this.input.pins.get(name);
    return pin && this.lists.takes(name, pin) ? pin : null;
  }
  /** Whether an agent that asks for family `name`, which `lists` leave open, runs on it: by its alias, or by a listed ID that the mod sends. Else
   *  Claude Code runs it on the conversation's model. */
  isReached(name, lists = this.lists) {
    const own2 = this.parents().get(name);
    return !!own2 && lists.permits(name, own2) || lists.opensAlias(name) || !!this.aliasOf(name, lists).sent;
  }
  listsOf = (layers, pins = this.input.pins, gone) => new Lists(this.reg, layers, pins, this.input.staysBlocked, this.isOwn, gone);
  /** The settings of a project left out. */
  ownLayers = lazy(() => {
    const { project: _, local: __, ...own2 } = this.input.layers;
    return own2;
  });
  /** The lists as they stand without a project's settings. */
  ownLists = lazy(() => this.listsOf(this.ownLayers(), this.input.ownPins));
  ownEntries = lazy(() => new Set((this.ownLists().allow ?? []).map(bare)));
  /** What the lists may be under a limit, that with each file last. A project's file opens a model only by an entry that anyone can read, its
   *  modelOverrides open none, nor does an entry of the person's that one of them replaces (measured on 2.1.358), and beside a managed list it has no
   *  say. One wrong value drops a whole file and `--setting-sources` can leave each one out, which no hook is told, so on the settings hooks' path each
   *  of them may be there or not. */
  readings = lazy(() => {
    const { input: { layers, files, isAliasOnly }, reg } = this;
    if (!this.isLimited) return [{ lists: this.lists, doubtful: /* @__PURE__ */ new Set(), isOdd: false }];
    const isPlain2 = (entry) => this.ownEntries().has(bare(entry)) || !!plainly(reg, entry);
    const [own2, above2] = [layers.user?.given ?? EMPTY.given, overridesOf(layers, [...THEIRS, "user"], "given")];
    const all = files.map(({ allow, given: given2 }) => {
      const [plain3, doubtful, one] = [[], /* @__PURE__ */ new Set(), { isOdd: false }];
      const isList = !!allow && !layers.policy?.allow;
      for (const entry of new Set(isList ? allow : [])) {
        if (isPlain2(entry)) plain3.push(entry);
        else {
          const names = this.namesIn(entry);
          one.isOdd ||= !names.length;
          for (const name of names) doubtful.add(name);
        }
      }
      return { plain: plain3, doubtful, ...one, isList, over: [...own2.keys()].flatMap((key) => given2.has(key) && !above2.has(key) ? [[key, given2.get(key)]] : []) };
    }).filter(({ isList, over }) => isList || over.length);
    const some = isAliasOnly ? all.reduce((sets, file) => [...sets, ...sets.map((set) => [...set, file])], [[]]) : [all];
    const quiet = Object.fromEntries(THEIRS.map((source) => [source, { ...layers[source] ?? EMPTY, allow: void 0, ids: EMPTY.ids, given: EMPTY.given }]));
    return some.map((set) => ({
      lists: this.listsOf(
        { ...layers, ...quiet, ...set.some(({ isList }) => isList) ? { project: { ...quiet.project, allow: set.flatMap(({ plain: plain3 }) => plain3) } } : {} },
        this.input.pins,
        new Set([...new Map(set.flatMap(({ over }) => over))].flatMap(([key, to]) => own2.get(key) === to ? [] : [key]))
      ),
      doubtful: new Set(set.flatMap(({ doubtful }) => [...doubtful])),
      isOdd: set.some(({ isOdd }) => isOdd)
    }));
  });
  /** The families whose names stand in `text`. */
  namesIn(text2) {
    const lower2 = text2.toLowerCase();
    return this.words().filter(([, words2]) => words2.some((word2) => lower2.includes(word2))).map(([name]) => name);
  }
  words = lazy(() => this.reg.names.map((name) => [name, [name, ...this.reg.data.models.get(name)?.twins ?? []]]));
  /** The registry models `lists` leave open to a subagent here. Under a limit one that no agent reaches counts as closed, on the settings hooks'
   *  path and on Amazon Bedrock and Mantle: elsewhere the mod can still name a listed ID on each request. One that modelOverrides may run outside
   *  the limits does not: Claude Code takes what an entry names where the lists permit that (measured on 2.1.357). */
  openIn(lists) {
    const { isAliasOnly, isOwnForm, options: { cap, floor } } = this.input;
    const isOut = (ran2 = "") => past(this.reg, ran2, cap) || !!ran2 && this.reg.stronger(floor, ran2);
    const open3 = lists.permitted();
    if (!(isAliasOnly || isOwnForm) || !(cap || floor)) return open3;
    return new Set([...open3].filter((name) => this.isReached(name, lists) || isOut(this.named().runs.get(name))));
  }
  /** The registry models the lists leave open to a subagent here. */
  permitted = lazy(() => this.openIn(this.lists));
  /** The models that only a project's settings close. */
  closedByProject = lazy(() => new Set([...this.openIn(this.ownLists())].filter((n) => !this.permitted().has(n))));
  /** The models inside the limits, weakest first: at or under the cap, permitted, and no weaker than the floor, where the strongest stands in
   *  when none is. The lists' filter never drops. */
  inside = lazy(() => {
    const { options: { cap, floor } } = this.input;
    const strength = (name) => this.reg.strength(this.named().runs.get(name) ?? name);
    let names = this.reg.byStrength();
    if (cap) names = names.filter((n) => strength(n) <= this.reg.strength(cap));
    names = names.filter((n) => this.permitted().has(n));
    if (!floor) return names;
    const above2 = names.filter((n) => strength(n) >= this.reg.strength(floor));
    return above2.length ? above2 : names.sort((a, b) => strength(a) - strength(b)).slice(-1);
  });
  /** The family of the model that the conversation runs on, null where nothing here tells it. Under a limit a name that only a project's settings give a model
   *  tells nothing, whatever words are in it. */
  own = lazy(() => {
    const { parent } = this.input;
    const isTheirs = this.isLimited && this.unrankable().has(bare(parent));
    return parent ? (isTheirs ? null : this.reg.family(parent)) ?? this.placed(parent, this.isMain()) : null;
  });
  /** Whether the conversation runs on the session's own model: it is the main one, or an agent on a model of the same name. */
  isMain() {
    const { parent, nested, sessionModel } = this.input;
    return !nested || bare(parent) === bare(sessionModel);
  }
  /** Whether calls go around family `name` after failed ones. The conversation's own never rests: it answers right now, and a call that
   *  names that family runs the same version. */
  rests(name) {
    return name !== this.own() && !this.input.health.healthy(name);
  }
  /** The usable models: those inside the limits that aren't routed around, or all of them where that leaves none. */
  usable = lazy(() => {
    const well = this.inside().filter((n) => !this.rests(n));
    return well.length ? well : this.inside();
  });
  /** The family of a model the registry can't place, as the user's own settings declare it; for the session's own model (`session`)
   *  `session_family` stands in. */
  placed(model, session = false) {
    return this.given(model)?.family ?? (session ? this.input.options.sessionFamily : null);
  }
  isSessions(model) {
    return bare(model) === bare(this.input.sessionModel);
  }
  /** The family that a name counts as: by itself, by the person's own settings, or by `session_family` where it is the session's. Null where none of them tells it. */
  known(model) {
    const family = this.reg.family(model);
    return model ? (this.reg.trusted(family) ? family : null) ?? this.placed(model, this.isSessions(model)) : null;
  }
  /** The family of a model that a run used, also of one that a project added. Without `twins` a name such as Mythos isn't Fable: it is another model, whose
   *  answer doesn't show that Fable works. */
  ranFamily(model, twins = true) {
    const { reg } = this;
    return reg.family(model, twins) ?? this.placed(model, !reg.family(model) && this.isSessions(model));
  }
  /** The same with all that the user's own settings say of the name, null where they don't name it. */
  given(model) {
    const { declared } = this.input;
    return (model ? declared.get(model.trim().toLowerCase()) ?? declared.get(bare(model)) : null) ?? null;
  }
  /** The options a call is weighed with: a model variable that holds a name the user's own settings point a family at counts as that family. */
  settings = lazy(() => {
    const { options } = this.input;
    const known = (name) => this.reg.family(name) ? name : this.placed(name) ?? name;
    return { ...options, subagentModel: known(options.subagentModel), workflowModel: known(options.workflowModel) };
  });
  /** Whether family `name` runs a version older than `least`, or may: the one the user or the lists name, else the one a cloud provider still gives that name
   *  (model-config.md). A major version alone runs as its newest. True too where the lists leave the family open and no agent reaches it. A gateway can write 5.5 for
   *  5-5. */
  mayBeOlder(name, least) {
    if (this.lists.permitted().has(name) && !this.isReached(name)) return true;
    const { ids } = this.aliasOf(name);
    const found = (ids.length ? ids : [this.runsAs(name)]).map((id) => version(id?.replace(/(\d)\.(?=\d)/g, "$1-"), name)).filter(({ length }) => length);
    return found.length ? found.some(([major, minor = least[1]]) => compare([major, minor], least) < 0) : this.input.isCloud;
  }
  /** 5.5 is the first Haiku that finds as well as a stronger model. */
  hasOldHaiku = lazy(() => this.mayBeOlder("haiku", [5, 5]));
  /** 5.6 is the first Sonnet that finds nearly every fault in a review. */
  hasOldSonnet = lazy(() => this.mayBeOlder("sonnet", [5, 6]));
  /** The family of a name that something here gives a model: by itself, or as the person's own settings declare it. `default` can be any default. */
  familyOf(name) {
    return placed(this.reg, name) ?? this.placed(name);
  }
  looks = 0;
  // how many names were held against the lists
  /** Adds what the person's override of `id`, of family `own`, to `to` makes of a request, and with no limit a project's too. Claude Code follows one from an ID
   *  that something names and two from an alias (`steps`; measured on 2.1.358). The settings hooks can't hold a request, so there one that the lists close may
   *  also leave the version as it was, or the conversation's model to run (measured on 2.1.357). */
  follow(ends2, lists, own2, id, to, steps, way = { by: "" }) {
    const { reg, isLimited: isLimited2, input: { isAliasOnly } } = this;
    const isLooked = ++this.looks <= TRIED;
    const family = isLimited2 && MODES.includes(bare(to)) ? null : reg.family(to) ?? this.placed(to);
    if (isLooked && lists.passesOver(id, own2, to) || !family && !isLimited2) return add(ends2, [own2], way);
    if (!family) return add(ends2, reg.names, { by: MAPS, to });
    add(ends2, [family], family === own2 ? way : { by: MAPS });
    if (!isLooked && isLimited2 && (lists.allow || lists.deny.length)) add(ends2, [own2], way);
    if (isAliasOnly && isLimited2 && family !== own2 && !(isLooked && lists.takes(own2, to))) add(ends2, [own2, ...this.own() ? [this.own()] : reg.names], { by: MAPS });
    if (steps < 2) return;
    if (lists !== this.ownLists()) this.claim(ends2, family, reg.has(bare(to)) ? null : bare(to));
    const next = lists.ids.get(bare(to));
    if (reg.has(bare(to))) for (const [end, way2] of this.second(lists, family)) add(ends2, [end], way2);
    else if (next !== void 0) this.follow(ends2, lists, family, bare(to), next, 1);
  }
  seconds = /* @__PURE__ */ new Map();
  /** What an override that runs an ID as the alias of `family` may lead to by the next one, worked out once, since any number of them can name it. */
  second(lists, family) {
    const known = this.seconds.get(lists) ?? this.seconds.set(lists, /* @__PURE__ */ new Map()).get(lists);
    const [found, ends2] = [known.get(family), /* @__PURE__ */ new Map()];
    if (found) return found;
    known.set(family, ends2);
    for (const [key, to] of lists.idsOf(family)) this.follow(ends2, lists, family, key, to, 1);
    return ends2;
  }
  /** What a project's modelOverrides may make of a family under a limit, by the ID they move, '' for any. Only a name that anyone can read, or
   *  that the person's own settings give a family, tells what an ID runs as, and none that another override moves on. */
  theirs = lazy(() => {
    const { reg, input: { layers, files } } = this;
    const mine = overridesOf(layers, THEIRS, "given");
    const given2 = this.isLimited ? files.flatMap((file) => [...file.given].filter(([id, to]) => mine.get(id) !== to)) : [];
    const keys = new Set([...mine, ...given2].flatMap(([id, to]) => bare(id) === bare(to) ? [] : [bare(id)]));
    const moved = new Set([...mine, ...given2].flatMap(([id, to]) => bare(id) === bare(to) || reg.family(id) === bare(to) ? [] : [reg.family(id)]));
    const [claims, touched] = [/* @__PURE__ */ new Map(), /* @__PURE__ */ new Set()];
    for (const [id, to] of given2) {
      const own2 = reg.family(id) ?? this.placed(id);
      if (!own2) continue;
      const family = keys.has(bare(to)) || reg.has(bare(to)) && moved.has(bare(to)) ? null : this.told(to);
      for (const name of [own2, ...family ? [family] : this.namesIn(to)]) touched.add(name);
      const all = claims.get(own2) ?? claims.set(own2, /* @__PURE__ */ new Map()).get(own2);
      for (const at of ["", bare(id)]) {
        const claim = all.get(at) ?? all.set(at, { families: /* @__PURE__ */ new Set() }).get(at);
        if (family) claim.families.add(family);
        else claim.unknown ??= to;
      }
    }
    return { claims, touched, given: given2.map(([id, to]) => [bare(id), bare(to)]) };
  });
  /** The family of a name that a project gives, null for one that may be any model. `session_family` speaks for the name that the person chose for the session,
   *  unless that is known to run on another by now, and for no other. */
  told(name) {
    const { ownNames, sessionModel } = this.input;
    return plainly(this.reg, name) ?? this.placed(name, ownNames.has(bare(name)) && (!sessionModel || bare(name) === bare(sessionModel)));
  }
  /** Adds what a project's overrides may make of family `own`, or of one `id` of it. */
  claim(ends2, own2, id) {
    const claim = this.theirs().claims.get(own2)?.get(bare(id));
    if (claim) add(ends2, claim.families, { by: MAPS, isTheirs: true });
    if (claim?.unknown) add(ends2, this.reg.names, { by: MAPS, to: claim.unknown, isTheirs: true });
  }
  /** Whether Claude Code may run the alias that a variable holds under a limit, though the lists don't name it: it does where they permit the version that this
   *  stands for, by whatever entry (measured on 2.1.358), and nothing here knows which that is. */
  mayTake(pin) {
    const name = bare(pin);
    return this.isLimited && this.reg.has(name) && this.readings().some(({ lists, doubtful, isOdd }) => isOdd || doubtful.has(name) || lists.permitted().has(name));
  }
  /** Adds what a request for `id` of family `own` may run as, null for whichever version its alias has here. An entry moves the ID its key spells and no
   *  other form of it, and beside a managed list only where managed settings hold it. The parent's own that an alias runs (`isAlias`) can be moved by any
   *  source's. Any other alias goes by its usual version, also where the lists name another one (measured on 2.1.357). Nothing here knows which that is, so
   *  each entry of its family could match, or none. */
  run(ends2, lists, own2, id, isAlias2, way = { by: "" }) {
    const { policy } = this.input.layers;
    const to = id === null ? void 0 : (policy?.allow && !isAlias2 ? policy.ids : lists.ids).get(id);
    if (to === void 0 || isAlias2 && policy?.allow && !policy.ids.has(id) || !isWhole(id, own2)) add(ends2, [own2], way);
    if (to !== void 0) this.follow(ends2, lists, own2, id, to, isAlias2 ? 2 : 1, way);
    if (id === null) for (const [key, target] of lists.idsOf(own2)) this.follow(ends2, lists, own2, key, target, 2);
    if (id === null && this.input.isAliasOnly) for (const target of lists.byKeys(own2)) this.follow(ends2, lists, own2, "", target, 1, { by: MAPS });
    if (lists !== this.ownLists()) this.claim(ends2, own2, isAlias2 ? null : id);
  }
  /** The family that the variable for `name` runs it on by `pin`, null for a name that may be any model under a limit: a mode, and in a project's variable
   *  (`isTheirs`) also any that nobody can read and an alias that has a variable of its own. */
  pinned(name, pin, isTheirs) {
    const { reg, isLimited: isLimited2, input: { pins } } = this;
    if (isLimited2 && (isTheirs || MODES.includes(bare(pin)))) return reg.has(bare(pin)) && pins.has(bare(pin)) ? null : this.told(pin);
    return reg.family(pin) ?? this.placed(pin) ?? name;
  }
  /** What an agent that runs `name`, an ID or an alias, may end on under `lists`. Of the parent's own family, an alias on a call or in an agent's file
   *  (`isNamed`) runs the parent's version whatever its pin says, and one in a variable, in a skill's file or in a `turn.step` answer goes by the pin (measured
   *  on 2.1.357). The person's own lists stand for their own settings alone. */
  endsOf(name, lists, isNamed4) {
    const { reg, near, isLimited: isLimited2, input: { ownPins, isAliasOnly } } = this;
    const pins = lists === this.ownLists() ? ownPins : this.input.pins;
    const [ends2, own2, text2] = [/* @__PURE__ */ new Map(), this.familyOf(name), bare(name)];
    if (!(reg.has(text2) || reg.data.aliases.has(text2) || text2 === "default")) {
      const by = isLimited2 && this.unrankable().get(text2);
      if (by) add(ends2, reg.names, { by, to: name, isTheirs: true });
      else this.run(ends2, lists, own2, text2, false);
      return ends2;
    }
    const lost = isNamed4 && own2 === "opus" ? this.lostOpus() : null;
    const isTheirsToo = !!lost && this.theirKeysOf(near).length > 0;
    if (lost && !(isTheirsToo && lists === this.ownLists())) add(ends2, lost, { by: UNSET });
    if (lost && !isTheirsToo) return ends2;
    if (isLimited2 && isAliasOnly) {
      const [by, isOwn2] = [this.unrankable().get(bare(near)), lists === this.ownLists()];
      const isGiven = [...lists.keysOf(near), ...isOwn2 ? [] : this.theirKeysOf(near)].some((key) => reg.family(key) === own2);
      if (by) {
        if (!isOwn2 && (isGiven || this.namesIn(near).includes(own2))) add(ends2, reg.names, { by, to: near, isTheirs: true });
      } else if (isGiven && this.familyOf(near) !== own2) add(ends2, [this.familyOf(near)], { by: MAPS });
    }
    const { ids, sent } = this.aliasOf(own2, lists);
    const version2 = isNamed4 && !ids.length ? this.parents().get(own2) ?? null : null;
    const [set, variable2] = [version2 ? "" : pins.get(own2)?.trim() ?? "", variableOf(own2)];
    const isTheirs = ownPins.get(own2)?.trim() !== set;
    const family = set && this.pinned(own2, set, isTheirs);
    if (family === null) add(ends2, reg.names, { by: variable2, to: set, isTheirs });
    else {
      const isTaken4 = !!set && lists.takes(own2, set);
      if (!isTaken4) this.run(ends2, lists, own2, sent ?? (version2 && bare(version2)), !sent);
      if (isTaken4 || !sent && this.mayTake(set)) this.run(ends2, lists, family, bare(set), false, { by: family === own2 ? "" : variable2, isTheirs });
    }
    if (isLimited2 && version2 && lists !== this.ownLists() && this.theirKeysOf(near).some((key) => reg.family(key) !== own2)) for (const [end, way] of this.endsOf(name, lists, false)) add(ends2, [end], way);
    if (isLimited2 && set && isTheirs) for (const [end, way] of this.endsOf(name, this.ownLists(), isNamed4)) add(ends2, [end], way);
    return ends2;
  }
  /** The family that a project's setting runs on the conversation's own model, null where none gives it. What `session_family` says may be another. */
  renamed() {
    return this.reg.names.find((name) => this.near && bare(this.named().unranked.get(name)) === bare(this.near)) ?? null;
  }
  /** What an agent on its conversation's model may end on. */
  parentEnds = lazy(() => {
    const [ends2, own2] = [/* @__PURE__ */ new Map(), this.own()];
    const by = this.unrankable().get(bare(this.near));
    if (own2 && !by) this.run(ends2, this.lists, own2, bare(this.near), false);
    else add(ends2, this.reg.names, by ? { by, to: this.near, isTheirs: true } : { by: "" });
    return ends2;
  });
  kept = /* @__PURE__ */ new Map();
  /** What an agent may end on under a limit that Claude Code starts with `name`, null for none: what the person's own settings make of it, with all that a
   *  project's may make of it. Where a list may leave the name out, that is also what runs in its place: the subagent variable's model, or the conversation's. */
  mayRun(given2, isNamed4 = true) {
    const { reg, input: { options: { subagentModel } } } = this;
    const name = given2 && tidy(given2);
    const known = this.kept.get(`${isNamed4} ${name}`);
    if (known) return known;
    const ends2 = /* @__PURE__ */ new Map();
    this.kept.set(`${isNamed4} ${name}`, ends2);
    const family = name && this.familyOf(name);
    const id = name && !reg.has(bare(name)) && !reg.data.aliases.has(bare(name)) ? name : null;
    const isUnknown = !!name && !family && !this.blocks(name);
    const variable2 = subagentModel && subagentModel.toLowerCase() !== "inherit" && subagentModel !== name ? subagentModel : null;
    for (const [n, reading] of this.readings().entries()) {
      const isShort3 = this.shorts()[n];
      const put = (end, way) => {
        const was = ends2.get(end);
        if (!was || was.isShort && !isShort3) ends2.set(end, { ...way, isShort: isShort3 });
      };
      const isOpen2 = family ? this.opens(reading, family, id) : isUnknown || !name;
      if (isUnknown) for (const end of reg.names) put(end, { by: "" });
      else if (family && isOpen2 !== false) for (const [end, way] of this.endsOf(name, reading.lists, isNamed4)) put(end, way);
      if (!name) for (const [end, way] of this.parentEnds()) put(end, way);
      else if (!isOpen2) for (const [end, way] of variable2 ? this.mayRun(variable2, false) : this.parentEnds()) put(end, { ...way, by: way.by || LIST, isTheirs: true });
    }
    return ends2;
  }
  /** Whether an agent that asks for family `name`, or for one `id` of it, gets it from the lists of a reading, null where nobody can tell. An entry of a
   *  project's for a version opens the alias only where Claude Code knows that version (measured on 2.1.358). The mod sends the ID itself. */
  opens(reading, name, id) {
    const { lists, isOdd } = reading;
    const { isAliasOnly, isOwnForm, pins } = this.input;
    const given2 = bare(id ?? pins.get(name));
    const theirs = given2 && lists.allow !== null ? this.theirKeysOf(given2) : [];
    const isDoubtful = this.mayClose(reading, name, given2) || theirs.some((key) => !lists.permits(this.reg.family(key) ?? "", key));
    const isUnsure = isOdd || isDoubtful || theirs.length > 0;
    if (id) return (lists.permits(name, id) || lists.isGivenOpen(name, id)) && !this.isGlued(lists, id, name) && (!isDoubtful || lists.names(id)) ? true : isUnsure || lists.mayPermit(name, id) ? null : false;
    if (isDoubtful) return null;
    const [isListed, isReached] = [lists.permitted().has(name), this.isReached(name, lists)];
    if (isListed && isReached && (!isAliasOnly || lists.opensAlias(name, (entry) => this.ownEntries().has(bare(entry)) && !this.isForOther(lists, entry, name)))) return true;
    return isUnsure || this.mayTake(given2) || lists.allow && this.theirs().claims.has(name) || isAliasOnly && (lists.idsOf(name).some(([, to]) => lists.takes(name, to)) || lists.byKeys(name).length) || isListed && (isReached || !(isAliasOnly || isOwnForm)) ? null : false;
  }
  /** Whether an entry that nobody can read may close family `name`, or what its variable names of another one, but for an ID that stands in the list (measured on 2.1.358). */
  mayClose({ lists, doubtful }, name, pin = this.input.pins.get(name)) {
    return doubtful.has(name) || !!pin && doubtful.has(this.reg.family(pin) ?? "") && (this.reg.has(bare(pin)) || !lists.names(pin));
  }
  /** The keys of a project's modelOverrides that give `id`, in any spelling. Beside a managed list none counts. */
  theirKeysOf(id) {
    return this.input.layers.policy?.allow ? [] : this.theirs().given.flatMap(([key, to]) => to === bare(id) ? [key] : []);
  }
  /** Whether an override gives `entry` for another family than `name`, one of a project's too. */
  isForOther(lists, entry, name) {
    return lists.isForOther(entry, name) || this.theirKeysOf(entry).some((key) => this.reg.family(key) !== name);
  }
  /** Whether `id` has the name of family `name` in a longer word, such as `haiku45`, and no entry of its own: Claude Code opens by a family's entry only the
   *  names it stands alone in (measured on 2.1.358 and 2.1.355). */
  isGlued(lists, id, name) {
    return lists.allow !== null && !lists.names(id) && !lists.keysOf(id).length && bare(id).includes(name) && !bare(id).split(/[^a-z0-9]+/).includes(name);
  }
  /** Whether the lists surely close family `name`. */
  isClosed(name) {
    return this.readings().every((reading) => this.opens(reading, name, null) === false);
  }
  /** Whether the lists of a reading and the person's own settings leave no model from `min_tier` up to `max_tier`, so that the strongest under them stands in.
   *  A project's lists have a say in that only in a conversation that itself runs under `min_tier`. */
  leavesNone(reading) {
    const { reg, input: { options: { cap, floor } } } = this;
    const isOut = (name) => past(reg, name, cap) || reg.stronger(floor, name);
    const own2 = this.own();
    const by = own2 && reg.stronger(floor, own2) ? reading : { lists: this.ownLists(), doubtful: /* @__PURE__ */ new Set(), isOdd: false };
    return !!floor && reg.names.every((name) => isOut(name) || this.opens(by, name, null) === false || [...this.endsOf(name, this.ownLists(), true).keys()].some(isOut));
  }
  /** `min_tier`, or where the person's own settings may run that model under it, the weakest one that they leave open and never do. A project's list or
   *  override can't raise it. */
  least = lazy(() => {
    const { options: { floor } } = this.input;
    return floor && this.holds(floor) ? floor : this.leastOpen();
  });
  /** The weakest model that the person's own settings leave open and never run under `min_tier`, or that one where they leave none; null without it. */
  leastOpen = lazy(() => {
    const { reg, input: { options: { floor } } } = this;
    return floor && (reg.byStrength().find((name) => this.ownLists().permitted().has(name) && this.holds(name)) ?? floor);
  });
  /** Whether the person's own settings never run `name` under `min_tier`. */
  holds(name) {
    return [name, ...this.endsOf(name, this.ownLists(), true).keys()].every((end) => !this.reg.stronger(this.input.options.floor, end));
  }
  shorts = lazy(() => this.readings().map((reading) => this.leavesNone(reading)));
  /** Whether that holds with every file read, as the mod reads them: then a request under `min_tier` goes on, and else it stops. */
  isShort() {
    return this.shorts().at(-1);
  }
  /** The names nobody can rank that agents may run on under a limit here, since a project's modelOverrides or its variable for a family gives them, with that
   *  setting. */
  unrankable = lazy(() => {
    const { layers, files, pins, ownPins } = this.input;
    const mine = overridesOf(layers, THEIRS);
    const given2 = [
      ...[...pins].filter(([name, pin]) => ownPins.get(name) !== pin).map(([name, pin]) => [variableOf(name), pin]),
      ...files.flatMap((file) => [...file.ids]).filter(([id, to]) => mine.get(id) !== to).map(([, to]) => [MAPS, to])
    ];
    return new Map(given2.filter(([, to]) => !this.told(to)).map(([by, to]) => [bare(to), by]));
  });
  /** The one of `ends` that a name counts as where it may run as each: the strongest, but under a limit first one over the cap, then one under the floor. With
   *  the mod, which holds each request, that goes only for a request (`isSent`), where a project's settings have a say, and for the floor where `isShort`. */
  worst(ends2, isSent = false) {
    const { reg, isLimited: isLimited2, input: { isAliasOnly, options: { cap, floor } } } = this;
    const all = [...ends2.keys()];
    const strict = isLimited2 && (isAliasOnly || isSent || all.some((family) => ends2.get(family).isTheirs)) ? all : [];
    const low = isLimited2 && this.isShort() ? all : strict;
    return strict.find((family) => past(reg, family, cap)) ?? low.find((family) => reg.stronger(floor, family)) ?? reg.strongest(all);
  }
  /** The families a named `opus` may run as where it runs the conversation's own model: on a cloud provider, with no pin for it, where Claude Code
   *  can't tell that model's family (sub-agents.md, Which version a model alias selects). An entry of modelOverrides that gives its name tells it.
   *  A project's may, but not in a file that Claude Code drops, nor for a version that it doesn't know (measured on 2.1.358). The mod sends an ID or holds the request, so this counts on the settings hooks' path alone, and under a limit. */
  lostOpus() {
    const { reg, near, lists, isLimited: isLimited2, input: { isAliasOnly, isCloud, pins } } = this;
    const isKnown2 = [...pins.values(), ...lists.ids.values()].some((id) => bare(id) === bare(near)) || !!reg.family(near);
    if (!isAliasOnly || !isLimited2 || !isCloud || !near || pins.has("opus") || isKnown2) return null;
    const family = this.placed(near, this.isMain());
    return family ? [family] : reg.names;
  }
  /** Each name that runs on another family's model than its own, with that family and the setting that moves it: a family alias its variable or
   *  modelOverrides points there, by the ID it runs as where one is known, and a model ID modelOverrides maps there. What the lists make of it has no
   *  say here. */
  movesOf(isNamed4) {
    const { reg } = this;
    const moves = { runs: /* @__PURE__ */ new Map(), movedBy: /* @__PURE__ */ new Map(), unranked: /* @__PURE__ */ new Map(), projectMoves: /* @__PURE__ */ new Map(), unsure: /* @__PURE__ */ new Map() };
    const ids = new Set([...this.lists.ids.keys(), ...this.theirs().given.map(([id]) => id)].filter((id) => !reg.has(id) && reg.family(id)));
    for (const name of [...reg.names, ...ids]) {
      const [own2, ends2] = [reg.family(name), this.endsOf(name, this.lists, isNamed4)];
      const given2 = isNamed4 && this.parents().has(name) ? reg.family(this.lists.ids.get(bare(this.near))) : null;
      const may = /* @__PURE__ */ new Set([...ends2.keys(), ...given2 ? [given2] : []]);
      if (reg.has(name) && may.size > 1 && (given2 || [...ends2.values()].some(({ by: by2 }) => by2 === MAPS)) && [...ends2.values()].every(({ to: to2 }) => to2 === void 0)) moves.unsure.set(name, reg.byStrength(may)[0]);
      if (ends2.size === 1 && ends2.has(own2)) continue;
      const without2 = this.endsOf(name, this.ownLists(), isNamed4);
      const top = this.worst(ends2);
      if (!top || top === own2) continue;
      const [{ by, to }, was] = [ends2.get(top), this.worst(without2) ?? own2];
      moves.runs.set(name, top);
      moves.movedBy.set(name, by);
      if (to !== void 0) moves.unranked.set(name, to);
      if (was !== top) moves.projectMoves.set(name, was);
    }
    return moves;
  }
  /** The names settings move, on a call or in an agent's file, and those in a variable or a `turn.step` answer. */
  named = lazy(() => this.movesOf(true));
  byVariable = lazy(() => this.parents().size ? this.movesOf(false) : this.named());
  /** The other family that the alias `name` may run on (`end`), where modelOverrides moves a version of it and nothing here tells whether the alias runs that
   *  one. Null where that is known. `to` is what the entry gives, where nobody can rank it. */
  mayMove(name) {
    const ends2 = this.endsOf(name, this.lists, true);
    const end = this.named().runs.get(name) ?? this.reg.strongest([...ends2.keys()].filter((end2) => end2 !== name));
    return end && ends2.has(name) && ends2.get(end)?.by === MAPS ? { end, to: ends2.get(end).to } : null;
  }
  /** Whether a project's settings send requests to another server or account than the user's own, or may, where one of them wasn't read. */
  isElsewhere = lazy(() => {
    const { layers } = this.input;
    const own2 = overridesOf(layers, THEIRS, "account");
    return THEIRS.some((source) => !layers[source]) || [...overridesOf(layers, [], "account")].some(([name, value]) => own2.get(name) !== value);
  });
  /** Whether a project's settings have a say in what a call to family `name` shows, which then holds for that project alone: in the model it runs,
   *  or in who answers it. */
  isTheirs(name) {
    const { input: { pins, ownPins } } = this;
    const own2 = this.ownLists();
    return this.isElsewhere() || this.closedByProject().has(name) || pins.get(name) !== ownPins.get(name) || this.aliasOf(name).ids.join() !== this.aliasOf(name, own2).ids.join() || this.theirs().claims.has(name) || this.lists.idsOf(name).some(([id, to]) => own2.ids.get(id) !== to);
  }
  /** The family that a request which goes out for `model` counts as, null for one that nothing places. */
  requested(model) {
    return this.reg.family(model) ?? this.placed(model) ? this.worst(this.endsOf(model, this.lists, false), true) : null;
  }
  /** The same for a request that Claude Code itself tells of. A word such as `fable` there is what an entry of modelOverrides gave: it goes out as it stands,
   *  and no variable moves it (measured on 2.1.358). */
  requestedAs(model) {
    const [ran2, word2, { cap, floor }] = [this.requested(model), bare(model), this.input.options];
    return this.reg.has(word2) && (past(this.reg, word2, cap) || this.reg.stronger(floor, word2)) ? word2 : ran2;
  }
  /** Whether the lists surely block `name`, which nothing places. One that a project's settings give a family runs where they permit that. */
  blocks(name) {
    return !this.unrankable().has(bare(name)) && this.readings().every(({ lists, isOdd, doubtful }) => !isOdd && !doubtful.size && lists.blocks(name));
  }
  /** Whether an override or a variable of a project's touches family `name` beside a list, which Claude Code then weighs in its own way: it drops an alias from a
   *  `turn.step` hook where an override of a closed model gives the ID that the alias runs, or where its variable names another alias (measured on 2.1.358). */
  isTouched(name) {
    const { reg, lists, input: { pins, ownPins } } = this;
    const pin = pins.get(name);
    return (lists.allow !== null || lists.deny.length > 0) && (this.theirs().touched.has(name) || !!pin && pin !== ownPins.get(name) && plainly(reg, pin) !== name);
  }
  /** What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or null. Claude Code moves no blocked alias there
   *  and drops a name the lists block, so where they may block the alias it is an ID they permit: the newest of the listed ones, those
   *  modelOverrides names, the parent's own and the one the family last ran as, else what the variable names if an entry opens that, or what modelOverrides runs
   *  one as, but for a name nobody can rank. On Bedrock and Mantle a listed one that the provider doesn't take is left out. Under a limit, for a family that a project's settings touch
   *  beside a list, it is only an ID that an entry names whole: Claude Code takes that one there, and may drop any other (measured on 2.1.358). So
   *  it is for one with an entry of a project's that nobody can read, which may close it. Where only `best` opens the family, that is the name it takes. */
  stepName(name, cap, floor) {
    const { reg, lists, isLimited: isLimited2, input: { pins, health, isOwnForm } } = this;
    if (!this.permitted().has(name)) return null;
    const isTouched = isLimited2 && (this.isTouched(name) || this.mayClose(this.readings().at(-1), name));
    const isInside3 = (ran2) => !past(reg, ran2, cap) && (!reg.stronger(floor, ran2) || reg.stronger(floor, name));
    const fits = (model) => [...this.endsOf(model, lists, false).keys()].every(isInside3);
    if (!isTouched && fits(name) && lists.permitsStep(name)) return name;
    const listed5 = lists.versionsOf(name).ids.filter((id) => !isOwnForm || this.isTaken(id, name));
    const newest2 = (a, b) => compare(version(b, name), version(a, name));
    const mapped = pins.has(name) ? [] : lists.idsOf(name).slice(0, TRIED).sort(([a], [b]) => newest2(a, b));
    const known = [this.parents().get(name), health.ranAs(name)].filter((id) => version(id, name).length > 0);
    const pin = pins.get(name);
    return [...listed5, ...mapped.map(([id]) => id), ...known].filter((id) => lists.permits(name, id) && (!isTouched || lists.names(id))).sort(newest2).find(fits) ?? (pin && !isTouched && lists.isGivenOpen(reg.family(pin) ?? name, pin) && fits(pin) ? pin : null) ?? (isTouched ? [] : mapped).find(([id, to]) => (reg.family(to) || this.placed(to)) && fits(to) && lists.permitsTarget(name, id, to))?.[1] ?? (!isTouched && lists.isByBest(name) && fits("best") ? "best" : null);
  }
};

// hooks/core/call.ts
var REDO = /^\s*redo:/i;
var markedRedo = (toolInput) => REDO.test(String(toolInput.description ?? ""));
var TASK = 200;
function taskOf(agent, toolInput) {
  const described = String(toolInput.description ?? "").replace(/^(?:\s*redo:)+/i, "").toLowerCase().trim().split(/\s+/).join(" ");
  return described ? `${agent}\0${described.slice(0, TASK)}` : null;
}
function blockedNames(setup, names) {
  const { reg, lists } = setup;
  const all = names.filter((n) => typeof n === "string").map((n) => n.trim());
  const found = new Set(all.filter((n) => n && n !== "inherit" && !reg.family(n)));
  const blocked = /* @__PURE__ */ new Set([...[...found].filter((n) => setup.blocks(n)), ...all.filter((n) => reg.family(n) && !reg.has(bare(n)) && !lists.permits(reg.family(n), n.toLowerCase()))]);
  return { blocked, doubtful: new Set([...found].filter((n) => lists.mayBlock(n) && !blocked.has(n))) };
}
function onlyFamily(reg, lists) {
  const names = (lists.allow ?? []).map(bare);
  if (!names.length || names.some((e) => MODES.includes(e) || !(reg.has(e) || /(^|[./:])claude-/.test(e)))) return null;
  const found = new Set(names.map((e) => reg.family(e)));
  for (const entry of lists.deny) found.delete(entry.toLowerCase());
  const [only] = found;
  return found.size === 1 && only && reg.trusted(only) ? only : null;
}
function commonOf(setup) {
  const { reg, lists, input: { parent, nested, sessionModel, options } } = setup;
  const main = (model) => (model ? reg.family(model) : onlyFamily(reg, lists)) ?? setup.placed(model, true);
  const from = parent ? setup.own() : nested ? null : main(sessionModel);
  const session = nested ? main(sessionModel) : from;
  const own2 = main(sessionModel);
  return { parent: from, parentId: reg.family(parent) && !reg.has(bare(parent)) ? parent : null, isOwnName: !!parent && !reg.family(parent) && (!(options.cap || options.floor) || setup.input.ownNames.has(bare(parent))), session, bound: options.cap ? null : reg.strongest([session ?? own2 ?? reg.trustedModel("complex"), reg.trusted(own2) ? own2 : null, setup.given(sessionModel)?.most, setup.least()]) };
}
function usableFor(setup, { agent, toolInput, definition }) {
  const { reg, lists, input: { parent, isAliasOnly } } = setup;
  const { cap, floor, subagentModel } = setup.settings();
  const { runs: runs2 } = setup.named();
  const closed = new Set(reg.names.filter((n) => !setup.permitted().has(n)));
  const opened = /* @__PURE__ */ new Map();
  const named4 = [toolInput.model, reg.data.rules.get(agent)?.model, definition?.model, subagentModel].filter(given);
  const isOut = (id) => !!bounds(reg, setup.settings(), runsAs(reg, { runs: runs2, byVariable: setup.byVariable() }, id));
  const unwritten = cap || floor ? [toolInput.model, ...[definition?.model, subagentModel].filter(isOut)].filter(given) : [toolInput.model, definition?.model, subagentModel].filter(given).slice(0, 1);
  const isOwn2 = setup.usable().length > 0 && (!named4.length || reg.family(named4[0]) === reg.family(parent) && !(isAliasOnly && subagentModel));
  for (const id of [...isAliasOnly ? unwritten : named4, isOwn2 ? parent : null]) {
    const family = reg.family(id);
    if (typeof id !== "string" || !family || !closed.has(family) || id.toLowerCase() === family || !lists.permits(family, id)) continue;
    closed.delete(family);
    opened.set(family, id);
  }
  const fits = [...opened].filter(([family, id]) => {
    const ends2 = cap || floor ? [...setup.mayRun(id).keys()] : [runs2.get(id.trim().toLowerCase()) ?? family];
    return !ends2.some((ran2) => cap && reg.stronger(ran2, cap) || floor && reg.stronger(floor, ran2));
  }).map(([family]) => family);
  return { usable: fits.length ? reg.byStrength([...setup.usable(), ...fits]) : setup.usable(), closed, opened };
}
function unplacedOf({ reg, settings }, { projectPins }, { blocked, doubtful }) {
  const { subagentModel: set, cap, floor } = settings();
  return !set || ["inherit", "default"].includes(set.toLowerCase()) || reg.family(set) || projectPins.has("CLAUDE_CODE_SUBAGENT_MODEL") || cap || floor || blocked.has(set.trim()) || doubtful.has(set.trim()) ? null : set;
}
function takesOf({ reg, lists, settings, input }, { kind, agent, toolInput, isUnchosen }, definition) {
  const { mode, effortLevel, subagentEffort } = settings();
  const isFree = !!isUnchosen && mode === "auto" && kind === "subagent" && !!definition && !isFork(agent, definition) && !blind(definition) && !leftAlone({ agent, definition }, reg) && ![toolInput.effort, definition.effort, definition.effortUnread, lists.lockedEffort, effortLevel, subagentEffort].some(given);
  return new Map(isFree ? [...reg.names, null].flatMap((name) => {
    const most = reg.takesOn(name, input.options.agentEffort);
    return most ? [[name ?? "", most]] : [];
  }) : []);
}
function isSame2({ reg, settings, input: { parent } }, { toolInput, isGuessed }, definition) {
  const family = familyIn(reg, parent);
  const named4 = toolInput.model || definition?.model;
  const name = String(named4 || settings().subagentModel || parent);
  return !!family && !isGuessed && (bare(name) === bare(parent) || !!named4 && bare(name) === family);
}
function versionsOf(setup, facts) {
  const { reg, lists, input: { parent, isAliasOnly } } = setup;
  const { agent, toolInput, definition, asked } = facts;
  const settings = setup.settings();
  const isRouted = !isAliasOnly && routed({ facts, reg, settings });
  const sent = [isRouted && !asked.includes(reg.family(toolInput.model) ?? "") ? reg.data.rules.get(agent)?.model : null, isRouted && takesVariable(reg, facts) ? settings.subagentModel : null];
  const [ruled, variable2] = sent.map((id2) => id2 && lists.permits(reg.family(id2) ?? "", id2) ? id2 : null);
  const idOf = (name) => [ruled, toolInput.model || definition?.model, variable2].find((id2) => !!name && typeof id2 === "string" && familyIn(reg, id2) === name && version(id2, name).length > 0);
  const caps = reg.names.flatMap((name) => {
    const cap = lists.effortCap(name, idOf(name) ?? setup.runsAs(name));
    return cap ? [[name, cap]] : [];
  });
  const own2 = familyIn(reg, parent);
  const id = idOf(own2);
  return { effortCaps: new Map(caps), isOtherVersion: !!id && compare(version(id, own2), version(parent, own2)) !== 0 };
}
function factsOf(setup, call) {
  const { reg, lists, input: { nested, parent, sessionModel } } = setup;
  const options = setup.settings();
  const { agent, toolInput } = call;
  const workflow = call.kind === "workflow";
  const definition = call.definition ?? (call.kind === "subagent" ? null : { name: agent, source: call.kind, model: null });
  const common = commonOf(setup);
  const sessionEffort = !nested && isEffort(call.sessionEffort) ? call.sessionEffort : null;
  const { closed, opened, usable: inUse } = usableFor(setup, call);
  let usable = inUse;
  const { bound } = common;
  if (bound) {
    const named5 = (names2) => names2.filter((n) => !reg.stronger(setup.named().runs.get(n) ?? n, reg.stronger(bound, n) ? bound : n));
    if (!(usable = named5(usable)).some((n) => !reg.stronger(n, bound))) usable = named5(reg.byStrength(/* @__PURE__ */ new Set([...usable, ...setup.inside()])));
  }
  const names = blockedNames(setup, [toolInput.model, definition?.model, options.subagentModel, options.workflowModel, reg.data.rules.get(agent)?.model]);
  const suggested2 = reg.data.rules.get(agent)?.suggested ?? null;
  const family = reg.family(suggested2);
  const listed5 = !!family && closed.has(family) && suggested2.toLowerCase() !== family && lists.permits(family, suggested2);
  const takes = takesOf(setup, call, definition);
  const savedOn = (name) => [toolInput.model || definition?.model, options.subagentModel].filter((id) => typeof id === "string" && version(id, name).length > 0).map((id) => lists.savedEffort(name, id)).reduce((most, its) => above(its, most ?? DEFAULT_EFFORT) ? its : most, lists.savedEffort(name, null));
  const saved = setup.input.isAliasOnly ? new Map(reg.names.map((name) => [name, savedOn(name)])) : null;
  const known = {
    agent,
    toolInput,
    definition,
    usable,
    closed,
    opened,
    closedByProject: setup.closedByProject(),
    ...common,
    listed: new Set(listed5 ? [family] : []),
    blocked: names.blocked,
    unplaced: unplacedOf(setup, call, names),
    teammate: call.kind === "teammate",
    workflow,
    sessionEffort,
    effortCaps: /* @__PURE__ */ new Map(),
    isOtherVersion: false,
    effortLock: lists.lockedEffort,
    // the two by `versionsOf`
    takes,
    saved,
    isGuessed: !!call.isGuessed,
    isSame: isSame2(setup, call, definition),
    spawnerEffort: nested && isEffort(call.spawnerEffort) && call.kind !== "teammate" ? call.spawnerEffort : null,
    // An agent whose model takes no effort hands the turn's on, though it shows none (measured).
    turnEffort: nested && isEffort(call.spawnerEffort) ? null : turnOf(call),
    managed: call.managed,
    policyUnread: call.policyUnread,
    projectPins: call.projectPins,
    ...setup.named(),
    byVariable: setup.byVariable(),
    unread: call.unread,
    whose: setup.input.whose,
    earlier: null,
    onRecord: true,
    redoes: null,
    firstRun: null,
    asked: call.asked,
    hasOldHaiku: setup.hasOldHaiku(),
    opensNoOther: !!lists.allow?.every((entry) => [parent, sessionModel].some((own2) => own2 && bare(own2) === bare(entry)))
  };
  const found = { ...known, ...versionsOf(setup, known) };
  if (workflow || !markedRedo(toolInput)) return found;
  const inherited = (run) => {
    if (!nested || isEffort(run.effort)) return run;
    const [session, most] = [isEffort(call.sessionEffort) ? highest([call.sessionEffort, DEFAULT_EFFORT]) : null, found.takes.get(run.model ?? "")];
    return { ...run, effort: found.spawnerEffort ?? (above(session, most) ? most : session), inherited: true };
  };
  const firstRun = nested && !found.isOtherVersion ? inherited({ model: found.parent }).effort ?? null : null;
  if (call.last) {
    const earlier = inherited(call.last);
    const redoes = { ...found, redoes: parseLevel(earlier.level) };
    const plain3 = decidedFor(setup, redoes, call);
    const named5 = plain3.action === "deny" ? null : plain3.model || plain3.was;
    const isDefault = !given(toolInput.model) && (reg.stronger(common.parent, named5) || ["caller", "past"].includes(plain3.because?.kind ?? "") && reg.stronger(common.parent, reg.trustedModel("hardest")));
    const isSaid = found.asked.includes(reg.family(toolInput.model) ?? "") && reg.family(named5) !== reg.family(earlier.model);
    return named5 && !isDefault && (isSaid || getsMore(setup, redoes, call, plain3, earlier)) ? redoes : { ...found, earlier, firstRun };
  }
  const named4 = unmarkedRun(setup, found, call);
  return named4?.level ? { ...found, earlier: inherited(named4), onRecord: false, firstRun } : found;
}
var turnOf = ({ sessionEffort, turnEffort }) => turnEffort && [sessionEffort, turnEffort].find(isEffort) || null;
var caseOf = (setup, facts) => ({ facts, reg: setup.reg, settings: setup.settings() });
function getsMore(setup, facts, call, decision, earlier) {
  const { reg, input: { isAliasOnly } } = setup;
  const efforts2 = (isAliasOnly ? [facts, { ...facts, spawnerEffort: null, turnEffort: turnOf(call) }] : [facts]).map((at2) => runsAt(decision.effort, at2, setup.settings()));
  const effort = !decision.isHeld && efforts2.every(isEffort) ? lowest(efforts2) : null;
  const goes = goesAs(setup, facts, decision);
  const [among2, found] = [mayEnd(setup, facts, goes), surelyDecided(reg, facts, setup.settings(), goes)];
  const isLeft2 = found?.ran === SESSION;
  const [name, ran2] = [isLeft2 ? facts.parent : bare(found?.name), reg.family(earlier.model)];
  const isNamed4 = isLeft2 || [goes, facts.definition?.model].includes(found?.name);
  const unsure = isLeft2 ? void 0 : (isNamed4 ? facts : facts.byVariable).unsure.get(name ?? "");
  const isShown = isNamed4 && !!ran2 && facts.onRecord && name === (earlier.as ?? ran2) && (!!unsure || !!earlier.isMoved || !!among2?.has(ran2));
  const least = reg.byStrength([...among2?.keys() ?? [], ...[unsure, isLeft2 && among2?.size ? mainOn(reg, facts) : null].filter((one) => !!one)])[0];
  const model = isShown ? ran2 : least ?? (isLeft2 ? mainOn(reg, facts) : surely(reg, facts, setup.settings(), goes));
  if (!model || !ran2 || !parseLevel(earlier.level)) return null;
  const at = (level) => capped(level, facts.effortCaps.get(model), facts.effortLock)[0];
  return model === ran2 ? !earlier.noEffort && above(at(effort), at(isEffort(earlier.effort) ? earlier.effort : DEFAULT_EFFORT)) : reg.stronger(model, ran2);
}
function effortAt(setup, facts, effort, model) {
  return runsAt(effort, facts, setup.settings()) ?? takenOver(facts, model) ?? null;
}
function goesAs(setup, facts, decision) {
  const { action, model, version: version2, noModel: noModel2 } = decision;
  const id = setup.input.isAliasOnly && !runsUnwritten(setup, facts, decision) ? null : version2;
  return noModel2 ? null : action === "rewrite" && model ? id ?? model : facts.toolInput.model;
}
function mayEnd(setup, facts, goes) {
  const { cap, floor, force } = setup.settings();
  const name = cap || floor ? surelyDecided(setup.reg, { ...facts, closed: /* @__PURE__ */ new Set(), blocked: /* @__PURE__ */ new Set(), opened: /* @__PURE__ */ new Map() }, setup.settings(), goes)?.name : void 0;
  const isNamed4 = !force && [goes, facts.definition?.model].includes(name) && setup.reg.has(name?.trim().toLowerCase() ?? "");
  return name === void 0 ? null : setup.mayRun(name === SESSION ? null : name, isNamed4);
}
function runsUnwritten(setup, facts, decision) {
  const { toolInput, definition, projectPins } = facts;
  const { cap, floor, subagentModel } = setup.input.options;
  const sent = exactId(setup, decision);
  if (!sent || !decision.model || blind(definition)) return false;
  if (toolInput.model) return toolInput.model === sent;
  const own2 = definition?.model === sent && definition.source !== "project";
  const theirs = sent === subagentModel && !!definition && takesVariable(setup.reg, facts) && !projectPins.has(VARIABLE);
  return !cap && !floor && (own2 || theirs);
}
function isOnOwn(setup, facts, decision) {
  const { reg, input: { parent } } = setup;
  const goes = goesAs(setup, facts, decision);
  const { name, ran: ran2 } = surelyDecided(reg, facts, setup.settings(), goes) ?? { name: "", ran: "" };
  if (name === SESSION) return true;
  if (facts.isGuessed || !parent || ran2 !== facts.parent) return false;
  const isNamed4 = !setup.settings().force && [goes, facts.definition?.model].includes(name);
  const own2 = bare(name);
  return own2 === bare(parent) || isNamed4 && own2 === ran2 && setup.runsAs(ran2) === setup.parents().get(ran2);
}
function settled(setup, facts, decision) {
  const { reg, input: { isAliasOnly, options: { mode, cap, floor } } } = setup;
  if (mode !== "auto" || !(cap || floor) || decision.action === "deny" || isFork(facts.agent, facts.definition) || leftAlone(facts, reg)) return decision;
  const [settings, goes] = [setup.settings(), goesAs(setup, facts, decision)];
  const ran2 = surely(reg, facts, settings, goes);
  if (!ran2 || bounds(reg, settings, ran2) && (cap && reg.stronger(ran2, cap) || [FORCE, VARIABLE, WORKFLOW].some((name) => facts.managed.has(name)))) return decision;
  const isLeft2 = surelyDecided(reg, facts, settings, goes)?.ran === SESSION;
  const pin = settings.force ? VARIABLE : decision.because?.kind === "stage" ? WORKFLOW : null;
  const bound = cap ? null : pin ? reg.strongest([facts.bound, ran2]) : decision.bound || facts.bound;
  const top = bound && (isLeft2 || bound === facts.parent) ? reg.strongest([bound, mainOn(reg, facts)]) : bound;
  const outside3 = (name, most = top) => {
    const [end2, way] = [...mayEnd(setup, facts, name) ?? []].find(([end3, { isShort: isShort3 }]) => bounds(reg, settings, end3) && !(isShort3 && reg.stronger(floor, end3)) || !!most && reg.stronger(end3, most)) ?? [];
    return end2 ? [end2, way.by || (pin ?? LIST)] : null;
  };
  const past2 = outside3(goes, isLeft2 ? null : top);
  if (!past2 && !(isAliasOnly && isLeft2 && !(facts.isOwnName && !goes))) return decision;
  const strays = (name) => [...mayEnd(setup, facts, name)?.keys() ?? []].some((end2) => bounds(reg, settings, end2));
  if (!past2 && !strays(goes) && strays(facts.parent)) return decision;
  const isIn = (one) => reg.has(one) && !outside3(one);
  const [open3 = []] = [setup.usable(), reg.byStrength().filter((name) => reg.trusted(name) && !setup.isClosed(name))].map((names) => names.filter(isIn)).filter((names) => names.length);
  const other = isIn(facts.parent) && (isLeft2 || !open3.length) ? facts.parent : past2 && reg.clamp(decision.model ?? ran2, open3);
  if (!past2 && (!other || ![SESSION, other].includes(surelyDecided(reg, facts, settings, other).name))) return decision;
  if (isIn(other)) {
    const [end2] = past2 ?? [];
    const ends2 = [...mayEnd(setup, facts, other)?.keys() ?? []];
    const isHeld2 = !!floor && ends2.length > 0 && !ends2.some((end3) => reg.stronger(floor, end3));
    const isShort3 = !!floor && !isHeld2 && reg.stronger(floor, other);
    const because = isShort3 ? { kind: "short", on: floor } : !end2 || !bounds(reg, settings, end2) ? decision.because : cap && reg.stronger(end2, cap) ? { kind: "cap", on: cap } : { kind: "floor", on: floor };
    const before = decision.reason.replace(WRITTEN, "").replace(isHeld2 ? UNHELD : "", "");
    const written2 = (said) => `${said}${isShort3 && !said.includes(unheldFloor(floor)) ? unheldFloor(floor) : ""}; the router writes ${other} on the call`;
    const [effort, held2] = capped(decision.effort, facts.effortCaps.get(other), facts.effortLock);
    const moved = { ...decision, action: "rewrite", model: other, version: null, noModel: false, effort, because, reason: written2(`${before}${held2}`) };
    if (other === decision.model || decision.effort && !decision.isFloor) return moved;
    return leveled({ ...moved, reason: written2(before.split(RULED)[0]), effort: null, isFloor: false }, facts, reg, settings, other, ...ends2);
  }
  const [end, by] = past2;
  return denied({ ...decision }, `${byTheirs(facts, by)} may run ${agentName(facts.agent)} on ${end}, ${bounds(reg, settings, end) || `past ${top}`}, so it can't start. Ask the user ${ownToo(facts, by)}, or to change max_tier or min_tier in ${OPTIONS}.`, { was: end });
}
function decidedFor(setup, facts, call) {
  const out = settled(setup, facts, decide(caseOf(setup, facts)));
  const model = out.model ?? out.was;
  const earlier = facts.earlier ?? (facts.redoes && facts.asked.includes(setup.reg.family(facts.toolInput.model) ?? "") ? call.last : null);
  if (earlier && setup.settings().mode === "auto" && out.action !== "deny" && !isFork(facts.agent, facts.definition) && !leftAlone(facts, setup.reg)) {
    const isStep = getsMore(setup, facts, call, out, earlier) ?? (out.escalatedFrom ? !out.noStep : false);
    Object.assign(out, { noStep: !isStep, ...["up", "same"].includes(out.because?.kind ?? "") ? { because: { kind: isStep ? "up" : "same" } } : {} });
  }
  const most = facts.takes.get(model ?? "");
  const isMore = above(facts.sessionEffort, most) && !above(most, facts.effortCaps.get(model ?? ""));
  if (!isMore || out.effort || out.action === "deny" || !isOnOwn(setup, facts, out)) return out;
  return { ...out, effort: most, isHeld: true, reason: `${out.reason}; nobody chose its effort, so it runs at ${most}, the most that agent_effort allows, and not at the session's ${facts.sessionEffort}` };
}
function mayTake(setup, call, facts, model) {
  const definition = call.definition?.isLost ? { ...call.definition, unread: false } : call.definition;
  const level = model === facts.parent && !facts.isOtherVersion ? facts.sessionEffort ?? "max" : model && setup.lists.savedEffort(model, null);
  return { most: takesOf(setup, { ...call, isUnchosen: !call.turnEffort }, definition).get(model ?? ""), level: call.turnEffort ?? level };
}
function mayHold(setup, call, { facts, decision: { action, model: picked, was, effort } }) {
  const model = picked ?? was;
  if (effort || action === "deny") return null;
  const { level, most } = mayTake(setup, call, facts, model);
  return most && above(level, most) && !above(most, facts.effortCaps.get(model ?? "")) ? most : null;
}
function mayRise(setup, call, { facts, decision: { model: picked, was, effort, isFloor } }) {
  const model = picked ?? was;
  if (!model || !isFloor || setup.input.isAliasOnly) return null;
  const { level, most } = mayTake(setup, call, facts, model);
  const [top] = capped(most && above(level, most) ? most : level, facts.effortCaps.get(model), facts.effortLock);
  return above(top, effort) ? top : null;
}
function unmarkedRun(setup, facts, call) {
  const plain3 = decidedFor(setup, facts, call);
  if (plain3.action === "deny") return null;
  const model = plain3.model || plain3.was;
  const effort = effortAt(setup, facts, plain3.effort, model);
  const isTaken4 = setup.input.nested && setup.input.isAliasOnly && model === facts.session && !effortAt(setup, { ...facts, spawnerEffort: null }, plain3.effort, model);
  return { level: plain3.level, model, effort: isTaken4 && isEffort(call.sessionEffort) ? highest([call.sessionEffort, ...effort ? [effort] : []]) : effort };
}
function setupFor(setup, { definition }) {
  const named4 = definition && definition.source !== "project" ? setup.reg.family(definition.model) : null;
  return named4 && !setup.reg.trusted(named4) ? new Setup({ ...setup.input, config: { ...setup.input.config, registry: setup.reg.own() } }) : setup;
}
function routeCall(whole, call) {
  const setup = setupFor(whole, call);
  const facts = factsOf(setup, call);
  const decision = decidedFor(setup, facts, call);
  if (decision.action === "deny") return { facts, decision, answer: { deny: decision.reason ?? "", effort: null }, ends: null, isChanged: true };
  const { action, model: picked, version: named4 } = decision;
  const listed5 = picked && !(named4 && setup.lists.permits(picked, named4)) ? setup.aliasOf(picked).sent : null;
  const sent = exactId(setup, decision) ?? wideId(setup, decision) ?? listed5;
  const dropModel = !!call.toolInput.model && sendsNone(decision);
  const model = sent ?? (action === "rewrite" || listed5 ? picked : null);
  const outcome = outcomeOf(setup, facts, decision, dropModel ? null : model ?? call.toolInput.model);
  const note = redoNote(setup, facts, decision, outcome) ?? pastNote(call, outcome);
  const isSent = action === "rewrite" || !!listed5 || dropModel || decision.isHeld;
  const answer2 = isSent ? { effort: decision.effort, ...model ? { model } : {}, ...dropModel ? { dropModel } : {}, ...note ? { note } : {} } : note ? { effort: null, note } : null;
  const routed3 = { facts, decision, answer: answer2, ...outcome };
  return { ...routed3, isChanged: isChanged(setup, routed3) };
}
function outcomeOf(setup, facts, decision, sent) {
  const { reg, input: { isAliasOnly } } = setup;
  const family = decision.model || decision.was;
  if (!family) return { ends: null };
  const goes = isAliasOnly && sent && sent !== facts.toolInput.model && !runsUnwritten(setup, facts, decision) ? decision.model : sent;
  const found = surelyDecided(reg, facts, setup.settings(), goes);
  if (found?.name === SESSION) return { ends: mainOn(reg, facts) ?? family };
  const name = bare(found?.name);
  if (name === family && family !== setup.own() && setup.permitted().has(family) && !setup.isReached(family)) return { ends: family, orElse: mainOn(reg, facts), mayStay: true };
  const other = reg.has(name) && [goes, facts.definition?.model].includes(found.name) ? setup.mayMove(name) : null;
  if (other) return { ends: name, orElse: other.end };
  const isWritten2 = decision.action === "rewrite" || goes !== facts.toolInput.model;
  return { ends: isWritten2 && reg.has(found?.ran) ? found.ran : family };
}
function closedName({ reg, settings }, { facts, decision: { action, model, was }, answer: answer2 }) {
  const name = String([facts.toolInput.model, facts.definition?.model, takesVariable(reg, facts) ? settings().subagentModel : null].find(given) ?? "").trim();
  if (action !== "rewrite" || model !== was || !answer2?.model || !name || !isShut(reg, facts, name)) return null;
  const alone2 = claudeRuns(reg, facts, settings(), facts.toolInput.model);
  return (alone2 === SESSION ? facts.parent : alone2) === model ? null : name;
}
function isChanged(setup, { facts, decision, answer: answer2, ends: ends2 }) {
  const { action, model, was, effort, isHeld: isHeld2 } = decision;
  if (isHeld2 || action !== "rewrite") return isHeld2 || !!answer2?.model;
  const alone2 = surelyDecided(setup.reg, facts, setup.settings(), facts.toolInput.model)?.ran;
  const isOther = alone2 === void 0 ? model !== was : (alone2 === SESSION || alone2 === "inherit" ? mainOn(setup.reg, facts) : alone2) !== ends2;
  const isWritten2 = !!answer2?.model && goesAs(setup, facts, decision) !== facts.toolInput.model;
  return !!answer2?.dropModel || isWritten2 && isOther || !!effort && effort !== effortAt(setup, facts, null, was);
}
function exactId({ lists }, { action, model, version: id }) {
  return action === "rewrite" && id && lists.permits(model ?? "", id) ? id : null;
}
function wideId({ reg, lists, input: { parent } }, { action, model }) {
  if (action !== "rewrite" || !model || !parent?.toLowerCase().endsWith("[1m]") || reg.family(parent) !== model) return null;
  return lists.permits(model, parent) ? parent : null;
}
function redoNote({ reg }, { earlier, effortCaps, effortLock }, { noStep, effort, model, was, because, reason }, { ends: ends2, orElse }) {
  if (!noStep) return null;
  if (because?.kind === "settings") return `This redo got no step up: ${reason}.`;
  const [on, ran2] = [model || was, `This redo ran on ${orElse === void 0 && !earlier?.isMoved && ends2 || "its model"}${effort ? ` at ${effort}` : ""}`];
  const isLess = !!on && !!effort && reg.stronger(earlier?.model, on) && above(capped("max", effortCaps.get(on), effortLock)[0], effort);
  return isLess ? `${ran2}, which is less than the last run got.` : `${ran2}. The settings here and the models the user named allow no more, so the same call again brings nothing new.`;
}
function pastNote({ definition, toolInput }, { ends: ends2 }) {
  return definition?.isPast && !given(toolInput.model) ? `This project's .claude/agents holds more agent files than Model Router looks at, so it couldn't see which model this agent's file names, and the agent ran on ${ends2 ?? "its conversation's model"}. Name a model on the call to choose another.` : null;
}
function meantOf(setup, { facts }, goes) {
  const { reg, lists } = setup;
  const meant2 = meantBy(reg, facts, setup.settings(), goes);
  const { asked } = meant2;
  const isLeft2 = !!asked && (!setup.permitted().has(asked) || !setup.isReached(asked));
  const isUnsure = isLeft2 || !!asked && lists.idsOf(asked).some(([, to]) => (reg.family(to) ?? asked) !== asked);
  const version2 = isLeft2 && asked !== facts.parent ? asked : meant2.version;
  return isUnsure ? { ...meant2, version: version2, isUnsure } : meant2;
}
function sentAs(setup, facts, decision) {
  const goes = goesAs(setup, facts, decision);
  const name = surelyDecided(setup.reg, facts, setup.settings(), goes)?.name;
  if (name === SESSION) return facts.parent ?? "";
  return [goes, facts.definition?.model].includes(name) && setup.reg.has(bare(name)) ? bare(name) : "";
}
function runOf(setup, { facts, decision }) {
  const model = isFork(facts.agent, facts.definition) ? null : decision.model || decision.was;
  const as = model ? sentAs(setup, facts, decision) : model;
  return { level: decision.level, model, ...typeof as === "string" && as !== model ? { as } : {}, effort: effortAt(setup, facts, decision.effort, model), ...decision.escalatedFrom ? { isRedo: true } : {} };
}

// hooks/core/after.ts
var TYPE = /^[\w:-]{1,80}$/;
var swapped = (models) => `Model Router: this agent switched models mid-run (${models[0]} to ${models.at(-1)}), so its result needs a check before it is relied on.`;
function offerAfter(setup, call, asked) {
  const { reg, input: { options } } = setup;
  if (options.force) return null;
  const usable = setup.usable();
  const vouched = usable.filter((name) => reg.trusted(name));
  const others = (vouched.length ? vouched : usable).filter((name) => name !== asked);
  const own2 = setup.own();
  const weaker2 = others.filter((name) => !reg.stronger(name, asked)).sort((a, b) => reg.strength(b) - reg.strength(a));
  const stronger = others.filter((name) => reg.stronger(name, asked));
  const isWithin2 = (name) => own2 !== null && !reg.stronger(name, own2);
  const isOther = (model) => {
    const { ends: ends2, orElse } = routeCall(setup, { ...call, toolInput: { ...call.toolInput, model } });
    return ![ends2, orElse].includes(asked) && ends2 !== null;
  };
  const offer = [...stronger.filter(isWithin2), ...weaker2, ...stronger.filter((name) => !isWithin2(name))].find(isOther);
  return offer ? `The '${asked}' model looks unavailable here. This agent call re-issued with model: "${offer}" runs on a usable model.` + (setup.rests(asked) ? " Model Router will route around it for up to a day." : "") : null;
}
var ranOn2 = (setup, model) => setup.requested(model) ?? model;
function isOfOne(setup, one, other) {
  const family = setup.ranFamily(one);
  return !!family && family === setup.ranFamily(other);
}
var isManaged = (setup, around2, family) => managedPins(setup.input.options, around2).some((name) => [setup.known(name), setup.requested(name)].includes(family));
function strayedTo(setup, { around: around2 }, model) {
  const { reg, input: { options } } = setup;
  const family = setup.known(model);
  const where = family && bounds(reg, options, family);
  if (!where || isManaged(setup, around2, family)) return null;
  return reg.stronger(options.floor, family) && setup.isShort() ? null : `${family}, ${where}`;
}
var standsOf = (setup, world, model) => [true, false].flatMap((isNamed4) => [...setup.mayRun(model, isNamed4).keys()]).map((family) => strayedTo(setup, world, family));
function unrankedAs({ reg, input: { options } }, isTheirs) {
  const all = reg.byStrength().filter((name) => reg.trusted(name)).reverse();
  const where = all.map((name) => bounds(reg, isTheirs ? options : { ...options, floor: null }, name)).find(Boolean);
  return where ? `which counts as ${where}` : null;
}
function newerAs(setup, { projectPins }, model, turns) {
  const { sessionModel, options: { force, subagentModel, workflowModel } } = setup.input;
  const forced2 = force && ![FORCE, VARIABLE].some((name) => projectPins.has(name)) ? subagentModel : null;
  if (setup.known(model) || !isId(model) || [sessionModel, turns, forced2, workflowModel].some((name) => bare(name) === bare(model))) return null;
  const counts = unrankedAs(setup, false);
  return counts && `${plain(bare(model))}, of a family that nothing here knows, ${counts}`;
}
function toldOutside(setup, world, model, turns = null) {
  const { reg, input } = setup;
  const { vast } = world.theirs;
  if (vast) {
    const [family, seems] = [setup.known(model), unrankedAs(setup, true)];
    return !seems || family && isManaged(setup, world.around, family) ? null : `a model that nothing here tells, with too much in this folder's ${vast.join(" and ")} to work through, ${seems}`;
  }
  const { subagentModel } = input.options;
  const isTheirs = !!subagentModel && world.around.projectPins.has(VARIABLE) && !setup.known(subagentModel);
  const odd = new Map([...isTheirs ? [[bare(subagentModel), VARIABLE]] : [], ...setup.unrankable()]);
  const theirs = input.files.map(({ ids }) => ids.get(bare(model)));
  const name = [model, ...theirs].find((one) => odd.has(bare(one)));
  if (!name) {
    if (setup.known(model) || !isId(model)) return strayedTo(setup, world, setup.requestedAs(model) ?? model);
    const all = [overridesOf(input.layers, THEIRS).get(bare(model)) ?? model, ...theirs].filter((one) => one !== void 0);
    return all.map((one) => strayedTo(setup, world, one) ?? newerAs(setup, world.around, one, turns)).find(Boolean) ?? null;
  }
  const counts = unrankedAs(setup, true);
  return counts && `${unrankedText(reg, bare(name))} that ${odd.get(bare(name))} in this folder's settings may give, ${counts}`;
}
var named = (agent) => agent && TYPE.test(agent) ? `agent \`${agent}\`` : "an agent";
var stoppedText = (agent, where) => `Model Router: ${named(agent)} ran on ${where}, so it was stopped before its next tool call and its work isn't done. Nothing showed that as it started. Start the work another way, on a model inside the limits, or ask the user to change them in ${OPTIONS}.`;
var wakesText = (agent, where, isUnsure = false) => `Model Router: ${isUnsure ? "an agent's message can" : "a message would"} wake ${named(agent)} on ${where}, so this one isn't sent. ${isUnsure ? "Say in your report what that agent should be told, so that the main conversation can send it, or start" : "Start"} a new agent on a model inside the limits, with the whole task in its prompt, or ask the user to change the limits in ${OPTIONS}.`;
var ranText = (agent, where) => `Model Router: ${named(agent)} ran on ${where}. Nothing showed that as it started. Say so when you report its result.`;
function movedOutside(setup, agent, models) {
  const { reg, input: { options: { cap, floor } } } = setup;
  const start = setup.known(models[0]);
  for (const [at, model] of [...models.entries()].reverse()) {
    const family = setup.known(model);
    const asked = models[at - 1];
    if (!family || family === start || bare(asked) === bare(model)) continue;
    const where = cap && reg.stronger(family, cap) ? `above the user's max_tier (${cap})` : floor && reg.stronger(floor, family) ? `below the user's min_tier (${floor})` : null;
    if (!where) continue;
    const who = named(agent);
    if (asked && !reg.family(asked)) {
      return `Model Router: ${who} was sent to ${isPlain(asked) ? `\`${asked}\`` : "a deployment"}${setup.known(asked) ? `, which is set as ${setup.known(asked)} here,` : ""} and answered as ${family}, ${where}. Either that deployment serves ${family}, or Claude Code moved the agent along a fallbackModel chain. Say so when you report its result.`;
    }
    return `Model Router: ${who} switched ${start ? `from ${start} ` : ""}to ${family} mid-run, ${where}. Claude Code moves an agent along a fallbackModel chain when its model is overloaded, and to a fallback model when a safety classifier flags a request. Say so when you report its result.`;
  }
  return null;
}

// hooks/core/guide.ts
var LINES = [
  ["haiku", "to find one thing, read out what plainly stands in a few files or pages, or run checks and report what they print", "finding one thing, running checks"],
  ["sonnet", "to find or list every one of something, apply written rules to records or settings, sort by given criteria, answer what given files settle, check a worked-out answer, figure or quote against the files it came from, or write, move or fix something to a brief that settles the approach (for a fix, the cause too), where tests or a comparison would show a fault", "full lists, rules, clear briefs"],
  ["opus", "for all other work, a design, a review or research too", "builds, designs, reviews"]
];
var JUDGMENT = "a design or review and each part of one (a search for defects too, however mechanical, and whether a finding is real), open research, a cause nobody has found (even behind a failing test), a test suite that must catch faults nobody has seen yet, security or concurrency work, and any judgment that no written rule or brief settles";
var ownOf = (setup) => setup.reg.family(setup.input.parent) ?? setup.own();
function worksUnder(setup, open3, top) {
  const { reg } = setup;
  const own2 = ownOf(setup);
  const found = LINES.filter(([name]) => open3.includes(name) && setup.isReached(name) && reg.stronger(top, name) && !(name === "haiku" && setup.hasOldHaiku()) && (name !== "opus" || own2 === "fable"));
  const [[, finds], [, writes]] = LINES;
  const [first, ...rest] = found;
  if (first?.[0] === "sonnet") return [["sonnet", `${finds}, or ${writes}`, "finding, rules, clear briefs"], ...rest];
  if (first?.[0] === "opus") return [["opus", "to find, list or extract, to apply written rules, and for all other work, a design, a review or research too", "finding, builds, reviews"]];
  return found;
}
function weaker(setup) {
  const { reg } = setup;
  const [open3, own2] = [setup.inside(), ownOf(setup)];
  return worksUnder(setup, open3, own2 ? reg.clamp(own2, open3) : reg.strongest(open3));
}
var HEAD = "## Which model";
function guideOf(setup) {
  const { reg, input: { parent, isAliasOnly, options: { mode, force, cap, floor, subagentModel } } } = setup;
  if (mode !== "auto" || force || subagentModel && subagentModel.toLowerCase() !== "inherit") return null;
  const lines = weaker(setup);
  if (!lines.length) return null;
  const [family, own2] = [ownOf(setup), reg.data.unnamed ? "name your own model" : "leave `model` out"];
  const explores = reg.clamp(reg.modelFor("lookup"), setup.inside(), family ?? reg.strongest(setup.inside()));
  const isHaiku = lines[0][0] === "haiku";
  const hasOpus = lines.some(([name]) => name === "opus");
  const isKnown2 = (family || isAliasOnly && !parent) && !setup.hasOldHaiku() && !reg.data.rules.has("Explore");
  const isTold2 = isKnown2 && explores !== "opus" && lines.some(([name]) => name === explores);
  const finds = isTold2 ? ` The built-in \`Explore\` runs on \`${explores}\`, so don't take it for these${explores === "haiku" ? " or a full list" : ""}.` : "";
  const runs2 = reg.data.unnamed ? "" : ` An agent type with no model of its own, such as \`general-purpose\`, then runs on yours${cap || floor ? ", within the limits the user set" : ""}.`;
  const strong = family && reg.clamp(family, setup.inside());
  const agents = strong && !isAliasOnly ? ` If you are an agent on a weaker model than \`${strong}\`, name \`${strong}\` for these.` : "";
  const then = hasOpus ? `${finds} ${own2[0].toUpperCase()}${own2.slice(1)} only for work that one agent carries for hours by itself.${runs2}` : `${runs2}${reg.data.unnamed ? "" : finds}${agents}`;
  return `${HEAD}

If the user, CLAUDE.md, a skill or the agent's file names a model, use it. Otherwise ${hasOpus ? "name one of these where it is cheaper than yours and fits the work" : `${own2}, unless one of these is cheaper than yours and fits the work`}. Where you would name a cheaper model anyway, do${isHaiku ? ", but never `haiku` for a list that must be complete" : ""}.
${lines.map(([name, work]) => `- \`${name}\`: ${work}`).join("\n")}

For ${JUDGMENT}, ${hasOpus ? "name `opus`" : own2}, even where you'd name a cheaper one: what a weaker model misses there nobody else would see.${then}

If an agent's work falls short, send it again with "Redo:" in front of its \`description\` and no \`model\`: it gets a stronger model or more effort.`;
}
var GONE = 'Model Router: what stands under "Which model", beside the list of agents or in a later note, holds no longer. Choose the `model` of a call as if it weren\'t there.';
function guideNote(setup, isChange = false) {
  const guide = guideOf(setup);
  if (!guide) return isChange ? GONE : null;
  const what = `the \`model\` of an Agent call${setup.input.options.workflowModel ? "" : " and of a workflow script's `agent()`"}`;
  return `Model Router: ${isChange ? `from now on, choose ${what} by this, in place of any earlier rule under "Which model"` : `how to choose ${what}`}.

${guide}`;
}
function guideMark(setup) {
  const guide = guideOf(setup);
  return guide ? hashOf(guide) : null;
}

// hooks/core/request.ts
var FOREIGN = "(?:task-notification|command-[\\w-]+|bash-[\\w-]+|local-command-[\\w-]+|system-reminder|agent-message|pasted_content|ide_selection|ide_opened_file|terminal(?=\\s+name=)|terminal(?<=/\\s*terminal))(?![\\w-])";
var FOREIGN_TAG = new RegExp(`<(/\\s*)?${FOREIGN}[^<>]*>?`, "g");
function own(text2) {
  const tags = [...text2.matchAll(FOREIGN_TAG)];
  const [first, last] = [tags[0], tags.at(-1)];
  if (!first || !last) return [text2];
  return [text2.slice(0, first.index), ...last[1] === void 0 ? [] : [text2.slice(last.index + last[0].length)]];
}
var NO_WORDS = /```[^]*?(?:```|(?![^]))|^[ \t]*(?:[-*•]|\d{1,2}[.)])[ \t]+/gm;
var SENTENCE = /(?<=[.!?])\s+|(?<!:)\n\s*\n/;
var JOINT = /((?:[,;()\n—–]|:(?=\s))[,;:()\s—–]*|\s-{1,3}\s|\b(?:and|or|but|so|then)\b)/;
var NOT = "(?:not|never|cannot|\\w+n['’]t|(?:do|does|did|ca|wo|should)nt)";
var NO = `(?:${NOT}|no|none|nothing|nobody|without|instead of|rather than)`;
var REFUSAL = new RegExp(`\\b${NO}\\b`);
var HANGING = new RegExp(`$(?<=\\b${NOT}(?:\\s+(?:ever|(?:under|for) any \\w+))*)|(?<!\\bi )\\b(?:says?|said|told)\\b`);
var TAKEN_BACK = new RegExp(`^(?:(?:but|and) (?:it|i|my)\\b|(?:\\S+\\s+){0,3}(?:no|wait|${NOT})\\W*$)`);
var WORD = `(?!(?:${NO}|stop|i|we|you|they|which|why|how|whether|what|when|if|before|later|been|can|running|works?|costs?|sucks|fails|fewer|less|zero|that\\s+(?!(?:on|with)\\b))\\b)\\S+`;
var WORDS2 = `(?:${WORD}\\s+){0,8}?`;
var PART = `(?!(?:is|was|be|\\w+ed)\\b)${WORD}(?!\\S)`;
var THE = "(?:the|this|these|all|every|my|our)";
var WANT = "(?:i (?:want|need|would like)|i['’]?d (?:like|prefer))";
var OPENERS = new RegExp(`^(?:(?:please|pls|ok|yes|now|just|also|always|only|first|claude|this time(?! with)|from now on|let['’]?s|(?:can|could) (?:you|u)|(?:you|we) should|${WANT} (?:you to|you|to)|i['’]?d rather|instead of \\S+|/[\\w:-]+|(?:for(?:\\s+${WORD}){1,6}?|(?:if|when|once|after)(?:\\s+\\S+){0,5}?\\s+(?:fails?|pass|works?|done|green|it|that|this)(?: again)?)(?=\\s+(?:use|run|have|switch)\\b))\\s+)+`);
var VERB = "(?:do(?! nothing)|redo|review|check|verify|audit|test|fix|debug|write|rewrite|plan|design|implement|build|refactor|search|look|list|investigate|explain|handle|continue|take|make)";
var AGENT = `(?:(?:the|an?|my|our|your|both|another|two|three|several|some|multiple|\\d+)\\s+)*(?:${WORD}\\s+)?["'\`@]?(?:(?:sub)?agent|explore|plan|scout|architect|[\\w-]+:[\\w:-]+|\\w*(?:review|implement|verifi|research|test|plann|debugg|explor)er|[\\w-]+-(?:\\w*(?:er|or|expert)|architect|scientist|specialist|pro|dev|purpose))s?["'\`]?(?:\\s+(?:sub)?agents?)?`;
var ASKS = [
  `(?:use|try|pick|choose|run|spawn|start|launch|kick off|spin up|fan out|(?:go|stick|this time) with|but (?:on|with)|make it|put|get|ask|${WANT})`,
  `(?!(?:write|build|make) an?\\b)${VERB}\\s+${WORDS2}(?<!\\b(?:runs|\\w+ed|written|(?:the|an) (?:bug|issue|problem|error)s?)\\s+)(?:with|using)`,
  `(?:use|launch|start|spawn|kick off|spin up|(?:review|audit|plan)\\s+${WORDS2}(?:with|using))\\s+${AGENT}\\s+(?:on|with)`,
  `(?:run(?! into)|rerun|do(?!.{0,80} run )|redo|try|(?:put|keep|have|let|make|be sure|${WANT})(?!\\s+(?:an?|me)\\b))\\s+${WORDS2}(?:on|with|by|uses?)`,
  `(?:switch|move|change|hand|give|send|delegate|leave|assign|set|upgrade|bump|escalate|offload|pass|default|limit|restrict|dispatch|stick|go)(?!.{0,80}(?:[._][a-z]|\\b(?:me|access)\\b))\\s+${WORDS2}to`,
  `${WORDS2}(?:should|must|ha(?:s|ve) to|needs? to)(?:\\s+(?:be|run|use|on|by|\\w+ed(?: to)?|written|done))+`
].join("|");
var AFTER = "(?=\\W*$|\\s+(?:please|pls|thanks|now|here|today|again|instead|over|before|(?:when|if)(?! i\\b)|unless|until|because|since|(?:with|at) \\w+ effort|on|it['’]?s|not|this|in (?:this|parallel)|from now|as (?:the|an?)(?! (?:last|example)\\b)|(?:only )?for(?! (?:nothing|as)\\b)|to(?! (?:be|stop)\\b))\\b)";
function modelsIn(reg, prompt) {
  const names = reg.names.filter((n) => reg.trusted(n)).map(escaped).join("|");
  const named4 = new RegExp(names);
  const one = `(?:(?:only|model|latest)[\\s=]+|the\\s+(?!\\S+\\s+(?:sub)?agent)){0,3}(?:(?:an?|one|two|three|another|several|multiple|some|up to|\\d+)\\s+(?:[\\w-]+\\s+){0,2}(?=\\S+(?: [\\d.]+)?\\s+(?:sub)?agent))?["'\`*]*(?:claude[ -])?(${names})(?:[ -]\\d+(?:[.-]\\d+)*)?["'\`*]*(?!["'\`*])(?:\\s+(?:(?:sub)?agents?|model)\\b)?`;
  const ask = new RegExp(`^(?:but )?(?:(?:${ASKS})\\s+${one}${AFTER}|(?:have|let)\\s+${one}\\s+(?:${VERB}|read|go|decide|double|find|explore|research|summari[sz]e|analy[sz]e|run(?! (?:on|into)\\b))\\b)`);
  const bare2 = new RegExp(`^${one}\\s+(?:for|(?:should|must)\\s+${VERB})\\s+${THE}(?:\\s+${PART}){0,2}\\W*$|^(?:(?:on|with)\\s+)?${one}\\s+(?:please|pls|instead)\\W*$`);
  const more = new RegExp(`^(?:but )?(?:(?:${THE}\\s+${PART}\\s+)?(?:on|with|to)\\s+)?${one}(?:\\s+(?:for|to|as|on)\\s+(?:(?:${PART}\\s+)?(?:${THE}|of)\\s+)?${PART}(?:\\s+${PART})?)?\\W*$`);
  const found = [];
  let last;
  for (const sentence of own(prompt.toLowerCase()).flatMap((text2) => text2.replace(NO_WORDS, "").split(SENTENCE))) {
    if (!last && !named4.test(sentence)) continue;
    const parts = sentence.split(JOINT);
    const lastOr = parts.lastIndexOf("or");
    let isShut3 = sentence.endsWith("?") && (lastOr > 0 || !/\b(?:can|could) (?:you|u)\b/.test(sentence));
    let [isRefused, joint] = [false, ""];
    for (let i = 0; i < parts.length; i += 2) {
      const [clause, next] = [parts[i].trim(), parts[i + 1] ?? ""];
      if (!clause) {
        joint += next;
        continue;
      }
      if (last && TAKEN_BACK.test(`${joint} ${clause}`.replace(/^\W+/, ""))) found.pop();
      const isListed = /and|or/.test(joint);
      const isOpen2 = named4.test(clause) && !isShut3 && !(isRefused && (isListed || i < lastOr));
      const said = isOpen2 ? `${joint.includes("but") ? "but " : ""}${clause.replace(OPENERS, "")}` : "";
      last = (ask.exec(said) ?? (last ? more.exec(said) : null) ?? (isRefused || isListed || next === "and" ? null : bare2.exec(said)))?.slice(1).find((name) => name);
      if (last) found.push(last);
      const isRefusal = REFUSAL.test(clause);
      isShut3 ||= /^\W/.test(next) && HANGING.test(clause) || next[0] === ":" && (isRefusal || !next.includes("\n"));
      isRefused ||= isRefusal;
      joint = next;
    }
  }
  return [...new Set(found)];
}
var hasUltrathink = (prompt) => /\bultrathink\b/i.test(prompt);

// hooks/core/session.ts
var variable = ({ input: { options } }) => (options.effortLevel ?? "").toLowerCase();
var isAuto = (setup) => ["auto", "unset"].includes(variable(setup));
var isPinned = (setup) => isEffort(variable(setup)) || isAuto(setup);

// hooks/core/conversation.ts
var WHY = {
  hard: "Sonnet found a prompt too hard for a weaker model",
  named: "A prompt named a stronger model",
  plan: "A prompt came in plan mode",
  refused: "Sonnet was refused as it sorted a prompt",
  aborted: "Sonnet took too long as it sorted a prompt",
  "api-error": "Sonnet gave an error as it sorted a prompt",
  unclear: "Sonnet gave no clear answer as it sorted a prompt",
  failed: "An answer on a weaker model failed or was stopped",
  went: "A request went out without session routing"
};
var isWhy = (why) => typeof why === "string" && (why === "late" || Object.hasOwn(WHY, why));
var stayOn = (on, own2, { isFree, why } = {}) => ({ on, own: own2, ...isFree ? { isFree } : {}, ...why ? { why } : {} });
var stayIn = (raw) => isDict(raw) && isPlain(raw.on) && isPlain(raw.own) ? { stay: stayOn(raw.on, raw.own, { isFree: raw.isFree === true, why: isWhy(raw.why) ? raw.why : void 0 }) } : {};
var choiceIn = (raw) => isDict(raw) ? { choice: { ...raw.by === "person" || raw.by === "router" ? { by: raw.by } : {}, ...isPlain(raw.row) ? { row: raw.row } : {}, ...isPlain(raw.pid) ? { pid: raw.pid } : {} } } : {};

// hooks/core/notes.ts
var ROLE_AGENTS = ["scout", "implementer", "verifier", "architect", "reviewer"].map((name) => `model-router:${name}`);
var PRINCIPLE = "For AI models, clear instructions are the exact key to unlocking their potential.";
var hasPrinciple = (brief) => typeof brief === "string" && brief.includes(PRINCIPLE);
var CHECK = "Code you change is done only once a real check of it has run and passed: the project's tests or type checker, or the changed command itself, not a build or a syntax check alone. If no such check can run, report which one and why, with the command that installs what is missing, and don't call the change done. Install packages only where the brief or the project's instructions say to.";
var ASSUMED = "Report what you assumed where the brief left a choice open.";
function startNote(agent, verifyGate, isTold2) {
  if (agent.startsWith("model-router:")) return null;
  const does = agent === "general-purpose" || agent === "claude";
  return [...isTold2 ? [] : [PRINCIPLE], ...does && verifyGate ? [CHECK] : [], ...does || agent === "Plan" ? [ASSUMED] : []].join(" ") || null;
}
var skillsNote = (agent) => agent === "fork" || agent.startsWith("model-router:") ? null : PRINCIPLE;
var named2 = (value, instead) => isPlain(value) ? value : instead;
var BRIEFS = `Model Router: an agent starts from its brief alone, unless it is a fork. ${PRINCIPLE} Each brief gives the goal, the files, what done means, the check to run and how long a report to send back.`;
function isAbove(setup, model, moves = false) {
  const { reg, lists, input: { options: { cap } } } = setup;
  const [name, family, by] = [model.trim().toLowerCase(), setup.known(model), setup.byVariable()];
  if (!cap || !family || !reg.stronger(runsAs(reg, { runs: by.runs, byVariable: by }, model) ?? family, cap) || !setup.permitted().has(family)) return false;
  const id = setup.runsAs(model);
  return !id || moves && name === family || lists.permits(family, id);
}
function hookNotice(setup, where, models) {
  const model = models.find((one) => isAbove(setup, one));
  return model ? [`A hook in ${where} runs on ${named2(model, "a model")}, above the max_tier you set (${setup.input.options.cap}), which the router can't hold there. Remove its \`model\`, or lower it, or raise max_tier.`] : [];
}
function notices(setup, theirs, holds = { steps: true, hooks: false, advisor: null }) {
  const { reg, input: { sessionModel, options, options: { cap, floor, force, subagentModel, workflowModel } } } = setup;
  const crossed = crossedText(options);
  const found = crossed ? [crossed] : [];
  const model = subagentModel && subagentModel.toLowerCase() !== "inherit" ? subagentModel : null;
  if (force) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on ${model ? named2(model, "one model") : "its conversation's own model"}, whatever model a call names, so nothing can be chosen for one. ${cap || floor ? "The router refuses each one if that model is outside your limits, unless managed settings set it. " : ""}Unset it to let each agent run on the model that fits its work.`);
  } else if (model) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL ${isPlain(model) ? `is ${model}` : "is set"}, so an agent whose call and file name no model runs on it${cap || floor ? ", inside your limits" : ""}, and Claude isn't told how to choose one. Unset it to let each agent run on the model that fits its work.`);
  }
  if (workflowModel) {
    found.push(`CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on ${named2(workflowModel, "one model")}, whatever model its script names.${!(cap || floor) ? "" : holds.steps ? " The router refuses each one if that model is outside your limits, unless managed settings set it." : !bounds(reg, setup.input.options, setup.requested(workflowModel)) ? "" : " That model is outside your limits, so each of them stops here after its first request, unless managed settings set the variable. Unset it, or set it to a model inside them."}`);
  }
  if (theirs.vast) {
    found.push(`There are more models, variables or hooks in this project's ${theirs.vast.join(" and ")} than Model Router works through, so under the limits you set no agent starts here${!cap ? "" : holds.hooks ? ", and no hook that names a model runs" : ", and a hook there may run on any model"}. Look at what is in there before you go on.`);
  }
  if (!cap) return found;
  const above2 = (model2, moves = false) => isAbove(setup, model2, moves);
  const { fallback, advisor, webSearch, pages, checks } = theirs;
  const chain = fallback?.models.filter((model2) => above2(model2, true)) ?? [];
  if (chain.length) {
    found.push(`The fallbackModel chain in ${fallback.file} holds ${chain.map((model2) => named2(model2, "a model")).join(", ")}, above the max_tier you set (${cap}): a subagent whose model is overloaded can move to it. ${holds.steps ? "The router's step guard holds that request to your limits. " : ""}Lower or remove those entries, or raise max_tier.`);
  }
  const by = sessionModel && above2(sessionModel) ? theirs.session?.find(({ key, value }) => key === "agent" || setup.known(value) === setup.known(sessionModel)) : void 0;
  if (by) {
    found.push(`This session itself runs on ${named2(sessionModel, "a model")}, above the max_tier you set (${cap}), which holds agents alone, and this project's ${by.file} sets \`${by.key}\`. /model changes the model for this session.`);
  }
  if (!holds.hooks) {
    const { hooks = [] } = theirs;
    for (const file of new Set(hooks.map((one) => one.file))) found.push(...hookNotice(setup, `this project's ${file}`, hooks.filter((one) => one.file === file).map((one) => one.model)));
  }
  if (advisor && holds.advisor && (theirs.vast || above2(advisor.model))) {
    found.push(`The advisorModel in this project's ${advisor.file} is ${named2(advisor.model, "a model")}, ${theirs.vast ? "which may run on any model here" : `above the max_tier you set (${cap})`}, so the router ${holds.advisor === "out" ? "leaves it out here. To consult it, name it in your own ~/.claude/settings.json." : `turns the advisor off in this session. To consult it, name it in your own ~/.claude/settings.json and start Claude Code again.${advisor.model === "opus" ? "" : ` To consult another, start it as claude --settings '{"advisorModel": "opus"}'.`}`}`);
  } else if (advisor && above2(advisor.model)) {
    found.push(`The advisorModel in this project's ${advisor.file} is ${named2(advisor.model, "a model")}, above the max_tier you set (${cap}): a subagent consults it, which the router can't hold. Remove it, or lower it to ${cap} or below, or raise max_tier.`);
  }
  if (webSearch && above2(webSearch.model)) {
    found.push(`The CLAUDE_CODE_WEB_SEARCH_MODEL in this project's ${webSearch.file} is ${named2(webSearch.model, "a model")}, above the max_tier you set (${cap}): every ${holds.steps ? "WebSearch of the main conversation runs on it, while a subagent's is held to your limits" : "WebSearch runs on it, a subagent's too, which the router can't hold"}. Remove it, or set it to inherit or to ${cap} or below, or raise max_tier.`);
  }
  for (const [key, by2, work] of [[pages?.key, pages, "the request that reads a web page for a subagent's WebFetch runs on it"], ["CLAUDE_CODE_AUTO_MODE_MODEL", checks, "in auto mode the requests that check calls can run on it"]]) {
    if (by2 && above2(by2.model)) found.push(`The ${key} in this project's ${by2.file} is ${named2(by2.model, "a model")}, above the max_tier you set (${cap}): ${work}, which the router can't hold. Remove it, or lower it to ${cap} or below, or raise max_tier.`);
  }
  return found;
}

// hooks/core/records.ts
var DAY = 864e5;
var REDO2 = 30 * 6e4;
var KEPT = 64;
var SERVERS = 16;
var OUT = 200;
var MODEL_ERROR = /\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b/;
var NO_ACCESS = /access to the model with the specified model id/i;
var UNKNOWN_AGENT = "not found. Available agents:";
var marksAt = (all, server) => isDict(all[server]) ? all[server] : {};
function markedAt(all, server, edit) {
  const was = marksAt(all, server);
  const now = edit(was);
  return now === was ? all : newest(Object.fromEntries(Object.entries(all).filter(([name]) => name.includes(":"))), server, now, SERVERS);
}
var outAt = (mark, now) => (mark?.until ?? 0) > now;
var healthOf = (marks, now) => ({ healthy: (name) => !outAt(marks[name], now), ranAs: (name) => marks[name]?.ranAs ?? null });
var settled2 = (marks, now) => Object.fromEntries(Object.entries(marks).filter(([, mark]) => isDict(mark)).map(([name, mark]) => [name, (mark.until ?? 0) > now + DAY ? { ...mark, until: 0 } : mark]));
var around = (mark, why, now) => outAt(mark, now) ? mark : { ...mark, until: now + DAY, why };
var isModelError = (error) => !error.includes(UNKNOWN_AGENT) && (MODEL_ERROR.test(error) || NO_ACCESS.test(error));
var REPORT = /^\s*<task-notification>\s*<task-id>([^<]*)<\/task-id>(?:\s*<tool-use-id>([^<]*)<\/tool-use-id>)?(?:\s*<output-file>[^<]*<\/output-file>)?\s*<status>(\w+)<\/status>\s*<summary>([\s\S]*?)<\/summary>/;
var HANDED = /^\s*<agent-message from="([^"<>]+)">\n(?:[ \t].*\n)*\[Subagent hand-back\]/;
var isHandBack = (text2) => HANDED.test(text2);
function reported(text2) {
  const [, handed] = HANDED.exec(text2) ?? [];
  if (handed) return { agent: handed, call: null, isDone: true, error: null };
  const [, agent, call = null, status, summary] = REPORT.exec(text2) ?? [];
  if (!agent || summary === void 0) return null;
  return { agent, call, isDone: status === "completed", error: status === "failed" ? summary.slice(summary.lastIndexOf('" failed: ') + 1) : null };
}
function sentFor({ agent, call }, sent) {
  return call ?? [...sent].find(([, { agentId, name }]) => agentId !== void 0 && (agentId === agent || name === agent))?.[0] ?? null;
}
function failed(marks, name, error, now) {
  const cause = MODEL_ERROR.exec(error)?.[0] ?? "this account has no access to it";
  const fails = (marks[name]?.fails ?? 0) + 1;
  const mark = { ...marks[name], fails };
  return { ...marks, [name]: fails >= 2 ? around(mark, cause, now) : mark };
}
function ran(marks, { asked: name, version: version2, isUnsure, was }, ranAs, family, now) {
  if (!name || version2) return marks;
  const shown2 = plain(ranAs);
  const mark = marks[name];
  if (family === name) {
    return mark?.ranAs === shown2 && !mark.fails && !mark.substituted && !mark.until ? marks : { ...marks, [name]: { ...mark, ranAs: shown2, fails: 0, substituted: 0, until: 0 } };
  }
  if (family === was || isUnsure) return marks;
  const substituted = (mark?.substituted ?? 0) + 1;
  return { ...marks, [name]: substituted >= 2 ? around({ ...mark, substituted }, `ran as ${shown2} instead`, now) : { ...mark, substituted } };
}
var NO_RUNS = { out: {}, done: {} };
var newest = (table, key, value, most) => Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value]].slice(-most));
var started = (runs2, agentId, run) => ({ ...runs2, out: newest(runs2.out, agentId, run, OUT) });
var without = (runs2, calls) => ({ ...runs2, out: Object.fromEntries(Object.entries(runs2.out).filter(([id]) => !calls.includes(id))) });
function requested(runs2, agentId, at) {
  const run = runs2.out[agentId];
  if (!run) return runs2;
  const { as = run.model, isMoved: _, ...rest } = run;
  return { ...runs2, out: { ...runs2.out, [agentId]: { ...rest, ...at, noEffort: !isEffort(at.effort), ...typeof as === "string" && as !== at.model ? { as } : {} } } };
}
function ended(runs2, agentId, now, answered) {
  const { [agentId]: run, ...out } = runs2.out;
  if (!run || !answered || !run.task || !parseLevel(run.level)) return { ...runs2, out };
  const { level, model, as, isMoved, effort, noEffort, isRedo } = run;
  const recent = Object.fromEntries(Object.entries(runs2.done).filter(([, { at }]) => now - at < REDO2));
  const done = Object.entries(newest(recent, run.task, { level, model, effort, ...as === void 0 ? {} : { as }, ...isMoved ? { isMoved } : {}, ...noEffort ? { noEffort } : {}, ...isRedo ? { isRedo } : {}, at: now }, Infinity));
  const gone = done.slice(0, -1).sort(([, a], [, b]) => Number(!!a.isRedo) - Number(!!b.isRedo)).slice(0, Math.max(0, done.length - KEPT));
  return { out, done: Object.fromEntries(done.filter((entry) => !gone.includes(entry))) };
}
function lastRun(runs2, task, now) {
  const run = task === null ? void 0 : runs2.done[task];
  return run && now - run.at >= 0 && now - run.at < REDO2 ? run : null;
}
function switched(models, family) {
  const seen2 = [];
  for (const name of models.filter(isPlain)) {
    const at = seen2.findIndex((was) => isSame(was, name, family));
    if (at < 0) seen2.push(name);
    else if (!version(seen2[at], family(name) ?? "").length) seen2[at] = name;
  }
  return seen2.length > 1 ? seen2 : [];
}

// hooks/core/work.ts
var EDITS = ["Edit", "Write", "NotebookEdit"];
var SHELLS = ["Bash", "PowerShell"];
var LOOKS = ["Read", "Grep", "Glob", ...SHELLS];
var KEPT2 = 100;
var SHOWN = 8;
var PLAIN_PATH = /^[\w.@+-][\w.@+/-]{0,199}$/;
var NOT_WORK = /(?:^|\/)(?:node_modules|__pycache__|venv|target|dist|build|vendor)(?:\/|$)/i;
var MEMORY = /(?:^|\/)\.claude\/agent-memory(?:-local)?(?:\/|$)/;
var HIDDEN2 = /(?:^|\/)\.(?!github(?:\/|$))[^/]*[^./][^/]*(?:\/|$)/i;
var CODE = new RegExp("\\.(?:[cm]?[jt]sx?|vue|svelte|astro|pyi?|ipynb|rb|php|go|rs|java|kts?|scala|sbt|groovy|gradle|c|h|cc|cpp|cxx|hpp|hh|cu|mm?|swift|cs|fs|vb|(?:cs|fs|vb)proj|dart|exs?|erl|hs|mli?|clj[cs]?|lua|p[lm]|r|jl|sh|bash|zsh|fish|psm?1|bat|cmd|sql|tf|hcl|proto|graphql|gql|sol|zig|nim|sv|vhdl?|gleam|cr|elm|[fc]sx|pyx|f90|hxx|ino|nix|rkt|tcl|lisp)$|(?:^|/)(?:package\\.json|tsconfig[\\w.-]*\\.json|pyproject\\.toml|setup\\.cfg|requirements[\\w.-]*\\.txt|Cargo\\.toml|go\\.mod|CMakeLists\\.txt|pom\\.xml|composer\\.json|Gemfile|Rakefile|Makefile|justfile|Dockerfile(?:\\.(?!md$)[\\w-]+)?)$", "i");
var NO_WORK = { wrote: {} };
var isCode = (path) => CODE.test(path);
function byClock(work, now) {
  const ahead = Math.max(changedAt(work), work.settled ?? 0, work.warned ?? 0) - now;
  if (ahead <= 0) return work;
  const moved = (at) => at - ahead - 1;
  const { edited: edited2, apart, settled: settled3, warned: warned2 } = work;
  return {
    wrote: work.wrote,
    ...edited2 === void 0 ? {} : { edited: moved(edited2) },
    ...settled3 === void 0 ? {} : { settled: moved(settled3) },
    ...warned2 === void 0 ? {} : { warned: moved(warned2) },
    ...apart ? { apart: Object.fromEntries(Object.entries(apart).map(([copy, at]) => [copy, moved(at)])) } : {}
  };
}
function wrote(work, path, mtime, now, byAgent) {
  const isOpen2 = byAgent && isCode(path);
  return { ...isOpen2 ? byClock(work, now) : work, wrote: newest(work.wrote, path, mtime, KEPT2), ...isOpen2 ? { edited: now } : {} };
}
var isMemory = (path) => MEMORY.test(path);
var isWork = (path, isNew) => !NOT_WORK.test(path) && !isMemory(path) && !(isNew && HIDDEN2.test(path));
var noPrograms = (names) => ["core.fsmonitor", ...names.filter((name) => name.startsWith("filter."))].flatMap((name) => name.includes("=") ? [`--config-env=${name}=NOTHING`] : ["-c", `${name}=`]);
function namedIn(line) {
  const words2 = new Set(line.split(/[\s'"`;&|()<>=]+/).map((word2) => word2.replaceAll("\\", "/").replace(/^\.\//, "")).filter(Boolean));
  const above2 = [...words2].filter((word2) => /^(?:[/~$]|\.\.\/|[a-z]:\/)/i.test(word2));
  return (path) => path.split("/").some((_, n, parts) => words2.has(parts.slice(n).join("/"))) || above2.some((word2) => word2.endsWith(`/${path}`));
}
var unsettled = (work) => Object.entries(work.wrote).filter(([, mtime]) => mtime > (work.settled ?? 0)).map(([path]) => path);
function edited(work, now, apart) {
  if (apart === void 0) return { ...work, edited: Math.max(work.edited ?? 0, now) };
  const others = Object.entries(work.apart ?? {}).filter(([copy, at]) => copy !== apart && at > (work.settled ?? 0));
  return { ...work, apart: Object.fromEntries([...others, [apart, Math.max(work.apart?.[apart] ?? 0, now)]]) };
}
function checked(work, startedAt, apart) {
  if (apart === void 0) return { ...work, settled: Math.max(work.settled ?? 0, startedAt) };
  return { ...work, ...work.apart ? { apart: Object.fromEntries(Object.entries(work.apart).filter(([copy, at]) => copy !== apart || at > startedAt)) } : {} };
}
var warned = (work, now) => ({ ...work, warned: now });
var changedAt = ({ edited: edited2 = 0, apart = {} }) => Math.max(edited2, ...Object.values(apart));
var isUnchecked = (work) => changedAt(work) > (work.settled ?? 0);
var isUnwarned = (work) => isUnchecked(work) && changedAt(work) > (work.warned ?? 0);
var isReviewer = (agent) => /(?:^|[^a-z])review/i.test(agent.split(":").at(-1).replace(/([a-z])([A-Z])|([A-Z])(?=[A-Z][a-z])/g, "$1$3-$2"));
var ASK = "Model Router: an agent changed code and no check has passed on it since, so its report is the only word on it. Run the project's own check that covers it before the turn ends: its tests, type check or linter. A build alone, or reading it over, is no check. Where none covers it, a change to security, data, a public API or concurrency goes to model-router:reviewer, and for any other one line to the user says that it is unchecked. Work that is not finished, or that waits on the user, ends the turn with a line saying so.";
var WHOLE2 = "Only your last message is delivered here, so after the check end with your whole answer again, in the form that was asked for, and add such a line only where that form has room for it.";
var atEnd = (said, isWatched) => said.map((line) => line === ASK && !isWatched ? `${ASK} ${WHOLE2}` : line);
var EARLY = "Model Router: no check has passed on code an agent changed. Once the work is all in, run the tests, type check or linter that cover it, before your final answer.";
var isId2 = (agentId) => /^[\w-]{1,80}$/.test(agentId);
function whose(agentIds) {
  if (agentIds.length === 1) return isId2(agentIds[0]) ? `agent \`${agentIds[0]}\`` : "an agent";
  const shown2 = agentIds.filter(isId2).slice(0, SHOWN);
  const more = agentIds.length - shown2.length;
  return `${agentIds.length} agents${shown2.length ? ` (${shown2.map((id) => `\`${id}\``).join(", ")}${more ? ` and ${more} more` : ""})` : ""}`;
}
function shellNote(agentIds, files) {
  const shown2 = files.filter((file) => PLAIN_PATH.test(file)).slice(0, SHOWN);
  const more = files.length - shown2.length;
  const listed5 = shown2.length ? shown2.map((file) => `\`${file}\``).join(", ") + (more ? ` and ${more} more` : "") : `${more} whose names can't be shown here`;
  const isOne2 = agentIds.length === 1;
  return `Model Router: while ${whose(agentIds)} ran shell commands, these project files changed, and not through a file tool: ${listed5}. ${isOne2 ? "Its report" : "Their reports"} may leave them out, so count them among what changed and look at any ${isOne2 ? "its brief" : "the briefs"} didn't ask for.`;
}
function shellLine(waits, agentId, changed) {
  const files = [...changed];
  if (!files.length) return null;
  const [by, all] = [[.../* @__PURE__ */ new Set([...waits?.by ?? [], agentId])], [.../* @__PURE__ */ new Set([...waits?.files ?? [], ...files])]];
  return { line: shellNote(by, all), by, files: all };
}

// hooks/core/book.ts
var NO_BOOK = {
  switched: null,
  asked: [],
  lines: [],
  tally: { calls: 0, changed: 0, redos: 0 },
  runs: NO_RUNS,
  wants: {},
  work: NO_WORK
};
var LINES2 = 8;
var LINE = 2e3;
var ASKED = 8;
var count = (value) => Number.isSafeInteger(value) && value > 0 ? value : 0;
var numbers = (value) => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter((entry) => Number.isFinite(entry[1])));
var time = (raw, key) => Number.isFinite(raw[key]) ? { [key]: raw[key] } : {};
var isWant = (value) => isDict(value) && !!(value.effort || value.most) && [value.effort, value.most].every((effort) => effort === void 0 || isEffort(effort)) && ["boolean", "undefined"].includes(typeof value.raiseOnly);
function bookIn(raw) {
  if (!isDict(raw)) return NO_BOOK;
  const [tally2, runs2, work] = [raw.tally, raw.runs, raw.work].map((part) => isDict(part) ? part : {});
  return {
    switched: raw.switched === "auto" || raw.switched === "off" ? raw.switched : null,
    asked: (Array.isArray(raw.asked) ? raw.asked : []).filter(isPlain).slice(0, ASKED),
    ...raw.rule === null || typeof raw.rule === "string" && /^\w{1,8}$/.test(raw.rule) ? { rule: raw.rule } : {},
    ...stayIn(raw.stay),
    ...choiceIn(raw.choice),
    ...raw.isCompacted === true ? { isCompacted: true } : {},
    ...raw.isBriefed === true ? { isBriefed: true } : {},
    lines: (Array.isArray(raw.lines) ? raw.lines : []).filter((line) => typeof line === "string" && line.startsWith("Model Router: ")).map((line) => line.slice(0, LINE)).slice(-LINES2),
    tally: { calls: count(tally2.calls), changed: count(tally2.changed), redos: count(tally2.redos) },
    runs: { out: dicts(runs2.out), done: dicts(runs2.done) },
    wants: Object.fromEntries(Object.entries(isDict(raw.wants) ? raw.wants : {}).filter((entry) => isWant(entry[1]))),
    work: { ...time(work, "edited"), ...time(work, "settled"), ...time(work, "warned"), ...isDict(work.apart) ? { apart: numbers(work.apart) } : {}, wrote: numbers(work.wrote) }
  };
}
var asking = (book, reg, text2) => ({ ...book, asked: [.../* @__PURE__ */ new Set([...book.asked, ...modelsIn(reg, text2)])] });
var counted = (book, changed, isRedo) => ({ ...book, tally: { calls: book.tally.calls + 1, changed: book.tally.changed + Number(changed), redos: book.tally.redos + Number(isRedo) } });
var later = (book, line) => line && !book.lines.includes(line) ? { ...book, lines: [...book.lines, line].slice(-LINES2) } : book;
var unbriefed = ({ isBriefed: _, ...book }) => book;
var guided = (book, setup) => ({ ...book, rule: guideMark(setup) });
function atGuide(book, setup) {
  const isSame4 = book.rule === void 0 || book.rule === guideMark(setup);
  return { book: isSame4 ? book : guided(book, setup), said: isSame4 ? [] : [guideNote(setup, true)] };
}
function owed(book, verifyGate, isBack, now) {
  const work = byClock(book.work, now);
  const early = isBack && verifyGate && isUnwarned(work) && !Object.keys(book.runs.out).length;
  return { book: { ...book, lines: [], work: early ? warned(work, now) : work }, said: [...book.lines, ...early ? [EARLY] : []] };
}
var atBrief = ({ book, said }) => book.isBriefed ? { book, said } : { book: { ...book, isBriefed: true }, said: [...said, BRIEFS] };
var howStarted = (pid) => ["sh", "-c", `echo "--max-turns=\${CLAUDE_CODE_MAX_TURNS%%[!0-9]*}"
{ [ "$OS" = Windows_NT ] && powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Process -Filter ProcessId=$1).CommandLine" 2>/dev/null; } ||
  tr '\\0' ' ' 2>/dev/null <"/proc/$1/cmdline" || ps -ww -o args= -p "$1" 2>/dev/null`, "sh", pid];
async function startedAs(pid, run) {
  const told2 = await run(howStarted(pid));
  return !pid || told2.trimEnd().includes("\n") ? told2 : run(howStarted(pid));
}
var PRINTED = /[^ !#-[\]-~]+/;
function flagsIn(started2, prompts, flag) {
  const typed = [...new Set(prompts)].map((text2) => text2.split(PRINTED)).filter((pieces) => pieces.every((piece) => started2.includes(piece))).flat();
  return typed.filter((piece) => flag.test(piece)).reduce((line, piece) => line.replace(piece, ""), started2);
}
function limitsIn(started2, prompts) {
  const flags = flagsIn(started2, prompts, /--max-[\w-]{1,40}[= ][\d.]/);
  const most = (flag) => Math.min(...[...flags.matchAll(new RegExp(`--max-${flag}[= ]([\\d.]+)`, "g"))].map(([, limit]) => Number(limit)));
  return { turns: most("turns"), usd: most("budget-usd") };
}
function atStop(book, { mode, verifyGate }, isPaused, now) {
  if (mode !== "auto" || !verifyGate || isPaused || !isUnchecked(book.work)) return { book, said: [] };
  return { book: { ...book, lines: [], work: checked(byClock(book.work, now), now) }, said: [...book.lines, ASK] };
}

// classic/log.ts
import { open as openFile } from "node:fs/promises";
import { setTimeout as sleep } from "node:timers/promises";
var TAIL = 4 * 1024 * 1024;
var WHOLE3 = 48 * 1024 * 1024;
var NEAR = 1024 * 1024;
var OUTPUT = 4e4;
var LATE = 400;
var PAUSE = 20;
var CUT = /^\[Request interrupted by user/;
var MESSAGE = /"type":\s*"(?:assistant|user)"/;
var CAUSE = /"type":"(?:user|command_permissions)"|"subtype":"model_fallback"/;
var ASKED2 = /"type":"(?:user|ultrathink_effort|queued_command)"/;
var ENDS = /"type":"(?:assistant|user)"|"hookEvent":"SessionStart"/;
var failedIn = ({ steps }) => steps.filter(({ tool, isError }) => tool === "Agent" && isError).map(({ id }) => id);
async function lastLines(path, most) {
  const file = await openFile(path).catch(() => null);
  if (!file) return null;
  try {
    const { size } = await file.stat();
    const from = Math.max(0, size - most);
    const { buffer, bytesRead } = await file.read(Buffer.alloc(size - from), 0, size - from, from);
    return { lines: buffer.toString("utf8", 0, bytesRead).split("\n").slice(from ? 1 : 0), isCut: from > 0 };
  } catch {
    return null;
  } finally {
    await file.close();
  }
}
function rowOf(line) {
  try {
    const row = JSON.parse(line);
    return isDict(row) ? row : null;
  } catch {
    return null;
  }
}
function textIn(content) {
  const parts = Array.isArray(content) ? content.map((part) => isDict(part) && typeof part.text === "string" ? part.text : "") : [typeof content === "string" ? content : ""];
  const all = parts.join("\n");
  return all.length > OUTPUT ? `${all.slice(0, OUTPUT / 2)}
${all.slice(-OUTPUT / 2)}` : all;
}
async function logOf(path, since = 0, most = WHOLE3) {
  const log = { startedAt: 0, models: [], effort: null, prompts: [], steps: [], underWay: [], isOver: false };
  if (typeof path !== "string") return log;
  const open3 = /* @__PURE__ */ new Map();
  const lastEnd = /* @__PURE__ */ new Map();
  for (const line of (await lastLines(path, most))?.lines ?? []) {
    const row = MESSAGE.test(line) ? rowOf(line) : null;
    if (!row) continue;
    const at = Date.parse(String(row.timestamp));
    if (!isDict(row.message) || !(at > since) || row.type !== "assistant" && row.type !== "user") continue;
    log.startedAt ||= at;
    if (row.type === "assistant") {
      for (const [name, isAsked] of [[row.requestedModel, true], [row.message.model, false]]) if (typeof name === "string" && !name.startsWith("<")) log.models.push({ name, isAsked });
      log.effort = typeof row.effort === "string" ? row.effort : null;
    } else log.prompts.push(textIn(row.message.content));
    log.isOver = row.isApiErrorMessage === true || row.type === "user" && CUT.test(log.prompts.at(-1));
    for (const part of Array.isArray(row.message.content) ? row.message.content : []) {
      if (!isDict(part)) continue;
      if (part.type === "tool_use") open3.set(String(part.id), { id: String(part.id), tool: String(part.name), input: isDict(part.input) ? part.input : {}, at, end: Infinity, isError: false, output: "", cwd: typeof row.cwd === "string" ? row.cwd : "", message: row.message.id });
      const call = part.type === "tool_result" ? open3.get(String(part.tool_use_id)) : void 0;
      if (!call) continue;
      const { message, ...step2 } = call;
      const begun = typeof message === "string" ? Math.max(step2.at, lastEnd.get(message) ?? 0) : step2.at;
      lastEnd.set(message, at);
      log.steps.push({ ...step2, at: begun, end: at, isError: part.is_error === true, output: textIn(part.content) });
      open3.delete(String(part.tool_use_id));
    }
  }
  log.underWay = [...open3.values()];
  return log;
}
async function resolvedFor(path, agentId) {
  const { lines = [] } = typeof path === "string" ? await lastLines(path, WHOLE3) ?? {} : {};
  for (const line of lines) {
    const result = line.includes('"resolvedModel"') && line.includes(agentId) ? rowOf(line)?.toolUseResult : null;
    if (isDict(result) && result.agentId === agentId && typeof result.resolvedModel === "string") return result.resolvedModel;
  }
  return null;
}
async function causeOf(path, id) {
  for (const most of typeof path === "string" ? [NEAR, 8 * NEAR, WHOLE3] : []) {
    const part = await lastLines(path, most);
    if (!part) break;
    let [found, cause] = [null, void 0];
    for (const line of part.lines.reverse()) {
      const row = CAUSE.test(line) ? rowOf(line) : null;
      if (!row || row.isSidechain) continue;
      const { type, model } = isDict(row.attachment) ? row.attachment : {};
      if (type === "command_permissions" && model) found = { own: null };
      if (row.subtype === "model_fallback" && typeof row.originalModel === "string") found = { own: row.originalModel };
      if (row.type !== "user" || typeof row.promptId !== "string") continue;
      if (row.promptId !== id) return cause;
      cause = found;
    }
    if (!part.isCut) return cause;
  }
  return void 0;
}
async function late(read3, isWhole3) {
  for (const until = Date.now() + LATE; ; await sleep(PAUSE)) {
    const found = await read3();
    if (isWhole3(found) || Date.now() >= until) return found;
  }
}
var isWord = ({ type, commandMode, prompt }) => type === "ultrathink_effort" || type === "queued_command" && commandMode === "prompt" && hasUltrathink(JSON.stringify(prompt));
async function askedIn(path, id, call) {
  for (const most of typeof path === "string" ? [NEAR, WHOLE3] : []) {
    const { lines = [], isCut = false } = await lastLines(path, most) ?? {};
    const at = lines.reverse().findIndex((line) => line.includes(`"id":"${call}"`));
    if (at < 0) return void 0;
    let isAsked = false;
    for (const line of lines.slice(at)) {
      const row = ASKED2.test(line) ? rowOf(line) : null;
      if (!row || row.isSidechain) continue;
      if (isDict(row.attachment) && isWord(row.attachment)) isAsked = true;
      else if (row.type === "user" && typeof row.promptId === "string" && (isAsked || row.promptId !== id)) return row.promptId === id;
    }
    if (!isCut) return isAsked;
  }
  return void 0;
}
function toldBy({ lines, isCut }, known, isEnough) {
  const notes = [];
  let last = null;
  let next = "";
  for (const line of lines.reverse()) {
    if (!(last ? line.includes(`"uuid":"${next}"`) : ENDS.test(line))) continue;
    const row = rowOf(line);
    const { type, content, hookEvent } = isDict(row?.attachment) ? row.attachment : {};
    if (!row || (last ? row.uuid !== next : row.isSidechain || !(row.type === "user" || row.type === "assistant" || hookEvent === "SessionStart"))) continue;
    if (typeof row.uuid !== "string") return { last, notes, from: null };
    last ??= row.uuid;
    if (row.uuid === known) return { last, notes, from: "known" };
    if (type === "hook_additional_context") notes.push([content].flat().join("\n\n"));
    if (notes.length && isEnough(notes.at(-1))) return { last, notes, from: "note" };
    const isFirst = row.type === "user" && isDict(row.turnPosition) && row.turnPosition.turnIndex === 1;
    if (isFirst || typeof row.parentUuid !== "string") return { last, notes, from: "start" };
    next = row.parentUuid;
  }
  return { last, notes, from: last || isCut ? null : "start" };
}
async function toldIn(path, known, isEnough) {
  let told2 = { last: null, notes: [], from: null };
  for (const most of typeof path === "string" ? [NEAR, 8 * NEAR, WHOLE3] : []) {
    const part = await lastLines(path, most);
    if (!part) break;
    told2 = toldBy(part, known, isEnough);
    if (told2.from || !part.isCut) break;
  }
  return told2;
}

// classic/runs.ts
import { readdir as readdir5, readFile as readFile3, realpath as realpath3, stat as stat5 } from "node:fs/promises";
import { basename as basename4, dirname as dirname4, join as join6, resolve as resolve4 } from "node:path";

// hooks/core/agents.ts
var HEAD2 = 24e3;
var LARGEST = 1048576;
var OPENER = /^\ufeff?---[^\S\n]*\n/;
var KEY = /^(?:([A-Za-z_][\w-]*)|"([\w-]+)"|'([\w-]+)')([ \t]*):(?:[ \t]+(?![ \t])(.*))?$/;
var BLOCK = /(?:^|[: -])[|>](?:[+-]?[1-9]?|[1-9][+-])(?:[ \t]+#[^]*)?$/;
var ANCHOR = /^&([\w-]+)[ \t]+(?=[\w"'])/;
var UNSURE = "? ";
var NO_VALUE = /^(?:null|Null|NULL|~)?$/;
var BREAKS = /^(?:[,\]}&!]|[-?:](?:\s|$))/;
var NESTED = /:(?:\s|$)/;
var WORD2 = /^[A-Za-z][\w.:/@[\]-]*$/;
var NOT_TEXT = /^(?:true|false|null|yes|no|on|off|y|n)$/i;
var NUMBER = /^[-+]?(?:0x[\da-fA-F]+|0o[0-7]+|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|\.(?:inf|Inf|INF|nan|NaN|NAN))$/;
var SOURCES = { "built-in": "builtin", plugin: "plugin", projectSettings: "project", localSettings: "project" };
function cut2(text2) {
  let end = text2.length;
  while (text2[end - 1] === " " || text2[end - 1] === "	") end--;
  return text2.slice(0, end);
}
function entries(text2, isInner = false) {
  if (/[\0\r]/.test(text2)) return null;
  const [found, all, anchors] = [/* @__PURE__ */ new Map(), [], /* @__PURE__ */ new Map()];
  let last;
  let [block, first, isOver2, open3, isLow] = [-1, 0, false, "", false];
  for (const raw of text2.split("\n")) {
    const line = cut2(raw);
    if (open3) {
      if (line && !line.startsWith(" ")) return null;
      last.below.push(line);
      if (ends(open3, line)) open3 = "";
      continue;
    }
    if (!line && raw && last && (block >= 0 && !(first && last.below.length) || raw.includes("	"))) return null;
    if (!line) {
      isLow ||= block >= 0 && !!last && !last.below.length && /^[|>]/.test(last.value);
      continue;
    }
    if (last && /^[[{]/.test(last.value) && /^(?: |[\]}][\]} ]*(?:$| #))/.test(line)) {
      last.below.push(line);
      continue;
    }
    if (last && block >= 0 && indent(line) > block) {
      first ||= indent(line);
      if (isOver2 || indent(line) < first) return null;
      last.below.push(...isLow ? [""] : [], line);
      isLow = false;
      continue;
    }
    if (/^[ \t]*#/.test(line)) {
      isOver2 = block >= 0 || !!last?.value;
      continue;
    }
    isLow = false;
    const opener = BLOCK.exec(line);
    block = opener ? line.search(/[^ -]/) : -1;
    first = block ? 0 : Number(/\d/.exec(opener[0].slice(0, 4))?.[0] ?? 0);
    const key = KEY.exec(line);
    if (!key) {
      if (!last || isOver2 || /^[|>]/.test(last.value) || !/^(?: |-(?: |$))/.test(line)) return null;
      last.below.push(line);
      continue;
    }
    isOver2 = false;
    const [name, written2] = [key[1] ?? key[2] ?? key[3], key[5] ?? ""];
    if (found.has(name) && (isInner || found.get(name).below.length)) return null;
    const anchor = ANCHOR.exec(written2);
    const value = uncommented(written2.slice(anchor?.[0].length ?? 0));
    last = anchors.get(value.slice(1)) && value.startsWith("*") ? { ...anchors.get(value.slice(1)), isCut: true } : { value, isCut: value !== written2, isMarked: key[1] !== void 0 && !key[4] && !/\d/.test(name) && /[{}[\]*&#!|>%@`]|: /.test(raw.slice(raw.indexOf(":") + 2)), below: [] };
    if (anchor) anchors.set(anchor[1], last);
    found.set(name, last);
    all.push(last);
    if (/^["']/.test(value) && !ends(value[0], value.slice(1))) open3 = value[0];
  }
  if (open3 || !all.every(sound) || all.some(({ value, isCut, below: below2 }) => (isCut || isInner) && /^[^|>"'[{]/.test(value) && below2.length)) return null;
  const again = all.filter(({ value, below: below2 }) => needsQuotes(value) && !(below2.length && /^[[{]/.test(value)));
  if (again.length && all.some(({ value, below: below2 }) => /^[|>]/.test(value) || value && below2.length)) return null;
  if (again.some(({ isMarked }) => isInner || !isMarked)) return null;
  if (again.length) {
    for (const entry of all) if (entry.isCut || /^[[{]/.test(entry.value)) entry.value = isText(entry) ? `${UNSURE}text` : UNSURE;
  }
  return found;
}
var ends = (quote, line) => (quote === '"' ? /^(?:[^"\\]|\\.)*"/ : /^(?:[^']|'')*'(?!')/).test(line);
function sound({ value, below: below2 }) {
  if (BREAKS.test(value)) return false;
  if (/^["']/.test(value)) return WRITTEN2.test([value, ...below2].join("\n"));
  if (/^[[{]/.test(value)) return !below2.length || isFlow([value, ...below2].join("\n"));
  if (/^[|>]/.test(value)) return /^.(?:[+-]?[1-9]?|[1-9][+-])$/.test(value);
  if (value) return !below2.some((line, n) => NESTED.test(line) || !line.startsWith(" ") || /[ \t]#/.test(line) && n < below2.length - 1);
  const [first] = below2;
  return !first || !/^\s*-/.test(first) || below2.every((line) => /^\s*-(?:\s|$)/.test(line) ? indent(line) >= indent(first) : indent(line) > indent(first));
}
var indent = (line) => line.search(/[^ ]/);
var needsQuotes = (value) => /^[*@`%]/.test(value) || (/^[[{]/.test(value) ? !isFlow(value) : !/^["']/.test(value) && NESTED.test(value));
var STRING = /"(?:[^"\\]|\\(?:[0abt\tnvfre "/\\N_LP\n]|x[\da-fA-F]{2}|u(?![dD][89a-fA-F])[\da-fA-F]{4}|u[dD][89abAB][\da-fA-F]{2}\\u[dD][c-fC-F][\da-fA-F]{2}))*"|'(?:[^']|'')*'/;
var WRITTEN2 = new RegExp(`^(?:${STRING.source})(?:[ \\t]+#.*)?$`);
var QUOTED = /"(?:[^"\\]|\\[^])*(?:"|\\?$)|'(?:[^']|'')*'/g;
var ITEM = String.raw`(?:"" *|(?:[\w$/.~(]|-(?=[\w-]))(?:[^\0,:#[\]{}"']|:(?=[\w*/]))*)`;
var PAIR = String.raw`(?:"" *:|[\w-]+ *:(?= )) *${ITEM}`;
var FLOW = new RegExp(String.raw`\[ *(?:${ITEM}(?:, *${ITEM})*(?:, *)?)?\]|\{ *(?:${PAIR}(?:, *${PAIR})*(?:, *)?)?\}`, "g");
var DEEP = 12;
function isFlow(text2) {
  let now = text2.replace(QUOTED, (own2) => WRITTEN2.test(own2) && !/\n[^ \n]/.test(own2) ? '""' : "?").replace(/(^|[ \t\n])#.*/g, "$1\0").replace(/[ \t\n]+/g, " ").replace(/(?:\0 ?)+/g, "\0").replace(/([,[{] ?)\0|\0(?=[,\]}]|$)/g, "$1").replace(/ $/, "");
  for (let n = 0; n < DEEP && now !== '""'; n++) now = now.replace(FLOW, '""');
  return now === '""';
}
function uncommented(text2) {
  if (/^["'[{]/.test(text2)) {
    const token = TOKEN.exec(text2)?.[0];
    return token && /^[ \t]+#/.test(text2.slice(token.length)) ? token : text2;
  }
  return cut2(text2.replace(/(?:^|[ \t])#[^]*/, ""));
}
var TOKEN = new RegExp(`^(?:${STRING.source}|${/\[(?:[^[\]{}"']|"[^"\\]*"|'[^']*')*\]|\{[^[\]{}"']*\}/.source})`);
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
function word(entry, isModel = false) {
  if (!entry) return null;
  if (isModel && entry.below[0] === "") return word({ ...entry, below: entry.below.slice(1) });
  if (entry.below.length) return entry.below.length === 1 && /^(?:[|>]-)?$/.test(entry.value) ? word({ ...entry, value: entry.below[0].trim(), below: [] }) ?? void 0 : void 0;
  if (NO_VALUE.test(entry.value)) return null;
  const quoted = /^["']/.test(entry.value);
  const text2 = quoted ? entry.value.slice(1, -1) : entry.value;
  return WORD2.test(text2) && (quoted || !NOT_TEXT.test(text2)) ? text2 : void 0;
}
function headIn(raw) {
  const text2 = raw.replaceAll("\r\n", "\n");
  const opener = OPENER.exec(text2);
  if (!opener) return null;
  const rest = text2.slice(opener[0].length);
  const close = rest.indexOf("---");
  return close < 0 ? void 0 : rest.slice(0, close);
}
function nameOf(entry) {
  if (!entry) return null;
  if (!NUMBER.test(entry.value) || entry.below.length) return textOf(entry) ?? void 0;
  const number = Number(entry.value);
  return Number.isNaN(number) ? void 0 : String(number);
}
function skillIn(text2) {
  const head = headIn(text2);
  const keys = head ? entries(head) : head === void 0 ? null : /* @__PURE__ */ new Map();
  if (!keys) return { name: void 0, forks: head === void 0 || /context|\\[xuU\r\n]/.test(head) && /fork|\\[xuU\r\n]/.test(head), waits: true, typed: true, agent: void 0, model: void 0, effort: void 0 };
  const context = word(keys.get("context"));
  const typed = keys.get("disable-model-invocation");
  return {
    name: nameOf(keys.get("name")),
    forks: context === void 0 || context === "fork",
    waits: keys.has("paths"),
    typed: !!typed && (typed.value !== "false" || typed.below.length > 0),
    agent: word(keys.get("agent")),
    model: word(keys.get("model"), true),
    effort: word(keys.get("effort"))
  };
}
var [COLON, ANCHORED, ALIASED] = [/\n[ \t]*:/, /(?:^|[\s,[{:])&[\w-]/, /\*[\w-]+ *:/];
function wordsAfter(head, key) {
  const hasAnchor = ANCHORED.test(head);
  if (COLON.test(head) && head.includes("#") || hasAnchor && ALIASED.test(head)) return null;
  const search = new RegExp(String.raw`(?<![\w-])${key}["']?\s*:(?=\s*(?:[&!|>][^\s:,{}"']*\s+)*["']?\s*([^\s:,{}"']*)([ \t]+[A-Za-z])?)`, "g");
  const all = [head, spelled(head)].flatMap((text2) => [...text2.matchAll(search)].map(([, word2, more]) => ({ word: word2, isMore: !!more })));
  return hasAnchor && all.some(({ word: word2 }) => word2.startsWith("*")) ? null : all;
}
var spelled = (head) => head.replace(/\\(?:\\|x([\da-fA-F]{2})|u([\da-fA-F]{4})|U0{3}([\da-fA-F]{5})|\n[ \t]*)/g, (own2, ...codes) => {
  const code = codes.slice(0, 3).find(Boolean);
  return code ? String.fromCodePoint(parseInt(code, 16)) : own2 === "\\\\" ? own2 : "";
});
function modelsIn2(head) {
  const all = wordsAfter(head, "model")?.filter(({ word: word2, isMore }) => word2 && !isMore && word2.toLowerCase() !== "inherit");
  return all ? [...new Set(all.map(({ word: word2 }) => word2))] : null;
}
var mayName = (head, name) => wordsAfter(head, "name")?.some(({ word: word2 }) => loose(name).startsWith(loose(word2))) ?? loose(spelled(head)).includes(loose(name));
function agentIn(path, text2) {
  const head = headIn(text2);
  const keys = head ? entries(head) : /* @__PURE__ */ new Map();
  const [name, model, effort] = [keys ? ownName(keys.get("name")) : void 0, keys ? word(keys.get("model"), true) : void 0, keys ? word(keys.get("effort")) : void 0];
  const inherits = model?.toLowerCase() === "inherit";
  const among2 = model === void 0 && modelsIn2(head);
  const isDescribed = keys ? isText(keys.get("description")) : void 0;
  return {
    length: head === void 0 ? text2.length : head?.length ?? 0,
    stem: path.split(/[\\/]/).at(-1).replace(/\.md$/i, ""),
    name,
    ...name === void 0 ? { may: (other) => mayName(head, other) } : {},
    description: textOf(keys?.get("description")),
    isSound: isWhole2(keys),
    isSure: !!keys && isDescribed === true && isLoaded(keys),
    isSkipped: isDescribed === false,
    definition: {
      model: inherits ? null : model ?? null,
      inherits,
      effort: effort ?? null,
      ...model === void 0 ? { modelUnread: true } : {},
      ...among2 ? { among: among2 } : {},
      ...effort === void 0 ? { effortUnread: true } : {}
    }
  };
}
function isText(entry) {
  if (!entry) return false;
  const { value, below: below2 } = entry;
  if (!value && below2.length) {
    const first = uncommented(below2[0].trim());
    const isQuoted = /^["']/.test(first);
    if (/^(?:[-?](?:\s|$)|[[{])/.test(first) || (isQuoted ? KEY : NESTED).test(first)) return false;
    if (below2.length === 1) return BREAKS.test(first) || isQuoted && !WRITTEN2.test(first) ? void 0 : isText({ ...entry, value: first, below: [] });
    if (below2.some((line) => /^\s*-(?:\s|$)/.test(line) || NESTED.test(line))) return void 0;
  }
  if (value === UNSURE) return void 0;
  if (/^[[{]/.test(value)) return false;
  if (!value || /^[|>]/.test(value) || below2.length) return below2.length > 0 || (value.includes("+") ? void 0 : false);
  if (/^["']/.test(value)) return value.length > 2;
  if (NO_VALUE.test(value) || /^(?:true|True|TRUE|false|False|FALSE)$/.test(value) || NUMBER.test(value)) return false;
  return NOT_TEXT.test(value) ? void 0 : true;
}
function ownName(entry) {
  if (!entry || NO_VALUE.test(entry.value) && !entry.below.length) return null;
  const text2 = isText(entry) ? textOf(entry) : null;
  return text2 === null ? void 0 : text2.startsWith("-") || text2.normalize("NFKC").includes(":") || text2.length > 256 ? null : text2;
}
function nameIn(text2, isWhole3 = false) {
  const head = headIn(text2);
  if (typeof head !== "string") return isWhole3 ? null : head;
  const keys = entries(head);
  return !keys ? void 0 : isText(keys.get("description")) === false ? null : ownName(keys.get("name"));
}
function itemsOf(below2) {
  const items = [];
  for (const line of below2) {
    const isFirst = indent(line) === indent(below2[0]);
    if (isFirst !== /^ *- /.test(line) && (isFirst || !items.length)) return null;
    if (isFirst) items.push([line.replace("-", " ")]);
    else items.at(-1).push(line);
  }
  return items;
}
function inner(lines) {
  const at = indent(lines[0] ?? "");
  return lines.every((line) => indent(line) >= at) ? entries(lines.map((line) => line.slice(at)).join("\n"), true) : null;
}
var isTaken = (entry) => sound(entry) && (!/^[[{]/.test(entry.value) || isFlow([entry.value, ...entry.below].join("\n")));
var isWhole2 = (keys, depth = 0) => !!keys && depth < DEEP && [...keys.values()].every((entry) => entry.value ? entry.value.startsWith(UNSURE) || isTaken(entry) : !entry.below.length || areWhole(entry.below, depth + 1));
function areWhole(below2, depth) {
  const isAlone = (item) => item.length === 1 && !KEY.test(item[0].trim());
  const isOne2 = (value, more = []) => isTaken({ value, below: more }) && !needsQuotes(value);
  const isTextBelow = ([line = "", ...more]) => {
    const [first, value] = [line.trim(), uncommented(line.trim())];
    return !KEY.test(first) && !/^[|>]/.test(first) && (!more.length || value === first) && isOne2(value, more);
  };
  return itemsOf(below2)?.every((item) => isAlone(item) ? isOne2(uncommented(item[0].trim())) : isWhole2(inner(item), depth)) ?? (isTextBelow(below2) || isWhole2(inner(below2), depth));
}
var HOOKS = new Map(Object.entries({ command: ["command"], prompt: ["prompt"], agent: ["prompt"], http: ["url"], mcp_tool: ["server", "tool"] }));
var isWritten = (entry) => isText(entry) === true || /^(?:""|'')$/.test(entry?.value ?? "");
var isWord2 = (text2) => !needsQuotes(uncommented(text2.trim())) && isWritten({ value: uncommented(text2.trim()), isCut: false, isMarked: false, below: [] });
var areWords = ({ value, below: below2 }) => below2.length ? !!itemsOf(below2)?.every((item) => item.length === 1 && isWord2(item[0])) : value === "[]" || /^\[/.test(value) && value.slice(1, -1).split(",").every(isWord2);
var areNamed = ({ value, below: below2 }) => below2.length ? [...inner(below2)?.values() ?? [void 0]].every(isWritten) : value === "{}" || /^\{/.test(value) && value.slice(1, -1).split(",").every((part) => isWord2(part.replace(/^[^:]*:/, "")));
var KINDS = [
  [/^(?:type|matcher|command|prompt|server|tool|if|statusMessage|model)$/, isWritten],
  [/^rewake(?:Message|Summary)$/, (entry) => isText(entry) === true],
  [/^hooks$/, () => true],
  // looked at by itself
  [/^url$/, ({ value }) => /^["']?https?:\/\/./.test(value)],
  [/^(?:once|async|asyncRewake|continueOnBlock)$/, ({ value }) => /^(?:true|false)$/.test(value)],
  [/^timeout$/, ({ value }) => NUMBER.test(value) && Number(value) > 0],
  [/^shell$/, ({ value }) => /^(?:bash|powershell)$/.test(value)],
  [/^(?:args|allowedEnvVars)$/, areWords],
  [/^headers$/, areNamed],
  [/^input$/, ({ value, below: below2 }) => below2.length ? !!inner(below2) : value.startsWith("{")]
];
var areAll = ({ value, below: below2 }, passes) => below2.length ? !!itemsOf(below2)?.every((item) => {
  const keys = inner(item);
  return !!keys && [...keys].every(([key, entry]) => KINDS.some(([named4, isKind]) => named4.test(key) && isKind(entry))) && passes(keys);
}) : value === "[]";
var DECIDING = /(?:PreToolUse|PermissionRequest)["']? *:/i;
function isLoaded(keys) {
  const { hooks, ...others } = Object.fromEntries(keys);
  const holds = ({ value, below: below2 }, mark) => [/^[[{]/.test(value) ? value : "", ...below2].some((text2) => mark.test(text2));
  if (!isWhole2(keys) || Object.entries(others).some(([name, entry]) => DECIDING.test(`${name}:`) || holds(entry, DECIDING) || holds(entry, /hooks["']? *:/))) return false;
  if (!hooks?.below.length || hooks.value) return !hooks || !hooks.below.length && (NO_VALUE.test(hooks.value) || /^\{ *\}$/.test(hooks.value));
  const isHook = (keys2) => !!HOOKS.get(word(keys2.get("type")) ?? "")?.every((key) => isWritten(keys2.get(key)));
  return [...inner(hooks.below) ?? [["hooks", hooks]]].every(([name, event]) => name !== "hooks" && /^ *-|^$/.test(event.below[0] ?? "") && !holds(event, DECIDING) && (!DECIDING.test(`${name}:`) || !event.value && !event.below.length || areAll(event, (group) => !!group.get("hooks") && areAll(group.get("hooks"), isHook))));
}
function defines(text2, name, isSure = false) {
  const own2 = nameIn(text2);
  if (own2 !== void 0 && own2 !== name) return false;
  if (own2 !== void 0) {
    const keys = entries(headIn(text2));
    return isSure && !isLoaded(keys) ? void 0 : isText(keys.get("description"));
  }
  const head = headIn(text2);
  return head === void 0 || mayName(head, name) ? void 0 : false;
}
function leafIn(text2, stem) {
  const head = headIn(text2);
  const keys = head ? entries(head) : null;
  const name = keys?.get("name");
  if (!isWhole2(keys)) return void 0;
  return !name || NO_VALUE.test(name.value) && !name.below.length ? stem : isText(name) ? textOf(name) ?? void 0 : void 0;
}
var loose = (name) => name.normalize("NFKC").toLowerCase().replace(/[\p{White_Space}\p{Pd}_]/gu, "");
var isOf = (file, leaf, isPlugin = false) => isPlugin ? file.name === leaf || file.stem === leaf : !file.isSkipped && (file.name === leaf || !!file.may?.(leaf));
function definitionAmong(agent, offer, folders) {
  const source = SOURCES[offer.source] ?? "user";
  const leaf = agent.split(":").at(-1);
  if (source === "builtin") return { source, name: agent, model: null, effort: null };
  const named4 = folders.map((files) => files.filter((file) => isOf(file, leaf, source === "plugin")));
  const plain3 = (text2) => text2.replaceAll("\\n", "\n").trim();
  const offered2 = offer.description === null ? null : plain3(offer.description);
  const last = (files) => files.some(({ isSure }) => isSure || source === "plugin");
  const nearest = (fits2) => {
    const own2 = named4.map((files) => files.filter((file) => fits2(file.description))).filter((files) => files.length);
    const end = own2.findIndex(last);
    return own2.length ? own2.slice(0, end < 0 ? void 0 : end + 1).flat() : void 0;
  };
  const near = nearest((own2) => offered2 === null || own2 !== null && plain3(own2) === offered2) ?? nearest((own2) => own2 === null) ?? [];
  const isKnown2 = near.every((file) => file.name !== void 0 || source === "plugin");
  const fits = (isKnown2 ? near : named4.flat().filter((file) => near.includes(file) || file.description === null || offered2 === null)).map(({ definition, isSound }) => !isSound && source === "plugin" ? { model: null, effort: null, modelUnread: true, effortUnread: true } : definition);
  const [first, ...others] = fits;
  const alike2 = others.every((other) => ["model", "inherits", "effort", "among", "modelUnread", "effortUnread"].every((key) => String(other[key]) === String(first[key])));
  if (first && alike2 && isKnown2) return { ...first, source, name: leaf };
  const models = fits.flatMap(({ model, modelUnread, among: among2 }) => modelUnread ? among2 ?? [] : model ?? []);
  return { ...unseen(agent, source), ...first && !fits.some(({ modelUnread, among: among2 }) => modelUnread && !among2) ? { among: models } : {} };
}
var definitionOf = (agent, offer, files) => definitionAmong(agent, offer, [files.map(({ path, text: text2 }) => agentIn(path, text2))]);

// hooks/core/world.ts
var SEARCH = "CLAUDE_CODE_WEB_SEARCH_MODEL";
var CHECKS = "CLAUDE_CODE_AUTO_MODE_MODEL";
var QUICK = "ANTHROPIC_SMALL_FAST_MODEL";
var CHOOSERS = ["ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_MODEL"];
var isRead = (name, value) => name !== "ANTHROPIC_DEFAULT_MODEL" || !["default", "inherit", "opusplan", "haiku"].includes(bare(value));
var pinOf = (family) => `ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`;
var PINS = [FORCE, VARIABLE, WORKFLOW, EFFORT, LEVEL];
var OWN_FORM = ["BEDROCK", "MANTLE"].map((name) => `CLAUDE_CODE_USE_${name}`);
var STAYS_BLOCKED = [...OWN_FORM, "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_USE_VERTEX"];
var CLOUDS = [...STAYS_BLOCKED, "CLAUDE_CODE_USE_ANTHROPIC_AWS", "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD"];
var PREFIX = "ANTHROPIC_BEDROCK_REGION_PREFIX";
var REGION = ["AWS_REGION", "AWS_DEFAULT_REGION"];
var URL_ = "ANTHROPIC_BASE_URL";
var SERVER = {
  CLAUDE_CODE_USE_BEDROCK: ["ANTHROPIC_BEDROCK_BASE_URL", ...REGION],
  CLAUDE_CODE_USE_MANTLE: ["ANTHROPIC_BEDROCK_MANTLE_BASE_URL", ...REGION],
  CLAUDE_CODE_USE_FOUNDRY: ["ANTHROPIC_FOUNDRY_BASE_URL", "ANTHROPIC_FOUNDRY_RESOURCE"],
  CLAUDE_CODE_USE_VERTEX: ["ANTHROPIC_VERTEX_BASE_URL", "CLOUD_ML_REGION"],
  CLAUDE_CODE_USE_ANTHROPIC_AWS: ["ANTHROPIC_AWS_BASE_URL", ...REGION],
  CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD: ["ANTHROPIC_GOOGLE_CLOUD_BASE_URL", "ANTHROPIC_GOOGLE_CLOUD_LOCATION"]
};
var VARIABLES = [...PINS, ...CLOUDS, PREFIX, URL_, ...new Set(Object.values(SERVER).flat()), SEARCH, CHECKS, QUICK, ...CHOOSERS, ...TIERS.map(pinOf), "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"];
var FILES = { project: ".claude/settings.json", local: ".claude/settings.local.json" };
var OVERRIDES = "model-router.json";
var [OWN_MAX, PROJECT_MAX] = [4 * 1024 * 1024, 64 * 1024];
function overrideOf(text2) {
  if (!text2?.trim()) return void 0;
  try {
    return JSON.parse(text2.replace(/^\uFEFF/, ""));
  } catch {
    return null;
  }
}
function parsed(text2) {
  try {
    const found = JSON.parse(text2 ?? "{}");
    return isDict(found) ? found : {};
  } catch {
    return {};
  }
}
var slashed = (path) => (/^(?:[A-Za-z]:|\\\\)/.test(path) ? path.replaceAll("\\", "/") : path).replace(/(?<=[^/:])\/+$/, "");
var isWindows = (path) => /^(?:[A-Za-z]:|\/\/)/.test(path);
var pathIn = (root, path) => isWindows(root) ? slashed(path.replace(/^\/([A-Za-z])(?=\/)/, "$1:").replaceAll("\\", "/")) : slashed(path);
var isShort = (short, long) => {
  const start = /^([^~]{1,6})~\d+(?:\.|$)/.exec(short)?.[1];
  return start !== void 0 && long.replace(/[ .]/g, "").startsWith(start);
};
function isAlike(one, other) {
  const [a, b] = [one.toLowerCase(), other.toLowerCase()];
  return a === b || isShort(a, b) || isShort(b, a);
}
function under(path, top) {
  const holder = top.replace(/\/$/, "");
  if (path === top) return "";
  if (!top) return null;
  if (path.startsWith(`${holder}/`)) return path.slice(holder.length + 1);
  if (!isWindows(path) || !isWindows(top)) return null;
  for (let [at, its] = [0, 0]; ; ) {
    const [end, itsEnd] = [path.indexOf("/", at), holder.indexOf("/", its)];
    if (!isAlike(path.slice(at, end < 0 ? void 0 : end), holder.slice(its, itsEnd < 0 ? void 0 : itsEnd))) return null;
    if (itsEnd < 0) return end < 0 ? "" : path.slice(end + 1);
    if (end < 0) return null;
    [at, its] = [end + 1, itsEnd + 1];
  }
}
var isSame3 = (one, other) => under(one, other) === "";
var joined = (folder, path) => `${folder.replace(/\/$/, "")}/${path}`;
var cloudsIn = (env) => CLOUDS.filter((name) => truthy(env.get(name)));
function serverOf({ env, settings }) {
  const clouds = cloudsIn(env);
  const gateway = ["policy", "user"].map((source) => settings[source]).map((read3) => isDict(read3) ? read3.forceLoginGatewayUrl : null).find((url) => typeof url === "string" && url);
  const chosen2 = clouds.length ? clouds.map((name) => SERVER[name].map((one) => env.get(one)).find(Boolean)) : [gateway ?? env.get(URL_)];
  const address2 = chosen2.map((one) => String(one ?? "").trim().toLowerCase().replace(/[?#][^]*/, "").replace(/\/\/[^/]*@/, "//").replace(/(?<!\/)\/+$/, "")).join(" ");
  const provider = clouds.map((name) => name.slice("CLAUDE_CODE_USE_".length).toLowerCase()).join("+");
  return `${provider || "anthropic"}:${hashOf(address2 === "https://api.anthropic.com" ? "" : address2)}`;
}
var MINE = ["user", "flag", "policy"];
var NAMING = ["model", "fallbackModel", "advisorModel", "modelOverrides", "modelSettings"];
var textsIn = (value) => typeof value === "string" ? [value] : value && typeof value === "object" ? Object.entries(value).flatMap(([key, one]) => [key, ...textsIn(one)]) : [];
function countsAs(reg, families, { cap, floor }) {
  const inside = families.filter((family) => !(cap && reg.stronger(family, cap)) && !reg.stronger(floor, family));
  const counted2 = reg.byStrength(inside.length ? inside : families);
  const most = counted2.at(-1);
  return { family: floor && !cap && inside.length ? counted2[0] : most, most };
}
var [ENTRIES2, CHARS2] = [1e3, 1e5];
function isVast(read3) {
  let [entries2, chars] = [0, 0];
  const holds = (value, depth) => {
    if (typeof value === "string") return (chars += value.length) > CHARS2;
    if (!value || typeof value !== "object" || !depth) return false;
    const keys = Object.keys(value);
    entries2 += keys.length;
    return entries2 > ENTRIES2 || keys.some((key) => holds(key, 0) || holds(value[key], depth - 1));
  };
  return ["env", "hooks", LIST, "deniedModels", ...NAMING].some((key) => holds(read3[key], 4));
}
function worldOf(raw, isBounded = true) {
  const { env, now } = raw;
  const large = THEIRS.filter((source) => isBounded && isDict(raw.settings[source]) && isVast(raw.settings[source]));
  const settings = Object.fromEntries(Object.entries(raw.settings).filter(([source, read3]) => isDict(read3) && !large.includes(source)));
  const sets = Object.fromEntries(PRECEDENCE.map((source) => {
    const { env: found = {} } = settings[source] ?? { env: null };
    const given2 = isDict(found) ? Object.entries(found).map(([name, value]) => [raw.anyCase ? name.toUpperCase() : name, value]) : null;
    return [source, given2 && new Map(given2.filter(([name, value]) => isRead(name, value)))];
  }));
  const text2 = (source, name) => asText(sets[source]?.get(name));
  const live = (name) => !!env.get(name);
  const byProject = (name) => !text2("policy", name) && !text2("flag", name) && THEIRS.some((source) => !sets[source] || ![void 0, null, ""].includes(sets[source].get(name)));
  const theirOwn = [...env].filter(([name, value]) => !THEIRS.some((source) => text2(source, name) === value)).map(([, value]) => value);
  const whole = build(raw.files.shipped, raw.files.user, raw.files.project, textsIn([raw.sessionModel, theirOwn, MINE.map((source) => NAMING.map((key) => settings[source]?.[key]))]));
  const options = optionsOf(whole.registry, { ...raw.options, ...whole.own }, env, raw.switched ?? null);
  if (large.length && !(options.cap || options.floor)) return worldOf(raw, false);
  const config = options.cap || options.floor ? { ...whole, registry: whole.registry.own() } : whole;
  const layered = /* @__PURE__ */ new Map();
  const layerIn = (read3) => layered.get(read3) ?? layered.set(read3, layerOf(read3, read3 === settings.policy)).get(read3);
  const layers = Object.fromEntries(Object.entries(settings).map(([source, read3]) => [source, layerIn(read3)]));
  const pins = /* @__PURE__ */ new Map(), ownPins = /* @__PURE__ */ new Map();
  const written2 = /* @__PURE__ */ new Map(), cut3 = /* @__PURE__ */ new Map();
  const declare = (model, family) => {
    if (typeof model !== "string" || !model.trim() || MODES.includes(bare(model))) return;
    const says = config.registry.family(model) ?? family;
    for (const [names, name] of [[written2, model.trim().toLowerCase()], [cut3, bare(model)]]) names.set(name, (names.get(name) ?? /* @__PURE__ */ new Set()).add(says));
  };
  for (const source of MINE) {
    const map = settings[source]?.modelOverrides;
    for (const [id, to] of Object.entries(isDict(map) ? map : {})) {
      const family = config.registry.family(id);
      if (family) declare(to, family);
    }
  }
  for (const family of config.registry.names) {
    const [name, value] = [pinOf(family), env.get(pinOf(family))];
    if (!value) continue;
    pins.set(family, value);
    const theirs2 = byProject(name);
    const mine = theirs2 ? text2("user", name) : value;
    if (!mine) continue;
    ownPins.set(family, mine);
    declare(mine, family);
  }
  const declared = new Map([...written2, ...[...cut3].filter(([name]) => !written2.has(name))].map(([name, families]) => [name, countsAs(config.registry, [...families], options)]));
  const files = (raw.apart ?? THEIRS.map((source) => settings[source])).filter(isDict).filter((read3) => !isBounded || !isVast(read3)).map(layerIn);
  const whose2 = new Map([LIST, MAPS, ...config.registry.names.map(pinOf)].flatMap((name) => {
    const found = THEIRS.filter((source) => name === LIST ? layers[source]?.allow : name === MAPS ? layers[source]?.given.size : text2(source, name));
    return found.length ? [[name, `this folder's ${found.map((source) => FILES[source]).join(" and ")}`]] : [];
  }));
  const named4 = { ...settings, ...Object.fromEntries(large.map((source) => [source, { advisorModel: raw.settings[source].advisorModel }])) };
  const theirs = { ...theirsIn(env, named4, layers, sets), ...large.length ? { vast: large.map((source) => FILES[source]) } : {} };
  const chosen2 = [...declared.keys(), ...MINE.flatMap((source) => [settings[source]?.model, ...CHOOSERS.map((name) => text2(source, name))]), ...CHOOSERS.map((name) => byProject(name) || !isRead(name, env.get(name)) ? null : env.get(name))];
  const ownNames = new Set(chosen2.flatMap((name) => typeof name === "string" && name ? [bare(name)] : []));
  const isNamed4 = ownNames.size > 0 || pins.size > 0 || PRECEDENCE.some((source) => !settings[source] || !!settings[source].model || CHOOSERS.some((name) => text2(source, name)));
  const isTheirs = (family) => !!family && !config.registry.trusted(family);
  const isGateway = ["policy", "user"].some((source) => settings[source]?.forceLoginMethod === "gateway" || !!settings[source]?.forceLoginGatewayUrl);
  const clouds = cloudsIn(env);
  const isOwnForm = clouds.some((name) => OWN_FORM.includes(name));
  return {
    config,
    options,
    layers,
    theirs,
    around: {
      managed: new Set(PINS.filter((name) => live(name) && text2("policy", name))),
      policyUnread: !sets.policy,
      // Claude Code takes WORKFLOW from no project (measured on 2.1.357), so the value it has is the person's.
      projectPins: new Set(PINS.filter((name) => name !== WORKFLOW && live(name) && byProject(name))),
      // A modelOverrides entry in one that wasn't read could move a model outside the limits.
      unread: THEIRS.filter((source) => !settings[source]).map((source) => `${FILES[source]} (${large.includes(source) ? "too much in it" : "not read"})`)
    },
    // Nothing tells who chose the model that the calling agent runs on, so a project says nothing of what that name stands for.
    from: (at) => ({
      ownNames,
      isNamed: isNamed4,
      config: isTheirs(config.registry.family(at.parent)) ? { ...config, registry: config.registry.own() } : config,
      options,
      layers,
      files,
      whose: whose2,
      pins,
      ownPins,
      declared,
      isCloud: isGateway || !!clouds.length,
      isOwnForm,
      ...regionOf(env),
      onMantle: truthy(env.get("CLAUDE_CODE_USE_MANTLE")),
      staysBlocked: clouds.some((name) => STAYS_BLOCKED.includes(name)),
      ...at,
      health: healthOf(raw.marks, now)
    })
  };
}
function regionOf(env) {
  if (!truthy(env.get("CLAUDE_CODE_USE_BEDROCK"))) return { ownForm: MANTLE, area: null };
  const [chosen2, region] = [env.get(PREFIX) ?? "", REGION.map((name) => env.get(name) ?? "").find((value) => /^[\w-]+$/.test(value))];
  const [part, gov] = region?.split("-") ?? [];
  const usual = !region ? null : `${gov === "gov" ? "us-gov" : { us: "us", eu: "eu", ap: "apac" }[part] ?? "global"}.${MANTLE}`;
  const ownForm = gov !== "gov" && /^(?:us|eu|apac|jp|au|global)$/.test(chosen2) ? `${chosen2}.${MANTLE}` : usual;
  return { ownForm, area: areaOf(usual) ?? areaOf(ownForm) };
}
function hookModels(hooks, kinds = ["agent", "prompt"]) {
  const list = (value) => Array.isArray(value) ? value : [];
  const all = Object.values(isDict(hooks) ? hooks : {}).flatMap(list).flatMap((group) => isDict(group) ? list(group.hooks) : []);
  return all.flatMap((hook) => isDict(hook) && kinds.includes(hook.type) && typeof hook.model === "string" ? [hook.model] : []);
}
function theirsIn(env, settings, layers, sets) {
  const found = (read3) => {
    for (const source of PRECEDENCE) {
      const value = read3(source);
      if (value === null || value === void 0) continue;
      return source === "project" || source === "local" ? { value, file: FILES[source] } : null;
    }
    return null;
  };
  const text2 = (value) => typeof value === "string" ? value : null;
  const chain = found((source) => layers[source]?.fallback);
  const own2 = text2(settings.local?.advisorModel) ?? text2(settings.project?.advisorModel);
  const advisor = own2 === text2(settings.user?.advisorModel) ? null : found((source) => source === "flag" && settings.flag?.advisorModel === own2 ? null : text2(settings[source]?.advisorModel));
  const variable2 = (name) => {
    const by = found((source) => text2(sets[source]?.get(name)));
    return by && by.value === env.get(name) ? { model: by.value, file: by.file } : null;
  };
  const [search, checks] = [variable2(SEARCH), variable2(CHECKS)];
  const key = env.get(QUICK) ? QUICK : pinOf("haiku");
  const pages = variable2(key);
  const setter = (key2, read3) => {
    const by = found((source) => text2(read3(source)));
    return by ? [{ key: key2, value: by.value, file: by.file }] : [];
  };
  const session = [
    ...setter("model", (source) => settings[source]?.model),
    ...setter("agent", (source) => settings[source]?.agent),
    ...CHOOSERS.flatMap((name) => setter(name, (source) => sets[source]?.get(name)))
  ];
  const hooks = ["project", "local"].flatMap((source) => hookModels(settings[source]?.hooks).map((model) => ({ model, file: FILES[source] })));
  return {
    ...chain ? { fallback: { models: chain.value, file: chain.file } } : {},
    ...advisor ? { advisor: { model: advisor.value, file: advisor.file } } : {},
    ...search ? { webSearch: search } : {},
    ...pages ? { pages: { key, ...pages } } : {},
    ...checks ? { checks } : {},
    ...session.length ? { session } : {},
    ...hooks.length ? { hooks } : {}
  };
}

// hooks/core/checks.ts
var words = (text2) => new Set(text2.trim().split(/\s+/));
var wordsBy = (lists) => new Map(Object.entries(lists).map(([tool, list]) => [tool, words(list)]));
var RUNNERS = words(`pytest py.test unittest tox nox jest vitest mocha rspec phpunit ctest tsc mypy pyright ruff eslint flake8 pylint
  rubocop basedpyright bandit behave ava jasmine oxlint stylelint vue-tsc svelte-check staticcheck gotestsum ginkgo govulncheck
  standardrb brakeman cucumber phpstan psalm phpcs pest ktlint detekt clang-tidy cppcheck swiftlint hlint shellcheck bats tflint hadolint
  actionlint yamllint markdownlint markdownlint-cli2 invoke-pester prove busted tsgo`);
var SUBCOMMANDS = wordsBy({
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
  forge: "test",
  hardhat: "test",
  "wasm-pack": "test",
  gleam: "test check",
  lein: "test check",
  "golangci-lint": "run",
  rebar3: "eunit ct dialyzer",
  astro: "check",
  nuxi: "typecheck",
  nuxt: "typecheck"
});
var NOT_CHECKS = wordsBy({
  ruff: "clean rule linter config version server analyze help format",
  tox: "list l config c quickstart q depends de devenv d",
  vitest: "list init bench",
  mocha: "init",
  jasmine: "init examples",
  ava: "reset-cache",
  ginkgo: "bootstrap generate build outline labels unfocus version help",
  phpstan: "clear-result-cache dump-parameters diagnose",
  swiftlint: "rules reporters docs generate-docs baseline version"
});
var TASK_FIRST = words("cargo go dotnet swift mix deno bazel bazelisk flutter dart rails manage.py artisan hatch stack cabal meson terraform task mage");
var TASK_ANY = words("make gmake just mvn mvnw gradle gradlew rake sbt zig turbo nx lerna xcodebuild ninja");
var PACKAGES = words("npm pnpm yarn bun composer");
var FOREACH = words("--include --exclude --from -j --jobs");
var SHELLS2 = words("sh bash zsh dash ksh");
var RUNS_FILES = words("tsx ts-node bun deno go perl lua julia Rscript java swift");
var WRAPPERS = new Map([
  ...[...words(`sudo env time nice nohup stdbuf npx pnpx bunx uvx nyc c8 if then else elif do while until ! { command exec eval watch xvfb-run cross-env
    caffeinate unbuffer chronic ionice arch poe xargs`)].map((name) => [name, 0]),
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
var RUNS_TASKS = /^(?!docker|podman)(?:poe|\S+ (?:run|task))$/;
var TAKES = wordsBy({
  ...Object.fromEntries(["docker", "docker-compose", "podman"].map((name) => [name, "-u -w -e -v --user --workdir --env --volume --name"])),
  ...Object.fromEntries(["uv", "uvx"].map((name) => [name, "-p --python --with --from"])),
  xargs: "-n -P -I -L -s -a -d -E -J -R -S --max-args --max-procs --max-lines --max-chars --arg-file --delimiter"
});
var VALUELESS = /^--(?:no-[\w-]+|frozen|locked|offline|isolated)$/;
var VALUED = words(`-C -f -I -o -W -d -t -c -F -p -b -g -x -r -u -w --directory --file --makefile --exclude-task --tests --project-dir --build-file --config --justfile
  --working-directory --working-dir --manifest-path --color --dir --taskfile --workspace --prefix --filter --package --cwd --env-file --profiles-dir --configuration --dependency --task --loglevel --reporter`);
var NODES_VALUED = /* @__PURE__ */ new Set([...VALUED, "--import", "--require", "--loader", "--experimental-loader", "--conditions"]);
var TASK2 = /^(?!tests?[:_-](?:[\w.:-]*[:_-])?(?:clear|migrate|image|build|up|down|report|prepare|pre|init|deps|requirements|serve|start|stop|open|copy)$)(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen|bundle|autofix|fixall|write|staged)(?![a-z\d]))(?![\w:.-]*[:_-](?:format(?:ting)?|fmt|prettier)(?![a-z\d]))(?:tests?|lint|type-?check|(?:types?|tsc?|eslint)[:_-]check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer|detekt)(?:[:_-][\w:.-]*)?$/i;
var SUITE = /^(?:ci|(?:unit|e2e)(?:[_:-]tests?)?|integration[_:-]tests?)$/;
var GRADLE = /^(?!(?:clean|compile|process|assemble|bundle|install|package|pre|prepare|uninstall|validateSigning|generate|publish|merge|copy|build|write|setup|skip|list|print|watch)(?![a-z]))(?!\w*(?:Classes|Jar|Resources|Fixtures|Fix|Baseline|Watch|Compile)(?![a-z]))(?:(?:test|lint)(?![a-z])\w*|\w*(?:Tests?|Check))$/;
var TESTLESS = /(?:^| )(?:-x ?|--exclude-task[ =])(?:\S*:)?(?:check|test\w*|(?:all|jvm)Tests?)(?= |$)/;
var FORMATS = /^(?:[\w-]*:)*(?:spotless|\w*fmt|format)/;
var SCRIPT = /^(?:\S*\/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate|runtests|ci)\.(?:py|[cm]?[jt]s|rb|sh|ps1|cmd|bat)$/;
var BARE_SCRIPT = /^(?!-|\w*=|\/(?:usr\/(?:local\/)?)?bin\/test$)(?:\S*\/(?:tests?|lint|check|run[_-]?tests)|(?:\S*\/)?tests?\/run(?:\.\w+)?)$/;
var MODULE_FILE = /(?:^|\/)node_modules\/([\w.-]+)\/bin\/\1\.[cm]?js$/;
var LINE2 = /^(?:\/[ckr]|-c|-command)$/i;
var POWERSHELL = /^(?:-(?:no\w+|sta|mta|login|(?:ex\w*|ep|w|windowstyle|wd|workingdirectory) \S+) )*(-(?:c|command|f|file)) ([^]+)$/i;
var PYTHON = /^(?:py|python[\d.]*|\$\{?\w+\}?)$/;
var ASSIGN = /^[A-Za-z_]\w*\+?=/;
var PRINTS = /^(?:-h|-list|-help|--(?:version|help|collect-?only|co|no-run(?:-tests)?|dry-run|just-print|recon|init|setup-(?:only|plan)|fixtures|markers|clear-?[cC]ache|list(?!-different$)[\w-]*|list[A-Z]\w*|show-?(?:only|[cC]onfig|settings|files)|print-(?:config|labels)|env-info|long-help|help-msg|generate-[\w-]+|auto-gen-config|summary|graph))(?:=|$)/;
var PRINTS_FOR = /* @__PURE__ */ new Map([
  ["tsc", /^--clean$/],
  ["tox", /^-[vqr]*[la]\w*$|^--notest$/],
  ["nox", /^-[vrR]*l/],
  ["ctest", /^-V*N/],
  ["go", /^--?[nc]$/],
  ["jest", /^-v$/],
  ["eslint", /^-v$/],
  ["pytest", /^-V$/],
  ["py.test", /^-V$/],
  ["swift", /^list$/],
  ["dotnet", /^-t$/],
  ["task", /^-[a-zA-Z]*[nlaih]|^--(?:status|json)$/],
  ["rake", /^-[nPTWD]$|^--(?:prereqs|tasks|where|describe)$/],
  ["just", /^-[nls]$|^--(?:show|evaluate|dump|variables)$/],
  ["ninja", /^-[nt]$/],
  ["make", /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/],
  ["gmake", /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/],
  ["mvn", /^-D(?:skipTests|maven\.test\.skip(?:\.exec)?)(?:=true)?$|^test-compile$/],
  ["mvnw", /^-D(?:skipTests|maven\.test\.skip(?:\.exec)?)(?:=true)?$|^test-compile$/],
  ["gradle", /^-m$/],
  ["gradlew", /^-m$/],
  ["cargo", /^(?:archive|show-config|list)$/],
  ["mage", /^-(?:l|clean)$/],
  ["prove", /^(?:-D|--dry)$/],
  ["busted", /^-l$/]
]);
var VERSION = wordsBy({ "-v": "tsc vitest rspec bats tflint rubocop", "-V": "ruff mypy mocha phpstan shellcheck rubocop", "-version": "govulncheck" });
var READS = /* @__PURE__ */ new Map([
  ["node", /^(?:-[cep]|-pe|--(?:check|eval|print)(?:=.*)?)$/],
  ["ruby", /^-[adlnpsvwy]*[ce]/],
  ["perl", /^-[\dacfglnpsStTuUwWX]*[ceE]/],
  ["php", /^(?:-[enqH]*[lrsw]|--(?:syntax-check|syntax-highlight|strip|run)$)/],
  ["swift", /^-(?:frontend|parse|typecheck)$/]
]);
var CODE_CHECKS = /(?:^|[\n;:])[^\S\n]*assert\b|\b(?:unittest\.(?:main|TextTestRunner)|pytest\.main|doctest\.testmod)\b/;
var CODE_WRITES = /\b(?:write\w*|open|dump|save\w*|remove|unlink|rename|replace|mkdir|makedirs|rmtree|copy\w*|move|touch|system|popen|run|call|check_call|check_output|exec\w*|eval|spawn\w*|to_\w+|setattr|getattr|__\w+__|subprocess|shutil|sqlite3|socket|requests|urllib|importlib|ctypes|venv|mailbox|tempfile|fileinput|asyncio|runpy|ensurepip|timeit|logging|zipapp|py_compile|compileall|zipfile|tarfile|gzip|bz2|lzma|cProfile|distutils|tkinter|readline|tofile|memmap|imwrite|mknod|l?chown|chmod)\b/i;
var WORDS3 = 1e3;
var COMMANDS = 1e3;
var BACKSLASHED = /^(?:[A-Za-z]:)?(?:[^\\:*?"'<>|;=\n]*\\)+[^\\*?"'<>|;=\n]*$/;
var PATH = 1024;
var isTest = ([name = "", ...args]) => /^(?:\[\[?|test|0|false|hash|type|which|ls|stat)$/.test(name) || name === "command" && /^-[vV]$/.test(args[0] ?? "") || (/^[ef]?grep$/.test(name) || name === "git" && args[0] === "diff") && args.some((arg) => /^(?:-\w*q|--quiet$)/.test(arg));
var MUTE = /^(?:(?:cd|pushd|popd|export|local|set|mkdir|rm|sleep|true|:|echo|printf|date|basename|dirname|pwd|git (?:status|diff|log|branch|rev-parse))(?: |$)|(?:source|\.) (?!.*(?:check|lint|test)))/;
var CLOSES = /^(?:\}|fi|done|esac)$/;
var [BRANCHES, WENT_WELL] = [/^(?:if|elseif|else|switch|catch|foreach|for|while)$/i, /^(?:\$\?|\$LASTEXITCODE -eq 0)$/i];
function commandsOf(text2, posix) {
  const found = [];
  const outer = [];
  let [command, word2, quoted, drop] = [{ words: [], piped: false }, null, false, false];
  let entered = 0;
  let target = null;
  let heredocs = [];
  let [list, joint] = [0, -1];
  let group = {};
  let [isElse, isTested] = [false, false];
  let [loud, isCounted] = [0, false];
  const told2 = /* @__PURE__ */ new Set();
  const tells = (words2) => told2.size > 0 && words2.some((one) => [...one.matchAll(/\$\{?(\w+)/g)].some(([, name]) => told2.has(name)));
  const frames = [{ isElse, isTested, isLeft: false, loops: 0, isShell: true, loud, most: 0 }];
  let closed = frames[0];
  let keyword = "";
  let within2 = frames[0];
  const enter = (more = {}) => {
    within2 = { ...frames.at(-1), isElse, isTested, isIdle: false, isShell: false, loud, most: 0, ...more };
    frames.push(within2);
  };
  const leaveTo = (count2) => {
    while (frames.length > count2) {
      const { most } = frames.pop();
      frames.at(-1).most = Math.max(frames.at(-1).most, most);
    }
  };
  const leave = () => {
    if (frames.length > (outer.at(-1)?.frames ?? 0) + 1) leaveTo(frames.length - 1);
  };
  const step2 = (words2) => {
    within2 = frames.at(-1);
    if (!posix) {
      for (const [n2, word3] of words2.entries()) {
        if (n2 < entered) continue;
        if ((!n2 || words2[n2 - 1] === "}") && BRANCHES.test(word3)) keyword = word3;
        if (word3 === "}") leave();
        if (word3 !== "{") continue;
        enter({ ...keyword && !WENT_WELL.test(found.at(-1)?.words.join(" ") ?? "") ? { isLeft: true } : {}, .../^(?:for|while)/i.test(keyword) ? { loops: frames.at(-1).loops + 1 } : {} });
        keyword = "";
      }
      entered = words2.length;
      return words2;
    }
    let n = entered;
    for (; n < words2.length; n++) {
      const [word3, top] = [words2[n], frames.at(-1)];
      if (word3 === "if" || word3 === "{") enter();
      else if (word3 === "while" || word3 === "until") enter({ isIdle: !/^(?:true|:)$/.test(words2[n + 1] ?? "") });
      else if (word3 === "then" || word3 === "elif" || word3 === "else") top.isLeft = true;
      else if (word3 === "do") Object.assign(top, { loops: top.loops + 1, isLeft: top.isLeft || !!top.isIdle });
      else if (word3 === "case") enter({ isLeft: true });
      else if (word3 === "for" || word3 === "select") enter({ isIdle: words2[n + 2] === "in" ? words2.length < n + 4 || words2.slice(n + 3).some((one) => !one || /[$`]/.test(one)) : words2[n + 1] !== "0" });
      else if (CLOSES.test(word3)) leave();
      else if (word3 !== "!" && word3 !== "time") break;
    }
    within2 = frames.at(-1);
    entered = n;
    return words2.slice(n);
  };
  const endWord = () => {
    if (word2 !== null && !drop && command.words.length < WORDS3) command.words.push(word2);
    if (word2 !== null && drop && target) (target.into ??= []).push(word2);
    if (word2 !== null) [drop, target] = [false, null];
    word2 = null;
  };
  const endCommand = (then) => {
    endWord();
    const last = command.words.length ? command : found.at(-1);
    const rest = step2(command.words);
    if (command.words.length) {
      isCounted &&= command.piped;
      if (command.words[0] === "for" && command.words[1] && tells(command.words)) told2.add(command.words[1]);
      if (isCounted || !rest.length || isTest(rest) || MUTE.test(rest.slice(0, 2).join(" ")) && !(ECHOES.test(rest[0]) && tells(rest)) || rest.every((one) => ASSIGN.test(one)) || /^(?:for|select|case)$/.test(command.words[command.words.length - rest.length - 1] ?? "")) command.isMute = true;
      else {
        loud += /^\S*sh$/.test(rest[0]) && rest.some((one) => /[;&|\n]/.test(one)) ? 2 : 1;
        isCounted = true;
        frames.at(-1).most = Math.max(frames.at(-1).most, within2.loops);
      }
      found.push(Object.assign(command, { group }, isElse && { isElse }, isTested && { isTested }, within2.isLeft && { isLeft: true }, within2.loops > 0 && { loops: within2.loops }));
    }
    const ends2 = /^(?:(break|continue)|exit 0)$/.exec(rest.slice(0, 3).join(" "));
    if (ends2) for (let n = frames.length - 1; n >= 0 && (!ends2[1] || frames[n].loops); n--) {
      frames[n].isLeft = true;
      if (!ends2[1] && frames[n].isShell) break;
    }
    if (then && (then !== ";" || command.words.length || !/^[|&]/.test(last?.then ?? ""))) {
      isElse = then === "||" || then === "|" && isElse || frames.at(-1).isElse;
      isTested = then === "&&" && (isTested || isTest(rest)) || then === "|" && isTested || frames.at(-1).isTested;
    }
    if (last && then && last.then === void 0) Object.assign(last, { then, depth: frames.length });
    [command, drop, target, entered] = [{ words: [], piped: then === "|" }, false, null, 0];
  };
  const open3 = (joined2) => {
    if (joined2) step2(command.words);
    else endCommand();
    outer.push({ command, word: joined2 ? word2 ?? "" : null, quoted, joined: joined2, list, start: found.length, isElse, isTested, frames: frames.length, group, entered, drop, target });
    enter({ isShell: true });
    if (posix) group = { up: group };
    [command, word2, quoted, drop, target, entered, list] = [{ words: [], piped: false }, null, false, false, null, 0, found.length];
  };
  const sendOff = () => {
    const from = CLOSES.test(found.at(-1)?.words[0] ?? "") ? outer.at(-1)?.start ?? 0 : list;
    for (let n = found.length - 1; n >= from && !found[n].isSent; n--) found[n].isSent = true;
  };
  const escape = posix ? "\\" : "`";
  const closes = text2.lastIndexOf("))");
  for (let i = 0; i < text2.length; i++) {
    const [c, next] = [text2[i], text2[i + 1]];
    if (c === escape && next !== void 0) {
      i++;
      if (next !== "\n") word2 = (word2 ?? "") + (quoted && posix && !'$`"\\'.includes(next) ? c + next : next);
    } else if (/^\$?\(\(/.test(text2.slice(i, i + 3)) && i <= closes) [word2, i] = [`${word2 ?? ""}0`, text2.indexOf("))", i) + 1];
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
      else {
        const [sign] = /^(?:<<<|&>>?|[<>]&|>>|>\||<>|[<>])/.exec(text2.slice(i, i + 3));
        if (/^&?>(?!&)/.test(sign)) {
          const [first] = command.words;
          target = first ? command : found.at(-1) ?? command;
          const around2 = first ? CLOSES.test(first) && frames.at(-1) : closed;
          const runs2 = around2 ? loud - around2.loud : 0;
          Object.assign(target, { isAway: true }, around2 && runs2 && { isAll: first === "done" || runs2 > 1 || around2.most > around2.loops });
        }
        ;
        [i, drop] = [i + sign.length - 1, true];
      }
    } else if (c === "(" && word2?.endsWith("=")) {
      i = text2.indexOf(")", i);
      if (i < 0) return null;
    } else if (c === "(") open3(false);
    else if (c === ")") {
      const back = outer.at(-1);
      if (!back) {
        if (command.words.includes("case")) endCommand();
        [command, word2, entered] = [{ words: [], piped: false }, null, 0];
      } else {
        endCommand(back.joined ? "$(" : void 0);
        const [name] = /^\w+(?=\+?=)/.exec(back.word ?? "") ?? [];
        if (name && loud > frames[back.frames].loud) told2.add(name);
        outer.pop();
        closed = frames[back.frames];
        leaveTo(back.frames);
        ({ command, word: word2, quoted, list, isElse, isTested, group, entered, drop, target } = back);
      }
    } else if (c === "\n") {
      endCommand(";");
      if (found.length !== joint) list = found.length;
      for (const { command: reader, tag, tabs } of heredocs) {
        const from = i + 1;
        for (let at = from; ; ) {
          const end = text2.indexOf("\n", at);
          const line = text2.slice(at, end < 0 ? text2.length : end);
          if ((tabs ? line.replace(/^\t+/, "") : line) === tag) {
            ;
            [reader.input, i] = [text2.slice(from, Math.max(from, at - 1)), at + line.length];
            break;
          }
          if (end < 0) return null;
          at = end + 1;
        }
      }
      heredocs = [];
    } else if (/[;&|]/.test(c)) {
      const pipe = c === "|" && next !== "|";
      endCommand(next === c ? c + c : c);
      if (posix && c === "&" && next !== "&") sendOff();
      if (pipe || next === c && c !== ";") joint = found.length;
      else list = found.length;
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
  return RUNNERS.has(name.toLowerCase()) || SUBCOMMANDS.has(name) || TASK_FIRST.has(name) || TASK_ANY.has(name) || PACKAGES.has(name) || SHELLS2.has(name) || WRAPPERS.has(name) || PYTHON.test(name) || /^(?:node|ruby|php|coverage|docker(?:-compose)?|podman|kubectl|uv|poetry|bundle|cmd|pwsh|powershell)$/.test(name);
};
var isKnown = (word2) => isTool(word2) || SCRIPT.test(word2);
var unpinned = (word2) => word2.replace(/(?<=.)@[\w.^~-]+$/, "");
var prints = (args, tool = "") => {
  const own2 = args.includes("--") ? args.slice(0, args.indexOf("--")) : args;
  return args.some((arg) => PRINTS.test(arg)) || args.length === 1 && !!VERSION.get(args[0])?.has(tool) || own2.some((arg) => PRINTS_FOR.get(tool)?.test(arg));
};
var isTask = (word2) => word2 !== void 0 && (TASK2.test(word2) || SUITE.test(word2));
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
      if (/^(?:docker|podman)/.test(key) && /^(?:-[it]*d[it]*|--detach)$/.test(word2)) return { rest: [], task };
      if (word2 === "--") own2 = 0;
      else if (TAKES.get(name)?.has(word2)) i++;
      else if (/^[-+]./.test(word2)) {
        if (name !== "xargs" && !word2.includes("=") && !VALUELESS.test(word2) && !/^[-+]/.test(rest[i + 1] ?? "-") && !isKnown(rest[i + 1]) && (VALUED.has(word2) || !/x$/.test(key))) i++;
      } else if (!ASSIGN.test(word2) && (!own2-- || isKnown(word2))) break;
    }
    ;
    [rest, task] = [rest.slice(i), RUNS_TASKS.test(key)];
    if (key === "hatch run" && rest[0]?.includes(":")) rest = [rest[0].replace(/^.*:/, ""), ...rest.slice(1)];
  }
}
function resolve(written2, { cwd, root, home }) {
  const path = pathIn(root, written2);
  const full = path.startsWith("~") ? joined(home, path.slice(1)) : /^(?:\/|[A-Za-z]:)/.test(path) ? path : joined(cwd, path);
  const parts = [];
  for (const part of full.split("/")) if (part === "..") parts.pop();
  else if (part && part !== ".") parts.push(part);
  return `${!full.startsWith("/") ? "" : isWindows(root) && full.startsWith("//") ? "//" : "/"}${parts.join("/")}`;
}
var isInside = (path, where) => /^\$/.test(path) || under(resolve(path, where), where.root) !== null;
function isChanged2(path, where) {
  const full = resolve(path, where);
  return where.changed.has(full) || isWindows(full) && [...where.changed].some((file) => isSame3(file, full));
}
var holdsChanged = (path, where) => {
  const full = resolve(path, where);
  return [...where.changed].some((file) => isSame3(file, `${full}.py`) || !!under(file, full));
};
var codeChecks = (code) => code.length < 32e3 && CODE_CHECKS.test(code) && !CODE_WRITES.test(code);
function scriptChecks([script, ...args], where) {
  if (!script || prints(args)) return false;
  return isChanged2(script, where) || isInside(script, where) && (SCRIPT.test(script) || BARE_SCRIPT.test(script) || script.endsWith(".sh") && args.some((arg) => SCRIPT.test(arg.split(/[:[]/)[0])));
}
function packageChecks(name, args, where, deep) {
  const valued = name === "pnpm" ? new Set([...VALUED].filter((flag) => flag !== "-w" && flag !== "-r")) : VALUED;
  let rest = afterFlags(args, valued);
  if (name === "yarn" && rest[0] === "workspace") rest = rest.slice(2);
  if (name === "yarn" && rest[0] === "workspaces") rest = afterFlags(rest.slice(rest[1] === "foreach" ? 2 : 1), FOREACH);
  const verb = rest[0] ?? "";
  if (/^(?:run|run-script|exec|x|dlx)$/.test(verb)) rest = afterFlags(rest.slice(1), valued);
  const named4 = verb !== rest[0];
  if (name === "npm" && !named4) return /^(?:t|tst|test)$/.test(verb) && !prints(args);
  if (/^(?:(?:pnpm|bun) ci|composer (?:validate|check-platform-reqs))$/.test(`${name} ${verb}`)) return false;
  if (name !== "composer" && /^analyze\b/.test(rest[0] ?? "")) return false;
  if (isTask(rest[0]) || rest[0] === "t") return !prints(args);
  const tool = unpinned(rest[0] ?? "");
  return (isTool(tool) || RUNS_FILES.has(tool)) && runs({ words: [...rest], piped: false }, where, deep);
}
function runs(command, where, deep) {
  const { rest, task } = unwrapped(command.words);
  const [word2 = "", ...args] = rest;
  const [name, second = ""] = [base(unpinned(word2)), args[0] ?? ""];
  const again = (more) => runs({ ...command, words: [...more] }, where, deep);
  if (!word2) return false;
  if (task && isTask(word2)) return !prints(args);
  if (name === "nix-shell") return checkIn(args[args.findIndex((arg) => /^--(?:run|command)$/.test(arg)) + 1 || args.length] ?? "", where, true, deep + 1) ?? false;
  if (SHELLS2.has(name)) {
    const code = args.findIndex((arg) => /^-\w+$/.test(arg) && arg.includes("c"));
    const script = args.findIndex((arg, n) => !/^[-+]/.test(arg) && !/^[-+]\w*o$/.test(args[n - 1] ?? ""));
    const flags = script < 0 ? args : args.slice(0, script);
    if (flags.some((arg) => /^-\w*n/.test(arg))) return false;
    if (code >= 0 && (script < 0 || code < script)) return checkIn(args[code + 1] ?? "", where, true, deep + 1) ?? false;
    if (script >= 0 && !flags.some((arg) => /^-\w*s/.test(arg))) return scriptChecks(args.slice(script), where);
    return command.input === void 0 ? false : checkIn(command.input, where, true, deep + 1) ?? false;
  }
  if (/^(?:cmd|powershell|pwsh)$/i.test(name)) {
    const given3 = args.map((arg, n) => n && /[\s&|;<>()]/.test(arg) && !args[n - 1].match(LINE2) ? `'${arg}'` : arg).join(" ");
    const [, flag = "", line = ""] = (/^cmd$/i.test(name) ? /^(?:\/[a-bd-jl-qs-z](?::\w+)? )*(\/[ckr]) ([^]+)$/i : POWERSHELL).exec(given3) ?? [];
    return /^-f/i.test(flag) ? /^\S+\.ps1(?:\s|$)/i.test(line) && scriptChecks(line.replaceAll("\\", "/").split(" "), where) : checkIn(line, where, false, deep + 1) ?? false;
  }
  if (PYTHON.test(name) || name === "coverage" && second === "run") {
    const given3 = name === "coverage" ? args.slice(1) : args;
    const at = given3.findIndex((arg, n) => !/^-[WX]$/.test(given3[n - 1] ?? "") && (/^-[A-Za-z]*[cm]$/.test(arg) || !arg.startsWith("-") || arg === "-"));
    const [flag = "-", what = ""] = given3.slice(at < 0 ? given3.length : at);
    if (/^-\w*c$/.test(flag)) return codeChecks(what);
    if (/^-\w*m$/.test(flag)) return isTool(what) ? again(given3.slice(at + 1)) : holdsChanged(what.replaceAll(".", "/"), where) && !prints(given3.slice(at + 2));
    return flag === "-" ? !command.piped && codeChecks(command.input ?? "") : again(given3.slice(at)) && (isKnown(flag) || isChanged2(flag, where));
  }
  if (/^(?:node|tsx)$/.test(name) && args.includes("--test")) return !prints(args);
  const given2 = afterFlags(args, name === "node" ? NODES_VALUED : VALUED);
  if (args.slice(0, args.length - given2.length).some((flag) => READS.get(name)?.test(flag))) return false;
  if (name === "node" || name === "ruby" || name === "php") return again([MODULE_FILE.exec(given2[0] ?? "")?.[1] ?? given2[0] ?? "", ...given2.slice(1)]);
  const file = RUNS_FILES.has(name) ? afterFlags(args[0] === "run" ? args.slice(1) : args)[0] : void 0;
  if (file && (isChanged2(file, where) || SCRIPT.test(file) && isInside(file, where))) return !prints(args);
  if (/^(?:go|cargo)$/.test(name) && second === "run" && holdsChanged(name === "go" ? afterFlags(args.slice(1))[0] ?? "" : ".", where)) return !prints(args, name);
  if (PACKAGES.has(name)) return packageChecks(name, args, where, deep);
  if (prints(args, name)) return false;
  const first = given2[0] ?? "";
  if (args.includes("--install-types") && !(first && args.includes("--non-interactive"))) return false;
  if (RUNNERS.has(name.toLowerCase())) return !NOT_CHECKS.get(name)?.has(first);
  if (SUBCOMMANDS.has(name)) return SUBCOMMANDS.get(name).has(first);
  if (TASK_FIRST.has(name)) return TASK2.test(first) || name === "task" && SUITE.test(first);
  if (TASK_ANY.has(name)) {
    const targets = args.filter((_, n) => !VALUED.has(args[n - 1] ?? "") || name === "nx" && args[n - 1] === "-t").flatMap((arg) => name === "nx" ? arg.replace(/^--?t(?:argets?)?=/, "").split(",") : [arg]);
    const isTestless = name.startsWith("gradle") && TESTLESS.test(args.join(" "));
    return targets.some((target, n) => {
      const own2 = target.replace(/^.*:/, "");
      if (target.startsWith("-") || FORMATS.test(target) || isTestless && /^(?:build|check)$/.test(own2)) return false;
      return TASK2.test(target) || TASK2.test(own2) || name.startsWith("gradle") && (own2 === "build" || GRADLE.test(own2)) || SUITE.test(target) && (/^g?make$/.test(name) || name === "just" && !n) || name === "sbt" && /^(?:[\w.-]+[/:])*test(?:Only|Quick)?(?:\s|$)/.test(target);
    });
  }
  return scriptChecks(rest, where);
}
var NO_FAIL = /(?:^| )--(?:issues-|failure-)?exit-(?:zero|code[= ]0)(?= |$)/;
var [MAKES_OWN, MAVENS_OWN] = [/^(?:-[^-CfIoWjlOE]*i|--ignore-errors$)/, /^(?:-fn|--fail-never|-Dmaven\.test\.failure\.ignore(?:=true)?)$/];
var PASSES_OVER = /* @__PURE__ */ new Map([["make", MAKES_OWN], ["gmake", MAKES_OWN], ["mvn", MAVENS_OWN], ["mvnw", MAVENS_OWN]]);
var passesOver = (words2) => {
  const { rest } = unwrapped(words2);
  const flag = PASSES_OVER.get(base(rest[0] ?? ""));
  return !!flag && rest.some((word2) => flag.test(word2));
};
var endsWell = (words2) => NO_FAIL.test(words2.join(" ")) || passesOver(words2);
var among = (check, isMixed) => ({ ...check, isOneOf: true, isMixed });
function placed2(group) {
  let at = group;
  while (at && at.cwd === void 0) at = at.up;
  return at;
}
function isHidden(commands, at) {
  const n = commands.findIndex(({ then = "" }, k) => k >= at && /^(?:\|\||&|;)$/.test(then) && !(then === ";" && commands[k + 1]?.words[0] === "}"));
  return n >= 0 && (commands[n].then === "||" ? !/^(?:exit [1-9]|false$)/.test(commands[n + 1]?.words.join(" ") ?? "") : n < commands.length - 1);
}
var isMany = (loud, within2 = 0) => loud.length > 1 || loud.some(({ loops = 0 }) => loops > within2);
function inlined({ commands: own2, at, ...check }, commands, n) {
  const { then, depth = 0, isAway, into, loops = 0, isAll: isMore } = commands[n];
  const isAll2 = !!isMore || isMany(own2.filter((command) => !command.isMute));
  const inner2 = own2.map((command, k) => ({ ...command, loops: (command.loops ?? 0) + loops, ...k < own2.length - 1 ? { depth: (command.depth ?? 0) + depth } : { then, depth, ...isAway ? { isAway, into, isAll: isAll2 } : {} } }));
  return { ...check, commands: [...commands.slice(0, n), ...inner2, ...commands.slice(n + 1)], at: n + at };
}
function checkIn(line, where, posix, deep = 0) {
  const commands = (deep > 3 ? null : commandsOf(line, posix)) ?? [];
  if (isWindows(where.root)) for (const command of commands) command.words = command.words.map((word2) => BACKSLASHED.test(word2) ? word2.replaceAll("\\", "/") : word2);
  const waits = commands.map(({ words: words2 }) => words2[0]).lastIndexOf("wait");
  const loses = commands.map(({ then = "&&" }, n) => then !== "&&" && (then !== ";" || n < commands.length - 1)).lastIndexOf(true);
  let first = null;
  let speak = 0;
  for (const [n, command] of commands.slice(0, COMMANDS).entries()) {
    if (command.isSent && n > waits) continue;
    const before = commands[n - 1];
    const [group, from] = [command.group, placed2(command.group)];
    const at = from ? { ...where, cwd: from.cwd } : where;
    const fed = command.piped && before?.input !== void 0 && before.words.join(" ") === "cat";
    const found = runs(fed ? { ...command, input: before.input, piped: false } : command, at, deep);
    let own2 = null;
    if (found) {
      const inner2 = found === true ? null : found;
      const isTested = !!command.isTested || !!inner2?.isTested;
      own2 = {
        ...!inner2?.isLost ? { commands, at: n } : first ? inner2 : inlined(inner2, commands, n),
        isTested,
        isLost: n <= loses || !!inner2?.isLost || command.words.includes("!") || endsWell(command.words),
        isElse: !!command.isElse || !!inner2?.isElse,
        isLeft: !!command.isLeft || !!inner2?.isLeft || isTested && isHidden(commands, n),
        isOneOf: !!command.loops || !!inner2?.isOneOf || passesOver(command.words)
      };
    }
    if (own2) {
      speak += own2.isMixed ? 2 : Number(!isQuiet(own2));
      first = !first || !first.isLost && !own2.isLost && !own2.isElse && !own2.isLeft ? own2 : among(first, speak > 1);
    }
    if (first && !first.isLost && !first.isElse && !first.isLeft) return first;
    const { rest } = unwrapped(command.words);
    if (/^(?:cd|pushd|chdir|Set-Location|sl|Push-Location)$/i.test(rest[0] ?? "")) {
      const cwd = rest[1] === "-" ? from?.was ?? at.cwd : resolve(afterFlags(rest.slice(1))[0] ?? "~", at);
      if (cwd.length < PATH) Object.assign(group, { cwd, was: at.cwd });
    }
  }
  return first;
}
var REFUSED = /^(?:Permission (?:to use |for this (?:tool use|action) )|The user doesn't want to |This command requires approval|PreToolUse:\S+ hook error|<tool_use_error>|\[Tool call |Exit code 137\n(?:[^]*\n)?\[Request interrupted )/;
var UNSTARTED = [
  /^(?:.{0,200}: )?[Cc]ommand not found(?:: \S+)?$/m,
  /^\S{0,300}python\S{0,20}: (?:No module named \S+$|can't open file )/im,
  /^(?:\S{0,300}sh|\(eval\))(?::\w+){0,3}: .{0,200}(?:syntax error|[Nn]o such file or directory|[Pp]ermission denied|can't (?:cd|open) |: not found$)/m,
  /^(?:zsh|\(eval\))(?::\w+)*: (?:parse error|(?:no such file or directory|permission denied|not a directory): )/m,
  /is not recognized as (?:an internal or external command|the name of a cmdlet)/,
  /^npm (?:error|ERR!) (?:Missing script|could not determine executable|404 |enoent .*package\.json|npx canceled )/m,
  /^Error: no test specified$|^ESLint couldn't find an eslint\.config|^Could not find '.*'$/m,
  /^(?:g?make|just)\S*: \*\*\* No rule to make target/m,
  /\bCommand "[^"\n]+" (?:not found|is not defined)\b|\bMissing script: |Couldn't find a script named|^error: (?:Script not found|Failed to spawn: |no such command)|^Task not found: /m,
  // The folder holds no project of the tool's.
  /\b(?:could not|couldn't) (?:find|locate) (?:an? |`)?(?:(?:package|composer|deno)\.json|(?:pyproject|Cargo)\.toml|Package\.swift|Gemfile)\b/i,
  /\bNo (?:justfile|Rakefile|package\.json)\b.{0,200} found\b|\bno POM in this directory\b/,
  /\bgo\.mod file not found\b|\bcannot find main module\b|\bdoes not contain (?:main module|a Gradle build|a project or solution file)\b|^tsc: The TypeScript Compiler - /m,
  // What the tool runs on isn't there: TypeScript itself, Docker or Java.
  /\bThis is not the tsc command you are looking for\b|\bCannot connect to the Docker daemon\b|\bfailed to connect to the docker API\b|\bUnable to locate a Java Runtime\b|\bJAVA_HOME (?:is (?:not set|set to an invalid directory)|environment variable is not defined)\b/,
  /^docker: unknown command: |^Could not open input file: |\bpackage\.json script "[^"\n]+" was not found\b/m
];
var NOT_SET_UP = /^FAIL\t.*\[setup failed\]\n(?:FAIL$)?/gm;
var ONLY_MAKE = /^(?:g?make(?:\[\d+\])?: (?=.*(?:Nothing to be done for|is up to date)).*(?:\n|$))+$/;
var NOTHING = [
  /\bno (?:[\w.-]+ ){0,2}?(?:tests?|examples?|files?|tasks?|projects?|packages?|modules?)\b.{0,40}?\b(?:found|match(?:ed|es|ing)|ran|run|executed|available|to (?:run|test|check))\b/i,
  /\[no test files\]$/m,
  /^No stale tests$|^Result: NOTESTS$|^# TOTAL: 0$/m,
  /(?<![\d.,/])0 (?:tests?(?! failed)|examples?|tasks|passing|successes|runs)\b|\btests[:= ] *0\b/i,
  /^ok \| 0 passed\b/m,
  /^=* ?\d+ deselected\b/m,
  /^ *Tests:? +(?:\d+ (?:skipped|todo)[,| ]+)+(?:\d+ total|\(\d+\))$/m,
  /^None of the (?:selected )?packages has a |^There are no \.py\[i\] files |^\[INFO\] Tests are skipped\.$|^> Task \S*:test NO-SOURCE$/m
];
var SKIPPED = /^[= ]*[1-9]\d* skipped(?:, \d+ (?:deselected|warnings?))* in [\d.]+s\b.*$|^Ran ([1-9]\d*) tests? in .*\n+OK \(skipped=\1\)$|^([1-9]\d*) examples?, 0 failures, \2 pending$|^([1-9]\d*) runs, 0 assertions, 0 failures, 0 errors, \3 skips$|^(?:#|\u2139) tests ([1-9]\d*)\n(?:(?:#|\u2139) (?:suites \d+|(?:pass|fail|cancelled) 0)\n)+(?:#|\u2139) skipped \4$|^(?:#|\u2139) tests [1-9]\d*\n(?:#|\u2139) suites \d+\n(?:(?:#|\u2139) (?:pass|fail|cancelled) 0\n){3}(?:#|\u2139) skipped \d+\n(?:#|\u2139) todo \d+$/gm;
var NODES = /^ *ok \d+ .*(?:# SKIP\b.*|\n +---)$/gm;
var DID = /^[sxu]*\.[.sxu]*\n-{60,}$|\.\.\. ok$|^(?:Success: no issues found\b|All checks passed!$)/m;
var RAN = /(?<![\d.])[1-9]\d* (?:tests?(?! \| \d+ skipped)|examples?|specs?|runs?|pass|passed|failed|passing|failing)\b|^(?:#|\u2139) (?:tests|pass|TOTAL:) [1-9]|\b(?:[Tt]ests run|Passed): *(?:Total )?[1-9]|\.\.\.(?:Passed|Failed)$|^ok (?:\d|\s*\S+\s+(?:\(cached\)|[\d.]+s))(?!.*\[no tests to run\]$)|^> Task \S*:test(?: UP-TO-DATE| FROM-CACHE)?$|^(?:---? )?(?:FAIL|PASS)\b(?!\n(?:coverage: .*\n)?ok .*\[no tests to run\]$)/m;
var [JEST_FILES, JEST_TESTS] = [/^PASS .*\.[cm]?[jt]sx?(?: \(.*)?$|^Test Suites: (?:\d+ skipped, )?\d+ passed, .*$/gm, /^Tests: /m];
var DOC_TESTS = /^(?:\s*Doc-tests \S+)?\s*running 0 tests\s+test result: ok\. 0 passed; 0 failed; (?=.* 0 filtered out;).*$/;
var OWN2 = /^(?:\(\w+ completed with no output\)|Exit code \d+|Shell cwd was reset to .+)$/gm;
var plain2 = (output) => (output.length > 4e4 ? `${output.slice(0, 2e4)}
${output.slice(-2e4)}` : output).replace(/\u001B\[[\d;?]*[A-Za-z]/g, "").replaceAll("\r\n", "\n").replace(OWN2, "");
function neverRan({ commands, at, isLost }, output, isError = false) {
  if (REFUSED.test(output)) return true;
  const text2 = plain2(output);
  const says = (list, shown2 = text2) => list.some((one) => one.test(text2)) && !RAN.test(shown2);
  const others = text2.replace(SKIPPED, "");
  if (!text2.trim() && commands[at].words.includes("--if-present")) return true;
  return ONLY_MAKE.test(text2.trimStart()) || (isError || isLost) && says(UNSTARTED, text2.replace(NOT_SET_UP, "")) || others !== text2 && !DID.test(text2) && !RAN.test(others.replace(NODES, "")) || says(NOTHING, JEST_TESTS.test(text2) ? text2.replace(JEST_FILES, "") : text2) && !(DOC_TESTS.test(text2.trimEnd()) && commands.some(({ words: words2 }) => words2[0] === "tail"));
}
var BACKGROUND = /^Command .{0,80}\bbackground(?:ed by user)? (?:with |\()ID: (\w+)/m;
var PERSISTED = /^<persisted-output>/;
var PASSED = /^[ \t]*(?:ok \d|# Subtest: |[\u2713\u2714\u221A] (?! *(?:All specs|Test run with|No ESLint) )).*$|^Ran all test suites.*$|^\? .*\[no test files\]$|^.* PASSED(?: +\[ *\d+%\])?$|^.* \.\.\. ok$/gm;
var AROUND = /^(?:[$>] .*|yarn run v[\d.]+|Done in [\d.]+m?s\.|Check file:.*)$/;
var [TELLS, HELP] = [/^(?:g?make|just|task|ninja)$/, /^(?:Report bugs to <|[Uu]sage: (?:\S*\/)?(?:g?make|just|task|ninja)\b|For more information, try |unknown (?:shorthand )?flag: | +-w FLAG )/m];
var SILENT = /(?:^|[\s:/._-])(?:[a-z\d]*lint|(?:vue-)?tsc|type[-:_]?check|types|ts[-:_]check|flake8|pyflakes|pycodestyle|shellcheck|jshint|go vet|deno check)(?=[\s:._-]|$)/i;
function namesIn2(words2) {
  const { rest } = unwrapped(words2);
  const tool = base(rest[0] ?? "");
  const line = /^(?:cmd|powershell|pwsh)$/i.test(tool) || SHELLS2.has(tool) ? rest.find((word2) => /\s/.test(word2)) : void 0;
  if (line !== void 0) return (commandsOf(line, SHELLS2.has(tool)) ?? []).flatMap((one) => namesIn2(one.words));
  if (rest.includes("--test")) return [];
  const names = rest.filter((_, n) => !VALUED.has(rest[n - 1] ?? "") || tool === "pnpm" && /^-[rw]$/.test(rest[n - 1])).flatMap((word2, n, all) => {
    const name = MODULE_FILE.exec(word2)?.[1] ?? base(unpinned(word2));
    const own2 = [word2, word2.replace(/^.*:/, "")].find(isTask);
    if (SUBCOMMANDS.has(name)) return [`${name} ${afterFlags(all.slice(n + 1))[0]}`];
    return RUNNERS.has(name.toLowerCase()) || SCRIPT.test(word2) || BARE_SCRIPT.test(word2) ? [name] : own2 ? [TASK_FIRST.has(tool) ? `${tool} ${own2}` : own2] : [];
  });
  return TASK_ANY.has(tool) ? names : names.slice(0, 1);
}
var TESTS = /(?:^|[_.-])(?:tests?|specs?)[\w.-]{0,255}\.\w+$/i;
function isQuiet({ commands, at }) {
  const names = namesIn2(commands[at].words);
  return names.length > 0 && names.every((name) => SILENT.test(name) && !TESTS.test(name));
}
var endOf = (rows) => new RegExp(`^(?:tail|Select-Object|select) .*(?:-|-n ?|--lines[= ]|-Last )${rows}(?!\\S)`, "i");
var [SHORT, ROW] = [endOf("[1-3]"), endOf("1")];
var TOLD = /(?<![\d.,/])(?:0|no) (?:[a-z]+ ){0,3}?(?:errors?|fail(?:ed|ures?|ing)?|issues?|problems?|offenses?)\b|\b(?:fail(?:ed|ures?)?|errors)\b[:=]? *0\b|\bpassed\b.{0,200} in [\d.]+m?s\b/i;
var LAST_COUNT = /^(?<!^ *[\u00B7\u00B0\u00B1\u00D7TF]*\n(?: +\d+ skipped\n)?) +\d+ passed \([\d.]+(?:ms|[smh])\)$/gm;
var BESIDE = "(?:[Tt]ests?|doctests?|propert(?:y|ies)|cases?|Spec|Files|Suites|Snapshots|Errors|examples?|specs?|runs?|assertions?|features?|scenarios?|steps?|files?|inspected|Executed|result|TOTAL|DONE|passed|skipped|xfailed|xpassed|deselected|completed|failed|FAILED|failures|problems?|warnings?|[Ff]ound|Scanned|success(?:es)?|modules?|unittests?|Build|with|and|svelte-check)\\b";
var COUNT = new RegExp(`^(?![^\\w\\n\\r\\u2028\\u2029]*\\d+ (?:errors?|failures?)[^\\w\\n]*$)(?:Summary(?: \\[ *[\\d.]+s\\]|:)|\\[ERROR\\]|[^\\w\\n\\r\\u2028\\u2029]|\\d+ \\||\\d+ errors?\\b|(?:\\d+%? )?${BESIDE})*?([1-9]\\d*)(?: (?:out )?of \\d+)?(?: tests?)? (?:failed|FAILED|fail|failing|failures?|errors?|offenses?|issues?|diagnostics?)\\b(?! \\(\\d+ fixed, 0 remaining\\)| detected, \\1 offenses? corrected|[,:;]? (?!(?:in|out|found|(?:is )?detected|generated|occurred|and)\\b)[A-Za-z])`, "m");
var FAILED = [
  COUNT,
  /\b(?<!\b[Ee]xpected )(?:[Ff]ail(?:ed|ures?|ing|s)?|FAIL|[Ee]rrors|cancelled)\b(?: *[:=])? *[1-9]\d*(?=[ \t]*(?:$|[,.;|)}\]#\u2139\u2714\u2716]|-->)| (?:failure|(?:doc)?tests?\b|propert))/m,
  /\bFAIL(?:ED|URES?)?\b(?![-_]|(?: *[:=])? *0\b| (?:to|is|if|on)\b)/,
  /\bnot ok \d(?!.*# (?:SKIP|TODO))/i,
  /^(?:!{5,} |INTERNALERROR> )/m,
  /\bthreshold\b.{0,200} not met\b|\bcoverage\b.{0,200} (?:less than|not reached)\b/i,
  /^[^\w\n\r\u2028\u2029]*(?:error\b.* (?:failed|exited with|could not compile)\b|npm (?:ERR!|error) |lerna ERR! |g?make\S*: \*\*\* |ERROR +run failed)|\bELIFECYCLE\b|^Found [1-9]\d* problems?$/m,
  /\b(?:[Tt]ests?|[Ss]uite|[Rr]un)\b.{0,60}(?<!\d|\b0 tests?) [Ff]ailed\b(?!(?: *[:=])? *0\b)|\.\.\.Failed$/m,
  // One thing that a linter or a compiler found, by its place in a file.
  /^\S+\.\w+:\d+:\d+: (?!warning|note|info|\w: \[Corrected\])\S/m,
  /(?<!\d:?)(?:\d+[:,]\d+(?:\) ?:|:| -)?|\d+(?:\) ?:|:)) +error\b/m,
  /^(?:error(?:\[[\w-]+\])?:|[A-Z]+\d{3,4}) .*\n *--> /m,
  /^In \S.* line \d+:$/m
];
var CLEAR = [
  /(?<![\d.,/])(?:100%|[1-9]\d*) (?:\w+ )?(?:pass(?:ed|ing)?|succe(?:eded|sses|ssful|ss))\b/i,
  /(?<![\w./,-])([1-9][\d,]*) ?\/ ?\1 (?:\([\d.]+ ?%\) )?(?:[\w-]+ ){0,2}pass(?:ed|ing)?\b/i,
  /\b(?:pass(?:ed)?|succeeded|ok)\b(?:[:=]| *\])? *(?:Total )?(?:100%|[1-9](?![\d.]*%))/i,
  /(?<![\d.,/])(?:0|no) (?:[a-z]+ ){0,3}?(?:errors?|fail(?:ed|ures?|ing)?|issues?|problems?|offenses?|violations?|vulnerabilities|remaining)\b/i,
  /\b(?:fail(?:ed|ures?)?|errors)\b[:=]? *0\b/i,
  /^# ERROR: 0$/,
  // the last is Automake's
  /^ok\s+\S+\s+(?:\(cached\)|[\d.]+s)/,
  /^(?:\W*|Result: )(?:OK|PASS)(?: \(.{0,200}\))?\W*$/,
  /\.\.\.Passed$| PASSED in [\d.]+s$/,
  /(?<!\bnot )\b(?:all|everything)\b.{0,80}\b(?:pass(?:ed|es)?|ok|good|clean|fine|green)\W*$/i,
  /\bBUILD SUCCESS(?:FUL)?\b|\bTEST SUCCEEDED\b|^Build succeeded|^Success! |\bSuccessfully ran target|\bcongratulations :\)|\brated at 10\.00\/10|^Checked \d+ files?(?: in .*\. No fixes applied\.)?$|\bAll specs passed!|\bwas successful\b|: success$|^ *Finished `?\w+`? .*target\(s\)/
];
var SOME_BAD = /(?<![\d.,/])[1-9]\d* (?:(?!expected )\w+ )?(?:fail(?:ed|ing|s|ures?)?|error(?:s|ed)?|issues?|invalid|undefined|broken|violations?|vulnerabilit(?:y|ies))\b(?! \(\d+ fixed, 0 remaining\))|\b([1-9]\d*) offenses? detected(?!, \1 offenses? corrected)|\bAFFECTING\b|\btoo many\b|\brated at -?\d\.|^rspec .+(?::\d+|\[[\d:]+\]'?) #/i;
var LACKING = [/^[ \t]*[\u2715-\u2718\u00D7\u274C](?! \d+ problems? \(0 errors|[^\w\n]*(?:0 \w+|(?:\w+ ){0,2}\w+ ?[:=]? ?(?<![\d.,])0)[ \t]*(?:$|[,(|])) ?\S/m, /^(?:#|\u2139) pass +0$/m, /^# XPASS: +[1-9]/m, /(?<![\d.,/])[1-9]\d* (?:\w+ )?not pass(?:ed|ing)?\b/i];
var CUT_OFF = [
  // dotnet test in its two forms, the second of which counts a test program that crashed as `error: 1`; Meson and Ninja.
  /\bTest Run (?:Aborted|Canceled)(?:\.| with error )|^(?:Total tests: Unknown$| *Test run summary: (?:Aborted|Minimum expected )| {2}error: [1-9]\d*$)/m,
  /^(?:(?:Timeout|Unexpected Pass): {3,}[1-9]\d* *$|ninja: build stopped: )/m,
  // Jest, RSpec, Minitest, Jasmine, ExUnit and behave; pytest, Vitest and AVA.
  /\bTest run was interrupted\.$|^(?:RSpec is shutting down and will print the summary report|Incomplete: [a-z]|Aborting test suite, |[.EFS]*(?:Interrupted\. Exiting\.\.\.$|ABORTED: ))|\b[1-9]\d* (?:hook|cleanup)_error\b/m,
  /^(?:Tests pass, but maximum allowed warnings exceeded\b| *Leaks +[1-9]| *[1-9]\d* (?:tests? remained pending after a timeout|unhandled rejections?)$)/m,
  // nextest, which names a total only where it ran fewer; nox; and ScalaTest.
  /^ *Summary \[ *[\d.]+s\] (?:\d+\/\d+ (?:test|benchmark)s? run: |.*; cancelled due to )/m,
  /^nox > \* .*: (?:failed|aborted)\b/m,
  /\*\*\* (?:RUN|\d+ SUITES?) ABORTED \*\*\*|\bSuites: completed \d+, aborted [1-9]|^(?:\[\w+\] )?Run aborted(?:\.$| after )/m
];
var SOME = String.raw`(?<![\w./,-]|\b(?:attempt|try|run|step|stage|phase|shard|part|round|iteration|job|batch|task|test|suite|check) #?)(\d+(?:,\d{3})*)`;
var PASSES = "pass(?:e[ds]|ing)?|succe(?:eded|ssful|ss)";
var [ALL, GOOD] = [String.raw`(?:the )?(\d[\d,]*)(?![\d/-]|\.\d)`, String.raw`\b(?:${PASSES})\b`];
var COUNTS = [
  String.raw`${SOME}(?: ?/ ?| (?:\w+ ){0,2}of )${ALL}(?: \([\d.]+ ?%\))? (?:(?!all\b|every|\d)[\w-]+ ){0,3}(?:${GOOD}|ok\b)`,
  String.raw`(?:${GOOD}|\bok(?=:))[:=]? *${SOME}(?: ?/ ?| (?:\w+ ){0,2}of )${ALL}`,
  String.raw`${SOME} (?:\w+ )?${GOOD} (?:out )?of ${ALL}`
].map((source) => new RegExp(source, "gi"));
var LOST = "timed[ -]?out|timeouts|crashed|hung";
var LEFT = String.raw`skip(?:s|ped)?|todos?|pending|disabled|ignored|excluded|deselected|omitted|not ?run|inconclusive|incomplete|risky|warn(?:ed|ings?)?|no-op|reused|cached|written|updated|expected fail(?:ures?)?|failed as expected` + String.raw`|x(?:fail|pass)(?:ed)?|flaky|retr(?:y|ies)|(?<=\bfailures?, \d+ )exceptions?`;
var [COUNTED, NOUN] = [`(${PASSES}|${LOST}|${LEFT}|fail(?:ed|ures?)?|errors?)`, "(?:tests?|specs?|scenarios?|examples?|(?:test )?cases?)"];
var AFTER2 = String.raw`(\d+(?:,\d{3})*)(?![\w%/]|[.,]\d)`;
var TALLY = new RegExp(String.raw`${SOME} (?:${NOUN} )?(?:was |were )?${COUNTED}\b(?! ?[:=])|\b${COUNTED}[ :=]*${AFTER2}`, "gi");
var END = String.raw`(?= *(?:$|[,;|()\]]|[.:](?!\w)|[a-z]+ *[:=]))`;
var TOTAL = new RegExp([
  String.raw`${SOME} (?:total(?: ${NOUN})?|${NOUN}(?: (?:run|total|in total|executed))?)${END}`,
  String.raw`\b(?:total(?: ${NOUN})?(?: run)?\b[ :=]*|${NOUN}(?: (?:run|count|total))? *[:=] *)${AFTER2}${END}`,
  String.raw`^\W*Test(?:s| Files) .*\((\d+)\) *$`
].join("|"), "gi");
var numberOf = (text2) => Number(text2.replaceAll(",", ""));
var isAll = (words2) => new RegExp(`^(?:${words2})$`, "i");
var [IS_PASSED, IS_LOST, IS_BAD] = [isAll(PASSES), isAll(LOST), /^(?:fail(?:ed|ures?)?|errors?)$/i];
function tally(row) {
  let [passed, left, isLost] = [null, 0, false];
  for (const { 1: before, 2: first, 3: last, 4: after, index } of row.matchAll(TALLY)) {
    const [word2, count2] = [first ?? last, numberOf(before ?? after)];
    if (IS_PASSED.test(word2)) passed = (passed ?? 0) + count2;
    else if (IS_LOST.test(word2)) isLost ||= count2 > 0 && !/\([^()]*$/.test(row.slice(Math.max(0, index - 80), index));
    else if (!IS_BAD.test(word2)) left += count2;
  }
  return { passed, left, isLost: isLost && (passed !== null || !/[a-z]/i.test(row.replace(TALLY, ""))) };
}
function isShort2(rows) {
  const totals = /* @__PURE__ */ new Map();
  for (const row of [...rows].reverse()) {
    const words2 = row.replace(/[\d.,]+/g, "");
    const whole = totals.get(words2) ?? /* @__PURE__ */ new Set();
    totals.set(words2, whole);
    const { passed, left, isLost } = tally(row);
    if (isLost) return true;
    const pairs = COUNTS.flatMap((count2) => [...row.matchAll(count2)].map(([, some, all]) => [numberOf(some), numberOf(all)]));
    if (passed !== null) for (const [, before, after, own2] of row.matchAll(TOTAL)) pairs.push([passed, numberOf(before ?? after ?? own2)]);
    for (const [some, total] of pairs) {
      if (some + left >= total) whole.add(total);
      else if (!whole.has(total)) return true;
    }
  }
  return false;
}
var TROUBLE = /(?:\b|[a-z])(?:error|fail(?:ed|ure|s|ing)?|exception|fatal|panic(?:ked)?|abort(?:ed|ing)?|killed|terminated|traceback)s?\b|\bERR[!_]|\b(?:exit(?:ed)?|rc|status)\b.{0,20}?[1-9]|segmentation|\b(?:not found|no such|no module named|unrecogni[sz]ed|went wrong|does not (?:contain|exist)|can(?:no|')t|could(?: not|n't))\b|[^\s\d:]:\d/i;
var HANDS_ON = /^(?:tail|cat|tee|less|more|sort|uniq|Select-Object|select|Out-(?:String|Host))(?!\S)/i;
var CUTS = /^(?:head(?!\S)|(?:Select-Object|select)\b(?!.* -Last ))/i;
var SHOWS = /^(?:tail|head|cat|[ef]?grep|rg|sed|g?awk|cut|sort|uniq)$/;
var isSeeking = (one) => /(?:^|[ /])(?:[efg]?grep|rg|ack|ag) /.test(one) && / -\w*v/.test(one) ? !/\b(?:fail|err)/i.test(one) : /fail|err/i.test(one);
var REWRITES = /^(?:(?:tr|cut|col|fold|nl|expand|paste)(?: |$)|perl -[ln\d]*p|sed(?: -(?:[Eeru]+|-regexp-extended|-unbuffered))*(?:[; ]+(?:-e )?s([^\w\s\\])(?:\\.|(?!\1)[^\\])*\1(?:\\.|(?!\1)[^\\])*\1[gI]*)+$)/;
var rowsOf = (tail) => / (?:-n ?|--lines[= ])?\+/.test(tail) ? Infinity : Number(/ -(?:n ?|-lines[= ]|Last )?(\d+)(?!\S)/i.exec(tail)?.[1] ?? (/^tail(?: -[fFqv])*$/i.test(tail) ? 10 : 0));
var ECHOS = 100;
var ECHOES = /^(?:echo|printf|Write-(?:Host|Output))$/i;
var CODE2 = /^(?:[^$]*\\n)?((?:(?!\\n)[^$])*)\$\{?(?:(\?|LASTEXITCODE)|(?:PIPESTATUS\[0|pipestatus\[1)\])\}?([^$]*)$/i;
function heard({ commands, at }, rows) {
  const bare2 = rows.map((row) => row.trim());
  const [own2, printed2] = [/* @__PURE__ */ new Set(), new Set(bare2)];
  const { words: words2, loops, depth } = commands[at];
  const [isTurned, isKept] = [words2.includes("!"), endsWell(words2)];
  let says = null;
  const texts = commands.slice(0, ECHOS).map((command) => {
    const [name = "", ...args] = unwrapped(command.words).rest;
    return ECHOES.test(name) ? args.filter((arg) => !/^-[neE]+$/.test(arg)).join(" ").trim() : null;
  });
  const codes = /* @__PURE__ */ new Map();
  for (const [n, text2] of texts.entries()) {
    if (text2 === null) continue;
    const command = commands[n];
    const follows = (signs, last) => n > at && commands[n - 1].then === last && commands.slice(at, n - 1).every(({ then = "" }) => signs.includes(then));
    const [, label, status, after = ""] = CODE2.exec(text2) ?? [];
    if (label !== void 0) {
      const codeIn = (row) => row.startsWith(label) && row.endsWith(after) ? row.slice(label.length, row.length - after.length) : "";
      const found = codes.get(text2) ?? bare2.filter((one) => /^\d+$/.test(codeIn(one))).slice(loops ? 0 : -texts.filter((one) => one === text2).length);
      codes.set(text2, found);
      if (!found.length) continue;
      for (const row of found) own2.add(row);
      const isNext = follows([status ? "&&" : "|"], ";") && (!!status || commands.slice(at, n).every((one) => one.depth === depth));
      if (found.some((row) => !Number(codeIn(row)) === (isTurned && isNext && !!status))) return { rest: rows, says: false };
      if (isNext && !isKept && !(isTurned && status)) says = true;
    } else {
      const lines = text2.split(/\\n|\n/).map((line) => line.trim()).filter(Boolean);
      if (!lines.length || !lines.every((line) => printed2.has(line))) continue;
      const isNext = follows(["&&"], "&&");
      if (isTurned && isNext || follows(["&&", "||", "|"], "||") || n > at && command.words[0] === "else") return { rest: rows, says: false };
      if (isNext && !isKept && (!loops || command.then === "||")) says = true;
      for (const line of lines) own2.add(line);
    }
  }
  return { rest: rows.filter((_, n) => bare2[n] && !own2.has(bare2[n])), says };
}
var LEFT_OUT = /^(?:#|\u2139) (?:skipped|todo) [1-9]/m;
var WAYS = 50;
function waysOf({ commands, at }) {
  const own2 = commands.slice(at);
  const isAway = own2.some((command) => command.isAway);
  const files = /* @__PURE__ */ new Map();
  const named4 = (name) => name.replace(/^(?:\.\/)+/, "").replace(/\$\{(\w+)\}/g, "$$$1");
  const heldIn = (words2, isEcho) => (isEcho ? words2.flatMap((word2) => named4(word2).match(/\$\w+/g) ?? []) : words2).flatMap((one) => files.get(named4(one)) ?? []);
  const write = (name, loops) => void files.set(named4(name), { loops: files.get(named4(name))?.isSeen === false ? Infinity : loops, isSeen: false });
  const ways = [[]];
  let [isIn, isAfter, isCaught, isForAll, level] = [true, false, false, false, Infinity];
  for (let n = at + 1; n < commands.length; n++) {
    const { words: before, then, depth = 0, into = [], isAll: isAll2, loops: round = 0 } = commands[n - 1];
    const { words: words2, loops: within2 = 0 } = commands[n];
    const isLine = ECHOES.test(before[0] ?? "") && isAll2 === void 0;
    const held2 = isLine && into.length ? heldIn(before, true) : [];
    let from = n - 1;
    if (commands[n - 2]?.then === "$(") while (from > at && n - from < ECHOS && (commands[from - 1].depth ?? 0) > depth) from--;
    const inner2 = commands.slice(from, n - 1).filter((command) => !command.isMute);
    const loops = n - from >= ECHOS || isMany(inner2, round) ? Infinity : round;
    if (!isLine || held2.length || inner2.length) for (const file of into) write(file, isAll2 || held2.length > 1 ? Infinity : Math.max(loops, ...held2.map((one) => one.loops)));
    const name = from < n - 1 && /^\w+(?=\+?=)/.exec(before.find((word2) => ASSIGN.test(word2)) ?? "")?.[0];
    if (name) write(`$${name}`, loops);
    isCaught ||= then === "$(" && depth <= level;
    const isEcho = isCaught && ECHOES.test(words2[0] ?? "") && words2.some((word2) => word2.includes("$"));
    const isNew = then !== "|" && (depth <= level || !isIn);
    if (isNew) {
      isIn = isEcho || isAway && SHOWS.test(words2[0] ?? "");
      const shown2 = isIn ? heldIn(words2, isEcho) : [];
      isAfter = !shown2.length || shown2.length > 1 && words2[0] !== "tail" || shown2.some((one) => one.loops > within2);
      for (const file of shown2) file.isSeen = true;
      isForAll = false;
      if (isIn && ways.length < WAYS) ways.push([]);
    } else if (then === "|") {
      isIn ||= depth < level;
      isForAll ||= depth < (commands[n - 2]?.depth ?? 0);
      isAfter ||= isForAll && ways.length > 1;
    }
    level = isNew && isIn ? commands[n].depth ?? depth : Math.min(level, depth);
    if (!isIn || isEcho) continue;
    const step2 = { line: words2.join(" "), isAfter };
    for (const way of isForAll ? ways : ways.slice(-1)) way.push(step2);
  }
  return ways;
}
var isTelling = (picks) => picks.some(isSeeking) && picks.every((one) => isSeeking(one) || REWRITES.test(one));
function showsPass(check, output) {
  const { commands, at } = check;
  const text2 = plain2(output).replace(/\r\n?|[\u2028\u2029]/g, "\n").replace(PASSED, "").replace(LAST_COUNT, " ?").trimEnd();
  const rows = text2.split("\n");
  const { rest: others, says } = heard(check, rows);
  const isOver2 = passesOver(commands[at].words);
  const rest = isOver2 ? others.filter((row) => !/\bBUILD SUCCESS\b/.test(row)) : others;
  const shown2 = rest.join("\n");
  if (PERSISTED.test(output) || says === false || FAILED.some((one) => one.test(shown2))) return false;
  if (says && !check.isElse) return true;
  if ([...LACKING, ...CUT_OFF].some((one) => one.test(shown2)) || isShort2(rest) || LEFT_OUT.test(shown2) && !RAN.test(shown2)) return false;
  const [isAway, ways] = [commands.slice(at).some((command) => command.isAway), waysOf(check)];
  const way = ways.flat();
  const pipe = way.map(({ line }) => line);
  const picks = pipe.filter((one) => !HANDS_ON.test(one));
  if (check.isMixed || pipe.some((one) => CUTS.test(one)) || picks.length && !ways.some((one) => isTelling(one.map(({ line }) => line).filter((line) => !HANDS_ON.test(line))))) return false;
  const count2 = plain2(output).trim().split("\n").length;
  if (check.isOneOf && way.some(({ line, isAfter }) => isAfter && /^(?:tail|Select-Object|select)(?!\S)/i.test(line) && 2 * count2 >= rowsOf(line))) return false;
  const clear = rest.map((row) => CLEAR.some((one) => one.test(row)) && !SOME_BAD.test(row));
  const isTroubled = (from) => rest.some((row, n) => n >= from && !clear[n] && (TROUBLE.test(row) || SOME_BAD.test(row)));
  if (clear.includes(true)) return !isTroubled(check.isOneOf ? 0 : clear.lastIndexOf(true)) && (!pipe.some((one) => ROW.test(one)) || rest.some((row) => TOLD.test(row)));
  if (picks.length || isAway || commands.slice(at).some(({ then }) => then === "$(")) return false;
  const isUnsure = check.isElse || !!check.isLeft;
  if (isUnsure && !rest.length) return false;
  return rest.every((row) => AROUND.test(row)) && isQuiet(check) && !pipe.some((one) => SHORT.test(one)) || !isUnsure && !isOver2 && TELLS.test(base(unwrapped(commands[at].words).rest[0] ?? "")) && !HELP.test(shown2) && !isTroubled(0);
}
var isOpen = (check, output) => BACKGROUND.test(output) || (check.isLost || check.isElse || !!check.isLeft) && !showsPass(check, output);
function verdictOn(line, { tool, output, isError = false }, where) {
  const isPosix = tool === "Bash";
  const check = checkIn(line, where, isPosix);
  if (!check || neverRan(check, output, isError)) return null;
  return { check, isPassed: !isError && !isOpen(check, output), away: BACKGROUND.exec(output)?.[1] ?? null, isAnyway: checkIn(line, { ...where, changed: /* @__PURE__ */ new Set() }, isPosix) !== null };
}
var settles = ({ isPassed, away }, hasChanged) => isPassed || !hasChanged && !away;
function sawPass(check, id, named4, read3) {
  if (!named4.includes(`${id}.output`)) return false;
  const text2 = plain2(read3).replace(/^ *\d+\t/gm, "");
  const codes = [...text2.matchAll(/^\[(?:exited with code (\d+)|killed)\]$/gm)].map(([, code]) => code);
  const own2 = text2.replace(/^\[exited with code 0\]$/gm, "");
  return codes.length > 0 && codes.every((code) => code === "0") && !neverRan(check, own2) && !isOpen(check, own2);
}

// classic/machine.ts
import { execFile } from "node:child_process";
import { constants, createReadStream } from "node:fs";
import { access, readdir, readFile, realpath, stat } from "node:fs/promises";
import { userInfo } from "node:os";
import { basename, dirname, join, resolve as resolve2 } from "node:path";
var PLUGIN = "model-router";
var OPTIONS2 = [...Object.entries(CHOICES).filter(([, one]) => !("modOnly" in one)).map(([name]) => name), ...Object.keys(OWN_KEYS)];
var SETTINGS_MAX = 2097152;
var LINK_MAX = 1048576;
var ADDED2 = 1e3;
var DEEP2 = 8;
var RUN_MS = 2e3;
var DAY_MS = 864e5;
var COUNTS2 = new RegExp([...Object.keys(KEYS).filter((key) => !KEYS[key].isUsual), "CLAUDE_CODE_", "ANTHROPIC_", "policyHelper"].join("|"));
var CONTROLS = ["managedSourcesBehavior", "wslInheritsWindowsSettings"];
var isOf2 = (codes) => (error) => codes.includes(error.code ?? "");
var isMissing = isOf2(["ENOENT", "ENOTDIR"]);
var isDenied = isOf2(["EACCES", "EPERM"]);
var isShut2 = isOf2(["EACCES", "EPERM", "EISDIR", "ELOOP", "ENAMETOOLONG"]);
var noting = (lost) => (error) => {
  if (!isShut2(error)) lost.push(error);
  return error;
};
var real = (path) => realpath(path).catch(() => resolve2(path));
var fromHome = (path, home) => path.replace(/^~(?=[\\/]|$)/, home);
var managedFolder = (platform) => platform === "darwin" ? "/Library/Application Support/ClaudeCode" : platform === "win32" ? "C:\\Program Files\\ClaudeCode" : "/etc/claude-code";
var endOf2 = (program, args, more = {}) => new Promise((done) => execFile(program, args, { cwd: dirname(process.execPath), timeout: RUN_MS, maxBuffer: 8 * SETTINGS_MAX, windowsHide: true, ...more }, (error, out) => done({ error, out: String(out) }))).catch((error) => ({ error, out: "" }));
var printed = (program, args) => endOf2(program, args).then(({ error, out }) => error ? null : out);
async function textOf2(path, max = SETTINGS_MAX) {
  try {
    const found = await stat(path);
    if (!found.isFile()) throw Object.assign(new Error("no file"), { code: "EISDIR" });
    if (found.size > max) return null;
    const parts = [];
    for await (const part of createReadStream(path, { end: max })) parts.push(part);
    const raw = Buffer.concat(parts);
    if (raw.length > max) return null;
    return (raw[0] === 255 && raw[1] === 254 ? raw.toString("utf16le") : raw.toString("utf8")).replace(/^\ufeff/, "");
  } catch (error) {
    if (isMissing(error)) return null;
    throw error;
  }
}
var isTaken2 = ({ availableModels: list = [] }) => Array.isArray(list) && list.every((one) => typeof one === "string");
async function settingsIn(path, lost, strict = false) {
  const text2 = await textOf2(path).catch((error) => isDenied(noting(lost)(error)) && strict ? null : void 0);
  if (text2 === void 0) return null;
  if (!text2?.trim()) return {};
  try {
    const found = JSON.parse(text2);
    return isDict(found) && (strict || isTaken2(found)) ? found : strict ? null : {};
  } catch {
    return strict ? null : {};
  }
}
function merged(low, high, key = "", left = DEEP2) {
  if (left && isDict(low) && isDict(high)) {
    return Object.fromEntries([.../* @__PURE__ */ new Set([...Object.keys(low), ...Object.keys(high)])].map((name) => [name, !(name in high) ? low[name] : name in low ? merged(low[name], high[name], name, left - 1) : high[name]]));
  }
  return Array.isArray(low) && Array.isArray(high) && key !== "fallbackModel" ? [...low, ...high] : high;
}
var together = (files) => files.includes(null) ? null : files.filter((one) => Object.keys(one).length).reduce((all, one) => all ? merged(all, one) : one, null) ?? {};
var listed3 = (one) => {
  if (!one || Array.isArray(one.deniedModels)) return one;
  const { deniedModels: _, ...rest } = one;
  return rest;
};
async function managedFiles({ managed }, lost) {
  const folder = join(managed, "managed-settings.d");
  const names = await readdir(folder).catch((error) => isMissing(error) || isDenied(noting(lost)(error)) ? [] : null);
  if (!names) return null;
  const parts = names.filter((name) => name.endsWith(".json") && !name.startsWith(".")).sort().map((name) => join(folder, name));
  return together(await Promise.all([join(managed, "managed-settings.json"), ...parts].map((path) => settingsIn(path, lost, true).then(listed3))));
}
async function profile({ platform }) {
  if (platform !== "darwin") return {};
  const top = "/Library/Managed Preferences";
  const files = await Promise.all([top, join(top, userInfo().username)].map((folder) => join(folder, "com.anthropic.claudecode.plist")).map(async (path) => {
    if (!await access(path, constants.R_OK).then(() => true, () => false)) return {};
    const found = parsedStrictly(await printed("/usr/bin/plutil", ["-convert", "json", "-o", "-", path]));
    const nested = typeof found?.Settings === "string" ? parsedStrictly(found.Settings) : found?.Settings;
    return found && nested !== null ? isDict(nested) ? merged(found, nested) : found : null;
  }));
  return together(files);
}
var keyOf = (hive) => `${hive}\\SOFTWARE\\Policies\\ClaudeCode`;
async function registry({ platform }, hive) {
  if (platform !== "win32") return {};
  const ask = ["query", keyOf(hive), "/v", "Settings", "/reg:64"];
  const old = await printed("reg", ask);
  if (old === null) return {};
  const found = await printed("cmd", ["/d", "/c", `chcp 65001 >nul & reg ${ask.join(" ")}`]) ?? old;
  return parsedStrictly(/^[ \t]*Settings\s+REG_(?:EXPAND_)?SZ\s+([^]*)$/m.exec(found)?.[1] ?? null);
}
async function ownRegistry(host2) {
  const own2 = await registry(host2, "HKCU") ?? {};
  if (!Object.keys(own2).length) return own2;
  const key = keyOf("HKLM");
  const [opened, above2] = await Promise.all([key, key.replace(/\\ClaudeCode$/, "")].map((one) => printed("reg", ["query", one, "/reg:64"])));
  return opened === null && /\\ClaudeCode\s*$/m.test(above2 ?? "") ? {} : listed3(own2);
}
function parsedStrictly(text2) {
  try {
    const found = JSON.parse(text2 ?? "");
    return isDict(found) ? found : null;
  } catch {
    return null;
  }
}
async function delivered(config, lost) {
  const path = join(config, "remote-settings.json");
  const [text2, at] = await Promise.all([textOf2(path).catch((error) => void noting(lost)(error)), textOf2(`${path}.synced-at`).catch(() => null)]);
  if (!text2?.trim()) return text2 === void 0 ? null : {};
  if (Date.now() - Number(at ?? 0) > DAY_MS) return COUNTS2.test(text2) ? null : {};
  const sent = parsedStrictly(text2);
  delete sent?.policyHelper;
  return sent;
}
async function policyOf(host2, config, lost) {
  const [sent, ...found] = await Promise.all([delivered(config, lost), profile(host2), registry(host2, "HKLM"), managedFiles(host2, lost)]);
  if (!sent || found.some((one) => !one || "policyHelper" in one)) return null;
  const [server, ...ranked] = [sent, ...found].map((one) => Object.fromEntries(Object.entries(listed3(one)).filter(([key, value]) => value !== null || key === "availableModels")));
  const sets = (one) => Object.keys(one).some((key) => !CONTROLS.includes(key));
  const own2 = ranked.filter(sets);
  const decides = [server, ...ranked].find((one) => sets(one) || "managedSourcesBehavior" in one);
  const below2 = own2.length ? composed(own2, decides?.managedSourcesBehavior === "merge") : await ownRegistry(host2);
  return sets(server) ? composed([server, below2], true) : below2;
}
function composed(own2, isMerged) {
  const first = (key) => own2.findIndex((one) => key in one);
  const [list, map] = [first("availableModels"), first("modelOverrides")];
  const whole = keysOf("isWhole").filter((key) => first(key) >= 0).map((key) => [key, own2[first(key)][key]]);
  const all = isMerged ? { ...together([...own2].reverse()), ...Object.fromEntries(whole) } : { ...own2[0] };
  if (isMerged && list >= 0 && list < map) delete all.modelOverrides;
  if (isMerged && own2.some((one) => one.availableModelsMatch === "exact")) all.availableModelsMatch = "exact";
  const caps = own2.map((one) => one.maxEffortLevel).filter(isEffort);
  const envs = own2.map(({ env }) => env).filter((env) => env !== void 0);
  return { ...all, ...caps.length ? { maxEffortLevel: lowest(caps) } : {}, ...envs.length && envs.every(isDict) ? { env: Object.assign({}, ...envs.reverse()) } : {} };
}
var answers = /* @__PURE__ */ new WeakMap();
function gitRefuses(host2, folder) {
  const known = answers.get(host2) ?? /* @__PURE__ */ new Map();
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^GIT_(?:DIR|WORK_TREE|COMMON_DIR)$/i.test(name)));
  answers.set(host2, known);
  const answer2 = known.get(folder) ?? endOf2("git", ["-C", folder, "rev-parse", "--git-dir"], { env }).then(({ error }) => error?.code === 128);
  known.set(folder, answer2);
  return answer2;
}
async function isOwn(host2, folder) {
  if (host2.uid === null) return !await gitRefuses(host2, folder);
  const owners = await Promise.all([folder, join(folder, ".git"), join(folder, ".claude")].map((path) => stat(path).then(({ uid }) => uid, (error) => isMissing(error) ? host2.uid : null)));
  return owners.every((uid) => uid === host2.uid);
}
async function mainOf(top) {
  const text2 = (await textOf2(join(top, ".git"), LINK_MAX).catch(() => null))?.trim() ?? "";
  const link = text2.startsWith("gitdir:") && text2.slice("gitdir:".length).trim();
  if (!link) return null;
  const folder = resolve2(top, link);
  const shared = resolve2(folder, (await textOf2(join(folder, "commondir"), LINK_MAX).catch(() => null) ?? "").trim());
  if (join(shared, "worktrees", basename(folder)) !== folder) return null;
  const common = await real(shared);
  return basename(common) === ".git" ? dirname(common) : common;
}
var wordOf = (settings, read3) => ["policy", "local", "project", "user"].map((source) => settings[source]).map((one) => isDict(one) ? read3(one) : void 0).find((word2) => word2 !== void 0);
var mainFor = async ({ near, main }, kind) => main && !await stat(join(near.at(-1), ".claude", kind)).then((found) => found.isDirectory(), () => false) ? [main] : [];
var isFolder = (one, other) => isSame3(...[one, other].map((path) => slashed(resolve2(slashed(path)))));
function ownFolders({ env, home }) {
  const usual = join(home, ".claude");
  const plugins = /^(.+)[\\/]data[\\/][^\\/]+[\\/]?$/.exec(env.CLAUDE_PLUGIN_DATA ?? "")?.[1];
  const moved = env.CLAUDE_CODE_PLUGIN_CACHE_DIR && fromHome(env.CLAUDE_CODE_PLUGIN_CACHE_DIR, home);
  const holder = plugins && /^(.+)[\\/]plugins$/.exec(plugins)?.[1];
  const config = holder && (isFolder(holder, usual) || !moved || !isFolder(moved, plugins)) ? holder : env.CLAUDE_CONFIG_DIR || usual;
  return { config, plugins: plugins ?? join(config, "plugins") };
}
async function placeOf(host2, root) {
  const place = { ...await projectOf(host2, root), ...ownFolders(host2) };
  const theirs = await projectSettings(host2, place);
  const { permissions } = theirs.local ?? {};
  const listed5 = isDict(permissions) ? permissions.additionalDirectories : null;
  const added = (Array.isArray(listed5) ? listed5 : []).filter((path) => typeof path === "string" && !!path);
  return { ...place, theirs, added: added.slice(0, ADDED2).map((path) => resolve2(root, fromHome(path, host2.home))), hasMore: added.length > ADDED2 };
}
async function projectOf(host2, root) {
  const home = await real(host2.home);
  const near = [];
  for (let folder = root; ; folder = dirname(folder)) {
    if (await real(folder) === home) break;
    near.push(folder);
    if (await stat(join(folder, ".git")).catch(() => null)) {
      const isOthers = (host2.uid !== null || near.length > 1) && !await isOwn(host2, folder);
      return isOthers ? { root, near: [root], up: near, main: null } : { root, near, up: near, main: await mainOf(folder) };
    }
    if (dirname(folder) === folder) break;
  }
  return { root, near: [root], up: near.length ? near : [root], main: null };
}
async function projectSettings(host2, { root, near, main, config }) {
  const [own2, lost] = [await real(config), []];
  const top = main ?? near.at(-1);
  const read3 = async (folder, name) => {
    const path = join(folder, ".claude");
    return await real(path) === own2 && (folder !== root || name === "settings.json") ? {} : settingsIn(join(path, name), lost);
  };
  const far = top !== root && host2.platform !== "win32" && await isOwn(host2, top);
  const [project2, near_, top_] = await Promise.all([read3(root, "settings.json"), read3(root, "settings.local.json"), far ? read3(top, "settings.local.json") : {}]);
  return { project: project2, local: together([near_, top_]), apart: [project2, near_, top_], lost };
}
var settingOf = (value) => {
  try {
    return String(value);
  } catch {
    return null;
  }
};
function optionsIn(host2, { policy, user, project: project2, local }) {
  const saved = [user, policy].reduce((all, one) => {
    const configs = isDict(one?.pluginConfigs) ? Object.entries(one.pluginConfigs) : [];
    return configs.reduce((held2, [id, entry]) => id.split("@")[0] === PLUGIN && isDict(entry) && isDict(entry.options) ? { ...held2, ...entry.options } : held2, all);
  }, {});
  const set = [project2, local].map((one) => {
    const env = isDict(one?.env) ? one.env : {};
    return one && Object.keys(env).filter((key) => /^CLAUDE_PLUGIN_OPTION_/i.test(key)).map((key) => [host2.platform === "win32" ? key.toUpperCase() : key, settingOf(env[key])]);
  });
  const rankOf = (tier) => TIERS.indexOf(String(tier ?? "").trim().toLowerCase());
  return Object.fromEntries(OPTIONS2.map((name) => {
    const variable2 = `CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`;
    const value = host2.env[variable2];
    const isTheirs = (name !== "max_tier" || value !== saved.max_tier && rankOf(value) < rankOf(saved.min_tier)) && set.some((one) => !one || one.some(([key, text2]) => key === variable2 && (text2 === null || text2 === value)));
    return [name, isTheirs ? saved[name] : value];
  }));
}
async function overrides({ near, config }, lost) {
  const own2 = join(config, OVERRIDES);
  const user = overrideOf(await textOf2(own2, OWN_MAX).catch((error) => (noting(lost)(error), null)));
  for (const folder of near) {
    const path = join(folder, ".claude", OVERRIDES);
    if (!(await stat(path).catch(() => null))?.isFile()) continue;
    return await real(path) === await real(own2) ? { user } : { user, project: overrideOf(await textOf2(path, PROJECT_MAX).catch(() => null)) };
  }
  return { user };
}
async function readMachine(host2, place) {
  const env = new Map(VARIABLES.flatMap((name) => host2.env[name] ? [[name, host2.env[name]]] : []));
  const { apart, lost: theirs, ...both } = place.theirs;
  const lost = [...theirs];
  const [policy, user, files, shipped] = await Promise.all([
    policyOf(host2, place.config, lost),
    settingsIn(join(place.config, "settings.json"), lost),
    overrides(place, lost),
    readFile(join(host2.plugin, "config/models.json"), "utf8")
  ]);
  const settings = Object.fromEntries(Object.entries({ policy, user, ...both }).filter(([, found]) => found));
  return {
    files: { shipped: JSON.parse(shipped), ...files },
    options: optionsIn(host2, { policy, user, ...both }),
    env,
    settings,
    apart,
    anyCase: host2.platform === "win32",
    lost
  };
}

// classic/scene.ts
import { join as join5 } from "node:path";

// classic/agents.ts
import { open, readdir as readdir3, realpath as realpath2, stat as stat3 } from "node:fs/promises";
import { basename as basename3, join as join3, relative } from "node:path";
import { setImmediate as turn } from "node:timers/promises";

// classic/budget.ts
var STEPS = 4e4;
var SEARCH_MS = 3500;
var AT_ONCE = 100;
var Spent = class extends Error {
};
function budget(steps = STEPS, ms = SEARCH_MS) {
  const until = performance.now() + ms;
  let left = steps;
  return (taken2) => {
    left -= taken2;
    if (left < 0 || performance.now() > until) throw new Spent("a search took too long");
  };
}
var budgetOf = ({ until = Infinity }) => budget(STEPS, Math.min(SEARCH_MS, until - performance.now()));
async function each(all, spend, work) {
  const made = [];
  for (let n = 0; n < all.length; n += AT_ONCE) {
    const now = all.slice(n, n + AT_ONCE);
    spend(now.length);
    made.push(...await Promise.all(now.map(work)));
  }
  return made;
}

// classic/plugins.ts
import { readdir as readdir2, stat as stat2 } from "node:fs/promises";
import { basename as basename2, delimiter, dirname as dirname2, isAbsolute, join as join2, resolve as resolve3, sep } from "node:path";
var MANIFEST = ".claude-plugin/plugin.json";
var MARKET = ".claude-plugin/marketplace.json";
var BESIDE2 = "@skills-dir";
var OWN3 = "model-router";
var LARGEST2 = 16 * 1024 * 1024;
var LOCK = "strictPluginOnlyCustomization";
var PATHS = {
  skills: "",
  commands: "",
  workflows: "",
  outputStyles: "",
  types: ".d.ts",
  agents: ".md",
  hooks: ".json",
  mcpServers: ".json",
  lspServers: ".json"
};
var FORMED = ["dependencies", "engines", "userConfig", "channels", "settings", "experimental", "themes", "monitors"];
var wholeOf = async (path) => await textOf2(path, LARGEST2).catch(() => "") ?? (await stat2(path).catch(() => null) ? "" : null);
var jsonIn = async (path) => parsed(await wholeOf(path));
var dictOf = (value) => isDict(value) ? value : {};
var isPath = (value) => typeof value === "string" && !!value;
var isFolder2 = (path) => stat2(path).then((one) => one.isDirectory(), () => false);
var isWithin = (folder, path) => path === folder || path.startsWith(folder.endsWith(sep) ? folder : folder + sep);
var isInside2 = async (folder, path) => isWithin(await real(folder), await real(path));
function locks(settings, kind) {
  const lock = settings[LOCK] ?? false;
  return Array.isArray(lock) ? kind ? lock.includes(kind) : lock.length > 0 : lock !== false;
}
async function lockOf({ config }, { policy }, kind) {
  if (isDict(policy) && locks(policy, kind)) return true;
  const sent = await textOf2(join2(config, "remote-settings.json")).catch(() => void 0);
  return !isDict(policy) || sent === void 0 || locks(parsed(sent), kind) ? void 0 : false;
}
function isTaken3({ name, version: version2 = "", defaultEnabled = true, ...others }) {
  const isFile = (one, end) => isPath(one) && one.startsWith("./") && one.endsWith(end);
  return typeof name === "string" && /^[\w.-]+$/.test(name) && typeof version2 === "string" && typeof defaultEnabled === "boolean" && Object.entries(others).every(([key, value]) => key in PATHS ? [value].flat().every((one) => isFile(one, PATHS[key])) : !FORMED.includes(key));
}
async function marketOf(market) {
  const { source, installLocation } = dictOf(market);
  const { source: kind, path } = dictOf(source);
  const isHere = kind === "directory" || kind === "file";
  const at = isHere ? path : installLocation;
  if (!isPath(at)) return { plugins: [], tops: [], isHere };
  const { plugins, metadata } = await jsonIn(kind === "file" ? at : join2(at, MARKET));
  const [top, base2] = [kind === "file" ? dirname2(dirname2(at)) : at, dictOf(metadata).pluginRoot];
  return { plugins: (Array.isArray(plugins) ? plugins : []).map(dictOf), tops: [top, ...isPath(base2) ? [join2(top, base2)] : []], isHere };
}
async function installed({ plugins, near, main }, settings, spend) {
  const [held2, known] = await Promise.all(["installed_plugins.json", "known_marketplaces.json"].map((name) => jsonIn(join2(plugins, name))));
  const records = dictOf(held2.plugins);
  const tops = await Promise.all([near.at(-1), ...main ? [main] : []].map(real));
  const isOurs = async (path) => {
    const at = await real(path);
    return tops.some((top) => isWithin(top, at));
  };
  const { policy } = settings;
  const isFree = isDict(policy) && !["strictKnownMarketplaces", "allowedMarketplaces", "blockedMarketplaces"].some((key) => policy[key]);
  const markets = /* @__PURE__ */ new Map();
  const named4 = Object.values(settings).flatMap((one) => Object.keys(dictOf(dictOf(one).enabledPlugins))).filter((id) => !id.endsWith(BESIDE2));
  return (await each([.../* @__PURE__ */ new Set([...Object.keys(records), ...named4])], spend, async (id) => {
    const [entry = "", market = ""] = id.split("@");
    if (!markets.has(market)) markets.set(market, marketOf(known[market]));
    const { plugins: entries2, tops: from, isHere } = await markets.get(market);
    const told2 = entries2.filter((one) => one.name === entry);
    const copies = (Array.isArray(records[id]) ? records[id] : []).map(dictOf);
    const isUsed = async ({ installPath, projectPath }) => isPath(installPath) && await isFolder2(installPath) && (!isPath(projectPath) || await isOurs(projectPath));
    const at = (await Promise.all(copies.map(isUsed))).indexOf(true);
    const copy = copies[at];
    const isLate = at > 0 && [policy, settings.local, settings.user].some((one) => dictOf(dictOf(one).enabledPlugins)[id] === true);
    const sources = isHere || !copies.length ? told2.map(({ source }) => source).filter(isPath).flatMap((source) => from.map((top) => resolve3(top, source))) : [];
    const areThere = await Promise.all(sources.map(isFolder2));
    const lying = sources.filter((_, n) => areThere[n]);
    const cache = join2(plugins, "cache", market, entry);
    const kept2 = copies.length ? [] : (await readdir2(cache).catch(() => [])).map((name) => join2(cache, name));
    const paths = isHere && lying.length ? lying : copy ? [copy.installPath] : [...lying, ...kept2];
    const word2 = wordOf(settings, ({ enabledPlugins }) => [dictOf(enabledPlugins)[id]].find((one) => typeof one === "boolean" || Array.isArray(one)));
    const isOn = !paths.length || word2 === void 0 ? void 0 : word2 === true;
    return Promise.all((paths.length ? paths : [cache]).map(async (path) => {
      const text2 = await wholeOf(join2(path, MANIFEST));
      const manifest = parsed(text2);
      const isAlone = (!!copy && !isLate || isHere) && paths.length === 1;
      const isSure = isFree && isAlone && told2.length > 0 && (text2 === null || isTaken3(manifest)) && !await isOurs(path);
      const says = [...told2, ...copies.map((one) => dictOf(one.entryDeclarations))];
      return { path: resolve3(path), name: isPath(manifest.name) ? manifest.name : entry, manifest, told: says, rank: 0, isOn, isSure };
    }));
  })).flat();
}
function shutsBeside(policy) {
  const has = (list) => Array.isArray(list) && list.some((one) => dictOf(one).source === "skills-dir");
  const allowed = policy.strictKnownMarketplaces ?? policy.allowedMarketplaces;
  return locks(policy) || !!allowed && !has(allowed) || has(policy.blockedMarketplaces);
}
async function beside({ env, home }, { config, near, main }, settings, spend) {
  const given2 = (env.CLAUDE_CODE_PLUGIN_DIRS ?? "").split(delimiter).map((path) => fromHome(path.trim(), home)).filter(isAbsolute).map((path) => resolve3(path));
  const folders = [.../* @__PURE__ */ new Set([config, ...[...near, ...main ? [main] : []].map((folder) => join2(folder, ".claude"))])].map((folder) => join2(folder, "skills"));
  const listed5 = await Promise.all([...given2, ...folders].map((folder) => readdir2(folder).then((names) => names.map((name) => join2(folder, name)), () => [])));
  const isShut3 = shutsBeside(dictOf(settings.policy));
  return (await each([...given2, ...listed5.flat()], spend, async (path) => {
    const text2 = await wholeOf(join2(path, MANIFEST));
    spend(0);
    if (text2 === null && !(given2.includes(path) && (await readdir2(path).catch(() => [])).some((name2) => /^(?:skills|commands|agents|SKILL\.md)$/i.test(name2)))) return [];
    const manifest = parsed(text2);
    const name = isPath(manifest.name) ? manifest.name : basename2(path);
    const rank2 = [path, dirname2(path)].some((one) => given2.includes(one)) ? 0 : dirname2(path) === folders[0] ? 1 : 2;
    const word2 = wordOf(settings, ({ enabledPlugins }) => dictOf(enabledPlugins)[name + (rank2 ? BESIDE2 : "@inline")]);
    const isOn = !(rank2 && isShut3) && (word2 ?? manifest.defaultEnabled ?? true) === true;
    return [{ path, name, manifest, told: [], rank: rank2, isOn: isOn || void 0, isSure: rank2 === 1 && isDict(settings.policy) && isTaken3(manifest) }];
  })).flat();
}
async function rootsOf(host2, place, settings, spend = budgetOf(host2)) {
  const found = (await Promise.all([installed(place, settings, spend), beside(host2, place, settings, spend)])).flat();
  const own2 = await real(host2.plugin);
  const ours = new Set((await each(found.filter(({ name }) => name === OWN3), spend, async (root) => await real(root.path) === own2 ? [root] : [])).flat());
  const all = ours.size ? found.map((root) => ours.has(root) ? { ...root, isOn: true, isSure: true } : root) : [
    ...found.filter(({ name }) => name !== OWN3),
    { path: host2.plugin, name: OWN3, manifest: await jsonIn(join2(host2.plugin, MANIFEST)), told: [], rank: 0, isOn: true, isSure: true }
  ];
  const off = new Set(all.filter(({ rank: rank2, isOn }) => !rank2 && isOn === false).map(({ name }) => name));
  const now = all.map((root) => root.rank > 0 && off.has(root.name) ? { ...root, isOn: false } : root);
  const on = new Set(now.filter(({ isOn }) => isOn).map(({ name }) => name));
  const least = /* @__PURE__ */ new Map();
  for (const { name, rank: rank2, isOn, isSure } of now) if (isOn && isSure) least.set(name, Math.min(rank2, least.get(name) ?? rank2));
  return now.filter(({ name, rank: rank2, isOn }) => isOn ? (least.get(name) ?? rank2) >= rank2 : !on.has(name));
}
function partsOf({ path: root, manifest, told: told2 }, kind) {
  const listed5 = [manifest, ...told2].map((one) => one[kind]).flatMap((value) => isDict(value) ? Object.entries(value).map(([name, one]) => ({ ...isDict(one) ? one : { source: one }, name })) : [value].flat().map((source) => ({ source })));
  const isMarket = told2.some(({ skills, source, relativeSource }) => skills !== void 0 && /^\.\/?$/.test(String(source ?? relativeSource)));
  const usual = kind === "skills" || manifest[kind] === void 0 ? [{ path: join2(root, kind), isUsual: true, isUnsure: kind === "skills" && isMarket }] : [];
  return [...usual, ...listed5.flatMap(({ source, name, content, model }) => {
    const own2 = typeof name === "string" ? { name, model } : {};
    if (typeof content === "string") return [{ ...own2, path: join2(root, MANIFEST), text: content }];
    const path = isPath(source) && !(sep === "/" && source.includes("\\")) ? resolve3(join2(root, source)) : "";
    return isWithin(root, path) ? [{ ...own2, path }] : [];
  })];
}

// classic/agents.ts
var MOST = 5e3;
var AT_ONCE2 = 100;
var builtIn = ({ env }) => truthy(env.CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS) && env.CLAUDE_CODE_ENTRYPOINT?.startsWith("sdk") ? [] : truthy(env.CLAUDE_CODE_DISABLE_EXPLORE_PLAN_AGENTS) ? BUILT_IN.filter((name) => name !== "Explore" && name !== "Plan") : BUILT_IN;
var isRare = (agent, { env }) => agent === "web-fetch" || agent === "claude-code-guide" && env.CLAUDE_CODE_ENTRYPOINT !== "cli";
var OFFER = { source: "plugin", description: null };
var isInModules = (path) => /[\\/]node_modules[^\w-]*[\\/]/i.test(path);
async function eachOf(files, spend, read3) {
  const all = [];
  for (const file of files) {
    await turn();
    spend(0);
    all.push(read3(file));
  }
  return all;
}
async function headOf(path, most = Infinity) {
  const file = await open(path).catch(() => null);
  if (!file) return null;
  try {
    if (most < Infinity && (await file.stat()).size > most) return null;
    const { buffer, bytesRead } = await file.read(Buffer.alloc(HEAD2), 0, HEAD2, 0);
    return buffer.toString("utf8", 0, bytesRead).replaceAll("\r\n", "\n");
  } catch {
    return null;
  } finally {
    await file.close();
  }
}
var isMarkdown = (name) => name.endsWith(".md");
async function filesIn(folder, again, hasModules = false, spend = () => {
}, fits = isMarkdown) {
  if (folder.endsWith(".md") && (await stat3(folder).catch(() => null))?.isFile()) return [folder];
  const [found, folders, seen2] = [[], [folder], /* @__PURE__ */ new Set()];
  let count2 = 0;
  for (const at of folders) {
    const own2 = await realpath2(at).catch(() => at);
    if (seen2.has(own2)) {
      again?.();
      continue;
    }
    seen2.add(own2);
    const entries2 = await readdir3(at, { withFileTypes: true }).catch(() => []);
    count2 += entries2.length;
    if (count2 > MOST) return null;
    for (const entry of entries2) {
      spend(0);
      const path = join3(at, entry.name);
      const kind = entry.isSymbolicLink() ? await stat3(path).catch(() => null) : entry;
      if (kind?.isDirectory() && (hasModules || entry.name !== "node_modules")) folders.push(path);
      if (kind?.isFile() && fits(entry.name)) found.push(path);
    }
  }
  return found;
}
async function agentsIn(folder, hasModules, spend) {
  const paths = await filesIn(folder, void 0, hasModules, spend);
  if (!paths) return null;
  const all = [];
  for (let n = 0; n < paths.length; n += AT_ONCE2) {
    const texts = await Promise.all(paths.slice(n, n + AT_ONCE2).map(async (path) => {
      const [text2, aside] = [await headOf(path, LARGEST), isInModules(path.slice(folder.length))];
      return { path, isAside: aside, text: aside ? text2?.replace(/^(?:model|effort):.*$/gm, "") ?? null : text2 };
    }));
    all.push(...(await eachOf(texts, spend, ({ path, text: text2, isAside }) => text2 === null ? [] : [{ path, text: text2, isAside, name: nameIn(text2, text2.length < HEAD2 / 2) }])).flat());
  }
  return all;
}
function isNamed({ path, text: text2 }, leaf) {
  const stem = basename3(path, ".md");
  const own2 = leafIn(text2, stem);
  return own2 !== void 0 ? own2 === leaf : stem === leaf || defines(text2, leaf) !== false ? void 0 : false;
}
function meant(names, written2) {
  if (names.includes(written2)) return written2;
  const alike2 = [...new Set(names)].filter((name) => loose(name) === loose(written2));
  return alike2.length === 1 ? alike2[0] : written2;
}
var MORE = "";
var ifSpent = (given2) => (error) => {
  if (error instanceof Spent) return given2;
  throw error;
};
function once(find) {
  let found;
  return () => found ??= find();
}
function finder(host2, place, settings = { policy: {} }) {
  const spend = lazy(() => budgetOf(host2));
  const read3 = /* @__PURE__ */ new Map();
  const textsIn2 = (folder, hasModules = false) => {
    const key = `${hasModules} ${folder}`;
    if (!read3.has(key)) read3.set(key, folder === MORE ? Promise.resolve(null) : agentsIn(folder, hasModules, spend()));
    return read3.get(key);
  };
  const roots = once(() => rootsOf(host2, place, settings, spend()));
  const rootsBy = async (plugin) => (await roots()).filter(({ name }) => name === plugin);
  const inPlugin = async (root) => (await each(partsOf(root, "agents").filter(({ path, isUsual }) => isUsual || path.endsWith(".md")), spend(), async ({ path: top }) => {
    const files = await textsIn2(top) ?? [];
    const areInside = await Promise.all(files.map(({ path }) => isInside2(root.path, path)));
    return files.filter((_, n) => areInside[n]).map((file) => ({ ...file, below: relative(top, file.path).split(/[\\/]/).slice(0, -1) }));
  })).flat();
  const inPlugins = async (plugin) => (await Promise.all((await rootsBy(plugin)).map(inPlugin))).flat();
  const heldBy = async (agent, by) => {
    const [plugin, ...rest] = agent.split(":");
    const [leaf, named5] = [rest.pop(), await rootsBy(plugin)];
    const own2 = named5.find(({ path }) => path === by);
    const roots2 = own2 ? named5.filter((root) => root === own2 || !(own2.rank || root.rank)) : named5;
    const held2 = await Promise.all(roots2.map(async (root) => (await inPlugin(root)).filter((file) => !file.isAside && file.below.join(":") === rest.join(":") && isNamed(file, leaf) !== false)));
    const isSure = roots2.every((root) => root === own2 || root.isOn && root.isSure);
    const isShown = held2.every((files) => files.length) || isSure && !roots2.some(({ rank: rank2 }) => rank2);
    if (!isShown || held2.flat().some((file) => isNamed(file, leaf) === void 0)) return unseen(agent);
    return { ...definitionOf(agent, OFFER, held2.flat()), isMaybe: !isSure };
  };
  const lock = once(() => lockOf(place, settings, "agents"));
  const folders = once(async () => {
    const [own2, at] = [join3(place.config, "agents"), (folder) => join3(folder, ".claude/agents")];
    return [[at(host2.managed), "policySettings"], ...await lock() ? [] : [
      ...[...place.up, ...await mainFor(place, "agents")].map(at).filter((folder) => folder !== own2).map((folder) => [folder, "projectSettings"]),
      ...[...place.added.map(at), ...place.hasMore ? [MORE] : []].map((folder) => [folder, null]),
      [own2, "userSettings"]
    ]];
  });
  const names = async () => {
    const texts = await Promise.all((await folders()).map(([folder]) => textsIn2(folder)));
    return texts.flatMap((found) => (found ?? []).flatMap(({ name }) => name ?? []));
  };
  const forked2 = once(async () => {
    const isShut3 = await lock() === void 0;
    const found = (await Promise.all((await folders()).map(async ([folder, source]) => {
      const like = (await textsIn2(folder))?.filter(({ name }) => name === void 0 || name && loose(name) === "fork");
      const mayGo = !source || isShut3 && source !== "policySettings";
      if (!like) return [void 0];
      return eachOf(like, spend(), ({ name, text: text2, isAside }) => {
        const is = defines(text2, name ?? "fork", true);
        return is && (mayGo || isAside) ? void 0 : is;
      });
    }))).flat();
    return found.includes(true) || (found.includes(void 0) ? void 0 : false);
  });
  const define = async (agent, by) => {
    const isStarted = by !== void 0;
    const [maybe, held2] = [[], { from: "" }];
    const made = (files) => definitionOf(agent, { source: held2.from, description: null }, files);
    if (agent.includes(":")) return isStarted ? heldBy(agent, by) : definitionOf(agent, OFFER, await inPlugins(agent.split(":")[0]));
    for (const [folder, source] of await folders()) {
      const texts = await textsIn2(folder, isStarted);
      const near = texts?.filter(({ name }) => name === agent || name === void 0) ?? [];
      const isOwn2 = await eachOf(near, spend(), ({ text: text2, isAside }) => defines(text2, agent, !isAside));
      const all = near.filter((_, n) => isOwn2[n] !== false);
      const fits = all.some((file) => !file.isAside) ? all.filter((file) => !file.isAside) : all;
      if (texts && !fits.length) continue;
      if (!source || isStarted && source !== "policySettings" && await lock() === void 0) return unseen(agent);
      const isSure = !isOwn2.includes(void 0);
      if (held2.from !== "projectSettings") held2.from = source;
      if (!texts || isStarted && !isSure) return made([]);
      maybe.push(...fits);
      if (isSure) return made(maybe);
    }
    if (maybe.length) return made(maybe);
    const isBuiltIn = builtIn(host2).includes(agent);
    if (!(isBuiltIn && COMMON.includes(agent)) && (await names()).some((name) => loose(name) === loose(agent))) return unseen(agent);
    if (agent === "fork") return null;
    const found = definitionOf(agent, { source: isBuiltIn ? "built-in" : "flagSettings", description: null }, []);
    return isStarted && isRare(agent, host2) ? { ...found, isMaybe: true } : found;
  };
  const named4 = async (written2) => {
    const [first, ...rest] = written2.normalize("NFKC").split(":");
    if (!rest.length) return loose(written2) === "fork" && !await forked2() ? "fork" : meant([...await names(), ...builtIn(host2)], written2);
    const plugin = meant((await roots()).map(({ name }) => name), first);
    const leaves = (await inPlugins(plugin)).map(({ path, name }) => name ?? basename3(path, ".md"));
    return [plugin, ...rest.slice(0, -1), meant(leaves, rest.at(-1))].join(":");
  };
  const defined = async (agent, by) => {
    const isSure = agent !== "fork" || by !== void 0 || await forked2();
    return isSure ? define(agent, by) : await forked2() === false ? null : { ...await define(agent) ?? unseen(agent), unread: true };
  };
  return {
    nameOf: (written2) => named4(written2).catch(ifSpent(written2)),
    // One of no plugin may be the project's.
    define: (agent, by) => defined(agent, by).catch(ifSpent(unseen(agent, agent.includes(":") && by === void 0 ? "plugin" : void 0)))
  };
}

// classic/store.ts
import { closeSync, openSync, statSync, unlinkSync } from "node:fs";
import { mkdir, open as open2, readdir as readdir4, readFile as readFile2, rename, stat as stat4, unlink, writeFile } from "node:fs/promises";
import { dirname as dirname3, join as join4 } from "node:path";
import { setTimeout as sleep2 } from "node:timers/promises";
var WAIT = 1500;
var STALE = 1e3;
var PAUSE2 = 8;
var HELD2 = 500;
var KEPT3 = 100;
var NEWEST = 20;
var DAYS = 14;
var DAY2 = 864e5;
var OPUSPLAN = "opusplan";
var text = (value) => typeof value === "string" && value ? value : null;
function sessionIn(raw) {
  const found = isDict(raw) ? raw : {};
  const turn2 = isDict(found.turn) && isPlain(found.turn.prompt) ? { prompt: found.turn.prompt, effort: text(found.turn.effort) } : null;
  const { line, by, files } = isDict(found.shell) ? found.shell : {};
  const shell = typeof line === "string" && [by, files].every((all) => Array.isArray(all) && all.every((one) => typeof one === "string")) ? { line, by, files } : null;
  const { at, rule } = isDict(found.stood) ? found.stood : {};
  const stood = isPlain(at) ? { at, ...rule === null || isPlain(rule) ? { rule } : {} } : null;
  const brought = (Array.isArray(found.brought) ? found.brought : []).filter((one) => typeof one === "string");
  return { book: bookIn(found.book), isOpen: found.isOpen === true, isHookTold: found.isHookTold === true, model: text(found.model), other: text(found.other), effort: text(found.effort), isResumed: found.isResumed === true, turn: turn2, forks: found.forks === true, sent: dicts(found.sent), ends: dicts(found.ends), mates: dicts(found.mates), shell, stood, process: text(found.process), brought };
}
var sharedIn = (raw) => ({ marks: dicts(isDict(raw) ? raw.marks : null), told: isDict(raw) && Number.isFinite(raw.told) ? raw.told : 0 });
var kept = (table, key, value) => newest(table, key, value, KEPT3);
var codeOf = (error) => error.code;
var isHeld = (error) => ["EPERM", "EBUSY", ...process.platform === "win32" ? ["EACCES"] : []].includes(String(codeOf(error)));
async function patiently(task, until = Date.now() + HELD2) {
  for (; ; ) {
    try {
      return await task();
    } catch (error) {
      if (!isHeld(error) || Date.now() >= until) throw error;
    }
    await sleep2(PAUSE2);
  }
}
async function read(path, until) {
  try {
    return JSON.parse(await patiently(() => readFile2(path, "utf8"), until));
  } catch (error) {
    if (isHeld(error)) throw error;
    return void 0;
  }
}
var readOr = (path) => read(path).catch(() => void 0);
function statOf(path) {
  try {
    return statSync(path, { throwIfNoEntry: false });
  } catch {
    return void 0;
  }
}
function remove(path) {
  try {
    unlinkSync(path);
  } catch {
  }
}
function isLeft(path) {
  const found = statOf(path);
  return !!found && Math.abs(Date.now() - found.mtimeMs) > STALE;
}
function free(lock) {
  const turn2 = `${lock}.old`;
  try {
    closeSync(openSync(turn2, "wx"));
  } catch {
    if (isLeft(turn2)) remove(turn2);
    return;
  }
  if (isLeft(lock)) remove(lock);
  remove(turn2);
}
async function taken(lock) {
  const until = Date.now() + WAIT;
  let refused2 = Infinity;
  while (Date.now() < until) {
    const made = await open2(lock, "wx").then(async (file) => file.stat().finally(() => file.close()), (error) => ({ error }));
    if (!("error" in made)) return made;
    const isThere2 = codeOf(made.error) === "EEXIST";
    refused2 = isThere2 ? Infinity : Math.min(refused2, Date.now());
    if (!isThere2 && (!isHeld(made.error) || Date.now() - refused2 >= HELD2)) return null;
    if (isThere2 && isLeft(lock)) free(lock);
    await sleep2(PAUSE2);
  }
  return null;
}
async function alone(path, task) {
  const lock = `${path}.lock`;
  const own2 = await taken(lock);
  try {
    return await task();
  } finally {
    await patiently(async () => {
      const now = statSync(lock, { throwIfNoEntry: false });
      if (own2 && now?.ino === own2.ino && now.mtimeMs === own2.mtimeMs) unlinkSync(lock);
    }).catch(() => {
    });
  }
}
async function update(path, shape, change) {
  await mkdir(dirname3(path), { recursive: true, mode: 448 }).catch(() => {
  });
  return alone(path, async () => {
    const until = Date.now() + HELD2;
    const { raw, isRead: isRead2 } = await read(path, until).then((raw2) => ({ raw: raw2, isRead: true }), () => ({ raw: void 0, isRead: false }));
    const was = shape(raw);
    const now = change(was);
    if (now === was || !isRead2) return { now, isKept: isRead2 };
    const part = `${path}.${process.pid}.tmp`;
    const isKept = await writeFile(part, JSON.stringify(now), { mode: 384 }).then(() => patiently(() => rename(part, path), until)).then(() => true, () => unlink(part).then(() => false, () => false));
    return { now, isKept };
  });
}
async function filesIn2(folder) {
  const names = await readdir4(folder).catch(() => []);
  const all = await Promise.all(names.map((name) => join4(folder, name)).map(async (path) => ({ path, at: await stat4(path).then(({ mtimeMs }) => mtimeMs, () => NaN) })));
  return all.filter(({ at }) => !Number.isNaN(at));
}
var Store = class {
  folder;
  session;
  shared;
  isKept = true;
  // whether every change so far could be written
  last = /* @__PURE__ */ new Map();
  // a hook's changes of a file go one after another: hundreds at once would wait for its lock too long
  constructor(data, sessionId) {
    this.folder = join4(data, "sessions");
    this.session = typeof sessionId === "string" && /^[\w-]{1,100}$/.test(sessionId) ? join4(this.folder, `${sessionId}.json`) : null;
    this.shared = join4(data, "health.json");
  }
  async load() {
    return sessionIn(this.session ? await readOr(this.session) : null);
  }
  async loadShared() {
    return sharedIn(await readOr(this.shared));
  }
  async edit(change) {
    return this.session ? this.change(this.session, sessionIn, change) : change(sessionIn(null));
  }
  async editShared(change) {
    return this.change(this.shared, sharedIn, change);
  }
  async change(path, shape, change) {
    const turn2 = (this.last.get(path) ?? Promise.resolve()).then(() => update(path, shape, change));
    this.last.set(path, turn2.catch(() => {
    }));
    const { now, isKept } = await turn2;
    this.isKept &&= isKept;
    return now;
  }
  /** Drops the files of sessions long over, and what a stopped hook left. */
  async sweep(now) {
    const beside2 = (await filesIn2(dirname3(this.shared))).filter(({ path }) => path.startsWith(`${this.shared}.`));
    await Promise.all([...await filesIn2(this.folder), ...beside2].map(async ({ path, at }) => {
      if (now - at > (path.endsWith(".json") ? DAYS * DAY2 : DAY2)) await unlink(path).catch(() => {
      });
    }));
  }
  /** The record of the session that ran last in the Claude Code this one starts in. */
  async before(process2) {
    const paths = (await filesIn2(this.folder)).filter(({ path }) => path.endsWith(".json") && path !== this.session).sort((a, b) => b.at - a.at).slice(0, NEWEST).map(({ path }) => path);
    return (await Promise.all(paths.map(async (path) => sessionIn(await readOr(path))))).find((one) => one.process === process2) ?? null;
  }
};

// classic/scene.ts
async function hookOf(host2, input, now, tell3 = () => {
}) {
  const text2 = (value) => typeof value === "string" && value ? value : null;
  const place = await placeOf(host2, host2.env.CLAUDE_PROJECT_DIR || process.cwd());
  const level = isDict(input.effort) ? input.effort.level : host2.env.CLAUDE_EFFORT;
  return {
    host: host2,
    input,
    place,
    now,
    store: new Store(host2.env.CLAUDE_PLUGIN_DATA || join5(place.plugins, "data/model-router"), input.session_id),
    agentId: text2(input.agent_id),
    model: text2(input.model),
    effort: isEffort(level) ? level : null,
    tell: tell3
  };
}
async function look({ host: host2, store, place, now, agentId, model }, isSure = false) {
  const [machine, session, shared] = await Promise.all([readMachine(host2, place), store.load(), store.loadShared()]);
  const server = serverOf(machine);
  const marks = settled2(marksAt(shared.marks, server), now);
  const last = isSure ? session.isResumed ? null : session.model : session.isResumed && session.other || (session.model ?? session.other);
  const sessionModel = agentId ? last : model ?? last;
  const world = worldOf({ ...machine, marks, now, switched: session.book.switched, sessionModel });
  const from = { ...world.from({ parent: agentId ? model : sessionModel, nested: !!agentId, sessionModel }), isAliasOnly: true };
  return { machine, world, setup: new Setup(from), session, server, marks, ...finder(host2, place, machine.settings) };
}
async function lookOwn(hook) {
  const found = await look(hook);
  const { input: { transcript_path, prompt_id }, agentId, model } = hook;
  const { setup: { input }, session: { model: own2, isResumed } } = found;
  if (agentId || !model || !own2 || isResumed || model === own2 || input.options.cap) return found;
  const cause = await causeOf(transcript_path, prompt_id);
  return cause ? { ...found, setup: new Setup({ ...input, sessionModel: cause.own ?? own2 }) } : found;
}
var withMarks = ({ setup }, marks, now) => new Setup({ ...setup.input, health: healthOf(marks, now) });
function aroundOf({ input, agentId, model, effort }, { world, session }) {
  const turn2 = session.turn?.prompt === input.prompt_id ? session.turn : null;
  return {
    // What the main conversation last ran at can be from before a skill set this turn's.
    sessionEffort: agentId ? turn2?.effort ?? session.effort : effort ?? session.effort,
    spawnerEffort: agentId ? effort : null,
    turnEffort: turn2?.effort ?? null,
    // No hook tells whether somebody chose the effort of a subagent that calls, so `spawnerEffort` counts as chosen but for a redo.
    isUnchosen: !!effort && !turn2,
    isGuessed: !model && session.isResumed,
    asked: session.book.asked,
    ...world.around
  };
}
var under2 = ({ input }, model) => new Setup({ ...input, parent: model, sessionModel: model });
var seen = ({ input, agentId, model, effort }, session) => {
  if (agentId) return session;
  const isOwn2 = !model || model === session.model;
  const isTurns = session.turn?.prompt === input.prompt_id || !isOwn2 && session.model !== null;
  const [other, now] = [!model ? session.other : isOwn2 ? null : model, isTurns ? session.effort : effort ?? session.effort];
  return other === session.other && now === session.effort ? session : { ...session, other, effort: now };
};
async function ownAfter({ input, model }, { model: own2, isResumed }) {
  if (!model || model === own2 && !isResumed) return {};
  const cause = await causeOf(input.transcript_path, input.prompt_id);
  if (cause && !cause.own) return { other: null };
  return { model: cause?.own ?? model, other: cause === void 0 ? own2 : null, isResumed: false };
}

// classic/runs.ts
var READS2 = /^(?:\s*$|\s*(?:cat|head|tail|ls|pwd|wc|grep|rg|git\s+(?:status|diff|log|show))\b[^>;&|`$]*$)/;
var MOST2 = 200;
var LOOKED = 2e4;
var SIBLINGS = 20;
var FOLDERS = 1e3;
var LINE3 = 4e3;
var SLACK = 20;
var LONGEST = 12e4;
function mateType({ mates, sent }, agentId, name) {
  if (!agentId?.startsWith(`a${name}-`)) return null;
  const call = Object.values(sent).reverse().find(({ given: given2 }) => given2.name === name || name.replace(/-\d+$/, "") === given2.name);
  return mates[agentId]?.type ?? (call ? agentOf(call.given) : null);
}
var atWork = (was, agentId, type, isWorking) => type === null ? was : { ...was, mates: kept(was.mates, agentId, { type, isWorking }) };
var callsOf = ({ sent, book }, agentId, name) => Object.entries(sent).filter(([id, one]) => one.agentId ? one.agentId === agentId : agentOf(one.given) === name && (name === "fork" || Object.hasOwn(book.runs.out, id)));
async function isCalled({ input, agentId }, session, name) {
  const calls = callsOf(session, agentId, name).map(([id]) => id);
  const failed2 = calls.length ? failedIn(await logOf(input.transcript_path, 0, TAIL)) : [];
  return calls.some((id) => !failed2.includes(id));
}
async function isTold({ store, input, agentId }, session, name) {
  const waits = (was) => callsOf(was, agentId, name).filter(([, one]) => one.agentId || !one.takenBy || one.takenBy === agentId);
  if (!waits(session).some(([, one]) => one.isTold)) return false;
  const failed2 = failedIn(await logOf(input.transcript_path, 0, TAIL));
  let all = false;
  await store.edit((was) => {
    const left = waits(was).filter(([id]) => !failed2.includes(id));
    const taken2 = left.find(([, one]) => one.isTold);
    all = !!taken2 && left.every(([, one]) => one.isTold);
    return taken2 ? { ...was, sent: { ...was.sent, [taken2[0]]: { ...taken2[1], takenBy: agentId } } } : was;
  });
  return all;
}
async function agentStarts(hook) {
  const { store, agentId } = hook;
  const { world: { options: { mode, verifyGate } }, session } = await look(hook);
  const name = String(hook.input.agent_type ?? "");
  const type = mateType(session, agentId, name);
  if (agentId && type !== null) await store.edit((was) => atWork(was, agentId, type, true));
  const isContinued = !!agentId && !!session.ends[agentId];
  const about = isContinued && type === null ? await aboutAgent(agentsIn2(hook), agentId) : null;
  if (about && agentId) await store.edit((was) => ({ ...was, book: { ...was.book, runs: started(was.book.runs, agentId, { task: taskOf(name, { description: about.description }) }) } }));
  const isSkills = session.forks && type === null && !isContinued && !await isCalled(hook, session, name);
  if (isSkills) await store.edit((was) => ({ ...was, forks: false, book: { ...was.book, runs: started(was.book.runs, agentId, { task: null }) } }));
  if (mode !== "auto" || name === "fork" || isContinued) return null;
  const note = isSkills ? skillsNote(name) : startNote(type ?? name, verifyGate, await isTold(hook, session, type ?? name));
  return note ? { said: [note] } : null;
}
var fileOf = ({ input }) => {
  const path = input.file_path ?? input.notebook_path;
  return typeof path === "string" ? path : null;
};
var editsIn = (steps) => steps.filter((step2) => EDITS.includes(step2.tool) && !step2.isError && fileOf(step2));
async function real2(path) {
  const [own2, folder] = [resolve4(path), dirname4(resolve4(path))];
  return slashed(await realpath3(own2).catch(async () => folder === own2 ? own2 : join6(await real2(folder), basename4(own2))));
}
async function project({ host: host2, input, place, agentId }) {
  const copyOf = async ({ near, main: main2 }) => Promise.all([near.at(-1), main2 ?? near.at(-1)].map(real2));
  const [top, main] = await copyOf(place);
  const [other, otherMain] = agentId && typeof input.cwd === "string" ? await copyOf(await projectOf(host2, input.cwd)) : [top, main];
  const isApart = isSame3(otherMain, main) && !isSame3(other, top);
  const own2 = isApart ? other : top;
  const root = under(own2, top) === null ? own2 : top;
  return { root, own: own2, isApart, within: async (path) => under(await real2(pathIn(root, path)), root) || null };
}
async function writesIn(log, within2) {
  const found = await Promise.all(editsIn(log.steps).map(async (step2) => ({ path: await within2(fileOf(step2)), at: step2.end })));
  return found.filter((one) => one.path !== null && !isMemory(one.path));
}
async function checksIn({ host: host2, input }, { steps }, root, writes, work, left = {}) {
  const [found, changed, folders] = [[], new Set(unsettled(work).map((path) => joined(root, path))), /* @__PURE__ */ new Map()];
  const [away, passed] = [new Map(Object.entries(left)), []];
  const inOrder2 = [...writes].sort((a, b) => a.at - b.at);
  let next = 0;
  for (const step2 of [...steps].sort((a, b) => a.at - b.at)) {
    const { tool, input: { command }, cwd, output, at } = step2;
    for (const [id, { check, at: started2, ran: ran3 }] of LOOKS.includes(tool) ? away : []) {
      if (!sawPass(check, id, String(fileOf(step2) ?? command), output)) continue;
      away.delete(id);
      if (ran3) ran3.isPassed = true;
      else passed.push(started2);
    }
    if (!SHELLS.includes(tool) || typeof command !== "string") continue;
    for (; next < inOrder2.length && inOrder2[next].at <= at; next++) changed.add(joined(root, inOrder2[next].path));
    const folder = cwd || String(input.cwd ?? root);
    if (!folders.has(folder)) folders.set(folder, await real2(folder));
    const where = { cwd: folders.get(folder), root, home: slashed(host2.home), changed };
    const verdict = verdictOn(command, step2, where);
    if (!verdict) continue;
    const ran2 = { ...step2, ...verdict };
    found.push(ran2);
    if (ran2.away) away.set(ran2.away, { check: ran2.check, at, ran: ran2 });
    if (ran2.isPassed) changed.clear();
  }
  return { found, passed, away };
}
var PLACES = /^GIT_(?:DIR|WORK_TREE|COMMON_DIR|CEILING_DIRECTORIES|DISCOVERY_ACROSS_FILESYSTEM|CONFIG_\w+)$/i;
var forGit = () => ({
  ...Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^GIT_/i.test(name) || PLACES.test(name))),
  GIT_OPTIONAL_LOCKS: "0",
  GIT_NO_LAZY_FETCH: "1",
  GIT_ALLOW_PROTOCOL: "",
  NOTHING: ""
});
var listed4 = async ({ until = Infinity }, at, ...args) => {
  const { error, out } = await endOf2("git", ["-C", at, ...args, "-z"], { timeout: Math.max(1, Math.floor(Math.min(4e3, until - performance.now()))), env: forGit() });
  return error ? null : out.split("\0").filter(Boolean);
};
async function changedIn(host2, own2, since) {
  const settings = await listed4(host2, own2, "config", "--list", "--name-only");
  if (!settings) return [];
  const [rows, commits] = await Promise.all([
    listed4(host2, own2, ...noPrograms(settings), "status", "--porcelain=v1", "--untracked-files=all", "--no-renames", "--ignore-submodules=dirty"),
    listed4(host2, own2, "log", `--max-age=${Math.floor(since / 1e3)}`, "--no-show-signature", "--name-only", "--no-renames", "--format=")
  ]);
  const open3 = (rows ?? []).filter((row) => !row.slice(0, 2).includes("D") && isWork(row.slice(3), row.startsWith("??"))).map((row) => row.slice(3));
  return [.../* @__PURE__ */ new Set([...open3, ...(commits ?? []).filter((path) => isWork(path, false))])].sort((a, b) => Number(isCode(b)) - Number(isCode(a)));
}
async function filesIn3(folder, fits) {
  const [found, folders] = [[], [folder]];
  for (const at of folders) for (const entry of await readdir5(at, { withFileTypes: true }).catch(() => [])) {
    if (fits(entry.name)) found.push(join6(at, entry.name));
    else if (entry.isDirectory() && folders.length < FOLDERS) folders.push(join6(at, entry.name));
  }
  return found;
}
async function besides({ input }, since) {
  const own2 = String(input.agent_transcript_path);
  const folder = /^(.*[\\/]subagents)[\\/]/.exec(own2)?.[1] ?? dirname4(own2);
  const others = (await filesIn3(folder, (name) => name.endsWith(".jsonl"))).filter((path) => path !== own2);
  const live = await Promise.all(others.map(async (path) => ({ path, at: await stat5(path).then(({ mtimeMs }) => mtimeMs, () => 0) })));
  const paths = live.filter(({ at }) => at >= since).sort((a, b) => b.at - a.at).slice(0, SIBLINGS).map(({ path }) => path);
  const calls = (await Promise.all([input.transcript_path, ...paths].map((path) => logOf(path, since, TAIL)))).map(({ steps, underWay }) => [...steps, ...underWay]);
  return { edits: calls.flatMap(editsIn), commands: changers(calls[0]) };
}
var changers = (steps) => steps.filter(({ tool, input: { command } }) => SHELLS.includes(tool) && !String(command).split("\n").every((row) => READS2.test(row)));
var isDuring = ({ at }, step2) => at >= step2.at - SLACK && at <= step2.end + SLACK;
var named3 = /* @__PURE__ */ new WeakMap();
function isNamed2(step2, path) {
  const names = named3.get(step2) ?? namedIn(String(step2.input.command));
  named3.set(step2, names);
  return names(path);
}
var isBefore = (file, step2) => isDuring(file, step2) && isNamed2(step2, file.path);
async function byItsShell(hook, log, { root, own: own2, isApart, within: within2 }) {
  const ran2 = changers([...log.steps, ...log.underWay]);
  if (!ran2.length) return [];
  const files = await Promise.all((await changedIn(hook.host, own2, log.startedAt)).slice(0, LOOKED).map(async (path) => ({ path: under(joined(own2, path), root), at: await stat5(join6(own2, path)).then(({ mtimeMs }) => mtimeMs, () => 0) })));
  const inside = files.filter((file) => file.at >= log.startedAt - SLACK && ran2.some((step2) => isDuring(file, step2))).slice(0, MOST2);
  if (!inside.length) return [];
  const { edits, commands } = await besides(hook, log.startedAt);
  const byTools = await Promise.all([...editsIn(log.steps), ...edits].map(async (step2) => ({ step: step2, path: await within2(fileOf(step2)) })));
  return inside.filter((file) => !byTools.some(({ step: step2, path }) => path === file.path && isDuring(file, step2)) && (isApart || !commands.some((step2) => isDuring(file, step2) && isNamed2(step2, file.path))));
}
var agentsIn2 = ({ input }) => join6(String(input.transcript_path ?? "").replace(/\.jsonl$/, ""), "subagents");
async function aboutAgent(folder, agentId) {
  const found = await readFile3(join6(folder, `agent-${agentId}.meta.json`), "utf8").then(JSON.parse).catch(() => null);
  return isDict(found) ? found : null;
}
var ownFiles = (folder, agentId) => late(async () => {
  const [one] = await filesIn3(folder, (name) => name === `agent-${agentId}.meta.json` || name === `agent-${agentId}.jsonl`);
  return one ? { path: join6(dirname4(one), `agent-${agentId}.jsonl`), about: await aboutAgent(dirname4(one), agentId) } : { about: null };
}, ({ about }) => !!about);
async function keptIn(folder) {
  const ids = (await readdir5(folder).catch(() => [])).flatMap((name) => /^agent-([\w-]+)\.meta\.json$/.exec(name)?.[1] ?? []);
  const all = await Promise.all(ids.map(async (id) => ({ id, about: await aboutAgent(folder, id) })));
  return all.filter((one) => !!one.about);
}
var startedBy = async (folder, call) => (await keptIn(folder)).find(({ about }) => about.toolUseId === call)?.id ?? null;
async function wholeLog(path, since, calls = Infinity) {
  return late(() => logOf(path, since), (log) => {
    const isTold2 = !!since && !log.startedAt;
    return log.isOver || isTold2 || log.steps.length >= calls && !log.underWay.length;
  });
}
var sentBy = ({ sent, ends: ends2 }, agentId, call) => (typeof call === "string" ? sent[call] : void 0) ?? Object.values(sent).find((one) => one.agentId === agentId) ?? ends2[agentId]?.sent;
var outsideOf = ({ setup, world, session }, model) => toldOutside(under2(setup, setup.input.sessionModel), world, model, session.other);
async function strayOf({ agentId }, found, name, { model, stands }, about) {
  const { setup, world, session, nameOf: nameOf3, define } = found;
  const { reg, input: { options: { cap } } } = setup;
  const where = world.options.mode === "auto" ? stands : null;
  if (!where) return null;
  const sent = sentBy(session, agentId, (await about())?.toolUseId);
  const isLowered = !sent?.cap || reg.stronger(sent.cap, cap);
  if (sent?.asked && sent.asked === (setup.requestedAs(model) ?? model) && !(cap && reg.stronger(sent.asked, cap) && (isLowered || name === "fork"))) return null;
  if (![...reg.data.rules].some(([agent2, { route }]) => route === false && loose(agent2) === loose(name))) return where;
  const agent = await nameOf3(name);
  return leftAlone({ agent, definition: await define(agent) }, reg) ? null : where;
}
var lastAsked = ({ models }) => models.filter((one) => one.isAsked).at(-1)?.name;
var inOrder = (names, on) => [.../* @__PURE__ */ new Set([...names.filter((one) => one !== on), ...on ? [on] : []])];
var ranIn = (setup, { models }) => models.map(({ name, isAsked }) => isAsked ? ranOn2(setup, name) : setup.ranFamily(name) ?? name);
function isOne(setup, name, own2) {
  const newer = /claude-(?:\d{1,2}-)*([a-z]+)/.exec(bare(own2))?.[1];
  return isSame(name, own2, (one) => setup.ranFamily(one) ?? (newer && bare(one).includes(newer) ? newer : null));
}
var startedOn = ({ sent }, agentId) => Object.values(sent).find((one) => one.agentId === agentId)?.ranAs ?? null;
async function onStep(hook) {
  const { agentId, model, input: { agent_type: called } } = hook;
  if (!agentId || !model || !called) return null;
  const found = await look(hook);
  const { session } = found;
  const files = lazy(() => ownFiles(agentsIn2(hook), agentId));
  const name = mateType(session, agentId, String(called)) ?? String(called);
  const where = await strayOf(hook, found, name, { model, stands: outsideOf(found, model) }, async () => (await files()).about);
  const { machine: { lost: [error] }, world: { options: { mode } } } = found;
  if (!where && mode === "auto" && error) throw error;
  if (!where) return null;
  const log = lazy(async () => logOf((await files()).path, session.ends[agentId]?.at ?? 0));
  const { setup, setup: { reg, input: { options: { floor } } } } = found;
  const [now, from] = [ranOn2(setup, model), startedOn(session, agentId)];
  const isUnder3 = reg.has(now) && reg.stronger(floor, now) && typeof (await files()).about?.toolUseId === "string";
  if (isUnder3 && [...from ? [ranOn2(setup, from)] : [], ...ranIn(setup, await log())].every((one) => one === now)) return null;
  const line = stoppedText(name, where);
  hook.tell({ deny: line });
  await agentStops({ ...hook, input: { ...hook.input, agent_transcript_path: (await files()).path, last_assistant_message: void 0 } }, false, { ...await log(), underWay: [] }, line, found);
  return { deny: line };
}
var address = (name) => name.normalize("NFKC").trim().toLowerCase().replace(/\s+/g, "-");
async function reachedBy(folder, to, ends2) {
  const all = await keptIn(folder);
  const byId = all.find(({ id }) => address(id) === address(to));
  if (byId || Object.hasOwn(ends2, to)) return byId ?? { id: to, about: {} };
  const named4 = all.filter(({ about: { name } }) => typeof name === "string" && address(name) === address(to));
  const starts2 = named4.length > 1 ? await Promise.all(named4.map(async ({ id }) => (await logOf(join6(folder, `agent-${id}.jsonl`))).startedAt)) : [];
  return named4[Math.max(0, starts2.indexOf(Math.max(...starts2)))] ?? null;
}
var INHERIT = "inherit";
function wakesOn({ force, subagentModel }, own2) {
  if (!force || own2 === INHERIT) return own2;
  const named4 = subagentModel?.trim();
  return !named4 || named4.toLowerCase() === INHERIT ? INHERIT : named4;
}
function wakesAt(found, on) {
  const { setup, world } = found;
  const { sessionModel, nested } = setup.input;
  if (on === INHERIT) return (nested ? TIERS : [sessionModel]).flatMap((one) => one ? [[one, outsideOf(found, one)]] : []);
  if (typeof on !== "string") return [];
  return [[on, setup.known(on) ? standsOf(under2(setup, sessionModel), world, on).find(Boolean) ?? null : outsideOf(found, on)]];
}
async function neverInside(setup, names, own2, whereOf) {
  const last = names.at(-1);
  if (!last || own2 === INHERIT || typeof own2 === "string" && isOfOne(setup, own2, last)) return null;
  const where = await whereOf(last);
  if (!where) return null;
  const isOutside = await Promise.all(names.map(async (name) => isOne(setup, name, ranOn2(setup, last)) || !!await whereOf(name)));
  return isOutside.every(Boolean) ? where : null;
}
async function namesLogged(folder, { id, about }) {
  const log = await logOf(join6(folder, `agent-${id}.jsonl`));
  return about.finished || log.isOver ? inOrder(log.models.map(({ name }) => name), lastAsked(log)) : [];
}
async function beforeMessage(hook) {
  const given2 = hook.input.tool_input;
  if (!isDict(given2) || typeof given2.to !== "string" || isDict(given2.message)) return null;
  const found = await look(hook);
  const { setup, session, world: { options } } = found;
  if (options.mode !== "auto" || !(options.cap || options.floor)) return null;
  const folder = agentsIn2(hook);
  const one = await reachedBy(folder, given2.to, session.ends);
  if (!one) return null;
  const { id, about } = one;
  const called = String(about.agentType ?? "");
  const name = mateType(session, id, called) ?? called;
  const whereOf = (model, stands = outsideOf(found, model)) => strayOf({ ...hook, agentId: id }, found, name, { model, stands }, async () => about);
  const on = wakesOn(setup.input.options, about.model);
  const wakes = await Promise.all(wakesAt(found, on).map(([model, stands]) => whereOf(model, stands)));
  const outside3 = (names) => neverInside(setup, names, on === INHERIT ? on : about.model, (name2) => whereOf(name2));
  let where = wakes.find(Boolean);
  if (!where) {
    const end = session.ends[id];
    const names = end ? end.names ?? [] : await namesLogged(folder, one);
    where = await outside3(names);
    const from = where && !end ? await resolvedFor(hook.input.transcript_path, id) : null;
    if (from) where = await outside3([from, ...names]);
  }
  return where ? { deny: wakesText(name, where, on === INHERIT && setup.input.nested) } : null;
}
async function endsUntold(hook, { agentId, call, isBack, calls }) {
  const folder = agentsIn2(hook);
  const id = agentId ?? await startedBy(folder, call);
  const about = id && /^[\w-]+$/.test(id) ? await aboutAgent(folder, id) : null;
  if (!id || !about || isBack && !about.finished) return;
  const path = join6(folder, `agent-${id}.jsonl`);
  const log = await wholeLog(path, (await hook.store.load()).ends[id]?.at ?? 0, calls);
  const underWay = log.underWay.map((step2) => ({ ...step2, end: step2.at + (Number(step2.input.timeout) || LONGEST) }));
  const last = [...log.steps, ...underWay].at(-1);
  if (!last) return;
  await agentStops({ ...hook, agentId: id, model: null, effort: null, input: { ...hook.input, agent_type: about.agentType, agent_transcript_path: path, cwd: last.cwd || void 0, last_assistant_message: void 0 } }, isBack, { ...log, underWay });
}
async function hookRan(hook) {
  const { store, model } = hook;
  if (!model) return null;
  const { setup, world: { options, theirs }, machine: { settings } } = await look(hook);
  const named4 = [...(theirs.hooks ?? []).map((one) => one.model), ...hookModels(settings.policy?.hooks)];
  const [line] = hookNotice(setup, "another plugin, a skill, an agent's file or your own settings", [model]);
  if (!line || options.mode !== "auto" || named4.some((one) => setup.reg.family(one) === setup.reg.family(model))) return null;
  let isNew = false;
  await store.edit((was) => {
    isNew = !was.isHookTold;
    return { ...was, isHookTold: true };
  });
  return isNew ? { shown: `Model Router: ${line}` } : null;
}
async function agentStops(hook, isBack = true, found, stopped, looked) {
  const { input, store, now, agentId, model, effort } = hook;
  if (agentId?.startsWith("hook-agent-")) return hookRan(hook);
  if (!agentId || !input.agent_type) return null;
  const seen2 = looked ?? await look(hook);
  const { setup, world: { options }, session } = seen2;
  const { reg } = setup;
  const last = session.ends[agentId];
  const log = found ?? await logOf(input.agent_transcript_path, last?.at ?? 0);
  const isAuto2 = options.mode === "auto";
  const watches = isAuto2 && options.verifyGate;
  const called = String(input.agent_type);
  const type = mateType(session, agentId, called);
  const name = type ?? called;
  const isWritten2 = typeof input.last_assistant_message === "string" && !!input.last_assistant_message.trim();
  const where = await project(hook);
  const { root, own: own2, isApart, within: within2 } = where;
  const edits = watches ? await writesIn(log, within2) : [];
  const changed = watches ? await byItsShell(hook, log, where) : [];
  const { found: checks, passed, away } = watches ? await checksIn(hook, log, root, [...edits, ...changed], session.book.work, last?.away) : { found: [], passed: [], away: /* @__PURE__ */ new Map() };
  const others = changers([...log.steps, ...log.underWay]).filter((step2) => !checks.some(({ at: at2, isAnyway }) => isAnyway && at2 === step2.at));
  const unpassed = checks.filter(({ isAnyway, isPassed }) => isAnyway && !isPassed);
  const shell = changed.filter((file) => others.some((step2) => isDuring(file, step2)) || unpassed.some((step2) => isBefore(file, step2)));
  const settled3 = [...passed, ...checks.filter((check) => settles(check, !!last?.hasChanged || [...edits, ...shell].some((one) => one.at <= check.at))).map(({ at: at2 }) => at2)];
  const open3 = Object.fromEntries([...away].map(([id, { check, at: at2, ran: ran2 }]) => [id, { check, at: Math.max(at2, ...ran2 ? shell.filter((file) => isBefore(file, ran2)).map((file) => file.at) : []) }]).filter(([, one]) => JSON.stringify(one).length <= LINE3));
  const reviewed = isWritten2 && isReviewer(name) && log.steps.some(({ tool, isError }) => LOOKS.includes(tool) && !isError);
  const [copy, latest] = [isApart ? own2 : void 0, Math.max(0, ...settled3)];
  const code = [...edits, ...shell].filter(({ path }) => isCode(path)).map(({ at: at2 }) => isApart && at2 > latest ? now : at2);
  const startedAs2 = startedOn(session, agentId);
  const from = (last?.ran?.isMoved ? null : last?.ran?.model) ?? (startedAs2 && ranOn2(setup, startedAs2));
  const models = ranIn(setup, log);
  const moved = isAuto2 && !stopped ? movedOutside(setup, name, models) ?? (reg.has(from) ? movedOutside(setup, name, [from, ...models]) : null) : null;
  const about = async () => typeof input.agent_transcript_path === "string" ? aboutAgent(dirname4(input.agent_transcript_path), agentId) : null;
  const sent = sentBy(session, agentId, (await about())?.toolUseId);
  const isNew = isAuto2 && !moved && !found && !!model && !last?.isToldMoved && !last?.strayed;
  const strayed = isNew ? await strayOf(hook, seen2, name, { model, stands: outsideOf(seen2, model) }, about) : null;
  const ranOut = strayed && ranText(name, strayed);
  const outside3 = stopped ?? moved;
  const names = inOrder([...last?.names ?? [], ...startedAs2 ? [startedAs2] : [], ...log.models.map(({ name: name2 }) => name2)], model ?? lastAsked(log));
  const isSentOutside = !!sent?.asked && !!outsideOf(seen2, sent.asked);
  const at = log.effort ?? effort;
  const isOneModel = new Set(models).size <= 1;
  const answers2 = log.models.filter((one) => !one.isAsked).map((one) => one.name);
  const by = switched(answers2, (name2) => setup.ranFamily(name2)).length ? void 0 : answers2.at(-1);
  const asked = new Set([...log.models.filter((one) => one.isAsked).map((one) => one.name), ...model ? [model] : []].map((name2) => ranOn2(setup, name2)));
  const isMoved = !isOneModel && !!by && !!setup.ranFamily(by) && asked.size === 1;
  const family = isMoved ? setup.ranFamily(by) : reg.family(model ? ranOn2(setup, model) : models.at(-1));
  const end = {
    at: now,
    ran: family ? { model: family, effort: at, level: reg.rung(family, at), ...isMoved ? { isMoved } : {} } : null,
    answered: isBack && (isOneModel || isMoved),
    ...isWritten2 || found ? {} : { isEmpty: true },
    ...last?.hasChanged || edits.length || shell.length ? { hasChanged: true } : {},
    ...outside3 ? { isToldMoved: true } : {},
    ...stopped ? { stopped } : {},
    ...names.length ? { names } : {},
    ...by ? { by } : {},
    ...ranOut || last?.strayed ? { strayed: ranOut || last.strayed } : {},
    ...isSentOutside ? { sent: { asked: sent.asked, ...sent.cap ? { cap: sent.cap } : {} } } : {},
    ...Object.keys(open3).length ? { away: open3 } : {}
  };
  await store.edit((was) => {
    let work = was.book.work;
    for (const { path, at: at2 } of [...edits, ...changed]) work = wrote(work, path, at2, at2, false);
    for (const at2 of code) work = edited(work, at2, copy);
    for (const started2 of settled3) work = checked(work, started2, copy);
    if (watches && reviewed) work = checked(work, log.startedAt);
    const out = without(was.book.runs, failedIn(log));
    const runs2 = end.ran ? requested(out, agentId, end.ran) : out;
    const waits = was.shell && was.book.lines.includes(was.shell.line) ? was.shell : null;
    const told2 = shellLine(waits, agentId, changed.map(({ path }) => path).sort());
    const lines = told2 ? was.book.lines.filter((line) => line !== waits?.line) : was.book.lines;
    const book = [outside3, ranOut, told2?.line ?? null].reduce(later, { ...was.book, lines, runs: ended(runs2, agentId, now, end.answered), work });
    return { ...atWork(was, agentId, type, false), ends: kept(was.ends, agentId, end), book, shell: told2 ?? was.shell };
  });
  return null;
}
async function ownChecks(hook, book) {
  const { root, within: within2 } = await project(hook);
  const log = await logOf(hook.input.transcript_path, book.work.settled, TAIL);
  return (await checksIn(hook, log, root, await writesIn(log, within2), book.work)).found.map(({ at }) => at);
}

// classic/calls.ts
var agentOf = (toolInput) => String(toolInput.subagent_type || "general-purpose");
async function callOf(hook, found, toolInput) {
  const agent = await found.nameOf(agentOf(toolInput));
  const { agentTeams } = found.world.options;
  const isTeammate = agentTeams && !hook.host.env.CLAUDE_CODE_ENTRYPOINT?.startsWith("sdk") && !hook.agentId && !toolInput.isolation && typeof toolInput.name === "string" && !!toolInput.name.trim();
  return {
    agent,
    toolInput,
    definition: await found.define(agent),
    kind: isTeammate ? "teammate" : "subagent",
    ...aroundOf(hook, found),
    last: lastRun(found.session.book.runs, taskOf(agent, toolInput), hook.now)
  };
}
function rewritten(setup, routed3) {
  const { decision, answer: answer2, facts: { toolInput } } = routed3;
  if (!answer2 || answer2.deny !== void 0) return null;
  const { model, ...rest } = toolInput;
  const next = answer2.dropModel ? rest : decision.action === "rewrite" && decision.model && !runsUnwritten(setup, routed3.facts, decision) ? { ...toolInput, model: decision.model } : { ...toolInput };
  if (answer2.effort) next.effort = answer2.effort;
  return next.model === model && next.effort === toolInput.effort ? null : next;
}
function routed2(setup, call) {
  const found = routeCall(setup, call);
  const held2 = forkHeld({ facts: { ...found.facts, parent: setup.renamed() ?? found.facts.parent }, reg: setup.reg, settings: setup.input.options }, !!setup.input.parent, !!setup.inside().length);
  return held2 ? { ...found, decision: held2, answer: { deny: held2.reason, effort: null }, ends: null, isChanged: true } : found;
}
async function withWord(hook, found) {
  const { agentId, effort, store, input: { prompt_id: prompt, tool_use_id, transcript_path } } = hook;
  if (agentId || typeof prompt !== "string" || found.session.turn?.prompt === prompt || !above(effort, found.world.options.agentEffort)) return found;
  if (await late(() => askedIn(transcript_path, prompt, tool_use_id), (asked) => asked !== void 0) === false) return found;
  return { ...found, session: await store.edit((was) => ({ ...was, turn: { prompt, effort: null } })) };
}
async function beforeAgent(hook) {
  const { input: { tool_input: toolInput, tool_use_id }, store } = hook;
  if (!isDict(toolInput)) return null;
  const plain3 = await lookOwn(hook);
  const { setup, world } = plain3;
  if (world.options.mode !== "auto") return null;
  const found = await withWord(hook, plain3);
  const call = await callOf(hook, found, toolInput);
  const route = routed2(setup, call);
  const { decision, answer: answer2 } = route;
  const updated = rewritten(setup, route);
  const run = runOf(setup, route);
  const id = String(tool_use_id);
  await store.edit((was) => {
    const now = { ...seen(hook, was), book: counted(was.book, route.isChanged, !!decision.escalatedFrom) };
    if (answer2?.deny !== void 0) return now;
    const { name, model, effort } = toolInput;
    const given2 = { subagent_type: call.agent, name, ...model ? { model } : {}, ...effort ? { effort } : {}, ...markedRedo(toolInput) ? { description: "Redo:" } : {} };
    const sent = { ...meantOf(setup, route, (updated ?? toolInput).model), was: decision.was, given: given2, ...world.options.cap ? { cap: world.options.cap } : {}, ...answer2?.note ? { note: answer2.note } : {}, ...hasPrinciple(toolInput.prompt) ? { isTold: true } : {} };
    const runs2 = isFork(call.agent, call.definition) ? now.book.runs : started(now.book.runs, id, { ...run, task: taskOf(call.agent, toolInput) });
    return { ...now, book: { ...now.book, runs: runs2 }, sent: kept(now.sent, id, sent) };
  });
  if (answer2?.deny !== void 0) return { deny: answer2.deny };
  return updated ? { updated } : {};
}
function settle(runs2, call, agentId, end, isBack, now) {
  const { [call]: run, ...out } = runs2.out;
  if (!run) return runs2;
  const next = started({ ...runs2, out }, agentId, run);
  if (!end && !isBack) return next;
  return ended(end?.ran ? requested(next, agentId, end.ran) : next, agentId, end?.at ?? now, end?.answered ?? true);
}
async function neverStarted({ input }, { book, sent }) {
  const calls = isUnwarned(book.work) ? Object.keys(book.runs.out).filter((id) => Object.hasOwn(sent, id)) : [];
  const failed2 = calls.length ? failedIn(await logOf(input.transcript_path, 0, TAIL)) : [];
  return calls.filter((id) => failed2.includes(id));
}
async function judge({ store, now }, { setup, server }, sent, ranAs) {
  const family = setup.ranFamily(ranAs, false);
  if (!sent.asked || !family || setup.isTheirs(sent.asked)) return;
  await store.editShared((shared) => {
    const marks = markedAt(shared.marks, server, (was) => ran(was, sent, ranAs, family, now));
    return marks === shared.marks ? shared : { ...shared, marks };
  });
}
async function offered(hook, found, { asked, version: version2, given: given2 }, toolInput, error) {
  if (!asked || version2 || !isModelError(error)) return [];
  const isTheirs = found.setup.isTheirs(asked);
  const { server } = found;
  const marks = isTheirs ? found.marks : marksAt((await hook.store.editShared((was) => ({ ...was, marks: markedAt(was.marks, server, (marks2) => failed(marks2, asked, error, hook.now)) }))).marks, server);
  const { model: _model, effort: _effort, ...rest } = toolInput;
  const offer = offerAfter(withMarks(found, marks, hook.now), await callOf(hook, found, { ...given2, ...rest }), asked);
  return offer ? [offer] : [];
}
var onRecord = ({ store }, said) => said.filter((line) => store.isKept || line !== BRIEFS);
async function afterAgent(hook) {
  const { input: { tool_input, tool_response, tool_use_id }, store, now, agentId: caller } = hook;
  const result = isDict(tool_response) ? tool_response : {};
  const call = String(tool_use_id);
  const isBack = result.status === "completed";
  if (isBack && typeof result.agentId === "string" && !(result.agentId in (await store.load()).ends)) await endsUntold(hook, { agentId: result.agentId, isBack, calls: Number(result.totalToolUseCount ?? Infinity) });
  const found = await look(hook);
  const { mode, verifyGate } = found.world.options;
  if (mode !== "auto") return null;
  const sent = found.session.sent[call];
  const familyOf = (model) => found.setup.ranFamily(model);
  const used = switched(Array.isArray(result.modelsUsed) ? result.modelsUsed : [], familyOf);
  const { by } = found.session.ends[String(result.agentId)] ?? {};
  const isTakenOver = !!by && used.length > 0 && used.every((one) => isOfOne(found.setup, one, by));
  const models = isTakenOver ? [] : used;
  const outside3 = movedOutside(found.setup, String(result.agentType ?? ""), models);
  const ranAs = isTakenOver ? by : typeof result.resolvedModel === "string" ? result.resolvedModel : void 0;
  const own2 = [...models.length ? [swapped(models)] : [], ...sent?.note ? [sent.note] : []];
  if (sent && ranAs && isBack && !models.length) await judge(hook, found, sent, ranAs);
  const refused2 = isBack && !caller && verifyGate ? await neverStarted(hook, found.session) : [];
  const isMate = result.status === "teammate_spawned";
  const type = isMate ? await found.nameOf(agentOf(isDict(tool_input) ? tool_input : {})) : "";
  let said = [];
  await store.edit((was) => {
    const { [call]: _, ...rest } = was.sent;
    const agentId = typeof result.agentId === "string" ? result.agentId : call;
    const end = was.ends[agentId];
    const ends2 = ranAs && end && !end.names?.includes(ranAs) ? { ...was.ends, [agentId]: { ...end, names: [ranAs, ...end.names ?? []] } } : was.ends;
    const { lines } = was.book;
    const isTold2 = end?.isToldMoved || !!end?.strayed && !lines.includes(end.strayed);
    const next = { ...was.book, lines: outside3 ? lines.filter((line) => line !== end?.strayed) : lines, runs: settle(without(was.book.runs, refused2), call, agentId, end, isBack, now) };
    const book = later(next, isTold2 ? null : outside3);
    const done = caller ? { book, said: isBack && end?.stopped ? [end.stopped] : [] } : atBrief(owed(book, verifyGate, isBack, now));
    said = done.said;
    const mates = isMate ? kept(was.mates, agentId, { type, isWorking: !!was.mates[agentId]?.isWorking }) : was.mates;
    return { ...seen(hook, was), sent: sent && result.status === "async_launched" ? kept(rest, call, { ...sent, agentId, ...ranAs ? { ranAs } : {} }) : rest, ends: ends2, mates, book: done.book };
  });
  return { said: [...own2, ...onRecord(hook, said)] };
}
async function afterFailure(hook) {
  const { input: { tool_input: toolInput, tool_use_id, error }, store } = hook;
  const call = String(tool_use_id);
  await endsUntold(hook, { call, isBack: false });
  const { sent: { [call]: sent } } = await store.edit((was) => {
    const { [call]: _, ...out } = was.book.runs.out;
    return call in was.book.runs.out ? { ...was, book: { ...was.book, runs: { ...was.book.runs, out } } } : was;
  });
  if (!sent || typeof error !== "string" || !isDict(toolInput)) return null;
  const found = await look(hook);
  return found.world.options.mode === "auto" ? { said: await offered(hook, found, sent, toolInput, error) } : null;
}
async function afterReport(hook, found, text2) {
  const report = reported(text2);
  if (!report) return [];
  const { isDone, error } = report;
  const call = sentFor(report, Object.entries(found.session.sent).map(([id, { agentId: agentId2, given: given2 }]) => [id, { agentId: agentId2, name: given2.name }])) ?? "";
  const sent = found.session.sent[call];
  const agentId = sent?.agentId ?? report.agent;
  await endsUntold(hook, { agentId, isBack: isDone, calls: Number([...text2.matchAll(/<tool_uses>(\d+)</g)].at(-1)?.[1] ?? Infinity) });
  let end;
  await hook.store.edit((was) => {
    const { [call]: _, ...rest } = was.sent;
    end = was.ends[agentId];
    const runs2 = isDone ? was.book.runs : ended(was.book.runs, agentId, hook.now, false);
    return { ...was, sent: rest, book: { ...was.book, runs: runs2 } };
  });
  if (!sent) return [];
  if (error !== null) return offered(hook, found, sent, {}, error);
  const hasMoved = !!sent.ranAs && !!end?.ran && end.ran.model !== ranOn2(found.setup, sent.ranAs);
  if (isDone && sent.ranAs && !hasMoved && end?.answered !== false && !end?.isEmpty) await judge(hook, found, sent, sent.ranAs);
  return [];
}
async function afterWorkflow(hook) {
  if (hook.agentId || (await look(hook)).world.options.mode !== "auto") return null;
  let said = [];
  await hook.store.edit((was) => {
    const due = owed(was.book, false, false, hook.now);
    const done = hook.input.tool_name === "Workflow" ? atBrief(due) : due;
    said = done.said;
    return { ...seen(hook, was), book: done.book };
  });
  return { said: onRecord(hook, said) };
}

// classic/stages.ts
import { readdir as readdir7 } from "node:fs/promises";
import native, { join as join8 } from "node:path";

// classic/skills.ts
import { readdir as readdir6, realpath as realpath4, stat as stat6 } from "node:fs/promises";
import { basename as basename5, dirname as dirname5, join as join7, relative as relative2, sep as sep2 } from "node:path";
var SKILLS = 2e3;
var MANY = "a folder of skills or commands here can't be read, or holds too many of them";
var LONG = "the look through the folders and files here took too long, on a busy machine or since there are too many of them";
var FOLDERS2 = 2e4;
var LARGEST3 = 1e6;
var LAST = ["node_modules", ".git"];
var BUNDLED = ["code-review", "review"];
var LOOSE = "review";
var SOURCES2 = ["policySettings", "userSettings", "projectSettings", "plugin"];
var filesAt = async (paths, spend) => (await each(paths, spend, async (path) => {
  const text2 = await headOf(path);
  spend(0);
  return text2 === null ? [] : [{ path, skill: skillIn(text2) }];
})).flat();
var isClaudes = (name) => name.toLowerCase() === ".claude";
async function skillFolders(top, spend) {
  const found = [];
  const last = [];
  let left = FOLDERS2;
  for (let level = [top]; level.length && left > 0; ) {
    const now = level.slice(0, left);
    left -= now.length;
    const listed5 = await each(now, spend, (folder) => readdir6(folder, { withFileTypes: true }).then((entries2) => entries2.filter((one) => one.isDirectory() || isClaudes(one.name)).map((one) => join7(folder, one.name)), () => []));
    level = [];
    for (const path of listed5.flat()) {
      const name = basename5(path);
      if (isClaudes(name)) found.push(join7(path, "skills"));
      (LAST.includes(name) ? last : level).push(path);
    }
    if (!level.length) level = last.splice(0);
  }
  return found;
}
async function skillsIn(folder) {
  const names = await readdir6(folder).catch((error) => isMissing(error) ? [] : null);
  return names && names.length <= SKILLS ? [join7(folder, "SKILL.md"), ...names.map((name) => join7(folder, name, "SKILL.md"))] : null;
}
var namesIn3 = (folder) => readdir6(folder).catch(() => []);
async function commandsIn(folder, name, spend) {
  if (/\.md$/i.test(folder)) return `:${name}`.endsWith(`:${basename5(folder).slice(0, -3)}`) ? [folder] : [];
  const skillsOf2 = (of, listed5) => listed5.filter((one) => /^skill\.md$/i.test(one)).map((one) => join7(of, one));
  const top = skillsOf2(folder, await namesIn3(folder));
  const found = name === basename5(folder) ? top : [];
  const search = async (at, rest) => {
    spend(1);
    const names = await namesIn3(at);
    if (names.includes(`${rest}.md`) && !skillsOf2(at, names).length) found.push(join7(at, `${rest}.md`));
    if (names.includes(rest)) found.push(...skillsOf2(join7(at, rest), await namesIn3(join7(at, rest))));
    for (const one of names) if (rest.startsWith(`${one}:`)) await search(join7(at, one), rest.slice(one.length + 1));
  };
  await search(folder, name);
  return found;
}
var isNamed3 = ({ skill: { name } }, wanted) => name === void 0 || !!name && alike(name, wanted);
var folderOf = ({ path }) => basename5(dirname5(path));
var dashed = (name) => name.replace(/[^\w-]/g, "-");
var alike = (one, other) => one.toLowerCase() === other.toLowerCase();
var endsOf = (name) => name.split(":").map((_, n, parts) => parts.slice(n).join(":"));
var RESERVED = /^(?:claudeapi|workflowauthoring|ship|shiplocal|steward|anthropicskills.*)$/;
var isReserved = ({ path, skill: { name } }) => /^synced[^\w-]*$/.test(basename5(dirname5(path)).toUpperCase().toLowerCase()) || name === void 0 || RESERVED.test((name ?? "").normalize("NFKC").toUpperCase().toLowerCase().replace(/[^a-z0-9]/g, ""));
async function isLoaded2(path, isSkill) {
  const [at, real3] = await Promise.all([stat6(path).catch(() => null), realpath4(path).catch(() => path)]);
  return !at || at.isFile() && at.size <= LARGEST3 && !/^\/(?:dev|proc|sys)\//.test(real3) && (isSkill || !/[\\/]node_modules[^\w-]*[\\/]/i.test(path));
}
var keeps = async (file, isCalled2, isSkill = true) => !(isSkill && (file.skill.waits || isReserved(file))) && !(file.skill.typed && isCalled2) && isLoaded2(file.path, isSkill);
async function isTwice(path, others, spend) {
  const ids = await each([path, ...others], spend, (at) => stat6(at, { bigint: true }).then(({ dev, ino }) => `${dev}:${ino}`, () => ""));
  return ids.lastIndexOf(ids[0]) > 0;
}
var nameOf2 = (folder, path) => relative2(folder, path).split(sep2).join("/").replace(/(\/SKILL)?\.md$/i, "").replaceAll("/", ":");
var SYNCED = /^anthropic-skills(?=:|$)/i;
async function syncedOf({ place }, name, spend) {
  const [folder, own2] = [join7(place.config, "skills/synced"), name.replace(SYNCED, "").replace(/^:/, "")];
  const paths = await each(await namesIn3(folder), spend, (account) => skillsIn(join7(folder, account)));
  if (paths.includes(null)) return null;
  const isIt = (file) => [folderOf(file), dashed(folderOf(file)), file.skill.name ?? ""].some((one) => alike(one, own2));
  return (await filesAt(paths.flatMap((found) => found ?? []), spend)).filter(isIt);
}
async function filesOf(hook, found, name, isHeld2) {
  const { host: host2, place, input: { command_source: source, expansion_type: type, tool_input: call } } = hook;
  const { settings } = found.machine;
  const bundled = BUNDLED.includes(name) ? [{ path: null, skill: { name, forks: true, waits: false, typed: false, agent: null, model: null, effort: null } }] : [];
  if (type === "mcp_prompt") return [];
  if (source === "bundled" || source === "builtin") return bundled;
  if (truthy(host2.env.CLAUDE_CODE_DISABLE_BUNDLED_SKILLS) || wordOf(settings, (one) => one.disableBundledSkills) === true) bundled.length = 0;
  const told2 = SOURCES2.filter((one) => one === source);
  const isLocked = told2.length || !isHeld2 ? false : await lockOf(place, settings, "skills");
  const from = told2.length ? told2 : isLocked ? ["policySettings", "plugin"] : SOURCES2;
  const at = (folder) => join7(folder, ".claude");
  const own2 = [...from.includes("policySettings") ? [at(host2.managed)] : [], ...from.includes("userSettings") ? [place.config] : []];
  const isProjects = from.includes("projectSettings");
  const [near, added] = isProjects ? [place.up.map(at), place.added.map(at)] : [[], []];
  const mainOf2 = async (kind) => isProjects ? (await mainFor(place, kind)).map(at) : [];
  const spend = budgetOf(host2);
  const pathsIn = async (folder, kind) => {
    if (kind === "commands") return commandsIn(join7(folder, kind), name, spend);
    return (await namesIn3(join7(folder, kind))).includes(name) ? [join7(folder, kind, name, "SKILL.md")] : [];
  };
  const readIn = async (folders, kind) => filesAt((await each(folders, spend, (folder) => pathsIn(folder, kind))).flat(), spend);
  const everywhere = [host2.managed, ...place.up, ...place.main ? [place.main] : [], ...place.added].map(at);
  const hasOther = async (path, isSkill) => {
    const others2 = [];
    let isLinked = false;
    for (const folder of [place.config, ...everywhere]) {
      for (const kind of isSkill ? ["skills"] : ["skills", "commands"]) {
        spend(1);
        const paths = await (kind === "skills" ? skillsIn(join7(folder, kind)) : filesIn(join7(folder, kind), () => {
          isLinked = true;
        }, false, spend));
        if (!paths || isLinked) return true;
        others2.push(...paths.filter((one) => nameOf2(join7(folder, kind), one) !== name));
      }
    }
    return isTwice(path, others2, spend);
  };
  const files = [];
  for (const kind of isLocked ? ["skills"] : ["skills", "commands"]) {
    for (const folders of [...own2.map((one) => [one]), [...near, ...await mainOf2(kind)]]) {
      const here = await readIn(folders, kind);
      files.push(...here);
      const isManaged2 = kind === "skills" && folders.includes(at(host2.managed));
      if (isManaged2 ? truthy(host2.env.CLAUDE_CODE_DISABLE_POLICY_SKILLS) : isLocked === void 0) continue;
      for (const file of SYNCED.test(name) ? [] : here) {
        if (await keeps(file, !!call, kind === "skills") && !(isHeld2 && await hasOther(file.path, kind === "skills"))) return files;
      }
    }
  }
  files.push(...await readIn(added, "skills"), ...await readIn(added, "commands"));
  if (isProjects && place.hasMore) return LONG;
  const isBundled = bundled.length > 0 && !told2.length;
  const sure = [...near, ...await mainOf2("skills"), ...own2].map((folder) => join7(folder, "skills"));
  const below2 = isHeld2 && isProjects && !isBundled ? await skillFolders(place.near.at(-1), spend) : [];
  const others = [];
  for (const folder of /* @__PURE__ */ new Set([...sure, ...added.map((folder2) => join7(folder2, "skills")), ...below2])) {
    const paths = await skillsIn(folder);
    if (!paths) return MANY;
    const holder = dirname5(dirname5(folder)).replaceAll("\\", "/");
    const isLed = (file) => alike(folderOf(file), name) || endsOf(name).some((end) => alike(folderOf(file), end) && holder.endsWith(`/${name.slice(0, -end.length - 1)}`));
    others.push(...(await filesAt(paths, spend)).filter((file) => isNamed3(file, name) || !isBundled && isLed(file)));
  }
  if (isBundled) {
    const given2 = name === LOOSE ? others.filter(({ path, skill }) => skill.name === name && sure.includes(dirname5(dirname5(path)))) : [];
    const isGiven = (await Promise.all(given2.map((file) => keeps(file, true)))).includes(true);
    return [...files, ...others, ...isGiven ? [] : bundled];
  }
  const theirs = from.includes("plugin") ? await pluginsOf(hook, await rootsOf(host2, place, settings, spend), name, isHeld2, spend) : [];
  const synced = isHeld2 && from.includes("userSettings") ? await syncedOf(hook, name, spend) : [];
  return !synced ? MANY : typeof theirs === "string" ? theirs : [...files, ...others, ...theirs, ...synced];
}
async function skillsOf(root, spend) {
  const made = [];
  const add2 = (files, isUnsure = false) => {
    for (const file of files) {
      const text2 = dirname5(file.path) === root.path ? file.skill.name : null;
      made.push({ ...file, path: file.path, given: text2 || dashed(folderOf(file)), isSkill: true, isUnsure: isUnsure || text2 === void 0 });
    }
  };
  const parts = partsOf(root, "skills");
  for (const { path, isUnsure } of parts) {
    const paths = await skillsIn(path);
    if (!paths) return null;
    const files = await filesAt(paths, spend);
    const isTop = files[0]?.path === paths[0];
    if (isTop && await isLoadedIn(root, files[0].path, true)) add2([files[0]], isUnsure || path === root.path && root.rank > 0);
    else add2(isTop ? files.slice(1) : files, isUnsure || path === root.path && root.rank > 0);
  }
  if (!root.rank && parts.length === 1 && !await stat6(parts[0].path).catch(() => null)) add2(await filesAt([join7(root.path, "SKILL.md")], spend));
  return made;
}
var isLoadedIn = async (root, path, isSkill) => await isLoaded2(path, isSkill) && await isInside2(root.path, path);
var isHead = (path) => /^skill\.md$/i.test(basename5(path));
async function commandsOf2(root, spend) {
  const made = [];
  for (const { path: top, name: given2, text: text2, model } of partsOf(root, "commands")) {
    if (given2 !== void 0) {
      const files = text2 !== void 0 ? [{ skill: skillIn(text2) }] : top.endsWith(".md") ? await filesAt([top], spend) : [];
      const over = model === void 0 ? {} : { model: typeof model === "string" ? model : void 0 };
      made.push(...files.map(({ skill }) => ({ path: top, skill: { ...skill, ...over }, given: given2, isSkill: false, isUnsure: false })));
      continue;
    }
    let isUnsure = false;
    const paths = await filesIn(top, () => {
      isUnsure = true;
    }, false, spend, (name) => name.endsWith(".md") || isHead(name));
    if (!paths) return null;
    const isFile = paths[0] === top;
    const heads = /* @__PURE__ */ new Set();
    if (!isFile) {
      for (const path of paths) if (isHead(path) && await isLoadedIn(root, path, false)) heads.add(dirname5(path));
    }
    const isHidden2 = (path) => {
      for (let at = isHead(path) ? dirname5(dirname5(path)) : dirname5(path); at.length >= top.length; at = dirname5(at)) if (heads.has(at)) return true;
      return false;
    };
    const calledAt = (path) => isFile ? basename5(top, ".md") : isHead(path) && dirname5(path) === top ? basename5(top) : nameOf2(top, path);
    for (const { path, skill } of await filesAt(isFile ? paths : paths.filter((path2) => !isHidden2(path2)), spend)) {
      made.push({ path, skill, given: calledAt(path), isSkill: false, isUnsure });
    }
  }
  return made;
}
async function isWorkflow(roots, name, spend) {
  const listed5 = roots.flatMap((root) => partsOf(root, "workflows"));
  const files = await Promise.all(listed5.map(async ({ path }) => path.endsWith(".js") ? [path] : (await namesIn3(path)).slice(0, SKILLS).map((one) => join7(path, one))));
  return (await each(files.flat(), spend, (path) => headOf(path))).some((text2) => text2?.includes(name));
}
async function pluginsOf({ input }, all, name, isHeld2, spend) {
  const [plugin, ...rest] = name.split(":");
  const roots = all.filter((root) => rest.length ? root.name === plugin : root.isOn);
  const isCalled2 = ({ skill: { name: text2 } }) => text2 === void 0 || text2 === name || rest.length > 0 && text2 === rest.join(":");
  const files = [];
  for (const root of roots) {
    const [skills, commands] = [await skillsOf(root, spend), await commandsOf2(root, spend)];
    if (!skills || !commands) return MANY;
    const own2 = [...skills, ...commands].map((file) => ({ ...file, plugin: root.path }));
    const given2 = own2.filter((file) => rest.length > 0 && file.given === rest.join(":"));
    const others = own2.filter((file) => !given2.includes(file)).map(({ path }) => path);
    const holds = async ({ path, skill: { waits, typed }, isSkill, isUnsure }) => !isUnsure && !(isSkill && waits) && !(typed && input.tool_input) && await isLoadedIn(root, path, isSkill) && !(isHeld2 && await isTwice(path, others, spend));
    files.push(...given2);
    if (!(await Promise.all(given2.map(holds))).includes(true)) files.push(...own2.filter((file) => !given2.includes(file) && isCalled2(file)));
  }
  const isShown = files.length || !rest.length || !roots.length || !isHeld2 || await isWorkflow(roots, rest.at(-1), spend);
  return isShown ? files : "no file of this plugin's shows what this skill does";
}
var HOW = `max_tier or min_tier in ${OPTIONS}`;
var PLAIN = /^[\w@.:/-]{1,100}$/;
function mayRunOn(setup, name) {
  const ends2 = name === void 0 ? /* @__PURE__ */ new Map() : new Map([true, false].flatMap((isNamed4) => [...setup.mayRun(name, isNamed4)]));
  return !ends2.size || setup.own() === null && ends2.size === setup.reg.names.length ? [[null, ""]] : [...ends2].map(([family, { by, to }]) => [family, by, to]);
}
async function outside2(hook, found, file, starts2 = "starts", where = "") {
  const { path, skill: { agent, model }, plugin = null } = file;
  const { setup } = found;
  const { reg, input: { options: { cap, floor } } } = setup;
  const isParents = model?.toLowerCase() === "inherit";
  const type = isParents ? "fork" : agent && await found.define(agent, plugin) ? agent : "general-purpose";
  const toolInput = { subagent_type: type, prompt: "", description: "", ...model && !isParents ? { model } : {} };
  const definition = isParents ? null : await found.define(type, plugin);
  const call = { agent: type, toolInput, definition, kind: "subagent", ...aroundOf(hook, found), last: null };
  const { answer: answer2, facts } = routeCall(setup, call);
  const by = isParents ? SESSION : surelyDecided(reg, { ...facts, closed: /* @__PURE__ */ new Set(), blocked: /* @__PURE__ */ new Set(), opened: /* @__PURE__ */ new Map() }, setup.settings(), model ?? null)?.name;
  const name = by === SESSION ? null : by;
  const ends2 = mayRunOn(setup, name);
  const under3 = path && relative2(hook.place.near.at(-1), path);
  const shown2 = (under3?.startsWith("..") ? path : under3)?.replaceAll(sep2, "/") ?? null;
  const named4 = shown2 !== null && PLAIN.test(shown2) ? `\`${shown2}\`` : "the skill's file";
  const says = `Model Router: this skill${where} ${starts2} an agent of its own on`;
  const canRun = setup.inside().some((name2) => mayRunOn(setup, name2).every(([end]) => end && !bounds(reg, setup.input.options, end)));
  const change = !canRun ? `Change ${HOW} to run it.` : shown2 === null ? `Another model for this conversation lets it, or ${HOW}.` : model === void 0 || !isParents && agent === void 0 ? `To run it, write \`context: fork\` and \`model: ...\` in ${named4} each on a line of its own, with no quotes, or change ${HOW}.` : `${model ? "Another" : "A"} \`model\` in ${named4} lets it, or ${HOW}.`;
  const isHidden2 = model === void 0 || !isParents && (agent === void 0 || !model && blind(definition));
  if (isHidden2 || ends2.some(([one]) => one === null)) {
    const isEarly = !isHidden2 && !setup.input.sessionModel;
    return `${says} a model that can't be told${isEarly ? " before Claude has answered here once" : ""}, so nothing shows it stays inside your max_tier and min_tier, and it can't run${isEarly ? " yet. Ask Claude for it in words, or send another prompt first" : ""}.${isEarly && shown2 === null ? "" : ` ${change}`}` + (isHidden2 || !setup.input.sessionModel || setup.own() !== null ? "" : ` So may session_family in ${OWN_FILE}, set to the family of this conversation's model.`);
  }
  const [past2, below2] = [ends2.find(([one]) => cap && reg.stronger(one, cap)), ends2.find(([one]) => floor && reg.stronger(floor, one))];
  if (past2 || below2) {
    const [one, from, to] = past2 ?? below2;
    const limit = past2 ? `max_tier you set (${cap})` : `min_tier you set (${floor})`;
    const own2 = placed(reg, name ?? null) ?? setup.renamed() ?? facts.parent;
    if (to !== void 0) {
      return `Model Router: ${byTheirs(facts, from)} runs ${own2} on ${unrankedText(reg, to)}, so nothing shows that the agent this skill starts stays inside the ${limit}, and it can't run. ${change}` + (plainly(reg, to) || bounds(reg, setup.input.options, own2) ? "" : ` So does ${from === MAPS ? `that entry in ${from}` : `${from} set to that name`} in your own settings.json, if the name stands for ${own2}.`);
    }
    const id = !from && name && reg.has(bare(name)) ? setup.lists.idsOf(one).map(([key]) => key).find((key) => PLAIN.test(key) && mayRunOn(setup, key).every(([end]) => end && !bounds(reg, setup.input.options, end))) : void 0;
    if (id && shown2 !== null) {
      return `Model Router: this skill${where} may start an agent of its own on ${one}, ${past2 ? "above" : "below"} the ${limit}. ${MAPS} moves only the versions it names, and nothing shows which one \`${bare(name)}\` runs here. So it can't run. \`model: ${id}\` in ${named4} lets it, or ${HOW}.`;
    }
    const on = !name || placed(reg, name) || setup.placed(name) ? one : `${unrankedText(reg, name)}, counted as ${one}`;
    const isTheirs = from === LIST && facts.whose.has(from) && !!own2 && setup.lists.opensAlias(own2);
    return `${says} ${on}${facts.whose.has(from) ? ` by ${byTheirs(facts, from)}` : ""}, ${past2 ? "above" : "below"} the ${limit}, so it can't run. ${change}` + (isTheirs ? ` So does the same ${from} in your own settings.json, where that is what you want.` : "");
  }
  if (!answer2?.deny && definition?.isMaybe) return outside2(hook, found, { ...file, skill: { ...file.skill, agent: null } }, starts2, ", where Claude Code hasn't loaded its agent,");
  return answer2?.deny ?? null;
}
function mayBeOn({ model, input }, { setup: { reg, input: { sessionModel } }, session: { other } }) {
  if (model || !sessionModel) return null;
  if (other !== OPUSPLAN) return other;
  return input.permission_mode === "plan" ? inPlanMode(reg.family(sessionModel)) : null;
}
async function startsSkill(hook, name) {
  const found = await look(hook, true);
  const { mode, cap, floor } = found.world.options;
  if (mode !== "auto") return null;
  const isHeld2 = !!cap || !!floor;
  const other = mayBeOn(hook, found);
  const files = await filesOf(hook, found, name, isHeld2).catch((error) => {
    if (error instanceof Spent) return LONG;
    throw error;
  });
  if (isHeld2) {
    if (typeof files === "string") return `Model Router: ${files}, so nothing shows whether this one stays inside your max_tier and min_tier, and it can't run. ${files === LONG ? "Try once more. If it goes on, change" : "Change"} ${HOW} to run it.`;
    for (const file of files) {
      if (!file.skill.forks) continue;
      const refused2 = await outside2(hook, found, file) ?? (other ? await outside2(hook, { ...found, setup: under2(found.setup, other) }, file, "may start") : null);
      if (refused2) return refused2;
    }
  }
  const skills = typeof files === "string" ? [] : files.map(({ skill }) => skill);
  if (skills.some(({ forks }) => forks)) await hook.store.edit((was) => ({ ...was, forks: true }));
  const [first] = skills;
  const isPlain2 = skills.length > 0 && skills.every(({ forks, effort: effort2 }) => forks || effort2 === null);
  const prompt = hook.input.prompt_id;
  const effort = first && !first.forks && isEffort(first.effort) ? first.effort : null;
  if (!isPlain2 && !hook.agentId && typeof prompt === "string") await hook.store.edit((was) => ({ ...was, turn: { prompt, effort } }));
  return null;
}

// classic/stages.ts
var LARGEST4 = 1048576;
var SHOWN2 = 5;
var STAGE = "workflow-subagent";
var QUOTED2 = /'(?:\\[\s\S]|[^'\\\n])*'|"(?:\\[\s\S]|[^"\\\n])*"/y;
var PATTERN = /\/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n[])+\/[a-z]*/y;
var BEFORE_PATTERN = /(?:^|[(,=:[!&|?{};+\-*%~^<>]|\b(?:return|typeof|case|in|of|do|else|void|await|yield))\s*$/;
var blank2 = (text2) => text2.replace(/[^\n]/g, " ");
function read2(script) {
  let [code, bare2] = ["", ""];
  let last = "";
  const open3 = [];
  const take = (text2, shown2 = text2, kept2 = text2) => {
    const seen2 = shown2.trimEnd();
    last = (seen2 ? last + seen2 : last.trimEnd()).slice(-40) + (seen2 === shown2 ? "" : " ");
    code += kept2;
    bare2 += shown2;
    return text2.length;
  };
  const sticky = (pattern, at) => {
    pattern.lastIndex = at;
    return pattern.exec(script)?.[0] ?? null;
  };
  for (let at = 0, isText2 = false; at < script.length; ) {
    const [one, two] = [script[at], script.slice(at, at + 2)];
    if (isText2) {
      if (two === "${") {
        at += take(two, " {");
        open3.push("`");
        isText2 = false;
      } else if (one === "`") {
        at += take(one);
        isText2 = false;
      } else at += take(one === "\\" ? two : one, blank2(one === "\\" ? two : one));
    } else if (two === "//" || two === "/*") {
      const end = two === "//" ? script.indexOf("\n", at) : script.indexOf("*/", at + 2) + 2;
      if (two === "/*" && end < at + 4) return null;
      const text2 = script.slice(at, end < 0 ? void 0 : end);
      at += take(text2, blank2(text2), blank2(text2));
    } else if (one === "'" || one === '"') {
      const text2 = sticky(QUOTED2, at);
      if (!text2) return null;
      at += take(text2, one + blank2(text2.slice(1, -1)) + one);
    } else if (one === "/" && BEFORE_PATTERN.test(last)) {
      const text2 = sticky(PATTERN, at);
      if (!text2) return null;
      at += take(text2, blank2(text2));
    } else {
      if (one === "`") isText2 = true;
      else if (one === "{") open3.push(one);
      else if (one === "}") {
        if (!open3.length) return null;
        isText2 = open3.pop() === "`";
      }
      at += take(one);
    }
  }
  return open3.length || code.length !== script.length ? null : { code, bare: bare2 };
}
function endsIn(bare2) {
  const [ends2, open3] = [new Uint32Array(bare2.length), []];
  for (let at = 0; at < bare2.length; at++) {
    if ("([{".includes(bare2[at])) open3.push(at);
    else if (")]}".includes(bare2[at]) && open3.length) ends2[open3.pop()] = at;
  }
  return ends2;
}
function partsIn(bare2, ends2, from) {
  const [parts, end] = [[], ends2[from]];
  if (!end) return null;
  for (let at = from + 1, start = at; at <= end; at++) {
    at = ends2[at] || at;
    if (at < end && bare2[at] !== ",") continue;
    if (bare2.slice(start, at).trim()) parts.push([start, at]);
    start = at + 1;
  }
  return { parts, end };
}
function stagesIn(script) {
  const text2 = read2(script);
  if (!text2) return [];
  const { code, bare: bare2 } = text2;
  if (/(?<![\w$.])agent(?![\w$])(?!\s*[(:])/.test(bare2)) return [];
  const [found, ends2] = [[], endsIn(bare2)];
  let [line, counted2] = [1, 0];
  for (const { index, 0: call } of bare2.matchAll(/(?<![\w$.])agent\s*\(/g)) {
    for (; counted2 < index; counted2++) if (bare2[counted2] === "\n") line++;
    const given2 = partsIn(bare2, ends2, index + call.length - 1);
    if (!given2) return [];
    if (/^\s*\{/.test(bare2.slice(given2.end + 1))) return [];
    const [prompt, options] = given2.parts;
    if (!prompt || given2.parts.some(([from, to]) => bare2.slice(from, to).trim().startsWith("..."))) continue;
    const names = options ? namesIn4(code, bare2, ends2, options) : { model: null, type: null };
    if (names) found.push({ line, ...names });
  }
  return found;
}
function namesIn4(code, bare2, ends2, [from, to]) {
  const start = from + bare2.slice(from, to).search(/\S/);
  const fields = bare2[start] === "{" ? partsIn(bare2, ends2, start) : null;
  if (!fields || bare2.slice(fields.end + 1, to).trim()) return null;
  const names = { model: null, type: null };
  for (const [at, end] of fields.parts) {
    const field = code.slice(at, end);
    const [head = "", , quoted, plain3] = /^\s*(?:(['"])([\w$-]+)\1|([\w$]+))\s*(?::|$)/.exec(field) ?? [];
    const key = quoted ?? plain3;
    if (!key) return null;
    if (key !== "model" && key !== "agentType") continue;
    const [, , name] = /^\s*(['"`])([^'"`$\\]+)\1\s*$/.exec(field.slice(head.length)) ?? [];
    if (!name) return null;
    names[key === "model" ? key : "type"] = name;
  }
  return names.model === null && names.type !== null ? null : names;
}
async function scriptOf({ place }, given2) {
  if (typeof given2.script === "string") return given2.script.length > LARGEST4 ? null : { script: given2.script, path: null };
  const from = async (path) => {
    const script = await textOf2(path, LARGEST4).catch(() => null);
    return script === null ? null : { script, path };
  };
  if (typeof given2.scriptPath === "string") return from(given2.scriptPath);
  if (typeof given2.name !== "string") return null;
  for (const folder of [...place.near.map((one) => join8(one, ".claude")), place.config].map((one) => join8(one, "workflows"))) {
    for (const file of (await readdir7(folder).catch(() => [])).filter((one) => /\.m?js$/.test(one)).sort()) {
      const found = await from(join8(folder, file));
      if (found && /\bname\s*:\s*(['"`])(.*?)\1/.exec(found.script)?.[2] === given2.name) return found;
    }
  }
  return null;
}
function fileName(path, folders, { relative: relative3, isAbsolute: isAbsolute2 } = native) {
  const own2 = folders.map((one) => relative3(one, path)).find((one) => !one.startsWith("..") && !isAbsolute2(one)) ?? path;
  return PLAIN.test(own2.replaceAll("\\", "/")) ? `\`${path}\`` : "its file";
}
async function beforeWorkflow(hook) {
  const given2 = hook.input.tool_input;
  if (hook.agentId || !isDict(given2) || given2.resumeFromRunId) return null;
  const { setup, world, world: { options }, nameOf: nameOf3, define } = await look(hook, true);
  if (options.mode !== "auto" || !(options.cap || options.floor) || options.workflowModel || options.force) return null;
  const ends2 = (model) => standsOf(setup, world, model);
  const found = await scriptOf(hook, given2);
  const variable2 = options.subagentModel?.toLowerCase() === "inherit" ? null : options.subagentModel;
  const outside3 = /* @__PURE__ */ new Map();
  for (const { line, model, type } of found ? stagesIn(found.script) : []) {
    const agent = type === null ? STAGE : await nameOf3(type);
    if (leftAlone({ agent, definition: type === null ? null : await define(agent) }, setup.reg)) continue;
    const isInherited = model?.toLowerCase() === "inherit";
    const isUnknown = !!model && !isInherited && !setup.reg.family(model) && !setup.placed(model) && !setup.blocks(model);
    const isSession = isUnknown && bare(model) === bare(setup.input.sessionModel);
    const all = ends2(isInherited || isSession ? null : model ?? (variable2 || null));
    const counts = isUnknown && !isSession ? unrankedAs(setup, false) : null;
    if (!counts && (!all.length || all.includes(null))) continue;
    const what = `${model ? `\`${plain(model)}\`` : "no model"}, ${counts ? `a name the router can't rank, ${counts}` : `so it would run on ${all[0]}`}`;
    outside3.set(what, (outside3.get(what) ?? /* @__PURE__ */ new Set()).add(`${line}`));
  }
  if (!outside3.size) return null;
  const names = setup.inside().filter((name) => setup.reg.trusted(name) && ends2(name).every((one) => !one));
  const on = (lines) => listed(lines.length > SHOWN2 ? [...lines.slice(0, SHOWN2), `${lines.length - SHOWN2} more`] : lines);
  const rest = [...outside3.values()].slice(SHOWN2).reduce((sum, lines) => sum + lines.size, 0);
  const which = [...outside3].slice(0, SHOWN2).map(([what, lines]) => `\`agent()\` on line ${on([...lines])} names ${what}`).join("; ") + (rest ? `; and ${rest} more ${rest > 1 ? "lines name" : "line names"} others` : "");
  const change = names.length ? `Give each of these stages the model that fits its work in its options, ${names.map((name) => `\`model: '${name}'\``).join(" or ")}, and call Workflow again` + (found.path ? ` with the whole text as \`script\`. Leave ${fileName(found.path, [hook.place.near.at(-1), hook.place.config, hook.host.home])} as it is unless the user wants it changed.` : ".") : `Ask the user to change the limits in ${OPTIONS}.`;
  return { deny: `Model Router: in this workflow's script, ${which}. ${change}` };
}

// hooks/core/steps.ts
var SETTING = "availableModels, deniedModels, an ANTHROPIC_DEFAULT_*_MODEL variable or modelOverrides";
var nowhere = (isOver2, most) => `Model Router: no model is sure to run ${isOver2 ? "at or under max_tier" : `from min_tier up to ${most}`} here, because of ${SETTING}, so this agent stopped. Ask the user to change that setting or ${isOver2 ? "max_tier" : "min_tier"} in ${OPTIONS}.`;
var movedText2 = (model, bySession) => {
  const name = isPlain(model) ? model : "another model";
  return bySession ? `Model Router stopped this agent before its next request: a fallbackModel chain a project's settings set moved it to ${name}, which is stronger than this session's model. Start it again, or ask the user to review that chain.` : `Model Router stopped this agent before its next request: Claude Code moved it to ${name} after the model it began on failed or was refused, and that is outside the max_tier or min_tier the user set. Start it again naming a model inside them, or ask the user to change max_tier or min_tier in ${OPTIONS}.`;
};
function holdStep(setup, { layers, theirs, around: around2 }, step2) {
  const { reg, input: { options, sessionModel } } = setup;
  const known = (model2) => setup.known(model2);
  const own2 = !!(options.cap || options.floor);
  const isOther = step2.first !== null && step2.first !== step2.model;
  const isMoved = own2 && step2.again || isOther;
  const chain = PRECEDENCE.map((source) => layers[source]?.fallback).find((models) => models) ?? [];
  const isTheirs = isOther && (!!theirs.fallback || around2.unread.length > 0 && !chain.map(known).includes(known(step2.model)));
  if (!own2 && !isTheirs) return null;
  const session = reg.family(sessionModel) ?? setup.placed(sessionModel, true);
  const counted2 = (model2) => known(model2) ?? bare(model2);
  if (managedPins(options, around2).some((name) => counted2(name) === counted2(step2.model))) return null;
  if (own2 && around2.unread.length) return { answer: unreadStop(around2.unread) };
  const most = options.cap ?? reg.strongest([(setup.unrankable().has(bare(sessionModel)) ? null : session) ?? reg.trustedModel("complex"), setup.leastOpen()]);
  const [cap, floor] = own2 ? [options.cap ?? (isTheirs ? most : null), options.floor] : [session, null];
  const tiers = reg.byStrength().filter((name) => reg.trusted(name));
  const under3 = (name) => !cap || !reg.stronger(name, cap);
  const fits = (name) => under3(name) && !(floor && reg.stronger(floor, name));
  const { runs: runs2, movedBy, unranked, projectMoves } = setup.byVariable();
  const inside = tiers.filter((name) => fits(name) && !(most && reg.stronger(name, most)));
  const aim = (model2) => {
    const [isTheirs2, top] = [own2 && setup.unrankable().has(bare(model2)), reg.strongest(tiers)];
    const family = isTheirs2 ? under3(top) ? tiers.find((name) => !fits(name)) : top : known(model2) ?? (options.cap && top);
    if (!family) return null;
    const ran2 = !isTheirs2 && model2 && setup.requestedAs(model2) || family;
    if (fits(ran2)) return null;
    const best = (names) => [true, false].flatMap((isWell) => names.filter((name) => setup.rests(name) !== isWell));
    const isOver2 = !under3(ran2);
    const isRaise = (name) => !isTheirs2 && [family, ran2].every((one) => reg.stronger(name, one));
    const isLow = setup.isShort() && (!isOver2 || inside.every((name) => setup.isClosed(name)));
    const low = isLow ? tiers.filter((name) => under3(name) && !fits(name) && (isOver2 || isRaise(name))) : [];
    return { to: [...best(isOver2 ? [...inside].reverse() : inside), ...best(low.reverse())], isOver: isOver2 };
  };
  const goes = aim(step2.model);
  if (!goes) return null;
  const open3 = (names) => {
    for (const name of names) {
      const found = setup.stepName(name, cap, floor);
      if (found) return found;
    }
    return null;
  };
  if (!isMoved) {
    const model2 = open3(goes.to);
    if (model2) return { model: model2, isOver: goes.isOver };
    const own3 = tiers.find((name) => setup.permitted().has(name) && (goes.isOver ? under3(name) && runs2.has(name) : fits(name) && projectMoves.has(name) && fits(projectMoves.get(name))));
    const [to, by] = [unranked, movedBy].map((found) => found.get(own3 ?? ""));
    if (!own3 || !to && goes.isOver) return goes.isOver || !setup.isShort() ? { answer: nowhere(goes.isOver, most) } : null;
    return { answer: `Model Router: ${goes.isOver ? `max_tier is ${cap}` : `min_tier is ${floor}`}, and ${byTheirs(setup.input, by)} runs ${own3} on ${to ? unrankedText(reg, to) : runs2.get(own3)}, so no model is sure to run ${goes.isOver ? "at or under it" : `from it up to ${most}`} and this agent stopped. Ask the user ${to ? rankIt(reg, own3, to, by) : `to change ${by}.`}` };
  }
  const isByChain = !options.cap && goes.isOver;
  const began = step2.first ?? step2.model;
  const spent = [known(began), known(step2.sent) ?? (isByChain ? null : aim(began)?.to[0])];
  const isPast = (name) => !!theirs.fallback && !!most && reg.stronger(name, most);
  const model = open3([...new Set(chain.map(known))].filter((name) => !!name && !spent.includes(name) && fits(name) && !isPast(name)));
  return model ? { model, isOver: goes.isOver } : { answer: movedText2(step2.model, isByChain) };
}
var unreadStop = (files) => `Model Router: ${unreadWhy(files)}, and this agent stopped. Start it again, or where that doesn't help, ask the user to look at the file.`;

// hooks/core/spared.ts
var ANY = "a-name-no-family-has";
function sparedRun(setup, call, { facts, decision }, model) {
  const { reg, input: { parent, layers, isAliasOnly, options: { cap, floor } } } = setup;
  if (decision.because?.kind !== "spared" || isAliasOnly || !(cap || floor)) return null;
  const found = surelyDecided(reg, facts, setup.settings(), call.toolInput.model);
  const named4 = model ?? (found?.name === SESSION ? parent : reg.has(found?.ran) ? `claude-${found.ran}` : found?.name);
  const asks = named4 ? [named4] : (builtInModel(reg, facts) === null ? ["opus", "fable"] : [...reg.names, ANY]).map((name) => name === ANY ? name : `claude-${name}`);
  const ends2 = asks.map((asked) => {
    const from2 = setup.known(asked);
    const held2 = holdStep(setup, { layers, theirs: {}, around: call }, { model: asked, first: null, sent: null, again: false });
    if (!held2 || "answer" in held2) return { from: from2, to: held2 ? null : from2, isMoved: !!held2 };
    const moves = setup.byVariable();
    return { from: from2, to: runsAs(reg, { runs: moves.runs, byVariable: moves }, held2.model) ?? setup.placed(held2.model), isMoved: true };
  });
  const [{ from, to, isMoved }] = ends2;
  if (named4 && !isMoved) return null;
  const [most, least] = [cap && `max_tier, ${cap},`, floor && `min_tier, ${floor},`];
  if (named4 && !to) {
    return { model: null, isStopped: true, because: { kind: "none" }, reason: `${decision.reason}, but no model is sure to run inside ${[most, least].filter(Boolean).join(" and ")} here, so the router stops the agent before its first request` };
  }
  const isRaised = !cap || !!floor && !!from && reg.stronger(to, from);
  const holds = named4 ? [isRaised ? least : most] : [most, least].filter(Boolean);
  return {
    model: ends2.every((end) => end.to === to) ? to : null,
    isStopped: false,
    because: !named4 ? decision.because : isRaised ? { kind: "floor", on: floor } : { kind: "cap", on: cap },
    reason: `${decision.reason}, and ${holds.join(" and ")} ${holds.length > 1 ? "hold" : "holds"} each of its requests`
  };
}
function wayOf(setup, { facts, decision: { action }, answer: answer2, ends: ends2, orElse, mayStay }) {
  if (action === "deny") return "";
  const { reg, named: named4, input: { parent } } = setup;
  const goes = action === "rewrite" && answer2?.model;
  const other = orElse && !mayStay ? setup.mayMove(ends2) : null;
  if (other) {
    const to = other.to === void 0 ? other.end : `${unrankedText(reg, other.to)}${named4().runs.has(ends2) ? `, counted as ${other.end}` : ""}`;
    return `; ${goes ? `the call goes out as ${goes}, and ` : ""}modelOverrides runs one version of ${ends2} on ${to}`;
  }
  const runs2 = movedText(reg, facts, goes || parent);
  const isLeft2 = surelyDecided(reg, facts, setup.settings(), answer2?.dropModel ? null : goes || facts.toolInput.model)?.name === SESSION;
  return runs2 && goes ? `; the call goes out as ${goes}${runs2}` : runs2 && isLeft2 ? `; its conversation runs ${plain(parent)}${runs2}` : "";
}
function oneEnd(setup, call, routed3) {
  const { decision, answer: answer2, ends: ends2, mayStay } = routed3;
  const { action, level, effort } = decision;
  const [spared, most, top] = [sparedRun(setup, call, routed3), mayHold(setup, call, routed3), mayRise(setup, call, routed3)];
  const listed5 = action === "keep" && answer2?.model;
  const lost = mayStay && !spared ? decision.model || decision.was : null;
  const [goes, closed] = [answer2?.model, closedName(setup, routed3)];
  const moved = spared ? "" : wayOf(setup, routed3);
  const why = closed ? `${decision.reason.replace(`; the router writes ${goes} on the call`, "")}; availableModels or deniedModels closes ${plain(closed)} here, so the router sends ${goes}` : spared?.reason ?? decision.reason;
  return {
    action: decision.isHeld || listed5 ? "rewrite" : action,
    level,
    effort,
    model: spared ? spared.model : lost ? null : ends2,
    reason: `${why}${moved}${listed5 ? `; availableModels names ${decision.model} in a form that doesn't open it here, so the router sends ${listed5}` : ""}${lost ? `; availableModels or deniedModels may close the version that ${lost} runs here, and Claude Code then runs the agent on its conversation's model` : ""}${most ? `; where nobody chose its effort, it runs at ${most} at most, as agent_effort says` : ""}${top ? `; where it takes over more there, it runs at that, up to ${top}` : ""}`,
    isChanged: routed3.isChanged || (most ? null : false),
    isStopped: !!spared?.isStopped,
    isOpen: false,
    isEffortOpen: false,
    isLeast: !!top
  };
}
function endOf3(setup, call, routed3) {
  const { reg, input: { isAliasOnly, options: { mode, cap, floor } } } = setup;
  if (!call.definition?.isLost || reg.data.rules.get(call.agent)?.route !== false || mode !== "auto" || isAliasOnly) return oneEnd(setup, call, routed3);
  const as = (source) => {
    const one = { ...call, definition: { ...call.definition, source } };
    const run = routeCall(setup, one);
    return { end: oneEnd(setup, one, run), most: mayHold(setup, one, run) };
  };
  const [{ end, most }, { end: other }] = [as("project"), as("user")];
  const both = (key) => end[key] === other[key] ? end[key] : null;
  return {
    action: both("action"),
    level: both("level"),
    model: both("model"),
    effort: both("effort"),
    isChanged: both("isChanged"),
    isStopped: false,
    isOpen: true,
    isEffortOpen: end.effort !== other.effort,
    isLeast: false,
    reason: `your rule's route: false leaves this agent alone unless its file is a project's, and nothing here tells yet whose file it is${cap || floor ? "; your limits hold it either way" : ""}` + (most ? `; a project's runs at ${most} at most where nobody chose its effort` : "")
  };
}

// hooks/core/report.ts
var variableModel = ({ subagentModel }) => subagentModel && subagentModel.toLowerCase() !== "inherit" ? plain(subagentModel) : null;
var CONVERSATIONS = "its conversation's own model";
var tried = (setup, about, more = {}) => routeCall(setup, { ...about, agent: "", toolInput: {}, definition: { source: "builtin" }, kind: "subagent", last: null, ...more });
var refusalOf = ({ action, reason }) => action === "deny" ? toPerson(reason).replace(/(?:, so|,? and) this agent can't start(?=[. ])/, "") : null;
function byVariable(setup, about) {
  const { reg, input: { options } } = setup;
  const { decision, ends: ends2 } = tried(setup, about);
  const set = variableModel(options);
  const isNamed4 = !set || !ends2 || reg.family(set) === ends2 && bare(set) !== "opusplan";
  return { runs: isNamed4 ? set : ends2, ends: ends2, isNamed: isNamed4, refusal: refusalOf(decision) };
}
var runsHere = (setup, name) => setup.named().runs.get(name) ?? name;
var limitsText = ({ cap, floor, floorIgnored }) => `Strongest model allowed (\`max_tier\`): **${cap ?? "any"}**.` + (floorIgnored ? ` The weakest one allowed (\`min_tier\`), **${floorIgnored}**, is ignored, because it is stronger than that.` : floor ? ` Weakest model allowed (\`min_tier\`): **${floor}**.` : "");
function heldFor(setup, model, named4) {
  const [effort, held2] = capped(named4, setup.lists.effortCap(model, setup.runsAs(model)), setup.lists.lockedEffort);
  return { effort, held: held2.replace("; ", "") };
}
function atLevel(setup, level) {
  const { reg } = setup;
  const usable = setup.usable();
  const model = usable.length ? reg.clamp(reg.modelFor(level), usable, commonOf(setup).parent) : null;
  return { model: model && (setup.mayMove(model) ? model : runsHere(setup, model)), ...heldFor(setup, model, reg.effort(level)) };
}
function takesText(setup, about) {
  const { reg, lists, input: { isAliasOnly, options: { agentEffort: most, force } } } = setup;
  if (!isEffort(most) || lists.lockedEffort || isPinned(setup)) return "";
  if (isAliasOnly && force && !tried(setup, { ...about, sessionEffort: "max", isUnchosen: true }).decision.isHeld) return "";
  const more = reg.byStrength().filter((name) => reg.takesOn(name, most) !== most).map((name) => `, or ${reg.takesOn(name, most)} on ${name}`);
  const what = isAliasOnly ? "an agent that the main conversation starts on its own model" : "an agent";
  return `, and where nobody chose one, ${what} runs at ${most} at most${more.join("")}, as agent_effort says`;
}
function orderText(setup, about) {
  const { reg, input: { options } } = setup;
  const { mode, force, effortLevel } = options;
  const { unnamed: unnamed2 } = reg.data;
  const small = unnamed2 && reg.select(unnamed2.needs);
  const isVariables = isPinned(setup) && !setup.lists.lockedEffort;
  const { runs: runs2, refusal } = byVariable(setup, about);
  const efforts2 = `The router sets an effort only on a redo and by model-router.json${takesText(setup, about)}.`;
  return [
    force ? `${FORCE} is set, ${refusal ? `and no agent can start: ${refusal}` : `so every agent runs on ${runs2 ?? CONVERSATIONS}, whatever a call, a file or a rule names.${mode === "auto" ? ` ${efforts2}` : ""}`}` : mode !== "auto" ? "An agent runs on the model its call names, else on its file's, else on CLAUDE_CODE_SUBAGENT_MODEL, else on its conversation's own." : `An agent runs on the model its call names, inside the limits. A rule in your model-router.json comes before that name, and so does a stronger model in the agent's own file, unless your own words asked for the model. With no model on the call it runs on its file's, else on CLAUDE_CODE_SUBAGENT_MODEL, else ${small ? `on ${small}${unnamed2.effort ? ` at ${unnamed2.effort} effort` : ""}, which your model-router.json gives where the conversation's own is stronger, else ` : ""}on its conversation's own. ` + efforts2,
    ...isVariables ? [`CLAUDE_CODE_EFFORT_LEVEL is ${plain(effortLevel)}, and it stands over every effort that a call, a file, a rule or a redo names.`] : []
  ];
}
var AS_IS = "left to Claude Code";
var OPEN = "not known yet";
var inFile = (setup, { definition }, model) => {
  const effort = definition?.effort?.toLowerCase();
  return isEffort(effort) && !isPinned(setup) ? heldFor(setup, model, effort) : null;
};
function knownEnd(setup, call, end) {
  const { reg, input } = setup;
  if (input.parent || input.sessionModel) return end;
  const ends2 = reg.names.map((model) => new Setup({ ...input, parent: model, sessionModel: model })).map((one) => endOf3(one, call, routeCall(one, call)));
  const [first] = ends2;
  const [isOne2, isOwn2] = [ends2.every(({ model }) => model === first.model), ends2.every(({ model }, n) => model === reg.names[n])];
  const isLevel = ends2.every(({ effort, isLeast }) => effort === first.effort && isLeast === first.isLeast);
  return {
    ...ends2.every(({ action }) => action === "deny") ? first : end,
    model: isOne2 ? first.model : null,
    isOpen: !isOne2 && !isOwn2,
    effort: isLevel ? first.effort : null,
    isLeast: isLevel && first.isLeast,
    isEffortOpen: !isLevel
  };
}
function policyText(setup, about, agents) {
  const { reg, input: { options } } = setup;
  const [usable, off] = [setup.usable(), reg.byStrength().filter((name) => !setup.usable().includes(name))];
  const guide = guideOf(setup);
  const isOn = options.mode === "auto";
  return [
    isOn ? `Routing: **auto**. ${limitsText(options)} Models in use: ${listed(usable) || "none"}${off.length ? ` (not in use: ${listed(off)})` : ""}.` : "Routing: **off**. Every call is left as it is, and no limit or rule of Model Router holds until it is on again.",
    "",
    orderText(setup, about).join("\n\n"),
    "",
    "| A call that names no model, to | Runs on | Effort |",
    "| :- | :- | :- |",
    ...agents.map((call) => {
      const routed3 = routeCall(setup, call);
      const { action, model, effort, isStopped, isOpen: isOpen2, isEffortOpen, isLeast } = knownEnd(setup, call, endOf3(setup, call, routed3));
      const own2 = effort ? null : inFile(setup, call, model);
      const unknown = surelyDecided(reg, routed3.facts, setup.settings(), call.toolInput.model)?.ran === SESSION ? "its conversation's model" : AS_IS;
      if (action === "deny") return `| ${plain(call.agent)} | refused | - |`;
      return `| ${plain(call.agent)} | ${isStopped ? "stopped at its first request" : model ?? (isOpen2 ? OPEN : unknown)} | ${effort && isLeast ? `${effort} at least` : effort ?? own2?.effort ?? (isEffortOpen || isOpen2 && !model ? OPEN : AS_IS)}${own2?.held ? ` (${own2.held})` : ""} |`;
    }),
    ...isOn && !options.force ? ["", "| A rule's level | Lifts a call to | At least at |", "| :- | :- | :- |", ...LEVELS.map((level) => {
      const { model, effort, held: held2 } = atLevel(setup, level);
      return `| ${level} | ${model ?? "nothing here"} | ${effort ?? AS_IS}${held2 ? ` (${held2})` : ""} |`;
    })] : [],
    ...guide ? ["", "What Claude reads as it chooses a model:", "", guide.replace(/^## .*\n\n/, "")] : []
  ].join("\n");
}

// classic/turns.ts
var WEEK = 7 * 864e5;
var ROUTE = "model-router:route";
var AGENTS = ["general-purpose", "Explore", ...ROLE_AGENTS];
var MODLESS = "Model Router runs from settings hooks here, since its mod isn't loaded: your organization may allow only its own mods, or your settings may give `verify_gate` a value other than true or false, such as one in quotes. Each agent's model and effort, your limits and the check before finishing work as usual. An agent that runs outside your limits is stopped before its next tool call, after one request there. Only the mod holds every request. The pane, `/model-router`, `session_routing` and your rules for workflow agents need it too.";
var UNKEPT = "Model Router can't write to its data folder, so it keeps no record of this session: a redo starts as any other agent, and nothing asks for a check before finishing.";
var DELIVERED = /^\s*Another Claude session sent a message:\s*<(?:teammate|cross-session)-message/;
var MACHINE = /^\s*<(?:task-notification|command-[\w-]+|bash-[\w-]+|local-command-[\w-]+|system-reminder|agent-message)(?![\w-])/;
var REPORT2 = /^\s*<task-notification(?![\w-])/;
var ALONE = /^(?:sdk-|claude-code-github-action$)/;
var isPersons = (source, text2) => (source === void 0 || source === "user" || source === "sdk") && !DELIVERED.test(text2) && !MACHINE.test(text2);
var GUIDE = /^Model Router: (?:(?:how to choose|from now on, choose) the `model`|what stands under "Which model")/m;
function standing({ notes, from }, { isOpen: isOpen2, book, stood }, setup) {
  if (from === null) return isOpen2 ? book.rule : void 0;
  if (from !== "note") return from === "known" ? stood?.rule : void 0;
  const gave = [setup, ...[null, ...setup.inside()].map((model) => under2(setup, model))].find((one) => notes.at(-1).includes(guideOf(one) ?? "\0"));
  return gave ? guideMark(gave) : /^Model Router: what stands/m.test(notes.at(-1)) ? null : "other";
}
function serves(rule, setup) {
  if (rule === null) return false;
  if (!setup.input.sessionModel) return setup.inside().some((model) => rule === guideMark(under2(setup, model)));
  const [early, now] = [under2(setup, null), guideOf(setup)];
  return !!now && rule === guideMark(early) && now.split("\n").every((line) => !line.startsWith("- ") || guideOf(early).includes(line));
}
async function tell(hook, change) {
  let said = [];
  await hook.store.edit((was) => {
    const { said: now, ...next } = change(was);
    said = now;
    return { ...seen(hook, was), isOpen: true, ...next };
  });
  return said;
}
async function greeting({ store, now }, { setup, world }) {
  const lines = notices(setup, world.theirs, { steps: false, hooks: false, advisor: null });
  await store.editShared((was) => {
    if (Math.abs(now - was.told) < WEEK) return was;
    lines.push(MODLESS);
    return { ...was, told: now };
  });
  return lines.map((line) => line.startsWith("Model Router") ? line : `Model Router: ${line}`);
}
async function withOwnChecks(hook, { book }) {
  return isUnchecked(book.work) ? ownChecks(hook, book) : [];
}
var counting = (was, checks) => ({ ...was.book, work: checks.reduce((work, startedAt) => checked(work, startedAt), was.book.work) });
async function onPrompt(hook) {
  const { input: { prompt, source, transcript_path }, store } = hook;
  const text2 = typeof prompt === "string" ? prompt : "";
  const found = await look(hook);
  const { setup, session, session: { isOpen: isOpen2 }, world: { options: { mode, verifyGate } } } = found;
  const told2 = await toldIn(transcript_path, session.stood?.at ?? null, (note) => GUIDE.test(note));
  const rule = standing(told2, session, setup);
  const lost = told2.from ? session.brought.filter((line) => !told2.notes.some((note) => note.includes(line))) : [];
  const stood = told2.last ? { at: told2.last, ...rule === void 0 ? {} : { rule } } : null;
  const isServed = rule !== void 0 && serves(rule, setup);
  const guide = (book) => rule === void 0 ? { book: guided(book, setup), said: [guideNote(setup) ?? []].flat() } : isServed ? { book: { ...book, rule }, said: [] } : atGuide({ ...book, rule }, setup);
  if (mode !== "auto") return isOpen2 || rule !== void 0 ? { said: await tell(hook, ({ book }) => ({ ...guide(book), stood, brought: lost })) } : null;
  const greeted = isOpen2 ? [] : await greeting(hook, found);
  const isReport = REPORT2.test(text2) || isHandBack(text2);
  const offers = isReport ? await afterReport(hook, found, text2) : [];
  const after = isReport ? await store.load() : session;
  const [checks, refused2] = isReport ? await Promise.all([withOwnChecks(hook, after), verifyGate ? neverStarted(hook, after) : []]) : [[], []];
  const said = await tell(hook, (was) => {
    const book = counting(was, checks);
    const read3 = guide({ ...book, runs: without(book.runs, refused2) });
    const due = owed(isPersons(source, text2) ? asking(read3.book, setup.reg, text2) : read3.book, verifyGate, isReport, hook.now);
    const brought = [.../* @__PURE__ */ new Set([...offers, ...lost, ...due.said])];
    return { book: due.book, said: [...read3.said, ...brought], stood, brought };
  });
  const shown2 = !isOpen2 && (store.isKept || !told2.last) ? [...greeted, ...store.isKept ? [] : [UNKEPT]] : [];
  return { said, ...shown2.length ? { shown: shown2.join("\n") } : {} };
}
async function onModel(hook) {
  const { to_model: to } = hook.input;
  if (typeof to === "string" && to) await hook.store.edit((was) => ({ ...was, model: to, other: null, isResumed: false }));
  return null;
}
async function onOpen(hook) {
  const { store, host: { env: { CLAUDE_PID: process2 = null } }, input: { source }, model, effort } = hook;
  await store.sweep(hook.now);
  const isBranch = source === "fork" && !!model;
  const last = process2 && (source === "clear" || isBranch) ? await store.before(process2) : null;
  await store.edit((was) => {
    const from = isBranch && last ? last : was;
    return {
      ...from,
      process: process2,
      model: model ?? last?.model ?? from.model,
      other: model ? OPUSPLAN : last?.other ?? null,
      effort: effort ?? last?.effort ?? from.effort,
      // Started with --resume or --continue, a session may run on another model than before, and this hook isn't told which.
      isResumed: source === "resume" && !model
    };
  });
  return null;
}
async function onCommand(hook) {
  const name = String(hook.input.command_name ?? "");
  const refused2 = await startsSkill(hook, name);
  if (refused2) return { deny: refused2 };
  if (name !== ROUTE) return null;
  const found = await look(hook);
  const about = aroundOf(hook, found);
  const calls = await Promise.all([.../* @__PURE__ */ new Set([...AGENTS, ...found.setup.reg.data.rules.keys()])].map(async (agent) => ({
    ...about,
    agent,
    toolInput: { subagent_type: agent, prompt: "", description: "" },
    definition: await found.define(agent),
    kind: "subagent",
    last: null
  })));
  return { said: [`Model Router's policy here:

${policyText(found.setup, about, calls)}`] };
}
async function onSkill(hook) {
  const { tool_input: toolInput } = hook.input;
  const refused2 = isDict(toolInput) && typeof toolInput.skill === "string" ? await startsSkill(hook, toolInput.skill.replace(/^\//, "")) : null;
  return refused2 ? { deny: refused2 } : null;
}
async function onCompact(hook) {
  if (hook.agentId) return null;
  const { setup } = await look(hook);
  await hook.store.edit((was) => ({ ...seen(hook, was), isOpen: true, book: guided(unbriefed(was.book), setup), stood: null, brought: [] }));
  const guide = guideNote(setup);
  return guide ? { said: [guide] } : null;
}
async function isLimited({ host: { env: { CLAUDE_PID = "" } }, input: { transcript_path } }) {
  const run = async ([command, ...args]) => await printed(command, args) ?? "";
  const [started2, { prompts }] = await Promise.all([startedAs(CLAUDE_PID, run), logOf(transcript_path)]);
  const { turns, usd } = limitsIn(started2, prompts);
  return Math.min(turns, usd) < Infinity;
}
async function onStop(hook) {
  const { host: { env: { CLAUDE_CODE_ENTRYPOINT: from = "" } }, input: { background_tasks }, agentId } = hook;
  if (agentId) return null;
  const found = await look(hook);
  const tasks = (Array.isArray(background_tasks) ? background_tasks : []).filter(isDict);
  const mates = tasks.some(({ type }) => type === "teammate") ? Object.entries(found.session.mates) : [];
  const isAlone = ALONE.test(from);
  const isBusy = mates.some(([, { isWorking }]) => isWorking) || tasks.some(({ type }) => !["shell", "monitor", "teammate"].includes(String(type)));
  const working = /* @__PURE__ */ new Set([...tasks.map(({ id }) => id), ...mates.map(([id]) => id)]);
  const isOver2 = (id) => !isBusy && !working.has(id);
  const left = Object.keys(found.session.book.runs.out).filter(isOver2);
  await Promise.all(left.map((id) => endsUntold(hook, { ...Object.hasOwn(found.session.sent, id) ? { call: id } : { agentId: id }, isBack: false, calls: 0 })));
  const session = left.length ? await hook.store.load() : found.session;
  const isPaused = isBusy || isAlone && isUnchecked(session.book.work) && await isLimited(hook);
  const checks = isPaused ? [] : await withOwnChecks(hook, session);
  const own2 = await ownAfter(hook, session);
  const said = await tell(hook, (was) => {
    const book = counting(was, checks);
    const runs2 = without(book.runs, Object.keys(book.runs.out).filter(isOver2));
    return { ...atStop({ ...book, runs: runs2 }, found.world.options, isPaused, hook.now), ...own2, ...isBusy ? {} : { forks: false } };
  });
  return hook.store.isKept ? { said: atEnd(said, !isAlone) } : null;
}

// classic/events.ts
var MOST3 = 1e4;
var EVENTS = {
  agent: [beforeAgent, "PreToolUse"],
  skill: [onSkill, "PreToolUse"],
  step: [onStep, "PreToolUse"],
  stages: [beforeWorkflow, "PreToolUse"],
  message: [beforeMessage, "PreToolUse"],
  answered: [afterAgent, "PostToolUse"],
  failed: [afterFailure, "PostToolUseFailure"],
  workflow: [afterWorkflow, "PostToolUse"],
  started: [agentStarts, "SubagentStart"],
  stopped: [agentStops, "SubagentStop"],
  prompt: [onPrompt, "UserPromptSubmit"],
  command: [onCommand, "UserPromptExpansion"],
  stop: [onStop, "Stop"],
  compacted: [onCompact, "SessionStart"],
  opened: [onOpen, "SessionStart"],
  switched: [onModel, "PostModelSwitch"]
};
function written(answer2, name, isOver2) {
  const { deny, updated, said = [], shown: shown2 } = answer2 ?? {};
  if (deny !== void 0 && name !== "PreToolUse") return { decision: "block", reason: name === "UserPromptExpansion" ? unmarked(deny) : deny };
  const own2 = {
    ...deny === void 0 ? {} : { permissionDecision: "deny", permissionDecisionReason: deny },
    ...updated ? { updatedInput: updated } : {},
    ...said.length ? { additionalContext: said.join("\n\n").slice(0, MOST3) } : {}
  };
  const out = { ...isOver2 && deny !== void 0 ? { continue: false, stopReason: deny } : {}, ...shown2 ? { systemMessage: unmarked(shown2) } : {}, ...Object.keys(own2).length ? { hookSpecificOutput: { hookEventName: name, ...own2 } } : {} };
  return Object.keys(out).length ? out : null;
}
async function answer(event, input, host2, now = Date.now(), tell3 = () => {
}) {
  const [run, name] = EVENTS[event] ?? [];
  if (!run || !name || !isDict(input)) throw new Error(`no event ${event} with this input`);
  const form = (given2) => written(given2, name, event === "step");
  return form(await run(await hookOf(host2, input, now, (given2) => tell3(form(given2)))));
}

// classic/main.ts
var LEFT2 = 1e3;
var DEADLINE = 5e3;
var workFolder = process.argv.length > 3 ? process.argv[2] : void 0;
if (workFolder) {
  if (parseInt(process.versions.node) < 18) process.exit(1);
  try {
    process.chdir(workFolder);
  } catch {
  }
}
var host = {
  env: process.env,
  platform: process.platform,
  uid: process.getuid?.() ?? null,
  managed: managedFolder(process.platform),
  home: homedir(),
  plugin: dirname6(dirname6(fileURLToPath(import.meta.url))),
  until: DEADLINE - LEFT2
};
var told;
function tell2(out) {
  if (out) told ??= new Promise((done) => process.stdout.write(`${JSON.stringify(out)}
`, done));
}
async function giveUp(why) {
  process.stderr.write(`Model Router: ${why instanceof Error ? why.stack : why}
`);
  await told;
  process.exit(told ? 0 : workFolder ? 70 : 1);
}
var timer = setTimeout(giveUp, DEADLINE - performance.now(), "no answer in time");
try {
  const parts = [];
  for await (const part of process.stdin) parts.push(part);
  tell2(await answer(process.argv.at(-1) ?? "", JSON.parse(Buffer.concat(parts).toString("utf8")), host, Date.now(), tell2));
} catch (error) {
  await giveUp(error);
}
clearTimeout(timer);
