// Which shell commands count as a check of the work, and which only look like one.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { neverRan, runsCheck } = await import('../../plugins/model-router/hooks/core/checks.ts')

const CHECKS = [
  'py -m pytest', 'py -3.12 -m pytest', 'python.exe -m pytest', '.venv/Scripts/python.exe -m pytest', 'pytest.exe', 'ruff.exe check .', 'cd api && pytest',
  'CI=1 npm test', 'sudo -E make check', 'timeout 600 pytest -x', 'docker compose run --rm web pytest', 'docker exec -it app rspec',
  "bash -lc \"cd api && pytest\"", 'if pytest -q; then echo ok; fi', 'coverage run -m pytest', 'conda run -n dev pytest', 'poetry run pytest',
  'rm -f x && pytest', 'gem install rubocop && rubocop', 'pytest --cov', 'jest --coverage', 'pytest --color=yes', "# don't skip this\npytest -q",
  'pytest -q > out.txt 2>&1', 'rvm 3.4.11 do bundle exec rspec', 'node --experimental-strip-types --test', 'bash scripts/run.sh tests/test_api.py',
  './scripts/with-env.sh spec/models/user_spec.rb:12', 'sh run_checks.sh', 'sh run_checks.sh 2>&1 | tail -3; echo exit=$?', './run-checks.sh',
  'sh tools/check.sh', './run_checks.ps1', './scripts/test.ps1 -Verbose', './run_tests.cmd', 'tools/lint.bat', 'Invoke-Pester', 'invoke-pester -Path tests',
  'Invoke-Pester -Path tests -Output Detailed', 'bash scripts/lint.sh', 'sh tests/mod/typecheck.sh', 'python3 tools/validate.py', 'sh verify.sh',
  'bash run_lint.sh', 'python3 lint_fixtures.py', 'ruby script/run_specs.rb', 'cargo fmt --check', 'rustfmt --check src/main.rs', 'terraform fmt -check',
  'dotnet format --verify-no-changes', 'isort --check-only .', 'ruff format --check', 'yarn workspace web test', 'npx turbo run test', 'nx test web',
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
  'mvn test -DskipTests=false', 'hatch run test:pytest', 'cat <<EOF | python3\nassert 1\nEOF',
]
const NOT_CHECKS = [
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
  'npm unit', 'just deploy e2e', 'hatch run test:pip install x', 'npx -y echo vitest', 'node build.js node_modules/jest/bin/jest.js', 'dirs=(src/test src/lint); echo $dirs',
  'pwsh -File test-setup.sh', 'pwsh x.ps1 -c pytest', 'docker compose --dry-run run api pytest', './gradlew preDebugAndroidTest', "pytest 'x", '(pytest', 'pytest <<EOF\nx',
  'cat > notes.md <<$\'EOF\'\nhi\nEOF\npytest -q',
]

test('a check tool, task or script counts, past its wrappers', () => {
  for (const command of CHECKS) assert.equal(runsCheck(command), true, command)
})

test('a command that only names a check, sets one up or lists its tests does not', () => {
  for (const command of NOT_CHECKS) assert.equal(runsCheck(command), false, command)
})

test('a check script counts only inside the project, wherever a cd before it leads', () => {
  const where = { cwd: '/work/app', root: '/work', home: '/home/me' }
  for (const [command, counts] of [['sh run_checks.sh', true], ['sh ../run_checks.sh', true], ['sh ../../run_checks.sh', false], ['python3 /tmp/verify.py', false],
    ['cd /tmp && python3 verify.py', false], ['cd /tmp && python3 /work/app/verify.py', true], ['cd /tmp; cd /work && sh run_checks.sh', true], ['cd && sh run_checks.sh', false],
    ['cd ~/x && sh run_checks.sh', false], ['/tmp/bin/pytest -q', true], ['cd /tmp && pytest /work', true], ['/workshop/run_checks.sh', false], ['$DIR/run_checks.sh', true]] as const) {
    assert.equal(runsCheck(command, where), counts, command)
  }
})

test('running the very program that was changed checks it, and running or reading another does not', () => {
  const where = { cwd: '/work/app', root: '/work', home: '/home/me', changed: new Set(['/work/app/z.py', '/work/tool.ts', '/work/app/go.sh']) }
  for (const [command, counts] of [['python3 z.py', true], ['python3 -I /work/app/z.py 3', true], ['cd .. && python3 app/z.py', true], ['uv run python z.py', true], ['timeout 9 python3 z.py | head', true],
    ['./go.sh', true], ['bash go.sh all', true], ['node ../tool.ts', true], ['npx tsx ../tool.ts', true], ['deno run -A ../tool.ts', true], ['bun ../tool.ts', true],
    ['python3 z.py --help', false], ['python3 other.py', false], ['cat z.py', false], ['wc -l z.py', false], ['python3 -m py_compile z.py', false], ['bash -n go.sh', false],
    ['bun build ../tool.ts', false], ['git add z.py', false], ['node --check ../tool.ts', false], ['echo python3 z.py', false]] as const) {
    assert.equal(runsCheck(command, where), counts, command)
  }
  assert.equal(runsCheck('python3 z.py', { ...where, changed: new Set() }), false)
})

test('PowerShell reads a backslash as part of a path', () => {
  assert.equal(runsCheck('.\\gradlew.bat test', null, false), true)
  assert.equal(runsCheck('& ./run_tests.ps1', null, false), true)
  assert.equal(runsCheck('Set-Location web; npm test', null, false), true)
  assert.equal(runsCheck('Write-Output "npm test"', null, false), false)
})

test('Python on the command line counts when it asserts and has nothing that can write', () => {
  for (const [code, counts] of [['assert f(1) == 2', true], ['import app\nassert app.total([1]) == 1', true], ['print(1)', false], ['assert 1\nopen("a", "w")', false],
    ['import subprocess\nassert 1', false], ['s = "assert this"', false], ['import unittest\nunittest.main()', true], ['import pathlib\npathlib.Path("a").write_text("b")\nassert 1', false]] as const) {
    assert.equal(runsCheck(`python3 - <<'EOF'\n${code}\nEOF`), counts, code)
  }
})

test('a check whose tool never started did not run', () => {
  for (const [text, never] of [['zsh: command not found: pytest', true], ['bash: line 1: pytest: command not found', true], ['/usr/bin/python3: No module named pytest', true],
    ["sh: -c: line 0: syntax error near unexpected token `)'", true], ['zsh: parse error near `|\'', true], ['npm error Missing script: "test"', true], ["make: *** No rule to make target 'test'.  Stop.", true],
    ["'pytest' is not recognized as an internal or external command", true], ['sh: run_checks.sh: No such file or directory', true], ['no tests ran in 0.01s', true], ['Ran 0 tests in 0.000s', true],
    ['E   ModuleNotFoundError: No module named app\n1 failed in 0.2s', false], ['FAILED (failures=1)', false], ['3 passed', false], ['', false]] as const) {
    assert.equal(neverRan(text), never, text)
  }
})

test('a long or odd command gets an answer at once', () => {
  const start = performance.now()
  for (const piece of ['(', '$(', '`', '"', '<<', 'a ', 'env ', '-x ', 'cd a;', 'bash -c ', "'", '{ ', 'a=(', '((', 'a::', '\n']) runsCheck(piece.repeat(20_000))
  assert.ok(performance.now() - start < 5_000)
})
