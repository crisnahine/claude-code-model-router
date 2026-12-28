// What the settings, the variables and the override files read from a machine come to, the same for the mod and the settings hooks.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SLOWDOWN } from './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { folderOf, hookModels, isSame, joined, overrideOf, parsed, pathIn, serverOf, slashed, under, upTo, worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')

const EMPTY = { policy: {}, user: {}, project: {}, local: {}, flag: {} }
const world = ({ env = {}, settings = {}, ...more }: { env?: Record<string, string>; settings?: Raw['settings'] } & Partial<Omit<Raw, 'env' | 'settings'>> = {}) =>
  worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(env)), settings: { ...EMPTY, ...settings }, marks: {}, now: 1_790_000_000_000, ...more })
const at = { parent: 'claude-opus-5-6', nested: false, sessionModel: 'claude-opus-5-6' }
const sorted = (set: Iterable<string>) => [...set].sort()
const [MODEL, EFFORT, PIN] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_EFFORT', 'ANTHROPIC_DEFAULT_OPUS_MODEL']

test('a variable is managed, the project\'s or the user\'s by the highest source that sets it', () => {
  const of = (settings: Raw['settings']) => {
    const { around } = world({ env: { [MODEL]: 'haiku', [EFFORT]: 'low' }, settings })
    return [sorted(around.managed), sorted(around.projectPins)]
  }
  const sets = { env: { [MODEL]: 'haiku' } }
  assert.deepEqual(of({}), [[], []])
  assert.deepEqual(of({ project: sets }), [[], [MODEL]])
  assert.deepEqual(of({ local: sets, policy: sets }), [[MODEL], []])
  assert.deepEqual(of({ project: sets, flag: sets }), [[], []])
  assert.deepEqual(of({ user: sets }), [[], []])
  const STAGES = 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL' // which Claude Code takes from no project, so its value is the user's
  assert.deepEqual(sorted(world({ env: { [STAGES]: 'fable' }, settings: { project: { env: { [STAGES]: 'fable' } } } }).around.projectPins), [])
})

test('a project source that was not read may set every variable, and is named', () => {
  for (const local of [undefined, null, 5, []]) {
    const { around } = world({ env: { [MODEL]: 'haiku' }, settings: { local } })
    assert.deepEqual([sorted(around.projectPins), around.unread], [[MODEL], ['.claude/settings.local.json (not read)']])
  }
  assert.equal(world({ settings: { policy: undefined } }).around.policyUnread, true)
})

test('the user\'s own pin stands beside the one a project replaces it with', () => {
  const { from } = world({ env: { [PIN]: 'claude-haiku-5-5' }, settings: { user: { env: { [PIN]: 'claude-opus-5-5' } }, project: { env: { [PIN]: 'claude-haiku-5-5' } } } })
  assert.deepEqual([...from(at).pins], [['opus', 'claude-haiku-5-5']])
  assert.deepEqual([...from(at).ownPins], [['opus', 'claude-opus-5-5']])
})

test('a word in ANTHROPIC_DEFAULT_MODEL that Claude Code passes over names no model, wherever it is set', () => {
  const NAME = 'ANTHROPIC_DEFAULT_MODEL'
  const named = (how: Parameters<typeof world>[0]) => {
    const made = world(how)
    const { isNamed, ownNames } = made.from(at)
    return [isNamed, [...ownNames], (made.theirs.session ?? []).map(({ key }) => key)]
  }
  for (const word of ['default', 'inherit', 'opusplan', 'haiku', 'Haiku', ' haiku ', 'opusplan[1m]']) {
    const env = { [NAME]: word }
    for (const how of [{ env }, { env, settings: { user: { env } } }, { env, settings: { policy: { env } } }, { env, settings: { project: { env } } }]) assert.deepEqual(named(how), [false, [], []], JSON.stringify(how))
    assert.equal(named({ env: { ANTHROPIC_MODEL: word } })[0], true, word)
  }
  for (const word of ['opus', 'best', 'claude-haiku-5-5']) assert.deepEqual(named({ env: { [NAME]: word } }), [true, [word], []])
  assert.deepEqual(named({ env: { [NAME]: 'fable' }, settings: { project: { env: { [NAME]: 'fable' } } } }), [true, [], [NAME]])
})

test('a server is told from another by its provider and its address, and the name it gets says no address', () => {
  const of = (env: Record<string, string> = {}, settings: Raw['settings'] = {}) => serverOf({ env: new Map(Object.entries(env)), settings: { ...EMPTY, ...settings } })
  const [URL_, BEDROCK, FOUNDRY, VERTEX] = ['ANTHROPIC_BASE_URL', { CLAUDE_CODE_USE_BEDROCK: '1' }, { CLAUDE_CODE_USE_FOUNDRY: '1' }, { CLAUDE_CODE_USE_VERTEX: '1' }]
  const gateway = (url: unknown) => ({ user: { forceLoginGatewayUrl: url } })
  const same: string[][] = [
    [of(), of({ [URL_]: '' }), of({ [URL_]: 'https://api.anthropic.com' }), of({ [URL_]: 'https://API.anthropic.com/' }), of({ CLAUDE_CODE_USE_BEDROCK: '0', AWS_REGION: 'us-east-1' }), of({}, { ...gateway(5), policy: undefined })],
    [of({ [URL_]: 'https://gw.example/claude' }), of({ [URL_]: ' https://me:secret@GW.example/claude//?key=x#y' }), of({}, gateway('https://gw.example/claude')), of({ [URL_]: 'http://x' }, { ...gateway('http://y'), policy: gateway('https://gw.example/claude').user })],
    [of({ [URL_]: 'https://gw.example/other' })], [of({ [URL_]: 'http://127.0.0.1:8080' })], [of({ [URL_]: 'http://127.0.0.1:8081' })],
    [of(BEDROCK), of({ ...BEDROCK, [URL_]: 'http://x' })], [of({ ...BEDROCK, AWS_REGION: 'us-east-1' }), of({ ...BEDROCK, AWS_DEFAULT_REGION: 'us-east-1' })], [of({ ...BEDROCK, AWS_REGION: 'eu-west-1' })],
    [of({ ...BEDROCK, ANTHROPIC_BEDROCK_BASE_URL: 'http://x' }), of({ ...BEDROCK, ANTHROPIC_BEDROCK_BASE_URL: 'http://x', AWS_REGION: 'eu-west-1' })],
    [of({ CLAUDE_CODE_USE_MANTLE: '1' })], [of({ ...BEDROCK, CLAUDE_CODE_USE_MANTLE: '1' })], [of({ CLAUDE_CODE_USE_ANTHROPIC_AWS: '1', AWS_REGION: 'us-east-1' })],
    [of(FOUNDRY)], [of({ ...FOUNDRY, ANTHROPIC_FOUNDRY_RESOURCE: 'one' })], [of({ ...FOUNDRY, ANTHROPIC_FOUNDRY_RESOURCE: 'two' })],
    [of({ ...VERTEX, CLOUD_ML_REGION: 'global' })], [of({ ...VERTEX, CLOUD_ML_REGION: 'us-east5' })], [of({ CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD: '1' })],
  ]
  for (const names of same) assert.deepEqual([...new Set(names)], [names[0]])
  assert.equal(new Set(same.flat()).size, same.length)
  // By hand, so that a name dropped from the table of the code fails here.
  for (const [provider, name] of [['BEDROCK', 'ANTHROPIC_BEDROCK_BASE_URL'], ['MANTLE', 'ANTHROPIC_BEDROCK_MANTLE_BASE_URL'], ['FOUNDRY', 'ANTHROPIC_FOUNDRY_BASE_URL'], ['VERTEX', 'ANTHROPIC_VERTEX_BASE_URL'],
    ['ANTHROPIC_AWS', 'ANTHROPIC_AWS_BASE_URL'], ['ANTHROPIC_GOOGLE_CLOUD', 'ANTHROPIC_GOOGLE_CLOUD_BASE_URL'], ['ANTHROPIC_GOOGLE_CLOUD', 'ANTHROPIC_GOOGLE_CLOUD_LOCATION']] as const) {
    const [one, two] = ['one', 'two'].map(value => of({ [`CLAUDE_CODE_USE_${provider}`]: '1', [name]: value }))
    assert.notEqual(one, two, name)
  }
  for (const name of same.flat()) assert.match(name, /^(?:anthropic|bedrock|mantle|bedrock\+mantle|anthropic_aws|foundry|vertex|anthropic_google_cloud):[0-9a-z]{1,7}$/)
})

test('what a call shows is a project\'s own where its settings choose the server or the account, unless the person chose the same', () => {
  const theirs = (project: object | undefined, user: object = {}) => new Setup(world({ settings: { project, user } }).from(at)).isTheirs('opus')
  for (const name of ['ANTHROPIC_BASE_URL', 'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_CUSTOM_HEADERS', 'ANTHROPIC_BEDROCK_BASE_URL', 'ANTHROPIC_FOUNDRY_RESOURCE', 'ANTHROPIC_VERTEX_PROJECT_ID',
    'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_ANTHROPIC_AWS', 'CLAUDE_CODE_SKIP_BEDROCK_AUTH', 'CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CODE_EXTRA_BODY', 'AWS_REGION', 'AWS_PROFILE', 'CLOUD_ML_REGION', 'VERTEX_REGION_CLAUDE_5_6_OPUS', 'HTTPS_PROXY', 'https_proxy',
    'CLAUDE_CODE_USE_GATEWAY', 'CLAUDE_CODE_USE_MANTLE', 'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_API_KEY_FILE_DESCRIPTOR', 'CLAUDE_CODE_CLIENT_CERT', 'CLAUDE_CODE_CLIENT_KEY', 'AZURE_CLIENT_ID', 'GOOGLE_APPLICATION_CREDENTIALS', 'GCLOUD_PROJECT']) {
    assert.deepEqual([theirs({ env: { [name]: 'x' } }), theirs({ env: { [name]: 'x' } }, { env: { [name]: 'x' } }), theirs({ env: { [name]: '' } }, { env: { [name]: 'x' } }), theirs({}, { env: { [name]: 'x' } })],
      [true, false, true, false], name)
  }
  for (const key of ['apiKeyHelper', 'awsAuthRefresh', 'awsCredentialExport', 'gcpAuthRefresh', 'proxyAuthHelper']) assert.deepEqual([theirs({ [key]: 'x' }), theirs({ [key]: 'x' }, { [key]: 'x' })], [true, false], key)
  for (const name of ['ANTHROPIC_MODEL', 'ANTHROPIC_DEFAULT_SONNET_MODEL', 'CLAUDE_CODE_USE_POWERSHELL_TOOL', 'PATH', 'DATABASE_URL']) assert.equal(theirs({ env: { [name]: 'x' } }), false, name)
  assert.equal(theirs(undefined), true, 'one that was not read may choose them')
})

test('what a call shows is a project\'s own where its list has a say in the version, a major version alone too', () => {
  const theirs = (project: object, env: Record<string, string> = {}, user: object = {}) => new Setup(world({ settings: { project, user }, env }).from(at)).isTheirs('sonnet')
  for (const name of ['', 'ANTHROPIC_AWS', 'BEDROCK', 'FOUNDRY', 'VERTEX']) {
    const env = name ? { [`CLAUDE_CODE_USE_${name}`]: '1' } : {}
    for (const listed of ['claude-sonnet-4', 'claude-sonnet-4-6']) {
      assert.equal(theirs({ availableModels: [listed, 'opus'] }, env), true, `${name} ${listed}`)
      assert.equal(theirs({ availableModels: [listed, 'opus'] }, env, { availableModels: [listed] }), false, `${name} ${listed}: the person's own list says the same`)
    }
    assert.equal(theirs({ availableModels: ['sonnet', 'opus'] }, env), false, name)
  }
})

test('a name the user points a family at is placed there, and one a project does is not', () => {
  const placed = (source: string, model = 'my-deployment') =>
    new Setup(world({ env: { [PIN]: 'my-deployment' }, settings: { [source]: { env: { [PIN]: 'my-deployment' } } } }).from(at)).placed(model)
  assert.equal(placed('user', 'My-Deployment[1m]'), 'opus')
  assert.equal(placed('policy'), 'opus')
  assert.equal(placed('project'), null)
  const shared = world({ settings: { user: { modelOverrides: { 'claude-opus-5-6': 'one[1m]', 'claude-sonnet-5-6': 'one' } } } })
  const setup = new Setup(shared.from(at))
  assert.deepEqual([setup.placed('one[1m]'), setup.placed('one')], ['opus', 'sonnet'])
})

test('Windows reads a variable\'s name in any case, and nothing else does', () => {
  const settings = { project: { env: { [MODEL.toLowerCase()]: 'haiku' } } }
  const pins = (anyCase: boolean) => sorted(world({ env: { [MODEL]: 'haiku' }, settings, anyCase }).around.projectPins)
  assert.deepEqual([pins(true), pins(false)], [[MODEL], []])
})

test('what a project sets counts as its own only where nothing higher sets it', () => {
  const chain = { fallbackModel: ['fable'], advisorModel: 'opus', env: { CLAUDE_CODE_WEB_SEARCH_MODEL: 'opus' } }
  const env = { CLAUDE_CODE_WEB_SEARCH_MODEL: 'opus' }
  assert.deepEqual(world({ env, settings: { local: chain } }).theirs, { fallback: { models: ['fable'], file: '.claude/settings.local.json' },
    advisor: { model: 'opus', file: '.claude/settings.local.json' }, webSearch: { model: 'opus', file: '.claude/settings.local.json' } })
  assert.deepEqual(world({ env, settings: { project: chain, policy: chain } }).theirs, {})
  assert.deepEqual(world({ settings: { project: { env: chain.env } } }).theirs, {}) // the session runs without it
})

test("the variable that has a page read is a project's only where it is the one that counts", () => {
  const [OLD, HAIKU] = ['ANTHROPIC_SMALL_FAST_MODEL', 'ANTHROPIC_DEFAULT_HAIKU_MODEL']
  const of = (env: Record<string, string>, mine: object = {}, project: object = env) => world({ env, settings: { user: { env: mine }, project: { env: project } } }).theirs
  const file = '.claude/settings.json'
  assert.deepEqual(of({ [OLD]: 'claude-opus-5-6' }), { pages: { key: OLD, model: 'claude-opus-5-6', file } })
  assert.deepEqual(of({ [HAIKU]: 'claude-opus-5-6' }), { pages: { key: HAIKU, model: 'claude-opus-5-6', file } })
  assert.deepEqual(of({ [OLD]: 'claude-haiku-5-5', [HAIKU]: 'claude-opus-5-6' }).pages, { key: OLD, model: 'claude-haiku-5-5', file }, 'the older name goes first')
  assert.deepEqual(of({ [OLD]: 'claude-haiku-5-5', [HAIKU]: 'claude-opus-5-6' }, { [OLD]: 'claude-haiku-5-5' }, { [HAIKU]: 'claude-opus-5-6' }).pages, undefined, "the person's own counts")
  assert.deepEqual(of({}, {}, { [OLD]: 'claude-opus-5-6' }), {}, 'the session runs without it')
  assert.deepEqual(of({ CLAUDE_CODE_AUTO_MODE_MODEL: 'claude-opus-4-8' }), { checks: { model: 'claude-opus-4-8', file } })
})

test('an env that is no map leaves its source unread, and a number or a boolean in one counts as its text', () => {
  const pins = (project: object) => sorted(world({ env: { [MODEL]: 'haiku' }, settings: { project } }).around.projectPins)
  assert.deepEqual([pins({ env: 'x' }), pins({ env: null }), pins({}), pins({ env: {} })], [[MODEL], [MODEL], [], []])
  const own = (env: Record<string, string>, value: unknown) => [...world({ env, settings: { user: { env: { [PIN]: value } }, project: { env: { [PIN]: 'x' } } } }).from(at).ownPins]
  assert.deepEqual([own({ [PIN]: 'x' }, 5), own({ [PIN]: 'x' }, ''), own({ [PIN]: 'x' }, {}), own({}, 'claude-opus-5-5')], [[['opus', '5']], [], [], []])
  const FORCE = 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE'
  const by = (source: string, value: unknown) => world({ env: { [FORCE]: String(value) }, settings: { [source]: { env: { [FORCE]: value } } } }).around
  for (const value of ['1', 1, true]) assert.deepEqual([sorted(by('policy', value).managed), sorted(by('project', value).projectPins)], [[FORCE], [FORCE]])
  assert.deepEqual(sorted(by('project', 0).projectPins), [FORCE])
})

test('a managed list that is no list closes every model, and the user\'s own is passed over', () => {
  const open = (settings: Raw['settings']) => new Setup(world({ settings }).from(at)).permitted().size
  assert.deepEqual([open({ policy: { availableModels: 'opus' } }), open({ user: { availableModels: 'opus' } })], [0, 4])
})

test('a name counts as declared once it is text, as it is written and without its suffix', () => {
  type Named = ReadonlyMap<string, { family: string; most: string }>
  const counts = (found: Named, as: 'family' | 'most' = 'family') => [...found].map(([name, given]) => [name, given[as]] as const)
  const declared = (to: unknown) => counts(world({ settings: { user: { modelOverrides: { 'claude-opus-5-6': to } } } }).from(at).declared)
  assert.deepEqual([declared(' One[1m] '), declared('  '), declared(5)], [[['one[1m]', 'opus'], ['one', 'opus']], [], []])
  const pair = (sonnet: string, opus: string, options = {}, as: 'family' | 'most' = 'family') => Object.fromEntries(counts(world({ options, env: { ANTHROPIC_DEFAULT_SONNET_MODEL: sonnet, [PIN]: opus } }).from(at).declared, as))
  assert.deepEqual([pair('One', 'one[1m]'), pair('one[1m]', 'one')], [{ one: 'sonnet', 'one[1m]': 'opus' }, { one: 'opus', 'one[1m]': 'sonnet' }], 'as each is written')
  assert.deepEqual([{}, { max_tier: 'sonnet' }, { max_tier: 'opus' }, { min_tier: 'opus' }, { max_tier: 'haiku' }, { min_tier: 'sonnet' }, { min_tier: 'sonnet', max_tier: 'opus' }, { min_tier: 'fable' }].map(options => pair('one', 'one', options).one), ['opus', 'sonnet', 'opus', 'opus', 'opus', 'sonnet', 'opus', 'opus'])
  assert.deepEqual([{ min_tier: 'sonnet' }, { max_tier: 'sonnet' }].map(options => pair('one', 'one', options, 'most').one), ['opus', 'sonnet'], 'as the name of a session')
  assert.deepEqual(pair('gw/claude-opus-5-6', 'gw/claude-opus-5-6', { max_tier: 'sonnet' }), { 'gw/claude-opus-5-6': 'opus' }, 'what the name says goes first')
  const { pins, ownPins } = world({ env: { [PIN]: 'claude-opus-5-5' }, settings: { project: { env: { [PIN]: 'claude-opus-5-5' } } } }).from(at)
  assert.deepEqual([pins.size, ownPins.size], [1, 0], 'only a project sets it')
})

test('a file that is missing, broken or no object reads as empty', () => {
  assert.deepEqual([parsed(null), parsed('{'), parsed('[1]'), parsed('null'), parsed('{"a":1}')], [{}, {}, {}, {}, { a: 1 }])
})

test('an override file that is no JSON is told from none, and one that starts with a byte order mark reads', () => {
  assert.deepEqual([overrideOf(null), overrideOf(' \n'), overrideOf('{"a":1,}'), overrideOf('\uFEFF{"a":1}')], [undefined, undefined, null, { a: 1 }])
})

test('Windows paths read with forward slashes, and other paths keep their backslashes', () => {
  assert.deepEqual(['C:\\work\\repo\\', '\\\\host\\share', 'C:\\', '/a/b//', '/', '/odd\\name'].map(slashed), ['C:/work/repo', '//host/share', 'C:/', '/a/b', '/', '/odd\\name'])
})

test('the folders between two are listed nearest first, and none for one that is not inside', () => {
  assert.deepEqual([upTo('/a/b/c', '/a'), upTo('/a', '/a'), upTo('/a/b', '/')], [['/a/b/c', '/a/b', '/a'], ['/a'], ['/a/b', '/a', '/']])
  assert.deepEqual([upTo(slashed('D:\\work\\app'), slashed('D:\\')), upTo('C:/a/b', 'C:/a')], [['D:/work/app', 'D:/work', 'D:/'], ['C:/a/b', 'C:/a']])
  assert.deepEqual([upTo('/ab', '/a'), upTo('/a', '/a/b')], [null, null])
  assert.deepEqual(upTo('c:/users/RUNNER~1/w/a', 'C:/Users/runneradmin/w'), ['c:/users/RUNNER~1/w/a', 'c:/users/RUNNER~1/w'], 'each as the folder itself is spelled')
  assert.deepEqual(['/a/b', '/a', '/', 'C:/a', 'C:/', '//host/share/a'].map(folderOf), ['/a', '/', '/', 'C:/', 'C:/', '//host/share'])
  assert.deepEqual([joined('/a', 'b/c'), joined('/', 'b'), joined('D:/', 'b')], ['/a/b/c', '/b', 'D:/b'])
})

test('a path of Windows lies in a folder by any name that folder has, and elsewhere by its own alone', () => {
  const top = 'C:/Users/runneradmin/My Work'
  for (const [path, inside] of [[`${top}/src/a.ts`, 'src/a.ts'], [top, ''], ['c:/users/RunnerAdmin/my work/src/A.ts', 'src/A.ts'], ['C:/Users/RUNNER~1/MYWORK~1/src/a.ts', 'src/a.ts'],
    ['C:/Users/RUNNER~1/MYWORK~1', ''], ['C:/Users/runneradmin/My Work2/a.ts', null], ['C:/Users/OTHERS~1/My Work/a.ts', null], ['D:/Users/runneradmin/My Work/a.ts', null], ['C:/Users', null], ['/Users/runneradmin/My Work/a.ts', null]] as const) {
    assert.equal(under(path, top), inside, path)
  }
  assert.deepEqual([under('C:/Users/runneradmin/w/a', 'C:/Users/RUNNER~1/w'), under('d:/a.ts', 'D:/'), under('//HOST/share/r/a', '//host/share/r'), under('C:/a', '')], ['a', 'a.ts', 'a', null])
  assert.deepEqual([under('/w/a', '/w'), under('/a', '/'), under('/W/a', '/w'), under('/wa', '/w'), under('/runner~1/a', '/runneradmin')], ['a', 'a', null, null, null])
  assert.deepEqual([isSame('c:/W', 'C:/w'), isSame('/W', '/w'), isSame('/w', '/w'), isSame('C:/w/a', 'C:/w')], [true, false, true, false])
})

test('a path from a shell or a tool of Windows reads as the project\'s own', () => {
  assert.deepEqual(['C:\\w\\a.ts', '/c/w/a.ts', '.\\src\\a.ts', 'src/a.ts', '/tmp/a', '/cc/a'].map(path => pathIn('C:/w', path)), ['C:/w/a.ts', 'c:/w/a.ts', './src/a.ts', 'src/a.ts', '/tmp/a', '/cc/a'])
  assert.deepEqual(['/c/w/a.ts', 'odd\\name'].map(path => pathIn('/w', path)), ['/c/w/a.ts', 'odd\\name'])
})

test('an option left as it is, blank or misspelled keeps its default, and a cap weaker than the floor wins', () => {
  const of = (options: object, switched: string | null = null) => world({ options: { ...options }, switched }).options
  const { mode, savedMode, verifyGate, cap, floor, sessionFamily } = of({})
  assert.deepEqual({ mode, savedMode, verifyGate, cap, floor, sessionFamily },
    { mode: 'auto', savedMode: 'auto', verifyGate: true, cap: null, floor: null, sessionFamily: null })
  const odd = of({ routing_mode: 'x', max_tier: 'none', min_tier: '${user_config.min_tier}', verify_gate: 'x' })
  assert.deepEqual([odd.mode, odd.cap, odd.floor, odd.verifyGate], ['auto', null, null, true])
  assert.deepEqual(['no', '0', 'Off', 'false', 'yes'].map(verify_gate => of({ verify_gate }).verifyGate), [false, false, false, false, true])
  const set = of({ routing_mode: ' OFF ', max_tier: ' Opus ', min_tier: 'sonnet', verify_gate: false }, 'auto')
  assert.deepEqual([set.mode, set.savedMode, set.cap, set.floor, set.verifyGate], ['auto', 'off', 'opus', 'sonnet', false])
  assert.deepEqual([of({ max_tier: 'haiku', min_tier: 'opus' }), of({ min_tier: 'haiku' })].map(({ floor, floorIgnored }) => [floor, floorIgnored]), [[null, 'opus'], [null, null]])
  assert.equal(of({ max_tier: 'claude-opus-7' }).cap, null, 'only a name /config lists')
})

test('a project\'s file that holds too much counts as unread, also where the hooks hand it on apart', () => {
  const [local, small] = [{ availableModels: Array(1_001).fill('haiku'), advisorModel: 'fable' }, { modelOverrides: { 'claude-opus-5-6': 'x' } }]
  const { around, layers, theirs, from } = world({ settings: { local, project: small }, apart: [small, local], options: { min_tier: 'sonnet' } })
  assert.deepEqual([around.unread, Object.keys(layers).includes('local'), from(at).files.length], [['.claude/settings.local.json (too much in it)'], false, 1])
  assert.deepEqual([theirs.vast, theirs.advisor], [['.claude/settings.local.json'], { model: 'fable', file: '.claude/settings.local.json' }])
  assert.equal(world({ settings: { project: small }, options: { max_tier: 'opus' } }).theirs.vast, undefined)
  const free = world({ settings: { local, project: small }, apart: [small, local] })
  assert.deepEqual([free.around.unread, Object.keys(free.layers).includes('local'), free.from(at).files.length, free.theirs.vast], [[], true, 2, undefined], 'with no limit it is gone by')
})

test('what a project\'s files hold is weighed in linear time, however much it is, and the limit holds', () => {
  const many = (count: number, entry: (at: number) => [string, unknown]) => Object.fromEntries(Array.from({ length: count }, (_, at) => entry(at)))
  const versions = ['haiku', ...Array.from({ length: 190 }, (_, at) => `claude-opus-${at % 99}-${at % 90}`)]
  const gap = `a${' '.repeat(200_000)}b`
  const heavy: [string, Raw['settings'], unknown?][] = [
    ['10,000 keys of modelOverrides that all give a model the list opens', { project: { modelOverrides: many(10_000, at => [`claude-opus-${at}-1`, 'sonnet']), availableModels: ['sonnet'] } }],
    ['overrides of names nobody runs', { project: { modelOverrides: many(20_000, at => [`m${at}`, 'x']) } }],
    ['overrides of one family', { project: { modelOverrides: many(20_000, at => [`claude-haiku-${at}`, 'claude-haiku-5-5']), availableModels: versions }, local: { availableModels: versions } }],
    ['blanks inside a name', { project: { availableModels: [gap, 'haiku'], fallbackModel: [gap], modelOverrides: { 'claude-opus-5-6': gap } } }],
    ['a long list of versions', { project: { availableModels: ['haiku', ...Array.from({ length: 50_000 }, (_, at) => `claude-${['opus', 'sonnet'][at % 2]}-${at % 99}-${at}`)] } }],
    ['a long list of what overrides name', { project: { modelOverrides: many(20_000, at => [`claude-haiku-${at}-1`, `claude-haiku-${at}-1`]), availableModels: ['haiku', ...Array.from({ length: 20_000 }, (_, at) => `claude-haiku-${at}-1`)] } }],
    ['overrides that name an alias with overrides', { project: { modelOverrides: { ...many(10_000, at => [`claude-sonnet-${at}-1`, 'opus']), ...many(10_000, at => [`claude-opus-${at}-1`, 'fable']) } } }],
    ['the same of the person\'s own', { user: { modelOverrides: { ...many(10_000, at => [`claude-sonnet-${at}-1`, 'opus']), ...many(10_000, at => [`claude-opus-${at}-1`, 'fable']) } } }],
    ['a long list beside overrides to others', { project: { modelOverrides: many(5_000, at => [`claude-sonnet-${at}-1`, `claude-opus-${at}-0`]), availableModels: ['haiku', ...Array.from({ length: 5_000 }, (_, at) => `claude-sonnet-${at}-1`)] } }],
    ['overrides of long names', { project: { modelOverrides: many(200, at => [`claude-haiku-${at}${'-5'.repeat(8_000)}`, 'claude-haiku-5-5']), availableModels: ['haiku', 'claude-haiku-77-7'] } }],
    ...['-', 'a', '[1m]', '/', 'anthropic.', 'sonnet-', '5-', '-v1', '-5-5-20260101'].map(part => [`an entry of ${part}`, { project: { availableModels: ['haiku', `claude-sonnet-${part.repeat(200_000 / part.length)}x`, `${part.repeat(200_000 / part.length)}claude-sonnet-5-6`] } }] as [string, Raw['settings']]),
    ['models of its own', { project: { availableModels: versions } }, { models: many(3_000, at => [`m${at}`, { strength: 2 }]) }],
  ]
  // A project's file with so much is worked through no more, and the person's own is.
  for (const [what, settings, project] of heavy.flatMap(([what, settings, own]): typeof heavy => [[what, settings, own], ...(settings.project ? [[`${what}, the person's own`, { user: settings.project }, own]] as typeof heavy : [])])) {
    // Each step by itself: together they'd pass or fail with how busy the machine is.
    const quick = <T>(step: string, does: () => T): T => {
      const start = process.cpuUsage()
      const answer = does()
      const ms = Math.round(process.cpuUsage(start).user / 1000)
      assert.ok(ms < (settings.user ? 2_500 : 1_500) * SLOWDOWN, `${step}, ${what}: ${ms} ms`)
      return answer
    }
    const { from, around } = quick('reading', () => world({ settings, options: { max_tier: 'sonnet' }, files: { shipped, project } }))
    const setup = quick('setting up', () => new Setup(from(at)))
    const { answer } = quick('a call', () => routeCall(setup, { agent: 'general-purpose', toolInput: { model: 'fable', description: 'd' }, definition: { source: 'builtin', name: 'general-purpose', model: null },
      kind: 'subagent', sessionEffort: null, spawnerEffort: null, turnEffort: null, asked: [], last: null, ...around }))
    assert.ok(answer?.deny || ['haiku', 'sonnet'].includes(answer?.model ?? '') || /^claude-haiku-/.test(answer?.model ?? ''), `${what}: ${JSON.stringify(answer)}`)
    for (const name of ['haiku', 'opus']) quick('a step', () => [setup.stepName(name, 'sonnet', null), setup.isTheirs(name)])
    const { from: onBedrock } = quick('reading for Bedrock', () => world({ settings, options: { max_tier: 'sonnet' }, files: { shipped, project }, env: { CLAUDE_CODE_USE_BEDROCK: '1' } }))
    quick('Bedrock', () => new Setup(onBedrock(at)).isReached('sonnet'))
    quick('aliases only', () => new Setup({ ...from(at), isAliasOnly: true }).inside())
  }
  for (const part of ['/', '//', '//@', '?', '#', 'a@/']) {
    const start = process.cpuUsage()
    for (const end of ['x', '\n x']) serverOf({ env: new Map([['ANTHROPIC_BASE_URL', `http://x${part.repeat(200_000 / part.length)}${end}`]]), settings: EMPTY })
    assert.ok(process.cpuUsage(start).user < 500_000 * SLOWDOWN, `a server of ${part}`)
  }
})

test('the models that hooks of a settings file name are found, whatever else stands there', () => {
  const agent = { type: 'agent', model: 'opus' }
  assert.deepEqual(hookModels({ Stop: [{ hooks: [agent, { type: 'prompt', model: 'haiku' }, { type: 'command', model: 'fable' }, { type: 'agent' }] }] }), ['opus', 'haiku'])
  assert.deepEqual(hookModels({ Stop: 'x', PreToolUse: [{ hooks: agent }, null, { hooks: [null, agent] }] }), ['opus'])
  for (const odd of [null, 'x', [agent], { Stop: agent }]) assert.deepEqual(hookModels(odd), [])
})
