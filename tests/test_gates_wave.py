"""Commands the Stop check reads: tools that list or fix, tools it does not count, and the bounds on a hook run."""
from __future__ import annotations

import contextlib
import errno
import hashlib
import io
import json
import ntpath
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from support import SCRIPTS, SLOWDOWN, Sandbox, StopTranscripts, gates, hooks, store

NO_CHECK = [
    "ruff clean", "ruff rule E501", "ruff linter", "ruff config", "ruff version", "bash -n scripts/test.sh",
    "bash -n", "sh -n run_checks.sh", "pnpm run lint-fix", "make lint_fix", "tox -l", "tox --listenvs", "nox -l",
    "nox --list-sessions", "ctest -N", "ctest --show-only", "go test -list .", "go test -list=. ./...",
    "jest --clearCache", "jest --clear-cache", "pylint --list-msgs", "eslint --print-config .",
    "eslint --print-config=x.js", "pytest --setup-plan", "make test-data", "make test_data", "npm run test:data",
    "sudo ruff clean", "uv run ruff clean", "cd api && ruff clean", "cmd /c ruff clean", "bash -c 'make lint-fix'",
    "zsh -O extglob -c pytest", "dash -O extglob -c pytest", "sh -O extglob -c pytest",
    "zsh +O extglob scripts/test.sh", "ksh -O extglob -c pytest", "bash -O globstar -c pytest", "bash -O -c pytest",
    "bash -Oc pytest", "bash -Oe extglob -c pytest", "bash -O scripts/test.sh", "zsh -O extglob <<EOF\npytest\nEOF",
    "dash -O extglob <<EOF\npytest\nEOF", "bash -O extglob <<EOF\npytest\nEOF", "bash -O extglob -c pytest",
    "bash +O extglob -c pytest", "bash -O extglob scripts/test.sh", "bash -O extglob -- -c pytest",
    "bash -O extglob -o globstar -c pytest", "env bash -eO extglob -c pytest", "bash -o globstar -c pytest",
    "bash +o globstar -c pytest", "zsh -o extglob -c pytest", "dash -o pipefail -c pytest", "bash -- -c pytest",
    "bash -o globstar <<EOF\npytest\nEOF", "bash -eo -c pytest", "bash -o onecmd <<EOF\ncd tests\npytest\nEOF",
    "bash -t <<EOF\ncd tests\npytest\nEOF", "bash -o onecmd scripts/test.sh", "bash --rcfile -o pipefail -c pytest",
    "bash --rcfile -c pytest", "bash -D -c pytest", "bash --dump-strings -c pytest", "bash --help -c pytest",
    "bash --version scripts/test.sh", "echo ls | bash -s run_tests.sh", "bash -s -- scripts/test.sh",
    "cargo test --no-run", "deno test --no-run", "cargo nextest list", "cargo nextest run --no-run",
    "mvn test -DskipTests", "./mvnw verify -Dmaven.test.skip=true", "make -nk test", "make -q test",
    "pytest --setup-only", "vitest list", "tsc --listFilesOnly", "phpunit --list-suites",
    "node --check tests/app.test.js", "node -c tests/app.test.js", "ruby -c spec/foo_spec.rb",
    "ruby -wc spec/foo_spec.rb", "bash --noexec -c pytest", "bash --foo -c pytest", "bash -9 -c pytest",
    "dash -z -c pytest", "zsh --noexec -c pytest", "zsh -b -c pytest", "bash -r -c pytest",
    "bash --pretty-print scripts/test.sh", "dash -h -c pytest", "pytest; if true", "{ pytest", "pytest; case x in",
    "pytest &&", "pytest ||", "{ pytest }", "pytest; for f in a", "pytest; while true; do echo",
    "bash -c 'echo hi' <<EOF\npytest\nEOF", "bash -c <<EOF\npytest\nEOF", "bash -tc <<EOF\npytest\nEOF",
    "zsh -c cat <<EOF\npytest\nEOF", "bash -o pipefail -c 'echo hi' <<EOF\npytest\nEOF", "sh -t -c pytest",
    "dash -t -c pytest", "bash -t scripts/test.sh", "bash -t -- scripts/test.sh", "bash --dump-po-strings -c pytest",
    "python3 -c 'from unittest import signals; signals.installHandler()'",
    "python3 -c 'import unittest.signals as s; s.installHandler()'",
    "python3 -c 'import unittest.util as u; u.safe_repr(1)'",
    "python3 -c 'from unittest import util; util.safe_repr(1)'", "ksh -t -c 'cd api\npytest'", "ksh -te -c pytest",
    "make -t test", "make --touch test", "rake -n test", "rake -T", "just -n test", "just --list", "ninja -n test",
    "./gradlew build -x test", "gradle build --exclude-task test", "./gradlew test -m", "mvn test-compile",
    "zsh +o exec -c pytest", "ksh +o exec -c pytest", "zsh -o no-exec -c pytest", "zsh --no-exec -c pytest",
    "zsh --NO_EXEC -c pytest", "zsh -o no-rcs -c pytest", "zsh --restricted -c pytest", "ksh --noexec -c pytest",
    "zsh --foo -c pytest", "bash +s scripts/test.sh", "dash +t -c pytest", "sh -I -c pytest", "bash -I -c pytest",
    "bash deploy.sh <<EOF\npytest\nEOF", "zsh -e deploy.sh <<EOF\npytest\nEOF", "sh -- deploy.sh <<EOF\npytest\nEOF",
    "make -nj4 test", "make -kqj8 test", "make --question test", "select x in a; do pytest", "cargo nextest archive",
    "cargo nextest show-config", "bash +t -c pytest", "sh -B -c pytest", "sh -k -c pytest",
    "if true; then { pytest; fi", "{ { pytest; }", "{ pytest; }}", "{{ pytest; }", "echo { x }; pytest",
    ";{ pytest; }", "; pytest", "{ pytest; } }", "then{ pytest; }", "./gradlew build -x check",
    "gradle build --exclude-task=check", "mvn verify -Dmaven.test.skip.exec=true", "make -v test", "make -kv test",
    "rake -P test", "rake -W test", "rake -D test", "rake --prereqs test", "rake --where test",
    "rake --describe test", "just -s test", "just --show test", "mvnw test-compile",
    "gradle build --exclude-task=test", "then pytest", "do pytest", "else pytest", "x; then pytest",
    "elif true; then pytest", "true; else pytest; fi", "while false; do :; done; do pytest", "false && pytest",
    "! true && pytest", "! : && pytest", "true || pytest", ": || pytest", "! false || pytest",
    "false && pytest || echo", "x=1 false && pytest", "false 2>&1 && pytest", "false && (pytest)",
    "a && false && pytest", "false && { pytest; }; echo", "true || if a; then pytest; fi", "false&&pytest",
    "false && pytest | cat", "exec true; pytest", "exec -a x true; pytest", "{ exec true; }; pytest",
    "if true; then exec true; fi; pytest", "exec FOO=1 pytest", "command foo=1 pytest", "nohup FOO=1 pytest",
    "nice FOO=1 pytest", "timeout 5 FOO=1 pytest", "uv run FOO=1 pytest", "xargs FOO=1 pytest", "a[0]=2 pytest",
    "a[x]=2 pytest", "echo x=(a b); pytest", "echo x=(a); pytest", "x=(pytest); echo", "integer x=(1); pytest",
    "echo $(true) x=(a); pytest", "noglob x=(a b); pytest", "if a; then b; fi; else pytest",
    "if a; else b; fi; pytest", "if a; then b; else c; elif d; then e; fi; pytest", "fi; if a; then pytest; fi",
    "done; for i in a; do pytest; done", "if { true; } elif true; then pytest; fi", "(true) then pytest",
    "(true) do pytest", "(true) else pytest", "! then pytest", "time do pytest", "{ true; } elif pytest",
    "gradle test -x test", "./mvnw verify -Dmaven.test.skip.exec=true", "exec true && pytest",
    "builtin exec true; pytest", "eval exec true; pytest", "FOO=1 exec true; pytest", "! exec true; pytest",
    "repeat 2 exec true; pytest", "{ exec true; pytest; } | cat", "{ exec true; pytest; } & wait",
    "f() { exec true; pytest; }; f", "(exec true; pytest)", "exec true $(a) x; pytest", "exec true; (pytest)",
    "exec true; echo $(pytest)", "x=$(exec true $(a); pytest)", "exec true `echo` ; pytest", "x=$(exec true; pytest)",
    "f() { exec true; }; f; pytest", "f() { pytest; }", "function f { pytest; }", "f() { pytest; }; g",
    "echo f; f() { pytest; }", "f() { pytest; } | cat", "env a[1]=1 pytest", "/usr/bin/time FOO=1 pytest",
    "{ true; } pytest", "arr=(a # )\npytest\n)", "arr=(a # $(pytest)\n)", "echo '$(pytest)'", "echo \"\\$(pytest)\"",
    "echo \"$((1+2))\" pytest", "true && true || pytest", "false || false && pytest", "false && echo if && pytest",
    "false && echo fi && pytest", "false && { a && { x; }; } && pytest", "false && if a; then { x; }; fi && pytest",
    "false && time { x; } && pytest", "false && for i in a; do x; done && pytest",
    "false && while a; do x; done && pytest", "false && x | y && pytest", "false && case a in a) x;; esac && pytest",
    "for i in a; do exec true; done; pytest", "if false; then :; else exec true; fi; pytest", "x=(\\) pytest)",
    "if a; fi; pytest", "for i in a; done; pytest", "if a; then b; else c; else d; fi; pytest", "elif pytest",
    "select x; pytest", "pytest <<<", "pytest <<", "pytest &>>", "pytest <>", "echo a\\;pytest",
    "echo \"\\\" ; pytest\"", "(x) if true; then pytest; fi", "{ x; } for i in a; do pytest; done",
    "echo $x=(a); pytest", "$x=(pytest)", "\"a\"=(b); pytest", "a[1]=(b); pytest", "echo =(ls); pytest",
    "(do); pytest", "(fi); pytest", "(a && && b); pytest", "(a; then b); pytest", "pytest; (a; else b)",
    "x=$(a && && b); pytest", "x=$(do); pytest", "echo \"$(fi)\"; pytest", "diff <(do) a; pytest",
    "for x in (a); do pytest; done", "select x in a (b); do pytest; done", "case a in a) :;; esac; pytest >",
    "case a in a) :;; esac; pytest && && echo", "case a in a) :;; esac; (x) if true; then pytest; fi", " fi; pytest",
    "( (x) if true; then pytest; fi )", " { x; } for i in a; do pytest; done", "{ false && pytest; }",
    "(false && pytest)", "if true; then false && pytest; fi", "if false && pytest; then :; fi",
    "while false && pytest; do :; done", "for x in a; do false && pytest; done", "x=$(false && pytest); echo",
    "{ true || pytest; }", "true && { false && pytest; }", "case a in a) false && pytest;; esac",
    "case a in a|b) false && pytest;; esac", "case a in a) :;; b) true || pytest;; esac",
    "echo | while read x; do false && pytest; done", "(x) pytest", "(cd web) pytest", "(x) (y); pytest",
    "(a; (b) c); pytest", "x=$( (a) b ); pytest", "echo *(.) ; pytest", "a(b); pytest", "\"a\"(b); pytest",
    "echo @(a|b); pytest", "echo !(a); pytest", "stdbuf -o0 FOO=1 pytest", "nohup -- FOO=1 pytest",
    "xargs -0 FOO=1 pytest", 'echo "case"; fi; pytest', "for f in tests/*case*.py; pytest $f; done",
    "if true; else pytest; fi; echo case", 'pytest; fi; echo "test case"', "case x in a) pytest;; esac; fi",
    "case x in a) :;; esac; done; pytest", "pytest; case x in a) :;; esac; esac", "echo case;; pytest",
    "echo case; pytest )", "x=$(echo case; fi); pytest", "(echo case; fi); pytest", "function f pytest", "f() pytest",
    "function f; pytest", "function f() pytest", "f() pytest | cat", "f() pytest; f", "f() { pytest; }; echo f",
    "f() { pytest; }; f=1", "f() { pytest; }; g() { f; }", "f() { pytest; }; f() { :; }; f", "f () { pytest; }",
    "& pytest", "(&); pytest", "x=$(&); pytest", "(); pytest", "( ); pytest", "if ( ); then :; fi; pytest",
    'echo "${x:-$(do)}"; pytest', "echo ${x:-$(do)}; pytest", "echo `do`; pytest", 'eval "exec true"; pytest',
    "env time a=1 pytest", "command time a=1 pytest", "x=1 time a=1 pytest", "true `false && pytest`",
    "g() { f; }; g; f() { pytest; }", "f() { :; }; g() { f; }; g; f() { pytest; }",
    "f() { pytest; }; g() { f; }; f() { :; }; g", "pytest > # note", "pytest 2> # note", "pytest && # note",
    "pytest; ( # note", "(pytest # note)", "echo $(pytest # x)", "pytest; echo \"$(true # x)\"",
    "echo case a in; pytest)", "echo case a in; pytest;;", "grep -r case x in; pytest;; true", "x=1 time pytest",
    "pytest; x=1 time ls", "if x=1 time FOO=1 pytest; then :; fi", "! x=1 time FOO=1 pytest",
    "{ x=1 time FOO=1 pytest; }", "eval x=1 time FOO=1 pytest", "echo a}; pytest", "pytest; echo a}",
    "pytest; printf '%s' x}", "pytest; echo x} y", "pytest; echo $x}", "pytest; (cd x", "pytest; echo $(date",
    "pytest; echo \"$(date\"", "pytest; diff <(ls", "pytest; x=(a b", "pytest `do`", "pytest | echo `do`",
    "echo `(`; pytest", "f() { pytest; }; case x in a) :;; esac",
    "f() { pytest; }; select x in a; do :; done </dev/null", "f() { pytest; }; echo '$(f)'",
    "f() { pytest; }; echo 'run (f) later'", "f() { pytest; }; echo \"; f \"", "f() { pytest; }; x=\"a; f\"",
    "f() { pytest; }; echo a # f", "f() { pytest; }; echo \\; f", "exit; pytest", "exit 0; pytest", "(exit; pytest)",
    "f() { exit; }; f; pytest", "f() { exit; pytest; }; f", "eval exit; pytest", "builtin exit; pytest",
    "true && exit; pytest", "exit; echo $(pytest)", "logout; pytest", "return; pytest", "{ return; }; pytest",
    "true >/nonexistent/x || exec true; pytest", "true >/nonexistent/x || exit; pytest",
    ": >/nonexistent/x || exit; pytest", "true >f || pytest", ": >f || pytest", "echo \"$(( (1+2)*3 ))\"; fi; pytest",
    "eval 'exec y'; pytest", "eval 'x; exec y'; pytest", "eval '{ exec y; }'; pytest", "echo {(pytest);}",
    "a{(pytest);}", "f() { return; pytest; }; f", "function g { return; pytest; }; g", "f() { return 1; pytest; }; f",
    "f() { true && return; pytest; }; f", "f() { if true; then return; fi; pytest; }; f",
    "g() { f; }; f() { return; pytest; }; g", "if true; then return; fi; pytest", "f() { :; }; return; pytest",
    "f() { return; }; f; return; pytest", "cd /nonexistent || exit 1; pytest", "function f { exec true; }; f; pytest",
    "exec true &; pytest", "pytest &; echo", "function f () { pytest; }", "f() ( pytest )",
    "eval 'exec true'; pytest", "echo (a); pytest", "for x (a b); do pytest; done",
    "case x in esac) :;; esac; pytest", "case x in a) :;; esac) pytest", "\\time a=1 pytest", "x=( $(do) ); pytest",
    "x=(\"$(do)\"); pytest", "eval a[1]=1 pytest", "echo case x in a; (x) if true; then pytest; fi",
    "echo case ;; do pytest", "case a in a) :; esac; :;; do pytest",
    "case x in esac) if true; then pytest; fi;; esac", "(x) time if true; then pytest; fi",
    "(x) ! if true; then pytest; fi", "{ x; } time for y in a; do pytest; done", "(x)if true; then pytest; fi",
    "(x) case a in a) pytest;; esac", "(x) select y in a; do pytest; done", "{ x; } case a in a) pytest;; esac",
    "for x in a b c (d); do pytest; done", "for x in a(b); do pytest; done", "1x=(a); pytest", " then pytest",
    "exec true; echo | cat; pytest", "env a?=1 pytest", "env a*=1 pytest", "( (do) ); pytest", "x=$( (do) ); pytest",
    "(a >); pytest", "gradle build -x test test-report", "gradle build -x test latest",
    "gradle build -x test contest", "pytest && function", "pytest; function f", "pytest; function f()", "pytest &;x",
    "echo " + "a" * 70 + " (x); pytest", "pytest; (function f)", "(f() { pytest; }); f", "(f() { pytest; })",
    "f() { pytest; } | true; f", "f() { pytest; } |& true; f", "f() { pytest; } & f", "x=$(f() { pytest; }); f",
    "echo \"$(f() { pytest; })\"; f", "echo `f() { pytest; }`; f", "{ f() { pytest; }; } | cat; f",
    "f() { pytest; } | f", "f() { pytest; }; (f() { :; }; f)", "f() { pytest; }; x=$(function f { :; }; f)",
    "! true >f && pytest", "! true 2>f && pytest", "! : >f && pytest", "! true 2>&1 && pytest", "'time' a=1 pytest",
    "\"time\" a=1 pytest", "\\time=1 pytest", "pytest; function f{", "pytest; function a{b",
    "f() { pytest; }; case x in (f) :;; esac", "f() { pytest; }; case x in a|f) :;; esac",
    "case x in x|(y) pytest;; esac", "f=1() { pytest; }; f", "echo a{ case x in; fi; pytest",
    "f() { pytest; }; exit; f", "f() { pytest; }; exec true; f", "f() { pytest; }; true && exit; f",
    "f() { pytest; }; { exit; }; f", "echo {(a); pytest", "echo" + " " * 20 + "(a); pytest",
    "echo '; case x in '; fi; if true; then pytest",
    "case x in x) :;; esac; echo case y in; fi; if true; then pytest", "(echo case x in; fi); pytest",
    "case x in esac ) :;; esac; pytest", "case x in a) :;; esac ) pytest", "if x=1 time pytest; then :; fi",
    "a[1]=1 time pytest", "x+=1 time pytest", "pytest; x=1 time", "pytest; function f; echo",
    "true >/nonexistent/x || return; pytest", "true >/nonexistent/x || logout; pytest",
    "f() { :; }; case x in (x)exec true | cat;; esac; pytest", "f() { pytest; }; echo a # x; f",
    "f() { pytest; }; echo $'; f '", "select x in (a); do pytest; done", 'case $x in *) pytest;;& esac',
    'case x in x) :;;& x) pytest;; esac', 'case $x in *) :;;& *) pytest;; esac', 'x=1 f() { pytest; }; f',
    'x=1 function f { pytest; }; f', 'FOO=1 BAR=2 f() { pytest; }; f', 'export x=1 f() { pytest; }; f',
    "pytest 2>&1 `do`", "pytest >&2 `fi`", "pytest &>/dev/null `done`", "pytest 2>&1 | cat `do`", "pytest <&0 `esac`",
    "x=1 pytest 2>&1 `do`", "pytest >#x", "pytest 2>#x", "pytest <#x", "pytest; echo hi >#x",
    "f() { pytest; }; case x in *) :;; f) :;; esac", "f() { pytest; }; case x in *) :;& f) :;; esac",
    "g() { pytest; }; f() { return; g; }; f", "f() { true || pytest; }; f", "function h { true || pytest; }; x=1 h",
    "false && f() { :; pytest; }", "true || f() { :; pytest; }", "h; false && function h { return; pytest; }",
    "f() { pytest; }; false && f", "f() { pytest; }; true || f", "f() { pytest; }; if true; then true || f; fi",
    "x=(a) time pytest", "time x=1 time pytest", "eval x=1 time pytest", "\"time\" x=1 pytest", "t\\ime x=1 pytest",
    "'time' x=1 pytest", "pytest && ;", "pytest&&;:", "true &&; pytest", "true ||; pytest", "x=a || pytest",
    "x=a} || pytest", "x=a y=b || pytest", "x+=a || pytest", "x=a} || { pytest; }", "x=$(true) || pytest",
    "x=${y?} || pytest", "x=a || false || pytest", "x=a || pytest || pytest", "x=(a b) || pytest",
    "x=$(echo a) || pytest", "x=$(false) && pytest", "x=`false` && pytest", "x=a y=$(false) && pytest",
    "! x=$(false) || pytest", "x=$(false) y=$(true) || pytest", "x=a & pytest", "x=a} & pytest -q",
    "x=a} & x=$(pytest)", "x=1 y=2 & pytest", "x=$(true) & pytest", "true && x=a & pytest", "{ x=a & }; pytest",
    "(x=a &); pytest", "x=a >f & pytest", "x[1]=a & pytest", "x=(a b) & pytest", "! x=a & pytest",
    "nocorrect x=a & pytest", "echo $(x=a &); pytest", "x=a &! pytest",
]
STILL_CHECKS = [
    "ruff .", "make test-database", "npm run lint", "npm run lint:ci", "yarn lint", "tox", "tox -e py311", "nox",
    "nox -s tests", "ctest", "go test -run X ./...", "jest", "pytest --setup-show", "bash scripts/test.sh",
    "bash -lc 'pytest -q'", "make test-unit", "set -- -n; pytest", "npm run check-format", "yarn check:format",
    "pnpm check_format", "make check-format", "npm run check:format:ci", "npm run check-format:ci", "tox -e c",
    "tox -e list", "tox -e py -- --notest", "tox -e notest", "tox -c tox.ini -e py", "cargo -Z unstable-options test",
    "cargo --color never test", "cargo --manifest-path Cargo.toml test", "make -I inc test", "make -o old.mk test",
    "make -W src.c test", "bash -o pipefail -c pytest", "bash -eo pipefail -c 'pytest -q'",
    "sh -e -o nounset -c pytest", "bash -- scripts/test.sh", "bash -s -c pytest", "bash -sc pytest",
    "bash -t -c pytest", "bash -tc pytest", "zsh -t -c pytest", "time; pytest", "bash --posix scripts/test.sh",
    "bash --verbose scripts/test.sh", "cargo nextest run", "mvn test -DskipTests=false", "mvn test", "make -k test",
    "make -C src test", "make -fmain.mk test", "vitest run", "tsc --noEmit", "node --test", "bash -lc pytest",
    "bash --login -c pytest", "bash -eu -o pipefail -c pytest", "sh -e -c pytest", "zsh -ec pytest",
    "dash -e -c pytest", "ksh -x -c pytest", "bash -xv scripts/test.sh", "bash - scripts/test.sh",
    "eval echo hi; pytest", "x=1 pytest", "pytest; if true; then echo; fi", "if true; then { pytest; }; fi",
    "echo if; pytest", "bash -c pytest <<EOF\nhi\nEOF", "bash -e <<EOF\npytest\nEOF", "bash -x <<EOF\nnpm test\nEOF",
    "bash -s <<EOF\npytest\nEOF", "command pytest", "time pytest", "bash -o pipefail <<EOF\npytest\nEOF", "rake test",
    "just test", "ninja test", "./gradlew test", "./gradlew test -x lint", "./gradlew build", "make -kj4 test",
    "make -Otarget test", "{ pytest; }>out.log", "{ pytest;}>>out.log", "{ pytest; }<in.txt", "zsh -dgwy0 -c pytest",
    "zsh -FNZ -c pytest", "zsh --no-rcs -c pytest", "zsh --Extended_Glob -c pytest", "zsh -o extended_glob -c pytest",
    "zsh +o noexec -c pytest", "zsh +V -c pytest", "dash -I -c pytest", "dash +V -c pytest", "ksh -G -c pytest",
    "ksh --globstar -c pytest", "ksh -o globstar -c pytest", "ksh --norestricted -c pytest", "bash --debug -c pytest",
    "bash -s foo <<EOF\npytest\nEOF", "bash -- <<EOF\npytest\nEOF", "bash 2>err <<EOF\npytest\nEOF",
    "zsh -d <<EOF\npytest\nEOF", "for f in a; do (pytest) done", "if true; then (pytest) fi",
    "if true; then { pytest; } fi", "time for f in a; do pytest; done", "{ if true; then pytest; fi; }",
    "! if false; then :; fi; pytest", "pytest; if-ok", "pytest; select-editor", "echo $(date) done; pytest",
    "make -j4 test", "set -- -t; pytest", "set -x; pytest", "{ { pytest; } }", "x() { pytest; }; x",
    "echo {a,b}; pytest", "find . -name x -exec rm {} +; pytest", "pytest; echo }x",
    "bash /dev/stdin <<EOF\npytest\nEOF", "zsh /dev/fd/0 <<EOF\npytest\nEOF", "make -C v test", "time { pytest; }",
    "{ pytest & }", "{\tpytest; }", "bash +n -c pytest", "bash - <<EOF\npytest\nEOF",
    "if true; then pytest; elif false; then x; else y; fi", "for x in a; do pytest; done",
    "if true; then if true; then pytest; fi; fi", "for ((i=0; i<1; i++)) do pytest; done",
    "select x in a; do pytest; break; done", "case a in a) if true; then pytest; fi;; esac",
    "if (true) then for t in a; do pytest; done; fi", "f() { for t in a b; do pytest; done; }; f", "false || pytest",
    "! false && pytest", "true && pytest", ": && pytest", "a && false || pytest", "false && x || pytest",
    "a || true && pytest", "! true || pytest", "a && true || pytest", "true && false || pytest", "pytest; exec true",
    "env FOO=1 pytest", "sudo FOO=1 pytest", "time FOO=1 pytest", "cross-env FOO=1 jest", "npx cross-env FOO=1 jest",
    "a[1]=2 pytest", "x=1 a[1]=2 pytest", "x=(a b); pytest", "x=(a b) y=(c d); pytest", "export x=(a b); pytest",
    "if { true; }; then pytest; fi", "while { false; }; do :; done; pytest", "until { true; }; do :; done; pytest",
    "if true; then :; elif { false; }; then :; fi; pytest", "if a; then b; elif c; then d; else e; fi; pytest",
    "for i in a; do if b; then c; else d; fi; done; pytest", "if a; then while b; do c; done; fi; pytest",
    "bash 0<<EOF\npytest\nEOF", "gradle test -x check", "./gradlew test --exclude-task check",
    "gradle integrationTest -x test", "gradle :app:test -x check", "exec true | pytest", "exec true & pytest",
    "exec true $(pytest)", "exec true `pytest`", "exec true \"$(pytest)\"", "(exec true); pytest",
    "x=\"$(exec true)\"; pytest", "{ exec true; } & pytest", "{ exec true; } | cat; pytest",
    "f() { exec true; }; pytest", "exec true $(true; pytest)", "x=$(exec true $(pytest)); echo",
    "(exec true $(pytest))", "out=($(pytest -q)); echo", "x=(`pytest`)", "r=( $(pytest -q | tail -1) )",
    "x=('it''s' \"$(pytest)\")", "echo \"$(pytest -q)\"", "r=\"$(pytest -q 2>&1)\"",
    "for f in a b; do echo \"$f: $(pytest -q 2>&1 | tail -1)\"; done", "echo \"a $(echo \"b $(pytest)\")\"",
    "f() { pytest; }; f", "function f { pytest; }; f", "function f() { pytest; }; f",
    "r() { pytest; }; echo \"m1: $(r)\"", "g() { pytest; }; f() { g; }; f", "if { true; } then pytest; fi",
    "time a[1]=1 pytest", "(for i in 1; do case a in a) pytest;; esac; done)", "f() { pytest; }; \\f",
    "echo function; pytest", "if false; then :; elif" + " " * 61 + "(true); then pytest; fi",
    "while" + " " * 60 + "(true); do pytest; break; done", "f() { pytest; }; \"f\"", "f() { pytest; }; 'f'",
    "function f () { pytest; }; f", "\\time pytest", "time (pytest)", "! (pytest)",
    "case esac in a|esac) if true; then pytest; fi;; esac", "case do in a) echo esac;; do) pytest;; esac",
    "if true; then case do in a|do) pytest;; esac; fi", "case a in a) case do in a|do) pytest;; esac;; esac",
    "case do in a) :;; (do) pytest;; esac", "exec true |& cat; pytest", "if true; then exec true | cat; fi; pytest",
    "if false; then { :; } else pytest; fi", "while { true; } do pytest; break; done", "! true 2>&1 || pytest",
    "true 2>&1 || exit; pytest", "x=\\time a=1 pytest", "echo ${x:-a #b}; pytest", "pytest; echo ${x:-a #b}",
    "f() { pytest; }; exit | cat; f", "f() { pytest; }; (exit); f", "case x in x) pytest &;; esac; wait",
    "case x in x) exec true | cat;; esac; pytest", "f() { echo return; pytest; }; f",
    "f() { return; pytest; return; }; f; pytest", "return | cat; pytest", "logout | cat; pytest",
    "pytest || echo `do`", "f() { exit; }; x=$(f); pytest",
    "h() { pytest; }; g() { " + "f; " * 5000 + "}; f() { h; }; g", 'case $x in *) pytest;& esac',
    'echo hi; function f() { pytest; }; f', 'true && f() { pytest; }; f', 'for i in a b; do f() { pytest; }; f; done',
    "pytest 2>&1; echo `do`", "pytest >a#b", "pytest 2>/dev/null # note",
    "f() { pytest; }; case a in (a) f;; f) :;; esac", "g() { pytest; }; f() { return; }; f; g",
    "f() { true || :; pytest; }; f", "f() { pytest; }; true && f", "f() { pytest; }; false || f",
    "x=1 \"time\" pytest", "echo \"time\" x=1; pytest", "eval x=1 nice time pytest", "eval time pytest",
    "timeout ' 5' pytest", "x=a}; pytest", "export x=a}; pytest", "FOO=a} pytest", "x=a && pytest", "x=a} && pytest",
    "x=$(false) || pytest", "x=`false` || pytest", "x=a y=$(false) || pytest", "x=\"$(false)\" || pytest",
    "x=a$(false)b || pytest", "x=$(true) y=$(false) || pytest", "x=$(true)$(false) || pytest", "! x=a || pytest",
    "x=a && false || pytest", "x=$(true) && pytest",
    "f() { :; }; f && echo `pytest` && x=a}", "x=a} | case x in x) false;; esac || (pytest)",
    "function g { false && return; pytest; }; g", "export x=a & pytest", "x=1 true & pytest",
    "x=a &>/dev/null; pytest", "FOO=1 pytest &", "x=a && pytest &", "x=a; pytest &",
]
# Task names that hold a check word and check nothing.
NOT_CHECK_TASKS = ["test-setup", "test-clean", "test-seed", "test-env", "test-db-reset", "test_fixtures", "test:fixtures",
                   "test-install", "test-server", "check-updates", "lint-staged", "lint-install", "verify-install", "spec-gen",
                   "analyze-bundle", "lint:fixall", "lint-fixtures", "test:watch", "lint:autofix", "lint:format", "lint-format",
                   "format:write", "lint-fix", "lint:fix", "test:server", "test:db", "check:env", "validate:data",
                   "check:format:write", "check-format-write", "check:format:fix"]
# Tools the reader does not count in any form, so adding one needs a reason.
NOT_COUNTED = [
    "next lint", "next lint --strict", "pdm test", "invoke test", "inv test",
    "django-admin test", "python -m doctest README.md", "forge test", "npx hardhat test", "hardhat test",
    "cargo-nextest run", "ansible-lint", "helm lint", "helm lint chart/", "python -m helm lint",
    "git checkout -- python -m doctest x.py", "next build", "next dev", "deno task build", "deno run test-server.ts", "pdm install",
    "poe format", "invoke build", "invoke --list", "django-admin migrate", "forge build", "forge fmt",
    "npx hardhat compile", "cargo-nextest list", "helm install x y", "ansible-playbook site.yml", "python -m http.server",
    "echo ng test", "git commit -m 'run ng test'",
    "ansible-lint -L", "ansible-lint --list-rules", "ansible-lint -T", "ansible-lint --list-tags", "ansible-lint -P",
    "ansible-lint --list-profiles", "ansible-lint --generate-ignore", "ansible-lint --fix", "ansible-lint --write",
    "deno task --cwd tests build", "deno task -c tests build", "poe -C tests build", "invoke -r tests build",
    "invoke -c tests build", "pdm -p tests install", "django-admin --settings test shell", "poe -d test",
    "invoke --dry test", "invoke -l test", "inv -l test", "invoke --complete test",
    "python -m doctest", "python -m doctest -v", "doctest README.md",
    "cargo-nextest run --no-run", "hardhat --verbose help test", "git diff -- helm lint", "uv run poe test_fixtures",
    *(f"{runner} {task}" for runner in ("poe", "deno task", "pdm", "invoke") for task in NOT_CHECK_TASKS),
]
# A plain run counts, through the runners `task`, `mage`, `composer`, `lein`, `gleam`, `ng`, `dune`, `dbt` and beside shell syntax.
RUNNERS_COUNTED = [
    "ng test", "ng lint", "ng lint --watch", "ng e2e", "ng test my-app --watch=false", "composer test",
    "composer run-script test", "composer run lint", "composer run test:unit", "composer -d web test",
    "composer --working-dir=web run-script lint", "composer -n test", "composer test -- --filter X", "task test",
    "task test:unit", "task -d web test", "task --dir web lint", "task -t ci.yml check", "task --force test",
    "task -w test", "task test -- -run TestX", "task -C 2 test", "task -I 5s lint", "mage test", "mage -v lint",
    "mage -d magefiles test", "mage -w . check", "mage -gocmd go1.21 test", "lein test", "lein test my.core-test",
    "lein -o test", "lein check", "gleam test", "gleam check", "gleam test --target javascript",
    "gleam format --check src test", "dune test", "dune runtest", "dune runtest --auto-promote", "dune test --watch",
    "dbt test", "dbt test --select my_model", "dbt test -s tag:nightly --threads 4", "dbt test -- --fix",
    "sudo task test", "cd web && ng test", "rm -- sudo task test", "git checkout -- task test", "ls -- ng test",
    "git checkout -- composer test", "true && task test", "bash -c 'composer test'", "npx ng test",
    "pnpm exec ng lint", "uv run dbt test", "false | true && pytest", "true&&pytest", "eval FOO=1 pytest",
    "if FOO=1 pytest; then :; fi", "! FOO=1 pytest", "a[12]=2 pytest", "a+=1 pytest", "x=(')'); pytest",
    "x=(\"\\\")\"); pytest", "typeset x=(a b); pytest", "time x=(a); pytest", "while x=(a); do break; done; pytest",
    "a=xoptions=1; pytest", "pytest; echo \"a |\"", "pytest; echo \"a\\\"b |\"", "pytest; echo \"$(echo \")\")\"",
    "pytest; (a | ( b ) | c)", "case x in a|do) echo;; esac; pytest", "case x in a|elif) :;; esac; pytest",
    "case x in a|then|b) :;; esac; pytest", "case x in a) :;; do) :;; esac; pytest",
    "case x in (do) :;; esac; pytest", "case x in a|esac) :;; esac; pytest",
    "case x in a) case y in do) :;; esac;; esac; pytest", "case x in a) :; esac; pytest", "x=(do fi); pytest",
    "( (pytest) )", "x=$( (pytest) ); echo", "if (true) then pytest; fi", "while (false) do :; done; pytest",
    "case a in a) (pytest);; esac", "case a in (a) if true; then pytest; fi;; esac",
    "if (true) then for i in a; do pytest; done; fi", "f() { for i in a; do pytest; done; }; f", "x+=(a); pytest",
    " for x in a; do pytest; done", "\tif true; then pytest; fi", "( for x in a; do pytest; done )",
    "x=$( for x in a; do echo; done ); pytest", "{ false; } || pytest", "if false; then :; fi && pytest",
    "if a; then b; fi && false || pytest", "echo then false && pytest", "case a in a) true && pytest;; esac",
    "case false in false) pytest;; esac", "x=(a b) pytest", "f() (pytest); f", "f () { pytest; }; f",
    "{ (x) }; pytest", "{ (pytest) }", "(x) >f; pytest", "(x) 2>&1 | cat; pytest", "case a in a) (pytest) ;; esac",
    "nohup -- pytest", "stdbuf -oL pytest", "f() { pytest; }; x=1 f", "f() { pytest; }; (f)",
    "f() { pytest; }; echo $(f)", "f() { pytest; }; ! f", "f() { pytest; }; time f", "f() { pytest; }; g() { f; }; g",
    ">&2 pytest", "pytest &>log", "2>&1 pytest", "2>/dev/null pytest", "time a=1 pytest", "echo `date`; pytest",
    "x=`git rev-parse HEAD`; pytest", "x=( ); pytest", "echo $( ); pytest", "pytest -n 2>/dev/null",
    "echo `exec true`; pytest", "echo `pytest`", "&>/dev/null pytest", 'echo "2">f; pytest',
    "f() if true; then pytest; fi; f", "gtimeout 5 pytest", "g() { f; }; f() { pytest; }; g",
    "h() { g; }; g() { f; }; f() { pytest; }; h", "f() { pytest; }; x=$(f)", "pytest; (cd .) # note",
    "(cd . && pytest) # note", "x=$(case a in a) echo;; esac); pytest", "true && case x in *) pytest;; esac",
    "{ case x in *) pytest;; esac; }", "if case x in *) true;; esac; then pytest; fi",
    "! case x in *) false;; esac && pytest", "time x=1 pytest", "x=1 command time pytest",
    "echo x=1 time pytest; pytest", "pytest; echo `do`", "pytest && echo `fi`", "pytest; echo `true && && x`",
    "pytest; echo `do`; true", "(pytest; echo `do`)", "f() { pytest; }; case a in a) f;; esac",
    "f() { pytest; }; case a in (a) f;; esac", "f() { pytest; }; case a in a)f;; esac",
    "f() { pytest; }; case b in a) ;; b) f;; esac", "f() { pytest; }; case a in a) g() { f; };; esac; g",
    "f() { pytest; }; echo \"$(f)\"", "f() { pytest; }; echo \"x $(f) y\"", "f() { pytest; }; echo \"`f`\"",
    "f() { pytest; }; echo $(echo \"$(f)\")", "f() { pytest; }; echo \"a\" ; f", "f() { pytest; }; echo 'a' ; f",
    "f() { pytest; }; echo \"\\\"\" ; f", "f() { pytest; }; echo $(f) g",
    "f() { pytest; }; for i in 1; do case a in a) f;; esac; done", "f() { pytest; }; case a in a) :;; esac; f",
    "f() { pytest; }; echo ${x:-$(f)}", "f() { pytest; }; echo \"'\"; f", "(exit); pytest", "exit | cat; pytest",
    "exit & pytest", "{ exit; } | cat; pytest", "false && exit; pytest", "true || exit; pytest", "pytest; exit",
    "echo exit; pytest", "f() { exit; }; pytest", "(logout); pytest", "(return); pytest", "true >f && pytest",
    "false >f || pytest", "! true >f || pytest", "true $(pytest) || x", "echo \"$(( (1+2)*3 ))\"; pytest",
    "eval 'false && exec y'; pytest", "eval '(exec y)'; pytest", "eval 'true || exec y'; pytest",
    "eval 'exec y | cat'; pytest", "{(pytest);}", "{(pytest)}", "{(pytest); }", "if true; then {(pytest);}; fi",
    "f() { return; }; f; pytest", "f() { return 1; }; f && :; pytest", "function g { return; }; g; pytest",
    "f() { return; pytest; }; f; pytest", "f() { if true; then return; fi; }; f; pytest",
    "g() { f; }; f() { return; }; g; pytest", "f() { [ -z x ] && return; echo; }; f; pytest",
    "f() { return; }; pytest", "pytest; f() { return; }; f", "(f() { pytest; }; f)", "( f() { pytest; }; (f) )",
    "x=$(f() { pytest; }; f)", "echo `f() { pytest; }; f`", "{ f() { pytest; }; f; } | cat",
    "{ f() { pytest; }; } & wait; pytest", "f() { pytest; }; (f() { :; }); f",
    "f() { pytest; }; (function g { :; }; f)", "f() { pytest; } | cat; f() { pytest; }; f",
    "f() { exit; }; (f); pytest", "f() { exit; }; f | cat; pytest", "f() { exit; }; f |& cat; pytest",
    "f() { exit; }; f & pytest", "f() { exit; }; echo $(f); pytest", "f() { exit; }; x=`f`; pytest",
    "f() { exit; }; (f 2>&1); pytest", "f() { exec true; }; f | cat; pytest",
    "f() { exit; }; (f); g() { :; }; g; pytest", "f() { pytest; }; eval f", "f() { pytest; }; eval f x",
]
# What those runners do besides check: build, run, install, generate, list, or run a command of their own.
RUNNERS_NO_CHECK = [
    "ng build", "ng serve", "ng generate component x", "ng new x", "ng version", "ng add x", "ng deploy", "ng update",
    "ng test --help", "dbt run", "dbt build", "dbt compile", "dbt seed", "dbt deps", "dbt docs generate", "dbt ls",
    "gleam build", "gleam run", "gleam format", "gleam add x", "gleam new x", "gleam deps download", "gleam docs build",
    "dune build", "dune exec main", "dune fmt", "dune clean", "dune promote",
    "lein deps", "lein uberjar", "lein run", "lein repl", "lein test-refresh", "lein install", "lein new app x",
    "mage -l", "mage -h test", "mage -init", "mage -clean", "mage -version", "mage build",
    "task --list", "task -l", "task -a", "task --list-all", "task --init", "task -h", "task build", "task --dry test",
    "task test --dry", "task -n test", "task --summary test", "task --status test", "sudo task --dry test",
    "task -d tests build", "task --dir tests build", "task -t lint build",
    "composer install", "composer update", "composer validate", "composer check-platform-reqs", "composer diagnose",
    "composer dump-autoload", "composer require phpunit/phpunit", "composer require test-pkg",
    "composer run-script post-install", "composer run-script -l", "composer run-script -l test",
    "composer run-script --list test", "composer -d web install", "composer -d tests install",
    "composer --working-dir tests install", "bash -c 'composer validate'", "composer run test:fix",
    "task", "mage", "composer", "lein", "gleam", "ng", "dune", "dbt", "dbt --version",
    *(f"{runner} {task}" for runner in ("composer", "task") for task in NOT_CHECK_TASKS),
]
LISTS_OR_SETS_UP = [
    "make -C tests build", "cargo -C test build", "ruff --isolated clean", "ruff --config x clean",
    "ruff -q rule E501", "ruff check --show-settings", "tox list", "tox l", "tox config", "tox quickstart",
    "tox depends", "tox --showconfig", "tox -lv", "tox -vl", "nox -lv", "ctest -show-only", "ctest -print-labels",
    "ctest -help", "ctest -NV", "ctest --list-presets", "go test -n", "go test -c", "go test -run=^$",
    "go test -run '^$' ./...", "go test -help", "pylint --list-groups", "pylint --generate-rcfile",
    "pylint --help-msg", "jest -v", "eslint --env-info", "eslint -v", "pytest --collectonly",
    "pytest --fixtures-per-test", "pytest -V", "bash -n <<EOF\npytest\nEOF", "bash -o noexec -c pytest",
    "just -f tests build", "just --justfile tests build", "just -d test build", "just --working-directory test build",
    "go -C test build", "pylint --list-msgs-enabled", "tox --listenvs-all", "ctest --print-labels",
    "ruff check --show-files", "pylint --list-conf-levels", "pylint --list-extensions",
    "pylint --generate-toml-config", "pylint --full-documentation", "pylint --long-help", "cargo -Z test build",
    "cargo --color test build", "cargo --manifest-path test build", "tox -e py --notest", "tox --notest",
    "tox -e py --notest -- -x", "make -I test build", "make -o test build", "make -W test build",
    "tox -c tox.ini list", "tox --conf tox.ini list", "bash -O extglob -n <<EOF\npytest\nEOF",
    "bash +O extglob -n <<EOF\npytest\nEOF",
    *(f"{runner} {task}" for runner in ("make", "npm run", "yarn", "pnpm", "bun run") for task in NOT_CHECK_TASKS),
]
PLAIN_RUNS = [
    "ruff check .", "tox -e py", "ctest --output-on-failure", "go test ./...", "jest --ci", "pylint src", "eslint .",
    "pytest -q", "make test", "npm test", "npm run test:unit", "make lint", "npm run lint:css", "make test-e2e",
    "npm run check-types", "cargo +nightly test", "go test -count=1 ./...", "tox -e lint",
]


def nested(shell: str, depth: int, inner: str = "pytest") -> str:
    """`inner` run through `depth` shells, each holding the next as one quoted word."""
    for _ in range(depth):
        inner = shell + shlex.quote(inner)
    return inner


# BEGIN round rows
# Constructs the reader does not model. Each row reads as no check, though some shells run `pytest` on it: the
# reader asks where it can not tell. GATED_CHECK rows run `pytest` in all three shells and read as a check.
GATED_NO_CHECK = (
    'f() { pytest; }; trap f EXIT', 'trap pytest EXIT', 'f() { pytest; }; unset f; f', 'unset -f f && pytest',
    'unfunction f; pytest', 'readonly x=1; x=2 || exit; pytest', 'declare -f f; pytest', 'export -n x; pytest',
    'local x; pytest', 'UID=1; pytest', 'export PPID=1 || pytest', 'coproc pytest', 'setopt extendedglob && pytest',
    'emulate sh; pytest', 'zmodload zsh/datetime; pytest', 'autoload -U compinit; pytest', 'exec 3>f; pytest >&3',
    'pytest 3>&-', 'exec {fd}>f; pytest >&$fd', 'true >&3 && pytest', '{ exit; } >&3; pytest', 'x=$(exit 3) && pytest',
    'x=$(! true) && pytest', '! ! true; pytest', 'time -p true || exit; pytest', '/usr/bin/time -f x pytest',
    'timeout -k 5 pytest', 'timeout 1e9 pytest', 'timeout 5s pytest', 'env -0 true || pytest', 'env -S true || pytest',
    'env -P /usr/bin true || pytest', 'nice -5 pytest', 'nice -n -5 pytest', 'nice -n x pytest', 'command -p pytest', 'set -e; false; pytest',
    'set -o errexit; false; pytest', 'set +e; false; pytest', 'set -n; pytest', 'x=1 >f || pytest', 'x=1 > f || pytest',
    'x=1 2>&1 || pytest', 'x=1 exec|| f', 'x=1 exec || pytest', 'f() { pytest; }; x=1 exec|| f',
    'f() { pytest; }&& { exit; } & f', 'f() { pytest; } && true & f', 'true && f() { pytest; } & f',
    'f() { g() { pytest; }; }; (f | g)', 'f() { g() { pytest; }; }; f; g', 'pytest; (echo ${x)', 'x=(a ${false)) && pytest',
    '{ pytest; } ! true', '{ pytest; } x', 'f() { pytest; } x', 'echo ${x:-$({ pytest; })}', 'f() { pytest; }; kill -9 $$; f',
    'eval -- exit; pytest', 'f() { pytest; } & f', 'x=1 exec 2>&1 || pytest', 'nohup exec pytest', 'nice exec pytest',
    'timeout 5 eval pytest', 'env FOO=1 exec pytest', 'env -i exec pytest', 'stdbuf -o0 exec pytest', 'nice -n 5 exec pytest',
    'sudo -u bob exec pytest', 'command exec pytest', 'caffeinate -i eval pytest',
    "bash -o pipefail -c 'false | true && pytest'", "zsh -o pipefail -c 'false | true && pytest'", "$'set' -n; pytest",
    '$"set" -e; false; pytest', "$'kill' -9 $$; pytest", "$'readonly' x=1; x=2 || exit; pytest", 'builtin eval true || pytest',
    "bash -e -c 'false; pytest'", "bash -ec 'false; pytest'", "sh -e -c 'false; pytest'", 'shopt -so noexec; pytest',
    "bash -eu -o pipefail -c '(exit 1); pytest'", 'shopt -s -o noexec; pytest',
    'kill -9 ${$}; pytest', 'kill -9 $BASHPID; pytest', '/bin/kill -9 $$; pytest',
)
# Spellings of the gated classes: `$'...'`, a line continuation, a `${x:-word}`, a word before the command, a later
# `exit` in a substitution. None of the three shells runs `pytest` on most of them, and they split on the rest.
GATE_SPELLINGS = (
    "[ a ] || exit 1 || true || exit & echo `pytest`",
    "set -$'n'; pytest",
    "set -x$'n'; pytest",
    "set -$'e' -$'n'; pytest",
    "{ set -$'n'; }; pytest",
    "(set -$'n'; pytest)",
    "true && set -$'n'; pytest",
    "set -$'n'\npytest",
    'zsh -c "set -\\$\'n\'; pytest"',
    'bash -c "set -\\$\'n\'; pytest"',
    '$"readonly" x=1; x=2 || exit; pytest',
    '${x:-readonly} x=1; x=2 || exit; pytest',
    "$'declare' -r x=1; x=2 || exit; pytest",
    "$'typeset' -r x=1; x=2 || exit; pytest",
    "$'trap' exit ERR; false; pytest",
    "$'trap' 'exit' DEBUG; pytest",
    '${x:-trap} exit ERR; false; pytest',
    "$'set' -e; false; pytest",
    '${x:-set} -e; false; pytest',
    "set $'-e'; false; pytest",
    "set -$'e'; false; pytest",
    "set $'-n'; pytest",
    "$'set' -o noexec; pytest",
    "set -$'o' noexec; pytest",
    "$'setopt' err_exit; false; pytest",
    "$'setopt' noexec; pytest",
    "$'unsetopt' exec; pytest",
    "f() { pytest; }; $'unset' -f f; f",
    'f() { pytest; }; ${x:-unset} -f f; f',
    "f() { pytest; }; $'unfunction' f; f",
    "f() { pytest; }; $'kill' -9 $$; f",
    'f() { pytest; }; kill -9 ${$}; f',
    'f() { pytest; }; kill                                         -9 $$; f',
    'f() { pytest; }; kill -9 $BASHPID; f',
    "$'coproc' pytest",
    "nice -n 5 $'exec' pytest",
    "env $'-S' true || pytest",
    "env -i $'-S' true || pytest",
    "env $'-P' /usr/bin true || pytest",
    "/usr/bin/time $'-o' f true || pytest",
    'x=$({ exit 3; }) && pytest',
    'x=$(true; exit 3) && pytest',
    'x=$(builtin exit 3) && pytest',
    'x=$(f() { return 3; }; f) && pytest',
    'x=$(true && ! true) && pytest',
    'x=$(true; ! true) && pytest',
    'f()\n{ g() { pytest; }; }; (f | g)',
    'f()\n{ g() { pytest; }; }; f | g',
    'trap exit ERR; false; pytest',
    'unsetopt exec; pytest',
    'shopt -so errexit; false; pytest',
    'EUID=1 || exit; pytest',
    'PPID=1 || exit; pytest',
    'BASHOPTS=1 || exit; pytest',
    'SHELLOPTS=1 || exit; pytest',
    'options=(exec off); pytest',
    'time options+=(exec off); pytest',
    'f() { pytest; }; kill -s KILL $$; f',
    '{ pytest; } 10<nofile',
    'exec {fd}>f; pytest',
    'x=$(exit 1000) && pytest',
    'x=$(exit -1) && pytest',
    '!  ! true; pytest',
    "$'\\x74rap' exit ERR; false; pytest",
    't\\rap exit ERR; false; pytest',
    'set -t; true; pytest',
    'set -x -e; false; pytest',
    'f() { pytest; }; unhash -f f; f',
    'f() { pytest; }; disable -f f; f',
    'echo ${long_name:-$({ pytest; })}',
    'exec true && true & pytest',
    'return && true & pytest',
    'logout && true & pytest',
    'f() { { g() { pytest; }; }; }; (f | g)',
    'function f { function g { pytest; }; }; (f | g)',
    'typeset -r x=1; x=2 || exit; pytest',
    'command declare -r x=1; x=2 || exit; pytest',
    'x=1 declare -r y=1; y=2 || exit; pytest',
    'true & typeset -r x=1; x=2 || exit; pytest',
    '(typeset -r x=1; x=2 || exit; pytest)',
    '{ typeset -r x=1; x=2 || exit; pytest; }',
    'echo `typeset -r x=1; x=2 || exit; pytest`',
    'nice -n ١ pytest',
    '/usr/bin/nohup exec pytest',
    'env A=1 -u B pytest',
    '/opt/homebrew/bin/gtimeout 5 exec pytest',
    'arch exec pytest',
    'false || exit 1 || true || exit & echo `pytest`',
    '2>/dev/null declare -r x=1; x=2; pytest',
    '2>/dev/null typeset -r x=1; x=2; pytest',
    'if false; then :; elif declare -r x=1; then :; fi; x=2; pytest',
    'noglob declare -r x=1; x=2; pytest',
    'nocorrect declare -r x=1; x=2; pytest',
    'repeat 1 declare -r x=1; x=2; pytest',
    "set +$'n' -$'n'; pytest",
    'eval "set -\\$\'n\'"; pytest',
    'se\\\nt -n; pytest',
    'set -\\\nn; pytest',
    'se\\\nt -o noexec; pytest',
    'set -\\\no noexec; pytest',
    'se\\\ntopt noexec; pytest',
    'if true; then function f { pytest; }; fi; unset f; f',
    '! function f { pytest; }; unset f; f',
    'tr\\\nap exit ERR; false; pytest',
    "declare -$'r' x=1; x=2; pytest",
    'f() { pytest; }; un\\\nset -f f; f',
    'ki\\\nll $$; pytest',
    '2>/dev/null exec >&-; pytest >&1',
    'noglob exec >&-; pytest >&1',
    'true\nfunction f { pytest; }\nunset f\nf',
    '${x-trap} exit ERR; false; pytest',
    '${x-readonly} x=1; x=2; pytest',
    '${x-set} -n; pytest',
    'f() { pytest; }; ${x-unset} -f f; f',
    'kill ${$}; pytest',
    'x=$( (exit 1) ) && pytest',
    'x=$(eval exit 1) && pytest',
    'x=$(return 1) && pytest',
    'TRAPZERR() { exit; }; false; pytest',
    'function TRAPZERR { exit; }; false; pytest',
    'TRAPDEBUG() { exit; }; pytest',
    'set -u; : $zz; pytest',
    'set -r; pytest >o',
    'set -b; pytest',
    'shopt -os noexec; pytest',
    'shopt -s -o nounset; : $zz; pytest',
    'ulimit -u 1; pytest',
    'status=1; pytest',
    'ARGC=1; pytest',
    'BASH_VERSINFO=1; pytest',
    'integer -r x=1; x=2; pytest',
    'float -r x=1; x=2; pytest',
    'exec eval pytest',
    'uv run eval pytest',
    'npx eval pytest',
    'bundle exec eval pytest',
)
GATED_CHECK = (
    '{ pytest; } && pytest', '{ pytest; }; pytest', 'x=1 exec; pytest', 'f() { pytest; }; x=1 exec; f',
    'x=1 2>&1 && pytest', 'x=1 >f && pytest', 'x=1 >f; pytest', 'f() { pytest; } && true; f', 'f() { pytest; }; f &',
    'true && pytest &', 'env -i x=1 true; pytest', 'echo ${x}; pytest', '{ pytest; } 2>&1', 'unset x && pytest',
    'nice -n 5 pytest', 'nice -n 19 pytest -q', 'nice -n 5 -- pytest', 'x=1 exec pytest', 'FOO=1 eval pytest',
    '/usr/local/bin/pytest', 'cd /usr/local/lib && pytest', 'pytest tests/local/test_a.py', 'cd ~/trap && pytest',
    "bash -lc 'pytest'", "grep '$' f; pytest", 'builtin eval pytest', 'shopt -s extglob; pytest',
    'echo $local; pytest', 'echo ${UID}; pytest', 'kill %1 & echo $$; pytest', 'echo a.3>f; pytest', 'pytest >&-',
    'false && exit || true <&0; pytest', 'false && exit || true &>/dev/null; pytest', 'echo declare -r x; pytest',
    'command -v nosuchcmd || pytest', 'command -V nosuchcmd || pytest', 'timeout 12345678 pytest', 'pytest; timeout',
    'ulimit -s 512; pytest', 'x=$(git rev-parse HEAD) && pytest', 'timeout 5 bundle exec rspec',
)

# Rows the shells settle: none runs `pytest` for the first, all three run it for the second.
SHELL_RULED_NO_CHECK = (
    "exit && true & pytest", "true && exit && true & pytest", "false || exit || true & pytest",
    "f() { exit; }; { exit; } & f; pytest", "f() { exit; }; { exit; } | cat; f; pytest",
    "f() { exit; }; if true; then exit; fi & f; pytest", "f() { exit; }; while true; do exit; done & f; pytest",
    "f() { exit; }; { exec true; } & f; pytest", "cat </dev/null | f() { exit; }; f; pytest",
    "f() { :; }; cat </dev/null | f() { exit; }; f; pytest", "f() { exit; }; cat </dev/null | f() { :; }; f; pytest",
    "f() { exit; }; exec; f; pytest", "f() { exit; }; x=1 exec; f; pytest", "pytest && && echo", "pytest; && true",
    "pytest ; || true", "pytest ; | true", "pytest & && true", "pytest & | true", "! && pytest", "time | pytest",
    "echo ${x:-a;pytest }", "echo ${x:-a|pytest }", "x=${y:-a;pytest }", "echo ${x#a;pytest }",
    "echo ${x:-{a}; pytest", "echo $((pytest))", "pytest & 2>&1 & true", "x=a &>/dev/null& pytest",
    "{ time { false; } && pytest; }", "f() { pytest; }; exit|| f", "f() { pytest; }; exit >f; f",
    "f() { pytest; }; return; f", "f() { pytest; }; logout; f", "if false; then a && true; fi || pytest",
    "if true; then :; elif true; then false; fi || pytest", "true && f () { :; } || pytest",
    "true && function f { :; } || pytest", "/opt/homebrew/bin/gtimeout 5 true || pytest", "ifx f() { pytest; }; f",
    "eval f () { :; } || pytest", "pytest; function f{ {", "true >f || exec pytest &", "x+=a() { :; }; pytest",
    "x=$(false ;) && pytest", "typeset x=(a) || pytest", "pytest; function {",
    "for i in a b| do f() { pytest; }; f; done", "if true| then false; else true; fi || pytest",
    "if true; then f() { :; }| fi || pytest", "pytest; || true", "pytest; | true", "pytest; |& true",
    "pytest & || true", "if true&& then true; else false; fi || pytest", "if true; then true| fi | pytest",
    "for i in a b; do f() { pytest&& }; f; done", "{ f() { pytest&& }; f; } | cat",
    "if true; then false; else true|| fi || pytest", "pytest; ; true", "x=$((pytest))", "timeout 5 ! pytest",
    "nice ! pytest", "x=1 ! pytest", "FOO=1 ! pytest", "env -u X ! pytest", "export x=(a) >f || false || pytest",
    "{ ! f() { :; }; } && pytest", "true && if true; then false & fi || pytest", "(true || f() { :; pytest; })",
    "{ true || f() { :; pytest; }; }", "exit 0 2>/dev/null; f", "exit && f", "eval exit; f", "g() { exit; }; g; f",
    "! exit; f", "time exit; f", "builtin exit; f", "command exit; f", "! | pytest", "x=1 time true || exit; pytest",
    "export 'a b'; pytest", "export a-b; pytest", "eval a[1]=1 true; pytest", "env ! pytest", "nohup ! pytest",
    "command ! pytest", "sudo ! pytest", "export x=(a) || pytest", "true && { false & } || pytest",
    "pytest; function {;", "pytest; function { true; }", "function { pytest; }", "echo a{ ; case x in; fi; pytest",
    "echo a{; case x in; fi; pytest", "{ case x in; fi; pytest", "case x in; fi; pytest", "case x in; esac; pytest",
    "( true || f() { :; pytest; } )", "{ false || f() { :; pytest; }; }", "{ false && f() { :; pytest; }; }",
    "{ true && f() { :; pytest; }; }", "case x in x) exec true;; esac; pytest", "((pytest))",
    "echo function foo { :; }; pytest", "x=1 function f { :; }; pytest", "x=1 f() { :; }; pytest",
    "command function f { :; }; pytest", "command f() { :; }; pytest", "echo f() { :; }; pytest",
    "x=$(false) 2>&1 && pytest", "env -u pytest", "env -i X=1 pytest", "command -v pytest", "command -V pytest",
    "pytest ; ; true", "pytest ;; true", "true ; ; pytest", "pytest ; & true", "true ; & pytest", "pytest ; && true",
    "pytest ;&& true", "true ; && pytest", "pytest ;|| true", "true ; || pytest", "pytest ;| true", "true ; | pytest",
    "pytest ; |& true", "pytest ;|& true", "true ; |& pytest", "pytest ; ;; true", "pytest ;;; true",
    "true ; ;; pytest", "pytest ; ;& true", "pytest ;;& true", "true ; ;& pytest", "pytest ; ;;& true",
    "pytest ;;;& true", "true ; ;;& pytest", "pytest ; &| true", "pytest ;&| true", "true ; &| pytest",
    "pytest ; &! true", "pytest ;&! true", "true ; &! pytest", "pytest & ; true", "pytest &; true", "true & ; pytest",
    "true & & pytest", "pytest &&& true", "true & && pytest", "pytest &|| true", "true & || pytest", "pytest &| true",
    "true & | pytest", "pytest & |& true", "pytest &|& true", "true & |& pytest", "pytest & ;; true",
    "pytest &;; true", "true & ;; pytest", "pytest & ;& true", "pytest &;& true", "true & ;& pytest",
    "pytest & ;;& true", "pytest &;;& true", "true & ;;& pytest", "pytest & &| true", "pytest &&| true",
    "true & &| pytest", "pytest & &! true", "true & &! pytest", "pytest && ; true", "pytest &&; true",
    "true && ; pytest", "true && & pytest", "pytest && && true", "pytest &&&& true", "true && && pytest",
    "pytest && || true", "pytest &&|| true", "true && || pytest", "pytest && | true", "true && | pytest",
    "pytest && |& true", "pytest &&|& true", "true && |& pytest", "pytest && ;; true", "pytest &&;; true",
    "true && ;; pytest", "pytest && ;& true", "pytest &&;& true", "true && ;& pytest", "pytest && ;;& true",
    "pytest &&;;& true", "true && ;;& pytest", "pytest && &| true", "pytest &&&| true", "true && &| pytest",
    "pytest && &! true", "pytest &&&! true", "true && &! pytest", "pytest || ; true", "pytest ||; true",
    "true || ; pytest", "pytest ||& true", "true || & pytest", "pytest || && true", "pytest ||&& true",
    "true || && pytest", "pytest || || true", "pytest |||| true", "true || || pytest", "pytest || | true",
    "pytest ||| true", "true || | pytest", "pytest || |& true", "pytest |||& true", "true || |& pytest",
    "pytest || ;; true", "pytest ||;; true", "true || ;; pytest", "pytest || ;& true", "pytest ||;& true",
    "true || ;& pytest", "pytest || ;;& true", "pytest ||;;& true", "true || ;;& pytest", "pytest || &| true",
    "pytest ||&| true", "true || &| pytest", "pytest || &! true", "pytest ||&! true", "true || &! pytest",
    "true || ! pytest", "pytest | ; true", "pytest |; true", "true | ; pytest", "pytest | & true", "true | & pytest",
    "pytest | && true", "pytest |&& true", "true | && pytest", "pytest | || true", "true | || pytest",
    "pytest | | true", "true | | pytest", "pytest | |& true", "true | |& pytest", "pytest | ;; true",
    "pytest |;; true", "true | ;; pytest", "pytest | ;& true", "pytest |;& true", "true | ;& pytest",
    "pytest | ;;& true", "pytest |;;& true", "true | ;;& pytest", "pytest | &| true", "pytest |&| true",
    "true | &| pytest", "pytest | &! true", "pytest |&! true", "true | &! pytest", "pytest | ! true",
    "pytest |! true", "true | ! pytest", "pytest |& ; true", "pytest |&; true", "true |& ; pytest",
    "pytest |& & true", "true |& & pytest", "pytest |& && true", "pytest |&&& true", "true |& && pytest",
    "pytest |& || true", "pytest |&|| true", "true |& || pytest", "pytest |& | true", "true |& | pytest",
    "pytest |& |& true", "pytest |&|& true", "true |& |& pytest", "pytest |& ;; true", "pytest |&;; true",
    "true |& ;; pytest", "pytest |& ;& true", "pytest |&;& true", "true |& ;& pytest", "pytest |& ;;& true",
    "pytest |&;;& true", "true |& ;;& pytest", "pytest |& &| true", "pytest |&&| true", "true |& &| pytest",
    "pytest |& &! true", "pytest |&&! true", "true |& &! pytest", "pytest |& ! true", "true |& ! pytest",
    "! & pytest", "! || pytest", "! |& pytest", "pytest ! ;; true", "pytest !;; true", "! ;; pytest",
    "pytest ! ;& true", "pytest !;& true", "! ;& pytest", "pytest ! ;;& true", "pytest !;;& true", "! ;;& pytest",
    "pytest ! &| true", "pytest !&| true", "! &| pytest", "! &! pytest", "time & pytest", "time && pytest",
    "time || pytest", "time |& pytest", "pytest time ;; true", "pytest time;; true", "time ;; pytest",
    "pytest time ;& true", "pytest time;& true", "time ;& pytest", "pytest time ;;& true", "pytest time;;& true",
    "time ;;& pytest", "pytest time &| true", "pytest time&| true", "time &| pytest", "time &! pytest",
    "pytest &| ; true", "pytest &|; true", "true &| ; pytest", "pytest &| & true", "true &| & pytest",
    "pytest &| && true", "pytest &|&& true", "true &| && pytest", "pytest &| || true", "pytest &||| true",
    "true &| || pytest", "pytest &| | true", "true &| | pytest", "pytest &| |& true", "pytest &||& true",
    "true &| |& pytest", "pytest &| ;; true", "pytest &|;; true", "true &| ;; pytest", "pytest &| ;& true",
    "pytest &|;& true", "true &| ;& pytest", "pytest &| ;;& true", "pytest &|;;& true", "true &| ;;& pytest",
    "pytest &| &| true", "pytest &|&| true", "true &| &| pytest", "pytest &| &! true", "pytest &|&! true",
    "true &| &! pytest", "pytest &| ! true", "pytest &|! true", "true &| ! pytest", "pytest &! & true",
    "pytest &!& true", "true &! & pytest", "pytest &! && true", "pytest &!&& true", "true &! && pytest",
    "pytest &! || true", "pytest &!|| true", "true &! || pytest", "pytest &! | true", "pytest &!| true",
    "true &! | pytest", "pytest &! |& true", "pytest &!|& true", "true &! |& pytest", "pytest &! ;; true",
    "pytest &!;; true", "true &! ;; pytest", "pytest &! ;& true", "pytest &!;& true", "true &! ;& pytest",
    "pytest &! ;;& true", "pytest &!;;& true", "true &! ;;& pytest", "pytest &! &| true", "pytest &!&| true",
    "true &! &| pytest", "pytest &! &! true", "pytest &!&! true", "true &! &! pytest",
    "true | eval a[1]=1 true; pytest", "pytest; echo (true)", "pytest; echo -p (true)",
    "((\"h\")); eval g; case x in y) case x in (h) :;; esac;; esac; function h { (return); pytest; }",
    "echo $((1)) || & true & echo `pytest`", "echo $((1)) || x=( $(do) ) & (pytest)",
    "echo $((1)); function f() && true && pytest", "echo a} & echo $((1)) || true && pytest",
    "echo a}b | eval a[1]=1 true; pytest", "eval a[1]=1 true && (pytest)", "eval a[1]=1 true && echo `pytest`",
    "eval a[1]=1 true && true && pytest", "eval a[1]=1 true || false || pytest",
    "eval a[1]=1 true || false || pytest || true 2>/dev/null || exit", "eval a[1]=1 true || pytest -q",
    "eval a[1]=1 true || pytest | cat", "eval a[1]=1 true; pytest -q", "eval a[1]=1 true; pytest 2>&1",
    "eval a[1]=1 true; true && pytest", "eval a[1]=1 true; { pytest; }", "false || pytest | echo $((1)) && echo (a)",
    "h() { pytest; }; case x in (f) :;; esac; echo $((x=1 h))", "pytest || echo $((1)) || x=(a) time true",
    "pytest; echo $((1))}", "true && pytest || true &&; echo $((1))", "x=( $(do) ) | echo $((1)) || x=$(pytest)",
    "x=1 ! true; pytest", "x=1 y=2 ! true; pytest", "f() ( pytest; }; case x in a|f) :;; esac",
    "echo | time || pytest", "echo || time && pytest",
)
SHELL_RULED_CHECK = (
    "true && exit & pytest", "true && f() { :; } & f; pytest",
    "f() { pytest; }; { exit; } & f", "f() { pytest; }; exec; f", "grep -rn function /dev/null; pytest",
    "echo function foo; pytest", "rg function -l .; pytest", "x=$(true) 2>&1 || exit; pytest",
    "f() { pytest; }; eval -- f", "echo ${x:-\\`echo #\\`}; pytest", "x=a &>/dev/null; pytest &",
    "true && x=(a $(false)) || pytest", "f() { pytest; }; exit& f", "g() { pytest; }; true | g() { :; }& g",
    "if x; then true; elif y; then true; else true; fi && pytest", "{ f() { :; }| false; } || pytest",
    "! f() { pytest; }; f", "x[1]=a}; pytest", "f() { pytest; }; { exit; } | cat; f",
    "/usr/bin/time true || exit; pytest", "time true || exit; pytest", "nohup true || exit; pytest",
    "export x=1 || exit; pytest", "eval x=1 true && pytest", "f() { pytest; }; builtin eval f",
    "eval 'a[1]=1 true'; pytest", "export x='a b'; pytest", "export x=a-b; pytest", "export a_b=1; pytest",
    "! pytest", "{ true; } > /dev/null && pytest", "! f() { :; }; pytest", "( exec true | cat ); pytest",
    "echo $((1+1)); pytest", "x=$((1+$(pytest)))", "(( 1 )) && pytest", "echo $(( 1 + 2 )); pytest",
    "echo ${x:-a}; pytest", "echo ${x:-$(pytest)}", "echo ${x:-a&&b}; pytest", "echo ${x:-a>b}; pytest",
    "echo ${#x}; pytest", "echo ${x%;*}; pytest", "echo ${x:-a;b} && pytest", "x=1 2>&1 || exit; pytest",
    "timeout 0 pytest", "timeout   5 pytest", "timeout 5  pytest", "pytest ; ! true", "pytest ;! true",
    "true ; ! pytest", "pytest && true", "pytest &&! true", "pytest & ! true", "pytest &! true", "true & ! pytest",
    "pytest && ! true", "true && ! pytest", "pytest || ! true", "pytest ||! true", "pytest || true",
    "pytest ! ; true", "pytest !; true", "pytest ! & true", "pytest !& true", "pytest ! && true", "pytest !&& true",
    "pytest ! || true", "pytest !|| true", "pytest ! | true", "pytest !| true", "pytest ! &! true", "pytest !&! true",
    "pytest !! true", "pytest time ; true", "pytest time; true", "pytest time & true", "pytest time& true",
    "pytest time && true", "pytest time&& true", "pytest time || true", "pytest time|| true", "pytest time | true",
    "pytest time| true", "pytest time &! true", "pytest time&! true", "pytest time ! true", "pytest time! true",
    "time ! pytest", "pytest &!! true", "pytest; eval a[1]=1 true", "pytest 2>&1; eval a[1]=1 true",
    "pytest; echo $((1))", "echo $((1)); pytest 2>&1", "pytest -q & eval a[1]=1 true", "pytest; export a-b",
    "pytest; export 'a b'", "pytest; export a-b || true", "pytest; typeset a-b", "pytest; eval a[1]=1",
    "pytest; eval a[1]=1 true && echo", "eval a[1]=1 true | pytest 2>&1", "eval a[1]=1 true & pytest 2>&1",
    "eval a[1]=1 true | true && pytest", "pytest; time (true)",
    "eval a[1]=1 true & echo `pytest` || eval a[1]=1 true", "eval a[1]=1 true & { pytest; } | echo case",
    "eval a[1]=1 true | (pytest)", "f() { exit; } | pytest 2>&1; echo $((1))",
    "f() { exit; }; pytest 2>&1; echo $((1))", "false && exit & eval a[1]=1 true & (pytest)",
    "false && exit || pytest | cat; echo $((1))", "logout | echo $((1)); pytest 2>&1",
    "pytest; case x in a|g) :;; esac; if true; then function g { (return); pytest; }; fi; \"h\"", "UID2=1; pytest",
    "x=1 !true; pytest", "! x=1 pytest", "echo '${x:-{a}'; pytest",
    "echo \"${x:-{}\"; pytest", "node -e 'console.log(`${JSON.stringify({a:1})}`)'; pytest", "echo | time && pytest",
    "! f() { :; } || pytest", "true && ! f() { :; } || pytest", "! function f { :; } || pytest",
    "echo function f {} ; pytest", "{ echo function f {; }; pytest",
)
# END round rows


class CheckReading(Sandbox):
    def test_a_command_that_only_lists_or_fixes_or_that_ends_or_refuses_its_shell_is_no_check(self):
        for command in NO_CHECK:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check({"cwd": str(self.project)}, command))

    def test_the_checks_beside_those_commands_still_count(self):
        for command in STILL_CHECKS:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
        self.assertTrue(gates.is_check("ruff clean && pytest -q"))
        self.assertTrue(gates.is_check("make lint-fix && make lint"))

    def test_no_form_of_a_tool_the_reader_does_not_count_is_a_check(self):
        hook = {"cwd": str(self.project)}
        for command in NOT_COUNTED:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))

    def test_a_check_run_through_a_runner_or_beside_shell_syntax_that_leaves_it_running_counts(self):
        hook = {"cwd": str(self.project)}
        for command in RUNNERS_COUNTED:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
                self.assertTrue(gates._project_check(hook, command))

    def test_the_builds_installs_lists_and_own_commands_of_those_runners_are_no_check(self):
        hook = {"cwd": str(self.project)}
        for command in RUNNERS_NO_CHECK:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))

    def test_a_project_folder_that_cannot_be_resolved_reads_the_command_as_it_is(self):
        # A resolve error must not escape the read at a turn's end, which would leave the Stop hook with no answer.
        self.assertTrue(gates._project_check({"cwd": str(self.project) + "\0x"}, "pytest"))
        self.assertFalse(gates._project_check({"cwd": str(self.project) + "\0x"}, "echo hi"))

    def test_a_check_script_in_the_folder_the_environment_names_counts_from_a_deeper_folder(self):
        (self.project / "sub").mkdir()
        (self.project / "run_checks.sh").write_text("pytest\n")
        hook = {"cwd": str(self.project / "sub")}
        self.assertTrue(gates._project_check(hook, "sh ../run_checks.sh"))
        self.assertTrue(gates._project_check(hook, f"sh {(self.project / 'run_checks.sh').as_posix()}"))  # a shell reads a backslash as an escape

    def test_an_unexpected_error_in_a_hook_run_is_no_check(self):
        with mock.patch.object(gates, "_project_roots", side_effect=KeyError), mock.patch.object(gates, "_report"):
            self.assertFalse(gates._project_check({"cwd": str(self.project)}, "pytest"))

    def test_a_hook_run_that_fails_to_read_its_folders_reads_the_command_as_it_is(self):
        with mock.patch.object(gates, "_project_roots", side_effect=OSError), mock.patch.object(gates, "_report"):
            self.assertTrue(gates._project_check({"cwd": str(self.project)}, "pytest"))

    def test_the_project_folders_of_a_hook_run_are_resolved_once(self):
        hook, calls, resolve = {"cwd": str(self.project)}, [], Path.resolve

        def counting(path, *args, **kwargs):
            calls.append(path)
            return resolve(path, *args, **kwargs)
        with mock.patch.object(Path, "resolve", counting):
            gates._project_check(hook, "pytest")
            first = len(calls)
            for _ in range(5):
                gates._project_check(hook, "pytest")
        self.assertGreater(first, 0)
        self.assertEqual(len(calls), first)

    def test_a_known_tool_that_lists_prints_or_runs_a_setup_task_is_no_check(self):
        for command in LISTS_OR_SETS_UP:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))

    def test_a_list_flag_after_the_separator_goes_to_the_program_tox_or_nox_starts(self):
        for command in ("tox -e py -- -l", "nox -s tests -- -l", "tox -- -l"):
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
        self.assertFalse(gates.is_check("tox -e py -l"))

    def test_a_long_run_of_separators_reads_in_linear_time(self):
        command = "yarn foo -- " * 83_333 + "true"  # 1 MB: the square of its length is minutes
        start = time.process_time()
        self.assertFalse(gates.is_check(command))
        self.assertLess(time.process_time() - start, 5 * SLOWDOWN)

    def test_long_runs_of_flags_runners_and_shell_syntax_read_in_linear_time(self):
        for command in ("task -" + "a" * 100_000 + "1 test", "task -" + "z" * 100_000 + "1 test",
                        "task test -- " * 8_000, "composer " + "-d x " * 20_000 + "test",
                        "mage " + "-v " * 30_000 + "test", "dbt " + "--profiles-dir x " * 6_000 + "test",
                        "make -" + "n" * 100_000 + "! test", "pytest; " + "if-ok; " * 20_000,
                        "(x) " * 30_000 + "done", "}>" * 49_000, "echo " + "a}>b" * 20_000,
                        "a=1;" * 24_000 + "pytest", "(a" * 49_000, "echo hi; " + "(x" * 45_000,
                        "echo " + ";a=" * 33_000, "false && " * 11_000 + "pytest", "! true && { " * 8_000 + "pytest",
                        "echo x=(a) " * 20_000, "x=(a) " * 10_000 + "pytest", "x=(" * 50_000 + "pytest",
                        "if a; then b; else c; fi; " * 3_800 + "pytest", "command " + "a=1 " * 50_000 + "pytest",
                        "gradle " + "-x test " * 25_000, "gradle -x test " + "Test" * 30_000 + "-",
                        "(a; b) " * 8_000 + "pytest", "x=$(a && b) " * 8_000 + "pytest",
                        "(a; " * 8_000 + "b" + ")" * 8_000, "case x in a|do) b;; esac; " * 3_700 + "pytest",
                        "for x in " * 11_000 + "a", "echo $x=(a) " * 8_000, "=(" * 25_000, "(x) if " * 14_000,
                        "{ x; } for " * 9_000, "x=$(" * 15_000 + ")" * 15_000,
                        "case a in (x) if a; then b; fi;; esac; " * 2_500, "(a) >f; " * 10_000,
                        "if a; then false && b; fi; " * 3_500 + "pytest", "(false && a) " * 7_000 + "pytest",
                        "case a in a) false && b;; esac; " * 3_000, "a(b) " * 20_000, "(a) b; " * 14_000,
                        "nohup -- " * 11_000 + "pytest", ":||x;" * 10_000 + "pytest",
                        "a " * 20_000 + "then " * 10_000 + "f() { :; }", "function " * 11_000 + "f",
                        "case x in a) :;;& " * 5_000 + "esac", "echo `a`; " * 11_000, "( ); " * 19_000,
                        "time " * 19_000 + "a=1 pytest", "x=1 time " * 11_000 + "pytest", "f() { pytest; }; " * 5_000,
                        "f() { :; }; " + "f; " * 20_000, "exec true | " * 8_000 + "pytest",
                        "x=$(" * 50_000 + "pytest", 'echo "$(' * 40_000 + "pytest", "x=($(" * 20_000 + "pytest",
                        "exec true $(" * 12_000 + "pytest", "echo `a` " * 15_000 + "; pytest",
                        "a=(x # )\n" * 30_000 + "pytest", "if { true; } then " * 8_000 + "pytest",
                        "env " + "a=1 " * 50_000 + "pytest", "f() { :; }; " + "case a in a|b) f;; esac; " * 3_500,
                        "f() { :; }; " + "select x in a b; do f; done; " * 3_000,
                        "f() { :; }; " + "echo 'a b' \"c $(f)\" d; " * 3_000, "f() { :; }; " + 'echo "$(f) ' * 7_000,
                        "{(a);}; " * 12_000,
                        "eval 'false && exec y'; " * 4_000 + "pytest", "eval \"eval 'eval \\\"x\\\"'\"; " * 3_000,
                        "echo { " * 14_000, "false" + "&&x" * 16_500, "true >f || x; " * 7_000,
                        ": >f && x || y; " * 6_000 + "pytest", "exit | cat; " * 7_500 + "pytest",
                        "(exit); " * 10_000 + "pytest", "(f() { :; }); " * 10_000 + "f",
                        "f() { :; } | cat; " * 9_000 + "f", "f() { exit; }; " + "(f); " * 10_000 + "pytest",
                        "f() { exit; }; " + "f | cat; " * 10_000 + "pytest", "f() { :; }; " + "eval f; " * 20_000,
                        "".join(f"f{i}() {{ :; }}; (f{i}); " for i in range(4_000)),
                        "f() { :; }; " + "{ f; } | cat; " * 10_000, "f() { pytest; }; " + "(f() { :; }; f) " * 5_000,
                        "g() { " + "f; " * 7_000 + "}; " + "f() { :; }; g; " * 1_500,
                        "case x in a) :;; esac; echo " + "case " * 13_000, "{ case " * 10_000,
                        "f() { return; }; " * 3_000 + "pytest", "f() { :; }; " + 'echo "$(a)" ' * 6_000,
                        "f() { pytest; }; " + "exit; " * 12_000 + "f",
                        "a0() { :; }; " + "".join(f"a{i}() {{ a{i - 1}; a{i - 1}; }}; " for i in range(1, 25)) + "a24",
                        "x=a} " * 19_000 + "pytest", "x=a " * 19_000 + "pytest && z", "x=a >f " * 10_000 + "pytest &",
                        "x=a; " * 19_000 + "pytest &", "x=$(a) " * 8_000 + "pytest && z",
                        "x=$(false) " * 6_000 + "|| pytest", '"time" x=1 ' * 8_000 + "pytest",
                        "eval x=1 time " * 7_000 + "pytest", "f() { :; }; ( g() { :; }; " + "f; " * 20_000 + ")",
                        "f() { :; }; ( " + "f; " * 20_000 + ")", "echo ${x:-a;b}; " * 6_000 + "pytest",
                        "true;& " * 15_000 + "pytest", "export a-b; " * 8_000 + "pytest",
                        "{ true; } & " * 4_500 + "exit; " * 5_000 + "pytest",
                        "f() { exit; }; " + "true | cat; " * 6_000 + "exit; " * 3_000 + "f; pytest",
                        "x=$((1)) " * 9_000 + "pytest", "env -i " * 15_000 + "pytest"):
            with self.subTest(command=command[:30]):
                start = time.process_time()
                gates.is_check(command)
                self.assertLess(time.process_time() - start, 5 * SLOWDOWN)

    def test_the_plain_runs_of_the_tools_still_count(self):
        hook = {"cwd": str(self.project)}
        for command in PLAIN_RUNS:
            for wrapped in (command, f"sudo {command}", f"bash -c {shlex.quote(command)}", f"cmd /c {command}"):
                with self.subTest(command=wrapped):
                    self.assertTrue(gates.is_check(wrapped))
                    self.assertTrue(gates._project_check(hook, wrapped))

    def test_shells_inside_shells_are_read_down_to_three_and_no_further(self):
        hook = {"cwd": str(self.project)}
        for shell in ("cmd /c ", "cmd.exe /c ", "pwsh -c ", "powershell -Command "):
            with self.subTest(shell=shell):
                self.assertTrue(gates.is_check(shell * 3 + "pytest"))
                self.assertFalse(gates.is_check(shell * 4 + "pytest"))
                self.assertTrue(gates._project_check(hook, shell * 3 + "pytest"))
                self.assertFalse(gates._project_check(hook, shell * 4 + "pytest"))
        for shell in ("bash -c ", "sh -c "):
            with self.subTest(shell=shell):
                self.assertTrue(gates.is_check(nested(shell, 3)))
                self.assertFalse(gates.is_check(nested(shell, 4)))
        # Only the nested part is lost: a check beside it still counts.
        self.assertTrue(gates.is_check("cmd /c " * 4 + "pytest && pytest -q"))
        self.assertTrue(gates.is_check(nested("bash -c ", 4) + "; pytest -q"))

    def test_a_script_past_the_depth_is_no_check(self):
        hook = {"cwd": str(self.project)}
        self.assertTrue(gates._project_check(hook, "cmd /c " * 3 + "sh run_checks.sh"))
        self.assertFalse(gates._project_check(hook, "cmd /c " * 4 + "sh run_checks.sh"))

    def test_a_command_the_reader_fails_on_gets_the_safe_answer(self):
        hook = {"cwd": str(self.project)}
        with mock.patch.object(gates, "_parts", side_effect=RecursionError):
            self.assertFalse(gates.is_check("pytest"))
            self.assertFalse(gates._project_check(hook, "pytest"))
            self.assertTrue(gates._heredoc_writes(hook, "cd web && cat > a.md <<EOF\nhi\nEOF"))
        with mock.patch.object(gates, "_outside_here_strings", side_effect=RecursionError):
            self.assertTrue(gates._heredoc_writes(hook, "@'\nhi\n'@ | Set-Content a.md", True))
        with mock.patch.object(gates, "_bare", side_effect=RecursionError):
            self.assertTrue(gates._detaches("pytest"))
            self.assertTrue(gates._detaches("pytest", True))

    def test_a_reader_error_names_its_type_and_place_on_stderr_and_no_text(self):
        command = "pytest --token=s3cret-value"
        with mock.patch.object(gates, "_parts", side_effect=RecursionError("s3cret-value seen")), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertFalse(gates.is_check(command))
        line = err.getvalue()
        place = re.fullmatch(r"model-router: RecursionError at gates\.py:(\d+); [^\n]*\n", line)
        self.assertIsNotNone(place, line)
        source = Path(gates.__file__).read_text(encoding="utf-8").splitlines()
        self.assertIn("_parts(", source[int(place.group(1)) - 1])  # the plugin's own frame, not the mock's
        for word in ("s3cret", "token", "pytest", "seen"):
            self.assertNotIn(word, line)

    def test_a_hook_run_prints_one_reader_error_line_however_many_fail(self):
        with mock.patch.object(gates, "_parts", side_effect=RecursionError):
            run = gates._one_run(lambda: [gates.is_check("pytest") for _ in range(50)])
            for _ in range(2):
                with contextlib.redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(run(), [False] * 50)
                self.assertEqual(len(err.getvalue().splitlines()), 1, err.getvalue())

    def test_a_reader_error_keeps_the_safe_answer_when_stderr_is_broken(self):
        class Broken:
            def write(self, text):
                raise OSError(errno.EPIPE, "broken pipe")
        closed = io.StringIO()
        closed.close()
        for stderr in (Broken(), closed):
            with self.subTest(stderr=type(stderr).__name__), mock.patch.object(gates, "_parts", side_effect=RecursionError), \
                    contextlib.redirect_stderr(stderr):
                self.assertFalse(gates._one_run(lambda: gates.is_check("pytest"))())

    def test_a_failed_scan_fallback_takes_a_keyword_argument(self):
        def failing(hook_input, tail=None):
            raise RecursionError
        safe = gates._or_else(gates._unscanned)(failing)
        with mock.patch.object(gates.edit_record, "note_shell_edit") as note, contextlib.redirect_stderr(io.StringIO()):
            self.assertIsNone(safe({"session_id": "s1"}, tail="x"))
        note.assert_called_once()

    def test_a_group_a_definition_a_declaration_a_wrapper_or_a_failed_dup_settles_what_follows_it(self):
        hook = {"cwd": str(self.project)}
        skipped = [
            "true >/dev/null || false || pytest", "true >f || false || pytest", "true >f || echo x || pytest",
            "true >f || { false; } || pytest", "true >f || f() { :; } || pytest", "\\time x=1 true && pytest",
            "nohup x=1 true && pytest", "timeout 5 true || pytest", "\\time true || pytest", "'time' true || pytest",
            "timeout 5 false && pytest", "FOO=1 timeout 5 true || pytest", "nohup true || pytest",
            "env x=1 true || pytest", "eval x=1 true || pytest", "command true || pytest",
            "timeout 5 true >f || pytest", "time true || pytest", "! timeout 5 true && pytest", "{ true; } || pytest",
            "( true ) || pytest", "(true) || pytest", "{ false; } && pytest", "( false ) && pytest",
            "! { true; } && pytest", "{ ! true; } && pytest", "{ true; } >f || pytest", "( true ) >f || pytest",
            "if true; then { true; } || pytest; fi", "{ { true; } || pytest; }", "f() { :; } || pytest",
            "f () { :; } || pytest", "function f { :; } || pytest", "function f() { :; } || pytest",
            "f() ( : ) || pytest", "x[1]=a || pytest", "x=(a $(false)) && pytest", "export x=$(false) || pytest",
            "declare x=$(false) || pytest", "typeset x=a || pytest", "export x || pytest",
            "export x=a >f || false || pytest", "f() { pytest; } || pytest", "true >f || exec pytest",
            "true >f || exec pytest || pytest", "{ true; true; } || pytest", "{ :; true; } || pytest",
            "( :; true ) || pytest", "( true; true; ) || pytest", "{ ! true; true; } || pytest",
            "! { true; true; } && pytest", "{ true; true; } >f || pytest", "time ( true ) || pytest",
            "time { true; } || pytest", "time { true; true; } || pytest", "time { false; } && pytest",
            "if time { true; } || pytest; then :; fi", "env -i true || pytest", "env -u X true || pytest",
            "env -u pytest true || pytest", "env -i X=1 true || pytest", "nohup -- true || pytest",
            "if f() { :; } || pytest; then :; fi", "{ f() { :; } || pytest; }",
            "if true; then f() { :; } || pytest; fi", "if function f { :; } || pytest; then :; fi",
            "if f () { :; } || pytest; then :; fi", "env -i pytest", "eval a[1]=1 true && pytest",
            "export 'a b' || pytest",
        ]
        counted = [
            "true >f || false && pytest", "true >f && false || pytest", "true >f || echo a; pytest",
            "true >f || exec pytest; pytest", "true >f || exec pytest && pytest", "timeout 5 true && pytest",
            "timeout 5 false || pytest", "timeout 5 pytest", "sudo true || pytest", "time x=1 true && pytest",
            "{ true; } && pytest", "( true ) && pytest", "(! true) || pytest", "{ ! true; } || pytest",
            "if (true) then pytest; fi", "{ true; true; } && pytest", "{ :; false; } || pytest",
            "{ true; ! true; } || pytest", "( true; false ) || pytest", "( :; true ) && pytest",
            "f() { :; } && pytest", "f() { pytest; } || true; f", "x=(a $(false)) || pytest",
            "x[1]=$(false) || pytest", "export x=$(false) && pytest", "time ( false ) || pytest", "env -u X pytest",
            "if x && f() { :; } || pytest; then :; fi", "{ x && f() { :; } || pytest; }",
        ]
        limits = [  # read as run though no shell runs pytest, as the guide says
            "echo x || pytest", "[ a ] || pytest", "case x in x) true;; esac || pytest",
        ]
        for command in skipped:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))
        for command in counted + limits:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
        for command in ("timeout 5 true || " * 5_000 + "pytest", "export x=a || " * 6_500 + "pytest",
                        "{ true; } || " * 7_000 + "pytest", "( true ) || " * 7_500 + "pytest",
                        "f() { :; } || " * 6_500 + "pytest", "true >f || false || " * 5_000 + "pytest",
                        "x[1]=a || " * 9_000 + "pytest", "x=(a $(false)) || " * 5_000 + "pytest",
                        "timeout 5 " * 9_000 + "true || pytest", "nice " * 18_000 + "true || pytest",
                        "{ true; " * 11_000 + "pytest", "if true; then { true; } || pytest; fi; " * 2_400,
                        "'time' true || " * 6_500 + "pytest", "f() { pytest; } || " * 6_000 + "pytest",
                        "{ " + "true; " * 16_000 + "} || pytest", "( " + "true; " * 15_000 + "true ) || pytest",
                        "( true" + " " * 90_000 + "x ) || pytest", "time { true; } || " * 5_500 + "pytest",
                        "time ( true ) || " * 5_600 + "pytest", "true >f || exec x || " * 4_700 + "pytest",
                        "if f() { :; } || pytest; then :; fi; " * 2_400, "{ f() { :; } || pytest; } " * 3_800):
            with self.subTest(command=command[:30]):
                start = time.process_time()
                gates.is_check(command)
                self.assertLess(time.process_time() - start, 5 * SLOWDOWN)

    def test_shell_syntax_edge_forms_and_their_linear_time_are_read_as_the_shells_do(self):
        hook = {"cwd": str(self.project)}
        for command in ("pytest; & true", "pytest && & true", "pytest || & true", "pytest & & true",
                        "x=$(pytest) & echo a", "pytest; x=1 &", "x=1 y=2 & pytest", "x=1 >f & pytest",
                        "echo a | x=1 & pytest", "f() { x=1 & pytest; }; f", "x=1 && y=2 & pytest",
                        "{ x=1 & pytest; }", "if true; then x=1 & fi; pytest", "f() { pytest; }; 'time' f",
                        'f() { pytest; }; "time" f', "f() { pytest; }; 'then' f", "pytest; function {a}",
                        "pytest; function {a} | cat", "pytest; ;& true", "pytest ;& true", "pytest;& true",
                        "pytest; ;;& true", "pytest;;& true", "(pytest ;& true)",
                        "case x in x) :;; esac; pytest; ;; true", "case x in x) :;; esac; pytest; ;& true",
                        "case x in x) case y in y) :;; esac;; esac; pytest; ;; true",
                        "case x in x) :;; esac; pytest ;;",
                        "case x in x) :;; esac; case y in y) :;; esac; pytest;; true",
                        "if true; then f() { :; }; fi || pytest", "if false; then f() { :; }; fi || pytest",
                        "if true; then f() { :; }; else false; fi || pytest",
                        "if true; then true; else false; fi || pytest", "if x; then true; fi || pytest",
                        "if x; then true; elif y; then true; else true; fi || pytest",
                        "if true; then false & fi || pytest", "if true; then a || true; fi || pytest",
                        "! if true; then false; fi || pytest",
                        "if true; then if true; then f() { :; }; fi; fi || pytest",
                        "if true; then f() { :; }; fi >f || pytest", "{ f() { :; } ; } || pytest",
                        "{ { f() { :; }; }; } || pytest", "{ false; f() { :; }; } || pytest", "{ false & } || pytest",
                        "! { f() { :; }; false; } || pytest", "true | g() { pytest; }; g",
                        "true | function g { pytest; }; g", "true | function g { pytest; }; true | { g; }",
                        "true | function g { pytest; }; true | g",
                        "echo g; true | function g { false && return; pytest; }; true | { eval g; }",
                        "( true | g() { pytest; }; g )", "true | g() { pytest; } && g", "true |& g() { pytest; }; g",
                        "! true | g() { pytest; }; g", "true | { g() { pytest; }; }; g",
                        "true | if true; then g() { pytest; }; fi; g", "g() { :; }; true | g() { pytest; }; g",
                        "g() { pytest; }; true | g() { :; }; g", "g() { pytest; }; true | g() { :; }; g; g",
                        "g() { pytest; }; true | { g() { :; }; }; g",
                        "g() { pytest; }; f() { g; }; true | g() { :; }; f",
                        "shopt -s lastpipe; true | g() { pytest; }; g", "(exit 1) && pytest", "(return 3) && pytest",
                        "( true; exit 2 ) && pytest", "(exit 0) || pytest", "(exit 255) && pytest",
                        "(echo a; exit 1) && pytest", "(return 0) && pytest", "(return 0) || pytest",
                        "(exit) || pytest", "(exit 1; exit 0) && pytest", "! (exit 1) || pytest",
                        "time (exit 1) && pytest", "true | false && pytest", "! true | true && pytest",
                        "! false | false || pytest", "true | { false; } && pytest", "true | exit 1 && pytest",
                        "true |& false && pytest", "true | x=$(false) && pytest", "x=$((1/0)) || exit; pytest",
                        "x=$((1/0)); pytest", "echo $((1/0)) || pytest", "x=$((1 +)); pytest", "x=$((08)); pytest",
                        "x=$((1.5)); pytest", "x=$((2**-1)); pytest", "echo \"$((1/0))\" || pytest",
                        "x=$((1/0)) && pytest", "x=$((1/(0))); pytest", "ls *.py | xargs -I{} pytest {}",
                        "xargs pytest </dev/null", "true | xargs pytest", "xargs -r pytest </dev/null",
                        "find . -name 'test_*.py' | xargs pytest", "sudo xargs pytest", "exec || pytest",
                        "pytest | exit", "x=$(pytest) | exit", "x=a} && x=$(pytest) | exit", "pytest | { exit; }",
                        "{ pytest; } | exit", "(pytest | exit)", "echo $(pytest | exit); echo", "pytest | exec true",
                        "pytest | return", "true && pytest | exit", "echo a{ { case x in; fi; pytest",
                        "echo a{ { case x in x) :;; esac; fi; pytest", "( exec true; pytest )", "(exit) && pytest",
                        "echo a | xargs pytest", "eval -- 'exec true'; pytest", "eval -- exec true; pytest",
                        "eval -- exit; pytest", "echo $((a/b)); pytest", "echo $((a%b)); pytest"):
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))
        for command in ("pytest; &>f true", "pytest & true", "pytest 2>&1 & true", "pytest & >f true", "x=1 pytest &",
                        "x=1 | pytest &", "export x=1 & pytest", "(x=1) & pytest", "echo x=1 & pytest",
                        "f() { pytest; }; time f", "f() { pytest; }; 'f'", "f() { pytest; }; \\f",
                        "f() { pytest; }; 'eval' f", "function a { :; }; pytest", "case x in x) pytest;& y) :;; esac",
                        "case x in x) :;& y) pytest;; esac", "echo \\;& pytest", "echo ';&'; pytest",
                        "function {a} { :; }; pytest", "function {a} { :; }; function {b} { :; }; pytest",
                        "function {a}b { :; }; pytest", "true | { g() { pytest; }; g; }",
                        "true | (g() { pytest; }; g)", "true | g() { pytest; }; pytest",
                        "true | { g() { pytest; }; f() { g; }; f; }", "f() { pytest; }; true | f",
                        "g() { pytest; }; true | g() { :; } | cat; g", "(case x in x) :;; esac); pytest",
                        "case x in x) :;; esac; pytest", "case x in x) :;& y) :;; esac; pytest",
                        "case x in x) case y in y) :;; esac;; esac; pytest", "if true; then f() { :; }; fi && pytest",
                        "{ f() { :; } ; } && pytest", "if true; then false; else true; fi || pytest",
                        "if false; then :; elif true; then false; fi || pytest", "! if true; then true; fi || pytest",
                        "a && if true; then true; fi || pytest", "if true; then a && true; fi || pytest",
                        "if true; then true; fi | pytest", "{ f() { :; }; false; } || pytest",
                        "{ f() { :; } ; } | pytest", "pytest <&0", "pytest <&0 -", "(exit 256) && pytest",
                        "(exit 1) || pytest", "(exit 0) && pytest", "(return 3) || pytest",
                        "(echo a; exit 1) || pytest", "(exit 1); pytest", "(true; exit 1) || pytest",
                        "! (exit 1) && pytest", "(exit 1) | cat && pytest", "false | true && pytest",
                        "true | false || pytest", "! true | false && pytest", "true | true && pytest",
                        "true | true || exit; pytest", "pytest; x=$((1/0)); echo a", "echo '$((1/0))'; pytest",
                        "echo $(echo $((1/0))); pytest", "pytest & echo $((1/0))", "echo $((1/0)) & pytest",
                        "echo $((1/0)) | cat; pytest", "x=$((RANDOM % 10 + 1)); pytest", "x=$(( 1 / 2 )); pytest",
                        "x=$((n*(m+1))); pytest", "x=$((2#101)); pytest", "gtimeout 5 pytest", "exec; pytest",
                        "pytest | cat", "exit | pytest", "pytest | exit | cat", "(true; pytest | exit); pytest",
                        "pytest | cat; (true | exit)", "pytest || exit", "( exec true | cat; pytest )",
                        "( exec true & pytest )", "( { exec true; } | cat; pytest )",
                        "echo $(exec true | cat; pytest)", "( ( exec true | cat; pytest ) )",
                        "( exit | cat; pytest )", "eval -- pytest", 'echo "$(bundle exec rspec f | grep x)"',
                        'for f in a b; do echo "$f: $(bundle exec rspec $f 2>&1 | grep x)"; done',
                        "f() { pytest; }; eval -- f"):
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
                self.assertTrue(gates._project_check(hook, command))
        for command in ("pytest; " * 11_000, "pytest & " * 10_000 + "true", "pytest && " * 9_000 + "& true",
                        "x=1; " * 17_000 + "pytest &", "x=1 >f " * 12_000 + "pytest &",
                        "x=$(a) " * 12_000 + "pytest &", "x=" + "a" * 90_000 + " pytest &", "2>&1 " * 17_000 + "&",
                        "x=1 >&2 " * 11_000 + "&", "(x=1) " * 14_000 + "pytest &",
                        "f() { :; }; " + "'time' f; " * 8_500, "'time' " * 12_000 + "f",
                        "f() { :; }; " + "command " * 11_000 + "true; f", "function {a} " * 7_000 + "pytest",
                        "function " + "{a}" * 30_000, "pytest " + "2>&1 " * 17_000, "pytest ;& " * 9_000,
                        "pytest;" * 20_000 + "& true", "function {a} { :; }; " * 4_000 + "pytest",
                        "function " + "{a} " * 20_000 + "{ :; }", "pytest; ;; " * 8_000,
                        "case x in x) :;; esac; " * 4_000 + "pytest; ;; true",
                        "if true; then true; fi; " * 4_000 + "pytest",
                        "if true; then f() { :; }; fi; " * 3_000 + "pytest", "{ f() { :; }; }; " * 5_000 + "pytest",
                        "if true; then " * 3_000 + "f() { :; }; " + "fi; " * 3_000 + "pytest",
                        "{ " * 3_000 + "f() { :; }; " + "}; " * 3_000 + "pytest",
                        "if true; then " + "true && " * 12_000 + "true; fi || pytest",
                        "{ " + "true && " * 12_000 + "true; } || pytest",
                        "if x; then true; " + "elif y; then true; " * 4_000 + "fi || pytest",
                        "if true; then false & fi; " * 4_000 + "pytest",
                        "true | g() { :; }; " * 4_000 + "g",
                        "g() { pytest; }; " + "true | g() { :; }; " * 4_000 + "g",
                        "true | " * 13_000 + "g() { pytest; }; g",
                        "g() { pytest; }; true | g() { :; }; " + "g; " * 30_000,
                        "g() { pytest; }; true | g() { :; }; " + "".join(f"f{n}() {{ g; }}; f{n}; " for n in range(2_500)),
                        "x=$((1/0)); " * 8_000 + "pytest", "echo '$((1/0))'; " * 6_000 + "pytest",
                        "x=$((1" + "+1" * 30_000 + ")); pytest", "x=$((" + "1/" * 20_000 + "1)); pytest",
                        "pytest | exit; " * 6_000, "(pytest | exit); " * 4_000 + "pytest",
                        "true | false && pytest; " * 4_000, "(exit 1) && " * 8_000 + "pytest",
                        "(a; exit 1) || " * 6_000 + "pytest", "(" + "a;" * 30_000 + "exit 1) && pytest",
                        "xargs pytest; " * 8_000, "( exec true | cat; pytest ); " * 4_000,
                        "echo a{ { case x in; fi; pytest " * 3_000,
                        "UID2=1 " * 12_000 + "pytest", "export " + "a " * 30_000 + "; pytest",
                        "x=1 ! true; " * 6_000 + "pytest", "f() ( pytest; }; " + "case x in a|f) :;; esac; " * 2_500,
                        "echo ${x:-a} " * 6_000 + "'${x:-{a}'; pytest", "echo | time && " * 5_000 + "pytest",
                        "! f() { :; } || " * 3_500 + "pytest", "echo function f {} ; " * 4_000 + "pytest"):
            with self.subTest(command=command[:30]):
                start = time.process_time()
                gates.is_check(command)
                self.assertLess(time.process_time() - start, 5 * SLOWDOWN)

    def test_a_shell_that_stops_on_error_reads_so_whatever_long_options_come_before_its_flag(self):
        for command in ("bash --noprofile --norc -eo pipefail -c 'false; pytest'", "bash --norc -e -c 'exit 1; pytest'",
                        "bash --login --norc --noprofile -e -c 'false; pytest'", "sh --posix -e -c 'false; pytest'",
                        "bash --rcfile rc.sh -e -c 'false; pytest'", "bash --init-file rc.sh -eu -o pipefail -c '! true; pytest'",
                        "bash --norc -o pipefail -c 'false | true; pytest'", "bash " + "-a " * 16 + "-e -c 'false; pytest'",
                        "bash -e " + "-a " * 15 + "-c 'false; pytest'", "bash -e " + "-a " * 16 + "-c 'false; pytest'",
                        "bash " + "-a " * 17 + "-c 'false; pytest'", "bash " + "-a " * 17 + "-c 'pytest'", "bash " + "--a-b " * 20 + "-c 'pytest'", "sh " + "-a " * 18 + "-c pytest",
                        "zsh " + "-o x " * 18 + "-c pytest"):
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
        for command in ("bash --noprofile --norc -c 'pytest'", "bash --norc -o pipefail -c 'pytest'", "bash " + "-a " * 16 + "-c 'pytest'",
                        "bash " + "-a " * 16 + "-c 'false; pytest'", "bash --norc --noprofile -e -c 'pytest'"):
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
        for command in ("sh " + "-a " * 33_000 + "-c", "bash --" + "a-" * 50_000, "sh " + "--rcfile " * 12_000, "bash " + "-o x " * 25_000 + "-e",
                        "bash " + "--a " * 25_000 + "-e -c", "sh -" + "e" * 100_000, "sh " + "-a " * 16 + "x" * 100_000,
                        ("sh " + "-o " * 40 + "x; ") * 2_500, ("sh " + "-o " * 16 + "x; ") * 2_000):
            with self.subTest(command=command[:20]):
                start = time.process_time()
                gates.is_check(command + "\nfalse; pytest")
                self.assertLess(time.process_time() - start, 1.5 * SLOWDOWN)

    def test_the_forms_the_shells_settle_and_the_constructs_the_reader_does_not_model_read_as_the_rows_say(self):
        hook = {"cwd": str(self.project)}
        for command in SHELL_RULED_NO_CHECK:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))
        for command in SHELL_RULED_CHECK:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
                self.assertTrue(gates._project_check(hook, command))
        for command in GATED_NO_CHECK + GATE_SPELLINGS:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))
        for command in ('bash -c "set -n; pytest"', "zsh -c 'set -o noexec; pytest'", 'bash -c "pytest <&3"', "command -p pytest"):
            with self.subTest(command=command, powershell=True):
                self.assertFalse(gates.is_check(command, posix=False))
        self.assertTrue(gates.is_check("Invoke-Pester", posix=False))
        for command in GATED_CHECK:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
                self.assertTrue(gates._project_check(hook, command))
        for command in ("x=1 >f " * 12_000 + "|| pytest", "{ :; }; " * 12_000 + "pytest", "f() { :; }; " * 6_000 + "pytest",
                        "echo ${x}; " * 8_000 + "pytest", "kill " * 20_000 + "x; pytest", "f() { :; } && " * 4_000 + "true & pytest",
                        "unset x; " * 8_000 + "pytest", "${x:-$(" * 9_000 + "pytest", "a " * 40_000 + "pytest",
                        "env -i " * 15_000 + "pytest", "env " + "x=1 " * 20_000 + "pytest", "{ :; } " * 15_000 + "pytest",
                        "declare " * 15_000 + "x; pytest", "timeout 5 " * 10_000 + "pytest", "time " * 20_000 + "pytest",
                        "exit " * 20_000 + "&& true & pytest", "true && exit " * 8_000 + "& pytest",
                        "x " + "-a exec " * 12_000 + "; pytest", "echo " + "-x eval " * 12_000, "{ " * 15_000 + "f() " * 15_000,
                        "$(a;" * 20_000 + ")", "`;" * 30_000, "kill " * 20_000 + "$$"):
            with self.subTest(command=command[:30]):
                start = time.process_time()
                gates.is_check(command)
                # The slowest rows take about 0.25 s here and 2.5 times that on a CI runner; a square-time scan takes seconds.
                self.assertLess(time.process_time() - start, 1.5 * SLOWDOWN)
        # A run ten times as long may take about ten times as long; a scan that grows with the square of it takes a hundred times.
        for make in (lambda n: "true | " * n + "pytest", lambda n: "{ exit; } | " * n + "pytest",
                     lambda n: "{ exit; } & " * n + "pytest", lambda n: "f() { :; }; " + "case a in a|b) f;; esac; " * n + "pytest",
                     lambda n: "f() { :; } && true & " * n + "f", lambda n: "x=1 >f || " * n + "pytest"):
            with self.subTest(command=make(2)):
                costs = []
                for n in (1_200, 12_000):
                    runs = []
                    for _ in range(2):
                        start = time.process_time()
                        gates.is_check(make(n))
                        runs.append(time.process_time() - start)
                    costs.append(min(runs))
                self.assertLess(costs[1], 30 * max(costs[0], 0.01) + 0.1)


class PatternLoading(unittest.TestCase):
    def test_loading_the_reader_compiles_no_pattern_and_a_used_one_takes_its_name(self):
        code = ("import re, sys; sys.path.insert(0, sys.argv[1]); from modelrouter import gates\n"
                "print(sorted(k for k, v in vars(gates).items() if isinstance(v, re.Pattern)))\n"
                "gates.is_check('trap f EXIT; pytest')\n"
                "print(sorted(k for k, v in vars(gates).items() if type(v) is gates._Lazy and v.real is not None))\n")
        run = subprocess.run([sys.executable, "-c", code, str(SCRIPTS)], capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        self.assertEqual(run.stdout.splitlines(), ["['_ASSIGN']", "[]"])

    def test_every_pattern_compiles_with_no_warning(self):
        code = ("import re, sys; sys.path.insert(0, sys.argv[1]); from modelrouter import gates\n"
                "lazy = [v for v in vars(gates).values() if type(v) is gates._Lazy]\n"
                "for value in lazy: re.compile(value.pattern, value.flags)\n"
                "print(len(lazy))\n")
        run = subprocess.run([sys.executable, "-W", "error", "-c", code, str(SCRIPTS)], capture_output=True, text=True,
                             timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        self.assertGreater(int(run.stdout), 100)


class HookRunBudget(StopTranscripts):
    def stop_after_edit(self, *rows: dict):
        store.drop_entry("edits", "s1")
        self.advance(10)
        hooks.post_edit({"session_id": "s1", "cwd": str(self.project), "agent_id": "a1",
                         "tool_input": {"file_path": str(self.project / "src" / "parser.py")}})
        return hooks.stop({"session_id": "s1", "cwd": str(self.project), "transcript_path": self.transcript(*rows)})

    def test_a_check_the_reader_fails_on_leaves_the_edit_unchecked(self):
        with mock.patch.object(gates, "_parts", side_effect=RecursionError):
            self.assertIsNotNone(self.stop_after_edit(self.bash("pytest -q", "t1")))
        self.assertIsNone(self.stop_after_edit(self.bash("pytest -q", "t1")))

    def test_the_commands_of_one_hook_run_share_one_budget_of_path_names(self):
        walk = self.bash("cd a/b/c/d/e/f/g/h; " * 20 + "echo hi", "t1")
        check = self.bash("sh run_checks.sh", "t2")
        self.assertIsNone(self.stop_after_edit(check))
        self.assertIsNone(self.stop_after_edit(walk, check))
        # The newest command is read first: the walk spends the run's names, so the script before it goes unread.
        with mock.patch.object(gates, "_RUN_BUDGET", 200):
            self.assertIsNone(self.stop_after_edit(check))
            self.assertIsNotNone(self.stop_after_edit(check, walk))

    def stop_after_agent(self, *rows: dict):
        store.drop_entry("edits", "s1")
        self.advance(10)
        hooks.post_edit({"session_id": "s1", "cwd": str(self.project), "agent_id": "a1",
                         "tool_input": {"file_path": str(self.project / "src" / "parser.py")}})
        main = self.transcript()
        with contextlib.redirect_stderr(io.StringIO()):
            hooks.agent_stopped({"session_id": "s1", "cwd": str(self.project), "agent_id": "a1",
                                 "agent_type": "general-purpose", "agent_transcript_path": self.transcript(*rows),
                                 "transcript_path": main, "last_assistant_message": "done"})
        return hooks.stop({"session_id": "s1", "cwd": str(self.project), "transcript_path": main})

    def test_an_agents_commands_are_read_newest_first_as_the_main_conversations_are(self):
        walk = self.bash("cd a/b/c/d/e/f/g/h; " * 20 + "echo hi", "t1")
        check = self.bash("pytest -q", "t2")
        with mock.patch.object(gates, "_RUN_BUDGET", 200):
            self.assertIsNone(self.stop_after_agent(walk, check))
            self.assertIsNotNone(self.stop_after_agent(check, walk))
            for rows in ([check], [walk, check], [check, walk], [walk, check, walk]):
                with self.subTest(rows=[row["message"]["content"][0]["id"] for row in rows]):
                    self.assertEqual(self.stop_after_agent(*rows) is None, self.stop_after_edit(*rows) is None)

    def test_a_tool_use_id_on_two_rows_is_read_from_its_newest_row(self):
        def row(at: str, command: str, name: str = "Bash") -> str:
            return json.dumps({"type": "assistant", "timestamp": f"1970-01-01T00:{at}Z", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "X", "name": name, "input": {"command": command}}]}})
        hook = {"cwd": str(self.project), "session_id": "s1", "agent_id": "a1"}
        for older, newer, found in ((row("16:40", "pytest -q"), row("20:00", "ls"), 0.0),
                                    (row("19:10", "pytest -q"), row("20:00", "ls"), 0.0),
                                    (row("16:40", "pytest -q"), row("20:00", "ls", "PowerShell"), 0.0),
                                    (row("16:40", "ls"), row("20:00", "pytest -q", "PowerShell"), 1200.0),
                                    (row("20:00", "pytest -q"), row("16:40", "ls"), 0.0)):  # the newer row has the older stamp
            tail = older + "\n" + newer + "\n"
            with self.subTest(newer=newer):
                self.assertEqual(gates._one_run(lambda: gates._check_started_in(hook, tail, 1100, gates._shell(hook, tail).read))(), found)
                self.assertEqual(gates._one_run(lambda: gates._check_started_in(hook, tail, 1100))(), found)

    def test_a_write_target_past_the_budget_of_the_hook_run_is_a_write(self):
        hook = {"cwd": str(self.project)}
        write = "cat > /outside/a.md <<EOF\nhi\nEOF"
        cost = gates._names("/outside/a.md") + 3 * gates._names(str(self.project))
        with mock.patch.object(gates, "_RUN_BUDGET", cost):
            self.assertEqual(gates._one_run(lambda: [gates._heredoc_writes(hook, write) for _ in range(3)])(), [False, True, True])
        self.assertEqual([gates._heredoc_writes(hook, write) for _ in range(3)], [False] * 3)

    def test_a_check_script_past_the_budget_of_the_hook_run_is_no_check(self):
        hook = {"cwd": str(self.project)}
        cost = gates._names(str((self.project / "run_checks.sh").resolve()))
        with mock.patch.object(gates, "_RUN_BUDGET", 2 * cost):
            run = gates._one_run(lambda: [gates._project_check(hook, command) for command in ["sh run_checks.sh"] * 3 + ["pytest"]])
            # A named tool needs no folder, so it is still a check.
            self.assertEqual(run(), [True, True, False, True])
        self.assertEqual([gates._project_check(hook, "sh run_checks.sh") for _ in range(3)], [True] * 3)

    def test_a_check_script_read_past_the_hook_runs_time_is_no_check(self):
        # A symlink to a deep folder makes one resolve cost more than its names count, so the run has a clock too.
        hook, ticks = {"cwd": str(self.project)}, iter([0.0, 0.0, 0.0, gates._RUN_SECONDS + 1, gates._RUN_SECONDS + 1])
        with mock.patch.object(gates, "time", mock.Mock(monotonic=lambda: next(ticks))):
            run = gates._one_run(lambda: [gates._project_check(hook, command) for command in ["sh run_checks.sh"] * 3 + ["pytest"]])
            self.assertEqual(run(), [True, True, False, True])
        self.assertEqual([gates._project_check(hook, "sh run_checks.sh") for _ in range(3)], [True] * 3)

    def test_a_write_target_read_past_the_hook_runs_time_is_a_write(self):
        hook = {"cwd": str(self.project)}
        with mock.patch.object(gates, "_RUN_SECONDS", -1):
            self.assertEqual(gates._one_run(lambda: gates._heredoc_writes(hook, "cat > /outside/a.md <<EOF\nhi\nEOF"))(), True)
        self.assertFalse(gates._heredoc_writes(hook, "cat > /outside/a.md <<EOF\nhi\nEOF"))

    def test_a_hook_that_reads_a_transcript_starts_a_budget_and_ends_it(self):
        seen = []

        def spy(*args, **kwargs):
            seen.append(gates._run_left)
            raise KeyError

        with mock.patch.object(gates, "_shell", spy), contextlib.redirect_stderr(io.StringIO()):
            for entry in (gates.agent_finished, gates.handing_back):
                self.assertIsNone(entry({"session_id": "s1"}))
        with mock.patch.object(gates, "unverified_edit", lambda hook_input: seen.append(gates._run_left)):
            gates.before_stop({}, mock.Mock(mode="auto", verify_gate=True))
        self.assertEqual(seen, [gates._RUN_BUDGET] * 3)
        self.assertIsNone(gates._run_left)

    def test_a_scan_that_fails_counts_as_a_shell_write_so_the_stop_check_asks(self):
        main = self.transcript()
        hook = {"session_id": "s1", "cwd": str(self.project), "agent_id": "a1", "agent_type": "general-purpose",
                "agent_transcript_path": self.transcript(self.bash("python gen.py", "t1")), "transcript_path": main,
                "last_assistant_message": "done"}
        for entry in (hooks.agent_stopped, hooks.handing_back):
            store.drop_entry("edits", "s1")
            with self.subTest(entry=entry.__name__), contextlib.redirect_stderr(io.StringIO()) as err, \
                    mock.patch.object(gates, "_changed_on_disk", side_effect=ValueError("s3cret")):
                self.assertIsNone(entry(hook))
                self.assertRegex(err.getvalue(), r"\Amodel-router: ValueError at gates\.py:\d+; [^\n]*\n\Z")
                self.assertNotIn("s3cret", err.getvalue())
                self.assertIsNotNone(hooks.stop({"session_id": "s1", "cwd": str(self.project), "transcript_path": main}))


class LinkResolving(Sandbox):
    PAST_EVERY_LIMIT = 70  # links: past the 40 followed on Linux and macOS and the 63 Windows follows

    def link(self, link: Path, target: Path) -> None:
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make symlinks")

    def chain(self, name: str, hops: int, target: Path) -> Path:
        """project/name, the first of `hops` links in a row that ends at `target`; none of them passes through
        another link, such as macOS's /var."""
        (links := Path(self.tmp.name).resolve() / "links").mkdir(exist_ok=True)
        previous = target.resolve()
        for n in range(hops - 1, 0, -1):
            self.link(links / f"{name}{n}", previous)
            previous = links / f"{name}{n}"
        self.link(self.project / name, previous)
        return self.project / name

    def virtual(self, hops: int):
        """`os.lstat` and `os.readlink` for a made-up disk where /v/l0 leads to /v/l1 and so on to /v/end."""
        links = {f"/v/l{n}": f"/v/l{n + 1}" if n + 1 < hops else "/v/end" for n in range(hops)}
        read = []

        def lstat(path):
            return os.stat_result((stat.S_IFLNK if os.fspath(path) in links else stat.S_IFDIR,) + (0,) * 9)

        def readlink(path):
            read.append(path)
            return links[os.fspath(path)]
        return mock.patch.multiple(os, lstat=lstat, readlink=readlink), read

    def test_a_check_script_through_more_links_than_the_system_follows_is_no_check(self):
        (self.project / "run_checks.sh").write_text("", encoding="utf-8")
        self.chain("far", self.PAST_EVERY_LIMIT, self.project)
        self.assertIsNone(gates._real(str(self.project / "far" / "run_checks.sh")))
        self.assertFalse(gates._project_check({"cwd": str(self.project)}, "sh far/run_checks.sh"))
        self.assertTrue(gates._project_check({"cwd": str(self.project)}, "sh run_checks.sh"))

    def test_a_write_through_more_links_than_the_system_follows_counts_as_a_project_write(self):
        (outside := Path(self.tmp.name) / "outside").mkdir()
        self.chain("far", self.PAST_EVERY_LIMIT, outside)
        self.chain("near", 1, outside)
        hook = {"cwd": str(self.project)}
        self.assertTrue(gates._heredoc_writes(hook, "cat > far/a.md <<EOF\nhi\nEOF"))
        self.assertFalse(gates._heredoc_writes(hook, "cat > near/a.md <<EOF\nhi\nEOF"))

    def test_a_link_loop_is_no_check_and_a_write_through_it_counts(self):
        (self.project / "run_checks.sh").write_text("", encoding="utf-8")
        loop = Path(self.tmp.name) / "loop"
        self.link(loop, loop.with_name("loop2"))
        self.link(loop.with_name("loop2"), loop)
        self.link(self.project / "in", loop)
        hook = {"cwd": str(self.project)}
        self.assertIsNone(gates._real(str(self.project / "in" / "run_checks.sh")))
        self.assertFalse(gates._project_check(hook, "sh in/run_checks.sh"))
        self.assertTrue(gates._heredoc_writes(hook, "cat > in/a.md <<EOF\nhi\nEOF"))

    @unittest.skipIf(os.name == "nt", "Windows resolves links with the system's own call")
    def test_a_path_resolves_to_what_realpath_gives(self):
        base = Path(self.tmp.name).resolve()
        (base / "a" / "b").mkdir(parents=True)
        self.link(base / "rel", Path("a") / "b")
        self.link(base / "a" / "up", Path(".."))
        self.link(base / "abs", base / "a")
        self.chain("thirty", 30, self.project)
        (self.project / "run_checks.sh").write_text("", encoding="utf-8")
        for path in ("rel", "rel/..", "rel/../b/x", "abs/up/rel/c", "a/up/abs/b", "abs/missing", "abs/missing/../b",
                     "rel/./x/", "/rel", "a/b/../../abs", "project/thirty/run_checks.sh", "project/thirty/../x"):
            with self.subTest(path=path):
                self.assertEqual(gates._real(f"{base}/{path}"), os.path.realpath(f"{base}/{path}"))
        self.assertTrue(gates._project_check({"cwd": str(self.project)}, "sh thirty/run_checks.sh"))

    def test_more_links_than_the_system_follows_stop_the_resolve_on_any_system(self):
        patched, read = self.virtual(60)
        with patched:
            self.assertEqual(gates._follow("/v/l20/x"), "/v/end/x")
            with self.assertRaises(OSError):
                gates._follow("/v/l0/x")
        self.assertEqual(len(read), 40 + 40)

    def test_each_link_followed_is_charged_to_the_hook_runs_deadline(self):
        patched, read = self.virtual(30)
        charged = []

        def charge(names):
            charged.append(names)
            return len(charged) < 5
        with patched, mock.patch.object(gates, "_charge", charge):
            with self.assertRaises(OSError):
                gates._follow("/v/l0/x")
        self.assertEqual((charged, len(read)), ([1] * 5, 4))

    @contextlib.contextmanager
    def windows(self, links: dict, names: set):
        """Windows on a made-up disk: `links` maps a path to its target, `names` holds what else exists. The system
        follows 63 links in a path, 31 when they hold absolute paths, and reads `..` before any link; past that limit
        `ntpath.realpath` with no `strict` follows on by itself, which here gives the path as written."""
        def final(path):
            drive, rest = ntpath.splitdrive(ntpath.normpath(path))
            at, todo, cost = drive + "\\", rest.split("\\")[::-1], 0
            while todo:
                if not (name := todo.pop()):
                    continue
                step = ntpath.join(at, name)
                if step in links:
                    cost += 2 if ntpath.isabs(links[step]) else 1
                    if cost > 63:
                        raise OSError(errno.EINVAL, "The name of the file cannot be resolved by the system", step)
                    drive, rest = ntpath.splitdrive(ntpath.normpath(ntpath.join(at, links[step])))
                    at, todo = drive + "\\", todo + rest.split("\\")[::-1]
                elif step in names:
                    at = step
                else:
                    raise FileNotFoundError(errno.ENOENT, "missing", step)
            return at

        def realpath(path, strict=False):
            try:
                return final(ntpath.abspath(path))
            except OSError:
                if strict:
                    raise
                return ntpath.abspath(path)

        def lstat(path):
            if path not in links and path not in names:
                raise FileNotFoundError(errno.ENOENT, "missing", path)
            return os.stat_result((stat.S_IFLNK if path in links else stat.S_IFDIR,) + (0,) * 9)

        def stat_(path):
            return lstat(final(path))
        gates._resolved.cache_clear()
        with mock.patch.object(os, "name", "nt"), mock.patch.object(os, "path", ntpath), \
                mock.patch.object(ntpath, "realpath", realpath), mock.patch.object(os, "lstat", lstat), \
                mock.patch.object(os, "stat", stat_), \
                mock.patch.object(ntpath, "lexists", lambda path: path in links or path in names):  # 3.13 asks the disk itself
            yield
        gates._resolved.cache_clear()

    def test_windows_stops_where_the_system_stops_following_links(self):
        names = {"C:\\w", "C:\\w\\proj", "C:\\w\\proj\\run_checks.sh", "C:\\w\\out"}
        links = {f"C:\\w\\l{n}": f"C:\\w\\l{n + 1}" if n < 59 else "C:\\w\\proj" for n in range(60)}
        links |= {"C:\\w\\loop": "C:\\w\\loop2", "C:\\w\\loop2": "C:\\w\\loop", "C:\\w\\proj\\rel": "..\\out",
                  "C:\\w\\near": "C:\\w\\proj", "C:\\w\\proj\\gone": "C:\\w\\nothing"}
        with self.windows(links, names):
            for path, real in (("C:\\w\\l0\\run_checks.sh", None), ("C:\\w\\l0\\new.md", None), ("C:\\w\\loop\\x", None),
                               ("C:\\w\\near\\run_checks.sh", "C:\\w\\proj\\run_checks.sh"),
                               ("C:\\w\\proj\\run_checks.sh", "C:\\w\\proj\\run_checks.sh"),
                               ("C:\\w\\proj\\new.md", "C:\\w\\proj\\new.md"), ("C:\\w\\proj\\no\\dir\\x", "C:\\w\\proj\\no\\dir\\x"),
                               ("C:\\w\\proj\\rel\\a.md", "C:\\w\\out\\a.md"), ("C:\\w\\proj/rel", "C:\\w\\out"),
                               ("C:\\w\\proj\\rel\\..\\run_checks.sh", "C:\\w\\proj\\run_checks.sh"),
                               ("C:\\w\\proj\\gone", None), ("Q:\\x", "Q:\\x")):
                with self.subTest(path=path):
                    self.assertEqual(gates._real(path), real)

    def test_a_realpath_that_keeps_the_extended_length_prefix_is_read_without_it(self):
        with self.windows({}, {"C:\\proj", "C:\\proj\\x"}):
            for kept, plain in (("\\\\?\\C:\\proj\\x", "C:\\proj\\x"), ("\\\\?\\UNC\\srv\\share\\x", "\\\\srv\\share\\x")):
                gates._resolved.cache_clear()
                with self.subTest(kept=kept), mock.patch.object(ntpath, "realpath", lambda path, strict=False: kept):
                    self.assertEqual(gates._real("C:\\proj\\x"), plain)


class ScanRules(Sandbox):
    def write(self, files: dict) -> None:
        for name, text in files.items():
            (self.project / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / name).write_text(text, encoding="utf-8")

    def scanned(self) -> list:
        root = self.project.resolve()
        # Without a birth time the scan names a folder that holds only ignored entries, and these tests list files.
        return sorted(os.path.relpath(path, root).replace(os.sep, "/") for _, path, _ in gates._scan(root, 0, time.time() + 5 * SLOWDOWN)
                      if self.has_birth_time() or not os.path.isdir(path))

    def test_the_scan_builds_no_path_object_for_each_folder_it_walks(self):
        self.write({f"d{i}/f{i}.txt": "x" for i in range(30)} | {".gitignore": "out/\n", "d3/.gitignore": "*.tmp\n"})
        made = []

        def counted(*args):
            made.append(args)
            return Path(*args)

        with mock.patch.object(gates, "Path", counted):
            gates._scan(self.project.resolve(), 0, time.time() + 5 * SLOWDOWN)
        self.assertEqual(made, [])

    def test_case_folding_follows_the_repositorys_core_ignorecase(self):
        self.write({".gitignore": "out/\n", "Out/page.js": "x", "docs/API.md": "x"})
        for config, folds in (("[core]\n\tignorecase = true\n", True), ("[core]\n\tbare = false\n\tignorecase = false\n", False),
                              ("[core]\n\tignorecase\n", True), ("[Core]\n\tIgnoreCase = Yes ; set by git init\n", True),
                              ('[core]\n\tignorecase = "on"\n\tignorecase = 0\n', False), ("[user]\n\tignorecase = true\n", False),
                              ("[core]\n", False), ("[core]\n\tignorecase = maybe\n", None), (None, None)):
            if config is None:
                (self.project / ".git" / "config").unlink()
            else:
                self.write({".git/config": config})
            for system in (True, False):
                with self.subTest(config=config, system=system), mock.patch.object(gates, "_FOLDS", system):
                    # A value git can't read, or no repository, leaves it to the system.
                    self.assertEqual("Out/page.js" not in self.scanned(), system if folds is None else folds)

    # Each `ignorecase` value and how git reads it as a boolean: None where git refuses it.
    BOOLEANS = [("true", True), ("Yes", True), ("on", True), ("1", True), ("false", False), ("no", False), ("OFF", False),
                ("0", False), ("", False), ("2", True), ("-1", True), ("+1", True), ("00", False), ("0x0", False),
                ("0x1A", True), ("1k", True), ("0M", False), ("07", True), ("1g", True), ("08", None), ("1.5", None),
                ("maybe", None), ("3000000000", None), ("-3000000000", None), ("2g", None), ('"on"', True), ('"tr"ue', True), ("tr\\\nue", True),
                ("\\\n  true", True), ("fal\\\n  se", None), ("1 ; set by hand", True),
                ("2147483647", True), ("2147483648", None), ("-2147483649", None),
                ("1" + "0" * 5000, None), ("0" * 5000 + "1", True), ("0x" + "0" * 5000, False),
                ('"true # x"', None), ('"true ; x"', None), ('"on" # c', True), ('"o"n ; "c', True), ('"true', None), ('true"', None)]

    def test_core_ignorecase_is_read_as_git_reads_a_boolean(self):
        # Not checked against the installed git: 2.54 reads -2147483648 as true, 2.47 refuses it.
        for value, folds in [*self.BOOLEANS, ("-2147483648", True)]:
            self.write({".git/config": f"[core]\n\tignorecase = {value}\n"})
            with self.subTest(value=value), mock.patch.object(gates, "_FOLDS", "system"):
                self.assertEqual(gates._folds(self.project), "system" if folds is None else folds)

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_booleans_are_the_ones_git_reads(self):
        config = Path(self.tmp.name) / "config"
        for value, folds in self.BOOLEANS:
            config.write_text(f"[core]\n\tignorecase = {value}\n", encoding="utf-8")
            read = subprocess.run(["git", "config", "--file", str(config), "--type=bool", "core.ignorecase"],
                                  capture_output=True, encoding="utf-8")
            with self.subTest(value=value):
                self.assertEqual(read.stdout.strip() == "true" if read.returncode == 0 else None, folds)

    def test_a_config_git_refuses_gives_the_scan_the_answer_that_counts_more(self):
        for config in ("[ core ]\n\tignorecase = true\n", "[core ]\n\tignorecase = true\n", "[CORE]\n\tignorecase = true\n[ core ]\n",
                       "[core]\n\tignorecase = true\n\tx.ignorecase = true\n", "[core]\n\tignorecase = true\n\tfoo bar = 1\n"):
            self.write({".git/config": config})
            with self.subTest(config=config), mock.patch.object(gates, "_FOLDS", True):
                self.assertFalse(gates._folds(self.project))

    def test_a_core_header_is_read_only_in_the_form_git_reads(self):
        for config, folds in (("[CORE]\n\tignorecase = true\n", True), ('[core "x"]\n\tignorecase = true\n', False),
                              ('[core]\n\tignorecase = true\n[core "x"]\n\tignorecase = false\n', True),
                              ("[9x]\n\tignorecase = true\n[core]\n\tignorecase = true\n", True)):
            self.write({".git/config": config})
            with self.subTest(config=config), mock.patch.object(gates, "_FOLDS", True):
                self.assertEqual(gates._folds(self.project), folds)

    def test_a_config_that_starts_with_a_byte_order_mark_is_read_as_git_reads_it(self):
        (self.project / ".git").mkdir()
        (self.project / ".git" / "config").write_bytes(b"\xef\xbb\xbf[core]\n\tignorecase = true\n")
        with mock.patch.object(gates, "_FOLDS", False):
            self.assertTrue(gates._folds(self.project))

    def test_a_worktree_reads_core_ignorecase_from_the_repository_it_belongs_to(self):
        main = Path(self.tmp.name) / "main" / ".git"
        (main / "worktrees" / "w").mkdir(parents=True)
        (main / "config").write_text("[core]\n\tignorecase = true\n", encoding="utf-8")
        (main / "worktrees" / "w" / "commondir").write_text("../..\n", encoding="utf-8")
        self.write({".git": f"gitdir: {main / 'worktrees' / 'w'}\n", ".gitignore": "out/\n", "Out/page.js": "x"})
        with mock.patch.object(gates, "_FOLDS", False):
            self.assertEqual(self.scanned(), [])

    NESTED = {".gitignore": "*.log\n", "src/.gitignore": "gen/\n*.tmp\n!keep.log\n/top.txt\n", "src/deep/.gitignore": "!b.tmp\n",
              "src/gen/a.js": "x", "src/a.tmp": "x", "src/deep/b.tmp": "x", "src/deep/c.tmp": "x", "src/keep.log": "x",
              "src/x.log": "x", "src/top.txt": "x", "src/deep/top.txt": "x", "a.tmp": "x", "gen/a.js": "x", "src/app.py": "x"}

    def test_a_nested_gitignore_leaves_out_what_it_names_below_its_folder(self):
        # A deeper file's rules win, and a rule with a slash is read from the folder that holds the file.
        self.write(self.NESTED)
        self.assertEqual(self.scanned(), ["a.tmp", "gen/a.js", "src/app.py", "src/deep/b.tmp", "src/deep/top.txt", "src/keep.log"])

    def git_untracked(self) -> list:
        """What git lists as untracked and not ignored here, less dot files, with no user or system git config read."""
        (empty := Path(self.tmp.name) / "no-git-config").mkdir()
        env = {**os.environ, "HOME": str(empty), "XDG_CONFIG_HOME": str(empty), "GIT_CONFIG_GLOBAL": str(empty / "config"),
               "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "init", "-q", str(self.project)], check=True, env=env)
        listed = subprocess.run(["git", "-C", str(self.project), "ls-files", "-o", "--exclude-standard"], capture_output=True,
                                encoding="utf-8", check=True, env=env).stdout.split()
        return sorted(name for name in listed if not name.rsplit("/", 1)[-1].startswith("."))

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_gitignore_that_is_a_symlink_is_not_read_as_git_reads_none(self):
        (rules := Path(self.tmp.name) / "rules").write_text("*.js\n", encoding="utf-8")
        self.write({"a.js": "x", "src/b.js": "x", "lib/.gitignore": "*.js\n", "lib/c.js": "x"})
        for link in (self.project / ".gitignore", self.project / "src" / ".gitignore"):
            try:
                os.symlink(rules, link)
            except (OSError, NotImplementedError):
                self.skipTest("this system can't make symlinks")
        self.assertEqual(self.scanned(), ["a.js", "src/b.js"])
        if shutil.which("git"):
            self.assertEqual(self.scanned(), self.git_untracked())

    @unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "Windows has no O_NOFOLLOW; the lstat check is all it has")
    def test_a_gitignore_made_a_symlink_after_its_check_is_still_not_read(self):
        (rules := Path(self.tmp.name) / "rules").write_text("*.js\n", encoding="utf-8")
        self.write({"a.js": "x"})
        try:
            os.symlink(rules, self.project / ".gitignore")
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make symlinks")
        lstat, plain = os.lstat, os.lstat(rules)
        with mock.patch.object(os, "lstat", lambda path, **kw: plain if Path(path).name == ".gitignore" else lstat(path, **kw)):
            self.assertEqual(self.scanned(), ["a.js"])

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_scan_leaves_out_what_git_leaves_out_with_nested_files(self):
        self.write({**self.NESTED, "Out/page.js": "x", "src/Gen/b.js": "x", "lib/.gitignore": "*\n!.gitignore\n", "lib/x.py": "x"})
        self.assertEqual(self.scanned(), self.git_untracked())

    def has_birth_time(self) -> bool:
        """Whether a new entry explains its folder's move here: a birth time, and a folder time with a fraction."""
        info = os.stat(self.project)
        return gates._born(info) is not None and info.st_mtime_ns % 1_000_000_000 != 0

    def changes(self, change, project: Path | None = None) -> list:
        """What the scan reports after `change()` runs in a project whose files all have old times."""
        old = time.time() - 3 * 86400
        for path in (project or self.project).rglob("*"):
            os.utime(path, (old, old))
        time.sleep(0.05)  # Python 3.9's clock on Windows can read 16 ms behind the times those files were given.
        since = time.time()
        time.sleep(0.05)
        change()
        root = (project or self.project).resolve()
        found = gates._scan(root, since, time.time() + 5 * SLOWDOWN)
        return sorted(os.path.relpath(path, root).replace(os.sep, "/") for _, path, _ in found)

    def git(self, *args, cwd: Path | None = None) -> None:
        (empty := Path(self.tmp.name) / "no-git-config").mkdir(exist_ok=True)
        env = {**os.environ, "HOME": str(empty), "XDG_CONFIG_HOME": str(empty), "GIT_CONFIG_GLOBAL": str(empty / "config"),
               "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                        # Git's background upkeep would remove a lock file while a test walks .git.
                        "-c", "maintenance.auto=false", "-c", "gc.auto=0", "-c", "init.defaultBranch=main", *args], cwd=cwd or self.project, check=True, env=env, capture_output=True)

    def commit_all(self, *init: str) -> None:
        self.git("init", "-q", *init)
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def usable_births(self):
        """Every entry has a birth time just before its write time, as on APFS, whatever system this runs on."""
        return mock.patch.object(gates, "_born", lambda info: info.st_mtime - 0.0005)

    def cache_entries(self) -> None:
        shutil.rmtree(self.project / "src" / "__pycache__", ignore_errors=True)
        (self.project / "src" / "__pycache__").mkdir()
        (self.project / "src" / "__pycache__" / "app.pyc").write_bytes(b"x")
        (self.project / ".pytest_cache").mkdir()

    @unittest.skipIf(os.name == "nt", "Windows has no change time, so a chmod or a rename moves neither time the scan reads there")
    def test_a_rename_a_copy_that_keeps_times_and_an_unpack_over_a_file_are_changes(self):
        self.write({"src/app.py": "x", "src/old.py": "x", "src/keep.py": "x", "docs/a.md": "x", "docs/b.md": "x"})

        def change():
            os.replace(self.project / "src" / "old.py", self.project / "src" / "new.py")
            shutil.copy2(self.project / "docs" / "a.md", self.project / "docs" / "copy.md")
            old = (self.project / "docs" / "b.md").stat().st_mtime
            (self.project / "docs" / "b.md").write_text("y", encoding="utf-8")
            os.utime(self.project / "docs" / "b.md", (old, old))
        self.assertEqual(self.changes(change), ["docs/b.md", "docs/copy.md", "src/new.py"])

    def test_windows_reads_the_later_of_the_write_time_and_the_creation_time(self):
        since, now = 100.0, 200.0
        for name, info, expected in (
                ("created after a kept write time", types.SimpleNamespace(st_mtime=50.0, st_ctime=150.0, st_birthtime=150.0), 150.0),
                ("python before 3.12", types.SimpleNamespace(st_mtime=50.0, st_ctime=150.0), 150.0),
                ("written after it was created", types.SimpleNamespace(st_mtime=160.0, st_ctime=150.0, st_birthtime=150.0), 160.0),
                ("both before the window", types.SimpleNamespace(st_mtime=50.0, st_ctime=60.0, st_birthtime=60.0), None),
                ("a creation time after the window", types.SimpleNamespace(st_mtime=50.0, st_ctime=250.0, st_birthtime=250.0), None)):
            with self.subTest(name), mock.patch.object(gates.os, "name", "nt"):
                self.assertEqual(gates._changed_in(info, since, now), expected)
        with mock.patch.object(gates.os, "name", "nt"):  # a change time is no creation time on a later Python
            later = types.SimpleNamespace(st_mtime=50.0, st_ctime=150.0, st_birthtime=60.0)
            self.assertIsNone(gates._changed_in(later, since, now))

    @unittest.skipUnless(os.name == "nt", "the creation time of a copy is read on Windows")
    def test_a_copy_that_keeps_the_write_time_is_a_change_on_windows(self):
        self.write({"src/app.py": "x", "docs/a.md": "x"})
        self.assertEqual(self.changes(lambda: shutil.copy2(self.project / "docs" / "a.md", self.project / "docs" / "copy.md")),
                         ["docs/copy.md"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_delete_is_a_change_of_its_folder_and_a_new_cache_folder_is_none(self):
        self.write({"src/app.py": "x", "src/gone.py": "x", "lib/a.py": "x", "top.py": "x"})
        self.assertEqual(self.changes(lambda: (self.project / "src" / "gone.py").unlink()), ["src"])
        self.assertEqual(self.changes(lambda: (self.project / "top.py").unlink()), ["."])
        self.assertEqual(self.changes(lambda: shutil.rmtree(self.project / "lib")), ["."])

        def import_module():
            (self.project / "src" / "__pycache__").mkdir()
            (self.project / "src" / "__pycache__" / "app.pyc").write_bytes(b"x")
            (self.project / ".pytest_cache").mkdir()
        self.assertEqual(self.changes(import_module), [] if self.has_birth_time() else [".", "src"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_delete_beside_a_new_file_names_the_new_file_only(self):
        self.write({"src/app.py": "x", "src/gone.py": "x"})

        def change():
            (self.project / "src" / "gone.py").unlink()
            (self.project / "src" / "new.py").write_text("y", encoding="utf-8")
        self.assertEqual(self.changes(change), ["src/new.py"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_delete_after_a_change_to_a_cache_dot_or_ignored_entry_still_reads_as_a_delete(self):
        makers = {
            "cache folder": lambda: ((self.project / "src" / "__pycache__").mkdir(),
                                     (self.project / "src" / "__pycache__" / "a.pyc").write_bytes(b"x")),
            "dot file": lambda: (self.project / "src" / ".coverage").write_text("x", encoding="utf-8"),
            "ignored file": lambda: (self.project / "src" / "run.log").write_text("x", encoding="utf-8"),
            "ignored folder": lambda: (self.project / "src" / "out").mkdir(),
        }
        for name, make in makers.items():
            with self.subTest(name):
                self.write({"src/app.py": "x", "src/gone.py": "x", ".gitignore": "*.log\nout/\n"})
                for leftover in ("__pycache__", ".coverage", "run.log", "out"):
                    path = self.project / "src" / leftover
                    shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)

                def change():
                    make()
                    time.sleep(0.5)
                    (self.project / "src" / "gone.py").unlink()
                self.assertEqual(self.changes(change), ["src"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_new_cache_dot_or_ignored_entry_made_with_the_move_of_its_folder_is_none(self):
        self.write({"src/app.py": "x", ".gitignore": "*.log\n"})

        def change():
            (self.project / "src" / "__pycache__").mkdir()
            (self.project / "src" / "__pycache__" / "a.pyc").write_bytes(b"x")
            (self.project / "src" / "run.log").write_text("x", encoding="utf-8")
        self.assertEqual(self.changes(change), [] if self.has_birth_time() else ["src"])

    def repo(self, files: dict, *init: str) -> None:
        """A fresh project with `files` committed."""
        shutil.rmtree(self.project)
        self.project.mkdir()
        self.write(files)
        self.commit_all(*init)

    def delete_then_cache(self, *gone: str):
        """A delete of tracked files, then a check that makes cache entries in the same folders."""
        def change():
            for name in gone:
                path = self.project / name
                shutil.rmtree(path) if path.is_dir() else path.unlink()
            shutil.rmtree(self.project / ".pytest_cache", ignore_errors=True)
            self.cache_entries()
        return change

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_tracked_file_deleted_before_a_new_cache_entry_in_its_folder_is_reported(self):
        files = {"src/app.py": "x", "src/gone.py": "x", "top.py": "x", "lib/a.py": "x", "lib/b.py": "x"}
        for gone, reported in (("src/gone.py", "src/gone.py"), ("top.py", "top.py"), ("lib", "lib")):
            with self.subTest(gone), self.usable_births():
                self.repo(files)
                self.assertEqual(self.changes(self.delete_then_cache(gone)), [reported])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_rename_out_of_a_folder_before_a_new_cache_entry_is_reported_as_the_name_it_left(self):
        self.repo({"src/app.py": "x", "src/old.py": "x", "docs/a.md": "x"})

        def change():
            os.replace(self.project / "src" / "old.py", self.project / "docs" / "old.py")
            self.cache_entries()
        with self.usable_births():
            self.assertEqual(self.changes(change), ["docs/old.py", "src/old.py"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_new_cache_entry_still_explains_its_folder_where_every_tracked_file_is_there(self):
        self.repo({"src/app.py": "x", "src/keep.py": "x", ".gitignore": "*.log\n"})
        with self.usable_births():
            self.assertEqual(self.changes(self.delete_then_cache()), [])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_delete_of_an_untracked_file_before_a_new_cache_entry_stays_unseen(self):
        self.repo({"src/app.py": "x"})
        self.write({"src/scratch.py": "x"})
        with self.usable_births():
            self.assertEqual(self.changes(self.delete_then_cache("src/scratch.py")), [])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_project_with_no_repository_keeps_the_new_entry_rule(self):
        self.write({"src/app.py": "x", "src/gone.py": "x"})
        with self.usable_births():
            self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), [])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_index_is_read_for_each_version_and_hash_and_a_skipped_file_is_no_delete(self):
        setups = {
            "version 2": (lambda: None, ()),
            "version 3": (lambda: (self.git("update-index", "--skip-worktree", "src/skipped.py"),
                                   (self.project / "src" / "skipped.py").unlink()), ()),
            "version 4": (lambda: self.git("update-index", "--index-version", "4"), ()),
            "sha256": (lambda: None, ("--object-format=sha256",)),
        }
        for name, (prepare, init) in setups.items():
            with self.subTest(name), self.usable_births():
                self.repo({"src/app.py": "x", "src/gone.py": "x", "src/skipped.py": "x", "src/a/b/deep.py": "x"}, *init)
                prepare()
                self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), ["src/gone.py"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_worktree_and_a_folder_under_the_repository_find_their_index(self):
        self.repo({"src/app.py": "x", "pkg/m.py": "x", "pkg/gone.py": "x"})
        self.git("worktree", "add", "-q", str(tree := Path(self.tmp.name) / "tree"))

        def change(base: Path):
            def go():
                (base / "pkg" / "gone.py").unlink()
                (base / "pkg" / "__pycache__").mkdir()
                (base / "pkg" / "__pycache__" / "m.pyc").write_bytes(b"x")
            return go
        with self.usable_births():
            self.assertEqual(self.changes(change(tree), tree), ["pkg/gone.py"])
            (self.project / "pkg" / "gone.py").write_text("x", encoding="utf-8")
            self.assertEqual(self.changes(change(self.project), self.project / "pkg"), ["gone.py"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_an_index_this_cannot_read_leaves_the_folders_reported(self):
        index = self.project / ".git" / "index"
        broken = {
            "split index": lambda: self.git("update-index", "--split-index"),
            "sparse index": lambda: (self.git("sparse-checkout", "init", "--cone", "--sparse-index"),
                                     self.git("sparse-checkout", "set", "src")),
            "garbage": lambda: index.write_bytes(b"DIRC" + bytes(40)),
            "empty": lambda: index.write_bytes(b""),
            "a version git doesn't write": lambda: index.write_bytes(index.read_bytes()[:7] + b"\x09" + index.read_bytes()[8:]),
            "cut short": lambda: index.write_bytes(index.read_bytes()[:-30]),
            "a flipped byte": lambda: index.write_bytes(index.read_bytes()[:20] + b"\xff" + index.read_bytes()[21:]),
            "a directory": lambda: (index.unlink(), index.mkdir()),
        }
        for name, spoil in broken.items():
            with self.subTest(name), self.usable_births():
                self.repo({"src/app.py": "x", "src/gone.py": "x", "lib/a.py": "x"})
                spoil()
                self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), [".", "src"])
        with self.subTest("over the size limit"), self.usable_births(), mock.patch.object(gates, "_INDEX_BYTES", 100):
            self.repo({"src/app.py": "x", "src/gone.py": "x"})
            self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), [".", "src"])

    def test_a_version_4_index_that_expands_a_few_bytes_into_gigabytes_of_names_is_not_read(self):
        def entry(drop: int, tail: bytes) -> bytes:
            return bytes(24) + (0o100644).to_bytes(4, "big") + bytes(12) + bytes(20) + bytes(2) + bytes([drop]) + tail + b"\0"
        body = b"DIRC" + (4).to_bytes(4, "big") + (20000).to_bytes(4, "big") + entry(0, b"a" * 4000)
        body += b"".join(entry(1, b"b") for _ in range(19999))
        raw = body + hashlib.sha1(body).digest()
        start = time.monotonic()
        self.assertIsNone(gates._index_paths(raw, time.monotonic() + 60))
        self.assertLess(time.monotonic() - start, 5 * SLOWDOWN)
        body = b"DIRC" + (4).to_bytes(4, "big") + (9000).to_bytes(4, "big") + entry(0, b"a" * 4000)
        body += b"".join(entry(1, b"b") for _ in range(8999))
        self.assertIsNone(gates._index_paths(body + hashlib.sha1(body).digest(), time.monotonic() + 60))
        small = b"DIRC" + (4).to_bytes(4, "big") + (2).to_bytes(4, "big") + entry(0, b"src/a.py") + entry(4, b"b.py")
        self.assertEqual(gates._index_paths(small + hashlib.sha1(small).digest(), time.monotonic() + 60), [b"src/a.py", b"src/b.py"])

    def index_with(self, *extensions: bytes) -> bytes:
        body = b"DIRC" + (2).to_bytes(4, "big") + (0).to_bytes(4, "big") + b"".join(extensions)
        return body + hashlib.sha1(body).digest()

    def test_the_extensions_after_the_entries_are_skipped_when_optional_and_refuse_the_index_when_required(self):
        extension = lambda name, size=4, data=b"": name + size.to_bytes(4, "big") + (data or bytes(size))
        later = time.monotonic() + 60
        self.assertEqual(gates._index_paths(self.index_with(), later), [])
        self.assertEqual(gates._index_paths(self.index_with(extension(b"TREE"), extension(b"REUC", 0)), later), [])
        self.assertIsNone(gates._index_paths(self.index_with(extension(b"link"), extension(b"TREE")), later))
        self.assertIsNone(gates._index_paths(self.index_with(extension(b"sdir", 0)), later))
        self.assertIsNone(gates._index_paths(self.index_with(extension(b"TREE", 5000, b"x")), later))
        self.assertEqual(gates._index_paths(self.index_with(*[extension(b"EOIE", 0)] * 32), later), [])
        self.assertIsNone(gates._index_paths(self.index_with(*[extension(b"EOIE", 0)] * 33), later))
        self.assertIsNone(gates._index_paths(self.index_with(extension(b"EOIE", 0)), time.monotonic() - 1))

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_deadline_is_checked_before_the_index_is_hashed_and_while_the_folders_are_walked(self):
        self.repo({"src/sub/a.py": "x", "src/b.py": "x"})
        root = self.project.resolve()
        folder, since = str(root / "src" / "sub"), time.time() + 1
        self.assertEqual(gates._Tracked(root, since, time.monotonic() + 60).missing(folder), [])
        with mock.patch.object(hashlib, "sha1", side_effect=AssertionError("hashed")):
            self.assertIsNone(gates._Tracked(root, since, time.monotonic() - 1).missing(folder))
        tracked = gates._Tracked(root, since, time.monotonic() + 60)

        def past_after_one(path):
            tracked.stop_at = time.monotonic() - 1
            return False
        with mock.patch.object(gates.os.path, "lexists", past_after_one):
            self.assertIsNone(tracked.missing(folder))
        tracked = gates._Tracked(root, since, time.monotonic() + 60)
        with mock.patch.object(gates.os.path, "lexists", past_after_one):  # no tracked path under it for the later loop to catch
            self.assertIsNone(tracked.missing(str(root / "src" / "none")))

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_scan_that_stops_at_its_limit_reports_the_folders_it_had_left_to_check(self):
        self.repo({"src/app.py": "x", **{f"src/more/m{n}.py": "x" for n in range(12)}})
        old = time.time() - 3 * 86400
        for path in self.project.rglob("*"):
            os.utime(path, (old, old))
        since = time.time()
        time.sleep(0.05)
        (self.project / ".pytest_cache").mkdir()
        root = self.project.resolve()
        with self.usable_births():
            self.assertEqual(gates._scan(root, since, time.time() + 5 * SLOWDOWN), [])
            with mock.patch.object(gates, "_SCAN_LIMIT", 8):
                found = gates._scan(root, since, time.time() + 5 * SLOWDOWN)
        self.assertEqual([os.path.relpath(path, root) for _, path, _ in found], ["."])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_folder_the_index_spells_in_another_case_or_normalization_is_reported_where_names_fold(self):
        for name, tracked, disk in (("case", "docs", "Docs"), ("normalization", "caf\u00e9", "cafe\u0301")):
            for folds in ("true", "false"):
                with self.subTest(name, folds=folds), self.usable_births():
                    self.repo({f"{tracked}/a.md": "x", f"{tracked}/b.md": "x", "src/app.py": "x"})
                    self.git("config", "core.ignorecase", folds)
                    os.replace(self.project / tracked, self.project / disk)

                    def change():
                        (self.project / disk / "b.md").unlink()
                        (self.project / disk / "__pycache__").mkdir()
                    self.assertEqual(self.changes(change), [disk] if folds == "true" else [])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_repository_with_no_index_file_yet_tracks_nothing(self):
        self.write({"src/app.py": "x"})
        self.git("init", "-q")
        self.assertFalse((self.project / ".git" / "index").exists())
        with self.usable_births():
            self.assertEqual(self.changes(self.delete_then_cache()), [])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_folder_in_a_repository_of_its_own_is_reported_because_this_index_doesnt_list_its_files(self):
        for name, make in (("a nested repository", lambda path: path.mkdir()),
                           ("a submodule", lambda path: path.write_text("gitdir: ../../.git/modules/lib\n", encoding="utf-8"))):
            with self.subTest(name), self.usable_births():
                self.repo({"src/app.py": "x"})
                self.write({"deps/lib/a.py": "x"})
                make(self.project / "deps" / "lib" / ".git")

                def change():
                    (self.project / "deps" / "lib" / "__pycache__").mkdir()
                self.assertEqual(self.changes(change), ["deps/lib"])

    def test_a_version_4_path_length_that_takes_more_than_one_byte_is_read(self):
        def entry(drop: int, tail: bytes) -> bytes:
            encoded = bytes([drop & 127])
            drop >>= 7
            while drop:
                drop -= 1
                encoded = bytes([128 | drop & 127]) + encoded
                drop >>= 7
            return bytes(24) + (0o100644).to_bytes(4, "big") + bytes(12) + bytes(20) + bytes(2) + encoded + tail + b"\0"
        body = b"DIRC" + (4).to_bytes(4, "big") + (4).to_bytes(4, "big")
        body += entry(0, b"a" * 200) + entry(130, b"Z") + entry(0, b"b" * 200) + entry(200, b"Q")
        paths = gates._index_paths(body + hashlib.sha1(body).digest(), time.monotonic() + 60)
        self.assertEqual(paths, sorted([b"a" * 200, b"a" * 70 + b"Z", b"a" * 70 + b"Z" + b"b" * 200, b"a" * 70 + b"ZQ"]))

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_index_time_is_taken_from_the_file_that_is_read_and_a_symlinked_index_is_not_read(self):
        self.repo({"src/app.py": "x", "src/gone.py": "x"})
        real = os.fstat

        def newer(fd):
            info = real(fd)
            return types.SimpleNamespace(st_mode=info.st_mode, st_mtime=info.st_mtime + 10 * 86400)
        with self.usable_births(), mock.patch.object(gates.os, "fstat", newer):
            self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), [".", "src"])
        index = self.project / ".git" / "index"
        (kept := Path(self.tmp.name) / "real-index").write_bytes(index.read_bytes())
        index.unlink()
        index.symlink_to(kept)
        self.write({"src/gone.py": "x"})
        with self.usable_births():
            self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), [".", "src"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git") and hasattr(os, "mkfifo"), "needs git and mkfifo")
    def test_an_index_that_is_a_pipe_or_a_folder_is_not_read_and_leaves_no_descriptor_open(self):
        self.repo({"src/app.py": "x"})
        index = self.project / ".git" / "index"
        opened = []
        real = os.open

        def record(*args, **kwargs):
            opened.append(real(*args, **kwargs))
            return opened[-1]
        for name, make in (("a pipe", os.mkfifo), ("a folder", os.mkdir)):
            with self.subTest(name):
                index.unlink()
                make(index)
                opened.clear()
                signal.alarm(10)
                try:
                    with mock.patch.object(gates.os, "open", record):
                        self.assertIsNone(gates._Tracked(self.project.resolve(), time.time() + 1, time.monotonic() + 60)._read())
                finally:
                    signal.alarm(0)
                self.assertEqual(len(opened), 1)
                with self.assertRaises(OSError):
                    os.fstat(opened[0])
                index.unlink() if name == "a pipe" else index.rmdir()
                index.write_bytes(b"")

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_an_index_written_while_the_agent_ran_leaves_the_folders_reported(self):
        # `git rm` and `git mv` drop the name from the index along with the file, so the index no longer says it was there.
        self.repo({"src/app.py": "x", "src/gone.py": "x"})

        def change():
            self.git("rm", "-q", "src/gone.py")
            self.cache_entries()
        with self.usable_births():
            self.assertEqual(self.changes(change), [".", "src"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_delete_beside_a_changed_old_subfolder_is_still_a_delete_of_its_folder(self):
        self.write({"src/app.py": "x", "src/gone.py": "x", "src/sub/a.py": "x"})

        def change():
            (self.project / "src" / "sub" / "b.py").write_text("y", encoding="utf-8")
            (self.project / "src" / "gone.py").unlink()
        self.assertEqual(self.changes(change), ["src", "src/sub/b.py"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_delete_is_a_delete_where_an_entry_has_no_usable_birth_time(self):
        # Linux has none; a mount can report 0. Then no entry made or changed beside the delete explains the folder's move.
        self.write({"src/app.py": "x", "src/gone.py": "x", "src/sub/a.py": "x", "src/run.log": "x", ".gitignore": "*.log\n"})

        def delete_after_a_change_to_an_old_entry():
            (self.project / "src" / "run.log").write_text("y", encoding="utf-8")
            (self.project / "src" / ".coverage").write_text("y", encoding="utf-8")
            (self.project / "src" / "__pycache__").mkdir(exist_ok=True)
            (self.project / "src" / "gone.py").unlink()

        def delete_beside_a_changed_old_subfolder():
            (self.project / "src" / "sub" / "b.py").write_text("y", encoding="utf-8")
            (self.project / "src" / "gone.py").unlink()
        real = gates._born
        for birth in (None, 0.0, -1.0):
            reported = types.SimpleNamespace() if birth is None else types.SimpleNamespace(st_birthtime=birth)
            with self.subTest(birth=birth), mock.patch.object(gates, "_born", lambda info, reported=reported: real(reported)):
                self.write({"src/gone.py": "x"})
                self.assertEqual(self.changes(delete_after_a_change_to_an_old_entry), ["src"])
                self.write({"src/gone.py": "x"})
                self.assertEqual(self.changes(delete_beside_a_changed_old_subfolder), ["src", "src/sub/b.py"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_birth_time_that_is_the_change_time_on_every_entry_is_no_birth_time(self):
        # A mount that fills in its change time as the birth time would let any touched entry explain a delete.
        self.write({"src/app.py": "x", "src/gone.py": "x"})
        with mock.patch.object(gates, "_born", lambda info: info.st_ctime):
            self.assertEqual(self.changes(self.delete_then_cache("src/gone.py")), [".", "src"])
        with self.usable_births():
            self.write({"src/gone.py": "x"})
            self.assertEqual(self.changes(self.delete_then_cache()), [])

    def test_a_birth_time_is_real_only_where_it_differs_from_the_change_time(self):
        entry = lambda **times: types.SimpleNamespace(**times)
        self.assertTrue(gates._real_birth(entry(st_birthtime=5.0, st_ctime=5.5)))
        self.assertFalse(gates._real_birth(entry(st_birthtime=5.5, st_ctime=5.5)))
        self.assertFalse(gates._real_birth(entry(st_ctime=5.5)))
        self.assertFalse(gates._real_birth(entry(st_birthtime=0, st_ctime=5.5)))

    def test_a_birth_time_that_is_missing_or_not_above_zero_is_none(self):
        for info in (types.SimpleNamespace(), types.SimpleNamespace(st_birthtime=0), types.SimpleNamespace(st_birthtime=-3.0)):
            with self.subTest(info=vars(info)):
                self.assertIsNone(gates._born(info))
        self.assertEqual(gates._born(types.SimpleNamespace(st_birthtime=1.5)), 1.5)

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_delete_in_a_folder_whose_time_has_no_fraction_is_a_delete(self):
        # HFS+ and FAT keep whole seconds, so an entry made in the same second as the delete can't be told apart from it.
        self.write({"src/app.py": "x", "src/gone.py": "x"})
        old = time.time() - 3 * 86400
        for path in self.project.rglob("*"):
            os.utime(path, (old, old))
        since = time.time()
        time.sleep(1.02 - time.time() % 1)
        whole = float(int(time.time()))
        (self.project / "src" / "__pycache__").mkdir()
        (self.project / "src" / "gone.py").unlink()
        os.utime(self.project / "src", (whole, whole))
        root = self.project.resolve()
        # A birth time that matches the folder's whole second, whatever system this runs on.
        with mock.patch.object(gates, "_born", lambda info: whole + 0.05):
            found = gates._scan(root, since, time.time() + 5 * SLOWDOWN)
        self.assertEqual(sorted(os.path.relpath(path, root).replace(os.sep, "/") for _, path, _ in found), ["src"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_folder_time_a_float_rounds_to_a_whole_second_still_has_a_fraction(self):
        self.write({"src/app.py": "x", "src/gone.py": "x"})
        old = time.time() - 3 * 86400
        for path in self.project.rglob("*"):
            os.utime(path, (old, old))
        since = time.time()
        time.sleep(1.02 - time.time() % 1)
        (self.project / "src" / "__pycache__").mkdir()
        (self.project / "src" / "gone.py").unlink()
        stamp = int(time.time()) * 1_000_000_000 + 100
        os.utime(self.project / "src", ns=(stamp, stamp))
        info = os.stat(self.project / "src")
        if info.st_mtime_ns != stamp or info.st_mtime != int(info.st_mtime):
            self.skipTest("this volume keeps no such fraction")
        root = self.project.resolve()
        with mock.patch.object(gates, "_born", lambda info: stamp / 1e9 + 0.05):
            found = gates._scan(root, since, time.time() + 5 * SLOWDOWN)
        self.assertEqual(sorted(os.path.relpath(path, root).replace(os.sep, "/") for _, path, _ in found), [])

    def test_an_entry_is_born_with_its_folders_move_only_where_the_folders_time_has_a_fraction(self):
        born = types.SimpleNamespace(st_birthtime=100.05)
        entry = types.SimpleNamespace()
        self.assertTrue(gates._arrived(entry, 100.0, False, born))
        self.assertFalse(gates._arrived(entry, 100.0, True, born))
        self.assertFalse(gates._arrived(entry, 100.0, False, types.SimpleNamespace()))

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_renamed_folder_is_a_change_of_the_folder_that_holds_it(self):
        self.write({"src/utils/a.py": "x", "src/utils/b.py": "x", "src/app.py": "x"})
        self.assertEqual(self.changes(lambda: os.replace(self.project / "src" / "utils", self.project / "src" / "helpers")), ["src"])

    @unittest.skipIf(os.name == "nt", "a folder's time is read for deletes on POSIX only")
    def test_a_new_folder_with_files_names_the_files_only(self):
        self.write({"src/app.py": "x"})

        def change():
            (self.project / "src" / "pkg").mkdir()
            (self.project / "src" / "pkg" / "m.py").write_text("y", encoding="utf-8")
        self.assertEqual(self.changes(change), ["src/pkg/m.py"] if self.has_birth_time() else ["src", "src/pkg/m.py"])
