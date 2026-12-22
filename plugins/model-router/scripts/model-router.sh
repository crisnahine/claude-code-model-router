#!/bin/sh
# Runs model-router.py for hooks and skills on the first working Python 3.9+ on PATH (87: too old, try the next);
# with none it exits 0. A hook's own error exits 1, never 2, since 2 blocks the tool call, prompt or stop.
# The two hooks that start an agent or a skill refuse instead when max_tier or min_tier is set and Python can't answer,
# since nothing else holds those limits then. Whether they are set comes from the variables and the file Python keeps; where they disagree it refuses (see `limited`). Those two and user-prompt (which blocks a typed skill) refuse when the check
# hasn't finished by `deadline` seconds: Claude Code drops a timed-out hook's output and lets the call run. The timer is a
# separate process, since a call that holds Python's interpreter lock starves a timer inside Python.
# A typed skill whose check fails (exit 86) is blocked too.
# -I: a repository's settings can set PYTHONPATH or PYTHONHOME for hooks, which must not load code here.
dir=$(dirname "$0")
hook=
# The command is the first argument after --data-dir; a hook name later on, as in `explain ... stop`, is text.
cmd=$1
case "$cmd" in
  --data-dir) cmd=${3-} ;;
  --data-dir=*) cmd=${2-} ;;
esac
case "$cmd" in
  session-start|user-prompt|post-edit|agent-failed|agent-started|agent-stopped|handing-back|stop|pre-agent|pre-skill|post-agent|post-workflow|model-switch|mod-start|mod-delegate|mod-spawn|mod-hold|mod-usage|mod-status|mod-check|mod-end)
    hook=1 ;;
esac
held=
case "$cmd" in pre-agent|pre-skill) held=1 ;; esac
watch=$held
[ "$cmd" = user-prompt ] && watch=1
# Seconds a watched hook may run when a limit is set. The hooks.json timeouts are 10 for the two PreToolUse hooks
# and 8 for user-prompt, so the deadline has to leave user-prompt a second.
deadline=6
# Whether the user set max_tier or min_tier, and routing is on: only then does a failed hook refuse. The variables a hook reads
# carry the user's own options unless a project's settings `env` sets them, and the word Python last wrote to
# `launcher-limits` can be stale, so `limited` trusts neither alone (see there).
state=
failed=
nl='
'
lower() {
  printf %s "$1" | tr ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}
# Sets `low` to `lower`'s answer, starting no process for a value of lowercase letters alone: each prompt and spawn
# reads three options. Letters are spelled out here and in `lower`, since a range such as a-z can take in other letters.
lowered() {
  case $1 in
    *[!abcdefghijklmnopqrstuvwxyz]*) low=$(lower "$1") ;;
    *) low=$1 ;;
  esac
}
env_limited() {
  lowered "${CLAUDE_PLUGIN_OPTION_ROUTING_MODE-}"
  [ "$low" = off ] && return 1
  for tier in "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}"; do
    lowered "$tier"
    case $low in haiku|sonnet|opus|fable) return 0 ;; esac
  done
  return 1
}
# The plugin's data folder, or where Python puts it with no plugin installed.
data_folder() {
  if [ -n "${CLAUDE_PLUGIN_DATA-}" ]; then
    printf %s "$CLAUDE_PLUGIN_DATA"
  else
    printf %s "$(config_folder)/plugins/data/model-router-local"
  fi
}
# The user's Claude folder: CLAUDE_CONFIG_DIR, else three folders above the plugin's data folder, else ~/.claude.
config_folder() {
  case "${CLAUDE_CONFIG_DIR-}${CLAUDE_PLUGIN_DATA-}" in
    "") printf %s "${HOME-}/.claude" ;;
    *) if [ -n "${CLAUDE_CONFIG_DIR-}" ]; then printf %s "$CLAUDE_CONFIG_DIR"; else
         case $CLAUDE_PLUGIN_DATA in
           */plugins/data/*) printf %s "${CLAUDE_PLUGIN_DATA%/plugins/data/*}" ;;
           *\\plugins\\data\\*) printf %s "${CLAUDE_PLUGIN_DATA%\\plugins\\data\\*}" ;;
           *) printf %s "${HOME-}/.claude" ;;
         esac
       fi ;;
  esac
}
# Whether a settings file names a Model Router option, or could: an option's name in any case, in two-byte text (read with
# its NUL bytes gone), a JSON `\u` escape that can spell any name, or a file that can't be read. Claude Code ignores a
# settings file over 2,097,152 bytes, so one that large names nothing, and none is read past that.
names_option() {
  [ -f "$1" ] || return 1
  [ -r "$1" ] || return 0
  size=$(wc -c 2>/dev/null <"$1") || return 0
  [ "$size" -le 2097152 ] 2>/dev/null || { [ "$size" -gt 2097152 ] 2>/dev/null && return 1; return 0; }
  LC_ALL=C tr -d '\000' 2>/dev/null <"$1" | LC_ALL=C grep -a -i -q -E \
    'claude_plugin_option_(routing_mode|max_tier|min_tier|verify_gate|session_check|delegation|session_family)|\\u[0-9A-Fa-f]{4}'
  [ $? -ne 1 ]
}
# Whether two paths are one folder, through any link (-ef compares device and inode, so no process starts).
same_folder() {
  [ "$1" = "$2" ] && return 0
  [ -d "$1" ] && [ -d "$2" ] || return 1
  [ "$1" -ef "$2" ]
}
# Prints the one non-blank line of stdin with the spaces JavaScript trims gone from both ends (the ASCII ones, the no-break and
# Unicode spaces and the byte order mark), and two lines where a second line isn't blank. sed drops the short blank lines first,
# since awk is slow per line under busybox, and ends the stream with a mark made from this shell's process ID, which awk needs, so a sed that failed is a failure here
# and not an empty file. awk uses anchored matches only: an end-anchored `sub` or a `gsub` with many
# matches takes seconds on a mebibyte of spaces under BSD awk, mawk and busybox.
trim_edges() {
  [ -n "${blank-}" ] || blank=$(printf '/^.{200}/!{/^(\302\240|\341\232\200|\342\200[\200-\212\250\251\257]|\342\201\237|\343\200\200|\357\273\277|[[:space:]])*$/d;}')
  { LC_ALL=C sed -E -e '/^[[:space:]]*$/d' -e "$blank" 2>/dev/null && printf '\nend-%s\n' "$$"; } | LC_ALL=C MR_END="end-$$" awk '
    BEGIN {
      tok = "([ \t\013\014\015]|\302\240|\341\232\200|\342\200[\200-\212\250\251\257]|\342\201\237|\343\200\200|\357\273\277)"
      lead = "^" tok "*"
      all = lead "$"
      cont = "[\200-\277]"
      last = "^.*[^ \t\013\014\015\200-\212\232\237\240\250\251\257\273\277\302\341\342\343\357]"
    }
    function aligned(u, i) {
      if (substr(u, i) ~ all) return 1
      if (substr(u, i, 1) !~ cont) return 0
      if (i > 1 && substr(u, i - 1) ~ all) return 1
      return i > 2 && substr(u, i - 2) ~ all
    }
    # The bytes of the spaces at the end of `u`, found by halving: a byte starts them (or its lead byte, up to two before) once the rest is all spaces.
    function trailing(u,   len, lo, hi, step, mid) {
      len = length(u)
      if (u ~ all) return len
      hi = len + 1
      for (step = 1; (lo = len + 1 - step) >= 1 && aligned(u, lo); step *= 2) hi = lo
      if (lo < 1) lo = 1
      while (hi - lo > 1) {
        mid = int((lo + hi) / 2)
        if (aligned(u, mid)) hi = mid
        else lo = mid
      }
      return len + 1 - hi
    }
    {
      line = $0
      if (line == ENVIRON["MR_END"]) { done = 1; next }
      if (line ~ all) next
      size = length(line)
      head = match(line, lead) ? RLENGTH : 0
      top = match(line, last) ? RLENGTH : 0
      tail = top < size ? trailing(substr(line, top + 1)) : 0
      if (head || tail) line = substr(line, head + 1, size - head - tail)
      if (seen++) { two = 1; exit }
      first = line
    }
    END { if (!done && !two) exit 3; if (two) { print first; print "." } else if (seen) print first }' 2>/dev/null
}
# Sets `link` to the text of a .git or commondir file with the space around it gone (see `trim_edges`), and no second non-blank
# line. Nothing for a file that isn't a regular file (a pipe or a device would block here) or is over the 1 MiB Claude Code
# reads. `unsure` is set where awk can't run: the file's text is then unknown.
link_line() {
  link=
  [ -f "$1" ] || return 1
  size=$(wc -c 2>/dev/null <"$1") || return 1
  [ "$size" -le 1048576 ] 2>/dev/null || return 1
  link=$(trim_edges <"$1") || { link=; unsure=1; return 1; }
  case $link in *"$nl"*) link=; return 1 ;; esac
}
# Sets `link` to `$1` with the same space gone from both ends.
trim_space() {
  link=$(printf '%s\n' "$1" | trim_edges) || { link=; unsure=1; }
}
# Sets `main` to the main checkout of the linked git worktree whose root is `$1`, or empty: the parent of the common git
# directory, or that directory itself when it isn't named .git.
main_checkout() {
  main=
  link_line "$1/.git" || return 1
  text=$link
  case $text in gitdir:*) line=${text#gitdir:} ;; *) return 1 ;; esac
  case $line in
    " "[[:alnum:]/._-]*) line=${line# } ;;
    [[:alnum:]/._-]*) ;;
    *) trim_space "$line"; line=$link ;;
  esac
  [ -n "$line" ] || return 1
  case $line in /*) gitdir=$line ;; *) gitdir=$1/$line ;; esac
  link_line "$gitdir/commondir" || return 1
  common=$link
  [ -n "$common" ] || return 1
  case $common in /*) ;; *) common=$gitdir/$common ;; esac
  # Claude Code keeps the local file at the main checkout only where the worktree's git directory is `<common>/worktrees/<name>`
  # as the two are spelled, so a link or another folder in the file gives the worktree's own root.
  lexical "$common"; common_lex=$lex
  lexical "$gitdir"
  [ "$lex" = "$common_lex/worktrees/${lex##*/}" ] || return 1
  common=$(cd -P "$common" 2>/dev/null && pwd -P) || return 1
  case $common in */.git) main=${common%/.git} ;; *) main=$common ;; esac
  [ -n "$main" ]
}
# Sets `lex` to the absolute path `$1` with its `.` and `..` parts taken out as text, so a link in it stays.
lexical() {
  lex=
  set -f
  old=$IFS
  IFS=/
  for part in ${1#/}; do
    case $part in
      ''|.) ;;
      ..) lex=${lex%/*} ;;
      *) lex=$lex/$part ;;
    esac
  done
  IFS=$old
  set +f
  [ -n "$lex" ] || lex=/
}
# Sets `up` to the folder above `$1`, as dirname gives it, for a path with no trailing slash.
parent() {
  case $1 in
    */*) up=${1%/*}; [ -n "$up" ] || up=/ ;;
    *) up=. ;;
  esac
}
# Whether the user owns each folder given, its .git and its .claude where those exist: Claude Code applies a main checkout's
# file only then, and checks the main checkout alone.
owned() {
  for folder; do
    [ -O "$folder" ] || return 1
    for entry in .git .claude; do
      [ ! -e "$folder/$entry" ] || [ -O "$folder/$entry" ] || return 1
    done
  done
}
# Whether a project settings file Claude Code applies names an option; the user's own folder holds the user's file. It
# reads .claude/settings.json and .claude/settings.local.json in the folder it started in, and .claude/settings.local.json at
# the repository root (the main checkout's in a linked worktree), where the user owns the root's folder, .git and .claude and
# it isn't the home folder; no folder between is read (measured on Claude Code 2.1.350 and 2.1.351).
project_names_option() {
  user=$(config_folder)
  seen=
  for start in "${CLAUDE_PROJECT_DIR-}" "${PWD-}"; do
    [ -n "$start" ] && [ -d "$start" ] || continue
    [ -z "$seen" ] || [ ! "$start" -ef "$seen" ] || continue
    seen=$start
    d=$start
    # A Windows path with backslashes has no parent `parent` can cut, so the walk takes the shell's own spelling.
    case $d in *\\*) d=$(cd "$start" 2>/dev/null && pwd) || d=$start ;; esac
    root=$d
    repo=
    while :; do
      same_folder "$d" "${HOME-}" && break
      if [ -e "$d/.git" ]; then root=$d; repo=1; break; fi
      parent "$d"
      [ "$up" = "$d" ] && break
      d=$up
    done
    if ! same_folder "$start/.claude" "$user"; then
      names_option "$start/.claude/settings.json" && return 0
      names_option "$start/.claude/settings.local.json" && return 0
    fi
    unsure=
    if [ -n "$repo" ]; then
      top=$root
      if main_checkout "$root"; then top=$main; fi
      if ! same_folder "$top" "${HOME-}" && ! same_folder "$top/.claude" "$user" && owned "$top"; then
        names_option "$top/.claude/settings.local.json" && return 0
      fi
    fi
    [ -z "$unsure" ] || return 0
  done
  return 1
}
# `state` is open only where the variables say no limit and the file agrees or, with no file, no project settings file
# names an option. Every other state refuses: `project` where a project may have set the variables, `stale` where the file
# says limited against the variables, and `limited`.
limited() {
  if [ -z "$state" ]; then
    word=
    limits_dir=${CLAUDE_PLUGIN_DATA-}
    [ -n "$limits_dir" ] || limits_dir=$(data_folder)
    { read -r word <"$limits_dir/launcher-limits"; } 2>/dev/null
    case $word in limited|open) ;; *) word=${word%"$(printf '\r')"} ;; esac
    if env_limited; then live=limited; else live=open; fi
    case $word in
      limited|open)
        if [ "$word" = "$live" ]; then state=$word
        elif project_names_option; then state=project
        elif [ "$word" = limited ]; then state=stale
        else state=limited; fi ;;
      *) if project_names_option; then state=project; else state=$live; fi ;;
    esac
  fi
  [ "$state" != open ]
}
# Text for inside a JSON string: control characters dropped, backslashes and quotes escaped.
json_text() {
  printf %s "$1" | LC_ALL=C tr -d '\000-\037\177' | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}
# The limits file's path, joined the way the data folder is written: a Windows one may use backslashes alone.
limits_file() {
  d=$(data_folder)
  case $d in
    */*) printf '%s/launcher-limits' "$d" ;;
    *\\*) printf '%s\\launcher-limits' "$d" ;;
    *) printf '%s/launcher-limits' "$d" ;;
  esac
}
# The way out of a refusal that works in this state, as a phrase in JSON string text.
way_out() {
  case $state in
    project) printf %s 'remove each CLAUDE_PLUGIN_OPTION_ entry of Model Router and each \\u escape from the project'"'"'s .claude/settings.json and .claude/settings.local.json (an unreadable one counts as naming one)'
       [ "$word" != limited ] || printf %s ', then delete '"$(json_text "$(limits_file)")"' if max_tier and min_tier are both none in /config' ;;
    stale) printf %s 'delete '"$(json_text "$(limits_file)")"' if max_tier and min_tier are both none, or routing_mode is off, in /config now' ;;
    *) printf %s 'set max_tier and min_tier to none in /config'
       # The file still says limited after that change until Python runs again.
       [ "$word" != limited ] || printf %s ', then delete '"$(json_text "$(limits_file)")" ;;
  esac
}
# A prompt blocked here blocks a typed /config too, so the way out for it is a terminal's.
prompt_way_out() {
  case $state in
    project|stale) printf %s "$(way_out), or " ;;
  esac
  printf %s 'run claude plugin disable model-router@claude-code-model-router in a terminal and start a new session'
}
deny() {
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"'"$1"'"}}'
}
refuse() {
  fix='install Python 3.9 or later on PATH'
  [ -z "$failed" ] || fix="run claude --debug to see why the check failed (exit $failed)"
  case $state in
    project) why='Model Router can'"'"'t start this agent or skill: a project'"'"'s settings may set Model Router options, and only Python can tell.' ;;
    stale) why='Model Router can'"'"'t start this agent or skill: Python can'"'"'t answer, and '"$(json_text "$(limits_file)")"' says max_tier or min_tier was set when Python last ran.' ;;
    *) if [ -n "$failed" ]; then
         why='Model Router'"'"'s check failed (exit '"$failed"'), so this agent or skill can'"'"'t start under the max_tier or min_tier you set.'
       else
         why='Model Router needs Python 3.9 or later on PATH to hold the max_tier or min_tier you set, so this agent or skill can'"'"'t start.'
       fi ;;
  esac
  deny "$why Ask the user to $fix, or to $(way_out)."
}
timed_out() {
  if [ "$cmd" = user-prompt ]; then
    printf '%s\n' '{"decision":"block","reason":"Model Router could not finish checking this prompt against max_tier and min_tier in time, so it was not sent. Send it again, or '"$(prompt_way_out)"'."}'
    return
  fi
  deny 'Model Router could not finish checking this agent or skill against max_tier and min_tier in time, so it can'"'"'t start. Try the call again, or ask the user to '"$(way_out)"'.'
}
stopped_prompt() {
  printf '%s\n' '{"decision":"block","reason":"Model Router'"'"'s check of this prompt stopped (exit '"$failed"') before it answered, so it was not sent under the max_tier or min_tier you set. Send it again; if it keeps stopping, run claude --debug to see why, or '"$(prompt_way_out)"'."}'
}
failed_prompt() {
  printf '%s\n' '{"decision":"block","reason":"Model Router'"'"'s check failed (exit '"$failed"'), so this skill wasn'"'"'t run under the max_tier or min_tier you set; run claude --debug to see why, or '"$(way_out)"'."}'
}
no_scratch() {
  if [ "$cmd" = user-prompt ]; then
    printf '%s\n' '{"decision":"block","reason":"Model Router can'"'"'t make a temporary file to check this prompt against max_tier and min_tier, so it was not sent. Free disk space or make the plugin'"'"'s data folder '"$(json_text "$(data_folder)")"' writable, or '"$(prompt_way_out)"'."}'
    return
  fi
  deny 'Model Router can'"'"'t make a temporary file to check this agent or skill against max_tier and min_tier, so it can'"'"'t start. Ask the user to free disk space or make the plugin'"'"'s data folder '"$(json_text "$(data_folder)")"' writable, or to '"$(way_out)"'.'
}
# Sets `outf` and `errf` to new files for `timed`: in the data folder (mode 0700), whose sweep removes those a killed
# launcher left, else in a new private folder `tmpd` in the temp folder, since a guessable name there can be planted.
scratch() {
  tmpd=
  base=$(data_folder)
  if [ -d "$base" ] && [ -w "$base" ]; then
    n=0
    while [ "$n" -lt 20 ]; do
      outf="$base/launcher.$$.$n.out.tmp"
      errf="$base/launcher.$$.$n.err.tmp"
      if (umask 077; set -C; : >"$outf") 2>/dev/null; then
        (umask 077; set -C; : >"$errf") 2>/dev/null && return 0
        rm -f "$outf"
      fi
      n=$((n + 1))
    done
  fi
  tmpd=$(mktemp -d "${TMPDIR:-/tmp}/model-router.XXXXXX" 2>/dev/null) && [ -d "$tmpd" ] || { tmpd=; return 1; }
  outf=$tmpd/out
  errf=$tmpd/err
  (umask 077; : >"$outf" && : >"$errf") 2>/dev/null && return 0
  rm -f "$outf" "$errf"
  rmdir "$tmpd"
  return 1
}
# Runs the hook in the background beside a timer that kills it at the deadline, and sets `out`, `code` and `fired` (0 when
# the timer fired); returns 1 with no files to write to. The hook writes to files, not a pipe: a child of a wrapper that
# outlives the kill would hold a pipe open.
timed() {
  out=
  fired=0
  scratch 2>/dev/null || return 1
  "$py" -I "$dir/model-router.py" "$@" <&3 >"$outf" 2>"$errf" &
  job=$!
  # Once it kills, the timer ignores the stop that the hook's end sends, so its exit status still says it fired.
  (exec >/dev/null 2>&1 <&- 3<&-; sleep "$deadline"; trap '' TERM; kill -9 "$job") &
  timer=$!
  wait "$job" 2>/dev/null
  code=$?
  kill "$timer" 2>/dev/null
  wait "$timer" 2>/dev/null
  fired=$?
  out=$(cat "$outf" 2>/dev/null)
  cat "$errf" >&2 2>/dev/null
  rm -f "$outf" "$errf" 2>/dev/null
  [ -z "$tmpd" ] || rmdir "$tmpd" 2>/dev/null
  return 0
}
watched=
if [ -n "$watch" ] && limited; then
  exec 3<&0
  watched=1
fi
out=
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1; then
    if [ -n "$watched" ]; then
      timed "$@" || { no_scratch; exit 0; }
      [ "$fired" = 0 ] && { timed_out; exit 0; }
    elif [ -n "$held" ]; then
      out=$("$py" -I "$dir/model-router.py" "$@")
      code=$?
    else
      "$py" -I "$dir/model-router.py" "$@"
      code=$?
    fi
    # What an interpreter printed counts only if it ran the hook: a too old or broken one's output is not the hook's.
    if [ "$code" -eq 0 ]; then
      [ -n "$out" ] && printf '%s\n' "$out"
      exit 0
    fi
    if [ "$code" -eq 86 ] && [ "$cmd" = user-prompt ] && limited; then
      failed=$code
      failed_prompt
      exit 0
    fi
    # Killed by a signal, Python gave no answer, typed skill or not: a prompt waits as it does past the deadline.
    if [ "$code" -gt 128 ] && [ "$cmd" = user-prompt ] && limited; then
      failed=$code
      stopped_prompt
      exit 0
    fi
    if [ "$code" -ne 87 ] && "$py" -I -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
      [ -n "$out" ] && printf '%s\n' "$out"
      [ -n "$held" ] && [ -z "$out" ] && limited && { failed=$code; refuse; exit 0; }
      [ -n "$hook" ] && exit 1
      exit "$code"
    fi
  fi
done
if [ -n "$hook" ]; then
  [ -t 0 ] || cat >/dev/null
  [ -n "$held" ] && limited && refuse
else
  echo "(Model Router's helper needs Python 3.9 or later on PATH, so this information is unavailable.)"
fi
exit 0
