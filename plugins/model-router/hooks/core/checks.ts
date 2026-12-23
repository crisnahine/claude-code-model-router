// Whether a shell command runs a check: a test, lint or type-check tool, a task or script named for one, or the very program that was
// changed. It reads plain commands, past the usual wrappers, and takes anything it can't read for no check, which costs one reminder at most.

const words = (text: string): ReadonlySet<string> => new Set(text.trim().split(/\s+/))

const RUNNERS = words(`pytest py.test unittest tox nox jest vitest mocha rspec phpunit ctest tsc mypy pyright ruff eslint flake8 pylint clippy
  golangci-lint rubocop basedpyright bandit behave ava jasmine oxlint stylelint vue-tsc svelte-check staticcheck gotestsum ginkgo govulncheck
  standardrb brakeman cucumber phpstan psalm phpcs pest ktlint detekt clang-tidy cppcheck swiftlint hlint shellcheck bats tflint hadolint
  actionlint yamllint markdownlint markdownlint-cli2 invoke-pester`)
/** Tools that check only under some subcommands: `playwright install`, `cypress open` and `biome format` don't. */
const SUBCOMMANDS = new Map(Object.entries({
  playwright: 'test', cypress: 'run', 'pre-commit': 'run', biome: 'check lint ci', ty: 'check', srb: 'tc typecheck', pyre: 'check', ng: 'test lint e2e',
  dbt: 'test', dune: 'test runtest', forge: 'test', hardhat: 'test', 'wasm-pack': 'test', gleam: 'test check', lein: 'test check',
}).map(([tool, checks]) => [tool, words(checks)]))
const NOT_CHECKS = new Map([['ruff', words('clean rule linter config version server analyze help format')],
  ['tox', words('list l config c quickstart q depends de devenv d')], ['vitest', words('list')]]) // a runner's subcommands that check nothing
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
    caffeinate unbuffer chronic ionice arch poe`)].map(name => [name, 0] as const),
  ...['elixir -S', 'devbox run', 'mise run', 'deno task', 'uv run', 'uv tool run', 'pipx run', 'poetry run', 'pipenv run', 'pdm run', 'hatch run', 'rye run', 'conda run',
    'mamba run', 'pixi run', 'bundle exec', 'rbenv exec', 'asdf exec'].map(name => [name, 0] as const),
  ...['timeout', 'gtimeout', 'rvm', 'nvm exec', 'mise exec', 'mise x', 'docker exec', 'docker run', 'docker compose run', 'docker compose exec', 'docker-compose run',
    'docker-compose exec', 'podman exec', 'podman run', 'kubectl exec', 'direnv exec', 'nix develop', 'nix shell', 'flock', 'script'].map(name => [name, 1] as const),
])
const RUNS_TASKS = words('poe') // and the wrappers of two words that end in `run` or `task`
/** Flags whose next word is a value, so `make -C test build` runs no `test`. */
const VALUED = words(`-C -f -I -o -W -d -t -c -F -p -b -g -x -r -u -w --directory --file --makefile --exclude-task --tests --project-dir --build-file --config --justfile
  --working-directory --working-dir --manifest-path --color --dir --taskfile --workspace --prefix --filter --package --cwd --env-file --profiles-dir --configuration --dependency --task --loglevel --reporter`)

// A task named for setting up, fixing or watching checks nothing: `lint:fix`, `test-setup`, `test:watch`, `test-image`.
const TASK = /^(?!tests?[:_-](?:[\w.:-]*[:_-])?(?:clear|migrate|image|build|up|down|report)$)(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen|bundle|autofix|fixall|write|staged)(?![a-z\d]))(?![\w:.-]*[:_-](?:format(?:ting)?|fmt|prettier)(?![a-z\d]))(?:tests?|lint|type-?check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer|detekt)(?:[:_-][\w:.-]*)?$/i
const SUITE = /^(?:ci|(?:unit|e2e)(?:[_:-]tests?)?|integration[_:-]tests?)$/
const GRADLE = /^(?!(?:clean|compile|process|assemble|bundle|install|package|pre|prepare|uninstall|validateSigning|generate|publish|merge|copy|build|write|setup|skip|list|print|watch)(?![a-z]))(?!\w*(?:Classes|Jar|Resources|Fixtures|Fix|Baseline|Watch|Compile)(?![a-z]))(?:(?:test|lint)(?![a-z])\w*|\w*(?:Tests?|Check))$/
// A script named for a check: test_api.py, run_checks.sh, verify.sh; `checkout.sh`, `verify-token.js` and `lint_fix.py` are not.
const SCRIPT = /^(?:\S*\/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate|runtests|ci)\.(?:py|[cm]?[jt]s|rb|sh|ps1|cmd|bat)$/
const BARE_SCRIPT = /^(?!-|\w*=|\/(?:usr\/(?:local\/)?)?bin\/test$)(?:\S*\/(?:tests?|lint|check|run[_-]?tests)|(?:\S*\/)?tests?\/run(?:\.\w+)?)$/
const MODULE_FILE = /(?:^|\/)node_modules\/([\w.-]+)\/bin\/\1\.[cm]?js$/
const LINE = /^(?:\/[ckr]|-c|-command)$/i // the flag before a whole command line
const POWERSHELL = /^(?:-(?:no\w+|sta|mta|login|(?:ex\w*|ep|w|windowstyle|wd|workingdirectory) \S+) )*(-(?:c|command|f|file)) ([^]+)$/i
const PYTHON = /^(?:py|python[\d.]*|\$\{?\w+\}?)$/ // a variable too, which can hold the interpreter
const ASSIGN = /^[A-Za-z_]\w*\+?=/
// Flags that list, print or set up instead of running.
const PRINTS = /^(?:-h|-list|-help|--(?:version|help|collect-?only|co|no-run|dry-run|just-print|recon|init|install-types|setup-(?:only|plan)|fixtures|markers|clear-?[cC]ache|list(?!-different$)[\w-]*|list[A-Z]\w*|show-?(?:only|[cC]onfig|settings|files)|print-(?:config|labels)|env-info|long-help|help-msg|generate-[\w-]+|auto-gen-config|summary|graph))(?:=|$)/
const PRINTS_FOR = new Map([['tsc', /^--clean$/], ['tox', /^-[vqr]*[la]\w*$|^--notest$/], ['nox', /^-[vrR]*l/], ['ctest', /^-V*N/], ['go', /^--?[nc]$/], ['jest', /^-v$/], ['eslint', /^-v$/], ['pytest', /^-V$/], ['py.test', /^-V$/],
  ['task', /^-[a-zA-Z]*[nlaih]|^--(?:status|json)$/], ['rake', /^-[nPTWD]$|^--(?:prereqs|tasks|where|describe)$/], ['just', /^-[nls]$|^--(?:show|evaluate|dump|variables)$/],
  ['ninja', /^-[nt]$/], ['make', /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/], ['gmake', /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/], ['mvn', /^-D(?:skipTests|maven\.test\.skip)(?:=true)?$|^test-compile$/],
  ['mvnw', /^-D(?:skipTests|maven\.test\.skip)(?:=true)?$|^test-compile$/], ['gradle', /^-m$/], ['gradlew', /^-m$/], ['cargo', /^(?:archive|show-config|list)$/], ['mage', /^-(?:l|clean)$/]])
// Python given on the command line checks when it asserts or runs a test tool, and has nothing in it that can write.
const CODE_CHECKS = /(?:^|[\n;:])[^\S\n]*assert\b|\b(?:unittest\.(?:main|TextTestRunner)|pytest\.main|doctest\.testmod)\b/
const CODE_WRITES = /\b(?:write\w*|open|dump|save\w*|remove|unlink|rename|replace|mkdir|makedirs|rmtree|copy\w*|move|touch|system|popen|run|call|check_call|check_output|exec\w*|eval|spawn\w*|to_\w+|setattr|getattr|__\w+__|subprocess|shutil|sqlite3|socket|requests|urllib|importlib|ctypes|venv|mailbox|tempfile|fileinput|asyncio|runpy|ensurepip|timeit|logging|zipapp|py_compile|compileall|zipfile|tarfile|gzip|bz2|lzma|cProfile|distutils|tkinter|readline|tofile|memmap|imwrite|mknod|l?chown|chmod)\b/i

const WORDS = 1_000 // words of one command that are looked at: each `npx` of a long row of them starts over with the rest
const PATH = 1_024 // characters of the longest folder that a `cd` is followed to, as macOS takes no longer one

/** One simple command: its words with quotes gone, and the heredoc it reads. */
type Command = { words: string[]; input?: string; piped: boolean }

/** The simple commands of a line, those inside `$(...)` and `(...)` too, or null when a quote or a bracket never closes. */
function commandsOf(text: string, posix: boolean): Command[] | null {
  const found: Command[] = []
  const outer: { command: Command; word: string | null; quoted: boolean; joined: boolean }[] = []
  let [command, word, quoted, drop]: [Command, string | null, boolean, boolean] = [{ words: [], piped: false }, null, false, false]
  let heredocs: { command: Command; tag: string; tabs: boolean }[] = []
  const endWord = (): void => {
    if (word !== null && !drop && command.words.length < WORDS) command.words.push(word)
    if (word !== null) drop = false
    word = null
  }
  const endCommand = (piped = false): void => {
    endWord()
    if (command.words.length) found.push(command)
    ;[command, drop] = [{ words: [], piped }, false]
  }
  const open = (joined: boolean): void => {
    if (!joined) endCommand()
    outer.push({ command, word: joined ? word ?? '' : null, quoted, joined })
    ;[command, word, quoted, drop] = [{ words: [], piped: false }, null, false, false]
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
      else [i, drop] = [i + /^(?:<<<|&>>?|[<>]&|>>|>\||<>|[<>])/.exec(text.slice(i, i + 3))![0].length - 1, true]
    } else if (c === '(' && word?.endsWith('=')) { // an array's words are no command
      i = text.indexOf(')', i)
      if (i < 0) return null
    } else if (c === '(') open(false)
    else if (c === ')') {
      const back = outer.pop()
      if (!back) [command, word] = [{ words: [], piped: false }, null] // a pattern of a `case`
      else {
        endCommand()
        ;({ command, word, quoted } = back)
      }
    } else if (c === '\n') {
      endCommand()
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
      endCommand(pipe)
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
const prints = (args: readonly string[], tool = ''): boolean => {
  const own = args.includes('--') ? args.slice(0, args.indexOf('--')) : args // the rest goes to the task
  return args.some(arg => PRINTS.test(arg)) || own.some(arg => PRINTS_FOR.get(tool)?.test(arg))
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
      if (word === '--') own = 0
      else if (/^[-+]./.test(word)) { if (!word.includes('=') && !/^[-+]/.test(rest[i + 1] ?? '-') && !isKnown(rest[i + 1]!) && (VALUED.has(word) || !/x$/.test(key))) i++ }
      else if (!ASSIGN.test(word) && (!own-- || isKnown(word))) break
    }
    ;[rest, task] = [rest.slice(i), RUNS_TASKS.has(key) || / (?:run|task)$/.test(key)]
    if (key === 'hatch run' && rest[0]?.includes(':')) rest = [rest[0].replace(/^.*:/, ''), ...rest.slice(1)] // `test:pytest` runs it in `test`
  }
}

/** Where a command runs: a check script outside the project is no check, since an agent may have written it to check its own work.
 *  `changed` holds the full paths of the files whose own run checks them. */
type Where = { cwd: string; root: string; home: string; changed: ReadonlySet<string> }

function resolve(path: string, { cwd, home }: Where): string {
  const full = path.startsWith('~') ? `${home}/${path.slice(1)}` : /^(?:\/|[A-Za-z]:)/.test(path) ? path : `${cwd}/${path}`
  const parts: string[] = []
  for (const part of full.split('/')) if (part === '..') parts.pop(); else if (part && part !== '.') parts.push(part)
  return `${full.startsWith('/') ? '/' : ''}${parts.join('/')}`
}
const isInside = (path: string, where: Where): boolean =>
  /^\$/.test(path) || `${resolve(path, where)}/`.startsWith(`${where.root.replace(/\/$/, '')}/`)

const isChanged = (path: string, where: Where): boolean => where.changed.has(resolve(path, where))

/** Whether what changed lies in the folder or the Python module at `path`, so that to run it runs the change. */
const holdsChanged = (path: string, where: Where): boolean => {
  const full = resolve(path, where)
  return [...where.changed].some(file => file === `${full}.py` || file.startsWith(`${full}/`))
}

const codeChecks = (code: string): boolean => code.length < 32_000 && CODE_CHECKS.test(code) && !CODE_WRITES.test(code)

function scriptChecks([script, ...args]: readonly string[], where: Where): boolean {
  if (!script || prints(args)) return false
  // A shell script given a test file runs it: `bash run.sh tests/test_a.py::test_b`.
  return isChanged(script, where) || isInside(script, where) && (SCRIPT.test(script) || BARE_SCRIPT.test(script) || (script.endsWith('.sh') && args.some(arg => SCRIPT.test(arg.split(/[:[]/)[0]!))))
}

/** Whether a package manager's arguments run a check: `npm run lint`, `yarn workspace web test`, `pnpm exec vitest`. */
function packageChecks(name: string, args: readonly string[], where: Where, deep: number): boolean {
  const valued = name === 'pnpm' ? new Set([...VALUED].filter(flag => flag !== '-w' && flag !== '-r')) : VALUED
  let rest = afterFlags(args, valued)
  if (name === 'yarn' && rest[0] === 'workspace') rest = rest.slice(2)
  if (name === 'yarn' && rest[0] === 'workspaces') rest = afterFlags(rest.slice(rest[1] === 'foreach' ? 2 : 1), FOREACH)
  const verb = rest[0] ?? ''
  if (/^(?:run|run-script|exec|x|dlx)$/.test(verb)) rest = afterFlags(rest.slice(1), valued)
  const named = verb !== rest[0]
  if (name === 'npm' && !named) return /^(?:t|tst|test)$/.test(verb) && !prints(args)
  if (/^(?:(?:pnpm|bun) ci|composer (?:validate|check-platform-reqs))$/.test(`${name} ${verb}`)) return false // the tool's own, no script of the project's
  if (isTask(rest[0]) || rest[0] === 't') return !prints(args)
  return isTool(rest[0] ?? '') && runs({ words: [...rest], piped: false }, where, deep)
}

function runs(command: Command, where: Where, deep: number): boolean {
  const { rest, task } = unwrapped(command.words)
  const [word = '', ...args] = rest
  const [name, second = ''] = [base(word), args[0] ?? '']
  const again = (more: readonly string[]): boolean => runs({ ...command, words: [...more] }, where, deep)
  if (!word) return false
  if (task && isTask(word)) return !prints(args)
  if (name === 'nix-shell') return args.some((arg, n) => /^--(?:run|command)$/.test(arg) && runsCheck(args[n + 1] ?? '', where, true, deep + 1))
  if (SHELLS.has(name)) {
    const code = args.findIndex(arg => /^-\w+$/.test(arg) && arg.includes('c'))
    const script = args.findIndex((arg, n) => !/^[-+]/.test(arg) && !/^[-+]\w*o$/.test(args[n - 1] ?? ''))
    if (args.some(arg => /^-\w*n/.test(arg))) return false // it only reads the script
    if (code >= 0 && (script < 0 || code < script)) return runsCheck(args[code + 1] ?? '', where, true, deep + 1)
    if (script >= 0 && !args.some((arg, n) => n < script && /^-\w*s/.test(arg))) return scriptChecks(args.slice(script), where)
    return command.input !== undefined && runsCheck(command.input, where, true, deep + 1)
  }
  if (/^(?:cmd|powershell|pwsh)$/i.test(name)) {
    const given = args.map((arg, n) => (n && /[\s&|;<>()]/.test(arg) && !args[n - 1]!.match(LINE) ? `'${arg}'` : arg)).join(' ')
    const [, flag = '', line = ''] = (/^cmd$/i.test(name) ? /^(?:\/[a-bd-jl-qs-z](?::\w+)? )*(\/[ckr]) ([^]+)$/i : POWERSHELL).exec(given) ?? []
    return /^-f/i.test(flag) ? /^\S+\.ps1(?:\s|$)/i.test(line) && scriptChecks(line.replaceAll('\\', '/').split(' '), where) : runsCheck(line, where, false, deep + 1)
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
  if (name === 'node' || name === 'ruby' || name === 'php') {
    if (args.some(arg => /^(?:-[wvdlpa]*c|--check|-\w*e|-r|--eval|--print|-p)$/.test(arg) && !(name === 'node' && arg === '-r'))) return false
    const [file = '', ...rest] = afterFlags(args)
    return again([MODULE_FILE.exec(file)?.[1] ?? file, ...rest])
  }
  if (RUNS_FILES.has(name) && isChanged(afterFlags(args[0] === 'run' ? args.slice(1) : args)[0] ?? '', where)) return !prints(args)
  if (/^(?:go|cargo)$/.test(name) && second === 'run' && holdsChanged(name === 'go' ? afterFlags(args.slice(1))[0] ?? '' : '.', where)) return !prints(args, name)
  if (PACKAGES.has(name)) return packageChecks(name, args, where, deep)
  if (prints(args, name)) return false
  const first = afterFlags(args)[0] ?? ''
  if (RUNNERS.has(name.toLowerCase())) return !NOT_CHECKS.get(name)?.has(first)
  if (SUBCOMMANDS.has(name)) return SUBCOMMANDS.get(name)!.has(first)
  if (TASK_FIRST.has(name)) return TASK.test(first) || (name === 'task' && SUITE.test(first))
  if (TASK_ANY.has(name)) {
    const targets = args.filter((_, n) => !VALUED.has(args[n - 1] ?? '') || (name === 'nx' && args[n - 1] === '-t')).flatMap(arg => (name === 'nx' ? arg.replace(/^--?t(?:argets?)?=/, '').split(',') : [arg]))
    return targets.some((target, n) => {
      const own = target.replace(/^.*:/, '')
      return TASK.test(target) || TASK.test(own) || (name.startsWith('gradle') && (own === 'build' || GRADLE.test(own))) || (SUITE.test(target) && (/^g?make$/.test(name) || (name === 'just' && !n)))
        || (name === 'sbt' && /^(?:[\w.-]+[/:])*test(?:Only|Quick)?(?:\s|$)/.test(target))
    })
  }
  return scriptChecks(rest, where)
}

/** Whether the command line runs a check, down to 3 shells inside shells. */
export function runsCheck(line: string, where: Where, posix: boolean, deep = 0): boolean {
  let at = where
  const commands = (deep > 3 ? null : commandsOf(line, posix)) ?? []
  for (const [n, command] of commands.entries()) {
    const before = commands[n - 1]
    const fed = command.piped && before?.input !== undefined && before.words.join(' ') === 'cat' // `cat <<EOF | python3`
    if (runs(fed ? { ...command, input: before.input, piped: false } : command, at, deep)) return true
    const { rest } = unwrapped(command.words)
    if (/^(?:cd|pushd|chdir|Set-Location|sl|Push-Location)$/i.test(rest[0] ?? '')) {
      const cwd = resolve(afterFlags(rest.slice(1))[0] ?? '~', at)
      if (cwd.length < PATH) at = { ...at, cwd }
    }
  }
  return false
}

// A call that was refused, a tool, script, task or folder that wasn't there, a line the shell refused, or a run that found no tests.
const REFUSED = /^(?:Permission (?:to use |for this (?:tool use|action) )|The user doesn't want to |This command requires approval|PreToolUse:\S+ hook error)/
const ONLY_MAKE = /^(?:g?make(?:\[\d+\])?: (?=.*(?:Nothing to be done for|is up to date)).*(?:\n|$))+$/
const NOT_STARTED = [
  /^(?:.{0,200}: )?[Cc]ommand not found(?:: \S+)?$/m, /^\S{0,300}python\S{0,20}: (?:No module named \S+$|can't open file )/im,
  /^(?:\S{0,300}sh|\(eval\))(?::\w+){0,3}: .{0,200}(?:syntax error|[Nn]o such file or directory|[Pp]ermission denied|can't (?:cd|open) |: not found$)/m,
  /^(?:zsh|\(eval\))(?::\w+)*: (?:parse error|(?:no such file or directory|permission denied|not a directory): )/m,
  /is not recognized as (?:an internal or external command|the name of a cmdlet)/, /^npm (?:error|ERR!) (?:Missing script|could not determine executable|404 )/m, /^Error: no test specified$|^ESLint couldn't find an eslint\.config|^Could not find '.*'$/m,
  /^(?:g?make|just)\S*: \*\*\* No rule to make target/m, /\bCommand "[^"\n]+" not found\b|\bMissing script: |Couldn't find a script named|^error: (?:Script not found|Failed to spawn: |no such command)|^Task not found: /m,
  /^=* ?no tests ran\b/m, /^(?:Ran|running) 0 tests\b/m, /^(?:#|\u2139) tests 0$/m, /^[ \t]*0 passing\b/m, /^0 examples, 0 failures\b/m, /\bExecuted 0 tests\b|\bNo tests (?:executed!|to run\.)|\bNo test is available in /, /\[no test(?: file)?s(?: to run)?\]$/m, /^(?:\S+: )?No (?:tests?|test files?|test modules?|tests were) found\b/m,
]
/** What a run that did test something prints: the same output can say of one package or suite that it has no tests. */
const RAN = /(?<![\d.])[1-9]\d* (?:tests?|examples?|specs?|runs?|pass|passed|failed|passing|failing)\b|^(?:#|\u2139) (?:tests|pass) [1-9]|\b(?:Tests run|Passed): *[1-9]|^ok\b(?!.*\[no tests to run\]$)|^(?:---? )?(?:FAIL|PASS)\b/m
/** An output with its colors gone and, of a long one, the middle. */
const plain = (output: string): string => (output.length > 40_000 ? `${output.slice(0, 20_000)}\n${output.slice(-20_000)}` : output).replace(/\u001B\[[\d;]*m/g, '')

/** Whether a check's output says that nothing was checked. */
export function neverRan(output: string): boolean {
  const text = plain(output)
  return REFUSED.test(text) || ONLY_MAKE.test(text) || (NOT_STARTED.some(line => line.test(text)) && !RAN.test(text))
}

/** How a result says that its command goes on in the background, with the id that names its output file. */
const BACKGROUND = /^Command .{0,80}\bbackground(?:ed by user)? (?:with |\()ID: (\w+)/m
const HIDES = /[|;\n]|(?<![&>])&(?![&>])/ // a pipe, a command after it or a job of its own takes the exit code of a check
/** Lines that report one passed test, whose name can hold any words. */
const PASSED = /^[ \t]*(?:ok \d|# Subtest: |[\u2713\u2714\u221A] ).*$|^.* PASSED(?: +\[ *\d+%\])?$/gm

// What a run that failed prints, or a tool that found something. A passing test can log a count or an error as well, so these read whole
// lines, and a count is one of a summary: only other counts and a summary's words stand before it, and no sentence goes on after it.
const BESIDE = '(?:[Tt]ests?|cases?|Spec|Files|Suites|Snapshots|Errors|examples?|specs?|runs?|assertions?|features?|scenarios?|steps?|files?|inspected|Executed|result|TOTAL|DONE|passed|skipped|xfailed|xpassed'
  + '|deselected|completed|failed|FAILED|failures|problems?|warnings?|[Ff]ound|Scanned|success(?:es)?|modules?|unittests?|Build|with|and|svelte-check)\\b'
const COUNT = new RegExp('^(?![^\\w\\n]*\\d+ (?:errors?|failures?)[^\\w\\n]*$)(?:' // a bare `2 errors` says too little
  + `Summary(?: \\[ *[\\d.]+s\\]|:)|\\[(?:ERROR|doctest)\\]|[^\\w\\n]|\\d+ \\||\\d+ errors?\\b|(?:\\d+%? )?${BESIDE})*?([1-9]\\d*)(?: (?:out )?of \\d+)?(?: tests?)? (?:failed|FAILED|fail|failing|failures?|errors?|offenses?)\\b`
  + '(?! \\(\\d+ fixed, 0 remaining\\)| detected, \\1 offenses? corrected|[,:;]? (?!(?:in|out|found|(?:is )?detected|generated|occurred|and)\\b)[A-Za-z])', 'm')
const FAILED = [
  COUNT, /^(?:[^,\n:]{1,80}: *[\d.]+s?,)*[ \t]*Failed: *[1-9]\d*(?=[ \t]*$|[,.]| failure)/m, /^[^\w\n]*[1-9]\d*\/\d+ (?:targets )?failed(?=$|,| \()/m, /\*\*\* [1-9]\d* TESTS? FAILED \*\*\*|\([1-9]\d* FAILED\)|^ *[1-9]\d* FAILED TESTS?$|^\[  FAILED  \] /m,
  /^\d+:\d\d \+\d+(?: ~\d+)? -[1-9]\d*: Some tests failed|^TEST RUN FAILED$|\bSome tests did not pass: |^Result \(\d+ files?\): *\n- [1-9]|^Result: FAIL$|^# failed [1-9]\d* of |^\[ FAIL [1-9]|^Fail: +[1-9]|^\/\/\S+ +FAILED in |^ninja: build stopped: |^task: Failed to run task |^lerna ERR! /m,
  /^(?:\[[A-Z]+\] )?(?:Tests|Test summary)\b.{0,200}\b(?:Failures|Errors|failed): *[1-9]/m, /^(?:#|\u2139) fail +[1-9]/m, /^[ \t]*not ok \d(?!.*# (?:SKIP|TODO))/im,
  /^[ \t]*(?:--- )?FAIL(?:ED|URES!)?(?![\w-]| to\b)/m, /(?:\.\.\. (?:FAIL|FAILED|ERROR)|\.\.\.Failed|\bFAILED +\[ *\d+%\])$/m, /^(?:\u2716 failing tests:$|Failed! |Test Run Failed\.|Errors while running CTest|xcodebuild: error: | *evaluation failed :\(|rspec \S.* # )/m,
  /^(?:\[[A-Z]+\] |\*\* )?(?:BUILD|TEST|Build) FAIL(?:ED|URE)\b|^FAILURE: Build failed|^\[ERROR\] (?:Failed to execute goal |\[Help 1\])/m, /^g?make\S*: \*\*\* /m,
  /^error: (?:test failed|Test failed|Type checking failed|Build failed|Recipe `|script ")/m, /\bdue to [1-9]\d* previous errors?\b/, /\berror (?:TS|CS|FS|BC)\d{3}/, /^vet: /m, /^[1-9]\d* issues?:$/m, /^ESLint found too many warnings/m,
  /^(?:[^\w\n]*ELIFECYCLE[^\w\n]+|error )(?:Command|Test) failed\b|^npm (?:ERR!|error) (?:code ELIFECYCLE|Test failed|Lifecycle script)|^[^\w\n]*ERROR +run failed: command/m,
  // One thing that a linter or a compiler found, which is all that `| head` leaves.
  /^ +\d+:\d+ +error +\S/m, /^(?:In \S.* line \d+:$| +https:\/\/www\.shellcheck\.net\/wiki\/SC\d+ -- )/m, /^\S+(?:\.go:\d+:\d+: \S|\.pyi?:\d+:\d+: [A-Z]+\d{3}|\.rb:\d+:\d+: [A-Z]: (?!\[Corrected\])|\.ya?ml:\d+:\d+: .* \[[\w-]+\]$)/m, /^[ \t]*\S+:\d+(?::\d+)?(?::| -) error: /m, /^(?:error(?:\[E\d+\])?:|[A-Z]+\d{3,4}) .*\n *--> /m,
]
/** What a program prints that broke off, or a script of its own exit code. Tests print such lines of what they test, so where a test run
 *  reports itself these count for nothing. */
const BROKE = [
  /^Node\.js v\d/m, /^(?:(?:PHP )?(?:Fatal|Parse) error: | +thrown in \S.* on line \d+$)/m, /^Exception in thread "/m, /^\S+:\d+:in .* \([\w:]+\)$/m, /^(?:thread '[^'\n]*' .{0,40}panicked at |error: Uncaught )/m, /^ *code: 'ERR_ASSERTION',$/m,
  /^[^\w\n]*(?:(?:exit|rc)(?:[ _]?(?:code|status))?[ \t]*(?:[=:][ \t]*)?|status=)[1-9]\d*[^\w\n]*$/im,
  /(?:^|\n)(?:[ \t]+\S.*\n(?:\w+\.)*\w*(?:Error|Exception)(?::.*)?|[^\w\n]*[1-9]\d* errors?)$/, // at the very end
]
/** The words before an exit code that the command line itself prints: `echo "exit: $?"`. */
const ECHOED = /\becho +(?:-\w+ +)*["']?([^"'`$\n;|&]{0,80})\$(?:\?|\{?(?:PIPESTATUS|pipestatus)\[)/g

function showsFailure(line: string, output: string): boolean {
  const all = plain(output).replace(/\r\n?|[\u2028\u2029]/g, '\n')
  const text = all.replace(PASSED, '').trimEnd()
  const rows = text.split('\n')
  const isCode = (label: string): boolean => (label ? rows.some(row => row.startsWith(label) && /^[1-9]\d*\b/.test(row.slice(label.length))) : /^[1-9]\d*$/.test(rows.at(-1)!))
  return FAILED.some(one => one.test(text)) || [...line.matchAll(ECHOED)].some(([, label]) => isCode(label!)) || (!RAN.test(all) && BROKE.some(one => one.test(text)))
}
/** Whether a check that came back without an error leaves open how it went: it still runs, or its line hides the exit code and its output
 *  shows a failure, as `npm test | tail` and `npm test; echo $?` do. */
export const isOpen = (line: string, output: string): boolean => BACKGROUND.test(output) || (HIDES.test(line) && showsFailure(line, output))
/** The id of the background run that a result tells of. */
export const backgroundOf = (output: string): string | null => BACKGROUND.exec(output)?.[1] ?? null
/** Whether what an agent read of such a run's output file shows that the check `line` ended and passed. Claude Code closes the file with the
 *  exit code, and its Read tool numbers the lines. */
export function hasPassed(line: string, read: string): boolean {
  const text = plain(read).replace(/^ *\d+\t/gm, '')
  const codes = [...text.matchAll(/^\[(?:exited with code (\d+)|killed)\]$/gm)].map(([, code]) => code)
  const own = text.replace(/^\[exited with code 0\]$/gm, '')
  return codes.length > 0 && codes.every(code => code === '0') && !neverRan(own) && !isOpen(line, own)
}
