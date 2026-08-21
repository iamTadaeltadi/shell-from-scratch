from app.errors import ExitShell
from tests.capture import ShellCase
from tests.helpers import ShellProcessCase


class OptionFlagTests(ShellCase):
    def test_options_are_listed_in_dollar_dash(self):
        self.assertEqual(self.sh("echo [$-]; set -x -u; set +x; echo [$-]")[1], "[]\n[u]\n")

    def test_combined_letters(self):
        self.sh("set -ux")
        self.assertEqual(self.shell.options, {"u", "x"})
        self.sh("set +ux")
        self.assertEqual(self.shell.options, set())

    def test_options_and_arguments_together(self):
        self.sh("set -u -- a b")
        self.assertEqual((self.shell.options, self.shell.positional), ({"u"}, ["a", "b"]))

    def test_invalid_option(self):
        self.assertEqual(self.sh("set -q"), (2, "", "set: -q: invalid option\n"))


class TraceTests(ShellCase):
    def test_commands_are_echoed_after_expansion(self):
        self.shell.set("NAME", "world")
        self.assertEqual(self.sh("set -x; echo hi $NAME; set +x; echo quiet"), (0, "hi world\nquiet\n", "+ echo hi world\n+ set +x\n"))


class UnboundVariableTests(ShellCase):
    def test_unset_variable_is_an_error(self):
        self.assertEqual(self.sh("set -u; echo $MISSING; echo next"), (0, "next\n", "MISSING: unbound variable\n"))

    def test_defaults_and_set_variables_still_work(self):
        self.shell.set("SET", "v")
        self.assertEqual(self.sh("set -u; echo $SET ${MISSING:-fallback} ${MISSING+x} $#")[1], "v fallback 0\n")

    def test_missing_positional_parameter(self):
        self.assertEqual(self.sh("set -u; echo $1")[2], "1: unbound variable\n")


class NoGlobTests(ShellCase):
    def test_patterns_are_left_alone(self):
        self.write_file("a.txt", "")
        self.assertEqual(self.sh("set -f; echo *.txt; set +f; echo *.txt")[1], "*.txt\na.txt\n")


class ExitOnErrorTests(ShellCase):
    def stops(self, source):
        with self.assertRaises(ExitShell) as caught:
            self.sh("set -e; " + source)
        return caught.exception.status

    def test_failing_command_ends_the_shell(self):
        self.assertEqual(self.stops("echo a > out.txt; sh -c 'exit 3'; echo b >> out.txt"), 3)
        self.assertEqual(self.read_file("out.txt"), "a\n")

    def test_failing_pipeline_and_group(self):
        self.assertEqual(self.stops("true | false"), 1)
        self.assertEqual(self.stops("{ false; echo no > out.txt; }"), 1)

    def test_conditions_are_exempt(self):
        source = "set -e; if false; then echo a; fi; while false; do :; done; false || echo recovered; ! true; false && echo b; echo end"
        self.assertEqual(self.sh(source)[1], "recovered\nend\n")

    def test_last_command_of_a_list_still_counts(self):
        self.assertEqual(self.stops("true && false"), 1)
        self.assertEqual(self.stops("false || sh -c 'exit 4'"), 4)

    def test_functions_called_in_a_condition_are_exempt(self):
        self.assertEqual(self.sh("set -e; f() { false; echo inside; }; if f; then echo yes; fi")[1], "inside\nyes\n")

    def test_function_failure_ends_the_shell(self):
        self.assertEqual(self.stops("f() { false; echo no > out.txt; }; f"), 1)

    def test_subshell_failure(self):
        self.assertEqual(self.stops("(false; echo inside > out.txt); echo after >> out.txt"), 1)

    def test_turning_it_off_again(self):
        self.assertEqual(self.sh("set -e; set +e; false; echo still")[1], "still\n")


class ExitOnErrorScriptTests(ShellProcessCase):
    def test_script_stops_at_the_first_failure(self):
        self.write_file("job.sh", "set -e\necho start\ncat missing.txt\necho unreachable\n")
        result = self.run_main("job.sh")
        self.assertEqual((result.returncode, result.stdout), (1, "start\n"))
