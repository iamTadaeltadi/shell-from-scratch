import os
import random
import re
import time

from app.history import History
from app.jobs import JobTable

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def is_name(text):
    return NAME.match(text) is not None


class Shell:
    def __init__(self, environ=None, name="shell"):
        environ = dict(os.environ if environ is None else environ)
        self.name = name
        self.pid = os.getpid()
        self.variables = dict(environ)
        self.exported = set(environ)
        self.status = 0
        self.started = time.monotonic()
        self._executor = None
        self.aliases = {}
        self.options = set()
        self.functions = {}
        self.function_depth = 0
        self.scopes = []
        self.source_depth = 0
        self.positional = []
        self.loop_depth = 0
        self.directory_stack = []
        self.interactive = False
        self.last_background = None
        self.history = History()
        self.jobs = JobTable()

    def get(self, name, default=None):
        if name in self.variables:
            return self.variables[name]
        if name == "RANDOM":
            return str(random.randrange(32768))
        if name == "SECONDS":
            return str(int(time.monotonic() - self.started))
        return default

    def prepare(self):
        self.export("PWD", os.getcwd())
        level = self.variables.get("SHLVL", "0")
        self.export("SHLVL", str(int(level) + 1 if level.isdigit() else 1))
        self.set("PPID", str(os.getppid()))

    def set(self, name, value):
        self.variables[name] = value

    def unset(self, name):
        self.variables.pop(name, None)
        self.exported.discard(name)

    def export(self, name, value=None):
        if value is not None:
            self.variables[name] = value
        self.exported.add(name)

    def leave_scope(self):
        for name, (value, exported) in self.scopes.pop().items():
            if value is None:
                self.variables.pop(name, None)
            else:
                self.variables[name] = value
            if exported:
                self.exported.add(name)
            else:
                self.exported.discard(name)

    def environment(self):
        return {name: self.variables[name] for name in self.exported if name in self.variables}

    @property
    def executor(self):
        if self._executor is None:
            from app.executor import Executor

            self._executor = Executor(self)
        return self._executor

    def enter_subshell(self):
        self.jobs = JobTable()
        self.interactive = False
        self.loop_depth = 0

    def run(self, source):
        from app.interpreter import run_source

        return run_source(self, source)
