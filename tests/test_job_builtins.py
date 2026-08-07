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
