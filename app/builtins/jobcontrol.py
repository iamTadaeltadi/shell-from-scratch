import os
import signal

from app.builtins.registry import builtin
from app.errors import ShellError
from app.output import err, out

KILL_USAGE = "kill: usage: kill [-s sigspec | -n signum | -sigspec] pid | jobspec ..."


@builtin("jobs")
def jobs(shell, args):
    for line in shell.jobs.listing():
        out(line + "\n")
    return 0


def signal_number(text):
    if text.isdigit():
        return int(text)
    name = text.upper()
    if not name.startswith("SIG"):
        name = "SIG" + name
    try:
        return int(signal.Signals[name])
    except KeyError:
        raise ShellError("kill: %s: invalid signal specification" % text)


def find_job(shell, command, spec):
    try:
        return shell.jobs.find(spec)
    except ShellError as error:
        raise ShellError("%s: %s" % (command, error.message))


def send(shell, target, number):
    if target.startswith("%"):
        job = find_job(shell, "kill", target)
        if job.group:
            return os.killpg(job.pid, number)
        return os.kill(job.pid, number)
    try:
        pid = int(target)
    except ValueError:
        raise ShellError("kill: %s: arguments must be process or job IDs" % target)
    os.kill(pid, number)


@builtin("kill")
def kill(shell, args):
    number = signal.SIGTERM
    if args[:1] == ["-l"]:
        out(" ".join(item.name[3:] for item in signal.Signals) + "\n")
        return 0
    if args[:1] in (["-s"], ["-n"]) and len(args) > 1:
        number = signal_number(args[1])
        args = args[2:]
    elif args and args[0].startswith("-") and args[0] not in ("-", "--"):
        number = signal_number(args[0][1:])
        args = args[1:]
    if args[:1] == ["--"]:
        args = args[1:]
    if not args:
        raise ShellError(KILL_USAGE, 2)
    status = 0
    for target in args:
        try:
            send(shell, target, number)
        except ShellError as error:
            err(error.message + "\n")
            status = 1
        except ProcessLookupError:
            err("kill: (%s) - No such process\n" % target)
            status = 1
        except PermissionError:
            err("kill: (%s) - Operation not permitted\n" % target)
            status = 1
    return status


def job_for(shell, command, target):
    if target.startswith("%"):
        return find_job(shell, command, target)
    for job in shell.jobs.jobs.values():
        if target == str(job.pid):
            return job
    raise ShellError("%s: pid %s is not a child of this shell" % (command, target))


@builtin("wait")
def wait(shell, args):
    table = shell.jobs
    if not args:
        for job in list(table.jobs.values()):
            table.wait(job)
        table.jobs.clear()
        return 0
    status = 0
    for target in args:
        try:
            job = job_for(shell, "wait", target)
        except ShellError as error:
            err(error.message + "\n")
            status = 127
            continue
        status = table.wait(job)
        del table.jobs[job.number]
    return status


def with_terminal(group, action):
    try:
        terminal = os.open("/dev/tty", os.O_RDWR)
    except OSError:
        return action()
    previous = signal.signal(signal.SIGTTOU, signal.SIG_IGN)
    try:
        try:
            os.tcsetpgrp(terminal, group)
        except OSError:
            pass
        return action()
    finally:
        try:
            os.tcsetpgrp(terminal, os.getpgrp())
        except OSError:
            pass
        signal.signal(signal.SIGTTOU, previous)
        os.close(terminal)


@builtin("fg")
def fg(shell, args):
    if len(args) > 1:
        raise ShellError("fg: too many arguments")
    table = shell.jobs
    if not table.jobs:
        raise ShellError("fg: %s: no such job" % (args[0] if args else "current"))
    job = find_job(shell, "fg", args[0] if args else "%+")
    out(job.command + "\n")
    if job.group and job.running:
        status = with_terminal(job.pid, lambda: table.wait(job))
    else:
        status = table.wait(job)
    del table.jobs[job.number]
    return status
