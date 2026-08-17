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
