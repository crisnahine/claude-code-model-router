// What the routing core reads and answers. The core does no I/O: an adapter gathers the facts and acts on the decision.
import type { Asks } from './lean'
import type { Level, LevelSpec } from './levels'
import type { Registry } from './registry'

export type Model = { name: string; strength: number; cost?: number | null; project: boolean; twins: readonly string[]
  climbs?: string // the effort from which a redo goes to the next stronger model
  starts?: string } // the effort that agent_effort holds no agent on it under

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
}

export type Definition = {
  source?: string
  name?: string
  model?: string | null
  inherits?: boolean
  effort?: string | null
  unread?: boolean // a stand-in for a file no reader could read
  isPast?: boolean // the same, where its project has more agent files than are looked at
  modelUnread?: boolean // a file whose `model` value couldn't be read
  among?: readonly string[] // with either of these, the only models that its text can name
  passed?: string | null // the model its file names, passed over since nothing here can place it
  effortUnread?: boolean // the same of its `effort`
  asks?: Asks // what its file asks of Claude Code's own skills
  isLost?: boolean // nothing tells for sure whose file it is: `source` is the likely one, or with no file found the one that is trusted least
}

/** Where settings run a name on another family's model than its own: that family, the setting that does it, and for the names a project's settings
 *  move, the family without them. `unranked`: those that run as a name nobody can place, with that name, for which the family only stands in. `unsure`: the
 *  weakest family that an alias may run on, where entries of modelOverrides leave more than one and nothing here tells which. */
export type Moves = {
  runs: ReadonlyMap<string, string>
  movedBy: ReadonlyMap<string, string>
  unranked: ReadonlyMap<string, string>
  projectMoves: ReadonlyMap<string, string>
  unsure: ReadonlyMap<string, string>
}

/** The run a marked redo climbs from. `as` is the alias that its call or file named, where another model answered: empty for
 *  any other name, which tells nothing of an alias. `isMoved`: something unseen here sent every request for `as` on to `model`. */
export type Earlier = { level?: string | null; model?: string | null; as?: string; isMoved?: boolean; effort?: string | null; noEffort?: boolean; inherited?: boolean; isRedo?: boolean }

export type Facts = Moves & {
  byVariable: Moves // the same for a name in a variable, which goes by its pin in a conversation of its own family too
  agent: string
  toolInput: Readonly<Record<string, unknown>>
  usable: readonly string[] // weakest first
  closed: ReadonlySet<string> // families availableModels and deniedModels close
  opened: ReadonlyMap<string, string> // a family whose alias they close, with the exact ID that opens it for this call
  closedByProject: ReadonlySet<string> // those of them that only a project's settings close
  blocked: ReadonlySet<string> // names the lists block, as named, but for a family's own
  listed: ReadonlySet<string> // a closed family whose exact ID a project's rule names and the lists permit
  definition: Definition | null
  parent: string | null // the model an agent without one inherits
  parentId: string | null // the ID of that model, where one tells its family
  isOwnName: boolean // that model has a name that tells no family, as at a gateway, where Claude's own names may not work
  earlier: Earlier | null
  onRecord: boolean // false when `earlier` is what a marked redo would run at unmarked, not a finished run
  redoes: Level | null // the level of the run a redo that runs as named redoes
  firstRun: string | null // the effort that a first run of an agent's own call would have on its conversation's model, the least of a redo there
  teammate: boolean
  workflow: boolean
  sessionEffort: string | null
  spawnerEffort: string | null
  turnEffort: string | null
  effortCaps: ReadonlyMap<string, string> // maxEffortLevel per registry model
  takes: ReadonlyMap<string, string> // the most effort the agent takes over on each model, and as '' on one nobody can place; empty where it takes all, as where somebody chose its effort or may have
  saved: ReadonlyMap<string, string | null> | null // the most effort the settings may save for the version of each model that runs; null with the mod, whose least leaves a request that has more
  isOtherVersion: boolean // the call runs another version of the model that `parent` is of, by an exact ID
  isSame: boolean // where the agent runs on `parent`, that is for sure its conversation's own version
  isGuessed: boolean // nothing tells for sure that the conversation runs on `parent`
  effortLock: string | null // lockedEffortLevel
  managed: ReadonlySet<string> // the model variables managed settings set
  policyUnread: boolean
  unplaced?: string | null // the user's own CLAUDE_CODE_SUBAGENT_MODEL, where nothing places its name and no limit or list asks what it is
  projectPins: ReadonlySet<string> // the model and effort variables a project's settings set
  bound: string | null // the most a call may run on where nobody outside the project chose more; null with a max_tier, which holds every call
  session: string | null // the main session's model
  opensNoOther: boolean // availableModels names no model but the conversation's or the session's own
  asked: readonly string[] // the models the person's own words named in this conversation
  hasOldHaiku: boolean // `haiku` runs one older than 5.5 here, as at a cloud provider, or the conversation's model
  unread: readonly string[] // project settings files no reader could read
  whose: ReadonlyMap<string, string> // the file of a project's that holds each model setting, in words
}

/** One call as it is decided: what is known of it, the models, and what the user set. */
export type Case = { facts: Facts; reg: Registry; settings: Settings }

/** What decided where a call ended, set where `reason` is, which says it in full. The first kinds chose the model, the next ones moved the call off
 *  the one chosen, `up` and `same` are a redo's, and the last left it as it came. `on` is the limit, or the model that is closed, rests or runs as another. */
export type Because = {
  kind: 'call' | 'rule' | 'agent' | 'finder' | 'caller' | 'past' | 'claude' | 'variable' | 'force' | 'stage'
    | 'cap' | 'floor' | 'short' | 'closed' | 'rests' | 'moved' | 'project' | 'up' | 'same'
    | 'spared' | 'off' | 'none' | 'unplaced' | 'unread' | 'settings' | 'unknown'
  on?: string
}

export type Decision = {
  action: 'keep' | 'rewrite' | 'deny'
  model: string | null
  effort: string | null
  level: Level | null
  source: 'caller' | 'rule' | 'pin' | 'router' | null
  was: string | null // the model it would run on untouched
  reason: string
  because: Because | null // null for a refusal
  escalatedFrom: Level | null
  version: string | null // an exact model ID the caller, the agent or the user's rule named
  held: string | null // what a project's rule asked for that this call didn't take, and why
  noStep: boolean // a redo that gets no more than the run it redoes
  isHeld: boolean // nobody chose its effort, and `effort` is the most it takes over from the session
  isFloor: boolean // `effort` is that of a rule's level, which the agent may run over
  bound: string | null
  noModel: boolean // the call goes out with no model and runs on the session's
}

export type Levels = ReadonlyMap<Level, LevelSpec>
