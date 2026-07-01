from tests.capture import ShellCase


class EchoTests(ShellCase):
    def test_arguments_are_joined_by_spaces(self):
        self.assertEqual(self.call("echo", "a", "b  c"), (0, "a b  c\n", ""))

    def test_no_arguments(self):
        self.assertEqual(self.call("echo"), (0, "\n", ""))


class PwdTests(ShellCase):
    def test_prints_the_working_directory(self):
        self.assertEqual(self.call("pwd"), (0, self.root + "\n", ""))
