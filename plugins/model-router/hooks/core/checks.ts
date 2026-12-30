// Whether a shell command runs a check: a test, lint or type-check tool, a task or script named for one, or the very program that was
// changed. It reads plain commands, past the usual wrappers, and takes anything it can't read for no check, which costs one reminder at most.
import { isSame, isWindows, joined, pathIn, under } from './world'

const words = (text: string): ReadonlySet<string> => new Set(text.trim().split(/\s+/))
const wordsBy = (lists: Record<string, string>): ReadonlyMap<string, ReadonlySet<string>> => new Map(Object.entries(lists).map(([tool, list]) => [tool, words(list)]))

const RUNNERS = words(`pytest py.test unittest tox nox jest vitest mocha rspec phpunit ctest tsc mypy pyright ruff eslint flake8 pylint
  rubocop basedpyright bandit behave ava jasmine oxlint stylelint vue-tsc svelte-check staticcheck gotestsum ginkgo govulncheck
  standardrb brakeman cucumber phpstan psalm phpcs pest ktlint detekt clang-tidy cppcheck swiftlint hlint shellcheck bats tflint hadolint
  actionlint yamllint markdownlint markdownlint-cli2 invoke-pester prove busted tsgo`)
/** Tools that check only under some subcommands: `playwright install`, `cypress open` and `biome format` don't. */
const SUBCOMMANDS = wordsBy({
  playwright: 'test', cypress: 'run', 'pre-commit': 'run', biome: 'check lint ci', ty: 'check', srb: 'tc typecheck', pyre: 'check', ng: 'test lint e2e',
  dbt: 'test', dune: 'test runtest', forge: 'test', hardhat: 'test', 'wasm-pack': 'test', gleam: 'test check', lein: 'test check',
  'golangci-lint': 'run', rebar3: 'eunit ct dialyzer', astro: 'check', nuxi: 'typecheck', nuxt: 'typecheck',
})
/** A runner's subcommands that check nothing. */
const NOT_CHECKS = wordsBy({
  ruff: 'clean rule linter config version server analyze help format', tox: 'list l config c quickstart q depends de devenv d', vitest: 'list init bench', mocha: 'init', jasmine: 'init examples', ava: 'reset-cache',
  ginkgo: 'bootstrap generate build outline labels unfocus version help', phpstan: 'clear-result-cache dump-parameters diagnose', swiftlint: 'rules reporters docs generate-docs baseline version',
})
/** Tools whose first argument names the task, and those that take a task anywhere. */
const TASK_FIRST = words('cargo go dotnet swift mix deno bazel bazelisk flutter dart rails manage.py artisan hatch stack cabal meson terraform task mage')
const TASK_ANY = words('make gmake just mvn mvnw gradle gradlew rake sbt zig turbo nx lerna xcodebuild ninja')
const PACKAGES = words('npm pnpm yarn bun composer')
const FOREACH = words('--include --exclude --from -j --jobs') // the flags of `yarn workspaces foreach` that take a value
const SHELLS = words('sh bash zsh dash ksh')
const RUNS_FILES = words('tsx ts-node bun deno go perl lua julia Rscript java swift') // and node, ruby, php and python, read on their own
/** Wrappers, with how many words of their own come before the command they run. */
const WRAPPERS = new Map([
  ...[...words(`sudo env time nice nohup stdbuf npx pnpx bunx uvx nyc c8 if then else elif do while until ! { command exec eval watch xvfb-run cross-env
    caffeinate unbuffer chronic ionice arch poe xargs`)].map(name => [name, 0] as const),
  ...['elixir -S', 'devbox run', 'mise run', 'deno task', 'uv run', 'uv tool run', 'pipx run', 'poetry run', 'pipenv run', 'pdm run', 'hatch run', 'rye run', 'conda run',
    'mamba run', 'pixi run', 'bundle exec', 'rbenv exec', 'asdf exec'].map(name => [name, 0] as const),
  ...['timeout', 'gtimeout', 'rvm', 'nvm exec', 'mise exec', 'mise x', 'docker exec', 'docker run', 'docker compose run', 'docker compose exec', 'docker-compose run',
    'docker-compose exec', 'podman exec', 'podman run', 'kubectl exec', 'direnv exec', 'nix develop', 'nix shell', 'flock', 'script'].map(name => [name, 1] as const),
])
const RUNS_TASKS = /^(?!docker|podman)(?:poe|\S+ (?:run|task))$/
/** A wrapper's flags whose next word is a value even where it reads as a tool, and those of any wrapper that never have one. */
const TAKES = wordsBy({
  ...Object.fromEntries(['docker', 'docker-compose', 'podman'].map(name => [name, '-u -w -e -v --user --workdir --env --volume --name'])),
  ...Object.fromEntries(['uv', 'uvx'].map(name => [name, '-p --python --with --from'])),
  xargs: '-n -P -I -L -s -a -d -E -J -R -S --max-args --max-procs --max-lines --max-chars --arg-file --delimiter',
})
const VALUELESS = /^--(?:no-[\w-]+|frozen|locked|offline|isolated)$/
/** Flags whose next word is a value, so `make -C test build` runs no `test`. */
const VALUED = words(`-C -f -I -o -W -d -t -c -F -p -b -g -x -r -u -w --directory --file --makefile --exclude-task --tests --project-dir --build-file --config --justfile
  --working-directory --working-dir --manifest-path --color --dir --taskfile --workspace --prefix --filter --package --cwd --env-file --profiles-dir --configuration --dependency --task --loglevel --reporter`)
const NODES_VALUED = new Set([...VALUED, '--import', '--require', '--loader', '--experimental-loader', '--conditions'])

// A task named for setting up, fixing or watching checks nothing: `lint:fix`, `test-setup`, `test:watch`, `test-image`.
const TASK = /^(?!tests?[:_-](?:[\w.:-]*[:_-])?(?:clear|migrate|image|build|up|down|report|prepare|pre|init|deps|requirements|serve|start|stop|open|copy)$)(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen|bundle|autofix|fixall|write|staged)(?![a-z\d]))(?![\w:.-]*[:_-](?:format(?:ting)?|fmt|prettier)(?![a-z\d]))(?:tests?|lint|type-?check|(?:types?|tsc?|eslint)[:_-]check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer|detekt)(?:[:_-][\w:.-]*)?$/i
const SUITE = /^(?:ci|(?:unit|e2e)(?:[_:-]tests?)?|integration[_:-]tests?)$/
const GRADLE = /^(?!(?:clean|compile|process|assemble|bundle|install|package|pre|prepare|uninstall|validateSigning|generate|publish|merge|copy|build|write|setup|skip|list|print|watch)(?![a-z]))(?!\w*(?:Classes|Jar|Resources|Fixtures|Fix|Baseline|Watch|Compile)(?![a-z]))(?:(?:test|lint)(?![a-z])\w*|\w*(?:Tests?|Check))$/
/** Gradle told to leave out the tests, which can be all that its `build` and `check` would check. */
const TESTLESS = /(?:^| )(?:-x ?|--exclude-task[ =])(?:\S*:)?(?:check|test\w*|(?:all|jvm)Tests?)(?= |$)/
const FORMATS = /^(?:[\w-]*:)*(?:spotless|\w*fmt|format)/ // `format:check` and `spotlessCheck` look at the layout alone
// A script named for a check: test_api.py, run_checks.sh, verify.sh; `checkout.sh`, `verify-token.js` and `lint_fix.py` are not.
const SCRIPT = /^(?:\S*\/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate|runtests|ci)\.(?:py|[cm]?[jt]s|rb|sh|ps1|cmd|bat)$/
const BARE_SCRIPT = /^(?!-|\w*=|\/(?:usr\/(?:local\/)?)?bin\/test$)(?:\S*\/(?:tests?|lint|check|run[_-]?tests)|(?:\S*\/)?tests?\/run(?:\.\w+)?)$/
const MODULE_FILE = /(?:^|\/)node_modules\/([\w.-]+)\/bin\/\1\.[cm]?js$/
const LINE = /^(?:\/[ckr]|-c|-command)$/i // the flag before a whole command line
const POWERSHELL = /^(?:-(?:no\w+|sta|mta|login|(?:ex\w*|ep|w|windowstyle|wd|workingdirectory) \S+) )*(-(?:c|command|f|file)) ([^]+)$/i
const PYTHON = /^(?:py|python[\d.]*|\$\{?\w+\}?)$/ // a variable too, which can hold the interpreter
const ASSIGN = /^[A-Za-z_]\w*\+?=/
// Flags that list, print or set up instead of running.
const PRINTS = /^(?:-h|-list|-help|--(?:version|help|collect-?only|co|no-run(?:-tests)?|dry-run|just-print|recon|init|setup-(?:only|plan)|fixtures|markers|clear-?[cC]ache|list(?!-different$)[\w-]*|list[A-Z]\w*|show-?(?:only|[cC]onfig|settings|files)|print-(?:config|labels)|env-info|long-help|help-msg|generate-[\w-]+|auto-gen-config|summary|graph))(?:=|$)/
const PRINTS_FOR = new Map([['tsc', /^--clean$/], ['tox', /^-[vqr]*[la]\w*$|^--notest$/], ['nox', /^-[vrR]*l/], ['ctest', /^-V*N/], ['go', /^--?[nc]$/], ['jest', /^-v$/], ['eslint', /^-v$/], ['pytest', /^-V$/], ['py.test', /^-V$/], ['swift', /^list$/], ['dotnet', /^-t$/],
  ['task', /^-[a-zA-Z]*[nlaih]|^--(?:status|json)$/], ['rake', /^-[nPTWD]$|^--(?:prereqs|tasks|where|describe)$/], ['just', /^-[nls]$|^--(?:show|evaluate|dump|variables)$/],
  ['ninja', /^-[nt]$/], ['make', /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/], ['gmake', /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/], ['mvn', /^-D(?:skipTests|maven\.test\.skip(?:\.exec)?)(?:=true)?$|^test-compile$/],
  ['mvnw', /^-D(?:skipTests|maven\.test\.skip(?:\.exec)?)(?:=true)?$|^test-compile$/], ['gradle', /^-m$/], ['gradlew', /^-m$/], ['cargo', /^(?:archive|show-config|list)$/], ['mage', /^-(?:l|clean)$/], ['prove', /^(?:-D|--dry)$/], ['busted', /^-l$/]])
/** Tools that tell their version by a flag which means something else beside others. */
const VERSION = wordsBy({ '-v': 'tsc vitest rspec bats tflint rubocop', '-V': 'ruff mypy mocha phpstan shellcheck rubocop', '-version': 'govulncheck' })
/** Flags before a file that make an interpreter only read or print it, or run code that the line itself gives. */
const READS = new Map([['node', /^(?:-[cep]|-pe|--(?:check|eval|print)(?:=.*)?)$/], ['ruby', /^-[adlnpsvwy]*[ce]/], ['perl', /^-[\dacfglnpsStTuUwWX]*[ceE]/],
  ['php', /^(?:-[enqH]*[lrsw]|--(?:syntax-check|syntax-highlight|strip|run)$)/], ['swift', /^-(?:frontend|parse|typecheck)$/]])
// Python given on the command line checks when it asserts or runs a test tool, and has nothing in it that can write.
const CODE_CHECKS = /(?:^|[\n;:])[^\S\n]*assert\b|\b(?:unittest\.(?:main|TextTestRunner)|pytest\.main|doctest\.testmod)\b/
const CODE_WRITES = /\b(?:write\w*|open|dump|save\w*|remove|unlink|rename|replace|mkdir|makedirs|rmtree|copy\w*|move|touch|system|popen|run|call|check_call|check_output|exec\w*|eval|spawn\w*|to_\w+|setattr|getattr|__\w+__|subprocess|shutil|sqlite3|socket|requests|urllib|importlib|ctypes|venv|mailbox|tempfile|fileinput|asyncio|runpy|ensurepip|timeit|logging|zipapp|py_compile|compileall|zipfile|tarfile|gzip|bz2|lzma|cProfile|distutils|tkinter|readline|tofile|memmap|imwrite|mknod|l?chown|chmod)\b/i

const WORDS = 1_000 // words of one command that are looked at: each `npx` of a long row of them starts over with the rest
const COMMANDS = 1_000 // commands of one line that are looked at
const BACKSLASHED = /^(?:[A-Za-z]:)?(?:[^\\:*?"'<>|;=\n]*\\)+[^\\*?"'<>|;=\n]*$/ // a path as Windows writes it
const PATH = 1_024 // characters of the longest folder that a `cd` is followed to, as macOS takes no longer one

/** One simple command: its words with quotes gone, and the heredoc it reads. `isSent`: a lone `&` sends it off, so the line doesn't wait for it.
 *  `then` is what stands between it and the next one, and `depth` in how many brackets, branches and loops that stands. `isAway`: some of its
 *  output goes elsewhere. `isElse`: a line that ends well may not have run it, since it stands behind `||`. `isLeft`: nor where it stands in a branch,
 *  in a loop that may have nothing to go through, or behind an `exit 0`. `isTested`: a test that says nothing where it fails stands before it, as in
 *  `[ -f a ] && npm test`. `loops`: in how many loops it stands. `into`: the files its output goes to, and `isAll`: with that of a bracket before it, and whether
 *  that has more than one run. `isMute`: it prints nothing of a check. */
type Command = { words: string[]; input?: string; piped: boolean; isSent?: true; then?: string; depth?: number; isAway?: true; into?: string[]; isAll?: boolean; isMute?: true; isElse?: true; isLeft?: true; isTested?: true; loops?: number; group?: Group }
/** A bracket, branch or loop that is open, with what holds for each list in it. `isIdle`: its `do` may never be reached. `isShell`: an `exit` ends it. `loud`:
 *  how many commands that can print something of a check stand before it, and `most` in how many loops one of those within it stands. */
type Frame = { isElse: boolean; isTested: boolean; isLeft: boolean; loops: number; isIdle?: boolean; isShell?: boolean; loud: number; most: number }
/** The brackets a command stands in: a `cd` there lasts to their end. `was` is the folder before the last one, for `cd -`. */
type Group = { up?: Group; cwd?: string; was?: string }

/** Whether a command only tests something, and says nothing where that fails. An arithmetic one is read as 0. */
const isTest = ([name = '', ...args]: readonly string[]): boolean => /^(?:\[\[?|test|0|false|hash|type|which|ls|stat)$/.test(name) || (name === 'command' && /^-[vV]$/.test(args[0] ?? ''))
  || ((/^[ef]?grep$/.test(name) || (name === 'git' && args[0] === 'diff')) && args.some(arg => /^(?:-\w*q|--quiet$)/.test(arg)))
/** The commands that print nothing of a check that ran. */
const MUTE = /^(?:(?:cd|pushd|popd|export|local|set|mkdir|rm|sleep|true|:|echo|printf|date|basename|dirname|pwd|git (?:status|diff|log|branch|rev-parse))(?: |$)|(?:source|\.) (?!.*(?:check|lint|test)))/
/** The words that end a group, a branch or a loop. */
const CLOSES = /^(?:\}|fi|done|esac)$/
/** PowerShell's words before a block that may not run, and the conditions that hold where the command before went well, as `&&` asks. */
const [BRANCHES, WENT_WELL] = [/^(?:if|elseif|else|switch|catch|foreach|for|while)$/i, /^(?:\$\?|\$LASTEXITCODE -eq 0)$/i]

/** The simple commands of a line, those inside `$(...)` and `(...)` too, or null when a quote or a bracket never closes. */
function commandsOf(text: string, posix: boolean): Command[] | null {
  const found: Command[] = []
  const outer: { command: Command; word: string | null; quoted: boolean; joined: boolean; list: number; start: number; isElse: boolean; isTested: boolean; frames: number; group: Group; entered: number; drop: boolean; target: Command | null }[] = []
  let [command, word, quoted, drop]: [Command, string | null, boolean, boolean] = [{ words: [], piped: false }, null, false, false]
  let entered = 0 // how many words of this command are gone through for the branches and loops they open, as `$(` can stand behind those
  let target: Command | null = null // whose output goes to the file that comes next
  let heredocs: { command: Command; tag: string; tabs: boolean }[] = []
  let [list, joint] = [0, -1] // where in `found` the list begins that a `&` sends off, and where its last `&&`, `||` or `|` stands
  let group: Group = {}
  let [isElse, isTested] = [false, false] // whether `||` stands before this command, or a test and `&&`
  let [loud, isCounted] = [0, false] // and whether this pipe is among them
  const told = new Set<string>() // the variables that hold what one of them printed
  const tells = (words: readonly string[]): boolean => told.size > 0 && words.some(one => [...one.matchAll(/\$\{?(\w+)/g)].some(([, name]) => told.has(name!)))
  const frames: Frame[] = [{ isElse, isTested, isLeft: false, loops: 0, isShell: true, loud, most: 0 }]
  let closed = frames[0]! // the last bracket that closed
  let keyword = '' // the last one of PowerShell's that a block follows
  let within = frames[0]! // where the last command stands, which in PowerShell can close its own block
  const enter = (more: Partial<Frame> = {}): void => {
    within = { ...frames.at(-1)!, isElse, isTested, isIdle: false, isShell: false, loud, most: 0, ...more }
    frames.push(within)
  }
  const leaveTo = (count: number): void => {
    while (frames.length > count) {
      const { most } = frames.pop()!
      frames.at(-1)!.most = Math.max(frames.at(-1)!.most, most)
    }
  }
  const leave = (): void => { if (frames.length > (outer.at(-1)?.frames ?? 0) + 1) leaveTo(frames.length - 1) }
  /** Goes into the branches, loops and braces that a command opens and out of those it closes, and gives the words that are left. */
  const step = (words: readonly string[]): readonly string[] => {
    within = frames.at(-1)!
    if (!posix) {
      for (const [n, word] of words.entries()) {
        if (n < entered) continue
        if ((!n || words[n - 1] === '}') && BRANCHES.test(word)) keyword = word
        if (word === '}') leave()
        if (word !== '{') continue
        enter({ ...(keyword && !WENT_WELL.test(found.at(-1)?.words.join(' ') ?? '') ? { isLeft: true } : {}), ...(/^(?:for|while)/i.test(keyword) ? { loops: frames.at(-1)!.loops + 1 } : {}) })
        keyword = ''
      }
      entered = words.length
      return words
    }
    let n = entered
    for (; n < words.length; n++) {
      const [word, top] = [words[n]!, frames.at(-1)!]
      if (word === 'if' || word === '{') enter()
      else if (word === 'while' || word === 'until') enter({ isIdle: !/^(?:true|:)$/.test(words[n + 1] ?? '') })
      else if (word === 'then' || word === 'elif' || word === 'else') top.isLeft = true
      else if (word === 'do') Object.assign(top, { loops: top.loops + 1, isLeft: top.isLeft || !!top.isIdle })
      else if (word === 'case') enter({ isLeft: true })
      // A loop over words that the line gives runs, and one over what a variable or a command gives may not.
      else if (word === 'for' || word === 'select') enter({ isIdle: words[n + 2] === 'in' ? words.length < n + 4 || words.slice(n + 3).some(one => !one || /[$`]/.test(one)) : words[n + 1] !== '0' })
      else if (CLOSES.test(word)) leave()
      else if (word !== '!' && word !== 'time') break
    }
    within = frames.at(-1)!
    entered = n
    return words.slice(n)
  }
  const endWord = (): void => {
    if (word !== null && !drop && command.words.length < WORDS) command.words.push(word)
    if (word !== null && drop && target) (target.into ??= []).push(word)
    if (word !== null) [drop, target] = [false, null]
    word = null
  }
  const endCommand = (then?: string): void => {
    endWord()
    const last = command.words.length ? command : found.at(-1)
    const rest = step(command.words)
    if (command.words.length) {
      isCounted &&= command.piped
      if (command.words[0] === 'for' && command.words[1] && tells(command.words)) told.add(command.words[1])
      if (isCounted || !rest.length || isTest(rest) || (MUTE.test(rest.slice(0, 2).join(' ')) && !(ECHOES.test(rest[0]!) && tells(rest))) || rest.every(one => ASSIGN.test(one)) || /^(?:for|select|case)$/.test(command.words[command.words.length - rest.length - 1] ?? '')) command.isMute = true
      else {
        loud += /^\S*sh$/.test(rest[0]!) && rest.some(one => /[;&|\n]/.test(one)) ? 2 : 1 // a shell can have a line of its own
        isCounted = true
        frames.at(-1)!.most = Math.max(frames.at(-1)!.most, within.loops)
      }
      found.push(Object.assign(command, { group }, isElse && { isElse }, isTested && { isTested }, within.isLeft && { isLeft: true }, within.loops > 0 && { loops: within.loops }))
    }
    // What comes after one of these in the same loop or shell may not run.
    const ends = /^(?:(break|continue)|exit 0)$/.exec(rest.slice(0, 3).join(' '))
    if (ends) for (let n = frames.length - 1; n >= 0 && (!ends[1] || frames[n]!.loops); n--) {
      frames[n]!.isLeft = true
      if (!ends[1] && frames[n]!.isShell) break
    }
    // A row that ends right behind an operator ends no list.
    if (then && (then !== ';' || command.words.length || !/^[|&]/.test(last?.then ?? ''))) {
      isElse = then === '||' || (then === '|' && isElse) || frames.at(-1)!.isElse
      isTested = (then === '&&' && (isTested || isTest(rest))) || (then === '|' && isTested) || frames.at(-1)!.isTested
    }
    if (last && then && last.then === undefined) Object.assign(last, { then, depth: frames.length })
    ;[command, drop, target, entered] = [{ words: [], piped: then === '|' }, false, null, 0]
  }
  const open = (joined: boolean): void => {
    if (joined) step(command.words)
    else endCommand()
    outer.push({ command, word: joined ? word ?? '' : null, quoted, joined, list, start: found.length, isElse, isTested, frames: frames.length, group, entered, drop, target })
    enter({ isShell: true })
    if (posix) group = { up: group }
    ;[command, word, quoted, drop, target, entered, list] = [{ words: [], piped: false }, null, false, false, null, 0, found.length]
  }
  const sendOff = (): void => {
    const from = CLOSES.test(found.at(-1)?.words[0] ?? '') ? outer.at(-1)?.start ?? 0 : list // a whole group or loop
    for (let n = found.length - 1; n >= from && !found[n]!.isSent; n--) found[n]!.isSent = true
  }
  const escape = posix ? '\\' : '`'
  const closes = text.lastIndexOf('))')
  for (let i = 0; i < text.length; i++) {
    const [c, next] = [text[i]!, text[i + 1]]
    if (c === escape && next !== undefined) {
      i++
      if (next !== '\n') word = (word ?? '') + (quoted && posix && !'$`"\\'.includes(next) ? c + next : next)
    } else if (/^\$?\(\(/.test(text.slice(i, i + 3)) && i <= closes) [word, i] = [`${word ?? ''}0`, text.indexOf('))', i) + 1] // arithmetic
    else if (c === '$' && next === '(') [i] = [i + 1, open(true)]
    else if (c === '"') [quoted, word] = [!quoted, word ?? '']
    else if (quoted) word += c
    else if (c === "'") {
      const end = text.indexOf("'", i + 1)
      if (end < 0) return null
      ;[word, i] = [(word ?? '') + text.slice(i + 1, end), end]
    } else if (c === '`') {
      const end = text.indexOf('`', i + 1)
      if (end < 0) return null
      ;[word, i] = [(word ?? '') + text.slice(i, end + 1), end]
    } else if (c === '#' && word === null) i = (text.indexOf('\n', i) + 1 || text.length + 1) - 2
    else if (/[<>]/.test(c) || (c === '&' && next === '>')) {
      const here = c === '<' && next === '<' && text[i + 2] !== '<' ? /^<<(-?)[ \t]*(?:'([^']+)'|"([^"]+)"|\\?([\w.!@%+-]+))(?=[\s;&|<>()]|$)/.exec(text.slice(i, i + 200)) : undefined
      if (here === null) return null
      if (/^\d+$/.test(word ?? '')) word = null
      endWord()
      if (here) {
        heredocs.push({ command, tag: here[2] ?? here[3] ?? here[4]!, tabs: here[1] === '-' })
        i += here[0].length - 1
      } else if (/^[<>]\(/.test(text.slice(i, i + 2))) [i] = [i + 1, open(true)]
      else {
        const [sign] = /^(?:<<<|&>>?|[<>]&|>>|>\||<>|[<>])/.exec(text.slice(i, i + 3))!
        if (/^&?>(?!&)/.test(sign)) {
          const [first] = command.words
          target = first ? command : found.at(-1) ?? command
          const around = first ? CLOSES.test(first) && frames.at(-1)! : closed
          const runs = around ? loud - around.loud : 0
          Object.assign(target, { isAway: true }, around && runs && { isAll: first === 'done' || runs > 1 || around.most > around.loops })
        }
        ;[i, drop] = [i + sign.length - 1, true]
      }
    } else if (c === '(' && word?.endsWith('=')) { // an array's words are no command
      i = text.indexOf(')', i)
      if (i < 0) return null
    } else if (c === '(') open(false)
    else if (c === ')') {
      const back = outer.at(-1)
      if (!back) { // a pattern of a `case`
        if (command.words.includes('case')) endCommand()
        ;[command, word, entered] = [{ words: [], piped: false }, null, 0]
      } else {
        endCommand(back.joined ? '$(' : undefined) // `$(npm test)` hands on its output, and not its exit code
        const [name] = /^\w+(?=\+?=)/.exec(back.word ?? '') ?? []
        if (name && loud > frames[back.frames]!.loud) told.add(name)
        outer.pop()
        closed = frames[back.frames]!
        leaveTo(back.frames)
        ;({ command, word, quoted, list, isElse, isTested, group, entered, drop, target } = back)
      }
    } else if (c === '\n') {
      endCommand(';')
      if (found.length !== joint) list = found.length
      for (const { command: reader, tag, tabs } of heredocs) {
        const from = i + 1
        for (let at = from; ;) {
          const end = text.indexOf('\n', at)
          const line = text.slice(at, end < 0 ? text.length : end)
          if ((tabs ? line.replace(/^\t+/, '') : line) === tag) {
            ;[reader.input, i] = [text.slice(from, Math.max(from, at - 1)), at + line.length]
            break
          }
          if (end < 0) return null
          at = end + 1
        }
      }
      heredocs = []
    } else if (/[;&|]/.test(c)) {
      const pipe = c === '|' && next !== '|'
      endCommand(next === c ? c + c : c)
      if (posix && c === '&' && next !== '&') sendOff()
      if (pipe || (next === c && c !== ';')) joint = found.length
      else list = found.length
      if (next === c || (pipe && next === '&')) i++
    } else if (/\s/.test(c)) endWord()
    else word = (word ?? '') + (c === '\\' ? '/' : c) // a path's, in PowerShell
  }
  endCommand()
  return quoted || outer.length || heredocs.length ? null : found
}

const base = (word: string): string => word.replace(/^.*\//, '').replace(/\.(?:exe|cmd|bat)$/i, '')
const isTool = (word: string): boolean => {
  const name = base(word)
  return RUNNERS.has(name.toLowerCase()) || SUBCOMMANDS.has(name) || TASK_FIRST.has(name) || TASK_ANY.has(name) || PACKAGES.has(name) || SHELLS.has(name) || WRAPPERS.has(name)
    || PYTHON.test(name) || /^(?:node|ruby|php|coverage|docker(?:-compose)?|podman|kubectl|uv|poetry|bundle|cmd|pwsh|powershell)$/.test(name)
}
const isKnown = (word: string): boolean => isTool(word) || SCRIPT.test(word)
/** A tool without the version it is asked for in: `vitest@latest`. */
const unpinned = (word: string): string => word.replace(/(?<=.)@[\w.^~-]+$/, '')
const prints = (args: readonly string[], tool = ''): boolean => {
  const own = args.includes('--') ? args.slice(0, args.indexOf('--')) : args // the rest goes to the task
  return args.some(arg => PRINTS.test(arg)) || (args.length === 1 && !!VERSION.get(args[0]!)?.has(tool)) || own.some(arg => PRINTS_FOR.get(tool)?.test(arg))
}
const isTask = (word: string | undefined): boolean => word !== undefined && (TASK.test(word) || SUITE.test(word))
/** The words from the first that is no flag, nor a flag's value. */
function afterFlags(args: readonly string[], valued: ReadonlySet<string> = VALUED): readonly string[] {
  let i = 0
  while (i < args.length && /^(?:-|\+\w)/.test(args[i]!)) i += args[i] === '--' ? 1 : valued.has(args[i]!) ? 2 : 1
  return args.slice(i)
}

/** The command that runs once the wrappers before it are past, and whether it names a task of the project's. */
function unwrapped(from: readonly string[]): { rest: readonly string[]; task: boolean } {
  let [rest, task] = [from, false]
  for (;;) {
    while (rest.length && ASSIGN.test(rest[0]!)) rest = rest.slice(1)
    if (!rest.length) return { rest, task }
    const name = base(rest[0]!)
    // `docker compose -f a.yml run web pytest`: the subcommand stands past the tool's own flags.
    const run = /^(?:docker(?:-compose)?|podman|kubectl)$/.test(name) ? rest.findIndex(word => word === 'run' || word === 'exec') : -1
    if (run > 0 && rest.slice(1, run).some(word => /^--(?:dry-run|version|help)$/.test(word))) return { rest: [], task }
    if (run > 0) rest = [name, ...(rest.slice(0, run).includes('compose') ? ['compose'] : []), ...rest.slice(run)]
    const key = [3, 2, 1].map(n => [name, ...rest.slice(1, n)].join(' ')).find(words => WRAPPERS.has(words))
    if (key === undefined) {
      // `op run -- pytest`: a command unknown here runs the tool named after its `--`.
      const dashes = isKnown(name) ? -1 : rest.indexOf('--')
      if (dashes < 0 || !isTool(rest[dashes + 1] ?? '')) return { rest, task }
      ;[rest, task] = [rest.slice(dashes + 1), false]
      continue
    }
    if (key === 'command' && /^-[vV]/.test(rest[1] ?? '')) return { rest: [], task }
    let [i, own] = [key.split(' ').length, WRAPPERS.get(key)!]
    for (; i < rest.length; i++) {
      const word = rest[i]!
      if (/^(?:docker|podman)/.test(key) && /^(?:-[it]*d[it]*|--detach)$/.test(word)) return { rest: [], task }
      if (word === '--') own = 0
      else if (TAKES.get(name)?.has(word)) i++
      else if (/^[-+]./.test(word)) { if (name !== 'xargs' && !word.includes('=') && !VALUELESS.test(word) && !/^[-+]/.test(rest[i + 1] ?? '-') && !isKnown(rest[i + 1]!) && (VALUED.has(word) || !/x$/.test(key))) i++ }
      else if (!ASSIGN.test(word) && (!own-- || isKnown(word))) break
    }
    ;[rest, task] = [rest.slice(i), RUNS_TASKS.test(key)]
    if (key === 'hatch run' && rest[0]?.includes(':')) rest = [rest[0].replace(/^.*:/, ''), ...rest.slice(1)] // `test:pytest` runs it in `test`
  }
}

/** Where a command runs: a check script outside the project is no check, since an agent may have written it to check its own work.
 *  `changed` holds the full paths of the files whose own run checks them. */
type Where = { cwd: string; root: string; home: string; changed: ReadonlySet<string> }

function resolve(written: string, { cwd, root, home }: Where): string {
  const path = pathIn(root, written)
  const full = path.startsWith('~') ? joined(home, path.slice(1)) : /^(?:\/|[A-Za-z]:)/.test(path) ? path : joined(cwd, path)
  const parts: string[] = []
  for (const part of full.split('/')) if (part === '..') parts.pop(); else if (part && part !== '.') parts.push(part)
  return `${!full.startsWith('/') ? '' : isWindows(root) && full.startsWith('//') ? '//' : '/'}${parts.join('/')}`
}
const isInside = (path: string, where: Where): boolean => /^\$/.test(path) || under(resolve(path, where), where.root) !== null

function isChanged(path: string, where: Where): boolean {
  const full = resolve(path, where)
  return where.changed.has(full) || (isWindows(full) && [...where.changed].some(file => isSame(file, full)))
}

/** Whether what changed lies in the folder or the Python module at `path`, so that to run it runs the change. */
const holdsChanged = (path: string, where: Where): boolean => {
  const full = resolve(path, where)
  return [...where.changed].some(file => isSame(file, `${full}.py`) || !!under(file, full))
}

const codeChecks = (code: string): boolean => code.length < 32_000 && CODE_CHECKS.test(code) && !CODE_WRITES.test(code)

function scriptChecks([script, ...args]: readonly string[], where: Where): boolean {
  if (!script || prints(args)) return false
  // A shell script given a test file runs it: `bash run.sh tests/test_a.py::test_b`.
  return isChanged(script, where) || isInside(script, where) && (SCRIPT.test(script) || BARE_SCRIPT.test(script) || (script.endsWith('.sh') && args.some(arg => SCRIPT.test(arg.split(/[:[]/)[0]!))))
}

/** Whether a package manager's arguments run a check: `npm run lint`, `yarn workspace web test`, `pnpm exec vitest`. */
function packageChecks(name: string, args: readonly string[], where: Where, deep: number): boolean | Check {
  const valued = name === 'pnpm' ? new Set([...VALUED].filter(flag => flag !== '-w' && flag !== '-r')) : VALUED
  let rest = afterFlags(args, valued)
  if (name === 'yarn' && rest[0] === 'workspace') rest = rest.slice(2)
  if (name === 'yarn' && rest[0] === 'workspaces') rest = afterFlags(rest.slice(rest[1] === 'foreach' ? 2 : 1), FOREACH)
  const verb = rest[0] ?? ''
  if (/^(?:run|run-script|exec|x|dlx)$/.test(verb)) rest = afterFlags(rest.slice(1), valued)
  const named = verb !== rest[0]
  if (name === 'npm' && !named) return /^(?:t|tst|test)$/.test(verb) && !prints(args)
  if (/^(?:(?:pnpm|bun) ci|composer (?:validate|check-platform-reqs))$/.test(`${name} ${verb}`)) return false // the tool's own, no script of the project's
  if (name !== 'composer' && /^analyze\b/.test(rest[0] ?? '')) return false // which tells the size of a bundle
  if (isTask(rest[0]) || rest[0] === 't') return !prints(args)
  const tool = unpinned(rest[0] ?? '')
  return (isTool(tool) || RUNS_FILES.has(tool)) && runs({ words: [...rest], piped: false }, where, deep)
}

function runs(command: Command, where: Where, deep: number): boolean | Check {
  const { rest, task } = unwrapped(command.words)
  const [word = '', ...args] = rest
  const [name, second = ''] = [base(unpinned(word)), args[0] ?? '']
  const again = (more: readonly string[]): boolean | Check => runs({ ...command, words: [...more] }, where, deep)
  if (!word) return false
  if (task && isTask(word)) return !prints(args)
  if (name === 'nix-shell') return checkIn(args[args.findIndex(arg => /^--(?:run|command)$/.test(arg)) + 1 || args.length] ?? '', where, true, deep + 1) ?? false
  if (SHELLS.has(name)) {
    const code = args.findIndex(arg => /^-\w+$/.test(arg) && arg.includes('c'))
    const script = args.findIndex((arg, n) => !/^[-+]/.test(arg) && !/^[-+]\w*o$/.test(args[n - 1] ?? ''))
    const flags = script < 0 ? args : args.slice(0, script)
    if (flags.some(arg => /^-\w*n/.test(arg))) return false // it only reads the script
    if (code >= 0 && (script < 0 || code < script)) return checkIn(args[code + 1] ?? '', where, true, deep + 1) ?? false
    if (script >= 0 && !flags.some(arg => /^-\w*s/.test(arg))) return scriptChecks(args.slice(script), where)
    return command.input === undefined ? false : checkIn(command.input, where, true, deep + 1) ?? false
  }
  if (/^(?:cmd|powershell|pwsh)$/i.test(name)) {
    const given = args.map((arg, n) => (n && /[\s&|;<>()]/.test(arg) && !args[n - 1]!.match(LINE) ? `'${arg}'` : arg)).join(' ')
    const [, flag = '', line = ''] = (/^cmd$/i.test(name) ? /^(?:\/[a-bd-jl-qs-z](?::\w+)? )*(\/[ckr]) ([^]+)$/i : POWERSHELL).exec(given) ?? []
    return /^-f/i.test(flag) ? /^\S+\.ps1(?:\s|$)/i.test(line) && scriptChecks(line.replaceAll('\\', '/').split(' '), where) : checkIn(line, where, false, deep + 1) ?? false
  }
  if (PYTHON.test(name) || (name === 'coverage' && second === 'run')) {
    const given = name === 'coverage' ? args.slice(1) : args
    const at = given.findIndex((arg, n) => !/^-[WX]$/.test(given[n - 1] ?? '') && (/^-[A-Za-z]*[cm]$/.test(arg) || !arg.startsWith('-') || arg === '-'))
    const [flag = '-', what = ''] = given.slice(at < 0 ? given.length : at)
    if (/^-\w*c$/.test(flag)) return codeChecks(what)
    if (/^-\w*m$/.test(flag)) return isTool(what) ? again(given.slice(at + 1)) : holdsChanged(what.replaceAll('.', '/'), where) && !prints(given.slice(at + 2))
    return flag === '-' ? !command.piped && codeChecks(command.input ?? '') : again(given.slice(at)) && (isKnown(flag) || isChanged(flag, where))
  }
  if (/^(?:node|tsx)$/.test(name) && args.includes('--test')) return !prints(args)
  const given = afterFlags(args, name === 'node' ? NODES_VALUED : VALUED)
  if (args.slice(0, args.length - given.length).some(flag => READS.get(name)?.test(flag))) return false
  if (name === 'node' || name === 'ruby' || name === 'php') return again([MODULE_FILE.exec(given[0] ?? '')?.[1] ?? given[0] ?? '', ...given.slice(1)])
  const file = RUNS_FILES.has(name) ? afterFlags(args[0] === 'run' ? args.slice(1) : args)[0] : undefined
  if (file && (isChanged(file, where) || (SCRIPT.test(file) && isInside(file, where)))) return !prints(args)
  if (/^(?:go|cargo)$/.test(name) && second === 'run' && holdsChanged(name === 'go' ? afterFlags(args.slice(1))[0] ?? '' : '.', where)) return !prints(args, name)
  if (PACKAGES.has(name)) return packageChecks(name, args, where, deep)
  if (prints(args, name)) return false
  const first = given[0] ?? ''
  if (args.includes('--install-types') && !(first && args.includes('--non-interactive'))) return false // mypy's
  if (RUNNERS.has(name.toLowerCase())) return !NOT_CHECKS.get(name)?.has(first)
  if (SUBCOMMANDS.has(name)) return SUBCOMMANDS.get(name)!.has(first)
  if (TASK_FIRST.has(name)) return TASK.test(first) || (name === 'task' && SUITE.test(first))
  if (TASK_ANY.has(name)) {
    const targets = args.filter((_, n) => !VALUED.has(args[n - 1] ?? '') || (name === 'nx' && args[n - 1] === '-t')).flatMap(arg => (name === 'nx' ? arg.replace(/^--?t(?:argets?)?=/, '').split(',') : [arg]))
    const isTestless = name.startsWith('gradle') && TESTLESS.test(args.join(' '))
    return targets.some((target, n) => {
      const own = target.replace(/^.*:/, '')
      if (target.startsWith('-') || FORMATS.test(target) || (isTestless && /^(?:build|check)$/.test(own))) return false
      return TASK.test(target) || TASK.test(own) || (name.startsWith('gradle') && (own === 'build' || GRADLE.test(own))) || (SUITE.test(target) && (/^g?make$/.test(name) || (name === 'just' && !n)))
        || (name === 'sbt' && /^(?:[\w.-]+[/:])*test(?:Only|Quick)?(?:\s|$)/.test(target))
    })
  }
  return scriptChecks(rest, where)
}

/** The check that a command line runs: its simple commands and which of them that is. `isLost`: what comes after it, or a flag of its own,
 *  keeps its exit code from being the line's. `isElse`: the line can end well without it, behind `||`. `isLeft`: or for a branch, a loop, an `exit 0` or
 *  a test before it. `isOneOf`: another check follows it, or it runs more than once. `isMixed`: two of them print something where they pass, and nothing
 *  tells whose word it is. */
export type Check = { commands: readonly Command[]; at: number; isLost: boolean; isElse: boolean; isLeft?: boolean; isTested?: boolean; isOneOf?: boolean; isMixed?: boolean }
const NO_FAIL = /(?:^| )--(?:issues-|failure-)?exit-(?:zero|code[= ]0)(?= |$)/ // `ruff check --exit-zero`; and a `!` before a command turns its code round
/** The flags by which a tool goes on after a failure and ends well all the same. After `make -k` and `mvn -fae` the exit code still tells. */
const [MAKES_OWN, MAVENS_OWN] = [/^(?:-[^-CfIoWjlOE]*i|--ignore-errors$)/, /^(?:-fn|--fail-never|-Dmaven\.test\.failure\.ignore(?:=true)?)$/]
const PASSES_OVER = new Map([['make', MAKES_OWN], ['gmake', MAKES_OWN], ['mvn', MAVENS_OWN], ['mvnw', MAVENS_OWN]])
const passesOver = (words: readonly string[]): boolean => {
  const { rest } = unwrapped(words)
  const flag = PASSES_OVER.get(base(rest[0] ?? ''))
  return !!flag && rest.some(word => flag.test(word))
}
const endsWell = (words: readonly string[]): boolean => NO_FAIL.test(words.join(' ')) || passesOver(words)

const among = (check: Check, isMixed: boolean): Check => ({ ...check, isOneOf: true, isMixed })

/** The group whose `cd` a command goes by: the nearest one around it that had any. */
function placed(group: Group | undefined): Group | undefined {
  let at = group
  while (at && at.cwd === undefined) at = at.up
  return at
}

/** Whether a line can end well though a test before `&&` left the command at `at` out. A pipe hides no failed test, and `|| exit 1` ends the line badly. */
function isHidden(commands: readonly Command[], at: number): boolean {
  const n = commands.findIndex(({ then = '' }, k) => k >= at && /^(?:\|\||&|;)$/.test(then) && !(then === ';' && commands[k + 1]?.words[0] === '}'))
  return n >= 0 && (commands[n]!.then === '||' ? !/^(?:exit [1-9]|false$)/.test(commands[n + 1]?.words.join(' ') ?? '') : n < commands.length - 1)
}
/** Whether these print more than the output of one run. */
const isMany = (loud: readonly Command[], within = 0): boolean => loud.length > 1 || loud.some(({ loops = 0 }) => loops > within)
/** A check whose exit code a shell inside the line keeps to itself, among the commands of the whole line: `bash -c "npm test; echo done" | head`. */
function inlined({ commands: own, at, ...check }: Check, commands: readonly Command[], n: number): Check {
  const { then, depth = 0, isAway, into, loops = 0, isAll: isMore } = commands[n]!
  const isAll = !!isMore || isMany(own.filter(command => !command.isMute))
  const inner = own.map((command, k): Command => ({ ...command, loops: (command.loops ?? 0) + loops, ...(k < own.length - 1 ? { depth: (command.depth ?? 0) + depth } : { then, depth, ...(isAway ? { isAway, into, isAll } : {}) }) } as Command))
  return { ...check, commands: [...commands.slice(0, n), ...inner, ...commands.slice(n + 1)], at: n + at }
}

/** The first check in a command line, down to 3 shells inside shells. */
function checkIn(line: string, where: Where, posix: boolean, deep = 0): Check | null {
  const commands = (deep > 3 ? null : commandsOf(line, posix)) ?? []
  if (isWindows(where.root)) for (const command of commands) command.words = command.words.map(word => (BACKSLASHED.test(word) ? word.replaceAll('\\', '/') : word))
  const waits = commands.map(({ words }) => words[0]).lastIndexOf('wait')
  const loses = commands.map(({ then = '&&' }, n) => then !== '&&' && (then !== ';' || n < commands.length - 1)).lastIndexOf(true)
  let first: Check | null = null
  let speak = 0 // the checks that say something where they pass
  for (const [n, command] of commands.slice(0, COMMANDS).entries()) {
    if (command.isSent && n > waits) continue
    const before = commands[n - 1]
    const [group, from] = [command.group!, placed(command.group)]
    const at = from ? { ...where, cwd: from.cwd! } : where
    const fed = command.piped && before?.input !== undefined && before.words.join(' ') === 'cat' // `cat <<EOF | python3`
    const found = runs(fed ? { ...command, input: before.input, piped: false } : command, at, deep)
    let own: Check | null = null
    if (found) {
      const inner = found === true ? null : found
      const isTested = !!command.isTested || !!inner?.isTested
      own = {
        ...(!inner?.isLost ? { commands, at: n } : first ? inner : inlined(inner, commands, n)), isTested, isLost: n <= loses || !!inner?.isLost || command.words.includes('!') || endsWell(command.words),
        isElse: !!command.isElse || !!inner?.isElse, isLeft: !!command.isLeft || !!inner?.isLeft || (isTested && isHidden(commands, n)), isOneOf: !!command.loops || !!inner?.isOneOf || passesOver(command.words),
      }
    }
    if (own) {
      speak += own.isMixed ? 2 : Number(!isQuiet(own))
      first = !first || (!first.isLost && !own.isLost && !own.isElse && !own.isLeft) ? own : among(first, speak > 1)
    }
    if (first && !first.isLost && !first.isElse && !first.isLeft) return first
    const { rest } = unwrapped(command.words)
    if (/^(?:cd|pushd|chdir|Set-Location|sl|Push-Location)$/i.test(rest[0] ?? '')) {
      const cwd = rest[1] === '-' ? from?.was ?? at.cwd : resolve(afterFlags(rest.slice(1))[0] ?? '~', at)
      if (cwd.length < PATH) Object.assign(group, { cwd, was: at.cwd })
    }
  }
  return first
}

/** A call that was refused, never began or was cut off. */
const REFUSED = /^(?:Permission (?:to use |for this (?:tool use|action) )|The user doesn't want to |This command requires approval|PreToolUse:\S+ hook error|<tool_use_error>|\[Tool call |Exit code 137\n(?:[^]*\n)?\[Request interrupted )/
/** A tool, script, task or folder that wasn't there, or a line that the shell refused. */
const UNSTARTED = [
  /^(?:.{0,200}: )?[Cc]ommand not found(?:: \S+)?$/m, /^\S{0,300}python\S{0,20}: (?:No module named \S+$|can't open file )/im,
  /^(?:\S{0,300}sh|\(eval\))(?::\w+){0,3}: .{0,200}(?:syntax error|[Nn]o such file or directory|[Pp]ermission denied|can't (?:cd|open) |: not found$)/m,
  /^(?:zsh|\(eval\))(?::\w+)*: (?:parse error|(?:no such file or directory|permission denied|not a directory): )/m,
  /is not recognized as (?:an internal or external command|the name of a cmdlet)/, /^npm (?:error|ERR!) (?:Missing script|could not determine executable|404 |enoent .*package\.json|npx canceled )/m, /^Error: no test specified$|^ESLint couldn't find an eslint\.config|^Could not find '.*'$/m,
  /^(?:g?make|just)\S*: \*\*\* No rule to make target/m, /\bCommand "[^"\n]+" (?:not found|is not defined)\b|\bMissing script: |Couldn't find a script named|^error: (?:Script not found|Failed to spawn: |no such command)|^Task not found: /m,
  // The folder holds no project of the tool's.
  /\b(?:could not|couldn't) (?:find|locate) (?:an? |`)?(?:(?:package|composer|deno)\.json|(?:pyproject|Cargo)\.toml|Package\.swift|Gemfile)\b/i, /\bNo (?:justfile|Rakefile|package\.json)\b.{0,200} found\b|\bno POM in this directory\b/,
  /\bgo\.mod file not found\b|\bcannot find main module\b|\bdoes not contain (?:main module|a Gradle build|a project or solution file)\b|^tsc: The TypeScript Compiler - /m,
  // What the tool runs on isn't there: TypeScript itself, Docker or Java.
  /\bThis is not the tsc command you are looking for\b|\bCannot connect to the Docker daemon\b|\bfailed to connect to the docker API\b|\bUnable to locate a Java Runtime\b|\bJAVA_HOME (?:is (?:not set|set to an invalid directory)|environment variable is not defined)\b/,
  /^docker: unknown command: |^Could not open input file: |\bpackage\.json script "[^"\n]+" was not found\b/m,
]
/** Go's last lines on a package that it couldn't load, a missing module's too. */
const NOT_SET_UP = /^FAIL\t.*\[setup failed\]\n(?:FAIL$)?/gm
/** A run that had nothing to test. */
const ONLY_MAKE = /^(?:g?make(?:\[\d+\])?: (?=.*(?:Nothing to be done for|is up to date)).*(?:\n|$))+$/
const NOTHING = [
  /\bno (?:[\w.-]+ ){0,2}?(?:tests?|examples?|files?|tasks?|projects?|packages?|modules?)\b.{0,40}?\b(?:found|match(?:ed|es|ing)|ran|run|executed|available|to (?:run|test|check))\b/i, /\[no test files\]$/m, /^No stale tests$|^Result: NOTESTS$|^# TOTAL: 0$/m,
  /(?<![\d.,/])0 (?:tests?(?! failed)|examples?|tasks|passing|successes|runs)\b|\btests[:= ] *0\b/i, /^ok \| 0 passed\b/m, /^=* ?\d+ deselected\b/m, /^ *Tests:? +(?:\d+ (?:skipped|todo)[,| ]+)+(?:\d+ total|\(\d+\))$/m, /^None of the (?:selected )?packages has a |^There are no \.py\[i\] files |^\[INFO\] Tests are skipped\.$|^> Task \S*:test NO-SOURCE$/m,
]
/** The summary of a run that skipped all its tests: pytest's, unittest's, RSpec's, Minitest's and Node's, which counts one still to do by itself, while
 *  Jest's and Vitest's stand above. A run of any other tool that skipped them all counts as one that passed. */
const SKIPPED = /^[= ]*[1-9]\d* skipped(?:, \d+ (?:deselected|warnings?))* in [\d.]+s\b.*$|^Ran ([1-9]\d*) tests? in .*\n+OK \(skipped=\1\)$|^([1-9]\d*) examples?, 0 failures, \2 pending$|^([1-9]\d*) runs, 0 assertions, 0 failures, 0 errors, \3 skips$|^(?:#|\u2139) tests ([1-9]\d*)\n(?:(?:#|\u2139) (?:suites \d+|(?:pass|fail|cancelled) 0)\n)+(?:#|\u2139) skipped \4$|^(?:#|\u2139) tests [1-9]\d*\n(?:#|\u2139) suites \d+\n(?:(?:#|\u2139) (?:pass|fail|cancelled) 0\n){3}(?:#|\u2139) skipped \d+\n(?:#|\u2139) todo \d+$/gm
/** A test or a suite in Node's other form, which counts a suite of skipped tests as one that is well. */
const NODES = /^ *ok \d+ .*(?:# SKIP\b.*|\n +---)$/gm
/** What shows beside such a summary that something was checked: a test that passed in unittest's rows, which may count fewer than it skipped, or a linter's word. */
const DID = /^[sxu]*\.[.sxu]*\n-{60,}$|\.\.\. ok$|^(?:Success: no issues found\b|All checks passed!$)/m
/** What a run that did test something prints: the same output can say of one package or suite that it has no tests. */
const RAN = /(?<![\d.])[1-9]\d* (?:tests?(?! \| \d+ skipped)|examples?|specs?|runs?|pass|passed|failed|passing|failing)\b|^(?:#|\u2139) (?:tests|pass|TOTAL:) [1-9]|\b(?:[Tt]ests run|Passed): *(?:Total )?[1-9]|\.\.\.(?:Passed|Failed)$|^ok (?:\d|\s*\S+\s+(?:\(cached\)|[\d.]+s))(?!.*\[no tests to run\]$)|^> Task \S*:test(?: UP-TO-DATE| FROM-CACHE)?$|^(?:---? )?(?:FAIL|PASS)\b(?!\n(?:coverage: .*\n)?ok .*\[no tests to run\]$)/m
/** Jest's rows on files that are well, as one with nothing but tests still to do is for it. Its row of tests says whether one ran, and where that was cut off,
 *  these do: a test's name can say `no files found`. */
const [JEST_FILES, JEST_TESTS] = [/^PASS .*\.[cm]?[jt]sx?(?: \(.*)?$|^Test Suites: (?:\d+ skipped, )?\d+ passed, .*$/gm, /^Tests: /m]
/** All that `| tail -5` leaves of `cargo test` in a library without tests in its docs, which it comes to only once the others passed. */
const DOC_TESTS = /^(?:\s*Doc-tests \S+)?\s*running 0 tests\s+test result: ok\. 0 passed; 0 failed; (?=.* 0 filtered out;).*$/
/** Claude Code's own words in a result. */
const OWN = /^(?:\(\w+ completed with no output\)|Exit code \d+|Shell cwd was reset to .+)$/gm
/** An output with its colors and Windows' line ends gone and, of a long one, the middle. */
const plain = (output: string): string =>
  (output.length > 40_000 ? `${output.slice(0, 20_000)}\n${output.slice(-20_000)}` : output).replace(/\u001B\[[\d;?]*[A-Za-z]/g, '').replaceAll('\r\n', '\n').replace(OWN, '')

/** Whether a check's result says that nothing was checked. */
function neverRan({ commands, at, isLost }: Check, output: string, isError = false): boolean {
  if (REFUSED.test(output)) return true
  const text = plain(output)
  const says = (list: readonly RegExp[], shown = text): boolean => list.some(one => one.test(text)) && !RAN.test(shown)
  const others = text.replace(SKIPPED, '')
  if (!text.trim() && commands[at]!.words.includes('--if-present')) return true
  return ONLY_MAKE.test(text.trimStart()) || ((isError || isLost) && says(UNSTARTED, text.replace(NOT_SET_UP, ''))) || (others !== text && !DID.test(text) && !RAN.test(others.replace(NODES, ''))) || (says(NOTHING, JEST_TESTS.test(text) ? text.replace(JEST_FILES, '') : text) && !(DOC_TESTS.test(text.trimEnd()) && commands.some(({ words }) => words[0] === 'tail')))
}

/** How a result says that its command goes on in the background, with the id that names its output file. */
const BACKGROUND = /^Command .{0,80}\bbackground(?:ed by user)? (?:with |\()ID: (\w+)/m
const PERSISTED = /^<persisted-output>/ // too long: only its first 2 KB are here
/** Lines that report one passed test or name what ran, and a name can hold any words. */
const PASSED = /^[ \t]*(?:ok \d|# Subtest: |[\u2713\u2714\u221A] (?! *(?:All specs|Test run with|No ESLint) )).*$|^Ran all test suites.*$|^\? .*\[no test files\]$|^.* PASSED(?: +\[ *\d+%\])?$|^.* \.\.\. ok$/gm
/** What npm, pnpm, Yarn and Deno put around the output of a script or a tool. */
const AROUND = /^(?:[$>] .*|yarn run v[\d.]+|Done in [\d.]+m?s\.|Check file:.*)$/
/** Tools that end a run that failed with a line of their own, so one without it passed, and the end of the help that they print in its place for a
 *  flag they don't know. */
const [TELLS, HELP] = [/^(?:g?make|just|task|ninja)$/, /^(?:Report bugs to <|[Uu]sage: (?:\S*\/)?(?:g?make|just|task|ninja)\b|For more information, try |unknown (?:shorthand )?flag: | +-w FLAG )/m]
/** Checks that say nothing where all is well, by their tool or the script's name. A test runner always says something, so its silence is no pass. */
const SILENT = /(?:^|[\s:/._-])(?:[a-z\d]*lint|(?:vue-)?tsc|type[-:_]?check|types|ts[-:_]check|flake8|pyflakes|pycodestyle|shellcheck|jshint|go vet|deno check)(?=[\s:._-]|$)/i
/** What a command runs, each by its name: a tool, a script's file or a task, and nothing of what that is given. */
function namesIn(words: readonly string[]): string[] {
  const { rest } = unwrapped(words)
  const tool = base(rest[0] ?? '')
  const line = /^(?:cmd|powershell|pwsh)$/i.test(tool) || SHELLS.has(tool) ? rest.find(word => /\s/.test(word)) : undefined
  if (line !== undefined) return (commandsOf(line, SHELLS.has(tool)) ?? []).flatMap(one => namesIn(one.words))
  if (rest.includes('--test')) return [] // Node's own runner
  const names = rest.filter((_, n) => !VALUED.has(rest[n - 1] ?? '') || (tool === 'pnpm' && /^-[rw]$/.test(rest[n - 1]!))).flatMap((word, n, all) => {
    const name = MODULE_FILE.exec(word)?.[1] ?? base(unpinned(word))
    const own = [word, word.replace(/^.*:/, '')].find(isTask)
    if (SUBCOMMANDS.has(name)) return [`${name} ${afterFlags(all.slice(n + 1))[0]}`]
    return RUNNERS.has(name.toLowerCase()) || SCRIPT.test(word) || BARE_SCRIPT.test(word) ? [name] : own ? [TASK_FIRST.has(tool) ? `${tool} ${own}` : own] : []
  })
  return TASK_ANY.has(tool) ? names : names.slice(0, 1)
}
const TESTS = /(?:^|[_.-])(?:tests?|specs?)[\w.-]{0,255}\.\w+$/i // a file of tests, whose runner says something
function isQuiet({ commands, at }: Check): boolean {
  const names = namesIn(commands[at]!.words)
  return names.length > 0 && names.every(name => SILENT.test(name) && !TESTS.test(name))
}
/** An end of the output so short that the blank row which many tools put last can be all of it, and one that is a single row. */
const endOf = (rows: string): RegExp => new RegExp(`^(?:tail|Select-Object|select) .*(?:-|-n ?|--lines[= ]|-Last )${rows}(?!\\S)`, 'i')
const [SHORT, ROW] = [endOf('[1-3]'), endOf('1')]
/** A row that would count what failed too, as pytest's last one does. */
const TOLD = /(?<![\d.,/])(?:0|no) (?:[a-z]+ ){0,3}?(?:errors?|fail(?:ed|ures?|ing)?|issues?|problems?|offenses?)\b|\b(?:fail(?:ed|ures?)?|errors)\b[:=]? *0\b|\bpassed\b.{0,200} in [\d.]+m?s\b/i
/** Playwright's count of what passed, which stands last and below what failed. It says that nothing did only where the blank row or the dots above it show. */
const LAST_COUNT = /^(?<!^ *[\u00B7\u00B0\u00B1\u00D7TF]*\n(?: +\d+ skipped\n)?) +\d+ passed \([\d.]+(?:ms|[smh])\)$/gm

// What a run that failed prints, or a tool that found something. A passing test can log a count or an error as well, so these read whole
// lines, and a count is one of a summary: only other counts and a summary's words stand before it, and no sentence goes on after it.
const BESIDE = '(?:[Tt]ests?|doctests?|propert(?:y|ies)|cases?|Spec|Files|Suites|Snapshots|Errors|examples?|specs?|runs?|assertions?|features?|scenarios?|steps?|files?|inspected|Executed|result|TOTAL|DONE|passed|skipped|xfailed|xpassed'
  + '|deselected|completed|failed|FAILED|failures|problems?|warnings?|[Ff]ound|Scanned|success(?:es)?|modules?|unittests?|Build|with|and|svelte-check)\\b'
const COUNT = new RegExp('^(?![^\\w\\n\\r\\u2028\\u2029]*\\d+ (?:errors?|failures?)[^\\w\\n]*$)(?:' // a bare `2 errors` says too little
  + `Summary(?: \\[ *[\\d.]+s\\]|:)|\\[ERROR\\]|[^\\w\\n\\r\\u2028\\u2029]|\\d+ \\||\\d+ errors?\\b|(?:\\d+%? )?${BESIDE})*?([1-9]\\d*)(?: (?:out )?of \\d+)?(?: tests?)? (?:failed|FAILED|fail|failing|failures?|errors?|offenses?|issues?|diagnostics?)\\b`
  + '(?! \\(\\d+ fixed, 0 remaining\\)| detected, \\1 offenses? corrected|[,:;]? (?!(?:in|out|found|(?:is )?detected|generated|occurred|and)\\b)[A-Za-z])', 'm')
const FAILED = [
  COUNT, /\b(?<!\b[Ee]xpected )(?:[Ff]ail(?:ed|ures?|ing|s)?|FAIL|[Ee]rrors|cancelled)\b(?: *[:=])? *[1-9]\d*(?=[ \t]*(?:$|[,.;|)}\]#\u2139\u2714\u2716]|-->)| (?:failure|(?:doc)?tests?\b|propert))/m,
  /\bFAIL(?:ED|URES?)?\b(?![-_]|(?: *[:=])? *0\b| (?:to|is|if|on)\b)/, /\bnot ok \d(?!.*# (?:SKIP|TODO))/i, /^(?:!{5,} |INTERNALERROR> )/m, /\bthreshold\b.{0,200} not met\b|\bcoverage\b.{0,200} (?:less than|not reached)\b/i,
  /^[^\w\n\r\u2028\u2029]*(?:error\b.* (?:failed|exited with|could not compile)\b|npm (?:ERR!|error) |lerna ERR! |g?make\S*: \*\*\* |ERROR +run failed)|\bELIFECYCLE\b|^Found [1-9]\d* problems?$/m, /\b(?:[Tt]ests?|[Ss]uite|[Rr]un)\b.{0,60}(?<!\d|\b0 tests?) [Ff]ailed\b(?!(?: *[:=])? *0\b)|\.\.\.Failed$/m,
  // One thing that a linter or a compiler found, by its place in a file.
  /^\S+\.\w+:\d+:\d+: (?!warning|note|info|\w: \[Corrected\])\S/m, /(?<!\d:?)(?:\d+[:,]\d+(?:\) ?:|:| -)?|\d+(?:\) ?:|:)) +error\b/m, /^(?:error(?:\[[\w-]+\])?:|[A-Z]+\d{3,4}) .*\n *--> /m, /^In \S.* line \d+:$/m,
]
/** What shows plainly that a run passed: a count of what passed or of no fault, or a line that says so of the whole. */
const CLEAR = [
  /(?<![\d.,/])(?:100%|[1-9]\d*) (?:\w+ )?(?:pass(?:ed|ing)?|succe(?:eded|sses|ssful|ss))\b/i, /(?<![\w./,-])([1-9][\d,]*) ?\/ ?\1 (?:\([\d.]+ ?%\) )?(?:[\w-]+ ){0,2}pass(?:ed|ing)?\b/i, /\b(?:pass(?:ed)?|succeeded|ok)\b(?:[:=]| *\])? *(?:Total )?(?:100%|[1-9](?![\d.]*%))/i,
  /(?<![\d.,/])(?:0|no) (?:[a-z]+ ){0,3}?(?:errors?|fail(?:ed|ures?|ing)?|issues?|problems?|offenses?|violations?|vulnerabilities|remaining)\b/i, /\b(?:fail(?:ed|ures?)?|errors)\b[:=]? *0\b/i, /^# ERROR: 0$/, // the last is Automake's
  /^ok\s+\S+\s+(?:\(cached\)|[\d.]+s)/, /^(?:\W*|Result: )(?:OK|PASS)(?: \(.{0,200}\))?\W*$/, /\.\.\.Passed$| PASSED in [\d.]+s$/, /(?<!\bnot )\b(?:all|everything)\b.{0,80}\b(?:pass(?:ed|es)?|ok|good|clean|fine|green)\W*$/i,
  /\bBUILD SUCCESS(?:FUL)?\b|\bTEST SUCCEEDED\b|^Build succeeded|^Success! |\bSuccessfully ran target|\bcongratulations :\)|\brated at 10\.00\/10|^Checked \d+ files?(?: in .*\. No fixes applied\.)?$|\bAll specs passed!|\bwas successful\b|: success$|^ *Finished `?\w+`? .*target\(s\)/,
]
const SOME_BAD = /(?<![\d.,/])[1-9]\d* (?:(?!expected )\w+ )?(?:fail(?:ed|ing|s|ures?)?|error(?:s|ed)?|issues?|invalid|undefined|broken|violations?|vulnerabilit(?:y|ies))\b(?! \(\d+ fixed, 0 remaining\))|\b([1-9]\d*) offenses? detected(?!, \1 offenses? corrected)|\bAFFECTING\b|\btoo many\b|\brated at -?\d\.|^rspec .+(?::\d+|\[[\d:]+\]'?) #/i
// A row with a cross, but for ESLint's count of warnings alone and one that says 0; Node's count where nothing passed; and `2 not passed`.
const LACKING = [/^[ \t]*[\u2715-\u2718\u00D7\u274C](?! \d+ problems? \(0 errors|[^\w\n]*(?:0 \w+|(?:\w+ ){0,2}\w+ ?[:=]? ?(?<![\d.,])0)[ \t]*(?:$|[,(|])) ?\S/m, /^(?:#|\u2139) pass +0$/m, /^# XPASS: +[1-9]/m, /(?<![\d.,/])[1-9]\d* (?:\w+ )?not pass(?:ed|ing)?\b/i]
/** The row by which a tool says that its run was cut off, or counts what no failure tells of: a timeout, a crash or a pass that wasn't expected. Such
 *  words can stand in a log too, so each is as its tool writes it. The count of what passed often stands below, and can be all that looks like an end. */
const CUT_OFF = [
  // dotnet test in its two forms, the second of which counts a test program that crashed as `error: 1`; Meson and Ninja.
  /\bTest Run (?:Aborted|Canceled)(?:\.| with error )|^(?:Total tests: Unknown$| *Test run summary: (?:Aborted|Minimum expected )| {2}error: [1-9]\d*$)/m, /^(?:(?:Timeout|Unexpected Pass): {3,}[1-9]\d* *$|ninja: build stopped: )/m,
  // Jest, RSpec, Minitest, Jasmine, ExUnit and behave; pytest, Vitest and AVA.
  /\bTest run was interrupted\.$|^(?:RSpec is shutting down and will print the summary report|Incomplete: [a-z]|Aborting test suite, |[.EFS]*(?:Interrupted\. Exiting\.\.\.$|ABORTED: ))|\b[1-9]\d* (?:hook|cleanup)_error\b/m,
  /^(?:Tests pass, but maximum allowed warnings exceeded\b| *Leaks +[1-9]| *[1-9]\d* (?:tests? remained pending after a timeout|unhandled rejections?)$)/m,
  // nextest, which names a total only where it ran fewer; nox; and ScalaTest.
  /^ *Summary \[ *[\d.]+s\] (?:\d+\/\d+ (?:test|benchmark)s? run: |.*; cancelled due to )/m, /^nox > \* .*: (?:failed|aborted)\b/m, /\*\*\* (?:RUN|\d+ SUITES?) ABORTED \*\*\*|\bSuites: completed \d+, aborted [1-9]|^(?:\[\w+\] )?Run aborted(?:\.$| after )/m,
]
// A count of what passed out of a total. A step or a try has a number and no count: `Attempt 1 of 3 passed`.
const SOME = String.raw`(?<![\w./,-]|\b(?:attempt|try|run|step|stage|phase|shard|part|round|iteration|job|batch|task|test|suite|check) #?)(\d+(?:,\d{3})*)`
const PASSES = 'pass(?:e[ds]|ing)?|succe(?:eded|ssful|ss)'
const [ALL, GOOD] = [String.raw`(?:the )?(\d[\d,]*)(?![\d/-]|\.\d)`, String.raw`\b(?:${PASSES})\b`]
const COUNTS = [String.raw`${SOME}(?: ?/ ?| (?:\w+ ){0,2}of )${ALL}(?: \([\d.]+ ?%\))? (?:(?!all\b|every|\d)[\w-]+ ){0,3}(?:${GOOD}|ok\b)`, String.raw`(?:${GOOD}|\bok(?=:))[:=]? *${SOME}(?: ?/ ?| (?:\w+ ){0,2}of )${ALL}`,
  String.raw`${SOME} (?:\w+ )?${GOOD} (?:out )?of ${ALL}`].map(source => new RegExp(source, 'gi'))
// The counts of a summary's row, each before its word or after it, and its total: `3 passed, 4 total` and `Total: 4, Passed: 3`.
const LOST = 'timed[ -]?out|timeouts|crashed|hung'
/** What a run that passed can count beside what did, conftest's exceptions among it. */
const LEFT = String.raw`skip(?:s|ped)?|todos?|pending|disabled|ignored|excluded|deselected|omitted|not ?run|inconclusive|incomplete|risky|warn(?:ed|ings?)?|no-op|reused|cached|written|updated|expected fail(?:ures?)?|failed as expected`
  + String.raw`|x(?:fail|pass)(?:ed)?|flaky|retr(?:y|ies)|(?<=\bfailures?, \d+ )exceptions?`
const [COUNTED, NOUN] = [`(${PASSES}|${LOST}|${LEFT}|fail(?:ed|ures?)?|errors?)`, '(?:tests?|specs?|scenarios?|examples?|(?:test )?cases?)']
const AFTER = String.raw`(\d+(?:,\d{3})*)(?![\w%/]|[.,]\d)`
const TALLY = new RegExp(String.raw`${SOME} (?:${NOUN} )?(?:was |were )?${COUNTED}\b(?! ?[:=])|\b${COUNTED}[ :=]*${AFTER}`, 'gi')
const END = String.raw`(?= *(?:$|[,;|()\]]|[.:](?!\w)|[a-z]+ *[:=]))`
const TOTAL = new RegExp([String.raw`${SOME} (?:total(?: ${NOUN})?|${NOUN}(?: (?:run|total|in total|executed))?)${END}`, String.raw`\b(?:total(?: ${NOUN})?(?: run)?\b[ :=]*|${NOUN}(?: (?:run|count|total))? *[:=] *)${AFTER}${END}`,
  String.raw`^\W*Test(?:s| Files) .*\((\d+)\) *$`].join('|'), 'gi') // the last is Vitest's
const numberOf = (text: string): number => Number(text.replaceAll(',', ''))
const isAll = (words: string): RegExp => new RegExp(`^(?:${words})$`, 'i')
const [IS_PASSED, IS_LOST, IS_BAD] = [isAll(PASSES), isAll(LOST), /^(?:fail(?:ed|ures?)?|errors?)$/i]
/** How many a summary's row says passed, null where it doesn't, how many it leaves out, and whether some are lost, which nextest writes in brackets
 *  behind those that passed for a test that may take longer. */
function tally(row: string): { passed: number | null; left: number; isLost: boolean } {
  let [passed, left, isLost]: [number | null, number, boolean] = [null, 0, false]
  for (const { 1: before, 2: first, 3: last, 4: after, index } of row.matchAll(TALLY)) {
    const [word, count] = [first ?? last!, numberOf(before ?? after!)]
    if (IS_PASSED.test(word)) passed = (passed ?? 0) + count
    else if (IS_LOST.test(word)) isLost ||= count > 0 && !/\([^()]*$/.test(row.slice(Math.max(0, index - 80), index))
    else if (!IS_BAD.test(word)) left += count
  }
  return { passed, left, isLost: isLost && (passed !== null || !/[a-z]/i.test(row.replace(TALLY, ''))) }
}
/** Whether a row counts fewer passed than there are, and no row of the same words after it that all of as many did, as the last of a growing count
 *  does. What the row leaves out isn't missing. */
function isShort(rows: readonly string[]): boolean {
  const totals = new Map<string, Set<number>>()
  for (const row of [...rows].reverse()) {
    const words = row.replace(/[\d.,]+/g, '')
    const whole = totals.get(words) ?? new Set<number>()
    totals.set(words, whole)
    const { passed, left, isLost } = tally(row)
    if (isLost) return true
    const pairs = COUNTS.flatMap(count => [...row.matchAll(count)].map(([, some, all]) => [numberOf(some!), numberOf(all!)] as const))
    if (passed !== null) for (const [, before, after, own] of row.matchAll(TOTAL)) pairs.push([passed, numberOf((before ?? after ?? own)!)])
    for (const [some, total] of pairs) {
      if (some + left >= total) whole.add(total)
      else if (!whole.has(total)) return true
    }
  }
  return false
}
/** A word of trouble, or a place in a file, in what stands below the last sign of a pass. */
const TROUBLE = /(?:\b|[a-z])(?:error|fail(?:ed|ure|s|ing)?|exception|fatal|panic(?:ked)?|abort(?:ed|ing)?|killed|terminated|traceback)s?\b|\bERR[!_]|\b(?:exit(?:ed)?|rc|status)\b.{0,20}?[1-9]|segmentation|\b(?:not found|no such|no module named|unrecogni[sz]ed|went wrong|does not (?:contain|exist)|can(?:no|')t|could(?: not|n't))\b|[^\s\d:]:\d/i
/** The commands that hand on all they read, or its end, and those that can cut that end off. Any other picks rows. */
const HANDS_ON = /^(?:tail|cat|tee|less|more|sort|uniq|Select-Object|select|Out-(?:String|Host))(?!\S)/i
const CUTS = /^(?:head(?!\S)|(?:Select-Object|select)\b(?!.* -Last ))/i
/** The commands that show the file a check's output went to. */
const SHOWS = /^(?:tail|head|cat|[ef]?grep|rg|sed|g?awk|cut|sort|uniq)$/
/** The filters that look for failures, and those that change a row but leave none out. */
const isSeeking = (one: string): boolean => (/(?:^|[ /])(?:[efg]?grep|rg|ack|ag) /.test(one) && / -\w*v/.test(one) ? !/\b(?:fail|err)/i.test(one) : /fail|err/i.test(one))
const REWRITES = /^(?:(?:tr|cut|col|fold|nl|expand|paste)(?: |$)|perl -[ln\d]*p|sed(?: -(?:[Eeru]+|-regexp-extended|-unbuffered))*(?:[; ]+(?:-e )?s([^\w\s\\])(?:\\.|(?!\1)[^\\])*\1(?:\\.|(?!\1)[^\\])*\1[gI]*)+$)/
/** How many rows a `tail` leaves, 0 where it counts something else. */
const rowsOf = (tail: string): number => (/ (?:-n ?|--lines[= ])?\+/.test(tail) ? Infinity : Number(/ -(?:n ?|-lines[= ]|Last )?(\d+)(?!\S)/i.exec(tail)?.[1] ?? (/^tail(?: -[fFqv])*$/i.test(tail) ? 10 : 0)))
const ECHOS = 100 // commands of a line that are looked at for what they print
const ECHOES = /^(?:echo|printf|Write-(?:Host|Output))$/i
const CODE = /^(?:[^$]*\\n)?((?:(?!\\n)[^$])*)\$\{?(?:(\?|LASTEXITCODE)|(?:PIPESTATUS\[0|pipestatus\[1)\])\}?([^$]*)$/i

/** The rows of an output without those that the line itself prints, and what those say of the check: `npm test; echo exit=$?`. */
function heard({ commands, at }: Check, rows: readonly string[]): { rest: readonly string[]; says: boolean | null } {
  const bare = rows.map(row => row.trim())
  const [own, printed] = [new Set<string>(), new Set(bare)]
  const { words, loops, depth } = commands[at]!
  const [isTurned, isKept] = [words.includes('!'), endsWell(words)]
  let says: boolean | null = null
  const texts = commands.slice(0, ECHOS).map(command => {
    const [name = '', ...args] = unwrapped(command.words).rest
    return ECHOES.test(name) ? args.filter(arg => !/^-[neE]+$/.test(arg)).join(' ').trim() : null
  })
  const codes = new Map<string, readonly string[]>()
  for (const [n, text] of texts.entries()) {
    if (text === null) continue
    const command = commands[n]!
    /** Whether only `signs` stand between the check and the command before this one, and `last` after that. */
    const follows = (signs: readonly string[], last: string): boolean => n > at && commands[n - 1]!.then === last && commands.slice(at, n - 1).every(({ then = '' }) => signs.includes(then))
    const [, label, status, after = ''] = CODE.exec(text) ?? []
    if (label !== undefined) {
      const codeIn = (row: string): string => (row.startsWith(label) && row.endsWith(after) ? row.slice(label.length, row.length - after.length) : '')
      // One row for each time that the line prints it, which a loop does nobody knows how often.
      const found = codes.get(text) ?? bare.filter(one => /^\d+$/.test(codeIn(one))).slice(loops ? 0 : -texts.filter(one => one === text).length)
      codes.set(text, found)
      if (!found.length) continue
      for (const row of found) own.add(row)
      // A shell of its own hands on one code, and not those of the pipe in it.
      const isNext = follows([status ? '&&' : '|'], ';') && (!!status || commands.slice(at, n).every(one => one.depth === depth))
      // After `!` a 0 is a check that failed, while a pipe keeps the code that the check itself gave.
      if (found.some(row => !Number(codeIn(row)) === (isTurned && isNext && !!status))) return { rest: rows, says: false }
      if (isNext && !isKept && !(isTurned && status)) says = true
    } else {
      const lines = text.split(/\\n|\n/).map(line => line.trim()).filter(Boolean)
      if (!lines.length || !lines.every(line => printed.has(line))) continue
      const isNext = follows(['&&'], '&&')
      if ((isTurned && isNext) || follows(['&&', '||', '|'], '||') || (n > at && command.words[0] === 'else')) return { rest: rows, says: false }
      // In a loop it can be the word on another round, unless a failure has a word of its own.
      if (isNext && !isKept && (!loops || command.then === '||')) says = true
      for (const line of lines) own.add(line)
    }
  }
  return { rest: rows.filter((_, n) => bare[n] && !own.has(bare[n]!)), says }
}

/** Node's word on tests that tested nothing: beside it, one on those that ran has to show, which `tail -5` cuts off. */
const LEFT_OUT = /^(?:#|\u2139) (?:skipped|todo) [1-9]/m
const WAYS = 50 // of a line's looks at one file that are told apart: the rest count as one
type Way = { line: string; isAfter: boolean }[]
/** What the output of a check went through: the rest of its pipe with what stands behind the brackets, the branch or the loop around it, and the same for each
 *  command that shows the file or the variable it went to. `isAfter`: other commands print into that one too, or nobody knows. */
function waysOf({ commands, at }: Check): Way[] {
  const own = commands.slice(at)
  const isAway = own.some(command => command.isAway)
  /** And variables, by name: in how many loops the one run stands whose output it has, Infinity for that of more. */
  const files = new Map<string, { loops: number; isSeen: boolean }>()
  const named = (name: string): string => name.replace(/^(?:\.\/)+/, '').replace(/\$\{(\w+)\}/g, '$$$1')
  const heldIn = (words: readonly string[], isEcho: boolean) => (isEcho ? words.flatMap(word => named(word).match(/\$\w+/g) ?? []) : words).flatMap(one => files.get(named(one)) ?? [])
  /** What was shown before the next run began counts by itself. */
  const write = (name: string, loops: number): void => void files.set(named(name), { loops: files.get(named(name))?.isSeen === false ? Infinity : loops, isSeen: false })
  const ways: Way[] = [[]]
  let [isIn, isAfter, isCaught, isForAll, level] = [true, false, false, false, Infinity]
  for (let n = at + 1; n < commands.length; n++) {
    const { words: before, then, depth = 0, into = [], isAll, loops: round = 0 } = commands[n - 1]!
    const { words, loops: within = 0 } = commands[n]!
    const isLine = ECHOES.test(before[0] ?? '') && isAll === undefined // of its own words, and of what a variable in them holds
    const held = isLine && into.length ? heldIn(before, true) : []
    let from = n - 1 // where the `$( )` in it begins
    if (commands[n - 2]?.then === '$(') while (from > at && n - from < ECHOS && (commands[from - 1]!.depth ?? 0) > depth) from--
    const inner = commands.slice(from, n - 1).filter(command => !command.isMute)
    const loops = n - from >= ECHOS || isMany(inner, round) ? Infinity : round
    if (!isLine || held.length || inner.length) for (const file of into) write(file, isAll || held.length > 1 ? Infinity : Math.max(loops, ...held.map(one => one.loops)))
    const name = from < n - 1 && /^\w+(?=\+?=)/.exec(before.find(word => ASSIGN.test(word)) ?? '')?.[0]
    if (name) write(`$${name}`, loops)
    isCaught ||= then === '$(' && depth <= level
    const isEcho = isCaught && ECHOES.test(words[0] ?? '') && words.some(word => word.includes('$'))
    const isNew = then !== '|' && (depth <= level || !isIn)
    if (isNew) {
      isIn = isEcho || (isAway && SHOWS.test(words[0] ?? ''))
      const shown = isIn ? heldIn(words, isEcho) : []
      isAfter = !shown.length || (shown.length > 1 && words[0] !== 'tail') || shown.some(one => one.loops > within)
      for (const file of shown) file.isSeen = true
      isForAll = false
      if (isIn && ways.length < WAYS) ways.push([])
    } else if (then === '|') {
      isIn ||= depth < level
      isForAll ||= depth < (commands[n - 2]?.depth ?? 0) // behind brackets, which can hold more than one of them
      isAfter ||= isForAll && ways.length > 1
    }
    // One that shows a file can stand deeper than what is before it, as in `echo "$(tail -5 log)"`.
    level = isNew && isIn ? commands[n]!.depth ?? depth : Math.min(level, depth)
    if (!isIn || isEcho) continue
    const step = { line: words.join(' '), isAfter }
    for (const way of isForAll ? ways : ways.slice(-1)) way.push(step)
  }
  return ways
}
/** Whether filters that a check's output went through can't have cut a failure off. */
const isTelling = (picks: readonly string[]): boolean => picks.some(isSeeking) && picks.every(one => isSeeking(one) || REWRITES.test(one))

/** Whether the output of a check whose exit code is lost, or that may not have run, shows plainly that it passed. */
function showsPass(check: Check, output: string): boolean {
  const { commands, at } = check
  const text = plain(output).replace(/\r\n?|[\u2028\u2029]/g, '\n').replace(PASSED, '').replace(LAST_COUNT, ' ?').trimEnd()
  const rows = text.split('\n')
  const { rest: others, says } = heard(check, rows)
  const isOver = passesOver(commands[at]!.words)
  const rest = isOver ? others.filter(row => !/\bBUILD SUCCESS\b/.test(row)) : others // Maven then says it of any run
  const shown = rest.join('\n')
  if (PERSISTED.test(output) || says === false || FAILED.some(one => one.test(shown))) return false
  if (says && !check.isElse) return true
  if ([...LACKING, ...CUT_OFF].some(one => one.test(shown)) || isShort(rest) || (LEFT_OUT.test(shown) && !RAN.test(shown))) return false
  const [isAway, ways] = [commands.slice(at).some(command => command.isAway), waysOf(check)]
  const way = ways.flat()
  const pipe = way.map(({ line }) => line)
  const picks = pipe.filter(one => !HANDS_ON.test(one))
  if (check.isMixed || pipe.some(one => CUTS.test(one)) || (picks.length && !ways.some(one => isTelling(one.map(({ line }) => line).filter(line => !HANDS_ON.test(line)))))) return false
  // An end that is all the output of several checks can leave out the first of them. Blank rows at either end are gone from what is here.
  const count = plain(output).trim().split('\n').length
  if (check.isOneOf && way.some(({ line, isAfter }) => isAfter && /^(?:tail|Select-Object|select)(?!\S)/i.test(line) && 2 * count >= rowsOf(line))) return false
  const clear = rest.map(row => CLEAR.some(one => one.test(row)) && !SOME_BAD.test(row))
  const isTroubled = (from: number): boolean => rest.some((row, n) => n >= from && !clear[n] && (TROUBLE.test(row) || SOME_BAD.test(row)))
  if (clear.includes(true)) return !isTroubled(check.isOneOf ? 0 : clear.lastIndexOf(true)) && (!pipe.some(one => ROW.test(one)) || rest.some(row => TOLD.test(row)))
  // It says nothing, or nothing of a failure where a tool would.
  if (picks.length || isAway || commands.slice(at).some(({ then }) => then === '$(')) return false
  const isUnsure = check.isElse || !!check.isLeft
  if (isUnsure && !rest.length) return false
  return (rest.every(row => AROUND.test(row)) && isQuiet(check) && !pipe.some(one => SHORT.test(one))) || (!isUnsure && !isOver && TELLS.test(base(unwrapped(commands[at]!.words).rest[0] ?? '')) && !HELP.test(shown) && !isTroubled(0))
}
/** Whether a check that came back without an error leaves open how it went: it still runs, or its exit code is lost or can be that of a line
 *  without it, and its output doesn't show that it passed. */
const isOpen = (check: Check, output: string): boolean => BACKGROUND.test(output) || ((check.isLost || check.isElse || !!check.isLeft) && !showsPass(check, output))
/** What a finished command says of the check in it. `away`: the id of its run where it goes on in the background, so nothing shows yet how it went.
 *  `isAnyway`: it is a check whatever was changed. A script that is one only since it was changed can be what rewrote other files. */
export type Verdict = { check: Check; isPassed: boolean; away: string | null; isAnyway: boolean }
/** Null where the line runs no check, or where its result says that nothing was checked. */
export function verdictOn(line: string, { tool, output, isError = false }: { tool: string; output: string; isError?: boolean | undefined }, where: Where): Verdict | null {
  const isPosix = tool === 'Bash'
  const check = checkIn(line, where, isPosix)
  if (!check || neverRan(check, output, isError)) return null
  return { check, isPassed: !isError && !isOpen(check, output), away: BACKGROUND.exec(output)?.[1] ?? null, isAnyway: checkIn(line, { ...where, changed: new Set() }, isPosix) !== null }
}
/** Whether an agent's check settles the work before it. One that failed for the agent whose work it checks doesn't, since Claude has only that agent's
 *  word on it. Nor does one that the agent leaves running, until it reads that it passed. */
export const settles = ({ isPassed, away }: Verdict, hasChanged: boolean): boolean => isPassed || (!hasChanged && !away)
/** Whether an agent that looked at `named` and read `read` there saw that its check in the background, the run `id`, ended and passed. Claude Code
 *  closes the output's file with the exit code, and its Read tool numbers the lines. */
export function sawPass(check: Check, id: string, named: string, read: string): boolean {
  if (!named.includes(`${id}.output`)) return false
  const text = plain(read).replace(/^ *\d+\t/gm, '')
  const codes = [...text.matchAll(/^\[(?:exited with code (\d+)|killed)\]$/gm)].map(([, code]) => code)
  const own = text.replace(/^\[exited with code 0\]$/gm, '')
  return codes.length > 0 && codes.every(code => code === '0') && !neverRan(check, own) && !isOpen(check, own)
}
