// The session check: once, as a new session opens below the recommended setups, a question that can switch its model and effort.
import type { EngineInterface } from 'claude-code'
import { isEffort } from '../core/levels'
import { question, startEffort } from '../core/session'
import type { Option, Question } from '../core/session'
import type { Setup } from '../core/setup'
import { isPlain } from '../core/text'
import type { Desk } from './board'
import { look, switches, toast } from './live'
import type { Live } from './live'

const CHECK = 'model-router.session_check' // the option's /config row
const ASKED = 'checked-session' // the last session that was asked, since a reload of the mod starts one over
const EFFORT_SKIPPED = "Model Router could not read this session's model, so it did not set the effort. Check /model and /effort."
const UNCONFIRMED = "Model Router could not read this session's model, so it could not confirm the change. Check /model and /effort."

/** Keeps the effort Claude Code's logo names after the model, as in "with high effort": it does where --effort or a saved level sets one,
 *  and nothing else shows --effort before the first request. */
export function noteLogo(live: Live, { model, agent, isLive }: { model: string; agent: string | null; isLive: boolean }): void {
  const named = / with (\w+) effort$/.exec(model)?.[1]
  if (isLive && agent === null && model) live.logo = isEffort(named) ? named : null
}

/** The effort the main conversation starts at on `model`, and as `flag` one that --effort set, which holds on any model. */
export function startsAt(live: Live, setup: Setup, model: string): { effort: string | null; flag: string | null } {
  const usual = startEffort(setup, model)
  return { effort: live.logo ?? usual, flag: live.logo === usual ? null : live.logo }
}

/** Whether managed settings own the option; a list that fails counts as owned, so nothing offers to write it. */
async function isLocked($: EngineInterface): Promise<boolean> {
  return $.config.list().then(rows => rows.find(row => row.key === CHECK)?.isLocked !== false, () => true)
}

/** Writes the option, and says what happened. */
export async function setCheck($: EngineInterface, value: 'ask' | 'off'): Promise<string> {
  const rows = await $.config.list().catch(() => null)
  const row = rows?.find(found => found.key === CHECK)
  // `claude -p` lists no plugin's options, and refuses to write one.
  if (rows && !row) return 'Session check stays as it is: this session has no /config to change it in. Run the command again in an interactive session.'
  try {
    const { deny } = await $.config.set({ key: CHECK, value })
    if (deny !== undefined) return row?.isLocked ? `Session check is set by managed settings, so it stays ${String(row.value)}.` : `Session check stays as it is: ${deny}`
  } catch {
    return 'Session check stays as it is: Claude Code did not take the change.'
  }
  return value === 'off' ? 'Session check is off. /model-router check on, or Session check in /config, turns it back on.'
    : 'Session check is on: Model Router asks once when a new session starts below the recommended setups.'
}

/** Asks `step` and each question its pick leads to: the choices picked, or null for a dismissal or an answer that is no label, so a
 *  half-answered question switches nothing. */
async function walk($: EngineInterface, { question, header, options }: Question): Promise<Option[] | null> {
  const picked = await $.ui.ask(question, { options: options.map(choice => choice.label), header }).catch(() => null)
  const choice = options.find(found => found.label === picked)
  if (!choice?.then) return choice ? [choice] : null
  const rest = await walk($, choice.then)
  return rest && [choice, ...rest]
}

/** Runs what was picked, and gives the line that says so; null where there is nothing to say. */
async function apply($: EngineInterface, familyOf: (model: string) => string | null, picks: readonly Option[]): Promise<string | null> {
  if (picks.some(choice => choice.check === 'off')) return setCheck($, 'off')
  const { family, model, effort, done } = Object.assign({}, ...picks) as Partial<Option>
  if (!family || (!model && !effort)) return null
  const current = (): Promise<string | null> => $.session.model().catch(() => null)
  const was = await current()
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
    now = await current()
    if (now === null) continue
    // A switch the allowlist or a declined consent refused: an effort set now would be saved for the old model.
    if (familyOf(now) !== family) {
      return `This session stays on ${isPlain(now) ? now : 'its model'}: Claude Code did not switch it.`
    }
  }
  return now === null ? UNCONFIRMED : done ?? null
}

/** Asks in a session that starts now, at most once: not in one that was resumed, nor in one that runs as an agent, whose model whoever
 *  started it chose. A question after the first prompt would land in the middle of work. */
export async function askAtStart($: EngineInterface, live: Live, desk: Pick<Desk, 'asking'>): Promise<void> {
  const { mode, sessionCheck } = switches(live)
  if (mode !== 'auto' || sessionCheck === 'off' || live.runsAsAgent) return
  const [turns, id, asked] = await Promise.all([$.session.turns(), $.session.id(), $.store.get(ASKED).catch(() => null)])
  if (turns !== 0 || asked === id) return
  const [{ setup }, locked] = await Promise.all([look($, live), isLocked($)])
  const model = setup.input.sessionModel
  if (!model) return
  const { effort, flag } = startsAt(live, setup, model)
  const step = question(setup, model, effort, { flag, locked })
  if (!step) return
  await $.store.set(ASKED, id).catch(() => {})
  if (live.hasPrompt) return
  const [now, best] = [setup.reg.family(model), step.options[0]?.family]
  if (now && best) desk.asking = { question: step.question, now, best }
  const picks = await walk($, step)
  desk.asking = undefined
  const said = picks && await apply($, name => setup.reg.family(name), picks)
  if (said) toast($, said)
}
