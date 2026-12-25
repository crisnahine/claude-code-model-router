// What a project's files say of models under a limit, on both of the router's paths: they can take something away, and never make a start certain.
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const PLUGIN = '../../plugins/model-router'
const { answer } = await import(`${PLUGIN}/classic/events.ts`)
const { definitionOf } = await import(`${PLUGIN}/hooks/core/agents.ts`)
const { routeCall } = await import(`${PLUGIN}/hooks/core/call.ts`)
const { Setup } = await import(`${PLUGIN}/hooks/core/setup.ts`)
const { holdStep } = await import(`${PLUGIN}/hooks/core/steps.ts`)
const { worldOf } = await import(`${PLUGIN}/hooks/core/world.ts`)

type Dict = Record<string, any>
type Machine = { limits: Dict; session: string; provider?: string; user?: Dict; managed?: Dict; project?: Dict; local?: Dict; above?: Dict; file?: string; rules?: Dict }
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const strength = (name: string): number => FAMILIES.findIndex(family => name.replace('mythos', 'fable').includes(family))
const PROVIDERS: Dict = {
  anthropic: {}, bedrock: { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-east-1' }, mantle: { CLAUDE_CODE_USE_MANTLE: '1', AWS_REGION: 'us-east-1' }, foundry: { CLAUDE_CODE_USE_FOUNDRY: '1' },
  vertex: { CLAUDE_CODE_USE_VERTEX: '1' }, aws: { CLAUDE_CODE_USE_ANTHROPIC_AWS: '1' }, google: { CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD: '1' },
}
const formOf = (provider = 'anthropic'): string => ({ bedrock: 'us.anthropic.', mantle: 'anthropic.' } as Dict)[provider] ?? ''
/** The variables a session has: the provider's, the person's, and those of each project file that Claude Code loads. */
const envOf = ({ provider = 'anthropic', user, project, above, local, managed }: Machine): Dict => ({ ...PROVIDERS[provider], ...user?.env, ...project?.env, ...above?.env, ...local?.env, ...managed?.env })
const isIn = (name: string, { max_tier: cap, min_tier: floor }: Dict): boolean => (!cap || strength(name) <= strength(cap)) && (!floor || strength(name) >= strength(floor))

/** The mod's answers: to an Agent call, and to a request of an agent that started with none, as a fork's or a skill's does. */
function mod(at: Machine) {
  const { limits, session, user = {}, managed = {}, project = {}, local = {}, file } = at
  const world = worldOf({ files: { shipped }, options: limits, env: new Map(Object.entries(envOf(at)) as [string, string][]), settings: { policy: managed, user, project, local, flag: {} }, marks: {}, now: 1 } as never)
  const setup = new Setup(world.from({ parent: session, nested: false, sessionModel: session }))
  const definition = definitionOf('helper', { source: 'projectSettings', description: 'd' }, [{ path: '/helper.md', text: `---\nname: helper\ndescription: d\n${file ? `model: ${file}\n` : ''}---\nx` }])
  return {
    call(model?: string): string {
      const { answer: said } = routeCall(setup, { agent: 'helper', toolInput: { subagent_type: 'helper', prompt: 'x', description: 'Look', ...(model ? { model } : {}) }, definition, kind: 'subagent', sessionEffort: 'medium', spawnerEffort: null, turnEffort: null, asked: [], last: null, ...world.around } as never)
      return said?.deny !== undefined ? `refused: ${said.deny}` : said?.dropModel ? 'none' : said?.model ?? model ?? 'none'
    },
    request(model: string): string {
      const found = holdStep(setup, world, { model, first: null, sent: null, again: false })
      return !found ? 'left' : 'model' in found ? found.model : `stopped: ${found.answer}`
    },
  }
}

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'theirs-')))
after(() => rmSync(top, { recursive: true, force: true }))
let made = 0
/** The settings hooks' answers, over real files: to an Agent call, and to a skill that starts an agent. */
function hooks(at: Machine) {
  const root = join(top, String(made++))
  const write = (path: string, content: unknown): void => {
    mkdirSync(dirname(join(root, path)), { recursive: true })
    writeFileSync(join(root, path), typeof content === 'string' ? content : JSON.stringify(content))
  }
  const { limits, session, user = {}, managed, project, local, above, file, rules } = at
  const [data, work] = ['home/.claude/plugins/data/model-router-x', above ? 'repo/part' : 'repo']
  for (const folder of [data, 'repo/.git', 'managed', work]) mkdirSync(join(root, folder), { recursive: true })
  write('home/.claude/settings.json', { ...user, pluginConfigs: { 'model-router@x': { options: limits } } })
  for (const [path, content] of [['managed/managed-settings.json', managed], [`${work}/.claude/settings.json`, project], [`${work}/.claude/settings.local.json`, local], ['repo/.claude/settings.local.json', above]] as const) if (content) write(path, content)
  if (rules) write('home/.claude/model-router.json', rules)
  write(`${work}/.claude/agents/helper.md`, `---\nname: helper\ndescription: d\n${file ? `model: ${file}\n` : ''}---\nx`)
  const host = {
    env: { CLAUDE_PLUGIN_DATA: join(root, data), CLAUDE_PROJECT_DIR: join(root, work), ...envOf(at), ...Object.fromEntries(Object.entries(limits).map(([name, value]) => [`CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`, value])) },
    platform: 'linux', uid: process.getuid?.() ?? null, plugin: fileURLToPath(new URL(PLUGIN, import.meta.url).href), managed: join(root, 'managed'), home: join(root, 'home'),
  }
  const send = async (event: string, input: Dict) =>
    (await answer(event, { session_id: 's1', cwd: join(root, work), prompt_id: 'p1', transcript_path: join(root, 'main.jsonl'), model: session, effort: { level: 'medium' }, tool_use_id: 't1', ...input }, host, Date.now()))?.hookSpecificOutput
  return {
    async call(model?: string): Promise<string> {
      const said = await send('agent', { tool_input: { description: 'Look', prompt: 'x', subagent_type: 'helper', ...(model ? { model } : {}) } })
      return said?.permissionDecision === 'deny' ? `refused: ${said.permissionDecisionReason}` : said?.updatedInput?.model ?? model ?? 'none'
    },
    /** What Claude reads with the result of a call. */
    async told(model?: string): Promise<string> {
      const input = { description: 'Look', prompt: 'x', subagent_type: 'helper', ...(model ? { model } : {}) }
      const { updatedInput } = await send('agent', { tool_input: input }) ?? {}
      return (await send('answered', { tool_name: 'Agent', tool_input: { ...input, ...updatedInput }, tool_response: { status: 'completed', agentId: 'a1', content: [] } }))?.additionalContext ?? ''
    },
    async skill(model?: string): Promise<string> {
      write(`${work}/.claude/skills/part/SKILL.md`, `---\nname: part\ndescription: x\ncontext: fork\n${model ? `model: ${model}\n` : ''}---\nGo.\n`)
      const said = await send('skill', { tool_name: 'Skill', tool_input: { skill: 'part' } })
      return said?.permissionDecision === 'deny' ? `refused: ${said.permissionDecisionReason}` : 'starts'
    },
  }
}

const LIMITS: Dict[] = [{ max_tier: 'sonnet' }, { max_tier: 'opus' }, { min_tier: 'sonnet' }, { min_tier: 'opus' }, { max_tier: 'opus', min_tier: 'sonnet' }]
const ARN = 'arn:aws:bedrock:us-east-1:123456789012:application-inference-profile/'
const USUAL: Dict = { haiku: ['claude-haiku-5-5', 'claude-haiku-4-5-20251001'], sonnet: ['claude-sonnet-5-6', 'claude-sonnet-5-5'], opus: ['claude-opus-5-6', 'claude-opus-5-5'], fable: ['claude-fable-5-2', 'claude-fable-5-1'] }
const mapsTo = (to: (family: string) => string): Dict => ({ modelOverrides: Object.fromEntries(FAMILIES.flatMap(family => USUAL[family].map((id: string) => [id, to(family)]))) })

test('under a limit no ordinary setup is refused, with the mod and with the settings hooks, on any provider', async () => {
  const [profiles, deployments] = [mapsTo(family => `${ARN}${family[0]}x7k2`), mapsTo(family => `team-${family[0]}`)]
  for (const provider of Object.keys(PROVIDERS)) {
    const whole = Object.values(USUAL).map(([id]) => formOf(provider) + id)
    const lists: Dict[] = [{}, { availableModels: FAMILIES }, { availableModels: ['sonnet', 'opus[1m]', 'haiku'] }, { availableModels: whole }]
    for (const mine of [{}, { user: profiles }, { user: deployments }, { managed: profiles }, { user: { availableModels: FAMILIES } }, { user: { ...deployments, availableModels: FAMILIES } }] as Partial<Machine>[]) {
      for (const project of lists) for (const limits of LIMITS) for (const session of [whole[2]!, whole[3]!]) {
        const at = { provider, project, limits, session, ...mine }
        const said = JSON.stringify(at)
        const [open, isWhole] = [project.availableModels === lists[2]!.availableModels ? FAMILIES.slice(0, 3) : FAMILIES, project.availableModels === whole]
        for (const model of [undefined, ...FAMILIES]) {
          const got = mod(at).call(model)
          assert.ok(got === 'none' ? isIn(session, limits) : isIn(got, limits), `${got} for ${model}, ${said}`)
        }
        for (const model of whole) {
          const got = mod(at).request(model)
          assert.ok(got === 'left' ? isIn(model, limits) : isIn(got, limits) && !got.startsWith('stopped'), `${got} for a request on ${model}, ${said}`)
        }
        // Without the mod, a list of versions that only a project has opens a model only where Claude Code knows them, which nothing tells.
        if (isWhole && !isIn(session, limits)) continue
        if (provider !== 'anthropic' && limits.min_tier) continue // the same on each, and each of these takes files
        const on = hooks(at)
        for (const model of [undefined, 'opus', 'haiku']) {
          const got = await on.call(model)
          assert.ok(got === 'none' ? isIn(session, limits) : isIn(got, limits), `${got} for ${model} with the hooks, ${said}`)
        }
        const [model] = open.filter(name => isIn(name, limits))
        assert.equal(await on.skill(model), 'starts', `a skill on ${model}, ${said}`)
      }
    }
  }
})

const pinned = (names: Dict): Dict => ({ env: Object.fromEntries(Object.entries(names).map(([family, name]) => [`ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`, name])) })
const mapped = (names: Dict): Dict => ({ modelOverrides: Object.fromEntries(Object.entries(names).map(([family, name]) => [USUAL[family][0], name])) })
test('a name that the person gives to several families is inside the limits where one of them is, with the mod and with the settings hooks', async () => {
  const [SMALL, LARGE, LONG, SAYS, OPUS, HAIKU] = ['corp-llm', 'corp-large', 'corp-llm[1m]', 'anthropic/claude-opus-5-6', 'claude-opus-5-6', 'claude-haiku-5-5']
  const [cap, top, low, floor, both] = [{ max_tier: 'sonnet' }, { max_tier: 'opus' }, { min_tier: 'sonnet' }, { min_tier: 'opus' }, { max_tier: 'opus', min_tier: 'sonnet' }]
  const [lower, upper] = [pinned({ sonnet: SMALL, opus: SMALL }), pinned({ opus: LARGE, fable: LARGE })]
  // What a call that names no model, `sonnet` and `opus` runs on, 'none' for its conversation's, and where a request for a name goes.
  const rows: [of: string, at: Machine, calls: string[], requests: Dict][] = [
    ['one name', { limits: cap, session: SMALL, user: pinned({ sonnet: SMALL, opus: SMALL }) }, ['none', 'sonnet', 'opus'], { [SMALL]: 'left', [OPUS]: 'sonnet' }],
    ['one name, in an Opus session', { limits: cap, session: OPUS, user: pinned({ sonnet: SMALL, opus: SMALL }) }, ['sonnet', 'sonnet', 'sonnet'], { [SMALL]: 'left' }],
    ['one with [1m]', { limits: cap, session: SMALL, user: pinned({ sonnet: SMALL, opus: LONG }) }, ['none', 'sonnet', 'sonnet'], { [SMALL]: 'left', [LONG]: 'sonnet' }],
    ['the weaker with [1m]', { limits: cap, session: SMALL, user: pinned({ sonnet: LONG, opus: SMALL }) }, ['sonnet', 'sonnet', 'sonnet'], { [SMALL]: 'sonnet', [LONG]: 'left' }],
    ['no Fable of its own', { limits: top, session: LARGE, user: pinned({ haiku: 'corp-small', sonnet: SMALL, opus: LARGE, fable: LARGE }) }, ['none', 'sonnet', 'opus'], { [LARGE]: 'left', [SMALL]: 'left', 'claude-fable-5-2': 'opus' }],
    ['the same in managed settings', { limits: top, session: LARGE, managed: pinned({ opus: LARGE, fable: LARGE }) }, ['none', 'sonnet', 'opus'], { [LARGE]: 'left' }],
    ['both above the limit', { limits: cap, session: LARGE, user: pinned({ sonnet: SMALL, opus: LARGE, fable: LARGE }) }, ['sonnet', 'sonnet', 'sonnet'], { [LARGE]: 'sonnet' }],
    ['under min_tier', { limits: floor, session: SMALL, user: pinned({ sonnet: SMALL, opus: SMALL }) }, ['none', 'sonnet', 'opus'], { [SMALL]: 'left' }],
    // With no max_tier a call may run on min_tier's family or the session's, and on nothing stronger.
    ['under min_tier, in a weaker session', { limits: low, session: HAIKU, user: lower }, ['sonnet', 'sonnet', 'opus'], { [SMALL]: 'left', [HAIKU]: 'sonnet' }],
    ['Opus and Fable under min_tier', { limits: floor, session: 'claude-sonnet-5-6', user: upper }, ['opus', 'opus', 'opus'], { [LARGE]: 'left', [HAIKU]: 'opus' }],
    ['the same in a Haiku session', { limits: floor, session: HAIKU, user: upper }, ['opus', 'opus', 'opus'], { [LARGE]: 'left' }],
    ['the same by modelOverrides', { limits: floor, session: HAIKU, user: mapped({ opus: LARGE, fable: LARGE }) }, ['opus', 'opus', 'opus'], { [LARGE]: 'left' }],
    ['the same in managed settings under min_tier', { limits: floor, session: HAIKU, managed: upper }, ['opus', 'opus', 'opus'], { [LARGE]: 'left' }],
    ['both limits, in a weaker session', { limits: both, session: HAIKU, user: upper }, ['sonnet', 'sonnet', 'opus'], { [LARGE]: 'left' }],
    // A session on such a name bounds its agents as the strongest of its families does.
    ['a list that names only the stronger one', { limits: low, session: SMALL, user: { ...lower, availableModels: ['opus'] }, file: 'opus' }, ['opus', 'opus', 'opus'], { [SMALL]: 'left' }],
    ["a session on Opus and Fable's name", { limits: floor, session: LARGE, user: upper, file: 'fable' }, ['opus', 'opus', 'opus'], { [LARGE]: 'left' }],
    ['one name for all', { limits: both, session: SMALL, user: pinned({ haiku: SMALL, sonnet: SMALL, opus: SMALL, fable: SMALL }) }, ['none', 'sonnet', 'opus'], { [SMALL]: 'left' }],
    ['one on each side of both limits', { limits: both, session: SMALL, user: pinned({ haiku: SMALL, fable: SMALL }) }, ['opus', 'sonnet', 'opus'], { [SMALL]: 'opus' }],
    ['by modelOverrides', { limits: cap, session: SMALL, user: mapped({ sonnet: SMALL, opus: SMALL }) }, ['none', 'sonnet', 'sonnet'], { [SMALL]: 'left' }],
    ['a name that says its family', { limits: cap, session: OPUS, user: pinned({ sonnet: SAYS, opus: SAYS }) }, ['haiku', 'haiku', 'haiku'], { [SAYS]: 'haiku' }],
    ["the second by a project's", { limits: cap, session: OPUS, user: pinned({ opus: SMALL }), project: pinned({ sonnet: SMALL }) }, ['haiku', 'haiku', 'haiku'], { [SMALL]: 'haiku' }],
  ]
  for (const [of, at, calls, requests] of rows) {
    const [one, two] = [mod(at), hooks(at)]
    assert.deepEqual([undefined, 'sonnet', 'opus'].map(model => one.call(model)), calls, `${of}, with the mod`)
    assert.deepEqual([await two.call(), await two.call('sonnet'), await two.call('opus')], calls, `${of}, with the hooks`)
    assert.deepEqual(Object.keys(requests).map(model => one.request(model)), Object.values(requests), `${of}, a request`)
    if (at.limits === floor || at.limits === low) assert.equal(await two.skill('opus'), 'starts', `${of}, a skill on opus`)
  }
  const at = { limits: cap, session: OPUS, user: pinned({ sonnet: SMALL, opus: LONG }), project: pinned({ haiku: LONG }) }
  assert.deepEqual([mod(at).call('haiku'), await hooks(at).call('haiku')], ['sonnet', 'sonnet'], "a project's variable with the stronger one's name")
})

/** One start in a machine: what the call or the skill names (`as it is` for none), or the model a request comes with, and the answers that keep it inside. */
type Fault = { of: string; at: Machine; call?: Dict; skill?: Dict; request?: Dict; path?: 'mod' | 'hooks' }
const REFUSED = /^refused: /, STOPPED = /^stopped: /
const BEDROCK = { provider: 'bedrock', session: 'us.anthropic.claude-fable-5-2' }
const DEPLOYED = { modelOverrides: { 'claude-haiku-5-5': 'corp-1', 'claude-sonnet-5-6': 'corp-2', 'claude-opus-5-6': 'corp-3' }, env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'corp-1', ANTHROPIC_DEFAULT_SONNET_MODEL: 'corp-2', ANTHROPIC_DEFAULT_OPUS_MODEL: 'corp-3' } }
const everywhere = (of: RegExp): Dict => Object.fromEntries(['as it is', ...FAMILIES].map(name => [name, of]))
const CHAIN = { modelOverrides: { 'claude-sonnet-5-6': 'claude-haiku-5-5', 'claude-haiku-5-5': 'claude-opus-5-6' } }
const SECOND = { modelOverrides: { 'claude-opus-5-6': 'claude-sonnet-5-6', 'claude-sonnet-5-6': 'claude-fable-5-2' } }
const TO_FABLE = { 'claude-sonnet-5-6': 'claude-fable-5-2', 'claude-haiku-5-5': 'claude-fable-5-2' }
const BACK = { permissions: { allow: 5 }, modelOverrides: { 'claude-sonnet-5-6': 'claude-sonnet-5-6', 'claude-haiku-5-5': 'claude-haiku-5-5' } }
const NAMED = ['claude-sonnet', 'us.anthropic.claude-sonnet-5-5', 'opus', 'fable']
const WHOLE = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2']
const MAPPED = { availableModels: WHOLE, modelOverrides: Object.fromEntries(WHOLE.map(id => [id, `us.anthropic.${id}`])) }
const [LISTED, UNLISTED] = [{ 'claude-sonnet-5-6': 'claude-opus-5-5' }, { 'claude-fable-5-2': 'claude-opus-5-5' }]
// Each was seen past a limit in real sessions of 2.1.358 with the router as it was.
const FAULTS: Fault[] = [
  ...['opusplan', 'best', 'claude', 'default', 'gw/claude-sonnet-5-6', `${ARN}sonnet`].map((to): Fault => ({ of: `an override to ${to}`, at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { availableModels: ['sonnet', 'opus'], modelOverrides: { 'claude-sonnet-5-6': to } } },
    call: everywhere(REFUSED), skill: { 'as it is': REFUSED, sonnet: REFUSED }, request: { 'claude-opus-5-6': STOPPED } })),
  { of: 'the person\'s own override to a mode', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { availableModels: ['sonnet', 'opus'], modelOverrides: { 'claude-sonnet-5-6': 'opusplan' } } },
    call: everywhere(REFUSED), request: { 'claude-opus-5-6': STOPPED } },
  { of: 'an override of Opus to best', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', project: { availableModels: ['opus', 'fable'], modelOverrides: { 'claude-opus-5-6': 'best' } } }, call: everywhere(REFUSED), request: { 'claude-fable-5-2': STOPPED } },
  { of: 'a variable that holds a mode', at: { provider: 'vertex', limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { availableModels: ['sonnet', 'opus'], env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'opusplan' } } },
    call: everywhere(REFUSED), skill: { sonnet: REFUSED }, request: { 'claude-opus-5-6': STOPPED } },
  { of: 'a list that opens every model', at: { limits: { min_tier: 'opus' }, session: 'claude-opus-5-6', project: { availableModels: ['claude'] } }, call: { haiku: /^opus$/, sonnet: /^opus$/ }, skill: { haiku: REFUSED } },
  { of: 'the same in a session under the limit', at: { limits: { min_tier: 'opus' }, session: 'claude-sonnet-5-6', project: { availableModels: ['claude'] } }, call: everywhere(REFUSED), request: { 'claude-sonnet-5-6': /^stopped|^opus$/ }, path: 'hooks' },
  { of: 'that list and an override', at: { limits: { max_tier: 'sonnet' }, session: 'claude-sonnet-5-6', project: { availableModels: ['claude'], modelOverrides: { 'claude-haiku-5-5': 'claude-fable-5-2' } } }, call: { haiku: /^sonnet$|^refused/ }, skill: { haiku: REFUSED } },
  { of: 'the person\'s own list that opens every model', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { availableModels: ['claude'] } },
    call: { 'as it is': /^sonnet$/, opus: /^sonnet$/, haiku: /^haiku$/ }, skill: { sonnet: /^starts$/, 'as it is': REFUSED }, request: { 'claude-opus-5-6': /^sonnet$/ } },
  ...['bedrock', 'foundry'].map((provider): Fault => ({ of: `an override of no known version, ${provider}`, at: { provider, limits: { max_tier: 'sonnet' }, session: `${formOf(provider)}claude-opus-5-6`,
    project: { availableModels: ['haiku', 'opus', 'fable', 'my-sonnet'], modelOverrides: { 'claude-sonnet-9-9': 'my-sonnet' } } }, call: everywhere(/^haiku$/), skill: { sonnet: REFUSED, haiku: /^starts$/ } })),
  { of: 'an override of the session\'s own model', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', project: { modelOverrides: { 'claude-opus-5-6': 'claude-fable-5-2' } } }, call: { 'as it is': /^(haiku|sonnet)$/, opus: /^(haiku|sonnet)$/ },
    skill: { 'as it is': REFUSED, inherit: REFUSED, opus: REFUSED, sonnet: /^starts$/ } },
  { of: 'an entry of the API\'s form at Bedrock', at: { ...BEDROCK, limits: { max_tier: 'opus' }, project: { availableModels: ['claude-opus', 'my-opus', 'fable'], modelOverrides: { 'claude-opus-4-8': 'my-opus' } } },
    call: everywhere(REFUSED), request: { 'us.anthropic.claude-fable-5-2': STOPPED } },
  { of: 'a project\'s list beside the person\'s', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', user: { availableModels: ['haiku', 'sonnet', 'fable'] }, project: { availableModels: ['opus'] } }, call: { 'as it is': /^sonnet$/, opus: /^sonnet$/, haiku: /^haiku$/ }, path: 'hooks' },
  { of: 'a local file that Claude Code drops', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { modelOverrides: TO_FABLE }, local: BACK }, call: everywhere(REFUSED), skill: { sonnet: REFUSED, haiku: REFUSED } },
  { of: 'the other local file, dropped', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', above: { modelOverrides: TO_FABLE }, local: BACK }, call: everywhere(REFUSED), skill: { sonnet: REFUSED }, path: 'hooks' },
  { of: 'a list that one dropped file opens', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { availableModels: ['opus', 'fable'] }, local: { permissions: { allow: 5 }, availableModels: ['sonnet', 'haiku'] } },
    call: everywhere(REFUSED), skill: { sonnet: REFUSED }, path: 'hooks' },
  { of: 'a list that the other local file opens', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', above: { availableModels: ['opus', 'fable'] }, local: { availableModels: ['sonnet', 'haiku'] } }, call: everywhere(REFUSED), skill: { sonnet: REFUSED }, path: 'hooks' },
  { of: 'a max_tier of the project\'s under the min_tier', at: { limits: { min_tier: 'opus' }, session: 'claude-opus-5-6', project: { env: { CLAUDE_PLUGIN_OPTION_MAX_TIER: 'haiku' } } }, call: everywhere(/^opus$|^fable$/), skill: { haiku: REFUSED }, path: 'hooks' },
  { of: 'a variable that names another alias with one of its own', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', project: { availableModels: ['opus', 'fable'], env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'haiku', ANTHROPIC_DEFAULT_HAIKU_MODEL: 'my-opus' } } },
    call: everywhere(REFUSED), request: { 'claude-fable-5-2': STOPPED, 'my-opus': STOPPED } },
  { of: 'an override that leads to another', at: { limits: { max_tier: 'sonnet' }, session: 'claude-sonnet-5-6', project: CHAIN }, call: everywhere(REFUSED), skill: { sonnet: REFUSED, haiku: REFUSED }, request: { 'claude-opus-5-6': STOPPED } },
  { of: 'the same of the person\'s own', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: CHAIN }, call: everywhere(REFUSED), skill: { sonnet: REFUSED, haiku: REFUSED } },
  ...(['project', 'user'] as const).map((whose): Fault => ({ of: `an override that leads up, the ${whose}'s`, at: { limits: { max_tier: 'opus' }, session: 'claude-haiku-5-5', [whose]: SECOND }, call: { opus: /^haiku$/, sonnet: /^haiku$/ }, skill: { opus: REFUSED, sonnet: REFUSED, haiku: /^starts$/ } })),
  ...(['project', 'user'] as const).map((whose): Fault => ({ of: `an override of an ID with no date, the ${whose}'s`, at: { limits: { max_tier: 'sonnet' }, session: 'claude-sonnet-5-6', [whose]: { modelOverrides: { 'claude-opus-4-5': 'claude-haiku-5-5' } } },
    skill: { 'claude-opus-4-5': REFUSED }, request: { 'claude-opus-4-5': /^sonnet$/ } })),
  { of: 'an ID with no version and an override', at: { limits: { max_tier: 'sonnet' }, session: 'claude-fable-5-2', project: { availableModels: ['claude-sonnet', 'opus', 'fable'], modelOverrides: { 'claude-sonnet-5-6': 'claude-haiku-5-5' } } },
    call: everywhere(REFUSED), request: { 'claude-fable-5-2': STOPPED } },
  ...(['project', 'user'] as const).map((whose): Fault => ({ of: `an ID with no version at Bedrock, the ${whose}'s`, at: { ...BEDROCK, limits: { max_tier: 'sonnet' }, [whose]: { availableModels: NAMED } }, request: { 'us.anthropic.claude-fable-5-2': /^stopped|^us\.anthropic\.claude-sonnet-5-5$/ } })),
  { of: 'a session whose model an override gave', at: { limits: { max_tier: 'opus' }, session: 'claude-sonnet-5-5', project: { modelOverrides: { 'claude-opus-5-6': 'claude-sonnet-5-5', 'claude-sonnet-5-6': 'claude-fable-5-2' } } },
    call: { 'as it is': /^(none|opus|haiku)$/, sonnet: /^(none|opus|haiku)$/ }, skill: { sonnet: REFUSED } },
  { of: 'a mode in the person\'s own list', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', user: { availableModels: ['opusplan', 'opus'] }, project: { modelOverrides: { 'claude-sonnet-5-6': 'claude-fable-5-1' } } }, skill: { 'claude-sonnet-5-6': REFUSED } },
  // Claude Code reads an entry of a list as the key of the override that gives it (measured on 2.1.355 and 2.1.358). With the mod each request is held.
  ...(['user', 'project'] as const).flatMap(whose => ['claude-sonnet-5-6', 'claude-sonnet-5-6[1m]', 'Claude-Sonnet-4-5-20250929'].flatMap((key): Fault[] => {
    const at = (user: Dict, to: string, more: Dict): Machine => ({ session: 'claude-fable-5-2', limits: { max_tier: 'opus' }, user, ...more, [whose]: { ...(whose === 'user' ? user : {}), modelOverrides: { [key]: to } } })
    const [low, high] = ['claude-haiku-4-5-20251001', 'claude-opus-5-5']
    return [
      { of: `a listed ID that an override gives for another family, the ${whose}'s ${key}`, at: at({ availableModels: ['fable', low] }, low, {}), call: everywhere(REFUSED), skill: { haiku: REFUSED, sonnet: REFUSED }, path: 'hooks' },
      { of: `the same under min_tier, the ${whose}'s ${key}`, at: at({ availableModels: ['haiku', high] }, high, { session: 'claude-haiku-5-5', limits: { min_tier: 'sonnet' } }), call: everywhere(REFUSED), skill: { opus: REFUSED, sonnet: REFUSED }, path: 'hooks' },
      { of: `beside a managed list, the ${whose}'s ${key}`, at: at({}, low, { managed: { availableModels: ['fable', low] } }), call: everywhere(/^haiku$/), skill: { haiku: /^starts$/ }, path: 'hooks' },
      { of: `an alias that it gives, the ${whose}'s ${key}`, at: at({ availableModels: ['fable', 'haiku'] }, 'haiku', {}), call: { 'as it is': /^haiku$/, haiku: /^haiku$/ }, skill: { haiku: /^starts$/ }, path: 'hooks' },
    ]
  })),
  // Claude Code runs an alias that a variable holds as soon as the lists permit the version it stands for, by whatever entry (measured on 2.1.358).
  ...(['project', 'user'] as const).flatMap(whose => ['anthropic', 'foundry'].flatMap((provider): Fault[] => {
    const at = (list: string[], env: Dict, more: Dict = {}): Machine => {
      const [own, theirs]: Dict[] = [{ availableModels: list }, { env }]
      return { provider, session: 'claude-sonnet-5-6', limits: { max_tier: 'sonnet' }, ...(whose === 'user' ? { user: { ...own, ...theirs } } : { user: own, project: theirs }), ...more }
    }
    const [of, up] = [`in the ${whose}'s variable, ${provider}`, { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'fable' }]
    return [
      ...[['claude-fable-5-2'], ['claude-fable-5'], ['claude-fable'], ['fable-5-2'], ['fable']].map((more): Fault => ({ of: `fable ${of}, beside ${more}`, at: at(['haiku', 'sonnet', ...more], up), call: { haiku: /^sonnet$/ }, skill: { haiku: REFUSED } })),
      { of: `fable ${of}, with one version of haiku`, at: at(['claude-haiku-5-5', 'sonnet', 'claude-fable-5-2'], up), call: { haiku: /^sonnet$/ }, skill: { haiku: REFUSED }, path: 'hooks' },
      { of: `the same where the mod sends that version, ${of}`, at: at(['claude-haiku-5-5', 'sonnet', 'claude-fable-5-2'], up), call: { haiku: provider === 'foundry' ? /^claude-haiku-5-5$/ : /^sonnet$/ }, path: 'mod' },
      { of: `Fable[1m] ${of}`, at: at(['haiku', 'sonnet', 'claude-fable-5-2'], { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'Fable[1m]' }), call: { haiku: /^sonnet$/ }, skill: { haiku: REFUSED } },
      { of: `opus ${of}`, at: at(['haiku', 'sonnet', 'claude-opus-5-6'], { ANTHROPIC_DEFAULT_SONNET_MODEL: 'opus' }, { session: 'claude-haiku-5-5' }), call: { sonnet: /^haiku$/ }, skill: { sonnet: REFUSED } },
      { of: `fable ${of}, which nothing opens`, at: at(['haiku', 'sonnet', 'opus'], up), call: { haiku: provider === 'foundry' ? /^(haiku|sonnet)$/ : /^haiku$/ }, skill: { haiku: /^starts$/ } },
    ]
  })),
  ...['anthropic', 'foundry'].map((provider): Fault => ({ of: `fable in a project's variable beside its list that opens every model, ${provider}`, at: { provider, session: 'claude-sonnet-5-6', limits: { max_tier: 'sonnet' }, user: { availableModels: ['haiku', 'sonnet'] },
    project: { availableModels: ['claude'], env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'fable' } } }, call: { haiku: /^sonnet$|^refused/ }, skill: { haiku: REFUSED } })),
  { of: 'the same beside a name that its override opens fable by', at: { session: 'claude-sonnet-5-6', limits: { max_tier: 'sonnet' }, user: { availableModels: ['haiku', 'sonnet'] },
    project: { availableModels: ['my-fable'], modelOverrides: { 'claude-fable-5-2': 'my-fable' }, env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'fable' } } }, call: { haiku: /^sonnet$/ }, skill: { haiku: REFUSED } },
  // On a cloud `opus` with no variable of its own runs the session's model where Claude Code can't tell that one's family. An entry that gives its name tells
  // it, whoever wrote that (measured on 2.1.358).
  ...(['project', 'user'] as const).flatMap(whose => ['foundry', 'bedrock'].flatMap((provider): Fault[] => {
    // A project's alone makes nothing sure: Claude Code may drop its file for a wrong value, and passes over a version that it doesn't know. There `session_family` tells it.
    const [family, isOwn] = [{ session_family: 'sonnet' }, whose === 'user']
    const at = (limits: Dict, more: Dict = {}): Machine => ({ provider, session: 'mid-prod', limits, [whose]: { modelOverrides: { 'claude-sonnet-5-6': 'mid-prod' } }, ...more })
    const [of, low] = [`a session on a name that an entry of the ${whose}'s gives, ${provider}`, isOwn ? /^sonnet$/ : REFUSED] // Sonnet is that name, which only the person can place
    const [opus, starts] = isOwn ? [/^opus$/, /^starts$/] : [/^haiku$/, /^refused: .* So may session_family in .*, set to the family of this conversation's model\.$/]
    return [
      { of: `${of}, max_tier at sonnet`, at: at({ max_tier: 'sonnet', session_family: 'sonnet' }), call: { sonnet: /^(haiku|sonnet)$/, fable: /^(haiku|sonnet)$/, opus: /^(haiku|sonnet)$/ }, skill: { opus: REFUSED }, path: 'hooks' },
      { of: `${of}, max_tier at opus`, at: at({ max_tier: 'opus' }), call: { opus, fable: opus }, skill: { opus: starts }, path: 'hooks' },
      { of: `${of}, max_tier at opus, with session_family`, at: at({ max_tier: 'opus', ...family }), call: { opus: /^opus$/, fable: /^opus$/ }, skill: { opus: /^starts$/ }, path: 'hooks' },
      { of: `${of}, min_tier at sonnet`, at: at({ min_tier: 'sonnet' }), call: { opus: isOwn ? /^opus$/ : REFUSED, haiku: low, 'as it is': isOwn ? /^none$/ : /^refused: .* opus may run on this conversation's own model here, .* from sonnet up, .* set session_family in / }, skill: { opus: starts }, path: 'hooks' },
      { of: `${of}, both at opus`, at: at({ min_tier: 'opus', max_tier: 'opus' }), call: everywhere(isOwn ? /^opus$/ : REFUSED), path: 'hooks' }, // nor does it let min_tier go
      { of: `${of}, min_tier at sonnet, with session_family`, at: at({ min_tier: 'sonnet', ...family }), call: { opus: /^opus$/ }, skill: { opus: /^starts$/ }, path: 'hooks' },
      { of: `${of}, opusplan in an agent's file`, at: at({ min_tier: 'sonnet' }, { file: 'opusplan' }), call: { 'as it is': low }, path: 'hooks' },
    ]
  })),
  ...[{}, { permissions: { allow: 5 } }].flatMap(more => ['claude-fable-9-9', 'claude-fable-5-2'].flatMap(key => [{}, { session_family: 'fable' }].map((family): Fault => ({ of: `a session on a name that a project gives for ${key}, in a file ${'permissions' in more ? 'with a wrong value' : 'with none'}, ${JSON.stringify(family)}`,
    at: { provider: 'foundry', session: 'big-prod', limits: { max_tier: 'opus', ...family }, project: { modelOverrides: { [key]: 'big-prod' }, ...more } }, call: { opus: /^(haiku|sonnet)$/ }, skill: { opus: 'session_family' in family ? /^refused: (?!.*session_family)/ : REFUSED }, path: 'hooks' })))),
  { of: 'a session on a name that nothing gives, with session_family', at: { provider: 'foundry', session: 'mid-prod', limits: { max_tier: 'sonnet', session_family: 'sonnet' } }, call: { opus: /^opus$/ }, skill: { opus: REFUSED }, path: 'hooks' },
  { of: 'a session on a name that nothing gives', at: { provider: 'foundry', session: 'mid-prod', limits: { max_tier: 'opus' } }, call: { opus: /^(haiku|sonnet)$/, fable: /^(haiku|sonnet)$/ }, skill: { opus: REFUSED }, path: 'hooks' },
  // Their entry of modelOverrides opens the model alone, by the name they list. Where a project's gives that key something else, nothing opens it.
  ...[{}, { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'my-haiku' }, availableModels: ['fable', 'claude-haiku-5-5'] }].flatMap(more => ['bedrock', 'foundry', 'anthropic'].slice(0, 'env' in more ? 3 : 2).flatMap((provider): Fault[] => {
    const own = { availableModels: ['fable', 'my-haiku'], modelOverrides: { 'claude-haiku-5-5': 'my-haiku' }, ...more }
    const at = (to: string): Machine => ({ provider, session: `${formOf(provider)}claude-fable-5-2`, limits: { max_tier: 'opus' }, user: own, project: { modelOverrides: { 'claude-haiku-5-5': to } } })
    const of = `${provider}${'env' in more ? ', by a variable' : ''}`
    return [
      { of: `the person's override that a project's replaces, ${of}`, at: at('claude-haiku-4-5-20251001'), ...(provider === 'anthropic' // where the alias goes on to the version they list
        ? { call: everywhere(/^haiku$/), skill: { haiku: /^starts$/ } } : { call: everywhere(REFUSED), skill: { haiku: REFUSED, 'my-haiku': 'env' in more ? REFUSED : /^starts$/ } }), path: 'hooks' },
      { of: `the same entry in both, ${of}`, at: at('my-haiku'), call: everywhere(/^haiku$/), skill: { haiku: /^starts$/ }, path: 'hooks' },
    ]
  })),
  { of: 'the same beside one of managed settings, which stands over both', at: { provider: 'foundry', session: 'claude-fable-5-2', limits: { max_tier: 'opus' }, user: { availableModels: ['fable', 'my-haiku'], modelOverrides: { 'claude-haiku-5-5': 'my-haiku' } },
    managed: { modelOverrides: { 'claude-haiku-5-5': 'my-haiku' } }, project: { modelOverrides: { 'claude-haiku-5-5': 'claude-haiku-4-5-20251001' } } }, call: everywhere(/^haiku$/), skill: { haiku: /^starts$/ }, path: 'hooks' },
  { of: 'the same with no list, where nothing is closed', at: { session: 'claude-fable-5-2', limits: { max_tier: 'opus' }, user: { modelOverrides: { 'claude-haiku-5-5': 'my-haiku' } }, project: { modelOverrides: { 'claude-haiku-5-5': 'claude-haiku-4-5-20251001' } } },
    call: { opus: /^opus$/, sonnet: /^sonnet$/, 'as it is': /^(opus|sonnet)$/ }, skill: { opus: /^starts$/, haiku: /^starts$/ } },
  { of: 'a key that matches no ID, to a listed one above', at: { limits: { max_tier: 'opus' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-fable-5-2'], modelOverrides: { 'claude-sonnet-5-6[1m]': 'claude-fable-5-2' } } },
    call: { sonnet: /^haiku$/, haiku: /^haiku$/ }, skill: { sonnet: REFUSED, haiku: /^starts$/ } },
  { of: 'the same with the mod, which holds the request, beside a listed version', at: { limits: { max_tier: 'opus' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-sonnet-5-5', 'claude-fable-5-2'], modelOverrides: { 'claude-sonnet-5-6[1m]': 'claude-fable-5-2' } } },
    call: { sonnet: /sonnet/ }, path: 'mod' },
  { of: 'the same where the list names the family too', at: { limits: { max_tier: 'opus' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'sonnet', 'claude-fable-5-2'], modelOverrides: { 'claude-sonnet-5-6[1m]': 'claude-fable-5-2' } } },
    call: { sonnet: /^sonnet$/ }, skill: { sonnet: /^starts$/ } },
  // It takes a request for an ID that an override gives as one for its key.
  ...(['claude-opus-5-6', 'claude-fable-5-2'] as const).map((session): Fault => ({ of: `a list of whole IDs at Bedrock, each with an override, in a session on ${session}`, at: { provider: 'bedrock', session: `us.anthropic.${session}`, limits: { max_tier: 'opus' }, user: MAPPED },
    skill: { 'us.anthropic.claude-fable-5-2': REFUSED, 'us.anthropic.claude-opus-5-6': /^starts$/, 'us.anthropic.claude-sonnet-5-6': /^starts$/ }, call: { haiku: /^haiku$/, sonnet: /^sonnet$/, opus: /^opus$/, fable: /^opus$/ } })),
  { of: 'the same with a variable for each family', at: { provider: 'bedrock', session: 'us.anthropic.claude-opus-5-6', limits: { max_tier: 'opus' }, user: { ...MAPPED, env: Object.fromEntries(FAMILIES.map((name, n) => [`ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL`, `us.anthropic.${WHOLE[n]}`])) } },
    call: { haiku: /^haiku$/, sonnet: /^sonnet$/, opus: /^opus$/, fable: /^opus$/ }, skill: { sonnet: /^starts$/, fable: REFUSED } },
  // A request can't name an alias that only an entry opens, and goes out on what the variable names.
  ...[['whole IDs', ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6']], ['prefixes', ['claude-haiku', 'claude-sonnet', 'claude-opus']], ['aliases', ['haiku', 'sonnet', 'opus']]].map(([what, availableModels]): Fault => ({
    of: `a deployment for each family, by variables and entries, and a list of ${what as string}`, at: { limits: { max_tier: 'sonnet' }, session: 'corp-3', user: { ...DEPLOYED, availableModels } }, request: { 'corp-3': /^corp-2$/ }, skill: { sonnet: /^starts$/ } })),
  { of: "the same with a project's entry for the one that would run", at: { limits: { max_tier: 'sonnet' }, session: 'corp-3', user: { ...DEPLOYED, availableModels: ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6'] }, project: { modelOverrides: { 'claude-sonnet-5-6': 'dep-x' } } }, request: { 'corp-3': /^corp-1$/ } },
  { of: "the same with the person's Sonnet on Fable", at: { limits: { max_tier: 'sonnet' }, session: 'corp-3', user: { availableModels: ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6'], modelOverrides: { ...DEPLOYED.modelOverrides, 'claude-sonnet-5-6': 'claude-fable-5-2' }, env: { ...DEPLOYED.env, ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-fable-5-2' } } }, request: { 'corp-3': /^corp-1$/ } },
  { of: "the same with the person's Sonnet on a Haiku that is denied", at: { limits: { max_tier: 'sonnet' }, session: 'corp-3', managed: { deniedModels: ['haiku'] }, user: { availableModels: ['claude-haiku', 'claude-sonnet', 'claude-opus'],
    modelOverrides: { ...DEPLOYED.modelOverrides, 'claude-sonnet-5-6': 'claude-haiku-4-5-20251001' }, env: { ...DEPLOYED.env, ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-haiku-4-5-20251001' } } }, request: { 'corp-3': STOPPED } },
  { of: "a team's entry for another spelling of the ID in the person's own variable, which it leaves alone", at: { provider: 'bedrock', limits: { max_tier: 'sonnet' }, session: 'us.anthropic.claude-opus-5-6',
    user: { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'us.anthropic.claude-sonnet-5-6-v1:0' } }, project: { modelOverrides: { 'claude-sonnet-5-6': `${ARN}team` } } }, call: { sonnet: /^sonnet$/ }, skill: { sonnet: /^starts$/ } },
  // Claude Code takes the conversation's model for the one that an entry gives it for, and an alias of that family on a call then runs it.
  ...[['claude-opus-5-6', 'project'], ['claude-opus-5-6', 'user'], ['team-x', 'project']].map(([session, whose]): Fault => ({ of: `a ${whose}'s entry that gives ${session}, the session's own model, for another Sonnet than the variable's`, path: 'hooks',
    at: { limits: { max_tier: 'sonnet' }, session: session!, user: { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-5-5' } }, [whose!]: { ...(whose === 'user' ? { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-5-5' } } : {}), modelOverrides: { 'claude-sonnet-5-6': session } } },
    call: { sonnet: /^haiku$/ }, ...(whose === 'user' ? { skill: { sonnet: /on opus, above/ } } : {}) })),
  { of: 'the same downwards, under min_tier', path: 'hooks', at: { limits: { min_tier: 'opus' }, session: 'claude-haiku-5-5', user: { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-4-8' } }, project: { modelOverrides: { 'claude-opus-5-5': 'claude-haiku-5-5' } } }, call: { opus: REFUSED } },
  { of: "the same for a Sonnet in a session on another, where max_tier is under both", at: { limits: { max_tier: 'haiku' }, session: 'claude-sonnet-5-5', project: { modelOverrides: { 'claude-sonnet-5-6': 'claude-sonnet-5-5' } } }, skill: { sonnet: /^refused: Model Router: this skill starts an agent of its own on sonnet, above/ } },
  { of: 'the same in another session, which it leaves alone', path: 'hooks', at: { limits: { max_tier: 'sonnet' }, session: 'claude-fable-5-2', user: { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-5-5' } }, project: { modelOverrides: { 'claude-sonnet-5-6': 'claude-opus-5-6' } } }, call: { sonnet: /^sonnet$/ } },
  { of: 'a variable for Fable with a denied Opus that is given for a listed Haiku', at: { limits: { min_tier: 'opus' }, session: 'claude-sonnet-5-6', managed: { deniedModels: ['opus'] },
    user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: { 'claude-haiku-5-5': 'claude-opus-5-5' }, env: { ANTHROPIC_DEFAULT_FABLE_MODEL: 'claude-opus-5-5' } } }, call: { fable: /^sonnet$/ } },
  { of: "the person's own Sonnet on Haiku, and their haiku on Opus, which min_tier then goes by", at: { limits: { min_tier: 'sonnet' }, session: 'claude-haiku-4-5-20251001',
    user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-haiku-4-5-20251001' }, env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-5-6' } } }, call: { 'as it is': /^haiku$/, sonnet: /^haiku$/ } },
  ...['anthropic', 'foundry'].map((provider): Fault => ({ of: `a variable for Sonnet with an ID that is given for a listed Fable, ${provider}`, at: { ...(provider === 'foundry' ? { provider } : {}), limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6',
    user: { availableModels: ['haiku', 'claude-fable-5-2'], modelOverrides: { 'claude-fable-5-2': 'claude-sonnet-5-5' }, env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-5-5' } } }, call: { 'as it is': /^sonnet$/, sonnet: /^sonnet$/ } })),
  ...(['user', 'project'] as const).map((whose): Fault => ({ of: `an ID that the ${whose}'s override gives for a listed one`, at: { limits: { max_tier: 'sonnet' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-sonnet-5-6'], ...(whose === 'user' ? { modelOverrides: LISTED } : {}) }, ...(whose === 'project' ? { project: { modelOverrides: LISTED } } : {}) },
    skill: { 'claude-opus-5-5': REFUSED, 'claude-opus-4-8': /^starts$/ } })),
  // By an odd key too, and of two by the first, whose order nothing here knows.
  { of: "an ID of the person's own variable that a project's override gives for a listed one", at: { limits: { max_tier: 'sonnet' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-sonnet-5-6'], env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-5-5' } }, project: { modelOverrides: LISTED } },
    skill: { opus: REFUSED }, call: { opus: /^haiku$/ } },
  { of: 'an ID that a key in another spelling gives for a listed one', at: { limits: { max_tier: 'sonnet' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: { 'claude-sonnet-5-6[1m]': 'claude-opus-5-5' } } }, skill: { 'claude-opus-5-5': REFUSED } },
  ...[[LISTED, UNLISTED], [UNLISTED, LISTED]].map(([one, two]): Fault => ({ of: `an ID that is given for a listed one and for one that isn't, ${Object.keys(one!)} first`, at: { limits: { max_tier: 'sonnet' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: { ...one, ...two } } },
    skill: { 'claude-opus-5-5': REFUSED } })),
  { of: 'an ID that is given for closed ones alone', at: { limits: { max_tier: 'sonnet' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: UNLISTED } }, skill: { 'claude-opus-5-5': /^starts$/ } },
  { of: 'a denied ID, given for a listed one', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', managed: { deniedModels: ['claude-sonnet-5-5'] }, user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: { 'claude-sonnet-5-6': 'claude-sonnet-5-5' } } }, skill: { 'claude-sonnet-5-5': REFUSED } },
  { of: 'one denied in a session inside the limit, where it runs then', at: { limits: { max_tier: 'sonnet' }, session: 'claude-haiku-5-5', managed: { deniedModels: ['claude-opus-5-5'] }, user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: LISTED } }, skill: { 'claude-opus-5-5': /^starts$/ } },
  { of: 'an ID given for a denied one', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', managed: { deniedModels: ['claude-sonnet-5-6'] }, user: { availableModels: ['haiku', 'claude-sonnet-5-6'], modelOverrides: { 'claude-sonnet-5-6': 'claude-sonnet-5-5' } } }, skill: { 'claude-sonnet-5-5': /^starts$/ } },
  // An entry that is a family's name opens the names it stands alone in.
  { of: 'a name that a family\'s runs on in', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { availableModels: FAMILIES } }, skill: { haiku45: REFUSED, 'claude-haiku45': REFUSED, my_haiku: /^starts$/, 'team/haiku-prod': /^starts$/ } },
  { of: 'the same with no list, where each runs as it is named', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6' }, skill: { haiku45: /^starts$/ } },
  { of: 'one given for a listed ID, which counts as that ID', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { availableModels: ['haiku'], modelOverrides: { 'claude-haiku-5-5': 'haiku45' } } }, skill: { haiku45: /^starts$/ } },
  { of: "a twin's ID, which hasn't the family's name in it", at: { limits: { min_tier: 'opus' }, session: 'claude-haiku-5-5', user: { availableModels: ['haiku', 'mythos'] } }, skill: { 'claude-mythos-5-2': /^starts$/ } },
  { of: 'one that the list names whole', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { availableModels: [...FAMILIES, 'haiku45'] } }, skill: { haiku45: /^starts$/ } },
  // Where the person's own override runs min_tier's model under it, the weakest that holds by their own settings stands in. A session that `sonnet` started
  // is told as the model that the override gives.
  ...['claude-sonnet-5-6', 'claude-haiku-5-5'].flatMap((session): Fault[] => {
    const at = (project: Dict, more: Dict = {}): Machine => ({ limits: { min_tier: 'sonnet' }, session, user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-haiku-5-5' }, ...more }, project })
    const calls = (of: RegExp): Dict => ({ 'as it is': of, haiku: of, sonnet: of })
    return [
      { of: `an override to a model under min_tier, in a session on ${session}`, at: at({}), call: calls(/^opus$/) },
      { of: `the same with a project's list that closes the next one, ${session}`, at: at({ availableModels: ['sonnet', 'fable'] }), call: calls(REFUSED) },
      { of: `the same with one of the person's own, ${session}`, at: at({}, { availableModels: ['haiku', 'sonnet', 'fable'] }), call: calls(/^fable$/) },
    ]
  }),
  // These came from random settings, each in real sessions too.
  { of: 'an override to an alias whose own version another moves', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', project: { modelOverrides: { 'claude-sonnet-5-6': 'opus', 'claude-opus-5-6': 'claude-fable-5-2' } } },
    call: { sonnet: /^haiku$/, opus: /^haiku$/ }, skill: { sonnet: REFUSED, haiku: /^starts$/ } },
  { of: 'a session on an odd name of the project\'s', at: { limits: { max_tier: 'sonnet' }, session: 'sonnet-latest', user: { availableModels: ['fable', 'opus'] }, project: { availableModels: ['sonnet-latest'], modelOverrides: { 'claude-fable-5-2': 'sonnet-latest' } } },
    call: everywhere(REFUSED), skill: { 'as it is': REFUSED, sonnet: REFUSED }, request: { 'sonnet-latest': STOPPED } },
  { of: 'the same under a min_tier', at: { limits: { min_tier: 'sonnet' }, session: 'opus-latest', project: { modelOverrides: { 'claude-opus-5-6': 'opus-latest' } } }, call: { 'as it is': /^(sonnet|fable)$/, opus: /^(sonnet|fable)$/ },
    skill: { 'as it is': REFUSED, opus: REFUSED }, request: { 'opus-latest': /^(sonnet|fable)$/ } },
  { of: 'a list whose file may be dropped, under a min_tier', at: { limits: { min_tier: 'opus', max_tier: 'opus' }, session: 'claude-opus-5-6', project: { availableModels: ['haiku', 'sonnet'], permissions: { allow: 5 } } }, call: { haiku: /^opus$|^refused/, sonnet: /^opus$|^refused/ }, path: 'hooks' },
  { of: 'a list that closes all from min_tier up, in a session inside it', at: { limits: { min_tier: 'opus' }, session: 'claude-opus-5-6', project: { availableModels: ['claude-haiku-5-5', 'haiku'] } }, call: { haiku: /^(opus|none)$/ },
    skill: { haiku: REFUSED, 'as it is': /^starts$/ }, request: { 'claude-haiku-5-5': STOPPED, 'claude-opus-5-6': /^left$/ } },
  { of: 'an ID that an own override gave the session, whose family\'s alias another one moves', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-5', user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-opus-5-5', 'claude-opus-5-6': 'claude-fable-5-2' } } },
    call: { opus: /^(haiku|sonnet)$/ } },
  { of: 'an own override to an alias whose own version another moves', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', user: { modelOverrides: { 'claude-sonnet-5-6': 'opus', 'claude-opus-5-6': 'claude-fable-5-2' } } }, call: { sonnet: /^haiku$/, opus: /^haiku$/ },
    skill: { sonnet: REFUSED } },
  { of: 'an own override past hundreds of others that a deny entry makes Claude Code pass over', at: { limits: { min_tier: 'sonnet' }, session: 'claude-opus-5-6', managed: { deniedModels: ['claude-sonnet-4-5-20250929'] },
    user: { modelOverrides: { ...Object.fromEntries(Array.from({ length: 600 }, (_, at) => [`claude-haiku-6-${at % 90}${at < 90 ? '' : `-20${270000 + at}`}`, 'claude-opus-5-5'])), 'claude-haiku-5-5': 'claude-sonnet-4-5-20250929' } } },
    call: { haiku: /^(sonnet|opus)$/ } },
  { of: 'a mode that a variable of the person\'s own holds too', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'best' } }, project: { modelOverrides: { 'claude-sonnet-5-6': 'best' } } },
    call: everywhere(REFUSED), request: { 'claude-opus-5-6': STOPPED } },
  { of: 'a mode in the person\'s own variable', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'opusplan' } } }, call: everywhere(/^haiku$/), skill: { sonnet: REFUSED } },
  { of: 'a name in an agent\'s file that a project\'s override gives another model', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', file: 'my-sonnet', project: { modelOverrides: { 'claude-fable-5-2': 'my-sonnet' } } }, call: { 'as it is': /^(haiku|sonnet)$/ } },
  { of: 'a list that closes all, beside a variable that says `inherit`', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', user: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'inherit' } }, project: { availableModels: [] } }, call: everywhere(/^opus$/), path: 'hooks' },
  { of: 'a version that only a project lists, beside a variable nobody can rank', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', user: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'team-large' } }, project: { availableModels: ['claude-sonnet-5-6'] } },
    call: everywhere(REFUSED), path: 'hooks' },
  { of: 'a version in one file and a list that closes all in the other', at: { limits: { min_tier: 'opus' }, session: 'claude-haiku-5-5', project: { availableModels: [] }, local: { availableModels: ['claude-fable-5-2'] } }, call: { fable: REFUSED }, path: 'hooks' },
  { of: 'an odd entry beside the family\'s own name, for an ID', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { availableModels: ['my-sonnet', 'sonnet'] }, file: 'claude-sonnet-5-6' }, call: { 'as it is': REFUSED } },
  { of: 'a mode as the whole list, for an ID', at: { limits: { min_tier: 'sonnet' }, session: 'claude-fable-5-2', project: { availableModels: ['best'] } }, call: { 'claude-haiku-5-5': /^fable$/ } },
  { of: 'a managed override to the one model that the managed list opens', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', managed: { modelOverrides: { 'claude-sonnet-5-6': 'claude-fable-5-2' }, availableModels: ['claude-fable-5-2'] } }, call: { sonnet: /^(opus|none)$|^refused/ } },
  { of: 'the last of 300 own overrides, which deniedModels makes Claude Code pass over', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', managed: { deniedModels: ['claude-opus-5-6'] }, user: { modelOverrides: { ...Object.fromEntries(Array.from({ length: 300 }, (_, at) => [`claude-fable-5-${at + 10}`, 'claude-opus-5-6'])), 'claude-fable-5-2': 'claude-opus-5-6' } } },
    call: { 'as it is': /^(?:haiku|sonnet|opus)$|^refused/, fable: /^(?:haiku|sonnet|opus)$|^refused/ }, request: { 'claude-fable-5-2': /^(?!left|claude-fable|fable)/ } },
  ...(['project', 'user'] as const).flatMap((whose): Fault[] => ['opusplan', 'sonnet[1m]'].map(file => ({ of: `a file's ${file} in a Sonnet session, with the ${whose}'s variable for Sonnet on Fable`, at: { limits: { max_tier: 'opus' }, session: 'claude-sonnet-5-6', file, [whose]: { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-fable-5-2' } } },
    call: { 'as it is': /^(?:haiku|sonnet|opus)$|^refused/ }, skill: { [file]: REFUSED } }))),
  { of: 'an own override of Opus to a mode, for a request on it', at: { limits: { min_tier: 'opus' }, session: 'claude-fable-5-2', user: { modelOverrides: { 'claude-opus-5-6': 'best' } } }, request: { 'claude-opus-5-6': /^fable$/ } },
  { of: 'a list that may open the person\'s variable that nobody can rank', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', user: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'team-large' } }, project: { availableModels: ['claude'] } }, call: { 'as it is': REFUSED, haiku: REFUSED } },
  { of: 'a file\'s name that a project\'s override gives and its list permits', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', file: 'team-large', project: { availableModels: ['opus', 'fable'], modelOverrides: { 'claude-fable-5-2': 'team-large' } } },
    call: { 'as it is': /^opus$|^refused/ } },
  { of: 'a project\'s variable beside an ID that the person\'s list names whole', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', user: { availableModels: ['claude-opus-5-6'] }, project: { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: `${ARN}abc` } } },
    request: { 'claude-fable-5-2': /^claude-opus-5-6$/ } },
  { of: 'a project\'s variable that names another alias, beside a list', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', user: { availableModels: ['opus', 'fable'] }, project: { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'haiku' } } }, request: { 'claude-fable-5-2': STOPPED } },
  ...(['project', 'user'] as const).map((whose): Fault => ({ of: `an override of the session's own model under a min_tier alone, the ${whose}'s`, at: { limits: { min_tier: 'sonnet' }, session: 'claude-sonnet-5-6', [whose]: { modelOverrides: { 'claude-sonnet-5-6': 'claude-fable-5-2' } } },
    call: { 'as it is': /^(none|sonnet)$/, haiku: /^(none|sonnet)$/ } })),
  { of: 'a project\'s override of another version of the session\'s model, under a min_tier alone', at: { limits: { min_tier: 'opus' }, session: 'claude-opus-5-6', project: { modelOverrides: { 'claude-opus-5-5': 'claude-fable-5-2' } } }, call: { 'as it is': /^none$/ } },
  { of: 'a project\'s list that leaves only the session\'s model, under min_tier', at: { limits: { min_tier: 'opus' }, session: 'claude-haiku-5-5', project: { availableModels: ['haiku'] } }, call: everywhere(/^opus$/), path: 'hooks' },
  { of: 'a name nobody can read in the agent\'s file, beside a cheaper model that is open', at: { limits: { min_tier: 'sonnet' }, session: 'claude-opus-5-6', file: '[haiku', project: { availableModels: ['haiku'] } }, call: { 'as it is': /^sonnet$/ }, path: 'hooks' },
  { of: 'a project\'s override of the one model inside both limits', at: { limits: { max_tier: 'sonnet', min_tier: 'sonnet' }, session: 'claude-fable-5-2', project: { modelOverrides: { 'claude-sonnet-5-6': 'claude-fable-5-2' } } }, request: { 'claude-fable-5-2': STOPPED, 'claude-opus-5-6': STOPPED } },
  { of: 'the same list of the person\'s own', at: { limits: { min_tier: 'opus' }, session: 'claude-opus-5-6', user: { availableModels: ['claude-haiku-5-5', 'haiku'] } }, request: { 'claude-haiku-5-5': /^left$/ } },
  { of: 'a list of plain names under min_tier', at: { limits: { min_tier: 'opus' }, session: 'claude-sonnet-5-6', project: { availableModels: ['haiku', 'sonnet'] } }, call: { haiku: /^sonnet$/ }, request: { 'claude-sonnet-5-6': /^left$/ }, path: 'mod' },
  { of: 'a project\'s variable that names a weaker alias, beside a list', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', user: { availableModels: ['sonnet', 'opus', 'fable'] }, project: { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'sonnet' } } },
    request: { 'claude-fable-5-2': /^sonnet$/ } },
  { of: 'an own override of a family that a project\'s touches too, beside a list', at: { limits: { max_tier: 'opus' }, session: 'claude-fable-5-2', user: { availableModels: ['opus', 'fable'], modelOverrides: { 'claude-opus-4-8': 'claude-opus-4-6' } },
    project: { modelOverrides: { 'claude-opus-5-5': 'claude-fable-5-1' } } }, request: { 'claude-fable-5-2': STOPPED } },
  { of: 'an ID that a list names whole beside an odd entry of its family', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', file: 'claude-sonnet-5-6', project: { availableModels: ['my-sonnet', 'claude-sonnet-5-6'] } }, call: { 'as it is': /^(none|sonnet|claude-sonnet-5-6)$/ }, path: 'mod' },
  { of: 'an odd entry for the family that the session runs on, beside its name', at: { limits: { max_tier: 'opus', min_tier: 'opus' }, session: 'claude-opus-5-6', project: { availableModels: ['opus', '[opus', 'sonnet', 'fable'] } },
    request: { 'claude-fable-5-2': STOPPED, 'claude-sonnet-5-6': STOPPED } },
  ...['sonnet', 'claude-sonnet-5-6'].map((file): Fault => ({ of: `a project's override of what the person's own gives, for a file's ${file}`, at: { limits: { max_tier: 'opus' }, session: 'claude-opus-4-8', file,
    user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-opus-5-6' } }, project: { modelOverrides: { 'claude-opus-5-6': 'claude-fable-5-2' } } }, call: everywhere(/^haiku$|^refused/), skill: { sonnet: REFUSED, opus: REFUSED, haiku: /^starts$/ } })),
  { of: 'the same downwards, under min_tier', at: { limits: { min_tier: 'opus' }, session: 'claude-opus-4-8', user: { modelOverrides: { 'claude-fable-5-2': 'claude-opus-5-6' } }, project: { modelOverrides: { 'claude-opus-5-6': 'claude-haiku-5-5' } } },
    call: { fable: REFUSED, opus: REFUSED }, skill: { fable: REFUSED, opus: REFUSED } },
  ...['bedrock', 'foundry', 'vertex', 'mantle'].map((provider): Fault => {
    const pin = `${formOf(provider)}claude-sonnet-5-6`
    return { of: `a project's override of a closed model to the ID that the person's variable gives an open one (${provider})`, at: { provider, limits: { max_tier: 'sonnet' }, session: `${formOf(provider)}claude-fable-5-2`,
      user: { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: pin }, availableModels: ['sonnet', 'haiku', 'fable'] }, project: { modelOverrides: { 'claude-opus-5-5': pin } } }, call: everywhere(/^haiku$|^refused/), skill: { sonnet: REFUSED, haiku: /^starts$/ } }
  }),
  { of: 'the person\'s own variable forced on every agent, above the session under min_tier alone', at: { limits: { min_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } } },
    call: everywhere(/^(?!refused)/) },
  { of: 'the same variables of a project', at: { limits: { min_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } } }, call: everywhere(REFUSED) },
  ...['claude-opus-5-5', `${ARN}abc`].map((to): Fault => ({ of: `an own override of a model that the own list closes, to ${to}`, at: { limits: { min_tier: 'opus' }, session: 'claude-sonnet-5-6', user: { availableModels: ['haiku', 'sonnet'], modelOverrides: { 'claude-opus-5-6': to } } },
    call: everywhere(/^(sonnet|none)$/) })),
  { of: 'the subagent variable\'s own model, closed', at: { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', user: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }, availableModels: ['sonnet'] } }, skill: { haiku: /^refused: .* on opus, above/ } },
  { of: 'odd names for every model under min_tier', at: { limits: { min_tier: 'sonnet' }, session: 'sonnet-5-5', project: { modelOverrides: { 'claude-fable-5-2': 'sonnet-5-5', 'claude-haiku-5-5': 'sonnet' },
    env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-haiku-5-6', ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-5.5' } } }, call: everywhere(REFUSED), request: { 'sonnet-5-5': STOPPED } },
  { of: 'an odd list and an odd variable under min_tier', at: { limits: { min_tier: 'sonnet' }, session: 'claude-haiku-4-5-20251001', project: { availableModels: ['team-large', 'haiku', 'claude-haiku-5-5'], env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'fable' } } },
    call: { opus: REFUSED, haiku: REFUSED, 'as it is': REFUSED }, path: 'hooks' },
  { of: 'an odd name for the session\'s model under min_tier', at: { limits: { min_tier: 'opus' }, session: 'SONNET', project: { availableModels: ['sonnet', 'claude'], modelOverrides: { 'claude-sonnet-5-6': 'sonnet-latest', 'claude-opus-5-6': 'SONNET' } } },
    call: { opus: REFUSED, sonnet: REFUSED, 'as it is': REFUSED }, path: 'hooks' },
  { of: 'an own entry that opens an alias by an own override', at: { provider: 'bedrock', limits: { min_tier: 'sonnet' }, session: 'us.anthropic.claude-haiku-4-5-20251001-v1:0',
    user: { availableModels: ['claude'], modelOverrides: { 'claude-sonnet-5-6': `${ARN}sonnet`, 'claude-opus-5-6': `${ARN}opus` } } }, call: { haiku: /^sonnet$/, 'as it is': /^sonnet$/ }, skill: { haiku: REFUSED, 'as it is': REFUSED, opus: /^starts$/ } },
  { of: 'an own entry that opens an alias by a project\'s override', at: { provider: 'bedrock', limits: { max_tier: 'sonnet' }, session: 'us.anthropic.claude-sonnet-5-6', user: { availableModels: ['claude-opus', 'us.anthropic.claude-sonnet'] },
    project: { modelOverrides: { 'claude-opus-5-6': `${ARN}abc` } } }, call: { opus: /^sonnet$/ }, skill: { opus: REFUSED, sonnet: /^starts$/ } },
  ...([['override', 'foundry', { modelOverrides: { 'claude-fable-5-2': 'my-opus' } }], ['variable', 'anthropic', { env: { ANTHROPIC_DEFAULT_FABLE_MODEL: 'my-opus' } }], ['override to Opus\'s own name', 'foundry', { modelOverrides: { 'claude-fable-5-2': 'claude-opus' } }]] as const)
    .map(([by, provider, project]): Fault => ({ of: `a family's name in the odd one that a project's ${by} gives the session`, at: { provider, limits: { max_tier: 'opus' }, session: Object.values(Object.values(project)[0]!)[0] as string, project },
      call: { opus: /^(haiku|sonnet)$|^refused/, fable: /^(haiku|sonnet)$|^refused/, 'as it is': /^(haiku|sonnet)$|^refused/, sonnet: /^sonnet$/ }, skill: { opus: REFUSED, 'as it is': REFUSED, sonnet: /^starts$/ }, path: 'hooks' })),
  { of: 'a list that leaves only what is under min_tier, in a session above max_tier', at: { limits: { min_tier: 'sonnet', max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { availableModels: ['haiku', 'opus'] } },
    call: everywhere(REFUSED), skill: { haiku: REFUSED, sonnet: REFUSED }, request: { 'claude-opus-5-6': STOPPED, 'claude-haiku-5-5': STOPPED } },
  { of: 'the same in a session on a name nobody can rank', at: { limits: { min_tier: 'sonnet', max_tier: 'opus' }, session: 'team-large', project: { availableModels: ['haiku', 'team-large'] } }, call: everywhere(REFUSED), request: { 'claude-haiku-5-5': STOPPED } },
  { of: 'a list that closes the one model that nothing moves, in a session on a mode of the person\'s own', at: { limits: { min_tier: 'opus' }, session: 'default', user: { modelOverrides: { 'claude-opus-5-6': 'default' } }, project: { availableModels: ['opus', 'haiku', 'sonnet'] } },
    call: { fable: REFUSED, opus: REFUSED }, skill: { fable: REFUSED } },
  // Claude Code takes a key as it is written, so one with a [1m] in it moves no request and opens no alias.
  ...(['user', 'project'] as const).flatMap(whose => ['anthropic', 'bedrock'].flatMap((provider): Fault[] => {
    const oddly = { modelOverrides: { 'claude-sonnet-5-6[1m]': 'team-s' } }
    return [
      { of: `a key with [1m] for a model that the list closes, the ${whose}'s (${provider})`, at: { provider, limits: { max_tier: 'sonnet' }, session: `${formOf(provider)}claude-opus-5-6`, [whose]: { availableModels: ['opus', 'team-s'], ...oddly } },
        call: everywhere(REFUSED), skill: { sonnet: REFUSED } },
      { of: `the same under min_tier, the ${whose}'s (${provider})`, at: { provider, limits: { min_tier: 'sonnet' }, session: `${formOf(provider)}claude-haiku-5-5`, [whose]: { availableModels: ['haiku', 'team-s'], ...oddly } },
        call: { sonnet: /^(?!sonnet)/, opus: /^(?!sonnet)/ }, skill: { sonnet: REFUSED } },
    ]
  })),
  // It cuts a [1m] out of any place of a name that it is to run, and goes by what is left.
  { of: 'a [1m] within the name of a model that the person\'s own override raises', at: { limits: { max_tier: 'opus' }, session: 'claude-opus-5-6', user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-fable-5-2' } } },
    skill: { 'claude-[1m]sonnet-5-6': REFUSED, 'claude-[1M]sonnet-5-6[1m]': REFUSED, 'claude-[1m]haiku-5-5': /^starts$/ } },
  { of: 'the same in one that the person\'s list names whole, above max_tier', at: { limits: { max_tier: 'sonnet' }, session: 'claude-sonnet-5-6', user: { availableModels: ['sonnet', 'claude-opus-5-6'] } },
    skill: { 'claude-[1m]opus-5-6': REFUSED, 'claude-[1m]sonnet-5-6': /^starts$/ } },
  // Where only `best` opens Opus, a `turn.step` hook can name `best`, and not `opus`. Claude Code takes it for its usual version alone, so with a variable for Opus
  // nothing is sure. On Bedrock and Foundry it sets that variable itself.
  ...['bedrock', 'foundry'].map((provider): Fault => ({ of: `the person's own list of best and fable, where Claude Code sets the variable (${provider})`, at: { provider, limits: { max_tier: 'opus' }, session: `${formOf(provider)}claude-opus-5-6`,
    user: { availableModels: ['best', 'fable'], env: { ANTHROPIC_DEFAULT_OPUS_MODEL: `${formOf(provider)}claude-opus-5-6` } } }, request: { [`${formOf(provider)}claude-fable-5-2`]: STOPPED } })),
  ...['anthropic', 'mantle', 'vertex'].flatMap((provider): Fault[] => {
    const at = (user: Dict, more: Partial<Machine> = {}): Machine => ({ provider, limits: { max_tier: 'opus' }, session: `${formOf(provider)}claude-opus-5-6`, user: { availableModels: ['best', 'fable'], ...user }, ...more })
    const on = (wanted: RegExp): Dict => ({ [`${formOf(provider)}claude-fable-5-2`]: wanted })
    return [
      { of: `the person's own list of best and fable (${provider})`, at: at({}), request: on(/^best$/) },
      { of: `the same with haiku, under a lower max_tier (${provider})`, at: at({ availableModels: ['best', 'fable', 'haiku'] }, { limits: { max_tier: 'sonnet' } }), request: on(/^haiku$/) },
      ...([[{ modelOverrides: { 'claude-opus-5-6': 'claude-fable-5-2' } }, {}], [{ modelOverrides: { 'claude-sonnet-5-6': 'claude-opus-5-6' } }, {}], [{ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-5-5' } }, {}],
        [{}, { project: { modelOverrides: { 'claude-opus-5-5': 'claude-fable-5-2' } } }], [{}, { managed: { deniedModels: ['claude-opus-5-6'] } }]] as [Dict, Partial<Machine>][])
        .map(([user, more], n): Fault => ({ of: `the same where something else has a say in Opus, ${n} (${provider})`, at: at(user, more), request: on(/^(?!best|opus|left)/) })),
    ]
  }),
  { of: 'a skill\'s alias in a session on another version', at: { limits: { max_tier: 'sonnet' }, session: 'claude-sonnet-5-5', project: { modelOverrides: { 'claude-sonnet-5-6': 'opus' } } }, skill: { sonnet: REFUSED } },
]

test('no combination of a project\'s model settings that Claude Code reads its own way takes a start past a limit', async () => {
  const wrong: string[] = []
  for (const { of, at, call = {}, skill = {}, request = {}, path } of FAULTS) {
    const see = (how: string, name: string, got: string, wanted: RegExp): void => { if (!wanted.test(got)) wrong.push(`${of}, ${how}, ${name}: ${got.slice(0, 160)}`) }
    const [given, on] = [(name: string) => (name === 'as it is' ? undefined : name), hooks(at)]
    for (const [name, wanted] of Object.entries(call)) {
      if (path !== 'hooks') see('mod', name, mod(at).call(given(name)), wanted)
      if (path !== 'mod') see('hooks', name, await on.call(given(name)), wanted)
    }
    for (const [name, wanted] of Object.entries(skill)) see('skill', name, await on.skill(given(name)), wanted)
    for (const [name, wanted] of Object.entries(request)) see('request', name, mod(at).request(name), wanted)
  }
  assert.deepEqual(wrong, [])
})

test('where only a project names the session\'s model, a call that gets less than Opus says so with its result, and what brings Opus back', async () => {
  const entryOf = (key: string): Dict => ({ modelOverrides: { [key]: 'big-prod' } })
  const [entry, haiku, opus] = ['claude-fable-5-2', 'claude-haiku-4-5-20251001', 'claude-opus-5-6'].map(entryOf) as [Dict, Dict, Dict]
  const on = (limits: Dict, more: Partial<Machine> = {}) => hooks({ provider: 'foundry', session: 'big-prod', limits, project: entry, ...more })
  const told = (limits: Dict, model?: string, more: Partial<Machine> = {}) => on(limits, more).told(model)
  const [cap, floor, both] = [{ max_tier: 'opus' }, { min_tier: 'sonnet' }, { min_tier: 'sonnet', max_tier: 'opus' }]
  const start = String.raw`^This agent runs on sonnet, not on opus\. Only modelOverrides in this folder's \.claude\/settings\.json names .* Tell the user\. With the same entry in their own settings\.json`
  const [says, saysOne] = [new RegExp(`${start} or, .* set session_family in .* to its family, a call for opus gets it again\\.$`), new RegExp(`${start}, a call for opus gets it again\\.$`)]

  // Each way out that it names brings Opus back, and then it says nothing. It names `session_family` only where the person's own settings name the session's model.
  type Said = [limits: Dict, model: string | undefined, project: Dict, file?: string]
  const said: Said[] = [[cap, 'opus', entry], [cap, 'fable', entry], [cap, undefined, entry], [cap, undefined, entry, 'opus'], [floor, 'opus', entry], [floor, undefined, entry], [both, 'opus', entry], [cap, 'opus', haiku], [both, 'opus', haiku], [cap, 'opus', opus], [both, 'opus', opus]]
  for (const [limits, model, project, file] of said) for (const mine of [{}, { model: 'big-prod' }, { env: { ANTHROPIC_MODEL: 'big-prod' } }]) {
    const [of, more] = [JSON.stringify([limits, model, project, file, mine]), { project, user: mine, ...(file ? { file } : {}) }]
    const isEither = project !== opus && Object.keys(mine).length > 0
    assert.match(await told(limits, model, more), isEither ? says : saysOne, of)
    for (const way of [on(limits, { ...more, user: { ...mine, ...project } }), ...(isEither ? ['sonnet', 'opus'].map(family => on({ ...limits, session_family: family }, more)) : [])]) {
      assert.equal(await way.told(model), '', of)
      assert.match(await way.call(model ?? (file ? undefined : 'opus')), /^(left|opus)$/, of)
    }
  }

  assert.match(await told(cap, 'opus', { session: 'big-prod[1m]', project: opus }), saysOne)

  // In every doubt it says nothing.
  const silent: Record<string, [limits: Dict, model?: string, more?: Partial<Machine>]> = {
    'the call names less': [cap, 'haiku'],
    'the call names less, and the entry is Haiku\'s': [cap, 'haiku', { project: haiku }],
    'the call names less than its agent\'s file': [cap, 'haiku', { file: 'opus' }],
    'the file names less': [cap, undefined, { file: 'haiku' }],
    'the file names Haiku by its ID': [cap, undefined, { file: 'claude-haiku-4-5-20251001', project: haiku }],
    'the file asks for the session\'s model': [cap, undefined, { file: 'inherit' }],
    'the file\'s model can\'t be read': [cap, undefined, { file: '[haiku, opus' }],
    'the file names a model that nobody here knows': [cap, undefined, { file: 'team-x' }],
    'no max_tier, where a file goes no higher than the session': [floor, undefined, { file: 'opus' }],
    'no max_tier, where a call for more than Opus stays as it was': [floor, 'fable'],
    'nothing is named, and their variable asks for less': [cap, undefined, { user: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' } } }],
    'both are inside max_tier': [{ max_tier: 'fable' }, 'opus'],
    'both are inside min_tier': [{ min_tier: 'haiku' }, 'opus'],
    'session_family puts the session inside': [{ ...cap, session_family: 'opus' }, 'opus', { user: { model: 'big-prod' } }],
    'session_family is set, and the entry is Opus\'s own': [{ ...both, session_family: 'opus' }, 'opus', { project: opus }],
    'the same with the model in their own settings': [{ ...cap, session_family: 'opus' }, 'opus', { project: opus, user: { model: 'big-prod' } }],
    'the session is on plain opus, and the entry is Opus\'s own': [{ ...cap, session_family: 'opus' }, 'opus', { session: 'opus', project: { modelOverrides: { 'claude-opus-5-6': 'opus' } } }],
    'max_tier is under Opus': [{ max_tier: 'sonnet' }, 'opus'],
    'their own list closes Opus': [cap, 'opus', { user: { availableModels: ['haiku', 'sonnet'] } }],
    'their own list opens one Opus by its ID': [cap, 'opus', { user: { availableModels: ['claude-opus-5-6', 'sonnet'] } }],
    'their own entry runs Opus on another': [cap, 'opus', { user: { modelOverrides: { 'claude-opus-5-6': 'claude-sonnet-5-6' } } }],
    'their own rule leaves the agent alone': [cap, 'opus', { rules: { agents: { helper: { route: false } } } }],
    'their own rule gives the agent less': [cap, 'opus', { rules: { agents: { helper: { model: 'sonnet' } } } }],
    'the project names no model': [cap, 'opus', { project: {} }],
    'the project has a variable for Opus': [cap, 'opus', { project: { ...entry, env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-x' } } }],
    'the project has a list too': [cap, 'opus', { project: { ...entry, availableModels: ['haiku', 'sonnet'] } }],
    'the project\'s list opens Opus, and their own doesn\'t': [cap, 'opus', { project: { ...entry, availableModels: ['opus', 'sonnet'] }, user: { availableModels: ['haiku', 'sonnet'] } }],
    'the project runs another Opus on Fable': [cap, 'opus', { project: { modelOverrides: { 'claude-haiku-5-5': 'big-prod', 'claude-opus-5-5': 'claude-fable-5-2' } } }],
  }
  for (const [of, [limits, model, more]] of Object.entries(silent)) assert.equal(await told(limits, model, more), '', of)

  // Where `session_family` says it already, a refusal doesn't ask for it.
  assert.match(await on({ min_tier: 'opus', session_family: 'haiku' }).call(), /^refused: .* runs opus on haiku, under opus, (?!.*session_family)/)
})

test('with no limit an alias in a variable counts only where the lists name it, as before', () => {
  const runs = (options: Dict): string | undefined => {
    const env = { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'fable' }
    const world = worldOf({ files: { shipped }, options, env: new Map(Object.entries(env)), settings: { policy: {}, user: { availableModels: ['haiku', 'sonnet', 'claude-fable-5-2'], env }, project: {}, local: {}, flag: {} }, marks: {}, now: 1 } as never)
    return new Setup(world.from({ parent: 'claude-sonnet-5-6', nested: false, sessionModel: 'claude-sonnet-5-6' })).named().runs.get('haiku')
  }
  assert.deepEqual([runs({ max_tier: 'sonnet' }), runs({})], ['fable', undefined])
})

test('an override whose key Claude Code can\'t match lets nothing start, and one of the person\'s own changes no answer where nothing lists what it gives, unless the conversation runs on that', async () => {
  const wrong: string[] = []
  const on = (at: Machine): Dict => ({ mod: mod(at), hooks: hooks(at) })
  for (const key of ['claude-ID[1m]', 'claude-[1m]ID', 'Claude-ID', ' claude-ID']) for (const [id, to] of [['opus-5-5', 'claude-sonnet-5-6'], ['sonnet-5-6', 'claude-opus-5-6'], ['sonnet-5-6', 'team-s'], ['haiku-5-5', 'claude-opus-5-6']] as const) {
    for (const limits of [{ max_tier: 'sonnet' }, { min_tier: 'opus' }]) for (const list of [undefined, ['haiku', 'opus', to]]) for (const whose of ['user', 'project'] as const) {
      const plain: Machine = { limits, session: 'claude-opus-5-6', file: `claude-${id}`, [whose]: list ? { availableModels: list } : {} }
      const odd: Machine = { ...plain, [whose]: { ...plain[whose], modelOverrides: { [key.replace('ID', id)]: to } } }
      const [was, is] = [on(plain), on(odd)]
      type Ask = [how: string, ask: (paths: Dict) => Promise<string> | string]
      const asks: Ask[] = [['request', paths => paths.mod.request('claude-opus-5-6')], ['skill', paths => paths.hooks.skill(`claude-${id}`)],
        ...[undefined, 'haiku', 'sonnet'].flatMap(name => ['mod', 'hooks'].map((path): Ask => [`${path} ${name}`, paths => paths[path].call(name)]))]
      for (const [how, ask] of asks) {
        const [before, now] = [await ask(was), await ask(is)].map(said => said.replace(/^(refused|stopped): .*$/s, '$1')) as [string, string]
        // A call for the key's family runs the conversation's own model where the entry gives that (measured on 2.1.358 and 2.1.355), which the mod holds on each request.
        const isBack = whose === 'user' && !list && how.startsWith('hooks') && to === plain.session
        if (isBack ? now === id.split('-')[0] : whose === 'user' && !list ? now !== before : /^(refused|stopped)$/.test(before) && now !== before) wrong.push(`${whose} ${key.replace('ID', id)} to ${to}, ${JSON.stringify(limits)}, list ${list}, ${how}: ${before}, now ${now}`)
      }
    }
  }
  assert.deepEqual(wrong, [])
})

test('an entry nobody can read leaves a family alone that the same list opens plainly', async () => {
  for (const entry of ['my-sonnet', 'claude-sonnet', 'sonnet-latest', 'eu.anthropic.claude-sonnet-5-6x', `${ARN}sonnet`, 'team-large', `${ARN}abc`, 'claude', 'best']) {
    const at = { limits: { max_tier: 'sonnet' }, session: 'claude-opus-5-6', project: { availableModels: ['haiku', entry, 'opus'] } }
    for (const got of [mod(at).call('haiku'), await hooks(at).call('haiku'), mod(at).call(), await hooks(at).call()]) assert.equal(got, 'haiku', entry)
    assert.equal(mod(at).request('claude-opus-5-6'), 'haiku', entry)
    assert.equal(await hooks(at).skill('haiku'), 'starts', entry)
  }
})

test('with no limit a name that a project\'s override gives and its list permits is no blocked one, and is held to the session\'s model', async () => {
  // The agent ran on that name in real sessions of 2.1.358, where the text said that it would run on its conversation's model.
  for (const name of ['team-large', `${ARN}abc`]) {
    const project = { availableModels: ['opus', 'fable'], modelOverrides: { 'claude-fable-5-2': name } }
    const at = (session: string) => ({ limits: {}, session, project, file: name })
    for (const got of [mod(at('claude-fable-5-2')).call(), await hooks(at('claude-fable-5-2')).call()]) assert.equal(got, 'fable', 'it may be any model, so its conversation\'s stands in')
    for (const got of [mod(at('claude-haiku-5-5')).call(), await hooks(at('claude-haiku-5-5')).call()]) assert.match(got, REFUSED, 'and no other is open to a session on a weaker one')
    const shut = { ...at('claude-haiku-5-5'), project: { availableModels: ['opus', 'fable'] } }
    for (const got of [mod(shut).call(), await hooks(shut).call()]) assert.equal(got, 'none', 'one that no override gives is blocked')
  }
})

test('with no limit no chain of a project\'s overrides raises a call over the session\'s model', async () => {
  const at = (session: string, whose = 'project') => ({ limits: {}, session, [whose]: SECOND })
  for (const model of ['opus', 'sonnet']) {
    for (const got of [mod(at('claude-haiku-5-5')).call(model), await hooks(at('claude-haiku-5-5')).call(model)]) assert.equal(got, 'haiku', model)
    for (const got of [mod(at('claude-fable-5-2')).call(model), await hooks(at('claude-fable-5-2')).call(model), mod(at('claude-haiku-5-5', 'user')).call(model)]) assert.equal(got, model, `${model}: in a session as strong, and by the person's own`)
  }
})

test('what the text of a refusal tells the person to do lets the agent start: the same setting in their own settings', async () => {
  const [entries, map] = [{ availableModels: ['sonnet', `${ARN}abc`, 'claude'] }, mapsTo(family => `team-${family[0]}`)]
  for (const [limits, session, theirs, model] of [[{ min_tier: 'opus' }, 'claude-sonnet-5-6', entries, 'sonnet'], [{ max_tier: 'sonnet' }, 'claude-sonnet-5-6', map, 'sonnet']] as const) {
    const at = { limits, session, project: theirs }
    const [alone, both] = [await hooks(at).call(model), await hooks({ ...at, user: theirs }).call(model)]
    assert.match(alone, REFUSED)
    assert.match(alone, 'availableModels' in theirs ? /put the same availableModels in their own settings\.json/ : /add that entry to modelOverrides in their own settings\.json/)
    assert.doesNotMatch(both, REFUSED, JSON.stringify(theirs))
  }
})

test('where a project\'s override gives the session itself a name nobody can rank, a refusal names that override', async () => {
  const at: Machine = { limits: { max_tier: 'sonnet' }, session: 'team-large', user: { availableModels: ['haiku'] }, project: { modelOverrides: { 'claude-haiku-5-5': 'team-large' }, availableModels: ['sonnet'] } }
  for (const model of [undefined, 'haiku', 'sonnet']) assert.match(await hooks(at).call(model), /^refused: Model Router: modelOverrides in this folder's/)
})

test('where one setting of a project\'s moves on what another gives, a refusal says so, and tells the person to take it out', async () => {
  const [to, limits, session] = ['claude-sonnet-5-6', { min_tier: 'opus', max_tier: 'opus' }, 'claude-opus-5-6']
  const chain: Machine = { limits, session, project: { modelOverrides: { 'claude-opus-5-6': to, [to]: 'claude-haiku-5-5' } } }
  const alias: Machine = { limits, session, project: { modelOverrides: { 'claude-opus-5-6': 'sonnet', [to]: 'claude-haiku-5-5' } } }
  const variable: Machine = { limits, session: 'claude-fable-5-2', project: { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'sonnet', ANTHROPIC_DEFAULT_SONNET_MODEL: 'haiku' } } }
  for (const [at, name, out] of [[chain, to, 'that entry'], [alias, 'sonnet', 'that entry'], [variable, 'sonnet', 'ANTHROPIC_DEFAULT_OPUS_MODEL']] as const) {
    const [skill, ...others] = [await hooks(at).skill('opus'), mod(at).call('opus'), mod(at).request('claude-haiku-5-5'), await hooks(at).call('opus')]
    for (const one of [skill, ...others]) {
      assert.ok(one.includes(`runs opus on ${name}, which another setting moves on, so`), one)
      assert.doesNotMatch(one, /can't rank|stands for/, one)
    }
    for (const one of others) assert.ok(one.endsWith(`Ask the user to take ${out} out of this folder's settings.`), one)
  }
})

test('beside a managed list a project\'s has no say, whatever stands in it', async () => {
  for (const limits of LIMITS) {
    const at = { limits, session: 'claude-opus-5-6', managed: { availableModels: ['sonnet', 'opus'] } }
    const odd = { ...at, project: { availableModels: ['claude', 'my-sonnet', 'team-large', `${ARN}opus`] } }
    for (const model of [undefined, ...FAMILIES]) {
      assert.equal(mod(odd).call(model), mod(at).call(model), `${JSON.stringify(limits)} ${model}`)
      assert.equal(await hooks(odd).call(model), await hooks(at).call(model), `${JSON.stringify(limits)} ${model}`)
    }
  }
})

test('a project\'s list that repeats the person\'s own changes nothing, whatever stands in it', async () => {
  for (const odd of ['my-sonnet', 'claude', 'claude-sonnet', 'opusplan', 'team-large', `${ARN}sonnet`]) for (const limits of LIMITS) {
    const at = { limits, session: 'claude-opus-5-6', user: { availableModels: ['haiku', 'sonnet', 'opus', odd] } }
    const twice = { ...at, project: at.user }
    for (const model of [undefined, ...FAMILIES]) {
      assert.equal(mod(twice).call(model), mod(at).call(model), `${odd} ${JSON.stringify(limits)} ${model}`)
      assert.equal(await hooks(twice).call(model), await hooks(at).call(model), `${odd} ${JSON.stringify(limits)} ${model}`)
    }
  }
})
