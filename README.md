# shell-from-scratch

A POSIX-style command shell written in Python with no third-party dependencies.
It started as a small read-eval loop and grew into a shell with its own lexer,
parser and executor that can run real scripts.

## Running

Python 3.11 or newer is required.

```sh
./your_program.sh
./your_program.sh script.sh a b
./your_program.sh -c 'echo hi'
echo 'echo hi' | ./your_program.sh
```

With no arguments it starts an interactive prompt. A file name runs that script
with the remaining arguments, `-c` runs one command string, and piped input is
read as a script.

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


## Project layout

```
app/
  main.py          command line, interactive session, scripts
  repl.py          read-eval loop and line-by-line script runner
  lexer.py         source text to tokens (quotes, operators, here-documents)
  parser.py        tokens to a syntax tree
  nodes.py         syntax tree node types
  expand.py        tilde, parameter, command and arithmetic expansion, splitting, patterns
  braces.py        brace expansion
  arithmetic.py    integer expression evaluator
  executor.py      runs the tree: processes, pipelines, control flow, functions
  redirect.py      file descriptor redirections
  process.py       fork and wait helpers
  jobs.py          background job table
  history.py       history list, files and `!` recall
  completion.py    tab completion
  prompt.py        prompt escapes
  shell.py         shell state: variables, aliases, functions, options
  builtins/        one module per group of builtin commands
tests/             unit tests for each module and end-to-end tests
```

## How it works

1. The lexer turns a line into words and operators. Each word keeps its parts and
   whether a part was quoted, so later steps know what may be expanded or split.
2. The parser builds a tree of commands, pipelines, lists and compound commands.
   Unfinished input raises a dedicated error, which the prompt uses to ask for more lines.
3. The executor walks the tree. Words are expanded just before a command runs.
   Builtins and functions run inside the shell; other commands are forked and executed.
   Pipeline stages, background jobs, subshells and command substitutions run in forked children.
4. Redirections are applied on real file descriptors and restored afterwards,
   so builtins and external programs behave the same way.

## Tests

```sh
python3 -m unittest discover -s tests -t .
```

The suite has about 800 tests. Most run the interpreter in-process and capture
its real file descriptors; a smaller set starts the shell as a separate process.

## Limitations

- No job suspension with Ctrl-Z and no `bg`
- No arrays, `[[ ]]`, `(( ))`, `select`, `trap` or `exec`
- `set -o` long option names are not supported
- Runs on macOS and Linux only
