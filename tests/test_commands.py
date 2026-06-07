from tests.helpers import ShellProcessCase


class EndOfInputTests(ShellProcessCase):
    def test_end_of_input_exits_cleanly(self):
        result = self.run_shell("echo last")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.replace("$ ", ""), "last\n")

    def test_exit_stops_reading(self):
        self.assertEqual(self.lines("echo one", "exit", "echo two"), ["one"])


class EchoTests(ShellProcessCase):
    def test_echo_joins_arguments(self):
        self.assertEqual(self.lines("echo hello   world"), ["hello world"])

    def test_echo_without_arguments_prints_an_empty_line(self):
        self.assertEqual(self.output("echo"), "\n")

    def test_empty_lines_are_ignored(self):
        self.assertEqual(self.lines("", "   ", "echo ok"), ["ok"])


class ExternalCommandTests(ShellProcessCase):
    def test_pwd_prints_the_working_directory(self):
        self.assertEqual(self.lines("pwd"), [self.cwd])

    def test_external_command_receives_arguments(self):
        self.write_file("note.txt", "from a file\n")
        self.assertEqual(self.lines("cat note.txt"), ["from a file"])

    def test_unknown_command(self):
        self.assertEqual(self.lines("nosuchprogram"), ["nosuchprogram: command not found"])

    def test_the_shell_keeps_running_after_a_failed_command(self):
        self.assertEqual(self.lines("nosuchprogram", "echo next"), ["nosuchprogram: command not found", "next"])
