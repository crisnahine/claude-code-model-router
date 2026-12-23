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
  dbt: 'test', dune: 'test runtest', gleam: 'test check', lein: 'test check',
}).map(([tool, checks]) => [tool, words(checks)]))
const NOT_CHECKS = new Map([['ruff', words('clean rule linter config version server analyze help format')],
  ['tox', words('list l config c quickstart q depends de devenv d')], ['vitest', words('list')]]) // a runner's subcommands that check nothing
const FORMATTERS = /^(?:black|prettier|isort|rustfmt|(?:cargo|terraform|deno) fmt|(?:ruff|dotnet|mix|gleam) format)$/
const FORMAT_CHECKS = words('--check -check --check-only --check-formatted --verify-no-changes')
/** Tools whose first argument names the task, and those that take a task anywhere. */
const TASK_FIRST = words('cargo go dotnet swift mix deno bazel bazelisk flutter dart rails manage.py artisan hatch stack cabal meson terraform task mage composer')
const TASK_ANY = words('make gmake just mvn mvnw gradle gradlew rake sbt zig turbo nx lerna xcodebuild ninja')
const PACKAGES = words('npm pnpm yarn bun')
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

// A task named for setting up, fixing or watching checks nothing: `lint:fix`, `test-setup`, `test:watch`.
const TASK = /^(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen|bundle|autofix|fixall|write|staged)(?![a-z\d]))(?!(?!check[:_-])[\w:.-]*[:_-]format(?![a-z\d]))(?:tests?|lint|type-?check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer|detekt)(?:[:_-][\w:.-]*)?$/i
const SUITE = /^(?:(?:unit|e2e)(?:[_:-]tests?)?|integration[_:-]tests?)$/
const GRADLE = /^(?!(?:clean|compile|process|assemble|bundle|install|package|pre|prepare|uninstall|validateSigning|generate|publish|merge|copy|build|write|setup|skip|list|print|watch)(?![a-z]))(?!\w*(?:Classes|Jar|Resources|Fixtures|Fix|Baseline|Watch|Compile)(?![a-z]))(?:(?:test|lint)(?![a-z])\w*|\w*(?:Tests?|Check))$/
// A script named for a check: test_api.py, run_checks.sh, verify.sh; `checkout.sh`, `verify-token.js` and `lint_fix.py` are not.
const SCRIPT = /^(?:\S*\/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate|runtests)\.(?:py|[cm]?[jt]s|rb|sh|ps1|cmd|bat)$/
const BARE_SCRIPT = /^(?!-|\w*=|\/(?:usr\/(?:local\/)?)?bin\/test$)\S*\/(?:tests?|lint|check|run[_-]?tests)$/
const MODULE_FILE = /(?:^|\/)node_modules\/([\w.-]+)\/bin\/\1\.[cm]?js$/
const LINE = /^(?:\/[ckr]|-c|-command)$/i // the flag before a whole command line
const POWERSHELL = /^(?:-(?:no\w+|sta|mta|login|(?:ex\w*|ep|w|windowstyle|wd|workingdirectory) \S+) )*(-(?:c|command|f|file)) ([^]+)$/i
const PYTHON = /^(?:py|python[\d.]*|\$\{?\w+\}?)$/ // a variable too, which can hold the interpreter
const ASSIGN = /^[A-Za-z_]\w*\+?=/
// Flags that list, print or set up instead of running.
const PRINTS = /^(?:-h|-list|-help|--(?:version|help|collect-?only|co|no-run|dry-run|just-print|recon|init|install-types|setup-(?:only|plan)|fixtures|markers|clear-?[cC]ache|list(?!-different$)[\w-]*|list[A-Z]\w*|show-?(?:only|[cC]onfig|settings|files)|print-(?:config|labels)|env-info|long-help|help-msg|generate-[\w-]+|auto-gen-config|summary|graph))(?:=|$)/
const PRINTS_FOR = new Map([['tox', /^-[vqr]*[la]\w*$|^--notest$/], ['nox', /^-[vrR]*l/], ['ctest', /^-V*N/], ['go', /^--?[nc]$/], ['jest', /^-v$/], ['eslint', /^-v$/], ['pytest', /^-V$/], ['py.test', /^-V$/],
  ['task', /^-[a-zA-Z]*[nlaih]|^--(?:status|json)$/], ['rake', /^-[nPTWD]$|^--(?:prereqs|tasks|where|describe)$/], ['just', /^-[nls]$|^--(?:show|evaluate|dump|variables)$/],
  ['ninja', /^-[nt]$/], ['make', /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/], ['gmake', /^-[^-CfIoWjl]*[nqtv]|^--(?:question|touch)$/], ['mvn', /^-D(?:skipTests|maven\.test\.skip)(?:=true)?$|^test-compile$/],
  ['mvnw', /^-D(?:skipTests|maven\.test\.skip)(?:=true)?$|^test-compile$/], ['gradle', /^-m$/], ['gradlew', /^-m$/], ['cargo', /^(?:archive|show-config|list)$/], ['mage', /^-(?:l|clean)$/], ['composer', /^-l$/]])
// Python given on the command line checks when it asserts or runs a test tool, and has nothing in it that can write.
const CODE_CHECKS = /(?:^|[\n;:])\s*assert\b|\b(?:unittest\.(?:main|TextTestRunner)|pytest\.main|doctest\.testmod)\b/
const CODE_WRITES = /\b(?:write\w*|open|dump|save\w*|remove|unlink|rename|replace|mkdir|makedirs|rmtree|copy\w*|move|touch|system|popen|run|call|check_call|check_output|exec\w*|eval|spawn\w*|to_\w+|setattr|getattr|__\w+__|subprocess|shutil|sqlite3|socket|requests|urllib|importlib|ctypes|venv|mailbox|tempfile|fileinput|asyncio|runpy|ensurepip|timeit|logging|zipapp|py_compile|compileall|zipfile|tarfile|gzip|bz2|lzma|cProfile|distutils|tkinter|readline|tofile|memmap|imwrite|mknod|l?chown|chmod)\b/i

/** One simple command: its words with quotes gone, and the heredoc it reads. */
type Command = { words: string[]; input?: string; piped: boolean }

/** The simple commands of a line, those inside `$(...)` and `(...)` too, or null when a quote or a bracket never closes. */
function commandsOf(text: string, posix: boolean): Command[] | null {
  const found: Command[] = []
  const outer: { command: Command; word: string | null; quoted: boolean; joined: boolean }[] = []
  let [command, word, quoted, drop]: [Command, string | null, boolean, boolean] = [{ words: [], piped: false }, null, false, false]
  let heredocs: { command: Command; tag: string; tabs: boolean }[] = []
  const endWord = (): void => {
    if (word !== null && !drop) command.words.push(word)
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
  for (let i = 0; i < text.length; i++) {
    const [c, next] = [text[i]!, text[i + 1]]
    if (c === escape && next !== undefined) {
      i++
      if (next !== '\n') word = (word ?? '') + (quoted && posix && !'$`"\\'.includes(next) ? c + next : next)
    } else if (/^\$?\(\(/.test(text.slice(i, i + 3)) && text.includes('))', i)) [word, i] = [`${word ?? ''}0`, text.indexOf('))', i) + 1] // arithmetic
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
        const lines = text.slice(i + 1).split('\n')
        const end = lines.findIndex(line => (tabs ? line.replace(/^\t+/, '') : line) === tag)
        if (end < 0) return null
        reader.input = lines.slice(0, end).join('\n')
        i += lines.slice(0, end + 1).join('\n').length + 1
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
    || PYTHON.test(name) || FORMATTERS.test(name) || /^(?:node|ruby|php|coverage|docker(?:-compose)?|podman|kubectl|uv|poetry|bundle|cmd|pwsh|powershell)$/.test(name)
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
export type Where = { cwd: string; root: string; home?: string; changed?: ReadonlySet<string> }

function resolve(path: string, { cwd, home }: Where): string {
  const full = path.startsWith('~') ? `${home ?? '~'}/${path.slice(1)}` : /^(?:\/|[A-Za-z]:)/.test(path) ? path : `${cwd}/${path}`
  const parts: string[] = []
  for (const part of full.split('/')) if (part === '..') parts.pop(); else if (part && part !== '.') parts.push(part)
  return `${full.startsWith('/') ? '/' : ''}${parts.join('/')}`
}
const isInside = (path: string, where: Where | null): boolean =>
  !where || /^\$/.test(path) || `${resolve(path, where)}/`.startsWith(`${where.root.replace(/\/$/, '')}/`)

const isChanged = (path: string, where: Where | null): boolean => !!where?.changed?.has(resolve(path, where))

const codeChecks = (code: string): boolean => code.length < 32_000 && CODE_CHECKS.test(code) && !CODE_WRITES.test(code)

function scriptChecks([script, ...args]: readonly string[], where: Where | null): boolean {
  if (!script || prints(args)) return false
  // A shell script given a test file runs it: `bash run.sh tests/test_a.py::test_b`.
  return isChanged(script, where) || isInside(script, where) && (SCRIPT.test(script) || BARE_SCRIPT.test(script) || (script.endsWith('.sh') && args.some(arg => SCRIPT.test(arg.split(/[:[]/)[0]!))))
}

/** Whether a package manager's arguments run a check: `npm run lint`, `yarn workspace web test`, `pnpm exec vitest`. */
function packageChecks(name: string, args: readonly string[], where: Where | null, deep: number): boolean {
  const valued = name === 'pnpm' ? new Set([...VALUED].filter(flag => flag !== '-w' && flag !== '-r')) : VALUED
  let rest = afterFlags(args, valued)
  if (name === 'yarn' && rest[0] === 'workspace') rest = rest.slice(2)
  if (name === 'yarn' && rest[0] === 'workspaces') rest = rest.slice(rest[1] === 'foreach' ? 2 : 1)
  const verb = rest[0] ?? ''
  if (/^(?:run|run-script|exec|x|dlx)$/.test(verb)) rest = afterFlags(rest.slice(1), valued)
  const named = verb !== rest[0]
  if (name === 'npm' && !named) return /^(?:t|tst|test)$/.test(verb) && !prints(rest.slice(1))
  if (isTask(rest[0]) || rest[0] === 't') return !prints(rest.slice(1))
  return named || name !== 'npm' ? isTool(rest[0] ?? '') && runs({ words: [...rest], piped: false }, where, deep) : false
}

function runs(command: Command, where: Where | null, deep: number): boolean {
  const { rest, task } = unwrapped(command.words)
  const [word = '', ...args] = rest
  const [name, second = ''] = [base(word), args[0] ?? '']
  const again = (more: readonly string[]): boolean => runs({ ...command, words: [...more] }, where, deep)
  if (!word) return false
  if (task && isTask(word)) return !prints(args)
  if (name === 'nix-shell') return args.some((arg, n) => /^--(?:run|command)$/.test(arg) && runsCheck(args[n + 1] ?? '', where, true, deep + 1))
  if (SHELLS.has(name)) {
    const code = args.findIndex(arg => /^-\w*c\w*$/.test(arg))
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
    if (/^-\w*m$/.test(flag)) return isTool(what) && again(given.slice(at + 1))
    return flag === '-' ? !command.piped && codeChecks(command.input ?? '') : again(given.slice(at)) && (isKnown(flag) || isChanged(flag, where))
  }
  if (name === 'node' || name === 'ruby' || name === 'php') {
    if (name === 'node' && args.includes('--test')) return !prints(args)
    if (args.some(arg => /^(?:-[wvdlpa]*c|--check|-\w*e|-r|--eval|--print|-p)$/.test(arg) && !(name === 'node' && arg === '-r'))) return false
    const [file = '', ...rest] = afterFlags(args)
    return again([MODULE_FILE.exec(file)?.[1] ?? file, ...rest])
  }
  if (RUNS_FILES.has(name) && isChanged(afterFlags(args[0] === 'run' ? args.slice(1) : args)[0] ?? '', where)) return !prints(args)
  if (PACKAGES.has(name)) return packageChecks(name, args, where, deep)
  if (FORMATTERS.test(name) || FORMATTERS.test(`${name} ${second}`)) return !prints(args) && args.some(arg => FORMAT_CHECKS.has(arg))
  if (prints(args, name)) return false
  const first = afterFlags(args)[0] ?? ''
  if (RUNNERS.has(name.toLowerCase())) return !NOT_CHECKS.get(name)?.has(first)
  if (SUBCOMMANDS.has(name)) return SUBCOMMANDS.get(name)!.has(first)
  if (name === 'composer') {
    const named = /^run(?:-script)?$/.test(first) ? afterFlags(args.slice(args.indexOf(first) + 1))[0] : first === 'validate' ? '' : first
    return TASK.test(named ?? '')
  }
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
export function runsCheck(line: string, where: Where | null = null, posix = true, deep = 0): boolean {
  let at = where
  const commands = (deep > 3 ? null : commandsOf(line, posix)) ?? []
  for (const [n, command] of commands.entries()) {
    const before = commands[n - 1]
    const fed = command.piped && before?.input !== undefined && before.words.join(' ') === 'cat' // `cat <<EOF | python3`
    if (runs(fed ? { ...command, input: before.input, piped: false } : command, at, deep)) return true
    const { rest } = unwrapped(command.words)
    if (at && /^(?:cd|pushd|chdir|Set-Location|sl|Push-Location)$/i.test(rest[0] ?? '')) at = { ...at, cwd: resolve(afterFlags(rest.slice(1))[0] ?? '~', at) }
  }
  return false
}

// A tool, script or task that wasn't there, a line the shell refused, or a run that found no tests.
const NOT_STARTED = [
  /^(?:.{0,200}: )?command not found(?:: \S+)?$/m, /^\S*python\S*: No module named \S+$/m, /^\S*sh: .{0,200}(?:syntax error|No such file or directory|Permission denied)/m,
  /^zsh: parse error/m, /is not recognized as (?:an internal or external command|the name of a cmdlet)/, /^npm (?:error|ERR!) Missing script/m, /^(?:g?make|just)\S*: \*\*\* No rule to make target/m,
  /^=* ?no tests ran\b/m, /^Ran 0 tests\b/m,
]
/** Whether a check's output says that nothing was checked. */
export const neverRan = (text: string): boolean => NOT_STARTED.some(line => line.test(text.length > 40_000 ? `${text.slice(0, 20_000)}\n${text.slice(-20_000)}` : text))
