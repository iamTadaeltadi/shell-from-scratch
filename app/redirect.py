import fcntl
import os
import tempfile
from contextlib import contextmanager

from app.errors import ShellError

TRUNCATE = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
APPEND = os.O_WRONLY | os.O_CREAT | os.O_APPEND
WRITE_FLAGS = {">": TRUNCATE, ">>": APPEND, "&>": TRUNCATE, "&>>": APPEND}


def open_file(target, flags):
    try:
        return os.open(target, flags, 0o666)
    except OSError as error:
        raise ShellError("%s: %s" % (target, error.strerror))


class Redirector:
    def __init__(self):
        self.saved = []

    def apply(self, fd, operator, target):
        if operator in (">", ">>"):
            self._from_file(1 if fd is None else fd, target, WRITE_FLAGS[operator])
        elif operator == "<":
            self._from_file(0 if fd is None else fd, target, os.O_RDONLY)
        elif operator in ("&>", "&>>"):
            self._both(target, WRITE_FLAGS[operator])
        elif operator == ">&" and fd is None and target != "-" and not target.isdigit():
            self._both(target, TRUNCATE)
        elif operator in (">&", "<&"):
            self._duplicate((1 if operator == ">&" else 0) if fd is None else fd, target)
        elif operator == "<<<":
            self._here_string(0 if fd is None else fd, target + "\n")
        elif operator in ("<<", "<<-"):
            self._here_string(0 if fd is None else fd, target)

    def restore(self):
        while self.saved:
            fd, copy = self.saved.pop()
            if copy is None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            else:
                os.dup2(copy, fd)
                os.close(copy)

    def _replace(self, fd, source):
        try:
            copy = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
        except OSError:
            copy = None
        self.saved.append((fd, copy))
        if source is None:
            if copy is not None:
                os.close(fd)
        else:
            os.dup2(source, fd)

    def _from_file(self, fd, target, flags):
        source = open_file(target, flags)
        self._replace(fd, source)
        os.close(source)

    def _both(self, target, flags):
        source = open_file(target, flags)
        self._replace(1, source)
        self._replace(2, source)
        os.close(source)

    def _duplicate(self, fd, target):
        if target == "-":
            return self._replace(fd, None)
        if not target.isdigit():
            raise ShellError("%s: ambiguous redirect" % target)
        try:
            os.fstat(int(target))
        except OSError:
            raise ShellError("%s: Bad file descriptor" % target)
        self._replace(fd, int(target))

    def _here_string(self, fd, text):
        with tempfile.TemporaryFile() as handle:
            handle.write(text.encode("utf-8", "surrogateescape"))
            handle.flush()
            handle.seek(0)
            self._replace(fd, handle.fileno())


@contextmanager
def redirected(plans):
    redirector = Redirector()
    try:
        for fd, operator, target in plans:
            redirector.apply(fd, operator, target)
        yield redirector
    finally:
        redirector.restore()
