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


class StandardInputTests(ShellProcessCase):
    def test_commands_are_read_without_prompts(self):
        result = self.run_main(stdin="echo one\necho two\n")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "one\ntwo\n", ""))

    def test_last_line_without_a_newline(self):
        self.assertEqual(self.run_main(stdin="echo one\necho two").stdout, "one\ntwo\n")

    def test_commands_span_lines(self):
        self.assertEqual(self.run_main(stdin="echo 'a\nb' |\ncat\n").stdout, "a\nb\n")

    def test_lines_before_a_syntax_error_still_run(self):
        result = self.run_main(stdin="echo before\necho a ) b\necho after\n")
        self.assertEqual(result.stdout, "before\nafter\n")
        self.assertIn("syntax error", result.stderr)

    def test_programs_can_read_the_rest_of_the_input(self):
        self.assertEqual(self.run_main(stdin="cat\nthis is data\n").stdout, "this is data\n")

    def test_exit_stops_reading(self):
        result = self.run_main(stdin="echo one\nexit 5\necho two\n")
        self.assertEqual((result.returncode, result.stdout), (5, "one\n"))

    def test_history_is_not_recorded(self):
        self.assertEqual(self.run_main(stdin="echo a\nhistory\n").stdout, "a\n")


class ScriptFileTests(ShellProcessCase):
    def test_runs_a_script_file(self):
        self.write_file("job.sh", "# a comment\necho first\ncd /\npwd\n")
        result = self.run_main("job.sh")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "first\n/\n", ""))

    def test_script_status_is_the_last_command(self):
        self.write_file("job.sh", "echo a\nsh -c 'exit 6'\n")
        self.assertEqual(self.run_main("job.sh").returncode, 6)

    def test_standard_input_stays_available_to_the_script(self):
        self.write_file("job.sh", "cat\n")
        self.assertEqual(self.run_main("job.sh", stdin="piped in\n").stdout, "piped in\n")

    def test_missing_script(self):
        result = self.run_main("nope.sh")
        self.assertEqual((result.returncode, result.stderr), (127, "shell: nope.sh: No such file or directory\n"))
