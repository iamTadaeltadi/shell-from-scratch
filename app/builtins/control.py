from app.builtins.registry import builtin
from app.errors import BreakLoop, ContinueLoop, ExitShell, ReturnFunction, ShellError


def parse_status(name, text):
    try:
        return int(text) & 0xFF
    except ValueError:
        raise ShellError("%s: %s: numeric argument required" % (name, text), 2)


@builtin("exit")
def exit_(shell, args):
    if len(args) > 1:
        raise ShellError("exit: too many arguments")
    raise ExitShell(parse_status("exit", args[0]) if args else shell.status)


@builtin("true", ":")
def true(shell, args):
    return 0


@builtin("false")
def false(shell, args):
    return 1


def loop_levels(shell, name, args):
    if len(args) > 1:
        raise ShellError("%s: too many arguments" % name)
    levels = 1
    if args:
        if not args[0].isdigit() or int(args[0]) < 1:
            raise ShellError("%s: %s: loop count out of range" % (name, args[0]))
        levels = int(args[0])
    if shell.loop_depth == 0:
        raise ShellError("%s: only meaningful in a `for', `while', or `until' loop" % name, 0)
    return min(levels, shell.loop_depth)


@builtin("break")
def break_(shell, args):
    raise BreakLoop(loop_levels(shell, "break", args))


@builtin("continue")
def continue_(shell, args):
    raise ContinueLoop(loop_levels(shell, "continue", args))


@builtin("return")
def return_(shell, args):
    if len(args) > 1:
        raise ShellError("return: too many arguments")
    status = parse_status("return", args[0]) if args else shell.status
    if not shell.function_depth and not shell.source_depth:
        raise ShellError("return: can only `return' from a function or sourced script")
    raise ReturnFunction(status)
