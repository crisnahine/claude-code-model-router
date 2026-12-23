// What the routing core reads and answers. The core does no I/O: an adapter gathers the facts and acts on the decision.
import type { Level, LevelSpec } from './levels'

export type Model = { name: string; strength: number; cost?: number | null; project: boolean; twins: readonly string[] }

/** What an override file says about one agent. The user's `model` and `route` apply in full and its `level` is a floor;
 *  a project's only raises: `floor`, and a `suggested` model no weaker than the call's own. */
export type Rule = { model?: string | null; level?: Level | null; route?: boolean | null; floor?: Level | null; suggested?: string | null }

export type Settings = {
  mode: string
  cap: string | null // max_tier
  floor: string | null // min_tier
  subagentModel: string | null // CLAUDE_CODE_SUBAGENT_MODEL
  force: boolean // CLAUDE_CODE_SUBAGENT_MODEL_FORCE
  subagentEffort: string | null // CLAUDE_CODE_SUBAGENT_EFFORT
  workflowModel: string | null // CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL
  effortLevel: string | null // CLAUDE_CODE_EFFORT_LEVEL
  own: ReadonlyMap<string, string> // those of the variables above that the person's user settings set
  provider: string | null // null is the Anthropic API
}

export type Definition = {
  source?: string
  name?: string
  model?: string | null
  inherits?: boolean
  effort?: string | null
  tools?: readonly string[] | null
  disallowed?: readonly string[] | null
  memory?: unknown
  unread?: boolean // a stand-in for a file no reader could read
  modelUnread?: boolean // a file whose `model` value couldn't be read
}

/** The run a marked redo climbs from. */
export type Earlier = { level?: string | null; model?: string | null; effort?: string | null; noEffort?: boolean; inherited?: boolean }

export type Facts = {
  agent: string
  toolInput: Readonly<Record<string, unknown>>
  usable: readonly string[] // weakest first
  closed: ReadonlySet<string> // families availableModels and deniedModels close
  blocked: ReadonlySet<string> // names outside the registry the lists block, as named
  doubtful: ReadonlySet<string> // names outside the registry the lists may block
  listed: ReadonlySet<string> // a closed family whose exact ID a project's rule names and the lists permit
  definition: Definition | null
  parent: string | null // the model an agent without one inherits
  near: string | null // the family of the conversation the call comes from
  earlier: Earlier | null
  onRecord: boolean // false when `earlier` is what a marked redo would run at unmarked, not a finished run
  redoes: Level | null // the level of the run a redo that runs as named redoes
  teammate: boolean
  workflow: boolean
  sessionEffort: string | null
  spawnerEffort: string | null
  turnEffort: string | null
  effortCaps: ReadonlyMap<string, string> // maxEffortLevel per registry model
  effortLock: string | null // lockedEffortLevel
  lagging: ReadonlySet<string> // families whose alias runs an older model here
  unsure: ReadonlySet<string> // families whose alias may run an older or a later model
  heldOut: ReadonlySet<string> // those of `closed` whose call would run past the cap
  managed: ReadonlySet<string> // the model variables managed settings set
  policyUnread: boolean
  projectPins: ReadonlySet<string> // the model and effort variables a project's settings set
  bound: string | null // with no max_tier, the most a call may run on
  session: string | null // the main session's model
  asked: string | null // the strongest model the person's prompt asked for
  sentBare: boolean | null
  projectLevels: ReadonlyMap<string, readonly [string | null, string | null]>
  runs: ReadonlyMap<string, string> // a name that runs on another family's model
  movedBy: ReadonlyMap<string, string> // the setting that moves each of them
  projectMoves: ReadonlySet<string>
  start: string | null
  unread: readonly string[] // project settings files no reader could read
}

export type Decision = {
  agent: string
  action: 'keep' | 'rewrite' | 'deny'
  model: string | null
  effort: string | null
  level: Level | null
  source: 'caller' | 'rule' | 'pin' | 'router' | null
  was: string | null // the model it would run on untouched
  reason: string
  escalatedFrom: Level | null
  version: string | null // an exact model ID the caller, the agent or the user's rule named
  held: string | null // what a project's rule asked for that this call didn't take, and why
  noStep: boolean // a redo with nothing stronger usable and no effort to gain
  bound: string | null
  noModel: boolean // the call goes out with no model and runs on the session's
}

export type Levels = ReadonlyMap<Level, LevelSpec>
