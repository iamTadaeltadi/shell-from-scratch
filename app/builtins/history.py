from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import out

FILE_ACTIONS = {"-r": "read", "-w": "write", "-a": "append"}


def show(entries):
    for number, line in entries:
        out("%5d  %s\n" % (number, line))
    return 0


@builtin("history")
def history(shell, args):
    record = shell.history
    if not args:
        return show(record.listing())
    option = args[0]
    if option == "-c":
        record.clear()
        return 0
    if option in FILE_ACTIONS:
        if len(args) > 2:
            raise ShellError("history: too many arguments")
        path = args[1] if len(args) > 1 else shell.get("HISTFILE")
        if not path:
            raise ShellError("history: no history file")
        try:
            getattr(record, FILE_ACTIONS[option])(path)
        except OSError as error:
            raise ShellError("history: %s: %s" % (path, error.strerror))
        return 0
    if option.startswith("-"):
        raise ShellError("history: %s: invalid option" % option, 2)
    if not option.isdigit():
        raise ShellError("history: %s: numeric argument required" % option)
    if len(args) > 1:
        raise ShellError("history: too many arguments")
    return show(record.listing(int(option)))
