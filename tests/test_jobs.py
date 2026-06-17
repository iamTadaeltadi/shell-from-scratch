import re

from tests.helpers import ShellProcessCase


class BackgroundJobTests(ShellProcessCase):
    def test_background_command_reports_job_number_and_pid(self):
        lines = self.lines("sleep 0.2 &")
        self.assertRegex(lines[0], r"^\[1\] \d+$")

    def test_jobs_lists_running_commands(self):
        lines = self.lines("sleep 0.6 &", "sleep 0.7 &", "jobs")
        self.assertRegex(lines[2], r"^\[1\]-\s+Running\s+sleep 0.6 &$")
        self.assertRegex(lines[3], r"^\[2\]\+\s+Running\s+sleep 0.7 &$")

    def test_finished_jobs_are_reported_once(self):
        lines = self.lines("sleep 0.1 &", "sleep 0.5", "echo after", "jobs")
        self.assertRegex(lines[1], r"^\[1\]\+\s+Done\s+sleep 0.1$")
        self.assertEqual(lines[2:], ["after"])

    def test_job_numbers_are_reused_after_completion(self):
        lines = self.lines("sleep 0.1 &", "sleep 0.5", "sleep 0.1 &")
        self.assertTrue(any(re.match(r"^\[1\] \d+$", line) for line in lines[2:]))
