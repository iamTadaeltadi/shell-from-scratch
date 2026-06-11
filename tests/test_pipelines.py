from tests.helpers import ShellProcessCase


class PipelineTests(ShellProcessCase):
    def test_builtin_into_external(self):
        self.assertEqual(self.lines("echo piped | cat"), ["piped"])

    def test_two_external_commands(self):
        self.write_file("lines.txt", "b\na\nc\n")
        self.assertEqual(self.lines("cat lines.txt | sort"), ["a", "b", "c"])

    def test_three_stages(self):
        self.write_file("lines.txt", "b\na\nc\n")
        self.assertEqual(self.lines("cat lines.txt | sort | head -n 2"), ["a", "b"])

    def test_type_in_a_pipeline(self):
        self.assertEqual(self.lines("type echo | cat"), ["echo is a shell builtin"])

    def test_the_shell_continues_after_a_pipeline(self):
        self.assertEqual(self.lines("echo one | cat", "echo two"), ["one", "two"])
