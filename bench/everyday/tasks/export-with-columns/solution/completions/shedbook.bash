# Completion for bash. Add `source /path/to/completions/shedbook.bash` to ~/.bashrc, and
# `alias shedbook='python3 -m shedbook'`.

_shedbook() {
    local word=${COMP_WORDS[COMP_CWORD]} command="" options i
    for ((i = 1; i < COMP_CWORD; i++)); do
        case ${COMP_WORDS[i]} in
            --data | --today) ((i++)) ;;
            -*) ;;
            *) command=${COMP_WORDS[i]}; break ;;
        esac
    done
    case $command in
        back) options="--help --waive" ;;
        export) options="items members loans --columns --format --help --out --private --since" ;;
        items) options="--category --free --help" ;;
        late) options="--help --kind --private" ;;
        lend) options="--days --help" ;;
        members) options="--help --kind --private" ;;
        report) options="--help --private" ;;
        stats) options="--help --top --year" ;;
        *) options="back export items late lend members report stats --data --help --today --version" ;;
    esac
    case ${COMP_WORDS[COMP_CWORD-1]} in
        --format) options="csv json text" ;;
        --kind) options="standard concession group" ;;
        --data | --out) COMPREPLY=($(compgen -f -- "$word")); return ;;
    esac
    COMPREPLY=($(compgen -W "$options" -- "$word"))
}

complete -F _shedbook shedbook
