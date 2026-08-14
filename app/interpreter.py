from app.errors import LoopControl, ShellSyntaxError
from app.output import err
from app.parser import parse


def run_source(shell, source):
    try:
        tree = parse(source, shell.aliases)
    except ShellSyntaxError as error:
        err("%s: %s\n" % (shell.name, error.message))
        shell.status = error.status
        return error.status
    try:
        shell.status = shell.executor.run(tree)
    except LoopControl:
        if shell.loop_depth:
            raise
        shell.status = 0
    return shell.status
