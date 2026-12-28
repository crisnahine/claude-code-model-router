// The /model-router command: what the routing is and did, and this session's own switch.
import type { EngineInterface } from 'claude-code'
import { blind } from '../core/claude'
import { isNewer, optionsWrong, PROJECT_FILE, USER_FILE } from '../core/config'
import { EFFORTS, isEffort } from '../core/levels'
import { explainData, explainText, HELD_DAYS, modelsData, modelsText, stagesText, statusText } from '../core/report'
import { plain } from '../core/text'
import { together, USAGE_SCHEMA, usageData, usageText } from '../core/usage'
import { tidy } from '../view/marks'
import { reset, switchTo } from './actions'
import { toggle } from './board'
import type { Desk } from './board'
import { setCheck } from './check'
import { noteWords, routingOf } from './conversation'
import { aroundOf, look, optionsAt, saidOf, sceneOf, switches } from './live'
import type { Live } from './live'
import { readMachine } from './machine'
import { dryCall, policyOf, standingOf } from './status'
import { dayOf, usageOf, whyUnkept, whyUnread, wordsOf } from './storage'

export const COMMAND = 'model-router'
export const DESCRIPTION = "Shows Model Router's state, models and usage, or switches routing for this session"
export const ARGUMENTS = '[on | off | view | models | usage | explain | policy | check on | check off]'
const HELP = `\`/model-router\` alone says how the routing stands. With one of these it does more:

| | |
| :- | :- |
| \`on\`, \`off\` | routing for this session. With the option Session routing at auto or always, \`on\` also lets your prompts choose its model again after you picked one |
| \`view\` | opens or closes the view |
| \`usage [days]\` | what the agents did and cost, over 7 days or the number given |
| \`models [reset]\` | the models in use; reset clears what earlier runs showed of them |
| \`explain\` | what one agent call would run on, and why: \`--agent NAME\`, \`--model MODEL\` and \`--effort EFFORT\` say which call |
| \`policy\` | the limits, what each agent runs on, and the guide Claude chooses a model by |
| \`check on\`, \`check off\` | the question a new session asks below the recommended setups |

usage, models and explain also take \`--json\`.`

const DAYS = 7
const MOST_DAYS = 36_500

export type Answer = { text: string; isSwitched: boolean } // `isSwitched`: the pane or what it shows changed with it

/** The person's own words as they typed them, whatever letters they have: no name out of a file. */
const typed = (words: readonly string[]): string => `\`${tidy(words.join(' ').replaceAll('`', "'"))}\``
const isReset = (word: string): boolean => word.toLowerCase() === 'reset'
const isJsonFlag = (word: string): boolean => word.toLowerCase() === '--json'

/** An answer for a script, with the words that were not taken, which else nothing would show it. */
const json = (data: object, unused: readonly string[]): string => JSON.stringify({ ...data, ...(unused.length ? { ignored: unused.map(plain) } : {}) }, null, 2)
const ignored = (words: readonly string[], command: string, takes: string): string =>
  (words.length ? `\n\nIgnored ${typed(words)}: ${command} takes only ${takes}.` : '')

async function models($: EngineInterface, live: Live, words: readonly string[], isJson: boolean): Promise<string> {
  const cleared = words.some(isReset) ? (await reset($)).text : null
  const [{ setup, world, marks, now }, { files, settings }, manifest] = await Promise.all([look($, live), readMachine($, live.seen, live.options), $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`)])
  const record = await whyUnread($) ?? await usageOf($, now, HELD_DAYS).catch(wordsOf)
  const [days, unread] = typeof record === 'string' ? [[], record] : [record, null]
  const { held, more } = together(days.map(([, day]) => day))
  const newer = [isNewer(files.user) && USER_FILE, isNewer(files.project) && PROJECT_FILE].filter(file => file !== false)
  const wrong = optionsWrong(JSON.parse(manifest).userConfig, [settings.policy, settings.flag, settings.user], live.options)
  const data = modelsData(setup, world.config, marks, now, held, newer, wrong, unread, more?.held)
  const unused = words.filter(word => !isReset(word))
  if (isJson) return json({ ...data, ...(cleared ? { cleared } : {}) }, unused)
  return `${cleared ? `${cleared}\n\n` : ''}${modelsText(world.options, data, stagesText(setup, aroundOf(live, world)))}${ignored(unused, 'models', 'reset and --json')}`
}

async function usage($: EngineInterface, words: readonly string[], isJson: boolean): Promise<string> {
  const number = words.find(word => /^\d+$/.test(word) && Number(word) > 0)
  const days = Math.min(Number(number ?? DAYS), MOST_DAYS)
  const now = Date.now()
  const from = dayOf(now, days - 1)
  const unused = words.filter(word => word !== number)
  const others = ignored(unused, 'usage', 'a number of days, 1 or more, and --json')
  const all = await usageOf($, now, MOST_DAYS).catch(wordsOf)
  if (typeof all === 'string') return isJson ? json({ schema: USAGE_SCHEMA, days, error: all }, unused) : `The usage record can't be read, and nothing is counted while that lasts: ${all}${others}`
  const [first] = all[0] ?? []
  const day = together(all.filter(([date]) => date >= from).map(([, one]) => one))
  const since = first && first > from ? first : null
  const unkept = await whyUnkept($)
  if (isJson) return json({ ...usageData(days, since, day), ...(unkept === null ? {} : { unkept }) }, unused)
  return `${usageText(days, since, day)}${unkept === null ? '' : `\n\nClaude Code can't write the usage record, so runs can be missing here: ${unkept}`}${others}`
}

const FLAGS = ['agent', 'model', 'effort'] as const
type Named = Partial<Record<(typeof FLAGS)[number], string>>
/** The words of a line, one in quotes with its blanks, as an agent's name can have them. */
const wordsIn = (line: string): string[] => (line.match(/(?:--\w+=)?(?:"[^"]*"|'[^']*')(?!\S)|\S+/g) ?? []).map(word => word.replace(/^(--\w+=)?(["'])(.*)\2$/, '$1$3'))

/** The values the flags name, as `--agent NAME` or `--agent=NAME`, and the words that belong to none. */
function flagsIn(words: readonly string[]): { named: Named; rest: string[] } {
  const named: Named = {}
  const rest: string[] = []
  const all = words.flatMap(word => (/^--\w+=/.test(word) ? [word.slice(0, word.indexOf('=')), word.slice(word.indexOf('=') + 1)] : [word]))
  for (let at = 0; at < all.length; at++) {
    const flag = FLAGS.find(name => all[at] === `--${name}`)
    if (flag && all[at + 1] && !all[at + 1]!.startsWith('--')) named[flag] = all[++at]
    else rest.push(all[at]!)
  }
  return { named, rest: rest.filter(word => word) }
}

async function explain($: EngineInterface, live: Live, words: readonly string[], isJson: boolean): Promise<string> {
  const { named: { agent = 'general-purpose', model, effort: level }, rest } = flagsIn(words)
  const effort = [level?.toLowerCase()].find(isEffort) ?? null
  const { setup, around } = await sceneOf($, live, [agent])
  const call = dryCall(around, agent, { ...(model ? { model } : {}), ...(effort ? { effort } : {}) })
  const isKnown = !call.definition?.isLost
  const unused = level && !effort ? [...rest, '--effort', level] : rest
  if (isJson) {
    const data = explainData(setup, call)
    return json({ ...data, reason: saidOf(live, setup, data.reason), agent_known: isKnown }, unused)
  }
  const unknown = isKnown ? '' : (!blind(call.definition ?? null) ? "What this agent's own file names counts here as it stands on disk: " : "A model in this agent's own file isn't counted here: ")
    + `${live.offers.size ? 'the latest request offered no agent of this name' : 'no request has gone out since this session opened or an option changed'}.\n\n`
  return unknown + saidOf(live, setup, explainText(setup, call)) + ignored(unused, 'explain', `--agent NAME, --model MODEL, --effort EFFORT (${EFFORTS.join(', ')}) and --json`)
}

/** Answers `/model-router ARGS`. */
export async function runCommand($: EngineInterface, live: Live, desk: Desk, args: string): Promise<Answer> {
  const [first = '', ...more] = wordsIn(args)
  const [word, isJson, rest] = [first.toLowerCase(), more.some(isJsonFlag), more.filter(other => !isJsonFlag(other))]
  const says = (text: string, isSwitched = false): Answer => ({ text, isSwitched })
  if (word === '') {
    await look($, live).catch(() => {}) // the settings as they stand now say what `session_routing` counts as
    const rows = switches(live).sessionRouting === 'off' ? [] : await noteWords($, live, desk).catch(() => [])
    const { setup, about, running, isSeen } = await standingOf($, live)
    return says(saidOf(live, setup, statusText(setup, about, live.book.tally, running, isSeen, await optionsAt($), await routingOf($, live, setup, rows))))
  }
  if (word === 'models') return says(await models($, live, rest, isJson), rest.some(isReset))
  if (word === 'usage') return says(await usage($, rest, isJson))
  if (word === 'explain') return says(await explain($, live, rest, isJson))
  const noSuch = `There is no ${typed([`/${COMMAND}`, first, ...more])}.\n\n${HELP}`
  const [to = ''] = rest.map(other => other.toLowerCase())
  if (word === 'check') {
    return says(rest.length === 1 && (to === 'on' || to === 'off') ? await setCheck($, to === 'on' ? 'ask' : 'off', switches(live).savedMode)
      : '`/model-router check` takes `on` or `off`: whether a new session below the recommended setups asks about its model and effort.')
  }
  if (more.length) return says(noSuch)
  if (word === 'on' || word === 'off') return says((await switchTo($, live, desk, word === 'on' ? 'auto' : 'off')).text, true)
  if (word === 'policy') return says(await policyOf($, live))
  if (word === 'view') return says(await toggle($, desk), true)
  return says(word === 'help' ? HELP : noSuch)
}
