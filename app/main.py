import os
import readline
import sys

from app.completion import Completer
from app.errors import ExitShell
from app.output import err
from app.repl import Repl, run_stream
from app.shell import Shell

STARTUP_FILE = ".shellrc"


def load_startup_file(shell, path):
    if path is None:
        home = shell.get("HOME")
        path = os.path.join(home, STARTUP_FILE) if home else None
    if path and os.path.isfile(path):
        run_script(shell, path, shell.positional, rename=False)


def interactive_session(shell, startup=None, load_startup=True):
    shell.interactive = True
    Completer(shell).install()
    if load_startup:
        load_startup_file(shell, startup)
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


def read_stdin_line():
    chunks = []
    while True:
        byte = os.read(0, 1)
        if not byte:
            break
        chunks.append(byte)
        if byte == b"\n":
            break
    return b"".join(chunks).decode("utf-8", "surrogateescape")


def run_script(shell, path, arguments, rename=True):
    try:
        handle = open(path, encoding="utf-8", errors="surrogateescape")
    except OSError as error:
        err("%s: %s: %s\n" % (shell.name, path, error.strerror))
        return 127
    if rename:
        shell.name = path
    shell.positional = list(arguments)
    with handle:
        return run_stream(shell, handle.readline)


def dispatch(shell, argv):
    interactive = sys.stdin.isatty()
    startup = None
    load_startup = True
    while argv and argv[0] in ("-i", "--norc", "--rcfile"):
        option = argv.pop(0)
        if option == "-i":
            interactive = True
        elif option == "--norc":
            load_startup = False
        elif not argv:
            err("%s: --rcfile: option requires an argument\n" % shell.name)
            return 2
        else:
            startup = argv.pop(0)
    if argv and argv[0] == "-c":
        if len(argv) < 2:
            err("%s: -c: option requires an argument\n" % shell.name)
            return 2
        if len(argv) > 2:
            shell.name = argv[2]
            shell.positional = argv[3:]
        return shell.run(argv[1])
    if argv:
        return run_script(shell, argv[0], argv[1:])
    if interactive:
        return interactive_session(shell, startup, load_startup)
    return run_stream(shell, read_stdin_line)


def main(argv=None):
    shell = Shell()
    shell.prepare()
    try:
        return dispatch(shell, list(sys.argv[1:] if argv is None else argv))
    except ExitShell as request:
        return request.status
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
