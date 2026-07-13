from tests.helpers import ShellProcessCase


class CommandStringTests(ShellProcessCase):
    def test_runs_the_command_and_returns_its_status(self):
        result = self.run_main("-c", "echo from c; sh -c 'exit 3'")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (3, "from c\n", ""))

    def test_no_prompt_is_printed(self):
        self.assertEqual(self.run_main("-c", "echo a").stdout, "a\n")

    def test_exit_status(self):
        self.assertEqual(self.run_main("-c", "exit 7; echo no").returncode, 7)

    def test_syntax_error(self):
        result = self.run_main("-c", "echo a |")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "shell: syntax error: unexpected end of input\n")

    def test_missing_command_string(self):
        result = self.run_main("-c")
        self.assertEqual((result.returncode, result.stderr), (2, "shell: -c: option requires an argument\n"))
