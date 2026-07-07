import os
import sys
import tempfile
import unittest
from contextlib import contextmanager

from app.builtins import BUILTINS
from app.errors import ShellError
from app.shell import Shell


class Captured:
    out = ""
    err = ""


@contextmanager
def captured(stdin=""):
    sys.stdout.flush()
    sys.stderr.flush()
    result = Captured()
    files = [tempfile.TemporaryFile() for _ in range(3)]
    files[0].write(stdin.encode())
    files[0].seek(0)
    saved = [os.dup(fd) for fd in range(3)]
    try:
        for fd in range(3):
            os.dup2(files[fd].fileno(), fd)
        yield result
    finally:
        for fd in range(3):
            os.dup2(saved[fd], fd)
            os.close(saved[fd])
        for index, name in ((1, "out"), (2, "err")):
            files[index].seek(0)
            setattr(result, name, files[index].read().decode())
        for handle in files:
            handle.close()


class ShellCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = os.path.realpath(self.directory.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        self.shell = Shell({"PATH": os.environ.get("PATH", ""), "HOME": self.root})

    def path(self, name):
        return os.path.join(self.root, name)

    def write_file(self, name, text, mode=None):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "w") as handle:
            handle.write(text)
        if mode is not None:
            os.chmod(self.path(name), mode)

    def read_file(self, name):
        with open(self.path(name)) as handle:
            return handle.read()

    def call(self, name, *args, stdin=""):
        with captured(stdin) as result:
            try:
                status = BUILTINS[name](self.shell, list(args))
                failure = None
            except ShellError as error:
                status, failure = error.status, error.message
        return status, result.out, result.err if failure is None else failure

    def sh(self, source, stdin=""):
        with captured(stdin) as result:
            status = self.shell.run(source)
        return status, result.out, result.err
