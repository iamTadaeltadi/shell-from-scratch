import shlex

from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import err, out
from app.shell import is_name


SHELL_OPTIONS = "efux"


def quote(value):
    for char in '\\"$`':
        value = value.replace(char, "\\" + char)
    return '"%s"' % value


def describe(shell, name):
    flags = "-x" if name in shell.exported else "--"
    if name not in shell.variables:
        return "declare %s %s" % (flags, name)
    return "declare %s %s=%s" % (flags, name, quote(shell.variables[name]))


def split_options(name, args, allowed):
    options = set()
    index = 0
    while index < len(args) and args[index].startswith("-") and len(args[index]) > 1:
        if args[index] == "--":
            index += 1
            break
        for letter in args[index][1:]:
            if letter not in allowed:
                raise ShellError("%s: -%s: invalid option" % (name, letter), 2)
            options.add(letter)
        index += 1
    return options, args[index:]


def assign(shell, command, operand, export=False):
    name, separator, value = operand.partition("=")
    if not is_name(name):
        err("%s: `%s': not a valid identifier\n" % (command, operand))
        return 1
    if separator:
        shell.set(name, value)
    if export:
        shell.export(name)
    return 0


@builtin("declare")
def declare(shell, args):
    options, operands = split_options("declare", args, "px")
    status = 0
    if "p" in options or not operands:
        names = operands or sorted(set(shell.variables) | shell.exported)
        for name in names:
            if name in shell.variables or name in shell.exported:
                out(describe(shell, name) + "\n")
            else:
                err("declare: %s: not found\n" % name)
                status = 1
        return status
    for operand in operands:
        status = assign(shell, "declare", operand, export="x" in options) or status
    return status


@builtin("export")
def export(shell, args):
    options, operands = split_options("export", args, "pn")
    if not operands:
        for name in sorted(shell.exported):
            out(describe(shell, name) + "\n")
        return 0
    status = 0
    for operand in operands:
        if "n" in options:
            shell.exported.discard(operand.partition("=")[0])
        else:
            status = assign(shell, "export", operand, export=True) or status
    return status


@builtin("unset")
def unset(shell, args):
    options, operands = split_options("unset", args, "vf")
    status = 0
    for name in operands:
        if "f" in options:
            shell.functions.pop(name, None)
        elif is_name(name):
            shell.unset(name)
        else:
            err("unset: `%s': not a valid identifier\n" % name)
            status = 1
    return status


@builtin("shift")
def shift(shell, args):
    if len(args) > 1:
        raise ShellError("shift: too many arguments")
    count = 1
    if args:
        if not args[0].isdigit():
            raise ShellError("shift: %s: numeric argument required" % args[0])
        count = int(args[0])
    if count > len(shell.positional):
        return 1
    shell.positional = shell.positional[count:]
    return 0


@builtin("set")
def set_(shell, args):
    if not args:
        for name in sorted(shell.variables):
            out("%s=%s\n" % (name, shlex.quote(shell.variables[name])))
        return 0
    index = 0
    while index < len(args) and args[index][:1] in ("-", "+") and len(args[index]) > 1 and args[index] != "--":
        for letter in args[index][1:]:
            if letter not in SHELL_OPTIONS:
                raise ShellError("set: %s%s: invalid option" % (args[index][0], letter), 2)
            if args[index][0] == "-":
                shell.options.add(letter)
            else:
                shell.options.discard(letter)
        index += 1
    if index < len(args):
        shell.positional = list(args[index + 1 :] if args[index] == "--" else args[index:])
    return 0


@builtin("local")
def local(shell, args):
    if not shell.function_depth:
        raise ShellError("local: can only be used in a function")
    scope = shell.scopes[-1]
    status = 0
    for operand in args:
        name, separator, value = operand.partition("=")
        if not is_name(name):
            err("local: `%s': not a valid identifier\n" % operand)
            status = 1
            continue
        if name not in scope:
            scope[name] = (shell.variables.get(name), name in shell.exported)
        if separator:
            shell.set(name, value)
        else:
            shell.variables.pop(name, None)
    return status
