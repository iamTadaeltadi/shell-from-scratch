from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import err, out


def describe(name, value):
    return "alias %s='%s'" % (name, value.replace("'", "'\\''"))


@builtin("alias")
def alias(shell, args):
    if not args or args == ["-p"]:
        for name in sorted(shell.aliases):
            out(describe(name, shell.aliases[name]) + "\n")
        return 0
    status = 0
    for operand in args:
        name, separator, value = operand.partition("=")
        if separator and name:
            shell.aliases[name] = value
        elif operand in shell.aliases:
            out(describe(operand, shell.aliases[operand]) + "\n")
        else:
            err("alias: %s: not found\n" % operand)
            status = 1
    return status


@builtin("unalias")
def unalias(shell, args):
    if not args:
        raise ShellError("unalias: usage: unalias [-a] name [name ...]", 2)
    if args[0] == "-a":
        shell.aliases.clear()
        return 0
    status = 0
    for name in args:
        if shell.aliases.pop(name, None) is None:
            err("unalias: %s: not found\n" % name)
            status = 1
    return status
