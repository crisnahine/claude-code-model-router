// Which shell commands count as a check of the work, and which only look like one.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SLOWDOWN } from './load.ts'

const { backgroundOf, hasPassed, isOpen, neverRan, runsCheck } = await import('../../plugins/model-router/hooks/core/checks.ts')

const WHERE = { cwd: '/w', root: '/w', home: '/home/me', changed: new Set<string>() }
const isCheck = (line: string, where: Partial<typeof WHERE> = {}, isPosix = true): boolean => runsCheck(line, { ...WHERE, ...where }, isPosix)

const CHECKS = [
  'npm run ci', 'make ci', 'just ci', './scripts/ci.sh', 'bash tests/run.sh', './test/run', 'npx tsx --test src/x.test.ts', 'forge test', 'npx hardhat test', 'wasm-pack test --node',
  'py -m pytest', 'py -3.12 -m pytest', 'python.exe -m pytest', '.venv/Scripts/python.exe -m pytest', 'pytest.exe', 'ruff.exe check .', 'cd api && pytest',
  'CI=1 npm test', 'sudo -E make check', 'timeout 600 pytest -x', 'docker compose run --rm web pytest', 'docker exec -it app rspec',
  "bash -lc \"cd api && pytest\"", 'if pytest -q; then echo ok; fi', 'coverage run -m pytest', 'conda run -n dev pytest', 'poetry run pytest',
  'rm -f x && pytest', 'gem install rubocop && rubocop', 'pytest --cov', 'jest --coverage', 'pytest --color=yes', "# don't skip this\npytest -q",
  'pytest -q > out.txt 2>&1', 'rvm 3.4.11 do bundle exec rspec', 'node --experimental-strip-types --test', 'bash scripts/run.sh tests/test_api.py',
  './scripts/with-env.sh spec/models/user_spec.rb:12', 'sh run_checks.sh', 'sh run_checks.sh 2>&1 | tail -3; echo exit=$?', './run-checks.sh',
  'sh tools/check.sh', './run_checks.ps1', './scripts/test.ps1 -Verbose', './run_tests.cmd', 'tools/lint.bat', 'Invoke-Pester', 'invoke-pester -Path tests',
  'Invoke-Pester -Path tests -Output Detailed', 'bash scripts/lint.sh', 'sh tests/mod/typecheck.sh', 'python3 tools/validate.py', 'sh verify.sh',
  'bash run_lint.sh', 'python3 lint_fixtures.py', 'ruby script/run_specs.rb', 'tsc --build', 'npm run test:unit', 'npm run typecheck:build', 'make test-report-parser',
  'yarn workspace web test', 'npx turbo run test', 'nx test web',
  'lerna run test', 'make -C sub test', 'pnpm --filter web test', 'npx playwright test', './gradlew :app:test', './gradlew app:test',
  './gradlew :core:check', 'gradle :lib:lint', './gradlew :app:build', 'npx nx run web:test', 'command pytest -q', 'exec pytest', 'xvfb-run -a npm test',
  'cross-env CI=1 jest', 'watch -n 5 pytest', 'direnv exec . pytest', 'elixir -S mix test', 'nix develop -c pytest', "nix-shell --run 'pytest -q'",
  'caffeinate -i pytest', 'flock /tmp/l pytest', 'op run -- pytest', 'doppler run -- pytest', 'aws-vault exec dev -- pytest', 'dotenv -e .env.test -- jest',
  "bash <<'EOF'\npytest -q\nEOF", 'docker exec -i app bash -s <<EOF\nrspec\nEOF', 'cat <<EOF | bash\npytest\nEOF', 'pytest -q <<< y',
  'grep x <<< bar\npytest -q', 'cat > f <<-EOF\n\tpytest\n\tEOF\npytest -q', 'echo $((1<<3))\npytest -q', "git commit -m 'parse <<EOF blocks'\npytest -q",
  "git commit -m \"a\n<<EOF\nb\"\npytest -q", 'shellcheck scripts/*.sh', 'bats tests/', 'phpstan analyse src', 'vendor/bin/psalm', 'phpcs src',
  './vendor/bin/pest', 'hatch test', 'basedpyright', 'bandit -r src', 'ty check', 'pyre check', 'behave', 'biome check .', 'biome ci', 'npx biome lint src',
  'oxlint', "stylelint '**/*.css'", 'vue-tsc --noEmit', 'svelte-check', 'ava', 'jasmine', 'staticcheck ./...', 'gotestsum -- ./...', 'ginkgo -r',
  'govulncheck ./...', 'standardrb', 'srb tc', 'brakeman', 'bundle exec cucumber', 'ktlint', './gradlew detekt', 'detekt', 'clang-tidy src/main.cpp',
  'cppcheck src', 'xcodebuild test -scheme App', "xcodebuild -scheme App -destination 'platform=iOS Simulator' test", 'xcodebuild analyze -scheme App',
  'swiftlint', 'stack test', 'cabal test', 'hlint src', 'terraform validate', 'tflint', 'hadolint Dockerfile', 'actionlint', 'yamllint .',
  "markdownlint '**/*.md'", 'pre-commit run --all-files', 'uvx pre-commit run', 'meson test -C build', 'ninja -C build test', 'mix credo --strict',
  'mix dialyzer', 'npm run validate', 'npm run -w web test', 'npm run --silent test', 'pnpm run -r test', 'pnpm run --filter web test',
  'npm exec -- vitest', 'npm exec -- tsc --noEmit', 'yarn run -s test', 'npm run -- test', 'yarn run -- test', 'npm exec --yes vitest',
  'npm run --loglevel silent test', 'npm run --workspace=web test', 'npm --prefix web test', 'pnpm -C web test', 'pnpm --dir web test', 'pnpm -w test',
  'yarn --cwd web test', 'yarn dlx -p typescript tsc', 'bun run --cwd web test', 'npx vitest', 'npx --yes vitest run', 'npx -y vitest',
  'npx -p typescript tsc --noEmit', 'npx --package=typescript tsc', 'npx -w web vitest', 'npx --no-install -- jest', 'bunx tsc', 'bunx --bun vitest',
  'bunx -p typescript tsc', 'pnpx vitest', 'pnpx --yes vitest', 'pnpm dlx --package typescript tsc', 'pnpm dlx -y vitest', 'yarn dlx -q vitest',
  'bun x --bun vitest', 'npm.cmd test', 'npx.cmd vitest', './gradlew.bat test', './mvnw.cmd -q test', 'cmd /c npm test', 'cmd.exe /C npm test',
  "cmd /c \"cd api && npm test\"", "cmd /c \"npm test\"", "cmd /c \"echo a & pytest\"", 'powershell -Command pytest', "pwsh -c 'pytest -q'",
  "pwsh -NoProfile -ExecutionPolicy Bypass -Command \"pytest -q\"", 'powershell.exe -command pytest -q', 'pwsh -ep Bypass -c pytest',
  'pwsh -wd /tmp -nop -c pytest', 'grep -rn -- pytest .',
  "python3 -c \"\nfrom stats import median\nassert median([3]) == 3\nassert median([3,1,2]) == 2\nassert median([4,1,3,2]) == 2.5\nassert median([1,2]) == 1.5\nassert median([10,20,30,40,50,60]) == 35\nprint('ok')\"",
  "python3 -I -c \"\nimport sys; sys.path.insert(0, '.')\nfrom stats import median\nassert median([3]) == 3\nassert median([3, 1, 2]) == 2\nassert median([4, 1, 3, 2]) == 2.5\nassert median([1, 2]) == 1.5\nassert median([5, 1, 9, 7, 3]) == 5\nprint('ok')\n\"",
  "python3 -c \"\nfrom money import allocate\nassert allocate(100,[1,1,1])==[34,33,33]\nassert allocate(-100,[1,1,1])==[-34,-33,-33]\nassert allocate(5,[3,0,2])==[3,0,2]\nassert allocate(10,[2,1])==[7,3]\nimport random\nfor _ in range(20000):\n    ws=[random.randint(0,9) for _ in range(random.randint(1,6))]\n    if sum(ws)==0: continue\n    t=random.randint(-10**6,10**6)\n    assert sum(allocate(t,ws))==t\nfor bad in ([],[1,-1],[0,0],[1.5],[True], (1,2)):\n    try: allocate(10,bad); raise SystemExit(f'no error for {bad}')\n    except ValueError: pass\nprint('ok')\n\"",
  "python3 -c \"\nfrom durations import parse_duration as p\nfor t,e in [('1h30m',5400),('1d',86400),('2d3h4m5s',183845),('0s',0),('45s',45),('007m',420)]:\n    assert p(t)==e,(t,p(t))\nfor t in ['','1','h','1m1h','1h1h','1h 30m',' 1h','-1h','+1h','1.5h','1h\\n','1H','١h','1x','1hh']:\n    try: p(t); print('NO ERROR', repr(t))\n    except ValueError: pass\nprint('ok')\"",
  "PYTHONPATH=. python3 -c '\nimport random\nfrom money import allocate\nassert allocate(100,[1,1,1])==[34,33,33]\nassert allocate(-100,[1,1,1])==[-34,-33,-33]\nassert allocate(5,[3,0,2])==[3,0,2]\nassert allocate(10,[2,1])==[7,3]\nassert allocate(0,[1,2])==[0,0]\nfor _ in range(20000):\n    w=[random.randint(0,9) for _ in range(random.randint(1,6))]\n    if sum(w)==0: continue\n    t=random.randint(-10**6,10**6)\n    assert sum(allocate(t,w))==t\nassert sum(allocate(10**20+1,[1,1,1]))==10**20+1\nfor bad in ([],[0,0],[-1,2],[1.5,1],(1,2),[True,1]):\n    try: allocate(10,bad); print(\"no error\",bad)\n    except ValueError: pass\nfrom invoice import per_person\nprint(per_person(100,{\"a\":1,\"b\":1,\"c\":1}))\nprint(\"ok\")'",
  "python3 -I -c '\nimport sys; sys.path.insert(0,\".\")\nfrom durations import parse_duration as p\nok={\"1h30m\":5400,\"1d\":86400,\"0s\":0,\"2d3h4m5s\":183845,\"45s\":45,\"10m\":600}\nfor k,v in ok.items(): assert p(k)==v,(k,p(k))\nfor bad in [\"\",\"h\",\"1\",\"1h1h\",\"1m1h\",\"1h 30m\",\"-1h\",\"+1h\",\"1.5h\",\"1H\",\"1h\\n\",\" 1h\",\"١h\",\"1w\",\"1hm\",None]:\n    try: p(bad); print(\"FAIL\",repr(bad))\n    except ValueError: pass\nprint(\"ok\")'",
  'cargo +nightly test', 'task test -- -run TestX', 'python3 -W error::DeprecationWarning -m unittest test_a', '/usr/bin/time -p timeout 115 python3 -m unittest',
  'bun run ci', 'pnpm run ci', 'yarn ci', 'mvn test -DskipTests=false', 'hatch run test:pytest', 'cat <<EOF | python3\nassert 1\nEOF',
  'composer test', 'composer ci', 'composer run test', 'composer run-script lint -- --level=8', 'composer run validate', 'composer -d web test', 'composer exec phpunit',
  'yarn workspaces foreach run test', 'yarn workspaces foreach -Apt run test', "yarn workspaces foreach --all -p --include '@x/*' run test", 'yarn workspaces foreach -A exec vitest', 'yarn workspaces run lint', 'nx run-many -t lint,test', "sbt 'testOnly a.B'",
]
const NOT_CHECKS = [
  'npm run check:format', 'npm run check-format', 'make check-format', 'npm run check:formatting', 'npm run check:prettier', 'npm run check:fmt', 'make check-fmt', 'just check-fmt', 'forge build', 'npx hardhat compile', 'wasm-pack build', 'npx tsx src/a.ts', 'bash scripts/run.sh', 'npm run cicd', 'bun ci', 'pnpm ci', 'bun ci && bun run build',
  // How code is laid out says nothing of whether it works.
  'cargo fmt --check', 'rustfmt --check src/main.rs', 'terraform fmt -check', 'dotnet format --verify-no-changes', 'isort --check-only .', 'ruff format --check', 'black --check .', 'npx prettier --check .',
  'tsc --build --clean', 'npm run test:clear', 'npm run test:db:migrate', 'make test-image', 'make test-up',
  "git commit -m \"$(cat <<'EOF'\nAdd parser tests\n\npytest now covers the empty-input case.\nEOF\n)\"",
  "gh pr create --title 'Fix parser' --body \"$(cat <<'EOF'\n## Summary\n- fix the start index\n\n## Test plan\n- [ ] npm test\nEOF\n)\"",
  "cat > Makefile <<'EOF'\ntest:\n\tpytest -q\nEOF", 'cat > f <<-EOF\n\tpytest\n\tEOF', "git commit -m \"fix; pytest passes\"",
  "echo \"run pytest && npm test\"", "sh -c 'echo pytest'", '# pytest -q', "git commit -m \"$(cat <<EOF\npytest passes\nEOF)\"",
  "nix-shell --run 'echo pytest'", 'op run -- echo pytest', 'git checkout -- tests/test_api.py', 'command -v pytest', 'python.exe -m pip install pytest',
  'py -m pip install pytest', 'ruff.exe format .', 'py script.py', 'python -m pip install pytest', 'python3 -m pip install -U mypy ruff',
  '/usr/bin/python3.12 -m pip install pytest', 'poetry add --group dev pytest', 'pipenv install pytest', 'conda install pytest', 'gem install rubocop',
  'rustup component add clippy', 'man pytest', 'rm -rf node_modules/.cache/jest', 'docker exec -it app pip install pytest', 'yarn workspace web add jest',
  'npx playwright install', "ruby -i -pe 'sub(1)' spec/a_spec.rb", 'bash gen.sh > tests/test_x.py', 'bash install.sh pytest', 'sh checkout.sh',
  'bash testimonials.sh', 'python3 linter_config.py', 'sh validated_users.sh', 'sh run_checks.sh --help', './checkout.ps1', './deploy.cmd',
  './lint_fix.bat', 'Get-Help Invoke-Pester', 'Install-Module Pester', 'node verify-token.js', 'python3 scripts/validate_input.py', 'sh verify-deploy.sh',
  'python3 lint_fix.py', 'sh lint-fix.sh', 'pytest --version', 'pytest --co -q', 'pytest --help', 'jest --listTests', 'mypy --version',
  'npx playwright test --list', 'cargo test -- --list', 'pytest --fixtures', 'pytest --markers', 'jest --showConfig', 'make -n test', 'make --dry-run test',
  'tsc --init', 'eslint --init', 'mypy --install-types', 'rubocop --auto-gen-config', 'rspec --dry-run', 'black -l 100 .', 'cargo fmt', 'ruff format .',
  'biome format --write .', 'pre-commit install', 'pre-commit autoupdate', 'xcodebuild build -scheme App', 'xcodebuild -scheme App build-for-testing',
  'hatch build', 'stack build', 'cabal build', 'terraform plan', 'terraform apply', 'ninja -C build', 'srb init', 'phpstan --version', 'npm ci',
  'go build ./...', 'cargo build --release', 'npm run -w web build', 'npm run --silent build', 'npm.cmd install jest', './mvnw.cmd -q package',
  'npm run -w test build', 'pnpm run --filter tests build', 'npm run --prefix test build', 'pnpm --filter test build', 'pnpm -C test build',
  'yarn run --silent echo jest', 'npm run --silent echo pytest', 'npm exec --yes echo vitest', 'cmd /c echo pytest',
  'powershell -Command Write-Host pytest', "pwsh -c 'echo pytest'", 'pwsh -NoProfile -ExecutionPolicy Bypass -File deploy.ps1',
  'pwsh -File x.ps1 -c pytest', 'powershell -File build.ps1 -Command pytest', 'pwsh x.ps1 -c pytest', 'pwsh -EncodedCommand abc -c pytest',
  'pwsh -ec abc -c pytest', 'pwsh -e abc -c pytest', 'pwsh -h -c pytest', "cmd /c echo \"a & pytest\"", "cmd /c echo 'a & pytest'", 'npx --yes echo vitest',
  'npx -y echo vitest', 'npx --no-install echo vitest', 'npx -q echo vitest', 'npx -y -- echo vitest', 'bunx --bun echo vitest',
  'bunx --silent echo vitest', 'pnpx --yes echo vitest', 'pnpm dlx --yes echo vitest', 'pnpm dlx -y echo vitest', 'yarn dlx -q echo vitest',
  'bun x --bun echo vitest', '$(which pytest) -q',
  'npm unit', 'just deploy e2e', 'hatch run test:pip install x', 'node build.js node_modules/jest/bin/jest.js', 'dirs=(src/test src/lint); echo $dirs',
  'pwsh -File test-setup.sh', 'docker compose --dry-run run api pytest', './gradlew preDebugAndroidTest', "pytest 'x", '(pytest', 'pytest <<EOF\nx',
  'cat > notes.md <<$\'EOF\'\nhi\nEOF\npytest -q',
  'composer install', 'composer validate', 'composer check-platform-reqs', 'composer run -l', 'composer require --dev phpunit/phpunit', 'yarn workspaces foreach -A run build', 'yarn workspaces foreach --dry-run -A run test', 'nx run-many -t build',
]

test('a check tool, task or script counts, past its wrappers', () => {
  for (const command of CHECKS) assert.equal(isCheck(command), true, command)
})

test('a command that only names a check, sets one up or lists its tests does not', () => {
  for (const command of NOT_CHECKS) assert.equal(isCheck(command), false, command)
})

test('a check script counts only inside the project, wherever a cd before it leads', () => {
  const where = { cwd: '/work/app', root: '/work' }
  for (const [command, counts] of [['sh run_checks.sh', true], ['sh ../run_checks.sh', true], ['sh ../../run_checks.sh', false], ['python3 /tmp/verify.py', false],
    ['cd /tmp && python3 verify.py', false], ['cd /tmp && python3 /work/app/verify.py', true], ['cd /tmp; cd /work && sh run_checks.sh', true], ['cd && sh run_checks.sh', false],
    ['cd ~/x && sh run_checks.sh', false], ['/tmp/bin/pytest -q', true], ['cd /tmp && pytest /work', true], ['/workshop/run_checks.sh', false], ['$DIR/run_checks.sh', true]] as const) {
    assert.equal(isCheck(command, where), counts, command)
  }
})

test('running the very program that was changed checks it, and running or reading another does not', () => {
  const where = { cwd: '/work/app', root: '/work', changed: new Set(['/work/app/z.py', '/work/tool.ts', '/work/app/go.sh']) }
  for (const [command, counts] of [['python3 z.py', true], ['python3 -I /work/app/z.py 3', true], ['cd .. && python3 app/z.py', true], ['uv run python z.py', true], ['timeout 9 python3 z.py | head', true],
    ['./go.sh', true], ['bash go.sh all', true], ['node ../tool.ts', true], ['npx tsx ../tool.ts', true], ['deno run -A ../tool.ts', true], ['bun ../tool.ts', true],
    ['python3 z.py --help', false], ['python3 other.py', false], ['cat z.py', false], ['wc -l z.py', false], ['python3 -m py_compile z.py', false], ['bash -n go.sh', false],
    ['bun build ../tool.ts', false], ['git add z.py', false], ['node --check ../tool.ts', false], ['echo python3 z.py', false]] as const) {
    assert.equal(isCheck(command, where), counts, command)
  }
  assert.equal(isCheck('python3 z.py', { ...where, changed: new Set() }), false)
  // A package is run by its folder's name.
  const inside = { ...where, changed: new Set(['/work/app/pkg/core.py', '/work/app/cmd/x/main.go', '/work/app/one.py']) }
  for (const [command, counts] of [['python3 -m pkg 2 3', true], ['python3 -m one', true], ['go run ./cmd/x', true], ['go run . 3', true], ['cargo run -- 3', true], ['python3 -m other', false],
    ['python3 -m pip install x', false], ['python3 -m pkg --help', false], ['go run ./cmd/y', false], ['go build ./cmd/x', false], ['cd /tmp && go run .', false]] as const) {
    assert.equal(isCheck(command, inside), counts, command)
  }
})

test('PowerShell reads a backslash as part of a path', () => {
  assert.equal(isCheck('.\\gradlew.bat test', {}, false), true)
  assert.equal(isCheck('& ./run_tests.ps1', {}, false), true)
  assert.equal(isCheck('Set-Location web; npm test', {}, false), true)
  assert.equal(isCheck('Write-Output "npm test"', {}, false), false)
})

test('Python on the command line counts when it asserts and has nothing that can write', () => {
  for (const [code, counts] of [['assert f(1) == 2', true], ['import app\nassert app.total([1]) == 1', true], ['print(1)', false], ['assert 1\nopen("a", "w")', false],
    ['import subprocess\nassert 1', false], ['s = "assert this"', false], ['import unittest\nunittest.main()', true], ['import pathlib\npathlib.Path("a").write_text("b")\nassert 1', false]] as const) {
    assert.equal(isCheck(`python3 - <<'EOF'\n${code}\nEOF`), counts, code)
  }
})

test('a check that was refused, never started or found no tests did not run', () => {
  for (const text of ['zsh: command not found: pytest', 'bash: line 1: pytest: command not found', '/usr/bin/python3: No module named pytest', "sh: -c: line 0: syntax error near unexpected token `)'",
    'zsh: parse error near `|\'', 'npm error Missing script: "test"', "make: *** No rule to make target 'test'.  Stop.", "'pytest' is not recognized as an internal or external command",
    'sh: run_checks.sh: No such file or directory', 'no tests ran in 0.01s', 'Ran 0 tests in 0.000s',
    // Claude Code's own refusals.
    "Permission to use Bash has been denied because Claude Code is running in don't ask mode", 'Permission to use Bash with command npm test has been denied.', 'This command requires approval',
    'Permission for this action was denied by the Claude Code auto mode classifier. Reason: 3 tests', "The user doesn't want to proceed with this tool use. The tool use was rejected", 'PreToolUse:Bash hook error: [x.sh]: no',
    // The shell's.
    'Exit code 1\n(eval):cd:1: no such file or directory: nope', 'bash: line 0: cd: nope: No such file or directory', "dash: 1: cd: can't cd to nope", 'zsh:1: no such file or directory: ./run_checks.sh',
    "zsh: can't open input file: run_checks.sh", 'dash: 1: ./run_checks.sh: not found', '(eval):1: permission denied: ./run_checks.sh', '(eval):1: parse error near `|\'',
    "/usr/bin/python3: can't open file '/x/run_tests.py': [Errno 2] No such file or directory", 'Command not found: pytest',
    // A script or a task that isn't there.
    '> x@1.0.0 test\n> echo "Error: no test specified" && exit 1\n\nError: no test specified', 'error Command "test" not found.', 'Usage Error: Couldn\'t find a script named "test".',
    'Error: ERR_PNPM_NO_SCRIPT\n\n  × Missing script: test', 'error: Script not found "test"', 'error: Failed to spawn: `pytest`\n  Caused by: No such file or directory (os error 2)', 'npm error 404 Not Found - GET x',
    'error: no such command: `nextest`', 'Task not found: test', "make: Nothing to be done for `test'.", "make[1]: Nothing to be done for 'lint'.\nmake: 'test' is up to date.\n",
    // No tests.
    'No tests found, exiting with code 1', 'No test files found, exiting with code 1', '?   \texample.com/x\t[no test files]', 'ok  \texample.com/x\t0.095s [no tests to run]',
    '\nrunning 0 tests\n\ntest result: ok. 0 passed; 0 failed; 0 ignored', 'No tests were found!!!', '\u001B[0m\u001B[1m\u001B[31merror\u001B[0m: No test modules found', 'Error: No tests found',
    '# tests 0\n# suites 0\n# pass 0\n# fail 0', '\u2139 tests 0\n\u2139 pass 0', '\n\n  0 passing (1ms)\n', 'No examples found.\n\n0 examples, 0 failures', 'No tests executed!', "Could not find 'nothing.js'", "ESLint: 9.39.5\n\nESLint couldn't find an eslint.config.(js|mjs|cjs) file.", '[INFO] No tests to run.',
    'No test is available in /a/x.dll. Make sure that', 'Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.000) seconds']) {
    assert.equal(neverRan(text), true, text)
  }
  for (const text of ['E   ModuleNotFoundError: No module named app\n1 failed in 0.2s', 'FAILED (failures=1)', '3 passed', '', '?   \tx\t[no test files]\nok  \tx/b\t0.317s', '?   \tx\t[no test files]\n--- FAIL: TestA (0.00s)',
    'running 12 tests\n\ntest result: ok. 12 passed\n\nrunning 0 tests', "make[1]: Nothing to be done for 'all'.\nAll good", '(eval):source:1: no such file or directory: .venv/bin/activate\n4 passed in 0.1s',
    '# tests 0\n# tests 4\n# pass 4', '[INFO] No tests to run.\n[INFO] Tests run: 5, Failures: 0', 'No test is available in /a/x.dll.\nPassed!  - Failed:     0, Passed:     5', 'Executed 0 tests, with 0 failures\nExecuted 3 tests, with 0 failures']) {
    assert.equal(neverRan(text), false, text)
  }
})

/** What a run that failed ends with. These come from the tools themselves, */
const FAILS = ['1 failed, 2 passed in 0.2s', '==== 1 failed, 1 xfailed, 1 error in 0.20s ====', '1 passed, 1 skipped, 1 deselected, 1 xfailed, 1 xpassed, 1 error in 0.2s', 'FAILED test_bad.py::test_bad - assert 1 == 2', 'test_bad.py::test_bad FAILED        [100%]', 'FAILED (failures=1, errors=1)', 'test_b (__main__.T) ... ERROR', 'test_a (__main__.T) ... FAIL', 'test t::a ... FAILED',
  'not ok 1 - f', '# fail 1', '\u2139 fail 2', '\u2716 failing tests:\n\ntest at a.js:1:1', "    code: 'ERR_ASSERTION',\n    actual: 1,\n  }", 'Tests:       1 failed, 1 passed, 2 total\nSnapshots:   0 total\nTime:        3.1 s', 'Test Suites: 1 failed, 1 total', 'Snapshots:   1 failed, 1 total', ' Test Files  1 failed (1)', '      Tests  1 failed | 1 passed (2)', ' FAIL  src/a.test.ts',
  '2 examples, 2 failures', "rspec './spec/bad_spec.rb[1:1]' # x a", '2 runs, 1 assertions, 1 failures, 1 errors, 0 skips', '1 runs, 0 assertions, 0 failures, 1 errors, 0 skips', '1 file inspected, 8 offenses detected, 7 offenses autocorrectable', 'a_test.rb:2:1: C: Style/Documentation: Missing top-level documentation comment for class T.', "crash.rb:1:in '<main>': x (RuntimeError)",
  'test result: FAILED. 1 passed; 1 failed; 0 ignored', 'error: test failed, to rerun pass `--lib`', 'error: could not compile `x` (lib) due to 2 previous errors', 'error[E0308]: mismatched types\n --> src/lib.rs:1:17\n  |', 'error: unused variable: `a`\n --> src/lib.rs:1:21',
  '--- FAIL: TestA (0.0s)', 'FAIL\tx [build failed]', 'vet: ./a.go:2:14: undefined: x', '# x\n./a.go:3:28: fmt.Printf format %d has arg "a" of wrong type string', '\u001B[31mFAILED\u001B[0m | 0 passed | 1 failed (6ms)', '\t Executed 2 tests, with 1 failure (0 unexpected) in 5.2 (5.2) seconds',
  '\u2716 2 problems (1 error, 1 warning)\n  0 errors and 1 warning potentially fixable with the `--fix` option.', "  1:5  error    'a' is assigned a value but never used  no-unused-vars", 'ESLint found too many warnings (maximum: 0).', 'Found 2 errors.', 'Found 2 errors (1 fixed, 1 remaining).',
  'src/a.ts(1,1): error TS2304: Cannot find name', "lint.py:1:1: F401 'os' imported but unused", 'F401 [*] `os` imported but unused\n --> lint.py:1:8', 'In a.sh line 1:\necho $x', '  https://www.shellcheck.net/wiki/SC2148 -- Tips depend on', 'w.yml:6:23: undefined variable "nope" [expression]',
  'A.java:1: error: incompatible types: String cannot be converted to int', 'FAILURE: Build failed with an exception.', 'BUILD FAILED in 24s\n2 actionable tasks: 2 executed', '  ^\n1 error', 'error: Type checking failed.', 'error: Build failed', 'error: Test failed', 'xcodebuild: error: The workspace named "X" does not contain a scheme', 'make: *** [test] Error 1', 'error: Recipe `test` failed on line 2 with exit code 3', '[ELIFECYCLE] Command failed with exit code 1.', 'error Command failed with exit code 1.\ninfo Visit https://yarnpkg.com',
  '    return 1/0\nZeroDivisionError: division by zero', '  File "<string>", line 1, in <module>\nAssertionError', '    at node:internal/main/run_main_module:36:49\n\nNode.js v22.22.3', 'Fatal error: Uncaught RuntimeException: x in a.php:2', 'Parse error: syntax error, unexpected token ";" in a.php on line 1', '#0 {main}\n  thrown in a.php on line 2', 'Exception in thread "main" java.lang.IllegalStateException: x\n\tat A.main(A.java:1)', 'exit status 2',
  "thread 'main' (1) panicked at src/main.rs:1:12:\nx\nnote: run with `RUST_BACKTRACE=1` environment variable to display a backtrace", 'error: Uncaught (in promise) Error: x\n    at file:///c.ts:1:7',
  // and these are typed from memory, for tools that aren't at hand.
  '  1 failing', ' 2 pass\n 1 fail\n 3 expect() calls', '  1 test failed', '50% tests passed, 1 tests failed out of 2', 'The following tests FAILED:\n\t  2 - parse (Failed)\nErrors while running CTest', 'FAILURES!\nTests: 3', 'Tests: 3, Assertions: 3, Failures: 1.', '[ERROR] Tests run: 3, Failures: 0, Errors: 1, Skipped: 0', '[INFO] BUILD FAILURE\n[INFO] Total time:  2 s', '[ERROR] Failed to execute goal org.apache.maven.plugins', '[ERROR] [Help 1] http://cwiki.apache.org', 'Failed!  - Failed:     1, Passed:     2', 'Test summary: total: 3, failed: 1, succeeded: 2', 'Test Run Failed.\nTotal tests: 3',
  'Build FAILED.', 'Build failed with 1 error(s) in 2.0s', 'Found 0 warnings and 1 error.', 'svelte-check found 3 errors and 2 warnings in 2 files', 'A.cs(3,5): error CS0103: x', 'A.fs(1,1): error FS0039: x', 'A.vb(3) : error BC30451: x', '3 issues:\n* ineffassign: 3', '** TEST FAILED **', 'ruff..........Failed\n- hook id: ruff', '  py312: FAIL code 1 (2.10 seconds)\n  evaluation failed :( (2.20 seconds)', ' ERROR  run failed: command  exited (1)', '    \u2716  1 of 1 failed (100%)   00:01', '3 scenarios (1 failed, 2 passed)\n9 steps (2 skipped, 7 passed)', '9 steps (1 failed, 8 passed)', '0 features passed, 1 failed, 0 skipped', ' Errors  1 error', '3 specs, 1 failure', 'TOTAL: 1 FAILED, 2 SUCCESS', 'DONE 3 tests, 1 failure in 0.5s',
  'Found 1 error in 1 file (checked 1 source file)', '1 error, 0 warnings, 0 informations', '     Summary [   0.005s] 3 tests run: 2 passed, 1 failed, 0 skipped', '3 tests completed, 1 failed', '  /x/a.py:1:5 - error: Expression of type',
  ' [ERROR] Found 3 errors      ', 'Tests Passed: 4, Failed: 1, Skipped: 0', '     Passed: 2\n     Failed: 1\n Total time: 1.0 Seconds', 'Passed:   1\nFailed:   1', 'Failed: 1.  Skipped: 0.  Passed: 2.', 'Failed: 3 failure(s), 0 warning(s) on 1 files.', '   a.dll  Total: 3, Errors: 0, Failed: 1, Skipped: 0, Time: 0.1s', 'test cases: 3 | 2 passed | 1 failed', '[doctest] test cases: 1 | 0 passed | 1 failed | 0 skipped',
  'Spec Files:\t 1 passed, 1 failed, 2 total (100% completed) in 00:00:03', 'Summary: 1 error(s)', 'Scanned 3 files, found 2 errors in 1 files (3 ms)', '*** 1 failure is detected in the test module "x"', '2 successes / 1 failure / 0 errors / 0 pending : 0.012 seconds', 'Result (3 files): \n- 1 error\n- 0 warnings', 'ERROR: LoadError: Some tests did not pass: 1 passed, 1 failed, 0 errored, 0 broken.', '1 modules passed unittests, 1 failed', '1 out of 3 tests failed (0.00s)',
  '\u2716  1/2 targets failed, including the following:', ' 1/3 failed (1s)', '[  PASSED  ] 2 tests.\n[  FAILED  ] 1 test, listed below:', ' 1 FAILED TEST', '[info] *** 1 TEST FAILED ***', 'Chrome Headless: Executed 3 of 3 (1 FAILED) (0.1 secs)', '00:02 +3 -1: Some tests failed.', 'TEST RUN FAILED', 't/a.t .. Failed 1/3 subtests\nResult: FAIL', '# failed 1 of 3 tests', '# fail  1', '[ FAIL 1 | WARN 0 | SKIP 0 | PASS 3 ]', 'Ok:   2\nFail: 1', '//a:t    FAILED in 0.1s', 'ninja: build stopped: subcommand failed.',
  'task: Failed to run task "test": exit status 1', 'lerna ERR! npm run test exited 1 in "web"',
  'npm ERR! code ELIFECYCLE', 'npm ERR! Test failed.  See above for more details.', 'npm error Lifecycle script `test` failed with error:', ' ELIFECYCLE  Test failed. See above for more details.', 'error: script "lint" exited with code 1', '    raise Exception("x")\nException: x', 'exit=1', 'EXIT CODE: 2', 'rc=1', 'status=1']
/** What one that passed can print: a test's name or a log line holds any words, and some tools count what they mended. The last says nothing clear. */
const PASSES = ['3 passed', '0 failed, 3 passed', '# fail 0', 'not ok 2 - later # TODO', 'not ok 2 - later # SKIP no network', 'Tests: 2, Failures: 0', 'exit=0', '2 passed, 1 xfailed', 'fail-fast is on', '0 errors, 3 warnings', '10.1 errors a day', '', '1 example, 0 failures', ' Executed 1 test, with 0 failures (0 unexpected)',
  'ok 1 - reports 2 errors when both fields are empty\n# fail 0', '# Subtest: shows error TS2304\nok 1 - shows error TS2304', '  \u2713 1 failed (3 ms)\n  \u2713 shows error TS2304\nTests:       2 passed, 2 total', 'test_a.py::test_shows[error TS2304] PASSED [100%]', 'test returns_2_errors ... ok', 'FAILED to connect, trying again', 'FAIL-FAST is on','  shows 2 errors\n1 example, 0 failures', '1 failed login is logged',
  '# Status: 404\n# pass 2\n# fail 0', 'status: 200\n3 passing (20ms)', 'retry 1: 1 failure, trying again\n4 passed in 0.10s', '2026/12/23 21:37:00 2 errors\nok  \tx\t0.3s', '2 errors\n1 passed', 'Ran 1 test in 0.001s\n\nOK\n  x\nValueError: 2 errors', 'Error: 1 failed\n  shows 2 errors', 'error: 2 errors\ntest result: ok. 3 passed; 0 failed',
  'ok 1 - exits\n# exit code 2\n# pass 1\n# fail 0', "thread 't::panics' (1) panicked at src/lib.rs:2:5:\nboom\ntest result: ok. 3 passed; 0 failed", 'Error: Command failed with exit code 1: x\n3 passing', 'Node.js v22.22.3\n# tests 1',
  'Found 1 error (1 fixed, 0 remaining).', 'fx.rb:3:6: C: [Corrected] Style/StringLiterals: Prefer single-quoted strings\n1 file inspected, 1 offense detected, 1 offense corrected', '\u2716 1 problem (0 errors, 1 warning)\n  0 errors and 1 warning potentially fixable with the `--fix` option.', 'make: [ok] Error 1 (ignored)\nok', 'Found 1 warning.', 'src/app.js:1:1 no-unused-vars',
  ' [OK] No errors', 'Tests Passed: 5, Failed: 0, Skipped: 1', '     Passed: 3\n     Failed: 0', 'test cases: 3 | 3 passed', 'Summary: 0 error(s)', 'Spec Files:\t 2 passed, 2 total', '[ FAIL 0 | WARN 0 | SKIP 0 | PASS 3 ]', '0/3 failed', '00:02 +4: All tests passed!', 'Failed: 3 logins were refused\n4 passed', '[  PASSED  ] 3 tests.', 'Result: PASS', 'Ok:   2\nFail: 0', '//a:t    PASSED in 0.1s']

test('a line that hides its exit code is read by its output, and one in the background is still open', () => {
  for (const line of ['npm test 2>&1 | tail -20', 'npm test; echo exit=$?', 'npm test\necho $?', 'npm test & wait']) {
    for (const text of FAILS) assert.equal(isOpen(line, text), true, `${line}: ${text}`)
    for (const text of PASSES) assert.equal(isOpen(line, text), false, `${line}: ${text}`)
  }
  for (const line of ['npm test', 'npm test 2>&1', 'cd web && npm test && echo done', 'npm test &> out.txt']) for (const text of FAILS) assert.equal(isOpen(line, text), false, `${line}: its exit code says it passed`)
  // The code that the line itself prints is read by the words before it.
  for (const [line, text, open] of [['npm run lint; echo "lint: $?"', 'a.js bad\nlint: 1', true], ['npm run lint; echo "lint: $?"', '# exit code 2\n1 passed\nlint: 0', false], ['npm run lint; echo $?', 'a.js bad\n1', true], ['npm run lint; echo $?', '1\n0', false],
    ['npm test; echo exit=$?', '3 passed\nexit=1', true], ['npm run lint | tail -3; echo "code ${PIPESTATUS[0]}"', 'code 2', true], ['npm run lint | tail -3; echo "code $pipestatus[1]"', 'code 2', true]] as const) assert.equal(isOpen(line, text), open, `${line}: ${text}`)
  for (const [text, id] of [['Command running in background with ID: b0f9. Output is being written to: /t/b0f9.output', 'b0f9'], ['Command was manually backgrounded by user with ID: b1', 'b1'], ['Command was moved to the background (ID: b2)', 'b2'],
    ['1..1\n# fail 0\nCommand did not complete within its 120s timeout and was moved to the background (ID: b3). Output is being written to: /t/b3.output', 'b3']] as const) {
    assert.equal(isOpen('npm test', text), true, text)
    assert.equal(backgroundOf(text), id)
  }
  assert.equal(backgroundOf('3 passed'), null)
})

test('what an agent read of a run in the background shows whether that ended and passed', () => {
  const numbered = (text: string): string => text.split('\n').map((row, n) => `${n + 1}\t${row}`).join('\n')
  for (const [line, text, passed] of [['npm test', '# pass 1\n# fail 0\n\n[exited with code 0]\n', true], ['npm run lint', '\n[exited with code 0]', true], ['npm test', '# pass 1\n# fail 0', false], ['npm test', '# fail 1\n[exited with code 1]', false], ['npm test', '# pass 1\n[killed]', false],
    ['npm test | tail', '# fail 1\n[exited with code 0]', false], ['npm test | tail', 'not ok 1 - f\n[exited with code 0]', false], ['npm test | tail', '# fail 0\n[exited with code 0]', true], ['npm test | tail', 'sh: jest: command not found\n[exited with code 0]', false],
    ['npm test', '[exited with code 0]\n[exited with code 1]', false]] as const) {
    assert.equal(hasPassed(line, text), passed, `${line}: ${text}`)
    assert.equal(hasPassed(line, numbered(text)), passed, `${line}, as Read shows it: ${text}`)
  }
})

test('a long or odd command gets an answer at once', () => {
  const start = process.cpuUsage() // the time this process ran, whatever else keeps the machine busy
  for (const piece of ['(', '$(', '`', '"', '<<', 'a ', 'env ', '-x ', 'cd a;', 'bash -c ', "'", '{ ', 'a=(', '((', 'a::', '\n']) isCheck(piece.repeat(20_000))
  const where = { cwd: '/repo', root: '/repo' }
  assert.equal(isCheck(`make test_${'a_'.repeat(20_000)}`), true)
  const nested = (deep: number): string => Array.from({ length: deep }).reduceRight((inside: string, _, n) => `sh <<E${n}\n${inside}\nE${n}`, 'pytest')
  assert.equal(isCheck(nested(3)), true)
  for (const text of [nested(2_000), 'npx '.repeat(20_000), 'cd a;'.repeat(20_000), 'cat <<a\na\n'.repeat(10_000), `cat ${'<<a '.repeat(10_000)}\n${'a\n'.repeat(10_000)}`,
    `bash -${'c'.repeat(100_000)}! x`, `python3 -c "${'\n'.repeat(31_000)}x"`]) assert.equal(isCheck(text, where), false, text.slice(0, 20))
  for (const line of ['echo ', 'echo "$', '$?', '; ']) isOpen(line.repeat(20_000), '1')
  const [made, odd] = ['make: a is up to date is up to date is up to date\n', 'x']
  for (const text of [made.repeat(800) + odd, `${'make: is up to date '.repeat(2_000)}\n${odd}`, `exit${' '.repeat(39_000)}x`, '\r'.repeat(39_000)]) assert.equal(neverRan(text) || isOpen(';', text), false, text.slice(0, 20))
  for (const piece of ['make: ', 'make: x\n', '\n', ' ', '=', 'exit ', '1 ', 'sh', 'python', 'a: ', 'error', '\u001B[', 'no tests ', '1', 'Command "', '\r', '\u2028', '1 failed ', '1 error, ', 'with ', 'Summary [ 1', 'a.', 'a:1:2 ', '  a\nb.', "thread '", ' PASSED [', 'Command background ', '1\t', '[killed]\n']) for (const text of [piece.repeat(20_000), `x${piece.repeat(20_000)}`]) isOpen('; echo $?', text), neverRan(text), hasPassed(';', text), backgroundOf(text)
  assert.ok(process.cpuUsage(start).user < 5_000_000 * SLOWDOWN)
})

test('a runner that only lists its tests, or its tasks, checks nothing', () => {
  for (const command of ['tox -l', 'tox -av', 'tox --notest', 'nox -l', 'nox -rl', './gradlew -m test']) assert.equal(isCheck(command), false, command)
  for (const command of ['tox -e py312', 'nox -s tests']) assert.equal(isCheck(command), true, command)
})
