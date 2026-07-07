import os

from tests.capture import ShellCase


class ExternalCommandTests(ShellCase):
    def test_output_and_status(self):
        self.write_file("note.txt", "hello\n")
        self.assertEqual(self.sh("cat note.txt"), (0, "hello\n", ""))

    def test_failing_command_status(self):
        self.assertEqual(self.sh("sh -c 'exit 3'"), (3, "", ""))
        self.assertEqual(self.shell.status, 3)

    def test_arguments_are_passed_verbatim(self):
        self.assertEqual(self.sh("printf '%s|' 'a b' '' c")[1], "a b||c|")

    def test_only_exported_variables_reach_the_program(self):
        self.shell.set("PRIVATE", "no")
        self.shell.export("PUBLIC", "yes")
        self.assertEqual(self.sh("sh -c 'echo $PUBLIC-$PRIVATE'")[1], "yes-\n")

    def test_standard_input_is_inherited(self):
        self.assertEqual(self.sh("cat", stdin="typed\n")[1], "typed\n")

    def test_command_not_found(self):
        self.assertEqual(self.sh("nosuchprogram arg"), (127, "", "nosuchprogram: command not found\n"))

    def test_path_that_does_not_exist(self):
        self.assertEqual(self.sh("./missing"), (127, "", "./missing: No such file or directory\n"))

    def test_path_that_is_not_executable(self):
        self.write_file("data.txt", "x")
        os.mkdir(self.path("folder"))
        self.assertEqual(self.sh("./data.txt"), (126, "", "./data.txt: Permission denied\n"))
        self.assertEqual(self.sh("./folder"), (126, "", "./folder: Is a directory\n"))

    def test_program_by_relative_path(self):
        self.write_file("tool.sh", "#!/bin/sh\necho ran $1\n", mode=0o755)
        self.assertEqual(self.sh("./tool.sh now"), (0, "ran now\n", ""))

    def test_killed_program_reports_signal_status(self):
        self.assertEqual(self.sh("sh -c 'kill -TERM $$'")[0], 143)


class ExternalRedirectTests(ShellCase):
    def test_output_input_and_append(self):
        self.write_file("in.txt", "b\na\n")
        self.assertEqual(self.sh("sort < in.txt > out.txt"), (0, "", ""))
        self.sh("sort -r < in.txt >> out.txt")
        self.assertEqual(self.read_file("out.txt"), "a\nb\nb\na\n")

    def test_stderr_redirect(self):
        self.assertEqual(self.sh("cat missing.txt 2> err.txt")[1:], ("", ""))
        self.assertIn("missing.txt", self.read_file("err.txt"))

    def test_stderr_merged_into_stdout(self):
        status, output, error = self.sh("cat missing.txt 2>&1")
        self.assertIn("missing.txt", output)
        self.assertEqual(error, "")

    def test_here_string(self):
        self.assertEqual(self.sh("cat <<< 'one line'")[1], "one line\n")

    def test_redirect_failure_stops_the_command(self):
        status, output, error = self.sh("cat < missing.txt")
        self.assertEqual((status, output, error), (1, "", "missing.txt: No such file or directory\n"))


class SequenceTests(ShellCase):
    def test_commands_run_in_order(self):
        self.assertEqual(self.sh("printf a; printf b\nprintf c")[1], "abc")

    def test_status_is_the_last_one(self):
        self.assertEqual(self.sh("sh -c 'exit 2'; sh -c 'exit 0'")[0], 0)
        self.assertEqual(self.sh("sh -c 'exit 0'; sh -c 'exit 2'")[0], 2)

    def test_empty_source_keeps_the_previous_status(self):
        self.sh("sh -c 'exit 5'")
        self.assertEqual(self.sh("")[0], 5)

    def test_syntax_error(self):
        self.assertEqual(self.sh("printf a |"), (2, "", "shell: syntax error: unexpected end of input\n"))
        self.assertEqual(self.sh("; printf a"), (2, "", "shell: syntax error near unexpected token `;'\n"))
