from tests.helpers import ShellProcessCase


class EndOfInputTests(ShellProcessCase):
    def test_end_of_input_exits_cleanly(self):
        result = self.run_shell("echo last")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.replace("$ ", ""), "last\n")

    def test_exit_stops_reading(self):
        self.assertEqual(self.lines("echo one", "exit", "echo two"), ["one"])
