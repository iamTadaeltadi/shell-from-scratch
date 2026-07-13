import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ShellProcessCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cwd = os.path.realpath(self.directory.name)
        self.env = {"PATH": os.environ.get("PATH", ""), "HOME": self.cwd, "PYTHONPATH": ROOT}

    def run_shell(self, *lines, env=None):
        return subprocess.run(
            [sys.executable, "-m", "app.main", "-i"],
            input="".join(line + "\n" for line in lines),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=self.cwd,
            env=dict(self.env, **(env or {})),
            timeout=30,
        )

    def output(self, *lines, env=None):
        return self.run_shell(*lines, env=env).stdout.replace("$ ", "")

    def lines(self, *lines, env=None):
        return self.output(*lines, env=env).splitlines()

    def path(self, name):
        return os.path.join(self.cwd, name)

    def write_file(self, name, text):
        with open(self.path(name), "w") as handle:
            handle.write(text)

    def read_file(self, name):
        with open(self.path(name)) as handle:
            return handle.read()

    def run_main(self, *args, stdin="", env=None):
        return subprocess.run(
            [sys.executable, "-m", "app.main", *args],
            input=stdin,
            capture_output=True,
            text=True,
            cwd=self.cwd,
            env=dict(self.env, **(env or {})),
            timeout=30,
        )
