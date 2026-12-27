// The session check: once, as a new session opens below the recommended setups, a question that can switch its model and effort.
import type { EngineInterface } from 'claude-code'
import { isOlder } from '../core/ids'
import { isEffort } from '../core/levels'
import { toSet } from '../core/report'
import { nowOn, question, startEffort } from '../core/session'
import type { Option, Question } from '../core/session'
import type { Setup } from '../core/setup'
import { isPlain } from '../core/text'
import type { Desk } from './board'
import { homeEffort, keepSession, look, optionsAt, switches } from './live'
import type { Live } from './live'

const CHECK = 'model-router.session_check' // the option's /config row
const [LOOKS, PAUSE] = [6, 50] // the question waits for a prompt that came with the start: so many looks, with so many ms before each
const ASKED = { plugin: 'model-router', key: 'asked' } as const // the session that was asked, since a reload of the mod starts it over
const OFF = 'Session check is off. /model-router check on turns it back on.'
const EFFORT_SKIPPED = "Model Router could not read this session's model, so it did not set the effort. Check /model and /effort."
const LATE = 'Model Router switched nothing, since you had sent a prompt before you answered. /model and /effort switch this session.'
const UNCONFIRMED = "Model Router could not read this session's model, so it could not confirm the change. Check /model and /effort."

/** Keeps the effort Claude Code's logo names after the model, as in "with high effort": it does where --effort or a saved level sets one,
 *  and nothing else shows --effort before the first request. True where the logo names another than it did. */
export function noteLogo(live: Live, { model, agent, isLive }: { model: string; agent: string | null; isLive: boolean }): boolean {
  if (!isLive || agent !== null || !model) return false
  const [was, named] = [live.logo, / with (\w+) effort$/.exec(model)?.[1]]
  live.logo = isEffort(named) ? named : null
  if (live.logo === was) return false
  live.own = undefined
  if (live.logo !== live.effort) live.isShown = false
  return true
}

/** What Claude Code goes by when it picks an effort can have changed, so its last picks tell nothing of the next. */
function forgetPicks({ loops }: Live): void {
  for (const { picked } of loops.values()) if (picked) picked.like = ''
}

/** The person ran /effort, or switched the model, so the latest request no longer shows what the next one runs at. An effort that /effort set holds
 *  on another model too, and until /effort names another or `auto`. */
export function noteChange($: EngineInterface, live: Live, typed = ''): void {
  const effort = typed.trim().toLowerCase()
  Object.assign(live, { isShown: false, own: undefined })
  forgetPicks(live)
  if (isEffort(effort) || effort === 'auto') live.typed = isEffort(effort) ? effort : null
  keepSession($, live)
}

/** The effort an app's own control, or --settings, set for this session. True where it is another than before. */
export function noteFlag($: EngineInterface, live: Live, effort: unknown): boolean {
  forgetPicks(live) // the settings were read again
  if (effort === live.flagged) return false
  live.flagged = effort
  noteChange($, live, isEffort(effort) ? effort : 'auto')
  return true
}

/** The effort the main conversation starts at on `model`, or that its requests showed before a reload of the mod, and as `flag` one that --effort set, which holds on any model. */
export function startsAt(live: Live, setup: Setup, model: string): { effort: string | null; flag: string | null } {
  const usual = startEffort(setup, model)
  return { effort: homeEffort(live, setup, live.own ?? live.logo ?? startEffort(setup, model, live.typed)), flag: live.logo === usual ? null : live.logo }
}

/** Whether managed settings own the option; a list that fails counts as owned, so nothing offers to write it. */
async function isLocked($: EngineInterface): Promise<boolean> {
  return $.config.list().then(rows => rows.find(row => row.key === CHECK)?.isLocked !== false, () => true)
}

/** Writes the option, and says what happened. `savedMode` is the routing of a new session, which has no switch of its own yet. */
export async function setCheck($: EngineInterface, value: 'ask' | 'off', savedMode = 'auto'): Promise<string> {
  const rows = await $.config.list().catch(() => null)
  const row = rows?.find(found => found.key === CHECK)
  // Where Claude Code lists no plugin's options, as in `claude -p`, it refuses to write one.
  if (rows && !row) return `Session check stays as it is, since it can't be changed here. To change it, ${toSet('Session check', await optionsAt($))}.`
  // The change loads the mod again, which would ask in this session if it had no turn yet.
  if (value === 'ask') await $.session.id().then(session => $.state.set(ASKED, { session })).catch(() => {})
  try {
    const { deny } = await $.config.set({ key: CHECK, value })
    if (deny !== undefined) return row?.isLocked ? `Session check is set by managed settings, so it stays ${String(row.value)}.` : `Session check stays as it is: ${deny}`
  } catch {
    return 'Session check stays as it is: Claude Code did not take the change.'
  }
  const asks = 'asks once when a new session starts below the recommended setups.'
  return value === 'off' ? OFF
    : savedMode === 'off' ? `Session check is on, but Model Router asks nothing while Routing mode is off, as it is saved now. Once that is auto, it ${asks}`
    : `Session check is on: Model Router ${asks}`
}

/** Whether the person has begun a prompt, which a question would hold back or break into. An app can have no box to read. */
async function isTyping($: EngineInterface): Promise<boolean> {
  try {
    return !!(await $.prompt.read()).text.trim()
  } catch {
    return false
  }
}

/** Puts the prompt that a question took for its answer into the prompt box, after what that holds and a space, or where no box takes it into the
 *  transcript. */
async function handBack($: EngineInterface, text: string): Promise<void> {
  try {
    const needsSpace = await $.prompt.read().then(box => /\S$/.test(box.text), () => true)
    if ((await $.prompt.fill({ text: needsSpace ? ` ${text}` : text, mode: 'append' })).isFilled) return
  } catch {}
  $.ui.log(`Model Router's question took these words, so they were not sent: ${text}`)
}

/** Asks `step` and each question its pick leads to: the choices picked, or null for a dismissal or an answer that is no label, so a
 *  half-answered question switches nothing. Nothing takes back a question that stands, so what is typed over it becomes its answer, a digit the
 *  choice of that number. After a sent prompt no answer counts. */
async function walk($: EngineInterface, live: Live, { question, header, options }: Question): Promise<Option[] | null> {
  const picked = await $.ui.ask(question, { options: options.map(choice => choice.label), header }).catch(() => null)
  const choice = options.find(found => found.label === picked)
  if (!choice && picked) await handBack($, picked)
  if (choice && live.hasPrompt) $.ui.toast(LATE)
  if (!choice || live.hasPrompt) return null
  if (!choice.then) return [choice]
  const rest = await walk($, live, choice.then)
  return rest && [choice, ...rest]
}

/** The session's model once it is the one picked, else as it stands after two seconds: an app's session names the new one a moment
 *  after /model ran. Null where it can't be read. */
async function modelNow($: EngineInterface, isPicked: (model: string) => boolean): Promise<string | null> {
  for (let tries = 40; ; tries--) {
    const now = await $.session.model().catch(() => null)
    if (now === null || isPicked(now) || !tries) return now
    await $.clock.sleep(50)
  }
}

/** Runs what was picked, and gives the line that says so; null where there is nothing to say. */
async function apply($: EngineInterface, live: Live, familyOf: (model: string) => string | null, picks: readonly Option[]): Promise<string | null> {
  if (picks.some(choice => choice.check === 'off')) {
    const said = await setCheck($, 'off')
    return said === OFF ? null : said // the change loads the mod again, which drops a line, and the answer named the way back
  }
  const { family, model, effort, done } = Object.assign({}, ...picks) as Partial<Option>
  if (!family || (!model && !effort)) return null
  const isPicked = (name: string): boolean => familyOf(name) === family
  const was = await $.session.model().catch(() => null)
  let now: string | null = null
  for (const [command, args] of [['model', model], ['effort', effort]] as const) {
    if (!args) continue
    // An effort is saved per model, so after a /model that can't be confirmed it could be saved for the old one.
    if (command === 'effort' && model && (was === null || now === null)) return EFFORT_SKIPPED
    try {
      await $.command.run({ command, args })
    } catch {
      return now ? `This session is now on ${isPlain(now) ? now : 'the model you picked'}, but Claude Code did not run /effort ${args}.`
        : `Claude Code did not run /${command} ${args}, so the session is left as it is.`
    }
    noteChange($, live, command === 'effort' ? args : '') // no hook of the mod's own hears what it runs
    now = await modelNow($, isPicked)
    // A switch the allowlist or a declined consent refused: an effort set now would be saved for the old model.
    if (now !== null && !isPicked(now)) return `This session stays on ${isPlain(now) ? now : 'its model'}: Claude Code did not switch it.`
  }
  // An older version runs some efforts as others and some at none.
  return now === null ? UNCONFIRMED : isOlder(now, family) ? nowOn(family, null) : done ?? null
}

/** Asks in a session that starts now, at most once: not in one that was resumed, nor in one that runs as an agent, whose model whoever
 *  started it chose. A question after the first prompt would land in the middle of work. */
export async function askAtStart($: EngineInterface, live: Live, desk: Pick<Desk, 'asking'>): Promise<void> {
  const { mode, sessionCheck } = switches(live)
  if (mode !== 'auto' || sessionCheck === 'off' || live.runsAsAgent) return
  const [turns, id, asked] = await Promise.all([$.session.turns(), $.session.id(), $.state.get(ASKED).then(({ value }) => value?.session, () => null)])
  if (turns !== 0 || asked === id) return
  const [{ setup }, locked, surfaces] = await Promise.all([look($, live), isLocked($), $.session.surfaces()])
  const model = setup.input.sessionModel
  if (!model) return
  const { effort, flag } = startsAt(live, setup, model)
  const step = question(setup, model, effort, { flag, locked, isKept: surfaces.includes('terminal') })
  if (!step) return
  await $.state.set(ASKED, { session: id }).catch(() => {})
  // A prompt on the command line is sent some 20 to 70 ms after this, and later on a busy machine.
  for (let n = 0; n < LOOKS && !live.hasPrompt; n++) await $.clock.sleep(PAUSE)
  if (live.hasPrompt || await isTyping($)) return
  const [now, best] = [setup.reg.family(model), step.options[0]?.family]
  if (now && best) desk.asking = { question: step.question, now, best }
  const picks = await walk($, live, step)
  desk.asking = undefined
  const said = picks && await apply($, live, name => setup.reg.family(name), picks)
  if (said) $.ui.toast(said)
}
