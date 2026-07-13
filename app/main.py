import os
import readline
import sys

from app.completion import Completer
from app.errors import ExitShell
from app.output import err
from app.repl import Repl
from app.shell import Shell


def interactive_session(shell):
    shell.interactive = True
    Completer(shell).install()
    history_file = shell.get("HISTFILE")
    if history_file and os.path.isfile(history_file):
        shell.history.load(history_file)
        for entry in shell.history.entries:
            readline.add_history(entry)
    status = Repl(shell).run()
    history_file = shell.get("HISTFILE")
    if history_file:
        try:
            shell.history.append(history_file)
        except OSError:
            pass
    return status


def dispatch(shell, argv):
    interactive = sys.stdin.isatty()
    if argv and argv[0] == "-i":
        interactive = True
        argv = argv[1:]
    if argv and argv[0] == "-c":
        if len(argv) < 2:
            err("%s: -c: option requires an argument\n" % shell.name)
            return 2
        return shell.run(argv[1])
    return interactive_session(shell)


def main(argv=None):
    shell = Shell()
    try:
        return dispatch(shell, list(sys.argv[1:] if argv is None else argv))
    except ExitShell as request:
        return request.status


if __name__ == "__main__":
    sys.exit(main())
