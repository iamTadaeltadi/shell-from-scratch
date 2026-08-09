import signal

from tests.capture import ShellCase


class JobCase(ShellCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(self.kill_all)

    def kill_all(self):
        for job in list(self.shell.jobs.jobs.values()):
            if job.running:
                try:
                    self.call("kill", "-KILL", str(job.pid))
                except Exception:
                    pass
                self.shell.jobs.wait(job)

    def job(self, number=1):
        return self.shell.jobs.jobs[number]


class KillTests(JobCase):
    def test_default_signal_is_term(self):
        self.sh("sleep 5 &")
        job = self.job()
        self.assertEqual(self.call("kill", str(job.pid)), (0, "", ""))
        self.assertEqual(self.shell.jobs.wait(job), 128 + signal.SIGTERM)

    def test_job_spec(self):
        self.sh("sleep 5 & sleep 6 &")
        self.assertEqual(self.call("kill", "%1", "%+"), (0, "", ""))
        self.assertEqual(self.shell.jobs.wait(self.job(1)), 143)
        self.assertEqual(self.shell.jobs.wait(self.job(2)), 143)

    def test_signal_forms(self):
        for form in (["-9"], ["-KILL"], ["-SIGKILL"], ["-s", "kill"], ["-n", "9"]):
            with self.subTest(form=form):
                self.sh("sleep 5 &")
                job = self.job()
                self.assertEqual(self.call("kill", *form, "%1")[0], 0)
                self.assertEqual(self.shell.jobs.wait(job), 128 + signal.SIGKILL)
                self.shell.jobs.jobs.clear()

    def test_signal_zero_only_checks(self):
        self.sh("sleep 5 &")
        self.assertEqual(self.call("kill", "-0", "%1")[0], 0)
        self.assertTrue(self.job().running)

    def test_list_signals(self):
        status, output, _ = self.call("kill", "-l")
        self.assertEqual(status, 0)
        self.assertIn("TERM", output.split())
        self.assertIn("KILL", output.split())

    def test_errors(self):
        self.assertEqual(self.call("kill", "%4"), (1, "", "kill: %4: no such job\n"))
        self.assertEqual(self.call("kill", "abc"), (1, "", "kill: abc: arguments must be process or job IDs\n"))
        self.assertEqual(self.call("kill", "-NOPE", "1"), (1, "", "kill: NOPE: invalid signal specification"))
        self.assertEqual(self.call("kill")[0], 2)
        self.assertEqual(self.call("kill", "-9")[0], 2)

    def test_missing_process(self):
        self.sh("true &")
        job = self.job()
        self.shell.jobs.wait(job)
        self.assertEqual(self.call("kill", str(job.pid)), (1, "", "kill: (%d) - No such process\n" % job.pid))

    def test_interactive_jobs_are_signalled_as_a_group(self):
        self.shell.interactive = True
        self.sh("sh -c 'sleep 5; true' &")
        job = self.job()
        self.assertTrue(job.group)
        self.assertEqual(self.call("kill", "%1")[0], 0)
        self.assertEqual(self.shell.jobs.wait(job), 143)


class WaitTests(JobCase):
    def test_waits_for_every_job(self):
        self.sh("sh -c 'sleep 0.1; echo one > one.txt' & sh -c 'sleep 0.15; echo two > two.txt' &")
        self.assertEqual(self.call("wait"), (0, "", ""))
        self.assertEqual((self.read_file("one.txt"), self.read_file("two.txt")), ("one\n", "two\n"))
        self.assertEqual(self.shell.jobs.jobs, {})

    def test_returns_the_status_of_the_named_job(self):
        self.sh("sh -c 'exit 3' & sh -c 'exit 4' &")
        self.assertEqual(self.call("wait", "%1")[0], 3)
        self.assertEqual(self.call("wait", str(self.job(2).pid))[0], 4)

    def test_with_last_background_pid(self):
        self.assertEqual(self.sh("sh -c 'exit 5' & wait $!")[0], 5)

    def test_waited_jobs_are_not_announced(self):
        self.sh("true &")
        self.call("wait")
        self.assertEqual(self.shell.jobs.notifications(), [])

    def test_unknown_targets(self):
        self.assertEqual(self.call("wait", "99999999"), (127, "", "wait: pid 99999999 is not a child of this shell\n"))
        self.assertEqual(self.call("wait", "%3"), (127, "", "wait: %3: no such job\n"))

    def test_nothing_to_wait_for(self):
        self.assertEqual(self.call("wait"), (0, "", ""))


class ForegroundTests(JobCase):
    def test_brings_the_latest_job_back_and_returns_its_status(self):
        self.sh("sh -c 'sleep 0.1; exit 6' &")
        self.assertEqual(self.call("fg"), (6, "sh -c 'sleep 0.1; exit 6'\n", ""))
        self.assertEqual(self.shell.jobs.jobs, {})

    def test_named_job(self):
        self.sh("sh -c 'exit 2' & sh -c 'exit 3' &")
        self.assertEqual(self.call("fg", "%1")[0], 2)
        self.assertEqual(sorted(self.shell.jobs.jobs), [2])
        self.assertEqual(self.call("fg")[0], 3)

    def test_interactive_job_in_its_own_group(self):
        self.shell.interactive = True
        self.sh("sh -c 'sleep 0.1; exit 4' &")
        self.assertEqual(self.call("fg")[0], 4)

    def test_errors(self):
        self.assertEqual(self.call("fg"), (1, "", "fg: current: no such job"))
        self.sh("sleep 5 &")
        self.assertEqual(self.call("fg", "%7"), (1, "", "fg: %7: no such job"))
        self.assertEqual(self.call("fg", "1", "2"), (1, "", "fg: too many arguments"))
