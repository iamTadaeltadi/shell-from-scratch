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


class ArgumentTests(ShellProcessCase):
    def test_script_arguments(self):
        self.write_file("args.sh", 'echo "$0 got $# arguments"\nfor arg in "$@"; do echo "[$arg]"; done\n')
        result = self.run_main("args.sh", "one", "two words", "")
        self.assertEqual(result.stdout, "args.sh got 3 arguments\n[one]\n[two words]\n[]\n")

    def test_command_string_arguments(self):
        result = self.run_main("-c", 'echo "$0:$1:$2:$#"', "name", "a", "b")
        self.assertEqual(result.stdout, "name:a:b:2\n")
        self.assertEqual(self.run_main("-c", 'echo "$0:$#"').stdout, "shell:0\n")

    def test_script_name_is_used_in_error_messages(self):
        self.write_file("bad.sh", "echo a ) b\n")
        self.assertEqual(self.run_main("bad.sh").stderr, "bad.sh: syntax error near unexpected token `)'\n")

    def test_source_with_arguments(self):
        self.write_file("lib.sh", 'echo "lib:$1:$#"\n')
        self.write_file("main.sh", 'source ./lib.sh x y\necho "main:$1:$#"\nsource ./lib.sh\n')
        self.assertEqual(self.run_main("main.sh", "outer").stdout, "lib:x:2\nmain:outer:1\nlib:outer:1\n")


class StartupFileTests(ShellProcessCase):
    def test_startup_file_runs_before_the_first_prompt(self):
        self.write_file(".shellrc", "GREETING=configured\nalias hi='echo hi from alias'\ngreet() { echo function $1; }\n")
        self.assertEqual(self.lines("echo $GREETING", "hi", "greet works"), ["configured", "hi from alias", "function works"])

    def test_startup_file_can_set_the_prompt(self):
        self.write_file(".shellrc", "PS1='ready> '\n")
        self.assertEqual(self.run_shell("echo a").stdout, "ready> a\nready> ")

    def test_not_loaded_for_scripts_or_command_strings(self):
        self.write_file(".shellrc", "echo loaded\n")
        self.assertEqual(self.run_main("-c", "echo only").stdout, "only\n")
        self.assertEqual(self.run_main(stdin="echo only\n").stdout, "only\n")

    def test_norc_skips_it(self):
        self.write_file(".shellrc", "echo loaded\n")
        result = self.run_main("--norc", "-i", stdin="echo typed\n")
        self.assertEqual(result.stdout.replace("$ ", ""), "typed\n")

    def test_rcfile_chooses_another_file(self):
        self.write_file(".shellrc", "echo default\n")
        self.write_file("other.rc", "echo other\n")
        result = self.run_main("--rcfile", "other.rc", "-i", stdin="")
        self.assertEqual(result.stdout.replace("$ ", ""), "other\n")

    def test_errors_in_the_file_do_not_stop_the_shell(self):
        self.write_file(".shellrc", "echo a ) b\nnosuchprogram\necho survived\n")
        self.assertIn("survived", self.lines("echo typed"))
        self.assertIn("typed", self.lines("echo typed"))

    def test_exit_in_the_file_ends_the_shell(self):
        self.write_file(".shellrc", "exit 9\n")
        self.assertEqual(self.run_shell("echo never").returncode, 9)


class StartupVariableTests(ShellProcessCase):
    def test_level_and_directory_are_exported(self):
        result = self.run_main("-c", "printenv SHLVL; printenv PWD", env={"SHLVL": "4"})
        self.assertEqual(result.stdout, "5\n%s\n" % self.cwd)

    def test_nested_shells_count_up(self):
        import sys

        command = "%s -m app.main -c 'echo $SHLVL'" % sys.executable
        self.assertEqual(self.run_main("-c", command, env={"SHLVL": "1"}).stdout, "3\n")
