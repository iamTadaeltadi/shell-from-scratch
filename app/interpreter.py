import app.builtins
from app.errors import ShellSyntaxError
from app.executor import Executor
from app.output import err
from app.parser import parse

__all__ = ["app", "run_source"]


def run_source(shell, source):
    try:
        tree = parse(source, shell.aliases)
    except ShellSyntaxError as error:
        err("%s: %s\n" % (shell.name, error.message))
        shell.status = error.status
        return error.status
    shell.status = Executor(shell).run(tree)
    return shell.status
