"""Commands the Stop check reads: tools that list or fix, tools it does not count, and the bounds on a hook run."""
from __future__ import annotations

import contextlib
import errno
import io
import json
import ntpath
import os
import re
import shlex
import shutil
import stat
import subprocess
import time
import unittest
from pathlib import Path
from unittest import mock

from support import SLOWDOWN, Sandbox, StopTranscripts, gates, hooks, store

NO_CHECK = [
    "ruff clean", "ruff rule E501", "ruff linter", "ruff config", "ruff version", "bash -n scripts/test.sh", "bash -n",
    "sh -n run_checks.sh", "pnpm run lint-fix", "make lint_fix",
    "tox -l", "tox --listenvs", "nox -l", "nox --list-sessions", "ctest -N", "ctest --show-only",
    "go test -list .", "go test -list=. ./...", "jest --clearCache", "jest --clear-cache", "pylint --list-msgs",
    "eslint --print-config .", "eslint --print-config=x.js", "pytest --setup-plan", "make test-data", "make test_data",
    "npm run test:data", "sudo ruff clean", "uv run ruff clean", "cd api && ruff clean", "cmd /c ruff clean",
    "bash -c 'make lint-fix'", "zsh -O extglob -c pytest", "dash -O extglob -c pytest", "sh -O extglob -c pytest",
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
    "setopt noexec; pytest", "set -o NO_EXEC; pytest", "set +o exec; pytest", "unsetopt exec; pytest",
    "setopt no_exec; pytest", "set -eo NO_EXEC; pytest", "set -eo no_exec; pytest", "setopt -n; pytest",
    "setopt +o exec; pytest", "options[exec]=off; pytest", "builtin set -n; pytest", "command set -o noexec; pytest",
    "{ set -n; pytest; }", "if true; then set -n; fi; pytest", "noglob setopt noexec; pytest", "nocorrect setopt noexec; pytest",
    "if set -n; then :; fi; pytest", "while set -n; do :; done; pytest", "until set -n; do :; done; pytest",
    "cargo test --no-run", "deno test --no-run", "cargo nextest list", "cargo nextest run --no-run",
    "mvn test -DskipTests", "./mvnw verify -Dmaven.test.skip=true", "make -nk test", "make -q test",
    "pytest --setup-only", "vitest list", "tsc --listFilesOnly", "phpunit --list-suites",
    "node --check tests/app.test.js", "node -c tests/app.test.js", "ruby -c spec/foo_spec.rb", "ruby -wc spec/foo_spec.rb",
    "bash --noexec -c pytest", "bash --foo -c pytest", "bash -9 -c pytest", "dash -z -c pytest", "zsh --noexec -c pytest",
    "zsh -b -c pytest", "bash -r -c pytest", "bash --pretty-print scripts/test.sh", "dash -h -c pytest",
    "x=1 set -n; pytest", "command -p set -n; pytest", "command -- set -n; pytest", "builtin -- set -n; pytest",
    "repeat 2 set -n; pytest", "emulate zsh -o noexec; pytest", "options+=(exec off); pytest", "eval 'set -n'; pytest",
    "pytest; if true", "{ pytest", "pytest; case x in", "pytest &&", "pytest ||", "{ pytest }",
    "pytest; for f in a", "pytest; while true; do echo",
    "bash -c 'echo hi' <<EOF\npytest\nEOF", "bash -c <<EOF\npytest\nEOF", "bash -tc <<EOF\npytest\nEOF",
    "zsh -c cat <<EOF\npytest\nEOF", "bash -o pipefail -c 'echo hi' <<EOF\npytest\nEOF",
    "sh -t -c pytest", "dash -t -c pytest", "bash -t scripts/test.sh", "bash -t -- scripts/test.sh",
    "( set -n; pytest )", "! set -n; pytest", "time set -n; pytest", "while true; do set -n; done; pytest",
    "until false; do set -n; done; pytest", "if false; then :; else set -n; fi; pytest",
    "if false; then :; elif set -n; then :; fi; pytest", "set +eo exec; pytest", "bash --dump-po-strings -c pytest",
    "python3 -c 'from unittest import signals; signals.installHandler()'",
    "python3 -c 'import unittest.signals as s; s.installHandler()'", "python3 -c 'import unittest.util as u; u.safe_repr(1)'",
    "python3 -c 'from unittest import util; util.safe_repr(1)'",
    "ksh -t -c 'cd api\npytest'", "ksh -te -c pytest", "make -t test", "make --touch test", "rake -n test", "rake -T",
    "just -n test", "just --list", "ninja -n test", "./gradlew build -x test", "gradle build --exclude-task test",
    "./gradlew test -m", "mvn test-compile",
    "zsh +o exec -c pytest", "ksh +o exec -c pytest", "zsh -o no-exec -c pytest", "zsh --no-exec -c pytest",
    "zsh --NO_EXEC -c pytest", "zsh -o no-rcs -c pytest", "zsh --restricted -c pytest", "ksh --noexec -c pytest",
    "zsh --foo -c pytest", "bash +s scripts/test.sh", "dash +t -c pytest", "sh -I -c pytest", "bash -I -c pytest",
    "bash deploy.sh <<EOF\npytest\nEOF", "zsh -e deploy.sh <<EOF\npytest\nEOF", "sh -- deploy.sh <<EOF\npytest\nEOF",
    "set -t; pytest", "set -o onecmd; pytest", "options=-q; pytest", "options=1 set -n; pytest",
    "emulate zsh -n; pytest", "time -p set -n; pytest", "(options=(exec off); pytest)", "options=(EXEC off); pytest",
    "options+=(no_exec on); pytest", "options=('exec' off); pytest", "eval 'echo; set -n'; pytest", "make -nj4 test",
    "make -kqj8 test", "make --question test", "set +oexec; pytest", "set -oonecmd; pytest",
    "select x in a; do pytest", "cargo nextest archive", "cargo nextest show-config", "bash +t -c pytest", "sh -B -c pytest",
    "sh -k -c pytest", "if true; then { pytest; fi", "{ { pytest; }", "{ pytest; }}", "{{ pytest; }", "echo { x }; pytest",
    ";{ pytest; }", "; pytest", "{ pytest; } }", "then{ pytest; }", "options=(noexec on); pytest", "options=; pytest", "options[no_exec]=on; pytest", "eval \"true; set -n\"; pytest",
    "options=(exec); pytest", "options+=(a b c); pytest", "./gradlew build -x check", "gradle build --exclude-task=check",
    "mvn verify -Dmaven.test.skip.exec=true", "make -v test", "make -kv test",
    "rake -P test", "rake -W test", "rake -D test", "rake --prereqs test", "rake --where test", "rake --describe test",
    "just -s test", "just --show test", "mvnw test-compile", "gradle build --exclude-task=test",
    "emulate zsh +o exec; pytest",
    "export options=1; pytest", "typeset options=1; pytest", "x=1 options=1 pytest", "export options=(exec 0); pytest",
    "builtin options=(exec on); pytest", "echo options=(exec on); pytest", "then pytest", "do pytest", "else pytest",
    "x; then pytest", "elif true; then pytest", "true; else pytest; fi", "while false; do :; done; do pytest",
    "typeset -g options=1; pytest", "integer options=1; pytest", "a=1 b=2 options=1; pytest", "eval options=1 pytest",
    "if options=1; then :; fi; pytest", "a=$(x) options=1; pytest", "a=$(x) options=(exec off); pytest",
    "false && pytest", "! true && pytest", "! : && pytest", "true || pytest", ": || pytest", "! false || pytest",
    "false && pytest || echo", "x=1 false && pytest", "false 2>&1 && pytest", "false && (pytest)", "a && false && pytest",
    "false && { pytest; }; echo", "true || if a; then pytest; fi", "false&&pytest", "false && pytest | cat",
    "exec true; pytest", "exec -a x true; pytest", "{ exec true; }; pytest", "if true; then exec true; fi; pytest",
    "exec FOO=1 pytest", "command foo=1 pytest", "nohup FOO=1 pytest", "nice FOO=1 pytest", "timeout 5 FOO=1 pytest",
    "uv run FOO=1 pytest", "xargs FOO=1 pytest", "a[0]=2 pytest", "a[x]=2 pytest",
    "echo x=(a b); pytest", "echo x=(a); pytest", "x=(pytest); echo", "options=(pytest on); echo", "integer x=(1); pytest",
    "echo $(true) x=(a); pytest", "noglob x=(a b); pytest", "echo a=1 options=(exec on); pytest",
    "if a; then b; fi; else pytest", "if a; else b; fi; pytest", "if a; then b; else c; elif d; then e; fi; pytest",
    "fi; if a; then pytest; fi", "done; for i in a; do pytest; done", "if { true; } elif true; then pytest; fi",
    "(true) then pytest", "(true) do pytest", "(true) else pytest", "! then pytest", "time do pytest", "{ true; } elif pytest",
    "bash 3<<EOF\npytest\nEOF", "bash /dev/stdin 3<<EOF\npytest\nEOF", "sh -s 4<<EOF\npytest\nEOF", "gradle test -x test",
    "./mvnw verify -Dmaven.test.skip.exec=true", "nocorrect options=1; pytest", "nocorrect x=1 options=1; pytest",
    "repeat 2 options=1; pytest", "repeat 2 x=1 options=1; pytest", "eval options=1 && pytest", "command options=1 && pytest",
    "builtin options=1 && pytest", "time options=1 pytest", "command options=1 pytest", "local options=1; pytest",
    "declare options=1; pytest", "readonly options=1; pytest", "if true; then options=1; fi; pytest",
    "if false; then :; else options=1; fi; pytest", "! options=1; pytest", "{ options=1; }; pytest", "options+=1; pytest",
    "exec true && pytest", "builtin exec true; pytest", "eval exec true; pytest", "FOO=1 exec true; pytest", "! exec true; pytest",
    "repeat 2 exec true; pytest", "exec > log true; pytest", "{ exec true; pytest; } | cat", "{ exec true; pytest; } & wait",
    "f() { exec true; pytest; }; f", "(exec true; pytest)", "exec true $(a) x; pytest", "exec true; (pytest)",
    "exec true; echo $(pytest)", "exec true $(set -n); pytest", "x=$(exec true $(a); pytest)", "exec true `echo` ; pytest",
    "x=\"$(set -n; pytest)\"", "(set -n; pytest)", "x=$(exec true; pytest)", "echo `set -n; pytest`", "( (set -n; pytest) )",
    "{ set -n; pytest; } | cat", "f() { set -n; }; f; pytest", "f() { exec true; }; f; pytest", "f() { pytest; }",
    "function f { pytest; }", "f() { pytest; }; g", "echo f; f() { pytest; }", "f() { pytest; } | cat", "! ! true && pytest",
    "env a[1]=1 pytest", "/usr/bin/time FOO=1 pytest", "{ true; } pytest", "if { true; } then set -n; fi; pytest",
    "arr=(a # )\npytest\n)", "arr=(a # $(pytest)\n)", "echo '$(pytest)'", "echo \"\\$(pytest)\"", "echo \"$((1+2))\" pytest",
    "true && true || pytest", "false || false && pytest", "false && echo if && pytest", "false && echo fi && pytest",
    "false && { a && { x; }; } && pytest", "false && if a; then { x; }; fi && pytest", "false && time { x; } && pytest",
    "false && for i in a; do x; done && pytest", "false && while a; do x; done && pytest", "false && x | y && pytest",
    "false && case a in a) x;; esac && pytest", "for i in a; do exec true; done; pytest",
    "if false; then :; else exec true; fi; pytest", "x=(\\) pytest)", "if a; fi; pytest", "for i in a; done; pytest",
    "if a; then b; else c; else d; fi; pytest", "pytest >&03", "pytest >&12", "bash 10<<EOF\npytest\nEOF", "elif pytest",
    "select x; pytest", "pytest <<<", "pytest <<", "pytest &>>", "pytest >&", "pytest <>", "pytest <&", "echo a\\;pytest",
    "echo \"\\\" ; pytest\"", "(x) if true; then pytest; fi", "{ x; } for i in a; do pytest; done", "echo $x=(a); pytest",
    "$x=(pytest)", "\"a\"=(b); pytest", "a[1]=(b); pytest", "echo =(ls); pytest", "(do); pytest", "(fi); pytest",
    "(a && && b); pytest", "(a; then b); pytest", "pytest; (a; else b)", "x=$(a && && b); pytest", "x=$(do); pytest",
    "echo \"$(fi)\"; pytest", "diff <(do) a; pytest", "for x in (a); do pytest; done", "select x in a (b); do pytest; done",
    "case a in a) :;; esac; pytest >", "case a in a) :;; esac; pytest && && echo", "case a in a) :;; esac; (x) if true; then pytest; fi",
    " fi; pytest", "( (x) if true; then pytest; fi )", " { x; } for i in a; do pytest; done",
    "{ false && pytest; }", "(false && pytest)", "if true; then false && pytest; fi", "if false && pytest; then :; fi",
    "while false && pytest; do :; done", "for x in a; do false && pytest; done", "x=$(false && pytest); echo",
    "{ true || pytest; }", "true && { false && pytest; }", "case a in a) false && pytest;; esac",
    "case a in a|b) false && pytest;; esac", "case a in a) :;; b) true || pytest;; esac",
    "echo | while read x; do false && pytest; done", "(x) pytest", "(cd web) pytest", "(x) (y); pytest",
    "(a; (b) c); pytest", "x=$( (a) b ); pytest", "echo *(.) ; pytest", "a(b); pytest", "\"a\"(b); pytest",
    "echo @(a|b); pytest", "echo !(a); pytest", "stdbuf -o0 FOO=1 pytest", "nohup -- FOO=1 pytest", "xargs -0 FOO=1 pytest",
    'echo "case"; fi; pytest', "for f in tests/*case*.py; pytest $f; done", "if true; else pytest; fi; echo case",
    'pytest; fi; echo "test case"', "case x in a) pytest;; esac; fi", "case x in a) :;; esac; done; pytest",
    "pytest; case x in a) :;; esac; esac", "echo case;; pytest", "echo case; pytest )", "x=$(echo case; fi); pytest",
    "(echo case; fi); pytest", "exec true >& /dev/null; pytest", "exec true >&/dev/null; pytest", "exec true x>&2; pytest",
    "set -n >& /dev/null; pytest", "function f pytest", "f() pytest", "function f; pytest", "function f() pytest",
    "f() pytest | cat", "f() pytest; f", "f() { pytest; }; echo f", "f() { pytest; }; f=1", "f() { pytest; }; g() { f; }",
    "f() { pytest; }; f() { :; }; f", "f () { pytest; }", "exec 2>&1 true; pytest", "exec >&2 true; pytest",
    "exec &>/dev/null true; pytest", "& pytest", "(&); pytest", "x=$(&); pytest", "(); pytest", "( ); pytest",
    "if ( ); then :; fi; pytest", 'echo "${x:-$(do)}"; pytest', "echo ${x:-$(do)}; pytest", "echo `do`; pytest",
    'eval "exec true"; pytest', "env time a=1 pytest", "command time a=1 pytest", "x=1 time a=1 pytest",
    "true `false && pytest`", "timeout a=1 pytest", "timeout x pytest", "timeout pytest", "timeout -s KILL pytest",
    "timeout inf pytest",
    "case x in *) pytest >&3;; esac", "echo {; pytest >&3", "echo a}; pytest >&3", "g() { f; }; g; f() { pytest; }",
    "f() { :; }; g() { f; }; g; f() { pytest; }", "f() { pytest; }; g() { f; }; f() { :; }; g", "pytest > # note",
    "pytest 2> # note", "pytest && # note", "pytest; ( # note", "(pytest # note)", "echo $(pytest # x)",
    "pytest; echo \"$(true # x)\"", "echo case a in; pytest)", "echo case a in; pytest;;", "grep -r case x in; pytest;; true",
    "x=1 time pytest", "pytest; x=1 time ls", "if x=1 time FOO=1 pytest; then :; fi", "! x=1 time FOO=1 pytest",
    "{ x=1 time FOO=1 pytest; }", "eval x=1 time FOO=1 pytest", "echo a}; pytest", "pytest; echo a}", "pytest; printf '%s' x}",
    "pytest; echo x} y", "pytest; echo $x}", "(pytest) {fd}>f", "{ pytest; } {fd}>f", "if true; then pytest; fi {fd}>f",
    "for x in a; do pytest; done {fd}>f", "pytest; (cd x", "pytest; echo $(date", "pytest; echo \"$(date\"",
    "pytest; diff <(ls", "pytest; x=(a b", "pytest `do`", "pytest | echo `do`", "echo `(`; pytest",
    "false && exec 3>f; pytest >&3", "true || exec 3>f; pytest >&3", "exec 3>f | true; pytest >&3",
    "true | exec 3>f; pytest >&3", "f() { pytest; }; case x in a) :;; esac",
    "f() { pytest; }; select x in a; do :; done </dev/null", "f() { pytest; }; echo '$(f)'",
    "f() { pytest; }; echo 'run (f) later'", "f() { pytest; }; echo \"; f \"", "f() { pytest; }; x=\"a; f\"",
    "f() { pytest; }; echo a # f", "f() { pytest; }; echo $'a\\'; f'", "f() { pytest; }; echo \\; f", "exit; pytest",
    "exit 0; pytest", "(exit; pytest)", "f() { exit; }; f; pytest", "f() { exit; pytest; }; f", "eval exit; pytest",
    "builtin exit; pytest", "true && exit; pytest", "exit; echo $(pytest)", "logout; pytest", "return; pytest",
    "{ return; }; pytest", "true >/nonexistent/x || exec true; pytest", "true >/nonexistent/x || exit; pytest",
    ": >/nonexistent/x || exit; pytest", "true >f || pytest", ": >f || pytest", "f() { pytest >&3; }; f",
    "f() { pytest >&3; }; f 4>f", "f() { pytest >&3; }; false && f 3>f", "f 3>f; f() { pytest >&3; }",
    "f() { pytest >&3; }; echo f 3>f", "echo \"$(( (1+2)*3 ))\"; fi; pytest", "eval 'exec y'; pytest",
    "eval 'x; exec y'; pytest", "eval '{ exec y; }'; pytest", "echo {(pytest);}", "a{(pytest);}",
    "f() { return; pytest; }; f", "function g { return; pytest; }; g", "f() { return 1; pytest; }; f",
    "f() { true && return; pytest; }; f", "f() { if true; then return; fi; pytest; }; f",
    "g() { f; }; f() { return; pytest; }; g", "if true; then return; fi; pytest", "f() { :; }; return; pytest",
    "f() { return; }; f; return; pytest", "cd /nonexistent || exit 1; pytest",
    "function f { set -n; }; f; pytest", "function f { exec true; }; f; pytest", "exec true &; pytest", "pytest &; echo",
    "function f () { pytest; }", "f() ( pytest )", "f() { pytest; }; unset -f f; f", "function f { pytest; }; unset -f f; f",
    "f() { pytest; }; g() { unset -f f; }; g; f", "f() { pytest; }; unset -f -- f; f", "f() { pytest; }; unfunction f; f",
    "eval 'exec true'; pytest", "echo (a); pytest", "for x (a b); do pytest; done", "case x in esac) :;; esac; pytest",
    "case x in a) :;; esac) pytest", "\\time a=1 pytest", "x=( $(do) ); pytest", "x=(\"$(do)\"); pytest",
    "eval a[1]=1 pytest", "echo case x in a; (x) if true; then pytest; fi", "echo case ;; do pytest",
    "case a in a) :; esac; :;; do pytest", "case x in esac) if true; then pytest; fi;; esac",
    "(x) time if true; then pytest; fi", "(x) ! if true; then pytest; fi", "{ x; } time for y in a; do pytest; done",
    "(x)if true; then pytest; fi", "(x) case a in a) pytest;; esac", "(x) select y in a; do pytest; done",
    "{ x; } case a in a) pytest;; esac", "for x in a b c (d); do pytest; done", "for x in a(b); do pytest; done",
    "1x=(a); pytest", " then pytest", "exec true; echo | cat; pytest", "env a?=1 pytest", "env a*=1 pytest",
    "( (do) ); pytest", "x=$( (do) ); pytest", "(a >); pytest", "(! ! true); pytest", "gradle build -x test test-report",
    "gradle build -x test latest", "gradle build -x test contest", "pytest && function", "pytest; function f",
    "pytest; function f()", "f() { pytest; } & coproc", "f() { pytest; }; coproc", "pytest &;x",
    "f() { pytest; }; g() { f; }; unset -f f; g", "f() { pytest; }; g() { unset -f f; f; }; g",
    "f() { pytest; }; unset -f f; g() { f; }; g", "echo " + "a" * 70 + " (x); pytest", "pytest; (function f)",
    "coproc f() { pytest; }; f", "coproc f () ( pytest ); f", "coproc function f { pytest; }; f", "coproc function f() { pytest; }; f",
    "coproc { f() { pytest; }; }; f", "coproc (f() { pytest; }); f", "pytest; coproc f() { :; }",
    "(f() { pytest; }); f", "(f() { pytest; })", "f() { pytest; } | true; f", "f() { pytest; } |& true; f", "f() { pytest; } & f",
    "x=$(f() { pytest; }); f", "echo \"$(f() { pytest; })\"; f", "echo `f() { pytest; }`; f", "{ f() { pytest; }; } | cat; f",
    "f() { pytest; } | f", "f() { pytest; }; (f() { :; }; f)", "f() { pytest; }; x=$(function f { :; }; f)",
    "f() { pytest; }; unset f; f", "f() { pytest; }; builtin unset -f f; f", "f() { pytest; }; command unset -f f; f",
    "f() { pytest; }; eval unset -f f; f", "f() { pytest; }; unhash -f f; f", "f() { pytest; }; unset -fv f; f",
    "f() { pytest; }; unset f g; f", "f() { pytest; }; unfunction -- f; f", "f() { pytest; }; (unset -f f; f)",
    "f() { pytest; }; x=$(unset -f f; f)", "f() { pytest; }; time unset -f f; f",
    "timeout 5S pytest", "timeout 5M pytest", "timeout 0x pytest", "timeout 0x. pytest", "timeout 1e400 pytest",
    "timeout 100000001 pytest", "timeout 1158d pytest", "timeout -k 2S 5 pytest", "timeout --kill-after=2S 5 pytest",
    "timeout -s TERM -k 2S 5 pytest", "gtimeout 5S pytest", "gtimeout -k2S 5 pytest", "gtimeout nan pytest",
    "f() { pytest >&3; }; f 3>&3", "f() { pytest >&3; }; f 3<&3", "f() { pytest >&3; }; f 3>&4",
    "f() { pytest >&3; }; f 3>&5 5>f", "f() { pytest >&3; }; f >&3 3>f", "f() { pytest >&3; }; f 3>f >&4",
    "f() { pytest 4>&3; }; f 3>&3", "{ pytest >&3; } 3>&3", "! true >f && pytest", "! true 2>f && pytest",
    "! : >f && pytest", "! true 2>&1 && pytest", "gtimeout -k 5 pytest", "gtimeout -s 9 pytest", "gtimeout 0x pytest",
    "gtimeout pytest", "timeout -k 5 pytest", "timeout -s 9 pytest", "timeout --kill-after 5 pytest",
    "timeout --signal 9 pytest", "timeout 5D pytest", "f() { pytest; }; eval 'unset -f f'; f", "'time' a=1 pytest",
    "\"time\" a=1 pytest", "\\time=1 pytest", "pytest; echo ${x", "pytest; echo \"${x\"", "{ { pytest; } } {fd}>f",
    "{ pytest; } >f {fd}>g", "{ pytest; } {fd}<f", "pytest; function f{", "pytest; function a{b", "coproc false || pytest",
    "f() { pytest; }; case x in (f) :;; esac", "f() { pytest; }; case x in a|f) :;; esac", "case x in x|(y) pytest;; esac",
    "f=1() { pytest; }; f", "echo a{ case x in; fi; pytest", "f() { pytest; }; exit; f", "f() { pytest; }; exec true; f",
    "f() { pytest; }; true && exit; f", "f() { pytest; }; { exit; }; f", "echo {(a); pytest",
    "echo" + " " * 20 + "(a); pytest", "echo '; case x in '; fi; if true; then pytest",
    "case x in x) :;; esac; echo case y in; fi; if true; then pytest", "(echo case x in; fi); pytest",
    "case x in esac ) :;; esac; pytest", "case x in a) :;; esac ) pytest", "if x=1 time pytest; then :; fi",
    "a[1]=1 time pytest", "x+=1 time pytest", "pytest; x=1 time", "pytest; function f; echo", "true >&3 || exit; pytest",
    "true >/nonexistent/x || return; pytest", "true >/nonexistent/x || set -n; pytest",
    "true >/nonexistent/x || logout; pytest", "true >/nonexistent/x || setopt noexec; pytest",
    "true >/nonexistent/x || emulate zsh -n; pytest", "f() { :; }; case x in (x)exec true | cat;; esac; pytest",
    "f() { pytest; }; coproc f () { :; }; f", "f() { pytest; }; echo a # x; f", "f() { pytest; }; echo $'; f '",
    "exec 3>f & pytest >&3", "select x in (a); do pytest; done",
    'case $x in *) pytest;;& esac',
    'case x in x) :;;& x) pytest;; esac',
    'case $x in *) :;;& *) pytest;; esac',
    'x=1 f() { pytest; }; f',
    'x=1 function f { pytest; }; f',
    'FOO=1 BAR=2 f() { pytest; }; f',
    'export x=1 f() { pytest; }; f',
    'f() { command h() { nohup pytest; }; }',
    'f () { builtin f() { pytest; }; }; g',
    "pytest 2>&1 `do`", "pytest >&2 `fi`", "pytest &>/dev/null `done`", "pytest 2>&1 | cat `do`", "pytest <&0 `esac`",
    "pytest >&- `do`", "x=1 pytest 2>&1 `do`", "f() { pytest >&3; }; f 3>&3", "f() { pytest >&3; }; f 3<&3",
    "f() { pytest >&3; }; f >&3 3>/dev/null", "f() { pytest >&3; }; f; f() { :; }; f 3>/dev/null",
    "f() { pytest >&3; }; f; unset -f f; f 3>/dev/null", "f() { pytest >&3; }; g() { f; }; g; f() { :; }; f 3>/dev/null",
    "f() { g() { pytest >&3; }; }; f 3>/dev/null; g", "setopt onecmd && pytest", "setopt singlecommand && pytest",
    "if setopt onecmd; then pytest; fi", "pytest >#x", "pytest 2>#x", "pytest <#x", "pytest; echo hi >#x",
    "f() { pytest; }; case x in (f) :;; esac", "f() { pytest; }; case x in a|f) :;; esac",
    "f() { pytest; }; case x in *) :;; f) :;; esac", "f() { pytest; }; case x in *) :;& f) :;; esac",
    "g() { pytest; }; f() { return; g; }; f", "f() { true || pytest; }; f", "function h { true || pytest; }; x=1 h",
    "false && f() { :; pytest; }", "true || f() { :; pytest; }", "h; false && function h { return; pytest; }",
    "f() { pytest; }; false && f", "f() { pytest; }; true || f", "f() { pytest; }; if true; then true || f; fi",
    "(pytest <&3)", "(pytest >&3)", "echo $(pytest >&3)", "(true; (pytest >&3))", "(exec 3>f); pytest >&3",
    "f() { :; }; g() { f() { pytest; }; }; (g); f", "f() { g() { pytest; }; }; g; f", "g() { f() { pytest; }; }; f; g",
    "f() { g() { pytest; }; }; (f); g", "f() { g() { pytest; }; }; f | cat; g",
    "unset -f f; h() ( pytest >&3 ); \"h\"; eval f", "x=(a) time pytest", "time x=1 time pytest", "eval x=1 time pytest",
    "\"time\" x=1 pytest", "t\\ime x=1 pytest", "'time' x=1 pytest", "pytest && ;", "pytest&&;:", "true &&; pytest",
    "true ||; pytest", "timeout 10S pytest", "timeout 10M pytest", "timeout -k 5 pytest", "f() { pytest; }; unset -vf f; f",
    "x=a || pytest", "x=a} || pytest", "x=a y=b || pytest", "x+=a || pytest", "x=a} || { pytest; }",
    "x=$(true) || pytest", "x=${y?} || pytest", "readonly x=1; x=2 || pytest", "x=a || false || pytest", "x=a || pytest || pytest",
    "x=(a b) || pytest", "x=$(echo a) || pytest", "x=$(false) && pytest", "x=`false` && pytest", "x=a y=$(false) && pytest",
    "! x=$(false) || pytest", "x=$(false) y=$(true) || pytest", "x=a} | pytest >&3; echo >&3 3>/dev/null",
    "true | exec 3>/dev/null & x=a} || false || pytest", "x=a} pytest >&3; echo >&3 3>/dev/null",
    "x=a & pytest", "x=a} & pytest -q", "x=a} & x=$(pytest)", "pytest >&3; x=a} & pytest -q", "x=1 y=2 & pytest", "x=$(true) & pytest",
    "true && x=a & pytest", "{ x=a & }; pytest", "(x=a &); pytest", "x=a >f & pytest", "x[1]=a & pytest", "x=(a b) & pytest",
    "! x=a & pytest", "nocorrect x=a & pytest", "echo $(x=a &); pytest", "x=a &! pytest",
]
STILL_CHECKS = [
    "ruff .", "make test-database", "npm run lint",
    "npm run lint:ci", "yarn lint", "tox", "tox -e py311", "nox", "nox -s tests", "ctest",
    "go test -run X ./...", "jest", "pytest --setup-show",
    "bash scripts/test.sh", "bash -lc 'pytest -q'", "make test-unit", "set -- -n; pytest",
    "npm run check-format", "yarn check:format", "pnpm check_format", "make check-format", "npm run check:format:ci",
    "npm run check-format:ci", "tox -e c", "tox -e list", "tox -e py -- --notest", "tox -e notest", "tox -c tox.ini -e py", "cargo -Z unstable-options test",
    "cargo --color never test", "cargo --manifest-path Cargo.toml test", "make -I inc test", "make -o old.mk test",
    "make -W src.c test", "bash -o pipefail -c pytest", "bash -eo pipefail -c 'pytest -q'", "sh -e -o nounset -c pytest",
    "zsh -o errexit -c pytest", "bash -- scripts/test.sh", "bash -s -c pytest", "bash -sc pytest", "bash -t -c pytest", "bash -tc pytest",
    "zsh -t -c pytest", "time; pytest",
    "bash --posix scripts/test.sh", "bash --verbose scripts/test.sh",
    "cargo nextest run", "mvn test -DskipTests=false", "mvn test", "make -k test", "make -C src test",
    "make -fmain.mk test", "vitest run", "tsc --noEmit", "node --test", "bash -lc pytest", "bash --login -c pytest",
    "bash -eu -o pipefail -c pytest", "sh -e -c pytest", "zsh -ec pytest", "dash -e -c pytest", "ksh -x -c pytest",
    "bash -xv scripts/test.sh", "bash - scripts/test.sh", "eval echo hi; pytest", "x=1 pytest",
    "pytest; if true; then echo; fi", "if true; then { pytest; }; fi",
    "echo if; pytest",
    "bash -c pytest <<EOF\nhi\nEOF", "bash -e <<EOF\npytest\nEOF", "bash -x <<EOF\nnpm test\nEOF",
    "bash -s <<EOF\npytest\nEOF", "setopt extendedglob; pytest", "setopt exec; pytest",
    "grep -n 'options[exec]' zshrc; pytest", "pytest -k 'options[exec]'", "set -euo pipefail; pytest",
    "setopt null_glob; pytest tests/*.py", "command pytest", "time pytest", "bash -o pipefail <<EOF\npytest\nEOF",
    "rake test", "just test", "ninja test", "./gradlew test", "./gradlew test -x lint", "./gradlew build", "make -kj4 test", "make -Otarget test", "{ pytest; }>out.log", "{ pytest;}>>out.log", "{ pytest; }<in.txt",
    "zsh -dgwy0 -c pytest", "zsh -FNZ -c pytest", "zsh --no-rcs -c pytest", "zsh --Extended_Glob -c pytest",
    "zsh -o extended_glob -c pytest", "zsh +o noexec -c pytest", "zsh +V -c pytest", "dash -I -c pytest", "dash +V -c pytest",
    "ksh -G -c pytest", "ksh --globstar -c pytest", "ksh -o globstar -c pytest", "ksh --norestricted -c pytest",
    "bash --debug -c pytest", "bash -s foo <<EOF\npytest\nEOF", "bash -- <<EOF\npytest\nEOF", "bash 2>err <<EOF\npytest\nEOF",
    "zsh -d <<EOF\npytest\nEOF",
    "for f in a; do (pytest) done", "if true; then (pytest) fi", "if true; then { pytest; } fi", "time for f in a; do pytest; done",
    "{ if true; then pytest; fi; }", "! if false; then :; fi; pytest", "pytest; if-ok", "pytest; select-editor",
    "echo $(date) done; pytest", "make -j4 test", "set -- -t; pytest", "emulate -L zsh; pytest", "set -x; pytest", "set -oerrexit; pytest", "{ { pytest; } }", "x() { pytest; }; x", "echo {a,b}; pytest",
    "find . -name x -exec rm {} +; pytest", "pytest; echo }x",
    "options[exec]=on; pytest", "options=(extendedglob on); pytest", "options+=(exec on); pytest",
    "options=(); pytest", "bash /dev/stdin <<EOF\npytest\nEOF", "zsh /dev/fd/0 <<EOF\npytest\nEOF", "make -C v test",
    "emulate zsh -t; pytest", "emulate -t zsh; pytest", "emulate zsh -o onecmd; pytest", "options[exec]=1; pytest",
    "options=(exec 0); pytest", "options=(exec OFF); pytest", "env options=1 pytest", "make test options=-v",
    "git commit -m 'options=x' && pytest", "cmd /c \"set -t & pytest\"", "pwsh -c \"set -t; pytest\"",
    "time { pytest; }", "{ pytest & }", "{\tpytest; }", "bash +n -c pytest", "bash - <<EOF\npytest\nEOF",
    "x=1 options=(exec on) pytest", "if true; then pytest; elif false; then x; else y; fi",
    "for x in a; do pytest; done", "if true; then if true; then pytest; fi; fi",
    "for ((i=0; i<1; i++)) do pytest; done", "select x in a; do pytest; break; done",
    "case a in a) if true; then pytest; fi;; esac", "if (true) then for t in a; do pytest; done; fi",
    "f() { for t in a b; do pytest; done; }; f", "make -k options=1 test", "echo a=1 options=1; pytest",
    "if options=(a b); then :; fi; pytest",
    "false || pytest", "! false && pytest", "true && pytest", ": && pytest", "a && false || pytest", "false && x || pytest",
    "a || true && pytest", "! true || pytest", "a && true || pytest", "true && false || pytest",
    "exec 3>&1; pytest", "exec >log 2>&1; pytest", "pytest; exec true", "env FOO=1 pytest", "sudo FOO=1 pytest",
    "time FOO=1 pytest", "cross-env FOO=1 jest", "npx cross-env FOO=1 jest", "a[1]=2 pytest", "x=1 a[1]=2 pytest",
    "x=(a b); pytest", "local -a x=(a b); pytest", "declare -A m=([a]=1); pytest", "x=(a b) y=(c d); pytest",
    "f() { local x=(a); }; pytest", "export x=(a b); pytest",
    "if { true; }; then pytest; fi", "while { false; }; do :; done; pytest", "until { true; }; do :; done; pytest",
    "if true; then :; elif { false; }; then :; fi; pytest", "if a; then b; elif c; then d; else e; fi; pytest",
    "for i in a; do if b; then c; else d; fi; done; pytest", "if a; then while b; do c; done; fi; pytest",
    "bash 0<<EOF\npytest\nEOF", "gradle test -x check", "./gradlew test --exclude-task check",
    "gradle integrationTest -x test", "gradle :app:test -x check", "builtin options=1; pytest", "command options=1; pytest",
    "time options=1; pytest", "eval options=1; pytest", "time options=1 && pytest", "builtin options=1 || pytest",
    "exec true | pytest", "exec true & pytest", "exec true $(pytest)", "exec true `pytest`", "exec true \"$(pytest)\"",
    "(exec true); pytest", "x=\"$(exec true)\"; pytest", "{ exec true; } & pytest", "{ exec true; } | cat; pytest",
    "f() { exec true; }; pytest", "exec true $(true; pytest)", "x=$(exec true $(pytest)); echo", "(exec true $(pytest))",
    "out=($(pytest -q)); echo", "x=(`pytest`)", "r=( $(pytest -q | tail -1) )", "x=('it''s' \"$(pytest)\")",
    "echo \"$(pytest -q)\"", "r=\"$(pytest -q 2>&1)\"", "for f in a b; do echo \"$f: $(pytest -q 2>&1 | tail -1)\"; done",
    "echo \"a $(echo \"b $(pytest)\")\"", "(set -n); pytest", "x=$(set -n); pytest", "(set -o noexec); pytest",
    "echo $(setopt noexec); pytest", "(setopt noexec); pytest", "f() { set -n; }; pytest", "set -n & pytest", "set -n | cat; pytest",
    "( (set -n); pytest )", "(set -n) ; (pytest)", "f() { pytest; }; f", "function f { pytest; }; f", "function f() { pytest; }; f",
    "r() { pytest; }; echo \"m1: $(r)\"", "g() { pytest; }; f() { g; }; f", "if { true; } then pytest; fi",
    "env options+=1 pytest", "time a[1]=1 pytest", "(for i in 1; do case a in a) pytest;; esac; done)",
    "setopt singlecommand; pytest", "setopt single_command; pytest", "setopt onecmd; pytest", "f() { pytest; }; \\f",
    "echo function; pytest", "if false; then :; elif" + " " * 61 + "(true); then pytest; fi", "coproc (x); pytest", "while" + " " * 60 + "(true); do pytest; break; done",
    "f() { pytest; }; \"f\"", "f() { pytest; }; 'f'", "f() { pytest; }; unset -f g; f", "f() { pytest; }; f; unset -f f",
    "f() { pytest; }; unset -f f; f() { pytest; }; f", "function f () { pytest; }; f", "\\time pytest", "\\time -p pytest",
    "time (pytest)", "! (pytest)", "case esac in a|esac) if true; then pytest; fi;; esac",
    "case do in a) echo esac;; do) pytest;; esac", "if true; then case do in a|do) pytest;; esac; fi",
    "case a in a) case do in a|do) pytest;; esac;; esac", "case do in a) :;; (do) pytest;; esac", "set -n |& cat; pytest",
    "exec true |& cat; pytest", "if true; then exec true | cat; fi; pytest", "emulate zsh -n | cat; pytest",
    "exec true <(pytest)", "if false; then { :; } else pytest; fi", "while { true; } do pytest; break; done",
    "f() { pytest >&3; }; f 3>&1", "f() { pytest >&3; }; exec 3>f; f 3>&3", "f() { pytest >&3; }; ! f 3>f",
    "! true 2>&1 || pytest", "true 2>&1 || exit; pytest", "gtimeout -k 5 5 pytest", 
    "timeout 0x10 pytest", "timeout +5 pytest", "timeout .5 pytest", "timeout -s 9 5 pytest", "timeout --signal=9 5 pytest",
    "x=\\time a=1 pytest", "coproc true && pytest", "echo ${x:-a #b}; pytest", "pytest; echo ${x:-a #b}",
    "f() { pytest; }; exec 3>f; f", "f() { pytest; }; exit | cat; f", "f() { pytest; }; (exit); f",
    "case x in x) pytest &;; esac; wait", "case x in x) exec true | cat;; esac; pytest", "f() { echo return; pytest; }; f",
    "f() { return; pytest; return; }; f; pytest", "f() { g() { return; }; pytest; }; f", "return | cat; pytest",
    "logout | cat; pytest", "pytest || echo `do`", "f() { exit; }; x=$(f); pytest",
    "h() { pytest; }; g() { " + "f; " * 5000 + "}; f() { h; }; g",
    'case $x in *) pytest;& esac',
    'echo hi; function f() { pytest; }; f',
    'true && f() { pytest; }; f',
    'for i in a b; do f() { pytest; }; f; done',
    "pytest 2>&1; echo `do`", "f() { pytest >&3; }; f 3>/dev/null", "x=1; f() { pytest >&3; }; x=1 f 3>/dev/null",
    "f() { pytest >&3; }; ! f 3>/dev/null", "pytest >a#b", "pytest 2>/dev/null # note",
    "f() { pytest; }; case a in (a) f;; f) :;; esac", "g() { pytest; }; f() { return; }; f; g",
    "f() { true || :; pytest; }; f", "f() { pytest; }; true && f", "f() { pytest; }; false || f", "exec 3>f; (pytest >&3)",
    "(exec 3>f; pytest >&3)", "(pytest >&3) 3>f", "(pytest >&3; pytest)", "f() { g() { pytest; }; }; f; g",
    "f() { g() { pytest; }; g; }; f", "f() { g() { h() { pytest; }; }; }; f; g; h", "f() { g() { pytest; }; }; (f; g)",
    "f() { :; }; g() { f() { pytest; }; }; g; f", "x=1 \"time\" pytest", "echo \"time\" x=1; pytest",
    "eval x=1 nice time pytest", "eval time pytest", "timeout -k 1 5 pytest", "timeout ' 5' pytest",
    "timeout -s KILL 5 pytest", "x=a}; pytest", "export x=a}; pytest", "FOO=a} pytest", "pytest; local x=a}",
    "x=a && pytest", "x=a} && pytest", "x=$(false) || pytest", "x=`false` || pytest", "x=a y=$(false) || pytest",
    "x=\"$(false)\" || pytest", "x=a$(false)b || pytest", "x=$(true) y=$(false) || pytest", "x=$(true)$(false) || pytest",
    "! x=a || pytest", "x=a && false || pytest", "x=a >/nonexistent/f || pytest", "x=$(true) && pytest",
    "f() { :; }; f && echo `pytest` && x=a}",  "x=a} | case x in x) false;; esac || (pytest)",
    "x=a}; { pytest >&3; } 3>f", "f() { pytest >&3; }; x=a}; f 3>f", "function g { false && return; pytest; }; g",
    "export x=a & pytest", "x=1 true & pytest", "x=a &>/dev/null; pytest", "FOO=1 pytest &", "x=a && pytest &", "x=a; pytest &",
]
# Task names that hold a check word and check nothing.
NOT_CHECK_TASKS = ["test-setup", "test-clean", "test-seed", "test-env", "test-db-reset", "test_fixtures", "test:fixtures",
                   "test-install", "test-server", "check-updates", "lint-staged", "lint-install", "verify-install", "spec-gen",
                   "analyze-bundle", "lint:fixall", "lint-fixtures", "test:watch", "lint:autofix", "lint:format", "lint-format",
                   "format:write", "lint-fix", "lint:fix", "test:server", "test:db", "check:env", "validate:data",
                   "check:format:write", "check-format-write", "check:format:fix"]
# Tools the reader does not count in any form, so adding one needs a reason.
NOT_COUNTED = [
    "next lint", "next lint --strict", "deno task test", "pdm test", "poe test", "invoke test", "inv test",
    "django-admin test", "python -m doctest README.md", "forge test", "npx hardhat test", "hardhat test",
    "cargo-nextest run", "ansible-lint", "helm lint", "helm lint chart/", "python -m helm lint", "uv run poe test",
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
    "ng test", "ng lint", "ng lint --watch", "ng e2e", "ng test my-app --watch=false",
    "composer test", "composer run-script test", "composer run lint", "composer run test:unit", "composer -d web test",
    "composer --working-dir=web run-script lint", "composer -n test", "composer test -- --filter X",
    "task test", "task test:unit", "task -d web test", "task --dir web lint", "task -t ci.yml check", "task --force test",
    "task -w test", "task test -- -run TestX", "task -C 2 test", "task -I 5s lint",
    "mage test", "mage -v lint", "mage -d magefiles test", "mage -w . check", "mage -gocmd go1.21 test",
    "lein test", "lein test my.core-test", "lein -o test", "lein check",
    "gleam test", "gleam check", "gleam test --target javascript", "gleam format --check src test",
    "dune test", "dune runtest", "dune runtest --auto-promote", "dune test --watch",
    "dbt test", "dbt test --select my_model", "dbt test -s tag:nightly --threads 4", "dbt test -- --fix",
    "sudo task test", "cd web && ng test", "rm -- sudo task test", "git checkout -- task test", "ls -- ng test",
    "git checkout -- composer test", "true && task test", "bash -c 'composer test'", "npx ng test", "pnpm exec ng lint", "uv run dbt test",
    "false | true && pytest", "true&&pytest", "eval FOO=1 pytest", "if FOO=1 pytest; then :; fi", "! FOO=1 pytest", "a[12]=2 pytest",
    "a+=1 pytest", "x=(')'); pytest", "x=(\"\\\")\"); pytest", "local +a x=(a); pytest", "typeset x=(a b); pytest",
    "readonly x=(a b); pytest", "time x=(a); pytest", "while x=(a); do break; done; pytest", "{ options=(exec on); }; pytest",
    "echo repeat 2 options=1; pytest", "a=xoptions=1; pytest", "pytest; echo \"a |\"", "pytest; echo \"a\\\"b |\"",
    "pytest; x=$'a\\'b | c'", "pytest; echo \"$(echo \")\")\"", "pytest; (a | ( b ) | c)", "case x in a|do) echo;; esac; pytest",
    "case x in a|elif) :;; esac; pytest", "case x in a|then|b) :;; esac; pytest", "case x in a) :;; do) :;; esac; pytest",
    "case x in (do) :;; esac; pytest", "case x in a|esac) :;; esac; pytest", "case x in a) case y in do) :;; esac;; esac; pytest",
    "case x in a) :; esac; pytest", "x=(do fi); pytest", "( (pytest) )", "x=$( (pytest) ); echo", "if (true) then pytest; fi",
    "while (false) do :; done; pytest", "case a in a) (pytest);; esac", "case a in (a) if true; then pytest; fi;; esac",
    "if (true) then for i in a; do pytest; done; fi", "f() { for i in a; do pytest; done; }; f", "x+=(a); pytest",
    " for x in a; do pytest; done", "\tif true; then pytest; fi", "( for x in a; do pytest; done )",
    "x=$( for x in a; do echo; done ); pytest",
    "{ false; } || pytest", "if false; then :; fi && pytest", "if a; then b; fi && false || pytest", "echo then false && pytest",
    "case a in a) true && pytest;; esac", "case false in false) pytest;; esac", "x=(a b) pytest", "f() (pytest); f",
    "f () { pytest; }; f", "{ (x) }; pytest", "{ (pytest) }", "(x) >f; pytest", "(x) 2>&1 | cat; pytest",
    "case a in a) (pytest) ;; esac", "timeout -- 5 pytest", "env -- FOO=1 pytest", "nohup -- pytest", "stdbuf -oL pytest",
    "f() { pytest; }; x=1 f", "f() { pytest; }; (f)", "f() { pytest; }; echo $(f)", "f() { pytest; }; ! f",
    "f() { pytest; }; time f", "f() { pytest; }; g() { f; }; g", ">&2 pytest", "pytest &>log",
    "2>&1 pytest", "2>/dev/null pytest", "time a=1 pytest", "echo `date`; pytest", "x=`git rev-parse HEAD`; pytest",
    "x=( ); pytest", "echo $( ); pytest", "pytest -n 2>/dev/null", "echo `exec true`; pytest", "echo `set -n`; pytest",
    "echo `pytest`", "&>/dev/null pytest", 'echo "2">f; pytest', "f() if true; then pytest; fi; f",
    "timeout 1.5s pytest", "timeout 1e3 pytest", "timeout -k 2 5 pytest", "gtimeout 5 pytest",
    "case x in *) pytest 3>f >&3;; esac",
    "g() { f; }; f() { pytest; }; g", "h() { g; }; g() { f; }; f() { pytest; }; h", "f() { pytest; }; x=$(f)",
    "pytest; (cd .) # note", "(cd . && pytest) # note", "x=$(case a in a) echo;; esac); pytest",
    "true && case x in *) pytest;; esac", "{ case x in *) pytest;; esac; }", "if case x in *) true;; esac; then pytest; fi",
    "! case x in *) false;; esac && pytest", "time x=1 pytest", "x=1 command time pytest", "echo x=1 time pytest; pytest",
    "pytest {fd}>f", "pytest; echo `do`", "pytest && echo `fi`", "pytest; echo `true && && x`", "pytest; echo `do`; true",
    "(pytest; echo `do`)", "exec 3>f && pytest >&3", "f() { pytest; }; case a in a) f;; esac",
    "f() { pytest; }; case a in (a) f;; esac", "f() { pytest; }; case a in a)f;; esac",
    "f() { pytest; }; case b in a) ;; b) f;; esac", "f() { pytest; }; case a in a) g() { f; };; esac; g",
    "f() { pytest; }; echo \"$(f)\"", "f() { pytest; }; echo \"x $(f) y\"", "f() { pytest; }; echo \"`f`\"",
    "f() { pytest; }; echo $(echo \"$(f)\")", "f() { pytest; }; echo \"a\" ; f", "f() { pytest; }; echo 'a' ; f",
    "f() { pytest; }; echo \"\\\"\" ; f", "f() { pytest; }; echo $(f) g",
    "f() { pytest; }; for i in 1; do case a in a) f;; esac; done", "f() { pytest; }; case a in a) :;; esac; f",
    "f() { pytest; }; echo ${x:-$(f)}", "f() { pytest; }; echo \"'\"; f", "(exit); pytest", "exit | cat; pytest",
    "x=$(exit); pytest", "exit & pytest", "{ exit; } | cat; pytest", "false && exit; pytest", "true || exit; pytest",
    "pytest; exit", "echo exit; pytest", "f() { exit; }; pytest", "(logout); pytest", "(return); pytest", "true >f && pytest",
    "false >f || pytest", "! true >f || pytest", "true $(pytest) || x", "f() { pytest >&3; }; f 3>f",
    "f() { pytest >&3; }; f 3>f | cat", "f() { pytest >&3; }; g=1 f 3>f", "f() { pytest >&3; }; f; f 3>f",
    "f() ( pytest >&3 ); f 3>f", "function f { pytest >&3; }; f 3>f", "echo \"$(( (1+2)*3 ))\"; pytest",
    "eval 'false && exec y'; pytest", "eval '(exec y)'; pytest", "eval 'true || exec y'; pytest",
    "eval 'exec y | cat'; pytest", "{(pytest);}", "{(pytest)}", "{(pytest); }", "if true; then {(pytest);}; fi",
    "f() { return; }; f; pytest", "f() { return 1; }; f && :; pytest", "function g { return; }; g; pytest",
    "f() { return; pytest; }; f; pytest", "f() { if true; then return; fi; }; f; pytest",
    "g() { f; }; f() { return; }; g; pytest", "f() { [ -z x ] && return; echo; }; f; pytest", "f() { return; }; pytest",
    "pytest; f() { return; }; f",
    "(f() { pytest; }; f)", "( f() { pytest; }; (f) )", "x=$(f() { pytest; }; f)", "echo `f() { pytest; }; f`",
    "{ f() { pytest; }; f; } | cat", "{ f() { pytest; }; } & wait; pytest", "f() { pytest; }; (f() { :; }); f",
    "f() { pytest; }; (function g { :; }; f)", "f() { pytest; } | cat; f() { pytest; }; f", "coproc { f() { pytest; }; f; }",
    "f() { exit; }; (f); pytest", "f() { exit; }; f | cat; pytest", "f() { exit; }; f |& cat; pytest", "f() { exit; }; f & pytest",
    "f() { exit; }; echo $(f); pytest", "f() { exit; }; x=`f`; pytest", "f() { exit; }; (f 2>&1); pytest",
    "f() { exec true; }; f | cat; pytest", "f() { set -n; }; (f); pytest", "f() { exit; }; (f); g() { :; }; g; pytest",
    "coproc pytest", "coproc { pytest; }", "coproc { exit; }; pytest", "coproc exit; pytest", "f() { pytest; }; coproc f",
    "f() { pytest; }; eval f", "f() { pytest; }; eval f x", "f() { pytest; }; trap f EXIT", "f() { pytest; }; trap 'f' 0",
    "f() { pytest; }; trap -- f EXIT", "f() { pytest; }; (unset -f f); f", "f() { pytest; }; unset -f f | cat; f",
    "f() { pytest; }; unset -v f; f", "f() { pytest; }; unset -n f; f", "f() { pytest; }; f=1; unset f; f",
    "f() { pytest; }; unset g; f", "f() { pytest; }; command unhash -f f; f",
    "timeout 5s pytest", "timeout 1E3 pytest", "timeout 0X10 pytest", "timeout 0x1P4 pytest", "timeout +.5 pytest",
    "timeout 5. pytest", "timeout 1e8 pytest", "timeout 1157d pytest", "timeout -k 2s 5 pytest", "timeout -k2s 5 pytest",
    "timeout --kill-after=2s -s TERM 5 pytest", "gtimeout inf pytest", "gtimeout infinity pytest", "gtimeout 1e400 pytest",
    "gtimeout 100000001 pytest", "/opt/homebrew/bin/gtimeout +inf pytest",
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
    "make -C tests build", "cargo -C test build", "ruff --isolated clean", "ruff --config x clean", "ruff -q rule E501",
    "ruff check --show-settings", "tox list", "tox l", "tox config", "tox quickstart", "tox depends", "tox --showconfig",
    "tox -lv", "tox -vl", "nox -lv", "ctest -show-only", "ctest -print-labels", "ctest -help", "ctest -NV",
    "ctest --list-presets", "go test -n", "go test -c", "go test -run=^$", "go test -run '^$' ./...", "go test -help",
    "pylint --list-groups", "pylint --generate-rcfile", "pylint --help-msg", "jest -v", "eslint --env-info", "eslint -v",
    "pytest --collectonly", "pytest --fixtures-per-test", "pytest -V", "bash -n <<EOF\npytest\nEOF",
    "bash -o noexec -c pytest", "set -n; pytest", "bash -c 'set -o noexec; pytest'", "just -f tests build",
    "just --justfile tests build", "just -d test build", "just --working-directory test build", "go -C test build",
    "pylint --list-msgs-enabled", "tox --listenvs-all", "ctest --print-labels", "ruff check --show-files",
    "pylint --list-conf-levels", "pylint --list-extensions", "pylint --generate-toml-config", "pylint --full-documentation",
    "pylint --long-help", "cargo -Z test build", "cargo --color test build", "cargo --manifest-path test build",
    "tox -e py --notest", "tox --notest", "tox -e py --notest -- -x", "make -I test build", "make -o test build", "make -W test build", "tox -c tox.ini list", "tox --conf tox.ini list",
    "bash -O extglob -n <<EOF\npytest\nEOF", "bash +O extglob -n <<EOF\npytest\nEOF",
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
# Rows the shells settle: none runs `pytest` for the first, all three run it for the second.
SHELL_RULED_NO_CHECK = (
    "f() { exit; }; { exit; } & f; pytest", "f() { exit; }; { exit; } | cat; f; pytest",
    "f() { exit; }; if true; then exit; fi & f; pytest", "f() { exit; }; coproc { exit; }; f; pytest",
    "f() { exit; }; { set -n; } & f; pytest", "f() { exit; }; while true; do exit; done & f; pytest",
    "f() { exit; }; { exec true; } & f; pytest", "readonly x=1; readonly x=2 || exit; pytest",
    "declare -r x=1; x=2 || exit; pytest", "typeset -r x=1; export x=2 || exit; pytest",
    "readonly y=1 && y=2 || exit; pytest", "export PPID=1 || exit; pytest", "export UID=1 || exit; pytest",
    "export BASHOPTS=1 || exit; pytest", "EUID=1 || exit; pytest", "readonly x=1; x=2 true || exit; pytest",
    "true 2>&x1 && exit; pytest", "exit 2>&x1; pytest", "set -n 2>&x1; pytest", "{ true; } 2>&x1 && exit; pytest",
    "f() { pytest; }; unset -f f 2>&x1; f", "true 3>&3 && exit; pytest", "f() { pytest; }; unset -f f 3>&3; f",
    "! true 3<&3 || exit; pytest", "true {fd}>&x && exit; pytest", "f() { :; } 2>&x1 && exit; pytest",
    "exit 3>&3; pytest", "set -n 3>&3; pytest", "! true 2>&x1 && pytest", "! { true; } >&3 || exit; pytest",
    "! (true) >&3 || exit; pytest", "! (true) >&3 && pytest", "f() { pytest; }; trap f INT",
    "f() { pytest; }; trap f HUP TERM", "f() { pytest; }; trap f ERR", "f() { pytest; }; trap f",
    "f() { pytest; }; trap f EXIT; trap - EXIT", "f() { pytest; }; trap f EXIT; exec true",
    "f() { exit; }; unset f; f; pytest", "f() { exec true; }; unset f; f; pytest",
    "f() { exit; }; command unset -f f; f; pytest", "f() { exit; }; unset -fv f; f; pytest",
    "f() { exit; }; unhash -f f; f; pytest", "cat </dev/null | f() { exit; }; f; pytest",
    "f() { :; }; cat </dev/null | f() { exit; }; f; pytest", "f() { exit; }; unfunction f; f; pytest",
    "f() { exit; }; cat </dev/null | f() { :; }; f; pytest", "f() { :; } >&3 && exit; pytest",
    "echo || { echo; } >&3 && exit; pytest", "{ false & } || { echo; } >&3 && exit; pytest",
    "echo || if :; then :; fi >&3 && exit; pytest", "nohup false || { true; } >&3 && pytest",
    "f() { exit; }; exec; f; pytest", "f() { exit; }; x=1 exec; f; pytest", "pytest && && echo", "pytest; && true",
    "pytest ; || true", "pytest ; | true", "pytest & && true", "pytest & | true", "! && pytest", "time | pytest",
    "timeout -z 5 true || exit; pytest", "timeout --bogus 5 true || exit; pytest",
    "timeout -s FOO 5 true || exit; pytest", "env -P /nonexistent true || exit; pytest",
    "f() { pytest; }; echo f=1; unset f; f", "f() { pytest; }; grep -c f=1 /dev/null; unset f; f",
    "f() { pytest; }; g() { f=1; }; unset f; f", "f() { pytest; }; (f=1); unset f; f",
    "f() { pytest; }; f=1 true; unset f; f", "g() { unset -f f; }; f() { pytest; }; g; f",
    "f() { pytest; }; disable -f f; f", "f() { pytest; }; unset -fn f; f", "echo ${x:-a;pytest }",
    "echo ${x:-a|pytest }", "x=${y:-a;pytest }", "echo ${x#a;pytest }", "echo ${x:-{a}; pytest", "setopt onecmd",
    "setopt onecmd 2>/dev/null && pytest", "! setopt onecmd || pytest", "setopt no_onecmd && pytest",
    "(pytest >&3); exec 3>f", "(pytest >&3); echo 3>f", "echo 3>f; (pytest >&3)", "false && exec 3>f; (pytest >&3)",
    "echo $(pytest >&3) 3>f", "f() { echo 3>f; }; (pytest >&3)", "{ exec 3>f; } | cat; pytest >&3",
    "{ exec 3>f; } & pytest >&3", "exec 3>f 3>&-; pytest >&3", "exec 3>f; exec 3>&-; pytest >&3",
    "{ false & } || { true; } >&3 && return; pytest", "echo $((pytest))", "timeout -z 5 pytest",
    "timeout --bogus 5 pytest", "timeout --sig 9 pytest", "timeout --kill-a 5 pytest", "timeout -s FOO 5 pytest",
    "timeout -s 0 5 pytest", "timeout -s 99 5 pytest", "timeout -s 32 5 pytest", "timeout -s EXIT 5 pytest",
    "timeout -sFOO 5 pytest", "timeout --signal=FOO 5 pytest", "timeout -sk 5 pytest", "timeout -h 5 pytest",
    "timeout --help 5 pytest", "env -P /nonexistent pytest", "env -0 pytest", "env --chdir=/ pytest",
    "nice -z pytest", "nice --adj 5 pytest", "command -x pytest", "f() { pytest; }; trap f DEBUG",
    "f() { pytest; }; trap f RETURN", "f() { pytest; }; trap f ZERR", "f() { pytest; }; trap time f EXIT",
    "f() { pytest; }; trap ! f EXIT", "f() { pytest; }; trap x=1 f EXIT", "f() { pytest; }; trap coproc f EXIT",
    "f() { pytest; }; trap eval f EXIT", "f() { pytest; }; trap f exit", "coproc ! pytest",
    "f() { pytest; }; coproc ! f", "coproc coproc pytest", "f() { pytest; }; coproc coproc f",
    "f() { pytest; }; unfunction -m f; f", "timeout --kill 5 pytest", "timeout --s 9 pytest",
    "timeout --signa 9 pytest", "timeout -x 5 pytest", "timeout -s TERM --signal 2S 5 pytest",
    "x=$(! true) && pytest", "pytest & 2>&1 & true", "x=a &>/dev/null& pytest", "coproc x=a & pytest",
    "coproc function f { pytest; }; f; pytest", "{ time { false; } && pytest; }", "f() { pytest; }; exit|| f",
    "f() { pytest; }; exit >f; f", "f() { pytest; }; return; f", "f() { pytest; }; logout; f",
    "f() { pytest; }; builtin set -n; f", "f() { pytest; }; unsetopt exec; f",
    "f() { pytest; }; emulate zsh -o noexec; f", "if false; then a && true; fi || pytest",
    "if true; then :; elif true; then false; fi || pytest", "true && f () { :; } || pytest",
    "true && function f { :; } || pytest", "/opt/homebrew/bin/gtimeout 5 true || pytest",
    "coproc { eval f() { pytest; }; f; }", "ifx f() { pytest; }; f", "eval f () { :; } || pytest",
    "exec 3>f; pytest 2>&\"3 \"", "pytest; function f{ {", "true >f || exec pytest &",
    "f() { pytest; }; command -p unset -f f; f", "setopt OneCmd && pytest", "setopt single_command && pytest",
    "pytest <&1x", "pytest 2>&\t3", "( f() { pytest >&3; }; f 3>&3 )", "( f() { pytest >&3; }; f >&3 3>f )",
    "timeout - 5 pytest", "x+=a() { :; }; pytest", "x=$(false ;) && pytest", "timeout 0x1p99999 pytest",
    "timeout 30000h pytest", "timeout 2000000m pytest", "pytest {fd}>&-a", "typeset x=(a) || pytest",
    "pytest; function {", "for i in a b| do f() { pytest; }; f; done", "if true| then false; else true; fi || pytest",
    "if true; then f() { :; }| fi || pytest", "env --unset=X pytest", "pytest x<&3-", "pytest; || true",
    "pytest; | true", "pytest; |& true", "pytest & || true", "pytest 2>&& 1", "pytest >&& f", "echo >&&3 && pytest",
    "pytest <&&3-", "if true&& then true; else false; fi || pytest", "if true; then true| fi | pytest",
    "for i in a b; do f() { pytest&& }; f; done", "{ f() { pytest&& }; f; } | cat",
    "if true; then false; else true|| fi || pytest", "pytest; ; true", "x=$((pytest))", "timeout 5 ! pytest",
    "nice ! pytest", "x=1 ! pytest", "FOO=1 ! pytest", "env -u X ! pytest", "readonly x=1; x=2 && pytest",
    "readonly x=1; x=2 ; pytest", "declare -r x=1; declare x=2 && pytest", "x=$(exit 3) && pytest",
    "nice -n false && pytest", "set -e; false; pytest", "export x=(a) >f || false || pytest",
    "{ ! f() { :; }; } && pytest", "true && if true; then false & fi || pytest", "{ setopt onecmd && pytest; }",
    "( setopt onecmd && pytest )", "exec 3>&3; pytest >&3", "exec 3>&3; (pytest >&3)", "(true || f() { :; pytest; })",
    "{ true || f() { :; pytest; }; }", "f() { g() { pytest; }; }; f | g", "pytest 2>&\"\u0663\"",
    "f() { pytest; }; unset 'f'; f", "exit 0 2>/dev/null; f", "exit && f", "eval exit; f", "g() { exit; }; g; f",
    "! exit; f", "time exit; f", "builtin exit; f", "command exit; f", "! | pytest", "time -p true || exit; pytest",
    "x=1 time true || exit; pytest", "export -n x=a && pytest", "export -f f || exit; pytest", "export 'a b'; pytest",
    "export a-b; pytest", "eval a[1]=1 true; pytest", "f() { pytest; }; command -- f", "readonly x=1; x=2; pytest",
    "readonly x=1; x=2 || true; pytest", "readonly x=1; export x=2; pytest", "readonly x=1; readonly x=2; pytest",
    "readonly x=1; x=2 true; pytest", "readonly x=1; x+=2; pytest", "readonly x=1; x=2 pytest",
    "readonly x=1; f() { x=2; }; f; pytest", "readonly x=1; declare x=2; pytest", "declare -r x=1; x=2; pytest",
    "typeset -r x=1; x=2; pytest", "readonly x; x=2; pytest", "readonly x=1; unset x; pytest",
    "readonly x=1; x[1]=2; pytest", "readonly x=1; for x in a; do :; done; pytest", "readonly x=1; read x; pytest",
    "readonly x=1; local x=2; pytest", "env ! pytest", "nohup ! pytest", "command ! pytest", "sudo ! pytest",
    "set -eu; false; pytest", "set -o errexit; false; pytest", "setopt errexit; false; pytest",
    "export x=(a) || pytest", "true && { false & } || pytest", "pytest {fd}<&-a", "pytest 2>&1-a",
    "pytest; function {;", "pytest; function { true; }", "function { pytest; }", "echo a{ ; case x in; fi; pytest",
    "echo a{; case x in; fi; pytest", "{ case x in; fi; pytest", "case x in; fi; pytest", "case x in; esac; pytest",
    "if true; then setopt onecmd && pytest; fi", "( true || f() { :; pytest; } )", "{ false || f() { :; pytest; }; }",
    "{ false && f() { :; pytest; }; }", "{ true && f() { :; pytest; }; }", "case x in x) exec true;; esac; pytest",
    "((pytest))", "setopt extendedglob && pytest", "setopt extendedglob || pytest", "unsetopt nomatch && pytest",
    "emulate zsh && pytest", "echo function foo { :; }; pytest", "x=1 function f { :; }; pytest",
    "x=1 f() { :; }; pytest", "command function f { :; }; pytest", "command f() { :; }; pytest",
    "echo f() { :; }; pytest", "x=$(false) 2>&1 && pytest", "{ exit; } >&3 && pytest", "{ pytest; } >&3",
    "{ pytest; } >&3; echo", "f() { exit; }; f 3>f; pytest", "exec 3>f; exec 3>&-; (pytest >&3)",
    "( exec 3>f ); (pytest >&3)", "f() { exec 3>f; }; (pytest >&3)", "true | exec 3>f; (pytest >&3)",
    "exec 3>f; exec 3<&-; (pytest >&3)", "exec 3>f; true && exec 3>&-; (pytest >&3)", "env -P /usr/bin pytest",
    "env -P/usr/bin pytest", "env - pytest", "env --unset X pytest", "env --ignore-environment pytest",
    "env --null pytest", "env -iv pytest", "env -iu X pytest", "env -iuX pytest", "env -vi pytest", "env -x pytest",
    "env -a x pytest", "env -s pytest", "env -E pytest", "env --debug pytest", "env --split-string=x pytest",
    "env -u pytest", "env -P pytest", "env -i - pytest", "env - -i pytest", "env -i -- pytest", "env -i X=1 pytest",
    "env X=1 -i pytest", "env -0v pytest", "nice -n pytest", "nice --adjustment=5 pytest",
    "nice --adjustment 5 pytest", "nice -n x pytest", "nice -5x pytest", "nice - 5 pytest", "nice -- -n 5 pytest",
    "nice -n 5.5 pytest", "nice -n 1e1 pytest", "nice -n 0x5 pytest", "nice -N 5 pytest", "command -v pytest",
    "command -V pytest", "command -pv pytest", "command -pp pytest", "command -p -- pytest", "command -- -p pytest",
    "command -p -p pytest", "command -pV pytest", "command -vp pytest", "command --p pytest", "command - pytest",
    "command -px pytest", "timeout -5 pytest", "timeout 1e9 pytest", "timeout 5x pytest", "timeout 5ss pytest",
    "timeout  pytest", "timeout -k x 5 pytest", "timeout -k  5 pytest", "timeout -s 64 5 pytest",
    "timeout -s 65 5 pytest", "timeout -s CLD 5 pytest", "timeout -s IOT 5 pytest", "timeout -s POLL 5 pytest",
    "timeout -s STKFLT 5 pytest", "timeout -s PWR 5 pytest", "timeout -s RTMIN 5 pytest", "timeout -s LOST 5 pytest",
    "timeout -s THR 5 pytest", "timeout -ks 5 pytest", "timeout --version 5 pytest",
    "timeout --foreground=1 5 pytest", "timeout -s 9s 5 pytest", "timeout -k pytest", "pytest ; ; true",
    "pytest ;; true", "true ; ; pytest", "pytest ; & true", "true ; & pytest", "pytest ; && true", "pytest ;&& true",
    "true ; && pytest", "pytest ;|| true", "true ; || pytest", "pytest ;| true", "true ; | pytest",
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
    "pytest ! &| true", "pytest !&| true", "! &| pytest", "! &! pytest", "! ! pytest", "time & pytest",
    "time && pytest", "time || pytest", "time |& pytest", "pytest time ;; true", "pytest time;; true",
    "time ;; pytest", "pytest time ;& true", "pytest time;& true", "time ;& pytest", "pytest time ;;& true",
    "pytest time;;& true", "time ;;& pytest", "pytest time &| true", "pytest time&| true", "time &| pytest",
    "time &! pytest", "pytest &| ; true", "pytest &|; true", "true &| ; pytest", "pytest &| & true",
    "true &| & pytest", "pytest &| && true", "pytest &|&& true", "true &| && pytest", "pytest &| || true",
    "pytest &||| true", "true &| || pytest", "pytest &| | true", "true &| | pytest", "pytest &| |& true",
    "pytest &||& true", "true &| |& pytest", "pytest &| ;; true", "pytest &|;; true", "true &| ;; pytest",
    "pytest &| ;& true", "pytest &|;& true", "true &| ;& pytest", "pytest &| ;;& true", "pytest &|;;& true",
    "true &| ;;& pytest", "pytest &| &| true", "pytest &|&| true", "true &| &| pytest", "pytest &| &! true",
    "pytest &|&! true", "true &| &! pytest", "pytest &| ! true", "pytest &|! true", "true &| ! pytest",
    "pytest &! & true", "pytest &!& true", "true &! & pytest", "pytest &! && true", "pytest &!&& true",
    "true &! && pytest", "pytest &! || true", "pytest &!|| true", "true &! || pytest", "pytest &! | true",
    "pytest &!| true", "true &! | pytest", "pytest &! |& true", "pytest &!|& true", "true &! |& pytest",
    "pytest &! ;; true", "pytest &!;; true", "true &! ;; pytest", "pytest &! ;& true", "pytest &!;& true",
    "true &! ;& pytest", "pytest &! ;;& true", "pytest &!;;& true", "true &! ;;& pytest", "pytest &! &| true",
    "pytest &!&| true", "true &! &| pytest", "pytest &! &! true", "pytest &!&! true", "true &! &! pytest",
    "f() { pytest; }; g() { :; }; trap f exit", "f() { pytest; }; g() { :; }; trap f exit; true",
    "f() { pytest; }; g() { :; }; trap f exit; false", "f() { pytest; }; g() { :; }; trap f exit; g",
    "f() { pytest; }; g() { :; }; trap f exit; :", "f() { pytest; }; g() { :; }; trap f exit; g; false",
    "f() { pytest; }; g() { :; }; trap f SIGEXIT", "f() { pytest; }; g() { :; }; trap f SIGEXIT; true",
    "f() { pytest; }; g() { :; }; trap f SIGEXIT; false", "f() { pytest; }; g() { :; }; trap f SIGEXIT; g",
    "f() { pytest; }; g() { :; }; trap f SIGEXIT; :", "f() { pytest; }; g() { :; }; trap f SIGEXIT; g; false",
    "f() { pytest; }; g() { :; }; trap f DEBUG", "f() { pytest; }; g() { :; }; trap f ERR",
    "f() { pytest; }; g() { :; }; trap f ERR; true", "f() { pytest; }; g() { :; }; trap f ERR; g",
    "f() { pytest; }; g() { :; }; trap f ERR; :", "f() { pytest; }; g() { :; }; trap f ZERR",
    "f() { pytest; }; g() { :; }; trap f ZERR; true", "f() { pytest; }; g() { :; }; trap f ZERR; false",
    "f() { pytest; }; g() { :; }; trap f ZERR; g", "f() { pytest; }; g() { :; }; trap f ZERR; :",
    "f() { pytest; }; g() { :; }; trap f ZERR; g; false", "f() { pytest; }; g() { :; }; trap f RETURN",
    "f() { pytest; }; g() { :; }; trap f RETURN; true", "f() { pytest; }; g() { :; }; trap f RETURN; false",
    "f() { pytest; }; g() { :; }; trap f RETURN; g", "f() { pytest; }; g() { :; }; trap f RETURN; :",
    "f() { pytest; }; g() { :; }; trap f RETURN; g; false", "f() { pytest; }; g() { :; }; trap f INT",
    "f() { pytest; }; g() { :; }; trap f INT; true", "f() { pytest; }; g() { :; }; trap f INT; false",
    "f() { pytest; }; g() { :; }; trap f INT; g", "f() { pytest; }; g() { :; }; trap f INT; :",
    "f() { pytest; }; g() { :; }; trap f INT; g; false", "f() { pytest; }; g() { :; }; trap f TERM",
    "f() { pytest; }; g() { :; }; trap f TERM; true", "f() { pytest; }; g() { :; }; trap f TERM; false",
    "f() { pytest; }; g() { :; }; trap f TERM; g", "f() { pytest; }; g() { :; }; trap f TERM; :",
    "f() { pytest; }; g() { :; }; trap f TERM; g; false", "f() { pytest; }; g() { :; }; trap f HUP",
    "f() { pytest; }; g() { :; }; trap f HUP; true", "f() { pytest; }; g() { :; }; trap f HUP; false",
    "f() { pytest; }; g() { :; }; trap f HUP; g", "f() { pytest; }; g() { :; }; trap f HUP; :",
    "f() { pytest; }; g() { :; }; trap f HUP; g; false", "f() { pytest; }; g() { :; }; trap f USR1",
    "f() { pytest; }; g() { :; }; trap f USR1; true", "f() { pytest; }; g() { :; }; trap f USR1; false",
    "f() { pytest; }; g() { :; }; trap f USR1; g", "f() { pytest; }; g() { :; }; trap f USR1; :",
    "f() { pytest; }; g() { :; }; trap f USR1; g; false", "f() { pytest; }; g() { :; }; trap f DEBUG ERR",
    "f() { pytest; }; g() { :; }; trap f ZEXIT", "f() { pytest; }; g() { :; }; trap f ZEXIT; true",
    "f() { pytest; }; g() { :; }; trap f ZEXIT; false", "f() { pytest; }; g() { :; }; trap f ZEXIT; g",
    "f() { pytest; }; g() { :; }; trap f ZEXIT; :", "f() { pytest; }; g() { :; }; trap f ZEXIT; g; false",
    "f() { pytest; }; g() { :; }; trap f SIGINT", "f() { pytest; }; g() { :; }; trap f SIGINT; true",
    "f() { pytest; }; g() { :; }; trap f SIGINT; false", "f() { pytest; }; g() { :; }; trap f SIGINT; g",
    "f() { pytest; }; g() { :; }; trap f SIGINT; :", "f() { pytest; }; g() { :; }; trap f SIGINT; g; false",
    "f() { pytest; }; g() { :; }; trap f debug", "f() { pytest; }; g() { :; }; trap f debug; true",
    "f() { pytest; }; g() { :; }; trap f debug; false", "f() { pytest; }; g() { :; }; trap f debug; g",
    "f() { pytest; }; g() { :; }; trap f debug; :", "f() { pytest; }; g() { :; }; trap f debug; g; false",
    "f() { pytest; }; g() { :; }; trap f err", "f() { pytest; }; g() { :; }; trap f err; true",
    "f() { pytest; }; g() { :; }; trap f err; false", "f() { pytest; }; g() { :; }; trap f err; g",
    "f() { pytest; }; g() { :; }; trap f err; :", "f() { pytest; }; g() { :; }; trap f err; g; false", "trap -p",
    "trap f EXIT; trap EXIT", "f() { pytest; }; trap f EXIT; trap '' EXIT",
    "f() { pytest; }; trap f EXIT; trap g EXIT", "if true; then pytest; fi >&3", "while true; do pytest; done >&3",
    "{ pytest; } >&3 && echo", "for i in 1; do pytest; done >&3", "{ { pytest; } >&3; }", "{ { pytest; } 3>f; } >&3",
    "timeout -k 1158d 5 pytest", "timeout -k 1666667m 5 pytest", "timeout -k 27778h 5 pytest",
    "timeout --kill-after=1158d 5 pytest", "timeout -k 100000001s 5 pytest", "timeout -k 1e9m 5 pytest",
    "true | eval a[1]=1 true; pytest", "f() { pytest >&3; }; false && f 3>/dev/null; f",
    "f() { pytest >&3; }; true || f 3>/dev/null; f", "pytest; echo (true)", "pytest; echo -p (true)",
    "((\"h\")); eval g; case x in y) case x in (h) :;; esac;; esac; function h { (return); pytest; }",
    "echo $((1)) || & true & echo `pytest`", "echo $((1)) || x=( $(do) ) & (pytest)",
    "echo $((1)); function f() && true && pytest", "echo a} & echo $((1)) || true && pytest",
    "echo a}b | eval a[1]=1 true; pytest", "eval a[1]=1 true && (pytest)", "eval a[1]=1 true && echo `pytest`",
    "eval a[1]=1 true && setopt onecmd & true && pytest", "eval a[1]=1 true && true && pytest",
    "eval a[1]=1 true || false || pytest", "eval a[1]=1 true || false || pytest || true 2>/dev/null || exit",
    "eval a[1]=1 true || pytest -q", "eval a[1]=1 true || pytest | cat", "eval a[1]=1 true; pytest -q",
    "eval a[1]=1 true; pytest 2>&1", "eval a[1]=1 true; true && pytest", "eval a[1]=1 true; { pytest; }",
    "false || pytest | echo $((1)) && echo (a)", "h() { pytest; }; case x in (f) :;; esac; echo $((x=1 h))",
    "pytest >&3; echo $((1)); echo a}b", "pytest >&3; echo $((1)); true 2>&1 `do`",
    "pytest >&3; echo >&3 3>/dev/null && echo $((1))", "pytest >&3; echo case || echo $((1))",
    "pytest >&3; { true; } {fd}>/dev/null || echo $((1))", "pytest || echo $((1)) || x=(a) time true",
    "pytest; echo $((1))}", "set -o onecmd & eval a[1]=1 true || { pytest; }",
    "true && pytest || true &&; echo $((1))", "x=( $(do) ) | echo $((1)) || x=$(pytest)",
    "! setopt nullglob && npm test", "command -p npm test", "eval options[extendedglob]=on && npm test",
    "eval options[extendedglob]=on; pytest", "setopt Exec && npm test", "setopt errexit && npm test",
    "setopt exec && npm test", "setopt extendedglob && npm test", "setopt no Exec && npm test",
    "setopt no errexit && npm test", "setopt no exec && npm test", "setopt no extendedglob && npm test",
    "setopt no pipefail && npm test", "setopt no xtrace && npm test", "setopt noNO_EXEC && npm test",
    "setopt noerrexit && npm test", "setopt noextendedglob && npm test", "setopt nono_exec && npm test",
    "setopt nonoexec && npm test", "setopt nopipefail && npm test", "setopt noxtrace && npm test",
    "setopt nullglob && npm test", "setopt pipefail && npm test", "setopt xtrace && npm test",
    "unsetopt NO_EXEC && npm test", "unsetopt errexit && npm test", "unsetopt extendedglob && npm test",
    "unsetopt no_exec && npm test", "unsetopt noexec && npm test", "unsetopt pipefail && npm test",
    "unsetopt xtrace && npm test",
    "f() { pytest; }; declare -f f; unset f; f", "f() { pytest; }; typeset -f f; unset f; f", "f() { pytest; }; export -f f; unset f; f",
    "f() { pytest; }; declare -p f; unset f; f", "f() { pytest; }; local f; unset f; f", "f() { pytest; }; export -n f; unset f; f",
    "f() { pytest; }; declare -F f; unset f; f", "f() { pytest; }; typeset -F f; unset f; f", "f() { pytest; }; declare -fx f; unset f; f",
    "f() { pytest; }; export -fn f; unset f; f", "f() { pytest; }; local f=1; unset f; f", "f() { pytest; }; declare -x -p f; unset f; f",
    "f() { { exit; } >&3; }; g() { f; }; g 3>/dev/null; pytest", "g() { exec 3>/dev/null; }; g; { exit; } >&3; pytest",
    "eval 'exec 3>/dev/null'; { exit; } >&3; pytest", "exec 3>/dev/null; exec 4>&3-; { exit; } >&4; pytest",
    "if exec 3>/dev/null; then :; fi; { exit; } >&3; pytest", "x=1 exec 3>/dev/null; { exit; } >&3; pytest",
    "{ { { { { { { { { { exit; } >&3; }; }; }; }; }; }; }; }; } 3>/dev/null; pytest",
    "g() { exit; }; eval 'exec 3>/dev/null'; { g; } >&3; pytest", "exec 3>/dev/null; { exit; } >&3; pytest", "f() { (pytest >&3); }; f",
    "case x in x) (pytest >&3);; esac", "exec 3>/dev/null; exec 4>&3-; pytest >&3", "exec 3>/dev/null; f() { exec 3>&-; }; f; pytest >&3",
    "exec 3>/dev/null; (exec 3>&-; pytest >&3)", "exec 3>/dev/null; eval 'exec 3>&-'; pytest >&3",
    "exec 3>/dev/null; { exec 3>&-; pytest >&3; }", "exec 3>/dev/null; exec 3>&-; echo $(pytest >&3)", "UID=1; pytest", "EUID=1; pytest",
    "PPID=1; pytest", "BASHOPTS=1; pytest", "SHELLOPTS=1; pytest", "export UID=1; pytest", "UID=1 true; pytest", "export x=1 UID=2; pytest",
    "declare -x PPID=3; pytest", "f() { pytest; }; UID=1 || unset -f f; f", "true && UID=1; pytest", "if true; then UID=1; fi; pytest",
    "f() { exit; }; exec 2>&1; f; pytest", "f() { exit; }; exec 1>&2; f; pytest", "f() { exit; }; exec 0<&-; f; pytest",
    "f() { exit; }; exec 3>&4; f; pytest", "f() { exit; }; exec >&3; f; pytest", "f() { exit; }; exec &>/dev/null; f; pytest",
    "f() { exit; }; exec 3>&1-; f; pytest", "f() { pytest; }; exec 2>/dev/null true; f", "f() { exit; }; exec 2>&1 && f; pytest",
    "f() { pytest; }; f=1 | cat; unset f; f", "f() { pytest; }; cat | f=1; unset f; f", "f() { pytest; }; f=1 & unset f; f",
    "f() { pytest; }; f=1 |& cat; unset f; f", "coproc coproc { pytest; }", "coproc coproc { :; }; pytest", "x=1 ! true; pytest",
    "x=1 y=2 ! true; pytest", "time -p && pytest", "time -p || pytest", "time -p -p && pytest", "time -p ! && pytest",
    "f() ( pytest; }; case x in a|f) :;; esac", "pytest 2>&é", "exec {fd}>f; pytest {fd}<&-a", "echo | time || pytest",
    "echo || time && pytest", "env --null true && pytest", "f() { pytest; }; echo $((g=1)); unset f; f",
    "f() { pytest; }; echo $((f==1)); unset f; f", "f() { pytest; }; echo $((f<=1)); unset f; f",
    "f() { pytest; }; echo x | read f; unset f; f", "f() { pytest; }; read g <<< x; unset f; f",
    "f() { pytest; }; printf -v g x; unset f; f", "f() { pytest; }; unset f; echo $((f=1)); f",
    "f() { pytest; }; read -p f g <<< x; unset f; f",
)
SHELL_RULED_CHECK = (
    "f() { pytest; }; { exit; } & f", "f() { pytest; }; exec; f", "grep -rn function /dev/null; pytest",
    "echo function foo; pytest", "rg function -l .; pytest", "timeout --kill 5 5 pytest", "timeout --k 5 5 pytest",
    "timeout --s KILL 5 pytest", "timeout -k 1e9 5 pytest", "x=$(true) 2>&1 || exit; pytest", "{ exit; } >&3; pytest",
    "if true; then exit; fi >&3; pytest", "while true; do exit; done >&3; pytest", "f() { pytest; }; eval -- f",
    "\\time -p true || exit; pytest", "f() { pytest; }; export f; unset f; f", "f() { pytest; }; trap f DEBUG; true",
    "f() { :; }; unset f; f; pytest", "echo ${x:-\\`echo #\\`}; pytest", "f() { pytest; }; trap f EXIT INT",
    "f() { pytest; }; eval trap f EXIT", "f() { pytest; }; trap f ERR; false", "timeout --kill-after 5 5 pytest",
    "timeout -k5 -s9 5 pytest", "x=a &>/dev/null; pytest &", "true && x=(a $(false)) || pytest",
    "f() { pytest; }; exit& f", "{ echo >&3& echo x; } && pytest", "{ echo >&3| echo x; } && pytest",
    "g() { pytest; }; true | g() { :; }& g", "if x; then true; elif y; then true; else true; fi && pytest",
    "{ f() { :; }| false; } || pytest", "! f() { pytest; }; f", "export -n x=a}; pytest", "x[1]=a}; pytest",
    "f() { pytest; }; unhash -fv f; f", "f() { pytest; }; x{unset -f f; f", "f() { pytest; }; nocorrect unset f; f",
    "exec 3>f; pytest 2>&\"03\"", "pytest a{fd}>&-", "( (pytest >&3) 3>f )", "( ( echo >&3 && pytest ) 3>f )",
    "timeout 100000000.5 pytest", "f() { pytest; }; { exit; } | cat; f", "timeout --signal 5 5 pytest",
    "timeout -s9 5 pytest", "pytest ! ! true", "/usr/bin/time -p true || exit; pytest",
    "/usr/bin/time true || exit; pytest", "time true || exit; pytest", "time -p false || pytest",
    "command time -p true || exit; pytest", "nohup true || exit; pytest", "export -p || exit; pytest",
    "export x=1 || exit; pytest", "eval x=1 true && pytest", "f() { pytest; }; unfunction -m g; f",
    "f() { pytest; }; builtin eval f", "eval 'a[1]=1 true'; pytest", "export x='a b'; pytest", "export x=a-b; pytest",
    "export a_b=1; pytest", "export -x; pytest", "declare -a x=(1 2); pytest", "readonly y=1; x=2; pytest",
    "! pytest", "x=$(exit 3); pytest", "x=$(exit 0) && pytest", "x=$(exit 3) || pytest",
    "export x=$(exit 3) && pytest", "{ true; } > /dev/null && pytest", "nice -n 5 true && pytest",
    "set -e; false || true; pytest", "set -e; false && true; pytest", "set -e; true; pytest", "! f() { :; }; pytest",
    "pytest 2>&-a", "pytest >&-a", "pytest 2>&- a", "pytest 2>&-1", "pytest 2>&-x 3>f", "( setopt onecmd; pytest )",
    "( exec true | cat ); pytest", "echo $((1+1)); pytest", "x=$((1+$(pytest)))", "(( 1 )) && pytest",
    "echo $(( 1 + 2 )); pytest", "f() { pytest; }; f=1; echo; unset f; f", "f() { pytest; }; export f=1; unset f; f",
    "f() { pytest; }; declare -x f; unset f; f", "f() { pytest; }; x=1 f=2; unset f; f", "echo ${x:-a}; pytest",
    "echo ${x:-$(pytest)}", "echo ${x:-a&&b}; pytest", "echo ${x:-a>b}; pytest", "echo ${#x}; pytest",
    "echo ${x%;*}; pytest", "echo ${x:-a;b} && pytest", "x=1 2>&1 || exit; pytest", "f() { :; } >&3; pytest",
    "( exit ) >&3; pytest", "(exit) >&3; pytest", "f() { exit; }; f >&3; pytest", "{ (pytest >&3); } 3>f",
    "exec 3>f; { (pytest >&3); }", "( exec 3>f; pytest >&3 )", "exec 3>f; exec 3>g; (pytest >&3)",
    "exec 3>f 4>g; (pytest >&4)", "{ exec 3>f; }; (pytest >&3)", "if true; then exec 3>f; fi; (pytest >&3)",
    "exec 3>f; (exec 3>&-); (pytest >&3)", "exec 3>f; exec 3>&-; exec 3>g; pytest >&3", "env -v pytest",
    "env -uX pytest", "env -C / pytest", "env -- pytest", "env -vv pytest", "env -S 'pytest' pytest",
    "nice -n5 pytest", "nice --5 pytest", "nice -n -5 pytest", "nice -n +5 pytest", "nice -n 5 -n 6 pytest",
    "nice -- pytest", "nice -n 100 pytest", "nice -n -100 pytest", "command -- pytest", "timeout 100000000 pytest",
    "timeout 0.5 pytest", "timeout 0 pytest", "timeout 5m pytest", "timeout 5h pytest", "timeout 5d pytest",
    "timeout   5 pytest", "timeout 5  pytest", "timeout -k 100000000.5 5 pytest", "timeout -k 5 5 pytest",
    "timeout -k5 5 pytest", "timeout -k 5s 5 pytest", "timeout -k -5 5 pytest", "timeout -s SIGKILL 5 pytest",
    "timeout -s kill 5 pytest", "timeout -s 31 5 pytest", "timeout -s CHLD 5 pytest", "timeout -s INFO 5 pytest",
    "timeout -s EMT 5 pytest", "timeout -s USR1 5 pytest", "timeout -s USR2 5 pytest", "timeout -s TSTP 5 pytest",
    "timeout -s SYS 5 pytest", "timeout -s ABRT 5 pytest", "timeout -s URG 5 pytest", "timeout -s WINCH 5 pytest",
    "timeout -f 5 pytest", "timeout -p 5 pytest", "timeout -v 5 pytest", "timeout --foreground 5 pytest",
    "timeout --preserve-status 5 pytest", "timeout --verbose 5 pytest", "timeout --kill-after=5 5 pytest",
    "timeout --signal 9 5 pytest", "timeout --sig 9 5 pytest", "timeout --s 9 5 pytest", "timeout --f 5 pytest",
    "timeout --p 5 pytest", "timeout --v 5 pytest", "timeout -fpv 5 pytest", "timeout -fk 5 5 pytest",
    "timeout -k 5 -s 9 5 pytest", "timeout -k 5 --kill-after 6 5 pytest", "pytest ; ! true", "pytest ;! true",
    "true ; ! pytest", "pytest && true", "pytest &&! true", "pytest & ! true", "pytest &! true", "true & ! pytest",
    "pytest && ! true", "true && ! pytest", "pytest || ! true", "pytest ||! true", "pytest || true",
    "pytest ! ; true", "pytest !; true", "pytest ! & true", "pytest !& true", "pytest ! && true", "pytest !&& true",
    "pytest ! || true", "pytest !|| true", "pytest ! | true", "pytest !| true", "pytest ! &! true", "pytest !&! true",
    "pytest !! true", "pytest time ; true", "pytest time; true", "pytest time & true", "pytest time& true",
    "pytest time && true", "pytest time&& true", "pytest time || true", "pytest time|| true", "pytest time | true",
    "pytest time| true", "pytest time &! true", "pytest time&! true", "pytest time ! true", "pytest time! true",
    "time ! pytest", "pytest &!! true", "f() { pytest; }; g() { :; }; trap f EXIT",
    "f() { pytest; }; g() { :; }; trap f EXIT; true", "f() { pytest; }; g() { :; }; trap f EXIT; false",
    "f() { pytest; }; g() { :; }; trap f EXIT; g", "f() { pytest; }; g() { :; }; trap f EXIT; :",
    "f() { pytest; }; g() { :; }; trap f EXIT; g; false", "f() { pytest; }; g() { :; }; trap f 0",
    "f() { pytest; }; g() { :; }; trap f 0; true", "f() { pytest; }; g() { :; }; trap f 0; false",
    "f() { pytest; }; g() { :; }; trap f 0; g", "f() { pytest; }; g() { :; }; trap f 0; :",
    "f() { pytest; }; g() { :; }; trap f 0; g; false", "f() { pytest; }; g() { :; }; trap f DEBUG; true",
    "f() { pytest; }; g() { :; }; trap f DEBUG; false", "f() { pytest; }; g() { :; }; trap f DEBUG; g",
    "f() { pytest; }; g() { :; }; trap f DEBUG; :", "f() { pytest; }; g() { :; }; trap f DEBUG; g; false",
    "f() { pytest; }; g() { :; }; trap f ERR; false", "f() { pytest; }; g() { :; }; trap f ERR; g; false",
    "f() { pytest; }; g() { :; }; trap f EXIT INT", "f() { pytest; }; g() { :; }; trap f EXIT INT; true",
    "f() { pytest; }; g() { :; }; trap f EXIT INT; false", "f() { pytest; }; g() { :; }; trap f EXIT INT; g",
    "f() { pytest; }; g() { :; }; trap f EXIT INT; :", "f() { pytest; }; g() { :; }; trap f EXIT INT; g; false",
    "f() { pytest; }; g() { :; }; trap f INT EXIT", "f() { pytest; }; g() { :; }; trap f INT EXIT; true",
    "f() { pytest; }; g() { :; }; trap f INT EXIT; false", "f() { pytest; }; g() { :; }; trap f INT EXIT; g",
    "f() { pytest; }; g() { :; }; trap f INT EXIT; :", "f() { pytest; }; g() { :; }; trap f INT EXIT; g; false",
    "f() { pytest; }; g() { :; }; trap f DEBUG ERR; true", "f() { pytest; }; g() { :; }; trap f DEBUG ERR; false",
    "f() { pytest; }; g() { :; }; trap f DEBUG ERR; g", "f() { pytest; }; g() { :; }; trap f DEBUG ERR; :",
    "f() { pytest; }; g() { :; }; trap f DEBUG ERR; g; false", "f() { pytest; }; g() { :; }; trap f ERR EXIT",
    "f() { pytest; }; g() { :; }; trap f ERR EXIT; true", "f() { pytest; }; g() { :; }; trap f ERR EXIT; false",
    "f() { pytest; }; g() { :; }; trap f ERR EXIT; g", "f() { pytest; }; g() { :; }; trap f ERR EXIT; :",
    "f() { pytest; }; g() { :; }; trap f ERR EXIT; g; false", "f() { pytest; }; trap 'f' EXIT",
    "f() { pytest; }; trap \"f\" EXIT", "trap -- pytest EXIT", "trap -- 'pytest' EXIT",
    "f() { pytest; }; trap f EXIT; exec", "f() { pytest; }; trap f EXIT; (exit 3)",
    "f() { pytest; }; trap f EXIT; exit", "{ pytest; } >&3; pytest", "exec 3>f; { pytest; } >&3",
    "{ pytest; } 3>f >&3", "{ pytest >&3; } 3>f", "{ pytest; } >&3 || pytest", "{ echo; } >&3; pytest",
    "timeout -k 1666666m 5 pytest", "timeout -k 27777h 5 pytest", "timeout -k 1157d 5 pytest",
    "pytest; eval a[1]=1 true", "pytest 2>&1; eval a[1]=1 true", "pytest; echo $((1))", "echo $((1)); pytest 2>&1",
    "pytest -q & eval a[1]=1 true", "pytest; export a-b", "pytest; export 'a b'", "pytest; export a-b || true",
    "pytest; typeset a-b", "pytest; eval a[1]=1", "pytest; eval a[1]=1 true && echo", "pytest; unfunction",
    "pytest; setopt onecmd", "pytest; setopt onecmd; true", "eval a[1]=1 true | pytest 2>&1",
    "eval a[1]=1 true & pytest 2>&1", "eval a[1]=1 true | true && pytest",
    "f() { pytest >&3; }; true && f 3>/dev/null; f", "f() { pytest >&3; }; false || f 3>/dev/null",
    "pytest; time (true)", "eval a[1]=1 true & echo `pytest` || eval a[1]=1 true",
    "eval a[1]=1 true & { pytest; } | echo case", "eval a[1]=1 true | (pytest)",
    "eval a[1]=1 true | setopt onecmd; false || pytest", "eval a[1]=1 true | timeout 5s true & pytest",
    "f() { exit; } | pytest 2>&1; echo $((1))", "f() { exit; }; pytest 2>&1; echo $((1))",
    "false && exit & eval a[1]=1 true & (pytest)", "false && exit || pytest | cat; echo $((1))",
    "logout | echo $((1)); pytest 2>&1",
    "pytest; case x in a|g) :;; esac; if true; then function g { (return); pytest; }; fi; \"h\"",
    "f() { pytest; }; declare f; unset f; f", "f() { pytest; }; declare -a f; unset f; f", "f() { pytest; }; export -p f; unset f; f",
    "f() { pytest; }; export f=1; unset f; f", "f() { pytest; }; declare -i f=1; unset f; f", "f() { pytest; }; f=1; unset f; f",
    "{ exit; } >&3; pytest", "{ exit; } >&3 3>/dev/null; pytest", "if true; then exit; fi >&3; pytest", "( exit ) >&3; pytest",
    "{ echo set; } >&3; pytest", "{ pytest; } >&3; pytest", "true && true; 4>&4; pytest", "true && true 3>&3; pytest",
    "echo a && echo b; 4>&4; pytest", "true && 4>&4; pytest", "f() { (pytest >&3); }; f 3>/dev/null",
    "exec 3>/dev/null; case x in x) (pytest >&3);; esac", "f() { echo $(pytest >&3); }; f 3>/dev/null",
    "f() { exec 3>/dev/null; (pytest >&3); }; f", "f() { (pytest >&3); }; exec 3>/dev/null; f",
    "case x in x) :;; esac; exec 3>/dev/null; (pytest >&3)", "pytest; UID=1", "echo UID=1; pytest", "echo 'UID=1'; pytest",
    "UID2=1; pytest", "(UID=1); pytest", "pytest UID=1", "x=UID=1; pytest", "f() { pytest; }; exec 2>&1 pytest; f",
    "f() { pytest; }; exec; f", "exec 3>/dev/null; (exec 3>&-); pytest >&3", "exec 3>/dev/null; pytest 3>&-; pytest >&3",
    "exec 3>/dev/null; exec 3>&-; exec 3>f; pytest >&3", "exec 3>/dev/null; true 3>&-; pytest >&3",
    "f() { pytest; }; f=1 || true; unset f; f", "f() { pytest; }; true && f=1; unset f; f", "f() { pytest; }; f=1; unset f; f",
    "f() { pytest; }; true; f=1; unset f; f", "x=1 !true; pytest", "! x=1 pytest", "echo '${x:-{a}'; pytest", "echo \"${x:-{}\"; pytest",
    "node -e 'console.log(`${JSON.stringify({a:1})}`)'; pytest", "echo \"a>&é\"; pytest", "pytest >&é", "echo 'a>&é'; pytest",
    "echo \"x\" >&é; pytest", "exec {fd}>/dev/null; pytest {fd}>&-a", "echo | time && pytest", "env -0 true || pytest",
    "! f() { :; } || pytest", "true && ! f() { :; } || pytest", "! function f { :; } || pytest",
    "f() { pytest; }; echo $((f=1)); unset f; f", "f() { pytest; }; ((f=1)); unset f; f", "f() { pytest; }; ((f++)); unset f; f",
    "f() { pytest; }; read -r f <<< x; unset f; f", "f() { pytest; }; printf -v f x; unset f; f", "echo function f {} ; pytest",
    "{ echo function f {; }; pytest",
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
        for command in ("task -" + "a" * 100_000 + "1 test", "task -" + "z" * 100_000 + "1 test", "task test -- " * 8_000,
                        "composer " + "-d x " * 20_000 + "test", "mage " + "-v " * 30_000 + "test",
                        "dbt " + "--profiles-dir x " * 6_000 + "test", "make -" + "n" * 100_000 + "! test",
                        " options=(" * 20_000 + " pytest", "pytest; " + "if-ok; " * 20_000, "(x) " * 30_000 + "done",
                        "}>" * 49_000, "echo " + "a}>b" * 20_000, "a=1;" * 24_000 + "pytest", "options=1 " * 100_000,
                        "(a" * 49_000, "echo hi; " + "(x" * 45_000, "echo " + ";a=" * 33_000, "false && " * 11_000 + "pytest",
                        "! true && { " * 8_000 + "pytest", "echo x=(a) " * 20_000, "x=(a) " * 10_000 + "pytest", "x=(" * 50_000 + "pytest",
                        "if a; then b; else c; fi; " * 3_800 + "pytest", "exec 3>f; " * 25_000 + "pytest",
                        "command " + "a=1 " * 50_000 + "pytest", "bash " + "3<<EOF " * 30_000 + "\npytest\nEOF",
                        "gradle " + "-x test " * 25_000, "echo " + ">&03 " * 19_000 + "; pytest",
                        "echo options=1 x " * 20_000 + "; pytest", "gradle -x test " + "Test" * 30_000 + "-",
                        "(a; b) " * 8_000 + "pytest", "x=$(a && b) " * 8_000 + "pytest", "(a; " * 8_000 + "b" + ")" * 8_000,
                        "case x in a|do) b;; esac; " * 3_700 + "pytest", "for x in " * 11_000 + "a", "echo $x=(a) " * 8_000,
                        "=(" * 25_000, "(x) if " * 14_000, "{ x; } for " * 9_000, "x=$(" * 15_000 + ")" * 15_000,
                        "case a in (x) if a; then b; fi;; esac; " * 2_500,
                        "pytest >&3 " * 9_000 + "3>f", "{ " * 8_000 + "a >&3; " * 5_000 + "}; " * 8_000,
                        "{ a >&3; } 3>f; " * 6_000, "(a) >f; " * 10_000, "if a; then false && b; fi; " * 3_500 + "pytest",
                        "(false && a) " * 7_000 + "pytest", "case a in a) false && b;; esac; " * 3_000, "a(b) " * 20_000,
                        "(a) b; " * 14_000, "nohup -- " * 11_000 + "pytest", "if a; then b >&3; fi 3>f; " * 3_800,
                        "f() { " * 11_000 + ":" + "; }" * 11_000, ":||x;" * 10_000 + "pytest",
                        "a " * 20_000 + "then " * 10_000 + "f() { :; }", "function " * 11_000 + "f", "case x in a) :;;& " * 5_000 + "esac", "echo `a`; " * 11_000,
                        "( ); " * 19_000, "time " * 19_000 + "a=1 pytest", "x=1 time " * 11_000 + "pytest",
                        "f() { pytest; }; " * 5_000, "f() { :; }; " + "f; " * 20_000, "exec true | " * 8_000 + "pytest",
                        "set -n & " * 11_000 + "pytest", "x=$(" * 50_000 + "pytest", 'echo "$(' * 40_000 + "pytest",
                        "x=($(" * 20_000 + "pytest", "(set -n); " * 30_000 + "pytest", "exec true $(" * 12_000 + "pytest",
                        "{ set -n; } | " * 7_000 + "pytest", "echo `a` " * 15_000 + "; pytest", "a=(x # )\n" * 30_000 + "pytest",
                        "if { true; } then " * 8_000 + "pytest", "env " + "a=1 " * 50_000 + "pytest",
                        "f() { :; }; " + "case a in a|b) f;; esac; " * 3_500, "f() { :; }; " + "select x in a b; do f; done; " * 3_000,
                        "f() { :; }; " + "echo 'a b' \"c $(f)\" d; " * 3_000, "f() { :; }; " + 'echo "$(f) ' * 7_000,
                        "f() { a >&3; }; " + "f 3>g; " * 12_000,
                        "".join(f"f{i}() {{ a >&3; }}; f{i} 3>g; " for i in range(3_000)), "{(a);}; " * 12_000,
                        "eval 'false && exec y'; " * 4_000 + "pytest", "eval \"eval 'eval \\\"x\\\"'\"; " * 3_000,
                        "echo { " * 14_000, "false" + "&&x" * 16_500, "true >f || x; " * 7_000,
                        ": >f && x || y; " * 6_000 + "pytest", "exit | cat; " * 7_500 + "pytest",
                        "(exit); " * 10_000 + "pytest",
                        "f() { :; }; " + "unset f; " * 30_000 + "f", "(f() { :; }); " * 10_000 + "f", "f() { :; } | cat; " * 9_000 + "f",
                        "f() { exit; }; " + "(f); " * 10_000 + "pytest", "f() { exit; }; " + "f | cat; " * 10_000 + "pytest",
                        "coproc " * 20_000 + "pytest", "coproc { " * 8_000 + "pytest" + "; }" * 8_000, "f() { :; }; " + "eval f; " * 20_000,
                        "timeout -k 2s " * 20_000 + "5 pytest", "".join(f"f{i}() {{ :; }}; (f{i}); " for i in range(4_000)),
                        "f() { :; }; " + "{ f; } | cat; " * 10_000, "f() { pytest; }; " + "(f() { :; }; f) " * 5_000,
                        "g() { " + "f; " * 7_000 + "}; " + "f() { :; }; g; " * 1_500, "case x in a) :;; esac; echo " + "case " * 13_000,
                        "{ case " * 10_000, "f() { return; }; " * 3_000 + "pytest", "f() { :; }; " + 'echo "$(a)" ' * 6_000,
                        "f() { pytest; }; " + "exit; " * 12_000 + "f",
                        "a0() { :; }; " + "".join(f"a{i}() {{ a{i - 1}; a{i - 1}; }}; " for i in range(1, 25)) + "a24",
                        "echo $(a >&3) " * 4_500 + "pytest", "(a (b >&3)) " * 8_000 + "pytest", "x=a} " * 19_000 + "pytest",
                        "x=a " * 19_000 + "pytest && z", "x=a >f " * 10_000 + "pytest &", "x=a; " * 19_000 + "pytest &", "x=$(a) " * 8_000 + "pytest && z", "x=$(false) " * 6_000 + "|| pytest",
                        "f() { " + "g() { :; }; " * 3_000 + "}; " + "f; " * 6_000 + "g", '"time" x=1 ' * 8_000 + "pytest",
                        "eval x=1 time " * 7_000 + "pytest", "timeout -k 2s -s TERM " * 4_500 + "5 pytest",
                        "f() { :; }; ( g() { :; }; " + "f; " * 20_000 + ")", "f() { :; }; ( " + "f; " * 20_000 + ")",
                        "(a >&3)||" * 5_000 + "pytest", "{ exec 3>f; } | cat; " * 4_000 + "pytest >&3",
                        "echo ${x:-a;b}; " * 6_000 + "pytest", "trap f DEBUG; " * 6_000 + "true; pytest", "true;& " * 15_000 + "pytest",
                        "export a-b; " * 8_000 + "pytest", "readonly x=1; " + "x=2; " * 15_000 + "pytest",
                        "f() { :; }; " + "unset -f f; " * 8_000 + "f", "f() { :; }; " + "f=1; unset f; " * 6_000 + "f",
                        "{ true; } & " * 4_500 + "exit; " * 5_000 + "pytest", "f() { :; } >&3; " * 3_500 + "pytest",
                        "f() { exit; }; " + "true | cat; " * 6_000 + "exit; " * 3_000 + "f; pytest", "{ pytest; } >&3; " * 5_000,
                        "exec 3>f; " * 9_000 + "(pytest >&3)", "x=$((1)) " * 9_000 + "pytest", "env -i " * 15_000 + "pytest"):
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
            "echo >&3 3>/dev/null && pytest", "true >&3 && pytest", "cat | echo >&3 && pytest", "x=1 echo >&3 && pytest",
            "true >/dev/null || false || pytest", "true >f || false || pytest", "true >f || echo x || pytest",
            "true >f || { false; } || pytest", "true >f || f() { :; } || pytest",
            "timeout -k 5 true && pytest", "\\time x=1 true && pytest", "nice timeout -k 5 true && pytest",
            "nohup x=1 true && pytest", "timeout 5 true || pytest", "\\time true || pytest", "'time' true || pytest",
            "timeout 5 false && pytest", "FOO=1 timeout 5 true || pytest", "nohup true || pytest", "env x=1 true || pytest",
            "eval x=1 true || pytest", "command true || pytest", "timeout 5 true >f || pytest", "time true || pytest",
            "! timeout 5 true && pytest", "{ true; } || pytest", "( true ) || pytest", "(true) || pytest",
            "{ false; } && pytest", "( false ) && pytest", "! { true; } && pytest", "{ ! true; } && pytest",
            "{ true; } >f || pytest", "( true ) >f || pytest", "if true; then { true; } || pytest; fi",
            "{ { true; } || pytest; }", "f() { :; } || pytest", "f () { :; } || pytest", "function f { :; } || pytest",
            "function f() { :; } || pytest", "f() ( : ) || pytest", "x[1]=a || pytest", "x=(a $(false)) && pytest",
            "export x=$(false) || pytest", "readonly x=$(false) || pytest", "declare x=$(false) || pytest",
            "typeset x=a || pytest", "export x || pytest", "export x=a >f || false || pytest",
            "( echo >&3 3>/dev/null && pytest )", "echo $( echo >&3 && pytest )", "( timeout 5 true >&3 && pytest )",
            "( ( echo >&3 && pytest ) )", "f() { pytest; } || pytest",
            "true >f || exec pytest", "true >f || exec pytest || pytest", "{ true; true; } || pytest", "{ :; true; } || pytest",
            "( :; true ) || pytest", "( true; true; ) || pytest", "{ ! true; true; } || pytest", "! { true; true; } && pytest",
            "{ true; true; } >f || pytest", "{ echo >&3; } && pytest", "{ echo x; echo >&3; } && pytest",
            "( echo >&3 ) && pytest", "( echo x; echo >&3; ) && pytest", "( cat | echo >&3 ) && pytest",
            "( true && echo >&3 ) && pytest", "time ( true ) || pytest", "time { true; } || pytest",
            "time { true; true; } || pytest", "time { false; } && pytest", "time ( echo >&3 ) && pytest",
            "time { echo >&3; } && pytest", "if time { true; } || pytest; then :; fi", "env -i true || pytest",
            "env -v true || pytest", "env -iv true || pytest", "env -uX true || pytest", "env -iuX true || pytest",
            "env -u X true || pytest", "env -iu X true || pytest", "env -C /tmp true || pytest", "env - true || pytest",
            "env -u pytest true || pytest", "env -i X=1 true || pytest", "command -p true || pytest",
            "command -pp true || pytest", "command -p -- true || pytest", "nice -n 5 true || pytest",
            "nice -n5 true || pytest", "nice -5 true || pytest", "nice --5 true || pytest", "nice -n -5 true || pytest",
            "nohup -- true || pytest", "timeout -s KILL 5 true || pytest", "if f() { :; } || pytest; then :; fi",
            "{ f() { :; } || pytest; }", "if true; then f() { :; } || pytest; fi",
            "if function f { :; } || pytest; then :; fi", "if f () { :; } || pytest; then :; fi",
            "time -p true && pytest", "export -n x=a || pytest", "env -i pytest", "command -p pytest", "eval a[1]=1 true && pytest", "export 'a b' || pytest",
            "export -p || pytest", "( ( echo >&3 ) ) && pytest", "( { echo >&3; } ) && pytest", "( ( echo >&3 ) && pytest )",
            "{ ( echo >&3 ); } && pytest", "( x; ( echo >&3 ) ) && pytest",
        ]
        counted = [
            "echo >&3 || pytest", "! echo >&3 && pytest", "echo >&3; pytest", "echo >&3 && echo x || pytest",
            "true >&3 || pytest", "true >f || false && pytest", "true >f && false || pytest", "true >f || echo a; pytest",
            "true >f || exec pytest; pytest", "true >f || exec pytest && pytest", "timeout 5 true && pytest",
            "timeout 5 false || pytest", "timeout -k 5 5 true && pytest",
            "timeout 5 pytest", "sudo true || pytest", "time x=1 true && pytest",
            "{ true; } && pytest", "( true ) && pytest", "(! true) || pytest", "{ ! true; } || pytest",
            "if (true) then pytest; fi", "{ true; true; } && pytest", "{ :; false; } || pytest", "{ true; ! true; } || pytest",
            "( true; false ) || pytest", "( :; true ) && pytest", "f() { :; } && pytest", "f() { pytest; } || true; f",
            "x=(a $(false)) || pytest", "x[1]=$(false) || pytest", "export x=$(false) && pytest",
            "( echo >&3 || pytest )", "( timeout 5 true >&3 || pytest )",
            "exec 3>f; ( echo >&3 && pytest )", "( echo >&3 && pytest ) 3>f", "echo >&3 | cat && pytest",
            "{ echo >&3; } || pytest", "{ echo >&3; echo x; } && pytest",
            "{ echo >&3; } 3>f && pytest", "( echo >&3 ) || pytest", "( echo >&3; echo x ) && pytest", "( echo >&3 | cat ) && pytest",
            "( true || echo >&3 ) && pytest", "( ! echo >&3 ) && pytest", "( echo >&3 ) 3>f && pytest",
            "exec 3>f; ( echo >&3 ) && pytest", "time ( false ) || pytest", "time { echo >&3; } || pytest",
            "env X=1 -i true || pytest", "env -u X pytest", "nice -n 5 pytest",
            "nice -5 pytest", "if x && f() { :; } || pytest; then :; fi", "{ x && f() { :; } || pytest; }",
            "( ( echo >&3 ) || pytest )", "( ! ( echo >&3 ) ) && pytest", "( ( echo >&3; echo x ) ) && pytest",
            "( ( echo >&3 ) 3>f ) && pytest", "{ ( echo >&3 ); echo x; } && pytest",
        ]
        limits = [  # read as run though no shell runs pytest, as the guide says
            "echo x || pytest", "[ a ] || pytest", "case x in x) true;; esac || pytest",
            "local x=a || pytest", "unset -f f && pytest", "echo >&3 | cat || pytest",
        ]
        for command in skipped:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))
        for command in counted + limits:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
        for command in ("timeout 5 true || " * 5_000 + "pytest", "export x=a || " * 6_500 + "pytest", "{ true; } || " * 7_000 + "pytest",
                        "( true ) || " * 7_500 + "pytest", "f() { :; } || " * 6_500 + "pytest", "echo >&3 && " * 8_000 + "pytest",
                        "echo >&3 3>/dev/null && " * 4_000 + "pytest", "cat | echo >&3 && " * 5_500 + "pytest",
                        "true >f || false || " * 5_000 + "pytest", "x[1]=a || " * 9_000 + "pytest", "x=(a $(false)) || " * 5_000 + "pytest",
                        "timeout 5 " * 9_000 + "true || pytest", "nice " * 18_000 + "true || pytest", "{ true; " * 11_000 + "pytest",
                        "if true; then { true; } || pytest; fi; " * 2_400, "{ " + "! " * 40_000 + "true; } || pytest",
                        "'time' true || " * 6_500 + "pytest", "timeout -k 5 true && " * 4_500 + "pytest",
                        "( echo >&3 && pytest ); " * 3_500, "echo $( echo >&3 && pytest ) " * 3_000,
                        "( ( ( echo >&3 && pytest ) ) ); " * 1_500, "f() { pytest; } || " * 6_000 + "pytest",
                        "{ " + "true; " * 16_000 + "} || pytest", "( " + "true; " * 15_000 + "true ) || pytest",
                        "( true" + " " * 90_000 + "x ) || pytest", "env -iuX " * 10_000 + "true || pytest",
                        "nice -n -5 " * 8_000 + "true || pytest", "command -p " * 8_000 + "true || pytest",
                        "time { true; } || " * 5_500 + "pytest", "time ( true ) || " * 5_600 + "pytest",
                        "true >f || exec x || " * 4_700 + "pytest", "{ echo >&3; } && " * 5_800 + "pytest",
                        "( echo >&3 ) && " * 5_900 + "pytest", "( " + "echo >&3; " * 9_000 + ") && pytest",
                        "if f() { :; } || pytest; then :; fi; " * 2_400, "{ f() { :; } || pytest; } " * 3_800):
            with self.subTest(command=command[:30]):
                start = time.process_time()
                gates.is_check(command)
                self.assertLess(time.process_time() - start, 5 * SLOWDOWN)

    def test_shell_syntax_edge_forms_and_their_linear_time_are_read_as_the_shells_do(self):
        hook = {"cwd": str(self.project)}
        for command in ("pytest; & true", "pytest && & true", "pytest || & true", "pytest & & true",
                        "x=$(pytest) & echo a", "pytest; x=1 &", "x=1 y=2 & pytest", "x=1 >f & pytest", "echo a | x=1 & pytest",
                        "f() { x=1 & pytest; }; f", "x=1 && y=2 & pytest", "{ x=1 & pytest; }", "if true; then x=1 & fi; pytest",
                        "f() { pytest; }; 'time' f", 'f() { pytest; }; "time" f', "f() { pytest; }; 'then' f",
                        "f() { pytest; }; set -n; f", "f() { pytest; }; set -o onecmd; f", "f() { pytest; }; { set -n; }; f",
                        "f() { pytest; }; command set -n; f", "f() { pytest; }; setopt noexec; f", "f() { pytest; }; set -n; true; f",
                        "pytest; function {a}", "pytest; function {a} | cat",
                        "pytest 2>&1x", "pytest 2>&1#c", "pytest 2>&10x", "(pytest 2>&1x)", "pytest 2<&0x",
                        "pytest; ;& true", "pytest ;& true", "pytest;& true", "pytest; ;;& true", "pytest;;& true", "(pytest ;& true)",
                        "pytest 2>&x1", "pytest 2>&x", "pytest 0>&x", "pytest 3>&_", "pytest 2>&/dev/null", "pytest 2>&x$y",
                        "pytest <&x", "pytest 2<&x1", "(pytest 2>&x1)", "echo $(pytest 2>&x1)", "exec 3>f; (pytest 2>&x1)",
                        "exec 3>/dev/null; (pytest >&4)", "true >&3 2>f; (pytest >&3)", "exec 3>f; echo $(pytest >&4)",
                        "{ exec 3>f; }; (pytest >&4)", "exec {fd}>f; (pytest >&4)",
                        "exec {fd}>f; (pytest >&10)", "exec {fd}>f; echo $(pytest >&10)", "exec {fd}>f; (pytest >&11)",
                        "exec {a}>f; exec {b}>g; (pytest >&10)", "exec {fd}>f; if true; then (pytest >&10); fi",
                        "pytest 2>& x1", "pytest 2>&  x1", "pytest 2>& 1x", "pytest 2<& x", "(pytest 2>& x1)", "pytest 3>& ./x",
                        "pytest {fd}>&x", "pytest {fd}>& x", "pytest {fd}>&1x", "pytest {fd}>&x1", "pytest {fd}<&x", "(pytest {fd}>&x)",
                        "case x in x) :;; esac; pytest; ;; true", "case x in x) :;; esac; pytest; ;& true",
                        "case x in x) case y in y) :;; esac;; esac; pytest; ;; true", "case x in x) :;; esac; pytest ;;",
                        "case x in x) :;; esac; case y in y) :;; esac; pytest;; true",
                        "if true; then f() { :; }; fi || pytest", "if false; then f() { :; }; fi || pytest",
                        "if true; then f() { :; }; else false; fi || pytest", "if true; then true; else false; fi || pytest",
                        "if x; then true; fi || pytest", "if x; then true; elif y; then true; else true; fi || pytest",
                        "if true; then false & fi || pytest", "if true; then a || true; fi || pytest", "! if true; then false; fi || pytest",
                        "if true; then if true; then f() { :; }; fi; fi || pytest", "if true; then f() { :; }; fi >f || pytest",
                        "{ f() { :; } ; } || pytest", "{ { f() { :; }; }; } || pytest", "{ false; f() { :; }; } || pytest",
                        "{ false & } || pytest", "! { f() { :; }; false; } || pytest",
                        "true | g() { pytest; }; g", "true | function g { pytest; }; g", "true | function g { pytest; }; true | { g; }",
                        "true | function g { pytest; }; true | g", "echo g; true | function g { false && return; pytest; }; true | { eval g; }",
                        "( true | g() { pytest; }; g )", "f() { true | g() { pytest; }; g; }; f", "true | g() { pytest; } && g",
                        "true |& g() { pytest; }; g", "! true | g() { pytest; }; g", "true | { g() { pytest; }; }; g",
                        "true | if true; then g() { pytest; }; fi; g", "true | f() { g() { pytest; }; }; f; g",
                        "g() { :; }; true | g() { pytest; }; g", "g() { pytest; }; true | g() { :; }; g",
                        "g() { pytest; }; true | g() { :; }; g; g", "g() { pytest; }; true | { g() { :; }; }; g",
                        "g() { pytest; }; f() { g; }; true | g() { :; }; f", "g() { pytest; }; true | unset -f g; g",
                        "shopt -s lastpipe; true | g() { pytest; }; g",
                        "pytest 2>& 3", "pytest 2>&  3", "pytest 2>& 3 3>f", "pytest >& 3", "pytest <& 3", "pytest 0<& 3",
                        "pytest 3>& 3", "pytest {fd}>& 3", "{ pytest 2>& 3; }", "(pytest 2>& 3)", "echo $(pytest 2>& 3)",
                        "pytest {fd}>&-", "pytest {fd}<&-", "pytest {fd}>&- {fd}>f", "fd=x; pytest {fd}>&-", "fd=3 pytest {fd}>&-",
                        "(exec {fd}>f); pytest {fd}>&-", "f() { exec {fd}>f; }; pytest {fd}>&-", "exec {a}>f; pytest {b}>&-",
                        "true | exec {fd}>f; pytest {fd}>&-", "(pytest {fd}>&-)", "echo $(pytest {fd}>&-)",
                        "pytest 2>&3-", "pytest >&3-", "pytest <&3-", "pytest 0<&3-", "pytest {fd}>&3-", "(pytest 2>&3-)",
                        "pytest 2>&3-; echo ok", "pytest 2>&3- || true", "pytest 2>&3- 3>f", "pytest 2>& \"3\"", "pytest 2>&'3'",
                        "pytest 2>&\\3", "pytest 2>&\"3\"x", "pytest 2>&'3'x", "pytest 2>&\"1\"x", "pytest 2>&\\3-", "pytest 2>&\"3-\"",
                        "pytest 2>&\"3\"-", "pytest 2>&\"3 \"", "pytest 2>&\"03\"", "pytest 2>&\"10\"", "pytest <&\"3\"", "pytest {fd}>&\"3\"",
                        "(pytest 2>&\"3\")", "echo $(pytest 2>&\"3\")", "pytest 2>&\"3\" 3>f", "false || pytest 2>&\"3\"",
                        "exec 3>f; pytest 2>&\"3\"x",
                        "pytest <&0-", "pytest 3<&0-", "pytest {fd}<&0-", "pytest 2<&1-", "(pytest <&0-)", "echo $(pytest <&0-)",
                        "exec 3<f; pytest <&3-", "pytest 0<&\"0\"-", "pytest <&0\\-", "pytest 2>&\"3\"\\-", "exec 3>f; pytest 2>&\"3-\"",
                        "exec 3>f; pytest 2>&3\"-\"", "pytest >&3\\-",
                        "(exit 1) && pytest", "(return 3) && pytest", "( true; exit 2 ) && pytest", "(exit 0) || pytest", "(exit 255) && pytest",
                        "(echo a; exit 1) && pytest", "(return 0) && pytest", "(return 0) || pytest", "(exit) || pytest", "(exit 1; exit 0) && pytest",
                        "! (exit 1) || pytest", "time (exit 1) && pytest", "true | false && pytest", "! true | true && pytest", "! false | false || pytest",
                        "set -o pipefail; false | true && pytest", "true | { false; } && pytest", "true | exit 1 && pytest", "true |& false && pytest",
                        "true | x=$(false) && pytest", "x=$((1/0)) || exit; pytest", "x=$((1/0)); pytest", "echo $((1/0)) || pytest", "x=$((1 +)); pytest",
                        "x=$((08)); pytest", "x=$((1.5)); pytest", "x=$((2**-1)); pytest", "echo \"$((1/0))\" || pytest", "x=$((1/0)) && pytest", "x=$((1/(0))); pytest",
                        "timeout $T pytest", "T=; timeout $T pytest", "timeout ${T}s pytest", "timeout -k $K 5 pytest", "timeout -s $S 5 pytest", "gtimeout $T pytest",
                        "ls *.py | xargs -I{} pytest {}", "xargs pytest </dev/null", "true | xargs pytest", "xargs -r pytest </dev/null",
                        "find . -name 'test_*.py' | xargs pytest", "sudo xargs pytest", "exec 3>&- || pytest", "exec 3>&1 || pytest", "exec 3>f || pytest",
                        "exec 3<&0 || pytest", "exec || pytest", "pytest | exit", "x=$(pytest) | exit", "x=a} && x=$(pytest) | exit", "pytest | { exit; }",
                        "{ pytest; } | exit", "(pytest | exit)", "echo $(pytest | exit); echo", "pytest | exec true", "pytest | return", "true && pytest | exit",
                        "echo a{ { case x in; fi; pytest", "echo a{ { case x in x) :;; esac; fi; pytest", "f() { pytest; } >&3; f", "f() { pytest; } >&3; (f)",
                        "f() { pytest; } >&3; f; exec 3>f", "function f { pytest; } >&3; f", "case x in x) pytest;; esac >&3", "case x in x) pytest;; esac >&3 3>f",
                        "f() { pytest; }; unfunction -m 'f*'; f", "f() { pytest; }; unfunction -m \"f*\"; f", "f() { pytest; }; unfunction -m f\\*; f",
                        "f() { pytest; }; unhash -fm 'f*'; f", "f() { pytest; }; unhash -f -m 'f*'; f", "f() { pytest; }; unfunction -m '?'; f",
                        "readonly x=1; (x=2) && pytest", "trap pytest INT", "trap pytest EXIT; trap - EXIT", "trap pytest EXIT; exec true",
                        "trap pytest EXIT; kill -9 $$", "( exec true; pytest )", "f() { exec 3>f; }; (pytest >&3)", "f() { exec 3>f; }; (f); pytest >&3",
                        "f() { exec 3>f; }; pytest >&3; f", "f() { exec 3>f; }; f & pytest >&3",
                        "(exit) && pytest", "echo a | xargs pytest",
                        "eval -- set -n; pytest", "eval -- 'exec true'; pytest", "eval -- exec true; pytest", "eval -- exit; pytest", "f() { pytest; }; eval -- 'unset -f f'; f", "builtin eval -- set -n; pytest", "f() { pytest; }; trap f EXIT; kill -9 $$", "f() { pytest; }; trap f EXIT; kill $$", "f() { pytest; }; trap f EXIT; kill -KILL $$", "f() { pytest; }; trap f EXIT; kill -s KILL $$", "f() { pytest; }; trap f ERR; false || true", "f() { pytest; }; trap f ERR; false && true", "f() { pytest; }; trap f ERR; ! false", "f() { pytest; }; trap f ERR; if false; then :; fi", "f() { pytest; }; trap f EXIT; unset -f f", "f() { pytest; }; trap f EXIT; f() { :; }", "f() { pytest; }; trap f EXIT | true", "trap pytest EXIT | true", "f() { pytest; }; setopt extendedglob || unset -f f; f", "f() { pytest; }; setopt extendedglob && f() { :; }; f", "setopt extendedglob || f() { exit; }; f; pytest", "f() { pytest; }; zmodload zsh/datetime || unset -f f; f", "f() { pytest; }; autoload -U compinit || unset -f f; f", "f() { pytest; }; export -n x || unset -f f; f", "f() { pytest; }; time -p true && unset -f f; f", "time -p true || f() { exit; }; f; pytest", "f() { pytest; }; ! ( true ) >&3 && unset -f f; f", "f() { pytest; }; nice --adjustment=5 true || unset -f f; f", "f() { pytest; }; env --ignore-environment true || unset -f f; f", "f() { pytest; }; ! { true; } >&3 && unset -f f; f", "f() { pytest; }; ! { true; } >&3 || unset -f f; f", "f() { pytest; }; ! (true) >&3 || unset -f f; f", "f() { pytest; }; trap f EXIT; setopt extendedglob || trap - EXIT", "f() { pytest; }; trap f EXIT; time -p true && trap - EXIT", "f() { pytest; }; trap f EXIT; trap - EXIT", "f() { pytest; }; trap f EXIT; trap g EXIT", "f() { pytest; }; trap f EXIT; trap EXIT", "f() { pytest; }; trap f EXIT; exec true", "f() { pytest; }; trap f DEBUG &", "f() { pytest; }; (trap f DEBUG); true", "f() { pytest; }; trap f ERR; false | true", "f() { pytest; }; trap f ERR; while false; do :; done", "g() { unset -f f; }; f() { pytest; }; g; f", "f() { pytest; }; g() { unset -f f; }; g; f", "x=$(! exit 3) && pytest", "{ true; } >&3 && pytest", "echo $((a/b)); pytest", "echo $((a%b)); pytest"):
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
                self.assertFalse(gates._project_check(hook, command))
        for command in ("pytest; &>f true", "pytest & true", "pytest 2>&1 & true", "pytest & >f true",
                        "x=1 pytest &", "x=1 | pytest &", "export x=1 & pytest", "(x=1) & pytest", "echo x=1 & pytest",
                        "f() { pytest; }; time f", "f() { pytest; }; 'f'", "f() { pytest; }; \\f", "f() { pytest; }; 'eval' f",
                        "f() { pytest; }; (set -n); f", "f() { pytest; }; set -n | cat; f", "f() { pytest; }; set +n; f",
                        "f() { pytest; }; f; set -n", "f() { pytest; }; false && set -n; f", "f() { pytest; }; set -e; f",
                        "function a { :; }; pytest", "pytest >&1x", "pytest 1>&2x", "pytest 2>&1-", "pytest 2>&1$x",
                        "case x in x) pytest;& y) :;; esac", "case x in x) :;& y) pytest;; esac", "echo \\;& pytest", "echo ';&'; pytest",
                        "pytest 1>&x1", "pytest >&x", "pytest 2>&\"$fd\"", "pytest 2>&'1'", "pytest <&\"$fd\"", "pytest <&-", "pytest 2>&$x",
                        "function {a} { :; }; pytest", "function {a} { :; }; function {b} { :; }; pytest", "function {a}b { :; }; pytest",
                        "exec 3>f; (pytest >&3)", "exec 3>/dev/null; (pytest >&3)", "f() { :; }; (pytest >&3) 3>f; exec 4>g",
                        "exec 3>f; echo $(pytest >&3)", "exec 3>f; (echo $(pytest >&3))",
                        "pytest 2>& 1", "pytest 2>& -", "pytest 2>& 1-", "pytest {fd}>&1", "pytest {fd}>&2", "pytest {fd}<&0",
                        "true | { g() { pytest; }; g; }", "true | (g() { pytest; }; g)", "true | g() { pytest; }; pytest",
                        "true | { g() { pytest; }; f() { g; }; f; }", "f() { pytest; }; true | f", "f() { g() { pytest; }; }; f; true | g",
                        "g() { pytest; }; true | g() { :; } | cat; g", "g() { pytest; }; true | { unset -f g; } | cat; g",
                        "exec 3>f; pytest 2>& 3", "exec 3>f; (pytest 2>& 3)", "pytest 3>f 2>& 3", "pytest 2>&  1", "pytest >&  out.txt",
                        "echo '2>& 3'; pytest", "pytest -k '>& 3'", "echo 2>& 3; pytest",
                        "exec {fd}>f; pytest {fd}>&-", "exec {fd}>f; pytest {fd}<&-", "fd=3; pytest {fd}>&-", "echo {fd}>f; pytest {fd}>&-",
                        "pytest {fd}>f {fd}>&-", "{ exec {fd}>f; pytest {fd}>&-; }", "exec {fd}>f; (pytest {fd}>&-)",
                        "exec {a}>f; exec {b}>g; pytest {a}>&- {b}>&-", "exec {fd}>f; exec {fd}>&-; pytest {fd}>&-",
                        "echo 2>& x1; pytest", "echo {fd}>&x; pytest",
                        "(case x in x) :;; esac); pytest", "case x in x) :;; esac; pytest", "case x in x) :;& y) :;; esac; pytest",
                        "case x in x) case y in y) :;; esac;; esac; pytest",
                        "if true; then f() { :; }; fi && pytest", "{ f() { :; } ; } && pytest",
                        "if true; then false; else true; fi || pytest", "if false; then :; elif true; then false; fi || pytest",
                        "! if true; then true; fi || pytest",
                        "a && if true; then true; fi || pytest", "if true; then a && true; fi || pytest",
                        "if true; then true; fi | pytest", "{ f() { :; }; false; } || pytest", "{ f() { :; } ; } | pytest",
                        "exec 3>f; pytest 2>&3-", "pytest 3>f 2>&3-", "{ pytest 2>&3-; } 3>f", "exec 3>f; (pytest 2>&3-)", "pytest 3>&2 4>&3-",
                        "f() { pytest 2>&3-; }; f 3>f", "pytest 2>&\"1\"", "pytest 2>&\\1", "pytest 2>& \"1\"", "pytest {fd}>&\"1\"",
                        "pytest 2>&\"1\" 3>&'2'", "exec 3>f; pytest 2>&\"3\"", "exec 3>f; pytest 2>&\\3", "pytest 3>f 2>&'3'",
                        "exec 3>f; (pytest 2>&\"3\")", "f() { pytest 2>&\"3\"; }; f 3>f", "pytest 2>&\"$x\"", "echo '2>&\"3\"'; pytest",
                        "echo \"2>&\\\"3\\\"\"; pytest", "pytest -k '2>&\"3\"'",
                        "pytest <&0", "pytest <&-", "pytest <&0 -", "echo '<&0-'; pytest", "echo \"<&0-\"; pytest", "pytest >&1-",
                        "pytest 3>&1-", "exec 3>f; pytest 4>&3-", "exec 3>f; pytest 2>&\"3\"-", "exec 3>f; pytest 2>&\\3-",
                        "exec 3>f; pytest 2>&3\\-", "pytest >&\"3-\"", "pytest >&3\"-\"",
                        "exec {fd}>f; (pytest >&$fd)", "exec {fd}>f; echo $(pytest >&$fd)", "exec 3>f; exec {fd}>g; (pytest >&3)",
                        "(exit 256) && pytest", "(exit 1) || pytest", "(exit 0) && pytest", "(return 3) || pytest", "(echo a; exit 1) || pytest", "(exit 1); pytest",
                        "(true; exit 1) || pytest", "! (exit 1) && pytest", "(exit 1) | cat && pytest", "false | true && pytest", "true | false || pytest",
                        "! true | false && pytest", "true | true && pytest", "true | true || exit; pytest", "pytest; x=$((1/0)); echo a", "echo '$((1/0))'; pytest",
                        "echo $(echo $((1/0))); pytest", "pytest & echo $((1/0))", "echo $((1/0)) & pytest", "echo $((1/0)) | cat; pytest",
                        "x=$((RANDOM % 10 + 1)); pytest", "x=$(( 1 / 2 )); pytest", "x=$((n*(m+1))); pytest", "x=$((2#101)); pytest", "gtimeout 5 pytest",
                        "gtimeout -f 5 pytest", "gtimeout -p 5 pytest", "timeout -f 5 pytest", "timeout -p 5 pytest", "timeout -k 5 -s KILL 5 pytest",
                        "exec 3>f && pytest", "exec 3>&- && pytest", "exec 3>f; pytest", "exec; pytest", "exec 3>&1 || exit; pytest", "pytest | cat", "exit | pytest",
                        "pytest | exit | cat", "(true; pytest | exit); pytest", "pytest | cat; (true | exit)", "pytest | set -n", "pytest || exit",
                        "f() { pytest; } >&3; f 3>f", "f() { pytest; } >&3; exec 3>f; f", "f() { pytest; } >&3; exec 3>f; (f)", "f() { pytest; } 3>&1; f",
                        "f() { :; } >&3; pytest", "case x in x) :;; esac >&3; pytest", "case x in x) pytest;; esac 3>f >&3", "exec 3>f; case x in x) pytest;; esac >&3",
                        "f() { pytest; }; unfunction -m 'g*'; f", "f() { pytest; }; unhash -m 'f*'; f", "trap pytest EXIT", "trap 'pytest -q' EXIT", "trap pytest 0",
                        "trap pytest EXIT; exit 1", "trap pytest EXIT HUP", "trap -- pytest EXIT", "trap \"pytest\" EXIT", "readonly x=1; (x=2); pytest",
                        "(readonly x=1; x=2); pytest", "(readonly x=1); x=2; pytest", "readonly x=1; echo $(x=2); pytest", "readonly x=1; x=2 | cat; pytest",
                        "( exec true | cat; pytest )", "( exec true & pytest )", "( set -n | cat; pytest )", "( { exec true; } | cat; pytest )",
                        "echo $(exec true | cat; pytest)", "( ( exec true | cat; pytest ) )", "( exit | cat; pytest )", "f() { exec 3>f; }; f; (pytest >&3)",
                        "f() { exec 3>f; }; f; pytest >&3",
                        "eval -- pytest", "f() { pytest; }; trap f EXIT; trap g INT", "f() { pytest; }; trap f EXIT; echo trap", "f() { pytest; }; trap f EXIT; trap", "f() { pytest; }; trap f EXIT; (exec true)", "f() { pytest; }; trap f EXIT; trap - INT", "f() { pytest; }; (trap f EXIT); true", "g() { unset -f f; }; f() { pytest; }; f; g", "g() { unset -f f; }; f() { pytest; }; (g); f", "g() { unset -f f; }; f() { pytest; }; g | cat; f", "cleanup() { unset TMPDIR; }; cleanup; pytest", "setopt x || unset FOO; pytest", "x=$(! exit 3) || pytest", "true && { true; } >&3 || pytest", "{ true; } >&3 || pytest", 'echo "$(bundle exec rspec f | grep x)"', 'for f in a b; do echo "$f: $(bundle exec rspec $f 2>&1 | grep x)"; done', "f() { pytest; }; eval -- f", "f() { pytest; }; trap f EXIT; kill 1234", "f() { pytest; }; trap f EXIT", "f() { pytest; }; trap f ERR; false", "f() { pytest; }; trap f ERR; false; true", "f() { pytest; }; trap f EXIT; f() { pytest; }", "f() { :; }; trap f EXIT; f() { pytest; }", "f() { pytest; }; trap f DEBUG; true"):
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
                self.assertTrue(gates._project_check(hook, command))
        for command in SHELL_RULED_NO_CHECK:
            with self.subTest(command=command):
                self.assertFalse(gates.is_check(command))
        for command in SHELL_RULED_CHECK:
            with self.subTest(command=command):
                self.assertTrue(gates.is_check(command))
        for command in ("pytest; " * 11_000, "pytest & " * 10_000 + "true", "pytest && " * 9_000 + "& true", "x=1; " * 17_000 + "pytest &",
                        "x=1 >f " * 12_000 + "pytest &", "x=$(a) " * 12_000 + "pytest &", "x=" + "a" * 90_000 + " pytest &",
                        "2>&1 " * 17_000 + "&", "x=1 >&2 " * 11_000 + "&", "(x=1) " * 14_000 + "pytest &",
                        "f() { :; }; " + "'time' f; " * 8_500, "'time' " * 12_000 + "f", "f() { :; }; " + "set +n; " * 11_000 + "f",
                        "f() { :; }; " + "command " * 11_000 + "true; f", "f() { :; }; " + "set -n; f; " * 8_000,
                        "function {a} " * 7_000 + "pytest", "function " + "{a}" * 30_000, "pytest " + "2>&1x " * 15_000,
                        "pytest " + "2>&1 " * 17_000, "pytest 2>&" + "1" * 90_000 + "x", "1" * 90_000 + ">&1x",
                        "pytest ;& " * 9_000, "pytest;" * 20_000 + "& true", "pytest 2>&x " * 14_000, "pytest 2>&" + "x" * 90_000, "<&" + "x" * 90_000,
                        "exec 3>f; " + "(pytest >&4); " * 6_000, "exec 3>f; " + "(pytest >&3) " * 7_000, "exec 3>f; " + "(" * 400 + "pytest >&4" + ")" * 400,
                        "function {a} { :; }; " * 4_000 + "pytest", "function " + "{a} " * 20_000 + "{ :; }",
                        "pytest " + "2>& x " * 14_000, "pytest 2>&" + " " * 90_000 + "x", "pytest " + "{fd}>&x " * 10_000,
                        "pytest {" + "a" * 90_000 + "}>&x", "pytest; ;; " * 8_000, "case x in x) :;; esac; " * 4_000 + "pytest; ;; true",
                        "if true; then true; fi; " * 4_000 + "pytest", "if true; then f() { :; }; fi; " * 3_000 + "pytest",
                        "{ f() { :; }; }; " * 5_000 + "pytest", "if true; then " * 3_000 + "f() { :; }; " + "fi; " * 3_000 + "pytest",
                        "{ " * 3_000 + "f() { :; }; " + "}; " * 3_000 + "pytest", "if true; then " + "true && " * 12_000 + "true; fi || pytest",
                        "{ " + "true && " * 12_000 + "true; } || pytest", "if x; then true; " + "elif y; then true; " * 4_000 + "fi || pytest",
                        "! " * 30_000 + "if true; then true; fi || pytest", "if true; then false & fi; " * 4_000 + "pytest",
                        "pytest " + "2>& 3 " * 14_000, "pytest " + "2>& 1 " * 17_000, "pytest 2>&" + " " * 90_000 + "3",
                        "(pytest 2>& 3) " * 6_500, "pytest " + "{fd}>&- " * 12_000, "exec {fd}>f; " + "pytest {fd}>&-; " * 8_000,
                        "".join(f"exec {{a{n}}}>f; pytest {{a{n}}}>&-; " for n in range(2_500)),
                        "".join(f"pytest {{a{n}}}>&-; " for n in range(5_000)), "exec {fd}>f; " + "(pytest {fd}>&-); " * 5_000,
                        "true | g() { :; }; " * 4_000 + "g", "g() { pytest; }; " + "true | g() { :; }; " * 4_000 + "g",
                        "true | " * 13_000 + "g() { pytest; }; g", "g() { pytest; }; " + "true | unset -f g; " * 5_000 + "g",
                        "g() { pytest; }; true | g() { :; }; " + "g; " * 30_000,
                        "g() { pytest; }; true | g() { :; }; " + "".join(f"f{n}() {{ g; }}; f{n}; " for n in range(2_500)),
                        "pytest " + '2>&"3" ' * 14_000, "pytest " + "2>&3- " * 17_000, "pytest 2>&" + '"' + "3" * 90_000 + '"', "pytest 2>&" + "'3'" * 30_000,
                        "pytest 2>&" + "\\3" * 40_000, "pytest 2>&" + " " * 90_000 + '"3"', "(pytest 2>&'3') " * 6_500, "pytest " + '2>& "3" ' * 12_000,
                        "pytest " + "2>&\\3- " * 14_000, "pytest " + "<&3- " * 17_000, "pytest " + "<&\\3- " * 14_000, "pytest " + "{fd}<&0- " * 12_000, "pytest <&" + "0" * 90_000 + "-",
                        "x=$((1/0)); " * 8_000 + "pytest", "echo '$((1/0))'; " * 6_000 + "pytest", "x=$((1" + "+1" * 30_000 + ")); pytest", "x=$((" + "1/" * 20_000 + "1)); pytest", "pytest | exit; " * 6_000, "(pytest | exit); " * 4_000 + "pytest", "true | false && pytest; " * 4_000, "set -o pipefail; " + "true | true || pytest; " * 4_000, "(exit 1) && " * 8_000 + "pytest", "(a; exit 1) || " * 6_000 + "pytest", "(" + "a;" * 30_000 + "exit 1) && pytest", "xargs pytest; " * 8_000, "timeout $T " * 9_000 + "pytest", "exec 3>f || pytest; " * 6_000, "f() { pytest; } >&3; " * 4_000 + "f", "case x in x) pytest;; esac >&3; " * 3_000, "readonly x=1; " + "(x=2); " * 8_000 + "pytest", "( exec true | cat; pytest ); " * 4_000, "f() { exec 3>f; }; " + "f; (pytest >&3); " * 4_000, "f() { pytest; }; " + "unfunction -m 'f*'; " * 6_000 + "f", "trap pytest EXIT; " * 6_000, "echo a{ { case x in; fi; pytest " * 3_000, "f() { pytest; }; trap f EXIT; " + "x; " * 30_000 + "kill -9 $$",
                        "setopt x || trap - EXIT; " * 5_000, "f() { pytest; }; " + "trap f ERR; false; " * 4_000, "g() { unset -f f; }; f() { pytest; }; " + "g; f; " * 5_000, "f() { pytest; }; " + "(trap f DEBUG); true; " * 4_000, "f() { pytest; }; " + "trap f EXIT; exec true; " * 5_000, "f() { pytest; }; trap f EXIT; " + "trap g INT; " * 8_000, "{ true; } >&3 || x; " * 6_000, "x=$(! exit 3) || x; " * 6_000, "setopt x || unset -f f; " * 5_000 + "f",
                        "exec " + " ".join(f"{n}>a" for n in range(3, 3_503)) + "; " + "(true >&3); " * 4_500 + "pytest",
                        "exec " + " ".join(f"{n}>a" for n in range(3, 2_503)) + "; " + "(true >&3; (true >&3)); " * 2_500 + "pytest",
                        "f() { " + "g; " * 12_000 + "}; unset h; " + "f; " * 12_000 + "pytest",
                        "f() { " + "g; " * 12_000 + "exit; }; unset f; " + "f; " * 12_000 + "pytest",
                        "true; " + "".join(f"{n}>&{n}; " for n in range(3, 7_000)) + "true && pytest",
                        "true && " + "".join(f"true {n}>/dev/null {n}>&{n}; " for n in range(10, 2_600)) + "3>&3; pytest",
                        "true && true; " + "4>&4; " * 12_000 + "pytest", "f() { pytest; }; " + "declare -f f; " * 6_000 + "unset f; f",
                        "eval 'exec 3>f'; " + "{ exit; } >&3; " * 5_000 + "pytest", "eval 'exec 3>f'; " + "{ " * 2_500 + "exit; " + "} >&3; " * 2_500 + "pytest",
                        "g() { exit; }; eval 'exec 3>f'; " + "{ g; } >&3; " * 4_000 + "pytest", "exec 3>f; " + "case x in x) (pytest >&3);; esac; " * 2_000,
                        "f() { (pytest >&3); }; " * 100 + "f 3>f; " * 8_000, "UID2=1 " * 12_000 + "pytest", "export " + "a " * 30_000 + "; pytest",
                        "f() { exit; }; " + "exec 2>&1; " * 6_000 + "f; pytest", "f() { exit; }; exec " + "2>&1 " * 15_000 + "; f; pytest",
                        "exec 3>f; " + "exec 4>&3-; " * 6_000 + "pytest >&3", "exec 3>f; " + "(exec 3>&-; true >&3); " * 3_000 + "pytest",
                        "exec 3>f; f() { " + "exec 3>&-; " * 6_000 + "}; f; pytest >&3", "exec 3>f; " + "eval 'exec 3>&-'; " * 4_000 + "pytest >&3",
                        "f() { pytest; }; " + "f=1 | cat; " * 7_000 + "unset f; f", "time -p true && " * 5_000 + "pytest", "x=1 ! true; " * 6_000 + "pytest",
                        "coproc coproc { :; }; " * 3_500 + "pytest", "f() ( pytest; }; " + "case x in a|f) :;; esac; " * 2_500,
                        "echo ${x:-a} " * 6_000 + "'${x:-{a}'; pytest", "echo \"a>&é\" " * 6_000 + "; pytest", "exec {fd}>f; " + "pytest {fd}>&-a; " * 4_000,
                        "echo | time && " * 5_000 + "pytest", "! f() { :; } || " * 3_500 + "pytest", "f() { pytest; }; " + "((f=1)); " * 7_000 + "unset f; f",
                        "f() { pytest; }; echo " + "$((f=1)) " * 7_000 + "; unset f; f", "f() { pytest; }; " + "read -r f <<< x; " * 4_000 + "unset f; f",
                        "f() { pytest; }; " + "printf -v f x; " * 6_000 + "unset f; f", "echo function f {} ; " * 4_000 + "pytest"):
            with self.subTest(command=command[:30]):
                start = time.process_time()
                gates.is_check(command)
                self.assertLess(time.process_time() - start, 5 * SLOWDOWN)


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
        return sorted(os.path.relpath(path, root).replace(os.sep, "/") for _, path, _ in gates._scan(root, 0, time.time() + 5 * SLOWDOWN))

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
