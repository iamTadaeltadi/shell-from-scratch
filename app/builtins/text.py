from app.builtins.registry import builtin
from app.output import out


@builtin("echo")
def echo(shell, args):
    out(" ".join(args) + "\n")
    return 0
