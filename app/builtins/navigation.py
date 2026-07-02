import os

from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import out


def current_directory(shell):
    try:
        return os.getcwd()
    except OSError:
        return shell.get("PWD", "")


@builtin("cd")
def cd(shell, args):
    if len(args) > 1:
        raise ShellError("cd: too many arguments")
    if not args:
        target = shell.get("HOME")
        if not target:
            raise ShellError("cd: HOME not set")
    elif args[0] == "-":
        target = shell.get("OLDPWD")
        if not target:
            raise ShellError("cd: OLDPWD not set")
    else:
        target = args[0]
    previous = current_directory(shell)
    try:
        os.chdir(target)
    except OSError as error:
        raise ShellError("cd: %s: %s" % (target, error.strerror))
    shell.set("OLDPWD", previous)
    shell.set("PWD", current_directory(shell))
    if args == ["-"]:
        out(shell.get("PWD") + "\n")
    return 0


@builtin("pwd")
def pwd(shell, args):
    out(os.getcwd() + "\n")
    return 0
