import os
import signal

from app.errors import ShellError

SIGNAL_STATES = {signal.SIGTERM: "Terminated", signal.SIGKILL: "Killed", signal.SIGINT: "Interrupt"}


def exit_code(wait_status):
    code = os.waitstatus_to_exitcode(wait_status)
    return 128 - code if code < 0 else code


class Job:
    def __init__(self, number, pid, command):
        self.number = number
        self.pid = pid
        self.command = command
        self.status = None
        self.group = False

    @property
    def running(self):
        return self.status is None

    @property
    def state(self):
        if self.status is None:
            return "Running"
        if self.status == 0:
            return "Done"
        if self.status > 128:
            return SIGNAL_STATES.get(self.status - 128, "Signal %d" % (self.status - 128))
        return "Exit %d" % self.status


class JobTable:
    def __init__(self):
        self.jobs = {}

    def add(self, pid, command):
        job = Job(max(self.jobs, default=0) + 1, pid, command)
        self.jobs[job.number] = job
        return job

    def poll(self):
        for job in self.jobs.values():
            if job.running:
                self._collect(job, os.WNOHANG)

    def wait(self, job):
        if job.running:
            self._collect(job, 0)
        return job.status

    def describe(self, job):
        numbers = sorted(self.jobs)
        marker = " "
        if job.number == numbers[-1]:
            marker = "+"
        elif len(numbers) > 1 and job.number == numbers[-2]:
            marker = "-"
        command = job.command + " &" if job.running else job.command
        return "[%d]%s  %-24s%s" % (job.number, marker, job.state, command)

    def listing(self):
        self.poll()
        lines = [self.describe(self.jobs[number]) for number in sorted(self.jobs)]
        self._forget_finished()
        return lines

    def notifications(self):
        self.poll()
        lines = [self.describe(job) for _, job in sorted(self.jobs.items()) if not job.running]
        self._forget_finished()
        return lines

    def find(self, spec):
        numbers = sorted(self.jobs)
        text = spec[1:] if spec.startswith("%") else spec
        if text in ("", "+", "%") and numbers:
            return self.jobs[numbers[-1]]
        if text == "-" and len(numbers) > 1:
            return self.jobs[numbers[-2]]
        if text.isdigit() and int(text) in self.jobs:
            return self.jobs[int(text)]
        raise ShellError("%s: no such job" % spec)

    def _collect(self, job, options):
        try:
            pid, status = os.waitpid(job.pid, options)
        except ChildProcessError:
            job.status = 127
            return
        if pid:
            job.status = exit_code(status)

    def _forget_finished(self):
        for number in [number for number, job in self.jobs.items() if not job.running]:
            del self.jobs[number]
