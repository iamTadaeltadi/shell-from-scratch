from app.errors import ExitShell, IncompleteInput, ShellError, ShellSyntaxError
from app.output import err, out
from app.parser import parse
from app.prompt import continuation, primary


def is_complete(source):
    try:
        parse(source)
    except IncompleteInput:
        return False
    except ShellSyntaxError:
        return True
    return True


class Repl:
    def __init__(self, shell, read=input):
        self.shell = shell
        self.read = read

    def run(self):
        shell = self.shell
        while True:
            for line in shell.jobs.notifications():
                err(line + "\n")
            try:
                source = self._read_command()
            except EOFError:
                break
            except KeyboardInterrupt:
                out("\n")
                continue
            try:
                source, changed = shell.history.expand(source)
            except ShellError as error:
                err(error.message + "\n")
                shell.status = 1
                continue
            if changed:
                out(source + "\n")
            shell.history.add(source)
            try:
                shell.run(source)
            except ExitShell as request:
                shell.status = request.status
                break
            except KeyboardInterrupt:
                err("\n")
                shell.status = 130
        return shell.status

    def _read_command(self):
        source = self.read(primary(self.shell))
        while not is_complete(source):
            try:
                source += "\n" + self.read(continuation(self.shell))
            except EOFError:
                break
        return source


def run_stream(shell, read_line):
    pending = ""
    while True:
        line = read_line()
        if not line:
            break
        pending += line
        if is_complete(pending):
            shell.run(pending)
            pending = ""
    if pending.strip():
        shell.run(pending)
    return shell.status
