from app.errors import IncompleteInput
from app.nodes import Function, Group
from app.parser import parse
from tests.capture import ShellCase
from tests.test_parser import one


class FunctionParsingTests(ShellCase):
    def test_both_definition_forms(self):
        for source in ("greet() { echo hi; }", "greet () { echo hi; }", "function greet { echo hi; }", "function greet() { echo hi; }", "greet()\n{\n echo hi\n}"):
            with self.subTest(source=source):
                node = one(source)
                self.assertEqual((type(node), node.name, type(node.body)), (Function, "greet", Group))

    def test_body_may_be_any_command(self):
        self.assertEqual(type(one("f() (echo sub)").body).__name__, "Subshell")
        self.assertEqual(type(one("f() if a; then b; fi").body).__name__, "If")

    def test_incomplete(self):
        for source in ("f()", "f() {", "function f"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)


class FunctionCallTests(ShellCase):
    def test_define_then_call(self):
        self.assertEqual(self.sh("greet() { echo hello; }; greet; greet"), (0, "hello\nhello\n", ""))

    def test_definition_alone_prints_nothing(self):
        self.assertEqual(self.sh("f() { echo x; }"), (0, "", ""))
        self.assertIn("f", self.shell.functions)

    def test_status_is_the_last_command(self):
        self.assertEqual(self.sh("f() { true; false; }; f")[0], 1)

    def test_runs_in_the_current_shell(self):
        self.sh("setter() { CHANGED=yes; cd /; }; setter")
        self.assertEqual(self.shell.get("CHANGED"), "yes")

    def test_functions_win_over_builtins_and_programs(self):
        self.assertEqual(self.sh("echo() { printf 'mine\\n'; }; echo anything")[1], "mine\n")
        self.assertEqual(self.sh("ls() { builtin echo wrapped; }; ls; command echo real")[1], "wrapped\nreal\n")

    def test_redefinition_replaces(self):
        self.assertEqual(self.sh("f() { echo one; }; f() { echo two; }; f")[1], "two\n")

    def test_redirect_and_pipeline(self):
        self.assertEqual(self.sh("f() { echo b; echo a; }; f | sort; f > out.txt")[1], "a\nb\n")
        self.assertEqual(self.read_file("out.txt"), "b\na\n")

    def test_temporary_assignment(self):
        self.assertEqual(self.sh("show() { echo [$TMP]; }; TMP=during show; show")[1], "[during]\n[]\n")

    def test_recursion(self):
        source = "count() { if [ $n -gt 0 ]; then echo $n; n=$((n - 1)); count; fi; }; n=3; count"
        self.assertEqual(self.sh(source)[1], "3\n2\n1\n")

    def test_runaway_recursion_is_stopped(self):
        status, _, error = self.sh("loop() { loop; }; loop; echo survived")
        self.assertIn("loop: maximum function nesting level exceeded (100)", error)

    def test_break_does_not_cross_a_function_call(self):
        status, output, error = self.sh("stop() { break; }; for x in 1 2; do stop; echo $x; done")
        self.assertEqual(output, "1\n2\n")
        self.assertIn("only meaningful in a", error)

    def test_function_defined_inside_a_function(self):
        self.assertEqual(self.sh("outer() { inner() { echo inner; }; }; outer; inner")[1], "inner\n")

    def test_function_visible_in_subshells_and_substitutions(self):
        self.assertEqual(self.sh("f() { echo out; }; echo $(f); (f) | cat")[1], "out\nout\n")


class ReturnTests(ShellCase):
    def test_return_stops_the_function_with_a_status(self):
        self.assertEqual(self.sh("f() { echo before; return 3; echo after; }; f; echo status $?")[1], "before\nstatus 3\n")

    def test_default_status_is_the_last_command(self):
        self.assertEqual(self.sh("f() { false; return; }; f")[0], 1)
        self.assertEqual(self.sh("f() { true; return; }; f")[0], 0)

    def test_return_from_inside_loops_and_conditions(self):
        source = "find() { for x in a b c; do if [ $x = b ]; then echo found; return 0; fi; done; return 1; }; find && echo ok"
        self.assertEqual(self.sh(source)[1], "found\nok\n")

    def test_only_the_innermost_function_returns(self):
        self.assertEqual(self.sh("inner() { return 2; }; outer() { inner; echo inner gave $?; }; outer")[1], "inner gave 2\n")

    def test_status_wraps(self):
        self.assertEqual(self.sh("f() { return 257; }; f")[0], 1)

    def test_outside_a_function(self):
        self.assertEqual(self.sh("return 1; echo next"), (0, "next\n", "return: can only `return' from a function or sourced script\n"))

    def test_bad_arguments(self):
        self.assertEqual(self.sh("f() { return x; }; f")[2], "return: x: numeric argument required\n")
        self.assertEqual(self.sh("f() { return 1 2; }; f")[2], "return: too many arguments\n")

    def test_return_ends_a_sourced_file(self):
        self.write_file("lib.sh", "echo loaded\nreturn 4\necho never\n")
        self.assertEqual(self.sh("source lib.sh; echo status $?")[1], "loaded\nstatus 4\n")

    def test_return_in_a_pipeline_stage(self):
        self.assertEqual(self.sh("f() { return 3 | cat; echo still; }; f")[1], "still\n")
