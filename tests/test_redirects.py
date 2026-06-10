from tests.helpers import ShellProcessCase


class OutputRedirectTests(ShellProcessCase):
    def test_builtin_output_to_a_file(self):
        self.assertEqual(self.output("echo saved > out.txt"), "")
        self.assertEqual(self.read_file("out.txt"), "saved\n")

    def test_explicit_stdout_descriptor(self):
        self.output("echo saved 1> out.txt")
        self.assertEqual(self.read_file("out.txt"), "saved\n")

    def test_redirect_truncates(self):
        self.write_file("out.txt", "old content that is long\n")
        self.output("echo new > out.txt")
        self.assertEqual(self.read_file("out.txt"), "new\n")

    def test_append(self):
        self.output("echo one >> out.txt", "echo two 1>> out.txt")
        self.assertEqual(self.read_file("out.txt"), "one\ntwo\n")

    def test_external_output_to_a_file(self):
        self.write_file("in.txt", "copied\n")
        self.assertEqual(self.output("cat in.txt > out.txt"), "")
        self.assertEqual(self.read_file("out.txt"), "copied\n")

    def test_external_append(self):
        self.write_file("in.txt", "copied\n")
        self.output("cat in.txt >> out.txt", "cat in.txt >> out.txt")
        self.assertEqual(self.read_file("out.txt"), "copied\ncopied\n")


class ErrorRedirectTests(ShellProcessCase):
    def test_stderr_to_a_file(self):
        self.assertEqual(self.output("cat missing.txt 2> err.txt"), "")
        self.assertIn("missing.txt", self.read_file("err.txt"))

    def test_stderr_append(self):
        self.output("cat first.txt 2>> err.txt", "cat second.txt 2>> err.txt")
        text = self.read_file("err.txt")
        self.assertIn("first.txt", text)
        self.assertIn("second.txt", text)

    def test_stdout_is_kept_when_only_stderr_is_redirected(self):
        self.assertEqual(self.lines("echo shown 2> err.txt"), ["shown"])
        self.assertEqual(self.read_file("err.txt"), "")
