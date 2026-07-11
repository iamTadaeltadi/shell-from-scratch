import os
import readline
import sys

from app.completion import Completer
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


def main(argv=None):
    shell = Shell()
    return interactive_session(shell)


if __name__ == "__main__":
    sys.exit(main())
