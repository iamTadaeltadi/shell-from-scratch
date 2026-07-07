import os

from app.errors import ShellError
from app.expand import expand_single, expand_words
from app.nodes import Sequence, Simple
from app.output import err
from app.paths import find_program
from app.process import fork_child, wait_for
from app.redirect import Redirector


class Executor:
    def __init__(self, shell):
        self.shell = shell
        self.handlers = {Sequence: self._sequence, Simple: self._simple}

    def run(self, node, replace=False):
        return self.handlers[type(node)](node, replace)

    def _sequence(self, node, replace):
        status = self.shell.status
        for item, background in node.items:
            status = self.run(item)
            self.shell.status = status
        return status

    def _simple(self, node, replace):
        shell = self.shell
        try:
            argv = expand_words(shell, node.words)
            plans = [(item.fd, item.operator, expand_single(shell, item.target)) for item in node.redirects]
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        if not argv:
            return 0
        path = find_program(argv[0], shell.get("PATH", ""))
        if path is None:
            return self._not_found(argv[0])
        if replace:
            return self._exec(path, argv, plans)
        return wait_for(fork_child(lambda: self._exec(path, argv, plans)))

    def _not_found(self, name):
        if "/" not in name:
            err("%s: command not found\n" % name)
            return 127
        if os.path.isdir(name):
            err("%s: Is a directory\n" % name)
            return 126
        if os.path.exists(name):
            err("%s: Permission denied\n" % name)
            return 126
        err("%s: No such file or directory\n" % name)
        return 127

    def _exec(self, path, argv, plans):
        try:
            redirector = Redirector()
            for plan in plans:
                redirector.apply(*plan)
            os.execve(path, argv, self.shell.environment())
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        except OSError as error:
            err("%s: %s\n" % (argv[0], error.strerror))
            return 126
