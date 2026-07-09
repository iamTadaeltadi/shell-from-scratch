import os

from app.builtins.registry import BUILTINS
from app.errors import ShellError
from app.expand import expand_single, expand_words
from app.jobs import JobTable
from app.nodes import AndOr, Pipeline, Sequence, Simple
from app.output import err
from app.paths import find_program
from app.process import fork_child, wait_for
from app.redirect import Redirector, redirected


class Executor:
    def __init__(self, shell):
        self.shell = shell
        self.handlers = {
            Sequence: self._sequence,
            AndOr: self._and_or,
            Pipeline: self._pipeline,
            Simple: self._simple,
        }

    def run(self, node, replace=False):
        return self.handlers[type(node)](node, replace)

    def _sequence(self, node, replace):
        status = self.shell.status
        for index, (item, background) in enumerate(node.items):
            if background:
                status = self._background(item, node.texts[index] if node.texts else "")
            else:
                status = self.run(item)
            self.shell.status = status
        return status

    def _background(self, node, text):
        shell = self.shell
        interactive = shell.interactive
        pid = fork_child(lambda: self._background_child(node, interactive))
        if interactive:
            try:
                os.setpgid(pid, pid)
            except OSError:
                pass
        job = shell.jobs.add(pid, text)
        shell.last_background = pid
        if interactive:
            err("[%d] %d\n" % (job.number, pid))
        return 0

    def _background_child(self, node, interactive):
        if interactive:
            os.setpgid(0, 0)
        else:
            null = os.open(os.devnull, os.O_RDONLY)
            os.dup2(null, 0)
            os.close(null)
        self._enter_subshell()
        return self.run(node, replace=True)

    def _and_or(self, node, replace):
        status = self.run(node.first)
        for operator, pipeline in node.rest:
            self.shell.status = status
            if (operator == "&&") == (status == 0):
                status = self.run(pipeline)
        return status

    def _pipeline(self, node, replace):
        pids = []
        previous = None
        for index, command in enumerate(node.commands):
            read_end, write_end = (None, None) if index == len(node.commands) - 1 else os.pipe()
            pids.append(fork_child(lambda: self._stage(command, previous, write_end, read_end)))
            for fd in (previous, write_end):
                if fd is not None:
                    os.close(fd)
            previous = read_end
        return [wait_for(pid) for pid in pids][-1]

    def _stage(self, command, stdin, stdout, unused):
        if stdin is not None:
            os.dup2(stdin, 0)
        if stdout is not None:
            os.dup2(stdout, 1)
        for fd in (stdin, stdout, unused):
            if fd is not None:
                os.close(fd)
        self._enter_subshell()
        return self.run(command, replace=True)

    def _enter_subshell(self):
        self.shell.jobs = JobTable()
        self.shell.interactive = False

    def _simple(self, node, replace):
        shell = self.shell
        try:
            argv = expand_words(shell, node.words)
            plans = [(item.fd, item.operator, expand_single(shell, item.target)) for item in node.redirects]
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        if not argv:
            return self._in_shell(plans, lambda: 0)
        handler = BUILTINS.get(argv[0])
        if handler is not None:
            return self._in_shell(plans, lambda: handler(shell, argv[1:]))
        path = find_program(argv[0], shell.get("PATH", ""))
        if path is None:
            return self._in_shell(plans, lambda: self._not_found(argv[0]))
        if replace:
            return self._exec(path, argv, plans)
        return wait_for(fork_child(lambda: self._exec(path, argv, plans)))

    def _in_shell(self, plans, action):
        try:
            with redirected(plans):
                try:
                    return action()
                except ShellError as error:
                    err(error.message + "\n")
                    return error.status
        except ShellError as error:
            err(error.message + "\n")
            return error.status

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
