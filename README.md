# shell-from-scratch

A POSIX-style command shell written in Python with no third-party dependencies.
It started as a small read-eval loop and grew into a shell with its own lexer,
parser and executor that can run real scripts.

## Running

Python 3.11 or newer is required.

```sh
./your_program.sh                  # interactive prompt
./your_program.sh script.sh a b    # run a script with arguments
./your_program.sh -c 'echo hi'     # run one command string
echo 'echo hi' | ./your_program.sh # read commands from standard input
```

Options: `-i` forces interactive mode, `--norc` skips the startup file and
`--rcfile FILE` loads another one.

## Features

### Commands and operators

- Pipelines `a | b | c`, lists `a && b || c`, sequences `a; b` and background jobs `a &`
- Negation `! command`, groups `{ a; b; }` and subshells `( a; b )`
- Redirections `>`, `>>`, `<`, `2>`, `2>>`, `&>`, `&>>`, `2>&1`, `>&2`, `>&-`
- Here-strings `<<< text` and here-documents `<<END`, `<<-END`, `<<'END'`
- Comments, line continuation and multi-line commands at the prompt

### Expansions

- Quoting with `'single'`, `"double"` and backslash
- Tilde `~`, `~/path`, `~user`
- Variables `$name`, `${name}` and the special parameters `$?`, `$$`, `$!`, `$0`, `$#`, `$@`, `$*`, `$-`, `$1`...
- `${name:-default}`, `${name:=default}`, `${name:+other}`, `${name:?message}`
- `${#name}`, `${name#prefix}`, `${name##prefix}`, `${name%suffix}`, `${name%%suffix}`
- `${name:offset:length}`, `${name/pattern/text}`, `${name//pattern/text}`, `${name^^}`, `${name,,}`
- Command substitution `$(command)` and `` `command` ``
- Arithmetic `$((1 + 2 * n))` with C-style operators, assignment and `++`
- Brace expansion `{a,b}`, `{1..10}`, `{a..e}`
- Field splitting on `IFS` and file name patterns `*`, `?`, `[abc]`

### Control flow

```sh
if [ -f "$file" ]; then echo found; elif [ -d "$file" ]; then echo folder; else echo missing; fi
while read line; do echo "$line"; done < input.txt
until [ $n -ge 3 ]; do n=$((n + 1)); done
for name in *.txt; do echo "$name"; done
case $answer in y|yes) echo ok;; n*) echo no;; *) echo what;; esac
greet() { local who=${1:-world}; echo "hello $who"; return 0; }
```

`break` and `continue` take an optional level count.

### Builtins

| Group | Commands |
| --- | --- |
| Output and input | `echo`, `printf`, `read` |
| Directories | `cd`, `pwd`, `pushd`, `popd`, `dirs` |
| Variables | `declare`, `export`, `unset`, `local`, `set`, `shift` |
| Lookup | `type`, `command`, `builtin`, `help`, `alias`, `unalias` |
| Running code | `source`, `.`, `eval`, `test`, `[`, `true`, `false`, `:` |
| Flow | `exit`, `return`, `break`, `continue` |
| Jobs | `jobs`, `fg`, `wait`, `kill` |
| History | `history` |

`set` understands `-e` (stop on error), `-u` (unset variables are errors),
`-x` (trace commands) and `-f` (no file name patterns).

### Interactive use

- Tab completion for commands, aliases, functions, files and `$variables`
- History with `history`, `HISTFILE`, and `!!`, `!n`, `!-n`, `!prefix` recall
- Prompt from `PS1` and `PS2` with `\u`, `\h`, `\w`, `\W`, `\$`, `\t`, `\j`, `\!` and colour escapes
- Startup file `~/.shellrc`
- Job notifications, and Ctrl-C returns to the prompt
