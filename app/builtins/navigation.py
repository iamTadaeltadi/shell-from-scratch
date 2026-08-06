import os

from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import out


def current_directory(shell):
    try:
        return os.getcwd()
    except OSError:
        return shell.get("PWD", "")


def change_directory(shell, command, target):
    previous = current_directory(shell)
    try:
        os.chdir(target)
    except OSError as error:
        raise ShellError("%s: %s: %s" % (command, target, error.strerror))
    shell.set("OLDPWD", previous)
    shell.set("PWD", current_directory(shell))
    return previous


def shorten(shell, path):
    home = shell.get("HOME")
    if home and (path == home or path.startswith(home.rstrip("/") + "/")):
        return "~" + path[len(home.rstrip("/")) :]
    return path


def show_stack(shell, separator=" "):
    entries = [current_directory(shell)] + shell.directory_stack
    out(separator.join(shorten(shell, entry) for entry in entries) + "\n")
    return 0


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
    change_directory(shell, "cd", target)
    if args == ["-"]:
        out(shell.get("PWD") + "\n")
    return 0


@builtin("pwd")
def pwd(shell, args):
    out(os.getcwd() + "\n")
    return 0


@builtin("pushd")
def pushd(shell, args):
    if len(args) > 1:
        raise ShellError("pushd: too many arguments")
    stack = shell.directory_stack
    if args:
        stack.insert(0, change_directory(shell, "pushd", args[0]))
    elif not stack:
        raise ShellError("pushd: no other directory")
    else:
        stack[0] = change_directory(shell, "pushd", stack[0])
    return show_stack(shell)


@builtin("popd")
def popd(shell, args):
    if args:
        raise ShellError("popd: too many arguments")
    if not shell.directory_stack:
        raise ShellError("popd: directory stack empty")
    change_directory(shell, "popd", shell.directory_stack[0])
    shell.directory_stack.pop(0)
    return show_stack(shell)


@builtin("dirs")
def dirs(shell, args):
    for option in args:
        if option == "-c":
            shell.directory_stack.clear()
            return 0
        if option != "-p":
            raise ShellError("dirs: %s: invalid option" % option, 2)
    return show_stack(shell, "\n" if "-p" in args else " ")
