import os

from app.builtins.registry import builtin
from app.output import out


@builtin("pwd")
def pwd(shell, args):
    out(os.getcwd() + "\n")
    return 0
