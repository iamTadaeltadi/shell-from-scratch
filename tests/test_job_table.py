import os
import signal
import time

from app.errors import ShellError
from app.jobs import JobTable, exit_code
from tests.capture import ShellCase


def spawn(status=0, delay=0.0):
    pid = os.fork()
    if pid == 0:
        time.sleep(delay)
        os._exit(status)
    return pid


def wait_until_finished(table, job):
    for _ in range(400):
        table.poll()
        if not job.running:
            return
        time.sleep(0.005)
    raise AssertionError("job did not finish")


class JobTableTests(ShellCase):
    def setUp(self):
        super().setUp()
        self.table = self.shell.jobs
        self.addCleanup(self.kill_all)

    def kill_all(self):
        for job in list(self.table.jobs.values()):
            if job.running:
                os.kill(job.pid, signal.SIGKILL)
                self.table.wait(job)

    def test_numbers_start_at_one_and_grow(self):
        first = self.table.add(spawn(delay=5), "sleep 5")
        second = self.table.add(spawn(delay=5), "sleep 6")
        self.assertEqual((first.number, second.number), (1, 2))

    def test_running_jobs_are_listed_with_markers(self):
        self.table.add(spawn(delay=5), "sleep 5")
        self.table.add(spawn(delay=5), "sleep 6")
        self.table.add(spawn(delay=5), "sleep 7")
        self.assertEqual(
            self.table.listing(),
            [
                "[1]   Running                 sleep 5 &",
                "[2]-  Running                 sleep 6 &",
                "[3]+  Running                 sleep 7 &",
            ],
        )

    def test_finished_job_is_reported_once(self):
        job = self.table.add(spawn(), "true")
        wait_until_finished(self.table, job)
        self.assertEqual(self.table.notifications(), ["[1]+  Done                    true"])
        self.assertEqual(self.table.notifications(), [])
        self.assertEqual(self.table.listing(), [])

    def test_running_jobs_are_not_notified(self):
        self.table.add(spawn(delay=5), "sleep 5")
        self.assertEqual(self.table.notifications(), [])
        self.assertEqual(len(self.table.jobs), 1)

    def test_failed_and_killed_jobs(self):
        failed = self.table.add(spawn(status=3), "false")
        killed = self.table.add(spawn(delay=5), "sleep 5")
        os.kill(killed.pid, signal.SIGTERM)
        wait_until_finished(self.table, failed)
        wait_until_finished(self.table, killed)
        self.assertEqual(
            self.table.notifications(),
            ["[1]-  Exit 3                  false", "[2]+  Terminated              sleep 5"],
        )

    def test_numbers_restart_when_the_table_is_empty(self):
        job = self.table.add(spawn(), "true")
        wait_until_finished(self.table, job)
        self.table.notifications()
        self.assertEqual(self.table.add(spawn(delay=5), "sleep 5").number, 1)

    def test_wait_blocks_and_returns_the_status(self):
        job = self.table.add(spawn(status=4, delay=0.05), "work")
        self.assertEqual(self.table.wait(job), 4)
        self.assertEqual(self.table.wait(job), 4)

    def test_find(self):
        first = self.table.add(spawn(delay=5), "one")
        second = self.table.add(spawn(delay=5), "two")
        self.assertIs(self.table.find("%1"), first)
        self.assertIs(self.table.find("2"), second)
        self.assertIs(self.table.find("%+"), second)
        self.assertIs(self.table.find("%%"), second)
        self.assertIs(self.table.find("%-"), first)
        with self.assertRaises(ShellError) as caught:
            self.table.find("%9")
        self.assertEqual(caught.exception.message, "%9: no such job")

    def test_jobs_builtin_prints_the_listing(self):
        self.table.add(spawn(delay=5), "sleep 5")
        self.assertEqual(self.call("jobs"), (0, "[1]+  Running                 sleep 5 &\n", ""))


class ExitCodeTests(ShellCase):
    def test_normal_exit_and_signal(self):
        pid = spawn(status=7)
        self.assertEqual(exit_code(os.waitpid(pid, 0)[1]), 7)
        pid = spawn(delay=5)
        os.kill(pid, signal.SIGKILL)
        self.assertEqual(exit_code(os.waitpid(pid, 0)[1]), 128 + signal.SIGKILL)
