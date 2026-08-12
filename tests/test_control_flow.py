from app.errors import IncompleteInput
from app.nodes import Negated, Pipeline
from app.parser import parse
from tests.capture import ShellCase
from tests.test_parser import cmd, one


class NegationTests(ShellCase):
    def test_parse(self):
        self.assertEqual(one("! a"), Negated(cmd("a")))
        self.assertEqual(one("! a | b"), Negated(Pipeline([cmd("a"), cmd("b")])))
        self.assertEqual(one("echo !"), cmd("echo", "!"))
        with self.assertRaises(IncompleteInput):
            parse("!")

    def test_status_is_inverted(self):
        self.assertEqual(self.sh("! true")[0], 1)
        self.assertEqual(self.sh("! false")[0], 0)
        self.assertEqual(self.sh("! sh -c 'exit 7'")[0], 0)

    def test_applies_to_the_whole_pipeline(self):
        self.assertEqual(self.sh("! echo a | sh -c 'cat > /dev/null; exit 1'")[0], 0)

    def test_in_lists(self):
        self.assertEqual(self.sh("! false && echo yes; ! true || echo no")[1], "yes\nno\n")

    def test_double_negation(self):
        self.assertEqual(self.sh("! ! false")[0], 1)


class GroupTests(ShellCase):
    def test_parse(self):
        from app.nodes import Group, Sequence

        self.assertEqual(one("{ a; b; }"), Group(Sequence([(cmd("a"), False), (cmd("b"), False)])))
        self.assertEqual(one("{\n a\n}"), Group(Sequence([(cmd("a"), False)])))
        self.assertEqual(one("echo { }"), cmd("echo", "{", "}"))

    def test_incomplete_and_invalid(self):
        from app.errors import ShellSyntaxError

        for source in ("{ a;", "{", "{ a; b"):
            with self.subTest(source=source):
                with self.assertRaises(IncompleteInput):
                    parse(source)
        with self.assertRaises(ShellSyntaxError) as caught:
            parse("{ }")
        self.assertEqual(caught.exception.message, "syntax error near unexpected token `}'")

    def test_commands_run_in_the_current_shell(self):
        self.assertEqual(self.sh("{ X=inside; echo a; }; echo $X"), (0, "a\ninside\n", ""))

    def test_redirect_applies_to_every_command(self):
        self.assertEqual(self.sh("{ echo one; echo two; cat missing; } > out.txt 2> err.txt")[1], "")
        self.assertEqual(self.read_file("out.txt"), "one\ntwo\n")
        self.assertIn("missing", self.read_file("err.txt"))

    def test_group_in_a_pipeline_and_list(self):
        self.assertEqual(self.sh("{ echo b; echo a; } | sort")[1], "a\nb\n")
        self.assertEqual(self.sh("false || { echo recovered; true; } && echo ok")[1], "recovered\nok\n")

    def test_status_is_the_last_command(self):
        self.assertEqual(self.sh("{ true; false; }")[0], 1)

    def test_nested_groups(self):
        self.assertEqual(self.sh("{ { echo deep; } }")[1], "deep\n")

    def test_input_redirect(self):
        self.write_file("in.txt", "first\nsecond\n")
        self.assertEqual(self.sh("{ read a; read b; echo $b $a; } < in.txt")[1], "second first\n")

    def test_background_group(self):
        self.sh("{ echo a; echo b; } > out.txt &")
        self.shell.jobs.wait(self.shell.jobs.jobs[1])
        self.assertEqual(self.read_file("out.txt"), "a\nb\n")


class SubshellTests(ShellCase):
    def test_parse(self):
        from app.nodes import Sequence, Subshell

        self.assertEqual(one("(a; b)"), Subshell(Sequence([(cmd("a"), False), (cmd("b"), False)])))
        with self.assertRaises(IncompleteInput):
            parse("(a; b")

    def test_changes_do_not_leak_out(self):
        import os

        os.mkdir(self.path("inner"))
        self.assertEqual(self.sh("X=outer; (X=inner; cd inner; echo $X; pwd); echo $X; pwd")[1], "inner\n%s\nouter\n%s\n" % (self.path("inner"), self.root))

    def test_status_and_exit(self):
        self.assertEqual(self.sh("(exit 4); echo $?; (false) || echo failed")[1], "4\nfailed\n")

    def test_redirect_and_pipeline(self):
        self.assertEqual(self.sh("(echo b; echo a) | sort > out.txt; (cat out.txt; echo c) 2>&1")[1], "a\nb\nc\n")

    def test_nested(self):
        self.assertEqual(self.sh("( (echo deep) )")[1], "deep\n")

    def test_inside_command_substitution(self):
        self.assertEqual(self.sh("echo $( (echo a); echo b)")[1], "a b\n")

    def test_background_subshell(self):
        self.sh("(sleep 0.05; echo late > out.txt) &")
        self.shell.jobs.wait(self.shell.jobs.jobs[1])
        self.assertEqual(self.read_file("out.txt"), "late\n")
