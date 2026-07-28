from app.builtins.registry import builtin
from app.errors import ExitShell, ShellError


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
