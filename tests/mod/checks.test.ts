// Which shell commands count as a check of the work, and which only look like one.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SLOWDOWN } from './load.ts'

const { sawPass, verdictOn } = await import('../../plugins/model-router/hooks/core/checks.ts')

const WHERE = { cwd: '/w', root: '/w', home: '/home/me', changed: new Set<string>() }
type Where = Partial<typeof WHERE>
const verdictOf = (line: string, output = 'ok', isError = false, where: Where = {}, tool = 'Bash') => verdictOn(line, { tool, output, isError }, { ...WHERE, ...where })
const isCheck = (line: string, where: Where = {}, isPosix = true): boolean => verdictOf(line, 'ok', false, where, isPosix ? 'Bash' : 'PowerShell') !== null
/** The line itself, once it is plain that it runs a check. */
const checkOf = (line: string): string => {
  assert.ok(isCheck(line), line)
  return line
}
/** Whether its result says that nothing was checked. */
const neverRan = (line: string, output: string, isError = false): boolean => verdictOf(line, output, isError) === null
/** Whether its result shows no pass, as one that never ran shows none either. */
const isOpen = (line: string, output: string): boolean => !verdictOf(line, output)?.isPassed
const hasPassed = (line: string, read: string): boolean => sawPass(verdictOf(line)!.check, 'b1', '/t/b1.output', read)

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
  // A tool with its version.
  'npx vitest@latest run', 'npx -y eslint@8 .', 'npx tsc@5 --noEmit', 'pnpm dlx vitest@latest', 'npx @biomejs/biome@1.9 check', 'uvx ruff@latest check', 'uv tool run ruff@0.8 check .', 'mise exec node@20 -- npm test', 'mise x python@3.12 -- pytest',
  // `-v` alone asks for the version, and beside a file it is a run that says more.
  'mypy -v src', 'rspec -v spec', 'vitest run -v', 'ruff check -v .',
  // The words after a wrapper's flags, some of which take a value.
  'uvx --python 3.12 mypy src', 'uvx --with pytest-cov pytest', 'uvx --from pytest pytest -q', 'uv run --frozen pytest', 'uv run --with pytest-cov --python 3.12 pytest', 'docker compose exec -u node web npm test', 'docker run -v node:/x -e jest=1 --name jest app npm test', 'docker run --entrypoint pytest app',
  'npx astro check', 'npx nuxi typecheck', 'npx nuxt typecheck', 'npx tsgo --noEmit', 'mypy --install-types --non-interactive src', 'xcodebuild analyze -scheme App', 'composer run analyze', 'flutter analyze',
  './gradlew integrationTest', 'make e2e', 'task ci', 'npm t', 'pnpm t', "bash -o pipefail -c 'npm test'", 'node node_modules/jest/bin/jest.js', "python -c 'import pytest; pytest.main()'", 'pytest \\\n  -q tests', 'bin/test', 'bin/lint', 'bin/check', 'cd /tmp && $DIR/run_checks.sh',
  'bash scripts/test.sh -n 4', 'sh run_checks.sh -unit', 'npm run lint:pre-commit', 'make test-pre-commit', 'npm run check:deps', './gradlew build -x lint', './gradlew build detekt -x test', 'golangci-lint run ./...', 'ginkgo run ./...',
  // A script named for a check, whichever tool runs it.
  'node tests/parser.test.js', 'node --import=tsx tests/parser.test.ts', 'node --import tsx tests/parser.test.ts', 'node --require ./setup.js tests/parser.test.js', 'npx tsx tests/parser.test.ts', 'tsx scripts/check.ts', 'npx ts-node tests/parser.test.ts',
  'bun tests/parser.test.ts', 'bun run tests/parser.test.ts', 'deno run -A tests/parser.test.ts', 'pnpm tsx tests/parser.test.ts', 'pnpm exec tsx tests/parser.test.ts', 'yarn ts-node tests/parser.test.ts', 'npm exec tsx tests/parser.test.ts', 'yarn tsx --test src/a.test.ts', 'pnpm tsx --test src/a.test.ts',
  'npm run type:check', 'pnpm types:check', 'yarn ts:check', 'npm run tsc:check', 'npm run eslint:check', 'npm run type_check', 'npm run check:types', 'npm run check-types', 'npx turbo run type:check',
  // The files come from the command before.
  "git ls-files '*.sh' | xargs shellcheck", "find . -name '*.sh' -print0 | xargs -0 shellcheck", 'git diff --name-only | xargs npx eslint', 'git diff --name-only | xargs -n 1 eslint', 'git diff --name-only | xargs -r -P 4 eslint', "git ls-files '*.py' | xargs -I{} ruff check {}",
]
const NOT_CHECKS = [
  'npm run prettier:check', 'npm run type:check:watch', 'npm run types:build', 'npm run type:generate',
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
  'yarn test:prepare', 'bin/rails test:prepare', 'make test-deps', 'npm run test:serve', 'npm run test:e2e:open', 'npm run test:init', 'bash -n scripts/test.sh', 'bash -xn scripts/test.sh -v',
  // Gradle without its tests.
  './gradlew build -x test', './gradlew build -x check', './gradlew clean build -x test --no-daemon', 'gradle build --exclude-task=test', 'gradle build --exclude-task :app:test', 'gradle build -x:app:test', './gradlew build -x testDebugUnitTest', './gradlew check -x test',
  'mvn verify -Dmaven.test.skip.exec=true', 'stack test --no-run-tests',
  './gradlew spotlessCheck', './gradlew :app:ktfmtCheck', 'mvn spotless:check', 'turbo run format:check', 'nx format:check',
  // What a runner does beside running.
  'golangci-lint fmt', 'golangci-lint fmt ./...', 'golangci-lint cache clean', 'golangci-lint linters', 'ginkgo bootstrap', 'ginkgo generate books', 'vitest init browser', 'npx vitest@latest list', 'jasmine init', 'npx ava reset-cache', 'npx mocha init .', 'phpstan clear-result-cache', 'swiftlint rules', 'prove -D t', 'busted -l',
  'npx tsc -v', 'npx vitest -v', 'rspec -v', 'bats -v', 'tflint -v', 'rubocop -v', 'rubocop -V', 'ruff -V', 'mypy -V', 'npx mocha -V', 'phpstan -V', 'shellcheck -V', 'jest -v src/a.test.js', 'eslint -v src', 'pytest -V tests', 'govulncheck -version', 'swift test list', 'dotnet test -t', 'mypy --install-types --non-interactive',
  './gradlew testClasses', './gradlew compileTest', 'mvn verify -DskipTests', 'jest --clearCache', 'eslint --print-config a.js', 'pytest --setup-only', 'task -l test', 'rake -T test', 'just -n test', 'npm test -- --help', 'mise run test --help',
  // Tasks and tools with a check's name that look at something else.
  'npm run analyze', 'pnpm analyze', 'yarn analyze:bundle', 'uv run --frozen pip check', 'uv run --no-sync twine check dist/*', 'docker run app check', 'docker compose run web check', 'npx astro build', 'npx nuxi build',
  'npm install -D vitest@latest', 'pnpm add jest@29', 'yarn workspace web add jest@29', 'npx playwright@1.50 install', 'uvx ruff@latest format .', 'uv tool install ruff@latest',
]

test('a check tool, task or script counts, past its wrappers', () => {
  for (const command of CHECKS) assert.equal(isCheck(command), true, command)
})

test("each language's runners, linters and task tools count, behind every wrapper and shell", () => {
  const tools = `py.test|python3 -m unittest|tox|nox|mocha spec|phpunit|vendor/bin/phpunit tests|ctest|mypy .|pyright|eslint .|flake8|pylint src|cargo clippy|markdownlint-cli2 .|cypress run|ng lint|ng test|ng e2e|srb typecheck|dbt test|dune test|dune runtest|gleam test|gleam check|lein test|lein check
    |prove -l t|busted|rebar3 eunit|rebar3 ct|rebar3 dialyzer
    |go vet ./...|go test ./...|dotnet test|swift test|mix test|deno test|deno lint|bazel test //...|bazelisk test //...|flutter analyze|dart test|rails test|python3 manage.py test|php artisan test|task lint|mage check|gmake test|mvn verify|rake spec|zig build test|php vendor/bin/phpcs -l src|ruby -Itest test/a_test.rb`
  for (const tool of tools.split(/\s*\|\s*/)) assert.equal(isCheck(tool), true, tool)
  const wrappers = `time|nohup|stdbuf -oL|npx c8|nyc|unbuffer|chronic|ionice -c 3|arch -arm64|nice -n 5|env CI=1|while !|until|if a; then|if a; then b; else|if a; then b; elif|for x in 1; do|{|eval|uv run|uv tool run|pipx run|pipenv run|pdm run|rye run|mamba run -n x|pixi run|rbenv exec|asdf exec
    |mise run|mise x node@22|mise exec node@22|devbox run|gtimeout 9|nvm exec 22|podman run app|podman exec app|docker run app|docker compose exec app|docker-compose run app|docker-compose exec app|kubectl exec app --|nix shell x -c|script /tmp/log|sudo|command|exec|poe`
  for (const wrapper of wrappers.split(/\s*\|\s*/)) assert.equal(isCheck(`${wrapper} pytest -q`), true, wrapper)
  for (const [runner, task] of [['mise run', 'lint'], ['devbox run', 'test'], ['deno task', 'test'], ['poe', 'check'], ['pdm run', 'test'], ['pixi run', 'lint']]) assert.equal(isCheck(`${runner} ${task}`), true, runner)
  for (const shell of ['sh', 'bash', 'zsh', 'dash', 'ksh']) assert.equal(isCheck(`${shell} -c "npm test"`), true, shell)
  // A changed file run by its own language.
  for (const [line, file] of [['ts-node a.ts', 'a.ts'], ['bun a.ts', 'a.ts'], ['lua a.lua', 'a.lua'], ['julia a.jl', 'a.jl'], ['Rscript a.R', 'a.R'], ['java A.java', 'A.java'], ['go run a.go', 'a.go'], ['perl a.pl', 'a.pl'], ['swift a.swift', 'a.swift']]) {
    assert.equal(isCheck(line!, { changed: new Set([`/w/${file}`]) }), true, line)
  }
})

test('a command that only names a check, sets one up or lists its tests does not', () => {
  for (const command of NOT_CHECKS) assert.equal(isCheck(command), false, command)
  const beside = { ruff: 'clean rule linter config version server analyze help', tox: 'list l config c quickstart q depends de devenv d', ginkgo: 'build outline labels unfocus version help', swiftlint: 'reporters docs generate-docs baseline version', phpstan: 'dump-parameters diagnose', vitest: 'bench', jasmine: 'examples' }
  for (const [tool, list] of Object.entries(beside)) for (const word of list.split(' ')) assert.equal(isCheck(`${tool} ${word}`), false, `${tool} ${word}`)
})

test('no other script that these tools run counts, nor what they do to one, nor another command behind xargs', () => {
  for (const command of ['npx tsx src/b.ts', 'npx tsx /tmp/verify.ts', 'bun build tests/parser.test.ts', 'bun add tests', 'deno fmt tests/parser.test.ts', 'deno run -A /tmp/check.ts', 'npx tsx tests/parser.test.ts --help', 'pnpm tsx src/b.ts', 'yarn tsx /tmp/verify.ts', 'node --import tsx src/b.ts',
    'ls | xargs rm', 'ls | xargs -0 grep test', 'ls | xargs -r cat scripts/check.sh', 'ls | xargs -t cat scripts/check.sh', 'ls | xargs']) assert.equal(isCheck(command), false, command)
})

test('a cd inside brackets ends with them, and `cd -` goes back', () => {
  const where = { cwd: '/w', root: '/w', changed: new Set(['/w/z.py']) }
  for (const [command, counts] of [['(cd web && npm run build) && python3 z.py', true], ['(cd web && npm run build); python3 z.py', true], ['(cd /tmp && ls) && sh run_checks.sh', true], ['V=$(cd web && node -p 1); python3 z.py', true], ['echo $(cd web; pwd) && python3 z.py', true],
    ['cd web && (cd .. && python3 z.py)', true], ['(cd web; (cd ..; python3 z.py))', true], ['(cd web; (cd x; ls); python3 ../z.py)', true], ['cd sub && npm i && cd - && python3 z.py', true], ['{ cd /w; } && python3 z.py', true], ['cd -; python3 z.py', true],
    ['(cd web && python3 z.py)', false], ['cd web && (ls) && python3 z.py', false], ['{ cd web; } && python3 z.py', false], ['cd web && cd x && cd - && python3 z.py', false]] as const) assert.equal(isCheck(command, where), counts, command)
  assert.equal(isCheck('cd /tmp/x && (cd /w && npm run build) && python3 verify.py', where), false, 'a script outside the project')
  assert.equal(isCheck('(Set-Location web); python3 z.py', where, false), false, "PowerShell's brackets keep no folder of their own")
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
  // Only the flags before the file are the interpreter's own.
  const scripts = { ...where, changed: new Set(['php', 'pl', 'rb', 'swift', 'js'].map(ending => `/work/app/a.${ending}`)) }
  for (const line of ['php -l a.php', 'php --syntax-check a.php', 'php -nl a.php', 'php -d display_errors=1 -l a.php', 'php -w a.php', 'perl -c a.pl', 'perl -wc a.pl', 'perl -cw a.pl', 'perl -Ilib -Tc a.pl', "perl -pi -e's/a/b/' a.pl", 'ruby -c a.rb', 'ruby -wc a.rb',
    'ruby -cw a.rb', "ruby -ne'print' a.rb", 'swift -frontend -parse a.swift', 'swift -typecheck a.swift', 'node -c a.js', "node -pe '1' a.js", 'docker compose exec app php -l a.php']) assert.equal(isCheck(line, scripts), false, line)
  for (const line of ['php a.php', 'php a.php -l', 'php -n a.php', 'perl a.pl -c', 'perl -Mstrict -Ilib a.pl', 'ruby a.rb', 'ruby -Ispec -rcsv a.rb', 'ruby -rdate a.rb', 'swift a.swift', 'node a.js --check', 'node -r ./b.js a.js', 'php -l a.php && php a.php']) assert.equal(isCheck(line, scripts), true, line)
  assert.equal(isCheck('python3 z.py', { ...where, changed: new Set() }), false)
  // A package is run by its folder's name.
  const inside = { ...where, changed: new Set(['/work/app/pkg/core.py', '/work/app/cmd/x/main.go', '/work/app/one.py']) }
  for (const [command, counts] of [['python3 -m pkg 2 3', true], ['python3 -m one', true], ['go run ./cmd/x', true], ['go run . 3', true], ['cargo run -- 3', true], ['python3 -m other', false],
    ['python3 -m pip install x', false], ['python3 -m pkg --help', false], ['go run ./cmd/y', false], ['go build ./cmd/x', false], ['cd /tmp && go run .', false]] as const) {
    assert.equal(isCheck(command, inside), counts, command)
  }
})

test('on Windows the changed program is known by any name of its path', () => {
  const [root, cwd] = ['C:/Users/runneradmin/w', 'c:/users/runneradmin/w/app']
  const where = { cwd, root, home: 'C:/Users/runneradmin', changed: new Set([`${root}/app/z.py`, `${root}/app/pkg/core.py`, `${root}/tool.ts`]) }
  for (const [command, counts] of [['python3 z.py', true], ['python3 "C:\\Users\\RUNNER~1\\w\\app\\z.py"', true], ["python3 'c:\\users\\runneradmin\\w\\app\\Z.py'", true], ['python3 /c/Users/runneradmin/w/app/z.py', true],
    ['cd "C:\\Users\\runneradmin\\w" && python3 app/z.py', true], ['cd /c/Users/runneradmin/w && python3 app/z.py', true], ['npx tsx "..\\tool.ts"', true], ['python3 -m pkg', true], ['bash "../scripts\\run_tests.sh"', true],
    ['python3 "C:\\Users\\runneradmin\\other\\z.py"', false], ['python3 /d/Users/runneradmin/w/app/z.py', false], ['cat "C:\\Users\\runneradmin\\w\\app\\z.py"', false], ['bash "C:\\Temp\\run_tests.sh"', false], ['cd /tmp && python3 z.py', false]] as const) {
    assert.equal(isCheck(command, where), counts, command)
  }
  for (const [command, counts] of [['python .\\z.py', true], ['python C:\\Users\\RUNNER~1\\w\\app\\z.py', true], ['python "$HOME\\z.py"', false], ['& "..\\scripts\\run_tests.ps1"', true], ['Set-Location ..; python app\\z.py', true], ['cmd /c "python z.py"', true]] as const) {
    assert.equal(isCheck(command, where, false), counts, command)
  }
  // Elsewhere case counts, and a backslash is a name's own.
  const posix = { cwd: '/w', root: '/w', changed: new Set(['/w/a/z.py']) }
  assert.deepEqual([isCheck('python3 a/z.py', posix), isCheck('python3 A/z.py', posix), isCheck('python3 "a\\z.py"', posix)], [true, false, false])
})

test("a check that the shell's & sends off counts only where the line waits for it", () => {
  for (const line of ['npm test > /tmp/l 2>&1 &', 'nohup npm test > /tmp/l 2>&1 & echo $!', 'cd web && npm test && echo ok &', 'npm test &&\n echo ok &', 'npm test 2>&1 | tee l &', '(npm test) > l 2>&1 &', '(npm test &)', '{ npm test; echo done; } > l 2>&1 &',
    'if true; then npm test; fi &', "sh -c 'npm test' &", "sh -c 'npm test &'", 'npm test & disown; sleep 9; cat l', 'wait; npm test &', 'docker exec -d app pytest', 'docker run -itd app pytest', 'docker compose run --detach web pytest']) assert.equal(isCheck(line), false, line)
  for (const line of ['npm test & wait', 'npm test > l & pid=$!; wait $pid; tail l', '{ npm test & wait; }', 'npm run dev & npm test', 'npm test; npm run dev &', 'npm test\nnpm run dev &', '(npm test); npm run dev &', '(cd web; npm test\nnpm run dev &)', 'npm run dev &\nnpm test', 'npm test &> out.txt', 'npm test 2>&1',
    'npm test && echo ok', 'cmd /c "npm test & echo done"', 'docker exec -it app pytest']) assert.equal(isCheck(line), true, line)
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
  const [plain, piped] = [checkOf('npm test'), checkOf('npm test 2>&1 | tail -20')]
  const unstarted = ['zsh: command not found: pytest', 'bash: line 1: pytest: command not found', '/usr/bin/python3: No module named pytest', "sh: -c: line 0: syntax error near unexpected token `)'",
    'zsh: parse error near `|\'', 'npm error Missing script: "test"', "make: *** No rule to make target 'test'.  Stop.", "'pytest' is not recognized as an internal or external command",
    'sh: run_checks.sh: No such file or directory',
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
    'error: no such command: `nextest`', 'Task not found: test', "Could not find 'nothing.js'", "ESLint: 9.39.5\n\nESLint couldn't find an eslint.config.(js|mjs|cjs) file.",
    // A folder that holds no project of the tool's.
    "npm error code ENOENT\nnpm error path /x/package.json\nnpm error enoent Could not read package.json: Error: ENOENT: no such file or directory, open '/x/package.json'", 'npm error npx canceled due to missing packages and no YES option: ["jest@30.5.2"]',
    "npm ERR! enoent ENOENT: no such file or directory, open '/x/package.json'", 'yarn run v1.22.22\nerror Couldn\'t find a package.json file in "/x"', 'Error: ERR_PNPM_NO_IMPORTER_MANIFEST_FOUND\n\n  \u00D7 No package.json, package.json5, or package.yaml was found in "/x"\n',
    "\u001B[0m\u001B[1m\u001B[31merror\u001B[0m: deno task couldn't find deno.json(c) or package.json. See https://docs.deno.com/go/config", 'error: No justfile found', "rake aborted!\nNo Rakefile found (looking for: rakefile, Rakefile, rakefile.rb, Rakefile.rb)\n/x/rake:27:in '<top (required)>'",
    'Could not locate Gemfile', 'error: Could not find Package.swift in this directory or any of its parent directories.', 'error: could not find `Cargo.toml` in `/x` or any parent directory', 'Poetry could not find a pyproject.toml file in /x or its parents', '\n  Command "test" is not defined.  \n',
    '[ERROR] The goal you specified requires a project to execute but there is no POM in this directory (/x).', "Directory '/x' does not contain a Gradle build.", 'MSBUILD : error MSB1003: Specify a project or solution file. The current working directory does not contain a project or solution file.',
    "go: go.mod file not found in current directory or any parent directory; see 'go help modules'", 'go: cannot find main module, but found .git/config in /x', 'Version 6.0.3\ntsc: The TypeScript Compiler - Version 6.0.3\n\nCOMMON COMMANDS\n\n  tsc\n', 'pattern ./...: directory prefix . does not contain main module or its selected dependencies',
    '# ./...\npattern ./...: directory prefix . does not contain main module or its selected dependencies\nFAIL\t./... [setup failed]\nFAIL',
    // Something the tool runs on isn't there: from the tools themselves,
    '\u001B[41m\u001B[37m                This is not the tsc command you are looking for                \u001B[0m\n\nTo get access to the TypeScript compiler, \u001B[34mtsc\u001B[0m, from the command line either:\n\n- Use \u001B[1mnpm install typescript\u001B[0m to first add TypeScript to your project \u001B[1mbefore\u001B[0m using npx',
    'failed to connect to the docker API at unix:///var/run/docker.sock; check if the path is correct and if the daemon is running: dial unix /var/run/docker.sock: connect: no such file or directory',
    // and typed.
    'Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?', 'The operation couldn\u2019t be completed. Unable to locate a Java Runtime.\nPlease visit http://www.java.com for information on installing Java.',
    "\nERROR: JAVA_HOME is not set and no 'java' command could be found in your PATH.\n\nPlease set the JAVA_HOME variable in your environment to match the\nlocation of your Java installation.", 'ERROR: JAVA_HOME is set to an invalid directory: /x',
    // from the tools again,
    "docker: unknown command: docker compose\n\nRun 'docker --help' for more information", 'Could not open input file: artisan',
    // and as a reviewer saw it.
    'error: a package.json script "test" was not found',
    'The JAVA_HOME environment variable is not defined correctly,\nthis environment variable is needed to run this program.',
    "# x.go\nno required module provides package x.go: go.mod file not found in current directory or any parent directory; see 'go help modules'\nFAIL\tx.go [setup failed]\nFAIL\n"]
  for (const text of unstarted) for (const own of [text, text.replaceAll('\n', '\r\n')]) {
    assert.equal(neverRan(plain, own, true), true, own)
    assert.equal(neverRan(piped, own), true, own)
  }
  // So are one that Claude Code didn't take, and one that a person or it cut off, whatever that had shown by then.
  const cut = ['<tool_use_error>InputValidationError: Bash failed due to the following issue:\nThe parameter `timeout` type is expected as `number`</tool_use_error>', '<tool_use_error>Error: No such tool available: Bash</tool_use_error>', 'Exit code 137\n[Request interrupted by user for tool use]',
    'Exit code 137\n1 failed, 3 passed\n[Request interrupted by user for tool use]', '[Tool call not completed: your task was stopped before this call was done.]', '[Tool call interrupted: the session ended before this call\'s result was recorded]', '[Tool call skipped: the turn paused before this call ran.]',
    '[Tool call did not complete: the turn was ended to deliver the message that follows. Nothing refused it; re-run it if still needed.]', '<tool_use_error>Error calling tool (Bash): interrupt</tool_use_error>']
  for (const text of cut) for (const check of [plain, piped]) assert.equal(neverRan(check, text, true), true, text)
  // Out of memory, a check ends with the same code by itself.
  for (const text of ['Exit code 137', 'Exit code 137\nKilled', 'Exit code 1\n1 failed: shows [Request interrupted by user]']) assert.equal(neverRan(plain, text, true), false, text)
  const nothing = ["make: Nothing to be done for `test'.", "make[1]: Nothing to be done for 'lint'.\nmake: 'test' is up to date.\n", 'no tests ran in 0.01s', 'Ran 0 tests in 0.000s', 'No tests found, exiting with code 1', 'No test files found, exiting with code 1', '?   \texample.com/x\t[no test files]', 'ok  \texample.com/x\t0.095s [no tests to run]',
    '\nrunning 0 tests\n\ntest result: ok. 0 passed; 0 failed; 0 ignored', 'No tests were found!!!', '\u001B[0m\u001B[1m\u001B[31merror\u001B[0m: No test modules found', 'Error: No tests found',
    '# tests 0\n# suites 0\n# pass 0\n# fail 0', '\u2139 tests 0\n\u2139 pass 0', '\n\n  0 passing (1ms)\n', 'No examples found.\n\n0 examples, 0 failures', 'No tests executed!', '[INFO] No tests to run.',
    'No test is available in /a/x.dll. Make sure that', 'Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.000) seconds',
    '   \u2022 Running test in 1 package\n\n WARNING  No tasks were executed as part of this run.\n\n Tasks:    0 successful, 0 total\nCached:    0 cached, 0 total\n  Time:    13ms ', '\n\u001B[7m\u001B[1m\u001B[32m NX \u001B[39m\u001B[22m\u001B[27m  \u001B[32m0 tasks: 0 succeeded\u001B[39m\n', ' NX   No tasks were run',
    '[WARNING] Unstaged files detected.\nmypy.................................................(no files to check)Skipped\n[INFO] Restored changes from /x.', 'There are no tests to run', 'No stale tests', 'No test matches the given testcase filter `FullyQualifiedName~X` in /a/x.dll',
    '[info] No tests to run for Test / test\n[success] Total time: 0 s, completed', 'Files=0, Tests=0,  0 wallclock secs ( 0.00 usr +  0.00 sys =  0.00 CPU)\nResult: NOTESTS', '\n0 successes / 0 failures / 0 errors / 0 pending : 0.0 seconds', 'Finished in 0.0 seconds\nResult: 0 tests',
    '# TOTAL: 0\n# PASS:  0\n# SKIP:  0\n# XFAIL: 0\n# FAIL:  0\n# XPASS: 0\n# ERROR: 0', '===> Performing EUnit tests...\n0 tests', '===> Running Common Test suites...\nAll 0 tests passed.',
    // Those that exit as if all were well.
    'Test Suites: 1 skipped, 0 of 1 total\nTests:       2 skipped, 2 total\nSnapshots:   0 total', ' \u2193 a.test.ts (2 tests | 2 skipped)\n\n Test Files  1 skipped (1)\n      Tests  2 skipped (2)', 'running 0 tests from ./a_test.ts\n\nok | 0 passed | 0 failed | 3 filtered out (2ms)',
    '===== 4 deselected in 0.03s =====', 'No projects matched the filters in "/x"', 'None of the selected packages has a "test" script', 'warning: No Python files found under the given path(s)\nAll checks passed!', "There are no .py[i] files in directory 'docs'\nNothing to do?!",
    '\u2714 Test run with 0 tests in 0 suites passed after 0.001 seconds.', '[INFO] --- surefire:3.2.5:test (default-test) @ x ---\n[INFO] Tests are skipped.\n[INFO] BUILD SUCCESS', '> Task :compileJava\n> Task :test NO-SOURCE\n\nBUILD SUCCESSFUL in 1s', 'lerna success run No packages found with the lifecycle script "test"',
    'go: warning: "./..." matched no packages\nno packages to test',
    // Those whose tests were all skipped, from the tools themselves,
    'sss                                                                      [100%]\n3 skipped in 0.00s', 'test_a.py sss                                                            [100%]\n\n============================== 3 skipped in 0.00s ==============================',
    'test_a.py::T::test_b SKIPPED (later)                                     [100%]\n\n======================== 1 skipped, 1 warning in 0.00s =========================', '1 skipped, 2 deselected in 61.20s (0:01:01)',
    "ss\n----------------------------------------------------------------------\nRan 2 tests in 0.001s\n\nOK (skipped=2)", "test_a (test_a.T) ... skipped 'later'\n\n----------------------------------------------------------------------\nRan 1 test in 0.000s\n\nOK (skipped=1)",
    'TAP version 13\n# Subtest: later\nok 1 - later # SKIP\n  ---\n  duration_ms: 0.327709\n  type: \'test\'\n  ...\n1..1\n# tests 1\n# suites 0\n# pass 0\n# fail 0\n# cancelled 0\n# skipped 1\n# todo 0\n# duration_ms 43.037292',
    '\uFE63 later (0.329375ms) # SKIP\n\u2139 tests 2\n\u2139 suites 0\n\u2139 pass 0\n\u2139 fail 0\n\u2139 cancelled 0\n\u2139 skipped 2\n\u2139 todo 0\n\u2139 duration_ms 39.610917',
    "Pending: (Failures listed here are expected and do not affect your suite's status)\n\n  1) x a\n     # later\n\n2 examples, 0 failures, 2 pending",
    'S\n\nFinished in 0.000243s, 4115.2261 runs/s, 0.0000 assertions/s.\n\n1 runs, 0 assertions, 0 failures, 0 errors, 1 skips\n\nYou have skipped tests. Run with --verbose for details.',
    'TAP version 13\n# Subtest: g\n    # Subtest: a\n    ok 1 - a # SKIP\n      ---\n      duration_ms: 0.269\n      type: \'test\'\n      ...\n    1..1\nok 1 - g\n  ---\n  duration_ms: 0.794542\n  type: \'suite\'\n  ...\n1..1\n# tests 1\n# suites 1\n# pass 0\n# fail 0\n# cancelled 0\n# skipped 1\n# todo 0',
    '\u25B6 g\n  \uFE63 a (0.286709ms) # SKIP\n\u2714 g (0.876625ms)\n\u2139 tests 1\n\u2139 suites 1\n\u2139 pass 0\n\u2139 fail 0\n\u2139 cancelled 0\n\u2139 skipped 1\n\u2139 todo 0',
    // and those that had none.
    'Run options: --seed 32691\n\n# Running:\n\n\n\nFinished in 0.000280s, 0.0000 runs/s, 0.0000 assertions/s.\n\n0 runs, 0 assertions, 0 failures, 0 errors, 0 skips', 's\n----------------------------------------------------------------------\nRan 0 tests in 0.000s\n\nOK (skipped=1)',
    'testing: warning: no tests to run\nPASS\nok  \tx\t0.336s [no tests to run]', 'testing: warning: no tests to run\nPASS\ncoverage: [no statements]\nok  \tx\t0.297s\tcoverage: [no statements] [no tests to run]']
  for (const text of nothing) for (const own of [text, text.replaceAll('\n', '\r\n')]) for (const check of [plain, piped]) assert.equal(neverRan(check, own), true, own)
  for (const line of ['npm run lint --if-present', 'npm test --if-present 2>&1 | tail -3']) for (const [text, never] of [['', true], ['(Bash completed with no output)', true], ['> x@1.0.0 lint\n> eslint .', false]] as const) assert.equal(neverRan(checkOf(line), text), never, `${line}: ${text}`)
  // What `cargo test` ends with in a library without tests in its docs, which it comes to only once all others passed.
  const docs = '\nrunning 0 tests\n\ntest result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s'
  for (const [line, never] of [['cargo test 2>&1 | tail -5', false], ['cargo test', true]] as const) assert.equal(neverRan(checkOf(line), `   Doc-tests a\n${docs}\n`), never, line)
  assert.equal(isOpen(checkOf('cargo test 2>&1 | tail -5'), docs.slice(1)), false)
  for (const text of ['deploy.sh: command not found, skipped', 'bash: line 1: jq: command not found']) assert.equal(neverRan(plain, text), false, `${text}, from a run that passed`)
  // Of tests that were skipped, one that ran is enough.
  for (const text of ['s.                                                                       [100%]\n1 passed, 1 skipped in 0.00s', 'xs                                                                       [100%]\n1 skipped, 1 xfailed in 0.01s', 's.\n---\nRan 2 tests in 0.000s\n\nOK (skipped=1)',
    'Ran 2 tests in 0.0s\n\nOK (skipped=2)\nRan 12 tests in 0.1s\n\nOK', '3 skipped in 0.00s\n5 passed in 0.01s', '1 failed, 3 skipped in 0.1s', 'ok 1 - later # SKIP\nok 2 - now\n1..2\n# tests 2\n# suites 0\n# pass 1\n# fail 0\n# cancelled 0\n# skipped 1', 'ok 9 - later # SKIP\n1..9',
    '\u2714 now (0.049292ms)\n\u2139 tests 2\n\u2139 suites 0\n\u2139 pass 1\n\u2139 fail 0\n\u2139 cancelled 0\n\u2139 skipped 1', '3 examples, 0 failures, 2 pending', '2 runs, 1 assertions, 0 failures, 0 errors, 1 skips',
    'running 3 tests from ./a_test.ts\nok | 1 passed | 0 failed | 2 ignored (5ms)', 'testing: warning: no tests to run\nPASS\nok  \tx\t0.336s [no tests to run]\nPASS\nok  \tx/b\t0.1s',
    // unittest leaves a class that skips itself out of the tests it counts, and a linter that passed stands beside tests that didn't run.
    's.\n----------------------------------------------------------------------\nRan 1 test in 0.000s\n\nOK (skipped=1)', "skipped 'x'\ntest_b (t_x.T) ... ok\n\n----------------------------------------------------------------------\nRan 1 test in 0.000s\n\nOK (skipped=1)",
    'Success: no issues found in 3 source files\ns                                                                        [100%]\n1 skipped in 0.00s', 'All checks passed!\n1 skipped in 0.00s',
    // Of any other tool one that skipped them all counts too: Deno's, and these are typed: Cargo's, the end of it that a doc test leaves, and Playwright's.
    'running 2 tests from ./d_test.ts\nx ... ignored (0ms)\ny ... ignored (0ms)\n\nok | 0 passed | 0 failed | 2 ignored (5ms)',
    '\nrunning 3 tests\ntest a ... ignored\n\ntest result: ok. 0 passed; 0 failed; 3 ignored; 0 measured; 0 filtered out; finished in 0.00s', 'test src/lib.rs - f (line 3) ... ignored\n\ntest result: ok. 0 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.00s',
    '\nRunning 2 tests using 1 worker\n\n  2 skipped\n', '\nRunning 2 tests using 1 worker\n\n  1 flaky\n    [chromium] \u203A a.spec.ts:3:1 \u203A a\n  1 skipped\n'])
    for (const check of [plain, piped]) assert.equal(neverRan(check, text), false, text)
  for (const text of ['E   ModuleNotFoundError: No module named app\n1 failed in 0.2s', 'FAILED (failures=1)', '3 passed', '', '?   \tx\t[no test files]\nok  \tx/b\t0.317s', '?   \tx\t[no test files]\n--- FAIL: TestA (0.00s)',
    '# TOTAL: 3\n# PASS:  3\n# SKIP:  0\nMaking check in doc\n# TOTAL: 0\n# PASS:  0', 'running 12 tests\n\ntest result: ok. 12 passed\n\nrunning 0 tests', "make[1]: Nothing to be done for 'all'.\nAll good", '(eval):source:1: no such file or directory: .venv/bin/activate\n4 passed in 0.1s',
    // Go found a package it can't load, or one of several outside the module.
    '# x/a\na.go:3:8: package nope is not in std\nFAIL\tx/a [setup failed]\nFAIL', '?   \tx/b\t[no test files]\n# x/a\na.go:3:8: package nope is not in std\nFAIL\tx/a [setup failed]\nFAIL',
    'ok  \tx/b\t0.3s\npattern ../y: directory prefix ../y does not contain main module\nFAIL\t../y [setup failed]\nFAIL', '--- FAIL: TestA (0.0s)\nFAIL\tx/b\t0.3s\nFAIL\t../y [setup failed]\nFAIL\ngo: go.mod file not found in current directory',
    '# tests 0\n# tests 4\n# pass 4', '[INFO] No tests to run.\n[INFO] Tests run: 5, Failures: 0', 'No test is available in /a/x.dll.\nPassed!  - Failed:     0, Passed:     5', 'Executed 0 tests, with 0 failures\nExecuted 3 tests, with 0 failures',
    'mypy.....(no files to check)Skipped\nruff.....Passed', 'mypy.....(no files to check)Skipped\nruff.....Failed\n- hook id: ruff', '==> a\nThere are no tests to run\n==> b\n.\n1 test, 0 failures', 'No test matches the given testcase filter `X` in a.dll\nPassed!  - Failed:     0, Passed:     1',
    '[info] No tests to run for root / Test / test\n[info] Passed: Total 5, Failed 0, Errors 0, Passed 5', '[info] No tests to run for root / Test / test\n[info] Total number of tests run: 5\n[info] Tests: succeeded 5, failed 0',
    'Tests:       1 skipped, 2 passed, 3 total', '      Tests  1 passed | 1 skipped (2)', 'ok | 1 passed | 0 failed (2ms)', '2 passed, 1 deselected in 0.1s', '> Task :app:test\n> Task :lib:test NO-SOURCE\n\nBUILD SUCCESSFUL in 1s', '[INFO] Tests are skipped.\n[INFO] Tests run: 5, Failures: 0',
    ' \u2193 b.test.ts (2 tests | 2 skipped)\n \u2713 a.test.ts (2 tests) 2ms\n\n Test Files  1 passed | 1 skipped (2)\n      Tests  2 passed | 2 skipped (4)']) {
    for (const [check, isError] of [[plain, false], [piped, false], [plain, true]] as const) assert.equal(neverRan(check, text, isError), false, text)
  }
})

/** What a run that failed ends with. These come from the tools themselves, */
const FAILS = ['1 failed, 2 passed in 0.2s', '==== 1 failed, 1 xfailed, 1 error in 0.20s ====', '1 passed, 1 skipped, 1 deselected, 1 xfailed, 1 xpassed, 1 error in 0.2s', 'FAILED test_bad.py::test_bad - assert 1 == 2', 'test_bad.py::test_bad FAILED        [100%]', 'FAILED (failures=1, errors=1)', 'test_b (__main__.T) ... ERROR', 'test_a (__main__.T) ... FAIL', 'test t::a ... FAILED',
  'not ok 1 - f', '# fail 1', '\u2139 fail 2', '\u2716 failing tests:\n\ntest at a.js:1:1', "    code: 'ERR_ASSERTION',\n    actual: 1,\n  }", 'Tests:       1 failed, 1 passed, 2 total\nSnapshots:   0 total\nTime:        3.1 s', 'Test Suites: 1 failed, 1 total', 'Snapshots:   1 failed, 1 total', ' Test Files  1 failed (1)', '      Tests  1 failed | 1 passed (2)', ' FAIL  src/a.test.ts',
  '2 examples, 2 failures', "rspec './spec/bad_spec.rb[1:1]' # x a", '2 runs, 1 assertions, 1 failures, 1 errors, 0 skips', '1 runs, 0 assertions, 0 failures, 1 errors, 0 skips', '1 file inspected, 8 offenses detected, 7 offenses autocorrectable', 'a_test.rb:2:1: C: Style/Documentation: Missing top-level documentation comment for class T.', "crash.rb:1:in '<main>': x (RuntimeError)",
  'test result: FAILED. 1 passed; 1 failed; 0 ignored', 'error: test failed, to rerun pass `--lib`', 'error: could not compile `x` (lib) due to 2 previous errors', 'error: could not compile `x` (bin "x") due to 1 previous error; 1 warning emitted', 'error[E0308]: mismatched types\n --> src/lib.rs:1:17\n  |', 'error: unused variable: `a`\n --> src/lib.rs:1:21',
  '--- FAIL: TestA (0.0s)', 'FAIL\tx [build failed]', 'vet: ./a.go:2:14: undefined: x', '# x\n./a.go:3:28: fmt.Printf format %d has arg "a" of wrong type string', '\u001B[31mFAILED\u001B[0m | 0 passed | 1 failed (6ms)', '\t Executed 2 tests, with 1 failure (0 unexpected) in 5.2 (5.2) seconds',
  '\u2716 2 problems (1 error, 1 warning)\n  0 errors and 1 warning potentially fixable with the `--fix` option.', "  1:5  error    'a' is assigned a value but never used  no-unused-vars", 'ESLint found too many warnings (maximum: 0).', 'Found 2 errors.', 'Found 2 errors (1 fixed, 1 remaining).',
  'src/a.ts(1,1): error TS2304: Cannot find name', "lint.py:1:1: F401 'os' imported but unused", 'F401 [*] `os` imported but unused\n --> lint.py:1:8', 'In a.sh line 1:\necho $x', '  https://www.shellcheck.net/wiki/SC2148 -- Tips depend on', 'w.yml:6:23: undefined variable "nope" [expression]',
  'A.java:1: error: incompatible types: String cannot be converted to int', 'FAILURE: Build failed with an exception.', 'BUILD FAILED in 24s\n2 actionable tasks: 2 executed', '  ^\n1 error', 'error: Type checking failed.', 'error: Build failed', 'error: Test failed', 'xcodebuild: error: The workspace named "X" does not contain a scheme', 'make: *** [test] Error 1', 'error: Recipe `test` failed on line 2 with exit code 3', '[ELIFECYCLE] Command failed with exit code 1.', 'error Command failed with exit code 1.\ninfo Visit https://yarnpkg.com',
  '    return 1/0\nZeroDivisionError: division by zero', '  File "<string>", line 1, in <module>\nAssertionError', '    at node:internal/main/run_main_module:36:49\n\nNode.js v22.22.3', 'Fatal error: Uncaught RuntimeException: x in a.php:2', 'Parse error: syntax error, unexpected token ";" in a.php on line 1', '#0 {main}\n  thrown in a.php on line 2', 'Exception in thread "main" java.lang.IllegalStateException: x\n\tat A.main(A.java:1)', 'exit status 2',
  "thread 'main' (1) panicked at src/main.rs:1:12:\nx\nnote: run with `RUST_BACKTRACE=1` environment variable to display a backtrace", 'error: Uncaught (in promise) Error: x\n    at file:///c.ts:1:7',
  '\u2718 Test bad() failed after 0.001 seconds with 1 issue.\n\u2718 Test run with 2 tests in 0 suites failed after 0.001 seconds with 1 issue.', 'Note: Some test targets reported failures:\n  - SwtTests (Swift Testing)', 'error[unresolved-reference]: Name `x` used when not defined\n --> a.py:4:12', 'Found 2 diagnostics',
  'FOUND 15 ERRORS AND 1 WARNING AFFECTING 3 LINES', 'FOUND 0 ERRORS AND 1 WARNING AFFECTING 1 LINE', 'A TOTAL OF 15 ERRORS AND 2 WARNINGS WERE FOUND IN 2 FILES', ' 2 | ERROR   | [x] Opening brace should be on a new line', '---\nPHPCBF CAN FIX THE 10 MARKED SNIFF VIOLATIONS AUTOMATICALLY\n---\n\nTime: 240ms; Memory: 8MB',
  '---\nYour code has been rated at 0.00/10 -- below fail-under threshold (10)', 'Ginkgo ran 1 suite in 3.4s\n\nTest Suite Failed', 'Files=1, Tests=2,  0 wallclock secs\nResult: FAIL',
  // These stand in the source of tools that aren't at hand,
  'Finished in 0.02 seconds\nResult: 1/3 passed (1/1 doctest, 0/2 tests)\nFailed: 2 tests', 'Failed: 1 doctest, 1 test', '1 doctest, 3 tests, 1 failure', '3 tests, 0 failures, 1 invalid', 'Result: 2 passed, 1 invalid', '2 properties, 3 tests, 2 failures, 1 excluded', '[error] Failed: Total 3, Failed 1, Errors 0, Passed 2', '[error] Error: Total 1, Failed 0, Errors 1, Passed 0', '[error] Total time: 2 s, completed',
  'Suite result: FAILED. 1 passed; 1 failed; 0 skipped; finished in 1.00ms', 'Encountered a total of 1 failing tests, 1 tests succeeded', '1 issue found. (ran in 1.0s)', '3 issues found.', ' NX   Running target test for project web failed', '3 tests, 1 failures\n===> Error running tests', '===> Failures occurred running tests: 1', '===> Warnings occurred running dialyzer: 2',
  // and these are typed from memory.
  '  1 failing', ' 2 pass\n 1 fail\n 3 expect() calls', '  1 test failed', '50% tests passed, 1 tests failed out of 2', 'The following tests FAILED:\n\t  2 - parse (Failed)\nErrors while running CTest', 'FAILURES!\nTests: 3', 'Tests: 3, Assertions: 3, Failures: 1.', '[ERROR] Tests run: 3, Failures: 0, Errors: 1, Skipped: 0', '[INFO] BUILD FAILURE\n[INFO] Total time:  2 s', '[ERROR] Failed to execute goal org.apache.maven.plugins', '[ERROR] [Help 1] http://cwiki.apache.org', 'Failed!  - Failed:     1, Passed:     2', 'Test summary: total: 3, failed: 1, succeeded: 2', 'Test Run Failed.\nTotal tests: 3',
  'Build FAILED.', 'Build failed with 1 error(s) in 2.0s', 'Found 0 warnings and 1 error.', 'svelte-check found 3 errors and 2 warnings in 2 files', 'A.cs(3,5): error CS0103: x', 'A.fs(1,1): error FS0039: x', 'A.vb(3) : error BC30451: x', '3 issues:\n* ineffassign: 3', '** TEST FAILED **', 'ruff..........Failed\n- hook id: ruff', '  py312: FAIL code 1 (2.10 seconds)\n  evaluation failed :( (2.20 seconds)', ' ERROR  run failed: command  exited (1)', '    \u2716  1 of 1 failed (100%)   00:01', '3 scenarios (1 failed, 2 passed)\n9 steps (2 skipped, 7 passed)', '9 steps (1 failed, 8 passed)', '0 features passed, 1 failed, 0 skipped', ' Errors  1 error', '3 specs, 1 failure', 'TOTAL: 1 FAILED, 2 SUCCESS', 'DONE 3 tests, 1 failure in 0.5s',
  'Found 1 error in 1 file (checked 1 source file)', '1 error, 0 warnings, 0 informations', '     Summary [   0.005s] 3 tests run: 2 passed, 1 failed, 0 skipped', '3 tests completed, 1 failed', '  /x/a.py:1:5 - error: Expression of type',
  ' [ERROR] Found 3 errors      ', 'Tests Passed: 4, Failed: 1, Skipped: 0', '     Passed: 2\n     Failed: 1\n Total time: 1.0 Seconds', 'Passed:   1\nFailed:   1', 'Failed: 1.  Skipped: 0.  Passed: 2.', 'Failed: 3 failure(s), 0 warning(s) on 1 files.', '   a.dll  Total: 3, Errors: 0, Failed: 1, Skipped: 0, Time: 0.1s', 'test cases: 3 | 2 passed | 1 failed', '[doctest] test cases: 1 | 0 passed | 1 failed | 0 skipped',
  'Spec Files:\t 1 passed, 1 failed, 2 total (100% completed) in 00:00:03', 'Summary: 1 error(s)', 'Scanned 3 files, found 2 errors in 1 files (3 ms)', '*** 1 failure is detected in the test module "x"', '2 successes / 1 failure / 0 errors / 0 pending : 0.012 seconds', 'Result (3 files): \n- 1 error\n- 0 warnings', 'ERROR: LoadError: Some tests did not pass: 1 passed, 1 failed, 0 errored, 0 broken.', '1 modules passed unittests, 1 failed', '1 out of 3 tests failed (0.00s)',
  '\u2716  1/2 targets failed, including the following:', ' 1/3 failed (1s)', '[  PASSED  ] 2 tests.\n[  FAILED  ] 1 test, listed below:', ' 1 FAILED TEST', '[info] *** 1 TEST FAILED ***', 'Chrome Headless: Executed 3 of 3 (1 FAILED) (0.1 secs)', '00:02 +3 -1: Some tests failed.', 'TEST RUN FAILED', 't/a.t .. Failed 1/3 subtests\nResult: FAIL', '# failed 1 of 3 tests', '# fail  1', '[ FAIL 1 | WARN 0 | SKIP 0 | PASS 3 ]', 'Ok:   2\nFail: 1', '//a:t    FAILED in 0.1s', 'ninja: build stopped: subcommand failed.',
  'task: Failed to run task "test": exit status 1', 'lerna ERR! npm run test exited 1 in "web"',
  // A run that broke before its first test,
  "ImportError while loading conftest '/x/conftest.py'.\nconftest.py:1: in <module>\n    import nope\nE   ModuleNotFoundError: No module named 'nope'", 'npm error code ENOENT\nnpm error path /x/package.json\nnpm error enoent Could not read package.json', 'npm error npx canceled due to missing packages and no YES option: ["foo@1.0.0"]', '\u25CF Validation Error:\n\n  Preset nope not found.\n\n  Configuration Documentation:\n  https://jestjs.io/docs/configuration',
  'Oops! Something went wrong! :(\n\nESLint: 9.39.5\n\nA configuration object specifies rule "nope/x", but could not find plugin "nope".', 'usage: mypy [-h] [-v] [-V] [more options; see below]\nmypy: error: unrecognized arguments: --nope', 'pattern ./...: directory prefix . does not contain main module or its selected dependencies', 'PHPUnit 11.0 by S\n\nCannot open bootstrap script "/x/nope.php"',
  "Usage Error: The project in /x/package.json doesn't seem to have been installed - running an install there might help", ' ERR_PNPM_RECURSIVE_RUN_NO_SCRIPT\u2009 None of the packages has a "test" script', "rake aborted!\nDon't know how to build task 'nope'", "This is not the tsc command you are looking for", 'Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?', 'service "web" is not running', 'Command timed out after 2m 0.0s',
  // one that was ended,
  'Killed', 'Terminated', 'run_checks.sh: line 3: 12345 Segmentation fault: 11  ./run_tests', 'FATAL ERROR: Reached heap limit Allocation failed - JavaScript heap out of memory', '[gw0] node down: Not properly terminated\nreplacing crashed worker gw0',
  // one of several packages or tasks, by the name before each row,
  'packages/a test: Tests:       1 passed, 1 total\npackages/b test: Tests:       1 failed, 1 passed, 2 total\npackages/b test: Failed', '[unit] Tests:       1 failed, 1 passed, 2 total\n[unit] npm test exited with code 1', '3 passed\nERROR: "lint" exited with 1.', '  py312: OK (1.00 seconds)\n  lint: FAIL code 1 (0.5 seconds)', 'nox > * tests: success\nnox > * lint: failed',
  // tools that name their finds in other words,
  'Test run summary: Failed! - bin/x.dll (net10.0|x64)\n  total: 3\n  failed: 1\n  succeeded: 2\n  skipped: 0\n  duration: 1s 20ms', '20 mods/funs, found 2 warnings, 1 refactoring opportunity, 3 code readability issues.', 'Dockerfile:3 DL3008 warning: Pin versions in apt get install', 'Total issues (by severity):\n\t\tUndefined: 0\n\t\tLow: 1\n\t\tMedium: 0\n\t\tHigh: 1\nFiles skipped (0):',
  "a.py:1:1 'os' imported but unused", '[*] 1 fixable with the `--fix` option.', '1 file would be reformatted', '1 scenario (1 undefined)\n3 steps (3 undefined)', '{"numFailedTests":1,"numPassedTests":2,"success":false}', '..',
  // and one whose tests passed.
  'Jest: "global" coverage threshold for lines (80%) not met: 50%\n\nTests:       3 passed, 3 total', '  3 passing (4ms)\n\nERROR: Coverage for lines (50%) does not meet global threshold (90%)', 'FAIL Required test coverage of 80% not reached. Total coverage: 50.00%\n3 passed in 0.1s', 'INTERNALERROR> KeyError: 1\n\n===== 1 passed in 0.02s =====', '!!!!!!!!!! KeyboardInterrupt !!!!!!!!!!\n===== 3 passed in 1.02s =====',
  'Found 1 problem\nChecked 1 file', '<!-- tests 3 -->\n<!-- pass 1 -->\n<!-- fail 0 -->\n<!-- cancelled 2 -->', 'npm ERR! code ELIFECYCLE', 'npm ERR! Test failed.  See above for more details.', 'npm error Lifecycle script `test` failed with error:', ' ELIFECYCLE  Test failed. See above for more details.', 'error: script "lint" exited with code 1', '    raise Exception("x")\nException: x', 'exit=1', 'EXIT CODE: 2', 'rc=1', 'status=1']
/** What one that passed can print: a test's name or a log line holds any words, and some tools count what they mended. */
const PASSES = ['3 passed', '100% passed', 'passed: 100%', '<!-- pass 3 -->\n<!-- fail 0 -->\n<!-- cancelled 0 -->', '0 failed, 3 passed', '# fail 0', 'not ok 2 - later # TODO', 'not ok 2 - later # SKIP no network', 'Tests: 2, Failures: 0', '2 passed, 1 xfailed', '0 errors, 3 warnings', '1 example, 0 failures', ' Executed 1 test, with 0 failures (0 unexpected)',
  'ok 1 - reports 2 errors when both fields are empty\n# fail 0', '  \u2713 1 failed (3 ms)\n  \u2713 shows error TS2304\nTests:       2 passed, 2 total', '  shows 2 errors\n1 example, 0 failures',
  '# Status: 404\n# pass 2\n# fail 0', 'status: 200\n3 passing (20ms)', 'retry 1: 1 failure, trying again\n4 passed in 0.10s', '2026/12/23 21:37:00 2 errors\nok  \tx\t0.3s', '2 errors\n1 passed', 'error: 2 errors\ntest result: ok. 3 passed; 0 failed',
  'ok 1 - exits\n# exit code 2\n# pass 1\n# fail 0', "thread 't::panics' (1) panicked at src/lib.rs:2:5:\nboom\ntest result: ok. 3 passed; 0 failed", 'Error: Command failed with exit code 1: x\n3 passing',
  'Found 1 error (1 fixed, 0 remaining).', '\u2716 1 problem (0 errors, 1 warning)\n  0 errors and 1 warning potentially fixable with the `--fix` option.',
  ' [OK] No errors', 'Tests Passed: 5, Failed: 0, Skipped: 1', '     Passed: 3\n     Failed: 0', 'test cases: 3 | 3 passed', 'Summary: 0 error(s)', 'Spec Files:\t 2 passed, 2 total', '[ FAIL 0 | WARN 0 | SKIP 0 | PASS 3 ]', '00:02 +4: All tests passed!', 'Failed: 3 logins were refused\n4 passed', '[  PASSED  ] 3 tests.', 'Result: PASS', 'Ok:   2\nFail: 0', '//a:t    PASSED in 0.1s', 'Your code has been rated at 10.00/10', 'Result: 3 passed (1 doctest, 2 tests)', '1 doctest, 2 tests, 0 failures', '\u2714 Test run with 3 tests in 1 suite passed after 0.001 seconds.', 'Suite result: ok. 2 passed; 0 failed; 0 skipped',
  '[info] Passed: Total 5, Failed 0, Errors 0, Passed 5\n[success] Total time: 3 s', 'No issues found! (ran in 1.0s)', '0 issues.', '\nRunning 3 tests using 1 worker\n\n  1 skipped\n  2 passed (1.2s)\n', '\u00B7\u00B7\u00B7\n  3 passed (900ms)', 'All checks passed!', 'Error: the login failed\n3 passed', 'error: rejected\n[info] Passed: Total 5, Failed 0', ' NX   Successfully ran target test for 2 projects', 'errors: 0', '0 failed',
  'server process exited with code 1\n4 passed in 0.1s', '[unit] Tests:       2 passed, 2 total', 'ok  \tx\t(cached)', 'Success: no issues found in 3 source files', '0 errors, 0 warnings, 0 informations', '[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0\n[INFO] BUILD SUCCESS\n[INFO] Total time:  2 s', 'BUILD SUCCESSFUL in 1s\n3 actionable tasks: 3 executed',
  '==== 4 passed in 0.02s ====', 'PASS src/a.test.js\n\nTest Suites: 1 passed, 1 total\nTests:       2 passed, 2 total\nSnapshots:   0 total\nTime:        0.3 s\nRan all test suites.', ' Test Files  1 passed (1)\n      Tests  4 passed (4)\n   Start at  21:37:00\n   Duration  120ms (transform 10ms, setup 0ms, tests 2ms)',
  ' Test Files  1 passed (1)\n      Tests  3 passed | 1 expected fail (4)', '# TOTAL: 3\n# PASS:  3\n# SKIP:  0\n# XFAIL: 0\n# FAIL:  0\n# XPASS: 0\n# ERROR: 0\n============================',
  'Tests:       2 passed, 2 total\nRan all test suites matching /errors/i.', 'ok  \tx/a\t0.3s\n?   \tx/errors\t[no test files]', '100% tests passed, 0 tests failed out of 3\n\nTotal Test time (real) =   0.01 sec', 'nox > Session tests was successful in 2 seconds.', 'nox > * tests: success\nnox > * lint: success', 'Checked 3 files',
  '  \u2502 \u2714  a.cy.js                 00:01        2        2        -        -        - \u2502\n    \u2714  All specs passed!                        00:01        2        2        -        -        -', 'warning: `x` (lib) generated 2 warnings\n    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.05s', '\u2714 No ESLint warnings or errors',
  'ruff.....................Passed\nmypy.....................(no files to check)Skipped', 'Checked 4 files in 1457\u00B5s. No fixes applied.']
/** What says nothing of how the run ended: it passed only where the check is one that keeps quiet then. */
const SILENCE = ['# Subtest: shows error TS2304\nok 1 - shows error TS2304', '', '\n\n\n', '(Bash completed with no output)', '> x@1.0.0 lint\n> eslint .', 'Check file:///w/a.ts', 'Ran all test suites.', 'ok 2 b', 'test_a.py::test_shows[error TS2304] PASSED [100%]', 'test returns_2_errors ... ok']
/** What says too little either way, so that one more run is asked for. */
const UNCLEAR = ['exit=0', '50% passed', '99.5% passed', 'passed: 50%', 'passed: 99.5%', 'fail-fast is on', '10.1 errors a day', 'FAILED to connect, trying again', 'FAIL-FAST is on', '1 failed login is logged', 'Ran 1 test in 0.001s\n\nOK\n  x\nValueError: 2 errors', 'Error: 1 failed\n  shows 2 errors', 'Node.js v22.22.3\n# tests 1', 'fx.rb:3:6: C: [Corrected] Style/StringLiterals: Prefer single-quoted strings\n1 file inspected, 1 offense detected, 1 offense corrected', 'make: [ok] Error 1 (ignored)\nok', 'Found 1 warning.', 'src/app.js:1:1 no-unused-vars', '0/3 failed',
  'compiled', 'warning: `x` (bin "x") generated 1 warning', '1 passed\nstarting the next part\nTypeError: x is not a function']


test('a line that hides its exit code counts only where its output shows a pass, and one in the background is still open', () => {
  for (const line of ['npm test 2>&1 | tail -20', 'npm test; echo exit=$?', 'npm test\necho $?', 'npm test & wait', 'npm test || true', 'npm test; echo done', 'ruff check --exit-zero .', 'golangci-lint run --issues-exit-code=0', "bash -c 'npm test; echo done'"]) {
    const check = checkOf(line)
    for (const text of FAILS) assert.equal(isOpen(check, text), true, `${line}: ${text}`)
    for (const text of PASSES) assert.equal(isOpen(check, text), false, `${line}: ${text}`)
    for (const text of SILENCE) assert.equal(isOpen(check, text), !line.startsWith('golangci-lint'), `${line}: ${text}`)
  }
  for (const line of ['npm run lint', 'yarn lint', 'npx eslint .', 'npx tsc --noEmit', 'npx vue-tsc', 'npm run type-check', 'go vet ./...', 'python3 -m flake8', 'shellcheck a.sh', 'deno check a.ts', 'npx stylelint a.css', 'sh lint.sh', 'pnpm -r lint', 'bash -c "cd web && npx tsc"', 'npx turbo run lint', 'npx nx run web:lint', 'node node_modules/eslint/bin/eslint.js .', 'npx eslint@8 .', 'npx biome lint src', 'npm run lint -- tests', 'tools/typecheck.sh tests/a.test.ts', 'bin/lint', 'cmd /c "npx tsc"']) {
    for (const text of SILENCE) for (const [end, open] of [['tail', false], ['tail -5', false], ['tail -n 30', false], ['tail -1', true], ['tail -n 3', true], ['tail -n2', true], ['tail --lines=1', true], ['Select-Object -Last 3', true]] as const) {
      assert.equal(isOpen(checkOf(`${line} | ${end}`), text), open, `${line} | ${end}: ${text}`)
    }
  }
  // What a runner is given says nothing of the runner: a file, a folder, a filter or a flag's value that is named as a linter is.
  for (const line of ['pytest -q tests/test_types.py', 'npx vitest run src/types.test.ts', 'pytest -k types', 'npm test -- src/lint.test.ts', 'npm --prefix lint test', 'python3 -m pytest types', 'python3 tests/test_types.py', 'node node_modules/jest/bin/jest.js types.test.ts',
    'node --test tests/lint.js', 'bash -c "pytest tests/test_types.py"', 'go test ./types', 'npx turbo run lint test', 'sh lint/run_checks.sh', 'npx nx run types:test']) assert.equal(isOpen(checkOf(`${line} 2>&1 | tail -20`), ''), true, line)
  for (const file of ['src/types.test.ts', 'src/a.test.ts']) assert.equal(isOpen(checkOf(`(npx vitest run ${file}; pytest -q) 2>&1 | tail -3`), '3 passed in 0.02s'), true, file)
  assert.equal(isOpen(checkOf('(npx tsc --noEmit; pytest -q) 2>&1 | tail -3'), '3 passed in 0.02s'), false)
  for (const line of ['npx mocha | tail -20', 'bundle exec rspec | tail', 'npx vitest run | tail', 'sh run_checks.sh | tail', 'pytest -q | tail -5', 'npx playwright test | tail', 'bats t | tail', 'go test ./... | tail']) for (const text of SILENCE) assert.equal(isOpen(checkOf(line), text), true, `${line}: ${text}`)
  // Playwright counts what passed below what failed.
  for (const text of ['  1 passed (1.2s)', '    [chromium] \u203A a.spec.ts:3:1 \u203A b\n  1 passed (1.2s)', '  1 flaky\n    [chromium] \u203A a.spec.ts:3:1 \u203A b\n  1 passed (1.2s)', '    [chromium] \u203A a.spec.ts:3:1 \u203A b\n  1 skipped\n  1 passed (2.0m)']) assert.equal(isOpen(checkOf('npx playwright test | tail -3'), text), true, text)
  for (const [text, open] of [['3 passed in 0.02s', false], ['1 failed, 3 passed in 0.02s', true]] as const) assert.equal(isOpen(checkOf('pytest -q | tail -1'), text), open, text)
  for (const text of UNCLEAR) assert.equal(isOpen(checkOf('npm test 2>&1 | tail -20'), text), true, text)
  for (const line of ['npm test', 'npm test 2>&1', 'cd web && npm test && echo done', 'npm test &> out.txt', 'cd web; npm test', 'npm test;', "bash -c 'cd web && npm test'"]) for (const text of FAILS) assert.equal(isOpen(checkOf(line), text), false, `${line}: its exit code says it passed`)
  // The code that the line itself prints is read by the words before it.
  for (const [line, text, open] of [['npm run lint; echo "lint: $?"', 'a.js bad\nlint: 1', true], ['npm run lint; echo "lint: $?"', '# exit code 2\n1 passed\nlint: 0', false], ['npm run lint; echo $?', 'a.js bad\n1', true], ['npm run lint; echo $?', '1\n0', false], ['npm run lint; echo exit=$?', 'compiled\nexit=0', false],
    ['npm test; echo exit=$?', '3 passed\nexit=1', true], ['npm run lint | tail -3; echo "code ${PIPESTATUS[0]}"', 'code 2', true], ['npm run lint | tail -3; echo "code $pipestatus[1]"', 'code 2', true], ['npm run lint | tail -3; echo "code ${PIPESTATUS[0]}"', 'compiled\ncode 0', false],
    // This one is the code of `tail`.
    ['npm run lint | tail -3; echo "code $?"', 'compiled\ncode 0', true], ['npm run lint | tail -4; echo "code $?"', 'code 0', false], ['npm run lint | tail -3; echo "code $?"', 'code 0', true],
    // So are the words that stand for one end or the other.
    ['command -v ruff > /dev/null && ruff check . || echo "ruff is not installed"', 'ruff is not installed', true], ['npx tsc --noEmit || echo "All checks passed!"', 'All checks passed!', true], ['npm run lint > /dev/null 2>&1 && echo clean || echo dirty', 'clean', false], ['npm run lint > /dev/null 2>&1 && echo clean || echo dirty', 'dirty', true],
    ['if npm run lint; then echo fine; else echo broken; fi', 'broken', true], ['rm x || echo "nothing to remove"; npx tsc | tail', 'nothing to remove', false], ['npm test 2>&1 | tail -3; echo "3 passed"', 'compiled\n3 passed', true],
    // A tool that says nothing passed, unless something in the line can have kept what it said.
    ['npx tsc --noEmit | tail -20', '', false], ['npx tsc --noEmit | grep error', '', true], ['npx tsc --noEmit > out.txt; echo done', 'done', true], ['npx tsc --noEmit | wc -l', '0', true], ['npx tsc --noEmit; echo done', 'done', false], ['x=$(npx tsc --noEmit)', '', true],
    // These end a failed run with a line of their own, so they passed where there is none.
    ['make lint 2>&1 | tail', 'go vet ./...', false], ['make lint 2>&1 | tail', "a.go:3: x\nmake: *** [lint] Error 1", true], ['just lint 2>&1 | tail', 'npx eslint .', false], ['task lint | tail', 'task: [lint] eslint .', false], ['make lint 2> err.txt | tail', 'go vet ./...', true], ['npm run lint | tail', 'go vet ./...', true],
    // A filter that shows no failure has to look for one, and `head` can cut it off, however few rows there are.
    ['npm test | grep passed', '3 passed', true], ['npm test | grep -E "passed|failed"', '3 passed', false], ['npm test | tail -20 | grep passed', '3 passed', true],
    ['npm test | head -20', '3 passed', true], ['npm test | head -n 20 | cat', '3 passed', true], ['npm test | head; echo ---', '3 passed\n---', true], ['npm test | tail -50 | head', '3 passed', true], ['npm test | Select-Object -First 20', '3 passed', true], ['npm test | Select-Object -Last 20', '3 passed', false], ['npm test | tail; git log | head -3', '3 passed', false], ['npm test | tail; head -3 notes.txt', '3 passed', false],
    // The same holds where the output goes to a file that the line then shows.
    ['npm test > out.txt 2>&1; tail -5 out.txt', '3 passed', false], ['npm test > out.txt 2>&1; tail -5 out.txt', '1 failed, 3 passed', true], ['npm test > out.txt 2>&1; head -5 out.txt', '3 passed', true], ['npm test > out.txt; cat out.txt | head', '3 passed', true], ['npm test > out.txt; grep passed out.txt', '3 passed', true], ['npm test > out.txt; grep -E "passed|failed" out.txt', '3 passed', false],
    ['npm test > out.txt; tail -1 out.txt', 'Checked 1 file', true],
    // A single row has to count what failed too.
    ['deno lint | tail -1', 'Checked 1 file', true], ['deno lint | tail -2', 'Checked 1 file', false], ['ruff check . | tail -n 1', 'All checks passed!', true], ['mypy . | tail -1', 'Success: no issues found in 3 source files', false], ['cargo test | tail -1', 'test result: ok. 3 passed; 0 failed', false],
    // With two checks in a line, the pass of the last says nothing of the first.
    ['npx eslint . | tail; npm test | tail', 'ESLint found too many warnings (maximum: 0).\n3 passed', true], ['npx eslint . | tail; npm test | tail', '3 passed', false], ['node --test | tail -3; ruff check . | tail -3', 'All checks passed!', true], ['node --test | tail -3; ruff check .', 'All checks passed!', true],
    ['npx tsc | tail; node --test | tail; ruff check . | tail', 'All checks passed!', true], ['npx tsc | tail; bash -c "node --test | tail; ruff check . | tail"', 'All checks passed!', true], ['npx tsc | tail; npx eslint . | tail; npm test | tail', '3 passed', false], ['npm test; echo $?; ruff check . | tail', '3 passed\n0\nAll checks passed!', false]] as const) assert.equal(isOpen(checkOf(line), text), open, `${line}: ${text}`)
  // Of a long output only the start is there.
  const long = (text: string): string => `<persisted-output>\nOutput too large (120KB). Full output saved to: /x/a.txt\n\nPreview (first 2KB):\n${text}\n...\n</persisted-output>`
  for (const [line, open] of [['sh run_checks.sh; echo exit=$?', true], ['sh run_checks.sh', false]] as const) assert.equal(isOpen(checkOf(line), long('3 passed')), open, line)
  // And of one that Claude Code's transcript holds whole, the middle isn't read.
  const row = 'test_a.py::test_b PASSED\n'
  for (const [text, open] of [[`${row.repeat(3_000)}1 failed, 3 passed`, true], [`1 failed, 3 passed\n${row.repeat(3_000)}`, true], [`${row.repeat(3_000)}3 passed`, false]] as const) assert.equal(isOpen(checkOf('npm test; echo done'), text), open, text.slice(-60))
  for (const [text, id] of [['Command running in background with ID: b0f9. Output is being written to: /t/b0f9.output', 'b0f9'], ['Command was manually backgrounded by user with ID: b1', 'b1'], ['Command was moved to the background (ID: b2)', 'b2'],
    ['1..1\n# fail 0\nCommand did not complete within its 120s timeout and was moved to the background (ID: b3). Output is being written to: /t/b3.output', 'b3']] as const) {
    assert.equal(isOpen(checkOf('npm test'), text), true, text)
    assert.equal(verdictOf('npm test', text)?.away, id)
  }
  assert.equal(verdictOf('npm test', '3 passed')?.away, null)
})

// What node --test, make 3.81, just and unittest print here is their own, and the rest is typed.
test('a count of fewer passed than there are, a row with a cross and a tool\'s help in place of a run show no pass', () => {
  const tail = 'npm test 2>&1 | tail -20'
  const makeHelp = '  -N OPTION, --NeXT-option=OPTION\n                              Turn on value of NeXT OPTION.\n\nThis program built for i386-apple-darwin11.3.0\nReport bugs to <bug-make@gnu.org>'
  for (const text of ['Passed: 1/2', '1 of 2 tests passed', '3 out of 5 passed', '1 test out of 2 passed', '1 passed out of 2', 'passed 1 of 2', 'OK: 1/2', '1/2 (50%) tests passed', 'Tests passed: 1/2 (50%)', '1,234 of 2,000 tests passed', '0 of 2 passed', 'Unit: 1/2 passed\nE2E: 2/2 passed', '2/2 lint checks passed\n1/2 tests passed',
    '2 not passed', '3 passed, 2 not passed', '2 tests not passed\n3 passed', '\u2717 b', '\u2713 a\n\u2717 b\n1 passed', '  \u2715 adds (3 ms)\n1 passed', '\u274C Failed: 10\n3 passed', 'Executed 2 out of 2 tests: 1 test passes and 1 fails locally.',
    '# tests 1\n# suites 0\n# pass 0\n# fail 0\n# cancelled 1', '# pass 0\n# fail 0', '\u2139 pass 0\n\u2139 fail 0']) assert.equal(isOpen(checkOf(tail), text), true, text)
  for (const text of ['2 of 2 passed', 'Passed: 2/2', '2/2 passed', '10/10 (100%) tests passed', '2 out of 2 tests passed', '5 passed, 0 not passed', '1/2 passed\n2/2 passed', 'step 1/2 passed\nstep 2/2 passed\n2 passed', 'Attempt 1 of 3 passed\n3 passed', 'Executed 1 out of 2 tests: 2 tests pass.',
    '[1/2] building\n[2/2] testing\n3 passed', 'Running 1/2 of the suite\nAll tests passed', '3 passed (1/2 workers)', '10/10 tests passed in 1/2 s', '..   65 / 130 ( 50%)\n..  130 / 130 (100%)\n\nOK (130 tests, 200 assertions)', '1/2 Test #1: a ....   Passed    0.01 sec\n2/2 Test #2: b ....   Passed    0.01 sec\n\n100% tests passed, 0 tests failed out of 2',
    '2026/12/25 3 tests passed', '12/25/2026 all tests passed', '3 passed on 12/25', 'tested v1.2/3.4: 3 passed', 'node 20.1/x64\n3 passed', 'src/1/2 ok\n3 passed', 'Book 1/2\n3 passed', '\u2705 Passed: 5\n\u274C Failed: 0', '\u2717 0 failed\n5 passed', '\u2716 3 problems (0 errors, 3 warnings)', '# pass 10\n# fail 0', '----\nRan 2 tests in 0.000s\n\nOK']) assert.equal(isOpen(checkOf(tail), text), false, text)
  // An exit code that is seen decides, and `!` turns it round.
  for (const [line, text, open] of [['npm test', 'Passed: 1/2\n\u2717 b\n2 not passed', false], ['npm test 2>&1 | tail; echo "code ${PIPESTATUS[0]}"', 'Passed: 1/2\n\u2717 b\n2 not passed\ncode 0', false], ['! npm test', '1 failed, 1 passed', true], ['if ! npm test; then echo broken; fi', 'Passed: 1/2', true], ['! npm test', '2 passed', false],
    ['make test -x 2>&1 | tail -5', makeHelp, true], ['make test -x 2>&1 | tail -1', 'Report bugs to <bug-make@gnu.org>', true], ['make test -x 2>&1 | head -40 | tail -3', 'Usage: make [options] [target] ...', true], ['just --nope test 2>&1 | tail -5', "  tip: to pass '--nope' as a value, use '-- --nope'\n\nUsage: just --one [ARGUMENTS]...\n\nFor more information, try '--help'.", true],
    ['make test 2>&1 | tail -5', 'cc -o x x.c\n./x', false], ['make test 2>&1 | tail -5', './x\nUsage: x FILE', false]] as const) assert.equal(isOpen(checkOf(line), text), open, `${line}: ${text}`)
})

// The rows of tools below are typed after each tool's own form.
test('a total in the row of what passed shows no pass where some are missing that were not skipped, nor does a count of what timed out', () => {
  const tail = 'npm test 2>&1 | tail -20'
  for (const text of ['3 passed, 4 total', 'Total: 4, Passed: 3', '4 tests, 3 passed', '2 passed, 1 timed out', 'Tests:       3 passed, 4 total', 'Tests:       1 skipped, 2 passed, 4 total', 'Test Suites: 1 passed, 1 of 2 total', '      Tests  3 passed (4)', '      Tests  3 passed (4)  \nDone', '3 passed (4 total)', '4 tests run: 3 passed, 0 skipped',
    '     Summary [   0.1s] 4 tests run: 3 passed, 1 timed out, 0 skipped', 'Passed!  - Failed:     0, Passed:     3, Skipped:     0, Total:     4, Duration: 4 ms', 'Test summary: total: 4, failed: 0, succeeded: 3, skipped: 0, duration: 1.2s', '4 scenarios (3 passed)', 'Tasks:    3 successful, 4 total', 'Total tests run: 4, Passes: 3, Failures: 0, Skips: 0',
    'Done. PASS=3 WARN=0 ERROR=0 SKIP=0 TOTAL=4', '1,200 passed, 1,234 total', '4 total, 3 passed', 'Tests: 4, Passed: 3', '3 passed\n1 timed out', '1 test timed out\n3 passed', 'Passed: 3, Timed out: 1', '3 passed, 1 crashed', 'Unit: 3 passed, 4 total\nE2E: 2 passed, 2 total', '3 tests passed, 1 did not run, 4 total', '1/3 tests passed; 1 skipped'])
    assert.equal(isOpen(checkOf(tail), text), true, text)
  for (const text of ['Tests: 1 skipped, 3 passed, 4 total', 'Tests:       1 skipped, 1 todo, 3 passed, 5 total', 'Test Suites: 1 skipped, 2 passed, 2 of 3 total\nTests:       5 skipped, 3 passed, 8 total\nSnapshots:   1 written, 2 passed, 3 total', 'Snapshots:   1 obsolete, 1 updated, 2 passed, 3 total\nTests:       3 passed, 3 total', '      Tests  3 passed | 1 skipped | 1 todo (5)',
    '3 passed, 3 total', 'Total: 3, Passed: 3', '3 tests, 3 passed', 'Passed!  - Failed:     0, Passed:     3, Skipped:     1, Total:     4, Duration: 4 ms', 'Test summary: total: 4, failed: 0, succeeded: 3, skipped: 1, duration: 1.2s', '[info] Passed: Total 5, Failed 0, Errors 0, Passed 4, Skipped 1',
    'Total tests run: 4, Passes: 3, Failures: 0, Skips: 1', 'Total tests run: 5, Passes: 4, Failures: 0, Skips: 0, Retries: 1', 'Test Count: 6, Passed: 3, Failed: 0, Warnings: 1, Inconclusive: 1, Skipped: 1', 'Done. PASS=3 WARN=0 ERROR=0 SKIP=1 NO-OP=1 TOTAL=5', '4 tests, 3 passed, 1 warning, 0 failures, 0 exceptions', '4 tests, 3 passed, 0 warnings, 0 failures, 1 exception',
    '4 tests, 3 passed, 0 failed, 1 skipped', '4 critical tests, 4 passed, 0 failed\n4 tests total, 4 passed, 0 failed', '4 tests run: 4 passed, 1 skipped', '     Summary [   0.1s] 4 tests run: 4 passed (1 timed out), 3 skipped', '     Summary [   0.1s] 4 tests run: 4 passed (1 slow, 1 flaky), 0 skipped', 'Test run with 4 tests in 1 suite passed after 0.001 seconds.\n4 passed',
    'ok | 3 passed (4 steps) | 0 failed (2ms)', 'Tests:    3 passed (4 assertions)', 'Tests:    10 deprecated, 3 passed (4 assertions)', '4 scenarios (1 skipped, 3 passed)\n12 steps (2 skipped, 10 passed)', '4 examples (3 passed, 1 pending)', 'test cases: 4 | 3 passed | 1 skipped', '[doctest] test cases: 3 | 3 passed | 0 failed | 1 skipped',
    'Ran 1 test suite in 5ms: 3 tests passed, 0 failed, 1 skipped (4 total tests)', 'Executed 1 out of 4 tests: 3 tests pass and 1 was skipped.', '3 of 4 tests passed, 1 skipped', 'TOTAL: 4 SUCCESS', 'Test result: OK. Total tests: 4; passed: 4; failed: 0', 'Specs:   1 passed, 0 failed, 1 total\nTests:   3 passed, 0 failed, 1 ignored, 4 total', 'Tasks:    4 successful, 4 total\nCached:    0 cached, 4 total',
    'Spec Files:\t 1 passed, 1 retries, 1 total (100% completed) in 00:00:03', '4 test cases: 1 skipped, 3 succeeded in 00:00:01', '3 tests passed. 0 tests failed. 5 tests ignored.', '3 passed, 1 deselected, 1 xfailed, 1 xpassed in 0.1s', 'Totals: 4 passed, 0 failed, 1 skipped, 0 blacklisted, 5ms', '100% tests passed, 0 tests failed out of 4', 'Total: 1,234, Passed: 1,234', 'attempt 1 timed out, trying again\n3 passed', 'request 1 timed out\n3 passed in 0.2s', '3 passed, total 4.2 s', '3 passed, total: 4:05', '3 passed in 5s, 4 tests per file',
    'Tests: 3 passed, 4 total\nTests: 4 passed, 4 total', '3 passed, 0 timed out', '4 suites, 10 passed', '3 passed in 4 files', '3 checks passed for 4 tests in the plan'])
    assert.equal(isOpen(checkOf(tail), text), false, text)
  assert.equal(isOpen(checkOf('npm test'), '3 passed, 4 total'), false, 'an exit code that is seen decides')
})

// Minitest, RSpec and unittest printed theirs here, and each other row is put together from the format strings in its tool's own source.
test('the row by which a tool says that its run was cut off, or counts what timed out beside no failure, shows no pass, wherever it stands', () => {
  const meson = (...counts: string[]): string => ['Ok:                 2   ', ...counts, '', 'Full log written to /w/build/meson-logs/testlog.txt'].join('\n')
  const [none, vstest, platform] = ['Fail:               0   ', 'Total tests: Unknown\n     Passed: 5\n Total time: 1.2345 Seconds', '\n  total: 5\n  failed: 0\n  succeeded: 5\n  skipped: 0\n  duration: 1s 20ms']
  const passed = (file: string): string => `Passed!  - Failed:     0, Passed:     5, Skipped:     0, Total:     5, Duration: 12 ms - ${file} (net10.0)`
  const scala = (aborted: number): string => `[info] Total number of tests run: 3\n[info] Suites: completed 2, aborted ${aborted}\n[info] Tests: succeeded 3, failed 0, canceled 0, ignored 0, pending 0`
  const behave = (left: string): string => `1 feature passed, 0 failed, ${left}\n3 scenarios passed, 0 failed, ${left}\n5 steps passed, 0 failed, 0 skipped\nTook 0min 0.001s`
  for (const [tool, ...texts] of [
    ['meson test -C build', `3/3 c        TIMEOUT        30.02s   killed by signal 15 SIGTERM\n\n${meson(none, 'Timeout:            1   ')}`, meson(none, 'Unexpected Pass:    1   '), meson('Expected Fail:      1   ', none, 'Unexpected Pass:    0   ', 'Skipped:            0   ', 'Timeout:           12   ')],
    ['make check', '# TOTAL: 3\n# PASS:  2\n# SKIP:  0\n# XFAIL: 0\n# FAIL:  0\n# XPASS: 1\n# ERROR: 0'],
    ['ninja -C build test', meson(none, 'Timeout:            1   '), '[2/3] cc -c a.c\nninja: build stopped: interrupted by user.'],
    ['dotnet test', `Test Run Aborted.\n${vstest}`, `Test Run Canceled.\n${vstest}`, `Test Run Aborted with error System.Exception: x.\n${vstest}`, vstest, `${passed('a.dll')}\nTest Run Aborted.\n${passed('b.dll')}`,
      '/w/a.csproj : error TESTRUNCANCEL: Test Run Canceled.\nTest summary: total: 5, failed: 0, succeeded: 5, skipped: 0, duration: 1.2s',
      `Test run summary: Aborted${platform}`, `Test run summary: Aborted - bin/x.dll (net10.0|x64)${platform}`, `Test run summary: Minimum expected tests policy violation, tests ran 5, minimum expected 9${platform}`, `Test run summary: Failed!\n  error: 1\n${platform}`, `  error: 1\n${platform}`],
    ['pytest', 'Tests pass, but maximum allowed warnings exceeded: 4 > 0\n===== 3 passed, 4 warnings in 1.02s =====', '!!!!!!! _pytest.outcomes.Exit: x !!!!!!!\n===== 3 passed in 1.02s ====='],
    ['npx jest', 'Tests:       3 passed, 3 total\nTime:        1.2 s\nTest run was interrupted.', 'web:test: Test run was interrupted.\napi:test: Tests:       3 passed, 3 total'],
    ['npx vitest run', ' Test Files  1 passed (1)\n      Tests  3 passed (3)\n      Leaks  2 leaks\n   Start at  21:37:00', ' Test Files  1 passed (1)\n      Tests  3 passed (3)\n     Errors  1 error\n   Start at  21:37:00'],
    ['npx playwright test', '\u00B7\u00B7\u00B7\n\n  1 interrupted\n    a.spec.ts:3:1 \u203A a\n  3 passed (1.2s)', '\u00B7\u00B7\u00B7\n\n  2 did not run\n  3 passed (1.2s)', '\n  3 passed (1.2s)\n  1 error was not a part of any test, see above for details'],
    ['bundle exec rspec', '.\nRSpec is shutting down and will print the summary report... Interrupt again to force quit (warning: at_exit hooks will be skipped if you force quit).\n.\n\nFinished in 0.31497 seconds (files took 0.16864 seconds to load)\n2 examples, 0 failures', '3 examples, 0 failures, 1 error occurred outside of examples'],
    ['rake test', '.Interrupted. Exiting...\n\n\nFinished in 0.006072s, 164.6904 runs/s, 164.6904 assertions/s.\n\n1 runs, 1 assertions, 0 failures, 0 errors, 0 skips'],
    ['cargo nextest run', '     Summary [   0.105s] 3/5 tests run: 3 passed, 0 skipped\nwarning: 2/5 tests were not run due to interrupt', '     Summary [   0.105s] 3/5 stress run iterations: 3 passed; cancelled due to interrupt', '     Summary [   0.105s] 4 tests run: 3 passed, 1 exec failed, 0 skipped'],
    ['nox', 'nox > Ran 2 sessions in 3 seconds:\nnox > * lint: failed\nnox > * tests: success', 'nox > Ran 2 sessions in 3 seconds:\nnox > * lint: aborted (x) in 1 second\nnox > * tests: success'],
    ['behave', `ABORTED: KeyboardInterrupt\n\n${behave('0 skipped, 1 untested')}`, behave('1 hook_error, 0 skipped'), behave('1 cleanup_error, 0 skipped')],
    ['npx jasmine', '3 specs, 0 failures\nFinished in 0.01 seconds\nIncomplete: fit() or fdescribe() was found'],
    ['npx ava', '  3 tests passed\n  1 test remained pending after a timeout', '  3 tests passed\n  1 unhandled rejection'],
    ['mix test', 'Aborting test suite, showing results so far...\n\nFinished in 0.02 seconds\nResult: 3 passed'],
    ['sbt test', scala(1), `[info] *** RUN ABORTED ***\n${scala(0)}`, `[info] Run aborted.\n${scala(0)}`, `${scala(1)}\n[info] *** 1 SUITE ABORTED ***\n${scala(0)}`],
  ] as const) for (const text of texts) {
    assert.equal(isOpen(checkOf(`${tool} | tail -20`), text), true, `${tool}: ${text}`)
    assert.equal(isOpen(checkOf(tool), text), false, `${tool}: its exit code says it passed`)
  }
  for (const [tool, ...texts] of [
    // Meson printed every count, 0 too, up to 1.7.
    ['meson test -C build', `1/2 timeout        OK              0.01s\n\n${meson(none)}`, meson('Expected Fail:      0   ', none, 'Unexpected Pass:    0   ', 'Skipped:            0   ', 'Timeout:            0   '), meson('Expected Fail:      1   ', none, 'Skipped:            1   ', 'Ignored:            1   ')],
    ['dotnet test', 'Test Run Successful.\nTotal tests: 5\n     Passed: 5\n Total time: 1.2345 Seconds', passed('a.dll'), `Test run summary: Passed! - bin/x.dll (net10.0|x64)${platform}`],
    ['npx vitest run', ' Test Files  1 passed (1)\n      Tests  3 passed (3)\nType Errors  no errors\n   Start at  21:37:00'],
    ['python3 -m unittest', '.xs\n----------------------------------------------------------------------\nRan 3 tests in 0.001s\n\nOK (skipped=1, expected failures=1)'],
    ['cargo nextest run', '     Summary [   0.105s] 5/5 stress run iterations: 5 passed', '     Summary [   0.105s] 4 tests run: 4 passed (1 slow, 1 flaky, 1 leaky), 0 skipped'],
    ['nox', 'nox > Ran 2 sessions in 3 seconds:\nnox > * lint: skipped (Python 3.9 not found)\nnox > * tests: success'],
    ['behave', behave('0 skipped')], ['npx jasmine', '3 specs, 0 failures\nFinished in 0.01 seconds'], ['sbt test', `[info] Run completed in 1 second.\n${scala(0)}\n[info] All tests passed.`],
    // A test can log such words.
    ['npm test', 'Timeout: 30\n3 passed', 'Interrupted: trying again\n3 passed', 'the test run was aborted, as it should be\n3 passed', 'upload aborted\n3 passed', 'Summary: 1/2 parts\n3 passed'],
  ] as const) for (const text of texts) assert.equal(isOpen(checkOf(`${tool} | tail -20`), text), false, `${tool}: ${text}`)
  assert.equal(isOpen(checkOf('dotnet test | tail; echo "code ${PIPESTATUS[0]}"'), `Test Run Aborted.\n${vstest}\ncode 0`), false, 'an exit code that is seen decides')
})

test('what a line prints for a code of 0 shows no pass of a check behind `!` or with a flag that keeps its code at 0', () => {
  for (const [line, text, open] of [['! npm test >/dev/null 2>&1; echo $?', '0', true], ['! npm test && echo OK', 'OK', true], ['! npm run lint; echo "code $?"', 'code 0', true], ['if ! npm test >/dev/null 2>&1; then echo broken; fi', 'broken', true], ['if ! npm test; then echo broken; fi; echo $?', '3 passed\n0', false],
    ['ruff check --exit-zero . > o.txt; echo $?', '0', true], ['ruff check --exit-zero . >o.txt && echo OK', 'OK', true], ['pylint --exit-zero src; echo $?', 'a.py:1:0: C0114: Missing module docstring\n0', true], ['pylint --exit-zero src | tail -3; echo "code ${PIPESTATUS[0]}"', 'code 0', true],
    ['ruff check --exit-zero .; echo $?', 'ruff failed\n2', true],
    // The output's own count or line decides then, as in any line that hides the code, and so it does where `!` shows that the check passed.
    ['ruff check --exit-zero .; echo $?', 'All checks passed!\n0', false], ['ruff check --exit-zero . && echo OK', 'Found 1 error.\nOK', true], ['! npm test; echo $?', '3 passed\n1', false], ['! npm test; echo $?', '1 failed, 3 passed\n0', true],
    // A pipe keeps each command's code as it was, which bash 3.2 and zsh 5.9 showed for `! false | cat`.
    ['! npm run lint | tail -3; echo "code ${PIPESTATUS[0]}"', 'compiled\ncode 0', false], ['! npm run lint | tail -3; echo "code ${PIPESTATUS[0]}"', 'compiled\ncode 1', true]] as const) assert.equal(isOpen(checkOf(line), text), open, `${line}: ${text}`)
})

// Jest 30 printed these, without its rows on files where it finds that an agent runs it.
test('a Jest run with nothing but `todo` tests checked nothing, though Jest counts its files as passed', () => {
  const summary = (suites: string, tests: string): string => `Test Suites: ${suites}\nTests:       ${tests}\nSnapshots:   0 total\nTime:        1.186 s\nRan all test suites.`
  const [plain, piped] = [checkOf('npx jest'), checkOf('npx jest 2>&1 | tail -20')]
  const todo = summary('1 passed, 1 total', '2 todo, 2 total')
  for (const text of [todo, `PASS todo/a.test.js\n  \u270E todo a\n  \u270E todo b\n\n${todo}`, `PASS web b src/a.test.tsx (5.2 s, 24 MB heap size)\n\n${todo}`, `PASS two/a.test.js\n\n${summary('1 skipped, 1 passed, 1 of 2 total', '1 skipped, 1 todo, 2 total')}`]) {
    for (const own of [text, text.replaceAll('\n', '\r\n')]) for (const check of [plain, piped]) assert.equal(neverRan(check, own), true, own)
  }
  // One test that ran is enough, also in another package, and a file that Jest couldn't load is a failure Claude knows of.
  const real = summary('1 passed, 1 total', '1 todo, 1 passed, 2 total')
  for (const text of [real, `PASS real/a.test.js\n\n${real}`, `${todo}\n\n${real}`, `FAIL b.test.js\n  \u25CF Test suite failed to run\n\nPASS a.test.js\n\n${summary('1 failed, 1 passed, 2 total', '1 todo, 1 total')}`, summary('1 failed, 1 passed, 2 total', '1 todo, 1 total')]) {
    assert.equal(neverRan(plain, text), false, text)
  }
  // Where the line cuts Jest's row of tests off, the row of a file tells that they ran, whatever a test is called.
  assert.equal(neverRan(checkOf('npx jest --verbose 2>&1 | head -3'), 'PASS src/find.test.js\n  \u2713 says that no files were found (3 ms)\n  \u2713 finds one'), false)
})

// Node 22.22.3 printed these for files of skipped tests, of `todo` ones and of both, in each of its two forms.
test('a Node run that tested nothing shows no pass, whether its tests were skipped or are still to do, and also where `tail` cuts off that none passed', () => {
  const summary = (mark: string, tests: number, pass: number, skipped: number, todo: number, suites = 0) =>
    ['tests', 'suites', 'pass', 'fail', 'cancelled', 'skipped', 'todo', 'duration_ms'].map((name, n) => `${mark} ${name} ${[tests, suites, pass, 0, 0, skipped, todo, 44.99][n]}`).join('\n')
  const [line, cut] = [checkOf('node --test x.test.mjs'), checkOf('node --test x.test.mjs 2>&1 | tail -5')]
  const last = (text: string) => text.split('\n').slice(-5).join('\n')
  const rows = '  ---\n  duration_ms: 0.073083\n  type: \'test\'\n  ...\n'
  for (const text of [`TAP version 13\n# Subtest: later\nnot ok 1 - later # TODO\n${rows}# Subtest: named only\nok 2 - named only # TODO soon\n${rows}1..2\n${summary('#', 2, 0, 0, 2)}`,
    `\u2716 later (0.412916ms) # TODO\n\u2714 named only (0.073625ms) # soon\n${summary('\u2139', 2, 0, 0, 2)}\n\n\u2716 failing tests:\n\ntest at todo.test.mjs:2:1\n\u2716 later (0.412916ms) # TODO\n  Error: x`,
    `TAP version 13\n# Subtest: s\n    # Subtest: later\n    ok 1 - later # TODO\n      ---\n      duration_ms: 0.303\n      ...\n    # Subtest: no\n    ok 2 - no # SKIP\n      ---\n      duration_ms: 0.046417\n      ...\n    1..2\nok 1 - s\n${rows}1..1\n${summary('#', 2, 0, 1, 1, 1)}`,
    `\u25B6 s\n  \u2714 later (0.255208ms) # TODO\n  \uFE63 no (0.044542ms) # SKIP\n\u2714 s (0.767417ms)\n${summary('\u2139', 2, 0, 1, 1, 1)}`]) assert.equal(neverRan(line, text), true, text)
  for (const mark of ['#', '\u2139']) {
    for (const [skipped, todo] of [[2, 0], [0, 2], [1, 1]] as const) assert.equal(isOpen(cut, last(summary(mark, 2, 0, skipped, todo))), true, `${mark} ${skipped} ${todo}`)
    // One that tested something goes on counting, also where another's summary above it is cut.
    for (const text of [last(summary(mark, 3, 3, 0, 0)), summary(mark, 5, 3, 1, 1), summary(mark, 5, 3, 1, 1).split('\n').slice(2).join('\n'), `${last(summary(mark, 2, 1, 1, 0))}\n${summary(mark, 3, 3, 0, 0)}`]) assert.deepEqual([neverRan(cut, text), isOpen(cut, text)], [false, false], text)
    assert.deepEqual([neverRan(line, summary(mark, 5, 3, 1, 1)), isOpen(line, last(summary(mark, 3, 1, 1, 1)))], [false, false], 'an exit code that is seen decides')
  }
})

test('a check behind `||` counts only where its output shows that it ran and passed', () => {
  const says = (line: string, text: string) => isOpen(checkOf(line), text)
  for (const line of ['foo || npm test', 'foo ||\n npm test', 'foo || # why\n npm test', 'foo && bar || npm test', 'foo || bash -c "npm test"', 'bash -c "foo || npm test"', 'foo || (cd a && npm test)', 'foo || (bar; npm test)', '(foo || npm test) && bar', 'foo || npm test && bar', 'foo || make test', 'foo || npx tsc --noEmit', 'foo || npm test; echo $?']) {
    for (const text of ['', 'foo is there', '0']) assert.equal(says(line, text), true, `${line}: ${text}`)
    assert.equal(says(line, line.includes('tsc') ? 'No errors found' : '3 passed'), false, line)
  }
  assert.equal(says('foo || npm run lint', '> x@1.0.0 lint\n> eslint .'), false, 'npm names what it ran')
  // Here the exit code still says that the check ran.
  for (const line of ['npm test', 'foo && npm test', 'foo; npm test', 'foo || bar; npm test', 'foo || bar\nnpm test', 'foo || bar && npm test', '(foo || bar) && npm test', '(foo || bar)\nnpm test', 'foo || (bar; baz) && npm test', '[ -d node_modules ] || npm ci && npm test', 'cd app || exit 1; npm test', 'x=$(foo || bar) && npm test', 'foo | bar && npm test', 'foo || npm run lint && npm test'])
    for (const text of ['', 'done']) assert.equal(says(line, text), false, `${line}: ${text}`)
})

/** Lines that people and agents write each day, each with what it prints where all went well. */
const EVERYDAY: readonly (readonly [line: string, output: string, tool?: string])[] = [
  ['cd web && npm test', ''], ['npm test 2>&1 | tail -20', '3 passed'], ['cd web && npx tsc --noEmit 2>&1 | tail -20', ''], ['[ -d web ] && make test', ''], ['[ -d web ] && cd web && npx tsc --noEmit | tail -20', ''], ['[ -d web ] && npx tsc --noEmit || exit 1', ''], ['{ [ -d web ] && npx tsc --noEmit; }', ''],
  ['[ -f a ] && npm run lint; echo $?', '0'], ['command -v node > /dev/null && npm run lint && echo ok; ls', 'ok'], ['[ -d node_modules ] || npm ci; npm test', ''], ['test -f a || exit 1; npx tsc --noEmit', ''], ['set -e; cd web; npm test; echo done', '3 passed\ndone'], ['set -euo pipefail\ncd web\nnpx tsc --noEmit\nnpm test', '3 passed'],
  ['if npm test; then echo ok; fi', '3 passed\nok'], ['if npm run lint; then echo ok; else echo broken; fi', 'ok'], ['if [ -d web ]; then npm test; fi', '3 passed'], ['if [ -d web ]; then npm run lint; echo "exit=$?"; fi', 'exit=0'], ['if [ -d web ]; then cd web; fi; npx tsc --noEmit', ''], ['if [ -f a ]; then npm run lint; fi', '> x@1.0.0 lint\n> eslint .'],
  ['bash -c "cd web && npm test"', ''], ['bash -c "npm test 2>&1 | tail -5"', '3 passed'], ['bash -c "npm test; echo done" | tail -20', '3 passed\ndone'], ['(cd web && npm test) 2>&1 | tail -20', '3 passed'], ['{ npm test; echo done; } | tail -5', '3 passed\ndone'], ['(npm test) | grep -E "passed|failed"', '3 passed'],
  ['for i in 1 2 3; do npm test 2>&1 | tail -3; done', '3 passed\n3 passed\n3 passed'], ['for p in web api; do npx tsc --noEmit -p $p; done', ''], ['for f in scripts/*.sh; do shellcheck "$f" || exit 1; done', ''], ['for p in web api; do npm --prefix $p test || exit 1; done', '3 passed\n4 passed'], ['for p in $(ls); do npm --prefix $p test; done | tail -40', '3 passed\n4 passed'],
  ['for p in web api; do npm --prefix $p test > /dev/null 2>&1 && echo PASS || echo FAIL; done', 'PASS\nPASS'], ['for p in web api; do npm --prefix $p test > /dev/null; echo "exit $?"; done', 'exit 0\nexit 0'], ['for i in 1 2 3; do npm ci && break; done; npm test', ''], ['until curl -s localhost; do sleep 1; done; npm test', ''], ['while true; do npm test && break; sleep 9; done', '3 passed'],
  ["npm test 2>&1 | sed 's/\\x1b\\[[0-9;]*m//g' | grep -E 'passed|failed'", '3 passed'], ['npm test | tr -d x | grep -E "passed|failed" | grep -iv duration', '3 passed'], ['npm test | grep -v warn | tail -20', '3 passed'], ["node --test | grep -E 'pass|fail' | tr '\\n' ' '", 'ℹ pass 9 ℹ fail 0 '], ["node --test | grep -E 'pass|fail' | paste -sd' ' -", '# pass 9 # fail 0'], ['out=$(npm test 2>&1); echo "$out" | tail -20', '3 passed'], ['npm test; now=$(date); echo "$now" | head -1', '3 passed'],
  // What a line prints of the log that the check went to, by itself or inside other words.
  ['npm test > o 2>&1; echo "unit: $(tail -2 o)"', 'unit: 3 passed'], ['npm test > o 2>&1; echo "rc=$? $(tail -2 o)"; git log --oneline | head -3', 'rc=0 3 passed\nabc x'], ['npm test > o 2>&1; echo "$(grep -E "passed|failed" o | tr -d x)"', '3 passed'], ['npm test > o 2>&1; r=$(tail -2 o); echo "$r"', '3 passed'],
  ['for p in web api; do npm --prefix $p test > o 2>&1; echo "$p $(tail -2 o)"; done', 'web 3 passed\napi 4 passed'], ['npm test > o 2>&1; (tail -2 o; echo done)', '3 passed\ndone'],
  // Of several looks at that log, one that shows the failures is enough.
  ['npm test > o 2>&1; grep -E "passed|failed" o; grep "not ok" o', '3 passed'], ['npm test > o 2>&1; echo "$(grep -E "passed|failed" o) in $(grep Time o)"', '3 passed in 2 s'],
  ['make -k test', ''], ['mvn -fae test', ''], ['make -j4 -C lib test', ''], ['npm test; echo exit=$?; ls; echo exit=$?', '3 passed\nexit=0\na\nexit=0'],
  ['Set-Location web; npm test', '', 'PowerShell'], ['Set-Location web; if ($?) { npm test }', '', 'PowerShell'], ['npm run build; if ($LASTEXITCODE -eq 0) { npx tsc --noEmit }', '', 'PowerShell'], ['npm test 2>&1 | Select-Object -Last 20', '3 passed', 'PowerShell'], ['if (Test-Path web) { npm test }', '3 passed', 'PowerShell'],
]
const passes = ([line, output, tool]: readonly [line: string, output: string, tool?: string]): boolean => {
  const verdict = verdictOf(line, output, false, {}, tool)
  assert.ok(verdict, line)
  return verdict.isPassed
}

test('the lines of each day count where all went well, and none does where its output counts a failure', () => {
  for (const one of EVERYDAY) assert.equal(passes(one), true, one.join(': '))
  for (const [line, output, tool] of EVERYDAY) if (/passed/.test(output)) assert.equal(passes([line, output.replace('3 passed', '1 failed, 2 passed'), tool]), false, line)
})

test('a check that the line may have left out counts only where its output shows a pass', () => {
  for (const line of ['if [ -f a ]; then make test; fi', 'if [ -f a ]; then npx tsc --noEmit; fi', 'if a; then b; elif c; then make test; fi', 'if a; then b; else make test; fi', 'if [ -f a ]; then cd web\n make test\nfi', 'if [ -f a ]; then { cd web; make test; }; fi', 'if [ -f a ]; then (cd web && npx tsc --noEmit); fi', "if [ -f a ]; then bash -c 'make test'; fi", 'if [ -f a ]; then make test; fi; echo $?',
    'for f in $(ls); do make test; done', 'for f in $FILES; do npx tsc -p $f; done', 'for f in `ls`; do shellcheck "$f"; done', 'for f; do shellcheck "$f"; done', 'ls | while read f; do shellcheck "$f"; done', 'while read f; do make test; done < list', 'for f in a b; do [ -f $f ] || continue; npx tsc -p $f; done',
    '[ -f a ] && make test; true', 'ls a 2>/dev/null && make test; true', 'stat a >/dev/null 2>&1 && npx tsc --noEmit; true', '[ -f a ] && npx tsc --noEmit || true', '[ -f a ] && { cd web; make test; }; true', 'test -f a && (cd web && make test); true', 'command -v ruff > /dev/null && make lint; echo $?; true', "bash -c '[ -f a ] && make test'; true", 'grep -q x a && make test\ntrue', 'if [ -f a ] && npx tsc --noEmit; then true; fi',
    '[ -f a ] || exit 0; make test', 'if [ ! -f a ]; then exit 0; fi; make test', '[ -f a ] || { echo none; exit 0; }; make test', 'case "$1" in a) make test;; esac', 'for p in a b; do case $p in web) make test;; esac; done', 'if true; then case "$1" in a|b) make test;; esac; fi', '{ case "$1" in a) npx tsc --noEmit;; esac; }', 'foo || bash -c "make test; true"', 'foo || { cd web; make test; }']) {
    assert.equal(passes([line, '']), false, line)
    assert.equal(passes([line, '3 passed']), true, line)
  }
  for (const line of ['if (Test-Path a) { npm test }', 'if (Test-Path a) { cd web; npm test }', 'foreach ($p in $all) { npx tsc -p $p }', 'npm run build; if ($LASTEXITCODE -ne 0) { npm test }']) for (const [output, isPassed] of [['', false], ['3 passed', true]] as const) assert.equal(passes([line, output, 'PowerShell']), isPassed, line)
})

test('what stands behind a loop, brackets or a shell of its own, and each filter of a pipe, can hide a failure', () => {
  for (const [line, output] of [
    ['for p in a b c; do python3 -m unittest $p; done 2>&1 | head -10', '.\nRan 1 test in 0.0s\n\nOK'], ['for p in a b; do python3 -m unittest $p; done 2>&1 | tail -4', '-----\nRan 1 test in 0.0s\n\nOK'], ['(cd web; npm test; echo done) | head -20', '3 passed'], ['{ npm test; } 2>&1 | head -20', '3 passed'], ['if true; then npm test; fi | head -5', '3 passed'],
    ['bash -c "npm test; echo done" | head -20', '3 passed'], ['bash -c "npm test 2>&1 | tail -50" | head -5', '3 passed'], ['docker compose exec web sh -c "go test ./...; echo done" 2>&1 | head -5', 'ok  \tx/a\t0.10s'], ['{ npm test; echo done; } | grep passed', '3 passed'], ['npm test | (cat; head -3)', '3 passed'], ['(npx tsc; pytest -q) | tail -3', '..\n\n3 passed in 0.1s'],
    ['node --test | grep pass | grep -v duration', '# pass 3'], ['npm test | grep -E "passed|failed" | grep passed', '3 passed'], ['npm test | grep -v FAILED', '3 passed'], ['npm test | sed -n 1,5p | grep -E "passed|failed"', '3 passed'], ["npm test | sed -e 's/a//' -e '/b/d' | grep fail", '3 passed'],
    // Node's summary put on one row.
    ["node --test | grep -E '^. (pass|fail)|^✖' | tr '\\n' ' '", 'ℹ pass 9 ℹ fail 3 '], ["node --test | grep -E '^. (pass|fail)|^✖' | tr '\\n' ' '", 'ℹ pass 9 ℹ fail 3 ✖ a test (3ms) '], ["node --test | grep -E '^# ' | paste -sd' ' -", '# tests 12 # pass 9 # fail 3 # cancelled 0'], ["node --test | grep -E 'pass|fail|cancel' | tr '\\n' ' '", 'ℹ pass 9 ℹ fail 0 ℹ cancelled 1 ℹ skipped 0 '],
    ['npm test | awk -v n=1 /pass/', '3 passed'], ['out=$(npm test 2>&1); echo "$out" | head -5', '3 passed'], ['npm test > o 2>&1; echo "$(tail -30 o)" | head -3', '3 passed'], ['npm test > o 2>&1; echo "$(grep passed o)"', '3 passed'], ['npm test > o 2>&1; grep passed o; grep Time o', '3 passed'], ['npm test > o 2>&1; (grep -E "passed|failed" o; grep Time o) | grep -v FAILED', '3 passed'], ['npm test > o 2>&1; (grep -E "passed|failed" o; grep Time o) | cat | grep passed', '3 passed'], ['npm test > o 2>&1; echo "$(grep -E "passed|failed" o) $(grep Time o)" | grep passed', '3 passed'], ['npm test > o 2>&1; cat a; grep passed o', '3 passed'], ['npm test > o 2>&1; (tail -30 o; echo) | grep passed', '3 passed'],
    // One round of a loop can fail and the next one pass.
    ['for p in a b; do npm --prefix $p test > /dev/null; echo $?; done', '1\n0'], ['for p in a b; do npm --prefix $p test > /dev/null && echo ok; done', 'ok'], ['for t in a b; do sh run_checks.sh $t; done', 'Segmentation fault\n3 passed'], ['npm test > /dev/null; echo exit=$?; npm run lint > /dev/null; echo exit=$?', 'exit=1\nexit=0'],
    ['(npm test | tail -3); echo ${PIPESTATUS[0]}', 'x\n0'], ["bash -c 'npm test | tail -5'; echo '3 passed'", 'compiled\n3 passed'],
  ] as const) assert.equal(passes([line, output]), false, `${line}: ${output}`)
})

test('an end of what several checks wrote to one file or variable can hide that the first of them failed', () => {
  const [jest, short] = ['Tests:       24 passed, 24 total\nSnapshots:   0 total\nTime:        0.5 s\nRan all test suites.', '3 passed']
  for (const line of [
    '(npm run lint; npm test) > o 2>&1; tail -4 o', 'npm run lint > o 2>&1; npm test >> o 2>&1; tail -4 o', '{ npm run lint; npm test; } > o 2>&1; tail -n 4 o', 'npm run lint > o 2>&1; npm test >> o 2>&1; cat o | tail -4', 'npm run lint > o 2>&1; npm test > o 2>&1; tail -4 o', 'npm run lint > a 2>&1; npm test > b 2>&1; cat a b | tail -4',
    'for d in a b; do (cd $d && npm test); done > o 2>&1; tail -4 o', 'for d in a b; do npm --prefix $d test >> o 2>&1; done; tail -4 o', 'bash -c "npm run lint; npm test" > o 2>&1; tail -4 o', '(npm run lint; npm test) 2>&1 | tee o > /dev/null; tail -4 o', 'npm run lint > "$LOG" 2>&1; npm test >> "$LOG" 2>&1; tail -4 "$LOG"',
    '(npm run lint; npm test) > o 2>&1; grep -E "fail|Snap" o; tail -4 o', '(npm run lint > a 2>&1; npm test > b 2>&1; cat a; cat b) | tail -4', 'if true; then npm run lint; npm test; fi > o 2>&1; tail -4 o', '(echo y | npm run lint; npm test) > o 2>&1; tail -4 o', '(npm run lint | cat | cat; npm test) > o 2>&1; tail -4 o',
    'OUT=$(npm run lint; npm test); echo "$OUT" | tail -4', 'OUT=$(npm run lint 2>&1); OUT+=$(npm test 2>&1); echo "$OUT" | tail -4', 'OUT=$(npm run lint 2>&1); OUT="$OUT $(npm test 2>&1)"; echo "$OUT" | tail -4', 'A=$(npm run lint 2>&1); B=$(npm test 2>&1); echo "$A $B" | tail -4',
    'for d in a b; do OUT+=$(npm --prefix $d test 2>&1); done; echo "$OUT" | tail -4', 'OUT=$(for d in a b; do npm --prefix $d test; done 2>&1); echo "$OUT" | tail -4',
    'npm run lint > o 2>&1; (npm test; echo "exit $?") >> o 2>&1; tail -4 o', 'R=$(npm run lint 2>&1); echo "$R" > o; npm test >> o 2>&1; tail -4 o', 'R=$(npm run lint 2>&1; npm test 2>&1); echo "$R" > o; tail -4 o', '{ bash -c "npm run lint; npm test"; } > o 2>&1; tail -4 o', 'npm run lint > o 2>&1; npm test >> ./o 2>&1; tail -4 o',
    'for i in 1 2; do (for d in a b; do cd $d; npm test; cd ..; done) > o 2>&1; tail -4 o; done', 'for i in 1 2; do for d in a b; do npm --prefix $d test > o 2>&1; done; tail -4 o; done', 'for i in 1 2; do R=$(for d in a b; do npm --prefix $d test; done 2>&1); echo "$R" | tail -4; done', 'for d in a b; do (. ./lint.sh; npm test) > o 2>&1; tail -4 o; done',
    'A=$(npm run lint 2>&1); B=$(npm test 2>&1); (echo "$A"; echo "$B") > o; tail -4 o', 'A=$(npm run lint 2>&1); B=$(npm test 2>&1); { echo "$A"; echo "$B"; } > o; tail -4 o', 'A=$(npm run lint 2>&1); B=$(npm test 2>&1); for r in "$A" "$B"; do echo "$r"; done > o; tail -4 o', 'A=$(npm run lint 2>&1); B=$(npm test 2>&1); R=$(echo "$A"; echo "$B"); echo "$R" | tail -4', 'A=$(npm run lint 2>&1); { echo "$A"; npm test; } > o 2>&1; tail -4 o', 'echo "$(npm run lint 2>&1)" > o; npm test >> o 2>&1; tail -4 o', 'echo "$(npm run lint 2>&1; npm test 2>&1)" > o; tail -4 o',
  ]) {
    assert.equal(passes([line, jest]), false, line)
    if (!/> o 2>&1; npm test > o|^if /.test(line)) assert.equal(passes([line.replace(/-(?:n )?4/, '-40'), jest]), true, `${line}, with room for all`)
  }
  // Each of these is shown by itself.
  for (const line of ['npm run lint > a 2>&1; npm test > b 2>&1; tail -4 a b', 'npm run lint > a 2>&1; tail -4 a; npm test > b 2>&1; tail -4 b', 'npm run lint > o 2>&1; tail -4 o; npm test > o 2>&1; tail -4 o', 'for d in a b; do npm --prefix $d test > o 2>&1; tail -4 o; done',
    'npm test > o 2>&1; tail -4 o', 'A=$(npm run lint 2>&1); B=$(npm test 2>&1); echo "$A" | tail -4; echo "$B" | tail -4', 'for d in a b; do OUT=$(npm --prefix $d test 2>&1); echo "$OUT" | tail -4; done',
    'for d in a b; do (cd $d && npm test) > $d.log 2>&1; tail -4 $d.log; done', 'for d in a b; do { cd $d; npm test; cd ..; } > $d.log 2>&1; tail -4 $d.log; done', 'for d in a b; do npm --prefix $d test > "$(basename $d).log" 2>&1; tail -4 "$(basename $d).log"; done', 'for d in a b; do OUT=$(cd $d && npm test 2>&1); echo "$OUT" | tail -4; done',
    'for d in a b; do bash -c "cd $d && npm test" > $d.log 2>&1; tail -4 $d.log; done', 'for d in a b; do (echo "== $d"; [ -d $d ] && npm --prefix $d test | cat) > o 2>&1; tail -4 o; done',
    'for d in a b; do npm --prefix $d test > ${d}.log 2>&1; tail -4 $d.log; done', 'for i in 1 2; do for d in a b; do (cd $d && npm test) > o 2>&1; tail -4 o; done; done', '(. venv/bin/activate; npm test) > o 2>&1; tail -4 o', '(npm test; echo "exit $?") > o 2>&1; tail -4 o', 'echo "== a" > o; npm test >> o 2>&1; tail -4 o', 'R=$(npm test 2>&1); echo "$R" > o; tail -4 o',
    'echo "== $(date)" > o; npm test >> o 2>&1; tail -4 o', '(npm test; git status --short) > o 2>&1; tail -4 o', 'A=$(npm test 2>&1); (echo "== a"; echo "$A") > o; tail -4 o', 'echo "$(npm test 2>&1)" > o; tail -4 o', 'for d in a b; do R=$(cd $d && npm test 2>&1); { echo "== $d"; echo "$R"; } > o; tail -4 o; done']) assert.equal(passes([line, jest]), true, line)
  assert.equal(passes(['npm test > o 2>&1; tail -4 o', short]), true)
})

test('a check in the first command of a loop or a branch stands in it, also inside `$( )`', () => {
  const [all, some] = ['a: 13 passed in 0.12s\nb: 13 passed in 0.12s', 'a: 1 failed, 13 passed in 0.12s\nb: 13 passed in 0.12s']
  for (const line of ['for d in a b; do echo "$d: $(cd $d && pytest -q 2>&1 | tail -1)"; done', 'for d in a b; do R=$(cd $d && pytest -q 2>&1 | tail -1); echo "$d: $R"; done', 'for d in a b; do cd $d; R=$(pytest -q 2>&1 | tail -1); echo "$d: $R"; cd ..; done']) {
    assert.equal(passes([line, some]), false, line)
    assert.equal(passes([line, all]), true, line)
  }
  const shell = 'foreach ($d in "a","b") { Write-Output "${d}: $(pytest -q $d | Select-Object -Last 1)" }'
  for (const [output, isPassed] of [[some, false], [all, true]] as const) assert.equal(passes([shell, output, 'PowerShell']), isPassed, output)
  assert.equal(passes(['if [ -f a ]; then echo "$(npm run lint 2>&1)"; fi', '']), false)
  // RSpec names each failed example in a row like the next two, and nothing but those.
  const specs = 'for d in a b; do (cd $d && bundle exec rspec 2>&1 | tail -3); done'
  for (const [end, isPassed] of [['Failed examples:\n\nrspec ./spec/a_spec.rb:3 # adds up', false], ['rspec ./spec/a_spec.rb:3 # adds up\n', false], ["rspec './spec/a_spec.rb[1:2:1]' # adds more\n", false], ["rspec './spec/my dir/a_spec.rb[1:2]' # adds more\n", false], ['Finished in 0.1 seconds\n5 examples, 0 failures', true]] as const) assert.equal(passes([specs, `${end}\nFinished in 0.1 seconds\n5 examples, 0 failures`]), isPassed, end)
  const cop = 'for d in a b; do echo "$d: $(cd $d && rubocop 2>&1 | tail -1)"; done'
  assert.equal(passes([cop, 'a: 3 files inspected, 1 offense detected\nb: 3 files inspected, no offenses detected']), false)
  assert.equal(passes([cop, 'a: 3 files inspected, 2 offenses detected, 1 offense corrected\nb: 3 files inspected, no offenses detected']), false)
  assert.equal(passes([cop, 'a: 3 files inspected, 2 offenses detected, 2 offenses corrected\nb: 3 files inspected, no offenses detected']), true)
  assert.equal(passes([cop, 'a: 3 files inspected, no offenses detected\nb: 3 files inspected, no offenses detected']), true)
})

// The first two rows are GNU make 3.81's own. Maven's stand in its docs or are typed.
test('a tool told to pass over failures says nothing by its exit code', () => {
  const ignored = 'make: [test] Error 1 (ignored)'
  for (const line of ['make -i test', 'make -ik test', 'make -ki test', 'make -s -i test', 'make --ignore-errors test', 'gmake -i test', 'sudo make -i test', 'make -i test; echo $?', 'make -i test && echo done']) for (const [output, isPassed] of [[ignored, false], ['', false], [`${ignored}\n3 passed`, false], ['3 passed', true], ['0\ndone', false]] as const) assert.equal(passes([line, output]), isPassed, `${line}: ${output}`)
  for (const line of ['mvn -fn test', 'mvn --fail-never verify', './mvnw test -Dmaven.test.failure.ignore', 'mvn -Dmaven.test.failure.ignore=true verify | tail -20']) for (const [output, isPassed] of [['[INFO] BUILD SUCCESS\n[INFO] Total time:  2 s', false], ['', false], ['[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0\n[INFO] BUILD SUCCESS', true]] as const) assert.equal(passes([line, output]), isPassed, `${line}: ${output}`)
  for (const line of ['make -k test', 'make -I include test', 'make -C ci test', 'make --keep-going test', 'mvn -fae test', 'mvn -Dmaven.test.failure.ignore=false test']) assert.equal(passes([line, '']), true, line)
  for (const line of ['rspec --failure-exit-code 0', 'golangci-lint run --issues-exit-code 0']) assert.equal(passes([line, 'x']), false, line)
})

test('what an agent read of a run in the background shows whether that ended and passed', () => {
  const numbered = (text: string): string => text.split('\n').map((row, n) => `${n + 1}\t${row}`).join('\n')
  for (const [line, text, passed] of [['npm test', '# pass 1\n# fail 0\n\n[exited with code 0]\n', true], ['npm run lint', '\n[exited with code 0]', true], ['npm test', '# pass 1\n# fail 0', false], ['npm test', '# fail 1\n[exited with code 1]', false], ['npm test', '# pass 1\n[killed]', false],
    ['npm test | tail', '# fail 1\n[exited with code 0]', false], ['npm test | tail', 'not ok 1 - f\n[exited with code 0]', false], ['npm test | tail', '# fail 0\n[exited with code 0]', true], ['npm test | tail', 'sh: jest: command not found\n[exited with code 0]', false],
    ['npm test | tail', 'compiled\n[exited with code 0]', false], ['npm test', 'compiled\n[exited with code 0]', true], ['npm test', '[exited with code 0]\n[exited with code 1]', false]] as const) {
    assert.equal(hasPassed(checkOf(line), text), passed, `${line}: ${text}`)
    assert.equal(hasPassed(checkOf(line), numbered(text)), passed, `${line}, as Read shows it: ${text}`)
  }
})

test('a command whose quote or backtick is never closed is no check', () => {
  // The shell runs none of it. A reader that took the end of the text for the closing mark would start over at the first character, for good.
  for (const line of ['echo `date', 'pytest `', "pytest 'a", 'npm test && echo `date', '`']) assert.equal(isCheck(line), false, line)
  for (const line of ['pytest `date`', "pytest 'a'"]) assert.equal(isCheck(line), true, line)
})

test('a command inside `<( )` or `>( )` is one of its own, and takes neither the check nor its exit code from the line', () => {
  for (const line of ['npm test > >(tee log)', 'npm test 2> >(cat)', '> log npm test']) assert.equal(verdictOf(line)?.isPassed, true, line)
  assert.equal(isOpen('diff <(npm test) <(echo a)', ''), true, 'the code is that of diff')
  assert.equal(isCheck('diff <(echo b) <(echo a)'), false)
})

test('a wrapper with nothing behind it is no check', () => {
  for (const line of ['nix-shell', 'nix-shell --run', 'npx', 'composer', 'bash -c', 'command -v', 'uv run --', '&> log']) assert.equal(isCheck(line), false, line)
  assert.equal(isCheck('nix-shell --run "npm test"'), true)
})

test('a long or odd command gets an answer at once', () => {
  // Each call by itself, in the time this process ran, whatever else keeps the machine busy. The longer the text, the more it may take: ten times what it
  // takes on a free machine, and less than a pattern whose time grows by the square of the length.
  const quick = <T>(text: string, does: () => T): T => {
    const start = process.cpuUsage()
    const answer = does()
    const ms = Math.round(process.cpuUsage(start).user / 1000)
    assert.ok(ms < (100 + text.length / 100) * SLOWDOWN, `${ms} ms for ${text.length} characters that begin with ${JSON.stringify(text.slice(0, 40))}`)
    return answer
  }
  const asks = (line: string, where: Partial<typeof WHERE> = {}): boolean => quick(line, () => isCheck(line, where))
  for (const piece of ['(', '$(', '`', '"', '<<', 'a ', 'env ', '-x ', 'cd a;', 'bash -c ', "'", '{ ', 'a=(', '((', 'a::', '\n', 'a & ', '} &', '(a &', ')&', 'npx a@1 ', '@a']) asks(piece.repeat(20_000))
  for (const [head, piece] of [['gradle build -x ', 'a:'], ['gradle build ', '-x test'], ['gradle ', 'a:'], ['npm run test:', 'pre:'], ['x@', 'a@'], ['perl -', 'l'], ['ruby -', 'w'], ['php -', 'n'], ['node ', '--eval='], ['docker run -', 'it']] as const) asks(`${head}${piece.repeat(20_000)}!`)
  const where = { cwd: '/repo', root: '/repo' }
  assert.equal(asks(`make test_${'a_'.repeat(40_000)}`), true)
  const nested = (deep: number): string => Array.from({ length: deep }).reduceRight((inside: string, _, n) => `sh <<E${n}\n${inside}\nE${n}`, 'pytest')
  assert.equal(asks(nested(3)), true)
  for (const text of [`${'(cd a;'.repeat(20_000)}ls${')'.repeat(20_000)}`, `${'('.repeat(20_000)}ls;${'cd a;'.repeat(2_000)}${')'.repeat(20_000)}`, nested(2_000), `cd ${'x/'.repeat(5_000)};`.repeat(200), 'npx '.repeat(20_000), 'cd a;'.repeat(20_000), 'cat <<a\na\n'.repeat(10_000), `cat ${'<<a '.repeat(10_000)}\n${'a\n'.repeat(10_000)}`,
    `bash -${'c'.repeat(100_000)}! x`, `python3 -c "${'\n'.repeat(31_000)}x"`]) assert.equal(asks(text, where), false, text.slice(0, 20))
  for (const line of ['echo ', 'echo "$', '$?', '; ', 'echo $?;', 'echo a;', '&& echo a ', '| ', '(', 'npm test;']) for (const head of ['npm test; ', 'npm test | tail; ']) {
    const text = head + line.repeat(20_000)
    if (asks(text)) for (const output of ['1', 'a\n'.repeat(19_000)]) quick(text, () => isOpen(text, output))
  }
  for (const piece of ['if a; then ', 'if a; then b; fi; ', 'for a in b; do ', 'for a in $b; do (continue; ', '(continue;', 'for a in b; do c; done | ', '{ a; ', 'npm test > o; tail o; ', 'npm test > $a; ', 'x=$(', 'x+=$(npm test); ', '(a) > o; ', '{ a; } > o; ', 'case a in b) ', '[ a ] && npm test; ', 'bash -c "npm test; a"; ', 'x=$(npm test); echo "$x" | ']) {
    asks(piece.repeat(10_000))
    const text = `${piece.repeat(3_000)}npm test | tail`
    quick(text, () => verdictOf(text, '3 passed'))
  }
  for (const line of [`npm test > o; (${'tail o; '.repeat(8_000)}ls) ${'| cat '.repeat(8_000)}`, `npm test > o; ${'(tail o; tail o) | cat; '.repeat(5_000)}`]) quick(line, () => verdictOf(line, '3 passed'))
  for (const piece of ['s/a/b/ ', 's/a/b/;', 's', '; ', ' ', '\\', '-e ']) quick(piece.repeat(20_000), () => isOpen(`npm test | sed '${piece.repeat(20_000)}' | grep fail`, '3 passed'))
  const piped = checkOf('npm test | tail; echo exit=$?')
  const [made, odd] = ['make: a is up to date is up to date is up to date\n', 'x']
  for (const text of [made.repeat(800) + odd, `${'make: is up to date '.repeat(2_000)}\n${odd}`, `OK (${')'.repeat(39_000)}x`, `${'[doctest]'.repeat(4_000)}x`, `a${'\u2028'.repeat(39_000)}x`, `exit${' '.repeat(39_000)}x`, `cancelled${' '.repeat(39_000)}x`, `FAIL${' '.repeat(39_000)}x`, `test failed${' '.repeat(39_000)}x`, '\r'.repeat(39_000)]) {
    assert.equal(quick(text, () => neverRan(piped, text)) || quick(text, () => isOpen(checkOf('npm test'), text)), false, text.slice(0, 20))
    quick(text, () => isOpen(piped, text))
  }
  for (const piece of ['Summary [ 1.0s] 1/2 ', 'Timeout:   ', '\nTimeout:    1 ', 'nox > * a: ', '*** 1 SUITE ', 'Suites: completed 1', '  1 test remained ', '1 hook_', 'Test Run ', 'Expected Fail: 1', '1/2 passed ','1,1 passed of ', 'passed 1/1.', '1 a a of 2 ', '\n\u2717 a a ', '\n2/2 passed', 'Usage: /', '.s', 's.\n', '  1 skipped\n', 'ok 1 a\n   --', '1 skipped, 2 warnings', '\u00B7', 'make: ', 'make: x\n', '\n', ' ', '=', 'exit ', '1 ', 'sh', 'python', 'a: ', 'error', '\u001B[', 'no tests ', '1', 'Command "', '\r', '\u2028', '1 failed ', '1 error, ', 'with ', 'Summary [ 1', 'a.', 'a:1:2 ', '  a\nb.', "thread '", ' PASSED [', 'error[a', 'a failed ', 'Test run with 1 failed after', '1 | ERROR ', '1 issue found', 'FOUND 1 ', 'Result: 1/', '1 , 1 invalid ', '(no files to check) ', '...Passed', 'Passed: Total ', 'Command background ', '1\t', '[killed]\n', 'all ', 'no a ', '0 a ', 'exit ', 'test ', 'error 1:', '> Task :', '1 skipped, ', 'Tests: 1 skipped, ', '!!!!! ', 'coverage ', '\u001B[1;', 'a: ok ', '1 a ']) for (const text of [piece.repeat(20_000), `x${piece.repeat(20_000)}`]) for (const reads of [isOpen, hasPassed]) quick(text, () => reads(piped, text))
  const far = { cwd: 'C:/w', root: 'C:/w', changed: new Set(Array.from({ length: 2_000 }, (_, n) => `C:/w/src/part/f${n}.py`)) }
  for (let n = 0; n < 200; n++) asks(`python3 other${n}.py`, far)
  for (const piece of ['a\\', 'C:\\a', '\\ ', '\\', 'a ']) asks(`python3 '${piece.repeat(20_000)}?'`, far)
})

test('a runner that only lists its tests, or its tasks, checks nothing', () => {
  for (const command of ['tox -l', 'tox -av', 'tox --notest', 'nox -l', 'nox -rl', './gradlew -m test']) assert.equal(isCheck(command), false, command)
  for (const command of ['tox -e py312', 'nox -s tests']) assert.equal(isCheck(command), true, command)
})

test('what a whole line does with a check, and what it prints, settle together whether that shows a pass', () => {
  const passes: [line: string, output: string][] = [
    ['npm test \\\n  -q', ''], ['echo a >&2; npm test', ''], ['(eslint .)', ''], ['npm test;', 'ok'], ['npm run lint; npx jest', ''], ['bash <<EOF\nnpm test\nEOF', ''],
    ["sh -c 'sh -c \"npm test\"'", 'ok'], ['cmd /c npm test', 'ok'], ['eslint . | tail -5', ''], ['tsc --noEmit | tail -5', ''], ['eslint .; echo done', 'done'], ['eslint . || echo failed', ''],
  ]
  const open: [line: string, output: string][] = [
    ['x=$(npx tsc --noEmit)', 'ok'], ['x=$(eslint .); echo "$x"', ''], ['diff <(npm test) <(echo a)', ''], ['npm test |& tee log', ''], ['bats t | tail', ''], ["bash -c 'npm test; echo done'", ''],
    ['eslint . &> log; echo $?', ''], ['{ make check; }', 'exit: 1'], ['npm run lint; echo "lint: $?"', 'exit: 0'], ['eslint . | grep passed', ''], ['npm test | grep passed', 'PASS'],
    ['npm test > out.txt; grep passed out.txt', 'PASS'], ['node --test | tail -3; ruff check .', 'PASS'],
  ]
  for (const [line, output] of passes) assert.equal(verdictOf(line, output)?.isPassed, true, line)
  for (const [line, output] of open) assert.equal(verdictOf(line, output)?.isPassed, false, line)
  const sent = 'Command running in background with ID: b1. Output is being written to: /t/b1.output'
  assert.deepEqual([sent, 'ok'].map(output => verdictOf('npm test', output)?.away), ['b1', null])
})

test('a script that is a check only since it was changed is told from one that always is', () => {
  const changed = { changed: new Set(['/w/app.js']) }
  assert.deepEqual(['npm test', 'node app.js'].map(line => verdictOf(line, 'ok', false, changed)?.isAnyway), [true, false])
})
