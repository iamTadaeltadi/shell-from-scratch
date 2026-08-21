import os

from app.builtins.info import KEYWORDS, describe
from app.builtins.registry import BUILTINS, builtin
from app.errors import ReturnFunction, ShellError
from app.output import err, out
from app.paths import find_program
from app.repl import run_stream


def locate(shell, name):
    if name in shell.aliases:
        return "alias %s='%s'" % (name, shell.aliases[name])
    if name in KEYWORDS or name in shell.functions or name in BUILTINS:
        return name
    return find_program(name, shell.get("PATH", ""))


@builtin("command")
def command(shell, args):
    if args and args[0] in ("-v", "-V"):
        status = 0 if args[1:] else 1
        for name in args[1:]:
            text = locate(shell, name) if args[0] == "-v" else describe(shell, name)
            if text is None:
                status = 1
                if args[0] == "-V":
                    err("command: %s: not found\n" % name)
            else:
                out(text + "\n")
        return status
    if args[:1] == ["--"]:
        args = args[1:]
    if not args:
        return 0
    return shell.executor.run_argv(args, functions=False)


@builtin("builtin")
def builtin_(shell, args):
    if not args:
        return 0
    handler = BUILTINS.get(args[0])
    if handler is None:
        raise ShellError("builtin: %s: not a shell builtin" % args[0])
    return handler(shell, args[1:])


@builtin("eval")
def eval_(shell, args):
    if not args:
        return 0
    return shell.run(" ".join(args))


def find_script(shell, name):
    if "/" in name or os.path.isfile(name):
        return name
    for directory in shell.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(directory or ".", name)
        if os.path.isfile(candidate):
            return candidate
    return name


@builtin("source", ".")
def source(shell, args):
    if not args:
        raise ShellError("source: filename argument required", 2)
    try:
        handle = open(find_script(shell, args[0]), encoding="utf-8", errors="surrogateescape")
    except OSError as error:
        raise ShellError("%s: %s" % (args[0], error.strerror))
    saved = shell.positional
    if len(args) > 1:
        shell.positional = args[1:]
    shell.source_depth += 1
    try:
        with handle:
            return run_stream(shell, handle.readline)
    except ReturnFunction as request:
        return request.status
    finally:
        shell.source_depth -= 1
        if len(args) > 1:
            shell.positional = saved
