// One run of an agent: the note it starts with, and once it stops, what its transcript shows it did.
import { readdir, readFile, realpath, stat } from 'node:fs/promises'
import { basename, dirname, join, resolve } from 'node:path'
import { isOfOne, movedOutside, ranOn, ranText, standsOf, stoppedText, toldOutside, wakesText } from '../hooks/core/after'
import { loose } from '../hooks/core/agents'
import { later } from '../hooks/core/book'
import type { Book } from '../hooks/core/book'
import { sawPass, settles, verdictOn } from '../hooks/core/checks'
import type { Verdict } from '../hooks/core/checks'
import { bare, isSame as isSameModel, TIERS } from '../hooks/core/ids'
import { hookNotice, skillsNote, startNote } from '../hooks/core/notes'
import { taskOf } from '../hooks/core/call'
import { lazy } from '../hooks/core/lists'
import { leftAlone } from '../hooks/core/pick'
import { ended, requested, started, switched, without } from '../hooks/core/records'
import { checked, edited, EDITS, isCode, isMemory, isReviewer, isWork, LOOKS, namedIn, noPrograms, shellLine, SHELLS, unsettled, wrote } from '../hooks/core/work'
import type { Work } from '../hooks/core/work'
import { isDict } from '../hooks/core/text'
import type { Setup } from '../hooks/core/setup'
import type { Dict } from '../hooks/core/text'
import { hookModels, isSame, joined, pathIn, slashed, under } from '../hooks/core/world'
import { agentOf } from './calls'
import { failedIn, late, logOf, resolvedFor, TAIL } from './log'
import type { Log, Step } from './log'
import { endOf, projectOf } from './machine'
import type { Host, Place } from './machine'
import { look, under as asOn } from './scene'
import type { Answer, Hook, Look } from './scene'
import { kept } from './store'
import type { Away, End, Sent, Session } from './store'

const READS = /^(?:\s*$|\s*(?:cat|head|tail|ls|pwd|wc|grep|rg|git\s+(?:status|diff|log|show))\b[^>;&|`$]*$)/ // a row of a command that surely changes nothing
const MOST = 200 // changed files of one run that are kept
const LOOKED = 20_000 // files whose time is read for that, which takes a tenth of a second
const SIBLINGS = 20 // other agents' transcripts looked at
const FOLDERS = 1_000 // folders of transcripts looked through, of which each workflow has one
const LINE = 4_000 // characters of a check in the background that is kept for the agent's next run
const SLACK = 20 // ms a file's time and a transcript's may lie apart
const LONGEST = 120_000 // ms that Claude Code lets a command run which names no time of its own

/** The type a teammate was started as, null for any other agent. Its hooks carry its name, which Claude Code numbers where that is taken
 *  (`mate-2`), and the first of them may run before the call's own hook has the agent's id. */
function mateType({ mates, sent }: Session, agentId: string | null, name: string): string | null {
  if (!agentId?.startsWith(`a${name}-`)) return null
  const call = Object.values(sent).reverse().find(({ given }) => given.name === name || name.replace(/-\d+$/, '') === given.name)
  return mates[agentId]?.type ?? (call ? agentOf(call.given) : null)
}
/** The record with a teammate at its turn or done with it. */
const atWork = (was: Session, agentId: string, type: string | null, isWorking: boolean): Session =>
  (type === null ? was : { ...was, mates: kept(was.mates, agentId, { type, isWorking }) })

/** The calls that an agent of this type can be the one of as it starts. */
const callsOf = ({ sent, book }: Session, agentId: string | null, name: string): [string, Sent][] =>
  Object.entries(sent).filter(([id, one]) => (one.agentId ? one.agentId === agentId : agentOf(one.given) === name && (name === 'fork' || Object.hasOwn(book.runs.out, id))))
/** Whether one of them waits for it. No hook tells of a call that another one refused. */
async function isCalled({ input, agentId }: Hook, session: Session, name: string): Promise<boolean> {
  const calls = callsOf(session, agentId, name).map(([id]) => id)
  const failed = calls.length ? failedIn(await logOf(input.transcript_path, 0, TAIL)) : []
  return calls.some(id => !failed.includes(id))
}

/** Whether the brief of the agent that starts has the principle. Where several calls wait nothing tells which is its own, so each has to have it.
 *  One such call is then taken, or the next agent of the type, which can be a skill's or a workflow's, would pass for it. */
async function isTold({ store, input, agentId }: Hook, session: Session, name: string): Promise<boolean> {
  const waits = (was: Session): [string, Sent][] => callsOf(was, agentId, name).filter(([, one]) => one.agentId || !one.takenBy || one.takenBy === agentId)
  if (!waits(session).some(([, one]) => one.isTold)) return false
  const failed = failedIn(await logOf(input.transcript_path, 0, TAIL))
  let all = false
  await store.edit(was => {
    const left = waits(was).filter(([id]) => !failed.includes(id))
    const taken = left.find(([, one]) => one.isTold)
    all = !!taken && left.every(([, one]) => one.isTold)
    return taken ? { ...was, sent: { ...was.sent, [taken[0]]: { ...taken[1], takenBy: agentId! } } } : was
  })
  return all
}

export async function agentStarts(hook: Hook): Promise<Answer> {
  const { store, agentId } = hook
  const { world: { options: { mode, verifyGate } }, session } = await look(hook)
  const name = String(hook.input.agent_type ?? '')
  const type = mateType(session, agentId, name)
  if (agentId && type !== null) await store.edit(was => atWork(was, agentId, type, true))
  // One that a message continues: a redo of its task climbs from this run too, once its end tells what it ran at.
  const isContinued = !!agentId && !!session.ends[agentId]
  const about = isContinued && type === null ? await aboutAgent(agentsIn(hook), agentId) : null
  if (about && agentId) await store.edit(was => ({ ...was, book: { ...was.book, runs: started(was.book.runs, agentId, { task: taskOf(name, { description: about.description }) }) } }))
  // The agent of a skill has the skill's own text for its brief, and the mod isn't told of its start. No call names it, so it goes on record here:
  // where nothing tells of its end, `Stop` looks for its work.
  const isSkills = session.forks && type === null && !isContinued && !await isCalled(hook, session, name)
  if (isSkills) await store.edit(was => ({ ...was, forks: false, book: { ...was.book, runs: started(was.book.runs, agentId!, { task: null }) } }))
  if (mode !== 'auto' || name === 'fork' || isContinued) return null
  const note = isSkills ? skillsNote(name) : startNote(type ?? name, verifyGate, await isTold(hook, session, type ?? name))
  return note ? { said: [note] } : null
}

const fileOf = ({ input }: Step): string | null => {
  const path = input.file_path ?? input.notebook_path
  return typeof path === 'string' ? path : null
}
const editsIn = (steps: readonly Step[]): Step[] => steps.filter(step => EDITS.includes(step.tool) && !step.isError && fileOf(step))

type Change = { path: string; at: number } // a project file, by its path under the root
type Within = (path: string) => Promise<string | null>
/** A path with links followed. For one that is gone, that of the nearest folder above it that is still there. */
async function real(path: string): Promise<string> {
  const [own, folder] = [resolve(path), dirname(resolve(path))]
  return slashed(await realpath(own).catch(async () => (folder === own ? own : join(await real(folder), basename(own)))))
}

/** Where the conversation or the agent a hook comes from works, with links followed. `root` is the project's: its working copy's, else the
 *  folder the session started in. `own` is the copy the agent changes, another one for an agent in a worktree of its own. A worktree outside
 *  the project is that agent's project. `within` gives the path of a file under `root`, null for one outside. */
type Project = { root: string; own: string; isApart: boolean; within: Within }
async function project({ host, input, place, agentId }: Hook): Promise<Project> {
  const copyOf = async ({ near, main }: Pick<Place, 'near' | 'main'>): Promise<string[]> => Promise.all([near.at(-1)!, main ?? near.at(-1)!].map(real))
  const [top, main] = await copyOf(place) as [string, string]
  const [other, otherMain] = agentId && typeof input.cwd === 'string' ? await copyOf(await projectOf(host, input.cwd)) as [string, string] : [top, main]
  const isApart = isSame(otherMain, main) && !isSame(other, top)
  const own = isApart ? other : top
  const root = under(own, top) === null ? own : top
  return { root, own, isApart, within: async path => under(await real(pathIn(root, path)), root) || null }
}

/** The project files the log's file tools wrote. */
async function writesIn(log: Log, within: Within): Promise<Change[]> {
  const found = await Promise.all(editsIn(log.steps).map(async step => ({ path: await within(fileOf(step)!), at: step.end })))
  return found.filter((one): one is Change => one.path !== null && !isMemory(one.path))
}

type Ran = Step & Verdict
type Open = Away[string] & { ran?: Ran } // `ran` for one of this log
type Checks = { found: Ran[]; passed: number[]; away: Map<string, Open> }
/** The check commands in the log. To run a file that was written since the last check, in this log (`writes`) or before it, is a check too,
 *  though not of what that run writes itself: `isAnyway` tells those apart that are a check whatever was written. `away` are those in the
 *  background until the end of their output was read, with those that an earlier run of the agent left there (`left`): of these `passed` says
 *  when they started. */
async function checksIn({ host, input }: Hook, { steps }: Log, root: string, writes: readonly Change[], work: Work, left: Away = {}): Promise<Checks> {
  const [found, changed, folders]: [Ran[], Set<string>, Map<string, string>] = [[], new Set(unsettled(work).map(path => joined(root, path))), new Map()]
  const [away, passed] = [new Map<string, Open>(Object.entries(left)), [] as number[]]
  // In the order things ran, so one set grows with the files: a run can hold thousands of commands.
  const inOrder = [...writes].sort((a, b) => a.at - b.at)
  let next = 0
  for (const step of [...steps].sort((a, b) => a.at - b.at)) {
    const { tool, input: { command }, cwd, output, at } = step
    for (const [id, { check, at: started, ran }] of LOOKS.includes(tool) ? away : []) {
      if (!sawPass(check, id, String(fileOf(step) ?? command), output)) continue
      away.delete(id)
      if (ran) ran.isPassed = true
      else passed.push(started)
    }
    if (!SHELLS.includes(tool) || typeof command !== 'string') continue
    for (; next < inOrder.length && inOrder[next]!.at <= at; next++) changed.add(joined(root, inOrder[next]!.path))
    const folder = cwd || String(input.cwd ?? root)
    if (!folders.has(folder)) folders.set(folder, await real(folder))
    const where = { cwd: folders.get(folder)!, root, home: slashed(host.home), changed }
    const verdict = verdictOn(command, step, where)
    if (!verdict) continue
    const ran = { ...step, ...verdict }
    found.push(ran)
    if (ran.away) away.set(ran.away, { check: ran.check, at, ran })
    if (ran.isPassed) changed.clear()
  }
  return { found, passed, away }
}

/** Of Git's own variables those that say where the repository and its settings lie. A project's `env` can set any, and `GIT_CONFIG` hides the settings
 *  from `git config` alone, so that a filter they name would go unseen and run. */
const PLACES = /^GIT_(?:DIR|WORK_TREE|COMMON_DIR|CEILING_DIRECTORIES|DISCOVERY_ACROSS_FILESYSTEM|CONFIG_\w+)$/i
/** What the look gives Git: of the variables that start with `GIT_` only those, and its own. No protocol is allowed, since an
 *  older Git doesn't know the variable that keeps it from fetching what a partial clone lacks. */
const forGit = (): NodeJS.ProcessEnv => ({ ...Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^GIT_/i.test(name) || PLACES.test(name))),
  GIT_OPTIONAL_LOCKS: '0', GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: '', NOTHING: '' })

/** What Git lists in the folder `at`, or null where it can't, as where that is no working copy. A slow one ends in time for the hook to keep its record. */
const listed = async ({ until = Infinity }: Host, at: string, ...args: string[]): Promise<string[] | null> => {
  const { error, out } = await endOf('git', ['-C', at, ...args, '-z'], { timeout: Math.max(1, Math.floor(Math.min(4_000, until - performance.now()))), env: forGit() })
  return error ? null : out.split('\0').filter(Boolean)
}

/** The changed files of the working copy `own`, with those that commits since `since` hold, without those a build or an install made. Code
 *  comes first, since the list can be cut. Git doesn't look inside a repository in there, whose own settings can name programs too. */
async function changedIn(host: Host, own: string, since: number): Promise<string[]> {
  const settings = await listed(host, own, 'config', '--list', '--name-only')
  if (!settings) return []
  const [rows, commits] = await Promise.all([listed(host, own, ...noPrograms(settings), 'status', '--porcelain=v1', '--untracked-files=all', '--no-renames', '--ignore-submodules=dirty'),
    listed(host, own, 'log', `--max-age=${Math.floor(since / 1000)}`, '--no-show-signature', '--name-only', '--no-renames', '--format=')])
  const open = (rows ?? []).filter(row => !row.slice(0, 2).includes('D') && isWork(row.slice(3), row.startsWith('??'))).map(row => row.slice(3))
  return [...new Set([...open, ...(commits ?? []).filter(path => isWork(path, false))])].sort((a, b) => Number(isCode(b)) - Number(isCode(a)))
}

/** The files under the `folder` of the agents that `fits` by name, at any depth: a workflow's have a folder of their own below that of the others. Node.js
 *  knows `recursive` for this only since 18.17, and before it passes over the word. */
async function filesIn(folder: string, fits: (name: string) => boolean): Promise<string[]> {
  const [found, folders]: [string[], string[]] = [[], [folder]]
  for (const at of folders) for (const entry of await readdir(at, { withFileTypes: true }).catch(() => [])) {
    if (fits(entry.name)) found.push(join(at, entry.name))
    else if (entry.isDirectory() && folders.length < FOLDERS) folders.push(join(at, entry.name))
  }
  return found
}

/** What went on beside an agent since `since`: the writes of the file tools of the main conversation and of other agents, also those still
 *  under way, and the main conversation's shell commands. */
async function besides({ input }: Hook, since: number): Promise<{ edits: Step[]; commands: Step[] }> {
  const own = String(input.agent_transcript_path)
  const folder = /^(.*[\\/]subagents)[\\/]/.exec(own)?.[1] ?? dirname(own)
  const others = (await filesIn(folder, name => name.endsWith('.jsonl'))).filter(path => path !== own)
  const live = await Promise.all(others.map(async path => ({ path, at: await stat(path).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const paths = live.filter(({ at }) => at >= since).sort((a, b) => b.at - a.at).slice(0, SIBLINGS).map(({ path }) => path)
  const calls = (await Promise.all([input.transcript_path, ...paths].map(path => logOf(path, since, TAIL)))).map(({ steps, underWay }) => [...steps, ...underWay])
  return { edits: calls.flatMap(editsIn), commands: changers(calls[0]!) }
}

/** The shell commands that may have changed a file. */
const changers = (steps: readonly Step[]): Step[] => steps.filter(({ tool, input: { command } }) => SHELLS.includes(tool) && !String(command).split('\n').every(row => READS.test(row)))
const isDuring = ({ at }: Change, step: Step): boolean => at >= step.at - SLACK && at <= step.end + SLACK
const named = new WeakMap<Step, (path: string) => boolean>()
/** Whether a command names a file. Many files are looked up in one command, which can be long. */
function isNamed(step: Step, path: string): boolean {
  const names = named.get(step) ?? namedIn(String(step.input.command))
  named.set(step, names)
  return names(path)
}
/** Whether the command of a check names the file it changed, which it then did first. */
const isBefore = (file: Change, step: Step): boolean => isDuring(file, step) && isNamed(step, file.path)

/** The project files the agent's shell changed: those whose time lies inside one of its commands, that no file tool wrote then and that no
 *  command of the main conversation's names, run at that time. Such a command runs in the project's copy, so it changed no file in another. */
async function byItsShell(hook: Hook, log: Log, { root, own, isApart, within }: Project): Promise<Change[]> {
  const ran = changers([...log.steps, ...log.underWay])
  if (!ran.length) return []
  const files = await Promise.all((await changedIn(hook.host, own, log.startedAt)).slice(0, LOOKED).map(async path =>
    ({ path: under(joined(own, path), root)!, at: await stat(join(own, path)).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const inside = files.filter(file => file.at >= log.startedAt - SLACK && ran.some(step => isDuring(file, step))).slice(0, MOST)
  if (!inside.length) return []
  const { edits, commands } = await besides(hook, log.startedAt)
  const byTools = await Promise.all([...editsIn(log.steps), ...edits].map(async step => ({ step, path: await within(fileOf(step)!) })))
  return inside.filter(file => !byTools.some(({ step, path }) => path === file.path && isDuring(file, step)) && (isApart || !commands.some(step => isDuring(file, step) && isNamed(step, file.path))))
}

/** The folder of the transcripts of this session's agents. */
const agentsIn = ({ input }: Hook): string => join(String(input.transcript_path ?? '').replace(/\.jsonl$/, ''), 'subagents')
/** What Claude Code keeps of an agent beside its transcript; null where nothing can be read there. */
async function aboutAgent(folder: string, agentId: string): Promise<Dict | null> {
  const found: unknown = await readFile(join(folder, `agent-${agentId}.meta.json`), 'utf8').then(JSON.parse).catch(() => null)
  return isDict(found) ? found : null
}

/** Where the transcript of an agent at work lies, with what Claude Code keeps beside it. That stands there as the agent starts. The transcript itself came up
 *  to 20 ms after the hook of the first tool call had looked for it (measured on 2.1.355 and 2.1.358). */
const ownFiles = (folder: string, agentId: string): Promise<{ path?: string; about: Dict | null }> => late(async () => {
  const [one] = await filesIn(folder, name => name === `agent-${agentId}.meta.json` || name === `agent-${agentId}.jsonl`)
  return one ? { path: join(dirname(one), `agent-${agentId}.jsonl`), about: await aboutAgent(dirname(one), agentId) } : { about: null }
}, ({ about }) => !!about)

/** The agents of a session, each with what Claude Code keeps of it. */
type Kept = { id: string; about: Dict }
async function keptIn(folder: string): Promise<Kept[]> {
  const ids = (await readdir(folder).catch(() => [])).flatMap(name => /^agent-([\w-]+)\.meta\.json$/.exec(name)?.[1] ?? [])
  const all = await Promise.all(ids.map(async id => ({ id, about: await aboutAgent(folder, id) })))
  return all.filter((one): one is Kept => !!one.about)
}
/** The agent that an Agent call started, null where none did. A call that failed doesn't say. */
const startedBy = async (folder: string, call: string): Promise<string | null> => (await keptIn(folder)).find(({ about }) => about.toolUseId === call)?.id ?? null

/** The log of a run that is over, once its last rows are there: those of the `calls` that Claude Code counted, or the one that closes it. */
async function wholeLog(path: string, since: number, calls = Infinity): Promise<Log> {
  return late(() => logOf(path, since), log => {
    const isTold = !!since && !log.startedAt // nothing came after the end that a hook told of
    return log.isOver || isTold || (log.steps.length >= calls && !log.underWay.length)
  })
}

/** What the call that started an agent went out with. A call that has answered is off the record, so what still counts of it stands at its agent's end. */
const sentBy = ({ sent, ends }: Session, agentId: string, call: unknown): End['sent'] =>
  (typeof call === 'string' ? sent[call] : undefined) ?? Object.values(sent).find(one => one.agentId === agentId) ?? ends[agentId]?.sent

/** Where a model stands outside the limits, null for one that is inside. */
const outsideOf = ({ setup, world, session }: Look, model: string): ReturnType<typeof toldOutside> => toldOutside(asOn(setup, setup.input.sessionModel), world, model, session.other)

/** Where the `model` of an agent `stands` outside, null also where the person's own rule leaves the agent alone or the router itself let its call go out on that.
 *  `about` reads what Claude Code keeps of it. The agents' files are searched last, and only for such a rule, since a repository can make that long. */
async function strayOf({ agentId }: Hook, found: Look, name: string, { model, stands }: { model: string; stands: string | null }, about: () => Promise<Dict | null>): Promise<string | null> {
  const { setup, world, session, nameOf, define } = found
  const { reg, input: { options: { cap } } } = setup
  const where = world.options.mode === 'auto' ? stands : null
  if (!where) return null
  const sent = sentBy(session, agentId!, (await about())?.toolUseId)
  // Above a cap a call goes out only where a model that is forced is kept. Any other went out before the cap was set or lowered, or was a fork's, which takes no model.
  const isLowered = !sent?.cap || reg.stronger(sent.cap, cap)
  if (sent?.asked && sent.asked === (setup.requestedAs(model) ?? model) && !(cap && reg.stronger(sent.asked, cap) && (isLowered || name === 'fork'))) return null
  if (![...reg.data.rules].some(([agent, { route }]) => route === false && loose(agent) === loose(name))) return where
  const agent = await nameOf(name)
  return leftAlone({ agent, definition: await define(agent) }, reg) ? null : where
}

/** The model that the last request of a transcript asked for. */
const lastAsked = ({ models }: Log): string | undefined => models.filter(one => one.isAsked).at(-1)?.name
/** Each of the names once, and `on` behind the others. */
const inOrder = (names: readonly string[], on: string | undefined): string[] => [...new Set([...names.filter(one => one !== on), ...(on ? [on] : [])])]

/** What the requests of a transcript ran on, by family where one is known. An answer names that itself, so no override moves it on. */
const ranIn = (setup: Setup, { models }: Log): string[] => models.map(({ name, isAsked }) => (isAsked ? ranOn(setup, name) : setup.ranFamily(name) ?? name))

/** Whether two names from `ranIn` say one model. A family that nothing here knows has only its ID, which an answer can spell otherwise than the request did. */
function isOne(setup: Setup, name: string, own: string): boolean {
  const newer = /claude-(?:\d{1,2}-)*([a-z]+)/.exec(bare(own))?.[1]
  return isSameModel(name, own, one => setup.ranFamily(one) ?? (newer && bare(one).includes(newer) ? newer : null))
}

/** The model that a call in the background said its agent would run on, null where nothing did. */
const startedOn = ({ sent }: Session, agentId: string): string | null => Object.values(sent).find(one => one.agentId === agentId)?.ranAs ?? null

/** An agent is about to use a tool. No hook hears of its model as it starts, but each call names the one that its last request went out on, after every
 *  setting and fallback had a say. One outside the limits stops here, whatever started it. */
export async function onStep(hook: Hook): Promise<Answer> {
  const { agentId, model, input: { agent_type: called } } = hook
  if (!agentId || !model || !called) return null
  const found = await look(hook)
  const { session } = found
  const files = lazy(() => ownFiles(agentsIn(hook), agentId))
  const name = mateType(session, agentId, String(called)) ?? String(called)
  const where = await strayOf(hook, found, name, { model, stands: outsideOf(found, model) }, async () => (await files()).about)
  const { machine: { lost: [error] }, world: { options: { mode } } } = found
  // hook.sh takes no answer for the word that the agent may stay, which nothing shows where Claude Code may have read a file that this didn't.
  if (!where && mode === 'auto' && error) throw error
  if (!where) return null
  const log = lazy(async () => logOf((await files()).path, session.ends[agentId]?.at ?? 0))
  const { setup, setup: { reg, input: { options: { floor } } } } = found
  const [now, from] = [ranOn(setup, model), startedOn(session, agentId)]
  // An Agent call goes out inside the limits. Where its agent runs under the floor from its first request, a policy that nothing here can read leaves no
  // more open, and the next one would run there too. Claude reads of it with the report.
  const isUnder = reg.has(now) && reg.stronger(floor, now) && typeof (await files()).about?.toolUseId === 'string'
  if (isUnder && [...(from ? [ranOn(setup, from)] : []), ...ranIn(setup, await log())].every(one => one === now)) return null
  const line = stoppedText(name, where)
  // Git and the logs that the record below takes can be slow, and nothing of them changes the answer.
  hook.tell({ deny: line })
  // No SubagentStop comes after this, so its run ends here. None of the calls it made with this one runs.
  await agentStops({ ...hook, input: { ...hook.input, agent_transcript_path: (await files()).path, last_assistant_message: undefined } }, false, { ...await log(), underWay: [] }, line, found)
  return { deny: line }
}

/** An agent's name or ID as Claude Code compares it: case and width don't count, and a blank is a dash (measured on 2.1.355 and 2.1.358). */
const address = (name: string): string => name.normalize('NFKC').trim().toLowerCase().replace(/\s+/g, '-')

/** The agent that a message to `to` reaches, null where none is known: the one with that ID, or the newest with that name, also after a message to an older
 *  one (measured on 2.1.355 and 2.1.358). */
async function reachedBy(folder: string, to: string, ends: Session['ends']): Promise<Kept | null> {
  const all = await keptIn(folder)
  const byId = all.find(({ id }) => address(id) === address(to))
  if (byId || Object.hasOwn(ends, to)) return byId ?? { id: to, about: {} }
  const named = all.filter(({ about: { name } }) => typeof name === 'string' && address(name) === address(to))
  const starts = named.length > 1 ? await Promise.all(named.map(async ({ id }) => (await logOf(join(folder, `agent-${id}.jsonl`))).startedAt)) : []
  return named[Math.max(0, starts.indexOf(Math.max(...starts)))] ?? null
}

const INHERIT = 'inherit' // what Claude Code keeps of a fork
/** The model that a message wakes an agent on, whatever a fallback did since: the one its call asked for, or the one that is forced on all but forks. INHERIT is
 *  the conversation's own, also where one is forced and none is named (measured on 2.1.355 and 2.1.358). */
function wakesOn({ force, subagentModel }: Setup['input']['options'], own: unknown): unknown {
  if (!force || own === INHERIT) return own
  const named = subagentModel?.trim()
  return !named || named.toLowerCase() === INHERIT ? INHERIT : named
}

/** Each model that this can be, with where it stands outside the limits or may by a project's settings. None where nothing tells the model. */
function wakesAt(found: Look, on: unknown): [model: string, stands: ReturnType<typeof outsideOf>][] {
  const { setup, world } = found
  const { sessionModel, nested } = setup.input
  // Sent by an agent, it is that of the turn which started or last woke the sender, and no file tells for sure which turn that was.
  if (on === INHERIT) return (nested ? TIERS : [sessionModel]).flatMap(one => (one ? [[one, outsideOf(found, one)]] : []))
  if (typeof on !== 'string') return []
  return [[on, setup.known(on) ? standsOf(asOn(setup, sessionModel), world, on).find(Boolean) ?? null : outsideOf(found, on)]]
}

/** Where an agent ran, by the `names` of its models, that went on another one than its `own` and never inside the limits. Null for any other: a setting that no
 *  file here holds may do that again. */
async function neverInside(setup: Setup, names: readonly string[], own: unknown, whereOf: (model: string) => Promise<string | null>): Promise<string | null> {
  const last = names.at(-1)
  if (!last || own === INHERIT || (typeof own === 'string' && isOfOne(setup, own, last))) return null
  const where = await whereOf(last)
  if (!where) return null
  const isOutside = await Promise.all(names.map(async name => isOne(setup, name, ranOn(setup, last)) || !!await whereOf(name)))
  return isOutside.every(Boolean) ? where : null
}

/** The models that an ended agent's runs were on, by its own log, for one that the record has forgotten. None for one at work, or where the log can't be read:
 *  its next tool call is then looked at all the same. */
async function namesLogged(folder: string, { id, about }: Kept): Promise<string[]> {
  const log = await logOf(join(folder, `agent-${id}.jsonl`))
  return about.finished || log.isOver ? inOrder(log.models.map(({ name }) => name), lastAsked(log)) : []
}

/** A message is about to go to an agent. One that would wake it outside the limits as they are now is refused. So is one to an agent that ran on another
 *  model than its own and never inside them: a setting that no file here holds may do that again. A request, such as to end, is no text and goes. */
export async function beforeMessage(hook: Hook): Promise<Answer> {
  const given = hook.input.tool_input
  if (!isDict(given) || typeof given.to !== 'string' || isDict(given.message)) return null
  const found = await look(hook)
  const { setup, session, world: { options } } = found
  if (options.mode !== 'auto' || !(options.cap || options.floor)) return null
  const folder = agentsIn(hook)
  const one = await reachedBy(folder, given.to, session.ends)
  if (!one) return null
  const { id, about } = one
  const called = String(about.agentType ?? '')
  const name = mateType(session, id, called) ?? called
  const whereOf = (model: string, stands = outsideOf(found, model)): Promise<string | null> => strayOf({ ...hook, agentId: id }, found, name, { model, stands }, async () => about)
  const on = wakesOn(setup.input.options, about.model)
  const wakes = await Promise.all(wakesAt(found, on).map(([model, stands]) => whereOf(model, stands)))
  const outside = (names: readonly string[]): Promise<string | null> => neverInside(setup, names, on === INHERIT ? on : about.model, name => whereOf(name))
  let where = wakes.find(Boolean)
  if (!where) {
    const end = session.ends[id]
    const names = end ? end.names ?? [] : await namesLogged(folder, one)
    where = await outside(names)
    // The log lacks a first request that failed, which the record has.
    const from = where && !end ? await resolvedFor(hook.input.transcript_path, id) : null
    if (from) where = await outside([from, ...names])
  }
  return where ? { deny: wakesText(name, where, on === INHERIT && setup.input.nested) } : null
}

/** Puts a run on record that no SubagentStop told of: that of an agent which failed, was stopped or ran out of turns (measured on 2.1.358). It
 *  goes by the agent's ID or, where nothing told that, by the call's. `isBack`: a report came back. `calls`: how many it made, where that is known. */
export async function endsUntold(hook: Hook, { agentId, call, isBack, calls }: { agentId?: string; call?: string; isBack: boolean; calls?: number }): Promise<void> {
  const folder = agentsIn(hook)
  const id = agentId ?? await startedBy(folder, call!)
  const about = id && /^[\w-]+$/.test(id) ? await aboutAgent(folder, id) : null
  // One that a message continued is at work again, and has no such mark until it ends.
  if (!id || !about || (isBack && !about.finished)) return
  const path = join(folder, `agent-${id}.jsonl`)
  const log = await wholeLog(path, (await hook.store.load()).ends[id]?.at ?? 0, calls)
  // What ran as Claude Code was killed has no result, and may have changed files as long as a command can take.
  const underWay = log.underWay.map(step => ({ ...step, end: step.at + (Number(step.input.timeout) || LONGEST) }))
  const last = [...log.steps, ...underWay].at(-1)
  if (!last) return
  await agentStops({ ...hook, agentId: id, model: null, effort: null, input: { ...hook.input, agent_type: about.agentType, agent_transcript_path: path, cwd: last.cwd || undefined, last_assistant_message: undefined } }, isBack, { ...log, underWay })
}

/** A hook of type `agent` has run. The person is told once in a session where that was above `max_tier`, and not of one that a project's settings
 *  name, which the session's start tells of, or managed ones. `hook.sh` comes here in a session with the mod too: no event tells a mod of it where
 *  the built-in guard is on. */
async function hookRan(hook: Hook): Promise<Answer> {
  const { store, model } = hook
  if (!model) return null
  const { setup, world: { options, theirs }, machine: { settings } } = await look(hook)
  const named = [...(theirs.hooks ?? []).map(one => one.model), ...hookModels((settings.policy as Dict | null | undefined)?.hooks)]
  const [line] = hookNotice(setup, "another plugin, a skill, an agent's file or your own settings", [model])
  if (!line || options.mode !== 'auto' || named.some(one => setup.reg.family(one) === setup.reg.family(model))) return null
  let isNew = false
  await store.edit(was => {
    isNew = !was.isHookTold
    return { ...was, isHookTold: true }
  })
  return isNew ? { shown: `Model Router: ${line}` } : null
}

/** An agent stopped. Its report reaches the conversation after this, an empty one too. `isBack`: false for a run that failed or was cut off, which
 *  no hook told of. `found`: its log, where that was read. `stopped`: what Claude reads of one that the router stopped. `looked`: the look it took. */
export async function agentStops(hook: Hook, isBack = true, found?: Log, stopped?: string, looked?: Look): Promise<Answer> {
  const { input, store, now, agentId, model, effort } = hook
  if (agentId?.startsWith('hook-agent-')) return hookRan(hook)
  // Claude Code's own side runs, such as the one that suggests a prompt, stop with no type. In a session started with --agent they stop with
  // that agent's, and then leave an entry in `ends` that nothing reads.
  if (!agentId || !input.agent_type) return null
  const seen = looked ?? await look(hook)
  const { setup, world: { options }, session } = seen
  const { reg } = setup
  const last = session.ends[agentId]
  const log = found ?? await logOf(input.agent_transcript_path, last?.at ?? 0)
  const isAuto = options.mode === 'auto'
  const watches = isAuto && options.verifyGate
  const called = String(input.agent_type)
  const type = mateType(session, agentId, called)
  const name = type ?? called
  const isWritten = typeof input.last_assistant_message === 'string' && !!input.last_assistant_message.trim()
  const where = await project(hook)
  const { root, own, isApart, within } = where

  const edits = watches ? await writesIn(log, within) : []
  const changed = watches ? await byItsShell(hook, log, where) : []
  const { found: checks, passed, away } = watches ? await checksIn(hook, log, root, [...edits, ...changed], session.book.work, last?.away) : { found: [], passed: [], away: new Map<string, Open>() }
  // What a check writes itself, such as a report or a snapshot, needs none. But code that the line of an unpassed one names was changed there first.
  const others = changers([...log.steps, ...log.underWay]).filter(step => !checks.some(({ at, isAnyway }) => isAnyway && at === step.at))
  const unpassed = checks.filter(({ isAnyway, isPassed }) => isAnyway && !isPassed)
  const shell = changed.filter(file => others.some(step => isDuring(file, step)) || unpassed.some(step => isBefore(file, step)))
  const settled = [...passed, ...checks.filter(check => settles(check, !!last?.hasChanged || [...edits, ...shell].some(one => one.at <= check.at))).map(({ at }) => at)]
  // One that goes on covers what its own command changed before it, as in the mod.
  const open: Away = Object.fromEntries([...away].map(([id, { check, at, ran }]) => [id, { check, at: Math.max(at, ...(ran ? shell.filter(file => isBefore(file, ran)).map(file => file.at) : [])) }] as const)
    .filter(([, one]) => JSON.stringify(one).length <= LINE))
  const reviewed = isWritten && isReviewer(name) && log.steps.some(({ tool, isError }) => LOOKS.includes(tool) && !isError)
  // Its work in a worktree of its own reaches the project after its report, so no check that ran elsewhere before now covers that.
  const [copy, latest] = [isApart ? own : undefined, Math.max(0, ...settled)]
  const code = [...edits, ...shell].filter(({ path }) => isCode(path)).map(({ at }) => (isApart && at > latest ? now : at))
  // A first request that failed leaves no row in the transcript. What the agent was to run on is what its last run ended on, and for a call in the
  // background what its answer named.
  const startedAs = startedOn(session, agentId)
  const from = (last?.ran?.isMoved ? null : last?.ran?.model) ?? (startedAs && ranOn(setup, startedAs))
  const models = ranIn(setup, log)
  const moved = isAuto && !stopped ? movedOutside(setup, name, models) ?? (reg.has(from) ? movedOutside(setup, name, [from!, ...models]) : null) : null

  const about = async (): Promise<Dict | null> => (typeof input.agent_transcript_path === 'string' ? aboutAgent(dirname(input.agent_transcript_path), agentId!) : null)
  const sent = sentBy(session, agentId, (await about())?.toolUseId)
  // One that used no tool ran to its end, wherever that was.
  const isNew = isAuto && !moved && !found && !!model && !last?.isToldMoved && !last?.strayed
  const strayed = isNew ? await strayOf(hook, seen, name, { model, stands: outsideOf(seen, model) }, about) : null
  const ranOut = strayed && ranText(name, strayed)
  const outside = stopped ?? moved
  // For a call that Claude waited for, only its answer tells of a first request that failed.
  const names = inOrder([...(last?.names ?? []), ...(startedAs ? [startedAs] : []), ...log.models.map(({ name }) => name)], model ?? lastAsked(log))
  const isSentOutside = !!sent?.asked && !!outsideOf(seen, sent.asked)

  const at = log.effort ?? effort
  const isOneModel = new Set(models).size <= 1
  const answers = log.models.filter(one => !one.isAsked).map(one => one.name)
  const by = switched(answers, name => setup.ranFamily(name)).length ? undefined : answers.at(-1)
  const asked = new Set([...log.models.filter(one => one.isAsked).map(one => one.name), ...(model ? [model] : [])].map(name => ranOn(setup, name)))
  // One name asked for each time and one other model in every answer: a setting that no file here holds sends it on, since a fallback asks by the new name.
  const isMoved = !isOneModel && !!by && !!setup.ranFamily(by) && asked.size === 1
  const family = isMoved ? setup.ranFamily(by) : reg.family(model ? ranOn(setup, model) : models.at(-1))
  const end: End = { at: now, ran: family ? { model: family, effort: at, level: reg.rung(family, at), ...(isMoved ? { isMoved } : {}) } : null, answered: isBack && (isOneModel || isMoved),
    ...(isWritten || found ? {} : { isEmpty: true }), ...(last?.hasChanged || edits.length || shell.length ? { hasChanged: true } : {}), ...(outside ? { isToldMoved: true } : {}), ...(stopped ? { stopped } : {}), ...(names.length ? { names } : {}), ...(by ? { by } : {}), ...(ranOut || last?.strayed ? { strayed: ranOut || last!.strayed! } : {}), ...(isSentOutside ? { sent: { asked: sent.asked, ...(sent.cap ? { cap: sent.cap } : {}) } } : {}), ...(Object.keys(open).length ? { away: open } : {}) }
  await store.edit(was => {
    let work: Work = was.book.work
    for (const { path, at } of [...edits, ...changed]) work = wrote(work, path, at, at, false)
    for (const at of code) work = edited(work, at, copy)
    for (const started of settled) work = checked(work, started, copy)
    if (watches && reviewed) work = checked(work, log.startedAt)
    // Calls of its own that were refused started no agent, and no hook tells of them.
    const out = without(was.book.runs, failedIn(log))
    const runs = end.ran ? requested(out, agentId, end.ran) : out
    const waits = was.shell && was.book.lines.includes(was.shell.line) ? was.shell : null
    const told = shellLine(waits, agentId, changed.map(({ path }) => path).sort())
    const lines = told ? was.book.lines.filter(line => line !== waits?.line) : was.book.lines
    const book: Book = [outside, ranOut, told?.line ?? null].reduce(later, { ...was.book, lines, runs: ended(runs, agentId, now, end.answered), work })
    return { ...atWork(was, agentId, type, false), ends: kept(was.ends, agentId, end), book, shell: told ?? was.shell }
  })
  return null
}

/** When the main conversation itself ran a check since the last one on record. A script it wrote before the agent worked can be one. */
export async function ownChecks(hook: Hook, book: Book): Promise<number[]> {
  const { root, within } = await project(hook)
  const log = await logOf(hook.input.transcript_path, book.work.settled, TAIL)
  return (await checksIn(hook, log, root, await writesIn(log, within), book.work)).found.map(({ at }) => at)
}
