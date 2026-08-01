import os
import re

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
        self.aliases = {}
        self.interactive = False
        self.last_background = None
        self.history = History()
        self.jobs = JobTable()

    def get(self, name, default=None):
        return self.variables.get(name, default)

    def set(self, name, value):
        self.variables[name] = value

    def unset(self, name):
        self.variables.pop(name, None)
        self.exported.discard(name)

    def export(self, name, value=None):
        if value is not None:
            self.variables[name] = value
        self.exported.add(name)

    def environment(self):
        return {name: self.variables[name] for name in self.exported if name in self.variables}

    def enter_subshell(self):
        self.jobs = JobTable()
        self.interactive = False

    def run(self, source):
        from app.interpreter import run_source

        return run_source(self, source)
