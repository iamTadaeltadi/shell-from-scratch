import fnmatch
import os
import sys

from app.builtins import BUILTINS
from app.errors import BreakLoop, ContinueLoop, ExitShell, ReturnFunction, ShellError
from app.expand import Expander
from app.nodes import AndOr, Case, For, Function, Group, If, Loop, Negated, Pipeline, Sequence, Simple, Subshell
from app.output import err
from app.paths import find_program
from app.process import fork_child, wait_for
from app.redirect import Redirector, redirected

MAX_FUNCTION_DEPTH = 100

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))


class Executor:
    def __init__(self, shell):
        self.shell = shell
        self.guards = 0
        self.skipped = False
        self.handlers = {
            Sequence: self._sequence,
            AndOr: self._and_or,
            Negated: self._negated,
            Group: self._group,
            Subshell: self._subshell,
            If: self._if,
            Loop: self._loop,
            For: self._for,
            Case: self._case,
            Function: self._function,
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
                self.skipped = False
                status = self.run(item)
                if status and "e" in self.shell.options and not self.guards and not self.skipped:
                    raise ExitShell(status)
            self.shell.status = status
        return status

    def _guarded(self, node):
        self.guards += 1
        try:
            return self.run(node)
        finally:
            self.guards -= 1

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
        job.group = interactive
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
        self.shell.enter_subshell()
        return self.run(node, replace=True)

    def _and_or(self, node, replace):
        last = len(node.rest) - 1
        status = self._guarded(node.first)
        skipped = True
        for index, (operator, pipeline) in enumerate(node.rest):
            self.shell.status = status
            skipped = (operator == "&&") != (status == 0)
            if not skipped:
                status = self.run(pipeline) if index == last else self._guarded(pipeline)
        self.skipped = skipped
        return status

    def _plans(self, redirects):
        expander = Expander(self.shell)
        return [(item.fd, item.operator, expander.single(item.target)) for item in redirects]

    def _redirected(self, node, action):
        if not node.redirects:
            return action()
        try:
            plans = self._plans(node.redirects)
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        return self._in_shell(plans, action)

    def _group(self, node, replace):
        return self._redirected(node, lambda: self.run(node.body))

    def _subshell(self, node, replace):
        if replace:
            return self._subshell_child(node)
        return wait_for(fork_child(lambda: self._subshell_child(node)))

    def _subshell_child(self, node):
        self.shell.enter_subshell()
        return self._redirected(node, lambda: self.run(node.body))

    def _if(self, node, replace):
        return self._redirected(node, lambda: self._choose(node))

    def _choose(self, node):
        for condition, body in node.clauses:
            if self._guarded(condition) == 0:
                return self.run(body)
        if node.otherwise is not None:
            return self.run(node.otherwise)
        return 0

    def _loop(self, node, replace):
        return self._redirected(node, lambda: self._repeat(node))

    def _repeat(self, node):
        status = 0
        while (self._guarded(node.condition) == 0) != node.until:
            status, stop = self._iteration(node.body, status)
            if stop:
                break
        return status

    def _for(self, node, replace):
        return self._redirected(node, lambda: self._each(node))

    def _each(self, node):
        shell = self.shell
        if node.words is None:
            values = list(shell.positional)
        else:
            try:
                values = Expander(shell).words(node.words)
            except ShellError as error:
                err(error.message + "\n")
                return error.status
        status = 0
        for value in values:
            shell.set(node.name, value)
            status, stop = self._iteration(node.body, status)
            if stop:
                break
        return status

    def _case(self, node, replace):
        return self._redirected(node, lambda: self._match(node))

    def _match(self, node):
        expander = Expander(self.shell)
        try:
            subject = expander.single(node.word)
            for patterns, body in node.arms:
                if any(fnmatch.fnmatchcase(subject, expander.pattern(pattern)) for pattern in patterns):
                    return self.run(body) if body.items else 0
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        return 0

    def _iteration(self, body, status):
        self.shell.loop_depth += 1
        try:
            return self.run(body), False
        except BreakLoop as control:
            if control.levels > 1:
                raise BreakLoop(control.levels - 1)
            return 0, True
        except ContinueLoop as control:
            if control.levels > 1:
                raise ContinueLoop(control.levels - 1)
            return 0, False
        finally:
            self.shell.loop_depth -= 1

    def _negated(self, node, replace):
        status = 0 if self._guarded(node.command) else 1
        self.skipped = True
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
        self.shell.enter_subshell()
        return self.run(command, replace=True)

    def _simple(self, node, replace):
        shell = self.shell
        expander = Expander(shell)
        try:
            argv = expander.words(node.words)
            plans = [(item.fd, item.operator, expander.single(item.target)) for item in node.redirects]
            assignments = []
            for name, word in node.assignments:
                value = expander.single(word)
                if argv:
                    assignments.append((name, value))
                else:
                    shell.set(name, value)
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        if not argv:
            return self._in_shell(plans, lambda: expander.status or 0)
        return self.run_argv(argv, plans, assignments, replace)

    def run_argv(self, argv, plans=(), assignments=(), replace=False, functions=True):
        shell = self.shell
        if "x" in shell.options:
            err("+ %s\n" % " ".join(argv))
        body = shell.functions.get(argv[0]) if functions else None
        if body is not None:
            return self._in_shell(plans, lambda: self._with_variables(assignments, lambda: self._call(body, argv)))
        handler = BUILTINS.get(argv[0])
        if handler is not None:
            return self._in_shell(plans, lambda: self._with_variables(assignments, lambda: handler(shell, argv[1:])))
        path = find_program(argv[0], shell.get("PATH", ""))
        if path is None:
            return self._in_shell(plans, lambda: self._not_found(argv[0]))
        environment = dict(shell.environment(), **dict(assignments))
        if replace:
            return self._exec(path, argv, plans, environment)
        return wait_for(fork_child(lambda: self._exec(path, argv, plans, environment)))

    def _function(self, node, replace):
        self.shell.functions[node.name] = node.body
        return 0

    def _call(self, body, argv):
        shell = self.shell
        if shell.function_depth >= MAX_FUNCTION_DEPTH:
            raise ShellError("%s: maximum function nesting level exceeded (%d)" % (argv[0], MAX_FUNCTION_DEPTH))
        saved = (shell.positional, shell.loop_depth)
        shell.positional = argv[1:]
        shell.loop_depth = 0
        shell.function_depth += 1
        shell.scopes.append({})
        try:
            return self.run(body)
        except ReturnFunction as request:
            return request.status
        finally:
            shell.leave_scope()
            shell.function_depth -= 1
            shell.positional, shell.loop_depth = saved

    def _with_variables(self, assignments, action):
        shell = self.shell
        saved = [(name, shell.variables.get(name), name in shell.exported) for name, _ in assignments]
        for name, value in assignments:
            shell.export(name, value)
        try:
            return action()
        finally:
            for name, value, exported in reversed(saved):
                shell.unset(name)
                if value is not None:
                    shell.set(name, value)
                if exported:
                    shell.export(name)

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

    def _exec(self, path, argv, plans, environment):
        try:
            redirector = Redirector()
            for plan in plans:
                redirector.apply(*plan)
            os.execve(path, argv, environment)
        except ShellError as error:
            err(error.message + "\n")
            return error.status
        except OSError as error:
            err("%s: %s\n" % (argv[0], error.strerror))
            return 126
