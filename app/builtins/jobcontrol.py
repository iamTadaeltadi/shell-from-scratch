from app.builtins.registry import builtin
from app.output import out


@builtin("jobs")
def jobs(shell, args):
    for line in shell.jobs.listing():
        out(line + "\n")
    return 0
